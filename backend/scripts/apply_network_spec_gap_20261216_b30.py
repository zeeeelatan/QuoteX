"""补 NET-02025 到 NET-02084 里还没有规格页的 50 条飞鱼星。

跳过已有规格的 10 条。后缀差一个字母的型号不混抄。
"""
from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b30"
VL = "飞鱼星/VOLANS"
TMP = Path("/tmp/spec50z")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PDFS = {
    "vs1005": (TMP / "vs1005g.pdf", "网络-飞鱼星/vs1005g-plus-whitepaper.pdf"),
    "vs1008": (TMP / "vs1008g.pdf", "网络-飞鱼星/vs1008g-whitepaper.pdf"),
}
U18 = "http://www.adslr.com/product/35.html"
U20 = "http://www.adslr.com/product/296.html"
U1005 = "http://www.adslr.com/companyfile/235.html"
U1008 = "http://www.adslr.com/companyfile/237.html"
SKIPPED = {
    "NET-02055", "NET-02056", "NET-02057", "NET-02058", "NET-02059",
    "NET-02060", "NET-02061", "NET-02062", "NET-02063", "NET-02083",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    return kwargs


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url, brand=VL,
        source_name="飞鱼星", source_kind="官网", pdf=pdf, confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="官网产品页或白皮书点名该型号。",
        basis=basis, summary=summary, fields=fields,
    )


def third(standard_id, model, url, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url, brand=VL,
        source_name="中关村在线", source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note="中关村在线参数页，低置信。",
        basis=basis, summary=summary, fields=fields,
    )


def hold(standard_id, model, url, basis):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis, brand=VL)


def miss(standard_id, model, basis, url=None):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis, brand=VL)


WRITTEN = [
    exact("NET-02045", "VEC18G", U18,
          "5 个千兆电口：1 个固定 WAN、3 个 WAN/LAN、1 个固定 LAN；内存 256MB DDR3；可管理 64 个 AP",
          "官网产品页标题和正文都点名 VEC18G。管理 AP 是 64 个，没有抄 VEC20G 的 128 个。44mm 未写成 U。内存不记成缓存。",
          rows(("接口", "端口", "5个千兆电口：1个固定WAN，3个WAN/LAN弹性口，1个固定LAN"),
               ("系统", "内存", "256MB DDR3；闪存16MB"),
               ("性能", "管理", "管理AP 64个；推荐带机量200；PPTP 8，IPSEC 4"),
               ("结构", "尺寸", "440×190×44mm；页面写机架式，未写U"))),
    exact("NET-02046", "VEC20G", U20,
          "5 个千兆电口：1 个固定 WAN、3 个 WAN/LAN、1 个固定 LAN；内存 256MB DDR3；可管理 128 个 AP",
          "官网产品页标题点名 VEC20G。管理 AP 是 128 个，没有抄 VEC18G 的 64 个。口数和内存两页相同。44mm 未写成 U。",
          rows(("接口", "端口", "5个千兆电口：1个固定WAN，3个WAN/LAN弹性口，1个固定LAN"),
               ("系统", "内存", "256MB DDR3；闪存16MB"),
               ("性能", "管理", "管理AP 128个；推荐带机量200；PPTP 8，IPSEC 4"),
               ("结构", "尺寸", "440×190×44mm；页面写机架式，未写U"))),
    exact("NET-02075", "VS1005G+", U1005,
          "5 个千兆电口；交换容量 10Gbps 写在规格文本里；桌面型，未写 U",
          "白皮书标题和规格表只点名 VS1005G+。5 个口、10Gbps、4K MAC、12V 0.5A。没有抄 VS1008G 的 8 口和 16Gbps。",
          rows(("接口", "端口", "5个10/100/1000Mbps自适应RJ45"),
               ("性能", "交换", "交换容量10Gbps，MAC地址表4K，存储转发"),
               ("电源", "供电", "12V 0.5A DC，系统功耗2.5W"),
               ("结构", "尺寸", "128×93×30mm，桌面型")),
          "vs1005"),
    exact("NET-02079", "VS1008G", U1008,
          "8 个千兆电口；交换容量 16Gbps 写在规格文本里；桌面型，未写 U",
          "白皮书标题和规格表只点名 VS1008G。8 个口、16Gbps、8K MAC、5V/1A。没有抄 VS1005G+ 的 5 口，也没有抄 VS1008G+ 的 12V 尺寸。",
          rows(("接口", "端口", "8个10/100/1000M自适应以太网端口"),
               ("性能", "交换", "交换容量16Gbps，MAC地址表8K，线速转发"),
               ("电源", "供电", "5V/1A"),
               ("结构", "尺寸", "190×120×35mm，桌面型")),
          "vs1008"),
    third("NET-02030", "VE602W", "https://detail.zol.com.cn/wireless_router/index293186.shtml",
          "最高 300Mbps；2 个百兆 WAN 和 3 个百兆 LAN；2 根 5dBi",
          "中关村在线参数页点名 VE602W。口数是 2 个 WAN 加 3 个 LAN，天线 5dBi。没有抄 VE602W+ 的 2 至 4 个 WAN 和 7dBi。",
          rows(("无线", "速率", "最高300Mbps；802.11n/g/b"),
               ("接口", "端口", "2个10/100Mbps WAN，3个10/100Mbps LAN；1个USB 2.0"),
               ("无线", "天线", "2根外置全向天线，5dBi"),
               ("电源", "功耗", "AC 100-260V，不超过8W"))),
    third("NET-02031", "VE602W+", "https://detail.zol.com.cn/wireless_router/index1212114.shtml",
          "最高 300Mbps；2 至 4 个百兆 WAN；2 根 7dBi；带机 40 台",
          "中关村在线参数页点名 VE602W+。WAN 写成 2-4 个，范围留在文本里。天线 7dBi，带机 40 台。没有抄 VE602W 的 3 个 LAN 和 5dBi。",
          rows(("无线", "速率", "最高300Mbps；802.11b/g/n"),
               ("接口", "端口", "2-4个10/100Mbps WAN；1个USB 2.0"),
               ("无线", "天线", "2根外置全向天线，7dBi"),
               ("性能", "带机", "40台，其中无线20台；功耗不超过6W"))),
    third("NET-02034", "VE760W", "https://detail.zol.com.cn/324/323864/param.shtml",
          "最高 300Mbps；2 个百兆 WAN 和 3 个百兆 LAN；内存 32MB",
          "中关村在线参数页点名 VE760W。内存 32MB，处理器 320MHz，支持 3G。没有抄 VE760W+。内存不记成缓存。",
          rows(("无线", "速率", "最高300Mbps"),
               ("接口", "端口", "2个10/100Mbps WAN，3个10/100Mbps LAN；1个USB 2.0"),
               ("系统", "内存", "内存32MB；闪存4MB；MIPS 320MHz"),
               ("性能", "带机", "40台；支持3G；功耗不超过10W；尺寸182×130×27mm"))),
    third("NET-02036", "VE982W", "https://detail.zol.com.cn/wireless_router/index254926.shtml",
          "最高 300Mbps；2 个百兆 WAN；3 根 5dBi",
          "中关村在线参数页点名 VE982W。页面只写了 2 个百兆 WAN，没有写 LAN 个数，不补。没有抄 VE984W 的 2 至 4 个 WAN。",
          rows(("无线", "速率", "最高300Mbps；802.11n/g/b"),
               ("接口", "端口", "2个10/100Mbps WAN"),
               ("无线", "天线", "3根可拆外置全向天线，5dBi"),
               ("电源", "功耗", "AC 170-260V，不超过10W；尺寸280×170×44mm"))),
    third("NET-02037", "VE984GW", "https://detail.zol.com.cn/wireless_router/index355160.shtml",
          "最高 300Mbps；2 至 4 个千兆 WAN；3 根 5dBi",
          "中关村在线参数页点名 VE984GW。WAN 是千兆，范围 2-4 个留在文本里。没有抄 VE984W 的百兆口，也没有抄 VE984GW+ 的 1200Mbps。",
          rows(("无线", "速率", "最高300Mbps；802.11n/g/b"),
               ("接口", "端口", "2-4个10/100/1000Mbps WAN；1个USB 2.0"),
               ("无线", "天线", "3根可拆外置天线，5dBi"),
               ("电源", "供电", "AC 220V，50/60Hz"))),
    third("NET-02038", "VE984GW+", "https://detail.zol.com.cn/wireless_router/index398903.shtml",
          "最高 1200Mbps；4 或 2 个千兆 WAN；4 根 7dBi",
          "中关村在线参数页点名 VE984GW+。WAN 写成 4/2 个千兆，范围留在文本里。没有抄 VE984GW 的 300Mbps 和 3 根天线。",
          rows(("无线", "速率", "最高1200Mbps；2.4GHz 300Mbps，5GHz 867Mbps；802.11n/ac"),
               ("接口", "端口", "4或2个1000Mbps自适应RJ45 WAN"),
               ("无线", "天线", "4根外置全向天线，7dBi"),
               ("系统", "配置", "MIPS 650MHz；功耗不超过10W；尺寸232×142×44mm"))),
    third("NET-02039", "VE984W", "https://detail.zol.com.cn/wireless_router/index300907.shtml",
          "最高 300Mbps；2 至 4 个百兆 WAN；2 根可拆天线",
          "中关村在线参数页点名 VE984W。WAN 是百兆，范围 2-4 个留在文本里。没有抄 VE984GW 的千兆口和 3 根天线，也没有抄带加号的型号。",
          rows(("无线", "速率", "最高300Mbps；802.11n/g/b"),
               ("接口", "端口", "2-4个10/100Mbps WAN；1个USB 2.0"),
               ("无线", "天线", "2根可拆外置天线"),
               ("电源", "功耗", "AC 220V，50/60Hz，不超过10W；尺寸280×170×44mm"))),
    third("NET-02043", "VEC10G", "https://detail.zol.com.cn/router/index1235306.shtml",
          "千兆；WAN 4 或 2 个，LAN 1 或 3 个；可管理 30 个 AP；带机 60 至 100 台",
          "中关村在线参数页点名 VEC10G。口数是或的关系，留在文本里。可管理 30 个 AP。没有抄 VEC10H 的 15 个 AP 和 50 台。",
          rows(("接口", "端口", "传输速率10/100/1000Mbps；广域网4或2个，局域网1或3个"),
               ("性能", "管理", "可管理AP 30个；用户数量60-100台"),
               ("系统", "配置", "650MHz处理器"),
               ("电源", "功耗", "不超过10W；尺寸232×142×44mm"))),
    third("NET-02044", "VEC10H", "https://detail.zol.com.cn/router/index1235311.shtml",
          "千兆；WAN 4 或 2 个，LAN 1 或 3 个；可管理 15 个 AP；带机 50 台",
          "中关村在线参数页点名 VEC10H。可管理 15 个 AP，带机 50 台，尺寸 182×121×27mm。没有抄 VEC10G 的 30 个 AP 和 60 至 100 台。",
          rows(("接口", "端口", "传输速率10/100/1000Mbps；广域网4或2个，局域网1或3个"),
               ("性能", "管理", "可管理AP 15个；用户数量50台"),
               ("系统", "配置", "650MHz处理器"),
               ("电源", "功耗", "不超过10W；尺寸182×121×27mm"))),
    third("NET-02049", "VF16", "https://detail.zol.com.cn/wireless_router/index341073.shtml",
          "最高 300Mbps；1 个百兆 WAN 和 4 个百兆 LAN；2 根不可拆 5dBi",
          "中关村在线参数页点名 VF16。天线不可拆，带机 5 台以内。没有抄 VF35 的 3G、USB 和 64MB 内存。",
          rows(("无线", "速率", "最高300Mbps；单频；802.11n/g/b"),
               ("接口", "端口", "1个10/100Mbps WAN，4个10/100Mbps LAN"),
               ("无线", "天线", "2根外置天线，不可拆，5dBi"),
               ("性能", "带机", "5台以内；功耗不超过5W；AC 100-260V"))),
    third("NET-02051", "VF35", "https://detail.zol.com.cn/313/312062/param.shtml",
          "最高 300Mbps；1 个百兆 WAN 和 4 个百兆 LAN；内存 64MB DDRII",
          "中关村在线参数页点名 VF35，并写支持 3G。内存 64MB 不记成缓存。没有抄 VF16 的不可拆天线，也没有抄 VF35A。",
          rows(("无线", "速率", "最高300Mbps；802.11n/g/b"),
               ("接口", "端口", "1个10/100Mbps WAN，4个10/100Mbps LAN；1个USB"),
               ("系统", "内存", "内存64MB DDRII；闪存8MB；MIPS 380MHz"),
               ("无线", "天线", "2根可拆外置全向天线，5dBi；支持3G；带机5台以内；功耗不超过8W"))),
    third("NET-02065", "VR470G", "https://detail.zol.com.cn/router/index295488.shtml",
          "千兆；WAN 4 或 2 个，LAN 1 或 3 个；内存 128MB DDRII；带机 80 台",
          "中关村在线参数页点名 VR470G。内存是 DRAM，不记成缓存。带机 80 台。没有抄 VR480G 的闪存行，也没有抄 VR4900 的百兆和 400MHz。",
          rows(("接口", "端口", "传输速率1000Mbps；广域网4或2个，局域网1或3个"),
               ("系统", "内存", "DRAM内存128MB DDRII；MIPS 600MHz"),
               ("性能", "带机", "80台"),
               ("电源", "功耗", "不超过6W；尺寸280×170×44mm"))),
    third("NET-02067", "VR480G", "https://detail.zol.com.cn/pk/379933_390771.shtml",
          "千兆；WAN 4 或 2 个，LAN 1 或 3 个；内存 128MB DDRII，闪存 8MB",
          "中关村在线对比页单独列出 VR480G。口数是或的关系。没有用户数量，不补 VR470G 的 80 台。内存不记成缓存。",
          rows(("接口", "端口", "传输速率1000Mbps；广域网4或2个，局域网1或3个"),
               ("系统", "内存", "DRAM内存128MB DDRII；FLASH内存8MB；MIPS 600MHz"),
               ("功能", "特性", "支持QoS；支持VPN"))),
    third("NET-02068", "VR4900", "https://detail.zol.com.cn/293/292111/param.shtml",
          "百兆；WAN 4 或 2 个，LAN 1 或 3 个；内存 64MB；带机 150 台",
          "中关村在线参数页点名 VR4900，传输速率是 10/100Mbps。没有抄 VR4900G 的千兆和 128MB。内存不记成缓存。",
          rows(("接口", "端口", "传输速率10/100Mbps；广域网4或2个，局域网1或3个"),
               ("系统", "内存", "DRAM内存64MB；FLASH内存8MB；MIPS 400MHz"),
               ("性能", "带机", "150台"),
               ("电源", "功耗", "8W；AC 220V，50/60Hz"))),
    third("NET-02069", "VR4900G", "https://detail.zol.com.cn/router/index379938.shtml",
          "千兆；WAN 4 或 2 个，LAN 1 或 3 个；内存 128MB DDRII；带机 150 台",
          "中关村在线参数页点名 VR4900G，传输速率是 10/100/1000Mbps。没有抄 VR4900 的百兆、400MHz 和 64MB。",
          rows(("接口", "端口", "传输速率10/100/1000Mbps；广域网4或2个，局域网1或3个"),
               ("系统", "内存", "DRAM内存128MB DDRII"),
               ("性能", "带机", "150台"),
               ("电源", "功耗", "不超过8W；尺寸280×170×44mm"))),
    third("NET-02080", "VS1008G+", "https://detail.zol.com.cn/1181/1180221/param.shtml",
          "8 个千兆电口；桌面型；供电 12V DC 500mA",
          "中关村在线参数页点名 VS1008G+。页面没有背板带宽。没有抄 VS1008G 白皮书的 16Gbps 和 5V/1A，也没有抄 VS1005G+ 的 5 个口。",
          rows(("接口", "端口", "8个10/100/1000Mbps自适应RJ45"),
               ("性能", "交换", "MAC地址表8K，存储转发"),
               ("电源", "供电", "12V DC，500mA；功耗5W"),
               ("结构", "尺寸", "172×115×30mm，桌面型，无风扇"))),
    third("NET-02082", "VS1024T", "https://detail.zol.com.cn/1110/1109817/param.shtml",
          "24 个百兆电口；交换容量 4.8Gbps 写在规格文本里；页面写机架式，未写 U",
          "中关村在线参数页点名 VS1024T。24 个口都是 10/100Mbps。没有抄千兆交换机的口数，也没有把机架式写成 U。",
          rows(("接口", "端口", "24个10/100Mbps自适应RJ45"),
               ("性能", "交换", "交换容量4.8Gbps，MAC地址表8K，线速转发"),
               ("电源", "功耗", "最大6W；AC 100-240V"),
               ("结构", "形态", "机架式交换机，页面未写U"))),
]

UNWRITTEN = [
    miss("NET-02025", "V6", "官网产品列表和中关村在线都没有点名 V6 的参数页。没有用 V6G 或其它 V 系列补。"),
    miss("NET-02026", "V6G", "官网和中关村在线没有点名 V6G 的参数页。没有用 V6 补。"),
    miss("NET-02027", "VAP300", "官网和中关村在线没有点名 VAP300 的参数页。"),
    miss("NET-02028", "VAP50", "官网和中关村在线没有点名 VAP50 的参数页。"),
    miss("NET-02029", "VAP500", "官网和中关村在线没有点名 VAP500 的参数页。"),
    miss("NET-02033", "VE750W", "官网和中关村在线没有点名 VE750W 的参数页。没有用 VE760W 补。"),
    hold("NET-02035", "VE760W+", "https://detail.zol.com.cn/1110/1109802/param.shtml",
         "中关村在线把网口写成42个百兆WAN和13个百兆LAN，尺寸182×121×27mm。经销商参数页写成4或2个百兆WAN、3或1个百兆LAN，尺寸232×142×44mm。口径冲突，不落库。"),
    miss("NET-02040", "VE984W+", "官网英文产品页没有规格表。没有用 VE984W、VE984GW 或 VE984GW+ 的数字补。"),
    hold("NET-02041", "VE989GW+", "https://detail.zol.com.cn/1159/1158093/param.shtml",
         "同一页写4或2个千兆WAN，又写68个千兆LAN，和10寸机身对不上。不落库。"),
    miss("NET-02042", "VE996W", "中关村在线产品页没有参数表，评测口碑不记成规格。",
         "https://detail.zol.com.cn/wireless_router/index398463.shtml"),
    miss("NET-02047", "VEC30G", "官网产品页打开后没有规格表。没有用 VEC18G 或 VEC20G 补。",
         "http://www.adslr.com/product/44.html"),
    miss("NET-02048", "VF12", "官网和中关村在线没有点名 VF12 的参数页。没有用 VF16 或 VF35 补。"),
    miss("NET-02050", "VF17", "官网和中关村在线没有点名 VF17 的参数页。"),
    hold("NET-02052", "VF35A", "https://detail.zol.com.cn/wireless_router/index379926.shtml",
         "同一页标题写千兆级别网口，参数表写1个10/100Mbps WAN和4个10/100Mbps LAN。口径冲突，不落库。"),
    miss("NET-02053", "VF-E21", "官网和中关村在线没有点名 VF-E21 的参数页。"),
    miss("NET-02054", "VF-R21", "官网和中关村在线没有点名 VF-R21 的参数页。"),
    miss("NET-02064", "VR4600", "官网和中关村在线没有点名 VR4600 的参数页。没有用 VR470G 补。"),
    miss("NET-02066", "VR480(V5A5)", "官网和中关村在线没有点名 VR480(V5A5)。没有用 VR480G 补。"),
    miss("NET-02070", "VR4920", "官网和中关村在线没有点名 VR4920 的参数页。没有用 VR4900 或 VR4920G 补。"),
    miss("NET-02071", "VR4920G", "官网和中关村在线没有点名 VR4920G 的参数页。"),
    miss("NET-02072", "VR7500", "官网发展历程只提到 VR7000 系列，没有点名 VR7500 的规格。"),
    miss("NET-02073", "VR7600", "官网现售列表有 VR7600G，没有点名 VR7600。没有把 G 后缀的数字抄过来。"),
    miss("NET-02074", "VR8000", "官网发展历程只提到 VR8000 系列，没有该型号的规格表。"),
    miss("NET-02076", "VS-1008F", "官网和中关村在线没有点名 VS-1008F。没有用 VS1008F+ 或 VS1008G 补。"),
    miss("NET-02077", "VS1008F+", "官网产品页打开后没有规格表。没有用 VS-1008F 或 VS1008G 补。",
         "http://www.adslr.com/product/99.html"),
    miss("NET-02078", "VS1008FP", "官网白皮书列表有 VS1005FP、VS1009FP，没有点名 VS1008FP。"),
    miss("NET-02081", "VS1016G", "官网和中关村在线没有点名 VS1016G 的参数页。没有用 VS1008G 或 VS1024T 补。"),
    hold("NET-02032", "VE608W", "https://detail.zol.com.cn/wireless_router/index404252.shtml",
         "同一页写最高1200Mbps、5GHz 867Mbps，网络标准栏只列802.11n/g/b。口径冲突，不落库。"),
    miss("NET-02084", "VS1808G", "官网产品页打开后没有规格表。没有用 VS1008G 的 8 口和 16Gbps 补。",
         "http://www.adslr.com/product/355.html"),
]


def blob(row) -> str:
    parts = [row.get("summary") or ""]
    parts.extend(value for _section, _name, value in row["fields"])
    return "\n".join(parts)


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    expected = {f"NET-{i:05d}" for i in range(2025, 2085)} - SKIPPED
    if len(ids) != 50 or len(set(ids)) != 50 or set(ids) != expected:
        raise RuntimeError(f"范围不对 {sorted(set(ids) ^ expected)}")
    if any(row["standard_id"] in SKIPPED for row in rows_all):
        raise RuntimeError("写了跳过的型号")
    text = {row["standard_id"]: blob(row) for row in rows_all}
    if "64个" not in text["NET-02045"] or "128个" in text["NET-02045"]:
        raise RuntimeError("VEC18G 抄了 128 个 AP")
    if "128个" not in text["NET-02046"] or "64个" in text["NET-02046"]:
        raise RuntimeError("VEC20G 抄了 64 个 AP")
    if "5个10/100/1000Mbps" not in text["NET-02075"] or "10Gbps" not in text["NET-02075"] or "16Gbps" in text["NET-02075"] or "8个" in text["NET-02075"]:
        raise RuntimeError("VS1005G+ 抄了 8 口")
    if "16Gbps" not in text["NET-02079"] or "5V/1A" not in text["NET-02079"] or "10Gbps" in text["NET-02079"] or "12V" in text["NET-02079"]:
        raise RuntimeError("VS1008G 抄了 5 口或 12V")
    if "5dBi" not in text["NET-02030"] or "3个10/100Mbps LAN" not in text["NET-02030"] or "7dBi" in text["NET-02030"] or "40台" in text["NET-02030"]:
        raise RuntimeError("VE602W 抄了加号款")
    if "7dBi" not in text["NET-02031"] or "2-4个10/100Mbps WAN" not in text["NET-02031"] or "5dBi" in text["NET-02031"] or "3个10/100Mbps LAN" in text["NET-02031"]:
        raise RuntimeError("VE602W+ 抄了无加号款")
    if "32MB" not in text["NET-02034"] or "320MHz" not in text["NET-02034"] or "1200Mbps" in text["NET-02034"] or "5dBi" in text["NET-02034"]:
        raise RuntimeError("VE760W 抄了加号款或 VE602W")
    if "3根" not in text["NET-02036"] or "2个10/100Mbps WAN" not in text["NET-02036"] or "2-4个" in text["NET-02036"] or "1200Mbps" in text["NET-02036"]:
        raise RuntimeError("VE982W 抄了 984")
    if "10/100/1000Mbps WAN" not in text["NET-02037"] or "3根" not in text["NET-02037"] or "1200Mbps" in text["NET-02037"] or "2根" in text["NET-02037"]:
        raise RuntimeError("VE984GW 抄了 W 或 GW+")
    if "1200Mbps" not in text["NET-02038"] or "4根" not in text["NET-02038"] or "4或2个1000Mbps" not in text["NET-02038"] or "3根" in text["NET-02038"]:
        raise RuntimeError("VE984GW+ 抄了无加号款")
    if "2-4个10/100Mbps WAN" not in text["NET-02039"] or "2根" not in text["NET-02039"] or "1200Mbps" in text["NET-02039"] or "1000Mbps" in text["NET-02039"] or "3根" in text["NET-02039"]:
        raise RuntimeError("VE984W 抄了 GW")
    if "30个" not in text["NET-02043"] or "60-100台" not in text["NET-02043"] or "15个" in text["NET-02043"] or "50台" in text["NET-02043"]:
        raise RuntimeError("VEC10G 抄了 VEC10H")
    if "15个" not in text["NET-02044"] or "50台" not in text["NET-02044"] or "30个" in text["NET-02044"] or "60-100" in text["NET-02044"] or "232×142" in text["NET-02044"]:
        raise RuntimeError("VEC10H 抄了 VEC10G")
    if "不可拆" not in text["NET-02049"] or "不超过5W" not in text["NET-02049"] or "64MB" in text["NET-02049"] or "3G" in text["NET-02049"] or "USB" in text["NET-02049"]:
        raise RuntimeError("VF16 抄了 VF35")
    if "64MB DDRII" not in text["NET-02051"] or "支持3G" not in text["NET-02051"] or "不可拆" in text["NET-02051"] or "不超过5W" in text["NET-02051"]:
        raise RuntimeError("VF35 抄了 VF16")
    if "80台" not in text["NET-02065"] or "不超过6W" not in text["NET-02065"] or "FLASH" in text["NET-02065"] or "400MHz" in text["NET-02065"] or "10/100Mbps" in text["NET-02065"]:
        raise RuntimeError("VR470G 抄了 480 或 4900")
    if "FLASH内存8MB" not in text["NET-02067"] or "80台" in text["NET-02067"] or "不超过6W" in text["NET-02067"] or "400MHz" in text["NET-02067"]:
        raise RuntimeError("VR480G 抄了 VR470G")
    if "10/100Mbps" not in text["NET-02068"] or "400MHz" not in text["NET-02068"] or "64MB" not in text["NET-02068"] or "128MB" in text["NET-02068"] or "1000Mbps" in text["NET-02068"]:
        raise RuntimeError("VR4900 抄了 G 款")
    if "10/100/1000Mbps" not in text["NET-02069"] or "128MB" not in text["NET-02069"] or "400MHz" in text["NET-02069"] or "64MB" in text["NET-02069"]:
        raise RuntimeError("VR4900G 抄了无 G 款")
    if "12V DC，500mA" not in text["NET-02080"] or "172×115×30" not in text["NET-02080"] or "16Gbps" in text["NET-02080"] or "5V/1A" in text["NET-02080"] or "10Gbps" in text["NET-02080"] or "5个" in text["NET-02080"]:
        raise RuntimeError("VS1008G+ 抄了白皮书")
    if "24个10/100Mbps" not in text["NET-02082"] or "4.8Gbps" not in text["NET-02082"] or "1000Mbps" in text["NET-02082"] or "16Gbps" in text["NET-02082"]:
        raise RuntimeError("VS1024T 抄了千兆款")
    for row in rows_all:
        if row["fields"] and row["disposition"] in {"待核", "仍未找到"}:
            raise RuntimeError(row["standard_id"])
        if row["disposition"] in {"待核", "仍未找到"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
        if row["rack"] is not None:
            raise RuntimeError(row["standard_id"])
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 4, "三方": 17, "待核": 4, "仍未找到": 25}:
        raise RuntimeError(counts)


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (source, relative) in PDFS.items():
        data = source.read_bytes()
        if not data.startswith(b"%PDF-") or len(data) < 10000:
            raise RuntimeError(relative)
        for root in PDF_ROOTS:
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or dest.read_bytes()[:5] != b"%PDF-":
                shutil.copyfile(source, dest)
        saved[key] = relative
    return saved


def dump_database() -> None:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        ["pg_dump", "-Fc", "-h", engine.url.host or "localhost", "-p", str(engine.url.port or 5432),
         "-U", engine.url.username or "device_inventory_user",
         "-d", engine.url.database or "device_inventory_ai_quote_test", "-f", str(dest)],
        check=True, env=env,
    )
    print("backup", dest)


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def apply(db: Session) -> None:
    check_lists()
    pdfs = install_pdfs()
    prices = {}
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r} {device.spec_product_id}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for standard_id in SKIPPED:
        kept = one(db, standard_id)
        if not kept.spec_product_id or kept.is_archived:
            raise RuntimeError(f"{standard_id} 不是已有规格")
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row["pdf"] else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = relative
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1518 or detail.cell(1518, 2).value != "NET-02024" or detail.cell(1469, 2).value != "NET-01928":
        raise SystemExit("明细边界不对")
    if third_ws.max_row != 311 or pending.max_row != 160 or alias.max_row != 31 or detail.cell(440, 5).value != "写法偏差改名":
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1518, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = PDFS[row["pdf"]][1] if row.get("pdf") else None
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    new_ids = [detail.cell(row, 2).value for row in range(1519, 1569)]
    if detail.max_row != 1568 or detail.cell(1519, 2).value != "NET-02025" or detail.cell(1568, 2).value != "NET-02084":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1519, 2).value} {detail.cell(1568, 2).value}")
    if [detail.cell(1518, col).value for col in range(1, 17)] != tail or third_added != 17 or pending_added != 4:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if any(standard_id in new_ids for standard_id in SKIPPED) or len(new_ids) != 50:
        raise SystemExit("跳过的型号被追加")
    if third_ws.max_row != 328 or pending.max_row != 164 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02025 至 NET-02084 跳过已有规格的 10 条后这 50 条：完全匹配 4，系列级参数 0，三方 17，仍未找到 25，待核 4，并入别名 0。后缀差一个字母的型号没有混抄。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()


if __name__ == "__main__":
    main()

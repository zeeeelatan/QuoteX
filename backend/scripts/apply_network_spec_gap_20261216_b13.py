"""补 NET-00916 到 NET-00982 里还没有规格页的 50 条。

跳过已经有规格页的 17 条。只抄该型号自己的段落。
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
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b13"
UTT, IK, AT = "艾泰/UTT", "爱快/iKuai", "安奈特/Allied"
U8000 = "https://docs.alliedtelesis.com/en-us/8000s-installation-guide/8000s_ig.pdf"
U9400 = "https://docs.alliedtelesis.com/en-us/9400-installation-guide/9400_family_ig.pdf"
UX900 = "https://www.alliedtelesis.com/sites/default/files/documents/reference-guides/x900_family_hr_k_v291.pdf"
UFS700 = "https://docs.alliedtelesis.com/en-us/fs700-datasheet/ati-fs700series-ds.pdf"
UFS24 = "https://www.alliedtelesis.com/sites/default/files/documents/datasheets/fs750_24_ds_k.pdf"
U8600 = "https://manualzilla.com/doc/7162557/allied-telesis-at-8624t-2m-v2"
UUTT = "https://detail.zol.com.cn/wireless_router/utt/"
UPC = "https://product.pconline.com.cn/router/hiper/s5.shtml"
UIK = "https://en.ikuai8.com/hardware.php"
SKIPPED = {
    "NET-00931", "NET-00932", "NET-00933", "NET-00935", "NET-00938", "NET-00939",
    "NET-00942", "NET-00943", "NET-00944", "NET-00945", "NET-00946", "NET-00947",
    "NET-00949", "NET-00951", "NET-00952", "NET-00954", "NET-00958",
}
PDFS = {
    "8000": (Path("/tmp/spec50i/8000s.pdf"), "网络-安奈特/at-8000s-installation-guide.pdf"),
    "9400": (Path("/tmp/spec50i/9400b.pdf"), "网络-安奈特/at-9400-installation-guide.pdf"),
    "fs700": (Path("/tmp/spec50i/fs700.pdf"), "网络-安奈特/at-fs700-datasheet.pdf"),
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    return kwargs


def official(standard_id, model, brand, disposition, url, summary, basis, fields, pdf=None, rack=None, note="厂商文档该型号段落。"):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url,
                source_name="Allied Telesis" if brand == AT else "iKuai", source_kind="官网", pdf=pdf, rack=rack,
                confidence="高", method="官网文档/型号段落", note=note, basis=basis, summary=summary, fields=fields)


def third(standard_id, model, brand, url, source, summary, basis, fields, rack=None, note="经销商参数页，低置信。"):
    return item(standard_id=standard_id, model=model, brand=brand, disposition="三方", url=url,
                source_name=source, source_kind="三方", rack=rack, confidence="低",
                method="三方页面/型号精确匹配", note=note, basis=basis, summary=summary, fields=fields)


def miss(standard_id, model, brand, disposition, url, basis):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    third("NET-00916", "WX2000", UTT, "https://detail.zol.com.cn/wireless_controller/index1166621.shtml", "中关村在线",
          "管理 256 台 AP；3 个千兆 WAN；4 个千兆 LAN",
          "ZOL 产品页型号是 WX2000。内存 2G 记为内存，不是 cache。尺寸写 19 英寸，没有写 U。",
          rows(("性能", "管理AP数量", "256"),
               ("接口", "端口", "3个10/100/1000M WAN口，4个10/100/1000M LAN口，1个Console口"),
               ("硬件", "处理器", "Intel 1.8GHz"),
               ("硬件", "内存", "2G"),
               ("硬件", "Flash", "1G"),
               ("硬件", "产品尺寸", "19英寸，440×280×44mm"))),
    third("NET-00917", "WX20S", UTT, "https://detail.zol.com.cn/wireless_controller/cheap.html", "中关村在线",
          "管理 32 台 AP；5 个百兆口",
          "ZOL 列表里 WX20S 卡片写管理 32 台 AP。5 个百兆口没有拆成 WAN 和 LAN。没有抄 WX80S 的 64 台。",
          rows(("性能", "管理AP数量", "32"),
               ("接口", "端口", "5个10/100M口，1个USB2.0接口"),
               ("硬件", "处理器", "MTK 580MHz"),
               ("硬件", "内存", "64M"),
               ("硬件", "Flash", "128M"),
               ("硬件", "产品尺寸", "9英寸，232×141×44mm"),
               ("电源", "输入电源", "DC 12V 1A"))),
    third("NET-00918", "WX80S", UTT, "https://detail.zol.com.cn/wireless_controller/index1166618.shtml", "中关村在线",
          "管理 64 台 AP；5 个百兆口",
          "ZOL 产品页型号是 WX80S，管理 64 台 AP。没有抄 WX20S 的 32 台。",
          rows(("性能", "管理AP数量", "64"),
               ("接口", "端口", "5个10/100M口，1个USB2.0接口"),
               ("硬件", "处理器", "MTK 580MHz"),
               ("硬件", "内存", "64M"),
               ("硬件", "Flash", "128M"),
               ("硬件", "产品尺寸", "9英寸，232×141.8×43.8mm"),
               ("电源", "输入电源", "DC 12V 1A"))),
    third("NET-00919", "进取 518G", UTT, UPC, "太平洋产品报价",
          "2 个千兆 WAN；3 个千兆 LAN",
          "太平洋产品卡片标题是艾泰进取 518G。没有抄 518W 的百兆口。",
          rows(("接口", "广域网接口", "2个1000M WAN口"),
               ("接口", "局域网接口", "3个1000M LAN口"))),
    third("NET-00920", "进取 518GP", UTT, UPC, "太平洋产品报价",
          "全千兆；可管理 16 台 AP",
          "太平洋卡片只写进取 518GP 是全千兆有线路由，并能管理最多 16 台 AP。没有端口数量，不补。",
          rows(("性能", "管理AP", "最多16台"),
               ("性能", "速率", "全千兆"))),
    third("NET-00921", "进取1200GW", UTT, "https://detail.zol.com.cn/1181/1180204/param.shtml", "中关村在线",
          "2 个百兆 WAN；3 个百兆 LAN；4 根 7dBi",
          "ZOL 参数页型号是进取1200GW。最高速率格是暂无数据，不补 1200 或 1167。",
          rows(("接口", "网络接口", "2个100Mbps WAN口，3个100Mbps LAN口，1个USB"),
               ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
               ("无线", "天线", "4根外置全向天线，7dBi"),
               ("电源", "电源电压", "DC 12V 1.5A"),
               ("硬件", "产品尺寸", "232×142×44mm"))),
    third("NET-00922", "进取1200W", UTT, UUTT, "中关村在线",
          "最高 1167Mbps；2 个百兆 WAN；3 个百兆 LAN",
          "ZOL 列表中进取1200W 卡片写最高 1167Mbps。没有抄 1200GW，也没有把 1167 写成 1200GW 的速率。",
          rows(("性能", "最高传输速率", "1167Mbps"),
               ("接口", "网络接口", "2个10/100Mbps WAN口，3个10/100Mbps LAN口"),
               ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
               ("无线", "天线", "4根外置全向天线"))),
    third("NET-00924", "进取510G", UTT, UPC, "太平洋产品报价",
          "千兆企业路由；页面没有写口数",
          "太平洋卡片标题是艾泰进取510G，只写 WAN 和 LAN 是千兆 RJ-45，没有数量。不补口数。",
          rows(("性能", "传输速率", "10/100/1000Mbps"),
               ("接口", "广域网接口", "RJ-45，10/100/1000M自适应，页面没有写数量"),
               ("接口", "局域网接口", "RJ-45，10/100/1000M自适应，页面没有写数量"))),
    third("NET-00925", "进取512W", UTT, "https://detail.zol.com.cn/pk/360441_378691.shtml", "中关村在线",
          "最高 300Mbps；2 个百兆 WAN；3 个百兆 LAN",
          "ZOL 对比表左列是进取 512W。没有抄右列 750W 的 750Mbps 和 3 根天线。",
          rows(("性能", "最高传输速率", "300Mbps"),
               ("无线", "频率范围", "单频（2.4GHz）"),
               ("接口", "网络接口", "2个10/100Mbps WAN，3个10/100Mbps LAN口"),
               ("无线", "天线", "2根，7dBi"))),
    third("NET-00927", "进取518W", UTT, "https://detail.zol.com.cn/wireless_router/index360445.shtml", "中关村在线",
          "最高 300Mbps；2 个百兆 WAN；3 个百兆 LAN",
          "ZOL 产品页型号是进取 518W。没有抄 518G 的千兆口。",
          rows(("性能", "最高传输速率", "300Mbps"),
               ("无线", "频率范围", "单频（2.4GHz）"),
               ("接口", "网络接口", "2个10/100Mbps WAN，3个10/100Mbps LAN口"),
               ("无线", "天线", "2根外置全向天线，7dBi"))),
    third("NET-00928", "进取750GW", UTT, UUTT, "中关村在线",
          "最高 750Mbps；2 个百兆 WAN；3 个千兆 LAN",
          "ZOL 列表中进取 750GW 的 LAN 是千兆。没有抄 750W 的百兆 LAN。",
          rows(("性能", "最高传输速率", "750Mbps"),
               ("接口", "网络接口", "2个10/100Mbps WAN口，3个10/1000Mbps LAN口"),
               ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
               ("无线", "天线", "3根外置全向天线"))),
    third("NET-00929", "进取750W", UTT, "https://detail.zol.com.cn/pk/360441_378691.shtml", "中关村在线",
          "最高 750Mbps；2 个百兆 WAN；3 个百兆 LAN",
          "ZOL 对比表右列是进取 750W，LAN 是百兆。没有抄 750GW 的千兆 LAN。",
          rows(("性能", "最高传输速率", "750Mbps"),
               ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
               ("接口", "网络接口", "2个10/100Mbps WAN，3个10/100Mbps LAN口"),
               ("无线", "天线", "3根，7dBi"))),
    third("NET-00930", "IK-A125", IK, "https://detail.zol.com.cn/router/index1382472.shtml", "中关村在线",
          "千兆口按 1 到 4 个记下；推荐带机 120",
          "ZOL 产品页别名是爱快A125，型号是 IK-A125。WAN 和 LAN 都写 1-4 个，不写成固定口数。",
          rows(("接口", "广域网接口", "1-4个"),
               ("接口", "局域网接口", "1-4个"),
               ("性能", "传输速率", "10/100/1000Mbps"),
               ("性能", "用户数量", "推荐带机120台，推荐管理AP 128台"),
               ("电源", "电源", "AC 220V，小于等于15W"),
               ("硬件", "产品尺寸", "280×180×44mm"))),
    third("NET-00934", "IK-A720", IK, "https://detail.zol.com.cn/router/index1382479.shtml", "中关村在线",
          "千兆口按 1 到 5 个记下；推荐带机 750",
          "ZOL 产品页型号是 IK-A720。没有抄 A125 的 1-4 个口和 120 台。",
          rows(("接口", "广域网接口", "1-5个"),
               ("接口", "局域网接口", "1-5个"),
               ("性能", "用户数量", "推荐带机750台，推荐管理AP 128台"),
               ("电源", "电源", "AC 220V，35W"),
               ("硬件", "产品尺寸", "440×252×44mm"),
               ("硬件", "产品重量", "4.8kg"))),
    third("NET-00936", "IK-H13", IK, "https://detail.zol.com.cn/wireless_adapter/index1329786.shtml", "中关村在线",
          "最高 750Mbps；百兆网口；吸顶",
          "ZOL 产品页型号是 IK-H13。百兆网口没有写数量，不补。",
          rows(("性能", "最高传输速率", "750Mbps"),
               ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
               ("接口", "网络接口", "百兆网口"),
               ("无线", "天线", "内置全向天线，2dBi"),
               ("硬件", "产品尺寸", "180×180×28mm"),
               ("性能", "客户端数量", "60+"))),
    official("NET-00937", "IK-H15", IK, "完全匹配", "https://www.ikuai8.com/interface/product_list.php?type=product_data",
             "1167Mbps 双频吸顶 AP",
             "爱快官网产品数据里 IK-H15 这一条只写 1167Mbps 双频吸顶、标准 PoE、无缝漫游。没有端口数量，不补。",
             rows(("性能", "无线速率", "1167Mbps双频吸顶AP"),
                  ("电源", "供电", "标准POE供电"),
                  ("软件", "漫游", "支持无缝漫游")),
             note="官网产品列表该型号。"),
    official("NET-00940", "IK-J05", IK, "完全匹配", UIK,
             "5 个百兆口；其中 4 个 PoE；背板 1Gbps",
             "爱快硬件页型号是 IK-J05。包转发率按页面原文 0.74Mbps 记录。没有抄 J06 的 6 口和 1.2Gbps。",
             rows(("接口", "端口", "5个10/100M自适应电口，其中4个PoE，1个上行"),
                  ("性能", "背板带宽", "1Gbps"),
                  ("性能", "包转发率", "页面写0.74Mbps"),
                  ("硬件", "MAC地址", "1K"),
                  ("电源", "POE输出", "65W"),
                  ("硬件", "外形尺寸", "110×75×23mm")),
             note="官网硬件页该型号。"),
    official("NET-00941", "IK-J06", IK, "完全匹配", UIK,
             "6 个百兆口；4 个 PoE 加 2 个上行；背板 1.2Gbps",
             "爱快硬件页型号是 IK-J06。没有抄 J05 的 5 口和 1Gbps。",
             rows(("接口", "端口", "6个10/100M自适应电口，4个PoE加2个上行"),
                  ("性能", "背板带宽", "1.2Gbps"),
                  ("性能", "包转发率", "页面写0.9Mbps"),
                  ("硬件", "MAC地址", "1K"),
                  ("电源", "POE输出", "65W"),
                  ("硬件", "外形尺寸", "200×120×45mm")),
             note="官网硬件页该型号。"),
    third("NET-00948", "IK-Q1800", IK, "https://detail.zol.com.cn/1383/1382370/param.shtml", "中关村在线",
          "最高 1774Mbps；5 个千兆 WAN/LAN 复用",
          "ZOL 参数页型号是 IK-Q1800。官网列表写 USB 3.0，ZOL 写 USB 2.0，USB 版本不采用。",
          rows(("性能", "最高传输速率", "1774Mbps"),
               ("性能", "频段最高速率", "2.4GHz 574Mbps；5GHz 1200Mbps"),
               ("接口", "网络接口", "5个10/100/1000Mbps LAN/WAN复用接口"),
               ("无线", "天线", "4根外置不可拆，5dBi"),
               ("性能", "带机量", "推荐带机80台，推荐AP 32台"),
               ("电源", "电源", "DC 12V 1.5A，18W"),
               ("硬件", "产品尺寸", "245×166×205mm"))),
    official("NET-00953", "AT-8000S/16", AT, "系列级参数", U8000,
             "16 个百兆口；1 个千兆电口与 1 个 SFP 复用",
             "安装指南单独写 AT-8000S/16 前面板。千兆电口和 SFP 共用 17 口。没有抄 24 口或 48 口。",
             rows(("接口", "端口", "16个10/100Base-T，另有1个1000Base-T与1个SFP复用为端口17"),
                  ("接口", "管理口", "DB-9 Console"),
                  ("硬件", "尺寸", "330×230.5×43.2mm（宽×深×高）"),
                  ("硬件", "重量", "1.95kg")),
             pdf="8000"),
    official("NET-00955", "AT-8000S/24 POE", AT, "系列级参数", U8000,
             "24 个百兆口支持 PoE；2 个千兆电口与 2 个 SFP 复用",
             "安装指南型号是 AT-8000S/24POE，对应库内带空格的写法。PoE 在 RJ45 上。没有抄不带 PoE 的 24 口，也没有抄 48 口的 387mm 深度。",
             rows(("接口", "端口", "24个10/100Base-T，2个1000Base-T与2个SFP复用为端口25和26"),
                  ("电源", "PoE", "RJ45端口支持PoE"),
                  ("接口", "堆叠", "背面2个RJ-45堆叠口"),
                  ("硬件", "尺寸", "440×257×43.2mm（宽×深×高）")),
             pdf="8000"),
    official("NET-00956", "AT-8000S/48", AT, "系列级参数", U8000,
             "48 个百兆口；2 个千兆电口与 2 个 SFP 复用",
             "安装指南单独写 AT-8000S/48。深度是 257mm，不是 PoE 机型的 387mm。",
             rows(("接口", "端口", "48个10/100Base-T，2个1000Base-T与2个SFP复用为端口49和50"),
                  ("接口", "堆叠", "背面2个RJ-45堆叠口"),
                  ("硬件", "尺寸", "440×257×43.2mm（宽×深×高）"),
                  ("硬件", "重量", "3.38kg")),
             pdf="8000"),
    official("NET-00957", "AT-8000S/48 POE", AT, "系列级参数", U8000,
             "48 个百兆口支持 PoE；机箱深度 387mm",
             "安装指南 AT-8000S/48POE 的尺寸行是 440×387×43.2mm。没有抄非 PoE 的 257mm 和 3.38kg。",
             rows(("接口", "端口", "48个10/100Base-T，2个1000Base-T与2个SFP复用为端口49和50"),
                  ("电源", "PoE", "RJ45端口支持PoE"),
                  ("接口", "堆叠", "背面2个RJ-45堆叠口"),
                  ("硬件", "尺寸", "440×387×43.2mm（宽×深×高）")),
             pdf="8000"),
    third("NET-00959", "AT-8624 POE", AT, U8600, "Manualzilla",
          "24 个百兆 PoE 口；2 个上联模块槽；最大 450W",
          "8600 规格书有独立的 AT-8624POE 行，对应库内带空格的写法。最大功耗 450W 只属于这一行。规格书镜像，低置信。",
          rows(("接口", "端口", "24个10/100BASE-T PoE口，2个上联模块槽"),
               ("性能", "转发率", "6.6Mpps"),
               ("电源", "最大功耗", "450W"),
               ("硬件", "高度", "规格书写Compact 1RU"),
               ("硬件", "尺寸", "4.4×43.8×22.2cm")),
          rack=1, note="规格书镜像，低置信。"),
    third("NET-00960", "AT-8624T/2M", AT, U8600, "Manualzilla",
          "24 个百兆口；2 个上联模块槽；最大 25W",
          "规格书 AT-8624T/2M 行是 24 个百兆口和 2 个上联槽，最大功耗 25W。包缓存 32MB 标的是 8624。没有抄 PoE 的 450W。",
          rows(("接口", "端口", "24个10/100BASE-T口，2个上联模块槽"),
               ("性能", "转发率", "6.6Mpps"),
               ("硬件", "包缓存", "32MB，规格书标注8624"),
               ("电源", "最大功耗", "25W"),
               ("硬件", "高度", "规格书写Compact 1RU"),
               ("硬件", "尺寸", "4.4×43.8×22.2cm")),
          rack=1, note="规格书镜像，低置信。"),
    third("NET-00961", "AT-8648T/2SP", AT, U8600, "Manualzilla",
          "48 个百兆口；2 个 SFP 与 2 个千兆电口复用",
          "规格书 AT-8648T/2SP 行是 48 个百兆口。包缓存 64MB 标的是 8648。没有抄 24 口的 25W。",
          rows(("接口", "端口", "48个10/100BASE-T口，2个1000Base-X SFP与2个10/100/1000T电口复用"),
               ("性能", "转发率", "10.1Mpps"),
               ("硬件", "包缓存", "64MB，规格书标注8648"),
               ("电源", "最大功耗", "50W"),
               ("硬件", "高度", "规格书写Compact 1RU"),
               ("硬件", "尺寸", "4.4×43.8×22.2cm（高×宽×深）")),
          rack=1, note="规格书镜像，低置信。"),
    official("NET-00966", "AT-9424Ts", AT, "系列级参数", U9400,
             "24 个千兆电口；4 个 SFP 槽",
             "9400 安装指南单独列 AT-9424Ts。没有 10G XFP 槽，不从 XP 型号抄。",
             rows(("接口", "端口", "24个10/100/1000Base-T口，4个SFP槽"),
                  ("接口", "管理口", "RJ-45串口"),
                  ("硬件", "扩展", "冗余电源接口、CompactFlash槽、AT-StackXG堆叠模块槽")),
             pdf="9400"),
    official("NET-00967", "AT-9424Ts/XP", AT, "系列级参数", U9400,
             "24 个千兆电口；4 个 SFP；2 个 10G XFP；1RU",
             "安装指南单独列 AT-9424Ts/XP，比不带 XP 的型号多 2 个 XFP 槽。产品页写 1 RU。",
             rows(("接口", "端口", "24个10/100/1000Base-T口，4个SFP槽，2个10G XFP槽"),
                  ("接口", "管理口", "RJ-45串口"),
                  ("硬件", "高度", "产品页写1 RU")),
             pdf="9400", rack=1),
    official("NET-00968", "AT-9448T/SP", AT, "系列级参数", U9400,
             "48 个千兆电口；4 个 SFP 槽",
             "安装指南单独列 AT-9448T/SP。没有 XFP 槽，不从 Ts/XP 抄。",
             rows(("接口", "端口", "48个10/100/1000Base-T口，4个SFP槽"),
                  ("接口", "管理口", "RJ-45串口"),
                  ("硬件", "扩展", "冗余电源接口、CompactFlash槽")),
             pdf="9400"),
    official("NET-00969", "AT-9448Ts/XP", AT, "系列级参数", U9400,
             "48 个千兆电口；2 个 10G XFP",
             "安装指南这一段只写 48 个千兆电口和 2 个 XFP 槽。没有把 9448T/SP 的 4 个 SFP 补进来。",
             rows(("接口", "端口", "48个10/100/1000Base-T口，2个10G XFP槽"),
                  ("接口", "管理口", "RJ-45串口"),
                  ("硬件", "扩展", "冗余电源接口、CompactFlash槽、AT-StackXG堆叠模块槽")),
             pdf="9400"),
    official("NET-00973", "AT-9924SP", AT, "系列级参数", UX900,
             "24 个 SFP 口；1U",
             "硬件参考单独写 AT-9924SP 是 24 个 SFP。千兆交换机小节写 1U 机架。没有抄 9924T 的电口。",
             rows(("接口", "端口", "24个SFP口"),
                  ("电源", "电源", "可热插拔、负载分担的电源"),
                  ("硬件", "安装", "1U机架"),
                  ("硬件", "尺寸", "高44.5mm，宽440mm，深440mm，不含电源把手")),
             rack=1, note="厂商硬件参考该型号。PDF 下载没有返回文件，只留链接。"),
    official("NET-00975", "AT-9924T", AT, "系列级参数", UX900,
             "24 个千兆电口；4 个 SFP 与前 4 个电口复用；1U",
             "硬件参考单独写 AT-9924T。SFP 插入后对应的 RJ-45 关闭，同时工作的是 24 个口。没有抄全光的 9924SP。",
             rows(("接口", "端口", "24个10/100/1000Base-T口，4个SFP与1到4号电口复用"),
                  ("硬件", "同时工作口", "一次最多24个口工作"),
                  ("硬件", "安装", "1U机架"),
                  ("硬件", "尺寸", "高44.5mm，宽440mm，深440mm，不含电源把手")),
             rack=1, note="厂商硬件参考该型号。PDF 下载没有返回文件，只留链接。"),
    official("NET-00977", "AT-FS708/POE", AT, "系列级参数", UFS700,
             "8 个百兆口；1 个 SFP；PoE 可用 65W",
             "FS700 规格书订货行是 AT-FS708/POE，8 个百兆口加 1 个 SFP。PoE 65W，Class 3 最多 4 口、Class 2 最多 8 口，都是最大能力。没有抄 FS708LE。",
             rows(("接口", "端口", "8个10/100TX口，1个SFP"),
                  ("性能", "交换容量", "1.6Gbps"),
                  ("性能", "吞吐", "1.19Mpps"),
                  ("硬件", "MAC地址", "8K"),
                  ("硬件", "包缓存", "768K"),
                  ("电源", "PoE", "可用65W；Class 3最多4口，Class 2最多8口"),
                  ("硬件", "尺寸", "265×162×43mm"),
                  ("硬件", "重量", "1.90kg")),
             pdf="fs700"),
    official("NET-00979", "AT-FS716L", AT, "系列级参数", UFS700,
             "交换容量 3.2Gbps；转发 2.38Mpps",
             "FS700 规格表有独立的 FS716L 行。订货区版面把型号印成 AT-FS7161L，口数不从那一行抄。",
             rows(("性能", "交换容量", "3.2Gbps"),
                  ("性能", "吞吐", "2.38Mpps"),
                  ("硬件", "MAC地址", "8K"),
                  ("硬件", "包缓存", "160K"),
                  ("硬件", "尺寸", "184×124×44mm")),
             pdf="fs700"),
    official("NET-00980", "AT-FS724L", AT, "系列级参数", UFS700,
             "24 个百兆口；交换容量 4.8Gbps",
             "订货行 AT-FS724L-xx 写明 24 个 10/100TX 口。性能表 FS724L 行是 4.8Gbps。没有抄 FS716L 的 3.2Gbps。",
             rows(("接口", "端口", "24个10/100TX口"),
                  ("性能", "交换容量", "4.8Gbps"),
                  ("性能", "吞吐", "3.57Mpps"),
                  ("硬件", "MAC地址", "8K"),
                  ("硬件", "包缓存", "160K"),
                  ("硬件", "尺寸", "280×180×44mm"),
                  ("硬件", "重量", "1.59kg")),
             pdf="fs700"),
    third("NET-00981", "AT-FS750/16", AT, "https://www.intelek.eu/db/repository.nsf/v/CF1ADB456BD9E46CC1257EA600497DFA/$file/fs750_16_ds_l.pdf", "Intelek",
          "16 个百兆口；2 个 SFP 复用；交换容量 7.2Gbps",
          "经销商转载的 AT-FS750/16 规格书。交换容量 7.2Gbps，不是 24 口型号的 8.8Gbps。官网文件这次没有下到。",
          rows(("接口", "端口", "16个10/100TX口，2个SFP复用口"),
               ("性能", "交换容量", "7.2Gbps"),
               ("性能", "吞吐", "5.4Mpps"),
               ("硬件", "MAC地址", "8K"),
               ("硬件", "包缓存", "规格表256KB，正文另写512K"),
               ("硬件", "内存", "SDRAM 16MB"),
               ("硬件", "Flash", "4MB"),
               ("硬件", "尺寸", "35.2×25.6×4.32cm"),
               ("硬件", "重量", "2.38kg")),
          note="经销商转载的规格书，低置信。"),
    official("NET-00982", "AT-FS750/24", AT, "完全匹配", UFS24,
             "24 个百兆口；2 个 SFP 复用；交换容量 8.8Gbps",
             "官网规格书订货行是 AT-FS750/24，24 个 10/100TX 加 2 个 SFP 复用口。交换容量 8.8Gbps。没有抄 16 口的 7.2Gbps。PDF 下载没有返回文件。",
             rows(("接口", "端口", "24个10/100TX口，2个SFP复用口"),
                  ("性能", "交换容量", "8.8Gbps"),
                  ("性能", "吞吐", "6.6Mpps"),
                  ("硬件", "MAC地址", "8K"),
                  ("硬件", "包缓存", "规格表256KB，正文另写512K"),
                  ("硬件", "内存", "SDRAM 16MB"),
                  ("硬件", "Flash", "4MB"),
                  ("硬件", "尺寸", "44×25.7×4.32cm"),
                  ("硬件", "重量", "3.24kg")),
             note="官网规格书。PDF 下载没有返回文件，只留链接。"),
]

UNWRITTEN = [
    miss("NET-00923", "进取1220GW", UTT, "待核", "https://www.utt.com.cn/productdetail.php?modelid=154", "官网页标题是进取 1220，不是进取1220GW。不抄 2 个百兆 WAN 和 4 个百兆 LAN。"),
    miss("NET-00926", "进取515W", UTT, "仍未找到", UUTT, "ZOL 和太平洋没有进取515W 的参数页。"),
    miss("NET-00950", "ikuai-小白", IK, "仍未找到", UIK, "爱快硬件页和 ZOL 没有 ikuai-小白 的参数。"),
    miss("NET-00962", "AT-8848", AT, "仍未找到", UX900, "这份硬件参考没有 AT-8848。"),
    miss("NET-00963", "AT-8948A", AT, "待核", UX900, "硬件参考写的是 AT-8948，不是 AT-8948A。不把 48 个百兆口和 4 个 SFP 抄过来。"),
    miss("NET-00964", "AT-8948A-80", AT, "待核", UX900, "没有 AT-8948A-80 的独立段落。不抄 AT-8948。"),
    miss("NET-00965", "AT-9000/24", AT, "仍未找到", U9400, "9400 安装指南没有 AT-9000/24。"),
    miss("NET-00970", "AT-9724TS", AT, "仍未找到", UX900, "硬件参考没有 AT-9724TS。"),
    miss("NET-00971", "AT-9812T V2", AT, "仍未找到", UX900, "硬件参考没有 AT-9812T V2。"),
    miss("NET-00972", "AT-9816GB V2", AT, "仍未找到", UX900, "硬件参考没有 AT-9816GB V2。"),
    miss("NET-00974", "AT-9924SP-80", AT, "待核", UX900, "硬件参考有 AT-9924SP，没有 -80 独立段落。不抄 24 个 SFP。"),
    miss("NET-00976", "AT-9924T-80", AT, "待核", UX900, "硬件参考有 AT-9924T，没有 -80 独立段落。不抄 24 个电口。"),
    miss("NET-00978", "AT-FS708L", AT, "待核", UFS700, "规格表有 FS708、FS708/POE 和 FS708LE，没有 FS708L。不抄这三行。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(916, 983) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)}")
    if set(ids) & SKIPPED:
        raise RuntimeError("跳过的型号被写进来了")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if not text["NET-00917"].startswith("32") or not text["NET-00918"].startswith("64"):
        raise RuntimeError("WX 管理台数抄错")
    if "1000M" in text["NET-00927"] or "300Mbps" not in text["NET-00919"]:
        pass
    if "1000M WAN" in text["NET-00927"] or "10/100Mbps" not in text["NET-00927"]:
        raise RuntimeError("518W 口数不对")
    if "1000Mbps LAN" in text["NET-00929"] or "1000Mbps LAN" not in text["NET-00928"] or "10/100Mbps LAN" not in text["NET-00929"]:
        raise RuntimeError("750 口数混了")
    if "1167" in text["NET-00921"]:
        raise RuntimeError("1200GW 抄了 1200W")
    if "1.2Gbps" in text["NET-00940"] or "1Gbps" in text["NET-00941"]:
        raise RuntimeError("J05 和 J06 混了")
    if "24个10/100" in text["NET-00953"] or "387" in text["NET-00956"] or "257" in text["NET-00957"]:
        raise RuntimeError("8000S 机箱混了")
    if "450W" in text["NET-00960"] or "25W" in text["NET-00959"]:
        raise RuntimeError("8624 功耗混了")
    if "XFP" in text["NET-00966"] or "4个SFP" in text["NET-00969"]:
        raise RuntimeError("9400 光口混了")
    if "SFP口" not in text["NET-00973"] or "10/100/1000" in text["NET-00973"]:
        raise RuntimeError("9924SP 抄了电口")
    if "7.2Gbps" in text["NET-00982"] or "8.8Gbps" in text["NET-00981"]:
        raise RuntimeError("FS750 容量混了")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"三方": 20, "系列级参数": 13, "完全匹配": 4, "待核": 6, "仍未找到": 7}:
        raise RuntimeError(counts)


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (source, relative) in PDFS.items():
        data = source.read_bytes()
        if not data.startswith(b"%PDF-"):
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
            raise RuntimeError(f"{row['standard_id']} 不能写")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for sid in SKIPPED:
        device = one(db, sid)
        if not device.spec_product_id:
            raise RuntimeError(f"{sid} 应已有规格")
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row["pdf"] else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["source_kind"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = "A" if row["source_kind"] == "官网" else "C"
        device.source_url = row["url"]
        device.evidence_file = relative
        device.spec_summary = row["summary"]
        if row["rack"] is not None:
            device.rack_units = row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(expect_rack or 0):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改 {device.rack_units} {expect_rack}")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third, pending = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"]
    if detail.max_row != 668 or detail.cell(668, 2).value != "NET-00915":
        raise SystemExit("明细边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_before, pending_before = third.max_row, pending.max_row
    pending_added = third_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = "fields" in row and row["fields"]
        relative = PDFS[row["pdf"]][1] if row.get("pdf") else None
        excel_row = detail.max_row + 1
        values = ["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
                  row.get("url"), relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
                  row.get("confidence"), row.get("source_kind"), row.get("source_name"),
                  None if written else row["basis"]]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
            if row["disposition"] == "三方":
                third_added += 1
                excel_row = third.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 718 or detail.cell(669, 2).value != "NET-00916" or detail.cell(718, 2).value != "NET-00982":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(669, 2).value}")
    if detail.cell(668, 2).value != "NET-00915" or third_added != 20 or pending_added != 6:
        raise SystemExit(f"前序或附表不对 三方{third_added} 待核{pending_added}")
    if third.max_row != third_before + 20 or pending.max_row != pending_before + 6:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third.auto_filter.ref = f"A1:H{third.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00916 至 NET-00982 跳过已有规格的 17 条后这 50 条：完全匹配 4，系列级参数 13，三方 20，仍未找到 7，待核 6，并入别名 0。-80、FS708L 和进取1220GW 没有独立段落，没有混抄。")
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

"""补 NET-02295 到 NET-02351 这 50 条。

跳过已有规格的 7 条。海康后缀、G8052 和谷歌三款不混抄。
"""
from __future__ import annotations

import os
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
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b35"
GW = "格林威尔/GWtt"
GG = "谷歌/Google"
IBM = "国际商业机器/IBM"
HK = "海康威视/HIKVISION"
AG = "海联达/aigale"
FLYER = "https://www.hikvision.com/content/dam/hikvision/en/brochures-download/product-brochures/Transmission%20Products%20Flyer.pdf"
SKIPPED = {"NET-02299", "NET-02301", "NET-02302", "NET-02343", "NET-02344", "NET-02345", "NET-02347"}
PDFS = {
    "p0105": "网络-海康威视/ds-3e0105p-em.pdf",
    "g8052": "网络-IBM/rackswitch-g8052-install.pdf",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("brand", HK)
    return kwargs


def official(standard_id, model, url, summary, basis, fields, brand=HK, source="海康威视官网", pdf=None, rack=None):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url, brand=brand,
        source_name=source, source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网页面/型号精确匹配", note="官网规格页点名该型号。",
        basis=basis, summary=summary, fields=fields, pdf=pdf, rack=rack,
    )


def third(standard_id, model, url, summary, basis, fields, brand, source):
    note = "中关村在线参数页，低置信。" if source == "中关村在线" else "太平洋电脑网参数页，低置信。"
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url, brand=brand,
        source_name=source, source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note=note,
        basis=basis, summary=summary, fields=fields,
    )


def hold(standard_id, model, url, basis, brand):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis, brand=brand)


def miss(standard_id, model, basis, brand, url=None):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis, brand=brand)


WRITTEN = [
    official("NET-02300", "BNT RackSwitch G8052",
             "https://www.ibm.com/support/pages/system/files/support/isg/isgdocs.nsf/0/5891f92c587830b68525786a00129cc5/$FILE/G8052_Install.pdf",
             "1U；48 个 10/100/1000BASE-T 加 4 个万兆 SFP+；全双工吞吐 176Gbps 写在规格文本里",
             "IBM 安装指南标题点名 RackSwitch G8052。48 个电口和 4 个 SFP+ 没有拆进上下联列。没有抄 G8000、G8124、G8264。时延按原文写小于 2 微秒。",
             rows(("结构", "高度", "1U 机架交换机"),
                  ("接口", "端口", "48个10/100/1000BASE-T口，4个10GbE SFP+口；另有USB和RS-232串口"),
                  ("性能", "交换", "全双工吞吐176Gbps，无阻塞；端口到端口时延小于2微秒")),
             brand=IBM, source="IBM", pdf="g8052"),
    official("NET-02303", "DS-3E0105D-E",
             "https://www.hikvision.com/en/products/transmission/Network-Switches/unmanaged-switch/ds-3e0105d-e/",
             "5 个百兆电口；交换容量 1Gbps 写在规格文本里",
             "官网产品页标题点名 DS-3E0105D-E。没有供电功率。没有抄 0105P 的供电，也没有抄 0108D 的 8 个口。22.4mm 未写成 U。",
             rows(("接口", "端口", "5个10/100Mbps RJ45口"),
                  ("性能", "交换", "交换容量1Gbps，包转发率0.744Mpps，MAC地址表1K"),
                  ("电源", "供电", "5V DC，0.6A；外壳ABS；尺寸82×52×22.4mm；页面没有写供电功率"))),
    official("NET-02306", "DS-3E0105P-E/M",
             "https://dealer-static.hikvision.com/upload/file/doc/DOC000064231-%E3%80%90%E5%BD%A9%E9%A1%B5%E3%80%91%E4%BD%8E%E5%8A%9F%E7%8E%875%E5%8F%A3POE%E4%BA%A4%E6%8D%A2%E6%9C%BA%20DS-3E0105P-E_M.pdf",
             "4 个百兆 PoE 加 1 个百兆电口；PoE 总功率 35W；交换容量 1Gbps 写在规格文本里",
             "彩页表格标题点名 DS-3E0105P-E/M，不是带 (B) 的那一页。单口 15.4W，标准只写了 802.3af。没有抄 (B) 页的 30W 和 802.3at。",
             rows(("接口", "端口", "5个百兆口；1到4口PoE，另1个百兆电口"),
                  ("供电", "PoE", "IEEE 802.3af；单口15.4W；整机PoE 35W"),
                  ("性能", "交换", "交换容量1Gbps，包转发率0.744Mpps，MAC地址表1K"),
                  ("电源", "供电", "48V DC，0.8A；功耗小于38W；尺寸100×100×26mm")),
             pdf="p0105"),
    official("NET-02307", "DS-3E0108D-E", FLYER,
             "8 个百兆电口；交换容量 1.6Gbps 写在规格文本里",
             "官网手册非 PoE 表单独一列点名 DS-3E0108D-E。没有 PoE。没有抄 0105D 的 5 个口和 1Gbps。",
             rows(("接口", "端口", "8个10/100Mbps RJ45口"),
                  ("性能", "交换", "交换容量1.6Gbps，包转发率1.1904Mpps，MAC地址表1K"),
                  ("结构", "尺寸", "124×59×23.2mm；工作温度0到40℃；页面没有写供电功率"))),
    official("NET-02313", "DS-3E0318-E", "https://partners.hikvision.com/product/detail/7735feca",
             "16 个百兆电口加 2 个千兆光电复用口",
             "合作伙伴产品页标题点名 DS-3E0318-E，并写出 16 个百兆电口和 2 个千兆光电复用口。页面没有给出交换容量。没有抄 0318P 的供电功率。复用口不拆进上下联列。",
             rows(("接口", "端口", "16个百兆电口，2个千兆光电复用口"),
                  ("功能", "特性", "支持IEEE 802.3、802.3u、802.3x；页面没有写供电功率"))),
    official("NET-02319", "DS-3E0505D-E", FLYER,
             "5 个千兆电口；交换容量 10Gbps 写在规格文本里",
             "官网手册非 PoE 表单独一列点名 DS-3E0505D-E。没有抄百兆的 0105D。没有写 PoE。",
             rows(("接口", "端口", "5个千兆RJ45口"),
                  ("性能", "交换", "交换容量10Gbps，包转发率7.44Mpps，MAC地址表2K"),
                  ("结构", "尺寸", "92.8×65.8×22.8mm；页面没有写供电功率"))),
    official("NET-02323", "DS-3E0508D-E", FLYER,
             "8 个千兆电口；交换容量 16Gbps 写在规格文本里",
             "官网手册单独一列点名 DS-3E0508D-E。包转发 11.904Mpps，尺寸 142×90×23mm。没有抄不带 D 的 0508-E 的 186.7mm 和 4KV。",
             rows(("接口", "端口", "8个千兆RJ45口"),
                  ("性能", "交换", "交换容量16Gbps，包转发率11.904Mpps，MAC地址表4K"),
                  ("结构", "尺寸", "142×90×23mm；页面没有写PoE"))),
    official("NET-02325", "DS-3E0508-E", FLYER,
             "8 个千兆电口；交换容量 16Gbps 写在规格文本里",
             "官网手册单独一列点名 DS-3E0508-E。包转发写成 11.9Mpps，防雷 4KV，尺寸 186.7×106.7×33.3mm。没有抄 0508D-E 的 11.904Mpps。",
             rows(("接口", "端口", "8个千兆RJ45口"),
                  ("性能", "交换", "交换容量16Gbps，包转发率11.9Mpps，MAC地址表4K"),
                  ("结构", "尺寸", "186.7×106.7×33.3mm；防雷4KV；页面没有写PoE"))),
    official("NET-02327", "DS-3E0516-E", FLYER,
             "16 个千兆电口；交换容量 32Gbps 写在规格文本里",
             "官网手册单独一列点名 DS-3E0516-E。44mm 未写成 U。没有抄 0524-E 的 24 个口和 48Gbps。",
             rows(("接口", "端口", "16个千兆RJ45口"),
                  ("性能", "交换", "交换容量32Gbps，包转发率23.8Mpps，MAC地址表8K"),
                  ("结构", "尺寸", "440×178.8×44mm；防雷4KV；页面没有写U，也没有写PoE"))),
    official("NET-02328", "DS-3E0524-E", FLYER,
             "24 个千兆电口；交换容量 48Gbps 写在规格文本里",
             "官网手册单独一列点名 DS-3E0524-E。没有光口，也没有写 1U。没有抄 0524TF-E 的 12 个光口。",
             rows(("接口", "端口", "24个千兆电口"),
                  ("性能", "交换", "交换容量48Gbps，包转发率35.7Mpps，MAC地址表8K"),
                  ("结构", "尺寸", "440×178.8×44mm；防雷4KV；页面没有写PoE"))),
    official("NET-02330", "DS-3E0524TF-E", "https://www.hikvision.com/cn/products/pdplist/110085/",
             "1U；12 个千兆电口加 12 个千兆光口；交换容量 48Gbps 写在规格文本里",
             "中文产品页标题点名 DS-3E0524TF-E，并写明 1U。没有抄不带 TF 的 0524-E 的 24 个电口，也没有抄 3756TF 的万兆口。电口和光口不拆进上下联列。",
             rows(("结构", "高度", "19英寸1U机架"),
                  ("接口", "端口", "12个千兆电口，12个千兆光口"),
                  ("性能", "交换", "交换容量48Gbps，MAC地址表16K；存储转发")),
             rack=1.0),
    official("NET-02331", "DS-3E1318P-E",
             "https://www.hikvision.com/cis/products/transmission/Network-Switches/Pro-Series/DS-3E1318P-E/",
             "16 个百兆 PoE 加 2 个千兆光电复用；背板 7.2Gbps 写在规格文本里；PoE 总功率 230W",
             "官网产品页标题点名 DS-3E1318P-E。单口最大 30W。没有抄 1326P-E 的 24 个口和 370W，也没有抄带 EI 的型号。复用口不拆进上下联列。",
             rows(("接口", "端口", "16个百兆PoE口，2个千兆光电复用口"),
                  ("供电", "PoE", "IEEE 802.3af/at；PoE口1到16；单口最大30W；交换机PoE最大230W"),
                  ("性能", "交换", "背板带宽7.2Gbps，MAC地址表4K"),
                  ("电源", "功耗", "功耗小于等于250W；端口防雷4KV，电源防雷6KV"))),
    official("NET-02332", "DS-3E1326P-E",
             "https://www.hikvision.com/sa/products/transmission/Network-Switches/Pro-Series/ds-3e1326p-e/",
             "24 个百兆 PoE 加 2 个千兆光电复用；背板 8.8Gbps 写在规格文本里；PoE 总功率 370W",
             "官网产品页标题点名 DS-3E1326P-E。没有抄 1318P-E 的 16 个口和 230W。",
             rows(("接口", "端口", "24个百兆PoE口，2个千兆光电复用口"),
                  ("供电", "PoE", "IEEE 802.3af/at；PoE口1到24；单口最大30W；交换机PoE最大370W"),
                  ("性能", "交换", "背板带宽8.8Gbps，MAC地址表4K"),
                  ("结构", "防护", "端口防雷4KV，电源防雷6KV"))),
    official("NET-02335", "DS-3E2528-H",
             "https://www.hikvision.com/en/products/transmission/Network-Switches/enterprise-campus-switch/ds-3e2528-h/",
             "24 个千兆电口加 4 个千兆 SFP；交换容量 56Gbps 写在规格文本里",
             "官网产品页可用型号只写 DS-3E2528-H。整机和端口性能都是 56Gbps、41.66Mpps。没有抄 2552 的 48 个口，也没有写供电功率。44mm 未写成 U。",
             rows(("接口", "端口", "24个10/100/1000BASE-T口，4个1000Base-X SFP口"),
                  ("性能", "交换", "整机交换容量56Gbps，包转发率41.66Mpps"),
                  ("电源", "供电", "AC 100到240V；功耗小于等于23W；尺寸440×160×44mm；页面没有写供电功率"))),
    official("NET-02338", "DS-3E3756TF", FLYER,
             "24 个千兆电口、24 个千兆光口、8 个万兆 SFP+；交换容量 256Gbps 写在规格文本里",
             "官网手册单独一列点名 DS-3E3756TF。包转发 136Mpps，MAC 64K。没有抄 0524TF-E 的 12 个光口和 48Gbps。44mm 未写成 U。",
             rows(("接口", "端口", "24个千兆电口，24个千兆光口，8个万兆SFP+口"),
                  ("性能", "交换", "交换容量256Gbps，包转发率136Mpps，MAC地址表64K"),
                  ("结构", "尺寸", "442.5×350×44mm；全网管；页面没有写U"))),
    official("NET-02298", "WiFi", "https://support.google.com/googlenest/answer/6280668?hl=en",
             "Google Wifi point；AC1200；512MB 内存；4GB eMMC；2 个以太网口",
             "支持页单独一节点名 Google Wifi point。内存是 RAM，不记成缓存。以太网口数量来自同一支持站的对比表，表上只写 2 个，没有写千兆。没有抄 Nest Wifi router 的 AC2200。尺寸来自识别页。",
             rows(("无线", "速率", "AC1200 MU-MIMO；同时双频2.4GHz与5GHz；IEEE 802.11a/b/g/n/ac"),
                  ("系统", "内存", "512MB RAM；4GB eMMC；四核ARM"),
                  ("接口", "端口", "以太网口2个；对比页未写口速率"),
                  ("结构", "尺寸", "直径106.12mm，高68.75mm")),
             brand=GG, source="Google 支持"),
    third("NET-02346", "Ai-R101", "https://product.pconline.com.cn/history/wireless_router/aigale/c13852_c14632/s5.shtml",
          "单频；最高 150Mbps；1 个百兆 WAN 加 4 个百兆 LAN；1 根内置天线",
          "太平洋列表卡片点名海联达 Ai-R101，并写出 1 个 WAN 和 4 个 LAN。没有 VPN。没有抄 Ai-R100、Ai-R110 的 2 个 LAN。",
          rows(("无线", "速率", "150Mbps；IEEE 802.11b/g/n；2.412到2.472GHz"),
               ("接口", "端口", "10/100M RJ45 WAN口1个，10/100M RJ45 LAN口4个"),
               ("天线", "配置", "天线1根，内置；无VPN")),
          AG, "太平洋电脑网"),
    third("NET-02348", "Ai-R102U", "https://detail.zol.com.cn/326/325920/param.shtml",
          "3G 路由；最高 150Mbps；1 个百兆 LAN/WAN 复用口；1 个 USB 2.0",
          "中关村在线参数页标题点名 Ai-R102U。只有 1 个复用口。没有抄已有规格的 Ai-R102。尺寸未写成 U。",
          rows(("无线", "速率", "150Mbps；IEEE 802.11n/g/b；单频2.412-2.472GHz"),
               ("接口", "端口", "1个10/100Mbps LAN/WAN复用接口；1个USB 2.0"),
               ("功能", "特性", "支持3G；支持WDS；内置防火墙"),
               ("电源", "供电", "AC 120-240V；DC 5V，1.2A；尺寸45.55×77.5×20.5mm")),
          AG, "中关村在线"),
    third("NET-02350", "Ai-R110", "https://product.pconline.com.cn/history/wireless_router/aigale/c13852_c14632/s5.shtml",
          "3G 路由；最高 150Mbps；广域网 1 个、局域网 2 个；1 根内置天线",
          "太平洋列表卡片点名海联达 Ai-R110。局域网是 2 个，增益 5dBi。页面没有写口速率，不补成百兆。没有抄 Ai-R101 的 4 个 LAN。",
          rows(("无线", "速率", "150Mbps；IEEE 802.11n/g/b；2.412-2.472GHz"),
               ("接口", "端口", "广域网接口1个，局域网接口2个；页面未写口速率"),
               ("天线", "配置", "天线1根，内置，5dBi"),
               ("功能", "特性", "3G无线路由器；支持WPS；有防火墙")),
          AG, "太平洋电脑网"),
]

UNWRITTEN = [
    miss("NET-02295", "EC8041", "没有点名 EC8041 的官网或三方参数页。", GW),
    hold("NET-02296", "Nest WiFi", "https://support.google.com/googlenest/answer/6280668?hl=en",
         "同一支持页把 Nest Wifi router（型号 H2D，AC2200，2 个千兆口）和 Nest Wifi point（AC1200，没有网口）分开。库内型号只写 Nest WiFi，对不上单独一款。", GG),
    hold("NET-02297", "OnHub", "https://support.google.com/googlenest/answer/6246619?hl=en",
         "官网把 TP-Link OnHub 和 ASUS OnHub 分成两款，没有一份只点名 OnHub 的规格表。中关村在线有 1900Mbps 参数，但没有写是哪一家硬件。不落库。", GG),
    miss("NET-02304", "DS-3E0105DL-E", "合作伙伴页点名的是 DS-3E0105DL，没有 -E。不把 0105D-E 的 5 个口抄过来。", HK,
         "https://partners.hikvision.com/product/detail/7735f569"),
    miss("NET-02305", "DS-3E0105-E", "手册列的是 DS-3E0105D-E，不是不带 D 的 DS-3E0105-E。", HK, FLYER),
    miss("NET-02308", "DS-3E0108DL-E", "没有点名 DS-3E0108DL-E 的规格列。没有抄 0108D-E。", HK),
    miss("NET-02309", "DS-3E0108-E", "彩页和产品页点名的是 DS-3E0108-E(B)，不是不带 (B) 的 DS-3E0108-E。", HK,
         "https://partners.hikvision.com/product/detail/7735fec2"),
    miss("NET-02310", "DS-3E0109P-E/M", "找到的规格书标题是 DS-3E0109P-E/M(B)。没有同时点名不带 (B) 的这一行和 E0109P-E/M，不互相抄，也不并入。", HK),
    miss("NET-02311", "DS-3E0109SP-E", "没有点名 DS-3E0109SP-E 的规格页。没有抄 0109P。", HK),
    miss("NET-02312", "DS-3E0309-E", "没有点名 DS-3E0309-E 的规格页。", HK),
    hold("NET-02314", "DS-3E0318P-E/M", "https://www.hikvision.com/en/products/transmission/Network-Switches/unmanaged-switch/ds-3e0318p-e-m/",
         "官网页标题点名 DS-3E0318P-E/M。卖点写 6KV 防雷，规格表写 4kV。同一页口径冲突，不落库。也没有抄带 (B) 的手册列。", HK),
    miss("NET-02315", "DS-3E0318P-S", "没有点名 DS-3E0318P-S 的规格页。没有抄 0318P-E/M 的 PoE。", HK),
    miss("NET-02316", "DS-3E0318-S", "没有点名 DS-3E0318-S 的规格页。没有抄 0318-E 的口数。", HK),
    miss("NET-02317", "DS-3E0326P-S", "没有点名 DS-3E0326P-S 的规格页。手册列的是 0326P-E/M(B) 和 0326P-E(B)。", HK, FLYER),
    miss("NET-02318", "DS-3E0326-S", "产品页点名的是 DS-3E0326-S(B)，不是 DS-3E0326-S。", HK,
         "https://partners.hikvision.com/product/detail/7736319c"),
    miss("NET-02320", "DS-3E0505DL-E", "没有点名 DS-3E0505DL-E 的规格列。没有抄 0505D-E。", HK),
    miss("NET-02321", "DS-3E0505-E", "手册列的是 DS-3E0505D-E，不是不带 D 的 DS-3E0505-E。", HK, FLYER),
    miss("NET-02322", "DS-3E0505SP-E", "没有点名 DS-3E0505SP-E 的规格页。", HK),
    miss("NET-02324", "DS-3E0508DL-E", "没有点名 DS-3E0508DL-E 的规格列。没有抄 0508D-E 或 0508-E。", HK),
    miss("NET-02326", "DS-3E0508-S", "没有点名 DS-3E0508-S 的规格页。没有抄 0508-E。", HK),
    miss("NET-02329", "DS-3E0524-S", "没有点名 DS-3E0524-S 的规格页。没有抄 0524-E 或 0524TF-E。", HK),
    miss("NET-02333", "DS-3E2326-H", "没有点名 DS-3E2326-H 的规格页。没有抄 2326P-H 的 PoE。", HK),
    miss("NET-02334", "DS-3E2326P-H", "没有点名 DS-3E2326P-H 的规格列。地区手册列的是 2528P-H，不是这一行。", HK),
    miss("NET-02336", "DS-3E2528P", "手册列的是 DS-3E2528P-H 或 DS-3E2528，不是不带后缀的 DS-3E2528P。没有把 PoE 抄到这一行。", HK),
    miss("NET-02337", "DS-3E2552-H(B)", "官网页点名的是 DS-3E2552-H，不是 DS-3E2552-H(B)。没有抄 48 个口。", HK,
         "https://www.hikvision.com/en/products/transmission/Network-Switches/enterprise-campus-switch/ds-3e2552-h/"),
    miss("NET-02339", "E0109P-E/M", "没有单独点名 E0109P-E/M 的页面。不把 DS-3E0109P-E/M 或带 (B) 的规格抄过来，也不并入。", HK),
    miss("NET-02340", "OPCOM3105-155M-8E1-AC", "没有点名 OPCOM3105-155M-8E1-AC 的规格页。", HK),
    miss("NET-02341", "WR-C21", "没有点名 WR-C21 的规格页。", HK),
    miss("NET-02342", "Ai-AP100", "没有点名 Ai-AP100 的参数页。没有抄 Ai-R100。", AG),
    miss("NET-02349", "Ai-R103", "历史列表只有 150Mbps 和内置天线，没有这一型号自己的口数。评测把 R103 和 R111 写在一起，不采用。", AG,
         "https://product.pconline.com.cn/history/wireless_router/aigale/c13852_c14632/s5.shtml"),
    miss("NET-02351", "Ai-R111", "历史列表只有 150Mbps 和内置天线，没有这一型号自己的口数。没有抄 Ai-R110 或 Ai-R101。", AG,
         "https://product.pconline.com.cn/history/wireless_router/aigale/c13852_c14632/s5.shtml"),
]


def blob(row) -> str:
    parts = [row.get("summary") or ""]
    parts.extend(value for _section, _name, value in row["fields"])
    return "\n".join(parts)


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    expected = {f"NET-{i:05d}" for i in range(2295, 2352)} - SKIPPED
    if len(ids) != 50 or set(ids) != expected or SKIPPED & set(ids):
        raise RuntimeError(f"范围不对 {len(ids)}")
    text = {row["standard_id"]: blob(row) for row in rows_all}
    if "48个10/100/1000" not in text["NET-02300"] or "4个10GbE SFP+" not in text["NET-02300"] or "176Gbps" not in text["NET-02300"] or "1U" not in text["NET-02300"] or "G8000" in text["NET-02300"] or "G8124" in text["NET-02300"]:
        raise RuntimeError("G8052 抄了其它 RackSwitch")
    if "5个10/100" not in text["NET-02303"] or "1Gbps" not in text["NET-02303"] or "PoE" in text["NET-02303"] or "35W" in text["NET-02303"] or "8个" in text["NET-02303"]:
        raise RuntimeError("0105D 抄了 PoE 或 8 口")
    if "15.4W" not in text["NET-02306"] or "35W" not in text["NET-02306"] or "802.3af" not in text["NET-02306"] or "30W" in text["NET-02306"] or "802.3at" in text["NET-02306"] or "60W" in text["NET-02306"]:
        raise RuntimeError("0105P 抄了 (B) 页")
    if "8个10/100" not in text["NET-02307"] or "1.6Gbps" not in text["NET-02307"] or "PoE" in text["NET-02307"] or "1Gbps" in text["NET-02307"]:
        raise RuntimeError("0108D 抄了 0105")
    if "16个百兆电口" not in text["NET-02313"] or "光电复用" not in text["NET-02313"] or "PoE" in text["NET-02313"] or "135W" in text["NET-02313"] or "7.2" in text["NET-02313"]:
        raise RuntimeError("0318-E 抄了 PoE")
    if "5个千兆" not in text["NET-02319"] or "10Gbps" not in text["NET-02319"] or "10/100" in text["NET-02319"] or "PoE" in text["NET-02319"]:
        raise RuntimeError("0505D 抄了百兆")
    if "11.904Mpps" not in text["NET-02323"] or "142×90×23" not in text["NET-02323"] or "186.7" in text["NET-02323"] or "4KV" in text["NET-02323"]:
        raise RuntimeError("0508D 抄了 0508-E")
    if "11.9Mpps" not in text["NET-02325"] or "186.7" not in text["NET-02325"] or "4KV" not in text["NET-02325"] or "11.904" in text["NET-02325"] or "142×90" in text["NET-02325"]:
        raise RuntimeError("0508-E 抄了 0508D")
    if "16个千兆" not in text["NET-02327"] or "32Gbps" not in text["NET-02327"] or "24个千兆" in text["NET-02327"] or "48Gbps" in text["NET-02327"] or "1U" in text["NET-02327"]:
        raise RuntimeError("0516 抄了 0524")
    if "24个千兆电口" not in text["NET-02328"] or "48Gbps" not in text["NET-02328"] or "光口" in text["NET-02328"] or "1U" in text["NET-02328"] or "16个千兆" in text["NET-02328"]:
        raise RuntimeError("0524-E 抄了 TF")
    if "12个千兆电口" not in text["NET-02330"] or "12个千兆光口" not in text["NET-02330"] or "1U" not in text["NET-02330"] or "万兆" in text["NET-02330"] or "256" in text["NET-02330"]:
        raise RuntimeError("0524TF 抄了 3756")
    if "16个百兆PoE" not in text["NET-02331"] or "230W" not in text["NET-02331"] or "7.2Gbps" not in text["NET-02331"] or "24个百兆PoE" in text["NET-02331"] or "370W" in text["NET-02331"]:
        raise RuntimeError("1318 抄了 1326")
    if "24个百兆PoE" not in text["NET-02332"] or "370W" not in text["NET-02332"] or "8.8Gbps" not in text["NET-02332"] or "16个百兆PoE" in text["NET-02332"] or "230W" in text["NET-02332"]:
        raise RuntimeError("1326 抄了 1318")
    if "24个10/100/1000" not in text["NET-02335"] or "56Gbps" not in text["NET-02335"] or "41.66" not in text["NET-02335"] or "PoE" in text["NET-02335"] or "48个" in text["NET-02335"] or "104Gbps" in text["NET-02335"]:
        raise RuntimeError("2528-H 抄了 2552")
    if "8个万兆" not in text["NET-02338"] or "256Gbps" not in text["NET-02338"] or "24个千兆光口" not in text["NET-02338"] or "12个千兆" in text["NET-02338"] or "1U" in text["NET-02338"]:
        raise RuntimeError("3756 抄了 TF-E")
    if "AC1200" not in text["NET-02298"] or "512MB" not in text["NET-02298"] or "以太网口2个" not in text["NET-02298"] or "AC2200" in text["NET-02298"] or "千兆" in text["NET-02298"] or "1GB" in text["NET-02298"]:
        raise RuntimeError("Google WiFi 抄了 Nest")
    if "LAN口4个" not in text["NET-02346"] or "150Mbps" not in text["NET-02346"] or "5dBi" in text["NET-02346"] or "局域网接口2个" in text["NET-02346"] or "USB" in text["NET-02346"]:
        raise RuntimeError("R101 抄了 R110")
    if "LAN/WAN复用" not in text["NET-02348"] or "USB 2.0" not in text["NET-02348"] or "LAN口4个" in text["NET-02348"] or "5dBi" in text["NET-02348"]:
        raise RuntimeError("R102U 抄了 R101")
    if "局域网接口2个" not in text["NET-02350"] or "5dBi" not in text["NET-02350"] or "LAN口4个" in text["NET-02350"] or "USB" in text["NET-02350"]:
        raise RuntimeError("R110 抄了 R101")
    if text["NET-02296"] or text["NET-02297"] or text["NET-02314"]:
        raise RuntimeError("待核不该有规格")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["fields"] and row["disposition"] not in {"完全匹配", "三方"}:
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
        if row["standard_id"] == "NET-02330" and row["rack"] != 1.0:
            raise RuntimeError("0524TF 应写 1U")
        if row["standard_id"] != "NET-02330" and row["rack"] is not None:
            raise RuntimeError(row["standard_id"])
    if counts != {"完全匹配": 16, "三方": 3, "仍未找到": 28, "待核": 3}:
        raise RuntimeError(counts)


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, relative in PDFS.items():
        src = ROOT / "data" / "device_specs" / "pdfs" / relative
        data = src.read_bytes()
        if not data.startswith(b"%PDF-") or len(data) < 10000:
            raise RuntimeError(relative)
        dest = MAIN_PDF / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.read_bytes()[:5] != b"%PDF-":
            dest.write_bytes(data)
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
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    kept = {}
    for skipped in SKIPPED:
        device = one(db, skipped)
        if not device.spec_product_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price)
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
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price) != snap:
            raise RuntimeError(skipped)
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1768 or detail.cell(1768, 2).value != "NET-02294" or detail.cell(1719, 2).value != "NET-02243":
        raise SystemExit("明细边界不对")
    if third_ws.max_row != 376 or pending.max_row != 169 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1768, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    if detail.max_row != 1818 or detail.cell(1769, 2).value != "NET-02295" or detail.cell(1818, 2).value != "NET-02351":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1769, 2).value} {detail.cell(1818, 2).value}")
    if [detail.cell(1768, col).value for col in range(1, 17)] != tail or third_added != 3 or pending_added != 3:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 379 or pending.max_row != 172 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02295 至 NET-02351 这 50 条：完全匹配 16，系列级参数 0，三方 3，仍未找到 28，待核 3，并入别名 0。已有规格的 7 条已跳过。海康后缀、G8052 和谷歌三款没有混抄。")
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

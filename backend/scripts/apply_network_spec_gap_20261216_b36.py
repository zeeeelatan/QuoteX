"""补 NET-02352 到 NET-02426 里还没有规格页的 50 条。

跳过已有规格的 25 条。合勤口数后缀、GigaX 和皓空不混抄。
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
BATCH = "网络规格补采20261216-b36"
ZY = "合勤/ZyXEL"
AG = "海联达/aigale"
HX = "昊翔/HaoXiang"
WS = "皓空/WHITESKY"
HJ = "恒捷通信/HengJie"
EM = "恒为科技/EMbadWay"
HO = "弘积/HoRiZon"
AS = "华硕/ASUS"
PRESS = "https://www.zyxel.com/uk/en-gb/newsroom/press-releases/zyxel-introduces-soho-ethernet-switches"
SKIPPED = {
    "NET-02353", "NET-02354", "NET-02355", "NET-02356", "NET-02357", "NET-02358",
    "NET-02359", "NET-02360", "NET-02361", "NET-02362", "NET-02363", "NET-02364", "NET-02365",
    "NET-02373", "NET-02385", "NET-02386", "NET-02387",
    "NET-02399", "NET-02400", "NET-02401", "NET-02402", "NET-02411",
    "NET-02418", "NET-02419", "NET-02420",
}
PDFS = {
    "es1016": "网络-合勤/es-1016a.pdf",
    "es2008": "网络-合勤/es-2008.pdf",
    "es3124": "网络-合勤/es-3124.pdf",
    "gs1124a": "网络-合勤/gs-1124a.pdf",
    "gs1524": "网络-合勤/gs-1524.pdf",
    "gs3012": "网络-合勤/gs-3012.pdf",
    "gs4012f": "网络-合勤/gs-4012f.pdf",
    "g1000": "网络-合勤/g-1000.pdf",
    "g1000v2": "网络-合勤/g-1000-v2.pdf",
    "g2000": "网络-合勤/g-2000-plus.pdf",
    "g3000h": "网络-合勤/g-3000h.pdf",
    "g4100": "网络-合勤/g-4100.pdf",
    "g5100": "网络-合勤/g-5100.pdf",
    "g570s": "网络-合勤/g-570s.pdf",
    "nwa": "网络-合勤/nwa-3100.pdf",
    "p334": "网络-合勤/p-334u.pdf",
    "p335": "网络-合勤/p-335u.pdf",
    "p336": "网络-合勤/p-336m.pdf",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("brand", ZY)
    return kwargs


def official(standard_id, model, url, summary, basis, fields, pdf=None, rack=None):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url,
        source_name="合勤", source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网页面/型号精确匹配", note="官网规格书点名该型号。",
        basis=basis, summary=summary, fields=fields, pdf=pdf, rack=rack,
    )


def hold(standard_id, model, url, basis, brand=ZY):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis, brand=brand)


def miss(standard_id, model, basis, brand=ZY, url=None):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis, brand=brand)


WRITTEN = [
    official("NET-02375", "ES-105", PRESS,
             "5 个 10/100 口；新闻稿没有写交换容量",
             "合勤新闻稿同时点名 ES-105 和 ES-108，并写明分别是 5 个和 8 个 10/100 口。没有抄 ES-105A 的 1Gbps，也没有抄 GS-108A。",
             rows(("接口", "端口", "5个10/100Mbps口，自动协商，自动MDI/MDI-X"),
                  ("标准", "以太网", "IEEE 802.3、802.3u、802.3x；全双工连接200Mbps"))),
    official("NET-02376", "ES-108", PRESS,
             "8 个 10/100 口；新闻稿没有写交换容量",
             "同一篇新闻稿点名 ES-108 为 8 个 10/100 口。没有抄 ES-105 的 5 个口，也没有抄 ES-108A 或 GS-108A。",
             rows(("接口", "端口", "8个10/100Mbps口，自动协商，自动MDI/MDI-X"),
                  ("标准", "以太网", "IEEE 802.3、802.3u、802.3x；全双工连接200Mbps"))),
    official("NET-02377", "ES-1016A",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/ES-1016A/datasheet/ES-1016A_1.pdf",
             "1U；16 个 10/100 口；交换容量 3.2Gbps 写在规格文本里",
             "规格书型号列点名 ES-1016A。16 个百兆口，没有千兆口。没有抄 ES-1024A 的 24 个口和 4.8Gbps，也没有抄 ES-1124 的千兆口。",
             rows(("结构", "高度", "19英寸1U机架"),
                  ("接口", "端口", "16个10/100 RJ-45口，自动协商，自动MDI/MDI-X"),
                  ("性能", "交换", "交换容量3.2Gbps，MAC地址表4K，包缓冲1.25Mbit"),
                  ("电源", "供电", "AC 100到240V；最大14W；尺寸440×120×44mm；重量1.4kg")),
             pdf="es1016", rack=1.0),
    official("NET-02378", "ES-1024A",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/ES-1024A/datasheet/ES-1024A_1.pdf",
             "1U；24 个 10/100 口；交换容量 4.8Gbps 写在规格文本里",
             "同一份规格书的 ES-1024A 列。没有千兆口。没有抄 ES-1016A 的 16 个口和 3.2Gbps，也没有抄 ES-1124。",
             rows(("结构", "高度", "19英寸1U机架"),
                  ("接口", "端口", "24个10/100 RJ-45口，自动协商，自动MDI/MDI-X"),
                  ("性能", "交换", "交换容量4.8Gbps，MAC地址表4K，包缓冲1.25Mbit"),
                  ("电源", "供电", "AC 100到240V；最大19W；尺寸440×120×44mm；重量1.5kg")),
             pdf="es1016", rack=1.0),
    official("NET-02379", "ES-1124",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/ES-1124/datasheet/ES-1124_1.pdf",
             "1U；24 个 10/100 口加 2 个千兆电口和 2 个 mini-GBIC；交换容量 8.8Gbps 写在规格文本里",
             "同一份规格书的 ES-1124 列。千兆电口和 mini-GBIC 不拆进上下联列。没有抄 ES-1024A 的 4.8Gbps，也没有抄 GS-1116。",
             rows(("结构", "高度", "19英寸1U机架"),
                  ("接口", "端口", "24个10/100 RJ-45口，另有2个1000Base-T口和2个mini-GBIC"),
                  ("性能", "交换", "交换容量8.8Gbps，MAC地址表8K，包缓冲2.5Mbit"),
                  ("电源", "供电", "AC 100到240V；最大21W；尺寸440×161×44mm；重量2.2kg")),
             pdf="es1016", rack=1.0),
    official("NET-02381", "ES-2008",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/ES-2008/datasheet/ES-2008_1.pdf",
             "8 个 10/100 口；背板 3.6Gbps 写在规格文本里",
             "订货行写 ES-2008 是 8 个 10/100 的可网管交换机，没有光纤，也没有千兆电口。没有抄 ES-2008-SC30 的单模，也没有抄 GTP。",
             rows(("接口", "端口", "8个10/100BASE-T口；订货说明没有光纤上联"),
                  ("性能", "交换", "背板3.6Gbps，MAC地址表8K，数据缓冲256KB"),
                  ("电源", "供电", "AC 100到240V；最大17W；尺寸250×132×37mm；重量1.08kg")),
             pdf="es2008"),
    official("NET-02382", "ES-2008-SC30",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/ES-2008-SC30/datasheet/ES-2008-SC30_1.pdf",
             "8 个 10/100 口加 1 个单模 100FX；背板 3.6Gbps 写在规格文本里",
             "订货行点名 ES-2008-SC30，写明 1 个 100FX 单模 SC，距离 30Km。没有抄不带后缀的 ES-2008，也没有抄多模 SC 和 GTP 的千兆电口。",
             rows(("接口", "端口", "8个10/100BASE-T口，1个100FX单模SC，30Km"),
                  ("性能", "交换", "背板3.6Gbps，MAC地址表8K，数据缓冲256KB"),
                  ("电源", "供电", "AC 100到240V；最大17W；尺寸250×132×37mm；重量1.08kg")),
             pdf="es2008"),
    official("NET-02384", "ES-3124",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/ES-3124/datasheet/ES-3124_1.pdf",
             "24 个 10/100 口加 2 个千兆电口和 2 个双人格口；交换容量 12.8Gbps 写在规格文本里",
             "规格书硬件段点名 ES-3124。转发 9.6Mpps，交流最大 60W。没有抄 ES-3124PWR 的供电功率和 600W，也没有抄 ES-3148 的 48 个口和 17Gbps。44.45mm 未写成 U。",
             rows(("接口", "端口", "24个10/100Base-T口，2个1000Base-T口，2个双人格千兆口（RJ-45或SFP）"),
                  ("性能", "交换", "交换容量12.8Gbps，转发率9.6Mpps"),
                  ("电源", "供电", "AC 100到240V；最大60W；尺寸438×270×44.45mm；重量3.6kg")),
             pdf="es3124"),
    official("NET-02389", "GS-1124A",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/GS-1124A/datasheet/GS-1124A_1.pdf",
             "1U；22 个千兆电口加 2 个双人格口；交换容量 48Gbps 写在规格文本里",
             "规格书硬件段点名 GS-1124A，转发 38.7Mpps。没有抄 GS-1116A 的 14 个电口、32Gbps 和 17.3W，也没有抄不带 A 的 GS-1124。",
             rows(("结构", "高度", "19英寸1U机架"),
                  ("接口", "端口", "22个1000Base-T口，另2个双人格口（RJ-45或SFP）"),
                  ("性能", "交换", "交换容量48Gbps，转发率38.7Mpps，MAC地址表4K，包缓冲500kB，巨型帧最大10K字节"),
                  ("电源", "供电", "AC 100到240V；最大26.5W；尺寸440×161×44mm")),
             pdf="gs1124a", rack=1.0),
    official("NET-02390", "GS-1524",
             "https://www.voipon.co.uk/documents/zyxel_gs-1524_1548_datasheet.pdf",
             "20 个千兆电口加 4 个双人格口；交换容量 48Gbps 写在规格文本里",
             "合勤 GS-1524/GS-1548 规格书的 GS-1524 段写 20 个千兆电口加 4 个双人格口，转发 35.7Mpps，最大 43W。没有抄 GS-1548。44.45mm 未写成 U。",
             rows(("接口", "端口", "20个100/1000Base-T口，4个双人格千兆口（RJ-45或SFP）"),
                  ("性能", "交换", "交换容量48Gbps，转发率35.7Mpps，MAC地址表8K，包缓冲512KB"),
                  ("电源", "供电", "AC 100到240V；最大43W；尺寸438×215×44.45mm；重量3kg")),
             pdf="gs1524"),
    official("NET-02393", "GS-3012(AC)",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/GS-3012/datasheet/GS-3012_2.pdf",
             "12 个千兆电口加 4 个共用 SFP；交换容量 24Gbps 写在规格文本里",
             "订货行的交流电源款写 12 个 RJ-45 和 4 个共用 SFP。硬件列最大交流 50W，深度 300mm。没有抄直流款，也没有抄 GS-3012F 的 12 个 SFP 和 36W。",
             rows(("接口", "端口", "12个100/1000Base-T口，4个共用SFP"),
                  ("性能", "交换", "交换容量24Gbps，转发率17.8Mpps，MAC地址表16K"),
                  ("电源", "供电", "交流输入100到240V；最大50W；尺寸440×300×45mm；重量4kg")),
             pdf="gs3012"),
    official("NET-02394", "GS-3012F(AC)",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/GS-3012/datasheet/GS-3012_2.pdf",
             "12 个 SFP 加 4 个共用千兆电口；交换容量 24Gbps 写在规格文本里",
             "订货行的交流电源款写 12 个 SFP 和 4 个共用 RJ-45。硬件列最大交流 36W，深度 225mm。没有抄 GS-3012 的 12 个电口和 50W。",
             rows(("接口", "端口", "12个SFP，4个共用100/1000Base-T口"),
                  ("性能", "交换", "交换容量24Gbps，转发率17.8Mpps，MAC地址表16K"),
                  ("电源", "供电", "交流输入100到240V；最大36W；尺寸440×225×45mm；重量3.1kg")),
             pdf="gs3012"),
    official("NET-02395", "GS-4012F",
             "https://ftp.gwdg.de/pub/misc/zyxel-euro/GS-4012F/datasheet/GS-4012F_4.pdf",
             "8 个 SFP 加 4 个双人格口；交换容量 24Gbps 写在规格文本里",
             "规格书把 48/24Gbps 按 GS-4024/GS-4012F 分开，GS-4012F 是 24Gbps。端口是 8 个 SFP 加 4 个双人格口。没有抄 GS-4024 的 20 个电口和 48Gbps。44.45mm 未写成 U。",
             rows(("接口", "端口", "8个SFP，4个双人格千兆口（RJ-45或SFP）"),
                  ("性能", "交换", "交换容量24Gbps，MAC地址表16K，巨型帧9K字节"),
                  ("结构", "尺寸", "438×225×44.45mm；重量3.4kg")),
             pdf="gs4012f"),
    official("NET-02396", "P334U",
             "http://ftp.gwdg.de/pub/misc/zyxel-euro/P-334U/datasheet/P-334U_2.pdf",
             "802.11a/g；4 个百兆 LAN 加 1 个百兆 WAN",
             "规格书标题为 P-334U，与库内 P334U 只差连字符，不改型号。4 个 LAN 和 1 个 WAN。内存 16MB DRAM 不写入缓存。没有抄 P-335U 的打印服务器，也没有抄 P-336M。",
             rows(("无线", "标准", "IEEE 802.11a/g"),
                  ("接口", "端口", "LAN为4个10/100口，WAN为1个10/100口"),
                  ("内存", "容量", "闪存4MB，内存16MB DRAM"),
                  ("电源", "供电", "12VAC 1A；尺寸190×150×33mm；重量413g")),
             pdf="p334"),
    official("NET-02397", "P335U",
             "http://ftp.gwdg.de/pub/misc/zyxel-euro/P-335U/datasheet/P-335U_2.pdf",
             "802.11a/g；4 个百兆 LAN 加 1 个百兆 WAN；USB 1.1 打印服务器",
             "规格书标题为 P-335U。比 P-334U 多了 USB 1.1 打印服务器和两条 IPSec。没有抄 P-336M 的 5V 和 8MB 内存。",
             rows(("无线", "标准", "IEEE 802.11a/g"),
                  ("接口", "端口", "LAN为4个10/100口，WAN为1个10/100口，USB 1.1打印服务器"),
                  ("功能", "安全", "两条IPSec VPN"),
                  ("内存", "容量", "闪存4MB，内存16MB DRAM"),
                  ("电源", "供电", "12VAC 1A；尺寸190×150×33mm；重量413g")),
             pdf="p335"),
    official("NET-02398", "P336M",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/P-336M/datasheet/P-336M_1.pdf",
             "802.11g MIMO；Super G 最高 108Mbps 写在规格文本里",
             "规格书标题为 P-336M。以太网只写了 10/100，没有写口数，所以不填 4 个 LAN。内存 8MB DRAM。没有抄 P-335U 的 802.11a 和打印服务器。",
             rows(("无线", "标准", "IEEE 802.11g，MIMO；Super G最高108Mbps"),
                  ("接口", "端口", "10/100Mbps以太网口，规格表没有写口数；USB口用于Windows Connect Now"),
                  ("内存", "容量", "闪存4MB，内存8MB DRAM"),
                  ("电源", "供电", "5.0V DC 2.0A；尺寸190×150×33mm；重量412g")),
             pdf="p336"),
    official("NET-02403", "ZyAIR G-1000",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/G-1000/datasheet/G-1000_1.pdf",
             "802.11g，最高 54Mbps；电源 12VDC 1.2A",
             "规格书标题 ZyAIR G-1000。以太网写了 10/100，没有写口数。没有抄 v2 的 2dBi、290g 和 1A，也没有抄 NWA-3100 的 802.11a。",
             rows(("无线", "标准", "IEEE 802.11b/g，最高54Mbps"),
                  ("接口", "端口", "10/100Mbps以太网口，规格表没有写口数"),
                  ("电源", "供电", "12VDC 1.2A；尺寸153×92×45mm；重量300g")),
             pdf="g1000"),
    official("NET-02404", "ZyAIR G-1000 v2",
             "http://ftp3.gwdg.de/pub/misc/zyxel-euro/G-1000_v2/datasheet/G-1000%20v2_1.pdf",
             "802.11g，最高 54Mbps；1 个百兆口；2dBi 天线",
             "规格书标题 G-1000 v2，写明 1 个 10/100 口和 2dBi 天线。没有抄不带 v2 的 1.2A 和 300g，也没有抄 NWA-3100 的 8 个 SSID。",
             rows(("无线", "标准", "IEEE 802.11b/g，最高54Mbps；天线2dBi"),
                  ("接口", "端口", "1个10/100口"),
                  ("电源", "供电", "12V DC 1A；尺寸152×92×45mm；重量290g")),
             pdf="g1000v2"),
    official("NET-02405", "ZyAIR G-2000 plus",
             "https://ftp.gwdg.de/pub/misc/zyxel-euro/G-2000_Plus/datasheet/G-2000%20Plus_1.pdf",
             "802.11g，最高 54Mbps；4 个百兆 LAN 加 1 个百兆 WAN",
             "规格书标题 G-2000 Plus。4 个 LAN 和 1 个 WAN，天线 2dBi。没有抄 G-1000，也没有抄 P-335U 的 802.11a。",
             rows(("无线", "标准", "IEEE 802.11b/g，最高54Mbps；天线2dBi"),
                  ("接口", "端口", "LAN为4个10/100口，WAN为1个10/100口"),
                  ("电源", "供电", "12V DC 1.25A；尺寸213×167×36mm；重量470g")),
             pdf="g2000"),
    official("NET-02406", "ZyAIR G-3000H",
             "http://ftp.gwdg.de/pub/misc/zyxel-euro/G-3000H/datasheet/G-3000H_2.pdf",
             "802.11b/g 无线接入点，支持 WDS 和 802.3af",
             "规格书标题 G-3000H。天线 2dBi，发射 0 到 17dBm。规格表没有写以太网口数量。没有抄 NWA-3100 的 8 个 SSID 和 802.11a。",
             rows(("无线", "标准", "IEEE 802.11b/g，支持WDS；天线2dBi"),
                  ("射频", "功率", "2.412到2.484GHz；发射0到17dBm"),
                  ("接口", "端口", "规格表没有写以太网口数量；支持802.3af"),
                  ("电源", "供电", "12VDC 1.5A；尺寸152×92×45mm")),
             pdf="g3000h"),
    official("NET-02407", "ZyAIR G-4100(SP-200 included)",
             "http://ftp4.gwdg.de/pub/misc/zyxel-euro/G-4100/datasheet/G-4100_3.pdf",
             "802.11g 热点网关；4 个百兆 LAN 加 1 个百兆 WAN；带 SP-200 打印机",
             "规格书标题 ZyAIR G-4100，并写明默认支持 SP-200 打印机。机身 509g，打印机单独 934g。没有抄 B-4000 列，也没有抄 G-2000 plus 的尺寸。",
             rows(("接口", "端口", "LAN为4个10/100口，WAN为1个10/100口，RS-232接打印机"),
                  ("附件", "打印机", "默认支持SP-200打印机；机身509g，打印机单独934g"),
                  ("结构", "尺寸", "212.5×138.5×52mm")),
             pdf="g4100"),
    official("NET-02408", "ZyAIR G-5100",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/G-5100/datasheet/G-5100_1.pdf",
             "室外双射频 802.11g 接入点，支持 PoE",
             "规格书标题 G-5100，写明室外双射频、PoE 和尺寸。没有把室内 G-3000H 的 17dBm 抄过来，规格表没有写以太网口数量。",
             rows(("无线", "标准", "室外802.11b/g双射频接入点，支持WDS和PoE"),
                  ("结构", "尺寸", "246×202×73mm；重量2.6kg"),
                  ("电源", "供电", "交流100到240V，并支持PoE")),
             pdf="g5100"),
    official("NET-02409", "ZyAIR G-570S",
             "https://ftp2.gwdg.de/pub/misc/zyxel-euro/G-570S/datasheet/G-570S_1.pdf",
             "802.11g；Super G 最高 108Mbps；1 个百兆口",
             "规格书标题 G-570S。1 个 10/100 口。108Mbps 是 Super G 开启后的理论速率。内存 16MB DRAM。没有抄 G-1000 v2 的 2dBi 和 290g。",
             rows(("无线", "标准", "IEEE 802.11b/g，802.11g为54Mbps；Super G开启后理论最高108Mbps"),
                  ("接口", "端口", "1个10/100口"),
                  ("内存", "容量", "闪存4MB，内存16MB DRAM"),
                  ("电源", "供电", "12V DC 1A；尺寸112.1×106×28.5mm；重量203g")),
             pdf="g570s"),
    official("NET-02410", "ZyAIR NWA-3100",
             "https://ftp3.gwdg.de/pub/misc/zyxel-euro/NWA-3100/datasheet/NWA-3100_1.pdf",
             "802.11a/b/g；1 个百兆口；最多 8 个 SSID；支持 PoE",
             "规格书标题 NWA-3100。1 个 10/100 口，2dBi 双频天线，重量 310g。没有抄 G-1000 v2 的 290g，也没有抄 G-3000H 的 17dBm。",
             rows(("无线", "标准", "IEEE 802.11a/b/g；最多8个SSID；天线2dBi"),
                  ("接口", "端口", "1个10/100口；支持PoE"),
                  ("电源", "供电", "12V DC 1.5A；尺寸152×92×45mm；重量310g")),
             pdf="nwa"),
]

UNWRITTEN = [
    hold("NET-02352", "Ai-R200",
         "https://detail.zol.com.cn/wireless_router/index285407.shtml",
         "中关村在线参数页写 AC 120-240V，太平洋电脑网写电源 12V。两页口径不一致，没有改库。也没有抄历史页上的 Ai-R9950 和 Ai-W300R。",
         AG),
    hold("NET-02383", "ES-2024",
         "https://ftp3.gwdg.de/pub/misc/zyxel-euro/ES-2024/datasheet/ES-2024_1.pdf",
         "同一份规格书的规格块写 440×175×44mm，特性矩阵写 440×200×44mm。深度冲突，没有硬选，也没有改库。"),
    hold("NET-02388", "GS-1116",
         "https://ftp3.gwdg.de/pub/misc/zyxel-euro/GS-1116/datasheet/GS-1116_1.pdf",
         "同一份规格书的特性矩阵把 GS-1116 写成 440×224×44mm，规格块写成 440×161×44mm。深度冲突，没有硬选，也没有改库。"),
    hold("NET-02391", "GS-1548",
         "https://www.voipon.co.uk/documents/zyxel_gs-1524_1548_datasheet.pdf",
         "同一份规格书引言写 20/40 个千兆电口，硬件总述写 20/44，GS-1548 段又写 44 个电口。口数冲突，没有硬选，也没有抄 GS-1524。"),
    miss("NET-02366", "HX7024X", "鑫昊翔产品列表只有标题，没有打开到 HX7024X 自己的参数表。不把标题里的口数写成规格。", HX,
         "http://company.cps.com.cn/space-xinhaoxiang/product/"),
    miss("NET-02367", "HX8448QX", "同一列表没有 HX8448QX 的参数表。不把标题里的 40G 口数写成规格，也没有抄 HX7024X。", HX,
         "http://company.cps.com.cn/space-xinhaoxiang/product/"),
    miss("NET-02368", "221", "中关村在线和太平洋电脑网没有点名皓空 221 的参数页。没有抄 WA621。", WS),
    miss("NET-02369", "112H", "没有找到点名皓空 112H 的参数页。没有抄 221 或 221H。", WS),
    miss("NET-02370", "221H", "没有找到点名皓空 221H 的参数页。没有抄 221 或 112H。", WS),
    miss("NET-02371", "WA111", "没有找到点名 WA111 的官网或三方参数页。没有抄已有规格的 WA621。", WS),
    miss("NET-02372", "WA521", "没有找到点名 WA521 的官网或三方参数页。没有抄 WA621 或 WA721D。", WS),
    miss("NET-02374", "WA721D", "没有找到点名 WA721D 的官网或三方参数页。没有抄 WA621。", WS),
    miss("NET-02380", "ES-1552", "合勤镜像没有 ES-1552 规格书。GS-1524/GS-1548 那份没有 ES-1552 列。不采用只写口数的保修清单。"),
    miss("NET-02392", "GS-2750", "合勤镜像没有下到点名 GS-2750 的规格书。没有抄 GS-1524 或 GS-1548。"),
    miss("NET-02412", "HJ-PES216AM(2G)", "没有在中关村在线或太平洋电脑网核到可引用的参数页。", HJ),
    miss("NET-02413", "ExProbe7024A", "恒为 ExProbe7000 系列介绍没有点名 ExProbe7024A。系列最多口数没有抄进来。", EM),
    miss("NET-02414", "SuperAD4010-20SP", "弘积系列页和白皮书没有点名 SuperAD4010-20SP。没有抄 40SP、4020 或 8015。", HO,
         "https://www.horizon-adn.com/product/SuperAD"),
    miss("NET-02415", "SuperAD4010-40SP", "同一系列页没有点名 SuperAD4010-40SP。没有抄 20SP。", HO,
         "https://www.horizon-adn.com/product/SuperAD"),
    miss("NET-02416", "superAD-4020", "系列页没有点名 superAD-4020。没有抄 4010 或 8015。", HO,
         "https://www.horizon-adn.com/product/SuperAD"),
    miss("NET-02417", "SuperAD-8015-A", "官网参数表点名的是 SuperAD-8015-H，不是 SuperAD-8015-A。没有把 H 的吞吐抄进来。", HO,
         "https://www.horizon-adn.com/file/20261008154604735.pdf"),
    miss("NET-02421", "FX-D1161", "华硕支持页列了快速指南，正文没有取到。没有抄 GigaX 的口数。", AS,
         "https://www.asus.com/us/supportonly/fx-d1161/helpdesk_manual/"),
    miss("NET-02422", "GigaX1005X", "支持页能打开这个型号，但没有取到它自己的规格。没有抄 GigaX1005 的 5 口规格书，也没有抄 Blue Cave。", AS,
         "https://www.asus.com/supportonly/gigax1005x/helpdesk_manual/"),
    miss("NET-02423", "GigaX1008", "支持页能打开，快速指南正文没有取到。没有抄 GigaX1005 或 GigaX1024。", AS,
         "https://www.asus.com/supportonly/gigax1008/helpdesk_manual/"),
    miss("NET-02424", "GigaX1024", "支持页能打开，快速指南正文没有取到。没有抄 GigaX1024P 的千兆口，也没有抄 GigaX1024X。", AS,
         "https://www.asus.com/supportonly/gigax1024/helpdesk_manual/"),
    miss("NET-02425", "GigaX1024P", "支持页能打开，快速指南正文没有取到。没有抄 GigaX1024 或 GigaX1024X。", AS,
         "https://www.asus.com/supportonly/gigax1024p/helpdesk_manual/"),
    miss("NET-02426", "GigaX1024X", "支持页能打开，快速指南正文没有取到。没有抄 GigaX1024 或 GigaX1024P。", AS,
         "https://www.asus.com/supportonly/gigax1024x/helpdesk_manual/"),
]


def blob(row: dict) -> str:
    return row["summary"] + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        raise RuntimeError(f"条数 {len(ids)}")
    expected = {f"NET-{number:05d}" for number in range(2352, 2427)} - SKIPPED
    if set(ids) != expected or SKIPPED & set(ids):
        raise RuntimeError("编号范围不对")
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "5个10/100" not in text["NET-02375"] or "8个10/100" in text["NET-02375"] or "1Gbps" in text["NET-02375"] or "GS-108" in text["NET-02375"]:
        raise RuntimeError("ES-105")
    if "8个10/100" not in text["NET-02376"] or "5个10/100" in text["NET-02376"] or "1.6" in text["NET-02376"]:
        raise RuntimeError("ES-108")
    if "16个10/100" not in text["NET-02377"] or "3.2Gbps" not in text["NET-02377"] or "1U" not in text["NET-02377"] or "24个" in text["NET-02377"] or "4.8" in text["NET-02377"] or "1000Base" in text["NET-02377"]:
        raise RuntimeError("ES-1016A")
    if "24个10/100" not in text["NET-02378"] or "4.8Gbps" not in text["NET-02378"] or "16个" in text["NET-02378"] or "3.2" in text["NET-02378"] or "1000Base" in text["NET-02378"] or "8.8" in text["NET-02378"]:
        raise RuntimeError("ES-1024A")
    if "8.8Gbps" not in text["NET-02379"] or "2个1000Base-T" not in text["NET-02379"] or "mini-GBIC" not in text["NET-02379"] or "4.8" in text["NET-02379"] or "3.2" in text["NET-02379"] or "16个" in text["NET-02379"]:
        raise RuntimeError("ES-1124")
    if "8个10/100" not in text["NET-02381"] or "3.6Gbps" not in text["NET-02381"] or "30Km" in text["NET-02381"] or "单模" in text["NET-02381"] or "1000Base" in text["NET-02381"]:
        raise RuntimeError("ES-2008")
    if "30Km" not in text["NET-02382"] or "单模" not in text["NET-02382"] or "1000Base" in text["NET-02382"] or "多模" in text["NET-02382"]:
        raise RuntimeError("ES-2008-SC30")
    if "12.8Gbps" not in text["NET-02384"] or "9.6Mpps" not in text["NET-02384"] or "60W" not in text["NET-02384"] or "PoE" in text["NET-02384"] or "600" in text["NET-02384"] or "17Gbps" in text["NET-02384"] or "48个" in text["NET-02384"] or "1U" in text["NET-02384"]:
        raise RuntimeError("ES-3124")
    if "22个1000Base-T" not in text["NET-02389"] or "48Gbps" not in text["NET-02389"] or "38.7Mpps" not in text["NET-02389"] or "32Gbps" in text["NET-02389"] or "14个" in text["NET-02389"] or "17.3" in text["NET-02389"]:
        raise RuntimeError("GS-1124A")
    if "20个100/1000" not in text["NET-02390"] or "35.7Mpps" not in text["NET-02390"] or "43W" not in text["NET-02390"] or "44个" in text["NET-02390"] or "96" in text["NET-02390"] or "71.4" in text["NET-02390"] or "40个" in text["NET-02390"]:
        raise RuntimeError("GS-1524")
    if "12个100/1000" not in text["NET-02393"] or "4个共用SFP" not in text["NET-02393"] or "50W" not in text["NET-02393"] or "12个SFP" in text["NET-02393"] or "36W" in text["NET-02393"] or "225" in text["NET-02393"]:
        raise RuntimeError("GS-3012")
    if "12个SFP" not in text["NET-02394"] or "4个共用100/1000" not in text["NET-02394"] or "36W" not in text["NET-02394"] or "12个100/1000" in text["NET-02394"] or "50W" in text["NET-02394"] or "300" in text["NET-02394"] or "4kg" in text["NET-02394"]:
        raise RuntimeError("GS-3012F")
    if "8个SFP" not in text["NET-02395"] or "24Gbps" not in text["NET-02395"] or "48Gbps" in text["NET-02395"] or "20个" in text["NET-02395"] or "50W" in text["NET-02395"]:
        raise RuntimeError("GS-4012F")
    if "802.11a/g" not in text["NET-02396"] or "4个10/100" not in text["NET-02396"] or "16MB" not in text["NET-02396"] or "USB" in text["NET-02396"] or "IPSec" in text["NET-02396"] or "108" in text["NET-02396"]:
        raise RuntimeError("P334U")
    if "USB 1.1" not in text["NET-02397"] or "两条IPSec" not in text["NET-02397"] or "108" in text["NET-02397"] or "8MB" in text["NET-02397"] or "5.0V" in text["NET-02397"]:
        raise RuntimeError("P335U")
    if "108Mbps" not in text["NET-02398"] or "8MB" not in text["NET-02398"] or "5.0V" not in text["NET-02398"] or "802.11a" in text["NET-02398"] or "4个10/100" in text["NET-02398"] or "打印服务器" in text["NET-02398"] or "16MB" in text["NET-02398"]:
        raise RuntimeError("P336M")
    if "1.2A" not in text["NET-02403"] or "300g" not in text["NET-02403"] or "153×92×45" not in text["NET-02403"] or "2dBi" in text["NET-02403"] or "290g" in text["NET-02403"] or "802.11a" in text["NET-02403"]:
        raise RuntimeError("G-1000")
    if "2dBi" not in text["NET-02404"] or "290g" not in text["NET-02404"] or "1个10/100" not in text["NET-02404"] or "1.2A" in text["NET-02404"] or "300g" in text["NET-02404"] or "8个SSID" in text["NET-02404"] or "802.11a" in text["NET-02404"]:
        raise RuntimeError("G-1000 v2")
    if "LAN为4个10/100" not in text["NET-02405"] or "1.25A" not in text["NET-02405"] or "470g" not in text["NET-02405"] or "802.11a" in text["NET-02405"] or "108" in text["NET-02405"]:
        raise RuntimeError("G-2000")
    if "WDS" not in text["NET-02406"] or "0到17dBm" not in text["NET-02406"] or "802.3af" not in text["NET-02406"] or "8个SSID" in text["NET-02406"] or "310g" in text["NET-02406"] or "802.11a" in text["NET-02406"] or "1个10/100" in text["NET-02406"]:
        raise RuntimeError("G-3000H")
    if "SP-200" not in text["NET-02407"] or "509g" not in text["NET-02407"] or "4个10/100" not in text["NET-02407"] or "213×167" in text["NET-02407"] or "54Mbps" in text["NET-02407"]:
        raise RuntimeError("G-4100")
    if "双射频" not in text["NET-02408"] or "2.6kg" not in text["NET-02408"] or "246×202×73" not in text["NET-02408"] or "17dBm" in text["NET-02408"] or "8个SSID" in text["NET-02408"]:
        raise RuntimeError("G-5100")
    if "108Mbps" not in text["NET-02409"] or "203g" not in text["NET-02409"] or "1个10/100" not in text["NET-02409"] or "2dBi" in text["NET-02409"] or "290g" in text["NET-02409"] or "MIMO" in text["NET-02409"]:
        raise RuntimeError("G-570S")
    if "8个SSID" not in text["NET-02410"] or "802.11a/b/g" not in text["NET-02410"] or "310g" not in text["NET-02410"] or "290g" in text["NET-02410"] or "17dBm" in text["NET-02410"] or "108" in text["NET-02410"]:
        raise RuntimeError("NWA-3100")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["fields"] and row["disposition"] != "完全匹配":
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 24, "仍未找到": 22, "待核": 4}:
        raise RuntimeError(counts)
    racks = {row["standard_id"] for row in WRITTEN if row["rack"] is not None}
    if racks != {"NET-02377", "NET-02378", "NET-02379", "NET-02389"}:
        raise RuntimeError(racks)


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
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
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
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(expect_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price) != snap:
            raise RuntimeError(skipped)
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.spec_product_id or device.alias != prices[row["standard_id"]][3]:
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
    if detail.max_row != 1818 or detail.cell(1818, 2).value != "NET-02351" or detail.cell(1769, 2).value != "NET-02295":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(1818, 2).value}")
    if third_ws.max_row != 379 or pending.max_row != 172 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1818, col).value for col in range(1, 17)]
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
    if detail.max_row != 1868 or detail.cell(1819, 2).value != "NET-02352" or detail.cell(1868, 2).value != "NET-02426":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1819, 2).value} {detail.cell(1868, 2).value}")
    if [detail.cell(1818, col).value for col in range(1, 17)] != tail or third_added != 0 or pending_added != 4:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 379 or pending.max_row != 176 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02352 至 NET-02426 这 50 条：完全匹配 24，系列级参数 0，三方 0，仍未找到 22，待核 4，并入别名 0。已有规格的 25 条已跳过。合勤口数后缀、GigaX 和皓空没有混抄。")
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

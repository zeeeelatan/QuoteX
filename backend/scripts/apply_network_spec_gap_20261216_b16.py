"""补 NET-01094 到 NET-01156 里还没有规格页的 50 条。

跳过已经有规格页的 13 条。7005、7010、7030 只抄 7000 规格书各自的列。
PoE 和非 PoE、不同口数、带 -AP 的订货后缀没有混抄。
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
BATCH = "网络规格补采20261216-b16"
AR = "安移通/ARUBA"
AU = "傲天动联/Autelan"
ACD = "奥科/AudioCodes"
OAK = "奥克泰科/OAKTec"
BF = "巴法络/Buffalo"
BL = "佰联/Bai-link"
PL = "宝德/PowerLeader"
ITC = "保伦/ITC"
NT = "北电网络/Nortel"
SKIPPED = {
    "NET-01095", "NET-01104", "NET-01130", "NET-01131", "NET-01133", "NET-01134",
    "NET-01137", "NET-01138", "NET-01146", "NET-01152", "NET-01153", "NET-01154", "NET-01155",
}
SRC = Path("/tmp/spec50l")
EXISTING = ROOT / "data" / "device_specs" / "pdfs"
PDFS = {
    "ap15": (SRC / "ap15.pdf", "网络-安移通/ds-instant-on-ap15.pdf"),
    "c7000": (EXISTING / "网络-安移通/ds-7000-series.pdf", "网络-安移通/ds-7000-series.pdf"),
    "ag300": (SRC / "ag300.pdf", "网络-巴法络/wzr-hp-ag300h.pdf"),
}
U7K = "https://cdn.blueally.com/securewirelessworks/datasheets/ds_7000series.pdf"
U15 = "https://cdn.cs.1worldsync.com/syndication/feeds/hp-ent/inline-content/3P/6/0/60C0470BEDA37A819ED394CD993D447705BE4980_source.PDF"
U20 = "https://cdn.blueally.com/securewirelessworks/datasheets/a00017074enw.pdf"
UAG = "http://www.pacificcabling.com/Data%20Products/Routers_Switches/WZR-HP-AG300H.pdf"
UERS = "https://www.zones.com/images/pdf/avaya-ethernet-routing-switch-4000-series.pdf"
UWCR = "https://fccid.ai/m/c4df33d9f49df78d691ed1be4e6d0b306d6e97ad978a16a12406100002196d3c.pdf"
NOTE = "经销商或手册存档，低置信。"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    return kwargs


def official(standard_id, model, brand, disposition, url, summary, basis, fields, pdf=None, rack=None, site="厂商"):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url,
        source_name=site, source_kind="官网", pdf=pdf, rack=rack, confidence="高",
        method="官网文档/型号段落", note="厂商文档该型号段落。", basis=basis, summary=summary, fields=fields,
    )


def series(standard_id, model, brand, url, summary, basis, fields, pdf=None, rack=None, site="厂商"):
    return official(standard_id, model, brand, "系列级参数", url, summary, basis, fields, pdf, rack, site)


def exact(standard_id, model, brand, url, summary, basis, fields, pdf=None, site="厂商"):
    return official(standard_id, model, brand, "完全匹配", url, summary, basis, fields, pdf, None, site)


def third(standard_id, model, brand, url, source, summary, basis, fields, rack=None):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="三方", url=url,
        source_name=source, source_kind="三方", rack=rack, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE, basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, brand, disposition, url, basis):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    series("NET-01094", "Instant On AP15", AR, U15,
           "5GHz 4x4 最高 1733Mbps；2.4GHz 2x2 最高 300Mbps；1 个千兆上行",
           "QuickSpecs 的技术规格段没有按 US/RW 等区域拆开。没有抄 AP11 的 2x2/867，也没有抄 AP12 的 3x3。1.6 英寸没有写成 U。",
           rows(("无线", "射频", "5GHz 802.11ac 4x4，最高1733Mbps，支持MU-MIMO；2.4GHz 802.11n 2x2，最高300Mbps"),
                ("接口", "端口", "1个千兆上行，802.3af受电；另有12V直流口"),
                ("硬件", "尺寸", "41×183×183mm，674g")),
           pdf="ap15", site="HPE Aruba"),
    series("NET-01097", "AC 7005(RW)", AR, U7K,
           "4 个千兆电口；最多 16 个 AP；防火墙 2Gbps",
           "7000 规格书 7005 列和订货行 7005-RW。形态是 Compact，没有写 1U。没有抄 7010 的 12 个 PoE 口和 7030 的 64 个 AP。",
           rows(("接口", "端口", "4个10/100/1000BASE-T"),
                ("性能", "容量", "最多16个AP，1024个用户，防火墙2Gbps"),
                ("硬件", "形态", "Compact，无风扇，4.1×20×20cm，0.92kg"),
                ("电源", "功耗", "含USB最高16.6W；可由PoE/PoE+供电")),
           pdf="c7000", site="Aruba"),
    series("NET-01098", "AC 7010(RW)", AR, U7K,
           "12 个 PoE 口加 4 个千兆口加 2 个 SFP；最多 32 个 AP",
           "容量用 7010 列，端口用订货行 7010-RW。150W 是 PoE 预算，190W 是整机功耗。没有抄 7030 的 64 个 AP 和 8Gbps。文档写明 1 rack unit。",
           rows(("接口", "端口", "12个10/100/1000 PoE/PoE+（预算150W），加4个10/100/1000，加2个1G SFP"),
                ("性能", "容量", "最多32个AP，2048个用户，防火墙4Gbps"),
                ("硬件", "形态", "1 rack unit，4.42×31.75×33.7cm，3.4kg"),
                ("电源", "功耗", "带PoE时整机最高190W")),
           pdf="c7000", rack=1, site="Aruba"),
    series("NET-01099", "AC 7030(RW)", AR, U7K,
           "8 个双角色口；最多 64 个 AP；防火墙 8Gbps",
           "7030 列和订货行 7030-RW。没有并入已有规格的 Aruba 7030，价格和系列不同。没有抄 7010 的 12 个 PoE 口。文档写明 1 rack unit。",
           rows(("接口", "端口", "8个10/100/1000或8个1GBASE-X SFP双角色口"),
                ("性能", "容量", "最多64个AP，4096个用户，防火墙8Gbps"),
                ("硬件", "形态", "1 rack unit，4.4×30.5×21.1cm，2.06kg"),
                ("电源", "功耗", "55W")),
           pdf="c7000", rack=1, site="Aruba"),
    series("NET-01100", "OfficeConnect OC20", AR, U20,
           "5GHz 2x2 最高 867Mbps；2.4GHz 最高 400Mbps；1 个千兆口",
           "OfficeConnect OC20 规格书。US 和 RW 共用这一段。规格书这次没有下到，只留链接。没有抄 AP-207。1.6 英寸没有写成 U。",
           rows(("无线", "射频", "5GHz 802.11ac 2x2，最高867Mbps（2SS/VHT80）；2.4GHz 最高400Mbps（2SS/VHT40）"),
                ("接口", "端口", "1个10/100/1000BASE-T"),
                ("无线", "天线", "2根内置下倾全向天线，2.4GHz 3.4dBi，5GHz 6.6dBi"),
                ("硬件", "尺寸", "5.9×5.9×1.6英寸，380g"),
                ("电源", "功耗", "802.3af/at或12V直流；PoE最高12.3W，直流最高10.1W")),
           site="HPE Aruba"),
    third("NET-01103", "M1KB-D2-2AC", ACD, "https://www.provantage.com/service/searchsvcs/x/0/compare/AUDC083", "Provantage",
          "Mediant 1000B；6 个千兆口；双交流电源；1U",
          "经销商参数页写明订货号 M1KB-D2-2AC 是 Mediant 1000B。2GB 是标准内存，不是缓存。",
          rows(("硬件", "类型", "Mediant 1000B 语音网关"),
               ("接口", "端口", "6个10/100/1000 RJ-45"),
               ("电源", "电源", "双交流电源"),
               ("硬件", "高度", "1U"),
               ("硬件", "内存", "标准内存2GB"),
               ("接口", "扩展", "后部8个AMC槽")),
          rack=1),
    third("NET-01110", "WCR-G300", BF, UWCR, "fccid.ai",
          "4 个百兆 LAN 加 1 个百兆 WAN；11n 最高 300Mbps",
          "Buffalo 用户手册的存档副本把 WCR-G300 和 WCR-HP-G300 写在同一规格表。这里只取点名 WCR-G300 的尺寸行和共用端口。没有抄千兆口。",
          rows(("无线", "射频", "2.4GHz 802.11n/g/b，规格表最高300Mbps"),
               ("接口", "端口", "LAN 4个10/100，WAN 1个10/100"),
               ("硬件", "尺寸", "118×104×23mm，144g"),
               ("电源", "功耗", "手册未拆开两款，最大约5.8W"))),
    exact("NET-01116", "WHR-G300N", BF, "https://www.buffalo.jp/product/detail/whr-g300n.html",
          "2.4GHz 11n 最高 300Mbps；4 个百兆 LAN 加 1 个百兆 WAN；最大 6W",
          "官网型号页就是 WHR-G300N。没有抄高功率 WHR-HP-G300N 的 4.95W 和 142mm 尺寸。",
          rows(("无线", "射频", "2.4GHz 802.11n/g/b，最高300Mbps"),
               ("无线", "天线", "2根，2发2收"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"),
               ("电源", "功耗", "最大6W，AC100V"),
               ("硬件", "尺寸", "25×140×127mm，约200g")),
          site="Buffalo"),
    exact("NET-01118", "WHR-G54S", BF, "https://www.buffalo.jp/product/detail/whr-g54s.html",
          "11g 最高 54Mbps；4 个百兆 LAN 加 1 个百兆 WAN；最大 3.4W",
          "官网型号页就是 WHR-G54S。没有抄高功率 WHR-HP-G54 的 4.5W，也没有抄 -AP 后缀。",
          rows(("无线", "射频", "802.11g/b，最高54Mbps"),
               ("无线", "天线", "外置无指向性天线"),
               ("接口", "端口", "LAN 4个10/100，WAN 1个10/100"),
               ("电源", "功耗", "最大3.4W，AC100V"),
               ("硬件", "尺寸", "28×130×144mm，245g")),
          site="Buffalo"),
    exact("NET-01120", "WHR-HP-G300N", BF, "https://www.buffalo.jp/product/detail/whr-hp-g300n.html",
          "2.4GHz 11n 最高 300Mbps；4 个百兆 LAN；最大 4.95W",
          "官网型号页就是高功率 WHR-HP-G300N。没有抄 WHR-G300N 的 6W 和 25×140×127mm。",
          rows(("无线", "射频", "2.4GHz 802.11n/g/b，最高300Mbps"),
               ("无线", "天线", "2根可变天线，2发2收"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"),
               ("电源", "功耗", "最大4.95W，AC100-120V"),
               ("硬件", "尺寸", "142×124×25mm，约230g")),
          site="Buffalo"),
    exact("NET-01121", "WHR-HP-G54", BF, "https://www.buffalo.jp/product/detail/whr-hp-g54.html",
          "11g 最高 54Mbps；4 个百兆 LAN；最大 4.5W",
          "官网型号页就是高功率 WHR-HP-G54。没有抄 WHR-G54S 的 3.4W，也没有抄 -AP 后缀。",
          rows(("无线", "射频", "802.11g/b，最高54Mbps，高功率"),
               ("接口", "端口", "LAN 4个10/100，WAN 1个10/100"),
               ("电源", "功耗", "最大4.5W，AC100V"),
               ("硬件", "尺寸", "28×130×144mm，245g")),
          site="Buffalo"),
    third("NET-01113", "WCR-HP-G300", BF, UWCR, "fccid.ai",
          "4 个百兆 LAN 加 1 个百兆 WAN；尺寸与 WCR-G300 相同",
          "同一本手册点名 WCR-HP-G300，尺寸行和 WCR-G300 写成相同数字。手册没有另写高功率的发射功率，所以不补一个功率差。",
          rows(("无线", "射频", "2.4GHz 802.11n/g/b，规格表最高300Mbps"),
               ("接口", "端口", "LAN 4个10/100，WAN 1个10/100"),
               ("硬件", "尺寸", "118×104×23mm，144g"),
               ("电源", "功耗", "手册未拆开两款，最大约5.8W"))),
    exact("NET-01126", "WZR-HP-AG300H", BF, UAG,
          "并发双频，每频最高 300Mbps；4 个千兆 LAN 加 1 个千兆 WAN",
          "规格书标题就是 WZR-HP-AG300H。300Mbps 是无线最大速率。没有抄单频型号，也没有抄 450Mbps 的 G450H。",
          rows(("无线", "射频", "并发双频2.4GHz/5GHz，每频最高300Mbps，2x2"),
               ("接口", "端口", "LAN 4个10/100/1000，WAN 1个10/100/1000，USB 2.0 ×1"),
               ("电源", "功耗", "最大13.2W；外置电源输入AC100-240V，输出12V直流"),
               ("硬件", "尺寸", "1.4×6.5×6.2英寸，11.65盎司")),
          pdf="ag300", site="Buffalo"),
    exact("NET-01128", "WZR-HP-G450H", BF, "https://www.buffalo.jp/product/detail/wzr-hp-g450h.html",
          "2.4GHz 11n 最高 450Mbps；4 个千兆 LAN 加 1 个千兆 WAN；最大 18W",
          "官网型号页就是 WZR-HP-G450H。450Mbps 是无线最大速率。没有抄 AG300H 的双频 300Mbps 和 13.2W。",
          rows(("无线", "射频", "2.4GHz 802.11n/g/b，最高450Mbps"),
               ("无线", "天线", "外置3根，3发3收"),
               ("接口", "端口", "LAN 4个1000BASE-T，WAN 1个1000BASE-T，USB 2.0 ×1"),
               ("电源", "功耗", "最大18W，AC100V"),
               ("硬件", "尺寸", "35×158×165mm，404g")),
          site="Buffalo"),
    third("NET-01147", "AL4500F02-E6", NT, UERS, "Zones",
          "ERS 4550T；48 个百兆口加 2 个 Combo",
          "Avaya 订货表 AL4500?02-E6 对应 ERS 4550T，库内 F 落在通配符位置。没有抄 PoE 的 ?12，也没有把堆叠上限写成交换容量。",
          rows(("接口", "端口", "48个10/100BASE-TX，加2个Combo 10/100/1000/SFP"),
               ("硬件", "类型", "ERS 4550T，带Hi-Stack"))),
    third("NET-01148", "AL4500F05-E6", NT, UERS, "Zones",
          "ERS 4524GT；24 个千兆口，含 4 个共用 SFP",
          "订货表 AL4500?05-E6 对应 ERS 4524GT。没有抄 ?02 的 48 个百兆口，也没有抄 ?06 的万兆口。",
          rows(("接口", "端口", "24个10/100/1000BASE-T，其中4个与SFP共用"),
               ("硬件", "类型", "ERS 4524GT"))),
    third("NET-01149", "AL4500F12-E6", NT, UERS, "Zones",
          "ERS 4550T-PWR；48 个百兆 PoE 口加 2 个 Combo",
          "订货表 AL4500?12-E6 对应 802.3af 的 ERS 4550T-PWR。没有抄不带 PoE 的 ?02。",
          rows(("接口", "端口", "48个10/100BASE-TX，支持802.3af PoE，加2个Combo"),
               ("硬件", "类型", "ERS 4550T-PWR"))),
    third("NET-01150", "AL4500F13-E6", NT, UERS, "Zones",
          "ERS 4526T-PWR；24 个百兆 PoE 口加 2 个 Combo",
          "订货表 AL4500?13-E6 对应 ERS 4526T-PWR。没有抄 48 口的 4550T-PWR。",
          rows(("接口", "端口", "24个10/100BASE-TX，支持802.3af PoE，加2个Combo"),
               ("硬件", "类型", "ERS 4526T-PWR"))),
    third("NET-01151", "BAYSTACK 350-24T", NT, "https://www.hardwarejet.com/en/product/nortel-al2012e17", "HardwareJet",
          "24 个百兆口；1 个扩展槽；交换容量 2.5Gbps",
          "经销商页转述 BayStack 350-24T 为 24 个 10/100Base-TX 加 1 个 MDA 槽。另一页写 2U，和 2.8 英寸冲突，高度不填。没有抄 460 的 PoE。",
          rows(("接口", "端口", "24个10/100Base-TX，1个MDA扩展槽"),
               ("性能", "交换容量", "2.5Gbps"),
               ("电源", "输入", "AC 110V或220V"))),
    third("NET-01156", "BayStack 460-24T-PWR", NT, "https://www.manualslib.com/manual/113162/Nortel-Baystack-460-24t-Pwr.html", "ManualsLib",
          "24 个百兆口均可供电；1 个 MDA 槽；交换容量 2.56Gbps",
          "手册站上的 Nortel 产品简介点名 BayStack 460-24T-PWR。2.56Gbps 留在规格文本，没有写入交换容量栏。没有抄 450-24T。",
          rows(("接口", "端口", "24个10/100，全部可供电，802.3af PoE；1个MDA槽，1个级联槽"),
               ("性能", "交换容量", "2.56Gbps，转发最多3.2Mpps"),
               ("电源", "功耗", "最大400W，输入100-240VAC"))),
]
UNWRITTEN = [
    miss("NET-01096", "7720", AR, "仍未找到", U7K, "7000 和 7200 规格书的列里没有 7720。不把它当成 7220。"),
    miss("NET-01101", "AP5000-NM-H", AU, "仍未找到", "", "官网和三方目录没有找到傲天动联 AP5000-NM-H 自己的规格页。"),
    miss("NET-01102", "AX5000", AU, "仍未找到", "", "查到的 AX5000 是 Beckhoff 伺服驱动，不是傲天动联。不抄。"),
    miss("NET-01105", "TG900-MSBG", ACD, "仍未找到", "", "没有找到 TG900-MSBG 自己的规格页。不从 Mediant 1000B 抄。"),
    miss("NET-01106", "JPOS-4", OAK, "仍未找到", "", "没有找到奥克泰科 JPOS-4 自己的规格页。"),
    miss("NET-01107", "WBMR-G125-AP", BF, "仍未找到", "", "没有找到 WBMR-G125-AP 自己的规格页。不从 WHR-G125 抄。"),
    miss("NET-01108", "WCA-G", BF, "仍未找到", "", "没有找到 WCA-G 自己的规格页。"),
    miss("NET-01109", "WCR-300S", BF, "仍未找到", "", "没有找到 WCR-300S 自己的规格页。不从 WCR-G300 抄。"),
    miss("NET-01111", "WCR-G54", BF, "仍未找到", "", "没有找到 WCR-G54 自己的规格页。不从 WHR-G54S 抄。"),
    miss("NET-01112", "WCR-GN", BF, "仍未找到", "", "没有找到 WCR-GN 自己的规格页。不从 WCR-G300 抄。"),
    miss("NET-01114", "WCR-HP-GN", BF, "仍未找到", "", "没有找到 WCR-HP-GN 自己的规格页。不从 WCR-HP-G300 抄。"),
    miss("NET-01115", "WHR-G125-AP", BF, "仍未找到", "", "没有找到 WHR-G125-AP 自己的规格页。"),
    miss("NET-01117", "WHR-G300NV2", BF, "仍未找到", "", "开源页把 V2 当成另一平台。没有 V2 自己的规格页，不抄 WHR-G300N。"),
    miss("NET-01119", "WHR-G54S-AP", BF, "待核", "https://www.buffalo.jp/product/detail/whr-g54s.html", "官网规格页是 WHR-G54S，没有 -AP 独立列。不抄。"),
    miss("NET-01122", "WHR-HP-G54-AP", BF, "待核", "https://www.buffalo.jp/product/detail/whr-hp-g54.html", "官网规格页是 WHR-HP-G54，没有 -AP 独立列。不抄。"),
    miss("NET-01123", "WYR-G54", BF, "仍未找到", "", "没有找到 WYR-G54 自己的规格页。"),
    miss("NET-01124", "WZR2-G300N", BF, "仍未找到", "", "没有找到 WZR2-G300N 自己的规格页。不从 WZR-G300N 抄。"),
    miss("NET-01125", "WZR-G300N", BF, "仍未找到", "", "没有找到 WZR-G300N 自己的规格页。不从双频 AG300H 抄。"),
    miss("NET-01127", "WZR-HP-G300NH2", BF, "仍未找到", "", "只找到固件下载页，没有端口和速率。不从 G450H 抄。"),
    miss("NET-01129", "WZR-RS-G54", BF, "仍未找到", "", "没有找到 WZR-RS-G54 自己的规格页。"),
    miss("NET-01132", "AP303C", BL, "仍未找到", "", "没有找到佰联 BiPAP AP303C 的规格页。不把 Aruba AP-303 抄过来。"),
    miss("NET-01135", "PL-1708", PL, "仍未找到", "", "没有找到宝德 PL-1708 自己的规格页。不从 PL-1708E 或其他口数抄。"),
    miss("NET-01136", "PL-1708E", PL, "仍未找到", "", "没有找到宝德 PL-1708E 自己的规格页。"),
    miss("NET-01139", "PL-2416X", PL, "仍未找到", "", "没有找到宝德 PL-2416X 自己的规格页。"),
    miss("NET-01140", "PL-2716E", PL, "仍未找到", "", "没有找到宝德 PL-2716E 自己的规格页。"),
    miss("NET-01141", "PL-4804T", PL, "仍未找到", "", "没有找到宝德 PL-4804T 自己的规格页。不从 PL-4804X 抄。"),
    miss("NET-01142", "PL-4804X", PL, "仍未找到", "", "没有找到宝德 PL-4804X 自己的规格页。"),
    miss("NET-01143", "PL-4806XG", PL, "仍未找到", "", "没有找到宝德 PL-4806XG 自己的规格页。"),
    miss("NET-01144", "H1008P", ITC, "待核", "https://e-catalog.com/ONV-H1008P.htm", "能查到的 H1008P 是 ONV 的交换机，不是保伦/ITC。不抄。"),
    miss("NET-01145", "AAS3408", NT, "仍未找到", "", "没有找到北电 AAS3408 自己的规格页。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1094, 1157) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "867" in text["NET-01094"] or "4x4" not in text["NET-01094"] or "1733" not in text["NET-01094"]:
        raise RuntimeError("AP15 射频混了")
    if "4x4" in text["NET-01100"] or "1733" in text["NET-01100"] or "867" not in text["NET-01100"]:
        raise RuntimeError("OC20 射频混了")
    if "12个" in text["NET-01097"] or "64个" in text["NET-01097"] or "8Gbps" in text["NET-01097"]:
        raise RuntimeError("7005 混了")
    if "64个" in text["NET-01098"] or "8Gbps" in text["NET-01098"] or "12个" not in text["NET-01098"]:
        raise RuntimeError("7010 混了")
    if "12个" in text["NET-01099"] or "32个" in text["NET-01099"] or "8Gbps" not in text["NET-01099"]:
        raise RuntimeError("7030 混了")
    if "4.95" in text["NET-01116"] or "6W" not in text["NET-01116"]:
        raise RuntimeError("G300N 功耗混了")
    if "6W" in text["NET-01120"] or "4.95" not in text["NET-01120"]:
        raise RuntimeError("HP-G300N 功耗混了")
    if "4.5W" in text["NET-01118"] or "3.4W" not in text["NET-01118"]:
        raise RuntimeError("G54S 功耗混了")
    if "3.4W" in text["NET-01121"] or "4.5W" not in text["NET-01121"]:
        raise RuntimeError("HP-G54 功耗混了")
    if "450" in text["NET-01126"] or "5GHz" not in text["NET-01126"] or "13.2" not in text["NET-01126"]:
        raise RuntimeError("AG300H 混了")
    if "13.2" in text["NET-01128"] or "450" not in text["NET-01128"] or "1000" not in text["NET-01128"]:
        raise RuntimeError("G450H 混了")
    if "1000" in text["NET-01110"] or "1000" in text["NET-01113"]:
        raise RuntimeError("WCR 被写成千兆")
    if "PoE" in text["NET-01147"] or "48个" not in text["NET-01147"]:
        raise RuntimeError("4550T 混了")
    if "48个" in text["NET-01148"] or "PoE" in text["NET-01148"] or "1000" not in text["NET-01148"]:
        raise RuntimeError("4524GT 混了")
    if "PoE" not in text["NET-01149"] or "24个" in text["NET-01149"]:
        raise RuntimeError("4550T-PWR 混了")
    if "48个" in text["NET-01150"] or "PoE" not in text["NET-01150"]:
        raise RuntimeError("4526T-PWR 混了")
    if "PoE" in text["NET-01151"] or "PoE" not in text["NET-01156"]:
        raise RuntimeError("350 和 460 混了")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 6, "系列级参数": 5, "三方": 9, "仍未找到": 27, "待核": 3}:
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
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for sid in SKIPPED:
        if not one(db, sid).spec_product_id:
            raise RuntimeError(f"{sid} 应已有规格")
    if not one(db, "NET-01075").spec_product_id:
        raise RuntimeError("Aruba 7030 应已有规格")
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
    if one(db, "NET-01075").spec_summary is None and one(db, "NET-01075").spec_product_id is None:
        raise RuntimeError("Aruba 7030 被清空")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"]
    if detail.max_row != 818 or detail.cell(818, 2).value != "NET-01093" or detail.cell(769, 2).value != "NET-01043":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or wb["并入别名"].cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_before, pending_before, alias_before = third_ws.max_row, pending.max_row, wb["并入别名"].max_row
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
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
                excel_row = third_ws.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    new_ids = {detail.cell(row, 2).value for row in range(819, 869)}
    if detail.max_row != 868 or detail.cell(819, 2).value != "NET-01094" or detail.cell(868, 2).value != "NET-01156":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(819, 2).value} {detail.cell(868, 2).value}")
    if detail.cell(818, 2).value != "NET-01093" or SKIPPED & new_ids or third_added != 9 or pending_added != 3:
        raise SystemExit(f"附表不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != third_before + 9 or pending.max_row != pending_before + 3 or wb["并入别名"].max_row != alias_before:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01094 至 NET-01156 跳过已有规格的 13 条后这 50 条：完全匹配 6，系列级参数 5，三方 9，仍未找到 27，待核 3，并入别名 0。7005、7010、7030 只抄了各自的列，PoE 和 -AP 后缀没有混抄。")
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

"""写入 NET-00343 到 NET-00441 里还没有规格页的 50 条。

Alteon 4408 不抄 4416。5412 的高度没有 U，不改 rack_units。
4408C、4408 的 1G/2G、5412 的容量后缀、5224 的 XL 后缀只记待核。
PAS3716 只用官方新闻稿的 1.5 Gbps、Giga x 16 口和 SSL 3000 TPS。
带容量后缀而没有自己列的不抄基础列。不改 original_price 和 template_id。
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
TMP = Path("/tmp/spec50b")
OTHER_ROOT = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261215-b5"
FROZEN = [
    "NET-00122", "NET-00123", "NET-00124", "NET-00125", "NET-00136", "NET-00137",
    "NET-14204", "NET-14205", "NET-14206", "NET-14207", "NET-14208",
    "NET-00264", "NET-00265", "NET-00288", "NET-00289", "NET-00292", "NET-00301",
    "NET-00319", "NET-00320",
]
EXPECTED = [f"NET-{number:05d}" for number in [
    343, 344, 345, 346, 347, 351, 352, 353, 354, 355,
    367, 368, 369, 370, 371, 372, 373, 380, 382, 392,
    394, 395, 396, 398, 399, 400, 401, 402, 403, 404, 405,
    407, 409, 410, 411, 412, 418, 419, 420, 421, 422,
    423, 424, 426, 427, 431, 437, 438, 440, 441,
]]

PDFS = {
    "alteon": {
        "src": TMP / "alteon.pdf", "size": 277404,
        "rel": "网络-Radware/radware-alteon-tech-spec.pdf",
        "url": "https://cdn.blueally.com/radappliances/datasheets/tech-specs/alteon-tech-spec.pdf",
        "note": "Radware Alteon Technical Specifications。只使用该型号自己的列。",
    },
    "lm4000": {
        "src": TMP / "lm4000.pdf", "size": 228067,
        "rel": "网络-KEMP/kemp-loadmaster-4000-datasheet.pdf",
        "url": "https://www.unifiedcommunications.com/documents/pdf/ds_kemp_lm_4000.pdf",
        "note": "KEMP LoadMaster 4000 Data Sheet，2015-10。整份只有这一型号。",
    },
}
AD_URL = "https://ezylan.com/wp-content/uploads/2021/06/AppDirector_Brochures_Spec.pdf"
AD_NOTE = "Radware 2008 AppDirector 手册。下载文件不完整，只保留链接。"
CN_URL = "https://docs.netapp.com/us-en/ontap-systems-switches/switch-netapp-cn1610/switch-overview-cn1610.html"
CN_GUIDE = "https://docs.netapp.com/p/ontap-systems/switches/Administrators-Guide-cn1610.pdf"
PAS_URL = "https://prtimes.jp/main/html/rd/p/000000011.000000636.html"
LM3000_URL = "https://itinstock.com/kemp-loadmaster-lm-3000-4x-1gbe-layer7-nsa3130-lm3000-rackmount-load-balancer-90873-p.asp"
ALTEON_URL = PDFS["alteon"]["url"]

FIBER = "1000Base-SX: 62.5 micron MM fiber 0.2 m to 275 m; 50 micron MM fiber 0.2 m to 550 m. 1000Base-LX up to 10 km; 1000Base-ZX up to 80 km."
CONSOLE = "DB-9 serial connection; Female DCE interface for out-of-band management"
ENV_AD = "Operating temperature: 0°C to 40°C (32°F to 104°F); Humidity: 5% to 95% non-condensing"
SUPPLY = "Auto-range supply: AC 100-240V 50~60Hz; DC -42~-72V"


def link_source(url: str, note: str, site: str) -> dict:
    return {"url": url, "note": note, "rel": None, "site": site}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def ods_platform(throughput: str, ssl: str, compression: str, fabric: str, layer2: str,
                 sessions: str, processor: str, memory: str, ports: str | None,
                 dimensions: str | None, weight: str, power: str) -> list[tuple[str, str, str]]:
    fields = [
        ("性能", "Nominal Throughput", throughput),
        ("性能", "SSL TPS", ssl),
        ("性能", "Compression", compression),
        ("性能", "Non-blocking Switch Fabric", fabric),
        ("性能", "Layer 2 Switching", layer2),
        ("性能", "Simultaneous Sessions", sessions),
        ("硬件", "Routing Protocols", "OSPF, RIP, RIP II"),
        ("硬件", "Processor", processor),
        ("硬件", "Memory", memory),
    ]
    fields = [field for field in fields if field[2]]
    if ports:
        fields.append(("接口", "Gigabit/GBIC Ports", ports))
    fields.extend([
        ("接口", "1000Base operating distance", FIBER),
        ("接口", "USB Port", "On front panel"),
        ("接口", "LCD Screen", "On front panel"),
        ("接口", "RS-232C Console", CONSOLE),
    ])
    if dimensions:
        fields.append(("硬件", "Dimensions", dimensions))
    fields.extend([
        ("硬件", "Weight", weight),
        ("环境", "Environmental", ENV_AD),
        ("电源", "Power", power),
    ])
    return fields


DIM_BOTH = (
    "1U: Width 424 mm (17 in.); Depth 600 mm (24 in.); Height 44 mm (1.7 in.). "
    "2U: Width 424 mm (17 in.); Depth 600 mm (24 in.); Height 88 mm (3.4 in.). "
    "EIA Rack or Standalone: 482 mm (19 in.)"
)
PORTS_4G = "4 Gigabit Ethernet Ports (Copper or Fiber)"
PORTS_16 = "12 Gigabit Ethernet Ports (Copper) + 4 Gigabit Fiber Ports (SFP-GBIC Mini)"
PORTS_10G = "4 10 Gigabit Fiber Ports (XFP pluggable optics) + 4 Gigabit Fiber Ports (SFP-GBIC Mini) + 8 Gigabit Ethernet Ports (Copper)"
POWER = "Power consumption: {watts}; Heat dissipation: {heat}; {dual}"

SERIES1 = dict(ssl="500 TPS scalable to 10,000 TPS", compression="100 Mbps scalable to 250 Mbps",
               fabric="NA", layer2="NA", sessions="Up to 5M",
               processor="AMD Opteron dual-core 2.2 GHz", memory="Up to 2GB", ports=PORTS_4G,
               dimensions=DIM_BOTH, weight="1U: 9.1 kg (20 lbs); 2U: 10.4 kg (23 lbs)",
               power=SUPPLY + "; " + POWER.format(watts="110W", heat="375.1 BTU/h", dual="Dual power supply (AC/DC) in 2U form"))
AD1004 = ods_platform("AppDirector 1004: Up to 1 Gbps", **SERIES1)
AD504 = ods_platform("AppDirector 504: Up to 500 Mbps", **SERIES1)
AD2016 = ods_platform(
    "AppDirector 2016: Up to 2 Gbps", "500 TPS scalable to 10,000 TPS", "100 Mbps scalable to 250 Mbps",
    "48 Gbps", "Wire-speed", "Up to 8M", "AMD Opteron dual-core 2.6 GHz", "Up to 4GB", PORTS_16,
    DIM_BOTH, "1U: 9.1 kg (20 lbs); 2U: 10.4 kg (23 lbs)",
    SUPPLY + "; " + POWER.format(watts="188W", heat="641.08 BTU/h", dual="Dual power supply (AC/DC) in 2U form"),
)
AD4016XL = ods_platform(
    "AppDirector 4016 XL: Up to 4 Gbps", "5,000 TPS scalable to 30,000 TPS",
    "500 Mbps scalable to 1 Gbps (optional hardware compression)",
    None, None, None, "2 AMD Opteron dual-core 2.6 GHz", "Up to 12GB", None,
    None, "1U: 9.1 kg (20 lbs); 2U: 10.9 kg (23 lbs)",
    SUPPLY + "; " + POWER.format(watts="228W", heat="777.48 BTU/h", dual="Dual power supply (AC/DC) in 2U form"),
)
AD8016 = ods_platform(
    "AppDirector 8016: Up to 8 Gbps", "NA", "NA", "400 Gbps", "Wire-speed", "Up to 11.5M",
    "2 AMD Opteron dual-core 2.6 GHz", "8GB", PORTS_10G,
    "2U: Width 424 mm (17 in.); Depth 600 mm (24 in.); Height 88 mm (3.4 in.); EIA Rack or Standalone: 482 mm (19 in.)",
    "2U: 18 kg (40 lbs)",
    SUPPLY + "; " + POWER.format(watts="571W", heat="1948 BTU/h", dual="Dual power supply (AC/DC)"),
)
AD202 = rows(
    ("性能", "Nominal Throughput", "Up to 200 Mbps wire-speed"),
    ("性能", "Non-Blocking Backplane Speed", "9.6 Gbps"),
    ("性能", "Layer 2 Switching", "Wire-Speed"),
    ("性能", "Simultaneous Sessions", "500K"),
    ("硬件", "Routing Protocols", "OSPF, RIP, RIP II"),
    ("硬件", "RISC Processor", "Motorola PPC 750 266 MHz"),
    ("硬件", "Network Processor", "NA"),
    ("硬件", "Memory", "Up to 256 MB"),
    ("接口", "Gigabit/GBIC Ports", "0/0/2"),
    ("接口", "802.3ae 10G Ports", "NA"),
    ("接口", "10/100 Ethernet Ports", "8"),
    ("接口", "1000Base-SX operating distance", "62.5 micron MM fiber 0.2 to 275 m; 50 micron MM fiber 0.2 to 550 m"),
    ("接口", "1000Base-LX/ZX Operating Distance", "N/A"),
    ("接口", "RS-232C Console", CONSOLE),
    ("硬件", "Dimensions", "432mm x 475mm (17x18.7 in.); 19 inch EIA rack or standalone; Height: 44mm (1U); Weight: 3.85 kg (8.5 lbs)"),
    ("环境", "Environmental", "Operating Temperature: 0-40 C; Humidity (non-condensing): 5-95%"),
    ("电源", "Power", "Auto-range supply: 100-250V 50-60Hz or 38-72V DC; Power Consumption: 35 Watts; Heat Dissipation: 119.5 BTU/h"),
)
ALTEON5412 = rows(
    ("性能", "Available throughput licenses", "8, 12, 16 and 20 Gbps"),
    ("性能", "ADC-VX instances", "Yes, up to 28 instances"),
    ("性能", "Layer 4 connections per second", "725,000 CPS"),
    ("性能", "Layer 7 requests per second", "965,000 RPS"),
    ("性能", "SSL connections per second, 2K keys (Std/XL/Extreme)", "700 / 11,250 CPS"),
    ("性能", "SSL throughput, 2K keys (Std/XL/Extreme)", "2.7 / 5 Gbps"),
    ("性能", "Compression (Std/XL/Extreme)", "2 Gbps"),
    ("硬件", "Routing Protocols", "OSPF, RIP, RIP II, BGP"),
    ("硬件", "Processor", "2 x quad-core CPUs"),
    ("硬件", "Memory", "16GB up to 32GB"),
    ("接口", "Traffic Ports", "4 x 10GbE XFP; 4 x 1GbE SFP; 8 x 1GbE RJ45"),
    ("接口", "Pluggable Optics", "XFP-SR; XFP-LR; 1000BASE-SX; 1000BASE-LX; 1000BASE-ZX; 1000BASE-T"),
    ("接口", "LCD Screen", "Yes"),
    ("接口", "USB Port", "Yes"),
    ("接口", "RS-232C Console", "RJ-45 Serial Connection"),
    ("电源", "Power", "Auto-range supply: AC 100-240 V, 47-63 Hz; DC -36~-72 V; Power consumption: 510 W; Dual power supply is included (AC/DC)"),
    ("电源", "Heat dissipation", "1739 BTU/h"),
    ("硬件", "Dimensions", "Width: 432 mm (17 in); Depth: 609 mm (24 in); Height: 88 mm (3.4 in); EIA Rack or Standalone: 482 mm (19 in)"),
    ("硬件", "Weight (Std/XL/Extreme)", "Dual power supply: 15.44 kg (34 lbs) / 15.94 kg (35.1 lbs)"),
    ("环境", "Environmental", "Operating temperature: 0-40 C (32-104 F); Humidity: 10% to 95% non-condensing"),
    ("脚注", "Certifications", "Safety: CE LVD (EN 60950-1), CB IEC 60950-1, CCC, cTUVus. EMC: CE EMC (EU directive 2004/108/EC), FCC Part 15B Class A, ICES-003, VCCI, C-Tick"),
)
LM4000 = rows(
    ("性能", "Max Balancer L4 Throughput", "Up To 6.2Gbps"),
    ("性能", "Max Balancer L7 Throughput", "Up To 6.0 Gbps"),
    ("性能", "L7 (http) requests per second", "165,000"),
    ("性能", "L7 concurrent connections", "250,000"),
    ("性能", "L4 concurrent connections", "15,200,000"),
    ("性能", "TLS (SSL) Acceleration", "2K Keys up to 2500 TPS; 1K keys up to 5000 TPS"),
    ("性能", "Virtual and Real Servers", "Up to 500 Virtual and 1000 Real Servers"),
    ("硬件", "Processor", "Intel Xeon Quad Core Processor"),
    ("硬件", "Memory", "8 GB RAM"),
    ("接口", "Ethernet Ports", "2 X 1GbE Auto-negotiating, Full Duplex Eth. Ports; 2 X 10G (SFP+) Ports"),
    ("接口", "Local admin", "serial and VGA/USB"),
    ("硬件", "Dimensions", "Dimension (1U): 434mm (W) x 394.3mm (D) x 42.4mm (H)"),
    ("硬件", "Weight", "17.76lbs (7.9kg)"),
    ("电源", "Power supply", "250W power supply"),
)
LM3000 = rows(
    ("性能", "Max Balancer L4 Throughput", "Up To 1.7Gbps"),
    ("性能", "Max Balancer L7 Throughput", "Up To 1.5Gbps"),
    ("性能", "Max Interface Throughput", "4 X 949.2Mbps"),
    ("性能", "L7 (http) requests per second", "69,000"),
    ("性能", "L7 concurrent connections", "100,000"),
    ("性能", "L4 concurrent connections", "8,600,000"),
    ("性能", "SSL Acceleration", "2K Keys up to 1,000 TPS; 1K keys up to 2,000 TPS"),
    ("硬件", "Processor", "Intel Dual Core Processor"),
    ("硬件", "Memory", "4 GB RAM"),
    ("硬件", "Storage", "Solid State Storage"),
    ("接口", "Ethernet Ports", "4 X GbE Auto-negotiating, Full Duplex ports"),
    ("硬件", "Dimensions", "426mm (W) x 365mm (D) x 44mm (H)"),
    ("硬件", "Weight", "15.4lbs (7kg)"),
    ("电源", "Power supply", "200W ATX power supply"),
    ("电源", "Total Power Consumption", "164 W"),
    ("电源", "Input Voltage", "100-240 VAC; 47-63Hz; 4~2 A"),
    ("电源", "Total BTU Heat Output", "559"),
    ("环境", "Operating Temperature", "32 to 104 F (0 to 40 C)"),
    ("环境", "Storage Temperature", "-4 to 167 F (-20 to 75 C)"),
    ("环境", "Operating Relative Humidity", "10% to 90% non-condensing"),
    ("脚注", "Part number", "NSA3130-LM3000"),
)
CN1610 = rows(
    ("硬件", "Device type", "managed Layer 2 cluster switch"),
    ("接口", "SFP+ ports", "16 10-Gigabit SFP+ ports"),
    ("接口", "Management port", "dedicated 1-Gigabit Ethernet RJ45 management port"),
    ("接口", "Management access", "console port, Telnet or SSH; CLI or SNMP"),
    ("硬件", "Form factor", "1U"),
    ("电源", "Power and fans", "redundant power supplies and fan trays that support hot swapping"),
    ("接口", "SFP speed", "SFP+ default 10 Gbps, autonegotiation disabled; SFP default 1 Gbps, autonegotiation enabled"),
    ("性能", "Link aggregation", "up to eight LAGs with eight member ports per LAG"),
    ("硬件", "L2FDB", "up to 8K entries"),
    ("接口", "Jumbo frames", "default MTU 1518 bytes; jumbo MTU up to 9216 bytes"),
)
PAS3716 = rows(
    ("性能", "スループット", "1.5Gbps"),
    ("接口", "外部I/F", "Giga x 16 Port"),
    ("性能", "SSL処理性能", "3,000TPS（オプション）"),
    ("电源", "消費電力", "87W（SSL無し）～102W（SSL有り）"),
    ("硬件", "存储", "ハードディスクを実装しない。フラッシュメモリ"),
    ("电源", "电源", "電源を二重化"),
    ("脚注", "合规", "RoHS指令適合"),
)


def item(sid: str, model: str, brand: str, fields, basis: str, summary: str, disposition: str,
         source: dict, rack: float | None, confidence: str, source_kind: str, source_name: str) -> dict:
    return {
        "standard_id": sid, "model": model, "brand": brand, "fields": fields, "basis": basis,
        "summary": summary, "disposition": disposition, "source": source, "rack": rack,
        "confidence": confidence, "source_kind": source_kind, "source_name": source_name,
    }


def official(url: str, note: str, site: str, pdf: str | None = None) -> dict:
    source = link_source(url, note, site)
    if pdf:
        source.update(PDFS[pdf])
        source["site"] = site
    return source


RADWARE = "Radware/Radware"
WRITTEN = [
    item("NET-00380", "LM-3000", "KEMP/KEMP", LM3000,
         "经销商 IT In Stock 的 LM-3000 单型号页。吞吐 1.7/1.5 Gbps，4 个 GbE，内存 4 GB。没有抄 LM-4000 的 6 Gbps、8 GB 和 10G 口。高度只写了 44mm，没有写 U，不改 rack_units。",
         "三方；L4 1.7 Gbps；4x GbE；4 GB", "三方",
         link_source(LM3000_URL, "经销商页面，低置信。没有官网 PDF。", "IT In Stock"),
         None, "低", "三方", "IT In Stock"),
    item("NET-00382", "LM-4000", "KEMP/KEMP", LM4000,
         "KEMP LoadMaster 4000 规格书，整份只有这一型号。L4 最大 6.2 Gbps、L7 最大 6.0 Gbps 留在文本里。端口没有分成下行和上行。高度写明 1U。",
         "1U；L7 最大 6.0 Gbps；8 GB RAM", "完全匹配",
         official(PDFS["lm4000"]["url"], PDFS["lm4000"]["note"], "KEMP", "lm4000"),
         1, "高", "官网", "KEMP"),
    item("NET-00394", "CN1610", "NetApp/NetApp", CN1610,
         "官网概述写明 16 个 10GbE SFP+、独立 1GbE RJ45 管理口、冗余电源和风扇、1U。SFP 速率、LAG、8K MAC 和 9216 字节巨型帧来自同一型号的管理员指南。没有采用经销商的 512 Gbps 和 300W。安装步骤里的 ISL 口没有写成下行和上行。系列字段是 FAS，模板不改。下载到的安装 PDF 不完整，只保留链接。",
         "1U；16x 10GbE SFP+；1GbE 管理口", "完全匹配",
         link_source(CN_URL, "官网概述。安装 PDF 下载不完整，只保留链接。管理员指南：" + CN_GUIDE, "NetApp"),
         1, "高", "官网", "NetApp"),
    item("NET-00398", "PAS3716", "PIOLINK/PIOLINK", PAS3716,
         "只用 PIOLINK 官方新闻稿。吞吐 1.5 Gbps，外部接口 Giga x 16 Port，SSL 3000 TPS。新闻稿里的功耗是 87W 到 102W。没有采用经销商页的 2 Gbps、16 个 SFP 加 16 个铜口、88 Gbps 和 2U。",
         "1.5 Gbps；Giga x 16；SSL 3000 TPS", "完全匹配",
         link_source(PAS_URL, "PIOLINK 官方新闻稿。不用经销商页的 2 Gbps 和 16 SFP 加 16 铜口。", "PIOLINK"),
         None, "高", "官网", "PIOLINK"),
    item("NET-00400", "4016-XL", RADWARE, AD4016XL,
         "只抄 OnDemand Switch 2 XL Series 列里 AppDirector 4016 XL 这一行，以及该列自己的双路处理器、最大 12GB 内存、SSL 和 228W。端口、交换容量和会话数的格子在文本抽取里是空的，不从 2 Series 补，也不抄 3 Series 的 10G 口。重量同时有 1U 和 2U，高度格子不完整，不改 rack_units。",
         "4016 XL；最大 4 Gbps；最大 12GB", "系列级参数",
         link_source(AD_URL, AD_NOTE, "Radware"), None, "高", "官网", "Radware"),
    item("NET-00401", "AD1004", RADWARE, AD1004,
         "只抄 OnDemand Switch 1 Series 列里 AppDirector 1004 这一行：最大 1 Gbps。处理器是单路 2.2 GHz，内存最大 2GB，4 个千兆口。没有抄 1 XL 的 12GB 和双路处理器，也没有抄 1004 XL。高度同时写了 1U 和 2U，不改 rack_units。",
         "1 Series；最大 1 Gbps；最大 2GB", "系列级参数",
         link_source(AD_URL, AD_NOTE, "Radware"), None, "高", "官网", "Radware"),
    item("NET-00402", "AD2016", RADWARE, AD2016,
         "只抄 OnDemand Switch 2 Series 列里 AppDirector 2016 这一行：最大 2 Gbps。内存最大 4GB，12 个铜口加 4 个 SFP，交换容量 48 Gbps。没有抄 2 XL 的 12GB 和双路处理器，也没有抄 3 Series。高度同时写了 1U 和 2U，不改 rack_units。",
         "2 Series；最大 2 Gbps；最大 4GB", "系列级参数",
         link_source(AD_URL, AD_NOTE, "Radware"), None, "高", "官网", "Radware"),
    item("NET-00403", "AD202", RADWARE, AD202,
         "只抄 AppDirector 100/200/202 这一列。吞吐最大 200 Mbps，内存最大 256 MB，8 个 10/100 口，高度 44mm（1U）。没有抄 3020 的 3 Gbps、2 GB 和 2U。",
         "1U；最大 200 Mbps；最大 256 MB", "系列级参数",
         link_source(AD_URL, AD_NOTE, "Radware"), 1, "高", "官网", "Radware"),
    item("NET-00404", "AD504", RADWARE, AD504,
         "只抄 OnDemand Switch 1 Series 列里 AppDirector 504 这一行：最大 500 Mbps。硬件用这一列的单路 2.2 GHz、最大 2GB 和 4 个千兆口。没有抄同一列里 1004 的 1 Gbps，也没有抄 XL。高度同时写了 1U 和 2U，不改 rack_units。",
         "1 Series；最大 500 Mbps；最大 2GB", "系列级参数",
         link_source(AD_URL, AD_NOTE, "Radware"), None, "高", "官网", "Radware"),
    item("NET-00405", "AD8016", RADWARE, AD8016,
         "只抄 OnDemand Switch 3 Series 列里 AppDirector 8016 这一行：最大 8 Gbps。没有写入同一列的 12 Gbps 和 16 Gbps。内存是 8GB，不是 XL 的最大 12GB。尺寸只写了 2U，rack_units 改为 2。模板和原价不改。",
         "2U；最大 8 Gbps；8GB", "系列级参数",
         link_source(AD_URL, AD_NOTE, "Radware"), 2, "高", "官网", "Radware"),
    item("NET-00421", "Alteon5412", RADWARE, ALTEON5412,
         "只抄 Alteon 5412 列。许可证 8/12/16/20 Gbps 留在文本里，不选一个当已配置吞吐。内存 16GB 到 32GB，4 个 10GbE XFP。没有抄 5224 的 510,000 CPS，也没有抄 5280。高度是 88 mm（3.4 in），没有写 U，不改 rack_units。",
         "5412 列；725,000 CPS；高度未标 U", "完全匹配",
         official(ALTEON_URL, PDFS["alteon"]["note"], "Radware", "alteon"),
         None, "高", "官网", "Radware"),
]

PENDING = [
    ("NET-00367", "IP-SG2401", "ipTIME/ipTIME",
     "http://www.myprice.com.cn/manu/front/productdetail_1831_0_253266.html",
     "两个卖场页都写了 IP-SG2401，但 MAC 地址表一个写 8、一个写 8k，包转发率也不一致。不选一页写入。官网 ipTIME 说明书是 SW1601/2401，不是这个千兆型号。"),
    ("NET-00399", "4016-ODS2", RADWARE, AD_URL,
     "手册有 AppDirector 4016 和 4016 XL 两列，没有 ODS2 列。不抄这两列。"),
    ("NET-00409", "5412-12G", RADWARE, ALTEON_URL,
     "5412 列把 12 Gbps 写成可选吞吐许可证，没有 5412-12G 自己的列。不抄基础列。"),
    ("NET-00410", "5412-16G", RADWARE, ALTEON_URL,
     "5412 列把 16 Gbps 写成可选吞吐许可证，没有 5412-16G 自己的列。不抄基础列。"),
    ("NET-00411", "5412-20G", RADWARE, ALTEON_URL,
     "5412 列把 20 Gbps 写成可选吞吐许可证，没有 5412-20G 自己的列。不抄基础列。"),
    ("NET-00412", "5412-8G", RADWARE, ALTEON_URL,
     "5412 列把 8 Gbps 写成可选吞吐许可证，没有 5412-8G 自己的列。不抄基础列。"),
    ("NET-00420", "Alteon4408C", RADWARE, ALTEON_URL,
     "规格书只有 Alteon 4408 列，没有 4408C。C 不是已确认的写法。不抄 4408，也不抄旁边的 4416。"),
    ("NET-00426", "NG 4408-1G", RADWARE, ALTEON_URL,
     "4408 列写的是 5 Gbps 许可证。1 Gbps 在 4416 列。带容量后缀，不抄 4408，也不抄 4416。"),
    ("NET-00427", "NG 4408-2G", RADWARE, ALTEON_URL,
     "4408 列没有 2 Gbps 许可证。2 Gbps 在 4416 列。带容量后缀，不抄。"),
    ("NET-00431", "NG 5224XL-5G", RADWARE, ALTEON_URL,
     "5224 列的许可证是 5、10 和 16 Gbps，没有 5224XL 列。带 XL 和 5G 后缀，不抄 5224。"),
]
MISSING = [
    ("NET-00343", "HAO-1900N", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI HAO-1900N 的规格页。不把 3000、3800、3900 或 6900 的参数抄过来。"),
    ("NET-00344", "HAO-3000N", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI HAO-3000N 的规格页。不抄 1900 或其他 HAO 型号。"),
    ("NET-00345", "HAO-3800N", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI HAO-3800N 的规格页。不抄相邻 HAO 型号。"),
    ("NET-00346", "HAO-3900N", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI HAO-3900N 的规格页。恩智 N3900 不是这个型号。"),
    ("NET-00347", "HAO-6900N", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI HAO-6900N 的规格页。恩智 N6900 不是这个型号。"),
    ("NET-00351", "PW300N", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI PW300N 的规格页。不抄 PW310N。"),
    ("NET-00352", "PW310N", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI PW310N 的规格页。不抄 PW300N。"),
    ("NET-00353", "S1005P-24V", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI S1005P-24V 的规格页。"),
    ("NET-00354", "S1008P-24V", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI S1008P-24V 的规格页。不抄 S1005P-24V。"),
    ("NET-00355", "S1016P", "HAO-WIFI/HAO-WIFI", "没有找到 HAO-WIFI S1016P 的规格页。"),
    ("NET-00368", "ZC-IP0418-A", "ipTIME/ipTIME", "没有找到 ZC-IP0418-A 的规格页。不把它当成 ipTIME 的其他型号。"),
    ("NET-00369", "ZC-SW0801", "ipTIME/ipTIME", "没有找到 ZC-SW0801 的规格页。"),
    ("NET-00370", "ZC-SW1601", "ipTIME/ipTIME", "官网说明书的型号是 ipTIME SW1601，不是 ZC-SW1601。同一格里还写着 16/24 口，不拆开抄。"),
    ("NET-00371", "ZC-SW2401", "ipTIME/ipTIME", "官网说明书的型号是 ipTIME SW2401，不是 ZC-SW2401。不把 16 口和 24 口的数字拆开抄。"),
    ("NET-00372", "ZC-IP0526", "ipTIME/ipTIME", "没有找到 ZC-IP0526 的规格页。"),
    ("NET-00373", "ZC-SW0501", "ipTIME/ipTIME", "没有找到 ZC-SW0501 的规格页。"),
    ("NET-00392", "RT D8", "more-thing/more-thing", "没有找到 more-thing RT D8 的规格页。"),
    ("NET-00395", "5G CPE T1", "OPPO/OPPO", "找到的规格表把 5G CPE T1 和 T1a 放在一起，频段、内存和接口对不上。没有单独的 T1 列，不抄。"),
    ("NET-00396", "335EC", "Ourlink/Ourlink", "没有找到 Ourlink 335EC 的规格页。"),
    ("NET-00407", "5413", RADWARE, "Alteon 技术规格有 5224、5280 和 5412，没有 5413。不抄 5412。"),
    ("NET-00418", "Alteon1004", RADWARE, "手册里的 1004 是 AppDirector 1004，不是 Alteon 1004。不把 AppDirector 列抄过来。"),
    ("NET-00419", "Alteon3020", RADWARE, "手册里的 3020 是 AppDirector 3020，不是 Alteon 3020。不抄。"),
    ("NET-00422", "Alteon5413", RADWARE, "同一份 Alteon 技术规格没有 Alteon 5413 列。不抄 5412。"),
    ("NET-00423", "D-7220", RADWARE, "Alteon D-Line 规格书列出 D-9800、D-8600 和 D-7700，没有 D-7220。"),
    ("NET-00424", "D-7612", RADWARE, "同一份 D-Line 规格书没有 D-7612。不抄 D-7700。"),
    ("NET-00437", "APSolute Vision", RADWARE, "2008 手册写的是 APSolute Insite 和 APSolute API，没有 APSolute Vision 的硬件列。"),
    ("NET-00438", "2000-DOS", RADWARE, "2022 DefensePro 技术规格是 6、20、60、110/220、200/400 和 400/800，没有 2000-DOS。不抄相邻列，不删除。模板仍是负载均衡，没有改。"),
    ("NET-00440", "200-DOS", RADWARE, "同一份 DefensePro 规格没有 200-DOS。DefensePro 200 不是这个型号名，不抄。模板没有改。"),
    ("NET-00441", "DefensePro1000-DOS", RADWARE, "同一份 DefensePro 规格没有 DefensePro1000-DOS。不抄 6、20 或其他列，不删除。模板没有改。"),
]
UNWRITTEN = [
    {"standard_id": sid, "model": model, "brand": brand, "disposition": "待核", "url": url,
     "basis": basis, "why": basis, "confidence": None, "source_kind": None, "source_name": None}
    for sid, model, brand, url, basis in PENDING
] + [
    {"standard_id": sid, "model": model, "brand": brand, "disposition": "仍未找到", "url": None,
     "basis": basis, "why": basis, "confidence": None, "source_kind": None, "source_name": None}
    for sid, model, brand, basis in MISSING
]
def value_of(fields, name: str) -> str:
    return next(value for _, field, value in fields if field == name)


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_columns() -> None:
    if value_of(AD1004, "Memory") != "Up to 2GB" or "Up to 1 Gbps" not in value_of(AD1004, "Nominal Throughput"):
        raise RuntimeError("AD1004 列不对")
    if "12GB" in blob(AD1004) or "Wire-speed" in blob(AD1004):
        raise RuntimeError("AD1004 抄了 XL")
    if value_of(AD504, "Nominal Throughput") != "AppDirector 504: Up to 500 Mbps" or "1 Gbps" in value_of(AD504, "Nominal Throughput"):
        raise RuntimeError("AD504 抄了 1004")
    if value_of(AD2016, "Memory") != "Up to 4GB" or "10 Gigabit" in blob(AD2016) or "12GB" in blob(AD2016):
        raise RuntimeError("AD2016 抄了别的列")
    if "Up to 2 Gbps" not in value_of(AD2016, "Nominal Throughput"):
        raise RuntimeError("AD2016 吞吐不对")
    if value_of(AD4016XL, "Memory") != "Up to 12GB" or "10 Gigabit" in blob(AD4016XL) or "48 Gbps" in blob(AD4016XL):
        raise RuntimeError("4016-XL 补了 2 Series 或 3 Series")
    if value_of(AD8016, "Memory") != "8GB" or "Up to 12 Gbps" in blob(AD8016) or "Up to 16 Gbps" in blob(AD8016):
        raise RuntimeError("AD8016 抄了同列其他吞吐")
    if "2U:" not in value_of(AD8016, "Dimensions") or "1U:" in value_of(AD8016, "Dimensions"):
        raise RuntimeError("AD8016 高度不对")
    if value_of(AD202, "Memory") != "Up to 256 MB" or "3 Gbps" in blob(AD202) or "2U" in blob(AD202):
        raise RuntimeError("AD202 抄了 3020")
    if "1U" not in value_of(AD202, "Dimensions"):
        raise RuntimeError("AD202 没有 1U")
    height = value_of(ALTEON5412, "Dimensions")
    if "U" in height or "725,000" not in blob(ALTEON5412) or "510 W" not in blob(ALTEON5412):
        raise RuntimeError("5412 高度或性能不对")
    if "204,000" in blob(ALTEON5412) or "252,000" in blob(ALTEON5412) or "510,000" in blob(ALTEON5412):
        raise RuntimeError("5412 抄了 4408、4416 或 5224")
    if "6.2" not in blob(LM4000) or "8 GB RAM" not in blob(LM4000) or "1U" not in blob(LM4000):
        raise RuntimeError("LM-4000 不对")
    if "1.7" not in blob(LM3000) or "4 GB RAM" not in blob(LM3000) or "6.2" in blob(LM3000) or "8 GB" in blob(LM3000):
        raise RuntimeError("LM-3000 抄了 LM-4000")
    if "U" in value_of(LM3000, "Dimensions"):
        raise RuntimeError("LM-3000 没有写 U 却被当成 U")
    if "16 10-Gigabit" not in blob(CN1610) or "512" in blob(CN1610) or "300W" in blob(CN1610):
        raise RuntimeError("CN1610 用了经销商数字")
    pas = blob(PAS3716)
    if "1.5Gbps" not in pas or "Giga x 16 Port" not in pas or "3,000TPS" not in pas:
        raise RuntimeError("PAS3716 三个数不对")
    if "2 Gbps" in pas or "SFP" in pas or "88" in pas or "2U" in pas:
        raise RuntimeError("PAS3716 混入了经销商页")
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    if ids != EXPECTED and sorted(ids, key=lambda sid: int(sid.split("-")[1])) != EXPECTED:
        raise RuntimeError(f"50 条名单不对: {sorted(set(EXPECTED) - set(ids))}")
    if len(ids) != 50 or len(set(ids)) != 50:
        raise RuntimeError("不是 50 条")
    if any(row["standard_id"] in FROZEN for row in WRITTEN + UNWRITTEN):
        raise RuntimeError("写到了已完成的型号")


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


def install_pdfs() -> None:
    for spec in PDFS.values():
        blob_bytes = spec["src"].read_bytes()
        if blob_bytes[:5] != b"%PDF-" or len(blob_bytes) != spec["size"]:
            raise SystemExit(f"PDF 不对: {spec['src']} {len(blob_bytes)}")
        for dest in (ROOT / "data" / "device_specs" / "pdfs" / spec["rel"], OTHER_ROOT / spec["rel"]):
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(spec["src"], dest)


def snap(device: NetworkDevice) -> tuple:
    return (device.model, device.template_id, device.original_price, device.spec_product_id,
            device.alias or "", device.is_archived, device.archive_reason or "", device.rack_units)


def write_product(db: Session, device: NetworkDevice, item_row: dict) -> None:
    if device.spec_product_id:
        raise RuntimeError(f"{device.standard_id} 已有规格")
    source = item_row["source"]
    spec = DeviceSpecProduct(
        batch=BATCH, manufacturer=device.manufacturer, series=device.series,
        model=device.model, device_category="网络", collection_result="已提取",
        field_count=len(item_row["fields"]), site=source["site"], page_url=source["url"],
        collect_date="2026-12-15", channel_type=item_row["source_kind"], channel_note=source["note"],
        remark=item_row["basis"], pdf_filename=source.get("rel"),
    )
    db.add(spec)
    db.flush()
    for index, (section, name, value) in enumerate(item_row["fields"]):
        db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
    if item_row["disposition"] == "三方":
        match_method = "三方页面/型号精确匹配"
    elif item_row["standard_id"] == "NET-00398":
        match_method = "官网新闻稿/型号精确匹配"
    elif item_row["standard_id"] == "NET-00394":
        match_method = "官网文档/型号精确匹配"
    elif item_row["disposition"] == "完全匹配":
        match_method = "官网规格书/型号精确匹配"
    else:
        match_method = "官网规格书/系列该列"
    device.spec_product_id = spec.id
    device.spec_match_method = match_method
    if len(device.spec_match_method) > 32:
        raise RuntimeError(device.spec_match_method)
    device.source_level = "A" if item_row["source_kind"] == "官网" else "C"
    device.source_url = source["url"]
    device.evidence_file = source.get("rel")
    device.spec_summary = item_row["summary"]
    if item_row["rack"] is not None:
        device.rack_units = item_row["rack"]
    device.switching_cap_gbps = None
    device.downlink_ports = None
    device.uplink_ports = None


def apply(db: Session) -> None:
    check_columns()
    prices = {}
    for item_row in WRITTEN:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item_row["standard_id"]).one()
        if device.model != item_row["model"] or device.manufacturer != item_row["brand"] or device.is_archived or device.spec_product_id:
            raise RuntimeError(f"{item_row['standard_id']} 不能写")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{item_row['standard_id']} 已有端口或交换容量")
        prices[item_row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    frozen = {}
    for sid in FROZEN + [row["standard_id"] for row in UNWRITTEN]:
        frozen[sid] = snap(db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one())
    if frozen["NET-00319"][4] != "BIG-LTM-8900-R" or frozen["NET-00320"][6] != "并入 BIG-LTM-8900（NET-00319）":
        raise RuntimeError("8900 并入结果被改过")
    dump_database()
    install_pdfs()
    for item_row in WRITTEN:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item_row["standard_id"]).one()
        write_product(db, device, item_row)
    db.flush()
    for item_row in WRITTEN:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item_row["standard_id"]).one()
        template_id, original_price, old_rack = prices[item_row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.model != item_row["model"]:
            raise RuntimeError(f"{item_row['standard_id']} 价格、模板或型号被改")
        expect_rack = item_row["rack"] if item_row["rack"] is not None else old_rack
        if device.rack_units != expect_rack or device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{item_row['standard_id']} 结构化列不对")
        if not device.spec_product_id or (item_row["source"].get("rel") and device.evidence_file != item_row["source"]["rel"]):
            raise RuntimeError(item_row["standard_id"])
        if item_row["source"].get("rel") is None and device.evidence_file:
            raise RuntimeError(f"{item_row['standard_id']} 不该有 PDF")
    for sid, before in frozen.items():
        if snap(db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()) != before:
            raise RuntimeError(f"{sid} 不应改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 245 or detail.cell(2, 2).value != "NET-00001" or detail.cell(171, 2).value != "NET-00189" or detail.cell(181, 2).value != "NET-14208" or detail.cell(231, 2).value != "NET-00342" or detail.cell(245, 2).value != "NET-00320":
        raise SystemExit(f"明细边界不对: {detail.max_row} {detail.cell(245, 2).value}")
    kept = [detail.cell(row, col).value for row in (2, 171, 181, 231, 245) for col in range(1, 17)]
    pending = wb["待核"]
    if pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核首行不是 NET-00122")
    pending_kept = [pending.cell(row, 2).value for row in range(2, pending.max_row + 1)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    params = wb["参数明细"]
    third = wb["三方来源"]
    rows = sorted(WRITTEN + UNWRITTEN, key=lambda item_row: int(item_row["standard_id"].split("-")[1]))
    for item_row in rows:
        if item_row["standard_id"] in existing:
            raise SystemExit(f"明细里已经有 {item_row['standard_id']}")
        written = "fields" in item_row
        source = item_row.get("source") or {}
        excel_row = detail.max_row + 1
        values = [
            "网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["disposition"],
            item_row["model"], "",
            source.get("url") if written else item_row.get("url"),
            source.get("rel") if written else None,
            len(item_row["fields"]) if written else 0,
            item_row.get("summary"), item_row["basis"],
            item_row.get("confidence"), item_row.get("source_kind"), item_row.get("source_name"),
            None if written else item_row["why"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in item_row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
            if item_row["disposition"] == "三方":
                excel_row = third.max_row + 1
                for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["source_name"], source.get("url"), item_row["confidence"], item_row["basis"]], 1):
                    _put(third, excel_row, col, cell)
        if item_row["disposition"] == "待核":
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["url"], item_row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 171, 181, 231, 245) for col in range(1, 17)]
    if now != kept or detail.max_row != 295 or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit(f"前面的映射行被改动，或追加行数不对: {detail.max_row}")
    if [pending.cell(row, 2).value for row in range(2, len(pending_kept) + 2)] != pending_kept:
        raise SystemExit("待核旧行被改")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    note = summary.cell(summary.max_row + 2, 1, "NET-00343 至 NET-00441 这 50 条：完全匹配 4，系列级参数 6，三方 1，仍未找到 29，待核 10。HAO 各型号没有互相抄。4408 不抄 4416。5412 容量后缀、4408C、4408-1G/2G 和 5224XL 未抄基础列。PAS3716 只用新闻稿的 1.5 Gbps、Giga x 16 和 SSL 3000 TPS。模板和原价未改。DefensePro 三行仍用原来的负载均衡模板。")
    note.font = FONT
    note.alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    counts = {}
    for item_row in WRITTEN + UNWRITTEN:
        counts[item_row["disposition"]] = counts.get(item_row["disposition"], 0) + 1
    print(counts)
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

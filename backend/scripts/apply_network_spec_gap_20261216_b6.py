"""把 NET-00431 的映射改成仍未找到，并登记 NET-00442 到 NET-00517 的 50 条。

LinkProof 按经销商页的 VL、ODS2、ODS3 分列抄录。DefensePro 旧型号不抄 2022 规格列。
不改 NET-00431 的库记录，也不改 original_price 和 template_id。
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b6"
LP_VL = "https://www.radappliances.com/linkproof-ods-vl.asp"
LP_ODS2 = "https://radappliances.com/linkproof-ods-2.asp"
LP_ODS3 = "https://radappliances.com/linkproof-ods-3.asp"
DP_URL = "https://www.cisco.com/c/en/us/products/collateral/security/defensepro-virtual-appliance-data-sheet.pdf"
CONFIRM = "负责人确认保持仍未找到，不改库。"
ENV = "Operating temperature: 0°C to 40°C (32°F to 104°F) Humidity: 5% to 95% non-condensing"
CERT = "Safety: EN, CSA, CB, cTUVus, cULus, IEC #60950-1 EMC: CE, FCC, ICES-003, VCCI, CCC, C-Tick, EN 55022, EN 55024, FCC Part 15B Class A RoHS 6"
FIBER = "62.5 micron MM fiber .2 m to 275 m 50 micron MM fiber .2 m to 550 m"
LX = "LX: Up to 10 km (6.2 mi) ZX: Up to 80 km (49.7 mi)"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def vl(throughput: str) -> list[tuple[str, str, str]]:
    return rows(
        ("性能", "Nominal Throughput", throughput),
        ("硬件", "Routing Protocols", "OSPF, RIP, RIP II"),
        ("硬件", "Processor", "Intel Core 2 Duo E7400"),
        ("硬件", "Memory", "Up to 4 GB"),
        ("接口", "10/100 Ethernet Ports", "N/A"),
        ("接口", "10/100/1000BaseT Ports", "6"),
        ("接口", "Gigabit/GBIC Ports", "2xGigabit Fiber Ports (SFP-GBIC Mini) - Optional"),
        ("接口", "1000Base-SX/LX/ZX Ports", "Full-duplex Gigabit Ethernet fiber"),
        ("接口", "1000Base-SX (850 nm) Operating Distance Operating Distance", FIBER),
        ("接口", "1000Base-LX/ZX Operating Distance", LX),
        ("接口", "USB Port", "On front panel"),
        ("接口", "LCD Screen", "N/A"),
        ("接口", "RS-232C Console", "RJ45 serial connection"),
        ("硬件", "Dimensions", "Width: 424 mm (17 in.) Depth: 457 mm (24 in.) Height: 44 mm (1.7 in.)"),
        ("硬件", "Weight", "7.2 kg (15.8 lbs)"),
        ("环境", "Environmental", ENV),
        ("电源", "Power", "Auto-range supply: AC: 100 V to 240 V Frequency: 47 Hz-63 Hz DC: 36 V to 72 V Power consumption: 128 W Heat dissipation: 436.5 BTU/h"),
        ("合规", "Certifications", CERT),
    )


def ods2(throughput: str) -> list[tuple[str, str, str]]:
    return rows(
        ("性能", "Nominal Throughput", throughput),
        ("硬件", "Routing Protocols", "OSPF, RIP, RIP II"),
        ("硬件", "Processor", "AMD Opteron dual-core 2.6GHz"),
        ("硬件", "Memory", "Up to 4 GB"),
        ("接口", "10/100/1000BaseT Ports", "12"),
        ("接口", "10/100 Ethernet Ports", "N/A"),
        ("接口", "10 Gigabit Ethernet Ports", "N/A"),
        ("接口", "Gigabit/GBIC Ports", "4xGigabit Fiber Ports (SFP-GBIC Mini)"),
        ("接口", "1000Base-SX/LX/ZX Ports", "Full-duplex Gigabit Ethernet fiber"),
        ("接口", "1000Base-SX (850 nm) Operating Distance Operating Distance", FIBER),
        ("接口", "1000Base-LX/ZX Operating Distance", LX),
        ("接口", "USB Port", "On front panel"),
        ("接口", "LCD Screen", "On front panel"),
        ("接口", "RS-232C Console", "DB-9 serial connection Female DCE interface for out-of-band management"),
        ("硬件", "Dimensions", "1U: Width: 424 mm (17 in.) Depth: 600 mm (24 in.) Height: 44 mm (1.7 in.) 2U: Width: 424 mm (17 in.) Depth: 600 mm (24 in.) Height: 88 mm (3.4 in.) EIA rack or standalone: 484 mm (19 in.)"),
        ("硬件", "Weight", "1U: 9.7 kg (21.3 lbs) 2U: 13.2 kg (29.1 lbs)"),
        ("环境", "Environmental", ENV),
        ("电源", "Power", "Auto-range supply: AC: 100 V to 240 V Frequency: 47 Hz-63 Hz DC: 36 V to 72 V Power consumption: 192 W Heat dissipation: 655 BTU/h Dual power supply (AC/DC) in 2U form"),
        ("合规", "Certifications", CERT),
    )


def ods3(throughput: str) -> list[tuple[str, str, str]]:
    return rows(
        ("性能", "Nominal Throughput", throughput),
        ("硬件", "Routing Protocols", "OSPF, RIP, RIP II"),
        ("硬件", "Processor", "2 AMD Opteron dual-core 2.6GHz (embedded)"),
        ("硬件", "Memory", "Up to 8 GB"),
        ("接口", "10/100/1000BaseT Ports", "8"),
        ("接口", "10/100 Ethernet Ports", "N/A"),
        ("接口", "10 Gigabit Ethernet Ports", "4 (XFP pluggable optics)"),
        ("接口", "Gigabit/GBIC Ports", "4xGigabit Fiber Ports (SFP-GBIC Mini)"),
        ("接口", "1000Base-SX/LX/ZX Ports", "Full-duplex Gigabit Ethernet fiber"),
        ("接口", "1000Base-SX (850 nm) Operating Distance Operating Distance", FIBER),
        ("接口", "1000Base-LX/ZX Operating Distance", LX),
        ("接口", "USB Port", "On front panel"),
        ("接口", "LCD Screen", "On front panel"),
        ("接口", "RS-232C Console", "DB-9 serial connection Female DCE interface for out-of-band management"),
        ("硬件", "Dimensions", "2U: Width: 424 mm (17 in.) Depth: 600 mm (24 in.) Height: 88 mm (3.4 in.) EIA rack or standalone: 482.6 mm (19 in.)"),
        ("硬件", "Weight", "2U: 15 kg (33.1 lbs)"),
        ("环境", "Environmental", ENV),
        ("电源", "Power", "Auto-range supply: AC: 100 V to 240 V Frequency: 47 Hz-63 Hz DC: 36 V to 72 V Power consumption: 356 W Heat dissipation: 1214 BTU/h Dual power supply (AC/DC)"),
        ("合规", "Certifications", CERT),
    )


VL_NOTE = "经销商页 OnDemand Switch VL 列。每个型号只用自己的吞吐格子。路由协议和环境是盖住全部列的通栏。没有抄 Compact 的 64 MB、8 个百兆口和 12 W。高度没有写 U，不改 rack_units。模板仍是负载均衡。"
ODS2_NOTE = "经销商页 OnDemand Switch 2 列。没有抄 ODS3 的 8 GB、4 个 XFP 和 356 W。高度同时有 1U 和 2U，不改 rack_units。模板仍是负载均衡。"
ODS3_NOTE = "经销商页 OnDemand Switch 3 列只写了 2U。没有把 12 Gbps 或 16 Gbps 写进别的型号。模板仍是负载均衡。"
THIRD = "经销商页，低置信。厂商规格书没有下载成功。"
SMC_NOTE = "ManualsLib 转载的 SMC 规格书。本次直接打开返回 403，正文来自该页已抓到的规格书文字。低置信。"


def item(sid, model, brand, fields, basis, summary, url, rack, source_name):
    return {
        "standard_id": sid, "model": model, "brand": brand, "fields": fields, "basis": basis,
        "summary": summary, "disposition": "三方", "url": url, "rack": rack,
        "confidence": "低", "source_kind": "三方", "source_name": source_name,
        "note": THIRD if brand.startswith("Radware") else "说明书转载，低置信。",
    }


WRITTEN = [
    item("NET-00479", "LP-1008 ODS-VL", "Radware/Radware", vl("Up to 1 Gbps"), VL_NOTE, "三方；VL；最大 1 Gbps；6 口", LP_VL, None, "RadAppliances"),
    item("NET-00481", "LP-108 ODS-VL", "Radware/Radware", vl("Up to 100Mbps"), VL_NOTE, "三方；VL；最大 100 Mbps；6 口", LP_VL, None, "RadAppliances"),
    item("NET-00485", "LP-2008 ODS-VL", "Radware/Radware", vl("Up to 2 Gbps"), VL_NOTE, "三方；VL；最大 2 Gbps；6 口", LP_VL, None, "RadAppliances"),
    item("NET-00487", "LP-208 ODS-VL", "Radware/Radware", vl("Up to 200Mbps"), VL_NOTE, "三方；VL；最大 200 Mbps；6 口", LP_VL, None, "RadAppliances"),
    item("NET-00488", "LP-4008 ODS-VL", "Radware/Radware", vl("Up to 4 Gbps"), VL_NOTE, "三方；VL；最大 4 Gbps；6 口", LP_VL, None, "RadAppliances"),
    item("NET-00480", "LP-1016 ODS2", "Radware/Radware", ods2("Up to 1Gbps"), ODS2_NOTE, "三方；ODS2；最大 1 Gbps；12 口；最大 4 GB", LP_ODS2, None, "RadAppliances"),
    item("NET-00486", "LP-2016 ODS2", "Radware/Radware", ods2("Up to 2Gbps"), ODS2_NOTE, "三方；ODS2；最大 2 Gbps；12 口；最大 4 GB", LP_ODS2, None, "RadAppliances"),
    item("NET-00489", "LP-4016 ODS2", "Radware/Radware", ods2("Up to 4Gbps"), ODS2_NOTE + " 这是 LinkProof 4016 列，没有抄 AppDirector。", "三方；ODS2；最大 4 Gbps；12 口；最大 4 GB", LP_ODS2, None, "RadAppliances"),
    item("NET-00482", "LP-12016 ODS3", "Radware/Radware", ods3("Up to 12Gbps"), ODS3_NOTE, "三方；2U；ODS3；最大 12 Gbps；最大 8 GB", LP_ODS3, 2, "RadAppliances"),
    item("NET-00483", "LP-16016 ODS3", "Radware/Radware", ods3("Up to 16Gbps"), ODS3_NOTE, "三方；2U；ODS3；最大 16 Gbps；最大 8 GB", LP_ODS3, 2, "RadAppliances"),
    item("NET-00490", "LP-8016 ODS3", "Radware/Radware", ods3("Up to 8Gbps"), ODS3_NOTE, "三方；2U；ODS3；最大 8 Gbps；最大 8 GB", LP_ODS3, 2, "RadAppliances"),
    item("NET-00505", "2555W-AG2", "SMC/SMC", rows(
        ("硬件", "Product", "EliteConnect Universal 2.4GHz/5GHz Wireless Access Point (SMC2555W-AG2)"),
        ("无线", "Users", "supporting up to 64 users"),
        ("无线", "Standards", "IEEE802.11a, 802.11b, and 802.11g compliant"),
        ("无线", "Features", "Multiple SSID support, Wireless Distribution System (WDS), VLAN tagging, and Wireless Multimedia (WMM) support"),
        ("无线", "Security", "WPA and WPA2, up to 152-bit WEP encryption, 802.1x authentication, up to 1024 MAC address authentication, up to 64 virtual LANs (VLANs)"),
        ("接口", "Antennas", "detachable antennas with R-SMA connectors"),
        ("电源", "Power", "DC Input: 5 VDC, 2 A maximum; PoE input: -48 VDC, 0.2 A maximum; 802.3af"),
        ("硬件", "Security slot", "Kensington security slot"),
    ), SMC_NOTE + " 没有写网口数量，页面没有给出。没有写 U，不改 rack_units。", "三方；802.11a/b/g；最多 64 用户", "https://www.manualslib.com/manual/366278/Smc-Networks-Eliteconnect-Smc2555w-Ag2.html", None, "ManualsLib"),
    item("NET-00510", "6128L2", "SMC/SMC", rows(
        ("硬件", "Product", "TigerSwitch 10/100 Standalone 24-port 10/100 Managed Layer 2 Switch with 4 x Gigabit Combo ports"),
        ("接口", "Ports", "Supports 24*10/100Mbps with 4*Gigabit ports in an 1RU chassis"),
        ("接口", "Combo", "4 Gigabit combo ports (RJ-45/SFP)"),
        ("硬件", "IP Clustering", "group together up to 32 switches into a single logical group"),
        ("硬件", "Features", "VLAN with GVRP; IGMP Snooping; MultiLink Trunking with LACP; RADIUS, IEEE802.1x, SSH, SSL, TACACS+, ACL"),
    ), SMC_NOTE + " 24 个 10/100 加 4 个千兆 combo，1RU。没有抄 8024 的 48 Gbps，也没有拆成下行和上行。", "三方；24x10/100；4 combo；1RU", "https://www.manualslib.com/manual/315658/Smc-Networks-Tigerswitch-Smc6128l2.html", 1, "ManualsLib"),
    item("NET-00515", "8024L2", "SMC/SMC", rows(
        ("硬件", "Product", "TigerSwitch 10/100/1000 SMC8024L2"),
        ("接口", "Ports", "24 auto-MDIX 10/100/1000 ports; 4 Combo ports (RJ-45/SFP)"),
        ("性能", "Switch fabric", "48Gbps switch fabric"),
        ("硬件", "Form factor", "Supports 24 10/100/1000Mbps ports including 4 Combo (SFP/RJ-45) in a 1 U chassis"),
        ("硬件", "Features", "QoS priority queuing; VLANs with 802.1Q; Spanning Tree; LACP; IGMP; 802.1x; RADIUS; ACL; MAC based port security"),
    ), SMC_NOTE + " 交换容量 48 Gbps 留在文本里。1 U。", "三方；24x1000；48 Gbps；1U", "https://www.manualslib.com/manual/366442/Smc-Networks-8024l2-Fiche-Technique.html", 1, "ManualsLib"),
    item("NET-00517", "8126L2", "SMC/SMC", rows(
        ("电源", "Power", "38W for the SMC8126L2"),
        ("电源", "Power per port", "approximately 1.4W per port for the 26 port"),
    ), SMC_NOTE + " 同一页的 50 口和 1.3W 属于 SMC8150L2，没有写入。没有写 U，不改 rack_units。", "三方；26 口；38W", "https://www.manualslib.com/manual/366449/Smc-Networks-Smc8126l2.html", None, "ManualsLib"),
]
DP_WHY = "2022 DefensePro 规格是 6、20、60、110/220、200/400。没有这个旧型号名，不抄相邻列，不删除。模板仍是负载均衡。"
MISSING = [
    ("NET-00442", "DP-100", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00443", "DP-1000-DOS", "Radware/Radware", DP_URL, DP_WHY + " DOS 后缀没有自己的列。"),
    ("NET-00444", "DP-102", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00445", "DP-1020", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00446", "DP-12412", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00447", "DP-200", "Radware/Radware", DP_URL, "DefensePro 200/400 和 DP model 200-80 不是 DP-200。不抄。模板仍是负载均衡。"),
    ("NET-00448", "DP-2000-DOS", "Radware/Radware", DP_URL, DP_WHY + " DOS 后缀没有自己的列。"),
    ("NET-00449", "DP-2006", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00451", "DP-200-DOS", "Radware/Radware", DP_URL, DP_WHY + " 不抄 DP-200。"),
    ("NET-00453", "DP-2016", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00456", "DP-20420", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00459", "DP-3000", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00460", "DP-3016", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00461", "DP-3020", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00462", "DP-30420", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00464", "DP-40420", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00465", "DP-4412", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00466", "DP-506", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00475", "DP-8412", "Radware/Radware", DP_URL, DP_WHY),
    ("NET-00476", "FV-1800", "Radware/Radware", "https://www.radware.com/newsroom/media-kit-products/", "产品图把 FastView 600/1800/3600 放在一起，没有 1800 自己的规格列。不抄另外两个。"),
    ("NET-00477", "FV-3600", "Radware/Radware", "https://www.radware.com/newsroom/media-kit-products/", "没有 FastView 3600 自己的规格列。不抄 1800 或 600。"),
    ("NET-00478", "FV-600", "Radware/Radware", "https://www.radware.com/newsroom/media-kit-products/", "没有 FastView 600 自己的规格列。不抄 1800 或 3600。"),
    ("NET-00484", "LP-200", "Radware/Radware", LP_VL, "VL、ODS2、ODS3 表里没有 LinkProof 200。不抄 ODS-VL。"),
    ("NET-00491", "ODS-LS2", "Radware/Radware", LP_ODS2, "LinkProof 规格表没有 ODS-LS2 列。不抄 ODS2 或 ODS3。"),
    ("NET-00495", "S01(冰蓝)", "RND/RND", None, "没有找到 RND S01(冰蓝) 的规格页。"),
    ("NET-00502", "RB-1232", "SAPIDO/SAPIDO", None, "没有找到 SAPIDO RB-1232 的规格页。"),
    ("NET-00503", "9704", "SMC/SMC", None, "没有找到 SMC 9704 的规格页。不抄 6128 或 8024。"),
    ("NET-00506", "2586W-G", "SMC/SMC", None, "没有找到 SMC2586W-G 自己的规格页。不抄 2555W-AG2。"),
    ("NET-00507", "2890W-AG", "SMC/SMC", None, "没有找到 SMC2890W-AG 自己的规格页。不抄 2555W-AG2 或 2891W-AG。"),
    ("NET-00508", "2891W-AG", "SMC/SMC", None, "没有找到 SMC2891W-AG 自己的规格页。不抄 2890W-AG。"),
    ("NET-00509", "6124PL2", "SMC/SMC", None, "没有找到 SMC6124PL2 的规格页。不抄 6128L2。"),
    ("NET-00511", "6128PL2", "SMC/SMC", None, "没有找到 SMC6128PL2 的规格页。PL2 不是 6128L2 的已确认写法，不抄。"),
    ("NET-00512", "6152L2", "SMC/SMC", None, "没有找到 SMC6152L2 的规格页。"),
    ("NET-00514", "6726L3", "SMC/SMC", None, "没有找到 SMC6726L3 的规格页。"),
    ("NET-00516", "8124PL2", "SMC/SMC", None, "没有找到 SMC8124PL2 的规格页。不抄 8126L2。"),
]
UNWRITTEN = [
    {"standard_id": sid, "model": model, "brand": brand, "disposition": "仍未找到", "url": url,
     "basis": why, "why": why, "confidence": None, "source_kind": None, "source_name": None, "summary": None}
    for sid, model, brand, url, why in MISSING
]
EXPECTED = [
    442, 443, 444, 445, 446, 447, 448, 449, 451, 453, 456, 459, 460, 461, 462, 464, 465, 466, 475,
    476, 477, 478, 479, 480, 481, 482, 483, 484, 485, 486, 487, 488, 489, 490, 491, 495, 502, 503,
    505, 506, 507, 508, 509, 510, 511, 512, 514, 515, 516, 517,
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def value_of(fields, name: str) -> str:
    return next(value for _, field, value in fields if field == name)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    if [int(sid.split("-")[1]) for sid in sorted(ids, key=lambda sid: int(sid.split("-")[1]))] != EXPECTED or len(set(ids)) != 50:
        raise RuntimeError("不是这 50 条")
    if "NET-00431" in ids or any(row["disposition"] != "三方" for row in WRITTEN):
        raise RuntimeError("处理方式不对")
    sample = {row["standard_id"]: row for row in WRITTEN}
    vl108 = blob(sample["NET-00481"]["fields"])
    if value_of(sample["NET-00481"]["fields"], "Nominal Throughput") != "Up to 100Mbps" or "192 W" in vl108 or "12 W" in vl108 or "64 MB" in vl108 or "1U" in vl108:
        raise RuntimeError("VL 108 列不对")
    ods1016 = blob(sample["NET-00480"]["fields"])
    if value_of(sample["NET-00480"]["fields"], "Nominal Throughput") != "Up to 1Gbps" or "XFP" in ods1016 or "Up to 8 GB" in ods1016 or "356 W" in ods1016:
        raise RuntimeError("ODS2 1016 抄了别的列")
    ods8016 = blob(sample["NET-00490"]["fields"])
    if value_of(sample["NET-00490"]["fields"], "Nominal Throughput") != "Up to 8Gbps" or "12Gbps" in ods8016 or "16Gbps" in ods8016 or "Up to 4 GB" in ods8016 or "192 W" in ods8016 or "1U:" in ods8016:
        raise RuntimeError("ODS3 8016 列不对")
    if "50" in blob(sample["NET-00517"]["fields"]) or "1.3" in blob(sample["NET-00517"]["fields"]):
        raise RuntimeError("8126 抄了 8150")
    if "48Gbps" not in blob(sample["NET-00515"]["fields"]) or "48" in blob(sample["NET-00510"]["fields"]):
        raise RuntimeError("SMC 交换容量抄串了")
    for row in WRITTEN:
        if len(row["note"]) > 255:
            raise RuntimeError(row["standard_id"])


def peek_excel() -> None:
    wb = load_workbook(EXCEL, read_only=True)
    detail = wb["明细"]
    if detail.max_row != 304 or detail.cell(2, 2).value != "NET-00001" or detail.cell(295, 2).value != "NET-00441" or detail.cell(304, 2).value != "NET-00427":
        raise RuntimeError(f"明细边界不对: {detail.max_row}")
    hits = [row[4] for row in detail.iter_rows(min_row=2, max_col=5, values_only=True) if row[1] == "NET-00431"]
    if hits != ["待核"]:
        raise RuntimeError(f"NET-00431 不是待核: {hits}")
    wb.close()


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


def snap(device: NetworkDevice) -> tuple:
    return (device.model, device.template_id, device.original_price, device.spec_product_id,
            device.alias or "", device.is_archived, device.rack_units)


def apply(db: Session) -> None:
    check_lists()
    peek_excel()
    kept = one(db, "NET-00431")
    if kept.model != "NG 5224XL-5G" or kept.spec_product_id or kept.template_id != "T-LB-MID" or kept.original_price != 210000:
        raise RuntimeError("NET-00431 状态不对")
    frozen = snap(kept)
    prices = {}
    for item_row in WRITTEN:
        device = one(db, item_row["standard_id"])
        if device.model != item_row["model"] or device.manufacturer != item_row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{item_row['standard_id']} 不能写")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{item_row['standard_id']} 已有端口或交换容量")
        prices[item_row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for item_row in UNWRITTEN:
        device = one(db, item_row["standard_id"])
        if device.model != item_row["model"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{item_row['standard_id']} 不应写入")
    unwritten_snap = {item_row["standard_id"]: snap(one(db, item_row["standard_id"])) for item_row in UNWRITTEN}
    dump_database()
    for item_row in WRITTEN:
        device = one(db, item_row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(item_row["fields"]),
            site=item_row["source_name"], page_url=item_row["url"], collect_date="2026-12-16",
            channel_type=item_row["source_kind"], channel_note=item_row["note"], remark=item_row["basis"],
            pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(item_row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = "三方页面/型号精确匹配"
        device.source_level = "C"
        device.source_url = item_row["url"]
        device.evidence_file = None
        device.spec_summary = item_row["summary"]
        if item_row["rack"] is not None:
            device.rack_units = item_row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for item_row in WRITTEN:
        device = one(db, item_row["standard_id"])
        template_id, original_price, old_rack = prices[item_row["standard_id"]]
        expect_rack = item_row["rack"] if item_row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or device.model != item_row["model"] or device.rack_units != expect_rack:
            raise RuntimeError(f"{item_row['standard_id']} 价格、模板、型号或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports or device.evidence_file:
            raise RuntimeError(f"{item_row['standard_id']} 结构化列或 PDF 不对")
    if snap(one(db, "NET-00431")) != frozen:
        raise RuntimeError("NET-00431 被改了")
    for sid, before in unwritten_snap.items():
        if snap(one(db, sid)) != before:
            raise RuntimeError(f"{sid} 不应改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 304 or detail.cell(2, 2).value != "NET-00001" or detail.cell(295, 2).value != "NET-00441" or detail.cell(304, 2).value != "NET-00427":
        raise SystemExit(f"明细边界不对: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 295, 304) for col in range(1, 17)]
    target = None
    for excel_row in range(2, detail.max_row + 1):
        if detail.cell(excel_row, 2).value == "NET-00431":
            if target:
                raise SystemExit("NET-00431 出现了两次")
            target = excel_row
    if target is None or detail.cell(target, 5).value != "待核":
        raise SystemExit("没有找到待核的 NET-00431")
    before = [detail.cell(target, col).value for col in range(1, 17)]
    detail.cell(target, 5).value = "仍未找到"
    detail.cell(target, 12).value = f"{before[11]}{CONFIRM}"
    detail.cell(target, 16).value = f"{before[15]}{CONFIRM}"
    for col in (5, 12, 16):
        detail.cell(target, col).font = FONT
        detail.cell(target, col).alignment = WRAP
    after = [detail.cell(target, col).value for col in range(1, 17)]
    if [after[i] for i in range(16) if i not in (4, 11, 15)] != [before[i] for i in range(16) if i not in (4, 11, 15)]:
        raise SystemExit("NET-00431 改到了不该改的列")
    pending = wb["待核"]
    if pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核首行被改")
    pending_ids = [pending.cell(row, 2).value for row in range(2, pending.max_row + 1)]
    params = wb["参数明细"]
    third = wb["三方来源"]
    third_before = third.max_row
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    rows_out = sorted(WRITTEN + UNWRITTEN, key=lambda item_row: int(item_row["standard_id"].split("-")[1]))
    for item_row in rows_out:
        if item_row["standard_id"] in existing:
            raise SystemExit(f"明细里已经有 {item_row['standard_id']}")
        written = "fields" in item_row
        excel_row = detail.max_row + 1
        values = [
            "网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["disposition"],
            item_row["model"], "", item_row.get("url"), None, len(item_row["fields"]) if written else 0,
            item_row.get("summary"), item_row["basis"], item_row.get("confidence"), item_row.get("source_kind"),
            item_row.get("source_name"), None if written else item_row["why"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in item_row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
            excel_row = third.max_row + 1
            for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["source_name"], item_row["url"], item_row["confidence"], item_row["basis"]], 1):
                _put(third, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 295, 304) for col in range(1, 17)]
    if now != kept or detail.max_row != 354 or detail.cell(target, 5).value != "仍未找到" or CONFIRM not in detail.cell(target, 12).value:
        raise SystemExit(f"映射追加不对: {detail.max_row}")
    if detail.cell(target, 2).value != "NET-00431" or detail.cell(354, 2).value != "NET-00517":
        raise SystemExit("首尾型号不对")
    if [pending.cell(row, 2).value for row in range(2, pending.max_row + 1)] != pending_ids:
        raise SystemExit("待核表被改")
    if third.max_row != third_before + 15:
        raise SystemExit("三方行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00431 明细由待核改为仍未找到，库记录未改，待核表旧行保留。NET-00442 至 NET-00517 这 50 条：完全匹配 0，系列级参数 0，三方 15，仍未找到 35，待核 0。LinkProof 按经销商页的 VL、ODS2、ODS3 分列抄录，厂商 PDF 没有下载。DefensePro 旧型号不抄 2022 列。模板和原价未改。")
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

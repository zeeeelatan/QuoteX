"""按负责人确认改 9 条网络规格。

IP-SG2401 的 MAC 写 8K。4016-ODS2 只抄 4016 列。
四个 5412 后缀整列复制 Alteon5412。4408C 只抄 4408，1G/2G 只抄 4416。
NG 5224XL-5G 不改。不改 original_price、template_id，也不改 NET-00421。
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
BATCH = "网络规格补采20261215-负责人确认2"
ALTEON_URL = "https://cdn.blueally.com/radappliances/datasheets/tech-specs/alteon-tech-spec.pdf"
ALTEON_PDF = "网络-Radware/radware-alteon-tech-spec.pdf"
AD_URL = "https://ezylan.com/wp-content/uploads/2021/06/AppDirector_Brochures_Spec.pdf"
URL_MAC8 = "http://www.myprice.com.cn/manu/front/productdetail_1831_0_253266.html"
URL_MAC8K = "http://techxinwen.myprice.com.cn/products/params_222874.html"
COPIES = ["NET-00412", "NET-00409", "NET-00410", "NET-00411"]
COPY_MODELS = {
    "NET-00412": "5412-8G",
    "NET-00409": "5412-12G",
    "NET-00410": "5412-16G",
    "NET-00411": "5412-20G",
}
FROZEN = ["NET-00421", "NET-00400", "NET-00402", "NET-00405", "NET-00431"]
ENV = "Operating temperature: 0-40 C (32-104 F); Humidity: 5% to 95% non-condensing"
CERT = "Safety: CE LVD (EN 60950-1), CB IEC 60950-1, CCC, cTUVus. EMC: CE EMC (EU directive 2004/108/EC), FCC Part 15B Class A, ICES-003, VCCI, C-Tick. RoHS Compliant (EU directive 2011/65/EC)"
OPTICS = "Short reach SFP, 1000BASE-SX; Short reach SFP, 1000BASE-LX; Long reach SFP, 1000BASE-ZX; Pluggable Copper, 1000BASE-T"
HEIGHT = "Single PS: 44 mm (1.7 in / 1U); Dual PS: 88 mm (3.4 in / 2U); EIA Rack or Standalone: 482 mm (19 in)"

SG2401 = [
    ("硬件", "交换方式", "存储-转发"),
    ("性能", "背板带宽(Gbps)", "48"),
    ("硬件", "是否支持VLAN", "不支持"),
    ("硬件", "MAC地址表", "8K"),
    ("硬件", "支持网络标准", "IEEE 802.3、IEEE 802.3u、IEEE 802.3ab、IEEE 802.3x"),
    ("接口", "传输速率(Mbps)", "10/100/1000"),
    ("接口", "模块化插槽数", "0"),
    ("硬件", "网管功能", "无"),
    ("接口", "是否支持全双工", "全、半双工"),
    ("硬件", "堆叠", "不支持"),
    ("硬件", "长度(mm)", "440"),
    ("硬件", "宽度(mm)", "180"),
    ("硬件", "高度(mm)", "44"),
    ("环境", "工作温度(℃)", "0 - 40"),
    ("环境", "工作湿度", "10% 到 90% RH不凝结"),
    ("环境", "工作高度(米)", "3000"),
    ("环境", "存储温度(℃)", "-40至70"),
    ("环境", "存储湿度", "5% 到 90% RH不凝结"),
    ("环境", "存储高度(米)", "6000"),
]
AD4016 = [
    ("性能", "Nominal Throughput", "AppDirector 4016: Up to 4 Gbps"),
    ("性能", "SSL TPS", "500 TPS scalable to 10,000 TPS"),
    ("性能", "Compression", "100 Mbps scalable to 250 Mbps"),
    ("性能", "Non-blocking Switch Fabric", "48 Gbps"),
    ("性能", "Layer 2 Switching", "Wire-speed"),
    ("性能", "Simultaneous Sessions", "Up to 8M"),
    ("硬件", "Routing Protocols", "OSPF, RIP, RIP II"),
    ("硬件", "Processor", "AMD Opteron dual-core 2.6 GHz"),
    ("硬件", "Memory", "Up to 4GB"),
    ("接口", "Gigabit/GBIC Ports", "12 Gigabit Ethernet Ports (Copper) + 4 Gigabit Fiber Ports (SFP-GBIC Mini)"),
    ("接口", "1000Base operating distance", "1000Base-SX: 62.5 micron MM fiber 0.2 m to 275 m; 50 micron MM fiber 0.2 m to 550 m. 1000Base-LX up to 10 km; 1000Base-ZX up to 80 km."),
    ("接口", "USB Port", "On front panel"),
    ("接口", "LCD Screen", "On front panel"),
    ("接口", "RS-232C Console", "DB-9 serial connection; Female DCE interface for out-of-band management"),
    ("硬件", "Dimensions", "1U: Width 424 mm (17 in.); Depth 600 mm (24 in.); Height 44 mm (1.7 in.). 2U: Width 424 mm (17 in.); Depth 600 mm (24 in.); Height 88 mm (3.4 in.). EIA Rack or Standalone: 482 mm (19 in.)"),
    ("硬件", "Weight", "1U: 9.1 kg (20 lbs); 2U: 10.4 kg (23 lbs)"),
    ("环境", "Environmental", "Operating temperature: 0°C to 40°C (32°F to 104°F); Humidity: 5% to 95% non-condensing"),
    ("电源", "Power", "Auto-range supply: AC 100-240V 50~60Hz; DC -42~-72V; Power consumption: 188W; Heat dissipation: 641.08 BTU/h; Dual power supply (AC/DC) in 2U form"),
]
ALTEON4408 = [
    ("性能", "Available Throughput Licenses", "5 Gbps throughput license"),
    ("性能", "ADC-VX instances", "No, one instance"),
    ("性能", "Layer 4 connections per second", "204,000 CPS"),
    ("性能", "Layer 7 requests per second", "347,000 RPS"),
    ("性能", "SSL connections per second, 2K keys (Std/XL/Extreme)", "400 / 2800 CPS"),
    ("性能", "SSL throughput, 2K keys (Std/XL/Extreme)", "700 Mbps / 2.6 Gbps"),
    ("性能", "Compression", "2.3 Gbps"),
    ("硬件", "Routing Protocols", "OSPF, RIP, RIP II, BGP"),
    ("硬件", "Processor", "Intel Core 2 quad-core"),
    ("硬件", "Memory", "4GB up to 8GB"),
    ("接口", "Traffic Ports", "2 x 1 GbE SFP; 6 x 1 GbE RJ45"),
    ("接口", "Pluggable Optics", OPTICS),
    ("接口", "LCD Screen", "No"),
    ("接口", "USB Port", "Yes"),
    ("接口", "RS-232C Console", "RJ-45 Serial Connection"),
    ("电源", "Power", "Auto-range power supply: AC 100-240V, 47-63 Hz; DC -36~-72V; Power consumption: 195W; Dual power supply (AC/DC) is optional"),
    ("电源", "Heat dissipation", "665 BTU/h"),
    ("硬件", "Dimensions", "Width: 432 mm (17 in); Depth: 457 mm (18 in); Height: " + HEIGHT),
    ("硬件", "Weight (Std/XL/Extreme)", "Single power supply: 7.66 kg (16.8 lbs) / 8.16 kg (17.9 lbs); Dual power supply: 8.9 kg (19.6 lbs) / 9.4 kg (20.7 lbs)"),
    ("环境", "Environmental", ENV),
    ("脚注", "Certifications", CERT),
]
ALTEON4416 = [
    ("性能", "Available Throughput Licenses", "1 Gbps, 2 Gbps and 4 Gbps scalable throughput licenses"),
    ("性能", "ADC-VX instances", "No, one instance"),
    ("性能", "Layer 4 connections per second", "252,000 CPS"),
    ("性能", "Layer 7 requests per second", "222,000 RPS"),
    ("性能", "SSL connections per second, 2K keys (Std/XL/Extreme)", "400 / 4400 CPS"),
    ("性能", "SSL throughput, 2K keys (Std/XL/Extreme)", "1.1 / 2.8 Gbps"),
    ("性能", "Compression", "100 / 500 Mbps scalable up to 2 Gbps"),
    ("硬件", "Routing Protocols", "OSPF, RIP, RIP II, BGP"),
    ("硬件", "Processor", "AMD Shanghai quad-core"),
    ("硬件", "Memory", "4GB up to 12GB"),
    ("接口", "Traffic Ports", "4 x 1GbE SFP; 12 x 1GbE RJ45"),
    ("接口", "Pluggable Optics", OPTICS),
    ("接口", "LCD Screen", "Yes"),
    ("接口", "USB Port", "Yes"),
    ("接口", "RS-232C Console", "DB-9 serial connection Female DCE interface"),
    ("电源", "Power", "Auto-range supply: AC 100-240V, 47-63 Hz; DC -36~-72V; Power consumption: 304 W; Dual power supply (AC/DC) is optional"),
    ("电源", "Heat dissipation", "1037 BTU/h"),
    ("硬件", "Dimensions", "Width: 432 mm (17 in); Depth: 609 mm (24 in); Height: " + HEIGHT),
    ("硬件", "Weight (Std/XL/Extreme)", "Single power supply: 9.1 kg (20 lbs) / 9.6 kg (21.1 lbs); Dual power supply: 10.66 kg (23.5 lbs) / 11.16 kg (24.6 lbs)"),
    ("环境", "Environmental", ENV),
    ("脚注", "Certifications", CERT),
]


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


def fields_of(db: Session, product_id: int) -> list[DeviceSpecField]:
    return db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product_id).order_by(DeviceSpecField.sort_order).all()


def text_of(rows: list[DeviceSpecField]) -> str:
    return "\n".join(f"{row.field_name}={row.field_value}" for row in rows)


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def snap(device: NetworkDevice) -> tuple:
    return (device.model, device.template_id, device.original_price, device.spec_product_id,
            device.alias or "", device.is_archived, device.archive_reason or "", device.rack_units,
            device.switching_cap_gbps, device.downlink_ports or "", device.uplink_ports or "")


def check_lists() -> None:
    sg = blob(SG2401)
    if "8K" not in sg or "14880" in sg or "148,810" in sg or "pps" in sg or "SW1601" in sg or "24个" in sg:
        raise RuntimeError("IP-SG2401 写入了不一致字段或说明书")
    if any(name == "包转发率" or name == "端口类型" or name == "额定电压(V)" for _, name, _ in SG2401):
        raise RuntimeError("IP-SG2401 不该有的字段")
    ad = blob(AD4016)
    if "AppDirector 4016: Up to 4 Gbps" not in ad or "12GB" in ad or "228W" in ad or "571W" in ad or "10 Gigabit" in ad or "2 AMD" in ad or "4016 XL" in ad or "2016" in ad or "8016" in ad:
        raise RuntimeError("4016 列混入了 XL 或 AD8016")
    a = blob(ALTEON4408)
    b = blob(ALTEON4416)
    if "204,000" not in a or "252,000" in a or "AMD Shanghai" in a or "12 x 1GbE" in a or "304 W" in a or "4GB up to 12GB" in a:
        raise RuntimeError("4408 抄了 4416")
    if "5 Gbps throughput license" not in a or "1 Gbps, 2 Gbps and 4 Gbps" in a:
        raise RuntimeError("4408 许可证不对")
    if "252,000" not in b or "204,000" in b or "Intel Core 2" in b or "2 x 1 GbE" in b or "195W" in b or "4GB up to 8GB" in b or "5 Gbps throughput license" in b:
        raise RuntimeError("4416 抄了 4408")
    if "1 Gbps, 2 Gbps and 4 Gbps" not in b or "1U" not in b or "2U" not in b:
        raise RuntimeError("4416 许可证或高度不对")
    pdf = ROOT / "data" / "device_specs" / "pdfs" / ALTEON_PDF
    if pdf.read_bytes()[:5] != b"%PDF-":
        raise RuntimeError("Alteon 规格书不在附件库")


def add_product(db: Session, device: NetworkDevice, fields, url: str, pdf: str | None, note: str,
                method: str, level: str, channel: str, site: str, summary: str) -> DeviceSpecProduct:
    if len(method) > 32 or len(note) > 255:
        raise RuntimeError(f"{device.standard_id} 字段超长")
    spec = DeviceSpecProduct(
        batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="网络", collection_result="已提取", field_count=len(fields), site=site,
        page_url=url, collect_date="2026-12-16", channel_type=channel, channel_note=note,
        remark=note, pdf_filename=pdf,
    )
    db.add(spec)
    db.flush()
    for index, (section, name, value) in enumerate(fields):
        db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
    device.spec_product_id = spec.id
    device.spec_match_method = method
    device.source_level = level
    device.source_url = url
    device.evidence_file = pdf
    device.spec_summary = summary
    device.switching_cap_gbps = None
    device.downlink_ports = None
    device.uplink_ports = None
    return spec


def apply(db: Session) -> None:
    check_lists()
    source = one(db, "NET-00421")
    if source.model != "Alteon5412" or source.rack_units != 1 or not source.spec_product_id or source.evidence_file != ALTEON_PDF:
        raise RuntimeError("Alteon5412 不是可复制的基础行")
    source_text = text_of(fields_of(db, source.spec_product_id))
    if "Available throughput licenses=8, 12, 16 and 20 Gbps" not in source_text or "U" in source_text.split("Dimensions=")[1].split("\n")[0]:
        raise RuntimeError("5412 基础列已被改")
    prices = {}
    targets = {}
    expected = {
        "NET-00367": "IP-SG2401",
        "NET-00399": "4016-ODS2",
        "NET-00420": "Alteon4408C",
        "NET-00426": "NG 4408-1G",
        "NET-00427": "NG 4408-2G",
        **COPY_MODELS,
    }
    for standard_id, model in expected.items():
        device = one(db, standard_id)
        if device.model != model or device.spec_product_id or device.is_archived or device.rack_units != 1:
            raise RuntimeError(f"{standard_id} 不能写入")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{standard_id} 已有端口或交换容量")
        prices[standard_id] = (device.template_id, device.original_price)
        targets[standard_id] = device
    frozen = {sid: snap(one(db, sid)) for sid in FROZEN}
    frozen_text = {sid: text_of(fields_of(db, frozen[sid][3])) for sid in ("NET-00421", "NET-00400", "NET-00402", "NET-00405")}
    if frozen["NET-00431"][3] is not None:
        raise RuntimeError("5224XL 已有规格")
    dump_database()
    add_product(
        db, targets["NET-00367"], SG2401, URL_MAC8K + " " + URL_MAC8, None,
        "两条卖场页。MAC 采用写 8K 的那一页，不采用写 8 的那一页。包转发率两页不一致，未写入。没有用 ipTIME SW1601/SW2401 说明书。",
        "三方页面/型号精确匹配", "C", "三方", "MyPrice", "三方；MAC 8K；背板 48 Gbps",
    )
    add_product(
        db, targets["NET-00399"], AD4016, AD_URL, None,
        "负责人确认按 4016 列写入。没有抄 4016 XL，也没有抄 AD8016。高度同时有 1U 和 2U，不改 rack_units。",
        "官网规格书/系列该列", "A", "官网", "Radware", "4016 列；最大 4 Gbps；最大 4GB",
    )
    for standard_id in COPIES:
        device = targets[standard_id]
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=source_text.count("\n") + 1,
            site="Radware", page_url=source.source_url, collect_date="2026-12-16", channel_type="官网",
            channel_note="负责人确认整列复制 Alteon5412。许可证分档留在文本里，没有按后缀改吞吐，也没有改 rack_units。",
            remark="负责人确认整列复制 Alteon5412（NET-00421）。没有改基础行。",
            pdf_filename=source.evidence_file,
        )
        db.add(spec)
        db.flush()
        for row in fields_of(db, source.spec_product_id):
            db.add(DeviceSpecField(product_id=spec.id, section=row.section, field_name=row.field_name, field_value=row.field_value, sort_order=row.sort_order))
        device.spec_product_id = spec.id
        device.spec_match_method = "官网规格书/系列该列"
        device.source_level = "A"
        device.source_url = source.source_url
        device.evidence_file = source.evidence_file
        device.spec_summary = "复制 Alteon5412；许可证 8/12/16/20 Gbps"
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    add_product(
        db, targets["NET-00420"], ALTEON4408, ALTEON_URL, ALTEON_PDF,
        "只抄 Alteon 4408 列，没有抄 4416。单电源 1U，双电源可选，rack_units 保持 1。",
        "官网规格书/系列该列", "A", "官网", "Radware", "4408 列；5 Gbps 许可证；rack 保持 1",
    )
    note_4416 = "只抄 Alteon 4416 列，没有抄 4408。单电源写明 1U，双电源可选写明 2U，rack_units 保持 1。许可证 1/2/4 Gbps 留在文本里。"
    for standard_id, summary in (
        ("NET-00426", "4416 列；1/2/4 Gbps 许可证；rack 保持 1"),
        ("NET-00427", "4416 列；1/2/4 Gbps 许可证；rack 保持 1"),
    ):
        add_product(db, targets[standard_id], ALTEON4416, ALTEON_URL, ALTEON_PDF, note_4416,
                    "官网规格书/系列该列", "A", "官网", "Radware", summary)
    db.flush()
    for standard_id, (template_id, original_price) in prices.items():
        device = one(db, standard_id)
        if device.template_id != template_id or device.original_price != original_price or device.model != expected[standard_id]:
            raise RuntimeError(f"{standard_id} 价格、模板或型号被改")
        if device.rack_units != 1 or device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{standard_id} 结构化列被改")
    if text_of(fields_of(db, one(db, "NET-00399").spec_product_id)).count("Up to 4 Gbps") != 1:
        raise RuntimeError("4016 吞吐没有单独写入")
    if "12GB" in text_of(fields_of(db, one(db, "NET-00399").spec_product_id)):
        raise RuntimeError("4016-ODS2 抄了 XL")
    for standard_id in COPIES:
        copied = text_of(fields_of(db, one(db, standard_id).spec_product_id))
        if copied != source_text:
            raise RuntimeError(f"{standard_id} 没有整列复制")
    if text_of(fields_of(db, source.spec_product_id)) != source_text:
        raise RuntimeError("Alteon5412 基础规格被改")
    if "252,000" in text_of(fields_of(db, one(db, "NET-00420").spec_product_id)):
        raise RuntimeError("4408C 抄了 4416")
    for standard_id in ("NET-00426", "NET-00427"):
        copied = text_of(fields_of(db, one(db, standard_id).spec_product_id))
        if "204,000" in copied or "5 Gbps throughput license" in copied or "1 Gbps, 2 Gbps and 4 Gbps" not in copied:
            raise RuntimeError(f"{standard_id} 没有整列使用 4416")
    if "pps" in text_of(fields_of(db, one(db, "NET-00367").spec_product_id)) or "MAC地址表=8K" not in text_of(fields_of(db, one(db, "NET-00367").spec_product_id)):
        raise RuntimeError("IP-SG2401 字段不对")
    for sid, before in frozen.items():
        if snap(one(db, sid)) != before:
            raise RuntimeError(f"{sid} 不应改")
    for sid, before in frozen_text.items():
        if text_of(fields_of(db, one(db, sid).spec_product_id)) != before:
            raise RuntimeError(f"{sid} 规格被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 295 or detail.cell(2, 2).value != "NET-00001" or detail.cell(245, 2).value != "NET-00320" or detail.cell(295, 2).value != "NET-00441":
        raise SystemExit(f"明细边界不对: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 245, 295) for col in range(1, 17)]
    pending = wb["待核"]
    if pending.cell(2, 2).value != "NET-00122" or pending.max_row != 26:
        raise SystemExit("待核表被改过")
    params = wb["参数明细"]
    third = wb["三方来源"]
    third_before = third.max_row
    db = SessionLocal()
    try:
        rows = [
            ("NET-00367", "三方", "低", "三方", "MyPrice", URL_MAC8K + " " + URL_MAC8,
             "两条卖场页都记下。MAC 采用写 8K 的那一页。包转发率、端口类型和额定电压两页不一致，未写入。没有用 ipTIME SW1601/SW2401 说明书。"),
            ("NET-00399", "系列级参数", "高", "官网", "Radware", AD_URL,
             "负责人确认按 4016 列写入。吞吐是 AppDirector 4016 的最大 4 Gbps。没有抄 4016 XL，也没有抄 AD8016。"),
            ("NET-00409", "系列级参数", "高", "官网", "Radware", ALTEON_URL,
             "负责人确认整列复制 Alteon5412（NET-00421）。许可证 8/12/16/20 Gbps 留在文本里，没有按 12G 后缀改成单一吞吐，也没有改 rack_units。"),
            ("NET-00410", "系列级参数", "高", "官网", "Radware", ALTEON_URL,
             "负责人确认整列复制 Alteon5412（NET-00421）。没有按 16G 后缀改吞吐，也没有改 rack_units。"),
            ("NET-00411", "系列级参数", "高", "官网", "Radware", ALTEON_URL,
             "负责人确认整列复制 Alteon5412（NET-00421）。没有按 20G 后缀改吞吐，也没有改 rack_units。"),
            ("NET-00412", "系列级参数", "高", "官网", "Radware", ALTEON_URL,
             "负责人确认整列复制 Alteon5412（NET-00421）。没有按 8G 后缀改吞吐，也没有改 rack_units。"),
            ("NET-00420", "系列级参数", "高", "官网", "Radware", ALTEON_URL,
             "只抄 Alteon 4408 列，没有抄 4416。单电源 1U，双电源可选，rack_units 保持 1。"),
            ("NET-00426", "系列级参数", "高", "官网", "Radware", ALTEON_URL,
             "只抄 Alteon 4416 列，没有抄 4408。单电源写明 1U，双电源可选写明 2U，rack_units 保持 1。没有按 1G 后缀只留 1 Gbps。"),
            ("NET-00427", "系列级参数", "高", "官网", "Radware", ALTEON_URL,
             "只抄 Alteon 4416 列，没有抄 4408。rack_units 保持 1。没有按 2G 后缀只留 2 Gbps。"),
        ]
        for standard_id, disposition, confidence, kind, source_name, url, basis in rows:
            device = one(db, standard_id)
            spec_rows = fields_of(db, device.spec_product_id)
            excel_row = detail.max_row + 1
            values = ["网络", standard_id, device.manufacturer, device.model, disposition, device.model, "",
                      url, device.evidence_file, len(spec_rows), device.spec_summary, basis,
                      confidence, kind, source_name, None]
            for col, value in enumerate(values, 1):
                _put(detail, excel_row, col, value)
            for row in spec_rows:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", standard_id, device.manufacturer, device.model, disposition, row.section, row.field_name, row.field_value], 1):
                    _put(params, excel_row, col, cell)
        for url, name in ((URL_MAC8K, "写 8K 的卖场页"), (URL_MAC8, "写 8 的卖场页，MAC 未采用")):
            excel_row = third.max_row + 1
            for col, cell in enumerate(["网络", "NET-00367", "ipTIME/ipTIME", "IP-SG2401", name, url, "低", "MAC 采用 8K。包转发率两页不一致，未写入。"], 1):
                _put(third, excel_row, col, cell)
    finally:
        db.close()
    now = [detail.cell(row, col).value for row in (2, 245, 295) for col in range(1, 17)]
    if now != kept or detail.max_row != 304 or pending.max_row != 26 or pending.cell(2, 2).value != "NET-00122" or third.max_row != third_before + 2:
        raise SystemExit(f"前面的行被改或行数不对: {detail.max_row}")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "负责人确认：IP-SG2401 按卖场页写 MAC 8K，包转发率未写入。4016-ODS2 按 4016 列，不抄 XL。四个 5412 后缀整列复制 Alteon5412。4408C 只抄 4408，rack 保持 1。NG 4408-1G 和 2G 只抄 4416，rack 保持 1。NET-00431 仍待核。模板和原价未改。")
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

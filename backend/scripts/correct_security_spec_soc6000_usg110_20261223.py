"""改正 SEC-00686 与 SEC-00735。撤回采购页规格 47895，USG110 字段名带回脚注。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.security_pricing import SecurityDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_安全_20261222.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
NET_GUARD = {44720: 11, 44721: 11}
SOC_ID = "SEC-00686"
SOC_MODEL = "SOC6000-X7-5330"
SOC_SPEC = 47895
USG_ID = "SEC-00735"
USG_MODEL = "USG110"
USG_SPEC = 47898
PROCUREMENT = "http://www.ccgp-jiangsu.gov.cn/jiangsu/sjghxy/aqsjsb/27/277cf294cedc44db91df0bf202cb8f80.html"
USG_PDF = "Zyxel_qsg_security_2020.pdf"
USG_URL = "https://www.zyxel.com/sites/zyxel/files/library/assets/tech-library/quick-sales-guide/qsg_security_2020.pdf"
SOC_BASIS = (
    "东软旧产品页 https://neteye.neusoft.com/html/20130306/3753135259.html 打开后是 404。"
    "现网 https://neteye.neusoft.com/ 、NISG 页和文档中心没有 SOC6000-X7-5330。"
    "江苏采购页打开后型号整串是 SOC6000-X7-5330，并写了 2U、4T、冗余电源、2个千兆电口和 1个扩展口、EPS≤30000、300个管理设备授权。"
    "采购页不能当三方规格写入。三方只允许经销商、卖场、百科。"
    "等保页型号是 SOC6000 V5.0，没有本型号硬件表。测评公告产品名称是东软NetEye SOC网络安全管理系统 V5.0，没有硬件规格表。"
    "世界工厂网页型号是 SOC6000-DA80EX。河北御界页型号是 SOC6000，没有本型号整串。"
    "ZOL 检索页结果是诺基亚5330，没有本型号。苏宁检索页没有本型号。百度百科打开后尚未收录 SOC6000-X7-5330。"
    "京东和 1688 打开后是登录页，正文看不到该型号。"
    "相近页不能确认是本产品。没有并进上一批的 SOC 6000、SOC 6000（500）或 SOC6000-LA-S5720。"
    "撤回规格 47895，不补这个空号。整条待核。"
)
USG_BASIS = (
    "合勤官网 Quick Sales Guide Security 2020 PDF 已下载并用 pdftotext 打开。系列表 Model 行出现 USG110，只抄 USG110 列。"
    "字段名按 PDF 原文带回脚注记号，例如 SPI firewall throughput (Mbps)*2、SPI firewall throughput (Mbps)*9、"
    "VPN throughput (Mbps)*3、IDP throughput (Mbps)*4。数值未改。"
    "EZ Mode 在该 PDF 写 Yes，在 Firewall-Comparison-Matrix 写 -，这一栏不写入。"
    "页面没有写 U 或 RU，不补机箱高度，也不改 rack_units。PDF 文件名未改。"
)
USG_FIELDS = [
    (1, "Hardware Specifications", "Interfaces", "4 x LAN/DMZ, 2 x WAN, 1 x OPT"),
    (2, "Hardware Specifications", "USB ports", "2"),
    (3, "Hardware Specifications", "Console port", "Yes (DB9)"),
    (4, "Hardware Specifications", "Rack-mountable", "Yes"),
    (5, "Hardware Specifications", "Fanless", "-"),
    (6, "System Capacity & Performance*1", "SPI firewall throughput (Mbps)*2", "1,600"),
    (7, "System Capacity & Performance*1", "VPN throughput (Mbps)*3", "400"),
    (8, "System Capacity & Performance*1", "IDP throughput (Mbps)*4", "590"),
    (9, "System Capacity & Performance*1", "AV throughput (Mbps)*4", "450"),
    (10, "System Capacity & Performance*1", "UTM throughput (AV and IDP)*4", "450"),
    (11, "System Capacity & Performance*1", "Max. TCP concurrent sessions*5", "150,000"),
    (12, "System Capacity & Performance*1", "Max. concurrent IPSec VPN tunnels*6", "100"),
    (13, "System Capacity & Performance*1", "Concurrent SSL VPN users (default/max.)*7", "25/150"),
    (14, "System Capacity & Performance*1", "VLAN interface", "16"),
    (15, "System Capacity & Performance*1", "Concurrent devices logins (default/max.)*7*8", "200/300"),
    (16, "Speedtest Performance", "SPI firewall throughput (Mbps)*9", "900"),
    (17, "WLAN Management", "Managed AP number (default/max.)*7", "2/34"),
    (18, "WLAN Management", "Recommend max. AP in 1 AP Group", "20"),
    (19, "Security Service", "Anti-Virus (AV)*7", "Yes"),
    (20, "Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol*7", "Yes"),
    (21, "Security Service", "Anti-Spam*7", "Yes"),
    (22, "Security Service", "Content Filtering (CF 2.0)*7*10", "Yes"),
    (23, "Security Service", "SecuReporter Premium*7", "Yes"),
    (24, "Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
    (25, "Key Features", "SSL (HTTPS) Inspection", "Yes"),
    (26, "Key Features", "2-Factor Authentication", "Yes"),
    (27, "Key Features", "Hotspot Management*7", "Yes"),
    (28, "Key Features", "Ticket printer support*11/Support Q'ty (max.)", "Yes (SP350E)/10"),
    (29, "Key Features", "Microsoft Azure", "Yes"),
    (30, "Key Features", "Amazon VPC", "Yes"),
    (31, "Key Features", "Facebook WiFi", "Yes"),
    (32, "Key Features", "Device HA Pro", "Yes"),
    (33, "Key Features", "Link Aggregation (LAG)", "-"),
    (34, "Power Requirements", "Power input", "12 V DC, 3.33 A max."),
    (35, "Power Requirements", "Max. power consumption (watt)", "37.0"),
    (36, "Power Requirements", "Heat dissipation (BTU/hr)", "126.25"),
    (37, "Physical Specifications", "Dimensions (WxDxH)(mm/in.)", "300 x 188 x 44/ 11.81 x 7.4 x 1.73"),
    (38, "Physical Specifications", "Weight (kg/lb.)", "2/4.4"),
    (39, "Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "351 x 149 x 243/ 13.82 x 5.98 x 9.65"),
    (40, "Physical Specifications", "Packing Weight (kg/lb.)", "3.264/7.20"),
    (41, "Physical Specifications", "Included accessories", "Power adapter；Power cord；Rack mounting kit"),
    (42, "Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
    (43, "Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
    (44, "Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
    (45, "Environmental Specifications", "Storage Humidity", "10% to 90%(non-condensing)"),
    (46, "Certifications", "MTBF (hr)", "787,109.3"),
    (47, "Certifications", "EMC", "FCC Part 15 (Class A), CE EMC (Class A), C-Tick (Class A), BSMI"),
    (48, "Certifications", "Safety", "LVD (EN60950-1), BSMI"),
]
OLD_USG_NAMES = {
    6: "SPI firewall throughput (Mbps)",
    7: "VPN throughput (Mbps)",
    8: "IDP throughput (Mbps)",
    9: "AV throughput (Mbps)",
    10: "UTM throughput (AV and IDP)",
    11: "Max. TCP concurrent sessions",
    12: "Max. concurrent IPSec VPN tunnels",
    13: "Concurrent SSL VPN users (default/max.)",
    15: "Concurrent devices logins (default/max.)",
    16: "SPI firewall throughput (Mbps)",
    17: "Managed AP number (default/max.)",
    19: "Anti-Virus (AV)",
    20: "Intrusion Detection and Prevention (IDP) & Application Patrol",
    21: "Anti-Spam",
    22: "Content Filtering (CF 2.0)",
    23: "SecuReporter Premium",
    27: "Hotspot Management",
    28: "Ticket printer support/Support Q'ty (max.)",
}


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_soc6000_usg110_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    return dest


def apply(db: Session) -> None:
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47898:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47898:
        raise RuntimeError("sequence")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47895).one_or_none() is None:
        raise RuntimeError("47895 missing")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    keep_47896 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47896).one()
    keep_47897 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47897).one()
    if keep_47896.field_count != 12 or keep_47896.model != "NF500" or keep_47896.page_url != "https://www.bjzbkm.com/goods.php?id=278":
        raise RuntimeError((keep_47896.field_count, keep_47896.model, keep_47896.page_url))
    if keep_47897.field_count != 14 or keep_47897.model != "NF5000":
        raise RuntimeError((keep_47897.field_count, keep_47897.model))
    soc = db.query(SecurityDevice).filter(SecurityDevice.standard_id == SOC_ID).one()
    if (
        soc.manufacturer != "东软/Neusoft" or soc.model != SOC_MODEL or soc.spec_product_id != SOC_SPEC
        or soc.spec_match_method != "三方" or soc.source_url != PROCUREMENT or soc.is_archived
    ):
        raise RuntimeError((soc.model, soc.spec_product_id, soc.spec_match_method, soc.source_url))
    if float(soc.original_price) != 218000 or soc.template_id != "T-AUD-PRO" or float(soc.rack_units) != 1:
        raise RuntimeError((soc.original_price, soc.template_id, soc.rack_units))
    soc_product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == SOC_SPEC).one()
    if soc_product.model != SOC_MODEL or soc_product.field_count != 6 or soc_product.page_url != PROCUREMENT:
        raise RuntimeError((soc_product.model, soc_product.field_count, soc_product.page_url))
    usg = db.query(SecurityDevice).filter(SecurityDevice.standard_id == USG_ID).one()
    if (
        usg.manufacturer != "合勤/ZyXEL" or usg.model != USG_MODEL or usg.spec_product_id != USG_SPEC
        or usg.spec_match_method != "系列级参数" or usg.source_url != USG_URL or usg.evidence_file != USG_PDF
        or usg.source_level != "A" or usg.is_archived
    ):
        raise RuntimeError((usg.model, usg.spec_product_id, usg.spec_match_method, usg.source_url))
    if float(usg.original_price) != 8000 or usg.template_id != "T-FW-ENTRY" or float(usg.rack_units) != 1:
        raise RuntimeError((usg.original_price, usg.template_id, usg.rack_units))
    usg_product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == USG_SPEC).one()
    if (
        usg_product.model != USG_MODEL or usg_product.field_count != 48 or usg_product.pdf_filename != USG_PDF
        or usg_product.page_url != USG_URL or usg_product.source != "官网"
    ):
        raise RuntimeError((usg_product.model, usg_product.field_count, usg_product.pdf_filename))
    usg_fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == USG_SPEC).order_by(DeviceSpecField.sort_order).all()
    if len(usg_fields) != 48:
        raise RuntimeError(len(usg_fields))
    for row in usg_fields:
        expected_name = OLD_USG_NAMES.get(row.sort_order)
        new_section, new_name, new_value = USG_FIELDS[row.sort_order - 1][1:]
        if row.field_value != new_value:
            raise RuntimeError(("value", row.sort_order, row.field_value, new_value))
        if expected_name and row.field_name != expected_name:
            raise RuntimeError(("old name", row.sort_order, row.field_name, expected_name))
        if not expected_name and row.field_name != new_name:
            raise RuntimeError(("unchanged name", row.sort_order, row.field_name, new_name))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_other = {
        row.standard_id: (row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price, row.template_id, row.source_url, row.rack_units)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.notin_([SOC_ID, USG_ID])).all()
    }
    before_specs = {
        row.id: (row.field_count, row.model, row.page_url, row.source, row.channel_type, row.remark, row.pdf_filename)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id.notin_([SOC_SPEC, USG_SPEC])).all()
    }
    before_fields = {
        row.id: (row.product_id, row.section, row.field_name, row.field_value)
        for row in db.query(DeviceSpecField).filter(DeviceSpecField.product_id != USG_SPEC).all()
        if row.product_id != SOC_SPEC
    }
    dump_database()
    db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SOC_SPEC).delete()
    db.flush()
    soc.spec_product_id = None
    soc.spec_match_method = None
    soc.source_url = None
    soc.evidence_file = None
    soc.source_level = None
    db.flush()
    db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == SOC_SPEC).delete()
    db.flush()
    for row in usg_fields:
        section, name, value = USG_FIELDS[row.sort_order - 1][1:]
        row.section = section
        row.field_name = name
        if row.field_value != value:
            raise RuntimeError(("value rewrite", row.sort_order))
    usg_product.remark = "系列级参数；字段名带回脚注记号"
    db.flush()
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == SOC_SPEC).one_or_none() is not None:
        raise RuntimeError("47895 still present")
    if db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SOC_SPEC).count() != 0:
        raise RuntimeError("47895 fields remain")
    soc = db.query(SecurityDevice).filter(SecurityDevice.standard_id == SOC_ID).one()
    if soc.spec_product_id is not None or soc.model != SOC_MODEL:
        raise RuntimeError((soc.spec_product_id, soc.model))
    if float(soc.original_price) != 218000 or soc.template_id != "T-AUD-PRO" or float(soc.rack_units) != 1:
        raise RuntimeError("soc price or rack")
    usg = db.query(SecurityDevice).filter(SecurityDevice.standard_id == USG_ID).one()
    if usg.spec_product_id != USG_SPEC or usg.model != USG_MODEL or usg.evidence_file != USG_PDF:
        raise RuntimeError((usg.spec_product_id, usg.model, usg.evidence_file))
    if float(usg.original_price) != 8000 or usg.template_id != "T-FW-ENTRY" or float(usg.rack_units) != 1:
        raise RuntimeError("usg price or rack")
    after_fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == USG_SPEC).order_by(DeviceSpecField.sort_order).all()
    got = [(row.sort_order, row.section, row.field_name, row.field_value) for row in after_fields]
    if got != USG_FIELDS:
        raise RuntimeError(got)
    if any(row.field_name == "EZ Mode" for row in after_fields):
        raise RuntimeError("EZ Mode written")
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.notin_([SOC_ID, USG_ID])).all():
        if (row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price, row.template_id, row.source_url, row.rack_units) != before_other[row.standard_id]:
            raise RuntimeError(("other device", row.standard_id))
    for spec_id, old in before_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url, product.source, product.channel_type, product.remark, product.pdf_filename) != old:
            raise RuntimeError(("existing spec", spec_id))
    for field_id, old in before_fields.items():
        field = db.query(DeviceSpecField).filter(DeviceSpecField.id == field_id).one()
        if (field.product_id, field.section, field.field_name, field.field_value) != old:
            raise RuntimeError(("field", field_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47898:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47898:
        raise RuntimeError("sequence after")
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, third_ws, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["汇总"]
    if detail.cell(652, 2).value != SOC_ID or detail.cell(652, 4).value != SOC_MODEL or detail.cell(652, 5).value != "三方":
        raise RuntimeError("detail 652 before")
    if detail.cell(701, 2).value != USG_ID or detail.cell(702, 2).value:
        raise RuntimeError("detail end before")
    if params.cell(1045, 2).value != SOC_ID or params.cell(1050, 2).value != SOC_ID or params.cell(1051, 2).value != "SEC-00718":
        raise RuntimeError("param soc rows")
    if params.cell(1077, 2).value != USG_ID or params.cell(1124, 2).value != USG_ID or params.cell(1125, 2).value:
        raise RuntimeError("param usg rows")
    if third_ws.cell(44, 2).value != SOC_ID or third_ws.cell(45, 2).value != "SEC-00718" or third_ws.cell(46, 2).value:
        raise RuntimeError("third rows")
    if pending.cell(527, 2).value != "SEC-00734" or pending.cell(528, 2).value:
        raise RuntimeError("pending tail")
    if (
        summary.cell(153, 2).value != 1 or summary.cell(154, 2).value != 1
        or summary.cell(155, 2).value != 2 or summary.cell(156, 2).value != 0
        or summary.cell(157, 2).value != 46 or summary.cell(160, 2).value != "47895-47898"
        or summary.cell(161, 2).value != 701
    ):
        raise RuntimeError("summary before")
    _put(detail, 652, 5, "待核")
    _put(detail, 652, 8, None)
    _put(detail, 652, 9, None)
    _put(detail, 652, 10, None)
    _put(detail, 652, 11, None)
    _put(detail, 652, 12, SOC_BASIS)
    _put(detail, 652, 13, None)
    _put(detail, 652, 14, None)
    _put(detail, 652, 15, None)
    _put(detail, 652, 16, SOC_BASIS)
    _put(detail, 701, 12, USG_BASIS)
    params.delete_rows(1045, 6)
    if params.cell(1045, 2).value != "SEC-00718" or params.cell(1071, 2).value != USG_ID or params.cell(1118, 2).value != USG_ID:
        raise RuntimeError("param after delete")
    if params.cell(1119, 2).value:
        raise RuntimeError("param tail after delete")
    for offset, (sort_order, section, name, value) in enumerate(USG_FIELDS):
        row_index = 1071 + offset
        if params.cell(row_index, 2).value != USG_ID or params.cell(row_index, 8).value != value:
            raise RuntimeError(("param value", row_index, params.cell(row_index, 8).value, value))
        _put(params, row_index, 6, section)
        _put(params, row_index, 7, name)
    third_ws.delete_rows(44, 1)
    if third_ws.cell(44, 2).value != "SEC-00718" or third_ws.cell(45, 2).value:
        raise RuntimeError("third after delete")
    pending_row = 528
    for col, value in enumerate(("安全", SOC_ID, "东软/Neusoft", SOC_MODEL, PROCUREMENT, SOC_BASIS), 1):
        _put(pending, pending_row, col, value)
    _put(summary, 155, 2, 1)
    _put(summary, 157, 2, 47)
    _put(summary, 160, 2, "47896-47898")
    if detail.cell(652, 5).value != "待核" or detail.cell(701, 2).value != USG_ID or detail.cell(702, 2).value:
        raise RuntimeError("detail after")
    if summary.cell(155, 2).value != 1 or summary.cell(157, 2).value != 47 or summary.cell(161, 2).value != 701:
        raise RuntimeError("summary after")
    if params.cell(1076, 7).value != "SPI firewall throughput (Mbps)*2" or params.cell(1086, 7).value != "SPI firewall throughput (Mbps)*9":
        raise RuntimeError((params.cell(1076, 7).value, params.cell(1086, 7).value))
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 701, "pending_end", 528, "third_end", 44, "param_end", 1118)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    write_excel()
    print("corrected", SOC_ID, "withdrawn", SOC_SPEC, USG_ID, USG_SPEC)


if __name__ == "__main__":
    main()

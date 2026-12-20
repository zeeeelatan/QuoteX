"""WA2610H-LI 产品页和无线手册整机功耗对不上，整条改回待核。规格号 47508 留空。"""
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
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/AP_AC/AP/M_AP/WA2610H-LI/"
PDF = "https://www.h3c.com/cn/tres/WebUI/Distribution/images/wuxian.pdf"
OLD_SUMMARY = "正面2个10/100Mbps自协商以太网口，背面1个上行口（10/100Mbps自协商以太网口），整机功耗<7W"
OLD_PORT = "正面2个10/100Mbps自协商以太网口，背面1个上行口（10/100Mbps自协商以太网口）"
BASIS = (
    "产品页标题正好是WA2610H-LI，整机功耗写<7W。"
    "新华三企业无线产品手册产品参数表里，型号正好是H3C WA2610H-LI的那一行，整机功耗写<5W。"
    "两份官网文档同一栏对不上，整条待核，没有只删掉功耗再写入口数，也没有把手册当成对比页丢掉。"
    f"手册地址是{PDF}。"
)
KEEP = tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + (
    47355, 47481, 47482, 47483, 47484, 47485, 47486, 47488, 47489, 47490,
)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487)
HELD = (
    "NET-09764", "NET-09902", "NET-10808", "NET-10809", "NET-10810", "NET-10811",
    "NET-10815", "NET-10833", "NET-10834", "NET-10835", "NET-10836", "NET-10870",
    "NET-10878", "NET-10895", "NET-10897",
)
OLD_SUMMARY_LINE = "这 50 条：完全匹配 25，系列级参数 0，三方 0，仍未找到 14，待核 11，并入别名 0。"
NEW_SUMMARY_LINE = "这 50 条：完全匹配 24，系列级参数 0，三方 0，仍未找到 14，待核 12，并入别名 0。"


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


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def apply(db: Session) -> None:
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47515, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5950:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47515:
        raise RuntimeError("max")
    product = db.get(DeviceSpecProduct, 47508)
    if product is None or product.model != "WA2610H-LI":
        raise RuntimeError("47508")
    found = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47508).order_by(DeviceSpecField.sort_order).all()
    if [(row.id, row.field_name, row.field_value) for row in found] != [
        (514158, "端口", OLD_PORT), (514159, "设备功耗", "整机功耗<7W"),
    ]:
        raise RuntimeError([(row.id, row.field_value) for row in found])
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-10963").one()
    if item.model != "WA2610H-LI" or item.manufacturer != "新华三/H3C" or item.spec_product_id != 47508:
        raise RuntimeError("device")
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None or item.original_price != 540 or item.template_id != "T-WL-AP-STD":
        raise RuntimeError("device columns")
    if item.spec_match_method != "官网文档/型号精确匹配" or item.source_level != "A" or item.source_url != URL:
        raise RuntimeError("source")
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    if kept[47491] != ("SR6609-F", (("机箱高度", "20RU"),)):
        raise RuntimeError(kept[47491])
    if kept[47507] != ("WA2610H-GN", (("端口", "LAN1、LAN2、Uplink"),)):
        raise RuntimeError(kept[47507])
    if kept[47509][0] != "WA2610i-GN" or kept[47515][0] != "WA2620E":
        raise RuntimeError("neighbors")
    if kept[47486] != ("SMB-WAP602N", (("端口", "2个10/100Mbps自协商以太网口"),)):
        raise RuntimeError(kept[47486])
    if kept[47490] != ("SR6605-F", (("机箱高度", "7RU"),)):
        raise RuntimeError(kept[47490])
    racks = {
        row.model: row.rack_units
        for row in db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == "新华三/H3C",
            NetworkDevice.model.in_(("SR8802-X-S", "SR8816-X", "S10516X")),
        )
    }
    if racks != {"SR8802-X-S": 4.0, "SR8816-X": 38.0, "S10516X": None}:
        raise RuntimeError(racks)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    dump_database()
    for row in found:
        db.delete(row)
    db.delete(product)
    item.spec_product_id = None
    item.spec_summary = None
    item.spec_match_method = None
    item.source_level = None
    item.source_url = None
    item.evidence_file = None
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    if db.get(DeviceSpecProduct, 47508) is not None or fields_of(db, 47508):
        raise RuntimeError("still there")
    if item.spec_product_id or item.spec_summary or item.rack_units is not None or item.original_price != 540 or item.template_id != "T-WL-AP-STD":
        raise RuntimeError("cleared")
    if item.model != "WA2610H-LI" or item.manufacturer != "新华三/H3C" or item.alias:
        raise RuntimeError("name")
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS + (47508,):
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD + ("NET-10963",):
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47515, True):
        raise RuntimeError("sequence moved")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47515:
        raise RuntimeError("max moved")
    if unmapped(db) != 5951:
        raise RuntimeError(unmapped(db))
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    hits = [row for row in range(2, 6919) if detail.cell(row, 2).value == "NET-10963"]
    if hits != [6911]:
        raise SystemExit(hits)
    if detail.cell(6910, 2).value != "NET-10962" or detail.cell(6912, 2).value != "NET-10964":
        raise SystemExit("相邻行")
    if detail.cell(6911, 4).value != "WA2610H-LI" or detail.cell(6911, 5).value != "完全匹配" or detail.cell(6911, 11).value != OLD_SUMMARY:
        raise SystemExit("明细内容")
    if params.cell(9524, 2).value != "NET-10963" or params.cell(9525, 2).value != "NET-10963":
        raise SystemExit("参数行")
    if params.cell(9523, 2).value != "NET-10962" or params.cell(9526, 2).value != "NET-10964" or params.cell(9539, 2).value != "NET-10970":
        raise SystemExit("参数边界")
    if pending.cell(414, 2).value != "NET-10938" or pending.cell(415, 2).value:
        raise SystemExit("待核边界")
    if summary.cell(360, 1).value is None or not str(summary.cell(360, 1).value).startswith(OLD_SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in (6910, 6912, 6868, 6918)}
    _put(detail, 6911, 5, "待核")
    _put(detail, 6911, 10, 0)
    _put(detail, 6911, 11, None)
    _put(detail, 6911, 12, BASIS)
    _put(detail, 6911, 13, None)
    _put(detail, 6911, 14, None)
    _put(detail, 6911, 15, None)
    _put(detail, 6911, 16, BASIS)
    params.delete_rows(9524, 2)
    for col, value in enumerate(["网络", "NET-10963", "新华三/H3C", "WA2610H-LI", URL, BASIS], 1):
        _put(pending, 415, col, value)
    for row, old in kept_detail.items():
        if [detail.cell(row, col).value for col in range(1, 17)] != old:
            raise SystemExit(row)
    if detail.cell(6911, 5).value != "待核" or detail.cell(6911, 11).value or detail.cell(6911, 12).value != BASIS:
        raise SystemExit("改后明细")
    if any(params.cell(row, 2).value == "NET-10963" for row in range(9520, 9540)):
        raise SystemExit("参数还在")
    if params.cell(9523, 2).value != "NET-10962" or params.cell(9524, 2).value != "NET-10964" or params.cell(9537, 2).value != "NET-10970" or params.cell(9538, 2).value:
        raise SystemExit(f"参数删后 {params.cell(9524, 2).value}")
    if pending.cell(414, 2).value != "NET-10938" or pending.cell(415, 2).value != "NET-10963":
        raise SystemExit("待核追加")
    if [detail.cell(row, 2).value for row in range(2, 6919)].count("NET-10963") != 1:
        raise SystemExit("第二行")
    detail.auto_filter.ref = "A1:P6918"
    params.auto_filter.ref = "A1:H9537"
    pending.auto_filter.ref = "A1:F415"
    old = summary.cell(360, 1).value
    summary.cell(360, 1).value = old.replace(OLD_SUMMARY_LINE, NEW_SUMMARY_LINE, 1)
    summary.cell(360, 1).font = FONT
    summary.cell(360, 1).alignment = WRAP
    wb.save(EXCEL)
    print("excel", 6911, 415)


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
    print("removed", 47508)


if __name__ == "__main__":
    main()

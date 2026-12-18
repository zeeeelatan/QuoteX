"""S2126T 两份文档功耗对不上，整条改回待核。规格号 47385 留空。"""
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
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S2600_S2100/S2126T/"
OLD_SUMMARY = "24个10/100BASE-T自协商的以太网端口，2个10/100/1000BASE-T自协商的以太网端口（Combo端口，电口优先）"
BASIS = "产品页功耗是<17W，快速入门最大功耗是17W。同一栏对不上，整条待核，没有只留口数。"
KEEP = (47355,) + tuple(range(47372, 47385)) + tuple(range(47386, 47391))
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364)
HELD = ("NET-09764", "NET-09897", "NET-09900", "NET-09906", "NET-09909", "NET-09910")
OLD_FIELDS = (
    (513897, "端口", OLD_SUMMARY),
    (513898, "设备功耗", "功耗<17W"),
)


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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47390, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 6073:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47390:
        raise RuntimeError("max")
    if db.get(DeviceSpecProduct, 47390).model != "S26GF-U":
        raise RuntimeError("47390")
    product = db.get(DeviceSpecProduct, 47385)
    if product is None or product.model != "S2126T":
        raise RuntimeError("47385")
    found = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47385).order_by(DeviceSpecField.sort_order).all()
    if [(row.id, row.field_name, row.field_value) for row in found] != list(OLD_FIELDS):
        raise RuntimeError([(row.id, row.field_value) for row in found])
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-09902").one()
    if item.model != "S2126T" or item.manufacturer != "新华三/H3C" or item.spec_product_id != 47385:
        raise RuntimeError("device")
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None or item.original_price != 5000 or item.template_id != "T-SW-ACC-GE":
        raise RuntimeError("device columns")
    if item.spec_match_method != "官网文档/型号精确匹配" or item.source_level != "A" or item.source_url != URL:
        raise RuntimeError("source")
    for standard_id in HELD:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    if kept[47386][0] != "S2152" or kept[47390][0] != "S26GF-U":
        raise RuntimeError("neighbors")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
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
    if db.get(DeviceSpecProduct, 47385) is not None or fields_of(db, 47385):
        raise RuntimeError("still there")
    if item.spec_product_id or item.spec_summary or item.rack_units is not None or item.original_price != 5000 or item.template_id != "T-SW-ACC-GE":
        raise RuntimeError("cleared")
    if item.model != "S2126T" or item.manufacturer != "新华三/H3C":
        raise RuntimeError("name")
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47390, True):
        raise RuntimeError("sequence moved")
    if db.get(DeviceSpecProduct, 47390).model != "S26GF-U":
        raise RuntimeError("max moved")
    if unmapped(db) != 6074:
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
    hits = [row for row in range(2, detail.max_row + 1) if detail.cell(row, 2).value == "NET-09902"]
    if hits != [6221]:
        raise SystemExit(hits)
    if detail.cell(6220, 2).value != "NET-09901" or detail.cell(6222, 2).value != "NET-09903":
        raise SystemExit("相邻行")
    if detail.cell(6221, 4).value != "S2126T" or detail.cell(6221, 5).value != "完全匹配" or detail.cell(6221, 11).value != OLD_SUMMARY:
        raise SystemExit("明细内容")
    if [params.cell(row, 2).value for row in (9266, 9267)] != ["NET-09902", "NET-09902"]:
        raise SystemExit("参数行")
    if params.cell(9266, 8).value != OLD_SUMMARY or params.cell(9267, 8).value != "功耗<17W":
        raise SystemExit("参数值")
    if params.cell(9265, 2).value != "NET-09898" or params.cell(9268, 2).value != "NET-09903" or params.max_row != 9283:
        raise SystemExit("参数边界")
    if pending.max_row != 356 or pending.cell(356, 2).value != "NET-09910":
        raise SystemExit("待核边界")
    kept_detail = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in (6220, 6222, 6219, 6268)}
    _put(detail, 6221, 5, "待核")
    _put(detail, 6221, 10, 0)
    _put(detail, 6221, 11, None)
    _put(detail, 6221, 12, BASIS)
    _put(detail, 6221, 13, None)
    _put(detail, 6221, 14, None)
    _put(detail, 6221, 15, None)
    _put(detail, 6221, 16, BASIS)
    params.delete_rows(9266, 2)
    pending_row = pending.max_row + 1
    for col, value in enumerate(["网络", "NET-09902", "新华三/H3C", "S2126T", URL, BASIS], 1):
        _put(pending, pending_row, col, value)
    for row, old in kept_detail.items():
        if [detail.cell(row, col).value for col in range(1, 17)] != old:
            raise SystemExit(row)
    if detail.cell(6221, 5).value != "待核" or detail.cell(6221, 11).value or detail.cell(6221, 12).value != BASIS:
        raise SystemExit("改后明细")
    if any(params.cell(row, 2).value == "NET-09902" for row in range(2, params.max_row + 1)):
        raise SystemExit("参数还在")
    if params.max_row != 9281 or params.cell(9265, 2).value != "NET-09898" or params.cell(9266, 2).value != "NET-09903" or params.cell(9281, 2).value != "NET-09912":
        raise SystemExit(f"参数删后 {params.max_row} {params.cell(9266, 2).value}")
    if pending.max_row != 357 or pending.cell(356, 2).value != "NET-09910" or pending.cell(357, 2).value != "NET-09902":
        raise SystemExit("待核追加")
    detail.auto_filter.ref = "A1:P6268"
    params.auto_filter.ref = "A1:H9281"
    pending.auto_filter.ref = "A1:F357"
    for row in range(1, summary.max_row + 1):
        text_value = summary.cell(row, 1).value
        if isinstance(text_value, str) and text_value.startswith("这 50 条：完全匹配 6"):
            summary.cell(row, 1).value = text_value.replace("完全匹配 6", "完全匹配 5", 1).replace("待核 4", "待核 5", 1)
            summary.cell(row, 1).font = FONT
            summary.cell(row, 1).alignment = WRAP
            break
    else:
        raise SystemExit("汇总")
    wb.save(EXCEL)
    print("excel", 6221, 357)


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
    print("removed", 47385)


if __name__ == "__main__":
    main()

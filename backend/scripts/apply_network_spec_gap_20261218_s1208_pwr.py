"""S1208-PWR 同一页高度对不上，整条改回待核。规格号 47364 留空。"""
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
URL = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1208-PWR/"
OLD_SUMMARY = "8个10/100/1000Base-T自适应以太网端口"
BASIS = "产品页特点写着1U钢壳，规格表外形尺寸是235×105×27mm。同一页高度对不上，整条待核，没有只删掉高度再留口数和功耗。"
KEEP = (47355, 47362, 47363, 47365, 47366, 47367, 47368, 47369, 47370, 47371)
OLD_FIELDS = (
    (513849, "端口", "8个10/100/1000Base-T自适应以太网端口"),
    (513850, "设备功耗", "最大15W"),
    (513851, "设备功耗", "POE+整机供电功率：64W；单端口最大供电功率：30W"),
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


def apply(db: Session) -> None:
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47371, True):
        raise RuntimeError("sequence")
    if db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar() != 6091:
        raise RuntimeError("unmapped")
    product = db.get(DeviceSpecProduct, 47364)
    if product is None or product.model != "S1208-PWR":
        raise RuntimeError("47364")
    found = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47364).order_by(DeviceSpecField.sort_order).all()
    if [(row.id, row.field_name, row.field_value) for row in found] != list(OLD_FIELDS):
        raise RuntimeError([(row.id, row.field_value) for row in found])
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-09764").one()
    if item.model != "S1208-PWR" or item.manufacturer != "新华三/H3C" or item.spec_product_id != 47364:
        raise RuntimeError("device")
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None or item.original_price != 2500 or item.template_id != "T-SW-ACC-POE":
        raise RuntimeError("device columns")
    if item.spec_match_method != "官网文档/型号精确匹配" or item.source_level != "A" or item.source_url != URL:
        raise RuntimeError("source")
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    for spec_id in (46578, 46822, 46839, 46893, 46968, 46969):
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
    if db.get(DeviceSpecProduct, 47364) is not None or fields_of(db, 47364):
        raise RuntimeError("still there")
    if item.spec_product_id or item.spec_summary or item.rack_units is not None or item.original_price != 2500 or item.template_id != "T-SW-ACC-POE":
        raise RuntimeError("cleared")
    if item.model != "S1208-PWR" or item.manufacturer != "新华三/H3C":
        raise RuntimeError("name")
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47371, True):
        raise RuntimeError("sequence moved")
    if db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar() != 6092:
        raise RuntimeError("unmapped after")
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    hits = [row for row in range(2, detail.max_row + 1) if detail.cell(row, 2).value == "NET-09764"]
    if hits != [6121]:
        raise SystemExit(hits)
    if detail.cell(6120, 2).value != "NET-09763" or detail.cell(6122, 2).value != "NET-09765":
        raise SystemExit("相邻行")
    if detail.cell(6121, 4).value != "S1208-PWR" or detail.cell(6121, 5).value != "完全匹配" or detail.cell(6121, 11).value != OLD_SUMMARY:
        raise SystemExit("明细内容")
    if [params.cell(row, 2).value for row in (9221, 9222, 9223)] != ["NET-09764", "NET-09764", "NET-09764"]:
        raise SystemExit("参数行")
    if params.cell(9221, 8).value != OLD_SUMMARY or params.cell(9222, 8).value != "最大15W":
        raise SystemExit("参数值")
    if params.cell(9220, 2).value != "NET-09763" or params.cell(9224, 2).value != "NET-09765" or params.max_row != 9239:
        raise SystemExit("参数边界")
    if pending.max_row != 343 or pending.cell(343, 2).value != "NET-09840":
        raise SystemExit("待核边界")
    kept_detail = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in (6120, 6122, 6119, 6168)}
    _put(detail, 6121, 5, "待核")
    _put(detail, 6121, 10, 0)
    _put(detail, 6121, 11, None)
    _put(detail, 6121, 12, BASIS)
    _put(detail, 6121, 13, None)
    _put(detail, 6121, 14, None)
    _put(detail, 6121, 15, None)
    _put(detail, 6121, 16, BASIS)
    params.delete_rows(9221, 3)
    pending_row = pending.max_row + 1
    for col, value in enumerate(["网络", "NET-09764", "新华三/H3C", "S1208-PWR", URL, BASIS], 1):
        _put(pending, pending_row, col, value)
    for row, old in kept_detail.items():
        if [detail.cell(row, col).value for col in range(1, 17)] != old:
            raise SystemExit(row)
    if detail.cell(6121, 5).value != "待核" or detail.cell(6121, 11).value or detail.cell(6121, 12).value != BASIS:
        raise SystemExit("改后明细")
    if any(params.cell(row, 2).value == "NET-09764" for row in range(2, params.max_row + 1)):
        raise SystemExit("参数还在")
    if params.max_row != 9236 or params.cell(9220, 2).value != "NET-09763" or params.cell(9221, 2).value != "NET-09765":
        raise SystemExit(f"参数删后 {params.max_row} {params.cell(9221, 2).value}")
    if pending.max_row != 344 or pending.cell(343, 2).value != "NET-09840" or pending.cell(344, 2).value != "NET-09764":
        raise SystemExit("待核追加")
    detail.auto_filter.ref = "A1:P6168"
    params.auto_filter.ref = "A1:H9236"
    pending.auto_filter.ref = "A1:F344"
    for row in range(1, summary.max_row + 1):
        text = summary.cell(row, 1).value
        if isinstance(text, str) and text.startswith("这 50 条：完全匹配 10"):
            summary.cell(row, 1).value = text.replace("完全匹配 10", "完全匹配 9", 1).replace("待核 16", "待核 17", 1)
            summary.cell(row, 1).font = FONT
            summary.cell(row, 1).alignment = WRAP
            break
    else:
        raise SystemExit("汇总")
    wb.save(EXCEL)
    print("excel", 6121, 344)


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
    print("removed", 47364)


if __name__ == "__main__":
    main()

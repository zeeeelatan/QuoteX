"""SOHO-S1008A-CN 两页电源电压对不上，整条改回待核。规格号 47487 留空。"""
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
URL = "https://detail.zol.com.cn/1396/1395011/param.shtml"
OLD_SUMMARY = "8个10/100Mbps自适应以太网端口"
BASIS = (
    "中关村参数页标题正好是H3C SOHO-S1008A-CN，电源电压是12V DC/0.5A。"
    "太平洋参数页标题也正好是H3C SOHO-S1008A-CN，电源电压是AC, 9V。"
    "两页端口都是8个10/100Mbps，但电源电压对不上，整条待核，没有只删掉电源电压再写入口数。"
)
KEEP = (47355, 47481, 47482, 47483, 47484, 47485, 47486, 47488, 47489, 47490)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385)
HELD = (
    "NET-09764", "NET-09902", "NET-10808", "NET-10809", "NET-10810", "NET-10811",
    "NET-10815", "NET-10833", "NET-10834", "NET-10835", "NET-10836", "NET-10878",
    "NET-10895", "NET-10897",
)
OLD_SUMMARY_LINE = "这 50 条：完全匹配 2，系列级参数 0，三方 3，仍未找到 42，待核 3，并入别名 0。"
NEW_SUMMARY_LINE = "这 50 条：完全匹配 2，系列级参数 0，三方 2，仍未找到 42，待核 4，并入别名 0。"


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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47490, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5974:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47490:
        raise RuntimeError("max")
    product = db.get(DeviceSpecProduct, 47487)
    if product is None or product.model != "SOHO-S1008A-CN":
        raise RuntimeError("47487")
    found = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47487).order_by(DeviceSpecField.sort_order).all()
    if [(row.id, row.field_name, row.field_value) for row in found] != [(514125, "端口", OLD_SUMMARY)]:
        raise RuntimeError([(row.id, row.field_value) for row in found])
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-10870").one()
    if item.model != "SOHO-S1008A-CN" or item.manufacturer != "新华三/H3C" or item.spec_product_id != 47487:
        raise RuntimeError("device")
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None or item.original_price != 1500 or item.template_id != "T-SW-SOHO":
        raise RuntimeError("device columns")
    if item.spec_match_method != "三方参数页/型号精确匹配" or item.source_level != "C" or item.source_url != URL:
        raise RuntimeError("source")
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    if kept[47481] != ("S9900-10F", (("机箱高度", "5RU"),)):
        raise RuntimeError(kept[47481])
    if kept[47485] != ("L1030", (("端口", "14个10/100/1000BASE-T，12个1000BASE-X，4个10GBASE-R"), ("设备功耗", "整机最大功耗 180W"))):
        raise RuntimeError(kept[47485])
    if kept[47486] != ("SMB-WAP602N", (("端口", "2个10/100Mbps自协商以太网口"),)):
        raise RuntimeError(kept[47486])
    if kept[47488] != ("SOHO-S1048-CN", (("端口", "48口，10/100Mbps"), ("设备功耗", "最大功率24W"))):
        raise RuntimeError(kept[47488])
    if kept[47489] != ("SR6603-F", (("机箱高度", "5RU"),)):
        raise RuntimeError(kept[47489])
    if kept[47490] != ("SR6605-F", (("机箱高度", "7RU"),)):
        raise RuntimeError(kept[47490])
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
    if db.get(DeviceSpecProduct, 47487) is not None or fields_of(db, 47487):
        raise RuntimeError("still there")
    if item.spec_product_id or item.spec_summary or item.rack_units is not None or item.original_price != 1500 or item.template_id != "T-SW-SOHO":
        raise RuntimeError("cleared")
    if item.model != "SOHO-S1008A-CN" or item.manufacturer != "新华三/H3C" or item.alias:
        raise RuntimeError("name")
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS + (47487,):
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD + ("NET-10870",):
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47490, True):
        raise RuntimeError("sequence moved")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47490:
        raise RuntimeError("max moved")
    if unmapped(db) != 5975:
        raise RuntimeError(unmapped(db))
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, third, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["汇总"]
    hits = [row for row in range(2, 6869) if detail.cell(row, 2).value == "NET-10870"]
    if hits != [6841]:
        raise SystemExit(hits)
    if detail.cell(6840, 2).value != "NET-10869" or detail.cell(6842, 2).value != "NET-10871":
        raise SystemExit("相邻行")
    if detail.cell(6841, 4).value != "SOHO-S1008A-CN" or detail.cell(6841, 5).value != "三方" or detail.cell(6841, 11).value != OLD_SUMMARY:
        raise SystemExit("明细内容")
    if params.cell(9492, 2).value != "NET-10870" or params.cell(9492, 8).value != OLD_SUMMARY:
        raise SystemExit("参数行")
    if params.cell(9491, 2).value != "NET-10868" or params.cell(9493, 2).value != "NET-10877" or params.cell(9496, 2).value != "NET-10896":
        raise SystemExit("参数边界")
    if pending.cell(402, 2).value != "NET-10897" or pending.cell(403, 2).value:
        raise SystemExit("待核边界")
    if third.cell(647, 2).value != "NET-10870" or third.cell(646, 2).value != "NET-10868" or third.cell(648, 2).value != "NET-10877":
        raise SystemExit("三方边界")
    if summary.cell(358, 1).value is None or not str(summary.cell(358, 1).value).startswith(OLD_SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in (6840, 6842, 6818, 6868)}
    kept_third = [third.cell(648, col).value for col in range(1, 9)]
    _put(detail, 6841, 5, "待核")
    _put(detail, 6841, 10, 0)
    _put(detail, 6841, 11, None)
    _put(detail, 6841, 12, BASIS)
    _put(detail, 6841, 13, None)
    _put(detail, 6841, 14, None)
    _put(detail, 6841, 15, None)
    _put(detail, 6841, 16, BASIS)
    params.delete_rows(9492, 1)
    third.delete_rows(647, 1)
    pending_row = 403
    for col, value in enumerate(["网络", "NET-10870", "新华三/H3C", "SOHO-S1008A-CN", URL, BASIS], 1):
        _put(pending, pending_row, col, value)
    for row, old in kept_detail.items():
        if [detail.cell(row, col).value for col in range(1, 17)] != old:
            raise SystemExit(row)
    if [third.cell(647, col).value for col in range(1, 9)] != kept_third:
        raise SystemExit("三方后行")
    if detail.cell(6841, 5).value != "待核" or detail.cell(6841, 11).value or detail.cell(6841, 12).value != BASIS:
        raise SystemExit("改后明细")
    if any(params.cell(row, 2).value == "NET-10870" for row in range(9490, 9497)):
        raise SystemExit("参数还在")
    if params.cell(9491, 2).value != "NET-10868" or params.cell(9492, 2).value != "NET-10877" or params.cell(9495, 2).value != "NET-10896" or params.cell(9496, 2).value:
        raise SystemExit(f"参数删后 {params.cell(9492, 2).value}")
    if pending.cell(402, 2).value != "NET-10897" or pending.cell(403, 2).value != "NET-10870":
        raise SystemExit("待核追加")
    if third.cell(646, 2).value != "NET-10868" or third.cell(647, 2).value != "NET-10877" or third.cell(648, 2).value:
        raise SystemExit("三方删后")
    detail.auto_filter.ref = "A1:P6868"
    params.auto_filter.ref = "A1:H9495"
    pending.auto_filter.ref = "A1:F403"
    third.auto_filter.ref = "A1:H647"
    old = summary.cell(358, 1).value
    summary.cell(358, 1).value = old.replace(OLD_SUMMARY_LINE, NEW_SUMMARY_LINE, 1)
    summary.cell(358, 1).font = FONT
    summary.cell(358, 1).alignment = WRAP
    wb.save(EXCEL)
    print("excel", 6841, 403)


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
    print("removed", 47487)


if __name__ == "__main__":
    main()

"""NET-12933 因两页规格表对不上改成待核，删掉规格 47788，这个号留空。"""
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
STANDARD_ID = "NET-12933"
MODEL = "UNIS S7800XP-48X8C-G"
BRAND = "新华三/H3C"
DETAIL_ROW = 7614
PARAM_ROW = 9902
SPEC_ID = 47788
URL = "https://www.unisyue.com/Autonomous_Controllable/11/UNIS-S7800XP-G/735.html"
OLD_SUMMARY = "48个10GE SFP+端口，8个100GE QSFP28端口"
OLD_BASIS = (
    "紫光恒越两页概述这一行都正好是UNIS S7800XP-48X8C-G，都写了48个10GE SFP+端口和8个100GE QSFP28端口。"
    "735.html多写了向下兼容40GE，口数没有变。规格表这一列是S7800XP-48X8C-G，没有UNIS前缀，而且两页外形尺寸分别是440×400×44和440×400×43.6，"
    "交换容量也不一样，所以没有抄规格表高度或容量。概述没有写U或RU，没有补机架高度。Console、管理口和USB不是固定口。"
    "新华三官网这次没有打开这一款的规格表。没有并进其他S7800。"
)
BASIS = (
    "紫光恒越两页都打开了。735.html规格表外形尺寸写440×400×44，交换容量写4.8Tbps/96Tbps。"
    "1087.html规格表外形尺寸写440×400×43.6，交换容量写4.8Tbps。"
    "两份官网文档同一栏对不上，整条待核。概述里的口数也不写入。没有并进其他S7800。"
)
KEEP = {
    47782: ("S10600X-12-G", (("机箱高度", "18RU"),)),
    47783: ("S6600X-26C-SI", (("端口", "24个1/2.5/10GE SFP Plus端口"),)),
    47784: ("7750 SR-7", (("机箱高度", "8RU"),)),
    47785: ("MX5-T-AC", (("机箱高度", "approximately 2 U"),)),
    47786: ("RC953E-GESTM1", (("端口", "1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)"),)),
    47787: ("NPort 5650-8-DT-T", (("端口", "2个10/100BaseT(X) Ports，8个RS-232/422/485串口"),)),
    47789: ("CE3000-32F-EI", (("端口", "24个100/1000Base-X SFP口，4个SFP+口"),)),
    47781: ("ZXWE C510", (("机箱高度", "1U"),)),
    47780: ("T1600", (("机箱高度", "approximately 21.4 U"),)),
    47770: ("T4000", (("机箱高度", "approximately 21.4 U"),)),
}
GAPS = (
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652,
)
STILL_PENDING = ("NET-12846", "NET-12847", "NET-12848", "NET-12902", "NET-12903")
OLD_SUMMARY_LINE = "这 50 条：完全匹配 7，系列级参数 0，三方 1，仍未找到 37，待核 5，并入别名 0。"
NEW_SUMMARY_LINE = "这 50 条：完全匹配 6，系列级参数 0，三方 1，仍未找到 37，待核 6，并入别名 0。"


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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47789, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5685:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47789:
        raise RuntimeError("max")
    product = db.get(DeviceSpecProduct, SPEC_ID)
    if product is None or product.model != MODEL or fields_of(db, SPEC_ID) != (("端口", OLD_SUMMARY),):
        raise RuntimeError("47788")
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in range(47764, 47782)}
    for spec_id, snapshot in KEEP.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.model != MODEL or item.manufacturer != BRAND or item.spec_product_id != SPEC_ID or item.is_archived:
        raise RuntimeError(STANDARD_ID)
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None:
        raise RuntimeError("s7800 columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("ports")
    price, template, alias = item.original_price, item.template_id, item.alias
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in STILL_PENDING:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    mapped = {
        row.standard_id: (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id)
        for row in db.query(NetworkDevice).filter(
            NetworkDevice.standard_id >= "NET-12845",
            NetworkDevice.standard_id <= "NET-12942",
            NetworkDevice.standard_id != STANDARD_ID,
        ).all()
    }
    racks = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    dump_database()
    for field in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).all():
        db.delete(field)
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
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if db.get(DeviceSpecProduct, SPEC_ID) is not None or fields_of(db, SPEC_ID):
        raise RuntimeError("47788 remains")
    if item.spec_product_id or item.spec_summary or item.rack_units is not None:
        raise RuntimeError("cleared")
    if item.original_price != price or item.template_id != template or item.alias != alias or item.model != MODEL:
        raise RuntimeError("untouched columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
        raise RuntimeError("ports")
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id, snapshot in KEEP.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS + (SPEC_ID,):
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in STILL_PENDING + (STANDARD_ID,):
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, snapshot in mapped.items():
        row = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != racks:
        raise RuntimeError("racks")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47789, True):
        raise RuntimeError("sequence moved")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47789:
        raise RuntimeError("max moved")
    if unmapped(db) != 5686:
        raise RuntimeError(unmapped(db))
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def last_filled(ws) -> int:
    row = ws.max_row
    while row > 1 and not ws.cell(row, 2).value:
        row -= 1
    return row


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"], wb["汇总"],
    )
    if detail.cell(DETAIL_ROW, 2).value != STANDARD_ID or detail.cell(DETAIL_ROW, 4).value != MODEL:
        raise SystemExit("明细")
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or detail.cell(DETAIL_ROW, 11).value != OLD_SUMMARY:
        raise SystemExit("明细内容")
    if detail.cell(DETAIL_ROW, 12).value != OLD_BASIS or detail.cell(7613, 2).value != "NET-12932" or detail.cell(7615, 2).value != "NET-12934":
        raise SystemExit("邻行")
    if [detail.cell(index, 2).value for index in range(2, 7619)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if params.cell(PARAM_ROW, 2).value != STANDARD_ID or params.cell(9901, 2).value != "NET-12916" or params.cell(9903, 2).value != "NET-12935":
        raise SystemExit("参数")
    if last_filled(params) != 9903 or last_filled(pending) != 584 or pending.cell(584, 2).value != "NET-12903":
        raise SystemExit("附表边界")
    if any(pending.cell(index, 2).value == STANDARD_ID for index in range(2, 585)):
        raise SystemExit("待核已有")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("三方")
    if summary.cell(388, 1).value is None or not str(summary.cell(388, 1).value).startswith(OLD_SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in (7569, 7613, 7615, 7618)
    }
    _put(detail, DETAIL_ROW, 5, "待核")
    _put(detail, DETAIL_ROW, 9, None)
    _put(detail, DETAIL_ROW, 10, 0)
    _put(detail, DETAIL_ROW, 11, None)
    _put(detail, DETAIL_ROW, 12, BASIS)
    _put(detail, DETAIL_ROW, 13, None)
    _put(detail, DETAIL_ROW, 14, None)
    _put(detail, DETAIL_ROW, 15, None)
    _put(detail, DETAIL_ROW, 16, BASIS)
    params.delete_rows(PARAM_ROW, 1)
    for col, value in enumerate(["网络", STANDARD_ID, BRAND, MODEL, URL, BASIS], 1):
        _put(pending, 585, col, value)
    old = str(summary.cell(388, 1).value)
    summary.cell(388, 1).value = old.replace(OLD_SUMMARY_LINE, NEW_SUMMARY_LINE, 1)
    summary.cell(388, 1).font = FONT
    summary.cell(388, 1).alignment = WRAP
    for index, snapshot in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != snapshot:
            raise SystemExit(index)
    if detail.cell(DETAIL_ROW, 5).value != "待核" or detail.cell(DETAIL_ROW, 10).value != 0 or detail.cell(DETAIL_ROW, 11).value:
        raise SystemExit("改后明细")
    if [detail.cell(index, 2).value for index in range(2, 7619)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if any(params.cell(index, 2).value == STANDARD_ID for index in range(9896, 9904)):
        raise SystemExit("参数还在")
    if params.cell(9901, 2).value != "NET-12916" or params.cell(9902, 2).value != "NET-12935" or params.cell(9903, 2).value:
        raise SystemExit("参数删后")
    if last_filled(params) != 9902 or last_filled(pending) != 585 or pending.cell(585, 2).value != STANDARD_ID:
        raise SystemExit("删后边界")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("附表被改")
    if not str(summary.cell(388, 1).value).startswith(NEW_SUMMARY_LINE):
        raise SystemExit("汇总未改")
    params.auto_filter.ref = "A1:H9902"
    pending.auto_filter.ref = "A1:F585"
    wb.save(EXCEL)
    print("excel", DETAIL_ROW, 585)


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
    print("removed", SPEC_ID)


if __name__ == "__main__":
    main()

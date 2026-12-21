"""T1600 改成完全匹配，只写入机箱高度 approximately 21.4 U。其余本批判定不改。"""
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
STANDARD_ID = "NET-12250"
MODEL = "T1600"
BRAND = "瞻博网络/Juniper"
DETAIL_ROW = 7486
SPEC_ID = 47780
URL = "https://networkingdocs.hpe.com/documentation/en_US/release-independent/junos/information-products/pathway-pages/t-series/t1600/index.pdf"
PDF = "network/juniper-t1600.pdf"
HEIGHT = "approximately 21.4 U"
OLD_BASIS = "瞻博T1600文档页这次打开的硬件手册地址返回的是网页，正文没有抽出。第三方转载页不能当官网。没有并进T4000。FPC和PIC插槽不是固定口。"
BASIS = (
    "瞻博硬件手册标题正好是T1600 Core Router Hardware Guide。"
    "The chassis height of 37.45 in. (95.1 cm) is approximately 21.4 U。"
    "页面写了 U，只放进规格正文，空的rack_units不补。"
    "FPC和PIC插槽不是固定口，没有写口数。页面没有写单一整机功耗，没有写功耗。没有并进T4000。"
)
KEEP = tuple(range(47764, 47780)) + (47763, 47757, 47758, 47355)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565, 47635, 47636, 47649, 47652)
HELD = ("NET-12112", "NET-12118", "NET-12125", "NET-12249", "NET-12268")
MISS = (
    "NET-12107", "NET-12108", "NET-12109", "NET-12110", "NET-12111",
    "NET-12147", "NET-12148",
)
OLD_SUMMARY = "这 50 条：完全匹配 13，系列级参数 0，三方 3，仍未找到 29，待核 5，并入别名 0。"
NEW_SUMMARY = "这 50 条：完全匹配 14，系列级参数 0，三方 3，仍未找到 28，待核 5，并入别名 0。"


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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47779, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5695:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47779:
        raise RuntimeError("max")
    if db.get(DeviceSpecProduct, SPEC_ID) is not None:
        raise RuntimeError("47780 exists")
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47769] != ("MX40", (("端口", "ports 0 and 1 of the built-in 10-Gigabit Ethernet MIC"), ("机箱高度", "two rack units (U)"))):
        raise RuntimeError(kept[47769])
    if kept[47770] != ("T4000", (("机箱高度", "approximately 21.4 U"),)):
        raise RuntimeError(kept[47770])
    if kept[47777] != ("ZBT-WG3526", (("端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),)):
        raise RuntimeError(kept[47777])
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.model != MODEL or item.manufacturer != BRAND or item.spec_product_id or item.is_archived:
        raise RuntimeError(STANDARD_ID)
    if item.rack_units is not None or item.spec_summary:
        raise RuntimeError("t1600 columns")
    price, template, alias = item.original_price, item.template_id, item.alias
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD + MISS:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    others = {
        row.standard_id: (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id)
        for row in db.query(NetworkDevice).filter(
            NetworkDevice.standard_id.like("NET-121%") | NetworkDevice.standard_id.like("NET-122%")
            | NetworkDevice.standard_id.like("NET-123%") | NetworkDevice.standard_id.like("NET-124%")
            | NetworkDevice.standard_id.like("NET-125%") | NetworkDevice.standard_id.like("NET-126%")
            | NetworkDevice.standard_id.like("NET-127%")
        ).all()
        if row.standard_id != STANDARD_ID
    }
    racks = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    dump_database()
    spec = DeviceSpecProduct(
        batch="网络规格补采20261218-b152", manufacturer=item.manufacturer, series=item.series, model=item.model,
        device_category="网络", collection_result="已提取", field_count=1,
        site="Juniper", page_url=URL, collect_date="2026-12-18",
        channel_type="官网", channel_note="只抄标题正好是这一款的那一列或订货行。", remark=BASIS, pdf_filename=PDF,
    )
    db.add(spec)
    db.flush()
    if spec.id != SPEC_ID:
        raise RuntimeError(spec.id)
    db.add(DeviceSpecField(product_id=spec.id, section="外观", field_name="机箱高度", field_value=HEIGHT, sort_order=0))
    item.spec_product_id = spec.id
    item.spec_match_method = "官网文档/型号精确匹配"
    item.source_level = "A"
    item.source_url = URL
    item.evidence_file = PDF
    item.spec_summary = HEIGHT
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.spec_product_id != SPEC_ID or item.spec_summary != HEIGHT or item.rack_units is not None:
        raise RuntimeError("t1600 after")
    if item.original_price != price or item.template_id != template or item.alias != alias or item.model != MODEL:
        raise RuntimeError("untouched columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("ports")
    if fields_of(db, SPEC_ID) != (("机箱高度", HEIGHT),):
        raise RuntimeError(fields_of(db, SPEC_ID))
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD + MISS:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, snapshot in others.items():
        row = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != racks:
        raise RuntimeError("racks")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47780, True):
        raise RuntimeError("sequence moved")
    if unmapped(db) != 5694:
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
    if detail.cell(DETAIL_ROW, 2).value != STANDARD_ID or detail.cell(DETAIL_ROW, 4).value != MODEL or detail.cell(DETAIL_ROW, 5).value != "仍未找到":
        raise SystemExit("T1600明细")
    if detail.cell(DETAIL_ROW, 12).value != OLD_BASIS or detail.cell(7485, 2).value != "NET-12249" or detail.cell(7487, 2).value != "NET-12251":
        raise SystemExit("T1600邻行")
    if last_filled(params) != 9893 or params.cell(9893, 2).value != "NET-12279":
        raise SystemExit("参数尾")
    if last_filled(pending) != 576 or last_filled(third_sheet) != 714 or alias.max_row != 40:
        raise SystemExit("附表边界")
    if summary.cell(384, 1).value is None or not str(summary.cell(384, 1).value).startswith(OLD_SUMMARY):
        raise SystemExit("汇总")
    kept_detail = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in (7469, 7485, 7487, 7518)
    }
    old_summary = str(summary.cell(384, 1).value)
    values = [
        "网络", STANDARD_ID, BRAND, MODEL, "完全匹配", MODEL, None,
        URL, PDF, 1, HEIGHT, BASIS, "高", "官网", "Juniper", None,
    ]
    for col, value in enumerate(values, 1):
        _put(detail, DETAIL_ROW, col, value)
    for col, value in enumerate(["网络", STANDARD_ID, BRAND, MODEL, "完全匹配", "外观", "机箱高度", HEIGHT], 1):
        _put(params, 9894, col, value)
    summary.cell(384, 1).value = old_summary.replace(OLD_SUMMARY, NEW_SUMMARY, 1)
    summary.cell(384, 1).font = FONT
    summary.cell(384, 1).alignment = WRAP
    for index, old in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(index)
    if [detail.cell(index, 2).value for index in range(2, 7519)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or detail.cell(DETAIL_ROW, 9).value != PDF or detail.cell(DETAIL_ROW, 10).value != 1 or detail.cell(DETAIL_ROW, 11).value != HEIGHT:
        raise SystemExit("改后T1600")
    if last_filled(params) != 9894 or params.cell(9894, 2).value != STANDARD_ID or params.cell(9894, 8).value != HEIGHT:
        raise SystemExit("参数未补")
    if last_filled(pending) != 576 or last_filled(third_sheet) != 714 or alias.max_row != 40:
        raise SystemExit("附表被改")
    if not str(summary.cell(384, 1).value).startswith(NEW_SUMMARY):
        raise SystemExit("汇总未改")
    params.auto_filter.ref = "A1:H9894"
    wb.save(EXCEL)
    print("excel", DETAIL_ROW, 9894)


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
    print("updated", SPEC_ID)


if __name__ == "__main__":
    main()

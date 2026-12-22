"""YTP04 规格 47792 补上漏写的固定口。不改号，不补后面的规格。"""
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
STANDARD_ID = "NET-13133"
MODEL = "YTP04"
BRAND = "广州邮通/gzyoutong"
DETAIL_ROW = 7767
PARAM_ROW = 9905
SPEC_ID = 47792
OLD_PORTS = "4个E1接口"
NEW_PORTS = "4个E1接口、1个公务话机接口、1个RS232异步数据接口"
POWER = "≤ 10W"
OLD_SUMMARY = "4个E1接口，功耗 ≤ 10W"
NEW_SUMMARY = "4个E1接口、1个公务话机接口、1个RS232异步数据接口，功耗 ≤ 10W"
OLD_BASIS = (
    "广州邮通产品页产品型号正好是YTP04，技术参数写了接口数据：4个E1接口，功耗≤10W。"
    "管理接口不是固定口。公务话机接口和RS232在规格表里没有单独写出固定口数，没有另写。"
    "页面没有写U或RU，没有补机架高度。空的rack_units没有补。没有并进YTP04E。"
    "中关村打开的是广州邮通YTP04，标题不是库内整串，没有采用。"
)
BASIS = (
    "广州邮通产品页产品型号正好是YTP04。产品特点写了提供4E1数字口，提供1个公务话机接口，"
    "提供1个RS232异步数据接口，提供1个管理接口。技术参数写了接口数据：4个E1接口，功耗：≤ 10W。"
    "外形尺寸写了19英寸标准机箱和44mm，没有写U或RU。管理接口不是固定口。"
    "端口写成4个E1接口、1个公务话机接口、1个RS232异步数据接口，功耗仍写≤ 10W。"
    "空的rack_units没有补，也没有从44mm换算成1U。没有并进YTP04E。"
    "中关村标题是广州邮通YTP04，不是库内整串，没有改用中关村数字，也没有按中关村写1U。"
)
KEEP = {
    47770: ("T4000", (("机箱高度", "approximately 21.4 U"),)),
    47780: ("T1600", (("机箱高度", "approximately 21.4 U"),)),
    47781: ("ZXWE C510", (("机箱高度", "1U"),)),
    47782: ("S10600X-12-G", (("机箱高度", "18RU"),)),
    47783: ("S6600X-26C-SI", (("端口", "24个1/2.5/10GE SFP Plus端口"),)),
    47784: ("7750 SR-7", (("机箱高度", "8RU"),)),
    47785: ("MX5-T-AC", (("机箱高度", "approximately 2 U"),)),
    47786: ("RC953E-GESTM1", (("端口", "1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)"),)),
    47787: ("NPort 5650-8-DT-T", (("端口", "2个10/100BaseT(X) Ports，8个RS-232/422/485串口"),)),
    47789: ("CE3000-32F-EI", (("端口", "24个100/1000Base-X SFP口，4个SFP+口"),)),
    47790: ("S5048F-ON", (("端口", "forty-eight 25GbE SFP28 ports and six ports of 100GbE"), ("机箱高度", "1RU"))),
}
GAPS = (
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791,
)
STILL_PENDING = ("NET-13131",)
STAY_MISS = ("NET-13132", "NET-13134")
SUMMARY_LINE = "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 48，待核 1，并入别名 0。"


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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47792, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5684:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47792:
        raise RuntimeError("max")
    product = db.get(DeviceSpecProduct, SPEC_ID)
    if product is None or product.model != MODEL or fields_of(db, SPEC_ID) != (("端口", OLD_PORTS), ("功耗", POWER)):
        raise RuntimeError("47792")
    for spec_id, snapshot in KEEP.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.model != MODEL or item.manufacturer != BRAND or item.spec_product_id != SPEC_ID or item.is_archived:
        raise RuntimeError(STANDARD_ID)
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None:
        raise RuntimeError("ytp04 columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("ports")
    price, template, alias = item.original_price, item.template_id, item.alias
    skip = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-13111").one()
    if skip.spec_product_id != 44919 or skip.rack_units is not None:
        raise RuntimeError("BY-8P")
    for standard_id in STILL_PENDING + STAY_MISS:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    mapped = {
        row.standard_id: (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id)
        for row in db.query(NetworkDevice).filter(
            NetworkDevice.standard_id >= "NET-13084",
            NetworkDevice.standard_id <= "NET-13134",
            NetworkDevice.standard_id != STANDARD_ID,
        ).all()
    }
    racks = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    dump_database()
    port_field = db.query(DeviceSpecField).filter(
        DeviceSpecField.product_id == SPEC_ID, DeviceSpecField.field_name == "端口",
    ).one()
    port_field.field_value = NEW_PORTS
    item.spec_summary = NEW_SUMMARY
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    if fields_of(db, SPEC_ID) != (("端口", NEW_PORTS), ("功耗", POWER)):
        raise RuntimeError("fields")
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.spec_product_id != SPEC_ID or item.spec_summary != NEW_SUMMARY or item.rack_units is not None:
        raise RuntimeError("updated")
    if item.original_price != price or item.template_id != template or item.alias != alias or item.model != MODEL:
        raise RuntimeError("untouched columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
        raise RuntimeError("ports")
    for spec_id, snapshot in KEEP.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if db.get(DeviceSpecProduct, 47793) is not None:
        raise RuntimeError(47793)
    for standard_id, snapshot in mapped.items():
        row = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != racks:
        raise RuntimeError("racks")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47792, True):
        raise RuntimeError("sequence moved")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47792:
        raise RuntimeError("max moved")
    if unmapped(db) != 5684:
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
    if detail.cell(DETAIL_ROW, 12).value != OLD_BASIS or detail.cell(7766, 2).value != "NET-13132" or detail.cell(7768, 2).value != "NET-13134":
        raise SystemExit("邻行")
    if [detail.cell(index, 2).value for index in range(2, 7769)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if params.cell(PARAM_ROW, 2).value != STANDARD_ID or params.cell(PARAM_ROW, 8).value != OLD_PORTS:
        raise SystemExit("参数")
    if params.cell(9906, 2).value != STANDARD_ID or params.cell(9906, 8).value != POWER:
        raise SystemExit("功耗")
    if last_filled(params) != 9906 or last_filled(pending) != 604 or pending.cell(604, 2).value != "NET-13131":
        raise SystemExit("附表边界")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("三方")
    if summary.cell(summary.max_row, 1).value is None or not str(summary.cell(summary.max_row, 1).value).startswith(SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in (7718, 7765, 7766, 7768)
    }
    pending_kept = [pending.cell(604, col).value for col in range(1, 7)]
    _put(detail, DETAIL_ROW, 10, 2)
    _put(detail, DETAIL_ROW, 11, NEW_SUMMARY)
    _put(detail, DETAIL_ROW, 12, BASIS)
    _put(params, PARAM_ROW, 8, NEW_PORTS)
    for index, snapshot in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != snapshot:
            raise SystemExit(index)
    if [pending.cell(604, col).value for col in range(1, 7)] != pending_kept:
        raise SystemExit("待核被改")
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or detail.cell(DETAIL_ROW, 10).value != 2 or detail.cell(DETAIL_ROW, 11).value != NEW_SUMMARY:
        raise SystemExit("改后明细")
    if [detail.cell(index, 2).value for index in range(2, 7769)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if params.cell(9905, 8).value != NEW_PORTS or params.cell(9906, 8).value != POWER or params.cell(9907, 2).value:
        raise SystemExit("参数改后")
    if last_filled(params) != 9906 or last_filled(pending) != 604:
        raise SystemExit("改后边界")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("附表被改")
    if not str(summary.cell(summary.max_row, 1).value).startswith(SUMMARY_LINE):
        raise SystemExit("汇总被改")
    counts = {}
    for index in range(7719, 7769):
        counts[detail.cell(index, 5).value] = counts.get(detail.cell(index, 5).value, 0) + 1
    if counts != {"仍未找到": 48, "待核": 1, "完全匹配": 1}:
        raise SystemExit(counts)
    wb.save(EXCEL)
    print("excel", DETAIL_ROW, PARAM_ROW)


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

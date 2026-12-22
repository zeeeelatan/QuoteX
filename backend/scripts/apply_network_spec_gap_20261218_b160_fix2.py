"""再打回后只给 47799 补上整机最大供电功率 370W。不改号，不改 47798。"""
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
STANDARD_ID = "NET-13384"
MODEL = "DS-3E2752P-H"
BRAND = "海康威视/HIKVISION"
SPEC_ID = 47799
DETAIL_ROW = 7885
OLD_FIELDS = (
    ("端口", "48个10/100/1000Base-T以太网端口（POE+），4个10G/1G BASE-X SFP+万兆光口"),
    ("功耗", "≤467W"),
    ("机箱高度", "1U"),
)
NEW_FIELDS = OLD_FIELDS + (("整机最大供电功率", "370W"),)
OLD_SUMMARY = "48个10/100/1000Base-T以太网端口（POE+），4个10G/1G BASE-X SFP+万兆光口，功耗 ≤467W，机箱高度 1U"
NEW_SUMMARY = "48个10/100/1000Base-T以太网端口（POE+），4个10G/1G BASE-X SFP+万兆光口，功耗 ≤467W，整机最大供电功率 370W，机箱高度 1U"
OLD_BASIS = (
    "海康合作伙伴页型号正好是DS-3E2752P-H。页面数据已经写出端口、整机功耗和安装方式，"
    "登录后查看更多不能把这一条记成仍未找到。端口写成48个10/100/1000Base-T以太网端口（POE+），"
    "4个10G/1G BASE-X SFP+万兆光口。整机功耗写成≤467W。端口最大供电功率30W是单端口供电，没有写成整机功耗。"
    "整机最大供电功率370W是PoE供电功率，没有另写成整机功耗。安装方式写了机架式（1U高，19英寸宽），机箱高度写成1U。"
    "尺寸440×43.6×400mm和同页1U对得上。彩页标题是DS-3E2752P-H(彩页-SM)，标题本身不是库内整串；"
    "彩页要登录认证，没有打开正文。空的rack_units没有补。"
)
BASIS = (
    "海康合作伙伴页型号正好是DS-3E2752P-H。页面数据已经写出端口、整机功耗、整机最大供电功率和安装方式。"
    "端口写成48个10/100/1000Base-T以太网端口（POE+），4个10G/1G BASE-X SFP+万兆光口。"
    "整机功耗写成≤467W。PoE和整机功耗是两行，整机最大供电功率写成370W。"
    "端口最大供电功率30W是单端口供电，没有写入。安装方式写了机架式（1U高，19英寸宽），机箱高度写成1U。"
    "尺寸440×43.6×400mm和同页1U对得上。彩页标题是DS-3E2752P-H(彩页-SM)，标题本身不是库内整串；"
    "彩页要登录认证，没有打开正文。空的rack_units没有补。"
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
    47792: ("YTP04", (("端口", "4个E1接口、1个公务话机接口、1个RS232异步数据接口"), ("功耗", "≤ 10W"))),
    47793: ("CloudEngine 12804S", (("机箱高度", "8U"),)),
    47794: ("CloudEngine 12808S", (("机箱高度", "16U"),)),
    47795: ("CloudEngine 12804", (("机箱高度", "11U"),)),
    47796: ("CloudEngine 12808", (("机箱高度", "17U"),)),
    47797: ("CloudEngine 12816", (("机箱高度", "36U"),)),
    47798: ("DS-3E3552-H", (("端口", "48个10/100/1000Base-T自适应以太网端口，4个千兆SFP口"), ("功耗", "AC MIX：18W MAX：44W"), ("机箱高度", "1U"))),
}
GAPS = (
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791,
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


def snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.manufacturer,
    )


def apply(db: Session) -> None:
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47799, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5677:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47799:
        raise RuntimeError("max")
    product = db.get(DeviceSpecProduct, SPEC_ID)
    if product is None or product.model != MODEL or product.field_count != 3 or fields_of(db, SPEC_ID) != OLD_FIELDS:
        raise RuntimeError(SPEC_ID)
    for spec_id, (model, fields) in KEEP.items():
        kept = db.get(DeviceSpecProduct, spec_id)
        if kept is None or kept.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.model != MODEL or item.manufacturer != BRAND or item.spec_product_id != SPEC_ID or item.is_archived:
        raise RuntimeError(STANDARD_ID)
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None:
        raise RuntimeError("summary")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("ports")
    before = {row.standard_id: snapshot(row) for row in db.query(NetworkDevice).all()}
    racks = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    price, template, alias = item.original_price, item.template_id, item.alias
    dump_database()
    db.add(DeviceSpecField(
        product_id=SPEC_ID, section="电源", field_name="整机最大供电功率", field_value="370W", sort_order=3,
    ))
    product.field_count = 4
    product.remark = BASIS
    item.spec_summary = NEW_SUMMARY
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    if fields_of(db, SPEC_ID) != NEW_FIELDS:
        raise RuntimeError("fields")
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.spec_product_id != SPEC_ID or item.spec_summary != NEW_SUMMARY or item.rack_units is not None:
        raise RuntimeError("updated")
    if item.original_price != price or item.template_id != template or item.alias != alias or item.model != MODEL:
        raise RuntimeError("untouched columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
        raise RuntimeError("ports")
    for standard_id, old in before.items():
        if standard_id == STANDARD_ID:
            continue
        if snapshot(db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()) != old:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != racks:
        raise RuntimeError("racks")
    for spec_id, (model, fields) in KEEP.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != (model, fields):
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if db.get(DeviceSpecProduct, 47800) is not None:
        raise RuntimeError(47800)
    if unmapped(db) != 5677:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47799, True):
        raise RuntimeError("sequence moved")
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
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or detail.cell(DETAIL_ROW, 10).value != 3:
        raise SystemExit("明细内容")
    if detail.cell(DETAIL_ROW, 11).value != OLD_SUMMARY or detail.cell(DETAIL_ROW, 12).value != OLD_BASIS:
        raise SystemExit("原摘要")
    if detail.cell(7883, 2).value != "NET-13382" or detail.cell(7884, 2).value != "NET-13383":
        raise SystemExit("邻行")
    if [detail.cell(index, 2).value for index in range(2, 7919)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if last_filled(params) != 9917 or params.cell(9917, 2).value != STANDARD_ID or params.cell(9917, 8).value != "1U":
        raise SystemExit("参数")
    if last_filled(pending) != 608 or last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("附表边界")
    kept = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in (7883, 7884, 7886)
    }
    params_kept = [params.cell(index, col).value for index in range(9915, 9918) for col in range(1, 9)]
    _put(detail, DETAIL_ROW, 10, 4)
    _put(detail, DETAIL_ROW, 11, NEW_SUMMARY)
    _put(detail, DETAIL_ROW, 12, BASIS)
    for col, cell in enumerate(["网络", STANDARD_ID, BRAND, MODEL, "完全匹配", "电源", "整机最大供电功率", "370W"], 1):
        _put(params, 9918, col, cell)
    for index, old in kept.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(index)
    if [params.cell(index, col).value for index in range(9915, 9918) for col in range(1, 9)] != params_kept:
        raise SystemExit("原参数被改")
    if detail.cell(DETAIL_ROW, 10).value != 4 or detail.cell(DETAIL_ROW, 11).value != NEW_SUMMARY:
        raise SystemExit("改后明细")
    if [detail.cell(index, 2).value for index in range(2, 7919)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if last_filled(params) != 9918 or params.cell(9918, 7).value != "整机最大供电功率" or params.cell(9918, 8).value != "370W":
        raise SystemExit("参数改后")
    if last_filled(pending) != 608 or last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("附表被改")
    counts = {}
    for index in range(7869, 7919):
        counts[detail.cell(index, 5).value] = counts.get(detail.cell(index, 5).value, 0) + 1
    if counts != {"仍未找到": 44, "待核": 4, "完全匹配": 2}:
        raise SystemExit(counts)
    params.auto_filter.ref = "A1:H9918"
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条再改完后：完全匹配 2，系列级参数 0，三方 0，仍未找到 44，待核 4，并入别名 0。只给 NET-13384 补上整机最大供电功率 370W。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("excel", DETAIL_ROW, 9918)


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

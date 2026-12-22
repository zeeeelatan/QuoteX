"""把 H3C S9900E 系列页上的交换容量、包转发率和槽位补进已有规格 44720、44721。不新建规格号，不改 S9900E。"""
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
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Core_Switch/S10500/S9900E/"
KEEP_FIELDS = {
    44720: (
        ("型号规格", "框式；8U"),
        ("证据文件", "A/NET-10798_S9900E_HD_ch2_6W100_20261127.html"),
        ("页面地址", "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/Catalog/S9900/S9900E/"),
        ("尺寸 / 高（H）", "353mm（8RU）"),
        ("尺寸 / 宽（W）", "440mm"),
        ("尺寸 / 深（D）", "660mm"),
    ),
    44721: (
        ("型号规格", "框式；14U"),
        ("证据文件", "A/NET-10798_S9900E_HD_ch2_6W100_20261127.html"),
        ("页面地址", "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/Catalog/S9900/S9900E/"),
        ("尺寸 / 高（H）", "620mm（14RU）"),
        ("尺寸 / 宽（W）", "440mm"),
        ("尺寸 / 深（D）", "660mm"),
    ),
}
ADDS = {
    44720: [
        ("性能", "交换容量", "31.1Tbps/153.6 Tbps"),
        ("性能", "包转发率", "5760Mpps/36000 Mpps"),
        ("机箱", "主控板槽位", "2"),
        ("机箱", "业务板槽位", "6"),
        ("机箱", "交换网板槽位", "3"),
    ],
    44721: [
        ("性能", "交换容量", "65.7Tbps/256 Tbps"),
        ("性能", "包转发率", "8400Mpps/72000 Mpps"),
        ("机箱", "主控板槽位", "2"),
        ("机箱", "业务板槽位", "10"),
        ("机箱", "交换网板槽位", "3"),
    ],
}
DEVICES = {
    "NET-10797": ("S9900E", None, None),
    "NET-10798": ("S9906E", 44720, 8),
    "NET-10799": ("S9910E", 44721, 14),
}
SERIES_BASIS = (
    "产品规格表头是S9906E和S9910E，不是整串S9900E。页面标题是H3C S9900E系列以太网核心交换机，S9900E是系列名，不是一款整机。"
    "没有把已有规格的S9906E或S9910E口数和机架高度写成系列口，也没有并进S9900。这次没有给S9900E写规格。"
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


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason, item.manufacturer,
    )


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def rack_eq(actual, expected) -> bool:
    if expected is None:
        return actual is None
    return actual is not None and float(actual) == float(expected)


def apply(db: Session) -> None:
    seq_before = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    max_before = db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0]
    for spec_id, fields in KEEP_FIELDS.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.field_count != 6 or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
        if product.model != ("S9906E" if spec_id == 44720 else "S9910E"):
            raise RuntimeError(product.model)
    series = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.model == "S9900E", DeviceSpecProduct.device_category == "网络").all()
    if any(item.field_count for item in series):
        raise RuntimeError("S9900E spec")
    snapshots = {}
    for standard_id, (model, spec_id, rack) in DEVICES.items():
        item = one(db, standard_id)
        if item.model != model or item.manufacturer != "新华三/H3C" or item.spec_product_id != spec_id or not rack_eq(item.rack_units, rack):
            raise RuntimeError((standard_id, item.model, item.spec_product_id, item.rack_units))
        if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
            raise RuntimeError(standard_id)
        snapshots[standard_id] = device_snapshot(item)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    dump_database()
    for spec_id, adds in ADDS.items():
        product = db.get(DeviceSpecProduct, spec_id)
        start = 6
        for offset, (section, name, value) in enumerate(adds):
            db.add(DeviceSpecField(product_id=spec_id, section=section, field_name=name, field_value=value, sort_order=start + offset))
        product.field_count = 11
    db.flush()
    for spec_id, old in KEEP_FIELDS.items():
        now = fields_of(db, spec_id)
        if now[:6] != old or now[6:] != tuple((name, value) for _, name, value in ADDS[spec_id]):
            raise RuntimeError((spec_id, now))
        if db.get(DeviceSpecProduct, spec_id).field_count != 11:
            raise RuntimeError(spec_id)
    for standard_id, snapshot in before.items():
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    if one(db, "NET-10797").spec_product_id is not None:
        raise RuntimeError("S9900E mapped")
    seq_after = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if seq_after != seq_before:
        raise RuntimeError(("sequence", seq_before, seq_after))
    if db.query(DeviceSpecProduct.id).filter(DeviceSpecProduct.id > max_before).first() is not None:
        raise RuntimeError("new spec")
    db.commit()
    print("kept", snapshots["NET-10797"][2], snapshots["NET-10798"][10], snapshots["NET-10799"][10])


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
    detail, params, summary = wb["明细"], wb["参数明细"], wb["汇总"]
    if detail.cell(6776, 2).value != "NET-10797" or detail.cell(6776, 4).value != "S9900E" or detail.cell(6776, 5).value != "仍未找到":
        raise SystemExit("明细 6776 不对")
    if last_filled(params) != 9930 or params.cell(9930, 2).value != "NET-14003":
        raise SystemExit(f"参数明细边界不对 {last_filled(params)}")
    existing = {params.cell(row, 2).value for row in range(2, 9931)}
    if "NET-10798" in existing or "NET-10799" in existing:
        raise SystemExit("参数明细已有这两条")
    kept_6776 = [detail.cell(6776, col).value for col in range(1, 17)]
    _put(detail, 6776, 12, SERIES_BASIS)
    _put(detail, 6776, 16, SERIES_BASIS)
    after = [detail.cell(6776, col).value for col in range(1, 17)]
    if after[0:11] != kept_6776[0:11] or after[12:15] != kept_6776[12:15] or after[4] != "仍未找到":
        raise SystemExit("6776 其他列被改")
    param_row = 9930
    rows = [
        ("NET-10798", "S9906E", ADDS[44720]),
        ("NET-10799", "S9910E", ADDS[44721]),
    ]
    for standard_id, model, adds in rows:
        for section, name, value in adds:
            param_row += 1
            for col, cell in enumerate(["网络", standard_id, "新华三/H3C", model, "补写已有规格", section, name, value], 1):
                _put(params, param_row, col, cell)
    if last_filled(params) != 9940 or params.cell(9931, 2).value != "NET-10798" or params.cell(9940, 2).value != "NET-10799":
        raise SystemExit("参数明细追加不对")
    params.auto_filter.ref = "A1:H9940"
    if "补写" in wb.sheetnames:
        raise SystemExit("补写页已存在")
    sheet = wb.create_sheet("补写")
    headers = ["设备库", "standard_id", "品牌", "原型号", "规格号", "规格来源链接", "补写字段", "判定依据"]
    for col, value in enumerate(headers, 1):
        _put(sheet, 1, col, value)
    notes = [
        ("NET-10798", "S9906E", 44720, "交换容量 31.1Tbps/153.6 Tbps；包转发率 5760Mpps/36000 Mpps；主控板槽位 2；业务板槽位 6；交换网板槽位 3",
         "重新打开系列页，只抄规格表列名正好是S9906E的那一列。交换网板槽位数3写在两列共用的一格。已有框式、8U和尺寸没有改。rack_units仍是8。没有新建规格号。"),
        ("NET-10799", "S9910E", 44721, "交换容量 65.7Tbps/256 Tbps；包转发率 8400Mpps/72000 Mpps；主控板槽位 2；业务板槽位 10；交换网板槽位 3",
         "重新打开系列页，只抄规格表列名正好是S9910E的那一列。交换网板槽位数3写在两列共用的一格。已有框式、14U和尺寸没有改。rack_units仍是14。没有新建规格号。"),
        ("NET-10797", "S9900E", None, None,
         "页面标题是系列名。明细第6776行保持仍未找到。没有给S9900E写规格。"),
    ]
    for index, (standard_id, model, spec_id, fields, basis) in enumerate(notes, 2):
        for col, value in enumerate(["网络", standard_id, "新华三/H3C", model, spec_id, URL, fields, basis], 1):
            _put(sheet, index, col, value)
    cell = summary.cell(summary.max_row + 2, 1, "补写 S9906E 规格 44720 和 S9910E 规格 44721：各补交换容量、包转发率、主控板槽位、业务板槽位、交换网板槽位。S9900E 仍无规格。没有新建规格号。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("excel updated")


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

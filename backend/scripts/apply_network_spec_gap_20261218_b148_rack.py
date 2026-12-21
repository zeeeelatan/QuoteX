"""NET-11697 DGS-1224T 彩页写了 1U，规格 47657 补机箱高度。口数和功耗不改，空的 rack_units 不补。"""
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
SPEC_ID = 47657
STANDARD_ID = "NET-11697"
MODEL = "DGS-1224T"
DETAIL_ROW = 7279
PARAM_AFTER = 9746
OLD_SUMMARY = "24 10/100/1000BASE-T，2 combo SFP，功耗31.2W"
NEW_SUMMARY = "24 10/100/1000BASE-T，2 combo SFP，功耗31.2W，1U"
OLD_BASIS = (
    "友讯彩页规格表表头正好是DGS-1224T。Ports写24 10/100/1000BASE-T，Combo Ports写2 (SFP)，"
    "Power Consumption写31.2W。英国彩页同一栏写24 10/100/1000BASE-T ports, 2 combo SFP slots，"
    "Power Consumption DGS-1224T: 31.2W。Combo没有另算成额外固定口。手册写24 Port 10/100/1000BaseT "
    "with 2 Combo SFP Smart Switch，没有另写冲突功耗。页面没有写U或RU，没有补机架高度。"
    "没有并进DGS-1216T，也没有抄已有规格的DGS-1210或DGS-1248T。"
)
NEW_BASIS = (
    "友讯彩页规格表表头正好是DGS-1224T。Ports写24 10/100/1000BASE-T，Combo Ports写2 (SFP)，"
    "Power Consumption写31.2W。英国彩页同一栏写24 10/100/1000BASE-T ports, 2 combo SFP slots，"
    "Power Consumption DGS-1224T: 31.2W。Combo没有另算成额外固定口。手册写24 Port 10/100/1000BaseT "
    "with 2 Combo SFP Smart Switch，没有另写冲突功耗。这一列Size写19-inch standard rackmounting width, "
    "1U height。页面写了1U，只放进规格正文，空的rack_units不补。"
    "没有并进DGS-1216T，也没有抄已有规格的DGS-1210或DGS-1248T。"
)
OLD_FIELDS = (("端口", "24 10/100/1000BASE-T，2 combo SFP"), ("设备功耗", "31.2W"))
NEW_FIELDS = OLD_FIELDS + (("机箱高度", "1U"),)
KEEP = (
    tuple(range(47615, 47633))
    + (47633, 47634) + tuple(range(47637, 47649)) + (47650, 47651, 47653)
    + (47654, 47655, 47656) + tuple(range(47658, 47670))
    + (47355,)
)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565, 47635, 47636, 47649, 47652)
HELD = (
    "NET-11605", "NET-11610", "NET-11611", "NET-11618", "NET-11625", "NET-11626",
    "NET-11627", "NET-11629", "NET-11630", "NET-11632", "NET-11633", "NET-11634",
    "NET-11635", "NET-11637", "NET-11639", "NET-11640", "NET-11642", "NET-11647",
    "NET-11648", "NET-11649", "NET-11651", "NET-11652", "NET-11657", "NET-11658",
    "NET-11662", "NET-11665", "NET-11670", "NET-11671", "NET-11673",
    "NET-11674", "NET-11676", "NET-11678", "NET-11684", "NET-11685", "NET-11689",
    "NET-11696", "NET-11703", "NET-11704", "NET-11705", "NET-11707", "NET-11709",
    "NET-11713", "NET-11714", "NET-11716", "NET-11717", "NET-11718", "NET-11719",
    "NET-11720", "NET-11728", "NET-11729", "NET-11731", "NET-11741", "NET-11744",
    "NET-11745", "NET-11746",
)
SKIP = {
    "NET-11675": 41141, "NET-11679": 41422, "NET-11682": 41377, "NET-11683": 41278,
    "NET-11686": 41223, "NET-11687": 41219, "NET-11688": 41185, "NET-11690": 41186,
    "NET-11691": 41187, "NET-11692": 41151, "NET-11693": 41145, "NET-11694": 40013,
    "NET-11695": 40780, "NET-11698": 40150, "NET-11699": 39205, "NET-11700": 40675,
    "NET-11701": 38999, "NET-11702": 40396, "NET-11708": 40402, "NET-11711": 39207,
    "NET-11712": 39424, "NET-11715": 38507, "NET-11738": 44877,
}
SKIP_RACK = {
    "NET-11675": 1.0, "NET-11683": 1.0, "NET-11687": 1.0,
    "NET-11711": 1.0, "NET-11712": 1.0, "NET-11715": 1.0,
}
SUMMARY = "这 50 条：完全匹配 12，系列级参数 0，三方 4，仍未找到 8，待核 26，并入别名 0。"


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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47669, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5805:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47669:
        raise RuntimeError("max")
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    if kept[47653][0] != "DGS-1024T(绿色交换机)" or kept[47654][0] != "DGS-1026TPL-CN" or kept[47669][0] != "DI-634M":
        raise RuntimeError("neighbors")
    product = db.get(DeviceSpecProduct, SPEC_ID)
    if product is None or product.model != MODEL or product.field_count != 2 or product.remark != OLD_BASIS:
        raise RuntimeError("47657")
    if product.pdf_filename != "network/dlink-dgs-1224t.pdf":
        raise RuntimeError("pdf")
    if fields_of(db, SPEC_ID) != OLD_FIELDS:
        raise RuntimeError(fields_of(db, SPEC_ID))
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.model != MODEL or item.manufacturer != "友讯/D-Link" or item.spec_product_id != SPEC_ID:
        raise RuntimeError(STANDARD_ID)
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None or item.alias:
        raise RuntimeError("device columns")
    price, template = item.original_price, item.template_id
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
    for standard_id, spec_id in SKIP.items():
        skip = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if skip.spec_product_id != spec_id or skip.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError(standard_id)
    dump_database()
    db.add(DeviceSpecField(product_id=SPEC_ID, section="外观", field_name="机箱高度", field_value="1U", sort_order=2))
    product.field_count = 3
    product.remark = NEW_BASIS
    item.spec_summary = NEW_SUMMARY
    db.flush()
    if fields_of(db, SPEC_ID) != NEW_FIELDS or product.field_count != 3 or product.remark != NEW_BASIS:
        raise RuntimeError("updated")
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.spec_summary != NEW_SUMMARY or item.rack_units is not None or item.spec_product_id != SPEC_ID:
        raise RuntimeError("device after")
    if item.original_price != price or item.template_id != template or item.alias or item.model != MODEL:
        raise RuntimeError("untouched columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("ports")
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, spec_id in SKIP.items():
        skip = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if skip.spec_product_id != spec_id or skip.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError(standard_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47669, True):
        raise RuntimeError("sequence moved")
    if unmapped(db) != 5805:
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
    hits = [index for index in range(2, 7319) if detail.cell(index, 2).value == STANDARD_ID]
    if hits != [DETAIL_ROW]:
        raise SystemExit(hits)
    if detail.cell(DETAIL_ROW, 4).value != MODEL or detail.cell(DETAIL_ROW, 5).value != "完全匹配":
        raise SystemExit("明细判定")
    if detail.cell(DETAIL_ROW, 10).value != 2 or detail.cell(DETAIL_ROW, 11).value != OLD_SUMMARY:
        raise SystemExit("明细摘要")
    if detail.cell(DETAIL_ROW, 12).value != OLD_BASIS:
        raise SystemExit("明细依据")
    if params.cell(9745, 2).value != STANDARD_ID or params.cell(9746, 2).value != STANDARD_ID:
        raise SystemExit("参数行")
    if params.cell(9745, 8).value != OLD_FIELDS[0][1] or params.cell(9746, 8).value != OLD_FIELDS[1][1]:
        raise SystemExit("参数值")
    if params.cell(9744, 2).value != "NET-11681" or params.cell(9747, 2).value != "NET-11706":
        raise SystemExit("参数相邻")
    if last_filled(params) != 9761 or last_filled(pending) != 541 or last_filled(third_sheet) != 703 or alias.max_row != 40:
        raise SystemExit("附表边界")
    if summary.cell(376, 1).value is None or not str(summary.cell(376, 1).value).startswith(SUMMARY):
        raise SystemExit("汇总")
    kept_detail = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in (7268, 7278, 7280, 7318)
    }
    _put(detail, DETAIL_ROW, 10, 3)
    _put(detail, DETAIL_ROW, 11, NEW_SUMMARY)
    _put(detail, DETAIL_ROW, 12, NEW_BASIS)
    params.insert_rows(PARAM_AFTER + 1)
    for col, value in enumerate(["网络", STANDARD_ID, "友讯/D-Link", MODEL, "完全匹配", "外观", "机箱高度", "1U"], 1):
        _put(params, PARAM_AFTER + 1, col, value)
    for index, old in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(index)
    if [detail.cell(index, 2).value for index in range(2, 7319)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or detail.cell(DETAIL_ROW, 10).value != 3:
        raise SystemExit("改后明细")
    if detail.cell(DETAIL_ROW, 11).value != NEW_SUMMARY or detail.cell(DETAIL_ROW, 12).value != NEW_BASIS:
        raise SystemExit("改后摘要")
    if params.cell(9745, 8).value != OLD_FIELDS[0][1] or params.cell(9746, 8).value != OLD_FIELDS[1][1]:
        raise SystemExit("原参数被改")
    if params.cell(9747, 2).value != STANDARD_ID or params.cell(9747, 7).value != "机箱高度" or params.cell(9747, 8).value != "1U":
        raise SystemExit("新参数")
    if params.cell(9748, 2).value != "NET-11706" or last_filled(params) != 9762 or params.cell(9762, 2).value != "NET-11743":
        raise SystemExit(f"参数尾 {last_filled(params)}")
    if last_filled(pending) != 541 or pending.cell(541, 2).value != "NET-11746":
        raise SystemExit("待核被改")
    if last_filled(third_sheet) != 703 or third_sheet.cell(703, 2).value != "NET-11740" or alias.max_row != 40:
        raise SystemExit("附表被改")
    if not str(summary.cell(376, 1).value).startswith(SUMMARY):
        raise SystemExit("汇总被改")
    detail.auto_filter.ref = "A1:P7318"
    params.auto_filter.ref = "A1:H9762"
    pending.auto_filter.ref = "A1:F541"
    third_sheet.auto_filter.ref = "A1:H703"
    wb.save(EXCEL)
    print("excel", DETAIL_ROW, 9762)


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

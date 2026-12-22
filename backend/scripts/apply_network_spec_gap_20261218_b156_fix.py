"""四条可变范围口数改成待核。删掉规格 47791，这个号留空。"""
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
BRAND = "恒捷通信/HengJie"
SPEC_ID = 47791
A2030_ID = "NET-13029"
A2030_MODEL = "HJ-A2030"
A2030_ROW = 7684
PARAM_ROW = 9905
A2030_URL = "https://www.zjhjtx.com/products_detail_1/18.html"
OLD_SUMMARY = "机箱高度 3U"
OLD_A2030_BASIS = (
    "恒捷产品页标题正好是HJ-A2030，功能特点写了19英寸3U铝型材机箱。官网手册标题正好是HJ-A2030，也写了19英寸3U铝型材机箱。"
    "电话1～128、以太网1～2、E1 1～128是可变范围，没有写成固定口数。16个通用业务插槽不是固定口。网管是选配，不是固定口。"
    "机箱高度只放进规格正文，空的rack_units没有补。"
)
CHANGES = (
    {
        "standard_id": "NET-13029",
        "model": "HJ-A2030",
        "row": 7684,
        "old": "完全匹配",
        "url": A2030_URL,
        "basis": (
            "恒捷产品页标题正好是HJ-A2030，表里写了电话1～128、以太网1～2(带宽100M)、E1 1～128，特点写了19英寸3U铝型材机箱。"
            "官网手册标题正好是HJ-A2030，也写了19英寸3U，电话、以太网、E1同样是可变范围。"
            "口数是可变范围，整条待核。没有只写机箱高度。16个通用业务插槽不是固定口。网管是选配，不是固定口。"
            "空的rack_units没有补。"
        ),
    },
    {
        "standard_id": "NET-13041",
        "model": "HJ-GAN117",
        "row": 7696,
        "old": "仍未找到",
        "url": "https://www.zjhjtx.com/products_detail_1/66.html",
        "basis": (
            "恒捷产品页标题是HJ-GAN117野战光端机，不是库内整串，没有采用产品页上的4路以太网、2路E1。"
            "官网手册标题正好是HJ-GAN117，以太网1～4、视频1～2、电话1～16、音频1～2都是可变范围，E1写了1～2路，没有写U或RU。"
            "口数是可变范围，整条待核。没有并进HJ-GAN。"
        ),
    },
    {
        "standard_id": "NET-13047",
        "model": "HJ-GAN-HDMI04",
        "row": 7702,
        "old": "仍未找到",
        "url": "https://www.zjhjtx.com/products_detail_1/55.html",
        "basis": (
            "恒捷产品页标题正好是HJ-GAN-HDMI04，视频1～4、电话1～12、以太网1～8、音频1～4都是可变范围，没有写U或RU。"
            "口数是可变范围，整条待核。合页手册标题是HJ-GAN-HDMI/DVI/SDI04，不是库内整串，没有拿合页数字写入。"
            "连字符没有去掉。没有并进HJ-GAN-DVI04或HJ-GAN-SDI04。"
        ),
    },
    {
        "standard_id": "NET-13049",
        "model": "HJ-GAN-SDI04",
        "row": 7704,
        "old": "仍未找到",
        "url": "https://www.zjhjtx.com/products_detail_1/61.html",
        "basis": (
            "恒捷产品页标题正好是HJ-GAN-SDI04，视频1～4、电话1～12、以太网1～8、音频1～4都是可变范围，没有写U或RU。"
            "口数是可变范围，整条待核。合页手册标题不是库内整串，没有拿合页数字写入。"
            "连字符没有去掉。没有并进HJ-GAN-DVI04或HJ-GAN-HDMI04。"
        ),
    },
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
    47635, 47636, 47649, 47652, 47788,
)
STILL_PENDING = (
    "NET-13026", "NET-13027", "NET-13028", "NET-13030", "NET-13031", "NET-13034",
    "NET-13039", "NET-13040", "NET-13042", "NET-13044", "NET-13045", "NET-13050",
)
SKIP = {
    "NET-13057": 43169, "NET-13058": 43388, "NET-13059": 43380, "NET-13060": 43294,
    "NET-13061": 43233, "NET-13062": 43292, "NET-13063": 43260, "NET-13064": 43203,
    "NET-13065": 43302, "NET-13066": 43252, "NET-13067": 43196, "NET-13068": 43189,
    "NET-13069": 43179, "NET-13070": 43171, "NET-13071": 43128, "NET-13072": 43376,
    "NET-13073": 43272, "NET-13074": 43410, "NET-13075": 43298, "NET-13076": 43251,
}
OLD_SUMMARY_LINE = "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 37，待核 12，并入别名 0。"
NEW_SUMMARY_LINE = "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 34，待核 16，并入别名 0。"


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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47791, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5684:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47791:
        raise RuntimeError("max")
    product = db.get(DeviceSpecProduct, SPEC_ID)
    if product is None or product.model != A2030_MODEL or fields_of(db, SPEC_ID) != (("机箱高度", "3U"),):
        raise RuntimeError("47791")
    for spec_id, snapshot in KEEP.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in range(47764, 47791):
        if spec_id == 47788:
            continue
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == A2030_ID).one()
    if item.model != A2030_MODEL or item.manufacturer != BRAND or item.spec_product_id != SPEC_ID or item.is_archived:
        raise RuntimeError(A2030_ID)
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None:
        raise RuntimeError("a2030 columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("ports")
    price, template, alias = item.original_price, item.template_id, item.alias
    for change in CHANGES[1:]:
        row = db.query(NetworkDevice).filter(NetworkDevice.standard_id == change["standard_id"]).one()
        if row.model != change["model"] or row.manufacturer != BRAND or row.spec_product_id or row.is_archived:
            raise RuntimeError(change["standard_id"])
        if row.rack_units is not None or row.switching_cap_gbps or row.downlink_ports or row.uplink_ports:
            raise RuntimeError(change["standard_id"])
    for standard_id in STILL_PENDING:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, spec_id in SKIP.items():
        row = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if row.spec_product_id != spec_id:
            raise RuntimeError(standard_id)
    mapped = {
        row.standard_id: (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id)
        for row in db.query(NetworkDevice).filter(
            NetworkDevice.standard_id >= "NET-13014",
            NetworkDevice.standard_id <= "NET-13083",
            NetworkDevice.standard_id != A2030_ID,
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
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == A2030_ID).one()
    if db.get(DeviceSpecProduct, SPEC_ID) is not None or fields_of(db, SPEC_ID):
        raise RuntimeError("47791 remains")
    if item.spec_product_id or item.spec_summary or item.rack_units is not None:
        raise RuntimeError("cleared")
    if item.original_price != price or item.template_id != template or item.alias != alias or item.model != A2030_MODEL:
        raise RuntimeError("untouched columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
        raise RuntimeError("ports")
    for spec_id, snapshot in KEEP.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS + (SPEC_ID,):
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in STILL_PENDING + tuple(change["standard_id"] for change in CHANGES):
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, snapshot in mapped.items():
        row = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != racks:
        raise RuntimeError("racks")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47791, True):
        raise RuntimeError("sequence moved")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47790:
        raise RuntimeError("max")
    if unmapped(db) != 5685:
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
    if detail.cell(A2030_ROW, 2).value != A2030_ID or detail.cell(A2030_ROW, 4).value != A2030_MODEL:
        raise SystemExit("明细")
    if detail.cell(A2030_ROW, 5).value != "完全匹配" or detail.cell(A2030_ROW, 11).value != OLD_SUMMARY:
        raise SystemExit("明细内容")
    if detail.cell(A2030_ROW, 12).value != OLD_A2030_BASIS or detail.cell(7683, 2).value != "NET-13028" or detail.cell(7685, 2).value != "NET-13030":
        raise SystemExit("邻行")
    for change in CHANGES:
        if detail.cell(change["row"], 2).value != change["standard_id"] or detail.cell(change["row"], 4).value != change["model"]:
            raise SystemExit(change["standard_id"])
        if detail.cell(change["row"], 5).value != change["old"]:
            raise SystemExit(change["standard_id"])
        if [detail.cell(index, 2).value for index in range(2, 7719)].count(change["standard_id"]) != 1:
            raise SystemExit("第二行")
    if params.cell(PARAM_ROW, 2).value != A2030_ID or params.cell(9904, 2).value != "NET-12950":
        raise SystemExit("参数")
    if last_filled(params) != 9905 or last_filled(pending) != 599 or pending.cell(599, 2).value != "NET-13050":
        raise SystemExit("附表边界")
    if any(pending.cell(index, 2).value in {change["standard_id"] for change in CHANGES} for index in range(2, 600)):
        raise SystemExit("待核已有")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("三方")
    if summary.cell(392, 1).value is None or not str(summary.cell(392, 1).value).startswith(OLD_SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in (7668, 7683, 7685, 7695, 7697, 7701, 7703, 7705, 7718)
    }
    for change in CHANGES:
        _put(detail, change["row"], 5, "待核")
        _put(detail, change["row"], 9, None)
        _put(detail, change["row"], 10, 0)
        _put(detail, change["row"], 11, None)
        _put(detail, change["row"], 12, change["basis"])
        _put(detail, change["row"], 13, None)
        _put(detail, change["row"], 14, None)
        _put(detail, change["row"], 15, None)
        _put(detail, change["row"], 16, change["basis"])
    params.delete_rows(PARAM_ROW, 1)
    for offset, change in enumerate(CHANGES):
        for col, value in enumerate(["网络", change["standard_id"], BRAND, change["model"], change["url"], change["basis"]], 1):
            _put(pending, 600 + offset, col, value)
    old = str(summary.cell(392, 1).value)
    summary.cell(392, 1).value = old.replace(OLD_SUMMARY_LINE, NEW_SUMMARY_LINE, 1)
    summary.cell(392, 1).font = FONT
    summary.cell(392, 1).alignment = WRAP
    for index, snapshot in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != snapshot:
            raise SystemExit(index)
    for change in CHANGES:
        if detail.cell(change["row"], 5).value != "待核" or detail.cell(change["row"], 10).value != 0 or detail.cell(change["row"], 11).value:
            raise SystemExit("改后明细")
        if [detail.cell(index, 2).value for index in range(2, 7719)].count(change["standard_id"]) != 1:
            raise SystemExit("第二行")
    if any(params.cell(index, 2).value == A2030_ID for index in range(9900, 9906)):
        raise SystemExit("参数还在")
    if params.cell(9904, 2).value != "NET-12950" or params.cell(9905, 2).value:
        raise SystemExit("参数删后")
    if last_filled(params) != 9904 or last_filled(pending) != 603 or pending.cell(600, 2).value != "NET-13029" or pending.cell(603, 2).value != "NET-13049":
        raise SystemExit("删后边界")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("附表被改")
    if not str(summary.cell(392, 1).value).startswith(NEW_SUMMARY_LINE):
        raise SystemExit("汇总未改")
    counts = {}
    for index in range(7669, 7719):
        counts[detail.cell(index, 5).value] = counts.get(detail.cell(index, 5).value, 0) + 1
    if counts != {"仍未找到": 34, "待核": 16}:
        raise SystemExit(counts)
    params.auto_filter.ref = "A1:H9904"
    pending.auto_filter.ref = "A1:F603"
    wb.save(EXCEL)
    print("excel", 7684, 603)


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

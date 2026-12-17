"""只改 NET-06690 G2124T。规格号仍是 47025。规格表里标成 G1024G 的交换容量和功耗删掉。"""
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
STANDARD_ID = "NET-06690"
MODEL = "G2124T"
SPEC_ID = 47025
DETAIL_ROW = 4776
BRAND = "深圳和为顺网络技术/IP-COM"
PORT = "24个10/100/1000Mbps自适应端口，2个千兆复用SFP光口"
HEIGHT = "1U"
SUMMARY = f"{PORT}；机箱高度{HEIGHT}"
NOTE = "只抄正文标题是 G2124T 的口数和标准1U。"
BASIS = (
    "IP-COM 彩页正文标题是 G2124T，写了24个10/100/1000Mbps自适应端口和2个千兆复用SFP光口。"
    "复用没有另算成额外固定口。正文还写了23、24口汇聚和标准1U，1U只写进规格正文。"
    "同一份彩页规格表的产品型号格是 G1024G，那一格的交换容量48Gbps和整机功耗小于21W已从库里删掉，没有写给 G1024。"
    "8K MAC 和440×178.8×44毫米没有从这一表写入。输入电压没有当成整机功耗。汇聚上联到2Gbps没有写成交换容量。"
    "44毫米没有写成机架高度栏。机架高度栏仍空。没有抄 G2124、G1024 和 F1024。T没有去掉。"
)
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47025))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969]
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974", "NET-06002", "NET-06061", "NET-06097",
    "NET-06100", "NET-06101", "NET-06148", "NET-06149", "NET-06230", "NET-06231",
    "NET-06251", "NET-06255", "NET-06274", "NET-06278", "NET-06279", "NET-06280",
    "NET-06281", "NET-06286", "NET-06344", "NET-06349", "NET-06432", "NET-06433",
    "NET-06459", "NET-06511", "NET-06549", "NET-06569", "NET-06675",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP = ("NET-06638", "NET-06583")
OLD_PORT = "24个10/100/1000Base-T以太网端口，23、24口复用千兆SFP"
OLD_SUMMARY = f"{OLD_PORT}；交换容量48Gbps；整机功耗小于21W；机箱高度1U"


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


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def apply(db: Session) -> None:
    if "电源功率没有写" in BASIS or "48Gbps" in SUMMARY or "21W" in SUMMARY:
        raise RuntimeError("basis")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != SPEC_ID:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47024).model != "SJJ1823":
        raise RuntimeError("47024")
    if db.get(DeviceSpecProduct, 47023).model != "SG-6000-AX500":
        raise RuntimeError("47023")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD + NE:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    item = one(db, STANDARD_ID)
    if item.model != MODEL or item.manufacturer != BRAND or item.spec_product_id != SPEC_ID or item.is_archived:
        raise RuntimeError(STANDARD_ID)
    if item.spec_summary != OLD_SUMMARY or item.original_price != 2950 or item.template_id != "T-SW-ACC-GE":
        raise RuntimeError("price")
    if item.rack_units is not None or item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("rack")
    if one(db, "NET-06684").spec_product_id or one(db, "NET-06689").spec_product_id:
        raise RuntimeError("sibling")
    if unmapped(db) != 6437:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (SPEC_ID, True):
        raise RuntimeError(sequence)
    product = db.get(DeviceSpecProduct, SPEC_ID)
    if product.model != MODEL or product.field_count != 4 or product.pdf_filename != "network/ipcom-g2124t-datasheet.pdf":
        raise RuntimeError("product")
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).order_by(DeviceSpecField.sort_order).all()
    if [(row.section, row.field_name, row.field_value) for row in fields] != [
        ("接口", "端口", OLD_PORT),
        ("性能", "交换容量", "48Gbps"),
        ("电源", "设备功耗", "小于21W"),
        ("外观", "机箱高度", HEIGHT),
    ]:
        raise RuntimeError("fields")
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept = {standard_id: one(db, standard_id).spec_summary for standard_id in KEEP}
    dump_database()
    for row in fields:
        if row.field_name in ("交换容量", "设备功耗"):
            db.delete(row)
        elif row.field_name == "端口":
            row.field_value = PORT
            row.sort_order = 0
        elif row.field_name == "机箱高度":
            row.sort_order = 1
    product.field_count = 2
    product.remark = BASIS
    product.channel_note = NOTE
    item.spec_summary = SUMMARY
    db.flush()
    left = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).order_by(DeviceSpecField.sort_order).all()
    if [(row.section, row.field_name, row.field_value) for row in left] != [
        ("接口", "端口", PORT),
        ("外观", "机箱高度", HEIGHT),
    ]:
        raise RuntimeError("left")
    if product.field_count != 2 or product.id != SPEC_ID or product.model != MODEL:
        raise RuntimeError("product after")
    if item.spec_product_id != SPEC_ID or item.spec_summary != SUMMARY or item.rack_units is not None:
        raise RuntimeError("device after")
    if item.original_price != 2950 or item.template_id != "T-SW-ACC-GE" or item.alias != before[STANDARD_ID][1]:
        raise RuntimeError("price after")
    if item.manufacturer != BRAND or item.model != MODEL:
        raise RuntimeError("name")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (SPEC_ID, True):
        raise RuntimeError("sequence")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != SPEC_ID:
        raise RuntimeError("max")
    for standard_id, snapshot in before.items():
        if standard_id == STANDARD_ID:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for standard_id, summary in kept.items():
        if one(db, standard_id).spec_summary != summary:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        row = db.get(DeviceSpecProduct, spec_id)
        if (row.model, row.remark) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if one(db, "NET-06684").spec_product_id or one(db, "NET-06689").spec_product_id or one(db, "NET-06675").spec_product_id:
        raise RuntimeError("sibling after")
    if unmapped(db) != 6437:
        raise RuntimeError(unmapped(db))
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending = wb["明细"], wb["参数明细"], wb["待核"]
    third_sheet, alias = wb["三方来源"], wb["并入别名"]
    if [detail.cell(DETAIL_ROW, col).value for col in (2, 4, 5, 10, 11)] != [STANDARD_ID, MODEL, "完全匹配", 4, OLD_SUMMARY]:
        raise SystemExit("明细行不对")
    if detail.cell(4768, 2).value != "NET-06682" or detail.cell(4769, 2).value != "NET-06683":
        raise SystemExit("明细头")
    if detail.cell(4818, 2).value != "NET-06740" or detail.cell(4819, 2).value:
        raise SystemExit("明细尾")
    if detail.cell(4761, 2).value != "NET-06675" or detail.cell(4761, 5).value != "待核":
        raise SystemExit("F1024")
    if detail.cell(4725, 2).value != "NET-06638" or detail.cell(4725, 5).value != "完全匹配":
        raise SystemExit("SJJ")
    if detail.cell(4678, 2).value != "NET-06583" or detail.cell(4678, 5).value != "完全匹配":
        raise SystemExit("AX500")
    if detail.cell(4674, 2).value != "NET-06569" or detail.cell(4674, 5).value != "待核":
        raise SystemExit("A22")
    if pending.max_row != 278 or pending.cell(278, 2).value != "NET-06675":
        raise SystemExit("待核")
    if params.max_row != 8620 or params.cell(8616, 2).value != "NET-06638":
        raise SystemExit("参数头")
    if [params.cell(8617, col).value for col in (6, 7, 8)] != ["接口", "端口", OLD_PORT]:
        raise SystemExit("端口行")
    if [params.cell(8618, col).value for col in (6, 7, 8)] != ["性能", "交换容量", "48Gbps"]:
        raise SystemExit("交换容量行")
    if [params.cell(8619, col).value for col in (6, 7, 8)] != ["电源", "设备功耗", "小于21W"]:
        raise SystemExit("功耗行")
    if [params.cell(8620, col).value for col in (6, 7, 8)] != ["外观", "机箱高度", HEIGHT]:
        raise SystemExit("高度行")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表")
    detail_before = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in range(1, 4820)}
    param_before = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, 8618)]
    pending_before = [[pending.cell(row_index, col).value for col in range(1, 7)] for row_index in range(1, 279)]
    _put(detail, DETAIL_ROW, 10, 2)
    _put(detail, DETAIL_ROW, 11, SUMMARY)
    _put(detail, DETAIL_ROW, 12, BASIS)
    _put(params, 8617, 8, PORT)
    params.delete_rows(8618, 2)
    for row_index, old in detail_before.items():
        now = [detail.cell(row_index, col).value for col in range(1, 17)]
        if row_index != DETAIL_ROW and now != old:
            raise SystemExit(f"明细被改 {row_index}")
    now = [detail.cell(DETAIL_ROW, col).value for col in range(1, 17)]
    old = detail_before[DETAIL_ROW]
    if now[0:9] != old[0:9] or now[12:16] != old[12:16]:
        raise SystemExit("明细身份被改")
    if now[4] != "完全匹配" or now[9] != 2 or now[10] != SUMMARY or now[11] != BASIS:
        raise SystemExit("明细内容")
    param_head = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, 8617)]
    if param_head != param_before[:8616]:
        raise SystemExit("参数明细被改")
    if [params.cell(8617, col).value for col in range(1, 9)] != ["网络", STANDARD_ID, BRAND, MODEL, "完全匹配", "接口", "端口", PORT]:
        raise SystemExit("端口")
    if [params.cell(8618, col).value for col in range(1, 9)] != ["网络", STANDARD_ID, BRAND, MODEL, "完全匹配", "外观", "机箱高度", HEIGHT]:
        raise SystemExit("高度")
    if params.max_row != 8618 or params.cell(8616, 2).value != "NET-06638":
        raise SystemExit(f"参数尾 {params.max_row}")
    pending_now = [[pending.cell(row_index, col).value for col in range(1, 7)] for row_index in range(1, 279)]
    if pending_now != pending_before or pending.max_row != 278 or pending.cell(278, 2).value != "NET-06675":
        raise SystemExit("待核被改")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表被改")
    if detail.cell(4818, 2).value != "NET-06740" or detail.cell(4819, 2).value:
        raise SystemExit("边界")
    detail.auto_filter.ref = "A1:P4818"
    params.auto_filter.ref = "A1:H8618"
    pending.auto_filter.ref = "A1:F278"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "G2124T 删掉规格表里标成 G1024G 的交换容量和整机功耗，只留正文写明的口数和 1U。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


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
    print("spec", SPEC_ID)


if __name__ == "__main__":
    main()

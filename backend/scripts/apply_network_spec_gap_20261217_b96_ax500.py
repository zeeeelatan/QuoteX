"""只补写 NET-06583 SG-6000-AX500 的 4 个千兆电口。其他行不改。"""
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
BATCH = "网络规格补采20261217-b96-ax500"
URL = "https://kb.hillstonenet.com/en/wp-content/uploads/2020/08/Hillstone-Networks-ADC-Hardware-Reference-Guide.pdf"
STANDARD_ID = "NET-06583"
MODEL = "SG-6000-AX500"
DETAIL_ROW = 4678
PORT = "4个千兆电口"
SUMMARY = PORT
BASIS = (
    "山石硬件指南前面板那一段只写了 SG-6000-AX500，写入4个千兆电口。"
    "Console、管理口、USB、HA 和扩展槽不是固定口，没有写入。"
    "同一份指南的系统参数表把这一款和 SG-6000-AX1000、SG-6000-AX1000S 等叠在一起，闪存、尺寸、功耗和重量对不齐，没有写入。"
    "430×375×44毫米没有写成1U。没有抄 SG-6000-AX1000S 的2U和30Gbps，也没有抄 SG-6000-AX2000S 的2U和50Gbps。机架高度栏仍空。"
)
FIELDS = [("接口", "端口", PORT)]
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47023))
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
    "NET-06459", "NET-06511", "NET-06549", "NET-06569",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
SAMSUNG = ("NET-06579", "NET-06580")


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


def apply(db: Session) -> int:
    if "电源功率没有写" in BASIS or any(token in PORT for token in ("Gbps", "1U", "USB", "Console")):
        raise RuntimeError("basis")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47022:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47021).model != "RG-SF2910-24GT4XS-UP":
        raise RuntimeError("47021")
    if db.get(DeviceSpecProduct, 47022).model != "RG-WS5708":
        raise RuntimeError("47022")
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
    if item.model != MODEL or item.manufacturer != "山石/Hillstone" or item.spec_product_id or item.is_archived:
        raise RuntimeError(STANDARD_ID)
    if item.original_price != 73000 or item.template_id != "T-LB-ENTRY" or item.rack_units is not None:
        raise RuntimeError("price")
    if unmapped(db) != 6440:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47022, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    samsung = {standard_id: one(db, standard_id).spec_summary for standard_id in SAMSUNG}
    dump_database()
    spec = DeviceSpecProduct(
        batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
        device_category="网络", collection_result="已提取", field_count=len(FIELDS),
        site="山石", page_url=URL, collect_date="2026-12-17",
        channel_type="官网", channel_note="只抄前面板这一段写明的固定口。", remark=BASIS, pdf_filename=None,
    )
    db.add(spec)
    db.flush()
    for index, (section, name, value) in enumerate(FIELDS):
        db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
    item.spec_product_id = spec.id
    item.spec_match_method = "官网文档/型号精确匹配"
    item.source_level = "A"
    item.source_url = URL
    item.evidence_file = None
    item.spec_summary = SUMMARY
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    if spec.id != 47023:
        raise RuntimeError(spec.id)
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47023:
        raise RuntimeError("sequence")
    if item.original_price != 73000 or item.template_id != "T-LB-ENTRY" or item.rack_units is not None:
        raise RuntimeError("price")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.alias != before[STANDARD_ID][1]:
        raise RuntimeError(STANDARD_ID)
    if item.manufacturer != "山石/Hillstone" or item.model != MODEL:
        raise RuntimeError(STANDARD_ID)
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec.id).all()
    if [(row.section, row.field_name, row.field_value) for row in fields] != FIELDS:
        raise RuntimeError("fields")
    for standard_id, snapshot in before.items():
        if standard_id == STANDARD_ID:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for standard_id, summary in samsung.items():
        if one(db, standard_id).spec_summary != summary or one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 6439:
        raise RuntimeError(unmapped(db))
    db.commit()
    return spec.id


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending = wb["明细"], wb["参数明细"], wb["待核"]
    third_sheet, alias = wb["三方来源"], wb["并入别名"]
    if [detail.cell(DETAIL_ROW, col).value for col in (2, 3, 4, 5)] != [STANDARD_ID, "山石/Hillstone", MODEL, "待核"]:
        raise SystemExit("明细行不对")
    if detail.cell(4674, 2).value != "NET-06569" or detail.cell(4674, 5).value != "待核":
        raise SystemExit("A22")
    if detail.cell(4668, 2).value != "NET-06563" or detail.cell(4669, 2).value != "NET-06564":
        raise SystemExit("明细头")
    if detail.cell(4718, 2).value != "NET-06631" or detail.cell(4719, 2).value:
        raise SystemExit("明细尾")
    if pending.max_row != 278 or pending.cell(276, 2).value != "NET-06549" or pending.cell(277, 2).value != "NET-06569" or pending.cell(278, 2).value != STANDARD_ID:
        raise SystemExit("待核边界")
    if params.max_row != 8609 or params.cell(8609, 2).value != "NET-06512" or third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表")
    detail_before = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in range(1, 4720)}
    pending_before = [[pending.cell(row_index, col).value for col in range(1, 7)] for row_index in range(1, 279)]
    param_before = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, 8610)]
    _put(detail, DETAIL_ROW, 5, "完全匹配")
    _put(detail, DETAIL_ROW, 10, 1)
    _put(detail, DETAIL_ROW, 11, SUMMARY)
    _put(detail, DETAIL_ROW, 12, BASIS)
    _put(detail, DETAIL_ROW, 13, "高")
    _put(detail, DETAIL_ROW, 14, "官网")
    _put(detail, DETAIL_ROW, 15, "山石")
    _put(detail, DETAIL_ROW, 16, None)
    for col, cell in enumerate(["网络", STANDARD_ID, "山石/Hillstone", MODEL, "完全匹配", "接口", "端口", PORT], 1):
        _put(params, 8610, col, cell)
    pending.delete_rows(278, 1)
    for row_index, old in detail_before.items():
        now = [detail.cell(row_index, col).value for col in range(1, 17)]
        if row_index != DETAIL_ROW and now != old:
            raise SystemExit(f"明细被改 {row_index}")
    now = [detail.cell(DETAIL_ROW, col).value for col in range(1, 17)]
    old = detail_before[DETAIL_ROW]
    if now[0:4] != old[0:4] or now[5:9] != old[5:9]:
        raise SystemExit("明细身份被改")
    if now[4] != "完全匹配" or now[9] != 1 or now[10] != SUMMARY or now[11] != BASIS:
        raise SystemExit("明细内容")
    if now[12:16] != ["高", "官网", "山石", None]:
        raise SystemExit("明细来源")
    pending_now = [[pending.cell(row_index, col).value for col in range(1, 7)] for row_index in range(1, pending.max_row + 1)]
    if pending_now != pending_before[:277] or pending.max_row != 277:
        raise SystemExit(f"待核表 {pending.max_row}")
    if any(row[1] == STANDARD_ID for row in pending_now):
        raise SystemExit("待核还在")
    if pending.cell(276, 2).value != "NET-06549" or pending.cell(277, 2).value != "NET-06569":
        raise SystemExit("待核顺序")
    param_now = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, 8610)]
    if param_now != param_before or params.max_row != 8610 or params.cell(8609, 2).value != "NET-06512":
        raise SystemExit("参数明细")
    if [params.cell(8610, col).value for col in range(1, 9)] != ["网络", STANDARD_ID, "山石/Hillstone", MODEL, "完全匹配", "接口", "端口", PORT]:
        raise SystemExit("新参数")
    if detail.cell(4674, 5).value != "待核" or detail.cell(4718, 2).value != "NET-06631" or detail.cell(4719, 2).value:
        raise SystemExit("边界被改")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = "A1:P4718"
    params.auto_filter.ref = "A1:H8610"
    pending.auto_filter.ref = "A1:F277"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "SG-6000-AX500 按前面板那一段改为完全匹配，只写入4个千兆电口。系统参数表叠在一起的闪存、尺寸、功耗和重量没有写入。A22 继续待核。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    db = SessionLocal()
    try:
        spec_id = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("spec", spec_id)


if __name__ == "__main__":
    main()

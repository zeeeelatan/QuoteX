"""撤掉 TL-R479GP-AC 的规格 46822。整机输出 75W 和 77W 对不上，这一条改回待核。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
PRIOR_DUMP = ROOT / "backups" / "device_inventory_ai_quote_test_before_spec_backfill_20261217_093810.dump"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
SPEC_ID = 46822
STANDARD_ID = "NET-05466"
DETAIL_ROW = 3955
PARAM_ROWS = (8212, 8213)
PORT = "1个10/100/1000M RJ45 WAN口，8个10/100/1000M RJ45 LAN口（支持PoE）"
POE = "802.3af/at，单口最大30W"
SUMMARY = "1个10/100/1000M WAN口，8个10/100/1000M LAN口；PoE单口最大30W"
PAGE = "https://www.tp-link.com.cn/product_877.html?v=specification"
BASIS = "普联产品页简介写整机最大输出功率75W，规格表写整机最大输出77W，同一页对不上，没有写入。端口和单口30W也没有写入。"
COPY_COLUMNS = (
    "id", "seq_no", "standard_id", "source_sheet", "manufacturer", "series", "model",
    "category_3", "verified_subclass", "network_family", "template_id", "original_price",
    "classify_basis", "verify_status", "spec_product_id", "spec_match_method", "rack_units",
    "form_factor", "expansion_slots", "downlink_ports", "uplink_ports", "is_poe", "poe_power_w",
    "switching_cap_gbps", "forwarding_mpps", "max_ap_count", "power_spec", "spec_summary",
    "source_level", "source_url", "evidence_file", "release_lifecycle", "is_archived",
    "archive_reason", "created_at", "updated_at", "alias",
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


def prior_row() -> dict[str, str]:
    if not PRIOR_DUMP.is_file():
        raise RuntimeError("dump")
    text = subprocess.run(
        ["pg_restore", "-f", "-", "--data-only", "-t", "network_device", str(PRIOR_DUMP)],
        check=True, capture_output=True, text=True,
    ).stdout
    for line in text.splitlines():
        if not line.startswith("9316\t") or "\tNET-05466\t" not in line:
            continue
        cells = line.split("\t")
        if len(cells) != len(COPY_COLUMNS) or cells[2] != STANDARD_ID:
            raise RuntimeError("dump row")
        return dict(zip(COPY_COLUMNS, cells))
    raise RuntimeError("dump missing")


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason,
    )


def apply(db: Session) -> None:
    if db.get(DeviceSpecProduct, 46578) is not None:
        raise RuntimeError("46578")
    prior = prior_row()
    restored = ("spec_product_id", "spec_match_method", "spec_summary", "source_level", "source_url", "evidence_file")
    if prior["model"] != "TL-R479GP-AC" or prior["manufacturer"] != "普联/TP-LINK":
        raise RuntimeError("prior model")
    if any(prior[name] != r"\N" for name in restored):
        raise RuntimeError("prior fields")
    if prior["template_id"] != "T-RTR-SOHO" or prior["original_price"] != "670" or prior["rack_units"] != "1" or prior["alias"] != r"\N":
        raise RuntimeError("prior keep")
    item = one(db, STANDARD_ID)
    if item.model != "TL-R479GP-AC" or item.manufacturer != "普联/TP-LINK" or item.spec_product_id != SPEC_ID:
        raise RuntimeError("device")
    if item.spec_summary != SUMMARY or item.spec_match_method != "官网文档/型号精确匹配" or item.source_level != "A":
        raise RuntimeError("written")
    if item.source_url != PAGE or item.evidence_file is not None:
        raise RuntimeError("source")
    if item.original_price != 670.0 or item.template_id != "T-RTR-SOHO" or item.alias is not None or item.rack_units != 1.0:
        raise RuntimeError("keep")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
        raise RuntimeError("ports")
    spec = db.get(DeviceSpecProduct, SPEC_ID)
    if spec is None or spec.model != "TL-R479GP-AC" or spec.field_count != 2 or spec.pdf_filename is not None:
        raise RuntimeError("spec")
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).order_by(DeviceSpecField.sort_order).all()
    if [(field.field_name, field.field_value) for field in fields] != [("端口", PORT), ("PoE输出", POE)]:
        raise RuntimeError("fields")
    if one(db, "NET-05474").spec_product_id is not None:
        raise RuntimeError("6812")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46829:
        raise RuntimeError("max")
    before_devices = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    before_specs = {
        product.id: (product.model, product.remark, product.field_count, product.pdf_filename)
        for product in db.query(DeviceSpecProduct).all()
    }
    before_fields = {
        field.id: (field.product_id, field.section, field.field_name, field.field_value)
        for field in db.query(DeviceSpecField).all()
    }
    removed_fields = {field.id for field in fields}
    check_excel_before()
    dump_database()
    item.spec_product_id = None
    item.spec_summary = None
    item.spec_match_method = None
    item.source_level = None
    item.source_url = None
    item.evidence_file = None
    for field in fields:
        db.delete(field)
    db.delete(spec)
    db.flush()
    if db.get(DeviceSpecProduct, SPEC_ID) is not None or db.get(DeviceSpecProduct, 46578) is not None:
        raise RuntimeError("gap")
    if item.spec_product_id or item.spec_summary or item.spec_match_method or item.source_level or item.source_url or item.evidence_file:
        raise RuntimeError("restored")
    if item.original_price != 670.0 or item.template_id != "T-RTR-SOHO" or item.alias is not None or item.rack_units != 1.0:
        raise RuntimeError("kept")
    if db.query(NetworkDevice).filter(NetworkDevice.spec_product_id == SPEC_ID).count():
        raise RuntimeError("still linked")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46829:
        raise RuntimeError("max changed")
    for standard_id, snapshot in before_devices.items():
        if standard_id == STANDARD_ID:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in before_specs.items():
        if spec_id == SPEC_ID:
            continue
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark, product.field_count, product.pdf_filename) != snapshot:
            raise RuntimeError(spec_id)
    for field_id, snapshot in before_fields.items():
        if field_id in removed_fields:
            if db.get(DeviceSpecField, field_id) is not None:
                raise RuntimeError(field_id)
            continue
        field = db.get(DeviceSpecField, field_id)
        if (field.product_id, field.section, field.field_name, field.field_value) != snapshot:
            raise RuntimeError(field_id)
    db.commit()


def check_excel_before() -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    pending, third_sheet, alias = wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(3918, 2).value != "NET-05411" or detail.cell(3968, 2).value != "NET-05488" or detail.cell(3969, 2).value:
        raise RuntimeError("明细边界")
    if detail.cell(DETAIL_ROW, 2).value != STANDARD_ID or detail.cell(DETAIL_ROW, 4).value != "TL-R479GP-AC":
        raise RuntimeError("明细")
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or detail.cell(DETAIL_ROW, 10).value != 2:
        raise RuntimeError("状态")
    if detail.cell(DETAIL_ROW, 11).value != SUMMARY or detail.cell(3954, 2).value != "NET-05465" or detail.cell(3956, 2).value != "NET-05469":
        raise RuntimeError("相邻")
    if params.cell(8211, 2).value != "NET-05465" or params.cell(8212, 2).value != STANDARD_ID or params.cell(8212, 8).value != PORT:
        raise RuntimeError("端口行")
    if params.cell(8213, 2).value != STANDARD_ID or params.cell(8213, 7).value != "PoE输出" or params.cell(8213, 8).value != POE:
        raise RuntimeError("PoE行")
    if params.cell(8214, 2).value != "NET-05469" or params.max_row != 8224 or params.cell(8224, 2).value != "NET-05488":
        raise RuntimeError("参数边界")
    if pending.max_row != 243 or pending.cell(243, 2).value != "NET-05474" or third_sheet.max_row != 557 or alias.max_row != 40:
        raise RuntimeError("附表")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise RuntimeError("旧待核")
    wb.close()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    pending, third_sheet, alias, summary = wb["待核"], wb["三方来源"], wb["并入别名"], wb["汇总"]
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or params.cell(8212, 8).value != PORT:
        raise SystemExit("写入前变了")
    kept_detail = [detail.cell(DETAIL_ROW, col).value for col in range(1, 17)]
    neighbor = [detail.cell(3954, col).value for col in range(1, 17)] + [detail.cell(3956, col).value for col in range(1, 17)]
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    review_row = [detail.cell(3959, col).value for col in range(1, 17)]
    shifted = [[params.cell(row, col).value for col in range(1, 9)] for row in range(8214, 8225)]
    pending_last = [pending.cell(243, col).value for col in range(1, 7)]
    summary_rows = summary.max_row
    for col, value in ((5, "待核"), (10, 0), (11, None), (12, BASIS), (13, None), (14, None), (15, None), (16, BASIS)):
        _put(detail, DETAIL_ROW, col, value)
    params.delete_rows(PARAM_ROWS[0], 2)
    pending_row = pending.max_row + 1
    for col, value in enumerate(["网络", STANDARD_ID, "普联/TP-LINK", "TL-R479GP-AC", PAGE, BASIS], 1):
        _put(pending, pending_row, col, value)
    if [detail.cell(DETAIL_ROW, col).value for col in (1, 2, 3, 4, 6, 7, 8, 9)] != [kept_detail[i] for i in (0, 1, 2, 3, 5, 6, 7, 8)]:
        raise SystemExit("明细改多了")
    if detail.cell(DETAIL_ROW, 5).value != "待核" or detail.cell(DETAIL_ROW, 10).value != 0 or detail.cell(DETAIL_ROW, 11).value:
        raise SystemExit("待核")
    if detail.cell(DETAIL_ROW, 12).value != BASIS or detail.cell(DETAIL_ROW, 16).value != BASIS:
        raise SystemExit("依据")
    if [detail.cell(3954, col).value for col in range(1, 17)] + [detail.cell(3956, col).value for col in range(1, 17)] != neighbor:
        raise SystemExit("相邻被改")
    if [detail.cell(3075, col).value for col in range(1, 17)] != held or [detail.cell(3959, col).value for col in range(1, 17)] != review_row:
        raise SystemExit("其他待核被改")
    if [[params.cell(row, col).value for col in range(1, 9)] for row in range(8212, 8223)] != shifted:
        raise SystemExit("参数错位")
    if any(params.cell(row, 2).value == STANDARD_ID for row in range(2, params.max_row + 1)):
        raise SystemExit("参数还在")
    if params.max_row != 8222 or params.cell(8222, 2).value != "NET-05488" or params.cell(8211, 2).value != "NET-05465":
        raise SystemExit("参数边界")
    if pending.max_row != 244 or [pending.cell(243, col).value for col in range(1, 7)] != pending_last:
        raise SystemExit("待核表")
    if pending.cell(244, 2).value != STANDARD_ID or "75W" not in str(pending.cell(244, 6).value) or "77W" not in str(pending.cell(244, 6).value):
        raise SystemExit("待核依据")
    if detail.cell(3968, 2).value != "NET-05488" or detail.cell(3969, 2).value or third_sheet.max_row != 557 or alias.max_row != 40:
        raise SystemExit("其他表")
    if summary.max_row != summary_rows:
        raise SystemExit("汇总")
    ids = [detail.cell(row, 2).value for row in range(2, 3969)]
    if ids.count(STANDARD_ID) != 1:
        raise SystemExit("追加了明细")
    params.auto_filter.ref = "A1:H8222"
    pending.auto_filter.ref = "A1:F244"
    wb.save(EXCEL)
    print("excel", DETAIL_ROW, 244)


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

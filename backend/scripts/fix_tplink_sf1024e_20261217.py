"""撤掉 TL-SF1024E 的规格 46839。对比页两个型号放在一起，不能当依据。"""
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
PRIOR_DUMP = ROOT / "backups" / "device_inventory_ai_quote_test_before_spec_backfill_20261217_095407.dump"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
SPEC_ID = 46839
STANDARD_ID = "NET-05513"
MODEL = "TL-SF1024E"
DETAIL_ROW = 3979
PARAM_ROWS = (8243, 8244)
PAGE = "https://detail.zol.com.cn/pk/319090_1140706.shtml"
PORT = "24个10/100M RJ45口"
BACKPLANE = "4.8Gbps"
SUMMARY = "24个10/100M RJ45口；背板带宽4.8Gbps"
OLD_BASIS = "中关村对比页这一列的标题是 TP-LINK TL-SF1024E。端口描述是24个10/100M自适应RJ45，背板带宽是4.8Gbps。AC 100-240V是电源电压，没有当成整机功耗。没有抄 TL-SF1024、TL-SF1024D、TL-SF1024L、TL-SF1024S。"
BASIS = "中关村这一页是 TL-SF1024E 和 H3C S3100V2-16TP-PWR-EI 的对比页，两个型号放在一起，不能当依据。这一页上的24个口和4.8Gbps没有写入。"
RESTORED = ("spec_product_id", "spec_match_method", "spec_summary", "source_level", "source_url", "evidence_file")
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
        if not line.startswith("6883\t") or "\tNET-05513\t" not in line:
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
    if db.get(DeviceSpecProduct, 46578) is not None or db.get(DeviceSpecProduct, 46822) is not None:
        raise RuntimeError("gap")
    prior = prior_row()
    if prior["model"] != MODEL or prior["manufacturer"] != "普联/TP-LINK":
        raise RuntimeError("prior model")
    if any(prior[name] != r"\N" for name in RESTORED):
        raise RuntimeError("prior fields")
    if prior["template_id"] != "T-SW-SOHO" or prior["original_price"] != "500" or prior["rack_units"] != "1" or prior["alias"] != r"\N":
        raise RuntimeError("prior keep")
    item = one(db, STANDARD_ID)
    if item.model != MODEL or item.manufacturer != "普联/TP-LINK" or item.spec_product_id != SPEC_ID:
        raise RuntimeError("device")
    if item.spec_summary != SUMMARY or item.spec_match_method != "三方参数页/型号精确匹配" or item.source_level != "C":
        raise RuntimeError("written")
    if item.source_url != PAGE or item.evidence_file is not None:
        raise RuntimeError("source")
    if float(item.original_price) != 500.0 or item.template_id != "T-SW-SOHO" or item.alias is not None or item.rack_units != 1.0:
        raise RuntimeError("keep")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
        raise RuntimeError("ports")
    if one(db, "NET-05547").spec_product_id is not None:
        raise RuntimeError("1210")
    spec = db.get(DeviceSpecProduct, SPEC_ID)
    if spec is None or spec.model != MODEL or spec.field_count != 2 or spec.pdf_filename is not None or spec.page_url != PAGE:
        raise RuntimeError("spec")
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).order_by(DeviceSpecField.sort_order).all()
    if [(field.field_name, field.field_value) for field in fields] != [("端口", PORT), ("背板带宽", BACKPLANE)]:
        raise RuntimeError("fields")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46869:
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
    if db.get(DeviceSpecProduct, SPEC_ID) is not None:
        raise RuntimeError("spec remains")
    if db.get(DeviceSpecProduct, 46578) is not None or db.get(DeviceSpecProduct, 46822) is not None:
        raise RuntimeError("old gap")
    if item.spec_product_id or item.spec_summary or item.spec_match_method or item.source_level or item.source_url or item.evidence_file:
        raise RuntimeError("restored")
    if float(item.original_price) != 500.0 or item.template_id != "T-SW-SOHO" or item.alias is not None or item.rack_units != 1.0:
        raise RuntimeError("kept")
    if db.query(NetworkDevice).filter(NetworkDevice.spec_product_id == SPEC_ID).count():
        raise RuntimeError("still linked")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46869:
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
    if detail.cell(3968, 2).value != "NET-05488" or detail.cell(4018, 2).value != "NET-05638" or detail.cell(4019, 2).value:
        raise RuntimeError("明细边界")
    if detail.cell(DETAIL_ROW, 2).value != STANDARD_ID or detail.cell(DETAIL_ROW, 4).value != MODEL:
        raise RuntimeError("明细")
    if detail.cell(DETAIL_ROW, 5).value != "三方" or detail.cell(DETAIL_ROW, 10).value != 2 or detail.cell(DETAIL_ROW, 11).value != SUMMARY:
        raise RuntimeError("状态")
    if detail.cell(DETAIL_ROW, 8).value != PAGE or detail.cell(3978, 2).value != "NET-05509" or detail.cell(3980, 2).value != "NET-05519":
        raise RuntimeError("相邻")
    if params.cell(8242, 2).value != "NET-05509" or params.cell(8243, 2).value != STANDARD_ID or params.cell(8243, 8).value != PORT:
        raise RuntimeError("端口行")
    if params.cell(8244, 2).value != STANDARD_ID or params.cell(8244, 7).value != "背板带宽" or params.cell(8244, 8).value != BACKPLANE:
        raise RuntimeError("背板行")
    if params.cell(8245, 2).value != "NET-05519" or params.max_row != 8297 or params.cell(8297, 2).value != "NET-05638":
        raise RuntimeError("参数边界")
    if third_sheet.max_row != 559 or third_sheet.cell(558, 2).value != "NET-05493" or third_sheet.cell(559, 2).value != STANDARD_ID:
        raise RuntimeError("三方")
    if third_sheet.cell(559, 6).value != PAGE or OLD_BASIS not in str(third_sheet.cell(559, 8).value):
        raise RuntimeError("三方依据")
    if pending.max_row != 245 or pending.cell(245, 2).value != "NET-05547" or alias.max_row != 40:
        raise RuntimeError("附表")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise RuntimeError("旧待核")
    if detail.cell(3992, 2).value != "NET-05547" or detail.cell(3992, 5).value != "待核":
        raise RuntimeError("1210行")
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
    if detail.cell(DETAIL_ROW, 5).value != "三方" or params.cell(8243, 8).value != PORT:
        raise SystemExit("写入前变了")
    kept_detail = [detail.cell(DETAIL_ROW, col).value for col in range(1, 17)]
    neighbor = [detail.cell(3978, col).value for col in range(1, 17)] + [detail.cell(3980, col).value for col in range(1, 17)]
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    if detail.cell(3992, 2).value != "NET-05547" or detail.cell(3992, 5).value != "待核":
        raise SystemExit("1210行")
    review_row = [detail.cell(3992, col).value for col in range(1, 17)]
    shifted = [[params.cell(row, col).value for col in range(1, 9)] for row in range(8245, 8298)]
    third_prev = [third_sheet.cell(558, col).value for col in range(1, 9)]
    pending_last = [pending.cell(245, col).value for col in range(1, 7)]
    summary_rows = summary.max_row
    for col, value in ((5, "仍未找到"), (10, 0), (11, None), (12, BASIS), (13, None), (14, None), (15, None), (16, BASIS)):
        _put(detail, DETAIL_ROW, col, value)
    params.delete_rows(PARAM_ROWS[0], 2)
    third_sheet.delete_rows(559, 1)
    if [detail.cell(DETAIL_ROW, col).value for col in (1, 2, 3, 4, 6, 7, 8, 9)] != [kept_detail[i] for i in (0, 1, 2, 3, 5, 6, 7, 8)]:
        raise SystemExit("明细改多了")
    if detail.cell(DETAIL_ROW, 5).value != "仍未找到" or detail.cell(DETAIL_ROW, 10).value != 0 or detail.cell(DETAIL_ROW, 11).value:
        raise SystemExit("仍未找到")
    if detail.cell(DETAIL_ROW, 8).value != PAGE or detail.cell(DETAIL_ROW, 12).value != BASIS or detail.cell(DETAIL_ROW, 16).value != BASIS:
        raise SystemExit("依据")
    if detail.cell(DETAIL_ROW, 13).value or detail.cell(DETAIL_ROW, 14).value or detail.cell(DETAIL_ROW, 15).value:
        raise SystemExit("三方标记还在")
    if [detail.cell(3978, col).value for col in range(1, 17)] + [detail.cell(3980, col).value for col in range(1, 17)] != neighbor:
        raise SystemExit("相邻被改")
    if [detail.cell(3075, col).value for col in range(1, 17)] != held or [detail.cell(3992, col).value for col in range(1, 17)] != review_row:
        raise SystemExit("其他行被改")
    if [[params.cell(row, col).value for col in range(1, 9)] for row in range(8243, 8296)] != shifted:
        raise SystemExit("参数错位")
    if any(params.cell(row, 2).value == STANDARD_ID for row in range(2, params.max_row + 1)):
        raise SystemExit("参数还在")
    if params.max_row != 8295 or params.cell(8242, 2).value != "NET-05509" or params.cell(8243, 2).value != "NET-05519" or params.cell(8295, 2).value != "NET-05638":
        raise SystemExit("参数边界")
    if third_sheet.max_row != 558 or [third_sheet.cell(558, col).value for col in range(1, 9)] != third_prev:
        raise SystemExit("三方表")
    if any(third_sheet.cell(row, 2).value == STANDARD_ID for row in range(2, third_sheet.max_row + 1)):
        raise SystemExit("三方还在")
    if pending.max_row != 245 or [pending.cell(245, col).value for col in range(1, 7)] != pending_last or alias.max_row != 40:
        raise SystemExit("附表")
    if detail.cell(3968, 2).value != "NET-05488" or detail.cell(4018, 2).value != "NET-05638" or detail.cell(4019, 2).value:
        raise SystemExit("其他表")
    if summary.max_row != summary_rows:
        raise SystemExit("汇总")
    ids = [detail.cell(row, 2).value for row in range(2, 4019)]
    if ids.count(STANDARD_ID) != 1:
        raise SystemExit("追加了明细")
    params.auto_filter.ref = "A1:H8295"
    third_sheet.auto_filter.ref = "A1:H558"
    wb.save(EXCEL)
    print("excel", DETAIL_ROW)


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

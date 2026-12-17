"""撤掉 TL-WDR6510 的规格 46893。产品页 867Mbps 和配置指南 866M 对不上，整条待核。"""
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
SPEC_ID = 46893
STANDARD_ID = "NET-05734"
MODEL = "TL-WDR6510"
DETAIL_ROW = 4081
PARAM_ROW = 8337
PAGE = "https://www.tp-link.com.cn/product_420.html"
PORT = "4个10/100M RJ45 LAN口，1个10/100M RJ45 WAN口"
SUMMARY = "4个10/100M LAN口，1个10/100M WAN口"
PRIOR_SUMMARY = (
    "规格说明:IEEE 802.11ac、IEEE 802.11n、IEEE 802.11g、IEEE 802.11b； | "
    "规格说明:IEEE 802.3、IEEE 802.3u； | 规格说明:320*240 | "
    "规格说明:2.4英寸，带电阻式触摸屏 | 规格说明:配备一支电阻触控笔 | "
    "规格说明:4个10/100M自适应LAN口，支持自动翻转（Auto MDI/MDIX）；"
)
BASIS = (
    "普联产品页标题是 TL-WDR6510，5GHz 写 867Mbps。配置指南同一款写 5G 866M。"
    "两份数字对不上，整条待核，4个10/100M LAN和1个10/100M WAN没有留下。"
)
KEPT_SPECS = {
    46890: "TL-WDR5660千兆版",
    46891: "TL-WDR6300",
    46892: "TL-WDR6500",
    46894: "TL-WDR7400",
    46906: "TL-WR2543N",
}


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
        item.is_archived, item.archive_reason,
    )


def apply(db: Session) -> None:
    for spec_id in (46578, 46822, 46839):
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    item = one(db, STANDARD_ID)
    if item.model != MODEL or item.manufacturer != "普联/TP-LINK" or item.spec_product_id != SPEC_ID:
        raise RuntimeError("device")
    if item.spec_summary != SUMMARY or item.spec_match_method != "官网文档/型号精确匹配" or item.source_level != "A":
        raise RuntimeError("written")
    if item.source_url != PAGE or item.evidence_file is not None:
        raise RuntimeError("source")
    if float(item.original_price) != 120.0 or item.template_id != "T-RTR-SOHO" or item.alias is not None or item.rack_units != 1.0:
        raise RuntimeError("keep")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
        raise RuntimeError("ports")
    if one(db, "NET-05659").spec_product_id is not None or one(db, "NET-05717").spec_summary != "3个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 300Mbps，5GHz 867Mbps":
        raise RuntimeError("held")
    for standard_id in ("NET-05737", "NET-05738", "NET-05741", "NET-05742", "NET-05743", "NET-05753"):
        if one(db, standard_id).rack_units != 2.0:
            raise RuntimeError(standard_id)
    spec = db.get(DeviceSpecProduct, SPEC_ID)
    if spec is None or spec.model != MODEL or spec.field_count != 1 or spec.pdf_filename is not None or spec.page_url != PAGE:
        raise RuntimeError("spec")
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).order_by(DeviceSpecField.sort_order).all()
    if [(field.field_name, field.field_value) for field in fields] != [("端口", PORT)]:
        raise RuntimeError("fields")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46906:
        raise RuntimeError("max")
    for spec_id, model in KEPT_SPECS.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model:
            raise RuntimeError(spec_id)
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
    item.spec_summary = PRIOR_SUMMARY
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
    for spec_id in (46578, 46822, 46839, SPEC_ID):
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if item.spec_product_id or item.spec_summary != PRIOR_SUMMARY or item.spec_match_method or item.source_level or item.source_url or item.evidence_file:
        raise RuntimeError("restored")
    if SUMMARY in (item.spec_summary or "") or PORT in (item.spec_summary or ""):
        raise RuntimeError("ports left")
    if float(item.original_price) != 120.0 or item.template_id != "T-RTR-SOHO" or item.alias is not None or item.rack_units != 1.0:
        raise RuntimeError("kept")
    if db.query(NetworkDevice).filter(NetworkDevice.spec_product_id == SPEC_ID).count():
        raise RuntimeError("still linked")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46906:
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
    if detail.cell(4068, 2).value != "NET-05721" or detail.cell(4069, 2).value != "NET-05722" or detail.cell(4118, 2).value != "NET-05773" or detail.cell(4119, 2).value:
        raise RuntimeError("明细边界")
    if detail.cell(DETAIL_ROW, 2).value != STANDARD_ID or detail.cell(DETAIL_ROW, 4).value != MODEL:
        raise RuntimeError("明细")
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or detail.cell(DETAIL_ROW, 10).value != 1 or detail.cell(DETAIL_ROW, 11).value != SUMMARY:
        raise RuntimeError("状态")
    if detail.cell(DETAIL_ROW, 8).value != PAGE or detail.cell(4080, 2).value != "NET-05733" or detail.cell(4082, 2).value != "NET-05735":
        raise RuntimeError("相邻")
    if params.cell(8336, 2).value != "NET-05732" or params.cell(PARAM_ROW, 2).value != STANDARD_ID or params.cell(PARAM_ROW, 8).value != PORT:
        raise RuntimeError("端口行")
    if params.cell(8338, 2).value != "NET-05741" or params.max_row != 8363 or params.cell(8363, 2).value != "NET-05773":
        raise RuntimeError("参数边界")
    if pending.max_row != 246 or pending.cell(246, 2).value != "NET-05659" or third_sheet.max_row != 559 or alias.max_row != 40:
        raise RuntimeError("附表")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise RuntimeError("旧待核")
    if detail.cell(4033, 2).value != "NET-05659" or detail.cell(4033, 5).value != "待核":
        raise RuntimeError("5428行")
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
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or params.cell(PARAM_ROW, 8).value != PORT:
        raise SystemExit("写入前变了")
    kept_detail = [detail.cell(DETAIL_ROW, col).value for col in range(1, 17)]
    neighbor = [detail.cell(4080, col).value for col in range(1, 17)] + [detail.cell(4082, col).value for col in range(1, 17)]
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    review_row = [detail.cell(4033, col).value for col in range(1, 17)]
    shifted = [[params.cell(row, col).value for col in range(1, 9)] for row in range(8338, 8364)]
    pending_last = [pending.cell(246, col).value for col in range(1, 7)]
    summary_rows = summary.max_row
    for col, value in ((5, "待核"), (10, 0), (11, None), (12, BASIS), (13, None), (14, None), (15, None), (16, BASIS)):
        _put(detail, DETAIL_ROW, col, value)
    params.delete_rows(PARAM_ROW, 1)
    pending_row = pending.max_row + 1
    for col, value in enumerate(["网络", STANDARD_ID, "普联/TP-LINK", MODEL, PAGE, BASIS], 1):
        _put(pending, pending_row, col, value)
    if [detail.cell(DETAIL_ROW, col).value for col in (1, 2, 3, 4, 6, 7, 8, 9)] != [kept_detail[i] for i in (0, 1, 2, 3, 5, 6, 7, 8)]:
        raise SystemExit("明细改多了")
    if detail.cell(DETAIL_ROW, 5).value != "待核" or detail.cell(DETAIL_ROW, 10).value != 0 or detail.cell(DETAIL_ROW, 11).value:
        raise SystemExit("待核")
    if detail.cell(DETAIL_ROW, 8).value != PAGE or detail.cell(DETAIL_ROW, 12).value != BASIS or detail.cell(DETAIL_ROW, 16).value != BASIS:
        raise SystemExit("依据")
    if detail.cell(DETAIL_ROW, 13).value or detail.cell(DETAIL_ROW, 14).value or detail.cell(DETAIL_ROW, 15).value:
        raise SystemExit("匹配标记还在")
    if [detail.cell(4080, col).value for col in range(1, 17)] + [detail.cell(4082, col).value for col in range(1, 17)] != neighbor:
        raise SystemExit("相邻被改")
    if [detail.cell(3075, col).value for col in range(1, 17)] != held or [detail.cell(4033, col).value for col in range(1, 17)] != review_row:
        raise SystemExit("其他行被改")
    if [[params.cell(row, col).value for col in range(1, 9)] for row in range(8337, 8363)] != shifted:
        raise SystemExit("参数错位")
    if any(params.cell(row, 2).value == STANDARD_ID for row in range(2, params.max_row + 1)):
        raise SystemExit("参数还在")
    if params.max_row != 8362 or params.cell(8336, 2).value != "NET-05732" or params.cell(8337, 2).value != "NET-05741" or params.cell(8362, 2).value != "NET-05773":
        raise SystemExit("参数边界")
    if pending.max_row != 247 or [pending.cell(246, col).value for col in range(1, 7)] != pending_last or pending.cell(247, 2).value != STANDARD_ID:
        raise SystemExit("待核表")
    if pending.cell(247, 5).value != PAGE or pending.cell(247, 6).value != BASIS or third_sheet.max_row != 559 or alias.max_row != 40:
        raise SystemExit("附表")
    if detail.cell(4068, 2).value != "NET-05721" or detail.cell(4118, 2).value != "NET-05773" or detail.cell(4119, 2).value:
        raise SystemExit("其他表")
    if summary.max_row != summary_rows:
        raise SystemExit("汇总")
    ids = [detail.cell(row, 2).value for row in range(2, 4119)]
    if ids.count(STANDARD_ID) != 1:
        raise SystemExit("追加了明细")
    params.auto_filter.ref = "A1:H8362"
    pending.auto_filter.ref = "A1:F247"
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

"""只就地改 NET-04260。快速入门正文按这一款抄基座网口，不抄 7203dl。"""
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
HP = "惠普&慧与/HP&HPE"
BATCH = "网络规格补采20261217-b62"
SID = "NET-04260"
MODEL = "ProCurve Secure Router 7102dl(J8752A)"
PAGE = "https://support.hpe.com/hpesc/public/docDisplay?docId=c02567024&docLocale=en_US"
EXCEL_ROW = 3067
SUMMARY = "基座以太网口 Eth 0/1、Eth 0/2，前面板 DB-9 Console；Slots 1 和 2 是槽"
BASIS = (
    "快速入门标题是 ProCurve Secure Router 7102dl J8752A。"
    "前面板图把 Eth 0/1 和 Eth 0/2 标在基座上，Console 是 DB-9。"
    "Slots 标了 1 和 2。安装步骤把接口模块滑入 option slot，图里模块上的口没有写成固定口。"
    "没有写功耗，没有写 U，没有写交换容量。没有抄 7203dl。"
)
FIELDS = [("接口", "端口", "基座以太网口 Eth 0/1、Eth 0/2，前面板 DB-9 Console。Slots 1 和 2 是槽，模块上的口不是固定口。")]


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
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports, item.is_archived,
    )


def apply(db: Session) -> None:
    if "电源功率没有写" in BASIS or "电源功率没有写" in SUMMARY:
        raise RuntimeError("wording")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46553:
        raise RuntimeError("spec id")
    frozen = {}
    for spec_id in range(46538, 46554):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    item = one(db, SID)
    if item.model != MODEL or item.manufacturer != HP or item.alias or item.spec_product_id or item.is_archived:
        raise RuntimeError(SID)
    if float(item.rack_units or 0) != 1.0:
        raise RuntimeError("rack")
    kept = {
        "NET-04232": ("ProCurve 5406ZL", None, None, None),
        "NET-04233": ("ProCurve 5412ZL", None, None, None),
        "NET-04261": ("ProCurve Secure Router 7203dl(J8753A)", None, None, None),
        "NET-04258": ("ProCurve MSM710", "ProCurve MSM 710", "2个千兆电口，1个RS-232控制口", 46552),
        "NET-04259": ("ProCurve MSM760", "ProCurve MSM 760", "2个千兆电口，1个串口", 46553),
    }
    for standard_id, expected in kept.items():
        other = one(db, standard_id)
        if (other.model, other.alias, other.spec_summary, other.spec_product_id) != expected:
            raise RuntimeError(standard_id)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    if SID not in before:
        raise RuntimeError(SID)
    dump_database()
    spec = DeviceSpecProduct(
        batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
        device_category="网络", collection_result="已提取", field_count=len(FIELDS),
        site="惠普", page_url=PAGE, collect_date="2026-12-17",
        channel_type="官网", channel_note="快速入门标题就是这一款，只抄基座上的口。",
        remark=BASIS, pdf_filename=None,
    )
    db.add(spec)
    db.flush()
    if spec.id != 46554:
        raise RuntimeError(spec.id)
    for index, (section, name, value) in enumerate(FIELDS):
        db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
    item.spec_product_id = spec.id
    item.spec_match_method = "官网文档/型号精确匹配"
    item.source_level = "A"
    item.source_url = PAGE
    item.evidence_file = None
    item.spec_summary = SUMMARY
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    if item.model != MODEL or item.alias is not None or item.template_id != before[SID][9] or item.original_price != before[SID][8]:
        raise RuntimeError(SID)
    if float(item.rack_units or 0) != 1.0 or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
        raise RuntimeError(SID)
    if item.spec_product_id != 46554:
        raise RuntimeError(SID)
    for standard_id, snapshot in before.items():
        if standard_id == SID:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    db.commit()
    print("spec", spec.id)


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.cell(3068, 2).value != "NET-04261" or detail.cell(EXCEL_ROW, 2).value != SID:
        raise SystemExit("明细边界不对")
    if detail.cell(3069, 2).value:
        raise SystemExit("明细多了一行")
    if wb["待核"].max_row != 225 or wb["三方来源"].max_row != 451 or wb["并入别名"].max_row != 37 or params.max_row != 7713:
        raise SystemExit("附表边界不对")
    if detail.cell(EXCEL_ROW, 4).value != MODEL or detail.cell(EXCEL_ROW, 5).value != "仍未找到":
        raise SystemExit(SID)
    before = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(2, 3069)}
    _put(detail, EXCEL_ROW, 5, "完全匹配")
    _put(detail, EXCEL_ROW, 8, PAGE)
    _put(detail, EXCEL_ROW, 10, 1)
    _put(detail, EXCEL_ROW, 11, SUMMARY)
    _put(detail, EXCEL_ROW, 12, BASIS)
    _put(detail, EXCEL_ROW, 13, "高")
    _put(detail, EXCEL_ROW, 14, "官网")
    _put(detail, EXCEL_ROW, 15, "惠普")
    _put(detail, EXCEL_ROW, 16, None)
    param_row = params.max_row + 1
    for col, cell in enumerate(["网络", SID, HP, MODEL, "完全匹配", FIELDS[0][0], FIELDS[0][1], FIELDS[0][2]], 1):
        _put(params, param_row, col, cell)
    for row, values in before.items():
        now = [detail.cell(row, col).value for col in range(1, 17)]
        if row != EXCEL_ROW and now != values:
            raise SystemExit(f"第 {row} 行被改动")
        if row == EXCEL_ROW:
            for col in (1, 2, 3, 4, 6, 7, 9):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(col)
    if detail.cell(3068, 2).value != "NET-04261" or detail.cell(3068, 5).value != "仍未找到":
        raise SystemExit("7203dl")
    if detail.cell(3065, 6).value != "ProCurve MSM710" or detail.cell(3066, 6).value != "ProCurve MSM760":
        raise SystemExit("MSM")
    if params.max_row != 7714 or wb["待核"].max_row != 225 or wb["三方来源"].max_row != 451 or wb["并入别名"].max_row != 37:
        raise SystemExit("数量不对")
    if detail.cell(3069, 2).value:
        raise SystemExit("追加了明细")
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这一条：完全匹配 1。7102dl 快速入门只写入基座网口和控制口，没有抄 7203dl。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("updated", SID)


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

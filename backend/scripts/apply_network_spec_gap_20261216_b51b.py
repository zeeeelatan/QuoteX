"""只改 S1700-52GR-4X 原行。另外六条外观没有口数，保持原规格。"""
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
BATCH = "网络规格补采20261216-b51b"
HW = "华为/HUAWEI"
URL = "https://support.huawei.com/enterprise/zh/doc/EDOC1000063010/ec72c1dd"
SID = "NET-03247"
KEEP = {
    "NET-03231": (46372, "最大功耗7.6瓦；外形高43.6毫米，手册没有写U"),
    "NET-03233": (46373, "最大功耗3.9瓦；外形高43.6毫米，手册没有写U"),
    "NET-03234": (46374, "最大功耗14.2瓦；外形高43.6毫米，手册没有写U"),
    "NET-03236": (46375, "最大功耗10.6瓦；外形高43.6毫米，手册没有写U"),
    "NET-03238": (46376, "最大功耗8.7瓦；外形高43.6毫米，手册没有写U"),
    "NET-03244": (46377, "最大功耗24.8瓦；外形高43.6毫米，手册没有写U"),
}
SUMMARY = "最大功耗44.6瓦；外形442.0×220.0×43.6毫米，手册没有写U"
BASIS = "小节标题是 S1700-52GR-4X。规格表写最大功耗44.6瓦、外形442.0×220.0×43.6毫米、部件编码98010642。外观只写了交流供电，没有写电口或光口数量，没有按型号名补口数。43.6毫米没有写成U。"
FIELDS = [("电源", "功耗", "最大功耗44.6瓦"), ("结构", "外形", "442.0×220.0×43.6毫米")]
CHASSIS = {"NET-03224": (46356, 10.0), "NET-03225": (46357, 15.0), "NET-03226": (46370, 15.0), "NET-03227": (46371, 19.0)}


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


def apply(db: Session) -> None:
    if "24.8" in SUMMARY or "28GR" in SUMMARY or any("24.8" in value or "个" in value for _, _, value in FIELDS):
        raise RuntimeError("copied")
    item = one(db, SID)
    if item.model != "S1700-52GR-4X" or item.manufacturer != HW or item.spec_product_id or item.is_archived:
        raise RuntimeError(SID)
    if float(item.rack_units or 0) != 1 or item.original_price != 5000 or item.template_id != "T-SW-ACC-GE":
        raise RuntimeError("price")
    kept = {}
    for standard_id, (spec_id, summary) in KEEP.items():
        current = one(db, standard_id)
        if current.spec_product_id != spec_id or current.spec_summary != summary:
            raise RuntimeError(standard_id)
        kept[standard_id] = (current.spec_summary, current.source_url, current.rack_units, current.original_price, current.template_id)
    chassis = {}
    for standard_id, (spec_id, rack) in CHASSIS.items():
        current = one(db, standard_id)
        if current.spec_product_id != spec_id or float(current.rack_units or 0) != rack:
            raise RuntimeError(standard_id)
        chassis[standard_id] = current.spec_summary
    dump_database()
    spec = DeviceSpecProduct(
        batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
        device_category="网络", collection_result="已提取", field_count=len(FIELDS),
        site="华为", page_url=URL, collect_date="2026-12-16",
        channel_type="官网", channel_note="硬件描述标题是 S1700-52GR-4X。", remark=BASIS, pdf_filename=None,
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
    fresh = one(db, SID)
    if fresh.spec_product_id != spec.id or fresh.original_price != 5000 or fresh.template_id != "T-SW-ACC-GE":
        raise RuntimeError("changed")
    if float(fresh.rack_units or 0) != 1 or fresh.downlink_ports or fresh.uplink_ports or fresh.switching_cap_gbps:
        raise RuntimeError("ports")
    for standard_id, values in kept.items():
        current = one(db, standard_id)
        if (current.spec_summary, current.source_url, current.rack_units, current.original_price, current.template_id) != values:
            raise RuntimeError(standard_id)
    for standard_id, summary in chassis.items():
        if one(db, standard_id).spec_summary != summary:
            raise RuntimeError(standard_id)
    db.commit()
    print("spec", spec.id)


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.max_row != 2618 or detail.cell(2618, 2).value != "NET-03340" or detail.cell(2568, 2).value != "NET-03225":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if wb["待核"].max_row != 211 or wb["三方来源"].max_row != 408 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    before = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(2, detail.max_row + 1)}
    params_before = params.max_row
    located = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    hits = located.get(SID, [])
    if len(hits) != 1:
        raise SystemExit(SID)
    excel_row = hits[0]
    current = before[excel_row]
    if current[3] != "S1700-52GR-4X" or current[4] != "仍未找到" or current[7] != "https://support.huawei.com/enterprise/zh/doc/EDOC1000063010/757b9067":
        raise SystemExit("原行不对")
    _put(detail, excel_row, 5, "完全匹配")
    _put(detail, excel_row, 8, URL)
    _put(detail, excel_row, 10, len(FIELDS))
    _put(detail, excel_row, 11, SUMMARY)
    _put(detail, excel_row, 12, BASIS)
    _put(detail, excel_row, 13, "高")
    _put(detail, excel_row, 14, "官网")
    _put(detail, excel_row, 15, "华为")
    _put(detail, excel_row, 16, None)
    for section, name, value in FIELDS:
        param_row = params.max_row + 1
        for col, cell in enumerate(["网络", SID, HW, "S1700-52GR-4X", "完全匹配", section, name, value], 1):
            _put(params, param_row, col, cell)
    for row_index, values in before.items():
        now = [detail.cell(row_index, col).value for col in range(1, 17)]
        if row_index != excel_row and now != values:
            raise SystemExit(f"第 {row_index} 行被改动")
        if row_index == excel_row:
            for col in (1, 2, 3, 4, 6, 7, 9):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(f"第 {col} 列被改动")
    for standard_id, (_spec_id, summary) in KEEP.items():
        row_index = located[standard_id][0]
        if detail.cell(row_index, 5).value != "完全匹配" or detail.cell(row_index, 11).value != summary:
            raise SystemExit(standard_id)
    if detail.max_row != 2618 or params.max_row != params_before + 2:
        raise SystemExit("行数变了")
    if wb["待核"].max_row != 211 or wb["三方来源"].max_row != 408 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "S1700-52GR-4X 改回原行并写入。另外 6 条外观没有口数，没有改。新补口数 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("written", SID)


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

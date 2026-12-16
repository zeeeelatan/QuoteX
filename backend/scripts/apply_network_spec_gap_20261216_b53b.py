"""只改 NET-03420。写入标题是 S2710-52P-SI-AC 的那一节。"""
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
BATCH = "网络规格补采20261216-b53b"
HW = "华为/HUAWEI"
SID = "NET-03420"
URL = "https://support.huawei.com/enterprise/zh/doc/EDOC1000027342/cb83184e"
SUMMARY = "48个百兆电口，2个千兆光口，2个百兆或千兆光口；不支持PoE；最大功耗38瓦"
BASIS = "小节标题是 S2710-52P-SI-AC。外观写了48个百兆电口、2个千兆光口和2个百兆或千兆光口。不支持PoE，最大功耗38瓦。43.6毫米没有写成U。部件编码02354128。没有抄 PWR 的 PoE 口和 880 瓦。"
FIELDS = [
    ("接口", "端口", "48个百兆电口，2个千兆光口，2个百兆或千兆光口，不支持PoE"),
    ("电源", "功耗", "最大功耗38瓦"),
]
FROZEN = {
    "NET-03400": 46427, "NET-03416": 46428, "NET-03419": 46429, "NET-03421": 46430,
    "NET-03422": 46431, "NET-03426": 46432, "NET-03428": 46433, "NET-03436": 46434,
    "NET-03439": 46435, "NET-03457": 46436,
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


def apply(db: Session) -> None:
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46436:
        raise RuntimeError("spec id")
    item = one(db, SID)
    if item.model != "S2710-52P-SI-AC" or item.manufacturer != HW or item.spec_product_id or item.is_archived:
        raise RuntimeError(SID)
    template_id, price, rack, alias = item.template_id, item.original_price, item.rack_units, item.alias
    frozen = {sid: (one(db, sid).spec_product_id, one(db, sid).spec_summary, one(db, sid).is_archived) for sid in FROZEN}
    if one(db, "NET-03463").is_archived is not True:
        raise RuntimeError("archive")
    if any(frozen[sid][0] != spec_id for sid, spec_id in FROZEN.items()):
        raise RuntimeError("frozen")
    dump_database()
    spec = DeviceSpecProduct(
        batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
        device_category="网络", collection_result="已提取", field_count=len(FIELDS),
        site="华为", page_url=URL, collect_date="2026-12-16",
        channel_type="官网", channel_note="硬件描述标题是该型号。", remark=BASIS, pdf_filename=None,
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
    if fresh.template_id != template_id or fresh.original_price != price or fresh.alias != alias:
        raise RuntimeError(SID)
    if float(fresh.rack_units or 0) != float(rack or 0) or fresh.downlink_ports or fresh.uplink_ports or fresh.switching_cap_gbps:
        raise RuntimeError(SID)
    if fresh.spec_product_id <= 46436 or not fresh.archive_reason is None and fresh.is_archived:
        raise RuntimeError(SID)
    if one(db, "NET-03463").is_archived is not True or one(db, "NET-03463").spec_product_id:
        raise RuntimeError("archive")
    for sid, spec_id in FROZEN.items():
        kept = one(db, sid)
        if kept.spec_product_id != spec_id or kept.spec_summary != frozen[sid][1]:
            raise RuntimeError(sid)
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.cell(2668, 2).value != "NET-03397" or detail.cell(2718, 2).value != "NET-03486":
        raise SystemExit("明细边界不对")
    if wb["待核"].max_row != 214 or wb["三方来源"].max_row != 427 or wb["并入别名"].max_row != 35:
        raise SystemExit("附表边界不对")
    hits = [row for row in range(2, 2719) if detail.cell(row, 2).value == SID]
    if hits != [2676]:
        raise SystemExit(hits)
    before = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(2, 2719)}
    if before[2676][4] != "仍未找到" or before[2676][3] != "S2710-52P-SI-AC":
        raise SystemExit("原行不是仍未找到")
    param_before = params.max_row
    if not params.cell(param_before, 2).value:
        raise SystemExit("参数明细末行是空的")
    _put(detail, 2676, 5, "完全匹配")
    _put(detail, 2676, 8, URL)
    _put(detail, 2676, 10, len(FIELDS))
    _put(detail, 2676, 11, SUMMARY)
    _put(detail, 2676, 12, BASIS)
    _put(detail, 2676, 13, "高")
    _put(detail, 2676, 14, "官网")
    _put(detail, 2676, 15, "华为")
    _put(detail, 2676, 16, None)
    for section, name, value in FIELDS:
        param_row = params.max_row + 1
        for col, cell in enumerate(["网络", SID, HW, "S2710-52P-SI-AC", "完全匹配", section, name, value], 1):
            _put(params, param_row, col, cell)
    for row, values in before.items():
        now = [detail.cell(row, col).value for col in range(1, 17)]
        if row != 2676 and now != values:
            raise SystemExit(f"第 {row} 行被改动")
        if row == 2676:
            for col in (1, 2, 3, 4, 6, 7, 9):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(f"第 {col} 列被改动")
    if detail.cell(2718, 2).value != "NET-03486" or params.max_row != param_before + 2:
        raise SystemExit("行数不对")
    if wb["待核"].max_row != 214 or wb["三方来源"].max_row != 427 or wb["并入别名"].max_row != 35:
        raise SystemExit("附表被改")
    ids = [detail.cell(row, 2).value for row in range(2, 2719)]
    if ids.count(SID) != 1:
        raise SystemExit("新增了编号")
    detail.auto_filter.ref = f"A1:P2718"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-03420 改回原行：小节标题是 S2710-52P-SI-AC，写入完全匹配。没有抄 PWR。")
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

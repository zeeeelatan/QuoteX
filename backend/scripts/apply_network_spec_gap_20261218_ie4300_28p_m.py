"""改 IE4100-12TP-LI 的端口原文，并补上 IE4300-28P-M 的两栏口数。"""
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
OLD = "8个10/100Base-TX电口+2个100/1000Base-X SFP光口+2个10/100/1000Base-T电口"
PORT = "8个10/100Base-TX电口+2个100/1000Base-X SFP光口+2个10/100/1000Base-TX电口"
LI_BASIS = "版本说明型号列是IE4100-12TP-LI。固定端口是8个10/100Base-TX电口、2个100/1000Base-X SFP光口、2个10/100/1000Base-TX电口。满负荷功耗小于等于15W留着。Console不是业务口。没有抄IE4100-12TP-PWR-LI。"
COPPER = "20个10/100/1000Base-T自适应以太网端口"
SFP = "8个SFP口"
SUMMARY = "20个10/100/1000Base-T自适应以太网端口，8个SFP口"
URL = "https://www.h3c.com/cn/d_202206/1636058_30005_0.htm"
M_BASIS = "硬件描述型号列是IE4300-28P-M。固定口是20个10/100/1000Base-T自适应以太网端口，SFP口8个，两栏都写入。功耗静态一栏的交流14.5W和直流14W、满负荷一栏的交流33W和直流32W都没有写入。43.6mm没有写成U。Console不是业务口。没有抄IE4300-12P-PWR-M。"
KEEP = (47266, 47271, 47272, 47289, 47290, 47291, 47292)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969)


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


def neighbor_state(db: Session) -> dict:
    state = {}
    for spec_id in KEEP:
        product = db.get(DeviceSpecProduct, spec_id)
        state[spec_id] = (product.model, product.remark, fields_of(db, spec_id))
    return state


def apply(db: Session) -> int:
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47292:
        raise RuntimeError("max")
    if db.get(DeviceSpecProduct, 47292).model != "LA3608E-GU":
        raise RuntimeError("47292")
    product = db.get(DeviceSpecProduct, 47288)
    if product is None or product.model != "IE4100-12TP-LI":
        raise RuntimeError("47288")
    port = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47288, DeviceSpecField.field_name == "端口").one()
    power = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47288, DeviceSpecField.field_name == "设备功耗").one()
    if port.field_value != OLD or power.field_value != "功耗（满负荷时）≤15W":
        raise RuntimeError((port.field_value, power.field_value))
    li = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-09347").one()
    if li.model != "IE4100-12TP-LI" or li.spec_product_id != 47288 or li.spec_summary != OLD or li.rack_units is not None:
        raise RuntimeError("li")
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-09353").one()
    if item.model != "IE4300-28P-M" or item.manufacturer != "新华三/H3C" or item.spec_product_id or item.is_archived or item.rack_units is not None:
        raise RuntimeError("m")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47292, True):
        raise RuntimeError(sequence)
    before = neighbor_state(db)
    others = {
        row.standard_id: (
            row.model, row.alias, row.original_price, row.template_id, row.spec_product_id,
            row.rack_units, row.spec_summary,
        )
        for row in db.query(NetworkDevice).all()
        if row.standard_id != "NET-09353"
    }
    dump_database()
    port.field_value = PORT
    product.remark = LI_BASIS
    li.spec_summary = PORT
    spec = DeviceSpecProduct(
        batch="网络规格补采20261218-ie4300", manufacturer=item.manufacturer, series=item.series, model=item.model,
        device_category="网络", collection_result="已提取", field_count=2,
        site="H3C", page_url=URL, collect_date="2026-12-18",
        channel_type="官网", channel_note="只抄标题正好是这一款的那一列或订货行。", remark=M_BASIS, pdf_filename=None,
    )
    db.add(spec)
    db.flush()
    if spec.id != 47293:
        raise RuntimeError(spec.id)
    db.add(DeviceSpecField(product_id=spec.id, section="接口", field_name="端口", field_value=COPPER, sort_order=0))
    db.add(DeviceSpecField(product_id=spec.id, section="接口", field_name="端口", field_value=SFP, sort_order=1))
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
    if neighbor_state(db) != before:
        raise RuntimeError("neighbor")
    if power.field_value != "功耗（满负荷时）≤15W" or port.field_value != PORT:
        raise RuntimeError("li field")
    if item.rack_units is not None or item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("columns")
    if li.rack_units is not None or li.spec_product_id != 47288:
        raise RuntimeError("li columns")
    for standard_id, snapshot in others.items():
        row = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        current = (
            row.model, row.alias, row.original_price, row.template_id, row.spec_product_id,
            row.rack_units, row.spec_summary,
        )
        if standard_id == "NET-09347":
            if current[:6] != snapshot[:6] or row.spec_summary != PORT:
                raise RuntimeError("li snapshot")
            continue
        if current != snapshot:
            raise RuntimeError(standard_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    unmapped = db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()
    if unmapped != 6169:
        raise RuntimeError(unmapped)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47293, True):
        raise RuntimeError("sequence")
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
    if detail.cell(5876, 2).value != "NET-09347" or detail.cell(5876, 4).value != "IE4100-12TP-LI" or detail.cell(5876, 5).value != "完全匹配":
        raise SystemExit("LI行不对")
    if detail.cell(5875, 2).value != "NET-09346" or detail.cell(5877, 2).value != "NET-09349":
        raise SystemExit("LI相邻行")
    if detail.cell(5876, 11).value != OLD or params.cell(9043, 2).value != "NET-09347" or params.cell(9043, 7).value != "端口" or params.cell(9043, 8).value != OLD:
        raise SystemExit("LI旧口数不对")
    if params.cell(9044, 8).value != "功耗（满负荷时）≤15W":
        raise SystemExit("功耗被改")
    detail.cell(5876, 11).value = PORT
    detail.cell(5876, 12).value = LI_BASIS
    params.cell(9043, 8).value = PORT
    if detail.cell(5879, 2).value != "NET-09353" or detail.cell(5879, 4).value != "IE4300-28P-M" or detail.cell(5879, 5).value != "待核":
        raise SystemExit("待核行不对")
    hits = [row for row in range(2, detail.max_row + 1) if detail.cell(row, 2).value == "NET-09353"]
    if hits != [5879]:
        raise SystemExit(hits)
    if detail.cell(5878, 2).value != "NET-09352" or detail.cell(5878, 5).value != "完全匹配" or detail.cell(5880, 2).value != "NET-09354":
        raise SystemExit("相邻型号")
    if params.max_row != 9055 or params.cell(9055, 2).value != "NET-09366":
        raise SystemExit("参数边界")
    for col, value in (
        (5, "完全匹配"), (8, URL), (10, 2), (11, SUMMARY), (12, M_BASIS),
        (13, "高"), (14, "官网"), (15, "H3C"), (16, None),
    ):
        _put(detail, 5879, col, value)
    for offset, value in enumerate((COPPER, SFP)):
        row_index = 9056 + offset
        for col, cell in enumerate(["网络", "NET-09353", "新华三/H3C", "IE4300-28P-M", "完全匹配", "接口", "端口", value], 1):
            _put(params, row_index, col, cell)
    if pending.cell(324, 2).value != "NET-09353" or pending.cell(323, 2).value != "NET-09251":
        raise SystemExit("待核表不对")
    pending.delete_rows(324)
    if detail.cell(5918, 2).value != "NET-09403" or detail.cell(5919, 2).value or detail.cell(5876, 11).value != PORT:
        raise SystemExit("明细边界")
    if params.max_row != 9057 or params.cell(9044, 8).value != "功耗（满负荷时）≤15W" or params.cell(9056, 8).value != COPPER or params.cell(9057, 8).value != SFP:
        raise SystemExit("参数追加不对")
    if pending.max_row != 323 or pending.cell(323, 2).value != "NET-09251":
        raise SystemExit("待核表还在")
    params.auto_filter.ref = "A1:H9057"
    pending.auto_filter.ref = "A1:F323"
    wb.save(EXCEL)
    print("excel", 5876, 5879, 9056)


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

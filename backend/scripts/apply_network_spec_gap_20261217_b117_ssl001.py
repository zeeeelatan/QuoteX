"""只补 SSL001 的千兆 DMZ 口。规格号仍是 47266。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
PORT = "4個千兆廣域網埠、8個千兆局域網埠、1個千兆DMZ埠"
OLD = "4個千兆廣域網埠、8個千兆局域網埠"
BASIS = "侠诺产品页标题是SSL001。前文写4个千兆广域网埠、8个千兆局域网埠，后文另有一行内建一个千兆DMZ埠，三个数字都写入。SSL用户数不是网口。19寸没有写成U。没有抄SSL001+或SSL002+。"
KEEP = (47264, 47265, 47267, 47268, 47269, 47270)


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


def neighbor_state(db: Session) -> dict:
    state = {}
    for spec_id in KEEP:
        product = db.get(DeviceSpecProduct, spec_id)
        field = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).one()
        state[spec_id] = (product.model, product.remark, field.field_value)
    return state


def apply(db: Session) -> None:
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47270:
        raise RuntimeError("max")
    product = db.get(DeviceSpecProduct, 47266)
    if product is None or product.model != "SSL001":
        raise RuntimeError("47266")
    field = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47266).one()
    if field.field_value != OLD or field.field_name != "端口":
        raise RuntimeError(field.field_value)
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-09090").one()
    if item.model != "SSL001" or item.spec_product_id != 47266 or item.spec_summary != OLD or item.rack_units is not None:
        raise RuntimeError("device")
    before = neighbor_state(db)
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47270, True):
        raise RuntimeError(sequence)
    dump_database()
    field.field_value = PORT
    product.remark = BASIS
    item.spec_summary = PORT
    db.flush()
    if neighbor_state(db) != before:
        raise RuntimeError("neighbor")
    if item.rack_units is not None or item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("columns")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != sequence:
        raise RuntimeError("sequence")
    db.commit()


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.cell(5741, 2).value != "NET-09090" or detail.cell(5741, 4).value != "SSL001":
        raise SystemExit("明细行不对")
    if detail.cell(5740, 2).value != "NET-09089" or detail.cell(5742, 2).value != "NET-09091":
        raise SystemExit("相邻行")
    detail_hits = [row for row in range(2, detail.max_row + 1) if detail.cell(row, 2).value == "NET-09090"]
    param_hits = [row for row in range(2, params.max_row + 1) if params.cell(row, 2).value == "NET-09090"]
    if detail_hits != [5741] or len(param_hits) != 1:
        raise SystemExit((detail_hits, param_hits))
    if detail.cell(5741, 11).value != OLD or params.cell(param_hits[0], 8).value != OLD:
        raise SystemExit("旧口数不对")
    detail.cell(5741, 11).value = PORT
    detail.cell(5741, 12).value = BASIS
    params.cell(param_hits[0], 8).value = PORT
    if detail.max_row < 5768 or detail.cell(5769, 2).value:
        raise SystemExit("行数变了")
    wb.save(EXCEL)
    print("excel", 5741, param_hits[0])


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

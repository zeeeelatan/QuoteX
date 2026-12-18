"""按前视图改 MSR3600-28-WiNet 的端口原文。规格号仍是 47322。"""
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
OLD = "3个GE WAN接口，24个GE LAN接口，1个SFP接口"
PORT = "千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27"
BASIS = "硬件描述1.1.7前视图型号是MSR3600-28-WiNet。固定口是千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27。页面没有把这些口标成WAN或LAN。USB、RESET、CON/AUX不是业务口。后视图的SIC槽不是固定口。44.2mm没有写成U。交流电源额定功率54W是电源输出，没有当成整机功耗。没有抄MSR3600-28-X1。"
KEEP = (47316, 47317, 47318, 47319, 47320, 47321)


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


def apply(db: Session) -> None:
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47322, True):
        raise RuntimeError("sequence")
    product = db.get(DeviceSpecProduct, 47322)
    if product is None or product.model != "MSR3600-28-WiNet":
        raise RuntimeError("47322")
    port = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47322).one()
    if port.id != 513767 or port.field_name != "端口" or port.field_value != OLD:
        raise RuntimeError(port.field_value)
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-09597").one()
    if item.model != "MSR3600-28-WiNet" or item.spec_product_id != 47322 or item.spec_summary != OLD or item.rack_units is not None:
        raise RuntimeError("device")
    before = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    dump_database()
    port.field_value = PORT
    product.remark = BASIS
    item.spec_summary = PORT
    db.flush()
    if item.spec_product_id != 47322 or item.rack_units is not None or item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("columns")
    if fields_of(db, 47322) != (("端口", PORT),):
        raise RuntimeError("fields")
    for spec_id, snapshot in before.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47322, True):
        raise RuntimeError("sequence moved")
    db.commit()


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.cell(6011, 2).value != "NET-09597" or detail.cell(6011, 4).value != "MSR3600-28-WiNet" or detail.cell(6011, 5).value != "完全匹配":
        raise SystemExit("明细行不对")
    hits = [row for row in range(2, detail.max_row + 1) if detail.cell(row, 2).value == "NET-09597"]
    if hits != [6011]:
        raise SystemExit(hits)
    if detail.cell(6010, 2).value != "NET-09596" or detail.cell(6012, 2).value != "NET-09601":
        raise SystemExit("相邻行")
    if detail.cell(6011, 11).value != OLD or params.cell(9139, 2).value != "NET-09597" or params.cell(9139, 7).value != "端口" or params.cell(9139, 8).value != OLD:
        raise SystemExit("旧口数不对")
    detail.cell(6011, 11).value = PORT
    detail.cell(6011, 12).value = BASIS
    params.cell(9139, 8).value = PORT
    if detail.cell(6018, 2).value != "NET-09617" or detail.cell(6019, 2).value or params.max_row != 9139:
        raise SystemExit("边界")
    wb.save(EXCEL)
    print("excel", 6011, 9139)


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
    print("spec", 47322)


if __name__ == "__main__":
    main()

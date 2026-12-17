"""把蒲公英 X6 的网口从 10/100/1000 改成帮助页上的 100/1000。不追加行。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
OLD_PORT = "2个10/100/1000M WAN口，8个10/100/1000M LAN口，1个USB 3.0"
NEW_PORT = "2个100/1000M WAN口，8个100/1000M LAN口，1个USB 3.0"
OLD_SUMMARY = "2个千兆WAN，8个千兆LAN，1个USB 3.0；2.4GHz 300Mbps，5GHz 867Mbps"
NEW_SUMMARY = "2个100/1000M WAN，8个100/1000M LAN，1个USB 3.0；2.4GHz 300Mbps，5GHz 867Mbps"
OLD_BASIS_SPEED = "接口是2个千兆WAN、8个千兆LAN和1个USB 3.0"
NEW_BASIS_SPEED = "接口是2个100/1000M WAN、8个100/1000M LAN和1个USB 3.0"
WIRELESS = "2.4GHz 300Mbps，5GHz 867Mbps"
HELD = ("NET-05343", "NET-05344", "NET-05354")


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


def apply(db: Session) -> str:
    if db.get(DeviceSpecProduct, 46578) is not None:
        raise RuntimeError("46578")
    item = one(db, "NET-05350")
    if item.model != "X6" or item.manufacturer != "蒲公英/Oray" or item.spec_product_id != 46782:
        raise RuntimeError("device")
    if item.spec_summary != OLD_SUMMARY or item.original_price != 700.0 or item.template_id != "T-RTR-SOHO":
        raise RuntimeError("summary")
    if item.rack_units != 1.0 or item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("ports")
    spec = db.get(DeviceSpecProduct, 46782)
    if spec is None or spec.model != "X6" or OLD_BASIS_SPEED not in (spec.remark or ""):
        raise RuntimeError("spec")
    if "12V/2.5A 是电源接口，没有当成整机功耗" not in spec.remark:
        raise RuntimeError("power")
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 46782).order_by(DeviceSpecField.sort_order).all()
    if len(fields) != 2 or fields[0].field_name != "端口" or fields[0].field_value != OLD_PORT:
        raise RuntimeError("port field")
    if fields[1].field_name != "无线速率" or fields[1].field_value != WIRELESS:
        raise RuntimeError("wireless")
    held = {standard_id: device_snapshot(one(db, standard_id)) for standard_id in HELD}
    for standard_id in HELD:
        if held[standard_id][2] is not None:
            raise RuntimeError(standard_id)
    before_devices = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    before_specs = {
        product.id: (product.model, product.remark, product.field_count, product.pdf_filename)
        for product in db.query(DeviceSpecProduct).all()
    }
    before_fields = {
        field.id: (field.product_id, field.section, field.field_name, field.field_value)
        for field in db.query(DeviceSpecField).all()
    }
    check_excel_before()
    dump_database()
    fields[0].field_value = NEW_PORT
    item.spec_summary = NEW_SUMMARY
    spec.remark = spec.remark.replace(OLD_BASIS_SPEED, NEW_BASIS_SPEED, 1)
    if spec.remark.count(NEW_BASIS_SPEED) != 1 or "千兆" in spec.remark or "10/100/1000" in spec.remark:
        raise RuntimeError("basis")
    if "12V/2.5A 是电源接口，没有当成整机功耗" not in spec.remark:
        raise RuntimeError("power kept")
    db.flush()
    if fields[1].field_value != WIRELESS or item.spec_product_id != 46782:
        raise RuntimeError("kept")
    if item.original_price != 700.0 or item.template_id != "T-RTR-SOHO" or item.rack_units != 1.0:
        raise RuntimeError("price")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("numeric ports")
    for standard_id, snapshot in before_devices.items():
        if standard_id == "NET-05350":
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in before_specs.items():
        product = db.get(DeviceSpecProduct, spec_id)
        current = (product.model, product.remark, product.field_count, product.pdf_filename)
        if spec_id == 46782:
            if current[0] != snapshot[0] or current[2] != snapshot[2] or current[3] != snapshot[3]:
                raise RuntimeError(spec_id)
            continue
        if current != snapshot:
            raise RuntimeError(spec_id)
    for field_id, snapshot in before_fields.items():
        field = db.get(DeviceSpecField, field_id)
        current = (field.product_id, field.section, field.field_name, field.field_value)
        if field_id == fields[0].id:
            if current[:3] != snapshot[:3] or current[3] != NEW_PORT:
                raise RuntimeError(field_id)
            continue
        if current != snapshot:
            raise RuntimeError(field_id)
    if db.get(DeviceSpecProduct, 46578) is not None:
        raise RuntimeError("46578")
    db.commit()
    return spec.remark


def check_excel_before() -> None:
    wb = load_workbook(EXCEL, read_only=True)
    detail, params = wb["明细"], wb["参数明细"]
    pending, third_sheet, alias = wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.max_row not in (3918, 3919) or params.max_row != 8154 or pending.max_row != 242 or third_sheet.max_row != 551 or alias.max_row != 40:
        raise RuntimeError("边界")
    if detail.cell(3918, 2).value != "NET-05411" or detail.cell(3919, 2).value:
        raise RuntimeError("明细末行")
    if detail.cell(3887, 2).value != "NET-05350" or detail.cell(3887, 4).value != "X6":
        raise RuntimeError("明细")
    if detail.cell(3887, 11).value != OLD_SUMMARY or OLD_BASIS_SPEED not in str(detail.cell(3887, 12).value):
        raise RuntimeError("摘要")
    if params.cell(8138, 2).value != "NET-05350" or params.cell(8138, 7).value != "端口" or params.cell(8138, 8).value != OLD_PORT:
        raise RuntimeError("参数")
    if params.cell(8139, 8).value != WIRELESS:
        raise RuntimeError("无线")
    if pending.cell(240, 2).value != "NET-05343" or pending.cell(241, 2).value != "NET-05344" or pending.cell(242, 2).value != "NET-05354":
        raise RuntimeError("待核")
    wb.close()


def update_excel(basis: str) -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.cell(3887, 11).value != OLD_SUMMARY or params.cell(8138, 8).value != OLD_PORT:
        raise SystemExit("写入前变了")
    detail.cell(3887, 11).value = NEW_SUMMARY
    detail.cell(3887, 12).value = basis
    params.cell(8138, 8).value = NEW_PORT
    if detail.max_row not in (3918, 3919) or params.max_row != 8154 or detail.cell(3918, 2).value != "NET-05411" or detail.cell(3919, 2).value:
        raise SystemExit("追加")
    if params.cell(8139, 8).value != WIRELESS or "10/100/1000" in str(detail.cell(3887, 11).value):
        raise SystemExit("改多了")
    wb.save(EXCEL)
    print("excel", 3887, 8138)


def main() -> None:
    db = SessionLocal()
    try:
        basis = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(basis)


if __name__ == "__main__":
    main()

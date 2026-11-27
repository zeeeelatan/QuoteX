"""删除中兴 R5200 G4X（人工核对 248，2026-11-23）。

用户确认直接删除。删四处同一条记录：定价库 server_device 248、
设备库 device_inventory 5778001、报价匹配 lenovo_framework_models 18541、
规格库 device_spec_product 1663。规格没有字段。
报价匹配的 source_ref_id 5394894 已不在设备库，按厂商和型号删除 18541。
不改 R5200 G5，不删报价历史。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_r5200_g4x_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment, ServerDeviceImage  # noqa: E402

MFR = "中兴/ZTE"
MODEL = "R5200 G4X"
DEVICE_ID = 248
SPEC_ID = 1663
FRAME_ID = 18541
INVENTORY_ID = 5778001
STANDARD_ID = "ZTE-H0017"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is not None and (device.manufacturer, (device.model or "").strip(), device.standard_id) != (
            MFR, MODEL, STANDARD_ID
        ):
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} {MODEL}，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if inventory is not None and (inventory.manufacturer, (inventory.model_number or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"库存 {INVENTORY_ID} 不是 {MFR} {MODEL}，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is not None and (spec.manufacturer, (spec.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 {MFR} {MODEL}，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is not None and (frame.brand, (frame.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 {MFR} {MODEL}，未改")
        if device is not None:
            extras = (
                db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
                + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
            )
            if extras:
                raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
            linked = db.query(ServerDevice).filter(
                ServerDevice.spec_product_id == SPEC_ID, ServerDevice.id != DEVICE_ID
            ).count()
            if linked:
                raise SystemExit(f"还有 {linked} 台其他型号挂着规格 {SPEC_ID}，未改")
        others = (
            db.query(ServerDevice).filter(ServerDevice.model == MODEL, ServerDevice.id != DEVICE_ID).count()
            + db.query(DeviceInventory).filter(
                DeviceInventory.model_number == MODEL, DeviceInventory.id != INVENTORY_ID
            ).count()
            + db.query(LenovoFrameworkModel).filter(
                LenovoFrameworkModel.model == MODEL, LenovoFrameworkModel.id != FRAME_ID
            ).count()
            + db.query(DeviceSpecProduct).filter(
                DeviceSpecProduct.model == MODEL, DeviceSpecProduct.id != SPEC_ID
            ).count()
        )
        if others:
            raise SystemExit(f"还有 {others} 条其他 {MODEL}，未改")

        gone = []
        if spec is not None:
            fields = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).all()
            for field in fields:
                db.delete(field)
            gone.append(f"删除规格字段 {len(fields)} 个")
        for label, row in (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", frame)):
            if row is None:
                gone.append(f"{label} 已不在")
            else:
                db.delete(row)
                gone.append(f"删除{label}")
        sibling = db.get(ServerDevice, 249)
        if sibling is None or sibling.model != "R5200 G5":
            raise SystemExit("R5200 G5 不在，未改")
        print("；".join(gone))
        print("R5200 G5 未改")
        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

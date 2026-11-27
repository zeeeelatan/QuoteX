"""删除浪潮 NF360V3（人工核对 1710，2026-11-23）。

用户确认这条直接删除。删四处同一条记录：定价库 server_device 1710、
设备库 device_inventory 5763680、报价匹配 lenovo_framework_models 9458、
规格库 device_spec_product 2603（无官方规格页、无字段）。
报价匹配的 source_ref_id 5380574 已不在设备库，按厂商和型号删除 9458。
不改其他型号，不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_nf360v3_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment, ServerDeviceImage  # noqa: E402

MFR = "浪潮/Inspur"
MODEL = "NF360V3"
DEVICE_ID = 1710
SPEC_ID = 2603
FRAME_ID = 9458
INVENTORY_ID = 5763680
STANDARD_ID = "INSP-H0117"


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
        if spec is not None and spec.fields:
            raise SystemExit(f"规格 {SPEC_ID} 还有字段，未改")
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
        )
        if others:
            raise SystemExit(f"还有 {others} 条其他 {MODEL}，未改")

        gone = []
        for label, row in (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", frame)):
            if row is None:
                gone.append(f"{label} 已不在")
            else:
                db.delete(row)
                gone.append(f"删除{label}")
        print("；".join(gone))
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

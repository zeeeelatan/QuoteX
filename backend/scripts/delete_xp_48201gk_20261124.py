"""删除超集 XP-48201GK（人工核对 2323，2026-11-24）。

用户确认直接删除。只删这一套：
定价库 2323（AMAX-H0024）、设备库 5786481、报价匹配 20060、空规格 1815。
保留 XG-48201GK（2322、5786482、20061、1814）和 XP-48201GV（2324、5786480、20059、1816）。
不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_xp_48201gk_20261124.py [--apply]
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

MFR = "超集/AMAX"
MODEL = "XP-48201GK"
DEVICE_ID = 2323
STANDARD_ID = "AMAX-H0024"
INVENTORY_ID = 5786481
FRAME_ID = 20060
SPEC_ID = 1815
KEEP = (
    (ServerDevice, 2322, "XG-48201GK"),
    (DeviceInventory, 5786482, "XG-48201GK"),
    (LenovoFrameworkModel, 20061, "XG-48201GK"),
    (DeviceSpecProduct, 1814, "XG-48201GK"),
    (ServerDevice, 2324, "XP-48201GV"),
    (DeviceInventory, 5786480, "XP-48201GV"),
    (LenovoFrameworkModel, 20059, "XP-48201GV"),
    (DeviceSpecProduct, 1816, "XP-48201GV"),
)


def _name(row) -> str:
    return (getattr(row, "model", None) or getattr(row, "model_number", None) or "").strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, MODEL, STANDARD_ID):
            raise SystemExit(f"id {DEVICE_ID} 不是超集 XP-48201GK，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if inventory is not None and (inventory.manufacturer, (inventory.model_number or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 XP-48201GK，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is not None and (spec.manufacturer, (spec.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 XP-48201GK，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is not None and (frame.brand, (frame.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 XP-48201GK，未改")
        for model, row_id, expected in KEEP:
            kept = db.get(model, row_id)
            if kept is None or _name(kept) != expected:
                raise SystemExit(f"应保留的 {expected}（{row_id}）不在，未改")
        if device is not None:
            extras = (
                db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
                + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
            )
            if extras:
                raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
            linked = db.query(ServerDevice).filter(
                ServerDevice.spec_product_id == SPEC_ID,
                ServerDevice.id != DEVICE_ID,
            ).count()
            if linked:
                raise SystemExit(f"还有 {linked} 台其他型号挂着规格 {SPEC_ID}，未改")
        others = (
            db.query(ServerDevice).filter(
                ServerDevice.manufacturer == MFR,
                ServerDevice.model == MODEL,
                ServerDevice.id != DEVICE_ID,
            ).count()
            + db.query(DeviceInventory).filter(
                DeviceInventory.manufacturer == MFR,
                DeviceInventory.model_number == MODEL,
                DeviceInventory.id != INVENTORY_ID,
            ).count()
            + db.query(LenovoFrameworkModel).filter(
                LenovoFrameworkModel.brand == MFR,
                LenovoFrameworkModel.model == MODEL,
                LenovoFrameworkModel.id != FRAME_ID,
            ).count()
            + db.query(DeviceSpecProduct).filter(
                DeviceSpecProduct.manufacturer == MFR,
                DeviceSpecProduct.model == MODEL,
                DeviceSpecProduct.id != SPEC_ID,
            ).count()
        )
        if others:
            raise SystemExit(f"还有 {others} 条其他 XP-48201GK，未改")
        gone = []
        if spec is not None:
            fields = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).all()
            for field in fields:
                db.delete(field)
            if fields:
                gone.append(f"删除规格字段 {len(fields)} 个")
        for label, row in (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", frame)):
            if row is None:
                gone.append(f"{label} 已不在")
            else:
                db.delete(row)
                gone.append(f"删除{label}")
        db.flush()
        left = db.query(ServerDevice).filter(
            ServerDevice.manufacturer == MFR,
            ServerDevice.model == MODEL,
        ).count()
        if left:
            raise SystemExit(f"仍有 {left} 条 XP-48201GK，未改")
        for model, row_id, expected in KEEP:
            kept = db.get(model, row_id)
            if kept is None or _name(kept) != expected:
                raise SystemExit(f"{expected}（{row_id}）被误删，未改")
        print("超集 XP-48201GK：" + "；".join(gone))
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

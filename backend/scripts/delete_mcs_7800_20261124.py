"""删除思科 MCS 7800（人工核对 868，2026-11-24）。

用户确认直接删除。只删这一套：
定价库 868（CISC-H0008）、设备库 5771012、报价匹配 13937、空规格 2306。
保留 MCS 7815-I1（869，规格 2307）。
不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_mcs_7800_20261124.py [--apply]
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

MFR = "思科/Cisco"
MODEL = "MCS 7800"
DEVICE_ID = 868
STANDARD_ID = "CISC-H0008"
INVENTORY_ID = 5771012
FRAME_ID = 13937
SPEC_ID = 2306
KEEP = (
    (ServerDevice, 869, "MCS 7815-I1"),
    (DeviceInventory, 5771013, "MCS 7815-I1"),
    (LenovoFrameworkModel, 13938, "MCS 7815-I1"),
    (DeviceSpecProduct, 2307, "MCS 7815-I1"),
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
            raise SystemExit(f"id {DEVICE_ID} 不是思科 MCS 7800，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if inventory is not None and ((inventory.manufacturer or "").strip(), (inventory.model_number or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 MCS 7800，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is not None and ((spec.manufacturer or "").strip(), (spec.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 MCS 7800，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is not None and ((frame.brand or "").strip(), (frame.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 MCS 7800，未改")
        if frame is not None and frame.device_category != "服务器":
            raise SystemExit(f"匹配表 {FRAME_ID} 类别是 {frame.device_category}，未改")
        for model, row_id, expected in KEEP:
            kept = db.get(model, row_id)
            if kept is None or _name(kept) != expected:
                raise SystemExit(f"应保留的 {expected}（{row_id}）不在，未改")
        kept_spec = db.get(DeviceSpecProduct, 2307)
        if kept_spec is None or (kept_spec.field_count or 0) < 4:
            raise SystemExit("MCS 7815-I1 规格字段不足，未改")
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
            raise SystemExit(f"还有 {others} 条其他 MCS 7800，未改")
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
            raise SystemExit(f"仍有 {left} 条 MCS 7800，未改")
        for model, row_id, expected in KEEP:
            kept = db.get(model, row_id)
            if kept is None or _name(kept) != expected:
                raise SystemExit(f"{expected}（{row_id}）被误删，未改")
        kept_spec = db.get(DeviceSpecProduct, 2307)
        if kept_spec is None or (kept_spec.field_count or 0) < 4:
            raise SystemExit("MCS 7815-I1 规格被误改，未改")
        print("思科 MCS 7800：" + "；".join(gone))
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

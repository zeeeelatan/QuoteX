"""删除新华三 R4800 系列（2026-11-24）。

用户确认官网没有 R4800 这个系列，相关型号直接删除。
删除两套记录：
- UniServer R4800 G3：定价库 1461（HC-H0046）、设备库 5782713、报价匹配 19703、规格 3124
- UniServer R4800 G2：定价库 1462（HC-H0047）、设备库 5782714、报价匹配 19704、规格 3125
G2 的设备库、报价匹配和规格型号是 R4800 G2。规格 3125 有 7 个字段，一并删除。
不删 F5 BIG-IP R4800，不删报价历史。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_r4800_series_20261124.py [--apply]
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

MFR = "新华三/H3C"
ROWS = (
    {
        "label": "UniServer R4800 G3",
        "device_id": 1461,
        "model": "UniServer R4800 G3",
        "standard_id": "HC-H0046",
        "inventory_id": 5782713,
        "inventory_model": "UniServer R4800 G3",
        "frame_id": 19703,
        "frame_model": "UniServer R4800 G3",
        "spec_id": 3124,
        "spec_model": "UniServer R4800 G3",
    },
    {
        "label": "UniServer R4800 G2",
        "device_id": 1462,
        "model": "UniServer R4800 G2",
        "standard_id": "HC-H0047",
        "inventory_id": 5782714,
        "inventory_model": "R4800 G2",
        "frame_id": 19704,
        "frame_model": "R4800 G2",
        "spec_id": 3125,
        "spec_model": "R4800 G2",
    },
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        f5_inv = db.get(DeviceInventory, 5751859)
        f5_spec = db.get(DeviceSpecProduct, 7182)
        if f5_inv is None or f5_inv.model_number != "BIG-IP R4800" or f5_spec is None or f5_spec.model != "BIG-IP R4800":
            raise SystemExit("F5 BIG-IP R4800 不在预期位置，未改")

        for item in ROWS:
            device = db.get(ServerDevice, item["device_id"])
            if device is not None and (device.manufacturer, device.model, device.standard_id) != (
                MFR, item["model"], item["standard_id"]
            ):
                raise SystemExit(f"id {item['device_id']} 不是 {item['model']}，未改")
            inventory = db.get(DeviceInventory, item["inventory_id"])
            if inventory is not None and (inventory.manufacturer, (inventory.model_number or "").strip()) != (
                MFR, item["inventory_model"]
            ):
                raise SystemExit(f"库存 {item['inventory_id']} 不是 {item['inventory_model']}，未改")
            spec = db.get(DeviceSpecProduct, item["spec_id"])
            if spec is not None and (spec.manufacturer, (spec.model or "").strip()) != (MFR, item["spec_model"]):
                raise SystemExit(f"规格 {item['spec_id']} 不是 {item['spec_model']}，未改")
            frame = db.get(LenovoFrameworkModel, item["frame_id"])
            if frame is not None and (frame.brand, (frame.model or "").strip()) != (MFR, item["frame_model"]):
                raise SystemExit(f"匹配表 {item['frame_id']} 不是 {item['frame_model']}，未改")
            if device is not None:
                extras = (
                    db.query(ServerDeviceAdjustment).filter_by(standard_id=item["standard_id"]).count()
                    + db.query(ServerDeviceImage).filter_by(standard_id=item["standard_id"]).count()
                )
                if extras:
                    raise SystemExit(f"标准ID {item['standard_id']} 还有调整或图片，未改")
                linked = db.query(ServerDevice).filter(
                    ServerDevice.spec_product_id == item["spec_id"],
                    ServerDevice.id != item["device_id"],
                ).count()
                if linked:
                    raise SystemExit(f"还有 {linked} 台其他型号挂着规格 {item['spec_id']}，未改")
            others = (
                db.query(ServerDevice).filter(
                    ServerDevice.manufacturer == MFR,
                    ServerDevice.model == item["model"],
                    ServerDevice.id != item["device_id"],
                ).count()
                + db.query(DeviceInventory).filter(
                    DeviceInventory.manufacturer == MFR,
                    DeviceInventory.model_number == item["inventory_model"],
                    DeviceInventory.id != item["inventory_id"],
                ).count()
                + db.query(LenovoFrameworkModel).filter(
                    LenovoFrameworkModel.brand == MFR,
                    LenovoFrameworkModel.model == item["frame_model"],
                    LenovoFrameworkModel.id != item["frame_id"],
                ).count()
                + db.query(DeviceSpecProduct).filter(
                    DeviceSpecProduct.manufacturer == MFR,
                    DeviceSpecProduct.model == item["spec_model"],
                    DeviceSpecProduct.id != item["spec_id"],
                ).count()
            )
            if others:
                raise SystemExit(f"还有 {others} 条其他 {item['label']}，未改")

            gone = []
            if spec is not None:
                fields = db.query(DeviceSpecField).filter_by(product_id=item["spec_id"]).all()
                for field in fields:
                    db.delete(field)
                gone.append(f"删除规格字段 {len(fields)} 个")
            for label, row in (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", frame)):
                if row is None:
                    gone.append(f"{label} 已不在")
                else:
                    db.delete(row)
                    gone.append(f"删除{label}")
            print(f"{item['label']}：" + "；".join(gone))

        db.flush()
        left = db.query(ServerDevice).filter(
            ServerDevice.manufacturer == MFR,
            ServerDevice.model.ilike("%R4800%"),
        ).count()
        if left:
            raise SystemExit(f"新华三仍有 {left} 条 R4800，未改")
        if db.get(DeviceInventory, 5751859) is None or db.get(DeviceSpecProduct, 7182) is None:
            raise SystemExit("F5 BIG-IP R4800 被误删，未改")
        print("F5 BIG-IP R4800 未改")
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

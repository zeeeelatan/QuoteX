"""删除当虹科技 Arc-Video-Core-7506（人工核对 860，2026-11-24）。

用户确认直接删除。只删这一套：
定价库 860（ARCV-H0002）、设备库 5756186、报价匹配 4435、空规格 2081。
保留 Live-7605-BY2（861）、MCRecorder-7606（862）、Supervisor-5306（863），
以及设备库里其余 Arc-Video 型号。
不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_arc_video_core_7506_20261124.py [--apply]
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

MFR = "当虹科技/Arcvideo"
MODEL = "Arc-Video-Core-7506"
DEVICE_ID = 860
STANDARD_ID = "ARCV-H0002"
INVENTORY_ID = 5756186
FRAME_ID = 4435
SPEC_ID = 2081
KEEP = (
    (ServerDevice, 861, "Arc-Video-Live-7605-BY2"),
    (DeviceInventory, 5756188, "Arc-Video-Live-7605-BY2"),
    (LenovoFrameworkModel, 4437, "Arc-Video-Live-7605-BY2"),
    (DeviceSpecProduct, 2083, "Arc-Video-Live-7605-BY2"),
    (ServerDevice, 862, "Arc-Video-MCRecorder-7606"),
    (DeviceInventory, 5756189, "Arc-Video-MCRecorder-7606"),
    (LenovoFrameworkModel, 4438, "Arc-Video-MCRecorder-7606"),
    (DeviceSpecProduct, 2084, "Arc-Video-MCRecorder-7606"),
    (ServerDevice, 863, "Arc-Video-Supervisor-5306"),
    (DeviceInventory, 5756190, "Arc-Video-Supervisor-5306"),
    (LenovoFrameworkModel, 4439, "Arc-Video-Supervisor-5306"),
    (DeviceSpecProduct, 2085, "Arc-Video-Supervisor-5306"),
    (DeviceInventory, 5715962, "Arc-Video-ACB-8906"),
    (DeviceInventory, 5715963, "Arc-Video-live-8606"),
    (DeviceInventory, 5715964, "Arc-Video-Live-7605-P"),
    (DeviceInventory, 5715965, "Arc-Video-Live-7605"),
    (DeviceInventory, 5715966, "Arc-Video-Live-G306-D"),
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
            raise SystemExit(f"id {DEVICE_ID} 不是当虹科技 Arc-Video-Core-7506，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if inventory is not None and ((inventory.manufacturer or "").strip(), (inventory.model_number or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 Arc-Video-Core-7506，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is not None and ((spec.manufacturer or "").strip(), (spec.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 Arc-Video-Core-7506，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is not None and ((frame.brand or "").strip(), (frame.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 Arc-Video-Core-7506，未改")
        if frame is not None and frame.device_category != "服务器":
            raise SystemExit(f"匹配表 {FRAME_ID} 类别是 {frame.device_category}，未改")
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
            raise SystemExit(f"还有 {others} 条其他 Arc-Video-Core-7506，未改")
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
            raise SystemExit(f"仍有 {left} 条 Arc-Video-Core-7506，未改")
        for model, row_id, expected in KEEP:
            kept = db.get(model, row_id)
            if kept is None or _name(kept) != expected:
                raise SystemExit(f"{expected}（{row_id}）被误删，未改")
        print("当虹科技 Arc-Video-Core-7506：" + "；".join(gone))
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

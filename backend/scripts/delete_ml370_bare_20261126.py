"""删除惠普裸系列名 ML370（人工核对 1190，2026-11-26）。

库内仅有 ML370 G2（1191）、ML370 G4（1192）、ML370 Gen4（1194），并无 G6，
ML370 为无代次裸系列名。四库联动删除：
定价库 1190（HPHP-H0376）、设备库 5761724、报价匹配 1082、空规格 710。
保留 ML370 G2 / G4 / Gen4，不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_ml370_bare_20261126.py [--apply]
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

MFR = "惠普&慧与/HP&HPE"
MODEL = "ML370"
DEVICE_ID = 1190
STANDARD_ID = "HPHP-H0376"
INVENTORY_ID = 5761724
FRAME_ID = 1082
SPEC_ID = 710

KEEP = (
    (ServerDevice, 1191, "ProLiant ML ML370 G2"),
    (ServerDevice, 1192, "ProLiant ML ML370 G4"),
    (ServerDevice, 1194, "ProLiant ML ML370 Gen4"),
)


def _keep(db) -> None:
    for cls, rid, expected in KEEP:
        row = db.get(cls, rid)
        if row is None or (row.model or "").strip() != expected:
            raise SystemExit(f"应保留的 {expected}（{rid}）不在，未改")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        _keep(db)
        device = db.get(ServerDevice, DEVICE_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        frame = db.get(LenovoFrameworkModel, FRAME_ID)

        if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, MODEL, STANDARD_ID):
            raise SystemExit(f"id {DEVICE_ID} 不是惠普 ML370，未改")
        if inventory is not None and ((inventory.manufacturer or "").strip(), (inventory.model_number or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是惠普 ML370，未改")
        if spec is not None and ((spec.manufacturer or "").strip(), (spec.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是惠普 ML370，未改")
        if frame is not None and ((frame.brand or "").strip(), (frame.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是惠普 ML370，未改")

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

        gone = []
        if spec is not None:
            fields = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).all()
            for f in fields:
                db.delete(f)
            if fields:
                gone.append(f"删除规格字段 {len(fields)} 个")
        for label, row in (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", frame)):
            if row is None:
                gone.append(f"{label} 已不在")
            else:
                db.delete(row)
                gone.append(f"删除{label}")

        db.flush()
        _keep(db)
        print("惠普 ML370：" + "；".join(gone))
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

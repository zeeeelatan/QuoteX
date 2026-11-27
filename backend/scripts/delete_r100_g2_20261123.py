"""删除系列名 R100 G2，不当成可报价型号（人工核对 1435，2026-11-23）。

删四处同一条记录：定价库 server_device 1435、设备库 device_inventory、
报价匹配 lenovo_framework_models、规格库 device_spec_product（无官方规格页、无字段）。
不改其他 R100 型号。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_r100_g2_20261123.py [--apply]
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
from app.models.server_pricing import ServerDevice  # noqa: E402

MFR = "新华三/H3C"
MODEL = "R100 G2"
DEVICE_ID = 1435
SPEC_ID = 3086
FRAME_ID = 16902
INVENTORY_ID = 5775722


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is not None and (device.manufacturer, (device.model or "").strip()) != (MFR, MODEL):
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
        others = (db.query(ServerDevice).filter(ServerDevice.model == MODEL, ServerDevice.id != DEVICE_ID).count()
                  + db.query(DeviceInventory).filter(DeviceInventory.model_number == MODEL,
                                                     DeviceInventory.id != INVENTORY_ID).count())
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

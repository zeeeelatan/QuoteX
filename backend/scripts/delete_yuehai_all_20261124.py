"""删除越海扬波剩余全部型号（人工核对，2026-11-24）。

用户确认：越海扬波相关的所有型号删除。
D9000、D9200 已在本日前两次删除。本批只剩 T9200：
定价库 2327（YUEH-H0003）、设备库 5777304、报价匹配 17984、空规格 2149。
设备库和报价匹配的厂商名末尾有空格，核对时去掉空格。
若还发现其他越海扬波型号，中止，不删。
不删品牌字典、品牌系数和报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_yuehai_all_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import or_  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice,
    ServerDeviceAdjustment,
    ServerDeviceImage,
    ServerPricingBrand,
)

MFR = "越海扬波/yue hai yang bo"
MODEL = "T9200"
DEVICE_ID = 2327
STANDARD_ID = "YUEH-H0003"
INVENTORY_ID = 5777304
FRAME_ID = 17984
SPEC_ID = 2149
BRAND_COEFFICIENT_ID = 532


def _brand(value) -> str:
    return (value or "").strip()


def _name(row) -> str:
    return (getattr(row, "model", None) or getattr(row, "model_number", None) or "").strip()


def _brand_rows(db, model, column):
    return [
        row for row in db.query(model).filter(or_(
            column.ilike("%越海扬波%"),
            column.ilike("%yue hai yang bo%"),
        )).all()
        if _brand(getattr(row, column.key)) == MFR
    ]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        devices = _brand_rows(db, ServerDevice, ServerDevice.manufacturer)
        inventories = _brand_rows(db, DeviceInventory, DeviceInventory.manufacturer)
        frames = _brand_rows(db, LenovoFrameworkModel, LenovoFrameworkModel.brand)
        specs = _brand_rows(db, DeviceSpecProduct, DeviceSpecProduct.manufacturer)
        unexpected = []
        for label, rows, expected_id in (
            ("定价库", devices, DEVICE_ID),
            ("设备库", inventories, INVENTORY_ID),
            ("报价匹配", frames, FRAME_ID),
            ("规格库", specs, SPEC_ID),
        ):
            extra = [f"{label} {row.id} {_name(row)}" for row in rows if row.id != expected_id]
            unexpected.extend(extra)
        if unexpected:
            raise SystemExit("还有名单外的越海扬波型号：" + "；".join(unexpected) + "，未改")
        brand = db.get(ServerPricingBrand, BRAND_COEFFICIENT_ID)
        if brand is None or _brand(brand.manufacturer) != MFR:
            raise SystemExit("品牌系数 532 不是越海扬波，未改")
        device = db.get(ServerDevice, DEVICE_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, MODEL, STANDARD_ID):
            raise SystemExit(f"id {DEVICE_ID} 不是越海扬波 T9200，未改")
        if inventory is not None and (_brand(inventory.manufacturer), (inventory.model_number or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 T9200，未改")
        if spec is not None and (_brand(spec.manufacturer), (spec.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 T9200，未改")
        if frame is not None and (_brand(frame.brand), (frame.model or "").strip()) != (MFR, MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 T9200，未改")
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
        left = (
            _brand_rows(db, ServerDevice, ServerDevice.manufacturer)
            + _brand_rows(db, DeviceInventory, DeviceInventory.manufacturer)
            + _brand_rows(db, LenovoFrameworkModel, LenovoFrameworkModel.brand)
            + _brand_rows(db, DeviceSpecProduct, DeviceSpecProduct.manufacturer)
        )
        if left:
            raise SystemExit(f"仍有 {len(left)} 条越海扬波型号，未改")
        brand = db.get(ServerPricingBrand, BRAND_COEFFICIENT_ID)
        if brand is None or _brand(brand.manufacturer) != MFR:
            raise SystemExit("品牌系数被误删，未改")
        print("越海扬波 T9200：" + "；".join(gone))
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

"""删除超云所有以 G1 结尾的型号（人工核对，2026-11-24）。

用户确认：超云品牌中后缀为 G1 的型号全部删除。G10、G11、G12 不删。
本批 7 条：R7210 G1、R7410 G1、R8420 G1、R8424 G1、R8428 G1、R9440 G1、T8520 G1。
保留无后缀 R7410，以及 R8428 G11、R8488 G12、T8520 G11。
不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_supercloud_g1_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment, ServerDeviceImage  # noqa: E402

MFR = "超云/SuperCloud"
G1 = re.compile(r"(?:^|[^0-9A-Za-z])G1$")
# 定价库、设备库、报价匹配、规格、标准ID、型号
TARGETS = (
    (2099, 5755268, 3659, 1777, "SUPE-H0017", "R7210 G1"),
    (2101, 5755270, 3661, 1779, "SUPE-H0019", "R7410 G1"),
    (2102, 5755271, 3662, 1780, "SUPE-H0020", "R8420 G1"),
    (2103, 5755272, 3663, 1781, "SUPE-H0021", "R8424 G1"),
    (2104, 5755273, 3664, 1782, "SUPE-H0022", "R8428 G1"),
    (2108, 5755277, 3668, 1786, "SUPE-H0026", "R9440 G1"),
    (2109, 5755279, 3670, 1787, "SUPE-H0027", "T8520 G1"),
)
KEEP = (
    (ServerDevice, 2100, "R7410"),
    (DeviceInventory, 5755269, "R7410"),
    (LenovoFrameworkModel, 3660, "R7410"),
    (DeviceSpecProduct, 1778, "R7410"),
    (ServerDevice, 2105, "R8428 G11"),
    (DeviceInventory, 5755274, "R8428 G11"),
    (LenovoFrameworkModel, 3665, "R8428 G11"),
    (DeviceSpecProduct, 1783, "R8428 G11"),
    (ServerDevice, 2107, "R8488 G12"),
    (DeviceInventory, 5755276, "R8488 G12"),
    (LenovoFrameworkModel, 3667, "R8488 G12"),
    (DeviceSpecProduct, 1785, "R8488 G12"),
    (ServerDevice, 2110, "T8520 G11"),
    (DeviceInventory, 5755280, "T8520 G11"),
    (LenovoFrameworkModel, 3671, "T8520 G11"),
    (DeviceSpecProduct, 1788, "T8520 G11"),
)


def _name(row) -> str:
    return (getattr(row, "model", None) or getattr(row, "model_number", None) or "").strip()


def _is_g1(model: str) -> bool:
    return bool(G1.search((model or "").strip()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    expected = {row[5] for row in TARGETS}
    if any(not _is_g1(model) for model in expected):
        raise SystemExit("删除名单里有不是 G1 后缀的型号，未改")
    db = SessionLocal()
    try:
        for model, row_id, name in KEEP:
            kept = db.get(model, row_id)
            if kept is None or _name(kept) != name or _is_g1(name):
                raise SystemExit(f"应保留的 {name}（{row_id}）不在，未改")
        found = {
            row.model
            for row in db.query(ServerDevice).filter(ServerDevice.manufacturer == MFR).all()
            if _is_g1(row.model)
        }
        extra = found - expected
        if extra:
            raise SystemExit(f"还有名单外的超云 G1 型号：{sorted(extra)}，未改")
        gone = []
        for device_id, inventory_id, frame_id, spec_id, standard_id, model in TARGETS:
            device = db.get(ServerDevice, device_id)
            inventory = db.get(DeviceInventory, inventory_id)
            spec = db.get(DeviceSpecProduct, spec_id)
            frame = db.get(LenovoFrameworkModel, frame_id)
            rows = (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", frame))
            if all(row is None for _, row in rows):
                gone.append(f"{model} 已不在")
                continue
            if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, model, standard_id):
                raise SystemExit(f"id {device_id} 不是超云 {model}，未改")
            if inventory is not None and (inventory.manufacturer, (inventory.model_number or "").strip()) != (MFR, model):
                raise SystemExit(f"设备库 {inventory_id} 不是 {model}，未改")
            if spec is not None and (spec.manufacturer, (spec.model or "").strip()) != (MFR, model):
                raise SystemExit(f"规格 {spec_id} 不是 {model}，未改")
            if frame is not None and (frame.brand, (frame.model or "").strip()) != (MFR, model):
                raise SystemExit(f"匹配表 {frame_id} 不是 {model}，未改")
            if device is not None:
                extras = (
                    db.query(ServerDeviceAdjustment).filter_by(standard_id=standard_id).count()
                    + db.query(ServerDeviceImage).filter_by(standard_id=standard_id).count()
                )
                if extras:
                    raise SystemExit(f"标准ID {standard_id} 还有调整或图片，未改")
                linked = db.query(ServerDevice).filter(
                    ServerDevice.spec_product_id == spec_id,
                    ServerDevice.id != device_id,
                ).count()
                if linked:
                    raise SystemExit(f"还有 {linked} 台其他型号挂着规格 {spec_id}，未改")
            copies = (
                db.query(ServerDevice).filter(
                    ServerDevice.manufacturer == MFR,
                    ServerDevice.model == model,
                    ServerDevice.id != device_id,
                ).count()
                + db.query(DeviceInventory).filter(
                    DeviceInventory.manufacturer == MFR,
                    DeviceInventory.model_number == model,
                    DeviceInventory.id != inventory_id,
                ).count()
                + db.query(LenovoFrameworkModel).filter(
                    LenovoFrameworkModel.brand == MFR,
                    LenovoFrameworkModel.model == model,
                    LenovoFrameworkModel.id != frame_id,
                ).count()
                + db.query(DeviceSpecProduct).filter(
                    DeviceSpecProduct.manufacturer == MFR,
                    DeviceSpecProduct.model == model,
                    DeviceSpecProduct.id != spec_id,
                ).count()
            )
            if copies:
                raise SystemExit(f"还有 {copies} 条其他 {model}，未改")
            if spec is not None:
                fields = db.query(DeviceSpecField).filter_by(product_id=spec_id).all()
                for field in fields:
                    db.delete(field)
                if fields:
                    gone.append(f"{model} 删除规格字段 {len(fields)} 个")
            removed = []
            for label, row in rows:
                if row is None:
                    removed.append(f"{label}已不在")
                else:
                    db.delete(row)
                    removed.append(f"删除{label}")
            gone.append(f"{model}：" + "、".join(removed))
        db.flush()
        left = [
            row.model
            for row in db.query(ServerDevice).filter(ServerDevice.manufacturer == MFR).all()
            if _is_g1(row.model)
        ]
        if left:
            raise SystemExit(f"仍有超云 G1 型号：{left}，未改")
        for model, row_id, name in KEEP:
            kept = db.get(model, row_id)
            if kept is None or _name(kept) != name:
                raise SystemExit(f"{name}（{row_id}）被误删，未改")
        print("超云 G1 后缀：" + "；".join(gone))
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

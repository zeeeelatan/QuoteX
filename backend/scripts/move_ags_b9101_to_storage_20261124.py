"""大华 DH-AGS-B9101S3C-B 移出主机、改为存储（人工核对 630，2026-11-24）。

用户确认移出主机设备。删除定价库 630（DAHU-H0001）。
设备库 5786511 的二级分类由主机设备改为存储设备，三级分类清空。
规格 2111 的类别由主机改为存储。报价匹配新增一条存储类别。
不写 SAN/NAS，不改价格，不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/move_ags_b9101_to_storage_20261124.py [--apply]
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
from app.routers.lenovo_framework import normalize_alias  # noqa: E402

MFR = "大华/DAHUA"
MODEL = "DH-AGS-B9101S3C-B"
DEVICE_ID = 630
STANDARD_ID = "DAHU-H0001"
INVENTORY_ID = 5786511
SPEC_ID = 2111
KEEP_ID = 631
KEEP_MODEL = "DH-DSS-H500S2"
RAW_ALIASES = (
    "DH-AGS-B9101S3C-B",
    "DHAGSB9101S3CB",
    "大华 DH-AGS-B9101S3C-B",
    "大华/DAHUA DH-AGS-B9101S3C-B",
)
NOTE = "2026-11-24 用户确认移出主机设备，改为存储设备。三级分类未填，页面没有写 SAN 或 NAS"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, MODEL, STANDARD_ID):
            raise SystemExit(f"id {DEVICE_ID} 不是大华 DH-AGS-B9101S3C-B，未改")
        if device is not None and (device.category_2, device.category_3) != ("主机设备", "X86服务器"):
            raise SystemExit("定价库分类已变，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if inventory is None or (inventory.manufacturer or "").strip() != MFR or (inventory.model_number or "").strip() != MODEL:
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 DH-AGS-B9101S3C-B，未改")
        if (inventory.secondary_category, inventory.tertiary_category) not in (
            ("主机设备", "X86服务器"),
            ("存储设备", None),
        ):
            raise SystemExit(
                f"设备库分类是 {inventory.secondary_category}/{inventory.tertiary_category}，未改"
            )
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是 DH-AGS-B9101S3C-B，未改")
        if spec.device_category not in ("主机", "存储"):
            raise SystemExit(f"规格类别是 {spec.device_category}，未改")
        if (spec.field_count or 0) != 0:
            raise SystemExit("规格已有字段，未改")
        kept = db.get(ServerDevice, KEEP_ID)
        if kept is None or kept.model != KEEP_MODEL:
            raise SystemExit("DH-DSS-H500S2 不在，未改")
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

        done = []
        if inventory.secondary_category != "存储设备":
            inventory.secondary_category = "存储设备"
            inventory.tertiary_category = None
            inventory.remarks = _append(inventory.remarks, NOTE)
            done.append("设备库改为存储设备")
        else:
            done.append("设备库已是存储设备")
        if spec.device_category != "存储":
            spec.device_category = "存储"
            spec.remark = _append(spec.remark, NOTE)
            done.append("规格改为存储")
        else:
            done.append("规格已是存储")

        frames = db.query(LenovoFrameworkModel).filter(
            LenovoFrameworkModel.brand == MFR,
            LenovoFrameworkModel.model == MODEL,
        ).all()
        if any(row.device_category != "存储" for row in frames):
            raise SystemExit("报价匹配里已有其他类别的同名型号，未改")
        frame = frames[0] if frames else None
        wanted = []
        for raw in RAW_ALIASES:
            key = normalize_alias(raw)
            if key and key not in wanted:
                wanted.append(key)
        if frame is None:
            frame = LenovoFrameworkModel(
                device_category="存储",
                brand=MFR,
                model=MODEL,
                source="user_confirmed",
                source_ref_id=INVENTORY_ID,
                aliases=wanted,
                notes=NOTE,
            )
            db.add(frame)
            db.flush()
            done.append(f"报价匹配新增存储 {frame.id}")
        else:
            current = list(frame.aliases or [])
            missing = [key for key in wanted if key not in current]
            if missing:
                frame.aliases = current + missing
                done.append(f"报价匹配补别名 {len(missing)} 条")
            else:
                done.append(f"报价匹配已是存储 {frame.id}")
            frame.notes = _append(frame.notes, NOTE)

        if device is None:
            done.append("定价库已不在")
        else:
            db.delete(device)
            done.append("删除定价库")
        db.flush()
        left = db.query(ServerDevice).filter(
            ServerDevice.manufacturer == MFR,
            ServerDevice.model == MODEL,
        ).count()
        if left:
            raise SystemExit(f"仍有 {left} 条主机定价，未改")
        if db.get(ServerDevice, KEEP_ID).model != KEEP_MODEL:
            raise SystemExit("DH-DSS-H500S2 被误删，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if inventory.secondary_category != "存储设备" or inventory.tertiary_category is not None:
            raise SystemExit("设备库分类未改成存储设备，未改")
        if spec.device_category != "存储":
            raise SystemExit("规格类别未改成存储，未改")
        print("大华 DH-AGS-B9101S3C-B：" + "；".join(done))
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

"""超集 C2412-X4 收成已有 CO2412-X4 的别名（人工核对 2308，2026-11-24）。

正式型号 CO2412-X4（定价库 2311）已在，规格保持不动。
C2412-X4 写入它的别名，并删除独立的这一套：
定价库 2308（AMAX-H0004）、设备库 5755112、报价匹配 3506、空规格 1820。
不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_c2412_x4_20261124.py [--apply]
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
from app.routers.lenovo_framework import normalize_alias  # noqa: E402
from app.server_pricing.config_parser import ModelIndex  # noqa: E402

MFR = "超集/AMAX"
OLD_MODEL = "C2412-X4"
NEW_MODEL = "CO2412-X4"
CANON_ID = 2311
CANON_SPEC = 1823
CANON_INVENTORY = 5755115
CANON_FRAME = 3509
DEVICE_ID = 2308
STANDARD_ID = "AMAX-H0004"
INVENTORY_ID = 5755112
FRAME_ID = 3506
SPEC_ID = 1820
RAW_ALIASES = (
    "C2412-X4",
    "CO2412-X4",
    "C2412X4",
    "CO2412X4",
    "超集 C2412-X4",
    "超集 CO2412-X4",
)
NOTE = "2026-11-24 用户确认 C2412-X4 收成 CO2412-X4 的别名。独立的 C2412-X4 定价行已删除"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        canon = db.get(ServerDevice, CANON_ID)
        if canon is None or canon.manufacturer != MFR or canon.model != NEW_MODEL:
            raise SystemExit(f"id {CANON_ID} 不是超集 CO2412-X4，未改")
        if (
            canon.template_id != "T-R2-2S-D5"
            or canon.generation != "SPR"
            or canon.cpu_sockets != 2
            or canon.memory_slots != 32
            or canon.max_drives != 14
            or canon.rack_units != 2
            or canon.tier != "标准"
            or canon.spec_product_id != CANON_SPEC
        ):
            raise SystemExit(f"CO2412-X4 规格已变，未改")
        canon_spec = db.get(DeviceSpecProduct, CANON_SPEC)
        if canon_spec is None or canon_spec.model != NEW_MODEL or (canon_spec.field_count or 0) < 12:
            raise SystemExit(f"规格 {CANON_SPEC} 不是已采集的 CO2412-X4，未改")
        canon_inv = db.get(DeviceInventory, CANON_INVENTORY)
        if canon_inv is None or canon_inv.model_number != NEW_MODEL:
            raise SystemExit(f"设备库 {CANON_INVENTORY} 不是 CO2412-X4，未改")
        canon_frame = db.get(LenovoFrameworkModel, CANON_FRAME)
        if canon_frame is None or canon_frame.brand != MFR or canon_frame.model != NEW_MODEL:
            raise SystemExit(f"匹配表 {CANON_FRAME} 不是 CO2412-X4，未改")

        names = _aliases(canon.alias)
        if OLD_MODEL not in names:
            canon.alias = "；".join(names + [OLD_MODEL])
            print(f"{CANON_ID} 别名增加：{OLD_MODEL}")
        else:
            print(f"{CANON_ID} 别名已含 {OLD_MODEL}")
        canon.correction_note = _append(canon.correction_note, NOTE)
        wanted = []
        for raw in RAW_ALIASES:
            key = normalize_alias(raw)
            if key and key not in wanted:
                wanted.append(key)
        current = list(canon_frame.aliases or [])
        missing = [key for key in wanted if key not in current]
        for key in missing:
            occupied = (
                db.query(LenovoFrameworkModel)
                .filter(
                    LenovoFrameworkModel.device_category == canon_frame.device_category,
                    LenovoFrameworkModel.id != CANON_FRAME,
                    LenovoFrameworkModel.aliases.contains([key]),
                )
                .first()
            )
            if occupied is not None and occupied.id != FRAME_ID:
                raise SystemExit(f"匹配表 {occupied.id} 已占用别名 {key}，未改")
        if missing:
            canon_frame.aliases = current + missing
            print(f"匹配表 {CANON_FRAME} 别名增加 {len(missing)} 条")

        device = db.get(ServerDevice, DEVICE_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, OLD_MODEL, STANDARD_ID):
            raise SystemExit(f"id {DEVICE_ID} 不是超集 C2412-X4，未改")
        if inventory is not None and (inventory.manufacturer, (inventory.model_number or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 C2412-X4，未改")
        if spec is not None and (spec.manufacturer, (spec.model or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 C2412-X4，未改")
        if frame is not None and (frame.brand, (frame.model or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 C2412-X4，未改")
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
        left = db.query(ServerDevice).filter(
            ServerDevice.manufacturer == MFR,
            ServerDevice.model == OLD_MODEL,
        ).count()
        if left:
            raise SystemExit(f"仍有 {left} 条独立的 C2412-X4，未改")
        if db.get(ServerDevice, CANON_ID).model != NEW_MODEL:
            raise SystemExit("CO2412-X4 被误删，未改")
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        old_hit, old_how = index.match(OLD_MODEL)
        new_hit, new_how = index.match(NEW_MODEL)
        if old_hit != CANON_ID or old_how != "别名" or new_hit != CANON_ID or new_how != "型号":
            raise SystemExit(f"匹配结果 C2412-X4={old_hit}/{old_how}，CO2412-X4={new_hit}/{new_how}，未改")
        print("超集 C2412-X4：" + "；".join(gone))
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

"""把浪潮 SA5280M5 收成 NF5280M5 的别名，并删除独立条目（2026-11-23）。

用户确认：SA SA5280M5 不是独立型号。别名写到定价库 id 1757（NF NF5280M5）
和报价匹配 id 1653（NF5280M5）。删除定价库 1920、设备库 5763992、
报价匹配 1688、规格库 2852 及其字段。
不改 NF5280M5 的模板和价格，不删通配规则 SA52**，不改 NF5280M5-V。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_sa5280m5_20261123.py [--apply]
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
from app.routers.server_pricing import build_context  # noqa: E402

NF_ID = 1757
NF_MODEL = "NF NF5280M5"
FRAME_ID = 1653
FRAME_MODEL = "NF5280M5"
SA_ID = 1920
SA_MODEL = "SA SA5280M5"
SA_STANDARD = "INSP-H0357"
SA_INVENTORY = 5763992
SA_INVENTORY_MODEL = "SA5280M5"
SA_FRAME = 1688
SA_SPEC = 2852
MFR = "浪潮/Inspur"
DEVICE_ALIASES = ("SA5280M5", "SA SA5280M5")
RAW_ALIASES = (
    "SA5280M5",
    "SA SA5280M5",
    "浪潮 SA5280M5",
    "浪潮 SA SA5280M5",
    "浪潮/Inspur SA5280M5",
    "浪潮/Inspur SA SA5280M5",
)
NOTE = "2026-11-23 用户确认 SA5280M5、SA SA5280M5 作为本型号别名，并删除其独立条目与规格"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _device_aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        nf = db.get(ServerDevice, NF_ID)
        if nf is None or nf.manufacturer != MFR or nf.model != NF_MODEL:
            raise SystemExit(f"id {NF_ID} 不是浪潮 {NF_MODEL}，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model != FRAME_MODEL:
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 {FRAME_MODEL}，未改")

        device = db.get(ServerDevice, SA_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, SA_MODEL, SA_STANDARD):
            raise SystemExit(f"id {SA_ID} 不是 {SA_MODEL}，未改")
        inventory = db.get(DeviceInventory, SA_INVENTORY)
        if inventory is not None and (inventory.manufacturer, (inventory.model_number or "").strip()) != (MFR, SA_INVENTORY_MODEL):
            raise SystemExit(f"库存 {SA_INVENTORY} 不是 {SA_INVENTORY_MODEL}，未改")
        sa_frame = db.get(LenovoFrameworkModel, SA_FRAME)
        if sa_frame is not None and (sa_frame.brand, (sa_frame.model or "").strip()) != (MFR, SA_INVENTORY_MODEL):
            raise SystemExit(f"匹配表 {SA_FRAME} 不是 {SA_INVENTORY_MODEL}，未改")
        spec = db.get(DeviceSpecProduct, SA_SPEC)
        if spec is not None and (spec.manufacturer, (spec.model or "").strip()) != (MFR, SA_INVENTORY_MODEL):
            raise SystemExit(f"规格 {SA_SPEC} 不是 {SA_INVENTORY_MODEL}，未改")
        if device is not None:
            extras = (
                db.query(ServerDeviceAdjustment).filter_by(standard_id=SA_STANDARD).count()
                + db.query(ServerDeviceImage).filter_by(standard_id=SA_STANDARD).count()
            )
            if extras:
                raise SystemExit(f"标准ID {SA_STANDARD} 还有调整或图片，未改")
            linked = db.query(ServerDevice).filter(
                ServerDevice.spec_product_id == SA_SPEC, ServerDevice.id != SA_ID
            ).count()
            if linked:
                raise SystemExit(f"还有 {linked} 台其他型号挂着规格 {SA_SPEC}，未改")
        others = (
            db.query(ServerDevice).filter(ServerDevice.model == SA_MODEL, ServerDevice.id != SA_ID).count()
            + db.query(DeviceInventory).filter(
                DeviceInventory.model_number == SA_INVENTORY_MODEL, DeviceInventory.id != SA_INVENTORY
            ).count()
            + db.query(LenovoFrameworkModel).filter(
                LenovoFrameworkModel.model == SA_INVENTORY_MODEL, LenovoFrameworkModel.id != SA_FRAME
            ).count()
        )
        if others:
            raise SystemExit(f"还有 {others} 条其他 {SA_INVENTORY_MODEL}，未改")

        before = build_context(db).compute_device(nf).get("reference_price")
        names = _device_aliases(nf.alias)
        added = [name for name in DEVICE_ALIASES if name not in names]
        if added:
            nf.alias = "；".join(names + added)
            nf.correction_note = _append(nf.correction_note, NOTE)
            print(f"{NF_ID} 别名增加：{'、'.join(added)}")
        else:
            print(f"{NF_ID} 别名已含 SA5280M5")
        wanted = [normalize_alias(raw) for raw in RAW_ALIASES]
        current = list(frame.aliases or [])
        missing = [key for key in wanted if key and key not in current]
        if missing:
            frame.aliases = current + missing
            print(f"匹配表 {FRAME_ID} 别名增加 {len(missing)} 条")
        else:
            print(f"匹配表 {FRAME_ID} 别名已含 SA5280M5")

        gone = []
        if spec is not None:
            fields = db.query(DeviceSpecField).filter_by(product_id=SA_SPEC).all()
            for field in fields:
                db.delete(field)
            gone.append(f"删除规格字段 {len(fields)} 个")
        for label, row in (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", sa_frame)):
            if row is None:
                gone.append(f"{label} 已不在")
            else:
                db.delete(row)
                gone.append(f"删除{label}")
        print("；".join(gone))
        db.flush()
        after = build_context(db).compute_device(nf).get("reference_price")
        if before != after:
            raise SystemExit(f"NF5280M5 参考价由 {before} 变为 {after}，未改")
        print(f"NF5280M5 参考价 {before} → {after}")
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

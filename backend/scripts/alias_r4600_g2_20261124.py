"""把新华三 R4600 收成 UniServer R4600 G2 的别名，并删除独立条目（2026-11-24）。

用户确认：裸名 R4600 作为已有 G2 的别名。别名写到定价库 id 1455
（UniServer R4600 G2）和报价匹配 id 1835（R4600 G2）。
删除定价库 1454、设备库 5782704、报价匹配 19696、规格库 3116。
规格 3116 没有字段。不改 G2 的模板、代际和价格，不改 R4600 G3/G5。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_r4600_g2_20261124.py [--apply]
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
from app.server_pricing.config_parser import ModelIndex  # noqa: E402

G2_ID = 1455
G2_MODEL = "UniServer R4600 G2"
FRAME_ID = 1835
FRAME_MODEL = "R4600 G2"
BARE_ID = 1454
BARE_MODEL = "R4600"
BARE_STANDARD = "HC-H0038"
BARE_INVENTORY = 5782704
BARE_FRAME = 19696
BARE_SPEC = 3116
MFR = "新华三/H3C"
DEVICE_ALIASES = (BARE_MODEL,)
RAW_ALIASES = (
    "R4600",
    "H3C R4600",
    "新华三 R4600",
    "新华三/H3C R4600",
)
NOTE = "2026-11-24 用户确认 R4600 作为本型号别名，并删除其独立条目与空规格"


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
        g2 = db.get(ServerDevice, G2_ID)
        if g2 is None or g2.manufacturer != MFR or g2.model != G2_MODEL:
            raise SystemExit(f"id {G2_ID} 不是 {MFR} {G2_MODEL}，未改")
        if g2.template_id != "T-R1-2S-D4" or g2.generation != "HSW" or g2.cpu_sockets != 2:
            raise SystemExit(f"id {G2_ID} 模板或代际已变，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model != FRAME_MODEL:
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 {FRAME_MODEL}，未改")

        device = db.get(ServerDevice, BARE_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (
            MFR, BARE_MODEL, BARE_STANDARD
        ):
            raise SystemExit(f"id {BARE_ID} 不是 {BARE_MODEL}，未改")
        inventory = db.get(DeviceInventory, BARE_INVENTORY)
        if inventory is not None and (inventory.manufacturer, (inventory.model_number or "").strip()) != (
            MFR, BARE_MODEL
        ):
            raise SystemExit(f"库存 {BARE_INVENTORY} 不是 {BARE_MODEL}，未改")
        bare_frame = db.get(LenovoFrameworkModel, BARE_FRAME)
        if bare_frame is not None and (bare_frame.brand, (bare_frame.model or "").strip()) != (MFR, BARE_MODEL):
            raise SystemExit(f"匹配表 {BARE_FRAME} 不是 {BARE_MODEL}，未改")
        spec = db.get(DeviceSpecProduct, BARE_SPEC)
        if spec is not None and (spec.manufacturer, (spec.model or "").strip()) != (MFR, BARE_MODEL):
            raise SystemExit(f"规格 {BARE_SPEC} 不是 {BARE_MODEL}，未改")
        if device is not None:
            extras = (
                db.query(ServerDeviceAdjustment).filter_by(standard_id=BARE_STANDARD).count()
                + db.query(ServerDeviceImage).filter_by(standard_id=BARE_STANDARD).count()
            )
            if extras:
                raise SystemExit(f"标准ID {BARE_STANDARD} 还有调整或图片，未改")
            linked = db.query(ServerDevice).filter(
                ServerDevice.spec_product_id == BARE_SPEC, ServerDevice.id != BARE_ID
            ).count()
            if linked:
                raise SystemExit(f"还有 {linked} 台其他型号挂着规格 {BARE_SPEC}，未改")
        others = (
            db.query(ServerDevice).filter(ServerDevice.model == BARE_MODEL, ServerDevice.id != BARE_ID).count()
            + db.query(DeviceInventory).filter(
                DeviceInventory.manufacturer == MFR,
                DeviceInventory.model_number == BARE_MODEL,
                DeviceInventory.id != BARE_INVENTORY,
            ).count()
            + db.query(LenovoFrameworkModel).filter(
                LenovoFrameworkModel.brand == MFR,
                LenovoFrameworkModel.model == BARE_MODEL,
                LenovoFrameworkModel.id != BARE_FRAME,
            ).count()
        )
        if others:
            raise SystemExit(f"还有 {others} 条其他 {BARE_MODEL}，未改")

        before = build_context(db).compute_device(g2).get("reference_price")
        names = _device_aliases(g2.alias)
        added = [name for name in DEVICE_ALIASES if name not in names]
        if added:
            g2.alias = "；".join(names + added)
            g2.correction_note = _append(g2.correction_note, NOTE)
            print(f"{G2_ID} 别名增加：{'、'.join(added)}")
        else:
            print(f"{G2_ID} 别名已含 R4600")
        wanted = []
        for raw in RAW_ALIASES:
            key = normalize_alias(raw)
            if key and key not in wanted:
                wanted.append(key)
        current = list(frame.aliases or [])
        missing = [key for key in wanted if key not in current]
        for key in missing:
            clash = (
                db.query(LenovoFrameworkModel)
                .filter(
                    LenovoFrameworkModel.device_category == frame.device_category,
                    LenovoFrameworkModel.id != FRAME_ID,
                    LenovoFrameworkModel.aliases.contains([key]),
                )
                .first()
            )
            if clash is not None:
                raise SystemExit(f"匹配表 {clash.id} 已占用别名 {key}，未改")
        if missing:
            frame.aliases = current + missing
            print(f"匹配表 {FRAME_ID} 别名增加 {len(missing)} 条")
        else:
            print(f"匹配表 {FRAME_ID} 别名已含 R4600")

        gone = []
        if spec is not None:
            fields = db.query(DeviceSpecField).filter_by(product_id=BARE_SPEC).all()
            for field in fields:
                db.delete(field)
            gone.append(f"删除规格字段 {len(fields)} 个")
        for label, row in (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", bare_frame)):
            if row is None:
                gone.append(f"{label} 已不在")
            else:
                db.delete(row)
                gone.append(f"删除{label}")
        print("；".join(gone))
        db.flush()
        rows = db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all()
        hit, how = ModelIndex(rows).match("R4600")
        if hit != G2_ID or how != "别名":
            raise SystemExit(f"R4600 匹配到 {hit}（{how}），未改")
        after_row = build_context(db).compute_device(g2)
        after = after_row.get("reference_price")
        if before != after:
            raise SystemExit(f"R4600 G2 参考价由 {before} 变为 {after}，未改")
        print(f"R4600 现匹配 {hit}（{how}）；G2 参考价 {before} → {after}；CPU {after_row.get('cpu_pn')} × {after_row.get('cpu_qty')}")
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

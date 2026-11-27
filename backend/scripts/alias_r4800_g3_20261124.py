"""新华三 R4800 收成 G3 的别名（人工核对 1461，2026-11-24）。

库内没有单独的 R4800 G3。用户确认裸名就是 G3。
标准名称改为 UniServer R4800 G3，R4800 保留为别名。
代际维持 CL（新华三 G3 为至强可扩展 1/2 代），依据改为补采核实。
未找到 R4800 G3 官网规格页，不改模板、路数、内存槽、盘位和高度。
不改 UniServer R4800 G2。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_r4800_g3_20261124.py [--apply]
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
from app.routers.lenovo_framework import normalize_alias  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.config_parser import ModelIndex  # noqa: E402

DEVICE_ID = 1461
SPEC_ID = 3124
INVENTORY_ID = 5782713
FRAME_ID = 19703
MFR = "新华三/H3C"
OLD_MODEL = "R4800"
NEW_MODEL = "UniServer R4800 G3"
DEVICE_ALIASES = (OLD_MODEL, "R4800 G3", "UniServer R4800")
RAW_ALIASES = (
    "R4800",
    "R4800 G3",
    "UniServer R4800",
    "UniServer R4800 G3",
    "H3C R4800",
    "H3C UniServer R4800 G3",
    "新华三 R4800",
    "新华三/H3C R4800",
    "新华三 UniServer R4800 G3",
)
NOTE = (
    "2026-11-24 用户确认本条为 R4800 G3，标准名称改为 UniServer R4800 G3，R4800 保留为别名。"
    "未找到 R4800 G3 官网规格页，模板、路数、内存槽、盘位和高度未改。代际维持 CL"
)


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
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} 的 R4800，未改")
        if (
            device.template_id != "T-2U2S-D4"
            or device.generation != "CL"
            or device.cpu_sockets != 2
            or device.memory_slots != 24
            or device.max_drives != 26
            or device.rack_units != 2
        ):
            raise SystemExit(f"id {DEVICE_ID} 模板或规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 R4800，未改")
        taken = (
            db.query(DeviceSpecProduct)
            .filter(DeviceSpecProduct.model == NEW_MODEL, DeviceSpecProduct.id != SPEC_ID)
            .first()
        )
        if taken is not None:
            raise SystemExit(f"规格型号 {NEW_MODEL} 已被 id {taken.id} 占用，未改")
        inv = db.get(DeviceInventory, INVENTORY_ID)
        if inv is None or inv.manufacturer != MFR or inv.model_number not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 R4800，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 R4800，未改")
        clash = (
            db.query(LenovoFrameworkModel)
            .filter(
                LenovoFrameworkModel.device_category == frame.device_category,
                LenovoFrameworkModel.brand == MFR,
                LenovoFrameworkModel.model == NEW_MODEL,
                LenovoFrameworkModel.id != FRAME_ID,
            )
            .first()
        )
        if clash is not None:
            raise SystemExit(f"匹配表已有 {NEW_MODEL}（id {clash.id}），未改")
        other = (
            db.query(ServerDevice)
            .filter(ServerDevice.model == NEW_MODEL, ServerDevice.id != DEVICE_ID)
            .first()
        )
        if other is not None:
            raise SystemExit(f"定价库已有 {NEW_MODEL}（id {other.id}），未改")
        g2 = db.get(ServerDevice, 1462)
        if g2 is None or g2.model != "UniServer R4800 G2":
            raise SystemExit("id 1462 不是 UniServer R4800 G2，未改")

        before = build_context(db).compute_device(device)
        before_price = before.get("reference_price")
        if device.model != NEW_MODEL:
            print(f"{DEVICE_ID} 型号 {device.model}→{NEW_MODEL}")
            device.model = NEW_MODEL
        else:
            print(f"{DEVICE_ID} 型号已是 {NEW_MODEL}")
        names = _aliases(device.alias)
        added = [name for name in DEVICE_ALIASES if name not in names]
        if added:
            device.alias = "；".join(names + added)
            print(f"{DEVICE_ID} 别名增加：{'；'.join(added)}")
        else:
            print(f"{DEVICE_ID} 别名已含 R4800")
        device.generation_basis = "补采核实"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        if spec.model != NEW_MODEL:
            print(f"规格 {SPEC_ID} 型号 {spec.model}→{NEW_MODEL}")
            spec.model = NEW_MODEL
        if inv.model_number != NEW_MODEL:
            print(f"设备库 {INVENTORY_ID} 型号 {inv.model_number}→{NEW_MODEL}")
            inv.model_number = NEW_MODEL
        if frame.model != NEW_MODEL:
            print(f"匹配表 {FRAME_ID} 型号 {frame.model}→{NEW_MODEL}")
            frame.model = NEW_MODEL
        wanted = []
        for raw in RAW_ALIASES:
            key = normalize_alias(raw)
            if key and key not in wanted:
                wanted.append(key)
        current = list(frame.aliases or [])
        missing = [key for key in wanted if key not in current]
        for key in missing:
            occupied = (
                db.query(LenovoFrameworkModel)
                .filter(
                    LenovoFrameworkModel.device_category == frame.device_category,
                    LenovoFrameworkModel.id != FRAME_ID,
                    LenovoFrameworkModel.aliases.contains([key]),
                )
                .first()
            )
            if occupied is not None:
                raise SystemExit(f"匹配表 {occupied.id} 已占用别名 {key}，未改")
        if missing:
            frame.aliases = current + missing
            print(f"匹配表 {FRAME_ID} 别名增加 {len(missing)} 条")
        db.flush()
        rows = db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all()
        index = ModelIndex(rows)
        hit, how = index.match("R4800")
        named, named_how = index.match(NEW_MODEL)
        if hit != DEVICE_ID or how != "别名" or named != DEVICE_ID or named_how != "型号":
            raise SystemExit(f"匹配结果 R4800={hit}/{how}，{NEW_MODEL}={named}/{named_how}，未改")
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-5218R" and after.get("cpu_qty") == 2
        if price != before_price or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before_price} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')}，未改"
            )
        g2_after = build_context(db).compute_device(g2).get("reference_price")
        if g2_after != 87000:
            raise SystemExit(f"R4800 G2 参考价变为 {g2_after}，未改")
        print(
            f"参考价 {before_price} → {price}；CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}"
        )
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

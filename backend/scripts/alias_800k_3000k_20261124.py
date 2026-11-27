"""华为 800K 3000K 收成已有 Atlas 800 推理服务器（型号 3000）的别名（人工核对 381，2026-11-24）。

正式型号已在定价库 387（HUAW-H0039）。规格保持不动：
T-GPU-ICX、KP、2 路、32 槽、31 盘、2U、高配、规格 1085。
800K 3000K 写入它的别名，并删除独立的这一套：
定价库 381（HUAW-H0033）、设备库 5759388、报价匹配 6522、空规格 1084。
保留 Atlas 800 推理服务器（型号 3010）（388）。
不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_800k_3000k_20261124.py [--apply]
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

MFR = "华为/HUAWEI"
OLD_MODEL = "800K 3000K"
NEW_MODEL = "Atlas 800 推理服务器 （型号：3000）"
CANON_ID = 387
CANON_SPEC = 1085
CANON_INVENTORY = 5759383
CANON_FRAME = 6517
DEVICE_ID = 381
STANDARD_ID = "HUAW-H0033"
INVENTORY_ID = 5759388
FRAME_ID = 6522
SPEC_ID = 1084
KEEP_ID = 388
KEEP_MODEL = "Atlas 800 推理服务器 （型号：3010）"
RAW_ALIASES = (
    "800K 3000K",
    "800K3000K",
    "华为 800K 3000K",
    "华为/HUAWEI 800K 3000K",
)
NOTE = "2026-11-24 用户确认 800K 3000K 收成 Atlas 800 推理服务器（型号 3000）的别名。独立的 800K 3000K 定价行已删除，正式型号规格未改"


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
            raise SystemExit(f"id {CANON_ID} 不是 Atlas 800 推理服务器（型号 3000），未改")
        if (
            canon.template_id != "T-GPU-ICX"
            or canon.generation != "KP"
            or canon.generation_basis != "规格处理器"
            or canon.cpu_sockets != 2
            or canon.memory_slots != 32
            or canon.max_drives != 31
            or canon.rack_units != 2
            or canon.tier != "高配"
            or canon.machine_class != "GPU"
            or canon.spec_product_id != CANON_SPEC
        ):
            raise SystemExit("Atlas 800 推理服务器（型号 3000）规格已变，未改")
        canon_spec = db.get(DeviceSpecProduct, CANON_SPEC)
        if canon_spec is None or canon_spec.model != NEW_MODEL or (canon_spec.field_count or 0) < 27:
            raise SystemExit(f"规格 {CANON_SPEC} 不是已采集的正式型号，未改")
        canon_inv = db.get(DeviceInventory, CANON_INVENTORY)
        if canon_inv is None or (canon_inv.model_number or "").strip() != NEW_MODEL:
            raise SystemExit(f"设备库 {CANON_INVENTORY} 不是正式型号，未改")
        canon_frame = db.get(LenovoFrameworkModel, CANON_FRAME)
        if canon_frame is None or canon_frame.brand != MFR or canon_frame.model != NEW_MODEL:
            raise SystemExit(f"匹配表 {CANON_FRAME} 不是正式型号，未改")
        kept = db.get(ServerDevice, KEEP_ID)
        if kept is None or kept.model != KEEP_MODEL:
            raise SystemExit("型号 3010 不在，未改")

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
            raise SystemExit(f"id {DEVICE_ID} 不是 800K 3000K，未改")
        if inventory is not None and ((inventory.manufacturer or "").strip(), (inventory.model_number or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 800K 3000K，未改")
        if spec is not None and ((spec.manufacturer or "").strip(), (spec.model or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 800K 3000K，未改")
        if frame is not None and ((frame.brand or "").strip(), (frame.model or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 800K 3000K，未改")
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
            raise SystemExit(f"仍有 {left} 条独立的 800K 3000K，未改")
        canon = db.get(ServerDevice, CANON_ID)
        if canon is None or canon.model != NEW_MODEL or canon.spec_product_id != CANON_SPEC:
            raise SystemExit("正式型号被误改，未改")
        if db.get(ServerDevice, KEEP_ID).model != KEEP_MODEL:
            raise SystemExit("型号 3010 被误删，未改")
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        old_hit, old_how = index.match(OLD_MODEL)
        new_hit, new_how = index.match(NEW_MODEL)
        if old_hit != CANON_ID or old_how != "别名" or new_hit != CANON_ID or new_how != "型号":
            raise SystemExit(f"匹配结果 800K 3000K={old_hit}/{old_how}，正式型号={new_hit}/{new_how}，未改")
        print("华为 800K 3000K：" + "；".join(gone))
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

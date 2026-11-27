"""惠普 ProLiant ML ML370 Gen2 收成已有 ML370 G2 的别名（人工核对 1193，2026-11-24）。

正式型号已在定价库 1191（HPHP-H0377）。规格保持不动：
T-TW-2S-D2、OLD、2 路、6 槽、8 盘、5U、标准、规格 711。
ProLiant ML ML370 Gen2 与简称 ML370 Gen2 写入它的别名，并删除独立的这一套：
定价库 1193（HPHP-H0379）、设备库 5761727、报价匹配 1085、空规格 713。
ML370、ML370 G4、ML370 Gen4 保留。不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_ml370_gen2_20261124.py [--apply]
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

MFR = "惠普&慧与/HP&HPE"
OLD_MODEL = "ProLiant ML ML370 Gen2"
SHORT = "ML370 Gen2"
NEW_MODEL = "ProLiant ML ML370 G2"
CANON_ID = 1191
CANON_SPEC = 711
CANON_INVENTORY = 5761725
CANON_FRAME = 1083
DEVICE_ID = 1193
STANDARD_ID = "HPHP-H0379"
INVENTORY_ID = 5761727
FRAME_ID = 1085
SPEC_ID = 713
KEEP = (
    (ServerDevice, 1190, "ML370"),
    (DeviceInventory, 5761724, "ML370"),
    (LenovoFrameworkModel, 1082, "ML370"),
    (ServerDevice, 1192, "ProLiant ML ML370 G4"),
    (DeviceInventory, 5761726, "ML370 G4"),
    (LenovoFrameworkModel, 1084, "ML370 G4"),
    (DeviceSpecProduct, 712, "ML370 G4"),
    (ServerDevice, 1194, "ProLiant ML ML370 Gen4"),
    (DeviceInventory, 5761728, "ML370 Gen4"),
    (LenovoFrameworkModel, 1086, "ML370 Gen4"),
)
RAW_ALIASES = (
    "ML370 Gen2",
    "ProLiant ML ML370 Gen2",
    "HPE ML370 Gen2",
    "惠普 ML370 Gen2",
)
NOTE = "2026-11-24 用户确认 ProLiant ML ML370 Gen2 收成 ML370 G2 的别名。独立的 Gen2 定价行已删除，正式型号规格未改"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def _name(row) -> str:
    return (getattr(row, "model", None) or getattr(row, "model_number", None) or "").strip()


def _keep(db) -> None:
    for model, row_id, expected in KEEP:
        kept = db.get(model, row_id)
        if kept is None or _name(kept) != expected:
            raise SystemExit(f"应保留的 {expected}（{row_id}）不在，未改")
    g4 = db.get(DeviceSpecProduct, 712)
    if g4 is None or (g4.field_count or 0) < 10:
        raise SystemExit("ML370 G4 规格字段不足，未改")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        canon = db.get(ServerDevice, CANON_ID)
        if canon is None or canon.manufacturer != MFR or canon.model != NEW_MODEL or canon.standard_id != "HPHP-H0377":
            raise SystemExit(f"id {CANON_ID} 不是 ProLiant ML ML370 G2，未改")
        if (
            canon.template_id != "T-TW-2S-D2"
            or canon.generation != "OLD"
            or canon.generation_basis != "官方型号规则"
            or canon.cpu_sockets != 2
            or canon.memory_slots != 6
            or canon.max_drives != 8
            or canon.rack_units != 5
            or canon.tier != "标准"
            or canon.machine_class != "塔式"
            or canon.spec_product_id != CANON_SPEC
        ):
            raise SystemExit("ML370 G2 规格已变，未改")
        canon_spec = db.get(DeviceSpecProduct, CANON_SPEC)
        if canon_spec is None or canon_spec.model != "ML370 G2" or (canon_spec.field_count or 0) < 12:
            raise SystemExit(f"规格 {CANON_SPEC} 不是已采集的 ML370 G2，未改")
        canon_inv = db.get(DeviceInventory, CANON_INVENTORY)
        if canon_inv is None or (canon_inv.manufacturer or "").strip() != MFR or (canon_inv.model_number or "").strip() != "ML370 G2":
            raise SystemExit(f"设备库 {CANON_INVENTORY} 不是 ML370 G2，未改")
        canon_frame = db.get(LenovoFrameworkModel, CANON_FRAME)
        if canon_frame is None or canon_frame.brand != MFR or canon_frame.model != "ML370 G2" or canon_frame.device_category != "服务器":
            raise SystemExit(f"匹配表 {CANON_FRAME} 不是 ML370 G2，未改")
        _keep(db)

        names = _aliases(canon.alias)
        for extra in (SHORT, OLD_MODEL):
            if extra not in names:
                names.append(extra)
                print(f"{CANON_ID} 别名增加：{extra}")
            else:
                print(f"{CANON_ID} 别名已含 {extra}")
        canon.alias = "；".join(names)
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
                raise SystemExit(f"匹配表 {occupied.id}（{occupied.model}）已占用别名 {key}，未改")
        if missing:
            canon_frame.aliases = current + missing
            print(f"匹配表 {CANON_FRAME} 别名增加 {len(missing)} 条")

        device = db.get(ServerDevice, DEVICE_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, OLD_MODEL, STANDARD_ID):
            raise SystemExit(f"id {DEVICE_ID} 不是 ProLiant ML ML370 Gen2，未改")
        if inventory is not None and ((inventory.manufacturer or "").strip(), (inventory.model_number or "").strip()) != (MFR, SHORT):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 ML370 Gen2，未改")
        if spec is not None and ((spec.manufacturer or "").strip(), (spec.model or "").strip()) != (MFR, SHORT):
            raise SystemExit(f"规格 {SPEC_ID} 不是 ML370 Gen2，未改")
        if frame is not None and ((frame.brand or "").strip(), (frame.model or "").strip()) != (MFR, SHORT):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 ML370 Gen2，未改")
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
        left = db.query(ServerDevice).filter(ServerDevice.manufacturer == MFR, ServerDevice.model == OLD_MODEL).count()
        if left:
            raise SystemExit(f"仍有 {left} 条独立的 ML370 Gen2，未改")
        canon = db.get(ServerDevice, CANON_ID)
        if (
            canon is None
            or canon.model != NEW_MODEL
            or canon.spec_product_id != CANON_SPEC
            or canon.memory_slots != 6
            or canon.rack_units != 5
            or canon.max_drives != 8
        ):
            raise SystemExit("正式型号被误改，未改")
        priced = build_context(db).compute_device(canon)
        if priced.get("reference_price") != 25400 or priced.get("cpu_pn") != "CPU-E5430" or priced.get("cpu_qty") != 2:
            raise SystemExit(
                f"正式型号计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        _keep(db)
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        for text, how in ((OLD_MODEL, "别名"), (SHORT, "别名"), (NEW_MODEL, "型号")):
            hit, got = index.match(text)
            if hit != CANON_ID or got != how:
                raise SystemExit(f"匹配结果 {text}={hit}/{got}，未改")
        print("惠普 ML370 Gen2：" + "；".join(gone))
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

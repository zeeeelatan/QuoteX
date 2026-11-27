"""惠普裸名 DL110 收成已有 DL110 Gen10 Plus 的别名（人工核对 966，2026-11-24）。

正式型号已在定价库 10401（HPHP-H0476）。规格保持不动：
T-R1-1S-D4、ICX、1 路、8 槽、4 盘、1U、标准、规格 34716。
DL110 写入它的别名，并删除独立的这一套：
定价库 966（HPHP-H0117）、设备库 5782461、报价匹配 19664、空规格 459。
不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_dl110_gen10_plus_20261124.py [--apply]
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
OLD_MODEL = "DL110"
NEW_MODEL = "DL110 Gen10 Plus"
CANON_ID = 10401
CANON_SPEC = 34716
CANON_INVENTORY = 5788355
CANON_FRAME = 21866
DEVICE_ID = 966
STANDARD_ID = "HPHP-H0117"
INVENTORY_ID = 5782461
FRAME_ID = 19664
SPEC_ID = 459
KEEP = {
    1169: "ProLiant ML ML110 G6",
    1170: "ProLiant ML ML110 G7",
    1171: "ProLiant ML ML110 Gen10",
    1172: "ProLiant ML ML110 Gen6",
    1173: "ProLiant ML ML110 Gen7",
}
RAW_ALIASES = (
    "DL110",
    "ProLiant DL110",
    "HPE DL110",
    "惠普 DL110",
)
NOTE = "2026-11-24 用户确认裸名 DL110 收成 DL110 Gen10 Plus 的别名。独立的 DL110 定价行已删除，正式型号规格未改"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def _keep(db) -> None:
    for device_id, model in KEEP.items():
        row = db.get(ServerDevice, device_id)
        if row is None or row.manufacturer != MFR or row.model != model:
            raise SystemExit(f"保留型号 {model}（{device_id}）不在，未改")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        canon = db.get(ServerDevice, CANON_ID)
        if canon is None or canon.manufacturer != MFR or canon.model != NEW_MODEL or canon.standard_id != "HPHP-H0476":
            raise SystemExit(f"id {CANON_ID} 不是 DL110 Gen10 Plus，未改")
        if (
            canon.template_id != "T-R1-1S-D4"
            or canon.generation != "ICX"
            or canon.generation_basis != "规格处理器"
            or canon.cpu_sockets != 1
            or canon.memory_slots != 8
            or canon.max_drives != 4
            or canon.rack_units != 1
            or canon.tier != "标准"
            or canon.machine_class != "入门单路"
            or canon.spec_product_id != CANON_SPEC
        ):
            raise SystemExit("DL110 Gen10 Plus 规格已变，未改")
        canon_spec = db.get(DeviceSpecProduct, CANON_SPEC)
        if canon_spec is None or canon_spec.model != NEW_MODEL or (canon_spec.field_count or 0) < 8:
            raise SystemExit(f"规格 {CANON_SPEC} 不是已录入的正式型号，未改")
        canon_inv = db.get(DeviceInventory, CANON_INVENTORY)
        if canon_inv is None or (canon_inv.model_number or "").strip() != NEW_MODEL:
            raise SystemExit(f"设备库 {CANON_INVENTORY} 不是正式型号，未改")
        canon_frame = db.get(LenovoFrameworkModel, CANON_FRAME)
        if canon_frame is None or canon_frame.brand != MFR or canon_frame.model != NEW_MODEL:
            raise SystemExit(f"匹配表 {CANON_FRAME} 不是正式型号，未改")
        _keep(db)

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
                raise SystemExit(f"匹配表 {occupied.id}（{occupied.model}）已占用别名 {key}，未改")
        if missing:
            canon_frame.aliases = current + missing
            print(f"匹配表 {CANON_FRAME} 别名增加 {len(missing)} 条")

        device = db.get(ServerDevice, DEVICE_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, OLD_MODEL, STANDARD_ID):
            raise SystemExit(f"id {DEVICE_ID} 不是 DL110，未改")
        if inventory is not None and ((inventory.manufacturer or "").strip(), (inventory.model_number or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 DL110，未改")
        if spec is not None and ((spec.manufacturer or "").strip(), (spec.model or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 DL110，未改")
        if frame is not None and ((frame.brand or "").strip(), (frame.model or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 DL110，未改")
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
            raise SystemExit(f"仍有 {left} 条独立的 DL110，未改")
        canon = db.get(ServerDevice, CANON_ID)
        if (
            canon is None
            or canon.model != NEW_MODEL
            or canon.spec_product_id != CANON_SPEC
            or canon.memory_slots != 8
            or canon.cpu_sockets != 1
            or canon.rack_units != 1
        ):
            raise SystemExit("正式型号被误改，未改")
        priced = build_context(db).compute_device(canon)
        if priced.get("reference_price") != 21800 or priced.get("cpu_pn") != "CPU-E-2336" or priced.get("cpu_qty") != 1:
            raise SystemExit(
                f"正式型号计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        _keep(db)
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        old_hit, old_how = index.match(OLD_MODEL)
        new_hit, new_how = index.match(NEW_MODEL)
        if old_hit != CANON_ID or old_how != "别名" or new_hit != CANON_ID or new_how != "型号":
            raise SystemExit(f"匹配结果 DL110={old_hit}/{old_how}，正式型号={new_hit}/{new_how}，未改")
        print("惠普 DL110：" + "；".join(gone))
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

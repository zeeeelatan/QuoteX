"""华为 H58M-03 收成已有 RH5885 V3 的别名（人工核对 437，2026-11-24）。

正式型号已在定价库 483（HUAW-H0151）。规格保持不动：
T-R4-4S-D4、HSW、4 路、48 槽、23 盘、4U、高配、规格 1209。
H58M-03 写入它的别名，并删除独立的这一套：
定价库 437（HUAW-H0100）、设备库 5759543、报价匹配 6609、空规格 1176。
RH5885 系列其余型号保留。不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_h58m_03_20261124.py [--apply]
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
OLD_MODEL = "H58M-03"
NEW_MODEL = "RH5885 V3"
CANON_ID = 483
CANON_SPEC = 1209
CANON_INVENTORY = 5759576
CANON_FRAME = 1604
DEVICE_ID = 437
STANDARD_ID = "HUAW-H0100"
INVENTORY_ID = 5759543
FRAME_ID = 6609
SPEC_ID = 1176
KEEP = {
    478: "RH5885",
    479: "RH5885H",
    480: "RH5885H V3",
    481: "RH5885H V5",
    482: "RH5885 V2",
    484: "RH5885 V5",
}
ALIAS_INVENTORY = 5761006
RAW_ALIASES = (
    "H58M-03",
    "H58M03",
    "华为 H58M-03",
    "华为/HUAWEI H58M-03",
)
NOTE = "2026-11-24 用户确认 H58M-03 收成 RH5885 V3 的别名。独立的 H58M-03 定价行已删除，正式型号规格未改"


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
    alias_inv = db.get(DeviceInventory, ALIAS_INVENTORY)
    if alias_inv is None or (alias_inv.model_number or "").strip() != "RH-5885 V3":
        raise SystemExit(f"设备库 {ALIAS_INVENTORY} 不是 RH-5885 V3，未改")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        canon = db.get(ServerDevice, CANON_ID)
        if canon is None or canon.manufacturer != MFR or canon.model != NEW_MODEL:
            raise SystemExit(f"id {CANON_ID} 不是 RH5885 V3，未改")
        if (
            canon.template_id != "T-R4-4S-D4"
            or canon.generation != "HSW"
            or canon.generation_basis != "规格处理器"
            or canon.cpu_sockets != 4
            or canon.memory_slots != 48
            or canon.max_drives != 23
            or canon.rack_units != 4
            or canon.tier != "高配"
            or canon.machine_class != "多路(4/8路)"
            or canon.spec_product_id != CANON_SPEC
        ):
            raise SystemExit("RH5885 V3 规格已变，未改")
        canon_spec = db.get(DeviceSpecProduct, CANON_SPEC)
        if canon_spec is None or canon_spec.model != NEW_MODEL or (canon_spec.field_count or 0) < 11:
            raise SystemExit(f"规格 {CANON_SPEC} 不是已采集的正式型号，未改")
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
                raise SystemExit(f"匹配表 {occupied.id} 已占用别名 {key}，未改")
        if missing:
            canon_frame.aliases = current + missing
            print(f"匹配表 {CANON_FRAME} 别名增加 {len(missing)} 条")

        device = db.get(ServerDevice, DEVICE_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (MFR, OLD_MODEL, STANDARD_ID):
            raise SystemExit(f"id {DEVICE_ID} 不是 H58M-03，未改")
        if inventory is not None and ((inventory.manufacturer or "").strip(), (inventory.model_number or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 H58M-03，未改")
        if spec is not None and ((spec.manufacturer or "").strip(), (spec.model or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 H58M-03，未改")
        if frame is not None and ((frame.brand or "").strip(), (frame.model or "").strip()) != (MFR, OLD_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 H58M-03，未改")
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
            raise SystemExit(f"仍有 {left} 条独立的 H58M-03，未改")
        canon = db.get(ServerDevice, CANON_ID)
        if canon is None or canon.model != NEW_MODEL or canon.spec_product_id != CANON_SPEC:
            raise SystemExit("正式型号被误改，未改")
        _keep(db)
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        old_hit, old_how = index.match(OLD_MODEL)
        new_hit, new_how = index.match(NEW_MODEL)
        if old_hit != CANON_ID or old_how != "别名" or new_hit != CANON_ID or new_how != "型号":
            raise SystemExit(f"匹配结果 H58M-03={old_hit}/{old_how}，正式型号={new_hit}/{new_how}，未改")
        print("华为 H58M-03：" + "；".join(gone))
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

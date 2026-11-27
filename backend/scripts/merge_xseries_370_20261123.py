"""IBM eServer xSeries 370 与规格库 xSeries X370 合并（人工核对 2414，2026-11-23）。

用户确认两条是同一型号，标准名称为 IBM eServer xSeries 370。
定价型号、规格库型号、设备库型号和报价匹配型号都改为这个名称。
旧称 eServer xSeries 370、xSeries X370、xSeries370(8681) 保留为别名。
规格 1027 挂到定价 2414。不改模板、盘位和价格。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/merge_xseries_370_20261123.py [--apply]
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

DEVICE_ID = 2414
SPEC_ID = 1027
INVENTORY_ID = 5757306
FRAME_ID = 1551
MFR = "国际商业机器/IBM"
OLD_MODEL = "eServer xSeries 370"
SPEC_MODEL = "xSeries X370"
NEW_MODEL = "IBM eServer xSeries 370"
DEVICE_ALIASES = (OLD_MODEL, SPEC_MODEL, "xSeries370(8681)")
RAW_ALIASES = (
    SPEC_MODEL,
    OLD_MODEL,
    "xSeries370(8681)",
    "IBM xSeries X370",
    "IBM eServer xSeries 370",
    "国际商业机器/IBM xSeries X370",
    "国际商业机器/IBM eServer xSeries 370",
)
NOTE = "2026-11-23 与规格库 xSeries X370 合并，标准名称改为 IBM eServer xSeries 370，并关联规格 1027"
LINK = "人工核对"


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
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} 的 xSeries 370，未改")
        if device.template_id != "T-R5-8S-D2" or device.generation != "OLD" or device.cpu_sockets != 8:
            raise SystemExit(f"id {DEVICE_ID} 模板、代际或路数已变，未改")
        if device.max_drives != 4 or device.memory_slots != 32:
            raise SystemExit(f"id {DEVICE_ID} 盘位或内存槽已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model not in (SPEC_MODEL, NEW_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 xSeries X370，未改")
        other = (db.query(ServerDevice)
                 .filter(ServerDevice.spec_product_id == SPEC_ID, ServerDevice.id != DEVICE_ID)
                 .first())
        if other is not None:
            raise SystemExit(f"规格 {SPEC_ID} 已挂在 id {other.id}，未改")
        taken = (db.query(DeviceSpecProduct)
                 .filter(DeviceSpecProduct.model == NEW_MODEL, DeviceSpecProduct.id != SPEC_ID)
                 .first())
        if taken is not None:
            raise SystemExit(f"规格型号 {NEW_MODEL} 已被 id {taken.id} 占用，未改")
        inv = db.get(DeviceInventory, INVENTORY_ID)
        if inv is None or inv.manufacturer != MFR or inv.model_number not in (SPEC_MODEL, NEW_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 xSeries X370，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model not in (SPEC_MODEL, NEW_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 xSeries X370，未改")
        clash = (db.query(LenovoFrameworkModel)
                 .filter(LenovoFrameworkModel.device_category == frame.device_category,
                         LenovoFrameworkModel.brand == MFR,
                         LenovoFrameworkModel.model == NEW_MODEL,
                         LenovoFrameworkModel.id != FRAME_ID)
                 .first())
        if clash is not None:
            raise SystemExit(f"匹配表已有 {NEW_MODEL}（id {clash.id}），未改")
        before = build_context(db).compute_device(device).get("reference_price")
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
        if device.spec_product_id != SPEC_ID or device.spec_match_method != LINK:
            device.spec_product_id = SPEC_ID
            device.spec_match_method = LINK
            print(f"{DEVICE_ID} 关联规格 {SPEC_ID}")
        else:
            print(f"{DEVICE_ID} 已关联规格 {SPEC_ID}")
        device.correction_note = _append(device.correction_note, NOTE)
        if spec.model != NEW_MODEL:
            print(f"规格 {SPEC_ID} 型号 {spec.model}→{NEW_MODEL}")
            spec.model = NEW_MODEL
        else:
            print(f"规格 {SPEC_ID} 型号已是 {NEW_MODEL}")
        if inv.model_number != NEW_MODEL:
            print(f"设备库 {INVENTORY_ID} 型号 {inv.model_number}→{NEW_MODEL}")
            inv.model_number = NEW_MODEL
        else:
            print(f"设备库 {INVENTORY_ID} 型号已是 {NEW_MODEL}")
        if frame.model != NEW_MODEL:
            print(f"匹配表 {FRAME_ID} 型号 {frame.model}→{NEW_MODEL}")
            frame.model = NEW_MODEL
        else:
            print(f"匹配表 {FRAME_ID} 型号已是 {NEW_MODEL}")
        wanted = []
        for raw in RAW_ALIASES:
            key = normalize_alias(raw)
            if key and key not in wanted:
                wanted.append(key)
        current = list(frame.aliases or [])
        missing = [key for key in wanted if key not in current]
        if missing:
            frame.aliases = current + missing
            print(f"匹配表 {FRAME_ID} 别名增加 {len(missing)} 条")
        else:
            print(f"匹配表 {FRAME_ID} 别名已齐")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        if price != 231800 or before != price or after.get("cpu_pn") != "CPU-E7450" or after.get("cpu_qty") != 8:
            raise SystemExit(f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')}，未改")
        print(f"参考价 {before} → {price}；模板 {device.template_id}、盘位 {device.max_drives} 未改")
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

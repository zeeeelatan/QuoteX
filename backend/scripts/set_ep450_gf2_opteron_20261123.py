"""曙光 EP450-GF2 改挂 Opteron 8000 小型机平台（人工核对 1547，2026-11-23）。

用户确认与 EP450-GF 相同。类别改为小型机，模板改为 T-MINI-OPTERON-M4S-D2，
代际改为 OPT8，处理器沿用每颗 13,500。产品定义从「国产/ARM服务器」改为天演小型机。
内存槽、盘位和高度不动。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_ep450_gf2_opteron_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingTemplate  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 1547
MODEL = "EP450-GF2"
TEMPLATE = "T-MINI-OPTERON-M4S-D2"
GENERATION = "OPT8"
OLD_CLASS = "多路(4/8路)"
NEW_CLASS = "小型机"
OLD_DEF = "国产/ARM服务器"
NEW_DEF = "曙光天演小型机（AMD Opteron 8000）"
NOTE = "2026-11-23 用户确认改挂 Opteron 平台：类别改为小型机，模板 T-MINI-OPTERON-M4S-D2，代际 OPT8，处理器每颗 13,500。产品定义由国产/ARM服务器改为天演小型机。内存槽、盘位、高度未改"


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
        if db.query(ServerPricingTemplate).filter_by(template_id=TEMPLATE).first() is None:
            raise SystemExit(f"模板 {TEMPLATE} 不存在，未改")
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or "曙光" not in (device.manufacturer or "") or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是曙光 {MODEL}，未改")
        if device.machine_class not in (OLD_CLASS, NEW_CLASS):
            raise SystemExit(f"id {DEVICE_ID} 类别是 {device.machine_class}，未改")
        if device.template_id not in ("T-R2-4S-D2", TEMPLATE):
            raise SystemExit(f"id {DEVICE_ID} 模板是 {device.template_id}，未改")
        if device.official_definition not in (OLD_DEF, NEW_DEF):
            raise SystemExit(f"id {DEVICE_ID} 产品定义是 {device.official_definition}，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        changed = False
        if device.machine_class != NEW_CLASS or device.template_id != TEMPLATE or device.generation != GENERATION:
            print(f"{DEVICE_ID}：类别 {device.machine_class} → {NEW_CLASS}，"
                  f"模板 {device.template_id} → {TEMPLATE}，代际 {device.generation} → {GENERATION}")
            device.machine_class = NEW_CLASS
            device.template_id = TEMPLATE
            device.generation = GENERATION
            changed = True
        else:
            print(f"{DEVICE_ID} 已挂 {TEMPLATE}")
        if device.official_definition != NEW_DEF:
            print(f"{DEVICE_ID}：产品定义 {device.official_definition} → {NEW_DEF}")
            device.official_definition = NEW_DEF
            changed = True
        if changed:
            device.correction_note = _append(device.correction_note, NOTE)
        db.flush()
        after = build_context(db).compute_device(device)
        print(f"参考价 {before} → {after.get('reference_price')}；"
              f"CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}")
        if after.get("cpu_unit_price") != 13500 or after.get("cpu_qty") != 4:
            raise SystemExit("处理器不是 4 × 13,500，未改")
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

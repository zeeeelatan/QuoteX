"""新增 Opteron 8000 小型机平台，并把 EP450-GF 挂上（2026-11-23）。

用户确认处理器每颗 13,500 元。平台系数暂取 1，底座用中端小型机底座。
只改 id 1546：模板改为 T-MINI-OPTERON-M4S-D2，代际改为 OPT8。
EP450-GF2 及其他曙光型号不动。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/add_opteron_platform_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.minicomputer import classify  # noqa: E402
from build_minicomputer_model import ensure_params, ensure_parts, ensure_templates  # noqa: E402

DEVICE_ID = 1546
MODEL = "EP450-GF"
TEMPLATE = "T-MINI-OPTERON-M4S-D2"
GENERATION = "OPT8"
NOTE = "2026-11-23 挂上 Opteron 8000 小型机平台：处理器每颗 13,500（用户确认），平台系数 1，模板 T-MINI-OPTERON-M4S-D2，代际 OPT8"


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
        spec = classify("曙光/Sugon", "EP", MODEL)
        if spec.template_id != TEMPLATE or spec.generation != GENERATION:
            raise SystemExit(f"型号规则不是 {TEMPLATE} / {GENERATION}，未改")
        ensure_params(db, False)
        ensure_parts(db, {GENERATION}, False)
        db.flush()
        ensure_templates(db, {("OPTERON", "M", 4, GENERATION)})
        db.flush()

        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or "曙光" not in (device.manufacturer or "") or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是曙光 {MODEL}，未改")
        if device.machine_class != "小型机":
            raise SystemExit(f"id {DEVICE_ID} 类别是 {device.machine_class}，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        changed = False
        if device.template_id != TEMPLATE or device.generation != GENERATION:
            print(f"{DEVICE_ID}：模板 {device.template_id} → {TEMPLATE}，代际 {device.generation} → {GENERATION}")
            device.template_id = TEMPLATE
            device.generation = GENERATION
            device.correction_note = _append(device.correction_note, NOTE)
            changed = True
        else:
            print(f"{DEVICE_ID} 已挂 {TEMPLATE}，代际 {GENERATION}")
        db.flush()
        after = build_context(db).compute_device(device)
        print(f"参考价 {before} → {after.get('reference_price')}；CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}")
        if after.get("cpu_unit_price") != 13500:
            raise SystemExit(f"处理器单价是 {after.get('cpu_unit_price')}，不是 13500，未改")
        if not changed and not args.apply:
            pass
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

"""甲骨文 Blade X4-2B 盘位改为 4（人工核对 1988，2026-11-23）。

Oracle 文档：2 颗 Xeon E5-2600 v2，24 条 DDR3，最多 4 个 2.5 寸盘。
用户确认只改盘位 8→4。模板 T-BL-2S-D3、代际 SNB、路数、内存槽不动。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_blade_x4_2b_drives_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 1988
MFR = "甲骨文&SUN/ORACLE&SUN"
MODEL = "BLADE X4-2B"
TEMPLATE = "T-BL-2S-D3"
NOTE = "2026-11-23 按 Oracle 文档将盘位 8→4（最多 4 个 2.5 寸）。模板、代际、路数、内存槽未改"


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
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} {MODEL}，未改")
        if device.template_id != TEMPLATE or device.generation != "SNB" or device.cpu_sockets != 2:
            raise SystemExit(f"id {DEVICE_ID} 模板、代际或路数已变，未改")
        if device.memory_slots != 24:
            raise SystemExit(f"id {DEVICE_ID} 内存槽已变，未改")
        if device.max_drives not in (8, 4):
            raise SystemExit(f"id {DEVICE_ID} 盘位是 {device.max_drives}，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        if device.max_drives == 8:
            device.max_drives = 4
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：盘位 8→4；模板 {TEMPLATE} 未改")
        else:
            print(f"{DEVICE_ID} 已是 4 盘")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-E5-2650V2" and after.get("cpu_qty") == 2
        if price != 46500 or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')}，未改"
            )
        print(f"参考价 {before} → {price}；CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}")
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

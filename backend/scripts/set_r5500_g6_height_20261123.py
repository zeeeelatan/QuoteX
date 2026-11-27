"""UniServer R5500 G6 高度改为 8U（2026-11-23）。

官网与规格库均为 8U 机箱（高 352.1 mm）。只改这一条的高度，模板、代际和价格不动。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_r5500_g6_height_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402

DEVICE_ID = 1483
MODEL = "UniServer R5500 G6"
OLD = 4.0
NEW = 8.0
NOTE = "2026-11-23 高度 4U 改为 8U；官网与规格库均为 8U 机箱（高 352.1 mm）。模板、代际未改"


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
        if device is None or "新华三" not in (device.manufacturer or "") or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是新华三 {MODEL}，未改")
        current = device.rack_units
        if current not in (OLD, NEW):
            raise SystemExit(f"id {DEVICE_ID} 高度是 {current}，未改")
        if current == OLD:
            device.rack_units = NEW
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：高度 {OLD:g}U → {NEW:g}U；模板 {device.template_id} 未改")
        else:
            print(f"{DEVICE_ID} 高度已是 {NEW:g}U")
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

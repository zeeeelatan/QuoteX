"""UniServer R5500 G7 改为 AI 服务器（8 卡）（2026-11-23）。

规格库写明 GPU 模组为新一代 OAM 8 卡。只改机型类别，高度、模板、代际和价格不动。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_r5500_g7_ai_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402

DEVICE_ID = 1484
MODEL = "UniServer R5500 G7"
OLD = "主流机架(1-2路)"
NEW = "AI服务器(8卡)"
NOTE = "2026-11-23 机型类别由主流机架(1-2路)改为 AI服务器(8卡)；规格为新一代 OAM 8-GPU 模组。高度、模板、代际未改"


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
        if device.machine_class not in (OLD, NEW):
            raise SystemExit(f"id {DEVICE_ID} 类别是 {device.machine_class}，未改")
        if device.template_id != "T-HGX8-D5":
            raise SystemExit(f"id {DEVICE_ID} 模板是 {device.template_id}，未改")
        if device.machine_class == OLD:
            device.machine_class = NEW
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：{OLD} → {NEW}；模板 {device.template_id}，高度 {device.rack_units}U 未改")
        else:
            print(f"{DEVICE_ID} 已是 {NEW}")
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

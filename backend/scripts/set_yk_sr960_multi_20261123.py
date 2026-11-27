"""神州云科 YK SR960 类别改为多路（人工核对 2034，2026-11-23）。

彩页：最多 4 颗第 4 代至强可扩展处理器，64 条 DDR5，4U。
用户确认只改机型类别。模板 T-R4-4S-D5、代际、路数、高度、盘位和价格不动。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_yk_sr960_multi_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 2034
MODEL = "YK SR960"
OLD = "主流机架(1-2路)"
NEW = "多路(4/8路)"
TEMPLATE = "T-R4-4S-D5"
NOTE = "2026-11-23 机型类别由主流机架(1-2路)改为多路(4/8路)；彩页为四路第 4 代至强、4U。模板、代际、路数、高度未改"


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
        if device is None or "神州云科" not in (device.manufacturer or "") or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是神州云科 {MODEL}，未改")
        if device.machine_class not in (OLD, NEW):
            raise SystemExit(f"id {DEVICE_ID} 类别是 {device.machine_class}，未改")
        if device.template_id != TEMPLATE or device.generation != "SPR" or device.cpu_sockets != 4:
            raise SystemExit(f"id {DEVICE_ID} 模板、代际或路数已变，未改")
        if device.rack_units != 4 or device.memory_slots != 64 or device.max_drives != 32:
            raise SystemExit(f"id {DEVICE_ID} 高度、内存槽或盘位已变，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        if device.machine_class == OLD:
            device.machine_class = NEW
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：{OLD} → {NEW}；模板 {device.template_id} 未改")
        else:
            print(f"{DEVICE_ID} 已是 {NEW}")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-8480+" and after.get("cpu_qty") == 4
        if price != 683000 or before != price or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')}，未改"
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

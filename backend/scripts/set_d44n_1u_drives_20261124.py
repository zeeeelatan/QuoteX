"""云达 D44N-1U 补盘位 12（人工核对 299，2026-11-24）。

官网有两种互斥配置：12 个 2.5 寸，或 16 个 E1.S。
用户确认只把空盘位填为 12。16 不写入。
模板 T-R1-2S-D5、代际 AMD9、路数、内存槽和价格不动。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_d44n_1u_drives_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 299
MFR = "云达/QCT"
MODEL = "D44N-1U"
TEMPLATE = "T-R1-2S-D5"
NOTE = "2026-11-24 盘位由空改为 12（官网 12 个 2.5 寸）。E1.S 的 16 未写入。模板、代际和价格未改"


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
        if device.template_id != TEMPLATE or device.generation != "AMD9" or device.cpu_sockets != 2:
            raise SystemExit(f"id {DEVICE_ID} 模板、代际或路数已变，未改")
        if device.memory_slots != 24 or device.rack_units != 1:
            raise SystemExit(f"id {DEVICE_ID} 内存槽或高度已变，未改")
        if device.max_drives not in (None, 12):
            raise SystemExit(f"id {DEVICE_ID} 盘位是 {device.max_drives}，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        if device.max_drives != 12:
            device.max_drives = 12
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：盘位 空→12")
        else:
            print(f"{DEVICE_ID} 盘位已是 12")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-9355" and after.get("cpu_qty") == 2
        if price != 178400 or before != price or not cpu_ok:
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

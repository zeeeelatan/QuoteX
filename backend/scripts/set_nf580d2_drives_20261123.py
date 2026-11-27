"""浪潮 NF580D2 按经销商参数改类别和盘位（人工核对 1794，2026-11-23）。

参数页：机架式 2U，最多 4 颗 Xeon MP，24 条 DDR2，6 个 3.5 寸热插拔盘。
用户确认：类别改为多路(4/8路)，盘位 8→6。模板 T-R2-4S-D2、高度 2U、
内存槽、代际、路数不动。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_nf580d2_drives_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 1794
MODEL = "NF580D2"
OLD_CLASS = "主流机架(1-2路)"
NEW_CLASS = "多路(4/8路)"
TEMPLATE = "T-R2-4S-D2"
NOTE = ("2026-11-23 按经销商参数：最多 4 颗 Xeon MP、6 个 3.5 寸热插拔盘。"
        "类别 主流机架(1-2路)→多路(4/8路)，盘位 8→6。模板与高度未改")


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
        if device is None or "浪潮" not in (device.manufacturer or "") or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是浪潮 {MODEL}，未改")
        if device.template_id != TEMPLATE or device.rack_units != 2:
            raise SystemExit(f"id {DEVICE_ID} 模板或高度已变，未改")
        if device.generation != "OLD" or device.cpu_sockets != 4 or device.memory_slots != 24:
            raise SystemExit(f"id {DEVICE_ID} 代际、路数或内存槽已变，未改")
        done = device.machine_class == NEW_CLASS and device.max_drives == 6
        pending = device.machine_class == OLD_CLASS and device.max_drives == 8
        if not done and not pending:
            raise SystemExit(
                f"id {DEVICE_ID} 当前是 {device.machine_class} / 盘位 {device.max_drives}，未改"
            )
        before = build_context(db).compute_device(device).get("reference_price")
        if pending:
            device.machine_class = NEW_CLASS
            device.max_drives = 6
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：类别 {OLD_CLASS}→{NEW_CLASS}，盘位 8→6；模板 {TEMPLATE} 未改")
        else:
            print(f"{DEVICE_ID} 已是 {NEW_CLASS} / 6 盘")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-E7450" and after.get("cpu_qty") == 4
        if price != 116500 or not cpu_ok:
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

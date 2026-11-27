"""浪潮 NF520D 按手册改挂 6U 四路模板（人工核对 1732，2026-11-23）。

浪潮用户手册：四路 Xeon MP，16 条 DDR2，10 个热插拔盘，6U 可转塔式机箱。
用户确认：类别改为多路(4/8路)，内存槽 100→16，模板 T-TW-4S-D2→T-R5-4S-D2。
高度 6U、代际、路数、盘位不动。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_nf520d_r5_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 1732
MODEL = "NF520D"
OLD_CLASS = "主流机架(1-2路)"
NEW_CLASS = "多路(4/8路)"
OLD_TEMPLATE = "T-TW-4S-D2"
NEW_TEMPLATE = "T-R5-4S-D2"
NOTE = ("2026-11-23 按浪潮手册改挂：四路 Xeon MP、16 条 DDR2、6U 可转塔式。"
        "类别 主流机架(1-2路)→多路(4/8路)，内存槽 100→16，模板 T-TW-4S-D2→T-R5-4S-D2")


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
        if device.generation != "OLD" or device.cpu_sockets != 4 or device.max_drives != 10:
            raise SystemExit(f"id {DEVICE_ID} 代际、路数或盘位已变，未改")
        if device.rack_units != 6:
            raise SystemExit(f"id {DEVICE_ID} 高度是 {device.rack_units}U，未改")
        done = (
            device.machine_class == NEW_CLASS
            and device.template_id == NEW_TEMPLATE
            and device.memory_slots == 16
        )
        pending = (
            device.machine_class == OLD_CLASS
            and device.template_id == OLD_TEMPLATE
            and device.memory_slots == 100
        )
        if not done and not pending:
            raise SystemExit(
                f"id {DEVICE_ID} 当前是 {device.machine_class} / {device.template_id} / 槽 {device.memory_slots}，未改"
            )
        before = build_context(db).compute_device(device).get("reference_price")
        if pending:
            device.machine_class = NEW_CLASS
            device.template_id = NEW_TEMPLATE
            device.memory_slots = 16
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：类别 {OLD_CLASS}→{NEW_CLASS}，模板 {OLD_TEMPLATE}→{NEW_TEMPLATE}，内存槽 100→16")
        else:
            print(f"{DEVICE_ID} 已是 {NEW_CLASS} / {NEW_TEMPLATE} / 16 槽")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-E7450" and after.get("cpu_qty") == 4
        if price != 119900 or not cpu_ok:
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

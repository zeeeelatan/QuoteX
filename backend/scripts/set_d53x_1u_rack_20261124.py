"""云达 D53X-1U 改挂 1U 机架模板（人工核对 314，2026-11-24）。

官网列在 1U 机架服务器下，外形 440×43.2×780 mm，是整宽 1U。
“(2) per node” 是处理器数量写法，不是多节点机箱。
用户确认只改模板 T-ND-2S-D4→T-R1-2S-D4。代际、路数、内存槽、盘位不动。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_d53x_1u_rack_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 314
MFR = "云达/QCT"
MODEL = "D53X-1U"
OLD_TEMPLATE = "T-ND-2S-D4"
NEW_TEMPLATE = "T-R1-2S-D4"
NOTE = "2026-11-24 整宽 1U 机架，模板 T-ND-2S-D4→T-R1-2S-D4。per node 是处理器写法，不是多节点机箱"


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
        if device.generation != "ICX" or device.cpu_sockets != 2 or device.rack_units != 1:
            raise SystemExit(f"id {DEVICE_ID} 代际、路数或高度已变，未改")
        if device.memory_slots != 32 or device.max_drives != 12:
            raise SystemExit(f"id {DEVICE_ID} 内存槽或盘位已变，未改")
        if device.template_id not in (OLD_TEMPLATE, NEW_TEMPLATE):
            raise SystemExit(f"id {DEVICE_ID} 模板是 {device.template_id}，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        if device.template_id != NEW_TEMPLATE:
            device.template_id = NEW_TEMPLATE
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：模板 {OLD_TEMPLATE}→{NEW_TEMPLATE}")
        else:
            print(f"{DEVICE_ID} 模板已是 {NEW_TEMPLATE}")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-5318Y" and after.get("cpu_qty") == 2
        if price != 91700 or not cpu_ok:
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

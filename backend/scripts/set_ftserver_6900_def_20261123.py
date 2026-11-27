"""Stratus ftServer 6900 更正产品定义（人工核对 238，2026-11-23）。

规格为两侧锁步的容错服务器，不是通用机架。用户确认只改定义。
定义 通用机架服务器→容错服务器（Stratus ftServer）。
模板 T-MINI-FT-M2S-D4、代际、路数和价格不动。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_ftserver_6900_def_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 238
MFR = "Stratus/Stratus"
MODEL = "Stratus ftServer 6900"
OLD_DEF = "通用机架服务器"
NEW_DEF = "容错服务器（Stratus ftServer）"
TEMPLATE = "T-MINI-FT-M2S-D4"
NOTE = "2026-11-23 定义由通用机架服务器改为容错服务器（Stratus ftServer）。模板、代际和价格未改"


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
        if device.template_id != TEMPLATE or device.generation != "SKL" or device.machine_class != "小型机":
            raise SystemExit(f"id {DEVICE_ID} 模板、代际或类别已变，未改")
        if (device.official_definition or "") not in (OLD_DEF, NEW_DEF):
            raise SystemExit(f"id {DEVICE_ID} 定义是 {device.official_definition}，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        if device.official_definition != NEW_DEF:
            device.official_definition = NEW_DEF
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：定义 {OLD_DEF}→{NEW_DEF}")
        else:
            print(f"{DEVICE_ID} 定义已是 {NEW_DEF}")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-5118" and after.get("cpu_qty") == 4
        if price != 442400 or before != price or not cpu_ok:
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

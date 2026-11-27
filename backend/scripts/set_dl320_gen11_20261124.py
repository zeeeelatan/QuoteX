"""惠普 DL320 按 DL320 Gen11 对齐（人工核对 1010，2026-11-24）。

用户指定无代次的 DL320 与 DL320 Gen11（id 1015）一致。
模板 T-1U1S-E→T-R1-1S-D5，代际 E→SPR，内存槽 24→16，盘位 4→10。
规格改挂 Gen11 的规格 516。不改 Gen11，不删空规格 512。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_dl320_gen11_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 1010
SOURCE_ID = 1015
MFR = "惠普&慧与/HP&HPE"
MODEL = "DL320"
SOURCE_MODEL = "DL320 Gen11"
OLD_TEMPLATE = "T-1U1S-E"
NEW_TEMPLATE = "T-R1-1S-D5"
SPEC_ID = 516
NOTE = "2026-11-24 用户指定与 DL320 Gen11 一致：模板 T-1U1S-E→T-R1-1S-D5，代际 E→SPR，内存槽 24→16，盘位 4→10"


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
        source = db.get(ServerDevice, SOURCE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} {MODEL}，未改")
        if source is None or source.manufacturer != MFR or source.model != SOURCE_MODEL:
            raise SystemExit(f"id {SOURCE_ID} 不是 {SOURCE_MODEL}，未改")
        if source.template_id != NEW_TEMPLATE or source.generation != "SPR" or source.cpu_sockets != 1:
            raise SystemExit(f"{SOURCE_MODEL} 模板或代际已变，未改")
        if source.memory_slots != 16 or source.max_drives != 10 or source.rack_units != 1:
            raise SystemExit(f"{SOURCE_MODEL} 槽数、盘位或高度已变，未改")
        if device.template_id not in (OLD_TEMPLATE, NEW_TEMPLATE) or device.cpu_sockets != 1 or device.rack_units != 1:
            raise SystemExit(f"id {DEVICE_ID} 模板、路数或高度已变，未改")
        if device.memory_slots not in (24, 16) or device.max_drives not in (4, 10):
            raise SystemExit(f"id {DEVICE_ID} 内存槽或盘位已变，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        aligned = (
            device.template_id == NEW_TEMPLATE
            and device.generation == "SPR"
            and device.memory_slots == 16
            and device.max_drives == 10
            and device.spec_product_id == SPEC_ID
        )
        if not aligned:
            device.template_id = NEW_TEMPLATE
            device.generation = "SPR"
            device.generation_basis = source.generation_basis
            device.memory_slots = 16
            device.max_drives = 10
            device.machine_class = source.machine_class
            device.official_definition = source.official_definition
            device.tier = source.tier
            device.spec_product_id = SPEC_ID
            device.spec_match_method = "人工核对"
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：模板 {OLD_TEMPLATE}→{NEW_TEMPLATE}，代际 E→SPR，内存槽 24→16，盘位 4→10，规格→{SPEC_ID}")
        else:
            print(f"{DEVICE_ID} 已与 {SOURCE_MODEL} 一致")
        db.flush()
        after = build_context(db).compute_device(device)
        source_price = build_context(db).compute_device(source).get("reference_price")
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-E-2414" and after.get("cpu_qty") == 1
        if price != 74900 or price != source_price or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price}，Gen11 为 {source_price} / {after.get('cpu_pn')} × {after.get('cpu_qty')}，未改"
            )
        print(f"参考价 {before} → {price}；与 Gen11 同为 {source_price}；CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}")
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

"""甲骨文 BLADE X6275 类别改为刀片（人工核对 1995，2026-11-24）。

Sun 手册：一块刀片两个节点，每节点 2 颗至强 5500、12 条内存，高 44 mm。
库里的路数、槽数、盘位和高度已经按单节点相符。只改类别，并改掉「机架服务器」字样。
代际维持 NHM，模板维持 T-BL-2S-D3。X6275 M2 不改。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_blade_x6275_class_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecProduct  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment, ServerDeviceImage  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

MFR = "甲骨文&SUN/ORACLE&SUN"
MODEL = "BLADE X6275"
DEVICE_ID = 1995
STANDARD_ID = "ORAC-H0021"
SPEC_ID = 2354
NOTE = (
    "2026-11-24 按 Sun 手册核对。"
    "2 路、12 槽、盘位空、1U 已按单节点相符。整刀 4 颗处理器和 24 条内存未计价。"
    "类别改为刀片。代际维持 NHM，模板维持 T-BL-2S-D3"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _same_box(device) -> bool:
    return (
        device.template_id == "T-BL-2S-D3"
        and device.generation == "NHM"
        and device.generation_basis == "规格处理器"
        and device.tier == "标准"
        and device.machine_class in ("主流机架(1-2路)", "刀片")
        and device.cpu_sockets == 2
        and device.memory_slots == 12
        and device.max_drives is None
        and device.rack_units == 1
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL or device.standard_id != STANDARD_ID:
            raise SystemExit(f"id {DEVICE_ID} 不是甲骨文 BLADE X6275，未改")
        if not _same_box(device) or device.spec_product_id != SPEC_ID:
            raise SystemExit("BLADE X6275 机箱字段已变，未改")
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.model != MODEL or (spec.field_count or 0) < 6:
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")
        other = db.get(ServerDevice, 1996)
        if other is None or other.model != "BLADE X6275 M2" or other.template_id not in ("T-ND-2S-D3", "T-BL-2S-D3") or other.memory_slots != 12 or other.cpu_sockets != 2:
            raise SystemExit("BLADE X6275 M2（1996）不在，未改")

        device.machine_class = "刀片"
        device.machine_type = "刀片服务器"
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.official_definition = "双节点刀片，按单节点计价：2 颗至强 5500、12 条内存。整刀 4 颗处理器、24 条内存"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.channel_note = "按单节点计价。整刀两个节点、共 4 颗处理器和 24 条内存，未按整刀计价"
        spec.collect_date = "2026-11-24"
        if not _same_box(device) or device.machine_class != "刀片" or device.cpu_sockets != 2 or device.memory_slots != 12:
            raise SystemExit("写入时改动了类别以外的机箱字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if (
            priced.get("reference_price") != 37400
            or priced.get("cpu_pn") != "CPU-X5650"
            or priced.get("cpu_qty") not in (2, 2.0)
        ):
            raise SystemExit(
                f"计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        other = db.get(ServerDevice, 1996)
        if other is None or other.memory_slots != 12 or other.cpu_sockets != 2 or other.rack_units != 1:
            raise SystemExit("BLADE X6275 M2 被误改，未改")
        print(
            f"甲骨文 BLADE X6275：类别刀片；"
            f"参考价 {priced.get('reference_price')}，{priced.get('cpu_pn')} × {priced.get('cpu_qty')}"
        )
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

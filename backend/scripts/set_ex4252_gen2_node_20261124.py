"""惠普 EX4252 Gen2 按单节点计价（人工核对 1164，2026-11-24）。

规格：一块刀片 4 个双路节点。每节点 2 路、24 条内存、最多 1 个 M.2。
整刀最多 4 个 M.2。按单节点写入：路数 4→2，内存槽 96→24，盘位 24→1。
类别改为刀片，模板 T-BL-4S-D5→T-BL2-D5。代际维持 AMD9，高度维持 1U。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_ex4252_gen2_node_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment, ServerDeviceImage  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

MFR = "惠普&慧与/HP&HPE"
MODEL = "EX4252 Gen2 Compute Blade"
DEVICE_ID = 1164
STANDARD_ID = "HPHP-H0347"
SPEC_ID = 736
INVENTORY_ID = 5761732
NOTE = (
    "2026-11-24 按规格按单节点计价。"
    "路数 4→2，内存槽 96→24，盘位 24→1。"
    "整刀为 4 个节点、最多 4 个 M.2，未按整刀计价。"
    "模板 T-BL-4S-D5→T-BL2-D5，类别改为刀片。代际维持 AMD9"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _before_or_after(device) -> bool:
    return (
        device.template_id in ("T-BL-4S-D5", "T-BL2-D5")
        and device.generation == "AMD9"
        and device.generation_basis == "规格处理器"
        and device.tier == "高配"
        and device.machine_class in ("主流机架(1-2路)", "刀片")
        and device.cpu_sockets in (4, 2)
        and device.memory_slots in (96, 24)
        and device.max_drives in (24, 1)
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
            raise SystemExit(f"id {DEVICE_ID} 不是惠普 EX4252 Gen2，未改")
        if not _before_or_after(device) or device.spec_product_id != SPEC_ID:
            raise SystemExit("EX4252 机箱字段已变，未改")
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if spec is None or "EX4252" not in (spec.model or "") or (spec.field_count or 0) < 11:
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")
        if inventory is None or "EX4252" not in (inventory.model_number or ""):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是该型号，未改")
        kept = db.get(ServerDevice, 9138)
        if kept is None or kept.memory_slots != 8 or kept.max_drives != 16 or kept.rack_units not in (4, 4.0):
            raise SystemExit("Power S1014（9138）不在，未改")

        device.cpu_sockets = 2
        device.memory_slots = 24
        device.max_drives = 1
        device.machine_class = "刀片"
        device.template_id = "T-BL2-D5"
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.official_definition = "单槽刀片，按单节点计价：2 路、24 条内存、每节点最多 1 个 M.2。整刀 4 个节点"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.channel_type = spec.channel_type or "手册"
        spec.channel_note = "按单节点计价：2 路、24 槽、每节点最多 1 个 M.2。整刀 4 节点未作为计价单位"
        spec.collect_date = "2026-11-24"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID)}
        row_count = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).count()
        if "计价" not in existing:
            db.add(DeviceSpecField(
                product_id=SPEC_ID,
                field_name="计价",
                field_value="按单节点：2 路、24 条 DIMM、最多 1 个 M.2。整刀 4 个节点、最多 4 个 M.2，未按整刀计价",
                sort_order=11,
            ))
            row_count += 1
        spec.field_count = row_count
        if device.cpu_sockets != 2 or device.memory_slots != 24 or device.max_drives != 1 or device.rack_units != 1 or device.generation != "AMD9":
            raise SystemExit("写入时改动了确认范围以外的字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if (
            priced.get("reference_price") != 201600
            or priced.get("cpu_pn") != "CPU-9554"
            or priced.get("cpu_qty") not in (2, 2.0)
        ):
            raise SystemExit(
                f"计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        kept = db.get(ServerDevice, 9138)
        if kept is None or kept.memory_slots != 8 or kept.max_drives != 16:
            raise SystemExit("Power S1014 被误改，未改")
        print(
            f"惠普 EX4252 Gen2：单节点 2 路、24 槽、盘位 1，规格字段 {spec.field_count} 个；"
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

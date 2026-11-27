"""IBM Power S1014 按 Redpaper 补高度、内存槽和盘位（人工核对 9138，2026-11-24）。

REDP-5675 与安装手册：1 路 Power10，机架形态 4U，8 条 DDIMM，最多 16 个 U.2 NVMe。
高度 2→4，内存槽空→8，盘位空→16。路数、代际 P10、小型机类别不改。
4 核配置的盘数限制不记入满配。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_power_s1014_20261124.py [--apply]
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

MFR = "国际商业机器/IBM"
MODEL = "Power S1014（9105-41B）"
DEVICE_ID = 9138
STANDARD_ID = "IBM-H0246"
SPEC_ID = 923
INVENTORY_ID = 5788083
PAGE = "https://www.redbooks.ibm.com/redpapers/pdfs/redp5675.pdf"
FIELDS = (
    ("形态", "1 路 Power10。机架形态 4U（177.8 mm），另有塔式"),
    ("内存", "8 条 DDIMM，最大 1TB。4 核且选用 IBM i 时最大 64GB"),
    ("硬盘", "最多 16 个 U.2 NVMe。4 核配置盘数更少，盘位按 16 记录"),
)
NOTE = (
    "2026-11-24 按 Redpaper REDP-5675 与安装手册核对。"
    "高度 2→4，内存槽空→8，盘位空→16。"
    "路数维持 1，代际维持 P10，类别维持小型机"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _same(device) -> bool:
    return (
        device.template_id == "T-MINI-POWER-E1S-NEW"
        and device.generation == "P10"
        and device.tier == "高配"
        and device.machine_class == "小型机"
        and device.cpu_sockets == 1
        and device.memory_slots in (None, 8)
        and device.max_drives in (None, 16)
        and device.rack_units in (2, 2.0, 4, 4.0)
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL or device.standard_id != STANDARD_ID:
            raise SystemExit(f"id {DEVICE_ID} 不是 IBM Power S1014，未改")
        if not _same(device) or device.spec_product_id != SPEC_ID:
            raise SystemExit("Power S1014 机箱字段已变，未改")
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if spec is None or spec.model != MODEL or (spec.field_count or 0) < 26:
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")
        if inventory is None or (inventory.model_number or "").strip() != MODEL:
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是该型号，未改")
        kept = db.get(ServerDevice, 1186)
        if kept is None or kept.model != "ProLiant ML ML350 Gen11" or kept.max_drives != 24:
            raise SystemExit("ML350 Gen11（1186）不在，未改")

        device.rack_units = 4
        device.memory_slots = 8
        device.max_drives = 16
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.source_url = PAGE
        device.official_definition = "1 路 Power10 小型机。机架形态 4U，8 条 DDIMM，最多 16 个 U.2 NVMe"
        device.correction_note = _append(device.correction_note, NOTE)
        inventory.rack_height_u = 4
        spec.collection_result = "已提取"
        spec.site = "IBM Redpaper REDP-5675"
        spec.page_url = PAGE
        spec.collect_date = "2026-11-24"
        spec.channel_type = "手册"
        spec.channel_note = "REDP-5675。机架 4U，8 条 DDIMM，最多 16 个 U.2 NVMe。4 核盘数限制未记入满配"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID)}
        row_count = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).count()
        for order, (name, value) in enumerate(FIELDS, 26):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=order))
            row_count += 1
        spec.field_count = row_count
        if device.cpu_sockets != 1 or device.generation != "P10" or device.memory_slots != 8 or device.max_drives != 16 or device.rack_units != 4:
            raise SystemExit("写入时改动了确认范围以外的字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if (
            priced.get("reference_price") != 119400
            or priced.get("cpu_pn") != "CPU-MINI-P10"
            or priced.get("cpu_qty") not in (1, 1.0)
        ):
            raise SystemExit(
                f"计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        kept = db.get(ServerDevice, 1186)
        if kept is None or kept.max_drives != 24 or kept.rack_units != 4:
            raise SystemExit("ML350 Gen11 被误改，未改")
        print(
            f"IBM Power S1014：4U，内存槽 8，盘位 16，规格字段 {spec.field_count} 个；"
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

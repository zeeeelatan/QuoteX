"""惠普 ML350 Gen11 盘位按 QuickSpecs 改为 24（人工核对 1186，2026-11-24）。

QuickSpecs a50004308enw：机架形态 4U，内存 32 槽，最大盘位为 24 个 2.5 寸
或 12 个 3.5 寸。盘位取 24，不把两种配置相加。
高度维持 4U，路数维持 2，代际维持 SPR。
设备库高度 1 与定价行不一致，改为 4。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_ml350_gen11_drives_20261124.py [--apply]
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
MODEL = "ProLiant ML ML350 Gen11"
DEVICE_ID = 1186
STANDARD_ID = "HPHP-H0372"
SPEC_ID = 705
INVENTORY_ID = 5761720
PAGE = "https://www.hpe.com/psnow/doc/a50004308enw"
NOTE = (
    "2026-11-24 按 QuickSpecs a50004308enw 核对。"
    "盘位 8→24，取 24 个 2.5 寸这一档，未把 12 个 3.5 寸相加。"
    "机架形态已是 4U。塔式机身 46.2 cm 和转机架套件的 1U 未当作整机高度"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _same(device) -> bool:
    return (
        device.template_id == "T-TW-2S-D5"
        and device.generation == "SPR"
        and device.generation_basis == "规格处理器"
        and device.tier == "标准"
        and device.machine_class == "塔式"
        and device.cpu_sockets == 2
        and device.memory_slots == 32
        and device.max_drives in (8, 24)
        and device.rack_units == 4
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL or device.standard_id != STANDARD_ID:
            raise SystemExit(f"id {DEVICE_ID} 不是惠普 ML350 Gen11，未改")
        if not _same(device) or device.spec_product_id != SPEC_ID:
            raise SystemExit("ML350 Gen11 机箱字段已变，未改")
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if spec is None or spec.model != "ML350 Gen11" or (spec.field_count or 0) < 400:
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")
        if inventory is None or (inventory.model_number or "").strip() != "ML350 Gen11":
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是该型号，未改")
        kept = db.get(ServerDevice, 446)
        if kept is None or kept.model != "KunLun 9032" or kept.rack_units not in (45, 45.0):
            raise SystemExit("KunLun 9032（446）不在，未改")

        device.max_drives = 24
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.source_url = PAGE
        device.official_definition = "塔式，机架形态 4U，2 路，32 条 DDR5。盘位按 24 个 2.5 寸记录"
        device.correction_note = _append(device.correction_note, NOTE)
        inventory.rack_height_u = 4
        spec.page_url = PAGE
        spec.collect_date = "2026-11-24"
        spec.channel_type = spec.channel_type or "手册"
        spec.channel_note = "QuickSpecs a50004308enw。盘位取 24 个 2.5 寸，未把 12 个 3.5 寸相加"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID)}
        row_count = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).count()
        if "硬盘" not in existing:
            db.add(DeviceSpecField(
                product_id=SPEC_ID,
                field_name="硬盘",
                field_value="最大 24 个 2.5 寸热插拔，或 12 个 3.5 寸热插拔。盘位按 24 记录，未把互斥配置相加",
                sort_order=0,
            ))
            row_count += 1
        spec.field_count = row_count
        if not _same(device) or device.max_drives != 24 or device.rack_units != 4 or device.memory_slots != 32:
            raise SystemExit("写入时改动了盘位以外的机箱字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if (
            priced.get("reference_price") != 189000
            or priced.get("cpu_pn") != "CPU-6430"
            or priced.get("cpu_qty") not in (2, 2.0)
        ):
            raise SystemExit(
                f"计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        kept = db.get(ServerDevice, 446)
        if kept is None or kept.rack_units not in (45, 45.0) or kept.memory_slots != 768:
            raise SystemExit("KunLun 9032 被误改，未改")
        print(
            f"惠普 ML350 Gen11：盘位 24，规格字段 {spec.field_count} 个；"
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

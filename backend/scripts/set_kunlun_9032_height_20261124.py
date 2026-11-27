"""华为 KunLun 9032 按 2016 彩页核对高度（人工核对 446，2026-11-24）。

同一套彩页：32 路整机柜，768 条 DDR4，48 个 2.5 寸，整柜高 2000 mm。
路数、槽数、盘位已经相符。高度 1U→45U。
系列处理器是 E7 v3，库内没有 32 路 HSW 键，代际维持 CL，依据维持未核实。
不把 9016 的宽度和深度抄过来。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_kunlun_9032_height_20261124.py [--apply]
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

MFR = "华为/HUAWEI"
MODEL = "KunLun 9032"
DEVICE_ID = 446
STANDARD_ID = "HUAW-H0110"
SPEC_ID = 1232
INVENTORY_ID = 5759660
PAGE = "https://noventiq.md/uploads/f/7e/6a/35/cc/c2/11/b7/e6/f9/Huawei%20KunLun%20Mission%20Critical%20Server%20Data%20Sheet.pdf"
FIELDS = (
    ("形态", "32 路整机柜。整柜高 2000 mm"),
    ("处理器", "系列彩页为英特尔至强 E7-4800/8800 v3，本型号 32 路。库内没有 32 路 HSW 键，代际代码维持 CL"),
    ("内存", "最多 768 条 DDR4"),
    ("硬盘", "最多 48 个 2.5 英寸 SAS/SATA/SSD"),
)
NOTE = (
    "2026-11-24 按华为彩页 M3-035260 核对。"
    "32 路、768 槽、48 盘已相符。高度 1→45。"
    "彩页为 E7 v3，没有 32 路 HSW 键，代际维持 CL、依据维持未核实"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _same(device) -> bool:
    return (
        device.template_id == "T-R5-32S-D4"
        and device.generation == "CL"
        and device.generation_basis == "未核实"
        and device.tier == "高配"
        and device.machine_class == "多路(4/8路)"
        and device.cpu_sockets == 32
        and device.memory_slots == 768
        and device.max_drives == 48
        and device.rack_units in (1, 1.0, 45, 45.0)
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL or device.standard_id != STANDARD_ID:
            raise SystemExit(f"id {DEVICE_ID} 不是华为 KunLun 9032，未改")
        if not _same(device) or device.spec_product_id != SPEC_ID:
            raise SystemExit("KunLun 9032 机箱字段已变，未改")
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
        older = db.get(ServerDevice, 445)
        if older is None or older.model != "KunLun 9016" or older.rack_units not in (45, 45.0) or older.memory_slots != 384:
            raise SystemExit("KunLun 9016（445）不在，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if spec is None or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")
        if inventory is None or (inventory.model_number or "").strip() != MODEL:
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是该型号，未改")

        device.rack_units = 45
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.source_url = PAGE
        device.official_definition = "32 路整机柜，768 条 DDR4，48 个 2.5 寸。彩页为 E7 v3，代际代码仍为 CL"
        device.correction_note = _append(device.correction_note, NOTE)
        inventory.rack_height_u = 45
        spec.collection_result = "已提取"
        spec.site = "华为 KunLun 彩页 M3-035260-20160909"
        spec.page_url = PAGE
        spec.collect_date = "2026-11-24"
        spec.channel_type = "手册"
        spec.channel_note = "2016 彩页。9032 为 32 路、768 槽、48 盘、整柜高 2000 mm"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID)}
        added = 0
        for order, (name, value) in enumerate(FIELDS, 5):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=order))
            added += 1
        spec.field_count = len(existing) + added
        if not _same(device) or device.rack_units != 45 or device.memory_slots != 768 or device.cpu_sockets != 32:
            raise SystemExit("写入时改动了页面以外的机箱字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if (
            priced.get("reference_price") != 2557300
            or priced.get("cpu_pn") != "CPU-8260"
            or priced.get("cpu_qty") not in (32, 32.0)
        ):
            raise SystemExit(
                f"计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        older = db.get(ServerDevice, 445)
        if older is None or older.rack_units not in (45, 45.0) or older.memory_slots != 384:
            raise SystemExit("KunLun 9016 被误改，未改")
        print(
            f"华为 KunLun 9032：高度 45U，规格字段 {spec.field_count} 个；"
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

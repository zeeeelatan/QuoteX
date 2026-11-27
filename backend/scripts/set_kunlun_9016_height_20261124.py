"""华为 KunLun 9016 按 2016 彩页核对高度（人工核对 445，2026-11-24）。

彩页 M3-035260：16 路整机柜，384 条 DDR4，24 个 2.5 寸，
高 2000 mm × 宽 600 mm × 深 1550 mm。
路数、槽数、盘位已经相符。高度 1U→45U（2000/44.45）。
彩页处理器是 E7 v3，库内没有 16 路 HSW 键，代际维持 CL，依据维持未核实。
9032 的 768 槽不写入。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_kunlun_9016_height_20261124.py [--apply]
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
MODEL = "KunLun 9016"
DEVICE_ID = 445
STANDARD_ID = "HUAW-H0109"
SPEC_ID = 1231
INVENTORY_ID = 5759659
PAGE = "https://noventiq.md/uploads/f/7e/6a/35/cc/c2/11/b7/e6/f9/Huawei%20KunLun%20Mission%20Critical%20Server%20Data%20Sheet.pdf"
FIELDS = (
    ("形态", "16 路整机柜，含 2 个系统计算框和 1 个中央管理框。高 2000 mm × 宽 600 mm × 深 1550 mm"),
    ("处理器", "最多 16 颗英特尔至强 E7-4800/8800 v3。库内没有 16 路 HSW 键，代际代码维持 CL"),
    ("内存", "最多 384 条 DDR4，16GB 或 32GB。按 32GB 计算最大 12TB"),
    ("硬盘", "最多 24 个 2.5 英寸热插拔 SAS 3.0 HDD/SSD"),
)
NOTE = (
    "2026-11-24 按华为彩页 M3-035260 核对。"
    "16 路、384 槽、24 盘已相符。高度 1→45。"
    "彩页为 E7 v3，没有 16 路 HSW 键，代际维持 CL、依据维持未核实。"
    "9032 的 768 槽未写入"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _same(device) -> bool:
    return (
        device.template_id == "T-R5-16S-D4"
        and device.generation == "CL"
        and device.generation_basis == "未核实"
        and device.tier == "高配"
        and device.machine_class == "多路(4/8路)"
        and device.cpu_sockets == 16
        and device.memory_slots == 384
        and device.max_drives == 24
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
            raise SystemExit(f"id {DEVICE_ID} 不是华为 KunLun 9016，未改")
        if not _same(device) or device.spec_product_id != SPEC_ID:
            raise SystemExit("KunLun 9016 机箱字段已变，未改")
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
        other = db.get(ServerDevice, 446)
        if other is None or other.model != "KunLun 9032" or other.memory_slots != 768 or other.rack_units not in (1, 1.0):
            raise SystemExit("KunLun 9032（446）不在，未改")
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
        device.official_definition = "16 路整机柜，384 条 DDR4，24 个 2.5 寸。彩页为 E7 v3，代际代码仍为 CL"
        device.correction_note = _append(device.correction_note, NOTE)
        inventory.rack_height_u = 45
        spec.collection_result = "已提取"
        spec.site = "华为 KunLun 彩页 M3-035260-20160909"
        spec.page_url = PAGE
        spec.collect_date = "2026-11-24"
        spec.channel_type = "手册"
        spec.channel_note = "2016 彩页。9016 为 16 路、384 槽、24 盘、整柜高 2000 mm。768 槽属于 9032，未写入"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID)}
        added = 0
        for order, (name, value) in enumerate(FIELDS, 5):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=order))
            added += 1
        spec.field_count = len(existing) + added
        if not _same(device) or device.rack_units != 45 or device.generation != "CL" or device.memory_slots != 384:
            raise SystemExit("写入时改动了页面以外的机箱字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if (
            priced.get("reference_price") != 1282200
            or priced.get("cpu_pn") != "CPU-8260"
            or priced.get("cpu_qty") not in (16, 16.0)
        ):
            raise SystemExit(
                f"计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        other = db.get(ServerDevice, 446)
        if other is None or other.model != "KunLun 9032" or other.rack_units not in (1, 1.0) or other.memory_slots != 768:
            raise SystemExit("KunLun 9032 被误改，未改")
        print(
            f"华为 KunLun 9016：高度 45U，规格字段 {spec.field_count} 个；"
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

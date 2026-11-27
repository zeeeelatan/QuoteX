"""浪潮 SN3410G4 按 2018 全产品手册印刷页 32–33 核对（人工核对 7628，2026-11-24）。

手册把 SN3410G4 标为 SR-AI 整机柜中的 GPU Box：4U，16 个 PCI-E 3.0 双宽扩展槽，
支持 16 片 GPU。没有内存槽和盘位。同页头节点 SN5160M4 的处理器、内存和硬盘不写入。
路数维持 0，高度维持 4U，模板维持 T-GPUBOX-16。
代际代码维持模板所用的 SKL，依据改为未核实。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_sn3410g4_20190327.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment, ServerDeviceImage  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

MFR = "浪潮/Inspur"
MODEL = "SN3410G4"
DEVICE_ID = 7628
STANDARD_ID = "INSP-H0386"
PDF = "2019032710162840541.pdf"
PDF_PATH = "/Users/yangkun/Downloads/" + PDF
FIELDS = (
    ("形态", "4U GPU 扩展箱。SR-AI 整机柜中的 GPU Box，单机箱支持 16 片 GPU"),
    ("GPU", "16 个 PCI-E 3.0 双宽扩展槽，支持 16 片 GPU。整机柜说明支持 P100、P40、M40 等"),
    ("说明", "CPU 与 GPU 物理解耦。整机柜单机支持 16 块 GPU，最大可扩展 64 块。头节点 SN5160M4 的处理器、内存和硬盘未写入"),
)
NOTE = (
    "2026-11-24 按浪潮全产品手册印刷页 32–33 核对。"
    "页面为 4U、16 个双宽槽、16 片 GPU。没有内存槽和盘位。"
    "未采用同页头节点 SN5160M4 的 E5-2600 v4、16 槽和 12 块 3.5 寸。"
    "代际代码维持 SKL，依据改为未核实"
)
CHANNEL = "2018-08-07 全产品手册，印刷页 32–33。同页头节点 SN5160M4 未写入"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _same_box(device) -> bool:
    return (
        device.template_id == "T-GPUBOX-16"
        and device.generation == "SKL"
        and device.tier == "标准"
        and device.machine_class == "GPU"
        and device.cpu_sockets == 0
        and device.memory_slots is None
        and device.max_drives is None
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
            raise SystemExit(f"id {DEVICE_ID} 不是浪潮 SN3410G4，未改")
        if not _same_box(device):
            raise SystemExit("SN3410G4 机箱字段已变，未改")
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
        gx4 = db.get(ServerDevice, 7627)
        if gx4 is None or gx4.model != "GX4" or gx4.max_drives != 16 or gx4.spec_product_id != 34719:
            raise SystemExit("GX4（7627）不在或被改过，未改")
        neighbor = db.get(ServerDevice, 7626)
        if neighbor is None or neighbor.model != "OB5162M5" or neighbor.memory_slots != 16 or neighbor.max_drives != 4:
            raise SystemExit("OB5162M5（7626）不在，未改")

        spec = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
        if spec is None:
            spec = db.query(DeviceSpecProduct).filter_by(manufacturer=MFR, model=MODEL).one_or_none()
        if spec is None:
            spec = DeviceSpecProduct(
                batch="主机-浪潮",
                source="用户提供",
                manufacturer=MFR,
                series="SN",
                model=MODEL,
                device_category="主机",
                collection_result="已提取",
                site="浪潮全产品手册",
                page_url=PDF_PATH,
                collect_date="2026-11-24",
                channel_type="手册",
                channel_note=CHANNEL,
                pdf_filename=PDF,
                field_count=0,
            )
            db.add(spec)
            db.flush()
            print(f"新增规格 {spec.id}")
        device.spec_product_id = spec.id
        device.generation_basis = "未核实"
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.source_url = PDF_PATH
        device.official_definition = "4U GPU 扩展箱，16 个 PCI-E 3.0 双宽槽，支持 16 片 GPU"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.model = MODEL
        spec.collection_result = "已提取"
        spec.page_url = PDF_PATH
        spec.channel_type = "手册"
        spec.channel_note = CHANNEL
        spec.pdf_filename = PDF
        spec.collect_date = "2026-11-24"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=spec.id)}
        added = 0
        for order, (name, value) in enumerate(FIELDS, 1):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=spec.id, field_name=name, field_value=value, sort_order=order))
            added += 1
        spec.field_count = len(existing) + added

        inventory = db.query(DeviceInventory).filter_by(manufacturer=MFR, model_number=MODEL).one_or_none()
        if inventory is None:
            now = datetime.now()
            inventory = DeviceInventory(
                manufacturer_id=1183,
                manufacturer_name=MFR,
                manufacturer=MFR,
                model_number=MODEL,
                primary_category="硬件",
                secondary_category="主机设备",
                tertiary_category="X86服务器",
                device_series="SN",
                rack_height_u=4,
                remarks="4U GPU 扩展箱，16 个双宽槽，16 片 GPU",
                created_at=now,
                updated_at=now,
            )
            db.add(inventory)
            db.flush()
            print(f"新增设备库 {inventory.id}")
        frame = db.query(LenovoFrameworkModel).filter_by(brand=MFR, model=MODEL, device_category="服务器").one_or_none()
        if frame is None:
            frame = LenovoFrameworkModel(
                device_category="服务器",
                brand=MFR,
                series="SN",
                model=MODEL,
                source="user_confirmed",
                source_ref_id=inventory.id,
                aliases=[],
                notes="2018 全产品手册印刷页 32–33",
            )
            db.add(frame)
            db.flush()
            print(f"新增报价匹配 {frame.id}")

        if not _same_box(device):
            raise SystemExit("写入时改动了页面没有的机箱字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if priced.get("reference_price") != 71000 or priced.get("cpu_pn") != "CPU-NONE" or priced.get("cpu_qty") not in (0, 0.0):
            raise SystemExit(f"计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改")
        gx4 = db.get(ServerDevice, 7627)
        if gx4 is None or gx4.model != "GX4" or gx4.max_drives != 16:
            raise SystemExit("GX4 被误改，未改")
        neighbor = db.get(ServerDevice, 7626)
        if neighbor is None or neighbor.model != "OB5162M5" or neighbor.memory_slots != 16:
            raise SystemExit("OB5162M5 被误改，未改")
        print(
            f"浪潮 SN3410G4：规格字段 {spec.field_count} 个；"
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

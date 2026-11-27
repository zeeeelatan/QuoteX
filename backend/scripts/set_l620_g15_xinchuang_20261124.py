"""曙光 L620-G15 保留，标明信创服务器且不支持第三方维保（人工核对 1592，2026-11-24）。

不改型号、模板、代际、路数、盘位、高度和价格。
机器类型改为信创服务器，官方定义改为同一句，三方维保改为否。
类别维持非x86，三级分类维持 MIPS服务器。L620-G35 不改。
不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_l620_g15_xinchuang_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

MFR = "曙光/Sugon"
MODEL = "L620-G15"
DEVICE_ID = 1592
INVENTORY_ID = 5769697
LABEL = "信创服务器，不支持第三方维保"
NOTE = "2026-11-24 用户确认保留。机器类型与官方定义改为信创服务器，三方维保改为否。机箱规格和价格未改"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _same_box(device) -> bool:
    return (
        device.template_id == "T-R2-2S-D4"
        and device.generation == "LS3B"
        and device.generation_basis == "补采核实"
        and device.tier == "高配"
        and device.machine_class == "非x86"
        and device.category_3 == "MIPS服务器"
        and device.cpu_sockets == 2
        and device.memory_slots is None
        and device.max_drives == 12
        and device.rack_units == 2
        and device.original_price == 41000
        and device.spec_product_id == 1550
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL or device.standard_id != "SUGO-H0089":
            raise SystemExit(f"id {DEVICE_ID} 不是曙光 L620-G15，未改")
        if not _same_box(device):
            raise SystemExit("L620-G15 机箱字段已变，未改")
        neighbor = db.get(ServerDevice, 1593)
        if neighbor is None or neighbor.model != "L620-G35" or neighbor.third_party != "是":
            raise SystemExit("L620-G35（1593）不在或三方维保已变，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if inventory is None or (inventory.manufacturer or "").strip() != MFR or (inventory.model_number or "").strip() != MODEL:
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 L620-G15，未改")

        device.machine_type = "信创服务器"
        device.official_definition = LABEL
        device.third_party = "否"
        device.third_party_note = f"{LABEL}。2026-11-24 用户确认"
        device.correction_note = _append(device.correction_note, NOTE)
        remarks = (inventory.remarks or "").strip()
        if LABEL not in remarks:
            inventory.remarks = "；".join(x for x in (remarks, LABEL) if x)
        if not _same_box(device):
            raise SystemExit("写入时改动了机箱字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if priced.get("reference_price") != 61300 or priced.get("cpu_pn") != "CPU-LS3B" or priced.get("cpu_qty") != 2:
            raise SystemExit(
                f"计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        neighbor = db.get(ServerDevice, 1593)
        if neighbor is None or neighbor.model != "L620-G35" or neighbor.third_party != "是":
            raise SystemExit("L620-G35 被误改，未改")
        print(
            f"曙光 L620-G15：机器类型 {device.machine_type}；"
            f"三方维保 {device.third_party}；参考价仍为 {priced.get('reference_price')}"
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

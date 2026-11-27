"""航天信息 6301NR-16-4U 按百科详细参数修改（人工核对 2077，2026-11-24）。

百科：4U，至强 X3430（3400 / Lynnfield），标配 1 颗，DDR3，16 个热插拔盘位。
2GB 是标配内存，不改槽数。至强 3400 为单路，路数改为 1。
档次维持标准，计价不用百科上的 X3430。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_aisino_6301nr_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.cpu_generation import classify_text  # noqa: E402

DEVICE_ID = 2077
SPEC_ID = 2216
MFR = "航天信息/Aisino"
MODEL = "6301NR-16-4U"
PAGE = "https://baike.baidu.com/item/Aisino%206301NR-16-4U/6223774#2"
CPU_TEXT = "Intel 至强3400，Xeon X3430 2.4GHz，四核（Lynnfield），标配1颗"
FIELDS = (
    ("形态", "4U 机架服务器"),
    ("处理器", CPU_TEXT + "。主频2.4GHz，睿频2.8GHz，四线程，45nm，三级缓存8MB，总线 DMI 2.5GT/s"),
    ("内存", "DDR3。标配2GB。页面未给出内存插槽数量"),
    ("硬盘", "16块SATA/SAS热插拔硬盘"),
    ("RAID", "RAID 0、1、5、0+1、50、6"),
    ("光驱", "DVD"),
    ("电源", "2+1 服务器冗余电源，功率650W"),
)
NOTE = (
    "2026-11-24 用户指定百度百科详细参数。代际改为 NHM，模板改为 T-R4-1S-D3，"
    "路数改为 1，盘位改为 16。标配 2GB 未写入槽数。档次仍为标准"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    gen, _evidence, strong = classify_text(CPU_TEXT)
    if gen != "NHM" or not strong:
        raise SystemExit(f"X3430 未判为 NHM 强依据（{gen}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是航天信息 6301NR-16-4U，未改")
        if (
            device.template_id not in ("T-2U2S-D4", "T-R4-1S-D3")
            or device.generation not in ("CL", "NHM")
            or device.cpu_sockets not in (2, 1)
            or device.memory_slots != 24
            or device.max_drives not in (12, 16)
            or device.rack_units != 4
            or device.tier != "标准"
            or device.machine_class != "主流机架(1-2路)"
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")

        before = build_context(db).compute_device(device).get("reference_price")
        device.template_id = "T-R4-1S-D3"
        device.generation = "NHM"
        device.generation_basis = "规格处理器"
        device.cpu_sockets = 1
        device.max_drives = 16
        device.official_definition = "4U 机架服务器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.page_url = PAGE
        spec.site = "baike.baidu.com"
        spec.channel_type = "百科"
        spec.collection_result = "已提取"
        spec.collect_date = "2026-11-24"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).all()}
        new_fields = 0
        for order, (name, value) in enumerate(FIELDS, 1):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=order))
            new_fields += 1
        if new_fields:
            print(f"规格 {SPEC_ID} 写入字段 {new_fields} 个")
        else:
            print(f"规格 {SPEC_ID} 字段已在")
        spec.field_count = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).count() + new_fields
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-X3440" and after.get("cpu_qty") == 1
        if price != 28400 or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}，未改"
            )
        if device.memory_slots != 24 or device.rack_units != 4:
            raise SystemExit("槽数或高度被改动，未改")
        print(
            f"参考价 {before} → {price}；CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}"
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

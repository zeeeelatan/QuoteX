"""深信服 aServer-G-H585 按采购配置改为海光（人工核对 1951，2026-11-24）。

用户确认：代际改为 HYGON，内存槽改为 16，模板保持 T-2U2S-D4。
采购配置：海光 5285 × 2、DDR4、16 槽、最大 512GB、12 盘、2U。
路数、盘位、高度、档次不改。计价仍用双路海光标准件，不改为 5285。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_aserver_g_h585_20261124.py [--apply]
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

DEVICE_ID = 1951
SPEC_ID = 2177
MFR = "深信服/SANGFOR"
MODEL = "aServer-G-H585"
PAGE = "https://www.qianlima.com/zb/detail/20230427_347537956.html"
CPU_TEXT = "海光 5285，16核32线程，2.5GHz，135W。支持2颗，标配2颗"
FIELDS = (
    ("形态", "2U 机架式服务器"),
    ("处理器", CPU_TEXT),
    ("内存", "16个DDR4内存插槽，最大512GB。标配32GB"),
    ("硬盘", "12个盘位。标配1块4TB SATA 7.2K"),
    ("RAID", "RAID 0/1/5/10，缓存4GB"),
    ("网口", "千兆 × 4"),
    ("电源", "550W × 2，1+1冗余"),
)
NOTE = (
    "2026-11-24 用户确认按采购配置改为海光 5285。代际 CL→HYGON，内存槽 24→16。"
    "模板仍为 T-2U2S-D4。路数、盘位、高度和档次未改"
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
    if gen != "HYGON" or not strong:
        raise SystemExit(f"海光 5285 未判为 HYGON 强依据（{gen}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是深信服 aServer-G-H585，未改")
        if (
            device.template_id != "T-2U2S-D4"
            or device.generation not in ("CL", "HYGON")
            or device.cpu_sockets != 2
            or device.memory_slots not in (24, 16)
            or device.max_drives != 12
            or device.rack_units != 2
            or device.tier != "标准"
            or device.machine_class != "主流机架(1-2路)"
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是 aServer-G-H585，未改")

        before = build_context(db).compute_device(device).get("reference_price")
        device.generation = "HYGON"
        device.generation_basis = "规格处理器"
        device.memory_slots = 16
        device.official_definition = "2U 机架服务器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.page_url = PAGE
        spec.site = "www.qianlima.com"
        spec.channel_type = "采购公告"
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
        cpu_ok = after.get("cpu_pn") == "CPU-7280" and after.get("cpu_qty") == 2
        if price != 67000 or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}，未改"
            )
        if device.template_id != "T-2U2S-D4" or device.cpu_sockets != 2 or device.max_drives != 12:
            raise SystemExit("模板、路数或盘位被改动，未改")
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

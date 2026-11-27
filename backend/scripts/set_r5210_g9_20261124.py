"""超云 R5210-G9 只改代际（人工核对 2095，2026-11-24）。

用户确认：代际 CL→SNB。模板、槽数、盘位、高度和档次不改。
2012 年发布稿：SC-R5210-G9 采用当时刚发布的至强 E5-2600，内存为 DDR3。
稿中没有槽数、盘位和高度。档次维持高配，计价不用第一代 E5-2600 的具体型号。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_r5210_g9_20261124.py [--apply]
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

DEVICE_ID = 2095
SPEC_ID = 1773
MFR = "超云/SuperCloud"
MODEL = "R5210-G9"
PAGE = "https://topic.alibabacloud.com/tc/article/super-cloud-launches-new-generation-g9-server_1_1_284275.html"
CPU_TEXT = "英特尔至强 E5-2600 系列处理器"
FIELDS = (
    ("处理器", CPU_TEXT),
    ("内存", "DDR3-1600。每处理器4通道。部分场景最高768GB"),
    ("扩展", "PCI-E 3.0"),
    ("电源", "G9 全线支持 80 PLUS 铂金电源"),
)
NOTE = "2026-11-24 用户确认按 2012 年 G9 发布稿只改代际。CL→SNB。模板、槽数、盘位、高度和档次未改"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    gen, _evidence, strong = classify_text(CPU_TEXT)
    if gen != "SNB" or not strong:
        raise SystemExit(f"E5-2600 未判为 SNB 强依据（{gen}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是超云 R5210-G9，未改")
        if (
            device.template_id != "T-1U2S-D4"
            or device.generation not in ("CL", "SNB")
            or device.cpu_sockets != 2
            or device.memory_slots != 24
            or device.max_drives != 10
            or device.rack_units != 1
            or device.tier != "高配"
            or device.machine_class != "主流机架(1-2路)"
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是 R5210-G9，未改")

        before = build_context(db).compute_device(device).get("reference_price")
        device.generation = "SNB"
        device.generation_basis = "规格处理器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.page_url = PAGE
        spec.site = "topic.alibabacloud.com"
        spec.channel_type = "媒体"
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
        cpu_ok = after.get("cpu_pn") == "CPU-E5-2690V2" and after.get("cpu_qty") == 2
        if (
            price != 81300
            or not cpu_ok
            or device.template_id != "T-1U2S-D4"
            or device.memory_slots != 24
            or device.max_drives != 10
            or device.rack_units != 1
        ):
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}，未改"
            )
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

"""英业达 K800G3-10G 按 2015 年手册改规格（人工核对 2079，2026-11-24）。

用户确认：代际改为 HSW，内存槽改为 16，模板改为 T-R2-2S-D4。
手册：2U，双路至强 E5-2600 v3，16 条 DDR4，12 个 3.5 寸盘。
型号保留 K800G3-10G。档次维持标准，计价不用手册里的 v3 具体型号。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_k800g3_10g_20261124.py [--apply]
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

DEVICE_ID = 2079
SPEC_ID = 2095
MFR = "英业达/Inventec"
MODEL = "K800G3-10G"
PAGE = "https://manualzz.com/doc/30360968/k800g3-server-user-manual"
CPU_TEXT = "2颗英特尔至强 E5-2600 v3，最高145W，LGA2011-3。芯片组英特尔 C610 Wellsburg"
FIELDS = (
    ("形态", "2U 机架服务器。高8.76cm，宽44.80cm，深75.00cm"),
    ("处理器", CPU_TEXT),
    ("内存", "16条DDR4-2133 UDIMM/RDIMM/LRDIMM"),
    ("硬盘", "12个3.5英寸热插拔SATA/SAS，或经托架转2.5英寸"),
    ("电源", "2个550W热插拔电源"),
    ("网口", "支持I350千兆和82599万兆。本型号为10G配置"),
)
NOTE = (
    "2026-11-24 用户确认按 K800G3 手册修改。代际 CL→HSW，内存槽 24→16，"
    "模板改为 T-R2-2S-D4。型号保留 K800G3-10G。路数、盘位和高度未改"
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
    if gen != "HSW" or not strong:
        raise SystemExit(f"E5-2600 v3 未判为 HSW 强依据（{gen}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是英业达 K800G3-10G，未改")
        if (
            device.template_id not in ("T-2U2S-D4", "T-R2-2S-D4")
            or device.generation not in ("CL", "HSW")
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
            raise SystemExit(f"规格 {SPEC_ID} 不是 K800G3-10G，未改")

        before = build_context(db).compute_device(device).get("reference_price")
        device.template_id = "T-R2-2S-D4"
        device.generation = "HSW"
        device.generation_basis = "规格处理器"
        device.memory_slots = 16
        device.official_definition = "2U 机架服务器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.page_url = PAGE
        spec.site = "manualzz.com"
        spec.channel_type = "手册"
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
        cpu_ok = after.get("cpu_pn") == "CPU-E5-2650V4" and after.get("cpu_qty") == 2
        if price != 66300 or not cpu_ok or device.model != MODEL or device.max_drives != 12:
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

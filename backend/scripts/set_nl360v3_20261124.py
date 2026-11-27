"""按太平洋对比页改浪潮 NL360V3（人工核对 1826，2026-11-24）。

页面 https://g.pconline.com.cn/product/server/pk_24915_2369479.html
左列是英信NL360(X2.0G/2×18G)：至强 2.0G、标配 1 颗、DDR、标配 2×18GB、
机箱托架 9×HSB、千兆网卡×2、单电源。右列 NF5280M6 不采用。
代际 SPR→OLD，模板 T-1U2S-D5→T-R1-2S-D2，盘位 10→9。
页面只写标配 1 颗、未写最大路数，路数保持 2。未写槽数，24 槽不改。
标配内存 512GB 不作为槽数。不改 NL360、NL360V2，不改型号名。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_nl360v3_20261124.py [--apply]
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

DEVICE_ID = 1826
SPEC_ID = 2730
MFR = "浪潮/Inspur"
MODEL = "NL360V3"
PAGE = "https://g.pconline.com.cn/product/server/pk_24915_2369479.html"
FIELDS = (
    ("产品型号", "英信NL360(X2.0G/2×18G)"),
    ("处理器", "INTEL XEON 2.0G，标配1颗"),
    ("内存", "DDR。标配512GB。页面未写内存槽数"),
    ("硬盘", "标配2×18GB。机箱托架9×HSB"),
    ("网卡", "1000M×2"),
    ("电源", "单电源"),
    ("其它", "双通道"),
)
NOTE = (
    "2026-11-24 按太平洋对比页左列英信NL360(X2.0G/2×18G)改规格，未采用右列 NF5280M6。"
    "代际 SPR→OLD，模板 T-1U2S-D5→T-R1-2S-D2，盘位 10→9。"
    "页面只写标配1颗、未写最大路数，路数保持2；未写槽数，24槽未改；标配512GB未当作槽数"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} {MODEL}，未改")
        if device.cpu_sockets != 2 or device.memory_slots != 24 or device.tier != "标准" or device.rack_units != 1:
            raise SystemExit(f"id {DEVICE_ID} 路数、槽数、档次或高度已变，未改")
        if device.template_id not in ("T-1U2S-D5", "T-R1-2S-D2") or device.generation not in ("SPR", "OLD"):
            raise SystemExit(f"id {DEVICE_ID} 模板或代际已变，未改")
        if device.max_drives not in (10, 9):
            raise SystemExit(f"id {DEVICE_ID} 盘位已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是 {MODEL}，未改")
        for sibling_id, sibling_model in ((1824, "NL360"), (1825, "NL360V2")):
            sibling = db.get(ServerDevice, sibling_id)
            if sibling is None or sibling.model != sibling_model:
                raise SystemExit(f"应保留的 {sibling_model} 不在，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        device.template_id = "T-R1-2S-D2"
        device.generation = "OLD"
        device.generation_basis = "补采核实"
        device.max_drives = 9
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.page_url = PAGE
        spec.site = "g.pconline.com.cn"
        spec.channel_type = "太平洋电脑网"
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
        cpu_ok = after.get("cpu_pn") == "CPU-E5430" and after.get("cpu_qty") == 2
        if price != 31200 or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}，未改"
            )
        for sibling_id, sibling_model in ((1824, "NL360"), (1825, "NL360V2")):
            sibling = db.get(ServerDevice, sibling_id)
            sibling_price = build_context(db).compute_device(sibling).get("reference_price")
            if sibling.generation != "OLD" or sibling_price != 31200:
                raise SystemExit(f"{sibling_model} 被改动，未改")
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

"""按商品页规格改新华三 VC-FSR-R390-Z-L3（人工核对 1503，2026-11-24）。

页面 http://test01.isbc.com.cn/ware.html?s_id=112100007 ：
2 颗至强 E5-2609 v2，DDR3-1600，最大内存 1536GB，8 个硬盘槽位，
机箱 8.73×44.55×69.85 cm（高×宽×深）。
代际 CL→SNB，模板 T-1U2S-D4→T-R2-2S-D3，高度 1U→2U，盘位 10→8。
页面未写内存槽数，1536GB 与现有 24 槽、每条 64GB 一致，槽数不改。
页面标配 CPU 是 E5-2609 v2，计价仍用双路 SNB 标准件，不改档次。
不把促销价写入原价。不改 R390、R390 G2。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_vc_fsr_r390_20261124.py [--apply]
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

DEVICE_ID = 1503
SPEC_ID = 3165
MFR = "新华三/H3C"
MODEL = "VC-FSR-R390-Z-L3"
PAGE = "http://test01.isbc.com.cn/ware.html?s_id=112100007"
CPU_TEXT = "2颗英特尔至强E5-2609 v2，四核，主频2.5GHz，最多2颗"
FIELDS = (
    ("形态", "2U机架，8.73×44.55×69.85cm（高×宽×深）"),
    ("处理器", CPU_TEXT),
    ("内存", "DDR3-1600。标配16GB，最大容量1536GB"),
    ("硬盘", "8个硬盘槽位，支持SATA、SAS、SSD。标配不带硬盘"),
    ("阵列", "支持RAID 5、50、6、60"),
    ("网卡", "4个1G网卡"),
    ("电源", "460W，支持电源冗余"),
)
NOTE = (
    "2026-11-24 按商品页改规格：E5-2609 v2、DDR3、8盘位、高8.73cm按2U。"
    "模板 T-1U2S-D4→T-R2-2S-D3，代际 CL→SNB。页面未写槽数，24槽未改。"
    "促销价30340元未写入原价"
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
        gen, _, strong = classify_text(CPU_TEXT)
        if gen != "SNB" or not strong:
            raise SystemExit(f"处理器文本判成 {gen}，未改")
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} {MODEL}，未改")
        if device.cpu_sockets != 2 or device.memory_slots != 24 or device.tier != "标准":
            raise SystemExit(f"id {DEVICE_ID} 路数、槽数或档次已变，未改")
        if device.template_id not in ("T-1U2S-D4", "T-R2-2S-D3") or device.generation not in ("CL", "SNB"):
            raise SystemExit(f"id {DEVICE_ID} 模板或代际已变，未改")
        if device.max_drives not in (10, 8) or device.rack_units not in (1, 2):
            raise SystemExit(f"id {DEVICE_ID} 盘位或高度已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是 {MODEL}，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        device.template_id = "T-R2-2S-D3"
        device.generation = "SNB"
        device.generation_basis = "规格处理器"
        device.max_drives = 8
        device.rack_units = 2
        device.official_definition = "2U 机架服务器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.page_url = PAGE
        spec.site = "test01.isbc.com.cn"
        spec.channel_type = "经销商"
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
        cpu_ok = after.get("cpu_pn") == "CPU-E5-2650V2" and after.get("cpu_qty") == 2
        if price != 58500 or not cpu_ok:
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

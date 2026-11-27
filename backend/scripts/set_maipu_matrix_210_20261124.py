"""迈普 Matrix 210 按经销商页面录入（人工核对 2328，2026-11-24）。

用户指定页面：2U 硬件服务器，供货配置为 1 颗 Silver 4110、32GB 内存、2 个 1.2TB 企业级硬盘。
代际 CL→SKL，高度 1U→2U，模板 T-1U2S-D4→T-R2-2S-D4。
1 颗、32GB、2 个硬盘是供货配置，不改路数、内存槽和盘位。档次维持入门。
页面价格为面议，不写入原价。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_maipu_matrix_210_20261124.py [--apply]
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

DEVICE_ID = 2328
SPEC_ID = 2098
MFR = "迈普/MAIPU"
MODEL = "Matrix 210"
PAGE = "https://www.t-mash.ru/product/144624/maipu-matrix-210/"
CPU_TEXT = "1颗 Silver 4110，主频最高 3.0GHz，8核/16线程。该页为供货配置"
FIELDS = (
    ("形态", "2U 硬件服务器"),
    ("处理器", CPU_TEXT),
    ("内存", "32GB。该页为供货配置"),
    ("硬盘", "2个 1.2TB 企业级硬盘。该页为供货配置"),
)
NOTE = (
    "2026-11-24 用户确认按 t-mash 页面录入。代际 CL→SKL，高度 1U→2U，"
    "模板改为 T-R2-2S-D4。1颗 Silver 4110、32GB、2个硬盘是供货配置，路数、内存槽和盘位未改"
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
    if gen != "SKL" or not strong:
        raise SystemExit(f"Silver 4110 未判为 SKL 强依据（{gen}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是迈普 Matrix 210，未改")
        if (
            device.template_id not in ("T-1U2S-D4", "T-R2-2S-D4")
            or device.generation not in ("CL", "SKL")
            or device.cpu_sockets != 2
            or device.memory_slots != 24
            or device.max_drives != 10
            or device.rack_units not in (1, 2)
            or device.tier != "入门"
            or device.machine_class != "主流机架(1-2路)"
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是 Matrix 210，未改")

        before = build_context(db).compute_device(device).get("reference_price")
        device.template_id = "T-R2-2S-D4"
        device.generation = "SKL"
        device.generation_basis = "规格处理器"
        device.rack_units = 2
        device.official_definition = "2U 硬件服务器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.page_url = PAGE
        spec.site = "t-mash.ru"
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
        cpu_ok = after.get("cpu_pn") == "CPU-3106" and after.get("cpu_qty") == 2
        if (
            price != 59600
            or not cpu_ok
            or device.cpu_sockets != 2
            or device.memory_slots != 24
            or device.max_drives != 10
            or device.rack_units != 2
            or device.tier != "入门"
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

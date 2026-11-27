"""补齐整机定价缺口（2026-11-17）。

原则：设备库中遇到没有机型、没有部件类型、没有 CPU 对照键的情况，直接新增，不再标「需人工定价」。

1. 兆芯：新增 KH-40000 / KH-37800D 两个 CPU 部件和 ZX 代际的 CPU 对照；
   开天 KR722z G2（KH-40000）走标准档，ThinkSystem SR658Z（KH-37800D）走入门档。
2. 戴尔 PowerEdge 17 代 AMD 机型代际为空：R4715/R5715/R6715/R7715/R9815（单路）与
   R6725/R7725/R7725xd/R9825（双路）均为 EPYC 9005，代际填 AMD9。
3. PowerEdge R360 为至强 E-2400 单路机，原挂在 AMD 单路模板，改为 T-1U1S-E、SPR 代际。

用法（在 backend 目录）：
    venv/bin/python scripts/fill_pricing_gaps.py          # 预览，不写库
    venv/bin/python scripts/fill_pricing_gaps.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingCpuMap, ServerPricingPart  # noqa: E402
from fix_lenovo_server_devices import apply_fields, build_context, price_text  # noqa: E402

TODAY = "2026-11-17"
DELL = "戴尔&易安信/DELL&EMC"

NEW_PARTS = [
    dict(pn="CPU-ZX-KH40000", part_class="CPU", part_subclass="兆芯", description="兆芯开胜 KH-40000（32 核）",
         key_param="KH-40000", price_value=7300, price_type="参数推算", price_nature="推算",
         price_source="无公开价；按海光 7280 现价（D-051）", price_date=TODAY,
         remark="开天 KR722z G2"),
    dict(pn="CPU-ZX-KH37800D", part_class="CPU", part_subclass="兆芯", description="兆芯开先 KH-37800D（8 核）",
         key_param="KH-37800D", price_value=900, price_type="参数推算", price_nature="推算",
         price_source="无公开价；按至强 E-2236 现价（D-051）", price_date=TODAY,
         remark="ThinkSystem SR658Z"),
]

NEW_CPU_KEYS = [
    ("2S", "ZX", "标准", "CPU-ZX-KH40000", 2),
    ("2S", "ZX", "高配", "CPU-ZX-KH40000", 2),
    ("2S", "ZX", "入门", "CPU-ZX-KH37800D", 2),
    ("1S", "ZX", "标准", "CPU-ZX-KH40000", 1),
    ("1S", "ZX", "入门", "CPU-ZX-KH37800D", 1),
]

ZX_NOTES = {
    "开天 KR722z G2": "兆芯 KH-40000，CPU 对照暂无兆芯，需人工定价",
    "ThinkSystem SR658Z": "兆芯 KH-37800D，CPU 对照暂无兆芯，需人工定价",
}

DEVICE_FIXES: dict[tuple[str, str], dict] = {
    ("联想/Lenovo", "开天 KR722z G2"): dict(tier="标准", _note="兆芯 KH-40000，按 2S|ZX|标准 计价"),
    ("联想/Lenovo", "ThinkSystem SR658Z"): dict(tier="入门", _note="兆芯 KH-37800D，按 2S|ZX|入门 计价"),
    **{(DELL, f"PowerEdge {m}"): dict(generation="AMD9", _note="EPYC 9005 单路，代际补为 AMD9")
       for m in ("R4715", "R5715", "R6715", "R7715", "R9815")},
    **{(DELL, f"PowerEdge {m}"): dict(generation="AMD9", _note="EPYC 9005 双路，代际补为 AMD9")
       for m in ("R6725", "R7725", "R7725xd", "R9825")},
    (DELL, "PowerEdge R360"): dict(template_id="T-1U1S-E", generation="SPR", tier="入门",
                                         _note="至强 E-2400 单路，由 AMD 单路模板改为 T-1U1S-E"),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        print("== 部件 ==")
        sort = (db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0) + 1
        for spec in NEW_PARTS:
            if db.query(ServerPricingPart).filter_by(pn=spec["pn"]).first():
                print(f"已存在，跳过：{spec['pn']}")
                continue
            db.add(ServerPricingPart(sort_order=sort, **spec))
            sort += 1
            print(f"新增 {spec['pn']}（{spec['price_formula']}）")

        print("\n== CPU 对照 ==")
        sort = (db.query(func.max(ServerPricingCpuMap.sort_order)).scalar() or 0) + 1
        for socket, gen, tier, pn, qty in NEW_CPU_KEYS:
            if db.query(ServerPricingCpuMap).filter_by(socket=socket, generation=gen, tier=tier).first():
                print(f"已存在，跳过：{socket}|{gen}|{tier}")
                continue
            db.add(ServerPricingCpuMap(sort_order=sort, socket=socket, generation=gen, tier=tier, pn=pn, qty=qty))
            sort += 1
            print(f"新增 {socket}|{gen}|{tier} → {pn} ×{qty}")
        db.flush()

        print("\n== 设备 ==")
        ctx_before = build_context(db)
        for (maker, model), fields in DEVICE_FIXES.items():
            dev = db.query(ServerDevice).filter_by(manufacturer=maker, model=model).first()
            if dev is None:
                print(f"！未找到 {maker} {model}")
                continue
            before = price_text(ctx_before.compute_device(dev))
            changes = apply_fields(dev, fields)
            note = dev.correction_note or ""
            if model in ZX_NOTES and ZX_NOTES[model] in note:
                note = note.replace(ZX_NOTES[model], fields["_note"])
            elif fields["_note"] not in note:
                note = f"{note}；{TODAY} {fields['_note']}" if note else f"{TODAY} {fields['_note']}"
            if note != (dev.correction_note or ""):
                dev.correction_note = note
                changes.append("备注更新")
            db.flush()
            after = price_text(build_context(db).compute_device(dev))
            print(f"{model}：{'；'.join(changes) or '无变化'}\n    {before} → {after}")

        if args.apply:
            db.commit()
            print("\n已写库")
        else:
            db.rollback()
            print("\n预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

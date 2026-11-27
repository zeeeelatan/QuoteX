"""新增 NVIDIA Grace 代际 GRACE（2026-11-21 用户确认）。

GH200 / GB200 是超级芯片：Grace CPU、Hopper / Blackwell GPU 与 LPDDR5X 内存封装在一起，没有 DIMM 槽，
原先归在 ALTRA（Ampere）按 1.3 万元一颗计价，严重偏低。这里：
- 参数分组「NVIDIA Grace 超级芯片（推算占位）」：P_GH200_USD 每颗超级芯片美元价，占位待采集；
- 部件 CPU-GRACE：=ROUND(P_GH200_USD*FX_USD*K_VAT,0)，报价性质「推算」（乘品牌系数前已是整芯片价，代际品牌中性）；
- CPU 对照 1S / 2S × 入门 / 标准 / 高配 → CPU-GRACE；
- 库内 GH200 整机（采集包 4 外的 3 台）代际改 GRACE；采集包 4 的两台由 apply_spec_verification_20261118.py 写。
默认预览，--apply 写库，可重复运行。

    venv/bin/python scripts/add_grace_generation.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingCpuMap, ServerPricingParam, ServerPricingPart,
)
from app.routers.server_pricing import build_context  # noqa: E402

TODAY = "2026-11-21"
GEN = "GRACE"
PN = "CPU-GRACE"
SECTION = "NVIDIA Grace 超级芯片（推算占位）"
PARAMS = {
    "P_GH200_USD": ("GH200 超级芯片美元价", 35000,
                    "占位待采集：每颗 GH200（72 核 Grace + H100 96GB + 480GB LPDDR5X）含 GPU 与内存，公开报道量级约 3.5 万美元"),
}
PART = dict(pn=PN, part_class="CPU", part_subclass="NVIDIA", description="NVIDIA GH200 Grace Hopper 超级芯片",
            key_param="GRACE / 72C + H100", price_formula="=ROUND(P_GH200_USD*FX_USD*K_VAT,0)",
            price_type="推算", price_nature="推算", price_source="P_GH200_USD 占位（含 H100 与 LPDDR5X），待采集",
            price_date=TODAY, remark="超级芯片整颗计价，整机不再另计 GPU 与内存")
TIERS = ("入门", "标准", "高配")
MAPS = {"1S": 1, "2S": 2}
# 采集包 4 外的 GH200 整机（型号与规格均为 GH200）
DEVICES = {
    1084: "DL384 Gen12：GH200 NVL2，2 颗 GH200",
    1163: "EX154n Accelerator Blade：GH200 刀片",
    327: "S74G-2U：单颗 GH200",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    changed = []
    try:
        before = {d.id: build_context(db).compute_device(d)
                  for d in db.query(ServerDevice).filter(ServerDevice.id.in_(DEVICES))}
        order = (db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0) + 1
        if not db.query(ServerPricingParam).filter_by(is_section=True, section=SECTION).first():
            db.add(ServerPricingParam(sort_order=order, is_section=True, section=SECTION, label=SECTION))
            order += 1
            changed.append(f"参数分组 {SECTION}")
        for name, (label, value, note) in PARAMS.items():
            if not db.query(ServerPricingParam).filter_by(name=name).first():
                db.add(ServerPricingParam(sort_order=order, is_section=False, section=SECTION, name=name,
                                          label=label, value=value, note=f"{TODAY} {note}"))
                order += 1
                changed.append(f"参数 {name} = {value}")
        if not db.query(ServerPricingPart).filter_by(pn=PN).first():
            sort = (db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0) + 1
            db.add(ServerPricingPart(sort_order=sort, **PART))
            changed.append(f"部件 {PN} {PART['price_formula']}")
        sort = (db.query(func.max(ServerPricingCpuMap.sort_order)).scalar() or 0) + 1
        for socket, qty in MAPS.items():
            for tier in TIERS:
                if not db.query(ServerPricingCpuMap).filter_by(socket=socket, generation=GEN, tier=tier).first():
                    db.add(ServerPricingCpuMap(sort_order=sort, socket=socket, generation=GEN, tier=tier, pn=PN, qty=qty))
                    sort += 1
                    changed.append(f"CPU 对照 {socket}|{GEN}|{tier} → {PN} × {qty}")
        for i, why in DEVICES.items():
            d = db.get(ServerDevice, i)
            if d and d.generation != GEN:
                note = f"{TODAY} 代际 {d.generation}→{GEN}（{why}）"
                changed.append(f"#{i} {d.model}：{note}")
                d.generation = GEN
                d.correction_note = f"{d.correction_note}；{note}" if d.correction_note else note
        db.flush()
        ctx = build_context(db)
        print(f"CPU-GRACE 单价 {ctx.part_price(PN)}")
        for x in changed:
            print("  " + x)
        for i, b in before.items():
            a = ctx.compute_device(db.get(ServerDevice, i))
            print(f"  #{i} 参考价 {b.get('reference_price')} → {a.get('reference_price')}（{a.get('price_status')}）")
        print(f"共 {len(changed)} 项改动")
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

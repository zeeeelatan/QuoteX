"""小型机停产代际改上市价口径（2026-11-21，用户确认 A + ①）。默认预览，--apply 写库，可重复运行。

有上市价样本的处理器改为美元标价 × FX_USD × K_VAT（公式见 minicomputer.CPU_FORMULAS）；
入门底座 B_MINI_E 改为 Power S914 / S922 空机箱 3,150 美元 × FX_USD × K_VAT，中端 / 高端 / 工作站
随公式联动。在售 P10 / M8、B_MINI_NEW_*、平台系数、刀片底座、没有干净样本的代际不动。
原二手价写入备件价，只留作记录。

    venv/bin/python scripts/rebase_minicomputer_launch_20261121.py [--apply]
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingParam, ServerPricingPart  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.minicomputer import CPU_FORMULAS, LAUNCH_GENS, PARAMS  # noqa: E402


def cpu_pn(gen: str) -> str:
    return f"CPU-MINI-{gen}"

TODAY = "2026-11-21"
BASE = "B_MINI_E"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        devices = db.query(ServerDevice).filter(ServerDevice.template_id.like("T-MINI-%")).all()
        before = {d.id: build_context(db).compute_device(d).get("anchor_price") for d in devices}

        _, base_value, base_formula, base_note = PARAMS[BASE]
        p = db.query(ServerPricingParam).filter_by(name=BASE).one()
        if (p.formula or None) != base_formula:
            print(f"参数 {BASE}：{p.formula or p.value} → {base_formula}（{base_value:g}）")
            p.value, p.formula = base_value, base_formula
            p.label, p.note = PARAMS[BASE][0], f"{TODAY} {base_note}"
        else:
            print(f"参数 {BASE} 已是上市价")

        for gen in sorted(LAUNCH_GENS):
            formula, source = CPU_FORMULAS[gen]
            part = db.query(ServerPricingPart).filter_by(pn=cpu_pn(gen)).one()
            if part.price_formula == formula:
                print(f"部件 {part.pn} 已是上市价")
                continue
            old = build_context(db).part_price(part.pn)
            print(f"部件 {part.pn}：{old:g} → {formula}")
            if part.spare_value is None:
                part.spare_value, part.spare_nature = old, "二手"
                part.spare_source = f"{TODAY} 自市场价移出的停产二手口径"
                part.spare_date = TODAY
            part.price_formula, part.price_value = formula, None
            part.price_nature, part.price_type = "官网价", "参数推算"
            part.price_source, part.price_date = source, TODAY
            part.description = part.description.replace("停产二手口径", "上市价口径")
        db.flush()

        ctx = build_context(db)
        changed = []
        for d in devices:
            new = ctx.compute_device(d).get("anchor_price")
            old = before[d.id]
            if old and new and abs(new - old) > 1:
                changed.append((new / old, d, old, new))
        ratios = [r for r, *_ in changed]
        for _, d, old, new in sorted(changed, key=lambda x: -x[0])[:8]:
            print(f"  {d.id:5} {d.model[:28]:28} {old:10.0f} → {new:10.0f}  {new / old:.2f}")
        if ratios:
            print(f"价格变化 {len(ratios)} 台，中位 ×{statistics.median(ratios):.2f}，"
                  f"合计 {sum(before[d.id] or 0 for d in devices):,.0f} → "
                  f"{sum(ctx.compute_device(d).get('anchor_price') or 0 for d in devices):,.0f}")
        else:
            print("价格变化 0 台")
        if not args.apply:
            db.rollback()
            print("预览模式，加 --apply 写库")
            return
        db.commit()
        print("已写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

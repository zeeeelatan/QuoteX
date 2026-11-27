"""内存单价按 2026 年成交价更新，同时冻结各模板底座（2026-11-17）。

底座原为「锚点报价 − 标准配置部件价」反推，锚点报价是按旧内存价报的。直接调内存价会把底座扣小，
所以先把 B_2U / B_4S / B_GPU / B_E / B_GPU8 固定为当前数值，再改内存单价，整机价随现行内存价上涨。

成交价依据（pilot/成交价采集/成交价样本_20261117.xlsx 部件样本）：
- 32GB DDR5 5600：7,400 元/条（2026-07-03 超聚变 2288H V7 框架协议合同）
- 32GB DDR4 2666：2,350 元/条（2026-07-06 联想服务器内存询价成交）

用法（在 backend 目录）：
    venv/bin/python scripts/update_memory_prices.py          # 预览，不写库
    venv/bin/python scripts/update_memory_prices.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingParam, ServerPricingPart  # noqa: E402
from fix_lenovo_server_devices import build_context  # noqa: E402

TODAY = "2026-11-17"
FROZEN_BASES = ["B_2U", "B_4S", "B_GPU", "B_E", "B_GPU8"]
FREEZE_NOTE = f"{TODAY} 内存调价前冻结为当前值，原公式 {{formula}}"

PART_UPDATES = {
    "4X77A08633": dict(price_value=2350, price_formula=None, price_type="成交价", price_nature="成交价",
                       price_source="联想服务器内存询价成交 HMA84GR7CJR4N-VK 32G 2666，"
                                    "https://www.qianlima.com/bid-611313168.html",
                       price_date="2026-07-06"),
    "MEM-DDR5-32": dict(alias="P_MEM5_32", price_value=7400, price_formula=None, price_type="成交价",
                        price_nature="成交价",
                        price_source="超聚变 2288H V7 框架协议合同 32GB DDR5 5600，"
                                     "https://www.qianlima.com/bid-610782224.html",
                        price_date="2026-07-03"),
    "MEM-DDR5-64": dict(price_formula="=ROUND(P_MEM5_32*2,0)", price_source="无 64GB 单品。按 2 条 32GB DDR5 成交价",
                        price_date=TODAY),
}


def prices(db):
    ctx = build_context(db)
    out = {}
    for d in db.query(ServerDevice):
        res = ctx.compute_device(d)
        if res["reference_price"] is not None:
            out[d.id] = res["reference_price"]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        before = prices(db)
        ctx = build_context(db)
        for name in FROZEN_BASES:
            p = db.query(ServerPricingParam).filter_by(name=name).first()
            if not p.formula:
                print(f"{name} 已冻结：{p.value:,.0f}")
                continue
            value = ctx.symbol(name)
            note = FREEZE_NOTE.format(formula=p.formula)
            p.note = f"{p.note}；{note}" if p.note else note
            p.value, p.formula = round(value), None
            print(f"冻结 {name} = {p.value:,.0f}")

        for pn, fields in PART_UPDATES.items():
            part = db.query(ServerPricingPart).filter_by(pn=pn).first()
            old = ctx.part_price(pn)
            for k, v in fields.items():
                setattr(part, k, v)
            db.flush()
            print(f"{pn}：{old:,.0f} → {build_context(db).part_price(pn):,.0f}")
        db.flush()

        after = prices(db)
        ratios = [after[k] / before[k] for k in before if k in after and before[k]]
        print(f"\n整机参考价变化（{len(ratios)} 台）：中位 ×{statistics.median(ratios):.3f}，"
              f"最小 ×{min(ratios):.3f}，最大 ×{max(ratios):.3f}")
        ctx = build_context(db)
        for tid in ("T-2U2S-D4", "T-2U2S-D5", "T-1U1S-E", "T-GPU8-D5"):
            amt = ctx.template_amounts(tid)
            print(f"  {tid}：底座 {amt.base:,.0f}，内存 {amt.memory:,.0f}")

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

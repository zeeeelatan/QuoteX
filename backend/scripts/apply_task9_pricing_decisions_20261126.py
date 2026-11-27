"""落地任务 9（9_仍不能改价再采）40 项人工定档与价格校准（2026-11-26）。

用户确认全部采纳：
1. 数值调整（5 项）：
   - K_MINI_SPARC: 0.2 -> 0.8（恢复 D-065 上市新品价口径，对齐 M06 PRIMEPOWER 650 / M3000 上市价量级）
   - B_E: 12500 -> 9000（贴近国内含税入门单路至强 E 实价隐含底座）
   - P_MINI_HMC: 20000 -> 25000（贴近 IBM HMC 上市新品价口径）
   - CPU-3250: 3200 -> 1500（按海光 3250 整机起步价 3,150 元修正偏高推算）
   - P_CPU_D2000: 1500 -> 800（按飞腾 D2000 整机价 1,749~2,689 元修正偏高推算）
2. 其余 33 项（B_GPU8、P_GH200_USD、P_CH_BL_M、POWER 底座与其余 22 个国产/停产嵌入式部件）：
   维持当前值与公式，补充「2026-11-26 任务9人工定档确认」依据说明。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/apply_task9_pricing_decisions_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice,
    ServerPricingParam,
    ServerPricingPart,
)
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 任务9人工定档确认"

PARAM_UPDATES = {
    "K_MINI_SPARC": (
        0.8,
        "2026-11-26 任务9人工定档确认：由二手时期 0.2 回调至 0.8，恢复 D-065 上市新品价口径（对齐 M06 富士通 PRIMEPOWER 650 / M3000 上市起步价量级）",
    ),
    "B_E": (
        9000.0,
        "2026-11-26 任务9人工定档确认：由 12,500 调整为 9,000，贴近国内含税入门单路至强 E（T150/R250/ST50/SR250）实价扣减部件后的隐含底座",
    ),
    "P_MINI_HMC": (
        25000.0,
        "2026-11-26 任务9人工定档确认：由 20,000 调整为 25,000，贴近 IBM HMC 上市新品价口径（约 $3,000~$5,000）",
    ),
    "P_CPU_D2000": (
        800.0,
        "2026-11-26 任务9人工定档确认：由 1,500 调整为 800（飞腾 D2000 含内存硬盘整机市场价 1,749~2,689 元）",
    ),
}

PARAM_KEEP_NOTES = (
    "B_GPU8",
    "P_GH200_USD",
    "P_CH_BL_M",
    "P_CPU_FT64",
    "P_CPU_KP",
    "P_CPU_S2500",
    "P_CPU_FT1500",
    "P_CPU_HI3559A",
    "P_CPU_KP916",
    "P_CPU_LS3B",
    "P_CPU_LS3C",
    "P_CPU_S5000C",
    "P_CPU_SW26010",
    "P_CPU_SW3231",
    "P_CPU_SW831",
    "P_NPU910",
)

PART_KEEP_NOTES = (
    "CPU-ATOM-C2550",
    "CPU-ATOM-C2750",
    "CPU-ATOM-J1900",
    "CPU-ATOM-S1260",
    "CPU-ZX-KH37800D",
    "CPU-ZX-KH40000",
    "CPU-ZX-KH40000-H",
)


def _append(text: str | None, extra: str) -> str:
    if TAG in (text or ""):
        return text or extra
    return "；".join(x for x in (text, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        devs = db.query(ServerDevice).all()
        ctx_before = build_context(db)
        before_prices = {d.id: ctx_before.compute_device(d).get("reference_price") for d in devs}

        changed_params = 0
        for name, (new_val, note_text) in PARAM_UPDATES.items():
            p = db.query(ServerPricingParam).filter_by(name=name).first()
            if p is None:
                raise SystemExit(f"参数 {name} 不存在，未改")
            if p.value != new_val or TAG not in (p.note or ""):
                p.value = new_val
                p.formula = None
                p.note = _append(p.note, note_text)
                changed_params += 1

        for name in PARAM_KEEP_NOTES:
            p = db.query(ServerPricingParam).filter_by(name=name).first()
            if p is None:
                continue
            if TAG not in (p.note or ""):
                p.note = _append(p.note, f"{TAG}（维持当前值，无公开单售渠道/已由整机成交反推或行业量级定档）")
                changed_params += 1

        changed_parts = 0
        pt3250 = db.query(ServerPricingPart).filter_by(pn="CPU-3250").first()
        if pt3250 is None:
            raise SystemExit("部件 CPU-3250 不存在，未改")
        if pt3250.price_value != 1500.0 or TAG not in (pt3250.price_source or ""):
            pt3250.price_value = 1500.0
            pt3250.price_formula = None
            pt3250.price_source = _append(
                pt3250.price_source,
                f"{TAG}：由 3,200 调整为 1,500（海光 3250 工作站整机起步价 3,150 元）",
            )
            pt3250.price_date = "2026-11-26"
            changed_parts += 1

        for pn in PART_KEEP_NOTES:
            pt = db.query(ServerPricingPart).filter_by(pn=pn).first()
            if pt is None:
                continue
            if TAG not in (pt.price_source or ""):
                pt.price_source = _append(pt.price_source, f"{TAG}（维持当前值结案）")
                changed_parts += 1

        db.flush()

        ctx_after = build_context(db)
        by_class = defaultdict(lambda: [0, 0.0, 0.0])
        changed_devs = []
        for d in devs:
            p0 = before_prices[d.id]
            p1 = ctx_after.compute_device(d).get("reference_price")
            if p0 != p1:
                changed_devs.append((d, p0, p1))
                rec = by_class[d.machine_class or "未分类"]
                rec[0] += 1
                rec[1] += p0 or 0.0
                rec[2] += p1 or 0.0

        print(f"参数改动 {changed_params} 项，部件改动 {changed_parts} 项，影响设备 {len(changed_devs)} 台：")
        for cls, (cnt, s0, s1) in sorted(by_class.items(), key=lambda x: -x[1][0]):
            print(f"  - {cls}: {cnt} 台 | 合计 {s0:,.0f} -> {s1:,.0f}")
        for d, p0, p1 in changed_devs[:10]:
            print(f"    示例 id={d.id} {d.manufacturer} {d.model} ({d.template_id}): {p0} -> {p1}")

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

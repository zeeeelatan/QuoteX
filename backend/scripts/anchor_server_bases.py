"""底座重新标定（D-049）：按当前部件价估算底座参数，输出标定报告；--apply 写库并记录新基线。

估算规则见 app/server_pricing/anchoring.py；后台「锚定检查」与本脚本共用同一套逻辑。

用法（在 backend 目录）：
    venv/bin/python scripts/anchor_server_bases.py            # 只出报告
    venv/bin/python scripts/anchor_server_bases.py --apply    # 写入底座参数与国产 CPU 价，记录基线
    venv/bin/python scripts/anchor_server_bases.py --baseline # 不改参数，只以当前值记录基线
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import Workbook  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing import anchoring  # noqa: E402
from calibrate_server_prices import write_sheet  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "pilot/CPU型号价格表/底座标定报告_20261117.xlsx"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    db = SessionLocal()
    ctx = build_context(db)
    est = anchoring.estimate(db, build_context(db))
    plan = [[p["name"], p["current"], p["proposed"], p["delta"], p["basis"]] for p in anchoring._proposals(ctx, est)]
    for row in plan:
        print("  ", row[:4], row[4][:60])

    summary = []
    for root in sorted(set(est.per_root) | set(est.pub_root)):
        deals = [v for _, v in est.per_root.get(root, [])]
        pubs = est.pub_root.get(root, [])
        summary.append([root, ctx.symbol(root), len(deals), round(statistics.median(deals)) if deals else None,
                        round(min(deals)) if deals else None, round(max(deals)) if deals else None, len(pubs),
                        round(statistics.median(pubs)) if pubs else None,
                        "；".join(f"{k} {v:,.0f}" for k, v in sorted(est.per_root.get(root, []), key=lambda x: x[1]))])

    wb = Workbook()
    wb.remove(wb.active)
    write_sheet(wb, "锚定结果", ["参数", "现值", "估算值", "变化", "依据"], plan, widths={"依据": 100})
    write_sheet(wb, "汇总", ["底座参数", "现值", "成交样本数（合并后）", "成交隐含中位", "最小", "最大", "公布价样本数",
                           "公布价隐含中位", "各样本隐含值"], summary, widths={"各样本隐含值": 90})
    write_sheet(wb, "成交样本", ["序号", "口径", "日期", "机型", "模板", "CPU代际", "配置", "折算成交价", "CPU小计",
                             "内存", "硬盘", "RAID", "GPU", "品牌系数", "底座参数", "形态系数", "隐含模板底座",
                             "隐含底座参数", "合并组"], est.deal_rows, widths={"配置": 50, "合并组": 26})
    write_sheet(wb, "公布价样本", ["机型", "模板", "CPU代际", "商品标题", "公布价", "CPU小计", "内存硬盘RAID GPU",
                              "品牌系数", "底座参数", "形态系数", "隐含底座参数"], est.pub_rows,
                widths={"商品标题": 70})
    write_sheet(wb, "锚定依据", ["部件 / 参数", "当前值"], [[k, v] for k, v in sorted(est.deps.items())],
                widths={"部件 / 参数": 30})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(args.out)
    print(f"已输出 {args.out}（锚定依据 {len(est.deps)} 项）")

    if args.apply:
        res = anchoring.apply(db, build_context, note="脚本重新标定")
        print("已写库：", res["impact"]["changed_devices"], "台设备价格变化")
    elif args.baseline:
        anchoring.record_baseline(db, build_context, anchoring.ACTION_ANCHOR,
                                  note="2026-11-17 CPU 型号价格入库后首次锚定（v0.5.14），记录基线")
        print("已记录基线")
    db.close()


if __name__ == "__main__":
    main()

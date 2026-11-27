"""成交价样本对比：带配置的整机成交价按实际配置计价后与模型比较，部件成交价与部件库比较。

输入：pilot/成交价采集/成交价样本_*.xlsx（整机样本、部件样本两张表）。
输出：同目录下「成交价对比_<日期>.xlsx」，并在终端打印汇总。只出对比，不改参数。

用法（在 backend 目录）：
    venv/bin/python scripts/compare_deal_samples.py [--samples 路径]
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import load_workbook  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.server_pricing.calibration import ConfigPricer, load_intel_rcp  # noqa: E402
from app.server_pricing.config_parser import parse_title  # noqa: E402
from calibrate_server_prices import DEFAULT_RCP, Workbook, write_sheet  # noqa: E402
from fix_lenovo_server_devices import build_context  # noqa: E402

from app.server_pricing.anchoring import (  # noqa: E402
    BASE_WARRANTY_YEARS, MEMORY_SURGE_DATE, PRE_SURGE_MEM32, WARRANTY_RATE_PER_YEAR,
)

DEAL_DIR = Path(__file__).resolve().parents[2] / "pilot" / "成交价采集"
DEFAULT_SAMPLES = DEAL_DIR / "成交价样本_20261117.xlsx"
DEFAULT_OUT = DEAL_DIR / "成交价对比_20261117.xlsx"
# 只出对比、不进任何统计的价格口径：二手 / 翻新整机与新机价不是同一口径
REFERENCE_ONLY = {"二手整机"}

# 部件样本「部件」列 → 部件库对照 PN（按单位规格折算）
PART_REFERENCE = {
    "内存": {"DDR5": ("MEM-DDR5-32", 32), "DDR4": ("4X77A08633", 32)},
    "硬盘": {"960": ("4XB7A72439", 1)},
    "RAID": {"": ("7Y37A01083", 1)},
}


def rows(ws):
    it = ws.iter_rows(values_only=True)
    head = next(it)
    for r in it:
        if any(v is not None for v in r):
            yield dict(zip(head, r))


def part_reference(ctx, part: str, spec: str):
    table = PART_REFERENCE.get(part)
    if not table:
        return None, None
    for key, (pn, size) in table.items():
        if key in (spec or "").upper():
            return pn, ctx.part_price(pn)
    return None, None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    db = SessionLocal()
    ctx = build_context(db)
    rcp = load_intel_rcp(DEFAULT_RCP)
    pricer = ConfigPricer(ctx, rcp)
    pre_surge_pricer = ConfigPricer(ctx, rcp, mem_unit32=PRE_SURGE_MEM32)
    src = load_workbook(args.samples, read_only=True)

    machine_out, ratios, groups = [], [], {}
    for r in rows(src["整机样本"]):
        short = r.get("配置简写（解析用）")
        dev = db.get(ServerDevice, r["设备库ID"]) if r.get("设备库ID") else None
        deal = float(r["成交单价"])
        if not short or dev is None:
            reason = "无配置（待配对招标文件）" if not short else "设备库无此型号"
            machine_out.append([r["序号"], r["价格口径"], r["日期"], r["品牌"], r["设备库型号"], r["数量"], deal,
                                None, None, None, None, None, None, None, None, None, None, None, None, None,
                                reason])
            continue
        years = float(r.get("质保年限") or BASE_WARRANTY_YEARS)
        deduct = float(r.get("剔除金额") or 0)
        adjusted = (deal - deduct) / (1 + (years - BASE_WARRANTY_YEARS) * WARRANTY_RATE_PER_YEAR)
        date = str(r.get("日期") or "")
        pre_surge = bool(date) and date < MEMORY_SURGE_DATE
        cfg = parse_title(short)
        cp = (pre_surge_pricer if pre_surge else pricer).price(dev, cfg)
        std = ctx.compute_device(dev)["corrected_price"]
        ratio = adjusted / cp.total if cp.total else None
        counted = (r.get("进统计") or "是") != "否" and r["价格口径"] not in REFERENCE_ONLY
        group = r.get("合并组")
        if ratio and counted and group:
            g = groups.setdefault(group, [r["价格口径"], 0.0, 0.0])
            qty = float(r.get("数量") or 1)
            g[1] += adjusted * qty
            g[2] += cp.total * qty
        elif ratio and counted:
            ratios.append((r["价格口径"], ratio))
        notes = cp.gaps + cp.notes
        if pre_surge:
            notes.insert(0, "成交在内存涨价前，内存按涨价前价格")
        if r.get("剔除说明"):
            notes.insert(0, str(r["剔除说明"]))
        machine_out.append([
            r["序号"], r["价格口径"], r["日期"], r["品牌"], dev.model, r["数量"], deal, short,
            round(cp.cpu_subtotal), round(cp.base * cp.brand), round(cp.memory), round(cp.disk), round(cp.raid),
            round(cp.gpu), cp.total, years, deduct or None, round(adjusted), round(ratio, 3) if ratio else None,
            "是" if counted else "否", "；".join(notes) or None,
        ])

    # 同一中标结果的多个分项单价常被投标方不平衡分摊，按台数加权合并为一个样本
    for name, (kind, deal_sum, model_sum) in groups.items():
        ratios.append((kind, deal_sum / model_sum))
        print(f"合并组 {name}：按台数加权 折算成交 / 模型 = {deal_sum / model_sum:.3f}")

    part_out = []
    for r in rows(src["部件样本"]):
        pn, ref = part_reference(ctx, r["部件"], r["规格"])
        deal = float(r["成交单价"])
        part_out.append([r["序号"], r["价格口径"], r["日期"], r["整机"], r["部件"], r["规格"], deal, pn,
                         ref, round(deal / ref, 2) if ref else None, r.get("备注")])

    wb = Workbook()
    wb.remove(wb.active)
    write_sheet(wb, "整机对比", [
        "序号", "价格口径", "日期", "品牌", "设备库型号", "数量", "成交单价", "配置简写", "CPU小计", "底座(含品牌)",
        "内存价", "硬盘价", "RAID价", "GPU价", "实际配置模型价", "质保年限", "剔除金额", "折算成交价",
        "折算成交价/模型价", "进统计", "说明 / 缺口",
    ], machine_out, widths={"配置简写": 44, "说明 / 缺口": 50, "设备库型号": 22})
    write_sheet(wb, "部件对比", [
        "序号", "价格口径", "日期", "整机", "部件", "规格", "成交单价", "对照部件", "部件库单价", "成交价/部件库",
        "备注",
    ], part_out, widths={"规格": 34, "备注": 30})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(args.out)

    for row in machine_out:
        if row[18]:
            flag = "" if row[19] == "是" else "［不进统计］"
            print(f"{row[0]:>2} {row[1]} {row[4]}：折算成交 {row[17]:,.0f} / 模型 {row[14]:,.0f} = {row[18]}{flag}"
                  f"（CPU {row[8]:,} 底座 {row[9]:,} 内存 {row[10]:,} 硬盘 {row[11]:,} RAID {row[12]:,}）")
        elif row[7]:
            print(f"{row[0]:>2} {row[4]}：{row[20]}")
    if ratios:
        deals = [x for k, x in ratios if k != "经销商报价"]
        print(f"成交价/模型价：全部中位 {statistics.median(x for _, x in ratios):.3f}"
              + (f"，剔除经销商报价中位 {statistics.median(deals):.3f}（{len(deals)} 条）" if deals else ""))
        # D-043 分口径精度：直购 / 竞价成交看 ±20% 命中率（目标 80%）；招标中标价、经销商报价只看中位
        direct = [x for k, x in ratios if "中标" not in k and k != "经销商报价"]
        if direct:
            hit = sum(1 for x in direct if abs(x - 1) <= 0.2)
            print(f"D-043 直购/竞价成交 {len(direct)} 条：±20% 内 {hit} 条（{hit / len(direct):.0%}，目标 80%），"
                  f"中位 {statistics.median(direct):.3f}")
        for label, pick in (("招标中标价", lambda k: "中标" in k), ("经销商报价", lambda k: k == "经销商报价")):
            xs = [x for k, x in ratios if pick(k)]
            if xs:
                print(f"D-043 {label} {len(xs)} 条：中位 {statistics.median(xs):.3f}（不设误差带）")
    for row in part_out:
        if row[9]:
            print(f"部件 {row[5]}：成交 {row[6]:,.0f} / 部件库 {row[8]:,.0f} = {row[9]}")
    print(f"已输出 {args.out}")
    db.close()


if __name__ == "__main__":
    main()

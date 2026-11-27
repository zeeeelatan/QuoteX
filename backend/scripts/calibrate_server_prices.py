"""阶段 3 校准：按商品实际配置计价，把公布价折算到模板标准配置后与模型比较。

输入：配置解析结果（商品标题、去重后价格、设备库型号）、英特尔建议零售价 JSON、数据库中的定价参数。
输出：校准报告 xlsx（样本明细、按模板 / 代际 / 机型汇总、精度、校准建议）。只出建议，不改参数。

用法（在 backend 目录）：
    venv/bin/python scripts/calibrate_server_prices.py
"""
from __future__ import annotations

import argparse
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import Workbook, load_workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.server_pricing.calibration import ConfigPricer, load_intel_rcp  # noqa: E402
from app.server_pricing.config_parser import parse_title  # noqa: E402
from fix_lenovo_server_devices import build_context  # noqa: E402

PILOT = Path(__file__).resolve().parents[2] / "pilot" / "整机价格采集"
DEFAULT_PARSED = PILOT / "配置解析结果_20261117.xlsx"
DEFAULT_RCP = PILOT / "英特尔至强建议零售价_20261116.json"
DEFAULT_OUT = PILOT / "整机价格校准报告_20261117.xlsx"
MANUFACTURER = "联想/Lenovo"

MIN_RATIO = 0.5
MIN_FIT = 5

HEAD_FILL = PatternFill("solid", fgColor="DDEBF7")
WARN_FILL = PatternFill("solid", fgColor="FCE4D6")


def gmean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def mape(pairs):
    return sum(abs(p - a) / a for p, a in pairs) / len(pairs) if pairs else None


def within(pairs, tol):
    return sum(1 for p, a in pairs if abs(p - a) / a <= tol) / len(pairs) if pairs else None


def load_samples(path: Path):
    wb = load_workbook(path, read_only=True)
    rows = wb["解析结果"].iter_rows(values_only=True)
    head = next(rows)
    for r in rows:
        r = dict(zip(head, r))
        if r["是否主记录"] == "是" and r["商品类型"] == "整机" and r["商品价格(去重后)"] and r["设备库型号"]:
            yield r


def write_sheet(wb, title, header, rows, widths=None, warn_col=None):
    ws = wb.create_sheet(title)
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for row in rows:
        ws.append(row)
        if warn_col is not None and row[warn_col]:
            for c in ws[ws.max_row]:
                c.fill = WARN_FILL
    for i, h in enumerate(header, 1):
        ws.column_dimensions[get_column_letter(i)].width = (widths or {}).get(h, max(10, min(40, len(str(h)) * 2 + 2)))
    ws.freeze_panes = "A2"
    return ws


def fit_line(xs, ys):
    """最小二乘 y = a + b·x，返回 (a, b, R²)；x 无变化时返回 None。"""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - a - b * x) ** 2 for x, y in zip(xs, ys))
    return a, b, (1 - ss_res / ss_tot) if ss_tot else None


def fit_rows(items, key):
    groups = defaultdict(list)
    for it in items:
        groups[key(it)].append(it)
    out = []
    for k, its in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        fit = fit_line([i["parts"] for i in its], [i["published"] for i in its]) if len(its) >= MIN_FIT else None
        base = statistics.median(i["base"] for i in its)
        if fit is None:
            out.append([k, len(its), round(base), None, None, None, None, f"样本少于 {MIN_FIT} 条或配置无变化，不拟合"])
            continue
        a, b, r2 = fit
        out.append([k, len(its), round(base), round(a), round(a / base, 2), round(b, 2),
                    None if r2 is None else round(r2, 3),
                    "截距 = 部件价为 0 时的公布价（商城口径底座）；斜率 = 部件每 1 元模型价对应的公布价"])
    return out


def group_rows(items, key):
    groups = defaultdict(list)
    for it in items:
        groups[key(it)].append(it)
    out = []
    for k, its in sorted(groups.items(), key=lambda kv: (-len(kv[1]), str(kv[0]))):
        rs = [i["ratio"] for i in its]
        add = [i["published"] - i["actual"] for i in its]
        out.append([
            k, len(its), round(statistics.median(rs), 3), round(gmean(rs), 3), round(min(rs), 3), round(max(rs), 3),
            round(statistics.median(i["std"] for i in its)), round(statistics.median(i["std_mult"] for i in its)),
            round(statistics.median(add)), round(mape([(i["actual"], i["published"]) for i in its]), 3),
            "、".join(sorted({i["model"].replace("ThinkSystem ", "").replace("问天 ", "") for i in its})),
        ])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parsed", type=Path, default=DEFAULT_PARSED)
    ap.add_argument("--rcp", type=Path, default=DEFAULT_RCP)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    db = SessionLocal()
    ctx = build_context(db)
    pricer = ConfigPricer(ctx, load_intel_rcp(args.rcp))
    devices = {d.model: d for d in db.query(ServerDevice).filter(ServerDevice.manufacturer == MANUFACTURER)}

    detail, used = [], []
    for r in load_samples(args.parsed):
        dev = devices.get(r["设备库型号"])
        cfg = parse_title(r["商品标题"])
        published = float(r["商品价格(去重后)"])
        std_res = ctx.compute_device(dev) if dev else None
        std = std_res["corrected_price"] if std_res else None
        cp = pricer.price(dev, cfg) if dev else None
        gaps = list(cp.gaps) if cp else ["设备库无此型号"]
        if std is None:
            gaps.append(f"标准配置价：{std_res['price_basis'] if std_res else '无'}")
        if not gaps and published / cp.total < MIN_RATIO:
            gaps.append(f"疑似标价错误：公布价低于实际配置模型价的 {MIN_RATIO:.0%}")
        ok = not gaps
        ratio = published / cp.total if ok else None
        std_mult = std * ratio if ok else None
        std_add = published - (cp.total - std) if ok else None
        if ok:
            used.append(dict(model=dev.model, template=dev.template_id, generation=dev.generation,
                             cpu_gen=cfg.cpu.generation if cfg.cpu else None, published=published,
                             actual=cp.total, std=std, ratio=ratio, std_mult=std_mult, brand=cp.brand,
                             base=cp.base * cp.brand, parts=cp.total - cp.base * cp.brand))
        cpu = cfg.cpu
        detail.append([
            r["来源"], r["商品编号"], r["商品标题"], dev.model if dev else r["设备库型号"],
            dev.template_id if dev else None, dev.generation if dev else None,
            f"{cpu.model}（{cpu.family}/{cpu.generation}/{cpu.tier}）" if cpu else None,
            cp.cpu_qty if cp else None, round(cp.cpu_unit) if cp and cp.cpu_unit else None,
            cp.cpu_basis if cp else None, cfg.memory_total_gb, cfg.disk_summary, cfg.raid, cfg.gpu_summary,
            published, round(cp.cpu_subtotal) if cp else None, round(cp.base) if cp else None,
            cp.brand if cp else None, round(cp.memory) if cp else None, round(cp.disk) if cp else None,
            round(cp.raid) if cp else None, round(cp.gpu) if cp else None, cp.total if cp else None,
            round(ratio, 3) if ratio else None, std, round(std_mult) if std_mult else None,
            round(std_add) if std_add else None, "；".join(cp.notes) if cp else None,
            "；".join(gaps) or None,
        ])

    wb = Workbook()
    wb.remove(wb.active)

    ratios = [u["ratio"] for u in used]
    med = statistics.median(ratios)
    pairs_raw = [(u["actual"], u["published"]) for u in used]
    pairs_global = [(u["actual"] * med, u["published"]) for u in used]
    tpl_med = {k: statistics.median(u["ratio"] for u in used if u["template"] == k) for k in {u["template"] for u in used}}
    pairs_tpl = [(u["actual"] * tpl_med[u["template"]], u["published"]) for u in used]

    write_sheet(wb, "说明", ["项目", "内容"], [
        ("目的", "阶段 3 校准：先按配置差额把公布价折算到模板标准配置，再与模型比较（D-043）。"),
        ("样本", f"配置解析结果中主记录、整机、有价、已匹配联想设备库的商品 {len(detail)} 条；"
                 f"无缺口进入统计 {len(used)} 条。"),
        ("实际配置模型价", "ROUND((CPU 小计 + 模板底座) × 品牌系数 + 内存 + 硬盘 + RAID + GPU)，各项按标题解析出的实际配置计价。"),
        ("CPU", "部件库有该型号（CPU-<型号>）的直接取国内现价；没有的至强可扩展 / 至强 6 按同代标准 CPU 现价 × RCP 比；"
                "EPYC 4004：AMD 公开价 × 在售代际现价与 RCP 之比（CPU-6430 ÷ 6430 RCP）；其余按 CPU 对照档次部件价。"),
        ("内存", "每 GB 单价：DDR4 取 32GB RDIMM（4X77A08633），DDR5 取 MEM-DDR5-32；SPR/XEON6/AMD9 与 EPYC 4004 视为 DDR5。"),
        ("硬盘", "SSD/NVMe：480G/960G/3.84T 部件价分段插值；SAS：2.4T 10K 部件价 ×(0.36+0.64×容量/2.4T)；"
                 "SATA：2T/4T 部件价线性插值。"),
        ("RAID / GPU", "标题写明阵列卡按 730-8i 部件价，板载或未写为 0；显卡有部件价的计入，无部件价的样本不进统计。"),
        ("比值 r", "公布价 ÷ 实际配置模型价。r>1 表示公布价高于模型价。"),
        ("折算到标准配置", "乘法：模型标准配置价 × r；加法：公布价 −（实际配置模型价 − 模型标准配置价）。"),
        ("口径提醒", "商城 / 知识库价格是公布价（列表价），模型目标是含税成交价（D-041）。r 同时包含成交折扣和锚点误差，"
                   "需用真实成交报价把两者分开，本报告只出建议，不改参数。"),
    ], widths={"项目": 16, "内容": 120})

    write_sheet(wb, "样本明细", [
        "来源", "商品编号", "商品标题", "设备库型号", "模板", "库代际", "CPU（系列/代际/档次）", "CPU颗数", "CPU单价",
        "CPU计价依据", "内存GB", "硬盘", "RAID", "GPU", "公布价", "CPU小计", "底座", "品牌系数", "内存价", "硬盘价",
        "RAID价", "GPU价", "实际配置模型价", "r=公布价/模型价", "模型标准配置价", "公布价折算标准配置(乘法)",
        "公布价折算标准配置(加法)", "说明", "缺口（不进统计）",
    ], detail, widths={"商品标题": 60, "CPU计价依据": 34, "说明": 40, "缺口（不进统计）": 30, "硬盘": 24},
        warn_col=28)

    group_head = ["分组", "样本数", "r 中位数", "r 几何均值", "r 最小", "r 最大", "模型标准配置价(中位)",
                  "公布价折算标准配置(中位)", "公布价−模型价(中位)", "MAPE(未校准)", "机型"]
    write_sheet(wb, "按模板", group_head, group_rows(used, lambda u: u["template"]), widths={"机型": 50})
    write_sheet(wb, "按代际", group_head, group_rows(used, lambda u: u["cpu_gen"]), widths={"机型": 50})
    write_sheet(wb, "按机型", group_head, group_rows(used, lambda u: u["model"]), widths={"机型": 30})

    fits = fit_rows(used, lambda u: u["model"])
    write_sheet(wb, "底座与部件拆分", ["机型", "样本数", "模型底座(含品牌)", "回归截距", "截距/模型底座", "部件加价倍数",
                                  "R²", "说明"], fits, widths={"机型": 24, "说明": 60})

    def pct(x):
        return None if x is None else f"{x:.1%}"

    write_sheet(wb, "精度", ["口径", "样本数", "MAPE", "±15% 内", "±30% 内", "说明"], [
        ("未校准", len(used), pct(mape(pairs_raw)), pct(within(pairs_raw, .15)), pct(within(pairs_raw, .30)),
         "实际配置模型价直接对比公布价"),
        ("全局比值校准", len(used), pct(mape(pairs_global)), pct(within(pairs_global, .15)),
         pct(within(pairs_global, .30)), f"模型价 × r 中位数 {med:.3f}"),
        ("按模板比值校准", len(used), pct(mape(pairs_tpl)), pct(within(pairs_tpl, .15)), pct(within(pairs_tpl, .30)),
         "模型价 × 各模板 r 中位数（样本内拟合，偏乐观）"),
    ], widths={"说明": 50})

    proposals = [("整体水平", f"r 中位数 {med:.3f}、几何均值 {gmean(ratios):.3f}（{len(used)} 条）。"
                  f"若公布价按 {1 / med:.0%} 成交，模型与成交价持平；拿到真实成交价后据此定 CONV_PUBLIC。")]
    for row in group_rows(used, lambda u: u["template"]):
        tpl, n, r_med, _, r_min, r_max, std_med, std_mult_med, add_med = row[:9]
        brand = statistics.median(u["brand"] for u in used if u["template"] == tpl)
        proposals.append((tpl, f"{n} 条，r 中位 {r_med}（{r_min}~{r_max}）。以公布价为准时，底座约需调整 "
                               f"{add_med / brand:+,.0f}（按加法差额 ÷ 品牌系数 {brand:g}）；"
                               f"标准配置公布价折算约 {std_mult_med:,}，现模型 {std_med:,}。"
                               + ("样本少于 3 条，仅供参考。" if n < 3 else "")))
    write_sheet(wb, "校准建议", ["对象", "建议"], proposals, widths={"对象": 16, "建议": 120})

    args.out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(args.out)
    print(f"样本 {len(detail)} 条，进入统计 {len(used)} 条；r 中位 {med:.3f}，几何均值 {gmean(ratios):.3f}")
    print(f"MAPE 未校准 {pct(mape(pairs_raw))}，全局校准 {pct(mape(pairs_global))}，按模板 {pct(mape(pairs_tpl))}")
    for row in group_rows(used, lambda u: u["template"]):
        print("  ", row[:10])
    for row in group_rows(used, lambda u: u["cpu_gen"]):
        print("  ", row[:6])
    for row in fits:
        print("  拆分：", row[:7])
    skipped = [d for d in detail if d[28]]
    for d in skipped:
        print("  缺口：", d[3], d[28])
    print(f"已输出 {args.out}")
    db.close()


if __name__ == "__main__":
    main()

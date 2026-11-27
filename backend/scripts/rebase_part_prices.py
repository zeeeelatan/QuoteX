"""部件新品价 / 备件价拆分（D-065，2026-11-20）。默认预览，--apply 写库，可重复运行。

市场价统一为新品口径：停产部件取上市（或最后在售）时的新品价，二手 / 拆机 / 备件渠道价移入备件价，
只用于 FRU 维修成本。

- 英特尔 / AMD 服务器 CPU：现价是淘宝散片 / 拆机价的，新品价改为官方建议价或发布价
  ROUND(美元 × FX_USD × K_VAT)，报价性质「官网价」；原价移入备件价。来源优先级：
  英特尔建议零售价抓取表（2026-11-16） > 维基百科至强 / EPYC 型号表（2026-11-20 存档） > 本脚本 MANUAL。
- 取自备件价格表的内存 / 硬盘 / RAID：查不到上市价，新品价按备件价 ÷ K_SPARE_NEW 折算（推算，D 级），
  原价移入备件价。
- 国产 CPU、在售部件、小型机部件不动（小型机按上市价重标另行处理）。

    venv/bin/python scripts/rebase_part_prices.py [--apply]
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

from sqlalchemy import func

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingParam, ServerPricingPart  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.engine import price_snapshot  # noqa: E402

TODAY = "2026-11-20"
COLLECT = ROOT.parent / "pilot" / "整机价格采集"
INTEL_JSON = COLLECT / "英特尔至强建议零售价_20261116.json"
WIKI_DIR = COLLECT / "维基百科至强发布价_20261120"
WIKI_URL = "https://en.wikipedia.org/wiki/"

# 维基百科页面里的表格不是 cpulist 模板，或在模板页里，手工录入（美元，1kU 发布价）
MANUAL = {
    "E3-1220V6": (193, "List_of_Intel_Xeon_processors_(Kaby_Lake-based)"),
    "E3-1230V6": (250, "List_of_Intel_Xeon_processors_(Kaby_Lake-based)"),
    "E-2224": (193, "List_of_Intel_Xeon_processors_(Coffee_Lake-based)"),
    "E-2236": (284, "List_of_Intel_Xeon_processors_(Coffee_Lake-based)"),
    "E-2314": (182, "List_of_Intel_Xeon_processors_(Rocket_Lake-based)"),
    "E-2336": (284, "List_of_Intel_Xeon_processors_(Rocket_Lake-based)"),
    "E7450": (2301, "List_of_Intel_Xeon_processors_(Core-based)"),
    "X7460": (2729, "List_of_Intel_Xeon_processors_(Core-based)"),
    "7232P": (450, "Template:AMD_Epyc_7002_series"),
    "7252": (475, "Template:AMD_Epyc_7002_series"),
    "7313": (1083, "Template:AMD_Epyc_7003_series"),
    "7313P": (913, "Template:AMD_Epyc_7003_series"),
    "7543": (3761, "Template:AMD_Epyc_7003_series"),
    "7543P": (2730, "Template:AMD_Epyc_7003_series"),
}
X86_GENS = {"SKL", "CL", "ICX", "HSW", "SNB", "NHM", "OLD", "AMD"}
SPARE_TABLE_MARK = "备件价格表"
PARAM_SECTION = "价格口径（D-065）"
PARAMS = {
    "K_SPARE_NEW": ("备件价 / 新品价（缺上市价时折算）", 0.4,
                    "推算待校准：库内备件价格表九成新中位 ÷ 同规格新品成交价，DDR4 32GB 934/2350≈0.40、"
                    "480GB SSD 605/1299≈0.47、2TB 7.2K 350/1399≈0.25，取 0.4；只用于查不到上市价的内存 / 硬盘 / RAID"),
}


def norm(model: str) -> str:
    s = re.sub(r"(?i)intel®?|xeon®?|processor|gold|silver|bronze|platinum|\(.*?\)", " ", model)
    return re.sub(r"\s+", "", s).upper()


def usd(text) -> float | None:
    if not text:
        return None
    nums = [float(x.replace(",", "")) for x in re.findall(r"\$\s*([\d,]+(?:\.\d+)?)", str(text))]
    if not nums:
        return None
    if "-" in str(text) and len(nums) >= 2:
        return round((nums[0] + nums[1]) / 2)
    return nums[0]


def launch_table() -> dict:
    table = {}
    for f in sorted(WIKI_DIR.glob("*.txt")):
        page = f"List_of_Intel_Xeon_processors_({f.stem}-based)"
        text = f.read_text()
        # 模板内可能嵌 {{n/a}}，也可能跨行：按「model= 到下一个 cpulist」切块取 price=
        for block in re.split(r"(?=\{\{cpulist\|)", text):
            model = re.search(r"^\{\{cpulist\|[^\n]*?model=([^|]+)\|", block)
            price = re.search(r"\|\s*price\s*=([^|}]*)", block)
            if model and price and usd(price.group(1)):
                table.setdefault(norm(model.group(1)), (usd(price.group(1)), "维基百科发布价", WIKI_URL + page))
    for k, (price, page) in MANUAL.items():
        table[k] = (price, "维基百科发布价", WIKI_URL + page)
    for row in json.loads(INTEL_JSON.read_text()):
        price = usd(row.get("rcp"))
        if price:
            table[norm(row["name"])] = (price, "英特尔建议零售价", f"pilot/整机价格采集/{INTEL_JSON.name}")
    return table


def ensure_params(db) -> int:
    changed = 0
    order = (db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0) + 1
    if not db.query(ServerPricingParam).filter_by(is_section=True, section=PARAM_SECTION).first():
        db.add(ServerPricingParam(sort_order=order, is_section=True, section=PARAM_SECTION, label=PARAM_SECTION))
        order += 1
        changed += 1
    for name, (label, value, note) in PARAMS.items():
        if db.query(ServerPricingParam).filter_by(name=name).first():
            continue
        db.add(ServerPricingParam(sort_order=order, is_section=False, section=PARAM_SECTION, name=name,
                                  label=label, value=value, note=f"{TODAY} {note}"))
        order += 1
        changed += 1
        print(f"参数 新建 {name} = {value}")
    return changed


def cpu_spare_nature(price_type) -> str:
    return "渠道现价（新品）" if "新品" in (price_type or "") else "拆机散片现价"


def fix_spare_labels(db) -> int:
    n = 0
    for p in db.query(ServerPricingPart).filter(ServerPricingPart.spare_nature == "拆机散片现价").all():
        nature = cpu_spare_nature((p.spare_source or "").split("；")[0])
        if nature != p.spare_nature:
            p.remark = (p.remark or "").replace(f"（{p.spare_nature}）", f"（{nature}）", 1)
            p.spare_nature = nature
            n += 1
    return n


def move_to_spare(p, nature: str) -> None:
    if p.spare_value is None and not p.spare_formula:
        p.spare_value, p.spare_formula = p.price_value, None
        p.spare_nature = nature
        p.spare_source = f"{p.price_type or ''}；{p.price_source or ''}".strip("；")
        p.spare_date = p.price_date


def plan(db, table) -> tuple[list, list]:
    done, missing = [], []
    for p in db.query(ServerPricingPart).order_by(ServerPricingPart.sort_order).all():
        if p.price_formula or p.price_value is None:
            continue
        gen = (p.key_param or "").split("/")[0].strip()
        old = p.price_value
        if p.part_class == "CPU" and gen in X86_GENS and p.price_nature in ("渠道价", "推算"):
            hit = table.get(norm(p.pn.removeprefix("CPU-")))
            if not hit:
                missing.append(p)
                continue
            price, kind, src = hit
            move_to_spare(p, cpu_spare_nature(p.price_type))
            p.price_value, p.price_formula = None, f"=ROUND({price:g}*FX_USD*K_VAT,0)"
            p.price_nature, p.price_type = "官网价", f"{kind} ${price:g}（不含税）"
            p.price_source, p.price_date = f"{kind} ${price:g}（{src}）", TODAY
            p.remark = f"D-065：原记 {old:g} 元（{p.spare_nature}）移入备件价。" + (p.remark or "")
            done.append((p, old))
        elif SPARE_TABLE_MARK in (p.price_source or ""):
            move_to_spare(p, "备件渠道（九成新）")
            p.price_value, p.price_formula = None, f"=ROUND({old:g}/K_SPARE_NEW,0)"
            p.price_nature, p.price_type = "推算", "备件价折新品（D 级）"
            p.price_source, p.price_date = "无上市价：按备件价 ÷ K_SPARE_NEW 折新品等效价，待采上市价", TODAY
            p.remark = f"D-065：原记 {old:g} 元（备件价格表中位）移入备件价。" + (p.remark or "")
            done.append((p, old))
    return done, missing


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        devices = db.query(ServerDevice).all()
        before = price_snapshot(build_context(db), devices)
        changed = ensure_params(db) + fix_spare_labels(db)
        db.flush()
        done, missing = plan(db, launch_table())
        db.flush()
        ctx = build_context(db)
        for p, old in done:
            print(f"  {p.pn:<16} {old:>8g} → {ctx.part_price(p.pn) or 0:>9,.0f}  {p.price_type}")
        for p in missing:
            print(f"  未找到上市价：{p.pn}（{p.key_param}，{p.price_value:g} 元）")
        after = price_snapshot(ctx, devices)
        print(f"部件改动 {len(done)} 条，未找到上市价 {len(missing)} 条；参数改动 {changed} 项")

        moved = [d for d in devices if before.get(d.id) != after.get(d.id)]
        print(f"整机价变化 {len(moved)} 台")
        by_gen: dict = {}
        for d in moved:
            b, a = before.get(d.id), after.get(d.id)
            if b and a:
                by_gen.setdefault(d.generation or "—", []).append(a / b)
        for gen, ratios in sorted(by_gen.items(), key=lambda x: -len(x[1])):
            print(f"  代际 {gen:<10} {len(ratios):>4} 台  新/旧 中位 {statistics.median(ratios):.2f}"
                  f"（{min(ratios):.2f}~{max(ratios):.2f}）")
        for label, snap in (("改前", before), ("改后", after)):
            rs = [snap[d.id] / d.original_price for d in moved if snap.get(d.id) and d.original_price]
            if rs:
                print(f"  变化机型 模型价 / 原整机价 {label} 中位 {statistics.median(rs):.2f}（{len(rs)} 台有原价）")

        if args.apply and (done or changed):
            db.commit()
            print("已写库")
        else:
            db.rollback()
            if done or changed:
                print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

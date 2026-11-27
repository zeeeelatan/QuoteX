"""CPU 型号价格表入库（D-051 / D-052）：CPU 按真实代表型号计价，取代「金牌基准 × 代际系数 × 档次系数」。

输入：pilot/CPU型号价格表/CPU型号价格表_初稿_20261117.xlsx
  - 「代表型号现价」：在售代际（SPR/EMR、至强 6、至强 E-2400、EPYC 9004/9005）有「官网价（美元）」的型号按官网价，
    单价公式 =ROUND(美元 × FX_USD × K_VAT, 0)（D-052）；其余型号「核对后现价」有值时优先，否则取「国内现价（元，建议值）」；
  - 「组合映射」：每个 CPU 对照（代际 × 路数 × 档次）指向的代表型号，空表示国产 / 专用 CPU，不改。
处理：
  1. 每个代表型号建（或更新）一个部件 CPU-<型号>，官网价型号写公式，其余写固定单价，记录区间、可信度、来源；
  2. CPU 对照改指向代表型号部件；设备「指定CPU PN」引用旧推算部件的，改到同一对照组合的新部件；
  3. 兆芯借用金牌基准的部件改为固定值（按同档海光 / 至强 E 现价）；
  4. 删除不再被引用的旧推算 CPU 部件，删除金牌基准、代际系数、档次系数等参数。
默认只预览，加 --apply 才写库。

用法（在 backend 目录）：
    venv/bin/python scripts/apply_cpu_sku_prices.py [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import load_workbook  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingBom, ServerPricingCpuMap, ServerPricingParam, ServerPricingPart,
)

TABLE = Path(__file__).resolve().parents[2] / "pilot/CPU型号价格表/CPU型号价格表_初稿_20261117.xlsx"
PRICE_DATE = "2026-11-17"

RETIRED_PARAMS = [
    "P_CPU_CL", "K_CPU_ENT", "K_CPU_SLV", "P_CPU_E", "K_ICX", "K_SPR", "K_XEON6", "K_AMD", "K_HYGON", "K_DDR5",
    "K_SKL", "K_HSW", "K_SNB", "K_NHM", "K_OLD", "K_CPU_HIGH", "K_CPU_HIGH_MP",
]
RETIRED_FORMULA = re.compile(r"P_CPU_CL|P_CPU_E\b")
MODULE_SECTION_OLD = "CPU 与模块单价"
MODULE_SECTION_NEW = "计算模块单价（CPU 单价见部件库 CPU-<型号>，D-051）"
INTRO_NOTE = ("CPU 按「CPU 型号价格表」取价：每个代际 × 路数 × 档次指向一个真实代表型号（D-051）。"
              "在售型号按厂商官网价（英特尔建议零售价、AMD 1kU 价，美元不含税）× 汇率 × 增值税计（D-052）；"
              "停产型号和国产 CPU 没有有效官网价，按国内现价。计算模块等没有官网选件价的部件用黄字参数推算。"
              "底座 = 在售代际整机成交价 − 价格里已经单列的部件（D-049）。")
IN_SALE_GENS = {"SPR", "XEON6", "AMD9"}
OFFICIAL_SECTION = "CPU 官网价换算（在售型号，D-052）"
OFFICIAL_PARAMS = [
    ("FX_USD", "美元汇率", 7.10, "CPU 官网价（美元）折人民币；按需更新"),
    ("K_VAT", "增值税系数", 1.13, "官网价不含税，统一为含 13% 增值税的成交价口径"),
]
NEGATIVE_NOTE = "若底座出现负数，说明部件单价高于整机报价能撑住的水平，请复核部件价或锚定报价。"

# 兆芯无公开价，按同档海光 / 至强 E 代表型号现价（原公式借用金牌基准）
ZX_FIXED = {
    "CPU-ZX-KH40000": ("7280", "按海光 7280 现价"),
    "CPU-ZX-KH40000-H": ("7380", "按海光 7380 现价"),
    "CPU-ZX-KH37800D": ("E-2236", "按至强 E-2236 现价"),
}


def pn_for(sku: str) -> str:
    return "CPU-" + re.sub(r"\s+", "", sku).upper()


def read_table(path: Path):
    wb = load_workbook(path, data_only=True, read_only=True)
    skus = {}
    rows = wb["代表型号现价"].iter_rows(values_only=True)
    head = next(rows)
    for r in rows:
        r = dict(zip(head, r))
        if not r["型号"]:
            continue
        checked = r.get("核对后现价")
        r["单价"] = float(checked if checked not in (None, "") else r["国内现价（元，建议值）"])
        r["已核对"] = checked not in (None, "")
        usd = r.get("官网价（美元）")
        r["官网价"] = float(usd) if usd not in (None, "") and r["代际"] in IN_SALE_GENS else None
        skus[str(r["型号"])] = r
    mapping = {}
    rows = wb["组合映射"].iter_rows(values_only=True)
    head = next(rows)
    for r in rows:
        r = dict(zip(head, r))
        if r["代际"] and r["代表型号"]:
            mapping[(r["代际"], r["路数"], r["档次"])] = str(r["代表型号"])
    return skus, mapping


def part_fields(sku: str, r: dict) -> dict:
    nature_text = r["价格性质"] or ""
    remark = [f"现价区间 {r['现价区间（元）']}", f"可信度 {r['可信度']}"]
    if r.get("英特尔建议零售价"):
        remark.append(f"英特尔建议零售价 {r['英特尔建议零售价']}")
    if r.get("备注"):
        remark.append(r["备注"])
    if r["已核对"]:
        remark.append(f"已核对（{r.get('核对人') or ''} {r.get('核对来源') or ''}）".replace("（ ", "（"))
    common = dict(
        part_class="CPU", part_subclass=r["厂商"],
        description=f"{r['厂商']} {sku}（{r['档次']}，{r['核数']} 核）",
        key_param=f"{r['代际']} / {r['核数']}C", price_date=PRICE_DATE,
    )
    if r["官网价"] is not None:
        remark[0] = f"国内现价 {r['单价']:,.0f}（区间 {r['现价区间（元）']}，仅参考）"
        usd = f"{r['官网价']:g}"
        return dict(
            common, price_value=None, price_formula=f"=ROUND({usd}*FX_USD*K_VAT,0)",
            price_type=f"官网价 ${usd}（不含税）", price_nature="官网价",
            price_source=r.get("官网来源") or "", remark="；".join(str(x) for x in remark),
        )
    return dict(
        common, price_value=r["单价"], price_formula=None,
        price_type=nature_text[:64],
        price_nature="渠道价" if nature_text.startswith("渠道价") else "推算",
        price_source=r.get("核对来源") or r.get("来源链接") or nature_text,
        remark="；".join(str(x) for x in remark),
    )


def ensure_official_params(db) -> int:
    """在「单价和底座」分节的 CPU 说明之后插入官网价换算分节（汇率、增值税），已存在则不动。"""
    have = {p.name for p in db.query(ServerPricingParam).filter(
        ServerPricingParam.name.in_([n for n, *_ in OFFICIAL_PARAMS]))}
    missing = [x for x in OFFICIAL_PARAMS if x[0] not in have]
    if not missing:
        return 0
    rows = db.query(ServerPricingParam).order_by(ServerPricingParam.sort_order).all()
    anchor = next(p for p in rows if p.is_section and (p.label or "").startswith("CPU 按"))
    new = [ServerPricingParam(is_section=True, label=OFFICIAL_SECTION)]
    new += [ServerPricingParam(is_section=False, section=OFFICIAL_SECTION, name=n, label=lb, value=v, note=nt)
            for n, lb, v, nt in missing]
    for p in rows:
        if p.sort_order > anchor.sort_order:
            p.sort_order += len(new)
    db.flush()
    for i, p in enumerate(new, 1):
        p.sort_order = anchor.sort_order + i
        db.add(p)
    return len(missing)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", type=Path, default=TABLE)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    skus, mapping = read_table(args.table)
    db = SessionLocal()
    added_params = ensure_official_params(db)
    parts = {p.pn: p for p in db.query(ServerPricingPart)}
    order = max(p.sort_order or 0 for p in parts.values())

    created = updated = 0
    for sku, r in skus.items():
        pn = pn_for(sku)
        fields = part_fields(sku, r)
        if pn in parts:
            for k, v in fields.items():
                setattr(parts[pn], k, v)
            updated += 1
        else:
            order += 1
            parts[pn] = ServerPricingPart(sort_order=order, pn=pn, **fields)
            db.add(parts[pn])
            created += 1
    db.flush()

    old_to_new = {}
    remapped = 0
    for m in db.query(ServerPricingCpuMap).order_by(ServerPricingCpuMap.sort_order):
        sku = mapping.get((m.generation, m.socket, m.tier))
        if not sku:
            continue
        new = pn_for(sku)
        old_to_new.setdefault(m.pn, new)
        if m.pn != new:
            m.pn = new
            remapped += 1

    overrides = []
    for d in db.query(ServerDevice).filter(ServerDevice.cpu_pn_override.isnot(None)):
        new = old_to_new.get(d.cpu_pn_override)
        if new and new != d.cpu_pn_override:
            overrides.append((d.id, d.model, d.cpu_pn_override, new))
            d.cpu_pn_override = new

    for pn, (sku, note) in ZX_FIXED.items():
        p = parts.get(pn)
        if p is not None and p.price_formula:
            p.price_value, p.price_formula = skus[sku]["单价"], None
            p.price_type, p.price_nature, p.price_date = "参数推算", "推算", PRICE_DATE
            p.price_source = f"无公开价；{note}（D-051）"
    db.flush()

    used = {m.pn for m in db.query(ServerPricingCpuMap)}
    used |= {d.cpu_pn_override for d in db.query(ServerDevice).filter(ServerDevice.cpu_pn_override.isnot(None))}
    used |= {b.pn for b in db.query(ServerPricingBom)}
    retired = [p for p in parts.values()
               if p.part_class == "CPU" and p.pn not in used and RETIRED_FORMULA.search(p.price_formula or "")]
    for p in retired:
        db.delete(p)
    still = [p.pn for p in parts.values() if p not in retired and RETIRED_FORMULA.search(p.price_formula or "")]
    if still:
        raise SystemExit(f"仍有部件引用金牌基准，未删除参数：{still}")

    params = db.query(ServerPricingParam).filter(ServerPricingParam.name.in_(RETIRED_PARAMS)).all()
    sections = {p.section for p in params}
    for p in params:
        db.delete(p)
    db.flush()
    emptied = []
    for s in sections:
        if s == MODULE_SECTION_OLD or db.query(ServerPricingParam).filter(ServerPricingParam.section == s).count():
            continue
        for h in db.query(ServerPricingParam).filter(ServerPricingParam.is_section.is_(True),
                                                     ServerPricingParam.label == s):
            db.delete(h)
            emptied.append(s)
    for p in db.query(ServerPricingParam).filter(ServerPricingParam.section == MODULE_SECTION_OLD):
        p.section = MODULE_SECTION_NEW
    for h in db.query(ServerPricingParam).filter(ServerPricingParam.is_section.is_(True)):
        if h.label == MODULE_SECTION_OLD:
            h.label = MODULE_SECTION_NEW
        elif (h.label or "").startswith(("CPU、DDR5、计算模块没有官网选件价", "CPU 按")):
            h.label = INTRO_NOTE
        elif (h.label or "").startswith("若这里出现负数"):
            h.label = NEGATIVE_NOTE

    official = sorted(s for s, r in skus.items() if r["官网价"] is not None)
    print(f"代表型号部件：新建 {created}，更新 {updated}（其中已核对 {sum(r['已核对'] for r in skus.values())}）")
    print(f"按官网价 {len(official)} 个：{official}；新增换算参数 {added_params} 个")
    print(f"CPU 对照改指向 {remapped} 行；设备指定 CPU 改 {len(overrides)} 台：{overrides}")
    print(f"删除旧推算 CPU 部件 {len(retired)} 个；删除参数 {len(params)} 个；删除空分节 {len(emptied)} 个：{emptied}")
    if args.apply:
        db.commit()
        print("已写库")
    else:
        db.rollback()
        print("预览完成，未写库（加 --apply 写库）")
    db.close()


if __name__ == "__main__":
    main()

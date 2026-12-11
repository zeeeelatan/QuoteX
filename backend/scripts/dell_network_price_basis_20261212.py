"""D-069 扩展到网络（Dell PowerSwitch 第一段）：证据表、证据入库、全库新旧价试算。

只读部件价，不写任何价格 / 推算参数。

  --evidence   汇总 pilot/Dell网络采价_20261212 与子 agent 结果，出 outputs/Dell网络价格证据_20261212.xlsx
  --import     把证据写入 part_price_evidence（domain='网络'），写前 pg_dump；重复运行跳过已有行
  --report     按「只有 Dell 核心底座用 Dell/渠道锚点、通用件保留现价」在内存里试算全库，
               出 outputs/Dell网络价格基准_全库新旧价差异_20261212.xlsx，不写库

口径：
- 新品价优先取 Dell 美国站默认配置器；本期实看结果：PowerSwitch 在售页均为 overview「Contact Us」，
  无 data-price / cf-module-wrap / 订单码，与主机 PowerEdge、存储 ME 默认配置器不同。
- 渠道公开价（Provantage / CDW 目录残价）只作参考锚，可信等级低；中国站同为联系销售。
- 美元按与主机/存储同一 Frankfurter 2026-12-11 汇率 6.6706；写入含税时 ×1.13。
- 核心件建议：仅交换底座；光模块、冗余电源、板卡、维保、许可保留现价。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "pilot" / "Dell网络采价_20261212"
TODAY = "20261212"
EVIDENCE_XLSX = ROOT / "outputs" / f"Dell网络价格证据_{TODAY}.xlsx"
REPORT_XLSX = ROOT / "outputs" / f"Dell网络价格基准_全库新旧价差异_{TODAY}.xlsx"
DUMP_DIR = PILOT / "backup"
DELL = "戴尔&易安信/DELL&EMC"
FX = 6.6706
VAT = 1.13
COLLECTED = date(2026, 12, 12)

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.models.pricing_catalog import PartPriceEvidence  # noqa: E402
from app.models.network_pricing import (  # noqa: E402
    NetworkDevice,
    NetworkDeviceAdjustment,
    NetworkPricingBom,
    NetworkPricingBrand,
    NetworkPricingParam,
    NetworkPricingPart,
    NetworkPricingTemplate,
)
from app.network_pricing.engine import NetworkPricingContext, load_network_context  # noqa: E402

WRAP = Alignment(wrap_text=True, vertical="top")
FONT = Font(name="Arial", size=10)
FONT_H = Font(name="Arial", size=12, bold=True)
FILL_H = PatternFill("solid", fgColor="DDE6F0")


def style_header(ws, ncol: int) -> None:
    for c in range(1, ncol + 1):
        cell = ws.cell(1, c)
        cell.font = Font(name="Arial", size=10, bold=True)
        cell.fill = FILL_H
        cell.alignment = WRAP
    ws.freeze_panes = "A2"


def load_agent_rows() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    s_path = PILOT / "agents" / "s_series" / "results.json"
    nz_path = PILOT / "agents" / "nz_series" / "results.json"
    if s_path.exists():
        for m in json.loads(s_path.read_text()):
            m = dict(m)
            m["_agent"] = "s_series"
            m.setdefault("family", "S")
            m.setdefault("source_type", "Dell官网" if m.get("page_type") == "overview" else "无")
            rows.append(m)
    if nz_path.exists():
        nz = json.loads(nz_path.read_text())
        for m in nz.get("models") or []:
            m = dict(m)
            m["_agent"] = "nz_series"
            rows.append(m)
    return rows


def usd_to_cny_ex(raw: Optional[float]) -> Optional[float]:
    if raw is None:
        return None
    return round(float(raw) * FX, 4)


def cny_ex_to_inc(ex: Optional[float]) -> Optional[float]:
    if ex is None:
        return None
    return round(float(ex) * VAT, 2)


def build_evidence_rows(agent_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Flatten collection into part_price_evidence-shaped dicts (not yet ORM)."""
    out: List[Dict[str, Any]] = []

    def add(**kw: Any) -> None:
        out.append(kw)

    for m in agent_rows:
        model = m.get("model") or ""
        pn_chassis = f"DELL-BASE-{model}"
        final_url = m.get("final_url") or m.get("dell_url") or (m.get("urls_tried") or [None])[0]
        page_type = m.get("page_type") or ""
        note = (m.get("evidence_note") or "")[:2000]
        conf = m.get("confidence") or "低"

        # Dell overview / redirect — 无在线价，记参考缺口
        if page_type in ("overview", "overview_contact", "redirect_home", "not_found", "support_no_price"):
            add(
                pn=pn_chassis, price_kind="参考", source_type="Dell官网",
                site="en-us", order_code=m.get("order_code"), url=final_url,
                title=f"PowerSwitch {model} {page_type}",
                raw_price=None, currency="USD", tax_included=False,
                fx_rate=FX, price_cny_ex_tax=None,
                derivation="美国站无默认配置器价（Contact Us / 跳转首页）；本行只记覆盖缺口",
                confidence=conf, note=note,
            )

        # Channel quotes nested on S-series
        cq = m.get("channel_quote") or {}
        if cq.get("price") is not None:
            raw = float(cq["price"])
            ex = usd_to_cny_ex(raw)
            kind = "参考" if (cq.get("stock") or "").lower().startswith("discontinued") or cq.get("discontinued_on") else "新品"
            add(
                pn=pn_chassis, price_kind=kind, source_type="渠道公开价",
                site="cdw" if "cdw" in (cq.get("source") or "").lower() else "channel",
                order_code=cq.get("mpn") or model, url=cq.get("url"),
                title=f"{cq.get('source')} {model}",
                raw_price=raw, currency="USD", tax_included=False,
                fx_rate=FX, price_cny_ex_tax=ex,
                derivation=f"渠道价 ${raw} × {FX} = ¥{ex} 不含税；含税建议 ¥{cny_ex_to_inc(ex)}（×1.13）。"
                           f" stock={cq.get('stock')} discontinued={cq.get('discontinued_on')}",
                confidence="低", note=(cq.get("note") or note)[:2000],
            )

        # N/Z channel with starting_price
        if m.get("source_type") == "渠道公开价" and m.get("starting_price") is not None:
            raw = float(m["starting_price"])
            ex = usd_to_cny_ex(raw)
            add(
                pn=pn_chassis, price_kind="新品", source_type="渠道公开价",
                site="provantage", order_code=m.get("order_code"), url=final_url,
                title=f"Provantage {model}",
                raw_price=raw, currency="USD", tax_included=False,
                fx_rate=FX, price_cny_ex_tax=ex,
                derivation=f"渠道成交价 ${raw} × {FX} = ¥{ex} 不含税；含税建议 ¥{cny_ex_to_inc(ex)}（×1.13）。"
                           f" 非 Dell 默认配置器；OS/电源捆绑见 note。",
                confidence=conf if conf in ("高", "中", "低", "high", "medium", "low") else "中",
                note=note,
            )

        # China reference if present
        cn = m.get("china_reference") or {}
        if cn.get("url"):
            add(
                pn=pn_chassis, price_kind="参考", source_type="Dell官网",
                site="zh-cn", order_code=None, url=cn.get("url"),
                title=cn.get("h1") or f"{model} 中国站",
                raw_price=None, currency="CNY", tax_included=None,
                fx_rate=None, price_cny_ex_tax=None,
                derivation="中国站参考；页面无标价，联系销售",
                confidence="低", note=cn.get("note") or "",
            )

    return out


def write_evidence_xlsx(agent_rows: List[Dict[str, Any]], evidence: List[Dict[str, Any]]) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "口径"
    lines = [
        "Dell 网络（PowerSwitch）价格证据 2026-12-12（只采集，不写部件价）",
        "",
        "1. 站点：优先美国站默认配置器。本期实看：S/N/Z 在售页均为 /shop/ipovw/ overview，CTA 为 Contact Us；"
        "spd/cty/pdp 不落配置器；无 data-price、无 cf-module-wrap、无 _tm_/promo_ 交换机订单码。",
        "2. 与存储 ME / 主机 PowerEdge 不同：网络设备官网目前没有可拆的默认配置器价，接近 D-069 对 PowerStore 的「无在线价」情形。",
        "3. 渠道公开价：Provantage N3248TE-ONF $6,147.41（库内无此型号）；CDW S5248F-ON 嵌入目录价 $28,338.99（已标 Discontinued 2026-06-09），只作参考。",
        f"4. 汇率：USD→CNY {FX}（与主机/存储证据同一 Frankfurter 2026-12-11）。含税成交 = 不含税 × {VAT}。",
        "5. 核心件建议：仅 Dell 独有交换底座用锚点价；光模块、冗余电源、板卡、维保、OS 许可保留现价（见 docs/网络套用Dell价格基准对照.md）。",
        "6. 子 agent：grok-4.7 采集 S 系列与 N/Z 系列，原始页在 pilot/Dell网络采价_20261212/agents/。",
    ]
    for i, t in enumerate(lines, 1):
        ws.cell(i, 1, t).font = FONT_H if i == 1 else FONT
        ws.cell(i, 1).alignment = WRAP
    ws.column_dimensions["A"].width = 140

    cov = wb.create_sheet("覆盖")
    heads = ["系列", "型号", "库内", "page_type", "Dell在线价", "渠道价USD", "订单码", "最终URL", "可信", "来源", "备注"]
    for c, h in enumerate(heads, 1):
        cov.cell(1, c, h)
    for r, m in enumerate(agent_rows, 2):
        cq = m.get("channel_quote") or {}
        ch = m.get("starting_price") if m.get("source_type") == "渠道公开价" else cq.get("price")
        cov.cell(r, 1, m.get("family") or m.get("_agent"))
        cov.cell(r, 2, m.get("model"))
        cov.cell(r, 3, "Y" if m.get("in_db") else "N")
        cov.cell(r, 4, m.get("page_type"))
        cov.cell(r, 5, m.get("starting_price") if m.get("source_type") == "Dell官网" else None)
        cov.cell(r, 6, ch)
        cov.cell(r, 7, m.get("order_code") or cq.get("mpn"))
        cov.cell(r, 8, m.get("final_url") or m.get("dell_url"))
        cov.cell(r, 9, m.get("confidence"))
        cov.cell(r, 10, m.get("source_type") or ("渠道" if ch else "Dell/无"))
        cov.cell(r, 11, (m.get("evidence_note") or "")[:300])
    style_header(cov, len(heads))
    for c, w in enumerate([8, 18, 6, 16, 12, 12, 16, 60, 8, 12, 60], 1):
        cov.column_dimensions[get_column_letter(c)].width = w

    ev = wb.create_sheet("证据")
    eh = ["pn", "price_kind", "source_type", "site", "order_code", "url", "title",
          "raw_price", "currency", "tax_included", "fx_rate", "price_cny_ex_tax",
          "price_cny_inc_tax", "derivation", "confidence", "note"]
    for c, h in enumerate(eh, 1):
        ev.cell(1, c, h)
    for r, row in enumerate(evidence, 2):
        for c, h in enumerate(eh, 1):
            if h == "price_cny_inc_tax":
                ev.cell(r, c, cny_ex_to_inc(row.get("price_cny_ex_tax")))
            else:
                ev.cell(r, c, row.get(h))
    style_header(ev, len(eh))

    sug = wb.create_sheet("部件建议价")
    sh = ["pn", "型号", "来源", "raw_USD", "不含税CNY", "含税CNY", "对应模板底座参数", "库内参数现值", "是否建议写库", "说明"]
    for c, h in enumerate(sh, 1):
        sug.cell(1, c, h)
    # map DB models → template base param
    db = SessionLocal()
    try:
        dell_devs = {
            d.model: d for d in db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == DELL, NetworkDevice.is_archived.is_(False)
            ).all()
        }
        params = {p.name: p.value for p in db.query(NetworkPricingParam).all()}
        boms = db.query(NetworkPricingBom).all()
        tpl_base_pn = {}
        for b in boms:
            part = db.query(NetworkPricingPart).filter(NetworkPricingPart.pn == b.pn).first()
            if part and part.apply_brand_coef:
                tpl_base_pn[b.template_id] = b.pn
    finally:
        db.close()

    r = 2
    for row in evidence:
        if row.get("raw_price") is None:
            continue
        model = row["pn"].replace("DELL-BASE-", "", 1)
        dev = dell_devs.get(model)
        pname = None
        pcur = None
        if dev and dev.template_id and dev.template_id in tpl_base_pn:
            base_pn = tpl_base_pn[dev.template_id]
            # formula =P_NET_...
            db = SessionLocal()
            try:
                part = db.query(NetworkPricingPart).filter(NetworkPricingPart.pn == base_pn).first()
                if part and part.price_formula and part.price_formula.startswith("="):
                    pname = part.price_formula[1:].strip()
                    pcur = params.get(pname)
            finally:
                db.close()
        sug.cell(r, 1, row["pn"])
        sug.cell(r, 2, model)
        sug.cell(r, 3, row["source_type"])
        sug.cell(r, 4, row["raw_price"])
        sug.cell(r, 5, row["price_cny_ex_tax"])
        sug.cell(r, 6, cny_ex_to_inc(row["price_cny_ex_tax"]))
        sug.cell(r, 7, pname)
        sug.cell(r, 8, pcur)
        sug.cell(r, 9, "否（待负责人确认；且非 Dell 默认配置器）")
        sug.cell(r, 10, row.get("derivation"))
        r += 1
    style_header(sug, len(sh))

    EVIDENCE_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(EVIDENCE_XLSX)


def pg_dump(path: Path) -> None:
    url = engine.url
    env = dict(os.environ, PGPASSWORD=url.password or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["pg_dump", "-h", url.host or "localhost", "-p", str(url.port or 5432), "-U", url.username,
           "-Fc", "-f", str(path), url.database]
    subprocess.run(cmd, check=True, env=env)


def _norm_conf(c: Optional[str]) -> str:
    if not c:
        return "低"
    m = {"high": "高", "medium": "中", "low": "低", "高": "高", "中": "中", "低": "低"}
    return m.get(str(c), str(c)[:16])


def import_evidence(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    db = SessionLocal()
    try:
        existing = {
            (e.pn, e.site, e.order_code, e.raw_price, e.title, e.collected_at)
            for e in db.query(PartPriceEvidence).filter(PartPriceEvidence.domain == "网络").all()
        }
        part_before = {
            p.pn: (p.price_value, p.price_formula)
            for p in db.query(NetworkPricingPart).all()
        }
        param_before = {p.name: (p.value, p.formula) for p in db.query(NetworkPricingParam).all()}
        inserted = skipped = 0
        for row in rows:
            key = (row["pn"], row["site"], row["order_code"], row["raw_price"], row["title"], COLLECTED)
            if key in existing:
                skipped += 1
                continue
            db.add(PartPriceEvidence(
                domain="网络", pn=row["pn"], price_kind=row["price_kind"], source_type=row["source_type"],
                site=row["site"], order_code=row["order_code"], url=row["url"], title=row["title"],
                raw_price=row["raw_price"], currency=row["currency"], tax_included=row["tax_included"],
                fx_rate=row["fx_rate"], price_cny_ex_tax=row["price_cny_ex_tax"],
                derivation=row["derivation"], collected_at=COLLECTED,
                confidence=_norm_conf(row.get("confidence")), note=row.get("note"),
            ))
            existing.add(key)
            inserted += 1
        db.flush()
        if {p.pn: (p.price_value, p.price_formula) for p in db.query(NetworkPricingPart).all()} != part_before:
            raise RuntimeError("部件价格被改动，回滚")
        if {p.name: (p.value, p.formula) for p in db.query(NetworkPricingParam).all()} != param_before:
            raise RuntimeError("推算参数被改动，回滚")
        db.commit()
        return {"inserted": inserted, "skipped": skipped}
    finally:
        db.close()


def compute_all(ctx: NetworkPricingContext, devices: List[NetworkDevice]) -> Dict[int, Dict[str, Any]]:
    out = {}
    for d in devices:
        r = ctx.compute_device(d)
        out[d.id] = {
            "std": r.get("standard_price"), "full": r.get("full_price"),
            "std_exact": r.get("standard_exact"), "full_exact": r.get("full_exact"),
            "base": r.get("base_price"), "k": r.get("brand_coef"),
            "family": d.network_family, "tpl": d.template_id,
            "mfr": d.manufacturer, "series": d.series, "model": d.model,
        }
    return out


def apply_dell_base_overrides(
    ctx: NetworkPricingContext,
    anchors: Dict[str, float],
) -> None:
    """In-memory: for Dell devices only, replace core base unit price with tax-inclusive CNY anchor, coef=1.

    anchors: model -> 含税人民币底座价
    """
    # Build per-device part price overlay via monkeypatching part_prices + fake brand coef for DELL-BASE
    # Simpler path: temporarily set brand coef for Dell to 1 and replace the template base part price
    # only when computing Dell devices that have an anchor.

    orig_compute = ctx.compute_device

    def compute_device(device, extra_adjustments=None):  # type: ignore[no-untyped-def]
        model = (device.model or "").strip()
        if device.manufacturer != DELL or model not in anchors:
            return orig_compute(device, extra_adjustments=extra_adjustments)
        # clone part prices with base PN overridden
        tpl = device.template_id
        bom = ctx.boms.get(tpl) or []
        base_pns = [b.pn for b in bom if ctx.parts.get(b.pn) and ctx.parts[b.pn].apply_brand_coef]
        if not base_pns:
            return orig_compute(device, extra_adjustments=extra_adjustments)
        saved = {pn: ctx.part_prices.get(pn) for pn in base_pns}
        saved_brands = dict(ctx.brands)
        try:
            for pn in base_pns:
                ctx.part_prices[pn] = anchors[model]
            # force brand coef 1 for this compute by swapping brand row
            b = ctx.brands.get(DELL)
            if b is not None:
                nb = SimpleNamespace(**{c.name: getattr(b, c.name) for c in b.__table__.columns})
                nb.coefficient = 1.0
                ctx.brands[DELL] = nb  # type: ignore[assignment]
            return orig_compute(device, extra_adjustments=extra_adjustments)
        finally:
            for pn, v in saved.items():
                if v is None:
                    ctx.part_prices.pop(pn, None)
                else:
                    ctx.part_prices[pn] = v
            ctx.brands = saved_brands  # type: ignore[assignment]

    ctx.compute_device = compute_device  # type: ignore[method-assign]


def write_report(
    devices: List[NetworkDevice],
    old: Dict[int, Dict[str, Any]],
    new: Dict[int, Dict[str, Any]],
    anchors: Dict[str, float],
    scenario_name: str,
    path: Optional[Path] = None,
) -> Dict[str, Any]:
    return _write_report_to(path or REPORT_XLSX, devices, old, new, anchors, scenario_name)


def _write_report_to(
    path: Path,
    devices: List[NetworkDevice],
    old: Dict[int, Dict[str, Any]],
    new: Dict[int, Dict[str, Any]],
    anchors: Dict[str, float],
    scenario_name: str,
) -> Dict[str, Any]:
    wb = Workbook()
    ws = wb.active
    ws.title = "口径"
    lines = [
        f"Dell 网络价格基准 全库新旧价试算（{TODAY}，只出表，不写库）— {scenario_name}",
        "",
        "1. 主方案：Dell 美国站无默认配置器锚点 → 不对任何部件/参数改价，全库新旧价应一致（验证引擎与采集缺口）。",
        "2. 敏感性：仅对有渠道锚点且库内存在的 Dell 型号，把模板核心底座单价临时换成渠道含税价，品牌系数按 1 计；"
        "通用件（光模块/电源/板卡）保留现价；其他品牌不动。",
        f"3. 汇率 {FX}，含税 ×{VAT}。本期渠道锚点：" + ("；".join(f"{k}=¥{v:,.2f}" for k, v in anchors.items()) or "无"),
        "4. 统计两边都有标配价的设备；变化额 = 新标配 − 旧标配。",
    ]
    for i, t in enumerate(lines, 1):
        ws.cell(i, 1, t).font = FONT_H if i == 1 else FONT
        ws.cell(i, 1).alignment = WRAP
    ws.column_dimensions["A"].width = 140

    mws = wb.create_sheet("型号")
    heads = ["id", "标准号", "厂商", "系列", "型号", "家族", "模板", "品牌系数",
             "标配现价", "标配新价", "标配变化率", "满配现价", "满配新价", "满配变化率", "标配价差"]
    for c, h in enumerate(heads, 1):
        mws.cell(1, c, h)
    changed = []
    sum_old = sum_new = 0.0
    n_both = n_chg = 0
    by_family = defaultdict(lambda: {"n": 0, "old": 0.0, "new": 0.0})
    by_brand = defaultdict(lambda: {"n": 0, "old": 0.0, "new": 0.0})
    r = 2
    for d in devices:
        o, n = old.get(d.id), new.get(d.id)
        if not o or not n or o["std"] is None or n["std"] is None:
            continue
        n_both += 1
        oo, nn = float(o["std"]), float(n["std"])
        sum_old += oo
        sum_new += nn
        delta = nn - oo
        rate = (delta / oo) if oo else None
        if abs(delta) >= 0.5:
            n_chg += 1
            changed.append((abs(delta), d, oo, nn, delta, rate, o, n))
        by_family[d.network_family or ""]["n"] += 1
        by_family[d.network_family or ""]["old"] += oo
        by_family[d.network_family or ""]["new"] += nn
        by_brand[d.manufacturer or ""]["n"] += 1
        by_brand[d.manufacturer or ""]["old"] += oo
        by_brand[d.manufacturer or ""]["new"] += nn
        mws.cell(r, 1, d.id)
        mws.cell(r, 2, d.standard_id)
        mws.cell(r, 3, d.manufacturer)
        mws.cell(r, 4, d.series)
        mws.cell(r, 5, d.model)
        mws.cell(r, 6, d.network_family)
        mws.cell(r, 7, d.template_id)
        mws.cell(r, 8, o.get("k"))
        mws.cell(r, 9, oo)
        mws.cell(r, 10, nn)
        mws.cell(r, 11, rate)
        mws.cell(r, 11).number_format = "0.00%"
        mws.cell(r, 12, o.get("full"))
        mws.cell(r, 13, n.get("full"))
        if o.get("full") and n.get("full"):
            mws.cell(r, 14, (float(n["full"]) - float(o["full"])) / float(o["full"]))
            mws.cell(r, 14).number_format = "0.00%"
        mws.cell(r, 15, delta)
        r += 1
    style_header(mws, len(heads))

    fam = wb.create_sheet("家族")
    for c, h in enumerate(["家族", "台数", "标配合计现价", "标配合计新价", "变化率"], 1):
        fam.cell(1, c, h)
    rr = 2
    for k, v in sorted(by_family.items(), key=lambda x: -x[1]["old"]):
        fam.cell(rr, 1, k)
        fam.cell(rr, 2, v["n"])
        fam.cell(rr, 3, round(v["old"], 2))
        fam.cell(rr, 4, round(v["new"], 2))
        fam.cell(rr, 5, (v["new"] - v["old"]) / v["old"] if v["old"] else None)
        fam.cell(rr, 5).number_format = "0.00%"
        rr += 1
    style_header(fam, 5)

    br = wb.create_sheet("品牌")
    for c, h in enumerate(["品牌", "台数", "标配合计现价", "标配合计新价", "变化率"], 1):
        br.cell(1, c, h)
    rr = 2
    for k, v in sorted(by_brand.items(), key=lambda x: -abs(x[1]["new"] - x[1]["old"]))[:50]:
        br.cell(rr, 1, k)
        br.cell(rr, 2, v["n"])
        br.cell(rr, 3, round(v["old"], 2))
        br.cell(rr, 4, round(v["new"], 2))
        br.cell(rr, 5, (v["new"] - v["old"]) / v["old"] if v["old"] else None)
        br.cell(rr, 5).number_format = "0.00%"
        rr += 1
    style_header(br, 5)

    top = wb.create_sheet("变化额前20")
    for c, h in enumerate(["排名", "厂商", "型号", "模板", "标配现价", "标配新价", "价差", "变化率"], 1):
        top.cell(1, c, h)
    changed.sort(reverse=True)
    for i, (ad, d, oo, nn, delta, rate, o, n) in enumerate(changed[:20], 1):
        top.cell(i + 1, 1, i)
        top.cell(i + 1, 2, d.manufacturer)
        top.cell(i + 1, 3, d.model)
        top.cell(i + 1, 4, d.template_id)
        top.cell(i + 1, 5, oo)
        top.cell(i + 1, 6, nn)
        top.cell(i + 1, 7, delta)
        top.cell(i + 1, 8, rate)
        top.cell(i + 1, 8).number_format = "0.00%"
    style_header(top, 8)

    summary = {
        "scenario": scenario_name,
        "devices": len(devices),
        "both": n_both,
        "changed": n_chg,
        "sum_old": round(sum_old, 2),
        "sum_new": round(sum_new, 2),
        "pct": round((sum_new - sum_old) / sum_old * 100, 4) if sum_old else 0.0,
        "anchors": anchors,
    }
    sw = wb.create_sheet("汇总")
    for i, (k, v) in enumerate(summary.items(), 1):
        sw.cell(i, 1, k)
        sw.cell(i, 2, json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else v)

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return summary


def run_report() -> Dict[str, Any]:
    db = SessionLocal()
    try:
        ctx = load_network_context(db)
        devices = db.query(NetworkDevice).filter(NetworkDevice.is_archived.is_(False)).all()
        old = compute_all(ctx, devices)

        # Main: no overrides
        summary_main = write_report(devices, old, old, {}, "主方案：无 Dell 官网锚点，价格不变")

        # Sensitivity anchors from evidence with raw_price, only models in DB
        agent_rows = load_agent_rows()
        evidence = build_evidence_rows(agent_rows)
        dell_models = {d.model for d in devices if d.manufacturer == DELL}
        anchors: Dict[str, float] = {}
        for row in evidence:
            if row.get("raw_price") is None:
                continue
            model = row["pn"].replace("DELL-BASE-", "", 1)
            if model not in dell_models:
                continue
            if row["source_type"] != "渠道公开价":
                continue
            # prefer non-discontinued 新品; still allow 参考 if only one
            inc = cny_ex_to_inc(row["price_cny_ex_tax"])
            if inc is None:
                continue
            if model not in anchors or row["price_kind"] == "新品":
                anchors[model] = inc

        if anchors:
            ctx2 = load_network_context(db)
            apply_dell_base_overrides(ctx2, anchors)
            new = compute_all(ctx2, devices)
            sens_path = ROOT / "outputs" / f"Dell网络价格基准_全库新旧价差异_{TODAY}_渠道敏感性.xlsx"
            summary_sens = _write_report_to(
                sens_path, devices, old, new, anchors, "敏感性：渠道锚点仅落库内 Dell 型号底座"
            )
        else:
            summary_sens = {"scenario": "敏感性跳过", "reason": "库内 Dell 型号无可用渠道锚点"}

        return {"main": summary_main, "sensitivity": summary_sens, "report": str(REPORT_XLSX)}
    finally:
        db.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", action="store_true")
    ap.add_argument("--import", dest="do_import", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    if not any([args.evidence, args.do_import, args.report]):
        ap.print_help()
        sys.exit(1)

    agent_rows = load_agent_rows()
    evidence = build_evidence_rows(agent_rows)

    if args.evidence:
        write_evidence_xlsx(agent_rows, evidence)
        print(json.dumps({"evidence_xlsx": str(EVIDENCE_XLSX), "agent_models": len(agent_rows),
                          "evidence_rows": len(evidence)}, ensure_ascii=False))

    if args.do_import:
        stamp = date.today().strftime("%Y%m%d_%H%M%S")
        dump = DUMP_DIR / f"device_inventory_ai_quote_test_{stamp}.dump"
        pg_dump(dump)
        stats = import_evidence(evidence)
        # verify parts unchanged
        print(json.dumps({"dump": str(dump), **stats, "domain": "网络"}, ensure_ascii=False))

    if args.report:
        summary = run_report()
        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

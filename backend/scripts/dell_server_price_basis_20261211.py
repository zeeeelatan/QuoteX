"""D-069 扩展到主机（Dell PowerEdge 第一段）：证据表、证据入库、全库新旧价试算。只读部件价，不写任何价格。

  --evidence     读 pilot/Dell服务器采价_20261211 的配置页（解析与拆底座在 dell_server_pdp/），出 outputs/Dell服务器价格证据_20261211.xlsx
  --import       把证据写入 part_price_evidence（domain='主机'），写前 pg_dump；重复运行跳过已有行
  --report       按「只有核心件用 Dell 价、通用件保留现价」在内存里改底座参数，重算全库，
                 出 outputs/Dell服务器价格基准_全库新旧价差异_20261211.xlsx，不写库

口径：
- Dell.com 美国站标准订单码的 Dell Price 直接作新品价，不乘系数，按不含税记。中国站服务器页是固定配置，
  硬件选项没有单价，整机价约为美国站同配置的 3 倍，对不上，只留作参考证据。
- 美元按 Frankfurter 2026-12-11 的 6.6706 折人民币（与存储证据同一来源、同一天）。
- 促销订单码（promo_ / na_promo_）只记参考，不进入底座建议价。
- 底座（机箱 + 主板，含电源、风扇、Riser、默认网卡、iDRAC 基础许可、默认 PERC）是 Dell 特有的核心件，用 Dell 价；
  CPU、内存、硬盘、RAID 卡、GPU 是通用件，保留库内现价。
- 模板底座参数是跨品牌共用的（B_2U × 形态系数 × 品牌系数），所以参数写成 Dell 底座 / 戴尔系数，
  戴尔设备乘回去等于 Dell 价，其他品牌 = Dell 底座 × 本品牌系数 / 戴尔系数。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "pilot" / "Dell服务器采价_20261211"
sys.path.insert(0, str(Path(__file__).resolve().parent / "dell_server_pdp"))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.models.pricing_catalog import PartPriceEvidence  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerDeviceAdjustment, ServerPricingBom, ServerPricingBrand, ServerPricingCpuMap,
    ServerPricingParam, ServerPricingPart, ServerPricingTemplate,
)
from app.server_pricing.engine import PricingContext  # noqa: E402

import derive as dv  # noqa: E402

TODAY = "20261211"
EVIDENCE_XLSX = ROOT / "outputs" / f"Dell服务器价格证据_{TODAY}.xlsx"
REPORT_XLSX = ROOT / "outputs" / f"Dell服务器价格基准_全库新旧价差异_{TODAY}.xlsx"
DUMP_DIR = ROOT / "pilot" / f"Dell服务器采价_{TODAY}" / "backup"
DELL = "戴尔&易安信/DELL&EMC"
FX = dv.FX_USD
COLLECTED = date(2026, 12, 11)
RAID_PN = "7Y37A01083"       # 模板 RAID 730-8i；Dell 默认 PERC 含在底座里，锚定时按现价扣掉，避免和模板 RAID 行重复
VAT = 1.13

# 型号 → (库内模板, 形态说明, 锚定用途)
MODEL_ROLE: Dict[str, Tuple[str, str]] = {
    "R760": ("2U2S", "B_2U"), "R770": ("2U2S", "B_2U"), "R7625": ("2U2S", "B_2U"), "R7725": ("2U2S", "B_2U"),
    "R760XS": ("2U2S", "参考"), "R750": ("2U2S-15G", "代际"), "R750XS": ("2U2S-15G", "代际"),
    "R7525": ("2U2S-15G", "代际"),
    "R660": ("1U2S", "K_1U"), "R670": ("1U2S", "K_1U"), "R6625": ("1U2S", "K_1U"), "R6725": ("1U2S", "K_1U"),
    "R660XS": ("1U2S", "参考"), "R650": ("1U2S-15G", "代际"), "R650XS": ("1U2S-15G", "代际"), "R6525": ("1U2S-15G", "代际"),
    "R7615": ("2U1S", "K_1S"), "R7715": ("2U1S", "K_1S"), "R570": ("2U1S", "K_1S"), "R7515": ("2U1S-15G", "代际"),
    "R6615": ("1U1S", "K_1S"), "R6715": ("1U1S", "K_1S"), "R470": ("1U1S", "K_1S"), "R6515": ("1U1S-15G", "代际"),
    "R260": ("1U1SE", "B_E"), "R360": ("1U1SE", "B_E"), "R250": ("1U1SE-15G", "代际"), "R350": ("1U1SE-15G", "代际"),
    "T160": ("TW1SE", "K_TWR"), "T360": ("TW1SE", "K_TWR"), "T150": ("TW1SE-15G", "代际"), "T350": ("TW1SE-15G", "代际"),
    "T560": ("TW2S", "K_TWR"), "T550": ("TW2S-15G", "代际"),
    "R960": ("4U4S", "B_4S"), "R860": ("2U4S", "K_4S2U"),
    "R760XA": ("GPU", "B_GPU"), "R750XA": ("GPU-15G", "代际"), "R760XD2": ("2U2S", "参考"),
}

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


def model_from_url(url: str) -> Optional[str]:
    m = re.search(r"/spd/poweredge-([a-z]{1,2}\d{3,4}[a-z0-9]*)", url or "")
    return m.group(1).upper() if m else None


LIST_BOOK = re.compile(r"^pe_[a-z0-9]+_\d{5}_")


def code_type(site: str, code: Optional[str], page: Dict[str, Any]) -> str:
    """美国站 PowerEdge 裸型号链接直接落到 pe_<型号>_tm_vi_vp_sb，页面没有 Tailor Made、Deal 字样，
    isdoorbusterordercode=false，所以 _tm_ 按默认配置器算标准码。数字目录码（pe_r660_15878_vi_vp）
    各选项单价是配置器的 3.292 倍，是另一套价册，只作参考。"""
    c = (code or "").lower()
    if c.startswith("promo_") or c.startswith("na_promo_") or "promo" in c or "deals" in c:
        return "促销"
    if page.get("total_savings"):
        return "促销"
    if site != "en-us":
        return "中国站固定配置"
    if LIST_BOOK.match(c):
        return "目录价册"
    return "标准"


def collect() -> Dict[str, Any]:
    rcp = dv.library_cpu_usd()
    extra = Path(__file__).resolve().parent / "dell_server_pdp" / "cpu_list_price.json"
    rcp_src: Dict[str, str] = {k: "库内 CPU 官网价" for k in rcp}
    if extra.exists():
        for row in json.loads(extra.read_text()):
            tok = str(row["cpu"]).upper()
            if tok not in rcp and row.get("usd"):
                rcp[tok] = float(row["usd"])
                rcp_src[tok] = row.get("source") or "补采官网价"
    pages = []
    for p in dv.load_pages():
        if not p.get("options") and not p.get("starting_at") and not p.get("data_price"):
            continue
        d = dv.derive(p, rcp)
        if d["model"] is None:
            d["model"] = model_from_url(p.get("url") or "") or model_from_url(p.get("request") or "")
        if d["model"] is None:
            continue
        if d["start"] is None:
            d["start"] = p.get("data_price")
        d["code_type"] = code_type(p.get("site") or "", p.get("order_code"), p)
        d["title"] = p.get("title")
        d["page"] = p
        pages.append(d)
    best: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for d in pages:
        key = (d["site"], d["model"], d["order_code"] or d["page"]["file"])
        if key not in best or len(d["page"]["options"]) > len(best[key]["page"]["options"]):
            best[key] = d
    return {"pages": list(best.values()), "rcp": rcp, "rcp_src": rcp_src}


def chosen_bases(pages: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """每个型号取一行底座：美国站标准订单码优先；没有标准码时不取（促销只作参考）。"""
    out: Dict[str, Dict[str, Any]] = {}
    for d in pages:
        if d["site"] != "en-us" or d["code_type"] != "标准" or d.get("base") is None:
            continue
        prev = out.get(d["model"])
        if prev is None or (d["start"] or 0) < (prev["start"] or 0):
            out[d["model"]] = d
    return out


def anchors(bases: Dict[str, Dict[str, Any]], raid_ex: float, dell_coef: float) -> Dict[str, Any]:
    def cny(model: str) -> Optional[float]:
        d = bases.get(model)
        if d is None:
            return None
        v = d["base_cny_ex_tax"]
        if d.get("has_perc"):
            v -= raid_ex
        return v

    groups: Dict[str, List[Tuple[str, float]]] = defaultdict(list)
    for model, (form, _role) in MODEL_ROLE.items():
        v = cny(model)
        if v is not None:
            groups[form].append((model, v))
    med = {k: statistics.median(v for _, v in vals) for k, vals in groups.items()}
    res: Dict[str, Any] = {"groups": groups, "median": med, "dell_coef": dell_coef, "raid_ex": raid_ex,
                           "params": {}, "implied_k": {}}
    p = res["params"]
    if "2U2S" in med:
        p["B_2U"] = (med["2U2S"] / dell_coef, f"2U 双路 Dell 底座中位 {med['2U2S']:,.0f} ÷ 戴尔系数 {dell_coef}")
    if "1U1SE" in med:
        p["B_E"] = (med["1U1SE"] / dell_coef, f"1U 至强 E 单路 Dell 底座中位 {med['1U1SE']:,.0f} ÷ {dell_coef}")
    if "4U4S" in med:
        p["B_4S"] = (med["4U4S"] / dell_coef, f"4U 四路 Dell 底座 {med['4U4S']:,.0f} ÷ {dell_coef}")
    if "GPU" in med:
        p["B_GPU"] = (med["GPU"] / dell_coef, f"GPU 2U/4U Dell 底座（不含 GPU）{med['GPU']:,.0f} ÷ {dell_coef}")
    k = res["implied_k"]
    if "2U2S" in med:
        b = med["2U2S"]
        if "1U2S" in med:
            k["K_1U"] = med["1U2S"] / b
        one_s = [v for f in ("2U1S",) for _, v in groups.get(f, [])]
        if one_s:
            k["K_1S"] = statistics.median(one_s) / b
        if "TW2S" in med:
            k["K_TWR"] = med["TW2S"] / b
    if "1U1SE" in med and "TW1SE" in med:
        k["K_TWR(至强E)"] = med["TW1SE"] / med["1U1SE"]
    if "4U4S" in med and "2U4S" in med:
        k["K_4S2U"] = med["2U4S"] / med["4U4S"]
    return res


# ---------------- 证据 ----------------

def evidence_rows(pages: List[Dict[str, Any]], bases: Dict[str, Dict[str, Any]], rcp_src) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for d in pages:
        p = d["page"]
        site, code = d["site"], d["order_code"]
        usd = d["currency"] == "USD"
        fx = FX if usd else None
        tax = False if usd else True
        conv = (lambda v: None if v is None else (v * FX if usd else v / VAT))
        kind = "新品" if (usd and d["code_type"] == "标准") else "参考"
        conf = "高" if kind == "新品" else "低"
        why = "" if kind == "新品" else {
            "促销": "促销订单码（promo / deals / 页面有 Total Savings），只作参考。",
            "目录价册": "数字目录码，选项单价是默认配置器的 3.292 倍，另一套价册，只作参考。",
        }.get(d["code_type"], "中国站固定配置页，硬件选项无单价，整机价与美国站对不上，只作参考。")
        default_sel = [o["label"] for o in p["options"] if o["selected"] and o["input"] != "readonly"][:60]
        rows.append(dict(
            pn=f"{d['model']} 默认配置整机", price_kind=kind, source_type="Dell官网", site=site, order_code=code,
            url=d["url"], title=d["title"], raw_price=d["start"], currency=d["currency"], tax_included=tax, fx_rate=fx,
            price_cny_ex_tax=conv(d["start"]), derivation=None, confidence=conf,
            note=(f"页面起价（Dell Price）。{why}默认选中：" + "；".join(default_sel))[:3000],
            model=d["model"], group="整机", label="默认配置整机", select_type=None, default_qty=None,
        ))
        for o in p["options"]:
            if o["input"] == "readonly":
                continue
            raw = o["unit_price"] if o.get("unit_price") is not None else o.get("delta")
            if raw is None and not o["selected"]:
                if not o.get("no_longer_available"):
                    continue
            stype = "数量" if o.get("has_qty") else "单选"
            if o["selected"] and raw is None:
                raw = 0.0
            note_bits = [f"选项组「{o['module']}」" + (f" / {o['group']}" if o.get("group") else "")]
            note_bits.append("默认选中" + (f"，标配 {o['default_qty']:g} 件" if o.get("default_qty") else "") if o["selected"] else "未选中")
            note_bits.append("单价（/ea.）" if stype == "数量" else "相对默认项的差价，各行不能相加")
            if o.get("no_longer_available"):
                note_bits.append("页面标 No longer available")
            rows.append(dict(
                pn=f"{d['model']} / {o['module']} / {o['label']}"[:128], price_kind="参考" if kind == "参考" else "新品",
                source_type="Dell官网", site=site, order_code=code, url=d["url"], title=o["label"], raw_price=raw,
                currency=d["currency"], tax_included=tax, fx_rate=fx, price_cny_ex_tax=conv(raw), derivation=None,
                confidence="中" if kind == "新品" else "低", note="；".join(note_bits) + "。" + why,
                model=d["model"], group=o["module"], label=o["label"], select_type=stype, default_qty=o.get("default_qty"),
            ))
    for model, d in sorted(bases.items()):
        steps = [f"起价 {d['start']:,.2f}"]
        for mod, lab, unit, q in d["qty_items"]:
            steps.append(f"− {mod} {lab[:40]} {unit:,.2f}×{q:g}")
        steps.append(f"− 默认维保 {d['service']:,.2f}（{d['service_label']}）")
        steps.append(f"− CPU {d['cpu_token']} ×{d['n_cpu']} @ {d['cpu_dell_usd']:,.2f}（{d['cpu_method']}；官网价来源 {rcp_src.get(d['cpu_token'], '—')}）")
        steps.append(f"= 底座 {d['base']:,.2f} 美元 × {FX} = {d['base_cny_ex_tax']:,.2f} 元（不含税）")
        rows.append(dict(
            pn=f"{model} 底座（机箱+主板）", price_kind="新品", source_type="推算", site="en-us", order_code=d["order_code"],
            url=d["url"], title=f"PowerEdge {model} 底座推算", raw_price=d["base"], currency="USD", tax_included=False,
            fx_rate=FX, price_cny_ex_tax=d["base_cny_ex_tax"], derivation=" ".join(steps), confidence="中",
            note="底座含：" + "；".join(d["base_includes"])[:1500] + "。留在底座里的数量件：" +
                 "；".join(f"{lab[:40]} {u:,.2f}×{q:g}" for _m, lab, u, q in d["qty_kept"]),
            model=model, group="底座", label="底座推算", select_type=None, default_qty=None,
        ))
    return rows


def write_evidence_xlsx(data, bases, anc, rows) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "口径"
    lines = [
        "Dell 服务器（PowerEdge）价格证据口径（2026-12-11，只采集不写价）",
        "",
        "1. 新品价取 Dell.com 标准订单码的 Dell Price，不乘系数。中国站与美国站对得上时优先中国站，对不上用美国站。",
        "2. 中国站 PowerEdge 页（asper660、asper760 等）是固定配置：只有维保、部署等服务选项标价，CPU、内存、硬盘等硬件选项没有单价，"
        "整机价折不含税后约为美国站同档配置的 3 倍（R760 ¥381,258 对美国站 $10,000 档）。判为对不上，全部用美国站，中国站只记参考。",
        "3. 美国站价格按不含税记（页面 data-price-with-out-tax 与 data-price 相同）。美元按 Frankfurter 2026-12-11 汇率 6.6706 折人民币，"
        "与存储证据同一来源、同一天。中国站价 ÷ 1.13 记不含税。",
        "4. 订单码以 promo_ / na_promo_ 开头、带 _deals、或页面有 Total Savings 的只记参考，不参与底座建议价。"
        "美国站裸型号链接直接落到 pe_<型号>_tm_vi_vp_sb 配置器，页面无 Tailor Made、Deal 字样，isdoorbusterordercode=false，"
        "按默认配置器算标准码（存储 D-069 写的 Tailor Made 促销码与此不同，待负责人确认）。"
        "数字目录码（如 pe_r660_15878_vi_vp）同一选项单价是配置器的 3.292 倍，判为另一套目录价册，只记参考。",
        "5. 单选组 raw_price 是相对默认项的差价，各行不能相加；数量组 raw_price 是每件单价。",
        "6. 底座（机箱 + 主板）= 起价 − 默认内存 − 默认硬盘 − 默认维保（NO WARRANTY UPGRADE 的差价）− 默认 CPU。",
        "   默认电源、风扇、Riser、默认网卡、iDRAC 基础许可、默认 PERC、电源线都留在底座里。",
        "7. Dell 页面只给 CPU 差价，不给默认 CPU 的价。默认 CPU 价 = 斜率 b × 默认 CPU 官网价，b 是页面上能对上官网价的 CPU 差价对官网价差的过原点拟合；"
        "对点少于 3 个时直接扣官网价。官网价来自库内 CPU 部件（英特尔 / AMD 建议价）和 cpu_list_price.json 补采。",
        "8. 通用件（CPU、内存、硬盘、RAID 卡、网卡选件、GPU）不用 Dell 价，Dell 单价只作参考证据。核心件只有底座。",
        "9. 停产型号（15G 及更早）不在售时不采价，按在售同系列价 × 代际系数，系数待负责人定（见说明）。",
    ]
    for i, t in enumerate(lines, start=1):
        ws.cell(i, 1, t).font = FONT_H if i == 1 else FONT
        ws.cell(i, 1).alignment = WRAP
    ws.column_dimensions["A"].width = 150

    pages_ws = wb.create_sheet("配置页")
    heads = ["型号", "站点", "订单码", "订单码类型", "页面标题", "起价", "币种", "选项数", "默认 CPU", "CPU 颗数",
             "默认内存/硬盘合计", "默认维保", "默认维保项", "Dell CPU 单价（推算）", "CPU 推算方法", "底座（原币）", "底座（元，不含税）",
             "底座（直接扣官网价，元）", "是否采用", "问题", "链接"]
    for c, h in enumerate(heads, 1):
        pages_ws.cell(1, c, h)
    for r, d in enumerate(sorted(data["pages"], key=lambda x: (x["model"], x["site"], x["order_code"] or "")), start=2):
        used = bases.get(d["model"]) is d
        vals = [d["model"], d["site"], d["order_code"], d["code_type"], d["title"], d["start"], d["currency"],
                len(d["page"]["options"]), d["cpu_default"], d["n_cpu"], round(d["qty_sum"], 2), d["service"],
                d["service_label"], d.get("cpu_dell_usd") and round(d["cpu_dell_usd"], 2), d["cpu_method"],
                d["base"] and round(d["base"], 2), d.get("base_cny_ex_tax") and round(d["base_cny_ex_tax"], 2),
                d.get("base_rcp_cny_ex_tax") and round(d["base_rcp_cny_ex_tax"], 2), "采用" if used else "",
                "；".join(d["problems"]), d["url"]]
        for c, v in enumerate(vals, 1):
            pages_ws.cell(r, c, v)
    style_header(pages_ws, len(heads))
    for c, w in enumerate([10, 7, 26, 9, 40, 12, 6, 7, 40, 6, 12, 10, 30, 12, 40, 12, 14, 14, 8, 50, 60], 1):
        pages_ws.column_dimensions[get_column_letter(c)].width = w

    ev = wb.create_sheet("证据")
    cols = ["domain", "pn", "price_kind", "source_type", "site", "order_code", "url", "title", "raw_price", "currency",
            "tax_included", "fx_rate", "price_cny_ex_tax", "derivation", "collected_at", "confidence", "note",
            "型号", "选项组", "选项", "选择类型", "标配数量"]
    for c, h in enumerate(cols, 1):
        ev.cell(1, c, h)
    for r, row in enumerate(rows, start=2):
        vals = ["主机", row["pn"], row["price_kind"], row["source_type"], row["site"], row["order_code"], row["url"],
                row["title"], row["raw_price"], row["currency"], row["tax_included"], row["fx_rate"],
                None if row["price_cny_ex_tax"] is None else round(row["price_cny_ex_tax"], 2), row["derivation"],
                COLLECTED.isoformat(), row["confidence"], row["note"], row["model"], row["group"], row["label"],
                row["select_type"], row["default_qty"]]
        for c, v in enumerate(vals, 1):
            ev.cell(r, c, v)
    style_header(ev, len(cols))
    for c, w in enumerate([6, 50, 8, 10, 7, 24, 40, 40, 12, 6, 6, 8, 14, 60, 11, 6, 60, 10, 24, 50, 8, 8], 1):
        ev.column_dimensions[get_column_letter(c)].width = w

    sug = wb.create_sheet("部件建议价")
    heads = ["参数 / 部件", "形态", "参与型号与 Dell 底座（元，不含税，已扣模板 RAID）", "中位", "建议值（÷ 戴尔系数）", "现值", "变化率", "依据"]
    for c, h in enumerate(heads, 1):
        sug.cell(1, c, h)
    cur = data["current_params"]
    form_param = {"2U2S": "B_2U", "1U1SE": "B_E", "4U4S": "B_4S", "GPU": "B_GPU"}
    r = 2
    for form, vals in sorted(anc["groups"].items()):
        pname = form_param.get(form)
        sug.cell(r, 1, pname or f"（{form}，只作形态系数校核）")
        sug.cell(r, 2, form)
        sug.cell(r, 3, "；".join(f"{m} {v:,.0f}" for m, v in vals))
        sug.cell(r, 4, round(anc["median"][form], 2))
        if pname and pname in anc["params"]:
            sug.cell(r, 5, round(anc["params"][pname][0], 2))
            sug.cell(r, 6, cur.get(pname))
            sug.cell(r, 7, f"=IF(F{r}=0,\"\",E{r}/F{r}-1)")
            sug.cell(r, 7).number_format = "0.00%"
            sug.cell(r, 8, anc["params"][pname][1])
        r += 1
    r += 1
    sug.cell(r, 1, "形态系数（Dell 底座之比，只作校核，不写）")
    sug.cell(r, 1).font = Font(name="Arial", size=10, bold=True)
    r += 1
    for k, v in anc["implied_k"].items():
        sug.cell(r, 1, k)
        sug.cell(r, 4, round(v, 4))
        sug.cell(r, 6, cur.get(k.split("(")[0]))
        sug.cell(r, 8, "Dell 同代在售型号底座之比")
        r += 1
    r += 1
    sug.cell(r, 1, "通用件 Dell 单价（只作参考，不写价）")
    sug.cell(r, 1).font = Font(name="Arial", size=10, bold=True)
    r += 1
    for row in rows:
        if row["select_type"] == "数量" and row["site"] == "en-us" and row["group"] in ("Memory", "Storage") \
                and row["raw_price"] and row["price_kind"] == "新品":
            sug.cell(r, 1, row["label"])
            sug.cell(r, 2, row["group"])
            sug.cell(r, 3, f"{row['model']} {row['order_code']}")
            sug.cell(r, 4, row["raw_price"])
            sug.cell(r, 5, round(row["price_cny_ex_tax"], 2))
            sug.cell(r, 8, "美元单价 / 折不含税人民币")
            r += 1
    style_header(sug, len(heads))
    for c, w in enumerate([46, 12, 70, 14, 16, 12, 10, 60], 1):
        sug.column_dimensions[get_column_letter(c)].width = w
    EVIDENCE_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(EVIDENCE_XLSX)


# ---------------- 入库 ----------------

def pg_dump(path: Path) -> None:
    url = engine.url
    env = dict(os.environ, PGPASSWORD=url.password or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["pg_dump", "-h", url.host or "localhost", "-p", str(url.port or 5432), "-U", url.username,
           "-Fc", "-f", str(path), url.database]
    subprocess.run(cmd, check=True, env=env)


def import_evidence(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    db = SessionLocal()
    try:
        existing = {
            (e.pn, e.site, e.order_code, e.raw_price, e.collected_at)
            for e in db.query(PartPriceEvidence).filter(PartPriceEvidence.domain == "主机").all()
        }
        part_before = {p.pn: (p.price_value, p.price_formula, p.spare_value, p.spare_formula)
                       for p in db.query(ServerPricingPart).all()}
        param_before = {p.name: (p.value, p.formula) for p in db.query(ServerPricingParam).all()}
        inserted = skipped = 0
        for row in rows:
            key = (row["pn"], row["site"], row["order_code"], row["raw_price"], COLLECTED)
            if key in existing:
                skipped += 1
                continue
            db.add(PartPriceEvidence(
                domain="主机", pn=row["pn"], price_kind=row["price_kind"], source_type=row["source_type"],
                site=row["site"], order_code=row["order_code"], url=row["url"], title=row["title"],
                raw_price=row["raw_price"], currency=row["currency"], tax_included=row["tax_included"],
                fx_rate=row["fx_rate"], price_cny_ex_tax=row["price_cny_ex_tax"], derivation=row["derivation"],
                collected_at=COLLECTED, confidence=row["confidence"], note=row["note"],
            ))
            existing.add(key)
            inserted += 1
        db.flush()
        if {p.pn: (p.price_value, p.price_formula, p.spare_value, p.spare_formula)
                for p in db.query(ServerPricingPart).all()} != part_before:
            raise RuntimeError("部件价格被改动，回滚")
        if {p.name: (p.value, p.formula) for p in db.query(ServerPricingParam).all()} != param_before:
            raise RuntimeError("推算参数被改动，回滚")
        db.commit()
        return {"inserted": inserted, "skipped": skipped}
    finally:
        db.close()


# ---------------- 试算 ----------------

def load_ctx(db, overrides: Optional[Dict[str, float]] = None) -> PricingContext:
    params = db.query(ServerPricingParam).order_by(ServerPricingParam.sort_order).all()
    if overrides:
        copied = []
        for p in params:
            if p.name in overrides:
                q = SimpleNamespace(**{c.name: getattr(p, c.name) for c in p.__table__.columns})
                q.value, q.formula = overrides[p.name], None
                copied.append(q)
            else:
                copied.append(p)
        params = copied
    return PricingContext(
        params=params,
        parts=db.query(ServerPricingPart).order_by(ServerPricingPart.sort_order).all(),
        cpu_maps=db.query(ServerPricingCpuMap).order_by(ServerPricingCpuMap.sort_order).all(),
        templates=db.query(ServerPricingTemplate).order_by(ServerPricingTemplate.sort_order).all(),
        boms=db.query(ServerPricingBom).order_by(ServerPricingBom.sort_order).all(),
        brands=db.query(ServerPricingBrand).order_by(ServerPricingBrand.sort_order).all(),
        adjustments=db.query(ServerDeviceAdjustment).order_by(ServerDeviceAdjustment.id).all(),
    )


def compute_all(ctx, devices) -> Dict[int, Dict[str, Any]]:
    out = {}
    for d in devices:
        r = ctx.compute_device(d)
        out[d.id] = {"std": r.get("corrected_price"), "full": r.get("full_price"), "base": r.get("base_price"),
                     "status": r.get("price_status"), "k": r.get("brand_coefficient")}
    return out


def write_report(devices, old, scen, anc, current, data, bases) -> Dict[str, Any]:
    wb = Workbook()
    ws = wb.active
    ws.title = "口径"
    main = scen["主方案"]
    lines = [
        "Dell 服务器价格基准 全库新旧价试算（2026-12-11，只出表，不写库）",
        "",
        "1. 只有底座（机箱 + 主板）用 Dell 价；CPU、内存、硬盘、RAID 卡、GPU 等通用件保留库内现价。",
        "2. 模板底座是跨品牌共用的推算参数（B_2U × 形态系数），品牌系数只乘在底座和国内价 CPU 上。"
        f"参数写成 Dell 底座 / 戴尔系数 {anc['dell_coef']}，戴尔设备乘回去等于 Dell 价；其他品牌 = Dell 底座 × 本品牌系数 / {anc['dell_coef']}。",
        f"3. Dell 底座取美国站标准订单码，折不含税人民币（6.6706），再扣模板 RAID 730-8i 现价 {anc['raid_ex']:,.0f} 元（÷1.13），"
        "因为 Dell 默认 PERC 含在底座里，而模板对盘位 ≥ 8 的机器单列 RAID 卡。",
        "4. 主方案只改锚定参数：" + "；".join(f"{k} {current.get(k)} → {v[0]:,.0f}（{v[1]}）" for k, v in anc["params"].items()) + "。",
        "   形态系数 K_1U / K_1S / K_TWR / K_4S2U 等保持现值，Dell 型号之比只在「方案二」页做敏感性。",
        "5. 所有代际（D2~D5 模板）共用同一 B_2U，主方案不加代际系数；停产型号按代际系数推算需要新字段，待负责人定。",
        "6. 新价不含税（D-069），库内 CPU、内存、硬盘现价是含 13% 增值税的成交价口径，两种口径混在一台机器里，见说明里的待定问题。",
        "7. 现价、新价都是引擎修正后整机价（corrected_price）与满配价（full_price）。只统计两边都有价的设备。",
    ]
    for i, t in enumerate(lines, 1):
        ws.cell(i, 1, t).font = FONT_H if i == 1 else FONT
        ws.cell(i, 1).alignment = WRAP
    ws.column_dimensions["A"].width = 150

    mws = wb.create_sheet("型号")
    heads = ["id", "标准号", "厂商", "系列", "型号", "家族", "模板", "代际", "品牌系数", "底座现价", "底座新价",
             "标配现价", "标配新价", "标配变化率", "满配现价", "满配新价", "满配变化率", "标配价差"]
    for c, h in enumerate(heads, 1):
        mws.cell(1, c, h)
    ordered = sorted(devices, key=lambda d: d.id)
    for r, d in enumerate(ordered, 2):
        o, n = old[d.id], main[d.id]
        vals = [d.id, d.standard_id, d.manufacturer, d.series, d.model, d.machine_class, d.template_id, d.generation,
                o["k"], o["base"], n["base"], o["std"], n["std"], None, o["full"], n["full"], None, None]
        for c, v in enumerate(vals, 1):
            mws.cell(r, c, v)
        mws.cell(r, 14, f'=IF(OR(L{r}="",L{r}=0,M{r}=""),"",(M{r}-L{r})/L{r})')
        mws.cell(r, 17, f'=IF(OR(O{r}="",O{r}=0,P{r}=""),"",(P{r}-O{r})/O{r})')
        mws.cell(r, 18, f'=IF(OR(L{r}="",M{r}=""),"",M{r}-L{r})')
        for c in (10, 11, 12, 13, 15, 16, 18):
            mws.cell(r, c).number_format = "#,##0"
        for c in (14, 17):
            mws.cell(r, c).number_format = "0.00%"
    style_header(mws, len(heads))
    for c, w in enumerate([7, 16, 26, 20, 28, 16, 16, 8, 8, 11, 11, 12, 12, 10, 12, 12, 10, 12], 1):
        mws.column_dimensions[get_column_letter(c)].width = w

    def agg(key_fn, scen_res):
        g = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
        for d in devices:
            o, n = old[d.id], scen_res[d.id]
            if o["std"] is None or n["std"] is None:
                continue
            row = g[key_fn(d) or "（空）"]
            row[0] += 1
            row[1] += o["std"]
            row[2] += n["std"]
            row[3] += o["full"] or 0
            row[4] += n["full"] or 0
        return g

    def summary(title, key_fn, scen_res):
        s = wb.create_sheet(title)
        heads = ["分组", "台数", "标配现价合计", "标配新价合计", "标配变化额", "标配变化率", "满配现价合计", "满配新价合计", "满配变化额", "满配变化率"]
        for c, h in enumerate(heads, 1):
            s.cell(1, c, h)
        g = agg(key_fn, scen_res)
        items = sorted(g.items(), key=lambda kv: -abs(kv[1][2] - kv[1][1]))
        for r, (k, v) in enumerate(items, 2):
            vals = [k, v[0], v[1], v[2], v[2] - v[1], (v[2] - v[1]) / v[1] if v[1] else None,
                    v[3], v[4], v[4] - v[3], (v[4] - v[3]) / v[3] if v[3] else None]
            for c, x in enumerate(vals, 1):
                s.cell(r, c, x)
            for c in (3, 4, 5, 7, 8, 9):
                s.cell(r, c).number_format = "#,##0"
            for c in (6, 10):
                s.cell(r, c).number_format = "0.00%"
        t = len(items) + 2
        tot = [sum(v[i] for v in g.values()) for i in range(5)]
        vals = ["合计", tot[0], tot[1], tot[2], tot[2] - tot[1], (tot[2] - tot[1]) / tot[1] if tot[1] else None,
                tot[3], tot[4], tot[4] - tot[3], (tot[4] - tot[3]) / tot[3] if tot[3] else None]
        for c, x in enumerate(vals, 1):
            s.cell(t, c, x)
            s.cell(t, c).font = Font(name="Arial", size=10, bold=True)
        for c in (3, 4, 5, 7, 8, 9):
            s.cell(t, c).number_format = "#,##0"
        for c in (6, 10):
            s.cell(t, c).number_format = "0.00%"
        style_header(s, len(heads))
        s.column_dimensions["A"].width = 34
        for c in range(2, 11):
            s.column_dimensions[get_column_letter(c)].width = 16
        return g, tot

    fam, tot = summary("家族汇总", lambda d: d.machine_class, main)
    brand, _ = summary("品牌汇总", lambda d: d.manufacturer, main)
    tpl, _ = summary("模板汇总", lambda d: d.template_id, main)

    top = wb.create_sheet("变化额前20")
    heads = ["名次", "id", "厂商", "型号", "家族", "模板", "标配现价", "标配新价", "标配价差", "变化率"]
    for c, h in enumerate(heads, 1):
        top.cell(1, c, h)
    ranked = []
    for d in devices:
        o, n = old[d.id]["std"], main[d.id]["std"]
        if o is None or n is None:
            continue
        ranked.append((abs(n - o), d, o, n))
    ranked.sort(key=lambda x: (-x[0], x[1].id))
    top20 = []
    for i, (_a, d, o, n) in enumerate(ranked[:20], 2):
        vals = [i - 1, d.id, d.manufacturer, d.model, d.machine_class, d.template_id, o, n, n - o, (n - o) / o if o else None]
        top20.append(vals)
        for c, x in enumerate(vals, 1):
            top.cell(i, c, x)
        for c in (7, 8, 9):
            top.cell(i, c).number_format = "#,##0"
        top.cell(i, 10).number_format = "0.00%"
    style_header(top, len(heads))
    for c, w in enumerate([6, 7, 26, 30, 16, 16, 12, 12, 12, 10], 1):
        top.column_dimensions[get_column_letter(c)].width = w

    s2 = wb.create_sheet("方案二")
    s2.cell(1, 1, "方案二：锚定参数同主方案，形态系数也改成 Dell 型号底座之比（敏感性，不建议直接用）")
    s2.cell(1, 1).font = FONT_H
    s2.cell(2, 1, "改动：" + "；".join(f"{k} {current.get(k)} → {v:,.4f}" for k, v in scen.get("_k2", {}).items()))
    g2 = agg(lambda d: d.machine_class, scen["方案二"])
    t2 = [sum(v[i] for v in g2.values()) for i in range(5)]
    s2.cell(4, 1, "合计台数")
    s2.cell(4, 2, t2[0])
    s2.cell(5, 1, "标配现价合计")
    s2.cell(5, 2, t2[1])
    s2.cell(6, 1, "标配新价合计")
    s2.cell(6, 2, t2[2])
    s2.cell(7, 1, "标配变化率")
    s2.cell(7, 2, (t2[2] - t2[1]) / t2[1] if t2[1] else None)
    s2.cell(7, 2).number_format = "0.00%"
    for r in (5, 6):
        s2.cell(r, 2).number_format = "#,##0"
    s2.column_dimensions["A"].width = 40
    s2.column_dimensions["B"].width = 18

    dell = wb.create_sheet("Dell型号对照")
    heads = ["型号", "库内模板", "库内底座现价", "库内标配现价", "库内标配新价", "Dell 页起价（元，不含税）", "Dell 底座（元，不含税）", "订单码"]
    for c, h in enumerate(heads, 1):
        dell.cell(1, c, h)
    r = 2
    for d in sorted(devices, key=lambda x: x.model or ""):
        if d.manufacturer != DELL:
            continue
        key = (d.model or "").replace("PowerEdge", "").strip().upper()
        b = bases.get(key)
        if b is None:
            continue
        vals = [d.model, d.template_id, old[d.id]["base"], old[d.id]["std"], main[d.id]["std"],
                b["start"] * FX, b["base_cny_ex_tax"], b["order_code"]]
        for c, x in enumerate(vals, 1):
            dell.cell(r, c, x)
        for c in (3, 4, 5, 6, 7):
            dell.cell(r, c).number_format = "#,##0"
        r += 1
    style_header(dell, len(heads))
    for c, w in enumerate([24, 16, 14, 14, 14, 18, 18, 26], 1):
        dell.column_dimensions[get_column_letter(c)].width = w

    for sheet in wb.worksheets:
        sheet.sheet_view.showGridLines = False
    REPORT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(REPORT_XLSX)
    changed = sum(1 for d in devices if old[d.id]["std"] != main[d.id]["std"] or old[d.id]["full"] != main[d.id]["full"])
    return {"total": tot, "changed": changed, "family": fam, "brand": brand, "top20": top20,
            "priced": tot[0], "devices": len(devices), "scen2": t2}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", action="store_true")
    ap.add_argument("--import", dest="do_import", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    data = collect()
    db = SessionLocal()
    try:
        current = {p.name: (p.value if not p.formula else p.formula) for p in db.query(ServerPricingParam).all() if p.name}
        dell_coef = float(db.query(ServerPricingBrand).filter(ServerPricingBrand.manufacturer == DELL).one().coefficient)
        ctx0 = load_ctx(db)
        raid_ex = (ctx0.part_price(RAID_PN) or 0) / VAT
        data["current_params"] = current
        bases = chosen_bases(data["pages"])
        for d in bases.values():
            sel = [o for o in d["page"]["options"] if o["selected"]]
            d["has_perc"] = any("PERC" in (o["label"] or "") and "No PERC" not in (o["label"] or "") for o in sel)
        anc = anchors(bases, raid_ex, dell_coef)
        rows = evidence_rows(data["pages"], bases, data["rcp_src"])
        summary = {"pages": len(data["pages"]), "bases": {m: round(d["base_cny_ex_tax"]) for m, d in bases.items()},
                   "anchors": {k: round(v[0]) for k, v in anc["params"].items()},
                   "implied_k": {k: round(v, 4) for k, v in anc["implied_k"].items()},
                   "evidence_rows": len(rows)}
        if args.evidence:
            write_evidence_xlsx(data, bases, anc, rows)
            summary["evidence_xlsx"] = str(EVIDENCE_XLSX)
        if args.do_import:
            dump = DUMP_DIR / f"device_inventory_ai_quote_test_{datetime.now():%Y%m%d_%H%M%S}.dump"
            pg_dump(dump)
            summary["dump"] = str(dump)
            summary["import"] = import_evidence(rows)
        if args.report:
            devices = db.query(ServerDevice).order_by(ServerDevice.id).all()
            old = compute_all(ctx0, devices)
            over = {k: v[0] for k, v in anc["params"].items()}
            main_res = compute_all(load_ctx(db, over), devices)
            k2 = {k: v for k, v in anc["implied_k"].items() if k in ("K_1U", "K_1S", "K_TWR", "K_4S2U")}
            s2 = compute_all(load_ctx(db, {**over, **k2}), devices)
            rep = write_report(devices, old, {"主方案": main_res, "方案二": s2, "_k2": k2}, anc, current, data, bases)
            db.rollback()
            summary["report"] = {
                "xlsx": str(REPORT_XLSX), "devices": rep["devices"], "priced": rep["priced"], "changed": rep["changed"],
                "old_std": round(rep["total"][1]), "new_std": round(rep["total"][2]),
                "old_full": round(rep["total"][3]), "new_full": round(rep["total"][4]),
                "scen2_new_std": round(rep["scen2"][2]),
                "family": {k: [v[0], round(v[1]), round(v[2])] for k, v in sorted(rep["family"].items(), key=lambda kv: -abs(kv[1][2] - kv[1][1]))[:12]},
                "brand": {k: [v[0], round(v[1]), round(v[2])] for k, v in sorted(rep["brand"].items(), key=lambda kv: -abs(kv[1][2] - kv[1][1]))[:12]},
                "top20": [[x[2], x[3], round(x[6]), round(x[7])] for x in rep["top20"]],
            }
        print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
    finally:
        db.close()


if __name__ == "__main__":
    main()

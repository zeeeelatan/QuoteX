"""Dell 价格基准方案 B + 含税口径：全库新旧价试算预览（只出表，不写库）。

主机：在内存里建 DELL-BASE-* 底座部件（含税 = 不含税 × 1.13，有默认 PERC 时扣模板 RAID），
并用型号调整「替换底座」试算；不写 server_pricing_part / server_device_adjustment。

存储：在内存里把已写库的 9 个 Dell 价部件改成含税（× 1.13），重算全库；不写库。

  cd backend && python -m scripts.dell_tax_inclusive_preview_20261211
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "dell_server_pdp"))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.pricing_catalog import PartPriceEvidence  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerDeviceAdjustment, ServerPricingBom, ServerPricingBrand,
    ServerPricingCpuMap, ServerPricingParam, ServerPricingPart, ServerPricingTemplate,
)
from app.models.storage_pricing import StorageDevice  # noqa: E402
from app.server_pricing.engine import BASE_LINE, PricingContext  # noqa: E402
from app.storage_pricing.engine import load_storage_context  # noqa: E402

from dell_server_price_basis_20261211 import (  # noqa: E402
    DELL, RAID_PN, VAT, chosen_bases, collect,
)

TODAY = date.today().strftime("%Y%m%d")
OUT = ROOT / "outputs" / f"Dell价格基准_主机与存储含税_全库新旧价差异_{TODAY}.xlsx"
STORAGE_DELL_PNS = (
    "STO-CTL-MOD-HYB-E", "STO-CTL-MOD-HYB-E-S3", "STO-CTL-MOD-HYB-E-S2", "STO-CTL-MOD-HYB-E-G2",
    "STO-FRM-HYB-E", "STO-FRM-HYB-E-S3", "STO-FRM-HYB-E-S2", "403-BCPD", "DELL-FRM-ME5012",
)
DELL_STORAGE_COEF = 1.15
# 存储默认配置器：裸型号落地订单码（PowerVault 上是 promo_/na_promo_，不是数字目录码）
STO_CFG_ORDER = "promo_me5212_1"
STO_CFG_FX = 6.6706  # 与 2026-12-11 证据同一天 Frankfurter
# 停产代规格件相对在售档的库内公式比
STO_FACTORS = {
    "STO-CTL-MOD-HYB-E": 1.0,
    "STO-CTL-MOD-HYB-E-S3": 1.0,
    "403-BCPD": 1.0,
    "STO-CTL-MOD-HYB-E-S2": 1.0 / 1.5,
    "STO-CTL-MOD-HYB-E-G2": 1.3 / 1.5,
    "STO-FRM-HYB-E": 1.0,
    "STO-FRM-HYB-E-S3": 1.0,
    "DELL-FRM-ME5012": 1.0,
    "STO-FRM-HYB-E-S2": 1.0 / 1.1,
}
STO_CTL_PNS = {
    "STO-CTL-MOD-HYB-E", "STO-CTL-MOD-HYB-E-S3", "STO-CTL-MOD-HYB-E-S2", "STO-CTL-MOD-HYB-E-G2", "403-BCPD",
}
FONT = Font(name="Arial", size=10)
FONT_H = Font(name="Arial", size=12, bold=True)
FILL_H = PatternFill("solid", fgColor="DDE6F0")
WRAP = Alignment(wrap_text=True, vertical="top")


def style_header(ws, ncol: int) -> None:
    for c in range(1, ncol + 1):
        cell = ws.cell(1, c)
        cell.font = Font(name="Arial", size=10, bold=True)
        cell.fill = FILL_H
        cell.alignment = WRAP
    ws.freeze_panes = "A2"


def clone_row(obj, **overrides):
    data = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    data.update(overrides)
    return SimpleNamespace(**data)


def platform_key(model: Optional[str]) -> str:
    return (model or "").replace("PowerEdge", "").strip().upper()


def base_pn(platform: str) -> str:
    return f"DELL-BASE-{platform.upper()}"


def load_server_ctx(db, extra_parts=(), extra_adjs=()) -> PricingContext:
    parts = [clone_row(p) for p in db.query(ServerPricingPart).order_by(ServerPricingPart.sort_order).all()]
    parts.extend(extra_parts)
    adjs = list(db.query(ServerDeviceAdjustment).order_by(ServerDeviceAdjustment.id).all())
    adjs.extend(extra_adjs)
    return PricingContext(
        params=db.query(ServerPricingParam).order_by(ServerPricingParam.sort_order).all(),
        parts=parts,
        cpu_maps=db.query(ServerPricingCpuMap).order_by(ServerPricingCpuMap.sort_order).all(),
        templates=db.query(ServerPricingTemplate).order_by(ServerPricingTemplate.sort_order).all(),
        boms=db.query(ServerPricingBom).order_by(ServerPricingBom.sort_order).all(),
        brands=db.query(ServerPricingBrand).order_by(ServerPricingBrand.sort_order).all(),
        adjustments=adjs,
    )


def compute_server(ctx, devices) -> Dict[int, Dict[str, Any]]:
    out = {}
    for d in devices:
        r = ctx.compute_device(d)
        out[d.id] = {
            "std": r.get("corrected_price"), "full": r.get("full_price"), "base": r.get("base_price"),
            "status": r.get("price_status"), "k": r.get("brand_coefficient"),
            "base_k": r.get("base_brand_coefficient"), "base_pn": r.get("base_pn"),
        }
    return out


def compute_storage(ctx, devices) -> Dict[int, Dict[str, Any]]:
    out = {}
    for d in devices:
        r = ctx.compute_device(d)
        std = r.get("standard_price")
        if std is None:
            std = r.get("standard_exact")
        full = r.get("full_price")
        if full is None:
            full = r.get("full_exact")
        out[d.id] = {"std": std, "full": full, "status": r.get("price_status")}
    return out


def _note_has(note: Optional[str], *tokens: str) -> bool:
    text = note or ""
    return all(t in text for t in tokens)


def derive_storage_configurator(db) -> Dict[str, Any]:
    """从 ME5212 默认配置器（promo_me5212_1）证据按 D-069 拆法推控制器与机框。

    实看：裸型号 /spd/powervault-me5212 → promo_me5212_1；ME5012 裸链当日跳首页，无默认配置器。
    数字目录码 pv_me5012_15246_vp 只作参考，不再作新品锚。
    """
    rows = (
        db.query(PartPriceEvidence)
        .filter(PartPriceEvidence.domain == "存储", PartPriceEvidence.order_code == STO_CFG_ORDER)
        .all()
    )
    by_pn = {r.pn: r for r in rows}

    def raw(pn: str) -> float:
        return float(by_pn[pn].raw_price or 0)

    start = raw("ME5212 默认配置整机 / 210-BPQN")
    # 默认数量件（Dell Price 行合计）：挡片×10、8TB×2、10G DAC×2、电源线包
    qty = 10 * raw("ME5212 / Storage / Hard Drive Filler 3.5in, Single Blank")
    qty += 2 * raw("ME5212 / Storage / 8TB Hard Drive SAS ISE 12Gbps 7.2K 512e 3.5in Hot-Plug, AG Drive")
    dac = next(
        r for r in rows
        if r.pn.startswith("ME5212 / 10G/SFP+ iSCSI Optics") and _note_has(r.note, "默认选中", "数量 2")
    )
    qty += 2 * float(dac.raw_price or 0)
    cord = next(r for r in rows if r.pn.startswith("ME5212 / Power Cords / C13 to NEMA 5-15") and "默认选中" in (r.note or ""))
    qty += float(cord.raw_price or 0)

    sas_single = raw("ME5212 / Controller Cards / 12Gb SAS 4 Port Single Controller, ME52xx 2U")
    sas_dual = raw("ME5212 / Controller Cards / 12Gb SAS 8 Port Dual Controller, ME52xx 2U")
    ctl_sas = sas_dual - sas_single  # 同接口单双控差价 = 一个控制器
    iscsi_single = raw("ME5212 / Controller Cards / 25Gb iSCSI 4 Port Single Controller, ME52xx 2U")
    iscsi_dual = raw("ME5212 / Controller Cards / 25Gb iSCSI 8 Port Dual Controller, ME52xx 2U")
    dual_default = 2 * (iscsi_dual - iscsi_single)  # 默认双控绝对值
    prosupport = abs(raw("ME5212 / Extended Services / NO WARRANTY UPGRADE SELECTED, 36 Month(s)"))
    bezel = abs(raw("ME5212 / Bezel / No Bezel"))
    chassis = start - qty - dual_default - prosupport - bezel

    ctl_ex = ctl_sas * STO_CFG_FX
    frm_ex = chassis * STO_CFG_FX
    derivation = (
        f"ME5212 默认配置器 {STO_CFG_ORDER}：起价 {start:,.2f} − 数量件 {qty:,.2f} "
        f"− 默认 25Gb 双控 {dual_default:,.2f} − 无维保升级 {prosupport:,.2f} − 挡板 {bezel:,.2f} "
        f"= 机框 {chassis:,.2f} 美元；12Gb SAS 单控 = 双控差 − 单控差 = {ctl_sas:,.2f} 美元；"
        f"× FX {STO_CFG_FX} 为不含税人民币。ME5012 裸链已失效，在售 2U12 锚点改 ME5212。"
    )
    return {
        "order_code": STO_CFG_ORDER, "start": start, "qty": qty, "ctl_usd": ctl_sas,
        "dual_default_usd": dual_default, "prosupport": prosupport, "bezel": bezel,
        "chassis_usd": chassis, "ctl_ex": ctl_ex, "frm_ex": frm_ex, "fx": STO_CFG_FX,
        "derivation": derivation,
        "gen_coef": round((2 * ctl_ex / 1.5 + frm_ex / 1.1) / (2 * ctl_ex + frm_ex), 4),
    }


def agg_rows(devices, old, new, key_fn):
    g = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
    for d in devices:
        o, n = old[d.id], new[d.id]
        if o["std"] is None or n["std"] is None:
            continue
        row = g[key_fn(d) or "（空）"]
        row[0] += 1
        row[1] += float(o["std"])
        row[2] += float(n["std"])
        row[3] += float(o["full"] or 0)
        row[4] += float(n["full"] or 0)
    return g


def write_domain_sheets(wb, prefix, devices, old, new, extra_note_lines=()):
    ws = wb.create_sheet(f"{prefix}口径")
    for i, t in enumerate(extra_note_lines, 1):
        ws.cell(i, 1, t).font = FONT_H if i == 1 else FONT
        ws.cell(i, 1).alignment = WRAP
    ws.column_dimensions["A"].width = 140

    mws = wb.create_sheet(f"{prefix}型号")
    heads = ["id", "标准号", "厂商", "系列", "型号", "家族", "模板",
             "标配现价", "标配新价", "标配变化率", "满配现价", "满配新价", "满配变化率", "标配价差"]
    for c, h in enumerate(heads, 1):
        mws.cell(1, c, h)
    for r, d in enumerate(sorted(devices, key=lambda x: x.id), 2):
        o, n = old[d.id], new[d.id]
        fam = getattr(d, "machine_class", None) or getattr(d, "category_3", None)
        vals = [d.id, d.standard_id, d.manufacturer, getattr(d, "series", None), d.model, fam,
                d.template_id, o["std"], n["std"], None, o["full"], n["full"], None, None]
        for c, v in enumerate(vals, 1):
            mws.cell(r, c, v)
        mws.cell(r, 10, f'=IF(OR(H{r}="",H{r}=0,I{r}=""),"",(I{r}-H{r})/H{r})')
        mws.cell(r, 13, f'=IF(OR(K{r}="",K{r}=0,L{r}=""),"",(L{r}-K{r})/K{r})')
        mws.cell(r, 14, f'=IF(OR(H{r}="",I{r}=""),"",I{r}-H{r})')
        for c in (8, 9, 11, 12, 14):
            mws.cell(r, c).number_format = "#,##0"
        for c in (10, 13):
            mws.cell(r, c).number_format = "0.00%"
    style_header(mws, len(heads))

    def summary(title, key_fn):
        s = wb.create_sheet(title)
        heads2 = ["分组", "台数", "标配现价合计", "标配新价合计", "标配变化额", "标配变化率",
                  "满配现价合计", "满配新价合计", "满配变化额", "满配变化率"]
        for c, h in enumerate(heads2, 1):
            s.cell(1, c, h)
        g = agg_rows(devices, old, new, key_fn)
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
        style_header(s, len(heads2))
        return g, tot

    fam, tot = summary(
        f"{prefix}家族汇总",
        lambda d: getattr(d, "machine_class", None) or getattr(d, "category_3", None),
    )
    brand, _ = summary(f"{prefix}品牌汇总", lambda d: d.manufacturer)

    top = wb.create_sheet(f"{prefix}变化额前20")
    heads3 = ["名次", "id", "厂商", "型号", "家族", "模板", "标配现价", "标配新价", "标配价差", "变化率"]
    for c, h in enumerate(heads3, 1):
        top.cell(1, c, h)
    ranked = []
    for d in devices:
        o, n = old[d.id]["std"], new[d.id]["std"]
        if o is None or n is None:
            continue
        ranked.append((abs(float(n) - float(o)), d, float(o), float(n)))
    ranked.sort(key=lambda x: (-x[0], x[1].id))
    top20 = []
    for i, (_a, d, o, n) in enumerate(ranked[:20], 1):
        famv = getattr(d, "machine_class", None) or getattr(d, "category_3", None)
        vals = [i, d.id, d.manufacturer, d.model, famv, d.template_id, o, n, n - o, (n - o) / o if o else None]
        top20.append(vals)
        for c, x in enumerate(vals, 1):
            top.cell(i + 1, c, x)
        for c in (7, 8, 9):
            top.cell(i + 1, c).number_format = "#,##0"
        top.cell(i + 1, 10).number_format = "0.00%"
    style_header(top, len(heads3))
    return {
        "total": tot, "family": fam, "brand": brand, "top20": top20,
        "priced": tot[0],
        "changed": sum(1 for d in devices if old[d.id]["std"] != new[d.id]["std"]),
    }


def main() -> None:
    db = SessionLocal()
    try:
        data = collect()
        bases = chosen_bases(data["pages"])
        for d in bases.values():
            sel = [o for o in d["page"]["options"] if o["selected"]]
            d["has_perc"] = any(
                "PERC" in (o["label"] or "") and "No PERC" not in (o["label"] or "") for o in sel
            )

        ctx0 = load_server_ctx(db)
        raid = ctx0.part_price(RAID_PN) or 0.0
        evidence = {
            e.pn: e for e in db.query(PartPriceEvidence).filter(
                PartPriceEvidence.domain == "主机",
                PartPriceEvidence.pn.like("%底座（机箱+主板）"),
                PartPriceEvidence.price_kind == "新品",
            ).all()
        }

        plans: Dict[str, Dict[str, Any]] = {}
        base_parts: List[SimpleNamespace] = []
        for platform, d in sorted(bases.items()):
            pn = base_pn(platform)
            ex = float(d["base_cny_ex_tax"])
            tax = round(ex * VAT, 2)
            deduct = raid if d.get("has_perc") else 0.0
            price = round(tax - deduct, 2)
            ev = evidence.get(f"{platform} 底座（机箱+主板）")
            derivation = (
                f"美国站 _tm_ 配置器拆底座 {ex:,.2f} 元（不含税）× {VAT} = {tax:,.2f} 元（含税）"
                + (f"；扣模板 RAID {RAID_PN} 含税价 {deduct:,.2f}" if deduct else "")
                + "。Dell 独有底座乘品牌系数 1。"
            )
            base_parts.append(SimpleNamespace(
                id=None, sort_order=9000 + len(base_parts), pn=pn, alias=platform, part_class="底座",
                part_subclass="Dell独有", exclusion_flag=None,
                description=f"PowerEdge {platform} 底座（机箱+主板）",
                key_param=None, price_value=price, price_formula=None, price_type="固定值",
                price_nature="A级官网实价", price_source=f"Dell.com en-us {d.get('order_code')}",
                price_date="2026-12-11", remark=derivation, spare_value=None, spare_formula=None,
                spare_nature=None, spare_source=None, spare_date=None,
                price_evidence_id=ev.id if ev else None, spare_evidence_id=None,
            ))
            plans[platform] = {
                "pn": pn, "ex_tax": ex, "tax_incl": tax, "raid_deduct": deduct, "price": price,
                "order_code": d.get("order_code"), "has_perc": bool(d.get("has_perc")),
                "evidence_id": ev.id if ev else None, "derivation": derivation, "devices": [],
            }

        server_devices = db.query(ServerDevice).order_by(ServerDevice.id).all()
        dell_devices = [d for d in server_devices if d.manufacturer == DELL]
        base_adjs = []
        for d in dell_devices:
            key = platform_key(d.model)
            if key not in plans:
                continue
            plans[key]["devices"].append({
                "standard_id": d.standard_id, "model": d.model, "template_id": d.template_id,
            })
            base_adjs.append(SimpleNamespace(
                id=None, standard_id=d.standard_id, action="替换", pn=BASE_LINE, new_pn=plans[key]["pn"],
                qty=None, reason=f"D-069 方案 B 预览：{plans[key]['pn']}", operator="preview",
            ))
        uncovered_dell = [
            {
                "standard_id": d.standard_id, "model": d.model,
                "template_id": d.template_id, "generation": d.generation,
            }
            for d in dell_devices if platform_key(d.model) not in plans
        ]
        platforms_without_model = sorted(p for p, row in plans.items() if not row["devices"])

        old_s = compute_server(load_server_ctx(db), server_devices)
        new_s = compute_server(load_server_ctx(db, base_parts, base_adjs), server_devices)

        sto_anchor = derive_storage_configurator(db)
        sto_old_ctx = load_storage_context(db)
        sto_new_ctx = load_storage_context(db)
        sto_plan: Dict[str, Dict[str, Any]] = {}
        for pn in STORAGE_DELL_PNS:
            part = sto_new_ctx.parts.get(pn)
            if part is None:
                continue
            base_ex = sto_anchor["ctl_ex"] if pn in STO_CTL_PNS else sto_anchor["frm_ex"]
            ex = round(base_ex * STO_FACTORS[pn], 6)
            tax = round(ex * VAT, 2)
            if part.apply_brand_coef:
                new_formula, new_value = f"={tax}/{DELL_STORAGE_COEF}", None
            else:
                new_formula, new_value = None, tax
            factor_note = "" if STO_FACTORS[pn] == 1.0 else f"，乘代际比 {STO_FACTORS[pn]:.4f}"
            sto_plan[pn] = {
                "ex_tax": ex, "tax_incl": tax, "old_formula": part.price_formula,
                "old_value": part.price_value, "new_formula": new_formula, "new_value": new_value,
                "apply_brand_coef": bool(part.apply_brand_coef), "evidence_id": part.price_evidence_id,
                "derivation": (
                    f"{sto_anchor['derivation']} 本件{factor_note}；不含税 {ex} × {VAT} = 含税 {tax}。"
                    "证据表保留原价与不含税价，部件价取含税。通用硬盘不用 Dell 价。"
                ),
            }
            sto_new_ctx.parts[pn] = clone_row(part, price_formula=new_formula, price_value=new_value)
        sto_new_ctx.refresh_formulas()
        sto_devices = (
            db.query(StorageDevice)
            .filter(StorageDevice.is_archived.is_(False))
            .order_by(StorageDevice.id)
            .all()
        )
        old_t = compute_storage(sto_old_ctx, sto_devices)
        new_t = compute_storage(sto_new_ctx, sto_devices)

        wb = Workbook()
        cover = wb.active
        cover.title = "总览"
        cover_lines = [
            f"Dell 价格基准：主机方案 B + 存储默认配置器含税 全库试算预览（{TODAY}，不写库）",
            "",
            "负责人口径（2026-12-11）：美国站默认配置器价（主机 _tm_；存储裸型号落地的 promo_/na_promo_）；"
            "数字目录/标准订购码只作参考；底座方案 B；Dell 价 ×1.13 含税；"
            "PERC/BOSS/iDRAC 与通用硬盘保留现价。",
            "存储锚点：ME5012 裸链已跳首页；改用在售 ME5212 默认配置器 promo_me5212_1 拆控制器/机框"
            f"（单控 ${sto_anchor['ctl_usd']:,.2f}，机框 ${sto_anchor['chassis_usd']:,.2f}；"
            f"建议 ME4 代际系数 {sto_anchor['gen_coef']}，本次不写库）。",
            "本表只预览：部件价、底座替换、存储改价均未写库，待确认后再落库。",
            f"主机底座部件（计划）{len(plans)} 个；有库内型号可替换 "
            f"{sum(1 for p in plans.values() if p['devices'])} 个平台；"
            f"无库内型号平台 {platforms_without_model}；未覆盖 Dell 型号 {len(uncovered_dell)} 台。",
            "底座替换办法：复用 server_device_adjustment（替换 底座 → DELL-BASE-*）。",
        ]
        for i, t in enumerate(cover_lines, 1):
            cover.cell(i, 1, t).font = FONT_H if i == 1 else FONT
            cover.cell(i, 1).alignment = WRAP
        cover.column_dimensions["A"].width = 140

        base_ws = wb.create_sheet("主机底座部件计划")
        heads = ["平台", "PN", "不含税", "含税", "扣RAID", "部件价", "订单码", "有PERC", "证据ID", "对应型号"]
        for c, h in enumerate(heads, 1):
            base_ws.cell(1, c, h)
        for r, (platform, row) in enumerate(sorted(plans.items()), 2):
            vals = [
                platform, row["pn"], row["ex_tax"], row["tax_incl"], row["raid_deduct"], row["price"],
                row["order_code"], "是" if row["has_perc"] else "否", row["evidence_id"],
                "；".join(x["model"] for x in row["devices"]) or "（库内无此平台型号）",
            ]
            for c, v in enumerate(vals, 1):
                base_ws.cell(r, c, v)
            for c in (3, 4, 5, 6):
                base_ws.cell(r, c).number_format = "#,##0.00"
        style_header(base_ws, len(heads))

        unc = wb.create_sheet("未覆盖Dell型号")
        for c, h in enumerate(["标准号", "型号", "模板", "代际"], 1):
            unc.cell(1, c, h)
        for r, row in enumerate(uncovered_dell, 2):
            for c, k in enumerate(["standard_id", "model", "template_id", "generation"], 1):
                unc.cell(r, c, row[k])
        style_header(unc, 4)

        sto_ws = wb.create_sheet("存储含税改价计划")
        heads = ["PN", "不含税", "含税", "旧公式", "旧固定值", "新公式", "新固定值", "乘品牌系数", "证据ID"]
        for c, h in enumerate(heads, 1):
            sto_ws.cell(1, c, h)
        for r, (pn, row) in enumerate(sorted(sto_plan.items()), 2):
            vals = [
                pn, row["ex_tax"], row["tax_incl"], row["old_formula"], row["old_value"],
                row["new_formula"], row["new_value"],
                "是" if row["apply_brand_coef"] else "否", row["evidence_id"],
            ]
            for c, v in enumerate(vals, 1):
                sto_ws.cell(r, c, v)
            for c in (2, 3, 5, 7):
                sto_ws.cell(r, c).number_format = "#,##0.00"
        style_header(sto_ws, len(heads))

        host_rep = write_domain_sheets(
            wb, "主机", server_devices, old_s, new_s,
            extra_note_lines=[
                "主机方案 B 试算（内存预览，不写库）",
                "",
                "1. 每个有底座锚点的在售平台建 DELL-BASE-* 独有底座部件；"
                "价格 = 不含税 × 1.13，有默认 PERC 时再扣模板 RAID 含税价。",
                "2. 对应 Dell 型号用 server_device_adjustment「替换 / 底座 → DELL-BASE-*」；"
                "引擎认 DELL-BASE-* 乘品牌系数 1。",
                "3. B_2U / B_E / B_4S / B_GPU 与形态系数、其他品牌均不动；PERC/BOSS/iDRAC 不建 Dell 件。",
                "4. generation_coef 字段已加，本次全部空（=1）。",
            ],
        )
        sto_rep = write_domain_sheets(
            wb, "存储", sto_devices, old_t, new_t,
            extra_note_lines=[
                "存储 Dell 价改默认配置器 + 含税试算（内存预览，不写库）",
                "",
                "1. 新品锚改为美国站裸型号默认配置器。PowerVault 裸链落到 promo_/na_promo_ 订单码"
                f"（已实看 ME5212→{STO_CFG_ORDER}、ME5224→promo_me5224_1）；"
                "原 pv_me5012_15246_vp 数字目录码只作参考。",
                "2. ME5012 裸链当日跳首页，无默认配置器；9 个部件按在售 ME5212 拆价："
                f"12Gb SAS 单控 ${sto_anchor['ctl_usd']:,.2f}，机框 ${sto_anchor['chassis_usd']:,.2f}，"
                f"× {STO_CFG_FX} 不含税后再 × {VAT} 含税；停产代仍乘 1/1.5、1.3/1.5、1/1.1。",
                "3. 通用硬盘仍不用 Dell 价。乘品牌系数的件：公式 = 含税价 / 1.15；"
                "DELL-FRM-ME5012 直接写含税固定值。",
                f"4. 按新锚重算的 ME4012/ME4024 代际系数建议值 {sto_anchor['gen_coef']}（本次不写库）。",
            ],
        )

        for sheet in wb.worksheets:
            sheet.sheet_view.showGridLines = False
        OUT.parent.mkdir(parents=True, exist_ok=True)
        wb.save(OUT)
        db.rollback()

        summary = {
            "xlsx": str(OUT),
            "host_bases": {
                k: {"pn": v["pn"], "price": v["price"], "devices": [x["model"] for x in v["devices"]]}
                for k, v in plans.items()
            },
            "platforms_without_model": platforms_without_model,
            "uncovered_dell_count": len(uncovered_dell),
            "host": {
                "devices": len(server_devices), "priced": host_rep["priced"], "changed": host_rep["changed"],
                "old_std": round(host_rep["total"][1]), "new_std": round(host_rep["total"][2]),
                "delta_std": round(host_rep["total"][2] - host_rep["total"][1]),
                "old_full": round(host_rep["total"][3]), "new_full": round(host_rep["total"][4]),
                "top20": [[x[3], x[4], round(x[6]), round(x[7]), round(x[8])] for x in host_rep["top20"][:10]],
                "brand_top": {
                    k: [v[0], round(v[1]), round(v[2]), round(v[2] - v[1])]
                    for k, v in sorted(
                        host_rep["brand"].items(), key=lambda kv: -abs(kv[1][2] - kv[1][1])
                    )[:8]
                },
            },
            "storage": {
                "devices": len(sto_devices), "priced": sto_rep["priced"], "changed": sto_rep["changed"],
                "old_std": round(sto_rep["total"][1]), "new_std": round(sto_rep["total"][2]),
                "delta_std": round(sto_rep["total"][2] - sto_rep["total"][1]),
                "anchor": {
                    "order_code": sto_anchor["order_code"], "ctl_usd": sto_anchor["ctl_usd"],
                    "chassis_usd": sto_anchor["chassis_usd"], "ctl_ex": round(sto_anchor["ctl_ex"], 2),
                    "frm_ex": round(sto_anchor["frm_ex"], 2), "gen_coef": sto_anchor["gen_coef"],
                },
                "parts": {k: {"ex": v["ex_tax"], "tax": v["tax_incl"]} for k, v in sto_plan.items()},
                "top20": [[x[3], x[4], round(x[6]), round(x[7]), round(x[8])] for x in sto_rep["top20"][:10]],
            },
            "db_written": False,
        }
        print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    main()

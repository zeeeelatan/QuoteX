#!/usr/bin/env python3
"""TS4300 扩展模块 + 模块化标配 / FlashSystem 全闪模板纠正预览（只读，不写库）。

输出: outputs/IBM官网价比对与TS4300纠正预览_20261213.xlsx

扩展模块单价推算（写入预览「扩展模块推算」页，写库时 source_type=推算）：
  IBM 40槽 2xLTO9 HH SAS = ¥255,100
  IBM 80槽 4xLTO9 HH FC  = ¥499,700
  毛差额 Δ = 244,600（含：1×扩展模块 + 2×驱动器 + SAS→FC 接口差异；两边都有路径故障转移/光纤，不再重复扣）
  驱动器：用我们目录价 P_STO_LTO_DRV=45,000 ÷ 口径系数 0.75 → IBM 等价 60,000；2 台 = 120,000
  FC 接口差异：取整数 ¥10,000（路径故障转移两边已含，只留接口形态差额）
  扩展模块 IBM 等价 = 244,600 − 120,000 − 10,000 = 114,600
  我们目录价 = 114,600 × 0.75 = 85,950 → 取整 ¥86,000（P_STO_LIB_EXP / STO-LIB-EXP）
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Font

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice, StoragePricingParam, StoragePricingPart
from app.storage_pricing.engine import load_storage_context

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "IBM官网价比对与TS4300纠正预览_20261213.xlsx"
RAW = ROOT / "outputs" / "ibm_pricing_raw_20261213" / "products_cn-zh.json"
COLLECT_DATE = "2026-12-13"
PAGE_BASE = "https://www.ibm.com/products/flashsystem/pricing/cn-zh/products/"

# 扩展模块推算常数
IBM_40 = 255_100.0
IBM_80 = 499_700.0
OUR_DRV = 45_000.0
RATIO = 0.75
FC_PREMIUM = 10_000.0
EXP_PARAM = "P_STO_LIB_EXP"
EXP_PN = "STO-LIB-EXP"

FIELD_FIXES_TS: Dict[int, Dict[str, Any]] = {
    1302: {
        "tape_max_drives": 48.0, "tape_max_slots": 640.0,
        "tape_module_max_drives": 3.0, "tape_module_max_slots": 40.0,
        "lto_gen": "LTO-9", "rack_units": 3.0,
        "field_note": "家族/满堆叠；标配基础模块，满配+1扩展",
        "ibm_match": None,
    },
    1303: {
        "tape_max_drives": 3.0, "tape_max_slots": 40.0,
        "tape_module_max_drives": 3.0, "tape_module_max_slots": 40.0,
        "lto_gen": "LTO-9", "rack_units": 3.0,
        "field_note": "基础模块 40 槽",
        "ibm_match": "TS4300 - 40 个插槽，2xLTO9 HH SAS",
    },
    1304: {
        "tape_max_drives": 6.0, "tape_max_slots": 80.0,
        "tape_module_max_drives": 3.0, "tape_module_max_slots": 40.0,
        "lto_gen": "LTO-9", "rack_units": 6.0,
        "field_note": "两模块 SKU：标配含 1 扩展；原 tape_max_drives=80 误为槽位",
        "ibm_match": "TS4300 - 80 个插槽，4xLTO9 HH FC",
    },
    2463: {
        "tape_max_drives": 48.0, "tape_max_slots": 640.0,
        "tape_module_max_drives": 3.0, "tape_module_max_slots": 40.0,
        "lto_gen": "LTO-9", "rack_units": 3.0,
        "field_note": "联想与 IBM TS4300 同源规格",
        "ibm_match": None,
    },
}

# 按同系列 997/1005 用 T-AFA-M；盘数取自 IBM 官网同容量配置；cache/media 对齐官网
FIELD_FIXES_FS: Dict[int, Dict[str, Any]] = {
    998: {
        "template_id": "T-AFA-M", "media_type": "SAS", "cache_gb": 64.0, "max_drives": 20.0,
        "classify_basis": "全闪存容量行，与 5015 全闪存13TB(997) 同挂 T-AFA-M；官网 20×1.92TB",
        "ibm_match": "IBM FlashSystem 5015 全闪存 30TB",
        "note": "未选 T-AFA-E：同系列已挂全闪的 997 用 T-AFA-M，保持系列一致；官网 64GB 缓存由 cache_gb 覆写条数",
    },
    999: {
        "template_id": "T-AFA-M", "media_type": "SAS", "cache_gb": 64.0, "max_drives": 14.0,
        "classify_basis": "全闪存容量行，与 997 同挂 T-AFA-M；官网 14×3.84TB",
        "ibm_match": "IBM FlashSystem 5015 全闪存 40TB",
        "note": "同上，系列一致优先于入门全闪档 T-AFA-E",
    },
    1006: {
        "template_id": "T-AFA-M", "media_type": "SAS", "cache_gb": 64.0, "max_drives": 12.0,
        "classify_basis": "全闪存容量行，与 5045 全闪存15TB(1005) 同挂 T-AFA-M；官网 12×3.84TB",
        "ibm_match": "IBM FlashSystem 5045 全闪存 30TB",
        "note": "同上",
    },
    1007: {
        "template_id": "T-AFA-M", "media_type": "SAS", "cache_gb": 64.0, "max_drives": 12.0,
        "classify_basis": "全闪存容量行，与 1005 同挂 T-AFA-M；官网 12×7.68TB",
        "ibm_match": "IBM FlashSystem 5045 全闪存 65TB",
        "note": "同上；容量档不同但盘位数同为 12",
    },
}

SNAP_KEYS_TS = [
    "tape_max_drives", "tape_max_slots", "tape_module_max_drives", "tape_module_max_slots",
    "lto_gen", "rack_units",
]
SNAP_KEYS_FS = ["template_id", "media_type", "cache_gb", "max_drives", "classify_basis"]


def _exp_price() -> Dict[str, float]:
    delta = IBM_80 - IBM_40
    ibm_drv = OUR_DRV / RATIO
    deduct_drv = 2 * ibm_drv
    exp_ibm = delta - deduct_drv - FC_PREMIUM
    exp_our = round(exp_ibm * RATIO / 100.0) * 100.0
    return {
        "ibm_40": IBM_40, "ibm_80": IBM_80, "delta": delta,
        "our_drv": OUR_DRV, "ratio": RATIO, "ibm_drv_eq": ibm_drv,
        "deduct_drv": deduct_drv, "fc_premium": FC_PREMIUM,
        "exp_ibm": exp_ibm, "exp_our": exp_our,
    }


def inject_exp_part(ctx, price: float) -> None:
    if EXP_PN in ctx.parts and EXP_PARAM in {p.name for p in ctx.param_rows}:
        # update value for this preview run
        for p in ctx.param_rows:
            if p.name == EXP_PARAM:
                p.value = price
        ctx.refresh_formulas()
        return
    ctx.param_rows.append(StoragePricingParam(
        sort_order=9990, section="磁带库体", name=EXP_PARAM,
        label="模块化磁带库扩展模块", value=price, formula=None,
        note="IBM官网TS4300两档差额反推×0.75（预览注入，未写库）", is_section=False,
    ))
    ctx.parts[EXP_PN] = StoragePricingPart(
        sort_order=9990, pn=EXP_PN, part_class="磁带库体",
        description="模块化磁带库扩展模块(约40槽/可装驱动器/含电源)",
        apply_brand_coef=True, price_formula=f"={EXP_PARAM}",
        price_nature="推算", price_source="IBM官网TS4300差额反推×0.75",
        layer="规格件",
    )
    ctx.refresh_formulas()


def _snap(device: StorageDevice, keys: List[str]) -> Dict[str, Any]:
    return {k: getattr(device, k, None) for k in keys}


def _apply(device: StorageDevice, fix: Dict[str, Any], keys: List[str]) -> None:
    for k in keys:
        if k in fix:
            setattr(device, k, fix[k])


def _drv_exp(res: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    drv = next((x for x in res.get("bom_lines") or [] if x.get("pn") in ("STO-LTO-DRV", "STO-TAPE-OLD")), {})
    exp = next((x for x in res.get("bom_lines") or [] if x.get("pn") == EXP_PN), {})
    return drv, exp


def _ibm_index(raw: List[dict]) -> Dict[str, dict]:
    out = {}
    for x in raw:
        name = (x.get("offname") or "").strip()
        if name:
            out[name] = x
            # also loose key without extra spaces
            out[re.sub(r"\s+", " ", name)] = x
    return out


def _find_ibm(idx: Dict[str, dict], name: Optional[str]) -> Optional[dict]:
    if not name:
        return None
    if name in idx:
        return idx[name]
    for k, v in idx.items():
        if name in k or k in name:
            return v
    return None


def main() -> None:
    math = _exp_price()
    db = SessionLocal()
    ctx = load_storage_context(db)
    inject_exp_part(ctx, math["exp_our"])

    raw = json.loads(RAW.read_text(encoding="utf-8")) if RAW.exists() else []
    ibm_idx = _ibm_index(raw)

    # --- TS4300 ---
    ts_rows = []
    for did, fix in FIELD_FIXES_TS.items():
        d = db.get(StorageDevice, did)
        before = ctx.compute_device(d)
        b_drv, b_exp = _drv_exp(before)
        snap = _snap(d, SNAP_KEYS_TS)
        _apply(d, fix, SNAP_KEYS_TS)
        after = ctx.compute_device(d)
        a_drv, a_exp = _drv_exp(after)
        for k, v in snap.items():
            setattr(d, k, v)

        ibm = _find_ibm(ibm_idx, fix.get("ibm_match"))
        ibm_price = ibm.get("rawOffprice") if ibm else None
        # 同配置估价：官网驱数 + 扩展（80 槽）
        same_cfg = None
        same_note = None
        if ibm:
            text_blob = " ".join([ibm.get("offname") or ""] + list(ibm.get("product_serviceconfig") or []))
            m = re.search(r"(\d+)\s*[x×]\s*LTO", text_blob, re.I)
            drv_n = int(m.group(1)) if m else None
            body = next((x for x in after["bom_lines"] if x["pn"] in ("STO-LIB-S", "STO-LIB-M", "STO-LIB-L")), None)
            drv_u = next((x for x in after["bom_lines"] if x["pn"] in ("STO-LTO-DRV", "STO-TAPE-OLD")), None)
            exp_u = next((x for x in after["bom_lines"] if x["pn"] == EXP_PN), None)
            coef = float(after.get("brand_coef") or 1.0)
            # body/exp already include brand in unit_price display? unit_price in bom is after coef for apply_brand parts
            # Looking at engine: unit_price in bom_lines is already * coef for brand parts
            if body and drv_u and drv_n is not None:
                # bom unit_price 为未乘品牌系数的目录价；库体/扩展 apply_brand_coef=True，驱动器不加
                body_u = float(body.get("unit_price") or 0) * coef
                drv_unit = float(drv_u.get("unit_price") or 0)
                exp_unit = float(exp_u.get("unit_price") or 0) * coef if exp_u else 0.0
                has_exp = "扩展模块" in text_blob
                same_cfg = round(body_u + drv_unit * drv_n + (exp_unit if has_exp else 0), 2)
                same_note = f"库体×品牌系数+{drv_n}驱" + ("+扩展×品牌系数" if has_exp else "")
                ratio = round(same_cfg / float(ibm_price), 3) if ibm_price else None
            else:
                ratio = None
        else:
            ratio = None

        ts_rows.append({
            "id": did, "standard_id": d.standard_id, "manufacturer": d.manufacturer, "model": d.model,
            "template_id": d.template_id, "original_price": d.original_price,
            "before_std": before["standard_price"], "before_full": before["full_price"],
            "before_drv": f"{b_drv.get('qty')}/{b_drv.get('full_qty')}",
            "before_exp": f"{b_exp.get('qty')}/{b_exp.get('full_qty')}" if b_exp else "—",
            "after_std": after["standard_price"], "after_full": after["full_price"],
            "after_drv": f"{a_drv.get('qty')}/{a_drv.get('full_qty')}",
            "after_exp": f"{a_exp.get('qty')}/{a_exp.get('full_qty')}" if a_exp else "—",
            "after_rule": a_drv.get("sizing_rule"),
            "preview_fields": (
                f"maxDrv={fix['tape_max_drives']}/slots={fix['tape_max_slots']}/"
                f"mod={fix['tape_module_max_drives']}x{fix['tape_module_max_slots']}/"
                f"{fix['lto_gen']}/{fix['rack_units']}U"
            ),
            "field_note": fix["field_note"],
            "ibm_config": fix.get("ibm_match"),
            "ibm_price": ibm_price,
            "our_same_config": same_cfg,
            "ratio_our_ibm": ratio,
            "same_config_note": same_note,
            "ibm_url": f"{PAGE_BASE}{ibm['cid']}" if ibm else None,
        })

    # --- FlashSystem ---
    fs_rows = []
    for did, fix in FIELD_FIXES_FS.items():
        d = db.get(StorageDevice, did)
        before = ctx.compute_device(d)
        snap = _snap(d, SNAP_KEYS_FS)
        _apply(d, fix, SNAP_KEYS_FS)
        after = ctx.compute_device(d)
        for k, v in snap.items():
            setattr(d, k, v)
        ibm = _find_ibm(ibm_idx, fix.get("ibm_match"))
        ibm_price = ibm.get("rawOffprice") if ibm else None
        fs_rows.append({
            "id": did, "model": d.model, "original_price": d.original_price,
            "before_template": snap["template_id"], "before_media": snap["media_type"],
            "before_cache": snap["cache_gb"], "before_max_drives": snap["max_drives"],
            "before_std": before["standard_price"], "before_full": before["full_price"],
            "after_template": fix["template_id"], "after_media": fix["media_type"],
            "after_cache": fix["cache_gb"], "after_max_drives": fix["max_drives"],
            "after_std": after["standard_price"], "after_full": after["full_price"],
            "ibm_config": fix["ibm_match"], "ibm_price": ibm_price,
            "ibm_url": f"{PAGE_BASE}{ibm['cid']}" if ibm else None,
            "classify_basis": fix["classify_basis"], "template_reason": fix["note"],
            "ref_only": "IBM官网价仅参考比对，不作价格基准",
        })

    # --- 官网全量（保留）---
    official_rows = []
    for x in raw:
        cid = x.get("cid")
        service = x.get("product_serviceconfig") or []
        if not isinstance(service, list):
            service = [str(service)]
        feats = x.get("features") or []
        feat_txt = " | ".join((f.get("label") if isinstance(f, dict) else str(f)) for f in feats)
        official_rows.append({
            "配置名": x.get("offname"),
            "配置明细": "；".join(str(s) for s in service) or feat_txt,
            "family": x.get("family"),
            "价格": x.get("offprice"),
            "价格数值": x.get("rawOffprice"),
            "页面链接": f"{PAGE_BASE}{cid}" if cid else "",
            "采集日期": COLLECT_DATE,
            "cid": cid,
        })

    wb = Workbook()
    ws = wb.active
    ws.title = "TS4300纠正预览"
    if ts_rows:
        ws.append(list(ts_rows[0].keys()))
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in ts_rows:
            ws.append(list(r.values()))

    ws2 = wb.create_sheet("FlashSystem纠正预览")
    if fs_rows:
        ws2.append(list(fs_rows[0].keys()))
        for c in ws2[1]:
            c.font = Font(bold=True)
        for r in fs_rows:
            ws2.append(list(r.values()))

    ws3 = wb.create_sheet("扩展模块推算")
    ws3.append(["项", "值"])
    for c in ws3[1]:
        c.font = Font(bold=True)
    rows_math = [
        ("IBM TS4300-40（2xLTO9 HH SAS）", math["ibm_40"]),
        ("IBM TS4300-80（4xLTO9 HH FC）", math["ibm_80"]),
        ("毛差额 Δ", math["delta"]),
        ("我们 LTO 驱动器单价 P_STO_LTO_DRV", math["our_drv"]),
        ("口径系数（我们/官网中位）", math["ratio"]),
        ("驱动器 IBM 等价（45000/0.75）", math["ibm_drv_eq"]),
        ("扣减 2 台驱动器", math["deduct_drv"]),
        ("扣减 FC 接口差异（路径故障转移两边都有，不重复扣）", math["fc_premium"]),
        ("扩展模块 IBM 等价", math["exp_ibm"]),
        ("我们目录价（×0.75 取整到百）", math["exp_our"]),
        ("拟新增参数", EXP_PARAM),
        ("拟新增部件 PN", EXP_PN),
        ("part_price_evidence.source_type", "推算"),
        ("part_price_evidence.price_kind", "新品"),
        ("part_price_evidence.domain", "存储"),
        ("证据 URL", "https://www.ibm.com/products/flashsystem/pricing/cn-zh"),
        ("本轮是否写库", "否（仅预览；确认后再写部件/证据/设备字段）"),
    ]
    for a, b in rows_math:
        ws3.append([a, b])
    # evidence preview row
    ws3.append([])
    ws3.append(["拟写入 part_price_evidence 字段", "内容"])
    evidence = {
        "domain": "存储", "pn": EXP_PN, "price_kind": "新品", "source_type": "推算",
        "site": "ibm.com/cn-zh", "url": "https://www.ibm.com/products/flashsystem/pricing/cn-zh",
        "title": "IBM TS4300 40槽SAS vs 80槽FC 指示价差额反推扩展模块",
        "raw_price": math["exp_ibm"], "currency": "CNY", "tax_included": True,
        "price_cny_ex_tax": math["exp_our"],
        "derivation": (
            f"Δ={math['delta']:.0f}(499700-255100); "
            f"扣2×驱动IBM等价{math['ibm_drv_eq']:.0f}={math['deduct_drv']:.0f}; "
            f"扣FC差异{math['fc_premium']:.0f}; "
            f"余{math['exp_ibm']:.0f}×{math['ratio']}→{math['exp_our']:.0f}"
        ),
        "collected_at": COLLECT_DATE, "confidence": "中",
        "note": "路径故障转移与光纤两边配置均有，不计入差额扣减；写库待负责人确认",
    }
    for k, v in evidence.items():
        ws3.append([k, v])

    if official_rows:
        ws4 = wb.create_sheet("IBM官网配置价")
        ws4.append(list(official_rows[0].keys()))
        for c in ws4[1]:
            c.font = Font(bold=True)
        for r in official_rows:
            ws4.append(list(r.values()))

    ws5 = wb.create_sheet("说明")
    ws5.append(["项", "内容"])
    for c in ws5[1]:
        c.font = Font(bold=True)
    notes = [
        ("范围", "本轮只出预览，不写 storage_device 字段/价格，不写部件库；引擎与文档已支持 STO-LIB-EXP"),
        ("TS4300 规则", "模块化：标配基础模块(≤3半高驱，扩展0)；满配基础+1扩展；80槽SKU标配含1扩展"),
        ("扩展模块价", f"¥{math['exp_our']:.0f}（推算），详见「扩展模块推算」页"),
        ("FlashSystem", "998/999/1006/1007 拟从 T-HYB-E 改回 T-AFA-M（对齐 997/1005）；IBM 价仅参考"),
        ("待确认后写库", "部件+证据、四条 TS4300 字段、四条 FlashSystem 模板/介质/缓存/盘位，再 ff-only 合并本机 main"),
    ]
    for a, b in notes:
        ws5.append([a, b])
    for r in ts_rows:
        ws5.append([f"TS {r['id']} {r['model']}", f"{r['before_std']}→{r['after_std']}（原价{r['original_price']}）"])
    for r in fs_rows:
        ws5.append([f"FS {r['id']} {r['model']}", f"{r['before_std']}→{r['after_std']}（原价{r['original_price']}；IBM参考{r['ibm_price']}）"])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"wrote {OUT}")
    print("EXP", math)
    for r in ts_rows:
        print(f"TS id={r['id']} {r['model']}: {r['before_std']}->{r['after_std']} exp={r['after_exp']} ibm={r['ibm_price']} same={r['our_same_config']} ratio={r['ratio_our_ibm']}")
    for r in fs_rows:
        print(f"FS id={r['id']} {r['model']}: {r['before_template']}/{r['before_std']} -> {r['after_template']}/{r['after_std']} ibm={r['ibm_price']}")
    db.close()


if __name__ == "__main__":
    main()

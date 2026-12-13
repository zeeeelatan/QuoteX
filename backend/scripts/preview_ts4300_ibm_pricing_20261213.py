#!/usr/bin/env python3
"""TS4300 模块化标配纠正预览 + IBM 中国官网价比对（只读，不写库）。

输出: outputs/IBM官网价比对与TS4300纠正预览_20261213.xlsx
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice
from app.storage_pricing.engine import load_storage_context

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "IBM官网价比对与TS4300纠正预览_20261213.xlsx"
RAW = ROOT / "outputs" / "ibm_pricing_raw_20261213" / "products_cn-zh.json"
COLLECT_DATE = "2026-12-13"
API_URL = "https://www.ibm.com/products/flashsystem/pricing/api/products/cn-zh"
PAGE_BASE = "https://www.ibm.com/products/flashsystem/pricing/cn-zh/products/"

# 本轮建议字段（预览用，不写库）
FIELD_FIXES: Dict[int, Dict[str, Any]] = {
    # IBM TS4300 家族行：堆叠上限保留，单模块 3 驱/40 槽，基础模块 3U，当前代 LTO-9
    1302: {
        "tape_max_drives": 48.0,
        "tape_max_slots": 640.0,
        "tape_module_max_drives": 3.0,
        "tape_module_max_slots": 40.0,
        "lto_gen": "LTO-9",
        "rack_units": 3.0,
        "field_note": "家族/满堆叠口径；标配按基础模块",
    },
    # TS4300-40 = 基础模块
    1303: {
        "tape_max_drives": 3.0,
        "tape_max_slots": 40.0,
        "tape_module_max_drives": 3.0,
        "tape_module_max_slots": 40.0,
        "lto_gen": "LTO-9",
        "rack_units": 3.0,
        "field_note": "基础模块 40 槽/最多 3 半高驱",
    },
    # TS4300-80：80 是槽位不是驱动器；两模块 6U，最多 6 半高驱
    1304: {
        "tape_max_drives": 6.0,
        "tape_max_slots": 80.0,
        "tape_module_max_drives": 3.0,
        "tape_module_max_slots": 40.0,
        "lto_gen": "LTO-9",
        "rack_units": 6.0,
        "field_note": "原 tape_max_drives=80 误把槽位当驱动器；按两模块改 6 驱/80 槽/6U",
    },
    # 联想 TS4300 与 IBM 同源规格
    2463: {
        "tape_max_drives": 48.0,
        "tape_max_slots": 640.0,
        "tape_module_max_drives": 3.0,
        "tape_module_max_slots": 40.0,
        "lto_gen": "LTO-9",
        "rack_units": 3.0,
        "field_note": "与 IBM TS4300 同源；堆叠上限+单模块上限对齐",
    },
}


def _drv_line(res: Dict[str, Any]) -> Dict[str, Any]:
    for x in res.get("bom_lines") or []:
        if x.get("pn") in ("STO-LTO-DRV", "STO-TAPE-OLD"):
            return x
    return {}


def _apply_preview_fields(device: StorageDevice, fix: Dict[str, Any]) -> None:
    for k, v in fix.items():
        if k == "field_note":
            continue
        setattr(device, k, v)


def _norm(s: str) -> str:
    return re.sub(r"[\s_\-]+", "", (s or "").lower())


def _match_db_device(offname: str, devices: List[StorageDevice]) -> Optional[StorageDevice]:
    name = offname or ""
    n = _norm(name)

    # TS4300 配置
    if "ts4300" in n and "80" in n:
        return next((d for d in devices if d.id == 1304), None)
    if "ts4300" in n and "40" in n:
        return next((d for d in devices if d.id == 1303), None)
    if "ts4300" in n:
        return next((d for d in devices if d.id == 1302), None)
    if "ts2900" in n:
        return next((d for d in devices if "TS2900" in (d.model or "").upper()), None)
    if "ts2290" in n:
        return next((d for d in devices if "TS2290" in (d.model or "").upper()), None)

    # FlashSystem 容量配置名 → 库内同容量型号
    m = re.search(
        r"FlashSystem\s+(\d+|C\d+)\s*(全闪存|混合|NL-SAS|SAS)?\s*(\d+(?:\.\d+)?)\s*(TB|PB)?",
        name,
        re.I,
    )
    if m:
        series, media, cap, unit = m.group(1), (m.group(2) or ""), m.group(3), (m.group(4) or "TB").upper()
        media_keys = []
        if "全闪" in media:
            media_keys = ["全闪"]
        elif "混合" in media:
            media_keys = ["混合"]
        elif "NL" in media.upper():
            media_keys = ["NL-SAS", "NL"]
        elif "SAS" in media.upper():
            media_keys = ["SAS"]
        candidates = []
        for d in devices:
            dm = d.model or ""
            if f"FlashSystem {series}" not in dm and f"FlashSystem{series}" not in _norm(dm):
                # also allow bare series in model like "FlashSystem 5015 NL-SAS硬盘70TB"
                if f"flashsystem{series}" not in _norm(dm):
                    continue
            if media_keys and not any(k in dm for k in media_keys):
                # soft: still keep if capacity matches uniquely later
                pass
            if cap and cap not in dm.replace(" ", ""):
                # allow 140TB vs 140
                if not re.search(rf"{re.escape(cap)}\s*{unit}", dm, re.I):
                    continue
            score = 0
            if any(k in dm for k in media_keys):
                score += 2
            if re.search(rf"{re.escape(cap)}\s*{unit}", dm, re.I) or cap in dm:
                score += 3
            candidates.append((score, d))
        if candidates:
            candidates.sort(key=lambda x: (-x[0], x[1].id))
            if candidates[0][0] > 0:
                return candidates[0][1]

    # 系列级回退（无容量）：FlashSystem 5600 / 7600 / 9600 / C300
    m2 = re.search(r"FlashSystem\s+(\d+|C\d+)", name, re.I)
    if m2:
        series = m2.group(1)
        exact = [
            d for d in devices
            if _norm(d.model or "") in (_norm(f"FlashSystem {series}"), _norm(f"FlashSystem{series}"))
            or (d.model or "").strip() == f"FlashSystem {series}"
        ]
        if exact:
            return exact[0]
    return None


def _engine_same_config_price(ctx, device: StorageDevice, offname: str, service: List[str]) -> Tuple[Optional[float], str]:
    """按官网配置明细估算我们引擎价（尽量对齐驱动器数；库体仍用模板库体件）。"""
    text_blob = " ".join([offname or ""] + list(service or []))
    drv_n = None
    m = re.search(r"(\d+)\s*[x×]\s*LTO", text_blob, re.I)
    if m:
        drv_n = int(m.group(1))
    else:
        m = re.search(r"(\d+)\s*x\s*LTO", text_blob, re.I)
        if m:
            drv_n = int(m.group(1))

    if device and device.template_id in ("T-LIB-S", "T-LIB-M", "T-LIB-L") and drv_n:
        # 临时按官网驱动器数试算：标配=满配=官网驱数
        res = ctx.compute_device(
            device,
            extra_adjustments=[{"action": "改数量", "pn": "STO-LTO-DRV", "qty": float(drv_n)}],
        )
        # 改数量只改 qty，full 仍可能更大；对齐时用 bom 小计中 LTO 行按 drv_n 重算更直观
        body = 0.0
        drv_unit = 0.0
        for line in res["bom_lines"]:
            up = float(line.get("unit_price") or 0)
            if line["pn"] in ("STO-LIB-S", "STO-LIB-M", "STO-LIB-L"):
                body += up * float(line.get("qty") or 0)
            elif line["pn"] in ("STO-LTO-DRV", "STO-TAPE-OLD"):
                drv_unit = up
        # 扩展模块：80 槽配置含扩展模块，模板无独立扩展件，备注差额
        note = f"库体模板件+{drv_n}×LTO驱动器"
        if "扩展模块" in text_blob:
            note += "（官网含扩展模块，我们无独立扩展件，差额可能含扩展/光纤/路径故障转移）"
        price = body + drv_unit * drv_n
        # 品牌系数
        coef = float(res.get("brand_coef") or 1.0)
        return round(price * coef, 2), note

    if device:
        res = ctx.compute_device(device)
        return res.get("standard_price"), "型号模板标配价（官网配置未拆到可对齐的驱动器数）"
    return None, "库中无对应型号"


def main() -> None:
    db = SessionLocal()
    ctx = load_storage_context(db)
    devices = db.query(StorageDevice).filter(StorageDevice.is_archived.is_(False)).all()
    by_id = {d.id: d for d in devices}

    # --- Sheet1: TS4300 纠正预览 ---
    ts_rows = []
    for did, fix in FIELD_FIXES.items():
        d = by_id[did]
        before = ctx.compute_device(d)
        b_drv = _drv_line(before)
        # clone field overlay on the same ORM object then restore
        snapshot = {
            "tape_max_drives": d.tape_max_drives,
            "tape_max_slots": d.tape_max_slots,
            "tape_module_max_drives": getattr(d, "tape_module_max_drives", None),
            "tape_module_max_slots": getattr(d, "tape_module_max_slots", None),
            "lto_gen": d.lto_gen,
            "rack_units": d.rack_units,
        }
        _apply_preview_fields(d, fix)
        after = ctx.compute_device(d)
        a_drv = _drv_line(after)
        for k, v in snapshot.items():
            setattr(d, k, v)
        ts_rows.append({
            "id": did,
            "standard_id": d.standard_id,
            "manufacturer": d.manufacturer,
            "model": d.model,
            "template_id": d.template_id,
            "spec_product_id": d.spec_product_id,
            "original_price": d.original_price,
            "before_std": before["standard_price"],
            "before_full": before["full_price"],
            "before_drv_qty": b_drv.get("qty"),
            "before_drv_full": b_drv.get("full_qty"),
            "before_rule": b_drv.get("sizing_rule"),
            "after_std": after["standard_price"],
            "after_full": after["full_price"],
            "after_drv_qty": a_drv.get("qty"),
            "after_drv_full": a_drv.get("full_qty"),
            "after_rule": a_drv.get("sizing_rule"),
            "curr_tape_max_drives": snapshot["tape_max_drives"],
            "curr_tape_max_slots": snapshot["tape_max_slots"],
            "curr_lto_gen": snapshot["lto_gen"],
            "curr_rack_units": snapshot["rack_units"],
            "preview_tape_max_drives": fix["tape_max_drives"],
            "preview_tape_max_slots": fix["tape_max_slots"],
            "preview_tape_module_max_drives": fix["tape_module_max_drives"],
            "preview_tape_module_max_slots": fix["tape_module_max_slots"],
            "preview_lto_gen": fix["lto_gen"],
            "preview_rack_units": fix["rack_units"],
            "field_note": fix["field_note"],
        })

    raw = json.loads(RAW.read_text(encoding="utf-8"))
    # --- Sheet2: 官网配置 ---
    official_rows = []
    for x in raw:
        cid = x.get("cid")
        features = x.get("features") or []
        feat_txt = " | ".join(
            (f.get("label") if isinstance(f, dict) else str(f)) for f in features
        )
        service = x.get("product_serviceconfig") or []
        if not isinstance(service, list):
            service = [str(service)]
        official_rows.append({
            "配置名": x.get("offname"),
            "配置明细": "；".join(str(s) for s in service) or feat_txt,
            "features": feat_txt,
            "family": x.get("family"),
            "storage_type": x.get("storage_type"),
            "capacity": x.get("capacity"),
            "cache": x.get("cache"),
            "drive_config": x.get("drive_config"),
            "价格": x.get("offprice"),
            "价格数值": x.get("rawOffprice"),
            "页面链接": f"{PAGE_BASE}{cid}" if cid else "",
            "采集日期": COLLECT_DATE,
            "offid": x.get("offid"),
            "cid": cid,
            "status": x.get("offstatus"),
        })

    # --- Sheet3: 比对 ---
    compare_rows = []
    ratios = []
    for row in official_rows:
        name = row["配置名"] or ""
        # 跳过介质包、SAN 交换机本轮可仍列入但标注
        device = _match_db_device(name, devices)
        # 对 TS4300 用纠正后字段估价
        if device and device.id in FIELD_FIXES:
            snap = {
                "tape_max_drives": device.tape_max_drives,
                "tape_max_slots": device.tape_max_slots,
                "tape_module_max_drives": getattr(device, "tape_module_max_drives", None),
                "tape_module_max_slots": getattr(device, "tape_module_max_slots", None),
                "lto_gen": device.lto_gen,
                "rack_units": device.rack_units,
            }
            _apply_preview_fields(device, FIELD_FIXES[device.id])
            our_price, how = _engine_same_config_price(
                ctx, device, name, (row["配置明细"] or "").split("；")
            )
            tpl = ctx.compute_device(device)
            tpl_std = tpl.get("standard_price")
            for k, v in snap.items():
                setattr(device, k, v)
        else:
            our_price, how = _engine_same_config_price(
                ctx, device, name, (row["配置明细"] or "").split("；")
            )
            tpl_std = ctx.compute_device(device)["standard_price"] if device else None

        ibm = row["价格数值"] or None
        try:
            ibm_f = float(ibm) if ibm not in (None, "", 0, "0") else None
        except Exception:
            ibm_f = None
        ratio = (our_price / ibm_f) if (our_price and ibm_f) else None
        if ratio and ("TS4300" in name or "FlashSystem" in name):
            ratios.append(ratio)
        compare_rows.append({
            "官网配置名": name,
            "官网价": ibm_f,
            "库内型号": device.model if device else None,
            "库内id": device.id if device else None,
            "库内template": device.template_id if device else None,
            "我们同配置估价": our_price,
            "我们模板标配价": tpl_std,
            "比值(我们/官网)": round(ratio, 3) if ratio else None,
            "估价说明": how,
            "页面链接": row["页面链接"],
        })

    # --- Sheet4: 说明 ---
    notes = [
        ["采集来源", f"IBM 中国 FlashSystem 定价站 API：{API_URL}"],
        ["采集日期", COLLECT_DATE],
        ["配置条数", str(len(official_rows))],
        ["TS4300 官网配置", "2 条：40槽 2xLTO9 HH SAS ¥255,100；80槽 4xLTO9 HH FC ¥499,700"],
        ["规则改动", "新增 tape_module_max_drives/slots；有值=模块化；标配≤3半高，满配≤2模块"],
        ["1302 改前改后", next(f"{r['before_std']} → {r['after_std']}" for r in ts_rows if r["id"] == 1302)],
        ["不写库", "本轮仅预览；四条 TS4300 字段与价格写库待负责人确认"],
        ["部件反推", "可用两档 TS4300 差价粗估：Δ(80槽4驱FC−40槽2驱SAS)=244,600，含扩展模块+2驱+接口/软件差异；TS2290 整机示例价 ¥93,300 可作单驱上限参考，但不能直接当 STO-LTO-DRV 目录价"],
        ["FlashSystem 比对口径", "库内多为系列模板价或历史容量行；官网是具体配置指示价。比值波动大时优先看同容量行，系列级模板价不可直接当同配置价"],
        ["勿动", "bowhead 工作区正在写 device_spec_product，本脚本只读 storage_device / 引擎"],
    ]

    wb = Workbook()
    # sheet 1
    ws1 = wb.active
    ws1.title = "TS4300纠正预览"
    headers1 = list(ts_rows[0].keys())
    ws1.append(headers1)
    for r in ts_rows:
        ws1.append([r[h] for h in headers1])
    for c in ws1[1]:
        c.font = Font(bold=True)

    ws2 = wb.create_sheet("IBM官网配置价")
    headers2 = list(official_rows[0].keys())
    ws2.append(headers2)
    for r in official_rows:
        ws2.append([r[h] for h in headers2])
    for c in ws2[1]:
        c.font = Font(bold=True)

    ws3 = wb.create_sheet("比对")
    headers3 = list(compare_rows[0].keys())
    ws3.append(headers3)
    for r in compare_rows:
        ws3.append([r[h] for h in headers3])
    for c in ws3[1]:
        c.font = Font(bold=True)

    ws4 = wb.create_sheet("说明")
    ws4.append(["项", "内容"])
    for row in notes:
        ws4.append(row)
    if ratios:
        avg = sum(ratios) / len(ratios)
        ws4.append(["可比配置比值均值(我们/官网)", round(avg, 3)])
        ts_only = [r["比值(我们/官网)"] for r in compare_rows if r["比值(我们/官网)"] and r["官网配置名"] and "TS4300" in r["官网配置名"]]
        if ts_only:
            ws4.append(["TS4300 比值", ", ".join(str(x) for x in ts_only)])
            ws4.append(["TS4300 均值", round(sum(ts_only) / len(ts_only), 3)])
    ws4["B1"].alignment = Alignment(wrap_text=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"wrote {OUT}")
    for r in ts_rows:
        print(
            f"id={r['id']} {r['model']}: before={r['before_std']} after={r['after_std']} "
            f"orig={r['original_price']} drv {r['before_drv_qty']}/{r['before_drv_full']} -> {r['after_drv_qty']}/{r['after_drv_full']}"
        )
    ts_ratios = [r["比值(我们/官网)"] for r in compare_rows if r["比值(我们/官网)"] and "TS4300" in (r["官网配置名"] or "")]
    print("TS4300 ratios", ts_ratios)
    db.close()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""将可明确归类的 NetApp E / 选定 EF 型号映射到档位/代数拆分模板，并输出价格影响清单。

幂等、可预览、可重跑。只改挂 classify_netapp_e_series 能命中的设备；
不改既有 P_STO_* 数值，不用 original_price 反推或作为校准依据。
API 加载路径只种子新模板，不会自动改挂。

用法：
    backend/venv/bin/python backend/scripts/apply_storage_tier_templates_20261127.py           # 预览
    backend/venv/bin/python backend/scripts/apply_storage_tier_templates_20261127.py --apply   # 落库并写影响清单
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice, StoragePricingParam
from app.storage_pricing.engine import load_storage_context
from app.storage_pricing.tier_templates import (
    TIER_TEMPLATE_IDS,
    apply_device_remaps,
    ensure_tier_templates,
    extract_netapp_e_token,
    iter_remap_candidates,
)

IMPACT_PATH = ROOT / "docs" / "storage-tier-templates-price-impact-20261127.md"
KEY_MODELS = ("E2660", "E2760", "E2860", "E5460", "E5760")
TZ = ZoneInfo("Asia/Shanghai")


def _fmt(n) -> str:
    if n is None:
        return "-"
    if isinstance(n, float) and n.is_integer():
        n = int(n)
    return f"{n:,}"


def _price_pair(ctx, device):
    result = ctx.compute_device(device)
    return result.get("standard_price"), result.get("full_price")


def _unmapped_reason(device: StorageDevice) -> str:
    manufacturer = device.manufacturer or ""
    text = f"{device.series or ''} {device.model or ''}".upper()
    if "netapp" not in manufacturer.lower() and "网延" not in manufacturer:
        if any(key in text for key in ("DE2000", "DE4000", "DE6000", "THINKSYSTEM DE")):
            return "联想 ThinkSystem DE 虽与 NetApp E 系列有 OEM 关系，但 DE2/4/6xxx 编号不能可靠对应 E26-E57 的档位与 SAS 代数，故保留原模板"
        if any(key in text for key in ("DS35", "DS39", "DS50")):
            return "IBM DS 编号不能可靠对应本次 E 系列档位/代数规则，故保留原模板"
        return "非 NetApp，或型号/系列不能可靠映射到入门/中端 + SAS-2/SAS-3，保留原模板"
    if any(key in text for key in ("FAS", "AFF")):
        return "FAS/AFF 为 ONTAP 架构，不能按 E 系列档位/代数规则映射，保留原模板"
    if any(key in text for key in ("EF300", "EF600", "EF650", "EF760")):
        return "EF300/EF600 等较新 NVMe 全闪与 EF550/560/570 的 SAS 代数不能可靠对应，保留原模板"
    if extract_netapp_e_token(device.series or "", device.model or ""):
        return "已命中 E/EF 词形但不在本次映射表（例如更早的 E26 之前或未核验变体），保留原模板"
    if any(key in text for key in ("E16", "E26", "E27", "E28", "E54", "E55", "E56", "E57", "E66", "EF")):
        return "NetApp 邻近型号但无法从型号/系列稳定解析出档位与代数，保留原模板"
    return "NetApp 其它产品线，型号规则不足以映射，保留原模板"


def build_report(meta: dict, rows: list, left_rows: list, seed_stats: dict, applied: bool) -> str:
    now = datetime.now(TZ).strftime("%Y-%m-%d %H:%M") + " (Asia/Shanghai)"
    mode = "已落库" if applied else "预览（未写库）"
    lines = [
        "# 存储模板档位/代数拆分 - 价格影响清单",
        "",
        "- 生成时间：" + now,
        "- 模式：" + mode,
        "- 分支 / HEAD：`" + str(meta.get("branch", "?")) + "` / `" + str(meta.get("head", "?")) + "`",
        "- 种子补齐：参数 {params_added}，部件 {parts_added}，模板 {templates_added}，BOM 行 {boms_added}".format(**{k: seed_stats.get(k, 0) for k in ("params_added", "parts_added", "templates_added", "boms_added")}),
        "- 既有 P_STO_* 数值：本次脚本未改写（新参数全部为公式引用）",
        "",
        "## 1. 关键型号（NetApp 4U60 一线）",
        "",
        "| 型号 | 原模板 | 新模板 | 原标准价 | 新标准价 | 标准价差额 | 原满配价 | 新满配价 | 满配价差额 | 设备数 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    key_groups = {model: [] for model in KEY_MODELS}
    for row in rows:
        model_name = (row["model"] or "").upper()
        for key in KEY_MODELS:
            if key in model_name:
                key_groups[key].append(row)
                break
    for model in KEY_MODELS:
        group = key_groups[model]
        if not group:
            lines.append("| " + model + " | - | - | - | - | - | - | - | - | 0 |")
            continue
        buckets = defaultdict(list)
        for row in group:
            buckets[(row["from_template"], row["to_template"], row["std_before"], row["std_after"], row["full_before"], row["full_after"])].append(row)
        for (from_tid, to_tid, std_b, std_a, full_b, full_a), items in buckets.items():
            std_delta = None if std_b is None or std_a is None else std_a - std_b
            full_delta = None if full_b is None or full_a is None else full_a - full_b
            lines.append(
                "| {model} | {from_tid} | {to_tid} | {std_b} | {std_a} | {std_delta} | {full_b} | {full_a} | {full_delta} | {n} |".format(
                    model=model, from_tid=from_tid, to_tid=to_tid,
                    std_b=_fmt(std_b), std_a=_fmt(std_a), std_delta=_fmt(std_delta),
                    full_b=_fmt(full_b), full_a=_fmt(full_a), full_delta=_fmt(full_delta),
                    n=len(items),
                )
            )

    lines += [
        "",
        "## 2. 全部改挂（按新模板汇总）",
        "",
        "| 新模板 | 设备数 | 原模板分布 | 标准价（改前->改后，取该组首条代表性价格） | 满配价（改前->改后） |",
        "| --- | ---: | --- | --- | --- |",
    ]
    by_to = defaultdict(list)
    for row in rows:
        if row["changed"]:
            by_to[row["to_template"]].append(row)
    for template_id in TIER_TEMPLATE_IDS:
        items = by_to.get(template_id, [])
        if not items:
            continue
        from_dist = ", ".join("{k}x{v}".format(k=k, v=v) for k, v in Counter(item["from_template"] for item in items).most_common())
        sample = items[0]
        lines.append(
            "| {tid} | {n} | {dist} | {sb} -> {sa} | {fb} -> {fa} |".format(
                tid=template_id, n=len(items), dist=from_dist,
                sb=_fmt(sample["std_before"]), sa=_fmt(sample["std_after"]),
                fb=_fmt(sample["full_before"]), fa=_fmt(sample["full_after"]),
            )
        )
    if not by_to:
        lines.append("| （无改挂） | 0 | - | - | - |")

    lines += [
        "",
        "### 2.1 改挂明细（每台）",
        "",
        "| 标准编号 | 厂商 | 型号 | 原模板 | 新模板 | 原标准价 | 新标准价 | 原满配价 | 新满配价 |",
        "| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    changed_rows = [row for row in rows if row["changed"]]
    changed_rows.sort(key=lambda row: (row["to_template"], row["manufacturer"] or "", row["model"] or "", row["standard_id"] or ""))
    for row in changed_rows:
        lines.append(
            "| {sid} | {mfr} | {model} | {ft} | {tt} | {sb} | {sa} | {fb} | {fa} |".format(
                sid=row["standard_id"], mfr=row["manufacturer"], model=row["model"],
                ft=row["from_template"], tt=row["to_template"],
                sb=_fmt(row["std_before"]), sa=_fmt(row["std_after"]),
                fb=_fmt(row["full_before"]), fa=_fmt(row["full_after"]),
            )
        )
    if not changed_rows:
        lines.append("| - | - | - | - | - | - | - | - | - |")

    left_by_reason = defaultdict(list)
    for row in left_rows:
        left_by_reason[row["reason"]].append(row)
    lines += [
        "",
        "## 3. 未改挂设备（原因汇总）",
        "",
        "活跃设备总数见下方统计。以下只列出看起来可能相关但未改挂的样本统计，其余原模板设备保持不变。",
        "",
        "| 原因 | 设备数 | 厂商/系列/型号样例 |",
        "| --- | ---: | --- |",
    ]
    for reason, items in sorted(left_by_reason.items(), key=lambda item: -len(item[1])):
        samples = ["{mfr} {model} ({tpl})".format(mfr=row["manufacturer"], model=row["model"], tpl=row["from_template"]) for row in items[:5]]
        extra = " 等 {n} 台".format(n=len(items)) if len(items) > 5 else ""
        lines.append("| {reason} | {n} | {samples}{extra} |".format(reason=reason, n=len(items), samples="; ".join(samples), extra=extra))
    if not left_by_reason:
        lines.append("| （无需要说明的未改挂邻近型号） | 0 | - |")

    lines += [
        "",
        "## 4. 统计",
        "",
        "- 扫描活跃设备：{active_total}".format(**meta),
        "- 命中分档规则（含已在目标模板上、无需再改）：{hit_total}".format(**meta),
        "- 实际改挂：{changed_total}".format(**meta),
        "- 未改挂（规则未命中）：{left_total}".format(**meta),
        "",
        "新模板默认 BOM 依据已核实硬件（控制器档、缓存条数封顶近似、托盘 SAS 代、主机接口卡当量）；",
        "缓存低于现有最小 32GB 条时用 1 条封顶，不新造更小颗粒，不用原整机价反推。",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply NetApp E/EF tier-generation template remaps.")
    parser.add_argument("--apply", action="store_true", help="写入数据库并更新影响清单")
    args = parser.parse_args()

    branch = "?"
    head = "?"
    try:
        branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=ROOT, text=True).strip()
        head = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        pass

    db = SessionLocal()
    try:
        preexisting = {
            name: (value, formula)
            for name, value, formula in db.query(
                StoragePricingParam.name, StoragePricingParam.value, StoragePricingParam.formula
            ).filter(
                StoragePricingParam.is_section.is_(False),
                StoragePricingParam.name.isnot(None),
                StoragePricingParam.name.like("P_STO_%"),
            ).all()
        }

        seed_stats = ensure_tier_templates(db)
        db.flush()
        ctx = load_storage_context(db)

        devices = db.query(StorageDevice).filter(StorageDevice.is_archived.is_(False)).all()
        candidates = iter_remap_candidates(devices)
        hit_ids = {id(row["device"]) for row in candidates}

        priced_rows = []
        for row in candidates:
            device = row["device"]
            std_before, full_before = _price_pair(ctx, device)
            original_tid = device.template_id
            device.template_id = row["to_template"]
            std_after, full_after = _price_pair(ctx, device)
            device.template_id = original_tid
            priced_rows.append({
                "standard_id": device.standard_id,
                "manufacturer": device.manufacturer,
                "model": device.model,
                "from_template": row["from_template"],
                "to_template": row["to_template"],
                "reason": row["reason"],
                "changed": row["changed"],
                "std_before": std_before,
                "std_after": std_after,
                "full_before": full_before,
                "full_after": full_after,
            })

        left_rows = []
        for device in devices:
            if id(device) in hit_ids:
                continue
            text = "{mfr} {series} {model}".format(
                mfr=device.manufacturer or "",
                series=device.series or "",
                model=device.model or "",
            ).upper()
            interesting = (
                "NETAPP" in text
                or "网延" in (device.manufacturer or "")
                or any(key in text for key in ("DE2000", "DE4000", "DE6000", "THINKSYSTEM DE", "DS35", "DS39"))
            )
            if interesting:
                left_rows.append({
                    "standard_id": device.standard_id,
                    "manufacturer": device.manufacturer,
                    "model": device.model,
                    "from_template": device.template_id,
                    "reason": _unmapped_reason(device),
                })

        changed = [row for row in priced_rows if row["changed"]]
        meta = {
            "branch": branch,
            "head": head,
            "active_total": len(devices),
            "hit_total": len(priced_rows),
            "changed_total": len(changed),
            "left_total": len(devices) - len(priced_rows),
        }

        if args.apply:
            apply_device_remaps(db, candidates)
            db.commit()
            after = {
                name: (value, formula)
                for name, value, formula in db.query(
                    StoragePricingParam.name, StoragePricingParam.value, StoragePricingParam.formula
                ).filter(
                    StoragePricingParam.is_section.is_(False),
                    StoragePricingParam.name.isnot(None),
                    StoragePricingParam.name.like("P_STO_%"),
                ).all()
            }
            mutated = [name for name, pair in preexisting.items() if after.get(name) != pair]
            if mutated:
                raise RuntimeError("拒绝提交：既有 P_STO_* 被改写：" + ", ".join(mutated))
        else:
            db.rollback()

        IMPACT_PATH.parent.mkdir(parents=True, exist_ok=True)
        IMPACT_PATH.write_text(build_report(meta, priced_rows, left_rows, seed_stats, args.apply), encoding="utf-8")

        print("mode=" + ("apply" if args.apply else "dry-run"))
        print("seed=" + str(seed_stats))
        print("active={active_total} hit={hit_total} changed={changed_total} left={left_total}".format(**meta))
        print("impact=" + str(IMPACT_PATH))
        for model in KEY_MODELS:
            items = [row for row in priced_rows if model in (row["model"] or "").upper()]
            if not items:
                print("  " + model + ": not found")
                continue
            row = items[0]
            more = "  (n={n})".format(n=len(items)) if len(items) > 1 else ""
            print(
                "  {model}: {ft} -> {tt}  std {sb} -> {sa}  full {fb} -> {fa}{more}".format(
                    model=model, ft=row["from_template"], tt=row["to_template"],
                    sb=row["std_before"], sa=row["std_after"],
                    fb=row["full_before"], fa=row["full_after"], more=more,
                )
            )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

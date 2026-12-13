#!/usr/bin/env python3
"""其他 44 条「型号名带容量」归并预览（只读，不写库）。

优先 IBM FlashSystem 5200/7300/9500，其次 Dell PowerScale/XtremIO，火蓝 TS，其它。
输出: outputs/容量型号归并预览_其他44条_20261213.xlsx
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice
from app.storage_pricing.engine import load_storage_context

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "容量型号归并预览_其他44条_20261213.xlsx"

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF", size=10)
CELL_FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")

# 平台规划：platform_model -> 字段与模板建议
# max_drives = 控制框上限；cache 取官方推荐/常用档
PLATFORM_PLAN: Dict[str, Dict[str, Any]] = {
    "FlashSystem 5200": {
        "priority": 1,
        "action": "新建平台行",
        "template_id": "T-AFA-M",
        "storage_family": "全闪阵列",
        "media_type": "NVMe",
        "rack_units": 1.0,
        "max_drives": 12.0,
        "cache_gb": 256.0,
        "max_controllers": 2.0,
        "classify_basis": (
            "官方：1U 双控、12×NVMe 盘位、缓存 64–512GB/柜；入门企业全闪。"
            "挂 T-AFA-M；max_drives=12 控制框上限；cache 取常用 256GB。"
            "来源：IBM FlashSystem 5200 Hardware Guide / Family FAQ。"
        ),
        "tier_note": "低于 7300/9500；标准价应低于 7300 平台",
        "source": "https://www.ibm.com/docs/en/flashsystem-5x00/8.5.0?topic=to-system-overview-1",
    },
    "FlashSystem 7300": {
        "priority": 1,
        "action": "保留平台并核对字段",
        "existing_model": "FlashSystem 7300",
        "template_id": "T-AFA-ENT",
        "storage_family": "全闪阵列",
        "media_type": "NVMe",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 1536.0,
        "max_controllers": 2.0,
        "classify_basis": (
            "官方：2U 双控、24×NVMe、缓存最高 1.5TB/柜；中端企业全闪。"
            "维持 T-AFA-ENT；max_drives=24。"
            "来源：IBM FlashSystem 7300 Hardware Guide。"
        ),
        "tier_note": "介于 5200 与 9500；价应高于 5200、低于 9500(ULTRA)",
        "source": "https://www.ibm.com/docs/en/ST3FR7_9.1.3/pdf/fs7300_pdfguide.pdf",
    },
    "FlashSystem 9500": {
        "priority": 1,
        "action": "保留平台并升模板 T-AFA-ULTRA",
        "existing_model": "FlashSystem 9500",
        "template_id": "T-AFA-ULTRA",
        "storage_family": "全闪阵列",
        "media_type": "NVMe",
        "rack_units": 4.0,
        "max_drives": 48.0,
        "cache_gb": 3072.0,
        "max_controllers": 2.0,
        "classify_basis": (
            "官方：4U 双控、48×NVMe、缓存最高约 3.5TB/柜；高端企业全闪。"
            "现平台误挂 T-AFA-ENT（与 7300 同价不合理）；容量行已用 T-AFA-ULTRA。"
            "建议平台改 T-AFA-ULTRA，cache_gb≈3072；避免低档贵过/平过高档。"
            "来源：IBM FlashSystem Family FAQ。"
        ),
        "tier_note": "最高档；标准价应明显高于 7300",
        "source": "https://www.ibm.com/downloads/documents/us-en/10a99803f32fd7be",
    },
    "PowerScale A200": {
        "priority": 2,
        "action": "新建平台行",
        "template_id": "T-SDS-NODE",
        "storage_family": "分布式存储",
        "media_type": "NL-SAS",
        "rack_units": 4.0,
        "max_drives": 60.0,
        "cache_gb": 64.0,
        "classify_basis": "Dell PowerScale A200 归档节点；容量括号为示例配置，并入平台。盘位按节点上限 60。",
        "tier_note": "A 系列入门归档节点",
        "source": "Dell PowerScale 规格（节点盘位/内存以库内已核实字段为准）",
    },
    "PowerScale A2000": {
        "priority": 2,
        "action": "新建平台行（并归档带容量的 A2000 行）",
        "template_id": "T-SDS-NODE",
        "storage_family": "分布式存储",
        "media_type": "NL-SAS",
        "rack_units": 4.0,
        "max_drives": 80.0,
        "cache_gb": 64.0,
        "classify_basis": "PowerScale A2000 高密归档节点；80 盘；容量/PB 后缀为配置示例。",
        "tier_note": "同系列高于 A200（盘位更多）",
        "source": "Dell PowerScale",
    },
    "PowerScale A300": {
        "priority": 2,
        "action": "新建平台行",
        "template_id": "T-SDS-CLU3",
        "storage_family": "分布式存储",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 60.0,
        "cache_gb": 96.0,
        "classify_basis": "PowerScale A300；相对 A200 更高缓存/性能档，容量括号并入平台。",
        "tier_note": "应不低于 A200 平台价",
        "source": "Dell PowerScale",
    },
    "PowerScale A3000": {
        "priority": 2,
        "action": "新建平台行（并归档带容量的 A3000 行）",
        "template_id": "T-SDS-CLU3",
        "storage_family": "分布式存储",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 80.0,
        "cache_gb": 96.0,
        "classify_basis": "PowerScale A3000 高密；容量/PB 后缀为配置示例。",
        "tier_note": "应高于 A300 / A2000",
        "source": "Dell PowerScale",
    },
    "X2-R": {
        "priority": 2,
        "action": "新建或改名平台（去盘容量后缀）",
        "template_id": "T-AFA-M",
        "storage_family": "全闪阵列",
        "media_type": "SAS",
        "rack_units": 1.0,
        "max_drives": None,
        "cache_gb": None,
        "classify_basis": "Dell XtremIO X2-R 砖；括号内盘容量为配置 SKU，并入 X2-R 平台。",
        "tier_note": "与 X2-T 同代；盘规格留给配置器",
        "source": "Dell XtremIO X2",
    },
    "X2-T": {
        "priority": 2,
        "action": "新建或改名平台（去盘容量后缀）",
        "template_id": "T-AFA-M",
        "storage_family": "全闪阵列",
        "media_type": "SAS",
        "rack_units": 1.0,
        "max_drives": None,
        "cache_gb": None,
        "classify_basis": "Dell XtremIO X2-T 砖；括号内盘容量为配置 SKU。",
        "tier_note": "与 X2-R 同代",
        "source": "Dell XtremIO X2",
    },
    "TS5012": {
        "priority": 3,
        "action": "新建平台行",
        "template_id": "T-HYB-M",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 12.0,
        "cache_gb": 32.0,
        "classify_basis": "火蓝 TS5012 12 盘位平台；型号中 TB 为示例容量。max_drives=12。",
        "tier_note": "同品牌盘位档：12 < 24 < 36 < 48 < 60",
        "source": "型号名盘位 + 库内同系列字段",
    },
    "TS5024": {
        "priority": 3,
        "action": "新建平台行",
        "template_id": "T-HYB-M",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 24.0,
        "cache_gb": 256.0,
        "classify_basis": "火蓝 TS5024 24 盘位平台；TB 后缀为配置。",
        "tier_note": "价应 ≥ TS5012",
        "source": "型号名盘位",
    },
    "TS5036": {
        "priority": 3,
        "action": "新建平台行",
        "template_id": "T-HYB-M",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 36.0,
        "cache_gb": 256.0,
        "classify_basis": "火蓝 TS5036 36 盘位平台。",
        "tier_note": "价应 ≥ TS5024",
        "source": "型号名盘位",
    },
    "TS5048": {
        "priority": 3,
        "action": "新建平台行",
        "template_id": "T-HYB-M",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 48.0,
        "cache_gb": 256.0,
        "classify_basis": "火蓝 TS5048 48 盘位平台。",
        "tier_note": "价应 ≥ TS5036",
        "source": "型号名盘位",
    },
    "TS5060": {
        "priority": 3,
        "action": "新建平台行",
        "template_id": "T-HYB-M-CAP",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 60.0,
        "cache_gb": 256.0,
        "classify_basis": (
            "火蓝 TS5060 60 盘位大容量平台；挂 T-HYB-M-CAP。"
            "注意：现 720TB 行误挂 T-NAS-RACK，归并时纠正为混合大容量档。"
        ),
        "tier_note": "价应 ≥ TS5048；纠正 NAS 误挂",
        "source": "型号名盘位",
    },
    "FA-X20R2-ETH": {
        "priority": 4,
        "action": "新建或改名平台（去 19.2TB）",
        "template_id": "T-AFA-M",
        "storage_family": "全闪阵列",
        "media_type": "NVMe",
        "rack_units": 3.0,
        "classify_basis": "Pure FlashArray X20 R2 ETH；19.2TB 为配置容量后缀。",
        "tier_note": "单条，按 Pure 中端全闪",
        "source": "型号名解析",
    },
    "DXi V1000": {
        "priority": 4,
        "action": "新建或改名平台（去 1TB）",
        "template_id": "T-BKP-E",
        "storage_family": "备份一体机",
        "classify_basis": "Quantum DXi V1000；1TB 为入门容量配置。",
        "tier_note": "备份入门档",
        "source": "型号名解析",
    },
    "StorCenter px4-300d": {
        "priority": 4,
        "action": "新建或改名平台（去 12TB）",
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "classify_basis": "艾美加 StorCenter px4-300d；12TB 为配置容量。建议降为入门混合 T-HYB-E（现误挂 T-HYB-M）。",
        "tier_note": "桌面/入门 NAS 级，不宜中端混合价",
        "source": "型号名解析",
    },
}


def map_capacity_to_platform(model: str, manufacturer: str) -> Tuple[str, str]:
    m = model.strip()
    if m.startswith("FlashSystem 5200"):
        return "FlashSystem 5200", "IBM 全闪容量行"
    if m.startswith("FlashSystem 7300"):
        return "FlashSystem 7300", "IBM 全闪容量行"
    if m.startswith("FlashSystem 9500"):
        return "FlashSystem 9500", "IBM 全闪容量行"
    if m.startswith("PowerScale A2000"):
        return "PowerScale A2000", "Dell 节点容量配置"
    if m.startswith("PowerScale A200"):
        return "PowerScale A200", "Dell 节点容量配置"
    if m.startswith("PowerScale A3000"):
        return "PowerScale A3000", "Dell 节点容量配置"
    if m.startswith("PowerScale A300"):
        return "PowerScale A300", "Dell 节点容量配置"
    if m.startswith("X2-R"):
        return "X2-R", "XtremIO 砖盘容量 SKU"
    if m.startswith("X2-T"):
        return "X2-T", "XtremIO 砖盘容量 SKU"
    mm = re.match(r"(TS50(?:12|24|36|48|60))-RP-", m)
    if mm:
        return mm.group(1), "火蓝盘位平台+容量配置"
    if m.startswith("FA-X20R2"):
        return "FA-X20R2-ETH", "Pure 容量后缀"
    if m.startswith("DXi V1000"):
        return "DXi V1000", "Quantum 容量后缀"
    if m.startswith("StorCenter px4-300d"):
        return "StorCenter px4-300d", "容量括号配置"
    return f"UNMAPPED:{m}", "待人工"


def _style_header(ws, ncols: int) -> None:
    for c in range(1, ncols + 1):
        cell = ws.cell(1, c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = WRAP


def _autosize(ws, max_width: int = 44) -> None:
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        width = 12
        for cell in col[:100]:
            width = min(max_width, max(width, min(len(str(cell.value or "")) + 2, max_width)))
        ws.column_dimensions[letter].width = width


def _write_sheet(ws, headers: List[str], rows: List[List[Any]]) -> None:
    for i, h in enumerate(headers, 1):
        ws.cell(1, i, h)
    for r_i, row in enumerate(rows, 2):
        for c_i, val in enumerate(row, 1):
            cell = ws.cell(r_i, c_i, val)
            cell.font = CELL_FONT
            cell.alignment = WRAP
    _style_header(ws, len(headers))
    _autosize(ws)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(1, len(rows)+1)}"


def main() -> None:
    db = SessionLocal()
    ctx = load_storage_context(db)

    rows = db.execute(text("""
      SELECT id, seq_no, standard_id, manufacturer, series, model, category_3, storage_family,
             template_id, original_price, classify_basis, rack_units, max_drives, cache_gb,
             media_type, max_controllers, is_archived, alias, verify_status
      FROM storage_device
      WHERE model ~* '([[:digit:]]+(\\.[[:digit:]]+)?[[:space:]]*TB|全闪存[[:digit:]]|混合[[:digit:]]|硬盘[[:digit:]])'
        AND model !~* 'FlashSystem 5015|FlashSystem 5045'
      ORDER BY id
    """)).mappings().all()

    # also treat PowerScale *PB* rows as capacity-named for A2000/A3000 merge completeness
    extra_pb = db.execute(text("""
      SELECT id, seq_no, standard_id, manufacturer, series, model, category_3, storage_family,
             template_id, original_price, classify_basis, rack_units, max_drives, cache_gb,
             media_type, max_controllers, is_archived, alias, verify_status
      FROM storage_device
      WHERE manufacturer ILIKE '%戴尔%'
        AND model ~* 'PowerScale A(2000|3000)\\(.*PB\\)'
        AND id NOT IN :ids
    """), {"ids": tuple(r["id"] for r in rows) or (0,)}).mappings().all()
    all_cap = list(rows) + list(extra_pb)

    merge_rows: List[List[Any]] = []
    cfg_rows: List[List[Any]] = []
    by_platform: Dict[str, List[dict]] = {}

    for r in all_cap:
        plat, reason = map_capacity_to_platform(r["model"], r["manufacturer"])
        by_platform.setdefault(plat, []).append(dict(r))
        d = db.get(StorageDevice, r["id"])
        price = ctx.compute_device(d) if d else {}
        plan = PLATFORM_PLAN.get(plat, {})
        merge_rows.append([
            plan.get("priority", 9),
            r["manufacturer"],
            r["id"],
            r["seq_no"],
            r["standard_id"],
            r["model"],
            plat,
            reason,
            f"alias→{plat}; is_archived=true; archive_reason=官网/价目示例配置，已并入 {plat} 别名",
            r["template_id"],
            plan.get("template_id"),
            r["storage_family"],
            plan.get("storage_family"),
            r["max_drives"],
            plan.get("max_drives"),
            r["cache_gb"],
            plan.get("cache_gb"),
            r["original_price"],
            price.get("standard_price"),
            price.get("full_price"),
            "否（本轮只出预览）",
        ])
        # configurator candidate: keep capacity string as config label
        cfg_rows.append([
            plat,
            r["model"],
            r["media_type"],
            r["max_drives"],
            r["cache_gb"],
            r["original_price"],
            "容量/盘规格留给配置器；本轮不接入",
            plan.get("source", ""),
        ])

    platform_rows: List[List[Any]] = []
    tier_rows: List[List[Any]] = []

    # existing platforms lookup
    existing = {
        d.model: d
        for d in db.query(StorageDevice).filter(StorageDevice.is_archived.is_(False)).all()
    }

    for plat, plan in sorted(PLATFORM_PLAN.items(), key=lambda x: (x[1].get("priority", 9), x[0])):
        caps = by_platform.get(plat, [])
        if not caps and plat not in ("FlashSystem 7300", "FlashSystem 9500"):
            # still show IBM platforms even if only via caps
            pass
        ex = existing.get(plan.get("existing_model") or plat)
        before_std = before_full = before_tpl = None
        if ex:
            pr = ctx.compute_device(ex)
            before_std, before_full, before_tpl = pr.get("standard_price"), pr.get("full_price"), ex.template_id
        # simulate after on existing or temp
        after_std = after_full = None
        if ex:
            snap = {k: getattr(ex, k) for k in (
                "template_id", "storage_family", "media_type", "rack_units",
                "max_drives", "cache_gb", "max_controllers", "classify_basis",
            )}
            for k in snap:
                if k in plan and plan[k] is not None:
                    setattr(ex, k, plan[k])
            pr = ctx.compute_device(ex)
            after_std, after_full = pr.get("standard_price"), pr.get("full_price")
            for k, v in snap.items():
                setattr(ex, k, v)
        else:
            tmp = StorageDevice(
                manufacturer=caps[0]["manufacturer"] if caps else "国际商业机器/IBM",
                series=caps[0]["series"] if caps else "",
                model=plat,
                category_3="SAN存储",
                storage_family=plan.get("storage_family") or "全闪阵列",
                template_id=plan.get("template_id"),
                original_price=200000,
                rack_units=plan.get("rack_units"),
                max_drives=plan.get("max_drives"),
                cache_gb=plan.get("cache_gb"),
                media_type=plan.get("media_type"),
                max_controllers=plan.get("max_controllers") or 2.0,
                is_archived=False,
                bom_complete=True,
            )
            if plan.get("template_id"):
                pr = ctx.compute_device(tmp)
                after_std, after_full = pr.get("standard_price"), pr.get("full_price")

        aliases = ";".join(c["model"] for c in caps)
        platform_rows.append([
            plan.get("priority", 9),
            plat,
            plan.get("action"),
            bool(ex),
            ex.id if ex else None,
            ex.standard_id if ex else None,
            before_tpl,
            plan.get("template_id"),
            before_std,
            before_full,
            after_std,
            after_full,
            plan.get("rack_units"),
            plan.get("max_drives"),
            plan.get("cache_gb"),
            plan.get("media_type"),
            aliases,
            len(caps),
            plan.get("classify_basis"),
            plan.get("tier_note"),
            plan.get("source"),
        ])
        tier_rows.append([
            plan.get("priority", 9),
            plat,
            plan.get("template_id"),
            after_std,
            plan.get("tier_note"),
            "预览价；写库前再核对同系列单调性",
        ])

    # tier monotonicity check for IBM
    ibm_order = ["FlashSystem 5200", "FlashSystem 7300", "FlashSystem 9500"]
    ibm_prices = {r[1]: r[10] for r in platform_rows if r[1] in ibm_order}
    mono_notes = []
    for a, b in zip(ibm_order, ibm_order[1:]):
        pa, pb = ibm_prices.get(a), ibm_prices.get(b)
        if pa is not None and pb is not None:
            ok = pb >= pa
            mono_notes.append([a, pa, b, pb, "OK" if ok else "违规：低档不低于高档", pb / pa if pa else None])

    notes = [
        ["项目", "内容"],
        ["范围", f"容量名型号 {len(rows)} 条（5015/5045 已写库归档的不含）；另附 PowerScale *PB* 容量行 {len(extra_pb)} 条便于 A2000/A3000 一并规划"],
        ["本轮", "只出预览，不写库、不改 device_spec_product"],
        ["IBM", "5200 无平台→新建 T-AFA-M 1U12；7300 保留 T-AFA-ENT；9500 建议升 T-AFA-ULTRA（现 ENT 与 7300 价粘连）"],
        ["Dell", "PowerScale A200/A2000/A300/A3000 去容量建平台；X2-R/X2-T 去盘容量后缀"],
        ["火蓝", "按盘位建 TS5012/24/36/48/60 平台；TS5060-720TB 纠正离开 T-NAS-RACK"],
        ["定价关系", "平台价按官方档位；同品牌不得低档贵过高档（见「档位校验」）"],
        ["配置器", "容量/盘规格进候选表，不接入"],
    ]

    wb = Workbook()
    ws0 = wb.active
    ws0.title = "说明"
    for r_i, row in enumerate(notes, 1):
        for c_i, val in enumerate(row, 1):
            cell = ws0.cell(r_i, c_i, val)
            cell.font = Font(name="Arial", bold=(r_i == 1 or c_i == 1), size=10)
            cell.alignment = WRAP
    ws0.column_dimensions["A"].width = 16
    ws0.column_dimensions["B"].width = 96

    ws1 = wb.create_sheet("平台规划")
    _write_sheet(ws1, [
        "优先级", "平台型号", "动作", "库中已存在", "现id", "现standard_id",
        "模板前", "模板后", "标准价前", "满配价前", "标准价后(预览)", "满配价后(预览)",
        "U", "max_drives", "cache_gb", "media", "拟alias", "容量行数",
        "classify_basis", "档位说明", "来源",
    ], platform_rows)

    ws2 = wb.create_sheet("容量行归并去向")
    _write_sheet(ws2, [
        "优先级", "厂商", "id", "seq_no", "standard_id", "容量型号", "并入平台", "归并理由",
        "拟动作", "现模板", "平台模板", "现家族", "平台家族",
        "现max_drives", "平台max_drives", "现cache", "平台cache",
        "original_price", "现标准价", "现满配价", "本轮写库",
    ], sorted(merge_rows, key=lambda x: (x[0], x[1], x[5])))

    ws3 = wb.create_sheet("配置器候选")
    _write_sheet(ws3, [
        "平台型号", "容量/配置名", "介质", "盘位(现)", "缓存(现)", "original_price", "备注", "来源",
    ], cfg_rows)

    ws4 = wb.create_sheet("档位校验")
    _write_sheet(ws4, [
        "低档平台", "预览标准价", "高档平台", "预览标准价", "结果", "高/低比",
    ], mono_notes)

    ws5 = wb.create_sheet("按品牌汇总")
    from collections import Counter
    c = Counter(r["manufacturer"] for r in all_cap)
    _write_sheet(ws5, ["manufacturer", "条数"], [[k, v] for k, v in c.most_common()] + [["合计", len(all_cap)]])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    db.close()
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes) caps={len(all_cap)} platforms={len(platform_rows)}")
    for row in mono_notes:
        print("tier", row)


if __name__ == "__main__":
    main()

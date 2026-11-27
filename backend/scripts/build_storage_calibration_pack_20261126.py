#!/usr/bin/env python3
"""生成任务 11：存储设备全量规格参数与价格校准采集任务包。

输出至 pilot/采集任务_20261126/：
  - 11_存储设备规格参数与价格校准采集.xlsx（4 个工作表：全量设备规格采集、待校准部件单价、44模板代表整机校准样本、跨品类与异常核查）
  - 11_存储设备规格参数与价格校准采集_采集标准.md
  - 11_存储设备规格参数与价格校准采集_任务说明.md
  - 11_存储设备校准采集_evidence/
"""
from __future__ import annotations

import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal
from app.models.device_spec import DeviceSpecProduct
from app.models.storage_pricing import StorageDevice, StoragePricingPart, StoragePricingTemplate
from app.storage_pricing.engine import load_storage_context

OUT_DIR = ROOT / "pilot" / "采集任务_20261126"
XLSX_OUT = OUT_DIR / "11_存储设备规格参数与价格校准采集.xlsx"
STD_MD = OUT_DIR / "11_存储设备规格参数与价格校准采集_采集标准.md"
TASK_MD = OUT_DIR / "11_存储设备规格参数与价格校准采集_任务说明.md"
EVIDENCE_DIR = OUT_DIR / "11_存储设备校准采集_evidence"


def style_sheet(ws, readonly_cols: int, input_cols: int, widths: list[int] | None = None):
    fill_ro = PatternFill("solid", fgColor="1F4E78")
    fill_in = PatternFill("solid", fgColor="2F5597")
    fill_src = PatternFill("solid", fgColor="BF8F00")
    font_hdr = Font(bold=True, color="FFFFFF", size=10)

    total_cols = ws.max_column
    for c in range(1, total_cols + 1):
        cell = ws.cell(1, c)
        cell.font = font_hdr
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        if c <= readonly_cols:
            cell.fill = fill_ro
        elif c <= readonly_cols + input_cols:
            cell.fill = fill_in
        else:
            cell.fill = fill_src
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "E2"
    ws.auto_filter.ref = f"A1:{get_column_letter(total_cols)}{ws.max_row}"
    if widths:
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    db = SessionLocal()
    try:
        ctx = load_storage_context(db)
        devices = db.query(StorageDevice).order_by(StorageDevice.seq_no, StorageDevice.id).all()
        spec_field_counts = {
            pid: int(fc or 0)
            for pid, fc in db.query(DeviceSpecProduct.id, DeviceSpecProduct.field_count).all()
        }

        wb = openpyxl.Workbook()

        # ------------------------------------------------------------------
        # Sheet A: 全量存储设备规格参数采集表（3,412 台有效存储设备）
        # ------------------------------------------------------------------
        ws_a = wb.active
        ws_a.title = "A_全量设备规格参数采集"
        ws_a.append([
            # 只读标识列 (11)
            "序号", "标准ID", "优先级", "厂商", "设备系列", "设备型号",
            "当前报价族", "当前模板ID", "规格库已有字段数", "原整机价(元)", "当前标配价(元)", "标配/原价比值",
            # 待采集规格列 (10)
            "机架高度(U)/形态", "核实设备子类", "控制器/引擎数", "标准/最大缓存(GB)",
            "本机盘位数与规格(如4U48盘)", "介质类型(全NVMe/全SAS/混闪/NL-SAS/LTO)",
            "端口数与速率(交换机必填)", "驱动器数/槽位数(带库必填)", "发布年份/EOS/EOSL", "官方规格原文摘要",
            # 强制出处列 (5)
            "采集状态", "来源分级(A/B/C)", "官方出处URL(必填)", "证据存档文件名", "采集备注",
        ])

        p_counts = Counter()
        active_computed = []
        archived_rows = []
        anomaly_rows = []

        for d in devices:
            res = ctx.compute_device(d)
            if d.is_archived:
                archived_rows.append((d, res))
                continue
            fc = spec_field_counts.get(d.spec_product_id, 0) if d.spec_product_id else 0
            ratio = res["price_ratio"]
            orig = d.original_price or 0.0

            # 优先级判定：P1（偏差>=2x或<=0.5x，或原价>=100万，或规格库0字段），P2（盘位/端口敏感品类），P3（其余）
            reasons = []
            if ratio is not None and (ratio >= 2.0 or ratio <= 0.5):
                reasons.append("价格偏差>=2x")
            if orig >= 1_000_000:
                reasons.append("百万级高价值")
            if fc == 0:
                reasons.append("规格库空白")

            if reasons:
                prio = "P1"
            elif res["storage_family"] in ("存储扩展柜", "SAN交换机", "IB交换机", "全闪阵列", "分布式存储", "备份一体机"):
                prio = "P2"
            else:
                prio = "P3"
            p_counts[prio] += 1
            active_computed.append((prio, d, res, fc, "; ".join(reasons)))

            if ratio is not None and (ratio >= 5.0 or ratio <= 0.2):
                anomaly_rows.append((d, res))

        # 按 P1 -> P2 -> P3，同优先级内按原价降序排列
        prio_ord = {"P1": 0, "P2": 1, "P3": 2}
        active_computed.sort(key=lambda x: (prio_ord[x[0]], -(x[1].original_price or 0), x[1].seq_no or 0))

        for idx, (prio, d, res, fc, reason_str) in enumerate(active_computed, start=1):
            ws_a.append([
                idx, d.standard_id, prio, d.manufacturer, d.series, d.model,
                res["storage_family"], res["template_id"], fc,
                d.original_price, res["standard_price"], res["price_ratio"],
                "", "", "", "", "", "", "", "", "", "",
                "", "", "", "", reason_str,
            ])

        style_sheet(ws_a, readonly_cols=12, input_cols=10, widths=[
            7, 12, 8, 22, 18, 26, 12, 15, 13, 13, 13, 11,
            15, 15, 14, 15, 24, 22, 18, 18, 16, 26,
            12, 13, 28, 24, 24,
        ])

        # ------------------------------------------------------------------
        # Sheet B: 待校准核心部件与底座单价（全部推算待校准 + 高单价底座）
        # ------------------------------------------------------------------
        ws_b = wb.create_sheet("B_待校准部件与底座单价")
        ws_b.append([
            # 只读 (8)
            "序号", "优先级", "部件PN", "部件类", "部件说明", "乘品牌系数", "当前系统单价(元)", "当前价格性质",
            # 待采集 (6)
            "核实新品单价(原币)", "币种", "折合人民币含税(元)", "是否含商业软件许可", "配置/规格口径说明", "与当前价差异说明",
            # 强制出处 (5)
            "采集状态", "来源分级(A/B/C)", "官方出处URL(必填)", "证据存档文件名", "备注",
        ])

        parts = db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order).all()
        part_items = []
        for pt in parts:
            price = ctx.part_prices.get(pt.pn, 0.0)
            if pt.price_nature == "推算待校准" or (pt.apply_brand_coef and price >= 100_000) or pt.pn in ("STO-LTO-DRV", "STO-SSD-NVME384", "STO-SSD-SAS384", "STO-HDD-NLSAS8"):
                pr = "P1" if (pt.price_nature == "推算待校准" or price >= 300_000) else "P2"
                part_items.append((pr, pt, price))
        part_items.sort(key=lambda x: (0 if x[0] == "P1" else 1, -x[2]))

        for idx, (pr, pt, price) in enumerate(part_items, start=1):
            ws_b.append([
                idx, pr, pt.pn, pt.part_class, pt.description,
                "是(底座)" if pt.apply_brand_coef else "否(通用)",
                round(price, 2), pt.price_nature,
                "", "CNY", "", "", "", "",
                "", "", "", "", pt.price_source or "",
            ])
        style_sheet(ws_b, readonly_cols=8, input_cols=6, widths=[
            7, 8, 18, 12, 28, 11, 15, 13,
            16, 8, 16, 16, 22, 20,
            12, 13, 28, 24, 24,
        ])

        # ------------------------------------------------------------------
        # Sheet C: 44 套标准配置模板代表整机参考价校准样本
        # ------------------------------------------------------------------
        ws_c = wb.create_sheet("C_代表整机参考价校准样本")
        ws_c.append([
            # 只读 (10)
            "序号", "优先级", "模板ID", "报价族", "模板名称", "代表标准ID", "厂商", "代表型号", "当前标配参考价(元)", "原整机价(元)",
            # 待采集 (6)
            "实采整机新品价(原币)", "币种", "折合人民币含税(元)", "实际配置原文(控制器/缓存/盘数/U数)", "是否含商业软件/维保", "报价年份",
            # 强制出处 (5)
            "采集状态", "来源分级(A/B/C)", "官方出处URL(必填)", "证据存档文件名", "备注",
        ])

        by_tpl = defaultdict(list)
        for _, d, res, fc, _ in active_computed:
            if res["template_id"]:
                by_tpl[res["template_id"]].append((d, res))

        sample_rows = []
        for tpl in db.query(StoragePricingTemplate).order_by(StoragePricingTemplate.sort_order).all():
            cands = by_tpl.get(tpl.template_id, [])
            if not cands:
                continue
            # 优先选一线主流厂商、有原价的代表型号，每模板最多选 2 台
            cands_sorted = sorted(
                cands,
                key=lambda x: (
                    0 if any(k in x[0].manufacturer for k in ("戴尔", "华为", "IBM", "惠普", "NetApp", "日立", "博科", "思科", "浪潮", "群晖")) else 1,
                    -(x[0].original_price or 0),
                ),
            )
            picked = []
            seen_mfr = set()
            for item in cands_sorted:
                if item[0].manufacturer not in seen_mfr:
                    picked.append(item)
                    seen_mfr.add(item[0].manufacturer)
                if len(picked) >= 2:
                    break
            for d, res in picked:
                pr = "P1" if (res["standard_price"] or 0) >= 300_000 or tpl.family in ("存储扩展柜", "全闪阵列", "备份一体机", "分布式存储") else "P2"
                sample_rows.append((pr, tpl, d, res))

        for idx, (pr, tpl, d, res) in enumerate(sample_rows, start=1):
            ws_c.append([
                idx, pr, tpl.template_id, tpl.family, tpl.name, d.standard_id, d.manufacturer, d.model,
                res["standard_price"], d.original_price,
                "", "CNY", "", "", "", "",
                "", "", "", "", tpl.standard_config or "",
            ])
        style_sheet(ws_c, readonly_cols=10, input_cols=6, widths=[
            7, 8, 15, 12, 18, 12, 22, 24, 15, 13,
            16, 8, 16, 30, 16, 10,
            12, 13, 28, 24, 28,
        ])

        # ------------------------------------------------------------------
        # Sheet D: 跨品类与极端异常原价核查清单
        # ------------------------------------------------------------------
        ws_d = wb.create_sheet("D_跨品类与极端异常核查")
        ws_d.append([
            "序号", "异常类型", "标准ID", "厂商", "设备型号", "原三级分类", "当前模板ID", "原整机价(元)", "当前标配价(元)", "比值",
            "核实真实定位/形态", "核实新品目录价(元)", "建议处理(保留/改模板/移出)",
            "采集状态", "来源分级(A/B/C)", "官方出处URL(必填)", "证据存档文件名", "备注",
        ])
        d_idx = 0
        for d, res in archived_rows:
            d_idx += 1
            ws_d.append([d_idx, "跨品类非存储归档", d.standard_id, d.manufacturer, d.model, d.category_3, None, d.original_price, None, None, "", "", "", "", "", "", "", d.archive_reason or ""])
        for d, res in sorted(anomaly_rows, key=lambda x: -(x[1]["price_ratio"] or 0)):
            d_idx += 1
            kind = "标配>=5x原价(疑似历史残值或旧型号)" if (res["price_ratio"] or 0) >= 5.0 else "标配<=0.2x原价(疑似超大集群/特殊高配)"
            ws_d.append([d_idx, kind, d.standard_id, d.manufacturer, d.model, d.category_3, res["template_id"], d.original_price, res["standard_price"], res["price_ratio"], "", "", "", "", "", "", "", d.original_remark or ""])
        style_sheet(ws_d, readonly_cols=10, input_cols=3, widths=[
            7, 26, 12, 22, 24, 12, 15, 13, 13, 9,
            22, 15, 20,
            12, 13, 28, 24, 24,
        ])

        wb.save(XLSX_OUT)

        # ------------------------------------------------------------------
        # 写入采集标准.md 与 任务说明.md
        # ------------------------------------------------------------------
        p1_parts = sum(1 for x in part_items if x[0] == "P1")
        p1_samples = sum(1 for x in sample_rows if x[0] == "P1")

        std_text = f"""# 任务 11：存储设备全量规格参数与价格校准采集标准

- 创建日期：2026-11-26
- 对应工作簿：`11_存储设备规格参数与价格校准采集.xlsx`
- 证据归档目录：`11_存储设备校准采集_evidence/`
- 覆盖范围：
  - **Sheet A**：全量有效存储设备规格参数采集（共 **{len(active_computed):,}** 台：P1={p_counts['P1']:,} / P2={p_counts['P2']:,} / P3={p_counts['P3']:,}），确保**每台设备的机架高度(U)、真实盘位数、控制器/引擎数、端口数、介质类型均有官方出处**（彻底杜绝如 `NetApp DS-4486` 4U48盘误判为 2U24盘的问题）。
  - **Sheet B**：核心待校准部件与底座单价（共 **{len(part_items)}** 项，其中 P1={p1_parts}）。
  - **Sheet C**：44 套标准配置模板代表整机校准样本（共 **{len(sample_rows)}** 台，其中 P1={p1_samples}）。
  - **Sheet D**：跨品类非存储设备（{len(archived_rows)} 台）与极端比值异常型号（{len(anomaly_rows)} 台）核查清单。

---

## 一、规格参数采集核心口径（Sheet A 必须严格遵守）

1. **禁止凭型号数字盲猜，必须查官方 Datasheet / QuickSpecs / 硬件安装手册**：
   - **典型反例警示**：`NetApp DS-4486` 是 **4U 机箱、24 个双盘托架共 48 块 3.5" 盘**，不是 2U24 盘；`Oracle SG-XTAPDAT72-D2` 是单台 DAT72 磁带机，不是 72 驱带库；`群晖 DS1821+` 本机 8 盘位（18 为加扩展柜上限）。
2. **各报价族必填关键维度**：
   - **混合/全闪阵列**：机架高度(U)、单/双/多控（引擎数）、标配/最大缓存(GB)、控制框本机盘位数与盘规格（2.5"/3.5"）、介质类型（全NVMe / 全SAS SSD / 混闪）。
   - **存储扩展柜（JBOD/DAE）**：机架高度(U)（如 2U / 3U / 4U / 5U）、满配盘位数与盘尺寸（如 `2U12×3.5"` / `2U24×2.5"` / `4U24×3.5"` / `4U48×3.5"` / `4U60×3.5"` / `4U92×3.5"`）。
   - **SAN / IB 交换机与导向器**：机架高度(U)、固定端口数或机框槽位数、支持速率代际（8G/16G/32G/64G FC 或 FDR/EDR/HDR/NDR IB）。
   - **磁带库与磁带机**：机架高度(U)、标配/最大驱动器数（必须区分「槽位数」与「驱动器数」）、支持 LTO 代际。
   - **分布式存储 / 备份一体机 / VTL**：明确是**单节点**还是**多节点起步集群**、单节点 U 数与盘位、或 VTL 机头引擎数与标配扩展柜数。
   - **桌面/机架 NAS & 视频存储**：明确是桌面式还是机架式（U 数）、本机原生盘位数（不含外接扩展柜）。
3. **生命周期与出处**：尽量同步核实 `发布年份 / EOS / EOSL`，并填写**官方出处 URL**与**本地证据文件名**。

---

## 二、价格校准采集口径（Sheet B / C / D，与主机任务 10 保持一致）

1. **三价分离（D-065）**：统一采集**「市场价（新品等效价）」**（在售机型采当前新品公开/中标价；停产机型采上市或最后在售时目录价/历史中标价）。**严禁**用二手拆机/翻新价冒充新品价。
2. **软硬分离**：旗舰阵列（PowerMax / Dorado 18000 / VSP 5000 / DS8900）、分布式存储、备份一体机/VTL、存储网关必须明确标注是否含商业软件许可。
3. **汇率与税费**：美元目录价保留原币，折合人民币含税按 `原美元 × 7.10 × 1.13 = 原美元 × 8.023` 换算；国内政企中标价直接填含税人民币。

---

## 三、来源分级与拒收红线

| 级别 | 认可来源 | 验收态度 |
|---|---|---|
| **A 级** | ① 厂商官方 Datasheet / QuickSpecs / Hardware Universe / 官网产品页 / 官方价目表 PDF<br>② 中国政府采购网（ccgp.gov.cn）、公共资源交易中心、央企/金融招投标中标公告原文 | **直接采纳** |
| **B 级** | 厂商授权总代、政采商城、CDW / Insight / SHI / 京东政企等带完整规格或报价的页面 | **采纳** |
| **C 级** | 权威行业参数库或 ≥2 个独立技术媒体互证 | **参考采纳（仅限已停产无官网老机型）** |
| **D 级** | 无出处链接、AI 凭型号猜测、论坛口水帖、二手电商拆机价冒充新品价 | **一律拒收退回** |

### 强制验收红线
1. **无出处不入库**：每条「已核实」记录必须同时具备 **有效 URL** + **本地存档文件**（PDF / 网页截图 PNG / HTML），存入 `11_存储设备校准采集_evidence/`，命名规则：`{{标准ID}}_{{型号简称}}_{{YYYYMMDD}}.{{ext}}`。
2. **严禁编造**：查不到的老旧停产型号如实填「官方已下架无资料」，不得猜测 U 数或盘位。
3. **分波次交付**：优先完成 **Sheet A 全部 P1（{p_counts['P1']:,} 台） + Sheet B 全部 P1（{p1_parts} 项） + Sheet C 全部 P1（{p1_samples} 台）**，再推进 P2 / P3。
"""

        task_text = f"""# 任务 11：存储设备规格参数与价格校准采集 — 任务分发说明

## 任务目标
为系统内全部 **{len(active_computed):,} 台** 有效存储设备补齐**有官方出处的硬件规格参数**（U 数、真实盘位、控制器/引擎数、端口数、介质类型、生命周期），并校准 **{len(part_items)} 个** 核心底座/部件单价及 **{len(sample_rows)} 台** 模板代表整机参考价，彻底消除因缺少官方规格导致的模板错挂（例如 `NetApp DS-4486` 实际为 4U 48盘高密扩展柜而非 2U24盘）。

## 交付清单
1. 填报完成的工作簿：`11_存储设备规格参数与价格校准采集_结果_YYYY-MM-DD.xlsx`（请保留前段蓝色只读列与标准ID，便于自动化回灌与校验）。
2. 证据归档目录：`11_存储设备校准采集_evidence/`（按 `{{标准ID}}_{{型号简称}}_{{YYYYMMDD}}.{{ext}}` 命名）。
3. 简短总结报告（列明 P1/P2/P3 完成率、发现的模板错挂重点清单、需新增模板建议）。

## 建议执行顺序（分波次并行）
- **第一波（最高优先级）**：
  1. Sheet B 全部 **P1（{p1_parts} 项）** 高端引擎/许可/底座单价；
  2. Sheet C 全部 **P1（{p1_samples} 台）** 模板代表整机校准样本；
  3. Sheet A 全部 **P1（{p_counts['P1']:,} 台）**（含价格偏差 `≥2×`、百万级旗舰、规格库空白设备）；
  4. Sheet D 全部 **{len(archived_rows) + len(anomaly_rows)} 台** 跨品类与极端异常设备核查。
- **第二波**：Sheet A 全部 **P2（{p_counts['P2']:,} 台）**（扩展柜、SAN/IB 交换机、全闪、分布式、备份一体机）。
- **第三波**：Sheet A 全部 **P3（{p_counts['P3']:,} 台）**（常规混合阵列、磁带、NAS 补齐官方规格出处）。

## 验收与回灌流程
采集完成后交回结果表与证据目录，我将运行自动校验脚本检查：① URL 与证据文件完整性；② U 数/盘位/端口与当前模板冲突清单；③ 一键回灌至 `storage_device`、`device_spec_product` 与 `storage_pricing_part` 并重算全库价格。
"""

        STD_MD.write_text(std_text, encoding="utf-8")
        TASK_MD.write_text(task_text, encoding="utf-8")

        print(f"Generated Excel: {XLSX_OUT} ({XLSX_OUT.stat().st_size:,} bytes)")
        print(f"  Sheet A (全量规格): {len(active_computed)} rows (P1={p_counts['P1']}, P2={p_counts['P2']}, P3={p_counts['P3']})")
        print(f"  Sheet B (部件单价): {len(part_items)} rows (P1={p1_parts})")
        print(f"  Sheet C (代表整机): {len(sample_rows)} rows (P1={p1_samples})")
        print(f"  Sheet D (异常核查): {len(archived_rows) + len(anomaly_rows)} rows (archived={len(archived_rows)}, anomaly={len(anomaly_rows)})")
        print(f"Generated Docs: {STD_MD.name}, {TASK_MD.name}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

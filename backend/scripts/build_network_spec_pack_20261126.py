#!/usr/bin/env python3
"""生成任务 12：网络设备（14,059 台）全量规格参数采集与核实任务包（Spec-First）。

输出至 pilot/采集任务_20261126/：
  - 12_网络设备全量规格参数采集.xlsx（6 个工作表：总览 + 5 大品类专属结构化采集表，含已有规格预抽取）
  - 12_网络设备全量规格参数采集_采集标准.md
  - 12_网络设备全量规格参数采集_任务说明.md
  - 12_网络设备规格采集_evidence/
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal

OUT_DIR = ROOT / "pilot" / "采集任务_20261126"
XLSX_OUT = OUT_DIR / "12_网络设备全量规格参数采集.xlsx"
STD_MD = OUT_DIR / "12_网络设备全量规格参数采集_采集标准.md"
TASK_MD = OUT_DIR / "12_网络设备全量规格参数采集_任务说明.md"
EVIDENCE_DIR = OUT_DIR / "12_网络设备规格采集_evidence"

ENTERPRISE_MFRS = (
    "新华三", "华为", "思科", "锐捷", "中兴", "瞻博", "Juniper", "迈普",
    "F5", "深信服", "A10", "Radware", "Arista", "Citrix", "迪普", "神州数码", "博达", "烽火",
)

KEY_SPEC_FIELDS = (
    "Form factor", "产品定位", "固定端口", "Ports", "端口", "上行", "Uplink",
    "PoE", "交换容量", "Switching Capacity", "包转发率", "电源", "Power", "规格说明", "规格原文行",
)


def style_sheet(ws, readonly_cols: int, input_cols: int, widths: list[int]):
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
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def sanitize_excel_str(s: str) -> str:
    if not s:
        return ""
    # Strip illegal XML control chars
    return "".join(ch for ch in s if ord(ch) >= 32 or ch in "\t\n\r")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    db = SessionLocal()
    try:
        # 1. Load network devices from device_inventory
        inv_rows = db.execute(text("""
            SELECT id, manufacturer, device_series, model_number, tertiary_category,
                   device_price, rack_height_u, remarks
            FROM device_inventory
            WHERE secondary_category = '网络设备'
            ORDER BY id
        """)).fetchall()

        # 2. Load existing network spec products & compact spec summaries
        spec_prods = db.execute(text("""
            SELECT id, model, field_count
            FROM device_spec_product
            WHERE device_category = '网络' AND model IS NOT NULL
        """)).fetchall()
        spec_by_model = {}
        pid_to_model = {}
        for pid, m, fc in spec_prods:
            k = m.strip().lower()
            spec_by_model[k] = (pid, int(fc or 0))
            pid_to_model[pid] = k

        # Pull key spec fields in one query
        spec_snippets = defaultdict(list)
        field_rows = db.execute(text("""
            SELECT f.product_id, f.field_name, f.field_value
            FROM device_spec_field f
            JOIN device_spec_product p ON f.product_id = p.id
            WHERE p.device_category = '网络'
              AND f.field_name = ANY(:names)
              AND f.field_value IS NOT NULL AND f.field_value <> ''
        """), {"names": list(KEY_SPEC_FIELDS)}).fetchall()
        for pid, fname, fval in field_rows:
            if len(spec_snippets[pid]) < 6:
                val_s = str(fval).replace("\n", " ").strip()[:60]
                spec_snippets[pid].append(f"{fname}:{val_s}")

        # 3. Categorize & prioritize all 14,059 rows
        sheets_data = defaultdict(list)
        stats_cat_prio = defaultdict(Counter)
        stats_cat_blank = Counter()
        total_prio = Counter()

        for seq, (did, mfr, series, model, cat3, price, rack_u, remark) in enumerate(inv_rows, start=1):
            mfr_s = str(mfr or "").strip()
            series_s = str(series or "").strip()
            model_s = str(model or "").strip()
            cat3_s = str(cat3 or "其他网络设备").strip()
            price_f = float(price or 0.0)
            u_val = int(rack_u) if rack_u and rack_u > 0 else None

            sp_info = spec_by_model.get(model_s.lower())
            sp_pid, sp_fc = sp_info if sp_info else (None, 0)
            snippet = sanitize_excel_str(" | ".join(spec_snippets.get(sp_pid, []))[:200]) if sp_pid else ""

            is_ent_mfr = any(k in mfr_s for k in ENTERPRISE_MFRS)
            if price_f >= 50_000 or (is_ent_mfr and price_f >= 15_000 and sp_fc == 0) or cat3_s in ("负载均衡", "光传送"):
                prio = "P1"
            elif price_f >= 3_000 or (is_ent_mfr and cat3_s in ("以太网交换机", "路由器", "无线网络设备")):
                prio = "P2"
            else:
                prio = "P3"

            total_prio[prio] += 1
            stats_cat_prio[cat3_s][prio] += 1
            if sp_fc == 0:
                stats_cat_blank[cat3_s] += 1

            std_id = f"NET-{seq:05d}"
            item = {
                "std_id": std_id,
                "inv_id": did,
                "prio": prio,
                "mfr": sanitize_excel_str(mfr_s),
                "series": sanitize_excel_str(series_s),
                "model": sanitize_excel_str(model_s),
                "cat3": cat3_s,
                "price": price_f,
                "rack_u": u_val,
                "sp_fc": sp_fc,
                "snippet": snippet,
                "remark": sanitize_excel_str(str(remark or "").strip()[:80]),
            }

            if cat3_s == "以太网交换机":
                sheets_data["A_以太网交换机"].append(item)
            elif cat3_s == "路由器":
                sheets_data["B_路由器"].append(item)
            elif cat3_s == "无线网络设备":
                sheets_data["C_无线网络设备"].append(item)
            elif cat3_s == "负载均衡":
                sheets_data["D_负载均衡"].append(item)
            else:
                sheets_data["E_程控与光传输及其他"].append(item)

        prio_ord = {"P1": 0, "P2": 1, "P3": 2}
        for k in sheets_data:
            sheets_data[k].sort(key=lambda x: (prio_ord[x["prio"]], -x["price"], x["inv_id"]))

        wb = openpyxl.Workbook()

        # Sheet 0: 总览与分波次统计
        ws0 = wb.active
        ws0.title = "0_总览与分波次统计"
        ws0.append(["所属采集Sheet", "原三级分类", "总台数", "P1(第一波)", "P2(第二波)", "P3(第三波)", "现有规格空白台数", "空白率"])
        cat_to_sheet = {
            "以太网交换机": "A_以太网交换机",
            "路由器": "B_路由器",
            "无线网络设备": "C_无线网络设备",
            "负载均衡": "D_负载均衡",
        }
        for cat3, cnts in sorted(stats_cat_prio.items(), key=lambda kv: -sum(kv[1].values())):
            tot = sum(cnts.values())
            bl = stats_cat_blank[cat3]
            ws0.append([
                cat_to_sheet.get(cat3, "E_程控与光传输及其他"), cat3, tot,
                cnts["P1"], cnts["P2"], cnts["P3"], bl, f"{bl/tot*100:.1f}%",
            ])
        ws0.append([
            "合计", "全部网络设备", len(inv_rows),
            total_prio["P1"], total_prio["P2"], total_prio["P3"],
            sum(stats_cat_blank.values()), f"{sum(stats_cat_blank.values())/len(inv_rows)*100:.1f}%",
        ])
        style_sheet(ws0, readonly_cols=8, input_cols=0, widths=[22, 16, 10, 12, 12, 12, 16, 10])

        # Helper to build each category sheet
        COMMON_RO = [
            "序号", "标准ID", "优先级", "厂商", "设备系列", "设备型号",
            "原三级分类", "原整机价(元)", "库内U高", "已有规格字段数", "已有规格摘要(待核实出处)",
        ]
        COMMON_SRC = [
            "采集状态", "来源分级(A/B/C)", "官方出处URL(必填)", "证据存档文件名", "采集备注",
        ]

        SHEET_SPECS = [
            ("A_以太网交换机", [
                "形态/机架高度(U)", "盒式/框式及业务槽位数", "下行固定口数与速率",
                "上行口数与速率", "是否PoE及功率(W)", "交换容量(Tbps/Gbps)",
                "包转发率(Mpps)", "电源配置(单/双冗余)", "发布年份/EOS/EOSL",
            ]),
            ("B_路由器", [
                "形态/机架高度(U)", "定位(SOHO/分支/汇聚/核心框式)", "业务槽位数(框式)",
                "转发性能/吞吐(Gbps/Mpps)", "固定WAN/LAN接口配置", "电源配置", "发布年份/EOS/EOSL",
            ]),
            ("C_无线网络设备", [
                "子类(室内AP/室外AP/面板AP/AC控制器)", "形态/安装方式或U数",
                "Wi-Fi代际与空间流(如Wi-Fi6 4x4)", "最大管理AP数(AC必填)",
                "整机速率/吞吐", "上行接口与PoE供电", "发布年份/EOS/EOSL",
            ]),
            ("D_负载均衡", [
                "形态/机架高度(U)", "L4吞吐(Gbps)", "L7吞吐(Gbps)",
                "最大并发连接数", "SSL TPS", "业务光/电接口配置",
                "是否含软件/安全模块", "发布年份/EOS/EOSL",
            ]),
            ("E_程控与光传输及其他", [
                "核实设备子类(OTN/SDH/OLT/ONU/PBX/光端机)", "形态/机架高度(U)",
                "业务槽位数/通道数", "交叉容量或最大分机/用户数",
                "接口类型与速率", "发布年份/EOS/EOSL",
            ]),
        ]

        for sname, spec_cols in SHEET_SPECS:
            ws = wb.create_sheet(sname)
            ws.append(COMMON_RO + spec_cols + COMMON_SRC)
            blank_spec = [""] * len(spec_cols)
            blank_src = [""] * len(COMMON_SRC)
            for idx, it in enumerate(sheets_data[sname], start=1):
                ws.append([
                    idx, it["std_id"], it["prio"], it["mfr"], it["series"], it["model"],
                    it["cat3"], it["price"], it["rack_u"], it["sp_fc"], it["snippet"],
                ] + blank_spec + blank_src)
            widths = [7, 12, 8, 20, 16, 24, 13, 12, 9, 12, 34] + [18] * len(spec_cols) + [12, 13, 28, 24, 22]
            style_sheet(ws, readonly_cols=len(COMMON_RO), input_cols=len(spec_cols), widths=widths)

        wb.save(XLSX_OUT)

        # Write 采集标准.md & 任务说明.md
        total_n = len(inv_rows)
        total_blank = sum(stats_cat_blank.values())
        std_md = f"""# 任务 12：网络设备（{total_n:,} 台）全量规格参数采集与核实标准（Spec-First）

- 创建日期：2026-11-26
- 对应工作簿：`12_网络设备全量规格参数采集.xlsx`
- 证据归档目录：`12_网络设备规格采集_evidence/`
- 原则：**先核实全量型号的官方硬件规格与出处，再基于真实规格归纳标准配置模板**（严禁凭型号字符猜测 U 数、槽位数、端口数或速率）。

---

## 一、覆盖规模与分表结构

| 工作表 | 覆盖品类 | 台数 | P1(第一波) | P2(第二波) | P3(第三波) |
|---|---|---:|---:|---:|---:|
| `A_以太网交换机` | 以太网交换机 | {len(sheets_data['A_以太网交换机']):,} | {stats_cat_prio['以太网交换机']['P1']:,} | {stats_cat_prio['以太网交换机']['P2']:,} | {stats_cat_prio['以太网交换机']['P3']:,} |
| `B_路由器` | 路由器 | {len(sheets_data['B_路由器']):,} | {stats_cat_prio['路由器']['P1']:,} | {stats_cat_prio['路由器']['P2']:,} | {stats_cat_prio['路由器']['P3']:,} |
| `C_无线网络设备` | 无线 AP / AC 控制器 | {len(sheets_data['C_无线网络设备']):,} | {stats_cat_prio['无线网络设备']['P1']:,} | {stats_cat_prio['无线网络设备']['P2']:,} | {stats_cat_prio['无线网络设备']['P3']:,} |
| `D_负载均衡` | 负载均衡 ADC | {len(sheets_data['D_负载均衡']):,} | {stats_cat_prio['负载均衡']['P1']:,} | {stats_cat_prio['负载均衡']['P2']:,} | {stats_cat_prio['负载均衡']['P3']:,} |
| `E_程控与光传输及其他` | 程控/光传送/光端机/光接入/物联网 | {len(sheets_data['E_程控与光传输及其他']):,} | {sum(stats_cat_prio[c]['P1'] for c in stats_cat_prio if c not in ('以太网交换机','路由器','无线网络设备','负载均衡')):,} | {sum(stats_cat_prio[c]['P2'] for c in stats_cat_prio if c not in ('以太网交换机','路由器','无线网络设备','负载均衡')):,} | {sum(stats_cat_prio[c]['P3'] for c in stats_cat_prio if c not in ('以太网交换机','路由器','无线网络设备','负载均衡')):,} |
| **合计** | **全部网络设备** | **{total_n:,}** | **{total_prio['P1']:,}** | **{total_prio['P2']:,}** | **{total_prio['P3']:,}** |

> 注：表中已对现有规格库有记录的 **{total_n - total_blank:,} 台** 预填了「已有规格摘要」参考列，采集时只需核实其准确性、补全缺失字段并补充官方出处 URL 与本地证据文件；对 **{total_blank:,} 台** 空白设备则需完整采集。

---

## 二、各品类必填硬规格口径

1. **以太网交换机（Sheet A）**：
   - 必须明确区分 **盒式（1U/2U/桌面）** 与 **框式核心（多U机箱 + 业务槽位数，如 4槽/8槽/16槽）**；
   - 必须分别写明 **下行固定口数与速率**（如 `48×1G 电`、`48×25G SFP28`）与 **上行口数与速率**（如 `4×10G SFP+`、`6×100G QSFP28`）；
   - 明确是否支持 PoE/PoE+ 及最大供电功率(W)、交换容量(Gbps/Tbps)、包转发率(Mpps)、电源冗余方式。
2. **路由器（Sheet B）**：
   - 必须明确区分 **SOHO 家用/桌面**、**企业分支盒式**、**汇聚中端** 与 **框式核心路由器（含业务槽位数）**；
   - 标明整机转发性能/吞吐（Gbps/Mpps）及固定 WAN/LAN 口规格。
3. **无线网络设备（Sheet C）**：
   - 必须明确区分 **AP**（室内吸顶/室外/面板，Wi-Fi 5/6/6E/7 及空间流如 2×2/4×4/8×8）与 **AC 无线控制器**（必填最大管理 AP 数与吞吐）。
4. **负载均衡（Sheet D）**：
   - 必填 **L4 吞吐(Gbps)、L7 吞吐(Gbps)、最大并发连接数、SSL TPS** 及业务接口规格（这是后续负载均衡定价分档的核心维度）。
5. **程控与光传输及其他（Sheet E）**：
   - 光传送（OTN/SDH/波分）必填 U 数、业务槽位数与交叉容量；光接入区分 OLT/ONU；程控交换机必填最大分机/中继路数。

---

## 三、来源分级与强制验收红线

| 级别 | 认可来源 | 验收态度 |
|---|---|---|
| **A 级** | 厂商官网产品页、官方 Datasheet / QuickSpecs / 硬件安装手册 PDF（新华三/华为/思科/锐捷/Juniper/F5 等官方站点） | **直接采纳** |
| **B 级** | 厂商授权总代/权威政采目录/海外企业 IT 分销商（CDW/Insight/SHI/中关村企业库带官方参数表） | **采纳** |
| **C 级** | ≥2 个独立技术文档或招标技术参数原文互证（仅限已停产无官网老机型） | **参考采纳** |
| **D 级** | 无链接、AI 凭型号猜测、论坛口水帖 | **一律拒收退回** |

### 强制红线
1. **无出处不入库**：每条「已核实」必须同时具备 **有效 URL** + **本地证据存档**（PDF / 截图 PNG / HTML），放入 `12_网络设备规格采集_evidence/`，命名：`{{标准ID}}_{{型号简称}}_{{YYYYMMDD}}.{{ext}}`（同系列共用一份官方 Datasheet PDF 时可复用同一证据文件名，大幅节省体积！）。
2. **严禁猜测**：查不到的老旧停产型号如实填「官方已下架无资料」；若发现非网络设备（如误录的服务器/安全防火墙/电源模块），在采集状态填「非网络待移出」并备注真实类别。
"""

        task_md = f"""# 任务 12：网络设备全量规格参数采集 — 任务分发说明

## 任务背景
本任务严格执行「**先核实全量型号的官方规格参数与出处，再基于真实规格归纳标准配置模板**」原则。库内网络设备共 **{total_n:,} 台**，现有规格库空白 **{total_blank:,} 台（{total_blank/total_n*100:.1f}%）**。

## 建议并行分工与波次
工作簿已按 5 大子类分 Sheet，可直接分配给不同采集智能体并行执行：
1. **第一波（最高优 · P1 共 {total_prio['P1']:,} 台）**：
   - 全部原价 `≥ 5 万元` 的企业级核心设备（框式交换机、高端路由器、全部负载均衡 733 台、全部光传送 200 台）；
   - 一线企业厂商（新华三/华为/思科/锐捷/中兴/Juniper/迈普/F5）原价 `≥ 1.5 万` 且规格空白的型号。
   - **第一波完成后即可先行交付**，我们将基于 P1 官方规格率先提炼企业级核心网络设备的标准配置模板！
2. **第二波（P2 共 {total_prio['P2']:,} 台）**：企业级盒式接入/汇聚交换机、分支路由器、企业级无线 AP/AC。
3. **第三波（P3 共 {total_prio['P3']:,} 台）**：3,000 元以下 SOHO/桌面非网管交换机、家用路由与光端机（支持同系列 Datasheet 批量复用证据文件）。

## 提效技巧（强烈推荐）
- 同一产品系列（如 `华为 S5735-L 全系`、`思科 Catalyst 9300 全系`、`H3C S5130S 全系`）往往共用同一份官方 Datasheet PDF：**下载 1 份系列 Datasheet PDF 存档，即可批量核实该系列几十上百个型号的 U 数、端口、PoE、交换容量与包转发率**，且来源直接达到 **A 级**！

## 交付物
1. 填报结果：`12_网络设备全量规格参数采集_结果_YYYY-MM-DD.xlsx`（保留前段标准ID `NET-00001 ~ NET-{total_n:05d}` 与只读列）。
2. 证据目录：`12_网络设备规格采集_evidence/`（可按品类分卷打包 zip）。
"""

        STD_MD.write_text(std_md, encoding="utf-8")
        TASK_MD.write_text(task_md, encoding="utf-8")

        print(f"Generated Excel: {XLSX_OUT} ({XLSX_OUT.stat().st_size:,} bytes)")
        for sname, _ in SHEET_SPECS:
            print(f"  {sname:18s}: {len(sheets_data[sname]):5d} rows")
        print(f"  Total={total_n:,} | P1={total_prio['P1']:,} | P2={total_prio['P2']:,} | P3={total_prio['P3']:,} | Blank={total_blank:,}")
        print(f"Generated Docs: {STD_MD.name}, {TASK_MD.name}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

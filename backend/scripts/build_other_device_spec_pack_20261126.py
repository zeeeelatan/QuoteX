#!/usr/bin/env python3
"""生成任务 15：其它设备（128 台）全量规格参数采集与核实任务包（Spec-First）。

覆盖 DC 硬件最后一块拼图（KVM切换器 73 + NTP时钟设备 26 + USB集线器/网络USB服务器 16 + 串口管理器 10 + SDN控制器 3）。

输出至 pilot/采集任务_20261126/：
  - 15_其它设备全量规格参数采集.xlsx（5 个工作表：总览 + 4 大品类专属结构化采集表，含已有规格预抽取）
  - 15_其它设备全量规格参数采集_采集标准.md
  - 15_其它设备全量规格参数采集_任务说明.md
  - 15_其它设备规格采集_evidence/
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
XLSX_OUT = OUT_DIR / "15_其它设备全量规格参数采集.xlsx"
STD_MD = OUT_DIR / "15_其它设备全量规格参数采集_采集标准.md"
TASK_MD = OUT_DIR / "15_其它设备全量规格参数采集_任务说明.md"
EVIDENCE_DIR = OUT_DIR / "15_其它设备规格采集_evidence"

KEY_SPEC_FIELDS = (
    "Type", "KVM Ports", "Direct", "Maximum", "Port Selection", "Ports",
    "Network", "网口", "Protocols", "CPU", "操作系统", "安装方式",
    "Power", "电源", "Power Consumption", "Dimensions (L x W x H)", "Weight", "重量", "Description",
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
    return "".join(ch for ch in s if ord(ch) >= 32 or ch in "\t\n\r")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    db = SessionLocal()
    try:
        inv_rows = db.execute(text("""
            SELECT id, manufacturer, device_series, model_number, tertiary_category,
                   device_price, rack_height_u, remarks
            FROM device_inventory
            WHERE secondary_category = '其它设备'
            ORDER BY id
        """)).fetchall()

        spec_prods = db.execute(text("""
            SELECT id, model, field_count
            FROM device_spec_product
            WHERE device_category = '其它' AND model IS NOT NULL
        """)).fetchall()
        spec_by_model = {m.strip().lower(): (pid, int(fc or 0)) for pid, m, fc in spec_prods}

        spec_snippets = defaultdict(list)
        field_rows = db.execute(text("""
            SELECT f.product_id, f.field_name, f.field_value
            FROM device_spec_field f
            JOIN device_spec_product p ON f.product_id = p.id
            WHERE p.device_category = '其它'
              AND f.field_name = ANY(:names)
              AND f.field_value IS NOT NULL AND f.field_value <> ''
        """), {"names": list(KEY_SPEC_FIELDS)}).fetchall()
        for pid, fname, fval in field_rows:
            if len(spec_snippets[pid]) < 6:
                val_s = str(fval).replace("\n", " ").strip()[:50]
                spec_snippets[pid].append(f"{fname}:{val_s}")

        cat_to_sheet = {
            "KVM切换器": "A_KVM切换器",
            "NTP时钟设备": "B_NTP时钟设备",
            "USB集线器": "C_网络USB与串口管理器",
            "串口管理器": "C_网络USB与串口管理器",
            "SDN控制器": "D_SDN控制器",
        }

        sheets_data = defaultdict(list)
        stats_cat_prio = defaultdict(Counter)
        stats_cat_blank = Counter()
        total_prio = Counter()

        for seq, (did, mfr, series, model, cat3, price, rack_u, remark) in enumerate(inv_rows, start=1):
            mfr_s = str(mfr or "").strip()
            series_s = str(series or "").strip()
            model_s = str(model or "").strip()
            cat3_s = str(cat3 or "其它设备").strip()
            price_f = float(price or 0.0)
            u_val = int(rack_u) if rack_u and rack_u > 0 else None

            sp_info = spec_by_model.get(model_s.lower())
            sp_pid, sp_fc = sp_info if sp_info else (None, 0)
            snippet = sanitize_excel_str(" | ".join(spec_snippets.get(sp_pid, []))[:220]) if sp_pid else ""

            if price_f >= 50_000 or cat3_s == "SDN控制器" or (price_f >= 20_000 and sp_fc == 0):
                prio = "P1"
            elif price_f >= 15_000:
                prio = "P2"
            else:
                prio = "P3"

            total_prio[prio] += 1
            stats_cat_prio[cat3_s][prio] += 1
            if sp_fc == 0:
                stats_cat_blank[cat3_s] += 1

            sname = cat_to_sheet.get(cat3_s, "C_网络USB与串口管理器")
            sheets_data[sname].append({
                "std_id": f"OTH-{seq:05d}",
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
            })

        prio_ord = {"P1": 0, "P2": 1, "P3": 2}
        for k in sheets_data:
            sheets_data[k].sort(key=lambda x: (prio_ord[x["prio"]], -x["price"], x["inv_id"]))

        wb = openpyxl.Workbook()

        # Sheet 0: 总览
        ws0 = wb.active
        ws0.title = "0_总览与分波次统计"
        ws0.append(["所属采集Sheet", "原三级分类", "总台数", "P1(高价值/关键)", "P2(中端主力)", "P3(常规)", "现有规格空白台数", "空白率"])
        for cat3, cnts in sorted(stats_cat_prio.items(), key=lambda kv: -sum(kv[1].values())):
            tot = sum(cnts.values())
            bl = stats_cat_blank[cat3]
            ws0.append([cat_to_sheet.get(cat3, "C_网络USB与串口管理器"), cat3, tot, cnts["P1"], cnts["P2"], cnts["P3"], bl, f"{bl/tot*100:.1f}%"])
        tot_all = len(inv_rows)
        tot_bl = sum(stats_cat_blank.values())
        ws0.append(["合计", "全部其它设备", tot_all, total_prio["P1"], total_prio["P2"], total_prio["P3"], tot_bl, f"{tot_bl/tot_all*100:.1f}%"])
        style_sheet(ws0, readonly_cols=8, input_cols=0, widths=[24, 16, 10, 14, 12, 10, 16, 10])

        COMMON_RO = [
            "序号", "标准ID", "优先级", "厂商", "设备系列", "设备型号",
            "原三级分类", "原整机价(元)", "库内U高", "已有规格字段数", "已有规格摘要(待核实出处)",
        ]
        COMMON_SRC = [
            "采集状态", "来源分级(A/B/C)", "官方出处URL(必填)", "证据存档文件名", "采集备注",
        ]

        SHEET_SPECS = [
            ("A_KVM切换器", [
                "核实子类(模拟KVM/数字IP-KVM/带LCD抽拉KVM/串口服务器错分)",
                "形态与U数(桌面/1U/2U/1U含17或19寸LCD)",
                "被管端口数(8/16/32/48/64口)",
                "并发用户数(本地+远程IP数，如1+4)",
                "视频与接口类型(RJ45 Cat5/VGA/HDMI/DP/USB)",
                "电源冗余(单电/双AC/双DC)",
                "发布年份/EOS",
            ]),
            ("B_NTP时钟设备", [
                "形态与U数(1U/2U/机框式及槽位数)",
                "授时基准源(北斗/GPS双模/GLONASS)",
                "守时晶振/原子钟(OCXO恒温/铷钟/TCXO)",
                "支持授时协议(NTP/SNTP/PTP-1588v2/IRIG-B/1PPS)",
                "授时吞吐(次/秒QPS)与授时精度(ns/μs/ms)",
                "物理网口与时间输出接口配置",
                "电源冗余(单电/双AC/双DC)",
                "发布年份/EOS",
            ]),
            ("C_网络USB与串口管理器", [
                "核实子类(网络USB服务器/USB加密狗集中器/普通USB集线器/串口服务器)",
                "形态与U数(桌面/1U/2U机架)",
                "核心端口数与规格(USB2.0或3.0口数 / RS232串口数)",
                "网络上行与带外接口(千兆电口/SFP光口/双网口/4G)",
                "电源冗余(单电/双AC/双DC)",
                "发布年份/EOS",
            ]),
            ("D_SDN控制器", [
                "交付形态(硬件一体机几U / 纯软件授权)",
                "硬件配置(CPU/内存/硬盘/网口，若为一体机)",
                "最大管理网元规模(交换机/路由器/租户数)",
                "电源冗余与发布年份/EOS",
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
            widths = [7, 12, 8, 22, 16, 24, 14, 12, 9, 12, 34] + [22] * len(spec_cols) + [12, 13, 28, 24, 22]
            style_sheet(ws, readonly_cols=len(COMMON_RO), input_cols=len(spec_cols), widths=widths)

        wb.save(XLSX_OUT)

        c_p1 = stats_cat_prio["USB集线器"]["P1"] + stats_cat_prio["串口管理器"]["P1"]
        c_p2 = stats_cat_prio["USB集线器"]["P2"] + stats_cat_prio["串口管理器"]["P2"]
        c_p3 = stats_cat_prio["USB集线器"]["P3"] + stats_cat_prio["串口管理器"]["P3"]

        std_md = f"""# 任务 15：其它设备（{tot_all:,} 台）全量规格参数采集与核实标准（Spec-First）

- 创建日期：2026-11-26
- 对应工作簿：`15_其它设备全量规格参数采集.xlsx`
- 证据归档目录：`15_其它设备规格采集_evidence/`
- 背景与原则：其它设备是原始 DC 硬件基础数据的最后一块拼图，共 **{tot_all:,} 台**（现有规格库空白 **{tot_bl:,} 台，{tot_bl/tot_all*100:.1f}%**；有字段 93 台，但缺少官方出处 URL 与结构化定价因子）。体量小、厂商集中，建议 **一次性全量核实交付**，完成后 DC 硬件 7 大品类全部进入 Spec-First 闭环。

---

## 一、覆盖规模与分表结构

| 工作表 | 覆盖品类 | 台数 | P1(高价值/关键) | P2(中端主力) | P3(常规) |
|---|---|---:|---:|---:|---:|
| `A_KVM切换器` | KVM 切换器 | {len(sheets_data['A_KVM切换器']):,} | {stats_cat_prio['KVM切换器']['P1']:,} | {stats_cat_prio['KVM切换器']['P2']:,} | {stats_cat_prio['KVM切换器']['P3']:,} |
| `B_NTP时钟设备` | NTP / PTP 授时服务器 | {len(sheets_data['B_NTP时钟设备']):,} | {stats_cat_prio['NTP时钟设备']['P1']:,} | {stats_cat_prio['NTP时钟设备']['P2']:,} | {stats_cat_prio['NTP时钟设备']['P3']:,} |
| `C_网络USB与串口管理器` | USB集线器/网络USB服务器 (16) + 串口管理器 (10) | {len(sheets_data['C_网络USB与串口管理器']):,} | {c_p1:,} | {c_p2:,} | {c_p3:,} |
| `D_SDN控制器` | SDN 控制器 | {len(sheets_data['D_SDN控制器']):,} | {stats_cat_prio['SDN控制器']['P1']:,} | {stats_cat_prio['SDN控制器']['P2']:,} | {stats_cat_prio['SDN控制器']['P3']:,} |
| **合计** | **全部其它设备** | **{tot_all:,}** | **{total_prio['P1']:,}** | **{total_prio['P2']:,}** | **{total_prio['P3']:,}** |

---

## 二、各品类必填硬规格口径（核心定价因子与避坑提醒）

1. **KVM 切换器（Sheet A，73 台）**：
   - **区分三大价差边界**：① **模拟本地 KVM**（几千~1 万） vs **数字 IP KVM（KVM over IP）**（数万~20 万+）；② **纯 1U 盒式** vs **带 17"/19" 抽拉 LCD 显示屏键盘套件**；③ **并发远程 IP 用户数 × 被管端口数**（如 `DKX3-432` 为 4 远程用户 + 32 口）。
   - **错分核查提醒**：原表中混有少量实际为串口服务器的型号（如 `力登 DSX2-48`），请在「核实子类」列如实标出，不要硬套 KVM 口径。
2. **NTP 时钟设备（Sheet B，26 台，中位价 7 万元，最高 15 万元）**：
   - 必填 **授时基准源**（北斗/GPS 双模）、**守时等级**（恒温晶振 OCXO vs 铷原子钟，二者价差 3~5 倍）、**授时协议**（NTP vs IEEE 1588v2 PTP vs IRIG-B）及 **QPS 吞吐/精度**。
3. **网络 USB 与串口管理器（Sheet C，26 台）**：
   - **USB 集线器（16 台）并非消费级桌面 Hub**：库内主力为企业级 **USB-over-IP 网络 USB 服务器 / UKey 加密狗集中管理设备**（如盛讯美恒 `USB3-GR16D`、DIGI `AnywhereUSB`、阿普斯 `NetworkUSB/48 NEO`，单价 1万~5 万元），务必核实 USB 口数、USB 2.0/3.0 与网络上行口。
   - **串口管理器（10 台）**：主力为维谛/Avocent `ACS` 系列，必填 **RS-232 串口数（8/16/32/48 口）**、**单/双电源（AC/DC）** 及是否带 4G/SFP 带外接口。
4. **SDN 控制器（Sheet D，3 台）**：
   - 均为锐捷 `RG-ONC-AIO-E / H / L`，务必核实其属于**硬件一体机（含具体 U 数与服务器配置）**还是**纯软件授权**，以及最大管理网元规模。

---

## 三、来源分级与强制验收红线

| 级别 | 认可来源 | 验收态度 |
|---|---|---|
| **A 级** | 厂商官网产品页、官方彩页/Datasheet PDF（宏正 ATEN、维谛/Avocent、力登 Raritan、IBM/HPE/Dell、上海宽域、微芯 Microchip、DIGI、锐捷等官方站点） | **直接采纳** |
| **B 级** | 央采/政采云/政府采购网技术参数目录、授权总代及专业电商（京东企业购/CDW/B&H）带完整参数页 | **采纳** |
| **C 级** | ≥2 个独立招投标技术规范书互证（仅限停产老型号） | **参考采纳** |
| **D 级** | 无出处链接、AI 凭型号数字猜测口数/并发用户数/守时等级 | **一律拒收退回** |

### 强制红线
1. **无出处不入库**：每条「已核实」必须同时具备 **有效 URL** + **本地证据存档**（PDF/PNG/HTML），存入 `15_其它设备规格采集_evidence/`，命名：`{{标准ID}}_{{型号简称}}_{{YYYYMMDD}}.{{ext}}`（同系列官方 Datasheet PDF 可共享复用）。
2. **如实标注跨类错分**：发现实际属于串口服务器、PDU、纯软件或配件的型号，在「核实子类」和「采集备注」明确注明，供后续清洗归位。
"""

        task_md = f"""# 任务 15：其它设备全量规格参数采集 — 任务分发说明

## 任务背景
本任务覆盖原始 DC 基础数据中最后一块硬件品类——**其它设备（共 {tot_all:,} 台）**：KVM 切换器 73 台、NTP 时钟设备 26 台、网络 USB 服务器/集线器 16 台、串口管理器 10 台、SDN 控制器 3 台。现有规格库空白 **{tot_bl:,} 台（{tot_bl/tot_all*100:.1f}%）**，已有记录的 93 台已预填「已有规格摘要」参考列。

## 推荐模型与执行策略
- **推荐模型**：总量仅 **128 台**，建议直接使用 **Gemini 2.5 Pro**（或 **Gemini 2.5 Flash** 配合官网系列 PDF）**一次性全量完成**，无需拆分多波次。
- **厂商高度集中**：宏正 ATEN (16)、维谛/Avocent (15)、力登 Raritan (11)、IBM (11)、上海宽域 (8)、阿普斯 (8)、HPE (7) 前 7 家已占近 **60%**，按系列下载官方 Datasheet PDF 即可快速达成 **A 级** 全覆盖。
- **重点核查项**：
  1. `A_KVM切换器`：区分模拟 KVM / 数字 IP KVM / 带 LCD 抽拉套件，核查 `DSX2-48` 等疑似串口服务器错分型号；
  2. `B_NTP时钟设备`：单价普遍 3万~15 万元，重点核实守时晶振/铷钟与 PTP/IRIG-B 支持；
  3. `C_网络USB与串口管理器`：确认网络 USB 服务器口数与串口服务器双电源/口数；
  4. `D_SDN控制器`：核实锐捷 3 款 `RG-ONC-AIO-*` 的一体机硬件规格与管理规模。

## 交付物
1. 填报结果：`15_其它设备全量规格参数采集_结果_YYYY-MM-DD.xlsx`（保留前段标准ID `OTH-00001 ~ OTH-{tot_all:05d}` 与只读列）。
2. 证据目录：`15_其它设备规格采集_evidence/`（打包 zip 随表提交）。
"""

        STD_MD.write_text(std_md, encoding="utf-8")
        TASK_MD.write_text(task_md, encoding="utf-8")

        print(f"Generated Excel: {XLSX_OUT} ({XLSX_OUT.stat().st_size:,} bytes)")
        for sname, _ in SHEET_SPECS:
            print(f"  {sname:22s}: {len(sheets_data[sname]):4d} rows")
        print(f"  Total={tot_all:,} | P1={total_prio['P1']:,} | P2={total_prio['P2']:,} | P3={total_prio['P3']:,} | Blank={tot_bl:,} ({tot_bl/tot_all*100:.1f}%)")
        print(f"Generated Docs: {STD_MD.name}, {TASK_MD.name}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

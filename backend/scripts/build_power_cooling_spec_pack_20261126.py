#!/usr/bin/env python3
"""生成任务 14：动环设备（5,586 台）全量规格参数采集与核实任务包（Spec-First）。

输出至 pilot/采集任务_20261126/：
  - 14_动环设备全量规格参数采集.xlsx（5 个工作表：总览 + 4 大品类专属结构化采集表，含已有规格预抽取）
  - 14_动环设备全量规格参数采集_采集标准.md
  - 14_动环设备全量规格参数采集_任务说明.md
  - 14_动环设备规格采集_evidence/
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
XLSX_OUT = OUT_DIR / "14_动环设备全量规格参数采集.xlsx"
STD_MD = OUT_DIR / "14_动环设备全量规格参数采集_采集标准.md"
TASK_MD = OUT_DIR / "14_动环设备全量规格参数采集_任务说明.md"
EVIDENCE_DIR = OUT_DIR / "14_动环设备规格采集_evidence"

TOP_FACILITY_MFRS = (
    "施耐德", "Schneider", "APC", "艾默生", "维谛", "Vertiv", "Emerson",
    "华为", "HUAWEI", "山特", "SANTAK", "伊顿", "Eaton", "科士达", "科华",
    "威图", "Rittal", "图腾", "TOTEN", "康明斯", "卡特彼勒", "三菱", "大金", "约克", "佳力图", "依米康",
)

KEY_SPEC_FIELDS = (
    "Rated power in VA", "Rated power in W", "Maximum configurable power in VA", "Maximum configurable power in W",
    "Main Input Voltage", "Output voltage", "输出电压", "Battery type",
    "Height", "Width", "Depth", "Net weight", "防护等级", "Redundant", "Characteristics",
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
            WHERE secondary_category = '动环设备'
            ORDER BY id
        """)).fetchall()

        spec_prods = db.execute(text("""
            SELECT id, model, field_count
            FROM device_spec_product
            WHERE device_category = '动环' AND model IS NOT NULL
        """)).fetchall()
        spec_by_model = {m.strip().lower(): (pid, int(fc or 0)) for pid, m, fc in spec_prods}

        spec_snippets = defaultdict(list)
        field_rows = db.execute(text("""
            SELECT f.product_id, f.field_name, f.field_value
            FROM device_spec_field f
            JOIN device_spec_product p ON f.product_id = p.id
            WHERE p.device_category = '动环'
              AND f.field_name = ANY(:names)
              AND f.field_value IS NOT NULL AND f.field_value <> ''
        """), {"names": list(KEY_SPEC_FIELDS)}).fetchall()
        for pid, fname, fval in field_rows:
            if len(spec_snippets[pid]) < 6:
                val_s = str(fval).replace("\n", " ").strip()[:50]
                spec_snippets[pid].append(f"{fname}:{val_s}")

        cat_to_sheet = {
            "UPS电源主机": "A_UPS电源主机",
            "空调": "B_精密与机房空调",
            "机柜": "C_机柜与微模块",
        }

        sheets_data = defaultdict(list)
        stats_cat_prio = defaultdict(Counter)
        stats_cat_blank = Counter()
        total_prio = Counter()

        for seq, (did, mfr, series, model, cat3, price, rack_u, remark) in enumerate(inv_rows, start=1):
            mfr_s = str(mfr or "").strip()
            series_s = str(series or "").strip()
            model_s = str(model or "").strip()
            cat3_s = str(cat3 or "其他动环设备").strip()
            price_f = float(price or 0.0)
            u_val = int(rack_u) if rack_u and rack_u > 0 else None

            sp_info = spec_by_model.get(model_s.lower())
            sp_pid, sp_fc = sp_info if sp_info else (None, 0)
            snippet = sanitize_excel_str(" | ".join(spec_snippets.get(sp_pid, []))[:200]) if sp_pid else ""

            is_top_mfr = any(k in mfr_s for k in TOP_FACILITY_MFRS)
            if price_f >= 80_000 or cat3_s == "柴油发电机" or (is_top_mfr and price_f >= 30_000 and sp_fc == 0):
                prio = "P1"
            elif price_f >= 10_000:
                prio = "P2"
            else:
                prio = "P3"

            total_prio[prio] += 1
            stats_cat_prio[cat3_s][prio] += 1
            if sp_fc == 0:
                stats_cat_blank[cat3_s] += 1

            sname = cat_to_sheet.get(cat3_s, "D_柴发与配电与动环监控")
            sheets_data[sname].append({
                "std_id": f"FAC-{seq:05d}",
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
        ws0.append(["所属采集Sheet", "原三级分类", "总台数", "P1(第一波)", "P2(第二波)", "P3(第三波)", "现有规格空白台数", "空白率"])
        for cat3, cnts in sorted(stats_cat_prio.items(), key=lambda kv: -sum(kv[1].values())):
            tot = sum(cnts.values())
            bl = stats_cat_blank[cat3]
            ws0.append([cat_to_sheet.get(cat3, "D_柴发与配电与动环监控"), cat3, tot, cnts["P1"], cnts["P2"], cnts["P3"], bl, f"{bl/tot*100:.1f}%"])
        tot_all = len(inv_rows)
        tot_bl = sum(stats_cat_blank.values())
        ws0.append(["合计", "全部动环设备", tot_all, total_prio["P1"], total_prio["P2"], total_prio["P3"], tot_bl, f"{tot_bl/tot_all*100:.1f}%"])
        style_sheet(ws0, readonly_cols=8, input_cols=0, widths=[26, 16, 10, 12, 12, 12, 16, 10])

        COMMON_RO = [
            "序号", "标准ID", "优先级", "厂商", "设备系列", "设备型号",
            "原三级分类", "原整机价(元)", "库内U高", "已有规格字段数", "已有规格摘要(待核实出处)",
        ]
        COMMON_SRC = [
            "采集状态", "来源分级(A/B/C)", "官方出处URL(必填)", "证据存档文件名", "采集备注",
        ]

        SHEET_SPECS = [
            ("A_UPS电源主机", [
                "拓扑架构(后备/塔式工频/高频/机架/模块化)", "额定容量(kVA)", "额定有功功率(kW)",
                "输入输出相数(单进单出/三进单出/三进三出)", "形态/U数或尺寸(mm)",
                "单模块功率与最大模块数(模块化必填)", "是否含内置电池/电池组", "发布年份/EOS",
            ]),
            ("B_精密与机房空调", [
                "空调类型(房间级精密/行级列间/机架式/CDU)", "制冷方式(风冷/水冷/冷冻水/氟泵)",
                "送风方式(上送风/下送风/水平)", "额定制冷量(kW)", "显冷量(kW)",
                "是否含加湿/电加热", "外形尺寸(W×D×H mm)与重量", "发布年份/EOS",
            ]),
            ("C_机柜与微模块", [
                "产品类型(服务器机柜/网络机柜/微模块整套/电池柜)", "高度(U数，如42U/47U)",
                "尺寸(宽×深×高 mm)", "静态承重(kg)", "防护等级/冷热通道封闭",
                "是否含配电/制冷/PDU(微模块必填)",
            ]),
            ("D_柴发与配电与动环监控", [
                "核实子类(柴油发电机/配电柜/列头柜/PDU/动环监控/传感器)",
                "核心额定容量(柴发kW或kVA/配电电流A/PDU孔位/监控路数)",
                "发动机与发电机品牌型号(柴发必填)", "形态/安装方式(静音箱式/开架/机柜/1U)",
                "输入输出相数与电压", "发布年份/EOS",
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
            widths = [7, 12, 8, 22, 16, 24, 14, 12, 9, 12, 34] + [20] * len(spec_cols) + [12, 13, 28, 24, 22]
            style_sheet(ws, readonly_cols=len(COMMON_RO), input_cols=len(spec_cols), widths=widths)

        wb.save(XLSX_OUT)

        std_md = f"""# 任务 14：动环设备（{tot_all:,} 台）全量规格参数采集与核实标准（Spec-First）

- 创建日期：2026-11-26
- 对应工作簿：`14_动环设备全量规格参数采集.xlsx`
- 证据归档目录：`14_动环设备规格采集_evidence/`
- 背景与原则：动环设备共 **{tot_all:,} 台**，现有规格库空白 **{tot_bl:,} 台（{tot_bl/tot_all*100:.1f}%）**。动环设备定价高度依赖**功率容量（kVA/kW）、制冷量（kW）、尺寸承重（U/mm/kg）、拓扑与冷源类型**，必须先核实官方规格出处，再归纳标准配置模板。

---

## 一、覆盖规模与分表结构

| 工作表 | 覆盖品类 | 台数 | P1(第一波) | P2(第二波) | P3(第三波) |
|---|---|---:|---:|---:|---:|
| `A_UPS电源主机` | UPS 电源主机 | {len(sheets_data['A_UPS电源主机']):,} | {stats_cat_prio['UPS电源主机']['P1']:,} | {stats_cat_prio['UPS电源主机']['P2']:,} | {stats_cat_prio['UPS电源主机']['P3']:,} |
| `B_精密与机房空调` | 精密空调 / 行级空调 / 机房空调 | {len(sheets_data['B_精密与机房空调']):,} | {stats_cat_prio['空调']['P1']:,} | {stats_cat_prio['空调']['P2']:,} | {stats_cat_prio['空调']['P3']:,} |
| `C_机柜与微模块` | 机柜 / 微模块冷通道 | {len(sheets_data['C_机柜与微模块']):,} | {stats_cat_prio['机柜']['P1']:,} | {stats_cat_prio['机柜']['P2']:,} | {stats_cat_prio['机柜']['P3']:,} |
| `D_柴发与配电与动环监控` | 柴发 (41) + 动环监控 (70) + 电源柜 (33) + PDU (27) + 传感器 (1) | {len(sheets_data['D_柴发与配电与动环监控']):,} | {sum(stats_cat_prio[c]['P1'] for c in stats_cat_prio if c not in ('UPS电源主机','空调','机柜')):,} | {sum(stats_cat_prio[c]['P2'] for c in stats_cat_prio if c not in ('UPS电源主机','空调','机柜')):,} | {sum(stats_cat_prio[c]['P3'] for c in stats_cat_prio if c not in ('UPS电源主机','空调','机柜')):,} |
| **合计** | **全部动环设备** | **{tot_all:,}** | **{total_prio['P1']:,}** | **{total_prio['P2']:,}** | **{total_prio['P3']:,}** |

---

## 二、各品类必填硬规格口径（核心定价因子）

1. **UPS 电源主机（Sheet A，3,604 台）**：
   - 必填 **额定容量(kVA)** 与 **额定有功功率(kW)**、**输入输出相数**（单进单出 / 三进单出 / 三进三出）；
   - 明确 **拓扑架构**（后备式 / 在线互动 / 塔式高频 / 塔式工频 / 机架式 / 模块化）；
   - 模块化 UPS 必须写明**机框最大容量、单功率模块容量（如 25/30/50kVA）与标配模块数**；
   - 明确是否**含内置蓄电池**（标机 vs 长效机，这是 UPS 价格差异最大的边界！）。
2. **精密与机房空调（Sheet B，1,115 台）**：
   - 必填 **额定制冷量(kW)** 与 **显冷量(kW)**；
   - 明确 **空调类型**（房间级精密 / 行级列间 / 机架式 / 液冷 CDU）、**制冷方式**（风冷 / 水冷 / 冷冻水 / 双冷源 / 氟泵）及 **送风方式**（上送风 / 下送风 / 水平送风）。
3. **机柜与微模块（Sheet C，695 台）**：
   - **首要区分普通单台机柜（3,500~12,000 元）与整套微模块数据中心（数十万~300 万元）**；
   - 普通机柜必填 **高度(U数)、宽×深×高(mm)、静态承重(kg)**；微模块必填包含的机柜数、配电/UPS、行级空调配置。
4. **柴发 / 配电 / PDU / 动环监控（Sheet D，172 台）**：
   - 柴油发电机（41 台，中位 88 万）必填 **主用/备用功率(kW/kVA)、发动机品牌型号、发电机品牌、开架/静音箱式**；
   - 配电柜/列头柜必填额定电流(A)与支路数；PDU 区分基础型 vs 智能计量/开关型及额定电流(16A/32A)与孔位数。

---

## 三、来源分级与强制验收红线

| 级别 | 认可来源 | 验收态度 |
|---|---|---|
| **A 级** | 厂商官网产品页、官方彩页/选型手册/技术白皮书 PDF（施耐德 APC、维谛/艾默生、华为数字能源、伊顿、山特、科士达、科华、威图、图腾、康明斯等官方站点） | **直接采纳** |
| **B 级** | 央采/政采云/政府采购网技术参数目录、授权总代及大型工业品平台（震坤行/西域/工控网）带完整参数页 | **采纳** |
| **C 级** | ≥2 个独立招投标技术规范书互证（仅限停产老型号） | **参考采纳** |
| **D 级** | 无出处链接、AI 凭型号数字瞎猜 kVA/制冷量/尺寸 | **一律拒收退回** |

### 强制红线
1. **无出处不入库**：每条「已核实」必须同时具备 **有效 URL** + **本地证据存档**（PDF/PNG/HTML），存入 `14_动环设备规格采集_evidence/`，命名：`{{标准ID}}_{{型号简称}}_{{YYYYMMDD}}.{{ext}}`（同系列官方选型手册 PDF 可共享复用）。
2. **严禁混淆标机与长效机 / 单机柜与微模块**：UPS 必须标明是否含电池组，机柜必须标明是否含微模块配电制冷系统。
"""

        task_md = f"""# 任务 14：动环设备全量规格参数采集 — 任务分发说明

## 任务背景
动环设备共 **{tot_all:,} 台**（UPS 3,604 + 精密空调 1,115 + 机柜 695 + 柴发/配电/动环监控 172），现有规格库空白 **{tot_bl:,} 台（{tot_bl/tot_all*100:.1f}%）**。动环品类规格高度标准化，优先核实官方参数后即可建立精准的按功率(kVA)/制冷量(kW)/U数分档的标准配置模板。

## 推荐模型与提效策略
- **推荐模型**：按「**系列官方选型手册 PDF 下载 + Gemini 2.5 Flash 批量结构化抽取**」执行；高价值 P1 设备（模块化 UPS、精密空调、柴油发电机、微模块）建议用 **Gemini 2.5 Pro** 核实。
- **厂商高度集中（极易批量突破）**：施耐德/APC (738)、维谛/艾默生 (413)、图腾 (396)、山特 (230)、伊顿 (173)、威图 (165)、华为 (152)、科士达 (142)、科华 (114) 占总库超过 **50%**，下载官方系列手册 PDF 即可批量核实并达到 **A 级**！

## 分波次交付计划
- **第一波（P1 共 {total_prio['P1']:,} 台）**：全部原价 `≥ 8 万` 的大功率 UPS、精密空调、全部柴油发电机（41 台）、微模块，以及一线品牌 `≥ 3 万` 空白型号。**完成后可先行交付**。
- **第二波（P2 共 {total_prio['P2']:,} 台）**：1万~8 万中小功率 UPS、机房空调与配电/监控设备。
- **第三波（P3 共 {total_prio['P3']:,} 台）**：1 万以下入门后备 UPS、标准机柜与基础 PDU。

## 交付物
1. 填报结果：`14_动环设备全量规格参数采集_结果_YYYY-MM-DD.xlsx`（保留前段标准ID `FAC-00001 ~ FAC-{tot_all:05d}` 与只读列）。
2. 证据目录：`14_动环设备规格采集_evidence/`（可按 Sheet 分卷打包 zip）。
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

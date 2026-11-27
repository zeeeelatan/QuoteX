#!/usr/bin/env python3
"""生成任务 13：安全设备（6,930 台）全量规格参数采集与核实任务包（Spec-First）。

输出至 pilot/采集任务_20261126/：
  - 13_安全设备全量规格参数采集.xlsx（6 个工作表：总览 + 5 大品类专属结构化采集表，含已有规格预抽取）
  - 13_安全设备全量规格参数采集_采集标准.md
  - 13_安全设备全量规格参数采集_任务说明.md
  - 13_安全设备规格采集_evidence/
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
XLSX_OUT = OUT_DIR / "13_安全设备全量规格参数采集.xlsx"
STD_MD = OUT_DIR / "13_安全设备全量规格参数采集_采集标准.md"
TASK_MD = OUT_DIR / "13_安全设备全量规格参数采集_任务说明.md"
EVIDENCE_DIR = OUT_DIR / "13_安全设备规格采集_evidence"

TOP_SEC_MFRS = (
    "网御星云", "启明星辰", "新华三", "深信服", "华为", "天融信", "网神", "奇安信",
    "绿盟", "安恒", "瞻博", "Juniper", "山石", "飞塔", "Fortinet", "思科", "Cisco", "帕洛阿尔托", "Palo Alto", "迪普",
)

KEY_SPEC_FIELDS = (
    "Form Factor", "Form factor", "Chassis Height", "Firewall performance (IMIX)", "Firewall",
    "Throughput", "IPS Throughput", "Maximum concurrent sessions", "并发连接数",
    "Connections per second", "每秒新建连接", "Interfaces", "Fixed Interface",
    "Power Supply", "电源", "Storage", "Memory", "DRAM",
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
            WHERE secondary_category = '安全设备'
            ORDER BY id
        """)).fetchall()

        spec_prods = db.execute(text("""
            SELECT id, model, field_count
            FROM device_spec_product
            WHERE device_category = '安全' AND model IS NOT NULL
        """)).fetchall()
        spec_by_model = {m.strip().lower(): (pid, int(fc or 0)) for pid, m, fc in spec_prods}

        spec_snippets = defaultdict(list)
        field_rows = db.execute(text("""
            SELECT f.product_id, f.field_name, f.field_value
            FROM device_spec_field f
            JOIN device_spec_product p ON f.product_id = p.id
            WHERE p.device_category = '安全'
              AND f.field_name = ANY(:names)
              AND f.field_value IS NOT NULL AND f.field_value <> ''
        """), {"names": list(KEY_SPEC_FIELDS)}).fetchall()
        for pid, fname, fval in field_rows:
            if len(spec_snippets[pid]) < 6:
                val_s = str(fval).replace("\n", " ").strip()[:55]
                spec_snippets[pid].append(f"{fname}:{val_s}")

        sheets_data = defaultdict(list)
        stats_cat_prio = defaultdict(Counter)
        stats_cat_blank = Counter()
        total_prio = Counter()

        cat_to_sheet = {
            "防火墙": "A_防火墙与UTM",
            "UTM安全网关": "A_防火墙与UTM",
            "IPS入侵防御": "B_IPS与IDS与防DDoS",
            "IDS入侵检测": "B_IPS与IDS与防DDoS",
            "防DDoS攻击": "B_IPS与IDS与防DDoS",
            "安全审计": "C_安全审计与堡垒机与漏扫",
            "堡垒机": "C_安全审计与堡垒机与漏扫",
            "漏洞扫描": "C_安全审计与堡垒机与漏扫",
            "上网行为管理": "D_上网行为与VPN与网闸与防病毒",
            "VPN": "D_上网行为与VPN与网闸与防病毒",
            "网闸": "D_上网行为与VPN与网闸与防病毒",
            "防病毒网关": "D_上网行为与VPN与网闸与防病毒",
            "其它安全产品": "E_其它安全产品",
        }

        for seq, (did, mfr, series, model, cat3, price, rack_u, remark) in enumerate(inv_rows, start=1):
            mfr_s = str(mfr or "").strip()
            series_s = str(series or "").strip()
            model_s = str(model or "").strip()
            cat3_s = str(cat3 or "其它安全产品").strip()
            price_f = float(price or 0.0)
            u_val = int(rack_u) if rack_u and rack_u > 0 else None

            sp_info = spec_by_model.get(model_s.lower())
            sp_pid, sp_fc = sp_info if sp_info else (None, 0)
            snippet = sanitize_excel_str(" | ".join(spec_snippets.get(sp_pid, []))[:200]) if sp_pid else ""

            is_top_mfr = any(k in mfr_s for k in TOP_SEC_MFRS)
            if price_f >= 150_000 or (is_top_mfr and price_f >= 80_000 and sp_fc == 0) or cat3_s == "防DDoS攻击":
                prio = "P1"
            elif price_f >= 40_000:
                prio = "P2"
            else:
                prio = "P3"

            total_prio[prio] += 1
            stats_cat_prio[cat3_s][prio] += 1
            if sp_fc == 0:
                stats_cat_blank[cat3_s] += 1

            sname = cat_to_sheet.get(cat3_s, "E_其它安全产品")
            sheets_data[sname].append({
                "std_id": f"SEC-{seq:05d}",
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
            ws0.append([cat_to_sheet.get(cat3, "E_其它安全产品"), cat3, tot, cnts["P1"], cnts["P2"], cnts["P3"], bl, f"{bl/tot*100:.1f}%"])
        tot_all = len(inv_rows)
        tot_bl = sum(stats_cat_blank.values())
        ws0.append(["合计", "全部安全设备", tot_all, total_prio["P1"], total_prio["P2"], total_prio["P3"], tot_bl, f"{tot_bl/tot_all*100:.1f}%"])
        style_sheet(ws0, readonly_cols=8, input_cols=0, widths=[28, 16, 10, 12, 12, 12, 16, 10])

        COMMON_RO = [
            "序号", "标准ID", "优先级", "厂商", "设备系列", "设备型号",
            "原三级分类", "原整机价(元)", "库内U高", "已有规格字段数", "已有规格摘要(待核实出处)",
        ]
        COMMON_SRC = [
            "采集状态", "来源分级(A/B/C)", "官方出处URL(必填)", "证据存档文件名", "采集备注",
        ]

        SHEET_SPECS = [
            ("A_防火墙与UTM", [
                "形态/机架高度(U)", "盒式/框式及扩展槽位数", "防火墙吞吐量(Gbps)",
                "威胁防护/IPS吞吐(Gbps)", "最大并发连接数(万)", "每秒新建连接数(万)",
                "固定业务接口(电口/光口/万兆口)", "电源配置(单/双冗余)", "发布年份/EOS/EOSL",
            ]),
            ("B_IPS与IDS与防DDoS", [
                "核实子类(IPS/IDS/抗DDoS)", "形态/机架高度(U)", "检测/清洗吞吐量(Gbps)",
                "最大并发连接数(万)", "业务接口与Bypass支持", "电源配置(单/双冗余)", "发布年份/EOS/EOSL",
            ]),
            ("C_安全审计与堡垒机与漏扫", [
                "核实子类(日志/数据库审计/堡垒机/漏扫)", "形态/机架高度(U)",
                "核心性能指标(EPS/资产数/并发会话/扫描速率)", "本地存储容量(TB)",
                "网络接口配置", "电源配置(单/双冗余)", "发布年份/EOS/EOSL",
            ]),
            ("D_上网行为与VPN与网闸与防病毒", [
                "核实子类(上网行为/VPN/网闸/防病毒网关)", "形态/机架高度(U)",
                "吞吐量/交换速率(Gbps或Mbps)", "最大并发用户/隧道数",
                "业务接口配置(含内外网独立口)", "电源配置(单/双冗余)", "发布年份/EOS/EOSL",
            ]),
            ("E_其它安全产品", [
                "核实真实产品子类(WAF/态势感知/密码机/DLP/零信任/EDR等)", "形态/机架高度(U)",
                "核心性能指标(吞吐/并发/HTTP-QPS/加解密速率)", "固定业务接口与扩展槽",
                "电源配置(单/双冗余)", "发布年份/EOS/EOSL",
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
            widths = [7, 12, 8, 22, 16, 24, 14, 12, 9, 12, 34] + [19] * len(spec_cols) + [12, 13, 28, 24, 22]
            style_sheet(ws, readonly_cols=len(COMMON_RO), input_cols=len(spec_cols), widths=widths)

        wb.save(XLSX_OUT)

        std_md = f"""# 任务 13：安全设备（{tot_all:,} 台）全量规格参数采集与核实标准（Spec-First）

- 创建日期：2026-11-26
- 对应工作簿：`13_安全设备全量规格参数采集.xlsx`
- 证据归档目录：`13_安全设备规格采集_evidence/`
- 背景与原则：库内安全设备共 **{tot_all:,} 台**，现有规格库空白率高达 **{tot_bl/tot_all*100:.1f}%（{tot_bl:,} 台空白）**。必须严格执行 **Spec-First**——先核实全量型号的官方硬件规格与性能指标（吞吐/并发/接口/U数），再基于真实规格归纳安全设备的标准配置模板。

---

## 一、覆盖规模与分表结构

| 工作表 | 覆盖品类 | 台数 | P1(第一波) | P2(第二波) | P3(第三波) |
|---|---|---:|---:|---:|---:|
| `A_防火墙与UTM` | 防火墙 (3,125) + UTM (133) | {len(sheets_data['A_防火墙与UTM']):,} | {stats_cat_prio['防火墙']['P1']+stats_cat_prio['UTM安全网关']['P1']:,} | {stats_cat_prio['防火墙']['P2']+stats_cat_prio['UTM安全网关']['P2']:,} | {stats_cat_prio['防火墙']['P3']+stats_cat_prio['UTM安全网关']['P3']:,} |
| `B_IPS与IDS与防DDoS` | IPS (738) + IDS (233) + 防DDoS (100) | {len(sheets_data['B_IPS与IDS与防DDoS']):,} | {stats_cat_prio['IPS入侵防御']['P1']+stats_cat_prio['IDS入侵检测']['P1']+stats_cat_prio['防DDoS攻击']['P1']:,} | {stats_cat_prio['IPS入侵防御']['P2']+stats_cat_prio['IDS入侵检测']['P2']+stats_cat_prio['防DDoS攻击']['P2']:,} | {stats_cat_prio['IPS入侵防御']['P3']+stats_cat_prio['IDS入侵检测']['P3']+stats_cat_prio['防DDoS攻击']['P3']:,} |
| `C_安全审计与堡垒机与漏扫` | 安全审计 (887) + 堡垒机 (183) + 漏扫 (111) | {len(sheets_data['C_安全审计与堡垒机与漏扫']):,} | {stats_cat_prio['安全审计']['P1']+stats_cat_prio['堡垒机']['P1']+stats_cat_prio['漏洞扫描']['P1']:,} | {stats_cat_prio['安全审计']['P2']+stats_cat_prio['堡垒机']['P2']+stats_cat_prio['漏洞扫描']['P2']:,} | {stats_cat_prio['安全审计']['P3']+stats_cat_prio['堡垒机']['P3']+stats_cat_prio['漏洞扫描']['P3']:,} |
| `D_上网行为与VPN与网闸与防病毒` | 上网行为 (296) + VPN (279) + 网闸 (153) + 防病毒 (46) | {len(sheets_data['D_上网行为与VPN与网闸与防病毒']):,} | {stats_cat_prio['上网行为管理']['P1']+stats_cat_prio['VPN']['P1']+stats_cat_prio['网闸']['P1']+stats_cat_prio['防病毒网关']['P1']:,} | {stats_cat_prio['上网行为管理']['P2']+stats_cat_prio['VPN']['P2']+stats_cat_prio['网闸']['P2']+stats_cat_prio['防病毒网关']['P2']:,} | {stats_cat_prio['上网行为管理']['P3']+stats_cat_prio['VPN']['P3']+stats_cat_prio['网闸']['P3']+stats_cat_prio['防病毒网关']['P3']:,} |
| `E_其它安全产品` | 其它安全产品（WAF/态势感知/密码机/DLP等） | {len(sheets_data['E_其它安全产品']):,} | {stats_cat_prio['其它安全产品']['P1']:,} | {stats_cat_prio['其它安全产品']['P2']:,} | {stats_cat_prio['其它安全产品']['P3']:,} |
| **合计** | **全部安全设备** | **{tot_all:,}** | **{total_prio['P1']:,}** | **{total_prio['P2']:,}** | **{total_prio['P3']:,}** |

---

## 二、各品类必填硬规格口径（决定后续定价分档的核心因子）

1. **防火墙与 UTM（Sheet A）**：
   - 必须明确区分 **桌面/盒式（1U/2U）** 与 **框式核心防火墙（多U + 业务槽位数，如华为 USG12000 / H3C M9000 / 山石 X 系列）**；
   - 必填 **防火墙吞吐量(Gbps)**（注明是整机/IMIX 还是大包）、**威胁防护/IPS 吞吐(Gbps)**、**最大并发连接数(万)**、**每秒新建连接数(万)**、**固定业务接口**（电口/千兆光口/万兆 SFP+/40G/100G）及电源冗余。
2. **IPS / IDS / 抗 DDoS（Sheet B）**：
   - 必填 **检测/清洗吞吐量(Gbps)**、最大并发连接数、是否支持硬件 Bypass 及接口规格。
3. **安全审计 / 堡垒机 / 漏洞扫描（Sheet C）**：
   - 审计设备必填 **EPS（每秒日志处理速率）** 或数据库审计并发数、**本地存储容量(TB)**；
   - 堡垒机必填 **最大管理资产数 / 最大并发运维会话数**；
   - 漏扫设备必填 **授权 IP 数 / 并行扫描任务数**。
4. **上网行为 / VPN / 网闸 / 防病毒网关（Sheet D）**：
   - 上网行为/VPN 必填 **吞吐量** 与 **最大并发用户数/SSL VPN 并发隧道数**；
   - 安全隔离网闸必须注明 **内外网独立主机架构、摆渡交换速率(Mbps/Gbps)及内外网独立接口配置**。
5. **其它安全产品（Sheet E，646 台）**：
   - **首要任务是核实真实产品子类**（拆出 WAF、态势感知、密码机/加密机、数据防泄漏 DLP、零信任网关、微隔离、蜜罐等），再填报对应核心性能指标（如 WAF 填 HTTP 吞吐/QPS，密码机填 SM2/SM4 加解密速率）。

---

## 三、来源分级与强制验收红线

| 级别 | 认可来源 | 验收态度 |
|---|---|---|
| **A 级** | 厂商官网产品页、官方彩页/Datasheet/选型手册 PDF（网御星云/启明星辰/新华三/深信服/华为/天融信/绿盟/安恒/山石/Fortinet/Cisco/Juniper 官方站点）、中国信息安全测评中心/公安部销售许可证公开参数 | **直接采纳** |
| **B 级** | 央采/政采云/各省政府采购网带完整配置参数的招标技术要求或产品目录、CDW/Insight 等授权分销商参数页 | **采纳** |
| **C 级** | ≥2 个独立招投标技术参数文件互证（仅限已停产无官网老机型） | **参考采纳** |
| **D 级** | 无出处链接、AI 凭型号数字瞎猜吞吐或 U 数 | **一律拒收退回** |

### 强制红线
1. **无出处不入库**：每条「已核实」必须同时提供 **有效 URL** + **本地证据存档**（PDF/PNG/HTML），存入 `13_安全设备规格采集_evidence/`，命名：`{{标准ID}}_{{型号简称}}_{{YYYYMMDD}}.{{ext}}`（同系列官方选型手册 PDF 可被该系列全部型号共享复用）。
2. **注意软硬特征**：若查实某型号为**纯软件/虚拟化形态（vFW / 软件授权）**而非硬件一体机，请在采集状态或备注中明确标出「纯软件/虚拟化形态」，避免误纳入硬件机箱定价模板。
"""

        task_md = f"""# 任务 13：安全设备全量规格参数采集 — 任务分发说明

## 任务背景
安全设备共 **{tot_all:,} 台**，单台价值普遍较高（中位价 5万~16 万元），但现有规格库空白率高达 **{tot_bl/tot_all*100:.1f}%**。本任务先完成全量官方规格与出处采集，后续再基于真实性能指标（吞吐/并发/接口/U数）提取标准配置模板。

## 推荐模型与并行分工
- **推荐模型**：按「**系列官方彩页/选型手册 PDF 批量下载 + Gemini 2.5 Flash 批量结构化抽取**」执行；复杂框式防火墙与 P1 高价值设备（≥15 万）建议用 **Gemini 2.5 Pro** 核对。
- **国产厂商集中度高（提效关键）**：前 10 大国产厂商（网御星云、启明星辰、新华三、深信服、华为、天融信、网神、绿盟、安恒、山石）合计覆盖超过 **60%** 的型号，优先下载这 10 家官网的年度《产品选型手册 / 彩页合集 PDF》，即可高效批量覆盖数千台型号且全部达到 **A 级**！

## 分波次交付计划
- **第一波（P1 共 {total_prio['P1']:,} 台）**：全部原价 `≥ 15 万` 的核心安全设备、全部抗 DDoS（100 台）及一线厂商 `≥ 8 万` 的规格空白型号。**完成后可先行交付**，我们将率先建立安全核心品类的标准配置模板。
- **第二波（P2 共 {total_prio['P2']:,} 台）**：4万~15 万主流企业级安全网关、审计、IPS、堡垒机。
- **第三波（P3 共 {total_prio['P3']:,} 台）**：4 万以下入门/分支安全设备。

## 交付物
1. 填报结果：`13_安全设备全量规格参数采集_结果_YYYY-MM-DD.xlsx`（保留前段标准ID `SEC-00001 ~ SEC-{tot_all:05d}` 与只读列）。
2. 证据目录：`13_安全设备规格采集_evidence/`（可按 Sheet 分卷打包 zip）。
"""

        STD_MD.write_text(std_md, encoding="utf-8")
        TASK_MD.write_text(task_md, encoding="utf-8")

        print(f"Generated Excel: {XLSX_OUT} ({XLSX_OUT.stat().st_size:,} bytes)")
        for sname, _ in SHEET_SPECS:
            print(f"  {sname:24s}: {len(sheets_data[sname]):4d} rows")
        print(f"  Total={tot_all:,} | P1={total_prio['P1']:,} | P2={total_prio['P2']:,} | P3={total_prio['P3']:,} | Blank={tot_bl:,} ({tot_bl/tot_all*100:.1f}%)")
        print(f"Generated Docs: {STD_MD.name}, {TASK_MD.name}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

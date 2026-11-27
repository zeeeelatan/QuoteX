#!/usr/bin/env python3
"""DC 基础数据修正版 · 主机设备。

定价沿用 scripts/build_lenovo_standard_pilot.py 的标准配置体系。
口径是今天重置一台同等能力的机器：内存和硬盘不按停产年份降价。
工作站不进主机设备，单独用工作站配置。
另加二代至强之前的 CPU 代际系数和液冷 DDR5 模板。

输入：pilot/DC基础数据.xlsx（只读）
输出：pilot/DC基础数据-修正版.xlsx
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, PatternFill

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_lenovo_standard_pilot as pilot  # noqa: E402
import dc_hosts_lenovo  # noqa: E402
import dc_x86_classify as x86  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "pilot" / "DC基础数据.xlsx"
OUT = ROOT / "pilot" / "DC基础数据-修正版.xlsx"

F, FB, FT, FN, FR = pilot.F, pilot.FB, pilot.FT, pilot.FN, pilot.FR
WRAP = pilot.WRAP
GREY = PatternFill("solid", fgColor="EDEDED")

VENDORS = [dc_hosts_lenovo]
OWN_CPU = {"KP", "KP916", "ALTRA", "FT64", "S2500", "LS3B"}


def own_test(row):
    return ",".join(f'$O{row}="{gen}"' for gen in ("KP", "KP916", "ALTRA", "FT64", "S2500", "LS3B"))

OLD_GENS = [
    (44, "K_SKL", 0.90, "Skylake（第 1 代可扩展、E3 v5/v6）CPU ÷ 金牌"),
    (45, "K_HSW", 0.60, "Haswell / Broadwell（E5/E7 v3、v4，E3 v3、v4）CPU ÷ 金牌"),
    (46, "K_SNB", 0.40, "Sandy Bridge / Ivy Bridge（E5/E7 v1、v2，E3 v1、v2）CPU ÷ 金牌"),
    (47, "K_NHM", 0.25, "Nehalem / Westmere（5500/5600/7500，Opteron 6100）CPU ÷ 金牌"),
    (48, "K_OLD", 0.15, "2008 年及更早（Core 架构至强、早期 Opteron）CPU ÷ 金牌"),
]
GEN_K = {
    "OLD": "*K_OLD", "NHM": "*K_NHM", "SNB": "*K_SNB", "HSW": "*K_HSW", "SKL": "*K_SKL", "CL": "",
    "ICX": "*K_ICX", "SPR": "*K_SPR", "XEON6": "*K_XEON6", "AMD": "*K_AMD", "AMD9": "*K_SPR", "HYGON": "*K_HYGON",
}
GEN_DESC = {
    "OLD": "2008 前", "NHM": "Nehalem/Westmere", "SNB": "Sandy/Ivy Bridge", "HSW": "Haswell/Broadwell",
    "SKL": "Skylake", "CL": "Cascade Lake", "ICX": "Ice Lake", "SPR": "SPR/EMR", "XEON6": "至强 6",
    "AMD": "EPYC 7002/7003", "AMD9": "EPYC 9004", "HYGON": "海光",
}
CLASS_QTY = {"2S": 2, "4S": 4, "8S": 8}
E_GENS = ["OLD", "NHM", "SNB", "HSW", "SKL"]

EXTRA_TEMPLATES = [
    ("T-LC-D5", "液冷托盘", "2S", "SPR", "参数推算", "", "托盘",
     "2 颗 CPU；8×32GB DDR5；2×480GB SSD。无独立 RAID 卡", "B2U*LC",
     "与 T-LC 同底座，内存换 DDR5"),
    ("T-4S-4U-D5", "四路4U", "4S", "SPR", "参数推算", "", "整机",
     "4 颗 CPU；8×32GB DDR5；4×2.4TB 10K；RAID 730-8i", "B4S",
     "底座与 DDR4 四路相同，内存换 DDR5"),
    ("T-4S-2U-D5", "四路2U", "4S", "SPR", "参数推算", "", "整机",
     "4 颗 CPU；8×32GB DDR5；4×2.4TB 10K；RAID 730-8i", "B4S*2U",
     "底座与 DDR4 四路 2U 相同，内存换 DDR5"),
    ("T-8S-D5", "八路", "8S", "SPR", "参数推算", "", "整机",
     "8 颗 CPU；16×32GB DDR5；8×2.4TB 10K；2×RAID 730-8i", "B4S*8",
     "底座与 DDR4 八路相同，内存换 DDR5"),
    ("T-TWR2S-D5", "塔式双路", "2S", "SPR", "参数推算", "", "整机",
     "2 颗 CPU；8×32GB DDR5；2×960GB SSD；3×2.4TB；RAID 730-8i", "B2U*TWR",
     "底座与 DDR4 塔式双路相同，内存换 DDR5"),
    ("T-HD-D5", "高密单节点", "2S", "SPR", "参数推算", "", "单节点",
     "2 颗 CPU；4×32GB DDR5；1×480GB SSD。无独立 RAID 卡", "B2U*HD",
     "按单节点，内存换 DDR5"),
    ("T-BL2-D5", "刀片双路", "2S", "SPR", "参数推算", "", "节点",
     "2 颗 CPU；8×32GB DDR5；1×480GB SSD；1×2.4TB。无独立 RAID 卡", "B1U*BL",
     "不含机箱，内存换 DDR5"),
    ("T-BL4-D5", "刀片四路", "4S", "SPR", "参数推算", "", "节点",
     "4 颗 CPU；8×32GB DDR5；2×480GB SSD；2×2.4TB。无独立 RAID 卡", "B4S*BL",
     "不含机箱，内存换 DDR5"),
    ("T-1U1S-AMD-D5", "1U单路", "1S", "AMD9", "参数推算", "", "整机",
     "1 颗 EPYC；4×32GB DDR5；2×960GB SSD；2×2.4TB；RAID 730-8i", "B2U*1S*1U",
     "EPYC 9004 单路"),
    ("T-2U1S-AMD-D5", "2U单路", "1S", "AMD9", "参数推算", "", "整机",
     "1 颗 EPYC；4×32GB DDR5；2×960GB SSD；2×2.4TB；RAID 730-8i", "B2U*1S",
     "EPYC 9004 单路"),
    ("T-GPU8-D5", "八卡", "GPU8", "SPR", "参数推算", "|WA5480 G3|", "整机",
     "2 颗 CPU；8×64GB DDR5；2×960GB SSD；8×RTX 4090。无独立 RAID 卡", "BGPU8",
     "问天 WA5480 G3 报价 323399 不含显卡：2×6530 / 8×64GB / 2×960GB / 4×2700W。底座扣掉这些部件，标准配置再加 8 块 4090。HGX 不进这套。"),
]
EXTRA_BOM = {
    "T-LC-D5": [("MEM-DDR5-32", 8), ("4XB7A72438", 2)],
    "T-4S-4U-D5": [("MEM-DDR5-32", 8), ("4XB7A83970", 4), ("7Y37A01083", 1)],
    "T-4S-2U-D5": [("MEM-DDR5-32", 8), ("4XB7A83970", 4), ("7Y37A01083", 1)],
    "T-8S-D5": [("MEM-DDR5-32", 16), ("4XB7A83970", 8), ("7Y37A01083", 2)],
    "T-TWR2S-D5": [("MEM-DDR5-32", 8), ("4XB7A72439", 2), ("4XB7A83970", 3), ("7Y37A01083", 1)],
    "T-HD-D5": [("MEM-DDR5-32", 4), ("4XB7A72438", 1)],
    "T-BL2-D5": [("MEM-DDR5-32", 8), ("4XB7A72438", 1), ("4XB7A83970", 1)],
    "T-BL4-D5": [("MEM-DDR5-32", 8), ("4XB7A72438", 2), ("4XB7A83970", 2)],
    "T-1U1S-AMD-D5": [("MEM-DDR5-32", 4), ("4XB7A72439", 2), ("4XB7A83970", 2), ("7Y37A01083", 1)],
    "T-2U1S-AMD-D5": [("MEM-DDR5-32", 4), ("4XB7A72439", 2), ("4XB7A83970", 2), ("7Y37A01083", 1)],
    "T-GPU8-D5": [("MEM-DDR5-64", 8), ("4XB7A72439", 2), ("GPU-RTX4090", 8)],
}

# 工作站按今天的同等能力重置，不套服务器的 8 条内存和 10K SAS
WS_TEMPLATES = [
    ("T-WS1", "工作站单路", "1S", "E", "参数推算", "", "整机",
     "1 颗 CPU；2×16GB DDR4 UDIMM；1×512GB 固态；1×2TB SATA。无独立 RAID", "BWS1",
     "单路工作站。内存是 UDIMM，不是服务器 RDIMM。底座是假设值，见推算规则。"),
    ("T-WS2", "工作站双路", "2S", "SKL", "参数推算", "", "整机",
     "2 颗 CPU；2×32GB DDR4 RDIMM；1×512GB 固态；1×2TB SATA。无独立 RAID", "BWS2",
     "双路至强工作站用同型 RDIMM，只配 64GB。不用企业固态、10K SAS 和阵列卡。"),
]
WS_PARTS = [
    ("MEM-UDIMM-16", "内存", "UDIMM", "", "16GB DDR4 UDIMM", "16GB / UDIMM",
     "=ROUND(P_MEM32*K_UDIMM,0)", "参数推算", "无官网价。16GB UDIMM = 32GB RDIMM × 系数", "2026-10-23", "只用于工作站"),
    ("SSD-WS-512", "硬盘", "SSD", "SSD", "512GB 工作站固态", "512GB / SATA",
     "=ROUND(P_SSD480*K_SSD_WS,0)", "参数推算", "无官网价。工作站固态 = 480GB 企业固态 × 系数", "2026-10-23", "只用于工作站"),
    ("HDD-WS-2T", "硬盘", "HDD", "", "2TB 工作站机械盘", "2TB / SATA",
     "=ROUND(P_HDD2T*K_HDD_WS,0)", "参数推算", "无官网价。工作站机械盘 = 2TB 企业 SATA × 系数", "2026-10-23", "只用于工作站"),
]
WS_BOM = {
    "T-WS1": [("MEM-UDIMM-16", 2), ("SSD-WS-512", 1), ("HDD-WS-2T", 1)],
    "T-WS2": [("4X77A08633", 2), ("SSD-WS-512", 1), ("HDD-WS-2T", 1)],
}
WS_RULES = [
    (51, "K_UDIMM", 0.25, "0.00", "16GB UDIMM", "16GB UDIMM ÷ 32GB 服务器 RDIMM"),
    (52, "K_SSD_WS", 0.40, "0.00", "工作站固态", "512GB 工作站固态 ÷ 480GB 企业固态"),
    (53, "K_HDD_WS", 0.60, "0.00", "工作站机械盘", "2TB 工作站机械盘 ÷ 2TB 企业 SATA"),
    (54, "B_WS1", 4000, "0", "单路工作站底座", "机箱+主板+电源。没有服务器冗余电源和背板，低于入门服务器底座"),
    (55, "B_WS2", 8000, "0", "双路工作站底座", "双路主板+机箱+单电源。低于塔式服务器底座（2U 服务器底座 × 0.85）"),
]

ZW = re.compile(r"[\u200b\u200c\u200d\ufeff\xa0]")


def clean(s):
    return ZW.sub("", str(s)).strip()


def norm(s):
    return re.sub(r"[\s\-_]", "", clean(s)).upper()


def extend_pilot():
    """在试点体系上补老代际 CPU、液冷 DDR5 模板。已有键保持原 PN，试点锚价不变。"""
    existing = {(s, g, t) for s, g, t, _, _ in pilot.CPU_MAP}
    parts, cpu_map, seen = [], [], set()

    def add_part(pn, desc, param, formula):
        if pn in seen:
            return
        seen.add(pn)
        parts.append((pn, "CPU", "Intel/AMD", "", desc, param, formula, "参数推算", "代际系数折算", "2026-10-23", "老代际或新补档次"))

    for cls, qty in CLASS_QTY.items():
        for gen, k in GEN_K.items():
            for tier in ("标准", "入门"):
                if (cls, gen, tier) in existing:
                    continue
                ent = tier == "入门"
                pn = f"CPU-X-{gen}" + ("-ENT" if ent else "")
                add_part(pn, f"{GEN_DESC[gen]} {'入门' if ent else '标准'}档", gen,
                         f"=P_CPU_CL{k}" + ("*K_CPU_ENT" if ent else ""))
                cpu_map.append((cls, gen, tier, pn, qty))
    for gen in E_GENS + ["CL", "ICX", "SPR", "XEON6"]:
        for tier in ("标准", "入门"):
            if ("1S", gen, tier) in existing:
                continue
            ent = tier == "入门"
            pn = f"CPU-E-{gen}" + ("-ENT" if ent else "")
            add_part(pn, f"单路至强 E/E3 · {GEN_DESC.get(gen, gen)}", gen,
                     f"=P_CPU_E{GEN_K[gen]}" + ("*K_CPU_ENT" if ent else ""))
            cpu_map.append(("1S", gen, tier, pn, 1))
    for gen in ("OLD", "NHM", "SNB", "HSW", "SKL", "XEON6", "AMD", "AMD9", "HYGON"):
        if ("GPU", gen, "标准") in existing:
            continue
        pn = f"CPU-GPU-{gen}"
        add_part(pn, f"GPU 机 {GEN_DESC.get(gen, gen)}", gen, f"=P_CPU_CL{GEN_K[gen]}")
        cpu_map.append(("GPU", gen, "标准", pn, 2))
    if ("1S", "AMD9", "标准") not in existing:
        cpu_map.append(("1S", "AMD9", "标准", "CPU-EPYC-9", 1))
    parts.append((
        "CPU-KP5250", "CPU", "鲲鹏", "", "鲲鹏 920 5250 48核", "KP / 48C",
        "=P_CPU_KP", "参数推算", "京东同店差价与中关村在线 12 盘配置", "2026-10-25",
        "标准档。5220 和 7260 不单列",
    ))
    for cls, qty in (("2S", 2), ("4S", 4), ("1S", 1)):
        cpu_map.append((cls, "KP", "标准", "CPU-KP5250", qty))
    extra_cpu = [
        ("CPU-KP916", "鲲鹏", "鲲鹏 916 5130 32核", "KP916 / 32C", "=P_CPU_KP916",
         "5250 减去京东同店 5220 差价", "32核 4 通道，与 5220 同档，主频 2.4"),
        ("CPU-ALTRA", "Ampere", "Ampere Altra Q80-30 80核", "ALTRA / 80C", "=P_CPU_ALTRA",
         "CompSource 1508.95 美元，按 6.718 和 13% 增值税", "标准档。Altra Max 不单列"),
        ("CPU-FT64", "飞腾", "飞腾 FT-2000+/64 64核", "FT64 / 64C", "=P_CPU_FT64",
         "SR358F V2 配置价 35000 扣掉单路底座和已知部件", "单路"),
        ("CPU-S2500", "飞腾", "飞腾腾云 S2500 64核", "S2500 / 64C", "=P_CPU_S2500",
         "东莞理工 2023-06-16 成交 88500，扣掉底座、内存、硬盘和麒麟授权", "双路、四路共用这一颗"),
        ("CPU-LS3B", "龙芯", "龙芯 3B4000 4核", "LS3B / 4C", "=P_CPU_LS3B",
         "NF3200L 市场价 30000 扣掉 2U 底座和已知部件", "双路、四路共用这一颗"),
    ]
    for pn, brand, desc, param, formula, source, remark in extra_cpu:
        parts.append((pn, "CPU", brand, "", desc, param, formula, "参数推算", source, "2026-10-25", remark))
    cpu_map.extend([
        ("2S", "KP916", "标准", "CPU-KP916", 2),
        ("2S", "ALTRA", "标准", "CPU-ALTRA", 2),
        ("1S", "FT64", "标准", "CPU-FT64", 1),
        ("2S", "S2500", "标准", "CPU-S2500", 2),
        ("4S", "S2500", "标准", "CPU-S2500", 4),
        ("2S", "LS3B", "标准", "CPU-LS3B", 2),
        ("4S", "LS3B", "标准", "CPU-LS3B", 4),
        ("GPU8", "SPR", "标准", "CPU-6430", 2),
        ("GPU8", "XEON6", "标准", "CPU-6530P", 2),
    ])
    parts.append(("MEM-DDR5-64", "内存", "DDR5", "", "64GB DDR5 RDIMM", "64GB / DDR5",
                  "=ROUND(P_MEM32*K_DDR5*2,0)", "参数推算", "无 64GB 单品。按 2 条 32GB DDR5", "2026-10-25",
                  "只用于八卡。报价里的 8 条 64GB 用这一条扣"))

    pilot.PARTS = pilot.PARTS + parts + WS_PARTS
    pilot.CPU_MAP = pilot.CPU_MAP + cpu_map
    pilot.TEMPLATES = pilot.TEMPLATES + EXTRA_TEMPLATES + WS_TEMPLATES
    pilot.BOM = {**pilot.BOM, **EXTRA_BOM, **WS_BOM}


def write_old_gens(wb, ws):
    ws["A43"] = "老代际 CPU 折算（二代至强之前；内存、硬盘仍按标准配置）"
    ws["A43"].font = FB
    labels = {44: "Skylake", 45: "Haswell/Broadwell", 46: "Sandy/Ivy Bridge", 47: "Nehalem/Westmere", 48: "2008 前"}
    for r, named, val, note in OLD_GENS:
        ws.cell(r, 1, labels[r]).font = F
        pilot.yellow(ws.cell(r, 2), val, "0.00")
        ws.cell(r, 3, note).font = F
        pilot.add_name(wb, named, f"'推算规则'!$B${r}")


def write_workstation_rules(wb, ws):
    ws["A50"] = "工作站（今天重置同等能力；黄字可改。不进主机设备）"
    ws["A50"].font = FB
    for r, named, val, fmt, label, note in WS_RULES:
        ws.cell(r, 1, label).font = F
        pilot.yellow(ws.cell(r, 2), val, "#,##0" if fmt == "0" else "0.00")
        ws.cell(r, 3, note).font = F
        pilot.add_name(wb, named, f"'推算规则'!$B${r}")
    ws["A57"] = "鲲鹏 920 5250"
    ws["A57"].font = F
    pilot.yellow(ws.cell(57, 2), 14500, "#,##0")
    ws.cell(57, 3, "单颗。2U 双路底座仍用 16060，多出来的是两颗 5250。品牌系数不再乘").font = F
    pilot.add_name(wb, "P_CPU_KP", "'推算规则'!$B$57")
    for row, label, price, note, name in (
        (58, "鲲鹏 916 5130", 3500, "单颗。5250 为 14500，京东同店 5220 低约 10900，916 与 5220 同为 32 核 4 通道", "P_CPU_KP916"),
        (59, "Ampere Altra Q80-30", 11500, "单颗含税。1508.95 美元 × 6.718 × 1.13。80 核与 128 核不拆", "P_CPU_ALTRA"),
        (60, "飞腾 FT-2000+/64", 18000, "单颗。SR358F V2 的 35000 配置扣掉单路底座、2 条 32GB、4TB、480GB 档固态和 RAID", "P_CPU_FT64"),
        (61, "飞腾腾云 S2500", 25000, "单颗。2023-06-16 成交 88500 扣掉 2U 底座、4 条 32GB、3 块 480GB 和麒麟三年授权 10560。双万兆网卡没有单列", "P_CPU_S2500"),
        (62, "龙芯 3B4000", 2200, "单颗。NF3200L 市场价 30000 扣掉 2U 底座、32GB 档内存、960GB 和 4 块 2TB。报价当时写的是面议", "P_CPU_LS3B"),
    ):
        ws.cell(row, 1, label).font = F
        pilot.yellow(ws.cell(row, 2), price, "#,##0")
        ws.cell(row, 3, note).font = F
        pilot.add_name(wb, name, f"'推算规则'!$B${row}")
    ws["A64"] = "八卡 PCIe（不含显卡的机箱报价；标准配置另加 8 块 4090）"
    ws["A64"].font = FB
    ws["A65"] = "八卡机箱报价"
    ws["A65"].font = F
    pilot.yellow(ws.cell(65, 2), 323399, "#,##0")
    ws.cell(65, 3, "问天 WA5480 G3。2×金牌 6530 / 8×64GB / 2×960GB / 4×2700W。配置里没有显卡。联想知识库 2026-10-22，不是配置器实测").font = F
    pilot.add_name(wb, "P_GPU8", "'推算规则'!$B$65")
    ws["A66"] = "八卡底座"
    ws["A66"].font = F
    ws.cell(66, 2, "=P_GPU8-(2*P_CPU_CL*K_SPR+8*P_MEM64+2*P_SSD960)").font = F
    ws.cell(66, 2).number_format = "#,##0"
    ws.cell(66, 3, "6530 按 SPR 金牌。64GB 按 2 条 32GB DDR5。电源留在底座").font = FN
    pilot.add_name(wb, "B_GPU8", "'推算规则'!$B$66")
    ws["A68"] = "四节点机框"
    ws["A68"].font = F
    pilot.yellow(ws.cell(68, 2), 23039, "#,##0")
    ws.cell(68, 3, "联想 ThinkSystem D2 机箱 7X20A003NA。SHI 售价 3454 美元 × 6.6703，四舍五入。2U、最多 4 节点，含 2×2000W、风扇、8 口 10Gb SFP+、x16 转接、导轨和 3 年上门。不含 CPU、内存、硬盘和节点。MSRP 4689 美元，库存为 0。https://www.shi.com/product/34092428/Lenovo-Thinksystem-D2-7X20").font = F
    pilot.add_name(wb, "P_FRAME", "'推算规则'!$B$68")


def load_source():
    df = pd.read_excel(SRC)
    df["原始行号"] = df.index + 2
    return df[df["设备二级分类"] == "主机设备"].copy()


def text_or_blank(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value)


def rack_height(value):
    text = text_or_blank(value)
    found = re.search(r"(\d+)", text)
    return int(found.group(1)) if found else None


def vendor_codes(vendors):
    used = {"LNV"}
    codes = {}
    for vendor in vendors:
        letters = re.sub(r"[^A-Za-z]", "", vendor.split("/")[-1]).upper()[:4] or "OTH"
        code, n = letters, 2
        while code in used:
            code = f"{letters[:3]}{n}"
            n += 1
        used.add(code)
        codes[vendor] = code
    return codes


def append_vendor(src, vendor, code, std_rows, map_rows, drop_rows):
    grouped = defaultdict(list)
    for rec in src.to_dict("records"):
        model = clean(rec["设备型号"])
        series = text_or_blank(rec["设备系列"])
        l3 = text_or_blank(rec["设备三级分类"])
        hit = x86.classify(vendor, series, model, l3, rack_height(rec["机架高度(U)"]))
        if hit["drop"]:
            map_rows.append([rec["原始行号"], vendor, series, rec["设备型号"], l3, int(rec["整机价格"]),
                             "剔除", "", "", ""])
            drop_rows.append([rec["原始行号"], vendor, series, rec["设备型号"], l3, int(rec["整机价格"]), hit["drop"]])
            continue
        grouped[norm(hit["model"])].append((rec, hit))
    for i, key in enumerate(sorted(grouped), 1):
        items = grouped[key]
        chosen = next((h for _, h in items if h["tid"]), items[0][1])
        originals = [rec for rec, _ in items]
        primary = next((o for o in originals if norm(clean(o["设备型号"])) == norm(chosen["model"])), originals[0])
        alias_list = [clean(o["设备型号"]) for o in originals if clean(o["设备型号"]) != chosen["model"]]
        prices = sorted({int(o["整机价格"]) for o in originals})
        fix = [chosen["note"]] if chosen["note"] else []
        if len(prices) > 1:
            fix.append("合并原值价格 " + " / ".join(f"{p:,}" for p in prices) + f"，原价取 {int(primary['整机价格']):,}")
        is_ws = chosen["cat"] == "工作站"
        if is_ws:
            fix.append("从主机设备拆出，按工作站配置定价")
        std_rows.append(dict(
            sid=f"{code}-H{i:04d}", vendor=vendor, series=chosen["series"], model=chosen["model"],
            full=chosen["full"], aliases=" | ".join(alias_list),
            scene=primary["业务场景"], l1=primary["设备一级分类"],
            l2="工作站" if is_ws else primary["设备二级分类"], l3=chosen["l3"],
            cat=chosen["cat"], tid=chosen["tid"], tier=chosen["tier"], gen=chosen["gen"],
            u=chosen["u"] if chosen["u"] is not None else rack_height(primary["机架高度(U)"]),
            grade=primary["设备档次"], price=int(primary["整机价格"]), verify=chosen["verify"],
            fix="；".join(fix), rows=", ".join(str(o["原始行号"]) for o in originals),
            note=text_or_blank(primary["备注"]), region="", platform="",
            release=chosen["release"], date_basis=chosen["date_basis"], sockets=chosen["sockets"],
        ))
        sid = std_rows[-1]["sid"]
        for rec, hit in items:
            same = clean(rec["设备型号"]) == chosen["model"]
            action = "直接使用" if same else "规范型号"
            if is_ws:
                action = "拆出工作站" if same else "拆出工作站（作为别名）"
            map_rows.append([rec["原始行号"], vendor, rec["设备系列"], rec["设备型号"], rec["设备三级分类"],
                             int(rec["整机价格"]), action, sid, chosen["model"], ""])


def resolve(hosts):
    """把原表每一行落到一个标准型号或剔除清单，漏一行就报错。"""
    std_rows, map_rows, drop_rows = [], [], []
    for mod in VENDORS:
        vendor = mod.V
        src = hosts[hosts["厂商"] == vendor]
        by_model = {str(m): r for m, r in zip(src["设备型号"], src.to_dict("records"))}
        used = set()
        prefix = {"联想/Lenovo": "LNV"}[vendor]
        for i, rec in enumerate(mod.STD, 1):
            model, series, full, l3, cat, tid, tier, gen, u, verify, note, aliases = rec[:12]
            new_vendor = rec[12] if len(rec) > 12 else vendor
            sid = f"{prefix}-H{i:04d}"
            originals = []
            for a in aliases:
                if a not in by_model:
                    raise SystemExit(f"{vendor} 原表找不到：{a!r}")
                if a in used:
                    raise SystemExit(f"{vendor} 原值重复映射：{a!r}")
                used.add(a)
                originals.append(by_model[a])
            primary = next((o for o in originals if norm(o["设备型号"]) == norm(model)), originals[0])
            alias_list = [clean(o["设备型号"]) for o in originals if clean(o["设备型号"]) != model]
            prices = sorted({int(o["整机价格"]) for o in originals})
            fix = [note] if note else []
            if len(prices) > 1:
                fix.append("合并原值价格 " + " / ".join(f"{p:,}" for p in prices) + f"，原价取 {int(primary['整机价格']):,}")
            if series != primary["设备系列"] and f"原表系列" not in note:
                fix.append(f"原表系列 {primary['设备系列']}")
            if new_vendor != vendor:
                fix.append(f"原表厂商 {vendor}")
            is_ws = cat == "工作站"
            if is_ws:
                fix.append("从主机设备拆出，按工作站配置定价")
            rel, basis = x86.release_of(gen)
            std_rows.append(dict(
                sid=sid, vendor=new_vendor, series=series, model=model, full=full, aliases=" | ".join(alias_list),
                scene=primary["业务场景"], l1=primary["设备一级分类"], l2="工作站" if is_ws else primary["设备二级分类"], l3=l3,
                cat=cat, tid=tid or "", tier=tier, gen=gen, u=u, grade=primary["设备档次"],
                price=int(primary["整机价格"]), verify=verify, fix="；".join(fix),
                rows=", ".join(str(o["原始行号"]) for o in originals), note=text_or_blank(primary["备注"]),
                region="", platform="", release=rel, date_basis=basis, sockets=x86.sockets_of(tid),
            ))
            meta = getattr(mod, "META", {}).get(model)
            if meta:
                std_rows[-1]["region"], std_rows[-1]["platform"] = meta
            for o in originals:
                action = "直接使用" if clean(o["设备型号"]) == model and o["设备型号"] == model else "作为别名"
                if action == "作为别名" and clean(o["设备型号"]) == model:
                    action = "直接使用（去除不可见字符）"
                if cat == "工作站":
                    action = "拆出工作站" if action.startswith("直接使用") else "拆出工作站（作为别名）"
                map_rows.append([o["原始行号"], vendor, o["设备系列"], o["设备型号"], o["设备三级分类"], int(o["整机价格"]),
                                 action, sid, model, new_vendor if new_vendor != vendor else ""])
        for model, reason in mod.DROP:
            if model not in by_model:
                raise SystemExit(f"{vendor} 剔除项原表找不到：{model!r}")
            if model in used:
                raise SystemExit(f"{vendor} 剔除项与标准型号重复：{model!r}")
            used.add(model)
            o = by_model[model]
            map_rows.append([o["原始行号"], vendor, o["设备系列"], o["设备型号"], o["设备三级分类"], int(o["整机价格"]),
                             "剔除", "", "", ""])
            drop_rows.append([o["原始行号"], vendor, o["设备系列"], o["设备型号"], o["设备三级分类"], int(o["整机价格"]), reason])
        missing = sorted(set(by_model) - used)
        if missing:
            raise SystemExit(f"{vendor} 未处理的原值 {len(missing)} 条：{missing}")
    others = sorted(v for v in hosts["厂商"].unique() if v != "联想/Lenovo")
    codes = vendor_codes(others)
    for vendor in others:
        src = hosts[hosts["厂商"] == vendor]
        append_vendor(src, vendor, codes[vendor], std_rows, map_rows, drop_rows)
    map_rows.sort(key=lambda r: r[0])
    gaps = []
    for vendor, sub in hosts.groupby("厂商"):
        gaps.extend(x86.missing_for(vendor, list(sub["设备型号"].astype(str))))
    return std_rows, map_rows, drop_rows, gaps


DEV_HEAD = [
    "序号", "标准ID", "厂商", "设备系列", "设备型号", "官方全称", "别名", "业务场景", "设备一级分类", "设备二级分类",
    "设备三级分类", "机型类别", "模板ID", "档次", "代际组", "机架高度(U)", "设备档次", "原整机价格(元)",
    "CPU或模块PN", "数量", "单价(元)", "CPU/模块小计(元)", "内存(元)", "硬盘(元)", "RAID(元)", "GPU(元)", "底座(元)",
    "型号锚价(元)", "品牌系数", "修正后整机价格(元)", "修正/原价", "价格口径", "核实状态", "修正说明", "原始行号", "原备注",
    "销售范围", "同平台型号", "机器类型", "发布日期", "日期口径", "停产日期", "停保日期", "是否停产", "生命周期状态",
    "是否支持三方维保", "三方维保说明", "CPU插槽数", "内存槽数", "最大硬盘位数", "CPU功耗上限(W)", "依据链接",
]


def write_devices(ws, rows):
    pilot.header(ws, DEV_HEAD)
    T = "标准配置模板"
    TA, TC, TD, TE, TF = (f"{T}!${c}$2:${c}$60" for c in "ACDEF")

    def tcol(c, r):
        return f'IFERROR(INDEX({T}!${c}$2:${c}$60,MATCH($M{r},{TA},0)),"")'

    for i, d in enumerate(rows):
        r = i + 2
        vals = [i + 1, d["sid"], d["vendor"], d["series"], d["model"], d["full"], d["aliases"], d["scene"], d["l1"],
                d["l2"], d["l3"], d["cat"]]
        for c, v in enumerate(vals, 1):
            ws.cell(r, c, v).font = F
        pilot.yellow(ws.cell(r, 13), d["tid"] or None)
        pilot.yellow(ws.cell(r, 14), d["tier"] or None)
        pilot.yellow(ws.cell(r, 15), d["gen"] or None)
        pilot.yellow(ws.cell(r, 16), d["u"], "0")
        ws.cell(r, 17, d["grade"]).font = F
        ws.cell(r, 18, d["price"]).number_format = "#,##0"
        ws.cell(r, 18).font = F
        key = f'INDEX({TC},MATCH($M{r},{TA},0))&"|"&$O{r}&"|"&$N{r}'
        ws.cell(r, 19, f'=IF($M{r}="","",IFERROR(INDEX(CPU对照!$E$2:$E$400,MATCH({key},CPU对照!$A$2:$A$400,0)),"缺CPU键"))')
        ws.cell(r, 20, f'=IF($M{r}="","",IFERROR(INDEX(CPU对照!$F$2:$F$400,MATCH({key},CPU对照!$A$2:$A$400,0)),""))')
        ws.cell(r, 21, f'=IF(OR(S{r}="",S{r}="缺CPU键"),"",IFERROR(INDEX(部件库!$G:$G,MATCH(S{r},部件库!$A:$A,0)),""))')
        ws.cell(r, 22, f'=IF(OR(T{r}="",U{r}=""),"",T{r}*U{r})')
        for c, tc in zip(range(23, 28), "JKLMI"):
            ws.cell(r, c, f'=IF($M{r}="","",{tcol(tc, r)})')
        ws.cell(r, 28, f'=IF(OR($M{r}="",V{r}=""),"",V{r}+W{r}+X{r}+Y{r}+Z{r}+AA{r})')
        ws.cell(r, 29, f'=IF($M{r}="","",IF(OR({own_test(r)}),1,IFERROR(VLOOKUP($C{r},品牌系数!$A$2:$B$300,2,FALSE),1)))')
        ws.cell(r, 30, f'=IF(AB{r}="",R{r},ROUND(AB{r}*IF(AC{r}="",1,AC{r}),0))')
        ws.cell(r, 31, f'=IF(OR(R{r}="",R{r}=0),"",AD{r}/R{r})')
        ws.cell(r, 32,
                f'=IF($M{r}="","原价保留（未锚定）",IF(AB{r}="","缺CPU键",'
                f'IF(AND($N{r}="标准",$O{r}=INDEX({TD},MATCH($M{r},{TA},0)),'
                f'ISNUMBER(SEARCH("|"&$E{r}&"|",INDEX({TF},MATCH($M{r},{TA},0))))),'
                f'INDEX({TE},MATCH($M{r},{TA},0)),"参数推算")))')
        ws.cell(r, 33, d["verify"]).font = FR if d["verify"] != "官方型号" else F
        ws.cell(r, 34, d["fix"]).font = F
        ws.cell(r, 35, d["rows"]).font = F
        ws.cell(r, 36, d["note"]).font = FN
        ws.cell(r, 37, d.get("region") or None).font = F
        ws.cell(r, 38, d.get("platform") or None).font = F
        ws.cell(r, 40, d.get("release") or None).font = F
        ws.cell(r, 41, d.get("date_basis") or None).font = F
        # 42 停产日期 AP，43 停保日期 AQ。日期未填时两列公式留空。
        ws.cell(r, 44, f'=IF(AP{r}="","",IF(AP{r}<=TODAY(),"是","否"))').font = F
        ws.cell(r, 45,
                f'=IF(AND(AP{r}="",AQ{r}=""),"",'
                f'IF(AND(AQ{r}<>"",AQ{r}<=TODAY()),"已停保",'
                f'IF(AND(AP{r}<>"",AP{r}<=TODAY()),"停产仍在保","在售")))').font = F
        ws.cell(r, 46, "待核" if d["verify"] != "官方型号" else "是").font = F
        if d.get("sockets"):
            ws.cell(r, 48, d["sockets"]).font = F
        for c in range(19, 33):
            ws.cell(r, c).font = F
            ws.cell(r, c).number_format = "0.00" if c in {29, 31} else "#,##0"
        ws.cell(r, 20).number_format = "0"
        if not d["tid"]:
            for c in range(19, 30):
                ws.cell(r, c).fill = GREY
    pilot.widths(ws, [6, 12, 22, 16, 22, 32, 28, 8, 8, 10, 14, 16, 12, 8, 8, 8, 8, 12,
                      14, 6, 10, 12, 10, 10, 10, 10, 10, 12, 10, 14, 9, 16, 9, 36, 14, 16])
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = f"A1:AZ{len(rows) + 1}"


FIELD_SPEC = [
    ("销售范围", "设备行", "全球 / 中国区 / 行业定制", "区分全球型号和中国区型号，避免把 SR658 当成另一款机器"),
    ("同平台型号", "设备行", "官方型号", "同一台机器的另一套官方名字。SR658 填 SR650。不同平台不得填写"),
    ("机器类型", "设备行", "如 7X06、7D2F，多个用 |", "查官方配件和维保资格时用，不参与锚价"),
    ("发布日期", "设备行", "YYYY-MM", "计算设备年龄。这次只填代际代表年的 1 月，不是官方发布日"),
    ("日期口径", "设备行", "代际推算", "标明发布日期是代际代表年，不是官网日期"),
    ("品牌系数", "品牌系数表，设备行引用", "0.75–1.25", "同模板同档次同代际下，该品牌原价中位数 ÷ 联想。只乘在有模板的锚价上"),
    ("停产日期", "设备行", "YYYY-MM", "厂商停止销售。是否停产由它和今天的日期算出"),
    ("停保日期", "设备行", "YYYY-MM", "原厂停止支持，也就是 EOSL。停保系数用询价日减去这一天"),
    ("是否停产", "设备行，公式", "是 / 否", "停产日期早于今天为是。不单独手填"),
    ("生命周期状态", "设备行，公式", "在售 / 停产仍在保 / 已停保", "由停产日期和停保日期推出。报价按这三档取停保系数"),
    ("是否支持三方维保", "设备行", "是 / 否 / 受限 / 待核", "否＝不报价。受限＝能保，但有原厂许可、固件锁或硬盘不返还等条件"),
    ("三方维保说明", "设备行", "短句", "只在「受限」或「否」时填写原因"),
    ("CPU插槽数", "主机设备", "整数", "校验客户配置是否装得下。不乘进当前锚价"),
    ("内存槽数", "主机设备", "整数", "同上。SR550 是 12，SR590 是 16"),
    ("最大硬盘位数", "主机设备", "整数", "同上"),
    ("CPU功耗上限(W)", "主机设备", "整数", "同上。SR550 为 125，SR590 为 150"),
    ("依据链接", "设备行", "官方页面 URL", "系列和型号以这个链接为准。没有链接的行保持待核"),
    ("原厂续保参考价", "单独表", "型号 × 服务等级 × 日期", "用来核对三方报价不要高于原厂的 30%–70%。不放进每一行设备"),
    ("购买年份、序列号", "询价单", "每台设备一条", "同一型号不同机器的停保年限不同，不能写在型号上"),
    ("服务等级、区域、数量", "询价单", "合同条件", "报价时再乘系数"),
    ("备件单价、年故障率", "备件表", "按部件", "算成本下限，不写在整机型号上"),
]


FRAME_ROWS = [
    ("F-HD-2", "T-HD", "标准", "CL", 2, None,
     "2 节点整框。没有 2 节点机箱报价，整框锚价留空。"),
    ("F-HD-4", "T-HD", "标准", "CL", 4, "P_FRAME",
     "4 节点整机。机框是 D2 7X20A003NA。节点底座仍是 2U×0.75，不从机框里扣电源和风扇。"),
    ("F-HD-2-D5", "T-HD-D5", "标准", "SPR", 2, None,
     "2 节点 DDR5。没有 2 节点机箱报价，整框锚价留空。"),
    ("F-HD-4-D5", "T-HD-D5", "标准", "SPR", 4, "P_FRAME",
     "4 节点 DDR5 整机。机框沿用 D2，没有单独的 DDR5 机箱报价。"),
    ("F-LC", "T-LC", "标准", "CL", None, None,
     "液冷托盘。托盘数和机框都未填，整框锚价为空。节点锚价是单托盘。"),
    ("F-LC-D5", "T-LC-D5", "标准", "SPR", None, None,
     "液冷 DDR5 托盘。托盘数和机框都未填。"),
]


def write_frame(ws):
    """整框锚价 = 节点数 × 节点锚价 + 机框。机框留空时不算整框价，设备库不引用。"""
    ws["A1"] = "整框加总"
    ws["A1"].font = FT
    ws["A2"] = (
        "整框锚价 = 节点数 × 节点锚价 + 机框。节点锚价来自现有模板：高密单节点或液冷托盘，"
        "等于该模板的底座 + CPU + 内存 + 硬盘 + RAID + GPU。机框只含中板、整框电源、风扇和管理模块。"
        "交换和机柜不在这里。节点数是黄字。四节点机框取推算规则的 P_FRAME，留空或为 0 时整框锚价留空。"
        "设备库里的高密行仍是单节点或单托盘，不改成整框价。其他品牌只对节点锚价乘品牌系数，机框不再乘。"
    )
    ws["A2"].font = FN
    ws["A2"].alignment = WRAP
    ws.merge_cells("A2:O2")
    ws.row_dimensions[2].height = 48
    heads = ["整框ID", "节点模板", "档次", "代际组", "节点数", "机框(元)",
             "节点CPU(元)", "节点内存(元)", "节点硬盘(元)", "节点RAID(元)", "节点GPU(元)", "节点底座(元)",
             "节点锚价(元)", "整框锚价(元)", "说明"]
    for c, h in enumerate(heads, 1):
        cell = ws.cell(4, c, h)
        cell.font = FB
        cell.fill = pilot.HEAD
        cell.alignment = WRAP
    for i, (fid, tid, tier, gen, nodes, frame, note) in enumerate(FRAME_ROWS):
        r = 5 + i
        ws.cell(r, 1, fid).font = F
        pilot.yellow(ws.cell(r, 2), tid)
        pilot.yellow(ws.cell(r, 3), tier)
        pilot.yellow(ws.cell(r, 4), gen)
        pilot.yellow(ws.cell(r, 5), nodes, "0")
        if frame:
            ws.cell(r, 6, f"={frame}").number_format = "#,##0"
            ws.cell(r, 6).font = F
        else:
            pilot.yellow(ws.cell(r, 6), None, "#,##0")
        key = (
            f'INDEX(标准配置模板!$C$2:$C$60,MATCH($B{r},标准配置模板!$A$2:$A$60,0))'
            f'&"|"&$D{r}&"|"&$C{r}'
        )
        ws.cell(
            r, 7,
            f'=IF($B{r}="","",IFERROR('
            f'INDEX(CPU对照!$F$2:$F$400,MATCH({key},CPU对照!$A$2:$A$400,0))'
            f'*INDEX(部件库!$G:$G,MATCH(INDEX(CPU对照!$E$2:$E$400,MATCH({key},CPU对照!$A$2:$A$400,0)),部件库!$A:$A,0))'
            f',""))',
        ).number_format = "#,##0"
        for c, tc in ((8, "J"), (9, "K"), (10, "L"), (11, "M"), (12, "I")):
            ws.cell(
                r, c,
                f'=IF($B{r}="","",IFERROR(INDEX(标准配置模板!${tc}$2:${tc}$60,MATCH($B{r},标准配置模板!$A$2:$A$60,0)),""))',
            ).number_format = "#,##0"
        ws.cell(r, 13, f'=IF(OR(G{r}="",H{r}=""),"",G{r}+H{r}+I{r}+J{r}+K{r}+L{r})').number_format = "#,##0"
        ws.cell(
            r, 14,
            f'=IF(OR(NOT(ISNUMBER(E{r})),NOT(ISNUMBER(F{r})),E{r}<=0,F{r}<=0,M{r}=""),"",E{r}*M{r}+F{r})',
        ).number_format = "#,##0"
        ws.cell(r, 15, note).font = FN
        ws.cell(r, 15).alignment = WRAP
        for c in range(7, 15):
            ws.cell(r, c).font = F
        ws.row_dimensions[r].height = 32
    pilot.widths(ws, [14, 14, 10, 12, 10, 12, 14, 14, 14, 14, 12, 14, 14, 14, 62])
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:O{4 + len(FRAME_ROWS)}"
    ws.row_dimensions[4].height = 30


def write_field_spec(ws):
    ws["A1"] = "设备主数据字段（三方维保）"
    ws["A1"].font = FT
    ws["A2"] = "已有的厂商、系列、型号、别名、分类、模板、档次、代际、锚价和价格口径继续沿用。下表只列这次要补的。"
    ws["A2"].font = FN
    for c, h in enumerate(["字段", "放在哪", "取值", "为什么要"], 1):
        cell = ws.cell(4, c, h)
        cell.font = FB
        cell.fill = pilot.HEAD
    for i, row in enumerate(FIELD_SPEC, 5):
        for c, v in enumerate(row, 1):
            ws.cell(i, c, v).font = F
            ws.cell(i, c).alignment = WRAP
        ws.row_dimensions[i].height = 28
    pilot.widths(ws, [22, 18, 36, 62])
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:D{4 + len(FIELD_SPEC)}"


def write_table(ws, head, rows, wid):
    pilot.header(ws, head)
    for i, row in enumerate(rows, 2):
        for c, v in enumerate(row, 1):
            ws.cell(i, c, v).font = F
    pilot.widths(ws, wid)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{chr(64 + len(head))}{len(rows) + 1}"


def write_readme(ws, std_rows, map_rows, drop_rows):
    ws["A1"] = "DC 基础数据修正版 · 主机设备"
    ws["A1"].font = FT
    by_vendor = defaultdict(int)
    for m in map_rows:
        by_vendor[m[1]] += 1
    done = "、".join(f"{v} {n} 行" for v, n in by_vendor.items())
    hosts = [d for d in std_rows if d["cat"] != "工作站"]
    stations = [d for d in std_rows if d["cat"] == "工作站"]
    anchored = sum(1 for d in hosts if d["tid"])
    lines = [
        ("已完成批次", f"主机设备全部厂商已处理：{done}。其他二级分类仍以原表为准。"),
        ("报价口径", "今天重置一台同等能力的机器。内存和硬盘用现在的价格，不按停产年份降价。老机器只把 CPU 按代际系数折算。其他品牌在这个锚价上再乘品牌系数。"),
        ("结果", f"主机设备标准型号 {len(hosts)} 个，其中按模板锚定 {anchored} 个，未锚定 {len(hosts) - anchored} 个（原价保留）。工作站 {len(stations)} 个已拆出。剔除 {len(drop_rows)} 行。"),
        ("设备库", "只放主机设备。一行一个官方型号。原表与官方写法不同的型号放在「别名」，用 | 分隔。黄底列（模板、档次、代际组、机架高度）可改，改完锚价自动重算。"),
        ("工作站", "ThinkStation 不进设备库。单路用 UDIMM 和普通盘，双路只用 2 条服务器内存，都不加阵列卡。系数和底座在推算规则第 51–55 行，黄字可改。"),
        ("定价", "型号锚价 = 底座 + CPU + 内存 + 硬盘 + RAID + GPU。二代至强之前的服务器只把 CPU 按「推算规则」第 43–48 行的代际系数折算，内存、硬盘仍按同形态的今天价格。"),
        ("修正后整机价格", "有模板的取型号锚价 × 品牌系数；没有模板的保留原价，价格口径写「原价保留（未锚定）」。小型机、机箱、对不上官方规则的型号不定价。"),
        ("品牌系数", "假设值。同一模板、同一档次、同一代际，用该品牌官方型号的原价中位数除以联想。至少 3 组才采用，并限制在 0.75 到 1.25。不足的品牌系数为 1。黄字可改。"),
        ("鲲鹏 920", "机架按 5250 单颗 14500，见推算规则第 57 行。1U、单路、四路、4U 只换形态系数和 CPU 颗数。Atlas、集群不进这套价。代际组为 KP 时品牌系数固定为 1。"),
        ("另外五颗 CPU", "推算规则第 58 到 62 行：鲲鹏 916 5130 为 3500，Ampere Altra Q80-30 为 11500，飞腾 FT-2000+/64 为 18000，腾云 S2500 为 25000，龙芯 3B4000 为 2200。申威 3231 没有公开成交价，仍保留原价。这些代际的品牌系数固定为 1。"),
        ("惠普 Gen2–Gen7", "库里的 Gen5 按惠普的 G5。Gen2 到 Gen5 为 OLD，Gen6、Gen7 为 NHM。只补形态已在模板里的 49 行。不带代数的 DL360、BL460c，以及 DL165 等不在形态表里的型号，仍待核。"),
        ("八卡", "模板 T-GPU8-D5。标准配置是 2 颗 CPU、8 条 64GB DDR5、2 块 960GB、8 块 4090。底座来自问天 WA5480 G3 不含显卡的 323399。只套 WA5480 G3 和 G5。HGX、XE9680 的卡不是 4090，仍待核。"),
        ("整框加总", "整框锚价 = 节点数 × 节点锚价 + 机框。四节点机框是联想 D2 7X20A003NA，推算规则第 68 行 23039。2 节点和液冷没有机箱报价，整框锚价留空。设备库的高密行仍按单节点或单托盘计价。"),
        ("发布日期", "只填代际代表年的 1 月，日期口径写「代际推算」。停产日期和停保日期留空，所以是否停产和生命周期状态也是空的。"),
        ("待核", "没有套上模板的，修正价保留原价。已经套上模板但官方写法还没锁死的，仍按模板出价，三方维保填待核。都不删行。"),
        ("缺失型号", "原表里已经出现的系列，中间缺的代际只记在清单里，不新增设备行。"),
        ("原始映射", "原表每一行的去向：直接使用、作为别名、拆出工作站、剔除。可按原始行号回查，不会漏行。"),
        ("剔除清单", "官方不存在的型号，以及挂错二级分类的非服务器设备，写明原因。"),
        ("核实状态", "「官方型号」= 型号和代际确定；「待核」= 型号或配置需要人工确认，红字显示。"),
    ]
    for i, (k, v) in enumerate(lines):
        ws.cell(3 + i, 1, k).font = FB
        ws.cell(3 + i, 2, v).font = F
        ws.cell(3 + i, 2).alignment = WRAP
        ws.row_dimensions[3 + i].height = 32
    pilot.widths(ws, [16, 110])


def write_brand_coeffs(ws, rows):
    from statistics import median
    groups = defaultdict(lambda: defaultdict(list))
    anchor = "联想/Lenovo"
    for d in rows:
        if d["tid"] and d["verify"] == "官方型号" and d["gen"] not in OWN_CPU:
            groups[(d["tid"], d["tier"], d["gen"])][d["vendor"]].append(d["price"])
    ratios = defaultdict(list)
    for by in groups.values():
        if anchor not in by or len(by[anchor]) < 2:
            continue
        base = median(by[anchor])
        if base <= 0:
            continue
        for vendor, prices in by.items():
            if vendor == anchor or len(prices) < 2:
                continue
            ratios[vendor].append(median(prices) / base)
    pilot.header(ws, ["厂商", "系数", "可比组数", "说明"])
    table = [(anchor, 1, "", "锚价基准品牌，系数为 1")]
    seen = {anchor}
    for vendor in sorted({d["vendor"] for d in rows}):
        if vendor in seen:
            continue
        seen.add(vendor)
        found = ratios.get(vendor, [])
        if len(found) < 3:
            table.append((vendor, 1, len(found), "可比组不足 3 个，系数用 1。一组指同一模板、同一档次、同一代际，且双方都至少有 2 条官方型号"))
        else:
            raw = median(found)
            table.append((vendor, max(0.75, min(1.25, round(raw, 2))), len(found),
                          f"原价中位数 ÷ 联想原价中位数，未限制前 {raw:.2f}。假设值，限制在 0.75–1.25"))
    for i, (vendor, coeff, groups_n, note) in enumerate(table, 2):
        ws.cell(i, 1, vendor).font = F
        pilot.yellow(ws.cell(i, 2), coeff, "0.00")
        ws.cell(i, 3, groups_n if groups_n != "" else None).font = F
        ws.cell(i, 4, note).font = F
    pilot.widths(ws, [36, 10, 12, 78])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:D{len(table) + 1}"


def build():
    extend_pilot()
    hosts = load_source()
    std_rows, map_rows, drop_rows, gaps = resolve(hosts)

    wb = Workbook()
    rules = wb.active
    rules.title = "推算规则"
    parts = wb.create_sheet("部件库")
    cpu = wb.create_sheet("CPU对照")
    tpl = wb.create_sheet("标准配置模板")
    bom = wb.create_sheet("标准配置BOM")
    frame = wb.create_sheet("整框加总")
    fields = wb.create_sheet("字段说明")
    brand = wb.create_sheet("品牌系数")
    missing = wb.create_sheet("缺失型号")
    dev = wb.create_sheet("设备库")
    station = wb.create_sheet("工作站")
    mp = wb.create_sheet("原始映射")
    dr = wb.create_sheet("剔除清单")
    readme = wb.create_sheet("说明", 0)

    pilot.write_rules(wb, rules)
    write_old_gens(wb, rules)
    write_workstation_rules(wb, rules)
    part_row = pilot.write_parts(wb, parts)
    pilot.add_name(wb, "P_MEM64", f"'部件库'!$G${part_row['MEM-DDR5-64']}")
    pilot.write_cpu(cpu)
    pilot.write_templates(tpl)
    pilot.write_bom(bom, part_row)
    write_frame(frame)
    hosts = [d for d in std_rows if d["cat"] != "工作站"]
    stations = [d for d in std_rows if d["cat"] == "工作站"]
    write_field_spec(fields)
    write_brand_coeffs(brand, std_rows)
    write_table(missing, ["厂商", "系列", "缺失型号", "说明"], gaps, [28, 28, 24, 42])
    write_devices(dev, hosts)
    write_devices(station, stations)
    write_table(mp, ["原始行号", "厂商", "设备系列", "设备型号", "设备三级分类", "整机价格", "处理", "标准ID", "标准型号", "改为厂商"],
                map_rows, [10, 16, 16, 30, 14, 12, 22, 12, 22, 16])
    write_table(dr, ["原始行号", "厂商", "设备系列", "设备型号", "设备三级分类", "整机价格", "原因"],
                drop_rows, [10, 16, 16, 20, 14, 12, 70])
    write_readme(readme, std_rows, map_rows, drop_rows)
    wb.save(OUT)
    print(f"written: {OUT}  主机 {len(hosts)}  工作站 {len(stations)}  映射 {len(map_rows)}  剔除 {len(drop_rows)}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        OUT = Path(sys.argv[1])
    build()

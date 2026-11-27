#!/usr/bin/env python3
"""联想零整比试点 · 标准配置版（部件单列）。

必须单列且有单价：CPU（或焊死的计算模块）、内存、硬盘、独立 RAID 卡、GPU（仅支持的机型）。
机箱、电源、风扇、背板、网卡在底座余额。改上述任一数量或单价，整机价跟着变，底座不动。

输出：pilot/联想零整比试点-标准配置版.xlsx
不覆盖 pilot/联想零整比试点.xlsx。
"""
from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pilot" / "联想零整比试点-标准配置版.xlsx"

FONT = "Arial"
F = Font(name=FONT, size=10)
FB = Font(name=FONT, size=10, bold=True)
FT = Font(name=FONT, size=14, bold=True)
FI = Font(name=FONT, size=10, color="0000FF")
FN = Font(name=FONT, size=9, italic=True, color="666666")
FR = Font(name=FONT, size=10, color="C00000")
HEAD = PatternFill("solid", fgColor="D9E1F2")
YEL = PatternFill("solid", fgColor="FFFF00")
WRAP = Alignment(wrap_text=True, vertical="center")

# 现库ID, 现库型号, 标准名, 类别, 现库价, 模板, 档次, 代际组, 备注
MODELS = [
    (3641881, "SR630", "ThinkSystem SR630", "主流机架(1-2路)", 28500, "T-1U2S-D4", "标准", "CL", "与 2U 双路同一 CPU、内存；数据盘少 1 块"),
    (3641885, "SR630 V3", "ThinkSystem SR630 V3", "主流机架(1-2路)", 28500, "T-1U2S-D5", "标准", "SPR", "DDR5 有自己的单价"),
    (3641886, "SR630 V4", "ThinkSystem SR630 V4", "主流机架(1-2路)", 28500, "T-1U2S-D5", "标准", "XEON6", ""),
    (3641890, "SR635", "ThinkSystem SR635", "主流机架(1-2路)", 30000, "T-1U1S-AMD", "标准", "AMD", "单路 EPYC"),
    (3641891, "SR645", "ThinkSystem SR645", "主流机架(1-2路)", 31000, "T-1U2S-D4", "标准", "AMD", "磁盘内存与 1U 双路 Intel 相同，CPU 不同"),
    (3641878, "SR570", "ThinkSystem SR570", "主流机架(1-2路)", 24000, "T-1U2S-D4", "入门", "CL", "只换更便宜的 CPU，磁盘内存与 SR630 相同"),
    (3641865, "SR530", "ThinkSystem SR530", "主流机架(1-2路)", 22500, "T-1U2S-D4", "入门", "CL", ""),
    (3641860, "SR250", "ThinkSystem SR250", "入门单路", 18000, "T-1U1S-E", "标准", "E", "板载 RAID，不另加卡"),
    (3641861, "SR258", "ThinkSystem SR258", "入门单路", 19500, "T-1U1S-E", "标准", "E", "板载 RAID，不另加卡"),
    (3641858, "SR150", "ThinkSystem SR150", "入门单路", 15000, "T-1U1S-E", "入门", "E", "更低一档至强 E"),
    (3641880, "SR590", "ThinkSystem SR590", "主流机架(1-2路)", 27000, "T-2U2S-D4", "入门", "CL", "磁盘、内存、RAID 与 SR650 相同，CPU 为铜牌"),
    (3641871, "SR550", "ThinkSystem SR550", "主流机架(1-2路)", 23250, "T-2U2S-D4", "入门", "CL", ""),
    (3641892, "SR650", "ThinkSystem SR650", "主流机架(1-2路)", 33000, "T-2U2S-D4", "标准", "CL", "报价未写独立 RAID，标准配置另加 730-8i"),
    (3641893, "SR650 V2", "ThinkSystem SR650 V2", "主流机架(1-2路)", 33000, "T-2U2S-D4", "标准", "ICX", "磁盘内存与 SR650 相同，CPU 换成第 3 代"),
    (3641894, "SR650 V3", "ThinkSystem SR650 V3", "主流机架(1-2路)", 33000, "T-2U2S-D5", "标准", "SPR", ""),
    (3641895, "SR650 V4", "ThinkSystem SR650 V4", "主流机架(1-2路)", 33000, "T-2U2S-D5", "标准", "XEON6", ""),
    (3641898, "SR655", "ThinkSystem SR655", "主流机架(1-2路)", 33000, "T-2U1S-AMD", "标准", "AMD", ""),
    (3641903, "SR665", "ThinkSystem SR665", "主流机架(1-2路)", 35000, "T-2U2S-D4", "标准", "AMD", ""),
    (3641906, "SR670", "ThinkSystem SR670", "GPU", 40000, "T-GPU-ICX", "标准", "CL", "4 卡、磁盘、内存与 V2 相同，CPU 为 2 代银牌"),
    (3641907, "SR670 V2", "ThinkSystem SR670 V2", "GPU", 40000, "T-GPU-ICX", "标准", "ICX", "官网配置未列独立 RAID 卡"),
    (3641908, "SR675 V3", "ThinkSystem SR675 V3", "GPU", 45000, "T-GPU-D5", "标准", "SPR", "4 卡与 V2 相同，CPU 为 EPYC、内存为 DDR5"),
    (3641899, "SR658", "ThinkSystem SR658", "主流机架(1-2路)", 36000, "T-2U2S-D4", "标准", "CL", "与 SR650 同一套部件和底座"),
    (3641900, "SR658H V2", "ThinkSystem SR658H V2", "主流机架(1-2路)", 36000, "T-2U2S-D4", "标准", "HYGON", "海光 CPU 单价系数暂取 1"),
    (3641902, "SR660 V2", "ThinkServer SR660 V2", "主流机架(1-2路)", 35000, "T-2U2S-D4", "标准", "ICX", "ThinkServer"),
    (3641904, "SR668 V2", "ThinkServer SR668 V2", "主流机架(1-2路)", 36000, "T-2U2S-D4", "标准", "ICX", "ThinkServer"),
    (3641909, "SR850", "ThinkSystem SR850", "多路(4/8路)", 90000, "T-4S-2U", "标准", "CL", "部件与 4U 四路相同，底座按 2U 折让"),
    (3641910, "SR850P", "ThinkSystem SR850P", "多路(4/8路)", 90000, "T-4S-2U", "标准", "CL", "无单独报价，先与 SR850 相同"),
    (3641911, "SR860", "ThinkSystem SR860", "多路(4/8路)", 95000, "T-4S-4U", "标准", "CL", "与 SR868 同一配置"),
    (3641913, "SR950", "ThinkSystem SR950", "多路(4/8路)", 200000, "T-8S", "标准", "CL", "8 颗 CPU、16 条内存、8 块数据盘"),
    (3641912, "SR868", "ThinkSystem SR868", "多路(4/8路)", 100000, "T-4S-4U", "标准", "CL", "官网 4×5218 / 8×32G / 4×2.4T / 730-8i"),
    (3641914, "ST250", "ThinkSystem ST250", "塔式", 8000, "T-TWR1S", "标准", "E", "板载 RAID"),
    (3641916, "ST50", "ThinkSystem ST50", "塔式", 12000, "T-TWR1S", "入门", "E", "板载 RAID"),
    (3641917, "ST550", "ThinkSystem ST550", "塔式", 19500, "T-TWR2S", "标准", "CL", "磁盘内存 RAID 与 2U 双路相同"),
    (3641918, "ST558", "ThinkSystem ST558", "塔式", 25000, "T-TWR2S", "标准", "CL", ""),
    (3641919, "ST650 V2", "ThinkSystem ST650 V2", "塔式", 62000, "T-TWR2S", "标准", "ICX", ""),
    (3641854, "SD530", "ThinkSystem SD530", "高密", 35000, "T-HD", "标准", "CL", "单节点，无独立 RAID 卡"),
    (3641856, "SD650", "ThinkSystem SD650", "高密", 70000, "T-LC", "标准", "CL", "液冷托盘，无独立 RAID 卡"),
    (3641989, "SN550", "ThinkSystem SN550", "刀片", 26000, "T-BL2", "标准", "CL", "节点，无独立 RAID 卡"),
    (3641990, "SN850", "ThinkSystem SN850", "刀片", 50000, "T-BL4", "标准", "CL", "四路节点，无独立 RAID 卡"),
    (3641857, "SE350", "ThinkSystem SE350", "边缘", 12000, "T-EDGE", "标准", "EDGE", "至强 D 焊在主板，记一条计算模块；内存和硬盘仍单列"),
]

# id, 形态, 插座类, 基准代际, 证据, 直接引用, 计价单位, 配置说明, 底座公式种类, 说明
TEMPLATES = [
    ("T-2U2S-D4", "2U双路", "2S", "CL", "参数推算", "", "整机",
     "2 颗 CPU；8×32GB DDR4；2×960GB SSD；3×2.4TB 10K；RAID 730-8i", "B2U",
     "强川 ¥56,800 含 2×5218R / 8×32GB / 2×960GB / 3×2.4TB，未写 RAID。底座 = 该价 − CPU − 内存 − 硬盘。标准价再加一块 730。https://www.cdlenovo.com/product/item/342.html"),
    ("T-1U2S-D4", "1U双路", "2S", "CL", "参数推算", "", "整机",
     "2 颗 CPU；8×32GB DDR4；2×960GB SSD；2×2.4TB 10K；RAID 730-8i", "B2U*1U",
     "底座 = 2U 底座 × 1U 系数。磁盘少 1 块"),
    ("T-2U2S-D5", "2U双路", "2S", "SPR", "参数推算", "", "整机",
     "2 颗 CPU；8×32GB DDR5；2×960GB SSD；3×2.4TB 10K；RAID 730-8i", "B2U",
     "底座与 DDR4 的 2U 相同。换代差价只来自 CPU 单价和 DDR5 单价"),
    ("T-1U2S-D5", "1U双路", "2S", "SPR", "参数推算", "", "整机",
     "2 颗 CPU；8×32GB DDR5；2×960GB SSD；2×2.4TB 10K；RAID 730-8i", "B2U*1U",
     "底座与 DDR4 的 1U 相同"),
    ("T-4S-4U", "四路4U", "4S", "CL", "官网实测", "|SR860|SR868|", "整机",
     "4 颗 CPU；8×32GB DDR4；4×2.4TB 10K；RAID 730-8i", "B4S",
     "官网 ¥72,000：4×5218 / 8×32G / 4×2.4T / 730-8i / 2×1100W。https://www.lenovo.com.cn/wiki/product-doc-42538.html"),
    ("T-4S-2U", "四路2U", "4S", "CL", "参数推算", "", "整机",
     "4 颗 CPU；8×32GB DDR4；4×2.4TB 10K；RAID 730-8i", "B4S*2U",
     "部件与 4U 相同，底座 × 四路 2U 系数"),
    ("T-8S", "八路", "8S", "CL", "参数推算", "", "整机",
     "8 颗 CPU；16×32GB DDR4；8×2.4TB 10K；2×RAID 730-8i", "B4S*8",
     "底座 = 四路底座 × 八路系数"),
    ("T-GPU-ICX", "GPU", "GPU", "ICX", "官网实测", "|SR670 V2|", "整机",
     "2 颗 CPU；8×32GB DDR4；4×3.84TB SSD；4×RTX 4090。无独立 RAID 卡", "BGPU",
     "官网 ¥181,060：2×4310 / 256G / 4×3.84T / 4×RTX4090。查询 2026-10-16"),
    ("T-GPU-D5", "GPU", "GPU", "SPR", "参数推算", "", "整机",
     "2 颗 CPU；8×32GB DDR5；4×3.84TB SSD；4×RTX 4090。无独立 RAID 卡", "BGPU",
     "卡和数据盘与四卡官网配置相同，底座沿用该 GPU 机箱"),
    ("T-1U1S-E", "1U单路", "1S", "E", "参数推算", "", "整机",
     "1 颗至强 E；2×32GB DDR4；1×480GB SSD；2×2TB。板载 RAID，无独立卡", "BE",
     "起点 ¥14,699：E-2236 / 32G / 480G+2×4T / 板载 RAID1。https://www.sclxzd.com/server_list/s2301"),
    ("T-TWR1S", "塔式单路", "1S", "E", "参数推算", "", "整机",
     "1 颗至强 E；2×32GB DDR4；1×480GB SSD；2×2TB。板载 RAID", "BE*TWR",
     "部件与 1U 单路相同，底座 × 塔式系数"),
    ("T-TWR2S", "塔式双路", "2S", "CL", "参数推算", "", "整机",
     "2 颗 CPU；8×32GB DDR4；2×960GB SSD；3×2.4TB；RAID 730-8i", "B2U*TWR",
     "部件与 2U 双路相同，底座 × 塔式系数"),
    ("T-1U1S-AMD", "1U单路", "1S", "AMD", "参数推算", "", "整机",
     "1 颗 EPYC；4×32GB DDR4；2×960GB SSD；2×2.4TB；RAID 730-8i", "B2U*1S*1U",
     "主流单路，不是至强 E"),
    ("T-2U1S-AMD", "2U单路", "1S", "AMD", "参数推算", "", "整机",
     "1 颗 EPYC；4×32GB DDR4；2×960GB SSD；2×2.4TB；RAID 730-8i", "B2U*1S",
     ""),
    ("T-HD", "高密单节点", "2S", "CL", "参数推算", "", "单节点",
     "2 颗 CPU；4×32GB DDR4；1×480GB SSD。无独立 RAID 卡", "B2U*HD",
     "按单节点"),
    ("T-LC", "液冷托盘", "2S", "CL", "参数推算", "", "托盘",
     "2 颗 CPU；8×32GB DDR4；2×480GB SSD。无独立 RAID 卡", "B2U*LC",
     "按托盘"),
    ("T-BL2", "刀片双路", "2S", "CL", "参数推算", "", "节点",
     "2 颗 CPU；8×32GB DDR4；1×480GB SSD；1×2.4TB。无独立 RAID 卡", "B1U*BL",
     "不含机箱"),
    ("T-BL4", "刀片四路", "4S", "CL", "参数推算", "", "节点",
     "4 颗 CPU；8×32GB DDR4；2×480GB SSD；2×2.4TB。无独立 RAID 卡", "B4S*BL",
     "不含机箱"),
    ("T-EDGE", "边缘", "EDGE", "EDGE", "参数推算", "", "整机",
     "1 条至强 D 计算模块（CPU+主板）；2×32GB DDR4；1×480GB SSD。无独立 RAID 卡", "BE*EDGE",
     "内存和硬盘仍单列。计算模块单价在推算规则"),
]

# 模板共享部件（不含 CPU，CPU 按型号的档次和代际另选）
BOM = {
    "T-2U2S-D4": [("4X77A08633", 8), ("4XB7A72439", 2), ("4XB7A83970", 3), ("7Y37A01083", 1)],
    "T-1U2S-D4": [("4X77A08633", 8), ("4XB7A72439", 2), ("4XB7A83970", 2), ("7Y37A01083", 1)],
    "T-2U2S-D5": [("MEM-DDR5-32", 8), ("4XB7A72439", 2), ("4XB7A83970", 3), ("7Y37A01083", 1)],
    "T-1U2S-D5": [("MEM-DDR5-32", 8), ("4XB7A72439", 2), ("4XB7A83970", 2), ("7Y37A01083", 1)],
    "T-4S-4U": [("4X77A08633", 8), ("4XB7A83970", 4), ("7Y37A01083", 1)],
    "T-4S-2U": [("4X77A08633", 8), ("4XB7A83970", 4), ("7Y37A01083", 1)],
    "T-8S": [("4X77A08633", 16), ("4XB7A83970", 8), ("7Y37A01083", 2)],
    "T-GPU-ICX": [("4X77A08633", 8), ("4XB7A72441", 4), ("GPU-RTX4090", 4)],
    "T-GPU-D5": [("MEM-DDR5-32", 8), ("4XB7A72441", 4), ("GPU-RTX4090", 4)],
    "T-1U1S-E": [("4X77A08633", 2), ("4XB7A72438", 1), ("7XB7A00049", 2)],
    "T-TWR1S": [("4X77A08633", 2), ("4XB7A72438", 1), ("7XB7A00049", 2)],
    "T-TWR2S": [("4X77A08633", 8), ("4XB7A72439", 2), ("4XB7A83970", 3), ("7Y37A01083", 1)],
    "T-1U1S-AMD": [("4X77A08633", 4), ("4XB7A72439", 2), ("4XB7A83970", 2), ("7Y37A01083", 1)],
    "T-2U1S-AMD": [("4X77A08633", 4), ("4XB7A72439", 2), ("4XB7A83970", 2), ("7Y37A01083", 1)],
    "T-HD": [("4X77A08633", 4), ("4XB7A72438", 1)],
    "T-LC": [("4X77A08633", 8), ("4XB7A72438", 2)],
    "T-BL2": [("4X77A08633", 8), ("4XB7A72438", 1), ("4XB7A83970", 1)],
    "T-BL4": [("4X77A08633", 8), ("4XB7A72438", 2), ("4XB7A83970", 2)],
    "T-EDGE": [("4X77A08633", 2), ("4XB7A72438", 1)],
}

# 插座类, 代际, 档次, PN, 数量
CPU_MAP = [
    ("2S", "CL", "标准", "CPU-5218R", 2),
    ("2S", "CL", "入门", "CPU-3206R", 2),
    ("2S", "ICX", "标准", "CPU-5318Y", 2),
    ("2S", "SPR", "标准", "CPU-6430", 2),
    ("2S", "XEON6", "标准", "CPU-6530P", 2),
    ("2S", "AMD", "标准", "CPU-EPYC-2S", 2),
    ("2S", "HYGON", "标准", "CPU-HG7280", 2),
    ("1S", "AMD", "标准", "CPU-EPYC-1S", 1),
    ("1S", "E", "标准", "CPU-E2236", 1),
    ("1S", "E", "入门", "CPU-E-LOW", 1),
    ("4S", "CL", "标准", "CPU-5218", 4),
    ("8S", "CL", "标准", "CPU-5218", 8),
    ("GPU", "ICX", "标准", "CPU-4310", 2),
    ("GPU", "CL", "标准", "CPU-CL-SLV", 2),
    ("GPU", "SPR", "标准", "CPU-EPYC-9", 2),
    ("EDGE", "EDGE", "标准", "MOD-XEOND", 1),
]

# PN, 类, 子类, 标记, 描述, 参数, 单价来源（数字=手填，字符串=公式）, 价格类型, 来源, 日期, 备注
PARTS = [
    ("4X77A08633", "内存", "DDR4", "", "32GB DDR4 RDIMM", "32GB / DDR4", 1699, "官网单品", "联想官方商城", "2026-10-16", "PN 待核"),
    ("MEM-DDR5-32", "内存", "DDR5", "", "32GB DDR5 RDIMM", "32GB / DDR5", "=ROUND(P_MEM32*K_DDR5,0)", "参数推算", "无 OEM 单品价。单价 = DDR4 同容量 × DDR5 倍数", "2026-10-18", "改推算规则里的 DDR5 倍数，或改成真实单价"),
    ("4XB7A72438", "硬盘", "SSD", "SSD", "480GB SATA SSD", "480GB / SSD", 1299, "官网单品", "联想官方商城", "2026-10-16", "PN 待核"),
    ("4XB7A72439", "硬盘", "SSD", "SSD", "960GB SATA SSD", "960GB / SSD", 2199, "官网单品", "联想官方商城", "2026-10-16", "PN 待核"),
    ("4XB7A72441", "硬盘", "SSD", "SSD", "3.84TB SATA SSD", "3.84TB / SSD", 5500, "官网内插", "1.92TB 与 7.68TB 内插", "2026-10-16", "待核"),
    ("4XB7A83970", "硬盘", "HDD", "", "2.4TB 10K SAS", "2.4TB / 10K", 2250, "官网单品", "联想官方商城", "2026-10-16", "PN 待核"),
    ("7XB7A00049", "硬盘", "HDD", "", "2TB 7.2K SATA", "2TB / 7.2K", 1399, "官网单品", "联想官方商城", "2026-10-16", "PN 待核"),
    ("7XB7A00050", "硬盘", "HDD", "", "4TB 7.2K SATA", "4TB / 7.2K", 1650, "官网单品", "联想官方商城", "2026-10-16", "只用于还原入门单路的起点报价"),
    ("7Y37A01083", "RAID/HBA", "RAID", "", "RAID 730-8i 1GB", "8 口 / 1GB", 3599, "官网单品", "联想官方商城", "2026-10-16", "PN 待核"),
    ("GPU-RTX4090", "GPU", "消费级", "GPU", "RTX 4090 24GB", "24GB", 23000, "官网差分推算", "SR670 V2 两条官网配置差分", "2026-10-16", "虚拟 PN，约 ¥23,000/块"),
    ("CPU-5218R", "CPU", "Intel", "", "至强金牌 5218R 20核", "CL / 20C", "=P_CPU_CL", "参数推算", "无 OEM 选件价", "2026-10-18", "2U/1U 标准双路"),
    ("CPU-5218", "CPU", "Intel", "", "至强金牌 5218 16核", "CL / 16C", "=P_CPU_CL", "参数推算", "无 OEM 选件价", "2026-10-18", "四路、八路。先与 5218R 同价"),
    ("CPU-3206R", "CPU", "Intel", "", "至强铜牌 3206R 8核", "CL / 8C", "=P_CPU_CL*K_CPU_ENT", "参数推算", "无 OEM 选件价", "2026-10-18", "入门双路"),
    ("CPU-5318Y", "CPU", "Intel", "", "至强金牌 5318Y 24核", "ICX / 24C", "=P_CPU_CL*K_ICX", "参数推算", "无 OEM 选件价", "2026-10-18", "第 3 代标准双路"),
    ("CPU-6430", "CPU", "Intel", "", "至强金牌 6430 32核", "SPR / 32C", "=P_CPU_CL*K_SPR", "参数推算", "无 OEM 选件价", "2026-10-18", "第 4/5 代标准双路"),
    ("CPU-6530P", "CPU", "Intel", "", "至强 6 6530P 32核", "Xeon 6 / 32C", "=P_CPU_CL*K_XEON6", "参数推算", "无 OEM 选件价", "2026-10-18", ""),
    ("CPU-4310", "CPU", "Intel", "", "至强银牌 4310 12核", "ICX / 12C", "=P_CPU_CL*K_CPU_SLV*K_ICX", "参数推算", "无 OEM 选件价", "2026-10-18", "SR670 V2 官网配置用的 CPU"),
    ("CPU-CL-SLV", "CPU", "Intel", "", "至强银牌 4210R 10核", "CL / 10C", "=P_CPU_CL*K_CPU_SLV", "参数推算", "无 OEM 选件价", "2026-10-18", "SR670 四卡沿用，CPU 换回 2 代"),
    ("CPU-EPYC-2S", "CPU", "AMD", "", "EPYC 7002/7003 中端", "双路", "=P_CPU_CL*K_AMD", "参数推算", "无 OEM 选件价", "2026-10-18", "先与金牌同价"),
    ("CPU-EPYC-1S", "CPU", "AMD", "", "EPYC 7002/7003 单路中端", "单路", "=P_CPU_CL*K_AMD*K_CPU_SLV", "参数推算", "无 OEM 选件价", "2026-10-18", "单颗按银牌系数，与机箱系数分开"),
    ("CPU-EPYC-9", "CPU", "AMD", "", "EPYC 9004 中端", "DDR5", "=P_CPU_CL*K_SPR", "参数推算", "无 OEM 选件价", "2026-10-18", "SR675 V3"),
    ("CPU-HG7280", "CPU", "海光", "", "海光 7280 档", "DDR4", "=P_CPU_CL*K_HYGON", "参数推算", "无 OEM 选件价", "2026-10-18", ""),
    ("CPU-E2236", "CPU", "Intel", "", "至强 E-2236 6核", "E / 6C", "=P_CPU_E", "参数推算", "无 OEM 选件价", "2026-10-18", "入门单路标准"),
    ("CPU-E-LOW", "CPU", "Intel", "", "至强 E 入门", "E / 4C", "=P_CPU_E*K_CPU_ENT", "参数推算", "无 OEM 选件价", "2026-10-18", "SR150、ST50"),
    ("MOD-XEOND", "计算模块", "Intel", "", "至强 D 主板（CPU 已焊上）", "SE350", "=P_MOD_D", "参数推算", "无 OEM 选件价", "2026-10-18", "含 CPU 和主板，不含内存、硬盘"),
]


def add_name(wb, name, ref):
    wb.defined_names.add(DefinedName(name=name, attr_text=ref))


def header(ws, headers):
    for c, h in enumerate(headers, 1):
        cell = ws.cell(1, c, h)
        cell.font = FB
        cell.fill = HEAD
        cell.alignment = WRAP


def widths(ws, cols):
    for i, w in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def yellow(cell, value, fmt=None):
    cell.value = value
    cell.font = FI
    cell.fill = YEL
    if fmt:
        cell.number_format = fmt


def build():
    wb = Workbook()
    rules = wb.active
    rules.title = "推算规则"
    parts = wb.create_sheet("部件库")
    cpu = wb.create_sheet("CPU对照")
    tpl = wb.create_sheet("标准配置模板")
    bom = wb.create_sheet("标准配置BOM")
    models = wb.create_sheet("机型清单")
    detail = wb.create_sheet("配置明细")
    analysis = wb.create_sheet("R分析")
    issues = wb.create_sheet("数据问题记录")
    readme = wb.create_sheet("说明", 0)

    write_rules(wb, rules)
    part_row = write_parts(wb, parts)
    write_cpu(cpu)
    write_templates(tpl)
    bom_rows = write_bom(bom, part_row)
    model_rows = write_models(models)
    write_detail(detail, bom_rows, model_rows)
    write_analysis(analysis)
    write_issues(issues)
    write_readme(readme)
    wb.save(OUT)
    print(f"written: {OUT}")


def write_rules(wb, ws):
    ws["A1"] = "单价和底座（黄字可改）"
    ws["A1"].font = FT
    ws["A2"] = "CPU、DDR5、计算模块没有官网选件价，黄字是参数推算。改它们会改部件单价。底座 = 整机报价 − 报价里已经单列的部件，改部件单价时，对得上报价的那台机器总价不变，多加的内存或硬盘会加到总价上。"
    ws["A2"].font = FN
    ws["A2"].alignment = WRAP
    ws.merge_cells("A2:C2")
    ws.row_dimensions[2].height = 36

    ws["A4"] = "CPU 与模块单价"
    ws["A4"].font = FB
    rows = [
        (5, "P_CPU_CL", 8000, "0", "金牌 5218/5218R 单颗。无 OEM 价，先取 ¥8,000，保证四路底座为正"),
        (6, "K_CPU_ENT", 0.40, "0.00", "铜牌或更低至强 E ÷ 上面临近的标准 CPU"),
        (7, "K_CPU_SLV", 0.45, "0.00", "银牌 ÷ 金牌，用于 GPU 机型的 4310 / 4210R"),
        (8, "P_CPU_E", 2500, "0", "至强 E-2236 单颗"),
        (9, "P_MOD_D", 6000, "0", "SE350 至强 D 计算模块（CPU+主板，不含内存硬盘）"),
    ]
    labels = {5: "金牌单颗", 6: "入门/金牌", 7: "银牌/金牌", 8: "至强E单颗", 9: "至强D模块"}
    for r, named, val, fmt, note in rows:
        ws.cell(r, 1, labels[r]).font = F
        yellow(ws.cell(r, 2), val, "#,##0" if fmt == "0" else "0.00")
        ws.cell(r, 3, note).font = F
        add_name(wb, named, f"'推算规则'!$B${r}")

    ws["A11"] = "代际（只乘在 CPU 上；DDR5 倍数只乘在 DDR5 内存上）"
    ws["A11"].font = FB
    gens = [
        (12, "K_ICX", 1.08, "第 3 代 CPU ÷ 金牌"),
        (13, "K_SPR", 1.15, "第 4/5 代 CPU ÷ 金牌；EPYC 9004 同此"),
        (14, "K_XEON6", 1.22, "至强 6 CPU ÷ 金牌"),
        (15, "K_AMD", 1.00, "EPYC 7002/7003 ÷ 金牌"),
        (16, "K_HYGON", 1.00, "海光 ÷ 金牌"),
        (17, "K_DDR5", 1.30, "DDR5 32GB ÷ DDR4 32GB"),
    ]
    labels = {12: "Ice Lake", 13: "SPR / EPYC 9004", 14: "至强 6", 15: "EPYC 7002", 16: "海光", 17: "DDR5/DDR4"}
    for r, named, val, note in gens:
        ws.cell(r, 1, labels[r]).font = F
        yellow(ws.cell(r, 2), val, "0.00")
        ws.cell(r, 3, note).font = F
        add_name(wb, named, f"'推算规则'!$B${r}")

    ws["A19"] = "底座形态系数（只乘底座，不乘 CPU、内存、硬盘、RAID、GPU）"
    ws["A19"].font = FB
    morph = [
        (20, "K_1U", 0.92, "1U 底座 / 2U 底座"),
        (21, "K_4S2U", 0.90, "四路 2U 底座 / 四路 4U 底座"),
        (22, "K_TWR", 0.85, "塔式底座 / 同规模机架底座"),
        (23, "K_1S", 0.45, "主流单路底座 / 2U 双路底座"),
        (24, "K_BLADE", 0.70, "刀片节点底座 / 同路机架底座"),
        (25, "K_HD", 0.75, "高密单节点底座 / 2U 底座"),
        (26, "K_LC", 1.60, "液冷托盘底座 / 2U 底座"),
        (27, "K_EDGE", 1.30, "边缘底座 / 入门单路底座"),
        (28, "K_8S", 2.00, "八路底座 / 四路底座"),
    ]
    labels = {20: "1U/2U", 21: "四路2U/4U", 22: "塔式/机架", 23: "单路/双路", 24: "刀片/机架",
              25: "高密/2U", 26: "液冷/2U", 27: "边缘/单路", 28: "八路/四路"}
    for r, named, val, note in morph:
        ws.cell(r, 1, labels[r]).font = F
        yellow(ws.cell(r, 2), val, "0.00")
        ws.cell(r, 3, note).font = F
        add_name(wb, named, f"'推算规则'!$B${r}")

    ws["A30"] = "已核实整机报价"
    ws["A30"].font = FB
    quotes = [
        (31, "P_2U", 56800, "2U 双路。2×5218R / 8×32GB / 2×960GB / 3×2.4TB。未标日期，未写 RAID"),
        (32, "P_4S", 72000, "四路 4U。4×5218 / 8×32GB / 4×2.4TB / 730-8i。2026-10-16"),
        (33, "P_GPU", 181060, "GPU 四卡。2×4310 / 8×32GB / 4×3.84TB / 4×4090。2026-10-16。无独立 RAID"),
        (34, "P_E", 14699, "入门单路起点。1×E-2236 / 1×32GB / 480GB / 2×4TB / 板载 RAID1。未标日期"),
    ]
    labels = {31: "2U双路报价", 32: "四路4U报价", 33: "GPU四卡报价", 34: "入门单路报价"}
    for r, named, val, note in quotes:
        ws.cell(r, 1, labels[r]).font = F
        yellow(ws.cell(r, 2), val, "#,##0")
        ws.cell(r, 3, note).font = F
        add_name(wb, named, f"'推算规则'!$B${r}")

    ws["A36"] = "底座（报价减去该报价里有单价的部件）"
    ws["A36"].font = FB
    bases = [
        (37, "B_2U", "=P_2U-(2*P_CPU_CL+8*P_MEM32+2*P_SSD960+3*P_HDD24)", "2 颗金牌 + 8 条 DDR4 + 2 块 960GB + 3 块 2.4TB。不含 RAID"),
        (38, "B_4S", "=P_4S-(4*P_CPU_CL+8*P_MEM32+4*P_HDD24+P_RAID730)", "4 颗金牌 + 8 条 DDR4 + 4 块 2.4TB + 1 块 730"),
        (39, "B_GPU", "=P_GPU-(2*P_CPU_CL*K_CPU_SLV*K_ICX+8*P_MEM32+4*P_SSD384+4*P_GPU4090)", "2 颗 4310 + 8 条 DDR4 + 4 块 3.84TB + 4 块 4090"),
        (40, "B_E", "=P_E-(P_CPU_E+P_MEM32+P_SSD480+2*P_HDD4T)", "1 颗 E-2236 + 1 条 DDR4 + 1 块 480GB + 2 块 4TB。板载 RAID 留在底座"),
    ]
    labels = {37: "2U双路底座", 38: "四路4U底座", 39: "GPU底座", 40: "入门单路底座"}
    for r, named, formula, note in bases:
        ws.cell(r, 1, labels[r]).font = F
        ws.cell(r, 2, formula).font = F
        ws.cell(r, 2).number_format = "#,##0"
        ws.cell(r, 3, note).font = FN
        add_name(wb, named, f"'推算规则'!$B${r}")
    ws["A41"] = "若这里出现负数，说明 CPU 单价设得高于报价能撑住的水平，把金牌或至强 E 的单价调低。"
    ws["A41"].font = FN
    ws.merge_cells("A41:C41")
    widths(ws, [24, 16, 88])
    ws.freeze_panes = "A4"


def write_parts(wb, ws):
    header(ws, ["PN", "部件类", "部件子类", "维保剔除标记", "部件描述", "关键参数",
                "单价(元)", "价格类型", "价格来源", "价格基准日期", "备注"])
    oem_names = {
        "4X77A08633": "P_MEM32",
        "4XB7A72438": "P_SSD480",
        "4XB7A72439": "P_SSD960",
        "4XB7A72441": "P_SSD384",
        "4XB7A83970": "P_HDD24",
        "7XB7A00049": "P_HDD2T",
        "7XB7A00050": "P_HDD4T",
        "7Y37A01083": "P_RAID730",
        "GPU-RTX4090": "P_GPU4090",
    }
    rows = {}
    for i, row in enumerate(PARTS, 2):
        rows[row[0]] = i
        for c, v in enumerate(row, 1):
            cell = ws.cell(i, c, v)
            cell.alignment = WRAP
            cell.font = F
        price = row[6]
        if isinstance(price, str):
            ws.cell(i, 7).font = F
        else:
            yellow(ws.cell(i, 7), price, "#,##0")
        ws.cell(i, 7).number_format = "#,##0"
        if row[7] != "官网单品":
            for c in range(1, 12):
                if not (c == 7 and not isinstance(price, str)):
                    ws.cell(i, c).font = FR
            if not isinstance(price, str):
                ws.cell(i, 7).font = FR
                ws.cell(i, 7).fill = YEL
    for pn, named in oem_names.items():
        add_name(wb, named, f"'部件库'!$G${rows[pn]}")
    ws.cell(1, 7).comment = Comment("黄字是已有单价。红字公式来自推算规则，改规则即可。DDR5 不要并进底座。", "pilot")
    widths(ws, [16, 12, 10, 12, 32, 18, 14, 14, 42, 16, 36])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:K{1 + len(PARTS)}"
    return rows


def write_cpu(ws):
    header(ws, ["键", "插座类", "代际", "档次", "PN", "数量"])
    for i, (sock, gen, tier, pn, qty) in enumerate(CPU_MAP, 2):
        ws.cell(i, 1, f"{sock}|{gen}|{tier}").font = F
        ws.cell(i, 2, sock).font = F
        yellow(ws.cell(i, 3), gen)
        yellow(ws.cell(i, 4), tier)
        yellow(ws.cell(i, 5), pn)
        yellow(ws.cell(i, 6), qty, "0")
    ws.cell(1, 5).comment = Comment("同一模板的入门和标准只在这里换 CPU。硬盘和内存在标准配置 BOM，两边相同。", "pilot")
    widths(ws, [22, 12, 12, 10, 16, 10])
    ws.freeze_panes = "A2"


def write_templates(ws):
    header(ws, ["模板ID", "形态", "插座类", "基准代际", "证据口径", "直接引用型号", "计价单位",
                "标准配置（CPU 见 CPU对照）", "底座(元)", "内存(元)", "硬盘(元)", "RAID(元)", "GPU(元)", "其中SSD(元)", "说明"])
    kinds = {
        "B2U": "=ROUND(B_2U,0)",
        "B2U*1U": "=ROUND(B_2U*K_1U,0)",
        "B4S": "=ROUND(B_4S,0)",
        "B4S*2U": "=ROUND(B_4S*K_4S2U,0)",
        "B4S*8": "=ROUND(B_4S*K_8S,0)",
        "BGPU": "=ROUND(B_GPU,0)",
        "BGPU8": "=ROUND(B_GPU8,0)",
        "BE": "=ROUND(B_E,0)",
        "BE*TWR": "=ROUND(B_E*K_TWR,0)",
        "B2U*TWR": "=ROUND(B_2U*K_TWR,0)",
        "B2U*1S*1U": "=ROUND(B_2U*K_1S*K_1U,0)",
        "B2U*1S": "=ROUND(B_2U*K_1S,0)",
        "B2U*HD": "=ROUND(B_2U*K_HD,0)",
        "B2U*LC": "=ROUND(B_2U*K_LC,0)",
        "B1U*BL": "=ROUND(B_2U*K_1U*K_BLADE,0)",
        "B4S*BL": "=ROUND(B_4S*K_BLADE,0)",
        "BE*EDGE": "=ROUND(B_E*K_EDGE,0)",
        "BWS1": "=ROUND(B_WS1,0)",
        "BWS2": "=ROUND(B_WS2,0)",
    }
    for i, t in enumerate(TEMPLATES):
        r = i + 2
        tid = t[0]
        for c, v in enumerate(t[:8], 1):
            ws.cell(r, c, v).font = F
            ws.cell(r, c).alignment = WRAP
        ws.cell(r, 9, kinds[t[8]]).number_format = "#,##0"
        ws.cell(r, 10, f'=SUMIFS(标准配置BOM!$J:$J,标准配置BOM!$A:$A,A{r})').number_format = "#,##0"
        ws.cell(r, 11, f'=SUMIFS(标准配置BOM!$K:$K,标准配置BOM!$A:$A,A{r})').number_format = "#,##0"
        ws.cell(r, 12, f'=SUMIFS(标准配置BOM!$L:$L,标准配置BOM!$A:$A,A{r})').number_format = "#,##0"
        ws.cell(r, 13, f'=SUMIFS(标准配置BOM!$M:$M,标准配置BOM!$A:$A,A{r})').number_format = "#,##0"
        ws.cell(r, 14, f'=SUMIFS(标准配置BOM!$N:$N,标准配置BOM!$A:$A,A{r})').number_format = "#,##0"
        ws.cell(r, 15, t[9]).font = FN
        ws.cell(r, 15).alignment = WRAP
        for c in range(9, 15):
            ws.cell(r, c).font = F
        ws.row_dimensions[r].height = 32
    ws.cell(1, 9).comment = Comment("机箱、电源、风扇、背板、网卡，以及板载 RAID。不含 CPU、内存、硬盘、独立 RAID、GPU。", "pilot")
    widths(ws, [14, 12, 10, 12, 12, 18, 10, 52, 12, 12, 12, 12, 12, 12, 55])
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:O{1 + len(TEMPLATES)}"


def write_bom(ws, part_row):
    header(ws, ["模板ID", "PN", "数量", "部件类", "部件子类", "部件描述", "剔除标记",
                "单价(元)", "小计(元)", "计入内存", "计入硬盘", "计入RAID", "计入GPU", "计入SSD"])
    P = "部件库"
    bom_rows = {tid: [] for tid in BOM}
    r = 2
    for tid, _rest in [(t[0], None) for t in TEMPLATES]:
        for pn, qty in BOM[tid]:
            yellow(ws.cell(r, 1), tid)
            yellow(ws.cell(r, 2), pn)
            yellow(ws.cell(r, 3), qty, "0")
            ws.cell(r, 4, f'=IFERROR(INDEX({P}!$B:$B,MATCH($B{r},{P}!$A:$A,0)),"")')
            ws.cell(r, 5, f'=IFERROR(INDEX({P}!$C:$C,MATCH($B{r},{P}!$A:$A,0)),"")')
            ws.cell(r, 6, f'=IFERROR(INDEX({P}!$E:$E,MATCH($B{r},{P}!$A:$A,0)),"")')
            ws.cell(r, 7, f'=IFERROR(INDEX({P}!$D:$D,MATCH($B{r},{P}!$A:$A,0)),"")')
            ws.cell(r, 8, f'=IFERROR(INDEX({P}!$G:$G,MATCH($B{r},{P}!$A:$A,0)),"")').number_format = "#,##0"
            ws.cell(r, 9, f'=IF(OR(C{r}="",H{r}=""),0,C{r}*H{r})').number_format = "#,##0"
            ws.cell(r, 10, f'=IF(D{r}="内存",I{r},0)').number_format = "#,##0"
            ws.cell(r, 11, f'=IF(D{r}="硬盘",I{r},0)').number_format = "#,##0"
            ws.cell(r, 12, f'=IF(D{r}="RAID/HBA",I{r},0)').number_format = "#,##0"
            ws.cell(r, 13, f'=IF(G{r}="GPU",I{r},0)').number_format = "#,##0"
            ws.cell(r, 14, f'=IF(G{r}="SSD",I{r},0)').number_format = "#,##0"
            for c in range(4, 15):
                ws.cell(r, c).font = F
            bom_rows[tid].append(r)
            r += 1
    ws.cell(1, 3).comment = Comment("改数量会改变该模板所有型号的整机价。底座不变。", "pilot")
    widths(ws, [14, 16, 8, 12, 12, 28, 10, 12, 12, 12, 12, 12, 12, 12])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:N{r}"
    return bom_rows


def write_models(ws):
    header(ws, [
        "序号", "现库ID", "现库型号", "PSREF标准名", "机型类别", "模板ID", "档次", "代际组", "现库整机价(元)",
        "CPU或模块PN", "数量", "单价(元)", "CPU/模块小计(元)",
        "内存(元)", "硬盘(元)", "RAID(元)", "GPU(元)", "其中SSD(元)", "底座(元)",
        "已定价部件(元)", "型号锚价(元)",
        "R-全配", "R-不含GPU", "R-不含GPU不含SSD", "锚价口径", "备注",
        "R全配|官网实测", "R全配|其他平台", "R全配|参数推算",
    ])
    model_rows = {}
    for i, m in enumerate(MODELS):
        r = i + 2
        dbid, short, std, cat, price, tid, tier, gen, note = m
        model_rows[short] = r
        ws.cell(r, 1, i + 1).font = F
        ws.cell(r, 2, dbid).font = F
        ws.cell(r, 3, short).font = F
        ws.cell(r, 4, std).font = F
        ws.cell(r, 5, cat).font = F
        yellow(ws.cell(r, 6), tid)
        yellow(ws.cell(r, 7), tier)
        yellow(ws.cell(r, 8), gen)
        yellow(ws.cell(r, 9), price, "#,##0")
        key = f'INDEX(标准配置模板!$C$2:$C$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0))&"|"&H{r}&"|"&G{r}'
        ws.cell(r, 10, f'=IFERROR(INDEX(CPU对照!$E$2:$E$40,MATCH({key},CPU对照!$A$2:$A$40,0)),"")')
        ws.cell(r, 11, f'=IFERROR(INDEX(CPU对照!$F$2:$F$40,MATCH({key},CPU对照!$A$2:$A$40,0)),"")').number_format = "0"
        ws.cell(r, 12, f'=IF(J{r}="","",IFERROR(INDEX(部件库!$G:$G,MATCH(J{r},部件库!$A:$A,0)),""))').number_format = "#,##0"
        ws.cell(r, 13, f'=IF(OR(K{r}="",L{r}=""),"",K{r}*L{r})').number_format = "#,##0"
        ws.cell(r, 14, f'=IFERROR(INDEX(标准配置模板!$J$2:$J$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0)),"")').number_format = "#,##0"
        ws.cell(r, 15, f'=IFERROR(INDEX(标准配置模板!$K$2:$K$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0)),"")').number_format = "#,##0"
        ws.cell(r, 16, f'=IFERROR(INDEX(标准配置模板!$L$2:$L$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0)),"")').number_format = "#,##0"
        ws.cell(r, 17, f'=IFERROR(INDEX(标准配置模板!$M$2:$M$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0)),"")').number_format = "#,##0"
        ws.cell(r, 18, f'=IFERROR(INDEX(标准配置模板!$N$2:$N$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0)),"")').number_format = "#,##0"
        ws.cell(r, 19, f'=IFERROR(INDEX(标准配置模板!$I$2:$I$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0)),"")').number_format = "#,##0"
        ws.cell(r, 20, f'=IF(M{r}="","",M{r}+N{r}+O{r}+P{r}+Q{r})').number_format = "#,##0"
        ws.cell(r, 21, f'=IF(OR(T{r}="",S{r}=""),"",T{r}+S{r})').number_format = "#,##0"
        ws.cell(r, 22, f'=IF(OR(I{r}="",U{r}="",I{r}=0),"",U{r}/I{r})').number_format = "0.00"
        ws.cell(r, 23, f'=IF(OR(I{r}="",U{r}="",I{r}=0),"",(U{r}-Q{r})/I{r})').number_format = "0.00"
        ws.cell(r, 24, f'=IF(OR(I{r}="",U{r}="",I{r}=0),"",(U{r}-Q{r}-R{r})/I{r})').number_format = "0.00"
        ws.cell(r, 25,
                f'=IF(OR(F{r}="",G{r}=""),"",'
                f'IF(AND(G{r}="标准",H{r}=INDEX(标准配置模板!$D$2:$D$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0)),'
                f'ISNUMBER(SEARCH("|"&C{r}&"|",INDEX(标准配置模板!$F$2:$F$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0))))),'
                f'INDEX(标准配置模板!$E$2:$E$30,MATCH(F{r},标准配置模板!$A$2:$A$30,0)),"参数推算"))')
        ws.cell(r, 26, note).font = F
        ws.cell(r, 26).alignment = WRAP
        for col, kind in ((27, "官网实测"), (28, "其他平台"), (29, "参数推算")):
            ws.cell(r, col, f'=IF($Y{r}="{kind}",V{r},"")').number_format = "0.00"
        for c in range(10, 30):
            if c != 26:
                ws.cell(r, c).font = F
    ws.cell(1, 21).comment = Comment("底座 + CPU/模块 + 内存 + 硬盘 + RAID + GPU。改 BOM 数量或部件单价，这里会变；底座不变。", "pilot")
    widths(ws, [6, 10, 14, 26, 16, 14, 8, 10, 14, 16, 8, 12, 16, 12, 12, 12, 12, 12, 12, 16, 14, 10, 12, 16, 12, 36, 14, 14, 14])
    ws.freeze_panes = "E2"
    ws.auto_filter.ref = f"A1:AC{len(MODELS) + 1}"
    return model_rows


def write_detail(ws, bom_rows, model_rows):
    header(ws, ["现库型号", "模板ID", "项目", "PN", "数量", "单价(元)", "小计(元)"])
    r = 2
    order = [m[1] for m in MODELS]
    tid_of = {m[1]: m[5] for m in MODELS}
    for short in order:
        mr = model_rows[short]
        tid = tid_of[short]
        # CPU / 模块
        ws.cell(r, 1, f"=机型清单!C{mr}").font = F
        ws.cell(r, 2, f"=机型清单!F{mr}").font = F
        ws.cell(r, 3, "CPU或计算模块").font = F
        ws.cell(r, 4, f"=机型清单!J{mr}").font = F
        ws.cell(r, 5, f"=机型清单!K{mr}").font = F
        ws.cell(r, 6, f"=机型清单!L{mr}").number_format = "#,##0"
        ws.cell(r, 7, f"=机型清单!M{mr}").number_format = "#,##0"
        for c in range(6, 8):
            ws.cell(r, c).font = F
        r += 1
        for br in bom_rows[tid]:
            ws.cell(r, 1, f"=机型清单!C{mr}").font = F
            ws.cell(r, 2, f"=标准配置BOM!A{br}").font = F
            ws.cell(r, 3, f'=标准配置BOM!D{br}&IF(标准配置BOM!E{br}="","", " / "&标准配置BOM!E{br})').font = F
            ws.cell(r, 4, f"=标准配置BOM!B{br}").font = F
            ws.cell(r, 5, f"=标准配置BOM!C{br}").font = F
            ws.cell(r, 6, f"=标准配置BOM!H{br}").number_format = "#,##0"
            ws.cell(r, 7, f"=标准配置BOM!I{br}").number_format = "#,##0"
            ws.cell(r, 6).font = F
            ws.cell(r, 7).font = F
            r += 1
        ws.cell(r, 1, f"=机型清单!C{mr}").font = FR
        ws.cell(r, 2, f"=机型清单!F{mr}").font = FR
        ws.cell(r, 3, "底座").font = FR
        ws.cell(r, 4, "—").font = FR
        ws.cell(r, 5, 1).font = FR
        ws.cell(r, 6, f"=机型清单!S{mr}").number_format = "#,##0"
        ws.cell(r, 7, f"=机型清单!S{mr}").number_format = "#,##0"
        ws.cell(r, 6).font = FR
        ws.cell(r, 7).font = FR
        r += 1
    widths(ws, [16, 14, 22, 16, 8, 12, 12])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:G{r}"
    ws.cell(1, 3).comment = Comment("同一模板的机器，内存、硬盘、RAID、GPU 这几行的数量和单价相同。不同的是 CPU 和（若档次相同则相同的）底座。", "pilot")


def write_analysis(ws):
    ws["A1"] = "零整比 R（部件单列）"
    ws["A1"].font = FT
    ws["A3"] = "CV 阈值"
    yellow(ws.cell(3, 2), 0.2, "0%")
    ws["A3"].font = FB
    ws["A4"] = "最少样本"
    yellow(ws.cell(4, 2), 30, "0")
    ws["A4"].font = FB
    heads = ["口径（通过/不通过只看官网实测）", "样本", "R全配中位数", "R全配平均", "标准差", "CV", "最小", "最大", "样本达标", "CV达标"]
    for c, h in enumerate(heads, 1):
        cell = ws.cell(6, c, h)
        cell.font = FB
        cell.fill = HEAD
        cell.alignment = WRAP
    cohorts = [("官网实测", "机型清单!$AA$2:$AA$80"), ("其他平台", "机型清单!$AB$2:$AB$80"), ("参数推算", "机型清单!$AC$2:$AC$80")]
    for i, (name, col) in enumerate(cohorts):
        r = 7 + i
        ws.cell(r, 1, name).font = FB
        vals = [
            (f"=COUNT({col})", "0"),
            (f'=IFERROR(MEDIAN({col}),"")', "0.00"),
            (f'=IFERROR(AVERAGE({col}),"")', "0.00"),
            (f'=IFERROR(STDEV({col}),"")', "0.00"),
            (f'=IFERROR(E{r}/D{r},"")', "0.0%"),
            (f'=IFERROR(MIN({col}),"")', "0.00"),
            (f'=IFERROR(MAX({col}),"")', "0.00"),
            (f'=IF(B{r}>=$B$4,"是","否")', "0"),
            (f'=IF(F{r}="","",IF(F{r}<=$B$3,"是","否"))', "@"),
        ]
        for c, (formula, fmt) in enumerate(vals, 2):
            cell = ws.cell(r, c, formula)
            cell.font = F
            cell.number_format = fmt
    ws["A11"] = "结论（仅官网实测）"
    ws["A11"].font = FB
    ws["B11"] = '=IF(AND(I7="是",J7="是"),"通过：品类×品牌一个 R 成立",IF(I7="否","不通过：对得上标准配置的官网实测不足 30 台",IF(J7="否","不通过：官网实测 R 离散","待填")))'
    ws.merge_cells("B11:J11")
    ws["B11"].font = F
    ws["A13"] = "按模板（含参数推算，不参与通过/不通过）"
    ws["A13"].font = FB
    for c, h in enumerate(["模板ID", "型号数", "R全配平均", "R最小", "R最大", "标准档锚价见机型清单"], 1):
        cell = ws.cell(14, c, h)
        cell.font = FB
        cell.fill = HEAD
    for i in range(len(TEMPLATES)):
        r = 15 + i
        src = 2 + i
        ws.cell(r, 1, f"=标准配置模板!A{src}").font = F
        ws.cell(r, 2, f'=COUNTIF(机型清单!$F$2:$F$80,A{r})').font = F
        ws.cell(r, 3, f'=IFERROR(AVERAGEIFS(机型清单!$V$2:$V$80,机型清单!$F$2:$F$80,A{r}),"")').number_format = "0.00"
        ws.cell(r, 4, f'=IFERROR(_xlfn.MINIFS(机型清单!$V$2:$V$80,机型清单!$F$2:$F$80,A{r}),"")').number_format = "0.00"
        ws.cell(r, 5, f'=IFERROR(_xlfn.MAXIFS(机型清单!$V$2:$V$80,机型清单!$F$2:$F$80,A{r}),"")').number_format = "0.00"
        for c in range(1, 6):
            ws.cell(r, c).font = F
    last = 15 + len(TEMPLATES) + 1
    ws.cell(last, 1, "SR590 与 SR650 的内存、硬盘、RAID 应相同，锚价差额等于两颗 CPU 的单价差。把 BOM 里内存数量改掉后，两台一起变，底座不变。").font = FN
    ws.merge_cells(start_row=last, start_column=1, end_row=last, end_column=6)
    widths(ws, [42, 12, 14, 12, 12, 22, 12, 12, 12, 12])


def write_issues(ws):
    header(ws, ["问题", "影响", "处理"])
    rows = [
        ("CPU 没有官网选件价", "金牌先取 ¥8,000/颗，其余 CPU 按黄字系数折算。底座是用这个假设从整机报价里减出来的。", "改推算规则里的金牌单价。对得上报价的机器总价不变，其他机器会变"),
        ("DDR5 单价是估计", "32GB DDR5 = DDR4 单价 × 1.30，写在部件库，不进底座。", "改 DDR5 倍数，或把该行改成真实单价"),
        ("2U 报价没写 RAID", "SR650 的标准价 = ¥56,800 + 一块 730。不是报价原数。", "若认定报价已含某种卡，在 BOM 里把 730 数量改为 0，或把卡价从报价里扣掉"),
        ("入门不再乘整机系数", "SR590 与 SR650 只差 CPU 单价，磁盘内存 RAID 底座都相同。", "若价值型机箱也应更便宜，需要另给入门一套底座，而不是去砍硬盘"),
        ("板载 RAID 不单列", "至强 E、边缘、刀片、高密、GPU 官网四卡配置都没有独立 RAID 行。", "以后若标准配置改为加卡，在 BOM 加一行即可"),
        ("SE350 是计算模块", "至强 D 焊在主板上，一条模块价含 CPU 和主板。内存、硬盘仍单列。", "模块价在推算规则，当前 ¥6,000 是假设"),
        ("官网实测只剩对得上的配置", "四路 ¥72,000 和 GPU 四卡 ¥181,060。样本不够 30。", "结论保持不通过"),
        ("现库价不分代际", "SR650 各代现库都是 ¥33,000，标准价会随 CPU 和内存代数变化，R 会被拉开。", "用来观察现库价，不要改平"),
    ]
    for i, row in enumerate(rows, 2):
        for c, v in enumerate(row, 1):
            ws.cell(i, c, v).font = F
            ws.cell(i, c).alignment = WRAP
        ws.row_dimensions[i].height = 32
    widths(ws, [28, 72, 48])
    ws.freeze_panes = "A2"


def write_readme(ws):
    ws["A1"] = "联想零整比试点 · 标准配置版"
    ws["A1"].font = FT
    lines = [
        ("单列部件", "CPU、内存、硬盘、独立 RAID 卡必须有单价。支持 GPU 的标准配置再加 GPU。机箱、电源、风扇、背板、网卡在底座。"),
        ("改配置", "在「标准配置BOM」改数量，或在「部件库 / 推算规则」改单价。该模板下每台机器的锚价会变，底座不变。"),
        ("档次", "入门和标准共用一套内存、硬盘、RAID。差别只在「CPU对照」里的 CPU。SR590 比 SR650 便宜，是因为铜牌单价更低。"),
        ("焊死的 CPU", "只有 SE350。至强 D 和主板合成一条计算模块。内存和硬盘仍然分开。"),
        ("板载 RAID", "没有独立卡的模板不加 RAID 行，避免和底座里的板载控制器重复计价。"),
        ("底座怎么来", "用对得上的整机报价，减去报价里的 CPU、内存、硬盘、RAID、GPU。1U、塔式、刀片等用这个底座乘黄字系数。"),
        ("怎么看", "机型清单看每台的分项和锚价。配置明细把同一台拆成 CPU、内存、硬盘、RAID、GPU、底座。"),
        ("通过标准", "R分析里，官网实测样本 ≥ 30 且 CV ≤ 20% 才算通过。现在对得上的官网配置只有四路和四卡 GPU。"),
    ]
    for i, (k, v) in enumerate(lines):
        ws.cell(3 + i, 1, k).font = FB
        ws.cell(3 + i, 2, v).font = F
        ws.cell(3 + i, 2).alignment = WRAP
        ws.row_dimensions[3 + i].height = 30
    widths(ws, [16, 110])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        OUT = Path(sys.argv[1])
    build()

"""小型机定价模型（D-062，现价口径）：平台、代际、级别与标准配置路数的推定规则和参数初值。

整机参考价 = (底座 + 处理器现价 × 颗数) × 品牌系数 + 内存现价 × 条数 + 2 块硬盘
- 底座按「级别 × 平台系数」取固定值，不随代际变化（与 x86 的 D-049 一致）；
- 处理器按「平台 × 代际」取现价，内存和硬盘按代际对应的 DDR2 / DDR3 / DDR4 现价；
- 刀片的底座按刀片单元计：每 2 路一个单元（BL870c = 2 个单元，BL890c = 4 个单元）；
- 容错服务器（Stratus ftServer）是双机冗余的 x86：处理器取 x86 同代际标准档 CPU，颗数为每侧路数 × 2；
- HMC 管理控制台不是主机，按固定价计。
现价按是否在售分口径：在售代际（IN_SALE_GENS）取新品价（厂商目录价 × K_MINI_LIST），用在售模板。
停产代际自 2026-11-21 起，有上市价样本的处理器与入门底座改为上市标价 × FX_USD × K_VAT
（不打 K_MINI_LIST，与 x86 停产 CPU 官网价一致）；没有干净样本的代际仍沿用二手推算。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

MINI_CLASS = "小型机"
# HMC 是 POWER 小型机的管理设备（硬件多为 x86 机架 / 台式机），单列机型类别，仍按小型机模型的固定价模板计价
HMC_CLASS = "小型机管理控制台（HMC）"
TEMPLATE_PREFIX = "T-MINI-"
HMC_TEMPLATE = "T-MINI-HMC"
SECTION = "小型机定价（现价口径，推算待校准）"

PLATFORM_NAME = {
    "POWER": "POWER 小型机", "SPARC": "SPARC 小型机", "IA64": "安腾小型机", "PARISC": "PA-RISC 小型机",
    "ALPHA": "Alpha 小型机", "CELL": "Cell 刀片", "FT": "x86 容错服务器",
    "OPTERON": "Opteron 小型机",
}
LEVEL_NAME = {"W": "工作站", "B": "刀片", "E": "入门", "M": "中端", "H": "高端"}

# 代际 → (平台, 说明, 处理器现价（元 / 颗，含税）, 内存代)
GENERATIONS: Dict[str, Tuple[str, str, float, str]] = {
    "P4": ("POWER", "POWER4 及更早（POWER3、RS64）", 52150, "D2"),
    "P5": ("POWER", "POWER5 / PowerPC 970", 61777, "D2"),
    "P6": ("POWER", "POWER6 / 6+", 92265, "D2"),
    "P7": ("POWER", "POWER7 / 7+", 47657, "D3"),
    "P8": ("POWER", "POWER8", 60975, "D3"),
    "P9": ("POWER", "POWER9", 14562, "D4"),
    "P10": ("POWER", "Power10", 17600, "D4"),
    "US2": ("SPARC", "UltraSPARC I / II", 52150, "D2"),
    "US3": ("SPARC", "UltraSPARC III / IIIi / IV", 500, "D2"),
    "S64V": ("SPARC", "SPARC64 V / GP（PrimePower）", 500, "D2"),
    "T1": ("SPARC", "UltraSPARC T1", 600, "D2"),
    "T2": ("SPARC", "UltraSPARC T2 / T2 Plus", 1000, "D2"),
    "S64VII": ("SPARC", "SPARC64 VI / VII（M3000~M9000）", 2000, "D2"),
    "T3": ("SPARC", "SPARC T3", 124357, "D3"),
    "T4": ("SPARC", "SPARC T4", 4000, "D3"),
    "T5": ("SPARC", "SPARC T5 / M5 / M6", 195786, "D3"),
    "S64X": ("SPARC", "SPARC64 X / XII（M10 / M12）", 141044, "D3"),
    "M7": ("SPARC", "SPARC M7 / S7", 347572, "D4"),
    "M8": ("SPARC", "SPARC M8", 302400, "D4"),
    "PA": ("PARISC", "PA-8x00", 47336, "D2"),
    "IT2": ("IA64", "Itanium 2（Madison / Montecito / 9100）", 15886, "D2"),
    "IT93": ("IA64", "Itanium 9300（Tukwila）", 16519, "D3"),
    "IT95": ("IA64", "Itanium 9500（Poulson）", 10831, "D3"),
    "IT97": ("IA64", "Itanium 9700（Kittson）", 26500, "D3"),
    "EV5": ("ALPHA", "Alpha 21164（EV5 / EV56）", 300, "D2"),
    "EV6": ("ALPHA", "Alpha 21264（EV6 / EV67）", 500, "D2"),
    "EV7": ("ALPHA", "Alpha 21264C / 21364（EV68 / EV7）", 1000, "D2"),
    "CELL": ("CELL", "Cell Broadband Engine / PowerXCell", 800, "D2"),
    "OPT8": ("OPTERON", "Opteron 8000（双核 / 四核）", 13500, "D2"),
}
# 容错服务器的 x86 代际 → 内存代
FT_MEMORY = {"NHM": "D3", "SNB": "D3", "HSW": "D4", "SKL": "D4", "CL": "D4"}

# 仍在销售的代际：取新品价，用在售模板（内存代记为 NEW）
IN_SALE_GENS = {"P10", "M8"}
NEW_MEM = "NEW"

# 内存代 → BOM：(内存部件, 每路条数, 硬盘部件, 硬盘块数)；内存按「内存半槽」规则，有槽数时按槽数计
MEMORY_BOM = {
    "D2": ("MEM-DDR2-8", 4, "DISK-SAS300", 2),
    "D3": ("MEM-DDR3-32", 4, "DISK-SAS600", 2),
    "D4": ("4X77A08633", 4, "4XB7A83970", 2),
    NEW_MEM: ("MEM-MINI-OEM-32", 4, "DISK-MINI-OEM-800", 2),
}

PACK6 = "采集包 6（2026-11-20）"
IBM_LIST = "IBM Power10 入门机 2022 目录价（IT Jungle 2022-09-26 转载，C 级）"
# 参数：名称 → (说明, 值, 公式, 依据)；有公式时以公式为准
PARAMS = {
    "FX_CAD": ("加元汇率", 5.1, None, "推算：2026-11 加元兑人民币约 5.1，可改"),
    "K_MINI_LIST": ("小型机在售目录价 → 国内成交", 0.55, None,
                    "推算待校准：IBM / Oracle 目录价在国内成交通常有 4~5 折扣，取 0.55，待国内中标价校准"),
    "K_MINI_USED": ("美国翻新挂牌价 → 国内二手", 0.6, None,
                    "推算待校准：美国翻新商挂牌价含质保与渠道加价；国内仅见一条已失效的 rx2800 i4（4 核 32GB）45,000 元，"
                    "约为美国同类挂牌价的 0.6~0.7，取 0.6，待国内二手价校准"),
    "B_MINI_E": ("小型机入门底座（停产上市价口径）", 25272, "=ROUND(3150*FX_USD*K_VAT,0)",
                 "2026-11-21 上市价：Power S914 / S922 空机箱 3,150 美元（IBM105 / IBM106，不含处理器与内存）"
                 "× FX_USD × K_VAT。原二手口径 40,000 保留在备注，不再参与市场价"),
    "B_MINI_M": ("小型机中端底座（停产二手口径）", 120000, "=B_MINI_E*3", "推算待校准：按入门 × 3（4 路 4U 中端机）"),
    "B_MINI_H": ("小型机高端底座（停产二手口径）", 320000, "=B_MINI_E*8", "推算待校准：按入门 × 8（多抽屉企业级）"),
    "B_MINI_B": ("小型机刀片单元底座（停产二手口径）", 6000, None,
                 f"推算待校准：{PACK6} M010 BL860c i4（2 颗 9560、128GB）美国翻新 5,895 美元折国内约 2.8 万，"
                 "扣除 2 颗处理器、内存、硬盘后 ÷ K_MINI_IA64"),
    "B_MINI_W": ("小型机工作站底座（停产二手口径）", 8000, "=B_MINI_E*0.2", "推算待校准：无样本，按入门 × 0.2"),
    "B_MINI_NEW_E": ("小型机入门底座（在售新品口径）", 24300, "=ROUND(5500*FX_USD*K_VAT*K_MINI_LIST,0)",
                     f"推算待校准：{IBM_LIST} S1014 / S1022 底座 5,500 美元 × FX_USD × K_VAT × K_MINI_LIST"),
    "B_MINI_NEW_M": ("小型机中端底座（在售新品口径）", 53000, "=ROUND(12000*FX_USD*K_VAT*K_MINI_LIST,0)",
                     f"推算待校准：{IBM_LIST} S1024 底座 12,000 美元 × FX_USD × K_VAT × K_MINI_LIST"),
    "B_MINI_NEW_H": ("小型机高端底座（在售新品口径）", 159000, "=B_MINI_NEW_M*3", "推算待校准：无样本，按中端 × 3"),
    "K_MINI_POWER": ("POWER 平台系数", 1.0, None, "基准平台；停产 POWER 暂无整机样本"),
    "K_MINI_SPARC": ("SPARC 平台系数", 0.2, None,
                     f"推算待校准：{PACK6} M040 SPARC M10-1（2,500 美元）、M042 T7-1（8,113 美元）美国翻新整机折国内后，"
                     "扣除处理器、内存、硬盘反推，约为同级安腾的 0.3"),
    "K_MINI_IA64": ("安腾平台系数", 0.7, None, "推算待校准：停产二手底座以安腾样本反推，本系数保持 0.7"),
    "K_MINI_PARISC": ("PA-RISC 平台系数", 0.6, None, "推算待校准：平台已停产，按 POWER 同级 × 0.6"),
    "K_MINI_ALPHA": ("Alpha 平台系数", 0.5, None, "推算待校准：平台已停产，按 POWER 同级 × 0.5"),
    "K_MINI_CELL": ("Cell 平台系数", 0.5, None, "推算待校准：Cell 刀片（QS2x），按 POWER 刀片 × 0.5"),
    "K_MINI_OPTERON": ("Opteron 平台系数", 1.0, None,
                      "2026-11-23 用户确认处理器每颗 13,500；平台系数暂取 1（与 POWER 基准相同），待整机样本校准"),
    "P_FT_E": ("容错服务器入门底座（每侧 1 路）", 250000, None,
               "推算待校准：Stratus ftServer 2xxx 系列双机冗余整机，不含 CPU、内存；暂无采集样本"),
    "P_FT_M": ("容错服务器中端底座（每侧 2 路）", 350000, None, "推算待校准：Stratus ftServer 4xxx / 6xxx 系列，按入门 × 1.4"),
    "P_MINI_HMC": ("HMC 管理控制台", 20000, None, "推算待校准：IBM HMC 为 1U x86 管理设备，按固定价计"),
}

# 有采集依据的处理器单价公式：代际 → (公式, 依据)
LAUNCH = "上市价样本 2026-11-21：美元标价 × FX_USD × K_VAT（不打 K_MINI_LIST）"
CPU_FORMULAS = {
    "P4": ("=ROUND(6500*FX_USD*K_VAT,0)", f"{LAUNCH}。IBM004：p630 双路 POWER4 卡 13,000 美元，折每颗 6,500"),
    "P5": ("=ROUND(7700*FX_USD*K_VAT,0)", f"{LAUNCH}。IBM047：i5 570 单路处理器激活标价 7,700 美元"),
    "P6": ("=ROUND(11500*FX_USD*K_VAT,0)", f"{LAUNCH}。IBM054：p570 双核 POWER6 卡 11,500 美元（按核激活高于入门整机，不叠加）"),
    "P7": ("=ROUND(5940*FX_USD*K_VAT,0)", f"{LAUNCH}。IBM081：Power 750 八核卡 FC8334 标价 5,940 美元"),
    "P8": ("=ROUND(7600*FX_USD*K_VAT,0)", f"{LAUNCH}。IBM098：S824 十二核卡 FC EPXH 标价 7,600 美元"),
    "P9": ("=ROUND(1815*FX_USD*K_VAT,0)", f"{LAUNCH}。IBM108：S914 四核 POWER9 卡 1,815 美元（十二核卡 28,322 见 IBM109，入门取四核）"),
    "IT2": ("=ROUND(1980*FX_USD*K_VAT,0)", f"{LAUNCH}。HPI063 / HPI071：单颗安腾 2 标价 1,650 与 1,980 美元，取 1,980"),
    "IT93": ("=ROUND(2059*FX_USD*K_VAT,0)", f"{LAUNCH}。HPI082：安腾 9340 四核 Intel 千颗价 2,059 美元"),
    "IT95": ("=ROUND(1350*FX_USD*K_VAT,0)", f"{LAUNCH}。HPI091：安腾 9520 Intel 托盘价 1,350 美元"),
    "IT97": ("=ROUND(5495*FX_USD*K_VAT*K_MINI_USED,0)", f"{PACK6} C14：安腾 9760 套件美国翻新 1 条 5,495 美元 × K_MINI_USED（无上市价样本）"),
    "PA": ("=ROUND(5900*FX_USD*K_VAT,0)", f"{LAUNCH}。HPI005 / HPI016 / HPI020：单颗 PA-8600 / 8700 模块 4,500 / 6,181 / 5,900 美元，取中位 5,900"),
    "US2": ("=ROUND(6500*FX_USD*K_VAT,0)", f"{LAUNCH}。SPC015：UltraSPARC II 450MHz 模块 6,500 美元"),
    "T3": ("=ROUND(31000*FX_USD*K_VAT/2,0)", f"{LAUNCH}。SPC077：T3-4 双路套件 31,000 美元，折每颗"),
    "T5": ("=ROUND(48805*FX_USD*K_VAT/2,0)", f"{LAUNCH}。SPC086：T5 双路套件 48,805 美元，折每颗"),
    "S64X": ("=ROUND(17580*FX_USD*K_VAT,0)", f"{LAUNCH}。SPC100：SPARC64 XII 单颗套件 17,580 美元（核心激活另计，未加）"),
    "M7": ("=ROUND(43322*FX_USD*K_VAT,0)", f"{LAUNCH}。SPC108：M7 系统板含 1 颗 SPARC M7，标价 43,322 美元"),
    "P10": ("=ROUND(3999*FX_USD*K_VAT*K_MINI_LIST,0)", f"{PACK6} C04：{IBM_LIST} 12 核 #EPGG 每颗 3,999 美元 × K_MINI_LIST"),
    "M8": ("=ROUND(103059.99*FX_CAD*K_VAT*K_MINI_LIST-B_MINI_NEW_E,0)",
           f"{PACK6} M043：SPARC T8-1 空配（1 颗 M8）CDW.ca 103,059.99 加元 × K_MINI_LIST，扣除在售入门底座"),
}
# 有上市价公式、本次改写的停产代际（在售 P10 / M8 与仍为二手的 IT97 不在内）
LAUNCH_GENS = {"P4", "P5", "P6", "P7", "P8", "P9", "IT2", "IT93", "IT95", "PA", "US2", "T3", "T5", "S64X", "M7"}
CPU_ESTIMATES = {
    "S64X": f"推算待校准：{PACK6} M040 SPARC M10-1 整机折国内约 1.2 万，扣除底座与内存后约 2,000",
    "OPT8": "2026-11-23 用户确认：Opteron 8000 每颗 13,500 元，固定价，不按汇率换算",
}

# 在售模板的原厂内存 / 硬盘：PN → (部件类, 描述, 值, 公式, 依据)
OEM_PARTS = {
    "MEM-MINI-OEM-32": ("内存", "小型机原厂内存 32GB（在售新品口径）", 16400, "=ROUND(32*116*FX_USD*K_VAT*K_MINI_LIST,0)",
                        f"{IBM_LIST}：S1022 单路 384GB 与双路 768GB 配置差价扣除 1 颗处理器，约 116 美元 / GB"),
    "DISK-MINI-OEM-800": ("硬盘", "小型机原厂 800GB NVMe（在售新品口径）", 6600, "=ROUND(1500*FX_USD*K_VAT*K_MINI_LIST,0)",
                          f"{IBM_LIST}：S1022 配置价扣除底座、处理器、内存后 4 块 800GB 约 6,000 美元，每块约 1,500 美元"),
}


@dataclass
class MiniClass:
    kind: str                      # 小型机 / x86 / HMC / 未识别
    platform: Optional[str] = None
    generation: Optional[str] = None
    level: Optional[str] = None
    sockets: Optional[int] = None
    basis: str = ""

    @property
    def template_id(self) -> Optional[str]:
        if self.kind == "HMC":
            return HMC_TEMPLATE
        if self.kind != "小型机" or not (self.platform and self.level and self.sockets and self.generation):
            return None
        return template_id(self.platform, self.level, self.sockets, memory_gen(self.platform, self.generation))


def machine_class(m: MiniClass) -> str:
    return HMC_CLASS if m.kind == "HMC" else MINI_CLASS


def memory_gen(platform: str, generation: str) -> str:
    if platform == "FT":
        return FT_MEMORY.get(generation, "D4")
    if generation in IN_SALE_GENS:
        return NEW_MEM
    return GENERATIONS[generation][3]


def template_id(platform: str, level: str, sockets: int, mem: str) -> str:
    return f"{TEMPLATE_PREFIX}{platform}-{level}{sockets}S-{mem}"


def cpu_socket(platform: str, sockets: int) -> str:
    return f"{platform}-{sockets}S"


def blade_units(sockets: int) -> int:
    return max(1, sockets // 2)


def base_formula(platform: str, level: str, sockets: int, mem: Optional[str] = None) -> str:
    if platform == "FT":
        return f"=ROUND(P_FT_{level},0)"
    if mem == NEW_MEM:
        return f"=ROUND(B_MINI_NEW_{level if level in ('E', 'M', 'H') else 'E'},0)"
    units = f"*{blade_units(sockets)}" if level == "B" and blade_units(sockets) > 1 else ""
    return f"=ROUND(B_MINI_{level}{units}*K_MINI_{platform},0)"


def _norm(s: str) -> str:
    return re.sub(r"[\s_]+", "", (s or "")).upper().replace("（", "(").replace("）", ")")


# ---------- 规则：(正则, 代际, 级别, 路数, 依据) ----------
R = Tuple[str, str, str, int, str]

POWER_RULES: Tuple[R, ...] = (
    # Power10
    (r"S1014|9105-41B", "P10", "E", 1, "Power S1014（9105-41B）单路 Power10"),
    (r"S1022|9105-22", "P10", "E", 2, "Power S1022 / S1022s（9105-22A/B）双路 Power10"),
    (r"S1024|9105-42", "P10", "E", 2, "Power S1024（9105-42A）双路 Power10"),
    (r"E1050", "P10", "M", 4, "Power E1050 四路 Power10"),
    (r"E1080", "P10", "H", 8, "Power E1080 企业级 Power10"),
    # POWER9
    (r"S914|9009-41A", "P9", "E", 1, "Power S914 单路 POWER9"),
    (r"S92[024]|9009-22A|9009-42A", "P9", "E", 2, "Power S922 / S924 双路 POWER9"),
    (r"E950", "P9", "M", 4, "Power E950 四路 POWER9"),
    (r"E980|K8880G3", "P9", "H", 8, "Power E980 / 浪潮 K1 Power K8880G3 企业级 POWER9"),
    (r"K8820G3", "P9", "E", 2, "浪潮 K1 Power G3 系列为 POWER9（型号推定，待核）"),
    (r"K88[5-7]0G3", "P9", "M", 4, "浪潮 K1 Power G3 系列为 POWER9（型号推定，待核）"),
    (r"FP5280G3", "P9", "E", 2, "浪潮 FP5280G3 双路 POWER9"),
    # POWER8
    (r"S812L|S814", "P8", "E", 1, "Power S812L / S814 单路 POWER8"),
    (r"S822|S824|8001-22C", "P8", "E", 2, "Power S822 / S824 / S822LC 双路 POWER8"),
    (r"E850|8408-?E8E|8408-?44E", "P8", "M", 4, "Power E850 / E850C（8408-E8E / 44E）四路 POWER8"),
    (r"E870", "P8", "M", 4, "Power E870 中端 POWER8（标准配置按 4 路）"),
    (r"E880", "P8", "H", 8, "Power E880 企业级 POWER8"),
    (r"NA6814", "P8", "E", 1, "新云东方 NA6814 单路 POWER8（采集包 5 核实）"),
    (r"NA782[24]", "P8", "E", 2, "新云东方 NA7822 / NA7824 双路 POWER8（采集包 5 核实）"),
    (r"NA7844", "P8", "M", 4, "新云东方 NA7844 四路 POWER8（采集包 5 核实）"),
    (r"FP5180G2", "P8", "E", 1, "浪潮 OpenPower FP5180G2 单路 POWER8"),
    (r"(FP|CP)52[89][05]G2", "P8", "E", 2, "浪潮 OpenPower / K1 Power FP·CP 52x0G2 双路 POWER8"),
    (r"(FP|CP)546[68]G2|FP8260G2", "P8", "M", 4, "浪潮 FP·CP 546xG2 / FP8260G2 四路 POWER8"),
    # POWER7
    (r"NA7724", "P7", "E", 2, "新云东方 NA7724 双路 POWER7+（采集包 5 核实）"),
    (r"NA7745", "P7", "M", 4, "新云东方 NA7745 四路 POWER7+（采集包 5 核实）"),
    (r"POWERLINUX7R1|7R1", "P7", "E", 1, "PowerLinux 7R1 单路 POWER7"),
    (r"7R2", "P7", "E", 2, "PowerLinux 7R2 双路 POWER7"),
    (r"7R4", "P7", "M", 4, "PowerLinux 7R4 四路 POWER7"),
    (r"PS70[01]", "P7", "B", 1, "BladeCenter PS700 / PS701 单路 POWER7 刀片"),
    (r"PS70[23]", "P7", "B", 2, "BladeCenter PS702 / PS703 双路 POWER7 刀片"),
    (r"PS704", "P7", "B", 4, "BladeCenter PS704 四路 POWER7 刀片"),
    (r"P24L|P260|P270", "P7", "B", 2, "Flex System p24L / p260 / p270 双路 POWER7 / 7+ 计算节点"),
    (r"P460", "P7", "B", 4, "Flex System p460 四路 POWER7 计算节点"),
    (r"POWER?730|^P730$", "P7", "E", 2, "Power 730（8231-E2B，与 710 同机型号）双路 POWER7"),
    (r"8231-E2B|8202-E4B|POWER?710|POWER?720|^P71[0]$|^P720$", "P7", "E", 1,
     "Power 710 / 720（8231-E2B / 8202-E4B）单路 POWER7"),
    (r"8205|POWER?730|POWER?740|^P7[34]0$", "P7", "E", 2, "Power 730 / 740（8205-E6B / E6D）双路 POWER7"),
    (r"8233-E8B|8236-E8C|8408-?E8D|POWER?75[05]|POWER?760|^P75[05]$|^P760$", "P7", "M", 4,
     "Power 750 / 755 / 760 四路 POWER7"),
    (r"9117-MM[BCD]|9179-MH|POWER?7[78]0|^P7[78]0$", "P7", "M", 4, "Power 770 / 780 中端 POWER7（标准配置按 4 路）"),
    (r"9119-FHB|POWER?795|^P795$|^P775$", "P7", "H", 8, "Power 795 / 775 企业级 POWER7"),
    # POWER6
    (r"JS12", "P6", "B", 1, "BladeCenter JS12 单路 POWER6 刀片"),
    (r"JS2[23]", "P6", "B", 2, "BladeCenter JS22 / JS23 双路 POWER6 刀片"),
    (r"JS43", "P6", "B", 4, "BladeCenter JS43 四路 POWER6+ 刀片"),
    (r"8203-E4A|P6520|SMARTCUBE", "P6", "E", 2, "Power 520（8203-E4A）/ Smart Cube POWER6"),
    (r"8204-E8A|P6550", "P6", "E", 4, "Power 550（8204-E8A）四路 POWER6"),
    (r"8234-EMA|P6560|9117-MMA|P6570|9406-MMA", "P6", "M", 4, "Power 560 / 570（9117-MMA）中端 POWER6"),
    (r"9119-FHA|P6590|P6595", "P6", "H", 8, "Power 595（9119-FHA）企业级 POWER6"),
    # POWER5 / PowerPC 970
    (r"JS2[01]", "P5", "B", 2, "BladeCenter JS20 / JS21 双路 PowerPC 970 刀片"),
    (r"9115-505|P5505|7037-A50|P5185|^P185$", "P5", "E", 1, "p5 505 / 185 单路 POWER5 / PPC970"),
    (r"9110-51|9111-520|9131-52A|P551[0A]|P552[0A]|^P510$|^P520$", "P5", "E", 2, "p5 510 / 520（9110 / 9111 / 9131）双路 POWER5"),
    (r"9113-550|9133-55A|P555[0A]|^P550$|^P55A$", "P5", "E", 4, "p5 550（9113-550 / 9133-55A）四路 POWER5"),
    (r"9116-561|9117-570|P556|P5570|^P56[01]$|^P570$", "P5", "M", 4, "p5 560Q / 570 中端 POWER5"),
    (r"9119-59|P559[05]|^P59[05]$|^P575$", "P5", "H", 8, "p5 575 / 590 / 595 企业级 POWER5"),
    (r"I5?550|9406-550", "P5", "E", 2, "System i5 550 POWER5"),
    (r"I5?570|9406-570", "P5", "M", 4, "System i5 570 中端 POWER5"),
    (r"I5?595|9406-595", "P5", "H", 8, "System i5 595 企业级 POWER5"),
    (r"9405-|9406-5|9407-|I5?51[05]|I5?52[05]", "P5", "E", 1, "System i5 515 / 520 / 525 入门 POWER5"),
    # POWER4 及更早
    (r"AS400", "P4", "E", 2, "AS/400（RS64 / POWER 早期），按入门推定"),
    (r"7040|P690|P6[78]0", "P4", "H", 8, "pSeries 670 / 680 / 690 企业级 POWER4 / RS64"),
    (r"7026-6M1|7038|7039|P6[56][05]", "P4", "M", 4, "pSeries 650 / 655 / 660 中端 POWER4 / RS64"),
    (r"7017", "P4", "H", 8, "RS/6000 S 系列（7017）企业级"),
    (r"7015", "P4", "M", 4, "RS/6000 R 系列（7015）中端"),
    (r"70[0-4]\d|7133|724[89]|P6[1-4][05]", "P4", "E", 2, "pSeries 610~640 / RS/6000 入门机型（POWER3 / RS64 / POWER4）"),
)

SPARC_RULES: Tuple[R, ...] = (
    (r"^T8-1", "M8", "E", 1, "SPARC T8-1 单路 SPARC M8"),
    (r"^T8-2", "M8", "E", 2, "SPARC T8-2 双路 SPARC M8"),
    (r"^T8-4", "M8", "M", 4, "SPARC T8-4 四路 SPARC M8"),
    (r"S7-2", "M7", "E", 2, "SPARC S7-2 双路 SPARC S7"),
    (r"^T7-1", "M7", "E", 1, "SPARC T7-1 单路 SPARC M7"),
    (r"^T7-2", "M7", "E", 2, "SPARC T7-2 双路 SPARC M7"),
    (r"^T7-4", "M7", "M", 4, "SPARC T7-4 四路 SPARC M7"),
    (r"M7-(8|16)", "M7", "H", 8, "SPARC M7-8 / M7-16 企业级"),
    (r"M[56]-32", "T5", "H", 8, "SPARC M5-32 / M6-32 企业级（标准配置按 8 路）"),
    (r"^T5-2", "T5", "E", 2, "SPARC T5-2 双路"),
    (r"^T5-4", "T5", "M", 4, "SPARC T5-4 四路"),
    (r"^T4-1", "T4", "E", 1, "SPARC T4-1 单路"),
    (r"^T4-2", "T4", "E", 2, "SPARC T4-2 双路"),
    (r"^T4-4", "T4", "M", 4, "SPARC T4-4 四路"),
    (r"^T3-1", "T3", "E", 1, "SPARC T3-1 单路"),
    (r"^T3-2", "T3", "E", 2, "SPARC T3-2 双路"),
    (r"^T3-4", "T3", "M", 4, "SPARC T3-4 四路"),
    (r"M12-1|M10-1", "S64X", "E", 1, "SPARC M10-1 / M12-1 单路 SPARC64 X / XII"),
    (r"M12-2", "S64X", "E", 2, "SPARC M12-2 / M12-2S 双路 SPARC64 XII"),
    (r"M10-4", "S64X", "M", 4, "SPARC M10-4S 四路 SPARC64 X"),
    (r"M9000", "S64VII", "H", 16, "SPARC Enterprise M9000 企业级 SPARC64 VI / VII（标准配置按 16 路）"),
    (r"M8000", "S64VII", "H", 8, "SPARC Enterprise M8000 企业级"),
    (r"M[45]000", "S64VII", "M", 4, "SPARC Enterprise M4000 / M5000 中端"),
    (r"M3000", "S64VII", "E", 1, "SPARC Enterprise M3000 单路"),
    (r"T6300", "T1", "B", 1, "Sun Blade T6300 单路 UltraSPARC T1 刀片"),
    (r"T6320", "T2", "B", 1, "Sun Blade T6320 单路 UltraSPARC T2 刀片（采集包 5 核实）"),
    (r"T6340", "T2", "B", 2, "Sun Blade T6340 双路 UltraSPARC T2 Plus 刀片（采集包 5 核实）"),
    (r"T5[12]20|NETRAT5220", "T2", "E", 1, "T5120 / T5220 单路 UltraSPARC T2"),
    (r"T5[12]40", "T2", "E", 2, "T5140 / T5240 双路 UltraSPARC T2 Plus"),
    (r"T5440|T5540", "T2", "M", 4, "T5440 四路 UltraSPARC T2 Plus"),
    (r"T[12]000", "T1", "E", 1, "T1000 / T2000 单路 UltraSPARC T1"),
    (r"PRIMEPOWER(900|1500|2500)", "S64V", "H", 8, "PrimePower 900 / 1500 / 2500 企业级 SPARC64 V"),
    (r"PRIMEPOWER(650|850)", "S64V", "M", 4, "PrimePower 650 / 850 中端"),
    (r"PRIMEPOWER", "S64V", "E", 2, "PrimePower 250 / 450 入门"),
    (r"E?6900|E?4900|E?6800", "US3", "H", 8, "Sun Fire E4900 / E6800 / E6900 企业级 UltraSPARC III / IV"),
    (r"V1280|E?2900|NETRA12[89]0", "US3", "M", 8, "Sun Fire V1280 / E2900 / Netra 1280 中端（12 路机箱，标准配置按 8 路）"),
    (r"V8[89]0", "US3", "M", 4, "Sun Fire V880 / V890 中端（标准配置按 4 路）"),
    (r"V4[4-9]\d|NETRA440", "US3", "M", 4, "Sun Fire V440 / V480 / V490 四路"),
    (r"V2[1-8]\dR?|NETRA2[14]0|NETRA20$", "US3", "E", 2, "Sun Fire V210~V280 / Netra 210 / 240 双路 UltraSPARC IIIi"),
    (r"V125|NETRA120", "US3", "E", 1, "Sun Fire V125 / Netra 120 单路 UltraSPARC IIIi"),
    (r"V1[02]0|NETRAX1|NETRAT1", "US2", "E", 1, "Sun Fire V100 / V120 / Netra X1 / T1 单路 UltraSPARC IIi / IIe"),
    (r"ULTRA(TM)?(25|45)$", "US3", "W", 1, "Ultra 25 / 45 工作站（UltraSPARC IIIi）"),
    (r"ULTRA(TM)?(60|80)$", "US2", "W", 2, "Ultra 60 / 80 工作站（UltraSPARC II）"),
    (r"ULTRA(TM)?(5|10)$", "US2", "W", 1, "Ultra 5 / 10 工作站（UltraSPARC IIi）"),
    (r"ULTRA450$|ENTERPRISE(E)?450$|ENTERPRISE420R", "US2", "E", 4, "Ultra / Enterprise 420R / 450 四路 UltraSPARC II"),
    (r"ENTERPRISE10000", "US2", "H", 16, "Enterprise 10000 企业级 UltraSPARC II（标准配置按 16 路）"),
    (r"ENTERPRISE(E)?[56]500", "US2", "H", 8, "Enterprise 5500 / 6500 企业级 UltraSPARC II"),
    (r"ENTERPRISE(E)?[34]500|ULTRA[34]000", "US2", "M", 4, "Enterprise 3000~4500 中端 UltraSPARC II"),
    (r"ENTERPRISE(150|2200|220R|250)", "US2", "E", 2, "Enterprise 150 / 220R / 250 入门 UltraSPARC I / II"),
)

HP_RULES: Tuple[R, ...] = (
    (r"RX2800I6", "IT97", "E", 2, "rx2800 i6 双路 Itanium 9700"),
    (r"BL860C?I6", "IT97", "B", 2, "BL860c i6 双路 Itanium 9700"),
    (r"BL870C?I6", "IT97", "B", 4, "BL870c i6 四路 Itanium 9700（2 个刀片单元）"),
    (r"BL890C?I6", "IT97", "B", 8, "BL890c i6 八路 Itanium 9700（4 个刀片单元）"),
    (r"BL860C?I4", "IT95", "B", 2, "BL860c i4 双路 Itanium 9500"),
    (r"BL870C?I4", "IT95", "B", 4, "BL870c i4 四路 Itanium 9500"),
    (r"BL890C?I4", "IT95", "B", 8, "BL890c i4 八路 Itanium 9500"),
    (r"BL860C?I2", "IT93", "B", 2, "BL860c i2 双路 Itanium 9300"),
    (r"BL870C?I2", "IT93", "B", 4, "BL870c i2 四路 Itanium 9300"),
    (r"BL890C?(I2)?$", "IT93", "B", 8, "BL890c i2 八路 Itanium 9300（BL890c 首代即 i2）"),
    (r"BL860C?$", "IT2", "B", 2, "BL860c 双路 Itanium 2（9000 / 9100）"),
    (r"BL870C?$", "IT2", "B", 4, "BL870c 四路 Itanium 2（9100）"),
    (r"RX2800I4", "IT95", "E", 2, "rx2800 i4 双路 Itanium 9500"),
    (r"RX2800(I2)?$|AM361B|RX2900", "IT93", "E", 2, "rx2800 / rx2800 i2 双路 Itanium 9300（AM361B、rx2900 按同平台推定）"),
    (r"SUPERDOME2|SD2-", "IT93", "H", 8, "Superdome 2 企业级 Itanium 9300 / 9500（标准配置按 8 路）"),
    (r"SX[12]000", "IT2", "H", 16, "Superdome sx1000 / sx2000 企业级 Itanium 2（标准配置按 16 路）"),
    (r"RX(9[68]\d\d)", "IT2", "H", 16, "rx9610 / rx9800 企业级 Itanium 2"),
    (r"RX86[24]0", "IT2", "H", 8, "rx8620 / rx8640 企业级 Itanium 2"),
    (r"RX76[24]0", "IT2", "M", 8, "rx7620 / rx7640 中端 Itanium 2"),
    (r"RX(46|56|66)\d\d", "IT2", "M", 4, "rx4640 / rx5670 / rx6600 四路 Itanium 2"),
    (r"RX(16|26|36)\d\d", "IT2", "E", 2, "rx1620 / rx26x0 / rx3600 双路 Itanium 2"),
    (r"SUPERDOME|V-?CLASS", "PA", "H", 16, "Superdome（PA-8x00）/ V-class 企业级（标准配置按 16 路）"),
    (r"RP8[4]\d\d", "PA", "H", 8, "rp8400 系列企业级 PA-RISC"),
    (r"RP7[4]\d\d", "PA", "M", 8, "rp7400 系列中端 PA-RISC"),
    (r"RP[45][4]\d\d", "PA", "M", 4, "rp4400 / rp5400 系列四路 PA-RISC"),
    (r"RP[23][4]\d\d", "PA", "E", 2, "rp2400 / rp3400 系列双路 PA-RISC"),
)

INSPUR_K1_RULES: Tuple[R, ...] = (
    (r"^K(800|910)$", "IT93", "M", 4, "浪潮天梭 K1（800 / 910）为安腾 9300 平台（型号推定，待核）"),
    (r"^K(930|950)$", "IT93", "H", 8, "浪潮天梭 K1（930 / 950）为安腾 9300 企业级（型号推定，待核）"),
)

ALPHA_RULES: Tuple[R, ...] = (
    (r"XP1000|XP900", "EV6", "W", 1, "Alpha XP900 / XP1000 工作站（21264 / 21264A，采集包 5 核实）"),
    (r"GS1280", "EV7", "H", 16, "AlphaServer GS1280 企业级 EV7"),
    (r"GS(80|160|320)", "EV6", "H", 8, "AlphaServer GS80 / GS160 / GS320 企业级 EV67"),
    (r"GS60", "EV5", "H", 8, "AlphaServer GS60E 企业级 EV56 / EV6"),
    (r"ES(47|80)", "EV7", "M", 4, "AlphaServer ES47 / ES80 中端 EV7"),
    (r"ES45", "EV7", "M", 4, "AlphaServer ES45 四路 EV68"),
    (r"ES40", "EV6", "M", 4, "AlphaServer ES40 四路 EV6 / EV67"),
    (r"DS(15|25)", "EV7", "E", 2, "AlphaServer DS15 / DS25 EV68"),
    (r"DS(10|20)", "EV6", "E", 2, "AlphaServer DS10 / DS20 EV6"),
    (r"8[24]00", "EV5", "H", 8, "AlphaServer 8200 / 8400 企业级 EV5"),
    (r"4[01]00", "EV5", "M", 4, "AlphaServer 4000 / 4100 中端 EV5"),
    (r"1200", "EV5", "E", 2, "AlphaServer 1200 双路 EV5"),
)

X86_PATTERNS = (
    (r"^X\d{4}|^V(20|40)Z$|^V(60|65)X$", "Sun Fire X / V20z / V40z / V60x / V65x 为 x86（AMD Opteron / Intel Xeon）"),
    (r"^ULTRA(TM)?(20|24|27|40)$", "Sun Ultra 20 / 24 / 27 / 40 为 x86 工作站"),
    (r"NETRAX4\d{3}", "Netra X4270 为 x86"),
    (r"SUPERDOME(X|FLEX)", "HPE Superdome X / Flex 为至强 x86 高端机"),
)

FT_GENERATION = {"2600": ("NHM", "E"), "4500": ("NHM", "M"), "2710": ("SNB", "E"), "2800": ("HSW", "E"),
                 "2810": ("HSW", "E"), "2900": ("SKL", "E"), "4900": ("SKL", "M"), "6900": ("SKL", "M")}


def _match(rules, key: str) -> Optional[MiniClass]:
    for pat, gen, level, sockets, why in rules:
        if re.search(pat, key):
            return MiniClass("小型机", GENERATIONS[gen][0], gen, level, sockets, why)
    return None


def classify(manufacturer: str, series: str, model: str) -> MiniClass:
    """按厂商、系列、型号推定小型机属性；推不出时 kind = 未识别。"""
    mfr, ser, key = manufacturer or "", _norm(series), _norm(model)
    if "HMC" in key:
        return MiniClass("HMC", basis="IBM HMC 硬件管理控制台，不是主机")
    for pat, why in X86_PATTERNS:
        if re.search(pat, key):
            return MiniClass("x86", basis=why)
    if "STRATUS" in mfr.upper() or "FTSERVER" in key:
        m = re.search(r"(\d{4})", key)
        if m and m.group(1) in FT_GENERATION:
            gen, level = FT_GENERATION[m.group(1)]
            return MiniClass("小型机", "FT", gen, level, 1 if level == "E" else 2,
                             f"Stratus ftServer {m.group(1)}：每侧 {1 if level == 'E' else 2} 路 x86（采集包 5 核实），双机冗余")
        return MiniClass("未识别", basis="Stratus 型号未收录")
    if re.match(r"^QS2[012]$", key):
        return MiniClass("小型机", "CELL", "CELL", "B", 2, "BladeCenter QS20 / QS21 / QS22 双路 Cell 刀片")
    if "浪潮" in mfr and re.match(r"^K\d{3}$", key):
        hit = _match(INSPUR_K1_RULES, key)
    elif "IBM" in mfr.upper() or "国际商业机器" in mfr or "新云东方" in mfr or "浪潮" in mfr:
        hit = _match(POWER_RULES, key)
    elif "SUN" in mfr.upper() or "甲骨文" in mfr or "富士通" in mfr or "FUJITSU" in mfr.upper():
        hit = _match(SPARC_RULES, key)
    elif "ALPHA" in key or "ALPHA" in ser:
        hit = _match(ALPHA_RULES, key.replace("ALPHA", ""))
    elif "惠普" in mfr or "HP" in mfr.upper():
        hit = _match(HP_RULES, key)
    elif "曙光" in mfr and key in {"EP450-GF", "EP450-GF2"}:
        return MiniClass("小型机", "OPTERON", "OPT8", "M", 4,
                         f"曙光天演 {key}：四路 Opteron 8000。2026-11-23 用户确认按小型机，处理器每颗 13,500")
    else:
        hit = None
    return hit or MiniClass("未识别", basis="型号规则未覆盖，待人工核实")

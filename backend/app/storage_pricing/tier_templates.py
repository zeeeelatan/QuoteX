"""存储模板按产品档位（入门/中端）与后端代数（SAS-2/SAS-3）拆分。

只在型号/系列能可靠映射到「档位 + 代数」时启用；旧模板保留为无法分档型号的兜底。
新参数一律用公式引用既有 P_STO_*，不得改写既有 P_STO_* 数值，也不得用 original_price 反推单价。
种子（ensure_tier_templates）只补齐缺失的参数/部件/模板/BOM，不在每次 API 加载时改挂设备。
设备改挂走 apply_storage_tier_templates_20261127.py（可预览、可重跑）。
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.storage_pricing import (
    StorageDevice,
    StoragePricingBom,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.storage_pricing.layers import LAYER_SPEC
from app.storage_pricing.part_labels import SPEC_ATTRS, SPEC_SPLITS, split_attrs

# (模板, 基础规格件) -> 拆细后的 -S2 规格件
SPLIT_BOM_PN: Dict[Tuple[str, str], str] = {
    (tid, base): new for new, base, _desc, tids in SPEC_SPLITS for tid in tids
}

# ---------------------------------------------------------------------------
# 新参数：全部为公式，不写死数值，不改既有 P_STO_*。
# 溢价系数依据公开硬件代差（主机接口代、托盘 SAS 代、缓存上限）做推算待校准。
# ---------------------------------------------------------------------------
TIER_PARAMS: List[tuple] = [
    (
        "分档代差（推算待校准）",
        "P_STO_CTL_MOD_HYB_E_G2",
        "入门混合控制器（SAS-2 后继，E2700 级）",
        None,
        "=P_STO_CTL_MOD_HYB_E*1.3",
        "推算待校准：E2700 仍用 SAS-2 托盘，但主机侧升至 12Gb SAS/16Gb FC，相对 E2600 入门控制器约 +30%。非官方目录价，禁止用原整机价反推。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_CTL_MOD_HYB_E_S3",
        "入门混合控制器（SAS-3，E2800 级）",
        None,
        "=P_STO_CTL_MOD_HYB_E*1.5",
        "推算待校准：E2800 换 DE460C SAS-3 托盘，主机可达 32Gb FC、系统内存最高 64GB，相对 E2600 入门控制器约 +50%。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_CTL_MOD_HYB_M_S3",
        "中端混合控制器（SAS-3，E5700 级）",
        None,
        "=P_STO_CTL_MOD_HYB_M*1.25",
        "推算待校准：E5700 为中端 SAS-3 控制器（更高缓存上限、32Gb FC / NVMe-oF 主机选项），相对 E5400/E5600 中端模块约 +25%。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_CTL_MOD_AFA_M_S3",
        "中端全闪控制器（SAS-3，EF570 级）",
        None,
        "=P_STO_CTL_MOD_AFA_M*1.25",
        "推算待校准：EF570 相对 EF550/EF560 中端全闪控制器的代数溢价约 +25%。全闪与混合不共用新模板。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_FRM_HYB_E_S3",
        "入门混合控制框（SAS-3 2U）",
        None,
        "=P_STO_FRM_HYB_E*1.1",
        "推算待校准：入门 2U SAS-3 盘框（DE212C/DE224C 一类）相对 SAS-2 2U 框约 +10% 背板/结构代差。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_FRM_HYB_M_S3",
        "中端混合控制框（SAS-3 2U）",
        None,
        "=P_STO_FRM_HYB_M*1.1",
        "推算待校准：中端 2U SAS-3 盘框相对 SAS-2 2U 中端框约 +10%。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_FRM_HYB_MC_S3",
        "中端大容量混合控制框（SAS-3 4U60）",
        None,
        "=P_STO_FRM_HYB_MC*1.1",
        "推算待校准：DE460C 12Gb SAS-3 4U60 托盘相对 DE6600 SAS-2 4U60 约 +10%。E5600 虽可外接 SAS-3 扩展，控制托盘仍按 SAS-2，不用本参数。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_FRM_AFA_M_S3",
        "中端全闪控制框（SAS-3）",
        None,
        "=P_STO_FRM_AFA_M*1.1",
        "推算待校准：EF570 中端全闪 SAS-3 控制框相对 EF550/EF560 约 +10%。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_HIC_FC8",
        "8Gb FC 主机接口卡（当量）",
        None,
        "=P_STO_SFP_FC*2",
        "推算待校准：E2600 级 8Gb FC 主机接口，按 2 只现有 16/32G FC 光模块当量估算（速率更低故当量少于口数）。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_HIC_FC16",
        "16Gb FC 主机接口卡（当量）",
        None,
        "=P_STO_SFP_FC*4",
        "推算待校准：E2700/E5400 级 16Gb FC 主机接口，按 4 只现有 FC 光模块当量估算。",
    ),
    (
        "分档代差（推算待校准）",
        "P_STO_HIC_FC32",
        "32Gb FC 主机接口卡（当量）",
        None,
        "=P_STO_SFP_FC*8",
        "推算待校准：E2800/E5700 级 32Gb FC 主机接口，按 8 只现有 FC 光模块当量估算（速率更高）。",
    ),
]

TIER_PARTS: List[tuple] = [
    ("STO-CTL-MOD-HYB-E-G2", "控制器模块", "入门混合单控制器（SAS-2 后继）", True, "=P_STO_CTL_MOD_HYB_E_G2", "推算待校准", "E2700 级入门后继控制器，公式引用入门控制器×1.3"),
    ("STO-CTL-MOD-HYB-E-S3", "控制器模块", "入门混合单控制器（SAS-3）", True, "=P_STO_CTL_MOD_HYB_E_S3", "推算待校准", "E2800 级入门 SAS-3 控制器，公式引用入门控制器×1.5"),
    ("STO-CTL-MOD-HYB-M-S3", "控制器模块", "中端混合单控制器（SAS-3）", True, "=P_STO_CTL_MOD_HYB_M_S3", "推算待校准", "E5700 级中端 SAS-3 控制器，公式引用中端控制器×1.25"),
    ("STO-CTL-MOD-AFA-M-S3", "控制器模块", "中端全闪单控制器（SAS-3）", True, "=P_STO_CTL_MOD_AFA_M_S3", "推算待校准", "EF570 级中端全闪 SAS-3 控制器，公式引用中端全闪控制器×1.25"),
    ("STO-FRM-HYB-E-S3", "控制框", "入门混合控制框（SAS-3 2U）", True, "=P_STO_FRM_HYB_E_S3", "推算待校准", "入门 2U SAS-3 盘框，公式引用入门混合框×1.1"),
    ("STO-FRM-HYB-M-S3", "控制框", "中端混合控制框（SAS-3 2U）", True, "=P_STO_FRM_HYB_M_S3", "推算待校准", "中端 2U SAS-3 盘框，公式引用中端混合框×1.1"),
    ("STO-FRM-HYB-MC-S3", "控制框", "中端大容量混合控制框（SAS-3 4U60）", True, "=P_STO_FRM_HYB_MC_S3", "推算待校准", "DE460C 一类 SAS-3 4U60 托盘，公式引用大容量框×1.1"),
    ("STO-FRM-AFA-M-S3", "控制框", "中端全闪控制框（SAS-3）", True, "=P_STO_FRM_AFA_M_S3", "推算待校准", "EF570 级 SAS-3 全闪控制框，公式引用中端全闪框×1.1"),
    ("STO-HIC-FC8", "主机接口卡", "8Gb FC 主机接口卡（当量）", True, "=P_STO_HIC_FC8", "推算待校准", "按 2×P_STO_SFP_FC 当量"),
    ("STO-HIC-FC16", "主机接口卡", "16Gb FC 主机接口卡（当量）", True, "=P_STO_HIC_FC16", "推算待校准", "按 4×P_STO_SFP_FC 当量"),
    ("STO-HIC-FC32", "主机接口卡", "32Gb FC 主机接口卡（当量）", True, "=P_STO_HIC_FC32", "推算待校准", "按 8×P_STO_SFP_FC 当量"),
]

# 缓存条数说明：现有最小缓存件是 32GB DIMM。官方 DRAM 低于 32GB 时用 1 条封顶近似，
# 不得据此发明更小颗粒，也不得用原整机价反推缓存单价。
# E2660 官方约 2–4GB（系统）/1–4GB（每控）；E2760 8/16GB；E2860 16/64GB；
# E5460 12/24GB；E5560 早期 24GB；E5660 24/96GB；E5760 32/128GB。
# 中端 SAS-2 三型号共用模板，缓存取 1/2（约 32/64GB）折中，E5660 满配更高缓存可走型号 cache_gb 覆盖。

def _bom(*rows: tuple) -> list:
    return list(rows)


TIER_TEMPLATES: List[tuple] = [
    (
        "T-HYB-E-S2A", "混合阵列", "入门混合双控（SAS-2 初代）",
        "E2600 级：SAS-2 入门框 + 2×入门控制器 + 1 条 32GB 缓存封顶 + 8Gb FC 接口 + 8×2.4T SAS（满配 12 盘）",
        8, 12, "块硬盘",
        _bom(
            ("STO-FRM-HYB-E", 1, 1, False),
            ("STO-CTL-MOD-HYB-E", 2, 2, True),
            ("STO-CACHE-32G", 1, 1, True),
            ("STO-HIC-FC8", 1, 1, False),
            ("STO-HDD-SAS24", 8, 12, True),
        ),
    ),
    (
        "T-HYB-E-S2B", "混合阵列", "入门混合双控（SAS-2 后继）",
        "E2700 级：SAS-2 入门框 + 2×后继入门控制器 + 1 条 32GB 缓存封顶 + 16Gb FC 接口 + 8×2.4T SAS（满配 12 盘）",
        8, 12, "块硬盘",
        _bom(
            ("STO-FRM-HYB-E", 1, 1, False),
            ("STO-CTL-MOD-HYB-E-G2", 2, 2, True),
            ("STO-CACHE-32G", 1, 1, True),
            ("STO-HIC-FC16", 1, 1, False),
            ("STO-HDD-SAS24", 8, 12, True),
        ),
    ),
    (
        "T-HYB-E-S3", "混合阵列", "入门混合双控（SAS-3）",
        "E2800 级：SAS-3 入门框 + 2×入门 SAS-3 控制器 + 1/2 条缓存（约 16/64GB）+ 32Gb FC 接口 + 8×2.4T SAS（满配 12 盘）",
        8, 12, "块硬盘",
        _bom(
            ("STO-FRM-HYB-E-S3", 1, 1, False),
            ("STO-CTL-MOD-HYB-E-S3", 2, 2, True),
            ("STO-CACHE-32G", 1, 2, True),
            ("STO-HIC-FC32", 1, 1, False),
            ("STO-HDD-SAS24", 8, 12, True),
        ),
    ),
    (
        "T-HYB-M-S2", "混合阵列", "中端混合双控（SAS-2）",
        "E5400/E5500/E5600 级：SAS-2 中端框 + 2×中端控制器 + 1/2 条缓存 + 16Gb FC 接口 + 12×2.4T SAS（满配 24 盘）。E5600 控制托盘仍为 SAS-2。",
        12, 24, "块硬盘",
        _bom(
            ("STO-FRM-HYB-M", 1, 1, False),
            ("STO-CTL-MOD-HYB-M", 2, 2, True),
            ("STO-CACHE-32G", 1, 2, True),
            ("STO-HIC-FC16", 1, 1, False),
            ("STO-HDD-SAS24", 12, 24, True),
        ),
    ),
    (
        "T-HYB-M-S3", "混合阵列", "中端混合双控（SAS-3）",
        "E5700 级：SAS-3 中端框 + 2×中端 SAS-3 控制器 + 1/4 条缓存（约 32/128GB）+ 32Gb FC 接口 + 12×2.4T SAS（满配 24 盘）",
        12, 24, "块硬盘",
        _bom(
            ("STO-FRM-HYB-M-S3", 1, 1, False),
            ("STO-CTL-MOD-HYB-M-S3", 2, 2, True),
            ("STO-CACHE-32G", 1, 4, True),
            ("STO-HIC-FC32", 1, 1, False),
            ("STO-HDD-SAS24", 12, 24, True),
        ),
    ),
    (
        "T-HYB-E-CAP-S2A", "混合阵列", "入门大容量混合（SAS-2 初代）",
        "E2660：DE6600 SAS-2 4U60 框 + 2×入门控制器 + 1 条 32GB 缓存封顶 + 8Gb FC 接口 + 24×8T NL-SAS（满配 60 盘）",
        24, 60, "块硬盘",
        _bom(
            ("STO-FRM-HYB-MC", 1, 1, False),
            ("STO-CTL-MOD-HYB-E", 2, 2, True),
            ("STO-CACHE-32G", 1, 1, True),
            ("STO-HIC-FC8", 1, 1, False),
            ("STO-HDD-NLSAS8", 24, 60, True),
        ),
    ),
    (
        "T-HYB-E-CAP-S2B", "混合阵列", "入门大容量混合（SAS-2 后继）",
        "E2760：同一 DE6600 SAS-2 4U60 托盘 + 2×后继入门控制器 + 1 条 32GB 缓存封顶 + 16Gb FC 接口 + 24×8T NL-SAS（满配 60 盘）。不得与 E2660 合并。",
        24, 60, "块硬盘",
        _bom(
            ("STO-FRM-HYB-MC", 1, 1, False),
            ("STO-CTL-MOD-HYB-E-G2", 2, 2, True),
            ("STO-CACHE-32G", 1, 1, True),
            ("STO-HIC-FC16", 1, 1, False),
            ("STO-HDD-NLSAS8", 24, 60, True),
        ),
    ),
    (
        "T-HYB-E-CAP-S3", "混合阵列", "入门大容量混合（SAS-3）",
        "E2860：DE460C SAS-3 4U60 框 + 2×入门 SAS-3 控制器 + 1/2 条缓存 + 32Gb FC 接口 + 24×8T NL-SAS（满配 60 盘）",
        24, 60, "块硬盘",
        _bom(
            ("STO-FRM-HYB-MC-S3", 1, 1, False),
            ("STO-CTL-MOD-HYB-E-S3", 2, 2, True),
            ("STO-CACHE-32G", 1, 2, True),
            ("STO-HIC-FC32", 1, 1, False),
            ("STO-HDD-NLSAS8", 24, 60, True),
        ),
    ),
    (
        "T-HYB-M-CAP-S2", "混合阵列", "中端大容量混合（SAS-2）",
        "E5460/E5560/E5660：DE6600 SAS-2 4U60 框 + 2×中端控制器 + 1/2 条缓存 + 16Gb FC 接口 + 24×8T NL-SAS（满配 60 盘）。E5660 控制托盘仍为 SAS-2。",
        24, 60, "块硬盘",
        _bom(
            ("STO-FRM-HYB-MC", 1, 1, False),
            ("STO-CTL-MOD-HYB-M", 2, 2, True),
            ("STO-CACHE-32G", 1, 2, True),
            ("STO-HIC-FC16", 1, 1, False),
            ("STO-HDD-NLSAS8", 24, 60, True),
        ),
    ),
    (
        "T-HYB-M-CAP-S3", "混合阵列", "中端大容量混合（SAS-3）",
        "E5760：DE460C SAS-3 4U60 框 + 2×中端 SAS-3 控制器 + 1/4 条缓存 + 32Gb FC 接口 + 24×8T NL-SAS（满配 60 盘）",
        24, 60, "块硬盘",
        _bom(
            ("STO-FRM-HYB-MC-S3", 1, 1, False),
            ("STO-CTL-MOD-HYB-M-S3", 2, 2, True),
            ("STO-CACHE-32G", 1, 4, True),
            ("STO-HIC-FC32", 1, 1, False),
            ("STO-HDD-NLSAS8", 24, 60, True),
        ),
    ),
    (
        "T-AFA-M-S2", "全闪阵列", "中端全闪双控（SAS-2）",
        "EF550/EF560：中端全闪框 + 2×中端全闪控制器 + 1/3 条缓存 + 16Gb FC 接口 + 12×3.84T SAS SSD（满配 24 盘）。不与混合模板共用。",
        12, 24, "块SSD",
        _bom(
            ("STO-FRM-AFA-M", 1, 1, False),
            ("STO-CTL-MOD-AFA-M", 2, 2, True),
            ("STO-CACHE-32G", 1, 3, True),
            ("STO-HIC-FC16", 1, 1, False),
            ("STO-SSD-SAS384", 12, 24, True),
        ),
    ),
    (
        "T-AFA-M-S3", "全闪阵列", "中端全闪双控（SAS-3）",
        "EF570：SAS-3 中端全闪框 + 2×中端全闪 SAS-3 控制器 + 1/4 条缓存 + 32Gb FC 接口 + 12×3.84T SAS SSD（满配 24 盘）。不与混合模板共用。",
        12, 24, "块SSD",
        _bom(
            ("STO-FRM-AFA-M-S3", 1, 1, False),
            ("STO-CTL-MOD-AFA-M-S3", 2, 2, True),
            ("STO-CACHE-32G", 1, 4, True),
            ("STO-HIC-FC32", 1, 1, False),
            ("STO-SSD-SAS384", 12, 24, True),
        ),
    ),
]

TIER_TEMPLATE_IDS = tuple(t[0] for t in TIER_TEMPLATES)
TIER_SINGLE_BOX_TEMPLATE_IDS = frozenset(TIER_TEMPLATE_IDS)

# 系列名 E2600 / E5700 等（无盘位后缀）走 12/24 标准模板，避免家族 SKU 上脏的 max_drives=60 被误挂到 4U60。
_SERIES_FAMILY = re.compile(r"^E(?:2[6-8]|5[4-7])00A?$")
_TRAY_60 = re.compile(r"^E(?:2[6-8]|5[4-7])60$")
_MODEL_TOKEN = re.compile(
    r"\b(E2[6-8](?:00|06|12|24|60)A?|E5[4-7](?:00|12|24|60)|EF(?:550|560|570))\b"
)

# token -> (cap_template or None, std_template, reason)
_TOKEN_MAP = {
    "E2600": (None, "T-HYB-E-S2A", "NetApp E2600 入门 SAS-2（初代，DE1600/DE5600/DE6600 代）"),
    "E2612": ("T-HYB-E-CAP-S2A", "T-HYB-E-S2A", "NetApp E2612 入门 SAS-2（初代）"),
    "E2624": ("T-HYB-E-CAP-S2A", "T-HYB-E-S2A", "NetApp E2624 入门 SAS-2（初代）"),
    "E2660": ("T-HYB-E-CAP-S2A", "T-HYB-E-S2A", "NetApp E2660 入门 SAS-2（初代，DE6600 4U60）"),
    "E2700": (None, "T-HYB-E-S2B", "NetApp E2700 入门 SAS-2 后继控制器（托盘仍为 SAS-2，不得并回 E2600）"),
    "E2700A": (None, "T-HYB-E-S2B", "NetApp E2700A 入门 SAS-2 后继控制器"),
    "E2712": ("T-HYB-E-CAP-S2B", "T-HYB-E-S2B", "NetApp E2712 入门 SAS-2 后继"),
    "E2724": ("T-HYB-E-CAP-S2B", "T-HYB-E-S2B", "NetApp E2724 入门 SAS-2 后继"),
    "E2760": ("T-HYB-E-CAP-S2B", "T-HYB-E-S2B", "NetApp E2760 入门 SAS-2 后继（同一 DE6600 托盘，默认 BOM 不同于 E2660）"),
    "E2800": (None, "T-HYB-E-S3", "NetApp E2800 入门 SAS-3（DE212C/DE224C/DE460C 代）"),
    "E2806": (None, "T-HYB-E-S3", "NetApp E2806 入门 SAS-3"),
    "E2812": ("T-HYB-E-CAP-S3", "T-HYB-E-S3", "NetApp E2812 入门 SAS-3"),
    "E2824": ("T-HYB-E-CAP-S3", "T-HYB-E-S3", "NetApp E2824 入门 SAS-3"),
    "E2860": ("T-HYB-E-CAP-S3", "T-HYB-E-S3", "NetApp E2860 入门 SAS-3（DE460C 4U60）"),
    "E5400": (None, "T-HYB-M-S2", "NetApp E5400 中端 SAS-2"),
    "E5412": ("T-HYB-M-CAP-S2", "T-HYB-M-S2", "NetApp E5412 中端 SAS-2"),
    "E5424": ("T-HYB-M-CAP-S2", "T-HYB-M-S2", "NetApp E5424 中端 SAS-2"),
    "E5460": ("T-HYB-M-CAP-S2", "T-HYB-M-S2", "NetApp E5460 中端 SAS-2（DE6600 4U60）"),
    "E5500": (None, "T-HYB-M-S2", "NetApp E5500 中端 SAS-2"),
    "E5512": ("T-HYB-M-CAP-S2", "T-HYB-M-S2", "NetApp E5512 中端 SAS-2"),
    "E5524": ("T-HYB-M-CAP-S2", "T-HYB-M-S2", "NetApp E5524 中端 SAS-2"),
    "E5560": ("T-HYB-M-CAP-S2", "T-HYB-M-S2", "NetApp E5560 中端 SAS-2（DE6600 4U60）"),
    "E5600": (None, "T-HYB-M-S2", "NetApp E5600 中端 SAS-2（控制托盘仍为 SAS-2，可外接 SAS-3 扩展但不改控制托盘代数）"),
    "E5612": ("T-HYB-M-CAP-S2", "T-HYB-M-S2", "NetApp E5612 中端 SAS-2"),
    "E5624": ("T-HYB-M-CAP-S2", "T-HYB-M-S2", "NetApp E5624 中端 SAS-2"),
    "E5660": ("T-HYB-M-CAP-S2", "T-HYB-M-S2", "NetApp E5660 中端 SAS-2（控制托盘仍为 SAS-2）"),
    "E5700": (None, "T-HYB-M-S3", "NetApp E5700 中端 SAS-3"),
    "E5712": ("T-HYB-M-CAP-S3", "T-HYB-M-S3", "NetApp E5712 中端 SAS-3"),
    "E5724": ("T-HYB-M-CAP-S3", "T-HYB-M-S3", "NetApp E5724 中端 SAS-3"),
    "E5760": ("T-HYB-M-CAP-S3", "T-HYB-M-S3", "NetApp E5760 中端 SAS-3（DE460C 4U60）"),
    "EF550": (None, "T-AFA-M-S2", "NetApp EF550 中端全闪 SAS-2（不与混合模板共用）"),
    "EF560": (None, "T-AFA-M-S2", "NetApp EF560 中端全闪 SAS-2（不与混合模板共用）"),
    "EF570": (None, "T-AFA-M-S3", "NetApp EF570 中端全闪 SAS-3（不与混合模板共用）"),
}


def _is_netapp(manufacturer: str) -> bool:
    text = (manufacturer or "").lower()
    return "netapp" in text or "网延" in text


def extract_netapp_e_token(series: str = "", model: str = "") -> Optional[str]:
    """从型号优先、其次系列中取出 E/EF 词形。同一段同时出现 E2600 与 E2660 时取更具体的托盘型号。"""
    texts = [
        (model or "").upper().replace("－", "-").replace("—", "-"),
        (series or "").upper().replace("－", "-").replace("—", "-"),
        re.sub(r"[^A-Z0-9]", "", (model or "").upper()),
    ]
    tokens: list[str] = []
    for text in texts:
        if not text:
            continue
        tokens.extend(_MODEL_TOKEN.findall(text))
    if not tokens:
        return None

    def _score(token: str) -> int:
        if _TRAY_60.match(token):
            return 3
        if re.search(r"(?:06|12|24)$", token):
            return 2
        return 1

    return max(tokens, key=_score)


def classify_netapp_e_series(
    manufacturer: str,
    series: str = "",
    model: str = "",
    max_drives: Optional[float] = None,
) -> Optional[Tuple[str, str]]:
    """能可靠映射则返回 (template_id, reason)，否则 None（交回原分类/原模板）。"""
    if not _is_netapp(manufacturer):
        return None
    token = extract_netapp_e_token(series, model)
    if not token:
        return None
    entry = _TOKEN_MAP.get(token)
    if not entry:
        return None
    cap_tid, std_tid, reason = entry
    if cap_tid and _TRAY_60.match(token):
        return cap_tid, reason
    # 12/24 以及家族名 E2600/E5700 等一律走标准模板（忽略脏的 max_drives）
    return std_tid, reason


def classify_reason_prefix(reason: str) -> str:
    return f"档位/代数分档：{reason}"


def _next_sort(db: Session, model, column) -> int:
    current = db.query(func.max(column)).scalar()
    return int(current or 0) + 1


def ensure_tier_templates(db: Session) -> Dict[str, int]:
    """幂等补齐新参数/部件/模板/BOM。已存在的记录（含既有 P_STO_* 数值与旧模板 BOM）一律不覆盖。"""
    stats = {"params_added": 0, "parts_added": 0, "templates_added": 0, "boms_added": 0}

    present_params = {n for (n,) in db.query(StoragePricingParam.name).all() if n}
    param_order = _next_sort(db, StoragePricingParam, StoragePricingParam.sort_order)
    section_present = {
        s for (s,) in db.query(StoragePricingParam.section).filter(StoragePricingParam.is_section.is_(True)).all() if s
    }
    for section, name, label, value, formula, note in TIER_PARAMS:
        if name in present_params:
            continue
        if section not in section_present:
            db.add(StoragePricingParam(
                sort_order=param_order, is_section=True, label=section, section=section,
            ))
            db.flush()
            param_order += 1
            section_present.add(section)
        db.add(StoragePricingParam(
            sort_order=param_order, is_section=False, section=section,
            name=name, label=label, value=value, formula=formula, note=note,
        ))
        param_order += 1
        present_params.add(name)
        stats["params_added"] += 1

    present_parts = {p for (p,) in db.query(StoragePricingPart.pn).all() if p}
    part_order = _next_sort(db, StoragePricingPart, StoragePricingPart.sort_order)
    for pn, pcls, desc, apply_bc, pform, nature, src in TIER_PARTS:
        if pn in present_parts:
            continue
        db.add(StoragePricingPart(
            sort_order=part_order, pn=pn, part_class=pcls, description=desc,
            apply_brand_coef=apply_bc, price_formula=pform, price_nature=nature, price_source=src,
            layer=LAYER_SPEC, attrs=dict(SPEC_ATTRS.get(pn) or {}),
        ))
        part_order += 1
        present_parts.add(pn)
        stats["parts_added"] += 1

    for new_pn, base_pn, desc, _tpls in SPEC_SPLITS:
        if new_pn in present_parts:
            continue
        db.flush()
        base = db.query(StoragePricingPart).filter(StoragePricingPart.pn == base_pn).first()
        if base is None:
            continue
        db.add(StoragePricingPart(
            sort_order=part_order, pn=new_pn, part_class=base.part_class, description=desc,
            apply_brand_coef=base.apply_brand_coef, price_value=base.price_value,
            price_formula=base.price_formula, price_nature=base.price_nature,
            price_source=f"拆细自 {base_pn}，沿用其单价公式",
            layer=LAYER_SPEC, attrs=split_attrs(new_pn, base_pn),
        ))
        part_order += 1
        present_parts.add(new_pn)
        stats["parts_added"] += 1

    present_tpls = {t for (t,) in db.query(StoragePricingTemplate.template_id).all() if t}
    tpl_order = _next_sort(db, StoragePricingTemplate, StoragePricingTemplate.sort_order)
    existing_bom_tpls = {
        t for (t,) in db.query(StoragePricingBom.template_id).distinct().all() if t
    }
    for tid, fam, name, std_cfg, std_u, full_u, u_lbl, bom_list in TIER_TEMPLATES:
        if tid not in present_tpls:
            db.add(StoragePricingTemplate(
                sort_order=tpl_order, template_id=tid, family=fam, name=name,
                standard_config=std_cfg, std_unit_count=std_u, full_unit_count=full_u,
                unit_label=u_lbl,
                note="由档位/代数分档种子写入；旧模板保留作兜底。自动种子不得用旧默认覆盖本模板。",
            ))
            tpl_order += 1
            present_tpls.add(tid)
            stats["templates_added"] += 1
        if tid in existing_bom_tpls:
            continue
        for bi, (pn, qs, qf, sc) in enumerate(bom_list, start=1):
            if SPLIT_BOM_PN.get((tid, pn)) in present_parts:
                pn = SPLIT_BOM_PN[(tid, pn)]
            db.add(StoragePricingBom(
                sort_order=bi, template_id=tid, pn=pn,
                qty=float(qs), full_qty=float(qf), is_scalable=bool(sc),
            ))
            stats["boms_added"] += 1
        existing_bom_tpls.add(tid)

    if any(stats.values()):
        db.flush()
    return stats


def iter_remap_candidates(devices: Iterable[Any]) -> List[Dict[str, Any]]:
    rows = []
    for d in devices:
        hit = classify_netapp_e_series(
            getattr(d, "manufacturer", "") or "",
            getattr(d, "series", "") or "",
            getattr(d, "model", "") or "",
            getattr(d, "max_drives", None),
        )
        if not hit:
            continue
        tid, reason = hit
        current = (getattr(d, "template_id", None) or "").strip()
        rows.append({
            "device": d,
            "from_template": current,
            "to_template": tid,
            "reason": classify_reason_prefix(reason),
            "changed": current != tid,
        })
    return rows


def apply_device_remaps(db: Session, candidates: List[Dict[str, Any]]) -> int:
    changed = 0
    for row in candidates:
        if not row["changed"]:
            continue
        d = row["device"]
        d.template_id = row["to_template"]
        # 保留原分类依据，追加分档说明，避免冲掉任务 11 核实记录
        basis = (d.classify_basis or "").strip()
        note = row["reason"]
        if note not in basis:
            d.classify_basis = f"{basis}；{note}" if basis else note
        changed += 1
    if changed:
        db.flush()
    return changed

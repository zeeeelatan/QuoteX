#!/usr/bin/env python3
"""存储设备定价模型 v1.0 幂等建表、灌数与 Excel 核对表导出脚本。

用法：
    python backend/scripts/build_storage_pricing_v1_20261126.py           # 默认仅预览（不写库）
    python backend/scripts/build_storage_pricing_v1_20261126.py --apply   # 幂等写入数据库并导出核对表
"""
from __future__ import annotations

import argparse
import os
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import Base, SessionLocal, engine
from app.models.device_spec import DeviceSpecProduct
from app.models.storage_pricing import (
    StorageDevice,
    StoragePricingBom,
    StoragePricingBrand,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.storage_pricing.engine import load_storage_context

SOURCE_XLSX = ROOT / "pilot" / "存储设备-满配.xlsx"
EXPORT_XLSX = ROOT / "pilot" / "存储设备定价模型-v1-20261126.xlsx"
PRICE_DATE = "2026-11-26"

# ---------------------------------------------------------------------------
# 1. 参数表（推算规则）
# ---------------------------------------------------------------------------
from app.pricing_formula import DEFAULT_SYSTEM_PARAMS as SYSTEM_PARAMS

PARAMS = [
    # 通用件单价（对齐主机 v0.5）
    ("通用件单价", "P_STO_CACHE32",    "32GB ECC 缓存条",            2350.0, None, "对齐主机 4X77A08633 (32GB DDR4 RDIMM)"),
    ("通用件单价", "P_STO_HDD_SAS24",  "2.4TB 10K SAS 2.5\"",        2250.0, None, "对齐主机 4XB7A83970 (2.4TB 10K SAS)"),
    ("通用件单价", "P_STO_HDD_NLSAS8", "8TB 7.2K NL-SAS 3.5\"",      2600.0, None, "企业级近线大容量盘（较主机 4T SATA 1650 上浮）"),
    ("通用件单价", "P_STO_HDD_SATA4",  "4TB 7.2K SATA 3.5\"",        1650.0, None, "对齐主机 7XB7A00050，用于桌面/机架 NAS 与安防存储"),
    ("通用件单价", "P_STO_SSD_SAS384", "3.84TB 企业级 SAS SSD",      6500.0, None, "较主机 4XB7A72441 (3.84T SATA SSD 5500) 双端口溢价 ~18%"),
    ("通用件单价", "P_STO_SSD_NVME384","3.84TB 企业级 NVMe SSD",     7500.0, None, "中高端与旗舰全闪阵列标配 NVMe 盘"),
    ("通用件单价", "P_STO_LTO_DRV",    "主流 LTO-7/8/9 驱动器",     45000.0, None, "主流代际市场重置均值"),
    ("通用件单价", "P_STO_TAPE_OLD",   "旧代磁带机(DAT/DDS/LTO2-4)",18000.0, None, "单台旧代磁带机/外置盒重置基准"),
    ("通用件单价", "P_STO_BKP_DISK",   "备份大容量盘组(24TB 裸容包)",25000.0, None, "对齐主机 P_BKP_DISK_PACK"),
    ("通用件单价", "P_STO_BKP_SW",     "备份重删/复制软件许可单元",  30000.0, None, "对齐主机 P_BKP_SW_LIC"),
    ("通用件单价", "P_STO_SFP_FC",     "16G/32G FC 光模块(可选)",    1200.0, None, "标配不含，按口数调价时加配"),
    # 阵列控制框与控制器模块（方案A：显式拆分，控制框 + 2×单控 == 原双控底座价，零回归漂移）
    ("阵列控制框", "P_STO_FRM_HYB_E",     "入门混合控制框(空框)",          15000.0, None, "含机箱、背板、双电源风扇与BBU，不含控制器"),
    ("阵列控制框", "P_STO_FRM_HYB_M",     "中端混合控制框(空框)",          40000.0, None, "标准 2U24/25 中端混合控制框，不含控制器"),
    ("阵列控制框", "P_STO_FRM_HYB_MC",    "中端大容量混合控制框(空框)",    60000.0, None, "4U/5U 大容量混合控制框，不含控制器"),
    ("阵列控制框", "P_STO_FRM_HYB_H",     "高端混合控制框(空框)",         100000.0, None, "高端混合控制框，不含控制器"),
    ("阵列控制框", "P_STO_EFRM_HYB_ENT",  "旗舰混合引擎机框(双控槽位)",   120000.0, None, "每引擎机框容纳2个旗舰混合控制器"),
    ("阵列控制框", "P_STO_FRM_AFA_E",     "入门全闪控制框(空框)",          30000.0, None, "入门全闪控制框，不含控制器"),
    ("阵列控制框", "P_STO_FRM_AFA_M",     "中端全闪控制框(空框)",          60000.0, None, "中端全闪控制框，不含控制器"),
    ("阵列控制框", "P_STO_FRM_AFA_H",     "高端全闪控制框(空框)",         120000.0, None, "高端 NVMe 全闪控制框，不含控制器"),
    ("阵列控制框", "P_STO_EFRM_AFA_ENT",  "旗舰全闪引擎机框(双控槽位)",   190000.0, None, "每引擎机框容纳2个旗舰全闪控制器"),
    ("阵列控制器", "P_STO_CTL_MOD_HYB_E",   "入门混合单控制器模块",        20000.0, None, "单控模块（双控=2×20,000 + 15,000空框 = 55,000）"),
    ("阵列控制器", "P_STO_CTL_MOD_HYB_M",   "中端混合单控制器模块",        60000.0, None, "单控模块（双控=2×60,000 + 40,000空框 = 160,000）"),
    ("阵列控制器", "P_STO_CTL_MOD_HYB_H",   "高端混合单控制器模块",       130000.0, None, "单控模块（双控=2×130,000 + 100,000空框 = 360,000）"),
    ("阵列控制器", "P_STO_CTL_MOD_HYB_ENT", "旗舰混合单控制器模块",       180000.0, None, "旗舰单控（单引擎=120,000机框 + 2×180,000 = 480,000）"),
    ("阵列控制器", "P_STO_CTL_MOD_AFA_E",   "入门全闪单控制器模块",        45000.0, None, "单控模块（双控=2×45,000 + 30,000空框 = 120,000）"),
    ("阵列控制器", "P_STO_CTL_MOD_AFA_M",   "中端全闪单控制器模块",        80000.0, None, "单控模块（双控=2×80,000 + 60,000空框 = 220,000）"),
    ("阵列控制器", "P_STO_CTL_MOD_AFA_H",   "高端全闪单控制器模块",       150000.0, None, "单控模块（双控=2×150,000 + 120,000空框 = 420,000）"),
    ("阵列控制器", "P_STO_CTL_MOD_AFA_ENT", "旗舰全闪单控制器模块",       280000.0, None, "旗舰单控（单引擎=190,000机框 + 2×280,000 = 750,000）"),
    ("软件许可", "P_STO_SW_HIGH",     "高端存储软件许可包",         80000.0, None, "快照/复制/精简配置/多路径许可"),
    ("软件许可", "P_STO_SW_ENT",      "旗舰多控存储软件许可包",    180000.0, None, "旗舰级双活/容灾/重删压缩许可"),
    ("软件许可", "P_STO_SW_AFA_ENT",  "旗舰全闪软件许可包",        350000.0, None, "旗舰全闪高级特性软件许可"),
    # 分布式存储
    ("分布式存储", "P_STO_SDS_NODE",  "分布式存储单节点硬件底座",   65000.0, None, "2U/4U x86 存储节点底座（不含数据盘与许可）"),
    ("分布式存储", "P_STO_SDS_LIC",   "分布式存储单节点软件许可",   35000.0, None, "单节点分布式软件许可"),
    ("分布式存储", "P_STO_SDS_SW",    "分布式集群 25G/100G 交换机", 40000.0, None, "集群内部互联交换机单台"),
    # SAN / IB 交换机
    ("SAN交换机", "P_STO_FC16",       "8/16口 FC 交换机主机",       45000.0, None, "不含光模块"),
    ("SAN交换机", "P_STO_FC24",       "24/32口 FC 交换机主机",      75000.0, None, "不含光模块"),
    ("SAN交换机", "P_STO_FC48",       "48/64口 FC 交换机主机",     145000.0, None, "不含光模块"),
    ("SAN交换机", "P_STO_FCDIR_M",    "4槽中型 FC 导向器机框套装", 420000.0, None, "含机框、双主控、2块48口线卡"),
    ("SAN交换机", "P_STO_FCDIR_H",    "8槽大型 FC 导向器机框套装", 850000.0, None, "含机框、双主控、4块48口线卡"),
    ("SAN交换机", "P_STO_FC_BRIDGE",  "FC 光纤协议桥接器",          60000.0, None, "ATTO 等 FC-SAS 桥接器"),
    ("SAN交换机", "P_STO_IB_LEAF",    "36/40口 IB 叶交换机",       155000.0, None, "FDR/EDR/HDR IB 叶交换机"),
    ("SAN交换机", "P_STO_IB_DIR",     "IB 核心导向器机框",        1500000.0, None, "多槽 IB 核心机箱整台"),
    # 扩展柜 / 盘框
    ("扩展柜", "P_STO_JBOD12",        "2U12 盘位扩展空柜",          22000.0, None, "双扩展器空柜，不含盘"),
    ("扩展柜", "P_STO_JBOD24",        "2U24 盘位扩展空柜",          28000.0, None, "双扩展器空柜，不含盘"),
    ("扩展柜", "P_STO_JBOD4U24",      "4U24 3.5\" 扩展空柜",        38000.0, None, "4U24 空柜，不含盘"),
    ("扩展柜", "P_STO_JBOD60",        "4U60/92 高密扩展空柜",       68000.0, None, "高密空柜，不含盘"),
    ("扩展柜", "P_STO_JBOD_ENT",      "高端/全闪专用盘框(空框)",    55000.0, None, "NVMe/旗舰阵列专用扩展盘框"),
    # 磁带库与备份一体机
    ("磁带与备份", "P_STO_LIB_S",     "小型磁带库库体(24-48槽)",    28000.0, None, "不含驱动器"),
    ("磁带与备份", "P_STO_LIB_M",     "中型磁带库库体(80-200槽)",   65000.0, None, "不含驱动器"),
    ("磁带与备份", "P_STO_LIB_L",     "大型企业磁带库库体",        260000.0, None, "含主柜与机械手，不含驱动器"),
    ("磁带与备份", "P_STO_LIB_SW",    "大型带库管理/分区许可",     180000.0, None, "大型带库高级管理软件许可"),
    ("磁带与备份", "P_STO_BKP_HD_S",  "备份一体机标准机头",         40000.0, None, "对齐主机 P_BKP_HEAD_STD"),
    ("磁带与备份", "P_STO_BKP_HD_H",  "备份一体机高端双控机头",    120000.0, None, "对齐主机 P_BKP_HEAD_HIGH"),
    ("磁带与备份", "P_STO_BKP_SHELF", "备份一体机外接扩展柜(含盘)",150000.0, None, "对齐主机 P_BKP_EXP_SHELF"),
    ("磁带与备份", "P_STO_VTL_MF_HD", "大型机 VTL 高端集群引擎",   650000.0, None, "IBM TS7700/TS7680 等大型机 VTL 引擎单元"),
    # NAS / 视频 / 网关 / 光盘
    ("其他存储", "P_STO_NAS_DT2",     "2盘位桌面 NAS 空机",          2800.0, None, "桌面 NAS 空机箱"),
    ("其他存储", "P_STO_NAS_DT4",     "4盘位桌面 NAS 空机",          4500.0, None, "桌面 NAS 空机箱"),
    ("其他存储", "P_STO_NAS_DT8",     "8盘位桌面/塔式 NAS 空机",    11000.0, None, "8~12盘桌面/塔式 NAS 空机箱"),
    ("其他存储", "P_STO_NAS_RACK",    "企业级机架 NAS 空机",        28000.0, None, "2U/3U/4U 机架 NAS 空机箱"),
    ("其他存储", "P_STO_NVR_BASE",    "安防/视频监控存储机箱",      22000.0, None, "16/24/36/48 盘视频存储主机空箱"),
    ("其他存储", "P_STO_GW_BASE",     "存储虚拟化网关双节点底座",  280000.0, None, "IBM SVC / Dell VPLEX / 华为 VIS 节点对"),
    ("其他存储", "P_STO_GW_LIC",      "存储虚拟化软件许可",        120000.0, None, "异构虚拟化/双活许可"),
    ("其他存储", "P_STO_OPT_LIB",     "蓝光/光盘存储库标准单元",   190000.0, None, "索尼 ODA 等标准蓝光库"),
    ("其他存储", "P_STO_OPT_ENT",     "大型企业级蓝光光盘库",      750000.0, None, "华录 DA-BH7010/8010 等大型蓝光柜"),
]

# ---------------------------------------------------------------------------
# 2. 部件库（pn, part_class, description, apply_brand_coef, price_formula, nature, source）
# ---------------------------------------------------------------------------
PARTS = [
    # 通用件（apply_brand_coef=False）
    ("STO-CACHE-32G",    "缓存",     "32GB ECC 存储缓存条",               False, "=P_STO_CACHE32",     "对齐主机v0.5", "复用 server_pricing_part 4X77A08633"),
    ("STO-HDD-SAS24",    "硬盘",     "2.4TB 10K SAS 2.5\" 企业盘",        False, "=P_STO_HDD_SAS24",   "对齐主机v0.5", "复用 server_pricing_part 4XB7A83970"),
    ("STO-HDD-NLSAS8",   "硬盘",     "8TB 7.2K NL-SAS 3.5\" 容量盘",      False, "=P_STO_HDD_NLSAS8",  "行业基准",     "参考主机 4T SATA 与企业 NL-SAS 价差"),
    ("STO-HDD-SATA4",    "硬盘",     "4TB 7.2K SATA 3.5\" 硬盘",          False, "=P_STO_HDD_SATA4",   "对齐主机v0.5", "复用 server_pricing_part 7XB7A00050"),
    ("STO-SSD-SAS384",   "硬盘",     "3.84TB 企业级 SAS SSD",             False, "=P_STO_SSD_SAS384",  "行业基准",     "较主机 3.84T SATA SSD 5500 上浮双端口溢价"),
    ("STO-SSD-NVME384",  "硬盘",     "3.84TB 企业级 NVMe SSD",            False, "=P_STO_SSD_NVME384", "行业基准",     "企业级 NVMe SSD 主流市场价"),
    ("STO-LTO-DRV",      "磁带驱动", "主流 LTO-7/8/9 磁带驱动器",         False, "=P_STO_LTO_DRV",     "行业基准",     "主流代际驱动器市场重置价"),
    ("STO-TAPE-OLD",     "磁带驱动", "旧代磁带机(DAT/DDS/LTO2-4)",        False, "=P_STO_TAPE_OLD",    "行业基准",     "旧代单台磁带机重置价"),
    ("STO-BKP-DISK",     "备份组件", "备份一体机大容量硬盘组(24TB 裸容)", False, "=P_STO_BKP_DISK",    "对齐主机v0.5", "复用 BKP-DISK-PACK"),
    ("STO-BKP-SW",       "软件许可", "备份重删/防勒索软件许可单元",       False, "=P_STO_BKP_SW",      "对齐主机v0.5", "复用 BKP-SW-LIC"),
    ("STO-SFP-FC",       "光模块",   "16G/32G FC 光模块(可选件)",         False, "=P_STO_SFP_FC",      "行业基准",     "单只 FC SFP+ 光模块"),
    ("STO-SW-HIGH",      "软件许可", "高端存储软件许可包",                False, "=P_STO_SW_HIGH",     "推算待校准",   "快照/复制/多路径许可包"),
    ("STO-SW-ENT",       "软件许可", "旗舰多控存储软件许可包",            False, "=P_STO_SW_ENT",      "推算待校准",   "旗舰双活/容灾许可包"),
    ("STO-SW-AFA-ENT",   "软件许可", "旗舰全闪高级特性软件许可包",        False, "=P_STO_SW_AFA_ENT",  "推算待校准",   "旗舰全闪重删压缩双活许可"),
    ("STO-SDS-LIC",      "软件许可", "分布式存储单节点软件许可",          False, "=P_STO_SDS_LIC",     "推算待校准",   "按节点计费软件许可"),
    ("STO-SDS-SW",       "集群交换", "分布式集群 25G/100G 交换机",        False, "=P_STO_SDS_SW",      "对齐主机v0.5", "复用 P_RACK_SW_TOR"),
    ("STO-LIB-SW",       "软件许可", "大型磁带库管理与逻辑分区许可",      False, "=P_STO_LIB_SW",      "推算待校准",   "大型带库管理软件许可"),
    ("STO-GW-LIC",       "软件许可", "存储虚拟化网关软件许可",            False, "=P_STO_GW_LIC",      "推算待校准",   "异构存储虚拟化许可"),
    # 核心底座类（apply_brand_coef=True）— 方案A：控制框/引擎机框 + 控制器模块显式拆分
    ("STO-FRM-HYB-E",       "控制框",     "入门混合控制框(空框)",              True, "=P_STO_FRM_HYB_E",       "行业基准",   "含机箱背板双电源BBU(不含控制器)"),
    ("STO-FRM-HYB-M",       "控制框",     "中端混合控制框(空框)",              True, "=P_STO_FRM_HYB_M",       "行业基准",   "2U24/25中端控制框(不含控制器)"),
    ("STO-FRM-HYB-MC",      "控制框",     "中端大容量混合控制框(空框)",        True, "=P_STO_FRM_HYB_MC",      "行业基准",   "4U/5U大容量控制框(不含控制器)"),
    ("STO-FRM-HYB-H",       "控制框",     "高端混合控制框(空框)",              True, "=P_STO_FRM_HYB_H",       "行业基准",   "高端混合控制框(不含控制器)"),
    ("STO-EFRM-HYB-ENT",    "引擎机框",   "旗舰混合引擎机框(每框2控槽位)",     True, "=P_STO_EFRM_HYB_ENT",    "推算待校准", "随控制器数自动联动 ceil(控数/2)"),
    ("STO-FRM-AFA-E",       "控制框",     "入门全闪控制框(空框)",              True, "=P_STO_FRM_AFA_E",       "行业基准",   "入门全闪控制框(不含控制器)"),
    ("STO-FRM-AFA-M",       "控制框",     "中端全闪控制框(空框)",              True, "=P_STO_FRM_AFA_M",       "行业基准",   "中端全闪控制框(不含控制器)"),
    ("STO-FRM-AFA-H",       "控制框",     "高端全闪控制框(空框)",              True, "=P_STO_FRM_AFA_H",       "行业基准",   "高端NVMe控制框(不含控制器)"),
    ("STO-EFRM-AFA-ENT",    "引擎机框",   "旗舰全闪引擎机框(每框2控槽位)",     True, "=P_STO_EFRM_AFA_ENT",    "推算待校准", "随控制器数自动联动 ceil(控数/2)"),
    ("STO-CTL-MOD-HYB-E",   "控制器模块", "入门混合单控制器模块",              True, "=P_STO_CTL_MOD_HYB_E",   "行业基准",   "单控模块(可调1/2控)"),
    ("STO-CTL-MOD-HYB-M",   "控制器模块", "中端混合单控制器模块",              True, "=P_STO_CTL_MOD_HYB_M",   "行业基准",   "单控模块(可调1/2/4控)"),
    ("STO-CTL-MOD-HYB-H",   "控制器模块", "高端混合单控制器模块",              True, "=P_STO_CTL_MOD_HYB_H",   "行业基准",   "单控模块(可调2/4/8控)"),
    ("STO-CTL-MOD-HYB-ENT", "控制器模块", "旗舰混合单控制器模块",              True, "=P_STO_CTL_MOD_HYB_ENT", "推算待校准", "旗舰单控(可调2/4/8/16控)"),
    ("STO-CTL-MOD-AFA-E",   "控制器模块", "入门全闪单控制器模块",              True, "=P_STO_CTL_MOD_AFA_E",   "行业基准",   "单控模块(可调1/2控)"),
    ("STO-CTL-MOD-AFA-M",   "控制器模块", "中端全闪单控制器模块",              True, "=P_STO_CTL_MOD_AFA_M",   "行业基准",   "单控模块(可调2/4/8控)"),
    ("STO-CTL-MOD-AFA-H",   "控制器模块", "高端全闪单控制器模块",              True, "=P_STO_CTL_MOD_AFA_H",   "行业基准",   "单控模块(可调2/4/8控)"),
    ("STO-CTL-MOD-AFA-ENT", "控制器模块", "旗舰全闪单控制器模块",              True, "=P_STO_CTL_MOD_AFA_ENT", "推算待校准", "旗舰单控(可调2/4/8/16/32控)"),
    ("STO-SDS-NODE",     "分布式底座", "分布式存储单节点硬件底座",        True, "=P_STO_SDS_NODE",     "行业基准",   "2U/4U x86 存储节点底座"),
    ("STO-FC-16",        "SAN交换机",  "8/16口 FC 交换机主机",            True, "=P_STO_FC16",         "行业基准",   "不含光模块"),
    ("STO-FC-24",        "SAN交换机",  "24/32口 FC 交换机主机",           True, "=P_STO_FC24",         "行业基准",   "不含光模块"),
    ("STO-FC-48",        "SAN交换机",  "48/64口 FC 交换机主机",           True, "=P_STO_FC48",         "行业基准",   "不含光模块"),
    ("STO-FC-DIR-M",     "SAN交换机",  "4槽中型 FC 导向器机框套装",       True, "=P_STO_FCDIR_M",      "行业基准",   "含双主控+2线卡"),
    ("STO-FC-DIR-H",     "SAN交换机",  "8槽大型 FC 导向器机框套装",       True, "=P_STO_FCDIR_H",      "行业基准",   "含双主控+4线卡"),
    ("STO-FC-BRIDGE",    "SAN交换机",  "FC 光纤协议桥接器",               True, "=P_STO_FC_BRIDGE",    "行业基准",   "协议桥接主机"),
    ("STO-IB-LEAF",      "IB交换机",   "36/40口 IB 叶交换机",             True, "=P_STO_IB_LEAF",      "行业基准",   "IB 叶交换机主机"),
    ("STO-IB-DIR",       "IB交换机",   "IB 核心导向器机框",               True, "=P_STO_IB_DIR",       "行业基准",   "IB 核心机箱整台"),
    ("STO-JBOD-12",      "扩展柜底座", "2U12 盘位扩展空柜",               True, "=P_STO_JBOD12",       "行业基准",   "空柜不含盘"),
    ("STO-JBOD-24",      "扩展柜底座", "2U24 盘位扩展空柜",               True, "=P_STO_JBOD24",       "行业基准",   "空柜不含盘"),
    ("STO-JBOD-4U24",    "扩展柜底座", "4U24 3.5\" 扩展空柜",             True, "=P_STO_JBOD4U24",     "行业基准",   "空柜不含盘"),
    ("STO-JBOD-60",      "扩展柜底座", "4U60/92 高密扩展空柜",            True, "=P_STO_JBOD60",       "行业基准",   "空柜不含盘"),
    ("STO-JBOD-ENT",     "扩展柜底座", "高端/全闪专用盘框(空框)",         True, "=P_STO_JBOD_ENT",     "行业基准",   "空框不含盘"),
    ("STO-LIB-S",        "磁带库体",   "小型磁带库库体(24-48槽)",         True, "=P_STO_LIB_S",        "行业基准",   "不含驱动器"),
    ("STO-LIB-M",        "磁带库体",   "中型磁带库库体(80-200槽)",        True, "=P_STO_LIB_M",        "行业基准",   "不含驱动器"),
    ("STO-LIB-L",        "磁带库体",   "大型企业磁带库库体",              True, "=P_STO_LIB_L",        "行业基准",   "不含驱动器"),
    ("STO-BKP-HEAD-S",   "备份底座",   "备份一体机标准控制机头",          True, "=P_STO_BKP_HD_S",     "对齐主机v0.5", "复用 BKP-HEAD-STD"),
    ("STO-BKP-HEAD-H",   "备份底座",   "备份一体机高端双控机头",          True, "=P_STO_BKP_HD_H",     "对齐主机v0.5", "复用 BKP-HEAD-HIGH"),
    ("STO-BKP-SHELF",    "备份底座",   "备份一体机外接扩展柜(含盘)",      True, "=P_STO_BKP_SHELF",    "对齐主机v0.5", "复用 BKP-EXP-SHELF"),
    ("STO-VTL-MF-HEAD",  "备份底座",   "大型机 VTL 旗舰集群引擎",         True, "=P_STO_VTL_MF_HD",    "推算待校准", "IBM TS7700/TS7680 等大型机 VTL 引擎"),
    ("STO-NAS-DT2",      "NAS机箱",    "2盘位桌面 NAS 空机",              True, "=P_STO_NAS_DT2",      "行业基准",   "桌面 NAS 空机"),
    ("STO-NAS-DT4",      "NAS机箱",    "4盘位桌面 NAS 空机",              True, "=P_STO_NAS_DT4",      "行业基准",   "桌面 NAS 空机"),
    ("STO-NAS-DT8",      "NAS机箱",    "8盘位桌面/塔式 NAS 空机",         True, "=P_STO_NAS_DT8",      "行业基准",   "桌面/塔式 NAS 空机"),
    ("STO-NAS-RACK",     "NAS机箱",    "企业级机架 NAS 空机",             True, "=P_STO_NAS_RACK",     "行业基准",   "机架 NAS 空机"),
    ("STO-NVR-BASE",     "视频存储",   "安防/视频监控存储机箱",           True, "=P_STO_NVR_BASE",     "行业基准",   "视频存储主机空箱"),
    ("STO-GW-BASE",      "存储网关",   "存储虚拟化网关双节点底座",        True, "=P_STO_GW_BASE",      "行业基准",   "虚拟化网关节点对"),
    ("STO-OPT-LIB",      "光盘存储",   "蓝光/光盘存储库标准单元",         True, "=P_STO_OPT_LIB",      "行业基准",   "蓝光存储库"),
    ("STO-OPT-ENT",      "光盘存储",   "大型企业级蓝光光盘库",            True, "=P_STO_OPT_ENT",      "行业基准",   "大型蓝光柜"),
]

# ---------------------------------------------------------------------------
# 3. 标准配置模板 + BOM（含档位/代数拆分模板）（每条 BOM: (pn, std_qty, full_qty, is_scalable)）
# ---------------------------------------------------------------------------
TEMPLATES_DEF = [
    # 1. 混合阵列 (5) — 方案A：控制框/引擎机框 + 可伸缩控制器模块
    ("T-HYB-E", "混合阵列", "入门混合双控", "入门控制框 + 2×控制器 + 64GB缓存 + 8×2.4T SAS（满配12盘）", 8, 12, "块硬盘", [
        ("STO-FRM-HYB-E", 1, 1, False), ("STO-CTL-MOD-HYB-E", 2, 2, True),
        ("STO-CACHE-32G", 2, 4, True), ("STO-HDD-SAS24", 8, 12, True),
    ]),
    ("T-HYB-M", "混合阵列", "中端混合双控", "中端控制框 + 2×控制器 + 128GB缓存 + 12×2.4T SAS（满配24盘）", 12, 24, "块硬盘", [
        ("STO-FRM-HYB-M", 1, 1, False), ("STO-CTL-MOD-HYB-M", 2, 2, True),
        ("STO-CACHE-32G", 4, 8, True), ("STO-HDD-SAS24", 12, 24, True),
    ]),
    ("T-HYB-M-CAP", "混合阵列", "中端大容量混合双控", "大容量控制框 + 2×控制器 + 128GB缓存 + 24×8T NL-SAS（满配60盘）", 24, 60, "块硬盘", [
        ("STO-FRM-HYB-MC", 1, 1, False), ("STO-CTL-MOD-HYB-M", 2, 2, True),
        ("STO-CACHE-32G", 4, 8, True), ("STO-HDD-NLSAS8", 24, 60, True),
    ]),
    ("T-HYB-H", "混合阵列", "高端混合双控", "高端控制框 + 2×控制器 + 256GB缓存 + 24×2.4T SAS（满配48盘）", 24, 48, "块硬盘", [
        ("STO-FRM-HYB-H", 1, 1, False), ("STO-CTL-MOD-HYB-H", 2, 2, True),
        ("STO-CACHE-32G", 8, 16, True), ("STO-HDD-SAS24", 24, 48, True),
    ]),
    ("T-HYB-ENT", "混合阵列", "旗舰多控混合阵列", "2引擎机框 + 4×控制器 + 512GB缓存 + 2扩展盘框 + 48×2.4T SAS + 旗舰许可", 48, 96, "块硬盘", [
        ("STO-EFRM-HYB-ENT", 2, 2, True), ("STO-CTL-MOD-HYB-ENT", 4, 4, True),
        ("STO-CACHE-32G", 16, 32, True), ("STO-JBOD-ENT", 2, 4, True),
        ("STO-HDD-SAS24", 48, 96, True), ("STO-SW-ENT", 1, 1, False),
    ]),
    # 2. 全闪阵列 (5) — 方案A：控制框/引擎机框 + 可伸缩控制器模块
    ("T-AFA-E", "全闪阵列", "入门全闪双控", "入门全闪控制框 + 2×控制器 + 128GB缓存 + 8×3.84T SAS SSD（满配12盘）", 8, 12, "块SSD", [
        ("STO-FRM-AFA-E", 1, 1, False), ("STO-CTL-MOD-AFA-E", 2, 2, True),
        ("STO-CACHE-32G", 4, 8, True), ("STO-SSD-SAS384", 8, 12, True),
    ]),
    ("T-AFA-M", "全闪阵列", "中端全闪双控", "中端全闪控制框 + 2×控制器 + 256GB缓存 + 12×3.84T SAS SSD（满配24盘）", 12, 24, "块SSD", [
        ("STO-FRM-AFA-M", 1, 1, False), ("STO-CTL-MOD-AFA-M", 2, 2, True),
        ("STO-CACHE-32G", 8, 16, True), ("STO-SSD-SAS384", 12, 24, True),
    ]),
    ("T-AFA-H", "全闪阵列", "高端全闪双控", "高端全闪控制框 + 2×控制器 + 512GB缓存 + 24×3.84T NVMe SSD + 高端许可", 24, 48, "块NVMe", [
        ("STO-FRM-AFA-H", 1, 1, False), ("STO-CTL-MOD-AFA-H", 2, 2, True),
        ("STO-CACHE-32G", 16, 32, True), ("STO-SSD-NVME384", 24, 48, True),
        ("STO-SW-HIGH", 1, 1, False),
    ]),
    ("T-AFA-ENT", "全闪阵列", "旗舰多控全闪阵列", "2引擎机框 + 4×控制器 + 1TB缓存 + 2 NVMe盘框 + 48×3.84T NVMe + 旗舰许可", 48, 96, "块NVMe", [
        ("STO-EFRM-AFA-ENT", 2, 2, True), ("STO-CTL-MOD-AFA-ENT", 4, 4, True),
        ("STO-CACHE-32G", 32, 64, True), ("STO-JBOD-ENT", 2, 4, True),
        ("STO-SSD-NVME384", 48, 96, True), ("STO-SW-AFA-ENT", 1, 1, False),
    ]),
    ("T-AFA-ULTRA", "全闪阵列", "超旗舰四引擎全闪", "4引擎机框 + 8×控制器 + 2TB缓存 + 4 NVMe盘框 + 96×3.84T NVMe + 双套旗舰许可", 96, 192, "块NVMe", [
        ("STO-EFRM-AFA-ENT", 4, 4, True), ("STO-CTL-MOD-AFA-ENT", 8, 8, True),
        ("STO-CACHE-32G", 64, 128, True), ("STO-JBOD-ENT", 4, 8, True),
        ("STO-SSD-NVME384", 96, 192, True), ("STO-SW-AFA-ENT", 2, 2, False),
    ]),
    # 3. 分布式存储 (3)
    ("T-SDS-NODE", "分布式存储", "分布式单节点", "1节点底座 + 12×8T NL-SAS + 2×3.84T SSD缓存 + 1节点许可（满配24盘）", 12, 24, "块硬盘", [
        ("STO-SDS-NODE", 1, 1, False), ("STO-HDD-NLSAS8", 12, 24, True), ("STO-SSD-SAS384", 2, 4, True),
        ("STO-SDS-LIC", 1, 1, False),
    ]),
    ("T-SDS-CLU3", "分布式存储", "分布式起步集群(3节点)", "3节点硬件 + 36×8T NL-SAS + 6×SSD + 3节点许可 + 1台集群交换", 3, 6, "节点", [
        ("STO-SDS-NODE", 3, 6, True), ("STO-HDD-NLSAS8", 36, 72, True), ("STO-SSD-SAS384", 6, 12, True),
        ("STO-SDS-LIC", 3, 6, True), ("STO-SDS-SW", 1, 2, True),
    ]),
    ("T-SDS-CLU-ENT", "分布式存储", "分布式大型集群(8节点)", "8节点硬件 + 96×8T NL-SAS + 16×SSD + 8节点许可 + 2台集群交换", 8, 16, "节点", [
        ("STO-SDS-NODE", 8, 16, True), ("STO-HDD-NLSAS8", 96, 192, True), ("STO-SSD-SAS384", 16, 32, True),
        ("STO-SDS-LIC", 8, 16, True), ("STO-SDS-SW", 2, 4, True),
    ]),
    # 4. SAN / IB 交换机 (8)
    ("T-FC-16", "SAN交换机", "8/16口FC交换机", "16口 FC 交换机主机（标配不含光模块，满配+16光模块）", 16, 16, "端口", [
        ("STO-FC-16", 1, 1, False), ("STO-SFP-FC", 0, 16, True),
    ]),
    ("T-FC-24", "SAN交换机", "24/32口FC交换机", "24/32口 FC 交换机主机（标配不含光模块，满配+24光模块）", 24, 24, "端口", [
        ("STO-FC-24", 1, 1, False), ("STO-SFP-FC", 0, 24, True),
    ]),
    ("T-FC-48", "SAN交换机", "48/64口FC交换机", "48/64口 FC 交换机主机（标配不含光模块，满配+48光模块）", 48, 48, "端口", [
        ("STO-FC-48", 1, 1, False), ("STO-SFP-FC", 0, 48, True),
    ]),
    ("T-FC-DIR-M", "SAN交换机", "中型FC导向器(4槽)", "4槽机框 + 双主控 + 2×48口线卡（不含光模块）", 96, 192, "端口", [
        ("STO-FC-DIR-M", 1, 1, False), ("STO-SFP-FC", 0, 96, True),
    ]),
    ("T-FC-DIR-H", "SAN交换机", "大型FC导向器(8槽)", "8槽机框 + 双主控 + 4×48口线卡（不含光模块）", 192, 384, "端口", [
        ("STO-FC-DIR-H", 1, 1, False), ("STO-SFP-FC", 0, 192, True),
    ]),
    ("T-FC-BRIDGE", "SAN交换机", "FC光纤桥接器", "FC-SAS 协议桥接器整台", 1, 1, "台", [
        ("STO-FC-BRIDGE", 1, 1, False),
    ]),
    ("T-IB-LEAF", "IB交换机", "IB叶交换机", "36/40口 IB 叶交换机整台（不含光模块）", 40, 40, "端口", [
        ("STO-IB-LEAF", 1, 1, False),
    ]),
    ("T-IB-DIR", "IB交换机", "IB核心导向器", "多槽 IB 核心机箱整台（不含光模块）", 1, 1, "台", [
        ("STO-IB-DIR", 1, 1, False),
    ]),
    # 5. 存储扩展柜 — 用户确认：标准半配盘 (5)
    ("T-JBOD-12", "存储扩展柜", "2U12盘扩展柜", "2U12 空柜 + 标准半配 6×8T NL-SAS（满配12盘）", 6, 12, "块硬盘", [
        ("STO-JBOD-12", 1, 1, False), ("STO-HDD-NLSAS8", 6, 12, True),
    ]),
    ("T-JBOD-24", "存储扩展柜", "2U24盘扩展柜", "2U24 空柜 + 标准半配 12×2.4T SAS（满配24盘）", 12, 24, "块硬盘", [
        ("STO-JBOD-24", 1, 1, False), ("STO-HDD-SAS24", 12, 24, True),
    ]),
    ("T-JBOD-4U24", "存储扩展柜", "4U24盘扩展柜", "4U24 3.5\" 空柜 + 标准半配 12×8T NL-SAS（满配24盘）", 12, 24, "块硬盘", [
        ("STO-JBOD-4U24", 1, 1, False), ("STO-HDD-NLSAS8", 12, 24, True),
    ]),
    ("T-JBOD-60", "存储扩展柜", "4U60/92高密盘柜", "4U60 空柜 + 标准半配 30×8T NL-SAS（满配60盘）", 30, 60, "块硬盘", [
        ("STO-JBOD-60", 1, 1, False), ("STO-HDD-NLSAS8", 30, 60, True),
    ]),
    ("T-JBOD-ENT", "存储扩展柜", "高端/全闪专用盘框", "NVMe/高端专用空框 + 标准半配 12×3.84T SSD（满配24盘）", 12, 24, "块SSD", [
        ("STO-JBOD-ENT", 1, 1, False), ("STO-SSD-SAS384", 12, 24, True),
    ]),
    # 6. 磁带存储 (5)
    ("T-TAPE-LEGACY", "磁带存储", "旧代/入门磁带机", "单台 DAT/DDS/RDX/LTO-2~4 磁带机", 1, 1, "台驱动器", [
        ("STO-TAPE-OLD", 1, 1, False),
    ]),
    ("T-TAPE-LTO", "磁带存储", "主流LTO磁带机", "单台 LTO-6/7/8/9 磁带驱动器", 1, 1, "台驱动器", [
        ("STO-LTO-DRV", 1, 1, False),
    ]),
    ("T-LIB-S", "磁带存储", "小型磁带库(1驱)", "小型带库库体(24-48槽) + 标配 1 台 LTO 驱动器（满配2驱）", 1, 2, "台驱动器", [
        ("STO-LIB-S", 1, 1, False), ("STO-LTO-DRV", 1, 2, True),
    ]),
    ("T-LIB-M", "磁带存储", "中型磁带库(3驱)", "中型带库库体(80-200槽) + 标配 3 台 LTO 驱动器（满配6驱）", 3, 6, "台驱动器", [
        ("STO-LIB-M", 1, 1, False), ("STO-LTO-DRV", 3, 6, True),
    ]),
    ("T-LIB-L", "磁带存储", "大型企业带库(8驱)", "大型企业带库库体 + 标配 8 台 LTO 驱动器 + 管理许可（满配16驱）", 8, 16, "台驱动器", [
        ("STO-LIB-L", 1, 1, False), ("STO-LTO-DRV", 8, 16, True), ("STO-LIB-SW", 1, 1, False),
    ]),
    # 7. 备份一体机 / VTL (5 — 含用户新增的超旗舰大型机 VTL)
    ("T-BKP-E", "备份一体机", "入门备份一体机", "1标准机头 + 2×24TB盘包 + 1许可（对齐主机 T-APP-BKP-MINI）", 2, 4, "盘包", [
        ("STO-BKP-HEAD-S", 1, 1, False), ("STO-BKP-DISK", 2, 4, True), ("STO-BKP-SW", 1, 1, False),
    ]),
    ("T-BKP-M", "备份一体机", "标准备份一体机", "1标准机头 + 5×24TB盘包 + 2许可（对齐主机 T-APP-BKP-STD）", 5, 8, "盘包", [
        ("STO-BKP-HEAD-S", 1, 1, False), ("STO-BKP-DISK", 5, 8, True), ("STO-BKP-SW", 2, 2, False),
    ]),
    ("T-BKP-H", "备份一体机", "高端大容量备份机", "1高端机头 + 1外接扩展柜 + 8×24TB盘包 + 3许可（对齐主机 T-APP-BKP-HIGH）", 8, 16, "盘包", [
        ("STO-BKP-HEAD-H", 1, 1, False), ("STO-BKP-SHELF", 1, 2, True), ("STO-BKP-DISK", 8, 16, True),
        ("STO-BKP-SW", 3, 3, False),
    ]),
    ("T-BKP-VTL-ENT", "备份一体机", "旗舰虚拟带库/VTL", "2高端双控机头 + 4外接扩展柜 + 20×24TB盘包 + 8套企业许可", 20, 32, "盘包", [
        ("STO-BKP-HEAD-H", 2, 2, False), ("STO-BKP-SHELF", 4, 6, True), ("STO-BKP-DISK", 20, 32, True),
        ("STO-BKP-SW", 8, 8, False),
    ]),
    ("T-BKP-VTL-MF", "备份一体机", "超旗舰大型机VTL", "2大型机VTL引擎 + 8外接扩展柜 + 36×24TB盘包 + 12套大型机复制许可（TS7650/TS7680/TS7780）", 36, 60, "盘包", [
        ("STO-VTL-MF-HEAD", 2, 2, True), ("STO-BKP-SHELF", 8, 12, True), ("STO-BKP-DISK", 36, 60, True),
        ("STO-BKP-SW", 12, 12, False),
    ]),
    # 8. 桌面/机架 NAS & 安防视频存储 (5)
    ("T-NAS-DT2", "桌面NAS", "2盘桌面NAS", "2盘桌面空机 + 2×4T SATA", 2, 2, "块硬盘", [
        ("STO-NAS-DT2", 1, 1, False), ("STO-HDD-SATA4", 2, 2, True),
    ]),
    ("T-NAS-DT4", "桌面NAS", "4盘桌面NAS", "4盘桌面空机 + 4×4T SATA", 4, 4, "块硬盘", [
        ("STO-NAS-DT4", 1, 1, False), ("STO-HDD-SATA4", 4, 4, True),
    ]),
    ("T-NAS-DT8", "桌面NAS", "8盘桌面/塔式NAS", "8盘桌面空机 + 标配 6×4T SATA（满配8盘）", 6, 8, "块硬盘", [
        ("STO-NAS-DT8", 1, 1, False), ("STO-HDD-SATA4", 6, 8, True),
    ]),
    ("T-NAS-RACK", "机架NAS", "企业级机架NAS", "机架 NAS 空机 + 标配 8×8T NL-SAS（满配16盘）", 8, 16, "块硬盘", [
        ("STO-NAS-RACK", 1, 1, False), ("STO-HDD-NLSAS8", 8, 16, True),
    ]),
    ("T-NVR-STO", "视频存储", "安防/视频存储", "视频存储主机空箱 + 标配 12×4T SATA（满配24盘）", 12, 24, "块硬盘", [
        ("STO-NVR-BASE", 1, 1, False), ("STO-HDD-SATA4", 12, 24, True),
    ]),
    # 9. 存储网关 & 光盘存储 (3)
    ("T-GW-STO", "存储网关", "存储虚拟化网关", "双节点虚拟化网关底座 + 异构虚拟化软件许可", 2, 2, "节点", [
        ("STO-GW-BASE", 1, 1, False), ("STO-GW-LIC", 1, 1, False),
    ]),
    ("T-OPT-LIB", "光盘存储", "蓝光/光盘库", "标准蓝光/光盘存储库整机", 1, 1, "台", [
        ("STO-OPT-LIB", 1, 1, False),
    ]),
    ("T-OPT-ENT", "光盘存储", "大型蓝光光盘库", "大型企业级蓝光光盘存储柜", 1, 1, "台", [
        ("STO-OPT-ENT", 1, 1, False),
    ]),
]

# 档位/代数拆分模板：追加到原 44 套之后，旧模板保留作兜底。
from app.storage_pricing.tier_templates import TIER_PARAMS, TIER_PARTS, TIER_TEMPLATES
PARAMS = list(PARAMS) + list(TIER_PARAMS)
PARTS = list(PARTS) + list(TIER_PARTS)
TEMPLATES_DEF = list(TEMPLATES_DEF) + list(TIER_TEMPLATES)

# ---------------------------------------------------------------------------
# 4. 品牌梯队系数（仅作用于核心底座，收敛于 0.90 ~ 1.20）
# ---------------------------------------------------------------------------
BRANDS_DEF = [
    ("国际商业机器/IBM",       "国际一线", 1.20, "核心底座品牌溢价"),
    ("日立/HDS",              "国际一线", 1.20, "核心底座品牌溢价"),
    ("甲骨文&SUN/ORACLE&SUN",  "国际一线", 1.20, "核心底座品牌溢价"),
    ("思科/Cisco",            "国际一线", 1.20, "核心底座品牌溢价"),
    ("Pure Storage/Pure Storage", "国际一线", 1.20, "全闪一线品牌"),
    ("戴尔&易安信/DELL&EMC",   "国际一线", 1.15, "主流国际一线"),
    ("惠普&慧与/HP&HPE",      "国际一线", 1.15, "主流国际一线"),
    ("NetApp/NetApp",         "国际一线", 1.15, "主流国际一线"),
    ("Veritas/Veritas",       "国际一线", 1.15, "备份一体机一线"),
    ("博科/Brocade",          "国际专业", 1.10, "SAN 交换机专业龙头"),
    ("富士通/Fujitsu",        "国际专业", 1.10, "国际专业厂商"),
    ("迈络思/Mellanox",       "国际专业", 1.10, "IB 交换机专业龙头"),
    ("昆腾/Quantum",          "国际专业", 1.05, "磁带库专业厂商"),
    ("华为/HUAWEI",           "国内一线", 1.05, "国内一线存储龙头"),
    ("新华三/H3C",            "国内一线", 1.00, "锚价基准梯队"),
    ("联想/Lenovo",           "国内一线", 1.00, "锚价基准梯队"),
    ("群晖/synology",         "专业NAS",  1.00, "NAS 基准品牌"),
    ("威联通/QNAP",           "专业NAS",  1.00, "NAS 基准品牌"),
    ("爱数/EISOO",            "国内专业", 1.00, "国内备份基准品牌"),
    ("浪潮/Inspur",           "国内一线", 0.95, "国内性价比一线"),
    ("曙光/Sugon",            "国内一线", 0.95, "国内性价比一线"),
    ("宏杉/MacroSAN",         "国内二线", 0.95, "国内专业存储厂商"),
    ("同有/TOYOU",            "国内二线", 0.95, "国内专业存储厂商"),
    ("星辰天合/XSKY",         "国内二线", 0.95, "分布式存储厂商"),
    ("普安/Infortrend",       "专业盘阵", 0.90, "高性价比盘阵厂商"),
    ("豪威/PROWARE",          "专业盘阵", 0.90, "高性价比盘阵厂商"),
]

TEMPLATE_FAMILY_MAP = {t[0]: t[1] for t in TEMPLATES_DEF}


# ---------------------------------------------------------------------------
# 5. 精细分类器（修复所有原型边界 case）
# ---------------------------------------------------------------------------
def classify_storage_device(mfr: str, series: str, model: str, cat3: str, remark: str) -> Tuple[Optional[str], str, bool, Optional[str]]:
    """返回 (template_id, classify_basis, is_archived, archive_reason)。"""
    txt = f"{mfr} {series} {model} {remark}"
    u = txt.upper()
    mu = f"{series} {model}".upper()

    # 0. 非存储跨品类设备（归档不删除）
    if "NONSTOP" in u:
        return None, "跨品类容错主机，非存储设备", True, "非存储设备：HPE NonStop 容错主机（归档待并入主机/小型机库）"

    # 1. 光盘/蓝光存储
    if cat3 == "光盘存储" or "光盘" in txt or "蓝光" in txt:
        if any(k in u for k in ["BH7010", "BH8010", "DA-BH"]):
            return "T-OPT-ENT", "大型企业级蓝光光盘库", False, None
        return "T-OPT-LIB", "标准蓝光/光盘存储库", False, None

    # 2. 存储网关 / 光纤桥接
    if "ATTO" in u or "BRIDGE" in u or "光纤桥" in txt or "桥接" in txt:
        return "T-FC-BRIDGE", "FC 光纤协议桥接器", False, None
    if cat3 == "存储网关" or any(k in mu for k in ["VPLEX", "SAN VOLUME CONTROLLER", "SVC", "VIS6", "VIS8"]):
        return "T-GW-STO", "存储虚拟化网关", False, None

    # 3. 明确旧代磁带机/外置盒（优先于 SAN 交换机，修复 HPE DDS4 / IBM 8767HNX / DAT72）
    if any(k in mu for k in ["DAT72", "DAT160", "DAT320", "DDS4", "DDS5", "DDS3", "8767HNX"]) or "磁带机外置盒" in txt:
        return "T-TAPE-LEGACY", "旧代磁带机/外置盒", False, None

    # 4. IB 交换机
    if cat3 == "IB交换机":
        if any(k in u for k in ["导向", "核心", "DIRECTOR", "6512", "6518", "6536", "7500", "7510", "7520", "7530", "8500", "CS75", "CS85", "SX65"]):
            return "T-IB-DIR", "IB 核心导向器机框", False, None
        return "T-IB-LEAF", "IB 叶交换机", False, None

    # 5. SAN 交换机（排除误标为 SAN交换机 的 HPE 3PAR P10000 阵列）
    if cat3 == "SAN交换机" and "P10000" not in mu:
        if any(k in u for k in ["X6-8", "X7-8", "8510-8", "8518", "DCX-8", "DCX 8", "9513", "9710", "9718", "5608", "5384", "SAN768", "SAN512", "ED-DCX8510-8", "48000", "8-SLOT", "8槽", "DB800D", "CN8870B 8"]):
            return "T-FC-DIR-H", "8槽大型 FC 导向器", False, None
        if any(k in u for k in ["导向", "DIRECTOR", "DCX", "X6", "X7", "8510", "MDS 95", "MDS95", "MDS 97", "MDS97", "9506", "9509", "5604", "5192", "SAN256", "SAN384", "ED-", "SN8600B", "SN8700B", "SN8000B", "CN8870B", "DB400D"]):
            return "T-FC-DIR-M", "4槽中型 FC 导向器", False, None
        if any(k in u for k in ["6520", "G630", "G730", "9396", "9250", "9222", "SAN96", "SAN128B", "SN6650B", "SN6500B", "SNS3664", "SNS5192", "6630", "7730", "64口", "96口", "128口", "48口", "6510", "G620", "G720", "5300", "5100", "4900", "9148", "SNS2248", "DS-6510", "DS-6620", "DS-7720", "SAN48", "SAN64", "48B", "64B"]):
            return "T-FC-48", "48/64口 FC 交换机", False, None
        if any(k in u for k in ["200E", "3800", "3850", "3900", "4100", "16口", "8口", "16B", "9116"]) or re.search(r"(?<![0-9])8B(?:2)?(?![0-9])", u):
            return "T-FC-16", "8/16口 FC 交换机", False, None
        return "T-FC-24", "24/32口 FC 交换机", False, None

    # 6. 视频监控 / 安防存储
    if any(k in u for k in ["EVS50", "EVS70", "DH-EVS", "DS-A8", "DS-A7", "IVMS", "IVS1800", "IVS3000", "IVS 3000", "IVS3800"]) or "视频监控" in txt or "安防" in txt:
        return "T-NVR-STO", "安防/视频监控存储", False, None

    # 7. 桌面 / 机架 NAS（群晖/威联通/极空间/色卡司等）
    if cat3 == "桌面NAS存储" or any(k in mfr for k in ["极空间", "色卡司", "威联通", "群晖", "铁威马", "绿联", "华芸", "巴法洛"]):
        if any(k in mu for k in ["RS", "SA", "UC", "FS", "HD", "RX", "TL-R", "TS-H", "XU", "EC", "TVS-H", "TDS", "ES16", "ES24"]) or "机架" in txt:
            if "RX" in mu or "扩展" in txt:
                return "T-JBOD-12", "NAS 机架扩展柜（标准半配）", False, None
            return "T-NAS-RACK", "企业级机架 NAS", False, None
        m_bay = re.search(r"(?:DS|TS|N|P|W)(\d{1,2})", model.upper())
        if "2盘" in txt or (m_bay and m_bay.group(1) in ("2", "21", "22", "25")):
            return "T-NAS-DT2", "2盘位桌面 NAS", False, None
        if any(k in mu for k in ["DS18", "DS24", "DS36", "DS16", "DS15", "TS-8", "TS-12", "TS-16", "P8", "8盘", "12盘"]):
            return "T-NAS-DT8", "8盘位桌面/塔式 NAS", False, None
        return "T-NAS-DT4", "4盘位桌面 NAS", False, None

    # 8. 存储扩展柜（标准半配盘；边界匹配避免 MD3600 命中 D3600、DE6000F/H 命中 DE600）
    is_jbod = (
        cat3 == "存储扩展柜"
        or any(k in mu for k in ["DAE", "JBOD", "EXP25", "EXP3", "DE120", "DE240", "DE600S", "ME412", "ME424", "ME484", "SC200", "SC220", "SC280", "SC400", "SC420", "DS224", "DS424", "DS460", "MD1200", "MD1220", "MD1400", "MD1420", "MD3060"])
        or bool(re.search(r"(?<![A-Z0-9])(?:HPE)?(?:D2600|D2700|D3600|D3610|D3700|D6000|D6020|D8000)\b", mu))
    )
    if is_jbod:
        if any(k in u for k in ["60盘", "84盘", "92盘", "102盘", "4U60", "5U84", "D6000", "D6020", "D8000", "DE600S", "DS460", "MD3060", "ME484", "SC280", "D3284"]):
            return "T-JBOD-60", "4U60/92 高密扩展柜（标准半配）", False, None
        if any(k in u for k in ["4U24", "DS424", "DS-424"]):
            return "T-JBOD-4U24", "4U24 扩展柜（标准半配）", False, None
        if any(k in u for k in ["全闪", "NVME", "DORADO", "POWERMAX", "VMAX", "VSP", "3PAR", "PRIMERA"]):
            return "T-JBOD-ENT", "高端/全闪专用盘框（标准半配）", False, None
        if any(k in u for k in ["12盘", "2U12", "12F", "12L", "ME412", "SC200", "MD1200", "MD1400", "DE120", "EXP2512"]) or bool(re.search(r"(?<![A-Z0-9])(?:HPE)?(?:D2600|D3600|D3610)\b", mu)):
            return "T-JBOD-12", "2U12 扩展柜（标准半配）", False, None
        return "T-JBOD-24", "2U24 扩展柜（标准半配）", False, None

    # 9. 备份一体机 / 虚拟带库（含大型机 VTL 超旗舰档）
    is_mf_vtl = (
        "虚拟磁带库-大型机" in txt
        or "虚拟带库-大型机" in txt
        or any(k in mu for k in ["TS77", "TS7680", "TS7650", "TS7610", "TS7530", "TS7500", "VTL7", "VTL6900", "DL6300", "DL6100", "DL4400", "DL4200"])
    )
    if is_mf_vtl:
        if any(k in mu for k in ["TS77", "TS7680", "TS7650", "TS7610", "TS7530", "TS7500"]) or "大型机" in txt:
            return "T-BKP-VTL-MF", "超旗舰大型机 VTL", False, None
        return "T-BKP-VTL-ENT", "旗舰虚拟带库/VTL", False, None

    is_backup = any(k in u for k in ["DATA DOMAIN", "DD1", "DD2", "DD3", "DD4", "DD6", "DD7", "DD8", "DD9", "STOREONCE", "PROTECTIER", "NETBACKUP", "NBU", "DXI", "CS8000", "备份一体机", "虚拟带库", "虚拟磁带库", "VTL", "ANYBACKUP", "爱数"])
    if is_backup:
        if any(k in mu for k in ["DD9800", "DD9900", "DD9500", "DD9400", "DD9300", "STOREONCE 6", "6500", "6600", "5650", "5660", "CS8000"]):
            return "T-BKP-VTL-ENT", "旗舰级备份一体机/VTL", False, None
        if any(k in mu for k in ["DD6300", "DD6400", "DD670", "DD6800", "DD6900", "DD7", "DD8", "STOREONCE 4", "STOREONCE 5", "5200", "5250", "5260", "5100", "DXI6", "DXI8", "DXI9"]):
            return "T-BKP-H", "高端大容量备份一体机", False, None
        if any(k in mu for k in ["DD1", "DD22", "DD33", "DD600", "DD610", "DD620", "DD630", "DD640", "STOREONCE 2", "STOREONCE 31", "3620", "DXI4", "V1000"]):
            return "T-BKP-E", "入门备份一体机", False, None
        return "T-BKP-M", "标准备份一体机", False, None

    # 10. 物理磁带库 & 磁带机
    if cat3 == "磁带存储" or any(k in u for k in ["ULTRIUM", "LTO", "DAT", "DDS", "RDX", "SCALAR", "TS31", "TS32", "TS33", "TS35", "TS43", "TS45", "3584", "3580", "3581", "3582", "3583", "MSL", "SL150", "SL500", "SL3000", "SL4000", "SL8500", "TL2000", "TL4000", "ML3", "ML6", "STOREDGE L"]):
        if any(k in mu for k in ["3584", "TS3500", "TS4500", "SL3000", "SL4000", "SL8500", "I2000", "I6000", "I6 ", "T950", "TFINITY", "ML6000", "ESL", "EML", "L700", "L8500", "CT6000", "CT7680"]):
            return "T-LIB-L", "大型企业级磁带库", False, None
        if any(k in mu for k in ["TS3310", "TS4300", "MSL6480", "MSL8096", "SL500", "I500", "I40", "I80", "SCALAR I3", "ML6010", "ML6020", "ML6030", "3583", "L180"]):
            return "T-LIB-M", "中型磁带库", False, None
        if any(k in u for k in ["带库", "LIBRARY", "TS3100", "TS3200", "3582", "3581", "MSL2024", "MSL4048", "MSL3040", "SL150", "TL2000", "TL4000", "ML3", "SCALAR 24", "SCALAR 50", "L25", "AUTOLOADER", "1/8 G2"]):
            return "T-LIB-S", "小型磁带库", False, None
        if any(k in u for k in ["DAT", "DDS", "RDX", "DLT", "SDLT", "ULTRIUM 2", "ULTRIUM 4", "ULTRIUM 920", "ULTRIUM 960", "ULTRIUM 1760", "ULTRIUM 1840", "LTO-2", "LTO-3", "LTO-4", "LTO2", "LTO3", "LTO4", "3580"]):
            return "T-TAPE-LEGACY", "旧代/入门磁带机", False, None
        return "T-TAPE-LTO", "主流 LTO 磁带机", False, None

    # 11. 分布式存储
    if cat3 == "分布式存储" or any(k in u for k in ["CEPH", "XSKY", "ISILON", "POWERSCALE", "OCEANSTOR 9000", "PACIFIC", "AS13000", "XSTOR", "ONEFS", "GLUSTER", "VSAN", "ECS", "HCP", "DSS G", "PARASTOR", "X10000"]):
        if any(k in u for k in ["节点", "NODE", "M3", "M5", "C36", "C72", "P36", "A200", "A2000", "H400", "H500", "X210", "X410"]):
            return "T-SDS-NODE", "分布式存储单节点", False, None
        if any(k in u for k in ["AS13000G7", "XSTOR1000", "DSS G", "HCP", "ECS EX", "ECS"]):
            return "T-SDS-CLU-ENT", "分布式大型集群(8节点)", False, None
        if any(k in u for k in ["AS13000", "OCEANSTOR 9000", "POWERSCALE", "ISILON", "集群"]):
            return "T-SDS-CLU3", "分布式起步集群(3节点)", False, None
        return "T-SDS-NODE", "分布式存储单节点", False, None

    # 12. 全闪存 vs 混合阵列（严格排除「混合闪存」误判为全闪；统一 3PAR-/FAS- 连字符；修复 PowerStore 500T / 5600 / 8000 / AFF A250 / FlashSystem 5200 碰撞）
    mu_norm = mu.replace("3PAR-", "3PAR ").replace("FAS-", "FAS")
    from app.storage_pricing.tier_templates import classify_netapp_e_series, classify_reason_prefix
    _tier_hit = classify_netapp_e_series(mfr, series, model)
    if _tier_hit:
        _tid, _reason = _tier_hit
        return _tid, classify_reason_prefix(_reason), False, None
    is_hybrid_explicit = any(k in txt for k in ["混合闪存", "混闪", "混合阵列", "混合存储"])
    is_afa = (not is_hybrid_explicit) and (
        "全闪" in txt
        or "ALL-FLASH" in u
        or "ALL FLASH" in u
        or any(k in mu_norm for k in [
            "DORADO", "POWERMAX", "XTREMIO", "AFF ", "AFF-", "EF300", "EF560", "EF570", "EF600",
            "FLASHSYSTEM", "A9000", "FLASHARRAY", "PURE ", "VMAX 250F", "VMAX 450F", "VMAX 850F", "VMAX 950F",
            "3PAR 8450", "3PAR 7450", "3PAR 20850", "3PAR S20850", "3PAR 20450", "3PAR S20450", "PRIMERA A", "ALLETRA 9000", "ALLETRA 6000", "ALLETRA 60",
            "NIMBLE AF", "VSP F", "VSP E", "VSP 5", "G5600", "F1500", "F900", "F700", "UNITY 350F", "UNITY 450F",
            "UNITY 550F", "UNITY 650F", "UNITY XT 380F", "UNITY XT 480F", "UNITY XT 680F", "UNITY XT 880F",
            "POWERSTORE", "DM5000F", "DM7000F", "DM7100F", "DE4000F", "DE6000F", "CF8800", "CF22000",
        ])
    )

    is_ultra_afa = any(k in mu_norm for k in ["POWERMAX 8", "POWERMAX8", "FLASHSYSTEM 9500", "G5600", "VSP 5600", "VSP 5500", "3PAR 20850", "3PAR S20850", "PRIMERA A670", "DORADO 18500", "DORADO 18800", "DORADO18"])
    is_ent = any(k in mu_norm for k in [
        "SYMMETRIX", "DMX", "VMAX", "POWERMAX", "DS8000", "DS8100", "DS8300", "DS8700", "DS8800", "DS8870", "DS8880", "DS8900", "DS8910", "DS8950",
        "XIV", "A9000", "FLASHSYSTEM 9", "FLASHSYSTEM 7",
        "USP", "VSP G1000", "VSP G1500", "VSP F1500", "VSP 5", "THUNDER 95", "AMS2500",
        "3PAR 10000", "3PAR 20000", "3PAR P20000", "3PAR V6000", "3PAR V800", "3PAR 20", "3PAR S20", "P10000",
        "XP7", "XP8", "XP24000", "P9500", "PRIMERA A6", "PRIMERA C6", "ALLETRA 9",
        "OCEANSTOR 18500", "OCEANSTOR 18800", "HVS85", "HVS88", "DORADO 8000", "DORADO 18000", "DORADO8", "DORADO18",
        "AFF A800", "AFF A900", "FAS9000", "FAS9500", "FAS8700", "FAS8300",
        "ETERNUS DX8", "DX8700", "DX8900", "UNISTOR CF22", "UNISTOR X18", "AS18000", "HF18000",
    ])
    is_high = any(k in mu_norm for k in [
        "6800", "6900", "9000", "V7000", "V5030", "V5100", "V5200", "V5300", "FLASHSYSTEM 53",
        "UNITY 6", "UNITY XT 6", "UNITY XT 8", "VNX7", "VNX8", "VNX5600", "VNX8000", "SC8000", "SC9000", "SC7020",
        "POWERSTORE 5000", "POWERSTORE 7000", "POWERSTORE 9000",
        "3PAR 8000", "3PAR 84", "3PAR 74", "3PAR 94", "3PAR S94", "NIMBLE HF6", "NIMBLE AF6", "NIMBLE AF8",
        "DORADO 5000", "DORADO 5600", "DORADO 6000", "OCEANSTOR 5600", "OCEANSTOR S8000", "OCEANSTOR N8000",
        "AS5600", "AS8000", "HF8000", "EVA8000", "HINERSTOR F5600", "N5600", "5800",
        "FAS80", "FAS82", "AFF A400", "AFF A700",
        "VSP G600", "VSP G700", "VSP G800", "VSP G900", "VSP F700", "VSP F900", "DX500", "DX600", "ZFS", "ZS5", "ZS7", "ZS9",
    ])
    is_entry = (not is_ent) and any(k in mu_norm for k in [
        "MSA 1", "MSA 2", "MSA1", "MSA2", "MSA P2000", "P2000 G", "ME40", "ME50", "MD32", "MD34", "MD36", "MD38", "PS4", "SCV2", "SCV3",
        "DE2000", "DS2200", "DS4200", "S2200", "S2600", "2200 V", "2600 V", "V3500", "V3700", "DS3200", "DS3400", "DS3500",
        "FAS22", "FAS25", "FAS26", "FAS27", "AFF A150", "AFF A200", "AFF A220", "AFF C190",
        "DX60", "DX80", "DX90", "DX100", "AS21", "AS22", "AS26", "MS25", "E2700", "E2800", "SURENAS", "入门",
    ])

    if is_afa:
        if is_ultra_afa:
            return "T-AFA-ULTRA", "超旗舰四引擎全闪阵列", False, None
        if is_ent:
            return "T-AFA-ENT", "旗舰多控全闪阵列", False, None
        if is_high:
            return "T-AFA-H", "高端全闪双控阵列", False, None
        if is_entry:
            return "T-AFA-E", "入门全闪双控阵列", False, None
        return "T-AFA-M", "中端全闪双控阵列", False, None
    else:
        if is_ent:
            return "T-HYB-ENT", "旗舰多控混合阵列", False, None
        if is_high:
            return "T-HYB-H", "高端混合双控阵列", False, None
        if is_entry:
            return "T-HYB-E", "入门混合双控阵列", False, None
        if any(k in u for k in ["60盘", "4U60", "大容量"]):
            return "T-HYB-M-CAP", "中端大容量混合双控阵列", False, None
        return "T-HYB-M", "中端混合双控阵列", False, None


def load_source_rows() -> List[Dict]:
    wb = openpyxl.load_workbook(SOURCE_XLSX, data_only=True)
    ws = wb["存储设备"]
    rows = []
    for idx, r in enumerate(range(2, ws.max_row + 1), start=1):
        src_row = ws.cell(r, 1).value
        mfr = str(ws.cell(r, 2).value or "").strip()
        series = str(ws.cell(r, 3).value or "").strip()
        model = str(ws.cell(r, 4).value or "").strip()
        cat3 = str(ws.cell(r, 5).value or "").strip()
        remark = str(ws.cell(r, 6).value or "").strip()
        orig = ws.cell(r, 7).value
        orig_val = float(orig) if orig is not None and str(orig).strip() != "" else None
        tid, basis, archived, arch_reason = classify_storage_device(mfr, series, model, cat3, remark)
        rows.append({
            "seq_no": idx,
            "standard_id": f"STO-{idx:05d}",
            "source_row": int(src_row) if src_row is not None else r,
            "manufacturer": mfr,
            "series": series,
            "model": model,
            "category_3": cat3,
            "storage_family": TEMPLATE_FAMILY_MAP.get(tid) if tid else None,
            "template_id": tid,
            "original_price": orig_val,
            "original_remark": remark,
            "classify_basis": basis,
            "is_archived": archived,
            "archive_reason": arch_reason,
        })
    return rows


def sync_table(db, apply: bool) -> Dict[str, int]:
    """幂等同步 6 张存储定价表，返回变更计数。"""
    changes = Counter()
    if apply:
        Base.metadata.create_all(bind=engine)

    # Spec product lookup map (device_category='存储')
    spec_map: Dict[str, int] = {}
    for pid, m in db.query(DeviceSpecProduct.id, DeviceSpecProduct.model).filter(
        DeviceSpecProduct.device_category == "存储"
    ).all():
        if m:
            spec_map[m.strip().lower()] = pid

    # 1. Params
    existing_params = {p.name: p for p in db.query(StoragePricingParam).all()} if apply or db.bind.dialect.has_table(db.connection(), "storage_pricing_param") else {}
    for idx, (sec, name, label, val, formula, note) in enumerate(PARAMS, start=1):
        cur = existing_params.get(name)
        if cur is None:
            changes["param_insert"] += 1
            if apply:
                db.add(StoragePricingParam(sort_order=idx, section=sec, name=name, label=label, value=val, formula=formula, note=note))
        else:
            if (cur.sort_order, cur.section, cur.label, cur.value, cur.formula, cur.note) != (idx, sec, label, val, formula, note):
                changes["param_update"] += 1
                if apply:
                    cur.sort_order, cur.section, cur.label, cur.value, cur.formula, cur.note = idx, sec, label, val, formula, note

    # 2. Parts
    existing_parts = {p.pn: p for p in db.query(StoragePricingPart).all()} if apply or db.bind.dialect.has_table(db.connection(), "storage_pricing_part") else {}
    for idx, (pn, pcls, desc, apply_bc, pform, nature, src) in enumerate(PARTS, start=1):
        cur = existing_parts.get(pn)
        if cur is None:
            changes["part_insert"] += 1
            if apply:
                db.add(StoragePricingPart(
                    sort_order=idx, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=apply_bc, price_formula=pform,
                    price_nature=nature, price_source=src, price_date=PRICE_DATE,
                ))
        else:
            if (cur.sort_order, cur.part_class, cur.description, cur.apply_brand_coef, cur.price_formula, cur.price_nature, cur.price_source) != (idx, pcls, desc, apply_bc, pform, nature, src):
                changes["part_update"] += 1
                if apply:
                    cur.sort_order, cur.part_class, cur.description, cur.apply_brand_coef, cur.price_formula, cur.price_nature, cur.price_source = idx, pcls, desc, apply_bc, pform, nature, src

    # 3. Templates & BOM
    existing_tpls = {t.template_id: t for t in db.query(StoragePricingTemplate).all()} if apply or db.bind.dialect.has_table(db.connection(), "storage_pricing_template") else {}
    existing_boms = defaultdict(dict)
    if apply or db.bind.dialect.has_table(db.connection(), "storage_pricing_bom"):
        for b in db.query(StoragePricingBom).all():
            existing_boms[b.template_id][b.pn] = b

    for idx, (tid, fam, name, std_cfg, std_u, full_u, u_lbl, bom_list) in enumerate(TEMPLATES_DEF, start=1):
        cur = existing_tpls.get(tid)
        if cur is None:
            changes["tpl_insert"] += 1
            if apply:
                db.add(StoragePricingTemplate(
                    sort_order=idx, template_id=tid, family=fam, name=name,
                    standard_config=std_cfg, std_unit_count=std_u, full_unit_count=full_u, unit_label=u_lbl,
                ))
        else:
            if (cur.sort_order, cur.family, cur.name, cur.standard_config, cur.std_unit_count, cur.full_unit_count, cur.unit_label) != (idx, fam, name, std_cfg, float(std_u), float(full_u), u_lbl):
                changes["tpl_update"] += 1
                if apply:
                    cur.sort_order, cur.family, cur.name, cur.standard_config, cur.std_unit_count, cur.full_unit_count, cur.unit_label = idx, fam, name, std_cfg, float(std_u), float(full_u), u_lbl

        cur_boms = existing_boms.get(tid, {})
        desired_pns = set()
        for b_idx, (pn, q_std, q_full, scalable) in enumerate(bom_list, start=1):
            desired_pns.add(pn)
            cb = cur_boms.get(pn)
            if cb is None:
                changes["bom_insert"] += 1
                if apply:
                    db.add(StoragePricingBom(sort_order=b_idx, template_id=tid, pn=pn, qty=float(q_std), full_qty=float(q_full), is_scalable=scalable))
            else:
                if (cb.sort_order, cb.qty, cb.full_qty, cb.is_scalable) != (b_idx, float(q_std), float(q_full), scalable):
                    changes["bom_update"] += 1
                    if apply:
                        cb.sort_order, cb.qty, cb.full_qty, cb.is_scalable = b_idx, float(q_std), float(q_full), scalable
        for stale_pn, cb in cur_boms.items():
            if stale_pn not in desired_pns:
                changes["bom_delete"] += 1
                if apply:
                    db.delete(cb)

    # 4. Brands
    existing_brands = {b.manufacturer: b for b in db.query(StoragePricingBrand).all()} if apply or db.bind.dialect.has_table(db.connection(), "storage_pricing_brand") else {}
    for idx, (mfr, tier, coef, note) in enumerate(BRANDS_DEF, start=1):
        cur = existing_brands.get(mfr)
        if cur is None:
            changes["brand_insert"] += 1
            if apply:
                db.add(StoragePricingBrand(sort_order=idx, manufacturer=mfr, tier_label=tier, coefficient=coef, note=note))
        else:
            if (cur.sort_order, cur.tier_label, cur.coefficient, cur.note) != (idx, tier, coef, note):
                changes["brand_update"] += 1
                if apply:
                    cur.sort_order, cur.tier_label, cur.coefficient, cur.note = idx, tier, coef, note

    # 5. Devices
    src_rows = load_source_rows()
    existing_devs = {d.standard_id: d for d in db.query(StorageDevice).all()} if apply or db.bind.dialect.has_table(db.connection(), "storage_device") else {}
    for row in src_rows:
        sp_id = spec_map.get(row["model"].strip().lower())
        sp_method = "exact_model" if sp_id else None
        cur = existing_devs.get(row["standard_id"])
        if cur is None:
            changes["device_insert"] += 1
            if apply:
                db.add(StorageDevice(
                    seq_no=row["seq_no"],
                    standard_id=row["standard_id"],
                    source_row=row["source_row"],
                    manufacturer=row["manufacturer"],
                    series=row["series"],
                    model=row["model"],
                    category_3=row["category_3"],
                    storage_family=row["storage_family"],
                    template_id=row["template_id"],
                    original_price=row["original_price"],
                    original_remark=row["original_remark"],
                    classify_basis=row["classify_basis"],
                    verify_status="已归档(非存储)" if row["is_archived"] else "模型初算",
                    spec_product_id=sp_id,
                    spec_match_method=sp_method,
                    is_archived=row["is_archived"],
                    archive_reason=row["archive_reason"],
                ))
        else:
            desired = (
                row["seq_no"], row["source_row"], row["manufacturer"], row["series"], row["model"],
                row["category_3"], row["storage_family"], row["template_id"], row["original_price"],
                row["original_remark"], row["classify_basis"], sp_id, sp_method, row["is_archived"], row["archive_reason"]
            )
            current = (
                cur.seq_no, cur.source_row, cur.manufacturer, cur.series, cur.model,
                cur.category_3, cur.storage_family, cur.template_id, cur.original_price,
                cur.original_remark, cur.classify_basis, cur.spec_product_id, cur.spec_match_method, cur.is_archived, cur.archive_reason
            )
            if current != desired:
                changes["device_update"] += 1
                if apply:
                    (
                        cur.seq_no, cur.source_row, cur.manufacturer, cur.series, cur.model,
                        cur.category_3, cur.storage_family, cur.template_id, cur.original_price,
                        cur.original_remark, cur.classify_basis, cur.spec_product_id, cur.spec_match_method, cur.is_archived, cur.archive_reason
                    ) = desired

    if apply:
        db.commit()
    return dict(changes)


def export_verification_workbook(db) -> Path:
    """导出新版存储设备定价模型核对表（8 个工作表）。"""
    ctx = load_storage_context(db)
    devices = db.query(StorageDevice).order_by(StorageDevice.seq_no, StorageDevice.id).all()
    computed = [ctx.compute_device(d) for d in devices]

    wb = openpyxl.Workbook()
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(bold=True, color="FFFFFF")

    def style_header(ws):
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.freeze_panes = "A2"

    # Sheet 1: 总览与统计
    ws_sum = wb.active
    ws_sum.title = "总览与统计"
    ws_sum.append(["报价族", "设备台数", "中位比值(标配/原价)", "0.7x~1.3x台数", "0.5x~2.0x台数", "说明"])
    by_fam = defaultdict(list)
    for c in computed:
        fam = c["storage_family"] or ("非存储(归档)" if c["is_archived"] else "未归类")
        by_fam[fam].append(c)
    for fam, items in sorted(by_fam.items(), key=lambda kv: -len(kv[1])):
        rs = [i["price_ratio"] for i in items if i["price_ratio"] is not None]
        ws_sum.append([
            fam, len(items),
            round(statistics.median(rs), 3) if rs else None,
            sum(0.7 <= v <= 1.3 for v in rs),
            sum(0.5 <= v <= 2.0 for v in rs),
            "已归档不计价" if fam == "非存储(归档)" else "标准配置参考价（含满配派生价）",
        ])
    style_header(ws_sum)

    # Sheet 2: 推算规则
    ws_p = wb.create_sheet("推算规则")
    ws_p.append(["分组", "参数名", "说明", "单价/数值(元)", "备注"])
    for p in ctx.param_rows:
        ws_p.append([p.section, p.name, p.label, ctx.params.get(p.name), p.note])
    style_header(ws_p)

    # Sheet 3: 部件库
    ws_pt = wb.create_sheet("部件库")
    ws_pt.append(["部件PN", "部件类", "说明", "乘品牌系数", "单价(元)", "公式", "价格性质", "来源说明"])
    for pt in db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order).all():
        ws_pt.append([pt.pn, pt.part_class, pt.description, "是" if pt.apply_brand_coef else "否", ctx.part_prices.get(pt.pn), pt.price_formula, pt.price_nature, pt.price_source])
    style_header(ws_pt)

    # Sheet 4: 品牌系数
    ws_br = wb.create_sheet("品牌系数")
    ws_br.append(["厂商", "梯队", "底座品牌系数", "说明"])
    for br in db.query(StoragePricingBrand).order_by(StoragePricingBrand.sort_order).all():
        ws_br.append([br.manufacturer, br.tier_label, br.coefficient, br.note])
    style_header(ws_br)

    # Sheet 5: 标准配置模板
    ws_t = wb.create_sheet("标准配置模板")
    ws_t.append(["模板ID", "报价族", "模板名称", "标准配置说明", "覆盖台数", "标准配置锚价(元)", "满配参考锚价(元)"])
    cnt_tpl = Counter(c["template_id"] for c in computed if not c["is_archived"])
    for t in db.query(StoragePricingTemplate).order_by(StoragePricingTemplate.sort_order).all():
        a = ctx.compute_template_anchor(t.template_id, 1.0)
        ws_t.append([t.template_id, t.family, t.name, t.standard_config, cnt_tpl.get(t.template_id, 0), a["standard_price"], a["full_price"]])
    style_header(ws_t)

    # Sheet 6: 标准配置BOM
    ws_b = wb.create_sheet("标准配置BOM")
    ws_b.append(["模板ID", "部件PN", "部件说明", "乘品牌系数", "单价(元)", "标准数量", "满配数量", "可随规格缩放", "标准小计(元)", "满配小计(元)"])
    for t in db.query(StoragePricingTemplate).order_by(StoragePricingTemplate.sort_order).all():
        a = ctx.compute_template_anchor(t.template_id, 1.0)
        for line in a["bom_lines"]:
            ws_b.append([t.template_id, line["pn"], line["description"], "是" if line["apply_brand_coef"] else "否", line["unit_price"], line["qty"], line["full_qty"], "是" if line["is_scalable"] else "否", line["subtotal"], line["full_subtotal"]])
    style_header(ws_b)

    # Sheet 7: 存储设备清单
    ws_d = wb.create_sheet("存储设备清单")
    ws_d.append(["标准ID", "原始行号", "厂商", "设备系列", "设备型号", "原三级分类", "新报价族", "模板ID", "模板名称", "品牌系数", "原整机价(元)", "标准配置参考价(元)", "满配参考价(元)", "标配/原价比值", "规格库ID", "归类依据", "归档状态"])
    for d, c in zip(devices, computed):
        ws_d.append([
            d.standard_id, d.source_row, d.manufacturer, d.series, d.model, d.category_3,
            c["storage_family"], c["template_id"], c["template_name"], c["brand_coef"],
            c["original_price"], c["standard_price"], c["full_price"], c["price_ratio"],
            d.spec_product_id, d.classify_basis, "已归档" if d.is_archived else "生效",
        ])
    style_header(ws_d)

    # Sheet 8: 待核查异常清单（>=5x 或 <=0.2x 或归档）
    ws_a = wb.create_sheet("待核查异常清单")
    ws_a.append(["标准ID", "厂商", "设备型号", "原三级分类", "模板ID", "原整机价(元)", "标准配置参考价(元)", "比值", "异常类型", "原备注"])
    for d, c in zip(devices, computed):
        if d.is_archived:
            ws_a.append([d.standard_id, d.manufacturer, d.model, d.category_3, None, d.original_price, None, None, "跨品类非存储归档", d.original_remark])
        elif c["price_ratio"] is not None and (c["price_ratio"] >= 5.0 or c["price_ratio"] <= 0.2):
            kind = "标配>=5x原价(疑似历史残值或旧型号)" if c["price_ratio"] >= 5.0 else "标配<=0.2x原价(疑似超大集群/特殊高配)"
            ws_a.append([d.standard_id, d.manufacturer, d.model, d.category_3, c["template_id"], c["original_price"], c["standard_price"], c["price_ratio"], kind, d.original_remark])
    style_header(ws_a)

    EXPORT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(EXPORT_XLSX)
    return EXPORT_XLSX


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="写入数据库并导出核对表")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        changes = sync_table(db, apply=args.apply)
        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {changes}")
        if args.apply:
            out = export_verification_workbook(db)
            ctx = load_storage_context(db)
            devs = db.query(StorageDevice).all()
            priced = [ctx.compute_device(d) for d in devs if not d.is_archived]
            rs = [x["price_ratio"] for x in priced if x["price_ratio"] is not None]
            print(f"[EXPORT] {out} ({out.stat().st_size:,} bytes)")
            print(f"[STATS] total={len(devs)}, priced={len(priced)}, archived={len(devs)-len(priced)}, templates={len(ctx.templates)}, parts={len(ctx.parts)}, params={len(ctx.params)}, brands={len(ctx.brands)}")
            print(f"[ACCURACY] med={statistics.median(rs):.3f}x, [0.7,1.3]={sum(0.7<=v<=1.3 for v in rs)}/{len(rs)}, [0.5,2.0]={sum(0.5<=v<=2.0 for v in rs)}/{len(rs)}, >=5x={sum(v>=5 for v in rs)}, <=0.2x={sum(v<=0.2 for v in rs)}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

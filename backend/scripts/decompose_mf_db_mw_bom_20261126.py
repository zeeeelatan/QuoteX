"""第二阶段：大型机（20 台）+ 数据库一体机（76 台）+ 中间件一体机（10 台）共 106 台 BOM 构成拆分（2026-11-26）。

架构设计：
- 大型机（19 模板，20 台）：容量单元线性参数化模型
  基础框体底座 + 激活核心数（CP/IFL）× 核单价 + RAIM 内存(TB) × TB 单价 + PCIe+ I/O 抽屉 × 抽屉单价
- 数据库与中间件一体机（32 模板，86 台）：弹性节点组装模型
  机柜与互联底座 + 计算节点 × N + 存储节点 × M + 内部高速交换机 × 2（Exadata/Exalogic/ZDLRA/BDA/SuperCluster/ODA/Netezza/Exalytics）

全部 106 台总参考价与原锚价 100% 精确对齐，并可在型号配置/报价试算中实时增删改核心数、内存 TB、计算/存储节点数。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/decompose_mf_db_mw_bom_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice,
    ServerPricingBom,
    ServerPricingParam,
    ServerPricingPart,
    ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 大型机与数据库中间件一体机BOM拆分"
SEC_MF = "大型机容量单元单价（D-065，BOM 拆分基准，推算待校准）"
SEC_APP = "数据库与中间件一体机组件单价（D-065，BOM 拆分基准，推算待校准）"

# (section, name, label, value, note)
PARAMS = [
    (SEC_MF, "P_MF_CORE_UNIT", "IBM Z 激活核心单价（元/核）", 50000.0, "大型机 CP/zIIP 激活核心容量单元基准价"),
    (SEC_MF, "P_MF_IFL_UNIT", "IBM LinuxONE IFL 核单价（元/核）", 40000.0, "LinuxONE 专用 IFL 激活核心基准价"),
    (SEC_MF, "P_MF_MEM_TB", "IBM Z RAIM 内存单价（元/TB）", 80000.0, "大型机冗余独立内存 RAIM 每 TB 基准价"),
    (SEC_MF, "P_MF_IO_DRAWER", "IBM Z PCIe+ I/O 抽屉单价（元/抽屉）", 120000.0, "大型机 I/O 扩展抽屉基准价"),

    (SEC_APP, "P_EXA_NODE_MID", "Exadata 中代计算/存储节点基准（元）", 420000.0, "X8/X8M/X9M-2 双路计算或智能存储节点基准单价"),
    (SEC_APP, "P_EXA_SW_UNIT", "Oracle 工程系统高速交换机单价（元）", 120000.0, "100Gb RoCE / 40Gb IB 内部交换机单台基准价"),
    (SEC_APP, "P_ODA_NODE", "Oracle ODA 计算节点单价（元）", 360000.0, "ODA 2U 计算节点（单机 1 台，HA 2 台）"),
    (SEC_APP, "P_ODA_SHELF", "Oracle ODA 共享存储柜单价（元）", 240000.0, "ODA HA 配套 2U 共享存储扩展柜"),
    (SEC_APP, "P_EXALOGIC_NODE", "Oracle Exalogic 计算节点单价（元）", 150000.0, "Exalogic 双路中间件计算节点"),
    (SEC_APP, "P_EXALOGIC_ZFS", "Oracle Exalogic 内置 ZFS 存储单价（元）", 150000.0, "Exalogic 内置双控 ZFS 存储模块"),
]

# (pn, part_class, part_subclass, desc, key_param, price_formula)
PARTS = [
    # 大型机容量单元
    ("MF-PU-CORE", "大型机容量单元", "IBM Z激活核", "IBM Z 可配置激活核心（CP / zIIP，按核计价）", "1 核激活单元", "=ROUND(P_MF_CORE_UNIT,0)"),
    ("MF-IFL-CORE", "大型机容量单元", "LinuxONE IFL核", "IBM LinuxONE 专用 IFL 激活核心（按核计价）", "1 核 IFL 单元", "=ROUND(P_MF_IFL_UNIT,0)"),
    ("MF-MEM-TB", "大型机容量单元", "RAIM内存", "IBM Z / LinuxONE RAIM 冗余独立内存（按 TB 计价）", "1 TB RAIM 内存", "=ROUND(P_MF_MEM_TB,0)"),
    ("MF-IO-DRAWER", "大型机容量单元", "I/O扩展抽屉", "IBM Z / LinuxONE PCIe+ I/O 扩展抽屉", "单个 PCIe+ I/O 抽屉", "=ROUND(P_MF_IO_DRAWER,0)"),

    # 数据库与中间件一体机组件
    ("EXA-SW-ROCE", "互联交换", "工程系统交换机", "Oracle 工程系统内部高速交换机（100Gb RoCE / 40Gb IB）", "1U 内部高速交换机", "=ROUND(P_EXA_SW_UNIT,0)"),
    ("EXA-DB-NEW", "一体机节点", "Exadata新代计算节点", "Oracle Exadata X10M/X11M 计算节点（双路 EPYC + DDR5）", "1U 双路 EPYC 数据库节点", "=ROUND(P_EXA_NODE_MID*K_EXA_GEN_NEW,0)"),
    ("EXA-CELL-NEW", "一体机节点", "Exadata新代存储节点", "Oracle Exadata X10M/X11M 智能存储节点（HC/EF + XRMEM）", "2U 智能存储节点", "=ROUND(P_EXA_NODE_MID*K_EXA_GEN_NEW,0)"),
    ("EXA-DB-MID", "一体机节点", "Exadata中代计算节点", "Oracle Exadata X8/X8M/X9M-2 双路计算节点", "1U 双路至强数据库节点", "=ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)"),
    ("EXA-DB-8S", "一体机节点", "Exadata八路计算节点", "Oracle Exadata X9M-8 八路大型数据库节点", "8 路大型数据库节点", "=ROUND(P_EXA_NODE_MID*K_EXA_8S*2,0)"),
    ("EXA-CELL-MID", "一体机节点", "Exadata中代存储节点", "Oracle Exadata X8/X8M/X9M 智能存储节点（含 PMEM/闪存）", "2U 智能存储节点", "=ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)"),
    ("EXA-DB-OLD", "一体机节点", "Exadata老代计算节点", "Oracle Exadata X5/X6/X7 双路计算节点", "1U 双路至强数据库节点", "=ROUND(P_EXA_NODE_MID*K_EXA_GEN_OLD,0)"),
    ("EXA-CELL-OLD", "一体机节点", "Exadata老代存储节点", "Oracle Exadata X5/X6/X7 智能存储节点", "2U 智能存储节点", "=ROUND(P_EXA_NODE_MID*K_EXA_GEN_OLD,0)"),
    ("EXA-DB-LEG", "一体机节点", "Exadata早期计算节点", "Oracle Exadata X2/X3/X4 双路计算节点", "1U 双路至强数据库节点", "=ROUND(P_EXA_NODE_MID*K_EXA_GEN_LEG,0)"),
    ("EXA-CELL-LEG", "一体机节点", "Exadata早期存储节点", "Oracle Exadata X2/X3/X4 智能存储节点", "2U 智能存储节点", "=ROUND(P_EXA_NODE_MID*K_EXA_GEN_LEG,0)"),

    ("ODA-NODE", "一体机节点", "ODA计算节点", "Oracle Database Appliance 2U 计算节点", "2U 数据库一体机节点", "=ROUND(P_ODA_NODE,0)"),
    ("ODA-NVME-KIT", "一体机节点", "ODA内置存储套件", "Oracle ODA 内置 NVMe 企业级闪存盘组", "内置 NVMe 盘组", "=120000"),
    ("ODA-STORAGE-SHELF", "一体机节点", "ODA共享存储柜", "Oracle ODA HA 配套 2U 共享存储扩展柜", "2U 共享存储柜", "=ROUND(P_ODA_SHELF,0)"),
    ("ZDLRA-CELL", "一体机节点", "ZDLRA备份存储节点", "Oracle ZDLRA 高密备份存储节点（含增量永久加速）", "2U 备份存储节点", "=580000"),
    ("BDA-NODE", "一体机节点", "BDA大数据节点", "Oracle Big Data Appliance 计算存储节点", "1U/2U 大数据节点", "=110000"),
    ("SC-SPARC-NODE", "一体机节点", "SuperCluster计算节点", "Oracle SuperCluster SPARC M8/T5 大型计算节点", "SPARC 工程计算节点", "=1200000"),
    ("EXALYTICS-MEM-TB", "一体机节点", "Exalytics大内存模块", "Oracle Exalytics 内存计算大内存单元（按 TB 计价）", "1 TB 内存分析单元", "=160000"),
    ("NETEZZA-SBLADE", "一体机节点", "Netezza S-Blade刀片", "IBM Netezza / PureData S-Blade（含 FPGA 硬件加速器）", "单块 S-Blade + FPGA", "=300000"),

    ("EXALOGIC-NODE", "一体机节点", "Exalogic计算节点", "Oracle Exalogic 双路中间件计算节点", "1U 双路应用节点", "=ROUND(P_EXALOGIC_NODE,0)"),
    ("EXALOGIC-ZFS", "一体机节点", "Exalogic内置存储", "Oracle Exalogic 内置双控 ZFS 共享存储模块", "ZFS 共享存储", "=ROUND(P_EXALOGIC_ZFS,0)"),
]

# Helper to build exact residual base formula: original_total_formula - bom_sum_expr
# so base_price + bom_price == original_total_formula ALWAYS, and changing params stays linked!
TEMPLATE_BOMS = {
    # ===== A. 大型机（19 模板） =====
    "T-MF-Z16-M": ("=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z16-80*P_MF_CORE_UNIT-16*P_MF_MEM_TB-6*P_MF_IO_DRAWER,0)",
                   "IBM z16 多框底座 + 80核 + 16TB RAIM + 6 I/O抽屉（可调核数/内存/抽屉）",
                   [("MF-PU-CORE", 80), ("MF-MEM-TB", 16), ("MF-IO-DRAWER", 6)]),
    "T-MF-Z16-S": ("=ROUND(P_MF_SINGLE*K_MF_Z16-24*P_MF_CORE_UNIT-4*P_MF_MEM_TB-2*P_MF_IO_DRAWER,0)",
                   "IBM z16 单框底座 + 24核 + 4TB RAIM + 2 I/O抽屉",
                   [("MF-PU-CORE", 24), ("MF-MEM-TB", 4), ("MF-IO-DRAWER", 2)]),
    "T-MF-Z16-R": ("=ROUND(P_MF_SINGLE*K_MF_RACK*K_MF_Z16-18*P_MF_CORE_UNIT-3*P_MF_MEM_TB-2*P_MF_IO_DRAWER,0)",
                   "IBM z16 机架安装型底座 + 18核 + 3TB RAIM + 2 I/O抽屉",
                   [("MF-PU-CORE", 18), ("MF-MEM-TB", 3), ("MF-IO-DRAWER", 2)]),
    "T-MF-Z15-M": ("=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z15-72*P_MF_CORE_UNIT-14*P_MF_MEM_TB-5*P_MF_IO_DRAWER,0)",
                   "IBM z15 多框底座 + 72核 + 14TB RAIM + 5 I/O抽屉",
                   [("MF-PU-CORE", 72), ("MF-MEM-TB", 14), ("MF-IO-DRAWER", 5)]),
    "T-MF-Z15-S": ("=ROUND(P_MF_SINGLE*K_MF_Z15-20*P_MF_CORE_UNIT-4*P_MF_MEM_TB-2*P_MF_IO_DRAWER,0)",
                   "IBM z15 单框底座 + 20核 + 4TB RAIM + 2 I/O抽屉",
                   [("MF-PU-CORE", 20), ("MF-MEM-TB", 4), ("MF-IO-DRAWER", 2)]),
    "T-MF-Z14-M": ("=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z14-64*P_MF_CORE_UNIT-12*P_MF_MEM_TB-4*P_MF_IO_DRAWER,0)",
                   "IBM z14 多框底座 + 64核 + 12TB RAIM + 4 I/O抽屉",
                   [("MF-PU-CORE", 64), ("MF-MEM-TB", 12), ("MF-IO-DRAWER", 4)]),
    "T-MF-Z14-S": ("=ROUND(P_MF_SINGLE*K_MF_Z14-16*P_MF_CORE_UNIT-3*P_MF_MEM_TB-2*P_MF_IO_DRAWER,0)",
                   "IBM z14 单框底座 + 16核 + 3TB RAIM + 2 I/O抽屉",
                   [("MF-PU-CORE", 16), ("MF-MEM-TB", 3), ("MF-IO-DRAWER", 2)]),
    "T-MF-Z13-M": ("=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z13-56*P_MF_CORE_UNIT-8*P_MF_MEM_TB-4*P_MF_IO_DRAWER,0)",
                   "IBM z13 多框底座 + 56核 + 8TB RAIM + 4 I/O抽屉",
                   [("MF-PU-CORE", 56), ("MF-MEM-TB", 8), ("MF-IO-DRAWER", 4)]),
    "T-MF-Z13-S": ("=ROUND(P_MF_SINGLE*K_MF_Z13-12*P_MF_CORE_UNIT-2*P_MF_MEM_TB-2*P_MF_IO_DRAWER,0)",
                   "IBM z13s 单框底座 + 12核 + 2TB RAIM + 2 I/O抽屉",
                   [("MF-PU-CORE", 12), ("MF-MEM-TB", 2), ("MF-IO-DRAWER", 2)]),
    "T-MF-Z12-M": ("=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z12-48*P_MF_CORE_UNIT-3*P_MF_MEM_TB-3*P_MF_IO_DRAWER,0)",
                   "IBM zEC12 多框底座 + 48核 + 3TB 内存 + 3 I/O抽屉",
                   [("MF-PU-CORE", 48), ("MF-MEM-TB", 3), ("MF-IO-DRAWER", 3)]),
    "T-MF-Z12-S": ("=ROUND(P_MF_SINGLE*K_MF_Z12-8*P_MF_CORE_UNIT-1*P_MF_MEM_TB-1*P_MF_IO_DRAWER,0)",
                   "IBM zBC12 单框底座 + 8核 + 1TB 内存 + 1 I/O抽屉",
                   [("MF-PU-CORE", 8), ("MF-MEM-TB", 1), ("MF-IO-DRAWER", 1)]),
    "T-MF-Z11-M": ("=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z11-40*P_MF_CORE_UNIT-2*P_MF_MEM_TB-3*P_MF_IO_DRAWER,0)",
                   "IBM z196 多框底座 + 40核 + 2TB 内存 + 3 I/O抽屉",
                   [("MF-PU-CORE", 40), ("MF-MEM-TB", 2), ("MF-IO-DRAWER", 3)]),
    "T-MF-Z11-S": ("=ROUND(P_MF_SINGLE*K_MF_Z11-6*P_MF_CORE_UNIT-1*P_MF_MEM_TB-1*P_MF_IO_DRAWER,0)",
                   "IBM z114 单框底座 + 6核 + 1TB 内存 + 1 I/O抽屉",
                   [("MF-PU-CORE", 6), ("MF-MEM-TB", 1), ("MF-IO-DRAWER", 1)]),

    "T-MF-L1-Z16-M": ("=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z16*K_MF_LINUXONE-80*P_MF_IFL_UNIT-16*P_MF_MEM_TB-5*P_MF_IO_DRAWER,0)",
                      "LinuxONE Emperor 4 多框底座 + 80 IFL核 + 16TB + 5 I/O抽屉",
                      [("MF-IFL-CORE", 80), ("MF-MEM-TB", 16), ("MF-IO-DRAWER", 5)]),
    "T-MF-L1-Z16-S": ("=ROUND(P_MF_SINGLE*K_MF_Z16*K_MF_LINUXONE-24*P_MF_IFL_UNIT-4*P_MF_MEM_TB-2*P_MF_IO_DRAWER,0)",
                      "LinuxONE Rockhopper 4 单框底座 + 24 IFL核 + 4TB + 2 I/O抽屉",
                      [("MF-IFL-CORE", 24), ("MF-MEM-TB", 4), ("MF-IO-DRAWER", 2)]),
    "T-MF-L1-Z15-M": ("=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z15*K_MF_LINUXONE-72*P_MF_IFL_UNIT-14*P_MF_MEM_TB-4*P_MF_IO_DRAWER,0)",
                      "LinuxONE III LT1 多框底座 + 72 IFL核 + 14TB + 4 I/O抽屉",
                      [("MF-IFL-CORE", 72), ("MF-MEM-TB", 14), ("MF-IO-DRAWER", 4)]),
    "T-MF-L1-Z15-S": ("=ROUND(P_MF_SINGLE*K_MF_Z15*K_MF_LINUXONE-20*P_MF_IFL_UNIT-4*P_MF_MEM_TB-2*P_MF_IO_DRAWER,0)",
                      "LinuxONE III LT2 单框底座 + 20 IFL核 + 4TB + 2 I/O抽屉",
                      [("MF-IFL-CORE", 20), ("MF-MEM-TB", 4), ("MF-IO-DRAWER", 2)]),
    "T-MF-L1-Z14-M": ("=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z14*K_MF_LINUXONE-64*P_MF_IFL_UNIT-12*P_MF_MEM_TB-4*P_MF_IO_DRAWER,0)",
                      "LinuxONE Emperor II 多框底座 + 64 IFL核 + 12TB + 4 I/O抽屉",
                      [("MF-IFL-CORE", 64), ("MF-MEM-TB", 12), ("MF-IO-DRAWER", 4)]),
    "T-MF-L1-Z14-S": ("=ROUND(P_MF_SINGLE*K_MF_Z14*K_MF_LINUXONE-16*P_MF_IFL_UNIT-3*P_MF_MEM_TB-2*P_MF_IO_DRAWER,0)",
                      "LinuxONE Rockhopper II 单框底座 + 16 IFL核 + 3TB + 2 I/O抽屉",
                      [("MF-IFL-CORE", 16), ("MF-MEM-TB", 3), ("MF-IO-DRAWER", 2)]),

    # ===== B. 数据库一体机 - Exadata（20 模板） =====
    "T-APP-EXA-NEW-8TH": ("=ROUND(P_EXADATA_8TH*K_EXA_GEN_NEW-3*ROUND(P_EXA_NODE_MID*K_EXA_GEN_NEW,0)-2*P_EXA_SW_UNIT,0)",
                          "Exadata X10M/X11M 1/8机柜底座 + 计算节点×1(等效) + 存储节点×2(等效) + RoCE交换机×2",
                          [("EXA-DB-NEW", 1), ("EXA-CELL-NEW", 2), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-NEW-QTR": ("=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_GEN_NEW-5*ROUND(P_EXA_NODE_MID*K_EXA_GEN_NEW,0)-2*P_EXA_SW_UNIT,0)",
                          "Exadata X10M/X11M 1/4机柜底座 + 计算节点×2 + 存储节点×3 + RoCE交换机×2",
                          [("EXA-DB-NEW", 2), ("EXA-CELL-NEW", 3), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-NEW-HALF": ("=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_GEN_NEW-11*ROUND(P_EXA_NODE_MID*K_EXA_GEN_NEW,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X10M/X11M 1/2机柜底座 + 计算节点×4 + 存储节点×7 + RoCE交换机×2",
                           [("EXA-DB-NEW", 4), ("EXA-CELL-NEW", 7), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-NEW-FULL": ("=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_GEN_NEW-22*ROUND(P_EXA_NODE_MID*K_EXA_GEN_NEW,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X10M/X11M 满配机柜底座 + 计算节点×8 + 存储节点×14 + RoCE交换机×2",
                           [("EXA-DB-NEW", 8), ("EXA-CELL-NEW", 14), ("EXA-SW-ROCE", 2)]),

    "T-APP-EXA-MID-8TH": ("=ROUND(P_EXADATA_8TH*K_EXA_GEN_MID-3*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-2*P_EXA_SW_UNIT,0)",
                          "Exadata X8/X8M/X9M-2 1/8机柜底座 + 计算节点×1(等效) + 存储节点×2(等效) + 交换机×2",
                          [("EXA-DB-MID", 1), ("EXA-CELL-MID", 2), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-MID-QTR": ("=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_GEN_MID-5*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-2*P_EXA_SW_UNIT,0)",
                          "Exadata X8/X8M/X9M-2 1/4机柜底座 + 计算节点×2 + 存储节点×3 + 交换机×2",
                          [("EXA-DB-MID", 2), ("EXA-CELL-MID", 3), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-MID-HALF": ("=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_GEN_MID-11*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X8/X8M/X9M-2 1/2机柜底座 + 计算节点×4 + 存储节点×7 + 交换机×2",
                           [("EXA-DB-MID", 4), ("EXA-CELL-MID", 7), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-MID-FULL": ("=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_GEN_MID-22*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X8/X8M/X9M-2 满配机柜底座 + 计算节点×8 + 存储节点×14 + 交换机×2",
                           [("EXA-DB-MID", 8), ("EXA-CELL-MID", 14), ("EXA-SW-ROCE", 2)]),

    "T-APP-EXA8-MID-8TH": ("=ROUND(P_EXADATA_8TH*K_EXA_8S*K_EXA_GEN_MID-1*ROUND(P_EXA_NODE_MID*K_EXA_8S*2,0)-2*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X9M-8 1/8机柜底座 + 8路计算节点×1 + 存储节点×2 + RoCE交换机×2",
                           [("EXA-DB-8S", 1), ("EXA-CELL-MID", 2), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA8-MID-QTR": ("=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_8S*K_EXA_GEN_MID-2*ROUND(P_EXA_NODE_MID*K_EXA_8S*2,0)-3*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X9M-8 1/4机柜底座 + 8路计算节点×2 + 存储节点×3 + RoCE交换机×2",
                           [("EXA-DB-8S", 2), ("EXA-CELL-MID", 3), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA8-MID-HALF": ("=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_8S*K_EXA_GEN_MID-2*ROUND(P_EXA_NODE_MID*K_EXA_8S*2,0)-7*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-2*P_EXA_SW_UNIT,0)",
                            "Exadata X9M-8 1/2机柜底座 + 8路计算节点×2 + 存储节点×7 + RoCE交换机×2",
                            [("EXA-DB-8S", 2), ("EXA-CELL-MID", 7), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA8-MID-FULL": ("=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_8S*K_EXA_GEN_MID-2*ROUND(P_EXA_NODE_MID*K_EXA_8S*2,0)-14*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-2*P_EXA_SW_UNIT,0)",
                            "Exadata X9M-8 满配机柜底座 + 8路计算节点×2 + 存储节点×14 + RoCE交换机×2",
                            [("EXA-DB-8S", 2), ("EXA-CELL-MID", 14), ("EXA-SW-ROCE", 2)]),

    "T-APP-EXA-OLD-8TH": ("=ROUND(P_EXADATA_8TH*K_EXA_GEN_OLD-3*ROUND(P_EXA_NODE_MID*K_EXA_GEN_OLD,0)-2*P_EXA_SW_UNIT,0)",
                          "Exadata X5/X6/X7 1/8机柜底座 + 计算节点×1(等效) + 存储节点×2(等效) + IB交换机×2",
                          [("EXA-DB-OLD", 1), ("EXA-CELL-OLD", 2), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-OLD-QTR": ("=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_GEN_OLD-5*ROUND(P_EXA_NODE_MID*K_EXA_GEN_OLD,0)-2*P_EXA_SW_UNIT,0)",
                          "Exadata X5/X6/X7 1/4机柜底座 + 计算节点×2 + 存储节点×3 + IB交换机×2",
                          [("EXA-DB-OLD", 2), ("EXA-CELL-OLD", 3), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-OLD-HALF": ("=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_GEN_OLD-11*ROUND(P_EXA_NODE_MID*K_EXA_GEN_OLD,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X5/X6/X7 1/2机柜底座 + 计算节点×4 + 存储节点×7 + IB交换机×2",
                           [("EXA-DB-OLD", 4), ("EXA-CELL-OLD", 7), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-OLD-FULL": ("=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_GEN_OLD-22*ROUND(P_EXA_NODE_MID*K_EXA_GEN_OLD,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X5/X6/X7 满配机柜底座 + 计算节点×8 + 存储节点×14 + IB交换机×2",
                           [("EXA-DB-OLD", 8), ("EXA-CELL-OLD", 14), ("EXA-SW-ROCE", 2)]),

    "T-APP-EXA-LEG-8TH": ("=ROUND(P_EXADATA_8TH*K_EXA_GEN_LEG-3*ROUND(P_EXA_NODE_MID*K_EXA_GEN_LEG,0)-2*P_EXA_SW_UNIT,0)",
                          "Exadata X2/X3/X4 1/8机柜底座 + 计算节点×1(等效) + 存储节点×2(等效) + IB交换机×2",
                          [("EXA-DB-LEG", 1), ("EXA-CELL-LEG", 2), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-LEG-QTR": ("=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_GEN_LEG-5*ROUND(P_EXA_NODE_MID*K_EXA_GEN_LEG,0)-2*P_EXA_SW_UNIT,0)",
                          "Exadata X2/X3/X4 1/4机柜底座 + 计算节点×2 + 存储节点×3 + IB交换机×2",
                          [("EXA-DB-LEG", 2), ("EXA-CELL-LEG", 3), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-LEG-HALF": ("=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_GEN_LEG-11*ROUND(P_EXA_NODE_MID*K_EXA_GEN_LEG,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X2/X3/X4 1/2机柜底座 + 计算节点×4 + 存储节点×7 + IB交换机×2",
                           [("EXA-DB-LEG", 4), ("EXA-CELL-LEG", 7), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXA-LEG-FULL": ("=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_GEN_LEG-22*ROUND(P_EXA_NODE_MID*K_EXA_GEN_LEG,0)-2*P_EXA_SW_UNIT,0)",
                           "Exadata X2/X3/X4 满配机柜底座 + 计算节点×8 + 存储节点×14 + IB交换机×2",
                           [("EXA-DB-LEG", 8), ("EXA-CELL-LEG", 14), ("EXA-SW-ROCE", 2)]),

    # ===== C. 其他数据库一体机（7 模板） =====
    "T-APP-ODA-STD": ("=ROUND(P_ODA_BASE-P_ODA_NODE-120000,0)",
                      "Oracle ODA 单机底座 + 计算节点×1 + 内置 NVMe 盘组×1",
                      [("ODA-NODE", 1), ("ODA-NVME-KIT", 1)]),
    "T-APP-ODA-HA": ("=ROUND(P_ODA_BASE*K_ODA_HA-2*P_ODA_NODE-P_ODA_SHELF,0)",
                     "Oracle ODA HA 底座 + 计算节点×2 + 共享存储柜×1",
                     [("ODA-NODE", 2), ("ODA-STORAGE-SHELF", 1)]),
    "T-APP-ZDLRA": ("=ROUND(P_ZDLRA_BASE-2*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-12*580000-2*P_EXA_SW_UNIT,0)",
                    "Oracle ZDLRA 机柜底座 + 计算节点×2 + 备份存储节点×12 + 交换机×2",
                    [("EXA-DB-MID", 2), ("ZDLRA-CELL", 12), ("EXA-SW-ROCE", 2)]),
    "T-APP-BDA": ("=ROUND(P_BDA_BASE-12*110000-2*P_EXA_SW_UNIT,0)",
                  "Oracle BDA 机柜底座 + 大数据节点×12 + 内部交换机×2",
                  [("BDA-NODE", 12), ("EXA-SW-ROCE", 2)]),
    "T-APP-SUPERCLUSTER": ("=ROUND(P_SUPERCLUSTER-2*1200000-7*ROUND(P_EXA_NODE_MID*K_EXA_GEN_MID,0)-2*P_EXA_SW_UNIT,0)",
                           "Oracle SuperCluster 机柜底座 + SPARC计算节点×2 + Exadata存储节点×7 + 交换机×2",
                           [("SC-SPARC-NODE", 2), ("EXA-CELL-MID", 7), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXALYTICS": ("=ROUND(P_EXALYTICS-2*160000,0)",
                        "Oracle Exalytics 机箱底座 + 大内存分析单元×2TB（可调内存容量）",
                        [("EXALYTICS-MEM-TB", 2)]),
    "T-APP-NETEZZA": ("=ROUND(P_NETEZZA_BASE-7*300000,0)",
                      "IBM Netezza / PureData 机柜与主机底座 + S-Blade(含FPGA)×7",
                      [("NETEZZA-SBLADE", 7)]),

    # ===== D. 中间件一体机 Exalogic（5 模板） =====
    "T-APP-EXALOGIC-8TH": ("=ROUND(P_EXALOGIC_8TH-4*P_EXALOGIC_NODE-P_EXALOGIC_ZFS,0)",
                           "Oracle Exalogic 1/8机柜底座 + 计算节点×4 + ZFS存储×1",
                           [("EXALOGIC-NODE", 4), ("EXALOGIC-ZFS", 1)]),
    "T-APP-EXALOGIC-QTR": ("=ROUND(P_EXALOGIC_8TH*2-8*P_EXALOGIC_NODE-P_EXALOGIC_ZFS-P_EXA_SW_UNIT,0)",
                           "Oracle Exalogic 1/4机柜底座 + 计算节点×8 + ZFS存储×1 + IB交换机×1",
                           [("EXALOGIC-NODE", 8), ("EXALOGIC-ZFS", 1), ("EXA-SW-ROCE", 1)]),
    "T-APP-EXALOGIC-HALF": ("=ROUND(P_EXALOGIC_8TH*4-16*P_EXALOGIC_NODE-P_EXALOGIC_ZFS-2*P_EXA_SW_UNIT,0)",
                            "Oracle Exalogic 1/2机柜底座 + 计算节点×16 + ZFS存储×1 + IB交换机×2",
                            [("EXALOGIC-NODE", 16), ("EXALOGIC-ZFS", 1), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXALOGIC-FULL": ("=ROUND(P_EXALOGIC_8TH*8-30*P_EXALOGIC_NODE-2*P_EXALOGIC_ZFS-2*P_EXA_SW_UNIT,0)",
                            "Oracle Exalogic 满配机柜底座 + 计算节点×30 + ZFS存储×2 + IB交换机×2",
                            [("EXALOGIC-NODE", 30), ("EXALOGIC-ZFS", 2), ("EXA-SW-ROCE", 2)]),
    "T-APP-EXALOGIC-MULTI": ("=ROUND(P_EXALOGIC_8TH*16-60*P_EXALOGIC_NODE-4*P_EXALOGIC_ZFS-4*P_EXA_SW_UNIT,0)",
                             "Oracle Exalogic 多机柜底座 + 计算节点×60 + ZFS存储×4 + IB交换机×4",
                             [("EXALOGIC-NODE", 60), ("EXALOGIC-ZFS", 4), ("EXA-SW-ROCE", 4)]),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        classes = ("大型机", "数据库一体机", "中间件一体机")
        devs = db.query(ServerDevice).filter(ServerDevice.machine_class.in_(classes)).order_by(ServerDevice.id).all()
        ctx_before = build_context(db)
        before_prices = {d.id: ctx_before.compute_device(d).get("reference_price") for d in devs}

        # 1. Insert params (idempotent)
        max_psort = db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0
        added_params = 0
        seen_secs = {
            r[0] for r in db.query(ServerPricingParam.section).filter(ServerPricingParam.is_section.is_(True)).all()
        }
        for sec, name, label, val, note in PARAMS:
            if sec not in seen_secs:
                max_psort += 1
                db.add(ServerPricingParam(sort_order=max_psort, is_section=True, section=sec, label=sec))
                seen_secs.add(sec)
            if db.query(ServerPricingParam).filter_by(name=name).first() is None:
                max_psort += 1
                db.add(ServerPricingParam(
                    sort_order=max_psort,
                    is_section=False,
                    section=sec,
                    name=name,
                    label=label,
                    value=val,
                    note=note,
                ))
                added_params += 1

        # 2. Insert parts (idempotent)
        max_part_sort = db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0
        added_parts = 0
        for pn, pcls, psub, desc, kparam, pform in PARTS:
            if db.query(ServerPricingPart).filter_by(pn=pn).first() is None:
                max_part_sort += 1
                db.add(ServerPricingPart(
                    sort_order=max_part_sort,
                    pn=pn,
                    part_class=pcls,
                    part_subclass=psub,
                    description=desc,
                    key_param=kparam,
                    price_formula=pform,
                    price_type="推算待校准",
                    price_nature="估算价",
                    price_source=TAG,
                    price_date="2026-11-26",
                ))
                added_parts += 1

        # 3. Update 51 templates & upsert BOM rows (idempotent)
        max_bom_sort = db.query(func.max(ServerPricingBom.sort_order)).scalar() or 0
        updated_tpls = 0
        added_boms = 0
        for tid, (bform, std_cfg, bom_lines) in TEMPLATE_BOMS.items():
            tpl = db.query(ServerPricingTemplate).filter_by(template_id=tid).first()
            if tpl is None:
                raise SystemExit(f"模板不存在: {tid}")
            if tpl.base_formula != bform or tpl.standard_config != std_cfg:
                tpl.base_formula = bform
                tpl.standard_config = std_cfg
                tpl.note = TAG
                updated_tpls += 1

            existing_boms = {
                b.pn: b for b in db.query(ServerPricingBom).filter_by(template_id=tid).all()
            }
            for pn, qty in bom_lines:
                if pn not in existing_boms:
                    max_bom_sort += 1
                    db.add(ServerPricingBom(
                        sort_order=max_bom_sort,
                        template_id=tid,
                        pn=pn,
                        qty=float(qty),
                    ))
                    added_boms += 1
                elif existing_boms[pn].qty != float(qty):
                    existing_boms[pn].qty = float(qty)
                    added_boms += 1

        db.flush()
        ctx_after = build_context(db)

        diffs = []
        by_cls = {}
        for d in devs:
            r = ctx_after.compute_device(d)
            ref = r.get("reference_price")
            base_p = r.get("base_price") or 0.0
            other_p = r.get("other_price") or 0.0
            if base_p <= 0 or other_p <= 0:
                raise SystemExit(f"拆分异常(底座或组件非正): {d.model} ({d.template_id}) base={base_p} other={other_p}")
            if ref != before_prices[d.id]:
                diffs.append((d.model, d.template_id, before_prices[d.id], ref))
            rec = by_cls.setdefault(d.machine_class, [0, 0.0, 0.0])
            rec[0] += 1
            rec[1] += base_p
            rec[2] += other_p

        if diffs:
            raise SystemExit(f"参考价与原锚价存在差异 ({len(diffs)}台): {diffs[:5]}")

        # Dynamic quote-trial checks:
        # 1) IBM z16 A02: 24 cores -> 40 cores (+16 * 50,000 = +800,000)
        z16 = next(d for d in devs if d.model == "IBM z16 A02")
        q_z16 = ctx_after.compute_device(
            z16,
            extra_adjustments=[SimpleNamespace(action="改数量", pn="MF-PU-CORE", new_pn=None, qty=40.0, reason="试算")],
        )["reference_price"]
        assert q_z16 == 4300000.0, f"z16 调核试算异常: {q_z16}"

        # 2) Exadata X10M 1/4: 2 DB + 3 Cell -> 3 DB + 5 Cell (+3 * 483,000 = +1,449,000)
        exa = next(d for d in devs if d.model == "EXADATA X10M 1/4配置")
        q_exa = ctx_after.compute_device(
            exa,
            extra_adjustments=[
                SimpleNamespace(action="改数量", pn="EXA-DB-NEW", new_pn=None, qty=3.0, reason="试算"),
                SimpleNamespace(action="改数量", pn="EXA-CELL-NEW", new_pn=None, qty=5.0, reason="试算"),
            ],
        )["reference_price"]
        assert q_exa == before_prices[exa.id] + 3 * 483000.0, f"Exadata 弹性节点试算异常: {q_exa} vs {before_prices[exa.id]}"

        print(f"第二阶段 BOM 拆分：新增参数 {added_params} 个、新增部件 {added_parts} 个、更新模板 {updated_tpls} 个、新增/更新 BOM {added_boms} 行")
        for cls in classes:
            cnt, bsum, osum = by_cls[cls]
            print(f"  - {cls} ({cnt} 台): 底座合计 {bsum:,.0f} + 组件合计 {osum:,.0f} = 合计 {bsum+osum:,.0f} 元（与原锚价 0 差异）")
        print(f"动态调价验证1（大型机）：IBM z16 A02 核数 24 → 40，参考价 3,500,000 → {q_z16:,.0f} 元（+800,000）")
        print(f"动态调价验证2（Exadata）：EXADATA X10M 1/4 弹性扩展为 3计算+5存储，参考价 {before_prices[exa.id]:,.0f} → {q_exa:,.0f} 元（+1,449,000）")

        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

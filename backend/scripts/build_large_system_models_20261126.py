"""步骤三：建立大型机（20）、整机柜（19）、数据库与中间件一体机（86）专属定价模型（2026-11-26）。

共 125 台全部接入公式联动计价体系：
- 推算规则新增 3 个参数分组（共 35 个命名参数）
- 标准配置模板新增 52 个专属模板（T-MF-* / T-RACK-* / T-APP-*，socket=0S，证据口径「推算待校准」）
- 125 台设备自动归属对应模板，全部可联动重算且不重复乘 x86 品牌系数

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/build_large_system_models_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice,
    ServerPricingParam,
    ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 大型机/整机柜/数据库一体机步骤三建模"

# (section, name, label, value, formula, note)
PARAMS = [
    # --- 大型机 ---
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "P_MF_SINGLE", "大型机单框硬件基准（元）", 3500000.0, None, "以 IBM z16 A02 单框为锚点，约 $45-50 万含税等效，不含软件许可"),
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "K_MF_MULTI", "大型机多框旗舰系数", 2.8, None, "多框旗舰（如 z16 A01 / z15 T01）相对单框系数"),
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "K_MF_RACK", "大型机机架安装型系数", 0.75, None, "机架安装型（如 z16 AGZ）相对单框系数"),
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "K_MF_LINUXONE", "LinuxONE 硬件系数", 0.85, None, "同代同框型 LinuxONE 相对全功能 IBM Z 系数"),
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "K_MF_Z16", "大型机代际系数（z16）", 1.0, None, "2022-2023 Telum 架构"),
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "K_MF_Z15", "大型机代际系数（z15）", 0.9, None, "2019-2020"),
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "K_MF_Z14", "大型机代际系数（z14）", 0.8, None, "2017-2018"),
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "K_MF_Z13", "大型机代际系数（z13）", 0.7, None, "2015-2016"),
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "K_MF_Z12", "大型机代际系数（zEC12/zBC12）", 0.6, None, "2012-2013"),
    ("大型机定价（D-065，上市新品硬件口径，推算待校准）", "K_MF_Z11", "大型机代际系数（z196/z114）", 0.5, None, "2010-2011"),

    # --- 整机柜 ---
    ("整机柜定价（D-065，标配整柜硬件口径，推算待校准）", "P_RACK_GEN_BASE", "通用整机柜入门基准（元）", 500000.0, None, "42U 通用整机柜入门档（如浪潮 SR4200 / SR4.5）"),
    ("整机柜定价（D-065，标配整柜硬件口径，推算待校准）", "K_RACK_GEN_MID", "通用整机柜中端系数", 2.0, None, "中端整机柜（如 ORS3000S / G2，约 100 万）"),
    ("整机柜定价（D-065，标配整柜硬件口径，推算待校准）", "K_RACK_GEN_HIGH", "通用整机柜高端/液冷系数", 4.0, None, "高端/液冷整机柜（如 ORS6000S / S30000 / FusionPoD 600·720，约 200 万）"),
    ("整机柜定价（D-065，标配整柜硬件口径，推算待校准）", "P_RACK_AI_NO_GPU", "AI 整机柜不含卡平台基准（元）", 1500000.0, None, "AI 整机柜不含 GPU 卡平台（如浪潮 SR-AI、超聚变 FusionPoD for AI）"),
    ("整机柜定价（D-065，标配整柜硬件口径，推算待校准）", "P_RACK_ASCEND_POD", "昇腾单柜 AI 集群基准（元）", 10000000.0, None, "47U 单柜昇腾集群（Atlas 900 PoD / PoD Lite / A2 PoD / OceanAI 900A2）"),
    ("整机柜定价（D-065，标配整柜硬件口径，推算待校准）", "P_RACK_ASCEND_CLU", "昇腾多机柜超节点集群基准（元）", 160000000.0, None, "多机柜昇腾超算集群（Atlas 900 AI集群 16 柜 / CloudMatrix 384）"),
    ("整机柜定价（D-065，标配整柜硬件口径，推算待校准）", "P_GB200_NVL72_USD", "NVIDIA GB200 NVL72 基准（美元）", 3000000.0, None, "行业公开价 $280-300 万美元，乘汇率与增值税自动联动"),
    ("整机柜定价（D-065，标配整柜硬件口径，推算待校准）", "K_GB300_NVL72", "NVIDIA GB300 NVL72 相对系数", 1.2, None, "Blackwell Ultra NVL72 相对 GB200 系数"),
    ("整机柜定价（D-065，标配整柜硬件口径，推算待校准）", "P_DGX_SUPERPOD_USD", "NVIDIA DGX SuperPOD 入门集群（美元）", 10000000.0, None, "多机柜交钥匙 AI 超算集群基准（美元）"),

    # --- 数据库与中间件一体机 ---
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "P_EXADATA_8TH", "Oracle Exadata 1/8 机柜硬件基准（元）", 2600000.0, None, "对标 Oracle Engineered Systems 官方目录价 $32-37 万（X8M/X9M 双路标准）"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "K_EXA_QTR", "Exadata 1/4 机柜系数", 1.6, None, "相对 1/8 机柜"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "K_EXA_HALF", "Exadata 1/2 机柜系数", 2.8, None, "相对 1/8 机柜"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "K_EXA_FULL", "Exadata 满配机柜系数", 4.6, None, "相对 1/8 机柜"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "K_EXA_8S", "Exadata 八路节点版（X*-8）系数", 1.3, None, "八路数据库节点版相对双路版加成"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "K_EXA_GEN_NEW", "Exadata 代际系数（X10M/X11M）", 1.15, None, "EPYC 9004/9005 新一代"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "K_EXA_GEN_MID", "Exadata 代际系数（X8/X8M/X9M）", 1.0, None, "主力存量代际"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "K_EXA_GEN_OLD", "Exadata 代际系数（X5/X6/X7）", 0.7, None, "早期可扩展/E5 v3·v4 代际"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "K_EXA_GEN_LEG", "Exadata 代际系数（X2/X3/X4）", 0.45, None, "经典老代际"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "P_ODA_BASE", "Oracle ODA 单机基准（元）", 650000.0, None, "对标 ODA 官方目录价 $4-6.8 万及库内历史价"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "K_ODA_HA", "Oracle ODA 双节点 HA 系数", 1.65, None, "HA 高可用版相对单机版"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "P_EXALOGIC_8TH", "Oracle Exalogic 1/8 机柜基准（元）", 900000.0, None, "中间件一体机 1/8 机柜（1/4=×2、1/2=×4、满配=×8、多机柜=×16）"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "P_ZDLRA_BASE", "Oracle ZDLRA 备份一体机整柜（元）", 9000000.0, None, "ZDLRA X7/X8 硬件整柜基准"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "P_BDA_BASE", "Oracle BDA 大数据一体机（元）", 1800000.0, None, "Big Data Appliance X6-2/X7-2 基准"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "P_SUPERCLUSTER", "Oracle SuperCluster / PCA（元）", 6500000.0, None, "SuperCluster M8 / SPARC SuperCluster / PCA X5-2 基准"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "P_EXALYTICS", "Oracle Exalytics 内存分析一体机（元）", 450000.0, None, "Exalytics X3-4 / X6-4 / T5-8 基准"),
    ("数据库与中间件一体机定价（D-065，硬件市场价不含商业软件许可）", "P_NETEZZA_BASE", "IBM Netezza / PureData 数仓一体机（元）", 2500000.0, None, "IBM NPS / PureData N3001 / N2002 基准整柜"),
]

# (template_id, form, base_formula, standard_config)
TEMPLATES = [
    # 大型机
    ("T-MF-Z16-M", "大型机多框", "=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z16,0)", "IBM z16 多框硬件基准"),
    ("T-MF-Z16-S", "大型机单框", "=ROUND(P_MF_SINGLE*K_MF_Z16,0)", "IBM z16 单框硬件基准"),
    ("T-MF-Z16-R", "大型机机架", "=ROUND(P_MF_SINGLE*K_MF_RACK*K_MF_Z16,0)", "IBM z16 机架安装型硬件基准"),
    ("T-MF-Z15-M", "大型机多框", "=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z15,0)", "IBM z15 多框硬件基准"),
    ("T-MF-Z15-S", "大型机单框", "=ROUND(P_MF_SINGLE*K_MF_Z15,0)", "IBM z15 单框硬件基准"),
    ("T-MF-Z14-M", "大型机多框", "=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z14,0)", "IBM z14 多框硬件基准"),
    ("T-MF-Z14-S", "大型机单框", "=ROUND(P_MF_SINGLE*K_MF_Z14,0)", "IBM z14 单框硬件基准"),
    ("T-MF-Z13-M", "大型机多框", "=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z13,0)", "IBM z13 多框硬件基准"),
    ("T-MF-Z13-S", "大型机单框", "=ROUND(P_MF_SINGLE*K_MF_Z13,0)", "IBM z13s 单框硬件基准"),
    ("T-MF-Z12-M", "大型机多框", "=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z12,0)", "IBM zEC12 多框硬件基准"),
    ("T-MF-Z12-S", "大型机单框", "=ROUND(P_MF_SINGLE*K_MF_Z12,0)", "IBM zBC12 单框硬件基准"),
    ("T-MF-Z11-M", "大型机多框", "=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z11,0)", "IBM z196 多框硬件基准"),
    ("T-MF-Z11-S", "大型机单框", "=ROUND(P_MF_SINGLE*K_MF_Z11,0)", "IBM z114 单框硬件基准"),
    ("T-MF-L1-Z16-M", "LinuxONE多框", "=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z16*K_MF_LINUXONE,0)", "IBM LinuxONE Emperor 4 多框"),
    ("T-MF-L1-Z16-S", "LinuxONE单框", "=ROUND(P_MF_SINGLE*K_MF_Z16*K_MF_LINUXONE,0)", "IBM LinuxONE Rockhopper 4 单框"),
    ("T-MF-L1-Z15-M", "LinuxONE多框", "=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z15*K_MF_LINUXONE,0)", "IBM LinuxONE III LT1 多框"),
    ("T-MF-L1-Z15-S", "LinuxONE单框", "=ROUND(P_MF_SINGLE*K_MF_Z15*K_MF_LINUXONE,0)", "IBM LinuxONE III LT2 单框"),
    ("T-MF-L1-Z14-M", "LinuxONE多框", "=ROUND(P_MF_SINGLE*K_MF_MULTI*K_MF_Z14*K_MF_LINUXONE,0)", "IBM LinuxONE Emperor II 多框"),
    ("T-MF-L1-Z14-S", "LinuxONE单框", "=ROUND(P_MF_SINGLE*K_MF_Z14*K_MF_LINUXONE,0)", "IBM LinuxONE Rockhopper II 单框"),

    # 整机柜
    ("T-RACK-GEN-E", "通用整机柜(入门)", "=ROUND(P_RACK_GEN_BASE,0)", "42U 通用整机柜入门档（SR4200/SR4.5）"),
    ("T-RACK-GEN-M", "通用整机柜(中端)", "=ROUND(P_RACK_GEN_BASE*K_RACK_GEN_MID,0)", "42U 通用整机柜中端档（ORS3000S）"),
    ("T-RACK-GEN-H", "通用整机柜(高端)", "=ROUND(P_RACK_GEN_BASE*K_RACK_GEN_HIGH,0)", "42U 高端/液冷整机柜（ORS6000S/S30000/FusionPoD）"),
    ("T-RACK-AI-BASE", "AI整机柜(不含卡)", "=ROUND(P_RACK_AI_NO_GPU,0)", "42U AI 整机柜平台不含卡（SR-AI/FusionPoD for AI）"),
    ("T-RACK-ASCEND-POD", "昇腾AI整机柜", "=ROUND(P_RACK_ASCEND_POD,0)", "47U 单柜昇腾 AI 集群（Atlas 900 PoD 等）"),
    ("T-RACK-ASCEND-CLU", "昇腾超节点集群", "=ROUND(P_RACK_ASCEND_CLU,0)", "多机柜昇腾超算集群（Atlas 900 AI集群/CloudMatrix 384）"),
    ("T-RACK-NV-GB200", "NVIDIA液冷整机柜", "=ROUND(P_GB200_NVL72_USD*FX_USD*K_VAT,0)", "NVIDIA GB200 NVL72 液冷整机柜"),
    ("T-RACK-NV-GB300", "NVIDIA液冷整机柜", "=ROUND(P_GB200_NVL72_USD*K_GB300_NVL72*FX_USD*K_VAT,0)", "NVIDIA GB300 NVL72 液冷整机柜"),
    ("T-RACK-NV-SUPERPOD", "NVIDIA多柜集群", "=ROUND(P_DGX_SUPERPOD_USD*FX_USD*K_VAT,0)", "NVIDIA DGX SuperPOD 多机柜 AI 集群"),

    # 数据库一体机 - Exadata (NEW/MID/OLD/LEG x 8TH/QTR/HALF/FULL + 8S)
    ("T-APP-EXA-NEW-8TH", "Exadata(新代1/8)", "=ROUND(P_EXADATA_8TH*K_EXA_GEN_NEW,0)", "Exadata X10M/X11M 1/8 机柜"),
    ("T-APP-EXA-NEW-QTR", "Exadata(新代1/4)", "=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_GEN_NEW,0)", "Exadata X10M/X11M 1/4 机柜"),
    ("T-APP-EXA-NEW-HALF", "Exadata(新代1/2)", "=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_GEN_NEW,0)", "Exadata X10M/X11M 1/2 机柜"),
    ("T-APP-EXA-NEW-FULL", "Exadata(新代满配)", "=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_GEN_NEW,0)", "Exadata X10M/X11M 满配机柜"),

    ("T-APP-EXA-MID-8TH", "Exadata(中代1/8)", "=ROUND(P_EXADATA_8TH*K_EXA_GEN_MID,0)", "Exadata X8/X8M/X9M-2 1/8 机柜"),
    ("T-APP-EXA-MID-QTR", "Exadata(中代1/4)", "=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_GEN_MID,0)", "Exadata X8/X8M/X9M-2 1/4 机柜"),
    ("T-APP-EXA-MID-HALF", "Exadata(中代1/2)", "=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_GEN_MID,0)", "Exadata X8/X8M/X9M-2 1/2 机柜"),
    ("T-APP-EXA-MID-FULL", "Exadata(中代满配)", "=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_GEN_MID,0)", "Exadata X8/X8M/X9M-2 满配机柜"),

    ("T-APP-EXA8-MID-8TH", "Exadata8路(1/8)", "=ROUND(P_EXADATA_8TH*K_EXA_8S*K_EXA_GEN_MID,0)", "Exadata X9M-8 1/8 机柜"),
    ("T-APP-EXA8-MID-QTR", "Exadata8路(1/4)", "=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_8S*K_EXA_GEN_MID,0)", "Exadata X9M-8 1/4 机柜"),
    ("T-APP-EXA8-MID-HALF", "Exadata8路(1/2)", "=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_8S*K_EXA_GEN_MID,0)", "Exadata X9M-8 1/2 机柜"),
    ("T-APP-EXA8-MID-FULL", "Exadata8路(满配)", "=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_8S*K_EXA_GEN_MID,0)", "Exadata X9M-8 满配机柜"),

    ("T-APP-EXA-OLD-8TH", "Exadata(老代1/8)", "=ROUND(P_EXADATA_8TH*K_EXA_GEN_OLD,0)", "Exadata X5/X6/X7 1/8 机柜"),
    ("T-APP-EXA-OLD-QTR", "Exadata(老代1/4)", "=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_GEN_OLD,0)", "Exadata X5/X6/X7 1/4 机柜"),
    ("T-APP-EXA-OLD-HALF", "Exadata(老代1/2)", "=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_GEN_OLD,0)", "Exadata X5/X6/X7 1/2 机柜"),
    ("T-APP-EXA-OLD-FULL", "Exadata(老代满配)", "=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_GEN_OLD,0)", "Exadata X5/X6/X7 满配机柜"),

    ("T-APP-EXA-LEG-8TH", "Exadata(早期1/8)", "=ROUND(P_EXADATA_8TH*K_EXA_GEN_LEG,0)", "Exadata X2/X3/X4 1/8 机柜"),
    ("T-APP-EXA-LEG-QTR", "Exadata(早期1/4)", "=ROUND(P_EXADATA_8TH*K_EXA_QTR*K_EXA_GEN_LEG,0)", "Exadata X2/X3/X4 1/4 机柜"),
    ("T-APP-EXA-LEG-HALF", "Exadata(早期1/2)", "=ROUND(P_EXADATA_8TH*K_EXA_HALF*K_EXA_GEN_LEG,0)", "Exadata X2/X3/X4 1/2 机柜"),
    ("T-APP-EXA-LEG-FULL", "Exadata(早期满配)", "=ROUND(P_EXADATA_8TH*K_EXA_FULL*K_EXA_GEN_LEG,0)", "Exadata X2/X3/X4 满配机柜"),

    # 其他数据库/中间件一体机
    ("T-APP-ODA-STD", "ODA单机", "=ROUND(P_ODA_BASE,0)", "Oracle Database Appliance 单机 2U"),
    ("T-APP-ODA-HA", "ODA双节点HA", "=ROUND(P_ODA_BASE*K_ODA_HA,0)", "Oracle Database Appliance HA 高可用"),
    ("T-APP-ZDLRA", "ZDLRA备份整柜", "=ROUND(P_ZDLRA_BASE,0)", "Oracle ZDLRA 备份一体机整柜"),
    ("T-APP-BDA", "BDA大数据一体机", "=ROUND(P_BDA_BASE,0)", "Oracle Big Data Appliance"),
    ("T-APP-SUPERCLUSTER", "SuperCluster/PCA", "=ROUND(P_SUPERCLUSTER,0)", "Oracle SuperCluster / PCA 工程系统"),
    ("T-APP-EXALYTICS", "Exalytics分析机", "=ROUND(P_EXALYTICS,0)", "Oracle Exalytics 内存分析一体机"),
    ("T-APP-NETEZZA", "Netezza数仓一体机", "=ROUND(P_NETEZZA_BASE,0)", "IBM Netezza / PureData 数仓一体机"),

    ("T-APP-EXALOGIC-8TH", "Exalogic(1/8)", "=ROUND(P_EXALOGIC_8TH,0)", "Oracle Exalogic 1/8 机柜（4 节点）"),
    ("T-APP-EXALOGIC-QTR", "Exalogic(1/4)", "=ROUND(P_EXALOGIC_8TH*2,0)", "Oracle Exalogic 1/4 机柜（8 节点）"),
    ("T-APP-EXALOGIC-HALF", "Exalogic(1/2)", "=ROUND(P_EXALOGIC_8TH*4,0)", "Oracle Exalogic 1/2 机柜（16 节点）"),
    ("T-APP-EXALOGIC-FULL", "Exalogic(满配)", "=ROUND(P_EXALOGIC_8TH*8,0)", "Oracle Exalogic 满配机柜（30 节点）"),
    ("T-APP-EXALOGIC-MULTI", "Exalogic(多机柜)", "=ROUND(P_EXALOGIC_8TH*16,0)", "Oracle Exalogic 多机柜集群"),
]


def _assign_template(d: ServerDevice) -> str:
    m = (d.model or "").strip()
    u = m.upper()
    cls = d.machine_class

    if cls == "大型机":
        if "LINUXONE" in u:
            if "EMPEROR 4" in u:
                return "T-MF-L1-Z16-M"
            if "ROCKHOPPER 4" in u:
                return "T-MF-L1-Z16-S"
            if "LT1" in u:
                return "T-MF-L1-Z15-M"
            if "III" in u:
                return "T-MF-L1-Z15-S"
            if "EMPEROR II" in u:
                return "T-MF-L1-Z14-M"
            if "ROCKHOPPER II" in u:
                return "T-MF-L1-Z14-S"
        if "Z16 A01" in u:
            return "T-MF-Z16-M"
        if "Z16 A02" in u:
            return "T-MF-Z16-S"
        if "Z16 AGZ" in u:
            return "T-MF-Z16-R"
        if "Z15 T01" in u:
            return "T-MF-Z15-M"
        if "Z15 T02" in u:
            return "T-MF-Z15-S"
        if "Z14 ZR1" in u:
            return "T-MF-Z14-S"
        if "Z14" in u:
            return "T-MF-Z14-M"
        if "Z13S" in u:
            return "T-MF-Z13-S"
        if "Z13" in u:
            return "T-MF-Z13-M"
        if "ZEC12" in u:
            return "T-MF-Z12-M"
        if "ZBC12" in u:
            return "T-MF-Z12-S"
        if "Z196" in u:
            return "T-MF-Z11-M"
        if "Z114" in u:
            return "T-MF-Z11-S"
        raise ValueError(f"未匹配的大型机型号: {m}")

    if cls == "整机柜":
        if "GB200" in u:
            return "T-RACK-NV-GB200"
        if "GB300" in u:
            return "T-RACK-NV-GB300"
        if "SUPERPOD" in u:
            return "T-RACK-NV-SUPERPOD"
        if "AI集群" in m or "CLOUDMATRIX" in u:
            return "T-RACK-ASCEND-CLU"
        if "ATLAS 900" in u or "POD LITE" in u or "OCEANAI 900" in u:
            return "T-RACK-ASCEND-POD"
        if "SR-AI" in u or "FUSIONPOD FOR AI" in u:
            return "T-RACK-AI-BASE"
        if "SR4200" in u or "SR4.5" in u:
            return "T-RACK-GEN-E"
        if "ORS3000" in u:
            return "T-RACK-GEN-M"
        if "ORS6000" in u or "S30000" in u or "FUSIONPOD" in u:
            return "T-RACK-GEN-H"
        raise ValueError(f"未匹配的整机柜型号: {m}")

    if cls == "数据库一体机":
        if "NETEZZA" in u or "PUREDATA" in u:
            return "T-APP-NETEZZA"
        if "DATABASE APPLIANCE" in u or "ODA" in u:
            return "T-APP-ODA-HA" if "HA" in u else "T-APP-ODA-STD"
        if "ZDLRA" in u:
            return "T-APP-ZDLRA"
        if "BDA" in u:
            return "T-APP-BDA"
        if "SUPERCLUSTER" in u or "PCA " in u:
            return "T-APP-SUPERCLUSTER"
        if "EXALYTICS" in u:
            return "T-APP-EXALYTICS"
        if "EXADATA" in u:
            # size
            if "1/8" in m:
                sz = "8TH"
            elif "1/4" in m:
                sz = "QTR"
            elif "1/2" in m:
                sz = "HALF"
            else:
                sz = "FULL"
            # gen & 8s
            if re.search(r"X(10|11)M", u):
                return f"T-APP-EXA-NEW-{sz}"
            if "X9M-8" in u:
                return f"T-APP-EXA8-MID-{sz}"
            if re.search(r"X(8|8M|9M)", u):
                return f"T-APP-EXA-MID-{sz}"
            if re.search(r"X[567]", u):
                return f"T-APP-EXA-OLD-{sz}"
            return f"T-APP-EXA-LEG-{sz}"
        raise ValueError(f"未匹配的数据库一体机型号: {m}")

    if cls == "中间件一体机":
        if "多机柜" in m or "240+" in m:
            return "T-APP-EXALOGIC-MULTI"
        if "1/8" in m:
            return "T-APP-EXALOGIC-8TH"
        if "1/4" in m:
            return "T-APP-EXALOGIC-QTR"
        if "1/2" in m:
            return "T-APP-EXALOGIC-HALF"
        return "T-APP-EXALOGIC-FULL"

    raise ValueError(f"不支持的类别: {cls} / {m}")


def _append(note: str | None, extra: str) -> str:
    if TAG in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        # 1. Insert params (idempotent: do not overwrite if already exists)
        max_psort = db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0
        added_params = 0
        seen_sections = {
            r[0] for r in db.query(ServerPricingParam.section).filter(ServerPricingParam.is_section.is_(True)).all()
        }
        for section, name, label, val, formula, note in PARAMS:
            if section not in seen_sections:
                max_psort += 1
                db.add(ServerPricingParam(sort_order=max_psort, is_section=True, section=section, label=section))
                seen_sections.add(section)
            if db.query(ServerPricingParam).filter_by(name=name).first() is None:
                max_psort += 1
                db.add(ServerPricingParam(
                    sort_order=max_psort,
                    is_section=False,
                    section=section,
                    name=name,
                    label=label,
                    value=val,
                    formula=formula,
                    note=note,
                ))
                added_params += 1

        # 2. Insert templates (idempotent)
        max_tsort = db.query(func.max(ServerPricingTemplate.sort_order)).scalar() or 0
        added_tpls = 0
        for tid, form, base_formula, std_cfg in TEMPLATES:
            if db.query(ServerPricingTemplate).filter_by(template_id=tid).first() is None:
                max_tsort += 1
                db.add(ServerPricingTemplate(
                    sort_order=max_tsort,
                    template_id=tid,
                    form=form,
                    socket="0S",
                    base_generation="通用",
                    evidence="推算待校准",
                    unit="台",
                    standard_config=std_cfg,
                    base_formula=base_formula,
                    note=TAG,
                ))
                added_tpls += 1

        # 3. Assign templates to all 125 devices
        target_classes = ("大型机", "整机柜", "数据库一体机", "中间件一体机")
        devs = db.query(ServerDevice).filter(ServerDevice.machine_class.in_(target_classes)).order_by(ServerDevice.id).all()
        updated_devs = 0
        for d in devs:
            tid = _assign_template(d)
            if d.template_id != tid or TAG not in (d.correction_note or ""):
                d.template_id = tid
                d.correction_note = _append(d.correction_note, f"{TAG}：归属专属模板 {tid}")
                updated_devs += 1

        db.flush()
        ctx = build_context(db)

        summary = {}
        for d in devs:
            res = ctx.compute_device(d)
            ref = res.get("reference_price")
            if ref is None or ref <= 0:
                raise SystemExit(f"设备 id={d.id} ({d.model}) 模板 {d.template_id} 算不出参考价: {res.get('price_basis')} / {res.get('warnings')}")
            if res.get("brand_coefficient") != 1.0:
                raise SystemExit(f"设备 id={d.id} ({d.model}) 品牌系数不是 1.0: {res.get('brand_coefficient')}")
            rec = summary.setdefault(d.machine_class, [0, 0.0, []])
            rec[0] += 1
            rec[1] += ref
            if len(rec[2]) < 4:
                rec[2].append(f"{d.model}={ref:,.0f}")

        print(f"步骤三建模：新增参数 {added_params} 个、新增模板 {added_tpls} 个、更新设备 {updated_devs} 台（总计 {len(devs)} 台全已自动计价）：")
        for cls in target_classes:
            cnt, total, ex = summary.get(cls, [0, 0.0, []])
            print(f"  - {cls}: {cnt} 台 | 合计 {total:,.0f} 元 | 示例: {', '.join(ex)}")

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

"""NetApp AFF A/C 全闪系列（13 台）：厂商真实部件库 + 型号自有标准/满配 BOM + 待采价格清单导出（D-067）。

覆盖 STO-00014 ~ STO-00026 全部 13 台 NetApp AFF 机型：
AFF A150 / A200 / A220 / A250 / A300 / A320 / A400 / A700 / A700s / A800 / A900 / C190 / C250

遵循口径：
1. 全按厂商真实机箱/外置盘框（DS224C/NS224）/细分控制器（含官方板载内存+NVRAM+板载口）/PCIe主机卡建件，
   通用 SSD/NVMe 盘复用 STO-SSD-SAS384 / STO-SSD-NVME384；
2. 彻底移出通用缓存条 STO-CACHE-32G；
3. 过渡阶段按既有参数公式推算（D 级待校准，apply_brand_coef=False），同步导出
   `pilot/存储部件库_NetApp_AFF系列待采价格清单_20261128.xlsx`，采回真实官方 PN 目录价后乘 P_STO_CONV_LIST 替换。
4. 100% 幂等。
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceBom,
    StoragePricingParam,
    StoragePricingPart,
)
from app.storage_pricing.engine import load_storage_context

SECTION_NAME = "NetApp AFF全闪真实部件（推算待校准）"
EXPORT_XLSX = Path(__file__).resolve().parents[2] / "pilot" / "存储部件库_NetApp_AFF系列待采价格清单_20261128.xlsx"

AFF_PARAMS = [
    # 8 个真实机箱 + 2 个外置全闪盘框
    ("P_NTAP_FRM_AFF_2U24_SAS",  "AFF 2U24 SAS一体化机箱",   "=P_STO_FRM_AFA_E*1.15",  "D级过渡：A150/A200/A220/C190 共用 2U24 SAS 机箱"),
    ("P_NTAP_FRM_AFF_2U24_NVME", "AFF 2U24 NVMe一体化机箱",  "=P_STO_FRM_AFA_M*1.15",  "D级过渡：A250/C250 共用 2U24 NVMe 机箱"),
    ("P_NTAP_FRM_AFF_3U_HEAD",   "AFF 3U无内置盘双控机头框", "=P_STO_FRM_AFA_M*1.20",  "D级过渡：A300 3U 机头框（需外接DS224C）"),
    ("P_NTAP_FRM_AFF_2U_HEAD",   "AFF 2U无内置盘NVMe机头框", "=P_STO_FRM_AFA_M*1.30",  "D级过渡：A320 2U NVMe 机头框（需外接NS224）"),
    ("P_NTAP_FRM_AFF_4U_HEAD",   "AFF 4U双控机头框(8 PCIe)", "=P_STO_FRM_AFA_H*1.15",  "D级过渡：A400 4U 机头框（8×PCIe槽）"),
    ("P_NTAP_FRM_AFF_4U24_S",    "AFF A700s 4U24一体化机箱", "=P_STO_FRM_AFA_H*1.35",  "D级过渡：A700s 4U24 高密全闪机箱"),
    ("P_NTAP_FRM_AFF_4U48_NVME", "AFF A800 4U48 NVMe旗舰框", "=P_STO_EFRM_AFA_ENT*1.20","D级过渡：A800 4U48 全NVMe 旗舰机箱"),
    ("P_NTAP_FRM_AFF_8U_MOD",    "AFF 8U旗舰模块化机箱",     "=P_STO_EFRM_AFA_ENT*1.35","D级过渡：A700/A900 8U 模块化旗舰机箱"),
    ("P_NTAP_SHF_DS224C",        "NetApp DS224C 2U24 SAS盘框","=P_STO_JBOD24*1.15",     "D级过渡：2U24 12Gb SAS 扩展盘框（含双IOM12）"),
    ("P_NTAP_SHF_NS224",         "NetApp NS224 2U24 NVMe盘框","=P_STO_JBOD_ENT*1.15",   "D级过渡：2U24 端到端NVMe 扩展盘框（含双NSM100）"),
    # 13 个细分控制器（集成官方内存+NVRAM+板载口，取消通用缓存条）
    ("P_NTAP_CTL_AFF_C190",  "AFF C190 单控制器(32GB/控)",   "=P_STO_CTL_MOD_AFA_E*1.05", "D级过渡：双控64GB RAM+8GB NVRAM，固定入门套装不可扩框"),
    ("P_NTAP_CTL_AFF_A200",  "AFF A200 单控制器(32GB/控)",   "=P_STO_CTL_MOD_AFA_E*1.12", "D级过渡：2017款，双控64GB RAM+8GB NVRAM，固定板载UTA2"),
    ("P_NTAP_CTL_AFF_A220",  "AFF A220 单控制器(32GB/控)",   "=P_STO_CTL_MOD_AFA_E*1.18", "D级过渡：2018款，双控64GB RAM+8GB NVRAM，12Gb SAS升级"),
    ("P_NTAP_CTL_AFF_A150",  "AFF A150 单控制器(32GB/控)",   "=P_STO_CTL_MOD_AFA_E*1.22", "D级过渡：2023款，双控64GB RAM+8GB NVRAM，A220换代新款"),
    ("P_NTAP_CTL_AFF_C250",  "AFF C250 单控制器(64GB/控)",   "=P_STO_CTL_MOD_AFA_M*1.10", "D级过渡：2023款QLC容量全闪，双控128GB RAM+16GB NVRAM"),
    ("P_NTAP_CTL_AFF_A250",  "AFF A250 单控制器(64GB/控)",   "=P_STO_CTL_MOD_AFA_M*1.20", "D级过渡：2020款端到端NVMe，双控128GB RAM+16GB NVRAM，4 PCIe"),
    ("P_NTAP_CTL_AFF_A300",  "AFF A300 单控制器(128GB/控)",  "=P_STO_CTL_MOD_AFA_M*1.35", "D级过渡：双控256GB RAM+32GB NVRAM，3U机头"),
    ("P_NTAP_CTL_AFF_A320",  "AFF A320 单控制器(192GB/控)",  "=P_STO_CTL_MOD_AFA_M*1.55", "D级过渡：双控384GB RAM+32GB NVRAM，2U端到端NVMe"),
    ("P_NTAP_CTL_AFF_A400",  "AFF A400 单控制器(128GB/控)",  "=P_STO_CTL_MOD_AFA_H*1.15", "D级过渡：双控256GB RAM+32GB NVRAM，4U+硬件加速+8 PCIe"),
    ("P_NTAP_CTL_AFF_A700S", "AFF A700s 单控制器(256GB/控)", "=P_STO_CTL_MOD_AFA_H*1.55", "D级过渡：双控512GB RAM+64GB NVRAM，4U24一体化"),
    ("P_NTAP_CTL_AFF_A700",  "AFF A700 单控制器(256GB/控)",  "=P_STO_CTL_MOD_AFA_H*1.75", "D级过渡：双控512GB RAM+64GB NVRAM，8U 20×PCIe旗舰"),
    ("P_NTAP_CTL_AFF_A800",  "AFF A800 单控制器(640GB/控)",  "=P_STO_CTL_MOD_AFA_ENT*1.35","D级过渡：双控1.28TB RAM+64GB NVRAM，4U48 NVMe旗舰"),
    ("P_NTAP_CTL_AFF_A900",  "AFF A900 单控制器(1024GB/控)", "=P_STO_CTL_MOD_AFA_ENT*1.75","D级过渡：双控2TB RAM+128GB NVRAM，8U超旗舰"),
    # 2 个 PCIe 主机扩展卡
    ("P_NTAP_IO_32GFC_4P",  "NetApp 4口 32Gb FC PCIe卡",     "=P_NTAP_HIC_E57_FC32_4P*1.2","D级过渡：X91135A级 4×32Gb FC PCIe扩展卡"),
    ("P_NTAP_IO_100GE_2P",  "NetApp 2口 100GbE PCIe卡",      "=P_NTAP_HIC_E57_FC32_4P*1.5","D级过渡：X91148A/X1151A级 2×100GbE/NVMe-oF PCIe卡"),
]

AFF_PARTS = [
    ("NTAP-FRM-AFF-2U24-SAS",  "控制框", "NetApp AFF 2U24 SAS 一体化控制框(空框)", False, "=P_NTAP_FRM_AFF_2U24_SAS",  "A150/A200/A220/C190 共用 2U 24×2.5\" SAS 控制框"),
    ("NTAP-FRM-AFF-2U24-NVME", "控制框", "NetApp AFF 2U24 NVMe 一体化控制框(空框)", False, "=P_NTAP_FRM_AFF_2U24_NVME", "A250/C250 共用 2U 24×2.5\" NVMe 控制框"),
    ("NTAP-FRM-AFF-3U-HEAD",   "控制框", "NetApp AFF A300 3U 双控机头框(无盘)", False, "=P_NTAP_FRM_AFF_3U_HEAD",   "A300 3U 机头，需外接 DS224C 盘框"),
    ("NTAP-FRM-AFF-2U-HEAD",   "控制框", "NetApp AFF A320 2U NVMe 双控机头框(无盘)", False, "=P_NTAP_FRM_AFF_2U_HEAD",   "A320 2U NVMe 机头，需外接 NS224 盘框"),
    ("NTAP-FRM-AFF-4U-HEAD",   "控制框", "NetApp AFF A400 4U 双控机头框(8 PCIe)", False, "=P_NTAP_FRM_AFF_4U_HEAD",   "A400 4U 机头，8×PCIe 槽，需外接 NS224/DS224C"),
    ("NTAP-FRM-AFF-4U24-S",    "控制框", "NetApp AFF A700s 4U24 全闪一体化机箱", False, "=P_NTAP_FRM_AFF_4U24_S",    "A700s 4U 内置 24×2.5\" SAS SSD 一体机箱"),
    ("NTAP-FRM-AFF-4U48-NVME", "控制框", "NetApp AFF A800 4U48 全NVMe 旗舰机箱", False, "=P_NTAP_FRM_AFF_4U48_NVME", "A800 4U 内置 48×2.5\" NVMe SSD 旗舰机箱"),
    ("NTAP-FRM-AFF-8U-MOD",    "控制框", "NetApp AFF A700/A900 8U 模块化旗舰机箱", False, "=P_NTAP_FRM_AFF_8U_MOD",    "8U 旗舰机箱（20×PCIe 槽，无内置盘，需外接盘框）"),
    ("NTAP-SHF-DS224C",        "扩展柜底座", "NetApp DS224C 2U24 12Gb SAS 扩展盘框(空框)", False, "=P_NTAP_SHF_DS224C", "2U24 12Gb SAS 扩展柜（含双 IOM12 模块）"),
    ("NTAP-SHF-NS224",         "扩展柜底座", "NetApp NS224 2U24 端到端NVMe 扩展盘框(空框)", False, "=P_NTAP_SHF_NS224",  "2U24 端到端 NVMe 扩展柜（含双 NSM100 模块）"),
    ("NTAP-CTL-AFF-C190",  "控制器模块", "NetApp AFF C190 单控制器（32GB RAM + 4GB NVRAM）", False, "=P_NTAP_CTL_AFF_C190",  "双控 64GB RAM + 8GB NVRAM，固定 960GB 入门套装，无 PCIe 槽"),
    ("NTAP-CTL-AFF-A200",  "控制器模块", "NetApp AFF A200 单控制器（32GB RAM + 4GB NVRAM）", False, "=P_NTAP_CTL_AFF_A200",  "2017款，双控 64GB RAM + 8GB NVRAM，固定板载 UTA2/10GbE，无 PCIe 槽"),
    ("NTAP-CTL-AFF-A220",  "控制器模块", "NetApp AFF A220 单控制器（32GB RAM + 4GB NVRAM）", False, "=P_NTAP_CTL_AFF_A220",  "2018款，双控 64GB RAM + 8GB NVRAM，12Gb SAS 后端，无 PCIe 槽"),
    ("NTAP-CTL-AFF-A150",  "控制器模块", "NetApp AFF A150 单控制器（32GB RAM + 4GB NVRAM）", False, "=P_NTAP_CTL_AFF_A150",  "2023款，双控 64GB RAM + 8GB NVRAM，A220 换代新款，无 PCIe 槽"),
    ("NTAP-CTL-AFF-C250",  "控制器模块", "NetApp AFF C250 单控制器（64GB RAM + 8GB NVRAM，QLC）", False, "=P_NTAP_CTL_AFF_C250",  "2023款容量型 QLC 全闪，双控 128GB RAM + 16GB NVRAM，4×PCIe 槽"),
    ("NTAP-CTL-AFF-A250",  "控制器模块", "NetApp AFF A250 单控制器（64GB RAM + 8GB NVRAM，NVMe）", False, "=P_NTAP_CTL_AFF_A250",  "2020款端到端 NVMe 全闪，双控 128GB RAM + 16GB NVRAM，4×PCIe 槽"),
    ("NTAP-CTL-AFF-A300",  "控制器模块", "NetApp AFF A300 单控制器（128GB RAM + 16GB NVRAM）", False, "=P_NTAP_CTL_AFF_A300",  "双控 256GB RAM + 32GB NVRAM，3U 机头，4×PCIe 槽"),
    ("NTAP-CTL-AFF-A320",  "控制器模块", "NetApp AFF A320 单控制器（192GB RAM + 16GB NVRAM，NVMe）", False, "=P_NTAP_CTL_AFF_A320",  "双控 384GB RAM + 32GB NVRAM，2U 端到端 NVMe 机头"),
    ("NTAP-CTL-AFF-A400",  "控制器模块", "NetApp AFF A400 单控制器（128GB RAM + 16GB NVRAM，加速）", False, "=P_NTAP_CTL_AFF_A400",  "双控 256GB RAM + 32GB NVRAM，硬件加速卡，8×PCIe 槽"),
    ("NTAP-CTL-AFF-A700S", "控制器模块", "NetApp AFF A700s 单控制器（256GB RAM + 32GB NVRAM）", False, "=P_NTAP_CTL_AFF_A700S", "双控 512GB RAM + 64GB NVRAM，4U24 高密全闪"),
    ("NTAP-CTL-AFF-A700",  "控制器模块", "NetApp AFF A700 单控制器（256GB RAM + 32GB NVRAM）", False, "=P_NTAP_CTL_AFF_A700",  "双控 512GB RAM + 64GB NVRAM，8U 模块化 20×PCIe 槽"),
    ("NTAP-CTL-AFF-A800",  "控制器模块", "NetApp AFF A800 单控制器（640GB RAM + 32GB NVRAM，NVMe）", False, "=P_NTAP_CTL_AFF_A800",  "双控 1,280GB RAM + 64GB NVRAM，4U48 端到端 NVMe 旗舰"),
    ("NTAP-CTL-AFF-A900",  "控制器模块", "NetApp AFF A900 单控制器（1,024GB RAM + 64GB NVRAM，NVMe）", False, "=P_NTAP_CTL_AFF_A900",  "双控 2,048GB RAM + 128GB NVRAM，8U 超旗舰模块化"),
    ("NTAP-IO-32GFC-4P",   "主机接口卡", "NetApp 4口 32Gb FC PCIe 主机扩展卡(X91135A级)", False, "=P_NTAP_IO_32GFC_4P", "PCIe 4×32Gb FC 扩展卡（X91135A/X91135A-C），双控对称成对配置"),
    ("NTAP-IO-100GE-2P",   "主机接口卡", "NetApp 2口 100GbE/NVMe-oF PCIe 扩展卡(X91148A级)", False, "=P_NTAP_IO_100GE_2P", "PCIe 2×100GbE 扩展卡（X91148A/X1151A），支持 NVMe-oF/集群互联"),
]

# 预研确认的官方 PN 线索与采集避坑说明（便于精准采集）
AFF_COLLECTION_HINTS = {
    "NTAP-FRM-AFF-2U24-SAS":  ("AFF-A150-200-C / AFF-A220-200-C / X5681A", "找 Zero Drive / Empty 2U24 SAS 空框；如官方仅售 HA 整框(如 AFF-A150A-001)，请在备注标明【含双控】以免重复计价"),
    "NTAP-FRM-AFF-2U24-NVME": ("AFF-A250-200-C / AFF-C250-200-C", "找 NVMe Zero Drive 空框（预研见 AFF-A250-200-C 约$3,925、AFF-C250-200-C 约$5,682）；需注明是否含 PSU"),
    "NTAP-FRM-AFF-3U-HEAD":   ("AFF-A300A-001 / FAS8200 Chassis", "A300 与 FAS8200 同 3U 机头框；若无独立空框价，请采 HA 基础机头价并标注【含双控】"),
    "NTAP-FRM-AFF-2U-HEAD":   ("AFF-A320A-001 / AFF-A320 Chassis", "A320 2U NVMe 机头框；若无独立空框价，请采 HA 基础机头价并标注【含双控】"),
    "NTAP-FRM-AFF-4U-HEAD":   ("AFF-A400A-003 / AFF-A400A-004 / FAS8300", "A400 4U 机头（与 FAS8300/8700 同框）；预研见 AFF-A400A-003/-004 约$29,820，需核实是否含双控/PSU"),
    "NTAP-FRM-AFF-4U24-S":    ("AFF-A700S Chassis / AFF-A700SA-001", "A700s 4U24 一体化空框，切勿采成含 24 盘的 AFF-A700S-130-C 整机包"),
    "NTAP-FRM-AFF-4U48-NVME": ("AFF-A800-100-C / AFF-A800A-203-C", "预研见 AFF-A800A-203-C(HA,CTL,Encl,100G) 约$283,198，含双控+机箱，务必标注口径以便拆分空框与单控"),
    "NTAP-FRM-AFF-8U-MOD":    ("AFF-A700A-200-C / AFF-A900A-203-C", "A700/A900 共用 8U 旗舰框；预研见 A700A-200-C(单)/A700A-201-C(HA) 与 A900A-203-C(HA)，请注明单控/双控"),
    "NTAP-SHF-DS224C":        ("DS224C-B-0-24-N-C / DS224C-B-0-24-A-C", "2U24 12Gb SAS 空框（含双 IOM12）；预研见约$3,985~$5,695，切勿采含盘整柜"),
    "NTAP-SHF-NS224":         ("NS224-B-0-24-A-C / NS224-B-0-24-C", "2U24 NVMe 空框（含双 NSM100）；预研见约$18,575~$26,530，请注明是否含 PSU 与 AD 选项"),
    "NTAP-CTL-AFF-C190":      ("AFF-C190A-001 / X3720A", "优先查单控或 HA 基础机头（Zero Drive）；切勿采含 8/12/24 块 960GB SSD 的套装包"),
    "NTAP-CTL-AFF-A200":      ("AFF-A200A-001 / X3680A", "预研见 AFF-A200A-001(HA Base) 历史 GPL $5,000；需核实是否含机箱与双控"),
    "NTAP-CTL-AFF-A220":      ("AFF-A220A-001 / X3721A", "预研见 AFF-A220A-001(HA Base) 历史 GPL $7,500；需核实是否含机箱与双控"),
    "NTAP-CTL-AFF-A150":      ("AFF-A150A-001 / AFF-A150A-201-U-C", "预研见 AFF-A150A-001(HA System) 约$8,869；切勿采含 8×960GB 盘的 AFF-A150-100-C"),
    "NTAP-CTL-AFF-C250":      ("AFF-C250A-001 / AFF-C250A-201-U-C", "预研见 AFF-C250A-001(HA System) 约$8,734；需核实是否含机箱或需另加 -200-C"),
    "NTAP-CTL-AFF-A250":      ("AFF-A250A-001 / AFF-A250A-201-U-C", "预研见 AFF-A250A-001 约$9,678、A250A-201-U-C(Controller Upgrade) 约$45,500，需核实单/双控及是否含ONTAP"),
    "NTAP-CTL-AFF-A300":      ("AFF-A300A-001 / AFF-A300A-201-U-C", "找裸控制器/HA 机头；切勿采含 24×3.8TB SSD 的 EXP-106 整机包"),
    "NTAP-CTL-AFF-A320":      ("AFF-A320A-001 / AFF-A320A-201-U-C", "找裸控制器/HA 机头（预研见 FlashBundle 约$27,500，需核实具体包含项）"),
    "NTAP-CTL-AFF-A400":      ("AFF-A400A-201-U-C / AFF-A400A-003", "预研见 A400A-201-U-C(Controller Upgrade) 约$93,890；需明确单控还是 HA 双控升级包"),
    "NTAP-CTL-AFF-A700S":     ("AFF-A700SA-201-U-C / AFF-A700S Base", "找无盘控制器/HA 机头；切勿采含 24 盘的高容整机包($500k+)"),
    "NTAP-CTL-AFF-A700":      ("AFF-A700A-200-C / AFF-A700A-201-C", "预研见 A700A-200-C(单控框)$108,069 / A700A-201-C(HA双控)$216,137，正好 1:2 比例，核实即可"),
    "NTAP-CTL-AFF-A800":      ("AFF-A800A-201-U-C / AFF-A800A-203-C", "预研见 A800A-201-U-C(Upgrade)$169,570、A800A-203-C(HA+Encl)$283,198，核实单/双控口径"),
    "NTAP-CTL-AFF-A900":      ("AFF-A900A-201-IN-U-C / AFF-A900A-201-U-C", "预研见 A900A-201-IN-U-C(机箱内升级)$146,680、A900A-201-U-C $158,730，核实单/双控口径"),
    "NTAP-IO-32GFC-4P":       ("X91135A / X91135A-C / X91135A-N-C", "4口 32Gb FC PCIe卡(含SR SFP)；预研见 X91135A $10,278.88（单张价）"),
    "NTAP-IO-100GE-2P":       ("X91148A / X91148A-C / X1151A-N-C", "2口 100GbE PCIe卡；预研见 X91148A $11,000~$12,357、X1151A-N-C $11,233.75（单张价）"),
}

# 13 台 NetApp AFF 型号自有标准/满配 BOM（零 STO-CACHE-32G）
AFF_DEVICE_BOMS = {
    "AFF C190": [
        ("NTAP-FRM-AFF-2U24-SAS", 1, 1, False, "2U24 SAS 入门一体化框（不可外接扩展框）"),
        ("NTAP-CTL-AFF-C190",     2, 2, True,  "双控共64GB RAM+8GB NVRAM，无PCIe槽"),
        ("STO-SSD-SAS384",       12, 24, True, "2U24 半配12盘 / 满配24盘（SAS SSD）"),
    ],
    "AFF A200": [
        ("NTAP-FRM-AFF-2U24-SAS", 1, 1, False, "2U24 SAS 一体化框"),
        ("NTAP-CTL-AFF-A200",     2, 2, True,  "2017款，双控64GB RAM+8GB NVRAM，固定板载UTA2"),
        ("STO-SSD-SAS384",       12, 24, True, "2U24 半配12盘 / 满配24盘（SAS SSD）"),
    ],
    "AFF A220": [
        ("NTAP-FRM-AFF-2U24-SAS", 1, 1, False, "2U24 SAS 一体化框"),
        ("NTAP-CTL-AFF-A220",     2, 2, True,  "2018款，双控64GB RAM+8GB NVRAM，12Gb SAS后端"),
        ("STO-SSD-SAS384",       12, 24, True, "2U24 半配12盘 / 满配24盘（SAS SSD）"),
    ],
    "AFF A150": [
        ("NTAP-FRM-AFF-2U24-SAS", 1, 1, False, "2U24 SAS 一体化框"),
        ("NTAP-CTL-AFF-A150",     2, 2, True,  "2023款，双控64GB RAM+8GB NVRAM，A220换代新款"),
        ("STO-SSD-SAS384",       12, 24, True, "2U24 半配12盘 / 满配24盘（SAS SSD）"),
    ],
    "AFF C250": [
        ("NTAP-FRM-AFF-2U24-NVME", 1, 1, False, "2U24 NVMe 一体化框"),
        ("NTAP-CTL-AFF-C250",      2, 2, True,  "2023款QLC容量全闪，双控128GB RAM+16GB NVRAM"),
        ("NTAP-IO-32GFC-4P",       0, 2, True,  "4×PCIe槽：标配板载25GbE；满配2张32G FC卡"),
        ("STO-SSD-SAS384",        12, 24, True, "2U24 QLC容量型半配12盘 / 满配24盘"),
    ],
    "AFF A250": [
        ("NTAP-FRM-AFF-2U24-NVME", 1, 1, False, "2U24 端到端NVMe 一体化框"),
        ("NTAP-CTL-AFF-A250",      2, 2, True,  "2020款端到端NVMe，双控128GB RAM+16GB NVRAM"),
        ("NTAP-IO-32GFC-4P",       0, 2, True,  "4×PCIe槽：标配板载25GbE；满配2张32G FC卡"),
        ("STO-SSD-NVME384",       12, 24, True, "2U24 端到端NVMe 半配12盘 / 满配24盘"),
    ],
    "AFF A300": [
        ("NTAP-FRM-AFF-3U-HEAD", 1, 1, False, "3U 无内置盘双控机头框"),
        ("NTAP-CTL-AFF-A300",    2, 2, True,  "双控256GB RAM+32GB NVRAM，4×PCIe槽"),
        ("NTAP-SHF-DS224C",      1, 2, True,  "标配1框 / 满配2框 DS224C 2U24 SAS盘框"),
        ("NTAP-IO-32GFC-4P",     2, 4, True,  "标配2张 / 满配4张 32Gb FC PCIe卡"),
        ("STO-SSD-SAS384",      12, 48, True, "标配12盘 / 满配48盘（SAS SSD）"),
    ],
    "AFF A320": [
        ("NTAP-FRM-AFF-2U-HEAD", 1, 1, False, "2U 无内置盘端到端NVMe机头框"),
        ("NTAP-CTL-AFF-A320",    2, 2, True,  "双控384GB RAM+32GB NVRAM，100GbE NVMe-oF"),
        ("NTAP-SHF-NS224",       1, 2, True,  "标配1框 / 满配2框 NS224 2U24 NVMe盘框"),
        ("NTAP-IO-100GE-2P",     2, 4, True,  "标配2张 / 满配4张 100GbE PCIe卡"),
        ("STO-SSD-NVME384",     12, 48, True, "标配12盘 / 满配48盘（NVMe SSD）"),
    ],
    "AFF A400": [
        ("NTAP-FRM-AFF-4U-HEAD", 1, 1, False, "4U 无内置盘机头框（8×PCIe槽）"),
        ("NTAP-CTL-AFF-A400",    2, 2, True,  "双控256GB RAM+32GB NVRAM + 硬件加速"),
        ("NTAP-SHF-NS224",       1, 2, True,  "标配1框 / 满配2框 NS224 2U24 NVMe盘框"),
        ("NTAP-IO-32GFC-4P",     2, 4, True,  "标配2张 / 满配4张 32Gb FC PCIe卡"),
        ("STO-SSD-NVME384",     24, 48, True, "标配24盘 / 满配48盘（NVMe SSD）"),
        ("STO-SW-HIGH",          1, 1, False, "ONTAP 高级特性软件许可包"),
    ],
    "AFF A700s": [
        ("NTAP-FRM-AFF-4U24-S", 1, 1, False, "4U24 高密全闪一体化机箱"),
        ("NTAP-CTL-AFF-A700S",  2, 2, True,  "双控512GB RAM+64GB NVRAM"),
        ("NTAP-IO-32GFC-4P",    2, 4, True,  "标配2张 / 满配4张 32Gb FC PCIe卡"),
        ("STO-SSD-SAS384",     24, 24, True, "本机4U24 标配/满配24盘（SAS SSD）"),
        ("STO-SW-HIGH",         1, 1, False, "ONTAP 高级特性软件许可包"),
    ],
    "AFF A700": [
        ("NTAP-FRM-AFF-8U-MOD", 1, 1, False, "8U 旗舰模块化机箱（20×PCIe槽）"),
        ("NTAP-CTL-AFF-A700",   2, 2, True,  "双控512GB RAM+64GB NVRAM"),
        ("NTAP-SHF-NS224",      2, 4, True,  "标配2框 / 满配4框 NS224 2U24 NVMe盘框"),
        ("NTAP-IO-32GFC-4P",    4, 8, True,  "标配4张 / 满配8张 32Gb FC PCIe卡"),
        ("STO-SSD-NVME384",    24, 96, True, "标配24盘 / 满配96盘（NVMe SSD）"),
        ("STO-SW-HIGH",         1, 1, False, "ONTAP 高级特性软件许可包"),
    ],
    "AFF A800": [
        ("NTAP-FRM-AFF-4U48-NVME", 1, 1, False, "4U48 端到端NVMe 旗舰一体化机箱"),
        ("NTAP-CTL-AFF-A800",      2, 2, True,  "双控1,280GB RAM+64GB NVRAM，8×PCIe槽"),
        ("NTAP-IO-100GE-2P",       4, 8, True,  "标配4张 / 满配8张 100GbE/NVMe-oF PCIe卡"),
        ("STO-SSD-NVME384",       24, 48, True, "本机4U48 半配24盘 / 满配48盘（NVMe SSD）"),
        ("STO-SW-AFA-ENT",         1, 1, False, "ONTAP 旗舰全闪高级软件许可包"),
    ],
    "AFF A900": [
        ("NTAP-FRM-AFF-8U-MOD", 1, 1, False, "8U 超旗舰模块化机箱（20×PCIe槽）"),
        ("NTAP-CTL-AFF-A900",   2, 2, True,  "双控2,048GB RAM+128GB NVRAM"),
        ("NTAP-SHF-NS224",      2, 4, True,  "标配2框 / 满配4框 NS224 2U24 NVMe盘框"),
        ("NTAP-IO-100GE-2P",    4, 8, True,  "标配4张 / 满配8张 100GbE/NVMe-oF PCIe卡"),
        ("STO-SSD-NVME384",    48, 96, True, "标配48盘 / 满配96盘（NVMe SSD）"),
        ("STO-SW-AFA-ENT",      1, 1, False, "ONTAP 旗舰全闪高级软件许可包"),
    ],
}


def export_workbook(ctx, results: list[dict]) -> None:
    EXPORT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    hdr_font = Font(bold=True, color="FFFFFF", size=10)
    fill_input = PatternFill("solid", fgColor="FFF8E7")

    ws1 = wb.active
    ws1.title = "1_AFF全闪25个真实部件待采清单"
    cols1 = [
        "部件PN", "部件类", "部件名称与规格", "官方硬件要点",
        "建议检索官方PN线索", "采集口径与避坑说明",
        "当前过渡公式", "当前过渡单价(元,D级)",
        "待采:官方PN", "待采:口径标注(单控/HA双控/空框)", "待采:美元目录价(USD)",
        "待采:含税目录价(元,×8.023)", "待采:备件采购价(元)", "来源分级(A/B/C/D)", "出处URL", "证据存档文件",
    ]
    ws1.append(cols1)
    for c in range(1, len(cols1) + 1):
        cell = ws1.cell(1, c); cell.fill = hdr_fill; cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for pn, pcls, desc, _, formula, spec_note in AFF_PARTS:
        cur_p = ctx.part_prices.get(pn)
        pn_hint, pitfall = AFF_COLLECTION_HINTS.get(pn, ("", ""))
        ws1.append([
            pn, pcls, desc, spec_note, pn_hint, pitfall,
            formula, round(cur_p, 2) if cur_p is not None else "",
            "", "", "", "", "", "", "", "",
        ])
        for c in range(9, 17):
            ws1.cell(ws1.max_row, c).fill = fill_input

    for idx, w in enumerate([26, 12, 42, 44, 34, 52, 26, 16, 22, 22, 16, 20, 16, 14, 34, 26], start=1):
        ws1.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
    ws1.freeze_panes = "A2"

    ws2 = wb.create_sheet("2_13台AFF型号自有BOM对照")
    cols2 = ["标准ID", "型号", "配置来源", "标配参考价(D级过渡)", "满配参考价(D级过渡)", "BOM明细（PN × 标/满 @ 单价）"]
    ws2.append(cols2)
    for c in range(1, len(cols2) + 1):
        cell = ws2.cell(1, c); cell.fill = hdr_fill; cell.font = hdr_font
    for r in results:
        bom_txt = "；".join(
            f"{l['pn']} × {int(l['qty'])}/{int(l['full_qty'])} @ ¥{int(round(l['unit_price']))}"
            for l in r["bom_lines"]
        )
        ws2.append([r["standard_id"], r["model"], r["bom_source"], r["standard_price"], r["full_price"], bom_txt])
    for idx, w in enumerate([14, 12, 14, 18, 18, 100], start=1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
    ws2.freeze_panes = "A2"

    ws3 = wb.create_sheet("3_采集规则与避坑说明")
    ws3.append(["规则项", "说明"])
    for c in (1, 2):
        cell = ws3.cell(1, c); cell.fill = hdr_fill; cell.font = hdr_font
    rules = [
        ("推荐公开数据源", "1) itprice.com/netapp/ (GPL 转载，标 C 级)；2) dynamicsystemsinc.com / sc.gov NASPO ValuePoint NetApp US Public Sector 公开价目表（含官方 GPL 与 NASPO 折后价，标 C 级）；3) 官方 PDF / CDW / Insight / SHI（标 A/B 级）。"),
        ("汇率与含税换算", "统一沿用 E 系列口径：人民币含税目录价 = 美元原币 × 7.10 × 1.13（即 × 8.023）；入库时再乘 P_STO_CONV_LIST（当前 0.55）折算至中国大陆整机合理口径，并保持 apply_brand_coef=False。"),
        ("核心避坑1：单控 vs HA双控", "NetApp AFF 价目表中大量 SKU 为 HA 双控整框（如 AFF-A700A-201-C、AFF-A800A-203-C、AFF-A250A-001）。务必在「待采:口径标注」列明确注明是【单控】、【HA双控含机箱】还是【纯空框】，防止入库时重复 ×2 或重复叠加机箱。"),
        ("核心避坑2：剔除含盘套装", "严禁直接采用含 SSD 的 Express Pack / FlashBundle（如 AFF-A150-100-C、AFF-A250A-111-C、AFF-A300A-EXP-106、AFF-A700S-130-C 等），必须找 Zero Drive / Empty / Base Controller / Controller Upgrade 料号。"),
        ("核心避坑3：PCIe 卡真实料号", "4口 32Gb FC 真实料号为 X91135A / X91135A-C（含 SR SFP）；2口 100GbE 真实料号为 X91148A / X1151A-N-C。"),
        ("证据存档要求", "请按 E 系列格式在 pilot/采集任务_20261128/NetApp_AFF系列部件价格_evidence/ 下保存《NetApp_AFF系列部件价_证据摘录_20261128.md》（含采纳 PN、原始描述、List Price、折扣类、来源 URL 及对照项），并将结果表命名为 *_结果_20261128.xlsx。"),
    ]
    for k, v in rules:
        ws3.append([k, v])
    ws3.column_dimensions["A"].width = 26
    ws3.column_dimensions["B"].width = 110
    ws3.freeze_panes = "A2"

    wb.save(EXPORT_XLSX)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库并导出待采清单")
    args = parser.parse_args()

    db = SessionLocal()
    changes = Counter()
    try:
        max_sort_p = db.query(StoragePricingParam.sort_order).order_by(StoragePricingParam.sort_order.desc()).first()
        next_sort_p = (max_sort_p[0] if max_sort_p and max_sort_p[0] is not None else 0) + 1

        has_sec = db.query(StoragePricingParam).filter(
            StoragePricingParam.is_section.is_(True),
            StoragePricingParam.label == SECTION_NAME,
        ).first()
        if not has_sec:
            db.add(StoragePricingParam(sort_order=next_sort_p, is_section=True, section=SECTION_NAME, label=SECTION_NAME))
            next_sort_p += 1
            changes["param_section_added"] += 1

        existing_params = {p.name: p for p in db.query(StoragePricingParam).all() if p.name}
        for name, label, formula, note in AFF_PARAMS:
            if name not in existing_params:
                db.add(StoragePricingParam(
                    sort_order=next_sort_p, is_section=False, section=SECTION_NAME,
                    name=name, label=label, value=None, formula=formula, note=note,
                ))
                next_sort_p += 1
                changes["param_added"] += 1
            else:
                row = existing_params[name]
                if row.note != note and row.note and "X91147A" in row.note:
                    row.note = note
                    changes["param_note_fixed"] += 1

        max_sort_pt = db.query(StoragePricingPart.sort_order).order_by(StoragePricingPart.sort_order.desc()).first()
        next_sort_pt = (max_sort_pt[0] if max_sort_pt and max_sort_pt[0] is not None else 0) + 1
        existing_parts = {p.pn: p for p in db.query(StoragePricingPart).all()}
        for pn, pcls, desc, apply_bc, formula, spec_note in AFF_PARTS:
            if pn not in existing_parts:
                db.add(StoragePricingPart(
                    sort_order=next_sort_pt, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=apply_bc, price_value=None, price_formula=formula,
                    price_nature="推算待校准", price_source="D-067 AFF真实部件过渡公式(待采C/A/B目录或成交价)",
                    price_date="2026-11-28", remark=spec_note,
                ))
                next_sort_pt += 1
                changes["part_added"] += 1
            else:
                row = existing_parts[pn]
                if row.description and "X91147A" in row.description:
                    row.description = desc
                    row.remark = spec_note
                    changes["part_desc_fixed"] += 1

        db.flush()

        devs = (
            db.query(StorageDevice)
            .filter(
                StorageDevice.manufacturer.ilike("%NetApp%"),
                StorageDevice.model.in_(list(AFF_DEVICE_BOMS.keys())),
                StorageDevice.is_archived == False,
            )
            .order_by(StorageDevice.standard_id)
            .all()
        )
        for d in devs:
            desired = AFF_DEVICE_BOMS[d.model]
            cur_rows = (
                db.query(StorageDeviceBom)
                .filter(StorageDeviceBom.standard_id == d.standard_id)
                .order_by(StorageDeviceBom.sort_order, StorageDeviceBom.id)
                .all()
            )
            cur_sig = [(r.pn, float(r.qty), float(r.full_qty or r.qty), bool(r.is_scalable), r.note or "") for r in cur_rows]
            des_sig = [(pn, float(q), float(fq), bool(sc), nt) for pn, q, fq, sc, nt in desired]
            if cur_sig != des_sig:
                db.query(StorageDeviceBom).filter(StorageDeviceBom.standard_id == d.standard_id).delete()
                for idx, (pn, q, fq, sc, nt) in enumerate(desired, start=1):
                    db.add(StorageDeviceBom(
                        standard_id=d.standard_id, sort_order=idx,
                        pn=pn, qty=float(q), full_qty=float(fq), is_scalable=sc, note=nt,
                    ))
                changes["device_bom_upserted"] += 1

        db.flush()
        ctx = load_storage_context(db)
        results = [ctx.compute_device(d) for d in devs]

        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print(f"\n=== NetApp AFF A/C 全闪（{len(results)} 台）型号自有 BOM 结果（D级过渡待采目录价） ===")
        for r in results:
            print(f"  {r['standard_id']} | {r['model']:10s} | src={r['bom_source']:10s} | std=¥{r['standard_price']:>9,} | full=¥{r['full_price']:>9,}")

        if args.apply:
            db.commit()
            export_workbook(ctx, results)
            print(f"\nCommitted & exported: {EXPORT_XLSX}")
        else:
            db.rollback()
            print("\nPreview rolled back.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

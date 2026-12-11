"""安全设备定价模型 v1.0 全量入库与任务 13 规格库溯源回写（6,930 台，100% 幂等）。

数据源：pilot/采集任务_20261126/13_安全设备规格采集_evidence/13_安全设备全量规格参数采集_结果_2026-11-27.xlsx
覆盖 5 大报价族 × 22 套标准配置模板（全量 13 个三级分类，6,930 台设备）：
- 防火墙与UTM (3,258)：T-FW-ENTRY / T-FW-MID / T-FW-HIGH / T-FW-CHASSIS-M / T-FW-CHASSIS-H / T-FW-ULTRA
- IPS/IDS/抗DDoS (1,071)：T-IPS-S / T-IPS-M / T-IPS-H / T-DDOS-STD / T-DDOS-PRO
- 安全审计/堡垒机/漏扫 (1,181)：T-AUD-STD / T-AUD-PRO / T-BAS-STD / T-SCAN-STD
- 上网行为/VPN/网闸/防病毒 (774)：T-AC-STD / T-VPN-S / T-VPN-H / T-GAP-STD
- 其它安全产品 (646)：T-WAF-STD / T-SOC-PRO / T-HSM-PRO
"""
from __future__ import annotations

import argparse
import os
import re
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlparse

import openpyxl

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.security_pricing import (
    SecurityDevice,
    SecurityPricingBom,
    SecurityPricingBrand,
    SecurityPricingParam,
    SecurityPricingPart,
    SecurityPricingTemplate,
)
from app.security_pricing.engine import load_security_context

XLSX_RESULT = (
    Path(__file__).resolve().parents[2]
    / "pilot" / "采集任务_20261126" / "13_安全设备规格采集_evidence"
    / "13_安全设备全量规格参数采集_结果_2026-11-27.xlsx"
)
COLLECT_DATE = "2026-11-27"
SPEC_SECTION = "任务13核实规格"

# 1. 安全设备推算规则命名参数（36 项）
PARAMS = [
    # 通用扩展模块/板卡/许可/电源/存储（apply_brand_coef=False）
    ("安全扩展与板卡", "P_SEC_NIC_10G",      "4口万兆SFP+接口扩展卡",        6500.0, None, "盒式/中高端防火墙万兆接口扩展模块"),
    ("安全扩展与板卡", "P_SEC_NIC_BYPASS",   "Bypass防断网千兆/万兆接口卡",  8500.0, None, "IPS/IDS/抗DDoS串行部署Bypass接口卡"),
    ("安全扩展与板卡", "P_SEC_MOD_SPU_40G",  "框式40G安全业务处理板卡(SPU)", 48000.0, None, "中大型框式防火墙单业务处理板卡"),
    ("安全扩展与板卡", "P_SEC_MOD_SPU_100G", "框式100G旗舰安全业务板卡",    115000.0, None, "旗舰/超大型框式防火墙100G业务板卡"),
    ("安全扩展与板卡", "P_SEC_MOD_DDOS_40G", "40G抗DDoS流量清洗加速引擎",    55000.0, None, "抗DDoS设备每40G清洗能力单元"),
    ("安全扩展与板卡", "P_SEC_PSU_RED",      "双冗余热插拔电源模块",          3200.0, None, "安全设备第二块冗余电源模块"),
    ("安全扩展与板卡", "P_SEC_STO_4TB",      "4TB企业级审计日志存储盘组",     3600.0, None, "安全审计/态势感知本地存储盘组"),
    ("安全软件与许可", "P_SEC_LIC_THREAT",   "基础威胁防护/IPS特征库许可",    6000.0, None, "入门/中端安全设备基础安全特征库"),
    ("安全软件与许可", "P_SEC_LIC_ENT",      "企业级全栈威胁情报/AV/URL许可",18000.0, None, "中高端NGFW/WAF企业级安全订阅包"),
    ("安全软件与许可", "P_SEC_LIC_THRU_10G", "10G安全吞吐性能扩展许可",      12000.0, None, "按核实吞吐量动态驱动的性能许可单元"),
    ("安全软件与许可", "P_SEC_LIC_AUD_100",  "审计/堡垒机100资产并发许可",   14000.0, None, "安全审计/堡垒机按资产与并发授权包"),
    ("安全软件与许可", "P_SEC_LIC_VPN_500",  "VPN 500并发用户/隧道授权包",    9500.0, None, "SSL/IPSec VPN并发用户扩展授权"),
    ("安全软件与许可", "P_SEC_LIC_SOC",      "态势感知/大数据分析核心许可",  45000.0, None, "态势感知与安全运营中心核心软件许可"),
    ("安全软件与许可", "P_SEC_HSM_CARD",     "国密硬件加密加速卡(SM2/3/4)",  22000.0, None, "密码机/国密VPN硬件加密加速模块"),
    # 核心安全主机/机箱底座（apply_brand_coef=True）
    ("防火墙底座",    "P_SEC_FW_ENTRY_BASE",  "入门/分支防火墙主机底座(1U/桌面)",   14000.0, None, "1-4Gbps桌面或1U分支防火墙主机"),
    ("防火墙底座",    "P_SEC_FW_MID_BASE",    "中端盒式NGFW主机底座(1U/2U)",        42000.0, None, "4-15Gbps企业级下一代防火墙主机"),
    ("防火墙底座",    "P_SEC_FW_HIGH_BASE",   "高端盒式万兆防火墙底座(2U双电)",    105000.0, None, "15-60Gbps数据中心高端盒式防火墙"),
    ("防火墙底座",    "P_SEC_FW_CHM_BASE",    "中大型框式防火墙机箱底座(含主控)",  160000.0, None, "3U-5U 2-4槽框式防火墙主控机箱"),
    ("防火墙底座",    "P_SEC_FW_CHH_BASE",    "旗舰框式防火墙机箱底座(含双主控)",  340000.0, None, "6U+ 6-8槽数据中心旗舰框式机箱"),
    ("防火墙底座",    "P_SEC_FW_ULT_BASE",    "超大型运营商级框式防火墙机箱",      680000.0, None, "10+槽超大型核心框式防火墙机箱"),
    ("IPS与抗D底座",  "P_SEC_IPS_S_BASE",     "入门/分支IPS/IDS主机底座(1U)",       22000.0, None, "1-4Gbps入门入侵防御/检测主机"),
    ("IPS与抗D底座",  "P_SEC_IPS_M_BASE",     "中端企业级IPS/IDS主机底座(2U)",      52000.0, None, "4-20Gbps企业级IPS/IDS检测主机"),
    ("IPS与抗D底座",  "P_SEC_IPS_H_BASE",     "高端万兆IPS/IDS主机底座(2U+)",      135000.0, None, "20Gbps+数据中心高端IPS/IDS"),
    ("IPS与抗D底座",  "P_SEC_DDOS_STD_BASE",  "标准抗DDoS清洗/检测主机底座",        85000.0, None, "10-40Gbps企业级抗DDoS清洗设备"),
    ("IPS与抗D底座",  "P_SEC_DDOS_PRO_BASE",  "高端数据中心抗DDoS清洗机箱底座",    195000.0, None, "80Gbps+高防抗DDoS清洗集群引擎"),
    ("审计堡垒底座",  "P_SEC_AUD_STD_BASE",   "标准日志/数据库安全审计主机",        42000.0, None, "1U/2U标准安全审计与日志主机"),
    ("审计堡垒底座",  "P_SEC_AUD_PRO_BASE",   "高端大数据安全审计主机底座",         98000.0, None, "2U高性能大容量安全审计主机"),
    ("审计堡垒底座",  "P_SEC_BAS_STD_BASE",   "运维审计堡垒机主机底座",             62000.0, None, "1U/2U运维安全审计堡垒机"),
    ("审计堡垒底座",  "P_SEC_SCAN_STD_BASE",  "综合漏洞扫描系统主机底座",           72000.0, None, "1U/2U全网漏洞扫描评估主机"),
    ("网关与隔离底座","P_SEC_AC_STD_BASE",    "上网行为管理网关主机底座",           54000.0, None, "1U/2U上网行为管理与审计网关"),
    ("网关与隔离底座","P_SEC_VPN_S_BASE",     "入门/分支VPN安全网关底座",           22000.0, None, "中小分支IPSec/SSL VPN网关"),
    ("网关与隔离底座","P_SEC_VPN_H_BASE",     "企业级高并发/国密VPN网关底座",       95000.0, None, "高并发核心SSL/IPSec国密VPN网关"),
    ("网关与隔离底座","P_SEC_GAP_STD_BASE",   "安全隔离网闸/防病毒网关底座",        58000.0, None, "双主机物理隔离网闸/防毒网关"),
    ("其它安全底座",  "P_SEC_WAF_STD_BASE",   "Web应用防火墙(WAF)主机底座",         62000.0, None, "1U/2U Web应用防火墙与API防护"),
    ("其它安全底座",  "P_SEC_SOC_PRO_BASE",   "态势感知/安全运营一体机底座",       135000.0, None, "2U/4U安全态势感知与大数据分析"),
    ("其它安全底座",  "P_SEC_HSM_PRO_BASE",   "密码机/签名验签安全硬件底座",       115000.0, None, "国密认证密码机与专有安全硬件"),
]

# 2. 安全部件库（36 个 PN）
PARTS = [
    # 通用扩展与许可（apply_brand_coef=False）
    ("SEC-NIC-10G",      "接口扩展", "4口万兆SFP+接口扩展卡",           False, "=P_SEC_NIC_10G",      "行业基准", "盒式防火墙万兆扩展卡"),
    ("SEC-NIC-BYPASS",   "接口扩展", "Bypass防断网千兆/万兆接口卡",     False, "=P_SEC_NIC_BYPASS",   "行业基准", "串行IPS/抗DDoS专用Bypass卡"),
    ("SEC-MOD-SPU-40G",  "业务板卡", "框式40G安全业务处理板卡(SPU)",    False, "=P_SEC_MOD_SPU_40G",  "行业基准", "按框式槽位数半配/满配伸缩"),
    ("SEC-MOD-SPU-100G", "业务板卡", "框式100G旗舰安全业务处理板卡",    False, "=P_SEC_MOD_SPU_100G", "行业基准", "按旗舰框式槽位数半配/满配伸缩"),
    ("SEC-MOD-DDOS-40G", "清洗引擎", "40G抗DDoS流量清洗加速引擎",       False, "=P_SEC_MOD_DDOS_40G", "行业基准", "按清洗吞吐量动态驱动"),
    ("SEC-PSU-RED",      "电源模块", "双冗余热插拔电源模块",            False, "=P_SEC_PSU_RED",      "行业基准", "核实双冗余电源时自动标配"),
    ("SEC-STO-4TB",      "审计存储", "4TB企业级审计日志存储盘组",       False, "=P_SEC_STO_4TB",      "行业基准", "按本地存储TB动态驱动"),
    ("SEC-LIC-THREAT",   "安全许可", "基础威胁防护/IPS特征库许可",      False, "=P_SEC_LIC_THREAT",   "行业基准", "基础IPS/AV/攻击特征库"),
    ("SEC-LIC-ENT",      "安全许可", "企业级全栈威胁情报/AV/URL许可",   False, "=P_SEC_LIC_ENT",      "行业基准", "企业级全栈安全订阅许可"),
    ("SEC-LIC-THRU-10G", "性能许可", "10G安全吞吐性能扩展许可",         False, "=P_SEC_LIC_THRU_10G", "行业基准", "按核实吞吐量动态驱动"),
    ("SEC-LIC-AUD-100",  "资产许可", "审计/堡垒机100资产并发许可",      False, "=P_SEC_LIC_AUD_100",  "行业基准", "按资产/并发规模伸缩"),
    ("SEC-LIC-VPN-500",  "并发许可", "VPN 500并发用户/隧道授权包",      False, "=P_SEC_LIC_VPN_500",  "行业基准", "按并发用户/隧道伸缩"),
    ("SEC-LIC-SOC",      "平台许可", "态势感知/大数据分析核心许可",     False, "=P_SEC_LIC_SOC",      "行业基准", "态势感知平台核心许可"),
    ("SEC-HSM-CARD",     "加密硬件", "国密硬件加密加速卡(SM2/3/4)",     False, "=P_SEC_HSM_CARD",     "行业基准", "密码机/国密VPN硬件加速"),
    # 核心主机/机箱底座（apply_brand_coef=True）
    ("SEC-FW-ENTRY-BASE","防火墙底座","入门/分支防火墙主机底座(1U/桌面)",True, "=P_SEC_FW_ENTRY_BASE","行业基准", "1-4Gbps入门防火墙"),
    ("SEC-FW-MID-BASE",  "防火墙底座","中端盒式NGFW主机底座(1U/2U)",    True, "=P_SEC_FW_MID_BASE",  "行业基准", "4-15Gbps中端盒式防火墙"),
    ("SEC-FW-HIGH-BASE", "防火墙底座","高端盒式万兆防火墙底座(2U双电)", True, "=P_SEC_FW_HIGH_BASE", "行业基准", "15-60Gbps高端盒式防火墙"),
    ("SEC-FW-CHM-BASE",  "防火墙底座","中大型框式防火墙机箱底座",       True, "=P_SEC_FW_CHM_BASE",  "行业基准", "2-4槽框式防火墙机箱"),
    ("SEC-FW-CHH-BASE",  "防火墙底座","旗舰框式防火墙机箱底座(双主控)", True, "=P_SEC_FW_CHH_BASE",  "行业基准", "6-8槽旗舰框式机箱"),
    ("SEC-FW-ULT-BASE",  "防火墙底座","超大型运营商级框式防火墙机箱",   True, "=P_SEC_FW_ULT_BASE",  "行业基准", "10+槽超大型框式机箱"),
    ("SEC-IPS-S-BASE",   "IPS底座",  "入门/分支IPS/IDS主机底座",        True, "=P_SEC_IPS_S_BASE",   "行业基准", "入门IPS/IDS检测主机"),
    ("SEC-IPS-M-BASE",   "IPS底座",  "中端企业级IPS/IDS主机底座",       True, "=P_SEC_IPS_M_BASE",   "行业基准", "中端IPS/IDS检测主机"),
    ("SEC-IPS-H-BASE",   "IPS底座",  "高端万兆IPS/IDS主机底座",         True, "=P_SEC_IPS_H_BASE",   "行业基准", "高端数据中心IPS/IDS"),
    ("SEC-DDOS-STD-BASE","抗D底座",  "标准抗DDoS清洗/检测主机底座",     True, "=P_SEC_DDOS_STD_BASE","行业基准", "10-40G抗DDoS主机"),
    ("SEC-DDOS-PRO-BASE","抗D底座",  "高端数据中心抗DDoS清洗机箱底座", True, "=P_SEC_DDOS_PRO_BASE","行业基准", "80G+高防抗DDoS机箱"),
    ("SEC-AUD-STD-BASE", "审计底座", "标准日志/数据库安全审计主机",     True, "=P_SEC_AUD_STD_BASE", "行业基准", "标准安全审计主机"),
    ("SEC-AUD-PRO-BASE", "审计底座", "高端大数据安全审计主机底座",      True, "=P_SEC_AUD_PRO_BASE", "行业基准", "大容量安全审计主机"),
    ("SEC-BAS-STD-BASE", "堡垒底座", "运维审计堡垒机主机底座",          True, "=P_SEC_BAS_STD_BASE", "行业基准", "运维安全堡垒机"),
    ("SEC-SCAN-STD-BASE","漏扫底座", "综合漏洞扫描系统主机底座",        True, "=P_SEC_SCAN_STD_BASE","行业基准", "漏洞扫描评估主机"),
    ("SEC-AC-STD-BASE",  "网关底座", "上网行为管理网关主机底座",        True, "=P_SEC_AC_STD_BASE",  "行业基准", "上网行为管理网关"),
    ("SEC-VPN-S-BASE",   "VPN底座",  "入门/分支VPN安全网关底座",        True, "=P_SEC_VPN_S_BASE",   "行业基准", "分支VPN安全网关"),
    ("SEC-VPN-H-BASE",   "VPN底座",  "企业级高并发/国密VPN网关底座",    True, "=P_SEC_VPN_H_BASE",   "行业基准", "核心高并发VPN网关"),
    ("SEC-GAP-STD-BASE", "隔离底座", "安全隔离网闸/防病毒网关底座",     True, "=P_SEC_GAP_STD_BASE", "行业基准", "物理隔离网闸/防毒网关"),
    ("SEC-WAF-STD-BASE", "WAF底座",  "Web应用防火墙(WAF)主机底座",      True, "=P_SEC_WAF_STD_BASE", "行业基准", "WAF应用安全网关"),
    ("SEC-SOC-PRO-BASE", "态势底座", "态势感知/安全运营一体机底座",     True, "=P_SEC_SOC_PRO_BASE", "行业基准", "态势感知分析一体机"),
    ("SEC-HSM-PRO-BASE", "密码底座", "密码机/签名验签安全硬件底座",     True, "=P_SEC_HSM_PRO_BASE", "行业基准", "国密硬件密码机"),
]

# 3. 5 大报价族 × 22 套标准配置模板
TEMPLATES_DEF = [
    ("T-FW-ENTRY", "防火墙与UTM", "入门/分支防火墙(1-4G)", "入门主机底座 + 基础威胁特征库（满配+冗余电源+万兆卡）", 1, 2, "项扩展", [
        ("SEC-FW-ENTRY-BASE", 1, 1, False), ("SEC-LIC-THREAT", 1, 1, False), ("SEC-PSU-RED", 0, 1, True), ("SEC-NIC-10G", 0, 1, True),
    ]),
    ("T-FW-MID", "防火墙与UTM", "中端盒式NGFW(4-15G)", "中端盒式底座 + 企业威胁许可 + 冗余电源（满配+2张万兆卡）", 1, 2, "张扩展卡", [
        ("SEC-FW-MID-BASE", 1, 1, False), ("SEC-LIC-ENT", 1, 1, False), ("SEC-PSU-RED", 1, 1, False), ("SEC-NIC-10G", 0, 2, True),
    ]),
    ("T-FW-HIGH", "防火墙与UTM", "高端盒式万兆防火墙(15-60G)", "高端盒式底座 + 2×10G吞吐许可 + 企业威胁许可 + 冗余电源 + 万兆卡", 2, 4, "×10G许可", [
        ("SEC-FW-HIGH-BASE", 1, 1, False), ("SEC-LIC-THRU-10G", 2, 4, True), ("SEC-LIC-ENT", 1, 1, False),
        ("SEC-PSU-RED", 1, 1, False), ("SEC-NIC-10G", 1, 2, True),
    ]),
    ("T-FW-CHASSIS-M", "防火墙与UTM", "中大型框式防火墙(2-4槽)", "框式机箱底座 + 半配2×40G业务板（满配4板）+ 企业威胁许可 + 冗余电源", 2, 4, "块业务板", [
        ("SEC-FW-CHM-BASE", 1, 1, False), ("SEC-MOD-SPU-40G", 2, 4, True), ("SEC-LIC-ENT", 1, 2, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-FW-CHASSIS-H", "防火墙与UTM", "旗舰数据中心框式防火墙(6-8槽)", "旗舰双主控机箱 + 半配3×100G业务板（满配6板）+ 企业威胁许可", 3, 6, "块业务板", [
        ("SEC-FW-CHH-BASE", 1, 1, False), ("SEC-MOD-SPU-100G", 3, 6, True), ("SEC-LIC-ENT", 2, 2, False), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-FW-ULTRA", "防火墙与UTM", "超大型核心框式防火墙(10+槽)", "超大型核心机箱 + 半配6×100G业务板（满配12板）+ 企业威胁许可", 6, 12, "块业务板", [
        ("SEC-FW-ULT-BASE", 1, 1, False), ("SEC-MOD-SPU-100G", 6, 12, True), ("SEC-LIC-ENT", 2, 4, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-IPS-S", "IPS/IDS/抗DDoS", "入门/分支IPS/IDS(1-4G)", "入门IPS底座 + Bypass接口卡 + 基础特征库", 1, 2, "张接口卡", [
        ("SEC-IPS-S-BASE", 1, 1, False), ("SEC-NIC-BYPASS", 1, 2, True), ("SEC-LIC-THREAT", 1, 1, False),
    ]),
    ("T-IPS-M", "IPS/IDS/抗DDoS", "中端企业级IPS/IDS(4-20G)", "中端IPS底座 + Bypass接口卡 + 企业威胁许可 + 冗余电源", 1, 2, "张接口卡", [
        ("SEC-IPS-M-BASE", 1, 1, False), ("SEC-NIC-BYPASS", 1, 2, True), ("SEC-LIC-ENT", 1, 1, False), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-IPS-H", "IPS/IDS/抗DDoS", "高端万兆IPS/IDS(20G+)", "高端IPS底座 + 2×10G吞吐许可 + 2×Bypass卡 + 企业威胁许可", 2, 4, "×10G许可", [
        ("SEC-IPS-H-BASE", 1, 1, False), ("SEC-LIC-THRU-10G", 2, 4, True), ("SEC-NIC-BYPASS", 2, 4, True),
        ("SEC-LIC-ENT", 1, 1, False), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-DDOS-STD", "IPS/IDS/抗DDoS", "标准抗DDoS清洗/检测(10-40G)", "标准抗DDoS底座 + 1×40G清洗引擎 + Bypass卡 + 冗余电源", 1, 2, "×40G引擎", [
        ("SEC-DDOS-STD-BASE", 1, 1, False), ("SEC-MOD-DDOS-40G", 1, 2, True), ("SEC-NIC-BYPASS", 1, 2, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-DDOS-PRO", "IPS/IDS/抗DDoS", "高端数据中心抗DDoS(80G+)", "高端抗DDoS机箱 + 2×40G清洗引擎（满配4引擎）+ 2×Bypass卡", 2, 4, "×40G引擎", [
        ("SEC-DDOS-PRO-BASE", 1, 1, False), ("SEC-MOD-DDOS-40G", 2, 4, True), ("SEC-NIC-BYPASS", 2, 4, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-AUD-STD", "安全审计/堡垒机/漏扫", "标准日志/数据库安全审计", "标准审计底座 + 1×4TB审计存储 + 1×100资产许可（满配3许可）", 1, 3, "×100资产", [
        ("SEC-AUD-STD-BASE", 1, 1, False), ("SEC-STO-4TB", 1, 2, True), ("SEC-LIC-AUD-100", 1, 3, True), ("SEC-PSU-RED", 0, 1, True),
    ]),
    ("T-AUD-PRO", "安全审计/堡垒机/漏扫", "高端大数据安全审计", "高端审计底座 + 4×4TB存储 + 2×100资产许可 + 冗余电源", 2, 4, "×100资产", [
        ("SEC-AUD-PRO-BASE", 1, 1, False), ("SEC-STO-4TB", 4, 8, True), ("SEC-LIC-AUD-100", 2, 4, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-BAS-STD", "安全审计/堡垒机/漏扫", "运维安全审计堡垒机", "堡垒机底座 + 2×100资产许可（满配4许可）+ 2×4TB审计盘 + 冗余电源", 2, 4, "×100资产", [
        ("SEC-BAS-STD-BASE", 1, 1, False), ("SEC-LIC-AUD-100", 2, 4, True), ("SEC-STO-4TB", 2, 4, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-SCAN-STD", "安全审计/堡垒机/漏扫", "综合漏洞扫描评估系统", "漏扫主机底座 + 企业威胁/漏洞规则库 + 冗余电源", 1, 2, "套规则库", [
        ("SEC-SCAN-STD-BASE", 1, 1, False), ("SEC-LIC-ENT", 1, 2, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-AC-STD", "上网行为/VPN/网闸/防病毒", "上网行为管理网关", "行为管理底座 + 企业应用/URL特征库 + 1×4TB日志盘 + 冗余电源", 1, 2, "×4TB日志", [
        ("SEC-AC-STD-BASE", 1, 1, False), ("SEC-LIC-ENT", 1, 1, False), ("SEC-STO-4TB", 1, 2, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-VPN-S", "上网行为/VPN/网闸/防病毒", "入门/分支VPN安全网关", "分支VPN底座 + 1×500并发授权（满配2授权）", 1, 2, "×500并发", [
        ("SEC-VPN-S-BASE", 1, 1, False), ("SEC-LIC-VPN-500", 1, 2, True), ("SEC-PSU-RED", 0, 1, True),
    ]),
    ("T-VPN-H", "上网行为/VPN/网闸/防病毒", "企业级高并发/国密VPN网关", "核心VPN底座 + 2×500并发授权 + 国密硬件加密卡 + 冗余电源", 2, 4, "×500并发", [
        ("SEC-VPN-H-BASE", 1, 1, False), ("SEC-LIC-VPN-500", 2, 4, True), ("SEC-HSM-CARD", 1, 2, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-GAP-STD", "上网行为/VPN/网闸/防病毒", "安全隔离网闸/防病毒网关", "双主机隔离网闸底座 + 基础特征库 + 冗余电源（满配+万兆卡）", 1, 2, "张扩展卡", [
        ("SEC-GAP-STD-BASE", 1, 1, False), ("SEC-LIC-THREAT", 1, 1, False), ("SEC-PSU-RED", 1, 1, False), ("SEC-NIC-10G", 0, 1, True),
    ]),
    ("T-WAF-STD", "其它安全产品", "Web应用防火墙(WAF)", "WAF主机底座 + 企业WAF规则与威胁许可 + 冗余电源（满配+万兆卡）", 1, 2, "张扩展卡", [
        ("SEC-WAF-STD-BASE", 1, 1, False), ("SEC-LIC-ENT", 1, 1, False), ("SEC-PSU-RED", 1, 1, False), ("SEC-NIC-10G", 0, 2, True),
    ]),
    ("T-SOC-PRO", "其它安全产品", "态势感知/安全运营一体机", "态势感知底座 + 大数据分析核心许可 + 4×4TB存储 + 冗余电源", 4, 8, "×4TB存储", [
        ("SEC-SOC-PRO-BASE", 1, 1, False), ("SEC-LIC-SOC", 1, 1, False), ("SEC-STO-4TB", 4, 8, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
    ("T-HSM-PRO", "其它安全产品", "密码机/专有安全硬件", "国密密码机底座 + 2×硬件加密加速卡（满配4卡）+ 冗余电源", 2, 4, "张加密卡", [
        ("SEC-HSM-PRO-BASE", 1, 1, False), ("SEC-HSM-CARD", 2, 4, True), ("SEC-PSU-RED", 1, 1, False),
    ]),
]

# 4. 品牌梯队系数（仅作用于核心安全主机/机箱底座）
INTL_T1_KW = ("palo alto", "checkpoint", "check point", "f5", "imperva", "arbor", "radware", "citrix", "a10", "fortinet", "飞塔", "思科", "cisco", "瞻博", "juniper")
DOM_PRO_KW = ("深信服", "sangfor", "绿盟", "nsfocus", "山石", "hillstone", "迪普", "dptech", "天融信", "topsec", "奇安信", "网神", "secworld", "启明星辰", "venus", "安恒", "das-security", "华为", "huawei", "新华三", "h3c", "浪潮", "inspur")


def _infer_brand_tier(mfr: str) -> Tuple[str, float, str]:
    low = (mfr or "").lower()
    if any(k in low for k in INTL_T1_KW):
        return ("国际一线", 1.25, "国际主流网络安全旗舰品牌")
    if any(k in low for k in DOM_PRO_KW):
        return ("国产一线", 1.05, "国内头部网络安全品牌")
    return ("国产主流", 0.92, "常规国产安全设备品牌")


def _clean_str(val) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    return "" if s in ("—", "-", "None", "null", "N/A") else s


def parse_rack_units(text: str, inv_u) -> Optional[float]:
    if text:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:RU|U)\b", text, re.I)
        if m:
            v = float(m.group(1))
            if 0.5 <= v <= 48:
                return v
    if isinstance(inv_u, (int, float)) and 0.5 <= float(inv_u) <= 48:
        return float(inv_u)
    return None


def parse_form_and_slots(u_text: str, slot_text: str, model: str) -> Tuple[Optional[str], Optional[int]]:
    combined = f"{u_text} {slot_text} {model}"
    low = combined.lower()
    slots: Optional[int] = None
    for pat in (
        r"(\d+)\s*(?:个)?(?:业务|扩展|通用|插|接口|模块)?槽位?",
        r"(\d+)\s*(?:slots?|expansion\s+slots?)",
    ):
        m = re.search(pat, slot_text or "", re.I)
        if m:
            n = int(m.group(1))
            if 1 <= n <= 24:
                slots = n
                break
    if any(k in low for k in ("框式", "模块化", "chassis", "modular")) or (slots is not None and slots >= 6):
        ff = "框式"
    elif any(k in low for k in ("桌面", "desktop", "台式")):
        ff = "桌面"
    elif any(k in low for k in ("盒式", "机架", "1u", "2u", "rack")):
        ff = "盒式"
    else:
        ff = None
    return ff, slots


def parse_throughput_gbps(text: str) -> Optional[float]:
    if not text:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*T(?:bps|b/s|G)?\b", text, re.I)
    if m and "tb" not in text[m.start():m.end()+2].lower():
        v = float(m.group(1)) * 1000.0
        if 10.0 <= v <= 20000.0:
            return round(v, 2)
    m = re.search(r"(\d+(?:\.\d+)?)\s*G(?:bps|b/s|bit/s)?", text, re.I)
    if m:
        v = float(m.group(1))
        if 0.1 <= v <= 10000.0:
            return round(v, 2)
    m = re.search(r"(\d+(?:\.\d+)?)\s*M(?:bps|b/s)?", text, re.I)
    if m:
        v = float(m.group(1)) / 1000.0
        if 0.01 <= v <= 100.0:
            return round(v, 3)
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*$", text)
    if m:
        v = float(m.group(1))
        if 0.1 <= v <= 10000.0:
            return round(v, 2)
    return None


def parse_wan_number(text: str) -> Optional[float]:
    if not text:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*亿", text)
    if m:
        return round(float(m.group(1)) * 10000.0, 2)
    m = re.search(r"(\d+(?:\.\d+)?)\s*万", text)
    if m:
        return round(float(m.group(1)), 2)
    m = re.search(r"(\d+(?:\.\d+)?)\s*M\b", text, re.I)
    if m:
        return round(float(m.group(1)) * 100.0, 2)
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*$", text)
    if m:
        v = float(m.group(1))
        if 0.1 <= v <= 1000000.0:
            return round(v, 2)
    return None


def parse_storage_tb(text: str) -> Optional[float]:
    if not text:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*T[B]?\s*[*×xX]\s*(\d+)", text, re.I)
    if m:
        return round(float(m.group(1)) * float(m.group(2)), 2)
    m = re.search(r"(\d+)\s*[*×xX]\s*(\d+(?:\.\d+)?)\s*T[B]?", text, re.I)
    if m:
        return round(float(m.group(1)) * float(m.group(2)), 2)
    m = re.search(r"(\d+(?:\.\d+)?)\s*T[B]?\b", text, re.I)
    if m:
        v = float(m.group(1))
        if 0.5 <= v <= 512.0:
            return round(v, 2)
    return None


def classify_security_device(
    sheet: str,
    cat3: str,
    subclass: str,
    model: str,
    series: str,
    price: Optional[float],
    rack_u: Optional[float],
    form_factor: Optional[str],
    slots: Optional[int],
    fw_gbps: Optional[float],
) -> Tuple[str, str, str]:
    p = float(price or 0.0)
    txt = f"{cat3} {subclass} {series} {model}".lower()

    # 1. 防火墙与UTM
    if sheet.startswith("A_") or cat3 in ("防火墙", "UTM安全网关"):
        is_chassis = (form_factor == "框式") or (rack_u is not None and rack_u >= 4) or (slots is not None and slots >= 6)
        if (fw_gbps is not None and fw_gbps >= 500) or (slots is not None and slots >= 10) or p >= 900000:
            return ("防火墙与UTM", "T-FW-ULTRA", f"超大型框式防火墙({fw_gbps or '规格/价位'}级)")
        if (fw_gbps is not None and fw_gbps >= 200) or (is_chassis and p >= 420000) or p >= 420000:
            return ("防火墙与UTM", "T-FW-CHASSIS-H", "旗舰数据中心框式防火墙")
        if is_chassis or (fw_gbps is not None and fw_gbps >= 60) or p >= 210000:
            return ("防火墙与UTM", "T-FW-CHASSIS-M", "中大型框式防火墙")
        if (fw_gbps is not None and fw_gbps >= 15) or p >= 95000:
            return ("防火墙与UTM", "T-FW-HIGH", "高端盒式万兆防火墙")
        if (fw_gbps is not None and fw_gbps >= 4) or p >= 35000:
            return ("防火墙与UTM", "T-FW-MID", "中端盒式NGFW")
        return ("防火墙与UTM", "T-FW-ENTRY", "入门/分支防火墙")

    # 2. IPS/IDS/抗DDoS
    if sheet.startswith("B_") or cat3 in ("IPS入侵防御", "IDS入侵检测", "防DDoS攻击"):
        if cat3 == "防DDoS攻击" or "ddos" in txt or "抗d" in txt or "清洗" in txt:
            if (fw_gbps is not None and fw_gbps >= 60) or p >= 210000:
                return ("IPS/IDS/抗DDoS", "T-DDOS-PRO", "高端数据中心抗DDoS清洗")
            return ("IPS/IDS/抗DDoS", "T-DDOS-STD", "标准抗DDoS清洗/检测")
        if (fw_gbps is not None and fw_gbps >= 20) or p >= 135000:
            return ("IPS/IDS/抗DDoS", "T-IPS-H", "高端万兆IPS/IDS")
        if (fw_gbps is not None and fw_gbps >= 4) or p >= 45000:
            return ("IPS/IDS/抗DDoS", "T-IPS-M", "中端企业级IPS/IDS")
        return ("IPS/IDS/抗DDoS", "T-IPS-S", "入门/分支IPS/IDS")

    # 3. 安全审计/堡垒机/漏扫
    if sheet.startswith("C_") or cat3 in ("安全审计", "堡垒机", "漏洞扫描"):
        if cat3 == "堡垒机" or "堡垒" in txt or "bastion" in txt or "运维审计" in txt:
            return ("安全审计/堡垒机/漏扫", "T-BAS-STD", "运维安全审计堡垒机")
        if cat3 == "漏洞扫描" or "漏扫" in txt or "漏洞" in txt or "scan" in txt:
            return ("安全审计/堡垒机/漏扫", "T-SCAN-STD", "综合漏洞扫描系统")
        if p >= 115000:
            return ("安全审计/堡垒机/漏扫", "T-AUD-PRO", "高端大数据安全审计")
        return ("安全审计/堡垒机/漏扫", "T-AUD-STD", "标准日志/数据库安全审计")

    # 4. 上网行为/VPN/网闸/防病毒
    if sheet.startswith("D_") or cat3 in ("上网行为管理", "VPN", "网闸", "防病毒网关"):
        if cat3 == "上网行为管理" or "行为" in txt:
            return ("上网行为/VPN/网闸/防病毒", "T-AC-STD", "上网行为管理网关")
        if cat3 == "VPN" or "vpn" in txt:
            if p >= 75000:
                return ("上网行为/VPN/网闸/防病毒", "T-VPN-H", "企业级高并发/国密VPN网关")
            return ("上网行为/VPN/网闸/防病毒", "T-VPN-S", "入门/分支VPN网关")
        return ("上网行为/VPN/网闸/防病毒", "T-GAP-STD", "安全隔离网闸/防病毒网关")

    # 5. 其它安全产品
    if any(k in txt for k in ("密码", "加密", "签名", "验签", "hsm", "kms", "ca")):
        return ("其它安全产品", "T-HSM-PRO", "密码机/专有安全硬件")
    if any(k in txt for k in ("态势", "soc", "siem", "大数据", "安管", "探针", "沙箱", "零信任")) or p >= 145000:
        return ("其它安全产品", "T-SOC-PRO", "态势感知/安全运营一体机")
    return ("其它安全产品", "T-WAF-STD", "Web应用防火墙(WAF)与安全网关")


def _extract_site(url: str) -> str:
    if not url:
        return "official"
    try:
        host = urlparse(url).netloc.lower()
        return host.replace("www.", "")[:64] or "official"
    except Exception:
        return "official"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库")
    args = parser.parse_args()

    if not XLSX_RESULT.exists():
        raise FileNotFoundError(f"未找到任务13采集结果文件: {XLSX_RESULT}")

    wb = openpyxl.load_workbook(XLSX_RESULT, read_only=True, data_only=True)
    parsed_rows = []
    all_brands = Counter()
    seq = 0

    for sname in wb.sheetnames:
        if sname.startswith("0_"):
            continue
        ws = wb[sname]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        h_idx = {h: i for i, h in enumerate(headers)}

        def _get(r, *names):
            for n in names:
                if n in h_idx and h_idx[n] < len(r):
                    return r[h_idx[n]]
                for hh, ii in h_idx.items():
                    if n in hh and ii < len(r):
                        return r[ii]
            return None

        for r in rows[1:]:
            sid = _clean_str(_get(r, "标准ID"))
            if not sid:
                continue
            seq += 1
            mfr = _clean_str(_get(r, "厂商")) or "未知厂商"
            series = _clean_str(_get(r, "设备系列"))
            model = _clean_str(_get(r, "设备型号")) or sid
            cat3 = _clean_str(_get(r, "原三级分类"))
            raw_price = _get(r, "原整机价(元)")
            orig_price = float(raw_price) if isinstance(raw_price, (int, float)) and raw_price > 0 else None
            inv_u = _get(r, "库内U高")
            old_summary = _clean_str(_get(r, "已有规格摘要"))

            subclass = _clean_str(_get(r, "核实子类", "核实真实产品子类"))
            u_text = _clean_str(_get(r, "形态/机架高度"))
            slot_text = _clean_str(_get(r, "盒式/框式及扩展槽位数"))
            fw_text = _clean_str(_get(r, "防火墙吞吐量", "检测/清洗吞吐量", "吞吐量/交换速率"))
            threat_text = _clean_str(_get(r, "威胁防护/IPS吞吐"))
            conn_text = _clean_str(_get(r, "最大并发连接数", "最大并发用户/隧道数"))
            cps_text = _clean_str(_get(r, "每秒新建连接数"))
            perf_text = _clean_str(_get(r, "核心性能指标"))
            sto_text = _clean_str(_get(r, "本地存储容量"))
            iface_text = _clean_str(_get(r, "固定业务接口", "业务接口与Bypass", "网络接口配置", "业务接口配置"))
            pwr_text = _clean_str(_get(r, "电源配置"))
            life_text = _clean_str(_get(r, "发布年份/EOS/EOSL"))
            status_raw = _clean_str(_get(r, "采集状态"))
            grade = _clean_str(_get(r, "来源分级"))[:16]
            url = _clean_str(_get(r, "官方出处URL"))
            ev_file = _clean_str(_get(r, "证据存档文件名"))[:256]
            remark = _clean_str(_get(r, "采集备注"))

            rack_u = parse_rack_units(u_text, inv_u)
            ff, slots = parse_form_and_slots(u_text, slot_text, model)
            fw_gbps = parse_throughput_gbps(fw_text or perf_text)
            threat_gbps = parse_throughput_gbps(threat_text)
            conn_w = parse_wan_number(conn_text)
            cps_w = parse_wan_number(cps_text)
            sto_tb = parse_storage_tb(sto_text or u_text)

            is_verified = bool(grade in ("A", "B") and url)
            verify_status = "官网已核实" if grade == "A" else ("官网部分核实" if grade == "B" else "模型初算")

            fam, tpl_id, basis = classify_security_device(
                sname, cat3, subclass, model, series, orig_price, rack_u, ff, slots, fw_gbps
            )
            summary_parts = []
            if u_text:
                summary_parts.append(f"形态:{u_text[:40]}")
            if fw_text:
                summary_parts.append(f"吞吐:{fw_text[:40]}")
            elif perf_text:
                summary_parts.append(f"性能:{perf_text[:60]}")
            if iface_text:
                summary_parts.append(f"接口:{iface_text[:60]}")
            if pwr_text:
                summary_parts.append(f"电源:{pwr_text[:40]}")
            spec_summary = " | ".join(summary_parts) if summary_parts else old_summary

            all_brands[mfr] += 1
            parsed_rows.append({
                "seq_no": seq,
                "standard_id": sid,
                "source_sheet": sname[:64],
                "manufacturer": mfr[:128],
                "series": series[:128] or None,
                "model": model[:256],
                "category_3": cat3[:64] or None,
                "verified_subclass": subclass[:128] or None,
                "security_family": fam[:64],
                "template_id": tpl_id[:64],
                "original_price": orig_price,
                "classify_basis": basis,
                "verify_status": verify_status,
                "rack_units": rack_u,
                "form_factor": ff[:64] if ff else None,
                "expansion_slots": slots,
                "fw_throughput_gbps": fw_gbps,
                "threat_throughput_gbps": threat_gbps,
                "max_connections_w": conn_w,
                "cps_w": cps_w,
                "storage_tb": sto_tb,
                "interface_spec": iface_text[:1000] if iface_text else None,
                "power_spec": pwr_text[:128] if pwr_text else None,
                "spec_summary": spec_summary[:1000] if spec_summary else None,
                "source_level": grade or None,
                "source_url": url or None,
                "evidence_file": ev_file or None,
                "release_lifecycle": life_text[:128] if life_text else None,
                "is_verified": is_verified,
                "spec_fields": [
                    ("核实子类", subclass),
                    ("形态/机架高度(U)", u_text[:300]),
                    ("盒式/框式及扩展槽位数", slot_text[:300]),
                    ("吞吐量/性能指标", (fw_text or perf_text)[:300]),
                    ("威胁防护/IPS吞吐", threat_text[:200]),
                    ("最大并发连接/用户数", conn_text[:200]),
                    ("每秒新建连接数", cps_text[:200]),
                    ("本地存储容量", sto_text[:200]),
                    ("业务接口配置", iface_text[:400]),
                    ("电源配置", pwr_text[:200]),
                    ("生命周期", life_text[:200]),
                    ("来源分级", grade),
                    ("证据存档文件", ev_file),
                    ("采集备注", remark[:400]),
                ],
            })

    db = SessionLocal()
    changes = Counter()
    try:
        # 1. Params
        ex_params = {p.name: p for p in db.query(SecurityPricingParam).all()}
        for idx, (sec, name, label, val, formula, note) in enumerate(PARAMS, start=1):
            if name not in ex_params:
                db.add(SecurityPricingParam(
                    sort_order=idx, section=sec, name=name, label=label,
                    value=val, formula=formula, note=note,
                ))
                changes["param_added"] += 1

        # 2. Parts
        ex_parts = {p.pn: p for p in db.query(SecurityPricingPart).all()}
        for idx, (pn, pcls, desc, apply_bc, formula, nature, remark) in enumerate(PARTS, start=1):
            if pn not in ex_parts:
                db.add(SecurityPricingPart(
                    sort_order=idx, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=apply_bc, price_value=None, price_formula=formula,
                    price_nature=nature, price_source="任务13安全设备定价模型v1.0",
                    price_date="2026-11-28", remark=remark,
                ))
                changes["part_added"] += 1

        # 3. Templates & BOMs
        ex_tpls = {t.template_id: t for t in db.query(SecurityPricingTemplate).all()}
        for idx, (tid, fam, name, cfg, std_u, full_u, u_lbl, bom_items) in enumerate(TEMPLATES_DEF, start=1):
            if tid not in ex_tpls:
                db.add(SecurityPricingTemplate(
                    sort_order=idx, template_id=tid, family=fam, name=name,
                    standard_config=cfg, std_unit_count=std_u, full_unit_count=full_u,
                    unit_label=u_lbl, note="安全设备定价模型v1.0",
                ))
                changes["template_added"] += 1
            cur_boms = db.query(SecurityPricingBom).filter(SecurityPricingBom.template_id == tid).all()
            if not cur_boms:
                for b_idx, (pn, q, fq, sc) in enumerate(bom_items, start=1):
                    db.add(SecurityPricingBom(
                        sort_order=b_idx, template_id=tid, pn=pn,
                        qty=float(q), full_qty=float(fq), is_scalable=sc,
                    ))
                    changes["bom_added"] += 1

        # 4. Brands
        ex_brands = {b.manufacturer: b for b in db.query(SecurityPricingBrand).all()}
        for idx, (mfr, _cnt) in enumerate(all_brands.most_common(), start=1):
            if mfr not in ex_brands:
                tier, coef, note = _infer_brand_tier(mfr)
                db.add(SecurityPricingBrand(
                    sort_order=idx, manufacturer=mfr[:128], tier_label=tier,
                    coefficient=coef, note=note,
                ))
                changes["brand_added"] += 1

        db.flush()

        # 5. Upsert DeviceSpecProduct for verified A/B rows (keyed by product_code = standard_id)
        existing_specs = {
            sp.product_code: sp
            for sp in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.device_category == "安全设备").all()
            if sp.product_code
        }
        spec_id_map = {}
        for item in parsed_rows:
            if not item["is_verified"]:
                continue
            sid = item["standard_id"]
            sp = existing_specs.get(sid)
            fields_non_empty = [(k, v) for k, v in item["spec_fields"] if v]
            if sp is None:
                sp = DeviceSpecProduct(
                    batch="安全-任务13核实",
                    source="安全设备规格采集(任务13)",
                    product_code=sid,
                    manufacturer=item["manufacturer"],
                    series=item["series"],
                    model=item["model"],
                    device_category="安全设备",
                    site=_extract_site(item["source_url"] or ""),
                    channel_type="官网" if item["source_level"] == "A" else "授权渠道",
                    page_url=item["source_url"] or "",
                    pdf_filename=(item["evidence_file"] or "")[:250] or None,
                    collect_date=COLLECT_DATE,
                    collection_result="已提取",
                    field_count=len(fields_non_empty),
                )
                db.add(sp)
                db.flush()
                for f_idx, (fk, fv) in enumerate(fields_non_empty, start=1):
                    db.add(DeviceSpecField(
                        product_id=sp.id, section=SPEC_SECTION,
                        field_name=fk, field_value=fv, sort_order=f_idx,
                    ))
                existing_specs[sid] = sp
                changes["spec_added"] += 1
            spec_id_map[sid] = sp.id

        # 6. Upsert SecurityDevice
        ex_devs = {d.standard_id: d for d in db.query(SecurityDevice).all() if d.standard_id}
        for item in parsed_rows:
            sid = item["standard_id"]
            sp_id = spec_id_map.get(sid)
            if sid not in ex_devs:
                db.add(SecurityDevice(
                    seq_no=item["seq_no"],
                    standard_id=sid,
                    source_sheet=item["source_sheet"],
                    manufacturer=item["manufacturer"],
                    series=item["series"],
                    model=item["model"],
                    category_3=item["category_3"],
                    verified_subclass=item["verified_subclass"],
                    security_family=item["security_family"],
                    template_id=item["template_id"],
                    original_price=item["original_price"],
                    classify_basis=item["classify_basis"],
                    verify_status=item["verify_status"],
                    spec_product_id=sp_id,
                    spec_match_method="task13_verified" if sp_id else None,
                    rack_units=item["rack_units"],
                    form_factor=item["form_factor"],
                    expansion_slots=item["expansion_slots"],
                    fw_throughput_gbps=item["fw_throughput_gbps"],
                    threat_throughput_gbps=item["threat_throughput_gbps"],
                    max_connections_w=item["max_connections_w"],
                    cps_w=item["cps_w"],
                    storage_tb=item["storage_tb"],
                    interface_spec=item["interface_spec"],
                    power_spec=item["power_spec"],
                    spec_summary=item["spec_summary"],
                    source_level=item["source_level"],
                    source_url=item["source_url"],
                    evidence_file=item["evidence_file"],
                    release_lifecycle=item["release_lifecycle"],
                ))
                changes["device_added"] += 1

        db.flush()
        ctx = load_security_context(db)
        all_devs = db.query(SecurityDevice).filter(SecurityDevice.is_archived == False).all()
        ratios = []
        fam_cnt = Counter()
        for d in all_devs:
            res = ctx.compute_device(d)
            fam_cnt[d.security_family] += 1
            if res["price_ratio"] is not None:
                ratios.append(res["price_ratio"])

        med = statistics.median(ratios) if ratios else 0.0
        in_band = sum(1 for r in ratios if 0.5 <= r <= 2.0) * 100.0 / max(len(ratios), 1)
        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print(f"Total devices={len(all_devs)}, family_dist={dict(fam_cnt)}")
        print(f"Price fit: n={len(ratios)}, median_ratio={med:.3f}, [0.5, 2.0]={in_band:.1f}%")

        if args.apply:
            db.commit()
            print("Committed successfully.")
        else:
            db.rollback()
            print("Preview rolled back.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

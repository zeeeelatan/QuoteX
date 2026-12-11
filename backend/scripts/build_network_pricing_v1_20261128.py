"""网络设备定价模型 v1.0 全量入库与任务 12 规格库溯源回写（14,059 台，100% 幂等）。

数据源：pilot/采集任务_20261126/12_网络设备全量规格参数采集_结果_2026-11-28.xlsx
覆盖 5 大报价族 × 24 套标准配置模板（全量 9 个原三级分类，14,059 台设备）：
- 以太网交换机 (7,405)：T-SW-SOHO / T-SW-ACC-GE / T-SW-ACC-POE / T-SW-AGG-10G / T-SW-DC-TOR / T-SW-CHASSIS-M / T-SW-CHASSIS-H
- 路由器 (3,248)：T-RTR-SOHO / T-RTR-BR-S / T-RTR-BR-M / T-RTR-AGG-H / T-RTR-CORE
- 无线网络设备 (1,518)：T-WL-AP-STD / T-WL-AP-PRO / T-WL-AC-S / T-WL-AC-H
- 负载均衡 (733)：T-LB-ENTRY / T-LB-MID / T-LB-HIGH
- 程控与光传输及其他 (1,155)：T-OPT-TRCV / T-OPT-OLT / T-OPT-OTN / T-PBX-STD / T-PBX-ENT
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
from app.models.network_pricing import (
    NetworkDevice,
    NetworkPricingBom,
    NetworkPricingBrand,
    NetworkPricingParam,
    NetworkPricingPart,
    NetworkPricingTemplate,
)
from app.network_pricing.engine import load_network_context

XLSX_RESULT = (
    Path(__file__).resolve().parents[2]
    / "pilot" / "采集任务_20261126" / "12_网络设备全量规格参数采集_结果_2026-11-28.xlsx"
)
COLLECT_DATE = "2026-11-28"
SPEC_SECTION = "任务12核实规格"

# 1. 网络设备推算规则命名参数（36 项）
PARAMS = [
    # 通用扩展模块/板卡/光模块/电源/许可（apply_brand_coef=False）
    ("网络扩展与板卡", "P_NET_SFP_10G",     "万兆SFP+光模块/上行模块",        900.0, None, "交换机/路由器万兆光模块"),
    ("网络扩展与板卡", "P_NET_QSFP_100G",   "100G QSFP28 高速光模块",        3200.0, None, "数据中心叶交换机/核心高速光模块"),
    ("网络扩展与板卡", "P_NET_PSU_RED",     "双冗余热插拔电源模块",          2400.0, None, "核实双冗余电源时自动标配"),
    ("网络扩展与板卡", "P_NET_POE_PSU",     "PoE+大功率供电电源升级模块",    1800.0, None, "PoE接入交换机供电电源组件"),
    ("网络扩展与板卡", "P_NET_LC_48G",      "框式48口千兆/万兆业务板卡",    24000.0, None, "园区框式交换机单槽位业务线卡"),
    ("网络扩展与板卡", "P_NET_LC_100G",     "框式36口100G/400G核心业务板卡",85000.0, None, "数据中心旗舰框式交换机业务板卡"),
    ("网络扩展与板卡", "P_NET_RTR_LC",      "框式路由器高速广域网接口板卡", 38000.0, None, "汇聚/核心框式路由器单槽业务板"),
    ("网络扩展与板卡", "P_NET_OTN_LC",      "OTN/SDH光传送波分业务单板",    36000.0, None, "光传送网元单槽位支路/线路板卡"),
    ("网络扩展与板卡", "P_NET_PBX_BRD",     "程控交换机32路用户/中继板卡",   3800.0, None, "PBX模拟/数字分机与中继扩展板"),
    ("网络许可与授权", "P_NET_LIC_AP64",    "无线AC 64-AP 管理授权许可包",   4800.0, None, "按AC最大管理AP数半配/满配驱动"),
    ("网络许可与授权", "P_NET_LIC_LB_ADV",  "负载均衡高级应用交付/SSL许可", 32000.0, None, "L4/L7负载均衡与SSL卸载功能许可"),
    ("网络许可与授权", "P_NET_LIC_OLT",     "OLT PON业务板卡与光模块组",    12000.0, None, "光接入OLT 16口GPON/XGPON业务板"),
    # 核心主机/框式机箱底座（apply_brand_coef=True）
    ("交换机底座",     "P_NET_SW_SOHO",     "SOHO/桌面小口接入交换机底座",    650.0, None, "5/8/16口桌面非网管或简易网管"),
    ("交换机底座",     "P_NET_SW_ACC_GE",   "千兆盒式网管接入交换机底座",    3400.0, None, "24/48口企业级千兆接入交换机"),
    ("交换机底座",     "P_NET_SW_ACC_POE",  "PoE+盒式接入交换机主机底座",    5600.0, None, "24/48口PoE+企业接入交换机"),
    ("交换机底座",     "P_NET_SW_AGG_10G",  "万兆汇聚/全光盒式交换机底座",  14500.0, None, "24/48口千兆/万兆三层汇聚交换机"),
    ("交换机底座",     "P_NET_SW_DC_TOR",   "数据中心25G/100G盒式叶交换机", 46000.0, None, "数据中心高密万兆/25G/100G TOR"),
    ("交换机底座",     "P_NET_SW_CHM",      "中大型园区框式交换机主控机箱", 82000.0, None, "4-8槽园区汇聚/核心框式机箱(含双主控)"),
    ("交换机底座",     "P_NET_SW_CHH",      "旗舰数据中心框式交换机机箱",  210000.0, None, "8-16槽核心/DC旗舰框式机箱(含双主控)"),
    ("路由器底座",     "P_NET_RTR_SOHO",    "SOHO/小微企业桌面路由器底座",    320.0, None, "家用/小微有线或无线路由器"),
    ("路由器底座",     "P_NET_RTR_BR_S",    "中小企业分支路由器主机底座",    2400.0, None, "1U/桌面分支多WAN企业路由器"),
    ("路由器底座",     "P_NET_RTR_BR_M",    "企业级多业务汇聚路由器底座",   12500.0, None, "AR/ISR级企业汇聚多业务路由器"),
    ("路由器底座",     "P_NET_RTR_AGG_H",   "中大型框式汇聚路由器机箱",     48000.0, None, "2-6槽框式汇聚路由器(含主控)"),
    ("路由器底座",     "P_NET_RTR_CORE",    "运营商/核心集群框式路由器",   260000.0, None, "NE/ASR/MX级核心大容量框式路由器"),
    ("无线设备底座",   "P_NET_WL_AP_STD",   "室内吸顶/面板无线AP主机底座",   1350.0, None, "企业级室内Wi-Fi 5/6无线AP"),
    ("无线设备底座",   "P_NET_WL_AP_PRO",   "高端高密/室外Wi-Fi 6E/7 AP",    3900.0, None, "室外防水/三频高密旗舰无线AP"),
    ("无线设备底座",   "P_NET_WL_AC_S",     "中小园区无线控制器AC底座",      9500.0, None, "1U盒式无线控制器AC主机"),
    ("无线设备底座",   "P_NET_WL_AC_H",     "大型园区/核心无线控制器AC",    46000.0, None, "高性能大容量无线控制器AC"),
    ("负载均衡底座",   "P_NET_LB_ENTRY",    "入门/标准应用交付负载均衡底座", 58000.0, None, "L4≤20Gbps企业应用交付设备"),
    ("负载均衡底座",   "P_NET_LB_MID",      "中高端企业级负载均衡主机底座", 165000.0, None, "L4 20-100Gbps高性能负载均衡"),
    ("负载均衡底座",   "P_NET_LB_HIGH",     "旗舰数据中心/框式负载均衡底座",420000.0, None, "L4 100Gbps+/高SSL TPS旗舰ADC"),
    ("光传输程控底座", "P_NET_OPT_TRCV",    "光端机/协议转换器/ONU底座",     1800.0, None, "光端机/收发器/协议转换器/ONU"),
    ("光传输程控底座", "P_NET_OPT_OLT",     "光接入OLT/小型传输机箱底座",   22000.0, None, "盒式/小型框式OLT光线路终端"),
    ("光传输程控底座", "P_NET_OPT_OTN",     "OTN/SDH大容量光传送网元机箱", 135000.0, None, "波分OTN/SDH光传送核心网元机箱"),
    ("光传输程控底座", "P_NET_PBX_STD",     "中小型程控交换机/IP-PBX底座",   4800.0, None, "中小企业电话程控交换机主机"),
    ("光传输程控底座", "P_NET_PBX_ENT",     "大型集团程控交换机/物联网核心", 62000.0, None, "大型企业程控交换机/物联网控制器"),
]

# 2. 网络部件库（36 个 PN）
PARTS = [
    ("NET-SFP-10G",     "光模块",   "万兆SFP+光模块/上行模块",         False, "=P_NET_SFP_10G",     "行业基准", "通用万兆上行光模块"),
    ("NET-QSFP-100G",   "光模块",   "100G QSFP28 高速光模块",          False, "=P_NET_QSFP_100G",   "行业基准", "数据中心高速光模块"),
    ("NET-PSU-RED",     "电源模块", "双冗余热插拔电源模块",            False, "=P_NET_PSU_RED",     "行业基准", "核实双冗余电源时自动标配"),
    ("NET-POE-PSU",     "PoE供电",  "PoE+大功率供电电源升级模块",      False, "=P_NET_POE_PSU",     "行业基准", "PoE交换机供电模块"),
    ("NET-LC-48G",      "业务板卡", "框式48口千兆/万兆业务板卡",       False, "=P_NET_LC_48G",      "行业基准", "按框式槽位数半配/满配伸缩"),
    ("NET-LC-100G",     "业务板卡", "框式36口100G/400G核心业务板卡",   False, "=P_NET_LC_100G",     "行业基准", "按旗舰框式槽位数半配/满配伸缩"),
    ("NET-RTR-LC",      "路由板卡", "框式路由器高速广域网接口板卡",    False, "=P_NET_RTR_LC",      "行业基准", "按框式路由器槽位伸缩"),
    ("NET-OTN-LC",      "波分板卡", "OTN/SDH光传送波分业务单板",       False, "=P_NET_OTN_LC",      "行业基准", "按光传送槽位半配/满配伸缩"),
    ("NET-PBX-BRD",     "程控板卡", "程控交换机32路用户/中继板卡",     False, "=P_NET_PBX_BRD",     "行业基准", "程控交换机分机板卡"),
    ("NET-LIC-AP64",    "无线许可", "无线AC 64-AP 管理授权许可包",     False, "=P_NET_LIC_AP64",    "行业基准", "按AC最大管理AP数动态驱动"),
    ("NET-LIC-LB-ADV",  "交付许可", "负载均衡高级应用交付/SSL许可",    False, "=P_NET_LIC_LB_ADV",  "行业基准", "负载均衡功能软件许可"),
    ("NET-LIC-OLT",     "光接入板", "OLT PON业务板卡与光模块组",       False, "=P_NET_LIC_OLT",     "行业基准", "OLT 16口PON业务板卡"),
    # 核心底座（apply_brand_coef=True）
    ("NET-SW-SOHO",     "交换底座", "SOHO/桌面小口接入交换机底座",     True,  "=P_NET_SW_SOHO",     "行业基准", "SOHO/桌面接入交换机"),
    ("NET-SW-ACC-GE",   "交换底座", "千兆盒式网管接入交换机底座",      True,  "=P_NET_SW_ACC_GE",   "行业基准", "千兆盒式网管交换机"),
    ("NET-SW-ACC-POE",  "交换底座", "PoE+盒式接入交换机主机底座",      True,  "=P_NET_SW_ACC_POE",  "行业基准", "PoE+企业接入交换机"),
    ("NET-SW-AGG-10G",  "交换底座", "万兆汇聚/全光盒式交换机底座",     True,  "=P_NET_SW_AGG_10G",  "行业基准", "万兆三层汇聚交换机"),
    ("NET-SW-DC-TOR",   "交换底座", "数据中心25G/100G盒式叶交换机",    True,  "=P_NET_SW_DC_TOR",   "行业基准", "数据中心TOR叶交换机"),
    ("NET-SW-CHM",      "交换底座", "中大型园区框式交换机主控机箱",    True,  "=P_NET_SW_CHM",      "行业基准", "园区框式交换机机箱"),
    ("NET-SW-CHH",      "交换底座", "旗舰数据中心框式交换机机箱",      True,  "=P_NET_SW_CHH",      "行业基准", "核心/DC旗舰框式机箱"),
    ("NET-RTR-SOHO",    "路由底座", "SOHO/小微企业桌面路由器底座",     True,  "=P_NET_RTR_SOHO",    "行业基准", "SOHO桌面路由器"),
    ("NET-RTR-BR-S",    "路由底座", "中小企业分支路由器主机底座",      True,  "=P_NET_RTR_BR_S",    "行业基准", "企业分支路由器"),
    ("NET-RTR-BR-M",    "路由底座", "企业级多业务汇聚路由器底座",      True,  "=P_NET_RTR_BR_M",    "行业基准", "多业务汇聚路由器"),
    ("NET-RTR-AGG-H",   "路由底座", "中大型框式汇聚路由器机箱",        True,  "=P_NET_RTR_AGG_H",   "行业基准", "框式汇聚路由器"),
    ("NET-RTR-CORE",    "路由底座", "运营商/核心集群框式路由器",       True,  "=P_NET_RTR_CORE",    "行业基准", "核心集群框式路由器"),
    ("NET-WL-AP-STD",   "无线底座", "室内吸顶/面板无线AP主机底座",     True,  "=P_NET_WL_AP_STD",   "行业基准", "室内标准无线AP"),
    ("NET-WL-AP-PRO",   "无线底座", "高端高密/室外Wi-Fi 6E/7 AP",      True,  "=P_NET_WL_AP_PRO",   "行业基准", "室外/高密旗舰AP"),
    ("NET-WL-AC-S",     "无线底座", "中小园区无线控制器AC底座",        True,  "=P_NET_WL_AC_S",     "行业基准", "中小园区AC控制器"),
    ("NET-WL-AC-H",     "无线底座", "大型园区/核心无线控制器AC",       True,  "=P_NET_WL_AC_H",     "行业基准", "大型园区核心AC"),
    ("NET-LB-ENTRY",    "负载底座", "入门/标准应用交付负载均衡底座",   True,  "=P_NET_LB_ENTRY",    "行业基准", "入门负载均衡ADC"),
    ("NET-LB-MID",      "负载底座", "中高端企业级负载均衡主机底座",    True,  "=P_NET_LB_MID",      "行业基准", "中高端负载均衡ADC"),
    ("NET-LB-HIGH",     "负载底座", "旗舰数据中心/框式负载均衡底座",   True,  "=P_NET_LB_HIGH",     "行业基准", "旗舰负载均衡ADC"),
    ("NET-OPT-TRCV",    "光传底座", "光端机/协议转换器/ONU底座",       True,  "=P_NET_OPT_TRCV",    "行业基准", "光端机/ONU"),
    ("NET-OPT-OLT",     "光传底座", "光接入OLT/小型传输机箱底座",      True,  "=P_NET_OPT_OLT",     "行业基准", "OLT光线路终端"),
    ("NET-OPT-OTN",     "光传底座", "OTN/SDH大容量光传送网元机箱",     True,  "=P_NET_OPT_OTN",     "行业基准", "OTN/SDH光传送核心"),
    ("NET-PBX-STD",     "程控底座", "中小型程控交换机/IP-PBX底座",     True,  "=P_NET_PBX_STD",     "行业基准", "中小型程控交换机"),
    ("NET-PBX-ENT",     "程控底座", "大型集团程控交换机/物联网核心",   True,  "=P_NET_PBX_ENT",     "行业基准", "大型集团程控/物联网"),
]

# 3. 5 大报价族 × 24 套标准配置模板
TEMPLATES_DEF = [
    ("T-SW-SOHO", "以太网交换机", "SOHO/桌面接入交换机", "桌面交换机整台（固定端口）", 1, 1, "台", [
        ("NET-SW-SOHO", 1, 1, False),
    ]),
    ("T-SW-ACC-GE", "以太网交换机", "千兆盒式网管接入交换机", "千兆网管交换机底座 + 标配2颗万兆光模块（满配4颗+冗余电源）", 2, 4, "颗光模块", [
        ("NET-SW-ACC-GE", 1, 1, False), ("NET-SFP-10G", 2, 4, True), ("NET-PSU-RED", 0, 1, True),
    ]),
    ("T-SW-ACC-POE", "以太网交换机", "PoE+盒式接入交换机", "PoE交换机底座 + PoE供电模块 + 2颗万兆光模块（满配4颗+冗余电源）", 2, 4, "颗光模块", [
        ("NET-SW-ACC-POE", 1, 1, False), ("NET-POE-PSU", 1, 1, False), ("NET-SFP-10G", 2, 4, True), ("NET-PSU-RED", 0, 1, True),
    ]),
    ("T-SW-AGG-10G", "以太网交换机", "万兆汇聚/全光盒式交换机", "万兆汇聚底座 + 4颗万兆光模块（满配12颗）+ 双冗余电源", 4, 12, "颗光模块", [
        ("NET-SW-AGG-10G", 1, 1, False), ("NET-SFP-10G", 4, 12, True), ("NET-PSU-RED", 1, 1, False),
    ]),
    ("T-SW-DC-TOR", "以太网交换机", "数据中心25G/100G盒式叶交换机", "数据中心TOR底座 + 4颗100G光模块（满配8颗）+ 双冗余电源", 4, 8, "颗100G光模块", [
        ("NET-SW-DC-TOR", 1, 1, False), ("NET-QSFP-100G", 4, 8, True), ("NET-PSU-RED", 1, 1, False),
    ]),
    ("T-SW-CHASSIS-M", "以太网交换机", "中大型园区框式交换机(4-8槽)", "园区框式机箱 + 半配3块48G业务板（满配6块）+ 冗余电源", 3, 6, "块业务板", [
        ("NET-SW-CHM", 1, 1, False), ("NET-LC-48G", 3, 6, True), ("NET-PSU-RED", 1, 2, True),
    ]),
    ("T-SW-CHASSIS-H", "以太网交换机", "旗舰数据中心框式交换机(8-16槽)", "旗舰框式机箱 + 半配4块100G核心板（满配8块）+ 双冗余电源", 4, 8, "块核心板", [
        ("NET-SW-CHH", 1, 1, False), ("NET-LC-100G", 4, 8, True), ("NET-PSU-RED", 2, 2, False),
    ]),
    ("T-RTR-SOHO", "路由器", "SOHO/小微桌面路由器", "小微企业桌面路由器整台", 1, 1, "台", [
        ("NET-RTR-SOHO", 1, 1, False),
    ]),
    ("T-RTR-BR-S", "路由器", "中小企业分支路由器", "分支路由器底座（满配+万兆光模块）", 1, 2, "项扩展", [
        ("NET-RTR-BR-S", 1, 1, False), ("NET-SFP-10G", 0, 2, True),
    ]),
    ("T-RTR-BR-M", "路由器", "企业级多业务汇聚路由器", "汇聚路由器底座 + 2颗万兆光模块 + 冗余电源", 2, 4, "颗光模块", [
        ("NET-RTR-BR-M", 1, 1, False), ("NET-SFP-10G", 2, 4, True), ("NET-PSU-RED", 0, 1, True),
    ]),
    ("T-RTR-AGG-H", "路由器", "中大型框式汇聚路由器(2-6槽)", "框式汇聚机箱 + 半配2块广域网板卡（满配4块）+ 冗余电源", 2, 4, "块路由板", [
        ("NET-RTR-AGG-H", 1, 1, False), ("NET-RTR-LC", 2, 4, True), ("NET-PSU-RED", 1, 1, False),
    ]),
    ("T-RTR-CORE", "路由器", "运营商/核心集群框式路由器", "核心集群机箱 + 半配6块高速路由板（满配12块）+ 双冗余电源", 6, 12, "块路由板", [
        ("NET-RTR-CORE", 1, 1, False), ("NET-RTR-LC", 6, 12, True), ("NET-PSU-RED", 2, 2, False),
    ]),
    ("T-WL-AP-STD", "无线网络设备", "室内吸顶/面板无线AP", "室内标准无线AP整台", 1, 1, "台", [
        ("NET-WL-AP-STD", 1, 1, False),
    ]),
    ("T-WL-AP-PRO", "无线网络设备", "高端高密/室外无线AP", "高端/室外旗舰无线AP整台", 1, 1, "台", [
        ("NET-WL-AP-PRO", 1, 1, False),
    ]),
    ("T-WL-AC-S", "无线网络设备", "中小园区无线控制器AC", "中小园区AC底座 + 标配2×64AP许可（满配4包）+ 2颗万兆光模块", 2, 4, "×64AP许可", [
        ("NET-WL-AC-S", 1, 1, False), ("NET-LIC-AP64", 2, 4, True), ("NET-SFP-10G", 2, 4, True),
    ]),
    ("T-WL-AC-H", "无线网络设备", "大型园区/核心无线控制器AC", "核心AC底座 + 标配8×64AP许可（满配16包）+ 冗余电源", 8, 16, "×64AP许可", [
        ("NET-WL-AC-H", 1, 1, False), ("NET-LIC-AP64", 8, 16, True), ("NET-PSU-RED", 1, 1, False),
    ]),
    ("T-LB-ENTRY", "负载均衡", "入门/标准应用交付负载均衡", "入门负载均衡底座 + 1套高级交付许可 + 冗余电源", 1, 2, "套许可", [
        ("NET-LB-ENTRY", 1, 1, False), ("NET-LIC-LB-ADV", 1, 2, True), ("NET-PSU-RED", 1, 1, False),
    ]),
    ("T-LB-MID", "负载均衡", "中高端企业级负载均衡", "中高端负载均衡底座 + 2套高级交付/SSL许可 + 4颗万兆光模块 + 冗余电源", 2, 4, "套许可", [
        ("NET-LB-MID", 1, 1, False), ("NET-LIC-LB-ADV", 2, 4, True), ("NET-SFP-10G", 4, 8, True), ("NET-PSU-RED", 1, 1, False),
    ]),
    ("T-LB-HIGH", "负载均衡", "旗舰数据中心/框式负载均衡", "旗舰ADC底座 + 4套高级交付/SSL许可 + 4颗100G光模块 + 双冗余电源", 4, 8, "套许可", [
        ("NET-LB-HIGH", 1, 1, False), ("NET-LIC-LB-ADV", 4, 8, True), ("NET-QSFP-100G", 4, 8, True), ("NET-PSU-RED", 2, 2, False),
    ]),
    ("T-OPT-TRCV", "程控与光传输", "光端机/协议转换器/ONU", "光端机/ONU整台", 1, 1, "台", [
        ("NET-OPT-TRCV", 1, 1, False),
    ]),
    ("T-OPT-OLT", "程控与光传输", "光接入OLT/小型光传输", "OLT机箱底座 + 半配2块PON板卡（满配4块）+ 冗余电源", 2, 4, "块PON板", [
        ("NET-OPT-OLT", 1, 1, False), ("NET-LIC-OLT", 2, 4, True), ("NET-PSU-RED", 1, 1, False),
    ]),
    ("T-OPT-OTN", "程控与光传输", "OTN/SDH大容量光传送网元", "OTN核心网元机箱 + 半配4块波分单板（满配8块）+ 双冗余电源", 4, 8, "块波分板", [
        ("NET-OPT-OTN", 1, 1, False), ("NET-OTN-LC", 4, 8, True), ("NET-PSU-RED", 2, 2, False),
    ]),
    ("T-PBX-STD", "程控与光传输", "中小型程控交换机/IP-PBX", "中小型PBX底座 + 1块32路用户板（满配4块）", 1, 4, "块用户板", [
        ("NET-PBX-STD", 1, 1, False), ("NET-PBX-BRD", 1, 4, True),
    ]),
    ("T-PBX-ENT", "程控与光传输", "大型集团程控交换机/物联网核心", "大型程控/物联网核心底座 + 8块用户/中继板（满配16块）+ 冗余电源", 8, 16, "块用户板", [
        ("NET-PBX-ENT", 1, 1, False), ("NET-PBX-BRD", 8, 16, True), ("NET-PSU-RED", 1, 1, False),
    ]),
]

# 4. 品牌梯队系数（仅作用于核心底座）
INTL_T1_KW = ("思科", "cisco", "juniper", "瞻博", "f5", "arista", "aruba", "citrix", "a10", "radware", "extreme", "avaya", "alcatel", "nokia", "ruckus", "惠普", "hpe")
DOM_T1_KW = ("华为", "huawei", "新华三", "h3c", "锐捷", "ruijie", "中兴", "zte", "深信服", "sangfor", "迈普", "maipu", "迪普", "dptech", "烽火", "fiberhome", "神州数码", "dcn", "星网锐捷")
SOHO_KW = ("tp-link", "普联", "腾达", "tenda", "水星", "mercury", "友讯", "d-link", "网捷", "netgear", "迅捷", "fast", "磊科", "netcore")


def _infer_brand_tier(mfr: str) -> Tuple[str, float, str]:
    low = (mfr or "").lower()
    if any(k in low for k in INTL_T1_KW):
        return ("国际一线", 1.25, "国际主流网络旗舰品牌")
    if any(k in low for k in DOM_T1_KW):
        return ("国产一线", 1.05, "国内头部企业级网络品牌")
    if any(k in low for k in SOHO_KW):
        return ("商消主流", 0.85, "SMB/商消高性价比网络品牌")
    return ("国产主流", 0.92, "常规国产网络设备品牌")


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
        r"(\d+)\s*(?:个)?(?:业务|扩展|通用|插|接口|线卡|模块)?槽位?",
        r"(\d+)\s*(?:slots?|line\s*card\s*slots?)",
    ):
        m = re.search(pat, slot_text or "", re.I)
        if m:
            n = int(m.group(1))
            if 1 <= n <= 32:
                slots = n
                break
    if any(k in low for k in ("框式", "模块化", "chassis", "modular")) or (slots is not None and slots >= 4):
        ff = "框式"
    elif any(k in low for k in ("吸顶", "面板", "室外", "壁挂")):
        ff = "无线终端"
    elif any(k in low for k in ("桌面", "desktop", "台式")):
        ff = "桌面"
    elif any(k in low for k in ("盒式", "机架", "1u", "2u", "rack")):
        ff = "盒式"
    else:
        ff = None
    return ff, slots


def parse_gbps(text: str) -> Optional[float]:
    if not text:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*T(?:bps|b/s|bit/s)?\b", text, re.I)
    if m and "tb" not in text[m.start():m.end() + 2].lower():
        v = float(m.group(1)) * 1000.0
        if 10.0 <= v <= 5000000.0:
            return round(v, 2)
    m = re.search(r"(\d+(?:\.\d+)?)\s*G(?:bps|b/s|bit/s)?", text, re.I)
    if m:
        v = float(m.group(1))
        if 0.1 <= v <= 500000.0:
            return round(v, 2)
    return None


def parse_mpps(text: str) -> Optional[float]:
    if not text:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*M(?:pps)?", text, re.I)
    if m:
        v = float(m.group(1))
        if 0.1 <= v <= 500000.0:
            return round(v, 2)
    return None


def parse_poe(text: str, model: str) -> Tuple[bool, Optional[float]]:
    low = f"{text} {model}".lower()
    if any(k in low for k in ("不支持poe", "无poe", "非poe", "non-poe", "no poe")):
        return False, None
    is_poe = ("poe" in low) or bool(re.search(r"\b(?:pwr|p-|lp-|fp-)", model.lower()))
    w: Optional[float] = None
    if text:
        m = re.search(r"(\d+(?:\.\d+)?)\s*W\b", text, re.I)
        if m:
            val = float(m.group(1))
            if 15.0 <= val <= 15000.0:
                w = val
                is_poe = True
    return is_poe, w


def parse_max_ap(text: str) -> Optional[int]:
    if not text:
        return None
    m = re.search(r"(\d+)\s*(?:个|台)?\s*(?:AP|ap)", text)
    if m:
        v = int(m.group(1))
        if 8 <= v <= 50000:
            return v
    m = re.match(r"^\s*(\d+)\s*$", text)
    if m:
        v = int(m.group(1))
        if 8 <= v <= 50000:
            return v
    return None


def classify_network_device(
    sheet: str,
    cat3: str,
    subclass: str,
    model: str,
    series: str,
    price: Optional[float],
    rack_u: Optional[float],
    form_factor: Optional[str],
    slots: Optional[int],
    is_poe: bool,
    sw_gbps: Optional[float],
    max_ap: Optional[int],
) -> Tuple[str, str, str]:
    p = float(price or 0.0)
    txt = f"{cat3} {subclass} {series} {model}".lower()

    # 1. 以太网交换机
    if sheet.startswith("A_") or cat3 == "以太网交换机":
        is_chassis = (form_factor == "框式") or (rack_u is not None and rack_u >= 4) or (slots is not None and slots >= 4)
        if (is_chassis and p >= 280000) or p >= 320000 or (sw_gbps is not None and sw_gbps >= 50000):
            return ("以太网交换机", "T-SW-CHASSIS-H", "旗舰数据中心/核心框式交换机")
        if is_chassis or p >= 85000:
            return ("以太网交换机", "T-SW-CHASSIS-M", "中大型园区框式交换机")
        if p >= 35000 or any(k in txt for k in ("ce68", "ce88", "nexus 9", "s68", "s98", "qfx", "100g", "40g", "25g")):
            return ("以太网交换机", "T-SW-DC-TOR", "数据中心高速盒式叶交换机")
        if p >= 11000:
            return ("以太网交换机", "T-SW-AGG-10G", "万兆汇聚/全光盒式交换机")
        if is_poe and p >= 2500:
            return ("以太网交换机", "T-SW-ACC-POE", "PoE+盒式接入交换机")
        if p >= 1800:
            return ("以太网交换机", "T-SW-ACC-GE", "千兆盒式网管接入交换机")
        return ("以太网交换机", "T-SW-SOHO", "SOHO/桌面小口接入交换机")

    # 2. 路由器
    if sheet.startswith("B_") or cat3 == "路由器":
        is_chassis = (form_factor == "框式") or (slots is not None and slots >= 3)
        if p >= 250000 or (is_chassis and p >= 220000):
            return ("路由器", "T-RTR-CORE", "运营商/核心集群框式路由器")
        if is_chassis or p >= 45000:
            return ("路由器", "T-RTR-AGG-H", "中大型框式汇聚路由器")
        if p >= 7000:
            return ("路由器", "T-RTR-BR-M", "企业级多业务汇聚路由器")
        if p >= 900:
            return ("路由器", "T-RTR-BR-S", "中小企业分支路由器")
        return ("路由器", "T-RTR-SOHO", "SOHO/小微桌面路由器")

    # 3. 无线网络设备
    if sheet.startswith("C_") or cat3 == "无线网络设备":
        is_ac = (max_ap is not None) or any(k in txt for k in ("ac控制器", "无线控制器", "ac6", "ac66", "ac68", "wx2", "wx3", "wx5", "wlc", "9800-"))
        if is_ac or p >= 12000:
            if p >= 45000 or (max_ap is not None and max_ap >= 512):
                return ("无线网络设备", "T-WL-AC-H", "大型园区/核心无线控制器AC")
            return ("无线网络设备", "T-WL-AC-S", "中小园区无线控制器AC")
        if p >= 2800 or "室外" in txt or "outdoor" in txt or "wifi 7" in txt or "wi-fi 7" in txt:
            return ("无线网络设备", "T-WL-AP-PRO", "高端高密/室外无线AP")
        return ("无线网络设备", "T-WL-AP-STD", "室内吸顶/面板无线AP")

    # 4. 负载均衡
    if sheet.startswith("D_") or cat3 == "负载均衡":
        if p >= 380000:
            return ("负载均衡", "T-LB-HIGH", "旗舰数据中心/框式负载均衡")
        if p >= 140000:
            return ("负载均衡", "T-LB-MID", "中高端企业级负载均衡")
        return ("负载均衡", "T-LB-ENTRY", "入门/标准应用交付负载均衡")

    # 5. 程控与光传输及其他
    if cat3 == "光端机" or "光端机" in txt or "onu" in txt or "收发器" in txt:
        return ("程控与光传输", "T-OPT-TRCV", "光端机/协议转换器/ONU")
    if cat3 == "光传送" or "otn" in txt or "sdh" in txt or "osn" in txt or "波分" in txt:
        if p >= 80000:
            return ("程控与光传输", "T-OPT-OTN", "OTN/SDH大容量光传送网元")
        return ("程控与光传输", "T-OPT-OLT", "小型光传输/光接入设备")
    if cat3 == "光接入" or "olt" in txt:
        return ("程控与光传输", "T-OPT-OLT", "光接入OLT设备")
    if p >= 45000 or cat3 == "物联网控制器":
        return ("程控与光传输", "T-PBX-ENT", "大型集团程控/物联网核心控制器")
    return ("程控与光传输", "T-PBX-STD", "中小型程控交换机/IP-PBX")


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
        raise FileNotFoundError(f"未找到任务12采集结果文件: {XLSX_RESULT}")

    wb = openpyxl.load_workbook(XLSX_RESULT, read_only=True, data_only=True)
    parsed_rows = []
    all_brands = Counter()
    seq = 0

    for sname in wb.sheetnames:
        if sname.startswith("0_") or sname.startswith("Z_"):
            continue
        ws = wb[sname]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        headers = [str(h or "").strip() for h in rows[0]]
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

            subclass = _clean_str(_get(r, "核实设备子类", "子类(", "定位("))
            u_text = _clean_str(_get(r, "形态/机架高度", "形态/安装方式"))
            slot_text = _clean_str(_get(r, "盒式/框式及业务槽位数", "业务槽位数"))
            down_text = _clean_str(_get(r, "下行固定口数与速率", "固定WAN/LAN接口", "业务光/电接口", "接口类型与速率"))
            up_text = _clean_str(_get(r, "上行口数与速率", "上行接口与PoE"))
            poe_text = _clean_str(_get(r, "是否PoE及功率", "上行接口与PoE"))
            cap_text = _clean_str(_get(r, "交换容量", "转发性能/吞吐", "L4吞吐", "整机速率/吞吐", "交叉容量"))
            mpps_text = _clean_str(_get(r, "包转发率", "L7吞吐"))
            ap_text = _clean_str(_get(r, "最大管理AP数"))
            pwr_text = _clean_str(_get(r, "电源配置"))
            life_text = _clean_str(_get(r, "发布年份/EOS/EOSL"))
            grade = _clean_str(_get(r, "来源分级"))[:16]
            url = _clean_str(_get(r, "官方出处URL"))
            ev_file = _clean_str(_get(r, "证据存档文件名"))[:256]

            rack_u = parse_rack_units(u_text, inv_u)
            ff, slots = parse_form_and_slots(u_text, slot_text, model)
            is_poe, poe_w = parse_poe(poe_text, model)
            sw_gbps = parse_gbps(cap_text)
            fwd_mpps = parse_mpps(mpps_text or cap_text)
            max_ap = parse_max_ap(ap_text)

            is_verified = bool(grade in ("A", "B", "C") and url)
            verify_status = "官网已核实" if grade == "A" else ("官网部分核实" if grade in ("B", "C") else "模型初算")

            fam, tpl_id, basis = classify_network_device(
                sname, cat3, subclass, model, series, orig_price, rack_u, ff, slots, is_poe, sw_gbps, max_ap
            )
            sparts = []
            if u_text:
                sparts.append(f"形态:{u_text[:40]}")
            if cap_text:
                sparts.append(f"容量/吞吐:{cap_text[:40]}")
            if down_text:
                sparts.append(f"接口:{down_text[:60]}")
            if poe_text:
                sparts.append(f"PoE:{poe_text[:30]}")
            spec_summary = " | ".join(sparts) if sparts else old_summary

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
                "network_family": fam[:64],
                "template_id": tpl_id[:64],
                "original_price": orig_price,
                "classify_basis": basis,
                "verify_status": verify_status,
                "rack_units": rack_u,
                "form_factor": ff[:64] if ff else None,
                "expansion_slots": slots,
                "downlink_ports": down_text[:256] if down_text else None,
                "uplink_ports": up_text[:256] if up_text else None,
                "is_poe": is_poe,
                "poe_power_w": poe_w,
                "switching_cap_gbps": sw_gbps,
                "forwarding_mpps": fwd_mpps,
                "max_ap_count": max_ap,
                "power_spec": pwr_text[:128] if pwr_text else None,
                "spec_summary": spec_summary[:1000] if spec_summary else None,
                "source_level": grade or None,
                "source_url": url or None,
                "evidence_file": ev_file or None,
                "release_lifecycle": life_text[:128] if life_text else None,
                "is_verified": is_verified,
                "spec_fields": [
                    ("核实子类/定位", subclass[:200]),
                    ("形态/机架高度(U)", u_text[:250]),
                    ("槽位数", slot_text[:200]),
                    ("下行/业务接口", down_text[:300]),
                    ("上行接口", up_text[:250]),
                    ("PoE供电", poe_text[:150]),
                    ("交换容量/吞吐量", cap_text[:200]),
                    ("包转发率/L7性能", mpps_text[:200]),
                    ("最大管理AP数", ap_text[:100]),
                    ("电源配置", pwr_text[:150]),
                    ("生命周期", life_text[:150]),
                    ("来源分级", grade),
                    ("证据存档文件", ev_file),
                ],
            })

    db = SessionLocal()
    changes = Counter()
    try:
        # 1. Params
        ex_params = {p.name: p for p in db.query(NetworkPricingParam).all()}
        for idx, (sec, name, label, val, formula, note) in enumerate(PARAMS, start=1):
            if name not in ex_params:
                db.add(NetworkPricingParam(
                    sort_order=idx, section=sec, name=name, label=label,
                    value=val, formula=formula, note=note,
                ))
                changes["param_added"] += 1

        # 2. Parts
        ex_parts = {p.pn: p for p in db.query(NetworkPricingPart).all()}
        for idx, (pn, pcls, desc, apply_bc, formula, nature, remark) in enumerate(PARTS, start=1):
            if pn not in ex_parts:
                db.add(NetworkPricingPart(
                    sort_order=idx, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=apply_bc, price_value=None, price_formula=formula,
                    price_nature=nature, price_source="任务12网络设备定价模型v1.0",
                    price_date="2026-11-28", remark=remark,
                ))
                changes["part_added"] += 1

        # 3. Templates & BOMs
        ex_tpls = {t.template_id: t for t in db.query(NetworkPricingTemplate).all()}
        for idx, (tid, fam, name, cfg, std_u, full_u, u_lbl, bom_items) in enumerate(TEMPLATES_DEF, start=1):
            if tid not in ex_tpls:
                db.add(NetworkPricingTemplate(
                    sort_order=idx, template_id=tid, family=fam, name=name,
                    standard_config=cfg, std_unit_count=std_u, full_unit_count=full_u,
                    unit_label=u_lbl, note="网络设备定价模型v1.0",
                ))
                changes["template_added"] += 1
            cur_boms = db.query(NetworkPricingBom).filter(NetworkPricingBom.template_id == tid).all()
            if not cur_boms:
                for b_idx, (pn, q, fq, sc) in enumerate(bom_items, start=1):
                    db.add(NetworkPricingBom(
                        sort_order=b_idx, template_id=tid, pn=pn,
                        qty=float(q), full_qty=float(fq), is_scalable=sc,
                    ))
                    changes["bom_added"] += 1

        # 4. Brands
        ex_brands = {b.manufacturer: b for b in db.query(NetworkPricingBrand).all()}
        for idx, (mfr, _cnt) in enumerate(all_brands.most_common(), start=1):
            if mfr[:128] not in ex_brands:
                tier, coef, note = _infer_brand_tier(mfr)
                db.add(NetworkPricingBrand(
                    sort_order=idx, manufacturer=mfr[:128], tier_label=tier,
                    coefficient=coef, note=note,
                ))
                changes["brand_added"] += 1

        db.flush()

        # 5. Upsert DeviceSpecProduct for verified rows (batched)
        existing_specs = {
            sp.product_code: sp.id
            for sp in db.query(DeviceSpecProduct.id, DeviceSpecProduct.product_code)
            .filter(DeviceSpecProduct.device_category == "网络设备").all()
            if sp.product_code
        }
        spec_id_map = dict(existing_specs)
        new_fields = []
        created_specs = 0
        for item in parsed_rows:
            if not item["is_verified"]:
                continue
            sid = item["standard_id"]
            if sid in spec_id_map:
                continue
            fields_non_empty = [(k, v) for k, v in item["spec_fields"] if v]
            sp = DeviceSpecProduct(
                batch="网络-任务12核实",
                source="网络设备规格采集(任务12)",
                product_code=sid,
                manufacturer=item["manufacturer"],
                series=item["series"],
                model=item["model"],
                device_category="网络设备",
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
            spec_id_map[sid] = sp.id
            created_specs += 1
            for f_idx, (fk, fv) in enumerate(fields_non_empty, start=1):
                new_fields.append(DeviceSpecField(
                    product_id=sp.id, section=SPEC_SECTION,
                    field_name=fk, field_value=fv, sort_order=f_idx,
                ))
            if len(new_fields) >= 2000:
                db.bulk_save_objects(new_fields)
                new_fields.clear()
        if new_fields:
            db.bulk_save_objects(new_fields)
        if created_specs:
            changes["spec_added"] = created_specs

        # 6. Upsert NetworkDevice (batched)
        ex_sids = {
            r[0] for r in db.query(NetworkDevice.standard_id).all() if r[0]
        }
        new_devs = []
        for item in parsed_rows:
            sid = item["standard_id"]
            if sid in ex_sids:
                continue
            sp_id = spec_id_map.get(sid)
            new_devs.append(NetworkDevice(
                seq_no=item["seq_no"],
                standard_id=sid,
                source_sheet=item["source_sheet"],
                manufacturer=item["manufacturer"],
                series=item["series"],
                model=item["model"],
                category_3=item["category_3"],
                verified_subclass=item["verified_subclass"],
                network_family=item["network_family"],
                template_id=item["template_id"],
                original_price=item["original_price"],
                classify_basis=item["classify_basis"],
                verify_status=item["verify_status"],
                spec_product_id=sp_id,
                spec_match_method="task12_verified" if sp_id else None,
                rack_units=item["rack_units"],
                form_factor=item["form_factor"],
                expansion_slots=item["expansion_slots"],
                downlink_ports=item["downlink_ports"],
                uplink_ports=item["uplink_ports"],
                is_poe=item["is_poe"],
                poe_power_w=item["poe_power_w"],
                switching_cap_gbps=item["switching_cap_gbps"],
                forwarding_mpps=item["forwarding_mpps"],
                max_ap_count=item["max_ap_count"],
                power_spec=item["power_spec"],
                spec_summary=item["spec_summary"],
                source_level=item["source_level"],
                source_url=item["source_url"],
                evidence_file=item["evidence_file"],
                release_lifecycle=item["release_lifecycle"],
            ))
            if len(new_devs) >= 1000:
                db.bulk_save_objects(new_devs)
                changes["device_added"] += len(new_devs)
                new_devs.clear()
        if new_devs:
            db.bulk_save_objects(new_devs)
            changes["device_added"] += len(new_devs)

        db.flush()
        ctx = load_network_context(db)
        all_devs = db.query(NetworkDevice).filter(NetworkDevice.is_archived == False).all()
        ratios = []
        fam_cnt = Counter()
        for d in all_devs:
            res = ctx.compute_device(d)
            fam_cnt[d.network_family] += 1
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

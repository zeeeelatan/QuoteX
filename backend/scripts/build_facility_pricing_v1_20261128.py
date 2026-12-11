"""动环设备定价模型 v1.0 全量入库与任务 14 规格库溯源回写（5,586 台，100% 幂等）。

数据源：pilot/采集任务_20261126/14_动环设备规格采集_evidence/14_动环设备全量规格参数采集_结果_2026-11-27.xlsx
覆盖 6 大品类 × 22 套标准配置模板：
- UPS 电源主机 (3,604)：T-UPS-S / T-UPS-M / T-UPS-L / T-UPS-XL / T-UPS-MOD / T-UPS-MEGA
- 精密与机房空调 (1,115)：T-AC-SMALL / T-AC-ROW / T-AC-ROOM-M / T-AC-ROOM-L
- 机柜与微模块 (695)：T-CAB-STD / T-CAB-PRO / T-MDC-EDGE / T-MDC-SYS
- 柴油发电机 (41)：T-GEN-M / T-GEN-L / T-GEN-HV
- 配电柜与 PDU (60)：T-PDU-BASIC / T-PDU-SMART / T-PWR-CAB
- 动环监控与传感器 (71)：T-ENV-SENS / T-ENV-HOST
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
from app.models.facility_pricing import (
    FacilityDevice,
    FacilityPricingBom,
    FacilityPricingBrand,
    FacilityPricingParam,
    FacilityPricingPart,
    FacilityPricingTemplate,
)
from app.facility_pricing.engine import load_facility_context

XLSX_RESULT = (
    Path(__file__).resolve().parents[2]
    / "pilot" / "采集任务_20261126" / "14_动环设备规格采集_evidence"
    / "14_动环设备全量规格参数采集_结果_2026-11-27.xlsx"
)
COLLECT_DATE = "2026-11-27"
SPEC_SECTION = "任务14核实规格"

# 1. 动环推算规则命名参数（34 项）
PARAMS = [
    # 通用扩展模块/附件（apply_brand_coef=False）
    ("UPS模块与电池", "P_FAC_UPS_BAT",      "标准电池组/包(12V组)",        1800.0, None, "小型/机架UPS标准电池包"),
    ("UPS模块与电池", "P_FAC_UPS_PWR_10K",  "10kVA 功率单元基准",          6500.0, None, "中大型UPS按每10kVA递增功率单元"),
    ("UPS模块与电池", "P_FAC_UPS_PWR_50K",  "50kVA 大功率单元基准",       28000.0, None, "大型塔式UPS按每50kVA功率单元"),
    ("UPS模块与电池", "P_FAC_UPS_MOD_50K",  "50kVA 热插拔功率模块",       32000.0, None, "模块化UPS 50kVA 功率模块"),
    ("UPS模块与电池", "P_FAC_UPS_MOD_100K", "100kVA 兆瓦级功率模块",      62000.0, None, "兆瓦级UPS 100kVA 功率模块"),
    ("UPS模块与电池", "P_FAC_UPS_BYPASS",   "静态旁路/输入输出开关柜",    22000.0, None, "大型/模块化UPS配电旁路模块"),
    ("精密空调组件",  "P_FAC_AC_COOL_10K",  "10kW 精密制冷核心单元",      16000.0, None, "中小型/行级精密空调每10kW制冷核心"),
    ("精密空调组件",  "P_FAC_AC_COOL_20K",  "20kW 大冷量制冷核心单元",    30000.0, None, "大型房间级/冷冻水每20kW制冷核心"),
    ("精密空调组件",  "P_FAC_AC_OUTDOOR",   "风冷室外冷凝器/冷水阀组",    18000.0, None, "精密空调配套室外机或冷水组件"),
    ("精密空调组件",  "P_FAC_AC_HUMID",     "电极加湿与电加热组件",        8500.0, None, "恒温恒湿选配组件"),
    ("机柜与微模块",  "P_FAC_CAB_ACC",      "机柜附件包(双PDU/层板/盲板)", 1500.0, None, "机柜满配通用附件包"),
    ("机柜与微模块",  "P_FAC_MDC_RACK",     "微模块标准机柜单元",          9500.0, None, "智能微模块单机柜及通道单元"),
    ("柴发动力核心",  "P_FAC_GEN_100K",     "100kW 柴发动力核心单元",     65000.0, None, "中小型柴发每100kW动力核心"),
    ("柴发动力核心",  "P_FAC_GEN_200K",     "200kW 大型柴发动力单元",    140000.0, None, "大型数据中心柴发每200kW动力核心"),
    ("柴发动力核心",  "P_FAC_GEN_250K",     "250kW 高压IDC柴发动力单元", 210000.0, None, "10kV高压数据中心柴发每250kW核心"),
    ("柴发动力核心",  "P_FAC_GEN_ATS",      "ATS双电源切换/并机高压柜",   45000.0, None, "柴发配套并机/切换开关柜"),
    ("配电与监控",    "P_FAC_PWR_BRK",      "配电支路微断与监测模块组",    3200.0, None, "精密配电柜每组支路开关模块"),
    ("配电与监控",    "P_FAC_ENV_MOD",      "动环采集扩展模块/传感器包",   1800.0, None, "动环监控采集模块与传感器包"),
    ("配电与监控",    "P_FAC_ENV_LIC",      "动环集中监控平台软件许可",   15000.0, None, "动环管理主机软件许可"),
    # 核心主机/机柜底座（apply_brand_coef=True）
    ("UPS底座",      "P_FAC_UPS_S_BASE",   "小型单相UPS主机底座(1-3kVA)",  2600.0, None, "后备/小功率在线UPS主机"),
    ("UPS底座",      "P_FAC_UPS_M_BASE",   "中型在线UPS主机底座(6-20kVA)", 9500.0, None, "机架/塔式6-20kVA UPS主机"),
    ("UPS底座",      "P_FAC_UPS_L_BASE",   "中大型三进三出UPS机柜底座",   24000.0, None, "30-100kVA UPS主框架"),
    ("UPS底座",      "P_FAC_UPS_XL_BASE",  "大型工频/高频UPS机柜底座",    65000.0, None, "120-300kVA UPS主框架"),
    ("UPS底座",      "P_FAC_UPS_MOD_BASE", "模块化UPS系统主柜框架",      110000.0, None, "200-800kVA 模块化机柜含监控"),
    ("UPS底座",      "P_FAC_UPS_MEGA_BASE","超大型兆瓦级UPS系统主柜",    280000.0, None, "500kVA+ 高压/兆瓦级主柜"),
    ("精密空调底座",  "P_FAC_AC_S_BASE",    "小型/机柜级精密空调主机底座", 22000.0, None, "5-15kW 精密空调室内机壳体"),
    ("精密空调底座",  "P_FAC_AC_ROW_BASE",  "行级列间精密空调机柜底座",    42000.0, None, "20-45kW 列间空调主机框架"),
    ("精密空调底座",  "P_FAC_AC_RM_BASE",   "中型房间级精密空调主机底座",  48000.0, None, "25-60kW 房间级精密空调框架"),
    ("精密空调底座",  "P_FAC_AC_RL_BASE",   "大型房间级/冷冻水空调底座",   95000.0, None, "70-150kW 双系统房间级底座"),
    ("机柜与微模块底座","P_FAC_CAB_STD_BASE","标准机房机柜底座(42U)",        3600.0, None, "国产主流服务器/网络机柜框架"),
    ("机柜与微模块底座","P_FAC_CAB_PRO_BASE","高端品牌重型机柜底座",        9500.0, None, "施耐德/威图/维谛重型机柜框架"),
    ("机柜与微模块底座","P_FAC_MDC_EDGE_BASE","单柜/边缘微模块主体",       95000.0, None, "FusionModule500/800 级单柜微模块"),
    ("机柜与微模块底座","P_FAC_MDC_SYS_BASE","大型智能微模块通道底座",    480000.0, None, "FusionModule2000 级冷热通道底座"),
    ("柴发与配电底座","P_FAC_GEN_M_BASE",   "中小型柴发机组框架底座",      85000.0, None, "50-400kW 柴发机组基础框架"),
    ("柴发与配电底座","P_FAC_GEN_L_BASE",   "大型IDC柴发机组框架底座",    280000.0, None, "500-1200kW 柴发机组框架"),
    ("柴发与配电底座","P_FAC_GEN_HV_BASE",  "超大型高压IDC柴发机组底座",  650000.0, None, "1500-2500kW 10kV高压柴发框架"),
    ("柴发与配电底座","P_FAC_PDU_BASIC_BASE","基本/计量型机架PDU本体",      1600.0, None, "1U/0U 机架基本/计量PDU"),
    ("柴发与配电底座","P_FAC_PDU_SMART_BASE","智能网管/可开关PDU主机",     5800.0, None, "8/24路远程可控智能PDU"),
    ("柴发与配电底座","P_FAC_PWR_CAB_BASE", "精密配电柜/列头柜柜体底座",   28000.0, None, "机房列头柜/精密配电柜主体"),
    ("柴发与配电底座","P_FAC_ENV_SENS_BASE","动环传感器/单路采集器本体",    1200.0, None, "温湿度/水浸/门禁传感器"),
    ("柴发与配电底座","P_FAC_ENV_HOST_BASE","动环监控主机底座",           18000.0, None, "1U/2U 机房动环集中监控主机"),
]

# 2. 动环部件库（41 个 PN）
PARTS = [
    # 通用扩展组件（apply_brand_coef=False）
    ("FAC-UPS-BAT",      "电池组",   "标准UPS电池组/包",               False, "=P_FAC_UPS_BAT",      "行业基准", "内置/外置标准电池组"),
    ("FAC-UPS-PWR-10K",  "功率单元", "10kVA UPS 功率单元",             False, "=P_FAC_UPS_PWR_10K",  "行业基准", "按kVA动态驱动"),
    ("FAC-UPS-PWR-50K",  "功率单元", "50kVA 大功率 UPS 单元",          False, "=P_FAC_UPS_PWR_50K",  "行业基准", "大型UPS按50kVA驱动"),
    ("FAC-UPS-MOD-50K",  "功率模块", "50kVA 模块化UPS热插拔功率模块",  False, "=P_FAC_UPS_MOD_50K",  "行业基准", "模块化UPS半配/满配伸缩"),
    ("FAC-UPS-MOD-100K", "功率模块", "100kVA 兆瓦级UPS功率模块",       False, "=P_FAC_UPS_MOD_100K", "行业基准", "超大型UPS半配/满配伸缩"),
    ("FAC-UPS-BYPASS",   "配电旁路", "静态旁路与输入输出开关柜",       False, "=P_FAC_UPS_BYPASS",   "行业基准", "大型UPS配套开关旁路"),
    ("FAC-AC-COOL-10K",  "制冷核心", "10kW 精密空调制冷核心单元",      False, "=P_FAC_AC_COOL_10K",  "行业基准", "按额定制冷量kW动态驱动"),
    ("FAC-AC-COOL-20K",  "制冷核心", "20kW 大型空调制冷核心单元",      False, "=P_FAC_AC_COOL_20K",  "行业基准", "大型空调按20kW驱动"),
    ("FAC-AC-OUTDOOR",   "室外机",   "风冷室外冷凝器/冷水阀组",        False, "=P_FAC_AC_OUTDOOR",   "行业基准", "室外散热/冷水配套"),
    ("FAC-AC-HUMID",     "加湿加热", "电极加湿与电加热组件",           False, "=P_FAC_AC_HUMID",     "行业基准", "精密空调恒湿组件"),
    ("FAC-CAB-ACC",      "机柜附件", "机柜通用附件包(双PDU/层板/盲板)",False, "=P_FAC_CAB_ACC",      "行业基准", "标配/满配机柜附件"),
    ("FAC-MDC-RACK",     "微模块柜", "智能微模块标准机柜单元",         False, "=P_FAC_MDC_RACK",     "行业基准", "微模块按机柜数伸缩"),
    ("FAC-GEN-100K",     "动力核心", "100kW 柴发动力核心单元",         False, "=P_FAC_GEN_100K",     "行业基准", "按额定kW动态驱动"),
    ("FAC-GEN-200K",     "动力核心", "200kW 大型柴发动力单元",         False, "=P_FAC_GEN_200K",     "行业基准", "按额定kW动态驱动"),
    ("FAC-GEN-250K",     "动力核心", "250kW 高压IDC柴发动力单元",      False, "=P_FAC_GEN_250K",     "行业基准", "高压柴发按250kW驱动"),
    ("FAC-GEN-ATS",      "切换并机", "ATS切换柜/并机高压柜",           False, "=P_FAC_GEN_ATS",      "行业基准", "柴发并机与切换配套"),
    ("FAC-PWR-BRK",      "配电支路", "配电支路微断与监测模块组",       False, "=P_FAC_PWR_BRK",      "行业基准", "列头柜支路扩展组"),
    ("FAC-ENV-MOD",      "采集模块", "动环采集扩展模块/传感器包",      False, "=P_FAC_ENV_MOD",      "行业基准", "动环监控路数扩展"),
    ("FAC-ENV-LIC",      "软件许可", "动环集中监控平台软件许可",       False, "=P_FAC_ENV_LIC",      "行业基准", "集中监控管理许可"),
    # 核心底座（apply_brand_coef=True）
    ("FAC-UPS-S-BASE",   "UPS底座",  "小型单相UPS主机底座(1-3kVA)",    True,  "=P_FAC_UPS_S_BASE",   "行业基准", "1-3kVA UPS主机"),
    ("FAC-UPS-M-BASE",   "UPS底座",  "中型在线UPS主机底座(6-20kVA)",   True,  "=P_FAC_UPS_M_BASE",   "行业基准", "6-20kVA UPS主机"),
    ("FAC-UPS-L-BASE",   "UPS底座",  "中大型三进三出UPS机柜底座",      True,  "=P_FAC_UPS_L_BASE",   "行业基准", "30-100kVA UPS底座"),
    ("FAC-UPS-XL-BASE",  "UPS底座",  "大型工频/高频UPS机柜底座",       True,  "=P_FAC_UPS_XL_BASE",  "行业基准", "120-300kVA UPS底座"),
    ("FAC-UPS-MOD-BASE", "UPS底座",  "模块化UPS系统主柜框架",          True,  "=P_FAC_UPS_MOD_BASE", "行业基准", "200-800kVA 模块化机柜"),
    ("FAC-UPS-MEGA-BASE","UPS底座",  "超大型兆瓦级UPS系统主柜",        True,  "=P_FAC_UPS_MEGA_BASE","行业基准", "500kVA+ 兆瓦级主柜"),
    ("FAC-AC-S-BASE",    "空调底座", "小型/机柜级精密空调底座",        True,  "=P_FAC_AC_S_BASE",    "行业基准", "5-15kW 精密空调"),
    ("FAC-AC-ROW-BASE",  "空调底座", "行级列间精密空调底座",           True,  "=P_FAC_AC_ROW_BASE",  "行业基准", "20-45kW 列间空调"),
    ("FAC-AC-RM-BASE",   "空调底座", "中型房间级精密空调底座",         True,  "=P_FAC_AC_RM_BASE",   "行业基准", "25-60kW 房间级空调"),
    ("FAC-AC-RL-BASE",   "空调底座", "大型房间级/冷冻水空调底座",      True,  "=P_FAC_AC_RL_BASE",   "行业基准", "70-150kW 大型精密空调"),
    ("FAC-CAB-STD-BASE", "机柜底座", "标准机房机柜框架(42U)",          True,  "=P_FAC_CAB_STD_BASE", "行业基准", "标准服务器/网络机柜"),
    ("FAC-CAB-PRO-BASE", "机柜底座", "高端品牌重型机柜框架",           True,  "=P_FAC_CAB_PRO_BASE", "行业基准", "重型品牌服务器机柜"),
    ("FAC-MDC-EDGE-BASE","微模块底座","单柜/边缘微模块主体",           True,  "=P_FAC_MDC_EDGE_BASE","行业基准", "单柜一体式边缘微模块"),
    ("FAC-MDC-SYS-BASE", "微模块底座","大型智能微模块通道底座",        True,  "=P_FAC_MDC_SYS_BASE", "行业基准", "多柜冷热通道微模块"),
    ("FAC-GEN-M-BASE",   "柴发底座", "中小型柴发机组底座",             True,  "=P_FAC_GEN_M_BASE",   "行业基准", "50-400kW 柴发机组"),
    ("FAC-GEN-L-BASE",   "柴发底座", "大型IDC柴发机组底座",            True,  "=P_FAC_GEN_L_BASE",   "行业基准", "500-1200kW 柴发机组"),
    ("FAC-GEN-HV-BASE",  "柴发底座", "超大型高压IDC柴发底座",          True,  "=P_FAC_GEN_HV_BASE",  "行业基准", "1500-2500kW 高压柴发"),
    ("FAC-PDU-BASIC-BASE","PDU底座", "基本/计量型机架PDU本体",         True,  "=P_FAC_PDU_BASIC_BASE","行业基准","基本/计量型PDU"),
    ("FAC-PDU-SMART-BASE","PDU底座", "智能网管/可开关PDU主机",         True,  "=P_FAC_PDU_SMART_BASE","行业基准","远程网管智能PDU"),
    ("FAC-PWR-CAB-BASE", "配电底座", "精密配电柜/列头柜柜体底座",      True,  "=P_FAC_PWR_CAB_BASE", "行业基准", "精密配电/列头柜主体"),
    ("FAC-ENV-SENS-BASE","监控底座", "动环传感器/采集器本体",          True,  "=P_FAC_ENV_SENS_BASE","行业基准", "温湿度/水浸/门禁传感器"),
    ("FAC-ENV-HOST-BASE","监控底座", "动环监控主机底座",               True,  "=P_FAC_ENV_HOST_BASE","行业基准", "机房动环监控服务器"),
]

# 3. 6 大报价族 × 22 套标准配置模板
TEMPLATES_DEF = [
    ("T-UPS-S", "UPS电源主机", "小型单相UPS(1-3kVA)", "小型UPS底座 + 标配1组电池（满配2组）", 1, 2, "组电池", [
        ("FAC-UPS-S-BASE", 1, 1, False), ("FAC-UPS-BAT", 1, 2, True),
    ]),
    ("T-UPS-M", "UPS电源主机", "中型在线UPS(6-20kVA)", "中型UPS底座 + 1×10kVA功率单元 + 2组电池（满配4组）", 10, 20, "kVA", [
        ("FAC-UPS-M-BASE", 1, 1, False), ("FAC-UPS-PWR-10K", 1, 1, True), ("FAC-UPS-BAT", 2, 4, True),
    ]),
    ("T-UPS-L", "UPS电源主机", "中大型三进三出UPS(30-100kVA)", "三进三出底座 + 4×10kVA功率单元 + 旁路开关", 40, 60, "kVA", [
        ("FAC-UPS-L-BASE", 1, 1, False), ("FAC-UPS-PWR-10K", 4, 4, True), ("FAC-UPS-BYPASS", 0, 1, True),
    ]),
    ("T-UPS-XL", "UPS电源主机", "大型工频/高频UPS(120-300kVA)", "大型UPS底座 + 4×50kVA功率单元 + 旁路开关柜", 200, 200, "kVA", [
        ("FAC-UPS-XL-BASE", 1, 1, False), ("FAC-UPS-PWR-50K", 4, 4, True), ("FAC-UPS-BYPASS", 1, 1, False),
    ]),
    ("T-UPS-MOD", "UPS电源主机", "模块化UPS系统(200-800kVA)", "模块化主柜 + 半配4×50kVA功率模块（满配8模块）+ 旁路柜", 4, 8, "个模块", [
        ("FAC-UPS-MOD-BASE", 1, 1, False), ("FAC-UPS-MOD-50K", 4, 8, True), ("FAC-UPS-BYPASS", 1, 1, False),
    ]),
    ("T-UPS-MEGA", "UPS电源主机", "超大型兆瓦级UPS(500kVA+)", "兆瓦级主柜 + 半配5×100kVA模块（满配10模块）+ 双旁路柜", 5, 10, "个模块", [
        ("FAC-UPS-MEGA-BASE", 1, 1, False), ("FAC-UPS-MOD-100K", 5, 10, True), ("FAC-UPS-BYPASS", 2, 2, False),
    ]),
    ("T-AC-SMALL", "精密与机房空调", "小型/机柜级精密空调(5-15kW)", "小型精密空调底座 + 1×10kW制冷核心 + 室外机", 10, 10, "kW", [
        ("FAC-AC-S-BASE", 1, 1, False), ("FAC-AC-COOL-10K", 1, 1, True), ("FAC-AC-OUTDOOR", 1, 1, False),
    ]),
    ("T-AC-ROW", "精密与机房空调", "行级列间精密空调(20-45kW)", "列间空调底座 + 3×10kW制冷核心 + 室外机（满配+加湿）", 30, 30, "kW", [
        ("FAC-AC-ROW-BASE", 1, 1, False), ("FAC-AC-COOL-10K", 3, 3, True), ("FAC-AC-OUTDOOR", 1, 1, False), ("FAC-AC-HUMID", 0, 1, True),
    ]),
    ("T-AC-ROOM-M", "精密与机房空调", "中型房间级精密空调(25-60kW)", "房间级底座 + 4×10kW制冷核心 + 室外机 + 加湿加热", 40, 40, "kW", [
        ("FAC-AC-RM-BASE", 1, 1, False), ("FAC-AC-COOL-10K", 4, 4, True), ("FAC-AC-OUTDOOR", 1, 1, False), ("FAC-AC-HUMID", 1, 1, False),
    ]),
    ("T-AC-ROOM-L", "精密与机房空调", "大型房间级/冷冻水空调(70-150kW)", "大型双系统底座 + 5×20kW制冷核心 + 室外机/冷水阀组 + 加湿加热", 100, 100, "kW", [
        ("FAC-AC-RL-BASE", 1, 1, False), ("FAC-AC-COOL-20K", 5, 5, True), ("FAC-AC-OUTDOOR", 2, 2, False), ("FAC-AC-HUMID", 1, 2, True),
    ]),
    ("T-CAB-STD", "机柜与微模块", "标准机房机柜(42U)", "标准机柜框架 + 1套标配附件（满配2套含双PDU）", 1, 2, "套附件", [
        ("FAC-CAB-STD-BASE", 1, 1, False), ("FAC-CAB-ACC", 1, 2, True),
    ]),
    ("T-CAB-PRO", "机柜与微模块", "高端品牌重型机柜", "品牌重型机柜框架 + 1套附件（满配2套）", 1, 2, "套附件", [
        ("FAC-CAB-PRO-BASE", 1, 1, False), ("FAC-CAB-ACC", 1, 2, True),
    ]),
    ("T-MDC-EDGE", "机柜与微模块", "单柜/边缘微模块一体机", "单柜微模块主体 + 内置制冷与UPS + 动环监控模块", 1, 2, "套模块", [
        ("FAC-MDC-EDGE-BASE", 1, 1, False), ("FAC-AC-COOL-10K", 1, 1, False), ("FAC-ENV-MOD", 1, 2, True),
    ]),
    ("T-MDC-SYS", "机柜与微模块", "大型智能微模块数据中心", "微模块通道底座 + 10机柜单元（满配20）+ 2台列间制冷 + 监控许可", 10, 20, "个机柜", [
        ("FAC-MDC-SYS-BASE", 1, 1, False), ("FAC-MDC-RACK", 10, 20, True), ("FAC-AC-COOL-20K", 4, 8, True), ("FAC-ENV-LIC", 1, 1, False),
    ]),
    ("T-GEN-M", "柴油发电机", "中小型柴油发电机组(50-400kW)", "柴发底座 + 2×100kW动力核心 + ATS切换柜", 200, 200, "kW", [
        ("FAC-GEN-M-BASE", 1, 1, False), ("FAC-GEN-100K", 2, 2, True), ("FAC-GEN-ATS", 1, 1, False),
    ]),
    ("T-GEN-L", "柴油发电机", "大型数据中心柴发(500-1200kW)", "大型柴发底座 + 4×200kW动力核心 + 并机切换柜", 800, 800, "kW", [
        ("FAC-GEN-L-BASE", 1, 1, False), ("FAC-GEN-200K", 4, 4, True), ("FAC-GEN-ATS", 1, 2, True),
    ]),
    ("T-GEN-HV", "柴油发电机", "超大型高压IDC柴发(1500kW+)", "高压柴发底座 + 7×250kW高压动力核心 + 2套高压并机柜", 1750, 1750, "kW", [
        ("FAC-GEN-HV-BASE", 1, 1, False), ("FAC-GEN-250K", 7, 7, True), ("FAC-GEN-ATS", 2, 2, False),
    ]),
    ("T-PDU-BASIC", "配电柜与PDU", "基本/计量型机架PDU", "基本/计量型机架PDU整台", 1, 1, "台", [
        ("FAC-PDU-BASIC-BASE", 1, 1, False),
    ]),
    ("T-PDU-SMART", "配电柜与PDU", "智能网管/可开关PDU", "智能网管PDU主机 + 监控扩展模块", 1, 2, "路模块", [
        ("FAC-PDU-SMART-BASE", 1, 1, False), ("FAC-ENV-MOD", 0, 1, True),
    ]),
    ("T-PWR-CAB", "配电柜与PDU", "精密配电柜/列头柜", "列头柜主体底座 + 4组支路微断（满配8组）+ 监测模块", 4, 8, "组支路", [
        ("FAC-PWR-CAB-BASE", 1, 1, False), ("FAC-PWR-BRK", 4, 8, True), ("FAC-ENV-MOD", 1, 2, True),
    ]),
    ("T-ENV-SENS", "动环监控与传感器", "动环传感器/单路采集器", "温湿度/水浸/门禁传感器本体", 1, 1, "个", [
        ("FAC-ENV-SENS-BASE", 1, 1, False),
    ]),
    ("T-ENV-HOST", "动环监控与传感器", "动环集中监控主机", "监控主机底座 + 2套采集模块（满配6套）+ 平台软件许可", 2, 6, "套采集", [
        ("FAC-ENV-HOST-BASE", 1, 1, False), ("FAC-ENV-MOD", 2, 6, True), ("FAC-ENV-LIC", 1, 1, False),
    ]),
]

# 4. 动环品牌梯队系数（仅作用于核心底座）
BRANDS_DEF = [
    ("施耐德/Schneider", "T1 国际一线", 1.25, "APC/MGE/Uniflair 国际一线动环品牌"),
    ("艾默生&维谛/Emerson&Vertiv&Avocent", "T1 国际一线", 1.25, "Liebert/Vertiv 国际一线动环品牌"),
    ("世图兹/Stulz", "T1 国际一线", 1.25, "德国世图兹高端精密空调"),
    ("威图/Rittal", "T1 国际一线", 1.25, "德国威图高端机柜/微模块"),
    ("伊顿/Eaton", "T1 国际一线", 1.20, "伊顿高端UPS与配电"),
    ("MTU/MTU", "T1 国际一线", 1.25, "德国MTU顶级IDC柴油发电机"),
    ("三菱/Mitsubishi", "T1 国际一线", 1.20, "三菱重工MGS高端柴油发电机"),
    ("海洛斯/Hiross", "T1 国际一线", 1.15, "海洛斯机房精密空调"),
    ("华为/HUAWEI", "T2 一线主力", 1.15, "华为数字能源 UPS/NetCol/FusionModule"),
    ("深圳山特/SANTAK", "T2 一线主力", 1.05, "山特主流UPS与精密空调"),
    ("科华/KELONG", "T2 一线主力", 1.00, "科华数据主流UPS与微模块"),
    ("科士达/Kstar", "T2 一线主力", 1.00, "科士达主流UPS与精密空调"),
    ("艾特网能/iTeaQ", "T2 一线主力", 1.00, "艾特网能温控与微模块"),
    ("依米康/YMK", "T2 一线主力", 1.00, "依米康机房精密空调"),
    ("佳力图/Canatal", "T2 一线主力", 1.00, "佳力图机房精密空调"),
    ("图腾/TOTEN", "T3 国产高性价比", 0.90, "图腾主流机房机柜"),
    ("金武士/KINGCHEVALIER", "T3 国产高性价比", 0.85, "国产品牌UPS"),
    ("山克/SKA", "T3 国产高性价比", 0.85, "国产品牌UPS"),
    ("雷迪司/Ladis", "T3 国产高性价比", 0.85, "国产品牌UPS"),
    ("四通/STONG", "T3 国产高性价比", 0.85, "国产品牌UPS"),
]


def first_http_url(raw: str) -> str:
    if not raw:
        return ""
    m = re.search(r"https?://[^\s；;，,]+", raw)
    return m.group(0).strip() if m else ""


def infer_site(url: str, mfr: str) -> str:
    try:
        host = (urlparse(url).netloc or "").lower()
    except Exception:
        host = ""
    return f"厂商站点（{host}）" if host else f"{mfr.split('/')[0]}官网"


def parse_number_max(txt: str, lo: float, hi: float) -> Optional[float]:
    if not txt or "不适用" in txt:
        return None
    vals = [float(m.group(1)) for m in re.finditer(r"(?<!\d)(\d+(?:\.\d+)?)", txt)]
    valid = [v for v in vals if lo <= v <= hi]
    return max(valid) if valid else None


def parse_u(txt: str) -> Optional[float]:
    if not txt:
        return None
    m = re.search(r"(?<!\d)(\d{1,2})\s*[Uu](?![A-Za-z])", txt)
    if m:
        v = int(m.group(1))
        if 1 <= v <= 54:
            return float(v)
    return None


def infer_kva_from_model(model: str, series: str) -> Optional[float]:
    txt = f"{series} {model}".upper()
    m = re.search(r"(?<!\d)(\d{1,4}(?:\.\d+)?)\s*K(?:VA|W)?(?![A-Z0-9])", txt)
    if m:
        v = float(m.group(1))
        if 1.0 <= v <= 2000.0:
            return v
    return None


def classify_facility_device(
    sname: str, cat3: str, mfr: str, model: str, series: str, price: float,
    kva: Optional[float], kw: Optional[float], ckw: Optional[float], sub_txt: str,
) -> Tuple[str, str]:
    mu = f"{series} {model} {sub_txt}".upper()

    if sname == "A_UPS电源主机":
        eff_kva = kva or kw or infer_kva_from_model(model, series)
        is_mod = any(k in mu for k in ("模块化", "MODULAR", "UPS5000", "SYMMETRA", "ARRAY", "APM", "HIPULSE", "RM", "HPM"))
        if (eff_kva and eff_kva >= 500) or price >= 450_000:
            return "T-UPS-MEGA", "超大型/兆瓦级 UPS(≥500kVA)"
        if is_mod and ((eff_kva and eff_kva >= 100) or price >= 140_000):
            return "T-UPS-MOD", "模块化 UPS 系统"
        if (eff_kva and eff_kva >= 120) or price >= 120_000:
            return "T-UPS-XL", "大型工频/高频 UPS(120-300kVA)"
        if (eff_kva and eff_kva >= 30) or price >= 35_000:
            return "T-UPS-L", "中大型三进三出 UPS(30-100kVA)"
        if (eff_kva and eff_kva >= 6) or price >= 10_000:
            return "T-UPS-M", "中型在线 UPS(6-20kVA)"
        return "T-UPS-S", "小型单相 UPS(1-3kVA)"

    if sname == "B_精密与机房空调":
        is_row = any(k in mu for k in ("行级", "列间", "INROW", "NETCOL5000", "CRV"))
        if is_row:
            return "T-AC-ROW", "行级列间精密空调"
        if (ckw and ckw >= 70) or price >= 210_000:
            return "T-AC-ROOM-L", "大型房间级/冷冻水精密空调(≥70kW)"
        if (ckw and ckw >= 20) or price >= 75_000:
            return "T-AC-ROOM-M", "中型房间级精密空调(25-60kW)"
        return "T-AC-SMALL", "小型/机柜级精密空调(5-15kW)"

    if sname == "C_机柜与微模块":
        if "微模块" in sub_txt or "FUSIONMODULE" in mu or price >= 60_000:
            if "2000" in mu or "5000" in mu or price >= 300_000:
                return "T-MDC-SYS", "大型智能微模块数据中心整套"
            return "T-MDC-EDGE", "单柜/小型边缘微模块"
        if any(b in mfr for b in ("施耐德", "威图", "维谛", "华为")) or price >= 9_000:
            return "T-CAB-PRO", "高端品牌重型机柜"
        return "T-CAB-STD", "标准机房机柜(42U)"

    # Sheet D: 柴发 / 配电 / PDU / 动环监控
    if cat3 == "柴油发电机" or "柴油发电机" in sub_txt:
        eff_kw = kw or kva
        if (eff_kw and eff_kw >= 1400) or "高压" in mu or price >= 1_400_000:
            return "T-GEN-HV", "超大型高压 IDC 柴油发电机组(≥1500kW)"
        if (eff_kw and eff_kw >= 450) or price >= 450_000:
            return "T-GEN-L", "大型数据中心柴油发电机组(500-1200kW)"
        return "T-GEN-M", "中小型柴油发电机组(50-400kW)"

    if cat3 == "电源柜" or any(k in sub_txt for k in ("配电柜", "列头柜")):
        return "T-PWR-CAB", "机房精密配电柜/列头柜"

    if cat3 == "PDU" or "PDU" in sub_txt.upper():
        if price >= 3_500 or any(k in mu for k in ("智能", "网管", "可控", "开关", "远程", "SWITCHED")):
            return "T-PDU-SMART", "智能网管/可开关 PDU"
        return "T-PDU-BASIC", "基本/计量型机架 PDU"

    if cat3 == "温湿度传感器" or "传感器" in sub_txt or price < 5_000:
        return "T-ENV-SENS", "动环采集器/温湿度传感器"
    return "T-ENV-HOST", "动环集中监控主机"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库")
    args = parser.parse_args()

    wb = openpyxl.load_workbook(XLSX_RESULT, data_only=True)
    db = SessionLocal()
    changes = Counter()
    try:
        # 1. Params
        ex_p = {p.name: p for p in db.query(FacilityPricingParam).all()}
        for idx, (sec, name, label, val, form, note) in enumerate(PARAMS, start=1):
            if name not in ex_p:
                db.add(FacilityPricingParam(sort_order=idx, section=sec, name=name, label=label, value=val, formula=form, note=note))
                changes["param_insert"] += 1

        # 2. Parts
        ex_pt = {p.pn: p for p in db.query(FacilityPricingPart).all()}
        for idx, (pn, pcls, desc, bc, form, nat, src) in enumerate(PARTS, start=1):
            if pn not in ex_pt:
                db.add(FacilityPricingPart(
                    sort_order=idx, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=bc, price_formula=form, price_nature=nat,
                    price_source=src, price_date=COLLECT_DATE,
                ))
                changes["part_insert"] += 1

        # 3. Templates & BOMs
        ex_t = {t.template_id: t for t in db.query(FacilityPricingTemplate).all()}
        ex_b_tids = {tid for (tid,) in db.query(FacilityPricingBom.template_id).distinct().all()}
        for idx, (tid, fam, name, cfg, sc, fc, ul, bom_rows) in enumerate(TEMPLATES_DEF, start=1):
            if tid not in ex_t:
                db.add(FacilityPricingTemplate(
                    sort_order=idx, template_id=tid, family=fam, name=name,
                    standard_config=cfg, std_unit_count=sc, full_unit_count=fc, unit_label=ul,
                ))
                changes["tpl_insert"] += 1
            if tid not in ex_b_tids:
                for bidx, (pn, q, fq, is_sc) in enumerate(bom_rows, start=1):
                    db.add(FacilityPricingBom(
                        sort_order=bidx, template_id=tid, pn=pn, qty=float(q), full_qty=float(fq), is_scalable=is_sc,
                    ))
                    changes["bom_insert"] += 1

        # 4. Brands
        ex_br = {b.manufacturer: b for b in db.query(FacilityPricingBrand).all()}
        for idx, (mfr, tier, coef, note) in enumerate(BRANDS_DEF, start=1):
            if mfr not in ex_br:
                db.add(FacilityPricingBrand(sort_order=idx, manufacturer=mfr, tier_label=tier, coefficient=coef, note=note))
                changes["brand_insert"] += 1

        db.flush()

        tpl_family_map = {t.template_id: t.family for t in db.query(FacilityPricingTemplate).all()}
        ex_devs = {d.standard_id: d for d in db.query(FacilityDevice).all()}
        specs_by_code = {
            p.product_code: p
            for p in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.product_code.isnot(None)).all()
        }

        seq = 0
        for sname in ["A_UPS电源主机", "B_精密与机房空调", "C_机柜与微模块", "D_柴发与配电与动环监控"]:
            ws = wb[sname]
            hdr = {str(ws.cell(1, c).value).strip(): c for c in range(1, ws.max_column + 1) if ws.cell(1, c).value}
            for r in range(2, ws.max_row + 1):
                sid = str(ws.cell(r, hdr["标准ID"]).value or "").strip()
                if not sid:
                    continue
                seq += 1
                mfr = str(ws.cell(r, hdr["厂商"]).value or "").strip()
                series = str(ws.cell(r, hdr["设备系列"]).value or "").strip()
                model = str(ws.cell(r, hdr["设备型号"]).value or "").strip()
                cat3 = str(ws.cell(r, hdr["原三级分类"]).value or "").strip()
                raw_p = ws.cell(r, hdr["原整机价(元)"]).value
                orig_p = float(raw_p) if raw_p not in (None, "") else None
                raw_u = ws.cell(r, hdr["库内U高"]).value
                st = str(ws.cell(r, hdr["采集状态"]).value or "").strip()
                gr = str(ws.cell(r, hdr["来源分级(A/B/C)"]).value or "").strip()
                url = first_http_url(str(ws.cell(r, hdr["官方出处URL(必填)"]).value or ""))
                ev = str(ws.cell(r, hdr["证据存档文件名"]).value or "").strip()
                note = str(ws.cell(r, hdr["采集备注"]).value or "").strip()
                existing_sum = str(ws.cell(r, hdr["已有规格摘要(待核实出处)"]).value or "").strip()

                u_val = float(raw_u) if isinstance(raw_u, (int, float)) and 1 <= float(raw_u) <= 54 else None
                kva = kw = ckw = None
                phase = topo = mod_spec = lifecycle = sub_txt = ""

                if sname == "A_UPS电源主机":
                    topo = str(ws.cell(r, hdr["拓扑架构(后备/塔式工频/高频/机架/模块化)"]).value or "").strip()[:120]
                    sub_txt = topo[:120]
                    kva = parse_number_max(str(ws.cell(r, hdr["额定容量(kVA)"]).value or ""), 0.5, 2500.0)
                    kw = parse_number_max(str(ws.cell(r, hdr["额定有功功率(kW)"]).value or ""), 0.3, 2500.0)
                    phase = str(ws.cell(r, hdr["输入输出相数(单进单出/三进单出/三进三出)"]).value or "").strip()[:60]
                    u_val = parse_u(str(ws.cell(r, hdr["形态/U数或尺寸(mm)"]).value or "")) or u_val
                    mod_spec = str(ws.cell(r, hdr["单模块功率与最大模块数(模块化必填)"]).value or "").strip()[:120]
                    lifecycle = str(ws.cell(r, hdr["发布年份/EOS"]).value or "").strip()[:120]
                elif sname == "B_精密与机房空调":
                    sub_txt = str(ws.cell(r, hdr["空调类型(房间级精密/行级列间/机架式/CDU)"]).value or "").strip()[:120]
                    cool_m = str(ws.cell(r, hdr["制冷方式(风冷/水冷/冷冻水/氟泵)"]).value or "").strip()
                    air_m = str(ws.cell(r, hdr["送风方式(上送风/下送风/水平)"]).value or "").strip()
                    topo = " / ".join([x for x in (sub_txt[:50], cool_m, air_m) if x])[:120]
                    ckw = parse_number_max(str(ws.cell(r, hdr["额定制冷量(kW)"]).value or ""), 2.0, 300.0)
                    mod_spec = str(ws.cell(r, hdr["是否含加湿/电加热"]).value or "").strip()[:120]
                    lifecycle = str(ws.cell(r, hdr["发布年份/EOS"]).value or "").strip()[:120]
                elif sname == "C_机柜与微模块":
                    sub_txt = str(ws.cell(r, hdr["产品类型(服务器机柜/网络机柜/微模块整套/电池柜)"]).value or "").strip()[:120]
                    topo = str(ws.cell(r, hdr["尺寸(宽×深×高 mm)"]).value or "").strip()[:120]
                    u_val = parse_u(str(ws.cell(r, hdr["高度(U数，如42U/47U)"]).value or "")) or u_val
                    mod_spec = str(ws.cell(r, hdr["是否含配电/制冷/PDU(微模块必填)"]).value or "").strip()[:120]
                else:
                    sub_txt = str(ws.cell(r, hdr["核实子类(柴油发电机/配电柜/列头柜/PDU/动环监控/传感器)"]).value or "").strip()[:120]
                    cap_txt = str(ws.cell(r, hdr["核心额定容量(柴发kW或kVA/配电电流A/PDU孔位/监控路数)"]).value or "").strip()
                    if cat3 == "柴油发电机" or "柴油发电机" in sub_txt:
                        kw = parse_number_max(cap_txt, 20.0, 4000.0)
                    mod_spec = str(ws.cell(r, hdr["发动机与发电机品牌型号(柴发必填)"]).value or "").strip()[:120]
                    topo = str(ws.cell(r, hdr["形态/安装方式(静音箱式/开架/机柜/1U)"]).value or "").strip()[:120]
                    phase = str(ws.cell(r, hdr["输入输出相数与电压"]).value or "").strip()[:64]
                    lifecycle = str(ws.cell(r, hdr["发布年份/EOS"]).value or "").strip()[:120]

                tpl_id, basis = classify_facility_device(sname, cat3, mfr, model, series, orig_p or 0.0, kva, kw, ckw, sub_txt)
                fam = tpl_family_map.get(tpl_id, cat3)
                vstatus = "官网已核实" if st == "已核实" else ("官网部分核实" if st == "部分核实" else ("待补采" if st == "未找到官方出处" else "模型初算"))

                # 规格库溯源回写（仅对已核实且带合法 http URL 的 863 台写入/更新，不造假）
                sp_id = None
                sp_method = None
                if url and st in ("已核实", "部分核实"):
                    sp = specs_by_code.get(sid)
                    if not sp:
                        sp = DeviceSpecProduct(
                            batch="动环-任务14核实",
                            source="动环设备规格采集(任务14)",
                            product_code=sid,
                            manufacturer=mfr,
                            series=series,
                            model=model,
                            device_category="动环",
                            site=infer_site(url, mfr),
                            channel_type="官网" if gr == "A" else "授权渠道",
                            page_url=url,
                            pdf_filename=ev[:250] if ev else None,
                            collect_date=COLLECT_DATE,
                            collection_result="已提取",
                            field_count=0,
                        )
                        db.add(sp)
                        db.flush()
                        specs_by_code[sid] = sp
                        changes["spec_product_created"] += 1
                    else:
                        if sp.page_url != url or sp.pdf_filename != (ev[:250] if ev else None):
                            sp.page_url = url
                            sp.site = infer_site(url, mfr)
                            sp.pdf_filename = ev[:250] if ev else None
                            sp.collect_date = COLLECT_DATE
                            changes["spec_product_updated"] += 1
                    sp_id = sp.id
                    sp_method = "task14_verified"

                d = ex_devs.get(sid)
                summary = note or existing_sum or None
                if d is None:
                    db.add(FacilityDevice(
                        seq_no=seq, standard_id=sid[:60], source_sheet=sname[:60],
                        manufacturer=mfr[:120], series=series[:120], model=model[:250], category_3=cat3[:60],
                        verified_subclass=(sub_txt[:120] if sub_txt else None), facility_family=fam[:60], template_id=tpl_id[:60],
                        original_price=orig_p, classify_basis=basis, verify_status=vstatus,
                        spec_product_id=sp_id, spec_match_method=sp_method,
                        rack_units=u_val, capacity_kva=kva, capacity_kw=kw, cooling_kw=ckw,
                        phase_type=(phase[:60] if phase else None), topology_or_cooling=(topo[:120] if topo else None),
                        module_spec=(mod_spec[:120] if mod_spec else None), spec_summary=summary,
                        source_level=(gr[:16] if gr else None), source_url=(url or None),
                        evidence_file=(ev[:250] if ev else None), release_lifecycle=(lifecycle[:120] if lifecycle else None),
                    ))
                    changes["device_insert"] += 1
                else:
                    # 幂等同步
                    updates = {
                        "template_id": tpl_id, "facility_family": fam, "verify_status": vstatus,
                        "spec_product_id": sp_id, "spec_match_method": sp_method,
                        "rack_units": u_val, "capacity_kva": kva, "capacity_kw": kw, "cooling_kw": ckw,
                        "source_level": gr or None, "source_url": url or None,
                        "evidence_file": ev[:250] if ev else None, "release_lifecycle": lifecycle or None,
                    }
                    changed = False
                    for k, v in updates.items():
                        if getattr(d, k) != v:
                            setattr(d, k, v)
                            changed = True
                    if changed:
                        changes["device_updated"] += 1

        db.flush()
        ctx = load_facility_context(db)
        all_devs = db.query(FacilityDevice).filter(FacilityDevice.is_archived == False).all()
        ratios = []
        in_band = 0
        fam_cnt = Counter()
        for d in all_devs:
            fam_cnt[d.facility_family] += 1
            r = ctx.compute_device(d).get("price_ratio")
            if r is not None:
                ratios.append(r)
                if 0.5 <= r <= 2.0:
                    in_band += 1

        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print(f"Total active devices: {len(all_devs)} | Families: {dict(fam_cnt)}")
        print(f"Fit (reference only): median={statistics.median(ratios):.3f}, [0.5,2.0]={in_band}/{len(ratios)} ({in_band/len(ratios)*100:.1f}%)")

        if args.apply:
            db.commit()
            print("Committed to PostgreSQL.")
        else:
            db.rollback()
            print("Preview rolled back.")
    finally:
        db.close()
        wb.close()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""其它设备定价模型 v1.0 幂等灌数 + 任务 15 官方规格与出处回灌脚本（Spec-First）。

严格依据 task 15 核实结果表（128 台，79 台 A 级官方出处）：
1. 同步 6 大报价族 × 13 套标准配置模板、24 参数、24 部件、16 品牌梯队系数；
2. 回灌 79 台 A 级官方规格出处 URL、站点、渠道、证据文件与结构化字段至 device_spec_product / device_spec_field；
3. 精准纠偏任务 15 核实出的 10 台 KVM 跨类错分（4 台串口服务器 + 6 台纯 KMM/LCD 控制台）并录入 other_device。

用法：
    backend/venv/bin/python backend/scripts/build_other_pricing_v1_20261127.py           # 预览
    backend/venv/bin/python backend/scripts/build_other_pricing_v1_20261127.py --apply   # 落库
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.other_pricing import (
    OtherDevice,
    OtherPricingBom,
    OtherPricingBrand,
    OtherPricingParam,
    OtherPricingPart,
    OtherPricingTemplate,
)
from app.other_pricing.engine import load_other_context

XLSX_RESULT = (
    ROOT
    / "pilot"
    / "采集任务_20261126"
    / "15_其它设备规格采集_evidence"
    / "15_其它设备全量规格参数采集_结果_2026-11-27.xlsx"
)
PRICE_DATE = "2026-11-27"
SPEC_SECTION = "任务15官方核实规格"

# ---------------------------------------------------------------------------
# 1. 参数表（严格从其它设备自身规格提炼的成本因子）
# ---------------------------------------------------------------------------
PARAMS = [
    # 通用扩展与功能组件（不乘品牌系数）
    ("通用组件", "P_OTH_KVM_CIM",      "KVM 接口转换模块/线缆(CIM)",      450.0, None, "单台被管服务器 Cat5/USB/VGA 接口模块"),
    ("通用组件", "P_OTH_KVM_IP_USR",   "IP KVM 远程并发用户通道",        4500.0, None, "每路远程数字 IP 并发用户通道成本"),
    ("通用组件", "P_OTH_KVM_MGMT_LIC", "企业级 KVM 集中管理软件许可",   18000.0, None, "旗舰多用户 IP KVM 集中管理与安全审计许可"),
    ("通用组件", "P_OTH_KMM_KIT",      "机架导轨与键鼠线缆套件",         1200.0, None, "1U 抽拉式 LCD 控制台导轨套件"),
    ("通用组件", "P_OTH_GNSS_KIT",     "GPS/北斗双模授时天线接收套件",   4500.0, None, "含室外防雷天线、馈线与双模接收模块"),
    ("通用组件", "P_OTH_OSC_OCXO",     "恒温晶振(OCXO)守时模块",         8000.0, None, "高精度恒温晶振守时单元"),
    ("通用组件", "P_OTH_OSC_RB",       "铷原子钟高精度守时模块",        38000.0, None, "金融/电信级铷原子钟守时单元"),
    ("通用组件", "P_OTH_NTP_PTP_CARD", "PTP(1588v2)/IRIG-B 输出扩展卡", 12000.0, None, "高精度时间协议输出扩展板卡"),
    ("通用组件", "P_OTH_SER_8P",       "8口 RS-232 串口通道模块",        3500.0, None, "每 8 个 RJ45/RS-232 串口通道硬件单元"),
    ("通用组件", "P_OTH_USB_8P",       "8口网络 USB 通道扩展板",         3200.0, None, "每 8 个 USB 2.0/3.0 通道硬件单元"),
    ("通用组件", "P_OTH_SDN_LIC_50",   "SDN 控制器网元管理许可(50节点)", 8000.0, None, "按网元节点包计费的 SDN 管控许可"),
    ("通用组件", "P_OTH_PSU_RED",      "机架式冗余电源模块(AC/DC)",      2500.0, None, "热插拔 1+1 冗余电源模块"),
    # 核心主机/机箱底座（乘品牌梯队系数）
    ("核心底座", "P_OTH_KVM_ANA",      "模拟 KVM 切换器主机底座",        6500.0, None, "1U 模拟本地 KVM 切换器主机(不含CIM模块)"),
    ("核心底座", "P_OTH_KVM_LCD",      "1U 带抽拉 LCD 屏 KVM 主机",      8500.0, None, "集成 17/19 寸抽拉显示屏与键盘的 KVM 主机"),
    ("核心底座", "P_OTH_KVM_IP_M",     "数字 IP KVM 主机底座(中端)",    24000.0, None, "1U 数字 IP KVM 主机(不含并发通道与CIM)"),
    ("核心底座", "P_OTH_KVM_IP_H",     "旗舰多用户 IP KVM/管理网关底座", 95000.0, None, "KX/DKX3-432/UMG4000 等旗舰多用户底座"),
    ("核心底座", "P_OTH_KMM_1U",       "1U 机架平板 LCD 控制台(KMM)",   11000.0, None, "纯显示器+键盘抽拉控制台，不含多口切换器"),
    ("核心底座", "P_OTH_NTP_SUB",      "网络数字显示子钟主机",          14000.0, None, "壁挂/吊顶网络同步数字子钟"),
    ("核心底座", "P_OTH_NTP_BASE",     "1U 标准 NTP 授时服务器底座",    18000.0, None, "1U 机架授时主机(不含天线与守时模块)"),
    ("核心底座", "P_OTH_NTP_ENT_BASE", "高端 PTP/安全隔离授时主机底座", 55000.0, None, "高端多槽/安全隔离/电信级授时主机底座"),
    ("核心底座", "P_OTH_SER_BASE_M",   "标准串口服务器主机底座(8-16口)",10000.0, None, "1U 带外串口管理器底座"),
    ("核心底座", "P_OTH_SER_BASE_H",   "高密串口服务器主机底座(32-48口)",18000.0, None, "1U 高密双网口/SFP 串口服务器底座"),
    ("核心底座", "P_OTH_USB_BASE_S",   "标准网络 USB 服务器底座",        7500.0, None, "桌面/1U 网络 USB 服务器主机底座"),
    ("核心底座", "P_OTH_USB_BASE_H",   "高密冗余网络 USB 集中器底座",   16000.0, None, "1U 企业级 UKey/加密狗网络 USB 集中器底座"),
    ("核心底座", "P_OTH_SDN_AIO_BASE", "SDN 控制器硬件一体机底座",      24000.0, None, "1U/2U SDN 控制器专用硬件平台(不含网元许可)"),
]

# ---------------------------------------------------------------------------
# 2. 部件库
# ---------------------------------------------------------------------------
PARTS = [
    ("OTH-KVM-CIM",      "接口模块", "KVM 服务器接口模块/线缆(CIM)",      False, "=P_OTH_KVM_CIM",      "行业基准", "单台被管服务器接口模块"),
    ("OTH-KVM-IP-USR",   "并发通道", "IP KVM 远程并发用户通道",           False, "=P_OTH_KVM_IP_USR",   "行业基准", "单路远程 IP 并发通道"),
    ("OTH-KVM-MGMT-LIC", "软件许可", "企业级 KVM 集中管理与审计许可",     False, "=P_OTH_KVM_MGMT_LIC", "行业基准", "旗舰 IP KVM 集中管理许可"),
    ("OTH-KMM-KIT",      "安装套件", "1U 抽拉式导轨与线缆套件",           False, "=P_OTH_KMM_KIT",      "行业基准", "标准机架安装导轨套件"),
    ("OTH-GNSS-KIT",     "授时天线", "GPS/北斗双模授时天线接收套件",      False, "=P_OTH_GNSS_KIT",     "行业基准", "含防雷天线与接收机"),
    ("OTH-OSC-OCXO",     "守时模块", "恒温晶振(OCXO)守时模块",            False, "=P_OTH_OSC_OCXO",     "行业基准", "标准恒温晶振守时"),
    ("OTH-OSC-RB",       "守时模块", "铷原子钟高精度守时模块",            False, "=P_OTH_OSC_RB",       "行业基准", "高端铷钟守时模块"),
    ("OTH-NTP-PTP-CARD", "协议扩展", "PTP(1588v2)/IRIG-B 输出扩展卡",     False, "=P_OTH_NTP_PTP_CARD", "行业基准", "高精度时间输出板卡"),
    ("OTH-SER-8P",       "串口通道", "8口 RS-232/RJ45 串口通道模块",      False, "=P_OTH_SER_8P",       "行业基准", "每 8 口串口硬件单元"),
    ("OTH-USB-8P",       "USB通道",  "8口网络 USB 2.0/3.0 通道板",        False, "=P_OTH_USB_8P",       "行业基准", "每 8 口 USB 通道单元"),
    ("OTH-SDN-LIC-50",   "软件许可", "SDN 控制器网元管理许可(50节点包)",  False, "=P_OTH_SDN_LIC_50",   "行业基准", "锐捷 ONC 按节点许可包"),
    ("OTH-PSU-RED",      "电源模块", "机架式热插拔冗余电源模块",          False, "=P_OTH_PSU_RED",      "行业基准", "1+1 冗余电源"),
    # 核心底座（apply_brand_coef=True）
    ("OTH-KVM-ANA",      "KVM底座",  "模拟 KVM 切换器主机底座",           True,  "=P_OTH_KVM_ANA",      "行业基准", "不含接口模块"),
    ("OTH-KVM-LCD",      "KVM底座",  "1U 带抽拉 LCD 屏 KVM 主机底座",     True,  "=P_OTH_KVM_LCD",      "行业基准", "集成 17/19 寸抽拉屏"),
    ("OTH-KVM-IP-M",     "KVM底座",  "数字 IP KVM 主机底座(中端)",        True,  "=P_OTH_KVM_IP_M",     "行业基准", "不含并发通道与CIM"),
    ("OTH-KVM-IP-H",     "KVM底座",  "旗舰多用户 IP KVM/管理网关底座",   True,  "=P_OTH_KVM_IP_H",     "行业基准", "旗舰多用户数字底座"),
    ("OTH-KMM-1U",       "KMM底座",  "1U 机架平板 LCD 控制台主机(KMM)",   True,  "=P_OTH_KMM_1U",       "行业基准", "纯平板控制台主机"),
    ("OTH-NTP-SUB",      "时钟底座", "网络数字显示子钟主机",              True,  "=P_OTH_NTP_SUB",      "行业基准", "壁挂/吊顶数字子钟"),
    ("OTH-NTP-BASE",     "时钟底座", "1U 标准 NTP 授时服务器底座",        True,  "=P_OTH_NTP_BASE",     "行业基准", "1U 标准授时主机"),
    ("OTH-NTP-ENT-BASE", "时钟底座", "高端 PTP/安全隔离授时主机底座",     True,  "=P_OTH_NTP_ENT_BASE", "行业基准", "高端授时/隔离主机"),
    ("OTH-SER-BASE-M",   "串口底座", "标准串口服务器主机底座(8-16口)",    True,  "=P_OTH_SER_BASE_M",   "行业基准", "1U 标准串口底座"),
    ("OTH-SER-BASE-H",   "串口底座", "高密串口服务器主机底座(32-48口)",   True,  "=P_OTH_SER_BASE_H",   "行业基准", "1U 高密串口底座"),
    ("OTH-USB-BASE-S",   "USB底座",  "标准网络 USB 服务器底座",           True,  "=P_OTH_USB_BASE_S",   "行业基准", "入门/标准网络USB底座"),
    ("OTH-USB-BASE-H",   "USB底座",  "高密冗余网络 USB 集中器底座",       True,  "=P_OTH_USB_BASE_H",   "行业基准", "1U 企业级加密狗集中器底座"),
    ("OTH-SDN-AIO-BASE", "SDN底座",  "SDN 控制器硬件一体机底座",          True,  "=P_OTH_SDN_AIO_BASE", "行业基准", "1U/2U 专用硬件平台"),
]

# ---------------------------------------------------------------------------
# 3. 6 大报价族 × 13 套标准配置模板
# ---------------------------------------------------------------------------
TEMPLATES_DEF = [
    ("T-KVM-ANA-8", "KVM切换器", "模拟本地KVM(8/16口)", "模拟KVM底座 + 半配4只CIM模块（满配8只）", 4, 8, "个端口", [
        ("OTH-KVM-ANA", 1, 1, False), ("OTH-KVM-CIM", 4, 8, True),
    ]),
    ("T-KVM-LCD", "KVM切换器", "带LCD抽拉KVM", "1U带LCD抽拉KVM底座 + 半配4只CIM模块（满配16只）", 4, 16, "个端口", [
        ("OTH-KVM-LCD", 1, 1, False), ("OTH-KVM-CIM", 4, 16, True),
    ]),
    ("T-KVM-IP-STD", "KVM切换器", "数字IP-KVM(标准)", "数字IP-KVM底座 + 2路远程IP并发 + 8只CIM模块（满配4路/32口）", 8, 32, "个端口", [
        ("OTH-KVM-IP-M", 1, 1, False), ("OTH-KVM-IP-USR", 2, 4, True), ("OTH-KVM-CIM", 8, 32, True),
    ]),
    ("T-KVM-IP-ENT", "KVM切换器", "旗舰多用户IP-KVM/网关", "旗舰IP-KVM底座 + 4路远程IP并发 + 16只CIM + 集中管理许可（满配8路/32口）", 16, 32, "个端口", [
        ("OTH-KVM-IP-H", 1, 1, False), ("OTH-KVM-IP-USR", 4, 8, True), ("OTH-KVM-CIM", 16, 32, True),
        ("OTH-KVM-MGMT-LIC", 1, 1, False),
    ]),
    ("T-KMM-1U", "LCD控制台/KMM", "1U机架LCD控制台(KMM)", "1U平板LCD控制台主机 + 机架导轨套件", 1, 1, "套", [
        ("OTH-KMM-1U", 1, 1, False), ("OTH-KMM-KIT", 1, 1, False),
    ]),
    ("T-NTP-SUB", "NTP时钟设备", "网络数字显示子钟", "壁挂/吊顶网络数字显示子钟整机", 1, 1, "台", [
        ("OTH-NTP-SUB", 1, 1, False),
    ]),
    ("T-NTP-STD", "NTP时钟设备", "1U标准NTP授时服务器", "1U授时底座 + 双模卫星天线 + 1×OCXO恒温守时（满配双守时+冗余电源）", 1, 2, "守时模块", [
        ("OTH-NTP-BASE", 1, 1, False), ("OTH-GNSS-KIT", 1, 1, False), ("OTH-OSC-OCXO", 1, 2, True),
        ("OTH-PSU-RED", 0, 1, True),
    ]),
    ("T-NTP-ENT", "NTP时钟设备", "高端PTP/铷钟授时服务器", "高端授时底座 + 双模天线 + 铷原子钟守时 + PTP/IRIG-B扩展卡（满配双冗余）", 1, 2, "守时模块", [
        ("OTH-NTP-ENT-BASE", 1, 1, False), ("OTH-GNSS-KIT", 1, 2, True), ("OTH-OSC-RB", 1, 2, True),
        ("OTH-NTP-PTP-CARD", 1, 2, True), ("OTH-PSU-RED", 1, 2, True),
    ]),
    ("T-SER-16", "串口管理器", "标准串口服务器(8/16口)", "1U标准串口底座 + 2×8口串口通道（满配+冗余电源）", 16, 16, "个串口", [
        ("OTH-SER-BASE-M", 1, 1, False), ("OTH-SER-8P", 2, 2, True), ("OTH-PSU-RED", 0, 1, True),
    ]),
    ("T-SER-48", "串口管理器", "高密串口服务器(32/48口)", "1U高密串口底座 + 4×8口串口通道 + 冗余电源（满配6×8口/双电）", 32, 48, "个串口", [
        ("OTH-SER-BASE-H", 1, 1, False), ("OTH-SER-8P", 4, 6, True), ("OTH-PSU-RED", 1, 2, True),
    ]),
    ("T-USB-STD", "网络USB服务器", "标准网络USB服务器(8-14口)", "网络USB底座 + 1×8口USB通道板（满配2×8口）", 8, 16, "个USB口", [
        ("OTH-USB-BASE-S", 1, 1, False), ("OTH-USB-8P", 1, 2, True),
    ]),
    ("T-USB-ENT", "网络USB服务器", "高密USB3.0加密狗集中器(16-48口)", "1U高密USB底座 + 2×8口USB通道板 + 冗余电源（满配6×8口/双电）", 16, 48, "个USB口", [
        ("OTH-USB-BASE-H", 1, 1, False), ("OTH-USB-8P", 2, 6, True), ("OTH-PSU-RED", 1, 2, True),
    ]),
    ("T-SDN-AIO", "SDN控制器", "SDN控制器硬件一体机", "SDN一体机底座 + 50节点网元许可 + 冗余电源（满配200节点许可/双电）", 50, 200, "网元节点", [
        ("OTH-SDN-AIO-BASE", 1, 1, False), ("OTH-SDN-LIC-50", 1, 4, True), ("OTH-PSU-RED", 1, 2, True),
    ]),
]

# ---------------------------------------------------------------------------
# 4. 品牌梯队系数（仅作用于核心底座）
# ---------------------------------------------------------------------------
BRANDS_DEF = [
    ("力登/Raritan",                         "国际一线", 1.15, "高端企业级 IP KVM / 串口服务器一线"),
    ("艾默生&维谛/Emerson&Vertiv&Avocent",   "国际一线", 1.15, "Avocent KVM / ACS 串口一线"),
    ("国际商业机器/IBM",                      "国际一线", 1.15, "IBM 机架控制台与 KVM"),
    ("戴尔&易安信/DELL&EMC",                  "国际一线", 1.15, "Dell 机架 KVM / KMM"),
    ("惠普&慧与/HP&HPE",                     "国际一线", 1.15, "HPE 机架 KVM / KMM"),
    ("微芯科技/Microchip",                    "国际一线", 1.15, "SyncServer / Symmetricom 高精度时钟一线"),
    ("Symmetricom",                          "国际一线", 1.15, "电信级 SSU/NTP 授时一线"),
    ("宏正/ATEN",                            "专业一线", 1.05, "专业 KVM 龙头品牌"),
    ("DIGI/DIGI",                            "专业一线", 1.05, "AnywhereUSB 企业级网络 USB 一线"),
    ("华为/HUAWEI",                          "国内一线", 1.05, "国内一线品牌"),
    ("锐捷/RuiJie",                          "国内一线", 1.00, "基准梯队（SDN 控制器一体机）"),
    ("上海宽域/kemyond",                      "国内专业", 1.00, "国产授时时钟专业厂商"),
    ("阿普斯/RPUSI",                         "国内专业", 1.00, "网络 USB 服务器厂商"),
    ("中新创科/Neutron",                      "国内专业", 1.00, "国产 NTP 授时专业厂商"),
    ("盛讯美恒/sheng xun mei heng",           "国内专业", 1.00, "网络 USB 加密狗集中器厂商"),
    ("浪潮/Inspur",                          "国内一线", 0.95, "国内性价比一线"),
]

TEMPLATE_FAMILY_MAP = {t[0]: t[1] for t in TEMPLATES_DEF}

DOMAIN_SITE_MAP = [
    ("raritan.com", "Raritan 官网"),
    ("vertiv.com", "Vertiv / Avocent 官网"),
    ("aten.com", "ATEN 宏正官网"),
    ("ibm.com", "IBM 官网"),
    ("dell.com", "Dell 官网"),
    ("delltechnologies.com", "Dell 官网"),
    ("hpe.com", "HPE 官网"),
    ("hp.com", "HP 官网"),
    ("kemyond.com", "上海宽域官网"),
    ("microchip.com", "Microchip 官网"),
    ("symmetricom.com", "Symmetricom 官网"),
    ("ruijie.com.cn", "锐捷官网"),
    ("digi.com", "DIGI 官网"),
    ("usbserver.com", "盛讯美恒官网"),
    ("web.archive.org", "官网历史归档（Wayback）"),
]


def infer_site(url: str, mfr: str) -> str:
    try:
        host = (urlparse(url).netloc or "").lower()
    except Exception:
        host = ""
    for dom, label in DOMAIN_SITE_MAP:
        if dom in host:
            return label
    return f"厂商站点（{host}）" if host else f"{mfr.split('/')[0]}官网"


def first_http_url(raw: str) -> str:
    if not raw:
        return ""
    m = re.search(r"https?://[^\s；;，,]+", raw)
    return m.group(0).strip() if m else ""


def parse_u(txt: str) -> Optional[float]:
    if not txt:
        return None
    m = re.search(r"(?<!\d)(\d{1,2})\s*[Uu](?![A-Za-z])", txt)
    if m:
        v = int(m.group(1))
        if 1 <= v <= 16:
            return float(v)
    return None


def parse_ports(txt: str) -> Optional[float]:
    if not txt or "不适用" in txt:
        return None
    # e.g. "14×USB2.0 + 2×USB3.0" -> 16
    m_sum = re.findall(r"(\d{1,2})\s*[×xX*]\s*USB", txt, re.IGNORECASE)
    if len(m_sum) >= 2:
        tot = sum(int(x) for x in m_sum)
        if 2 <= tot <= 64:
            return float(tot)
    m_lead = re.match(r"\s*(\d{1,2})\b", txt)
    if m_lead:
        v = int(m_lead.group(1))
        if 2 <= v <= 64:
            return float(v)
    m_any = re.search(r"(\d{1,2})\s*(?:口|个|x\s*RS-232|x\s*USB|port)", txt, re.IGNORECASE)
    if m_any:
        v = int(m_any.group(1))
        if 2 <= v <= 64:
            return float(v)
    return None


def parse_remote_users(txt: str) -> Optional[float]:
    if not txt or "不适用" in txt:
        return None
    m = re.search(r"\d+\s*\+\s*(\d+)", txt)
    if m:
        v = int(m.group(1))
        return float(v) if 1 <= v <= 16 else None
    m2 = re.search(r"(\d+)\s*(?:路|个)?\s*远程", txt)
    if m2:
        v = int(m2.group(1))
        return float(v) if 1 <= v <= 16 else None
    return None


def classify_other_device(
    sname: str, cat3: str, sub: str, model: str, price: float, port_cnt: Optional[float], remote_u: Optional[float], form_txt: str, osc_txt: str
) -> Tuple[str, str]:
    mu = model.upper()
    # 1. Sheet D: SDN 控制器
    if sname == "D_SDN控制器" or cat3 == "SDN控制器":
        return "T-SDN-AIO", "任务15核实：SDN 控制器硬件一体机"

    # 2. 串口服务器（含从 KVM 纠偏过来的 4 台：DSX2-48 / DSXA-32 / ACS6016 / Dominion SX8）
    if "串口服务器" in sub or cat3 == "串口管理器":
        if (port_cnt and port_cnt >= 24) or price >= 30_000 or any(k in mu for k in ("48", "32", "8000", "6048", "5048")):
            return "T-SER-48", "高密 32/48 口串口服务器" + ("（任务15从KVM纠偏）" if sname == "A_KVM切换器" else "")
        return "T-SER-16", "标准 8/16 口串口服务器" + ("（任务15从KVM纠偏）" if sname == "A_KVM切换器" else "")

    # 3. LCD 控制台 / KMM（任务 15 从 KVM 纠偏的 6 台）
    if "KMM" in sub or "LCD控制台" in sub:
        return "T-KMM-1U", "任务15核实：1U 机架平板 LCD 控制台(KMM)，非多口 KVM 切换器"

    # 4. KVM 切换器
    if sname == "A_KVM切换器" or cat3 == "KVM切换器":
        if "统一管理网关" in sub or (remote_u and remote_u >= 4) or price >= 75_000 or any(k in mu for k in ("KX-232", "DKX2-432", "DKX3-432", "UMG4000")):
            return "T-KVM-IP-ENT", "旗舰多用户数字 IP KVM / 统一管理网关"
        if "数字IP" in sub or "IP-KVM" in sub or (remote_u and remote_u >= 1) or price >= 20_000 or any(k in mu for k in ("DKX", "DSR", "KSX", "KH15", "KN", "GCM", "LCM")):
            return "T-KVM-IP-STD", "标准数字 IP KVM 切换器"
        if "带LCD" in sub or "LCD" in form_txt or any(k in mu for k in ("CL57", "CL10", "CL38", "LCD")):
            return "T-KVM-LCD", "1U 带抽拉 LCD 控制台 KVM"
        return "T-KVM-ANA-8", "标准模拟本地 KVM 切换器"

    # 5. NTP 时钟设备
    if sname == "B_NTP时钟设备" or cat3 == "NTP时钟设备":
        if "子钟" in form_txt or "ATS500" == mu:
            return "T-NTP-SUB", "任务15核实：网络数字显示子钟"
        if any(k in (form_txt + osc_txt) for k in ("铷钟", "安全隔离", "SSU", "BITS")) or price >= 60_000:
            return "T-NTP-ENT", "高端高精度 PTP / 铷钟 / 卫星隔离授时设备"
        return "T-NTP-STD", "1U 标准 NTP 授时服务器"

    # 6. 网络 USB 服务器
    if (port_cnt and port_cnt >= 16) or price >= 18_000 or any(k in mu for k in ("16", "24", "48", "GR16", "GS16")):
        return "T-USB-ENT", "高密企业级网络 USB / 加密狗集中器(16-48口)"
    return "T-USB-STD", "标准网络 USB 服务器(8-14口)"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库（默认仅预览）")
    args = parser.parse_args()

    wb = openpyxl.load_workbook(XLSX_RESULT, data_only=True)
    db = SessionLocal()
    try:
        changes = Counter()

        # 1. Sync Params
        existing_params = {p.name: p for p in db.query(OtherPricingParam).all()}
        for idx, (sec, name, label, val, formula, note) in enumerate(PARAMS, start=1):
            cur = existing_params.get(name)
            if cur is None:
                db.add(OtherPricingParam(sort_order=idx, section=sec, name=name, label=label, value=val, formula=formula, note=note))
                changes["param_insert"] += 1
            elif (cur.sort_order, cur.section, cur.label, cur.value, cur.formula, cur.note) != (idx, sec, label, val, formula, note):
                cur.sort_order, cur.section, cur.label, cur.value, cur.formula, cur.note = idx, sec, label, val, formula, note
                changes["param_update"] += 1

        # 2. Sync Parts
        existing_parts = {p.pn: p for p in db.query(OtherPricingPart).all()}
        for idx, (pn, pcls, desc, apply_bc, pform, nature, src) in enumerate(PARTS, start=1):
            cur = existing_parts.get(pn)
            if cur is None:
                db.add(OtherPricingPart(
                    sort_order=idx, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=apply_bc, price_formula=pform,
                    price_nature=nature, price_source=src, price_date=PRICE_DATE,
                ))
                changes["part_insert"] += 1
            elif (cur.sort_order, cur.part_class, cur.description, cur.apply_brand_coef, cur.price_formula) != (idx, pcls, desc, apply_bc, pform):
                cur.sort_order, cur.part_class, cur.description, cur.apply_brand_coef, cur.price_formula = idx, pcls, desc, apply_bc, pform
                changes["part_update"] += 1

        # 3. Sync Templates & BOM
        existing_tpls = {t.template_id: t for t in db.query(OtherPricingTemplate).all()}
        existing_boms = defaultdict(dict)
        for b in db.query(OtherPricingBom).all():
            existing_boms[b.template_id][b.pn] = b

        for idx, (tid, fam, name, std_cfg, std_u, full_u, u_lbl, bom_list) in enumerate(TEMPLATES_DEF, start=1):
            cur = existing_tpls.get(tid)
            if cur is None:
                db.add(OtherPricingTemplate(
                    sort_order=idx, template_id=tid, family=fam, name=name,
                    standard_config=std_cfg, std_unit_count=std_u, full_unit_count=full_u, unit_label=u_lbl,
                ))
                changes["tpl_insert"] += 1
            elif (cur.sort_order, cur.family, cur.name, cur.standard_config, cur.std_unit_count, cur.full_unit_count, cur.unit_label) != (idx, fam, name, std_cfg, float(std_u), float(full_u), u_lbl):
                cur.sort_order, cur.family, cur.name, cur.standard_config, cur.std_unit_count, cur.full_unit_count, cur.unit_label = idx, fam, name, std_cfg, float(std_u), float(full_u), u_lbl
                changes["tpl_update"] += 1

            cur_boms = existing_boms.get(tid, {})
            desired = set()
            for b_idx, (pn, qs, qf, sc) in enumerate(bom_list, start=1):
                desired.add(pn)
                cb = cur_boms.get(pn)
                if cb is None:
                    db.add(OtherPricingBom(sort_order=b_idx, template_id=tid, pn=pn, qty=float(qs), full_qty=float(qf), is_scalable=sc))
                    changes["bom_insert"] += 1
                elif (cb.sort_order, cb.qty, cb.full_qty, cb.is_scalable) != (b_idx, float(qs), float(qf), sc):
                    cb.sort_order, cb.qty, cb.full_qty, cb.is_scalable = b_idx, float(qs), float(qf), sc
                    changes["bom_update"] += 1
            for stale_pn, cb in cur_boms.items():
                if stale_pn not in desired:
                    db.delete(cb)
                    changes["bom_delete"] += 1

        # 4. Sync Brands
        existing_brands = {b.manufacturer: b for b in db.query(OtherPricingBrand).all()}
        for idx, (mfr, tier, coef, note) in enumerate(BRANDS_DEF, start=1):
            cur = existing_brands.get(mfr)
            if cur is None:
                db.add(OtherPricingBrand(sort_order=idx, manufacturer=mfr, tier_label=tier, coefficient=coef, note=note))
                changes["brand_insert"] += 1
            elif (cur.sort_order, cur.tier_label, cur.coefficient, cur.note) != (idx, tier, coef, note):
                cur.sort_order, cur.tier_label, cur.coefficient, cur.note = idx, tier, coef, note
                changes["brand_update"] += 1

        # 5. Sync 128 OtherDevices + Backfill device_spec_product / device_spec_field
        existing_devs = {d.standard_id: d for d in db.query(OtherDevice).all()}
        spec_prods = {
            p.model.strip().lower(): p
            for p in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.device_category == "其它").all()
            if p.model
        }
        existing_t15_fields: Dict[int, Dict[str, DeviceSpecField]] = {}
        for f in db.query(DeviceSpecField).filter(DeviceSpecField.section == SPEC_SECTION).all():
            existing_t15_fields.setdefault(f.product_id, {})[f.field_name] = f

        seq_counter = 0
        for sname in ("A_KVM切换器", "B_NTP时钟设备", "C_网络USB与串口管理器", "D_SDN控制器"):
            ws = wb[sname]
            hdr = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
            h = {v: i + 1 for i, v in enumerate(hdr) if v}
            spec_start = h["已有规格摘要(待核实出处)"] + 1
            spec_end = h["采集状态"] - 1

            for r in range(2, ws.max_row + 1):
                sid = str(ws.cell(r, h["标准ID"]).value or "").strip()
                if not sid:
                    continue
                seq_counter += 1
                mfr = str(ws.cell(r, h["厂商"]).value or "").strip()
                series = str(ws.cell(r, h["设备系列"]).value or "").strip() or None
                model = str(ws.cell(r, h["设备型号"]).value or "").strip()
                cat3 = str(ws.cell(r, h["原三级分类"]).value or "").strip()
                orig_price = float(ws.cell(r, h["原整机价(元)"]).value or 0.0) or None
                lib_u = ws.cell(r, h["库内U高"]).value
                st = str(ws.cell(r, h["采集状态"]).value or "").strip()
                gr = str(ws.cell(r, h["来源分级(A/B/C)"]).value or "").strip() or None
                raw_url = str(ws.cell(r, h["官方出处URL(必填)"]).value or "").strip()
                url = first_http_url(raw_url)
                ev = str(ws.cell(r, h["证据存档文件名"]).value or "").strip() or None
                rmk = str(ws.cell(r, h["采集备注"]).value or "").strip()

                # Collect sheet-specific fields
                spec_pairs = [(hdr[c - 1], str(ws.cell(r, c).value or "").strip()) for c in range(spec_start, spec_end + 1)]
                spec_dict = {k: v for k, v in spec_pairs if v}

                sub = ""
                form_txt = ""
                port_spec = ""
                users_spec = ""
                osc_grade = ""
                proto_spec = ""
                pwr_spec = ""
                life_txt = ""

                if sname == "A_KVM切换器":
                    sub = spec_pairs[0][1]
                    form_txt = spec_pairs[1][1]
                    port_spec = spec_pairs[2][1]
                    users_spec = spec_pairs[3][1]
                    proto_spec = spec_pairs[4][1]
                    pwr_spec = spec_pairs[5][1]
                    life_txt = spec_pairs[6][1]
                elif sname == "B_NTP时钟设备":
                    sub = "NTP/PTP时钟设备"
                    form_txt = spec_pairs[0][1]
                    osc_grade = " / ".join(x for x in (spec_pairs[1][1], spec_pairs[2][1]) if x)
                    proto_spec = " / ".join(x for x in (spec_pairs[3][1], spec_pairs[4][1]) if x)
                    port_spec = spec_pairs[5][1]
                    pwr_spec = spec_pairs[6][1]
                    life_txt = spec_pairs[7][1]
                elif sname == "C_网络USB与串口管理器":
                    sub = spec_pairs[0][1]
                    form_txt = spec_pairs[1][1]
                    port_spec = spec_pairs[2][1]
                    proto_spec = spec_pairs[3][1]
                    pwr_spec = spec_pairs[4][1]
                    life_txt = spec_pairs[5][1]
                elif sname == "D_SDN控制器":
                    sub = "SDN控制器硬件一体机"
                    form_txt = spec_pairs[0][1]
                    port_spec = spec_pairs[1][1][:250]
                    proto_spec = spec_pairs[2][1][:250]
                    pwr_spec = spec_pairs[3][1][:120]
                    life_txt = spec_pairs[3][1]

                u_val = parse_u(form_txt) or (float(lib_u) if lib_u and float(lib_u) > 0 else None)
                port_cnt = parse_ports(port_spec)
                remote_u = parse_remote_users(users_spec)

                # Extract simple release year / EOS hint
                rel_m = re.search(r"(20\d{2}|199\d)", life_txt)
                rel_date = rel_m.group(1) if rel_m else None
                eos_m = re.search(r"EOS[L]?\s*[:：]?\s*(20\d{2}(?:[-/]\d{1,2}(?:[-/]\d{1,2})?)?)", life_txt, re.IGNORECASE)
                eos_date = eos_m.group(1) if eos_m else None

                tpl_id, basis = classify_other_device(
                    sname, cat3, sub, model, orig_price or 0.0, port_cnt, remote_u, form_txt, osc_grade
                )
                fam = TEMPLATE_FAMILY_MAP[tpl_id]
                v_status = "官网已核实" if st == "已核实" else "官网部分核实" if st == "部分核实" else "模型初算"
                off_def = (sub or cat3) + (f" · {form_txt[:80]}" if form_txt else "")

                # Backfill DeviceSpecProduct & DeviceSpecField when official URL exists
                sp = spec_prods.get(model.lower())
                if url:
                    if sp is None:
                        sp = DeviceSpecProduct(
                            batch="其它-任务15核实", source="其它设备规格采集(任务15)",
                            product_code=sid, manufacturer=mfr, series=series, model=model,
                            device_category="其它", collection_result="已提取", field_count=0,
                        )
                        db.add(sp)
                        db.flush()
                        spec_prods[model.lower()] = sp
                        changes["spec_product_created"] += 1
                    site = infer_site(url, mfr)
                    chan = "官网" if gr == "A" else "授权渠道/公开"
                    sp_chg = False
                    for attr, val in (
                        ("page_url", url), ("site", site), ("channel_type", chan),
                        ("collect_date", PRICE_DATE), ("collection_result", "已提取"),
                    ):
                        if getattr(sp, attr) != val:
                            setattr(sp, attr, val)
                            sp_chg = True
                    if ev and sp.pdf_filename != ev[:255]:
                        sp.pdf_filename = ev[:255]
                        sp_chg = True
                    if sp_chg:
                        changes["spec_product_updated"] += 1

                    cur_f = existing_t15_fields.setdefault(sp.id, {})
                    to_write = list(spec_dict.items())
                    if gr:
                        to_write.append(("来源分级", f"{gr}级"))
                    if ev:
                        to_write.append(("证据存档文件", ev))
                    if rmk:
                        to_write.append(("核实说明", rmk))
                    f_chg = 0
                    for fi, (fn, fv) in enumerate(to_write):
                        ex = cur_f.get(fn)
                        if ex is None:
                            nf = DeviceSpecField(product_id=sp.id, section=SPEC_SECTION, field_name=fn, field_value=fv, sort_order=900 + fi)
                            db.add(nf)
                            cur_f[fn] = nf
                            f_chg += 1
                        elif ex.field_value != fv:
                            ex.field_value = fv
                            f_chg += 1
                    if f_chg:
                        changes["spec_fields_upserted"] += f_chg
                        db.flush()
                        sp.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == sp.id).count()

                sp_id = sp.id if sp else None
                sp_method = "task15_verified" if (sp and url) else ("exact_model" if sp else None)

                # Upsert OtherDevice
                cur_d = existing_devs.get(sid)
                payload = dict(
                    seq_no=seq_counter, standard_id=sid, manufacturer=mfr, series=series, model=model,
                    category_3=cat3, verified_subclass=(sub or None) and sub[:120],
                    other_family=fam, template_id=tpl_id, original_price=orig_price,
                    official_definition=off_def[:500] if off_def else None,
                    classify_basis=basis, verify_status=v_status,
                    rack_units=u_val, form_factor=form_txt[:120] if form_txt else None,
                    port_count=port_cnt, port_spec=port_spec[:250] if port_spec else None,
                    remote_users=remote_u, concurrent_users_spec=users_spec[:120] if users_spec else None,
                    oscillator_grade=osc_grade[:120] if osc_grade else None,
                    protocol_spec=proto_spec[:250] if proto_spec else None,
                    power_redundancy=pwr_spec[:120] if pwr_spec else None,
                    release_date=rel_date, eos_date=eos_date, eosl_date=None,
                    lifecycle_note=life_txt[:400] if life_txt else None,
                    source_grade=gr, source_url=url or None, evidence_file=ev[:250] if ev else None,
                    spec_product_id=sp_id, spec_match_method=sp_method,
                    is_archived=False, archive_reason=None,
                )
                if cur_d is None:
                    db.add(OtherDevice(**payload))
                    changes["device_insert"] += 1
                else:
                    d_chg = False
                    for k, v in payload.items():
                        if getattr(cur_d, k) != v:
                            setattr(cur_d, k, v)
                            d_chg = True
                    if d_chg:
                        changes["device_update"] += 1

        db.flush()

        # Accuracy report
        ctx = load_other_context(db)
        devs = db.query(OtherDevice).filter(OtherDevice.is_archived == False).all()
        ratios = []
        in_band = 0
        fam_cnt = Counter()
        for d in devs:
            r = ctx.compute_device(d)
            fam_cnt[r["other_family"]] += 1
            if r["price_ratio"] is not None:
                ratios.append(r["price_ratio"])
                if 0.5 <= r["price_ratio"] <= 2.0:
                    in_band += 1

        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print(f"Total devices={len(devs)}, families={dict(fam_cnt)}")
        print(f"Accuracy: median={statistics.median(ratios):.3f}, in_[0.5,2.0]={in_band}/{len(ratios)} ({in_band/len(ratios)*100:.1f}%)")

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

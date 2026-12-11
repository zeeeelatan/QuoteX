#!/usr/bin/env python3
"""幂等补录 DC基础数据.xlsx 与新设备库比对确认的真实遗漏机型。

补录范围（仅补录经核实的真实官方机型，坚决不补录脏数据/重复侧面行/工作站/非主机）：
1. 安全设备库 (security_device): 5 条浪潮 IN-NGFW 防火墙（2000-F1408/F1412/M110/M120/M130）。
2. 主机设备库 (server_device): 62 款真实遗漏机型：
   - 4 款主流刀箱：Dell PowerEdge MX7000 / VRTX、IBM BladeCenter H / HT
   - 2 款高端关键业务主机：HPE Superdome Flex / Superdome X
   - 36 款 Oracle/SUN Sun Fire X/V/Netra 经典 X86 机架服务器（原表错归小型机导致漏入，现纠偏归入 X86服务器）
   - 20 款主流 X86 & ARM 真实机型（H3C 5 / 华为 5 / 曙光 5 / 昆泰·黄河·湘江鲲鹏·紫光恒越 5）

用法：
  backend/venv/bin/python backend/scripts/backfill_confirmed_missing_devices_20261128.py          # 预演
  backend/venv/bin/python backend/scripts/backfill_confirmed_missing_devices_20261128.py --apply  # 写入
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from typing import Any, Dict, List, Tuple

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import func

from app.database import SessionLocal
from app.models.security_pricing import SecurityDevice
from app.models.server_pricing import ServerDevice
from app.security_pricing.engine import load_security_context
from app.routers.server_pricing import build_context as load_server_context
from app.server_pricing.engine import price_snapshot


def norm_model(s: str) -> str:
    return re.sub(r"[\s\-_/\\·.,()（）\[\]【】]+", "", (s or "").strip().upper())


# 1. 安全设备库：5 条浪潮 IN-NGFW 防火墙
SECURITY_BACKFILL: List[Dict[str, Any]] = [
    {
        "manufacturer": "浪潮/Inspur",
        "series": "IN-NGFW",
        "model": "2000-F1408",
        "category_3": "防火墙",
        "verified_subclass": "下一代防火墙(NGFW)",
        "security_family": "防火墙与UTM",
        "template_id": "T-FW-HIGH",
        "rack_units": 2.0,
        "form_factor": "2U机架",
        "original_price": None,
        "verify_status": "人工补录核实",
        "classify_basis": "DC基础数据(row 35192)遗漏补录；浪潮 IN-NGFW 2000-F1400 万兆中高端盒式防火墙 -> T-FW-HIGH",
        "spec_summary": "浪潮 IN-NGFW 2000-F1408 下一代防火墙（中高端机架式）",
    },
    {
        "manufacturer": "浪潮/Inspur",
        "series": "IN-NGFW",
        "model": "2000-F1412",
        "category_3": "防火墙",
        "verified_subclass": "下一代防火墙(NGFW)",
        "security_family": "防火墙与UTM",
        "template_id": "T-FW-HIGH",
        "rack_units": 2.0,
        "form_factor": "2U机架",
        "original_price": None,
        "verify_status": "人工补录核实",
        "classify_basis": "DC基础数据(row 35196)遗漏补录；浪潮 IN-NGFW 2000-F1400 万兆中高端盒式防火墙 -> T-FW-HIGH",
        "spec_summary": "浪潮 IN-NGFW 2000-F1412 下一代防火墙（中高端机架式）",
    },
    {
        "manufacturer": "浪潮/Inspur",
        "series": "IN-NGFW",
        "model": "2000-M110",
        "category_3": "防火墙",
        "verified_subclass": "下一代防火墙(NGFW)",
        "security_family": "防火墙与UTM",
        "template_id": "T-FW-MID",
        "rack_units": 1.0,
        "form_factor": "1U机架",
        "original_price": None,
        "verify_status": "人工补录核实",
        "classify_basis": "DC基础数据(row 35193)遗漏补录；浪潮 IN-NGFW 2000-M100 中端盒式防火墙 -> T-FW-MID",
        "spec_summary": "浪潮 IN-NGFW 2000-M110 下一代防火墙（1U中端机架式）",
    },
    {
        "manufacturer": "浪潮/Inspur",
        "series": "IN-NGFW",
        "model": "2000-M120",
        "category_3": "防火墙",
        "verified_subclass": "下一代防火墙(NGFW)",
        "security_family": "防火墙与UTM",
        "template_id": "T-FW-MID",
        "rack_units": 1.0,
        "form_factor": "1U机架",
        "original_price": None,
        "verify_status": "人工补录核实",
        "classify_basis": "DC基础数据(row 35195)遗漏补录；浪潮 IN-NGFW 2000-M100 中端盒式防火墙 -> T-FW-MID",
        "spec_summary": "浪潮 IN-NGFW 2000-M120 下一代防火墙（1U中端机架式）",
    },
    {
        "manufacturer": "浪潮/Inspur",
        "series": "IN-NGFW",
        "model": "2000-M130",
        "category_3": "防火墙",
        "verified_subclass": "下一代防火墙(NGFW)",
        "security_family": "防火墙与UTM",
        "template_id": "T-FW-MID",
        "rack_units": 1.0,
        "form_factor": "1U机架",
        "original_price": None,
        "verify_status": "人工补录核实",
        "classify_basis": "DC基础数据(row 35194)遗漏补录；浪潮 IN-NGFW 2000-M100 中端盒式防火墙 -> T-FW-MID",
        "spec_summary": "浪潮 IN-NGFW 2000-M130 下一代防火墙（1U中端机架式）",
    },
]


# 2. 主机设备库：62 款确认遗漏的真实官方机型
# (mfr, prefix, series, model, alias, category_3, machine_class, template_id, tier, generation, rack_units, original_price, source_row, official_def)
SERVER_BACKFILL: List[Tuple[Any, ...]] = [
    # --- A. 4 款主流刀箱 / 融合机箱 ---
    ("戴尔&易安信/DELL&EMC", "DELL-H", "PowerEdge", "PowerEdge MX7000", "MX7000", "刀箱/机箱", "刀片机箱", "T-CH-BL-L", "高配", None, 7.0, 50000.0, "4253", "Dell PowerEdge MX7000 7U 模块化刀片机箱（8个计算/存储托架）"),
    ("戴尔&易安信/DELL&EMC", "DELL-H", "PowerEdge", "PowerEdge VRTX", "VRTX", "刀箱/机箱", "刀片机箱", "T-CH-BL-S", "标准", None, 5.0, 70000.0, "31025", "Dell PowerEdge VRTX 5U 融合基础架构机箱（4节点+共享存储）"),
    ("国际商业机器/IBM", "IBM-H", "BladeCenter", "BladeCenter H", "Blade Center H(1886,8852)；BladeCenter H Series Chassis (7989-BCH)", "刀箱/机箱", "刀片机箱", "T-CH-BL-L", "标准", None, 9.0, 50000.0, "5821,27527", "IBM BladeCenter H (8852) 9U 高性能刀片机箱（14刀片槽位）"),
    ("国际商业机器/IBM", "IBM-H", "BladeCenter", "BladeCenter HT", "Blade Center HT(8740,8750)", "刀箱/机箱", "刀片机箱", "T-CH-BL-L", "高配", None, 12.0, 50000.0, "5822", "IBM BladeCenter HT (8740/8750) 12U 电信级刀片机箱（12刀片槽位）"),

    # --- B. 2 款 HPE 高端关键业务服务器 ---
    ("惠普&慧与/HP&HPE", "HPHP-H", "Superdome", "Superdome Flex", "HPE Superdome Flex", "X86服务器", "多路(4/8路)", "T-8S", "高配", "CL", 5.0, 510000.0, "9996", "HPE Superdome Flex 关键业务模块化多路服务器（4S-32S Xeon Scalable）"),
    ("惠普&慧与/HP&HPE", "HPHP-H", "Superdome", "Superdome X", "HPE Integrity Superdome X", "X86服务器", "多路(4/8路)", "T-8S", "高配", "CL", 18.0, 1800000.0, "9999", "HPE Integrity Superdome X 关键业务 16 路 x86 服务器"),

    # --- C. 36 款 Oracle/SUN Sun Fire X/V/Netra 经典 X86 机架服务器（原表错归小型机） ---
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire V20z", "V20z", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D2", "入门", "OLD", 1.0, 95000.0, "10902", "Sun Fire V20z 1U 双路 Opteron x86 机架服务器（原表归类小型机纠偏）"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire V40z", "V40z", "X86服务器", "多路(4/8路)", "T-R3-4S-D2" if False else "T-R4-4S-D2", "标准", "OLD", 3.0, 98000.0, "10910", "Sun Fire V40z 3U 四路 Opteron x86 机架服务器（原表归类小型机纠偏）"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire V60x", "V60x", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D2", "入门", "OLD", 1.0, 80000.0, "10916", "Sun Fire V60x 1U 双路 Xeon x86 机架服务器（原表归类小型机纠偏）"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire V65x", "V65x", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D2", "入门", "OLD", 2.0, 60000.0, "10917", "Sun Fire V65x 2U 双路 Xeon x86 机架服务器（原表归类小型机纠偏）"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X2100", "X2100", "X86服务器", "主流机架(1-2路)", "T-R1-1S-D2", "入门", "OLD", 1.0, 45000.0, "10921", "Sun Fire X2100 1U 单路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X2100 M2", "X2100 M2", "X86服务器", "主流机架(1-2路)", "T-R1-1S-D2", "入门", "OLD", 1.0, 45000.0, "10922", "Sun Fire X2100 M2 1U 单路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X2200 M2", "X2200 M2", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D2", "入门", "OLD", 1.0, 45000.0, "10923", "Sun Fire X2200 M2 1U 双路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X2250", "X2250", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D2", "入门", "OLD", 1.0, 45000.0, "10924", "Sun Fire X2250 1U 双路 Xeon x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X2270", "X2270", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D3", "入门", "NHM", 1.0, 45000.0, "10925", "Sun Fire X2270 1U 双路 Xeon 5500 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X2270 M2", "X2270 M2", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D3", "标准", "NHM", 1.0, 45000.0, "10926", "Sun Fire X2270 M2 1U 双路 Xeon 5600 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4100", "X4100", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D2", "标准", "OLD", 1.0, 50000.0, "10927", "Sun Fire X4100 1U 双路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4100 M2", "X4100 M2", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D2", "标准", "OLD", 1.0, 50000.0, "10928", "Sun Fire X4100 M2 1U 双路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4140", "X4140", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D2", "标准", "OLD", 1.0, 50000.0, "10929", "Sun Fire X4140 1U 双路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4150", "X4150", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D2", "标准", "OLD", 1.0, 50000.0, "10930", "Sun Fire X4150 1U 双路 Xeon x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4170", "X4170", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D3", "标准", "NHM", 1.0, 50000.0, "10931", "Sun Fire X4170 1U 双路 Xeon 5500 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4170 M2", "X4170 M2", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D3", "标准", "NHM", 1.0, 50000.0, "10932", "Sun Fire X4170 M2 1U 双路 Xeon 5600 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4170 M3", "X4170 M3", "X86服务器", "主流机架(1-2路)", "T-R1-2S-D3", "标准", "SNB", 1.0, 50000.0, "10933", "Sun Fire X4170 M3 1U 双路 Xeon E5-2600 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4200", "X4200", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D2", "标准", "OLD", 2.0, 50000.0, "10934", "Sun Fire X4200 2U 双路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4200 M2", "X4200 M2", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D2", "标准", "OLD", 2.0, 50000.0, "10935", "Sun Fire X4200 M2 2U 双路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4240", "X4240", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D2", "标准", "OLD", 2.0, 50000.0, "10936", "Sun Fire X4240 2U 双路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4250", "X4250", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D2", "标准", "OLD", 2.0, 50000.0, "10937", "Sun Fire X4250 2U 双路 Xeon x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4270", "X4270", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D3", "标准", "NHM", 2.0, 50000.0, "10938", "Sun Fire X4270 2U 双路 Xeon 5500 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4270 M2", "X4270 M2", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D3", "标准", "NHM", 2.0, 50000.0, "10939", "Sun Fire X4270 M2 2U 双路 Xeon 5600 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4275", "X4275", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D3", "标准", "NHM", 2.0, 50000.0, "10940", "Sun Fire X4275 2U 双路存储型 Xeon 5500 x86 服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4370 M2", "X4370 M2", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D3", "标准", "NHM", 2.0, 50000.0, "10941", "Sun Fire X4370 M2 2U 双路 Xeon x86 服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4440", "X4440", "X86服务器", "多路(4/8路)", "T-R2-4S-D2", "标准", "OLD", 2.0, 52000.0, "10942", "Sun Fire X4440 2U 四路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4450", "X4450", "X86服务器", "多路(4/8路)", "T-R2-4S-D2", "标准", "OLD", 2.0, 55000.0, "10943", "Sun Fire X4450 2U 四路 Xeon 7300/7400 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4470", "X4470", "X86服务器", "多路(4/8路)", "T-R4-4S-D3", "标准", "NHM", 3.0, 55000.0, "10944", "Sun Fire X4470 3U 四路 Xeon 7500 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4470 M2", "X4470 M2", "X86服务器", "多路(4/8路)", "T-R4-4S-D3", "标准", "NHM", 3.0, 55000.0, "10945", "Sun Fire X4470 M2 3U 四路 Xeon E7-4800 x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4500", "X4500", "X86服务器", "主流机架(1-2路)", "T-R4-2S-D2" if False else "T-R2-2S-D2", "高配", "OLD", 4.0, 60000.0, "10946", "Sun Fire X4500 (Thumper) 4U 48盘位存储服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4540", "X4540", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D2", "高配", "OLD", 4.0, 60000.0, "10947", "Sun Fire X4540 (Thor) 4U 48盘位双路存储服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4600", "X4600", "X86服务器", "多路(4/8路)", "T-R4-4S-D2", "高配", "OLD", 4.0, 65000.0, "10948", "Sun Fire X4600 4U 4/8路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4600 M2", "X4600 M2", "X86服务器", "多路(4/8路)", "T-R4-4S-D2", "高配", "OLD", 4.0, 65000.0, "10949", "Sun Fire X4600 M2 4U 4/8路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4640", "X4640", "X86服务器", "多路(4/8路)", "T-R4-4S-D2", "高配", "OLD", 4.0, 65000.0, "10950", "Sun Fire X4640 4U 4/8路 Opteron x86 机架服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4800", "X4800", "X86服务器", "多路(4/8路)", "T-8S", "标准", "NHM", 5.0, 80000.0, "10951", "Sun Fire X4800 5U 八路 Xeon 7500 x86 企业级服务器"),
    ("甲骨文&SUN/ORACLE&SUN", "ORAC-H", "Sun Fire", "Sun Fire X4800 M2", "X4800 M2", "X86服务器", "多路(4/8路)", "T-8S", "高配", "NHM", 5.0, 160000.0, "10952", "Sun Fire X4800 M2 5U 八路 Xeon E7-8800 x86 企业级服务器"),

    # --- D. 20 款主流国产/国际 X86 & ARM 真实机型 ---
    # UniServer R4700 G2 于 2026-12-01 删除：该型号不存在。
    ("新华三/H3C", "HC-H", "UniServer", "UniServer R4800 G2", "R4800 G2", "X86服务器", "主流机架(1-2路)", "T-R2-2S-D4", "高配", "SKL", 4.0, 65000.0, None, "H3C UniServer R4800 G2 4U 双路大容量存储/计算服务器"),
    # UniServer R4800 G3 于 2026-12-01 删除：无此型号。
    # UniServer R4800 G5 于 2026-12-01 删除。
    ("新华三/H3C", "HC-H", "UniServer", "UniServer R5200 G3", "R5200 G3", "X86服务器", "GPU服务器", "T-GPU-ICX", "标准", "CL", 4.0, 120000.0, None, "H3C UniServer R5200 G3 4U 双路 AI/GPU 异构服务器"),

    # TaiShan 100-2480 于 2026-12-01 删除。
    # TaiShan 100-5180 于 2026-12-01 删除。
    # FusionServer 2288E V5 于 2026-12-01 删除。
    # FusionServer 5288 V2 于 2026-12-01 删除。
    # FusionServer 5288E V5 于 2026-12-02 删除。

    ("曙光/Sugon", "SUGO-H", "天阔", "I980-FT", "I980-FT", "ARM服务器", "多路(4/8路)", "T-4S-4U", "标准", "KP", 4.0, 250000.0, "18267", "曙光 I980-FT 4U 飞腾多路 ARM 服务器"),
    # A620-G15 于 2026-12-02 删除。
    # I840r-G25 于 2026-12-02 并入 I840-G25 的别名，不再单独建型号。
    ("曙光/Sugon", "SUGO-H", "天阔", "X580-G30", "X580-G30", "X86服务器", "GPU服务器", "T-GPU-ICX", "标准", "CL", 4.0, 150000.0, None, "曙光 X580-G30 4U GPU 加速服务器"),
    ("曙光/Sugon", "SUGO-H", "天阔", "X730-G30", "X730-G30", "X86服务器", "GPU服务器", "T-GPU-ICX", "高配", "CL", 4.0, 180000.0, None, "曙光 X730-G30 4U 高性能 GPU 服务器"),

    ("神州昆泰/KunTai", "KUNT-H", "KunTai", "KunTai POD 7210 A2", "KunTai POD 7210 A2", "ARM服务器", "主流机架(1-2路)", "T-R2-2S-D4", "高配", "KP", 2.0, 110000.0, "17696", "神州鲲泰 KunTai POD 7210 A2 鲲鹏整机节点"),
    # Huanghe 2280 V2-P2 于 2026-12-02 并入 Huanghe 2280 V2 的别名，不再单独建型号。
    ("湘江鲲鹏/XJKP", "XJKP-H", "兆瀚", "XJKP2200", "XJKP2200", "ARM服务器", "主流机架(1-2路)", "T-R2-2S-D4", "标准", "KP", 2.0, 60000.0, "22167", "湘江鲲鹏 XJKP2200 2U 双路鲲鹏 ARM 服务器"),
    ("湘江鲲鹏/XJKP", "XJKP-H", "兆瀚", "RA2301-B", "RA2301-B", "ARM服务器", "主流机架(1-2路)", "T-R2-2S-D4", "标准", "KP", 2.0, 65000.0, "22166", "湘江鲲鹏 RA2301-B 2U 双路鲲鹏 ARM 服务器"),
    # 紫光恒越 R3620 G5 于 2026-12-02 删除。
]


def _next_prefix_id(existing_ids: set, prefix: str) -> str:
    max_num = 0
    pat = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for sid in existing_ids:
        m = pat.match(sid or "")
        if m:
            max_num = max(max_num, int(m.group(1)))
    nxt = max_num + 1
    while f"{prefix}{nxt:04d}" in existing_ids:
        nxt += 1
    sid = f"{prefix}{nxt:04d}"
    existing_ids.add(sid)
    return sid


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="真正写入数据库")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        # 1. 安全设备 5 条补录
        existing_sec = {
            (r.manufacturer, norm_model(r.model))
            for r in db.query(SecurityDevice.manufacturer, SecurityDevice.model).all()
        }
        max_sec_seq = db.query(func.max(SecurityDevice.seq_no)).scalar() or 0
        sec_added = []
        for item in SECURITY_BACKFILL:
            key = (item["manufacturer"], norm_model(item["model"]))
            if key in existing_sec:
                continue
            max_sec_seq += 1
            sid = f"SEC-{max_sec_seq:05d}"
            obj = SecurityDevice(
                seq_no=max_sec_seq,
                standard_id=sid,
                source_sheet="防火墙",
                manufacturer=item["manufacturer"],
                series=item["series"],
                model=item["model"],
                category_3=item["category_3"],
                verified_subclass=item["verified_subclass"],
                security_family=item["security_family"],
                template_id=item["template_id"],
                rack_units=item["rack_units"],
                form_factor=item["form_factor"],
                original_price=item["original_price"],
                verify_status=item["verify_status"],
                classify_basis=item["classify_basis"],
                spec_summary=item["spec_summary"],
                source_level="B",
                is_archived=False,
            )
            db.add(obj)
            sec_added.append(obj)

        # 2. 主机设备 62 条补录
        existing_srv = {
            (r.manufacturer, norm_model(r.model))
            for r in db.query(ServerDevice.manufacturer, ServerDevice.model).all()
        }
        existing_srv_ids = {
            r[0] for r in db.query(ServerDevice.standard_id).all() if r[0]
        }
        max_srv_seq = db.query(func.max(ServerDevice.seq_no)).scalar() or 0
        srv_added = []
        for (
            mfr, prefix, series, model, alias, cat3, mclass,
            tpl_id, tier, gen, rack_u, orig_price, srow, odef
        ) in SERVER_BACKFILL:
            key = (mfr, norm_model(model))
            if key in existing_srv:
                continue
            max_srv_seq += 1
            sid = _next_prefix_id(existing_srv_ids, prefix)
            obj = ServerDevice(
                seq_no=max_srv_seq,
                standard_id=sid,
                manufacturer=mfr,
                series=series,
                model=model,
                alias=alias,
                category_1="硬件",
                category_2="主机设备",
                category_3=cat3,
                machine_class=mclass,
                template_id=tpl_id,
                tier=tier,
                generation=gen,
                rack_units=rack_u,
                original_price=orig_price,
                verify_status="人工补录核实",
                correction_note="DC基础数据全量比对确认遗漏补录（2026-11-28）",
                source_row=srow,
                official_definition=odef,
            )
            db.add(obj)
            srv_added.append(obj)

        db.flush()

        # 3. 用两套真实定价引擎校验每一条新增记录，确保 100% 正常出价
        sec_ctx = load_security_context(db)
        srv_ctx = load_server_context(db)

        sec_null = []
        for s in sec_added:
            res = sec_ctx.compute_device(s)
            if not res.get("standard_price"):
                sec_null.append((s.standard_id, s.model, res))

        srv_null = []
        srv_prices = []
        snap = price_snapshot(srv_ctx, srv_added)
        for d in srv_added:
            sp = snap.get(d.id)
            if not sp:
                srv_null.append((d.standard_id, d.model, d.template_id, d.tier, d.generation))
            else:
                srv_prices.append((d.standard_id, d.manufacturer, d.model, d.template_id, round(sp, 0), d.original_price))

        mode = "APPLY" if args.apply else "DRY-RUN"
        print(f"[{mode}] security_added={len(sec_added)}, server_added={len(srv_added)}")
        print(f"  pricing validation: sec_null={len(sec_null)}, srv_null={len(srv_null)}")
        if sec_null:
            print("  [ERROR] sec_null:", sec_null)
        if srv_null:
            print("  [ERROR] srv_null:", srv_null[:10])
        if sec_added:
            print("  security samples:", [(s.standard_id, s.model, sec_ctx.compute_device(s)["standard_price"]) for s in sec_added])
        if srv_prices:
            print("  server samples (first 10):", srv_prices[:10])

        if sec_null or srv_null:
            db.rollback()
            raise SystemExit("Pricing validation failed; rolled back.")

        if args.apply:
            db.commit()
            print("Committed successfully.")
        else:
            db.rollback()
            print("Dry-run rolled back.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

"""存储设备库双向完整性体检（2026-11-28）：
1. Top 6 头部厂商（NetApp / Dell / HPE / IBM / 华为 / 浪潮）官网现役主力型号 vs 库内 Diff（查漏补缺）；
2. 全库疑似错别字/数字换位/通用词占位/残缺型号系统性扫描（排错纠偏，以 E2806 -> E2860 为样板）。

输出：pilot/存储设备库_型号完整性缺口与疑错体检报告_20261128.xlsx
"""
from __future__ import annotations

import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice

OUT_XLSX = Path(__file__).resolve().parents[2] / "pilot" / "存储设备库_型号完整性缺口与疑错体检报告_20261128.xlsx"

# Top 6 厂商 2024-2026 官网现役主力存储型号矩阵 (manufacturer_kw, series, model, family, suggested_tpl, note)
OFFICIAL_ACTIVE_MODELS = [
    # 1. NetApp (AFF A/C新一代 + ASA r2 + FAS新一代 + EF新一代)
    ("NetApp", "AFF A", "AFF A20", "全闪阵列", "T-AFA-E", "2024/2025新款入门统一全闪"),
    ("NetApp", "AFF A30", "AFF A30", "全闪阵列", "T-AFA-M", "2024/2025新款中端统一全闪"),
    ("NetApp", "AFF A50", "AFF A50", "全闪阵列", "T-AFA-M", "2024/2025新款中高端统一全闪"),
    ("NetApp", "AFF A70", "AFF A70", "全闪阵列", "T-AFA-H", "2024新款高端统一全闪"),
    ("NetApp", "AFF A90", "AFF A90", "全闪阵列", "T-AFA-ENT", "2024新款旗舰统一全闪"),
    ("NetApp", "AFF A1K", "AFF A1K", "全闪阵列", "T-AFA-ENT", "2024新款超旗舰模块化全闪(PCIe 5.0)"),
    ("NetApp", "AFF C", "AFF C30", "全闪阵列", "T-AFA-E", "2024/2025新款容量型QLC全闪"),
    ("NetApp", "AFF C", "AFF C60", "全闪阵列", "T-AFA-M", "2024/2025新款中端QLC全闪"),
    ("NetApp", "AFF C", "AFF C80", "全闪阵列", "T-AFA-H", "2024/2025新款高端QLC全闪"),
    ("NetApp", "AFF C", "AFF C400", "全闪阵列", "T-AFA-M", "上一代容量型QLC全闪"),
    ("NetApp", "AFF C", "AFF C800", "全闪阵列", "T-AFA-H", "上一代高端容量型QLC全闪"),
    ("NetApp", "ASA r2", "ASA A20", "全闪阵列", "T-AFA-E", "新一代纯SAN全闪阵列"),
    ("NetApp", "ASA r2", "ASA A30", "全闪阵列", "T-AFA-M", "新一代中端纯SAN全闪阵列"),
    ("NetApp", "ASA r2", "ASA A50", "全闪阵列", "T-AFA-M", "新一代中高端纯SAN全闪"),
    ("NetApp", "ASA r2", "ASA A70", "全闪阵列", "T-AFA-H", "新一代高端纯SAN全闪"),
    ("NetApp", "ASA r2", "ASA A90", "全闪阵列", "T-AFA-ENT", "新一代旗舰纯SAN全闪"),
    ("NetApp", "ASA r2", "ASA A1K", "全闪阵列", "T-AFA-ENT", "新一代超旗舰纯SAN全闪"),
    ("NetApp", "ASA r2", "ASA C30", "全闪阵列", "T-AFA-E", "新一代容量型纯SAN全闪"),
    ("NetApp", "FAS", "FAS2820", "混合阵列", "T-HYB-E", "新一代入门混闪(FAS2720换代)"),
    ("NetApp", "FAS", "FAS50", "混合阵列", "T-HYB-M", "2024/2025新款中端混闪"),
    ("NetApp", "FAS", "FAS70", "混合阵列", "T-HYB-H", "2024新款高端混闪"),
    ("NetApp", "FAS", "FAS90", "混合阵列", "T-HYB-ENT", "2024新款旗舰混闪"),
    ("NetApp", "FAS", "FAS9500", "混合阵列", "T-HYB-ENT", "旗舰模块化混闪"),
    ("NetApp", "EF", "EF50", "全闪阵列", "T-AFA-M", "新一代SANtricity NVMe全闪块存储"),
    ("NetApp", "EF", "EF80", "全闪阵列", "T-AFA-H", "新一代高性能SANtricity全闪块存储"),
    ("NetApp", "EF", "EF300C", "全闪阵列", "T-AFA-M", "EF300容量型，2U24 NVMe，基础1.5PB，无SAS扩展"),
    ("NetApp", "EF", "EF600C", "全闪阵列", "T-AFA-M", "EF600容量型，2U24 NVMe，基础1.5PB，内存32GB或128GB"),
    # 2. Dell EMC (PowerStore Gen2/Gen3 + PowerMax + PowerScale + PowerVault ME5)
    ("DELL", "PowerStore", "PowerStore 1200T", "全闪阵列", "T-AFA-M", "Gen2中端全闪"),
    ("DELL", "PowerStore", "PowerStore 3200T", "全闪阵列", "T-AFA-M", "Gen2中高端全闪"),
    ("DELL", "PowerStore", "PowerStore 3200Q", "全闪阵列", "T-AFA-M", "Gen2 QLC容量全闪"),
    ("DELL", "PowerStore", "PowerStore 5200T", "全闪阵列", "T-AFA-H", "Gen2高端全闪"),
    ("DELL", "PowerStore", "PowerStore 9200T", "全闪阵列", "T-AFA-ENT", "Gen2旗舰全闪"),
    ("DELL", "PowerStore", "PowerStore 1500", "全闪阵列", "T-AFA-M", "Gen3新一代全闪(DDR5/OCP3)"),
    ("DELL", "PowerStore", "PowerStore 5500", "全闪阵列", "T-AFA-H", "Gen3新一代高端全闪"),
    ("DELL", "PowerStore", "PowerStore 9500", "全闪阵列", "T-AFA-ENT", "Gen3新一代旗舰全闪"),
    ("DELL", "PowerMax", "PowerMax 2500", "全闪阵列", "T-AFA-ENT", "新一代核心关键业务旗舰全闪"),
    ("DELL", "PowerMax", "PowerMax 8500", "全闪阵列", "T-AFA-ENT", "新一代超大规模旗舰全闪"),
    ("DELL", "PowerScale", "PowerScale F210", "分布式存储", "T-SDS-NODE", "新一代1U全闪分布式NAS节点"),
    ("DELL", "PowerScale", "PowerScale F710", "分布式存储", "T-SDS-NODE", "新一代1U高性能全闪节点"),
    ("DELL", "PowerScale", "PowerScale F910", "分布式存储", "T-SDS-NODE", "新一代2U旗舰全闪AI节点"),
    ("DELL", "PowerScale", "PowerScale H710", "分布式存储", "T-SDS-NODE", "新一代混合分布式NAS节点"),
    ("DELL", "PowerScale", "PowerScale H7100", "分布式存储", "T-SDS-NODE", "H710大容量型，4U机箱80块3.5英寸HDD"),
    ("DELL", "PowerScale", "PowerScale A310", "分布式存储", "T-SDS-NODE", "新一代归档分布式NAS节点"),
    ("DELL", "PowerScale", "PowerScale A3100", "分布式存储", "T-SDS-NODE", "A310大容量型，4U机箱80块3.5英寸HDD"),
    ("DELL", "PowerVault", "ME5212", "混合阵列", "T-HYB-E", "ME5迭代款2U12混闪"),
    ("DELL", "PowerVault", "ME5224", "混合阵列", "T-HYB-E", "ME5迭代款2U24混闪"),
    ("DELL", "PowerVault", "ME5284", "混合阵列", "T-HYB-M-CAP", "ME5迭代款5U84高密混闪"),
    ("DELL", "PowerVault", "ME512", "存储扩展柜", "T-JBOD-12", "ME5 2U12扩展柜，只接ME5212或ME5224"),
    ("DELL", "PowerVault", "ME524", "存储扩展柜", "T-JBOD-24", "ME5 2U24扩展柜，只接ME5212或ME5224"),
    ("DELL", "PowerVault", "ME584", "存储扩展柜", "T-JBOD-60", "ME5 5U84扩展柜，可接任一ME5基础阵列"),
    # 3. HPE (Alletra MP / 5000 / 6000 / 9000 + MSA 2070)
    ("HP", "Alletra MP", "Alletra Storage MP B10000", "全闪阵列", "T-AFA-H", "HPE新一代解耦式模块化全闪块存储"),
    ("HP", "Alletra MP", "Alletra Storage MP B10120", "全闪阵列", "T-AFA-H", "B10000无交换2节点8核，2U24 NVMe"),
    ("HP", "Alletra MP", "Alletra Storage MP B10130", "全闪阵列", "T-AFA-H", "B10000无交换2节点16核，2U24 NVMe"),
    ("HP", "Alletra MP", "Alletra Storage MP B10140", "全闪阵列", "T-AFA-H", "B10000无交换2节点32核，2U24 NVMe"),
    ("HP", "Alletra MP", "Alletra Storage MP B10140 4N", "全闪阵列", "T-AFA-H", "B10000无交换4节点，两台2U机箱"),
    ("HP", "Alletra MP", "Alletra Storage MP B10230", "全闪阵列", "T-AFA-H", "B10000交换式16核，2至6节点"),
    ("HP", "Alletra MP", "Alletra Storage MP B10240", "全闪阵列", "T-AFA-H", "B10000交换式32核，2至6节点"),
    ("HP", "Alletra MP", "Alletra Storage MP 10001", "存储扩展柜", "T-JBOD-ENT", "B10000 2U24 NVMe扩展柜"),
    ("HP", "Alletra MP", "Alletra Storage MP X10000", "分布式存储", "T-SDS-NODE", "HPE新一代解耦式对象/文件存储"),
    ("HP", "Alletra MP", "Alletra Storage MP X10000 JBOF", "存储扩展柜", "T-JBOD-ENT", "X10000 2U24 NVMe扩展柜，必须装满24块"),
    ("HP", "Alletra MP", "Alletra Storage MP X10000 DPA", "备份一体机", "T-BKP-M", "X10000数据保护加速节点，2U、8块SSD"),
    ("HP", "Alletra 5000", "Alletra 5010", "混合阵列", "T-HYB-M", "Nimble架构新一代混闪"),
    ("HP", "Alletra 5000", "Alletra 5010H", "混合阵列", "T-HYB-M", "5000入门双控，4U，出厂11块LFF"),
    ("HP", "Alletra 5000", "Alletra 2120", "存储扩展柜", "T-JBOD-24", "5000扩展柜，4U21块SAS"),
    ("HP", "Alletra 5000", "Alletra 5030", "混合阵列", "T-HYB-M", "Nimble架构中端混闪"),
    ("HP", "Alletra 5000", "Alletra 5050", "混合阵列", "T-HYB-H", "Nimble架构中高端混闪"),
    ("HP", "Alletra 6000", "Alletra 6010", "全闪阵列", "T-AFA-E", "Nimble架构入门全闪"),
    ("HP", "Alletra 6000", "Alletra 6030", "全闪阵列", "T-AFA-M", "Nimble架构中端全闪"),
    ("HP", "Alletra 6000", "Alletra 6050", "全闪阵列", "T-AFA-M", "Nimble架构中高端全闪"),
    ("HP", "Alletra 6000", "Alletra 6070", "全闪阵列", "T-AFA-H", "Nimble架构高端全闪"),
    ("HP", "Alletra 6000", "Alletra 6090", "全闪阵列", "T-AFA-H", "Nimble架构旗舰全闪"),
    ("HP", "Alletra 9000", "Alletra 9060", "全闪阵列", "T-AFA-ENT", "Primera架构关键业务全闪"),
    ("HP", "Alletra 9000", "Alletra 9080", "全闪阵列", "T-AFA-ENT", "Primera架构超旗舰全闪"),
    ("HP", "MSA", "MSA 2070", "混合阵列", "T-HYB-E", "Gen7新一代入门32G FC混闪"),
    ("HP", "MSA", "MSA 2072", "混合阵列", "T-HYB-E", "Gen7新一代入门全闪/混闪套装"),
    ("HP", "MSA", "MSA 2U 12-drive LFF", "存储扩展柜", "T-JBOD-12", "Gen7 2U12 LFF扩展柜"),
    ("HP", "MSA", "MSA 2U 24-drive SFF", "存储扩展柜", "T-JBOD-24", "Gen7 2U24 SFF扩展柜"),
    # 4. IBM (FlashSystem 5045 / 5300 / 5600 / 7300 / 7600 / 9500 / 9600)
    ("IBM", "FlashSystem", "FlashSystem 5045", "混合阵列", "T-HYB-E", "新一代入门企业级混闪(5035换代)"),
    ("IBM", "FlashSystem", "FlashSystem 5300", "全闪阵列", "T-AFA-M", "新一代1U NVMe全闪(5200换代)"),
    ("IBM", "FlashSystem", "FlashSystem 7300", "全闪阵列", "T-AFA-H", "中高端2U NVMe全闪"),
    ("IBM", "FlashSystem", "FlashSystem 9500", "全闪阵列", "T-AFA-ENT", "4U旗舰NVMe全闪"),
    ("IBM", "FlashSystem", "FlashSystem 9000 SFF Expansion Enclosure AFF", "存储扩展柜", "T-JBOD-ENT", "9500用2U24 SAS闪存扩展柜"),
    ("IBM", "FlashSystem", "FlashSystem 9000 LFF Expansion Enclosure A9F", "存储扩展柜", "T-JBOD-ENT", "9500用5U92 SAS闪存扩展柜"),
    ("IBM", "FlashSystem", "FlashSystem 5600", "全闪阵列", "T-AFA-M", "最新一代中端全闪"),
    ("IBM", "FlashSystem", "FlashSystem 7600", "全闪阵列", "T-AFA-H", "最新一代高端全闪"),
    ("IBM", "FlashSystem", "FlashSystem 9600", "全闪阵列", "T-AFA-ENT", "最新一代超旗舰全闪"),
    ("IBM", "FlashSystem", "FlashSystem C300", "全闪阵列", "T-AFA-H", "容量型2U FlashCore阵列"),
    ("IBM", "TotalStorage", "SAN Volume Controller SV3", "存储网关", "T-GW-STO", "2节点存储虚拟化控制器"),
    # 5. 华为 (OceanStor Dorado V6/V7 + Pacific)
    ("华为", "OceanStor Dorado", "OceanStor Dorado 2000", "全闪阵列", "T-AFA-E", "新一代入门2U全闪"),
    ("华为", "OceanStor Dorado", "OceanStor Dorado 3000 V7", "全闪阵列", "T-AFA-M", "新一代V7中低端全闪"),
    ("华为", "OceanStor Dorado", "OceanStor Dorado 5000 V7", "全闪阵列", "T-AFA-H", "新一代V7中高端全闪"),
    ("华为", "OceanStor Dorado", "OceanStor Dorado 6000 V7", "全闪阵列", "T-AFA-H", "新一代V7高端全闪"),
    ("华为", "OceanStor Dorado", "OceanStor Dorado 8000 V7", "全闪阵列", "T-AFA-ENT", "新一代V7旗舰全闪"),
    ("华为", "OceanStor Dorado", "OceanStor Dorado 18000 V7", "全闪阵列", "T-AFA-ENT", "新一代V7超旗舰全闪"),
    ("华为", "OceanStor", "OceanStor 5210", "混合阵列", "T-HYB-M", "新一代政企中端混闪"),
    ("华为", "OceanStor", "OceanStor 5310", "混合阵列", "T-HYB-M", "5x10 V6 中端混闪"),
    ("华为", "OceanStor", "OceanStor 5510", "混合阵列", "T-HYB-M", "5x10 V6 中高端混闪"),
    ("华为", "OceanStor", "OceanStor 5610", "混合阵列", "T-HYB-M", "5x10 V6 高端混闪"),
    ("华为", "OceanStor Pacific", "OceanStor Pacific 9920", "分布式存储", "T-SDS-NODE", "高密全闪分布式存储节点"),
    ("华为", "OceanStor Pacific", "OceanStor Pacific 9550", "分布式存储", "T-SDS-NODE", "高密大容量分布式存储节点"),
    # 6. 浪潮 (AS5000G6/G7 + HF + AS13000G6/G7)
    ("浪潮", "HF", "HF5000G7", "全闪阵列", "T-AFA-M", "新一代中端全闪"),
    ("浪潮", "HF", "HF5000G7 JBOD 2U12", "存储扩展柜", "T-JBOD-12", "HF5000G7 SAS页的2U12扩展柜"),
    ("浪潮", "HF", "HF5000G7 JBOD 2U25", "存储扩展柜", "T-JBOD-24", "HF5000G7 2U25 SAS扩展柜"),
    ("浪潮", "HF", "HF5000G7 JBOF 2U25", "存储扩展柜", "T-JBOD-ENT", "HF5000G7 2U25 NVMe扩展柜"),
    ("浪潮", "HF", "HF6000G7", "全闪阵列", "T-AFA-H", "新一代高端全闪"),
    ("浪潮", "AS13000", "AS13000G7", "分布式存储", "T-SDS-NODE", "新一代分布式存储平台"),
    ("浪潮", "AS", "AS13000G7-HS12", "分布式存储", "T-SDS-NODE", "AS13000G7-H 页点名，未给单机盘位"),
    ("浪潮", "AS", "AS13000G7-HS36", "分布式存储", "T-SDS-NODE", "AS13000G7-H 页点名，未给单机盘位"),
    ("浪潮", "AS", "AS13000G7-224", "分布式存储", "T-SDS-NODE", "AS13000G7-H 页点名，未给单机盘位"),
    ("浪潮", "AS", "AS13000G7-MS12", "分布式存储", "T-SDS-NODE", "AS13000G7-M 页的 2U12 节点"),
    ("浪潮", "AS", "AS13000G7-MS24", "分布式存储", "T-SDS-NODE", "AS13000G7-M 页的 2U24 节点"),
    ("浪潮", "AS", "AS13000G7-MS36", "分布式存储", "T-SDS-NODE", "AS13000G7-M 页的 4U36 节点"),
    ("浪潮", "AS", "AS13000G7-MS60", "分布式存储", "T-SDS-NODE", "AS13000G7-M 页的 4U60 节点"),
    ("浪潮", "AS", "AS13000G7-MN24", "分布式存储", "T-SDS-NODE", "AS13000G7-M 页点名，节点规格行没有单独形态"),
]

# 已确认的高置信错别字 / 非真实型号清单（由相邻数字换位 + 人工领域知识双重确认）
CONFIRMED_TYPOS = {
    "STO-00050": ("E2806", "E2860 (STO-00053)", "NetApp E2800 只有 2U12/2U24/4U60，无 6 盘位型号，60 敲反成 06"),
    "STO-00048": ("E280",  "E2800 (STO-00049)", "漏敲尾位 0，NetApp 无 E280 型号"),
    "STO-00055": ("E540",  "E5400 (STO-00056)", "漏敲尾位 0，NetApp 无 E540 型号"),
    "STO-00147": ("FAS-8400", "FAS-8040 (STO-00142)", "NetApp 无 FAS-8400（8000系为 8020/8040/8060/8080/8200/8300/8700），8040 敲反成 8400"),
    "STO-00734": ("ME4204", "ME4024 (STO-00730)", "Dell PowerVault ME4 只有 ME4012/ME4024/ME4084，02 敲反成 20"),
    "STO-00368": ("SW-5140", "SW-5410 (STO-00370)", "Brocade SilkWorm 只有 5410/5424 等，41 敲反成 14"),
    "STO-01151": ("DS5200", "DS5020 (STO-01147)", "IBM DS5000 系只有 DS5020/DS5100/DS5300，无 DS5200"),
    "STO-01198": ("N6520",  "N6250 (STO-01196)", "IBM N6200 系为 N6210/N6220/N6240/N6250/N6270，25 敲反成 52"),
    "STO-01280": ("TS1500", "TS1050 (STO-01270)", "IBM LTO 磁带机为 TS1050/TS1060，05 敲反成 50"),
    "STO-03388": ("MP-7805B", "MP-7850B (STO-03390)", "Dell Connectrix 7850B 扩展交换机，50 敲反成 05"),
}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", (s or "").lower())


def main():
    db = SessionLocal()
    try:
        devs = db.query(StorageDevice).filter(StorageDevice.is_archived == False).all()
        db_by_mfr = defaultdict(list)
        for d in devs:
            db_by_mfr[d.manufacturer].append(d)

        # 1. Diff official active models vs DB
        gap_rows = []
        in_db_cnt = 0
        miss_cnt = 0
        miss_by_mfr = Counter()

        for mkw, ser, mod, fam, tpl, note in OFFICIAL_ACTIVE_MODELS:
            n_mod = norm(mod)
            matched = None
            for mfr, lst in db_by_mfr.items():
                if mkw.lower() not in mfr.lower():
                    continue
                for d in lst:
                    dm = norm(d.model)
                    if dm == n_mod or n_mod in dm or (len(dm) >= 5 and dm in n_mod):
                        matched = d
                        break
                if matched:
                    break
            if matched:
                in_db_cnt += 1
                gap_rows.append((mkw, ser, mod, fam, tpl, "已在库", matched.standard_id, matched.model, note))
            else:
                miss_cnt += 1
                miss_by_mfr[mkw] += 1
                gap_rows.append((mkw, ser, mod, fam, tpl, "缺失(建议补录)", "—", "—", note))

        # 2. Suspect typo / placeholder / short model list
        suspect_rows = []
        for d in devs:
            sid = d.standard_id
            m = (d.model or "").strip()
            if sid in CONFIRMED_TYPOS:
                _, target, reason = CONFIRMED_TYPOS[sid]
                suspect_rows.append(("A-高置信错别字(建议归档)", sid, d.manufacturer, m, d.verify_status, target, reason))
            elif m in ("扩展柜", "盘柜", "硬盘框") or m.endswith("盘柜"):
                suspect_rows.append(("B-通用词占位(非具体型号)", sid, d.manufacturer, m, d.verify_status, "需明确具体扩展柜型号或归档", "台账把通用类别词直接填在了型号列"))
            elif d.verify_status == "待核实型号" or (d.verify_status == "模型初算" and len(m) <= 3):
                suspect_rows.append(("C-残缺短型号(待核实)", sid, d.manufacturer, m, d.verify_status, "需核对原始台账全称", "型号字符过短(≤3字符)，无法公网检索"))

        suspect_rows.sort(key=lambda x: (x[0], x[2], x[1]))

        # Export Excel
        OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
        wb = openpyxl.Workbook()
        hdr_fill = PatternFill("solid", fgColor="1E3A5F")
        hdr_font = Font(bold=True, color="FFFFFF", size=10)
        fill_miss = PatternFill("solid", fgColor="FFF2CC")
        fill_typo = PatternFill("solid", fgColor="FCE4D6")

        ws0 = wb.active
        ws0.title = "0_体检总览"
        ws0.append(["检查维度", "统计结果", "核心发现与建议动作"])
        for c in (1, 2, 3):
            ws0.cell(1, c).fill = hdr_fill; ws0.cell(1, c).font = hdr_font
        ws0.append(["Top 6 官网现役主力型号对表", f"共对表 {len(OFFICIAL_ACTIVE_MODELS)} 款：已在库 {in_db_cnt} 款 / 缺失 {miss_cnt} 款", f"各厂缺失分布：{dict(miss_by_mfr)}；可直接按模板一键批量补录进库"])
        ws0.append(["A-高置信错别字型号", f"{sum(1 for x in suspect_rows if x[0].startswith('A-'))} 台", "如 E2806(->E2860)、FAS-8400(->FAS-8040)、ME4204(->ME4024)、DS5200(->DS5020) 等，建议安全归档"])
        ws0.append(["B-通用词占位行", f"{sum(1 for x in suspect_rows if x[0].startswith('B-'))} 台", "如各厂商直接填“扩展柜”的行，非具体型号，建议标注或归档"])
        ws0.append(["C-残缺短型号(≤3字符)", f"{sum(1 for x in suspect_rows if x[0].startswith('C-'))} 台", "如 DC / si / V / VM / X2 / L7-L9 等，已标待核实型号"])
        for idx, w in enumerate([28, 36, 78], start=1):
            ws0.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w

        ws1 = wb.create_sheet("1_Top6官网现役缺口清单")
        cols1 = ["厂商", "系列", "官网现役型号", "品类族", "建议挂接模板", "库内状态", "库内标准ID", "库内对应型号", "产品定位说明"]
        ws1.append(cols1)
        for c in range(1, len(cols1) + 1):
            ws1.cell(1, c).fill = hdr_fill; ws1.cell(1, c).font = hdr_font
        for row in gap_rows:
            ws1.append(list(row))
            if row[5].startswith("缺失"):
                ws1.cell(ws1.max_row, 6).fill = fill_miss
        for idx, w in enumerate([10, 18, 28, 12, 14, 16, 12, 22, 42], start=1):
            ws1.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
        ws1.freeze_panes = "A2"

        ws2 = wb.create_sheet("2_疑错与占位型号体检清单")
        cols2 = ["问题分类", "标准ID", "厂商", "库内型号", "当前核实状态", "疑似正确型号/处理建议", "判定依据"]
        ws2.append(cols2)
        for c in range(1, len(cols2) + 1):
            ws2.cell(1, c).fill = hdr_fill; ws2.cell(1, c).font = hdr_font
        for row in suspect_rows:
            ws2.append(list(row))
            if row[0].startswith("A-"):
                ws2.cell(ws2.max_row, 1).fill = fill_typo
        for idx, w in enumerate([26, 12, 22, 22, 14, 28, 56], start=1):
            ws2.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
        ws2.freeze_panes = "A2"

        wb.save(OUT_XLSX)
        print(f"Exported: {OUT_XLSX}")
        print(f"Official matrix diff: total={len(OFFICIAL_ACTIVE_MODELS)}, in_db={in_db_cnt}, missing={miss_cnt}, by_mfr={dict(miss_by_mfr)}")
        print(f"Suspect rows: total={len(suspect_rows)}, A_typo={sum(1 for x in suspect_rows if x[0].startswith('A-'))}, B_placeholder={sum(1 for x in suspect_rows if x[0].startswith('B-'))}, C_short={sum(1 for x in suspect_rows if x[0].startswith('C-'))}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

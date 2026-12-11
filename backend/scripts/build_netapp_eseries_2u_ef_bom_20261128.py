"""NetApp E2612–E5724 (2U12/2U24) & EF550–EF570 全闪系列：真实部件库 + 23 台型号自有 BOM + 待采清单导出。

复用已入库的 14 个 C 级 NetApp 控制器/HIC 真实部件，仅新增 7 个真实部件：
- 4 个 2U 真实机框（DE1600 / DE5600 / DE212C / DE224C），按形态×后端SAS代数建、去档位化；
- 3 个 EF 全闪专用控制器（EF550-12G / EF560-12G / EF570-64G）。
全部 30 台 NetApp E/EF 系列至此 100% 落地型号自有标准/满配 BOM（零通用缓存条 STO-CACHE-32G）。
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

SECTION_NAME = "NetApp E系列真实部件（推算待校准）"
EXPORT_XLSX = Path(__file__).resolve().parents[2] / "pilot" / "存储部件库_NetApp_E系列2U与EF全闪待采价格清单_20261128.xlsx"

NEW_PARAMS = [
    ("P_NTAP_FRM_DE1600", "NetApp DE1600 2U12 SAS-2 机框", "=P_NTAP_FRM_DE6600*0.42",
     "同族比例推算(D级)：DE1600 2U12 3.5\" 6Gb SAS-2 控制框空框（锚定 DE6600×0.42，待采真实目录价替换）"),
    ("P_NTAP_FRM_DE5600", "NetApp DE5600 2U24 SAS-2 机框", "=P_NTAP_FRM_DE6600*0.50",
     "同族比例推算(D级)：DE5600 2U24 2.5\" 6Gb SAS-2 控制框空框（锚定 DE6600×0.50，待采真实目录价替换）"),
    ("P_NTAP_FRM_DE212C", "NetApp DE212C 2U12 SAS-3 机框", "=P_NTAP_FRM_DE460C*0.42",
     "同族比例推算(D级)：DE212C 2U12 3.5\" 12Gb SAS-3 控制框空框（锚定 DE460C×0.42，待采真实目录价替换）"),
    ("P_NTAP_FRM_DE224C", "NetApp DE224C 2U24 SAS-3 机框", "=P_NTAP_FRM_DE460C*0.50",
     "同族比例推算(D级)：DE224C 2U24 2.5\" 12Gb SAS-3 控制框空框（锚定 DE460C×0.50，待采真实目录价替换）"),
    ("P_NTAP_CTL_EF550_12G", "NetApp EF550 全闪控制器(12GB)", "=P_NTAP_CTL_E5500_12G*1.15",
     "同族比例推算(D级)：EF550 全闪专用单控（12GB/控，双控24GB；锚定 E5500-12G×1.15，待采真实目录价）"),
    ("P_NTAP_CTL_EF560_12G", "NetApp EF560 全闪控制器(12GB)", "=P_NTAP_CTL_E5600_12G*1.15",
     "同族比例推算(D级)：EF560 全闪专用单控（12GB/控，双控24GB；锚定 E5600-12G×1.15，待采真实目录价）"),
    ("P_NTAP_CTL_EF570_64G", "NetApp EF570 全闪控制器(64GB)", "=P_NTAP_CTL_E5700_64G*1.10",
     "同族比例推算(D级)：EF570 全闪专用单控（64GB/控，双控128GB；锚定 E5700-64G×1.10，待采真实目录价）"),
]

NEW_PARTS = [
    ("NTAP-FRM-DE1600", "控制框", "NetApp DE1600 2U12 SAS-2 控制框(空框)", False, "=P_NTAP_FRM_DE1600", "同族代差推算",
     "2U 12×3.5\" 6Gb SAS-2 控制框空框（含双电源/风扇），E2612/E2712/E5412/E5512/E5612 共用"),
    ("NTAP-FRM-DE5600", "控制框", "NetApp DE5600 2U24 SAS-2 控制框(空框)", False, "=P_NTAP_FRM_DE5600", "同族代差推算",
     "2U 24×2.5\" 6Gb SAS-2 控制框空框（含双电源/风扇），E2624/E2724/E5424/E5524/E5624/EF550/EF560 共用"),
    ("NTAP-FRM-DE212C", "控制框", "NetApp DE212C 2U12 SAS-3 控制框(空框)", False, "=P_NTAP_FRM_DE212C", "同族代差推算",
     "2U 12×3.5\" 12Gb SAS-3 控制框空框（含双电源/风扇），E2806/E2812 共用"),
    ("NTAP-FRM-DE224C", "控制框", "NetApp DE224C 2U24 SAS-3 控制框(空框)", False, "=P_NTAP_FRM_DE224C", "同族代差推算",
     "2U 24×2.5\" 12Gb SAS-3 控制框空框（含双电源/风扇），E2800/E2824/E5700/E5724/EF570 共用"),
    ("NTAP-CTL-EF550-12G", "控制器模块", "NetApp EF550 全闪单控制器（12GB 内存，板载 16Gb FC/10GbE）", False, "=P_NTAP_CTL_EF550_12G", "同族代差推算",
     "EF550 全闪单控：12GB DRAM（双控 24GB），板载 4×16Gb FC/10GbE，1×HIC 槽"),
    ("NTAP-CTL-EF560-12G", "控制器模块", "NetApp EF560 全闪单控制器（12GB 内存，板载 16Gb FC + 12Gb SAS）", False, "=P_NTAP_CTL_EF560_12G", "同族代差推算",
     "EF560 全闪单控：12GB DRAM（双控 24GB），板载 4×16Gb FC + 4×12Gb SAS，1×HIC 槽"),
    ("NTAP-CTL-EF570-64G", "控制器模块", "NetApp EF570 全闪单控制器（64GB 内存，板载 16Gb FC/10GbE + 12Gb SAS）", False, "=P_NTAP_CTL_EF570_64G", "同族代差推算",
     "EF570 全闪单控：64GB DRAM（双控 128GB 标配），支持 32Gb FC / 100GbE NVMe-oF HIC"),
]

# 23 台 2U12/2U24 混合与 EF550-EF570 全闪型号自有标准/满配 BOM
DEVICE_BOMS_2U_EF = {
    # --- E2600 (SAS-2 入门初代) ---
    "E2612": [
        ("NTAP-FRM-DE1600",     1, 1, False, "DE1600 2U12 3.5\" SAS-2 框"),
        ("NTAP-CTL-E2600-2G",   2, 2, True,  "双控共4GB，内存与板载口集成"),
        ("NTAP-HIC-E26-FC8-4P", 0, 2, True,  "标配用板载口；满配2张4口8Gb FC HIC"),
        ("STO-HDD-NLSAS8",      6, 12, True, "2U12 半配6盘 / 满配12盘（通用8T NL-SAS）"),
    ],
    "E2624": [
        ("NTAP-FRM-DE5600",     1, 1, False, "DE5600 2U24 2.5\" SAS-2 框"),
        ("NTAP-CTL-E2600-2G",   2, 2, True,  "双控共4GB，内存与板载口集成"),
        ("NTAP-HIC-E26-FC8-4P", 0, 2, True,  "标配用板载口；满配2张4口8Gb FC HIC"),
        ("STO-HDD-SAS24",      12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    # --- E2700 (SAS-2 入门后继) ---
    "E2712": [
        ("NTAP-FRM-DE1600",      1, 1, False, "DE1600 2U12 3.5\" SAS-2 框"),
        ("NTAP-CTL-E2700-4G",    2, 2, True,  "双控共8GB（C级官方PN E-X270400A-R6）"),
        ("NTAP-HIC-E27-FC16-4P", 0, 2, True,  "标配用板载口；满配2张X-56002-00-R6 HIC"),
        ("STO-HDD-NLSAS8",       6, 12, True, "2U12 半配6盘 / 满配12盘（通用8T NL-SAS）"),
    ],
    "E2700A": [
        ("NTAP-FRM-DE5600",      1, 1, False, "DE5600 2U24 2.5\" SAS-2 框（系列典型形态）"),
        ("NTAP-CTL-E2700-4G",    2, 2, True,  "双控共8GB（C级官方PN E-X270400A-R6）"),
        ("NTAP-HIC-E27-FC16-4P", 0, 2, True,  "标配用板载口；满配2张X-56002-00-R6 HIC"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    "E2724": [
        ("NTAP-FRM-DE5600",      1, 1, False, "DE5600 2U24 2.5\" SAS-2 框"),
        ("NTAP-CTL-E2700-4G",    2, 2, True,  "双控共8GB（C级官方PN E-X270400A-R6）"),
        ("NTAP-HIC-E27-FC16-4P", 0, 2, True,  "标配用板载口；满配2张X-56002-00-R6 HIC"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    # --- E2800 (SAS-3 入门) ---
    "E2806": [
        ("NTAP-FRM-DE212C",      1, 1, False, "DE212C 2U12 3.5\" SAS-3 框（E2806 6盘起配版）"),
        ("NTAP-CTL-E2800-8G",    2, 2, True,  "双控共16GB（C级官方PN E2800A-8GB）"),
        ("NTAP-HIC-E28-FC32-4P", 0, 2, True,  "标配用板载口；满配2张X-56034-00 HIC"),
        ("STO-HDD-NLSAS8",       6, 12, True, "2U12 起配6盘 / 满配12盘（通用8T NL-SAS）"),
    ],
    "E2812": [
        ("NTAP-FRM-DE212C",      1, 1, False, "DE212C 2U12 3.5\" SAS-3 框"),
        ("NTAP-CTL-E2800-8G",    2, 2, True,  "双控共16GB（C级官方PN E2800A-8GB）"),
        ("NTAP-HIC-E28-FC32-4P", 0, 2, True,  "标配用板载口；满配2张X-56034-00 HIC"),
        ("STO-HDD-NLSAS8",       6, 12, True, "2U12 半配6盘 / 满配12盘（通用8T NL-SAS）"),
    ],
    "E2800": [
        ("NTAP-FRM-DE224C",      1, 1, False, "DE224C 2U24 2.5\" SAS-3 框（系列典型形态）"),
        ("NTAP-CTL-E2800-8G",    2, 2, True,  "双控共16GB（C级官方PN E2800A-8GB）"),
        ("NTAP-HIC-E28-FC32-4P", 0, 2, True,  "标配用板载口；满配2张X-56034-00 HIC"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    "E2824": [
        ("NTAP-FRM-DE224C",      1, 1, False, "DE224C 2U24 2.5\" SAS-3 框"),
        ("NTAP-CTL-E2800-8G",    2, 2, True,  "双控共16GB（C级官方PN E2800A-8GB）"),
        ("NTAP-HIC-E28-FC32-4P", 0, 2, True,  "标配用板载口；满配2张X-56034-00 HIC"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    # --- E5400 (SAS-2 中端初代) ---
    "E5412": [
        ("NTAP-FRM-DE1600",     1, 1, False, "DE1600 2U12 3.5\" SAS-2 框"),
        ("NTAP-CTL-E5400-6G",   2, 2, True,  "双控共12GB（中端SAS-2初代）"),
        ("NTAP-HIC-E26-FC8-4P", 2, 2, True,  "中端标配双控对称2张4口8Gb FC HIC"),
        ("STO-HDD-NLSAS8",      6, 12, True, "2U12 半配6盘 / 满配12盘（通用8T NL-SAS）"),
    ],
    "E5400": [
        ("NTAP-FRM-DE5600",     1, 1, False, "DE5600 2U24 2.5\" SAS-2 框（系列典型形态）"),
        ("NTAP-CTL-E5400-6G",   2, 2, True,  "双控共12GB（中端SAS-2初代）"),
        ("NTAP-HIC-E26-FC8-4P", 2, 2, True,  "中端标配双控对称2张4口8Gb FC HIC"),
        ("STO-HDD-SAS24",      12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    "E5424": [
        ("NTAP-FRM-DE5600",     1, 1, False, "DE5600 2U24 2.5\" SAS-2 框"),
        ("NTAP-CTL-E5400-6G",   2, 2, True,  "双控共12GB（中端SAS-2初代）"),
        ("NTAP-HIC-E26-FC8-4P", 2, 2, True,  "中端标配双控对称2张4口8Gb FC HIC"),
        ("STO-HDD-SAS24",      12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    # --- E5500 (SAS-2 中端) ---
    "E5512": [
        ("NTAP-FRM-DE1600",      1, 1, False, "DE1600 2U12 3.5\" SAS-2 框"),
        ("NTAP-CTL-E5500-12G",   2, 2, True,  "双控共24GB（中端SAS-2）"),
        ("NTAP-HIC-E27-FC16-4P", 2, 2, True,  "中端标配双控对称2张4口16Gb FC HIC"),
        ("STO-HDD-NLSAS8",       6, 12, True, "2U12 半配6盘 / 满配12盘（通用8T NL-SAS）"),
    ],
    "E5500": [
        ("NTAP-FRM-DE5600",      1, 1, False, "DE5600 2U24 2.5\" SAS-2 框（系列典型形态）"),
        ("NTAP-CTL-E5500-12G",   2, 2, True,  "双控共24GB（中端SAS-2）"),
        ("NTAP-HIC-E27-FC16-4P", 2, 2, True,  "中端标配双控对称2张4口16Gb FC HIC"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    "E5524": [
        ("NTAP-FRM-DE5600",      1, 1, False, "DE5600 2U24 2.5\" SAS-2 框"),
        ("NTAP-CTL-E5500-12G",   2, 2, True,  "双控共24GB（中端SAS-2）"),
        ("NTAP-HIC-E27-FC16-4P", 2, 2, True,  "中端标配双控对称2张4口16Gb FC HIC"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    # --- E5600 (SAS-2 中端后继) ---
    "E5612": [
        ("NTAP-FRM-DE1600",      1, 1, False, "DE1600 2U12 3.5\" SAS-2 框"),
        ("NTAP-CTL-E5600-12G",   2, 2, True,  "双控共24GB（C级官方PN E5600A-12GB-0E-C）"),
        ("NTAP-HIC-E56-FC16-4P", 2, 2, True,  "中端标配2张 E5600 专用 HIC(X-56016-00-0E-C)"),
        ("STO-HDD-NLSAS8",       6, 12, True, "2U12 半配6盘 / 满配12盘（通用8T NL-SAS）"),
    ],
    "E5600": [
        ("NTAP-FRM-DE5600",      1, 1, False, "DE5600 2U24 2.5\" SAS-2 框（系列典型形态）"),
        ("NTAP-CTL-E5600-12G",   2, 2, True,  "双控共24GB（C级官方PN E5600A-12GB-0E-C）"),
        ("NTAP-HIC-E56-FC16-4P", 2, 2, True,  "中端标配2张 E5600 专用 HIC(X-56016-00-0E-C)"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    "E5624": [
        ("NTAP-FRM-DE5600",      1, 1, False, "DE5600 2U24 2.5\" SAS-2 框"),
        ("NTAP-CTL-E5600-12G",   2, 2, True,  "双控共24GB（C级官方PN E5600A-12GB-0E-C）"),
        ("NTAP-HIC-E56-FC16-4P", 2, 2, True,  "中端标配2张 E5600 专用 HIC(X-56016-00-0E-C)"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    # --- E5700 (SAS-3 中端) ---
    "E5700": [
        ("NTAP-FRM-DE224C",      1, 1, False, "DE224C 2U24 2.5\" SAS-3 框（系列典型形态）"),
        ("NTAP-CTL-E5700-16G",   2, 2, True,  "双控共32GB（C级官方PN E5700A-16GB）"),
        ("NTAP-HIC-E57-FC32-4P", 2, 2, True,  "中端标配2张 E5700 专用 HIC(X-56030-00)"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    "E5724": [
        ("NTAP-FRM-DE224C",      1, 1, False, "DE224C 2U24 2.5\" SAS-3 框"),
        ("NTAP-CTL-E5700-16G",   2, 2, True,  "双控共32GB（C级官方PN E5700A-16GB）"),
        ("NTAP-HIC-E57-FC32-4P", 2, 2, True,  "中端标配2张 E5700 专用 HIC(X-56030-00)"),
        ("STO-HDD-SAS24",       12, 24, True, "2U24 半配12盘 / 满配24盘（通用2.4T SAS）"),
    ],
    # --- EF550 / EF560 / EF570 (2U24 全闪阵列) ---
    "EF550": [
        ("NTAP-FRM-DE5600",      1, 1, False, "DE5600 2U24 2.5\" SAS-2 框"),
        ("NTAP-CTL-EF550-12G",   2, 2, True,  "EF550 全闪双控共24GB"),
        ("NTAP-HIC-E27-FC16-4P", 2, 2, True,  "全闪标配双控对称2张4口16Gb FC HIC"),
        ("STO-SSD-SAS384",      12, 24, True, "2U24 半配12盘 / 满配24盘（通用3.84T SAS SSD）"),
    ],
    "EF560": [
        ("NTAP-FRM-DE5600",      1, 1, False, "DE5600 2U24 2.5\" SAS-2 框"),
        ("NTAP-CTL-EF560-12G",   2, 2, True,  "EF560 全闪双控共24GB"),
        ("NTAP-HIC-E56-FC16-4P", 2, 2, True,  "全闪标配2张 E5600/EF560 专用 HIC(X-56016-00-0E-C)"),
        ("STO-SSD-SAS384",      12, 24, True, "2U24 半配12盘 / 满配24盘（通用3.84T SAS SSD）"),
    ],
    "EF570": [
        ("NTAP-FRM-DE224C",      1, 1, False, "DE224C 2U24 2.5\" SAS-3 框"),
        ("NTAP-CTL-EF570-64G",   2, 2, True,  "EF570 全闪双控共128GB 标配"),
        ("NTAP-HIC-E57-FC32-4P", 2, 2, True,  "全闪标配2张 E5700/EF570 专用 HIC(X-56030-00)"),
        ("STO-SSD-SAS384",      12, 24, True, "2U24 半配12盘 / 满配24盘（通用3.84T SAS SSD）"),
    ],
}


def export_workbook(ctx, results: list[dict]) -> None:
    EXPORT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    hdr_font = Font(bold=True, color="FFFFFF", size=10)
    fill_input = PatternFill("solid", fgColor="FFF8E7")

    ws1 = wb.active
    ws1.title = "1_新增7个真实部件待采清单"
    cols1 = [
        "部件PN", "部件类", "部件名称与规格", "官方硬件要点",
        "当前推算公式", "当前推算单价(元,D级)",
        "待采:官方PN", "待采:美元目录价(USD)", "待采:含税目录价(元,×8.023)",
        "待采:备件采购价(元)", "来源分级(A/B/C/D)", "出处URL", "证据存档文件",
    ]
    ws1.append(cols1)
    for c in range(1, len(cols1) + 1):
        cell = ws1.cell(1, c)
        cell.fill = hdr_fill; cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for pn, pcls, desc, _, formula, _, spec_note in NEW_PARTS:
        cur_p = ctx.part_prices.get(pn)
        ws1.append([pn, pcls, desc, spec_note, formula, round(cur_p, 2) if cur_p is not None else "", "", "", "", "", "", "", ""])
        for c in range(7, 14):
            ws1.cell(ws1.max_row, c).fill = fill_input

    for idx, w in enumerate([22, 12, 42, 46, 28, 18, 22, 18, 22, 16, 14, 34, 26], start=1):
        ws1.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
    ws1.freeze_panes = "A2"

    ws2 = wb.create_sheet("2_23台2U与EF全闪BOM对照")
    cols2 = ["标准ID", "型号", "配置来源", "标配参考价", "满配参考价", "BOM明细（PN × 标/满 @ 单价）"]
    ws2.append(cols2)
    for c in range(1, len(cols2) + 1):
        cell = ws2.cell(1, c); cell.fill = hdr_fill; cell.font = hdr_font
    for r in results:
        bom_txt = "；".join(
            f"{l['pn']} × {int(l['qty'])}/{int(l['full_qty'])} @ ¥{int(round(l['unit_price']))}"
            for l in r["bom_lines"]
        )
        ws2.append([r["standard_id"], r["model"], r["bom_source"], r["standard_price"], r["full_price"], bom_txt])
    for idx, w in enumerate([14, 12, 14, 16, 16, 96], start=1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
    ws2.freeze_panes = "A2"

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
        existing_params = {p.name: p for p in db.query(StoragePricingParam).all() if p.name}
        for name, label, formula, note in NEW_PARAMS:
            if name not in existing_params:
                db.add(StoragePricingParam(
                    sort_order=next_sort_p, is_section=False, section=SECTION_NAME,
                    name=name, label=label, value=None, formula=formula, note=note,
                ))
                next_sort_p += 1
                changes["param_added"] += 1

        max_sort_pt = db.query(StoragePricingPart.sort_order).order_by(StoragePricingPart.sort_order.desc()).first()
        next_sort_pt = (max_sort_pt[0] if max_sort_pt and max_sort_pt[0] is not None else 0) + 1
        existing_parts = {p.pn: p for p in db.query(StoragePricingPart).all()}
        for pn, pcls, desc, apply_bc, formula, nat, spec_note in NEW_PARTS:
            if pn not in existing_parts:
                db.add(StoragePricingPart(
                    sort_order=next_sort_pt, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=apply_bc, price_value=None, price_formula=formula,
                    price_nature=nat, price_source="D级同族比例推算(待采C/A/B目录或成交价)",
                    price_date="2026-11-28", remark=spec_note,
                ))
                next_sort_pt += 1
                changes["part_added"] += 1

        db.flush()

        devs = (
            db.query(StorageDevice)
            .filter(
                StorageDevice.manufacturer.ilike("%NetApp%"),
                StorageDevice.model.in_(list(DEVICE_BOMS_2U_EF.keys())),
                StorageDevice.is_archived == False,
            )
            .order_by(StorageDevice.standard_id)
            .all()
        )
        for d in devs:
            desired = DEVICE_BOMS_2U_EF[d.model]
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
        print(f"\n=== NetApp 2U12/2U24 & EF550–EF570（{len(results)} 台）型号自有 BOM 结果 ===")
        for r in results:
            print(f"  {r['standard_id']} | {r['model']:7s} | std=¥{r['standard_price']:>7,} | full=¥{r['full_price']:>7,}")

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

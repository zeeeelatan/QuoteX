"""NetApp E2660–E5760 试点：厂商真实部件库 + 型号自有标准/满配 BOM + 待采价格清单导出（D-067）。

遵循口径：
1. 全按厂商真实部件/FRU 建机框（DE6600 / DE460C）、细分控制器（含官方板载内存与板载口）、可选 HIC，通用盘单独复用 STO-HDD-NLSAS8；
2. 彻底取消 E 系列 BOM 中的通用缓存条 STO-CACHE-32G（内存归入细分控制器）；
3. 严禁使用 original_price 反推单价（D-066）；当前新增部件单价暂以公式引用既有 P_STO_* 过渡（标为「推算待校准 / D级」），
   同步导出 `pilot/存储部件库_NetApp_E系列试点待采价格清单_20261128.xlsx`，待采到 A/B 级新品/上市价后直接回填替换。
4. 100% 幂等：已存在的参数/部件不覆写价格；--apply 提交入库，默认预览回滚。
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
EXPORT_XLSX = Path(__file__).resolve().parents[2] / "pilot" / "存储部件库_NetApp_E系列试点待采价格清单_20261128.xlsx"

# 1. 过渡推算参数（仅公式引用既有 P_STO_*，待采到 A/B 级实价后替换）
PILOT_PARAMS = [
    # 机框（纯按真实机箱型号 × 后端 SAS 代数，去档位化）
    ("P_NTAP_FRM_DE6600", "NetApp DE6600 4U60 SAS-2 机框", "=P_STO_FRM_HYB_MC",
     "推算待校准(D级)：DE6600 4U60 6Gb SAS-2 控制托盘空框（E2660/E2760/E5460/E5560/E5660 共用）"),
    ("P_NTAP_FRM_DE460C", "NetApp DE460C 4U60 SAS-3 机框", "=P_STO_FRM_HYB_MC*1.1",
     "推算待校准(D级)：DE460C 4U60 12Gb SAS-3 控制托盘空框（E2860/E5760 共用）"),
    # 细分控制器（官方板载内存 + 板载主机口写入控制器本身，彻底取代通用缓存条）
    ("P_NTAP_CTL_E2600_2G",  "NetApp E2600 控制器(2GB)",  "=P_STO_CTL_MOD_HYB_E",
     "推算待校准(D级)：入门 SAS-2 初代，2GB/控（双控4GB），板载4×8Gb FC/2×6Gb SAS"),
    ("P_NTAP_CTL_E2700_4G",  "NetApp E2700 控制器(4GB)",  "=P_STO_CTL_MOD_HYB_E*1.25",
     "推算待校准(D级)：入门 SAS-2 后继，4GB/控（双控8GB），板载2×12Gb SAS"),
    ("P_NTAP_CTL_E2700_8G",  "NetApp E2700 控制器(8GB)",  "=P_STO_CTL_MOD_HYB_E*1.35",
     "推算待校准(D级)：入门 SAS-2 后继高配内存，8GB/控（双控16GB）"),
    ("P_NTAP_CTL_E2800_8G",  "NetApp E2800 控制器(8GB)",  "=P_STO_CTL_MOD_HYB_E*1.5",
     "推算待校准(D级)：入门 SAS-3，8GB/控（双控16GB），板载2×10GbE/16Gb FC"),
    ("P_NTAP_CTL_E2800_32G", "NetApp E2800 控制器(32GB)", "=P_STO_CTL_MOD_HYB_E*1.7",
     "推算待校准(D级)：入门 SAS-3 高配内存，32GB/控（双控64GB），板载2×10GbE/16Gb FC"),
    ("P_NTAP_CTL_E5400_6G",  "NetApp E5400 控制器(6GB)",  "=P_STO_CTL_MOD_HYB_M*0.95",
     "推算待校准(D级)：中端 SAS-2 初代，6GB/控（双控12GB），板载4×8Gb FC+4×6Gb SAS"),
    ("P_NTAP_CTL_E5400_12G", "NetApp E5400 控制器(12GB)", "=P_STO_CTL_MOD_HYB_M*1.0",
     "推算待校准(D级)：中端 SAS-2 初代高配内存，12GB/控（双控24GB）"),
    ("P_NTAP_CTL_E5500_12G", "NetApp E5500 控制器(12GB)", "=P_STO_CTL_MOD_HYB_M*1.05",
     "推算待校准(D级)：中端 SAS-2，12GB/控（双控24GB），板载4×16Gb FC/10GbE"),
    ("P_NTAP_CTL_E5600_12G", "NetApp E5600 控制器(12GB)", "=P_STO_CTL_MOD_HYB_M*1.12",
     "推算待校准(D级)：中端 SAS-2 后继，12GB/控（双控24GB），板载4×16Gb FC+4×12Gb SAS"),
    ("P_NTAP_CTL_E5600_48G", "NetApp E5600 控制器(48GB)", "=P_STO_CTL_MOD_HYB_M*1.25",
     "推算待校准(D级)：中端 SAS-2 后继高配内存，48GB/控（双控96GB）"),
    ("P_NTAP_CTL_E5700_16G", "NetApp E5700 控制器(16GB)", "=P_STO_CTL_MOD_HYB_M*1.25",
     "推算待校准(D级)：中端 SAS-3，16GB/控（双控32GB），板载2×10GbE/16Gb FC+4×12Gb SAS"),
    ("P_NTAP_CTL_E5700_64G", "NetApp E5700 控制器(64GB)", "=P_STO_CTL_MOD_HYB_M*1.45",
     "推算待校准(D级)：中端 SAS-3 高配内存，64GB/控（双控128GB）"),
    # 可选主机接口卡 HIC（双控对称成对选配：0 张或 2 张）
    ("P_NTAP_HIC_FC8_4P",  "NetApp 4口 8Gb FC HIC",  "=P_STO_SFP_FC*2",
     "推算待校准(D级)：E2600/E5400 4口 8Gb FC 主机接口卡（单张）"),
    ("P_NTAP_HIC_FC16_4P", "NetApp 4口 16Gb FC HIC", "=P_STO_SFP_FC*4",
     "推算待校准(D级)：E2700/E5500/E5600 4口 16Gb FC 主机接口卡（单张）"),
    ("P_NTAP_HIC_FC32_4P", "NetApp 4口 32Gb FC HIC", "=P_STO_SFP_FC*6",
     "推算待校准(D级)：E2800/E5700 4口 32Gb FC 主机接口卡（单张，X-57010-00 级）"),
]

# 2. 厂商真实部件库（pn, part_class, description, apply_brand_coef, formula, nature, spec_summary）
# 注：当前过渡阶段由通用 P_STO_* 公式推导故暂保留 apply_brand_coef=True；采到 NetApp 实价后改填实价并将 apply_brand_coef 置为 False（避免重复乘品牌系数）。
PILOT_PARTS = [
    ("NTAP-FRM-DE6600", "控制框", "NetApp DE6600 4U60 SAS-2 高密控制框(空框)", True, "=P_NTAP_FRM_DE6600", "推算待校准",
     "4U 60×3.5\" 6Gb SAS-2 控制托盘空框（含双电源/风扇/中背板），E2660/E2760/E5460/E5560/E5660 共用"),
    ("NTAP-FRM-DE460C", "控制框", "NetApp DE460C 4U60 SAS-3 高密控制框(空框)", True, "=P_NTAP_FRM_DE460C", "推算待校准",
     "4U 60×3.5\" 12Gb SAS-3 控制托盘空框（含双电源/风扇/中背板），E2860/E5760 共用"),
    ("NTAP-CTL-E2600-2G", "控制器模块", "NetApp E2600 单控制器（2GB 内存，板载 8Gb FC/6Gb SAS）", True, "=P_NTAP_CTL_E2600_2G", "推算待校准",
     "E2600 单控：2GB 电池保护 DRAM，板载 4×8Gb FC 或 2×6Gb SAS，1×HIC 槽"),
    ("NTAP-CTL-E2700-4G", "控制器模块", "NetApp E2700 单控制器（4GB 内存，板载 12Gb SAS）", True, "=P_NTAP_CTL_E2700_4G", "推算待校准",
     "E2700 单控标配：4GB DRAM（双控 8GB），板载 2×12Gb SAS，1×HIC 槽"),
    ("NTAP-CTL-E2700-8G", "控制器模块", "NetApp E2700 单控制器（8GB 内存，板载 12Gb SAS）", True, "=P_NTAP_CTL_E2700_8G", "推算待校准",
     "E2700 单控高配：8GB DRAM（双控 16GB），板载 2×12Gb SAS，1×HIC 槽"),
    ("NTAP-CTL-E2800-8G", "控制器模块", "NetApp E2800 单控制器（8GB 内存，板载 10GbE/16Gb FC）", True, "=P_NTAP_CTL_E2800_8G", "推算待校准",
     "E2800 单控标配：8GB DRAM（双控 16GB），板载 2×10GbE/16Gb FC，1×HIC 槽"),
    ("NTAP-CTL-E2800-32G", "控制器模块", "NetApp E2800 单控制器（32GB 内存，板载 10GbE/16Gb FC）", True, "=P_NTAP_CTL_E2800_32G", "推算待校准",
     "E2800 单控高配：32GB DRAM（双控 64GB），板载 2×10GbE/16Gb FC，1×HIC 槽"),
    ("NTAP-CTL-E5400-6G", "控制器模块", "NetApp E5400 单控制器（6GB 内存，板载 8Gb FC + 6Gb SAS）", True, "=P_NTAP_CTL_E5400_6G", "推算待校准",
     "E5400 单控标配：6GB DRAM（双控 12GB），板载 4×8Gb FC + 4×6Gb SAS，1×HIC 槽"),
    ("NTAP-CTL-E5400-12G", "控制器模块", "NetApp E5400 单控制器（12GB 内存，板载 8Gb FC + 6Gb SAS）", True, "=P_NTAP_CTL_E5400_12G", "推算待校准",
     "E5400 单控高配：12GB DRAM（双控 24GB），板载 4×8Gb FC + 4×6Gb SAS，1×HIC 槽"),
    ("NTAP-CTL-E5500-12G", "控制器模块", "NetApp E5500 单控制器（12GB 内存，板载 16Gb FC/10GbE）", True, "=P_NTAP_CTL_E5500_12G", "推算待校准",
     "E5500 单控：12GB DRAM（双控 24GB），板载 4×16Gb FC/10GbE，1×HIC 槽"),
    ("NTAP-CTL-E5600-12G", "控制器模块", "NetApp E5600 单控制器（12GB 内存，板载 16Gb FC + 12Gb SAS）", True, "=P_NTAP_CTL_E5600_12G", "推算待校准",
     "E5600 单控标配：12GB DRAM（双控 24GB），板载 4×16Gb FC + 4×12Gb SAS，1×HIC 槽"),
    ("NTAP-CTL-E5600-48G", "控制器模块", "NetApp E5600 单控制器（48GB 内存，板载 16Gb FC + 12Gb SAS）", True, "=P_NTAP_CTL_E5600_48G", "推算待校准",
     "E5600 单控高配：48GB DRAM（双控 96GB），板载 4×16Gb FC + 4×12Gb SAS，1×HIC 槽"),
    ("NTAP-CTL-E5700-16G", "控制器模块", "NetApp E5700 单控制器（16GB 内存，板载 10GbE/16Gb FC + 12Gb SAS）", True, "=P_NTAP_CTL_E5700_16G", "推算待校准",
     "E5700 单控标配：16GB DRAM（双控 32GB），板载 2×10GbE/16Gb FC + 4×12Gb SAS，1×HIC 槽"),
    ("NTAP-CTL-E5700-64G", "控制器模块", "NetApp E5700 单控制器（64GB 内存，板载 10GbE/16Gb FC + 12Gb SAS）", True, "=P_NTAP_CTL_E5700_64G", "推算待校准",
     "E5700 单控高配：64GB DRAM（双控 128GB），板载 2×10GbE/16Gb FC + 4×12Gb SAS，1×HIC 槽"),
    ("NTAP-HIC-E26-FC8-4P", "主机接口卡", "NetApp E2600/E5400 4口 8Gb FC 主机接口卡(HIC)", True, "=P_NTAP_HIC_FC8_4P", "推算待校准",
     "单张 4×8Gb FC HIC，双控系统对称成对配置（0 或 2 张）"),
    ("NTAP-HIC-E27-FC16-4P", "主机接口卡", "NetApp E2700/E5500/E5600 4口 16Gb FC 主机接口卡(HIC)", True, "=P_NTAP_HIC_FC16_4P", "推算待校准",
     "单张 4×16Gb FC HIC，双控系统对称成对配置（0 或 2 张）"),
    ("NTAP-HIC-E28-FC32-4P", "主机接口卡", "NetApp E2800/E5700 4口 32Gb FC 主机接口卡(HIC)", True, "=P_NTAP_HIC_FC32_4P", "推算待校准",
     "单张 4×32Gb FC HIC（X-57010-00 级），双控系统对称成对配置（0 或 2 张）"),
]

# 3. 7 台 4U60 试点型号自有标准/满配 BOM（零 STO-CACHE-32G，按真实硬件构成）
# model -> list of (pn, std_qty, full_qty, is_scalable, note)
PILOT_DEVICE_BOMS = {
    "E2660": [
        ("NTAP-FRM-DE6600",     1, 1, False, "DE6600 4U60 SAS-2 托盘"),
        ("NTAP-CTL-E2600-2G",   2, 2, True,  "双控共4GB，内存与板载口集成于控制器"),
        ("NTAP-HIC-E26-FC8-4P", 0, 2, True,  "标配用板载口；满配插2张4口8Gb FC HIC"),
        ("STO-HDD-NLSAS8",     30, 60, True, "4U60 半配30盘 / 满配60盘（通用8T NL-SAS）"),
    ],
    "E2760": [
        ("NTAP-FRM-DE6600",      1, 1, False, "DE6600 4U60 SAS-2 托盘"),
        ("NTAP-CTL-E2700-4G",    2, 2, True,  "双控共8GB（高配可选8G控）；内存与板载口集成"),
        ("NTAP-HIC-E27-FC16-4P", 0, 2, True,  "标配用板载口；满配插2张4口16Gb FC HIC"),
        ("STO-HDD-NLSAS8",      30, 60, True, "4U60 半配30盘 / 满配60盘（通用8T NL-SAS）"),
    ],
    "E2860": [
        ("NTAP-FRM-DE460C",      1, 1, False, "DE460C 4U60 SAS-3 托盘"),
        ("NTAP-CTL-E2800-8G",    2, 2, True,  "双控共16GB（高配可选32G控）；内存与板载口集成"),
        ("NTAP-HIC-E28-FC32-4P", 0, 2, True,  "标配用板载口；满配插2张4口32Gb FC HIC"),
        ("STO-HDD-NLSAS8",      30, 60, True, "4U60 半配30盘 / 满配60盘（通用8T NL-SAS）"),
    ],
    "E5460": [
        ("NTAP-FRM-DE6600",     1, 1, False, "DE6600 4U60 SAS-2 托盘"),
        ("NTAP-CTL-E5400-6G",   2, 2, True,  "双控共12GB（高配可选12G控）；中端SAS-2初代"),
        ("NTAP-HIC-E26-FC8-4P", 2, 2, True,  "中端标配双控对称2张4口8Gb FC HIC"),
        ("STO-HDD-NLSAS8",     30, 60, True, "4U60 半配30盘 / 满配60盘（通用8T NL-SAS）"),
    ],
    "E5560": [
        ("NTAP-FRM-DE6600",      1, 1, False, "DE6600 4U60 SAS-2 托盘"),
        ("NTAP-CTL-E5500-12G",   2, 2, True,  "双控共24GB；中端SAS-2"),
        ("NTAP-HIC-E27-FC16-4P", 2, 2, True,  "中端标配双控对称2张4口16Gb FC HIC"),
        ("STO-HDD-NLSAS8",      30, 60, True, "4U60 半配30盘 / 满配60盘（通用8T NL-SAS）"),
    ],
    "E5660": [
        ("NTAP-FRM-DE6600",      1, 1, False, "DE6600 4U60 SAS-2 托盘（外接支持SAS-3）"),
        ("NTAP-CTL-E5600-12G",   2, 2, True,  "双控共24GB（高配可选48G控）；中端SAS-2后继"),
        ("NTAP-HIC-E27-FC16-4P", 2, 2, True,  "中端标配双控对称2张4口16Gb FC HIC"),
        ("STO-HDD-NLSAS8",      30, 60, True, "4U60 半配30盘 / 满配60盘（通用8T NL-SAS）"),
    ],
    "E5760": [
        ("NTAP-FRM-DE460C",      1, 1, False, "DE460C 4U60 SAS-3 托盘"),
        ("NTAP-CTL-E5700-16G",   2, 2, True,  "双控共32GB（高配可选64G控）；中端SAS-3"),
        ("NTAP-HIC-E28-FC32-4P", 2, 2, True,  "中端标配双控对称2张4口32Gb FC HIC"),
        ("STO-HDD-NLSAS8",      30, 60, True, "4U60 半配30盘 / 满配60盘（通用8T NL-SAS）"),
    ],
}


def export_collection_workbook(ctx, pilot_results: list[dict]) -> None:
    EXPORT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    hdr_font = Font(bold=True, color="FFFFFF", size=10)
    fill_input = PatternFill("solid", fgColor="FFF8E7")

    # Sheet 1: 17 个厂商真实部件待采价格清单
    ws1 = wb.active
    ws1.title = "1_厂商真实部件待采价清单"
    cols1 = [
        "部件PN", "部件类", "部件名称与规格", "官方硬件要点",
        "当前过渡公式", "当前推算单价(元,D级)", "当前品牌系数标志",
        "待采:新品价/上市价(含13%税,元)", "待采:备件采购价(元)",
        "报价性质(目录/渠道/成交)", "来源分级(A/B/C/D)", "官方/渠道出处URL",
        "价格日期", "证据存档文件名", "备注(实价回填后apply_brand_coef置FALSE)",
    ]
    ws1.append(cols1)
    for c in range(1, len(cols1) + 1):
        cell = ws1.cell(1, c)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for pn, pcls, desc, apply_bc, formula, nat, spec_note in PILOT_PARTS:
        cur_p = ctx.part_prices.get(pn)
        row_vals = [
            pn, pcls, desc, spec_note,
            formula, round(cur_p, 2) if cur_p is not None else "",
            "TRUE(公式过渡)" if apply_bc else "FALSE",
            "", "", "", "", "", "", "",
            "采到 NetApp A/B级实价后直接回填新品价，并将 apply_brand_coef 改为 FALSE 避免重复乘 1.15",
        ]
        ws1.append(row_vals)
        r_idx = ws1.max_row
        for c in range(8, 15):
            ws1.cell(r_idx, c).fill = fill_input

    widths1 = [24, 12, 42, 46, 26, 18, 16, 22, 16, 18, 14, 34, 12, 24, 42]
    for idx, w in enumerate(widths1, start=1):
        ws1.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
    ws1.freeze_panes = "A2"

    # Sheet 2: E2660-E5760 试点型号自有 BOM 与试算对照
    ws2 = wb.create_sheet("2_E2660-E5760试点BOM对照")
    cols2 = [
        "标准ID", "型号", "配置来源", "参考模板", "标配参考价(D级过渡)", "满配参考价(D级过渡)",
        "BOM明细（部件PN × 标配/满配 @ 单价）",
    ]
    ws2.append(cols2)
    for c in range(1, len(cols2) + 1):
        cell = ws2.cell(1, c)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for r in pilot_results:
        bom_txt = "；".join(
            f"{l['pn']} × {int(l['qty'])}/{int(l['full_qty'])} @ ¥{int(round(l['unit_price']))}"
            for l in r["bom_lines"]
        )
        ws2.append([
            r["standard_id"], r["model"], r["bom_source"], r["template_id"],
            r["standard_price"], r["full_price"], bom_txt,
        ])
    widths2 = [14, 12, 14, 18, 18, 18, 96]
    for idx, w in enumerate(widths2, start=1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
    ws2.freeze_panes = "A2"

    wb.save(EXPORT_XLSX)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库并导出待采价清单")
    args = parser.parse_args()

    db = SessionLocal()
    changes = Counter()
    try:
        # 1. 参数分组标题行 + 过渡推算参数
        max_sort_p = db.query(StoragePricingParam.sort_order).order_by(StoragePricingParam.sort_order.desc()).first()
        next_sort_p = (max_sort_p[0] if max_sort_p and max_sort_p[0] is not None else 0) + 1

        has_sec = db.query(StoragePricingParam).filter(
            StoragePricingParam.is_section.is_(True),
            StoragePricingParam.label == SECTION_NAME,
        ).first()
        if not has_sec:
            db.add(StoragePricingParam(
                sort_order=next_sort_p, is_section=True, section=SECTION_NAME, label=SECTION_NAME,
            ))
            next_sort_p += 1
            changes["param_section_added"] += 1

        existing_params = {p.name: p for p in db.query(StoragePricingParam).all() if p.name}
        for name, label, formula, note in PILOT_PARAMS:
            if name not in existing_params:
                db.add(StoragePricingParam(
                    sort_order=next_sort_p, is_section=False, section=SECTION_NAME,
                    name=name, label=label, value=None, formula=formula, note=note,
                ))
                next_sort_p += 1
                changes["param_added"] += 1

        # 2. 厂商真实部件库
        max_sort_pt = db.query(StoragePricingPart.sort_order).order_by(StoragePricingPart.sort_order.desc()).first()
        next_sort_pt = (max_sort_pt[0] if max_sort_pt and max_sort_pt[0] is not None else 0) + 1
        existing_parts = {p.pn: p for p in db.query(StoragePricingPart).all()}
        for pn, pcls, desc, apply_bc, formula, nat, spec_note in PILOT_PARTS:
            if pn not in existing_parts:
                db.add(StoragePricingPart(
                    sort_order=next_sort_pt, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=apply_bc, price_value=None, price_formula=formula,
                    price_nature=nat, price_source="D-067试点过渡公式(待采A/B级实价)",
                    price_date="2026-11-28", remark=spec_note,
                ))
                next_sort_pt += 1
                changes["part_added"] += 1

        db.flush()

        # 3. 7 台 4U60 试点型号自有标准/满配 BOM
        pilot_devs = (
            db.query(StorageDevice)
            .filter(
                StorageDevice.manufacturer.ilike("%NetApp%"),
                StorageDevice.model.in_(list(PILOT_DEVICE_BOMS.keys())),
                StorageDevice.is_archived == False,
            )
            .order_by(StorageDevice.standard_id)
            .all()
        )
        for d in pilot_devs:
            desired = PILOT_DEVICE_BOMS[d.model]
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
        results = [ctx.compute_device(d) for d in pilot_devs]

        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print("\n=== NetApp E2660–E5760 试点型号自有 BOM 试算结果（D级过渡待校准） ===")
        for r in results:
            print(f"  {r['standard_id']} | {r['model']:6s} | src={r['bom_source']:10s} | std=¥{r['standard_price']:>7,} | full=¥{r['full_price']:>7,}")
            for l in r["bom_lines"]:
                print(f"      - {l['pn']:22s} | {l['part_class']:6s} | {int(l['qty']):2d}/{int(l['full_qty']):2d} @ ¥{l['unit_price']:>8,.0f} | sub=¥{l['subtotal']:>8,.0f} | {l['sizing_rule']}")

        if args.apply:
            db.commit()
            export_collection_workbook(ctx, results)
            print(f"\nCommitted to PostgreSQL & exported: {EXPORT_XLSX}")
        else:
            db.rollback()
            print("\nPreview rolled back (use --apply to persist).")
    finally:
        db.close()


if __name__ == "__main__":
    main()

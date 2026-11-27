#!/usr/bin/env python3
"""存储设备报价模型 · 标准配置模板。

新建 pilot/存储设备-满配.xlsx。
不改 pilot/存储设备-标准配置.xlsx，也不改主机修正版和两份联想试点表。

单价全部留空。锚价在对应部件都填上之前保持空白，设备行继续显示原价。
原价是阶梯占位，不写进单价。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "pilot" / "DC基础数据.xlsx"
OUT = ROOT / "pilot" / "存储设备-满配.xlsx"

FONT = "Arial"
F = Font(name=FONT, size=10)
FB = Font(name=FONT, size=10, bold=True)
FT = Font(name=FONT, size=14, bold=True)
FI = Font(name=FONT, size=10, color="0000FF")
FN = Font(name=FONT, size=9, italic=True, color="666666")
HEAD = PatternFill("solid", fgColor="D9E1F2")
YEL = PatternFill("solid", fgColor="FFFF00")
WRAP = Alignment(wrap_text=True, vertical="center")

# 名称, 部件类, 说明。单价在推算规则，这里只引用。
PARTS = [
    ("P_CTL_E", "控制器", "入门双控底座。含机箱、电源、风扇和板载端口，不含缓存条和硬盘。"),
    ("P_CTL_M", "控制器", "标准双控底座。含机箱、电源、风扇和板载端口，不含缓存条和硬盘。"),
    ("P_CTL_H", "控制器", "高端双控底座。含控制器机箱，不含扩展柜。"),
    ("P_CTL_AFA", "控制器", "全闪双控底座。含机箱、电源、风扇和板载端口，不含缓存条和硬盘。"),
    ("P_CACHE32", "缓存", "32GB 缓存一条。模板按条数凑 64 / 128 / 256GB。"),
    ("P_HDD8", "硬盘", "8TB NL-SAS 7.2K。容量型标准盘。"),
    ("P_HDD12", "硬盘", "1.2TB 10K SAS 2.5 英寸。性能型标准盘。"),
    ("P_SSD384", "硬盘", "3.84TB SAS SSD。全闪标准盘。"),
    ("P_SATA4", "硬盘", "4TB SATA。只用于桌面 NAS。"),
    ("P_JBOD12", "盘柜", "2U 12 盘位空柜。不含控制器，不含硬盘。"),
    ("P_JBOD24", "盘柜", "2U 24 盘位空柜。不含控制器，不含硬盘。"),
    ("P_JBOD60", "盘柜", "4U 60 盘位空柜。不含控制器，不含硬盘。"),
    ("P_LTO", "驱动", "LTO-9 半高驱动器一台。按今天重置同等能力，不按旧带机降价。"),
    ("P_LIB_S", "库体", "小型磁带库库体。不含驱动器，不含磁带。"),
    ("P_LIB_M", "库体", "中型磁带库库体。不含驱动器，不含磁带。"),
    ("P_BAK", "底座", "备份一体机或虚拟带库的底座。不含硬盘，不含去重和复制许可。"),
    ("P_FC24", "交换机", "24 口 FC 交换机，端口按满配。不含光模块。"),
    ("P_FC48", "交换机", "48 口 FC 交换机，端口按满配。不含光模块。"),
    ("P_FCDIR", "交换机", "FC 导向器整台。不是单端口价，不含光模块。"),
    ("P_IB40", "交换机", "40 口 IB 叶交换机。不含光模块。"),
    ("P_IBDIR", "交换机", "IB 核心机箱整台。不是单端口价，不含光模块。"),
    ("P_DSNODE", "节点", "分布式存储单节点底座。不含数据盘，不含集群交换机。"),
    ("P_DSSW", "交换", "分布式集群的交换，整集群一条，不按节点乘。"),
    ("P_NAS2", "机箱", "2 盘位桌面 NAS 空机。"),
    ("P_NAS4", "机箱", "4 盘位桌面 NAS 空机。"),
    ("P_NAS8", "机箱", "8 盘位桌面 NAS 空机。"),
]

# 模板ID, 报价族, 名称, 标准配置, [(部件, 数量), ...]
TEMPLATES = [
    ("T-ARY-E", "阵列", "入门混合双控", "1 套入门双控 + 2 条 32GB 缓存 + 12 块 8TB NL-SAS",
     [("P_CTL_E", 1), ("P_CACHE32", 2), ("P_HDD8", 12)]),
    ("T-ARY-M", "阵列", "标准混合双控", "1 套标准双控 + 4 条 32GB 缓存 + 24 块 1.2TB 10K",
     [("P_CTL_M", 1), ("P_CACHE32", 4), ("P_HDD12", 24)]),
    ("T-ARY-H", "阵列", "高端双控", "1 套高端双控 + 8 条 32GB 缓存 + 24 块 1.2TB 10K。盘在扩展柜上时改黄字数量。",
     [("P_CTL_H", 1), ("P_CACHE32", 8), ("P_HDD12", 24)]),
    ("T-AFA-E", "阵列", "入门全闪", "1 套全闪双控 + 2 条 32GB 缓存 + 12 块 3.84TB SSD",
     [("P_CTL_AFA", 1), ("P_CACHE32", 2), ("P_SSD384", 12)]),
    ("T-AFA-M", "阵列", "标准全闪", "1 套全闪双控 + 4 条 32GB 缓存 + 24 块 3.84TB SSD",
     [("P_CTL_AFA", 1), ("P_CACHE32", 4), ("P_SSD384", 24)]),
    ("T-BAK", "备份", "备份一体机", "1 台底座 + 12 块 8TB。虚拟带库用同一套。去重和复制许可不进价。",
     [("P_BAK", 1), ("P_HDD8", 12)]),
    ("T-JBOD-12", "扩展柜", "2U12 盘柜", "1 只空柜 + 12 块 8TB。不含控制器。",
     [("P_JBOD12", 1), ("P_HDD8", 12)]),
    ("T-JBOD-24", "扩展柜", "2U24 盘柜", "1 只空柜 + 24 块 1.2TB 10K。不含控制器。",
     [("P_JBOD24", 1), ("P_HDD12", 24)]),
    ("T-JBOD-60", "扩展柜", "4U60 盘柜", "1 只空柜 + 60 块 8TB。不含控制器。",
     [("P_JBOD60", 1), ("P_HDD8", 60)]),
    ("T-TAPE-1", "磁带", "磁带机", "1 台 LTO-9 半高驱动器。不含磁带。",
     [("P_LTO", 1)]),
    ("T-LIB-S", "磁带", "小型带库", "1 个小型库体 + 2 台 LTO-9。不含磁带。",
     [("P_LIB_S", 1), ("P_LTO", 2)]),
    ("T-LIB-M", "磁带", "中型带库", "1 个中型库体 + 4 台 LTO-9。不含磁带。",
     [("P_LIB_M", 1), ("P_LTO", 4)]),
    ("T-FC-24", "交换机", "24 口 FC", "1 台 24 口满配。不含光模块。",
     [("P_FC24", 1)]),
    ("T-FC-48", "交换机", "48 口 FC", "1 台 48 口满配。不含光模块。",
     [("P_FC48", 1)]),
    ("T-FC-DIR", "交换机", "FC 导向器", "1 台导向器。不含光模块。",
     [("P_FCDIR", 1)]),
    ("T-IB-40", "交换机", "IB 叶交换机", "1 台 40 口。不含光模块。",
     [("P_IB40", 1)]),
    ("T-IB-DIR", "交换机", "IB 核心", "1 台核心机箱。不含光模块。",
     [("P_IBDIR", 1)]),
    ("T-DS-NODE", "分布式", "分布式单节点", "1 个节点底座 + 12 块 8TB。集群交换在「集群加总」，不进这一行。",
     [("P_DSNODE", 1), ("P_HDD8", 12)]),
    ("T-NAS-2", "桌面NAS", "2 盘位", "1 台空机 + 2 块 4TB SATA。",
     [("P_NAS2", 1), ("P_SATA4", 2)]),
    ("T-NAS-4", "桌面NAS", "4 盘位", "1 台空机 + 4 块 4TB SATA。",
     [("P_NAS4", 1), ("P_SATA4", 4)]),
    ("T-NAS-8", "桌面NAS", "8 盘位", "1 台空机 + 8 块 8TB NL-SAS。",
     [("P_NAS8", 1), ("P_HDD8", 8)]),
]

BOM_LAST = 120
TPL_LAST = 40
SCALE = {"Isilon", "PowerScale", "OceanStor Pacific", "ParaStor", "NexData", "StoreVirtual"}
BACKUP_SERIES = {"StoreOnce", "StoreOnce Backup", "PowerProtect Data Domain", "Data Domain", "Dxi", "DXi-V", "Disk Library", "VTL"}
SHELF_CONTROLLER = ("STORWIZE", "3PAR", "UNITY", "DATA DOMAIN", "OCEANSTOR", "FAS", "VNX", "POWERMAX", "VPLEX")
SCALABLE = {"P_HDD8", "P_HDD12", "P_SSD384", "P_SATA4", "P_LTO"}


def add_name(wb, name, ref):
    wb.defined_names.add(DefinedName(name=name, attr_text=ref))


def header(ws, headers, row=1):
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row, c, h)
        cell.font = FB
        cell.fill = HEAD
        cell.alignment = WRAP


def widths(ws, cols):
    for i, w in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def yellow(cell, value, fmt=None):
    cell.value = value
    cell.font = FI
    cell.fill = YEL
    if fmt:
        cell.number_format = fmt


def text_or_blank(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def has_token(text, number):
    return re.search(rf"(^|[^0-9]){number}([^0-9]|$)", text) is not None


def classify(l3, series, model, remark):
    series_s = text_or_blank(series)
    model_s = text_or_blank(model)
    remark_s = text_or_blank(remark)
    blob = f"{series_s} {model_s} {remark_s}"
    upper = blob.upper()

    if l3 in {"光盘存储", "存储网关"}:
        return "", "暂不设模板，保留原价"

    if l3 == "桌面NAS存储":
        return "T-NAS-4", "建议先按 4 盘位。2 盘位改 T-NAS-2，8 盘位改 T-NAS-8"

    if l3 == "IB交换机":
        if any(k in upper for k in ("12800", "CS75", "MCS85", "CS850")):
            return "T-IB-DIR", "核心机箱。标准是整台，不是按端口摊"
        return "T-IB-40", "叶交换机。标准按 40 口，端口未逐台核对"

    if l3 == "SAN交换机":
        if any(k in upper for k in ("BRIDGE", "ATTO")):
            return "", "光纤桥，不是光纤交换机"
        if any(k in upper for k in ("DCX", "9710", "9718", "9720", "9980", "DIRECTOR", "SN8700", "SN8500", "MDS97", "MDS 97")):
            return "T-FC-DIR", "导向器。标准价是整台，不含光模块"
        if has_token(upper, 48) or has_token(upper, 64):
            return "T-FC-48", "型号里有 48 或 64 口"
        if has_token(upper, 24):
            return "T-FC-24", "型号里有 24 口"
        return "", "端口数未从型号读出，不默认挂 48 口"

    if l3 == "存储扩展柜":
        if any(k in upper for k in SHELF_CONTROLLER):
            return "", "控制器或备份设备标在扩展柜，先拣出，不按盘柜定价"
        if "12个驱动器" in remark_s or "24个驱动器" in remark_s:
            return "", "备注是驱动器位数，先确认是不是磁带扩展，不按磁盘柜定价"
        stated = re.search(r"(\d+)\s*U\s*/\s*(12|24|60)\b", remark_s)
        if stated:
            bay = stated.group(2)
            return f"T-JBOD-{bay}", f"备注写明 {stated.group(1)}U/{bay} 盘位"
        m = re.search(r"(?:DS|DE)-?(\d)(\d{2})", upper)
        if m and m.group(2) in {"12", "24", "60"}:
            bay = m.group(2)
            return f"T-JBOD-{bay}", f"从型号读到 {bay} 盘位"
        for bay in ("60", "24", "12"):
            if f"{bay}盘" in remark_s or has_token(upper, bay):
                return f"T-JBOD-{bay}", f"从型号或备注读到 {bay} 盘位"
        return "", "盘位数未从型号读出"

    if l3 == "磁带存储":
        if any(k in blob for k in ("虚拟", "VTL", "DXi", "Dxi", "Disk Library")) or series_s in BACKUP_SERIES:
            return "T-BAK", "虚拟带库或磁盘库，按备份一体机，不去重许可"
        if ("磁带机" in remark_s or "驱动器" in remark_s) and "磁带库" not in remark_s and "带库" not in remark_s:
            return "T-TAPE-1", "单驱动器。标准按 1 台 LTO-9"
        if any(k in remark_s for k in ("磁带库", "物理带库", "带库")):
            if any(k in remark_s for k in ("43U", "23U", "14U", "10个驱动", "12个驱动")):
                return "T-LIB-M", "中大型库。标准按 1 个库体 + 4 台 LTO-9"
            return "T-LIB-S", "小型库。标准按 1 个库体 + 2 台 LTO-9"
        return "", "备注未区分磁带机和带库"

    if l3 == "分布式存储" or series_s in SCALE or "分布式" in remark_s:
        return "T-DS-NODE", "按单节点。原表若是整集群，节点数未填，集群价不在这一行"

    if series_s in BACKUP_SERIES or any(k in remark_s for k in ("去重", "备份一体机")):
        return "T-BAK", "备份或去重设备。许可不进硬件价"

    flash = (
        series_s in {"AFF A", "FlashArray", "FA"}
        or any(k in remark_s for k in ("全闪", "闪存"))
        or re.search(r"\dF\b", model_s.replace(" ", "")) is not None
    )
    entry = "入门" in remark_s or "12盘" in remark_s
    if flash and entry:
        return "T-AFA-E", "全闪入门。标准按 12 块 3.84TB SSD"
    if flash:
        return "T-AFA-M", "全闪。标准按 24 块 3.84TB SSD。入门改 T-AFA-E"
    if entry:
        return "T-ARY-E", "入门混合。标准按 12 块 8TB。标准档改 T-ARY-M"
    if l3 in {"SAN存储", "统一存储", "NAS存储"}:
        return "T-ARY-M", "标准混合双控。高端改 T-ARY-H，全闪改 T-AFA-M，入门改 T-ARY-E"
    return "", "未识别的存储三级分类"


def load_rows():
    df = pd.read_excel(SRC)
    df["原始行号"] = df.index + 2
    storage = df[df["设备二级分类"] == "存储设备"]
    rows = []
    for rec in storage.to_dict("records"):
        tid, reason = classify(rec["设备三级分类"], rec["设备系列"], rec["设备型号"], rec["备注"])
        rows.append({
            "line": int(rec["原始行号"]),
            "vendor": text_or_blank(rec["厂商"]),
            "series": text_or_blank(rec["设备系列"]),
            "model": text_or_blank(rec["设备型号"]),
            "l3": text_or_blank(rec["设备三级分类"]),
            "remark": text_or_blank(rec["备注"]),
            "price": int(rec["整机价格"]),
            "tid": tid,
            "reason": reason,
            "count": chassis_count(tid, text_or_blank(rec["设备型号"]), text_or_blank(rec["备注"])),
        })
    host = df[(df["设备二级分类"] == "主机设备") & (df["设备型号"].astype(str) == "FC3171")]
    for rec in host.to_dict("records"):
        rows.append({
            "line": int(rec["原始行号"]),
            "vendor": text_or_blank(rec["厂商"]),
            "series": text_or_blank(rec["设备系列"]),
            "model": "FC3171",
            "l3": "SAN交换机",
            "remark": "自主机剔除清单收回",
            "price": int(rec["整机价格"]),
            "tid": "",
            "reason": "SAN 交换模块。端口数未读出，不默认挂 48 口",
            "count": None,
        })
    return rows


def chassis_count(tid, model, remark):
    """本机机箱自己的盘位或驱动器数。读不到就留空，锚价用模板标准件数。"""
    if not tid or tid.startswith("T-FC") or tid.startswith("T-IB"):
        return None
    text = f"{model} {remark}"
    stated = re.search(r"(\d+)\s*U\s*/\s*(12|24|60)\b", text)
    if stated and tid.startswith("T-JBOD"):
        return int(stated.group(2))
    found = re.search(r"T-JBOD-(\d+)$", tid)
    if found:
        return int(found.group(1))
    if tid == "T-TAPE-1":
        return 1
    if tid in {"T-LIB-S", "T-LIB-M"}:
        hit = re.search(r"(\d+)\s*个(?:半高)?驱动", text) or re.search(r"支持\s*(\d+)\s*个驱动", text)
        return int(hit.group(1)) if hit else None
    cleaned = re.sub(r"最多[^，,。；;]{0,16}", " ", text)
    hit = re.search(r"(\d+)\s*盘位", cleaned)
    if hit and tid.startswith(("T-ARY", "T-AFA", "T-BAK", "T-NAS", "T-DS")):
        count = int(hit.group(1))
        if 2 <= count <= 60:
            return count
    return None


def write_readme(ws):
    ws["A1"] = "存储设备报价模型 · 满配"
    ws["A1"].font = FT
    lines = [
        ("这张表做什么", "在标准配置上改成满配。填了「满配件数」的行，硬盘或驱动器按本机机箱的数量乘单价。读不到这个数的行，仍用模板里的标准件数。单价仍是黄字，现在全部空着，所以修正价仍显示原价。"),
        ("满配的边界", "只算控制框、盘柜或带库自己的盘位和驱动器。不加扩展柜上限，不加样本书上的最大容量。交换机模板已经是一台满端口的整机，不再按端口乘。"),
        ("六套公式", "阵列 = 双控底座 + 缓存 + 满配硬盘。扩展柜 = 空柜 + 盘位数 × 盘单价。磁带机 = 驱动器台数 × 驱动单价；物理带库 = 库体 + 驱动器数 × 驱动单价。交换机按整台。分布式单节点 = 节点底座 + 满配硬盘；集群加总仍用模板标准件数。桌面 NAS = 空机 + 盘。"),
        ("不做什么", "不覆盖上一版标准配置表，也不改主机修正版。原价不拿来填单价。软件许可和光模块、磁带介质不进价。"),
        ("还没锁定", "没有任何存储整机报价写进单价。光盘和存储网关不设模板。FC3171 端口未定，模板留空。"),
    ]
    for i, (name, text) in enumerate(lines, 3):
        ws.cell(i, 1, name).font = FB
        ws.cell(i, 2, text).font = F
        ws.cell(i, 2).alignment = WRAP
        ws.row_dimensions[i].height = 36
    widths(ws, [18, 120])


def write_rules(wb, ws):
    ws["A1"] = "推算规则"
    ws["A1"].font = FT
    ws["A2"] = "黄字是单价，单位元。留空表示还没有报价。不要把设备库原价填进来。填上以后，引用它的模板锚价会重算。"
    ws["A2"].font = FN
    ws["A2"].alignment = WRAP
    ws.merge_cells("A2:C2")
    ws.row_dimensions[2].height = 32
    header(ws, ["名称", "单价(元)", "这一项是什么"], row=4)
    for i, (name, _kind, note) in enumerate(PARTS):
        r = 5 + i
        ws.cell(r, 1, name).font = F
        yellow(ws.cell(r, 2), None, "#,##0")
        ws.cell(r, 3, note).font = F
        ws.cell(r, 3).alignment = WRAP
        ws.row_dimensions[r].height = 28
        add_name(wb, name, f"'推算规则'!$B${r}")
    widths(ws, [16, 14, 88])
    ws.freeze_panes = "A5"


def write_parts(ws):
    header(ws, ["部件PN", "部件类", "说明", "单价(元)"])
    for i, (name, kind, note) in enumerate(PARTS, 2):
        ws.cell(i, 1, name).font = F
        ws.cell(i, 2, kind).font = F
        ws.cell(i, 3, note).font = F
        ws.cell(i, 3).alignment = WRAP
        ws.cell(i, 4, f'=IF({name}="","",{name})').font = F
        ws.cell(i, 4).number_format = "#,##0"
        ws.row_dimensions[i].height = 28
    widths(ws, [16, 12, 88, 14])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:D{1 + len(PARTS)}"


def write_bom(ws):
    header(ws, ["模板ID", "部件PN", "数量", "单价(元)", "小计(元)", "按件"])
    r = 2
    for tid, _fam, _name, _desc, lines in TEMPLATES:
        for pn, qty in lines:
            ws.cell(r, 1, tid).font = F
            ws.cell(r, 2, pn).font = F
            yellow(ws.cell(r, 3), qty, "0")
            ws.cell(r, 4, f'=IFERROR(INDEX(部件库!$D$2:$D${1 + len(PARTS)},MATCH(B{r},部件库!$A$2:$A${1 + len(PARTS)},0)),"")').font = F
            ws.cell(r, 4).number_format = "#,##0"
            ws.cell(r, 5, f'=IF(OR(C{r}="",D{r}=""),"",C{r}*D{r})').font = F
            ws.cell(r, 5).number_format = "#,##0"
            ws.cell(r, 6, 1 if pn in SCALABLE else 0).font = F
            r += 1
    last = r - 1
    if last > BOM_LAST:
        raise SystemExit(f"BOM 行数 {last} 超过预留 {BOM_LAST}")
    widths(ws, [14, 16, 10, 14, 14, 10])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:F{last}"
    return last


def write_templates(ws):
    header(ws, ["模板ID", "报价族", "模板名称", "标准配置", "锚价(元)", "公式", "固定(元)", "标准件数", "单件(元)"])
    formulas = {
        "阵列": "双控底座 + 缓存 + 标准硬盘",
        "备份": "底座 + 标准硬盘",
        "扩展柜": "空柜 + 盘位数 × 盘单价",
        "磁带": "驱动器，或库体 + 驱动器数 × 驱动单价",
        "交换机": "整台端口档，不含光模块",
        "分布式": "节点底座 + 标准硬盘。集群交换另计",
        "桌面NAS": "空机 + 盘",
    }
    for i, (tid, fam, name, desc, _lines) in enumerate(TEMPLATES, 2):
        ws.cell(i, 1, tid).font = F
        ws.cell(i, 2, fam).font = F
        ws.cell(i, 3, name).font = F
        ws.cell(i, 4, desc).font = F
        ws.cell(i, 4).alignment = WRAP
        ws.cell(
            i, 5,
            f'=IF(COUNTIF(标准配置BOM!$A$2:$A${BOM_LAST},A{i})=0,"",'
            f'IF(SUMPRODUCT((标准配置BOM!$A$2:$A${BOM_LAST}=A{i})*(标准配置BOM!$E$2:$E${BOM_LAST}=""))>0,"",'
            f'SUMIF(标准配置BOM!$A$2:$A${BOM_LAST},A{i},标准配置BOM!$E$2:$E${BOM_LAST})))',
        ).font = F
        ws.cell(i, 5).number_format = "#,##0"
        ws.cell(i, 6, formulas[fam]).font = FN
        ws.cell(
            i, 7,
            f'=IF(E{i}="","",SUMIFS(标准配置BOM!$E$2:$E${BOM_LAST},标准配置BOM!$A$2:$A${BOM_LAST},A{i},标准配置BOM!$F$2:$F${BOM_LAST},0))',
        ).font = F
        ws.cell(i, 7).number_format = "#,##0"
        ws.cell(
            i, 8,
            f'=SUMIFS(标准配置BOM!$C$2:$C${BOM_LAST},标准配置BOM!$A$2:$A${BOM_LAST},A{i},标准配置BOM!$F$2:$F${BOM_LAST},1)',
        ).font = F
        ws.cell(
            i, 9,
            f'=IF(OR(E{i}="",H{i}="",H{i}=0),"",'
            f'SUMIFS(标准配置BOM!$E$2:$E${BOM_LAST},标准配置BOM!$A$2:$A${BOM_LAST},A{i},标准配置BOM!$F$2:$F${BOM_LAST},1)/H{i})',
        ).font = F
        ws.cell(i, 9).number_format = "#,##0"
        ws.row_dimensions[i].height = 30
    if len(TEMPLATES) + 1 > TPL_LAST:
        raise SystemExit("模板行数超过预留")
    widths(ws, [14, 12, 18, 72, 14, 42, 14, 12, 14])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:I{1 + len(TEMPLATES)}"


def write_cluster(ws):
    ws["A1"] = "集群加总"
    ws["A1"].font = FT
    ws["A2"] = "集群锚价 = 节点数 × 节点锚价 + 交换。这里的节点锚价用模板标准件数，不跟某一行的满配件数走。节点数和交换都有数才计算。"
    ws["A2"].font = FN
    ws["A2"].alignment = WRAP
    ws.merge_cells("A2:F2")
    ws.row_dimensions[2].height = 32
    header(ws, ["集群ID", "节点模板", "节点数", "交换(元)", "节点锚价(元)", "集群锚价(元)"], row=4)
    ws.cell(5, 1, "F-DS").font = F
    yellow(ws.cell(5, 2), "T-DS-NODE")
    yellow(ws.cell(5, 3), None, "0")
    ws.cell(5, 4, '=IF(P_DSSW="","",P_DSSW)').font = F
    ws.cell(5, 4).number_format = "#,##0"
    ws.cell(
        5, 5,
        f'=IF(B5="","",IFERROR(INDEX(标准配置模板!$E$2:$E${TPL_LAST},MATCH(B5,标准配置模板!$A$2:$A${TPL_LAST},0)),""))',
    ).font = F
    ws.cell(5, 5).number_format = "#,##0"
    ws.cell(
        5, 6,
        '=IF(OR(NOT(ISNUMBER(C5)),NOT(ISNUMBER(D5)),NOT(ISNUMBER(E5)),C5<=0),"",C5*E5+D5)',
    ).font = F
    ws.cell(5, 6).number_format = "#,##0"
    widths(ws, [12, 14, 12, 14, 16, 16])
    ws.freeze_panes = "A5"


def write_devices(ws, rows):
    header(ws, ["原始行号", "厂商", "设备系列", "设备型号", "设备三级分类", "备注", "原整机价格(元)", "模板ID", "满配件数", "归类依据", "锚价(元)", "修正后价格(元)", "价格口径"])
    for i, rec in enumerate(rows):
        r = i + 2
        values = [rec["line"], rec["vendor"], rec["series"], rec["model"], rec["l3"], rec["remark"], rec["price"]]
        for c, v in enumerate(values, 1):
            ws.cell(r, c, v).font = F
        ws.cell(r, 7).number_format = "#,##0"
        yellow(ws.cell(r, 8), rec["tid"] or None)
        yellow(ws.cell(r, 9), rec["count"], "0")
        ws.cell(r, 10, rec["reason"]).font = FN

        def at(col, row=r):
            return (
                f'INDEX(标准配置模板!${col}$2:${col}${TPL_LAST},'
                f'MATCH(H{row},标准配置模板!$A$2:$A${TPL_LAST},0))'
            )

        ws.cell(
            r, 11,
            f'=IF(H{r}="","",IFERROR('
            f'IF({at("E")}="","",'
            f'IF(OR(I{r}="",NOT(ISNUMBER(I{r})),{at("H")}="",{at("H")}=0),'
            f'{at("E")},{at("G")}+I{r}*{at("I")})'
            f'),""))',
        ).font = F
        ws.cell(r, 11).number_format = "#,##0"
        ws.cell(r, 12, f'=IF(K{r}="",G{r},K{r})').font = F
        ws.cell(r, 12).number_format = "#,##0"
        ws.cell(r, 13, f'=IF(H{r}="","未设模板",IF(K{r}="","原价保留（单价未锁定）",IF(ISNUMBER(I{r}),"满配","模板标准配置")))').font = F
    last = 1 + len(rows)
    widths(ws, [12, 28, 24, 32, 14, 28, 16, 14, 12, 52, 14, 16, 24])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:M{last}"
    return last


def write_summary(ws, device_last):
    header(ws, ["模板ID", "报价族", "模板名称", "设备行数"])
    for i, (tid, fam, name, _desc, _lines) in enumerate(TEMPLATES, 2):
        ws.cell(i, 1, tid).font = F
        ws.cell(i, 2, fam).font = F
        ws.cell(i, 3, name).font = F
        ws.cell(i, 4, f'=COUNTIF(存储设备!$H$2:$H${device_last},A{i})').font = F
    blank_row = 2 + len(TEMPLATES)
    ws.cell(blank_row, 1, "（空）").font = F
    ws.cell(blank_row, 2, "").font = F
    ws.cell(blank_row, 3, "未设模板").font = F
    ws.cell(blank_row, 4, f'=COUNTBLANK(存储设备!$H$2:$H${device_last})').font = F
    total_row = blank_row + 1
    ws.cell(total_row, 3, "合计").font = FB
    ws.cell(total_row, 4, f"=SUM(D2:D{blank_row})").font = FB
    widths(ws, [14, 12, 18, 12])
    ws.freeze_panes = "A2"


def build():
    rows = load_rows()
    wb = Workbook()
    readme = wb.active
    readme.title = "说明"
    rules = wb.create_sheet("推算规则")
    parts = wb.create_sheet("部件库")
    tpl = wb.create_sheet("标准配置模板")
    bom = wb.create_sheet("标准配置BOM")
    cluster = wb.create_sheet("集群加总")
    devices = wb.create_sheet("存储设备")
    summary = wb.create_sheet("归类统计")
    write_readme(readme)
    write_rules(wb, rules)
    write_parts(parts)
    write_bom(bom)
    write_templates(tpl)
    write_cluster(cluster)
    last = write_devices(devices, rows)
    write_summary(summary, last)
    wb.save(OUT)
    from collections import Counter
    counts = Counter(r["tid"] or "（空）" for r in rows)
    print(f"written {OUT}")
    print(f"devices {len(rows)}")
    for key, n in counts.most_common():
        print(f"{n:5} {key}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        OUT = Path(sys.argv[1])
    build()

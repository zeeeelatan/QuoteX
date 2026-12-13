"""把服务器定价模型导出为可联动的 Excel 工作簿。

布局与《主机设备-满配-设备库》一致，导出后可再由 importer 导入：
推算规则 B 列与部件库 G 列写成 Excel 名称，所有金额列都是公式，
在 Excel / WPS 中改黄色表头列即可整表联动；口径与 engine.compute_device 一致。
"""
from __future__ import annotations

import io
import re
from datetime import datetime
from typing import Any, Iterable, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from sqlalchemy.orm import Session

from app.models.server_pricing import (
    ServerDevice, ServerDeviceAdjustment, ServerPricingBom, ServerPricingBrand, ServerPricingCpuMap,
    ServerPricingFieldNote, ServerPricingFrame, ServerPricingParam, ServerPricingPart,
    ServerPricingTemplate,
)
from app.server_pricing.engine import (
    BRAND_NEUTRAL_CLASSES, BRAND_NEUTRAL_GENERATIONS, DEDICATED_MODEL_PREFIXES,
    MANUAL_PRICING, NO_CPU_KEY, NO_CPU_SOCKET, NOT_APPLICABLE_CLASSES, OFFICIAL_NATURE,
    OUT_OF_SCOPE, OUT_OF_SCOPE_CLASS,
    PENDING_MODEL, PRICE_NATURE_CONV, QTY_RULE_DATA, QTY_RULE_MEM, QTY_RULE_RAID, QTY_RULES, TIER_CODE, TIER_FALLBACK,
    TIER_ORDER, LAYER_MODEL, BUCKET_CLASSES, CPU_CLASSES, PricingContext,
)
from app.server_pricing.configuration import cpu_override_columns
from app.server_pricing.importer import (
    ADJUST_SHEET, DEFAULT_PARAMS, DEVICE_COLUMNS, GEN_BASIS_COLUMN, MANUAL_DEVICE_COLUMNS,
)

BY_SPEC = "按规格"
TPL = "标准配置模板"
BOM = "标准配置BOM"
CPU = "CPU对照"
PART = "部件库"

INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
CALC_FILL = PatternFill("solid", fgColor="D9E1F2")
TITLE_FONT = Font(bold=True, size=13)
BOLD = Font(bold=True)
INPUT_FONT = Font(color="B8860B")
WRAP = Alignment(wrap_text=True, vertical="top")

# Excel 名称不能与单元格地址冲突（如 R5、AB12）
_CELL_REF = re.compile(r"^[A-Z]{1,3}\d+$", re.I)


def _formula(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    s = text.strip()
    return s if s.startswith("=") else "=" + s


def _header(ws, row: int, headers: List[str], inputs: Iterable[str] = (), widths=None):
    inputs = set(inputs)
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(row, c, h)
        cell.font = BOLD
        cell.fill = INPUT_FILL if h in inputs else CALC_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for c, w in enumerate(widths or [], start=1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = ws.cell(row + 1, 1)


def _define(wb, name: str, sheet: str, col: str, row: int, used: set) -> None:
    key = name.upper()
    if key in used or _CELL_REF.match(name):
        return
    used.add(key)
    wb.defined_names[name] = DefinedName(name, attr_text=f"'{sheet}'!${col}${row}")


def export_workbook(db: Session) -> bytes:
    wb = Workbook()
    names: set = set()
    _sheet_readme(wb.active)
    _sheet_params(wb, db, names)
    _sheet_parts(wb, db, names)
    _sheet_cpu(wb, db)
    _sheet_templates(wb, db)
    _sheet_bom(wb, db)
    _sheet_frames(wb, db)
    _sheet_field_notes(wb, db)
    _sheet_brands(wb, db)
    ctx = _context(db)
    _sheet_devices(wb, db, ctx)
    _sheet_adjustments(wb, db, ctx)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _sheet_readme(ws):
    ws.title = "说明"
    lines = [
        ("DC 基础数据 · 主机设备整机定价模型（系统导出）", TITLE_FONT),
        (f"导出时间：{datetime.now():%Y-%m-%d %H:%M}。以系统为准，本文件可修改后在后台「导入工作簿」回传。", None),
        ("", None),
        ("计价口径（《整机定价模型产品方案》v0.5）", BOLD),
        ("1. 修正后整机价按标准配置计价：内存、硬盘取模板标准条数/块数（D-031）；模板数量口径为「按规格」时，"
         "内存 = 本机内存槽数 ÷ 2，硬盘 = max(2, 本机硬盘位 ÷ 4)，硬盘位 ≥ 8 计 RAID 卡。", None),
        ("2. 满配参考价单列（设备库 BC 列），按内存槽数、最大硬盘位等比放大，只作上限参考；槽位少于模板标准时取标准金额，不缩小。", None),
        ("3. 品牌系数只乘国内价 CPU 和底座；官网价 CPU（BM 列为「是」）、内存、硬盘、RAID、GPU 与其他部件（BR 列，如机箱部件）"
         "按统一价计入（D-033、D-052、D-064）。", None),
        ("4. 价格口径统一为含 13% 增值税的成交价（D-041）：部件库 G 列是原始报价，按 L 列报价性质乘推算规则里的"
         " CONV_* 换算系数，得到 M 列计价单价，所有公式引用 M 列。换算系数待校准，目前为 1。", None),
        ("5. 档次合并为入门 / 标准 / 高配（D-042）。高配暂无专属 CPU 规则，沿用标准档 CPU。同一插座类、同一代际下，"
         "高档 CPU 计价单价不低于低档（CPU对照 I 列，倒挂时取低档价）。P 列设备档次只作历史参考。", None),
        ("6. 算不出模型价的型号（机框/刀箱、小型机、专用加速设备、工控机、未归模板、缺CPU键）修正后整机价留空，BJ 列标「需人工定价」，"
         "不再沿用原整机价（D-035、D-045）。", None),
        ("7. BK 列整机参考价按百元取整，BL 列为可信等级（D-046）。校准达标前（推算规则 CALIBRATED=0）一律最高标 C 级（D-043）。", None),
        ("8. 日期口径含「推算」的型号，生命周期显示「待核（日期推算）」，推算状态见 BF 列，仅供参考（D-036）。", None),
        ("9. 原整机价只作参考：修正价/原价 > DEV_HIGH 标「偏高」，< DEV_LOW 标「偏低」（BE 列），阈值在推算规则末尾。", None),
        ("", None),
        ("使用方法", BOLD),
        ("· 黄色表头列是输入，可改；蓝色表头列是公式，自动计算。", None),
        ("· 推算规则 B 列、部件库 M 列定义了 Excel 名称，公式里直接引用名称（如 B_2U、P_MEM32）。", None),
        ("· 设备库 BG–BI 列为图片地址、指定 CPU PN、指定 CPU 数量，回传导入时以本文件为准（CPU 两列对应型号层 CPU 调整）。", None),
        ("", None),
        ("配置类型与型号配置（阶段 5，D-040）", BOLD),
        ("10. 配置类型 = 模板 × 代际 × 档次（设备库 BQ 列），由标准配置模板、BOM 与 CPU对照组合而成，改模板或 CPU 对照即联动。", None),
        (f"11. 型号默认配置 = 配置类型 + 「{ADJUST_SHEET}」表的型号层调整（改数量 / 替换 / 新增 / 移除，必须写明原因）。"
         "金额差按部件库计价单价计算，不乘品牌系数，汇总到设备库 BO（标准配置）、BP（满配）列；"
         "CPU 调整仍在设备库 BH / BI 列，参与品牌系数。标准数量、满配数量、状态由系统按本机规格写入，改动部件或数量后重新导出可刷新。", None),
    ]
    for r, (text, font) in enumerate(lines, start=1):
        cell = ws.cell(r, 1, text)
        if font:
            cell.font = font
    ws.column_dimensions["A"].width = 120


def _sheet_params(wb, db: Session, names: set):
    ws = wb.create_sheet("推算规则")
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 90
    rows = db.query(ServerPricingParam).order_by(ServerPricingParam.sort_order, ServerPricingParam.id).all()
    present = {(p.name or "").upper() for p in rows}
    r = 0
    for p in rows:
        r += 1
        if p.is_section:
            ws.cell(r, 1, p.label).font = BOLD
            continue
        ws.cell(r, 1, p.label)
        cell = ws.cell(r, 2, _formula(p.formula) if p.formula else p.value)
        cell.font = INPUT_FONT
        ws.cell(r, 3, p.note).alignment = WRAP
        if p.name:
            _define(wb, p.name, "推算规则", "B", r, names)
    section = None
    for sec, name, label, value, note in DEFAULT_PARAMS:
        if name in present:
            continue
        if sec != section:
            r += 1
            ws.cell(r, 1, sec).font = BOLD
            section = sec
        r += 1
        ws.cell(r, 1, label)
        ws.cell(r, 2, value).font = INPUT_FONT
        ws.cell(r, 3, note)
        _define(wb, name, "推算规则", "B", r, names)
    ws.freeze_panes = "A4"


def _sheet_parts(wb, db: Session, names: set):
    ws = wb.create_sheet(PART)
    headers = ["PN", "部件类", "部件子类", "维保剔除标记", "部件描述", "关键参数", "新品单价(元)", "价格类型",
               "价格来源", "价格基准日期", "备注", "报价性质", "计价单价(元)",
               "备件单价(元)", "备件性质", "备件来源", "备件基准日期"]
    _header(ws, 1, headers, inputs=headers[:12] + headers[13:],
            widths=[18, 10, 14, 10, 40, 18, 14, 12, 30, 12, 40, 10, 14, 14, 12, 30, 12])
    conv = "1"
    for nature, name in reversed(list(PRICE_NATURE_CONV.items())):
        conv = f'IF(L{{r}}="{nature}",{name},{conv})'
    rows = db.query(ServerPricingPart).order_by(ServerPricingPart.sort_order, ServerPricingPart.id).all()
    for r, p in enumerate(rows, start=2):
        vals = [p.pn, p.part_class, p.part_subclass, p.exclusion_flag, p.description, p.key_param,
                _formula(p.price_formula) if p.price_formula else p.price_value, p.price_type,
                p.price_source, p.price_date, p.remark, p.price_nature]
        for c, v in enumerate(vals, start=1):
            ws.cell(r, c, v)
        ws[f"M{r}"] = f'=IF(G{r}="","",G{r}*{conv.format(r=r)})'
        spare = _formula(p.spare_formula) if p.spare_formula else p.spare_value
        for c, v in enumerate([spare, p.spare_nature, p.spare_source, p.spare_date], start=14):
            ws.cell(r, c, v)
        if p.alias:
            _define(wb, p.alias, PART, "M", r, names)


def _sheet_cpu(wb, db: Session):
    ws = wb.create_sheet(CPU)
    _header(ws, 1, ["键", "插座类", "代际", "档次", "PN", "数量", "档次序", "部件单价(元)", "计价单价(元)"],
            inputs=["插座类", "代际", "档次", "PN", "数量"], widths=[24, 10, 10, 8, 20, 8, 8, 12, 12])
    rank = "0"
    for i, tier in reversed(list(enumerate(TIER_ORDER, start=1))):
        rank = f'IF(D{{r}}="{tier}",{i},{rank})'
    rows = db.query(ServerPricingCpuMap).order_by(ServerPricingCpuMap.sort_order, ServerPricingCpuMap.id).all()
    for r, c in enumerate(rows, start=2):
        ws.cell(r, 1, f'=B{r}&"|"&C{r}&"|"&D{r}')
        for col, v in enumerate([c.socket, c.generation, c.tier, c.pn, c.qty], start=2):
            ws.cell(r, col, v)
        ws[f"G{r}"] = "=" + rank.format(r=r)
        m = f"MATCH(E{r},{PART}!$A:$A,0)"
        ws[f"H{r}"] = f'=IFERROR(IF(INDEX({PART}!$M:$M,{m})="","",INDEX({PART}!$M:$M,{m})),"")'
        ws[f"I{r}"] = (f'=IF(H{r}="","",IF(G{r}=0,H{r},'
                       f'_xlfn.MAXIFS($H:$H,$B:$B,B{r},$C:$C,C{r},$G:$G,"<="&G{r},$G:$G,">0")))')


def _sheet_templates(wb, db: Session):
    ws = wb.create_sheet(TPL)
    headers = ["模板ID", "形态", "插座类", "基准代际", "证据口径", "直接引用型号", "计价单位",
               "标准配置（CPU 见 CPU对照）", "底座(元)", "内存(元)", "硬盘(元)", "RAID(元)", "GPU(元)",
               "其中SSD(元)", "说明", "标准内存条数", "标准硬盘块数",
               "数量口径", "内存单价(按槽)", "固定盘块数", "固定盘金额(元)", "数据盘单价(元)", "RAID(按盘位)(元)",
               "其他部件(元)"]
    _header(ws, 1, headers, inputs=headers[:9] + ["说明"],
            widths=[22, 14, 10, 10, 10, 30, 8, 40, 14, 12, 12, 10, 10, 10, 40, 10, 10, 10, 12, 10, 12, 12, 12, 12])
    ws.freeze_panes = "B2"
    rows = db.query(ServerPricingTemplate).order_by(ServerPricingTemplate.sort_order,
                                                     ServerPricingTemplate.id).all()
    for r, t in enumerate(rows, start=2):
        vals = [t.template_id, t.form, t.socket, t.base_generation, t.evidence, t.direct_models, t.unit,
                t.standard_config, _formula(t.base_formula) if t.base_formula else t.base_value]
        for c, v in enumerate(vals, start=1):
            ws.cell(r, c, v)
        for col, src in zip("JKLMN", "JKLMN"):
            ws[f"{col}{r}"] = f"=SUMIFS({BOM}!${src}:${src},{BOM}!$A:$A,$A{r})"
        ws.cell(r, 15, t.note)
        ws[f"P{r}"] = f'=SUMIFS({BOM}!$C:$C,{BOM}!$A:$A,$A{r},{BOM}!$D:$D,"内存")'
        ws[f"Q{r}"] = f'=SUMIFS({BOM}!$C:$C,{BOM}!$A:$A,$A{r},{BOM}!$D:$D,"硬盘")'
        rule_rows = "+".join(f'COUNTIFS({BOM}!$A:$A,$A{r},{BOM}!$O:$O,"{q}")' for q in QTY_RULES)
        ws[f"R{r}"] = f'=IF({rule_rows}>0,"{BY_SPEC}","固定")'
        ws[f"S{r}"] = f'=SUMIFS({BOM}!$H:$H,{BOM}!$A:$A,$A{r},{BOM}!$O:$O,"{QTY_RULE_MEM}")'
        ws[f"T{r}"] = f'=Q{r}-SUMIFS({BOM}!$C:$C,{BOM}!$A:$A,$A{r},{BOM}!$O:$O,"{QTY_RULE_DATA}")'
        ws[f"U{r}"] = f'=K{r}-SUMIFS({BOM}!$I:$I,{BOM}!$A:$A,$A{r},{BOM}!$O:$O,"{QTY_RULE_DATA}")'
        ws[f"V{r}"] = f'=SUMIFS({BOM}!$H:$H,{BOM}!$A:$A,$A{r},{BOM}!$O:$O,"{QTY_RULE_DATA}")'
        ws[f"W{r}"] = f'=SUMIFS({BOM}!$I:$I,{BOM}!$A:$A,$A{r},{BOM}!$O:$O,"{QTY_RULE_RAID}")'
        ws[f"X{r}"] = f"=SUMIFS({BOM}!$P:$P,{BOM}!$A:$A,$A{r})"


def _sheet_bom(wb, db: Session):
    ws = wb.create_sheet(BOM)
    headers = ["模板ID", "PN", "数量", "部件类", "部件子类", "部件描述", "剔除标记", "单价(元)", "小计(元)",
               "计入内存", "计入硬盘", "计入RAID", "计入GPU", "计入SSD", "数量规则", "计入其他"]
    _header(ws, 1, headers, inputs=headers[:3] + ["数量规则"],
            widths=[22, 18, 8, 10, 14, 40, 8, 12, 12, 10, 10, 10, 10, 10, 12, 10])
    bucket = ",".join(f'D{{r}}="{c}"' for c in sorted(BUCKET_CLASSES))
    rows = db.query(ServerPricingBom).order_by(ServerPricingBom.sort_order, ServerPricingBom.id).all()
    for r, b in enumerate(rows, start=2):
        ws.cell(r, 1, b.template_id)
        ws.cell(r, 2, b.pn)
        ws.cell(r, 3, b.qty)
        ws.cell(r, 15, b.qty_rule)
        m = f"MATCH($B{r},{PART}!$A:$A,0)"
        for col, src in zip("DEFG", "BCED"):
            ws[f"{col}{r}"] = f'=IFERROR(IF(INDEX({PART}!${src}:${src},{m})="","",INDEX({PART}!${src}:${src},{m})),"")'
        ws[f"H{r}"] = f'=IFERROR(IF(INDEX({PART}!$M:$M,{m})="","",INDEX({PART}!$M:$M,{m})),"")'
        ws[f"I{r}"] = f'=IF(OR(C{r}="",H{r}=""),0,C{r}*H{r})'
        ws[f"J{r}"] = f'=IF(D{r}="内存",I{r},0)'
        ws[f"K{r}"] = f'=IF(D{r}="硬盘",I{r},0)'
        ws[f"L{r}"] = f'=IF(D{r}="RAID/HBA",I{r},0)'
        ws[f"M{r}"] = f'=IF(G{r}="GPU",I{r},0)'
        ws[f"N{r}"] = f'=IF(G{r}="SSD",I{r},0)'
        ws[f"P{r}"] = f'=IF(OR({bucket.format(r=r)},G{r}="GPU"),0,I{r})'


def _sheet_frames(wb, db: Session):
    ws = wb.create_sheet("整框加总")
    ws.cell(1, 1, "整框加总").font = TITLE_FONT
    ws.cell(2, 1, "整框锚价 = 节点数 × 节点锚价 + 机框。节点锚价 = 节点模板的底座 + CPU + 内存 + 硬盘 + RAID + GPU（标准配置）。"
                  "机框只含中板、整框电源、风扇和管理模块。节点数和机框价是输入；机框价为空或 0 时整框锚价留空。")
    headers = ["整框ID", "节点模板", "档次", "代际组", "节点数", "机框(元)", "节点CPU(元)", "节点内存(元)",
               "节点硬盘(元)", "节点RAID(元)", "节点GPU(元)", "节点底座(元)", "节点锚价(元)", "整框锚价(元)", "说明"]
    _header(ws, 4, headers, inputs=headers[:6] + ["说明"],
            widths=[20, 22, 8, 10, 8, 14, 12, 12, 12, 12, 12, 12, 12, 14, 50])
    rows = db.query(ServerPricingFrame).order_by(ServerPricingFrame.sort_order, ServerPricingFrame.id).all()
    for r, f in enumerate(rows, start=5):
        vals = [f.frame_id, f.node_template, f.tier, f.generation, f.node_count,
                _formula(f.frame_price_formula) if f.frame_price_formula else f.frame_price_value]
        for c, v in enumerate(vals, start=1):
            ws.cell(r, c, v)
        tm = f"MATCH($B{r},{TPL}!$A:$A,0)"
        key = f'INDEX({TPL}!$C:$C,{tm})&"|"&$D{r}&"|"&$C{r}'
        cm = f"MATCH({key},{CPU}!$A:$A,0)"
        ws[f"G{r}"] = f'=IFERROR(INDEX({CPU}!$F:$F,{cm})*INDEX({CPU}!$I:$I,{cm}),"")'
        for col, src in zip("HIJKL", "JKLMI"):
            ws[f"{col}{r}"] = f'=IFERROR(INDEX({TPL}!${src}:${src},{tm}),"")'
        ws[f"M{r}"] = f'=IF(G{r}="","",G{r}+N(H{r})+N(I{r})+N(J{r})+N(K{r})+N(L{r}))'
        ws[f"N{r}"] = f'=IF(AND(N(E{r})>0,N(F{r})>0,M{r}<>""),E{r}*M{r}+F{r},"")'
        ws.cell(r, 15, f.note)


def _sheet_field_notes(wb, db: Session):
    ws = wb.create_sheet("字段说明")
    ws.cell(1, 1, "设备主数据字段（三方维保）").font = TITLE_FONT
    headers = ["字段", "放在哪", "取值", "为什么要"]
    _header(ws, 4, headers, inputs=headers, widths=[20, 24, 40, 60])
    rows = db.query(ServerPricingFieldNote).order_by(ServerPricingFieldNote.sort_order,
                                                      ServerPricingFieldNote.id).all()
    for r, n in enumerate(rows, start=5):
        for c, v in enumerate([n.field, n.location, n.value_range, n.reason], start=1):
            ws.cell(r, c, v).alignment = WRAP


def _sheet_brands(wb, db: Session):
    ws = wb.create_sheet("品牌系数")
    headers = ["厂商", "系数", "可比组数", "说明"]
    _header(ws, 1, headers, inputs=headers, widths=[28, 10, 10, 60])
    rows = db.query(ServerPricingBrand).order_by(ServerPricingBrand.sort_order, ServerPricingBrand.id).all()
    for r, b in enumerate(rows, start=2):
        for c, v in enumerate([b.manufacturer, b.coefficient, b.comparable_groups, b.note], start=1):
            ws.cell(r, c, v)


def _context(db: Session) -> PricingContext:
    return PricingContext(
        params=db.query(ServerPricingParam).order_by(ServerPricingParam.sort_order).all(),
        parts=db.query(ServerPricingPart).order_by(ServerPricingPart.sort_order).all(),
        cpu_maps=db.query(ServerPricingCpuMap).order_by(ServerPricingCpuMap.sort_order).all(),
        templates=db.query(ServerPricingTemplate).order_by(ServerPricingTemplate.sort_order).all(),
        boms=db.query(ServerPricingBom).order_by(ServerPricingBom.sort_order).all(),
        brands=db.query(ServerPricingBrand).order_by(ServerPricingBrand.sort_order).all(),
        adjustments=db.query(ServerDeviceAdjustment).order_by(ServerDeviceAdjustment.id).all(),
    )


DEVICE_HEADERS = {
    "A": "序号", "B": "标准ID", "C": "厂商", "D": "设备系列", "E": "设备型号", "F": "别名", "G": "业务场景",
    "H": "设备一级分类", "I": "设备二级分类", "J": "设备三级分类", "K": "机型类别", "L": "模板ID", "M": "档次",
    "N": "代际组", "O": "机架高度(U)", "P": "设备档次", "Q": "原整机价格(元)", "R": "CPU或模块PN", "S": "数量",
    "T": "单价(元)", "U": "CPU/模块小计(元)", "V": "内存(元)", "W": "硬盘(元)", "X": "RAID(元)", "Y": "GPU(元)",
    "Z": "底座(元)", "AA": "部件合计(元)", "AB": "品牌系数", "AC": "修正后整机价格(元)", "AD": "修正/原价",
    "AE": "价格口径", "AF": "核实状态", "AG": "修正说明", "AH": "原始行号", "AI": "原备注", "AJ": "销售范围",
    "AK": "同平台型号", "AL": "机器类型", "AM": "发布日期", "AN": "日期口径", "AO": "停产日期", "AP": "停保日期",
    "AQ": "是否停产", "AR": "生命周期状态", "AS": "是否支持三方维保", "AT": "三方维保说明", "AU": "CPU插槽数",
    "AV": "内存槽数", "AW": "最大硬盘位数", "AX": "CPU功耗上限(W)", "AY": "依据链接", "AZ": "官方产品定义",
    "BA": "满配内存(元)", "BB": "满配硬盘(元)", "BC": "满配参考价(元)", "BD": "计价适用范围", "BE": "价格偏差",
    "BF": "推算生命周期（参考）",
    **{col: header for col, (header, _) in MANUAL_DEVICE_COLUMNS.items()},
    "BJ": "计价状态", "BK": "整机参考价(元，百元取整)", "BL": "可信等级", "BM": "CPU官网价",
    GEN_BASIS_COLUMN[0]: GEN_BASIS_COLUMN[1],
    "BO": "型号调整(元)", "BP": "满配型号调整(元)", "BQ": "配置类型ID", "BR": "其他部件(元)",
}
DEVICE_WIDTHS = {"B": 14, "C": 20, "D": 16, "E": 26, "F": 24, "K": 14, "L": 20, "R": 18, "AC": 14, "AE": 22,
                 "AG": 30, "AR": 16, "AZ": 40, "BC": 14, "BD": 12, "BE": 10, "BF": 14, "BG": 30, "BH": 16,
                 "BJ": 12, "BK": 16, "BL": 8, "BO": 12, "BP": 12, "BQ": 26}


def _device_formulas(r: int) -> dict:
    tm = f"MATCH($L{r},{TPL}!$A:$A,0)"
    socket_gen = f'INDEX({TPL}!$C:$C,{tm})&"|"&$N{r}&"|"&'
    fallback = f'$M{r}'
    for tier, to in TIER_FALLBACK.items():
        fallback = f'IF($M{r}="{tier}","{to}",{fallback})'
    cm = (f'IF(INDEX({TPL}!$C:$C,{tm})="{NO_CPU_SOCKET}",MATCH("{NO_CPU_KEY}",{CPU}!$A:$A,0),'
          f"IFERROR(MATCH({socket_gen}$M{r},{CPU}!$A:$A,0),MATCH({socket_gen}{fallback},{CPU}!$A:$A,0)))")
    std_tiers = ",".join(f'$M{r}="{t}"' for t in ["标准", *[k for k, v in TIER_FALLBACK.items() if v == "标准"]])
    manual = lambda reason: f'"{MANUAL_PRICING}（{reason}）"'
    na = f'$BD{r}="不适用本模型"'
    skip = f'OR($L{r}="",{na})'
    neutral = ",".join(
        [f'$N{r}="{g}"' for g in sorted(BRAND_NEUTRAL_GENERATIONS)]
        + [f'TRIM($K{r})="{c}"' for c in sorted(BRAND_NEUTRAL_CLASSES)]
    )
    dedicated_tpl = ",".join(f'LEFT($L{r},{len(p)})="{p}"' for p in DEDICATED_MODEL_PREFIXES)
    status = (f'IF(AND($AP{r}<>"",$AP{r}<=TODAY()),"已停保",'
              f'IF(AND($AO{r}<>"",$AO{r}<=TODAY()),"停产仍在保","在售"))')
    inferred = f'ISNUMBER(SEARCH("推算",$AN{r}))'

    def tpl_col(src):
        return f'=IF({skip},"",IFERROR(INDEX({TPL}!${src}:${src},{tm}),""))'

    def alias_hit(start):
        piece = f'TRIM(MID(SUBSTITUTE($F{r}&"；","；",REPT(" ",99)),{start},99))'
        return f'AND({piece}<>"",ISNUMBER(SEARCH("|"&{piece}&"|",INDEX({TPL}!$F:$F,{tm}))))'

    direct = (f'AND(OR({std_tiers}),$N{r}=INDEX({TPL}!$D:$D,{tm}),'
              f'OR(ISNUMBER(SEARCH("|"&$E{r}&"|",INDEX({TPL}!$F:$F,{tm}))),'
              + ",".join(alias_hit(s) for s in (1, 100, 199, 298)) + "))")
    evidence = f'IF(INDEX({TPL}!$E:$E,{tm})="","标准配置",INDEX({TPL}!$E:$E,{tm}))'
    tpl = lambda col: f"INDEX({TPL}!${col}:${col},{tm})"
    by_spec = lambda slots: f'AND({tpl("R")}="{BY_SPEC}",ISNUMBER(${slots}{r}))'
    full_scale = (lambda amt, slots, std, spec_full:
                  f'=IF({amt}{r}="","",IF({by_spec(slots)},MAX({amt}{r},ROUND({spec_full},0)),'
                  f'IF(OR(NOT(ISNUMBER(${slots}{r})),N({tpl(std)})=0),'
                  f'{amt}{r},MAX({amt}{r},ROUND(${slots}{r}*{amt}{r}/{tpl(std)},0)))))')
    # 按规格计量的模板：内存 = 槽数÷2 向上取整 × 单价；硬盘 = 固定盘 + (max(2, 盘位÷4) − 固定盘数) × 数据盘单价
    spec_memory = f'ROUNDUP($AV{r}/2,0)*{tpl("S")}'
    spec_disk = f'{tpl("U")}+MAX(0,MAX(2,INT($AW{r}/4))-{tpl("T")})*{tpl("V")}'
    spec_raid = f'{tpl("L")}-{tpl("W")}+IF($AW{r}>=8,{tpl("W")},0)'

    domestic = f'IF($BM{r}="是",0,U{r})'
    official = f'IF($BM{r}="是",U{r},0)'

    tier_code = f'IF($M{r}="","无档次",$M{r})'
    for tier, code in reversed(list(TIER_CODE.items())):
        tier_code = f'IF($M{r}="{tier}","{code}",{tier_code})'

    def spec_col(slots, spec_expr, src):
        return f'=IF({skip},"",IFERROR(IF({by_spec(slots)},{spec_expr},{tpl(src)}),""))'
    return {
        "R": f'=IF({skip},"",IF($BH{r}<>"",$BH{r},IFERROR(INDEX({CPU}!$E:$E,{cm}),"缺CPU键")))',
        "S": (f'=IF(OR(R{r}="",R{r}="缺CPU键"),"",IF($BI{r}<>"",$BI{r},IF($BH{r}<>"",'
              f'IFERROR(INDEX({CPU}!$F:$F,{cm}),IF($AU{r}="","",$AU{r})),IFERROR(INDEX({CPU}!$F:$F,{cm}),""))))'),
        "T": (f'=IF(OR(R{r}="",R{r}="缺CPU键"),"",IF($BH{r}<>"",'
              f'IFERROR(IF(INDEX({PART}!$M:$M,MATCH(R{r},{PART}!$A:$A,0))="","",'
              f'INDEX({PART}!$M:$M,MATCH(R{r},{PART}!$A:$A,0))),""),'
              f'IFERROR(IF(INDEX({CPU}!$I:$I,{cm})="","",INDEX({CPU}!$I:$I,{cm})),"")))'),
        "U": f'=IF(OR(S{r}="",T{r}=""),"",S{r}*T{r})',
        "V": spec_col("AV", spec_memory, "J"), "W": spec_col("AW", spec_disk, "K"),
        "X": spec_col("AW", spec_raid, "L"), "Y": tpl_col("M"), "Z": tpl_col("I"), "BR": tpl_col("X"),
        "AA": (f'=IF(OR({skip},U{r}="",ISERROR({tm})),"",'
               f'U{r}+N(V{r})+N(W{r})+N(X{r})+N(Y{r})+N(Z{r})+N(BR{r}))'),
        "AB": (f'=IF({skip},"",IF(OR({neutral}),1,'
               f'IFERROR(1/(1/VLOOKUP($C{r},品牌系数!$A:$B,2,FALSE)),1)))'),
        "AC": (f'=IF(AA{r}="","",ROUND(({domestic}+N(Z{r}))*AB{r}+{official}'
               f'+N(V{r})+N(W{r})+N(X{r})+N(Y{r})+N(BR{r})+N(BO{r}),0))'),
        "AD": f'=IF(OR($Q{r}="",$Q{r}=0,AC{r}=""),"",AC{r}/$Q{r})',
        "AE": (f'=IF({na},IF(TRIM($K{r})="{OUT_OF_SCOPE_CLASS}",{manual(OUT_OF_SCOPE)},{manual(PENDING_MODEL)}),IF($L{r}="",{manual("未归模板")},'
               f'IF(AA{r}="",IF(R{r}="缺CPU键",{manual("缺CPU键")},{manual("部件缺价")}),'
               f'IF({direct},{evidence},"标准配置"))))'),
        "AQ": f'=IF(OR($AO{r}="",{inferred}),"",IF($AO{r}<=TODAY(),"是","否"))',
        "AR": f'=IF(AND($AO{r}="",$AP{r}=""),"",IF({inferred},"待核（日期推算）",{status}))',
        "BA": full_scale("V", "AV", "P", f'$AV{r}*{tpl("S")}'),
        "BB": full_scale("W", "AW", "Q", f'{tpl("U")}+MAX(0,$AW{r}-{tpl("T")})*{tpl("V")}'),
        "BC": (f'=IF(AA{r}="","",MAX(AC{r},ROUND(({domestic}+N(Z{r}))*AB{r}+{official}'
               f'+N(X{r})+N(Y{r})+N(BR{r})+N(BA{r})+N(BB{r})+N(BP{r}),0)))'),
        "BO": f"=SUMIFS('{ADJUST_SHEET}'!$N:$N,'{ADJUST_SHEET}'!$A:$A,$B{r})",
        "BP": f"=SUMIFS('{ADJUST_SHEET}'!$O:$O,'{ADJUST_SHEET}'!$A:$A,$B{r})",
        "BQ": (f'=IF({skip},"","CFG-"&IF(LEFT($L{r},2)="T-",MID($L{r},3,99),$L{r})&"-"&IF($N{r}="","无代际",$N{r})'
               f'&"-"&{tier_code})'),
        "BD": (
            f'=IF(OR(TRIM($K{r})="{OUT_OF_SCOPE_CLASS}",AND(OR('
            + ",".join(f'TRIM($K{r})="{c}"' for c in sorted(NOT_APPLICABLE_CLASSES))
            + f'),NOT(OR({dedicated_tpl})))),"不适用本模型","适用")'
        ),
        "BE": (f'=IF(AA{r}="","",IF(AD{r}="","无原价参考",IF(AD{r}>DEV_HIGH,"偏高",'
               f'IF(AD{r}<DEV_LOW,"偏低","正常"))))'),
        "BF": f'=IF(AND({inferred},OR($AO{r}<>"",$AP{r}<>"")),{status},"")',
        "BJ": f'=IF(AC{r}="","{MANUAL_PRICING}","已计价")',
        "BK": f'=IF(AC{r}="","",ROUND(AC{r},-2))',
        "BL": f'=IF(AC{r}="","",IF(AND(CALIBRATED=1,{direct}),"B","C"))',
        "BM": (f'=IF(OR(R{r}="",R{r}="缺CPU键"),"",IF(IFERROR(INDEX({PART}!$L:$L,'
               f'MATCH(R{r},{PART}!$A:$A,0)),"")="{OFFICIAL_NATURE}","是","否"))'),
    }


def _sheet_devices(wb, db: Session, ctx: PricingContext):
    ws = wb.create_sheet("设备库")
    letters = list(DEVICE_HEADERS)
    inputs = ([DEVICE_HEADERS[c] for c in DEVICE_COLUMNS] + [h for h, _ in MANUAL_DEVICE_COLUMNS.values()]
              + [GEN_BASIS_COLUMN[1]])
    _header(ws, 1, [DEVICE_HEADERS[c] for c in letters], inputs=inputs)
    for col, w in DEVICE_WIDTHS.items():
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "F2"
    manual = {col: fld for col, (_, fld) in MANUAL_DEVICE_COLUMNS.items()}
    devices = (
        db.query(ServerDevice)
        .filter(ServerDevice.is_archived.is_(False))
        .order_by(ServerDevice.seq_no, ServerDevice.id)
        .all()
    )
    cpu_cols = cpu_override_columns(ctx, ctx.adjustments)
    for r, d in enumerate(devices, start=2):
        cpu_pn, cpu_qty = cpu_cols.get(d.standard_id, (None, None))
        for col, fld in {**DEVICE_COLUMNS, **manual, GEN_BASIS_COLUMN[0]: GEN_BASIS_COLUMN[2]}.items():
            v: Any = cpu_pn if fld == "cpu_pn_override" else cpu_qty if fld == "cpu_qty_override" \
                else getattr(d, fld)
            cell = ws[f"{col}{r}"]
            cell.value = v
            if fld in ("eos_date", "eosl_date") and v is not None:
                cell.number_format = "yyyy-mm-dd"
        for col, f in _device_formulas(r).items():
            ws[f"{col}{r}"] = f
        ws[f"AD{r}"].number_format = "0.0%"
        ws[f"AB{r}"].number_format = "0.00"
    ws.auto_filter.ref = f"A1:{letters[-1]}{max(len(devices) + 1, 2)}"


def _sheet_adjustments(wb, db: Session, ctx: PricingContext):
    """型号层调整（CPU 调整在设备库 BH / BI 列，不在本表）。"""
    ws = wb.create_sheet(ADJUST_SHEET)
    headers = ["标准ID", "调整类型", "PN", "新PN", "数量", "原因", "操作人", "标准数量", "满配数量", "状态",
               "部件类", "单价(元)", "新单价(元)", "金额差(元)", "满配金额差(元)"]
    _header(ws, 1, headers, inputs=headers[:7], widths=[14, 10, 18, 18, 8, 40, 10, 10, 10, 24, 10, 12, 12, 12, 12])
    devices = {d.standard_id: d for d in db.query(ServerDevice).all() if d.standard_id}
    r = 1
    for sid, adjs in ctx._adjust.items():
        d = devices.get(sid)
        items = {}
        if d is not None:
            for i in ctx.compute_device(d)["adjustments"]:
                if i["layer"] == LAYER_MODEL:
                    items[i["id"]] = i
        for a in adjs:
            pn = a.new_pn if a.action == "替换" else a.pn
            if getattr(ctx._parts.get(pn or ""), "part_class", None) in CPU_CLASSES:
                continue
            r += 1
            item = items.get(a.id)
            status = "失效：设备不存在或不适用本模型" if item is None else (f"失效：{item['error']}" if item["error"] else "有效")
            vals = [sid, a.action, a.pn, a.new_pn, a.qty, a.reason, a.operator,
                    item["std_qty"] if item else None, item["full_qty"] if item else None, status]
            for c, v in enumerate(vals, start=1):
                ws.cell(r, c, v)
            price = lambda col: f'IFERROR(N(INDEX({PART}!$M:$M,MATCH({col}{r},{PART}!$A:$A,0))),0)'
            ws[f"K{r}"] = f'=IFERROR(INDEX({PART}!$B:$B,MATCH(IF(D{r}<>"",D{r},C{r}),{PART}!$A:$A,0)),"")'
            ws[f"L{r}"] = "=" + price("C")
            ws[f"M{r}"] = f'=IF(D{r}="","",{price("D")})'
            ws[f"N{r}"] = (f'=IF(J{r}<>"有效",0,IF(B{r}="改数量",(E{r}-H{r})*L{r},IF(B{r}="替换",H{r}*(M{r}-L{r}),'
                           f'IF(B{r}="新增",E{r}*L{r},IF(B{r}="移除",-H{r}*L{r},0)))))')
            ws[f"O{r}"] = (f'=IF(J{r}<>"有效",0,IF(B{r}="改数量",(MAX(E{r},I{r})-I{r})*L{r},IF(B{r}="替换",I{r}*(M{r}-L{r}),'
                           f'IF(B{r}="新增",E{r}*L{r},IF(B{r}="移除",-I{r}*L{r},0)))))')

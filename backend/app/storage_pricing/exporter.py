"""把存储定价模型导出为可联动的 Excel 工作簿。

推算规则定义 Excel 名称，部件库单价列写成公式；导出后可由 importer 回传。
"""
from __future__ import annotations

import io
import json
import re
from datetime import datetime
from typing import Iterable, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from sqlalchemy.orm import Session

from app.models.storage_pricing import StorageDevice, StoragePricingBrand, StoragePricingPart
from app.pricing_formula import PRICE_NATURE_CONV
from app.storage_pricing.engine import StoragePricingContext, load_storage_context

INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
CALC_FILL = PatternFill("solid", fgColor="D9E1F2")
TITLE_FONT = Font(bold=True, size=13)
BOLD = Font(bold=True)
INPUT_FONT = Font(color="B8860B")
WRAP = Alignment(wrap_text=True, vertical="top")

_CELL_REF = re.compile(r"^[A-Z]{1,3}\d+$", re.I)
LAYER_HEADERS = ("层级", "所属规格件", "品牌", "类别参数(JSON)")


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


def define_name(wb, name: str, sheet: str, col: str, row: int, used: set) -> None:
    key = name.upper()
    if key in used or _CELL_REF.match(name):
        return
    used.add(key)
    wb.defined_names[name] = DefinedName(name, attr_text=f"'{sheet}'!${col}${row}")


def build_workbook(ctx: StoragePricingContext, devices: Optional[List[StorageDevice]] = None) -> bytes:
    wb = Workbook()
    names: set = set()
    _sheet_readme(wb.active)
    _sheet_params(wb, ctx, names)
    _sheet_parts(wb, ctx)
    _sheet_brands(wb, ctx)
    _sheet_templates(wb, ctx)
    _sheet_bom(wb, ctx)
    _sheet_devices(wb, ctx, devices or [])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_workbook(db: Session) -> bytes:
    ctx = load_storage_context(db)
    devices = db.query(StorageDevice).order_by(StorageDevice.seq_no, StorageDevice.id).all()
    return build_workbook(ctx, devices)


def _sheet_readme(ws):
    ws.title = "说明"
    lines = [
        ("DC 基础数据 · 存储设备整机定价模型（系统导出）", TITLE_FONT),
        (f"导出时间：{datetime.now():%Y-%m-%d %H:%M}。以系统为准，本文件可修改后在后台「导入工作簿」回传。", None),
        ("", None),
        ("计价口径", BOLD),
        ("1. 标准配置参考价与满配参考价按模板 BOM 计价，金额列是公式，改黄色表头列即可联动。", None),
        ("2. 品牌系数只乘核心底座/框体（部件库「乘品牌系数」为「是」），硬盘、缓存、许可等通用件系数为 1。", None),
        ("3. 推算规则 B 列定义了 Excel 名称，公式里直接引用（如 P_STO_CACHE32）。", None),
        ("4. 价格口径换算系数 CONV_* 目前为 1；「行业基准 / 推算待校准」不换算。偏差阈值 DEV_HIGH / DEV_LOW 为 2.0 / 0.5。", None),
        ("5. 算不出模型价的型号，标准配置价与满配参考价留空，标「需人工定价」，不写 0 元。", None),
        ("", None),
        ("使用方法", BOLD),
        ("· 黄色表头列是输入，可改；蓝色表头列是公式，自动计算。", None),
        ("· 回传导入会按参数名、部件 PN 更新推算规则与部件库，不会清空存储设备库。", None),
    ]
    for r, (text, font) in enumerate(lines, start=1):
        cell = ws.cell(r, 1, text)
        if font:
            cell.font = font
    ws.column_dimensions["A"].width = 120


def _sheet_params(wb, ctx: StoragePricingContext, names: set):
    ws = wb.create_sheet("推算规则")
    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 90
    r = 0
    for p in ctx.param_rows:
        r += 1
        if getattr(p, "is_section", False):
            ws.cell(r, 1, p.label or p.section).font = BOLD
            continue
        ws.cell(r, 1, p.label)
        cell = ws.cell(r, 2, _formula(p.formula) if p.formula else p.value)
        cell.font = INPUT_FONT
        ws.cell(r, 3, p.note).alignment = WRAP
        if p.name:
            define_name(wb, p.name, "推算规则", "B", r, names)


def _sheet_parts(wb, ctx: StoragePricingContext):
    ws = wb.create_sheet("部件库")
    headers = ["部件PN", "部件类", "说明", "乘品牌系数", "新品单价(元)", "报价性质",
               "计价单价(元)", "来源说明", "备注"] + list(LAYER_HEADERS)
    _header(ws, 1, headers, inputs=["部件PN", "部件类", "说明", "乘品牌系数", "新品单价(元)", "报价性质", "来源说明", "备注",
                                    *LAYER_HEADERS],
            widths=[18, 12, 40, 12, 16, 14, 16, 36, 36, 10, 20, 12, 48])
    conv = "1"
    for nature, name in reversed(list(PRICE_NATURE_CONV.items())):
        conv = f'IF(F{{r}}="{nature}",{name},{conv})'
    rows = list(ctx.parts.values())
    rows.sort(key=lambda p: (p.sort_order or 0, p.id or 0))
    for r, pt in enumerate(rows, start=2):
        price = _formula(pt.price_formula) if pt.price_formula else pt.price_value
        vals = [pt.pn, pt.part_class, pt.description,
                "是" if pt.apply_brand_coef else "否", price, pt.price_nature]
        for c, v in enumerate(vals, start=1):
            ws.cell(r, c, v)
        ws[f"G{r}"] = f'=IF(E{r}="","",E{r}*{conv.format(r=r)})'
        ws.cell(r, 8, pt.price_source)
        ws.cell(r, 9, pt.remark)
        ws.cell(r, 10, pt.layer)
        ws.cell(r, 11, pt.spec_pn)
        ws.cell(r, 12, pt.brand)
        ws.cell(r, 13, json.dumps(pt.attrs, ensure_ascii=False) if pt.attrs else None)


def _sheet_brands(wb, ctx: StoragePricingContext):
    ws = wb.create_sheet("品牌系数")
    _header(ws, 1, ["厂商", "梯队", "底座品牌系数", "说明"],
            inputs=["厂商", "梯队", "底座品牌系数", "说明"], widths=[28, 16, 16, 50])
    rows = sorted(ctx.brands.values(), key=lambda b: (b.sort_order or 0, b.id or 0))
    for r, br in enumerate(rows, start=2):
        for c, v in enumerate([br.manufacturer, br.tier_label, br.coefficient, br.note], start=1):
            ws.cell(r, c, v)


def _sheet_templates(wb, ctx: StoragePricingContext):
    ws = wb.create_sheet("标准配置模板")
    headers = ["模板ID", "报价族", "模板名称", "标准配置说明", "标准配置锚价(元)", "满配参考锚价(元)", "计价说明"]
    _header(ws, 1, headers, inputs=["模板ID", "报价族", "模板名称", "标准配置说明"],
            widths=[14, 14, 22, 48, 18, 18, 20])
    rows = sorted(ctx.templates.values(), key=lambda t: (t.sort_order or 0, t.id or 0))
    for r, t in enumerate(rows, start=2):
        a = ctx.compute_template_anchor(t.template_id, 1.0)
        ws.cell(r, 1, t.template_id)
        ws.cell(r, 2, t.family)
        ws.cell(r, 3, t.name)
        ws.cell(r, 4, t.standard_config)
        # 金额列用公式引用本表计算结果不便跨 BOM 汇总，这里写入引擎值；算不出则留空并标注
        ws.cell(r, 5, a["standard_price"])
        ws.cell(r, 6, a["full_price"])
        ws.cell(r, 7, a.get("price_basis") or a.get("error") or "")


def _sheet_bom(wb, ctx: StoragePricingContext):
    ws = wb.create_sheet("标准配置BOM")
    headers = ["模板ID", "部件PN", "标准数量", "满配数量", "可随规格缩放",
               "计价单价(元)", "标准小计(元)", "满配小计(元)"]
    _header(ws, 1, headers, inputs=["模板ID", "部件PN", "标准数量", "满配数量", "可随规格缩放"],
            widths=[14, 18, 12, 12, 14, 16, 16, 16])
    r = 1
    for tid in sorted(ctx.boms, key=lambda k: k):
        for b in ctx.boms[tid]:
            r += 1
            unit, err = ctx._unit_price(b.pn)
            ws.cell(r, 1, tid)
            ws.cell(r, 2, b.pn)
            ws.cell(r, 3, b.qty)
            ws.cell(r, 4, b.full_qty if b.full_qty is not None else b.qty)
            ws.cell(r, 5, "是" if b.is_scalable else "否")
            if unit is None:
                ws.cell(r, 6, None)
                ws.cell(r, 7, None)
                ws.cell(r, 8, None)
            else:
                ws.cell(r, 6, unit)
                ws[f"G{r}"] = f'=IF(F{r}="","",C{r}*F{r})'
                ws[f"H{r}"] = f'=IF(F{r}="","",D{r}*F{r})'


def _sheet_devices(wb, ctx: StoragePricingContext, devices: List[StorageDevice]):
    ws = wb.create_sheet("存储设备清单")
    headers = ["标准ID", "厂商", "设备系列", "设备型号", "原三级分类", "新报价族", "模板ID",
               "标配控制器数", "官方最大控数", "品牌系数", "原整机价(元)",
               "标准配置参考价(元)", "满配参考价(元)", "标配/原价比值", "价格偏差", "计价说明", "状态"]
    _header(ws, 1, headers, inputs=["标准ID", "厂商", "设备系列", "设备型号", "原三级分类", "新报价族", "模板ID"],
            widths=[16, 22, 16, 22, 14, 14, 14, 12, 12, 10, 14, 18, 16, 12, 10, 14, 10])
    for r, d in enumerate(devices, start=2):
        c = ctx.compute_device(d)
        vals = [
            d.standard_id, d.manufacturer, d.series, d.model, d.category_3,
            c.get("storage_family"), c.get("template_id"), c.get("controller_qty"),
            c.get("max_controllers"), c.get("brand_coef"), c.get("original_price"),
            c.get("standard_price"), c.get("full_price"), c.get("price_ratio"),
            c.get("price_deviation"), c.get("price_basis") or "",
            "已归档" if d.is_archived else "生效",
        ]
        for col, v in enumerate(vals, start=1):
            ws.cell(r, col, v)

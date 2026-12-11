"""回传导入存储定价工作簿：按参数名、部件 PN 更新，不清空设备库。"""
from __future__ import annotations

import io
import json
import re
from typing import Any, Dict, Union

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.models.storage_pricing import StoragePricingParam, StoragePricingPart
from app.storage_pricing.defaults import ensure_storage_defaults
from app.storage_pricing.exporter import LAYER_HEADERS

_CELL_REF = re.compile(r"\$?([A-Z]+)\$?(\d+)$")


def _text(v) -> str:
    if v is None:
        return ""
    return str(v).strip()


def _float(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def split_cell(v):
    """返回 (公式文本, 数值)。"""
    if isinstance(v, str) and v.strip().startswith("="):
        s = v.strip()
        return s if s.startswith("=") else "=" + s, None
    return None, _float(v)


def defined_name_cells(wb) -> Dict[tuple, str]:
    cells = {}
    for name, dn in wb.defined_names.items():
        try:
            for sheet, ref in dn.destinations:
                m = re.fullmatch(r"\$?([A-Z]+)\$?(\d+)", ref)
                if m:
                    cells[(sheet, m.group(1), int(m.group(2)))] = name
        except Exception:
            continue
    return cells


def import_workbook(db: Session, source: Union[str, bytes]) -> Dict[str, Any]:
    stream = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    wb = load_workbook(stream, data_only=False)
    if "推算规则" not in wb.sheetnames:
        raise ValueError("工作簿缺少工作表：推算规则")
    names = defined_name_cells(wb)
    stats: Dict[str, int] = {"params_updated": 0, "params_created": 0, "parts_updated": 0, "parts_created": 0}

    ws = wb["推算规则"]
    section = None
    existing = {p.name.upper(): p for p in db.query(StoragePricingParam).all() if p.name}
    last = db.query(StoragePricingParam).order_by(StoragePricingParam.sort_order.desc()).first()
    order = (last.sort_order if last else 0) + 1
    for r in range(1, ws.max_row + 1):
        a, b, c = ws.cell(r, 1).value, ws.cell(r, 2).value, ws.cell(r, 3).value
        name = names.get(("推算规则", "B", r))
        if name is None and b is None:
            if _text(a):
                section = _text(a)
                if not db.query(StoragePricingParam).filter(
                    StoragePricingParam.is_section.is_(True),
                    StoragePricingParam.label == section,
                ).first():
                    db.add(StoragePricingParam(sort_order=r, is_section=True, label=section, section=section))
                    order = max(order, r + 1)
            continue
        formula, value = split_cell(b)
        label = _text(a) or None
        note = _text(c) or None
        if not name:
            continue
        row = existing.get(name.upper())
        if row is None:
            row = StoragePricingParam(
                sort_order=max(order, r), is_section=False, section=section,
                name=name, label=label, value=value, formula=formula, note=note,
            )
            db.add(row)
            existing[name.upper()] = row
            stats["params_created"] += 1
            order = max(order, r) + 1
        else:
            row.section = section or row.section
            if label:
                row.label = label
            row.value = value
            row.formula = formula
            if note is not None:
                row.note = note
            row.is_section = False
            stats["params_updated"] += 1
    db.flush()
    ensure_storage_defaults(db)

    if "部件库" in wb.sheetnames:
        ws = wb["部件库"]
        # 支持本系统导出（E 列新品单价、F 列报价性质）以及旧版导出（E 列单价、F 列公式）
        header = [_text(ws.cell(1, c).value) for c in range(1, 16)]
        pn_col = 1
        price_col = 5
        nature_col = 6 if "报价性质" in header else None
        formula_col = header.index("公式") + 1 if "公式" in header else None
        layer_cols = {h: header.index(h) + 1 for h in LAYER_HEADERS if h in header}
        parts = {p.pn: p for p in db.query(StoragePricingPart).all()}
        last_part = db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order.desc()).first()
        part_order = (last_part.sort_order if last_part else 0) + 1
        for r in range(2, ws.max_row + 1):
            pn = _text(ws.cell(r, pn_col).value)
            if not pn:
                continue
            raw = ws.cell(r, price_col).value
            formula, value = split_cell(raw)
            if formula is None and formula_col:
                formula, _ = split_cell(ws.cell(r, formula_col).value)
            nature = _text(ws.cell(r, nature_col).value) if nature_col else None
            part_class = _text(ws.cell(r, 2).value) or None
            desc = _text(ws.cell(r, 3).value) or None
            apply_raw = _text(ws.cell(r, 4).value)
            apply_bc = apply_raw in ("是", "Y", "yes", "true", "True", "1")
            pt = parts.get(pn)
            if pt is None:
                pt = StoragePricingPart(
                    sort_order=part_order, pn=pn, part_class=part_class, description=desc,
                    apply_brand_coef=apply_bc, price_value=value, price_formula=formula,
                    price_nature=nature or None,
                )
                db.add(pt)
                parts[pn] = pt
                stats["parts_created"] += 1
                part_order += 1
            else:
                if part_class:
                    pt.part_class = part_class
                if desc:
                    pt.description = desc
                pt.apply_brand_coef = apply_bc
                pt.price_value = value
                pt.price_formula = formula
                if nature:
                    pt.price_nature = nature
                stats["parts_updated"] += 1
            if layer_cols:
                _apply_layer_cells(ws, r, layer_cols, pt)
        db.flush()
    return stats


def _apply_layer_cells(ws, r: int, cols: Dict[str, int], pt: StoragePricingPart) -> None:
    """回填两层字段；空单元格视为清空。类别参数为 JSON 对象，校验在 flush 时统一做。"""
    def cell(h):
        return _text(ws.cell(r, cols[h]).value) if h in cols else None

    layer, spec_pn, brand, attrs = (cell(h) for h in LAYER_HEADERS)
    if "层级" in cols:
        pt.layer = layer or None
    if "所属规格件" in cols:
        pt.spec_pn = spec_pn or None
    if "品牌" in cols:
        pt.brand = brand or None
    if "类别参数(JSON)" in cols:
        if not attrs:
            pt.attrs = {}
        else:
            try:
                parsed = json.loads(attrs)
            except json.JSONDecodeError:
                raise ValueError(f"部件库第 {r} 行 {pt.pn} 的类别参数不是合法 JSON")
            if not isinstance(parsed, dict):
                raise ValueError(f"部件库第 {r} 行 {pt.pn} 的类别参数应为 JSON 对象")
            pt.attrs = parsed

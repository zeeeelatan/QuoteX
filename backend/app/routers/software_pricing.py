"""软件定价模型 + 软件产品库 API（/api/software-pricing）。"""
from __future__ import annotations

import io
import json
from typing import Any, Dict, List, Optional

import openpyxl
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.device_spec import DeviceSpecProduct
from app.models.software_pricing import (
    SoftwareDevice,
    SoftwareDeviceAdjustment,
    SoftwarePricingBom,
    SoftwarePricingBrand,
    SoftwarePricingParam,
    SoftwarePricingPart,
    SoftwarePricingTemplate,
)
from app.software_pricing.engine import load_software_context

router = APIRouter(prefix="/api/software-pricing", tags=["软件定价模型"])


class ParamUpdate(BaseModel):
    label: Optional[str] = None
    value: Optional[float] = None
    formula: Optional[str] = None
    calib_type: Optional[str] = None
    note: Optional[str] = None


class PartUpdate(BaseModel):
    part_class: Optional[str] = None
    description: Optional[str] = None
    apply_brand_coef: Optional[bool] = None
    price_value: Optional[float] = None
    price_formula: Optional[str] = None
    metric_unit: Optional[str] = None
    price_nature: Optional[str] = None
    price_source: Optional[str] = None
    remark: Optional[str] = None


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    software_nature: Optional[str] = None
    metric_unit: Optional[str] = None
    standard_config: Optional[str] = None
    full_config: Optional[str] = None
    note: Optional[str] = None


class BomCreate(BaseModel):
    template_id: str
    pn: str
    qty: float = 1.0
    full_qty: Optional[float] = None
    is_scalable: bool = False


class BomUpdate(BaseModel):
    pn: Optional[str] = None
    qty: Optional[float] = None
    full_qty: Optional[float] = None
    is_scalable: Optional[bool] = None


class BrandUpdate(BaseModel):
    tier_label: Optional[str] = None
    coefficient: Optional[float] = None
    note: Optional[str] = None


class DeviceUpdate(BaseModel):
    template_id: Optional[str] = None
    software_family: Optional[str] = None
    software_nature: Optional[str] = None
    in_standalone_pricing: Optional[bool] = None
    canonical_name: Optional[str] = None
    license_mode: Optional[str] = None
    metric_unit: Optional[str] = None
    std_scope_desc: Optional[str] = None
    serviceability: Optional[str] = None
    verify_status: Optional[str] = None
    classify_basis: Optional[str] = None
    ga_date: Optional[str] = None
    eos_date: Optional[str] = None
    eosl_date: Optional[str] = None
    lifecycle_status: Optional[str] = None
    is_archived: Optional[bool] = None
    archive_reason: Optional[str] = None


class AdjustmentCreate(BaseModel):
    action: str
    pn: Optional[str] = None
    new_pn: Optional[str] = None
    qty: Optional[float] = None
    reason: str = "型号授权规模调整"
    operator: Optional[str] = "admin"


class SimulateRequest(BaseModel):
    adjustments: List[AdjustmentCreate] = []


FACET_COLS = {
    "software_nature": SoftwareDevice.software_nature,
    "software_family": SoftwareDevice.software_family,
    "category_2": SoftwareDevice.category_2,
    "category_3": SoftwareDevice.category_3,
    "manufacturer": SoftwareDevice.manufacturer,
    "template_id": SoftwareDevice.template_id,
    "lifecycle_status": SoftwareDevice.lifecycle_status,
    "verify_status": SoftwareDevice.verify_status,
    "serviceability": SoftwareDevice.serviceability,
}
FILTER_KEYS = set(FACET_COLS) | {"spec_status"}


def _parse_filters(raw: Optional[str]) -> Dict[str, List[str]]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            return {}
        out: Dict[str, List[str]] = {}
        for k, v in data.items():
            if k not in FILTER_KEYS:
                continue
            vals = v if isinstance(v, list) else [v]
            cleaned = [str(x).strip() for x in vals if x is not None and str(x).strip()]
            if cleaned:
                out[k] = cleaned
        return out
    except Exception:
        return {}


def _apply_filters(
    query,
    filters: Dict[str, List[str]],
    keyword: Optional[str],
    include_archived: bool,
    skip: Optional[str] = None,
):
    if not include_archived:
        query = query.filter(SoftwareDevice.is_archived == False)
    for k, vals in filters.items():
        if k == skip or not vals:
            continue
        if k == "spec_status":
            clauses = []
            if "已映射" in vals:
                clauses.append(SoftwareDevice.spec_product_id.isnot(None))
            if "未映射" in vals:
                clauses.append(SoftwareDevice.spec_product_id.is_(None))
            query = query.filter(or_(*clauses) if clauses else SoftwareDevice.id == -1)
            continue
        query = query.filter(FACET_COLS[k].in_(vals))
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        query = query.filter(or_(
            SoftwareDevice.standard_id.ilike(kw),
            SoftwareDevice.manufacturer.ilike(kw),
            SoftwareDevice.series.ilike(kw),
            SoftwareDevice.model.ilike(kw),
            SoftwareDevice.canonical_name.ilike(kw),
            SoftwareDevice.category_2.ilike(kw),
            SoftwareDevice.category_3.ilike(kw),
            SoftwareDevice.software_family.ilike(kw),
            SoftwareDevice.software_nature.ilike(kw),
            SoftwareDevice.template_id.ilike(kw),
        ))
    return query


@router.get("/overview")
def get_overview(db: Session = Depends(get_db)):
    ctx = load_software_context(db)
    total_cnt = db.query(SoftwareDevice).filter(SoftwareDevice.is_archived == False).count()
    priced_cnt = db.query(SoftwareDevice).filter(
        SoftwareDevice.is_archived == False,
        SoftwareDevice.in_standalone_pricing == True,
    ).count()
    comm_cnt = db.query(SoftwareDevice).filter(
        SoftwareDevice.is_archived == False,
        SoftwareDevice.software_nature == "商业授权软件",
    ).count()
    oss_cnt = db.query(SoftwareDevice).filter(
        SoftwareDevice.is_archived == False,
        SoftwareDevice.software_nature == "开源软件·支持基准",
    ).count()
    verified_cnt = db.query(SoftwareDevice).filter(
        SoftwareDevice.is_archived == False,
        SoftwareDevice.verify_status.in_(["官网已核实", "官网部分核实"]),
    ).count()
    return {
        "total_devices": total_cnt,
        "priced_devices": priced_cnt,
        "non_standalone_devices": max(0, total_cnt - priced_cnt),
        "commercial_devices": comm_cnt,
        "opensource_devices": oss_cnt,
        "verified_devices": verified_cnt,
        "total_templates": len(ctx.templates),
        "total_parts": len(ctx.parts),
        "total_params": len(ctx.param_rows),
        "total_brands": len(ctx.brands),
    }


@router.get("/params")
def list_params(db: Session = Depends(get_db)):
    ctx = load_software_context(db)
    return [
        {
            "id": p.id,
            "sort_order": p.sort_order,
            "section": p.section,
            "name": p.name,
            "label": p.label,
            "value": p.value,
            "formula": p.formula,
            "calib_type": p.calib_type,
            "computed_value": round(ctx.params.get(p.name, p.value or 0.0), 4 if (p.value or 0.0) < 10 else 2),
            "note": p.note,
        }
        for p in ctx.param_rows
    ]


@router.put("/params/{param_id}")
def update_param(param_id: int, req: ParamUpdate, db: Session = Depends(get_db)):
    p = db.query(SoftwarePricingParam).filter(SoftwarePricingParam.id == param_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="参数不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    return {"ok": True}


@router.get("/parts")
def list_parts(db: Session = Depends(get_db)):
    ctx = load_software_context(db)
    return [
        {
            "id": pt.id,
            "pn": pt.pn,
            "part_class": pt.part_class,
            "description": pt.description,
            "apply_brand_coef": bool(pt.apply_brand_coef),
            "price_value": pt.price_value,
            "price_formula": pt.price_formula,
            "unit_price": round(ctx.part_prices.get(pt.pn, 0.0), 2),
            "metric_unit": pt.metric_unit,
            "price_nature": pt.price_nature,
            "price_source": pt.price_source,
            "price_date": pt.price_date,
            "remark": pt.remark,
        }
        for pt in ctx.parts.values()
    ]


@router.put("/parts/{part_id}")
def update_part(part_id: int, req: PartUpdate, db: Session = Depends(get_db)):
    pt = db.query(SoftwarePricingPart).filter(SoftwarePricingPart.id == part_id).first()
    if not pt:
        raise HTTPException(status_code=404, detail="组件不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(pt, k, v)
    db.commit()
    return {"ok": True}


@router.get("/templates")
def list_templates(db: Session = Depends(get_db)):
    ctx = load_software_context(db)
    counts = dict(
        db.query(SoftwareDevice.template_id, func.count(SoftwareDevice.id))
        .filter(SoftwareDevice.is_archived == False)
        .group_by(SoftwareDevice.template_id).all()
    )
    out = []
    for t in ctx.templates.values():
        anc = ctx.compute_template_anchor(t.template_id, brand_coef=1.0)
        out.append({
            "id": t.id,
            "template_id": t.template_id,
            "family": t.family,
            "name": t.name,
            "software_nature": t.software_nature,
            "metric_unit": t.metric_unit,
            "standard_config": t.standard_config,
            "full_config": t.full_config,
            "device_count": counts.get(t.template_id, 0),
            "base_price": anc["base_price"],
            "generic_price": anc["generic_price"],
            "standard_price": anc["standard_price"],
            "full_price": anc["full_price"],
            "note": t.note,
        })
    return out


@router.put("/templates/{tpl_id}")
def update_template(tpl_id: int, req: TemplateUpdate, db: Session = Depends(get_db)):
    t = db.query(SoftwarePricingTemplate).filter(SoftwarePricingTemplate.id == tpl_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="模板不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    db.commit()
    return {"ok": True}


@router.get("/boms")
def list_boms(template_id: Optional[str] = Query(None), db: Session = Depends(get_db)):
    ctx = load_software_context(db)
    q = db.query(SoftwarePricingBom)
    if template_id:
        q = q.filter(SoftwarePricingBom.template_id == template_id)
    rows = q.order_by(SoftwarePricingBom.template_id, SoftwarePricingBom.sort_order, SoftwarePricingBom.id).all()
    out = []
    for b in rows:
        pt = ctx.parts.get(b.pn)
        tpl = ctx.templates.get(b.template_id)
        up = ctx.part_prices.get(b.pn, 0.0)
        fq = b.full_qty if b.full_qty is not None else b.qty
        out.append({
            "id": b.id,
            "template_id": b.template_id,
            "template_name": tpl.name if tpl else "",
            "family": tpl.family if tpl else "",
            "pn": b.pn,
            "part_class": pt.part_class if pt else "",
            "description": pt.description if pt else b.pn,
            "metric_unit": pt.metric_unit if pt else "",
            "apply_brand_coef": bool(pt.apply_brand_coef) if pt else False,
            "unit_price": round(up, 2),
            "qty": b.qty,
            "full_qty": fq,
            "is_scalable": bool(b.is_scalable),
            "subtotal": round(up * b.qty, 2),
            "full_subtotal": round(up * fq, 2),
        })
    return out


@router.post("/boms")
def create_bom(req: BomCreate, db: Session = Depends(get_db)):
    b = SoftwarePricingBom(
        template_id=req.template_id,
        pn=req.pn,
        qty=req.qty,
        full_qty=req.full_qty if req.full_qty is not None else req.qty,
        is_scalable=req.is_scalable,
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"id": b.id}


@router.put("/boms/{bom_id}")
def update_bom(bom_id: int, req: BomUpdate, db: Session = Depends(get_db)):
    b = db.query(SoftwarePricingBom).filter(SoftwarePricingBom.id == bom_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="BOM 行不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(b, k, v)
    db.commit()
    return {"id": b.id}


@router.delete("/boms/{bom_id}")
def delete_bom(bom_id: int, db: Session = Depends(get_db)):
    b = db.query(SoftwarePricingBom).filter(SoftwarePricingBom.id == bom_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="BOM 行不存在")
    db.delete(b)
    db.commit()
    return {"ok": True}


@router.get("/brands")
def list_brands(db: Session = Depends(get_db)):
    total_counts = dict(
        db.query(SoftwareDevice.manufacturer, func.count(SoftwareDevice.id))
        .filter(SoftwareDevice.is_archived == False)
        .group_by(SoftwareDevice.manufacturer).all()
    )
    priced_counts = dict(
        db.query(SoftwareDevice.manufacturer, func.count(SoftwareDevice.id))
        .filter(SoftwareDevice.is_archived == False, SoftwareDevice.in_standalone_pricing == True)
        .group_by(SoftwareDevice.manufacturer).all()
    )
    rows = db.query(SoftwarePricingBrand).order_by(SoftwarePricingBrand.sort_order, SoftwarePricingBrand.id).all()
    return [
        {
            "id": b.id,
            "manufacturer": b.manufacturer,
            "tier_label": b.tier_label,
            "coefficient": b.coefficient,
            "device_count": total_counts.get(b.manufacturer, 0),
            "priced_count": priced_counts.get(b.manufacturer, 0),
            "note": b.note,
        }
        for b in rows
    ]


@router.put("/brands/{brand_id}")
def update_brand(brand_id: int, req: BrandUpdate, db: Session = Depends(get_db)):
    b = db.query(SoftwarePricingBrand).filter(SoftwarePricingBrand.id == brand_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="厂商系数不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(b, k, v)
    db.commit()
    return {"ok": True}


@router.get("/devices")
def list_devices(
    q: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    family: Optional[str] = Query(None),
    software_nature: Optional[str] = Query(None),
    template_id: Optional[str] = Query(None),
    manufacturer: Optional[str] = Query(None),
    field_filters: Optional[str] = Query(None),
    include_archived: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    filters = _parse_filters(field_filters)
    if family:
        filters["software_family"] = [family]
    if software_nature:
        filters["software_nature"] = [software_nature]
    if template_id:
        filters["template_id"] = [template_id]
    if manufacturer:
        filters["manufacturer"] = [manufacturer]
    query = _apply_filters(db.query(SoftwareDevice), filters, keyword or q, include_archived)
    total = query.count()
    rows = (
        query.order_by(SoftwareDevice.seq_no, SoftwareDevice.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    ctx = load_software_context(db)
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [ctx.compute_device(d) for d in rows],
    }


@router.get("/devices/facets")
def device_facets(
    q: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    field_filters: Optional[str] = Query(None),
    include_archived: bool = Query(False),
    db: Session = Depends(get_db),
):
    filters = _parse_filters(field_filters)
    kw = keyword or q
    tpl_names = {t.template_id: t.name for t in db.query(SoftwarePricingTemplate).all()}
    out: Dict[str, List[Dict[str, Any]]] = {}
    spec_base = _apply_filters(db.query(SoftwareDevice), filters, kw, include_archived, skip="spec_status")
    mapped = spec_base.filter(SoftwareDevice.spec_product_id.isnot(None)).count()
    unmapped = spec_base.filter(SoftwareDevice.spec_product_id.is_(None)).count()
    spec_items = []
    if mapped:
        spec_items.append({"value": "已映射", "count": mapped})
    if unmapped:
        spec_items.append({"value": "未映射", "count": unmapped})
    out["spec_status"] = spec_items
    for key, col in FACET_COLS.items():
        query = _apply_filters(db.query(col, func.count(SoftwareDevice.id)), filters, kw, include_archived, skip=key)
        query = query.filter(col.isnot(None), col != "")
        rows = query.group_by(col).order_by(func.count(SoftwareDevice.id).desc(), col).all()
        items = []
        for val, cnt in rows:
            sval = str(val).strip()
            if not sval:
                continue
            item: Dict[str, Any] = {"value": sval, "count": cnt}
            if key == "template_id" and sval in tpl_names:
                item["label"] = f"{sval} · {tpl_names[sval]}"
            items.append(item)
        out[key] = items
    return out


@router.get("/devices/{device_id}")
def get_device_detail(device_id: int, db: Session = Depends(get_db)):
    d = db.query(SoftwareDevice).filter(SoftwareDevice.id == device_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="软件产品记录不存在")
    ctx = load_software_context(db)
    res = ctx.compute_device(d)
    res["adjustments"] = [
        {
            "id": a.id,
            "action": a.action,
            "pn": a.pn,
            "new_pn": a.new_pn,
            "qty": a.qty,
            "reason": a.reason,
            "operator": a.operator,
        }
        for a in ctx.adjustments.get(d.standard_id or "", [])
    ]
    res["spec"] = None
    if d.spec_product_id:
        sp = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == d.spec_product_id).first()
        if sp:
            res["spec"] = {
                "id": sp.id,
                "site": sp.site,
                "page_url": sp.page_url,
                "collect_date": sp.collect_date,
                "field_count": sp.field_count,
            }
    return res


@router.put("/devices/{device_id}")
def update_device(device_id: int, req: DeviceUpdate, db: Session = Depends(get_db)):
    d = db.query(SoftwareDevice).filter(SoftwareDevice.id == device_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="软件产品记录不存在")
    data = req.model_dump(exclude_unset=True)
    if "template_id" in data:
        tid = data["template_id"]
        if tid:
            tpl = db.query(SoftwarePricingTemplate).filter(SoftwarePricingTemplate.template_id == tid).first()
            if not tpl:
                raise HTTPException(status_code=400, detail=f"模板 {tid} 不存在")
            d.software_family = tpl.family
            d.in_standalone_pricing = True
        else:
            d.in_standalone_pricing = False
    for k, v in data.items():
        setattr(d, k, v)
    db.commit()
    ctx = load_software_context(db)
    return {"item": ctx.compute_device(d)}


@router.post("/devices/{device_id}/simulate")
def simulate_device_quote(device_id: int, req: SimulateRequest, db: Session = Depends(get_db)):
    d = db.query(SoftwareDevice).filter(SoftwareDevice.id == device_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="软件产品记录不存在")
    ctx = load_software_context(db)
    extra = [a.model_dump() for a in req.adjustments]
    return ctx.compute_device(d, extra_adjustments=extra)


@router.post("/devices/{device_id}/adjustments")
def add_adjustment(device_id: int, req: AdjustmentCreate, db: Session = Depends(get_db)):
    d = db.query(SoftwareDevice).filter(SoftwareDevice.id == device_id).first()
    if not d or not d.standard_id:
        raise HTTPException(status_code=404, detail="软件产品记录不存在")
    adj = SoftwareDeviceAdjustment(
        standard_id=d.standard_id,
        action=req.action,
        pn=req.pn,
        new_pn=req.new_pn,
        qty=req.qty,
        reason=req.reason,
        operator=req.operator,
    )
    db.add(adj)
    db.commit()
    db.refresh(adj)
    return {"id": adj.id}


@router.delete("/adjustments/{adj_id}")
def delete_adjustment(adj_id: int, db: Session = Depends(get_db)):
    adj = db.query(SoftwareDeviceAdjustment).filter(SoftwareDeviceAdjustment.id == adj_id).first()
    if not adj:
        raise HTTPException(status_code=404, detail="调整记录不存在")
    db.delete(adj)
    db.commit()
    return {"ok": True}


@router.get("/export")
def export_workbook(db: Session = Depends(get_db)):
    ctx = load_software_context(db)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "软件产品库_925全量"
    ws.append([
        "标准ID", "软件属性标注", "纳入独立定价", "报价族", "原二级分类", "原三级分类",
        "厂商", "系列", "型号(原表)", "标准产品名纠偏", "模板ID", "模板名称",
        "计价度量单位", "标准起配口径", "厂商系数", "标准配置参考价(元)", "企业规模参考价(元)",
        "原表价格(元)", "标配/原价比值", "发布日期/GA", "停服日期/EOSL", "生命周期状态",
        "三方维保可服务性", "核实状态", "来源分级", "官网出处",
    ])
    for d in db.query(SoftwareDevice).filter(SoftwareDevice.is_archived == False).order_by(SoftwareDevice.seq_no).all():
        r = ctx.compute_device(d)
        ws.append([
            d.standard_id,
            d.software_nature or "",
            "是" if d.in_standalone_pricing else "否",
            d.software_family or "",
            d.category_2 or "",
            d.category_3 or "",
            d.manufacturer,
            d.series or "",
            d.model,
            d.canonical_name or "",
            d.template_id or "",
            r["template_name"] or "",
            r["metric_unit"] or "",
            r["std_scope_desc"] or "",
            r["brand_coef"],
            r["standard_price"],
            r["full_price"],
            d.original_price,
            r["price_ratio"],
            d.ga_date or "",
            d.eosl_date or "",
            d.lifecycle_status or "",
            d.serviceability or "",
            d.verify_status or "",
            d.source_level or "",
            d.source_url or "",
        ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=software_pricing_model.xlsx"},
    )

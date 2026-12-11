"""安全设备定价模型 + 安全设备库 API（/api/security-pricing）。"""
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
from app.models.security_pricing import (
    SecurityDevice,
    SecurityDeviceAdjustment,
    SecurityPricingBom,
    SecurityPricingBrand,
    SecurityPricingParam,
    SecurityPricingPart,
    SecurityPricingTemplate,
)
from app.security_pricing.engine import load_security_context

router = APIRouter(prefix="/api/security-pricing", tags=["安全设备定价模型"])


class ParamUpdate(BaseModel):
    label: Optional[str] = None
    value: Optional[float] = None
    formula: Optional[str] = None
    note: Optional[str] = None


class PartUpdate(BaseModel):
    part_class: Optional[str] = None
    description: Optional[str] = None
    apply_brand_coef: Optional[bool] = None
    price_value: Optional[float] = None
    price_formula: Optional[str] = None
    price_nature: Optional[str] = None
    price_source: Optional[str] = None
    remark: Optional[str] = None


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    standard_config: Optional[str] = None
    std_unit_count: Optional[float] = None
    full_unit_count: Optional[float] = None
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
    security_family: Optional[str] = None
    verify_status: Optional[str] = None
    classify_basis: Optional[str] = None
    rack_units: Optional[float] = None
    form_factor: Optional[str] = None
    expansion_slots: Optional[int] = None
    fw_throughput_gbps: Optional[float] = None
    threat_throughput_gbps: Optional[float] = None
    max_connections_w: Optional[float] = None
    cps_w: Optional[float] = None
    storage_tb: Optional[float] = None
    is_archived: Optional[bool] = None
    archive_reason: Optional[str] = None


class AdjustmentCreate(BaseModel):
    action: str
    pn: Optional[str] = None
    new_pn: Optional[str] = None
    qty: Optional[float] = None
    reason: str = "型号个性配置"
    operator: Optional[str] = "admin"


class SimulateRequest(BaseModel):
    adjustments: List[AdjustmentCreate] = []


FACET_COLS = {
    "security_family": SecurityDevice.security_family,
    "category_3": SecurityDevice.category_3,
    "manufacturer": SecurityDevice.manufacturer,
    "template_id": SecurityDevice.template_id,
    "verify_status": SecurityDevice.verify_status,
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


def _apply_filters(query, filters: Dict[str, List[str]], keyword: Optional[str], include_archived: bool, skip: Optional[str] = None):
    if not include_archived:
        query = query.filter(SecurityDevice.is_archived == False)
    for k, vals in filters.items():
        if k == skip or not vals:
            continue
        if k == "spec_status":
            clauses = []
            if "已映射" in vals:
                clauses.append(SecurityDevice.spec_product_id.isnot(None))
            if "未映射" in vals:
                clauses.append(SecurityDevice.spec_product_id.is_(None))
            query = query.filter(or_(*clauses) if clauses else SecurityDevice.id == -1)
            continue
        query = query.filter(FACET_COLS[k].in_(vals))
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        query = query.filter(or_(
            SecurityDevice.standard_id.ilike(kw),
            SecurityDevice.manufacturer.ilike(kw),
            SecurityDevice.series.ilike(kw),
            SecurityDevice.model.ilike(kw),
            SecurityDevice.category_3.ilike(kw),
            SecurityDevice.security_family.ilike(kw),
            SecurityDevice.verified_subclass.ilike(kw),
            SecurityDevice.template_id.ilike(kw),
        ))
    return query


@router.get("/overview")
def get_overview(db: Session = Depends(get_db)):
    ctx = load_security_context(db)
    active_cnt = db.query(SecurityDevice).filter(SecurityDevice.is_archived == False).count()
    verified_cnt = db.query(SecurityDevice).filter(
        SecurityDevice.is_archived == False,
        SecurityDevice.verify_status.in_(["官网已核实", "官网部分核实"]),
    ).count()
    return {
        "total_devices": active_cnt,
        "verified_devices": verified_cnt,
        "total_templates": len(ctx.templates),
        "total_parts": len(ctx.parts),
        "total_params": len(ctx.param_rows),
        "total_brands": len(ctx.brands),
    }


@router.get("/params")
def list_params(db: Session = Depends(get_db)):
    ctx = load_security_context(db)
    return [
        {
            "id": p.id, "sort_order": p.sort_order, "section": p.section, "name": p.name,
            "label": p.label, "value": p.value, "formula": p.formula,
            "computed_value": round(ctx.params.get(p.name, p.value or 0.0), 2), "note": p.note,
        }
        for p in ctx.param_rows
    ]


@router.put("/params/{param_id}")
def update_param(param_id: int, req: ParamUpdate, db: Session = Depends(get_db)):
    p = db.query(SecurityPricingParam).filter(SecurityPricingParam.id == param_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="参数不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    return {"ok": True}


@router.get("/parts")
def list_parts(db: Session = Depends(get_db)):
    ctx = load_security_context(db)
    return [
        {
            "id": pt.id, "pn": pt.pn, "part_class": pt.part_class, "description": pt.description,
            "apply_brand_coef": bool(pt.apply_brand_coef), "price_value": pt.price_value,
            "price_formula": pt.price_formula, "unit_price": round(ctx.part_prices.get(pt.pn, 0.0), 2),
            "price_nature": pt.price_nature, "price_source": pt.price_source,
            "price_date": pt.price_date, "remark": pt.remark,
        }
        for pt in ctx.parts.values()
    ]


@router.put("/parts/{part_id}")
def update_part(part_id: int, req: PartUpdate, db: Session = Depends(get_db)):
    pt = db.query(SecurityPricingPart).filter(SecurityPricingPart.id == part_id).first()
    if not pt:
        raise HTTPException(status_code=404, detail="部件不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(pt, k, v)
    db.commit()
    return {"ok": True}


@router.get("/templates")
def list_templates(db: Session = Depends(get_db)):
    ctx = load_security_context(db)
    counts = dict(
        db.query(SecurityDevice.template_id, func.count(SecurityDevice.id))
        .filter(SecurityDevice.is_archived == False)
        .group_by(SecurityDevice.template_id).all()
    )
    out = []
    for t in ctx.templates.values():
        anc = ctx.compute_template_anchor(t.template_id, brand_coef=1.0)
        out.append({
            "id": t.id, "template_id": t.template_id, "family": t.family, "name": t.name,
            "standard_config": t.standard_config, "std_unit_count": t.std_unit_count,
            "full_unit_count": t.full_unit_count, "unit_label": t.unit_label,
            "device_count": counts.get(t.template_id, 0),
            "standard_price": anc["standard_price"], "full_price": anc["full_price"], "note": t.note,
        })
    return out


@router.put("/templates/{tpl_id}")
def update_template(tpl_id: int, req: TemplateUpdate, db: Session = Depends(get_db)):
    t = db.query(SecurityPricingTemplate).filter(SecurityPricingTemplate.id == tpl_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="模板不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    db.commit()
    return {"ok": True}


@router.get("/boms")
def list_boms(template_id: Optional[str] = Query(None), db: Session = Depends(get_db)):
    ctx = load_security_context(db)
    q = db.query(SecurityPricingBom)
    if template_id:
        q = q.filter(SecurityPricingBom.template_id == template_id)
    rows = q.order_by(SecurityPricingBom.template_id, SecurityPricingBom.sort_order, SecurityPricingBom.id).all()
    out = []
    for b in rows:
        pt = ctx.parts.get(b.pn)
        tpl = ctx.templates.get(b.template_id)
        up = ctx.part_prices.get(b.pn, 0.0)
        fq = b.full_qty if b.full_qty is not None else b.qty
        out.append({
            "id": b.id, "template_id": b.template_id, "template_name": tpl.name if tpl else "",
            "family": tpl.family if tpl else "", "pn": b.pn,
            "part_class": pt.part_class if pt else "", "description": pt.description if pt else b.pn,
            "apply_brand_coef": bool(pt.apply_brand_coef) if pt else False,
            "unit_price": round(up, 2), "qty": b.qty, "full_qty": fq, "is_scalable": bool(b.is_scalable),
            "subtotal": round(up * b.qty, 2), "full_subtotal": round(up * fq, 2),
        })
    return out


@router.post("/boms")
def create_bom(req: BomCreate, db: Session = Depends(get_db)):
    b = SecurityPricingBom(
        template_id=req.template_id, pn=req.pn, qty=req.qty,
        full_qty=req.full_qty if req.full_qty is not None else req.qty, is_scalable=req.is_scalable,
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"id": b.id}


@router.put("/boms/{bom_id}")
def update_bom(bom_id: int, req: BomUpdate, db: Session = Depends(get_db)):
    b = db.query(SecurityPricingBom).filter(SecurityPricingBom.id == bom_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="BOM 行不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(b, k, v)
    db.commit()
    return {"id": b.id}


@router.delete("/boms/{bom_id}")
def delete_bom(bom_id: int, db: Session = Depends(get_db)):
    b = db.query(SecurityPricingBom).filter(SecurityPricingBom.id == bom_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="BOM 行不存在")
    db.delete(b)
    db.commit()
    return {"ok": True}


@router.get("/brands")
def list_brands(db: Session = Depends(get_db)):
    counts = dict(
        db.query(SecurityDevice.manufacturer, func.count(SecurityDevice.id))
        .filter(SecurityDevice.is_archived == False)
        .group_by(SecurityDevice.manufacturer).all()
    )
    rows = db.query(SecurityPricingBrand).order_by(SecurityPricingBrand.sort_order, SecurityPricingBrand.id).all()
    return [
        {
            "id": b.id, "manufacturer": b.manufacturer, "tier_label": b.tier_label,
            "coefficient": b.coefficient, "device_count": counts.get(b.manufacturer, 0), "note": b.note,
        }
        for b in rows
    ]


@router.put("/brands/{brand_id}")
def update_brand(brand_id: int, req: BrandUpdate, db: Session = Depends(get_db)):
    b = db.query(SecurityPricingBrand).filter(SecurityPricingBrand.id == brand_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="品牌系数不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(b, k, v)
    db.commit()
    return {"ok": True}


@router.get("/devices")
def list_devices(
    q: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    family: Optional[str] = Query(None),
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
        filters["security_family"] = [family]
    if template_id:
        filters["template_id"] = [template_id]
    if manufacturer:
        filters["manufacturer"] = [manufacturer]
    query = _apply_filters(db.query(SecurityDevice), filters, keyword or q, include_archived)
    total = query.count()
    rows = query.order_by(SecurityDevice.seq_no, SecurityDevice.id).offset((page - 1) * page_size).limit(page_size).all()
    ctx = load_security_context(db)
    return {"total": total, "page": page, "page_size": page_size, "items": [ctx.compute_device(d) for d in rows]}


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
    tpl_names = {t.template_id: t.name for t in db.query(SecurityPricingTemplate).all()}
    out: Dict[str, List[Dict[str, Any]]] = {}
    spec_base = _apply_filters(db.query(SecurityDevice), filters, kw, include_archived, skip="spec_status")
    mapped = spec_base.filter(SecurityDevice.spec_product_id.isnot(None)).count()
    unmapped = spec_base.filter(SecurityDevice.spec_product_id.is_(None)).count()
    spec_items = []
    if mapped:
        spec_items.append({"value": "已映射", "count": mapped})
    if unmapped:
        spec_items.append({"value": "未映射", "count": unmapped})
    out["spec_status"] = spec_items
    for key, col in FACET_COLS.items():
        query = _apply_filters(db.query(col, func.count(SecurityDevice.id)), filters, kw, include_archived, skip=key)
        query = query.filter(col.isnot(None), col != "")
        rows = query.group_by(col).order_by(func.count(SecurityDevice.id).desc(), col).all()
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
    d = db.query(SecurityDevice).filter(SecurityDevice.id == device_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="安全设备不存在")
    ctx = load_security_context(db)
    res = ctx.compute_device(d)
    res["adjustments"] = [
        {
            "id": a.id, "action": a.action, "pn": a.pn, "new_pn": a.new_pn,
            "qty": a.qty, "reason": a.reason, "operator": a.operator,
        }
        for a in ctx.adjustments.get(d.standard_id or "", [])
    ]
    res["spec"] = None
    if d.spec_product_id:
        sp = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == d.spec_product_id).first()
        if sp:
            res["spec"] = {
                "id": sp.id, "site": sp.site, "page_url": sp.page_url,
                "collect_date": sp.collect_date, "field_count": sp.field_count,
            }
    return res


@router.put("/devices/{device_id}")
def update_device(device_id: int, req: DeviceUpdate, db: Session = Depends(get_db)):
    d = db.query(SecurityDevice).filter(SecurityDevice.id == device_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="安全设备不存在")
    data = req.model_dump(exclude_unset=True)
    if "template_id" in data and data["template_id"]:
        tpl = db.query(SecurityPricingTemplate).filter(SecurityPricingTemplate.template_id == data["template_id"]).first()
        if not tpl:
            raise HTTPException(status_code=400, detail=f"模板 {data['template_id']} 不存在")
        d.security_family = tpl.family
    for k, v in data.items():
        setattr(d, k, v)
    db.commit()
    ctx = load_security_context(db)
    return {"item": ctx.compute_device(d)}


@router.post("/devices/{device_id}/simulate")
def simulate_device_quote(device_id: int, req: SimulateRequest, db: Session = Depends(get_db)):
    d = db.query(SecurityDevice).filter(SecurityDevice.id == device_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="安全设备不存在")
    ctx = load_security_context(db)
    extra = [a.model_dump() for a in req.adjustments]
    return ctx.compute_device(d, extra_adjustments=extra)


@router.post("/devices/{device_id}/adjustments")
def add_adjustment(device_id: int, req: AdjustmentCreate, db: Session = Depends(get_db)):
    d = db.query(SecurityDevice).filter(SecurityDevice.id == device_id).first()
    if not d or not d.standard_id:
        raise HTTPException(status_code=404, detail="安全设备不存在")
    adj = SecurityDeviceAdjustment(
        standard_id=d.standard_id, action=req.action, pn=req.pn,
        new_pn=req.new_pn, qty=req.qty, reason=req.reason, operator=req.operator,
    )
    db.add(adj)
    db.commit()
    db.refresh(adj)
    return {"id": adj.id}


@router.delete("/adjustments/{adj_id}")
def delete_adjustment(adj_id: int, db: Session = Depends(get_db)):
    adj = db.query(SecurityDeviceAdjustment).filter(SecurityDeviceAdjustment.id == adj_id).first()
    if not adj:
        raise HTTPException(status_code=404, detail="调整记录不存在")
    db.delete(adj)
    db.commit()
    return {"ok": True}


@router.get("/export")
def export_workbook(db: Session = Depends(get_db)):
    ctx = load_security_context(db)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "安全设备库"
    ws.append([
        "标准ID", "报价族", "原三级分类", "厂商", "型号", "核实子类", "模板ID",
        "标配参考价", "满配参考价", "原整机价", "U高", "形态", "槽位数",
        "吞吐量(Gbps)", "并发连接(万)", "核实状态", "来源分级", "官网出处",
    ])
    for d in db.query(SecurityDevice).filter(SecurityDevice.is_archived == False).order_by(SecurityDevice.seq_no).all():
        r = ctx.compute_device(d)
        ws.append([
            d.standard_id, r["security_family"], d.category_3 or "", d.manufacturer, d.model,
            d.verified_subclass or "", d.template_id or "", r["standard_price"], r["full_price"],
            d.original_price, d.rack_units, d.form_factor or "", d.expansion_slots,
            d.fw_throughput_gbps, d.max_connections_w, d.verify_status, d.source_level or "", d.source_url or "",
        ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=security_pricing_model.xlsx"},
    )

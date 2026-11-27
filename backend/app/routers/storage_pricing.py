"""存储设备定价模型与存储设备库 API 路由（与服务器定价模型模块对齐，支持全量编辑与联动调价）。"""
from collections import Counter, defaultdict
import io
import statistics
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceAdjustment,
    StoragePricingBom,
    StoragePricingBrand,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.storage_pricing.engine import load_storage_context

router = APIRouter(prefix="/api/storage-pricing", tags=["存储设备定价模型"])


class SimulateAdjustmentItem(BaseModel):
    action: str  # 改数量 / 替换 / 新增 / 移除
    pn: Optional[str] = None
    new_pn: Optional[str] = None
    qty: Optional[float] = None


class SimulateRequest(BaseModel):
    adjustments: List[SimulateAdjustmentItem] = []


class ParamUpdate(BaseModel):
    value: Optional[float] = None
    formula: Optional[str] = None
    label: Optional[str] = None
    note: Optional[str] = None


class PartUpdate(BaseModel):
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
    storage_family: Optional[str] = None
    verify_status: Optional[str] = None
    classify_basis: Optional[str] = None
    controller_count: Optional[float] = None
    max_controllers: Optional[float] = None
    controller_basis: Optional[str] = None
    is_archived: Optional[bool] = None
    archive_reason: Optional[str] = None


class AdjustmentCreate(BaseModel):
    action: str
    pn: Optional[str] = None
    new_pn: Optional[str] = None
    qty: Optional[float] = None
    reason: str = "人工调价"
    operator: Optional[str] = "admin"


def _snapshot_prices(db: Session) -> Dict[int, int]:
    ctx = load_storage_context(db)
    snap: Dict[int, int] = {}
    for d in db.query(StorageDevice).filter(StorageDevice.is_archived == False).all():
        res = ctx.compute_device(d)
        if res["standard_price"] is not None:
            snap[d.id] = res["standard_price"]
    return snap


def _diff_impact(before: Dict[int, int], after: Dict[int, int]) -> Dict[str, Any]:
    changed = 0
    total_delta = 0
    for did in set(before.keys()) | set(after.keys()):
        b = before.get(did, 0)
        a = after.get(did, 0)
        if a != b:
            changed += 1
            total_delta += a - b
    return {"changed_devices": changed, "total_delta": total_delta}


@router.get("/summary")
def get_summary(db: Session = Depends(get_db)):
    ctx = load_storage_context(db)
    devices = db.query(StorageDevice).all()
    total = len(devices)
    archived = sum(1 for d in devices if d.is_archived)
    priced = 0
    ratios = []
    by_family = defaultdict(list)

    for d in devices:
        res = ctx.compute_device(d)
        fam = res["storage_family"] or ("非存储(归档)" if d.is_archived else "未归类")
        by_family[fam].append(res)
        if res["standard_price"] is not None:
            priced += 1
            if res["price_ratio"] is not None:
                ratios.append(res["price_ratio"])

    family_stats = []
    for fam, items in sorted(by_family.items(), key=lambda kv: -len(kv[1])):
        rs = [i["price_ratio"] for i in items if i["price_ratio"] is not None]
        family_stats.append({
            "family": fam,
            "count": len(items),
            "median_ratio": round(statistics.median(rs), 3) if rs else None,
            "within_05_20": sum(0.5 <= v <= 2.0 for v in rs),
        })

    return {
        "total_devices": total,
        "priced_devices": priced,
        "archived_devices": archived,
        "coverage_rate": round(priced / (total - archived) * 100, 2) if (total - archived) else 0.0,
        "template_count": len(ctx.templates),
        "part_count": len(ctx.parts),
        "param_count": len(ctx.params),
        "brand_count": len(ctx.brands),
        "median_ratio": round(statistics.median(ratios), 3) if ratios else None,
        "within_07_13": sum(0.7 <= v <= 1.3 for v in ratios),
        "within_05_20": sum(0.5 <= v <= 2.0 for v in ratios),
        "by_family": family_stats,
    }


@router.get("/params")
def list_params(db: Session = Depends(get_db)):
    ctx = load_storage_context(db)
    return [
        {
            "id": p.id,
            "section": p.section,
            "name": p.name,
            "label": p.label,
            "value": p.value,
            "formula": p.formula,
            "computed_value": ctx.params.get(p.name),
            "note": p.note,
        }
        for p in ctx.param_rows
    ]


@router.put("/params/{param_id}")
def update_param(param_id: int, req: ParamUpdate, db: Session = Depends(get_db)):
    row = db.query(StoragePricingParam).filter(StoragePricingParam.id == param_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="参数不存在")
    before = _snapshot_prices(db)
    data = req.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(row, k, v)
    db.commit()
    after = _snapshot_prices(db)
    ctx = load_storage_context(db)
    return {
        "item": {
            "id": row.id,
            "section": row.section,
            "name": row.name,
            "label": row.label,
            "value": row.value,
            "formula": row.formula,
            "computed_value": ctx.params.get(row.name),
            "note": row.note,
        },
        "impact": _diff_impact(before, after),
    }


@router.get("/parts")
def list_parts(db: Session = Depends(get_db)):
    ctx = load_storage_context(db)
    rows = db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order, StoragePricingPart.id).all()
    return [
        {
            "id": pt.id,
            "pn": pt.pn,
            "part_class": pt.part_class,
            "description": pt.description,
            "apply_brand_coef": pt.apply_brand_coef,
            "price_value": pt.price_value,
            "price_formula": pt.price_formula,
            "computed_price": ctx.part_prices.get(pt.pn),
            "price_nature": pt.price_nature,
            "price_source": pt.price_source,
            "price_date": pt.price_date,
            "remark": pt.remark,
        }
        for pt in rows
    ]


@router.put("/parts/{part_id}")
def update_part(part_id: int, req: PartUpdate, db: Session = Depends(get_db)):
    pt = db.query(StoragePricingPart).filter(StoragePricingPart.id == part_id).first()
    if not pt:
        raise HTTPException(status_code=404, detail="部件不存在")
    before = _snapshot_prices(db)
    data = req.model_dump(exclude_unset=True)
    # 若直接填了固定数值且未传 formula，清空 formula 使固定值生效
    if "price_value" in data and data["price_value"] is not None and "price_formula" not in data:
        pt.price_formula = None
    for k, v in data.items():
        setattr(pt, k, v)
    db.commit()
    after = _snapshot_prices(db)
    ctx = load_storage_context(db)
    return {
        "item": {
            "id": pt.id,
            "pn": pt.pn,
            "part_class": pt.part_class,
            "description": pt.description,
            "apply_brand_coef": pt.apply_brand_coef,
            "price_value": pt.price_value,
            "price_formula": pt.price_formula,
            "computed_price": ctx.part_prices.get(pt.pn),
            "price_nature": pt.price_nature,
            "price_source": pt.price_source,
            "price_date": pt.price_date,
            "remark": pt.remark,
        },
        "impact": _diff_impact(before, after),
    }


@router.get("/templates")
def list_templates(db: Session = Depends(get_db)):
    ctx = load_storage_context(db)
    rows = db.query(StoragePricingTemplate).order_by(StoragePricingTemplate.sort_order, StoragePricingTemplate.id).all()
    counts = Counter(
        r[0] for r in db.query(StorageDevice.template_id).filter(StorageDevice.is_archived == False).all()
    )
    out = []
    for t in rows:
        anchor = ctx.compute_template_anchor(t.template_id, brand_coef=1.0)
        out.append({
            "id": t.id,
            "template_id": t.template_id,
            "family": t.family,
            "name": t.name,
            "standard_config": t.standard_config,
            "std_unit_count": t.std_unit_count,
            "full_unit_count": t.full_unit_count,
            "unit_label": t.unit_label,
            "device_count": counts.get(t.template_id, 0),
            "base_price": anchor["base_price"],
            "generic_price": anchor["generic_price"],
            "standard_price": anchor["standard_price"],
            "full_price": anchor["full_price"],
            "controller_qty": anchor["controller_qty"],
            "bom_lines": anchor["bom_lines"],
            "note": t.note,
        })
    return out


@router.put("/templates/{tpl_id}")
def update_template(tpl_id: int, req: TemplateUpdate, db: Session = Depends(get_db)):
    t = db.query(StoragePricingTemplate).filter(StoragePricingTemplate.id == tpl_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="模板不存在")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    db.commit()
    ctx = load_storage_context(db)
    anchor = ctx.compute_template_anchor(t.template_id, brand_coef=1.0)
    return {
        "item": {
            "id": t.id,
            "template_id": t.template_id,
            "family": t.family,
            "name": t.name,
            "standard_config": t.standard_config,
            "std_unit_count": t.std_unit_count,
            "full_unit_count": t.full_unit_count,
            "unit_label": t.unit_label,
            "standard_price": anchor["standard_price"],
            "full_price": anchor["full_price"],
            "note": t.note,
        },
        "impact": {"changed_devices": 0, "total_delta": 0},
    }


@router.get("/boms")
def list_boms(template_id: Optional[str] = Query(None), db: Session = Depends(get_db)):
    ctx = load_storage_context(db)
    q = db.query(StoragePricingBom)
    if template_id:
        q = q.filter(StoragePricingBom.template_id == template_id)
    rows = q.order_by(StoragePricingBom.template_id, StoragePricingBom.sort_order, StoragePricingBom.id).all()
    out = []
    for b in rows:
        tpl = ctx.templates.get(b.template_id)
        pt = ctx.parts.get(b.pn)
        unit_p = ctx.part_prices.get(b.pn, 0.0)
        q_std = float(b.qty or 0.0)
        q_full = float(b.full_qty if b.full_qty is not None else q_std)
        out.append({
            "id": b.id,
            "template_id": b.template_id,
            "template_name": tpl.name if tpl else "",
            "family": tpl.family if tpl else "",
            "pn": b.pn,
            "part_class": pt.part_class if pt else "",
            "description": pt.description if pt else b.pn,
            "apply_brand_coef": bool(pt.apply_brand_coef) if pt else False,
            "unit_price": round(unit_p, 2),
            "qty": q_std,
            "full_qty": q_full,
            "is_scalable": bool(b.is_scalable),
            "subtotal": round(unit_p * q_std, 2),
            "full_subtotal": round(unit_p * q_full, 2),
        })
    return out


@router.post("/boms")
def create_bom(req: BomCreate, db: Session = Depends(get_db)):
    before = _snapshot_prices(db)
    b = StoragePricingBom(
        template_id=req.template_id,
        pn=req.pn,
        qty=req.qty,
        full_qty=req.full_qty if req.full_qty is not None else req.qty,
        is_scalable=req.is_scalable,
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    after = _snapshot_prices(db)
    return {"id": b.id, "impact": _diff_impact(before, after)}


@router.put("/boms/{bom_id}")
def update_bom(bom_id: int, req: BomUpdate, db: Session = Depends(get_db)):
    b = db.query(StoragePricingBom).filter(StoragePricingBom.id == bom_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="BOM 行不存在")
    before = _snapshot_prices(db)
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(b, k, v)
    db.commit()
    after = _snapshot_prices(db)
    return {"id": b.id, "impact": _diff_impact(before, after)}


@router.delete("/boms/{bom_id}")
def delete_bom(bom_id: int, db: Session = Depends(get_db)):
    b = db.query(StoragePricingBom).filter(StoragePricingBom.id == bom_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="BOM 行不存在")
    before = _snapshot_prices(db)
    db.delete(b)
    db.commit()
    after = _snapshot_prices(db)
    return {"deleted": bom_id, "impact": _diff_impact(before, after)}


@router.get("/brands")
def list_brands(db: Session = Depends(get_db)):
    rows = db.query(StoragePricingBrand).order_by(StoragePricingBrand.sort_order, StoragePricingBrand.id).all()
    dev_counts = Counter(
        r[0] for r in db.query(StorageDevice.manufacturer).filter(StorageDevice.is_archived == False).all()
    )
    return [
        {
            "id": b.id,
            "manufacturer": b.manufacturer,
            "tier_label": b.tier_label,
            "coefficient": b.coefficient,
            "device_count": dev_counts.get(b.manufacturer, 0),
            "note": b.note,
        }
        for b in rows
    ]


@router.put("/brands/{brand_id}")
def update_brand(brand_id: int, req: BrandUpdate, db: Session = Depends(get_db)):
    b = db.query(StoragePricingBrand).filter(StoragePricingBrand.id == brand_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="品牌不存在")
    before = _snapshot_prices(db)
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(b, k, v)
    db.commit()
    after = _snapshot_prices(db)
    return {
        "item": {
            "id": b.id,
            "manufacturer": b.manufacturer,
            "tier_label": b.tier_label,
            "coefficient": b.coefficient,
            "note": b.note,
        },
        "impact": _diff_impact(before, after),
    }


@router.get("/devices")
def list_devices(
    q: Optional[str] = Query(None),
    family: Optional[str] = Query(None),
    template_id: Optional[str] = Query(None),
    manufacturer: Optional[str] = Query(None),
    include_archived: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = db.query(StorageDevice)
    if not include_archived:
        query = query.filter(StorageDevice.is_archived == False)
    if family:
        query = query.filter(StorageDevice.storage_family == family)
    if template_id:
        query = query.filter(StorageDevice.template_id == template_id)
    if manufacturer:
        query = query.filter(StorageDevice.manufacturer == manufacturer)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                StorageDevice.model.ilike(like),
                StorageDevice.series.ilike(like),
                StorageDevice.manufacturer.ilike(like),
                StorageDevice.standard_id.ilike(like),
            )
        )
    total = query.count()
    rows = (
        query.order_by(StorageDevice.seq_no, StorageDevice.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    ctx = load_storage_context(db)
    items = [ctx.compute_device(d) for d in rows]
    return {"total": total, "page": page, "page_size": page_size, "items": items}


@router.get("/devices/{device_id}")
def get_device_detail(device_id: int, db: Session = Depends(get_db)):
    device = db.query(StorageDevice).filter(StorageDevice.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="存储设备不存在")
    ctx = load_storage_context(db)
    res = ctx.compute_device(device)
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
        for a in ctx.adjustments.get(device.standard_id or "", [])
    ]
    return res


@router.put("/devices/{device_id}")
def update_device(device_id: int, req: DeviceUpdate, db: Session = Depends(get_db)):
    device = db.query(StorageDevice).filter(StorageDevice.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="存储设备不存在")
    before = _snapshot_prices(db)
    data = req.model_dump(exclude_unset=True)
    if "template_id" in data and data["template_id"]:
        tpl = db.query(StoragePricingTemplate).filter(StoragePricingTemplate.template_id == data["template_id"]).first()
        if not tpl:
            raise HTTPException(status_code=400, detail=f"模板 {data['template_id']} 不存在")
        device.storage_family = tpl.family
    for k, v in data.items():
        setattr(device, k, v)
    db.commit()
    after = _snapshot_prices(db)
    ctx = load_storage_context(db)
    return {"item": ctx.compute_device(device), "impact": _diff_impact(before, after)}


@router.post("/devices/{device_id}/simulate")
def simulate_device_quote(device_id: int, req: SimulateRequest, db: Session = Depends(get_db)):
    device = db.query(StorageDevice).filter(StorageDevice.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="存储设备不存在")
    ctx = load_storage_context(db)
    extra: List[Dict[str, Any]] = [a.model_dump() for a in req.adjustments]
    return ctx.compute_device(device, extra_adjustments=extra)


@router.post("/devices/{device_id}/adjustments")
def add_device_adjustment(device_id: int, req: AdjustmentCreate, db: Session = Depends(get_db)):
    device = db.query(StorageDevice).filter(StorageDevice.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="存储设备不存在")
    adj = StorageDeviceAdjustment(
        standard_id=device.standard_id,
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
    return get_device_detail(device_id, db)


@router.delete("/adjustments/{adj_id}")
def delete_device_adjustment(adj_id: int, db: Session = Depends(get_db)):
    adj = db.query(StorageDeviceAdjustment).filter(StorageDeviceAdjustment.id == adj_id).first()
    if not adj:
        raise HTTPException(status_code=404, detail="调整记录不存在")
    std_id = adj.standard_id
    db.delete(adj)
    db.commit()
    dev = db.query(StorageDevice).filter(StorageDevice.standard_id == std_id).first()
    return get_device_detail(dev.id, db) if dev else {"deleted": adj_id}


@router.get("/export")
def export_workbook(db: Session = Depends(get_db)):
    """实时导出当前存储定价模型工作簿（8 张表）。"""
    ctx = load_storage_context(db)
    devices = db.query(StorageDevice).order_by(StorageDevice.seq_no, StorageDevice.id).all()
    computed = [ctx.compute_device(d) for d in devices]

    wb = openpyxl.Workbook()
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(bold=True, color="FFFFFF")

    def style_header(ws):
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.freeze_panes = "A2"

    ws_p = wb.active
    ws_p.title = "推算规则"
    ws_p.append(["分组", "参数名", "说明", "单价/数值(元)", "备注"])
    for p in ctx.param_rows:
        ws_p.append([p.section, p.name, p.label, ctx.params.get(p.name), p.note])
    style_header(ws_p)

    ws_pt = wb.create_sheet("部件库")
    ws_pt.append(["部件PN", "部件类", "说明", "乘品牌系数", "单价(元)", "公式", "价格性质", "来源说明"])
    for pt in db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order).all():
        ws_pt.append([pt.pn, pt.part_class, pt.description, "是" if pt.apply_brand_coef else "否", ctx.part_prices.get(pt.pn), pt.price_formula, pt.price_nature, pt.price_source])
    style_header(ws_pt)

    ws_br = wb.create_sheet("品牌系数")
    ws_br.append(["厂商", "梯队", "底座品牌系数", "说明"])
    for br in db.query(StoragePricingBrand).order_by(StoragePricingBrand.sort_order).all():
        ws_br.append([br.manufacturer, br.tier_label, br.coefficient, br.note])
    style_header(ws_br)

    ws_t = wb.create_sheet("标准配置模板")
    ws_t.append(["模板ID", "报价族", "模板名称", "标准配置说明", "标准配置锚价(元)", "满配参考锚价(元)"])
    for t in db.query(StoragePricingTemplate).order_by(StoragePricingTemplate.sort_order).all():
        a = ctx.compute_template_anchor(t.template_id, 1.0)
        ws_t.append([t.template_id, t.family, t.name, t.standard_config, a["standard_price"], a["full_price"]])
    style_header(ws_t)

    ws_d = wb.create_sheet("存储设备清单")
    ws_d.append(["标准ID", "厂商", "设备系列", "设备型号", "原三级分类", "新报价族", "模板ID", "标配控制器数", "官方最大控数", "品牌系数", "原整机价(元)", "标准配置参考价(元)", "满配参考价(元)", "标配/原价比值", "状态"])
    for d, c in zip(devices, computed):
        ws_d.append([d.standard_id, d.manufacturer, d.series, d.model, d.category_3, c["storage_family"], c["template_id"], c.get("controller_qty"), c.get("max_controllers"), c["brand_coef"], c["original_price"], c["standard_price"], c["full_price"], c["price_ratio"], "已归档" if d.is_archived else "生效"])
    style_header(ws_d)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = quote("存储设备定价模型.xlsx")
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )

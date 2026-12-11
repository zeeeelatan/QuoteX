"""存储设备定价模型与存储设备库 API 路由（与服务器定价模型模块对齐，支持全量编辑与联动调价）。"""
from collections import Counter, defaultdict
import io
import json
import statistics
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceAdjustment,
    StorageDeviceBom,
    StoragePricingBom,
    StoragePricingBrand,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.pricing_formula import FormulaError, apply_value_or_formula
from app.storage_pricing.defaults import (
    assert_param_mutable,
    ensure_storage_defaults,
    validate_param_formula,
)
from app.storage_pricing.engine import load_storage_context
from app.storage_pricing.exporter import export_workbook as export_storage_workbook
from app.storage_pricing.importer import import_workbook as import_storage_workbook

router = APIRouter(prefix="/api/storage-pricing", tags=["存储设备定价模型"])


class SimulateAdjustmentItem(BaseModel):
    action: str  # 改数量 / 替换 / 新增 / 移除
    pn: Optional[str] = None
    new_pn: Optional[str] = None
    qty: Optional[float] = None


class SimulateRequest(BaseModel):
    adjustments: List[SimulateAdjustmentItem] = []


class ParamUpdate(BaseModel):
    name: Optional[str] = None
    label: Optional[str] = None
    section: Optional[str] = None
    value: Optional[float] = None
    formula: Optional[str] = None
    note: Optional[str] = None
    sort_order: Optional[int] = None
    is_section: Optional[bool] = None


class ParamCreate(BaseModel):
    name: Optional[str] = None
    label: Optional[str] = None
    section: Optional[str] = None
    value: Optional[float] = None
    formula: Optional[str] = None
    note: Optional[str] = None
    is_section: bool = False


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
    rack_units: Optional[float] = None
    max_drives: Optional[float] = None
    port_count: Optional[float] = None
    cache_gb: Optional[float] = None
    media_type: Optional[str] = None
    port_speed_gb: Optional[float] = None
    tape_max_drives: Optional[float] = None
    tape_max_slots: Optional[float] = None
    lto_gen: Optional[str] = None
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


class DeviceBomRowIn(BaseModel):
    pn: str
    qty: float = 1.0
    full_qty: Optional[float] = None
    is_scalable: bool = False
    note: Optional[str] = None


class DeviceBomSaveRequest(BaseModel):
    rows: List[DeviceBomRowIn]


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


def _prepare_params(db: Session):
    ensure_storage_defaults(db)
    db.commit()
    return load_storage_context(db)


@router.get("/summary")
def get_summary(db: Session = Depends(get_db)):
    ctx = _prepare_params(db)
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
    ctx = _prepare_params(db)
    usage = ctx.name_usage()
    return [ctx.param_out(p, usage) for p in ctx.param_rows]


@router.post("/params")
def create_param(req: ParamCreate, db: Session = Depends(get_db)):
    data = apply_value_or_formula(req.model_dump(exclude_unset=True))
    is_section = bool(data.get("is_section"))
    name = (data.get("name") or "").strip() or None
    data["name"] = name
    if not is_section and not name:
        raise HTTPException(status_code=400, detail="参数名称不能为空")
    if name and db.query(StoragePricingParam).filter(StoragePricingParam.name == name).first():
        raise HTTPException(status_code=400, detail=f"{name} 已存在")
    ctx = load_storage_context(db)
    try:
        validate_param_formula(ctx, data.get("formula"), name)
    except FormulaError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    last = db.query(StoragePricingParam).order_by(StoragePricingParam.sort_order.desc()).first()
    data.setdefault("sort_order", (last.sort_order if last else 0) + 1)
    before = _snapshot_prices(db)
    row = StoragePricingParam(**{k: v for k, v in data.items() if k in {
        "name", "label", "section", "value", "formula", "note", "sort_order", "is_section",
    }})
    db.add(row)
    db.commit()
    db.refresh(row)
    after = _snapshot_prices(db)
    ctx = load_storage_context(db)
    return {"item": ctx.param_out(row), "impact": _diff_impact(before, after)}


@router.put("/params/{param_id}")
def update_param(param_id: int, req: ParamUpdate, db: Session = Depends(get_db)):
    row = db.query(StoragePricingParam).filter(StoragePricingParam.id == param_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="参数不存在")
    data = apply_value_or_formula(req.model_dump(exclude_unset=True))
    if "name" in data:
        new_name = (data["name"] or "").strip() or None
        data["name"] = new_name
        if not row.is_section and not new_name:
            raise HTTPException(status_code=400, detail="参数名称不能为空")
        if new_name and (row.name or "").upper() != new_name.upper():
            ctx = load_storage_context(db)
            try:
                assert_param_mutable(ctx, row.name, "改名")
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            dup = db.query(StoragePricingParam).filter(
                StoragePricingParam.name == new_name, StoragePricingParam.id != param_id,
            ).first()
            if dup:
                raise HTTPException(status_code=400, detail=f"{new_name} 已存在")
    formula = data["formula"] if "formula" in data else row.formula
    self_name = data["name"] if "name" in data else row.name
    try:
        validate_param_formula(load_storage_context(db), formula, self_name)
    except FormulaError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    before = _snapshot_prices(db)
    for k, v in data.items():
        setattr(row, k, v)
    db.commit()
    after = _snapshot_prices(db)
    ctx = load_storage_context(db)
    return {"item": ctx.param_out(row), "impact": _diff_impact(before, after)}


@router.delete("/params/{param_id}")
def delete_param(param_id: int, db: Session = Depends(get_db)):
    row = db.query(StoragePricingParam).filter(StoragePricingParam.id == param_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="参数不存在")
    if row.name and not row.is_section:
        try:
            assert_param_mutable(load_storage_context(db), row.name, "删除")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    before = _snapshot_prices(db)
    db.delete(row)
    db.commit()
    after = _snapshot_prices(db)
    return {"id": param_id, "impact": _diff_impact(before, after)}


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
    data = apply_value_or_formula(req.model_dump(exclude_unset=True),
                                  value_key="price_value", formula_key="price_formula")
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



STORAGE_DEVICE_FACETS = [
    "manufacturer",
    "storage_family",
    "category_3",
    "series",
    "template_id",
    "verify_status",
    "spec_status",
    "rack_units",
    "max_drives",
    "max_controllers",
]
_STORAGE_FACET_COLS = {
    "manufacturer": StorageDevice.manufacturer,
    "storage_family": StorageDevice.storage_family,
    "category_3": StorageDevice.category_3,
    "series": StorageDevice.series,
    "template_id": StorageDevice.template_id,
    "verify_status": StorageDevice.verify_status,
    "rack_units": StorageDevice.rack_units,
    "max_drives": StorageDevice.max_drives,
    "max_controllers": StorageDevice.max_controllers,
}
_NUMERIC_FACETS = {"rack_units", "max_drives", "max_controllers"}


def _facet_str(value: Any) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    return str(value).strip()


def _parse_device_filters(raw: Optional[str]) -> Dict[str, List[str]]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        k: [str(x) for x in v]
        for k, v in data.items()
        if k in STORAGE_DEVICE_FACETS and isinstance(v, list) and v
    }


def _merge_legacy_filters(
    filters: Dict[str, List[str]],
    family: Optional[str],
    template_id: Optional[str],
    manufacturer: Optional[str],
) -> Dict[str, List[str]]:
    out = dict(filters)
    if family and "storage_family" not in out:
        out["storage_family"] = [family]
    if template_id and "template_id" not in out:
        out["template_id"] = [template_id]
    if manufacturer and "manufacturer" not in out:
        out["manufacturer"] = [manufacturer]
    return out


def _coerce_facet_values(key: str, vals: List[str]) -> List[Any]:
    if key not in _NUMERIC_FACETS:
        return vals
    out: List[Any] = []
    for v in vals:
        try:
            out.append(float(v))
        except (TypeError, ValueError):
            continue
    return out


def _apply_storage_device_filters(
    query,
    *,
    filters: Dict[str, List[str]],
    keyword: Optional[str],
    include_archived: bool,
    skip: Optional[str] = None,
):
    if not include_archived:
        query = query.filter(StorageDevice.is_archived == False)
    for key, vals in filters.items():
        if key == skip:
            continue
        if key == "spec_status":
            clauses = []
            if "已映射" in vals:
                clauses.append(StorageDevice.spec_product_id.isnot(None))
            if "未映射" in vals:
                clauses.append(StorageDevice.spec_product_id.is_(None))
            query = query.filter(or_(*clauses) if clauses else StorageDevice.id == -1)
            continue
        col = _STORAGE_FACET_COLS.get(key)
        if col is None:
            continue
        coerced = _coerce_facet_values(key, vals)
        if not coerced:
            query = query.filter(StorageDevice.id == -1)
            continue
        query = query.filter(col.in_(coerced))
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                StorageDevice.model.ilike(like),
                StorageDevice.series.ilike(like),
                StorageDevice.manufacturer.ilike(like),
                StorageDevice.standard_id.ilike(like),
            )
        )
    return query


def _facet_label(key: str, value: str, template_names: Dict[str, str]) -> Optional[str]:
    if key == "template_id" and value in template_names:
        return f"{value} · {template_names[value]}"
    if key == "rack_units":
        return f"{value}U"
    if key == "max_drives":
        return f"{value} 盘"
    if key == "max_controllers":
        return f"{value} 控"
    return None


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
    filters = _merge_legacy_filters(_parse_device_filters(field_filters), family, template_id, manufacturer)
    query = _apply_storage_device_filters(
        db.query(StorageDevice),
        filters=filters,
        keyword=keyword or q,
        include_archived=include_archived,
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




@router.get("/devices/facets")
def device_facets(
    q: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    family: Optional[str] = Query(None),
    template_id: Optional[str] = Query(None),
    manufacturer: Optional[str] = Query(None),
    field_filters: Optional[str] = Query(None),
    include_archived: bool = Query(False),
    db: Session = Depends(get_db),
):
    """聚合筛选边栏选项与计数；计数会随其它已选条件变化，不计当前分组自身。不计算设备价格。"""
    filters = _merge_legacy_filters(_parse_device_filters(field_filters), family, template_id, manufacturer)
    kw = keyword or q
    template_names = {
        t.template_id: t.name
        for t in db.query(StoragePricingTemplate.template_id, StoragePricingTemplate.name).all()
    }
    out: Dict[str, List[Dict[str, Any]]] = {}
    for key in STORAGE_DEVICE_FACETS:
        if key == "spec_status":
            base = _apply_storage_device_filters(
                db.query(StorageDevice),
                filters=filters,
                keyword=kw,
                include_archived=include_archived,
                skip=key,
            )
            mapped = base.filter(StorageDevice.spec_product_id.isnot(None)).count()
            unmapped = base.filter(StorageDevice.spec_product_id.is_(None)).count()
            items = []
            if mapped:
                items.append({"value": "已映射", "count": mapped})
            if unmapped:
                items.append({"value": "未映射", "count": unmapped})
            out[key] = items
            continue
        col = _STORAGE_FACET_COLS[key]
        query = _apply_storage_device_filters(
            db.query(col, func.count(StorageDevice.id)),
            filters=filters,
            keyword=kw,
            include_archived=include_archived,
            skip=key,
        )
        query = query.filter(col.isnot(None))
        if key not in _NUMERIC_FACETS:
            query = query.filter(col != "")
        rows = (
            query.group_by(col)
            .order_by(func.count(StorageDevice.id).desc(), col)
            .all()
        )
        items = []
        for value, count in rows:
            val = _facet_str(value)
            if not val:
                continue
            item: Dict[str, Any] = {"value": val, "count": count}
            label = _facet_label(key, val, template_names)
            if label:
                item["label"] = label
            items.append(item)
        out[key] = items
    return out


def _norm(text: Optional[str]) -> str:
    return (text or "").strip().lower()


_DEF_FIELD_NAMES = ("官方规格原文摘要", "官方产品定义", "产品定义", "产品简介", "产品概述")
_LIFE_FIELD_MAP = {
    "release_date": ("发布日期", "上市日期", "release date", "announced"),
    "is_discontinued": ("是否停产", "停产状态"),
    "eos_date": ("停产日期", "end of sale", "end-of-sale"),
    "eosl_date": ("停保日期", "end of service", "end-of-support", "eosl"),
    "third_party": ("支持三方维保", "三方维保"),
    "third_party_note": ("三方维保说明",),
    "lifecycle_status": ("生命周期状态", "生命周期"),
}
_LIMIT_FIELD_NAMES = (
    "控制器/引擎数", "本机盘位数与规格", "介质类型", "机架高度(U)/形态",
    "maximum number of disks", "types of front-end ports", "type of back-end ports",
    "supported storage", "architecture", "processor", "缓存", "cache size", "system cache",
)
_SOURCE_LEVEL_NAMES = ("来源分级",)


def _first_field(fields, names) -> Optional[str]:
    want = [_norm(n) for n in names]
    for f in fields:
        key = _norm(getattr(f, "field_name", None))
        val = (getattr(f, "field_value", None) or "").strip()
        if not val:
            continue
        if any(key == w or w in key for w in want):
            return val
    return None


def _collect_limit_fields(fields) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    seen = set()
    want = [_norm(n) for n in _LIMIT_FIELD_NAMES]
    for f in fields:
        name = (getattr(f, "field_name", None) or "").strip()
        val = (getattr(f, "field_value", None) or "").strip()
        if not name or not val:
            continue
        key = _norm(name)
        if key in seen:
            continue
        if any(key == w or w in key for w in want):
            seen.add(key)
            rows.append({"label": name, "value": val})
    return rows


def _enrich_device_detail(db: Session, device: StorageDevice, res: Dict[str, Any]) -> Dict[str, Any]:
    """装配型号详情展示字段：只读取已有设备列与规格库，不改计价口径。"""
    res["source_row"] = device.source_row
    res["original_remark"] = device.original_remark
    res["spec_match_method"] = device.spec_match_method
    res.setdefault("official_definition", None)
    res.setdefault("lifecycle_status", None)
    res.setdefault("release_date", None)
    res.setdefault("is_discontinued", None)
    res.setdefault("eos_date", None)
    res.setdefault("eosl_date", None)
    res.setdefault("third_party", None)
    res.setdefault("third_party_note", None)
    res.setdefault("source_url", None)
    res.setdefault("source_level", None)
    res.setdefault("spec", None)
    res.setdefault("spec_limit_fields", [])

    spec_id = device.spec_product_id
    if not spec_id:
        return res
    product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).first()
    if not product:
        return res
    fields = (
        db.query(DeviceSpecField)
        .filter(DeviceSpecField.product_id == product.id)
        .order_by(DeviceSpecField.sort_order, DeviceSpecField.id)
        .all()
    )
    res["spec"] = {
        "id": product.id,
        "field_count": product.field_count,
        "collection_result": product.collection_result,
        "site": product.site,
        "page_url": product.page_url,
        "collect_date": product.collect_date,
        "source": product.source,
    }
    res["source_url"] = product.page_url
    res["official_definition"] = _first_field(fields, _DEF_FIELD_NAMES)
    res["source_level"] = _first_field(fields, _SOURCE_LEVEL_NAMES)
    for dest, names in _LIFE_FIELD_MAP.items():
        res[dest] = _first_field(fields, names)
    res["spec_limit_fields"] = _collect_limit_fields(fields)
    return res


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
    res["device_bom"] = [
        {
            "id": b.id,
            "pn": b.pn,
            "qty": b.qty,
            "full_qty": b.full_qty if b.full_qty is not None else b.qty,
            "is_scalable": bool(b.is_scalable),
            "note": b.note or "",
        }
        for b in ctx.device_boms.get(device.standard_id or "", [])
    ]
    return _enrich_device_detail(db, device, res)


@router.post("/devices/{device_id}/bom/init-from-template")
def init_device_bom_from_template(device_id: int, db: Session = Depends(get_db)):
    """从当前模板（含有效数量）拷贝生成该型号的自有标准/满配 BOM，拷贝后不再受模板改动覆盖。"""
    device = db.query(StorageDevice).filter(StorageDevice.id == device_id).first()
    if not device or not device.standard_id:
        raise HTTPException(status_code=404, detail="存储设备不存在")
    existing = db.query(StorageDeviceBom).filter(StorageDeviceBom.standard_id == device.standard_id).count()
    if existing > 0:
        raise HTTPException(status_code=400, detail="该型号已存在自有 BOM，请直接编辑")
    ctx = load_storage_context(db)
    computed = ctx.compute_device(device)
    lines = computed.get("bom_lines") or []
    if not lines:
        raise HTTPException(status_code=400, detail="当前无可用模板 BOM 行可拷贝")
    for idx, line in enumerate(lines, start=1):
        db.add(StorageDeviceBom(
            standard_id=device.standard_id,
            sort_order=idx,
            pn=line["pn"],
            qty=float(line.get("qty") or 0.0),
            full_qty=float(line.get("full_qty") if line.get("full_qty") is not None else (line.get("qty") or 0.0)),
            is_scalable=bool(line.get("is_scalable")),
            note=line.get("sizing_rule") or f"拷贝自模板 {device.template_id or ''}".strip(),
        ))
    db.commit()
    return get_device_detail(device_id, db)


@router.put("/devices/{device_id}/bom")
def save_device_bom(device_id: int, req: DeviceBomSaveRequest, db: Session = Depends(get_db)):
    """保存该型号的自有标准配置与满配 BOM（D-067 第二步）。"""
    device = db.query(StorageDevice).filter(StorageDevice.id == device_id).first()
    if not device or not device.standard_id:
        raise HTTPException(status_code=404, detail="存储设备不存在")
    if not req.rows:
        raise HTTPException(status_code=400, detail="型号自有 BOM 至少需要 1 行部件")
    valid_pns = {pn for (pn,) in db.query(StoragePricingPart.pn).all()}
    for r in req.rows:
        if r.pn not in valid_pns:
            raise HTTPException(status_code=400, detail=f"部件库不存在 PN: {r.pn}")
        if r.qty < 0:
            raise HTTPException(status_code=400, detail=f"部件 {r.pn} 标配数量不能为负")
        fq = r.full_qty if r.full_qty is not None else r.qty
        if fq < r.qty:
            raise HTTPException(status_code=400, detail=f"部件 {r.pn} 满配数量({fq})不能小于标配数量({r.qty})")

    db.query(StorageDeviceBom).filter(StorageDeviceBom.standard_id == device.standard_id).delete()
    for idx, r in enumerate(req.rows, start=1):
        db.add(StorageDeviceBom(
            standard_id=device.standard_id,
            sort_order=idx,
            pn=r.pn,
            qty=float(r.qty),
            full_qty=float(r.full_qty if r.full_qty is not None else r.qty),
            is_scalable=bool(r.is_scalable),
            note=(r.note or "").strip() or None,
        ))
    db.commit()
    return get_device_detail(device_id, db)


@router.delete("/devices/{device_id}/bom")
def clear_device_bom(device_id: int, db: Session = Depends(get_db)):
    """清空型号自有 BOM，回退到标准配置模板兜底。"""
    device = db.query(StorageDevice).filter(StorageDevice.id == device_id).first()
    if not device or not device.standard_id:
        raise HTTPException(status_code=404, detail="存储设备不存在")
    db.query(StorageDeviceBom).filter(StorageDeviceBom.standard_id == device.standard_id).delete()
    db.commit()
    return get_device_detail(device_id, db)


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



@router.put("/adjustments/{adj_id}")
def update_device_adjustment(adj_id: int, req: AdjustmentCreate, db: Session = Depends(get_db)):
    adj = db.query(StorageDeviceAdjustment).filter(StorageDeviceAdjustment.id == adj_id).first()
    if not adj:
        raise HTTPException(status_code=404, detail="调整记录不存在")
    adj.action = req.action
    adj.pn = req.pn
    adj.new_pn = req.new_pn
    adj.qty = req.qty
    adj.reason = req.reason
    adj.operator = req.operator
    db.commit()
    dev = db.query(StorageDevice).filter(StorageDevice.standard_id == adj.standard_id).first()
    return get_device_detail(dev.id, db) if dev else {"item": {"id": adj_id}}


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
    """导出可联动的存储定价工作簿（推算规则定义 Excel 名称，金额列为公式）。"""
    _prepare_params(db)
    buf = io.BytesIO(export_storage_workbook(db))
    buf.seek(0)
    filename = quote("存储设备定价模型.xlsx")
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.post("/import")
async def import_workbook(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """按工作簿回传更新推算规则与部件库，不清空存储设备库。"""
    payload = await file.read()
    try:
        stats = import_storage_workbook(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    return stats

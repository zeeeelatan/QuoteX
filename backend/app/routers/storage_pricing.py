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
from app.models.pricing_catalog import DeviceOptionGroup, PartPriceEvidence
from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceOption,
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
from app.storage_pricing.layers import (
    LAYERS,
    StorageLayerError,
    load_param_defs,
    spec_name,
)
from app.storage_pricing.options import (
    DOMAIN_STORAGE,
    SELECT_TYPES,
    load_option_groups,
    validate_option_rows,
)

router = APIRouter(prefix="/api/storage-pricing", tags=["存储设备定价模型"])

ADJUSTMENT_RETIRED = "型号逐行调整已停用（D-068）：型号个性化请编辑型号配置器的可选件。"
DEVICE_BOM_RETIRED = "型号 BOM 已由型号配置器取代（D-069），请用 /devices/{id}/options 维护可选件；旧表只读保留。"


def _commit(db: Session) -> None:
    """提交并把两层约束违规转成 400，整次写入回滚。"""
    try:
        db.commit()
    except StorageLayerError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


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
    layer: Optional[str] = None
    spec_pn: Optional[str] = None
    brand: Optional[str] = None
    attrs: Optional[Dict[str, Any]] = None
    price_evidence_id: Optional[int] = None
    spare_evidence_id: Optional[int] = None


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
    tape_module_max_drives: Optional[float] = None
    tape_module_max_slots: Optional[float] = None
    lto_gen: Optional[str] = None
    controller_count: Optional[float] = None
    max_controllers: Optional[float] = None
    controller_basis: Optional[str] = None
    generation_coef: Optional[float] = None
    generation_basis: Optional[str] = None
    is_archived: Optional[bool] = None
    archive_reason: Optional[str] = None
    bom_complete: Optional[bool] = None


class DeviceOptionIn(BaseModel):
    option_group: str
    select_type: Optional[str] = None
    pn: str
    is_default: bool = False
    default_qty: float = 0.0
    max_qty: Optional[float] = None
    sort_order: Optional[int] = None
    note: Optional[str] = None


class DeviceOptionSaveRequest(BaseModel):
    options: List[DeviceOptionIn]


class OptionGroupIn(BaseModel):
    name: Optional[str] = None
    select_type: Optional[str] = None
    part_classes: Optional[List[str]] = None
    sort_order: Optional[int] = None
    note: Optional[str] = None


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
    _commit(db)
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
    _commit(db)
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
    _commit(db)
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
    _commit(db)
    after = _snapshot_prices(db)
    return {"id": param_id, "impact": _diff_impact(before, after)}


def _part_out(pt: StoragePricingPart, ctx, defs, child_counts: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
    return {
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
        "layer": pt.layer,
        "spec_pn": pt.spec_pn,
        "brand": pt.brand,
        "attrs": pt.attrs or {},
        "spec_name": spec_name(pt.part_class, pt.attrs, defs.get(pt.part_class or "", [])),
        "child_count": (child_counts or {}).get(pt.pn, 0),
        "price_evidence_id": pt.price_evidence_id,
        "spare_evidence_id": pt.spare_evidence_id,
    }


@router.get("/part-class-params")
def list_part_class_params(db: Session = Depends(get_db)):
    """类别参数定义：前端按此渲染与校验部件的类别参数。"""
    _prepare_params(db)
    defs = load_param_defs(db)
    return {
        "layers": list(LAYERS),
        "classes": {cls: [d.to_dict() for d in rows] for cls, rows in defs.items()},
    }


@router.get("/parts")
def list_parts(db: Session = Depends(get_db)):
    ctx = load_storage_context(db)
    defs = load_param_defs(db)
    rows = db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order, StoragePricingPart.id).all()
    child_counts = Counter(pt.spec_pn for pt in rows if pt.spec_pn)
    return [_part_out(pt, ctx, defs, child_counts) for pt in rows]


@router.put("/parts/{part_id}")
def update_part(part_id: int, req: PartUpdate, db: Session = Depends(get_db)):
    pt = db.query(StoragePricingPart).filter(StoragePricingPart.id == part_id).first()
    if not pt:
        raise HTTPException(status_code=404, detail="部件不存在")
    before = _snapshot_prices(db)
    data = apply_value_or_formula(req.model_dump(exclude_unset=True),
                                  value_key="price_value", formula_key="price_formula")
    for key in ("spec_pn", "brand", "layer"):
        if key in data and isinstance(data[key], str):
            data[key] = data[key].strip() or None
    for k, v in data.items():
        setattr(pt, k, v)
    _commit(db)
    after = _snapshot_prices(db)
    ctx = load_storage_context(db)
    children = db.query(StoragePricingPart).filter(StoragePricingPart.spec_pn == pt.pn).count()
    item = _part_out(pt, ctx, load_param_defs(db), {pt.pn: children})
    return {"item": item, "impact": _diff_impact(before, after)}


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
    _commit(db)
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
    _commit(db)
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
    _commit(db)
    after = _snapshot_prices(db)
    return {"id": b.id, "impact": _diff_impact(before, after)}


@router.delete("/boms/{bom_id}")
def delete_bom(bom_id: int, db: Session = Depends(get_db)):
    b = db.query(StoragePricingBom).filter(StoragePricingBom.id == bom_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="BOM 行不存在")
    before = _snapshot_prices(db)
    db.delete(b)
    _commit(db)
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
    _commit(db)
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
    res["template_quote"] = _template_quote(ctx, device)
    res["configurator"] = ctx.configurator_view(device)
    return _enrich_device_detail(db, device, res)


_TEMPLATE_QUOTE_KEYS = (
    "template_id", "template_name", "standard_config", "brand_coef", "standard_price", "standard_exact",
    "full_price", "full_exact", "base_price", "generic_price", "price_basis", "formula_error",
    "controller_qty", "controller_full_qty", "bom_lines",
)


def _template_quote(ctx, device: StorageDevice) -> Optional[Dict[str, Any]]:
    """该型号按标准配置模板（含自动推算）得出的标配 / 满配价，不受配置器影响。"""
    if not device.template_id or device.template_id not in ctx.templates or device.is_archived:
        return None
    tpl = ctx.compute_device(device, force_template=True)
    return {k: tpl.get(k) for k in _TEMPLATE_QUOTE_KEYS}


def _device_or_404(db: Session, device_id: int) -> StorageDevice:
    device = db.query(StorageDevice).filter(StorageDevice.id == device_id).first()
    if not device or not device.standard_id:
        raise HTTPException(status_code=404, detail="存储设备不存在")
    return device


@router.post("/devices/{device_id}/bom/init-from-template")
def init_device_bom_from_template(device_id: int):
    """已停用：模板 BOM 只含规格件，配置器只能引用具体件或独有件，不能整份拷贝。"""
    raise HTTPException(
        status_code=410,
        detail="模板 BOM 只含规格件，不能拷贝为配置器可选件；请为型号添加具体件或独有件。",
    )


@router.put("/devices/{device_id}/bom")
def save_device_bom(device_id: int):
    raise HTTPException(status_code=410, detail=DEVICE_BOM_RETIRED)


@router.delete("/devices/{device_id}/bom")
def clear_device_bom(device_id: int):
    raise HTTPException(status_code=410, detail=DEVICE_BOM_RETIRED)


@router.put("/devices/{device_id}/options")
def save_device_options(device_id: int, req: DeviceOptionSaveRequest, db: Session = Depends(get_db)):
    """整体保存该型号配置器的可选件；违反 D-068 层级约束或单选 / 数量规则时直接拒绝。"""
    device = _device_or_404(db, device_id)
    if not req.options:
        raise HTTPException(status_code=400, detail="配置器至少需要 1 个可选件；要恢复模板兜底请用清空")
    parts = {p.pn: p for p in db.query(StoragePricingPart).all()}
    try:
        rows = validate_option_rows([o.model_dump() for o in req.options], load_option_groups(db), parts.get)
    except StorageLayerError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.query(StorageDeviceOption).filter(StorageDeviceOption.standard_id == device.standard_id).delete()
    for r in rows:
        db.add(StorageDeviceOption(standard_id=device.standard_id, **r))
    _commit(db)
    return get_device_detail(device_id, db)


@router.delete("/devices/{device_id}/options")
def clear_device_options(device_id: int, db: Session = Depends(get_db)):
    """清空型号配置器，整单回退到标准配置模板兜底。"""
    device = _device_or_404(db, device_id)
    db.query(StorageDeviceOption).filter(StorageDeviceOption.standard_id == device.standard_id).delete()
    _commit(db)
    return get_device_detail(device_id, db)


def _group_out(g: DeviceOptionGroup, used: Dict[str, int]) -> Dict[str, Any]:
    return {
        "id": g.id,
        "domain": g.domain,
        "name": g.name,
        "select_type": g.select_type,
        "part_classes": list(g.part_classes or []),
        "sort_order": g.sort_order,
        "note": g.note,
        "option_count": used.get(g.name, 0),
    }


def _group_usage(db: Session) -> Dict[str, int]:
    return dict(
        db.query(StorageDeviceOption.option_group, func.count(StorageDeviceOption.id))
        .group_by(StorageDeviceOption.option_group)
        .all()
    )


@router.get("/option-groups")
def list_option_groups(db: Session = Depends(get_db)):
    """存储配置器的选项组字典。"""
    used = _group_usage(db)
    return [_group_out(g, used) for g in load_option_groups(db)]


def _check_group_fields(req: OptionGroupIn) -> None:
    if req.select_type is not None and req.select_type not in SELECT_TYPES:
        raise HTTPException(status_code=400, detail=f"选项类型只能是 {'/'.join(SELECT_TYPES)}")
    if req.name is not None and not req.name.strip():
        raise HTTPException(status_code=400, detail="选项组名称不能为空")


@router.post("/option-groups")
def create_option_group(req: OptionGroupIn, db: Session = Depends(get_db)):
    _check_group_fields(req)
    if not req.name or not req.select_type:
        raise HTTPException(status_code=400, detail="新增选项组需填写名称与选项类型")
    name = req.name.strip()
    if db.query(DeviceOptionGroup).filter(DeviceOptionGroup.domain == DOMAIN_STORAGE, DeviceOptionGroup.name == name).first():
        raise HTTPException(status_code=400, detail=f"选项组「{name}」已存在")
    max_sort = db.query(func.max(DeviceOptionGroup.sort_order)).filter(DeviceOptionGroup.domain == DOMAIN_STORAGE).scalar() or 0
    g = DeviceOptionGroup(
        domain=DOMAIN_STORAGE, name=name, select_type=req.select_type,
        part_classes=list(req.part_classes or []),
        sort_order=req.sort_order if req.sort_order is not None else max_sort + 10,
        note=(req.note or "").strip() or None,
    )
    db.add(g)
    _commit(db)
    return _group_out(g, {})


@router.put("/option-groups/{group_id}")
def update_option_group(group_id: int, req: OptionGroupIn, db: Session = Depends(get_db)):
    g = db.query(DeviceOptionGroup).filter(DeviceOptionGroup.id == group_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="选项组不存在")
    _check_group_fields(req)
    used = _group_usage(db)
    in_use = used.get(g.name, 0)
    data = req.model_dump(exclude_unset=True)
    if in_use and "name" in data and data["name"].strip() != g.name:
        raise HTTPException(status_code=400, detail=f"选项组「{g.name}」已有 {in_use} 个可选件在用，不能改名")
    if in_use and "select_type" in data and data["select_type"] != g.select_type:
        raise HTTPException(status_code=400, detail=f"选项组「{g.name}」已有 {in_use} 个可选件在用，不能改选项类型")
    for k, v in data.items():
        if k == "name":
            v = v.strip()
        elif k == "part_classes":
            v = list(v or [])
        elif k == "note":
            v = (v or "").strip() or None
        setattr(g, k, v)
    _commit(db)
    return _group_out(g, used)


@router.delete("/option-groups/{group_id}")
def delete_option_group(group_id: int, db: Session = Depends(get_db)):
    g = db.query(DeviceOptionGroup).filter(DeviceOptionGroup.id == group_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="选项组不存在")
    in_use = _group_usage(db).get(g.name, 0)
    if in_use:
        raise HTTPException(status_code=400, detail=f"选项组「{g.name}」已有 {in_use} 个可选件在用，不能删除")
    db.delete(g)
    _commit(db)
    return {"id": group_id}


@router.get("/price-evidence")
def list_price_evidence(pn: Optional[str] = Query(None), db: Session = Depends(get_db)):
    """存储部件的价格证据（只读；采价写库由脚本完成）。"""
    q = db.query(PartPriceEvidence).filter(PartPriceEvidence.domain == DOMAIN_STORAGE)
    if pn:
        q = q.filter(PartPriceEvidence.pn == pn)
    cols = [c.name for c in PartPriceEvidence.__table__.columns]
    return [
        {c: (v.isoformat() if hasattr(v, "isoformat") else v) for c in cols for v in [getattr(e, c)]}
        for e in q.order_by(PartPriceEvidence.pn, PartPriceEvidence.id).all()
    ]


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
    _commit(db)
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
def add_device_adjustment(device_id: int):
    raise HTTPException(status_code=410, detail=ADJUSTMENT_RETIRED)


@router.put("/adjustments/{adj_id}")
def update_device_adjustment(adj_id: int):
    raise HTTPException(status_code=410, detail=ADJUSTMENT_RETIRED)


@router.delete("/adjustments/{adj_id}")
def delete_device_adjustment(adj_id: int):
    raise HTTPException(status_code=410, detail=ADJUSTMENT_RETIRED)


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
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    _commit(db)
    return stats

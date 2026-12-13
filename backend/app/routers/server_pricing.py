"""服务器定价模型 + 主机设备库 API。"""
from __future__ import annotations

import io
import json
from collections import Counter
from datetime import date
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine, get_db
from app.models.device_spec import DeviceSpecProduct
from app.models.server_pricing import (
    ServerChassisFamily, ServerDevice, ServerDeviceAdjustment, ServerDeviceImage, ServerPricingAnchorLog, ServerPricingBom,
    ServerPricingBrand, ServerPricingCpuMap, ServerPricingFieldNote, ServerPricingFrame, ServerPricingParam,
    ServerPricingPart, ServerPricingTemplate,
)
from app.server_pricing import anchoring, configuration, frame, images
from app.server_pricing.calibration import ConfigPricer, load_intel_rcp
from app.server_pricing.chassis import CHASSIS_CLASSES, compatible as chassis_compatible, full_box_spec, slot_width
from app.server_pricing.engine import (
    MANUAL_PRICING, FormulaError, PricingContext, evaluate, formula_names, normalize_formula, price_snapshot,
)
from app.server_pricing.exporter import export_workbook
from app.server_pricing.importer import TIERS, import_workbook, map_specs, normalize_existing
from app.server_pricing.first_pass_review import read_profile

router = APIRouter(prefix="/server-pricing", tags=["服务器定价模型"])


def _ensure_schema():
    """补列并整理存量数据（报价性质、档次合并、新参数）；表尚未创建时跳过。"""
    try:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE server_pricing_part ADD COLUMN IF NOT EXISTS price_nature VARCHAR(32)"))
            conn.execute(text("ALTER TABLE server_pricing_bom ADD COLUMN IF NOT EXISTS qty_rule VARCHAR(32)"))
            conn.execute(text("ALTER TABLE server_device ADD COLUMN IF NOT EXISTS generation_basis VARCHAR(32)"))
            conn.execute(text("ALTER TABLE server_device ADD COLUMN IF NOT EXISTS node_slots DOUBLE PRECISION"))
            conn.execute(text("ALTER TABLE server_device ADD COLUMN IF NOT EXISTS chassis_family VARCHAR(64)"))
            conn.execute(text("ALTER TABLE server_device ADD COLUMN IF NOT EXISTS chassis_note TEXT"))
            for col, typ in (("spare_value", "DOUBLE PRECISION"), ("spare_formula", "TEXT"),
                             ("spare_nature", "VARCHAR(32)"), ("spare_source", "TEXT"), ("spare_date", "VARCHAR(32)")):
                conn.execute(text(f"ALTER TABLE server_pricing_part ADD COLUMN IF NOT EXISTS {col} {typ}"))
        ServerPricingAnchorLog.__table__.create(bind=engine, checkfirst=True)
        ServerDeviceAdjustment.__table__.create(bind=engine, checkfirst=True)
        ServerDeviceImage.__table__.create(bind=engine, checkfirst=True)
        ServerChassisFamily.__table__.create(bind=engine, checkfirst=True)
        db = SessionLocal()
        try:
            normalize_existing(db)
            db.flush()
            configuration.migrate_cpu_overrides(db, build_context(db))
            db.commit()
        finally:
            db.close()
    except Exception:
        pass



def build_context(db: Session) -> PricingContext:
    return PricingContext(
        params=db.query(ServerPricingParam).order_by(ServerPricingParam.sort_order).all(),
        parts=db.query(ServerPricingPart).order_by(ServerPricingPart.sort_order).all(),
        cpu_maps=db.query(ServerPricingCpuMap).order_by(ServerPricingCpuMap.sort_order).all(),
        templates=db.query(ServerPricingTemplate).order_by(ServerPricingTemplate.sort_order).all(),
        boms=db.query(ServerPricingBom).order_by(ServerPricingBom.sort_order).all(),
        brands=db.query(ServerPricingBrand).order_by(ServerPricingBrand.sort_order).all(),
        adjustments=db.query(ServerDeviceAdjustment).order_by(ServerDeviceAdjustment.id).all(),
    )


_ensure_schema()


def _columns(obj, fields) -> Dict[str, Any]:
    out = {}
    for f in fields:
        v = getattr(obj, f)
        out[f] = v.isoformat() if isinstance(v, date) else v
    return out


# ---------------- 各 sheet 的序列化 ----------------

PARAM_FIELDS = ["id", "sort_order", "is_section", "section", "name", "label", "value", "formula", "note"]
PART_FIELDS = ["id", "sort_order", "pn", "alias", "part_class", "part_subclass", "exclusion_flag",
               "description", "key_param", "price_value", "price_formula", "price_type",
               "price_nature", "price_source", "price_date", "remark",
               "spare_value", "spare_formula", "spare_nature", "spare_source", "spare_date",
               "price_evidence_id", "spare_evidence_id"]
CPU_FIELDS = ["id", "sort_order", "socket", "generation", "tier", "pn", "qty"]
TPL_FIELDS = ["id", "sort_order", "template_id", "form", "socket", "base_generation", "evidence",
              "direct_models", "unit", "standard_config", "base_value", "base_formula", "note"]
BOM_FIELDS = ["id", "sort_order", "template_id", "pn", "qty", "qty_rule"]
FRAME_FIELDS = ["id", "sort_order", "frame_id", "node_template", "tier", "generation", "node_count",
                "frame_price_value", "frame_price_formula", "note"]
NOTE_FIELDS = ["id", "sort_order", "field", "location", "value_range", "reason"]
BRAND_FIELDS = ["id", "sort_order", "manufacturer", "coefficient", "comparable_groups", "note"]


def _param_out(ctx: PricingContext, p, usage: Dict[str, int]):
    row = _columns(p, PARAM_FIELDS)
    if p.is_section:
        return row
    val, err = ctx.param_value(p)
    row.update(computed=val, error=err, refs=_safe_names(p.formula),
               used_by=usage.get((p.name or "").upper(), 0))
    return row


def _part_out(ctx: PricingContext, p, usage: Dict[str, int]):
    row = _columns(p, PART_FIELDS)
    val, err = ctx.part_value(p)
    row.update(computed=val, raw_price=ctx.raw_part_price(p), conversion=ctx.conversion(p.price_nature),
               spare_computed=ctx.spare_price(p),
               error=err, refs=_safe_names(p.price_formula) + _safe_names(p.spare_formula),
               used_by=usage.get((p.alias or "").upper(), 0))
    return row


def _cpu_out(ctx: PricingContext, c):
    row = _columns(c, CPU_FIELDS)
    price = ctx.part_price(c.pn)
    row.update(key=f"{c.socket}|{c.generation}|{c.tier}", unit_price=price,
               subtotal=None if price is None or c.qty is None else price * c.qty,
               part_found=c.pn in ctx._parts)
    return row


def _tpl_out(ctx: PricingContext, t, device_counts: Dict[str, int]):
    row = _columns(t, TPL_FIELDS)
    amt = ctx.template_amounts(t.template_id)
    row.update(base_computed=amt.base, memory=amt.memory, disk=amt.disk, raid=amt.raid, gpu=amt.gpu,
               other=amt.other, ssd=amt.ssd, std_dimms=amt.std_dimms, std_drives=amt.std_drives, error=amt.error,
               refs=_safe_names(t.base_formula), device_count=device_counts.get(t.template_id, 0))
    return row


def _bom_out(ctx: PricingContext, b):
    row = _columns(b, BOM_FIELDS)
    row.update(ctx.bom_line(b))
    return row


def _frame_out(ctx: PricingContext, f):
    row = _columns(f, FRAME_FIELDS)
    row.update(ctx.compute_frame(f))
    return row


def _safe_names(text) -> List[str]:
    try:
        return formula_names(text)
    except FormulaError:
        return []


def _name_usage(ctx: PricingContext) -> Dict[str, int]:
    """每个名称被多少条公式引用（推算规则、部件库、模板、整框）。"""
    counter: Counter = Counter()
    texts = [p.formula for p in ctx.params] + [p.price_formula for p in ctx.parts] \
        + [t.base_formula for t in ctx.templates]
    for t in texts:
        for n in _safe_names(t):
            counter[n] += 1
    return counter


# ---------------- 资源注册 ----------------

class Resource:
    def __init__(self, model, fields, editable, serialize: Callable, required=(), formula_fields=(),
                 numeric=(), unique=None):
        self.model = model
        self.fields = fields
        self.editable = editable
        self.serialize = serialize
        self.required = required
        self.formula_fields = formula_fields
        self.numeric = numeric
        self.unique = unique


def _ser_param(ctx, rows, db):
    usage = _name_usage(ctx)
    return [_param_out(ctx, r, usage) for r in rows]


def _ser_part(ctx, rows, db):
    usage = _name_usage(ctx)
    return [_part_out(ctx, r, usage) for r in rows]


def _ser_tpl(ctx, rows, db):
    counts = Counter(
        t for (t,) in db.query(ServerDevice.template_id).filter(ServerDevice.is_archived.is_(False)).all() if t
    )
    return [_tpl_out(ctx, r, counts) for r in rows]


RESOURCES: Dict[str, Resource] = {
    "params": Resource(
        ServerPricingParam, PARAM_FIELDS,
        ["sort_order", "is_section", "section", "name", "label", "value", "formula", "note"],
        _ser_param, formula_fields=("formula",), numeric=("value",), unique="name",
    ),
    "parts": Resource(
        ServerPricingPart, PART_FIELDS,
        ["sort_order", "pn", "alias", "part_class", "part_subclass", "exclusion_flag", "description",
         "key_param", "price_value", "price_formula", "price_type", "price_nature", "price_source", "price_date",
         "remark", "spare_value", "spare_formula", "spare_nature", "spare_source", "spare_date",
         "price_evidence_id", "spare_evidence_id"],
        _ser_part, required=("pn",), formula_fields=("price_formula", "spare_formula"),
        numeric=("price_value", "spare_value", "price_evidence_id", "spare_evidence_id"), unique="pn",
    ),
    "cpu-maps": Resource(
        ServerPricingCpuMap, CPU_FIELDS, ["sort_order", "socket", "generation", "tier", "pn", "qty"],
        lambda ctx, rows, db: [_cpu_out(ctx, r) for r in rows],
        required=("socket", "generation", "tier"), numeric=("qty",),
    ),
    "templates": Resource(
        ServerPricingTemplate, TPL_FIELDS,
        ["sort_order", "template_id", "form", "socket", "base_generation", "evidence", "direct_models",
         "unit", "standard_config", "base_value", "base_formula", "note"],
        _ser_tpl, required=("template_id",), formula_fields=("base_formula",), numeric=("base_value",),
        unique="template_id",
    ),
    "boms": Resource(
        ServerPricingBom, BOM_FIELDS, ["sort_order", "template_id", "pn", "qty", "qty_rule"],
        lambda ctx, rows, db: [_bom_out(ctx, r) for r in rows],
        required=("template_id", "pn"), numeric=("qty",),
    ),
    "frames": Resource(
        ServerPricingFrame, FRAME_FIELDS,
        ["sort_order", "frame_id", "node_template", "tier", "generation", "node_count",
         "frame_price_value", "frame_price_formula", "note"],
        lambda ctx, rows, db: [_frame_out(ctx, r) for r in rows],
        required=("frame_id",), formula_fields=("frame_price_formula",),
        numeric=("node_count", "frame_price_value"), unique="frame_id",
    ),
    "field-notes": Resource(
        ServerPricingFieldNote, NOTE_FIELDS, ["sort_order", "field", "location", "value_range", "reason"],
        lambda ctx, rows, db: [_columns(r, NOTE_FIELDS) for r in rows], required=("field",),
    ),
    "brands": Resource(
        ServerPricingBrand, BRAND_FIELDS, ["sort_order", "manufacturer", "coefficient", "comparable_groups", "note"],
        lambda ctx, rows, db: [_columns(r, BRAND_FIELDS) for r in rows],
        required=("manufacturer",), numeric=("coefficient", "comparable_groups"), unique="manufacturer",
    ),
}


def _resource(name: str) -> Resource:
    res = RESOURCES.get(name)
    if res is None:
        raise HTTPException(status_code=404, detail=f"未知模块 {name}")
    return res


def _clean_payload(res: Resource, payload: Dict[str, Any]) -> Dict[str, Any]:
    data = {}
    for k, v in payload.items():
        if k not in res.editable:
            continue
        if isinstance(v, str):
            v = v.strip()
            if v == "":
                v = None
        if k in res.numeric and v is not None:
            try:
                v = float(v)
                if k == "comparable_groups":
                    v = int(v)
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail=f"{k} 必须是数字")
        if k in res.formula_fields:
            v = normalize_formula(v)
            if v is not None:
                v = "=" + v
        data[k] = v
    return data


def _check_formulas(db: Session, res: Resource, obj) -> None:
    """用落库前的数据重新构建上下文，确认公式能算出结果（含循环引用检测）。"""
    db.flush()
    ctx = build_context(db)
    try:
        if res.model is ServerPricingParam and not obj.is_section:
            known = set(ctx.known_names())
            for n in _safe_names(obj.formula):
                if n not in known:
                    raise FormulaError(f"未知名称 {n}")
            ctx.symbol(obj.name)
        elif res.model is ServerPricingPart:
            if normalize_formula(obj.price_formula):
                known = set(ctx.known_names())
                for n in formula_names(obj.price_formula):
                    if n not in known:
                        raise FormulaError(f"未知名称 {n}")
            ctx.part_price(obj.pn, strict=True)
            if obj.alias:
                ctx.symbol(obj.alias)
            if normalize_formula(obj.spare_formula):
                evaluate(obj.spare_formula, ctx.symbol)
        elif res.model is ServerPricingTemplate:
            amt = ctx.template_amounts(obj.template_id)
            if amt and amt.error:
                raise FormulaError(amt.error)
        elif res.model is ServerPricingFrame:
            out = ctx.compute_frame(obj)
            if out["error"]:
                raise FormulaError(out["error"])
    except FormulaError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


def _impact(before: Dict[int, Optional[float]], after: Dict[int, Optional[float]]) -> Dict[str, Any]:
    changed = 0
    delta = 0.0
    for k, a in after.items():
        b = before.get(k)
        if (a or 0) != (b or 0):
            changed += 1
            delta += (a or 0) - (b or 0)
    return {"changed_devices": changed, "total_delta": round(delta, 2)}


def _mutate_with_impact(db: Session, res: Resource, apply: Callable[[], Any]) -> Dict[str, Any]:
    devices = db.query(ServerDevice).filter(ServerDevice.is_archived.is_(False)).all()
    before = price_snapshot(build_context(db), devices)
    obj = apply()
    if obj is not None:
        _check_formulas(db, res, obj)
    db.commit()
    after = price_snapshot(
        build_context(db),
        db.query(ServerDevice).filter(ServerDevice.is_archived.is_(False)).all(),
    )
    return {"id": getattr(obj, "id", None), "impact": _impact(before, after)}


# ---------------- 概览 / 导入 ----------------

@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    counts = {name: db.query(res.model).count() for name, res in RESOURCES.items()}
    counts["params"] = db.query(ServerPricingParam).filter(ServerPricingParam.is_section.is_(False)).count()
    counts["devices"] = db.query(ServerDevice).filter(ServerDevice.is_archived.is_(False)).count()
    counts["devices_archived"] = db.query(ServerDevice).filter(ServerDevice.is_archived.is_(True)).count()
    ctx = build_context(db)
    return {"counts": counts, "names": ctx.known_names()}


@router.post("/import")
async def import_excel(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not (file.filename or "").lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 工作簿")
    content = await file.read()
    try:
        stats = import_workbook(db, content)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "导入完成", "stats": stats}


@router.get("/export")
def export_excel(db: Session = Depends(get_db)):
    content = export_workbook(db)
    filename = quote(f"主机设备定价模型-{date.today():%Y%m%d}.xlsx")
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.post("/devices/remap-specs")
def remap_specs(db: Session = Depends(get_db)):
    stats = map_specs(db)
    db.commit()
    return stats


# ---------------- 主机设备库 ----------------

DEVICE_FIELDS = [
    "id", "seq_no", "standard_id", "manufacturer", "series", "model", "alias", "scenario",
    "category_1", "category_2", "category_3", "machine_class", "template_id", "tier", "generation",
    "rack_units", "device_grade", "original_price", "verify_status", "correction_note", "source_row",
    "original_remark", "sales_scope", "same_platform", "machine_type", "release_date", "date_basis",
    "eos_date", "eosl_date", "third_party", "third_party_note", "cpu_sockets", "memory_slots",
    "max_drives", "node_slots", "cpu_tdp", "source_url", "official_definition", "image_url", "cpu_pn_override",
    "cpu_qty_override", "spec_product_id", "spec_match_method", "generation_basis", "generation_coef",
    "chassis_family", "chassis_note", "is_archived", "archive_reason",
]
# 指定 CPU 改由型号层调整维护（阶段 5），两列只保留读取；归档字段允许编辑以便回滚
DEVICE_EDITABLE = [f for f in DEVICE_FIELDS
                   if f not in ("id", "spec_product_id", "spec_match_method", "cpu_pn_override", "cpu_qty_override")]
DEVICE_NUMERIC = {"seq_no", "rack_units", "original_price", "cpu_sockets", "memory_slots", "max_drives",
                  "node_slots", "cpu_tdp", "generation_coef"}
DEVICE_FACETS = ["manufacturer", "series", "machine_class", "machine_type", "category_3", "tier",
                 "lifecycle_status", "third_party", "price_status", "confidence", "price_basis",
                 "price_deviation", "template_id", "spec_status", "generation_basis", "config_adjusted", "chassis_family"]
SEARCH_FIELDS = ["standard_id", "manufacturer", "series", "model", "alias", "machine_type",
                 "official_definition", "machine_class", "config_type_id"]


def _device_row(ctx: PricingContext, d) -> Dict[str, Any]:
    row = _columns(d, DEVICE_FIELDS)
    row.update(ctx.compute_device(d))
    row["spec_status"] = "已映射" if d.spec_product_id else "未映射"
    row["image_thumb_url"] = images.thumb_of(d.image_url)
    return row


def _all_device_rows(db: Session, *, include_archived: bool = False) -> List[Dict[str, Any]]:
    ctx = build_context(db)
    query = db.query(ServerDevice)
    if not include_archived:
        query = query.filter(ServerDevice.is_archived.is_(False))
    devices = query.order_by(ServerDevice.seq_no, ServerDevice.id).all()
    return [_device_row(ctx, d) for d in devices]


def _parse_filters(raw: Optional[str]) -> Dict[str, List[str]]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: [str(x) for x in v] for k, v in data.items()
            if k in DEVICE_FACETS and isinstance(v, list) and v}


def _matches(row, keyword: str, filters: Dict[str, List[str]], skip: Optional[str] = None) -> bool:
    for k, vals in filters.items():
        if k == skip:
            continue
        if str(row.get(k) if row.get(k) is not None else "") not in vals:
            return False
    if keyword:
        hay = " ".join(str(row.get(f) or "") for f in SEARCH_FIELDS).lower()
        return all(tok in hay for tok in keyword.lower().split())
    return True


@router.get("/devices")
def list_devices(
    keyword: str = "",
    field_filters: Optional[str] = None,
    include_archived: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=200),
    sort: str = "seq_no",
    order: str = "asc",
    db: Session = Depends(get_db),
):
    filters = _parse_filters(field_filters)
    rows = [r for r in _all_device_rows(db, include_archived=include_archived)
            if _matches(r, keyword.strip(), filters)]
    if rows and sort in rows[0]:
        none_rows = [r for r in rows if r.get(sort) is None]
        some = [r for r in rows if r.get(sort) is not None]
        some.sort(key=lambda r: (r[sort] if isinstance(r[sort], (int, float)) else str(r[sort])),
                  reverse=(order == "desc"))
        rows = some + none_rows
    total = len(rows)
    start = (page - 1) * page_size
    return {"items": rows[start:start + page_size], "total": total, "page": page, "page_size": page_size}


@router.get("/devices/facets")
def device_facets(
    keyword: str = "",
    field_filters: Optional[str] = None,
    include_archived: bool = Query(False),
    db: Session = Depends(get_db),
):
    filters = _parse_filters(field_filters)
    rows = _all_device_rows(db, include_archived=include_archived)
    out = {}
    for facet in DEVICE_FACETS:
        c: Counter = Counter()
        for r in rows:
            if _matches(r, keyword.strip(), filters, skip=facet):
                c[r.get(facet) if r.get(facet) is not None else ""] += 1
        out[facet] = [{"value": k, "count": v} for k, v in c.most_common() if k != ""]
    return out


@router.get("/devices/stats")
def device_stats(include_archived: bool = Query(False), db: Session = Depends(get_db)):
    rows = _all_device_rows(db, include_archived=include_archived)
    archived = db.query(ServerDevice).filter(ServerDevice.is_archived.is_(True)).count()
    return {
        "total": len(rows),
        "archived": archived,
        "manufacturers": len({r["manufacturer"] for r in rows}),
        "anchored": sum(1 for r in rows if r["anchor_price"] is not None),
        "spec_mapped": sum(1 for r in rows if r["spec_product_id"]),
        "with_image": sum(1 for r in rows if r["image_url"]),
        "in_sale": sum(1 for r in rows if r["lifecycle_status"] == "在售"),
        "deviation": sum(1 for r in rows if r["price_deviation"] in ("偏高", "偏低")),
        "manual_pricing": sum(1 for r in rows if r["price_status"] == MANUAL_PRICING),
    }


def _chassis_compat(db: Session, ctx: PricingContext, d) -> Optional[Dict[str, Any]]:
    """机箱家族兼容关系（D-063）：刀片 / 节点给出可用机箱，机箱给出可插刀片 / 节点。"""
    if not d.chassis_family:
        return None
    fam = db.query(ServerChassisFamily).filter_by(name=d.chassis_family).first()
    is_chassis = d.machine_class in CHASSIS_CLASSES
    peers, peer_devices = [], []
    for p in (db.query(ServerDevice).filter(
            ServerDevice.chassis_family == d.chassis_family,
            ServerDevice.id != d.id,
            ServerDevice.is_archived.is_(False),
    ).order_by(ServerDevice.model)):
        if (p.machine_class in CHASSIS_CLASSES) == is_chassis:
            continue
        member, chassis = (p.model, d.model) if is_chassis else (d.model, p.model)
        if not chassis_compatible(d.chassis_family, member, chassis):
            continue
        res = ctx.compute_device(p, with_lines=False)
        peer_devices.append(p)
        peers.append({"id": p.id, "standard_id": p.standard_id, "manufacturer": p.manufacturer, "model": p.model,
                      "machine_class": p.machine_class, "chassis_note": p.chassis_note,
                      "node_slots": p.node_slots, "slot_width": slot_width(p.chassis_note, p.template_id),
                      "reference_price": res.get("reference_price"), "confidence": res.get("confidence")})
    return {"family": d.chassis_family, "chassis_type": fam.chassis_type if fam else None,
            "note": fam.note if fam else None, "basis": fam.basis if fam else None,
            "role": "机箱" if is_chassis else "刀片 / 节点", "device_note": d.chassis_note, "peers": peers,
            "price_includes_nodes": full_box_spec(d.manufacturer, d.model, d.machine_class) is not None,
            "slot_width": None if is_chassis else slot_width(d.chassis_note, d.template_id),
            "module_types": list(frame.MODULE_TYPES), "module_parts": [
                {"pn": p.pn, "type": p.part_subclass, "name": p.description, "price": ctx.part_price(p.pn)}
                for p in frame.family_modules(ctx, d.chassis_family)],
            "example": frame.example_for(ctx, d, peer_devices)}


@router.get("/devices/{device_id}")
def device_detail(device_id: int, db: Session = Depends(get_db)):
    d = db.get(ServerDevice, device_id)
    if d is None:
        raise HTTPException(status_code=404, detail="设备不存在")
    ctx = build_context(db)
    row = _device_row(ctx, d)
    tpl = ctx._templates.get(d.template_id or "")
    row["template"] = None
    if tpl is not None:
        amt = ctx.template_amounts(tpl.template_id)
        row["template"] = {
            **_columns(tpl, TPL_FIELDS), "base_computed": amt.base, "memory": amt.memory,
            "disk": amt.disk, "raid": amt.raid, "gpu": amt.gpu, "other": amt.other, "std_dimms": amt.std_dimms,
            "std_drives": amt.std_drives,
            "bom": [{**_columns(b, BOM_FIELDS), **ctx.bom_line(b)} for b in ctx._bom_by_tpl.get(tpl.template_id, [])],
        }
    row["spec"] = None
    row["spec_review"] = None
    if d.spec_product_id:
        s = db.get(DeviceSpecProduct, d.spec_product_id)
        if s is not None:
            row["spec_review"] = read_profile(s.fields)
            row["spec"] = {"id": s.id, "product_code": s.product_code, "manufacturer": s.manufacturer,
                           "series": s.series, "model": s.model, "collection_result": s.collection_result,
                           "field_count": s.field_count, "page_url": s.page_url}
    row["chassis_compat"] = _chassis_compat(db, ctx, d)
    row["images"] = []
    if d.standard_id:
        for im in (db.query(ServerDeviceImage).filter_by(standard_id=d.standard_id)
                   .order_by(ServerDeviceImage.seq)):
            row["images"].append({
                "seq": im.seq, "is_main": im.is_main, "view": im.view, "width": im.width, "height": im.height,
                "url": images.image_url("detail", im.file_name), "thumb_url": images.image_url("thumb", im.file_name),
                "source_level": im.source_level, "source_type": im.source_type, "source_site": im.source_site,
                "source_page_url": im.source_page_url, "match_level": im.match_level, "match_note": im.match_note,
                "watermark": im.watermark, "collected_date": im.collected_date,
            })
    return row


@router.get("/images/{size}/{standard_id}/{name}")
def device_image(size: str, standard_id: str, name: str):
    path = images.resolve(size, standard_id, name)
    if path is None:
        raise HTTPException(status_code=404, detail="图片不存在")
    return FileResponse(path=str(path), headers={"Cache-Control": "public, max-age=86400"})


@router.put("/devices/{device_id}")
def update_device(device_id: int, payload: Dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    d = db.get(ServerDevice, device_id)
    if d is None:
        raise HTTPException(status_code=404, detail="设备不存在")
    before = build_context(db).compute_device(d)["corrected_price"]
    for k, v in payload.items():
        if k not in DEVICE_EDITABLE:
            continue
        if isinstance(v, str):
            v = v.strip() or None
        if k == "is_archived" and v is not None:
            if isinstance(v, str):
                v = v.strip().lower() in ("1", "true", "yes", "y", "是")
            else:
                v = bool(v)
        if k in DEVICE_NUMERIC and v is not None:
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail=f"{k} 必须是数字")
            if k == "seq_no":
                v = int(v)
        if k in ("eos_date", "eosl_date") and v is not None:
            try:
                v = date.fromisoformat(str(v)[:10])
            except ValueError:
                raise HTTPException(status_code=400, detail=f"{k} 日期格式应为 YYYY-MM-DD")
        if k in ("manufacturer", "model") and not v:
            raise HTTPException(status_code=400, detail="厂商和型号不能为空")
        if k == "tier" and v is not None and v not in TIERS:
            raise HTTPException(status_code=400, detail="档次只能是 " + " / ".join(TIERS))
        if k == "standard_id" and v != d.standard_id:
            if not v:
                raise HTTPException(status_code=400, detail="标准ID不能为空（型号配置按标准ID关联）")
            if db.query(ServerDevice).filter(ServerDevice.standard_id == v, ServerDevice.id != d.id).first():
                raise HTTPException(status_code=400, detail=f"标准ID {v} 已存在")
            db.query(ServerDeviceAdjustment).filter_by(standard_id=d.standard_id).update({"standard_id": v})
        setattr(d, k, v)
    db.commit()
    ctx = build_context(db)
    after = ctx.compute_device(d)["corrected_price"]
    return {"item": _device_row(ctx, d),
            "impact": {"changed_devices": int((after or 0) != (before or 0)),
                       "total_delta": round((after or 0) - (before or 0), 2)}}


# ---------------- 配置类型与型号配置（阶段 5，D-040） ----------------

def _devices(db: Session) -> List[ServerDevice]:
    return (
        db.query(ServerDevice)
        .filter(ServerDevice.is_archived.is_(False))
        .order_by(ServerDevice.seq_no, ServerDevice.id)
        .all()
    )


@router.get("/config-types")
def list_config_types(db: Session = Depends(get_db)):
    return configuration.config_types(build_context(db), _devices(db))


@router.get("/config-types/{cfg_id}")
def config_type_detail(cfg_id: str, db: Session = Depends(get_db)):
    out = configuration.config_type_detail(build_context(db), _devices(db), cfg_id)
    if out is None:
        raise HTTPException(status_code=404, detail=f"配置类型 {cfg_id} 没有设备引用")
    return out


def _get_device(db: Session, device_id: int) -> ServerDevice:
    d = db.get(ServerDevice, device_id)
    if d is None:
        raise HTTPException(status_code=404, detail="设备不存在")
    if not d.standard_id:
        raise HTTPException(status_code=400, detail="设备缺少标准ID，不能维护型号配置")
    return d


@router.get("/devices/{device_id}/config")
def device_config(device_id: int, db: Session = Depends(get_db)):
    d = _get_device(db, device_id)
    out = build_context(db).compute_device(d, with_lines=True)
    rows = db.query(ServerDeviceAdjustment).filter_by(standard_id=d.standard_id).order_by(ServerDeviceAdjustment.id)
    out["adjustment_rows"] = [configuration.adjustment_out(a) for a in rows]
    return out


def _save_adjustment(db: Session, d: ServerDevice, obj: ServerDeviceAdjustment, is_new: bool):
    ctx = build_context(db)
    before = ctx.compute_device(d)["corrected_price"]
    proposed = [a for a in ctx._adjust.get(d.standard_id, []) if a.id != obj.id] + [obj]
    errors = configuration.check_model_adjustments(ctx, d, proposed, obj)
    if errors:
        db.rollback()
        raise HTTPException(status_code=400, detail="；".join(errors))
    warnings = configuration.model_warnings(ctx, d, {"action": obj.action, "pn": obj.pn, "new_pn": obj.new_pn})
    if is_new:
        db.add(obj)
    db.commit()
    ctx = build_context(db)
    after = ctx.compute_device(d)["corrected_price"]
    return {"item": configuration.adjustment_out(obj), "warnings": warnings,
            "impact": {"changed_devices": int((after or 0) != (before or 0)),
                       "total_delta": round((after or 0) - (before or 0), 2)}}


@router.post("/devices/{device_id}/adjustments")
def create_adjustment(device_id: int, payload: Dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    d = _get_device(db, device_id)
    try:
        data = configuration.clean_adjustment(payload)
    except configuration.AdjustmentError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    obj = ServerDeviceAdjustment(standard_id=d.standard_id, **data)
    return _save_adjustment(db, d, obj, is_new=True)


@router.put("/devices/{device_id}/adjustments/{adj_id}")
def update_adjustment(device_id: int, adj_id: int, payload: Dict[str, Any] = Body(...),
                      db: Session = Depends(get_db)):
    d = _get_device(db, device_id)
    obj = db.get(ServerDeviceAdjustment, adj_id)
    if obj is None or obj.standard_id != d.standard_id:
        raise HTTPException(status_code=404, detail="调整不存在")
    try:
        data = configuration.clean_adjustment(payload)
    except configuration.AdjustmentError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    for k, v in data.items():
        setattr(obj, k, v)
    return _save_adjustment(db, d, obj, is_new=False)


@router.delete("/devices/{device_id}/adjustments/{adj_id}")
def delete_adjustment(device_id: int, adj_id: int, db: Session = Depends(get_db)):
    d = _get_device(db, device_id)
    obj = db.get(ServerDeviceAdjustment, adj_id)
    if obj is None or obj.standard_id != d.standard_id:
        raise HTTPException(status_code=404, detail="调整不存在")
    before = build_context(db).compute_device(d)["corrected_price"]
    db.delete(obj)
    db.commit()
    after = build_context(db).compute_device(d)["corrected_price"]
    return {"impact": {"changed_devices": int((after or 0) != (before or 0)),
                       "total_delta": round((after or 0) - (before or 0), 2)}}


_RCP_CACHE: Dict[str, Any] = {}


def _pricer(ctx: PricingContext) -> ConfigPricer:
    if "rcp" not in _RCP_CACHE:
        try:
            _RCP_CACHE["rcp"] = load_intel_rcp(anchoring._latest(anchoring.RCP_GLOB))
        except Exception:
            _RCP_CACHE["rcp"] = {}
    return ConfigPricer(ctx, _RCP_CACHE["rcp"])


@router.post("/devices/{device_id}/quote")
def quote_device(device_id: int, payload: Dict[str, Any] = Body(default={}), db: Session = Depends(get_db)):
    """报价实际配置试算：只警告不阻断，不保存。"""
    d = _get_device(db, device_id)
    ctx = build_context(db)
    out = configuration.quote_price(ctx, d, adjustments=payload.get("adjustments"),
                                    text=payload.get("text"), pricer=_pricer(ctx))
    out.pop("model", None)
    out.pop("quote", None)
    return out


@router.post("/frames/compose")
def compose_frame(payload: Dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    """整框试算（D-064）：机箱 × 台数 + 刀片 / 节点 + 互联模块；只计算不保存。

    payload：{chassis_id, chassis_qty?, members: [{id, qty}], modules?: [{type | pn, qty}]}；modules 省略时按家族默认。
    """
    chassis = _get_device(db, int(payload.get("chassis_id") or 0))
    members = []
    for m in payload.get("members") or []:
        members.append((_get_device(db, int(m.get("id") or 0)), float(m.get("qty") or 0)))
    ctx = build_context(db)
    try:
        return frame.compose(ctx, chassis, members, payload.get("modules"), int(payload.get("chassis_qty") or 1))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------- 底座锚定检查（D-049） ----------------

def _anchor_call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except anchoring.AnchorError as exc:
        db = args[0]
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/anchor/check")
def anchor_check(db: Session = Depends(get_db)):
    return _anchor_call(anchoring.check, db, build_context)


@router.post("/anchor/apply")
def anchor_apply(payload: Dict[str, Any] = Body(default={}), db: Session = Depends(get_db)):
    return _anchor_call(anchoring.apply, db, build_context, note=(payload or {}).get("note"))


@router.post("/anchor/ignore")
def anchor_ignore(payload: Dict[str, Any] = Body(default={}), db: Session = Depends(get_db)):
    return _anchor_call(anchoring.ignore, db, build_context, note=(payload or {}).get("note"))


# ---------------- 定价模型各 sheet 通用 CRUD ----------------

@router.get("/{resource}")
def list_resource(resource: str, db: Session = Depends(get_db)):
    res = _resource(resource)
    rows = db.query(res.model).order_by(res.model.sort_order, res.model.id).all()
    ctx = build_context(db)
    return res.serialize(ctx, rows, db)


@router.post("/{resource}")
def create_resource(resource: str, payload: Dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    res = _resource(resource)
    data = _clean_payload(res, payload)
    for f in res.required:
        if not data.get(f):
            raise HTTPException(status_code=400, detail=f"{f} 不能为空")
    if res.unique and data.get(res.unique):
        col = getattr(res.model, res.unique)
        if db.query(res.model).filter(col == data[res.unique]).first():
            raise HTTPException(status_code=400, detail=f"{data[res.unique]} 已存在")
    if data.get("sort_order") is None:
        last = db.query(res.model).order_by(res.model.sort_order.desc()).first()
        data["sort_order"] = (last.sort_order if last else 0) + 1

    def apply():
        obj = res.model(**data)
        if res.model is ServerPricingParam and not obj.is_section and not obj.name:
            raise HTTPException(status_code=400, detail="参数名称不能为空")
        db.add(obj)
        return obj

    return _mutate_with_impact(db, res, apply)


@router.put("/{resource}/{item_id}")
def update_resource(resource: str, item_id: int, payload: Dict[str, Any] = Body(...),
                    db: Session = Depends(get_db)):
    res = _resource(resource)
    obj = db.get(res.model, item_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    data = _clean_payload(res, payload)
    for f in res.required:
        if f in data and not data[f]:
            raise HTTPException(status_code=400, detail=f"{f} 不能为空")
    if res.unique and data.get(res.unique):
        col = getattr(res.model, res.unique)
        dup = db.query(res.model).filter(col == data[res.unique], res.model.id != item_id).first()
        if dup:
            raise HTTPException(status_code=400, detail=f"{data[res.unique]} 已存在")
    name_attr = {ServerPricingParam: "name", ServerPricingPart: "alias"}.get(res.model)
    if name_attr and name_attr in data:
        old = getattr(obj, name_attr)
        if old and (data[name_attr] or "").upper() != old.upper():
            used = _name_usage(build_context(db)).get(old.upper())
            if used:
                raise HTTPException(status_code=400, detail=f"{old} 仍被 {used} 条公式引用，不能改名")

    def apply():
        for k, v in data.items():
            setattr(obj, k, v)
        return obj

    return _mutate_with_impact(db, res, apply)


@router.delete("/{resource}/{item_id}")
def delete_resource(resource: str, item_id: int, db: Session = Depends(get_db)):
    res = _resource(resource)
    obj = db.get(res.model, item_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    if res.model is ServerPricingParam and obj.name and not obj.is_section:
        usage = _name_usage(build_context(db))
        if usage.get(obj.name.upper()):
            raise HTTPException(status_code=400, detail=f"{obj.name} 仍被 {usage[obj.name.upper()]} 条公式引用，不能删除")
    if res.model is ServerPricingPart and obj.alias:
        usage = _name_usage(build_context(db))
        if usage.get(obj.alias.upper()):
            raise HTTPException(status_code=400, detail=f"{obj.alias} 仍被公式引用，不能删除")

    def apply():
        db.delete(obj)
        return None

    return _mutate_with_impact(db, res, apply)

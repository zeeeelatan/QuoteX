"""官网规格采集数据查询 API"""
from __future__ import annotations

import json
from collections import defaultdict
from typing import Optional, List, Dict, Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.device_spec_files import has_pdf, resolve_pdf
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField
from app.schemas.device_spec import (
    DeviceSpecListOut,
    DeviceSpecProductOut,
    DeviceSpecProductDetailOut,
    DeviceSpecFieldOut,
    DeviceSpecFacetsOut,
    DeviceSpecStatsOut,
)

router = APIRouter(prefix="/device-specs", tags=["设备规格库"])

FILTERABLE = {
    "device_category": DeviceSpecProduct.device_category,
    "collection_result": DeviceSpecProduct.collection_result,
    "manufacturer": DeviceSpecProduct.manufacturer,
    "series": DeviceSpecProduct.series,
    "batch": DeviceSpecProduct.batch,
    "site": DeviceSpecProduct.site,
    "channel_type": DeviceSpecProduct.channel_type,
    "collect_date": DeviceSpecProduct.collect_date,
    "source": DeviceSpecProduct.source,
    "product_code": DeviceSpecProduct.product_code,
    "model": DeviceSpecProduct.model,
}


def _parse_filters(field_filters: Optional[str]) -> Dict[str, List[str]]:
    if not field_filters:
        return {}
    try:
        raw = json.loads(field_filters)
    except (TypeError, json.JSONDecodeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, List[str]] = {}
    for key, values in raw.items():
        if key not in FILTERABLE:
            continue
        if isinstance(values, list) and values:
            out[key] = [str(v) for v in values if v is not None and str(v).strip() != ""]
    return out


def _apply_filters(q, keyword: Optional[str], filters: Dict[str, List[str]], exclude: Optional[str] = None):
    if keyword:
        like = f"%{keyword.strip()}%"
        q = q.filter(or_(
            DeviceSpecProduct.model.ilike(like),
            DeviceSpecProduct.manufacturer.ilike(like),
            DeviceSpecProduct.series.ilike(like),
            DeviceSpecProduct.product_code.ilike(like),
            DeviceSpecProduct.batch.ilike(like),
        ))
    for key, values in filters.items():
        if exclude and key == exclude:
            continue
        col = FILTERABLE.get(key)
        if col is not None and values:
            q = q.filter(col.in_(values))
    return q


def _product_out(product: DeviceSpecProduct) -> DeviceSpecProductOut:
    base = DeviceSpecProductOut.model_validate(product)
    return base.model_copy(update={"has_pdf": has_pdf(product.pdf_filename)})


@router.get("/stats", response_model=DeviceSpecStatsOut)
def stats(db: Session = Depends(get_db)):
    total = db.query(func.count(DeviceSpecProduct.id)).scalar() or 0
    by_result = {
        r: c for r, c in db.query(
            DeviceSpecProduct.collection_result, func.count(DeviceSpecProduct.id)
        ).group_by(DeviceSpecProduct.collection_result).all()
    }
    by_category = {
        r: c for r, c in db.query(
            DeviceSpecProduct.device_category, func.count(DeviceSpecProduct.id)
        ).group_by(DeviceSpecProduct.device_category).all()
    }
    with_fields = db.query(func.count(DeviceSpecProduct.id)).filter(
        DeviceSpecProduct.field_count > 0
    ).scalar() or 0
    return DeviceSpecStatsOut(
        total=total,
        by_result=by_result,
        by_category=by_category,
        with_fields=with_fields,
        without_fields=total - with_fields,
    )


@router.get("/facets", response_model=DeviceSpecFacetsOut)
def facets(
    keyword: Optional[str] = Query(None),
    field_filters: Optional[str] = Query(None, description="JSON: {field:[values]}"),
    db: Session = Depends(get_db),
):
    """返回各筛选项可选值；每个维度在应用其他维度筛选后计算，便于组合筛选。"""
    filters = _parse_filters(field_filters)
    result = DeviceSpecFacetsOut()
    for key in (
        "device_category", "collection_result", "manufacturer", "series",
        "batch", "site", "channel_type", "collect_date",
    ):
        col = FILTERABLE[key]
        q = db.query(col).filter(col.isnot(None), col != "")
        q = _apply_filters(q, keyword, filters, exclude=key)
        values = [v for (v,) in q.distinct().order_by(col.asc()).limit(2000).all() if v]
        setattr(result, key, values)
    return result


@router.get("/", response_model=DeviceSpecListOut)
def list_products(
    keyword: Optional[str] = Query(None),
    field_filters: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
    sort: str = Query("model"),
    db: Session = Depends(get_db),
):
    filters = _parse_filters(field_filters)
    q = db.query(DeviceSpecProduct)
    q = _apply_filters(q, keyword, filters)

    total = q.count()
    if sort == "fields_desc":
        q = q.order_by(DeviceSpecProduct.field_count.desc(), DeviceSpecProduct.model.asc())
    elif sort == "result":
        q = q.order_by(DeviceSpecProduct.collection_result.asc(), DeviceSpecProduct.model.asc())
    elif sort == "manufacturer":
        q = q.order_by(DeviceSpecProduct.manufacturer.asc(), DeviceSpecProduct.model.asc())
    else:
        q = q.order_by(DeviceSpecProduct.model.asc(), DeviceSpecProduct.id.asc())

    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return DeviceSpecListOut(
        total=total,
        page=page,
        page_size=page_size,
        items=[_product_out(i) for i in items],
    )


@router.get("/{product_id}/pdf")
def download_product_pdf(product_id: int, db: Session = Depends(get_db)):
    """下载该型号关联的正式目录规格 PDF 附件。"""
    product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="规格型号不存在")
    path = resolve_pdf(product.pdf_filename)
    if not path:
        raise HTTPException(status_code=404, detail="该型号暂无可用的规格 PDF 附件")
    filename = path.name
    # RFC 5987 filename* for non-ASCII names
    headers = {
        "Content-Disposition": (
            f"attachment; filename=\"{filename}\"; "
            f"filename*=UTF-8''{quote(filename)}"
        )
    }
    return FileResponse(
        path=str(path),
        media_type="application/pdf",
        filename=filename,
        headers=headers,
    )


@router.get("/{product_id}", response_model=DeviceSpecProductDetailOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = (
        db.query(DeviceSpecProduct)
        .options(joinedload(DeviceSpecProduct.fields))
        .filter(DeviceSpecProduct.id == product_id)
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="规格型号不存在")

    fields = [
        DeviceSpecFieldOut(
            id=f.id,
            section=f.section,
            field_name=f.field_name,
            field_value=f.field_value,
            sort_order=f.sort_order,
        )
        for f in product.fields
    ]
    grouped: Dict[str, List[DeviceSpecFieldOut]] = defaultdict(list)
    for f in fields:
        grouped[f.section or "规格"].append(f)
    sections = [{"name": name, "fields": items} for name, items in grouped.items()]

    base = _product_out(product)
    return DeviceSpecProductDetailOut(**base.model_dump(), fields=fields, sections=sections)

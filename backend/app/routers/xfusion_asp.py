"""超聚变 ASP 框架报价

URL 前缀: /xfusion-asp

- GET  /catalog   基准价目录（服务大类、类别、条目、未税/含税单价）
- POST /quote     按条目编码和数量计算下游未税、税额、含税合计
"""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.xfusion_asp import XfusionAspPriceItem
from app.schemas.xfusion_asp import (
    XfusionAspCatalogOut,
    XfusionAspItemOut,
    XfusionAspQuoteIn,
    XfusionAspQuoteLineOut,
    XfusionAspQuoteOut,
    XfusionAspSectionOut,
)
from app.seed_xfusion_asp import catalog_available, ensure_xfusion_asp_catalog, load_catalog, price_taxed_of
from app.xfusion_asp_rules import TAX_RATE, calc_line_amounts, summarize


router = APIRouter(prefix="/xfusion-asp", tags=["超聚变ASP框架报价"])


def _require_catalog() -> None:
    if not catalog_available():
        raise HTTPException(status_code=503, detail="超聚变 ASP 价目文件未部署到服务器")


def _to_item_out(item: XfusionAspPriceItem) -> XfusionAspItemOut:
    return XfusionAspItemOut(
        id=item.id,
        item_code=item.item_code,
        excel_row=item.excel_row,
        section=item.section,
        seq=item.seq,
        category=item.category,
        item_name=item.item_name,
        industry=item.industry,
        level=item.level,
        unit=item.unit,
        price_untaxed=item.price_untaxed,
        price_taxed=price_taxed_of(item.price_untaxed),
        description=item.description,
        sort_order=item.sort_order,
    )


@router.get("/catalog", response_model=XfusionAspCatalogOut)
def get_catalog(db: Session = Depends(get_db)):
    _require_catalog()
    ensure_xfusion_asp_catalog(db)
    meta = load_catalog()
    items = (
        db.query(XfusionAspPriceItem)
        .order_by(XfusionAspPriceItem.sort_order.asc(), XfusionAspPriceItem.id.asc())
        .all()
    )
    sections: dict[str, XfusionAspSectionOut] = {}
    priced_count = 0
    for item in items:
        section = sections.get(item.section)
        if section is None:
            section = XfusionAspSectionOut(
                name=item.section,
                categories=[],
                item_count=0,
                priced_count=0,
            )
            sections[item.section] = section
        section.item_count += 1
        if item.category and item.category not in section.categories:
            section.categories.append(item.category)
        if item.price_untaxed is not None:
            section.priced_count += 1
            priced_count += 1
    return XfusionAspCatalogOut(
        source_title=meta["source_title"],
        source_file=meta["source_file"],
        sheet=meta["sheet"],
        tax_rate=Decimal(meta["tax_rate"]),
        tax_note=meta["tax_note"],
        item_count=len(items),
        priced_count=priced_count,
        sections=list(sections.values()),
        items=[_to_item_out(item) for item in items],
    )


@router.post("/quote", response_model=XfusionAspQuoteOut)
def quote(payload: XfusionAspQuoteIn, db: Session = Depends(get_db)):
    if not payload.lines:
        raise HTTPException(status_code=400, detail="请至少选择一条服务条目")
    _require_catalog()
    ensure_xfusion_asp_catalog(db)
    codes = [line.item_code for line in payload.lines]
    found = {
        item.item_code: item
        for item in db.query(XfusionAspPriceItem)
        .filter(XfusionAspPriceItem.item_code.in_(codes))
        .all()
    }
    missing = [code for code in codes if code not in found]
    if missing:
        raise HTTPException(status_code=400, detail=f"条目不存在：{', '.join(missing)}")

    meta = load_catalog()
    result_lines = []
    for line in payload.lines:
        item = found[line.item_code]
        amounts = calc_line_amounts(item.price_untaxed, line.quantity)
        result_lines.append(XfusionAspQuoteLineOut(
            item_code=item.item_code,
            quantity=line.quantity,
            section=item.section,
            seq=item.seq,
            category=item.category,
            item_name=item.item_name,
            industry=item.industry,
            level=item.level,
            unit=item.unit,
            description=item.description,
            **amounts,
        ))
    totals = summarize([line.model_dump() for line in result_lines])
    return XfusionAspQuoteOut(
        tax_rate=TAX_RATE,
        tax_note=meta["tax_note"],
        lines=result_lines,
        **totals,
    )

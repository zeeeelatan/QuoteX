"""超聚变 ASP 框架报价 schema"""
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class XfusionAspItemOut(BaseModel):
    id: int
    item_code: str
    excel_row: int
    section: str
    seq: Optional[int] = None
    category: Optional[str] = None
    item_name: str
    industry: Optional[str] = None
    level: Optional[str] = None
    unit: Optional[str] = None
    price_untaxed: Optional[Decimal] = None
    price_taxed: Optional[Decimal] = None
    description: Optional[str] = None
    sort_order: int

    class Config:
        from_attributes = True


class XfusionAspSectionOut(BaseModel):
    name: str
    categories: List[str]
    item_count: int
    priced_count: int


class XfusionAspCatalogOut(BaseModel):
    source_title: str
    source_file: str
    sheet: str
    tax_rate: Decimal
    tax_note: str
    item_count: int
    priced_count: int
    sections: List[XfusionAspSectionOut]
    items: List[XfusionAspItemOut]


class XfusionAspQuoteLineIn(BaseModel):
    item_code: str
    quantity: Decimal = Field(gt=0, le=Decimal("1000000"))


class XfusionAspQuoteIn(BaseModel):
    lines: List[XfusionAspQuoteLineIn]


class XfusionAspQuoteLineOut(BaseModel):
    item_code: str
    quantity: Decimal
    section: str
    seq: Optional[int] = None
    category: Optional[str] = None
    item_name: str
    industry: Optional[str] = None
    level: Optional[str] = None
    unit: Optional[str] = None
    description: Optional[str] = None
    priced: bool
    unit_untaxed: Optional[Decimal] = None
    unit_taxed: Optional[Decimal] = None
    line_untaxed: Optional[Decimal] = None
    line_taxed: Optional[Decimal] = None
    line_tax: Optional[Decimal] = None


class XfusionAspQuoteOut(BaseModel):
    tax_rate: Decimal
    tax_note: str
    lines: List[XfusionAspQuoteLineOut]
    untaxed_total: Decimal
    tax_total: Decimal
    taxed_total: Decimal
    priced_count: int
    unpriced_count: int

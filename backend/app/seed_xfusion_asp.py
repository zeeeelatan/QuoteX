"""把超聚变 ASP 基准价目录写入数据库。启动时按 item_code 对齐目录。"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.xfusion_asp import XfusionAspPriceItem
from app.xfusion_asp_rules import TAX_MULTIPLIER


DATA_FILE = Path(__file__).resolve().parent / "data" / "xfusion_asp_catalog.json"

_ITEM_FIELDS = (
    "item_code",
    "excel_row",
    "section",
    "seq",
    "category",
    "item_name",
    "industry",
    "level",
    "unit",
    "price_untaxed",
    "description",
    "sort_order",
)


def load_catalog() -> dict:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def _row_to_values(row: dict) -> dict:
    price = row.get("price_untaxed")
    return {
        "item_code": row["item_code"],
        "excel_row": row["excel_row"],
        "section": row["section"],
        "seq": row.get("seq"),
        "category": row.get("category"),
        "item_name": row["item_name"],
        "industry": row.get("industry"),
        "level": row.get("level"),
        "unit": row.get("unit"),
        "price_untaxed": Decimal(price) if price not in (None, "") else None,
        "description": row.get("description"),
        "sort_order": row.get("sort_order") or row["excel_row"],
    }


def price_taxed_of(price_untaxed):
    if price_untaxed is None:
        return None
    return Decimal(price_untaxed) * TAX_MULTIPLIER


def ensure_xfusion_asp_catalog(db: Session) -> None:
    payload = load_catalog()
    existing = {
        item.item_code: item
        for item in db.query(XfusionAspPriceItem).all()
    }
    seen = set()
    for row in payload["items"]:
        values = _row_to_values(row)
        seen.add(values["item_code"])
        obj = existing.get(values["item_code"])
        if obj is None:
            db.add(XfusionAspPriceItem(**values))
            continue
        for key in _ITEM_FIELDS:
            current = getattr(obj, key)
            incoming = values[key]
            if key == "price_untaxed" and current is not None and incoming is not None:
                if Decimal(current) == incoming:
                    continue
            if current != incoming:
                setattr(obj, key, incoming)
    for code, obj in existing.items():
        if code not in seen:
            db.delete(obj)
    db.commit()

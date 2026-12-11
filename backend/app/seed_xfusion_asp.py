"""把超聚变 ASP 基准价目录写入数据库。启动时按 item_code 对齐目录。"""
from __future__ import annotations

import json
import logging
from decimal import Decimal
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.xfusion_asp import XfusionAspPriceItem
from app.xfusion_asp_rules import TAX_MULTIPLIER


logger = logging.getLogger(__name__)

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


def catalog_available() -> bool:
    return DATA_FILE.is_file()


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
    # 价目文件是商业报价，不入公开仓库，需在服务器上单独放置。缺失时必须整体跳过：
    # 下面会删除不在文件里的条目，按空目录处理会清空库里已有的价目。
    if not catalog_available():
        logger.warning("超聚变 ASP 价目文件不存在，跳过目录同步：%s", DATA_FILE)
        return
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

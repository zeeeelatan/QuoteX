"""超聚变 ASP 框架报价计算。

原表含税列公式为「下游未税 × 1.06」。
行金额先按精确单价乘数量，再四舍五入到分。
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional


TAX_RATE = Decimal("0.06")
TAX_MULTIPLIER = Decimal("1") + TAX_RATE
MONEY = Decimal("0.01")


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


def unit_price_taxed(price_untaxed: Decimal) -> Decimal:
    return price_untaxed * TAX_MULTIPLIER


def calc_line_amounts(price_untaxed: Optional[Decimal], quantity: Decimal) -> dict:
    """返回一行的未税/含税单价与小计。未定价条目 priced=False，金额为空。"""
    if price_untaxed is None:
        return {
            "priced": False,
            "unit_untaxed": None,
            "unit_taxed": None,
            "line_untaxed": None,
            "line_taxed": None,
            "line_tax": None,
        }
    unit_taxed = unit_price_taxed(price_untaxed)
    line_untaxed = quantize_money(price_untaxed * quantity)
    line_taxed = quantize_money(unit_taxed * quantity)
    return {
        "priced": True,
        "unit_untaxed": price_untaxed,
        "unit_taxed": unit_taxed,
        "line_untaxed": line_untaxed,
        "line_taxed": line_taxed,
        "line_tax": line_taxed - line_untaxed,
    }


def summarize(lines: list[dict]) -> dict:
    untaxed = Decimal("0")
    taxed = Decimal("0")
    priced_count = 0
    unpriced_count = 0
    for line in lines:
        if line.get("priced") and line.get("line_untaxed") is not None:
            untaxed += line["line_untaxed"]
            taxed += line["line_taxed"]
            priced_count += 1
        else:
            unpriced_count += 1
    return {
        "untaxed_total": untaxed,
        "tax_total": taxed - untaxed,
        "taxed_total": taxed,
        "priced_count": priced_count,
        "unpriced_count": unpriced_count,
    }

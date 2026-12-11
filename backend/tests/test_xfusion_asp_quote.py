"""超聚变 ASP 基准价计算与目录形状。不连接数据库。"""
import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.seed_xfusion_asp import DATA_FILE, load_catalog
from app.xfusion_asp_rules import calc_line_amounts, summarize


requires_catalog = pytest.mark.skipif(
    not Path(DATA_FILE).is_file(), reason="超聚变 ASP 价目文件不入公开仓库"
)


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


@requires_catalog
def test_catalog_covers_workbook_items():
    catalog = load_catalog()
    items = catalog["items"]
    assert catalog["tax_rate"] == "0.06"
    assert len(items) == 183
    assert sum(1 for item in items if item["price_untaxed"]) == 159
    codes = [item["item_code"] for item in items]
    assert len(codes) == len(set(codes))
    assert items[0]["item_code"] == "XF-0005"
    assert items[0]["item_name"].startswith("1U-3U服务器-硬件安装")
    assert Path(DATA_FILE).is_file()
    sections = {item["section"] for item in items}
    assert sections == {
        "工程服务-服务器",
        "工程服务-解决方案",
        "工程服务-集成类",
        "维护单次",
        "维护台套",
        "服务包",
        "备件托管",
    }


def test_taxed_line_follows_workbook_formula():
    unit = Decimal("47.4476349432")
    line = calc_line_amounts(unit, Decimal("2"))
    assert line["priced"] is True
    assert line["unit_taxed"] == unit * Decimal("1.06")
    assert line["line_untaxed"] == Decimal("94.90")
    assert line["line_taxed"] == Decimal("100.59")
    assert line["line_tax"] == Decimal("5.69")


def test_unpriced_items_stay_out_of_totals():
    priced = calc_line_amounts(Decimal("4.37475"), Decimal("12"))
    unpriced = calc_line_amounts(None, Decimal("3"))
    totals = summarize([
        {"priced": priced["priced"], "line_untaxed": priced["line_untaxed"], "line_taxed": priced["line_taxed"]},
        {"priced": unpriced["priced"], "line_untaxed": unpriced["line_untaxed"], "line_taxed": unpriced["line_taxed"]},
    ])
    assert unpriced["priced"] is False
    assert totals["priced_count"] == 1
    assert totals["unpriced_count"] == 1
    assert totals["untaxed_total"] == Decimal("52.50")
    assert totals["taxed_total"] == Decimal("55.65")


@requires_catalog
def test_catalog_json_is_valid():
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    assert raw["sheet"] == "政企（含运营商、金融行业）BOQ"

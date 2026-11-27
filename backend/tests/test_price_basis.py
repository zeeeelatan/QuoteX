from types import SimpleNamespace

import pytest

from app.server_pricing.calibration import ConfigPricer
from app.server_pricing.engine import PricingContext


@pytest.fixture(autouse=True)
def setup_database():
    yield


def part(pn, value=None, formula=None, nature=None, spare=None, spare_formula=None):
    return SimpleNamespace(pn=pn, alias=None, part_class="CPU", part_subclass=None, exclusion_flag=None,
                           description=None, price_value=value, price_formula=formula, price_nature=nature,
                           spare_value=spare, spare_formula=spare_formula)


def make_ctx(*parts):
    params = [SimpleNamespace(name="FX_USD", value=7.1, formula=None, is_section=False),
              SimpleNamespace(name="K_VAT", value=1.13, formula=None, is_section=False),
              SimpleNamespace(name="K_USED", value=0.5, formula=None, is_section=False)]
    return PricingContext(params=params, parts=list(parts), cpu_maps=[], templates=[], boms=[], brands=[])


def test_market_price_uses_new_price_and_sample_uses_spare():
    ctx = make_ctx(part("CPU-5218", formula="=ROUND(1488*FX_USD*K_VAT,0)", nature="官网价", spare=200),
                   part("CPU-6430", formula="=ROUND(2388*FX_USD*K_VAT,0)", nature="官网价"))
    assert ctx.part_price("CPU-5218") == 11938
    assert ctx.sample_price("CPU-5218") == 200
    assert ctx.sample_price("CPU-6430") == ctx.part_price("CPU-6430")
    assert ctx.sample_price("CPU-NOPE") is None


def test_spare_formula_and_pricer_basis():
    ctx = make_ctx(part("CPU-X", value=1000, nature="官网价", spare_formula="=100*K_USED"),
                   part("CPU-Y", value=800, nature="官网价"))
    assert ctx.spare_price(ctx._parts["CPU-X"]) == 50
    pricer = ConfigPricer(ctx)
    assert pricer._sample_unit("CPU-X") == (50, False)
    assert pricer._sample_unit("CPU-Y") == (800, True)

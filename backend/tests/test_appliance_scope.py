from types import SimpleNamespace

import pytest

from app.server_pricing.engine import (
    APPLIANCE_CLASSES, MANUAL_PRICING, NOT_APPLICABLE_CLASSES, OUT_OF_SCOPE_CLASS, PENDING_MODEL, PricingContext,
)


@pytest.fixture(autouse=True)
def setup_database():
    yield


def test_appliance_classes_stay_out_of_server_bom():
    assert APPLIANCE_CLASSES <= NOT_APPLICABLE_CLASSES
    assert OUT_OF_SCOPE_CLASS not in APPLIANCE_CLASSES
    ctx = PricingContext(params=[], parts=[], cpu_maps=[], templates=[], boms=[], brands=[])
    for cls in sorted(APPLIANCE_CLASSES):
        device = SimpleNamespace(
            machine_class=cls, template_id="T-R2-2S-D5", generation="CL", tier="标准",
            original_price=11_000_000, standard_id="ORAC-A0001", manufacturer="甲骨文&SUN/ORACLE&SUN",
            eos_date=None, eosl_date=None, date_basis=None, generation_basis="未核实",
        )
        res = ctx.compute_device(device)
        assert res["price_status"] == MANUAL_PRICING
        assert PENDING_MODEL in res["price_basis"]
        assert res["reference_price"] is None
        assert res["pricing_scope"] == "不适用本模型"

"""Unit tests for 软件定价引擎 (software_pricing.engine)."""
import pytest

from app.models.software_pricing import (
    SoftwareDevice,
    SoftwareDeviceAdjustment,
    SoftwarePricingBom,
    SoftwarePricingBrand,
    SoftwarePricingPart,
    SoftwarePricingTemplate,
)
from app.software_pricing.engine import SoftwarePricingContext


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Override global conftest autouse DB fixture for pure in-memory unit tests."""
    yield


def _build_ctx() -> SoftwarePricingContext:
    ctx = SoftwarePricingContext()
    ctx.parts = {
        "SW-DB-ORA-BASE": SoftwarePricingPart(
            pn="SW-DB-ORA-BASE", part_class="数据库底座", description="Oracle旗舰底座",
            apply_brand_coef=True, metric_unit="每套数据库底座",
        ),
        "SW-DB-ORA-CORE2": SoftwarePricingPart(
            pn="SW-DB-ORA-CORE2", part_class="核数扩展包", description="Oracle每2核(1 Processor)包",
            apply_brand_coef=False, metric_unit="每2核(x86 Factor0.5)",
        ),
        "SW-DB-RAC-OPT": SoftwarePricingPart(
            pn="SW-DB-RAC-OPT", part_class="集群选件包", description="Oracle RAC每2核选件",
            apply_brand_coef=False, metric_unit="每2核RAC选件",
        ),
        "SW-OSS-DB-INST": SoftwarePricingPart(
            pn="SW-OSS-DB-INST", part_class="开源支持包", description="开源DB双路主从实例支持包",
            apply_brand_coef=False, metric_unit="每套主从实例",
        ),
    }
    ctx.part_prices = {
        "SW-DB-ORA-BASE": 68000.0,
        "SW-DB-ORA-CORE2": 38500.0,
        "SW-DB-RAC-OPT": 21500.0,
        "SW-OSS-DB-INST": 28000.0,
    }
    ctx.templates = {
        "T-SW-DB-ORACLE": SoftwarePricingTemplate(
            template_id="T-SW-DB-ORACLE", family="商业数据库", name="Oracle旗舰企业级数据库",
            software_nature="商业授权软件", metric_unit="Oracle底座 + 每2核包",
            standard_config="底座 + 8核(4包)", full_config="底座 + 32核(16包)",
        ),
        "T-SW-OSS-DB": SoftwarePricingTemplate(
            template_id="T-SW-OSS-DB", family="开源软件支持基准", name="开源数据库支持基准",
            software_nature="开源软件·支持基准", metric_unit="每套双路主从实例",
            standard_config="1套主从实例支持基数", full_config="3套高可用实例支持基数",
        ),
    }
    ctx.boms = {
        "T-SW-DB-ORACLE": [
            SoftwarePricingBom(template_id="T-SW-DB-ORACLE", pn="SW-DB-ORA-BASE", qty=1, full_qty=1, is_scalable=False),
            SoftwarePricingBom(template_id="T-SW-DB-ORACLE", pn="SW-DB-ORA-CORE2", qty=4, full_qty=16, is_scalable=True),
        ],
        "T-SW-OSS-DB": [
            SoftwarePricingBom(template_id="T-SW-OSS-DB", pn="SW-OSS-DB-INST", qty=1, full_qty=3, is_scalable=True),
        ],
    }
    ctx.brands = {
        "甲骨文&SUN/ORACLE&SUN": SoftwarePricingBrand(manufacturer="甲骨文&SUN/ORACLE&SUN", tier_label="国际商业一线", coefficient=1.15),
        "国际商业机器/IBM": SoftwarePricingBrand(manufacturer="国际商业机器/IBM", tier_label="国际商业一线", coefficient=1.15),
    }
    return ctx


def test_commercial_base_coef_and_core_pack_isolation():
    ctx = _build_ctx()
    dev = SoftwareDevice(
        id=1, standard_id="SW-00710", manufacturer="甲骨文&SUN/ORACLE&SUN", model="Oracle 19c",
        software_nature="商业授权软件", in_standalone_pricing=True,
        software_family="商业数据库", template_id="T-SW-DB-ORACLE",
        original_price=200000.0, is_archived=False,
    )
    res = ctx.compute_device(dev)
    # Base: 68000 * 1.15 = 78200; Scalable cores: 4 * 38500 = 154000 (not multiplied by 1.15)
    # Total exact = 232200 -> rounded 232200
    assert res["base_price"] == 78200.0
    assert res["generic_price"] == 154000.0
    assert res["standard_price"] == 232200
    assert res["full_price"] == 694200  # 78200 + 16 * 38500 = 694200

    # Quote trial simulation: customer has 32 cores (16 x 2-core packs) + RAC option (16 packs)
    sim = ctx.compute_device(dev, extra_adjustments=[
        {"action": "set_qty", "pn": "SW-DB-ORA-CORE2", "qty": 16},
        {"action": "add", "pn": "SW-DB-RAC-OPT", "qty": 16},
    ])
    assert sim["standard_price"] == 1038200  # 694200 + 16 * 21500


def test_opensource_support_baseline_ignores_vendor_coef():
    """Even when PostgreSQL is mis-tagged under IBM (1.15), open-source support pack stays 28,000."""
    ctx = _build_ctx()
    pg = SoftwareDevice(
        id=2, standard_id="SW-00750", manufacturer="国际商业机器/IBM", model="PostgreSQL 14",
        software_nature="开源软件·支持基准", in_standalone_pricing=True,
        software_family="开源软件支持基准", template_id="T-SW-OSS-DB",
        original_price=50000.0, is_archived=False,
    )
    res = ctx.compute_device(pg)
    assert res["base_price"] == 0.0
    assert res["generic_price"] == 28000.0
    assert res["standard_price"] == 28000
    assert res["full_price"] == 84000


def test_persistent_adjustment_and_non_standalone_software():
    ctx = _build_ctx()
    ctx.adjustments["SW-00711"] = [
        SoftwareDeviceAdjustment(standard_id="SW-00711", action="set_qty", pn="SW-DB-ORA-CORE2", qty=8, reason="双路16核标配调整")
    ]
    dev = SoftwareDevice(
        id=3, standard_id="SW-00711", manufacturer="甲骨文&SUN/ORACLE&SUN", model="Oracle 23ai",
        software_nature="商业授权软件", in_standalone_pricing=True,
        software_family="商业数据库", template_id="T-SW-DB-ORACLE", is_archived=False,
    )
    res = ctx.compute_device(dev)
    assert res["standard_price"] == 386200  # 78200 + 8 * 38500

    # Hardware-bundled OS returns standard_price = None while preserving metadata
    ios = SoftwareDevice(
        id=4, standard_id="SW-00010", manufacturer="苹果/Apple", model="iOS 17",
        software_nature="随硬件附带·不独立计价", in_standalone_pricing=False,
        software_family="随硬件附带系统", template_id=None, original_price=5000.0, is_archived=False,
    )
    ios_res = ctx.compute_device(ios)
    assert ios_res["standard_price"] is None
    assert ios_res["full_price"] is None
    assert ios_res["non_pricing_label"] == "随硬件附带·不独立计价"

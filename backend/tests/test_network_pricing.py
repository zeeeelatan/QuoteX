"""Unit tests for 网络设备定价引擎 (network_pricing.engine)."""
import pytest

from app.models.network_pricing import (
    NetworkDevice,
    NetworkDeviceAdjustment,
    NetworkPricingBom,
    NetworkPricingBrand,
    NetworkPricingPart,
    NetworkPricingTemplate,
)
from app.network_pricing.engine import NetworkPricingContext


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Override global conftest autouse DB fixture for pure in-memory unit tests."""
    yield


def _build_ctx() -> NetworkPricingContext:
    ctx = NetworkPricingContext()
    ctx.parts = {
        "NET-SW-CHM": NetworkPricingPart(pn="NET-SW-CHM", part_class="交换底座", description="园区框式机箱", apply_brand_coef=True),
        "NET-LC-48G": NetworkPricingPart(pn="NET-LC-48G", part_class="业务板卡", description="48G业务板", apply_brand_coef=False),
        "NET-PSU-RED": NetworkPricingPart(pn="NET-PSU-RED", part_class="电源模块", description="冗余电源", apply_brand_coef=False),
        "NET-WL-AC-S": NetworkPricingPart(pn="NET-WL-AC-S", part_class="无线底座", description="中小园区AC", apply_brand_coef=True),
        "NET-LIC-AP64": NetworkPricingPart(pn="NET-LIC-AP64", part_class="无线许可", description="64-AP许可", apply_brand_coef=False),
    }
    ctx.part_prices = {
        "NET-SW-CHM": 82000.0,
        "NET-LC-48G": 24000.0,
        "NET-PSU-RED": 2400.0,
        "NET-WL-AC-S": 9500.0,
        "NET-LIC-AP64": 4800.0,
    }
    ctx.templates = {
        "T-SW-CHASSIS-M": NetworkPricingTemplate(template_id="T-SW-CHASSIS-M", family="以太网交换机", name="园区框式交换机"),
        "T-WL-AC-S": NetworkPricingTemplate(template_id="T-WL-AC-S", family="无线网络设备", name="中小园区AC"),
    }
    ctx.boms = {
        "T-SW-CHASSIS-M": [
            NetworkPricingBom(template_id="T-SW-CHASSIS-M", pn="NET-SW-CHM", qty=1, full_qty=1, is_scalable=False),
            NetworkPricingBom(template_id="T-SW-CHASSIS-M", pn="NET-LC-48G", qty=3, full_qty=6, is_scalable=True),
            NetworkPricingBom(template_id="T-SW-CHASSIS-M", pn="NET-PSU-RED", qty=0, full_qty=1, is_scalable=True),
        ],
        "T-WL-AC-S": [
            NetworkPricingBom(template_id="T-WL-AC-S", pn="NET-WL-AC-S", qty=1, full_qty=1, is_scalable=False),
            NetworkPricingBom(template_id="T-WL-AC-S", pn="NET-LIC-AP64", qty=2, full_qty=4, is_scalable=True),
        ],
    }
    ctx.brands = {
        "思科/Cisco": NetworkPricingBrand(manufacturer="思科/Cisco", tier_label="国际一线", coefficient=1.25),
        "华为/HUAWEI": NetworkPricingBrand(manufacturer="华为/HUAWEI", tier_label="国产一线", coefficient=1.05),
    }
    return ctx


def test_chassis_slots_and_redundant_psu_dynamic_sizing():
    ctx = _build_ctx()
    dev = NetworkDevice(
        id=1, standard_id="NET-00001", manufacturer="思科/Cisco", model="Catalyst 9407R",
        network_family="以太网交换机", template_id="T-SW-CHASSIS-M",
        expansion_slots=8, power_spec="双冗余电源", original_price=220000.0, is_archived=False,
    )
    res = ctx.compute_device(dev)
    # Base: 82000 * 1.25 = 102500
    # LC: 8 slots -> half=4, full=8; 4 * 24000 = 96000
    # PSU: redundant -> 1 * 2400 = 2400
    # Total std exact = 200900
    assert res["base_price"] == 102500.0
    assert res["generic_price"] == 98400.0
    assert res["standard_price"] == 200900
    lc_line = next(l for l in res["bom_lines"] if l["pn"] == "NET-LC-48G")
    assert lc_line["qty"] == 4.0 and lc_line["full_qty"] == 8.0
    assert "8槽" in (lc_line["sizing_rule"] or "")


def test_wireless_ac_ap_license_and_simulation():
    ctx = _build_ctx()
    dev = NetworkDevice(
        id=2, standard_id="NET-00002", manufacturer="华为/HUAWEI", model="AC6508",
        network_family="无线网络设备", template_id="T-WL-AC-S",
        max_ap_count=256, original_price=25000.0, is_archived=False,
    )
    res = ctx.compute_device(dev)
    # Base: 9500 * 1.05 = 9975; AP: 256/64 = 4 full -> half = 2 -> 9600; total = 19575 -> 19600
    assert res["standard_price"] == 19600
    sim = ctx.compute_device(dev, extra_adjustments=[{"action": "set_qty", "pn": "NET-LIC-AP64", "qty": 4}])
    assert sim["standard_price"] == 29200


def test_persistent_adjustment_and_archived():
    ctx = _build_ctx()
    ctx.adjustments["NET-00003"] = [
        NetworkDeviceAdjustment(standard_id="NET-00003", action="add", pn="NET-PSU-RED", qty=1, reason="增配冗余电源")
    ]
    dev = NetworkDevice(
        id=3, standard_id="NET-00003", manufacturer="华为/HUAWEI", model="AC6508-B",
        network_family="无线网络设备", template_id="T-WL-AC-S", is_archived=False,
    )
    res = ctx.compute_device(dev)
    assert res["standard_price"] == 22000  # 9975 + 9600 + 2400 = 21975 -> 22000

    arch = NetworkDevice(id=4, standard_id="NET-00004", manufacturer="华为/HUAWEI", model="Old", is_archived=True)
    assert ctx.compute_device(arch)["standard_price"] is None

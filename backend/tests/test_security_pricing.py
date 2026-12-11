"""Unit tests for 安全设备定价引擎 (security_pricing.engine)."""
import pytest

from app.models.security_pricing import (
    SecurityDevice,
    SecurityDeviceAdjustment,
    SecurityPricingBom,
    SecurityPricingBrand,
    SecurityPricingPart,
    SecurityPricingTemplate,
)
from app.security_pricing.engine import SecurityPricingContext


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Override global conftest autouse DB fixture for pure in-memory unit tests."""
    yield


def _build_ctx() -> SecurityPricingContext:
    ctx = SecurityPricingContext()
    ctx.parts = {
        "SEC-FW-CHM-BASE": SecurityPricingPart(pn="SEC-FW-CHM-BASE", part_class="防火墙底座", description="框式机箱", apply_brand_coef=True),
        "SEC-MOD-SPU-40G": SecurityPricingPart(pn="SEC-MOD-SPU-40G", part_class="业务板卡", description="40G业务板", apply_brand_coef=False),
        "SEC-LIC-ENT": SecurityPricingPart(pn="SEC-LIC-ENT", part_class="安全许可", description="企业威胁许可", apply_brand_coef=False),
        "SEC-PSU-RED": SecurityPricingPart(pn="SEC-PSU-RED", part_class="电源模块", description="冗余电源", apply_brand_coef=False),
        "SEC-AUD-STD-BASE": SecurityPricingPart(pn="SEC-AUD-STD-BASE", part_class="审计底座", description="审计主机", apply_brand_coef=True),
        "SEC-STO-4TB": SecurityPricingPart(pn="SEC-STO-4TB", part_class="审计存储", description="4TB存储盘", apply_brand_coef=False),
    }
    ctx.part_prices = {
        "SEC-FW-CHM-BASE": 160000.0,
        "SEC-MOD-SPU-40G": 48000.0,
        "SEC-LIC-ENT": 18000.0,
        "SEC-PSU-RED": 3200.0,
        "SEC-AUD-STD-BASE": 42000.0,
        "SEC-STO-4TB": 3600.0,
    }
    ctx.templates = {
        "T-FW-CHASSIS-M": SecurityPricingTemplate(template_id="T-FW-CHASSIS-M", family="防火墙与UTM", name="中大型框式防火墙"),
        "T-AUD-STD": SecurityPricingTemplate(template_id="T-AUD-STD", family="安全审计/堡垒机/漏扫", name="标准日志审计"),
    }
    ctx.boms = {
        "T-FW-CHASSIS-M": [
            SecurityPricingBom(template_id="T-FW-CHASSIS-M", pn="SEC-FW-CHM-BASE", qty=1, full_qty=1, is_scalable=False),
            SecurityPricingBom(template_id="T-FW-CHASSIS-M", pn="SEC-MOD-SPU-40G", qty=2, full_qty=4, is_scalable=True),
            SecurityPricingBom(template_id="T-FW-CHASSIS-M", pn="SEC-LIC-ENT", qty=1, full_qty=2, is_scalable=True),
            SecurityPricingBom(template_id="T-FW-CHASSIS-M", pn="SEC-PSU-RED", qty=0, full_qty=1, is_scalable=True),
        ],
        "T-AUD-STD": [
            SecurityPricingBom(template_id="T-AUD-STD", pn="SEC-AUD-STD-BASE", qty=1, full_qty=1, is_scalable=False),
            SecurityPricingBom(template_id="T-AUD-STD", pn="SEC-STO-4TB", qty=1, full_qty=2, is_scalable=True),
            SecurityPricingBom(template_id="T-AUD-STD", pn="SEC-PSU-RED", qty=0, full_qty=1, is_scalable=True),
        ],
    }
    ctx.brands = {
        "飞塔/Fortinet": SecurityPricingBrand(manufacturer="飞塔/Fortinet", tier_label="国际一线", coefficient=1.25),
        "华为/HUAWEI": SecurityPricingBrand(manufacturer="华为/HUAWEI", tier_label="国产一线", coefficient=1.05),
    }
    return ctx


def test_chassis_slots_and_redundant_psu_dynamic_sizing():
    ctx = _build_ctx()
    dev = SecurityDevice(
        id=1, standard_id="SEC-00001", manufacturer="飞塔/Fortinet", model="FG-6000F",
        security_family="防火墙与UTM", template_id="T-FW-CHASSIS-M",
        expansion_slots=8, power_spec="双冗余电源", original_price=450000.0, is_archived=False,
    )
    res = ctx.compute_device(dev)
    # Base: 160000 * 1.25 = 200000
    # SPU: 8 slots -> half=4, full=8; 4 * 48000 = 192000 (no brand coef)
    # LIC: 1 * 18000 = 18000; PSU: redundant -> 1 * 3200 = 3200
    # Total std exact = 413200
    assert res["base_price"] == 200000.0
    assert res["generic_price"] == 213200.0
    assert res["standard_price"] == 413200
    spu_line = next(l for l in res["bom_lines"] if l["pn"] == "SEC-MOD-SPU-40G")
    assert spu_line["qty"] == 4.0 and spu_line["full_qty"] == 8.0
    assert "8槽" in (spu_line["sizing_rule"] or "")


def test_audit_storage_tb_and_extra_simulation():
    ctx = _build_ctx()
    dev = SecurityDevice(
        id=2, standard_id="SEC-00002", manufacturer="华为/HUAWEI", model="Audit-2000",
        security_family="安全审计/堡垒机/漏扫", template_id="T-AUD-STD",
        storage_tb=12.0, original_price=60000.0, is_archived=False,
    )
    res = ctx.compute_device(dev)
    # Base: 42000 * 1.05 = 44100; Storage: ceil(12/4)=3 * 3600 = 10800 -> 54900
    assert res["standard_price"] == 54900
    sim = ctx.compute_device(dev, extra_adjustments=[{"action": "set_qty", "pn": "SEC-PSU-RED", "qty": 1}])
    assert sim["standard_price"] == 58100


def test_persistent_adjustment_and_archived_device():
    ctx = _build_ctx()
    ctx.adjustments["SEC-00003"] = [
        SecurityDeviceAdjustment(standard_id="SEC-00003", action="add", pn="SEC-LIC-ENT", qty=1, reason="增配许可")
    ]
    dev = SecurityDevice(
        id=3, standard_id="SEC-00003", manufacturer="华为/HUAWEI", model="Audit-3000",
        security_family="安全审计/堡垒机/漏扫", template_id="T-AUD-STD", is_archived=False,
    )
    res = ctx.compute_device(dev)
    assert res["standard_price"] == 65700  # 44100 + 3600 + 18000

    arch = SecurityDevice(id=4, standard_id="SEC-00004", manufacturer="华为/HUAWEI", model="Old", is_archived=True)
    assert ctx.compute_device(arch)["standard_price"] is None

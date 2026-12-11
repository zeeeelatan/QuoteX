"""Unit tests for the Power & Environment (动环设备) pricing engine and seed invariants."""
from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.models.facility_pricing import (
    FacilityDevice,
    FacilityDeviceAdjustment,
    FacilityPricingBom,
    FacilityPricingBrand,
    FacilityPricingPart,
    FacilityPricingTemplate,
)
from app.facility_pricing.engine import FacilityPricingContext
from scripts.build_facility_pricing_v1_20261128 import (
    BRANDS_DEF,
    PARAMS,
    PARTS,
    TEMPLATES_DEF,
    classify_facility_device,
)


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


def _make_context() -> FacilityPricingContext:
    ctx = FacilityPricingContext()
    parts = [
        FacilityPricingPart(pn="FAC-UPS-MOD-BASE", part_class="UPS底座", description="模块化UPS主柜", price_value=110000.0, apply_brand_coef=True),
        FacilityPricingPart(pn="FAC-UPS-MOD-50K", part_class="功率模块", description="50kVA热插拔模块", price_value=32000.0, apply_brand_coef=False),
        FacilityPricingPart(pn="FAC-UPS-BYPASS", part_class="配电旁路", description="静态旁路柜", price_value=22000.0, apply_brand_coef=False),
        FacilityPricingPart(pn="FAC-AC-RM-BASE", part_class="空调底座", description="房间级精密空调底座", price_value=48000.0, apply_brand_coef=True),
        FacilityPricingPart(pn="FAC-AC-COOL-10K", part_class="制冷核心", description="10kW制冷核心", price_value=16000.0, apply_brand_coef=False),
        FacilityPricingPart(pn="FAC-GEN-HV-BASE", part_class="柴发底座", description="高压IDC柴发底座", price_value=650000.0, apply_brand_coef=True),
        FacilityPricingPart(pn="FAC-GEN-250K", part_class="动力核心", description="250kW高压动力单元", price_value=210000.0, apply_brand_coef=False),
    ]
    for p in parts:
        ctx.parts[p.pn] = p
        ctx.part_prices[p.pn] = float(p.price_value)

    for tid, fam, name in (
        ("T-UPS-MOD", "UPS电源主机", "模块化UPS"),
        ("T-AC-ROOM-M", "精密与机房空调", "中型房间级精密空调"),
        ("T-GEN-HV", "柴油发电机", "高压IDC柴发"),
    ):
        ctx.templates[tid] = FacilityPricingTemplate(template_id=tid, family=fam, name=name)

    ctx.boms["T-UPS-MOD"] = [
        FacilityPricingBom(template_id="T-UPS-MOD", pn="FAC-UPS-MOD-BASE", qty=1, full_qty=1, is_scalable=False, sort_order=1),
        FacilityPricingBom(template_id="T-UPS-MOD", pn="FAC-UPS-MOD-50K", qty=4, full_qty=8, is_scalable=True, sort_order=2),
        FacilityPricingBom(template_id="T-UPS-MOD", pn="FAC-UPS-BYPASS", qty=1, full_qty=1, is_scalable=False, sort_order=3),
    ]
    ctx.boms["T-AC-ROOM-M"] = [
        FacilityPricingBom(template_id="T-AC-ROOM-M", pn="FAC-AC-RM-BASE", qty=1, full_qty=1, is_scalable=False, sort_order=1),
        FacilityPricingBom(template_id="T-AC-ROOM-M", pn="FAC-AC-COOL-10K", qty=4, full_qty=4, is_scalable=True, sort_order=2),
    ]
    ctx.boms["T-GEN-HV"] = [
        FacilityPricingBom(template_id="T-GEN-HV", pn="FAC-GEN-HV-BASE", qty=1, full_qty=1, is_scalable=False, sort_order=1),
        FacilityPricingBom(template_id="T-GEN-HV", pn="FAC-GEN-250K", qty=7, full_qty=7, is_scalable=True, sort_order=2),
    ]
    ctx.brands["施耐德/Schneider"] = FacilityPricingBrand(manufacturer="施耐德/Schneider", tier_label="T1", coefficient=1.25)
    ctx.brands["华为/HUAWEI"] = FacilityPricingBrand(manufacturer="华为/HUAWEI", tier_label="T2", coefficient=1.15)
    return ctx


def test_facility_dynamic_sizing_and_brand_coef_isolation():
    ctx = _make_context()
    # 1) 500kVA Modular UPS -> full=10 modules, std=5 modules; brand coef 1.15 only on base
    ups = FacilityDevice(
        id=1, standard_id="FAC-00001", manufacturer="华为/HUAWEI", model="UPS5000-E-500K",
        facility_family="UPS电源主机", template_id="T-UPS-MOD", capacity_kva=500.0,
    )
    r_ups = ctx.compute_device(ups)
    assert r_ups["base_price"] == 126500.0
    mod = next(x for x in r_ups["bom_lines"] if x["pn"] == "FAC-UPS-MOD-50K")
    assert mod["apply_brand_coef"] is False and mod["brand_coef"] == 1.0
    assert mod["qty"] == 5.0 and mod["full_qty"] == 10.0

    # 2) 60kW Precision AC -> 6 x 10kW cooling core
    ac = FacilityDevice(
        id=2, standard_id="FAC-00002", manufacturer="施耐德/Schneider", model="PEX-60",
        facility_family="精密与机房空调", template_id="T-AC-ROOM-M", cooling_kw=60.0,
    )
    r_ac = ctx.compute_device(ac)
    cool = next(x for x in r_ac["bom_lines"] if x["pn"] == "FAC-AC-COOL-10K")
    assert cool["qty"] == 6.0 and cool["full_qty"] == 6.0

    # 3) 2000kW HV Diesel Generator -> 8 x 250kW power unit
    gen = FacilityDevice(
        id=3, standard_id="FAC-00003", manufacturer="MTU/MTU", model="20V4000G83L",
        facility_family="柴油发电机", template_id="T-GEN-HV", capacity_kw=2000.0,
    )
    r_gen = ctx.compute_device(gen)
    pwr = next(x for x in r_gen["bom_lines"] if x["pn"] == "FAC-GEN-250K")
    assert pwr["qty"] == 8.0 and pwr["full_qty"] == 8.0


def test_facility_trial_and_seed_completeness():
    ctx = _make_context()
    ups = FacilityDevice(
        id=1, standard_id="FAC-00001", manufacturer="华为/HUAWEI", model="UPS5000-E-500K",
        facility_family="UPS电源主机", template_id="T-UPS-MOD", capacity_kva=500.0,
    )
    base_p = ctx.compute_device(ups)["standard_price"]
    trial_p = ctx.compute_device(ups, extra_adjustments=[{"action": "改数量", "pn": "FAC-UPS-MOD-50K", "qty": 8}])["standard_price"]
    assert trial_p == base_p + 3 * 32000
    assert ctx.compute_device(ups)["standard_price"] == base_p

    # Seed integrity
    assert len(PARAMS) == 41
    assert len(PARTS) == 41
    assert len(TEMPLATES_DEF) == 22
    assert len(BRANDS_DEF) == 20
    pns = {p[0] for p in PARTS}
    for tid, fam, name, cfg, sc, fc, ul, bom in TEMPLATES_DEF:
        assert len(bom) >= 1
        for pn, q, fq, is_sc in bom:
            assert pn in pns, f"{tid} references unknown PN {pn}"

    assert classify_facility_device("A_UPS电源主机", "UPS电源主机", "华为/HUAWEI", "UPS5000-E-400K", "UPS5000", 280000, 400.0, 400.0, None, "模块化")[0] == "T-UPS-MOD"
    assert classify_facility_device("C_机柜与微模块", "机柜", "华为/HUAWEI", "FusionModule2000", "FusionModule", 1200000, None, None, None, "微模块整套")[0] == "T-MDC-SYS"
    assert classify_facility_device("D_柴发与配电与动环监控", "柴油发电机", "MTU/MTU", "20V4000", "4000", 2200000, None, 2000.0, None, "柴油发电机")[0] == "T-GEN-HV"

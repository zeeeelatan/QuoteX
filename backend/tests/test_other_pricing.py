"""Unit tests for the Other Device (其它设备) pricing engine and live-model invariants."""
from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.models.other_pricing import (
    OtherDevice,
    OtherDeviceAdjustment,
    OtherPricingBom,
    OtherPricingBrand,
    OtherPricingParam,
    OtherPricingPart,
    OtherPricingTemplate,
)
from app.other_pricing.engine import OtherPricingContext
from scripts.build_other_pricing_v1_20261127 import (
    BRANDS_DEF,
    PARAMS,
    PARTS,
    TEMPLATES_DEF,
    classify_other_device,
)


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


def _make_context() -> OtherPricingContext:
    ctx = OtherPricingContext()
    # Core bases (apply_brand_coef=True) + generic scalable modules (apply_brand_coef=False)
    parts = [
        OtherPricingPart(pn="OTH-BASE-KVM-IP32", part_class="底座/主机", description="32口IP KVM底座", price_value=16000.0, apply_brand_coef=True),
        OtherPricingPart(pn="OTH-KVM-CIM", part_class="接口模块", description="KVM CIM接口模块", price_value=350.0, apply_brand_coef=False),
        OtherPricingPart(pn="OTH-KVM-IP-USR", part_class="并发授权", description="IP并发通道", price_value=1200.0, apply_brand_coef=False),
        OtherPricingPart(pn="OTH-BASE-SER-48", part_class="底座/主机", description="48口串口底座", price_value=15000.0, apply_brand_coef=True),
        OtherPricingPart(pn="OTH-SER-8P", part_class="通道模块", description="8口串口通道模块", price_value=1800.0, apply_brand_coef=False),
        OtherPricingPart(pn="OTH-BASE-USB-16", part_class="底座/主机", description="16口网络USB底座", price_value=6500.0, apply_brand_coef=True),
        OtherPricingPart(pn="OTH-USB-8P", part_class="通道模块", description="8口USB通道板", price_value=1000.0, apply_brand_coef=False),
        OtherPricingPart(pn="OTH-BASE-KMM-1U", part_class="底座/主机", description="1U LCD控制台底座", price_value=6000.0, apply_brand_coef=True),
        OtherPricingPart(pn="OTH-PSU-RED", part_class="电源", description="冗余电源模块", price_value=1200.0, apply_brand_coef=False),
    ]
    for p in parts:
        ctx.parts[p.pn] = p
        ctx.part_prices[p.pn] = float(p.price_value)

    templates = [
        OtherPricingTemplate(template_id="T-KVM-IP32", family="KVM切换器", name="32口IP KVM"),
        OtherPricingTemplate(template_id="T-SER-48", family="串口管理器", name="48口串口管理器"),
        OtherPricingTemplate(template_id="T-USB-16", family="网络USB服务器", name="16口网络USB"),
        OtherPricingTemplate(template_id="T-KMM-1U", family="LCD控制台/KMM", name="1U LCD控制台"),
    ]
    for t in templates:
        ctx.templates[t.template_id] = t

    ctx.boms["T-KVM-IP32"] = [
        OtherPricingBom(template_id="T-KVM-IP32", pn="OTH-BASE-KVM-IP32", qty=1, full_qty=1, is_scalable=False, sort_order=1),
        OtherPricingBom(template_id="T-KVM-IP32", pn="OTH-KVM-CIM", qty=16, full_qty=32, is_scalable=True, sort_order=2),
        OtherPricingBom(template_id="T-KVM-IP32", pn="OTH-KVM-IP-USR", qty=2, full_qty=4, is_scalable=True, sort_order=3),
    ]
    ctx.boms["T-SER-48"] = [
        OtherPricingBom(template_id="T-SER-48", pn="OTH-BASE-SER-48", qty=1, full_qty=1, is_scalable=False, sort_order=1),
        OtherPricingBom(template_id="T-SER-48", pn="OTH-SER-8P", qty=6, full_qty=6, is_scalable=True, sort_order=2),
    ]
    ctx.boms["T-USB-16"] = [
        OtherPricingBom(template_id="T-USB-16", pn="OTH-BASE-USB-16", qty=1, full_qty=1, is_scalable=False, sort_order=1),
        OtherPricingBom(template_id="T-USB-16", pn="OTH-USB-8P", qty=2, full_qty=2, is_scalable=True, sort_order=2),
    ]
    ctx.boms["T-KMM-1U"] = [
        OtherPricingBom(template_id="T-KMM-1U", pn="OTH-BASE-KMM-1U", qty=1, full_qty=1, is_scalable=False, sort_order=1),
    ]

    ctx.brands["Raritan/力登"] = OtherPricingBrand(manufacturer="Raritan/力登", tier_label="T1", coefficient=1.20)
    ctx.brands["Avocent/艾默生"] = OtherPricingBrand(manufacturer="Avocent/艾默生", tier_label="T1", coefficient=1.15)
    ctx.brands["Digi/迪吉"] = OtherPricingBrand(manufacturer="Digi/迪吉", tier_label="T2", coefficient=1.00)
    return ctx


def test_brand_coef_applies_only_to_core_base():
    ctx = _make_context()
    dev = OtherDevice(
        id=1,
        standard_id="OTH-00001",
        manufacturer="Raritan/力登",
        model="DKX3-432",
        other_family="KVM切换器",
        template_id="T-KVM-IP32",
        port_count=32,
        remote_users=4,
        original_price=30000.0,
    )
    res = ctx.compute_device(dev)
    # Core base: 16000 * 1.2 = 19200
    # CIM half: 16 * 350 = 5600 (coef=1.0), full: 32 * 350 = 11200
    # IP users: 4 * 1200 = 4800 (coef=1.0), full: 4 * 1200 = 4800
    assert res["brand_coef"] == 1.2
    assert res["base_price"] == 19200.0
    assert res["generic_price"] == 5600.0 + 4800.0
    assert res["standard_exact"] == 29600.0
    assert res["standard_price"] == 29600
    assert res["full_exact"] == 19200.0 + 11200.0 + 4800.0
    assert res["full_price"] == 35200

    cim_line = next(x for x in res["bom_lines"] if x["pn"] == "OTH-KVM-CIM")
    assert cim_line["apply_brand_coef"] is False
    assert cim_line["brand_coef"] == 1.0
    assert cim_line["qty"] == 16.0
    assert cim_line["full_qty"] == 32.0
    assert cim_line["sizing_rule"] == "本机32口半配"

    usr_line = next(x for x in res["bom_lines"] if x["pn"] == "OTH-KVM-IP-USR")
    assert usr_line["qty"] == 4.0
    assert usr_line["sizing_rule"] == "核实4路IP并发"


def test_dynamic_sizing_for_kvm_serial_and_usb():
    ctx = _make_context()
    # 1) 16-port KVM inside 32-port template dynamically shrinks CIM to 8 / 16
    kvm16 = OtherDevice(
        id=2, standard_id="OTH-00002", manufacturer="Digi/迪吉", model="KVM-16",
        other_family="KVM切换器", template_id="T-KVM-IP32", port_count=16, remote_users=2,
    )
    res_kvm16 = ctx.compute_device(kvm16)
    cim16 = next(x for x in res_kvm16["bom_lines"] if x["pn"] == "OTH-KVM-CIM")
    assert cim16["qty"] == 8.0 and cim16["full_qty"] == 16.0

    # 2) 48-port serial console server -> 6 x OTH-SER-8P
    ser48 = OtherDevice(
        id=3, standard_id="OTH-00003", manufacturer="Raritan/力登", model="DSX2-48",
        other_family="串口管理器", template_id="T-SER-48", port_count=48,
    )
    res_ser48 = ctx.compute_device(ser48)
    ser_mod = next(x for x in res_ser48["bom_lines"] if x["pn"] == "OTH-SER-8P")
    assert ser_mod["qty"] == 6.0 and ser_mod["full_qty"] == 6.0
    assert ser_mod["sizing_rule"] == "本机48串口"

    # 3) 16-port USB server -> 2 x OTH-USB-8P
    usb16 = OtherDevice(
        id=4, standard_id="OTH-00004", manufacturer="Digi/迪吉", model="AW14",
        other_family="网络USB服务器", template_id="T-USB-16", port_count=16,
    )
    res_usb16 = ctx.compute_device(usb16)
    usb_mod = next(x for x in res_usb16["bom_lines"] if x["pn"] == "OTH-USB-8P")
    assert usb_mod["qty"] == 2.0 and usb_mod["full_qty"] == 2.0
    assert usb_mod["sizing_rule"] == "本机16个USB口"


def test_quote_trial_extra_adjustments_non_persistent():
    ctx = _make_context()
    dev = OtherDevice(
        id=5, standard_id="OTH-00005", manufacturer="Avocent/艾默生", model="7316-TF1",
        other_family="LCD控制台/KMM", template_id="T-KMM-1U",
    )
    base_res = ctx.compute_device(dev)
    assert base_res["standard_exact"] == 6900.0

    # Trial adds redundant PSU (1200, generic) without mutating ctx
    trial_res = ctx.compute_device(
        dev,
        extra_adjustments=[{"action": "新增", "pn": "OTH-PSU-RED", "qty": 1}],
    )
    assert trial_res["standard_exact"] == 6900.0 + 1200.0
    assert trial_res["standard_price"] == 8100
    # Recomputing without extra_adjustments yields original price
    assert ctx.compute_device(dev)["standard_exact"] == 6900.0


def test_persistent_model_adjustment_and_archived_device():
    ctx = _make_context()
    ctx.adjustments["OTH-00010"] = [
        OtherDeviceAdjustment(standard_id="OTH-00010", action="改数量", pn="OTH-KVM-CIM", qty=24),
    ]
    dev = OtherDevice(
        id=10, standard_id="OTH-00010", manufacturer="Digi/迪吉", model="KVM-CUSTOM",
        other_family="KVM切换器", template_id="T-KVM-IP32", port_count=32, remote_users=2,
    )
    res = ctx.compute_device(dev)
    cim = next(x for x in res["bom_lines"] if x["pn"] == "OTH-KVM-CIM")
    assert cim["qty"] == 24.0

    archived = OtherDevice(
        id=11, standard_id="OTH-00011", manufacturer="Digi/迪吉", model="OLD",
        other_family="KVM切换器", template_id="T-KVM-IP32", is_archived=True, archive_reason="停产",
    )
    res_arch = ctx.compute_device(archived)
    assert res_arch["standard_price"] is None
    assert res_arch["full_price"] is None
    assert res_arch["is_archived"] is True


def test_seed_completeness_and_misclassification_fixes():
    assert len(PARAMS) == 25
    assert len(PARTS) == 25
    assert len(TEMPLATES_DEF) == 13
    assert len(BRANDS_DEF) == 16

    # All BOM PNs exist in PARTS
    part_pns = {p[0] for p in PARTS}
    for tid, fam, name, std_cfg, std_cnt, full_cnt, unit_label, bom in TEMPLATES_DEF:
        assert len(bom) >= 1
        for pn, qty, full_qty, is_scalable in bom:
            assert pn in part_pns, f"{tid} references unknown PN {pn}"

    # Verify misclassification corrections from Task 15
    t_ser, _ = classify_other_device("A_KVM切换器", "KVM切换器", "串口服务器（非KVM）", "DSX2-48", 35000.0, 48.0, None, "1U", "")
    assert t_ser == "T-SER-48"

    t_kmm, _ = classify_other_device("A_KVM切换器", "KVM切换器", "1U LCD控制台/KMM", "7316-TF1", 9000.0, None, None, "1U", "")
    assert t_kmm == "T-KMM-1U"

    t_sdn, _ = classify_other_device("D_SDN控制器", "SDN控制器", "SDN控制器", "RG-ONC-AIO-H", 160000.0, None, None, "2U", "")
    assert t_sdn == "T-SDN-AIO"


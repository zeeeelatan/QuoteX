"""存储推算规则对齐服务器：公式求值、引用保护、导出名称、算不出价不给 0 元。"""
import io

import pytest
from openpyxl import load_workbook

from app.models.storage_pricing import (
    StorageDevice,
    StoragePricingBom,
    StoragePricingBrand,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.pricing_formula import FormulaError, MANUAL_PRICING, apply_value_or_formula
from app.storage_pricing.defaults import assert_param_mutable, validate_param_formula
from app.storage_pricing.engine import StoragePricingContext
from app.storage_pricing.exporter import build_workbook as export_from_ctx
from scripts.build_storage_pricing_v1_20261126 import PARAMS, PARTS, SYSTEM_PARAMS, TEMPLATES_DEF, BRANDS_DEF


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


def _ctx_with_defs():
    c = StoragePricingContext()
    for idx, (sec, name, label, val, formula, note) in enumerate(PARAMS, start=1):
        c.param_rows.append(StoragePricingParam(
            id=idx, sort_order=idx, section=sec, name=name, label=label,
            value=val, formula=formula, note=note, is_section=False,
        ))
    offset = len(PARAMS)
    for idx, (sec, name, label, val, note) in enumerate(SYSTEM_PARAMS, start=1):
        c.param_rows.append(StoragePricingParam(
            id=offset + idx, sort_order=offset + idx, section=sec, name=name,
            label=label, value=val, formula=None, note=note, is_section=False,
        ))
    for idx, (pn, pcls, desc, apply_bc, pform, nature, src) in enumerate(PARTS, start=1):
        c.parts[pn] = StoragePricingPart(
            id=idx, sort_order=idx, pn=pn, part_class=pcls, description=desc,
            apply_brand_coef=apply_bc, price_formula=pform, price_nature=nature, price_source=src,
        )
    for idx, (tid, fam, name, std_cfg, std_u, full_u, u_lbl, bom_list) in enumerate(TEMPLATES_DEF, start=1):
        c.templates[tid] = StoragePricingTemplate(
            id=idx, sort_order=idx, template_id=tid, family=fam, name=name,
            standard_config=std_cfg, std_unit_count=std_u, full_unit_count=full_u, unit_label=u_lbl,
        )
        c.boms[tid] = [
            StoragePricingBom(sort_order=bi, template_id=tid, pn=pn, qty=float(qs), full_qty=float(qf), is_scalable=sc)
            for bi, (pn, qs, qf, sc) in enumerate(bom_list, start=1)
        ]
    for idx, (mfr, tier, coef, note) in enumerate(BRANDS_DEF, start=1):
        c.brands[mfr] = StoragePricingBrand(sort_order=idx, manufacturer=mfr, tier_label=tier, coefficient=coef, note=note)
    return c.refresh_formulas()


@pytest.fixture
def ctx():
    return _ctx_with_defs()


def test_derived_formula_and_industry_nature_does_not_convert(ctx):
    # 现有部件性质为行业基准/推算待校准，乘 CONV_* 也不变（系数 1，且不在换算表中）
    before = ctx.part_prices["STO-HDD-SAS24"]
    assert before == 2250.0
    assert ctx.parts["STO-HDD-SAS24"].price_nature == "对齐主机v0.5"
    ctx.symbols._sym_cache.clear()
    assert ctx.symbols.conversion("行业基准") == 1.0
    assert ctx.symbols.conversion("推算待校准") == 1.0
    # 派生公式：写一条等于已有参数乘系数，求值正确
    ctx.param_rows.append(StoragePricingParam(
        id=9000, sort_order=9000, section="试算", name="P_STO_HDD_X2",
        label="两倍硬盘", value=None, formula="=P_STO_HDD_SAS24*2", is_section=False,
    ))
    ctx.refresh_formulas()
    assert ctx.params["P_STO_HDD_X2"] == 4500.0
    assert ctx.part_prices["STO-HDD-SAS24"] == before


def test_formula_error_is_manual_pricing_not_zero(ctx):
    ctx.parts["STO-HDD-SAS24"].price_formula = "=UNKNOWN_X"
    ctx.refresh_formulas()
    assert "STO-HDD-SAS24" in ctx.part_errors
    assert ctx.part_prices["STO-HDD-SAS24"] is None
    dev = StorageDevice(
        id=1, standard_id="STO-TEST-ERR", manufacturer="联想/Lenovo", model="DE240S",
        template_id="T-JBOD-24", original_price=85000, is_archived=False,
    )
    res = ctx.compute_device(dev)
    assert res["standard_price"] is None
    assert res["full_price"] is None
    assert res["price_basis"] == MANUAL_PRICING
    assert res["formula_error"]


def test_untemplated_device_is_manual_pricing(ctx):
    dev = StorageDevice(
        id=2, standard_id="STO-TEST-NONE", manufacturer="X", model="Y",
        template_id=None, original_price=1000, is_archived=False,
    )
    res = ctx.compute_device(dev)
    assert res["standard_price"] is None
    assert res["price_basis"] == MANUAL_PRICING


def test_referenced_param_cannot_be_renamed_or_deleted(ctx):
    with pytest.raises(ValueError, match="仍被"):
        assert_param_mutable(ctx, "P_STO_HDD_SAS24", "删除")
    with pytest.raises(ValueError, match="仍被"):
        assert_param_mutable(ctx, "P_STO_HDD_SAS24", "改名")
    # 未被引用的系统参数可以删
    assert_param_mutable(ctx, "CALIBRATED", "删除")


def test_validate_param_formula_catches_cycle(ctx):
    ctx.param_rows.append(StoragePricingParam(
        id=9001, sort_order=9001, name="P_TMP_A", value=1, formula="=P_STO_CACHE32", is_section=False,
    ))
    ctx.refresh_formulas()
    with pytest.raises(FormulaError, match="不能引用自身"):
        validate_param_formula(ctx, "=P_TMP_A+1", "P_TMP_A")
    ctx.param_rows[-1].formula = "=P_TMP_B"
    with pytest.raises(FormulaError, match="循环引用"):
        validate_param_formula(ctx, "=P_TMP_A", "P_TMP_B")
    with pytest.raises(FormulaError, match="未知名称"):
        validate_param_formula(ctx, "=NO_SUCH", "P_TMP_C")
    validate_param_formula(ctx, "=P_STO_CACHE32*2", "P_TMP_C")


def test_apply_fixed_value_clears_formula_like_parts():
    data = apply_value_or_formula({"value": 8888.0})
    assert data["formula"] is None
    assert data["value"] == 8888.0


def test_export_defines_param_names_and_writes_formulas(ctx):
    raw = export_from_ctx(ctx, devices=[])
    wb = load_workbook(io.BytesIO(raw), data_only=False)
    assert "推算规则" in wb.sheetnames
    names = {name.upper() for name in wb.defined_names}
    assert "P_STO_CACHE32" in names
    assert "DEV_HIGH" in names
    assert "CONV_PUBLIC" in names
    # 名称指向推算规则 B 列
    dn = wb.defined_names["P_STO_CACHE32"]
    dest = list(dn.destinations)[0]
    assert dest[0] == "推算规则"
    assert dest[1].endswith("$B$") or "$B$" in dest[1].replace(" ", "") or dest[1].replace("$", "").startswith("B")
    # 部件库单价列是公式
    ws = wb["部件库"]
    found = False
    for r in range(2, ws.max_row + 1):
        if ws.cell(r, 1).value == "STO-CACHE-32G":
            assert str(ws.cell(r, 5).value).replace(" ", "").upper() == "=P_STO_CACHE32"
            assert str(ws.cell(r, 7).value).startswith("=")
            found = True
            break
    assert found

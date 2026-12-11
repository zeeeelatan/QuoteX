"""存储型号配置器（D-069 第一步）：可选件计价、型号 BOM 迁移与保存约束（纯内存）。"""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceOption,
    StoragePricingBom,
    StoragePricingBrand,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.storage_pricing.engine import StoragePricingContext
from app.storage_pricing.layers import (
    LAYER_CONCRETE,
    LAYER_SPEC,
    LAYER_UNIQUE,
    StorageLayerError,
    check_evidence_ref,
    iter_layer_errors,
    default_param_defs,
)
from app.storage_pricing.options import STORAGE_OPTION_GROUPS, default_option_groups, group_for_class, validate_option_rows

VERSIONS = Path(__file__).resolve().parents[1] / "alembic" / "versions"


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


def _load_migration(name):
    spec = importlib.util.spec_from_file_location(name, VERSIONS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M035 = _load_migration("035_part_price_evidence_and_device_option")
M036 = _load_migration("036_migrate_device_bom_to_options")
GROUPS = default_option_groups()
GROUP_TUPLES = [(g.name, g.select_type, g.part_classes) for g in GROUPS]


# ---------------------------------------------------------------------------
# 迁移
# ---------------------------------------------------------------------------
def test_migration_seed_matches_app_dictionary():
    assert [(n, t, c) for n, t, c, _ in M035.STORAGE_GROUPS] == [(n, t, c) for n, t, c, _ in STORAGE_OPTION_GROUPS]
    assert M035.down_revision == "034" and M036.down_revision == "035"


def test_group_mapping_by_part_class():
    assert M036.group_of("控制框", GROUP_TUPLES) == ("底座", "单选")
    assert M036.group_of("引擎机框", GROUP_TUPLES) == ("底座", "单选")
    assert M036.group_of("控制器模块", GROUP_TUPLES) == ("控制器", "单选")
    assert M036.group_of("主机接口卡", GROUP_TUPLES) == ("主机接口卡", "数量")
    assert M036.group_of("扩展柜底座", GROUP_TUPLES) == ("扩展柜", "数量")
    assert M036.group_of("端口许可", GROUP_TUPLES) == ("软件许可", "数量")
    assert M036.group_of("没见过的类别", GROUP_TUPLES) == ("其他", "数量")
    assert M036.group_of(None, GROUP_TUPLES) == ("其他", "数量")
    assert group_for_class("SAN交换机", GROUPS).name == "底座"


def test_plan_options_keeps_qty_full_order_and_note():
    bom = [
        {"standard_id": "STO-A", "pn": "FRM", "qty": 1, "full_qty": 1, "sort_order": 1, "note": "框"},
        {"standard_id": "STO-A", "pn": "CTL", "qty": 2, "full_qty": None, "sort_order": 2, "note": None},
        {"standard_id": "STO-A", "pn": "HIC", "qty": 0, "full_qty": 4, "sort_order": 3, "note": "只满配"},
        {"standard_id": "STO-B", "pn": "FRM", "qty": 1, "full_qty": 1, "sort_order": 1, "note": None},
    ]
    classes = {"FRM": "控制框", "CTL": "控制器模块", "HIC": "主机接口卡"}
    rows = M036.plan_options(bom, classes, GROUP_TUPLES, skip_standard_ids={"STO-B"})
    assert [(r["pn"], r["option_group"], r["select_type"], r["default_qty"], r["max_qty"], r["sort_order"]) for r in rows] == [
        ("FRM", "底座", "单选", 1.0, 1.0, 1),
        ("CTL", "控制器", "单选", 2.0, 2.0, 2),
        ("HIC", "主机接口卡", "数量", 0.0, 4.0, 3),
    ]
    assert all(r["is_default"] and r["standard_id"] == "STO-A" for r in rows)
    assert rows[0]["note"] == "框" and rows[2]["note"] == "只满配"


# ---------------------------------------------------------------------------
# 保存约束
# ---------------------------------------------------------------------------
def _part(pn, layer, part_class="硬盘", price=100.0, coef=False, spare=None):
    return StoragePricingPart(pn=pn, layer=layer, part_class=part_class, apply_brand_coef=coef,
                              price_value=price, spare_value=spare, price_source="官网")


PARTS = {
    "SPEC-HDD": _part("SPEC-HDD", LAYER_SPEC),
    "HDD-8T": _part("HDD-8T", LAYER_CONCRETE, price=600.0, spare=200.0),
    "HDD-16T": _part("HDD-16T", LAYER_CONCRETE, price=900.0, spare=300.0),
    "FRM": _part("FRM", LAYER_CONCRETE, "控制框", price=10000.0, coef=True, spare=3000.0),
    "CTL-A": _part("CTL-A", LAYER_CONCRETE, "控制器模块", price=5000.0, coef=True, spare=1000.0),
    "CTL-B": _part("CTL-B", LAYER_CONCRETE, "控制器模块", price=7000.0, coef=True, spare=1500.0),
    "ENC": _part("ENC", LAYER_UNIQUE, "软件许可", price=2000.0),
}


def _row(pn, group, default=True, qty=1, max_qty=None, **kw):
    return {"pn": pn, "option_group": group, "is_default": default, "default_qty": qty, "max_qty": max_qty, **kw}


def test_validate_accepts_dell_style_config():
    rows = validate_option_rows([
        _row("FRM", "底座"),
        _row("CTL-A", "控制器", qty=2),
        _row("CTL-B", "控制器", default=False, qty=2),
        _row("HDD-8T", "硬盘", qty=12, max_qty=24),
        _row("HDD-16T", "硬盘", default=False, qty=0, max_qty=24),
        _row("ENC", "软件许可", qty=0, max_qty=1),
    ], GROUPS, PARTS.get)
    assert [r["select_type"] for r in rows] == ["单选", "单选", "单选", "数量", "数量", "数量"]
    assert rows[0]["max_qty"] == 1.0 and rows[3]["max_qty"] == 24.0
    assert [r["sort_order"] for r in rows] == [1, 2, 3, 4, 5, 6]


@pytest.mark.parametrize("rows, msg", [
    ([_row("SPEC-HDD", "硬盘")], "只能是具体件或独有件"),
    ([_row("NOPE", "硬盘")], "不在部件库"),
    ([_row("HDD-8T", "不存在的组")], "不在选项组字典"),
    ([_row("HDD-8T", "硬盘", select_type="单选")], "是数量组"),
    ([_row("HDD-8T", "硬盘", qty=4, max_qty=2)], "上限 2 小于标配数量 4"),
    ([_row("HDD-8T", "硬盘", qty=-1)], "不能为负"),
    ([_row("HDD-8T", "硬盘"), _row("HDD-8T", "硬盘")], "重复"),
    ([_row("HDD-8T", "硬盘", default=False)], "至少需要 1 个默认选中项"),
    ([_row("CTL-A", "控制器"), _row("CTL-B", "控制器")], "恰好有 1 个默认选中项，当前 2 个"),
    ([_row("HDD-8T", "硬盘"), _row("CTL-A", "控制器", default=False)], "当前 0 个"),
])
def test_validate_rejects_violations(rows, msg):
    with pytest.raises(StorageLayerError, match=msg):
        validate_option_rows(rows, GROUPS, PARTS.get)


def test_layer_audit_covers_options():
    defs = default_param_defs()
    opts = [SimpleNamespace(standard_id="STO-9", pn="SPEC-HDD"), SimpleNamespace(standard_id="STO-9", pn="HDD-8T")]
    errs = iter_layer_errors([], [], [], defs, opts)
    assert len(errs) == 2 and all("STO-9" in e and "不在部件库" in e for e in errs)


def test_evidence_ref_rules():
    part = SimpleNamespace(pn="HDD-8T")
    ok = SimpleNamespace(id=1, domain="存储", pn="HDD-8T", price_kind="新品")
    check_evidence_ref(part, "新品", ok)
    with pytest.raises(StorageLayerError, match="不存在"):
        check_evidence_ref(part, "新品", None)
    with pytest.raises(StorageLayerError, match="不是该部件的存储证据"):
        check_evidence_ref(part, "新品", SimpleNamespace(id=2, domain="主机", pn="HDD-8T", price_kind="新品"))
    with pytest.raises(StorageLayerError, match="不是该部件的存储证据"):
        check_evidence_ref(part, "新品", SimpleNamespace(id=3, domain="存储", pn="HDD-16T", price_kind="新品"))
    with pytest.raises(StorageLayerError, match="是新品价"):
        check_evidence_ref(part, "备件", ok)


# ---------------------------------------------------------------------------
# 可选件计价
# ---------------------------------------------------------------------------
def _opt(pn, group, stype, default, qty, max_qty, sort):
    return StorageDeviceOption(standard_id="STO-1", option_group=group, select_type=stype, pn=pn,
                               is_default=default, default_qty=qty, max_qty=max_qty, sort_order=sort)


@pytest.fixture()
def ctx():
    c = StoragePricingContext()
    c.parts = dict(PARTS)
    c.option_groups = default_option_groups()
    c.brands["B"] = StoragePricingBrand(manufacturer="B", coefficient=1.2)
    c.parts["S-FRM"] = _part("S-FRM", LAYER_SPEC, "控制框", price=8000.0, coef=True)
    c.templates["T-1"] = StoragePricingTemplate(template_id="T-1", family="F", name="模板一")
    c.boms["T-1"] = [
        StoragePricingBom(template_id="T-1", pn="S-FRM", qty=1, full_qty=1, is_scalable=False),
        StoragePricingBom(template_id="T-1", pn="SPEC-HDD", qty=6, full_qty=12, is_scalable=True),
    ]
    c.device_options["STO-1"] = [
        _opt("FRM", "底座", "单选", True, 1, 1, 1),
        _opt("CTL-A", "控制器", "单选", True, 2, 2, 2),
        _opt("CTL-B", "控制器", "单选", False, 2, 2, 3),
        _opt("HDD-8T", "硬盘", "数量", True, 12, 24, 4),
        _opt("HDD-16T", "硬盘", "数量", False, 0, 24, 5),
        _opt("ENC", "软件许可", "数量", True, 0, 1, 6),
    ]
    return c.refresh_formulas()


def _dev(**kw):
    base = dict(id=1, standard_id="STO-1", manufacturer="B", model="M", template_id="T-1", is_archived=False, bom_complete=True)
    base.update(kw)
    return StorageDevice(**base)


def test_standard_and_full_from_default_options(ctx):
    res = ctx.compute_device(_dev())
    assert res["bom_source"] == "device_bom" and res["price_source"] == "配置器"
    assert [ln["pn"] for ln in res["bom_lines"]] == ["FRM", "CTL-A", "HDD-8T", "ENC"]
    # 底座与控制器乘品牌系数 1.2；标配不含只在满配出现的许可
    std = 10000 * 1.2 + 2 * 5000 * 1.2 + 12 * 600
    full = 10000 * 1.2 + 2 * 5000 * 1.2 + 24 * 600 + 2000
    assert res["standard_exact"] == round(std, 2) and res["standard_price"] == 31200
    assert res["full_exact"] == round(full, 2) and res["full_price"] == 40400
    hdd = next(ln for ln in res["bom_lines"] if ln["pn"] == "HDD-8T")
    assert (hdd["qty"], hdd["full_qty"], hdd["is_scalable"], hdd["option_group"]) == (12.0, 24.0, True, "硬盘")
    ctl = next(ln for ln in res["bom_lines"] if ln["pn"] == "CTL-A")
    assert ctl["full_qty"] == 2.0 and ctl["is_scalable"] is False


def test_incomplete_configurator_falls_back_with_template_sizing(ctx):
    res = ctx.compute_device(_dev(bom_complete=False))
    assert res["bom_source"] == "template" and res["price_source"] == "模板（配置器未配齐）"
    assert res["standard_exact"] == round(8000 * 1.2 + 6 * 100, 2)
    # 走模板时自动推算仍生效（此处模板不在单框盘位名单，盘数保持模板值）
    assert [ln["pn"] for ln in res["bom_lines"]] == ["S-FRM", "SPEC-HDD"]


def test_force_template_ignores_configurator(ctx):
    tpl = ctx.compute_device(_dev(), force_template=True)
    assert tpl["bom_source"] == "template" and tpl["price_source"] == "模板"
    assert tpl["has_device_bom"] is True
    assert tpl["full_exact"] == round(8000 * 1.2 + 12 * 100, 2)


def test_configurator_view_groups_deltas_and_totals(ctx):
    view = ctx.configurator_view(_dev())
    assert view["in_use"] is True and view["has_options"] is True
    assert [g["group"] for g in view["groups"]] == ["底座", "控制器", "硬盘", "软件许可"]
    ctl = view["groups"][1]
    assert ctl["select_type"] == "单选"
    a, b = ctl["options"]
    assert a["is_default"] and a["delta"] is None and a["subtotal"] == 12000.0
    # 单选组：相对默认项的差价 = (7000 − 5000) × 1.2 × 2 控
    assert b["delta"] == 4800.0 and b["subtotal"] is None
    hdd = view["groups"][2]
    d8, d16 = hdd["options"]
    assert d8["unit_price"] == 600.0 and d8["subtotal"] == 7200.0 and d8["full_subtotal"] == 14400.0
    assert d16["unit_price"] == 900.0 and d16["delta"] is None and d16["subtotal"] is None
    assert hdd["standard_subtotal"] == 7200.0 and hdd["full_subtotal"] == 14400.0
    res = ctx.compute_device(_dev())
    assert view["standard_exact"] == res["standard_exact"] and view["full_exact"] == res["full_exact"]
    assert view["standard_price"] == res["standard_price"] and view["full_price"] == res["full_price"]
    # 备件价：ENC 无备件价，整组备件合计为空，不拿新品价顶替
    assert view["spare_standard_exact"] is None and view["spare_full_exact"] is None


def test_spare_totals_when_all_defaults_have_spare(ctx):
    ctx.device_options["STO-1"] = [o for o in ctx.device_options["STO-1"] if o.pn != "ENC"]
    view = ctx.configurator_view(_dev())
    assert view["spare_standard_exact"] == round(3000 * 1.2 + 2 * 1000 * 1.2 + 12 * 200, 2)
    assert view["spare_full_exact"] == round(3000 * 1.2 + 2 * 1000 * 1.2 + 24 * 200, 2)


def test_configurator_view_empty_state(ctx):
    view = ctx.configurator_view(_dev(standard_id="STO-NONE"))
    assert view["has_options"] is False and view["in_use"] is False
    assert view["groups"] == [] and view["standard_price"] is None


def test_non_default_options_do_not_change_price(ctx):
    before = ctx.compute_device(_dev())
    ctx.device_options["STO-1"].append(_opt("CTL-B", "底座", "单选", False, 1, 1, 9))
    after = ctx.compute_device(_dev())
    assert before["standard_exact"] == after["standard_exact"] and before["full_exact"] == after["full_exact"]


# ---------------------------------------------------------------------------
# 代际系数：只乘控制器和底座（apply_brand_coef 部件），配置器和模板兜底一致
# ---------------------------------------------------------------------------
def test_generation_coef_only_scales_base_parts_on_configurator(ctx):
    res = ctx.compute_device(_dev(generation_coef=0.75))
    c = 1.2 * 0.75
    assert res["standard_exact"] == round(10000 * c + 2 * 5000 * c + 12 * 600, 2)
    assert res["full_exact"] == round(10000 * c + 2 * 5000 * c + 24 * 600 + 2000, 2)
    hdd = next(ln for ln in res["bom_lines"] if ln["pn"] == "HDD-8T")
    assert hdd["brand_coef"] == 1.0 and hdd["subtotal"] == 7200.0
    view = ctx.configurator_view(_dev(generation_coef=0.75))
    assert view["standard_exact"] == res["standard_exact"] and view["full_exact"] == res["full_exact"]


def test_generation_coef_applies_on_template_fallback(ctx):
    res = ctx.compute_device(_dev(bom_complete=False, generation_coef=0.75))
    assert res["bom_source"] == "template"
    assert res["standard_exact"] == round(8000 * 1.2 * 0.75 + 6 * 100, 2)
    assert res["generation_coef"] == 0.75
    tpl = ctx.compute_device(_dev(generation_coef=0.75), force_template=True)
    assert tpl["full_exact"] == round(8000 * 1.2 * 0.75 + 12 * 100, 2)


def test_generation_coef_empty_means_one(ctx):
    assert ctx.compute_device(_dev(generation_coef=None))["standard_exact"] == ctx.compute_device(_dev())["standard_exact"]

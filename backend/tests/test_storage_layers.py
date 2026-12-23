"""存储部件库两层（D-068）：层级约束、类别参数校验、规格件命名与标注数据一致性（纯内存）。"""
from types import SimpleNamespace

import pytest

from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceOption,
    StoragePricingBom,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.storage_pricing.engine import StoragePricingContext
from app.storage_pricing.layers import (
    LAYER_CONCRETE,
    LAYER_SPEC,
    LAYER_UNIQUE,
    StorageLayerError,
    check_device_bom_ref,
    check_template_bom_ref,
    default_param_defs,
    iter_layer_errors,
    normalize_attrs,
    spec_key,
    spec_name,
    validate_part,
)
from app.storage_pricing.part_labels import (
    SPEC_ATTRS,
    SPEC_SPLITS,
    VENDOR_LABELS,
    WHOLE_MACHINE_PARTS,
    split_attrs,
)
from scripts.build_storage_pricing_v1_20261126 import PARTS


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


DEFS = default_param_defs()
DISK = {"capacity_gb": 960, "media": "SSD", "interface": "NVMe"}


def _part(pn, layer, part_class="硬盘", spec_pn=None, brand=None, attrs=None, formula="=1", source="官网"):
    return SimpleNamespace(
        pn=pn, layer=layer, part_class=part_class, spec_pn=spec_pn, brand=brand,
        attrs=dict(attrs if attrs is not None else DISK), price_formula=formula, price_value=None,
        price_source=source,
    )


SPEC = _part("STO-SSD-NVME960", LAYER_SPEC)
LOOKUP = {SPEC.pn: SPEC}.get


def test_every_existing_part_class_has_definitions():
    classes = {p[1] for p in PARTS} | {"控制器底座", "端口许可"}
    missing = sorted(c for c in classes if c not in DEFS)
    assert missing == []
    for cls, defs in DEFS.items():
        assert any(d.is_spec_basis for d in defs), cls


def test_spec_basis_for_disk_and_controller():
    assert [d.key for d in DEFS["硬盘"] if d.is_spec_basis] == ["capacity_gb", "media", "interface"]
    ctl = [d.key for d in DEFS["控制器模块"] if d.is_spec_basis]
    assert ctl[:2] == ["tier", "backend_gen"]


def test_spec_name_from_basis():
    assert spec_name("硬盘", DISK, DEFS["硬盘"]) == "960GB SSD NVMe 硬盘"
    assert spec_name("硬盘", {"capacity_gb": 3840, "media": "SSD", "interface": "SAS"}, DEFS["硬盘"]) == "3.84TB SSD SAS 硬盘"
    assert spec_name("硬盘", {"capacity_gb": 960}, DEFS["硬盘"]) is None


def test_normalize_attrs_types_and_required():
    out = normalize_attrs({"capacity_gb": "960", "media": "SSD", "interface": "NVMe", "form_factor": "2.5"}, DEFS["硬盘"])
    assert out["capacity_gb"] == 960 and out["form_factor"] == "2.5"
    with pytest.raises(StorageLayerError, match="必填"):
        normalize_attrs({"capacity_gb": 960, "media": "SSD"}, DEFS["硬盘"])
    with pytest.raises(StorageLayerError, match="不在"):
        normalize_attrs({**DISK, "media": "磁带"}, DEFS["硬盘"])
    with pytest.raises(StorageLayerError, match="数值"):
        normalize_attrs({**DISK, "capacity_gb": "大"}, DEFS["硬盘"])
    with pytest.raises(StorageLayerError, match="未定义"):
        normalize_attrs({**DISK, "color": "red"}, DEFS["硬盘"])
    assert normalize_attrs({"switch_class": "24口级", "sfp_included": "是"}, DEFS["SAN交换机"])["sfp_included"] is True


def test_spec_part_rules():
    validate_part(SPEC, LOOKUP, DEFS)
    with pytest.raises(StorageLayerError, match="不能挂"):
        validate_part(_part("STO-X", LAYER_SPEC, spec_pn="STO-SSD-NVME960"), LOOKUP, DEFS)
    with pytest.raises(StorageLayerError, match="品牌"):
        validate_part(_part("STO-X", LAYER_SPEC, brand="Intel"), LOOKUP, DEFS)
    with pytest.raises(StorageLayerError, match="层级"):
        validate_part(_part("STO-X", None), LOOKUP, DEFS)


def test_concrete_part_must_point_to_spec_of_same_class():
    validate_part(_part("X4011A", LAYER_CONCRETE, spec_pn=SPEC.pn, brand="NetApp"), LOOKUP, DEFS)
    with pytest.raises(StorageLayerError, match="必须填写"):
        validate_part(_part("X4011A", LAYER_CONCRETE), LOOKUP, DEFS)
    with pytest.raises(StorageLayerError, match="不存在"):
        validate_part(_part("X4011A", LAYER_CONCRETE, spec_pn="STO-NONE"), LOOKUP, DEFS)
    other = _part("X1", LAYER_CONCRETE, spec_pn=SPEC.pn)
    with pytest.raises(StorageLayerError, match="不是规格件"):
        validate_part(_part("X2", LAYER_CONCRETE, spec_pn="X1"), {"X1": other}.get, DEFS)
    ctl_spec = _part("STO-CTL", LAYER_SPEC, part_class="控制器模块",
                     attrs={"tier": "入门", "backend_gen": "SAS-3", "array_type": "混合"})
    with pytest.raises(StorageLayerError, match="类别不一致"):
        validate_part(_part("X3", LAYER_CONCRETE, spec_pn="STO-CTL"), {"STO-CTL": ctl_spec}.get, DEFS)


def test_unique_part_needs_price_and_source():
    validate_part(_part("ENC-1", LAYER_UNIQUE, brand="NetApp"), LOOKUP, DEFS)
    with pytest.raises(StorageLayerError, match="新品价"):
        validate_part(_part("ENC-1", LAYER_UNIQUE, formula=None), LOOKUP, DEFS)
    with pytest.raises(StorageLayerError, match="来源"):
        validate_part(_part("ENC-1", LAYER_UNIQUE, source=" "), LOOKUP, DEFS)
    with pytest.raises(StorageLayerError, match="spec_pn 应为空"):
        validate_part(_part("ENC-1", LAYER_UNIQUE, spec_pn=SPEC.pn), LOOKUP, DEFS)


def test_bom_reference_rules():
    concrete = _part("X4011A", LAYER_CONCRETE, spec_pn=SPEC.pn)
    unique = _part("ENC-1", LAYER_UNIQUE)
    check_template_bom_ref(SPEC.pn, SPEC)
    for p in (concrete, unique):
        with pytest.raises(StorageLayerError, match="模板 BOM 只能引用规格件"):
            check_template_bom_ref(p.pn, p)
        check_device_bom_ref(p.pn, p)
    with pytest.raises(StorageLayerError, match="型号 BOM 只能引用具体件或独有件"):
        check_device_bom_ref(SPEC.pn, SPEC)
    with pytest.raises(StorageLayerError, match="不存在"):
        check_device_bom_ref("NOPE", None)


def test_iter_layer_errors_reports_all_violations():
    concrete = _part("X4011A", LAYER_CONCRETE, spec_pn=SPEC.pn)
    tpl = [SimpleNamespace(template_id="T-1", pn="X4011A"), SimpleNamespace(template_id="T-1", pn=SPEC.pn)]
    dev = [SimpleNamespace(standard_id="STO-1", pn=SPEC.pn)]
    errs = iter_layer_errors([SPEC, concrete], tpl, dev, DEFS)
    assert len(errs) == 2
    assert any("T-1" in e for e in errs) and any("STO-1" in e for e in errs)


def _sto_classes():
    classes = {p[0]: p[1] for p in PARTS}
    classes.update({pn: "控制器底座" for pn in SPEC_ATTRS if pn.startswith(("STO-CTL-HYB-", "STO-CTL-AFA-", "STO-ENG-"))})
    classes.setdefault("STO-LIB-EXP", "磁带库体")
    return classes


def test_sto_spec_attrs_are_valid_and_unique():
    classes = _sto_classes()
    keys = {}
    specs = {pn: attrs for pn, attrs in SPEC_ATTRS.items()}
    for new_pn, base_pn, _desc, _tpls in SPEC_SPLITS:
        specs[new_pn] = split_attrs(new_pn, base_pn)
        classes[new_pn] = classes[base_pn]
    for pn, attrs in specs.items():
        cls = classes[pn]
        part = _part(pn, LAYER_SPEC, part_class=cls, attrs=attrs)
        norm = validate_part(part, LOOKUP, DEFS)
        key = (cls, spec_key(norm, DEFS[cls]))
        assert key not in keys, f"{pn} 与 {keys.get(key)} 规格依据相同"
        keys[key] = pn


def test_vendor_labels_point_to_known_specs():
    split_pns = {s[0] for s in SPEC_SPLITS}
    for pn, (layer, spec_pn, brand, _attrs) in VENDOR_LABELS.items():
        assert not pn.startswith("STO-")
        assert brand
        if layer == LAYER_CONCRETE:
            assert spec_pn in SPEC_ATTRS or spec_pn in split_pns, pn
        else:
            assert layer == LAYER_UNIQUE and spec_pn is None
    assert not set(VENDOR_LABELS) & set(WHOLE_MACHINE_PARTS)
    assert len(VENDOR_LABELS) + len(WHOLE_MACHINE_PARTS) == 98


def _opt(pn, qty, max_qty, group="硬盘", select_type="数量", is_default=True, sort_order=1):
    return StorageDeviceOption(standard_id="STO-1", option_group=group, select_type=select_type, pn=pn,
                               is_default=is_default, default_qty=qty, max_qty=max_qty, sort_order=sort_order)


def test_engine_ignores_persisted_adjustments():
    ctx = StoragePricingContext()
    assert not hasattr(ctx, "adjustments")
    ctx.parts["X1"] = StoragePricingPart(pn="X1", part_class="硬盘", apply_brand_coef=False, price_value=100.0)
    ctx.device_options["STO-1"] = [_opt("X1", 2, 4)]
    ctx.refresh_formulas()
    dev = StorageDevice(id=1, standard_id="STO-1", manufacturer="X", model="M", is_archived=False)
    res = ctx.compute_device(dev)
    assert res["bom_source"] == "device_bom" and res["standard_exact"] == 200.0
    trial = ctx.compute_device(dev, extra_adjustments=[{"action": "改数量", "pn": "X1", "qty": 3}])
    assert trial["standard_exact"] == 300.0


def _ctx_with_template_and_own_bom():
    ctx = StoragePricingContext()
    ctx.parts["S1"] = StoragePricingPart(pn="S1", part_class="硬盘", apply_brand_coef=False, price_value=50.0)
    ctx.parts["X1"] = StoragePricingPart(pn="X1", part_class="硬盘", apply_brand_coef=False, price_value=100.0)
    ctx.templates["T-1"] = StoragePricingTemplate(template_id="T-1", family="F", name="模板")
    ctx.boms["T-1"] = [StoragePricingBom(template_id="T-1", pn="S1", qty=3, full_qty=6, is_scalable=False)]
    ctx.device_options["STO-1"] = [_opt("X1", 1, 1)]
    ctx.refresh_formulas()
    return ctx


def test_incomplete_device_bom_falls_back_to_whole_template():
    ctx = _ctx_with_template_and_own_bom()
    dev = StorageDevice(id=1, standard_id="STO-1", manufacturer="X", model="M", template_id="T-1",
                        is_archived=False, bom_complete=False)
    res = ctx.compute_device(dev)
    assert res["bom_source"] == "template"
    assert res["has_device_bom"] is True and res["bom_complete"] is False
    assert res["price_source"] == "模板（配置器未配齐）"
    assert [ln["pn"] for ln in res["bom_lines"]] == ["S1"]
    assert res["standard_exact"] == 150.0


def test_complete_device_bom_is_used_alone():
    ctx = _ctx_with_template_and_own_bom()
    dev = StorageDevice(id=1, standard_id="STO-1", manufacturer="X", model="M", template_id="T-1",
                        is_archived=False, bom_complete=True)
    res = ctx.compute_device(dev)
    assert res["bom_source"] == "device_bom" and res["price_source"] == "配置器"
    assert [ln["pn"] for ln in res["bom_lines"]] == ["X1"]
    assert res["standard_exact"] == 100.0


def test_incomplete_without_template_is_unpriced():
    ctx = _ctx_with_template_and_own_bom()
    dev = StorageDevice(id=1, standard_id="STO-1", manufacturer="X", model="M", template_id=None,
                        is_archived=False, bom_complete=False)
    res = ctx.compute_device(dev)
    assert res["standard_price"] is None and res["price_source"] == "未定价"

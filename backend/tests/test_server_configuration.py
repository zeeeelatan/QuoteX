"""配置类型与三层配置（阶段 5，D-040）。不连接数据库。"""
from types import SimpleNamespace as NS

import pytest

from app.server_pricing.configuration import check_model_adjustments, model_warnings, quote_price
from app.server_pricing.engine import PricingContext, config_type_id


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


def _part(pn, cls, price, sub="", flag=None, nature=None):
    return NS(pn=pn, alias=None, part_class=cls, part_subclass=sub, exclusion_flag=flag, description=pn,
              price_formula=None, price_value=price, price_nature=nature)


PARTS = [
    _part("CPU-A", "CPU", 1000), _part("CPU-B", "CPU", 2000), _part("MEM4", "内存", 100, "DDR4"),
    _part("MEM5", "内存", 300, "DDR5"), _part("SSD", "硬盘", 150), _part("HDD", "硬盘", 200),
    _part("RAID", "RAID/HBA", 300), _part("GPU", "GPU", 5000, flag="GPU"),
    _part("DELL-BASE-R760", "底座", 40000), _part("OTHER-BASE", "底座", 20000),
]
TEMPLATE = NS(template_id="T-R2-2S-D4", socket="2S", base_formula=None, base_value=10000, evidence=None,
              direct_models=None, base_generation="SKL", form="2U机架双路", standard_config="")
BOMS = [NS(template_id="T-R2-2S-D4", pn="MEM4", qty=4, qty_rule="内存半槽"),
        NS(template_id="T-R2-2S-D4", pn="SSD", qty=1, qty_rule=None),
        NS(template_id="T-R2-2S-D4", pn="HDD", qty=2, qty_rule="数据盘"),
        NS(template_id="T-R2-2S-D4", pn="RAID", qty=1, qty_rule="盘位≥8")]
CPU_MAP = [NS(socket="2S", generation="SKL", tier="标准", pn="CPU-A", qty=2)]


def _ctx(adjustments=()):
    return PricingContext(params=[], parts=PARTS, cpu_maps=CPU_MAP, templates=[TEMPLATE], boms=BOMS,
                          brands=[NS(manufacturer="X", coefficient=1.5)], adjustments=list(adjustments))


def _device(**kw):
    base = dict(id=1, standard_id="S1", manufacturer="X", model="M1", alias=None, template_id="T-R2-2S-D4",
                generation="SKL", tier="标准", machine_class="通用服务器", original_price=None, eos_date=None,
                eosl_date=None, date_basis=None, memory_slots=16, max_drives=12, cpu_sockets=2,
                generation_basis="规格处理器")
    base.update(kw)
    return NS(**base)


def _adj(action, pn=None, new_pn=None, qty=None, id=None, sid="S1"):
    return NS(id=id, standard_id=sid, action=action, pn=pn, new_pn=new_pn, qty=qty, reason="测试", operator=None)


# 标准配置：CPU 2×1000、底座 10000 乘品牌系数 1.5；内存 8 条（16 槽 ÷ 2）×100；
# 硬盘 1 块固定 SSD 150 + 数据盘 max(2, 12 ÷ 4) − 1 = 2 块 ×200；12 盘位 ≥ 8 计 RAID 300
STANDARD = (2000 + 10000) * 1.5 + 800 + 150 + 400 + 300


def test_config_type_id():
    assert config_type_id("T-R2-2S-D4", "SKL", "标准") == "CFG-R2-2S-D4-SKL-STD"
    assert config_type_id("T-HGX8-D5", "AMD9", "高配") == "CFG-HGX8-D5-AMD9-HIGH"
    assert config_type_id(None, "SKL", "标准") is None


def test_standard_lines_sum_to_engine_amounts():
    out = _ctx().compute_device(_device(), with_lines=True)
    assert out["corrected_price"] == STANDARD
    assert out["config_type_id"] == "CFG-R2-2S-D4-SKL-STD"
    lines = {x["pn"]: x for x in out["config_lines"]}
    assert lines["MEM4"]["qty"] == 8 and lines["MEM4"]["full_qty"] == 16
    assert lines["HDD"]["qty"] == 2 and lines["HDD"]["full_qty"] == 11
    parts = sum(x["subtotal"] for x in out["config_lines"] if x["kind"] == "BOM")
    assert parts == out["memory_price"] + out["disk_price"] + out["raid_price"] + out["gpu_price"]
    assert out["adjust_price"] == 0 and out["config_adjusted"] == "无"


def test_model_adjustments_priced_without_brand_coefficient():
    adjs = [_adj("新增", "GPU", qty=1, id=1), _adj("改数量", "MEM4", qty=10, id=2), _adj("移除", "RAID", id=3),
            _adj("替换", "SSD", "HDD", id=4)]
    out = _ctx(adjs).compute_device(_device(), with_lines=True)
    assert out["adjust_price"] == 5000 + 200 - 300 + 50
    assert out["corrected_price"] == STANDARD + 4950
    # 满配：内存满配 16 条不受「改数量 10」影响，GPU / RAID / 替换同额计入
    assert out["adjust_full_price"] == 5000 - 300 + 50
    assert out["config_adjusted"] == "有型号调整"
    assert not out["warnings"]


def test_cpu_replacement_keeps_brand_coefficient():
    out = _ctx([_adj("替换", "CPU-A", "CPU-B", id=1)]).compute_device(_device())
    assert out["cpu_pn"] == "CPU-B"
    assert out["corrected_price"] == STANDARD + 2000 * 1.5


@pytest.mark.parametrize("adj, message", [
    (_adj("改数量", "MEM4", qty=20), "内存 20 条 > 16 个槽"),
    (_adj("改数量", "CPU-A", qty=4), "CPU 4 颗 > 2 路"),
    (_adj("新增", "CPU-B", qty=1), "CPU 不能新增"),
    (_adj("移除", "底座"), "底座只能替换为底座部件"),
    (_adj("改数量", "底座", qty=2), "底座只能替换为底座部件"),
    (_adj("替换", "底座", "MEM4"), "底座只能替换为部件类"),
    (_adj("替换", "MEM4", "SSD"), "部件类不一致"),
    (_adj("新增", "MEM4", qty=2), "已在配置中"),
    (_adj("移除", "NOPE"), "配置中没有"),
])
def test_invalid_model_adjustments_block_save(adj, message):
    errors = check_model_adjustments(_ctx(), _device(), [adj], adj)
    assert any(message in e for e in errors), errors


def test_dell_base_part_uses_brand_coefficient_one():
    """Dell 独有底座部件乘品牌系数 1，不再乘戴尔（此处厂商）0.86/1.5。"""
    out = _ctx([_adj("替换", "底座", "DELL-BASE-R760", id=1)]).compute_device(_device(), with_lines=True)
    # 标准：CPU 2000×1.5 + 底座 40000×1 + 内存 800 + 盘 550 + RAID 300
    assert out["base_price"] == 40000
    assert out["base_pn"] == "DELL-BASE-R760"
    assert out["base_brand_coefficient"] == 1.0
    assert out["brand_coefficient"] == 1.5
    assert out["adjust_price"] == 0
    assert out["corrected_price"] == (2000 * 1.5) + 40000 + 800 + 150 + 400 + 300


def test_non_dell_base_part_keeps_brand_coefficient():
    out = _ctx([_adj("替换", "底座", "OTHER-BASE", id=1)]).compute_device(_device())
    assert out["base_brand_coefficient"] == 1.5
    assert out["corrected_price"] == (2000 + 20000) * 1.5 + 800 + 150 + 400 + 300


def test_generation_coef_only_scales_base():
    """代际系数只乘底座；空值等于 1；模板路径（无型号调整）同样生效。"""
    plain = _ctx().compute_device(_device())
    assert _ctx().compute_device(_device(generation_coef=None))["corrected_price"] == plain["corrected_price"]
    half = _ctx().compute_device(_device(generation_coef=0.5))
    # 底座从 10000 变为 5000，再乘品牌 1.5 → 相对标准少 5000×1.5
    assert half["generation_coef"] == 0.5
    assert half["corrected_price"] == STANDARD - 5000 * 1.5
    # 模板回退 / 无调整路径：只有 generation_coef，无底座替换
    assert half["base_pn"] == "底座"
    assert half["config_adjusted"] == "无"


def test_generation_coef_with_dell_base_replacement():
    out = _ctx([_adj("替换", "底座", "DELL-BASE-R760", id=1)]).compute_device(
        _device(generation_coef=0.8))
    # 底座 40000×0.8×1 + CPU 2000×1.5 + 其余
    assert out["corrected_price"] == (2000 * 1.5) + 40000 * 0.8 + 800 + 150 + 400 + 300


def test_duplicate_adjustment_on_same_line_blocked():
    first = _adj("改数量", "MEM4", qty=10, id=1)
    second = _adj("移除", "MEM4")
    errors = check_model_adjustments(_ctx([first]), _device(), [first, second], second)
    assert any("已有一条" in e for e in errors)


def test_invalid_stored_adjustment_lowers_confidence():
    out = _ctx([_adj("移除", "NOPE", id=1)]).compute_device(_device())
    assert out["corrected_price"] == STANDARD
    assert out["confidence"] == "D"


def test_memory_generation_warning():
    data = {"action": "替换", "pn": "MEM4", "new_pn": "MEM5"}
    assert model_warnings(_ctx(), _device(), data) == ["MEM5 为 DDR5，模板 T-R2-2S-D4 为 DDR4"]


def test_quote_layer_only_warns():
    out = quote_price(_ctx(), _device(), adjustments=[{"action": "改数量", "pn": "HDD", "qty": 20}])
    assert out["model_price"] == STANDARD
    assert out["quote_price"] == STANDARD + 18 * 200
    assert any("报价层只提示" in w for w in out["warnings"])

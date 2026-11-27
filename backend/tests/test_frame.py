from types import SimpleNamespace

import pytest

from app.server_pricing import frame
from app.server_pricing.chassis import external_parts, module_bays, slot_width
from app.server_pricing.engine import FormulaError

C_CLASS = "HPE BladeSystem c-Class"


@pytest.fixture(autouse=True)
def setup_database():
    yield


class StubContext:
    def __init__(self, prices, params=None, parts=(), full_prices=None):
        self.prices, self.params, self.parts = prices, params or {}, list(parts)
        self.full_prices = full_prices or {}

    def compute_device(self, d, with_lines=False, bare_chassis=False):
        p = self.prices.get(d.id)
        full = self.full_prices.get(d.id, p)
        return {"corrected_price": p, "full_price": full, "confidence": "D" if p is not None else None,
                "price_status": "已计价" if p is not None else "需人工定价", "warnings": []}

    def symbol(self, name):
        if name not in self.params:
            raise FormulaError(name)
        return self.params[name]

    def part_price(self, pn):
        return next((p.price for p in self.parts if p.pn == pn), None)


def dev(id, model, cls, family=C_CLASS, slots=None, note=None, template=None):
    return SimpleNamespace(id=id, model=model, manufacturer="惠普", machine_class=cls, chassis_family=family,
                           node_slots=slots, chassis_note=note, template_id=template)


C7000 = dev(1, "BLC7000", "刀片机箱", slots=16)
C3000 = dev(2, "BLC3000", "刀片机箱", slots=8)
BL460 = dev(3, "ProLiant BL BL460C Gen10", "刀片", template="T-BL-2S-D4")
BL890 = dev(4, "BL890c i2", "小型机", note="四宽全高刀片（占 4 个全高槽位），仅 c7000")
CTX = StubContext({1: 50000, 2: 30000, 3: 36000, 4: 32000}, {"K_ICM_ETH": 0.5, "K_ICM_PT": 0.15, "K_ICM_FC": 0.4})


def test_slot_width():
    assert slot_width(None, "T-BL-2S-D4") == 1
    assert slot_width(None, "T-BL-4S-D4") == 2
    assert slot_width("双宽全高刀片（占 2 个全高槽位）") == 4
    assert slot_width("四宽全高刀片（占 4 个全高槽位），仅 c7000") == 8
    assert slot_width("双节点半宽刀片（2 个双路节点，占 1 个半宽槽位）", "T-BL-4S-D3") == 1


def test_bays_and_external():
    assert module_bays(C_CLASS, "BLC7000 G3") == 8
    assert module_bays(C_CLASS, "BL C3000刀箱") == 4
    assert module_bays("IBM / 联想 BladeCenter", "BladeCenter HT") == 8
    assert module_bays("IBM / 联想 BladeCenter", "BladeCenter H") == 10
    assert module_bays("曙光 TC 刀片", "TC4600") is None
    assert external_parts("Cisco UCS 5100", "UCS 5108")
    assert external_parts("Cisco UCS 5100", "UCS-SP-MINI") == []


def test_compose_default_modules():
    r = frame.compose(CTX, C7000, [(BL460, 16)])
    assert r["warnings"] == []
    assert r["modules"][0]["qty"] == 2 and r["modules"][0]["unit_price"] == 25000
    assert r["total"] == 50000 + 16 * 36000 + 2 * 25000
    assert r["reference_total"] == 676000 and r["confidence"] == "D"
    assert r["slots"] == {"capacity": 16, "used": 16, "min_chassis": 1}


def test_compose_warnings():
    r = frame.compose(CTX, C3000, [(BL460, 10), (BL890, 1)], [{"type": "直通", "qty": 6}])
    text = "；".join(r["warnings"])
    assert "BL890c i2 不支持 BLC3000" in text
    assert "至少需 2 台机箱" in text
    assert "超过机箱模块位" in text
    assert r["reference_total"] is None
    assert r["total"] == 30000 + 10 * 36000 + 6 * 4500


def test_compose_full_width_and_chassis_qty():
    r = frame.compose(CTX, C7000, [(BL890, 4)], chassis_qty=2)
    assert r["slots"]["used"] == 32 and r["slots"]["min_chassis"] == 2
    assert not any("槽位不足" in w for w in r["warnings"])
    assert r["modules"][0]["qty"] == 4


def test_compose_no_modules_and_bad_chassis():
    r = frame.compose(CTX, C7000, [], [])
    assert "未配刀片 / 节点" in r["warnings"]
    assert any(w.startswith("未配互联模块") for w in r["warnings"])
    with pytest.raises(ValueError):
        frame.compose(CTX, BL460, [])


def test_engine_other_bucket():
    from app.server_pricing.engine import NO_CPU_SOCKET, PricingContext
    part = lambda pn, cls, price: SimpleNamespace(pn=pn, alias=None, part_class=cls, part_subclass=None,
                                                 exclusion_flag=None, description=None, price_value=price,
                                                 price_formula=None, price_nature=None)
    ctx = PricingContext(
        params=[], brands=[SimpleNamespace(manufacturer="惠普", coefficient=1.1)],
        parts=[part("CPU-NONE", "CPU", 0), part("CH-PSU", "机箱部件", 200), part("CH-BODY", "机箱部件", 3000)],
        cpu_maps=[SimpleNamespace(socket=NO_CPU_SOCKET, generation="通用", tier="通用", pn="CPU-NONE", qty=0)],
        templates=[SimpleNamespace(template_id="T-CH-X", socket=NO_CPU_SOCKET, base_value=0, base_formula=None,
                                   evidence=None, direct_models=None, base_generation=None)],
        boms=[SimpleNamespace(template_id="T-CH-X", pn="CH-BODY", qty=1, qty_rule=None),
              SimpleNamespace(template_id="T-CH-X", pn="CH-PSU", qty=6, qty_rule=None)])
    d = SimpleNamespace(id=1, standard_id="X-1", manufacturer="惠普", model="c7000", template_id="T-CH-X",
                        machine_class="刀片机箱", generation="通用", tier="通用", original_price=None,
                        memory_slots=None, max_drives=None, cpu_sockets=None, generation_basis=None,
                        eos_date=None, eosl_date=None, date_basis=None, release_date=None)
    out = ctx.compute_device(d)
    assert out["other_price"] == 4200
    assert out["corrected_price"] == 4200


def test_full_box_example_uses_four_full_nodes():
    dl = dev(10, "DL2000", "多节点机箱", family="HPE ProLiant e2000", slots=4)
    node = dev(11, "DL170e G6", "高密", family="HPE ProLiant e2000")
    ctx = StubContext({10: 23039, 11: 30000}, full_prices={11: 36000})
    ex = frame.example_for(ctx, dl, [node])
    assert ex["kind"] == "满配整箱：4 × DL170e G6"
    assert ex["chassis"]["unit_price"] == 23039
    assert ex["members"][0]["qty"] == 4 and ex["members"][0]["unit_price"] == 36000
    assert ex["total"] == 23039 + 4 * 36000
    assert ex["modules"] == []


def test_example_for_member_and_chassis():
    ex = frame.example_for(CTX, BL890, [C3000, C7000])
    assert ex["chassis"]["model"] == "BLC7000" and ex["members"][0]["qty"] == 2
    ex = frame.example_for(CTX, BL460, [C3000, C7000])
    assert ex["members"][0]["qty"] == 16
    ex = frame.example_for(CTX, C7000, [BL460])
    assert ex["members"] == [] and ex["warnings"] == []

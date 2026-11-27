import pytest

from app.server_pricing.chassis import classify, compatible, full_box_spec


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


HP, DELL, HW, IBM, LNV, CISCO, SUN = ("惠普&慧与/HP&HPE", "戴尔&易安信/DELL&EMC", "华为/HUAWEI", "国际商业机器/IBM",
                                      "联想/Lenovo", "思科/Cisco", "甲骨文&SUN/ORACLE&SUN")


@pytest.mark.parametrize("mfr,model,cls,family", [
    (HP, "BL C7000刀箱", "刀片机箱", "HPE BladeSystem c-Class"),
    (HP, "BLC3000", "刀片机箱", "HPE BladeSystem c-Class"),
    (HP, "ProLiant BL BL460C Gen10", "刀片", "HPE BladeSystem c-Class"),
    (HP, "WS460c Gen9", "刀片", "HPE BladeSystem c-Class"),
    (HP, "BL860C i4", "小型机", "HPE BladeSystem c-Class"),
    (HP, "Synergy SY480 Gen10", "刀片", "HPE Synergy"),
    (HP, "Synergy 12000", "刀片机箱", "HPE Synergy"),
    (HP, "BL920s", "刀片", "HPE Superdome X"),
    (HP, "ProLiant XL XL170r Gen10", "高密", "HPE Apollo 2000"),
    (HP, "DL2000", "多节点机箱", "HPE ProLiant e2000"),
    (HP, "e2000 G6", "多节点机箱", "HPE ProLiant e2000"),
    (HP, "DL170e G6", "高密", "HPE ProLiant e2000"),
    (DELL, "M1000E刀箱", "刀片机箱", "Dell PowerEdge M1000e"),
    (DELL, "PowerEdge M630", "刀片", "Dell PowerEdge M1000e"),
    (DELL, "PowerEdge MX740c", "刀片", "Dell PowerEdge MX7000"),
    (DELL, "FX2s", "多节点机箱", "Dell PowerEdge FX2"),
    (DELL, "PowerEdge C6420", "高密", "Dell PowerEdge C6400"),
    (HW, "E9000H-4 Chassis", "刀片机箱", "华为 / 超聚变 E9000"),
    (HW, "CH121 V5", "刀片", "华为 / 超聚变 E9000"),
    (HW, "BH622 V2", "刀片", "华为 E6000"),
    (IBM, "BladeCenter H", "刀片机箱", "IBM / 联想 BladeCenter"),
    (IBM, "JS12", "小型机", "IBM / 联想 BladeCenter"),
    (LNV, "BladeCenter HS22V", "刀片", "IBM / 联想 BladeCenter"),
    (LNV, "Enterprise Chassis", "刀片机箱", "IBM / 联想 Flex System"),
    (LNV, "ThinkSystem SN550", "刀片", "IBM / 联想 Flex System"),
    (CISCO, "UCS UCS B200 M3", "刀片", "Cisco UCS 5100"),
    (CISCO, "UCS-SP-MINI", "刀片机箱", "Cisco UCS 5100"),
    (SUN, "BLADE X4-2B", "刀片", "Sun Blade 6000"),
    (SUN, "BLADE 6048", "刀片机箱", "Sun Blade 6000"),
])
def test_family(mfr, model, cls, family):
    f, _ = classify(mfr, model, cls)
    assert f is not None and f.name == family


def test_chassis_type_and_non_members():
    assert classify("曙光/Sugon", "TC4600E", "刀片机箱")[0].name == "曙光 TC 刀片"
    assert classify("曙光/Sugon", "TC4600E G3", "多节点机箱")[0].name == "曙光 TC4600E / T 多节点"
    assert classify(HP, "ProLiant DL DL380 Gen10", "主流机架(1-2路)") == (None, None)
    assert classify(HP, "DL2000", "备份一体机") == (None, None)
    assert full_box_spec(HP, "DL2000", "多节点机箱").node_model == "DL170e G6"
    assert full_box_spec(HP, "DL2000", "主流机架(1-2路)") is None
    assert classify(CISCO, "UCS C220 M5", "主流机架(1-2路)") == (None, None)


def test_member_notes():
    assert "仅 c7000" in classify(HP, "BL890c i2", "小型机")[1]
    assert "UCS Mini 不支持" in classify(CISCO, "UCS UCS B230 M2", "刀片")[1]
    assert classify(CISCO, "UCS UCS B200 M3", "刀片")[1] is None


def test_member_excludes():
    c = "HPE BladeSystem c-Class"
    assert not compatible(c, "BL890c i2", "BLC3000")
    assert compatible(c, "BL890c i2", "BLC7000 G3")
    assert compatible(c, "ProLiant BL BL460C Gen10", "BL C3000刀箱")
    assert not compatible("Cisco UCS 5100", "UCS UCS B230 M2", "UCS-SP-MINI")
    assert compatible("Cisco UCS 5100", "UCS UCS B200 M4", "UCS-SP-MINI")
    assert compatible(None, "x", "y")

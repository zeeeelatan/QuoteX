import pytest

from app.server_pricing.minicomputer import base_formula, classify, machine_class

IBM, SUN, FJ, HP = "国际商业机器/IBM", "甲骨文&SUN/ORACLE&SUN", "富士通/Fujitsu", "惠普&慧与/HP&HPE"


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


@pytest.mark.parametrize("mfr,series,model,expected", [
    (IBM, "Power Systems", "Power 730(8231-E2B)", ("P7", "E", 2)),
    (IBM, "Power Systems", "Power 710(8231-E2B)", ("P7", "E", 1)),
    (IBM, "Power Systems", "8408-44E", ("P8", "M", 4)),
    (IBM, "Power Systems", "Power S1022（9105-22A）", ("P10", "E", 2)),
    (IBM, "Power Systems", "P6 570(9117-MMA)", ("P6", "M", 4)),
    (IBM, "System p", "P550", ("P5", "E", 4)),
    (IBM, "System i", "i550(9406-550)", ("P5", "E", 2)),
    (IBM, "System i", "i570 Express(9406-570)", ("P5", "M", 4)),
    (IBM, "System i", "i595(9406-595)", ("P5", "H", 8)),
    (IBM, "System i", "i570(9406-MMA)", ("P6", "M", 4)),
    (IBM, "pSeries", "P690 61D(7040-61D)", ("P4", "H", 8)),
    (IBM, "BladeCenter", "JS22", ("P6", "B", 2)),
    ("新云东方/xin yun dong fang", "NA7000", "NA7844C", ("P8", "M", 4)),
    ("浪潮/Inspur", "K1", "K950", ("IT93", "H", 8)),
    (SUN, "Ultra", "Ultra 450", ("US2", "E", 4)),
    (SUN, "Ultra", "Ultra 45", ("US3", "W", 1)),
    (SUN, "Enterprise", "Enterprise 4500", ("US2", "M", 4)),
    (SUN, "SPARC T", "T4-1", ("T4", "E", 1)),
    (SUN, "SPARC T", "T8-4", ("M8", "M", 4)),
    (SUN, "SPARC Enterprise", "M9000-64", ("S64VII", "H", 16)),
    (FJ, "PrimePower", "PrimePower850", ("S64V", "M", 4)),
    (HP, "Integrity", "rx2800 i6", ("IT97", "E", 2)),
    (HP, "Integrity", "BL890C", ("IT93", "B", 8)),
    (HP, "HP9000", "RP7420", ("PA", "M", 8)),
    (HP, "AlphaServer", "ALPHA GS1280", ("EV7", "H", 16)),
    ("Stratus/Stratus", "ftServer", "Stratus ftServer 4900", ("SKL", "M", 2)),
    ("曙光/Sugon", "EP", "EP450-GF", ("OPT8", "M", 4)),
    ("曙光/Sugon", "EP", "EP450-GF2", ("OPT8", "M", 4)),
])
def test_classify_minicomputer(mfr, series, model, expected):
    m = classify(mfr, series, model)
    assert m.kind == "小型机"
    assert (m.generation, m.level, m.sockets) == expected


@pytest.mark.parametrize("mfr,model,kind", [
    (SUN, "X4170 M2", "x86"),
    (SUN, "V40z", "x86"),
    (SUN, "Ultra 40", "x86"),
    (HP, "Superdome Flex", "x86"),
    (IBM, "7042-CR9 HMC", "HMC"),
])
def test_classify_non_minicomputer(mfr, model, kind):
    assert classify(mfr, "", model).kind == kind


def test_template_and_formula():
    m = classify(HP, "Integrity", "BL870C i2")
    assert m.template_id == "T-MINI-IA64-B4S-D3"
    assert base_formula("IA64", "B", 4) == "=ROUND(B_MINI_B*2*K_MINI_IA64,0)"
    assert base_formula("POWER", "E", 2) == "=ROUND(B_MINI_E*K_MINI_POWER,0)"
    assert base_formula("FT", "M", 2) == "=ROUND(P_FT_M,0)"
    assert base_formula("OPTERON", "M", 4, "D2") == "=ROUND(B_MINI_M*K_MINI_OPTERON,0)"
    assert classify(IBM, "", "7042-CR9 HMC").template_id == "T-MINI-HMC"


def test_machine_class():
    assert machine_class(classify(IBM, "", "7042-CR9 HMC")) == "小型机管理控制台（HMC）"
    assert machine_class(classify(IBM, "Power", "9009-22A")) == "小型机"


def test_in_sale_template():
    assert classify(IBM, "Power", "9105-22A").template_id == "T-MINI-POWER-E2S-NEW"
    assert classify(SUN, "SPARC", "T8-1").template_id == "T-MINI-SPARC-E1S-NEW"
    assert classify(IBM, "Power", "9009-22A").template_id == "T-MINI-POWER-E2S-D4"
    assert classify("曙光/Sugon", "EP", "EP450-GF").template_id == "T-MINI-OPTERON-M4S-D2"
    assert classify("曙光/Sugon", "EP", "EP450-GF2").template_id == "T-MINI-OPTERON-M4S-D2"
    assert base_formula("POWER", "E", 2, "NEW") == "=ROUND(B_MINI_NEW_E,0)"
    assert base_formula("SPARC", "M", 4, "NEW") == "=ROUND(B_MINI_NEW_M,0)"

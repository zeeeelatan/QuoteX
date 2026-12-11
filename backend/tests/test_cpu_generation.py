import pytest

from app.server_pricing.cpu_generation import classify, classify_text, proposed_generation


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


@pytest.mark.parametrize("text, gen", [
    ("处理器：支持1到2个英特尔®至强® 5200、6200、8200系列可扩展处理器", "CL"),
    ("最多可支持4个英特尔®至强®可扩展处理器Platinum 8100系列、Gold 6100系列", "SKL"),
    ("Two 3rd Gen Intel Xeon Scalable processors", "ICX"),
    ("支持2颗第四代英特尔®至强®可扩展处理器 | 芯片组：Emmitsburg", "SPR"),
    ("Two Intel® Xeon® 6 series processors", "XEON6"),
    ("支持 2 个英特尔® 至强® E5-2600V3/V4", "HSW"),
    ("最大支持4颗Intel Xeon E7-4800V2/V3/V4 & 8800V2/V3/V4", "HSW"),
    ("最多8颗Intel® Xeon® E7-8800 v2（Ivy Bridge-EX）", "SNB"),
    ("Intel Xeon Processor E-2200 family", "E"),
    ("Intel Xeon 6300 series", "E"),
    ("Six-core Intel Xeon 5600 series processors", "NHM"),
    ("AMD Opteron TM 4000 processor series", "NHM"),
    ("支持 AMD Opteron 6100、 6200系列多核处理器", "NHM"),
    ("CPU型号：AMD Opteron 870", "OLD"),
    ("Chipset：Intel E7520", "OLD"),
    ("Intel chipset is E7520", "OLD"),
    ("含超线程（HT）技术的英特尔® 奔腾® 4 处理器", "OLD"),
    ("Processor Type：AMD EPYC™ 9004/9005 Series", "AMD9"),
    ("AMD EPYC 4th Generation 9004", "AMD9"),
    ("CPU类型：AMD Rome/Milan处理器", "AMD"),
    ("板载四颗腾云S2500，单颗处理器:64核心", "S2500"),
    ("CPU型号：FT-2000+/64", "FT64"),
    ("支持2颗海光7300或5300系列处理器", "HYGON"),
    ("四路鲲鹏920 7260/5250/5230处理器", "KP"),
    ("NVIDIA 72-core NVIDIA Grace CPU on GH200 Grace Hopper™ Superchip", "GRACE"),
    ("Ampere Altra Max M128-30", "ALTRA"),
])
def test_classify_text(text, gen):
    assert classify_text(text)[0] == gen


@pytest.mark.parametrize("text", [
    "Romely platform",           # 不是 AMD Rome
    "featuring dual sockets",    # 不是 Turin
    "Intel Pentium G4400",       # 普通奔腾不判 OLD
    "XD2000 system",             # 不是飞腾 D2000
])
def test_no_false_match(text):
    assert classify_text(text)[0] is None


def test_only_cpu_fields_are_read():
    fields = [("内存", "DDR4 2933 Ice Lake 兼容"), ("处理器", "Intel Xeon E5-2600 v4")]
    assert classify(fields)[0] == "HSW"


def test_weak_evidence_keeps_same_platform():
    fields = [("芯片组", "Intel C621")]
    assert proposed_generation("CL", fields) == (None, None)
    assert proposed_generation("HSW", fields)[0] == "SKL"


def test_sr590_latest_supported_generation_before_compatibility_note():
    fields = [("Processor", "Up to two Intel Xeon Bronze, Silver, Gold, or Platinum Gen 2 "
               "processors of up to 150 W TDP. 1st Gen Intel Xeon processors are also supported.")]
    assert classify(fields)[0] == "CL"
    assert classify(fields)[2] is True
    assert proposed_generation("SKL", fields)[0] == "CL"


def test_pcie_generation_is_not_cpu_generation():
    assert classify_text("Intel Xeon Scalable processors with PCIe Gen 4 slots")[0] == "SKL"

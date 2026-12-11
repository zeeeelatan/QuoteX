"""设备规格库字段提取。样例取自规格库中曾被误识别的真实字段。不连接数据库。"""
import pytest

from app.server_pricing.spec_extract import extract


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


def test_chinese_slots_and_drives():
    f = extract([("内存插槽", "32个DDR4-2933 DIMM插槽"),
                 ("本地存储", "最多16个3.5英寸或27个2.5英寸SAS/SATA HDD硬盘"),
                 ("处理器", "支持2颗鲲鹏920处理器"), ("形态", "2U机架服务器")])
    assert (f.form, f.rack_units, f.cpu_sockets, f.memory_slots, f.max_drives, f.ddr) == ("机架", 2, 2, 32, 27, 4)


def test_cores_and_channels_are_not_sockets():
    f = extract([("Processor", "up to 8 cores; eight channels; four channels per processor")])
    assert f.cpu_sockets is None


def test_per_processor_slots_use_total():
    f = extract([("DIMM Slots Available 24", "12 DIMM slots per processor, 6 channels per processor")])
    assert f.memory_slots == 24


def test_english_number_words():
    f = extract([("Memory", "For servers with eighteen (18) memory slots"),
                 ("Drive bays", "Up to eight 3.5” drives or up to sixteen 2.5” drives")])
    assert (f.memory_slots, f.max_drives) == (18, 16)


def test_sr590_explicit_bay_limit_over_individual_drive_cages():
    f = extract([("Drive bays", 'Up to 16 SFF hot-swap drive bays: '
                  '8x 2.5" SAS/SATA + 8x 2.5" SAS/SATA. '
                  'Up to 14 LFF hot-swap drive bays: '
                  '12x 3.5" SAS/SATA (front) + 2x 3.5" SAS/SATA (rear)')])
    assert f.max_drives == 16
    assert "16 SFF" in f.evidence["最大盘位"]


def test_logical_drives_and_bladesystem_ignored():
    f = extract([("Form factor", "Rack (2U) – supported in HP BladeSystem enclosures"),
                 ("RAID", "Up to 64 logical drives")])
    assert (f.form, f.rack_units, f.max_drives) == ("机架", 2, None)


def test_implausible_slot_count_dropped():
    f = extract([("处理器", "2颗"), ("内存", "1个内存插槽")])
    assert f.memory_slots is None


@pytest.mark.parametrize("fields, expected", [
    ([("处理器", "支持1颗或2颗英特尔®至强®第四代/第五代可扩展处理器；最多支持64核")], 2),
    ([("处理器", "一个或两个第四代英特尔至强可扩展处理器（代号为Sapphire Rapids）")], 2),
    ([("CPU支持", "服务器支持1路或2路CPU")], 2),
    ([("处理器类型", "® ® 2 颗或 4 颗 Skylake& Cascadelake 英特尔 至强 可扩展处理器（TDP 205W）")], 4),
    ([("Processor Options", "One or two; Intel Xeon processors E5-2600 v3 family")], 2),
    ([("NOTE processors", "BL685c G6 only supports two (2) and four (4) processor configurations.")], 4),
    ([("Upgradeability Upgradeable to 2 processors (36 Cores)", "One of the following NOTE: Processor")], 2),
    ([("处理器数量", "每个2路子节点支持1/2 个处理器")], 2),
    ([("处理器数量", "可支持 1/2/4 颗处理器")], 4),
    ([("Processor", "2/4/6/8 Intel Xeon Scalable processors Skylake/Cascade Lake")], 8),
])
def test_socket_alternatives_take_maximum(fields, expected):
    assert extract(fields).cpu_sockets == expected


@pytest.mark.parametrize("fields", [
    [("Memory capacity", "Up to 4x 512 GB DCPMMs (Up to 1 TB per processor). Note: Server config")],
    [("I/O slots", "x16 bandwidth (or x8 with one processor only), half-height")],
    [("v4.", "One of the following NOTE: With the E5-4669v4 processor.")],
    [("General Memory Population Rules and Guidelines:", "If only two processors are installed, use")],
    [("two processors installed)", "Input Requirements")],
    [("Processor", "1 x Intel Xeon E5-2603v2 Quad-Core")],
    [("Intel® Xeon® 6 processor naming convention", "Gen12 platform. Select one of the below processors.")],
    [("Processor Quad-Core Processors", "E3-1240 (3.3GHz, 80W), 1333, HT, Turbo 1/2/3/4 Processor")],
    [("Cooling", "2.5-inch drive bay models: Four (one processor) or six (two processors) hot-swap fans")],
    [("processors.", "Balance the DIMMs across the two processors.")],
    [("generation)", "“U” processors (i.e. 6210U) only supported in single socket configurations")],
    [("platform.", "DIMM count must be 1, 2, 4, 8, 12 or 16 for 6xxxP CPU.")],
])
def test_incidental_processor_mentions_are_not_sockets(fields):
    assert extract(fields).cpu_sockets is None


@pytest.mark.parametrize("fields, expected", [
    ([("最大处理器数量", "1")], 1),
    ([("Processor", "One 3rd Generation Intel Xeon Scalable processor with up to 36 cores")], 1),
    ([("CPU", "Single Socket P+ (LGA-4189) 3rd Gen Intel Xeon Scalable processors")], 1),
    ([("处理器类型", "支持1颗Intel 单路 Xeon 3xxx系列 CPU")], 1),
    ([("处理器", "支持2颗鲲鹏920处理器")], 2),
    ([("Compute blade", "Four 2-socket CPU nodes")], 8),
    ([("Number", "Two dual compute nodes. 2 CPUs/node, 8 cores/node")], 4),
])
def test_explicit_socket_counts(fields, expected):
    assert extract(fields).cpu_sockets == expected

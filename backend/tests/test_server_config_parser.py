"""服务器商品标题解析。样例均取自联想知识库与商城的真实标题。不连接数据库。"""
import pytest

from app.server_pricing.config_parser import ModelIndex, classify_cpu, model_key, parse_title


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


def disks(cfg):
    return [(d.qty, d.size_gb, d.kind) for d in cfg.disks]


def test_model_name_is_not_taken_as_cpu():
    cfg = parse_title("联想问天WR3220 G3国产2U机架式服务器银牌4510*1/1*32G/2*8T企业级/3S610-8i/800W*2/四口千兆")
    assert cfg.kind == "整机"
    assert cfg.model == "WR3220 G3"
    assert (cfg.cpu.model, cfg.cpu.family, cfg.cpu.generation, cfg.cpu.tier, cfg.cpu.qty) == (
        "4510", "银牌", "SPR", "入门", 1)
    assert (cfg.memory_total_gb, cfg.memory_dimms, cfg.memory_dimm_gb) == (32, 1, 32)
    assert disks(cfg) == [(2, 8000, "SATA")]
    assert cfg.raid == "3S610-8i"
    assert (cfg.psu_watts, cfg.psu_qty) == (800, 2)
    assert cfg.confidence == "高"


def test_frequency_and_gpu_memory_are_not_disks():
    cfg = parse_title("联想SR258V2 服务器 1颗至强E-2334 4核 3.4GHz 16G丨256G+2x1T")
    assert cfg.model == "SR258 V2"
    assert cfg.cpu.model == "E-2334" and cfg.cpu.generation == "ICX"
    assert cfg.memory_total_gb == 16
    assert disks(cfg) == [(1, 256, "SSD"), (2, 1000, "SATA")]

    cfg = parse_title("联想ThinkSystem ST58 V2单路塔式奔腾G6405 32G丨2x2T丨T1000-4G")
    assert cfg.cpu.family == "奔腾"
    assert disks(cfg) == [(2, 2000, "SATA")]
    assert [(g.model, g.qty, g.mem_gb) for g in cfg.gpus] == [("T1000", 1, 4)]


def test_qty_forms_and_dimm_layout():
    cfg = parse_title("联想（lenovo）sr668v2 服务器（5318y*2/64g*8/480g *2+16t*6/")
    assert cfg.model == "SR668 V2"
    assert (cfg.cpu.model, cfg.cpu.qty, cfg.cpu.tier) == ("5318Y", 2, "标准")
    assert (cfg.memory_total_gb, cfg.memory_dimms, cfg.memory_dimm_gb) == (512, 8, 64)
    assert disks(cfg) == [(2, 480, "SSD"), (6, 16000, "SATA")]

    cfg = parse_title("SR650/2X5218R/8X32G/2X480G/3X2.4T/R5350-8i/四口千兆+双口万兆含模块/2x550W/2022")
    assert (cfg.cpu.model, cfg.cpu.qty) == ("5218R", 2)
    assert cfg.memory_total_gb == 256
    assert disks(cfg) == [(2, 480, "SSD"), (3, 2400, "SAS")]
    assert cfg.raid == "5350-8i"


def test_hygon_amd_xeon6_and_domestic_cpus():
    cfg = parse_title("联想【SR658H】国产化 机架式服务器主机 2颗海光7280 256G丨2x960G+3x8T丨R5350-8i")
    assert (cfg.model, cfg.cpu.model, cfg.cpu.generation, cfg.cpu.qty) == ("SR658H", "海光7280", "HYGON", 2)
    assert cfg.memory_total_gb == 256

    cfg = parse_title("联想ThinkSystem ST45 V3小型ERP财务单路塔式服务器AMD4464P 12核3.7G/32G/512GSSD+2*2T/300W")
    assert (cfg.cpu.model, cfg.cpu.generation) == ("EPYC 4464P", "AMD")
    assert disks(cfg) == [(1, 512, "SSD"), (2, 2000, "SATA")]

    cfg = parse_title("联想（Lenovo）问天 WR3220 G5 双路2U机架式服务器 6505P/32G/480G/3S610-8i /800w")
    assert (cfg.cpu.family, cfg.cpu.generation, cfg.cpu.qty_default) == ("至强6", "XEON6", True)
    assert cfg.declared_sockets == 2

    cfg = parse_title("联想【KR722F G2】飞腾国产化 机架式服务器主机 2*S5000C 256G内存丨2块960G固态+3块16T硬盘")
    assert (cfg.cpu.generation, cfg.cpu.qty) == ("S5000C", 2)
    assert disks(cfg) == [(2, 960, "SSD"), (3, 16000, "SATA")]

    cfg = parse_title("联想【KR722z G2】兆芯国产化 机架式服务器主机 2颗KH-40000 64G内存丨3块4T硬盘")
    assert (cfg.model, cfg.cpu.vendor, cfg.cpu.qty) == ("KR722Z G2", "兆芯", 2)


@pytest.mark.parametrize("title, tier", [
    ("华为 泰山200/2280服务器/2*鲲鹏920 64核 2.6GHZ/4*32G DDR4 3200 /4*960G", "高配"),
    ("华为泰山200 2280（2*鲲鹏920 32核心 4口千兆 2*900W）", "入门"),
    ("TaiShan 2280 2颗鲲鹏920 48核/8*32G/2*960G", "标准"),
    ("TaiShan 2280 2颗鲲鹏920/8*32G/2*960G", "标准"),
])
def test_kunpeng_tier_by_cores(title, tier):
    assert parse_title(title).cpu.tier == tier


def test_gpu_and_raid_variants():
    cfg = parse_title("ST650 V3 双路4U塔式服务器主机 2*5418Y/8*32G/2*960G+3*8T/4*RTX6000AdA-48G/2*2600W")
    assert [(g.model, g.qty, g.mem_gb) for g in cfg.gpus] == [("RTX6000ADA", 4, 48)]
    assert (cfg.psu_watts, cfg.psu_qty) == (2600, 2)

    cfg = parse_title("联想 SR670V2服务器 2颗4310 24核丨512G丨4x3.84T丨4xA100-80G")
    assert [(g.model, g.qty, g.mem_gb) for g in cfg.gpus] == [("A100", 4, 80)]
    assert not cfg.warnings

    cfg = parse_title("联想hr650x服务器2*6230r/64g/960g+1t/2*4090-24g/2*1200w")
    assert [(g.model, g.qty, g.mem_gb) for g in cfg.gpus] == [("4090", 2, 24)]
    assert disks(cfg) == [(1, 960, "SSD"), (1, 1000, "SATA")]

    cfg = parse_title("联想机架式服务器SR650 2*6230 2*32G 3*2.4T 730-8I-2G 2*550W")
    assert cfg.raid == "730-8i 2G"
    assert not cfg.warnings

    cfg = parse_title("联想服务器SR588 /2颗5218R/64G/2*960G+2*8T/ 5350i/750W*2")
    assert cfg.raid == "5350"
    assert not any("第二个" in w for w in cfg.warnings)


def test_keyword_before_value_and_memory_after_plus():
    cfg = parse_title("联想TS90X服务器 处理器2324G 内存16G 硬盘2T机械 网口双口千兆 电源250w")
    assert cfg.cpu.model == "E-2324G"
    assert cfg.memory_total_gb == 16
    assert disks(cfg) == [(1, 2000, "SATA")]

    cfg = parse_title("联想ST650V2塔式服务器主机 1颗金牌5317 64G内存 2x480G+4x4T")
    assert cfg.memory_total_gb == 64
    assert disks(cfg) == [(2, 480, "SSD"), (4, 4000, "SATA")]

    cfg = parse_title("联想 ST650 V3塔式服务器 1颗银牌4410Y64G DDR5丨2x480G+3*4T")
    assert (cfg.cpu.model, cfg.memory_total_gb) == ("4410Y", 64)


def test_upgrade_title_takes_target_model():
    cfg = parse_title("联想（Lenovo）SR588升级SR258 V3存储机架式服务器国产电脑主机 至强6333P/32G/2*2T/800W")
    assert cfg.model == "SR258 V3"


def test_non_server_kinds():
    assert parse_title("联想（Lenovo）服务器专用电源550W（SR588/SR590/SR658）").kind == "配件"
    assert parse_title("联想（Lenovo）服务器专用内存 64GB DDR4 2933MHz").kind == "配件"
    assert parse_title("联想（Lenovo）云桌面电脑服务器主机虚拟机解决方案企业办公 标准化20点").kind == "方案"
    assert parse_title("联想（Lenovo）DE2000H机架磁盘阵列2U存储服务器 国产大容量企业级硬盘 双控4*10G iSCSI/12*4T").kind == "存储"
    assert parse_title("联想SR660V2机架式服务器国产电脑主机 无CPU/无内存/无硬盘/800W").kind == "准系统"
    assert parse_title("联想P620 /5975WX /128G DDR4/2T M.2+16T SATA 方/P620 2G /1000W").kind == "工作站"


def test_explicit_diskless_is_not_a_failure():
    cfg = parse_title("联想SR588 服务器4210R/32G/无硬盘/530-8i/双口千兆/550W")
    assert not cfg.disks
    assert "未识别硬盘" not in cfg.warnings
    assert cfg.confidence == "高"


@pytest.mark.parametrize("token,family,gen,tier", [
    ("6230R", "金牌6", "CL", "高配"),
    ("8352V", "铂金8", "ICX", "高配"),
    ("5520+", "金牌5", "SPR", "标准"),
    ("3206R", "铜牌", "CL", "入门"),
    ("E5-2620V4", "至强E5", "HSW", "标准"),
    ("E3-1230V5", "至强E3", "SKL", "标准"),
    ("X5650", "至强(旧)", "NHM", "标准"),
    ("9354", "EPYC 9004/9005", "AMD9", "标准"),
    ("7302", "EPYC 7002/7003", "AMD", "入门"),
    ("6787P", "至强6", "XEON6", "高配"),
    ("6505P", "至强6", "XEON6", "标准"),
    ("6333P", "至强6 6300", "XEON6", "标准"),
])
def test_classify_cpu(token, family, gen, tier):
    cpu = classify_cpu(token)
    assert (cpu.family, cpu.generation, cpu.tier) == (family, gen, tier)


@pytest.mark.parametrize("token", ["3200", "2666", "1024", "4800"])
def test_memory_speeds_are_not_cpus(token):
    assert classify_cpu(token) is None


def test_model_index_prefers_model_over_ambiguous_alias():
    index = ModelIndex([
        (1, "ThinkSystem SR650 V2", "SR650 V2"),
        (2, "ThinkSystem SR675 V3", "SR675；SR675 V3"),
        (3, "ThinkSystem SR650a V4", "SR675；SR650a V4"),
        (4, "问天 WR5220 G3", "WR5220 G3"),
    ])
    assert model_key("ThinkSystem SR650 V2") == "SR650V2"
    assert index.match("SR650 V2") == (1, "型号")
    assert index.match("WR5220 G3") == (4, "型号")
    assert index.match("SR675") == (None, "别名歧义")
    assert index.match("WR3220 G2") == (None, "库外")

"""存储设备定价模型 v1.0 单元测试（纯内存上下文，不依赖外部数据库）。"""
import pytest

from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceOption,
    StoragePricingBom,
    StoragePricingBrand,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.storage_pricing.controller_spec import parse_controller_spec
from app.storage_pricing.engine import StoragePricingContext
from scripts.apply_task11_storage_calibration_20261127 import (
    decide_template_fix,
    parse_cache_gb,
    parse_max_drives,
    parse_media_type,
    parse_port_count,
    parse_port_speed_gb,
    parse_rack_u,
    parse_tape_specs,
)
from scripts.build_storage_pricing_v1_20261126 import (
    BRANDS_DEF,
    PARAMS,
    PARTS,
    SYSTEM_PARAMS,
    TEMPLATES_DEF,
    classify_storage_device,
)


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


@pytest.fixture(scope="module")
def ctx():
    c = StoragePricingContext()
    for idx, (sec, name, label, val, formula, note) in enumerate(PARAMS, start=1):
        c.param_rows.append(StoragePricingParam(sort_order=idx, section=sec, name=name, label=label, value=val, formula=formula, note=note, is_section=False))
    offset = len(PARAMS)
    for idx, (sec, name, label, val, note) in enumerate(SYSTEM_PARAMS, start=1):
        c.param_rows.append(StoragePricingParam(sort_order=offset + idx, section=sec, name=name, label=label, value=val, formula=None, note=note, is_section=False))
    for idx, (pn, pcls, desc, apply_bc, pform, nature, src) in enumerate(PARTS, start=1):
        pt = StoragePricingPart(sort_order=idx, pn=pn, part_class=pcls, description=desc, apply_brand_coef=apply_bc, price_formula=pform, price_nature=nature, price_source=src)
        c.parts[pn] = pt
    for idx, (tid, fam, name, std_cfg, std_u, full_u, u_lbl, bom_list) in enumerate(TEMPLATES_DEF, start=1):
        c.templates[tid] = StoragePricingTemplate(sort_order=idx, template_id=tid, family=fam, name=name, standard_config=std_cfg, std_unit_count=std_u, full_unit_count=full_u, unit_label=u_lbl)
        c.boms[tid] = [
            StoragePricingBom(sort_order=bi, template_id=tid, pn=pn, qty=float(qs), full_qty=float(qf), is_scalable=sc)
            for bi, (pn, qs, qf, sc) in enumerate(bom_list, start=1)
        ]
    for idx, (mfr, tier, coef, note) in enumerate(BRANDS_DEF, start=1):
        c.brands[mfr] = StoragePricingBrand(sort_order=idx, manufacturer=mfr, tier_label=tier, coefficient=coef, note=note)
    return c.refresh_formulas()


def test_template_and_part_definitions_complete(ctx):
    assert len(ctx.templates) == 56
    assert len(ctx.parts) == 75
    assert sum(1 for n in ctx.params if n.startswith("P_STO_")) == 75
    assert all(n in ctx.params for n in ("CONV_PUBLIC", "CONV_CHANNEL", "CONV_LIST", "DEV_HIGH", "DEV_LOW", "CALIBRATED"))
    assert ctx.params["CONV_PUBLIC"] == ctx.params["CONV_CHANNEL"] == ctx.params["CONV_LIST"] == 1.0
    assert ctx.params["DEV_HIGH"] == 2.0 and ctx.params["DEV_LOW"] == 0.5
    assert {p.section for p in ctx.param_rows if p.name in {"P_STO_SW_HIGH", "P_STO_SW_ENT", "P_STO_SW_AFA_ENT"}} == {"软件许可"}
    assert len(ctx.brands) == 26
    assert "T-BKP-VTL-MF" in ctx.templates
    for tid, boms in ctx.boms.items():
        assert len(boms) >= 1, f"{tid} has empty BOM"
        for b in boms:
            assert b.pn in ctx.parts, f"{tid} references unknown PN {b.pn}"


def test_brand_coef_applies_only_to_base_parts(ctx):
    a1 = ctx.compute_template_anchor("T-HYB-M", brand_coef=1.0)
    a2 = ctx.compute_template_anchor("T-HYB-M", brand_coef=1.2)
    assert a1["generic_price"] == a2["generic_price"]
    assert round(a1["base_price"] * 1.2, 2) == a2["base_price"]
    assert a1["full_price"] >= a1["standard_price"]


def test_expansion_shelf_half_populated_and_dynamic_empty_full(ctx):
    dev = StorageDevice(id=1, standard_id="STO-TEST-JBOD", manufacturer="联想/Lenovo", model="DE240S", template_id="T-JBOD-24", original_price=85000, is_archived=False)
    std = ctx.compute_device(dev)
    assert std["standard_price"] < std["full_price"]

    empty = ctx.compute_device(dev, extra_adjustments=[{"action": "改数量", "pn": "STO-HDD-SAS24", "qty": 0}])
    assert empty["standard_price"] == 28000
    assert empty["generic_price"] == 0.0

    full = ctx.compute_device(dev, extra_adjustments=[{"action": "改数量", "pn": "STO-HDD-SAS24", "qty": 24}])
    assert full["standard_price"] == std["full_price"]


def test_mainframe_vtl_tier_and_key_benchmarks(ctx):
    tid, _, arch, _ = classify_storage_device("国际商业机器/IBM", "TS7700", "TS7780", "磁带存储", "虚拟磁带库-大型机")
    assert tid == "T-BKP-VTL-MF" and not arch
    dev = StorageDevice(id=2, standard_id="STO-TEST-VTL", manufacturer="国际商业机器/IBM", model="TS7780", template_id=tid, original_price=6500000, is_archived=False)
    res = ctx.compute_device(dev)
    assert 3_500_000 <= res["standard_price"] <= 4_800_000

    tid_pm, _, _, _ = classify_storage_device("戴尔&易安信/DELL&EMC", "PowerMax", "PowerMax8500", "SAN存储", "全闪存阵列")
    assert tid_pm == "T-AFA-ULTRA"

    tid_dat, _, _, _ = classify_storage_device("甲骨文&SUN/ORACLE&SUN", "StorEdge", "SG-XTAPDAT72-D2", "磁带存储", "磁带机")
    assert tid_dat == "T-TAPE-LEGACY"

    tid_nb, _, arch_nb, _ = classify_storage_device("惠普&慧与/HP&HPE", "NonStop", "NB56000", "SAN存储", "容错系统")
    assert tid_nb is None and arch_nb is True


def test_dynamic_quote_trial_fc_sfp_and_bkp_license(ctx):
    fc = StorageDevice(id=3, standard_id="STO-TEST-FC", manufacturer="博科/Brocade", model="G610", template_id="T-FC-24", original_price=80000, is_archived=False)
    base_res = ctx.compute_device(fc)
    with_sfp = ctx.compute_device(fc, extra_adjustments=[{"action": "改数量", "pn": "STO-SFP-FC", "qty": 24}])
    assert with_sfp["standard_price"] - base_res["standard_price"] == 28800

    bkp = StorageDevice(id=4, standard_id="STO-TEST-BKP", manufacturer="戴尔&易安信/DELL&EMC", model="DD4200", template_id="T-BKP-M", original_price=240000, is_archived=False)
    bkp_base = ctx.compute_device(bkp)
    bkp_hw = ctx.compute_device(bkp, extra_adjustments=[{"action": "移除", "pn": "STO-BKP-SW"}])
    assert bkp_base["standard_price"] - bkp_hw["standard_price"] == 60000


def test_controller_split_and_dynamic_scaling(ctx):
    # 1. 双控阵列拆分为 控制框 + 2×控制器模块，且锚价与原合并底座完全一致
    hyb_e = ctx.compute_template_anchor("T-HYB-E", brand_coef=1.0)
    assert hyb_e["controller_qty"] == 2.0
    assert hyb_e["base_price"] == 55000.0  # 15000 控制框 + 2×20000 控制器

    # 2. 单控型号覆盖（controller_count=1）准确扣减 1 个控制器模块（乘以品牌系数）
    single_dev = StorageDevice(
        id=5, standard_id="STO-TEST-1CTL", manufacturer="新华三/H3C", model="US2160",
        template_id="T-HYB-E", original_price=50000, controller_count=1.0, max_controllers=1.0, is_archived=False,
    )
    res_single = ctx.compute_device(single_dev)
    assert res_single["controller_qty"] == 1.0
    assert res_single["base_price"] == 35000.0

    # 3. 旗舰多控阵列调高控制器数（4控 -> 8控），引擎机框自动联动（2框 -> 4框）
    ent_dev = StorageDevice(
        id=6, standard_id="STO-TEST-ENT", manufacturer="新华三/H3C", model="CF22045",
        template_id="T-AFA-ENT", original_price=2000000, is_archived=False,
    )
    base_ent = ctx.compute_device(ent_dev)
    assert base_ent["controller_qty"] == 4.0
    scaled_ent = ctx.compute_device(ent_dev, extra_adjustments=[{"action": "改数量", "pn": "STO-CTL-MOD-AFA-ENT", "qty": 8}])
    assert scaled_ent["controller_qty"] == 8.0
    efrm_line = next(ln for ln in scaled_ent["bom_lines"] if ln["pn"] == "STO-EFRM-AFA-ENT")
    assert efrm_line["qty"] == 4.0
    # 增加 4 个控制器(4×28万=112万) + 2 个引擎机框(2×19万=38万) = +150万
    assert scaled_ent["standard_price"] - base_ent["standard_price"] == 1_500_000


def test_parse_controller_spec():
    assert parse_controller_spec("Single") == (1, 1)
    assert parse_controller_spec("1（官方：控制器数量 1）") == (1, 1)
    assert parse_controller_spec("最大32控") == (None, 32)
    assert parse_controller_spec("1–8 节点对（2–16 节点）") == (None, 16)
    assert parse_controller_spec("2/4/6/8") == (None, 8)
    assert parse_controller_spec("双活双控（HA pair）") == (None, 2)
    assert parse_controller_spec("1（simplex）或 2（duplex）") == (None, 2)
    assert parse_controller_spec("无阵列控制器（扩展柜）") == (None, None)
    # 回归：防止把「按2控递增」或家族低配子型号误判为 max_controllers=2 导致 XP8 / Primera A600 误降档
    assert parse_controller_spec("官方：Controllers 2（Base）、2*/4（Performance，由Base升级按2控递增）、最高12（3对DKC）") == (None, 12)
    assert parse_controller_spec("因子型号而异：A/C630为2控；A/C650、A/C670为2或4控") == (None, 4)


def test_device_max_drives_and_port_count_dynamic_sizing(ctx):
    # 同挂 T-HYB-M 的 E2612 (12盘) 与 E2624 (24盘) 应按本机盘位自动拉开半配与满配价差
    e2612 = StorageDevice(
        id=10, standard_id="STO-TEST-E2612", manufacturer="NetApp/NetApp", model="E2612",
        template_id="T-HYB-M", original_price=60000, max_drives=12.0, is_archived=False,
    )
    e2624 = StorageDevice(
        id=11, standard_id="STO-TEST-E2624", manufacturer="NetApp/NetApp", model="E2624",
        template_id="T-HYB-M", original_price=100000, max_drives=24.0, is_archived=False,
    )
    r12 = ctx.compute_device(e2612)
    r24 = ctx.compute_device(e2624)
    d12 = next(ln for ln in r12["bom_lines"] if ln["pn"] == "STO-HDD-SAS24")
    d24 = next(ln for ln in r24["bom_lines"] if ln["pn"] == "STO-HDD-SAS24")
    assert (d12["qty"], d12["full_qty"], d12["sizing_rule"]) == (6.0, 12.0, "本机12盘半配")
    assert (d24["qty"], d24["full_qty"], d24["sizing_rule"]) == (12.0, 24.0, "本机24盘半配")
    assert r24["standard_price"] > r12["standard_price"]
    assert r24["full_price"] > r12["full_price"]

    # 超出单框上限 (>108) 的整系统扩展盘数不应误覆盖单框盘位
    sys_wide = StorageDevice(
        id=12, standard_id="STO-TEST-SYS", manufacturer="NetApp/NetApp", model="FAS-6280",
        template_id="T-HYB-M", original_price=500000, max_drives=1440.0, is_archived=False,
    )
    rsys = ctx.compute_device(sys_wide)
    dsys = next(ln for ln in rsys["bom_lines"] if ln["pn"] == "STO-HDD-SAS24")
    assert (dsys["qty"], dsys["full_qty"]) == (12.0, 24.0)

    # FC 交换机按核实端口数动态确定满配光模块数
    fc32 = StorageDevice(
        id=13, standard_id="STO-TEST-FC32", manufacturer="博科/Brocade", model="G620-32",
        template_id="T-FC-24", original_price=90000, port_count=32.0, is_archived=False,
    )
    rfc = ctx.compute_device(fc32)
    sfp = next(ln for ln in rfc["bom_lines"] if ln["pn"] == "STO-SFP-FC")
    assert (sfp["qty"], sfp["full_qty"], sfp["sizing_rule"]) == (0.0, 32.0, "本机32口满配")


def test_p2_engine_boundaries_high_tier_fc_bounds_and_ctl_override(ctx):
    # 口径 1（选项 A）：T-HYB-H / T-AFA-H 不受单框 max_drives=24 覆盖，保留 24 盘标配 / 48 盘满配
    afa_h = StorageDevice(
        id=20, standard_id="STO-TEST-AFAH", manufacturer="戴尔&易安信/DELL&EMC", model="PowerStore 5000T",
        template_id="T-AFA-H", original_price=700000, max_drives=25.0, is_archived=False,
    )
    res_afa_h = ctx.compute_device(afa_h)
    ssd_line = next(ln for ln in res_afa_h["bom_lines"] if ln["pn"] == "STO-SSD-NVME384")
    assert (ssd_line["qty"], ssd_line["full_qty"], ssd_line["sizing_rule"]) == (24.0, 48.0, None)

    hyb_h = StorageDevice(
        id=21, standard_id="STO-TEST-HYBH", manufacturer="华为/HUAWEI", model="OceanStor 5600 V5",
        template_id="T-HYB-H", original_price=400000, max_drives=24.0, is_archived=False,
    )
    res_hyb_h = ctx.compute_device(hyb_h)
    hdd_line = next(ln for ln in res_hyb_h["bom_lines"] if ln["pn"] == "STO-HDD-SAS24")
    assert (hdd_line["qty"], hdd_line["full_qty"], hdd_line["sizing_rule"]) == (24.0, 48.0, None)

    # FC 端口数按模板档位下限保护：8槽导向器 port_count=64（低于 192）应被忽略；512 应生效
    dir_bad = StorageDevice(
        id=22, standard_id="STO-TEST-DIRBAD", manufacturer="惠普&慧与/HP&HPE", model="SN8700B 8-slots",
        template_id="T-FC-DIR-H", original_price=1000000, port_count=64.0, is_archived=False,
    )
    sfp_bad = next(ln for ln in ctx.compute_device(dir_bad)["bom_lines"] if ln["pn"] == "STO-SFP-FC")
    assert (sfp_bad["full_qty"], sfp_bad["sizing_rule"]) == (192.0, None)

    dir_ok = StorageDevice(
        id=23, standard_id="STO-TEST-DIROK", manufacturer="惠普&慧与/HP&HPE", model="SN8700B 8-slots",
        template_id="T-FC-DIR-H", original_price=1000000, port_count=512.0, is_archived=False,
    )
    sfp_ok = next(ln for ln in ctx.compute_device(dir_ok)["bom_lines"] if ln["pn"] == "STO-SFP-FC")
    assert (sfp_ok["full_qty"], sfp_ok["sizing_rule"]) == (512.0, "本机512口满配")

    # T-FC-48 下限 32 / T-FC-24 下限 16
    fc48_low = StorageDevice(
        id=24, standard_id="STO-TEST-FC48L", manufacturer="博科/Brocade", model="G620",
        template_id="T-FC-48", original_price=150000, port_count=16.0, is_archived=False,
    )
    assert next(ln for ln in ctx.compute_device(fc48_low)["bom_lines"] if ln["pn"] == "STO-SFP-FC")["full_qty"] == 48.0

    # ctl_override 死分支修复：controller_count=4 覆盖双控模板时，qty 与 full_qty 均升至 4.0
    ctl4 = StorageDevice(
        id=25, standard_id="STO-TEST-CTL4", manufacturer="新华三/H3C", model="Test-4C",
        template_id="T-HYB-H", original_price=500000, controller_count=4.0, max_controllers=4.0, is_archived=False,
    )
    res_ctl4 = ctx.compute_device(ctl4)
    assert (res_ctl4["controller_qty"], res_ctl4["controller_full_qty"]) == (4.0, 4.0)


def test_p0_spec_parsers_edge_cases():
    # parse_max_drives: 剥离否定子句 + 英文词 + 60 drives + 5x12 + 4U60 + 2U24xNVMe + 物理校验
    assert parse_max_drives("官方：The E5412 controller-drive tray supports twelve 3.5-in. SAS drives。不把 E5424 的 24×2.5-in. 或 E5460 的 60 盘套到 E5412。", 2.0) == 12.0
    assert parse_max_drives("官方：The E5424 controller-drive tray supports twenty-four 2.5-in. SAS drives。不把 E5412 的 12×3.5-in. 或 E5460 的 60 盘套到 E5424。", 2.0) == 24.0
    assert parse_max_drives("官方运输说明写明 60 drives（另行包装）；前面板为 5 个 Drive drawer。不把 E5660/E5760 的「5×12×3.5 in.」句式套到 E5460。", 4.0) == 60.0
    assert parse_max_drives("4U60×3.5\"（5 个抽屉×每抽屉 12 个 3.5\" 盘位）", 4.0) == 60.0
    assert parse_max_drives("4U60") == 60.0
    assert parse_max_drives("2U24×NVMe SSD") == 24.0
    assert parse_max_drives("4U机箱 60×SSD") == 60.0
    # 排除外部磁盘柜/磁盘框/启动盘括注/扩展托盘/级联上限/物理不一致
    assert parse_max_drives("每控制器前方12个3.5”盘位，其中2个为系统盘；high-end最多48个磁盘柜", 2.0) is None
    assert parse_max_drives("每控制器前方12个3.5”盘位，2个为系统盘（2×3.5” NVMe），其余10位永久填充；数据在外接磁盘柜", 2.0) is None
    assert parse_max_drives("系统最大1,536块磁盘（官方Maximum Disk Drives 1,536；最多64个磁盘框）；控制器框与前端框盘位本页未单独列出", 5.0) is None
    assert parse_max_drives("系统盘位范围 4–159（SATA）。高密扩展托盘为 4U48", None) is None
    assert parse_max_drives("单框24块2.5\"盘；两SAS口各可级联最多3台，系统最多144盘", 2.0) == 24.0
    assert parse_max_drives("12U双机箱控制框；磁盘在外部货架（DS2246 2U24），最多1440块", 12.0) is None
    assert parse_max_drives("本机 48 盘", 2.0) is None  # 2U > 36 物理不一致
    assert parse_max_drives("本机 24 盘", 1.0) is None  # 1U > 16 物理不一致

    # parse_port_count: 盒式取最大可扩展口数（排除起配/GbE，支持 N×速率 / N个速率端口）；导向器严禁取单刀片/ICL口数
    assert parse_port_count("32口起配，可扩展至64口4G FC", "T-FC-48") == 64.0
    assert parse_port_count("48口起配，可扩展至128口64G FC", "T-FC-48") == 128.0
    assert parse_port_count("2U；可配置 48/72/96 个 4/8/16 Gb 端口（Ports on Demand，24 口增量）", "T-FC-48") == 96.0
    assert parse_port_count("1U，24×32Gb SFP+端口（可从8口起配）；每口支持4/8/16/32 Gbps", "T-FC-24") == 24.0
    assert parse_port_count("固定 48 × 16 Gbps FC；基础型号 12 端口起配，按 12 端口递增扩展", "T-FC-24") == 48.0
    assert parse_port_count("固定18个4G FC + 4个1GbE IP存储；整机最多18–66个FC端口、最多20个GbE", "T-FC-48") == 66.0
    assert parse_port_count("48 个 16 Gbit/sec 端口", "T-FC-48") == 48.0
    assert parse_port_count("24 个 SFP+ 端口，32 Gb FC", "T-FC-24") == 24.0
    assert parse_port_count("32个4G FC端口（支持1/2/4G）", "T-FC-24") == 32.0
    assert parse_port_count("8个垂直刀片槽；最多512×64Gb端口（使用64口刀片）；另有32个UltraScale ICL（等效128口机框互联）", "T-FC-DIR-H") == 512.0
    assert parse_port_count("4个水平刀片槽；最多256×64Gb端口；另有16个UltraScale ICL（等效64口）", "T-FC-DIR-M") == 256.0
    assert parse_port_count("8 个垂直刀片槽；官方 Single chassis: SAN512B-6 provides up to 384 32-Gbps ports or a 512-port equivalent", "T-FC-DIR-H") == 384.0
    assert parse_port_count("4 个水平刀片槽；官方 SAN256B-6 provides up to 192 32-Gbps ports or a 256-port equivalent（含 UltraScale ICL）", "T-FC-DIR-M") == 192.0
    assert parse_port_count("官方描述SN8600B 32Gb 48口/64口刀片及SAN Extension刀片", "T-FC-DIR-H") is None
    assert parse_port_count("8 个垂直交换刀片槽；视刀片：48 口或 64 口 32Gb/s FC 刀片；最多 32 个 ICL", "T-FC-DIR-H") is None

    # parse_rack_u: 过滤《40U Cabinet Installation Guide》误提取
    assert parse_rack_u("家族行不写入单一 U 数：官方《3040 40U Cabinet Installation Guide》") is None
    assert parse_rack_u("4U 机架式托盘。官方《3040 40U Cabinet Installation Guide》Table 2") == 4.0


def test_p1_collision_fixes_and_template_reclassification():
    # build_storage_pricing_v1 关键字碰撞修复
    assert classify_storage_device("联想/Lenovo", "DE", "DE6000F", "SAN存储", "")[0] == "T-AFA-M"
    assert classify_storage_device("联想/Lenovo", "DE", "DE6000H", "SAN存储", "")[0] == "T-HYB-M"
    assert classify_storage_device("戴尔&易安信/DELL&EMC", "PowerVault", "MD3600F", "SAN存储", "")[0] == "T-HYB-E"
    assert classify_storage_device("惠普&慧与/HP&HPE", "D3000", "D3600 Drive Enclosure", "NAS存储", "")[0] == "T-JBOD-12"
    assert classify_storage_device("国际商业机器/IBM", "SAN b-type", "SAN128B-6", "SAN交换机", "")[0] == "T-FC-48"
    assert classify_storage_device("博科/Brocade", "SilkWorm", "BR-4900", "SAN交换机", "")[0] == "T-FC-48"
    assert classify_storage_device("戴尔&易安信/DELL&EMC", "PowerStore", "PowerStore 500T", "SAN存储", "")[0] == "T-AFA-M"
    assert classify_storage_device("戴尔&易安信/DELL&EMC", "PowerStore", "PowerStore 5000T", "SAN存储", "")[0] == "T-AFA-H"
    assert classify_storage_device("戴尔&易安信/DELL&EMC", "Data Domain", "DD600", "SAN存储", "")[0] == "T-BKP-E"
    assert classify_storage_device("戴尔&易安信/DELL&EMC", "DL", "DL6100", "磁带存储", "")[0] == "T-BKP-VTL-ENT"
    assert classify_storage_device("华为/HUAWEI", "OceanStor", "OceanStor VTL6900", "磁带存储", "")[0] == "T-BKP-VTL-ENT"
    assert classify_storage_device("惠普&慧与/HP&HPE", "P", "P10000", "SAN交换机", "光纤交换机")[0] == "T-HYB-ENT"
    assert classify_storage_device("惠普&慧与/HP&HPE", "3PAR StoreServ", "3PAR-20450", "SAN存储", "")[0] == "T-AFA-ENT"

    # decide_template_fix: 非混合阵列 / 扩展柜->阵列 / 4U60->M-CAP / 口径2双控降档
    d_alletra = StorageDevice(standard_id="STO-TEST-A6010", manufacturer="惠普&慧与/HP&HPE", model="Alletra 6010", storage_family="混合阵列", template_id="T-HYB-M", original_price=264000)
    fix_a = decide_template_fix(d_alletra, "中端全闪阵列（HPE Alletra Storage 6000 / 6010），非混合阵列", "全NVMe", "4U", "4U24", "", "")
    assert fix_a is not None and fix_a[0] == "T-AFA-M"

    d_jbod = StorageDevice(standard_id="STO-TEST-DE6000F", manufacturer="联想/Lenovo", model="DE6000F", storage_family="存储扩展柜", template_id="T-JBOD-60", original_price=240000)
    fix_j = decide_template_fix(d_jbod, "全闪阵列（不是扩展柜）", "全SSD", "2U", "2U24×2.5\"", "", "")
    assert fix_j is not None and fix_j[0] == "T-AFA-M"

    d_e5460 = StorageDevice(standard_id="STO-TEST-E5460", manufacturer="NetApp/NetApp", model="E5460", storage_family="混合阵列", template_id="T-HYB-M", original_price=350000)
    fix_e = decide_template_fix(d_e5460, "高密度 SAS 2.0 控制器-驱动器托盘", "混闪", "4U 机架", "官方运输说明写明 60 drives", "", "", rack_u=4.0, max_drv=60.0)
    assert fix_e is not None and fix_e[0] == "T-HYB-M-CAP-S2"

    # P0 旗舰双控豁免：AFF A800（4U48/1.28TB缓存/150万）不得被口径2机械降档
    d_a800 = StorageDevice(standard_id="STO-TEST-A800", manufacturer="NetApp/NetApp", model="AFF A800", storage_family="全闪阵列", template_id="T-AFA-ENT", original_price=1500000, max_controllers=2.0, cache_gb=1280.0)
    assert decide_template_fix(d_a800, "全闪阵列（AFF）", "全NVMe", "4U", "4U48", "", "", ctl_txt="双控（Single Chassis HA Pair，2 HA controllers）", cache_gb=1280.0) is None

    # 非旗舰 2U 双控（低缓存/低价）误挂 ENT 仍按口径2降档至 T-AFA-H
    d_nonflag = StorageDevice(standard_id="STO-TEST-2U2C", manufacturer="NetApp/NetApp", model="MidArray 300", storage_family="全闪阵列", template_id="T-AFA-ENT", original_price=500000, max_controllers=2.0, cache_gb=128.0)
    fix_2c = decide_template_fix(d_nonflag, "全闪阵列", "全NVMe", "2U", "2U24", "", "", ctl_txt="双控", rack_u=2.0, cache_gb=128.0)
    assert fix_2c is not None and fix_2c[0] == "T-AFA-H"

    # 多控旗舰（如 HPE XP8 最高12控）不得被口径2误降档
    d_xp8 = StorageDevice(standard_id="STO-TEST-XP8", manufacturer="惠普&慧与/HP&HPE", model="XP8", storage_family="混合阵列", template_id="T-HYB-ENT", original_price=2500000)
    assert decide_template_fix(d_xp8, "旗舰企业级存储（HPE XP8）", "混闪", "42U", "", "", "", ctl_txt="官方：Controllers 2（Base）、2*/4（Performance，由Base升级按2控递增）、最高12（3对DKC）") is None

    # 1-pass 幂等：非旗舰双控但错挂在 T-HYB-ENT 的全闪阵列一步直接归位 T-AFA-H
    d_hybent_afa = StorageDevice(standard_id="STO-TEST-1PASS", manufacturer="NetApp/NetApp", model="AFF Test", storage_family="混合阵列", template_id="T-HYB-ENT", original_price=600000, max_controllers=2.0)
    fix_1p = decide_template_fix(d_hybent_afa, "旗舰全闪阵列", "全NVMe", "2U", "2U24", "", "", ctl_txt="双控", rack_u=2.0, cache_gb=128.0)
    assert fix_1p is not None and fix_1p[0] == "T-AFA-H"


def test_p0_p1_price_collision_fixes_and_dynamic_factors(ctx):
    # P0 分类纠偏：AFF A250 / FlashSystem 5200 / FAS-8xxx 连字符归一化
    assert classify_storage_device("NetApp/NetApp", "AFF A", "AFF A250", "SAN存储", "")[0] == "T-AFA-M"
    assert classify_storage_device("国际商业机器/IBM", "FlashSystem", "FlashSystem 5200", "SAN存储", "")[0] == "T-AFA-M"
    assert classify_storage_device("NetApp/NetApp", "FAS", "FAS-8700", "SAN存储", "")[0] == "T-HYB-ENT"
    assert classify_storage_device("NetApp/NetApp", "FAS", "FAS-8200", "SAN存储", "")[0] == "T-HYB-H"

    # P0 正则纠偏：剥离集群节点数与对比句盘位
    assert parse_controller_spec("双控（HA对）；集群可扩展2–24节点") == (None, 2)
    assert parse_max_drives("4U 控制框（同站 C250 会明确写 24 drive slots）", 4.0) is None
    assert parse_max_drives("扩展柜 2U12/2U25/4U24", 2.0) is None

    # P1 解析器
    assert parse_cache_gb("1.28 TB（另含 128 GB NVRAM）") == 1310.7
    assert parse_cache_gb("每控 64 GB") == 128.0
    assert parse_cache_gb("", model="AFF A250") == 128.0
    assert parse_media_type("全NVMe") == "NVMe"
    assert parse_media_type("全闪（AFF；具体NVMe/SAS以概览为准）", model="AFF A250") == "NVMe"
    assert parse_port_speed_gb("48×32G FC SFP+ 端口", family="SAN交换机") == 32.0
    assert parse_port_speed_gb("40口 HDR 200Gb/s InfiniBand", family="IB交换机") == 200.0
    assert parse_tape_specs("最多支持 6 个 LTO-8 驱动器，120 个槽位", "LTO-8") == (6.0, 120.0, "LTO-8")

    # P1 引擎动态驱动：AFF A150(64G SAS) < AFF C250(128G SAS) < AFF A250(128G NVMe)
    d_a150 = StorageDevice(id=901, standard_id="STO-T-A150", manufacturer="NetApp/NetApp", model="AFF A150", template_id="T-AFA-E", max_drives=24.0, cache_gb=64.0, media_type="SAS")
    d_c250 = StorageDevice(id=902, standard_id="STO-T-C250", manufacturer="NetApp/NetApp", model="AFF C250", template_id="T-AFA-M", max_drives=24.0, cache_gb=128.0, media_type="SAS")
    d_a250 = StorageDevice(id=903, standard_id="STO-T-A250", manufacturer="NetApp/NetApp", model="AFF A250", template_id="T-AFA-M", max_drives=24.0, cache_gb=128.0, media_type="NVMe")
    r_a150 = ctx.compute_device(d_a150)
    r_c250 = ctx.compute_device(d_c250)
    r_a250 = ctx.compute_device(d_a250)
    assert r_a150["standard_price"] < r_c250["standard_price"] < r_a250["standard_price"]
    assert r_a150["full_price"] < r_c250["full_price"] < r_a250["full_price"]

    # 校验 A150 64GB 缓存封顶为 2 条 32G，A250 切换为 STO-SSD-NVME384
    a150_cache = next(x for x in r_a150["bom_lines"] if x["pn"] == "STO-CACHE-32G")
    assert a150_cache["qty"] == 2.0 and a150_cache["full_qty"] == 2.0
    assert any(x["pn"] == "STO-SSD-NVME384" for x in r_a250["bom_lines"])

    # 磁带库驱动器数与旧代 LTO 切换（非模块化：满配半配）
    d_lib = StorageDevice(id=904, standard_id="STO-T-LIB", manufacturer="惠普&慧与/HP&HPE", model="MSL4048", template_id="T-LIB-S", tape_max_drives=4.0, lto_gen="LTO-4")
    r_lib = ctx.compute_device(d_lib)
    drv_line = next(x for x in r_lib["bom_lines"] if x["pn"] == "STO-TAPE-OLD")
    assert drv_line["qty"] == 2.0 and drv_line["full_qty"] == 4.0

    # 模块化磁带库：单模块上限驱动标配（≤3 半高），满配按 ≤2 模块封顶，不用满堆叠 48 驱
    # 预注入扩展模块部件（正式写库由 apply 脚本完成）
    if "STO-LIB-EXP" not in ctx.parts:
        ctx.param_rows.append(StoragePricingParam(
            sort_order=9990, section="磁带库体", name="P_STO_LIB_EXP",
            label="模块化磁带库扩展模块", value=86000.0, formula=None, note="IBM官网差额反推", is_section=False,
        ))
        ctx.parts["STO-LIB-EXP"] = StoragePricingPart(
            sort_order=9990, pn="STO-LIB-EXP", part_class="磁带库体",
            description="模块化磁带库扩展模块(约40槽/可装驱动器/含电源)",
            apply_brand_coef=True, price_formula="=P_STO_LIB_EXP",
            price_nature="推算", price_source="IBM官网TS4300差额反推×0.75",
        )
        ctx.refresh_formulas()

    d_mod = StorageDevice(
        id=905, standard_id="STO-T-TS4300", manufacturer="国际商业机器/IBM", model="TS4300",
        template_id="T-LIB-M", tape_max_drives=48.0, tape_max_slots=640.0,
        tape_module_max_drives=3.0, tape_module_max_slots=40.0, lto_gen="LTO-9",
    )
    r_mod = ctx.compute_device(d_mod)
    mod_drv = next(x for x in r_mod["bom_lines"] if x["pn"] == "STO-LTO-DRV")
    assert mod_drv["qty"] == 3.0 and mod_drv["full_qty"] == 6.0
    assert "模块化" in (mod_drv.get("sizing_rule") or "")
    mod_exp = next(x for x in r_mod["bom_lines"] if x["pn"] == "STO-LIB-EXP")
    assert mod_exp["qty"] == 0.0 and mod_exp["full_qty"] == 1.0

    # 两模块 SKU（80 槽）：标配即含 1 个扩展模块；驱动器标配仍按基础模块 ≤3
    d_80 = StorageDevice(
        id=906, standard_id="STO-T-TS4300-80", manufacturer="国际商业机器/IBM", model="TS4300-80",
        template_id="T-LIB-M", tape_max_drives=6.0, tape_max_slots=80.0,
        tape_module_max_drives=3.0, tape_module_max_slots=40.0, lto_gen="LTO-9", rack_units=6.0,
    )
    r_80 = ctx.compute_device(d_80)
    exp80 = next(x for x in r_80["bom_lines"] if x["pn"] == "STO-LIB-EXP")
    assert exp80["qty"] == 1.0 and exp80["full_qty"] == 1.0
    drv80 = next(x for x in r_80["bom_lines"] if x["pn"] == "STO-LTO-DRV")
    assert drv80["qty"] == 3.0 and drv80["full_qty"] == 6.0


def test_device_own_bom_overrides_template_and_supports_trial(ctx):
    # D-067 第二步：型号自有 BOM 优先于模板且不受模板级 max_drives/cache_gb 覆写，仍支持报价试算
    d = StorageDevice(
        id=999, standard_id="STO-T-OWNBOM", manufacturer="NetApp/NetApp", model="E2860",
        template_id="T-HYB-M-CAP", max_drives=60.0, cache_gb=128.0,
    )
    # 无自有 BOM 时走模板兜底
    res_tpl = ctx.compute_device(d)
    assert res_tpl["bom_source"] == "template"

    # 配置型号自有 BOM（显式 1 框 + 2 控 + 24/60 盘，不含通用缓存条）
    def opt(sort, group, stype, pn, qty, full, note):
        return StorageDeviceOption(standard_id="STO-T-OWNBOM", option_group=group, select_type=stype, pn=pn,
                                   is_default=True, default_qty=qty, max_qty=full, sort_order=sort, note=note)

    ctx.device_options["STO-T-OWNBOM"] = [
        opt(1, "底座", "单选", "STO-FRM-HYB-MC", 1, 1, "DE460C"),
        opt(2, "控制器", "单选", "STO-CTL-MOD-HYB-E", 2, 2, "E2800双控"),
        opt(3, "硬盘", "数量", "STO-HDD-NLSAS8", 24, 60, "显式24/60盘"),
    ]
    try:
        res_own = ctx.compute_device(d)
        assert res_own["bom_source"] == "device_bom"
        assert len(res_own["bom_lines"]) == 3
        assert not any(x["pn"] == "STO-CACHE-32G" for x in res_own["bom_lines"])
        # 确认未被 max_drives=60 强改为 30 盘，严格尊重自有 BOM 的 24 盘
        hdd = next(x for x in res_own["bom_lines"] if x["pn"] == "STO-HDD-NLSAS8")
        assert hdd["qty"] == 24.0 and hdd["full_qty"] == 60.0
        # 确认报价试算 extra_adjustments 仍生效
        res_trial = ctx.compute_device(d, extra_adjustments=[{"action": "改数量", "pn": "STO-HDD-NLSAS8", "qty": 48}])
        assert res_trial["standard_price"] > res_own["standard_price"]
    finally:
        ctx.device_options.pop("STO-T-OWNBOM", None)



def test_netapp_e_series_tier_templates_are_distinct(ctx):
    """E2660/E2760/E2860/E5460/E5760 不得再共用同一模板和同一标准/满配价。"""
    cases = [
        ("E2600", "E2660", "T-HYB-E-CAP-S2A"),
        ("E2700", "E2760", "T-HYB-E-CAP-S2B"),
        ("E2800", "E2860", "T-HYB-E-CAP-S3"),
        ("E5400", "E5460", "T-HYB-M-CAP-S2"),
        ("E5700", "E5760", "T-HYB-M-CAP-S3"),
    ]
    tids = []
    stds = []
    fulls = []
    for series, model, expected in cases:
        tid = classify_storage_device("NetApp/NetApp", series, model, "SAN存储", "")[0]
        assert tid == expected, f"{model} expected {expected}, got {tid}"
        tids.append(tid)
        d = StorageDevice(
            id=910 + len(tids),
            standard_id=f"STO-T-{model}",
            manufacturer="NetApp/NetApp",
            model=model,
            template_id=tid,
            max_drives=60.0,
        )
        r = ctx.compute_device(d)
        assert r["standard_price"] is not None and r["full_price"] is not None
        stds.append(r["standard_price"])
        fulls.append(r["full_price"])
    assert len(set(tids)) == 5
    assert len(set(stds)) == 5
    assert len(set(fulls)) == 5
    # 入门三代应递增；中端 SAS-3 高于中端 SAS-2
    assert stds[0] < stds[1] < stds[2]
    assert fulls[0] < fulls[1] < fulls[2]
    assert stds[3] < stds[4]
    assert fulls[3] < fulls[4]

    # 12 盘与全闪分档，且 EF 不落入混合新模板
    assert classify_storage_device("NetApp/NetApp", "E2600", "E2612", "SAN存储", "")[0] == "T-HYB-E-S2A"
    assert classify_storage_device("NetApp/NetApp", "E2700", "E2712", "SAN存储", "")[0] == "T-HYB-E-S2B"
    assert classify_storage_device("NetApp/NetApp", "E2800", "E2812", "SAN存储", "")[0] == "T-HYB-E-S3"
    assert classify_storage_device("NetApp/NetApp", "E5600", "E5600", "SAN存储", "")[0] == "T-HYB-M-S2"
    assert classify_storage_device("NetApp/NetApp", "EF", "EF560", "SAN存储", "")[0] == "T-AFA-M-S2"
    assert classify_storage_device("NetApp/NetApp", "EF", "EF570", "SAN存储", "")[0] == "T-AFA-M-S3"

    # 无法可靠映射的型号仍走原规则（FAS 不进 E 分档；其它品牌同型号字面不改挂）
    assert classify_storage_device("NetApp/NetApp", "FAS", "FAS-8700", "SAN存储", "")[0] == "T-HYB-ENT"
    assert classify_storage_device("戴尔&易安信/DELL&EMC", "E-Series", "E2660", "SAN存储", "")[0] != "T-HYB-E-CAP-S2A"

"""存储部件库两层标注数据（D-068 第一步）：STO- 规格件的类别参数，厂商件的层级、归属规格件、品牌与类别参数。

只描述结构，不含任何单价；单价仍由各部件既有公式与命名参数决定。
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from app.storage_pricing.layers import LAYER_CONCRETE, LAYER_UNIQUE


def _ctl(tier, gen, array, **extra):
    return {"tier": tier, "backend_gen": gen, "array_type": array, **extra}


def _frm(tier, gen, array, form="标准", **extra):
    return {"tier": tier, "backend_gen": gen, "array_type": array, "frame_form": form, **extra}


def _disk(gb, media, iface, ff=None, rpm=None):
    out = {"capacity_gb": gb, "media": media, "interface": iface}
    if ff:
        out["form_factor"] = ff
    if rpm:
        out["rpm"] = rpm
    return out


# ---------------------------------------------------------------------------
# STO- 规格件：只写规格依据参数（必要时补少量非依据参数）
# ---------------------------------------------------------------------------
SPEC_ATTRS: Dict[str, Dict[str, Any]] = {
    "STO-CACHE-32G": {"capacity_gb": 32},
    "STO-HDD-SAS24": _disk(2400, "HDD", "SAS", "2.5", 10000),
    "STO-HDD-NLSAS8": _disk(8000, "HDD", "NL-SAS", "3.5", 7200),
    "STO-HDD-SATA4": _disk(4000, "HDD", "SATA", "3.5", 7200),
    "STO-SSD-SAS384": _disk(3840, "SSD", "SAS"),
    "STO-SSD-NVME384": _disk(3840, "SSD", "NVMe"),
    "STO-LTO-DRV": {"drive_class": "主流LTO", "lto_gen": "LTO-7/8/9"},
    "STO-TAPE-OLD": {"drive_class": "旧代", "lto_gen": "DAT/DDS/LTO-2~4"},
    "STO-BKP-DISK": {"spec_level": "备份一体机 24TB 裸容硬盘组"},
    "STO-BKP-SW": {"license_type": "备份重删/防勒索许可单元"},
    "STO-SFP-FC": {"module_type": "FC 光模块", "speed_gb": 32},
    "STO-SW-HIGH": {"license_type": "高端存储软件许可包"},
    "STO-SW-ENT": {"license_type": "旗舰多控存储软件许可包"},
    "STO-SW-AFA-ENT": {"license_type": "旗舰全闪高级特性许可包"},
    "STO-SDS-LIC": {"license_type": "分布式存储单节点许可"},
    "STO-SDS-SW": {"spec_level": "分布式集群 25G/100G 交换机"},
    "STO-LIB-SW": {"license_type": "大型磁带库管理与逻辑分区许可"},
    "STO-GW-LIC": {"license_type": "存储虚拟化网关许可"},

    "STO-CTL-HYB-E": {"tier": "入门", "array_type": "混合", "frame_form": "标准", "controllers": 2},
    "STO-CTL-HYB-M": {"tier": "中端", "array_type": "混合", "frame_form": "标准", "controllers": 2},
    "STO-CTL-HYB-MC": {"tier": "中端", "array_type": "混合", "frame_form": "高密4U60", "controllers": 2},
    "STO-CTL-HYB-H": {"tier": "高端", "array_type": "混合", "frame_form": "标准", "controllers": 2},
    "STO-ENG-HYB-ENT": {"tier": "旗舰", "array_type": "混合", "frame_form": "标准", "controllers": 2},
    "STO-CTL-AFA-E": {"tier": "入门", "array_type": "全闪", "frame_form": "标准", "controllers": 2},
    "STO-CTL-AFA-M": {"tier": "中端", "array_type": "全闪", "frame_form": "标准", "controllers": 2},
    "STO-CTL-AFA-H": {"tier": "高端", "array_type": "全闪", "frame_form": "标准", "controllers": 2},
    "STO-ENG-AFA-ENT": {"tier": "旗舰", "array_type": "全闪", "frame_form": "标准", "controllers": 2},

    "STO-FRM-HYB-E": _frm("入门", "通用", "混合"),
    "STO-FRM-HYB-M": _frm("中端", "通用", "混合"),
    "STO-FRM-HYB-MC": _frm("中端", "通用", "混合", "高密4U60", drive_bays=60, rack_units=4),
    "STO-FRM-HYB-H": _frm("高端", "通用", "混合"),
    "STO-FRM-AFA-E": _frm("入门", "通用", "全闪"),
    "STO-FRM-AFA-M": _frm("中端", "通用", "全闪"),
    "STO-FRM-AFA-H": _frm("高端", "通用", "全闪"),
    "STO-FRM-HYB-E-S3": _frm("入门", "SAS-3", "混合", rack_units=2),
    "STO-FRM-HYB-M-S3": _frm("中端", "SAS-3", "混合", rack_units=2),
    "STO-FRM-HYB-MC-S3": _frm("中端", "SAS-3", "混合", "高密4U60", drive_bays=60, rack_units=4),
    "STO-FRM-AFA-M-S3": _frm("中端", "SAS-3", "全闪"),

    "STO-EFRM-HYB-ENT": {"tier": "旗舰", "array_type": "混合", "controller_slots": 2},
    "STO-EFRM-AFA-ENT": {"tier": "旗舰", "array_type": "全闪", "controller_slots": 2},
    "STO-SDS-NODE": {"spec_level": "分布式存储单节点硬件底座"},

    "STO-CTL-MOD-HYB-E": _ctl("入门", "通用", "混合"),
    "STO-CTL-MOD-HYB-M": _ctl("中端", "通用", "混合"),
    "STO-CTL-MOD-HYB-H": _ctl("高端", "通用", "混合"),
    "STO-CTL-MOD-HYB-ENT": _ctl("旗舰", "通用", "混合"),
    "STO-CTL-MOD-AFA-E": _ctl("入门", "通用", "全闪"),
    "STO-CTL-MOD-AFA-M": _ctl("中端", "通用", "全闪"),
    "STO-CTL-MOD-AFA-H": _ctl("高端", "通用", "全闪"),
    "STO-CTL-MOD-AFA-ENT": _ctl("旗舰", "通用", "全闪"),
    "STO-CTL-MOD-HYB-E-G2": _ctl("入门", "SAS-2后继", "混合"),
    "STO-CTL-MOD-HYB-E-S3": _ctl("入门", "SAS-3", "混合"),
    "STO-CTL-MOD-HYB-M-S3": _ctl("中端", "SAS-3", "混合"),
    "STO-CTL-MOD-AFA-M-S3": _ctl("中端", "SAS-3", "全闪"),

    "STO-FC-16": {"switch_class": "16口级", "port_count": 16},
    "STO-FC-24": {"switch_class": "24口级", "port_count": 24},
    "STO-FC-48": {"switch_class": "48口级", "port_count": 48},
    "STO-FC-DIR-M": {"switch_class": "中型导向器"},
    "STO-FC-DIR-H": {"switch_class": "大型导向器"},
    "STO-FC-BRIDGE": {"switch_class": "协议桥接器"},
    "STO-IB-LEAF": {"spec_level": "36/40 口 IB 叶交换机"},
    "STO-IB-DIR": {"spec_level": "IB 核心导向器机框"},

    "STO-JBOD-12": {"shelf_spec": "2U12", "drive_bays": 12},
    "STO-JBOD-24": {"shelf_spec": "2U24", "drive_bays": 24},
    "STO-JBOD-4U24": {"shelf_spec": "4U24", "drive_bays": 24},
    "STO-JBOD-60": {"shelf_spec": "4U60", "drive_bays": 60},
    "STO-JBOD-ENT": {"shelf_spec": "高端专用"},

    "STO-LIB-S": {"spec_level": "小型磁带库（24-48 槽）"},
    "STO-LIB-M": {"spec_level": "中型磁带库（80-200 槽）"},
    "STO-LIB-L": {"spec_level": "大型企业磁带库"},
    "STO-LIB-EXP": {"spec_level": "模块化磁带库扩展模块（约40槽，可装驱动器，含电源）"},
    "STO-BKP-HEAD-S": {"spec_level": "备份一体机标准控制机头"},
    "STO-BKP-HEAD-H": {"spec_level": "备份一体机高端双控机头"},
    "STO-BKP-SHELF": {"spec_level": "备份一体机外接扩展柜（含盘）"},
    "STO-VTL-MF-HEAD": {"spec_level": "大型机 VTL 旗舰集群引擎"},
    "STO-NAS-DT2": {"bay_class": "桌面2盘", "drive_bays": 2},
    "STO-NAS-DT4": {"bay_class": "桌面4盘", "drive_bays": 4},
    "STO-NAS-DT8": {"bay_class": "桌面8盘及以上", "drive_bays": 8},
    "STO-NAS-RACK": {"bay_class": "机架"},
    "STO-NVR-BASE": {"spec_level": "安防/视频监控存储机箱"},
    "STO-GW-BASE": {"spec_level": "存储虚拟化网关双节点底座"},
    "STO-OPT-LIB": {"spec_level": "蓝光/光盘存储库标准单元"},
    "STO-OPT-ENT": {"spec_level": "大型企业级蓝光光盘库"},

    "STO-HIC-FC8": {"protocol": "FC", "speed_gb": 8},
    "STO-HIC-FC16": {"protocol": "FC", "speed_gb": 16},
    "STO-HIC-FC32": {"protocol": "FC", "speed_gb": 32},
}


# ---------------------------------------------------------------------------
# 拆细规格件：基础件同时被通用模板与 SAS-2 初代模板引用，拆出 -S2 件，沿用基础件公式（价格不变）
# (新 PN, 基础 PN, 说明, 改挂的模板)
# ---------------------------------------------------------------------------
SPEC_SPLITS = [
    ("STO-CTL-MOD-HYB-E-S2", "STO-CTL-MOD-HYB-E", "入门混合单控制器（SAS-2 初代）",
     ("T-HYB-E-S2A", "T-HYB-E-CAP-S2A")),
    ("STO-CTL-MOD-HYB-M-S2", "STO-CTL-MOD-HYB-M", "中端混合单控制器（SAS-2）",
     ("T-HYB-M-S2", "T-HYB-M-CAP-S2")),
    ("STO-CTL-MOD-AFA-M-S2", "STO-CTL-MOD-AFA-M", "中端全闪单控制器（SAS-2）", ("T-AFA-M-S2",)),
    ("STO-FRM-HYB-E-S2", "STO-FRM-HYB-E", "入门混合控制框（SAS-2）", ("T-HYB-E-S2A", "T-HYB-E-S2B")),
    ("STO-FRM-HYB-M-S2", "STO-FRM-HYB-M", "中端混合控制框（SAS-2）", ("T-HYB-M-S2",)),
    ("STO-FRM-HYB-MC-S2", "STO-FRM-HYB-MC", "中端大容量混合控制框（SAS-2 4U60）",
     ("T-HYB-E-CAP-S2A", "T-HYB-E-CAP-S2B", "T-HYB-M-CAP-S2")),
    ("STO-FRM-AFA-M-S2", "STO-FRM-AFA-M", "中端全闪控制框（SAS-2）", ("T-AFA-M-S2",)),
]


def split_attrs(new_pn: str, base_pn: str) -> Dict[str, Any]:
    attrs = dict(SPEC_ATTRS[base_pn])
    attrs["backend_gen"] = "SAS-2"
    return attrs


# ---------------------------------------------------------------------------
# 厂商件：pn -> (层级, 所属规格件, 品牌, 类别参数)
# ---------------------------------------------------------------------------
Label = Tuple[str, Optional[str], str, Dict[str, Any]]

NTAP, DELL, HPE, QNAP, SYN, BR, CSCO = "NetApp", "Dell", "HPE", "QNAP", "Synology", "Brocade", "Cisco"


def _c(spec_pn, brand, attrs) -> Label:
    return (LAYER_CONCRETE, spec_pn, brand, attrs)


def _u(brand, attrs) -> Label:
    return (LAYER_UNIQUE, None, brand, attrs)


def _spec_ctl(spec_pn: str, **extra) -> Dict[str, Any]:
    base = SPEC_ATTRS.get(spec_pn) or split_attrs(spec_pn, _SPLIT_BASE[spec_pn])
    return {**base, **extra}


_SPLIT_BASE = {new: base for new, base, *_ in SPEC_SPLITS}

VENDOR_LABELS: Dict[str, Label] = {
    # NetApp E 系列控制框（托盘）
    "NTAP-FRM-DE1600": _c("STO-FRM-HYB-E-S2", NTAP, _spec_ctl("STO-FRM-HYB-E-S2", drive_bays=12, rack_units=2)),
    "NTAP-FRM-DE5600": _c("STO-FRM-HYB-E-S2", NTAP, _spec_ctl("STO-FRM-HYB-E-S2", drive_bays=24, rack_units=2)),
    "NTAP-FRM-DE6600": _c("STO-FRM-HYB-MC-S2", NTAP, _spec_ctl("STO-FRM-HYB-MC-S2")),
    "NTAP-FRM-DE212C": _c("STO-FRM-HYB-E-S3", NTAP, _spec_ctl("STO-FRM-HYB-E-S3", drive_bays=12)),
    "NTAP-FRM-DE224C": _c("STO-FRM-HYB-E-S3", NTAP, _spec_ctl("STO-FRM-HYB-E-S3", drive_bays=24)),
    "NTAP-FRM-DE460C": _c("STO-FRM-HYB-MC-S3", NTAP, _spec_ctl("STO-FRM-HYB-MC-S3")),
    # NetApp E / EF 单控制器
    "NTAP-CTL-E2600-2G": _c("STO-CTL-MOD-HYB-E-S2", NTAP, _spec_ctl("STO-CTL-MOD-HYB-E-S2", memory_gb=2)),
    "NTAP-CTL-E2700-4G": _c("STO-CTL-MOD-HYB-E-G2", NTAP, _spec_ctl("STO-CTL-MOD-HYB-E-G2", memory_gb=4)),
    "NTAP-CTL-E2700-8G": _c("STO-CTL-MOD-HYB-E-G2", NTAP, _spec_ctl("STO-CTL-MOD-HYB-E-G2", memory_gb=8)),
    "NTAP-CTL-E2800-8G": _c("STO-CTL-MOD-HYB-E-S3", NTAP, _spec_ctl("STO-CTL-MOD-HYB-E-S3", memory_gb=8)),
    "NTAP-CTL-E2800-32G": _c("STO-CTL-MOD-HYB-E-S3", NTAP, _spec_ctl("STO-CTL-MOD-HYB-E-S3", memory_gb=32)),
    "NTAP-CTL-E5400-6G": _c("STO-CTL-MOD-HYB-M-S2", NTAP, _spec_ctl("STO-CTL-MOD-HYB-M-S2", memory_gb=6)),
    "NTAP-CTL-E5400-12G": _c("STO-CTL-MOD-HYB-M-S2", NTAP, _spec_ctl("STO-CTL-MOD-HYB-M-S2", memory_gb=12)),
    "NTAP-CTL-E5500-12G": _c("STO-CTL-MOD-HYB-M-S2", NTAP, _spec_ctl("STO-CTL-MOD-HYB-M-S2", memory_gb=12)),
    "NTAP-CTL-E5600-12G": _c("STO-CTL-MOD-HYB-M-S2", NTAP, _spec_ctl("STO-CTL-MOD-HYB-M-S2", memory_gb=12)),
    "NTAP-CTL-E5600-48G": _c("STO-CTL-MOD-HYB-M-S2", NTAP, _spec_ctl("STO-CTL-MOD-HYB-M-S2", memory_gb=48)),
    "NTAP-CTL-E5700-16G": _c("STO-CTL-MOD-HYB-M-S3", NTAP, _spec_ctl("STO-CTL-MOD-HYB-M-S3", memory_gb=16)),
    "NTAP-CTL-E5700-64G": _c("STO-CTL-MOD-HYB-M-S3", NTAP, _spec_ctl("STO-CTL-MOD-HYB-M-S3", memory_gb=64)),
    "NTAP-CTL-EF550-12G": _c("STO-CTL-MOD-AFA-M-S2", NTAP, _spec_ctl("STO-CTL-MOD-AFA-M-S2", memory_gb=12)),
    "NTAP-CTL-EF560-12G": _c("STO-CTL-MOD-AFA-M-S2", NTAP, _spec_ctl("STO-CTL-MOD-AFA-M-S2", memory_gb=12)),
    "NTAP-CTL-EF570-64G": _c("STO-CTL-MOD-AFA-M-S3", NTAP, _spec_ctl("STO-CTL-MOD-AFA-M-S3", memory_gb=64)),
    # NetApp 主机接口卡
    "NTAP-HIC-E26-FC8-4P": _c("STO-HIC-FC8", NTAP, {"protocol": "FC", "speed_gb": 8, "ports": 4}),
    "NTAP-HIC-E27-FC16-4P": _c("STO-HIC-FC16", NTAP, {"protocol": "FC", "speed_gb": 16, "ports": 4}),
    "NTAP-HIC-E28-FC32-4P": _c("STO-HIC-FC32", NTAP, {"protocol": "FC", "speed_gb": 32, "ports": 4}),
    "NTAP-HIC-E56-FC16-4P": _c("STO-HIC-FC16", NTAP, {"protocol": "FC", "speed_gb": 16, "ports": 4}),
    "NTAP-HIC-E57-FC32-4P": _c("STO-HIC-FC32", NTAP, {"protocol": "FC", "speed_gb": 32, "ports": 4}),
    "NTAP-IO-32GFC-4P": _c("STO-HIC-FC32", NTAP, {"protocol": "FC", "speed_gb": 32, "ports": 4}),
    "NTAP-IO-100GE-2P": _u(NTAP, {"protocol": "以太网", "speed_gb": 100, "ports": 2}),
    # NetApp AFF 控制框 / 单控制器
    "NTAP-FRM-AFF-2U24-SAS": _c("STO-FRM-AFA-E", NTAP, _spec_ctl("STO-FRM-AFA-E", drive_bays=24, rack_units=2)),
    "NTAP-FRM-AFF-2U24-NVME": _c("STO-FRM-AFA-M", NTAP, _spec_ctl("STO-FRM-AFA-M", drive_bays=24, rack_units=2)),
    "NTAP-FRM-AFF-4U24-S": _c("STO-FRM-AFA-H", NTAP, _spec_ctl("STO-FRM-AFA-H", drive_bays=24, rack_units=4)),
    "NTAP-FRM-AFF-8U-MOD": _c("STO-EFRM-AFA-ENT", NTAP, {"tier": "旗舰", "array_type": "全闪", "controller_slots": 2}),
    "NTAP-CTL-AFF-C190": _c("STO-CTL-MOD-AFA-E", NTAP, _spec_ctl("STO-CTL-MOD-AFA-E", memory_gb=32)),
    "NTAP-CTL-AFF-A150": _c("STO-CTL-MOD-AFA-E", NTAP, _spec_ctl("STO-CTL-MOD-AFA-E", memory_gb=32)),
    "NTAP-CTL-AFF-C250": _c("STO-CTL-MOD-AFA-M", NTAP, _spec_ctl("STO-CTL-MOD-AFA-M", memory_gb=64)),
    "NTAP-CTL-AFF-A300": _c("STO-CTL-MOD-AFA-M", NTAP, _spec_ctl("STO-CTL-MOD-AFA-M", memory_gb=128)),
    "NTAP-CTL-AFF-A320": _c("STO-CTL-MOD-AFA-M", NTAP, _spec_ctl("STO-CTL-MOD-AFA-M", memory_gb=192)),
    "NTAP-CTL-AFF-A400": _c("STO-CTL-MOD-AFA-H", NTAP, _spec_ctl("STO-CTL-MOD-AFA-H", memory_gb=128)),
    "NTAP-CTL-AFF-A700S": _c("STO-CTL-MOD-AFA-H", NTAP, _spec_ctl("STO-CTL-MOD-AFA-H", memory_gb=256)),
    "NTAP-CTL-AFF-A800": _c("STO-CTL-MOD-AFA-ENT", NTAP, _spec_ctl("STO-CTL-MOD-AFA-ENT", memory_gb=640)),
    # NetApp 扩展盘框
    "NTAP-SHF-DS224C": _c("STO-JBOD-24", NTAP, {"shelf_spec": "2U24", "interface": "SAS", "drive_bays": 24}),
    "NTAP-SHF-NS224": _c("STO-JBOD-ENT", NTAP, {"shelf_spec": "高端专用", "interface": "NVMe", "drive_bays": 24}),
    "NTAP-SHF-DS460C": _c("STO-JBOD-60", NTAP, {"shelf_spec": "4U60", "interface": "SAS", "drive_bays": 60}),
    # HPE
    "HPE-SHF-MSA2060-LFF": _c("STO-JBOD-12", HPE, {"shelf_spec": "2U12", "interface": "SAS", "drive_bays": 12}),
    "HPE-DRV-LTO8-INT": _c("STO-LTO-DRV", HPE, {"drive_class": "主流LTO", "lto_gen": "LTO-8", "mount": "内置"}),
    # QNAP / Synology
    "QNAP-TS-873AEU-RP": _c("STO-NAS-RACK", QNAP, {"bay_class": "机架", "drive_bays": 8, "rack_units": 2}),
    "QNAP-TS-1673AU-RP": _c("STO-NAS-RACK", QNAP, {"bay_class": "机架", "drive_bays": 16, "rack_units": 3}),
    "QNAP-TS-H1886XU-RP": _c("STO-NAS-RACK", QNAP, {"bay_class": "机架", "drive_bays": 18, "rack_units": 2}),
    "QNAP-TL-D800C": _u(QNAP, {"shelf_spec": "桌面", "interface": "USB", "drive_bays": 8}),
    "QNAP-TL-D1600S": _u(QNAP, {"shelf_spec": "桌面", "interface": "SATA", "drive_bays": 16}),
    "SYN-DS2422P": _c("STO-NAS-DT8", SYN, {"bay_class": "桌面8盘及以上", "drive_bays": 12}),
    "SYN-RS1221RPP": _c("STO-NAS-RACK", SYN, {"bay_class": "机架", "drive_bays": 8, "rack_units": 2}),
    "SYN-RS422P": _c("STO-NAS-RACK", SYN, {"bay_class": "机架", "drive_bays": 4, "rack_units": 1}),
    "SYN-DS223": _c("STO-NAS-DT2", SYN, {"bay_class": "桌面2盘", "drive_bays": 2}),
    "SYN-DS223J": _c("STO-NAS-DT2", SYN, {"bay_class": "桌面2盘", "drive_bays": 2}),
    # SAN 交换机与端口许可
    "NTAP-SW-G620-24-NOSFP": _c("STO-FC-24", NTAP, {"switch_class": "24口级", "port_count": 24, "speed_gb": 32, "sfp_included": False}),
    "DELL-SW-DS6620B-24-SFP": _c("STO-FC-24", DELL, {"switch_class": "24口级", "port_count": 24, "speed_gb": 32, "sfp_included": True}),
    "DELL-POD-G620-12P-SFP": _u(DELL, {"license_type": "G620 12 口 POD 激活许可（含 12×32G SFP）", "ports": 12}),
    "BR-6510-24-16G-R": _c("STO-FC-24", BR, {"switch_class": "24口级", "port_count": 24, "speed_gb": 16, "sfp_included": True}),
    "BR-6510-24-16G-F": _c("STO-FC-24", BR, {"switch_class": "24口级", "port_count": 24, "speed_gb": 16, "sfp_included": True}),
    "BR-6510-24-8G-R": _c("STO-FC-24", BR, {"switch_class": "24口级", "port_count": 24, "speed_gb": 8, "sfp_included": True}),
    "BR-6510-24-8G-F": _c("STO-FC-24", BR, {"switch_class": "24口级", "port_count": 24, "speed_gb": 8, "sfp_included": True}),
    "BR-6510-48-16G-R": _c("STO-FC-48", BR, {"switch_class": "48口级", "port_count": 48, "speed_gb": 16, "sfp_included": True}),
    "BR-6510-48-16G-F": _c("STO-FC-48", BR, {"switch_class": "48口级", "port_count": 48, "speed_gb": 16, "sfp_included": True}),
    "CSCO-MDS9148T-24": _c("STO-FC-24", CSCO, {"switch_class": "24口级", "port_count": 24, "speed_gb": 32, "sfp_included": False}),
    # Dell PowerVault / Unity
    "DELL-FRM-ME5024": _c("STO-FRM-HYB-E-S3", DELL, _spec_ctl("STO-FRM-HYB-E-S3", drive_bays=24)),
    "DELL-FRM-ME5012": _c("STO-FRM-HYB-E-S3", DELL, _spec_ctl("STO-FRM-HYB-E-S3", drive_bays=12)),
    "DELL-SHF-ME412": _c("STO-JBOD-12", DELL, {"shelf_spec": "2U12", "interface": "SAS", "drive_bays": 12}),
    "DELL-SHF-ME424": _c("STO-JBOD-24", DELL, {"shelf_spec": "2U24", "interface": "SAS", "drive_bays": 24}),
    "DELL-SHF-UNITY-2U25": _c("STO-JBOD-24", DELL, {"shelf_spec": "2U24", "interface": "SAS", "drive_bays": 25}),
}

# ---------------------------------------------------------------------------
# 整机件（HA 双控整机 / 机头 / 控制器对）：待负责人确认拆分口径后由写库脚本拆开，拆前不标注
# pn -> (参数名, 控制器规格件, 机框规格件, 控制器数, 品牌, 说明)
# 分摊比例取该型号所挂模板中控制器与机框规格件的价比，合计等于原整机参数。
# ---------------------------------------------------------------------------
WHOLE_MACHINE_PARTS: Dict[str, Tuple[str, str, Optional[str], int, str, str]] = {
    "NTAP-CTL-AFF-A200": ("P_NTAP_CTL_AFF_A200", "STO-CTL-MOD-AFA-E", "STO-FRM-AFA-E", 2, NTAP, "AFF A200 2U24"),
    "NTAP-CTL-AFF-A220": ("P_NTAP_CTL_AFF_A220", "STO-CTL-MOD-AFA-E", "STO-FRM-AFA-E", 2, NTAP, "AFF A220 2U24"),
    "NTAP-CTL-AFF-A250": ("P_NTAP_CTL_AFF_A250", "STO-CTL-MOD-AFA-M", "STO-FRM-AFA-M", 2, NTAP, "AFF A250 2U24 NVMe"),
    "NTAP-CTL-AFF-A700": ("P_NTAP_CTL_AFF_A700", "STO-CTL-MOD-AFA-H", "STO-FRM-AFA-H", 2, NTAP, "AFF A700 8U"),
    "NTAP-CTL-AFF-A900": ("P_NTAP_CTL_AFF_A900", "STO-CTL-MOD-AFA-ENT", "STO-EFRM-AFA-ENT", 2, NTAP, "AFF A900 8U"),
    "NTAP-FRM-AFF-4U48-NVME": ("P_NTAP_FRM_AFF_4U48_NVME", "STO-CTL-MOD-AFA-ENT", "STO-EFRM-AFA-ENT", 2, NTAP, "AFF A800 4U48 NVMe"),
    "NTAP-FRM-AFF-3U-HEAD": ("P_NTAP_FRM_AFF_3U_HEAD", "STO-CTL-MOD-AFA-M", "STO-FRM-AFA-M", 2, NTAP, "AFF A300 3U 机头"),
    "NTAP-FRM-AFF-2U-HEAD": ("P_NTAP_FRM_AFF_2U_HEAD", "STO-CTL-MOD-AFA-M", "STO-FRM-AFA-M", 2, NTAP, "AFF A320 2U 机头"),
    "NTAP-FRM-AFF-4U-HEAD": ("P_NTAP_FRM_AFF_4U_HEAD", "STO-CTL-MOD-AFA-H", "STO-FRM-AFA-H", 2, NTAP, "AFF A400 4U 机头"),
    "NTAP-HA-FAS2620": ("P_NTAP_HA_FAS2620", "STO-CTL-MOD-HYB-M", "STO-FRM-HYB-M", 2, NTAP, "FAS2620 2U12"),
    "NTAP-HA-FAS2650": ("P_NTAP_HA_FAS2650", "STO-CTL-MOD-HYB-M", "STO-FRM-HYB-M", 2, NTAP, "FAS2650 2U24"),
    "NTAP-HA-FAS2720": ("P_NTAP_HA_FAS2720", "STO-CTL-MOD-HYB-M", "STO-FRM-HYB-M", 2, NTAP, "FAS2720 2U12"),
    "NTAP-HA-FAS2750": ("P_NTAP_HA_FAS2750", "STO-CTL-MOD-HYB-M", "STO-FRM-HYB-M", 2, NTAP, "FAS2750 2U24"),
    "NTAP-HA-FAS8040": ("P_NTAP_HA_FAS8040", "STO-CTL-MOD-HYB-H", "STO-FRM-HYB-H", 2, NTAP, "FAS8040 4U 机头"),
    "NTAP-HA-FAS8200": ("P_NTAP_HA_FAS8200", "STO-CTL-MOD-HYB-H", "STO-FRM-HYB-H", 2, NTAP, "FAS8200 3U 机头"),
    "NTAP-HA-FAS8300": ("P_NTAP_HA_FAS8300", "STO-CTL-MOD-HYB-ENT", "STO-EFRM-HYB-ENT", 2, NTAP, "FAS8300 4U 机头"),
    "NTAP-HA-FAS8700": ("P_NTAP_HA_FAS8700", "STO-CTL-MOD-HYB-ENT", "STO-EFRM-HYB-ENT", 2, NTAP, "FAS8700 4U 机头"),
    "HPE-HA-MSA2060-FC-SFF": ("P_HPE_HA_MSA2060_FC_SFF", "STO-CTL-MOD-HYB-E", "STO-FRM-HYB-E", 2, HPE, "MSA 2060 FC SFF 2U24"),
    "HPE-HA-MSA2060-FC-LFF": ("P_HPE_HA_MSA2060_FC_LFF", "STO-CTL-MOD-HYB-E", "STO-FRM-HYB-E", 2, HPE, "MSA 2060 FC LFF 2U12"),
    "HPE-HA-MSA2060-ISCSI-SFF": ("P_HPE_HA_MSA2060_ISCSI_SFF", "STO-CTL-MOD-HYB-E", "STO-FRM-HYB-E", 2, HPE, "MSA 2060 iSCSI SFF 2U24"),
    "HPE-HA-MSA2060-SAS-SFF": ("P_HPE_HA_MSA2060_SAS_SFF", "STO-CTL-MOD-HYB-E", "STO-FRM-HYB-E", 2, HPE, "MSA 2060 SAS SFF 2U24"),
    "HPE-HA-MSA2060-SAS-LFF": ("P_HPE_HA_MSA2060_SAS_LFF", "STO-CTL-MOD-HYB-E", "STO-FRM-HYB-E", 2, HPE, "MSA 2060 SAS LFF 2U12"),
    "DELL-HA-UNITY380": ("P_DELL_HA_UNITY380", "STO-CTL-MOD-HYB-M", "STO-FRM-HYB-M", 2, DELL, "Unity 380 2U25 DPE"),
    "DELL-HA-UNITY480": ("P_DELL_HA_UNITY480", "STO-CTL-MOD-HYB-M", "STO-FRM-HYB-M", 2, DELL, "Unity 480 2U25 DPE"),
    "DELL-HA-UNITY680": ("P_DELL_HA_UNITY680", "STO-CTL-MOD-HYB-H", "STO-FRM-HYB-H", 2, DELL, "Unity 680 2U25 DPE"),
    "DELL-HA-UNITY880": ("P_DELL_HA_UNITY880", "STO-CTL-MOD-HYB-H", "STO-FRM-HYB-H", 2, DELL, "Unity 880 2U25 DPE"),
    "DELL-HA-UNITY880F": ("P_DELL_HA_UNITY880F", "STO-CTL-MOD-AFA-H", "STO-FRM-AFA-H", 2, DELL, "Unity 880F 2U25 全闪 DPE"),
    "DELL-CTL-ME5-10G-PAIR": ("P_DELL_CTL_ME5_10G_PAIR", "STO-CTL-MOD-HYB-E-S3", None, 2, DELL, "ME5 10Gb iSCSI 控制器对"),
}

HA_HEAD_PNS = (
    "NTAP-FRM-AFF-3U-HEAD", "NTAP-FRM-AFF-2U-HEAD", "NTAP-FRM-AFF-4U-HEAD",
    "NTAP-HA-FAS8040", "NTAP-HA-FAS8200", "NTAP-HA-FAS8300", "NTAP-HA-FAS8700",
)

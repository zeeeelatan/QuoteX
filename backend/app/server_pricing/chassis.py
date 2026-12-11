"""机箱家族与刀片 / 节点兼容关系（D-063，2026-11-20）。

同一家族的机箱与刀片 / 节点互相兼容：刀片报价需另配家族内的机箱（机箱单独计价），机箱可插家族内的刀片。
规则按厂商 + 型号（去空格、横线后大写）匹配；机箱只在 CHASSIS_CLASSES 类别中匹配，并按家族类型区分刀片机箱与
多节点机箱，刀片 / 节点在其余类别中匹配。依据为厂商产品体系，型号级的细分限制写在 MEMBER_NOTES，
完整兼容以厂商兼容表为准。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

BLADE_CHASSIS = "刀片机箱"
MULTINODE_CHASSIS = "多节点机箱"
CHASSIS_CLASSES = {BLADE_CHASSIS, MULTINODE_CHASSIS}
BASIS = "厂商产品体系（按型号命名与产品线归纳，未逐条取证，以厂商兼容表为准）"

HP, CISCO, DELL, HW, XF, ZTE = "惠普", "思科", "戴尔", "华为", "超聚变", "中兴"
IBM, LNV, FJ, INSPUR, SM, SUN, HIT, H3C, SUGON, NC = (
    "国际商业机器", "联想", "富士通", "浪潮", "超微", "甲骨文", "日立", "新华三", "曙光", "宁畅")


@dataclass
class Family:
    name: str
    chassis_type: str
    makers: Tuple[str, ...]
    chassis: Optional[str] = None            # 机箱型号正则
    members: Optional[str] = None            # 刀片 / 节点型号正则
    note: str = ""
    member_notes: List[Tuple[str, str]] = field(default_factory=list)
    member_excludes: List[Tuple[str, str]] = field(default_factory=list)   # （刀片 / 节点正则，不可用机箱正则）


FAMILIES: List[Family] = [
    Family("HPE BladeSystem c-Class", BLADE_CHASSIS, (HP,), r"C[37]000",
           r"^(PROLIANTBL)?(BL(4\d\dC|6\d\dC|68[05]C?|86\dC|87\dC|89\dC?)|WS460C)",
           "c7000（10U 16 个半高槽位）与 c3000（6U 8 个半高槽位）；全高刀片占 2 个半高槽位",
           [(r"BL89\d", "四宽全高刀片（占 4 个全高槽位），仅 c7000"),
            (r"BL87\d", "双宽全高刀片（占 2 个全高槽位）")],
           [(r"BL89\d", r"C3000")]),
    Family("HPE BladeSystem p-Class", BLADE_CHASSIS, (HP,), None, r"^BL\d+P$",
           "p-Class 机箱（BL p-Class Enclosure）库内未收录"),
    Family("HPE Superdome X", BLADE_CHASSIS, (HP,), None, r"BL920S",
           "BL920s 只用于 Superdome X 机箱（整机系统），库内未收录机箱"),
    Family("HPE Synergy", BLADE_CHASSIS, (HP,), r"^SYNERGY12000", r"^SYNERGY(SY)?(480|660)GEN",
           "Synergy 12000 机框（10U 12 个半高槽位）；SY660 为全高刀片"),
    Family("HPE Apollo 2000", MULTINODE_CHASSIS, (HP,), r"^APOLLO(2000SYSTEM|R2600)", r"XL(170R|190R|220N)",
           "Apollo 2000 系统（r2200 / r2600 机箱，2U 4 节点）",
           [(r"XL220N", "Gen10 Plus 节点，需 Apollo 2000 Gen10 Plus（r2600 Gen10 Plus）机箱")]),
    Family("HPE ProLiant e2000", MULTINODE_CHASSIS, (HP,), r"^DL2000$|^E2000", r"^DL170E",
           "DL2000：e2000 G6 机箱（2U，最多 4 个 DL170e G6 节点）。DL2000 这条按满配整箱计价"),
    Family("Cisco UCS 5100", BLADE_CHASSIS, (CISCO,), r"UCS5108|UCSSPMINI", r"^UCS(UCS)?B\d{3}M\d",
           "UCS 5108（6U 8 个半高槽位）；UCS Mini（UCS-SP-MINI）为 5108 机箱集成 6324 互联",
           [(r"M[12]$", "M1 / M2 刀片，UCS Mini 不支持")],
           [(r"M[12]$", r"UCSSPMINI")]),
    Family("Dell PowerEdge M1000e", BLADE_CHASSIS, (DELL,), r"M1000E", r"^POWEREDGEM\d{3}",
           "M1000e（10U 16 个半高槽位）"),
    Family("Dell PowerEdge MX7000", BLADE_CHASSIS, (DELL,), r"MX7000", r"^POWEREDGEMX\d{3}C",
           "MX7000 机框（7U，正面 8 个单宽槽位）；双宽四路 sled 占 2 槽"),
    Family("Dell PowerEdge FX2", MULTINODE_CHASSIS, (DELL,), r"^FX2S?$", r"^POWEREDGEFC\d{3}",
           "FX2 / FX2s（2U，4 个半宽或 2 个全宽槽位）；FC830 为全宽"),
    Family("Dell PowerEdge C6300", MULTINODE_CHASSIS, (DELL,), r"^POWEREDGEC6300$", r"^POWEREDGEC6320P?$",
           "C6300（2U 4 节点）"),
    Family("Dell PowerEdge C6400", MULTINODE_CHASSIS, (DELL,), r"^POWEREDGEC6400$", r"^POWEREDGEC6(420|520|525)$",
           "C6400（2U 4 节点）"),
    Family("华为 E6000", BLADE_CHASSIS, (HW,), r"^E6000", r"^BH6\d\d", "E6000（8U 10 个槽位）"),
    Family("华为 / 超聚变 E9000", BLADE_CHASSIS, (HW, XF), r"E9000", r"^CH[12]\d\d",
           "E9000（12U 16 个半宽槽位）；CH2xx 为全宽"),
    Family("中兴 E9000", BLADE_CHASSIS, (ZTE,), r"E9000", None, "库内未收录中兴刀片"),
    Family("华为 / 超聚变 X6000", MULTINODE_CHASSIS, (HW, XF), r"^X6000", r"^XH3[12]\d",
           "X6000（2U 4 节点）；节点与机箱需同代：V1 / V2 节点配 X6000 / X6000 V2，V3 配 X6000 V3，"
           "V5 及以后配同代 X6000（库内未收录 V5 及以后机箱）"),
    Family("华为 X6800", MULTINODE_CHASSIS, (HW, XF), r"^X6800", r"^XH6\d\d", "X6800（4U 8 节点）；库内未收录 XH6xx 节点"),
    Family("IBM / 联想 BladeCenter", BLADE_CHASSIS, (IBM, LNV), r"^BLADECENTER(E|H|HT|S|T)$",
           r"^(BLADECENTER)?(HS\d\d|HX5|LS\d\d|HC10|JS\d\d|PS70\d|QS2\d)",
           "BladeCenter E / H（14 槽）、S（6 槽）、T / HT（电信机箱）；E 机箱供电散热有限，HS22V、HS23、HX5、PS70x、"
           "QS22 等较新刀片通常需 H / S 机箱"),
    Family("IBM / 联想 Flex System", BLADE_CHASSIS, (IBM, LNV), r"^(ENTERPRISE|CARRIERGRADE)CHASSIS$",
           r"^FLEXSYSTEM|^P(24L|260|270|460)$|^THINKSYSTEMSN(550|850)$",
           "Flex System Enterprise Chassis（10U 14 个半宽槽位）；x440 / x480 / x880 / p460 / SN850 为全宽",
           [(r"X222", "双节点半宽刀片（2 个双路节点，占 1 个半宽槽位）")]),
    Family("联想 NeXtScale n1200", MULTINODE_CHASSIS, (LNV, IBM), r"N1200", r"NEXTSCALENX360",
           "n1200（6U 12 节点）"),
    Family("联想 ThinkSystem D2", MULTINODE_CHASSIS, (LNV,), r"^D2ENCLOSURE", r"^THINKSYSTEMSD530$",
           "D2 机箱（2U 4 节点）；SD530 V3 需 D3 V2 机箱，库内未收录"),
    Family("联想 ThinkServer n400", MULTINODE_CHASSIS, (LNV,), r"^N400$", r"THINKSERVERSD350", "n400（2U 4 节点）"),
    Family("联想 ThinkSystem DW612S", MULTINODE_CHASSIS, (LNV,), r"DW612S", r"^THINKSYSTEMSD6(50|65)",
           "DW612S 水冷机箱（6U 12 个托盘）",
           [(r"^THINKSYSTEMSD650$", "一代 SD650 配 DW612 机箱（非 S），库内未收录")]),
    Family("富士通 BX900", BLADE_CHASSIS, (FJ,), r"BX900", r"BX9\d\dS", "库内未收录 BX9xx 刀片"),
    Family("富士通 CX400", MULTINODE_CHASSIS, (FJ,), r"^CX400", r"CX25\d0|CX2570",
           "CX400（2U 4 节点）", [(r"M5$", "M5 节点需 CX400 M4 机箱")]),
    Family("浪潮 I9000", BLADE_CHASSIS, (INSPUR,), r"^I9000", r"^I9000\d路|^NX\d{4}M\d",
           "I9000（12U，16 个半宽槽位，支持 2 / 4 / 8 路刀片）；NX 系列刀片与 I8000 / I9000 的对应以浪潮兼容表为准"),
    Family("浪潮 I8000", BLADE_CHASSIS, (INSPUR,), r"^I80[02]0$", None, "库内未收录 I8000 刀片"),
    Family("浪潮 I5000", BLADE_CHASSIS, (INSPUR,), r"^I5000$", None, "库内未收录 I5000 刀片"),
    Family("浪潮 NF600", BLADE_CHASSIS, (INSPUR,), r"^NF600$", None, "库内未收录 NF600 刀片"),
    Family("浪潮 i48", MULTINODE_CHASSIS, (INSPUR,), r"^I48$", r"^NS548(8|4|2)M5$",
           "i48（4U）。满配互斥：8 个 NS5488M5，或 4 个 NS5484M5，或 2 个 NS5482M5；可混插。NS5482JD 是存储扩展仓，不是计算节点"),
    Family("超微 SuperBlade 4U（SBE-414）", BLADE_CHASSIS, (SM,), r"SBE414", r"SBA41\d\d|SBI4\d\dP",
           "SBE-414（4U 14 个刀片槽位）"),
    Family("超微 SuperBlade 6U（SBE-610 / 614）", BLADE_CHASSIS, (SM,), r"SBE61[04]", r"SBI6\d\dP",
           "SBE-610 / 614（6U 10 / 14 个刀片槽位）"),
    Family("超微 SuperBlade 8U（SBE-820）", BLADE_CHASSIS, (SM,), r"SBE820", r"SBI8\d\d", "库内未收录 8U 刀片"),
    Family("Sun Blade 6000", BLADE_CHASSIS, (SUN,), r"^(SUN)?BLADE60(00|48)$", r"^BLADE(X\d2B|T6\d{3})$",
           "Sun Blade 6000（10U 10 个槽位）；6048 为机柜式机箱，兼容 6000 系列刀片模块"),
    Family("Sun Blade 8000", BLADE_CHASSIS, (SUN,), r"^BLADE8000$", None, "库内未收录 8000 系列刀片"),
    Family("Sun Fire B1600", BLADE_CHASSIS, (SUN,), r"FIREB1600", None, "库内未收录 B1600 刀片"),
    Family("日立 Compute Blade 500", BLADE_CHASSIS, (HIT,), r"^CB500", r"^(CB)?520[AH]A1$", "CB500（6U 8 个槽位）"),
    Family("日立 Compute Blade 2000", BLADE_CHASSIS, (HIT,), r"^CB2000", None, "库内未收录 CB2000 刀片"),
    Family("日立 Compute Blade 320", BLADE_CHASSIS, (HIT,), r"^CB320", None, "库内未收录 CB320 刀片"),
    Family("新华三 B16000", BLADE_CHASSIS, (H3C,), r"^B16000", None, "库内未收录 B5700 等刀片"),
    Family("新华三 B10000", BLADE_CHASSIS, (H3C,), r"^B10000", None, "库内未收录刀片"),
    Family("新华三 UIS 8000 / 9000", BLADE_CHASSIS, (H3C,), r"UIS[89]000", None, "库内未收录刀片"),
    Family("曙光 TC 刀片", BLADE_CHASSIS, (SUGON,), r"^TC(3600|4600|4600E|5600I|6600)", None, "库内未收录曙光刀片"),
    Family("曙光 TC4600E / T 多节点", MULTINODE_CHASSIS, (SUGON,), r"^TC4600(E|T)", None, "库内未收录节点"),
    Family("宁畅 B5000", MULTINODE_CHASSIS, (NC,), r"^B5000", None, "库内未收录节点"),
]


def norm(s: Optional[str]) -> str:
    return re.sub(r"[\s\-_]+", "", (s or "").upper())


def _maker_ok(f: Family, manufacturer: Optional[str]) -> bool:
    return any(m in (manufacturer or "") for m in f.makers)


def classify(manufacturer: Optional[str], model: Optional[str], machine_class: Optional[str]
             ) -> Tuple[Optional[Family], Optional[str]]:
    """返回（家族，型号限制说明）；不属于任何家族时返回（None, None）。"""
    key = norm(model)
    is_chassis = (machine_class or "").strip() in CHASSIS_CLASSES
    for f in FAMILIES:
        if not _maker_ok(f, manufacturer):
            continue
        if is_chassis:
            if f.chassis and f.chassis_type == machine_class.strip() and re.search(f.chassis, key):
                return f, None
        elif f.members and re.search(f.members, key):
            notes = [n for pat, n in f.member_notes if re.search(pat, key)]
            return f, "；".join(notes) or None
    return None, None


FAMILY_BY_NAME = {f.name: f for f in FAMILIES}


@dataclass(frozen=True)
class FullBox:
    """型号本身按整箱报价：参考价 = 空机箱 + 节点数 × 节点满配价。节点数用设备的 node_slots。"""
    makers: Tuple[str, ...]
    chassis_model: str
    node_model: str
    node_class: str
    node_template: str
    node_generation: str
    node_sockets: float
    node_memory_slots: float
    node_drives: Optional[float] = None


# 只列库里用整机型号报价的机箱。其余机箱参考价仍不含节点（D-064）。
FULL_BOXES: Tuple[FullBox, ...] = (
    FullBox((HP,), r"^DL2000$", "DL170e G6", "高密", "T-ND-2S-D3", "NHM", 2, 16, None),
)


def full_box_spec(manufacturer: Optional[str], model: Optional[str], machine_class: Optional[str]
                  ) -> Optional[FullBox]:
    if (machine_class or "").strip() not in CHASSIS_CLASSES:
        return None
    key = norm(model)
    for spec in FULL_BOXES:
        if any(m in (manufacturer or "") for m in spec.makers) and re.search(spec.chassis_model, key):
            return spec
    return None

# 互联模块位数（机箱型号正则 → 位数），按厂商规格书；未列出的家族不校验位数，待采集包 7「最大数量」补
MODULE_BAYS: Dict[str, List[Tuple[str, int]]] = {
    "HPE BladeSystem c-Class": [(r"C7000", 8), (r"C3000", 4)],
    "HPE Synergy": [(r"", 6)],
    "Cisco UCS 5100": [(r"", 2)],
    "Dell PowerEdge M1000e": [(r"", 6)],
    "IBM / 联想 Flex System": [(r"", 4)],
    "IBM / 联想 BladeCenter": [(r"BLADECENTERHT", 8), (r"BLADECENTERH", 10), (r"", 4)],
    "华为 / 超聚变 E9000": [(r"", 4)],
    "华为 E6000": [(r"", 4)],
    "富士通 BX900": [(r"", 8)],
}
# 机箱外的必配件：多机箱共享，整框价不计入，单列「另需」（D-064 ⑤）
EXTERNAL_PARTS: Dict[str, List[Tuple[str, str]]] = {
    "Cisco UCS 5100": [(r"UCS5108", "Fabric Interconnect 一对（如 UCS 6248UP / 6332 / 6454，机箱外，可连多个机箱）；"
                                    "UCS Mini 已集成 6324，不需要")],
    "HPE Synergy": [(r"", "Synergy Composer（按管理域配，一般 2 台冗余，可管多个机框）")],
}


def module_bays(family: Optional[str], chassis_model: Optional[str]) -> Optional[int]:
    key = norm(chassis_model)
    for pat, n in MODULE_BAYS.get(family or "", []):
        if re.search(pat, key):
            return n
    return None


def external_parts(family: Optional[str], chassis_model: Optional[str]) -> List[str]:
    key = norm(chassis_model)
    return [text for pat, text in EXTERNAL_PARTS.get(family or "", []) if re.search(pat, key)]


def slot_width(chassis_note: Optional[str], template_id: Optional[str] = None) -> int:
    """刀片占用的半高槽位数（1 个全高槽位 = 2 个半高槽位）：说明里写「占 N 个全高槽位」按 2N、「占 N 个半高 / 半宽槽位」按 N，
    全高或四路刀片按 2，其余 1。"""
    note = chassis_note or ""
    m = re.search(r"占\s*(\d+)\s*个全高槽位", note)
    if m:
        return 2 * int(m.group(1))
    m = re.search(r"占\s*(\d+)\s*个半[高宽]槽位", note)
    if m:
        return int(m.group(1))
    if "全高" in note or re.search(r"-4S-", template_id or ""):
        return 2
    return 1


def compatible(family: Optional[str], member_model: Optional[str], chassis_model: Optional[str]) -> bool:
    """同一家族内，刀片 / 节点能否装入该机箱（按家族的排除规则）。"""
    f = FAMILY_BY_NAME.get(family or "")
    if f is None:
        return True
    m, c = norm(member_model), norm(chassis_model)
    return not any(re.search(mp, m) and re.search(cp, c) for mp, cp in f.member_excludes)

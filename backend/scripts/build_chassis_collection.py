"""采集包 7：刀箱部件与整框价格（2026-11-20，D-064 刀片整框计价的校准数据）。

刀片机箱不是按「一个型号一个价」卖的，报价单上是机箱本体 + 电源 + 风扇 + 管理模块 + 互联模块分项，
所以按机箱家族、按部件角色采价（采集包 5 按设备采空箱价，口径不一，几乎采不到）：
- 刀片家族：机箱本体、电源、风扇、管理模块、以太网交换模块、直通模块、FC 模块各一行，
  思科 UCS / HPE Synergy 另有机箱外的必配件一行，另加整框样本一行（带完整配置的中标 / 合同 / 配置器总价，用于验证公式）；
- 多节点家族：整箱价（机箱一般已含电源、风扇）、可选互联模块（FX2、X6800、B5000 等）、整框样本。
范围：库内有机箱的家族。P1：成员含可扩展处理器以后代际或仍在售的家族；P3：库内只有老机箱、没有成员的停产家族；其余 P2。

输出 pilot/采集任务_20261118/7_刀箱部件与整框价格采集.xlsx 与同名采集标准，并在采集任务总览追加任务说明。
    venv/bin/python scripts/build_chassis_collection.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_collection_packs as bcp  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.chassis import BLADE_CHASSIS, CHASSIS_CLASSES, FAMILIES  # noqa: E402
from build_collection_packs import (COMMON_DELIVERY, COMMON_EVIDENCE, COMMON_FORMAT, COMMON_LEVELS,  # noqa: E402
                                    COMMON_NOTFOUND, CURRENCY, DEFAULT_OUT, LEVELS, PROMPT, STATUSES, TAX, Pack,
                                    write_pack)

TODAY = "2026-11-20"
FILE = "7_刀箱部件与整框价格采集.xlsx"
TITLE = "刀箱部件与整框价格"
PRICE_TYPES = ["官方目录价", "官方配置器价", "渠道新品价", "成交价", "二手翻新价"]
YES_NO = ["是", "否", "不明"]
MODERN_GENS = {"SKL", "CL", "ICX", "SPR", "EMR", "GNR", "AMD", "AMD9"}
IN_SALE = {"新华三 B16000", "宁畅 B5000", "超微 SuperBlade 8U（SBE-820）", "新华三 UIS 8000 / 9000"}
OLD = {"Sun Blade 8000", "Sun Fire B1600", "日立 Compute Blade 2000", "日立 Compute Blade 320", "浪潮 I5000",
       "浪潮 NF600", "浪潮 I8000", "富士通 BX900", "新华三 B10000", "中兴 E9000", "浪潮 i48", "曙光 TC 刀片"}

BLADE_ROLES = ["机箱本体", "电源", "风扇", "管理模块", "以太网交换模块", "直通模块", "FC 模块"]
NODE_ROLES = ["整箱（含电源风扇）", "可选互联模块"]
SAMPLE = "整框样本"
EXTERNAL = "外部必配件"
NODE_MODULE_FAMILIES = {"Dell PowerEdge FX2", "华为 X6800", "宁畅 B5000", "华为 / 超聚变 X6000"}

# 参考部件只帮采集员定检索词，不是结论
HINTS = {
    "HPE BladeSystem c-Class": {
        "机箱本体": "c7000 / c3000 Enclosure（如 681844-B21、507019-B21；看 QuickSpecs 写的随箱件）",
        "电源": "c7000 2650W / 2400W 热插拔电源（最多 6）；c3000 1200W（最多 6）",
        "风扇": "Active Cool 200（c7000 最多 10）；Active Cool 100（c3000 最多 6）",
        "管理模块": "Onboard Administrator（OA，最多 2）",
        "以太网交换模块": "Virtual Connect FlexFabric-20/40 F8、HPE 6125XLG / 6127XLG",
        "直通模块": "10Gb Ethernet Pass-Thru Module",
        "FC 模块": "Brocade 16Gb SAN Switch、Virtual Connect 8Gb FC",
    },
    "HPE Synergy": {
        "机箱本体": "Synergy 12000 Frame（看随附风扇、Frame Link Module 数量）",
        "电源": "Synergy 2650W 电源（最多 6）",
        "风扇": "Synergy Fan Module（最多 10）",
        "管理模块": "Synergy Frame Link Module（每机框 2）",
        "以太网交换模块": "Virtual Connect SE 40Gb / 100Gb F8 Module、20/50Gb Interconnect Link Module",
        "直通模块": "Synergy 10/25Gb Pass-Thru Module",
        "FC 模块": "Brocade 32Gb FC Switch Module、VC SE 32Gb FC",
        EXTERNAL: "Synergy Composer / Composer2（按管理域配，一般 2 台冗余，可管多个机框）",
    },
    "Cisco UCS 5100": {
        "机箱本体": "UCSB-5108-AC2 / UCSB-5108-DC2（基础 SKU 0 PSU / 8 风扇 / 0 FEX）",
        "电源": "UCSB-PSU-2500ACDV（最多 4）",
        "风扇": "随箱 8 个（确认是否含在本体）",
        "管理模块": "无独立箱管（UCS Manager 运行在 Fabric Interconnect 上），确认后填「无」",
        "以太网交换模块": "IOM / FEX：UCS-IOM-2208XP、UCS-IOM-2304（最多 2）；UCS Mini 为 UCS-FI-M-6324",
        "直通模块": "无",
        "FC 模块": "无（经 Fabric Interconnect）",
        EXTERNAL: "Fabric Interconnect 一对：UCS-FI-6248UP / 6332 / 6454（机箱外，可连多个机箱）",
    },
    "Dell PowerEdge M1000e": {
        "机箱本体": "PowerEdge M1000e Enclosure",
        "电源": "2700W / 3000W 热插拔电源（最多 6）",
        "风扇": "M1000e 风扇模块（9 个）",
        "管理模块": "Chassis Management Controller（CMC，最多 2）；iKVM 可选",
        "以太网交换模块": "Force10 MXL 10/40GbE、PowerEdge M I/O Aggregator、PowerConnect M8024-k",
        "直通模块": "10Gb Pass-Through-k",
        "FC 模块": "Brocade M5424 / M6505",
    },
    "IBM / 联想 Flex System": {
        "机箱本体": "Flex System Enterprise Chassis 8721（看随附电源、风扇、CMM 数量）",
        "电源": "2500W 电源（最多 6）",
        "风扇": "80mm 风扇模块（最多 8）",
        "管理模块": "Chassis Management Module（CMM / CMM2，最多 2）",
        "以太网交换模块": "EN4093R、SI4093、CN4093",
        "直通模块": "EN4091 10Gb Ethernet Pass-thru",
        "FC 模块": "FC5022 16Gb SAN Switch",
    },
    "IBM / 联想 BladeCenter": {
        "机箱本体": "BladeCenter H 8852 / E 8677 / S 8886 / HT 8740",
        "电源": "BladeCenter H 2900W 电源（最多 4）",
        "风扇": "鼓风机 Blower（2 个）",
        "管理模块": "Advanced Management Module（AMM，最多 2）",
        "以太网交换模块": "BNT Virtual Fabric 10Gb、Cisco Catalyst 3012",
        "直通模块": "Intelligent Copper Pass-Thru Module",
        "FC 模块": "Brocade / QLogic 20-port 8Gb SAN Switch",
    },
    "华为 / 超聚变 E9000": {
        "机箱本体": "E9000 机箱（看随附电源、风扇、MM910 数量）",
        "电源": "3000W 电源（最多 6）",
        "风扇": "风扇模块（14 个）",
        "管理模块": "MM910 管理模块（最多 2）",
        "以太网交换模块": "CX310、CX320、CX710 等交换模块",
        "直通模块": "CX116、CX317 直通模块",
        "FC 模块": "CX911 / CX912 等含 FC 的交换模块",
    },
    "华为 E6000": {
        "管理模块": "E6000 机箱管理模块（最多 2）",
        "以太网交换模块": "NX110、NX112、NX120、NX910",
    },
    "超微 SuperBlade 4U（SBE-414）": {
        "管理模块": "SBM-CMM-xxx 机箱管理模块",
        "以太网交换模块": "SBM-25G-100、SBM-XEM-X10SM",
        "电源": "PWS 系列电源（风扇多集成在电源里）",
    },
    "超微 SuperBlade 6U（SBE-610 / 614）": {
        "管理模块": "SBM-CMM-xxx 机箱管理模块",
        "以太网交换模块": "SBM-GEM-X2C+、SBM-XEM-X10SM",
        "电源": "PWS 系列电源（风扇多集成在电源里）",
    },
    "超微 SuperBlade 8U（SBE-820）": {
        "管理模块": "SBM-CMM-xxx 机箱管理模块",
        "以太网交换模块": "SBM-25G-100、SBM-XEM-X10SM",
        "电源": "PWS 系列电源（风扇多集成在电源里）",
    },
    "富士通 BX900": {
        "管理模块": "BX900 MMB S1 管理刀片（最多 2）",
        "以太网交换模块": "Connection Blade：LAN 交换（如 SB11 / SB52）",
        "直通模块": "Connection Blade：LAN Pass-Thru",
        "FC 模块": "Connection Blade：FC 交换 / 直通",
    },
    "Sun Blade 6000": {
        "管理模块": "Chassis Monitoring Module（CMM）",
        "以太网交换模块": "Network Express Module（NEM）、Ethernet Switch NEM",
    },
}
GENERIC = {
    "机箱本体": "家族里库内机箱型号的基础 SKU（写清随附的电源、风扇、管理模块数量）",
    "电源": "该机箱专用热插拔电源",
    "风扇": "该机箱风扇模块（集成在电源或本体里的填「含在机箱本体」）",
    "管理模块": "机箱管理模块（CMC / CMM / MM / OA 等厂商叫法）",
    "以太网交换模块": "机箱后部以太网交换模块",
    "直通模块": "以太网直通模块",
    "FC 模块": "FC 交换或直通模块",
    "整箱（含电源风扇）": "多节点机箱整箱（不含节点、硬盘），写清随附电源、风扇",
    "可选互联模块": "机箱可选的交换 / IO 聚合 / IB 模块（没有这类模块的填「无」）",
    SAMPLE: "带完整配置清单的整框价：机箱 + 刀片 / 节点（型号与配置）+ 电源 / 风扇 / 管理 / 互联模块 + 总价",
}


def priority(name: str, gens: set) -> str:
    if name in IN_SALE or gens & MODERN_GENS:
        return "P1"
    return "P3" if name in OLD else "P2"


def main() -> None:
    db = SessionLocal()
    try:
        ctx = build_context(db)
        by_family = defaultdict(lambda: {"ch": [], "mem": []})
        for d in db.query(ServerDevice).filter(ServerDevice.chassis_family.isnot(None)).order_by(ServerDevice.model):
            by_family[d.chassis_family]["ch" if d.machine_class in CHASSIS_CLASSES else "mem"].append(d)
        rows = []
        for f in FAMILIES:
            g = by_family.get(f.name)
            if not g or not g["ch"]:
                continue
            gens = {d.generation for d in g["mem"] if d.generation}
            pri = priority(f.name, gens)
            chassis = "、".join(dict.fromkeys(str(d.model).replace("\n", " ") for d in g["ch"]))
            slots = "、".join(str(s) for s in sorted({int(d.node_slots) for d in g["ch"] if d.node_slots})) or None
            res = ctx.compute_device(g["ch"][0], with_lines=False)
            model_price = res.get("reference_price")
            blade = f.chassis_type == BLADE_CHASSIS
            roles = list(BLADE_ROLES) if blade else ["整箱（含电源风扇）"]
            if not blade and f.name in NODE_MODULE_FAMILIES:
                roles.append("可选互联模块")
            if EXTERNAL in HINTS.get(f.name, {}):
                roles.append(EXTERNAL)
            roles.append(SAMPLE)
            for role in roles:
                hint = HINTS.get(f.name, {}).get(role) or GENERIC.get(role)
                role_pri = "P2" if pri == "P1" and role in ("FC 模块", "直通模块") else pri
                rows.append([None, role_pri, f.name, f.chassis_type, chassis, len(g["mem"]), slots, role, hint,
                             model_price if role in ("机箱本体", "整箱（含电源风扇）") else None, "未开始"])
    finally:
        db.close()
    for i, r in enumerate(rows, start=1):
        r[0] = f"K{i:03d}"

    headers = [
        ("编号", 7, False), ("优先级", 6, False), ("机箱家族", 22, False), ("机箱类型", 9, False),
        ("库内机箱型号", 28, False), ("库内刀片 / 节点（台）", 9, False), ("槽位数", 7, False), ("部件角色", 12, False),
        ("参考部件（仅供检索，需核实）", 40, False), ("模型现价", 10, False),
        ("采集状态", 9, True), ("平台是否在售", 8, True), ("部件型号 / PN（原文）", 26, True), ("部件描述（原文）", 34, True),
        ("是否含在机箱本体", 9, True), ("基础型号随附数量", 9, True), ("最大数量", 7, True), ("规格（功率 / 速率 / 端口）", 22, True),
        ("价格对应配置", 40, True), ("价格", 11, True), ("价格类型", 11, True), ("样本数", 6, True), ("最低价", 10, True),
        ("最高价", 10, True), ("是否含税", 8, True), ("原币种", 7, True), ("原币价格", 11, True), ("价格日期", 11, True),
        ("来源等级", 6, True), ("来源链接", 34, True), ("第二来源链接", 30, True), ("第三来源链接", 30, True),
        ("证据文件", 20, True), ("备注", 30, True), ("采集人", 8, True), ("采集日期", 11, True),
    ]
    sections = [
        ("1 目的",
         "刀片整框要按「整框价 = 标配空机箱 + 刀片 / 节点数 × 单节点价 + 互联模块」计价（D-064）。刀片机箱是模块化的：机箱本体"
         "（含中背板和槽位）、电源、风扇、管理模块、互联模块（以太网交换 / 直通 / FC）在报价单上分项出现，价格差距很大。"
         "现在的机箱价只是按库内原价推算的三个档位（可信等级 D），要按家族逐个部件采价，用来建每个家族的标配空机箱和互联模块部件。\n"
         "多节点机箱（2U 4 节点这类）接近一体化，机箱一般已含电源、风扇和硬盘背板，只采整箱价；少数有可选互联模块的另采一行。\n"
         "每个家族另找整框样本（带完整配置清单的总价），只用来验证公式，不直接当参数。"),
        ("2 采集单位",
         "一行 = 一个机箱家族的一种部件角色。同一家族有多个机箱型号（如 c7000 与 c3000、SBE-610 与 SBE-614）或同一角色有多种部件"
         "（如交换模块有 10Gb 和 25Gb 两种）时，先填最常用的一种，其他的在表格末尾追加行，编号、家族、部件角色照抄，"
         "在「部件型号 / PN（原文）」写清。「参考部件」列是检索提示，不一定对，以来源为准。"),
        ("3 价格口径",
         "• 单价：每行填一个部件的单价（电源填 1 个电源的价，不填 6 个合计）；数量写在「基础型号随附数量」「最大数量」；\n"
         "• 机箱本体：机箱基础 SKU 的价格，「价格对应配置」写清随附了什么（几个电源、几个风扇、几个管理模块、是否含导轨）；"
         "电源、风扇、管理模块已含在本体里的，对应行「是否含在机箱本体」填「是」、价格留空、填随附数量；\n"
         "• 在售平台：优先官方目录价、官方配置器价、政府采购中标价；停产平台：二手 / 翻新价，至少 3 条独立报价取中位，"
         "「样本数」「最低价」「最高价」与三条链接照填，只有 1~2 条填「部分找到」；\n"
         "• 只找到「机箱 + 电源 + 风扇 + 管理模块」打包价时，填在机箱本体行，「价格对应配置」列清楚，其他行填随附数量、价格留空；\n"
         "• 整框样本：「价格对应配置」必须列全机箱、每种刀片 / 节点的型号与数量（处理器、内存、硬盘）、电源、风扇、管理模块、"
         "互联模块的型号与数量，「价格」填整框总价；含服务、软件许可的写明金额或比例；\n"
         "• 外币照填原币种和原币价格，「价格」列可留空由系统换算；含税与否照实填。"),
        ("4 推荐渠道",
         "官方：HPE QuickSpecs 与 HPE 配置器、Dell 官网配置页、Cisco Global Price List（GPL）与 Cisco Commerce、Lenovo DCSC / "
         "Product Guide（含 PN）、华为 / 超聚变 / 新华三 / 浪潮官网规格书；渠道：CDW、SHI、Insight、Connection（美国渠道带 PN 价）、"
         "京东企业购；中标：中国政府采购网、各省公共资源交易平台（搜「刀片机箱」「刀片服务器」「交换模块」与型号）；"
         "二手 / 翻新：eBay、ServerMonkey、闲鱼、淘宝企业店（搜部件 PN）。"),
        ("5 优先级",
         "P1：成员含可扩展处理器（Skylake）以后代际或平台仍在售的家族，其中直通、FC 模块为 P2；"
         "P3：库内只有老机箱、没有可插成员的停产家族；其余 P2。"),
        COMMON_LEVELS, COMMON_EVIDENCE, COMMON_NOTFOUND, COMMON_FORMAT, COMMON_DELIVERY,
    ]
    choices = {"采集状态": STATUSES, "平台是否在售": YES_NO, "是否含在机箱本体": YES_NO, "价格类型": PRICE_TYPES,
               "是否含税": TAX, "原币种": CURRENCY, "来源等级": LEVELS}
    hint_c7000 = HINTS["HPE BladeSystem c-Class"]
    examples = [
        ["K001", "示例", "HPE BladeSystem c-Class", "刀片机箱", "BLC7000、BLC3000…", 46, "8、16", "机箱本体",
         hint_c7000["机箱本体"], 50000, "已找到", "否", "681844-B21", "HPE BladeSystem c7000 Platinum Enclosure with 6 Power "
         "Supplies 10 Fans 2 OA", "", 1, 1, "10U，16 个半高槽位", "c7000 机箱，含 6×2650W 电源、10×Active Cool 200 风扇、"
         "2×OA，不含刀片与互联模块", 18500, "二手翻新价", 3, 15000, 23000, "含税", "CNY", 18500, "2026-11", "C",
         "https://…/item1", "https://…/item2", "https://…/item3", "K001_c7000_1.png", "3 条报价取中位", "智能体", TODAY],
        ["K002", "示例", "HPE BladeSystem c-Class", "刀片机箱", "BLC7000、BLC3000…", 46, "8、16", "电源",
         hint_c7000["电源"], None, "已找到", "否", "588603-B21", "HP 2400W High Efficiency Power Supply", "是", 6, 6, "2400W",
         "含在 681844-B21 机箱本体内", None, None, None, None, None, None, None, None, None, "A",
         "https://…/QuickSpecs.pdf", None, None, "K002_c7000_QuickSpecs_P8.pdf", "QuickSpecs P8：Platinum 型号随附 6 个电源",
         "智能体", TODAY],
        ["K005", "示例", "HPE BladeSystem c-Class", "刀片机箱", "BLC7000、BLC3000…", 46, "8、16", "以太网交换模块",
         hint_c7000["以太网交换模块"], None, "已找到", "否", "571956-B21", "HP Virtual Connect FlexFabric 10Gb/24-port Module",
         "否", 0, 8, "10Gb，24 端口", "单个模块", 3200, "二手翻新价", 4, 2500, 4100, "含税", "CNY", 3200, "2026-11", "C",
         "https://…/a", "https://…/b", "https://…/c", "K005_VC_FF.png", "4 条报价：2500 / 3000 / 3400 / 4100", "智能体", TODAY],
        ["K008", "示例", "HPE BladeSystem c-Class", "刀片机箱", "BLC7000、BLC3000…", 46, "8、16", SAMPLE, GENERIC[SAMPLE],
         None, "已找到", "否", None, None, None, None, None, None, "c7000×1（6 电源 / 10 风扇 / 2 OA）+ BL460c Gen9×16（各 2×E5-2650 "
         "v4 / 128GB / 2×300GB）+ VC FlexFabric-20/40 F8×2 + 3 年服务", 980000, "成交价", 1, None, None, "含税", "CNY", 980000,
         "2019-06-12", "B", "http://www.ccgp.gov.cn/…", None, None, "K008_中标公告.png", "中标公告，服务费未单列", "智能体", TODAY],
    ]
    notes = [
        ("编号", "K 开头；回填时按编号匹配，不能改；追加行照抄编号"),
        ("库内机箱型号 / 库内刀片 / 节点 / 槽位数", "设备库里属于这个家族的机箱型号、可插的刀片 / 节点台数与机箱槽位数，只读"),
        ("部件角色", "这一行要采的部件；整框样本行采整框总价"),
        ("参考部件（仅供检索，需核实）", "常见部件名称或 PN，帮助确定检索词，不一定准确，以来源为准"),
        ("模型现价", "机箱本体 / 整箱行为现行推算价（家族第一台机箱，三档推算，D 级），只读，用来对比"),
        ("平台是否在售", "该机箱平台现在是否仍在销售（以厂商官网或停产公告为准）"),
        ("是否含在机箱本体", "电源、风扇、管理模块是否随机箱基础 SKU 提供；「是」时价格留空，只填随附数量"),
        ("基础型号随附数量 / 最大数量", "机箱基础 SKU 随附的数量、机箱最多能装的数量；互联模块填 0 和模块位数"),
        ("价格对应配置", "这个价格包含什么；整框样本必须列全"),
        ("价格", "人民币单价（整框样本为总价）；二手翻新填中位；外币可留空只填原币价格"),
        ("样本数 / 最低价 / 最高价", "二手翻新价的报价条数与范围；单一来源样本数填 1"),
    ]
    checklist = ["每个家族的机箱本体行写清了随附的电源、风扇、管理模块数量",
                 "电源 / 风扇 / 管理模块行填的是单价；含在本体里的价格留空、填了随附数量",
                 "停产平台的二手价至少 3 条，填了样本数、最低价、最高价和三条链接",
                 "整框样本列全了机箱、刀片（型号、数量、配置）和各类模块", "外币 / 不含税价格已注明"]
    families = len({r[2] for r in rows})
    note = (f"共 {len(rows)} 行（{families} 个家族）；P1 {sum(r[1] == 'P1' for r in rows)}、"
            f"P2 {sum(r[1] == 'P2' for r in rows)}、P3 {sum(r[1] == 'P3' for r in rows)}。")
    pack = Pack(FILE, TITLE, sections[0][1], sections, headers, rows, choices, examples, notes, checklist, note,
                wrap=("库内机箱型号", "参考部件（仅供检索，需核实）", "部件描述（原文）", "价格对应配置", "备注"),
                money=("模型现价", "价格", "最低价", "最高价", "原币价格"), allow_append=True)
    bcp.TODAY = TODAY
    out = DEFAULT_OUT
    write_pack(pack, out)
    overview = out / "采集任务总览.md"
    text = overview.read_text(encoding="utf-8")
    if FILE not in text:
        lines = text.split("\n")
        last = max(i for i, l in enumerate(lines) if l.startswith("| `"))
        lines.insert(last + 1, f"| `{FILE}` | {TITLE} | {note} |")
        text = "\n".join(lines).rstrip() + "\n\n" + "\n".join([
            f"### {TITLE}", "", "```text",
            PROMPT.format(file=FILE, extra="",
                          append="；同一家族同一部件角色有多种型号时可以在表格末尾追加行，编号、家族、部件角色照抄"),
            "```", ""])
        overview.write_text(text, encoding="utf-8")
    print(f"{FILE}：{note} → {out}")


if __name__ == "__main__":
    main()

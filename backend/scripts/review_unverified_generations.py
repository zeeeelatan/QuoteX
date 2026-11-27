"""逐台人工核实「代际未核实」设备（2026-11-17）。

依据：规格库处理器 / 内存原文、厂商命名规则、公开产品资料。核实后 verify_status 记「人工核实」，
verify_generations.py 据此把代际依据记为「补采核实」；代际改动后的模板内存代由 verify_generations.py 统一对齐。

厂商命名规则：
- 宝德：型号后缀 P = Purley（至强可扩展 1/2 代），W = Whitley（3 代），G = Grantley（E5 v3/v4），E = Eagle Stream（4/5 代）；
- 新华三：G2 = 至强 E5/E7 v3/v4，G3 = 至强可扩展 1/2 代，G5 = 3 代，G6 = 4/5 代；
- 浪潮：NL / NP 无 M 后缀的老系列为 2008 年前平台（奔腾 III / 至强 MP / 5000 系列，DDR/DDR2）；M4 = E5 v3/v4，M5 = 至强可扩展 1/2 代，M6 = 3 代。
查不到依据的不改，留在 verify_generations.py 输出的未核实清单里请用户确认。

用法（在 backend 目录）：
    venv/bin/python scripts/review_unverified_generations.py          # 预览，不写库
    venv/bin/python scripts/review_unverified_generations.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingTemplate  # noqa: E402

TODAY = "2026-11-17"
STATUS = "人工核实"
OUT = "工控机"
FRAME = "机框/刀箱"
MINI = "小型机"

PL_P = "宝德命名：P 后缀为 Purley 平台（至强可扩展 1/2 代）"
H3C_G2 = "新华三命名：G2 为至强 E5/E7 v3/v4 平台"
NL_OLD = "浪潮 NL 系列为 2008 年前平台（奔腾 III / 至强 MP / 5000 系列）"
NP_OLD = "浪潮英信 NP 老系列（无 M 后缀）为 2008 年前平台"
SW = "型号含申威处理器型号"
XEOND = dict(template_id="T-EDGE")

# {id: (新代际 或 None=确认库内代际, 其他字段, 依据)}
REVIEW = {
    # —— 机型类别：不按服务器定价 ——
    228: (None, dict(machine_class=OUT), "Cyclades ACS16 为串口控制台服务器（PowerPC），不是服务器"),
    859: (None, dict(machine_class=OUT), "康海 NC632 为串口终端服务器（32 位 100MHz），不是服务器"),
    353: (None, dict(machine_class=OUT), "力登 Dominion KX II 为 KVM over IP 切换器，不是服务器"),
    354: (None, dict(machine_class=OUT), "力登 Dominion KX III 为 KVM over IP 切换器，不是服务器"),
    2350: (None, dict(machine_class=OUT), "银欣 RM600 为 6U 机架机箱（不含主板），不是服务器"),
    911: (None, dict(machine_class=FRAME), "Apollo r2600 为 XL170r/XL190r 节点机箱"),
    1504: (None, dict(machine_class=FRAME), "UIS8000 为刀片机箱（设备托架 / 互联托架）"),
    1666: (None, dict(machine_class=FRAME), "浪潮 I5000 为刀片机箱（规格为计算刀片数量、I/O 模块）"),
    1982: (None, dict(machine_class=FRAME), "Sun Blade 6048 为刀片机柜机箱"),
    **{i: (None, dict(machine_class=FRAME), "超微 SuperBlade 机箱（规格为可装刀片数量）")
       for i in (2157, 2158, 2159, 2160, 2161, 2162, 2163, 2164, 2201, 2202, 2203, 2204, 2205, 2206, 2207)},
    1985: (None, dict(machine_class=MINI), "Sun Blade T6320 为 UltraSPARC T2 刀片，按小型机（D-054）"),
    1986: (None, dict(machine_class=MINI), "Sun Blade T6340 为 UltraSPARC T2 Plus 刀片，按小型机（D-054）"),

    # —— 代际改正 ——
    241: ("SKL", {}, "规格：至强铜牌 3104（第一代可扩展）"),
    280: ("HYGON", {}, "HA 后缀为海光机型（同 R5230HA 系列 #282）"),
    516: ("NHM", dict(cpu_sockets=1, template_id="T-ND-1S-D3"), "规格：至强 3400（Lynnfield，DDR3），XH310 为单路半宽节点"),
    669: ("SPR", {}, "规格：第四代至强可扩展"),
    698: ("E", dict(template_id="T-R1-1SE-D4"), "规格：第六代酷睿 i3/i5/i7（同 E3 v5 平台）"),
    754: ("ICX", {}, "宝德命名：W 后缀为 Whitley 平台（第三代至强可扩展）"),
    760: ("HSW", {}, "宝德命名：G 后缀为 Grantley 平台（E5 v3/v4）"),
    865: ("SKL", {}, "规格：至强银牌 4114（第一代可扩展）"),
    869: ("OLD", dict(cpu_sockets=1, template_id="T-R1-1S-D2"), "规格：3.06GHz 单路（MCS 7815-I1 为奔腾 4 / 至强平台）"),
    914: ("OLD", dict(template_id="T-BL-2S-D2"), "BL35p 为 2005 年皓龙 200 系列刀片（DDR）"),
    1023: ("XEON6", dict(template_id="T-R2-1S-D5"), "规格：DL340 Gen12 为至强 6 单路 2U 机架"),
    1127: ("OLD", dict(template_id="T-R4-4S-D2"), "规格：奔腾 III 至强 700/900MHz，Ultra320 硬盘（DL580 第一代）"),
    1175: ("OLD", dict(template_id="T-TW-2S-D2"), "规格：支持 Windows 2000 Server（ML150 第一代塔式）"),
    1195: ("OLD", dict(cpu_sockets=4, template_id="T-TW-4S-D2"), "规格：奔腾 III 至强 700MHz（ML570 第一代，四路塔式）"),
    1429: ("ICX", {}, "新华三命名：G5 为第三代至强可扩展"),
    1437: ("HSW", {}, H3C_G2), 1438: ("HSW", {}, H3C_G2 + "；规格：每路 4 个内存通道"),
    1445: ("HSW", {}, H3C_G2), 1487: ("HSW", {}, H3C_G2), 1491: ("HSW", {}, H3C_G2),
    1444: ("SNB", {}, "新华三 FlexServer R390（无 G 后缀）为 E5-2600 / v2 平台"),
    1441: ("KP", {}, "规格：32 核 / 24 核 2.6GHz 两种配置，为鲲鹏 920 3226 / 2426（同 R4960 G3）"),
    1527: ("OLD", {}, "曙光天阔 A830r 为皓龙 8000 系列（2007 年前后，DDR2）"),
    1531: ("OLD", {}, "曙光天阔 A850r 为皓龙 8000 系列（2007 年前后，DDR2）"),
    1542: ("HSW", {}, "规格：至强 E5 v4"), 1544: ("HSW", {}, "规格：至强 E5 v4"),
    1596: ("OLD", {}, "规格：至强 3.06GHz、533MHz 前端总线（2003 年平台）"),
    1611: ("AMD9", {}, "规格：AMD Genoa（EPYC 9004）"),
    1629: ("E", dict(template_id="T-TW-1SE-D4"), "规格：LGA1151 至强 E / 第八、九代酷睿"),
    1639: ("AMD", {}, "规格：第三代锐龙线程撕裂者（Zen 2，同 EPYC 7002 平台）"),
    1662: ("E", dict(cpu_sockets=1, template_id="T-ND-1S-D4"), "规格：至强 E3-12xx v5，单节点 1 颗 CPU、整机 8 节点"),
    1672: ("OLD", dict(template_id="T-R4-4S-D2"), "规格：奔腾 III 至强 0.7GHz × 4"),
    1901: ("NHM", {}, "规格：至强 55xx"), 1915: ("NHM", {}, "规格：至强 56xx"),
    1932: ("SKL", {}, "规格：至强金牌 6130 × 2"), 1934: ("ICX", {}, "规格：至强金牌 6326 × 2"),
    1953: ("FT64", {}, "规格：飞腾 FT-2000+"),
    2055: ("SKL", {}, "规格：至强银牌 4114"), 2056: ("SKL", {}, "规格：至强银牌 4114"),
    2084: ("FT64", dict(cpu_sockets=1, template_id="T-R1-1S-D4", tier="标准"), "规格：飞腾 FT-2000+/64（只支持单路）"),
    2088: ("FT64", dict(cpu_sockets=1, template_id="T-R4-1S-D4"), "规格：飞腾 FT-2000+/64（只支持单路）"),
    2209: ("SPR", dict(template_id="T-R1-2S-D5"), "超微命名：SSG-136R 第三位 3 为 X13 平台（第四/五代至强可扩展）"),
    2210: ("SPR", dict(template_id="T-R1-2S-D5"), "超微命名：SSG-136R 第三位 3 为 X13 平台（第四/五代至强可扩展）"),
    90: ("E", dict(template_id="T-TW-1SE-D4"), "规格：第 12 代酷睿 / 奔腾（同至强 E-2400 平台），ThinkServer T100C 为塔式"),
    203: ("OLD", {}, "规格：最高 3.66GHz、DDR2（至强 MP 7100 系列）"),
    206: ("OLD", {}, "规格：最高 3.66GHz、DDR2（至强 MP 7100 系列）"),
    1815: ("OLD", {}, "规格：奔腾 III 0.733GHz"), 1818: ("OLD", {}, "规格：至强 3.06GHz（超线程）"),
    1820: ("OLD", {}, "规格：至强 Dempsey / Woodcrest"), 1828: ("OLD", {}, "规格：至强 Dempsey / Woodcrest"),
    1821: ("OLD", {}, "规格：DDR2；" + NL_OLD),
    **{i: ("OLD", {}, NL_OLD) for i in (1816, 1817, 1822, 1823, 1824, 1825)},
    1845: ("OLD", {}, "规格：奔腾 III 0.733GHz–1GHz"), 1837: ("OLD", {}, "规格：至强 1.8GHz 单路"),
    1839: ("OLD", {}, "规格：至强 3xxx 单路、DDR2"), 1858: ("OLD", {}, "规格：至强 2.4GHz、DDR2"),
    1863: ("OLD", {}, "规格：至强 2.8GHz、DDR 内存"), 1864: ("OLD", {}, "规格：至强 Dempsey / Woodcrest"),
    1842: ("OLD", {}, NP_OLD),
    **{i: ("OLD", {}, NP_OLD) for i in (1830, 1834, 1836, 1840, 1841, 1843, 1844, 1856, 1857, 1859, 1866,
                                        1868, 1869, 1870, 1872, 1878, 1880)},
    1862: ("E", dict(cpu_sockets=1, template_id="T-TW-1SE-D4"), "规格：至强 E3 / 酷睿 i3/i5/i7 单路、DDR4"),
    # 至强 D（CPU 焊在主板上）按至强 D 模块计价，同 ThinkSystem SE350
    331: ("EDGE", dict(XEOND, tier="标准"), "规格：至强 D 单路"), 1166: ("EDGE", XEOND, "规格：至强 D-1548 / D-1587"),
    1679: ("EDGE", XEOND, "规格：至强 D-2100"), 2263: ("EDGE", XEOND, "规格：至强 D-1518"),
    2211: ("EDGE", XEOND, "规格：至强 D-2146NT"),

    # —— 确认库内代际 ——
    261: (None, {}, "规格：飞腾 FT-2000+/64 单路"),
    **{i: (None, {}, SW) for i in (286, 287, 288, 289, 290, 291, 292, 293, 294, 2012)},
    319: (None, {}, "用户指定：至强 C3858（凌动 C3000）"),
    384: (None, {}, "规格：海思 Hi3559A"), 538: (None, {}, "AT500 为 Atlas 500 同款（海思 Hi3559A）"),
    2378: (None, {}, "OceanAI 500A2 为 Atlas 500 同款（海思 Hi3559A）"),
    539: (None, {}, "AT500S Pro 为 Atlas 500 Pro 同款（鲲鹏 920）"),
    2382: (None, {}, "OceanAI 900A2 PoD 为 Atlas 900 同款（鲲鹏 920 + 昇腾）"),
    390: (None, {}, "规格：第二代至强可扩展（Cascade Lake）"),
    428: (None, {}, "G5500 配 G560 计算节点，至强可扩展 1/2 代"),
    **{i: (None, {}, "H22X-05 为 FusionServer 2288X V5 内部编码，至强可扩展 1/2 代") for i in (433, 434, 435, 436)},
    492: (None, {}, "TaiShan 100 为鲲鹏 916（Hi1616）"),
    589: (None, {}, "规格：至强 MP 2.0GHz"), 591: (None, {}, "规格：奔腾 III"), 592: (None, {}, "规格：奔腾 III 550MHz"),
    629: (None, {}, "规格：奔腾 III 至强"),
    683: (None, {}, "规格：飞腾 FT-2000+/64 单路"), 684: (None, {}, "规格：飞腾 FT-2000+ 单路"),
    748: (None, {}, "宝德命名：G 后缀为 Grantley 平台（E5 v3/v4）"),
    **{i: (None, {}, PL_P) for i in (763, 766, 800)},
    797: (None, {}, PL_P + "；规格：新一代可扩展处理器"),
    807: (None, {}, "规格：第二代至强可扩展"),
    815: (None, {}, "BX922 S1/S2 为至强 5500/5600"), 834: (None, {}, "规格：至强 5100/5300/5400、FB-DIMM DDR2"),
    913: (None, {}, "规格：至强可扩展（Gen10 平台）"), 903: (None, {}, "Gen10 平台，至强可扩展 1/2 代"),
    974: (None, {}, "规格：至强 3.06GHz"), 991: (None, {}, "DL165 G6 为皓龙 2400（DDR2）"),
    992: (None, {}, "DL165 G7 为皓龙 6100/6200"), 1002: (None, {}, "DL185 G5 为皓龙 2300（DDR2）"),
    1025: (None, {}, "G4 为 2004 年前后至强平台（DDR2）"), 1026: (None, {}, "G5 为至强 5100/5300（FB-DIMM DDR2）"),
    1054: (None, {}, "G5 为至强 5100/5300（FB-DIMM DDR2）"), 1055: (None, {}, "G6 为至强 5500/5600"),
    1113: (None, {}, "G5 为皓龙 2300（DDR2）"),
    **{i: (None, {}, "DL585 G2/G5/G6 为皓龙 8000 / 8300 / 8400（DDR2）") for i in (1146, 1147, 1148, 1150, 1151, 1152)},
    1149: (None, {}, "DL585 G7 为皓龙 6100/6200"),
    1155: (None, {}, "DL785 G5 为皓龙 8300（DDR2）"), 1156: (None, {}, "DL785 G5 为皓龙 8300（DDR2）"),
    1160: (None, {}, "DL980 G7 为至强 E7-2800/4800/8800（Westmere-EX）"),
    1178: (None, {}, "规格：DDR3、双路塔式（ML330 G6 为至强 5500/5600）"), 1179: (None, {}, "ML330 G6 为至强 5500/5600"),
    1196: (None, {}, "ML570 G2 为至强 MP（DDR）"),
    1225: (None, {}, "Z4 Rack G5 为至强 W-2400（Sapphire Rapids）"), 1226: (None, {}, "ZCentral 4R 为至强 W-2200（Cascade Lake）"),
    1394: (None, {}, "XE7100 配 XE7420 节点，第二代至强可扩展"), 1405: (None, {}, "规格：至强可扩展"),
    1433: (None, {}, "规格：Skylake 至强"), 1747: (None, {}, "浪潮命名：M4 为 E5 v3/v4"),
    1805: (None, {}, "规格：至强 E7 v3/v4"), 1887: (None, {}, "浪潮命名：M4 为 E5 v3/v4"),
    1900: (None, {}, "规格：至强可扩展银 / 金 / 铂金"), 1912: (None, {}, "浪潮命名：M4 为 E5 v3/v4"),
    1665: (None, {}, "浪潮命名：M6 为第三代至强可扩展"), 2305: (None, {}, "超越申泰 CY5280 M5 为浪潮 M5 平台（至强可扩展 1/2 代）"),
    1600: (None, {}, "规格：至强 W 系列（G30 为 Purley 平台）"), 1613: (None, {}, "曙光 G30 为 Purley 平台（至强可扩展）"),
    **{i: (None, {}, "规格：LGA3647 至强可扩展") for i in (1621, 1622, 1623, 1624, 1625, 1632, 1638)},
    1630: (None, {}, "规格：酷睿 X 系列 LGA2066"), 1631: (None, {}, "规格：至强 W-2200 / W-2100"),
    2022: (None, {}, "YK SR540 为 PowerEdge R540 同款（至强可扩展）"), 2033: (None, {}, "YK SR940 为 PowerEdge R940 同款（至强可扩展）"),
    2040: (None, {}, "神州昆泰为鲲鹏 920 品牌"), 2048: (None, {}, "神州昆泰为鲲鹏 920 品牌"),
    2057: (None, {}, "规格：飞腾 FT-2500 × 2"), 2368: (None, {}, "长江计算 K 后缀为鲲鹏 920（同 R210K V2）"),
    65: (None, {}, "ThinkServer RD350 为 E5 v3/v4"), 67: (None, {}, "ThinkServer RD430 为 E5-2400"),
    71: (None, {}, "ThinkServer RD450 为 E5 v3/v4"), 91: (None, {}, "规格：奔腾 G2130（Ivy Bridge）"),
    **{i: (None, {}, "规格：奔腾 II / III / 至强（2002 年前后）") for i in (176, 177, 178, 179, 180, 182, 183, 184, 185, 213)},
    181: (None, {}, "万全 2450R 为奔腾 III 平台"),
    **{i: (None, {}, "规格：至强（DDR / DDR2 时代）") for i in (187, 193, 198, 201, 202, 205, 214, 216)},
    54: (None, {}, "规格：至强四核、DDR2"), 211: (None, {}, "规格：四核至强、DDR2"),
    215: (None, {}, "规格：至强双核 / 四核、DDR2"), 218: (None, {}, "规格：四核至强、DDR2"),
    188: (None, {}, "规格：四核至强、DDR3（至强 5500）"), 61: (None, {}, "规格：海光、DDR5"),
}


NP_TOWER = "浪潮英信 NP 系列为塔式服务器（机架为 NF 系列）"
NP_1S = {1830, 1834, 1836, 1837, 1839, 1840, 1870, 1872, 1878, 1880}
NP_2S = {1841, 1842, 1843, 1844, 1845, 1856, 1857, 1858, 1859, 1864, 1866, 1868, 1869}


def np_tower_template(dev: ServerDevice) -> str | None:
    """浪潮 NP 系列改挂同路数、同内存代的塔式模板。"""
    if dev.id in NP_1S:
        return "T-TW-1S-D2"
    if dev.id in NP_2S:
        return "T-TW-2S-D2"
    m = re.match(r"^T-R\d-(\dSE?)-(D\d)$", dev.template_id or "")
    return f"T-TW-{m.group(1)}-{m.group(2)}" if m else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        known = {t.template_id for t in db.query(ServerPricingTemplate)}
        stats = Counter()
        for did, (gen, fields, why) in REVIEW.items():
            dev = db.get(ServerDevice, did)
            if dev is None:
                print(f"！未找到 #{did}")
                continue
            tpl = fields.get("template_id")
            if tpl and tpl not in known:
                print(f"！#{did} 模板不存在：{tpl}")
                continue
            changes = []
            if gen and gen != dev.generation:
                changes.append(f"代际 {dev.generation}→{gen}")
                dev.generation = gen
            for key, value in fields.items():
                if getattr(dev, key) != value:
                    changes.append(f"{key} {getattr(dev, key)}→{value}")
                    setattr(dev, key, value)
            dev.verify_status = STATUS
            note = f"{TODAY} 人工核实：{'，'.join(changes) + '；' if changes else '确认代际 ' + (dev.generation or '') + '；'}{why}"
            if f"人工核实：" not in (dev.correction_note or "") or changes:
                dev.correction_note = f"{dev.correction_note}；{note}" if dev.correction_note else note
            kind = ("机型类别" if "machine_class" in fields else "改代际" if changes else "确认")
            stats[kind] += 1
            if changes:
                print(f"#{did} {dev.manufacturer.split('/')[0]} {dev.model}：{'，'.join(changes)}（{why}）")
        np_devs = db.query(ServerDevice).filter(ServerDevice.manufacturer.like("浪潮%"), ServerDevice.model.op("~")("^NP"))
        for dev in np_devs.order_by(ServerDevice.model):
            tpl = np_tower_template(dev)
            if tpl not in known or (tpl == dev.template_id and dev.machine_class == "塔式"):
                continue
            sockets = int(re.match(r"^T-TW-(\d)S", tpl).group(1))
            change = f"模板 {dev.template_id}→{tpl}" + (f"，路数 {dev.cpu_sockets:g}→{sockets}" if dev.cpu_sockets != sockets else "")
            dev.template_id, dev.cpu_sockets, dev.machine_class = tpl, sockets, "塔式"
            note = f"{TODAY} 形态核实：{change}（{NP_TOWER}）"
            if note not in (dev.correction_note or ""):
                dev.correction_note = f"{dev.correction_note}；{note}" if dev.correction_note else note
            stats["NP 改塔式"] += 1
            print(f"#{dev.id} 浪潮 {dev.model}：{change}")

        print("\n" + "，".join(f"{k} {v}" for k, v in stats.items()) + f"，合计 {sum(stats.values())}")
        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

"""生成五份数据采集包（2026-11-18），交给采集方（人或智能体）补齐推算数据。

1 部件价格：国产 CPU、昇腾 910 等推算单价；
2 底座系数：3U / 5U / 7U、十六路、GPU 扩展箱系数的价格对；
3 生命周期与第三方维保：上市 / 停售 / 停保日期，第三方维保可行性；
4 规格核实：核实状态仍为「待核」的设备的路数、内存槽、盘位、高度、处理器；
5 机框与小型机参考价：机框 / 刀箱、专属平台（小型机等）、专用加速设备的子类与价格（校准专属模型的锚点）。

每份工作簿：采集标准、采集清单（黄色列填写）、参考表、填写示例、字段说明、下拉选项；
同目录输出各包的采集标准 Markdown 与「采集任务总览.md」（含可直接粘贴给智能体的任务说明）。

用法（在 backend 目录）：
    venv/bin/python scripts/build_collection_packs.py [--out 目录]
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Font  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (ServerDevice, ServerPricingParam, ServerPricingPart,  # noqa: E402
                                       ServerPricingTemplate)
from app.routers.server_pricing import build_context  # noqa: E402
from build_gen_collection_list import (FONT, GEN_CODES, GEN_TABLE, INPUT_FILL, P_FILL,  # noqa: E402
                                       body, style_head)

TODAY = "2026-11-18"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "pilot" / "采集任务_20261118"
STATUSES = ["未开始", "已找到", "部分找到", "无结果"]
LEVELS = ["A", "B", "C"]
TAX = ["含税", "不含税", "不明"]
CURRENCY = ["CNY", "USD", "EUR", "其他"]

# ---------------------------------------------------------------- 通用条款

COMMON_LEVELS = (
    "来源等级",
    "A 级：厂商官网产品页、规格书 / 彩页 / QuickSpecs PDF、用户手册、官方公告（停产公告、价格公告、新闻稿）、官方配置器。\n"
    "B 级：政府采购网 / 公共资源交易平台的中标公告或合同（写明型号与配置）；京东企业购、京东自营、天猫旗舰店、中关村在线等电商或参数库页面"
    "（型号完全一致）；正规代理商公开价目表。\n"
    "C 级：媒体报道与评测、经销商报价单、论坛、二手平台、第三方汇总网站。C 级只有一条时不算数，要再找一条独立来源，两条一致才算。\n"
    "不可用：AI 生成的答案、只写「同系列」「类似机型」的内容、型号不完全一致的页面、无法打开的链接。",
)
COMMON_EVIDENCE = (
    "证据",
    "每条「已找到」的记录都要有可访问的来源链接；PDF 写页码（如「QuickSpecs P5」），网页写所在表格或段落。"
    "建议另存截图或 PDF，文件名「行首编号_厂商_型号.png / .pdf」，放进 evidence 文件夹，文件名填到「证据文件」。"
    "电商、招标附件等容易失效的链接必须留截图。",
)
COMMON_NOTFOUND = (
    "查不到怎么填",
    "采集状态填「无结果」，备注写已检索过的渠道和关键词（如「官网无；ccgp 搜索 0 条；京东无」），便于下一轮换方法。"
    "只查到一部分字段时填「部分找到」，查到的照填。不要为了填满而猜，也不要拿相邻型号代替。",
)
COMMON_FORMAT = (
    "字段格式",
    "只填黄色列，不要改其他列，不要删行、改表头、调整列顺序。下拉列按选项选；数字列只填数字（不带单位、不带逗号）；"
    "日期填 YYYY-MM-DD，只知道月份填 YYYY-MM，只知道年份填 YYYY。原文类字段照抄来源，不要改写。",
)
COMMON_DELIVERY = (
    "交付物",
    "① 回填后的本工作簿，文件名在原名后加「_结果_采集日期」；② evidence 文件夹（截图 / PDF）。"
    "可以分批交付，每批注明完成到哪一行；同一行不要在两批里给出不同结论。",
)


@dataclass
class Pack:
    file: str
    title: str
    purpose: str
    sections: List[Tuple[str, str]]
    headers: List[Tuple[str, int, bool]]
    rows: List[list]
    choices: Dict[str, Sequence[str]]
    examples: List[list]
    notes: List[Tuple[str, str]]
    checklist: List[str]
    priority_note: str
    wrap: Sequence[str] = ()
    money: Sequence[str] = ()
    extra: List[Tuple[str, List[str], List[list], List[int]]] = field(default_factory=list)
    allow_append: bool = False


def priority(i: int, cuts: Tuple[int, int]) -> str:
    return "P1" if i < cuts[0] else "P2" if i < cuts[0] + cuts[1] else "P3"


def short(m: Optional[str]) -> str:
    return (m or "").split("/")[0]


# ---------------------------------------------------------------- 1 部件价格

DOMESTIC = re.compile(r"^(CPU-(FT|KP|LS|SW|S2500|S5000|ZX|3250|ALTRA|HI3559)|NPU-)")
# 成交价样本里出现、部件库没有单价的加速卡：补上单价后这些样本才能对比
DEAL_GPUS = {"GPU-L20", "GPU-RTXPRO5000"}


def pack_parts(db, ctx, results) -> Pack:
    usage = Counter(r["cpu_pn"] for r in results.values() if r.get("cpu_pn"))
    parts = [p for p in db.query(ServerPricingPart).all()
             if p.price_nature == "推算" and (p.part_class in ("CPU", "GPU") or p.pn.startswith("NPU-"))]
    parts.sort(key=lambda p: (0 if p.pn in DEAL_GPUS else 1 if DOMESTIC.match(p.pn) else 2, -usage.get(p.pn, 0), p.pn))
    rows = []
    for p in parts:
        pri = "P1" if DOMESTIC.match(p.pn) or p.pn in DEAL_GPUS else "P2"
        rows.append([p.pn, pri, p.part_class, p.description, p.key_param, ctx.part_price(p.pn), p.price_type,
                     p.price_source, usage.get(p.pn, 0), "未开始"])
    headers = [
        ("PN", 18, False), ("优先级", 6, False), ("部件类别", 7, False), ("描述", 30, False), ("关键参数", 14, False),
        ("当前计价单价", 11, False), ("当前口径", 16, False), ("当前依据", 34, False), ("影响设备数", 8, False),
        ("采集状态", 9, True), ("实际型号（原文）", 28, True), ("价格类型", 14, True), ("单价（元）", 11, True),
        ("是否含税", 8, True), ("原币种", 7, True), ("原币单价", 10, True), ("计价单位", 10, True),
        ("整机型号", 18, True), ("整机价格", 11, True), ("整机配置明细", 40, True), ("价格日期", 11, True),
        ("来源等级", 6, True), ("来源链接", 34, True), ("第二来源链接", 30, True), ("证据文件", 20, True),
        ("备注", 34, True), ("采集人", 8, True), ("采集日期", 11, True),
    ]
    sections = [
        ("1 目的",
         "清单里的 CPU / 加速卡没有公开单价，现在的计价单价是按整机反推或参照同档推算的。请找到真实价格依据，替换推算值。"
         "P1 是国产 CPU（飞腾、鲲鹏、龙芯、申威、兆芯、海光入门）、昇腾 910、Ampere Altra 等，影响面最大；"
         "NVIDIA L20、RTX PRO 5000 也是 P1：部件库还没有单价（「当前计价单价」为空），几条 GPU 服务器成交样本要靠它们才能对比；"
         "P2 是停产多年的老款 Intel / Atom，现在按拆机散片估算。"),
        ("2 价格口径",
         "计价口径是：人民币、含 13% 增值税、单颗（或单块模组）新品价。拿到别的口径照实填写，并在「价格类型」「是否含税」「原币种」"
         "里注明，我们统一换算，不要自己换算后只填结果。"),
        ("3 可用的价格（按优先顺序）",
         "① 厂商官网或官方配置器的单品价；\n"
         "② 正规渠道的新品散片 / 盒装价（京东、天猫、企业购，型号完全一致，取 2 家以上的中间值）；\n"
         "③ 整机配置差价：同一官网配置器或同一店铺里，两个配置只差 CPU（数量或型号），价差 ÷ CPU 颗数差 = 单价。"
         "把两个配置都写进「整机配置明细」；\n"
         "④ 整机成交价反推：政府采购 / 国企采购中标公告里写明整机型号、完整配置（CPU、内存、硬盘、RAID、电源、操作系统授权）和价格的，"
         "填「整机型号」「整机价格」「整机配置明细」，「单价」可以留空，由我们按部件库扣减；\n"
         "⑤ 只适用于 P2 老款 Intel：二手拆机价（闲鱼、淘宝），至少 3 条在售报价取中间值，备注列出 3 条价格。"),
        ("4 特别注意",
         "• 型号必须一致：鲲鹏 920 有 3210 / 3226 / 4826 / 5220 / 5250 / 7260 / 7265 等多个型号，按清单 PN 对应的核数找；"
         "飞腾 FT-2000+/64、S2500、S5000C 是不同代；龙芯 3B4000 与 3C5000 不同；\n"
         "• 昇腾：分清 910、910B、910C 与板卡形态（训练模组 / Atlas 300T 卡），计价单位按「模组/板卡」，备注写清楚；\n"
         "• NVIDIA L20 是 48GB PCIe 数据中心卡（注意和 L40 / L40S / L2 区分）；RTX PRO 5000 按 Blackwell 72GB 版找（不是 48GB 版，也不是上一代 RTX 5000 Ada）。国内渠道新品价优先，取 2 家以上的中间值，计价单位填「模组/板卡」；\n"
         "• 国产 CPU 多数不零售，整机配置差价和成交价反推是主要方法，找到 2 条以上不同项目的更好；\n"
         "• 美元价注明是否含税，原币单价填原值。"),
        ("5 每个 PN 需要几条",
         "至少 1 条 A / B 级或 2 条一致的 C 级。同一 PN 找到多条价格时，在表格末尾追加新行，PN 列照抄、其他参考列可以不填。"),
        COMMON_LEVELS, COMMON_EVIDENCE, COMMON_NOTFOUND, COMMON_FORMAT, COMMON_DELIVERY,
    ]
    choices = {"采集状态": STATUSES, "价格类型": ["官网单品价", "渠道新品价", "整机配置差价", "整机成交价反推", "二手拆机价"],
               "是否含税": TAX, "原币种": CURRENCY, "计价单位": ["单颗", "模组/板卡", "整机"], "来源等级": LEVELS}
    examples = [
        ["CPU-KP5250", "示例", "CPU", "鲲鹏 920 5250 48核", "KP / 48C", None, None, None, None, "已找到", "鲲鹏 920 5250（48 核 2.6GHz）",
         "整机配置差价", 9800, "含税", "CNY", 9800, "单颗", "TaiShan 200 2280", None,
         "配置 A：2×5250 / 8×32GB / 2×960GB SSD，58,600；配置 B：1×5250 / 其余相同，48,800", "2026-10-12", "B",
         "https://item.jd.com/xxxxxxxx.html", "https://item.jd.com/yyyyyyyy.html", "示例_KP5250.png", "同一店铺两个配置差价",
         "智能体", TODAY],
        ["CPU-S2500", "示例", "CPU", "飞腾腾云 S2500 64核", "S2500 / 64C", None, None, None, None, "已找到", "飞腾 S2500 64 核 2.1GHz",
         "整机成交价反推", None, "含税", "CNY", None, "整机", "长城擎天 EF860", 98000,
         "2×S2500 / 16×32GB DDR4 / 2×480GB SSD + 4×4TB HDD / RAID 2GB / 2×900W / 麒麟 V10 授权 1 套", "2025-08-20", "B",
         "http://www.ccgp.gov.cn/cggg/.../t2025xxxx.htm", None, "示例_S2500_中标公告.pdf", "中标公告附件配置清单第 2 行",
         "智能体", TODAY],
    ]
    notes = [
        ("PN", "部件编号，回填时按 PN 匹配，不能改；追加行时照抄"),
        ("当前计价单价 / 当前口径 / 当前依据", "库里现在用的推算值和推算方法，仅供参考，不要照抄"),
        ("影响设备数", "按这个 PN 作为 CPU 计价的设备台数，越多越重要；加速卡（如昇腾）按模板计入，这里不统计"),
        ("实际型号（原文）", "来源里写的完整型号，照抄"),
        ("价格类型", "见采集标准第 3 条"),
        ("单价（元）", "能直接得到单价时填；整机成交价反推时可以留空"),
        ("原币单价", "外币或不含税的原始数字"),
        ("整机型号 / 整机价格 / 整机配置明细", "用整机配置差价或成交价反推时必填，配置要写全"),
        ("价格日期", "报价、成交或页面抓取日期"),
    ]
    checklist = ["「已找到」的行都有价格类型、来源链接，以及单价或完整的整机配置",
                 "型号与 PN 对应的核数、代次一致", "外币 / 不含税价格已在「原币种」「是否含税」注明",
                 "只有 C 级来源的行有第二来源", "「无结果」的行写了检索记录"]
    return Pack("1_部件价格采集_国产CPU与昇腾.xlsx", "部件价格采集（国产 CPU / 昇腾 / 加速卡 / 估算 CPU）", sections[0][1], sections,
                headers, rows, choices, examples, notes, checklist,
                f"P1（国产 CPU、昇腾、Altra、L20 / RTX PRO 5000 等）{sum(r[1] == 'P1' for r in rows)} 个；P2（老款 Intel / Atom 估算）"
                f"{sum(r[1] == 'P2' for r in rows)} 个。",
                wrap=("描述", "当前依据", "整机配置明细", "备注"), money=("当前计价单价", "单价（元）", "整机价格"),
                allow_append=True)


# ---------------------------------------------------------------- 2 底座系数

COEFS = [
    ("K_3U2S", "P1", "3~4U 双路机架底座 ÷ 2U 双路机架底座",
     "同一品牌、同一代，4U（或 3U）双路机架机与 2U 双路机架机的价格对",
     "超微准系统：SYS-6049P / SYS-6039P 对 SYS-6029P（X11），SYS-6049U 对 SYS-6029U；浪潮 NF5466M5 对 NF5280M5；"
     "华为 5288 V5 对 2288H V5；新华三 R4900 G3 对 R4300 G3；联想 SR650 对 SR590（4U 存储型）"),
    ("K_5U2S", "P1", "5U 及以上双路机架底座 ÷ 2U 双路机架底座",
     "可转机架的塔式双路机（机架形态 5U）与同代 2U 双路机架机的价格对",
     "戴尔 T640（机架 5U）对 R740；惠普 ML350 Gen10（机架 5U）对 DL380 Gen10；联想 ST650 V2 对 SR650 V2；"
     "超微 SYS-7049P 对 SYS-6029P"),
    ("K_16S", "P2", "十六路底座 ÷ 八路底座",
     "同一系列八路与十六路整机（或同一平台扩展到十六路）的价格对",
     "华为 KunLun 9008 对 9016；HPE Superdome Flex 8 路对 16 路；浪潮 TS860 对 TS860G7（或 M13 天梭）；"
     "库内用到的机型：浪潮天梭 M13"),
    ("K_GPUBOX", "P2", "GPU 扩展箱底座 ÷ 同卡数 GPU 服务器底座",
     "不带 CPU 的 GPU 扩展箱（JBOG）与同卡数 GPU 服务器准系统的价格对",
     "浪潮 GX4 对 NF5468M5；戴尔 C410x 对 C4130；超微 SYS-4029GP-TRT2 对其 JBOG 版本；"
     "库内用到的机型：浪潮 GX4（4 卡）、SN3410G4（16 卡）"),
    ("K_5U4S", "P3", "5U 及以上四路机架底座 ÷ 4U 四路机架底座",
     "同一品牌、同一代，5U 以上四路与 4U 四路整机的价格对",
     "华为 RH5885 V2（4U）对 RH5885H V3；惠普 Synergy 660 Gen10 对 DL580 Gen10；IBM x3850 X5 对 x3850 X6；"
     "库内用到的机型：xSeries X250 / 260 / 380、RH5885 V2、Synergy 660 Gen10"),
    ("K_3U4S", "P3", "3U 四路机架底座 ÷ 4U 四路机架底座",
     "同一品牌、同一代，3U 四路与 4U 四路整机的价格对", "富士通 RX4770 M4（2U）/ 戴尔 R940（3U）对 R930（4U）"),
    ("K_7U4S", "P3", "7U 四路机架底座 ÷ 4U 四路机架底座",
     "同一品牌、同一代，7U 四路与 4U 四路整机的价格对", "IBM x3850 M2（4U）对 x3950（7U 前代）；惠普 DL740 对 DL580 G2"),
]


def pack_coefs(db, ctx, results) -> Pack:
    tpls = db.query(ServerPricingTemplate).all()
    by_tpl = Counter(d.template_id for d in db.query(ServerDevice).all())
    uses = {k: sum(by_tpl.get(t.template_id, 0) for t in tpls if k in (t.base_formula or "")) for k, *_ in COEFS}
    values = {p.name: p.value for p in db.query(ServerPricingParam).filter(ServerPricingParam.name.in_([c[0] for c in COEFS]))}
    ref = [[k, pri, meaning, values.get(k), uses[k], need, hint] for k, pri, meaning, need, hint in COEFS]
    rows = []
    n = 0
    for k, pri, meaning, *_ in COEFS:
        for _ in range(5 if pri != "P3" else 3):
            n += 1
            rows.append([n, k, pri, meaning, "未开始"])
    headers = [
        ("序号", 5, False), ("系数", 10, False), ("优先级", 6, False), ("系数含义", 30, False),
        ("采集状态", 9, True), ("品牌", 12, True), ("分子机型", 22, True), ("分子价格", 11, True),
        ("分母机型", 22, True), ("分母价格", 11, True), ("价格类型", 14, True), ("配置是否一致", 14, True),
        ("配置差异说明", 34, True), ("原币种", 7, True), ("是否含税", 8, True), ("价格日期", 11, True),
        ("来源等级", 6, True), ("分子来源链接", 30, True), ("分母来源链接", 30, True), ("证据文件", 20, True),
        ("备注", 30, True), ("采集人", 8, True), ("采集日期", 11, True),
    ]
    sections = [
        ("1 目的",
         "定价模型用「底座系数」把一种机箱形态的底座价换算成另一种（例如 4U 双路 = 2U 双路 × K_3U2S）。"
         "清单里的系数没有价格样本，现在是假设值（3U / 5U / 7U 都等于 1，十六路 = 八路 × 2，GPU 扩展箱 = GPU 服务器 × 0.6）。"
         "请找「价格对」：同一品牌、同一代、配置尽量相同、只有机箱形态不同的两台机器的价格，我们用比值校准系数。"),
        ("2 什么是一组价格对",
         "分子机型 = 系数里「÷」前面的形态（如 4U 双路），分母机型 = 后面的形态（如 2U 双路）。两台必须：同一品牌；同一代平台"
         "（同代 CPU、同代内存）；价格类型相同、日期相近（相差 6 个月内）、币种和含税口径相同。"),
        ("3 首选：准系统 / 空机价",
         "准系统（barebone，不含 CPU、内存、硬盘）的价格最好用，比值直接就是底座比。超微、技嘉、华硕、宁畅等有公开的准系统价目或电商价。"),
        ("4 次选：同配置整机价",
         "官方配置器或同一店铺里，两台按相同 CPU、内存、硬盘、RAID、电源配置的整机价格。「配置是否一致」选「完全一致」；"
         "有差异的选「有差异（已列明）」，在「配置差异说明」里逐项写清楚（如「分子多 2 块 4TB 硬盘」），我们扣减后再算。"),
        ("5 每个系数需要几组",
         "P1 每个系数至少 3 组（最好来自 2 个以上品牌），P2 至少 2 组，P3 有 1 组即可。清单为每个系数预留了行，不够时在末尾追加，"
         "「系数」列照抄。参考表「系数清单」里有候选机型，可以从那里开始，但不限于这些机型。"),
        ("6 不能用的价格对",
         "代次不同（如 R740 对 T630）、一边是准系统一边是整机、一边含税一边不含税、一边是成交价一边是目录价、GPU 数量不同。"),
        COMMON_LEVELS, COMMON_EVIDENCE, COMMON_NOTFOUND, COMMON_FORMAT, COMMON_DELIVERY,
    ]
    choices = {"采集状态": STATUSES, "价格类型": ["准系统/空机价", "同配置整机目录价", "同配置整机渠道价", "成交价"],
               "配置是否一致": ["完全一致", "有差异（已列明）"], "原币种": CURRENCY, "是否含税": TAX, "来源等级": LEVELS,
               "系数": [c[0] for c in COEFS]}
    examples = [
        ["示例", "K_3U2S", "P1", None, "已找到", "超微", "SYS-6049P-E1CR24L（4U 双路 X11）", 31500,
         "SYS-6029P-TR（2U 双路 X11）", 18900, "准系统/空机价", "完全一致", None, "CNY", "含税", "2026-09-30", "B",
         "https://item.jd.com/xxxxxxxx.html", "https://item.jd.com/yyyyyyyy.html", "示例_6049P_6029P.png",
         "同一店铺准系统价", "智能体", TODAY],
        ["示例", "K_5U2S", "P1", None, "已找到", "戴尔", "PowerEdge T640（机架套件，5U）", 52800, "PowerEdge R740", 48600,
         "同配置整机目录价", "有差异（已列明）", "分子多机架转换套件（官网单价 1,200）", "CNY", "含税", "2026-10-08", "A",
         "https://www.dell.com/zh-cn/...", "https://www.dell.com/zh-cn/...", "示例_T640_R740.pdf",
         "官网配置器，两台均 2×4210R / 4×32GB / 2×480GB SSD / H730P / 2×750W", "智能体", TODAY],
    ]
    notes = [
        ("序号", "行号，追加行时接着编"), ("系数", "要校准的系数，追加行时照抄"),
        ("分子机型 / 分母机型", "完整型号，并在括号里写形态（如「4U 双路」）"),
        ("分子价格 / 分母价格", "原始价格数字，不要换算"),
        ("配置是否一致", "完全一致 / 有差异（已列明）"), ("配置差异说明", "有差异时逐项写清楚，能写差异部件的单价更好"),
    ]
    checklist = ["每组价格对的两台机器同品牌、同代、同价格类型、同币种口径", "有配置差异的已逐项列明",
                 "两边都有来源链接", "P1 系数至少 3 组"]
    extra = [("系数清单", ["系数", "优先级", "含义", "当前值", "影响设备数", "需要的价格对", "候选机型（参考）"], ref,
              [10, 6, 34, 8, 9, 40, 80])]
    return Pack("2_底座系数采集_机箱形态价格对.xlsx", "底座系数采集（3U / 5U / 7U、十六路、GPU 扩展箱）", sections[0][1],
                sections, headers, rows, choices, examples, notes, checklist,
                "P1：K_3U2S（3~4U 双路，影响设备最多）、K_5U2S；P2：K_16S、K_GPUBOX；P3：四路 3U / 5U / 7U。",
                wrap=("系数含义", "配置差异说明", "备注"), money=("分子价格", "分母价格"), extra=extra, allow_append=True)


# ---------------------------------------------------------------- 3 生命周期

def pack_lifecycle(db, ctx, results) -> Pack:
    devs = db.query(ServerDevice).all()
    price = {d.id: results[d.id].get("reference_price") for d in devs}
    nobasis = sorted([d for d in devs if not d.date_basis], key=lambda d: -(price[d.id] or d.original_price or 0))
    rest = sorted([d for d in devs if d.date_basis], key=lambda d: -(price[d.id] or 0))
    ordered = nobasis + rest
    pri = {d.id: priority(i, (len(nobasis) + 200, 800)) for i, d in enumerate(ordered)}
    ordered.sort(key=lambda d: (pri[d.id], d.manufacturer or "", d.series or "", d.model or ""))
    rows = [[d.id, pri[d.id], d.manufacturer, d.series, d.model, d.alias, d.machine_class, d.generation,
             d.release_date, d.eos_date.isoformat() if d.eos_date else None,
             d.eosl_date.isoformat() if d.eosl_date else None, d.date_basis, d.third_party, price[d.id], "未开始"]
            for d in ordered]
    headers = [
        ("ID", 7, False), ("优先级", 6, False), ("厂商", 16, False), ("系列", 12, False), ("型号", 26, False),
        ("别名", 14, False), ("机型类别", 13, False), ("库内代际", 8, False), ("库内上市", 9, False),
        ("库内停售", 11, False), ("库内停保", 11, False), ("库内日期依据", 12, False), ("库内第三方维保", 9, False),
        ("整机参考价", 11, False),
        ("采集状态", 9, True), ("上市日期", 11, True), ("停售日期", 11, True), ("停保日期", 11, True),
        ("日期依据类型", 14, True), ("厂商原文日期名称", 22, True), ("第三方维保可行性", 10, True), ("限制原因", 18, True),
        ("来源等级", 6, True), ("来源链接", 34, True), ("第二来源链接", 30, True), ("证据文件", 20, True),
        ("备注", 34, True), ("采集人", 8, True), ("采集日期", 11, True),
    ]
    sections = [
        ("1 目的",
         "库里绝大多数设备的上市、停售、停保日期是按处理器代际推算的（不可靠），少数设备连推算依据都没有；第三方维保可行性也多为「待核」。"
         "维保报价要据此判断设备是否已过原厂服务期、备件是否好找。请为每台找到厂商公布的生命周期日期，并判断第三方维保是否可行。"),
        ("2 三个日期的定义",
         "• 上市日期：正式发布 / 开始供货（GA, General Availability）；\n"
         "• 停售日期：厂商停止接单或停止销售（End of Sale、End of Life 公告日后的最后订购日 Last Order Date、"
         "联想 Withdrawal from Marketing (WFM)、华为 EOM (End of Marketing)、新华三 / 浪潮「停产」「停止销售」）；\n"
         "• 停保日期：厂商停止提供硬件维修和备件服务（EOSL、End of Service Life、End of Support、"
         "华为 EOS (End of Service)、联想 End of Service (EOS)、新华三「停止服务」）。\n"
         "注意：华为、联想的「EOS」是停止服务（停保），不是停止销售；华为的 EOFS（停止软件补丁）不是停保。"
         "厂商原文用的日期名称照抄到「厂商原文日期名称」，如「EOM 2021-06-30；EOS 2026-06-30」。"),
        ("3 去哪里找",
         "• 惠普 / HPE：support.hpe.com 的 End of Life 公告、QuickSpecs「Retired」说明、PSNow；\n"
         "• 戴尔：Dell 支持站的 PowerEdge 生命周期 / EOL 文档、产品停售公告；\n"
         "• 联想 / IBM：Lenovo Press 产品指南（Withdrawn 标注与日期）、IBM / 联想 Announcement Letter（Withdrawal）、"
         "ServerProven 的 End of Service；\n"
         "• 华为 / 超聚变：support.huawei.com 产品生命周期公告（EOM / EOFS / EOS）；\n"
         "• 新华三、浪潮、曙光、中科可控、宁畅等：官网「停产公告」「产品生命周期」栏目；\n"
         "• 思科、富士通、甲骨文：官方 EoL Bulletin、PRIMERGY 生命周期表、Oracle Lifetime Support Policy；\n"
         "• 第三方汇总（Park Place、Service Express、Curvature 等 EOSL 列表）算 C 级，需要第二来源。"),
        ("4 同系列批量处理",
         "一份停产公告常常覆盖一个系列的多个型号。清单在同一优先级内按厂商、系列、型号排序，可以按系列一次查完，"
         "每行都要填，链接可以相同。公告只覆盖部分配置或地区时，在备注写明。"),
        ("5 日期依据类型",
         "官方 EOL 公告 / 官方生命周期页 / 官方产品页或规格书 / 第三方汇总 / 推断。「推断」只用于有明确规则的情况"
         "（如厂商政策写明「停售后 5 年停保」，且停售日期已核实），备注写明规则原文和链接。"),
        ("6 第三方维保可行性",
         "• 可行：通用部件（标准硬盘、内存、电源可替换），固件和驱动可以公开下载，不需要原厂服务合同；\n"
         "• 有限制：固件 / 补丁需要有效保修或服务合同才能下载（如 HPE 2014 年起的 SPP 政策），或使用加密 / 专有硬盘、"
         "管理功能需要许可证、备件已稀缺；\n"
         "• 不可行：封闭平台，硬件维修或系统软件只能由原厂提供（多见于小型机、容错机、部分一体机）。\n"
         "选「有限制」「不可行」时在「限制原因」写依据，并在来源链接或备注里给出政策原文出处。同一厂商同一政策可以复用。"),
        ("7 优先级", "P1：没有任何日期依据的设备和参考价最高的 200 台；P2：接下来 800 台；P3：其余。"),
        COMMON_LEVELS, COMMON_EVIDENCE, COMMON_NOTFOUND, COMMON_FORMAT, COMMON_DELIVERY,
    ]
    choices = {"采集状态": STATUSES, "日期依据类型": ["官方EOL公告", "官方生命周期页", "官方产品页或规格书", "第三方汇总", "推断"],
               "第三方维保可行性": ["可行", "有限制", "不可行"],
               "限制原因": ["固件或补丁需原厂授权", "专有或加密部件", "管理软件许可绑定", "备件稀缺", "封闭平台", "其他（备注说明）"],
               "来源等级": LEVELS}
    examples = [
        [None, "示例", "华为/HUAWEI", "FusionServer", "2288H V5", None, "主流机架(1-2路)", "SKL", None, None, None, None, None,
         None, "已找到", "2017-07", "2023-06-30", "2028-06-30", "官方EOL公告", "EOM 2023-06-30；EOFS 2026-06-30；EOS 2028-06-30",
         "可行", None, "A", "https://support.huawei.com/enterprise/zh/bulletins-product/...", None, "示例_2288HV5_EOL.pdf",
         "公告覆盖 2288H V5 全部配置", "智能体", TODAY],
        [None, "示例", "惠普&慧与/HP&HPE", "ProLiant DL", "DL380 Gen9", None, "主流机架(1-2路)", "HSW", None, None, None, None,
         None, None, "已找到", "2014-09", "2019-07-31", "2024-07-31", "官方EOL公告", "End of Sales 2019-07-31；End of Support 2024-07-31",
         "有限制", "固件或补丁需原厂授权", "A", "https://support.hpe.com/...", "https://www.hpe.com/.../firmware-access-policy",
         "示例_DL380Gen9.pdf", "SPP 下载需要有效保修或合同", "智能体", TODAY],
    ]
    notes = [
        ("ID", "设备库 ID，回填时按 ID 匹配，不能改"),
        ("库内上市 / 停售 / 停保 / 日期依据", "现有数据，多为按代际推算，仅供参考"),
        ("上市 / 停售 / 停保日期", "YYYY-MM-DD；只知道月份填 YYYY-MM；只知道年份填 YYYY"),
        ("厂商原文日期名称", "照抄厂商公告里的日期名称和日期，便于复核"),
        ("第三方维保可行性 / 限制原因", "见采集标准第 6 条"),
    ]
    checklist = ["日期名称与定义对应正确（华为 / 联想 EOS = 停保）", "「已找到」的行至少有一个日期和来源链接",
                 "「有限制」「不可行」写了限制原因和依据", "同系列复用的链接确实覆盖该型号"]
    return Pack("3_生命周期与第三方维保采集.xlsx", "生命周期与第三方维保采集", sections[0][1], sections, headers, rows, choices,
                examples, notes, checklist,
                f"共 {len(rows)} 台；P1 {sum(r[1] == 'P1' for r in rows)} 台（含无日期依据 {len(nobasis)} 台）、"
                f"P2 {sum(r[1] == 'P2' for r in rows)} 台、P3 {sum(r[1] == 'P3' for r in rows)} 台。",
                wrap=("型号", "厂商原文日期名称", "备注"), money=("整机参考价",))


# ---------------------------------------------------------------- 4 规格核实

def pack_specs(db, ctx, results) -> Pack:
    devs = [d for d in db.query(ServerDevice).filter(ServerDevice.verify_status == "待核")
            if d.machine_class not in FRAME_ORDER and d.id not in HIGH_END_X86]
    devs.sort(key=lambda d: -(results[d.id].get("reference_price") or 0))
    rows = []
    for i, d in enumerate(devs):
        rows.append([d.id, priority(i, (200, 400)), d.manufacturer, d.series, d.model, d.alias, d.machine_class,
                     d.template_id, d.generation, d.cpu_sockets, d.memory_slots, d.max_drives, d.rack_units,
                     results[d.id].get("reference_price"), "是" if d.spec_product_id else "否", d.source_url, "未开始"])
    headers = [
        ("ID", 7, False), ("优先级", 6, False), ("厂商", 16, False), ("系列", 12, False), ("型号", 26, False),
        ("别名", 14, False), ("机型类别", 13, False), ("库内模板", 13, False), ("库内代际", 8, False),
        ("库内路数", 6, False), ("库内内存槽", 7, False), ("库内盘位", 7, False), ("库内高度U", 7, False),
        ("整机参考价", 11, False), ("库内有规格页", 7, False), ("建库来源", 14, False),
        ("采集状态", 9, True), ("核实结论", 14, True), ("形态", 12, True), ("高度U", 6, True), ("最大路数", 6, True),
        ("处理器（原文）", 30, True), ("核实代际", 9, True), ("内存槽数", 7, True), ("内存代", 7, True),
        ("最大盘位", 7, True), ("盘位明细（原文）", 26, True), ("最大GPU数", 7, True), ("来源等级", 6, True),
        ("来源链接", 34, True), ("证据文件", 20, True), ("备注", 30, True), ("采集人", 8, True), ("采集日期", 11, True),
    ]
    sections = [
        ("1 目的",
         "这些设备已经在计价，但规格（路数、内存槽、盘位、高度、处理器代际）来自建库时的推定，没有逐台核对，核实状态是「待核」。"
         "规格决定套用哪个模板、满配内存和硬盘按多少计价。请按官方规格逐台核对，一致的确认，不一致的填核实值。不需要价格。"
         "机框、JBOD、小型机等专属模型设备不在本表，在第 5 包采集。"),
        ("2 要核对的字段",
         "形态、高度（U）、最大路数、处理器（原文）与代际、内存槽数、内存代、最大盘位、最大 GPU 数。"
         "全部一致时「核实结论」选「与库内一致」，核实值也照填（便于复核）；任一不一致选「有差异（已填核实值）」。"),
        ("3 字段口径",
         "• 最大路数：整机最多支持几颗 CPU；刀片 / 高密节点按单个节点；\n"
         "• 内存槽数：最大路数下整机的 DIMM 插槽总数（节点机按单节点）；\n"
         "• 最大盘位：整机最大可配置的硬盘位总数，含前置、后置、内置 2.5 / 3.5 寸和 U.2 / E3.S，不含 M.2 和 SD 卡；"
         "规格书列多种机箱配置时取最大，并把原文写进「盘位明细（原文）」（如「12×3.5 + 4×2.5 后置」）；\n"
         "• 高度：机架机按 U；塔式填可转机架时的高度，没有就留空并在「形态」选塔式；\n"
         "• 代际：按「代际编码」表，规格书支持多代时取最新一代，备注写「支持 SKL / CL」；\n"
         "• 最大 GPU 数：双宽全高 GPU 的最大数量，没有 GPU 支持填 0。"),
        ("4 检索方法",
         "先查厂商官网产品页和规格书 / 彩页 / QuickSpecs / 用户手册；查不到再查中关村在线参数页、电商详情页、政府采购技术参数。"
         "型号带后缀（G1、V2、M5、-H 等）必须按完整型号查。"),
        ("5 核实结论的其他选项",
         "型号不存在（厂商没有这个型号，备注写你认为的正确型号）、非服务器（存储、网络、安全设备等）、机箱/刀箱（只有机箱，不含主板 / CPU）。"
         "这三种不用填规格，但要有来源链接。"),
        ("6 优先级", "按整机参考价从高到低：P1 前 200 台，P2 接下来 400 台，P3 其余。"),
        COMMON_LEVELS, COMMON_EVIDENCE, COMMON_NOTFOUND, COMMON_FORMAT, COMMON_DELIVERY,
    ]
    choices = {"采集状态": STATUSES,
               "核实结论": ["与库内一致", "有差异（已填核实值）", "型号不存在", "非服务器", "机箱/刀箱"],
               "形态": ["机架", "塔式", "机架塔式可转换", "刀片", "高密多节点", "GPU服务器", "边缘/短机箱"],
               "核实代际": GEN_CODES, "内存代": ["DDR2", "DDR3", "DDR4", "DDR5"], "来源等级": LEVELS}
    examples = [
        [None, "示例", "浪潮/Inspur", "NF", "NF5270M5", None, "主流机架(1-2路)", "T-2U2S-D4", "CL", 2, 24, 25, 2, None, "否", None,
         "已找到", "有差异（已填核实值）", "机架", 2, 2, "支持 2 颗第一代 / 第二代英特尔至强可扩展处理器", "CL", 16, "DDR4", 28,
         "前置 25×2.5 + 后置 2×2.5 + 内置 1×2.5（选配）", 0, "A", "https://www.inspur.com/.../NF5270M5", "示例_NF5270M5.pdf",
         "彩页 P2：16 根 DIMM（库内 24 不对）；支持 SKL / CL", "智能体", TODAY],
    ]
    notes = [
        ("ID", "设备库 ID，回填时按 ID 匹配，不能改"),
        ("库内…", "现有数据，仅供对照，不要照抄"),
        ("核实结论", "见采集标准第 2、5 条"),
        ("处理器（原文）", "照抄规格书的处理器描述"),
        ("盘位明细（原文）", "照抄规格书的盘位描述，取最大配置"),
    ]
    checklist = ["「已找到」的行核实结论、来源链接齐全", "数字列只有数字", "页面型号与清单型号完全一致（含后缀）",
                 "处理器原文与核实代际一致", "「有差异」的行备注写明哪项不同"]
    extra = [("代际编码", ["代际编码", "平台", "看到这些处理器就填这个编码"], [list(g) for g in GEN_TABLE], [11, 30, 100])]
    return Pack("4_待核设备规格核实.xlsx", "待核设备规格核实", sections[0][1], sections, headers, rows, choices, examples,
                notes, checklist,
                f"共 {len(rows)} 台；P1 {sum(r[1] == 'P1' for r in rows)} 台、P2 {sum(r[1] == 'P2' for r in rows)} 台、"
                f"P3 {sum(r[1] == 'P3' for r in rows)} 台。",
                wrap=("型号", "处理器（原文）", "盘位明细（原文）", "备注"), money=("整机参考价",), extra=extra)


# ---------------------------------------------------------------- 5 机框与小型机

SUBCLASSES = ["刀片机箱（空箱）", "多节点高密机箱", "JBOD或存储扩展柜", "其他机箱或扩展柜", "刀片服务器（误归类）",
              "x86高端多路", "x86容错服务器", "Power小型机", "安腾小型机", "SPARC小型机", "Alpha或其他RISC",
              "GPU超级芯片整机", "专用AI加速设备", "非服务器", "型号不存在"]
MULTI_NODE = re.compile(r"C6[34]00|FX2s|Apollo|CX400|D2 Enclosure|N400|n1200|DW612S|X6000|X6800|^i48$", re.I)


FRAME_CLASSES = {"刀片机箱": "刀片机箱（空箱）", "多节点机箱": "多节点高密机箱", "存储扩展柜": "JBOD或存储扩展柜",
                 "其他机箱": "其他机箱或扩展柜"}
FRAME_ORDER = {"专属平台": 0, "小型机": 1, "专用加速设备": 2, "刀片机箱": 3, "多节点机箱": 4, "存储扩展柜": 5,
               "其他机箱": 6, "机框/刀箱": 7}
HIGH_END_X86 = (445, 446)


def guess_subclass(d) -> str:
    m, mf = d.model or "", d.manufacturer or ""
    if d.machine_class in FRAME_CLASSES:
        return FRAME_CLASSES[d.machine_class]
    if d.id in HIGH_END_X86:
        return "x86高端多路"
    if d.machine_class == "专用加速设备":
        return "专用AI加速设备" if "Graphcore" in mf else "GPU超级芯片整机"
    if d.machine_class in ("小型机", "专属平台"):
        if "Stratus" in mf:
            return "x86容错服务器"
        if "新云东方" in mf:
            return "Power小型机"
        if re.match(r"BL8[679]0", m, re.I):
            return "安腾小型机"
        if re.search(r"T63[24]0", m):
            return "SPARC小型机"
        if "ALPHA" in m.upper():
            return "Alpha或其他RISC"
        if re.search(r"KunLun 90", m):
            return "x86高端多路"
        return "待确认"
    if re.search(r"JBOD|SBB", m, re.I):
        return "JBOD或存储扩展柜"
    if re.search(r"520H A1|CB 520A|^HC10$", m):
        return "刀片服务器（误归类）"
    if re.search(r"747-22|HPC-7000|RXE-100", m):
        return "其他机箱或扩展柜"
    if MULTI_NODE.search(m):
        return "多节点高密机箱"
    return "刀片机箱（空箱）"


def pack_frames(db, ctx, results) -> Pack:
    devs = [d for d in db.query(ServerDevice) if d.machine_class in FRAME_ORDER or d.id in HIGH_END_X86]
    devs.sort(key=lambda d: (FRAME_ORDER.get(d.machine_class, 0), guess_subclass(d), d.manufacturer or "", d.model or ""))
    rows = []
    for d in devs:
        sub = guess_subclass(d)
        pri = "P2" if d.machine_class in ("存储扩展柜", "其他机箱", "机框/刀箱") else "P1"
        r = results[d.id]
        price = r.get("reference_price") if r["price_status"] == "已计价" else r["price_status"]
        rows.append([d.id, pri, d.manufacturer, d.series, (d.model or "").replace("\n", " "), d.alias, d.machine_class, sub,
                     d.generation, d.cpu_sockets, d.original_price, d.template_id, price, "未开始"])
    headers = [
        ("ID", 7, False), ("优先级", 6, False), ("厂商", 16, False), ("系列", 12, False), ("型号", 28, False),
        ("别名", 14, False), ("机型类别", 11, False), ("初判子类", 16, False), ("库内代际", 8, False),
        ("库内路数", 6, False), ("库内原价", 11, False), ("现行模板", 16, False), ("模型现价", 11, False),
        ("采集状态", 9, True), ("核实子类", 16, True), ("槽位或节点数", 8, True), ("盘位数", 7, True), ("高度U", 6, True),
        ("电源配置", 16, True), ("随箱模块", 26, True), ("处理器（原文）", 28, True), ("最大路数", 6, True),
        ("上市年份", 7, True), ("价格", 11, True), ("价格类型", 14, True), ("价格对应配置", 40, True),
        ("是否含税", 8, True), ("原币种", 7, True), ("原币价格", 11, True), ("价格日期", 11, True), ("来源等级", 6, True),
        ("来源链接", 34, True), ("第二来源链接", 30, True), ("证据文件", 20, True), ("备注", 30, True),
        ("采集人", 8, True), ("采集日期", 11, True),
    ]
    sections = [
        ("1 目的",
         "机框、JBOD、小型机等已按库内原价推算建了专属模型（「现行模板」「模型现价」两列，可信等级 D），少数设备仍需人工定价（「模型现价」显示需人工定价）。要校准这些模型，"
         "需要两类信息：① 准确的子类和关键规格（槽位数、盘位数、处理器架构与路数）；② 有出处的价格锚点。请逐台核实子类、填规格，"
         "能找到价格的填价格。"),
        ("2 子类说明",
         "• 刀片机箱（空箱）：装刀片服务器的机框，本身没有 CPU（如 HPE c7000、戴尔 M1000e、华为 E9000、思科 UCS 5108）；\n"
         "• 多节点高密机箱：2U / 4U 内装 2~8 个计算节点的机箱（如戴尔 C6400、HPE Apollo 2000、联想 D2、华为 X6800）；\n"
         "• JBOD或存储扩展柜：只装硬盘、通过 SAS 连主机的扩展柜；\n"
         "• 其他机箱或扩展柜：空机箱、I/O 扩展柜等；\n"
         "• 刀片服务器（误归类）：其实是带 CPU 的刀片节点，不是机箱；\n"
         "• x86高端多路：8 路以上 x86 整机（如华为 KunLun）；x86容错服务器：双模块锁步容错（如 Stratus ftServer）；\n"
         "• Power / 安腾 / SPARC / Alpha 小型机：按处理器架构区分（新云东方 NA 系列为 Power，HPE BL860c / 870c / 890c 为安腾，"
         "Sun Blade T6320 / T6340 为 SPARC）；\n"
         "• GPU超级芯片整机：NVIDIA GH200 / GB200 等 CPU+GPU 一体整机；专用AI加速设备：IPU 等专用加速整机。\n"
         "「初判子类」是按型号名称的初步判断，可能不对；「待确认」的（如曙光 EP 系列、昆仑 G5680 V2）请重点查处理器架构。"),
        ("3 每类要填的规格",
         "• 机箱类：槽位或节点数（刀片槽位数、节点数）、盘位数（JBOD）、高度 U、电源配置（如「6×2650W」）、随箱模块（管理模块、风扇、"
         "交换 / 直通模块的数量和型号）；\n"
         "• 小型机 / x86 高端 / 容错 / 加速设备：处理器（原文）、最大路数、上市年份，以及价格对应的完整配置。"),
        ("4 价格口径",
         "• 机箱类：空机箱价（含标配电源、风扇、管理模块，不含刀片 / 节点 / 硬盘 / 交换模块）。实际拿到的价格包含别的东西时，"
         "在「价格对应配置」里写清楚；\n"
         "• 专属平台（小型机）等整机：基础配置整机价，「价格对应配置」写全 CPU（颗数、核数、主频）、内存、硬盘、操作系统授权；\n"
         "• 可用价格（按优先顺序）：官方目录价 / 价格公告（如 IBM Announcement Letter 的美元价）、渠道新品价、政府采购成交价、"
         "二手翻新价（停产平台可用，至少 3 条取中间值，备注列出）。价格类型照实选。"),
        ("5 优先级", "P1：小型机、专用加速设备、刀片机箱、多节点高密机箱；P2：JBOD、其他机箱和误归类的刀片。"),
        COMMON_LEVELS, COMMON_EVIDENCE, COMMON_NOTFOUND, COMMON_FORMAT, COMMON_DELIVERY,
    ]
    choices = {"采集状态": STATUSES, "核实子类": SUBCLASSES,
               "价格类型": ["官方目录价", "渠道新品价", "成交价", "整机差价反推", "二手翻新价"],
               "是否含税": TAX, "原币种": CURRENCY, "来源等级": LEVELS}
    examples = [
        [None, "示例", "惠普&慧与/HP&HPE", None, "C7000", None, "刀片机箱", "刀片机箱（空箱）", None, None, None, "T-CH-BL-M", 48500,
         "已找到", "刀片机箱（空箱）", 16, None, 10, "6×2650W 白金", "2×Onboard Administrator；10×Active Cool 风扇；无互联模块",
         None, None, 2006, 2850, "官方目录价", "c7000 Platinum 机箱，含 6 电源、10 风扇、2 OA", "不含税", "USD", 2850,
         "2016-03-01", "A", "https://www.hpe.com/.../c7000-quickspecs.pdf", None, "示例_c7000.pdf", "QuickSpecs 订货信息",
         "智能体", TODAY],
        [None, "示例", "新云东方", "NA7000", "NA7822", None, "专属平台", "Power小型机", None, None, None, "T-PLT-POWER-2S", 650000,
         "已找到", "Power小型机", None, None, 2, None, None, "2×POWER9 10 核 3.5GHz", 2, 2019, 412000, "成交价",
         "2×10C POWER9 / 256GB / 2×600GB SAS / AIX 授权", "含税", "CNY", 412000, "2022-04-15", "B",
         "http://www.ccgp.gov.cn/cggg/.../t2022xxxx.htm", None, "示例_NA7822.pdf", "中标公告附件", "智能体", TODAY],
    ]
    notes = [
        ("ID", "设备库 ID，回填时按 ID 匹配，不能改"),
        ("初判子类", "按型号名称的初步判断，仅供参考"),
        ("现行模板 / 模型现价", "当前专属模型的模板和推算价，只读，用来对比采集到的价格"),
        ("核实子类", "按采集标准第 2 条下拉选择"),
        ("槽位或节点数", "刀片机箱填刀片槽位数（半高槽位）；多节点机箱填节点数"),
        ("随箱模块", "管理模块、风扇、交换 / 直通模块等，写数量和型号"),
        ("价格对应配置", "这个价格包含什么，必须写全"),
    ]
    checklist = ["每行核实子类都有来源支持（机箱类要有槽位或节点数）", "价格都写了价格对应配置和价格类型",
                 "外币 / 不含税价格已注明", "「待确认」的设备查清了处理器架构"]
    return Pack("5_机框刀箱与小型机参考价采集.xlsx", "机框 / 刀箱与小型机：子类、规格与参考价采集", sections[0][1], sections,
                headers, rows, choices, examples, notes, checklist,
                f"共 {len(rows)} 台；P1 {sum(r[1] == 'P1' for r in rows)} 台、P2 {sum(r[1] == 'P2' for r in rows)} 台。",
                wrap=("型号", "随箱模块", "价格对应配置", "备注"), money=("库内原价", "价格", "原币价格"))


# ---------------------------------------------------------------- 输出

def write_pack(pack: Pack, out: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "采集标准"
    ws.append(["条目", "内容"])
    style_head(ws, set())
    sections = list(pack.sections)
    sections.append(("自查清单（交付前）", "\n".join(f"□ {x}" for x in pack.checklist)))
    sections.append(("清单概况", f"{pack.priority_note} 生成日期 {TODAY}。"))
    for i, (k, v) in enumerate(sections, start=1):
        label = k if k[0].isdigit() else f"{i} {k}"
        ws.append([label, v])
        body(ws.cell(ws.max_row, 1))
        ws.cell(ws.max_row, 1).font = Font(name=FONT, bold=True)
        body(ws.cell(ws.max_row, 2), wrap=True)
    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 120

    ls = wb.create_sheet("采集清单")
    names = [h for h, _, _ in pack.headers]
    ls.append(names)
    inputs = {i for i, (_, _, inp) in enumerate(pack.headers, start=1) if inp}
    style_head(ls, inputs)
    wrap = {names.index(h) + 1 for h in pack.wrap if h in names}
    money = {names.index(h) + 1 for h in pack.money if h in names}
    pcol = names.index("优先级") + 1
    for row in pack.rows:
        ls.append(row + [None] * (len(names) - len(row)))
        r = ls.max_row
        for c in range(1, len(names) + 1):
            body(ls.cell(r, c), wrap=c in wrap, fill=INPUT_FILL if c in inputs else None)
            if c in money:
                ls.cell(r, c).number_format = "#,##0"
        p = ls.cell(r, pcol).value
        if p in P_FILL:
            ls.cell(r, pcol).fill = P_FILL[p]
    for c, (_, w, _) in enumerate(pack.headers, start=1):
        ls.column_dimensions[ls.cell(1, c).column_letter].width = w
    last = ls.max_row + (200 if pack.allow_append else 0)

    opt = wb.create_sheet("下拉选项")
    for j, (h, values) in enumerate(pack.choices.items(), start=1):
        opt.cell(1, j, h).font = Font(name=FONT, bold=True)
        for i, v in enumerate(values, start=2):
            opt.cell(i, j, v).font = Font(name=FONT)
        letter = opt.cell(1, j).column_letter
        opt.column_dimensions[letter].width = 20
        if h not in names:
            continue
        target = ls.cell(1, names.index(h) + 1).column_letter
        dv = DataValidation(type="list", formula1=f"'下拉选项'!${letter}$2:${letter}${len(values) + 1}", allow_blank=True)
        ls.add_data_validation(dv)
        dv.add(f"{target}2:{target}{last}")
    ls.auto_filter.ref = f"A1:{ls.cell(1, len(names)).column_letter}{ls.max_row}"

    for title, heads, rows, widths in pack.extra:
        xs = wb.create_sheet(title, index=2)
        xs.append(heads)
        style_head(xs, set())
        for row in rows:
            xs.append(row)
            for c in range(1, len(heads) + 1):
                body(xs.cell(xs.max_row, c), wrap=widths[c - 1] >= 30)
        for c, w in enumerate(widths, start=1):
            xs.column_dimensions[xs.cell(1, c).column_letter].width = w

    ex = wb.create_sheet("填写示例")
    ex.append(names)
    style_head(ex, inputs)
    for row in pack.examples:
        ex.append(row)
        for c in range(1, len(names) + 1):
            body(ex.cell(ex.max_row, c), wrap=c in wrap)
    ex.append(["以上为格式示例，型号、价格、链接均为示意，不代表真实数据"])
    ex.cell(ex.max_row, 1).font = Font(name=FONT, italic=True, color="808080")
    for c, (_, w, _) in enumerate(pack.headers, start=1):
        ex.column_dimensions[ex.cell(1, c).column_letter].width = w

    fs = wb.create_sheet("字段说明")
    fs.append(["字段", "说明"])
    style_head(fs, set())
    base_notes = [("优先级", "P1 / P2 / P3，见采集标准"), ("采集状态", "已找到 / 部分找到 / 无结果；未做的保持「未开始」"),
                  ("来源等级", "A / B / C，见采集标准「来源等级」"), ("来源链接", "主来源链接；第二来源写在「第二来源链接」或备注"),
                  ("证据文件", "evidence 文件夹里的截图或 PDF 文件名"), ("备注", "依据说明、检索记录、特殊情况")]
    for k, v in pack.notes + [n for n in base_notes if n[0] in names]:
        fs.append([k, v])
        body(fs.cell(fs.max_row, 1))
        body(fs.cell(fs.max_row, 2), wrap=True)
    fs.column_dimensions["A"].width = 26
    fs.column_dimensions["B"].width = 90
    wb.move_sheet("下拉选项", offset=len(wb.sheetnames))

    wb.save(out / pack.file)

    md = [f"# {pack.title}", "", f"工作簿：`{pack.file}`（填写「采集清单」工作表的黄色列）", ""]
    for i, (k, v) in enumerate(sections, start=1):
        label = k if k[0].isdigit() else f"{i} {k}"
        md += [f"## {label}", "", v.replace("\n", "\n\n"), ""]
    md += ["## 下拉选项", ""] + [f"- **{h}**：{' / '.join(v)}" for h, v in pack.choices.items()] + [""]
    md += ["## 字段说明", ""] + [f"- **{k}**：{v}" for k, v in pack.notes] + [""]
    (out / pack.file.replace(".xlsx", "_采集标准.md")).write_text("\n".join(md), encoding="utf-8")


PROMPT = """你是数据采集员。附件是《{file}》和同名的「_采集标准.md」。

1. 先完整阅读工作簿里的「采集标准」「字段说明」「填写示例」{extra}，再开始。
2. 按优先级 P1 → P2 → P3 逐行填写「采集清单」工作表的黄色列；其他列、表头、行顺序都不要改{append}。
3. 每条结论都要有来源链接，按「来源等级」规则判断是否可用；查不到就填「无结果」并写检索记录，不要猜，不要用相近型号代替。
4. 截图 / PDF 存进 evidence 文件夹，文件名填进「证据文件」。
5. 交付：回填后的工作簿（文件名加「_结果_采集日期」）和 evidence 文件夹；可以分批交付，注明完成到哪一行。
6. 交付前按「采集标准」最后的自查清单逐条检查。"""


def write_overview(packs: List[Pack], out: Path) -> None:
    lines = [f"# 数据采集任务总览（{TODAY}）", "",
             "五份采集包互相独立，可以分给不同智能体并行。每份包含一个 Excel 工作簿（填写用）和一个同名的「_采集标准.md」"
             "（同样的标准，方便智能体阅读）。交回后由回填脚本预览、校验、写库。", "",
             "| 包 | 内容 | 规模 |", "|---|---|---|"]
    for p in packs:
        lines.append(f"| `{p.file}` | {p.title} | {p.priority_note} |")
    lines += ["", "## 发给智能体的任务说明（每个包一份，复制粘贴即可）", ""]
    for p in packs:
        extra = "和参考表（" + "、".join(t for t, *_ in p.extra) + "）" if p.extra else ""
        append = "；同一对象找到多条记录时可以在表格末尾追加行，编号列照抄" if p.allow_append else ""
        lines += [f"### {p.title}", "", "```text", PROMPT.format(file=p.file, extra=extra, append=append), "```", ""]
    (out / "采集任务总览.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    db = SessionLocal()
    try:
        ctx = build_context(db)
        results = {d.id: ctx.compute_device(d) for d in db.query(ServerDevice).all()}
        builders: List[Callable] = [pack_parts, pack_coefs, pack_lifecycle, pack_specs, pack_frames]
        packs = [b(db, ctx, results) for b in builders]
    finally:
        db.close()
    for p in packs:
        write_pack(p, args.out)
        print(f"{p.file}：{len(p.rows)} 行；{p.priority_note}")
    write_overview(packs, args.out)
    print(f"→ {args.out}")


if __name__ == "__main__":
    main()

"""采集包 6：小型机参考价（2026-11-18，D-062 小型机定价模型的校准锚点）。

两类采集对象：
- 处理器：每个平台代际一行，采处理器 / 处理器模块现价（二手翻新至少 3 条取中位），校准部件 CPU-MINI-<代际>；
- 整机：每个模板组合（平台 × 级别 × 路数 × 内存代）选一个代表型号（库内优先，其次移出型号中最常见的系列），
  采基础配置整机价（官方目录价 / 中标价 / 二手翻新价），校准级别底座 B_MINI_* 与平台系数 K_MINI_*；HMC 一行。
P1：库内 31 台涉及的组合与 POWER7 及以后、SPARC T4 / M 系列、安腾 9300 及以后、容错机；P3：二十年以上的老平台；其余 P2。

输出 pilot/采集任务_20261118/6_小型机参考价采集.xlsx 与同名采集标准，并在采集任务总览追加任务说明。
    venv/bin/python scripts/build_minicomputer_collection.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingPart  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.minicomputer import (GENERATIONS, HMC_TEMPLATE, LEVEL_NAME, PLATFORM_NAME,  # noqa: E402
                                             TEMPLATE_PREFIX, classify)
from build_collection_packs import (COMMON_DELIVERY, COMMON_EVIDENCE, COMMON_FORMAT, COMMON_LEVELS,  # noqa: E402
                                    COMMON_NOTFOUND, CURRENCY, DEFAULT_OUT, LEVELS, PROMPT, STATUSES, TAX, TODAY, Pack,
                                    write_pack)
from build_minicomputer_model import cpu_pn, fake_device, load_removed  # noqa: E402

FILE = "6_小型机参考价采集.xlsx"
TITLE = "小型机参考价：处理器与整机"
P1_GENS = {"P7", "P8", "P9", "P10", "T4", "T5", "S64X", "M7", "M8", "IT93", "IT95", "IT97", "NHM", "SNB", "HSW", "SKL", "CL"}
P3_GENS = {"P4", "US2", "US3", "S64V", "PA", "EV5", "CELL"}
PRICE_TYPES = ["官方目录价", "渠道新品价", "成交价", "二手翻新价"]


def priority(gen: str, in_lib: bool) -> str:
    if in_lib or gen in P1_GENS:
        return "P1"
    return "P3" if gen in P3_GENS else "P2"


def short(m) -> str:
    return (m or "").split("/")[0]


def main() -> None:
    db = SessionLocal()
    try:
        ctx = build_context(db)
        parts = {p.pn: p.price_value for p in db.query(ServerPricingPart).filter(ServerPricingPart.pn.like("CPU-MINI-%"))}
        lib = db.query(ServerDevice).filter(ServerDevice.template_id.like(f"{TEMPLATE_PREFIX}%")).all()
        groups = defaultdict(list)
        for d in lib:
            groups[(d.template_id, d.generation)].append(("库内", d.manufacturer, d.series, d.model, d, None))
        for r in load_removed():
            m = classify(r["manufacturer"], r["series"], r["model"])
            if m.template_id:
                groups[(m.template_id, m.generation)].append(("移出", r["manufacturer"], r["series"], r["model"], r, m))
        lib_gens = {d.generation for d in lib}

        cpu_rows = []
        for g, (plat, desc, price, _mem) in GENERATIONS.items():
            cpu_rows.append([None, priority(g, g in lib_gens), "处理器", PLATFORM_NAME[plat], g, desc, None, None, None,
                             None, None, cpu_pn(g), parts.get(cpu_pn(g), price), "未开始"])
        sys_rows = []
        for (tid, gen), items in groups.items():
            series = Counter((it[1], it[2]) for it in items if it[0] == "移出")
            items.sort(key=lambda it: (it[0] != "库内", -series.get((it[1], it[2]), 0), str(it[3])))
            src, mfr, _ser, model, obj, m = items[0]
            m = m or classify(obj.manufacturer, obj.series, obj.model)
            res = ctx.compute_device(obj if src == "库内" else fake_device(obj, m))
            price = res["reference_price"] if res["price_status"] == "已计价" else res["price_status"]
            others = "、".join(dict.fromkeys(str(it[3]).replace("\n", " ") for it in items[1:9]))
            if tid == HMC_TEMPLATE:
                pri, plat_name, gen_desc, lvl, sockets = "P2", "HMC 管理控制台", None, None, None
            else:
                pri, plat_name = priority(gen, any(it[0] == "库内" for it in items)), PLATFORM_NAME[m.platform]
                gen_desc = GENERATIONS[gen][1] if gen in GENERATIONS else f"x86 {gen}（每侧）"
                lvl, sockets = LEVEL_NAME[m.level], m.sockets
            sys_rows.append([None, pri, "整机", plat_name, gen, gen_desc, lvl, sockets, short(mfr),
                             str(model).replace("\n", " "), others, tid, price, "未开始"])
    finally:
        db.close()
    cpu_rows.sort(key=lambda r: r[1])
    sys_rows.sort(key=lambda r: (r[1], r[11], r[4] or ""))
    for i, r in enumerate(cpu_rows, start=1):
        r[0] = f"C{i:02d}"
    for i, r in enumerate(sys_rows, start=1):
        r[0] = f"M{i:03d}"
    fixed = cpu_rows + sys_rows

    headers = [
        ("编号", 7, False), ("优先级", 6, False), ("对象类型", 7, False), ("平台", 14, False), ("代际", 7, False),
        ("代际说明", 26, False), ("级别", 7, False), ("路数", 5, False), ("代表厂商", 12, False), ("代表型号", 24, False),
        ("同组型号", 36, False), ("模板 / 部件", 22, False), ("模型现价", 11, False),
        ("采集状态", 9, True), ("采集型号（原文）", 26, True), ("处理器（原文）", 28, True), ("价格对应配置", 40, True),
        ("价格", 11, True), ("价格类型", 11, True), ("样本数", 6, True), ("最低价", 10, True), ("最高价", 10, True),
        ("是否含税", 8, True), ("原币种", 7, True), ("原币价格", 11, True), ("价格日期", 11, True), ("来源等级", 6, True),
        ("来源链接", 34, True), ("第二来源链接", 30, True), ("第三来源链接", 30, True), ("证据文件", 20, True),
        ("备注", 30, True), ("采集人", 8, True), ("采集日期", 11, True),
    ]
    sections = [
        ("1 目的",
         "小型机（Power、SPARC、安腾、PA-RISC、Alpha）与 Stratus 容错机已按「现价口径」建了定价模型：整机价 = 级别底座 × 平台系数 "
         "+ 处理器现价 × 颗数 + 同代内存 + 硬盘。底座与处理器单价目前是粗估（可信等级 D，「模型现价」列）。需要两类有出处的价格来校准：\n"
         "① 处理器：各代处理器（或处理器模块 / 处理器卡）的现价，校准每代的处理器单价；\n"
         "② 整机：每个「平台 × 级别 × 路数」组合的代表型号整机价，校准级别底座和平台系数。\n"
         "整机行的「代表型号」可以换成「同组型号」里任意一个更容易找到价格的型号，在「采集型号（原文）」写清实际采的型号。"),
        ("2 价格口径",
         "• 现价口径：要的是现在（2024 年以后）市场上买得到的价格，不是当年的新机目录价。停产平台以二手 / 翻新价为主；"
         "仍在售的平台（POWER10、SPARC M8、新云东方等）优先官方目录价、政府采购中标价，其次渠道价；\n"
         "• 处理器：单颗处理器或处理器模块 / 处理器卡（Power 的 processor card / DCM、SPARC 的 CMP 模块、安腾 CPU 套件）的价格，"
         "在「价格对应配置」写清是单颗、模块还是整卡，含几颗、几核、主频、FRU / PN；\n"
         "• 整机：基础配置整机价，「价格对应配置」写全处理器（颗数、核数、主频）、内存、硬盘、电源、操作系统授权（AIX / Solaris / "
         "HP-UX 是否包含）；只有空机箱或准系统价格也可以填，写明「空机箱」；\n"
         "• 二手 / 翻新价至少 3 条独立报价，「价格」填中位，「最低价」「最高价」「样本数」照填，三条链接分别填进三列来源链接；"
         "只有 1~2 条时采集状态填「部分找到」；\n"
         "• 外币照填原币种和原币价格，「价格」列可留空由系统换算；整机含大量选件时，在配置里列清楚，系统会按配置扣减。"),
        ("3 推荐渠道",
         "官方：IBM Announcement Letter / IBM 价格目录、Oracle 价目表（Oracle Price List）、HPE QuickSpecs、新云东方 / 浪潮官网；"
         "中标：中国政府采购网、各省公共资源交易平台（搜「小型机」「Power」「新云东方」「SPARC」「M8」「安腾」及型号）；"
         "二手 / 翻新：闲鱼、淘宝企业店、eBay、ServerMonkey、Curvature 等翻新商、阿里巴巴 1688。"),
        ("4 优先级",
         "P1：库内设备涉及的组合，以及 POWER7 及以后、SPARC T4 / T5 / M 系列、安腾 9300 及以后、容错机各代；"
         "P3：二十年以上的老平台（POWER4、UltraSPARC II / III、SPARC64 V、PA-RISC、Alpha EV5、Cell）；其余 P2。"),
        COMMON_LEVELS, COMMON_EVIDENCE, COMMON_NOTFOUND, COMMON_FORMAT, COMMON_DELIVERY,
    ]
    choices = {"采集状态": STATUSES, "价格类型": PRICE_TYPES, "是否含税": TAX, "原币种": CURRENCY, "来源等级": LEVELS}
    examples = [
        ["C07", "示例", "处理器", "Power 小型机", "P8", "POWER8", None, None, None, None, None, "CPU-MINI-P8", 8000,
         "已找到", "IBM 00UL865 POWER8 10 核 3.42GHz 处理器模块", "POWER8 10C 3.42GHz", "单个处理器模块（1 颗，10 核），含散热器",
         6500, "二手翻新价", 4, 5200, 7800, "含税", "CNY", 6500, "2026-10", "C", "https://…/item1", "https://…/item2",
         "https://…/item3", "C07_IBM_00UL865_1.png", "4 条报价：5200 / 6300 / 6700 / 7800，取中位", "智能体", TODAY],
        ["M021", "示例", "整机", "Power 小型机", "P10", "POWER10", "入门", 2, "IBM", "S1022(9105-22A)", "S1024(9105-42A)、…",
         "T-MINI-POWER-E2S-D4", 75000, "已找到", "IBM Power S1022 9105-22A", "1×POWER10 12 核", "1×12C POWER10 / 64GB / "
         "2×800GB SSD / 双电源 / 不含 AIX", 74400, "渠道新品价", 1, None, None, "不含税", "USD", 9271.99, "2026-11-18", "B",
         "https://www.cdw.com/…", None, None, "M021_S1022_CDW.png", "CDW 列表价，按 7.10 汇率 × 1.13 含税", "智能体", TODAY],
    ]
    notes = [
        ("编号", "C 开头为处理器行，M 开头为整机行；回填时按编号匹配，不能改"),
        ("模板 / 部件", "处理器行是部件编号（CPU-MINI-<代际>），整机行是模板编号；只读"),
        ("模型现价", "当前模型的推算价（处理器为单颗价，整机为代表型号的整机价），只读，用来对比"),
        ("同组型号", "与代表型号同模板同代际的其他型号，任选一个采价都可以"),
        ("采集型号（原文）", "实际采到价格的型号 / FRU / PN，照抄来源"),
        ("价格", "人民币含税价；二手翻新填中位；外币可留空只填原币价格"),
        ("样本数 / 最低价 / 最高价", "二手翻新价的报价条数与范围；单一来源样本数填 1"),
    ]
    checklist = ["每条价格都写了价格对应配置（单颗 / 模块 / 整机配置）和价格类型",
                 "二手翻新价至少 3 条，填了样本数、最低价、最高价和三条链接",
                 "整机换采同组其他型号的，「采集型号（原文）」已写清", "外币 / 不含税价格已注明"]
    pack = Pack(FILE, TITLE, sections[0][1], sections, headers, fixed, choices, examples, notes, checklist,
                f"共 {len(fixed)} 行：处理器 {len(cpu_rows)} 行、整机 {len(sys_rows)} 行；"
                f"P1 {sum(r[1] == 'P1' for r in fixed)}、P2 {sum(r[1] == 'P2' for r in fixed)}、"
                f"P3 {sum(r[1] == 'P3' for r in fixed)}。",
                wrap=("同组型号", "价格对应配置", "备注"), money=("模型现价", "价格", "最低价", "最高价", "原币价格"),
                allow_append=True)
    out = DEFAULT_OUT
    write_pack(pack, out)
    overview = out / "采集任务总览.md"
    text = overview.read_text(encoding="utf-8")
    if FILE not in text:
        row = f"| `{FILE}` | {TITLE} | {pack.priority_note} |"
        lines = text.split("\n")
        last = max(i for i, l in enumerate(lines) if l.startswith("| `"))
        lines.insert(last + 1, row)
        text = "\n".join(lines).rstrip() + "\n\n" + "\n".join([
            f"### {TITLE}", "", "```text",
            PROMPT.format(file=FILE, extra="",
                          append="；同一对象找到多条记录时可以在表格末尾追加行，编号列照抄"), "```", ""])
        overview.write_text(text, encoding="utf-8")
    print(f"{FILE}：{pack.priority_note} → {out}")


if __name__ == "__main__":
    main()

"""采集包 6b：小型机国内价人工采集（2026-11-20）。

采集包 6 由智能体做了三批，国内二手价（闲鱼要求登录）和政府采购中标价（检索被限流）都拿不到，
按用户确认改由能登录闲鱼 / 淘宝、能查采购网的人工采集，范围收窄到：
- 库内小型机：按「模板 × 代际」合并同类型号，每组一行，采国内二手整机价（停产二手口径）；
- 在售机型：IBM Power10（S1014 / S1022 / S1024）与 Oracle SPARC T8 的国内中标价或渠道报价（在售新品口径）。

输出 pilot/采集任务_20261118/6b_小型机国内价_人工采集.xlsx 与同名采集标准。
    venv/bin/python scripts/build_minicomputer_manual_pack.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.minicomputer import GENERATIONS, PLATFORM_NAME, TEMPLATE_PREFIX, classify  # noqa: E402
from build_collection_packs import (COMMON_DELIVERY, COMMON_FORMAT, COMMON_NOTFOUND, DEFAULT_OUT, STATUSES,  # noqa: E402
                                    TODAY, Pack, write_pack)
from build_minicomputer_model import fake_device  # noqa: E402

FILE = "6b_小型机国内价_人工采集.xlsx"
TITLE = "小型机国内价：人工采集（库内设备 + 在售机型）"
CHANNELS = ["闲鱼", "淘宝 / 天猫", "1688", "国内二手服务器商", "政府采购中标", "渠道询价", "其他"]
CONDITIONS = ["全新", "准新 / 拆机", "二手 / 翻新", "不明"]
IN_SALE = [
    ("国际商业机器/IBM", "Power", "9105-41B", "IBM Power S1014（单路 Power10）"),
    ("国际商业机器/IBM", "Power", "9105-22A", "IBM Power S1022（双路 Power10）"),
    ("国际商业机器/IBM", "Power", "9105-42A", "IBM Power S1024（双路 Power10，4U）"),
    ("甲骨文&SUN/ORACLE&SUN", "SPARC", "T8-1", "Oracle SPARC T8-1（单路 M8）"),
]


def short(m) -> str:
    return (m or "").split("/")[0]


def main() -> None:
    db = SessionLocal()
    try:
        ctx = build_context(db)
        groups = defaultdict(list)
        for d in db.query(ServerDevice).filter(ServerDevice.template_id.like(f"{TEMPLATE_PREFIX}%")).order_by(ServerDevice.id):
            groups[(d.template_id, d.generation)].append(d)
        rows = []
        for (tid, gen), devs in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1] or "")):
            d = devs[0]
            m = classify(d.manufacturer, d.series, d.model)
            res = ctx.compute_device(d, with_lines=False)
            gen_desc = GENERATIONS[gen][1] if gen in GENERATIONS else f"x86 {gen}（每侧）"
            rows.append([None, "P1", "停产二手", short(d.manufacturer), "、".join(x.model.replace("\n", " ") for x in devs),
                         "、".join(str(x.id) for x in devs), PLATFORM_NAME[m.platform], gen_desc, m.basis, tid,
                         res.get("reference_price"), "闲鱼 / 淘宝 / 国内二手服务器商", "未开始"])
        for mfr, series, model, desc in IN_SALE:
            m = classify(mfr, series, model)
            row = {"standard_id": None, "manufacturer": mfr, "model": model, "original_price": None}
            res = ctx.compute_device(fake_device(row, m))
            rows.append([None, "P1", "在售中标", short(mfr), model, None, PLATFORM_NAME[m.platform],
                         GENERATIONS[m.generation][1], desc, m.template_id, res.get("reference_price"),
                         "政府采购网 / 公共资源交易平台 / 渠道询价", "未开始"])
    finally:
        db.close()
    for i, r in enumerate(rows, start=1):
        r[0] = f"H{i:02d}"

    headers = [
        ("编号", 6, False), ("优先级", 6, False), ("口径", 9, False), ("厂商", 12, False), ("型号（同组）", 30, False),
        ("库内ID", 14, False), ("平台", 14, False), ("代际", 22, False), ("处理器与路数（已核实）", 34, False),
        ("模板", 22, False), ("模型现价", 11, False), ("建议渠道", 22, False),
        ("采集状态", 9, True), ("渠道", 14, True), ("采集型号（原文）", 26, True), ("配置", 40, True), ("成色", 10, True),
        ("价格（元）", 11, True), ("样本数", 6, True), ("最低价", 10, True), ("最高价", 10, True), ("价格日期", 11, True),
        ("来源链接", 34, True), ("第二来源链接", 30, True), ("第三来源链接", 30, True), ("证据文件", 20, True),
        ("备注", 30, True), ("采集人", 8, True), ("采集日期", 11, True),
    ]
    sections = [
        ("1 目的",
         "小型机定价模型已按采集包 6 的美国翻新价、IBM / Oracle 目录价做了初步校准，但缺国内价：美国翻新价按 0.6、目录价按 0.55 "
         "估算折成国内价（参数 K_MINI_USED、K_MINI_LIST）。本包只采国内人民币价，用来校准这两个折算系数和库内设备的价格。"
         "需要能登录闲鱼 / 淘宝、能查政府采购网的人工完成。"),
        ("2 采什么",
         "• 「停产二手」行：库内设备型号（同组任一型号都可以）的国内二手整机价，闲鱼、淘宝 / 天猫店、1688、国内二手服务器商均可；"
         "写清处理器颗数与型号、内存、硬盘、成色；\n"
         "• 「在售中标」行：2023 年以后的政府采购 / 国企采购中标公告或合同里写明机型与配置的单价，或渠道商的正式报价单；"
         "中标价是含多台或含服务的总价时，在备注写清怎么拆的；\n"
         "• 每行尽量 3 条不同卖家的报价，「价格」填中位，「最低价」「最高价」「样本数」照填；只有 1~2 条也填，状态写「部分找到」。"),
        ("3 价格口径",
         "人民币含税价（国内电商、闲鱼默认按含税）；整机价，不要只采处理器或配件；同一型号配置差很多时，选最接近「处理器与路数」"
         "一列的那条，其他写进备注。"),
        ("4 证据",
         "每条价格截图（商品页或公告页，能看到型号、配置、价格），文件名「编号_型号_渠道.png」，放进 evidence 文件夹，文件名填到"
         "「证据文件」。闲鱼报价截图即可，链接可留空。"),
        COMMON_NOTFOUND, COMMON_FORMAT, COMMON_DELIVERY,
    ]
    choices = {"采集状态": STATUSES, "渠道": CHANNELS, "成色": CONDITIONS}
    examples = [
        ["H00", "示例", "停产二手", "惠普&慧与", "RX2800 i4", None, "安腾小型机", "Itanium 9500（Poulson）", "2 颗 9560",
         "T-MINI-IA64-E2S-D3", 52600, "闲鱼 / 淘宝 / 国内二手服务器商", "已找到", "闲鱼", "HP rx2800 i4 小型机",
         "2×9560 8 核 / 64GB / 2×300GB SAS / 双电源", "二手 / 翻新", 18000, 3, 15000, 22000, "2026-11-21", None, None, None,
         "H00_rx2800i4_闲鱼1.png；H00_rx2800i4_闲鱼2.png；H00_rx2800i4_淘宝.png", "三条：15000 / 18000 / 22000", "张三", TODAY],
    ]
    notes = [
        ("编号", "H 开头，回填时按编号匹配，不能改"),
        ("型号（同组）", "同模板同代际的库内型号，任选一个采价都可以"),
        ("处理器与路数（已核实）", "库内已核实的处理器与路数，采价时尽量选这个配置"),
        ("模型现价", "当前模型推算的参考价，只读，用来对比"),
        ("价格（元）", "人民币含税价；多条时填中位"),
    ]
    checklist = ["每条价格都有截图", "配置写清处理器颗数与型号、内存、硬盘", "中标价写清是否含多台或服务"]
    pack = Pack(FILE, TITLE, sections[0][1], sections, headers, rows, choices, examples, notes, checklist,
                f"共 {len(rows)} 行：库内设备 {len(rows) - len(IN_SALE)} 组（停产二手）、在售机型 {len(IN_SALE)} 个（中标价）。",
                wrap=("型号（同组）", "处理器与路数（已核实）", "配置", "备注"), money=("模型现价", "价格（元）", "最低价", "最高价"),
                allow_append=True)
    write_pack(pack, DEFAULT_OUT)
    print(f"{FILE}：{pack.priority_note} → {DEFAULT_OUT}")
    for r in rows:
        print(" ", r[0], r[2], r[4][:50], r[9], r[10])


if __name__ == "__main__":
    main()

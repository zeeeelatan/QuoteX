"""国产 CPU 价格第二轮采集包（2026-11-18）：只采影响面最大的 4 个 PN，只收配置差价或 ≥3 条完整配置成交价。

第一轮（1_部件价格采集）交回的单条整机成交价反推 CPU 离散过大（鲲鹏 5250 反推 5.2 万 / 颗、7260 仅 4,200），
所以第二轮改方法：① 同一店铺 / 配置器里只差 CPU 的两个配置的差价；② 同一 CPU 至少 3 条带完整配置的成交价，由我们按部件库扣减后取中位。
上一轮线索带入「上一轮线索」列。

用法（在 backend 目录）：
    venv/bin/python scripts/build_domestic_cpu_round2.py [--round1 第一轮结果.xlsx] [--out 目录]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import load_workbook  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingPart  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from build_collection_packs import (COMMON_FORMAT, COMMON_LEVELS, CURRENCY, DEFAULT_OUT, LEVELS, PROMPT, TAX,  # noqa: E402
                                    TODAY, Pack, write_pack)

TARGETS = [
    ("CPU-KP5250", "鲲鹏 920 5250（48 核 2.6GHz）",
     "华为 TaiShan 200 2280 / 2480、华鲲振宇天宫、宝德 PR210K、长江计算 R220K 的京东自营 / 企业购 / 华为企业业务商城 SKU"),
    ("CPU-KP7260", "鲲鹏 920 7260（64 核 2.6GHz）",
     "同上；7260 多见于高配 SKU，可与同店铺 5250 配置对比（只差 CPU 型号）"),
    ("CPU-FT64", "飞腾 FT-2000+/64（64 核 2.2GHz）",
     "长城擎天 EF860 / DF720、浪潮 CS5260F、中科可控、宝德 PR210F 的电商 SKU 与政府采购成交"),
    ("CPU-S2500", "飞腾腾云 S2500（64 核 2.1GHz，可多路）",
     "长城擎天 EF860 双路 / 四路、浪潮 CS5280F、曙光 FT 系列的电商 SKU 与政府采购成交；上一轮东莞理工 88,500 元线索待打开原页"),
]
STATUSES = ["未开始", "已找到", "部分找到", "无结果"]
METHODS = ["配置差价", "整机成交价"]
STATUS_COL = "采集状态"


def round1_leads(path: Path) -> dict:
    if not path or not path.exists():
        return {}
    ws = load_workbook(path, read_only=True, data_only=True)["采集清单"]
    it = ws.iter_rows(values_only=True)
    head = next(it)
    ix = {k: i for i, k in enumerate(head)}
    out = {}
    for r in it:
        pn = r[ix["PN"]]
        if not pn:
            continue
        price, model, link = r[ix["整机价格"]], r[ix["整机型号"]], r[ix["来源链接"]]
        out[pn] = "；".join(x for x in [f"{model or '整机'} {price:,.0f} 元" if price else None, link] if x) or "无"
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round1", type=Path, default=DEFAULT_OUT / "1_部件价格采集_国产CPU与昇腾_结果_2026-11-18.xlsx")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    db = SessionLocal()
    ctx = build_context(db)
    usage = Counter(ctx.compute_device(d).get("cpu_pn") for d in db.query(ServerDevice).all())
    parts = {p.pn: p for p in db.query(ServerPricingPart).filter(ServerPricingPart.pn.in_([t[0] for t in TARGETS]))}
    leads = round1_leads(args.round1)
    rows = [[pn, "P1", desc, ctx.part_price(pn), usage.get(pn, 0), where, leads.get(pn, "无"), "未开始"]
            for pn, desc, where in TARGETS if pn in parts]
    db.close()

    headers = [
        ("PN", 14, False), ("优先级", 6, False), ("CPU", 26, False), ("当前计价单价", 11, False), ("影响设备数", 8, False),
        ("建议渠道", 40, False), ("上一轮线索", 36, False),
        (STATUS_COL, 9, True), ("方法", 10, True), ("整机型号", 20, True),
        ("配置A（完整）", 40, True), ("配置A价格", 11, True), ("配置B（完整）", 40, True), ("配置B价格", 11, True),
        ("成交单价", 11, True), ("成交数量", 7, True), ("成交配置（完整）", 40, True), ("是否含操作系统授权", 10, True),
        ("是否含税", 8, True), ("原币种", 7, True), ("价格日期", 11, True), ("来源等级", 6, True),
        ("来源链接", 34, True), ("证据文件", 24, True), ("备注", 34, True), ("采集人", 8, True), ("采集日期", 11, True),
    ]
    sections = [
        ("1 目的",
         "这 4 个国产 CPU 没有公开单价，现在按推算值计价，合计影响约 140 台设备。第一轮交回的单条整机成交价反推出来的 CPU 单价"
         "离散过大（同一型号相差 5 倍以上），因为信创项目整机价里混有操作系统、服务和项目溢价。第二轮只收下面两种价格，"
         "单价由我们算，你不需要换算。"),
        ("2 只收两种价格",
         "① 配置差价（首选）：同一店铺或同一官方配置器里，同一整机型号的两个配置，只有 CPU 不同（颗数不同，或型号不同），"
         "其他内存、硬盘、RAID、电源、操作系统都相同。「方法」选「配置差价」，配置 A、B 都写全并填各自价格。"
         "例：TaiShan 200 2280「1×5250 / 4×32GB / 2×960GB SSD」52,800 元，同店「2×5250 / 4×32GB / 2×960GB SSD」61,900 元。\n"
         "② 整机成交价：政府采购、高校、国企的成交 / 中标公告，写明整机型号、成交单价和完整配置（CPU 颗数、内存条数 × 容量、"
         "硬盘块数 × 容量 × 类型、RAID、电源、操作系统授权）。同一个 CPU 至少要 3 条不同项目的成交，少于 3 条的照填，"
         "采集状态选「部分找到」。每条成交一行，在表格末尾追加，PN 照抄。"),
        ("3 不收",
         "预算价、最高限价、只有总包金额的公告、只写最低要求不写实配的招标文件、台式机 / 存储整机、型号不一致（如 5250 与 5220、"
         "S2500 与 S5000C、FT-2000+/64 与 FT-2000/4）、厂商官网「询价」「0 元起」占位价。"),
        ("4 证据",
         "能截图就截图；不能截图时，保存原始 HTML 加网页文本存档（PDF 或 TXT）也算合格，在「证据文件」写清文件名。"
         "价格和配置都必须能在证据里找到。转载站可以用，但能找到原公告时以原公告为准；上一轮已验证的线索可以直接复用。"),
        COMMON_LEVELS,
        ("5 每个 PN 需要几条", "配置差价：1 组 A / B 级即可，2 组更好。整机成交价：至少 3 条（不同项目）。两种都找到时都填。"),
        COMMON_FORMAT,
        ("交付物", "回填后的工作簿（文件名加「_结果_采集日期」）和 evidence 文件夹。"),
    ]
    choices = {STATUS_COL: STATUSES, "方法": METHODS, "是否含操作系统授权": ["含", "不含", "未写明"], "是否含税": TAX,
               "原币种": CURRENCY, "来源等级": LEVELS}
    examples = [
        ["CPU-KP5250", "示例", None, None, None, None, None, "已找到", "配置差价", "华为 TaiShan 200 2280",
         "1×5250 / 4×32GB DDR4 / 2×960GB SATA SSD / 9560-8i 4GB / 2×900W / 无操作系统", 52800,
         "2×5250 / 4×32GB DDR4 / 2×960GB SATA SSD / 9560-8i 4GB / 2×900W / 无操作系统", 61900,
         None, None, None, "不含", "含税", "CNY", "2026-11-10", "B", "https://item.jd.com/xxxxxxxx.html",
         "KP5250_TaiShan2280_配置A.html；KP5250_TaiShan2280_配置B.html", "同一京东自营店两个 SKU", "智能体", TODAY],
        ["CPU-KP5250", "示例", None, None, None, None, None, "部分找到", "整机成交价", "华为 TaiShan 200 2280",
         None, None, None, None, 68500, 4, "2×5250 / 8×32GB DDR4 / 2×480GB SSD + 4×4TB SATA / 2GB RAID / 2×900W / 麒麟 V10 授权",
         "含", "含税", "CNY", "2026-06-18", "B", "http://www.ccgp.gov.cn/cggg/.../t2026xxxx.htm",
         "KP5250_某大学_成交公告.pdf", "成交公告附件报价明细第 3 行；本 PN 第 1 条成交", "智能体", TODAY],
    ]
    notes = [
        ("当前计价单价", "库里现在用的推算值，仅供参考"), ("上一轮线索", "第一轮找到的价格与链接，可复用或补全"),
        ("方法", "配置差价 / 整机成交价，见采集标准第 2 条"),
        ("配置A / 配置B", "配置差价用：两个配置都写全，只能 CPU 不同"),
        ("成交单价 / 成交数量 / 成交配置", "整机成交价用：每条成交一行，配置要写全"),
    ]
    checklist = ["配置差价的两个配置除 CPU 外完全相同，且来自同一店铺或同一配置器",
                 "整机成交价每条都有完整配置，同一 PN 不同项目", "型号与 PN 完全一致", "证据里能找到价格和配置"]
    pack = Pack("1b_国产CPU价格_第二轮.xlsx", "国产 CPU 价格第二轮（配置差价 / 多条成交）", sections[0][1], sections,
                headers, rows, choices, examples, notes, checklist,
                f"共 {len(rows)} 个 PN，均为 P1；老款 Intel（P2）停采，沿用估算价。",
                wrap=("CPU", "建议渠道", "上一轮线索", "配置A（完整）", "配置B（完整）", "成交配置（完整）", "备注"),
                money=("当前计价单价", "配置A价格", "配置B价格", "成交单价"), allow_append=True)
    write_pack(pack, args.out)
    prompt = PROMPT.format(file=pack.file, extra="", append="；同一 PN 找到多条记录时在表格末尾追加行，PN 照抄")
    (args.out / "1b_国产CPU价格_第二轮_任务说明.md").write_text(
        f"# {pack.title}：智能体任务说明\n\n把下面整段连同附件交给智能体。\n\n```text\n{prompt}\n```\n", encoding="utf-8")
    print(f"{pack.file}：{len(rows)} 行 → {args.out}")


if __name__ == "__main__":
    main()

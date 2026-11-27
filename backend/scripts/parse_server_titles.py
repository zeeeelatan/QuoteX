"""联想服务器商品标题批量解析 → 配置解析结果工作簿。

用法（在 backend 目录）：
    venv/bin/python scripts/parse_server_titles.py \
        [--wiki 知识库xlsx] [--mall 商城xlsx] [--out 输出xlsx]

读取设备库（server_device）中的联想型号做匹配；不写数据库。
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.server_pricing.config_parser import ModelIndex, parse_title  # noqa: E402

PILOT = BACKEND.parent / "pilot" / "整机价格采集"
DEFAULT_WIKI = PILOT / "联想知识库-服务器-20261117.xlsx"
DEFAULT_MALL = PILOT / "联想商城搜索_20261116.xlsx"
DEFAULT_OUT = PILOT / "配置解析结果_20261117.xlsx"

HEADER_FILL = PatternFill("solid", fgColor="DDEBF7")
WARN_FILL = PatternFill("solid", fgColor="FCE4D6")


def buy_id(url: str | None) -> str | None:
    m = re.search(r"/(?:pd|product)/([0-9A-Z]+?)(?:\.html|$)", url or "")
    return m.group(1) if m else None


def load_rows(wiki: Path, mall: Path) -> list[dict]:
    rows: list[dict] = []
    wb = load_workbook(wiki, read_only=True)
    ws = wb["商品原始表"]
    it = ws.iter_rows(values_only=True)
    head = next(it)
    for values in it:
        r = dict(zip(head, values))
        wid = str(r["商品编号"])
        rows.append({
            "source": "知识库配置页" if wid.startswith("doc-") else "知识库",
            "item_id": wid,
            "buy_id": buy_id(r.get("企业购链接")),
            "title": r["商品标题"],
            "price": r.get("参考价格"),
            "url": r.get("知识库链接"),
        })
    wb = load_workbook(mall, read_only=True)
    ws = wb["商城搜索表"]
    it = ws.iter_rows(values_only=True)
    head = next(it)
    for values in it:
        r = dict(zip(head, values))
        rows.append({
            "source": "商城搜索",
            "item_id": str(r["商品编号"]),
            "buy_id": str(r["商品编号"]),
            "title": r["商品标题"],
            "price": r.get("售价"),
            "url": r.get("详情链接"),
        })
    return rows


def mark_duplicates(rows: list[dict]) -> None:
    """同一企业购商品只保留一条：优先有价、其次知识库标准页。"""
    rank = {"知识库": 0, "商城搜索": 1, "知识库配置页": 2}
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        key = r["buy_id"] or r["item_id"]
        r["product_key"] = key
        groups[key].append(r)
    for members in groups.values():
        members.sort(key=lambda r: (r["price"] is None, rank[r["source"]]))
        price = next((m["price"] for m in members if m["price"] is not None), None)
        for i, m in enumerate(members):
            m["is_primary"] = i == 0
            m["product_price"] = price
            m["dup_count"] = len(members)


def load_library() -> tuple[ModelIndex, dict[int, ServerDevice]]:
    db = SessionLocal()
    try:
        devices = db.query(ServerDevice).filter(ServerDevice.manufacturer.like("%联想%")).all()
        db.expunge_all()
    finally:
        db.close()
    index = ModelIndex((d.id, d.model, d.alias) for d in devices)
    return index, {d.id: d for d in devices}


def style_sheet(ws, widths: dict[int, int] | None = None) -> None:
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(col)].width = (widths or {}).get(col, 14)


RESULT_HEAD = [
    "来源", "商品编号", "企业购编号", "是否主记录", "同商品条数", "商品标题", "参考价格", "商品价格(去重后)",
    "商品类型", "机型", "设备库匹配", "设备库型号", "设备库代际", "设备库模板",
    "CPU型号", "CPU系列", "CPU代际", "CPU档次", "CPU数量", "标称路数",
    "内存总GB", "内存条数", "单条GB", "硬盘明细", "硬盘数", "总容量TB",
    "RAID", "RAID级别", "GPU", "电源W", "电源数", "网口", "置信", "警告",
]


def result_row(r: dict, cfg, match: tuple, dev) -> list:
    cpu = cfg.cpu
    return [
        r["source"], r["item_id"], r["buy_id"], "是" if r["is_primary"] else "否", r["dup_count"],
        r["title"], r["price"], r["product_price"],
        cfg.kind, cfg.model, match[1] if cfg.kind == "整机" else None,
        dev.model if dev else None, dev.generation if dev else None, dev.template_id if dev else None,
        cpu.model if cpu else None, cpu.family if cpu else None,
        cpu.generation if cpu else None, cpu.tier if cpu else None,
        cpu.qty if cpu else None, cfg.declared_sockets,
        cfg.memory_total_gb, cfg.memory_dimms, cfg.memory_dimm_gb,
        cfg.disk_summary or None, cfg.disk_count or None, cfg.disk_total_tb or None,
        cfg.raid, cfg.raid_level, cfg.gpu_summary or None, cfg.psu_watts, cfg.psu_qty, cfg.nic,
        cfg.confidence, "；".join(cfg.warnings) or None,
    ]


SINGLE_SOCKET_FAMILIES = {"至强E", "至强6 6300", "奔腾", "酷睿"}


def generation_check(dev, cfgs, gens: Counter) -> str | None:
    """设备库代际 vs 标题主要 CPU 代际。库中 E 表示单路至强 E 平台，与至强E/奔腾/酷睿兼容。"""
    if not dev or not dev.generation or not gens:
        return None
    main_gen = gens.most_common(1)[0][0]
    if dev.generation == main_gen or dev.generation in gens:
        return "一致" if dev.generation == main_gen else f"部分一致（库 {dev.generation} / 标题以 {main_gen} 为主）"
    families = {c.cpu.family for c in cfgs if c.cpu}
    entry = all(f.startswith(tuple(SINGLE_SOCKET_FAMILIES)) for f in families)
    if (dev.generation == "E" or dev.cpu_sockets == 1) and entry:
        return "一致（单路入门平台）"
    if dev.generation == "FT64" and main_gen == "S5000C":
        return "一致（CPU 对照 2S|FT64 已指向 S5000C）"
    return f"不一致（库 {dev.generation} / 标题 {main_gen}）"


def top(counter: Counter, n: int = 3) -> str:
    return "；".join(f"{k}×{v}" for k, v in counter.most_common(n) if k)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki", type=Path, default=DEFAULT_WIKI)
    ap.add_argument("--mall", type=Path, default=DEFAULT_MALL)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    rows = load_rows(args.wiki, args.mall)
    mark_duplicates(rows)
    index, devices = load_library()

    parsed = []
    for r in rows:
        cfg = parse_title(r["title"])
        match = index.match(cfg.model) if cfg.kind == "整机" else (None, "")
        parsed.append((r, cfg, match, devices.get(match[0]) if match[0] else None))

    wb = Workbook()
    ws = wb.active
    ws.title = "解析结果"
    ws.append(RESULT_HEAD)
    for r, cfg, match, dev in parsed:
        ws.append(result_row(r, cfg, match, dev))
        if cfg.kind == "整机" and cfg.confidence != "高":
            ws.cell(ws.max_row, len(RESULT_HEAD) - 1).fill = WARN_FILL
    style_sheet(ws, {6: 60, 24: 30, 34: 40})

    primary = [p for p in parsed if p[0]["is_primary"] and p[1].kind == "整机"]
    by_model: dict[str, list] = defaultdict(list)
    for p in primary:
        by_model[p[1].model or "（未识别）"].append(p)

    ws = wb.create_sheet("机型汇总")
    ws.append([
        "机型", "商品数", "有价商品数", "价格最低", "价格中位", "价格最高",
        "设备库匹配", "设备库型号", "设备库代际", "设备库模板", "设备库档次",
        "标题CPU代际", "代际核对", "常见CPU", "CPU档次分布", "CPU数量分布",
        "内存中位GB", "常见内存", "常见硬盘配置", "常见RAID", "含GPU商品数",
    ])
    gen_rows = []
    for model, items in sorted(by_model.items(), key=lambda kv: -len(kv[1])):
        cfgs = [c for _, c, _, _ in items]
        match = items[0][2]
        dev = items[0][3]
        prices = [r["product_price"] for r, *_ in items if r["product_price"] is not None]
        gens = Counter(c.cpu.generation for c in cfgs if c.cpu)
        main_gen = gens.most_common(1)[0][0] if gens else None
        check = generation_check(dev, cfgs, gens)
        mems = [c.memory_total_gb for c in cfgs if c.memory_total_gb]
        row = [
            model, len(items), len(prices),
            min(prices) if prices else None,
            statistics.median(prices) if prices else None,
            max(prices) if prices else None,
            match[1], dev.model if dev else None, dev.generation if dev else None,
            dev.template_id if dev else None, dev.tier if dev else None,
            top(gens, 4), check,
            top(Counter(c.cpu.model for c in cfgs if c.cpu)),
            top(Counter(c.cpu.tier for c in cfgs if c.cpu)),
            top(Counter(f"{c.cpu.qty}颗" for c in cfgs if c.cpu)),
            statistics.median(mems) if mems else None,
            top(Counter(f"{c.memory_total_gb:g}G" for c in cfgs if c.memory_total_gb)),
            top(Counter(c.disk_summary for c in cfgs if c.disks)),
            top(Counter(c.raid for c in cfgs if c.raid)),
            sum(1 for c in cfgs if c.gpus),
        ]
        ws.append(row)
        if check and check.startswith(("不一致", "部分")):
            gen_rows.append(row)
            ws.cell(ws.max_row, 13).fill = WARN_FILL
    style_sheet(ws, {14: 30, 18: 24, 19: 40})

    ws = wb.create_sheet("库外机型")
    ws.append(["机型", "商品数", "有价商品数", "标题CPU代际", "常见CPU", "示例标题"])
    for model, items in sorted(by_model.items(), key=lambda kv: -len(kv[1])):
        if items[0][2][1] not in ("库外", "别名歧义", "无机型"):
            continue
        cfgs = [c for _, c, _, _ in items]
        ws.append([
            model, len(items), sum(1 for r, *_ in items if r["product_price"] is not None),
            top(Counter(c.cpu.generation for c in cfgs if c.cpu)),
            top(Counter(c.cpu.model for c in cfgs if c.cpu)),
            items[0][0]["title"],
        ])
    style_sheet(ws, {5: 30, 6: 80})

    ws = wb.create_sheet("统计")
    kinds = Counter(c.kind for _, c, _, _ in parsed)
    primary_kinds = Counter(c.kind for r, c, _, _ in parsed if r["is_primary"])
    whole = [p for p in parsed if p[1].kind == "整机"]
    ws.append(["项目", "全部记录", "去重后商品"])
    ws.append(["记录数", len(parsed), sum(1 for p in parsed if p[0]["is_primary"])])
    for k in sorted(kinds, key=lambda k: -kinds[k]):
        ws.append([f"商品类型：{k}", kinds[k], primary_kinds.get(k, 0)])
    ws.append([])
    ws.append(["整机识别", "全部记录", "去重后商品"])
    for label, fn in [
        ("机型", lambda c: c.model), ("CPU", lambda c: c.cpu),
        ("内存", lambda c: c.memory_total_gb), ("硬盘", lambda c: c.disks),
    ]:
        ws.append([f"识别出{label}", sum(1 for p in whole if fn(p[1])),
                   sum(1 for p in primary if fn(p[1]))])
    for conf in ("高", "中", "低"):
        ws.append([f"置信：{conf}", sum(1 for p in whole if p[1].confidence == conf),
                   sum(1 for p in primary if p[1].confidence == conf)])
    ws.append([])
    ws.append(["设备库匹配（去重后整机）", "商品数", "机型数"])
    match_counter = Counter(p[2][1] for p in primary)
    model_match = Counter(items[0][2][1] for items in by_model.values())
    for k in sorted(match_counter, key=lambda k: -match_counter[k]):
        ws.append([k, match_counter[k], model_match.get(k, 0)])
    ws.append([])
    ws.append(["代际核对（机型）", "机型数", ""])
    ws.append(["设备库代际与标题不一致或部分一致", len(gen_rows), ""])
    ws.append([])
    ws.append(["有价商品（去重后）", sum(1 for r, *_ in parsed if r["is_primary"] and r["product_price"] is not None), ""])
    ws.append(["其中整机", sum(1 for r, c, *_ in primary if r["product_price"] is not None), ""])
    style_sheet(ws, {1: 34, 2: 12, 3: 12})

    ws = wb.create_sheet("说明", 0)
    notes = [
        ("用途", "把联想知识库与商城商品标题解析为结构化配置，按企业购编号去重后匹配设备库型号，用于整机价校准与代际核实。"),
        ("数据来源", f"{args.wiki.name}（商品原始表）；{args.mall.name}（商城搜索表）"),
        ("解析器", "backend/app/server_pricing/config_parser.py；先剥离机型、显卡显存、阵列卡缓存、电源、网口、主频，再识别 CPU，最后分配内存与硬盘。"),
        ("去重规则", "同一企业购编号视为同一商品；主记录优先取有价记录，其次知识库标准页、商城、知识库配置页。「机型汇总」「库外机型」只统计主记录。"),
        ("CPU 代际", "与设备库/CPU 对照表一致：SKL/CL/ICX/SPR（含 EMR）/XEON6/AMD/AMD9/HYGON/FT64/S2500/S5000C（飞腾）/LS3B（龙芯）；设备库无对应代码的记为 ZX（兆芯）、CORE（酷睿）。至强 E 按发布时代归入 SKL/CL/ICX/SPR，设备库中的 E 视为单路至强 E 平台。"),
        ("CPU 档次", "铜牌/银牌/奔腾/酷睿/至强E 4 核→入门；金牌 5 系/至强E 6 核以上/至强6 6xxx 中低→标准；金牌 6 系/铂金→高配。"),
        ("硬盘类型", "标题写明 SSD/固态/SAS/SATA 时以标题为准；否则按容量推断：480G/960G/1.92T/3.84T 等为 SSD，600G/1.2T/2.4T 为 SAS，其余整 T 为 SATA。"),
        ("置信", "高：机型、CPU、内存、硬盘都识别且无未解析片段；中：机型和 CPU 识别；低：其余。标题未写 CPU 数量时按 1 颗并记警告，不降置信。"),
        ("代际核对", "「机型汇总」中设备库代际与标题主要 CPU 代际不一致的机型标橙，供阶段 4 核实代际与模板归属。"),
    ]
    ws.append(["项目", "说明"])
    for n in notes:
        ws.append(list(n))
    style_sheet(ws, {1: 14, 2: 110})
    for row in ws.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(args.out)
    print(f"已写出 {args.out}")
    print(f"记录 {len(parsed)}，去重后商品 {sum(1 for p in parsed if p[0]['is_primary'])}，"
          f"去重后整机 {len(primary)}，机型 {len(by_model)}，代际不一致机型 {len(gen_rows)}")
    print("设备库匹配（去重后整机）:", dict(match_counter))


if __name__ == "__main__":
    main()

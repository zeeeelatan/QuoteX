"""补齐已计价设备缺失的内存槽数、最大盘位（2026-11-17）。

只处理当前为空的字段，不改已有值：
1. 内存槽：先取人工核对值（MANUAL_MEM，多为「每颗 CPU / 每块内存板 × 数量」需换算的写法），
   再用本脚本的扩展规则从规格库原文读取（「Four DIMM sockets」「16 根内存」「内存插槽总数 96」等，
   共用提取器未覆盖的写法）。节点、卡式服务器按单节点计。
2. 盘位：规格原文写法差异大，全部人工逐条核对后录入（MANUAL_DRIVES）。口径为前置 + 后置的最大组合，
   不含 M.2、SD 卡；节点机按单节点计。
每台设备在 correction_note 记录取值依据。

用法（在 backend 目录）：
    venv/bin/python scripts/fill_server_specs.py          # 预览，不写库
    venv/bin/python scripts/fill_server_specs.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Iterable, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.engine import NO_CPU_CLASSES  # noqa: E402

TODAY = "2026-11-17"

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "six": 6, "eight": 8, "ten": 10, "twelve": 12, "sixteen": 16,
         "eighteen": 18, "twenty": 20, "twenty-four": 24, "thirty-two": 32, "forty-eight": 48, "sixty-four": 64}
NUM = r"(\d{1,3}|" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")"
MEM_PATTERNS = [
    re.compile(rf"(?<![A-Za-z0-9.]){NUM}\)?\s*(?:x|×|\*)?\s*(?:个|根|条|dual inline)?\s*(?:内存)?\s*(?:DDR\d?[\w\-]*\s*)?"
               rf"(?:\d{{3,4}}\s*MHz\s*)?(?:ECC\s*)?(?:FB-?\s*|fully buffered\s*)?(?:R|LR|U|SO-?)?DIMMs?(?![A-Za-z])", re.I),
    re.compile(rf"(?<![A-Za-z0-9.]){NUM}\s+(?:[\w\-]+\s+){{0,3}}?(?:DIMM|memory)\s+(?:slots|sockets|connectors)", re.I),
    re.compile(rf"(?<![A-Za-z0-9.]){NUM}\s*(?:个|根|条)\s*(?:DDR\d\s*)?(?:\d{{3,4}}\s*MHz\s*)?(?:内存|DIMM)", re.I),
    re.compile(rf"(?:内存插槽(?:总数|数量|数)?|Total DIMM slots|RAM slots total(?: \(available\))?|Memory\s*[—\-]*\s*Slots"
               rf"|DIMM slots|内存接口数量|DIMM\s*数量|maximum total of)\s*[:：]?\s*(?:最大可支持|最大支持|共)?\s*{NUM}", re.I),
    re.compile(rf"(?<![A-Za-z0-9.]){NUM}\s*(?:\*|x|×)\s*DDR\d[^；;。]{{0,40}}?(?:sockets|slots|插槽)", re.I),
]
MEM_SLOTS_ONLY = re.compile(rf"(?<![A-Za-z0-9.]){NUM}\s+slots\b", re.I)
MEM_FIELD = re.compile(r"memory|dimm|内存|RAM", re.I)
PER_CPU = re.compile(r"^[\s(（]{0,3}(?:通道|channels?|per\s+(?:cpu|processor|socket|channel|memory board)|每(?:颗|个)?\s*(?:CPU|处理器))", re.I)

MANUAL_MEM = {
    57: (4, "规格页：最大 64GB（4 个 16GB UDIMM）"),
    84: (4, "规格页：最大 32GB，单条 8GB UDIMM → 4 槽"),
    111: (8, "规格页：最大 32GB，FB-DIMM 单条 4GB → 8 槽"),
    116: (12, "规格页：可扩展至 48GB，FB-DIMM 单条 4GB → 12 槽"),
    1556: (4, "规格页：最大 32GB DDR3 UDIMM，单条 8GB → 4 槽"),
    205: (16, "内存扩展板最多 4 块 × 每板 4 个插槽"),
    206: (16, "内存扩展板最多 4 块 × 每板 4 个插槽"),
    1154: (40, "热插拔 RAID 内存卡匣 5 个 × 每个 8 槽（第 5 个用于冗余）"),
    1155: (64, "每颗处理器 8 个 DIMM 槽 × 8 路"),
    1801: (20, "规格页：双 CPU 时最大支持 20 条"),
    1874: (8, "规格页：DIMM 数量 8 根（主板 8DIMM）"),
    1980: (8, "规格页：Eight DIMM slots（每 CPU 4 槽）"),
    1992: (16, "规格页：每颗 CPU 最多 8 条 FB-DIMM × 2 路"),
    2000: (16, "规格页：每颗处理器 4 槽，合计 16 槽"),
    2001: (16, "规格页：每颗处理器 4 槽，合计 16 槽"),
    2002: (32, "规格页：每颗处理器 8 槽，合计 32 槽"),
}

MANUAL_DRIVES = {
    115: (2, "Maximum: Two SATA or two SAS drives"), 185: (5, "1 个热插拔硬盘模组，5 个硬盘接口"),
    190: (4, "4 × SAS / SATA / SCSI 热插拔硬盘"), 192: (6, "单机支持多达 6 块硬盘（2.5 寸）"),
    202: (5, "最大 5 块热插拔 SCSI 硬盘"), 203: (5, "最大 5 块热插拔 SAS / SCSI 硬盘"),
    205: (10, "最大 10 块热插拔 SCSI 硬盘"), 206: (10, "最大 10 块热插拔 SAS / SCSI 硬盘"),
    210: (6, "最大 6 个非热插拔硬盘架位"), 242: (4, "高达 4 个 2.5 英寸热插拔硬盘"),
    259: (44, "最大支持 44 块 2.5/3.5 寸热插拔硬盘"), 262: (33, "最大支持 33 块热插拔硬盘"),
    315: (26, "前置 24 NVMe + 后置 2 × 2.5 寸"), 383: (48, "48 × 2.5 寸 SAS/SATA"),
    450: (40, "24 前置 + 12 后置 + 4 内置"), 591: (2, "One or two internal SCSI drives"),
    616: (2, "Two 3.5-inch HDD bays"), 623: (2, "Two hot-swap 3.5-inch drive bays"),
    710: (3, "标准支持 3 个 3.5/2.5 英寸硬盘"), 727: (9, "8 个热插拔盘位 + 1 个内置 3.5 寸盘位"),
    752: (2, "每节点 2 × 2.5 寸"), 769: (10, "2 × 2.5 SATA + 8 × 2.5 SAS/SATA"),
    770: (20, "8 × 2.5 SAS/SATA + 12 × 2.5 NVMe"), 834: (12, "6 × 3.5 寸 或 12 × 2.5 寸"),
    913: (2, "2 SFF Drives in the front"), 975: (6, "6 × E3.S NVMe"), 1004: (6, "4 SFF + 2 选配"),
    1008: (8, "最多支持 8 块 SFF"), 1053: (24, "Up to (24) SFF with optional drive cages"),
    1056: (30, "24 + 6 SFF（含后置）"), 1058: (16, "16 × E3.S"), 1059: (25, "25 × SFF（同 DL380e Gen8）"),
    1060: (25, "25x SFF hot-plug"), 1061: (25, "25x SFF hot-plug"), 1085: (30, "24 + 6 SFF（含后置）"),
    1088: (16, "Up to 16 SFF or 6 LFF"), 1100: (30, "24 + 6 SFF"),
    1114: (24, "DL560 Gen10 最多 24 SFF（入门型号 8 SFF）"), 1127: (4, "4 × 146.8GB 1 英寸 Ultra320"),
    1166: (2, "M.2 × 2（卡式节点）"), 1209: (3, "每节点 3 LFF"), 1214: (4, "每节点 4 SFF"),
    1232: (2, "仅 M.2 启动盘 × 2"), 1275: (6, "up to six 1-inch hot-plug SCSI"),
    1350: (8, "Up to (8) 2.5 / 3.5 寸"), 1358: (8, "2.5 寸 up to 8 SAS"),
    1387: (32, "T620 最多 32 × 2.5 寸 或 12 × 3.5 寸（公开资料）"), 1397: (8, "Up to 8 × E3.S"),
    1430: (5, "最高支持前部 5 个 SFF"), 1439: (12, "前置 10 SFF + 后置 2 SFF"),
    1445: (27, "前 24 SFF + 后 3 LFF"), 1447: (26, "前 24 LFF + 后 2 SFF"),
    1449: (44, "前 24 LFF + 后 12 + 4 + 4"), 1464: (31, "前 25 SFF + 后 2 LFF + 4 SFF"),
    1479: (24, "24 块 2.5/3.5 寸"), 1481: (24, "24 块 2.5/3.5 寸"), 1488: (27, "前 25 SFF + 后 2 SFF"),
    1491: (5, "5 个小尺寸热插拔硬盘"), 1500: (16, "内置 7 LFF + 1 SFF，前面板 8 SFF"),
    1526: (2, "2 个热插拔硬盘位"), 1532: (12, "8 个硬盘位，最大扩展至 12 块"),
    1582: (26, "前 24 SFF + 后 2 SFF"), 1682: (2, "支持两块 IDE 硬盘"), 1686: (2, "2 个 SATA 或 ATA 硬盘"),
    1835: (5, "支持 5 块 IDE / SATA / SCSI 硬盘"), 1979: (2, "One or two FC-AL disk drives"),
    1980: (2, "Up to two Ultra320 SCSI"), 1986: (2, "Up to two 2.5-inch"), 1992: (4, "Four SAS / SATA 2.5 inch"),
    1994: (4, "Up to four per blade"), 2118: (3, "每节点 3 × 3.5 寸"), 2119: (4, "每节点 4 × 2.5 寸"),
    2120: (6, "每节点 6 × 2.5 寸"), 2121: (6, "每节点 4 NVMe + 2 SATA"), 2122: (6, "每节点 6 × 2.5 寸"),
    2123: (4, "每节点 4 × 2.5 寸"), 2124: (6, "每节点 2 + 4 × 2.5 寸"), 2125: (8, "每节点 6 × 3.5 寸 + 2 后置"),
    2127: (3, "3 × E1.S"), 2128: (2, "2 × 2.5 寸 NVMe"), 2129: (2, "2 × 2.5 寸 NVMe"),
    2216: (10, "8 SAS/SATA + 2 SATA/NVMe"), 2218: (2, "2 × 2.5 寸 NVMe"), 2249: (3, "每节点 3 × 3.5 寸"),
    2250: (3, "每节点 3 × 3.5 寸"), 2251: (3, "每节点 3 × 3.5 寸"), 2252: (3, "每节点 3 × 3.5 寸"),
    2253: (3, "每节点 3 × 3.5 寸"), 2254: (3, "每节点 3 × 3.5 寸"), 2255: (3, "每节点 3 × 3.5 寸"),
    2256: (3, "每节点 3 × 3.5 寸"), 2257: (3, "每节点 3 × 3.5 寸"), 2313: (6, "4 × 3.5 寸 + 2 × 2.5 寸"),
    2364: (12, "最多支持 12 个 2.5/3.5 寸"),
}


def _num(token: str) -> Optional[int]:
    t = token.strip().lower()
    return int(t) if t.isdigit() else WORDS.get(t)


def mem_slots_from(fields: Iterable[Tuple[str, str]]) -> Optional[Tuple[int, str]]:
    best = None
    for name, raw in fields:
        value = f"{name}：" + re.sub(r"\s+", " ", raw or "")
        if not MEM_FIELD.search(value):
            continue
        rxs = MEM_PATTERNS + ([MEM_SLOTS_ONLY] if MEM_FIELD.search(name or "") else [])
        for rx in rxs:
            for m in rx.finditer(value):
                n = _num(m.group(1))
                if n is None or not 1 <= n <= 192 or PER_CPU.search(value[m.end():m.end() + 20]):
                    continue
                if best is None or n > best[0]:
                    a, b = max(0, m.start() - 15), min(len(value), m.end() + 15)
                    best = (n, f"{name}: …{value[a:b]}…")
    return best


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        ctx = build_context(db)
        stats, changed = Counter(), []
        for dev in db.query(ServerDevice).order_by(ServerDevice.id):
            if (dev.memory_slots and dev.max_drives) or dev.machine_class in NO_CPU_CLASSES:
                continue
            before = ctx.compute_device(dev)
            if before["price_status"] != "已计价":
                continue
            notes = []
            if not dev.memory_slots:
                got = MANUAL_MEM.get(dev.id)
                if got is None and dev.spec_product_id:
                    fields = db.execute(text("select field_name, field_value from device_spec_field "
                                             "where product_id=:p order by sort_order"), {"p": dev.spec_product_id}).all()
                    got = mem_slots_from(fields)
                if got:
                    dev.memory_slots = got[0]
                    notes.append(f"内存槽 {got[0]}（{got[1][:80]}）")
                    stats["内存槽"] += 1
                else:
                    stats["内存槽仍缺"] += 1
            if not dev.max_drives:
                got = MANUAL_DRIVES.get(dev.id)
                if got:
                    dev.max_drives = got[0]
                    notes.append(f"盘位 {got[0]}（{got[1]}）")
                    stats["盘位"] += 1
                else:
                    stats["盘位仍缺"] += 1
            if not notes:
                continue
            note = f"{TODAY} 规格补全：" + "；".join(notes)
            dev.correction_note = f"{dev.correction_note}；{note}" if dev.correction_note else note
            db.flush()
            after = ctx.compute_device(dev)
            changed.append((dev, before["reference_price"], after["reference_price"], notes, after["warnings"]))

        for dev, p0, p1, notes, warns in changed:
            warn = f"｜！{'；'.join(warns)}" if warns else ""
            print(f"{dev.id:5} {dev.manufacturer[:10]} {dev.model[:26]}｜{dev.template_id}｜"
                  f"{p0:,.0f} → {p1:,.0f}｜{'；'.join(notes)}{warn}")
        print("\n" + "，".join(f"{k} {v}" for k, v in stats.items()))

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

"""规格补充表（pilot/模板重建/规格补充表_*.csv）读取。

规格库查不到或规格页缺项的机型，按厂商公开资料与型号规则人工补充结构参数；
空单元格表示不补，沿用规格页或库值。
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, Optional

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = ROOT / "pilot" / "模板重建" / "规格补充表_20261117.csv"

FACT_COLUMNS = (("form", "形态", str), ("rack_units", "U数", float), ("cpu_sockets", "路数", int),
                ("memory_slots", "内存槽", int), ("max_drives", "盘位", int), ("ddr", "内存代际", int))


def load_supplement(path: Path = DEFAULT_CSV) -> Dict[int, dict]:
    with path.open(encoding="utf-8") as f:
        return {int(r["ID"]): {k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)}


def has_structure(row: Optional[dict]) -> bool:
    return bool(row) and any(row[col] for _, col, _ in FACT_COLUMNS)


def apply_facts(facts, row: dict):
    """用补充表覆盖规格提取值，返回覆盖了的字段名。"""
    used = []
    for attr, col, cast in FACT_COLUMNS:
        if row[col]:
            setattr(facts, attr, cast(row[col]))
            facts.evidence[col] = f"规格补充表：{row['说明']}"
            used.append(col)
    return used

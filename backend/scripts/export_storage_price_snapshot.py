"""导出全库在用存储设备的标配 / 满配测算价快照，用于改造前后逐台对比。

用法：
    python scripts/export_storage_price_snapshot.py <输出.csv>
    python scripts/export_storage_price_snapshot.py --diff <改前.csv> <改后.csv> <差异.csv>
"""
from __future__ import annotations

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FIELDS = [
    "id", "standard_id", "manufacturer", "model", "template_id", "price_source",
    "standard_exact", "standard_price", "full_exact", "full_price",
    "base_price", "generic_price", "formula_error",
]
COMPARE = ["price_source", "standard_exact", "standard_price", "full_exact", "full_price",
           "base_price", "generic_price", "formula_error"]
# D-069 取价来源改名：型号 BOM -> 配置器，口径不变
LABEL_RENAMES = {"型号BOM": "配置器", "模板（型号BOM未配齐）": "模板（配置器未配齐）"}


def snapshot(path: str) -> int:
    from app.database import SessionLocal
    from app.models.storage_pricing import StorageDevice
    from app.storage_pricing.engine import load_storage_context

    db = SessionLocal()
    try:
        ctx = load_storage_context(db)
        rows = []
        devices = (
            db.query(StorageDevice)
            .filter(StorageDevice.is_archived == False)  # noqa: E712
            .order_by(StorageDevice.id)
            .all()
        )
        for d in devices:
            res = ctx.compute_device(d)
            subs = [ln.get("full_subtotal") for ln in res.get("bom_lines") or []]
            full_exact = None if res.get("standard_price") is None or any(s is None for s in subs) else round(sum(subs), 2)
            row = {k: res.get(k) for k in FIELDS}
            row["full_exact"] = full_exact
            rows.append(row)
    finally:
        db.close()
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def diff(before: str, after: str, out: str) -> int:
    def load(p):
        with open(p, encoding="utf-8-sig") as fh:
            return {r["id"]: r for r in csv.DictReader(fh)}

    a, b = load(before), load(after)
    rows = []
    renamed = 0
    for did in sorted(set(a) | set(b), key=lambda x: int(x)):
        ra, rb = a.get(did), b.get(did)
        if ra is None or rb is None:
            rows.append({"id": did, "field": "存在性", "before": bool(ra), "after": bool(rb)})
            continue
        src = ra.get("price_source") or ""
        if src in LABEL_RENAMES and rb.get("price_source") == LABEL_RENAMES[src]:
            renamed += 1
            ra = {**ra, "price_source": LABEL_RENAMES[src]}
        for k in COMPARE:
            if (ra.get(k) or "") != (rb.get(k) or ""):
                rows.append({"id": did, "standard_id": ra["standard_id"], "model": ra["model"],
                             "field": k, "before": ra.get(k), "after": rb.get(k)})
    with open(out, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["id", "standard_id", "model", "field", "before", "after"])
        w.writeheader()
        w.writerows(rows)
    print(f"改前 {len(a)} 台，改后 {len(b)} 台，取价来源仅改名 {renamed} 台，差异 {len(rows)} 项 -> {out}")
    return len(rows)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--diff"]:
        sys.exit(1 if diff(*sys.argv[2:5]) else 0)
    print(f"导出 {snapshot(sys.argv[1])} 台 -> {sys.argv[1]}")

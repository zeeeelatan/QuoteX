#!/usr/bin/env python3
"""存储两层改造验收：导出全库在用设备的标配/满配新品价与备件价快照，并对比改造前后。

只读，不写库。

用法：
    backend/venv/bin/python backend/scripts/storage_price_snapshot_20261211.py snapshot --out before.json
    backend/venv/bin/python backend/scripts/storage_price_snapshot_20261211.py compare before.json after.json --xlsx 对比.xlsx
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models.storage_pricing import StorageDevice  # noqa: E402
from app.pricing_formula import FormulaError  # noqa: E402
from app.storage_pricing.engine import load_storage_context  # noqa: E402

PRICE_KEYS = ("standard_price", "full_price", "standard_spare", "full_spare")


def _spare_unit(ctx, pn: str) -> Optional[float]:
    part = ctx.parts.get(pn)
    if part is None:
        return None
    try:
        val = ctx.symbols.eval_cell(part.spare_formula, part.spare_value)
    except FormulaError:
        return None
    if val is None:
        return None
    return val * ctx.symbols.conversion(getattr(part, "spare_nature", None))


def _spare_totals(ctx, lines: List[Dict[str, Any]]):
    if not lines:
        return None, None
    std = full = 0.0
    for ln in lines:
        unit = _spare_unit(ctx, ln["pn"])
        if unit is None:
            return None, None
        coef = float(ln.get("brand_coef") or 1.0)
        std += unit * float(ln["qty"]) * coef
        full += unit * float(ln["full_qty"]) * coef
    return int(round(std / 100.0) * 100), int(round(full / 100.0) * 100)


def take_snapshot(db) -> Dict[str, Dict[str, Any]]:
    ctx = load_storage_context(db)
    out: Dict[str, Dict[str, Any]] = {}
    devices = (
        db.query(StorageDevice)
        .filter(StorageDevice.is_archived == False)  # noqa: E712
        .order_by(StorageDevice.seq_no, StorageDevice.id)
        .all()
    )
    for d in devices:
        res = ctx.compute_device(d)
        lines = res.get("bom_lines") or []
        std_spare, full_spare = _spare_totals(ctx, lines)
        out[d.standard_id] = {
            "manufacturer": d.manufacturer,
            "model": d.model,
            "template_id": d.template_id,
            "bom_source": res.get("bom_source"),
            "price_source": res.get("price_source"),
            "standard_price": res.get("standard_price"),
            "full_price": res.get("full_price"),
            "standard_spare": std_spare,
            "full_spare": full_spare,
            "error": res.get("formula_error"),
            "bom": [[ln["pn"], ln["qty"], ln["full_qty"]] for ln in lines],
        }
    return out


def _source(snap: Dict[str, Any]) -> Optional[str]:
    if not snap:
        return None
    if snap.get("price_source"):
        return snap["price_source"]
    return {"device_bom": "型号BOM", "template": "模板"}.get(snap.get("bom_source"), "未定价")


def _reason(old: Dict[str, Any], new: Dict[str, Any], split_pns: set) -> str:
    reasons = []
    old_pns = {r[0] for r in old.get("bom") or []}
    new_pns = {r[0] for r in new.get("bom") or []}
    if old.get("bom_source") == "device_bom":
        sto = sorted(p for p in old_pns if p.startswith("STO-"))
        if sto:
            reasons.append("型号BOM清空STO-行：" + "、".join(sto))
        split = sorted(old_pns & split_pns)
        if split:
            reasons.append("整机件拆分：" + "、".join(split))
    if _source(old) != _source(new):
        reasons.append(f"取价来源 {_source(old)} → {_source(new)}")
    if not reasons and old_pns != new_pns:
        reasons.append("BOM 行变化")
    return "；".join(reasons) or "未识别原因"


def compare(before: Dict[str, Any], after: Dict[str, Any], split_pns: set) -> List[Dict[str, Any]]:
    rows = []
    for sid in sorted(set(before) | set(after)):
        old = before.get(sid) or {}
        new = after.get(sid) or {}
        changed_price = any(old.get(k) != new.get(k) for k in PRICE_KEYS)
        changed_bom = old.get("bom") != new.get("bom")
        if not (changed_price or changed_bom):
            continue
        row = {
            "standard_id": sid,
            "manufacturer": new.get("manufacturer") or old.get("manufacturer"),
            "model": new.get("model") or old.get("model"),
            "reason": _reason(old, new, split_pns),
            "old_source": _source(old),
            "new_source": _source(new),
            "price_changed": changed_price,
        }
        for k in PRICE_KEYS:
            row[f"old_{k}"] = old.get(k)
            row[f"new_{k}"] = new.get(k)
            o, n = old.get(k), new.get(k)
            row[f"delta_{k}"] = (n - o) if (o is not None and n is not None) else None
        row["old_bom"] = "，".join(f"{p}×{q:g}/{f:g}" for p, q, f in old.get("bom") or [])
        row["new_bom"] = "，".join(f"{p}×{q:g}/{f:g}" for p, q, f in new.get("bom") or [])
        rows.append(row)
    return rows


def write_xlsx(rows: List[Dict[str, Any]], path: Path, summary: List[List[Any]]) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    ws.title = "受影响型号"
    header = [
        ("standard_id", "设备ID"), ("manufacturer", "厂商"), ("model", "型号"), ("reason", "改动原因"),
        ("old_source", "旧取价来源"), ("new_source", "新取价来源"),
        ("old_standard_price", "旧标配新品价"), ("new_standard_price", "新标配新品价"), ("delta_standard_price", "标配差额"),
        ("old_full_price", "旧满配新品价"), ("new_full_price", "新满配新品价"), ("delta_full_price", "满配差额"),
        ("old_standard_spare", "旧标配备件价"), ("new_standard_spare", "新标配备件价"), ("delta_standard_spare", "标配备件差额"),
        ("old_full_spare", "旧满配备件价"), ("new_full_spare", "新满配备件价"), ("delta_full_spare", "满配备件差额"),
        ("old_bom", "旧BOM（PN×标配/满配）"), ("new_bom", "新BOM（PN×标配/满配）"),
    ]
    ws.append([h for _, h in header])
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append([r.get(k) for k, _ in header])
    ws.freeze_panes = "G2"
    for col, width in zip("ABCDEFGHIJKLMNOPQRST", (12, 22, 22, 50, 20, 20, 14, 14, 12, 14, 14, 12, 14, 14, 12, 14, 14, 12, 80, 80)):
        ws.column_dimensions[col].width = width
    ws2 = wb.create_sheet("摘要")
    for line in summary:
        ws2.append(line)
    ws2.column_dimensions["A"].width = 40
    ws2.column_dimensions["B"].width = 20
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--out", required=True)
    c = sub.add_parser("compare")
    c.add_argument("before")
    c.add_argument("after")
    c.add_argument("--xlsx")
    c.add_argument("--split-pns", default="", help="被拆分的整机件 PN，逗号分隔")
    args = ap.parse_args()

    if args.cmd == "snapshot":
        db = SessionLocal()
        try:
            snap = take_snapshot(db)
        finally:
            db.close()
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
        priced = sum(1 for v in snap.values() if v["standard_price"] is not None)
        spare = sum(1 for v in snap.values() if v["standard_spare"] is not None)
        print(f"在用设备 {len(snap)} 台，有新品价 {priced} 台，有备件价 {spare} 台 → {args.out}")
        return

    before = json.loads(Path(args.before).read_text(encoding="utf-8"))
    after = json.loads(Path(args.after).read_text(encoding="utf-8"))
    split_pns = {p.strip() for p in args.split_pns.split(",") if p.strip()}
    rows = compare(before, after, split_pns)
    price_rows = [r for r in rows if r["price_changed"]]
    expected = [r for r in rows if r["reason"].startswith(("型号BOM", "整机件"))]
    unexpected = [r for r in price_rows if not r["reason"].startswith(("型号BOM", "整机件"))]
    summary = [
        ["改造前在用设备", len(before)],
        ["改造后在用设备", len(after)],
        ["BOM 或价格有变化的设备", len(rows)],
        ["其中价格有变化", len(price_rows)],
        ["其中属于第4、5条（整机拆分/清空STO-行）", len(expected)],
        ["未受第4、5条影响却有价格差异（必须为0）", len(unexpected)],
    ]
    for line in summary:
        print(f"{line[0]}：{line[1]}")
    for r in unexpected[:20]:
        print("  意外差异", r["standard_id"], r["model"], r["reason"])
    if args.xlsx:
        write_xlsx(rows, Path(args.xlsx), summary)
        print(f"对比 Excel → {args.xlsx}")


if __name__ == "__main__":
    main()

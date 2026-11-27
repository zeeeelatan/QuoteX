"""采集包 5（机框刀箱与小型机）规格写库：高度 U、盘位数、槽位或节点数。

核实子类已由 build_special_models.py 落到模板与机型类别，这里只写规格字段：
- A / B 级来源覆盖库内值；C 级只补空值；
- 「槽位或节点数」写 node_slots（不参与计价），「盘位数」写 max_drives（按规格计量的模板会据此算硬盘行）；
- 预览列出每个字段变化，以及每台设备写入前后的标准配置价，确认后加 --apply。可重复运行。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

RESULT = (Path(__file__).resolve().parents[2] / "pilot" / "采集任务_20261118"
          / "5_机框刀箱与小型机参考价采集_结果_2026-11-18.xlsx")
FIELDS = {"高度U": "rack_units", "盘位数": "max_drives", "槽位或节点数": "node_slots"}
NOTE = "采集包 5 规格（2026-11-18）"


def plan(db, df):
    devs = {d.id: d for d in db.query(ServerDevice).filter(ServerDevice.id.in_([int(i) for i in df["ID"]]))}
    changes, missing = [], []
    for _, r in df.iterrows():
        d = devs.get(int(r["ID"]))
        if d is None:
            missing.append(int(r["ID"]))
            continue
        level = str(r["来源等级"] or "").strip()
        for col, field in FIELDS.items():
            new = r[col]
            if pd.isna(new) or new <= 0:
                continue
            old = getattr(d, field)
            if old is not None and float(old) == float(new):
                continue
            if level == "C" and old is not None:
                continue
            if level not in ("A", "B", "C"):
                continue
            changes.append((d, field, old, float(new), level))
    return changes, missing


def prices(db):
    ctx = build_context(db)
    return {d.id: ctx.compute_device(d) for d in db.query(ServerDevice).all()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    df = pd.read_excel(RESULT, sheet_name="采集清单")
    db = SessionLocal()
    try:
        before = prices(db)
        changes, missing = plan(db, df)
        if missing:
            print(f"库内不存在的 ID：{missing}")
        for d, field, old, new, level in changes:
            print(f"  {d.id:>5} {d.standard_id:<14} {d.model[:34]:<34} {field:<11} {old!s:>6} → {new:g}（{level}）")
            setattr(d, field, new)
        touched = {d.id: d for d, *_ in changes}
        for d in touched.values():
            if NOTE not in (d.correction_note or ""):
                d.correction_note = f"{d.correction_note}；{NOTE}" if d.correction_note else NOTE
        db.flush()
        after = prices(db)
        keys = ("reference_price", "full_price", "price_status")
        moved = [(i, before[i], after[i]) for i in before
                 if tuple(before[i].get(k) for k in keys) != tuple(after[i].get(k) for k in keys)]
        print(f"\n字段变化 {len(changes)} 处 / {len(touched)} 台；价格变化 {len(moved)} 台")
        for i, b, a in moved:
            d = db.get(ServerDevice, i)
            print(f"  {i:>5} {d.model[:34]:<34} {d.template_id or '':<14} 标准 {b.get('reference_price')} → "
                  f"{a.get('reference_price')}  满配 {b.get('full_price')} → {a.get('full_price')}"
                  f"  {b.get('price_status')} → {a.get('price_status')}")
        if args.apply:
            db.commit()
            print("已写入")
        else:
            db.rollback()
            print("预览完成（未写入），加 --apply 写入")
    finally:
        db.close()


if __name__ == "__main__":
    main()

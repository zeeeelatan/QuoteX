#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对等厂商同型号规格字段并集对齐（只增不删）。

默认：华为/HUAWEI ↔ 超聚变/XFusion，device_category=主机。

  python scripts/sync_peer_device_specs.py           # dry-run
  python scripts/sync_peer_device_specs.py --apply   # 写入
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import text  # noqa: E402
from app.database import SessionLocal  # noqa: E402

EXTRACTED = {
    "已提取",
    "已提取-厂商归档",
    "已提取-经销商",
    "已提取-历史快照",
    "已提取-媒体",
}
RANK = {
    "已提取": 1,
    "已提取-媒体": 2,
    "已提取-历史快照": 3,
    "已提取-经销商": 4,
    "已提取-厂商归档": 5,
}

META_FILL = ("pdf_filename", "page_url", "site", "channel_type", "channel_note")

PeerKey = Tuple[str, str]  # (section, field_name)


def clip255(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    return s if len(s) <= 255 else s[:255]


def load_products(db, mfr_a: str, mfr_b: str, category: str) -> List[Dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT id, manufacturer, model, series, collection_result, channel_type,
                   channel_note, site, page_url, pdf_filename, field_count, batch
            FROM device_spec_product
            WHERE device_category = :cat
              AND (manufacturer = :a OR manufacturer = :b)
            ORDER BY model, manufacturer
            """
        ),
        {"cat": category, "a": mfr_a, "b": mfr_b},
    ).mappings()
    return [dict(r) for r in rows]


def field_map(db, product_id: int) -> Dict[PeerKey, Dict[str, Any]]:
    out: Dict[PeerKey, Dict[str, Any]] = {}
    for r in db.execute(
        text(
            """
            SELECT id, section, field_name, field_value, sort_order
            FROM device_spec_field WHERE product_id = :p
            ORDER BY sort_order, id
            """
        ),
        {"p": product_id},
    ).mappings():
        key = (r["section"] or "", r["field_name"] or "")
        out[key] = dict(r)
    return out


def max_sort(fields: Dict[PeerKey, Dict[str, Any]]) -> int:
    if not fields:
        return -1
    return max(int(f.get("sort_order") or 0) for f in fields.values())


def better_result(src: str, dst: str) -> Optional[str]:
    """若 dst 应升级为 src，返回新值；否则 None。"""
    src = src or ""
    dst = dst or ""
    if not src or src == dst:
        return None
    if dst == "无官方规格页" and src in EXTRACTED:
        return src
    if not dst and src:
        return src
    if src in EXTRACTED and dst in EXTRACTED and RANK.get(src, 0) > RANK.get(dst, 0):
        return src
    return None


def append_align_note(existing: Optional[str], peer_mfr: str, model: str) -> str:
    tag = f"与对端 {peer_mfr} {model} 规格已对齐"
    cur = (existing or "").strip()
    if tag in cur:
        return clip255(cur) or tag
    if not cur:
        return clip255(tag) or tag
    return clip255(f"{cur}；{tag}") or tag


def plan_pair(db, a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    fa, fb = field_map(db, a["id"]), field_map(db, b["id"])
    only_a = set(fa) - set(fb)
    only_b = set(fb) - set(fa)
    both = set(fa) & set(fb)
    value_diffs = []
    for k in sorted(both):
        va = (fa[k].get("field_value") or "").strip()
        vb = (fb[k].get("field_value") or "").strip()
        if va != vb:
            value_diffs.append(
                {
                    "key": k,
                    "a": va[:120],
                    "b": vb[:120],
                }
            )

    insert_to_b = [
        {
            "section": k[0] or None,
            "field_name": k[1] or "",
            "field_value": fa[k].get("field_value") or "",
        }
        for k in sorted(only_a)
    ]
    insert_to_a = [
        {
            "section": k[0] or None,
            "field_name": k[1] or "",
            "field_value": fb[k].get("field_value") or "",
        }
        for k in sorted(only_b)
    ]

    result_a = better_result(b["collection_result"] or "", a["collection_result"] or "")
    result_b = better_result(a["collection_result"] or "", b["collection_result"] or "")

    meta_a: Dict[str, Any] = {}
    meta_b: Dict[str, Any] = {}
    for col in META_FILL:
        if col == "channel_note":
            continue
        va, vb = a.get(col), b.get(col)
        if vb and not va:
            meta_a[col] = vb
        if va and not vb:
            meta_b[col] = va

    # always refresh align note when there is something to sync or both already extracted
    need_note = bool(insert_to_a or insert_to_b or result_a or result_b or value_diffs)
    if need_note or (a.get("field_count") or 0) > 0 or (b.get("field_count") or 0) > 0:
        if insert_to_a or insert_to_b or result_a or result_b:
            meta_a["channel_note"] = append_align_note(
                a.get("channel_note"), b["manufacturer"], a["model"]
            )
            meta_b["channel_note"] = append_align_note(
                b.get("channel_note"), a["manufacturer"], b["model"]
            )

    return {
        "model": a["model"],
        "a": a,
        "b": b,
        "only_a": len(only_a),
        "only_b": len(only_b),
        "value_diffs": value_diffs,
        "insert_to_a": insert_to_a,
        "insert_to_b": insert_to_b,
        "result_a": result_a,
        "result_b": result_b,
        "meta_a": meta_a,
        "meta_b": meta_b,
        "max_sort_a": max_sort(fa),
        "max_sort_b": max_sort(fb),
    }


def apply_pair(db, plan: Dict[str, Any]) -> None:
    a, b = plan["a"], plan["b"]

    def insert_fields(pid: int, start_sort: int, rows: List[Dict[str, Any]]) -> int:
        sort = start_sort
        for row in rows:
            sort += 1
            db.execute(
                text(
                    """
                    INSERT INTO device_spec_field
                      (product_id, section, field_name, field_value, sort_order)
                    VALUES (:p, :s, :n, :v, :o)
                    """
                ),
                {
                    "p": pid,
                    "s": row["section"] or "",
                    "n": row["field_name"] or "",
                    "v": row["field_value"] if row["field_value"] is not None else "",
                    "o": sort,
                },
            )
        return sort

    if plan["insert_to_a"]:
        insert_fields(a["id"], plan["max_sort_a"], plan["insert_to_a"])
    if plan["insert_to_b"]:
        insert_fields(b["id"], plan["max_sort_b"], plan["insert_to_b"])

    def update_product(pid: int, result: Optional[str], meta: Dict[str, Any]) -> None:
        updates: Dict[str, Any] = {}
        if result:
            updates["collection_result"] = result
        updates.update(meta)
        cnt = db.execute(
            text("SELECT count(*) FROM device_spec_field WHERE product_id=:p"),
            {"p": pid},
        ).scalar()
        updates["field_count"] = cnt
        if not updates:
            return
        sets = ", ".join(f"{k}=:{k}" for k in updates)
        updates["id"] = pid
        db.execute(
            text(f"UPDATE device_spec_product SET {sets}, updated_at=NOW() WHERE id=:id"),
            updates,
        )

    update_product(a["id"], plan["result_a"], plan["meta_a"])
    update_product(b["id"], plan["result_b"], plan["meta_b"])


def main() -> int:
    ap = argparse.ArgumentParser(description="对等厂商同型号规格并集对齐")
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认 dry-run）")
    ap.add_argument("--mfr-a", default="华为/HUAWEI")
    ap.add_argument("--mfr-b", default="超聚变/XFusion")
    ap.add_argument("--category", default="主机")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        products = load_products(db, args.mfr_a, args.mfr_b, args.category)
        by_model: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for p in products:
            by_model.setdefault(p["model"], {})[p["manufacturer"]] = p

        plans = []
        missing_peer = []
        for model, mfrs in sorted(by_model.items()):
            a = mfrs.get(args.mfr_a)
            b = mfrs.get(args.mfr_b)
            if not a or not b:
                missing_peer.append((model, list(mfrs.keys())))
                continue
            plans.append(plan_pair(db, a, b))

        conflicts = [p for p in plans if p["value_diffs"]]
        actionable = [
            p
            for p in plans
            if p["insert_to_a"]
            or p["insert_to_b"]
            or p["result_a"]
            or p["result_b"]
            or p["meta_a"]
            or p["meta_b"]
        ]

        print(f"对等厂商: {args.mfr_a} ↔ {args.mfr_b} | 分类={args.category}")
        print(f"同型号对数: {len(plans)} | 仅单边: {len(missing_peer)}")
        if missing_peer:
            for model, ms in missing_peer[:10]:
                print(f"  单边跳过 {model}: {ms}")

        if conflicts:
            print(f"\n同键异值冲突 {len(conflicts)} 对 — 按规则停止，不写入：")
            for p in conflicts:
                print(f"  {p['model']}:")
                for d in p["value_diffs"][:5]:
                    print(f"    {d['key']}: A={d['a']!r} | B={d['b']!r}")
            return 2

        print("\n对齐计划:")
        for p in plans:
            ins_a, ins_b = len(p["insert_to_a"]), len(p["insert_to_b"])
            ra, rb = p["result_a"], p["result_b"]
            mark = ""
            if ins_a or ins_b or ra or rb:
                mark = " *"
            print(
                f"  {p['model']}: "
                f"{args.mfr_a}#{p['a']['id']}({p['a']['field_count']}f/{p['a']['collection_result']}) "
                f"←+{ins_a} "
                f"| {args.mfr_b}#{p['b']['id']}({p['b']['field_count']}f/{p['b']['collection_result']}) "
                f"←+{ins_b}"
                f"{f' | resultA→{ra}' if ra else ''}"
                f"{f' | resultB→{rb}' if rb else ''}"
                f"{mark}"
            )

        print(f"\n将变更对数: {len(actionable)} / {len(plans)}")
        if not args.apply:
            print("dry-run 完成（加 --apply 写入）")
            return 0

        for p in actionable:
            if p["value_diffs"]:
                continue
            apply_pair(db, p)
        db.commit()

        # verify
        print("\n写入后核对:")
        products2 = load_products(db, args.mfr_a, args.mfr_b, args.category)
        by_model2: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for p in products2:
            by_model2.setdefault(p["model"], {})[p["manufacturer"]] = p
        for model in sorted(by_model2):
            a = by_model2[model].get(args.mfr_a)
            b = by_model2[model].get(args.mfr_b)
            if not a or not b:
                continue
            fa, fb = set(field_map(db, a["id"])), set(field_map(db, b["id"]))
            print(
                f"  {model}: A={a['field_count']}f/{a['collection_result']} "
                f"B={b['field_count']}f/{b['collection_result']} "
                f"keysEqual={fa==fb} onlyA={len(fa-fb)} onlyB={len(fb-fa)}"
            )
        print("DONE")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

"""建立刀片 / 节点与机箱的兼容关系（D-063，2026-11-20）。

按 app/server_pricing/chassis.py 的家族规则：建立或更新机箱家族表 server_chassis_family，给设备写机箱家族与
型号限制说明（不再匹配的清空），并列出刀片、刀片机箱、多节点机箱中未归家族的设备供复核。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/build_chassis_compat.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerChassisFamily, ServerDevice  # noqa: E402
from app.server_pricing.chassis import BASIS, CHASSIS_CLASSES, FAMILIES, classify  # noqa: E402

TODAY = "2026-11-20"
REVIEW_CLASSES = CHASSIS_CLASSES | {"刀片"}


def ensure_families(db) -> int:
    names = {f.name for f in FAMILIES}
    changed = 0
    for order, f in enumerate(FAMILIES, start=1):
        row = db.query(ServerChassisFamily).filter_by(name=f.name).first()
        target = {"sort_order": order, "chassis_type": f.chassis_type, "note": f.note, "basis": BASIS}
        if row is None:
            db.add(ServerChassisFamily(name=f.name, **target))
            changed += 1
        elif any(getattr(row, k) != v for k, v in target.items()):
            for k, v in target.items():
                setattr(row, k, v)
            changed += 1
    for row in db.query(ServerChassisFamily).all():
        if row.name not in names:
            db.delete(row)
            changed += 1
    return changed


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        fam_changed = ensure_families(db)
        db.flush()
        changed, members, unassigned = [], defaultdict(lambda: {"机箱": [], "刀片 / 节点": []}), []
        for d in db.query(ServerDevice).order_by(ServerDevice.id):
            f, note = classify(d.manufacturer, d.model, d.machine_class)
            name = f.name if f else None
            if name:
                role = "机箱" if d.machine_class in CHASSIS_CLASSES else "刀片 / 节点"
                members[name][role].append(d)
            elif d.machine_class in REVIEW_CLASSES:
                unassigned.append(d)
            if (d.chassis_family, d.chassis_note) != (name, note):
                changed.append(f"{d.id} {d.model.replace(chr(10), ' ')}：{d.chassis_family or '-'}→{name or '-'}"
                               + (f"（{note}）" if note else ""))
                d.chassis_family, d.chassis_note = name, note
                d.correction_note = "；".join(x for x in [d.correction_note,
                                                         f"{TODAY} 机箱家族：{name or '无'}（D-063）"] if x)
        db.flush()

        print(f"家族 {len(FAMILIES)} 个（新建或更新 {fam_changed} 个）；设备改动 {len(changed)} 台")
        for f in FAMILIES:
            m = members[f.name]
            kinds = sorted({x.machine_class for x in m["刀片 / 节点"]})
            print(f"  {f.name}：机箱 {len(m['机箱'])}，刀片 / 节点 {len(m['刀片 / 节点'])}"
                  + (f"（{'、'.join(kinds)}）" if kinds else ""))
        if unassigned:
            print(f"\n未归家族 {len(unassigned)} 台（刀片 / 刀片机箱 / 多节点机箱）：")
            for d in unassigned:
                print(f"  {d.id} {d.machine_class} {d.manufacturer.split('/')[0]} {d.model.replace(chr(10), ' ')}")
        if changed and len(changed) <= 40:
            print("\n改动：\n  " + "\n  ".join(changed))
        if args.apply:
            db.commit()
            print("\n已写库")
        else:
            db.rollback()
            print("\n预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

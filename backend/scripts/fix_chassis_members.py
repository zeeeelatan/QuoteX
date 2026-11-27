"""按机箱家族修正刀片 / 节点的类别与模板（D-063，2026-11-20）。

先运行 build_chassis_compat.py 写入机箱家族。对家族中的刀片 / 节点：
- 小型机模型能识别的（如 SPARC 刀片 T6300）归「小型机」，按小型机模型挂模板、代际、路数；
- x86 成员：刀片机箱家族的归「刀片」并挂刀片模板 T-BL-*（底座 × K_BLADE），多节点机箱家族的归「高密」并挂节点模板
  T-ND-*（底座 × K_HD），路数与内存代际沿用原模板；「小型机」类别不动。
规格重建脚本 rebuild_spec_templates.py 已按同一规则把刀片类别固定为刀片形态。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/fix_chassis_members.py [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerChassisFamily, ServerDevice, ServerPricingTemplate  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing import minicomputer  # noqa: E402
from app.server_pricing.chassis import BLADE_CHASSIS, CHASSIS_CLASSES  # noqa: E402

TODAY = "2026-11-20"
TARGET = {BLADE_CHASSIS: ("刀片", "BL"), "多节点机箱": ("高密", "ND")}
SIG = re.compile(r"-(\d+)S(?:E)?-D(\d)$")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        ctx0 = build_context(db)
        families = {f.name: f.chassis_type for f in db.query(ServerChassisFamily).all()}
        templates = {t for (t,) in db.query(ServerPricingTemplate.template_id).all()}
        rows, problems = [], []
        devices = (db.query(ServerDevice).filter(ServerDevice.chassis_family.isnot(None))
                   .filter(~ServerDevice.machine_class.in_(CHASSIS_CLASSES | {minicomputer.MINI_CLASS}))
                   .order_by(ServerDevice.id).all())
        for d in devices:
            m = minicomputer.classify(d.manufacturer, d.series, d.model)
            if m.kind == "小型机" and m.template_id:
                target = {"machine_class": minicomputer.MINI_CLASS, "template_id": m.template_id,
                          "generation": m.generation, "cpu_sockets": float(m.sockets),
                          "generation_basis": "官方型号规则"}
                why = m.basis
            else:
                cls, form = TARGET[families[d.chassis_family]]
                sig = SIG.search(d.template_id or "")
                if not sig:
                    problems.append(f"{d.id} {d.model}：模板 {d.template_id} 读不出路数与内存代际")
                    continue
                tid = f"T-{form}-{sig.group(1)}S-D{sig.group(2)}"
                if tid not in templates:
                    problems.append(f"{d.id} {d.model}：缺模板 {tid}")
                    continue
                target = {"machine_class": cls, "template_id": tid}
                why = f"{d.chassis_family}{'刀片' if form == 'BL' else '节点'}"
            diff = [(k, getattr(d, k), v) for k, v in target.items() if getattr(d, k) != v]
            if not diff:
                continue
            before = ctx0.compute_device(d, with_lines=False).get("reference_price")
            for k, _, v in diff:
                setattr(d, k, v)
            change = "，".join(f"{k} {o}→{v}" for k, o, v in diff)
            d.correction_note = "；".join(x for x in [d.correction_note, f"{TODAY} 按机箱家族修正：{change}（{why}，D-063）"] if x)
            rows.append((d, change, before))
        db.flush()

        ctx = build_context(db)
        print(f"修正 {len(rows)} 台：")
        for d, change, before in rows:
            after = ctx.compute_device(d, with_lines=False).get("reference_price")
            print(f"  {d.id:>5} {d.model.replace(chr(10), ' ')[:30]:<30} {change}  {before or 0:,.0f} → {after or 0:,.0f}")
        if problems:
            print("未处理：\n  " + "\n  ".join(problems))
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

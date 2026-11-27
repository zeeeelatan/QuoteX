"""DL2000 按刀箱 + 节点定义，参考价按满配整箱（空机箱 + 4 × DL170e G6 满配）。

DL2000（id 1003）改为多节点机箱，模板 T-CH-MN-2U，节点数 4；计算节点另列 DL170e G6
（高密，T-ND-2S-D3，2 路，16 个内存槽）。整箱价由引擎按 FULL_BOXES 合成，不手写金额。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/apply_dl2000_fullbox_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerChassisFamily, ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.chassis import BASIS, FAMILIES, classify, full_box_spec  # noqa: E402

TODAY = "2026-11-23"
CHASSIS_ID = 1003
FAMILY_NAME = "HPE ProLiant e2000"
NODE_MODEL = "DL170e G6"
SOURCE = "https://support.hpe.com/hpesc/public/api/document/c04154349?docLocale=en_US"
CHASSIS_NOTE = (f"{TODAY} 按刀箱+节点定义：改为多节点机箱（e2000 G6，4 个节点），"
                "参考价按满配整箱 = 空机箱 + 4 × DL170e G6 满配")
NODE_NOTE = f"{TODAY} 从 DL2000 拆出的计算节点（每节点 2 路至强 5500/5600，16 个 DDR3 槽）；单台价不含机箱"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _next_id(db, prefix: str) -> str:
    nums = []
    for (sid,) in db.query(ServerDevice.standard_id).filter(ServerDevice.standard_id.like(prefix + "%")):
        m = re.search(r"(\d+)$", sid or "")
        if m:
            nums.append(int(m.group(1)))
    return f"{prefix}{(max(nums) + 1) if nums else 1:04d}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        chassis = db.get(ServerDevice, CHASSIS_ID)
        if chassis is None or (chassis.model or "").strip() != "DL2000":
            raise SystemExit(f"id {CHASSIS_ID} 不是 DL2000，未改")
        if "惠普" not in (chassis.manufacturer or ""):
            raise SystemExit("id 1003 厂商不是惠普，未改")
        spec = full_box_spec(chassis.manufacturer, "DL2000", "多节点机箱")
        if spec is None or spec.node_model != NODE_MODEL:
            raise SystemExit("FULL_BOXES 里没有 DL2000，未改")

        fam_def = next(f for f in FAMILIES if f.name == FAMILY_NAME)
        fam_row = db.query(ServerChassisFamily).filter_by(name=FAMILY_NAME).first()
        if fam_row is None:
            order = (db.query(func.max(ServerChassisFamily.sort_order)).scalar() or 0) + 1
            db.add(ServerChassisFamily(name=fam_def.name, sort_order=order, chassis_type=fam_def.chassis_type,
                                       note=fam_def.note, basis=BASIS))
            print(f"新建家族 {FAMILY_NAME}")
        else:
            changed = False
            if fam_row.note != fam_def.note or fam_row.chassis_type != fam_def.chassis_type or fam_row.basis != BASIS:
                fam_row.note, fam_row.chassis_type, fam_row.basis = fam_def.note, fam_def.chassis_type, BASIS
                changed = True
            if not fam_row.sort_order:
                fam_row.sort_order = (db.query(func.max(ServerChassisFamily.sort_order)).scalar() or 0) + 1
                changed = True
            if changed:
                print(f"更新家族 {FAMILY_NAME}")

        family, _ = classify(chassis.manufacturer, chassis.model, "多节点机箱")
        chassis_target = {
            "machine_class": "多节点机箱", "template_id": "T-CH-MN-2U", "node_slots": 4.0,
            "cpu_sockets": None, "memory_slots": None, "chassis_family": family.name,
            "tier": chassis.tier or "标准", "generation": "NHM",
            "official_definition": ("DL2000 为 e2000 G6 机箱加最多 4 个 DL170e G6 节点。"
                                    "参考价按满配整箱：空机箱 + 4 × 节点满配（每节点 2 路、16 个内存槽插满；"
                                    "节点硬盘仍用模板标准配置）。"),
        }
        if not chassis.source_url:
            chassis_target["source_url"] = SOURCE
        diff = [(k, getattr(chassis, k), v) for k, v in chassis_target.items() if getattr(chassis, k) != v]
        for k, _, v in diff:
            setattr(chassis, k, v)
        chassis.correction_note = _append(chassis.correction_note, CHASSIS_NOTE)
        print("机箱 " + ("，".join(f"{k} {o}→{v}" for k, o, v in diff) or "无字段变化"))

        node = (db.query(ServerDevice).filter_by(manufacturer=chassis.manufacturer, model=NODE_MODEL).first())
        node_family, _ = classify(chassis.manufacturer, NODE_MODEL, "高密")
        node_target = {
            "manufacturer": chassis.manufacturer, "series": chassis.series, "model": NODE_MODEL,
            "scenario": chassis.scenario, "category_1": chassis.category_1, "category_2": chassis.category_2,
            "category_3": chassis.category_3, "machine_class": "高密", "template_id": spec.node_template,
            "tier": chassis.tier or "标准", "generation": spec.node_generation, "rack_units": 2.0,
            "device_grade": chassis.device_grade, "verify_status": "人工核实", "sales_scope": chassis.sales_scope,
            "cpu_sockets": spec.node_sockets, "memory_slots": spec.node_memory_slots, "max_drives": spec.node_drives,
            "generation_basis": "补采核实", "chassis_family": node_family.name,
            "source_url": SOURCE,
            "official_definition": "DL2000 的计算节点。单台参考价不含 e2000 机箱；整箱价在 DL2000 上。",
        }
        created = node is None
        if created:
            prefix = re.match(r"^(.*?)\d+$", chassis.standard_id or "")
            sid = _next_id(db, prefix.group(1) if prefix else "HPHP-H")
            seq = (db.query(ServerDevice.seq_no).order_by(ServerDevice.seq_no.desc()).first() or (0,))[0] or 0
            node = ServerDevice(standard_id=sid, seq_no=seq + 1, correction_note=NODE_NOTE, **node_target)
            db.add(node)
            print(f"新建节点 {sid} {NODE_MODEL}")
        else:
            ndiff = [(k, getattr(node, k), v) for k, v in node_target.items() if getattr(node, k) != v]
            for k, _, v in ndiff:
                setattr(node, k, v)
            node.correction_note = _append(node.correction_note, NODE_NOTE)
            print("节点 " + ("，".join(f"{k} {o}→{v}" for k, o, v in ndiff) or "无字段变化"))
        db.flush()

        ctx = build_context(db)
        bare = ctx.compute_device(chassis, bare_chassis=True)
        box = ctx.compute_device(chassis)
        one = ctx.compute_device(node)
        print(f"空机箱 {bare.get('corrected_price')}；节点标准 {one.get('corrected_price')}，"
              f"满配 {one.get('full_price')}；整箱参考价 {box.get('reference_price')}")
        print(f"计价说明：{box.get('price_basis')}")
        if one.get("full_price") is None or box.get("corrected_price") == bare.get("corrected_price"):
            db.rollback()
            raise SystemExit("整箱价没有合成，已回滚")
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

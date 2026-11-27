"""定价审计后的数据修正（2026-11-17，v0.5.17）。

1. 容错服务器（Stratus ftServer）与华为昆仑 9016 / 9032 归为「小型机」，需人工定价；
2. 工控机归为「工控机」，标不适用本模型；
3. 海光 3000（BGA 焊在主板上）改按「CPU + 主板」板载模块计价：新建模板 T-R1-1S-H3K，
   底座扣除主板份额，1S|HYGON|入门 改指向 MOD-HYGON3K（参照至强 D 模块）；
4. 宝德 PT-6280S 内存槽 133 恢复为 8（按规格重归模板时误写）。

默认只预览，加 --apply 才写库。用法（在 backend 目录）：
    venv/bin/python scripts/apply_audit_fixes.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingBom, ServerPricingCpuMap, ServerPricingParam, ServerPricingPart,
    ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402

DATE = "2026-11-17"

CLASS_CHANGES = {
    **{i: ("小型机", "容错服务器（双模块锁步冗余），专属定价，按 D-045 需人工定价")
       for i in (231, 232, 233, 234, 235, 236, 237, 238)},
    445: ("小型机", "16 路关键业务服务器，专属定价，按 D-045 需人工定价"),
    446: ("小型机", "32 路关键业务服务器，专属定价，按 D-045 需人工定价"),
    **{i: ("工控机", "工控机，不属于服务器定价范围")
       for i in (686, 687, 688, 689, 690, 691, 692, 2014, 2016, 2017, 2018, 2019, 2020, 2083)},
}

SPEC_CHANGES = {
    806: (dict(memory_slots=8.0), "内存槽 133→8（按规格重归模板时误写，恢复原值）"),
}

SRC_TPL, NEW_TPL = "T-R1-1S-D4", "T-R1-1S-H3K"
MODULE_PN = "MOD-HYGON3K"
HYGON3K_DEVICES = {276}
PARAMS = [
    ("P_MOD_H3K", "海光3000模块", 5200.0,
     "海光 3000 系列板载模块（CPU 焊在主板上，含主板，不含内存硬盘）；暂按原 3250 推算价 3,200 + 主板份额 2,000，待采集模块价"),
    ("P_BOARD_1S", "单路主板份额", 2000.0,
     "单路服务器底座中的主板份额，板载模块模板从底座扣除；推算值，待采集"),
]


def add_note(d: ServerDevice, text: str) -> None:
    d.correction_note = "；".join(x for x in [d.correction_note, f"{DATE} {text}"] if x)


def ensure_params(db) -> list:
    done = []
    anchor = db.query(ServerPricingParam).filter_by(name="P_MOD_D").one()
    existing = {p.name for p in db.query(ServerPricingParam).filter(
        ServerPricingParam.name.in_([n for n, *_ in PARAMS]))}
    todo = [p for p in PARAMS if p[0] not in existing]
    if not todo:
        return done
    db.query(ServerPricingParam).filter(ServerPricingParam.sort_order > anchor.sort_order).update(
        {ServerPricingParam.sort_order: ServerPricingParam.sort_order + len(todo)}, synchronize_session=False)
    for i, (name, label, value, note) in enumerate(todo, start=1):
        db.add(ServerPricingParam(sort_order=anchor.sort_order + i, is_section=False, section=anchor.section,
                                  name=name, label=label, value=value, note=note))
        done.append(f"推算规则 + {name} {label} = {value:g}")
    return done


def ensure_module(db) -> list:
    done = []
    if db.query(ServerPricingPart).filter_by(pn=MODULE_PN).first() is None:
        ref = db.query(ServerPricingPart).filter_by(pn="MOD-XEOND").one()
        db.add(ServerPricingPart(sort_order=ref.sort_order, pn=MODULE_PN, part_class=ref.part_class,
                                 part_subclass=ref.part_subclass, description="海光 3000 板载模块（CPU 已焊上，含主板）",
                                 key_param="海光 3250 / 3000 系列 BGA", price_formula="=P_MOD_H3K",
                                 price_type="推算", price_nature="推算", price_date=DATE,
                                 remark="海光 3000 为 BGA 封装，与主板一体，参照至强 D 模块计价"))
        done.append(f"部件库 + {MODULE_PN} = P_MOD_H3K")
    src = db.query(ServerPricingTemplate).filter_by(template_id=SRC_TPL).one()
    if db.query(ServerPricingTemplate).filter_by(template_id=NEW_TPL).first() is None:
        db.add(ServerPricingTemplate(
            sort_order=src.sort_order, template_id=NEW_TPL, form=src.form, socket="1S",
            base_generation="HYGON", evidence=src.evidence, unit=src.unit,
            standard_config="海光 3000 板载模块（CPU + 主板）；其余同 " + SRC_TPL,
            base_formula=f"=ROUND(B_2U*K_1S*K_1U,0)-P_BOARD_1S",
            note=f"{DATE} 海光 3000 板载模块机型：底座 = {SRC_TPL} 底座 − 主板份额，CPU 位计板载模块（参照 T-EDGE）"))
        for b in db.query(ServerPricingBom).filter_by(template_id=SRC_TPL).order_by(ServerPricingBom.sort_order):
            db.add(ServerPricingBom(sort_order=b.sort_order, template_id=NEW_TPL, pn=b.pn, qty=b.qty,
                                    qty_rule=b.qty_rule))
        done.append(f"模板 + {NEW_TPL}（底座 = {SRC_TPL} 底座 − P_BOARD_1S，BOM 同 {SRC_TPL}）")
    m = db.query(ServerPricingCpuMap).filter_by(socket="1S", generation="HYGON", tier="入门").one()
    if m.pn != MODULE_PN:
        done.append(f"CPU对照 1S|HYGON|入门 {m.pn} → {MODULE_PN}")
        m.pn = MODULE_PN
    for d in db.query(ServerDevice).filter(ServerDevice.id.in_(HYGON3K_DEVICES)):
        if d.template_id != NEW_TPL:
            done.append(f"#{d.id} {d.model} 模板 {d.template_id} → {NEW_TPL}")
            add_note(d, f"海光 3000 板载模块：模板 {d.template_id}→{NEW_TPL}")
            d.template_id = NEW_TPL
    return done


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        ids = set(CLASS_CHANGES) | set(SPEC_CHANGES) | HYGON3K_DEVICES
        ctx0 = build_context(db)
        before = {d.id: ctx0.compute_device(d) for d in db.query(ServerDevice).filter(ServerDevice.id.in_(ids))}
        log = []
        for d in db.query(ServerDevice).filter(ServerDevice.id.in_(CLASS_CHANGES)).order_by(ServerDevice.id):
            cls, note = CLASS_CHANGES[d.id]
            if (d.machine_class or "") != cls:
                log.append(f"#{d.id} {d.manufacturer} {d.model}：{d.machine_class} → {cls}")
                add_note(d, f"机型类别 {d.machine_class}→{cls}（{note}）")
                d.machine_class = cls
        for d in db.query(ServerDevice).filter(ServerDevice.id.in_(SPEC_CHANGES)):
            fields, note = SPEC_CHANGES[d.id]
            if any(getattr(d, k) != v for k, v in fields.items()):
                log.append(f"#{d.id} {d.model}：{note}")
                for k, v in fields.items():
                    setattr(d, k, v)
                add_note(d, note)
        log += ensure_params(db)
        db.flush()
        log += ensure_module(db)
        db.flush()
        ctx = build_context(db)
        print("\n".join(log) or "无变更")
        print("\n价格变化：")
        for d in db.query(ServerDevice).filter(ServerDevice.id.in_(ids)).order_by(ServerDevice.id):
            old, new = before[d.id], ctx.compute_device(d)
            fmt = lambda o: o["corrected_price"] if o["corrected_price"] is not None else o["price_basis"]
            if fmt(old) != fmt(new):
                print(f"  #{d.id} {d.model}：{fmt(old)} → {fmt(new)}")
        if args.apply:
            db.commit()
            print("\n已写库")
        else:
            db.rollback()
            print("\n预览模式，未写库（加 --apply 写入）")
    finally:
        db.close()


if __name__ == "__main__":
    main()

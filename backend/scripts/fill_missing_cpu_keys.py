"""补缺 CPU 对照键，消除「需人工定价（缺CPU键）」（2026-11-17）。

1. CPU 对照补档：单路海光 7000 标准 / 高配、单路 AMD 7002 入门、单路 AMD 9005 入门、单路 Atom 入门 / 标准 / 高配。
2. Atom 部件：J1900 / S1260 / C2550 / C2750 为 BGA 焊接 SoC，没有散片价，按英特尔建议客户价 × 约 6.67 折算，
   口径同用户指定的 C3000 系列，待确认。
3. 设备纠错：
   - S900-X31A、SA3448M 是每节点 1 颗 Atom 的微服务器，路数改 1、改归 T-ND-1S-D3；M300 是 Moonshot 卡式节点，改归 T-ND-1S-D3；
   - 擎天 DF729 用飞腾 FT-2000+/64（只支持单路），路数改 1、改归 T-R2-1S-D4；
   - W550-H30 是海光 3000 塔式工作站（BGA 板载），新增 T-TW-1S-H3K（同 T-R1-1S-H3K 口径：底座扣除单路主板分摊）。

用法（在 backend 目录）：
    venv/bin/python scripts/fill_missing_cpu_keys.py          # 预览，不写库
    venv/bin/python scripts/fill_missing_cpu_keys.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerDeviceAdjustment, ServerPricingBom, ServerPricingCpuMap, ServerPricingPart,
    ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402

TODAY = "2026-11-17"

ATOM_PARTS = [
    ("CPU-ATOM-J1900", "Intel Celeron J1900（Bay Trail，4 核）", "4C / 10W", 547, 82),
    ("CPU-ATOM-S1260", "Intel Atom S1260（2 核）", "2C / 8.5W", 427, 64),
    ("CPU-ATOM-C2550", "Intel Atom C2550（4 核）", "4C / 14W", 574, 86),
    ("CPU-ATOM-C2750", "Intel Atom C2750（8 核）", "8C / 20W", 1141, 171),
]

TEMPLATE = dict(
    template_id="T-TW-1S-H3K", form="塔式单路", socket="1S", base_generation="HYGON", evidence="参数推算", unit="台",
    standard_config="海光 3000 板载模块（CPU + 主板）；其余同 T-TW-1S-D4",
    base_formula="=ROUND(B_2U*K_1S*K_TWR,0)-P_BOARD_1S",
    note=f"{TODAY} 新增（曙光 W550-H30）。海光 3000 为 BGA 封装，模块价已含主板，底座扣除单路主板分摊，同 T-R1-1S-H3K",
)
BOM_FROM = "T-TW-1S-D4"

CPU_MAPS = [
    ("1S", "HYGON", "标准", "CPU-7280", 1), ("1S", "HYGON", "高配", "CPU-7380", 1),
    ("1S", "AMD", "入门", "CPU-7232P", 1),
    ("1S", "AMD9", "入门", "CPU-9015", 1),
    ("1S", "ATOM", "入门", "CPU-ATOM-S1260", 1), ("1S", "ATOM", "标准", "CPU-ATOM-C2550", 1),
    ("1S", "ATOM", "高配", "CPU-ATOM-C2750", 1),
]

NODE = dict(machine_class="高密", machine_type="高密服务器", official_definition="高密节点服务器",
            template_id="T-ND-1S-D3", cpu_sockets=1, rack_units=None)
DEVICES = {
    329: ("S900-X31A", dict(NODE, tier="入门", memory_slots=1, max_drives=2),
          "24 节点微服务器，每节点 1 颗 Atom S1200、1 条内存、2 块盘：按单节点改归 T-ND-1S-D3"),
    1893: ("SA3448M", dict(NODE, tier="标准", memory_slots=2, max_drives=4),
           "12 节点微服务器，每节点 1 颗 Atom C2750/C2550、48 盘 ÷ 12 节点：按单节点改归 T-ND-1S-D3"),
    1165: ("M300", dict(NODE, tier="高配", memory_slots=4, max_drives=1),
           "HPE Moonshot 卡式节点，Atom C2750、4 个 SODIMM 槽：改归 T-ND-1S-D3"),
    695: ("NET-916B", dict(memory_slots=1), "J1900 网络设备，CPU 替换为 CPU-ATOM-J1900"),
    2359: ("擎天DF729", dict(cpu_sockets=1, template_id="T-R2-1S-D4", tier="标准"),
           "飞腾 FT-2000+/64 只支持单路：路数 2→1，改归 T-R2-1S-D4"),
    1602: ("W550-H30", dict(machine_class="塔式", machine_type="塔式服务器", official_definition="塔式工作站",
                            template_id="T-TW-1S-H3K", tier="入门", rack_units=None, memory_slots=8, max_drives=4),
           "海光 3000 塔式工作站（规格页非 10U 机架）：改归 T-TW-1S-H3K，内存槽 8、盘位 4"),
    325: ("S43KL 1U", dict(memory_slots=16), "规格页 16 个内存槽"),
}
ADJUSTMENTS = [(695, "CPU-ATOM-S1260", "CPU-ATOM-J1900", "NET-916B 为 Celeron J1900，入门档 S1260 换为 J1900")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        part_top = max(p.sort_order for p in db.query(ServerPricingPart))
        for pn, desc, key, price, usd in ATOM_PARTS:
            if db.query(ServerPricingPart).filter_by(pn=pn).first():
                continue
            part_top += 1
            db.add(ServerPricingPart(
                sort_order=part_top, pn=pn, part_class="CPU", part_subclass="Intel", description=desc, key_param=key,
                price_value=price, price_type="参照 C3000 口径推算", price_nature="推算", price_source="英特尔 ARK 建议客户价",
                price_date=TODAY,
                remark=f"单颗。BGA 焊接 SoC，已停产且无散片价；英特尔建议客户价 {usd} 美元 × 约 6.67（同 C3000 系列口径），待确认"))
            print(f"部件 + {pn} {desc} = {price}")

        if db.query(ServerPricingTemplate).filter_by(template_id=TEMPLATE["template_id"]).first() is None:
            tpl_top = max(t.sort_order for t in db.query(ServerPricingTemplate))
            db.add(ServerPricingTemplate(sort_order=tpl_top + 1, **TEMPLATE))
            bom_top = max(b.sort_order for b in db.query(ServerPricingBom))
            for row in db.query(ServerPricingBom).filter_by(template_id=BOM_FROM).order_by(ServerPricingBom.sort_order):
                bom_top += 1
                db.add(ServerPricingBom(sort_order=bom_top, template_id=TEMPLATE["template_id"], pn=row.pn, qty=row.qty,
                                        qty_rule=row.qty_rule))
            print(f"模板 + {TEMPLATE['template_id']}｜{TEMPLATE['base_formula']}（BOM 复制自 {BOM_FROM}）")

        map_top = max(m.sort_order for m in db.query(ServerPricingCpuMap))
        for socket, gen, tier, pn, qty in CPU_MAPS:
            if db.query(ServerPricingCpuMap).filter_by(socket=socket, generation=gen, tier=tier).first():
                continue
            map_top += 1
            db.add(ServerPricingCpuMap(sort_order=map_top, socket=socket, generation=gen, tier=tier, pn=pn, qty=qty))
            print(f"CPU对照 + {socket}|{gen}|{tier} → {pn}×{qty}")
        db.flush()

        devs = {}
        for did, (model, fields, why) in DEVICES.items():
            dev = db.get(ServerDevice, did)
            if dev is None or dev.model != model:
                print(f"！未找到 {did} {model}")
                continue
            for key, value in fields.items():
                setattr(dev, key, value)
            note = f"{TODAY} {why}"
            if note not in (dev.correction_note or ""):
                dev.correction_note = f"{dev.correction_note}；{note}" if dev.correction_note else note
            devs[did] = dev

        for did, old_pn, new_pn, reason in ADJUSTMENTS:
            sid = devs[did].standard_id
            exists = db.query(ServerDeviceAdjustment).filter_by(standard_id=sid, action="替换", new_pn=new_pn).first()
            if exists is None:
                db.add(ServerDeviceAdjustment(standard_id=sid, action="替换", pn=old_pn, new_pn=new_pn, reason=reason,
                                              operator="系统"))
                print(f"型号配置 + {sid} 替换 CPU → {new_pn}")
        db.flush()

        print("\n== 原 12 台缺 CPU 键设备 ==")
        ctx = build_context(db)
        for did in (277, 325, 326, 329, 566, 695, 1165, 1550, 1602, 1893, 1947, 2359):
            dev = db.get(ServerDevice, did)
            res = ctx.compute_device(dev)
            price = f"{res['reference_price']:,.0f}" if res["price_status"] == "已计价" else res["price_basis"]
            warn = f"｜！{'；'.join(res['warnings'])}" if res["warnings"] else ""
            print(f"{did} {dev.manufacturer} {dev.model}｜{dev.template_id}｜{dev.generation}/{dev.tier}｜"
                  f"底座 {res['base_price']:,.0f}｜CPU {res['cpu_pn']}×{res['cpu_qty']:g}｜整机参考价 {price}"
                  f"（可信 {res['confidence']}）{warn}")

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

"""清零 P1「抽查」（11 条）+ P1「确认类别或给价」（37 条），共 48 条（2026-11-26）。

用户确认同意建议：
1. 抽查纠偏（1 条）：
   - 210 联想 万全 T168：规格原文为单路奔腾 4（4 槽），路数 4->1，模板 T-TW-4S-D2->T-TW-1S-D2，代际依据规格处理器。
2. 抽查确认无误（10 条）：
   - 1057 / 1186 / 1230 / 1479 / 1480 / 1481 / 2137 / 311 / 318 / 382 标人工核实结案，价格不变。
3. 恢复进入自动定价模型（13 条）：
   - GH200（3 条）：1084 DL384 Gen12（高密）、1163 EX154n（刀片，T-BL2-D5）、327 S74G-2U（高密），memory_slots=0 消除板载内存重复计价。
   - Sun Blade SPARC 工作站（6 条）：1975/1977（US2 单路）、1978（US3 单路）、1976/1979/1980（US3 双路），改归小型机，挂 T-MINI-SPARC-W1S/W2S-D2，tier=标准。
   - x86 塔式（4 条）：2319 TR40-X4、2320 TS21-H4、2321 TS21-W4、1413 HW5440（T-TW-2S-D5），改归塔式自动计价。
4. 确凿工控机 / 非主机跨类 / 特殊形态节点（24 条）：
   - 维持工控机（不自动计价），标人工核实，并追加登记至非通用/跨类待合并清单（合计 53 条）。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/apply_p1_batch1_closure_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 P1抽查与类别清零"

SPOT_OK = (1057, 1186, 1230, 1479, 1480, 1481, 2137, 311, 318, 382)

UPDATES = {
    210: {
        "cpu_sockets": 1.0,
        "template_id": "T-TW-1S-D2",
        "generation": "OLD",
        "generation_basis": "规格处理器",
        "verify_status": "人工核实",
        "note": f"{TAG}：规格原文为单路奔腾 4（2.8GHz，4 槽），路数 4→1，模板 T-TW-4S-D2→T-TW-1S-D2",
    },
    1084: {
        "machine_class": "高密",
        "template_id": "T-R2-2S-D5",
        "memory_slots": 0.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：双颗 GH200（含板载内存），改归高密自动计价且 memory_slots=0",
    },
    1163: {
        "machine_class": "刀片",
        "template_id": "T-BL2-D5",
        "memory_slots": 0.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：Cray EX GH200 刀片（含板载内存），改归刀片 / T-BL2-D5 自动计价且 memory_slots=0",
    },
    327: {
        "machine_class": "高密",
        "template_id": "T-R2-1S-D5",
        "memory_slots": 0.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：GH200 高密机型（含板载内存），改归高密自动计价且 memory_slots=0",
    },
    1975: {
        "machine_class": "小型机",
        "template_id": "T-MINI-SPARC-W1S-D2",
        "generation": "US2",
        "generation_basis": "官方型号规则",
        "tier": "标准",
        "verify_status": "人工核实",
        "note": f"{TAG}：Sun Blade 100（UltraSPARC IIe 单路工作站），改归小型机工作站模板",
    },
    1977: {
        "machine_class": "小型机",
        "template_id": "T-MINI-SPARC-W1S-D2",
        "generation": "US2",
        "generation_basis": "官方型号规则",
        "tier": "标准",
        "verify_status": "人工核实",
        "note": f"{TAG}：Sun Blade 150（UltraSPARC IIi 单路工作站），改归小型机工作站模板",
    },
    1978: {
        "machine_class": "小型机",
        "template_id": "T-MINI-SPARC-W1S-D2",
        "generation": "US3",
        "generation_basis": "官方型号规则",
        "tier": "标准",
        "verify_status": "人工核实",
        "note": f"{TAG}：Sun Blade 1500（UltraSPARC IIIi 单路工作站），改归小型机工作站模板",
    },
    1976: {
        "machine_class": "小型机",
        "template_id": "T-MINI-SPARC-W2S-D2",
        "generation": "US3",
        "generation_basis": "官方型号规则",
        "tier": "标准",
        "verify_status": "人工核实",
        "note": f"{TAG}：Sun Blade 1000（UltraSPARC III 双路工作站），改归小型机工作站模板",
    },
    1979: {
        "machine_class": "小型机",
        "template_id": "T-MINI-SPARC-W2S-D2",
        "generation": "US3",
        "generation_basis": "官方型号规则",
        "tier": "标准",
        "verify_status": "人工核实",
        "note": f"{TAG}：Sun Blade 2000（UltraSPARC III Cu 双路工作站），改归小型机工作站模板",
    },
    1980: {
        "machine_class": "小型机",
        "template_id": "T-MINI-SPARC-W2S-D2",
        "generation": "US3",
        "generation_basis": "官方型号规则",
        "tier": "标准",
        "verify_status": "人工核实",
        "note": f"{TAG}：Sun Blade 2500（UltraSPARC IIIi 双路工作站），改归小型机工作站模板",
    },
    2319: {
        "machine_class": "塔式",
        "verify_status": "人工核实",
        "note": f"{TAG}：超集 x86 塔式工作站/服务器，恢复塔式自动计价",
    },
    2320: {
        "machine_class": "塔式",
        "verify_status": "人工核实",
        "note": f"{TAG}：超集 x86 塔式工作站/服务器，恢复塔式自动计价",
    },
    2321: {
        "machine_class": "塔式",
        "verify_status": "人工核实",
        "note": f"{TAG}：超集 x86 塔式工作站/服务器，恢复塔式自动计价",
    },
    1413: {
        "machine_class": "塔式",
        "template_id": "T-TW-2S-D5",
        "verify_status": "人工核实",
        "note": f"{TAG}：数聚红芯塔式 x86 服务器，恢复塔式 / T-TW-2S-D5 自动计价",
    },
}

ARCHIVE_24 = (
    1432, 1677, 2306,
    2017, 2020, 2083, 686, 687, 688, 689, 690, 691, 692,
    867, 870, 871, 872,
    228, 353, 859, 355, 579, 2350, 229,
)


def _append(note: str | None, extra: str) -> str:
    if TAG in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        ctx_before = build_context(db)
        all_ids = list(UPDATES.keys()) + list(SPOT_OK) + list(ARCHIVE_24)
        before_prices = {}
        for i in all_ids:
            d = db.get(ServerDevice, i)
            if d is None:
                raise SystemExit(f"id {i} 不在库内，未改")
            before_prices[i] = ctx_before.compute_device(d).get("reference_price")

        changed = 0
        for did, cfg in UPDATES.items():
            d = db.get(ServerDevice, did)
            d_changed = False
            for k, v in cfg.items():
                if k == "note":
                    continue
                if getattr(d, k) != v:
                    setattr(d, k, v)
                    d_changed = True
            new_note = _append(d.correction_note, cfg["note"])
            if d.correction_note != new_note:
                d.correction_note = new_note
                d_changed = True
            if d_changed:
                changed += 1

        for did in SPOT_OK:
            d = db.get(ServerDevice, did)
            if d.verify_status != "人工核实" or TAG not in (d.correction_note or ""):
                d.verify_status = "人工核实"
                d.correction_note = _append(d.correction_note, f"{TAG}：抽查确认模板与规格一致")
                changed += 1

        for did in ARCHIVE_24:
            d = db.get(ServerDevice, did)
            if d.verify_status != "人工核实" or TAG not in (d.correction_note or ""):
                d.verify_status = "人工核实"
                d.correction_note = _append(d.correction_note, f"{TAG}：维持工控机不计价并归档待合并清单")
                changed += 1

        db.flush()
        ctx_after = build_context(db)
        print(f"本次改动 {changed} 台（纠偏+恢复计价 14 台，抽查确认 10 台，归档工控/跨类 24 台）：")
        for did in UPDATES:
            d = db.get(ServerDevice, did)
            res = ctx_after.compute_device(d)
            if res.get("reference_price") is None:
                raise SystemExit(f"恢复计价 id={did} ({d.model}) 仍算不出参考价，未改")
            print(
                f"  id={d.id} {d.manufacturer} {d.model}: 类={d.machine_class} 模={d.template_id} "
                f"代={d.generation} | 参考价 {before_prices[did]} -> {res.get('reference_price')} "
                f"({res.get('cpu_pn')} × {res.get('cpu_qty')})"
            )
        for did in SPOT_OK + ARCHIVE_24:
            d = db.get(ServerDevice, did)
            p1 = ctx_after.compute_device(d).get("reference_price")
            if p1 != before_prices[did]:
                raise SystemExit(f"不变项 id={did} 参考价变化 {before_prices[did]} -> {p1}，未改")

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

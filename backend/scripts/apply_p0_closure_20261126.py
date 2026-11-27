"""落地 P0 剩余全部拍板项（+ P1 Graphcore 给价，共 13 条设备记录，2026-11-26）。

用户确认按建议调整：
1. 补建 CPU 对照 16S|HSW、32S|HSW（入门 CPU-E5-2603V4 / 标准 CPU-E7-4830V3 / 高配 CPU-E7-8880V4），
   将华为 KunLun 9016（445）与 KunLun 9032（446）代际由 CL 改为真实 HSW（规格处理器）。
2. 超微 GH200 机型 ARS-111GL-NHR-LCC（2126）与 ARS-221GL-NHIR（2127）：
   因 P_GH200_USD 已含 480GB LPDDR5X 板载内存，memory_slots 改为 0（消除重复计内存），标人工核实。
3. 工作站归属确认：IBM HC10（2456）维持刀片、ALPHA XP900（902）维持小型机，标人工核实。
4. 研华/研祥 4 台空机箱（2014/2016/2018/2019）与技嘉主板（1410）、力登 KVM（354）：
   维持工控机（不自动计价），标人工核实，并已追加登记至非通用/跨类待合并清单。
5. Graphcore IPU-M2000（230）：维持专用加速设备（需人工定价），标人工核实。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/apply_p0_closure_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingCpuMap  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 P0清零确认"

NEW_CPU_KEYS = (
    ("16S", "HSW", "入门", "CPU-E5-2603V4", 16.0),
    ("16S", "HSW", "标准", "CPU-E7-4830V3", 16.0),
    ("16S", "HSW", "高配", "CPU-E7-8880V4", 16.0),
    ("32S", "HSW", "入门", "CPU-E5-2603V4", 32.0),
    ("32S", "HSW", "标准", "CPU-E7-4830V3", 32.0),
    ("32S", "HSW", "高配", "CPU-E7-8880V4", 32.0),
)

CONFIRM_ONLY = (
    (1410, "非整机消费级主板，维持工控机不计价并归档待合并清单"),
    (354, "16口 KVM 切换器，维持工控机不计价并归档待合并清单"),
    (2014, "研华 1U 工控机箱，维持工控机不计价并归档待合并清单"),
    (2016, "研华 4U 工控机箱，维持工控机不计价并归档待合并清单"),
    (2018, "研祥 4U 工控机箱，维持工控机不计价并归档待合并清单"),
    (2019, "研祥 4U 工控机箱，维持工控机不计价并归档待合并清单"),
    (2456, "BladeCenter 工作站刀片，确认留在刀片类别"),
    (902, "AlphaStation 工作站，确认留在小型机工作站模板"),
    (230, "Graphcore IPU-M2000，无 GC200 代际与国内成交价，确认维持专用加速设备需人工定价"),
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
        watch_ids = [445, 446, 2126, 2127] + [i for i, _ in CONFIRM_ONLY]
        before_prices = {i: ctx_before.compute_device(db.get(ServerDevice, i)).get("reference_price") for i in watch_ids}

        added_keys = 0
        max_sort = db.query(func.max(ServerPricingCpuMap.sort_order)).scalar() or 0
        for socket, gen, tier, pn, qty in NEW_CPU_KEYS:
            exists = db.query(ServerPricingCpuMap).filter_by(socket=socket, generation=gen, tier=tier).first()
            if exists is None:
                max_sort += 1
                db.add(ServerPricingCpuMap(
                    sort_order=max_sort,
                    socket=socket,
                    generation=gen,
                    tier=tier,
                    pn=pn,
                    qty=qty,
                ))
                added_keys += 1

        changed_devs = 0
        for did in (445, 446):
            d = db.get(ServerDevice, did)
            if d is None or "KunLun" not in d.model:
                raise SystemExit(f"id {did} 不是 KunLun，未改")
            if d.generation != "HSW" or d.generation_basis != "规格处理器" or TAG not in (d.correction_note or ""):
                d.generation = "HSW"
                d.generation_basis = "规格处理器"
                d.verify_status = "人工核实"
                d.correction_note = _append(d.correction_note, f"{TAG}：补建 {int(d.cpu_sockets)}S|HSW 键，代际由 CL 改为真实 HSW（至强 E7 v3）")
                changed_devs += 1

        for did in (2126, 2127):
            d = db.get(ServerDevice, did)
            if d is None or "ARS-" not in d.model:
                raise SystemExit(f"id {did} 不是超微 GH200，未改")
            if d.memory_slots != 0.0 or d.verify_status != "人工核实" or TAG not in (d.correction_note or ""):
                d.memory_slots = 0.0
                d.verify_status = "人工核实"
                d.correction_note = _append(d.correction_note, f"{TAG}：GH200 模块已含 480GB LPDDR5X 板载内存，memory_slots 设为 0（消除内存重复计价）")
                changed_devs += 1

        for did, reason in CONFIRM_ONLY:
            d = db.get(ServerDevice, did)
            if d is None:
                raise SystemExit(f"id {did} 不在库内，未改")
            if d.verify_status != "人工核实" or TAG not in (d.correction_note or ""):
                d.verify_status = "人工核实"
                d.correction_note = _append(d.correction_note, f"{TAG}：{reason}")
                changed_devs += 1

        db.flush()
        ctx_after = build_context(db)

        print(f"新增 CPU 对照键 {added_keys} 条，更新设备 {changed_devs} 台：")
        for did in (445, 446, 2126, 2127):
            d = db.get(ServerDevice, did)
            res = ctx_after.compute_device(d)
            print(
                f"  id={d.id} {d.manufacturer} {d.model}: gen={d.generation} slots={d.memory_slots} | "
                f"参考价 {before_prices[did]} -> {res.get('reference_price')} ({res.get('cpu_pn')} × {res.get('cpu_qty')})"
            )
        for did, _ in CONFIRM_ONLY:
            d = db.get(ServerDevice, did)
            p1 = ctx_after.compute_device(d).get("reference_price")
            if p1 != before_prices[did]:
                raise SystemExit(f"确认项 id={did} 参考价变化 {before_prices[did]} -> {p1}，未改")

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

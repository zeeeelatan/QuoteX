"""清零最后一块 P0「查规格」（96 台，新价与原价悬殊待核，2026-11-26）。

用户确认按建议执行：
1. 纠偏 9 台：
   - 402 华为 CH140：E9000 双节点半宽刀片，按单节点口径改 2 路 / T-BL-2S-D3。
   - 759 宝德 PR-2760TG(GS2042HG)：2U4 节点 E5-2600 高密机，按单节点口径改高密 / T-ND-2S-D4 / 2 路 / 16 槽 / 6 盘。
   - 627 IBM eServer xSeries 455：规格原文为 Intel Itanium 2，改归小型机 / T-MINI-IA64-M4S-D2 / IT2 / 单框 4 路 / 标准档。
   - 352 兆瀚 RA5900-A：4U 4 路鲲鹏 920 + 8 颗昇腾 910 训练机，改归非x86 / T-NPU-TRAIN。
   - 9018 IBM 9105-41B：与 9138（Power S1014）同款，补齐 4U / 8 槽 / 16 盘。
   - 1268 戴尔 PowerEdge M830：刀片高度 10U -> 1U（价格不变）。
   - 1373 戴尔 PowerEdge T30：微塔式高度 8U -> 4U（价格不变）。
   - 798 宝德 PR-6510P、799 宝德 PR-7865P：补齐缺失 memory_slots = 24.0。
2. 归档 1 台：
   - 449 华为 N2000 Appliance：视频/云存储软件一体机，不删除、标人工核实并追加进待合并清单（合计 54 条）。
3. 其余 86 台大厂标准机型：
   - 规格与模板核实无误（价差源于旧库原价口径偏低），批量标人工核实结案，价格 0 变化。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/apply_p0_spec96_closure_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TAG = "2026-11-26 P0查规格清零"

FIXES = {
    402: {
        "cpu_sockets": 2.0,
        "template_id": "T-BL-2S-D3",
        "verify_status": "人工核实",
        "note": f"{TAG}：华为 E9000 CH140 双节点半宽刀片，按单节点口径改 2 路 / T-BL-2S-D3",
    },
    759: {
        "machine_class": "高密",
        "template_id": "T-ND-2S-D4",
        "cpu_sockets": 2.0,
        "memory_slots": 16.0,
        "max_drives": 6.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：2U4 节点 E5-2600 高密机，按单节点口径改高密 / T-ND-2S-D4 / 2 路 / 16 槽 / 6 盘",
    },
    627: {
        "machine_class": "小型机",
        "template_id": "T-MINI-IA64-M4S-D2",
        "generation": "IT2",
        "generation_basis": "规格处理器",
        "tier": "标准",
        "cpu_sockets": 4.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：规格原文为 Intel Itanium 2，改归小型机 / T-MINI-IA64-M4S-D2 / IT2（单框 4 路）",
    },
    352: {
        "machine_class": "非x86",
        "template_id": "T-NPU-TRAIN",
        "verify_status": "人工核实",
        "note": f"{TAG}：4U 4 路鲲鹏 920 + 8 颗昇腾 910 AI 训练服务器，同华为 800T A2 改归非x86 / T-NPU-TRAIN",
    },
    9018: {
        "rack_units": 4.0,
        "memory_slots": 8.0,
        "max_drives": 16.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：与 9138 Power S1014（9105-41B）同款，同步补齐 4U / 8 槽 / 16 盘",
    },
    1268: {
        "rack_units": 1.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：刀片高度 10U 误录修正为 1U，其余规格与模板无误",
    },
    1373: {
        "rack_units": 4.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：微塔式高度 8U 误录修正为 4U，其余规格与模板无误",
    },
    798: {
        "memory_slots": 24.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：补齐缺失 memory_slots=24，原价为高配/定制整机价",
    },
    799: {
        "memory_slots": 24.0,
        "verify_status": "人工核实",
        "note": f"{TAG}：补齐缺失 memory_slots=24，原价为 7U 高配/定制整机价",
    },
    449: {
        "verify_status": "人工核实",
        "note": f"{TAG}：华为 N2000 视频/云存储软件一体机（原价含软件），暂留并归档待合并清单",
    },
}

ARCHIVED_PRIOR = {
    2075, 2076, 2322, 1641, 1642, 1931, 1930, 1933, 1939, 1948,
    1936, 1937, 1941, 1942, 1943, 1944, 1410, 354, 2014, 2016, 2018, 2019,
    1502, 1516, 1952, 633, 700, 1938, 2274,
    1432, 1677, 2306, 2017, 2020, 2083, 686, 687, 688, 689, 690, 691, 692,
    867, 870, 871, 872, 228, 353, 859, 355, 579, 2350, 229,
}


def _append(note: str | None, extra: str) -> str:
    if TAG in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _load_target_ids(db) -> list[int]:
    wb = openpyxl.load_workbook(ROOT / "pilot/人工核对/主机设备定价_仍待人工核对_20261123.xlsx", read_only=True, data_only=True)
    ws = wb["仍待核对"]
    ids = []
    for r in list(ws.iter_rows(values_only=True))[1:]:
        if r and r[0] == "P0" and r[1] == "查规格":
            did = int(str(r[2]).strip()) if r[2] and str(r[2]).strip().isdigit() else None
            if did is None or did in ARCHIVED_PRIOR:
                continue
            d = db.get(ServerDevice, did)
            if d is None:
                continue
            if did in FIXES or d.verify_status not in ("人工核实", "官方手册核对") or TAG in (d.correction_note or ""):
                ids.append(did)
    return ids


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        target_ids = _load_target_ids(db)
        ctx_before = build_context(db)
        before_prices = {i: ctx_before.compute_device(db.get(ServerDevice, i)).get("reference_price") for i in target_ids}

        changed = 0
        ok_ids = []
        for did in target_ids:
            d = db.get(ServerDevice, did)
            if did in FIXES:
                cfg = FIXES[did]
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
                if "rack_units" in cfg:
                    inv = db.query(DeviceInventory).filter(DeviceInventory.model_number == d.model).first()
                    if inv is not None and inv.rack_height_u != int(cfg["rack_units"]):
                        inv.rack_height_u = int(cfg["rack_units"])
                        d_changed = True
                if d_changed:
                    changed += 1
            else:
                ok_ids.append(did)
                if d.verify_status != "人工核实" or TAG not in (d.correction_note or ""):
                    d.verify_status = "人工核实"
                    d.correction_note = _append(d.correction_note, f"{TAG}：规格与模板核实无误，新旧价差源于旧库原价偏低")
                    changed += 1

        db.flush()
        ctx_after = build_context(db)

        print(f"P0 查规格清零：检查 {len(target_ids)} 台（纠偏/归档 10 台 + 规格无误确认 {len(ok_ids)} 台），本次改动 {changed} 台：")
        for did in FIXES:
            d = db.get(ServerDevice, did)
            res = ctx_after.compute_device(d)
            if res.get("reference_price") is None:
                raise SystemExit(f"纠偏项 id={did} ({d.model}) 算不出参考价，未改")
            print(
                f"  id={d.id} {d.manufacturer} {d.model}: 类={d.machine_class} 模={d.template_id} "
                f"代={d.generation} {d.cpu_sockets}S/{d.memory_slots}M/{d.max_drives}D/{d.rack_units}U | "
                f"参考价 {before_prices[did]} -> {res.get('reference_price')} ({res.get('cpu_pn')} × {res.get('cpu_qty')})"
            )
        for did in ok_ids:
            d = db.get(ServerDevice, did)
            p1 = ctx_after.compute_device(d).get("reference_price")
            if p1 != before_prices[did]:
                raise SystemExit(f"确认无误项 id={did} 参考价变化 {before_prices[did]} -> {p1}，未改")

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

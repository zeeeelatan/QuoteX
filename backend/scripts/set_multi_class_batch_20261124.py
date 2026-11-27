"""16 台 4/8 路主机类别改为多路（人工核对批量，2026-11-24）。

用户在选择卡片中确认：这些机器路数已是 4 或 8，类别仍为主流机架(1-2路)。
只改类别为多路(4/8路)。模板、代际、路数、内存槽、盘位、高度和价格不动。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_multi_class_batch_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

OLD_CLASS = "主流机架(1-2路)"
NEW_CLASS = "多路(4/8路)"
NOTE = "2026-11-24 用户批量确认：路数已是 4/8 路，类别由主流机架(1-2路)改为多路(4/8路)。模板和价格未改"
# id, 厂商, 型号, 模板, 代际, 路数
ROWS = (
    (54, "联想/Lenovo", "万全 R512 G2", "T-R1-4S-D2", "OLD", 4),
    (323, "云达/QCT", "Q72D-2U", "T-R2-4S-D4", "CL", 4),
    (352, "兆瀚/ZHAOHAN", "RA5900-A", "T-R4-4S-D4", "KP", 4),
    (657, "宁畅/Nettrix", "R840 G50", "T-R4-4S-D5", "SPR", 4),
    (759, "宝德/PowerLeader", "PR-2760TG(GS2042HG)", "T-R2-8S-D4", "HSW", 8),
    (776, "宝德/PowerLeader", "PR-4880G", "T-R4-4S-D4", "HSW", 4),
    (809, "富士通/Fujitsu", "2800E3", "T-R5-8S-D4", "HSW", 8),
    (810, "富士通/Fujitsu", "3800B2", "T-R5-8S-D4", "CL", 8),
    (844, "富士通/Fujitsu", "RX500 S7", "T-R4-4S-D3", "SNB", 4),
    (846, "富士通/Fujitsu", "RX900 S2", "T-R5-8S-D3", "NHM", 8),
    (1487, "新华三/H3C", "R6600 G2", "T-R2-4S-D4", "HSW", 4),
    (1539, "曙光/Sugon", "CB80-G20", "T-BL-4S-D3", "SNB", 4),
    (1540, "曙光/Sugon", "CB85-G10", "T-BL-4S-D3", "NHM", 4),
    (1597, "曙光/Sugon", "R4280-AD1", "T-R2-4S-D2", "OLD", 4),
    (1598, "曙光/Sugon", "R4380A", "T-R2-4S-D2", "OLD", 4),
    (1965, "清华同方/THTF", "TR920", "T-R4-4S-D3", "SNB", 4),
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        ctx = build_context(db)
        changed = 0
        for device_id, mfr, model, template, generation, sockets in ROWS:
            device = db.get(ServerDevice, device_id)
            if device is None or device.manufacturer != mfr or device.model != model:
                raise SystemExit(f"id {device_id} 不是 {mfr} {model}，未改")
            if device.template_id != template or device.generation != generation or device.cpu_sockets != sockets:
                raise SystemExit(f"id {device_id} 模板、代际或路数已变，未改")
            if device.machine_class not in (OLD_CLASS, NEW_CLASS):
                raise SystemExit(f"id {device_id} 类别是 {device.machine_class}，未改")
            before = ctx.compute_device(device).get("reference_price")
            slots, drives, height = device.memory_slots, device.max_drives, device.rack_units
            if device.machine_class != NEW_CLASS:
                device.machine_class = NEW_CLASS
                device.correction_note = _append(device.correction_note, NOTE)
                changed += 1
                print(f"{device_id} {model}：类别 {OLD_CLASS}→{NEW_CLASS}")
            else:
                print(f"{device_id} {model} 类别已是 {NEW_CLASS}")
            db.flush()
            after = ctx.compute_device(device).get("reference_price")
            if after != before or device.memory_slots != slots or device.max_drives != drives or device.rack_units != height:
                raise SystemExit(f"id {device_id} 参考价 {before}→{after} 或其他字段变动，未改")
            print(f"    参考价 {before} → {after}")
        print(f"共 {changed} 台待写入，{len(ROWS) - changed} 台已是多路")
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

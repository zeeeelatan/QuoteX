"""超微 SYS-510P-WT 改为单路机架（人工核对 2244，2026-11-23）。

官网：单路第 3 代至强可扩展、8 条 DDR4、1U。用户确认只改类别和定义。
类别 高密→主流机架(1-2路)，定义 高密节点服务器→1U 单路机架服务器。
模板 T-R1-1S-D4、盘位、代际和价格不动。单路 ICX 仍用 CPU-E-2336，不新建至强可扩展键。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_sys_510p_wt_rack_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 2244
MODEL = "SYS-510P-WT"
OLD_CLASS = "高密"
NEW_CLASS = "主流机架(1-2路)"
OLD_DEF = "高密节点服务器"
NEW_DEF = "1U 单路机架服务器"
TEMPLATE = "T-R1-1S-D4"
NOTE = ("2026-11-23 官网为 1U 单路机架，不是高密节点。"
        "类别 高密→主流机架(1-2路)，定义改为 1U 单路机架服务器。"
        "模板未改；单路 ICX 仍用 CPU-E-2336，未建第 3 代至强可扩展单路键")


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
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or "超微" not in (device.manufacturer or "") or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是超微 {MODEL}，未改")
        if device.template_id != TEMPLATE or device.generation != "ICX" or device.cpu_sockets != 1:
            raise SystemExit(f"id {DEVICE_ID} 模板、代际或路数已变，未改")
        if device.memory_slots != 8 or device.max_drives != 6 or device.rack_units != 1:
            raise SystemExit(f"id {DEVICE_ID} 内存槽、盘位或高度已变，未改")
        if device.machine_class not in (OLD_CLASS, NEW_CLASS):
            raise SystemExit(f"id {DEVICE_ID} 类别是 {device.machine_class}，未改")
        if (device.official_definition or "") not in (OLD_DEF, NEW_DEF):
            raise SystemExit(f"id {DEVICE_ID} 定义是 {device.official_definition}，未改")
        done = device.machine_class == NEW_CLASS and device.official_definition == NEW_DEF
        before = build_context(db).compute_device(device).get("reference_price")
        if not done:
            device.machine_class = NEW_CLASS
            device.official_definition = NEW_DEF
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：类别 {OLD_CLASS}→{NEW_CLASS}，定义 {OLD_DEF}→{NEW_DEF}")
        else:
            print(f"{DEVICE_ID} 已是 {NEW_CLASS} / {NEW_DEF}")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-E-2336" and after.get("cpu_qty") == 1
        if price != 22000 or before != price or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')}，未改"
            )
        print(f"参考价 {before} → {price}；CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}")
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

"""曙光 EP450-GF 改回小型机（人工核对 1546，2026-11-23）。

规格产品名是「曙光天演 EP450-GF 小型机」，处理器是 AMD Opteron 8000。
用户确认类别改回小型机。小型机价格模型没有 Opteron 平台，模板 T-R2-4S-D2、
代际和路数不动，参考价因此不变。产品定义从「国产/ARM服务器」改为天演小型机。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_ep450_gf_mini_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402

DEVICE_ID = 1546
MODEL = "EP450-GF"
OLD_CLASS = "多路(4/8路)"
NEW_CLASS = "小型机"
OLD_DEF = "国产/ARM服务器"
NEW_DEF = "曙光天演小型机（AMD Opteron 8000）"
NOTE = "2026-11-23 用户确认改回小型机。规格产品名为天演小型机、处理器为 Opteron 8000。小型机价格模型没有 Opteron 平台，模板 T-R2-4S-D2、代际和路数未改，参考价不变。产品定义由国产/ARM服务器改为天演小型机"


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
        if device is None or "曙光" not in (device.manufacturer or "") or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是曙光 {MODEL}，未改")
        if device.machine_class not in (OLD_CLASS, NEW_CLASS):
            raise SystemExit(f"id {DEVICE_ID} 类别是 {device.machine_class}，未改")
        if device.template_id != "T-R2-4S-D2":
            raise SystemExit(f"id {DEVICE_ID} 模板是 {device.template_id}，未改")
        changed = False
        if device.machine_class == OLD_CLASS:
            device.machine_class = NEW_CLASS
            changed = True
            print(f"{DEVICE_ID}：类别 {OLD_CLASS} → {NEW_CLASS}")
        else:
            print(f"{DEVICE_ID} 类别已是 {NEW_CLASS}")
        if device.official_definition == OLD_DEF:
            device.official_definition = NEW_DEF
            changed = True
            print(f"{DEVICE_ID}：产品定义 {OLD_DEF} → {NEW_DEF}")
        elif device.official_definition == NEW_DEF:
            print(f"{DEVICE_ID} 产品定义已是天演小型机")
        else:
            raise SystemExit(f"id {DEVICE_ID} 产品定义是 {device.official_definition}，未改")
        if changed:
            device.correction_note = _append(device.correction_note, NOTE)
        print(f"模板 {device.template_id}、代际 {device.generation}、路数 {device.cpu_sockets:g} 未改")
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

"""去掉定价库里错误的型号写法 ProLiant DL DL325 Gen11（2026-11-23）。

设备库、规格库、报价匹配里已经有「DL325 Gen11」。定价库只有这一条（id 1022），
型号字段多写了系列名。把型号改成 DL325 Gen11，不删除这条定价记录。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/rename_dl325_gen11_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402

MFR = "惠普&慧与/HP&HPE"
BAD = "ProLiant DL DL325 Gen11"
GOOD = "DL325 Gen11"
DEVICE_ID = 1022
NOTE = "2026-11-23 型号去掉重复的系列名 ProLiant DL，改为 DL325 Gen11；设备库、规格库、报价匹配中该型号已存在，未删定价记录"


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
        checks = [
            ("设备库", db.query(DeviceInventory).filter_by(manufacturer=MFR, model_number=GOOD).count()),
            ("规格库", db.query(DeviceSpecProduct).filter_by(manufacturer=MFR, model=GOOD).count()),
            ("报价匹配", db.query(LenovoFrameworkModel).filter_by(brand=MFR, model=GOOD).count()),
        ]
        missing = [name for name, n in checks if n < 1]
        if missing:
            raise SystemExit("还没有「DL325 Gen11」：" + "、".join(missing) + "，未改")
        print("已有 DL325 Gen11：" + "，".join(f"{name} {n} 条" for name, n in checks))

        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR:
            raise SystemExit(f"id {DEVICE_ID} 不是惠普设备，未改")
        if device.model not in (BAD, GOOD):
            raise SystemExit(f"id {DEVICE_ID} 型号是 {device.model}，未改")
        other = (db.query(ServerDevice).filter(ServerDevice.manufacturer == MFR, ServerDevice.model == GOOD,
                                                ServerDevice.id != DEVICE_ID).count())
        if other:
            raise SystemExit(f"定价库另有 {other} 条 DL325 Gen11，未改")
        if device.model == BAD:
            device.model = GOOD
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"定价库 {DEVICE_ID}：{BAD} → {GOOD}")
        else:
            print(f"定价库 {DEVICE_ID} 已是 {GOOD}")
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

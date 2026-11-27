"""去掉定价库型号里重复的「ProLiant DL」（2026-11-23）。

型号以「ProLiant DL DL」开头的，改成去掉第一段「ProLiant DL 」后的名称
（如 ProLiant DL DL560 G8 → DL560 G8）。设备库、规格库、报价匹配里须已有该短名，
且定价库没有另一条同名记录。不删除记录，不改价格。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/rename_proliant_dl_prefix_20261123.py [--apply]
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

PREFIX = "ProLiant DL DL"
DROP = "ProLiant DL "
NOTE = "2026-11-23 型号去掉重复的系列名 ProLiant DL；设备库、规格库、报价匹配中该型号已存在，未删定价记录"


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
        rows = (db.query(ServerDevice).filter(ServerDevice.model.like(PREFIX + "%"))
                .order_by(ServerDevice.id).all())
        blocked = []
        planned = []
        for d in rows:
            good = d.model[len(DROP):]
            if "惠普" not in (d.manufacturer or ""):
                blocked.append(f"{d.id} 厂商不是惠普")
                continue
            if not good or good == d.model:
                blocked.append(f"{d.id} 去前缀后型号为空")
                continue
            inv = db.query(DeviceInventory).filter_by(manufacturer=d.manufacturer, model_number=good).count()
            spec = db.query(DeviceSpecProduct).filter_by(manufacturer=d.manufacturer, model=good).count()
            frm = db.query(LenovoFrameworkModel).filter_by(brand=d.manufacturer, model=good).count()
            other = (db.query(ServerDevice).filter(ServerDevice.manufacturer == d.manufacturer,
                                                    ServerDevice.model == good, ServerDevice.id != d.id).count())
            if inv < 1 or spec < 1 or frm < 1 or other:
                blocked.append(f"{d.id} {d.model}：设备库 {inv}，规格库 {spec}，报价匹配 {frm}，定价库另有 {other}")
                continue
            planned.append((d, good))
        print(f"待改 {len(planned)} 条，不能改 {len(blocked)} 条")
        for line in blocked:
            print("  跳过 " + line)
        if blocked:
            db.rollback()
            raise SystemExit("有不能改的型号，未写库")
        for d, good in planned:
            print(f"  {d.id} {d.model} → {good}")
            d.model = good
            d.correction_note = _append(d.correction_note, NOTE)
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

"""甲骨文 Blade X3-2B 确认不改规格，并加上别名 Blade X6270 M3（2026-11-23）。

用户确认 id 1987 的模板与规格一致。Blade X6270 M3 是同一型号的旧称，
写入定价库别名和报价匹配别名。不改模板、代际和价格。
不改 BLADE X6270、BLADE X6270 M2。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_blade_x6270_m3_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.lenovo_framework import normalize_alias  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DEVICE_ID = 1987
FRAME_ID = 8669
MFR = "甲骨文&SUN/ORACLE&SUN"
MODEL = "BLADE X3-2B"
ALIAS = "Blade X6270 M3"
RAW_ALIASES = (
    "Blade X6270 M3",
    "BLADE X6270 M3",
    "Sun Blade X6270 M3",
    "甲骨文 Blade X6270 M3",
    "甲骨文&SUN/ORACLE&SUN Blade X6270 M3",
)
NOTE = "2026-11-23 用户确认规格与模板一致，并将 Blade X6270 M3 作为本型号别名"


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _device_aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} {MODEL}，未改")
        if device.template_id != "T-BL-2S-D3" or device.generation != "SNB" or device.cpu_sockets != 2:
            raise SystemExit(f"id {DEVICE_ID} 模板或代际已变，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model != MODEL:
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 {MODEL}，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        names = _device_aliases(device.alias)
        if ALIAS not in names:
            device.alias = "；".join(names + [ALIAS])
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID} 别名增加：{ALIAS}")
        else:
            print(f"{DEVICE_ID} 别名已含 {ALIAS}")
        wanted = []
        for raw in RAW_ALIASES:
            key = normalize_alias(raw)
            if key and key not in wanted:
                wanted.append(key)
        current = list(frame.aliases or [])
        missing = [key for key in wanted if key not in current]
        if missing:
            frame.aliases = current + missing
            print(f"匹配表 {FRAME_ID} 别名增加 {len(missing)} 条")
        else:
            print(f"匹配表 {FRAME_ID} 别名已含 {ALIAS}")
        db.flush()
        after = build_context(db).compute_device(device).get("reference_price")
        if before != after:
            raise SystemExit(f"参考价由 {before} 变为 {after}，未改")
        print(f"参考价 {before} → {after}；模板 {device.template_id} 未改")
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

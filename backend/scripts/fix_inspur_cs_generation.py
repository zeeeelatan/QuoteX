"""浪潮 CS 系列信创服务器代际修正（2026-11-17）。

中国银联成交样本暴露：CS5280H3 为海光平台，设备库代际却是 SPR。复查浪潮 CS 系列，
型号尾字母即 CPU 平台：H 海光、K 鲲鹏、F 飞腾、Z 兆芯，原代际 SPR / CL 均为误标。

用法（在 backend 目录）：
    venv/bin/python scripts/fix_inspur_cs_generation.py          # 预览，不写库
    venv/bin/python scripts/fix_inspur_cs_generation.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from fix_lenovo_server_devices import apply_fields, build_context, price_text  # noqa: E402

TODAY = "2026-11-17"
PLATFORM = {"H": ("HYGON", "海光"), "K": ("KP", "鲲鹏"), "F": ("FT64", "飞腾"), "Z": ("ZX", "兆芯")}
CS_RE = re.compile(r"^CS\d{4}([HKFZ])\d?$")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        ctx_before = build_context(db)
        for dev in db.query(ServerDevice).filter(ServerDevice.model.like("CS%")).order_by(ServerDevice.model):
            m = CS_RE.match(dev.model)
            if not m:
                continue
            gen, name = PLATFORM[m.group(1)]
            if dev.generation == gen:
                continue
            before = price_text(ctx_before.compute_device(dev))
            note = f"型号尾字母 {m.group(1)} 为{name}平台，代际 {dev.generation} → {gen}"
            changes = apply_fields(dev, {"generation": gen})
            tagged = f"{TODAY} {note}"
            dev.correction_note = f"{dev.correction_note}；{tagged}" if dev.correction_note else tagged
            db.flush()
            after = price_text(build_context(db).compute_device(dev))
            print(f"{dev.id} {dev.model}（{dev.template_id}）：{'；'.join(changes)}\n    {before} → {after}")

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

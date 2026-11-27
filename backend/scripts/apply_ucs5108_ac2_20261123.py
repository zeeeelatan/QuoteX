"""UCS 5108 按人工确认的 AC2 写入停售、停保（EOL15630）。

2461 UCS 5108 与 2462 UCS 5108刀箱是同一台机箱的两条记录，都用 UCSB-5108-AC2：
停售 2025-12-31，停保 2030-12-31。不填第三方维保，也不改价格。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/apply_ucs5108_ac2_20261123.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TODAY = "2026-11-23"
ROWS = {2461: "UCS 5108", 2462: "UCS 5108刀箱"}
EOS = date(2025, 12, 31)
EOSL = date(2030, 12, 31)
BASIS = "EOL15630：停售、停保 官方EOL公告（UCSB-5108-AC2）"
NOTE = f"{TODAY} 人工确认供电为 UCSB-5108-AC2，停售 2025-12-31、停保 2030-12-31（EOL15630）"
SOURCE = ("https://www.cisco.com/c/en/us/products/collateral/servers-unified-computing/"
          "ucs-b-series-blade-servers/ucs-b200-m6-5108-blade-server-chassis-eol.html")


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if len(BASIS) > 64:
        raise SystemExit(f"日期依据超过 64 字：{len(BASIS)}")
    db = SessionLocal()
    try:
        ctx = build_context(db)
        for did, model in ROWS.items():
            d = db.get(ServerDevice, did)
            if d is None or (d.model or "").strip() != model:
                raise SystemExit(f"id {did} 不是 {model}，未改")
            target = {"eos_date": EOS, "eosl_date": EOSL, "date_basis": BASIS}
            if not d.source_url:
                target["source_url"] = SOURCE
            diff = [(k, getattr(d, k), v) for k, v in target.items() if getattr(d, k) != v]
            for k, _, v in diff:
                setattr(d, k, v)
            d.correction_note = _append(d.correction_note, NOTE)
            status = ctx.compute_device(d).get("lifecycle_status")
            print(f"{did} {model}：" + ("，".join(f"{k} {o}→{v}" for k, o, v in diff) or "无字段变化")
                  + f"；生命周期 {status}")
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

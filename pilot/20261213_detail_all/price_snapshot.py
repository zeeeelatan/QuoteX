#!/usr/bin/env python3
"""详情页统一改版验收：全库重算七个设备库的价格并对比改版前后，差异应为 0。

只读，不写库。

用法：
    python pilot/20261213_detail_all/price_snapshot.py snapshot --out before.json
    python pilot/20261213_detail_all/price_snapshot.py compare before.json after.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models.facility_pricing import FacilityDevice  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.models.other_pricing import OtherDevice  # noqa: E402
from app.models.security_pricing import SecurityDevice  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.models.software_pricing import SoftwareDevice  # noqa: E402
from app.models.storage_pricing import StorageDevice  # noqa: E402
from app.facility_pricing.engine import load_facility_context  # noqa: E402
from app.network_pricing.engine import load_network_context  # noqa: E402
from app.other_pricing.engine import load_other_context  # noqa: E402
from app.routers.server_pricing import build_context as load_server_context  # noqa: E402
from app.security_pricing.engine import load_security_context  # noqa: E402
from app.software_pricing.engine import load_software_context  # noqa: E402
from app.storage_pricing.engine import load_storage_context  # noqa: E402

LIBRARIES = {
    "server": (ServerDevice, load_server_context,
               ("reference_price", "corrected_price", "anchor_price", "full_price", "adjust_price", "base_price")),
    "storage": (StorageDevice, load_storage_context, ("standard_price", "standard_exact", "full_price", "full_exact")),
    "other": (OtherDevice, load_other_context, ("standard_price", "standard_exact", "full_price", "full_exact")),
    "network": (NetworkDevice, load_network_context, ("standard_price", "standard_exact", "full_price", "full_exact")),
    "security": (SecurityDevice, load_security_context, ("standard_price", "standard_exact", "full_price", "full_exact")),
    "facility": (FacilityDevice, load_facility_context, ("standard_price", "standard_exact", "full_price", "full_exact")),
    "software": (SoftwareDevice, load_software_context, ("standard_price", "standard_exact", "full_price", "full_exact")),
}


def _num(v: Any):
    return None if v is None else round(float(v), 4)


def take_snapshot() -> Dict[str, Dict[str, Dict[str, Any]]]:
    db = SessionLocal()
    try:
        out: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for lib, (model, loader, keys) in LIBRARIES.items():
            ctx = loader(db)
            rows: Dict[str, Dict[str, Any]] = {}
            for d in db.query(model).order_by(model.id).all():
                res = ctx.compute_device(d)
                rows[str(d.id)] = {"model": d.model, **{k: _num(res.get(k)) for k in keys}}
            out[lib] = rows
        return out
    finally:
        db.close()


def compare(before: Dict[str, Any], after: Dict[str, Any]) -> int:
    total_diff = 0
    for lib in LIBRARIES:
        b, a = before.get(lib, {}), after.get(lib, {})
        priced = sum(1 for r in b.values() if any(v is not None for k, v in r.items() if k != "model"))
        diffs = []
        for did in sorted(set(b) | set(a), key=int):
            if b.get(did) != a.get(did):
                diffs.append((did, b.get(did), a.get(did)))
        total_diff += len(diffs)
        print(f"{lib:9s} 设备 {len(b):5d}（有价 {priced:5d}）→ {len(a):5d}，差异 {len(diffs)}")
        for did, x, y in diffs[:10]:
            print(f"    #{did}: {x} -> {y}")
    print(f"合计差异 {total_diff}")
    return total_diff


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--out", required=True)
    c = sub.add_parser("compare")
    c.add_argument("before")
    c.add_argument("after")
    args = ap.parse_args()
    if args.cmd == "snapshot":
        snap = take_snapshot()
        Path(args.out).write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
        print({k: len(v) for k, v in snap.items()})
    else:
        load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))  # noqa: E731
        sys.exit(1 if compare(load(args.before), load(args.after)) else 0)


if __name__ == "__main__":
    main()

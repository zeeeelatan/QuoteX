"""按试算确认写库：存储 Dell 价只落 Dell 自有件。

  cd backend && python -m scripts.dell_storage_own_parts_writeback_20261213 --write
  cd backend && python -m scripts.dell_storage_own_parts_writeback_20261213 --verify-only

写库内容（同试算）：
1. 共用规格件 STO-CTL/FRM-HYB-E* 恢复 =P_STO_*。
2. 403-BCPD / DELL-FRM-ME5012 / DELL-FRM-ME5024 挂 ME5212 默认配置器含税价。
3. ME5012/24/5212/5224、ME4012/4024 配置器默认控+框；ME4 generation_coef=0.7416。
4. 写前 pg_dump；写后与试算表「标配试算价/满配试算价」逐台比对，差异应为 0；
   抽检主机价格不变。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(SCRIPTS))

from openpyxl import load_workbook  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.models.pricing_catalog import PartPriceEvidence  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.models.storage_pricing import StorageDevice, StoragePricingPart  # noqa: E402

from dell_storage_own_parts_trial_20261213 import (  # noqa: E402
    DELL_OWN_PRICES, FRM_TAX, ME4_GEN, ME5_LIVE,
    apply_me_configurators, compute_all, restore_shared_specs,
)
from dell_tax_inclusive_preview_20261211 import compute_server, load_server_ctx  # noqa: E402

TRIAL_XLSX = ROOT / "outputs" / "存储Dell价只落Dell自有件_试算_20261213.xlsx"
DUMP_DIR = ROOT / "pilot" / "Dell价格基准_20261213"
STAMP = "2026-12-13"
WRITE_NOTE = "写库：Dell 价只落自有件，配置器默认控/框"
DISK_NOTE = "写库：自 ME5 同源型号复制硬盘选项"


def pg_dump(path: Path) -> None:
    url = engine.url
    env = dict(os.environ, PGPASSWORD=url.password or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "pg_dump", "-h", url.host or "localhost", "-p", str(url.port or 5432),
        "-U", url.username, "-Fc", "-f", str(path), url.database,
    ]
    subprocess.run(cmd, check=True, env=env)


def ensure_me5024_evidence(db: Session) -> PartPriceEvidence:
    """为 DELL-FRM-ME5024 派生本 PN 证据（金额暂同 ME5012 机框）。"""
    src = db.query(PartPriceEvidence).filter(PartPriceEvidence.id == 9108).one()
    title = "DELL-FRM-ME5024 Dell 默认配置器含税新品价（暂同 ME5012 机框）"
    found = (
        db.query(PartPriceEvidence)
        .filter(
            PartPriceEvidence.domain == "存储",
            PartPriceEvidence.pn == "DELL-FRM-ME5024",
            PartPriceEvidence.price_kind == "新品",
            PartPriceEvidence.source_type == "推算",
            PartPriceEvidence.title == title,
        )
        .one_or_none()
    )
    fields = dict(
        site=src.site, order_code=src.order_code, url=src.url,
        raw_price=src.raw_price, currency=src.currency, tax_included=src.tax_included,
        fx_rate=src.fx_rate, price_cny_ex_tax=src.price_cny_ex_tax,
        derivation=(
            f"暂用证据 #{src.id}（DELL-FRM-ME5012）同额。24 盘框待 ME5024/ME5224 默认配置器"
            f"独立拆价；含税成交 {FRM_TAX} = 不含税 {src.price_cny_ex_tax} × 1.13。"
        ),
        collected_at=src.collected_at or date(2026, 12, 11),
        confidence=src.confidence or "中",
        note="D-069 写库：Dell 价只落自有件；ME5024 机框暂锚 ME5212 拆价。",
    )
    if found:
        for k, v in fields.items():
            setattr(found, k, v)
        return found
    row = PartPriceEvidence(
        domain="存储", pn="DELL-FRM-ME5024", price_kind="新品", source_type="推算",
        title=title, **fields,
    )
    db.add(row)
    db.flush()
    return row


def apply_write(db: Session) -> Dict[str, Any]:
    restored = restore_shared_specs(db)
    # 写库备注覆盖试算备注前缀
    for pn in restored:
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).one()
        if part.remark and part.remark.startswith("恢复写 Dell 价之前"):
            part.remark = part.remark.replace("恢复写 Dell 价之前", "写库恢复共用规格", 1)

    ev5024 = ensure_me5024_evidence(db)
    # 挂 ME5024 证据后再写自有件价
    plan = dict(DELL_OWN_PRICES)
    plan["DELL-FRM-ME5024"] = {
        **DELL_OWN_PRICES["DELL-FRM-ME5024"],
        "price_evidence_id": ev5024.id,
        "price_source": (
            f"暂用 ME5212 默认配置器拆机框含税（证据 #{ev5024.id}；同 DELL-FRM-ME5012；"
            "24 盘框待独立证据）"
        ),
        "remark": (
            f"写库：Dell 自有件。24 盘框暂与 12 盘框同价 {FRM_TAX}。"
            f"证据 #{ev5024.id}。待 ME5024/ME5224 默认配置器证据后再拆。"
        ),
    }
    # 直接套用（含更新后的 ME5024）
    from dell_storage_own_parts_trial_20261213 import apply_part_fields
    touched = []
    for pn, fields in plan.items():
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).one()
        apply_part_fields(part, fields)
        touched.append(pn)
    db.flush()

    cfg = apply_me_configurators(db)
    # 把试算 note 改成写库 note
    from app.models.storage_pricing import StorageDeviceOption
    for o in db.query(StorageDeviceOption).filter(
        StorageDeviceOption.note.like("试算：%")
    ).all():
        o.note = o.note.replace("试算：", "写库：", 1)
    db.flush()
    return {
        "restored_specs": restored,
        "dell_own_parts": touched,
        "me5024_evidence_id": ev5024.id,
        "config": cfg,
    }


def load_trial_expected() -> Dict[int, Dict[str, Any]]:
    wb = load_workbook(TRIAL_XLSX, data_only=True)
    ws = wb["全库型号"]
    # headers: id ... 标配现价, 标配试算价, ... 满配现价, 满配试算价
    headers = [c.value for c in ws[1]]
    idx = {h: i for i, h in enumerate(headers)}
    out = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0] is None:
            continue
        did = int(row[0])
        out[did] = {
            "model": row[idx["型号"]],
            "mfr": row[idx["厂商"]],
            "std": row[idx["标配试算价"]],
            "full": row[idx["满配试算价"]],
            "before_std": row[idx["写Dell前标配"]],
        }
    return out


def verify_storage(got: Dict[int, Dict[str, Any]], expected: Dict[int, Dict[str, Any]],
                   tol: float = 0.51) -> Dict[str, Any]:
    samples: List[Dict[str, Any]] = []
    diff_n = 0
    seen = 0
    for did, exp in expected.items():
        g = got.get(did)
        seen += 1
        if g is None:
            diff_n += 1
            if len(samples) < 12:
                samples.append({"id": did, "reason": "missing_after"})
            continue
        ok_std = (
            (g["std"] is None and exp["std"] is None)
            or (g["std"] is not None and exp["std"] is not None
                and abs(float(g["std"]) - float(exp["std"])) < tol)
        )
        ok_full = (
            (g["full"] is None and exp["full"] is None)
            or (g["full"] is not None and exp["full"] is not None
                and abs(float(g["full"]) - float(exp["full"])) < tol)
        )
        if not (ok_std and ok_full):
            diff_n += 1
            if len(samples) < 12:
                samples.append({
                    "id": did, "model": exp["model"],
                    "exp_std": exp["std"], "got_std": g["std"],
                    "exp_full": exp["full"], "got_full": g["full"],
                })
    return {"seen": seen, "diffs": diff_n, "samples": samples, "ok": diff_n == 0}


def verify_other_brands_vs_before(got: Dict[int, Dict[str, Any]],
                                  expected: Dict[int, Dict[str, Any]],
                                  tol: float = 0.51) -> Dict[str, Any]:
    """其他品牌写后标配应等于试算表「写Dell前标配」。"""
    bad = []
    n = 0
    for did, exp in expected.items():
        mfr = exp.get("mfr") or ""
        if "dell" in mfr.lower() or "戴尔" in mfr or "emc" in mfr.lower():
            continue
        n += 1
        g = got.get(did)
        if g is None or exp["before_std"] is None or g["std"] is None:
            if g and g["std"] is None and exp["before_std"] is None:
                continue
            bad.append({"id": did, "model": exp["model"], "reason": "null"})
            continue
        if abs(float(g["std"]) - float(exp["before_std"])) >= tol:
            if len(bad) < 15:
                bad.append({
                    "id": did, "model": exp["model"],
                    "before": exp["before_std"], "got": g["std"],
                })
    return {"checked": n, "bad": len(bad), "samples": bad, "ok": len(bad) == 0}


def snapshot_hosts(db: Session) -> Dict[int, Tuple[Any, Any]]:
    devices = db.query(ServerDevice).order_by(ServerDevice.id).all()
    return {
        i: (r["std"], r["full"])
        for i, r in compute_server(load_server_ctx(db), devices).items()
    }


def verify_hosts(before: Dict[int, Tuple[Any, Any]], after: Dict[int, Tuple[Any, Any]]) -> Dict[str, Any]:
    diffs = []
    for did, b in before.items():
        a = after.get(did)
        if a != b:
            if len(diffs) < 10:
                diffs.append({"id": did, "before": b, "after": a})
    return {"checked": len(before), "diffs": len(diffs), "samples": diffs, "ok": len(diffs) == 0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--verify-only", action="store_true")
    args = ap.parse_args()
    if not args.write and not args.verify_only:
        ap.error("需要 --write 或 --verify-only")
    if not TRIAL_XLSX.exists():
        raise SystemExit(f"缺少试算表 {TRIAL_XLSX}")

    db = SessionLocal()
    summary: Dict[str, Any] = {"trial_xlsx": str(TRIAL_XLSX)}
    try:
        host_before = snapshot_hosts(db)
        summary["host_before_n"] = len(host_before)

        if args.write:
            stamp = datetime.now().strftime("%H%M%S")
            dump = DUMP_DIR / f"before_own_parts_writeback_{stamp}.dump"
            pg_dump(dump)
            summary["dump"] = str(dump)
            wrote = apply_write(db)
            db.commit()
            summary["wrote"] = True
            summary["write"] = wrote
        else:
            summary["wrote"] = False

        # reload after commit
        db.expire_all()
        got = compute_all(db)
        expected = load_trial_expected()
        v = verify_storage(got, expected)
        ob = verify_other_brands_vs_before(got, expected)
        host_after = snapshot_hosts(db)
        hv = verify_hosts(host_before, host_after)
        summary["verify_storage"] = v
        summary["verify_other_brands_vs_before"] = ob
        summary["verify_hosts"] = hv
        summary["ok"] = bool(v["ok"] and ob["ok"] and hv["ok"])

        # ME 抽检
        me = {}
        for d in db.query(StorageDevice).filter(
            StorageDevice.model.in_(list(ME5_LIVE) + list(ME4_GEN))
        ).all():
            r = got[d.id]
            me[d.model] = {
                "std": r["std"], "full": r["full"], "source": r["source"],
                "generation_coef": d.generation_coef,
            }
        summary["me_focus"] = me

        print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
        if not summary["ok"]:
            raise SystemExit(2)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()

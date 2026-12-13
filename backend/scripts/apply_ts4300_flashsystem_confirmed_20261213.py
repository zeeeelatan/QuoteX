#!/usr/bin/env python3
"""负责人确认后写库：STO-LIB-EXP + 推算证据、4 条 TS4300 字段、4 条 FlashSystem 全闪模板/字段。

默认 dry-run；加 --apply 时先 pg_dump 再提交。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal, engine  # noqa: E402
from app.models.pricing_catalog import PartPriceEvidence  # noqa: E402
from app.models.storage_pricing import (  # noqa: E402
    StorageDevice,
    StoragePricingParam,
    StoragePricingPart,
)
from app.storage_pricing.engine import load_storage_context  # noqa: E402
from scripts.preview_ts4300_ibm_pricing_20261213 import (  # noqa: E402
    EXP_PARAM,
    EXP_PN,
    FIELD_FIXES_FS,
    FIELD_FIXES_TS,
    SNAP_KEYS_FS,
    SNAP_KEYS_TS,
    _exp_price,
)

EXPECTED_TS = {
    1302: 237_000.0,
    1303: 237_000.0,
    1304: 340_200.0,
    2463: 220_000.0,
}
# 与预览脚本同口径复算结果
EXPECTED_FS = {
    998: 333_700.0,
    999: 314_200.0,
    1006: 307_700.0,
    1007: 307_700.0,
}


def pg_dump(path: Path) -> None:
    url = engine.url
    env = dict(os.environ)
    if url.password:
        env["PGPASSWORD"] = url.password
    cmd = ["pg_dump", "-h", url.host or "localhost", "-p", str(url.port or 5432), "-Fc", "-f", str(path)]
    if url.username:
        cmd += ["-U", url.username]
    cmd.append(url.database)
    print("pg_dump:", " ".join(cmd))
    subprocess.run(cmd, check=True, env=env)
    print(f"backup -> {path} ({path.stat().st_size} bytes)")


def upsert_exp(db, math: Dict[str, float]) -> PartPriceEvidence:
    derivation = (
        f"Δ={math['delta']:.0f}(499700-255100); "
        f"扣2×驱动IBM等价{math['ibm_drv_eq']:.0f}={math['deduct_drv']:.0f}; "
        f"扣FC差异{math['fc_premium']:.0f}; "
        f"余{math['exp_ibm']:.0f}×{math['ratio']}→{math['exp_our']:.0f}"
    )
    title = "IBM TS4300 40槽SAS vs 80槽FC 指示价差额反推扩展模块"
    ev = (
        db.query(PartPriceEvidence)
        .filter(
            PartPriceEvidence.domain == "存储",
            PartPriceEvidence.pn == EXP_PN,
            PartPriceEvidence.price_kind == "新品",
            PartPriceEvidence.source_type == "推算",
            PartPriceEvidence.title == title,
        )
        .first()
    )
    if ev is None:
        ev = PartPriceEvidence(
            domain="存储",
            pn=EXP_PN,
            price_kind="新品",
            source_type="推算",
            site="ibm.com/cn-zh",
            url="https://www.ibm.com/products/flashsystem/pricing/cn-zh",
            title=title,
            raw_price=math["exp_ibm"],
            currency="CNY",
            tax_included=True,
            price_cny_ex_tax=math["exp_our"],
            derivation=derivation,
            collected_at=date(2026, 12, 13),
            confidence="中",
            note="路径故障转移与光纤两边配置均有，不计入差额扣减；负责人 2026-12-13 确认写库",
        )
        db.add(ev)
        db.flush()
    else:
        ev.raw_price = math["exp_ibm"]
        ev.price_cny_ex_tax = math["exp_our"]
        ev.derivation = derivation

    param = db.query(StoragePricingParam).filter(StoragePricingParam.name == EXP_PARAM).first()
    if param is None:
        max_sort = db.query(StoragePricingParam).order_by(StoragePricingParam.sort_order.desc()).first()
        order = (max_sort.sort_order if max_sort and max_sort.sort_order is not None else 0) + 1
        param = StoragePricingParam(
            sort_order=order,
            section="磁带库体",
            name=EXP_PARAM,
            label="模块化磁带库扩展模块",
            value=math["exp_our"],
            formula=None,
            note="IBM官网TS4300两档差额反推×0.75",
            is_section=False,
        )
        db.add(param)
    else:
        param.value = math["exp_our"]

    part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == EXP_PN).first()
    if part is None:
        max_p = db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order.desc()).first()
        order = (max_p.sort_order if max_p and max_p.sort_order is not None else 0) + 1
        part = StoragePricingPart(
            sort_order=order,
            pn=EXP_PN,
            part_class="磁带库体",
            description="模块化磁带库扩展模块(约40槽/可装驱动器/含电源)",
            apply_brand_coef=True,
            price_formula=f"={EXP_PARAM}",
            price_nature="推算",
            price_source="IBM官网TS4300差额反推×0.75",
            layer="规格件",
            attrs={"spec_level": "模块化磁带库扩展模块（约40槽，可装驱动器，含电源）"},
            price_evidence_id=ev.id,
        )
        db.add(part)
    else:
        part.price_formula = f"={EXP_PARAM}"
        part.price_nature = "推算"
        part.price_source = "IBM官网TS4300差额反推×0.75"
        part.price_evidence_id = ev.id
        part.apply_brand_coef = True
        part.layer = "规格件"
        part.attrs = {"spec_level": "模块化磁带库扩展模块（约40槽，可装驱动器，含电源）"}
    return ev


def apply_devices(db) -> None:
    for did, fix in FIELD_FIXES_TS.items():
        d = db.get(StorageDevice, did)
        if not d:
            raise RuntimeError(f"missing storage_device id={did}")
        for k in SNAP_KEYS_TS:
            setattr(d, k, fix[k])
        note = fix.get("field_note")
        if note:
            # 不覆盖 classify_basis 业务类；把纠正说明追加到 verify 侧可用的 classify 备注无强制改类
            pass

    for did, fix in FIELD_FIXES_FS.items():
        d = db.get(StorageDevice, did)
        if not d:
            raise RuntimeError(f"missing storage_device id={did}")
        for k in SNAP_KEYS_FS:
            setattr(d, k, fix[k])


def verify(db) -> Dict[int, float]:
    ctx = load_storage_context(db)
    got: Dict[int, float] = {}
    for did in list(EXPECTED_TS) + list(EXPECTED_FS):
        d = db.get(StorageDevice, did)
        r = ctx.compute_device(d)
        got[did] = float(r["standard_price"])
        print(f"verify id={did} model={d.model} std={got[did]:.0f} tpl={d.template_id}")
    return got


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="pg_dump 后写库并校验")
    args = ap.parse_args()
    math = _exp_price()
    assert math["exp_our"] == 86_000.0

    db = SessionLocal()
    try:
        if not args.apply:
            print("dry-run only; pass --apply to write")
            print("planned EXP", math["exp_our"], "TS", list(FIELD_FIXES_TS), "FS", list(FIELD_FIXES_FS))
            return 0

        dump_dir = ROOT / "backups"
        dump_dir.mkdir(parents=True, exist_ok=True)
        dump = dump_dir / "device_inventory_ai_quote_test_before_ts4300_fs_20261213.dump"
        pg_dump(dump)

        upsert_exp(db, math)
        apply_devices(db)
        db.commit()
        print("committed part/evidence/device fields")

        got = verify(db)
        errors = []
        for did, exp in {**EXPECTED_TS, **EXPECTED_FS}.items():
            if abs(got[did] - exp) > 0.51:
                errors.append(f"id={did} got={got[did]} expected={exp}")
        if errors:
            print("VERIFY FAILED:")
            for e in errors:
                print(" ", e)
            return 2
        print("VERIFY OK: all standard_price match preview")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

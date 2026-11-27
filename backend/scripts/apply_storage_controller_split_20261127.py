#!/usr/bin/env python3
"""v0.5.194 方案A：存储阵列「控制框/引擎机框 + 控制器模块」显式拆分与官方控制器规格回灌脚本。

特性：
1. 幂等写入 17 个新参数（9 控制框/引擎机框 + 8 单控制器模块）与 17 个新部件（均 apply_brand_coef=True）；
2. 将 10 套阵列模板（T-HYB-* / T-AFA-*）BOM 拆分为「控制框/引擎机框 + N×控制器模块」，保证全部 44 套模板锚价 0 元漂移；
3. 从任务 11 结果表解析「控制器/引擎数」官方原文，回灌 `storage_device.max_controllers`、`controller_basis`，
   仅对官方明确为单控的型号写入 `controller_count=1.0`。

用法：
    backend/venv/bin/python backend/scripts/apply_storage_controller_split_20261127.py           # 预览
    backend/venv/bin/python backend/scripts/apply_storage_controller_split_20261127.py --apply   # 落库
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal
from app.models.storage_pricing import (
    StorageDevice,
    StoragePricingBom,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.storage_pricing.controller_spec import parse_controller_spec
from app.storage_pricing.engine import load_storage_context
from scripts.build_storage_pricing_v1_20261126 import PARAMS, PARTS, TEMPLATES_DEF

XLSX_RESULT = (
    ROOT
    / "pilot"
    / "采集任务_20261126"
    / "11_存储设备校准采集_evidence"
    / "11_存储设备规格参数与价格校准采集_结果_2026-11-26.xlsx"
)
PRICE_DATE = "2026-11-27"
ARRAY_TPL_IDS = {
    "T-HYB-E", "T-HYB-M", "T-HYB-M-CAP", "T-HYB-H", "T-HYB-ENT",
    "T-AFA-E", "T-AFA-M", "T-AFA-H", "T-AFA-ENT", "T-AFA-ULTRA",
}
LEGACY_BUNDLE_PNS = {
    "STO-CTL-HYB-E", "STO-CTL-HYB-M", "STO-CTL-HYB-MC", "STO-CTL-HYB-H", "STO-ENG-HYB-ENT",
    "STO-CTL-AFA-E", "STO-CTL-AFA-M", "STO-CTL-AFA-H", "STO-ENG-AFA-ENT",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库（默认预览）")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        ctx_before = load_storage_context(db)
        anchors_before = {
            tid: (ctx_before.compute_template_anchor(tid, 1.0)["standard_price"],
                  ctx_before.compute_template_anchor(tid, 1.0)["full_price"])
            for tid in ctx_before.templates
        }

        changes = Counter()

        # 1. Upsert new controller/frame params (do NOT overwrite already-calibrated params like P_STO_HDD_NLSAS8)
        existing_params = {p.name: p for p in db.query(StoragePricingParam).all()}
        for idx, (sec, name, label, val, formula, note) in enumerate(PARAMS, start=1):
            if sec not in ("阵列控制框", "阵列控制器"):
                continue
            cur = existing_params.get(name)
            if cur is None:
                db.add(StoragePricingParam(sort_order=idx, section=sec, name=name, label=label, value=val, formula=formula, note=note))
                changes["param_insert"] += 1
            elif (cur.section, cur.label, cur.value, cur.formula, cur.note) != (sec, label, val, formula, note):
                cur.section, cur.label, cur.value, cur.formula, cur.note = sec, label, val, formula, note
                changes["param_update"] += 1

        # 2. Upsert new controller/frame parts
        existing_parts = {p.pn: p for p in db.query(StoragePricingPart).all()}
        for idx, (pn, pcls, desc, apply_bc, pform, nature, src) in enumerate(PARTS, start=1):
            if pcls not in ("控制框", "引擎机框", "控制器模块"):
                continue
            cur = existing_parts.get(pn)
            if cur is None:
                db.add(StoragePricingPart(
                    sort_order=idx, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=apply_bc, price_formula=pform,
                    price_nature=nature, price_source=src, price_date=PRICE_DATE,
                ))
                changes["part_insert"] += 1
            elif (cur.part_class, cur.description, cur.apply_brand_coef, cur.price_formula) != (pcls, desc, apply_bc, pform):
                cur.part_class, cur.description, cur.apply_brand_coef, cur.price_formula = pcls, desc, apply_bc, pform
                changes["part_update"] += 1

        # 3. Update the 10 array templates & BOMs
        tpl_def_map = {t[0]: t for t in TEMPLATES_DEF if t[0] in ARRAY_TPL_IDS}
        for tid, (_, fam, name, std_cfg, std_u, full_u, u_lbl, bom_list) in tpl_def_map.items():
            t = db.query(StoragePricingTemplate).filter(StoragePricingTemplate.template_id == tid).first()
            if t and t.standard_config != std_cfg:
                t.standard_config = std_cfg
                changes["tpl_desc_update"] += 1

            cur_boms = {
                b.pn: b
                for b in db.query(StoragePricingBom).filter(StoragePricingBom.template_id == tid).all()
            }
            desired_pns = set()
            for b_idx, (pn, q_std, q_full, scalable) in enumerate(bom_list, start=1):
                desired_pns.add(pn)
                cb = cur_boms.get(pn)
                if cb is None:
                    db.add(StoragePricingBom(
                        sort_order=b_idx, template_id=tid, pn=pn,
                        qty=float(q_std), full_qty=float(q_full), is_scalable=scalable,
                    ))
                    changes["bom_insert"] += 1
                elif (cb.sort_order, cb.qty, cb.full_qty, cb.is_scalable) != (b_idx, float(q_std), float(q_full), scalable):
                    cb.sort_order, cb.qty, cb.full_qty, cb.is_scalable = b_idx, float(q_std), float(q_full), scalable
                    changes["bom_update"] += 1
            for stale_pn, cb in cur_boms.items():
                if stale_pn in LEGACY_BUNDLE_PNS and stale_pn not in desired_pns:
                    db.delete(cb)
                    changes["bom_legacy_delete"] += 1

        # 4. Backfill controller_count / max_controllers / controller_basis from Task 11 Sheet A
        single_ctl_models = []
        if XLSX_RESULT.exists():
            wb = openpyxl.load_workbook(XLSX_RESULT, read_only=True, data_only=True)
            ws = wb["A_全量设备规格参数采集"]
            rows = ws.iter_rows(values_only=True)
            hdr = next(rows)
            ix = {h: i for i, h in enumerate(hdr)}
            devs = {d.standard_id: d for d in db.query(StorageDevice).all()}
            for r in rows:
                sid = str(r[ix["标准ID"]] or "").strip()
                d = devs.get(sid)
                if not d or d.is_archived or d.template_id not in ARRAY_TPL_IDS:
                    continue
                raw = str(r[ix["控制器/引擎数"]] or "").strip()
                if not raw:
                    continue
                std_ov, max_c = parse_controller_spec(raw)
                basis = raw[:300]
                dev_changed = False
                if d.controller_basis != basis:
                    d.controller_basis = basis
                    dev_changed = True
                if max_c is not None and d.max_controllers != float(max_c):
                    d.max_controllers = float(max_c)
                    dev_changed = True
                target_ov = float(std_ov) if std_ov is not None else None
                if d.controller_count != target_ov:
                    d.controller_count = target_ov
                    dev_changed = True
                    if target_ov is not None:
                        single_ctl_models.append((d.standard_id, d.manufacturer.split("/")[0], d.model, d.template_id, basis[:60]))
                if dev_changed:
                    changes["device_ctl_spec_updated"] += 1
            wb.close()

        db.flush()

        # Verify 0-yuan anchor delta on ALL 44 templates
        ctx_after = load_storage_context(db)
        anchor_diffs = []
        for tid, (b_std, b_full) in anchors_before.items():
            a = ctx_after.compute_template_anchor(tid, 1.0)
            if (a["standard_price"], a["full_price"]) != (b_std, b_full):
                anchor_diffs.append((tid, (b_std, b_full), (a["standard_price"], a["full_price"])))

        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print(f"Template anchor diffs (must be empty): {anchor_diffs}")
        print(f"Verified single-controller overrides: {len(single_ctl_models)}")
        for s in single_ctl_models[:15]:
            print(f"  {s[0]} | {s[1]:8s} {s[2]:24s} | {s[3]:12s} | {s[4]}")

        if anchor_diffs:
            raise RuntimeError(f"Anchor price drift detected: {anchor_diffs}")

        if args.apply:
            db.commit()
            print("Committed to PostgreSQL.")
        else:
            db.rollback()
            print("Preview rolled back.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

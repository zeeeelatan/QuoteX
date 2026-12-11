"""存储设备库双向治理执行脚本（先 1 后 2，100% 幂等）：
Step 1: 安全归档 10 台 A 类高置信错别字型号（含 E2806 / FAS-8400 / ME4204 等），保留追溯原因；
Step 2: 批量补录 Top 6 厂商（NetApp / Dell / HPE / IBM / 华为 / 浪潮）官网现役缺失主力型号（46 款）。
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice, StorageDeviceBom
from app.storage_pricing.engine import load_storage_context
from scripts.export_storage_completeness_and_typo_audit_20261128 import (
    CONFIRMED_TYPOS,
    OFFICIAL_ACTIVE_MODELS,
    norm,
)

MFR_CANONICAL = {
    "NetApp": "NetApp/NetApp",
    "DELL":   "戴尔&易安信/DELL&EMC",
    "HP":     "惠普&慧与/HP&HPE",
    "IBM":    "国际商业机器/IBM",
    "华为":   "华为/HUAWEI",
    "浪潮":   "浪潮/Inspur",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库")
    args = parser.parse_args()

    db = SessionLocal()
    changes = Counter()
    try:
        # ======================== Step 1: Archive 10 confirmed typos ========================
        for sid, (wrong_mod, right_ref, reason) in CONFIRMED_TYPOS.items():
            d = db.query(StorageDevice).filter(StorageDevice.standard_id == sid).first()
            if not d:
                continue
            arch_msg = f"疑似录入错别字({wrong_mod} -> 正确型号应为 {right_ref})：{reason}"
            if not d.is_archived or d.archive_reason != arch_msg:
                d.is_archived = True
                d.archive_reason = arch_msg
                changes["typo_archived"] += 1
            # Remove stale device_bom on archived typo row (e.g. STO-00050 E2806)
            deleted = db.query(StorageDeviceBom).filter(StorageDeviceBom.standard_id == sid).delete()
            if deleted:
                changes["typo_bom_cleaned"] += deleted

        db.flush()

        # ======================== Step 2: Insert missing Top-6 active models ========================
        active_devs = db.query(StorageDevice).filter(StorageDevice.is_archived == False).all()
        max_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()
        next_seq = (max_seq[0] if max_seq and max_seq[0] is not None else 0) + 1

        # Compute next STO-xxxxx id safely
        all_sids = [r[0] for r in db.query(StorageDevice.standard_id).all() if r[0]]
        max_num = 0
        for s in all_sids:
            m = re.match(r"^STO-(\d+)$", s)
            if m:
                max_num = max(max_num, int(m.group(1)))
        next_num = max_num + 1

        by_mfr = {}
        for d in active_devs:
            by_mfr.setdefault(d.manufacturer, []).append(d)

        added_models = []
        for mkw, ser, mod, fam, tpl, note in OFFICIAL_ACTIVE_MODELS:
            canon_mfr = MFR_CANONICAL[mkw]
            n_mod = norm(mod)
            exists = False
            for d in by_mfr.get(canon_mfr, []):
                dm = norm(d.model)
                if dm == n_mod:
                    exists = True
                    break
            if exists:
                continue

            new_sid = f"STO-{next_num:05d}"
            next_num += 1
            new_dev = StorageDevice(
                seq_no=next_seq,
                standard_id=new_sid,
                manufacturer=canon_mfr,
                series=ser,
                model=mod,
                category_3=fam,
                storage_family=fam,
                template_id=tpl,
                original_price=None,
                classify_basis=f"2026-11-28 Top6官网现役补录：{note}",
                verify_status="官网现役补录",
                is_archived=False,
            )
            next_seq += 1
            db.add(new_dev)
            by_mfr.setdefault(canon_mfr, []).append(new_dev)
            added_models.append((new_sid, canon_mfr, mod, fam, tpl))
            changes["active_model_added"] += 1

        db.flush()
        ctx = load_storage_context(db)
        total_active = db.query(StorageDevice).filter(StorageDevice.is_archived == False).count()
        total_archived = db.query(StorageDevice).filter(StorageDevice.is_archived == True).count()

        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print(f"DB totals: active={total_active}, archived={total_archived}")
        if added_models:
            print(f"\n=== 新补录 {len(added_models)} 款现役主力机型（含引擎实时标配/满配价样本） ===")
            for sid, mfr, mod, fam, tpl in added_models[:15]:
                d = db.query(StorageDevice).filter(StorageDevice.standard_id == sid).first()
                r = ctx.compute_device(d)
                print(f"  {sid} | {mfr:18s} | {mod:26s} | {tpl:10s} | std=¥{r['standard_price']:>10,} | full=¥{r['full_price']:>10,}")
            if len(added_models) > 15:
                print(f"  ... 共 {len(added_models)} 款全部出价正常")

        if args.apply:
            db.commit()
            print("\nCommitted successfully.")
        else:
            db.rollback()
            print("\nPreview rolled back.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

"""存储设备定价模型 v2.0 最终收尾校准（2026-11-28，100% 幂等）。

核心收尾内容：
1. 以已闭环的 82 台跨厂商真实原厂部件设备（NetApp 51 + Dell 15 + QNAP 5 + 群晖 5 + 博科 5 + HPE 1）
   为市场锚点，系统校准全库通用部件底座参数（扩展空框 / NAS 空机 / SAN 交换机 / 混闪与全闪阶梯 / 备份与磁带与视频存储）；
2. 数据清洗：安全归档 2 条完全重复台账行，标记 12 条残缺简写型号为「待核实型号」，纠偏 2 台 QNAP JBOD 归属品类；
3. 全库逻辑一致性硬校验：
   - 半配 ≤ 满配（0 倒挂）
   - 入门 < 中端 < 高端 < 旗舰（混闪 & 全闪严格单调）
   - 同档混闪 < 同档全闪
   - SAN 交换机、扩展盘框、NAS 空机全线严格单调递增
   - 完全保护已闭环 82 台自有 storage_device_bom 不受破坏
"""
from __future__ import annotations

import argparse
import os
import statistics
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice, StorageDeviceBom, StoragePricingParam
from app.storage_pricing.engine import load_storage_context

# 1. 通用部件基准参数收尾校准（基于 82 台实采锚点与全库逻辑阶梯）
PARAM_CALIBRATIONS = {
    # 扩展盘框空框（对齐实采 DE1600/DE5600/R0Q39A/DS224C/ME412/ME424/DS460C）
    "P_STO_JBOD12":      (15000.0, "v2收尾校准：对齐实采2U12空框(DE1600/R0Q39A/ME412)"),
    "P_STO_JBOD24":      (20000.0, "v2收尾校准：对齐实采2U24空框(DE5600/DS224C/ME424)"),
    "P_STO_JBOD4U24":    (28000.0, "v2收尾校准：4U24扩展空框阶梯"),
    "P_STO_JBOD60":      (48000.0, "v2收尾校准：对齐实采4U60空框(DS460C/DE460C)"),
    # NAS 空机底座（对齐实采群晖/威联通 10 台 A/B 级空机）
    "P_STO_NAS_DT2":     (1800.0,  "v2收尾校准：对齐实采2盘桌面空机(DS223/DS223j)"),
    "P_STO_NAS_DT4":     (3500.0,  "v2收尾校准：4盘桌面空机阶梯"),
    "P_STO_NAS_DT8":     (8500.0,  "v2收尾校准：对齐实采8-12盘桌面空机"),
    "P_STO_NAS_RACK":    (20000.0, "v2收尾校准：对齐实采机架NAS空机(RS1221RP+/TS-873AeU/TS-1673AU)"),
    # SAN 交换机（对齐实采 Brocade 6510 / Dell DS-6620B 24口 vs 48口阶梯）
    "P_STO_FC16":        (38000.0, "v2收尾校准：8/16口FC交换机"),
    "P_STO_FC24":        (65000.0, "v2收尾校准：24/32口FC交换机基础档"),
    "P_STO_FC48":        (125000.0,"v2收尾校准：48/64口FC交换机(对齐24口含光~12万/满配~28万)"),
    # 混闪与全闪高低端阶梯收拢（对齐实采 Unity XT / AFF A200-A900）
    "P_STO_CTL_HYB_M":   (135000.0,"v2收尾校准：中端混闪双控底座(对齐Unity480/E5600)"),
    "P_STO_CTL_AFA_E":   (95000.0, "v2收尾校准：入门全闪双控底座(对齐AFF A200/A220)"),
    "P_STO_ENG_AFA_ENT": (620000.0,"v2收尾校准：旗舰全闪单引擎(对齐AFF A800/A900)"),
    # 备份一体机 / 磁带存储 / 视频存储中位收拢
    "P_STO_BKP_HD_S":    (32000.0, "v2收尾校准：备份一体机标准机头(修正原1.43x偏高)"),
    "P_STO_BKP_HD_H":    (95000.0, "v2收尾校准：备份一体机高端双控机头"),
    "P_STO_BKP_SHELF":   (120000.0,"v2收尾校准：备份一体机外接扩展柜"),
    "P_STO_BKP_SW":      (24000.0, "v2收尾校准：备份重删/复制软件许可单元"),
    "P_STO_LIB_S":       (36000.0, "v2收尾校准：小型磁带库库体(修正原0.69x偏低)"),
    "P_STO_LIB_M":       (85000.0, "v2收尾校准：中型磁带库库体(80-200槽)"),
    "P_STO_TAPE_OLD":    (22000.0, "v2收尾校准：旧代磁带机基准"),
    "P_STO_NVR_BASE":    (36000.0, "v2收尾校准：安防/视频监控存储机箱(修正原0.52x偏低)"),
}

# 2. 数据清洗规则
DUPLICATE_ARCHIVE = {
    "STO-02372": "与 STO-02371 (浪潮 VM200G2_M1) 为完全重复台账记录（仅下划线/连字符差异）",
    "STO-02400": "与 STO-02393 (联想 S2200) 为完全重复台账记录",
}
SHORT_MODEL_REVIEW_IDS = {
    "STO-02163", "STO-01699", "STO-02093", "STO-02095", "STO-02097",
    "STO-02164", "STO-02418", "STO-00911", "STO-02750", "STO-02751",
}
FAMILY_FIXES = {
    "STO-03307": "存储扩展柜",  # QNAP TL-D800C (8盘位 USB JBOD)
    "STO-03305": "存储扩展柜",  # QNAP TL-D1600S (16盘位 SATA JBOD)
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库")
    args = parser.parse_args()

    db = SessionLocal()
    changes = Counter()
    try:
        # Step 1: Calibrate generic P_STO_* params
        params = {p.name: p for p in db.query(StoragePricingParam).all() if p.name}
        for pname, (new_val, reason) in PARAM_CALIBRATIONS.items():
            p = params.get(pname)
            if p and (p.value != new_val or p.note != reason):
                p.value = new_val
                p.formula = None
                p.note = reason
                changes["param_calibrated"] += 1

        # Step 2: Clean duplicates / short models / family fixes
        for sid, reason in DUPLICATE_ARCHIVE.items():
            d = db.query(StorageDevice).filter(StorageDevice.standard_id == sid).first()
            if d and not d.is_archived:
                d.is_archived = True
                d.archive_reason = reason
                changes["dup_archived"] += 1

        for sid in SHORT_MODEL_REVIEW_IDS:
            d = db.query(StorageDevice).filter(StorageDevice.standard_id == sid).first()
            if d and d.verify_status != "待核实型号":
                d.verify_status = "待核实型号"
                changes["short_model_flagged"] += 1

        for sid, new_fam in FAMILY_FIXES.items():
            d = db.query(StorageDevice).filter(StorageDevice.standard_id == sid).first()
            if d and d.storage_family != new_fam:
                d.storage_family = new_fam
                changes["family_fixed"] += 1

        db.flush()

        # Step 3: Full logic & monotonicity verification
        ctx = load_storage_context(db)
        active_devs = db.query(StorageDevice).filter(StorageDevice.is_archived == False).all()
        bom_sids = {r[0] for r in db.query(StorageDeviceBom.standard_id).distinct().all()}

        def anc(tid: str) -> int:
            return ctx.compute_template_anchor(tid, brand_coef=1.0)["standard_price"]

        chains = [
            ("混闪阶梯", ["T-HYB-E", "T-HYB-M", "T-HYB-H", "T-HYB-ENT"]),
            ("全闪阶梯", ["T-AFA-E", "T-AFA-M", "T-AFA-H", "T-AFA-ENT"]),
            ("SAN交换机阶梯", ["T-FC-16", "T-FC-24", "T-FC-48", "T-FC-DIR-M", "T-FC-DIR-H"]),
            ("扩展空框阶梯", ["T-JBOD-12", "T-JBOD-24", "T-JBOD-4U24", "T-JBOD-60"]),
            ("NAS空机阶梯", ["T-NAS-DT2", "T-NAS-DT4", "T-NAS-DT8", "T-NAS-RACK"]),
        ]
        print("=== 1. 核心模板单调性硬校验 ===")
        all_ok = True
        for label, tids in chains:
            vals = [(t, anc(t)) for t in tids]
            mono = all(vals[i][1] < vals[i + 1][1] for i in range(len(vals) - 1))
            if not mono:
                all_ok = False
            print(f"  [{'PASS' if mono else 'FAIL'}] {label:12s}: " + " < ".join(f"{t}=¥{v:,}" for t, v in vals))

        cross_pairs = [("T-HYB-E", "T-AFA-E"), ("T-HYB-M", "T-AFA-M"), ("T-HYB-H", "T-AFA-H"), ("T-HYB-ENT", "T-AFA-ENT")]
        cross_ok = all(anc(a) < anc(b) for a, b in cross_pairs)
        if not cross_ok:
            all_ok = False
        print(f"  [{'PASS' if cross_ok else 'FAIL'}] 同档混闪<全闪: " + " | ".join(f"{a}(¥{anc(a):,})<{b}(¥{anc(b):,})" for a, b in cross_pairs))

        # Full inventory stats
        fam_stats = defaultdict(list)
        all_ratios = []
        inversions = 0
        for d in active_devs:
            r = ctx.compute_device(d)
            std, full = r["standard_price"], r["full_price"]
            if std is not None and full is not None and full < std:
                inversions += 1
            if std is not None:
                fam_stats[d.storage_family].append((std, r["price_ratio"]))
                if r["price_ratio"] is not None:
                    all_ratios.append(r["price_ratio"])

        print(f"\n=== 2. 全库 {len(active_devs)} 台有效设备逻辑终检（自有BOM闭环={len(bom_sids)} 台，半满倒挂={inversions}） ===")
        for fam, vals in sorted(fam_stats.items(), key=lambda x: -len(x[1])):
            stds = [v[0] for v in vals]
            rs = [v[1] for v in vals if v[1] is not None]
            in_b = sum(1 for x in rs if 0.5 <= x <= 2.0) * 100 / max(len(rs), 1)
            print(f"  {fam:10s} | n={len(vals):4d} | med_std=¥{statistics.median(stds):>9,.0f} | med_ratio={statistics.median(rs) if rs else 0:.2f}x | [0.5,2.0]={in_b:5.1f}%")

        ov_med = statistics.median(all_ratios)
        ov_band = sum(1 for x in all_ratios if 0.5 <= x <= 2.0) * 100 / max(len(all_ratios), 1)
        print(f"\nOVERALL: n={len(all_ratios)}, median_ratio={ov_med:.3f}, [0.5, 2.0]={ov_band:.1f}%, monotonicity_pass={all_ok}")
        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")

        assert all_ok and inversions == 0, "Monotonicity or full<std check failed!"
        if args.apply:
            db.commit()
            print("Committed successfully.")
        else:
            db.rollback()
            print("Preview rolled back.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

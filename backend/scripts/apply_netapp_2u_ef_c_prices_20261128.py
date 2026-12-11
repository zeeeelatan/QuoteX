"""将 2026-11-28 采集核验的 NetApp E 系列 2U 机框与 EF 全闪控制器 C 级官方 PN 目录价落库（100% 幂等）。

规则：
1. 6 个已采到官方 PN 目录价的部件统一按 `= 含税目录人民币 * P_STO_CONV_LIST` 折算，标「目录价折算」，`apply_brand_coef=False`；
2. 唯一未采到的 EF550-12G 锚定同代 `=P_NTAP_CTL_E5500_12G`（与实证 EF560/E5600、EF570/E5700 同价规律一致）；
3. `EF-X561202A-0E-C` ($19,469) 已内置 4口 16Gb FC HIC，移出 `EF560`（STO-00075）BOM 中重复的 `NTAP-HIC-E56-FC16-4P` 行，防止重复计价。
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceBom,
    StoragePricingParam,
    StoragePricingPart,
)
from app.storage_pricing.engine import load_storage_context

COLLECT_DATE = "2026-11-28"
EVIDENCE_FILE = "NetApp_E系列2U与EF全闪部件价_证据摘录_20261128.md"

PARAM_UPDATES = {
    "P_NTAP_FRM_DE1600": (
        "NetApp DE1600 2U12 SAS-2 机框",
        "=16046*P_STO_CONV_LIST",
        "C级目录折算：官方PN E-X5682A-0E-R6-C，USD 2,000 × 8.023 = ¥16,046（空框含双电源）",
    ),
    "P_NTAP_FRM_DE5600": (
        "NetApp DE5600 2U24 SAS-2 机框",
        "=19255*P_STO_CONV_LIST",
        "C级目录折算：官方PN E-X5681A-0E-R6-C，USD 2,400 × 8.023 = ¥19,255（空框含双电源）",
    ),
    "P_NTAP_FRM_DE212C": (
        "NetApp DE212C 2U12 SAS-3 机框",
        "=16046*P_STO_CONV_LIST",
        "C级目录折算：官方PN E-X5724A-0E-C，USD 2,000 × 8.023 = ¥16,046（空框含双913W电源）",
    ),
    "P_NTAP_FRM_DE224C": (
        "NetApp DE224C 2U24 SAS-3 机框",
        "=19255*P_STO_CONV_LIST",
        "C级目录折算：官方PN E-X5722A-0E-C，USD 2,400 × 8.023 = ¥19,255（空框含双913W电源）",
    ),
    "P_NTAP_CTL_EF550_12G": (
        "NetApp EF550 全闪控制器(12GB)",
        "=P_NTAP_CTL_E5500_12G",
        "同族推算(D级)：itprice 无 EF550 目录价，按实证 EF/E 同代裸控同价规律锚定 E5500-12G",
    ),
    "P_NTAP_CTL_EF560_12G": (
        "NetApp EF560 全闪控制器(12GB, 含4口16Gb FC)",
        "=156200*P_STO_CONV_LIST",
        "C级目录折算：官方PN EF-X561202A-0E-C，USD 19,469 × 8.023 = ¥156,200（已含4口16Gb FC，不含电池）",
    ),
    "P_NTAP_CTL_EF570_64G": (
        "NetApp EF570 全闪控制器(64GB, EF570A-64GB)",
        "=216220*P_STO_CONV_LIST",
        "C级目录折算：官方PN EF570A-64GB，USD 26,950 × 8.023 = ¥216,220（No HIC/BBU，与E5700A-64GB同价）",
    ),
}

PART_UPDATES = {
    "NTAP-FRM-DE1600": (
        "NetApp DE1600 2U12 SAS-2 控制框(空框, E-X5682A-0E-R6-C)",
        "目录价折算",
        "C级 GPL: E-X5682A-0E-R6-C ($2,000) | https://itprice.com/netapp/e-x5682a-0e-r6-c.html",
        f"2U 12×3.5\" 6Gb SAS-2 控制框空框（含双电源）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-FRM-DE5600": (
        "NetApp DE5600 2U24 SAS-2 控制框(空框, E-X5681A-0E-R6-C)",
        "目录价折算",
        "C级 GPL: E-X5681A-0E-R6-C ($2,400) | https://itprice.com/netapp/e-x5681a-0e-r6-c.html",
        f"2U 24×2.5\" 6Gb SAS-2 控制框空框（含双电源）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-FRM-DE212C": (
        "NetApp DE212C 2U12 SAS-3 控制框(空框, E-X5724A-0E-C)",
        "目录价折算",
        "C级 GPL: E-X5724A-0E-C ($2,000) | https://itprice.com/netapp/e-x5724a-0e-c.html",
        f"2U 12×3.5\" 12Gb SAS-3 控制框空框（含双913W电源）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-FRM-DE224C": (
        "NetApp DE224C 2U24 SAS-3 控制框(空框, E-X5722A-0E-C)",
        "目录价折算",
        "C级 GPL: E-X5722A-0E-C ($2,400) | https://itprice.com/netapp/e-x5722a-0e-c.html",
        f"2U 24×2.5\" 12Gb SAS-3 控制框空框（含双913W电源）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-EF550-12G": (
        "NetApp EF550 全闪单控制器（12GB 内存，板载 16Gb FC/10GbE）",
        "同族代差推算",
        "D级同族锚定：与 E5500-12G 裸控同价（itprice /ef550.html 404）",
        f"12GB DRAM（双控24GB），无目录价锚定 E5500-12G；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-EF560-12G": (
        "NetApp EF560 全闪单控制器（12GB 内存，含4口16Gb FC，EF-X561202A-0E-C）",
        "目录价折算",
        "C级 GPL: EF-X561202A-0E-C ($19,469) | https://itprice.com/netapp/ef-x561202a-0e-c.html",
        f"12GB DRAM（双控24GB），已含4口16Gb FC（无需另配HIC）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-EF570-64G": (
        "NetApp EF570 全闪单控制器（64GB 内存，EF570A-64GB）",
        "目录价折算",
        "C级 GPL: EF570A-64GB ($26,950) | https://itprice.com/netapp/ef570a-64gb.html",
        f"64GB DRAM（双控128GB标配），No HIC/BBU，与E5700A-64GB同价；证据:{EVIDENCE_FILE}",
    ),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库")
    args = parser.parse_args()

    db = SessionLocal()
    changes = Counter()
    try:
        ex_p = {p.name: p for p in db.query(StoragePricingParam).all() if p.name}
        for name, (label, formula, note) in PARAM_UPDATES.items():
            p = ex_p.get(name)
            if p:
                ch = False
                if p.label != label:
                    p.label = label; ch = True
                if p.value is not None:
                    p.value = None; ch = True
                if p.formula != formula:
                    p.formula = formula; ch = True
                if p.note != note:
                    p.note = note; ch = True
                if ch:
                    changes["param_updated"] += 1

        ex_pt = {pt.pn: pt for pt in db.query(StoragePricingPart).all()}
        for pn, (desc, nat, src, remark) in PART_UPDATES.items():
            pt = ex_pt.get(pn)
            if pt:
                ch = False
                for attr, val in (
                    ("description", desc),
                    ("apply_brand_coef", False),
                    ("price_nature", nat),
                    ("price_source", src),
                    ("price_date", COLLECT_DATE),
                    ("remark", remark),
                ):
                    if getattr(pt, attr) != val:
                        setattr(pt, attr, val); ch = True
                if ch:
                    changes["part_updated"] += 1

        # 防重算：EF560（STO-00075）控制器 PN EF-X561202A-0E-C 已含 4×16Gb FC，移除重复的 HIC 行
        dup_hic = db.query(StorageDeviceBom).filter(
            StorageDeviceBom.standard_id == "STO-00075",
            StorageDeviceBom.pn == "NTAP-HIC-E56-FC16-4P",
        ).first()
        if dup_hic:
            db.delete(dup_hic)
            changes["ef560_dup_hic_removed"] += 1
        ef560_ctl = db.query(StorageDeviceBom).filter(
            StorageDeviceBom.standard_id == "STO-00075",
            StorageDeviceBom.pn == "NTAP-CTL-EF560-12G",
        ).first()
        desired_note = "EF560 全闪双控共24GB（EF-X561202A-0E-C 已含4口16Gb FC，不另计HIC）"
        if ef560_ctl and ef560_ctl.note != desired_note:
            ef560_ctl.note = desired_note
            changes["ef560_ctl_note_updated"] += 1

        db.flush()
        ctx = load_storage_context(db)
        models = [
            "E2612", "E2624", "E2712", "E2724", "E2812", "E2824",
            "E5412", "E5424", "E5512", "E5524", "E5612", "E5624", "E5724",
            "EF550", "EF560", "EF570",
        ]
        devs = (
            db.query(StorageDevice)
            .filter(StorageDevice.manufacturer.ilike("%NetApp%"), StorageDevice.model.in_(models))
            .order_by(StorageDevice.standard_id)
            .all()
        )
        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print("\n=== NetApp 2U & EF 全闪最终闭环价格（P_STO_CONV_LIST=0.55） ===")
        for d in devs:
            r = ctx.compute_device(d)
            print(f"  {r['standard_id']} | {r['model']:6s} | std=¥{r['standard_price']:>7,} | full=¥{r['full_price']:>7,}")

        if args.apply:
            db.commit()
            print("\nCommitted to PostgreSQL.")
        else:
            db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    main()

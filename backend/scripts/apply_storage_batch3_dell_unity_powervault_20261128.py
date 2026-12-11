"""Batch 3 专题 A：Dell EMC Unity XT & PowerVault ME4/ME5 实采部件与自有 BOM 入库（100% 幂等）。

数据源：
- pilot/存储部件库_Batch3_Dell_Unity_PowerVault_结果_20261128.xlsx（12 个 C 级 SKU，乘 P_STO_CONV_LIST）
- pilot/采集任务_20261128/Batch3_Dell_Unity_PowerVault_evidence/Dell_Unity_PowerVault_证据摘录_20261128.md

覆盖 14 台在库 Dell 设备建立自有 storage_device_bom（全库闭环从 68 台扩至 82 台）：
- PowerVault 5 台：ME5012 / ME5024 / ME412 / ME412 Expansion / ME424
- Unity XT 9 台：Unity380 / Unity380XT / XT 380 / Unity480 / XT 480 / Unity680 / XT 680 / XT 880 / XT 880F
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

SECTION_NAME = "Dell EMC 真实部件（Unity / PowerVault）"

# (param_name, part_pn, part_class, official_pn, usd, caliber, desc, url, remark)
DELL_PARTS = [
    (
        "P_DELL_FRM_ME5024", "DELL-FRM-ME5024", "控制框", "210-BBOO", 4167.8, "【纯空框(不含控)】",
        "Dell PowerVault ME5024 2U24 SFF 裸空框(210-BBOO,不含控无盘)",
        "https://itprice.com/dell/210-bboo.html",
        "itprice GPL $4,167.80×8.023×P_STO_CONV_LIST；2U24空框，控制器403-BCPF另计",
    ),
    (
        "P_DELL_FRM_ME5012", "DELL-FRM-ME5012", "控制框", "210-BBII", 2888.3, "【纯空框(不含控)】",
        "Dell PowerVault ME5012 2U12 LFF 裸空框(210-BBII,不含控无盘)",
        "https://itprice.com/dell/210-bbii.html",
        "itprice GPL $2,888.30×8.023×P_STO_CONV_LIST；2U12空框，控制器403-BCPF另计",
    ),
    (
        "P_DELL_CTL_ME5_10G_PAIR", "DELL-CTL-ME5-10G-PAIR", "控制器模块", "403-BCPF", 16802.0, "【双控模块】",
        "Dell PowerVault ME5 10Gb iSCSI Base-T 8口双控模块对(403-BCPF,一对)",
        "https://itprice.com/dell/403-bcpf.html",
        "itprice GPL $16,802×8.023×P_STO_CONV_LIST；一行是一对双控，不乘2也不另加光模块",
    ),
    (
        "P_DELL_SHF_ME412", "DELL-SHF-ME412", "扩展柜底座", "210-AQIG", 5909.3, "【纯空框】",
        "Dell PowerVault ME412 2U12 LFF 扩展空框(210-AQIG,无盘)",
        "https://itprice.com/dell/210-aqig.html",
        "itprice GPL $5,909.30×8.023×P_STO_CONV_LIST；2U12纯空框无盘",
    ),
    (
        "P_DELL_SHF_ME424", "DELL-SHF-ME424", "扩展柜底座", "210-AQID", 7221.1, "【纯空框】",
        "Dell PowerVault ME424 2U24 SFF 扩展空框(210-AQID,无盘)",
        "https://itprice.com/dell/210-aqid.html",
        "itprice GPL $7,221.10×8.023×P_STO_CONV_LIST；2U24纯空框无盘",
    ),
    (
        "P_DELL_HA_UNITY380", "DELL-HA-UNITY380", "控制框", "210-ASKJ", 11935.0, "【HA双控含机箱】",
        "Dell EMC Unity 380 / XT 380 2U25 DPE 双控整机(210-ASKJ,无盘)",
        "https://itprice.com/dell/210-askj.html",
        "itprice GPL $11,935×8.023×P_STO_CONV_LIST；含双SP+2U25机箱无盘，BOM只计1次",
    ),
    (
        "P_DELL_HA_UNITY480", "DELL-HA-UNITY480", "控制框", "210-ASLM", 30668.0, "【HA双控含机箱】",
        "Dell EMC Unity 480 / XT 480 2U25 DPE 双控整机(210-ASLM,无盘)",
        "https://itprice.com/dell/210-aslm.html",
        "itprice GPL $30,668×8.023×P_STO_CONV_LIST；含双SP+2U25机箱无盘，BOM只计1次",
    ),
    (
        "P_DELL_HA_UNITY680", "DELL-HA-UNITY680", "控制框", "210-ASKZ", 65241.0, "【HA双控含机箱】",
        "Dell EMC Unity 680 / XT 680 2U25 DPE 双控整机(210-ASKZ,无盘)",
        "https://itprice.com/dell/210-askz.html",
        "itprice GPL $65,241×8.023×P_STO_CONV_LIST；含双SP+2U25机箱无盘，BOM只计1次",
    ),
    (
        "P_DELL_HA_UNITY880", "DELL-HA-UNITY880", "控制框", "210-ASKT", 143000.0, "【HA双控含机箱】",
        "Dell EMC Unity 880 / XT 880 2U25 DPE 双控整机(210-ASKT,无盘)",
        "https://itprice.com/dell/210-askt.html",
        "itprice GPL $143,000×8.023×P_STO_CONV_LIST；含双SP+2U25机箱无盘，BOM只计1次",
    ),
    (
        "P_DELL_HA_UNITY880F", "DELL-HA-UNITY880F", "控制框", "210-ASKR", 143000.0, "【HA双控含机箱】",
        "Dell EMC Unity 880F / XT 880F 2U25 全闪DPE双控整机(210-ASKR/ASKS,无盘)",
        "https://itprice.com/dell/210-askr.html",
        "itprice GPL $143,000×8.023×P_STO_CONV_LIST；210-ASKR/210-ASKS同价，BOM只计1次",
    ),
    (
        "P_DELL_SHF_UNITY_2U25", "DELL-SHF-UNITY-2U25", "扩展柜底座", "210-ASLF", 2684.0, "【纯空框】",
        "Dell EMC Unity 2U25 SFF DAE 扩展空框(210-ASLF,无盘)",
        "https://itprice.com/dell/210-aslf.html",
        "itprice GPL $2,684×8.023×P_STO_CONV_LIST；2U25纯空框无盘",
    ),
]

DELL_DEVICE_BOMS = {
    # PowerVault ME4 / ME5 (5 台)
    "STO-00736": [  # ME5012
        ("DELL-FRM-ME5012",       1, 1, False, "210-BBII【纯空框(不含控)】2U12 LFF"),
        ("DELL-CTL-ME5-10G-PAIR", 1, 1, False, "403-BCPF【双控模块】一对10Gb iSCSI双控（不乘2）"),
        ("STO-HDD-NLSAS8",        6, 12, True, "2U12 半配6盘 / 满配12盘（8TB NL-SAS）"),
    ],
    "STO-00737": [  # ME5024
        ("DELL-FRM-ME5024",       1, 1, False, "210-BBOO【纯空框(不含控)】2U24 SFF"),
        ("DELL-CTL-ME5-10G-PAIR", 1, 1, False, "403-BCPF【双控模块】一对10Gb iSCSI双控（不乘2）"),
        ("STO-HDD-SAS24",        12, 24, True, "2U24 半配12盘 / 满配24盘（2.4TB 10K SAS）"),
    ],
    "STO-00732": [  # ME412
        ("DELL-SHF-ME412", 1, 1, False, "210-AQIG【纯空框】2U12 LFF 扩展柜"),
        ("STO-HDD-NLSAS8", 0, 12, True, "标配空框(0盘) / 满配12盘（8TB NL-SAS）"),
    ],
    "STO-00733": [  # ME412 Expansion
        ("DELL-SHF-ME412", 1, 1, False, "210-AQIG【纯空框】2U12 LFF 扩展柜"),
        ("STO-HDD-NLSAS8", 0, 12, True, "标配空框(0盘) / 满配12盘（8TB NL-SAS）"),
    ],
    "STO-03125": [  # ME424
        ("DELL-SHF-ME424", 1, 1, False, "210-AQID【纯空框】2U24 SFF 扩展柜"),
        ("STO-HDD-SAS24",  0, 24, True, "标配空框(0盘) / 满配24盘（2.4TB 10K SAS）"),
    ],
    # Unity XT 混闪 & 880F 全闪 (9 台，严守不套 380F/480F/680F)
    "STO-00846": [  # Unity380
        ("DELL-HA-UNITY380", 1, 1, False, "210-ASKJ【HA双控含机箱】Unity 380 2U25 DPE只计1次"),
        ("STO-HDD-SAS24",   12, 25, True, "2U25 半配12盘 / 满配25盘（2.4TB 10K SAS）"),
    ],
    "STO-03233": [  # Unity380XT
        ("DELL-HA-UNITY380", 1, 1, False, "210-ASKJ【HA双控含机箱】Unity XT 380 2U25 DPE只计1次"),
        ("STO-HDD-SAS24",   12, 25, True, "2U25 半配12盘 / 满配25盘（2.4TB 10K SAS）"),
    ],
    "STO-00862": [  # XT 380
        ("DELL-HA-UNITY380", 1, 1, False, "210-ASKJ【HA双控含机箱】Unity XT 380 2U25 DPE只计1次"),
        ("STO-HDD-SAS24",   12, 25, True, "2U25 半配12盘 / 满配25盘（2.4TB 10K SAS）"),
    ],
    "STO-00850": [  # Unity480
        ("DELL-HA-UNITY480", 1, 1, False, "210-ASLM【HA双控含机箱】Unity 480 2U25 DPE只计1次"),
        ("STO-HDD-SAS24",   12, 25, True, "2U25 半配12盘 / 满配25盘（2.4TB 10K SAS）"),
    ],
    "STO-00864": [  # XT 480
        ("DELL-HA-UNITY480", 1, 1, False, "210-ASLM【HA双控含机箱】Unity XT 480 2U25 DPE只计1次"),
        ("STO-HDD-SAS24",   12, 25, True, "2U25 半配12盘 / 满配25盘（2.4TB 10K SAS）"),
    ],
    "STO-00860": [  # Unity680
        ("DELL-HA-UNITY680",      1, 1, False, "210-ASKZ【HA双控含机箱】Unity 680 2U25 DPE只计1次"),
        ("DELL-SHF-UNITY-2U25",   0, 1, True,  "210-ASLF 2U25 DAE空框：标配0框 / 满配1框"),
        ("STO-HDD-SAS24",        12, 50, True, "标配12盘 / 满配50盘（2.4TB 10K SAS）"),
    ],
    "STO-00866": [  # XT 680
        ("DELL-HA-UNITY680",      1, 1, False, "210-ASKZ【HA双控含机箱】Unity XT 680 2U25 DPE只计1次"),
        ("DELL-SHF-UNITY-2U25",   0, 1, True,  "210-ASLF 2U25 DAE空框：标配0框 / 满配1框"),
        ("STO-HDD-SAS24",        12, 50, True, "标配12盘 / 满配50盘（2.4TB 10K SAS）"),
    ],
    "STO-00868": [  # XT 880
        ("DELL-HA-UNITY880",      1, 1, False, "210-ASKT【HA双控含机箱】Unity XT 880 2U25 DPE只计1次"),
        ("DELL-SHF-UNITY-2U25",   0, 1, True,  "210-ASLF 2U25 DAE空框：标配0框 / 满配1框"),
        ("STO-HDD-SAS24",        25, 50, True, "标配25盘 / 满配50盘（2.4TB 10K SAS）"),
        ("STO-SW-HIGH",           1, 1, False, "Unity 高端存储软件许可包"),
    ],
    "STO-00869": [  # XT 880F
        ("DELL-HA-UNITY880F",     1, 1, False, "210-ASKR【HA双控含机箱】Unity XT 880F 全闪2U25 DPE只计1次"),
        ("DELL-SHF-UNITY-2U25",   0, 1, True,  "210-ASLF 2U25 DAE空框：标配0框 / 满配1框"),
        ("STO-SSD-SAS384",       25, 50, True, "标配25盘 / 满配50盘（3.84TB SAS SSD）"),
        ("STO-SW-HIGH",           1, 1, False, "Unity 全闪高端软件许可包"),
    ],
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库")
    args = parser.parse_args()

    db = SessionLocal()
    changes = Counter()
    try:
        max_sort_p = db.query(StoragePricingParam.sort_order).order_by(StoragePricingParam.sort_order.desc()).first()
        next_sort_p = (max_sort_p[0] if max_sort_p and max_sort_p[0] is not None else 0) + 1

        has_sec = db.query(StoragePricingParam).filter(
            StoragePricingParam.is_section.is_(True),
            StoragePricingParam.label == SECTION_NAME,
        ).first()
        if not has_sec:
            db.add(StoragePricingParam(sort_order=next_sort_p, is_section=True, section=SECTION_NAME, label=SECTION_NAME))
            next_sort_p += 1
            changes["param_section_added"] += 1

        ex_params = {p.name: p for p in db.query(StoragePricingParam).all() if p.name}
        max_sort_pt = db.query(StoragePricingPart.sort_order).order_by(StoragePricingPart.sort_order.desc()).first()
        next_sort_pt = (max_sort_pt[0] if max_sort_pt and max_sort_pt[0] is not None else 0) + 1
        ex_parts = {p.pn: p for p in db.query(StoragePricingPart).all()}

        for pname, part_pn, pcls, off_pn, usd, caliber, desc, url, remark in DELL_PARTS:
            formula = f"=ROUND({usd:g}*8.023*P_STO_CONV_LIST, 0)"
            note = f"C级实采({off_pn}): {caliber} ${usd:,.2f}×8.023×P_STO_CONV_LIST | {url}"
            if pname not in ex_params:
                db.add(StoragePricingParam(
                    sort_order=next_sort_p, is_section=False, section=SECTION_NAME,
                    name=pname, label=desc[:120], value=None, formula=formula, note=note,
                ))
                next_sort_p += 1
                changes["param_added"] += 1
            elif ex_params[pname].formula != formula or ex_params[pname].note != note:
                ex_params[pname].value = None
                ex_params[pname].formula = formula
                ex_params[pname].note = note
                changes["param_updated"] += 1

            src_txt = f"C级GPL({off_pn}) {url}"
            if part_pn not in ex_parts:
                db.add(StoragePricingPart(
                    sort_order=next_sort_pt, pn=part_pn, part_class=pcls, description=desc,
                    apply_brand_coef=False, price_value=None, price_formula=f"={pname}",
                    price_nature="C级目录价折算", price_source=src_txt,
                    price_date="2026-11-28", remark=remark,
                ))
                next_sort_pt += 1
                changes["part_added"] += 1

        db.flush()

        devs = (
            db.query(StorageDevice)
            .filter(StorageDevice.standard_id.in_(list(DELL_DEVICE_BOMS.keys())))
            .order_by(StorageDevice.standard_id)
            .all()
        )
        for d in devs:
            desired = DELL_DEVICE_BOMS[d.standard_id]
            cur_rows = (
                db.query(StorageDeviceBom)
                .filter(StorageDeviceBom.standard_id == d.standard_id)
                .order_by(StorageDeviceBom.sort_order, StorageDeviceBom.id)
                .all()
            )
            cur_sig = [(r.pn, float(r.qty), float(r.full_qty or r.qty), bool(r.is_scalable), r.note or "") for r in cur_rows]
            des_sig = [(pn, float(q), float(fq), bool(sc), nt) for pn, q, fq, sc, nt in desired]
            if cur_sig != des_sig:
                db.query(StorageDeviceBom).filter(StorageDeviceBom.standard_id == d.standard_id).delete()
                for idx, (pn, q, fq, sc, nt) in enumerate(desired, start=1):
                    db.add(StorageDeviceBom(
                        standard_id=d.standard_id, sort_order=idx,
                        pn=pn, qty=float(q), full_qty=float(fq), is_scalable=sc, note=nt,
                    ))
                changes["device_bom_upserted"] += 1

        db.flush()
        ctx = load_storage_context(db)
        total_closed = db.query(StorageDeviceBom.standard_id).distinct().count()
        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)} | total_device_bom_closed = {total_closed}")
        print("\n=== Batch 3 Dell Unity & PowerVault（14 台）闭环价格 ===")
        for d in devs:
            r = ctx.compute_device(d)
            print(f"  {d.standard_id} | {d.model:16s} | std=¥{r['standard_price']:>10,} | full=¥{r['full_price']:>10,} | orig=¥{int(d.original_price or 0):>10,}")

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

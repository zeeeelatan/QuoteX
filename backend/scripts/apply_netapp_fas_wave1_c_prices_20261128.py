"""第一波国际主流阵列：NetApp FAS 8 款 HA 整机 + DS460C 4U60 空框 C 级官方目录价入库（2026-11-28，100% 幂等）。

数据源：
- pilot/存储部件库_第一波_国际主流阵列_结果_20261128.xlsx
- pilot/采集任务_20261128/第一波_国际主流阵列_evidence/第一波_NetApp_FAS与Dell_PowerStore_证据摘录_20261128.md

覆盖 8 台 NetApp FAS 混闪机型（使 NetApp 闭环总台数从 43 台扩至 51 台）：
- 入门/中端一体化：FAS-2620 (2U12) / FAS-2650 (2U24) / FAS-2720 (2U12) / FAS-2750 (2U24)
- 高端/旗舰无盘机头：FAS-8040 (4U) / FAS-8200 (3U) / FAS-8300 (4U) / FAS-8700 (4U)
以及 1 个 4U60 扩展空框：DS460C-0-60-C（USD 9,000，折扣类 D）。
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

SECTION_NAME = "NetApp FAS混闪真实部件（C级目录价）"

# (param_name, part_pn, part_class, official_pn, usd_gpl, caliber, desc, url, remark)
FAS_WAVE1_PARTS = [
    (
        "P_NTAP_SHF_DS460C", "NTAP-SHF-DS460C", "扩展柜底座", "DS460C-0-60-C", 9000.0, "【纯空框】",
        "NetApp DS460C 4U60 12Gb SAS 扩展盘框(DS460C-0-60-C,空框)",
        "https://itprice.com/netapp/ds460c-0-60-c.html",
        "itprice GPL $9,000(折扣类D)×8.023×P_STO_CONV_LIST；4U60 12G Empty",
    ),
    (
        "P_NTAP_HA_FAS2620", "NTAP-HA-FAS2620", "控制框", "FAS2620A-001", 5000.0, "【HA双控含机箱】",
        "NetApp FAS-2620 2U12 HA双控整机(FAS2620A-001,Base Bundle无盘)",
        "https://itprice.com/netapp/fas2620a-001.html",
        "itprice GPL $5,000(折扣类D)×8.023×P_STO_CONV_LIST；含2U12机箱+双控，BOM只计1次",
    ),
    (
        "P_NTAP_HA_FAS2650", "NTAP-HA-FAS2650", "控制框", "FAS2650A-001", 5000.0, "【HA双控含机箱】",
        "NetApp FAS-2650 2U24 HA双控整机(FAS2650A-001,Base Bundle无盘)",
        "https://itprice.com/netapp/fas2650a-001.html",
        "itprice GPL $5,000(折扣类D)×8.023×P_STO_CONV_LIST；含2U24机箱+双控，BOM只计1次",
    ),
    (
        "P_NTAP_HA_FAS2720", "NTAP-HA-FAS2720", "控制框", "FAS2720A-001", 7500.0, "【HA双控含机箱】",
        "NetApp FAS-2720 2U12 HA双控整机(FAS2720A-001,Base Bundle CNA无盘)",
        "https://itprice.com/netapp/fas2720a-001.html",
        "itprice GPL $7,500(折扣类D)×8.023×P_STO_CONV_LIST；含2U12机箱+双控，BOM只计1次",
    ),
    (
        "P_NTAP_HA_FAS2750", "NTAP-HA-FAS2750", "控制框", "FAS2750A-001", 7500.0, "【HA双控含机箱】",
        "NetApp FAS-2750 2U24 HA双控整机(FAS2750A-001,Base Bundle CNA无盘)",
        "https://itprice.com/netapp/fas2750a-001.html",
        "itprice GPL $7,500(折扣类D)×8.023×P_STO_CONV_LIST；含2U24机箱+双控，BOM只计1次",
    ),
    (
        "P_NTAP_HA_FAS8040", "NTAP-HA-FAS8040", "控制框", "FAS8040A-001-R6", 22350.0, "【HA双控含机箱】",
        "NetApp FAS-8040 4U HA双控机头(FAS8040A-001-R6,无盘)",
        "https://itprice.com/netapp/fas8040a-001-r6.html",
        "itprice GPL $22,350(折扣类L)×8.023×P_STO_CONV_LIST；含4U机头+双控，BOM只计1次",
    ),
    (
        "P_NTAP_HA_FAS8200", "NTAP-HA-FAS8200", "控制框", "FAS8200A-001", 22500.0, "【HA双控含机箱】",
        "NetApp FAS-8200 3U HA双控机头(FAS8200A-001,Base Bundle无盘)",
        "https://itprice.com/netapp/fas8200a-001.html",
        "itprice GPL $22,500(折扣类D)×8.023×P_STO_CONV_LIST；含3U机头+双控，BOM只计1次",
    ),
    (
        "P_NTAP_HA_FAS8300", "NTAP-HA-FAS8300", "控制框", "FAS8300A-003", 26545.0, "【HA双控含机箱】",
        "NetApp FAS-8300 4U HA双控机头(FAS8300A-003,Ethernet Bundle无盘)",
        "https://itprice.com/netapp/fas8300a-003.html",
        "itprice GPL $26,545(折扣类D)×8.023×P_STO_CONV_LIST；含4U机头+双控，BOM只计1次",
    ),
    (
        "P_NTAP_HA_FAS8700", "NTAP-HA-FAS8700", "控制框", "FAS8700A-003", 36545.0, "【HA双控含机箱】",
        "NetApp FAS-8700 4U HA双控旗舰机头(FAS8700A-003,Ethernet Bundle无盘)",
        "https://itprice.com/netapp/fas8700a-003.html",
        "itprice GPL $36,545(折扣类D)×8.023×P_STO_CONV_LIST；含4U旗舰机头+双控，BOM只计1次",
    ),
]

FAS_DEVICE_BOMS = {
    "FAS-2620": [
        ("NTAP-HA-FAS2620", 1, 1, False, "FAS2620A-001【HA双控含机箱】只计1次（2U12 内置盘位）"),
        ("STO-HDD-NLSAS8",  6, 12, True, "2U12 半配6盘 / 满配12盘（8TB NL-SAS）"),
    ],
    "FAS-2650": [
        ("NTAP-HA-FAS2650", 1, 1, False, "FAS2650A-001【HA双控含机箱】只计1次（2U24 内置盘位）"),
        ("STO-HDD-SAS24",  12, 24, True, "2U24 半配12盘 / 满配24盘（2.4TB 10K SAS）"),
    ],
    "FAS-2720": [
        ("NTAP-HA-FAS2720", 1, 1, False, "FAS2720A-001【HA双控含机箱】只计1次（2U12 内置盘位）"),
        ("STO-HDD-NLSAS8",  6, 12, True, "2U12 半配6盘 / 满配12盘（8TB NL-SAS）"),
    ],
    "FAS-2750": [
        ("NTAP-HA-FAS2750", 1, 1, False, "FAS2750A-001【HA双控含机箱】只计1次（2U24 内置盘位）"),
        ("STO-HDD-SAS24",  12, 24, True, "2U24 半配12盘 / 满配24盘（2.4TB 10K SAS）"),
    ],
    "FAS-8040": [
        ("NTAP-HA-FAS8040",  1, 1, False, "FAS8040A-001-R6【HA双控含机箱】只计1次（4U无盘机头）"),
        ("NTAP-SHF-DS224C",  1, 2, True,  "DS224C-B-0-24-N-C 2U24 SAS空框：标配1框 / 满配2框"),
        ("NTAP-IO-32GFC-4P", 2, 4, True,  "X91135A-C 4×32Gb FC单卡：标配2张 / 满配4张"),
        ("STO-HDD-SAS24",   12, 48, True, "标配12盘 / 满配48盘（2.4TB 10K SAS）"),
    ],
    "FAS-8200": [
        ("NTAP-HA-FAS8200",  1, 1, False, "FAS8200A-001【HA双控含机箱】只计1次（3U无盘机头）"),
        ("NTAP-SHF-DS224C",  1, 2, True,  "DS224C-B-0-24-N-C 2U24 SAS空框：标配1框 / 满配2框"),
        ("NTAP-IO-32GFC-4P", 2, 4, True,  "X91135A-C 4×32Gb FC单卡：标配2张 / 满配4张"),
        ("STO-HDD-SAS24",   12, 48, True, "标配12盘 / 满配48盘（2.4TB 10K SAS）"),
    ],
    "FAS-8300": [
        ("NTAP-HA-FAS8300",  1, 1, False, "FAS8300A-003【HA双控含机箱】只计1次（4U无盘机头）"),
        ("NTAP-SHF-DS460C",  1, 2, True,  "DS460C-0-60-C 4U60 SAS空框：标配1框 / 满配2框"),
        ("NTAP-IO-32GFC-4P", 2, 4, True,  "X91135A-C 4×32Gb FC单卡：标配2张 / 满配4张"),
        ("STO-HDD-NLSAS8",  30, 120, True,"标配30盘 / 满配120盘（8TB NL-SAS）"),
        ("STO-SW-HIGH",      1, 1, False, "ONTAP 高级特性软件许可包"),
    ],
    "FAS-8700": [
        ("NTAP-HA-FAS8700",  1, 1, False, "FAS8700A-003【HA双控含机箱】只计1次（4U旗舰无盘机头）"),
        ("NTAP-SHF-DS460C",  2, 4, True,  "DS460C-0-60-C 4U60 SAS空框：标配2框 / 满配4框"),
        ("NTAP-IO-100GE-2P", 2, 4, True,  "X91148A-C 2×100GbE单卡：标配2张 / 满配4张"),
        ("STO-HDD-NLSAS8",  60, 240, True,"标配60盘 / 满配240盘（8TB NL-SAS）"),
        ("STO-SW-HIGH",      1, 1, False, "ONTAP 高级特性软件许可包"),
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

        for pname, part_pn, pcls, off_pn, usd, caliber, desc, url, remark in FAS_WAVE1_PARTS:
            formula = f"=ROUND({usd:g}*8.023*P_STO_CONV_LIST, 0)"
            note = f"C级实采({off_pn}): {caliber} ${usd:,.0f}×8.023×P_STO_CONV_LIST | {url}"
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
            .filter(
                StorageDevice.manufacturer.ilike("%NetApp%"),
                StorageDevice.model.in_(list(FAS_DEVICE_BOMS.keys())),
                StorageDevice.is_archived == False,
            )
            .order_by(StorageDevice.standard_id)
            .all()
        )
        for d in devs:
            desired = FAS_DEVICE_BOMS[d.model]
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
        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print("\n=== NetApp FAS 第一波 8 款闭环价格（×0.55 目录价折算） ===")
        for d in devs:
            r = ctx.compute_device(d)
            print(f"  {d.standard_id} | {d.model:9s} | src={r['bom_source']:10s} | std=¥{r['standard_price']:>10,} | full=¥{r['full_price']:>10,} | orig=¥{int(d.original_price or 0):>10,}")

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

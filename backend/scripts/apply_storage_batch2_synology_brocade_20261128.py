"""Batch 2 专题 1（群晖 NAS 空机）+ 专题 4（Brocade 6510 / Cisco MDS 9148T）实采部件与自有 BOM 入库（100% 幂等）。

数据源：
- pilot/存储部件库_Batch2_群晖NAS空机_结果_20261128.xlsx（5 个 B 级 B&H 零售空机，直接 ×8.023，不乘 0.55）
- pilot/存储部件库_Batch2_Brocade_Cisco交换机_结果_20261128.xlsx（7 个 C 级 GPL，×8.023×P_STO_CONV_LIST）

覆盖 10 台在库设备建立自有 storage_device_bom（累计闭环从 58 台扩至 68 台）：
- 群晖 5 台：STO-02607 (DS2422+) / STO-02633 (RS1221RP+) / STO-02645 (RS422+) / STO-02616 (DS223) / STO-02617 (DS223j)
- 博科 5 台：STO-00278..STO-00282 (BR-6510-24-16G-F/R, BR-6510-24-8G-F/R, BR-6510-48-16G-R)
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

SECTION_NAME = "多厂商真实部件（Batch2 群晖/博科/思科）"

# (param_name, part_pn, part_class, official_pn, usd, mult_conv, grade, caliber, desc, url, remark)
PARTS_SPEC = [
    # 群晖 5 款（B 级 B&H 零售空机，直接 ×8.023，不乘 0.55）
    (
        "P_SYN_DS2422P", "SYN-DS2422P", "NAS机箱", "DS2422+", 1999.99, False, "B", "【空机整机】",
        "群晖 Synology DS2422+ 12盘位桌面NAS空机(无盘)",
        "https://www.bhphotovideo.com/c/product/1674616-REG/synology_discstation_ds2422_12bay_nas.html",
        "B级B&H零售空机 $1,999.99×8.023（不乘0.55）；12盘位无盘不含延保",
    ),
    (
        "P_SYN_RS1221RPP", "SYN-RS1221RPP", "NAS机箱", "RS1221RP+", 2149.99, False, "B", "【空机整机】",
        "群晖 Synology RS1221RP+ 2U8盘位双电机架NAS空机(无盘)",
        "https://www.bhphotovideo.com/c/product/1617675-REG/synology_rackstation_rs1221rp_8_bay_nas.html",
        "B级B&H零售空机 $2,149.99×8.023（不乘0.55）；8盘位双电无盘",
    ),
    (
        "P_SYN_RS422P", "SYN-RS422P", "NAS机箱", "RS422+", 799.99, False, "B", "【空机整机】",
        "群晖 Synology RS422+ 1U4盘位机架NAS空机(无盘)",
        "https://www.bhphotovideo.com/c/product/1710267-REG/synology_rackstation_rs422_syn_nas.html",
        "B级B&H零售空机 $799.99×8.023（不乘0.55）；4盘位无盘",
    ),
    (
        "P_SYN_DS223", "SYN-DS223", "NAS机箱", "DS223", 243.0, False, "B", "【空机整机】",
        "群晖 Synology DS223 2盘位桌面NAS空机(无盘)",
        "https://www.bhphotovideo.com/c/product/1749254-REG/synology_diskstation_ds223_2_bay_nas.html",
        "B级B&H零售空机 $243×8.023（不乘0.55）；2盘位无盘",
    ),
    (
        "P_SYN_DS223J", "SYN-DS223J", "NAS机箱", "DS223j", 167.0, False, "B", "【空机整机】",
        "群晖 Synology DS223j 2盘位入门桌面NAS空机(无盘)",
        "https://www.bhphotovideo.com/c/product/1774147-REG/synology_ds223j_2_bay_nas_enclosure.html",
        "B级B&H零售空机 $167×8.023（不乘0.55）；2盘位无盘",
    ),
    # 博科 6510 6 款 + 思科 MDS 9148T（C 级 GPL × P_STO_CONV_LIST）
    (
        "P_BR_6510_24_16G_R", "BR-6510-24-16G-R", "SAN交换机", "BR-6510-24-16G-R", 27235.0, True, "C", "【基础机身】",
        "Brocade 6510 24口 16Gb FC交换机(BR-6510-24-16G-R,含24×16G SWL SFP)",
        "https://itprice.com/brocade/br-6510-24-16g-r.html",
        "itprice GPL $27,235×8.023×P_STO_CONV_LIST；已含24颗16G SFP，不另加光模块",
    ),
    (
        "P_BR_6510_24_16G_F", "BR-6510-24-16G-F", "SAN交换机", "BR-6510-24-16G-F", 27235.0, True, "C", "【基础机身】",
        "Brocade 6510 24口 16Gb FC交换机(BR-6510-24-16G-F,含24×16G SWL SFP,反风道)",
        "https://itprice.com/brocade/br-6510-24-16g-f.html",
        "itprice GPL $27,235×8.023×P_STO_CONV_LIST；已含24颗16G SFP，不另加光模块",
    ),
    (
        "P_BR_6510_24_8G_R", "BR-6510-24-8G-R", "SAN交换机", "BR-6510-24-8G-R", 20950.0, True, "C", "【基础机身】",
        "Brocade 6510 24口 8Gb FC交换机(BR-6510-24-8G-R,含24×8G SWL SFP)",
        "https://itprice.com/brocade/br-6510-24-8g-r.html",
        "itprice GPL $20,950×8.023×P_STO_CONV_LIST；已含24颗8G SFP，不另加光模块",
    ),
    (
        "P_BR_6510_24_8G_F", "BR-6510-24-8G-F", "SAN交换机", "BR-6510-24-8G-F", 20950.0, True, "C", "【基础机身】",
        "Brocade 6510 24口 8Gb FC交换机(BR-6510-24-8G-F,含24×8G SWL SFP,反风道)",
        "https://itprice.com/brocade/br-6510-24-8g-f.html",
        "itprice GPL $20,950×8.023×P_STO_CONV_LIST；已含24颗8G SFP，不另加光模块",
    ),
    (
        "P_BR_6510_48_16G_R", "BR-6510-48-16G-R", "SAN交换机", "BR-6510-48-16G-R", 73286.0, True, "C", "【基础机身】",
        "Brocade 6510 48口 16Gb FC交换机(BR-6510-48-16G-R,含48×16G SFP+ENT包)",
        "https://itprice.com/brocade/br-6510-48-16g-r.html",
        "itprice GPL $73,286×8.023×P_STO_CONV_LIST；已含48颗16G SFP与企业软件包",
    ),
    (
        "P_BR_6510_48_16G_F", "BR-6510-48-16G-F", "SAN交换机", "BR-6510-48-16G-F", 73286.0, True, "C", "【基础机身】",
        "Brocade 6510 48口 16Gb FC交换机(BR-6510-48-16G-F,含48×16G SFP+ENT包,反风道)",
        "https://itprice.com/brocade/br-6510-48-16g-f.html",
        "itprice GPL $73,286×8.023×P_STO_CONV_LIST；已含48颗16G SFP与企业软件包",
    ),
    (
        "P_CSCO_MDS9148T_24", "CSCO-MDS9148T-24", "SAN交换机", "DS-C9148T-24EK9", 29712.52, True, "C", "【基础机身】",
        "Cisco MDS 9148T 24口激活 32Gb FC交换机(DS-C9148T-24EK9,无光模块)",
        "https://itprice.com/cisco/ds-c9148t-24ek9.html",
        "itprice GPL $29,712.52×8.023×P_STO_CONV_LIST；物理48口默认24口无SFP，不套给9148/9148S",
    ),
]

DEVICE_BOMS = {
    # 群晖 5 台
    "STO-02607": [  # DS2422+ (12盘位)
        ("SYN-DS2422P",   1, 1, False, "DS2422+【B级B&H零售空机】12盘位"),
        ("STO-HDD-SATA4", 6, 12, True, "12盘位 半配6盘 / 满配12盘（4TB SATA）"),
    ],
    "STO-02633": [  # RS1221RP+ (8盘位双电)
        ("SYN-RS1221RPP", 1, 1, False, "RS1221RP+【B级B&H零售空机】8盘位双电"),
        ("STO-HDD-SATA4", 4, 8, True,  "8盘位 半配4盘 / 满配8盘（4TB SATA）"),
    ],
    "STO-02645": [  # RS422+ (4盘位)
        ("SYN-RS422P",    1, 1, False, "RS422+【B级B&H零售空机】4盘位"),
        ("STO-HDD-SATA4", 2, 4, True,  "4盘位 半配2盘 / 满配4盘（4TB SATA）"),
    ],
    "STO-02616": [  # DS223 (2盘位)
        ("SYN-DS223",     1, 1, False, "DS223【B级B&H零售空机】2盘位"),
        ("STO-HDD-SATA4", 1, 2, True,  "2盘位 半配1盘 / 满配2盘（4TB SATA）"),
    ],
    "STO-02617": [  # DS223j (2盘位)
        ("SYN-DS223J",    1, 1, False, "DS223j【B级B&H零售空机】2盘位"),
        ("STO-HDD-SATA4", 1, 2, True,  "2盘位 半配1盘 / 满配2盘（4TB SATA）"),
    ],
    # 博科 6510 5 台（含光模块料号不另加 SFP）
    "STO-00278": [
        ("BR-6510-24-16G-F", 1, 1, False, "BR-6510-24-16G-F 24口激活+24×16G SWL SFP（不另加光模块）"),
    ],
    "STO-00279": [
        ("BR-6510-24-16G-R", 1, 1, False, "BR-6510-24-16G-R 24口激活+24×16G SWL SFP（不另加光模块）"),
    ],
    "STO-00280": [
        ("BR-6510-24-8G-F",  1, 1, False, "BR-6510-24-8G-F 24口激活+24×8G SWL SFP（不另加光模块）"),
    ],
    "STO-00281": [
        ("BR-6510-24-8G-R",  1, 1, False, "BR-6510-24-8G-R 24口激活+24×8G SWL SFP（不另加光模块）"),
    ],
    "STO-00282": [
        ("BR-6510-48-16G-R", 1, 1, False, "BR-6510-48-16G-R 48口激活+48×16G SWL SFP+ENT软件（不另加光模块或软件）"),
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

        for pname, part_pn, pcls, off_pn, usd, mult_conv, grade, caliber, desc, url, remark in PARTS_SPEC:
            if mult_conv:
                formula = f"=ROUND({usd:g}*8.023*P_STO_CONV_LIST, 0)"
                nature = "C级目录价折算"
                note = f"{grade}级实采({off_pn}): {caliber} ${usd:,.2f}×8.023×P_STO_CONV_LIST | {url}"
            else:
                formula = f"=ROUND({usd:g}*8.023, 0)"
                nature = "B级零售空机价"
                note = f"{grade}级零售空机({off_pn}): {caliber} ${usd:,.2f}×8.023(不乘0.55) | {url}"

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

            src_txt = f"{grade}级实采({off_pn}) {url}"
            if part_pn not in ex_parts:
                db.add(StoragePricingPart(
                    sort_order=next_sort_pt, pn=part_pn, part_class=pcls, description=desc,
                    apply_brand_coef=False, price_value=None, price_formula=f"={pname}",
                    price_nature=nature, price_source=src_txt,
                    price_date="2026-11-28", remark=remark,
                ))
                next_sort_pt += 1
                changes["part_added"] += 1

        db.flush()

        devs = (
            db.query(StorageDevice)
            .filter(StorageDevice.standard_id.in_(list(DEVICE_BOMS.keys())))
            .order_by(StorageDevice.standard_id)
            .all()
        )
        for d in devs:
            desired = DEVICE_BOMS[d.standard_id]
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
        print("\n=== Batch 2（群晖5台 + 博科5台）闭环价格 ===")
        for d in devs:
            r = ctx.compute_device(d)
            print(f"  {d.standard_id} | {d.manufacturer:14s} | {d.model:18s} | std=¥{r['standard_price']:>9,} | full=¥{r['full_price']:>9,} | orig=¥{int(d.original_price or 0):>9,}")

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

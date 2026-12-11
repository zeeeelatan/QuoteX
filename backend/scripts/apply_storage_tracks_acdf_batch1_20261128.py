"""Track A / C / D / F 第一批实采部件与型号自有 BOM 入库（2026-11-28，100% 幂等）。

数据源：
- Track A: pilot/存储部件库_TrackA_HPE_MSA2060_结果_20261128.xlsx（6 个 C 级 SKU，乘 P_STO_CONV_LIST）
- Track F: pilot/存储部件库_TrackF_NAS空机_结果_20261128.xlsx（5 个 A 级官网商城实价，直接 ×8.023，不乘 0.55）
- Track C: pilot/存储部件库_TrackC_交换机_结果_20261128.xlsx（3 个 C 级 SKU，乘 P_STO_CONV_LIST）
- Track D: pilot/存储部件库_TrackD_磁带_结果_20261128.xlsx（1 个 C 级内置 LTO-8 驱动器，乘 P_STO_CONV_LIST）

覆盖 7 台在库设备建立自有 storage_device_bom（累计闭环从 51 台扩至 58 台）：
- STO-01708 (HPE MSA2060)
- STO-03410 (QNAP TS-873AeU-RP) / STO-02930 (QNAP TS-1673AU-RP) / STO-03157 (QNAP TS-h1886XU-RP)
- STO-03307 (QNAP TL-D800C) / STO-03305 (QNAP TL-D1600S)
- STO-00463 (戴尔 DS-6620B)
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

SECTION_NAME = "多厂商真实部件（Track A/C/D/F 实采）"

# (param_name, part_pn, part_class, official_pn, usd, multiply_conv, grade, caliber, desc, url, remark)
PARTS_SPEC = [
    # Track A: HPE MSA 2060 (C级 GPL × P_STO_CONV_LIST)
    (
        "P_HPE_HA_MSA2060_FC_SFF", "HPE-HA-MSA2060-FC-SFF", "控制框", "R0Q74A", 12398.4, True, "C", "【HA双控含机箱】",
        "HPE MSA 2060 16Gb FC SFF 2U24 HA双控整机(R0Q74A,无盘无SFP)",
        "https://itprice.com/hp/r0q74a.html",
        "itprice GPL $12,398.40×8.023×P_STO_CONV_LIST；机箱+双控+双电源，无盘无SFP",
    ),
    (
        "P_HPE_HA_MSA2060_FC_LFF", "HPE-HA-MSA2060-FC-LFF", "控制框", "R0Q73A", 12398.4, True, "C", "【HA双控含机箱】",
        "HPE MSA 2060 16Gb FC LFF 2U12 HA双控整机(R0Q73A,无盘无SFP)",
        "https://itprice.com/hp/r0q73a.html",
        "itprice GPL $12,398.40×8.023×P_STO_CONV_LIST；2U12 LFF，无盘无SFP",
    ),
    (
        "P_HPE_HA_MSA2060_ISCSI_SFF", "HPE-HA-MSA2060-ISCSI-SFF", "控制框", "R0Q76A", 12398.4, True, "C", "【HA双控含机箱】",
        "HPE MSA 2060 10GbE iSCSI SFF 2U24 HA双控整机(R0Q76A,无盘无光模块)",
        "https://itprice.com/hp/r0q76a.html",
        "itprice GPL $12,398.40×8.023×P_STO_CONV_LIST；2U24 SFF iSCSI，无盘",
    ),
    (
        "P_HPE_HA_MSA2060_SAS_SFF", "HPE-HA-MSA2060-SAS-SFF", "控制框", "R0Q78A", 12286.4, True, "C", "【HA双控含机箱】",
        "HPE MSA 2060 12Gb SAS SFF 2U24 HA双控整机(R0Q78A,无盘)",
        "https://itprice.com/hp/r0q78a.html",
        "itprice GPL $12,286.40×8.023×P_STO_CONV_LIST；SAS主机口，无盘",
    ),
    (
        "P_HPE_HA_MSA2060_SAS_LFF", "HPE-HA-MSA2060-SAS-LFF", "控制框", "R0Q77A", 12286.4, True, "C", "【HA双控含机箱】",
        "HPE MSA 2060 12Gb SAS LFF 2U12 HA双控整机(R0Q77A,无盘)",
        "https://itprice.com/hp/r0q77a.html",
        "itprice GPL $12,286.40×8.023×P_STO_CONV_LIST；2U12 LFF SAS，无盘",
    ),
    (
        "P_HPE_SHF_MSA2060_LFF", "HPE-SHF-MSA2060-LFF", "扩展柜底座", "R0Q39A", 3500.0, True, "C", "【纯空框】",
        "HPE MSA 2060 2U12 LFF 扩展空框(R0Q39A,含双I/O模块与SAS线)",
        "https://itprice.com/hp/r0q39a.html",
        "itprice GPL $3,500×8.023×P_STO_CONV_LIST；2U12纯空框，无盘",
    ),
    # Track F: QNAP 美国官网商城 A 级直营零售价（直接 ×8.023，不乘 0.55）
    (
        "P_QNAP_TS_873AEU_RP", "QNAP-TS-873AEU-RP", "NAS机箱", "TS-873AeU-RP-4G-US", 2199.0, False, "A", "【空机整机】",
        "QNAP TS-873AeU-RP 2U8盘位机架NAS空机(TS-873AeU-RP-4G-US,无盘)",
        "https://store.qnap.com/ts-873aeu-rp-4g-us.html",
        "A级官网直营商城零售价 $2,199×8.023（不乘0.55）；不含硬盘与延保",
    ),
    (
        "P_QNAP_TS_1673AU_RP", "QNAP-TS-1673AU-RP", "NAS机箱", "TS-1673AU-RP-16G-US", 3199.0, False, "A", "【空机整机】",
        "QNAP TS-1673AU-RP 3U16盘位机架NAS空机(TS-1673AU-RP-16G-US,无盘)",
        "https://store.qnap.com/ts-1673au-rp-16g-us.html",
        "A级官网直营商城零售价 $3,199×8.023（不乘0.55）；不含硬盘与延保",
    ),
    (
        "P_QNAP_TS_H1886XU_RP", "QNAP-TS-H1886XU-RP", "NAS机箱", "TS-h1886XU-RP-R2-D1622-32G-US", 5099.0, False, "A", "【空机整机】",
        "QNAP TS-h1886XU-RP 2U18盘位企业NAS空机(R2 Xeon D-1622 32G,无盘)",
        "https://store.qnap.com/ts-h1886xu-rp-r2-d1622-32g-us.html",
        "A级官网直营商城零售价 $5,099×8.023（不乘0.55）；12HDD+6SSD空位，无盘",
    ),
    (
        "P_QNAP_TL_D800C", "QNAP-TL-D800C", "扩展柜底座", "TL-D800C-US", 559.0, False, "A", "【纯空框】",
        "QNAP TL-D800C 8盘位桌面USB 3.2 JBOD扩展空框(TL-D800C-US,无盘)",
        "https://store.qnap.com/tl-d800c-us.html",
        "A级官网直营商城零售价 $559×8.023（不乘0.55）；纯空框无盘",
    ),
    (
        "P_QNAP_TL_D1600S", "QNAP-TL-D1600S", "扩展柜底座", "TL-D1600S-US", 1349.0, False, "A", "【纯空框】",
        "QNAP TL-D1600S 16盘位桌面SATA JBOD扩展空框(TL-D1600S-US,无盘)",
        "https://store.qnap.com/tl-d1600s-us.html",
        "A级官网直营商城零售价 $1,349×8.023（不乘0.55）；12HDD+4SSD空位，无盘",
    ),
    # Track C: G620 交换机 (C级 GPL × P_STO_CONV_LIST)
    (
        "P_NTAP_SW_G620_24_NOSFP", "NTAP-SW-G620-24-NOSFP", "SAN交换机", "X-G620-24-R-M", 18420.0, True, "C", "【基础机身】",
        "NetApp渠道 G620 24口 32Gb FC交换机基础机身(X-G620-24-R-M,无光模块)",
        "https://itprice.com/netapp/x-g620-24-r-m.html",
        "itprice GPL $18,420(折扣类C)×8.023×P_STO_CONV_LIST；24口激活无SFP，不跨品牌套博科",
    ),
    (
        "P_DELL_SW_DS6620B_24_SFP", "DELL-SW-DS6620B-24-SFP", "SAN交换机", "210-AJSX", 30948.0, True, "C", "【基础机身】",
        "Dell DS-6620B (G620) 24口 32Gb FC交换机(210-AJSX,含24×32G SWL SFP)",
        "https://itprice.com/dell/210-ajsx.html",
        "itprice GPL $30,948×8.023×P_STO_CONV_LIST；含24口激活+24颗32G光模块，不另加SFP",
    ),
    (
        "P_DELL_POD_G620_12P_SFP", "DELL-POD-G620-12P-SFP", "端口许可", "631-ABBN", 16754.0, True, "C", "【单卡/单模块】",
        "Dell Gen6 中端 12口 POD 激活许可+12×32G SWL SFP(631-ABBN)",
        "https://itprice.com/dell/631-abbn.html",
        "itprice GPL $16,754×8.023×P_STO_CONV_LIST；已含12颗32G光模块，不另加SFP",
    ),
    # Track D: HPE 内置 LTO-8 磁带机 (C级 GPL × P_STO_CONV_LIST)
    (
        "P_HPE_DRV_LTO8_INT", "HPE-DRV-LTO8-INT", "磁带驱动", "BC024A", 6269.0, True, "C", "【单卡/单模块】",
        "HPE LTO-8 Ultrium 30750 服务器内置磁带驱动器(BC024A,TAA Int)",
        "https://itprice.com/hp/bc024a.html",
        "itprice GPL $6,269×8.023×P_STO_CONV_LIST；服务器内置磁带机，不用于带库半高驱动器",
    ),
]

DEVICE_BOMS = {
    "STO-01708": [  # HPE MSA2060
        ("HPE-HA-MSA2060-FC-SFF", 1, 1, False, "R0Q74A【HA双控含机箱】只计1次（2U24 16Gb FC SFF 无盘）"),
        ("STO-HDD-SAS24",        12, 24, True, "2U24 半配12盘 / 满配24盘（2.4TB 10K SAS）"),
    ],
    "STO-03410": [  # QNAP TS-873AeU-RP (8盘位机架NAS)
        ("QNAP-TS-873AEU-RP", 1, 1, False, "TS-873AeU-RP-4G-US【A级官网空机】"),
        ("STO-HDD-SATA4",     4, 8, True,  "8盘位 半配4盘 / 满配8盘（4TB SATA）"),
    ],
    "STO-02930": [  # QNAP TS-1673AU-RP (16盘位机架NAS)
        ("QNAP-TS-1673AU-RP", 1, 1, False, "TS-1673AU-RP-16G-US【A级官网空机】"),
        ("STO-HDD-SATA4",     8, 16, True, "16盘位 半配8盘 / 满配16盘（4TB SATA）"),
    ],
    "STO-03157": [  # QNAP TS-h1886XU-RP (12×HDD + 6×SSD)
        ("QNAP-TS-H1886XU-RP", 1, 1, False, "TS-h1886XU-RP-R2-D1622-32G-US【A级官网空机】"),
        ("STO-HDD-SATA4",      6, 12, True, "12个HDD盘位 半配6盘 / 满配12盘（4TB SATA）"),
    ],
    "STO-03307": [  # QNAP TL-D800C (8盘位 USB JBOD 纯空框)
        ("QNAP-TL-D800C", 1, 1, False, "TL-D800C-US【A级官网纯空框】8盘位USB JBOD"),
        ("STO-HDD-SATA4", 0, 8, True,  "标配纯空框(0盘) / 满配8盘（4TB SATA）"),
    ],
    "STO-03305": [  # QNAP TL-D1600S (16盘位 SATA JBOD 纯空框)
        ("QNAP-TL-D1600S", 1, 1, False, "TL-D1600S-US【A级官网纯空框】16盘位SATA JBOD"),
        ("STO-HDD-SATA4",  0, 12, True, "标配纯空框(0盘) / 满配12盘HDD（4TB SATA）"),
    ],
    "STO-00463": [  # Dell DS-6620B (G620 24口含光 + 12口POD含光)
        ("DELL-SW-DS6620B-24-SFP", 1, 1, False, "210-AJSX【基础机身】24口激活+24×32G SWL SFP"),
        ("DELL-POD-G620-12P-SFP",  0, 2, True,  "631-ABBN 12口POD+12×32G SFP：标配24口(0套) / 满配48口(2套)"),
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
                nature = "A级官网实价"
                note = f"{grade}级官网直营({off_pn}): {caliber} ${usd:,.2f}×8.023(不乘0.55) | {url}"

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
        print("\n=== Track A/C/D/F 第一批 7 台闭环价格 ===")
        for d in devs:
            r = ctx.compute_device(d)
            print(f"  {d.standard_id} | {d.manufacturer:18s} | {d.model:16s} | std=¥{r['standard_price']:>9,} | full=¥{r['full_price']:>9,} | orig=¥{int(d.original_price or 0):>9,}")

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

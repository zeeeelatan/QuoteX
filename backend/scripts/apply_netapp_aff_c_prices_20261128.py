"""NetApp AFF 全闪系列 C 级官方料号目录价入库与 HA 整机 BOM 去重（2026-11-28，100% 幂等）。

数据源：
- pilot/存储部件库_NetApp_AFF系列待采价格清单_20261128_结果_20261128.xlsx
- pilot/采集任务_20261128/NetApp_AFF系列部件价格_evidence/NetApp_AFF系列部件价_证据摘录_20261128.md

核心口径（严格遵循证据摘录与 D-067）：
1. 13 个实采 C 级官方 PN 目录价按 `=ROUND(USD*8.023*P_STO_CONV_LIST, 0)` 入库，apply_brand_coef=False；
2. 9 款采到【HA双控含机箱】整机/机头价的机型（A200/A220/A250/A300/A320/A400/A700/A800/A900），
   在 storage_device_bom 中改为仅计 HA 整机头 1 次，移除重复叠加的过渡空框或过渡控制器行；
3. 4 款未采到无盘整机价的机型（A150/C190/C250/A700s）保留 D 级过渡控制框/控制器，
   不采用预研约价或含盘套装；其中 C250 / A700s 的 PCIe 卡自动联动为实采 C 级 X91135A-C。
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

# (param_name, part_pn, official_pn, usd_gpl, caliber, new_desc, source_url, remark)
AFF_C_UPDATES = [
    # 2 个纯空框
    (
        "P_NTAP_SHF_DS224C", "NTAP-SHF-DS224C", "DS224C-B-0-24-N-C", 5070.0, "【纯空框】",
        "NetApp DS224C 2U24 12Gb SAS 扩展盘框(DS224C-B-0-24-N-C,空框)",
        "https://itprice.com/netapp/ds224c-b-0-24-n-c.html",
        "itprice GPL $5,070(折扣类D)×8.023×P_STO_CONV_LIST；2U24 12G Empty",
    ),
    (
        "P_NTAP_SHF_NS224", "NTAP-SHF-NS224", "NS224-0-24-C", 15000.0, "【纯空框】",
        "NetApp NS224 2U24 NVMe 扩展盘框(NS224-0-24-C,空框)",
        "https://itprice.com/netapp/ns224-0-24-c.html",
        "itprice GPL $15,000(折扣类D)×8.023×P_STO_CONV_LIST；2U24 NVMe Empty",
    ),
    # 2 个单卡
    (
        "P_NTAP_IO_32GFC_4P", "NTAP-IO-32GFC-4P", "X91135A-C", 9150.0, "【单卡】",
        "NetApp 4口 32Gb FC PCIe IO模块(X91135A-C,含SR SFP)",
        "https://itprice.com/netapp/x91135a-c.html",
        "itprice GPL $9,150(折扣类L)×8.023×P_STO_CONV_LIST；单卡含SR SFP",
    ),
    (
        "P_NTAP_IO_100GE_2P", "NTAP-IO-100GE-2P", "X91148A-C", 11000.0, "【单卡】",
        "NetApp 2口 100GbE RoCE PCIe IO模块(X91148A-C,BareCage)",
        "https://itprice.com/netapp/x91148a-c.html",
        "itprice GPL $11,000(折扣类L)×8.023×P_STO_CONV_LIST；单卡BareCage不含光模块",
    ),
    # 4 个独立机头框（含HA双控）
    (
        "P_NTAP_FRM_AFF_3U_HEAD", "NTAP-FRM-AFF-3U-HEAD", "AFF-A300A-002", 22500.0, "【HA双控含机箱】",
        "NetApp AFF A300 3U HA双控机头(AFF-A300A-002,Base Bundle无盘)",
        "https://itprice.com/netapp/aff-a300a-002.html",
        "itprice GPL $22,500(折扣类D)×8.023×P_STO_CONV_LIST；含双控+机箱，BOM只计1次",
    ),
    (
        "P_NTAP_FRM_AFF_2U_HEAD", "NTAP-FRM-AFF-2U-HEAD", "AFF-A320A-001", 27500.0, "【HA双控含机箱】",
        "NetApp AFF A320 2U NVMe HA双控机头(AFF-A320A-001,BaseBundle无盘)",
        "https://itprice.com/netapp/aff-a320a-001.html",
        "itprice GPL $27,500(折扣类D)×8.023×P_STO_CONV_LIST；含双控+机箱，BOM只计1次",
    ),
    (
        "P_NTAP_FRM_AFF_4U_HEAD", "NTAP-FRM-AFF-4U-HEAD", "AFF-A400A-003", 26545.0, "【HA双控含机箱】",
        "NetApp AFF A400 4U HA双控机头(AFF-A400A-003,Ethernet Bundle无盘)",
        "https://itprice.com/netapp/aff-a400a-003.html",
        "itprice GPL $26,545(折扣类D)×8.023×P_STO_CONV_LIST；含双控+机箱，BOM只计1次",
    ),
    (
        "P_NTAP_FRM_AFF_4U48_NVME", "NTAP-FRM-AFF-4U48-NVME", "AFF-A800-100-C", 250120.0, "【HA双控含机箱】",
        "NetApp AFF A800 4U48 NVMe HA双控整机(AFF-A800-100-C,100G无盘)",
        "https://itprice.com/netapp/aff-a800-100-c.html",
        "itprice GPL $250,120(折扣类L)×8.023×P_STO_CONV_LIST；含双控+机箱+电源，BOM只计1次",
    ),
    # 5 个型号专属 HA 双控整机（写在对应型号行，BOM 只计 1 次并去掉共用过渡框）
    (
        "P_NTAP_CTL_AFF_A200", "NTAP-CTL-AFF-A200", "AFF-A200A-001", 5000.0, "【HA双控含机箱】",
        "NetApp AFF A200 2U24 HA双控整机(AFF-A200A-001,BASE Bundle无盘)",
        "https://itprice.com/netapp/aff-a200a-001.html",
        "itprice GPL $5,000(折扣类D)×8.023×P_STO_CONV_LIST；含2U24机箱+双控，BOM只计1次",
    ),
    (
        "P_NTAP_CTL_AFF_A220", "NTAP-CTL-AFF-A220", "AFF-A220A-001", 7500.0, "【HA双控含机箱】",
        "NetApp AFF A220 2U24 HA双控整机(AFF-A220A-001,BASE Bundle CNA无盘)",
        "https://itprice.com/netapp/aff-a220a-001.html",
        "itprice GPL $7,500(折扣类D)×8.023×P_STO_CONV_LIST；含2U24机箱+双控，BOM只计1次",
    ),
    (
        "P_NTAP_CTL_AFF_A250", "NTAP-CTL-AFF-A250", "AFF-A250A-001", 8615.0, "【HA双控含机箱】",
        "NetApp AFF A250 2U24 NVMe HA双控整机(AFF-A250A-001,无盘)",
        "https://itprice.com/netapp/aff-a250a-001.html",
        "itprice GPL $8,615(折扣类D)×8.023×P_STO_CONV_LIST；含2U24 NVMe机箱+双控，BOM只计1次",
    ),
    (
        "P_NTAP_CTL_AFF_A700", "NTAP-CTL-AFF-A700", "AFF-A700A-201-C", 192400.0, "【HA双控含机箱】",
        "NetApp AFF A700 8U HA双控整机(AFF-A700A-201-C,40G SAS无盘)",
        "https://itprice.com/netapp/aff-a700a-201-c.html",
        "itprice GPL $192,400(折扣类L)×8.023×P_STO_CONV_LIST；含8U机箱+双控+电源，BOM只计1次",
    ),
    (
        "P_NTAP_CTL_AFF_A900", "NTAP-CTL-AFF-A900", "AFF-A900A-201-C", 275000.0, "【HA双控含机箱】",
        "NetApp AFF A900 8U HA双控整机(AFF-A900A-201-C,100GbE无盘)",
        "https://itprice.com/netapp/aff-a900a-201-c.html",
        "itprice GPL $275,000(折扣类L)×8.023×P_STO_CONV_LIST；含8U机箱+双控+电源，BOM只计1次",
    ),
]

# 9 款已采到【HA双控含机箱】整机价的机型 BOM（严格只计 HA 整机 1 次，零重复计价）
HA_DEDUP_BOMS = {
    "AFF A200": [
        ("NTAP-CTL-AFF-A200", 1, 1, False, "AFF-A200A-001【HA双控含机箱】只计1次（含2U24框+双控64GB RAM+8GB NVRAM）"),
        ("STO-SSD-SAS384",   12, 24, True, "2U24 半配12盘 / 满配24盘（SAS SSD）"),
    ],
    "AFF A220": [
        ("NTAP-CTL-AFF-A220", 1, 1, False, "AFF-A220A-001【HA双控含机箱】只计1次（含2U24框+双控64GB RAM+8GB NVRAM）"),
        ("STO-SSD-SAS384",   12, 24, True, "2U24 半配12盘 / 满配24盘（SAS SSD）"),
    ],
    "AFF A250": [
        ("NTAP-CTL-AFF-A250", 1, 1, False, "AFF-A250A-001【HA双控含机箱】只计1次（含2U24 NVMe框+双控128GB RAM+16GB NVRAM）"),
        ("NTAP-IO-32GFC-4P",  0, 2, True,  "X91135A-C 4×32Gb FC单卡：标配板载25GbE；满配2张32G FC卡"),
        ("STO-SSD-NVME384",  12, 24, True, "2U24 端到端NVMe 半配12盘 / 满配24盘"),
    ],
    "AFF A300": [
        ("NTAP-FRM-AFF-3U-HEAD", 1, 1, False, "AFF-A300A-002【HA双控含机箱】只计1次（含3U机头+双控256GB RAM+32GB NVRAM）"),
        ("NTAP-SHF-DS224C",      1, 2, True,  "DS224C-B-0-24-N-C 2U24 SAS空框：标配1框 / 满配2框"),
        ("NTAP-IO-32GFC-4P",     2, 4, True,  "X91135A-C 4×32Gb FC单卡：标配2张 / 满配4张"),
        ("STO-SSD-SAS384",      12, 48, True, "标配12盘 / 满配48盘（SAS SSD）"),
    ],
    "AFF A320": [
        ("NTAP-FRM-AFF-2U-HEAD", 1, 1, False, "AFF-A320A-001【HA双控含机箱】只计1次（含2U NVMe机头+双控384GB RAM+32GB NVRAM）"),
        ("NTAP-SHF-NS224",       1, 2, True,  "NS224-0-24-C 2U24 NVMe空框：标配1框 / 满配2框"),
        ("NTAP-IO-100GE-2P",     2, 4, True,  "X91148A-C 2×100GbE单卡：标配2张 / 满配4张"),
        ("STO-SSD-NVME384",     12, 48, True, "标配12盘 / 满配48盘（NVMe SSD）"),
    ],
    "AFF A400": [
        ("NTAP-FRM-AFF-4U-HEAD", 1, 1, False, "AFF-A400A-003【HA双控含机箱】只计1次（含4U机头+双控256GB RAM+硬件加速）"),
        ("NTAP-SHF-NS224",       1, 2, True,  "NS224-0-24-C 2U24 NVMe空框：标配1框 / 满配2框"),
        ("NTAP-IO-32GFC-4P",     2, 4, True,  "X91135A-C 4×32Gb FC单卡：标配2张 / 满配4张"),
        ("STO-SSD-NVME384",     24, 48, True, "标配24盘 / 满配48盘（NVMe SSD）"),
        ("STO-SW-HIGH",          1, 1, False, "ONTAP 高级特性软件许可包"),
    ],
    "AFF A700": [
        ("NTAP-CTL-AFF-A700", 1, 1, False, "AFF-A700A-201-C【HA双控含机箱】只计1次（含8U机箱+双控512GB RAM+64GB NVRAM）"),
        ("NTAP-SHF-NS224",    2, 4, True,  "NS224-0-24-C 2U24 NVMe空框：标配2框 / 满配4框"),
        ("NTAP-IO-32GFC-4P",  4, 8, True,  "X91135A-C 4×32Gb FC单卡：标配4张 / 满配8张"),
        ("STO-SSD-NVME384",  24, 96, True, "标配24盘 / 满配96盘（NVMe SSD）"),
        ("STO-SW-HIGH",       1, 1, False, "ONTAP 高级特性软件许可包"),
    ],
    "AFF A800": [
        ("NTAP-FRM-AFF-4U48-NVME", 1, 1, False, "AFF-A800-100-C【HA双控含机箱】只计1次（含4U48 NVMe机箱+双控1.28TB RAM+64GB NVRAM）"),
        ("NTAP-IO-100GE-2P",       4, 8, True,  "X91148A-C 2×100GbE单卡：标配4张 / 满配8张"),
        ("STO-SSD-NVME384",       24, 48, True, "本机4U48 半配24盘 / 满配48盘（NVMe SSD）"),
        ("STO-SW-AFA-ENT",         1, 1, False, "ONTAP 旗舰全闪高级软件许可包"),
    ],
    "AFF A900": [
        ("NTAP-CTL-AFF-A900", 1, 1, False, "AFF-A900A-201-C【HA双控含机箱】只计1次（含8U机箱+双控2TB RAM+128GB NVRAM）"),
        ("NTAP-SHF-NS224",    2, 4, True,  "NS224-0-24-C 2U24 NVMe空框：标配2框 / 满配4框"),
        ("NTAP-IO-100GE-2P",  4, 8, True,  "X91148A-C 2×100GbE单卡：标配4张 / 满配8张"),
        ("STO-SSD-NVME384",  48, 96, True, "标配48盘 / 满配96盘（NVMe SSD）"),
        ("STO-SW-AFA-ENT",    1, 1, False, "ONTAP 旗舰全闪高级软件许可包"),
    ],
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库")
    args = parser.parse_args()

    db = SessionLocal()
    changes = Counter()
    try:
        params_by_name = {p.name: p for p in db.query(StoragePricingParam).all() if p.name}
        parts_by_pn = {p.pn: p for p in db.query(StoragePricingPart).all()}

        for pname, part_pn, official_pn, usd, caliber, new_desc, url, remark in AFF_C_UPDATES:
            formula = f"=ROUND({usd:g}*8.023*P_STO_CONV_LIST, 0)"
            p_row = params_by_name.get(pname)
            if p_row:
                new_note = f"C级实采({official_pn}): {caliber} ${usd:,.0f}×8.023×P_STO_CONV_LIST | {url}"
                if p_row.formula != formula or p_row.value is not None or p_row.note != new_note:
                    p_row.value = None
                    p_row.formula = formula
                    p_row.note = new_note
                    changes["param_updated"] += 1

            pt_row = parts_by_pn.get(part_pn)
            if pt_row:
                src_txt = f"C级GPL({official_pn}) {url}"
                if (
                    pt_row.description != new_desc
                    or pt_row.price_nature != "C级目录价折算"
                    or pt_row.price_source != src_txt
                    or pt_row.apply_brand_coef is not False
                    or pt_row.remark != remark
                ):
                    pt_row.description = new_desc
                    pt_row.apply_brand_coef = False
                    pt_row.price_value = None
                    pt_row.price_formula = f"={pname}"
                    pt_row.price_nature = "C级目录价折算"
                    pt_row.price_source = src_txt
                    pt_row.price_date = "2026-11-28"
                    pt_row.remark = remark
                    changes["part_updated"] += 1

        # Update BOMs for the 9 HA-bundle models (zero double counting)
        aff_models = [
            "AFF A150", "AFF A200", "AFF A220", "AFF A250", "AFF A300", "AFF A320",
            "AFF A400", "AFF A700", "AFF A700s", "AFF A800", "AFF A900", "AFF C190", "AFF C250",
        ]
        devs = (
            db.query(StorageDevice)
            .filter(
                StorageDevice.manufacturer.ilike("%NetApp%"),
                StorageDevice.model.in_(aff_models),
                StorageDevice.is_archived == False,
            )
            .order_by(StorageDevice.standard_id)
            .all()
        )
        for d in devs:
            if d.model not in HA_DEDUP_BOMS:
                continue
            desired = HA_DEDUP_BOMS[d.model]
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
                changes["ha_bom_deduped"] += 1

        db.flush()
        ctx = load_storage_context(db)
        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print(f"P_STO_CONV_LIST = {ctx.params.get('P_STO_CONV_LIST')}")
        print("\n=== NetApp AFF 全闪 13 款最新闭环价格（×0.55 目录价折算） ===")
        for d in devs:
            r = ctx.compute_device(d)
            tag = "C级HA闭环" if d.model in HA_DEDUP_BOMS else "D级过渡(待补无盘价)"
            print(f"  {d.standard_id} | {d.model:9s} | {tag:16s} | std=¥{r['standard_price']:>10,} | full=¥{r['full_price']:>10,} | orig=¥{int(d.original_price or 0):>10,}")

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

"""将 2026-11-28 采集核验的 NetApp E 系列 C 级官方 PN 目录价落库（含 CONV_LIST 折算与 E56/E57 HIC 拆分）。

执行规则：
1. 新增可调参数 P_STO_CONV_LIST = 0.55（目录价折等效含税成交价系数，与小型机 D-062 K_MINI_LIST=0.55 对齐，后台可随时微调联动）；
2. 已采到真实官方 PN 目录价的 12 个部件 + 拆分后的 2 个 E5600/E5700 HIC（共 14 个）改为 `= 含税目录人民币*P_STO_CONV_LIST`，
   标记 `price_nature="目录价折算"`、`apply_brand_coef=False`（避免对已含 NetApp 品牌定价的目录价重复乘 1.15）；
3. 未采到的 5 个老件锚定同家族已采目录价部件按代差公式推算（同样 `apply_brand_coef=False`），消除 E2660>E2760 倒挂；
4. 同步更新 E5660 / E5760 的型号自有 BOM 使用各自真实 HIC PN（NTAP-HIC-E56-FC16-4P / NTAP-HIC-E57-FC32-4P）；
5. 100% 幂等。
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

SECTION_NAME = "NetApp E系列真实部件（推算待校准）"
COLLECT_DATE = "2026-11-28"
EVIDENCE_FILE = "NetApp_E系列部件价_证据摘录_20261128.md"

# 1. 参数更新（name -> (label, value, formula, note)）
PARAM_UPDATES = {
    "P_STO_CONV_LIST": (
        "存储目录价折成交系数（CONV_LIST）",
        0.55,
        None,
        "D-041/D-062 对齐：将美国含税 GPL 目录价折算为国内等效含税成交价（初值 0.55，后台可调并全量联动）",
    ),
    # 14 个 C 级真实官方 PN 目录价（含税目录人民币 = USD × 7.10 × 1.13 = USD × 8.023）
    "P_NTAP_FRM_DE6600": (
        "NetApp DE6600 4U60 SAS-2 机框",
        None,
        "=113285*P_STO_CONV_LIST",
        "C级目录折算：官方PN E-X5680A-0E-R6-C，USD 14,120 × 8.023 = ¥113,285（不含控制器）",
    ),
    "P_NTAP_FRM_DE460C": (
        "NetApp DE460C 4U60 SAS-3 机框",
        None,
        "=130277*P_STO_CONV_LIST",
        "C级目录折算：官方PN E-X5730A-0E-C，USD 16,238 × 8.023 = ¥130,277（不含控制器）",
    ),
    "P_NTAP_CTL_E2700_4G": (
        "NetApp E2700 控制器(4GB)",
        None,
        "=21863*P_STO_CONV_LIST",
        "C级目录折算：官方PN E-X270400A-R6，USD 2,725 × 8.023 = ¥21,863（No HIC/BBU；电池X-46381-00-R6另计$250）",
    ),
    "P_NTAP_CTL_E2700_8G": (
        "NetApp E2700 控制器(8GB)",
        None,
        "=29886*P_STO_CONV_LIST",
        "C级目录折算：官方PN E-X270800A-R6，USD 3,725 × 8.023 = ¥29,886（翻新备件观察均价¥12,704）",
    ),
    "P_NTAP_CTL_E2800_8G": (
        "NetApp E2800 控制器(8GB)",
        None,
        "=43525*P_STO_CONV_LIST",
        "C级目录折算：官方PN E2800A-8GB，USD 5,425 × 8.023 = ¥43,525（No HIC/BBU；翻新/二手备件均价¥1,797）",
    ),
    "P_NTAP_CTL_E2800_32G": (
        "NetApp E2800 控制器(32GB)",
        None,
        "=61737*P_STO_CONV_LIST",
        "C级目录折算：官方PN E2800A-32GB，USD 7,695 × 8.023 = ¥61,737（No HIC/BBU）",
    ),
    "P_NTAP_CTL_E5600_12G": (
        "NetApp E5600 控制器(12GB)",
        None,
        "=138926*P_STO_CONV_LIST",
        "C级目录折算：官方PN E5600A-12GB-0E-C，USD 17,316 × 8.023 = ¥138,926（No HIC）",
    ),
    "P_NTAP_CTL_E5600_48G": (
        "NetApp E5600 控制器(48GB)",
        None,
        "=173546*P_STO_CONV_LIST",
        "C级目录折算：官方PN E5600A-48GB-0E-C，USD 21,631 × 8.023 = ¥173,546（No HIC）",
    ),
    "P_NTAP_CTL_E5700_16G": (
        "NetApp E5700 控制器(16GB)",
        None,
        "=166718*P_STO_CONV_LIST",
        "C级目录折算：官方PN E5700A-16GB，USD 20,780 × 8.023 = ¥166,718（No HIC/BBU；电池X-00061-00另计$325）",
    ),
    "P_NTAP_CTL_E5700_64G": (
        "NetApp E5700 控制器(64GB)",
        None,
        "=216220*P_STO_CONV_LIST",
        "C级目录折算：官方PN E5700A-64GB / E5700B-64GB-0E-C，USD 26,950 × 8.023 = ¥216,220（No HIC）",
    ),
    "P_NTAP_HIC_FC16_4P": (
        "NetApp E2700 4口 16Gb FC HIC",
        None,
        "=11553*P_STO_CONV_LIST",
        "C级目录折算：官方PN X-56002-00-R6（E2700），USD 1,440 × 8.023 = ¥11,553",
    ),
    "P_NTAP_HIC_FC32_4P": (
        "NetApp E2800 4口 32Gb FC HIC",
        None,
        "=13238*P_STO_CONV_LIST",
        "C级目录折算：官方PN X-56034-00（E2800/EF280），USD 1,650 × 8.023 = ¥13,238",
    ),
    "P_NTAP_HIC_E56_FC16_4P": (
        "NetApp E5600 4口 16Gb FC HIC",
        None,
        "=17274*P_STO_CONV_LIST",
        "C级目录折算：官方PN X-56016-00-0E-C（E5600），USD 2,153 × 8.023 = ¥17,274",
    ),
    "P_NTAP_HIC_E57_FC32_4P": (
        "NetApp E5700 4口 32Gb FC HIC",
        None,
        "=17250*P_STO_CONV_LIST",
        "C级目录折算：官方PN X-56030-00（E5700/EF570），USD 2,150 × 8.023 = ¥17,250",
    ),
    # 5 个老件锚定同族已采目录价按代差推算（消除倒挂）
    "P_NTAP_CTL_E2600_2G": (
        "NetApp E2600 控制器(2GB)",
        None,
        "=P_NTAP_CTL_E2700_4G*0.8",
        "同族代差推算(D级)：无目录价，锚定 E2700-4G 目录折算价 × 0.80",
    ),
    "P_NTAP_CTL_E5400_6G": (
        "NetApp E5400 控制器(6GB)",
        None,
        "=P_NTAP_CTL_E5600_12G*0.72",
        "同族代差推算(D级)：无目录价，锚定 E5600-12G 目录折算价 × 0.72",
    ),
    "P_NTAP_CTL_E5400_12G": (
        "NetApp E5400 控制器(12GB)",
        None,
        "=P_NTAP_CTL_E5600_12G*0.78",
        "同族代差推算(D级)：无目录价，锚定 E5600-12G 目录折算价 × 0.78",
    ),
    "P_NTAP_CTL_E5500_12G": (
        "NetApp E5500 控制器(12GB)",
        None,
        "=P_NTAP_CTL_E5600_12G*0.85",
        "同族代差推算(D级)：无目录价，锚定 E5600-12G 目录折算价 × 0.85",
    ),
    "P_NTAP_HIC_FC8_4P": (
        "NetApp E2600/E5400 4口 8Gb FC HIC",
        None,
        "=P_NTAP_HIC_FC16_4P*0.75",
        "同族代差推算(D级)：无目录价，锚定 E2700 16Gb FC HIC × 0.75",
    ),
}

# 2. 部件库元数据更新（pn -> (part_class, description, formula, nature, source, remark)）
PART_UPDATES = {
    "NTAP-FRM-DE6600": (
        "控制框", "NetApp DE6600 4U60 SAS-2 高密控制框(空框, E-X5680A-0E-R6-C)", "=P_NTAP_FRM_DE6600",
        "目录价折算", "C级 GPL: E-X5680A-0E-R6-C ($14,120) | https://itprice.com/netapp/e-x5680a-0e-r6-c.html",
        f"4U 60×3.5\" 6Gb SAS-2 控制托盘空框(含双电源)；已按目录价折算，apply_brand_coef=FALSE；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-FRM-DE460C": (
        "控制框", "NetApp DE460C 4U60 SAS-3 高密控制框(空框, E-X5730A-0E-C)", "=P_NTAP_FRM_DE460C",
        "目录价折算", "C级 GPL: E-X5730A-0E-C ($16,238) | https://itprice.com/netapp/e-x5730a-0e-c.html",
        f"4U 60×3.5\" 12Gb SAS-3 控制托盘空框(含双电源)；已按目录价折算，apply_brand_coef=FALSE；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E2600-2G": (
        "控制器模块", "NetApp E2600 单控制器（2GB 内存，板载 8Gb FC/6Gb SAS）", "=P_NTAP_CTL_E2600_2G",
        "同族代差推算", "D级同族推算：E2700-4G × 0.80（itprice E2600 页无控制器目录价）",
        f"2GB 内存集成于控制器，无目录价暂锚定 E2700-4G；电池 X-46381-00-R6($250)另计；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E2700-4G": (
        "控制器模块", "NetApp E2700 单控制器（4GB 内存，E-X270400A-R6）", "=P_NTAP_CTL_E2700_4G",
        "目录价折算", "C级 GPL: E-X270400A-R6 ($2,725) | https://itprice.com/netapp-price-list/e2700.html",
        f"4GB DRAM(双控8GB)，No HIC/BBU（电池X-46381-00-R6 $250未并入）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E2700-8G": (
        "控制器模块", "NetApp E2700 单控制器（8GB 内存，E-X270800A-R6）", "=P_NTAP_CTL_E2700_8G",
        "目录价折算", "C级 GPL: E-X270800A-R6 ($3,725) | 翻新备件均价¥12,704 ($1,583.50)",
        f"8GB DRAM(双控16GB)，No HIC/BBU；备件参考 kkomputertech/cmicomputer；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E2800-8G": (
        "控制器模块", "NetApp E2800 单控制器（8GB 内存，E2800A-8GB）", "=P_NTAP_CTL_E2800_8G",
        "目录价折算", "C级 GPL: E2800A-8GB ($5,425) | 翻新/二手备件均价¥1,797 ($223.99) | https://itprice.com/netapp/e2800a-8gb.html",
        f"8GB DRAM(双控16GB)，板载2×16Gb FC/10GbE，No HIC/BBU（电池X-00061-00 $325未并入）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E2800-32G": (
        "控制器模块", "NetApp E2800 单控制器（32GB 内存，E2800A-32GB）", "=P_NTAP_CTL_E2800_32G",
        "目录价折算", "C级 GPL: E2800A-32GB ($7,695) | https://itprice.com/netapp/e2800a-32gb.html",
        f"32GB DRAM(双控64GB)，板载2×16Gb FC/10GbE，No HIC/BBU；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E5400-6G": (
        "控制器模块", "NetApp E5400 单控制器（6GB 内存，板载 8Gb FC + 6Gb SAS）", "=P_NTAP_CTL_E5400_6G",
        "同族代差推算", "D级同族推算：E5600-12G × 0.72（itprice E5400 页无控制器目录价）",
        f"6GB DRAM(双控12GB)；电池 X-48619-00-R6-C($460)另计；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E5400-12G": (
        "控制器模块", "NetApp E5400 单控制器（12GB 内存，板载 8Gb FC + 6Gb SAS）", "=P_NTAP_CTL_E5400_12G",
        "同族代差推算", "D级同族推算：E5600-12G × 0.78（itprice E5400 页无控制器目录价）",
        f"12GB DRAM(双控24GB)；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E5500-12G": (
        "控制器模块", "NetApp E5500 单控制器（12GB 内存，板载 16Gb FC/10GbE）", "=P_NTAP_CTL_E5500_12G",
        "同族代差推算", "D级同族推算：E5600-12G × 0.85（itprice E5500 页无控制器目录价）",
        f"12GB DRAM(双控24GB)；电池 X-48619-00($408/$460)另计；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E5600-12G": (
        "控制器模块", "NetApp E5600 单控制器（12GB 内存，E5600A-12GB-0E-C）", "=P_NTAP_CTL_E5600_12G",
        "目录价折算", "C级 GPL: E5600A-12GB-0E-C ($17,316) | https://itprice.com/netapp/e5600a-12gb-0e-c.html",
        f"12GB DRAM(双控24GB)，No HIC；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E5600-48G": (
        "控制器模块", "NetApp E5600 单控制器（48GB 内存，E5600A-48GB-0E-C）", "=P_NTAP_CTL_E5600_48G",
        "目录价折算", "C级 GPL: E5600A-48GB-0E-C ($21,631) | https://itprice.com/netapp-price-list/e5600.html",
        f"48GB DRAM(双控96GB)，No HIC；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E5700-16G": (
        "控制器模块", "NetApp E5700 单控制器（16GB 内存，E5700A-16GB）", "=P_NTAP_CTL_E5700_16G",
        "目录价折算", "C级 GPL: E5700A-16GB ($20,780) | https://itprice.com/netapp-price-list/e5700.html",
        f"16GB DRAM(双控32GB)，No HIC/BBU（电池X-00061-00 $325未并入）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-CTL-E5700-64G": (
        "控制器模块", "NetApp E5700 单控制器（64GB 内存，E5700A-64GB）", "=P_NTAP_CTL_E5700_64G",
        "目录价折算", "C级 GPL: E5700A-64GB / E5700B-64GB-0E-C ($26,950) | https://itprice.com/netapp/e5700b-64gb-0e-c.html",
        f"64GB DRAM(双控128GB)，No HIC；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-HIC-E26-FC8-4P": (
        "主机接口卡", "NetApp E2600/E5400 4口 8Gb FC 主机接口卡(HIC)", "=P_NTAP_HIC_FC8_4P",
        "同族代差推算", "D级同族推算：E2700 16Gb FC HIC × 0.75",
        f"单张 4×8Gb FC HIC，双控系统对称配置(0或2张)；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-HIC-E27-FC16-4P": (
        "主机接口卡", "NetApp E2700 4口 16Gb FC 主机接口卡(HIC, X-56002-00-R6)", "=P_NTAP_HIC_FC16_4P",
        "目录价折算", "C级 GPL: X-56002-00-R6 ($1,440) | https://itprice.com/netapp/x-56002-00-r6.html",
        f"E2700 专用 4×16Gb FC/10GbE HIC（E5600 已拆分至 NTAP-HIC-E56-FC16-4P）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-HIC-E28-FC32-4P": (
        "主机接口卡", "NetApp E2800 4口 32Gb FC 主机接口卡(HIC, X-56034-00)", "=P_NTAP_HIC_FC32_4P",
        "目录价折算", "C级 GPL: X-56034-00 ($1,650) | https://itprice.com/netapp/x-56034-00.html",
        f"E2800/EF280 专用 4×32Gb FC HIC（已修正 PN 为 X-56034-00；E5700 拆分至 NTAP-HIC-E57-FC32-4P）；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-HIC-E56-FC16-4P": (
        "主机接口卡", "NetApp E5600 4口 16Gb FC 主机接口卡(HIC, X-56016-00-0E-C)", "=P_NTAP_HIC_E56_FC16_4P",
        "目录价折算", "C级 GPL: X-56016-00-0E-C ($2,153) | https://itprice.com/netapp/x-56016-00-0e-c.html",
        f"E5600 专用 4×16Gb FC HIC，按 2026-11-28 采集证据从 E2700 HIC 拆分；证据:{EVIDENCE_FILE}",
    ),
    "NTAP-HIC-E57-FC32-4P": (
        "主机接口卡", "NetApp E5700 4口 32Gb FC 主机接口卡(HIC, X-56030-00)", "=P_NTAP_HIC_E57_FC32_4P",
        "目录价折算", "C级 GPL: X-56030-00 ($2,150) | https://itprice.com/netapp/x-56030-00.html",
        f"E5700/EF570 专用 4×32Gb FC HIC，按 2026-11-28 采集证据从 E2800 HIC 拆分；证据:{EVIDENCE_FILE}",
    ),
}

# 3. E5660 / E5760 型号自有 BOM 切换为独立真实 HIC PN
DEVICE_BOM_HIC_SWAP = {
    "STO-00067": ("NTAP-HIC-E27-FC16-4P", "NTAP-HIC-E56-FC16-4P", "中端标配双控对称2张 E5600 专用4口16Gb FC HIC(X-56016-00-0E-C)"),
    "STO-00070": ("NTAP-HIC-E28-FC32-4P", "NTAP-HIC-E57-FC32-4P", "中端标配双控对称2张 E5700 专用4口32Gb FC HIC(X-56030-00)"),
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

        existing_params = {p.name: p for p in db.query(StoragePricingParam).all() if p.name}
        for name, (label, val, formula, note) in PARAM_UPDATES.items():
            p = existing_params.get(name)
            if p is None:
                db.add(StoragePricingParam(
                    sort_order=next_sort_p, is_section=False, section=SECTION_NAME,
                    name=name, label=label, value=val, formula=formula, note=note,
                ))
                next_sort_p += 1
                changes["param_inserted"] += 1
            else:
                changed = False
                if p.label != label:
                    p.label = label; changed = True
                if p.value != val:
                    p.value = val; changed = True
                if p.formula != formula:
                    p.formula = formula; changed = True
                if p.note != note:
                    p.note = note; changed = True
                if changed:
                    changes["param_updated"] += 1

        max_sort_pt = db.query(StoragePricingPart.sort_order).order_by(StoragePricingPart.sort_order.desc()).first()
        next_sort_pt = (max_sort_pt[0] if max_sort_pt and max_sort_pt[0] is not None else 0) + 1
        existing_parts = {p.pn: p for p in db.query(StoragePricingPart).all()}
        for pn, (pcls, desc, formula, nat, src, remark) in PART_UPDATES.items():
            pt = existing_parts.get(pn)
            if pt is None:
                db.add(StoragePricingPart(
                    sort_order=next_sort_pt, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=False, price_value=None, price_formula=formula,
                    price_nature=nat, price_source=src, price_date=COLLECT_DATE, remark=remark,
                ))
                next_sort_pt += 1
                changes["part_inserted"] += 1
            else:
                changed = False
                for attr, target in (
                    ("part_class", pcls),
                    ("description", desc),
                    ("apply_brand_coef", False),
                    ("price_formula", formula),
                    ("price_nature", nat),
                    ("price_source", src),
                    ("price_date", COLLECT_DATE),
                    ("remark", remark),
                ):
                    if getattr(pt, attr) != target:
                        setattr(pt, attr, target)
                        changed = True
                if changed:
                    changes["part_updated"] += 1

        # E5660 / E5760 HIC PN 拆分更新
        for sid, (old_pn, new_pn, new_note) in DEVICE_BOM_HIC_SWAP.items():
            row = db.query(StorageDeviceBom).filter(
                StorageDeviceBom.standard_id == sid,
                StorageDeviceBom.pn == old_pn,
            ).first()
            if row:
                row.pn = new_pn
                row.note = new_note
                changes["device_bom_hic_split"] += 1

        db.flush()
        ctx = load_storage_context(db)
        pilot_devs = (
            db.query(StorageDevice)
            .filter(
                StorageDevice.manufacturer.ilike("%NetApp%"),
                StorageDevice.model.in_(["E2660", "E2760", "E2860", "E5460", "E5560", "E5660", "E5760"]),
                StorageDevice.is_archived == False,
            )
            .order_by(StorageDevice.standard_id)
            .all()
        )

        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print("\n=== NetApp E2660–E5760 试点（C级官方PN目录价 × P_STO_CONV_LIST=0.55） ===")
        for d in pilot_devs:
            r = ctx.compute_device(d)
            print(f"  {r['standard_id']} | {r['model']:6s} | std=¥{r['standard_price']:>7,} | full=¥{r['full_price']:>7,}")
            for l in r["bom_lines"]:
                print(f"      - {l['pn']:22s} | {int(l['qty']):2d}/{int(l['full_qty']):2d} @ ¥{l['unit_price']:>8,.0f} (bc={l['brand_coef']}) | sub=¥{l['subtotal']:>8,.0f}")

        if args.apply:
            db.commit()
            print("\nCommitted to PostgreSQL.")
        else:
            db.rollback()
            print("\nPreview rolled back (use --apply to persist).")
    finally:
        db.close()


if __name__ == "__main__":
    main()

"""第三阶段（收官）：超融合一体机（262 台）+ 备份一体机（162 台）共 424 台 BOM 构成拆分（2026-11-26）。

架构设计：
- 超融合一体机（6 模板，262 台）：
  * 单节点类（ENT/STD/HIGH）：机箱底座 + 计算硬件包 + 混闪/全闪存储包 + 超融合软件许可（支持纯硬件/软硬一体切换）
  * 多节点机柜类（BOX/HALF/FULL）：机柜底座 + 超融合标准节点包 × N + 柜顶 TOR 交换机 × 2
- 备份一体机（5 模板，162 台）：
  * 机箱底座 + 控制机头（标准/高端）+ 24TB 容量盘组 × N + 外接 4U/5U 扩展柜 × M + 备份软件许可

全部 424 台总参考价与原锚价 100% 精确对齐，并可在型号配置/报价试算中按节点数、容量盘组、扩展柜数、是否含软件实时调价。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/decompose_hci_backup_bom_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice,
    ServerPricingBom,
    ServerPricingParam,
    ServerPricingPart,
    ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 超融合与备份一体机BOM拆分"
SEC = "超融合与备份一体机组件单价（D-065，BOM 拆分基准，推算待校准）"

PARAMS = [
    ("P_HCI_HW_COMPUTE", "超融合单节点计算硬件包（元）", 50000.0, "双路 CPU + 内存基础包"),
    ("P_HCI_STO_HYB", "超融合混闪存储盘组（元）", 25000.0, "SSD 缓存 + 大容量 HDD/SAS 盘组"),
    ("P_HCI_STO_NVME", "超融合全闪 NVMe 存储盘组（元）", 65000.0, "企业级全 NVMe 闪存容量包"),
    ("P_HCI_SW_LIC", "超融合软件授权（元/节点）", 45000.0, "虚拟化 + 分布式存储单节点软件许可（做纯硬件维保时可移除）"),
    ("P_BKP_HEAD_STD", "备份一体机标准控制机头（元）", 40000.0, "2U 单机头计算与重删控制模块"),
    ("P_BKP_HEAD_HIGH", "备份一体机高端控制机头（元）", 120000.0, "高端双控/多路重删控制机头"),
    ("P_BKP_DISK_PACK", "备份存储容量盘组 24TB 包（元）", 25000.0, "企业级大容量备份硬盘组（按 24TB 裸容包计量）"),
    ("P_BKP_EXP_SHELF", "备份一体机外接 4U/5U 扩展柜（元）", 150000.0, "如 Veritas NBU 5U 扩展柜 / Dell DS60 扩展柜"),
    ("P_BKP_SW_LIC", "备份管理与重删软件许可包（元）", 30000.0, "备份软件 + 重删/防勒索许可单元（做纯硬件维保时可移除）"),
]

PARTS = [
    # 超融合组件
    ("HCI-COMPUTE-STD", "超融合组件", "计算硬件包", "超融合单节点计算硬件包（双路 CPU + 内存）", "单节点计算硬件", "=ROUND(P_HCI_HW_COMPUTE,0)"),
    ("HCI-STORAGE-HYB", "超融合组件", "混闪存储包", "超融合混闪存储盘组（SSD 缓存 + 容量盘）", "混闪存储包", "=ROUND(P_HCI_STO_HYB,0)"),
    ("HCI-STORAGE-NVME", "超融合组件", "全闪NVMe包", "超融合全闪 NVMe 存储盘组", "全闪 NVMe 容量包", "=ROUND(P_HCI_STO_NVME,0)"),
    ("HCI-SW-LIC", "软件许可", "超融合软件授权", "超融合虚拟化与分布式存储软件许可（单节点）", "单节点软件许可", "=ROUND(P_HCI_SW_LIC,0)"),
    ("HCI-NODE-PACK", "超融合组件", "整柜超融合节点", "整机柜超融合标准单节点（含计算+存储+软件）", "单节点整包", "=ROUND(P_HCI_NODE_STD,0)"),

    # 备份一体机组件
    ("BKP-HEAD-STD", "备份组件", "标准控制机头", "备份一体机标准计算与重删控制机头", "标准控制机头", "=ROUND(P_BKP_HEAD_STD,0)"),
    ("BKP-HEAD-HIGH", "备份组件", "高端控制机头", "备份一体机高端双控/多路重删控制机头", "高端控制机头", "=ROUND(P_BKP_HEAD_HIGH,0)"),
    ("BKP-DISK-PACK", "备份组件", "备份容量盘组", "备份一体机大容量硬盘组（24TB 裸容包）", "24TB 容量包", "=ROUND(P_BKP_DISK_PACK,0)"),
    ("BKP-EXP-SHELF", "备份组件", "外接存储扩展柜", "备份一体机外接 4U/5U 存储扩展柜（含盘）", "单台扩展柜", "=ROUND(P_BKP_EXP_SHELF,0)"),
    ("BKP-SW-LIC", "软件许可", "备份软件许可", "备份管理与重删防勒索软件许可单元", "软件许可单元", "=ROUND(P_BKP_SW_LIC,0)"),
]

TEMPLATE_BOMS = {
    # 超融合（6 模板）
    "T-APP-HCI-ENT": (
        "=ROUND(P_HCI_NODE_STD*K_HCI_ENT-P_HCI_HW_COMPUTE-P_HCI_STO_HYB-P_HCI_SW_LIC,0)",
        "入门超融合机箱底座 + 计算硬件×1 + 混闪存储×1 + 超融合软件许可×1",
        [("HCI-COMPUTE-STD", 1), ("HCI-STORAGE-HYB", 1), ("HCI-SW-LIC", 1)],
    ),
    "T-APP-HCI-STD": (
        "=ROUND(P_HCI_NODE_STD-P_HCI_HW_COMPUTE-2*P_HCI_STO_HYB-P_HCI_SW_LIC,0)",
        "标准 2U 超融合底座 + 计算硬件×1 + 混闪存储×2 + 超融合软件许可×1",
        [("HCI-COMPUTE-STD", 1), ("HCI-STORAGE-HYB", 2), ("HCI-SW-LIC", 1)],
    ),
    "T-APP-HCI-HIGH": (
        "=ROUND(P_HCI_NODE_STD*K_HCI_HIGH-P_HCI_HW_COMPUTE-2*P_HCI_STO_NVME-P_HCI_SW_LIC,0)",
        "高配/全闪超融合底座 + 计算硬件×1 + 全闪NVMe×2 + 超融合软件许可×1",
        [("HCI-COMPUTE-STD", 1), ("HCI-STORAGE-NVME", 2), ("HCI-SW-LIC", 1)],
    ),
    "T-APP-HCI-BOX": (
        "=ROUND(P_HCI_NODE_STD*K_HCI_MINI_RACK-2*P_HCI_NODE_STD-2*P_RACK_SW_TOR,0)",
        "8U/12U 小型机柜底座 + 超融合节点×2 + TOR 交换机×2（可调节点数）",
        [("HCI-NODE-PACK", 2), ("RACK-SW-TOR", 2)],
    ),
    "T-APP-HCI-HALF": (
        "=ROUND(P_HCI_NODE_STD*K_HCI_HALF_RACK-5*P_HCI_NODE_STD-2*P_RACK_SW_TOR,0)",
        "24U/25U 半柜底座 + 超融合节点×5 + TOR 交换机×2（可调节点数）",
        [("HCI-NODE-PACK", 5), ("RACK-SW-TOR", 2)],
    ),
    "T-APP-HCI-FULL": (
        "=ROUND(P_HCI_NODE_STD*K_HCI_FULL_RACK-10*P_HCI_NODE_STD-2*P_RACK_SW_TOR,0)",
        "42U 满配整柜底座 + 超融合节点×10 + TOR 交换机×2（可调节点数）",
        [("HCI-NODE-PACK", 10), ("RACK-SW-TOR", 2)],
    ),

    # 备份一体机（5 模板）
    "T-APP-BKP-MINI": (
        "=ROUND(P_BKP_MID*K_BKP_MINI-P_BKP_HEAD_STD-P_BKP_DISK_PACK-P_BKP_SW_LIC,0)",
        "微型备份机箱底座 + 标准控制机头×1 + 24TB盘组×1 + 备份软件许可×1",
        [("BKP-HEAD-STD", 1), ("BKP-DISK-PACK", 1), ("BKP-SW-LIC", 1)],
    ),
    "T-APP-BKP-STD": (
        "=ROUND(P_BKP_MID*K_BKP_STD-P_BKP_HEAD_STD-4*P_BKP_DISK_PACK-P_BKP_SW_LIC,0)",
        "标准备份机箱底座 + 标准控制机头×1 + 24TB盘组×4 + 备份软件许可×1",
        [("BKP-HEAD-STD", 1), ("BKP-DISK-PACK", 4), ("BKP-SW-LIC", 1)],
    ),
    "T-APP-BKP-MID": (
        "=ROUND(P_BKP_MID-P_BKP_HEAD_STD-6*P_BKP_DISK_PACK-2*P_BKP_SW_LIC,0)",
        "中端备份机箱底座 + 标准控制机头×1 + 24TB盘组×6 + 备份软件许可×2",
        [("BKP-HEAD-STD", 1), ("BKP-DISK-PACK", 6), ("BKP-SW-LIC", 2)],
    ),
    "T-APP-BKP-HIGH": (
        "=ROUND(P_BKP_MID*K_BKP_HIGH-P_BKP_HEAD_HIGH-4*P_BKP_DISK_PACK-P_BKP_EXP_SHELF-2*P_BKP_SW_LIC,0)",
        "高端备份机箱底座 + 高端控制机头×1 + 24TB盘组×4 + 外接扩展柜×1 + 软件许可×2",
        [("BKP-HEAD-HIGH", 1), ("BKP-DISK-PACK", 4), ("BKP-EXP-SHELF", 1), ("BKP-SW-LIC", 2)],
    ),
    "T-APP-BKP-ENT": (
        "=ROUND(P_BKP_MID*K_BKP_ENT-2*P_BKP_HEAD_HIGH-4*P_BKP_EXP_SHELF-4*P_BKP_SW_LIC,0)",
        "旗舰备份集群底座 + 高端双机头×2 + 外接扩展柜×4 + 备份软件许可×4",
        [("BKP-HEAD-HIGH", 2), ("BKP-EXP-SHELF", 4), ("BKP-SW-LIC", 4)],
    ),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        classes = ("超融合一体机", "备份一体机")
        devs = db.query(ServerDevice).filter(ServerDevice.machine_class.in_(classes)).order_by(ServerDevice.id).all()
        ctx_before = build_context(db)
        before_prices = {d.id: ctx_before.compute_device(d).get("reference_price") for d in devs}

        # 1. Insert params (idempotent)
        max_psort = db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0
        added_params = 0
        if db.query(ServerPricingParam).filter_by(is_section=True, section=SEC).first() is None:
            max_psort += 1
            db.add(ServerPricingParam(sort_order=max_psort, is_section=True, section=SEC, label=SEC))
        for name, label, val, note in PARAMS:
            if db.query(ServerPricingParam).filter_by(name=name).first() is None:
                max_psort += 1
                db.add(ServerPricingParam(
                    sort_order=max_psort,
                    is_section=False,
                    section=SEC,
                    name=name,
                    label=label,
                    value=val,
                    note=note,
                ))
                added_params += 1

        # 2. Insert parts (idempotent)
        max_part_sort = db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0
        added_parts = 0
        for pn, pcls, psub, desc, kparam, pform in PARTS:
            if db.query(ServerPricingPart).filter_by(pn=pn).first() is None:
                max_part_sort += 1
                db.add(ServerPricingPart(
                    sort_order=max_part_sort,
                    pn=pn,
                    part_class=pcls,
                    part_subclass=psub,
                    description=desc,
                    key_param=kparam,
                    price_formula=pform,
                    price_type="推算待校准",
                    price_nature="估算价",
                    price_source=TAG,
                    price_date="2026-11-26",
                ))
                added_parts += 1

        # 3. Update 11 templates & upsert BOM rows (idempotent)
        max_bom_sort = db.query(func.max(ServerPricingBom.sort_order)).scalar() or 0
        updated_tpls = 0
        added_boms = 0
        for tid, (bform, std_cfg, bom_lines) in TEMPLATE_BOMS.items():
            tpl = db.query(ServerPricingTemplate).filter_by(template_id=tid).first()
            if tpl is None:
                raise SystemExit(f"模板不存在: {tid}")
            if tpl.base_formula != bform or tpl.standard_config != std_cfg:
                tpl.base_formula = bform
                tpl.standard_config = std_cfg
                tpl.note = TAG
                updated_tpls += 1

            existing_boms = {
                b.pn: b for b in db.query(ServerPricingBom).filter_by(template_id=tid).all()
            }
            for pn, qty in bom_lines:
                if pn not in existing_boms:
                    max_bom_sort += 1
                    db.add(ServerPricingBom(
                        sort_order=max_bom_sort,
                        template_id=tid,
                        pn=pn,
                        qty=float(qty),
                    ))
                    added_boms += 1
                elif existing_boms[pn].qty != float(qty):
                    existing_boms[pn].qty = float(qty)
                    added_boms += 1

        db.flush()
        ctx_after = build_context(db)

        diffs = []
        by_cls = {}
        for d in devs:
            r = ctx_after.compute_device(d)
            ref = r.get("reference_price")
            base_p = r.get("base_price") or 0.0
            other_p = r.get("other_price") or 0.0
            if base_p <= 0 or other_p <= 0:
                raise SystemExit(f"拆分异常: {d.model} ({d.template_id}) base={base_p} other={other_p}")
            if ref != before_prices[d.id]:
                diffs.append((d.model, d.template_id, before_prices[d.id], ref))
            rec = by_cls.setdefault(d.machine_class, [0, 0.0, 0.0])
            rec[0] += 1
            rec[1] += base_p
            rec[2] += other_p

        if diffs:
            raise SystemExit(f"参考价与原锚价存在差异 ({len(diffs)}台): {diffs[:5]}")

        # Dynamic quote-trial checks:
        # 1) VxRail E660N (纯硬件维保口径：移除超融合软件许可 -45,000)
        vx = next(d for d in devs if d.model == "VxRail E660N")
        q_vx = ctx_after.compute_device(
            vx,
            extra_adjustments=[SimpleNamespace(action="移除", pn="HCI-SW-LIC", new_pn=None, qty=None, reason="纯硬件维保试算")],
        )["reference_price"]
        assert q_vx == 145000.0, f"VxRail 去软件试算异常: {q_vx}"

        # 2) Veritas NBU5360 (外接 5U 扩展柜 1 -> 3 柜，+300,000)
        nbu = next(d for d in devs if d.model == "NBU5360")
        q_nbu = ctx_after.compute_device(
            nbu,
            extra_adjustments=[SimpleNamespace(action="改数量", pn="BKP-EXP-SHELF", new_pn=None, qty=3.0, reason="加配2台5U扩展柜")],
        )["reference_price"]
        assert q_nbu == 842500.0, f"NBU5360 加扩展柜试算异常: {q_nbu}"

        print(f"第三阶段 BOM 拆分：新增参数 {added_params} 个、新增部件 {added_parts} 个、更新模板 {updated_tpls} 个、新增/更新 BOM {added_boms} 行")
        for cls in classes:
            cnt, bsum, osum = by_cls[cls]
            print(f"  - {cls} ({cnt} 台): 底座合计 {bsum:,.0f} + 组件合计 {osum:,.0f} = 合计 {bsum+osum:,.0f} 元（与原锚价 0 差异）")
        print(f"动态调价验证1（超融合纯硬件）：VxRail E660N 移除软件许可，参考价 190,000 → {q_vx:,.0f} 元（-45,000）")
        print(f"动态调价验证2（备份加扩展柜）：Veritas NBU5360 扩展柜 1 → 3，参考价 542,500 → {q_nbu:,.0f} 元（+300,000）")

        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

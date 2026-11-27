"""建立超融合一体机（262）与备份一体机（162）专属定价模型（2026-11-26）。

共 424 台全部接入公式联动计价体系：
- 推算规则新增 2 个参数分组（共 11 个命名参数）
- 标准配置模板新增 11 个专属模板（T-APP-HCI-* 6 个 / T-APP-BKP-* 5 个，socket=0S，证据口径「推算待校准」）
- 424 台设备自动归属对应模板，全部可联动重算且品牌系数固定为 1.0

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/build_hci_backup_models_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice,
    ServerPricingParam,
    ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 超融合与备份一体机专属建模"

HCI_SECTION = "超融合一体机定价（D-065，软硬一体基准，推算待校准）"
BKP_SECTION = "备份一体机定价（D-065，软硬一体基准，推算待校准）"

# (section, name, label, value, formula, note)
PARAMS = [
    # --- 超融合一体机（6 档） ---
    (HCI_SECTION, "P_HCI_NODE_STD", "超融合标准节点基准（元）", 190000.0, None, "2U 主流双路软硬一体单节点中位数锚点（深信服/华为/新华三/联想/浪潮等）"),
    (HCI_SECTION, "K_HCI_ENT", "超融合入门/边缘节点系数", 0.78, None, "1U/2U 入门或边缘分支节点（约 14.8 万）"),
    (HCI_SECTION, "K_HCI_HIGH", "超融合高配/全闪/多节点系数", 1.45, None, "全闪存、高配或 2U4N 多节点超融合（约 27.6 万）"),
    (HCI_SECTION, "K_HCI_MINI_RACK", "超融合小型机柜/盒式一体机系数", 3.0, None, "8U/12U 小型机柜或盒式集群（如 FusionCube 1000 8U，约 57 万）"),
    (HCI_SECTION, "K_HCI_HALF_RACK", "超融合半柜/中机柜系数", 6.5, None, "24U/25U 半柜或起步级整机柜超融合（约 123.5 万）"),
    (HCI_SECTION, "K_HCI_FULL_RACK", "超融合 42U 满配整机柜系数", 11.5, None, "42U 满配整机柜超融合集群（如 SXM4400/FusionCube 42U/XData，约 218.5 万）"),

    # --- 备份一体机（5 档） ---
    (BKP_SECTION, "P_BKP_MID", "备份一体机中端基准（元）", 350000.0, None, "2U/4U 主流中端软硬一体备份机中位数锚点（爱数/Veritas/Dell EMC/鼎甲/华为等）"),
    (BKP_SECTION, "K_BKP_MINI", "备份一体机微型/分支档系数", 0.35, None, "分支/小容量备份一体机（约 12.3 万）"),
    (BKP_SECTION, "K_BKP_STD", "备份一体机标准档系数", 0.65, None, "中小容量标准备份一体机（约 22.8 万）"),
    (BKP_SECTION, "K_BKP_HIGH", "备份一体机高端大容量系数", 1.55, None, "大容量高端备份一体机（约 54.3 万）"),
    (BKP_SECTION, "K_BKP_ENT", "备份一体机旗舰/大型企业系数", 3.5, None, "旗舰级多机头/超大容量备份一体机（约 122.5 万）"),
]

# (template_id, form, base_formula, standard_config)
TEMPLATES = [
    # 超融合一体机
    ("T-APP-HCI-ENT", "超融合(入门节点)", "=ROUND(P_HCI_NODE_STD*K_HCI_ENT,0)", "入门/边缘 1U-2U 超融合单节点"),
    ("T-APP-HCI-STD", "超融合(标准节点)", "=ROUND(P_HCI_NODE_STD,0)", "标准 2U 主流双路超融合单节点"),
    ("T-APP-HCI-HIGH", "超融合(高配/全闪)", "=ROUND(P_HCI_NODE_STD*K_HCI_HIGH,0)", "高配/全闪/2U4N 多节点超融合"),
    ("T-APP-HCI-BOX", "超融合(小型机柜)", "=ROUND(P_HCI_NODE_STD*K_HCI_MINI_RACK,0)", "8U/12U 小型机柜或盒式超融合一体机"),
    ("T-APP-HCI-HALF", "超融合(半柜集群)", "=ROUND(P_HCI_NODE_STD*K_HCI_HALF_RACK,0)", "24U/25U 半柜或起步级整柜超融合"),
    ("T-APP-HCI-FULL", "超融合(42U整柜)", "=ROUND(P_HCI_NODE_STD*K_HCI_FULL_RACK,0)", "42U 满配整机柜超融合集群"),

    # 备份一体机
    ("T-APP-BKP-MINI", "备份一体机(微型)", "=ROUND(P_BKP_MID*K_BKP_MINI,0)", "分支/小容量备份一体机"),
    ("T-APP-BKP-STD", "备份一体机(标准)", "=ROUND(P_BKP_MID*K_BKP_STD,0)", "中小容量标准备份一体机"),
    ("T-APP-BKP-MID", "备份一体机(中端)", "=ROUND(P_BKP_MID,0)", "主流中端软硬一体备份一体机"),
    ("T-APP-BKP-HIGH", "备份一体机(高端)", "=ROUND(P_BKP_MID*K_BKP_HIGH,0)", "高端大容量备份一体机"),
    ("T-APP-BKP-ENT", "备份一体机(旗舰)", "=ROUND(P_BKP_MID*K_BKP_ENT,0)", "旗舰级大型企业备份一体机"),
]


def _assign_template(d: ServerDevice) -> str:
    m = (d.model or "").strip()
    u = m.upper()
    price = float(d.original_price) if d.original_price is not None else None
    cls = d.machine_class

    if cls == "超融合一体机":
        if "42U" in u or "FULL" in u or (price is not None and price >= 1_700_000):
            return "T-APP-HCI-FULL"
        if "24U" in u or "25U" in u or "STARTER" in u or (price is not None and price >= 900_000):
            return "T-APP-HCI-HALF"
        if "8U" in u or "12U" in u or (price is not None and price >= 450_000):
            return "T-APP-HCI-BOX"
        if price is None:
            return "T-APP-HCI-STD"
        if price < 165_000:
            return "T-APP-HCI-ENT"
        if price < 230_000:
            return "T-APP-HCI-STD"
        return "T-APP-HCI-HIGH"

    if cls == "备份一体机":
        if price is None:
            return "T-APP-BKP-MID"
        if price < 170_000:
            return "T-APP-BKP-MINI"
        if price < 290_000:
            return "T-APP-BKP-STD"
        if price < 440_000:
            return "T-APP-BKP-MID"
        if price < 850_000:
            return "T-APP-BKP-HIGH"
        return "T-APP-BKP-ENT"

    raise ValueError(f"不支持的类别: {cls} / {m}")


def _append(note: str | None, extra: str) -> str:
    if TAG in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        # 1. Insert params (idempotent)
        max_psort = db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0
        added_params = 0
        seen_sections = {
            r[0] for r in db.query(ServerPricingParam.section).filter(ServerPricingParam.is_section.is_(True)).all()
        }
        for section, name, label, val, formula, note in PARAMS:
            if section not in seen_sections:
                max_psort += 1
                db.add(ServerPricingParam(sort_order=max_psort, is_section=True, section=section, label=section))
                seen_sections.add(section)
            if db.query(ServerPricingParam).filter_by(name=name).first() is None:
                max_psort += 1
                db.add(ServerPricingParam(
                    sort_order=max_psort,
                    is_section=False,
                    section=section,
                    name=name,
                    label=label,
                    value=val,
                    formula=formula,
                    note=note,
                ))
                added_params += 1

        # 2. Insert templates (idempotent)
        max_tsort = db.query(func.max(ServerPricingTemplate.sort_order)).scalar() or 0
        added_tpls = 0
        for tid, form, base_formula, std_cfg in TEMPLATES:
            if db.query(ServerPricingTemplate).filter_by(template_id=tid).first() is None:
                max_tsort += 1
                db.add(ServerPricingTemplate(
                    sort_order=max_tsort,
                    template_id=tid,
                    form=form,
                    socket="0S",
                    base_generation="通用",
                    evidence="推算待校准",
                    unit="台",
                    standard_config=std_cfg,
                    base_formula=base_formula,
                    note=TAG,
                ))
                added_tpls += 1

        # 3. Assign templates to all HCI & Backup appliances
        target_classes = ("超融合一体机", "备份一体机")
        devs = db.query(ServerDevice).filter(ServerDevice.machine_class.in_(target_classes)).order_by(ServerDevice.id).all()
        updated_devs = 0
        tpl_counts = Counter()
        for d in devs:
            tid = _assign_template(d)
            tpl_counts[tid] += 1
            if d.template_id != tid or TAG not in (d.correction_note or ""):
                d.template_id = tid
                d.correction_note = _append(d.correction_note, f"{TAG}：归属专属模板 {tid}")
                updated_devs += 1

        db.flush()
        ctx = build_context(db)

        summary = {}
        deviations = {}
        for d in devs:
            res = ctx.compute_device(d)
            ref = res.get("reference_price")
            if ref is None or ref <= 0:
                raise SystemExit(f"设备 id={d.id} ({d.model}) 模板 {d.template_id} 算不出参考价: {res.get('price_basis')} / {res.get('warnings')}")
            if res.get("brand_coefficient") != 1.0:
                raise SystemExit(f"设备 id={d.id} ({d.model}) 品牌系数不是 1.0: {res.get('brand_coefficient')}")
            rec = summary.setdefault(d.machine_class, [0, 0.0, []])
            rec[0] += 1
            rec[1] += ref
            if len(rec[2]) < 4:
                rec[2].append(f"{d.model}={ref:,.0f}")
            if d.original_price and d.original_price > 0:
                deviations.setdefault(d.machine_class, []).append(ref / float(d.original_price))

        print(f"超融合与备份一体机建模：新增参数 {added_params} 个、新增模板 {added_tpls} 个、更新设备 {updated_devs} 台（总计 {len(devs)} 台全已自动计价）：")
        for cls in target_classes:
            cnt, total, ex = summary.get(cls, [0, 0.0, []])
            ratios = sorted(deviations.get(cls, []))
            med = ratios[len(ratios) // 2] if ratios else 0.0
            in_band = sum(1 for r in ratios if 0.5 <= r <= 2.0)
            print(f"  - {cls}: {cnt} 台 | 合计 {total:,.0f} 元 | 中位比值 {med:.2f} | 0.5~2.0x 占比 {in_band}/{len(ratios)} ({in_band/len(ratios)*100:.1f}%)")
        print("模板分布：")
        for tid, _, _, _ in TEMPLATES:
            print(f"  - {tid}: {tpl_counts[tid]} 台")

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

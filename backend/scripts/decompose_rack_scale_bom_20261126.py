"""整机柜（19 台）BOM 构成拆分（2026-11-26）。

将原 9 个单一锚价公式模板（T-RACK-*）升级为「机柜壳体底座 + 结构化 BOM 组件」：
- 推算规则新增整机柜组件单价参数（16 个，含美元汇率/税率联动参数）
- 部件库新增 16 个整机柜标准组件（供电散热 / 整机柜节点 / 互联交换）
- 9 个 T-RACK-* 模板写入真实底座公式与标准配置 BOM（共 29 行 BOM），总参考价与原锚价 100% 对齐
- 报价试算与型号配置调整支持按节点数、液冷套件、GPU Box、交换机数量实时重算

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/decompose_rack_scale_bom_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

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

TAG = "2026-11-26 整机柜BOM构成拆分"
SEC = "整机柜组件单价（D-065，BOM 拆分基准，推算待校准）"

# (name, label, value, note)
PARAMS = [
    ("P_RACK_INFRA_AIR", "通用风冷机柜供电散热模块（元）", 80000.0, "集中电源框 PowerShelf + 风扇墙 + RMC 管理"),
    ("P_RACK_LIQ_KIT", "通用整机柜冷板液冷套件（元）", 200000.0, "Manifold 分液器 + 盲插快接头 + 液冷管路"),
    ("P_RACK_LIQ_AI", "高功率 AI 液冷供电系统（元）", 600000.0, "50~150kW 高密供电框 + 全液冷盲插基础设施"),
    ("P_RACK_NODE_E", "通用整机柜入门双路计算节点（元）", 25000.0, "适配天蝎 SR4200 / SR4.5 等入门整机柜"),
    ("P_RACK_NODE_M", "开放计算中端双路计算节点（元）", 50000.0, "适配浪潮 ORS3000S / ORS3000S G2"),
    ("P_RACK_NODE_H", "高端/液冷高密双路计算节点（元）", 95000.0, "适配 ORS6000S / S30000 / FusionPoD 600·720"),
    ("P_RACK_AI_HEAD", "AI 整机柜双路头节点不含卡（元）", 75000.0, "适配浪潮 SR-AI 头节点 / FusionPoD for AI"),
    ("P_RACK_GPUBOX", "PCIe GPU 加速扩展框 16卡位不含卡（元）", 200000.0, "适配浪潮 SR-AI GPU Box（SN3410G4 级）"),
    ("P_RACK_ASCEND_NODE", "昇腾 AI 整机柜单节点含8NPU（元）", 1000000.0, "适配 Atlas 900 PoD / A2 PoD / OceanAI 900A2 / CloudMatrix"),
    ("P_RACK_SW_TOR", "机柜内 TOR 高速以太网交换机（元）", 40000.0, "25G/100G 柜顶交换机（常规标配 2 台冗余）"),
    ("P_RACK_SW_AI", "AI 集群高速参数面交换机（元）", 250000.0, "200G/400G RoCE / IB 参数面交换机"),
    ("P_NVL_RACK_USD", "NVIDIA NVL72 液冷机柜壳体与供电（美元）", 210000.0, "42U 液冷柜体 + 120kW 母排供电 + 盲插液冷基础设施"),
    ("P_GB200_TRAY_USD", "NVIDIA GB200 计算托盘单价（美元）", 140000.0, "单托盘含 2×Grace CPU + 4×B200 GPU（18 托盘/柜）"),
    ("P_NVSW_TRAY_USD", "NVIDIA NVLink Switch 交换托盘（美元）", 30000.0, "第 5 代 NVSwitch 交换托盘（9 托盘/柜）"),
    ("P_IB_XDR_SW_USD", "NVIDIA Quantum IB 高速交换机（美元）", 31500.0, "SuperPOD 多柜胖树互联交换机（美元）"),
    ("P_SUPERPOD_INFRA_USD", "NVIDIA DGX SuperPOD 多柜集成底座（美元）", 1000000.0, "多机柜 CDU 液冷/布线/存储网络集成基础设施（美元）"),
]

# (pn, part_class, part_subclass, desc, key_param, price_formula, price_nature)
PARTS = [
    ("RACK-PWR-FAN", "供电散热", "集中供电风墙", "集中电源框（PowerShelf）+ 风扇墙 + RMC 管理模块", "42U 整机柜风冷集中供电散热", "=ROUND(P_RACK_INFRA_AIR,0)", "估算价"),
    ("RACK-LIQ-KIT", "供电散热", "冷板液冷套件", "整机柜冷板液冷套件（Manifold + 盲插快接头）", "通用整机柜液冷升级", "=ROUND(P_RACK_LIQ_KIT,0)", "估算价"),
    ("RACK-LIQ-AI", "供电散热", "AI高功率液冷", "高功率 AI 液冷供电系统（50~150kW 供电框 + 全液冷盲插）", "AI 整机柜/超节点液冷基础设施", "=ROUND(P_RACK_LIQ_AI,0)", "估算价"),
    ("RACK-NODE-E", "整机柜节点", "通用入门节点", "通用整机柜双路计算节点（入门档）", "天蝎/通用半宽双路节点", "=ROUND(P_RACK_NODE_E,0)", "估算价"),
    ("RACK-NODE-M", "整机柜节点", "开放中端节点", "开放计算双路计算节点（中端档）", "ODCC 标准双路计算节点", "=ROUND(P_RACK_NODE_M,0)", "估算价"),
    ("RACK-NODE-H", "整机柜节点", "高端高密节点", "高端/液冷高密双路计算节点", "高密/液冷双路计算节点", "=ROUND(P_RACK_NODE_H,0)", "估算价"),
    ("RACK-NODE-AI-HEAD", "整机柜节点", "AI头节点", "AI 整机柜双路头节点（不含加速卡）", "双路高配头节点", "=ROUND(P_RACK_AI_HEAD,0)", "估算价"),
    ("RACK-GPUBOX-16", "整机柜节点", "GPU扩展框", "PCIe GPU 加速扩展框（16 卡位，不含 GPU 卡）", "PCIe Fabric 16 卡 GPU Box", "=ROUND(P_RACK_GPUBOX,0)", "估算价"),
    ("RACK-NODE-ASCEND", "整机柜节点", "昇腾AI节点", "昇腾 AI 整机柜计算节点（含 8×昇腾 NPU 模组）", "鲲鹏 920 + 8×昇腾 NPU", "=ROUND(P_RACK_ASCEND_NODE,0)", "估算价"),
    ("RACK-TRAY-GB200", "整机柜节点", "NVIDIA计算托盘", "NVIDIA GB200 计算托盘（2×Grace CPU + 4×B200 GPU）", "1U 液冷计算托盘", "=ROUND(P_GB200_TRAY_USD*FX_USD*K_VAT,0)", "官网价"),
    ("RACK-TRAY-GB300", "整机柜节点", "NVIDIA计算托盘", "NVIDIA GB300 计算托盘（2×Grace CPU + 4×B300 GPU）", "1U Blackwell Ultra 托盘", "=ROUND(P_GB200_TRAY_USD*K_GB300_NVL72*FX_USD*K_VAT,0)", "官网价"),
    ("RACK-SW-TOR", "互联交换", "柜顶TOR交换机", "机柜内 TOR 高速以太网交换机（25G/100G）", "1U 柜顶交换机", "=ROUND(P_RACK_SW_TOR,0)", "估算价"),
    ("RACK-SW-AI-FAB", "互联交换", "AI参数面交换机", "AI 集群高速参数面交换机（200G/400G RoCE/IB）", "高速无损交换机", "=ROUND(P_RACK_SW_AI,0)", "估算价"),
    ("RACK-TRAY-NVSW", "互联交换", "NVLink交换托盘", "NVIDIA NVLink Switch 交换托盘（NVLink 5）", "1U NVSwitch 托盘", "=ROUND(P_NVSW_TRAY_USD*FX_USD*K_VAT,0)", "官网价"),
    ("RACK-TRAY-NVSW-U", "互联交换", "NVLink交换托盘", "NVIDIA NVLink Switch 托盘（GB300 800G 升级版）", "1U 800G NVSwitch 托盘", "=ROUND(P_NVSW_TRAY_USD*K_GB300_NVL72*FX_USD*K_VAT,0)", "官网价"),
    ("RACK-SW-IB-XDR", "互联交换", "InfiniBand交换机", "NVIDIA Quantum InfiniBand 高速集群交换机", "400G/800G IB 交换机", "=ROUND(P_IB_XDR_SW_USD*FX_USD*K_VAT,0)", "官网价"),
]

# template_id -> (base_formula, standard_config, [(pn, qty), ...])
TEMPLATE_BOMS = {
    "T-RACK-GEN-E": (
        "=20000",
        "42U 天蝎柜体底座 + 集中电源风墙×1 + 入门双路节点×16（可调节点数）",
        [("RACK-PWR-FAN", 1), ("RACK-NODE-E", 16)],
    ),
    "T-RACK-GEN-M": (
        "=40000",
        "42U ODCC 柜体底座 + 集中电源风墙×1 + 中端双路节点×16 + TOR交换机×2",
        [("RACK-PWR-FAN", 1), ("RACK-NODE-M", 16), ("RACK-SW-TOR", 2)],
    ),
    "T-RACK-GEN-H": (
        "=120000",
        "42U 高端液冷柜体底座 + 电源风墙×1 + 冷板液冷套件×1 + 高端节点×16 + TOR×2",
        [("RACK-PWR-FAN", 1), ("RACK-LIQ-KIT", 1), ("RACK-NODE-H", 16), ("RACK-SW-TOR", 2)],
    ),
    "T-RACK-AI-BASE": (
        "=120000",
        "42U AI 整机柜底座(不含卡) + AI液冷供电×1 + 头节点×4 + 16卡GPU Box×2 + TOR×2",
        [("RACK-LIQ-AI", 1), ("RACK-NODE-AI-HEAD", 4), ("RACK-GPUBOX-16", 2), ("RACK-SW-TOR", 2)],
    ),
    "T-RACK-ASCEND-POD": (
        "=400000",
        "47U 昇腾液冷柜体集成底座 + AI液冷供电×1 + 昇腾8卡节点×8 + 高速交换机×4",
        [("RACK-LIQ-AI", 1), ("RACK-NODE-ASCEND", 8), ("RACK-SW-AI-FAB", 4)],
    ),
    "T-RACK-ASCEND-CLU": (
        "=8400000",
        "16 柜超节点集群集成底座 + AI液冷供电×16 + 昇腾8卡节点×128 + 高速交换机×56",
        [("RACK-LIQ-AI", 16), ("RACK-NODE-ASCEND", 128), ("RACK-SW-AI-FAB", 56)],
    ),
    "T-RACK-NV-GB200": (
        "=ROUND(P_NVL_RACK_USD*FX_USD*K_VAT,0)",
        "42U 全液冷柜体与120kW母排底座 + GB200 计算托盘×18 + NVSwitch 托盘×9",
        [("RACK-TRAY-GB200", 18), ("RACK-TRAY-NVSW", 9)],
    ),
    "T-RACK-NV-GB300": (
        "=ROUND(P_NVL_RACK_USD*K_GB300_NVL72*FX_USD*K_VAT,0)",
        "42U MGX 全液冷柜体底座 + GB300 计算托盘×18 + 800G NVSwitch 托盘×9",
        [("RACK-TRAY-GB300", 18), ("RACK-TRAY-NVSW-U", 9)],
    ),
    "T-RACK-NV-SUPERPOD": (
        "=ROUND(P_SUPERPOD_INFRA_USD*FX_USD*K_VAT,0)",
        "多机柜 CDU/集群集成底座 + GB200 计算托盘×54(3柜起步) + NVSwitch×27 + Quantum IB×20",
        [("RACK-TRAY-GB200", 54), ("RACK-TRAY-NVSW", 27), ("RACK-SW-IB-XDR", 20)],
    ),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        racks = db.query(ServerDevice).filter(ServerDevice.machine_class == "整机柜").order_by(ServerDevice.id).all()
        ctx_before = build_context(db)
        before_prices = {d.id: ctx_before.compute_device(d).get("reference_price") for d in racks}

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
        for pn, pcls, psub, desc, kparam, pform, pnat in PARTS:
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
                    price_nature=pnat,
                    price_source=TAG,
                    price_date="2026-11-26",
                ))
                added_parts += 1

        # 3. Update 9 templates & upsert BOM rows (idempotent)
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

        print(f"整机柜 BOM 构成拆分：新增参数 {added_params} 个、新增部件 {added_parts} 个、更新模板 {updated_tpls} 个、新增/更新 BOM {added_boms} 行")
        print("19 台整机柜拆分校验（底座 + 机柜组件 = 整机参考价）：")
        diffs = []
        for d in racks:
            r = ctx_after.compute_device(d)
            ref = r.get("reference_price")
            base_p = r.get("base_price") or 0.0
            other_p = r.get("other_price") or 0.0
            if base_p <= 0 or other_p <= 0:
                raise SystemExit(f"拆分不完整: {d.model} base={base_p} other={other_p}")
            if ref != before_prices[d.id]:
                diffs.append((d.model, before_prices[d.id], ref))
            print(f"  - {d.model:26s} | {d.template_id:18s} | 底座 {base_p:>10,.0f} + 组件 {other_p:>11,.0f} = 参考价 {ref:>11,.0f} (原 {before_prices[d.id]:,.0f})")

        if diffs:
            raise SystemExit(f"参考价与原锚价存在差异: {diffs}")

        # Quick dynamic quote-trial check on SR4.5 (16 nodes -> 8 nodes)
        from types import SimpleNamespace
        sr45 = next(d for d in racks if d.model == "SR4.5")
        q_res = ctx_after.compute_device(
            sr45,
            extra_adjustments=[SimpleNamespace(action="改数量", pn="RACK-NODE-E", new_pn=None, qty=8.0, reason="试算")],
        )
        q_ref = q_res["reference_price"]
        assert q_ref == 300000.0, f"动态调价异常: {q_ref}"
        print(f"动态调价试算验证：SR4.5 节点数 16 → 8，参考价 {before_prices[sr45.id]:,.0f} → {q_ref:,.0f} 元（精准扣减 8×25,000 = 200,000 元）")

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

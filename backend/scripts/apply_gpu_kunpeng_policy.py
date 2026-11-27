"""整机价统一不含 GPU / 加速卡，鲲鹏 CPU 按核数分档（2026-11-17）。

1. GPU 口径：与设备库「AI服务器(不含GPU)」及 HGX 模板一致，整机价不含 GPU / NPU 加速卡，
   GPU 维保按 GPU 价格表另计。从 T-GPU-D5 / T-GPU-ICX / T-GPU8-D5 / T-NPU-KP / T-NPU8-KP /
   T-NPU-TRAIN 的标准配置中去掉 4090、Atlas 300I、昇腾 910。底座 B_GPU / B_GPU8 反推时已扣掉显卡，不变。
2. 鲲鹏 920：P_CPU_KP 改为 64 核单价 14,000（2026-11-06 大兴安岭医保局直购 TaiShan 200-2280
   2×64 核 / 4×32G / 4×960G 成交 62,100，扣除底座、内存、硬盘后每颗约 13,900）；
   48 核、32 核按核数折算，新增 32 核部件与「入门」档 CPU 对照。

用法（在 backend 目录）：
    venv/bin/python scripts/apply_gpu_kunpeng_policy.py          # 预览，不写库
    venv/bin/python scripts/apply_gpu_kunpeng_policy.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingBom, ServerPricingCpuMap, ServerPricingParam, ServerPricingPart,
    ServerPricingTemplate,
)
from fix_lenovo_server_devices import build_context  # noqa: E402

TODAY = "2026-11-17"
GPU_TEMPLATES = ["T-GPU-D5", "T-GPU-ICX", "T-GPU8-D5", "T-NPU-KP", "T-NPU8-KP", "T-NPU-TRAIN"]
GPU_NOTE = f"{TODAY} 整机价统一不含 GPU / 加速卡，按 GPU 价格表另计"
ACCEL_RE = re.compile(r"；\s*\d+×(?:RTX 4090|Atlas 300I|昇腾 910 模组)")

KP_DEAL = ("2026-11-06 大兴安岭医保局直购 TaiShan 200-2280（2×64 核 / 4×32G / 4×960G）成交 62,100，"
           "扣除底座 16,060、内存、硬盘后每颗约 13,900")
KP_PARTS = {
    "CPU-KP7260": dict(price_formula="=P_CPU_KP"),
    "CPU-KP5250": dict(price_formula="=ROUND(P_CPU_KP*48/64,0)"),
}
NEW_KP_PART = dict(pn="CPU-KP5230", part_class="CPU", part_subclass="鲲鹏", description="鲲鹏 920 5230 32核",
                   key_param="5230", price_formula="=ROUND(P_CPU_KP*32/64,0)", price_type="参数推算",
                   price_nature="推算", price_source="按 64 核成交反推价 × 核数折算", price_date=TODAY)
NEW_CPU_KEYS = [("1S", "KP", "入门", "CPU-KP5230", 1), ("2S", "KP", "入门", "CPU-KP5230", 2),
                ("4S", "KP", "入门", "CPU-KP5230", 4)]


def prices(db):
    ctx = build_context(db)
    out = {}
    for d in db.query(ServerDevice):
        res = ctx.compute_device(d)
        if res["reference_price"] is not None:
            out[d.id] = (d.template_id, d.generation, res["reference_price"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        before = prices(db)

        print("== GPU 口径 ==")
        accel_pns = {p.pn for p in db.query(ServerPricingPart).filter(
            (ServerPricingPart.part_class == "GPU") | (ServerPricingPart.exclusion_flag == "GPU"))}
        for tid in GPU_TEMPLATES:
            rows = db.query(ServerPricingBom).filter(
                ServerPricingBom.template_id == tid, ServerPricingBom.pn.in_(accel_pns)).all()
            for b in rows:
                print(f"{tid}：去掉 {b.pn} ×{b.qty}")
                db.delete(b)
            tpl = db.query(ServerPricingTemplate).filter_by(template_id=tid).first()
            cfg = ACCEL_RE.sub("", tpl.standard_config or "")
            if "不含 GPU" not in cfg:
                cfg = f"{cfg.rstrip('。')}；不含 GPU / 加速卡"
            tpl.standard_config = cfg
            if GPU_NOTE not in (tpl.note or ""):
                tpl.note = f"{tpl.note}；{GPU_NOTE}" if tpl.note else GPU_NOTE

        print("\n== 鲲鹏分档 ==")
        p = db.query(ServerPricingParam).filter_by(name="P_CPU_KP").first()
        if p.value != 14000:
            print(f"P_CPU_KP：{p.value:,.0f}（48 核口径）→ 14,000（64 核口径）")
            p.value = 14000
            p.label = "鲲鹏 920 64 核"
            p.note = f"单颗 64 核（7260）。{KP_DEAL}。48 / 32 核按核数折算；2026-11-17 前为 48 核 14,500（推算）"
        for pn, fields in KP_PARTS.items():
            part = db.query(ServerPricingPart).filter_by(pn=pn).first()
            for k, v in fields.items():
                setattr(part, k, v)
            part.price_nature, part.price_date = "推算", TODAY
            part.price_source = f"按 64 核成交反推价 × 核数折算（{KP_DEAL}）"
        if not db.query(ServerPricingPart).filter_by(pn=NEW_KP_PART["pn"]).first():
            sort = (db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0) + 1
            db.add(ServerPricingPart(sort_order=sort, **NEW_KP_PART))
            print(f"新增 {NEW_KP_PART['pn']}（{NEW_KP_PART['price_formula']}）")
        sort = (db.query(func.max(ServerPricingCpuMap.sort_order)).scalar() or 0) + 1
        for socket, gen, tier, pn, qty in NEW_CPU_KEYS:
            if db.query(ServerPricingCpuMap).filter_by(socket=socket, generation=gen, tier=tier).first():
                continue
            db.add(ServerPricingCpuMap(sort_order=sort, socket=socket, generation=gen, tier=tier, pn=pn, qty=qty))
            sort += 1
            print(f"CPU 对照 {socket}|{gen}|{tier} → {pn} ×{qty}")
        db.flush()

        ctx = build_context(db)
        for pn in ("CPU-KP7260", "CPU-KP5250", "CPU-KP5230"):
            print(f"  {pn} = {ctx.part_price(pn):,.0f}")

        after = prices(db)
        groups = defaultdict(list)
        for k, (tid, gen, old) in before.items():
            if k in after and old:
                ratio = after[k][2] / old
                if abs(ratio - 1) > 1e-9:
                    groups[tid if tid in GPU_TEMPLATES else f"鲲鹏 {tid}"].append(ratio)
        print("\n== 参考价变化 ==")
        for key, rs in sorted(groups.items()):
            print(f"  {key}：{len(rs)} 台，中位 ×{statistics.median(rs):.3f}（{min(rs):.3f} ~ {max(rs):.3f}）")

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

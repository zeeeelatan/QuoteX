"""HGX 八卡 GPU 服务器归模板 + 补缺失机型（2026-11-17）。

成交价样本暴露：XE9680 挂在四卡 GPU 模板且代际为 CL，NF5688G7 挂在 2U 双路模板且代际为 OLD。
复查同类机型，戴尔 XE、浪潮 NF5688、超聚变 G8600、新华三 R5500 G5~G7、联想 SR680a/685a/780a V3、
问天 WA7780/7785A G3 均为 HGX 八卡（SXM 模组）机型。

1. 新增模板 T-HGX8-D5 / T-HGX8-D4。与设备库原口径「AI服务器(不含GPU)」一致，标准配置不含 GPU 模组，
   GPU 模组按 GPU 价格表另计。底座沿用八卡机箱底座 B_GPU8。
2. 新增 CPU 对照 GPU8|ICX、GPU8|AMD9。
3. 逐台修正模板与代际；XE8640 为 HGX 四卡，保留四卡 GPU 模板，只修代际。
4. 新增浪潮 NF5280M7（中标公告出现，设备库缺失）。

用法（在 backend 目录）：
    venv/bin/python scripts/fix_gpu_server_devices.py          # 预览，不写库
    venv/bin/python scripts/fix_gpu_server_devices.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingBom, ServerPricingCpuMap, ServerPricingTemplate,
)
from fix_lenovo_server_devices import apply_fields, build_context, price_text  # noqa: E402

TODAY = "2026-11-17"
INSPUR = "浪潮/Inspur"

NEW_CPU_KEYS = [
    ("GPU8", "ICX", "标准", "CPU-4310", 2), ("GPU8", "ICX", "高配", "CPU-4310-H", 2),
    ("GPU8", "AMD9", "标准", "CPU-GPU-AMD9", 2), ("GPU8", "AMD9", "高配", "CPU-GPU-AMD9-H", 2),
]

NEW_TEMPLATES = [
    dict(template_id="T-HGX8-D5", form="HGX八卡", socket="GPU8", base_generation="SPR", evidence="参数推算",
         unit="整机", standard_config="2 颗 CPU；16×64GB DDR5；2×960GB SSD；4×3.84TB NVMe；不含 GPU 模组",
         base_formula="=ROUND(B_GPU8,0)",
         note="HGX 八卡 SXM 机型（XE9680、NF5688G7、SR680a V3 等）。GPU 模组按 GPU 价格表另计；底座沿用八卡机箱底座",
         bom=[("MEM-DDR5-64", 16), ("4XB7A72439", 2), ("4XB7A72441", 4)]),
    dict(template_id="T-HGX8-D4", form="HGX八卡", socket="GPU8", base_generation="ICX", evidence="参数推算",
         unit="整机", standard_config="2 颗 CPU；32×32GB DDR4；2×960GB SSD；4×3.84TB NVMe；不含 GPU 模组",
         base_formula="=ROUND(B_GPU8,0)",
         note="HGX A100/A800 代八卡机型（NF5688M6、R5500 G5）。GPU 模组按 GPU 价格表另计",
         bom=[("4X77A08633", 32), ("4XB7A72439", 2), ("4XB7A72441", 4)]),
]

HGX = "HGX 八卡 SXM 机型，归 T-HGX8 模板（不含 GPU 模组）"
DEVICE_FIXES: dict[int, tuple[str, dict]] = {
    1400: ("XE9680", dict(template_id="T-HGX8-D5", generation="SPR", _note=f"至强第四/五代，{HGX}")),
    1401: ("XE9780", dict(template_id="T-HGX8-D5", generation="XEON6", _note=f"至强 6，{HGX}")),
    1402: ("XE9785L", dict(template_id="T-HGX8-D5", generation="AMD9", _note=f"EPYC 9005，{HGX}")),
    1399: ("XE8640", dict(generation="SPR", _note="HGX 四卡 H100，至强第四代；保留四卡 GPU 模板")),
    1792: ("NF5688G7", dict(template_id="T-HGX8-D5", generation="SPR", _note=f"至强第四/五代，{HGX}")),
    1793: ("NF NF5688M6", dict(template_id="T-HGX8-D4", generation="ICX", _note=f"至强第三代，{HGX}")),
    2296: ("G8600E V7", dict(template_id="T-HGX8-D5", generation="SPR", _note=HGX)),
    2297: ("G8600 V7", dict(template_id="T-HGX8-D5", generation="SPR", _note=HGX)),
    1482: ("UniServer R5500 G5", dict(template_id="T-HGX8-D4", generation="ICX", _note=HGX)),
    1483: ("UniServer R5500 G6", dict(template_id="T-HGX8-D5", generation="SPR", _note=HGX)),
    1484: ("UniServer R5500 G7", dict(template_id="T-HGX8-D5", generation="XEON6", _note=HGX)),
    2390: ("ThinkSystem SR680a V3", dict(template_id="T-HGX8-D5", _note=HGX)),
    2391: ("ThinkSystem SR685a V3", dict(template_id="T-HGX8-D5", _note=HGX)),
    2392: ("ThinkSystem SR780a V3", dict(template_id="T-HGX8-D5", _note=HGX)),
    7582: ("问天 WA7780 G3", dict(template_id="T-HGX8-D5", _note=HGX)),
    7583: ("问天 WA7785A G3", dict(template_id="T-HGX8-D5", _note=HGX)),
}

NEW_DEVICES = [
    dict(manufacturer=INSPUR, series="NF", model="NF NF5280M7", alias="NF5280M7", scenario="云端",
         category_1="硬件", category_2="主机设备", category_3="X86服务器", machine_class="主流机架(1-2路)",
         template_id="T-2U2S-D5", tier="标准", generation="SPR", rack_units=2, device_grade="中",
         verify_status="官方型号", original_remark="X86服务器", machine_type="机架服务器",
         release_date="2023-01", date_basis="官网发布", third_party="是",
         third_party_note="支持第三方维保（配件与原厂规格兼容）", cpu_sockets=2, memory_slots=32, max_drives=24,
         cpu_tdp=350, source_url="https://www.inspur.com/lcjtww/2526894/2526897/2526911/3044963/index.html",
         official_definition="通用机架服务器",
         correction_note=f"{TODAY} 新增：中标公告出现（东北林业大学 2025-07），设备库缺失；至强第四/五代 2U 双路"),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        sort = (db.query(func.max(ServerPricingCpuMap.sort_order)).scalar() or 0) + 1
        for socket, gen, tier, pn, qty in NEW_CPU_KEYS:
            if db.query(ServerPricingCpuMap).filter_by(socket=socket, generation=gen, tier=tier).first():
                continue
            db.add(ServerPricingCpuMap(sort_order=sort, socket=socket, generation=gen, tier=tier, pn=pn, qty=qty))
            sort += 1
            print(f"CPU 对照 {socket}|{gen}|{tier} → {pn} ×{qty}")

        tsort = (db.query(func.max(ServerPricingTemplate.sort_order)).scalar() or 0) + 1
        bsort = (db.query(func.max(ServerPricingBom.sort_order)).scalar() or 0) + 1
        for spec in NEW_TEMPLATES:
            spec = dict(spec)
            bom = spec.pop("bom")
            if db.query(ServerPricingTemplate).filter_by(template_id=spec["template_id"]).first():
                continue
            db.add(ServerPricingTemplate(sort_order=tsort, **spec))
            tsort += 1
            for pn, qty in bom:
                db.add(ServerPricingBom(sort_order=bsort, template_id=spec["template_id"], pn=pn, qty=qty))
                bsort += 1
            print(f"模板 {spec['template_id']}：{spec['standard_config']}")
        db.flush()

        print("\n== 设备 ==")
        ctx_before = build_context(db)
        for dev_id, (model, fields) in DEVICE_FIXES.items():
            dev = db.get(ServerDevice, dev_id)
            if dev is None or dev.model != model:
                print(f"！设备 {dev_id} 不是 {model}，跳过")
                continue
            before = price_text(ctx_before.compute_device(dev))
            fields = dict(fields)
            note = fields["_note"]
            changes = apply_fields(dev, fields)
            if note not in (dev.correction_note or ""):
                tagged = f"{TODAY} {note}"
                dev.correction_note = f"{dev.correction_note}；{tagged}" if dev.correction_note else tagged
            db.flush()
            after = price_text(build_context(db).compute_device(dev))
            orig = f"，原价 {dev.original_price:,.0f}" if dev.original_price else ""
            print(f"{dev_id} {model}：{'；'.join(changes) or '无变化'}\n    {before} → {after}{orig}")

        seq = db.query(func.max(ServerDevice.seq_no)).scalar() or 0
        for spec in NEW_DEVICES:
            if db.query(ServerDevice).filter_by(manufacturer=spec["manufacturer"], model=spec["model"]).first():
                print(f"已存在，跳过：{spec['model']}")
                continue
            seq += 1
            prefix = "INSP-H"
            last = db.query(func.max(ServerDevice.standard_id)).filter(
                ServerDevice.standard_id.like(f"{prefix}%")).scalar()
            std_id = f"{prefix}{int(last[len(prefix):]) + 1:04d}" if last else f"{prefix}0001"
            dev = ServerDevice(seq_no=seq, standard_id=std_id, **spec)
            db.add(dev)
            db.flush()
            print(f"新增 {dev.id} {std_id} {spec['model']}：{price_text(build_context(db).compute_device(dev))}")

        if args.apply:
            db.commit()
            print("\n已写库")
        else:
            db.rollback()
            print("\n预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

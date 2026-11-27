"""新增十六路机架与 GPU 扩展箱模板（2026-11-17）。

1. T-R5-16S-D4「5U 及以上机架十六路」：底座 = 八路底座 × K_16S；CPU 对照新增 16S（SKL / CL），
   内存、硬盘、RAID 按规格计量，规则同 T-R5-8S-D4。浪潮天梭 M13 由「小型机」改归此模板。
2. T-GPUBOX-4 / T-GPUBOX-16「GPU 扩展箱」：无 CPU、内存、硬盘，算力由所连主机提供；底座 = 同卡数 GPU 服务器底座
   × K_GPUBOX，不含 GPU（与 GPU 服务器口径一致，按 GPU 价格表另计）。CPU 对照指向 0 元部件 CPU-NONE ×0，
   工作簿公式无需特殊处理。浪潮 GX4、SN3410G4 由「专用加速设备」改归此模板。

用法（在 backend 目录）：
    venv/bin/python scripts/add_16s_gpubox_templates.py          # 预览，不写库
    venv/bin/python scripts/add_16s_gpubox_templates.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingBom, ServerPricingCpuMap, ServerPricingParam, ServerPricingPart,
    ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402

TODAY = "2026-11-17"
SECTION = "底座形态系数（只乘底座，不乘 CPU、内存、硬盘、RAID、GPU）"
PARAMS = [
    ("K_16S", "十六路/八路", 2.0,
     "十六路底座 / 八路底座。没有十六路报价样本，按八路 / 四路的比例推算，可改"),
    ("K_GPUBOX", "GPU扩展箱/GPU服务器", 0.6,
     "GPU 扩展箱底座 / 同卡数 GPU 服务器底座。扩展箱只有 PCIe 交换板、电源、风扇，没有主板和存储背板；推算值，可改"),
]
AFTER_PARAM = "K_8S"

CPU_NONE = dict(
    pn="CPU-NONE", part_class="CPU", part_subclass="无", description="无 CPU（GPU 扩展箱，算力由所连主机提供）",
    key_param="—", price_value=0.0, price_type="固定", price_source="—", price_date=TODAY,
    remark="占位部件：让无 CPU 的模板走标准计价流程，数量为 0",
)

TEMPLATES = [
    dict(template_id="T-R5-16S-D4", form="5U 及以上机架十六路", socket="16S", base_generation="SKL",
         evidence="参数推算", unit="台",
         standard_config="5U 及以上机架十六路；16 颗 CPU；内存 = 槽数 ÷ 2 × 32GB DDR4；硬盘共 max(2, 盘位 ÷ 4) 块："
                         "2×960GB SSD 系统盘 + 2.4TB 10K 数据盘；盘位 ≥ 8 配 2×RAID 730-8i。"
                         "模板中位规格 192 槽 / 8 盘位 → 96×32GB、2 块盘",
         base_formula="=ROUND(B_4S*K_8S*K_16S,0)",
         note=f"{TODAY} 新增（浪潮天梭 M13）。底座按八路底座 × K_16S 推算；内存、硬盘、RAID 按设备自身规格计量，"
              "BOM 数量为模板中位规格兜底值",
         bom_from="T-R5-8S-D4", bom_mem_qty=96),
    dict(template_id="T-GPUBOX-4", form="GPU扩展箱（4卡）", socket="0S", base_generation="SKL",
         evidence="参数推算", unit="台",
         standard_config="4 卡 GPU 扩展箱；无 CPU、内存、硬盘，含 PCIe 交换板、电源、风扇；不含 GPU / 加速卡",
         base_formula="=ROUND(B_GPU*K_GPUBOX,0)",
         note=f"{TODAY} 新增（浪潮 GX4）。底座 = 四卡 GPU 服务器底座 × K_GPUBOX；GPU 按 GPU 价格表另计"),
    dict(template_id="T-GPUBOX-16", form="GPU扩展箱（16卡）", socket="0S", base_generation="SKL",
         evidence="参数推算", unit="台",
         standard_config="16 卡 GPU 扩展箱；无 CPU、内存、硬盘，含 PCIe 交换板、电源、风扇；不含 GPU / 加速卡",
         base_formula="=ROUND(B_GPU8*K_GPUBOX,0)",
         note=f"{TODAY} 新增（浪潮 SN3410G4）。底座 = 八卡 GPU 服务器底座 × K_GPUBOX（机箱规模相当）；GPU 按 GPU 价格表另计"),
]

CPU_MAPS = [
    ("16S", "SKL", "入门", "CPU-3106", 16), ("16S", "SKL", "标准", "CPU-5118", 16), ("16S", "SKL", "高配", "CPU-8160", 16),
    ("16S", "CL", "入门", "CPU-3206R", 16), ("16S", "CL", "标准", "CPU-5218", 16), ("16S", "CL", "高配", "CPU-8260", 16),
    ("0S", "SKL", "标准", "CPU-NONE", 0), ("0S", "CL", "标准", "CPU-NONE", 0),
]

GPU_BOX = dict(machine_class="GPU", category_3="X86服务器", machine_type="GPU扩展箱", official_definition="GPU扩展箱",
               tier="标准", device_grade="中", generation="SKL", generation_basis="补采核实", cpu_sockets=0)
DEVICES = {
    "INSP-H0373": ("天梭 M13", dict(machine_class="多路(4/8路)", template_id="T-R5-16S-D4", memory_slots=192),
                   "16 路改归 T-R5-16S-D4 计价，内存槽按 16 路 × 12 槽"),
    "INSP-H0385": ("GX4", dict(GPU_BOX, template_id="T-GPUBOX-4", max_drives=None), "改归 T-GPUBOX-4 计价"),
    "INSP-H0386": ("SN3410G4", dict(GPU_BOX, template_id="T-GPUBOX-16", max_drives=None), "改归 T-GPUBOX-16 计价"),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        params = {p.name: p for p in db.query(ServerPricingParam) if p.name}
        anchor = params[AFTER_PARAM].sort_order
        new_params = [p for p in PARAMS if p[0] not in params]
        if new_params:
            for p in db.query(ServerPricingParam).filter(ServerPricingParam.sort_order > anchor):
                p.sort_order += len(new_params)
            for i, (name, label, value, note) in enumerate(new_params, start=1):
                db.add(ServerPricingParam(sort_order=anchor + i, is_section=False, section=SECTION, name=name,
                                          label=label, value=value, note=note))
                print(f"参数 + {name} {label} = {value:g}")

        if db.query(ServerPricingPart).filter_by(pn=CPU_NONE["pn"]).first() is None:
            top = max(p.sort_order for p in db.query(ServerPricingPart))
            db.add(ServerPricingPart(sort_order=top + 1, **CPU_NONE))
            print("部件 + CPU-NONE（0 元）")

        tpl_top = max(t.sort_order for t in db.query(ServerPricingTemplate))
        bom_top = max(b.sort_order for b in db.query(ServerPricingBom))
        for spec in TEMPLATES:
            spec = dict(spec)
            bom_from, mem_qty = spec.pop("bom_from", None), spec.pop("bom_mem_qty", None)
            if db.query(ServerPricingTemplate).filter_by(template_id=spec["template_id"]).first():
                print(f"模板已存在，跳过：{spec['template_id']}")
                continue
            tpl_top += 1
            db.add(ServerPricingTemplate(sort_order=tpl_top, **spec))
            print(f"模板 + {spec['template_id']} {spec['form']}｜{spec['base_formula']}")
            if bom_from:
                for row in db.query(ServerPricingBom).filter_by(template_id=bom_from).order_by(ServerPricingBom.sort_order):
                    bom_top += 1
                    qty = mem_qty if row.qty_rule == "内存半槽" else row.qty
                    db.add(ServerPricingBom(sort_order=bom_top, template_id=spec["template_id"], pn=row.pn, qty=qty,
                                            qty_rule=row.qty_rule))

        map_top = max(m.sort_order for m in db.query(ServerPricingCpuMap))
        for socket, gen, tier, pn, qty in CPU_MAPS:
            if db.query(ServerPricingCpuMap).filter_by(socket=socket, generation=gen, tier=tier).first():
                continue
            map_top += 1
            db.add(ServerPricingCpuMap(sort_order=map_top, socket=socket, generation=gen, tier=tier, pn=pn, qty=qty))
            print(f"CPU对照 + {socket}|{gen}|{tier} → {pn}×{qty}")
        db.flush()

        print("\n== 设备改归模板 ==")
        for sid, (model, fields, why) in DEVICES.items():
            dev = db.query(ServerDevice).filter_by(standard_id=sid).first()
            if dev is None or dev.model != model:
                print(f"！未找到 {sid} {model}")
                continue
            for key, value in fields.items():
                setattr(dev, key, value)
            note = f"{TODAY} {why}"
            if note not in (dev.correction_note or ""):
                dev.correction_note = f"{dev.correction_note}；{note}" if dev.correction_note else note
            db.flush()
            res = build_context(db).compute_device(dev)
            price = f"{res['reference_price']:,.0f}" if res["price_status"] == "已计价" else res["price_basis"]
            warn = f"｜！{'；'.join(res['warnings'])}" if res["warnings"] else ""
            print(f"{sid} {model}｜{dev.template_id}｜{res['config_type_id']}｜底座 {res['base_price']:,.0f}｜"
                  f"CPU {res['cpu_pn']}×{res['cpu_qty']:g}｜整机参考价 {price}（可信 {res['confidence']}）{warn}")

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

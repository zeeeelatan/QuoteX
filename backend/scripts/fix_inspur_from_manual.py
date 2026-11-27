"""浪潮主机设备库按官方产品手册核对（2026-11-17）。

依据《浪潮全产品手册》（2018-08，BJ1808-210-280）的主机部分：关键应用主机、英信服务器（机架 / 塔式 /
高密 / 刀片 / 整机柜 / OCP·Open19 / AI / HPC）。存储、软件、网络、安全以及可信服务器（无型号）不在本次范围。

1. 修正已有记录：路数、形态模板、机型分类、内存槽、最大盘位、代际（手册写明 E5/E7 v3/v4 或 Skylake 的）；
   机箱 / 刀箱（i48、I8020、I9000 刀箱）归「机框/刀箱」，需人工定价。
2. NX8280M4 是双路 E7-4800/8800 v3/v4 刀片，双路配置类型标准 CPU 为 E5，在型号默认配置里替换为 E7。
3. 新增手册中有、库里缺失的主机型号；16 路天梭 M13 用 T-R5-16S-D4，无 CPU 的 GPU 扩展箱用 T-GPUBOX-4 / 16
   （这三个模板由 add_16s_gpubox_templates.py 建立，空库重放时先跑该脚本）。

用法（在 backend 目录）：
    venv/bin/python scripts/fix_inspur_from_manual.py          # 预览，不写库
    venv/bin/python scripts/fix_inspur_from_manual.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerDeviceAdjustment, ServerPricingBom, ServerPricingBrand, ServerPricingCpuMap,
    ServerPricingParam, ServerPricingPart, ServerPricingTemplate,
)
from app.server_pricing.engine import PricingContext  # noqa: E402

MANUFACTURER = "浪潮/Inspur"
TODAY = "2026-11-17"
MANUAL = "浪潮全产品手册（2018-08，BJ1808-210-280）"
STATUS = "官方手册核对"
CHECK_NOTE = f"{TODAY} 按{MANUAL}核对"
NEW_NOTE = f"{TODAY} 据{MANUAL}补入，未填原价"
OPERATOR = "浪潮手册核对"

BLADE = dict(machine_class="刀片", category_3="X86服务器", machine_type="刀片服务器", official_definition="刀片服务器节点")
NODE = dict(machine_class="高密", category_3="X86服务器", machine_type="高密服务器", official_definition="高密节点服务器")
MULTI = dict(machine_class="多路(4/8路)", category_3="X86服务器", machine_type="多路机架服务器",
             official_definition="关键业务服务器", tier="高配", device_grade="高")
TOWER = dict(machine_class="塔式", category_3="X86服务器", machine_type="塔式服务器", official_definition="塔式服务器")
RACK = dict(machine_class="主流机架(1-2路)", category_3="X86服务器", machine_type="机架服务器",
            official_definition="通用机架服务器")
GPU_BOX = dict(machine_class="GPU", category_3="X86服务器", machine_type="GPU扩展箱", official_definition="GPU扩展箱",
               tier="标准", device_grade="中", generation="SKL", cpu_sockets=0)
FRAME = dict(machine_class="机框/刀箱", category_3="刀箱/机箱", machine_type=None, official_definition=None,
             template_id=None, tier=None, generation=None, cpu_sockets=None, memory_slots=None, max_drives=None,
             cpu_tdp=None)

# 标准ID → (型号, 修正字段, 核对说明)。未列出的字段保持不变。
FIXES: dict[str, tuple[str, dict, str]] = {
    "INSP-H0369": ("TS860G3", dict(**MULTI, template_id="T-R5-8S-D4", cpu_sockets=8, rack_units=8,
                                    memory_slots=192, max_drives=16, release_date="2015-05"),
                   "8 路 E7-4800/8800 v3/v4，192 内存槽，16 盘，8U；原为 1U 四路"),
    "INSP-H0371": ("TS860M5", dict(**MULTI, template_id="T-R4-8S-D4", generation="SKL", cpu_sockets=8, rack_units=4,
                                    memory_slots=96, max_drives=24, cpu_tdp=205, release_date="2017-07"),
                   "4U 8 路至强可扩展 6100/8100（Skylake），96 内存槽，24 盘；原为双路节点"),
    "INSP-H0316": ("NX8480M4", dict(**BLADE, template_id="T-BL-4S-D4", memory_slots=96, max_drives=8),
                   "I9000 四路 E7 v3/v4 刀片，96 内存槽，8 盘；原为 1U 机架、24 槽"),
    "INSP-H0317": ("NX8880M4", dict(**BLADE, template_id="T-BL-8S-D4", memory_slots=192, max_drives=16),
                   "I9000 八路 E7 v3/v4 刀片，192 内存槽，16 盘；原为 1U 机架"),
    "INSP-H0315": ("NX8280M4", dict(**BLADE, template_id="T-BL-2S-D4", memory_slots=48),
                   "I9000 双路 E7-4800/8800 v3/v4 全宽刀片，48 内存槽；原为 1U 机架、24 槽"),
    "INSP-H0313": ("NX5460M5", dict(**BLADE, template_id="T-BL-2S-D4", generation="SKL", max_drives=2,
                                    release_date="2017-07"),
                   "I9000 双路至强可扩展（Skylake）半宽刀片，24 内存槽，2 盘 + 2 M.2；原为 1U 机架、10 盘"),
    "INSP-H0312": ("NX5460M4", dict(**BLADE, template_id="T-BL-2S-D4"),
                   "I9000 / InCloudRack 双路 E5 v3/v4 半宽刀片；原为 1U 机架"),
    "INSP-H0038": ("I9000-2路服务器", dict(**BLADE, template_id="T-BL-2S-D4", max_drives=2),
                   "即 I9000 双路半宽刀片（E5 v3/v4），24 内存槽，2 盘；原为节点模板、12 盘"),
    "INSP-H0039": ("I9000-4路服务器", dict(**BLADE, max_drives=8),
                   "即 NX8480M4，四路 E7 v3/v4 刀片，96 内存槽，8 盘"),
    "INSP-H0040": ("I9000-8路服务器", dict(**BLADE, generation="HSW", max_drives=16, release_date="2015-05"),
                   "即 NX8880M4，八路 E7 v3/v4 刀片，192 内存槽，16 盘；原代际 CL、24 盘"),
    "INSP-H0041": ("I9000刀箱", dict(rack_units=12), "I9000 刀片机箱 12U，8 全宽 / 16 半宽刀片；原为 10U"),
    "INSP-H0037": ("I8020", dict(**FRAME, rack_units=8),
                   "8U 20 刀片的 HPC 刀片机箱（刀片为 NX5440M5），不是计算节点；原按双路刀片计价"),
    "INSP-H0032": ("i48", dict(**FRAME, rack_units=4),
                   "4U 8 节点高密机箱（节点为 NS5488M5 / NS5484M5 / NS5482M5），不是计算节点；原按 4U 双路机架计价"),
    "INSP-H0136": ("NF NF5180M5", dict(**RACK, template_id="T-R1-2S-D4", memory_slots=24, max_drives=12),
                   "1U 双路机架，24 内存槽，前 10 + 后 2 盘；原为节点模板、32 槽、4 盘"),
    "INSP-H0167": ("NF NF5280M5", dict(memory_slots=24, max_drives=25),
                   "2U 双路，24 内存槽，前置 25 块 2.5\"（另可内置 4 块、后置 4+4 块）；原 32 槽、21 盘"),
    "INSP-H0158": ("NF NF5270M5", dict(max_drives=27), "2U 双路，16 内存槽，最多 27 块 2.5\"（前 25 + 后 2）"),
    "INSP-H0179": ("NF NF5466M5", dict(memory_slots=24, max_drives=40),
                   "4U 双路存储型（手册规格表写 2/4 路，亮点为 2 颗 165W，按双路），24 内存槽，前 24 + 后 16 盘；原 32 槽、8 盘"),
    "INSP-H0188": ("NF NF5486M5", dict(memory_slots=16, max_drives=106),
                   "4U 双路存储型，16 内存槽，106 块 3.5\"；原 32 槽、8 盘"),
    "INSP-H0175": ("NF NF5288M5", dict(rack_units=2, memory_slots=16),
                   "AGX-2：2U 双路 8 GPU（NVLink），16 内存槽，8 块 U.2；原 4U、32 槽"),
    "INSP-H0183": ("NF NF5468M5", dict(memory_slots=24, max_drives=24),
                   "4U 双路 8/16 GPU，24 内存槽，24 盘；原 32 槽、8 盘"),
    "INSP-H0212": ("NF NF8260M5", dict(), "2U 四路，48 内存槽，24 盘，与手册一致"),
    "INSP-H0226": ("NF NF8480M5", dict(), "4U 四路，48 内存槽，24 盘，与手册一致"),
    "INSP-H0294": ("NP NP5570M5", dict(**TOWER, template_id="T-TW-2S-D4", rack_units=None, memory_slots=16,
                                       max_drives=16),
                   "双路塔式（220×435×610mm），16 内存槽，16 块 2.5\"；原为 2U 机架、8 盘"),
    "INSP-H0304": ("NS5162M5", dict(**NODE, max_drives=6),
                   "i24 半宽双路节点，16 内存槽，每节点 6 块 2.5\"；原 12 盘"),
    "INSP-H0026": ("i24&NS5162M5", dict(max_drives=6), "按单节点计价，每节点 6 块 2.5\"（整机 24 块）"),
    "INSP-H0310": ("NS5488M5", dict(**NODE, template_id="T-ND-2S-D4", rack_units=0.5, memory_slots=16, max_drives=4),
                   "i48 的 4U8N 双路节点，16 内存槽，4 块 2.5\"；原为 4U 机架、24 槽、12 盘"),
    "INSP-H0363": ("SN5160M4", dict(**NODE, template_id="T-ND-2S-D4", memory_slots=16, max_drives=12),
                   "SR 整机柜 1U 双路 E5 v4 节点（集中供电散热），16 内存槽，12 盘（另 4 SSD）；原为 1U 机架、24 槽"),
}
# 型号默认配置（D-040）：标准ID → (被替换 PN 取配置类型标准 CPU, 新 PN, 原因)
CPU_REPLACE = {
    "INSP-H0315": ("CPU-E7-4830V3", "手册：NX8280M4 为双路 E7-4800/8800 v3/v4 全宽刀片，标准配置的 E5 不适用"),
}

# (系列, 型号, 别名, 公共字段, 专有字段, 手册页码, 说明)
NEW_DEVICES: list[tuple] = [
    ("天梭", "天梭 M13", "TS M13；天梭M13", MULTI,
     dict(template_id="T-R5-16S-D4", generation="SKL", cpu_sockets=16, rack_units=12, memory_slots=192,
          max_drives=8, cpu_tdp=205, release_date="2017-07"),
     "p4", "16 路至强关键应用主机，最大 24TB 内存，本地 8 盘（最多 48），6×3000W"),
    ("NS", "NS5484M5", None, NODE,
     dict(template_id="T-ND-2S-D4", tier="标准", generation="SKL", cpu_sockets=2, rack_units=1, memory_slots=16,
          max_drives=14, cpu_tdp=165, release_date="2017-07"),
     "p10", "i48 的 4U4N 存储型双路节点，2 + 12 盘"),
    ("NS", "NS5482M5", None, NODE,
     dict(template_id="T-ND-2S-D4", tier="标准", generation="SKL", cpu_sockets=2, rack_units=2, memory_slots=16,
          max_drives=38, cpu_tdp=165, release_date="2017-07"),
     "p10", "i48 的 4U2N 存储型双路节点，2 + 36 盘"),
    ("NX", "NX5440M5", None, BLADE,
     dict(template_id="T-BL-2S-D4", tier="标准", generation="SKL", cpu_sockets=2, memory_slots=16,
          max_drives=3, cpu_tdp=205, release_date="2017-07"),
     "p19", "I8020 HPC 刀片，双路至强可扩展，3 块 2.5\" + 1 M.2"),
    ("SN", "SN5150M4", None, NODE,
     dict(template_id="T-ND-2S-D4", tier="标准", generation="HSW", cpu_sockets=2, rack_units=0.5, memory_slots=16,
          max_drives=2, cpu_tdp=145, release_date="2016-03"),
     "p13", "SR 整机柜 1U2N 双路 E5 v4 节点"),
    ("SN", "SN6116M5", None, NODE,
     dict(template_id="T-ND-2S-D4", tier="标准", generation="SKL", cpu_sockets=2, rack_units=1, memory_slots=16,
          max_drives=8, cpu_tdp=165, release_date="2017-07"),
     "p13", "SR 整机柜 1U 双路至强可扩展节点，8 盘"),
    ("SN", "SN5161M5", None, NODE,
     dict(template_id="T-ND-2S-D4", tier="标准", generation="SKL", cpu_sockets=2, rack_units=1, memory_slots=16,
          max_drives=12, cpu_tdp=165, release_date="2017-07"),
     "p13", "SR 整机柜 1U 双路至强可扩展存储节点，12 + 4 + 2 盘"),
    ("SN", "SN5171M5", None, NODE,
     dict(template_id="T-ND-2S-D4", tier="标准", generation="SKL", cpu_sockets=2, rack_units=1, memory_slots=16,
          max_drives=8, cpu_tdp=165, release_date="2017-07"),
     "p13", "SR 整机柜 1U 双路至强可扩展节点，8 盘"),
    ("SN", "SN3116M4S", None, NODE,
     dict(template_id="T-EDGE", tier="标准", generation="EDGE", cpu_sockets=1, rack_units=1, memory_slots=4,
          max_drives=18, cpu_tdp=45, release_date="2016-03"),
     "p13", "SR 整机柜 1U 冷存储节点，单颗 Xeon D-1541，18 块 3.5\" + 2 NVMe"),
    ("ON", "ON5263M5", None, NODE,
     dict(template_id="T-ND-2S-D4", tier="标准", generation="SKL", cpu_sockets=2, rack_units=1, memory_slots=16,
          max_drives=1, cpu_tdp=165, release_date="2017-07"),
     "p14", "OCP 双路至强可扩展节点，1 块 3.5\" + 2 M.2"),
    ("OB", "OB5161M4", None, NODE,
     dict(template_id="T-ND-2S-D4", tier="标准", generation="HSW", cpu_sockets=2, rack_units=1, memory_slots=16,
          max_drives=9, cpu_tdp=145, release_date="2016-03"),
     "p14", "Open19 1U 全宽存储节点，双路 E5-2600 v4，9 块 3.5\""),
    ("OB", "OB5162M5", None, NODE,
     dict(template_id="T-ND-2S-D4", tier="标准", generation="SKL", cpu_sockets=2, rack_units=0.5, memory_slots=16,
          max_drives=4, cpu_tdp=165, release_date="2017-07"),
     "p14", "Open19 半宽双路至强可扩展节点，4 块 2.5\""),
    ("GX", "GX4", None, GPU_BOX,
     dict(template_id="T-GPUBOX-4", rack_units=2, release_date="2017-07"),
     "p17", "2U 4 GPU 扩展箱，无 CPU，与主机解耦"),
    ("SN", "SN3410G4", None, GPU_BOX,
     dict(template_id="T-GPUBOX-16", rack_units=4, release_date="2017-07"),
     "p18", "SR-AI 整机柜 4U 16 GPU Box，无 CPU，头节点为 SN5160M4"),
]


def lifecycle(release: str) -> tuple[date, date]:
    year = int(release[:4])
    return date(year + 7, 12, 1), date(year + 9, 12, 1)


def build_context(db) -> PricingContext:
    return PricingContext(
        params=db.query(ServerPricingParam).order_by(ServerPricingParam.sort_order).all(),
        parts=db.query(ServerPricingPart).order_by(ServerPricingPart.sort_order).all(),
        cpu_maps=db.query(ServerPricingCpuMap).order_by(ServerPricingCpuMap.sort_order).all(),
        templates=db.query(ServerPricingTemplate).order_by(ServerPricingTemplate.sort_order).all(),
        boms=db.query(ServerPricingBom).order_by(ServerPricingBom.sort_order).all(),
        brands=db.query(ServerPricingBrand).order_by(ServerPricingBrand.sort_order).all(),
        adjustments=db.query(ServerDeviceAdjustment).order_by(ServerDeviceAdjustment.id).all(),
    )


def price_text(res: dict) -> str:
    if res["price_status"] != "已计价":
        return res["price_basis"]
    return f"{res['reference_price']:,.0f}（{res['cpu_pn']}×{res['cpu_qty']:g}）"


def apply_fields(dev: ServerDevice, fields: dict) -> list[str]:
    changes = []
    for key, value in fields.items():
        old = getattr(dev, key)
        if old != value:
            changes.append(f"{key}: {old} → {value}")
            setattr(dev, key, value)
    if "release_date" in fields:
        eos, eosl = lifecycle(fields["release_date"])
        if dev.eos_date != eos or dev.eosl_date != eosl:
            changes.append(f"EOS/EOSL: {dev.eos_date}/{dev.eosl_date} → {eos}/{eosl}")
        dev.eos_date, dev.eosl_date, dev.date_basis = eos, eosl, "代际推算"
    return changes


def add_note(dev: ServerDevice, note: str) -> None:
    if note not in (dev.correction_note or ""):
        dev.correction_note = f"{dev.correction_note}；{note}" if dev.correction_note else note


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        devices = {d.standard_id: d for d in db.query(ServerDevice).filter(ServerDevice.manufacturer == MANUFACTURER)}

        print("== 修正已有记录 ==")
        fixed = 0
        for sid, (model, fields, why) in FIXES.items():
            dev = devices.get(sid)
            if dev is None or dev.model != model:
                print(f"！未找到 {sid} {model}")
                continue
            before = price_text(build_context(db).compute_device(dev))
            changes = apply_fields(dev, fields)
            add_note(dev, f"{CHECK_NOTE}：{why}")
            dev.verify_status = STATUS
            if dev.generation_basis == "未核实" and dev.generation:
                dev.generation_basis = "补采核实"
            if sid in CPU_REPLACE:
                new_pn, reason = CPU_REPLACE[sid]
                std_pn = build_context(db).compute_device(dev)["cpu_pn"]
                exists = db.query(ServerDeviceAdjustment).filter_by(standard_id=sid, action="替换").first()
                if exists is None and std_pn and std_pn != new_pn:
                    db.add(ServerDeviceAdjustment(standard_id=sid, action="替换", pn=std_pn, new_pn=new_pn,
                                                  reason=reason, operator=OPERATOR))
                    db.flush()
                    changes.append(f"型号配置：替换 {std_pn} → {new_pn}")
            res = build_context(db).compute_device(dev)
            warn = f"\n    ！{'；'.join(res['warnings'])}" if res["warnings"] else ""
            print(f"{sid} {model}：{'；'.join(changes) or '规格一致'}\n    整机参考价 {before} → {price_text(res)}{warn}")
            fixed += 1

        print("\n== 新增机型 ==")
        seq = max(d.seq_no or 0 for d in db.query(ServerDevice)) + 1
        nums = [int(s[6:]) for s in devices if s and s.startswith("INSP-H") and s[6:].isdigit()]
        next_sid = max(nums) + 1
        models = {d.model for d in devices.values()}
        added = 0
        for series, model, alias, common, specific, page, why in NEW_DEVICES:
            if model in models:
                print(f"已存在，跳过：{model}")
                continue
            eos, eosl = lifecycle(specific["release_date"])
            dev = ServerDevice(
                seq_no=seq, standard_id=f"INSP-H{next_sid:04d}", manufacturer=MANUFACTURER, series=series,
                model=model, alias=alias, scenario="云端", category_1="硬件", category_2="主机设备",
                verify_status=STATUS, correction_note=f"{NEW_NOTE}：{why}", original_remark="X86服务器",
                date_basis="代际推算", eos_date=eos, eosl_date=eosl, third_party="是",
                third_party_note="支持第三方维保（配件与原厂规格兼容）", source_url=f"{MANUAL} {page}",
                generation_basis="补采核实" if specific.get("generation") else None,
                **{**common, **specific},
            )
            db.add(dev)
            db.flush()
            res = build_context(db).compute_device(dev)
            print(f"{dev.standard_id} {model}｜{dev.machine_class}｜{dev.template_id}｜"
                  f"{dev.generation}/{dev.tier}｜{price_text(res)}")
            seq += 1
            next_sid += 1
            added += 1

        if args.apply:
            db.commit()
            print(f"\n已写库：核对 {fixed} 条，新增 {added} 条")
        else:
            db.rollback()
            print(f"\n预览完成（未写库）：核对 {fixed} 条，新增 {added} 条。加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

"""联想主机设备库修正（2026-11-17）。

1. 「Lenovo Press ThinkSystem 目录补入」29 条：原为占位值（发布 2019-01、规格 12 槽 / 4 盘 / 95W，
   代际多按模板套用），按设备规格库（Lenovo Press）核对代际、模板、路数、规格与发布日期。
2. DN8836：规格库为 4U 双路 4210R、36 盘位，原记录为四路 SNB。
3. 新增知识库 / 商城在售但设备库缺失的机型；WR5480 G3 为 WA5480 G3 的误写，作为别名并入。

用法（在 backend 目录）：
    venv/bin/python scripts/fix_lenovo_server_devices.py          # 预览，不写库
    venv/bin/python scripts/fix_lenovo_server_devices.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingBom, ServerPricingBrand, ServerPricingCpuMap,
    ServerPricingParam, ServerPricingPart, ServerPricingTemplate,
)
from app.server_pricing.engine import PricingContext  # noqa: E402

MANUFACTURER = "联想/Lenovo"
TODAY = "2026-11-17"
CATALOG_NOTE = "Lenovo Press ThinkSystem 目录补入，未填原价"
CHECK_NOTE = f"{TODAY} 按设备规格库（Lenovo Press）核对代际、模板、路数、规格与发布日期"
NEW_NOTE = f"{TODAY} 据联想知识库 / 商城在售商品补入；代际按标题 CPU，规格按同平台机型推算，未填原价"

# 型号 → 修正字段。未列出的字段保持不变。
CATALOG_FIXES: dict[str, dict] = {
    "ThinkSystem SR850 V2": dict(generation="ICX", memory_slots=48, max_drives=24, cpu_tdp=250, release_date="2020-06"),
    "ThinkSystem SR850 V3": dict(generation="SPR", memory_slots=64, max_drives=24, cpu_tdp=350, release_date="2023-01"),
    "ThinkSystem SR850 V4": dict(generation="XEON6", memory_slots=64, max_drives=24, cpu_tdp=350, release_date="2025-03"),
    "ThinkSystem SR860 V2": dict(generation="ICX", memory_slots=48, max_drives=48, cpu_tdp=250, release_date="2020-06"),
    "ThinkSystem SR860 V3": dict(generation="SPR", memory_slots=64, max_drives=48, cpu_tdp=350, release_date="2023-01"),
    "ThinkSystem SR860 V4": dict(generation="XEON6", memory_slots=64, max_drives=48, cpu_tdp=350, release_date="2025-03"),
    "ThinkSystem SR950 V3": dict(generation="SPR", rack_units=8, memory_slots=128, max_drives=16, cpu_tdp=350, release_date="2023-05"),
    "ThinkSystem SR680a V3": dict(generation="SPR", template_id="T-GPU8-D5", machine_class="AI服务器(8卡)",
                                  machine_type="AI/GPU服务器", official_definition="八卡AI服务器", tier="高配",
                                  device_grade="高", rack_units=8, memory_slots=32, max_drives=16, cpu_tdp=350,
                                  release_date="2024-03"),
    "ThinkSystem SR685a V3": dict(generation="AMD9", template_id="T-GPU8-D5", machine_class="AI服务器(8卡)",
                                  machine_type="AI/GPU服务器", official_definition="八卡AI服务器", tier="高配",
                                  device_grade="高", rack_units=8, memory_slots=24, max_drives=16, cpu_tdp=400,
                                  release_date="2024-03", cpu_pn_override="CPU-GPU-AMD9", cpu_qty_override=2),
    "ThinkSystem SR780a V3": dict(generation="SPR", template_id="T-GPU8-D5", machine_class="AI服务器(8卡)",
                                  machine_type="AI/GPU服务器", official_definition="八卡AI服务器", tier="高配",
                                  device_grade="高", rack_units=5, memory_slots=32, max_drives=12, cpu_tdp=350,
                                  release_date="2024-06"),
    "ThinkSystem SR650a V4": dict(generation="XEON6", memory_slots=32, max_drives=8, cpu_tdp=350, release_date="2025-03"),
    "ThinkSystem SD650-I V3": dict(generation="SPR", memory_slots=16, max_drives=2, cpu_tdp=350, release_date="2023-01"),
    "ThinkSystem SR630 V2": dict(generation="ICX", memory_slots=32, max_drives=12, cpu_tdp=270, release_date="2021-04"),
    "ThinkSystem SR635 V3": dict(generation="AMD9", memory_slots=12, max_drives=12, cpu_tdp=400, release_date="2022-11"),
    "ThinkSystem SR645 V3": dict(generation="AMD9", memory_slots=24, max_drives=12, cpu_tdp=400, release_date="2022-11"),
    "ThinkSystem SR655 V3": dict(generation="AMD9", memory_slots=12, max_drives=20, cpu_tdp=400, release_date="2022-11"),
    "ThinkSystem SR665 V3": dict(generation="AMD9", memory_slots=24, max_drives=40, cpu_tdp=400, release_date="2022-11"),
    "ThinkSystem SR250 V3": dict(generation="SPR", memory_slots=4, max_drives=10, cpu_tdp=95, release_date="2023-11"),
    "ThinkSystem SD530 V3": dict(generation="SPR", memory_slots=16, max_drives=2, cpu_tdp=350, release_date="2024-03"),
    "ThinkSystem SD535 V3": dict(generation="AMD9", cpu_sockets=1, memory_slots=12, max_drives=6, cpu_tdp=400,
                                 release_date="2024-03", cpu_pn_override="CPU-X-AMD9", cpu_qty_override=1),
    "ThinkSystem SD550 V3": dict(generation="SPR", memory_slots=16, max_drives=6, cpu_tdp=350, release_date="2024-03"),
    "ThinkSystem SD650 V3": dict(generation="SPR", memory_slots=16, max_drives=4, cpu_tdp=350, release_date="2023-01"),
    "ThinkSystem SD650-N V3": dict(generation="SPR", memory_slots=16, max_drives=2, cpu_tdp=350, release_date="2023-04"),
    "ThinkSystem SD665-N V3": dict(memory_slots=24, max_drives=2, cpu_tdp=400, release_date="2023-04"),
    "ThinkSystem ST45 V3": dict(generation="AMD", tier="入门", memory_slots=2, max_drives=4, cpu_tdp=65,
                                release_date="2024-09", cpu_pn_override="CPU-E-SPR", cpu_qty_override=1),
    "ThinkSystem ST50 V3": dict(generation="SPR", tier="入门", memory_slots=4, max_drives=4, cpu_tdp=95, release_date="2023-11"),
    "ThinkSystem ST250 V2": dict(generation="ICX", memory_slots=4, max_drives=16, cpu_tdp=95, release_date="2021-09"),
    "ThinkSystem ST250 V3": dict(generation="SPR", memory_slots=4, max_drives=16, cpu_tdp=95, release_date="2023-11"),
    "ThinkSystem ST650 V3": dict(generation="SPR", template_id="T-TWR2S-D5", cpu_sockets=2, rack_units=4,
                                 device_grade="中", memory_slots=32, max_drives=32, cpu_tdp=250, release_date="2023-01"),
}
CPU_OVERRIDE_NOTES = {
    "ThinkSystem SR685a V3": "八卡模板暂无 AMD9 CPU 键，指定 CPU-GPU-AMD9 ×2",
    "ThinkSystem SD535 V3": "单路节点，指定 CPU-X-AMD9 ×1",
    "ThinkSystem ST45 V3": "EPYC 4004/4005 与至强 E-2400 同价位，借用 CPU-E-SPR",
}

OTHER_FIXES: dict[str, dict] = {
    "ThinkServer DN8836": dict(
        generation="CL", template_id="T-3U2S-D4", machine_class="主流机架(1-2路)", tier="标准", device_grade="中",
        cpu_sockets=2, rack_units=4, memory_slots=16, max_drives=36, cpu_tdp=150, release_date="2020-01",
        machine_type="存储服务器", official_definition="存储型机架服务器",
        _note=f"{TODAY} 按规格库核对：4U 双路 4210R、36 盘位，原为四路 SNB；无 4U 双路模板，暂归 T-3U2S-D4",
    ),
    "问天 WA5480 G3": dict(_alias_add="WR5480 G3"),
}

RACK = dict(category_3="X86服务器", official_definition="通用机架服务器", machine_type="机架服务器")
TOWER = dict(category_3="X86服务器", official_definition="塔式服务器", machine_type="塔式服务器", machine_class="塔式")
ENTRY_1U = dict(category_3="X86服务器", official_definition="通用机架服务器", machine_type="入门机架服务器",
                machine_class="入门单路")
GPU8 = dict(category_3="X86服务器", official_definition="八卡AI服务器", machine_type="AI/GPU服务器",
            machine_class="AI服务器(8卡)", tier="高配", device_grade="高")
MULTI = dict(category_3="X86服务器", official_definition="关键业务服务器", machine_type="多路机架服务器",
             machine_class="多路(4/8路)", tier="高配", device_grade="高")
MAIN = dict(machine_class="主流机架(1-2路)", device_grade="中")

# (系列, 型号, 别名, 公共字段, 专有字段, 示例商品编号)
NEW_DEVICES: list[tuple] = [
    ("问天", "问天 WR3220 G2", "WR3220 G2", {**RACK, **MAIN},
     dict(template_id="T-2U2S-D4", tier="入门", generation="ICX", cpu_sockets=2, rack_units=2,
          memory_slots=16, max_drives=12, cpu_tdp=205, release_date="2021-10"), "1048959"),
    ("问天", "问天 WR3220 G3", "WR3220 G3", {**RACK, **MAIN},
     dict(template_id="T-2U2S-D5", tier="入门", generation="SPR", cpu_sockets=2, rack_units=2,
          memory_slots=16, max_drives=12, cpu_tdp=250, release_date="2023-12"), "1055779"),
    ("问天", "问天 WR3220 G5", "WR3220 G5", {**RACK, **MAIN},
     dict(template_id="T-2U2S-D5", tier="入门", generation="XEON6", cpu_sockets=2, rack_units=2,
          memory_slots=16, max_drives=12, cpu_tdp=250, release_date="2025-06"), "1057390"),
    ("问天", "问天 WR5228 G3", "WR5228 G3", {**RACK, **MAIN},
     dict(template_id="T-2U2S-D5", tier="标准", generation="SPR", cpu_sockets=2, rack_units=2,
          memory_slots=32, max_drives=12, cpu_tdp=350, release_date="2023-06"), "doc-36329"),
    ("问天", "问天 WR3118 G2", "WR3118 G2", {**ENTRY_1U, "device_grade": "低"},
     dict(template_id="T-1U1S-E", tier="入门", generation="ICX", cpu_sockets=1, rack_units=1,
          memory_slots=4, max_drives=4, cpu_tdp=95, release_date="2021-10"), None),
    ("问天", "问天 WA7780 G3", "WA7780 G3", GPU8,
     dict(template_id="T-GPU8-D5", generation="AMD9", cpu_sockets=2, rack_units=6, memory_slots=24,
          max_drives=8, cpu_tdp=400, release_date="2024-03", cpu_pn_override="CPU-GPU-AMD9", cpu_qty_override=2),
     "1042957"),
    ("问天", "问天 WA7785A G3", "WA7785A G3", GPU8,
     dict(template_id="T-GPU8-D5", generation="AMD9", cpu_sockets=2, rack_units=6, memory_slots=24,
          max_drives=8, cpu_tdp=400, release_date="2024-06", cpu_pn_override="CPU-GPU-AMD9", cpu_qty_override=2),
     "1042956"),
    ("ThinkSystem", "ThinkSystem SR258 V2", "SR258 V2", {**ENTRY_1U, "device_grade": "低", "same_platform": "SR250 V2"},
     dict(template_id="T-1U1S-E", tier="标准", generation="ICX", cpu_sockets=1, rack_units=1,
          memory_slots=4, max_drives=4, cpu_tdp=95, release_date="2021-10"), None),
    ("ThinkSystem", "ThinkSystem SR258 V3", "SR258 V3", {**ENTRY_1U, "device_grade": "低", "same_platform": "SR250 V3"},
     dict(template_id="T-1U1S-E", tier="标准", generation="SPR", cpu_sockets=1, rack_units=1,
          memory_slots=4, max_drives=10, cpu_tdp=95, release_date="2023-12"), None),
    ("ThinkSystem", "ThinkSystem ST58 V2", "ST58 V2", {**TOWER, "device_grade": "低", "same_platform": "ST50 V2"},
     dict(template_id="T-TWR1S", tier="入门", generation="ICX", cpu_sockets=1,
          memory_slots=4, max_drives=4, cpu_tdp=95, release_date="2021-10"), None),
    ("ThinkSystem", "ThinkSystem ST58 V3", "ST58 V3", {**TOWER, "device_grade": "低", "same_platform": "ST50 V3"},
     dict(template_id="T-TWR1S", tier="入门", generation="SPR", cpu_sockets=1,
          memory_slots=4, max_drives=4, cpu_tdp=95, release_date="2023-12"), None),
    ("ThinkSystem", "ThinkSystem ST258 V2", "ST258 V2", {**TOWER, "device_grade": "低", "same_platform": "ST250 V2"},
     dict(template_id="T-TWR1S", tier="标准", generation="ICX", cpu_sockets=1,
          memory_slots=4, max_drives=8, cpu_tdp=95, release_date="2021-10"), None),
    ("ThinkSystem", "ThinkSystem ST258 V3", "ST258 V3", {**TOWER, "device_grade": "低", "same_platform": "ST250 V3"},
     dict(template_id="T-TWR1S", tier="标准", generation="SPR", cpu_sockets=1,
          memory_slots=4, max_drives=8, cpu_tdp=95, release_date="2023-12"), None),
    ("ThinkServer", "ThinkServer TS90X", "TS90X", {**TOWER, "device_grade": "低"},
     dict(template_id="T-TWR1S", tier="入门", generation="ICX", cpu_sockets=1,
          memory_slots=4, max_drives=4, cpu_tdp=95, release_date="2021-10"), None),
    ("ThinkServer", "ThinkServer TS80X", "TS80X", {**TOWER, "device_grade": "低"},
     dict(template_id="T-TWR1S", tier="入门", generation="E", cpu_sockets=1,
          memory_slots=4, max_drives=4, cpu_tdp=95, release_date="2019-06"), None),
    ("ThinkServer", "ThinkServer T100 V2", "T100 V2", {**TOWER, "device_grade": "低"},
     dict(template_id="T-TWR1S", tier="入门", generation="SPR", cpu_sockets=1,
          memory_slots=2, max_drives=2, cpu_tdp=65, release_date="2022-06"), None),
    ("ThinkSystem", "ThinkSystem SR658H", "SR658H", {**RACK, **MAIN},
     dict(template_id="T-2U2S-D4", tier="标准", generation="HYGON", cpu_sockets=2, rack_units=2,
          memory_slots=16, max_drives=12, cpu_tdp=180, release_date="2019-06"), None),
    ("ThinkSystem", "ThinkSystem SR858 V3", "SR858 V3", {**MULTI, "same_platform": "SR850 V3"},
     dict(template_id="T-4S-2U-D5", generation="SPR", cpu_sockets=4, rack_units=2,
          memory_slots=64, max_drives=24, cpu_tdp=350, release_date="2023-06"), None),
    ("ThinkSystem", "ThinkSystem SR868 V3", "SR868 V3", {**MULTI, "same_platform": "SR860 V3"},
     dict(template_id="T-4S-4U-D5", generation="SPR", cpu_sockets=4, rack_units=4,
          memory_slots=64, max_drives=48, cpu_tdp=350, release_date="2023-06"), None),
    ("ThinkSystem", "ThinkSystem SE550 V2", "SE550 V2", {**RACK, **MAIN, "official_definition": "边缘计算服务器"},
     dict(template_id="T-2U2S-D4", tier="标准", generation="ICX", cpu_sockets=2, rack_units=2,
          memory_slots=16, max_drives=8, cpu_tdp=205, release_date="2022-06"), None),
    ("开天", "开天 KR722z G2", "KR722z G2；KR722Z G2", {**RACK, **MAIN},
     dict(template_id="T-2U2S-D4", tier="标准", generation="ZX", cpu_sockets=2, rack_units=2,
          memory_slots=16, max_drives=12, cpu_tdp=150, release_date="2023-01"), None),
    ("ThinkSystem", "ThinkSystem SR658Z", "SR658Z", {**RACK, **MAIN},
     dict(template_id="T-2U2S-D4", tier="标准", generation="ZX", cpu_sockets=2, rack_units=2,
          memory_slots=16, max_drives=12, cpu_tdp=150, release_date="2020-06"), None),
]
NEW_EXTRA_NOTES = {
    "开天 KR722z G2": "兆芯 KH-40000，CPU 对照暂无兆芯，需人工定价",
    "ThinkSystem SR658Z": "兆芯 KH-37800D，CPU 对照暂无兆芯，需人工定价",
    "问天 WA7780 G3": "AMD EPYC 八卡机，八卡模板暂无 AMD9 CPU 键，指定 CPU-GPU-AMD9 ×2",
    "问天 WA7785A G3": "AMD EPYC + AMD 加速卡八卡机，指定 CPU-GPU-AMD9 ×2",
    "ThinkServer TS80X": "酷睿 i7-9700 / 至强 E-2200 平台",
    "ThinkServer T100 V2": "酷睿 i3-12100 平台",
}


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
    )


def price_text(res: dict) -> str:
    if res["price_status"] != "已计价":
        return res["price_basis"]
    return f"{res['reference_price']:,.0f}（{res['cpu_pn']}×{res['cpu_qty']:g}）"


def apply_fields(dev: ServerDevice, fields: dict) -> list[str]:
    changes = []
    for key, value in fields.items():
        if key.startswith("_"):
            continue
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        ctx = build_context(db)
        lenovo = {d.model: d for d in db.query(ServerDevice).filter(ServerDevice.manufacturer == MANUFACTURER)}

        print("== 修正已有记录 ==")
        for model, fields in {**CATALOG_FIXES, **OTHER_FIXES}.items():
            dev = lenovo.get(model)
            if dev is None:
                print(f"！未找到 {model}")
                continue
            before = price_text(ctx.compute_device(dev))
            changes = apply_fields(dev, fields)
            if "_alias_add" in fields:
                aliases = [a for a in re.split(r"[；;]", dev.alias or "") if a.strip()]
                if fields["_alias_add"] not in aliases:
                    aliases.append(fields["_alias_add"])
                    dev.alias = "；".join(aliases)
                    changes.append(f"alias + {fields['_alias_add']}")
            if model in CATALOG_FIXES and dev.correction_note == CATALOG_NOTE:
                dev.correction_note = f"{CATALOG_NOTE}；{CHECK_NOTE}"
                if model in CPU_OVERRIDE_NOTES:
                    dev.correction_note += f"；{CPU_OVERRIDE_NOTES[model]}"
                dev.verify_status = "规格库核对"
            if fields.get("_note") and fields["_note"] not in (dev.correction_note or ""):
                dev.correction_note = f"{dev.correction_note}；{fields['_note']}" if dev.correction_note else fields["_note"]
                dev.verify_status = "规格库核对"
            after = price_text(build_context(db).compute_device(dev)) if changes else before
            print(f"{model}：{'；'.join(changes) or '无变化'}\n    整机参考价 {before} → {after}")

        print("\n== 新增机型 ==")
        seq = max(d.seq_no or 0 for d in db.query(ServerDevice)) + 1
        nums = [int(m.group(1)) for d in lenovo.values() if (m := re.fullmatch(r"LNV-H(\d+)", d.standard_id or ""))]
        sid = max(nums) + 1
        added = 0
        for series, model, alias, common, specific, sample in NEW_DEVICES:
            if model in lenovo:
                print(f"已存在，跳过：{model}")
                continue
            release = specific["release_date"]
            eos, eosl = lifecycle(release)
            note = NEW_NOTE + (f"；{NEW_EXTRA_NOTES[model]}" if model in NEW_EXTRA_NOTES else "")
            dev = ServerDevice(
                seq_no=seq, standard_id=f"LNV-H{sid:04d}", manufacturer=MANUFACTURER, series=series,
                model=model, alias=alias, scenario="云端", category_1="硬件", category_2="主机设备",
                verify_status="在售商品补入", correction_note=note, original_remark="X86服务器",
                date_basis="代际推算", eos_date=eos, eosl_date=eosl, third_party="是",
                third_party_note="支持第三方维保（配件与原厂规格兼容）",
                source_url=f"https://www.lenovo.com.cn/wiki/product-{sample}.html" if sample else "联想知识库标题",
                **{**common, **specific},
            )
            if model in lenovo:
                continue
            db.add(dev)
            db.flush()
            res = build_context(db).compute_device(dev)
            print(f"{dev.standard_id} {model}｜{dev.template_id}｜{dev.generation}/{dev.tier}｜{price_text(res)}")
            seq += 1
            sid += 1
            added += 1

        if args.apply:
            db.commit()
            print(f"\n已写库：修正 {len(CATALOG_FIXES) + len(OTHER_FIXES)} 条，新增 {added} 条")
        else:
            db.rollback()
            print(f"\n预览完成（未写库）：修正 {len(CATALOG_FIXES) + len(OTHER_FIXES)} 条，新增 {added} 条。加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

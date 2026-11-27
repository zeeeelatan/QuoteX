"""国产 / 非 x86 服务器纳入整机定价（2026-11-17）。

原设备库 104 台「非x86」整类标「不适用本模型」。按「缺什么补什么」原则：
1. 新增 CPU：申威 3231 / 831 / 26010、龙芯 3C5000、飞腾 FT-1500A、飞腾 D2000、鲲鹏 920 7260（高配）；
   新增昇腾 910 训练模组。单价均无公开价，按核数或同档推算，标「推算」待核。
2. 新增 CPU 对照键与两个模板：T-NPU8-KP（2 颗鲲鹏 + 8 张 Atlas 300I 推理）、
   T-NPU-TRAIN（4 颗鲲鹏 + 8 个昇腾 910 训练模组）。
3. 逐台修正代际 / 路数 / 模板：飞腾机型原多填 KP，申威原填 CL，TaiShan 100 为鲲鹏 916。
4. Power / Alpha / 曙光 EP 小型机改为「小型机」，Graphcore IPU-M2000 改为「专用加速设备」，
   两类仍不适用本模型（引擎 NOT_APPLICABLE_CLASSES）。

用法（在 backend 目录）：
    venv/bin/python scripts/include_domestic_servers.py          # 预览，不写库
    venv/bin/python scripts/include_domestic_servers.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingBom, ServerPricingCpuMap, ServerPricingParam, ServerPricingPart,
    ServerPricingTemplate,
)
from fix_lenovo_server_devices import build_context, price_text  # noqa: E402

TODAY = "2026-11-17"
SECTION = "国产 CPU 与昇腾（2026-11-17 补入；无公开价，推算待核）"

NEW_PARAMS = [
    ("P_CPU_SW3231", "申威 3231（32 核）", 20000, "单颗。无公开价，按飞腾 S2500 档 0.8 推算"),
    ("P_CPU_SW831", "申威 831（8 核）", 3000, "单颗。工控 / 入门，无公开价，推算"),
    ("P_CPU_SW26010", "申威 26010 / 39010（超算众核）", 40000, "单颗。无公开价，按 3231 的 2 倍推算"),
    ("P_CPU_LS3C", "龙芯 3C5000（16 核）", 6000, "单颗。无公开价，按 3B4000 每核价推算并打折"),
    ("P_CPU_FT1500", "飞腾 FT-1500A/16", 3000, "单颗。停产旧型，推算"),
    ("P_CPU_D2000", "飞腾 D2000（8 核）", 1500, "单颗。桌面 / 边缘级，推算"),
    ("P_NPU910", "昇腾 910 训练模组", 100000, "单个。无公开价，按 Atlas 800 训练服务器原价 125 万反推，待核"),
]

NEW_PARTS = [
    ("CPU-SW3231", "CPU", "申威", "", "申威 3231 32核", "SW3231", "=P_CPU_SW3231"),
    ("CPU-SW831", "CPU", "申威", "", "申威 831 8核", "SW831", "=P_CPU_SW831"),
    ("CPU-SW26010", "CPU", "申威", "", "申威 26010 / 39010 众核", "SW26010", "=P_CPU_SW26010"),
    ("CPU-LS3C5000", "CPU", "龙芯", "", "龙芯 3C5000 16核", "LS3C5000", "=P_CPU_LS3C"),
    ("CPU-FT1500", "CPU", "飞腾", "", "飞腾 FT-1500A/16", "FT1500", "=P_CPU_FT1500"),
    ("CPU-FT-D2000", "CPU", "飞腾", "", "飞腾 D2000 8核", "D2000", "=P_CPU_D2000"),
    ("CPU-KP7260", "CPU", "鲲鹏", "", "鲲鹏 920 7260 64核", "7260", "=P_CPU_KP*64/48"),
    ("NPU-ASCEND910", "GPU", "昇腾", "GPU", "昇腾 910 训练模组", "910", "=P_NPU910"),
]

NEW_CPU_KEYS = [
    ("1S", "KP", "高配", "CPU-KP7260", 1), ("2S", "KP", "高配", "CPU-KP7260", 2),
    ("4S", "KP", "高配", "CPU-KP7260", 4),
    ("2S", "SW", "标准", "CPU-SW3231", 2), ("2S", "SW", "高配", "CPU-SW26010", 2),
    ("1S", "SW", "入门", "CPU-SW831", 1), ("1S", "SW", "标准", "CPU-SW3231", 1),
    ("2S", "LS3C", "标准", "CPU-LS3C5000", 2), ("1S", "LS3C", "标准", "CPU-LS3C5000", 1),
    ("2S", "FT1500", "标准", "CPU-FT1500", 2), ("1S", "FT1500", "标准", "CPU-FT1500", 1),
    ("1S", "D2000", "标准", "CPU-FT-D2000", 1),
    ("1S", "S2500", "标准", "CPU-S2500", 1),
]

NEW_TEMPLATES = [
    dict(template_id="T-NPU8-KP", form="八卡推理", socket="2S", base_generation="KP", evidence="参数推算", unit="整机",
         standard_config="2 颗鲲鹏 920；8×32GB DDR4；2×960GB SSD；8×Atlas 300I",
         base_formula="=ROUND(B_GPU,0)",
         note="Atlas 800 推理服务器（型号 3000）及兼容机。底座沿用四卡 GPU 底座",
         bom=[("4X77A08633", 8), ("4XB7A72439", 2), ("GPU-ATLAS300I", 8)]),
    dict(template_id="T-NPU-TRAIN", form="八卡训练", socket="4S", base_generation="KP", evidence="参数推算",
         unit="整机", standard_config="4 颗鲲鹏 920；16×32GB DDR4；2×960GB SSD；8×昇腾 910 模组",
         base_formula="=ROUND(B_GPU8,0)",
         note="Atlas 800 训练服务器（型号 9000）及兼容机。底座沿用八卡机箱底座；液冷款同模板",
         bom=[("4X77A08633", 16), ("4XB7A72439", 2), ("NPU-ASCEND910", 8)]),
]

MINI = "小型机"
SPECIAL = "专用加速设备"


def classify(d: ServerDevice) -> dict | None:
    """返回要修改的字段；None 表示不动。"""
    remark = d.original_remark or ""
    model = d.model or ""
    if "小型机" in remark or "Power" in remark:
        return dict(machine_class=MINI, _note="Power / Alpha / Opteron 小型机，定价逻辑不同于 x86 / ARM 机架服务器")
    if "KR722f" in model:
        return dict(_note="飞腾 S5000C 双路，按 CPU 对照 2S|FT64（指向 S5000C）")
    if model.startswith("IPU-"):
        return dict(machine_class=SPECIAL, _note="Graphcore IPU 专用加速设备")
    if "8*昇腾" in remark:
        return dict(template_id="T-NPU-TRAIN", generation="KP", tier="标准", cpu_sockets=4,
                    _note="4 颗鲲鹏 + 8 个昇腾训练模组，归 T-NPU-TRAIN")
    if "8*Atlas300I" in remark:
        return dict(template_id="T-NPU8-KP", generation="KP", tier="标准", cpu_sockets=2,
                    _note="2 颗鲲鹏 + 8 张 Atlas 300I，归 T-NPU8-KP")
    if "3*Atlas300I" in remark or model.startswith("Atlas 500 Pro"):
        return dict(template_id="T-NPU-KP", generation="KP", tier="标准", cpu_sockets=1,
                    _note="1 颗鲲鹏 + Atlas 300I，归 T-NPU-KP")
    if "智能小站" in remark:
        return dict(template_id="T-EDGE", generation="HI3559A", tier="标准", cpu_sockets=1,
                    _note="Atlas 500 智能小站（海思 Hi3559A），归边缘模板")
    if remark.startswith("SW") or "申威" in remark:
        if "工控机" in remark:
            return dict(template_id="T-1U1S-E", generation="SW", tier="入门", cpu_sockets=1,
                        _note="申威 421 / 831 工控机")
        tier = "高配" if "超算" in remark else "标准"
        return dict(template_id="T-2U2S-D4", generation="SW", tier=tier, cpu_sockets=2,
                    _note="申威 26010 / 39010 超算节点" if tier == "高配" else "申威 3231 双路")
    if "龙芯" in remark:
        return dict(template_id="T-2U2S-D4", generation="LS3C", tier="标准", cpu_sockets=2, _note="龙芯 3C5000 双路")
    if "FT1500" in remark:
        return dict(generation="FT1500", tier="标准", _note="飞腾 FT-1500A")
    if "FT2000" in remark or "2U1路-边缘" in remark or d.model == "R5910 G1":
        return dict(template_id="T-2U1S-AMD", generation="FT64", tier="标准", cpu_sockets=1,
                    _note="飞腾 FT-2000+/64 为单路 CPU，归单路模板")
    if "飞腾" in remark:
        if (d.original_price or 0) <= 10000:
            return dict(template_id="T-1U1S-E", generation="D2000", tier="标准", cpu_sockets=1,
                        _note="原价不足万元，按飞腾 D2000 单路")
        if d.cpu_sockets == 1:
            return dict(generation="FT64", tier="标准", _note="飞腾单路，按 FT-2000+/64")
        return dict(template_id="T-2U2S-D4", generation="S2500", tier="标准", _note="飞腾双路，按腾云 S2500")
    if model.startswith("TaiShan 100"):
        tpl = "T-HD" if "X6000" in model else d.template_id
        return dict(template_id=tpl, generation="KP916", tier="标准", _note="TaiShan 100 系列为鲲鹏 916")
    if "X6000" in model:
        return dict(template_id="T-HD", generation="KP", _note="TaiShan X6000 高密，按单节点")
    if "鲲鹏" in remark or "ARM" in remark or "AI服务器" in remark or "录播" in remark or remark == "":
        fields = dict(generation="KP", _note="鲲鹏 920")
        if "2U1路" in remark:
            fields.update(template_id="T-2U1S-AMD", cpu_sockets=1, _note="鲲鹏 920 机架单路")
        elif "4U1路" in remark:
            fields.update(template_id="T-TWR1S", cpu_sockets=1, _note="鲲鹏 920 单路 4U")
        elif "2U4路" in remark:
            fields.update(template_id="T-4S-2U", cpu_sockets=4)
        elif (d.template_id or "").endswith("-D5"):
            fields.update(template_id="T-2U2S-D4", _note="鲲鹏 920 为 DDR4 平台，改归 DDR4 模板")
        return fields
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        sort = (db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0) + 1
        if not db.query(ServerPricingParam).filter_by(is_section=True, section=SECTION).first():
            db.add(ServerPricingParam(sort_order=sort, is_section=True, section=SECTION))
            sort += 1
        for name, label, value, note in NEW_PARAMS:
            if db.query(ServerPricingParam).filter_by(name=name).first():
                continue
            db.add(ServerPricingParam(sort_order=sort, section=SECTION, name=name, label=label, value=value, note=note))
            sort += 1
            print(f"参数 {name} = {value}")

        sort = (db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0) + 1
        for pn, cls, sub, flag, desc, key, formula in NEW_PARTS:
            if db.query(ServerPricingPart).filter_by(pn=pn).first():
                continue
            db.add(ServerPricingPart(sort_order=sort, pn=pn, part_class=cls, part_subclass=sub,
                                     exclusion_flag=flag or None, description=desc, key_param=key,
                                     price_formula=formula, price_type="参数推算", price_nature="推算",
                                     price_source="无公开价，见推算规则说明", price_date=TODAY))
            sort += 1
            print(f"部件 {pn}（{formula}）")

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
        ctx = build_context(db)
        stats = Counter()
        rows = db.query(ServerDevice).filter(ServerDevice.machine_class == "非x86").order_by(ServerDevice.id).all()
        for d in rows:
            fields = classify(d)
            if fields is None:
                print(f"！未分类：{d.id} {d.model}（{d.original_remark}）")
                stats["未分类"] += 1
                continue
            note = fields.pop("_note")
            changes = []
            for k, v in fields.items():
                if getattr(d, k) != v:
                    changes.append(f"{k}: {getattr(d, k)} → {v}")
                    setattr(d, k, v)
            tagged = f"{TODAY} {note}"
            if tagged not in (d.correction_note or ""):
                d.correction_note = f"{d.correction_note}；{tagged}" if d.correction_note else tagged
            res = ctx.compute_device(d)
            stats[res["price_status"] if res["price_status"] == "已计价" else res["price_basis"]] += 1
            ratio = f"，原价 {d.original_price:,.0f}" if d.original_price else ""
            print(f"{d.id} {d.manufacturer.split('/')[0]} {d.model}｜{'；'.join(changes) or '无变化'}｜"
                  f"{price_text(res)}{ratio}")

        print("\n", dict(stats))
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

"""按机型实际规格重建通用服务器模板（2026-11-17）。

原模板沿用经验分类，设备未按规格归入：2U 双路模板里有 1U / 4U 机器，同一模板内存槽 4~96、
盘位 2~60 共用一套标准配置；模板内存、硬盘不随代际变化，DDR2 / DDR3 老机器也按现价 DDR4 计。

两层口径：
1. 结构模板：从规格库提取结构参数，按「形态 × U 数 × CPU 路数 × 内存代际」归纳，决定底座与部件类型。
   底座 = 基础底座 × 现有形态系数，均为固定值，不随部件价变化。
2. 配置数量按设备自身规格计量（BOM 数量规则）：
   - 内存半槽：内存条数 = 内存槽数 ÷ 2，每根 32GB（DDR2 无 32GB 条，按 8GB）。
   - 数据盘：硬盘总数 = max(2, 硬盘位 ÷ 4)；多路机固定 2 块 960GB SSD 系统盘，其余为 2.4TB 10K；
     单路机固定 1 块 480GB SSD，其余为 2TB 7.2K；DDR3 / DDR2 时代全部按同期 600GB / 300GB 10K SAS。
   - 盘位≥8：硬盘位不少于 8 才计 RAID 卡（八路 2 张），DDR3 / DDR2 时代按同期 RAID 卡。
   BOM 的「数量」为模板内中位规格算出的默认值，只在设备缺规格时兜底。

范围：GPU / NPU / HGX / 边缘 / uCPE / 工作站 / 液冷模板不动；机框 / 小型机等不适用类跳过；
规格库无数据且规格补充表（spec_supplement.py）也未补的设备保留原模板，列入待补规格。
补充表参数覆盖规格提取值。设备的 U 数、CPU 路数、内存槽数、最大盘位同时按规格值更新。

用法（在 backend 目录）：
    venv/bin/python scripts/rebuild_spec_templates.py          # 预览，输出对照表，不写库
    venv/bin/python scripts/rebuild_spec_templates.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import math
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Font  # noqa: E402
from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingBom, ServerPricingPart, ServerPricingTemplate,
)
from app.server_pricing.chassis import FAMILIES, MULTINODE_CHASSIS  # noqa: E402
from app.server_pricing.cpu_generation import GEN_DDR_ALLOWED, classify  # noqa: E402
from app.server_pricing.engine import (  # noqa: E402
    NO_CPU_CLASSES, NOT_APPLICABLE_CLASSES, QTY_RULE_DATA, QTY_RULE_MEM, QTY_RULE_RAID,
)
from app.server_pricing.spec_extract import SpecFacts, extract  # noqa: E402
from audit_server_specs import load_fields  # noqa: E402
from fix_lenovo_server_devices import build_context  # noqa: E402
from spec_supplement import apply_facts, has_structure, load_supplement  # noqa: E402

TODAY = "2026-11-17"
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "pilot" / "模板重建" / "模板重建预览_20261117.xlsx"

KEEP_PREFIXES = ("T-GPU", "T-NPU", "T-HGX", "T-EDGE", "T-UCPE", "T-WS", "T-LC")
GEN_DDR = {
    "OLD": 2, "NHM": 3, "SNB": 3, "HSW": 4, "SKL": 4, "CL": 4, "ICX": 4, "SPR": 5, "XEON6": 5,
    "AMD": 4, "AMD9": 5, "E": 4, "KP": 4, "KP916": 4, "HYGON": 4, "FT64": 4, "ZX": 4, "S2500": 4, "D2000": 4,
    "ATOM": 3, "FT1500": 3, "LS3B": 4, "LS3C": 4, "ALTRA": 4, "SW": 4,
}
FORM_CODE = {"塔式": "TW", "刀片": "BL", "节点": "ND"}
# 刀片类别统一按刀片形态（底座 × K_BLADE）：Flex / MX / FC / E9000 计算节点规格页常写「节点」，仍属刀片（D-063）
BLADE_CLASS = "刀片"
# 多节点机箱家族的节点（XL170r、C6420、CX2550 等）需插机箱，规格页写的 1U / 2U 是节点尺寸，按节点形态（底座 × K_HD）
NODE_FAMILIES = {f.name for f in FAMILIES if f.chassis_type == MULTINODE_CHASSIS}
FAMILY_FORM = (("T-BL", "刀片"), ("T-HD", "节点"), ("T-TWR", "塔式"))
SOCKET_LABEL = {1: "单路", 2: "双路", 4: "四路", 8: "八路"}

NEW_PARTS = [
    dict(pn="MEM-DDR3-32", alias="P_MEM3_32", part_class="内存", part_subclass="DDR3",
         description="32GB DDR3 RDIMM/LRDIMM", key_param="32GB / DDR3", price_value=472, price_nature="渠道价",
         price_source="备件价格表 DDR3 32GB 7 条中位（Dell 0R45J、华为 06200137、HP 712384 等）", price_date=TODAY),
    dict(pn="MEM-DDR2-8", alias="P_MEM2_8", part_class="内存", part_subclass="DDR2",
         description="8GB DDR2 RDIMM/FBD", key_param="8GB / DDR2", price_value=147, price_nature="渠道价",
         price_source="备件价格表 DDR2 8GB 19 条中位", price_date=TODAY),
    dict(pn="DISK-SAS600", alias="P_HDD600", part_class="硬盘", part_subclass="HDD",
         description="600GB 10K SAS（DDR3 时代标配）", key_param="600GB / 10K", price_value=344,
         price_nature="渠道价", price_source="备件价格表 600GB 10K/15K SAS 201 条中位", price_date=TODAY),
    dict(pn="DISK-SAS300", alias="P_HDD300", part_class="硬盘", part_subclass="HDD",
         description="300GB 10K SAS（DDR2 时代标配）", key_param="300GB / 10K", price_value=200,
         price_nature="渠道价", price_source="备件价格表 300GB 10K/15K SAS 207 条中位", price_date=TODAY),
    dict(pn="RAID-OLD", alias="P_RAID_OLD", part_class="RAID/HBA", part_subclass="RAID",
         description="早期 RAID 卡（H710 / P420 / 9260 级）", key_param="6Gb SAS", price_value=295,
         price_nature="渠道价", price_source="备件价格表 H710 / P420 / M5110 / 9260 等 29 条中位", price_date=TODAY),
]
MEM_PART = {5: ("MEM-DDR5-32", 32), 4: ("4X77A08633", 32), 3: ("MEM-DDR3-32", 32), 2: ("MEM-DDR2-8", 8)}


@dataclass
class Sig:
    form: str                        # 机架 / 塔式 / 刀片 / 节点
    units: Optional[int]             # 机架 U 档：1 / 2 / 4（3~4U）/ 5（≥5U）
    sockets: int
    ddr: int
    entry: bool                      # 单路至强 E 平台
    flags: List[str] = field(default_factory=list)

    @property
    def template_id(self) -> str:
        form = f"R{self.units}" if self.form == "机架" else FORM_CODE[self.form]
        return f"T-{form}-{self.sockets}S{'E' if self.entry else ''}-D{self.ddr}"

    @property
    def label(self) -> str:
        form = {1: "1U", 2: "2U", 4: "3~4U", 5: "5U 及以上"}[self.units] + "机架" if self.form == "机架" else self.form
        return f"{form}{SOCKET_LABEL[self.sockets]}{'（至强 E）' if self.entry else ''}"


def units_bucket(u: float) -> int:
    return 1 if u <= 1 else 2 if u <= 2 else 4 if u <= 4 else 5


def current_form(tid: str) -> str:
    for prefix, form in FAMILY_FORM:
        if tid.startswith(prefix):
            return form
    return "机架"


def signature(dev: ServerDevice, facts, gen_confirmed: bool = False) -> Optional[Sig]:
    """gen_confirmed：代际已由规格处理器描述或补充表确认；此时规格内存代际与之矛盾视为规格页笔误。"""
    flags = []

    def pick(attr, label):
        v = getattr(facts, attr)
        if v is not None:
            return v
        db_v = getattr(dev, attr)
        if db_v is not None:
            flags.append(f"{label}用库值")
        return db_v

    form = facts.form if facts.form in ("机架", "塔式", "刀片", "节点") else current_form(dev.template_id or "")
    if (dev.machine_class or "").strip() == BLADE_CLASS:
        if form != "刀片":
            flags.append(f"刀片类别按刀片形态（规格 / 原模板为{form}）")
        form = "刀片"
    elif dev.chassis_family in NODE_FAMILIES:
        if form != "节点":
            flags.append(f"多节点机箱家族按节点形态（规格 / 原模板为{form}）")
        form = "节点"
    elif facts.form is None:
        flags.append("形态按原模板")
    sockets = pick("cpu_sockets", "路数")
    if not sockets:
        return None
    sockets = 8 if sockets >= 8 else 4 if sockets >= 3 else int(sockets)
    units = None
    if form == "机架":
        u = pick("rack_units", "U数")
        if u is None:
            flags.append("U数缺，按 2U")
            u = 2
        units = units_bucket(float(u))
    gen = (dev.generation or "").strip()
    gen_ddr = GEN_DDR.get(gen)
    ddr = facts.ddr
    if ddr is None:
        if gen_ddr is None:
            return None
        ddr = gen_ddr
        flags.append("内存代际按代际推定")
    elif gen_ddr is not None and ddr not in GEN_DDR_ALLOWED.get(gen, {gen_ddr}):
        if gen_confirmed:
            flags.append(f"规格内存代际疑误：DDR{ddr} 不属代际 {gen} 平台，按 DDR{gen_ddr}")
            ddr = gen_ddr
        else:
            flags.append(f"规格 DDR{ddr} 与代际 {gen} 不符（代际未经规格确认）")
    if facts.memory_slots is None:
        flags.append("内存槽用库值" if dev.memory_slots is not None else "内存槽缺")
    if facts.max_drives is None:
        flags.append("盘位用库值" if dev.max_drives is not None else "盘位缺")
    entry = sockets == 1 and (dev.generation or "").strip() == "E"
    return Sig(form, units, sockets, ddr, entry, flags)


def base_formula(s: Sig) -> str:
    if s.sockets == 8:
        return "=ROUND(B_4S*K_8S,0)"
    if s.sockets == 4:
        if s.form == "刀片":
            return "=ROUND(B_4S*K_BLADE,0)"
        if s.form == "节点":
            return "=ROUND(B_4S*K_HD,0)"
        if s.form == "塔式":
            return "=ROUND(B_4S,0)"
        return {1: "=ROUND(B_4S*K_4S2U,0)", 2: "=ROUND(B_4S*K_4S2U,0)", 4: "=ROUND(B_4S,0)",
                5: "=ROUND(B_4S*K_5U4S,0)"}[s.units]
    if s.sockets == 1:
        if s.entry:
            return "=ROUND(B_E*K_TWR,0)" if s.form == "塔式" else "=ROUND(B_E,0)"
        tail = {"塔式": "*K_TWR", "刀片": "*K_BLADE", "节点": "*K_HD"}.get(s.form, "*K_1U" if s.units == 1 else "")
        return f"=ROUND(B_2U*K_1S{tail},0)"
    tail = {"塔式": "*K_TWR", "刀片": "*K_1U*K_BLADE", "节点": "*K_HD"}.get(s.form)
    if tail is None:
        tail = {1: "*K_1U", 2: "", 4: "*K_3U2S", 5: "*K_5U2S"}[s.units]
    return f"=ROUND(B_2U{tail},0)"


def bom(s: Sig, slots: float, bays: float) -> List[tuple]:
    """(PN, 默认数量, 数量规则)。默认数量按模板内中位规格计算。"""
    mem_pn, _ = MEM_PART[s.ddr]
    total = max(2, math.floor(bays / 4))
    rows = [(mem_pn, math.ceil(slots / 2), QTY_RULE_MEM)]
    if s.ddr <= 3:
        rows.append(("DISK-SAS600" if s.ddr == 3 else "DISK-SAS300", total, QTY_RULE_DATA))
    elif s.sockets == 1:
        rows += [("4XB7A72438", 1, None), ("7XB7A00049", total - 1, QTY_RULE_DATA)]
    else:
        rows += [("4XB7A72439", 2, None), ("4XB7A83970", total - 2, QTY_RULE_DATA)]
    rows.append(("RAID-OLD" if s.ddr <= 3 else "7Y37A01083", 2 if s.sockets == 8 else 1, QTY_RULE_RAID))
    return rows


def config_text(s: Sig, slots: float, bays: float) -> str:
    _, gb = MEM_PART[s.ddr]
    if s.ddr == 3:
        disk = "600GB 10K SAS"
    elif s.ddr == 2:
        disk = "300GB 10K SAS"
    elif s.sockets == 1:
        disk = "1×480GB SSD 系统盘 + 2TB 7.2K 数据盘"
    else:
        disk = "2×960GB SSD 系统盘 + 2.4TB 10K 数据盘"
    raid = ("2×" if s.sockets == 8 else "") + ("早期 RAID 卡" if s.ddr <= 3 else "RAID 730-8i")
    total = max(2, math.floor(bays / 4))
    return (f"{s.label}；{s.sockets} 颗{'至强 E ' if s.entry else ' '}CPU；内存 = 槽数 ÷ 2 × {gb}GB DDR{s.ddr}；"
            f"硬盘共 max(2, 盘位 ÷ 4) 块：{disk}；盘位 ≥ 8 配 {raid}。"
            f"模板中位规格 {slots:g} 槽 / {bays:g} 盘位 → {math.ceil(slots / 2)}×{gb}GB、{total} 块盘")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    db = SessionLocal()
    try:
        ctx_before = build_context(db)
        fields = load_fields(db)
        devices = db.query(ServerDevice).order_by(ServerDevice.id).all()
        before = {d.id: ctx_before.compute_device(d) for d in devices}
        old_tid = {d.id: d.template_id for d in devices}

        psort = (db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0) + 1
        for spec in NEW_PARTS:
            if not db.query(ServerPricingPart).filter_by(pn=spec["pn"]).first():
                db.add(ServerPricingPart(sort_order=psort, **spec))
                psort += 1

        supplement = load_supplement()
        plan: Dict[int, Sig] = {}
        skipped: Dict[int, str] = {}
        facts_by_id = {}
        dev_by_id = {d.id: d for d in devices}
        for d in devices:
            tid = (d.template_id or "").strip()
            if tid.startswith(KEEP_PREFIXES):
                continue
            if (d.machine_class or "").strip() in NOT_APPLICABLE_CLASSES | NO_CPU_CLASSES:
                skipped[d.id] = f"{d.machine_class}，不按规格重建模板"
                continue
            fs = fields.get(d.spec_product_id)
            sup = supplement.get(d.id)
            if not fs and not has_structure(sup):
                skipped[d.id] = "规格库无数据，保留原模板"
                continue
            facts = extract(fs) if fs else SpecFacts()
            used = apply_facts(facts, sup) if has_structure(sup) else []
            facts_by_id[d.id] = facts
            confirmed = bool(sup and sup["代际"]) or (bool(fs) and classify(fs)[0] == (d.generation or "").strip())
            sig = signature(d, facts, confirmed)
            if sig is None:
                skipped[d.id] = "规格与库值均缺 CPU 路数或内存代际，保留原模板"
                continue
            if used:
                sig.flags.append("规格补充表：" + "/".join(used))
            plan[d.id] = sig
            for attr, label in (("rack_units", "U数"), ("cpu_sockets", "CPU路数"),
                                ("memory_slots", "内存槽"), ("max_drives", "盘位")):
                v = getattr(facts, attr)
                if v is not None and getattr(d, attr) != v:
                    sig.flags.append(f"{label} {getattr(d, attr)}→{v:g}")
                    setattr(d, attr, v)

        members: Dict[str, List[ServerDevice]] = defaultdict(list)
        sigs: Dict[str, Sig] = {}
        for dev_id, sig in plan.items():
            members[sig.template_id].append(dev_by_id[dev_id])
            sigs[sig.template_id] = sig

        # 规格未取到时库值多为占位值：超出同模板规格值 P10~P90 的清空，计价改用模板中位规格
        for attr, label in (("memory_slots", "内存槽"), ("max_drives", "盘位")):
            for tid, devs in members.items():
                spec_vals = sorted(getattr(d, attr) for d in devs if getattr(facts_by_id[d.id], attr) is not None)
                if len(spec_vals) < 3:
                    continue
                lo, hi = spec_vals[len(spec_vals) // 10], spec_vals[-1 - len(spec_vals) // 10]
                for d in devs:
                    v = getattr(d, attr)
                    if getattr(facts_by_id[d.id], attr) is None and v is not None and not lo <= v <= hi:
                        plan[d.id].flags.append(f"{label}库值 {v:g} 超出同模板规格范围 {lo:g}~{hi:g}，清空→None")
                        setattr(d, attr, None)

        tsort = (db.query(func.max(ServerPricingTemplate.sort_order)).scalar() or 0) + 1
        bsort = (db.query(func.max(ServerPricingBom.sort_order)).scalar() or 0) + 1
        medians = {}
        for tid in sorted(sigs):
            s = sigs[tid]
            ms = [m.memory_slots for m in members[tid] if m.memory_slots]
            ds = [m.max_drives for m in members[tid] if m.max_drives]
            slots = statistics.median_low(ms) if ms else (8 if s.sockets == 1 else 16)
            bays = statistics.median_low(ds) if ds else 8
            medians[tid] = (slots, bays)
            if db.query(ServerPricingTemplate).filter_by(template_id=tid).first():
                continue
            gens = Counter((m.generation or "").strip() for m in members[tid])
            db.add(ServerPricingTemplate(
                sort_order=tsort, template_id=tid, form=s.label, socket=f"{s.sockets}S",
                base_generation=gens.most_common(1)[0][0], evidence="规格推导", unit="台",
                standard_config=config_text(s, slots, bays), base_formula=base_formula(s),
                note=f"{TODAY} 按机型规格归纳（形态 / U 数 / 路数 / 内存代际）；内存、硬盘、RAID 按设备自身"
                     f"内存槽数与硬盘位计量（BOM 数量规则），BOM 数量为模板中位规格兜底值"))
            tsort += 1
            for pn, qty, rule in bom(s, slots, bays):
                db.add(ServerPricingBom(sort_order=bsort, template_id=tid, pn=pn, qty=qty, qty_rule=rule))
                bsort += 1

        moved = []
        for dev_id, sig in plan.items():
            d = dev_by_id[dev_id]
            changes = [f for f in sig.flags if "→" in f]
            if d.template_id != sig.template_id:
                moved.append(f"{d.id} {d.model}：{d.template_id}→{sig.template_id}")
                changes.insert(0, f"模板 {d.template_id}→{sig.template_id}")
                d.template_id = sig.template_id
            if changes:
                note = f"{TODAY} 按规格重归模板：" + "，".join(changes)
                d.correction_note = f"{d.correction_note}；{note}" if d.correction_note else note
        db.flush()

        ctx_after = build_context(db)
        after = {d.id: ctx_after.compute_device(d) for d in devices}

        write_report(args.out, devices, before, after, old_tid, plan, skipped, sigs, members, medians, ctx_after)
        summarize(devices, before, after, plan, skipped, sigs, members)
        print(f"\n本次换模板 {len(moved)} 台" + ("：\n  " + "\n  ".join(moved) if moved else ""))

        if args.apply:
            db.commit()
            print("\n已写库")
        else:
            db.rollback()
            print("\n预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


def _price(res):
    return res["reference_price"] if res["price_status"] == "已计价" else None


def write_report(path, devices, before, after, old_tid, plan, skipped, sigs, members, medians, ctx) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "模板目录"
    ws.append(["模板ID", "形态", "路数", "内存代际", "设备数", "中位内存槽", "中位盘位", "底座公式", "底座",
               "标准配置口径", "原模板来源", "示例机型"])
    for tid in sorted(sigs, key=lambda t: -len(members[t])):
        s = sigs[tid]
        amt = ctx.template_amounts(tid)
        src = Counter(old_tid[m.id] for m in members[tid]).most_common(4)
        eg = "；".join(f"{m.manufacturer.split('/')[0]} {m.model}" for m in members[tid][:6])
        ws.append([tid, s.label, s.sockets, f"DDR{s.ddr}", len(members[tid]), medians[tid][0], medians[tid][1],
                   base_formula(s), amt.base if amt else None, config_text(s, *medians[tid]),
                   "；".join(f"{t}×{n}" for t, n in src), eg])

    ws2 = wb.create_sheet("设备归属")
    ws2.append(["ID", "厂商", "型号", "代际", "原模板", "新模板", "内存槽", "盘位", "原内存(元)", "新内存(元)",
                "原硬盘+RAID(元)", "新硬盘+RAID(元)", "原参考价", "新参考价", "新/原", "数据说明", "状态"])
    for d in devices:
        b, a = before[d.id], after[d.id]
        pb, pa = _price(b), _price(a)
        if d.id in plan:
            s = plan[d.id]
            ws2.append([d.id, d.manufacturer, d.model, d.generation, old_tid[d.id], d.template_id,
                        d.memory_slots, d.max_drives,
                        round(b["memory_price"] or 0), round(a["memory_price"] or 0),
                        round((b["disk_price"] or 0) + (b["raid_price"] or 0)),
                        round((a["disk_price"] or 0) + (a["raid_price"] or 0)),
                        pb, pa, round(pa / pb, 2) if pa and pb else None, "；".join(s.flags) or None,
                        a["price_status"]])
        elif d.id in skipped:
            ws2.append([d.id, d.manufacturer, d.model, d.generation, old_tid[d.id], d.template_id,
                        d.memory_slots, d.max_drives, None, None, None, None, pb, pa, None, skipped[d.id],
                        "待补规格"])
    for sheet in (ws, ws2):
        for c in sheet[1]:
            c.font = Font(bold=True)
        sheet.freeze_panes = "B2"
    for col, w in zip("ABCDEFGHIJKL", [18, 20, 6, 9, 8, 10, 9, 24, 9, 90, 40, 80]):
        ws.column_dimensions[col].width = w
    for col, w in zip("ABCDEFGHIJKLMNOPQ", [7, 18, 26, 8, 14, 16, 7, 7, 10, 10, 12, 12, 10, 10, 7, 60, 10]):
        ws2.column_dimensions[col].width = w
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    print(f"已输出 {path}")


def summarize(devices, before, after, plan, skipped, sigs, members) -> None:
    moved = [d for d in devices if d.id in plan]
    pairs = [(d, _price(after[d.id]) / _price(before[d.id])) for d in moved
             if _price(after[d.id]) and _price(before[d.id])]
    ratios = [r for _, r in pairs]
    manual = [d for d in moved if after[d.id]["price_status"] != "已计价"]
    sizes = Counter(len(v) for v in members.values())
    print(f"重归模板 {len(moved)} 台，结构模板 {len(sigs)} 个（1 台的 {sizes[1]} 个，≥10 台的 "
          f"{sum(1 for v in members.values() if len(v) >= 10)} 个）；保留原模板 {len(skipped)} 台（待补规格）")
    if ratios:
        qs = statistics.quantiles(ratios, n=10)
        print(f"新/原参考价：中位 {statistics.median(ratios):.2f}，P10 {qs[0]:.2f}，P90 {qs[-1]:.2f}")
    if manual:
        reasons = Counter(after[d.id]["price_basis"] for d in manual)
        print(f"需人工定价 {len(manual)} 台：{dict(reasons.most_common(8))}")
    by_ddr = defaultdict(list)
    for d, r in pairs:
        by_ddr[plan[d.id].ddr].append(r)
    for k in sorted(by_ddr):
        print(f"  DDR{k}：{len(by_ddr[k])} 台，新/原中位 {statistics.median(by_ddr[k]):.2f}")
    flags = Counter(f.split(" ")[0] if "→" in f else f for d in moved for f in plan[d.id].flags)
    print("数据说明：", dict(flags.most_common(12)))
    print("最大的模板：", [(t, len(v)) for t, v in sorted(members.items(), key=lambda x: -len(x[1]))[:12]])


if __name__ == "__main__":
    main()

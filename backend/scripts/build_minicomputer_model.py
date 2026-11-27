"""小型机定价模型（D-062，现价口径，2026-11-18 按用户确认）。

取代原专属平台模板 T-PLT-<平台>-<路数>S（平台基准价 × 路数系数，不分代际）：
- 每个型号按 app/server_pricing/minicomputer.py 推定平台、代际、级别、标准配置路数；
- 模板 T-MINI-<平台>-<级别><路数>S-<内存代>：底座 = 级别底座 × 平台系数（刀片按刀片单元计），
  CPU 对照按「平台路数 × 代际」指向处理器部件 CPU-MINI-<代际>（现价），BOM 为同代内存（内存半槽）与 2 块硬盘；
- 容错服务器的处理器取 x86 同代际标准档 CPU，颗数为每侧路数 × 2；HMC 按固定价模板 T-MINI-HMC；
- 库内 31 台（类别由「专属平台」改为「小型机」，2026-11-20）改挂新模板，代际依据记「补采核实」（采集包 5 处理器原文）；
  2026-11-20 由 restore_minicomputers.py 恢复入库的 445 台代际依据为「官方型号规则」，本脚本不改依据，也不再算作移出型号；
- 原 T-PLT 模板与 P_PLT_* / K_PLT_* 参数不再被引用时删除；
- 满配工作簿「小型机」表中已移出设备库的型号只做试算，不入库（D-062：确认模型后再决定是否恢复）。

参数、处理器部件首次建立时写入初值与依据，已存在则不覆盖（可在界面改）；--recalibrate 按模型定义覆盖
（2026-11-20 按采集包 6 初步校准：停产二手 / 在售新品分口径，见 minicomputer.py）。输出试算工作簿
pilot/小型机定价模型/小型机试算_20261120_校准.xlsx（含采集样本对照）。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/build_minicomputer_model.py [--recalibrate] [--apply]
"""
from __future__ import annotations

import argparse
import statistics
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import openpyxl  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Font  # noqa: E402
from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (ServerDevice, ServerPricingBom, ServerPricingCpuMap,  # noqa: E402
                                       ServerPricingParam, ServerPricingPart, ServerPricingTemplate)
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.engine import NO_CPU_SOCKET, PROVISIONAL_EVIDENCE, QTY_RULE_MEM  # noqa: E402
from app.server_pricing.minicomputer import (CPU_ESTIMATES, CPU_FORMULAS, GENERATIONS, HMC_TEMPLATE,  # noqa: E402
                                             IN_SALE_GENS, LAUNCH_GENS, LEVEL_NAME, MEMORY_BOM, NEW_MEM, OEM_PARTS,
                                             PARAMS, PLATFORM_NAME, SECTION, TEMPLATE_PREFIX, MiniClass,
                                             base_formula, blade_units, classify, cpu_socket, machine_class,
                                             memory_gen)

TODAY = "2026-11-20"
ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "pilot" / "主机设备-满配-新版.xlsx"
OUT = ROOT / "pilot" / "小型机定价模型" / "小型机试算_20261120_校准.xlsx"
GEN_BASIS = "补采核实"
GEN_BASES_KEPT = {GEN_BASIS, "官方型号规则"}
TIER = "标准"


def cpu_pn(generation: str) -> str:
    return f"CPU-MINI-{generation}"


def load_removed():
    wb = openpyxl.load_workbook(WORKBOOK, read_only=True)
    rows = []
    for r in list(wb["小型机"].iter_rows(values_only=True))[1:]:
        if not r[0]:
            continue
        price = None
        try:
            price = float(r[5]) if r[5] not in (None, "") else None
        except ValueError:
            pass
        rows.append({"standard_id": r[0], "manufacturer": r[1], "series": r[2], "model": r[3], "original_price": price,
                     "platform_hint": r[6]})
    return rows


def ensure_params(db, force: bool):
    """建参数；force 时按模型定义覆盖已有参数的值、公式与依据（--recalibrate）。"""
    order = (db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0) + 1
    if not db.query(ServerPricingParam).filter_by(is_section=True, section=SECTION).first():
        db.add(ServerPricingParam(sort_order=order, is_section=True, section=SECTION))
        order += 1
    for name, (label, value, formula, note) in PARAMS.items():
        p = db.query(ServerPricingParam).filter_by(name=name).first()
        if p is None:
            db.add(ServerPricingParam(sort_order=order, is_section=False, section=SECTION, name=name, label=label,
                                      value=value, formula=formula, note=f"{TODAY} {note}"))
            order += 1
            print(f"参数 新建 {name}（{label}）= {formula or value}")
        elif force and (p.value != value or (p.formula or None) != formula or p.label != label):
            print(f"参数 校准 {name}：{p.formula or p.value} → {formula or value}")
            p.label, p.value, p.formula, p.note = label, value, formula, f"{TODAY} {note}"


def _part(db, pn, part_class, desc, value, formula, source, order, force):
    p = db.query(ServerPricingPart).filter_by(pn=pn).first()
    if p is None:
        db.add(ServerPricingPart(sort_order=order, pn=pn, part_class=part_class, description=desc, price_value=value,
                                 price_formula=formula, price_type="参数推算", price_nature="推算", price_source=source,
                                 price_date=TODAY))
        print(f"部件 新建 {pn} = {formula or value}")
        return 1
    if force and (p.price_value != value or (p.price_formula or None) != formula):
        print(f"部件 校准 {pn}：{p.price_formula or p.price_value} → {formula or value}")
        p.price_value, p.price_formula, p.price_source, p.price_date = value, formula, source, TODAY
        p.description = desc
    return 0


def ensure_parts(db, gens, force: bool):
    order = (db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0) + 1
    for g in sorted(gens):
        if g not in GENERATIONS:
            continue
        plat, desc, price, _ = GENERATIONS[g]
        formula, source = CPU_FORMULAS.get(g, (None, None))
        scope = ("在售新品口径" if g in IN_SALE_GENS else "上市价口径" if g in LAUNCH_GENS else "停产二手口径")
        source = source or CPU_ESTIMATES.get(g) or "推算待校准：二手 / 翻新市场处理器（模块）现价粗估，待小型机参考价采集校准"
        order += _part(db, cpu_pn(g), "CPU", f"{PLATFORM_NAME[plat]}处理器（{desc}），每颗 / 每个处理器模块，{scope}",
                       price, formula, source, order, force)
    for pn, (cls, desc, value, formula, source) in OEM_PARTS.items():
        order += _part(db, pn, cls, desc, value, formula, f"推算待校准：{source}", order, force)


def ensure_templates(db, classes):
    """classes：去重后的 (平台, 级别, 路数, 代际) 组合；返回新建模板数。"""
    x86_std = {m.generation: m.pn for m in db.query(ServerPricingCpuMap).filter_by(socket="2S", tier=TIER)}
    t_order = (db.query(func.max(ServerPricingTemplate.sort_order)).scalar() or 0) + 1
    c_order = (db.query(func.max(ServerPricingCpuMap.sort_order)).scalar() or 0) + 1
    b_order = (db.query(func.max(ServerPricingBom.sort_order)).scalar() or 0) + 1
    created = 0
    existing = {t for (t,) in db.query(ServerPricingTemplate.template_id)}
    maps = {(m.socket, m.generation, m.tier) for m in db.query(ServerPricingCpuMap)}
    for plat, level, sockets, gen in sorted(classes):
        mem = memory_gen(plat, gen)
        tid = f"{TEMPLATE_PREFIX}{plat}-{level}{sockets}S-{mem}"
        sock = cpu_socket(plat, sockets)
        qty = sockets * 2 if plat == "FT" else sockets
        pn = x86_std.get(gen) if plat == "FT" else cpu_pn(gen)
        if pn and (sock, gen, TIER) not in maps:
            db.add(ServerPricingCpuMap(sort_order=c_order, socket=sock, generation=gen, tier=TIER, pn=pn, qty=qty))
            maps.add((sock, gen, TIER))
            c_order += 1
        if tid in existing:
            continue
        existing.add(tid)
        mem_pn, per_socket, disk_pn, disks = MEMORY_BOM[mem]
        units = f"，{blade_units(sockets)} 个刀片单元" if level == "B" else ""
        cpu_desc = f"x86 同代际标准档 CPU × {qty}（双机冗余，每侧 {sockets} 路）" if plat == "FT" else f"处理器 × {qty}"
        new = mem == NEW_MEM
        mem_desc = "原厂内存 32GB" if new else f"{mem} 内存"
        db.add(ServerPricingTemplate(
            sort_order=t_order, template_id=tid,
            form=f"{PLATFORM_NAME[plat]} {LEVEL_NAME[level]} {sockets} 路" + ("（在售新品）" if new else ""),
            socket=sock, evidence=PROVISIONAL_EVIDENCE, base_formula=base_formula(plat, level, sockets, mem),
            standard_config=f"{cpu_desc}；{mem_desc}（有槽数按半槽，否则每路 {per_socket} 条）；硬盘 {disks} 块{units}",
            note=f"{TODAY} 新建（小型机定价模型 D-062）"))
        t_order += 1
        for bpn, bqty, rule in ((mem_pn, per_socket * qty, QTY_RULE_MEM), (disk_pn, disks, None)):
            db.add(ServerPricingBom(sort_order=b_order, template_id=tid, pn=bpn, qty=bqty, qty_rule=rule))
            b_order += 1
        created += 1
        print(f"模板 {tid}：底座 {base_formula(plat, level, sockets)}，CPU {pn} × {qty}")
    if not db.query(ServerPricingTemplate).filter_by(template_id=HMC_TEMPLATE).first():
        db.add(ServerPricingTemplate(sort_order=t_order, template_id=HMC_TEMPLATE, form="HMC 管理控制台",
                                     socket=NO_CPU_SOCKET, evidence=PROVISIONAL_EVIDENCE, base_formula="=ROUND(P_MINI_HMC,0)",
                                     standard_config="IBM HMC 硬件管理控制台整机，按固定价",
                                     note=f"{TODAY} 新建（小型机定价模型 D-062）"))
        created += 1
        print(f"模板 {HMC_TEMPLATE}：底座 =ROUND(P_MINI_HMC,0)")
    return created


def drop_old_platform(db):
    used = {t for (t,) in db.query(ServerDevice.template_id).filter(ServerDevice.template_id.like("T-PLT-%"))}
    gone = []
    for t in db.query(ServerPricingTemplate).filter(ServerPricingTemplate.template_id.like("T-PLT-%")).all():
        if t.template_id in used:
            continue
        db.query(ServerPricingBom).filter_by(template_id=t.template_id).delete()
        db.delete(t)
        gone.append(t.template_id)
    db.flush()
    formulas = " ".join((t.base_formula or "") for t in db.query(ServerPricingTemplate).all()).upper()
    for p in db.query(ServerPricingParam).filter(
            (ServerPricingParam.name.like("P_PLT_%")) | (ServerPricingParam.name.like("K_PLT_%"))).all():
        if p.name.upper() not in formulas:
            db.delete(p)
            gone.append(p.name)
    return gone


def drop_unused_mini_templates(db, needed) -> list:
    used = {t for (t,) in db.query(ServerDevice.template_id).filter(ServerDevice.template_id.like(f"{TEMPLATE_PREFIX}%"))}
    gone = []
    for t in db.query(ServerPricingTemplate).filter(ServerPricingTemplate.template_id.like(f"{TEMPLATE_PREFIX}%")).all():
        if t.template_id in needed or t.template_id in used:
            continue
        db.query(ServerPricingBom).filter_by(template_id=t.template_id).delete()
        db.delete(t)
        gone.append(t.template_id)
    return gone


HP, IBM, FJ, SUN = "惠普&慧与/HP&HPE", "国际商业机器/IBM", "富士通/Fujitsu", "甲骨文&SUN/ORACLE&SUN"
# 采集包 6 的价格样本：(编号, 说明, 原币种, 原币价, 折算系数, 对比对象：处理器 PN 或 (厂商, 系列, 型号))
POINTS = [
    ("C01", "POWER7 8 核处理器模块，美国翻新 3 条中位", "USD", 159.95, "K_MINI_USED", "CPU-MINI-P7"),
    ("C04", "Power10 12 核处理器 #EPGG，IBM 2022 目录价", "USD", 3999, "K_MINI_LIST", "CPU-MINI-P10"),
    ("C13", "安腾 9560 套件，美国翻新 2 条均值", "USD", 2245, "K_MINI_USED", "CPU-MINI-IT95"),
    ("C14", "安腾 9760 套件，美国翻新 1 条", "USD", 5495, "K_MINI_USED", "CPU-MINI-IT97"),
    ("M010", "BL860c i4（2 颗 9560、128GB、2×146GB），美国翻新", "USD", 5895, "K_MINI_USED", (HP, "Integrity", "BL860C i4")),
    ("M017", "rx2800 i4（2 颗 9560、32GB、2×146GB），美国翻新", "USD", 15995, "K_MINI_USED", (HP, "Integrity", "RX2800 i4")),
    ("M017", "rx2800 i4 Grade B（1 颗 9560、16GB、无硬盘），美国翻新", "USD", 8005, "K_MINI_USED",
     (HP, "Integrity", "RX2800 i4")),
    ("M018", "rx2800 i6（1 颗 9740、16GB、无硬盘），美国翻新", "USD", 9995, "K_MINI_USED", (HP, "Integrity", "rx2800 i6")),
    ("M026", "S1014（单路 4 核、128GB、4×800GB），IBM 2022 目录价", "USD", 25693, "K_MINI_LIST", (IBM, "Power", "9105-41B")),
    ("M030", "S1022（双路 24 核、768GB、4×800GB），IBM 2022 目录价", "USD", 108288, "K_MINI_LIST", (IBM, "Power", "9105-22A")),
    ("M040", "SPARC M10-1（8 核、128GB、无硬盘），美国翻新", "USD", 2499.99, "K_MINI_USED", (FJ, "SPARC", "SPARC M10-1")),
    ("M042", "SPARC T7-1（32 核、128GB、2×600GB），美国翻新", "USD", 8113, "K_MINI_USED", (SUN, "SPARC", "T7-1")),
    ("M043", "SPARC T8-1 空配（1 颗 M8，无内存硬盘），CDW.ca", "CAD", 103059.99, "K_MINI_LIST", (SUN, "SPARC", "T8-1")),
    ("M048", "SPARC T8-2 空配（2 颗 M8，无内存硬盘），CDW.ca", "CAD", 278028.99, "K_MINI_LIST", (SUN, "SPARC", "T8-2")),
]


def point_rows(ctx):
    rows = []
    for code, desc, cur, amount, factor, target in POINTS:
        fx = ctx.symbol("FX_USD" if cur == "USD" else "FX_CAD")
        cny = round(amount * fx * ctx.symbol("K_VAT") * ctx.symbol(factor))
        if isinstance(target, str):
            model, tid, price = target, None, ctx.part_price(target)
        else:
            m = classify(*target)
            row = {"standard_id": None, "manufacturer": target[0], "model": target[2], "original_price": None}
            res = ctx.compute_device(fake_device(row, m))
            model, tid, price = target[2], m.template_id, res.get("reference_price")
        rows.append([code, desc, cur, amount, factor, cny, model, tid, price, round(price / cny, 2) if price else None])
    return rows


def fake_device(row, m: MiniClass):
    return SimpleNamespace(
        id=None, standard_id=row["standard_id"], manufacturer=row["manufacturer"], model=row["model"], alias=None,
        machine_class=machine_class(m), template_id=m.template_id, generation=m.generation or "通用", tier=TIER,
        cpu_sockets=m.sockets, memory_slots=None, max_drives=None, original_price=row["original_price"],
        generation_basis=GEN_BASIS, date_basis=None, eos_date=None, eosl_date=None, release_date=None)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    ap.add_argument("--recalibrate", action="store_true",
                    help="按模型定义覆盖已有的小型机参数、处理器与原厂部件单价（默认已有的不覆盖）")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        in_lib = {s for (s,) in db.query(ServerDevice.standard_id).all()}
        removed = [r for r in load_removed() if r["standard_id"] not in in_lib]
        ctx0 = build_context(db)
        lib = db.query(ServerDevice).filter(
            (ServerDevice.template_id.like("T-PLT-%")) | (ServerDevice.template_id.like(f"{TEMPLATE_PREFIX}%"))).all()
        before = {d.id: ctx0.compute_device(d) for d in lib}
        lib_cls = {d.id: classify(d.manufacturer, d.series, d.model) for d in lib}
        rem_cls = [(r, classify(r["manufacturer"], r["series"], r["model"])) for r in removed]
        bad = [(d.id, d.model, m.basis) for d in lib if (m := lib_cls[d.id]).template_id is None]
        if bad:
            raise SystemExit(f"库内型号推定失败：{bad}")

        minis = [m for m in list(lib_cls.values()) + [m for _, m in rem_cls] if m.kind == "小型机" and m.template_id]
        ensure_params(db, args.recalibrate)
        ensure_parts(db, {m.generation for m in minis}, args.recalibrate)
        db.flush()
        created = ensure_templates(db, {(m.platform, m.level, m.sockets, m.generation) for m in minis})
        db.flush()

        changed = 0
        for d in lib:
            m = lib_cls[d.id]
            target = {"template_id": m.template_id, "generation": m.generation or "通用",
                      "cpu_sockets": float(m.sockets) if m.sockets else None, "machine_class": machine_class(m)}
            if d.generation_basis not in GEN_BASES_KEPT:
                target["generation_basis"] = GEN_BASIS
            diff = [(k, getattr(d, k), v) for k, v in target.items() if getattr(d, k) != v]
            if not diff:
                continue
            for k, _, v in diff:
                setattr(d, k, v)
            change = "，".join(f"{k} {o}→{v}" for k, o, v in diff)
            d.correction_note = "；".join(x for x in [d.correction_note, f"{TODAY} 小型机定价模型：{change}（{m.basis}）"] if x)
            changed += 1
        db.flush()
        gone = drop_old_platform(db)
        db.flush()
        gone += drop_unused_mini_templates(db, {m.template_id for m in minis} | {HMC_TEMPLATE})
        db.flush()
        print(f"\n新建模板 {created} 个；库内改挂 {changed} 台；删除不再使用的模板 / 参数 {len(gone)} 个：{'、'.join(gone)}")

        ctx = build_context(db)
        lib_rows = []
        for d in lib:
            b, a = before[d.id], ctx.compute_device(d, with_lines=False)
            lib_rows.append((d, lib_cls[d.id], b, a))
        moved = [x for x in lib_rows if x[2].get("reference_price") != x[3].get("reference_price")]
        print(f"\n库内 {len(lib_rows)} 台，价格变化 {len(moved)} 台（改前价 → 新模型价）：")
        for d, m, b, a in sorted(moved, key=lambda x: (x[1].platform or "", x[1].generation or "", x[0].model)):
            print(f"  {d.id:>5} {d.model[:24]:<24} {m.generation or '-':<5}{m.level or '-'}{m.sockets or 0} {d.template_id:<22} "
                  f"{b.get('reference_price') or 0:>10,.0f} → {a.get('reference_price') or 0:>10,.0f}  "
                  f"原价 {d.original_price or 0:>10,.0f}  {a['price_status']} {a['confidence']}")

        rem_rows = []
        for r, m in rem_cls:
            res = ctx.compute_device(fake_device(r, m)) if m.template_id else None
            rem_rows.append((r, m, res))
        kinds = Counter(m.kind for _, m in rem_cls)
        priced = [(r, m, res) for r, m, res in rem_rows if res and res["price_status"] == "已计价"]
        print(f"\n移出型号 {len(removed)} 个：{dict(kinds)}；试算已计价 {len(priced)} 个")
        by_plat = {}
        for r, m, res in priced:
            if m.kind == "小型机":
                by_plat.setdefault((m.platform, m.level), []).append(res["reference_price"])
        for (p, lv), vals in sorted(by_plat.items()):
            print(f"  {PLATFORM_NAME[p]} {LEVEL_NAME[lv]}：{len(vals)} 个，中位 {statistics.median(vals):,.0f}，"
                  f"范围 {min(vals):,.0f} ~ {max(vals):,.0f}")
        unpriced = [(r["model"], m.kind, res["price_basis"] if res else m.basis) for r, m, res in rem_rows
                    if m.kind != "x86" and (res is None or res["price_status"] != "已计价")]
        if unpriced:
            print(f"  未计价：{unpriced}")

        points = point_rows(ctx)
        print("\n采集样本对照（折人民币含税 → 模型价）：")
        for code, desc, *_rest, cny, _m, _t, price, ratio in points:
            print(f"  {code:<5} {desc[:40]:<40} {cny:>10,.0f} → {price or 0:>10,.0f}  {ratio}")
        write_report(db, ctx, lib_rows, rem_rows, points)
        if args.apply:
            db.commit()
            print("\n已写库")
        else:
            db.rollback()
            print("\n预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


def write_report(db, ctx, lib_rows, rem_rows, points) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    bold = Font(bold=True)

    def sheet(title, header):
        ws = wb.create_sheet(title)
        ws.append(header)
        for c in ws[1]:
            c.font = bold
        ws.freeze_panes = "A2"
        return ws

    wb.remove(wb.active)
    ws = sheet("库内设备", ["ID", "标准ID", "厂商", "型号", "平台", "代际", "级别", "路数", "新模板", "改前价",
                          "新模型价", "可信等级", "原整机价", "新 / 原整机价", "底座", "CPU 小计", "内存", "硬盘", "推定依据"])
    for d, m, b, a in lib_rows:
        ratio = round(a["reference_price"] / d.original_price, 2) if a.get("reference_price") and d.original_price else None
        ws.append([d.id, d.standard_id, d.manufacturer, d.model, PLATFORM_NAME.get(m.platform, m.kind), GENERATIONS.get(
            m.generation, (None, m.generation))[1], LEVEL_NAME.get(m.level), m.sockets, d.template_id, b.get("reference_price"),
            a.get("reference_price"), a.get("confidence"), d.original_price, ratio, a.get("base_price"),
            a.get("cpu_subtotal"), a.get("memory_price"), a.get("disk_price"), m.basis])
    ws = sheet("移出型号试算", ["标准ID", "厂商", "系列", "型号", "原表平台", "判定", "平台", "代际", "级别", "路数", "模板",
                             "原表价", "新模型价", "新 / 原表价", "底座", "CPU 小计", "内存", "硬盘", "推定依据"])
    for r, m, res in rem_rows:
        ok = res is not None and res["price_status"] == "已计价"
        price = res["reference_price"] if ok else None
        ratio = round(price / r["original_price"], 2) if price and r["original_price"] else None
        ws.append([r["standard_id"], r["manufacturer"], r["series"], r["model"], r["platform_hint"], m.kind,
                   PLATFORM_NAME.get(m.platform), GENERATIONS.get(m.generation, (None, m.generation))[1] if m.generation else None,
                   LEVEL_NAME.get(m.level), m.sockets, m.template_id, r["original_price"], price, ratio,
                   res.get("base_price") if ok else None, res.get("cpu_subtotal") if ok else None,
                   res.get("memory_price") if ok else None, res.get("disk_price") if ok else None, m.basis])
    ws = sheet("采集对照", ["编号", "样本", "原币种", "原币价", "折算系数", "折人民币含税", "对比对象", "模板",
                          "模型价", "模型 / 样本"])
    for r in points:
        ws.append(r)
    ws = sheet("参数", ["名称", "说明", "公式", "当前值", "依据"])
    for name, (label, _value, _formula, note) in PARAMS.items():
        p = db.query(ServerPricingParam).filter_by(name=name).first()
        ws.append([name, label, p.formula if p else None, ctx.symbol(name), note])
    ws = sheet("处理器现价", ["部件", "平台", "代际", "说明", "口径", "公式", "现价（元 / 颗）", "依据"])
    for g, (plat, desc, _price, _mem) in GENERATIONS.items():
        part = db.query(ServerPricingPart).filter_by(pn=cpu_pn(g)).first()
        ws.append([cpu_pn(g), PLATFORM_NAME[plat], g, desc, "在售新品" if g in IN_SALE_GENS else "停产二手",
                   part.price_formula if part else None, ctx.part_price(cpu_pn(g)), part.price_source if part else None])
    for pn in OEM_PARTS:
        part = db.query(ServerPricingPart).filter_by(pn=pn).first()
        ws.append([pn, None, None, part.description if part else None, "在售新品", part.price_formula if part else None,
                   ctx.part_price(pn), part.price_source if part else None])
    for w in wb.worksheets:
        for col in w.columns:
            w.column_dimensions[col[0].column_letter].width = min(48, max(8, max(len(str(c.value or "")) for c in col) + 2))
    wb.save(OUT)
    print(f"试算工作簿：{OUT}")


if __name__ == "__main__":
    main()

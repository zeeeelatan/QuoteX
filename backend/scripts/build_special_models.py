"""机框 / 刀箱、小型机建模（2026-11-18，按用户确认）。

原先这两类整体标「需人工定价」。按实际品类拆开，能套用现有模型的直接建模板，不能套用的建专属平台模板：
- 刀片机箱（空箱）：无 CPU 模板 T-CH-BL-S / M / L，按刀片槽位分小（≤8）/ 中（10~16）/ 大（>16 或可组合架构）三档；
- 多节点高密机箱：无 CPU 模板 T-CH-MN-2U / 4U / 6U，2U 取现有机框锚价 P_FRAME（联想 D2），4U / 6U 乘形态系数；
- JBOD / 存储扩展柜：T-JBOD-<盘位>，底座 = P_JBOD_BASE + 盘位 × P_JBOD_BAY；双扩展器在型号配置里「新增」一块扩展器；
- 其他空机箱 / 扩展柜：T-CH-EMPTY；
- 误归类的刀片服务器：改回刀片模板；
- x86 高端多路（华为 KunLun）：改回多路模板，三十二路新建 T-R5-32S-D4 与 K_32S；
- Power / 安腾 / SPARC / Alpha 小型机与 Stratus 容错机：原专属平台模板 T-PLT-* 已由小型机定价模型（D-062，
  scripts/build_minicomputer_model.py）取代，本脚本不再处理。
采集包 5 回来后（2026-11-18）按核实结果修正：B5000 / TC4600 系列改 4U 多节点机箱，刀片机箱按槽位重新分档，
5 台 JBOD 改正盘位，浪潮 NF600 归中型刀片机箱，曙光 EP 系列归 x86 四路 / 八路模板，昆仑 G5680 V2 与 Atlas 800 9000
归昇腾训练模板。

新增参数首次建立时按库内原价中位推算并写明依据，已存在则不覆盖（可在界面改）；新模板证据口径为「推算待校准」，
引擎对这类模板给出警告、可信等级标 D，待采集包 5（机框 / 小型机参考价）回来后校准。可重复运行。

默认只预览，加 --apply 写库。用法（在 backend 目录）：
    venv/bin/python scripts/build_special_models.py [--apply]
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (ServerDevice, ServerDeviceAdjustment, ServerPricingBom,  # noqa: E402
                                       ServerPricingCpuMap, ServerPricingParam, ServerPricingPart,
                                       ServerPricingTemplate)
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.engine import NO_CPU_KEY, NO_CPU_SOCKET, PROVISIONAL_EVIDENCE  # noqa: E402

TODAY = "2026-11-18"
SECTION = "专属模板底座（机箱 / 专属平台，推算待校准）"
EXP_PN = "EXP-JBOD-SAS"

CLS_BLADE_CH, CLS_MN_CH, CLS_JBOD, CLS_EMPTY = "刀片机箱", "多节点机箱", "存储扩展柜", "其他机箱"

# ---- 设备归属：id → (类别, 模板, 路数, 说明)
BL_S = (2466, 2465, 2463, 2461, 2462, 893, 2438, 2439, 1507, 2482, 1505, 2480)
BL_L = (813, 814, 2474, 1982, 2161, 2162, 2163, 2164, 2204, 2205, 2206, 2207, 1667, 1668)
BL_M = (2440, 2441, 2442, 2443, 2444, 2445, 2446, 2447, 2453, 2454, 2455, 2464, 2467, 2468,
        2469, 2470, 2471, 2472, 2473, 2476, 1423, 1424, 2477, 2478, 1504, 1506, 2481, 1599, 2484, 2485,
        2490, 2491, 2492, 1666, 2493, 1981, 1983, 1989, 2494, 2157, 2158, 2159,
        2160, 2201, 2202, 2203, 2436, 2437, 1796)
MN = {**{i: "2U" for i in (1242, 1245, 1254, 2475, 904, 911, 819, 820, 821, 2432, 2435, 2448, 2449, 2450)},
      **{i: "4U" for i in (2451, 2452, 1664, 2457, 2458, 2459, 2460, 2486, 2487, 2488, 2489)},
      **{i: "6U" for i in (2434, 2433)}}
# JBOD：id → (盘位, 扩展器数)
JBOD = {2496: (24, 1), 2497: (24, 2), 2498: (72, 1), 2499: (72, 2), 2500: (44, 1), 2501: (44, 2), 2502: (90, 2),
        2503: (60, 1), 2504: (60, 2), 2505: (90, 1), 2506: (90, 2), 2507: (60, 2), 2508: (12, 1), 2509: (12, 2),
        2510: (24, 1), 2511: (16, 1), 2512: (16, 2), 2513: (24, 1), 2514: (24, 2), 2515: (24, 2), 2516: (16, 2),
        2517: (24, 2)}
EMPTY = (2495, 2015, 2518)
BLADE_SERVERS = {2479: ("T-BL-2S-D3", 2, "SNB", "日立 Compute Blade 520H A1 为双路至强 E5-2600 刀片"),
                 2483: ("T-BL-2S-D3", 2, "SNB", "日立 Compute Blade 520A A1 为双路至强刀片"),
                 2456: ("T-BL-1S-D2", 1, "OLD", "IBM BladeCenter HC10 为单路工作站刀片")}
MULTI_X86 = {445: ("T-R5-16S-D4", 16, "华为 KunLun 9016：十六路至强"), 446: ("T-R5-32S-D4", 32, "华为 KunLun 9032：三十二路至强")}
# 内存槽：每路 24 个 DIMM（库内原值 4 为录入错误）
MULTI_X86_SLOTS = {445: 384, 446: 768}
# 采集包 5 核实后归入现有模板：id → (类别, 模板, 路数, 说明)
RECLASSIFIED = {
    # 高度未核实，模板形态沿用库内 U 数，与 rebuild_spec_templates 一致
    1545: ("多路(4/8路)", "T-R2-4S-D2", 4, "曙光 EP430-GFX 与 EP450 同平台，四路 AMD Opteron 8000"),
    1546: ("多路(4/8路)", "T-R2-4S-D2", 4, "曙光 EP450-GF 为四路 AMD Opteron 8000 x86"),
    1547: ("多路(4/8路)", "T-R2-4S-D2", 4, "曙光 EP450-GF2 为四路 AMD Opteron 8000 x86"),
    1548: ("多路(4/8路)", "T-R2-8S-D2", 8, "曙光 EP850-GF 为八路 AMD Opteron 8000 x86"),
    1549: ("多路(4/8路)", "T-R2-8S-D2", 8, "曙光 EP850-GF2 为八路 AMD Opteron 8000 x86"),
    1515: ("非x86", "T-NPU-TRAIN", 4, "昆仑 G5680 V2 为 4 颗鲲鹏 920 + 8 张昇腾 910 训练机"),
    389: ("非x86", "T-NPU-TRAIN", 4, "Atlas 800 9000 为 4 颗鲲鹏 920 + 8 张昇腾 910 训练机，与 G5680 V2 同类"),
}
NOTES = {2490: "TC5600I 核实为天蝎 2.5 整机柜平台（最多 80 计算节点，C 级来源），暂按中型刀片机箱计价"}


def median(xs):
    xs = [x for x in xs if x]
    return statistics.median(xs) if xs else None


def fit_jbod(db):
    """单扩展器 JBOD 的库内原价对盘位做最小二乘：价格 = 底座 + 盘位 × 每盘位价。"""
    pts = [(JBOD[d.id][0], d.original_price) for d in db.query(ServerDevice).filter(ServerDevice.id.in_(JBOD))
           if JBOD[d.id][1] == 1 and d.original_price]
    n = len(pts)
    mx, my = sum(x for x, _ in pts) / n, sum(y for _, y in pts) / n
    b = sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x, _ in pts)
    pairs = [(a.original_price, b2.original_price) for a in db.query(ServerDevice).filter(ServerDevice.id.in_(JBOD))
             for b2 in db.query(ServerDevice).filter(ServerDevice.id.in_(JBOD))
             if JBOD[a.id][1] == 1 and JBOD[b2.id][1] == 2 and JBOD[a.id][0] == JBOD[b2.id][0]
             and (a.model or "")[:-12] == (b2.model or "")[:-12]]
    exp = median([y - x for x, y in pairs if y and x and y > x])
    return round(my - b * mx, -2), round(b), round(exp or 3000, -2), n, len(pairs)


def build_params(db):
    price = {d.id: d.original_price for d in db.query(ServerDevice).all()}
    base, bay, exp, n1, n2 = fit_jbod(db)
    mid = round(median([price.get(i) for i in BL_M]), -3)
    params = [
        ("P_CH_BL_M", "刀片机箱（10~16 槽）", mid, None,
         f"推算待校准：库内 {len(BL_M)} 台中型刀片机箱（c7000、M1000e、E9000、BladeCenter H 等）原价中位"),
        ("K_CH_BL_S", "小型刀片机箱 / 中型", 0.6, None,
         "推算待校准：≤8 槽机箱（c3000、UCS 5108、BladeCenter S）÷ 16 槽机箱；槽位减半、电源风扇管理模块固定成本不减半"),
        ("K_CH_BL_L", "大型 / 可组合刀片机箱 / 中型", 1.5, None,
         "推算待校准：>16 槽或可组合架构（BX900、Synergy 12000、SBE-820）÷ 16 槽机箱"),
        ("K_CH_MN_4U", "4U 多节点机箱 / 2U", 1.5, None, "推算待校准：4U 8 节点机箱 ÷ 2U 4 节点机箱（P_FRAME）"),
        ("K_CH_MN_6U", "6U 多节点机箱 / 2U", 2.5, None, "推算待校准：6U 12 节点机箱 ÷ 2U 4 节点机箱（P_FRAME）"),
        ("P_JBOD_BASE", "JBOD 底座", base, None,
         f"推算待校准：库内 {n1} 台单扩展器 JBOD 原价对盘位的线性拟合截距"),
        ("P_JBOD_BAY", "JBOD 每盘位", bay, None, f"推算待校准：同上拟合的斜率（元 / 盘位）"),
        ("P_CH_EMPTY", "空机箱 / 扩展柜", round(median([price.get(i) for i in EMPTY]), -2), None,
         "推算待校准：库内超微 747、研华 HPC-7000、IBM RXE-100 原价中位"),
        ("K_32S", "三十二路 / 十六路", 2, None, "推算待校准：没有三十二路报价样本，按十六路 / 八路的比例推算，可改"),
    ]
    return params, exp


def templates():
    rows = [
        ("T-CH-BL-S", "刀片机箱（≤8 槽）", "=ROUND(P_CH_BL_M*K_CH_BL_S,0)",
         "刀片机箱空箱，含标配电源、风扇、管理模块；不含刀片、交换模块"),
        ("T-CH-BL-M", "刀片机箱（10~16 槽）", "=ROUND(P_CH_BL_M,0)", "同上"),
        ("T-CH-BL-L", "刀片机箱（>16 槽 / 可组合）", "=ROUND(P_CH_BL_M*K_CH_BL_L,0)", "同上"),
        ("T-CH-MN-2U", "2U 多节点机箱", "=ROUND(P_FRAME,0)", "多节点机箱空箱，含电源、风扇、背板；节点另计"),
        ("T-CH-MN-4U", "4U 多节点机箱", "=ROUND(P_FRAME*K_CH_MN_4U,0)", "同上"),
        ("T-CH-MN-6U", "6U 多节点机箱", "=ROUND(P_FRAME*K_CH_MN_6U,0)", "同上"),
        ("T-CH-EMPTY", "空机箱 / 扩展柜", "=ROUND(P_CH_EMPTY,0)", "无主板的空机箱或 I/O 扩展柜"),
    ]
    for bays in sorted({b for b, _ in JBOD.values()}):
        rows.append((f"T-JBOD-{bays}", f"JBOD {bays} 盘位", f"=ROUND(P_JBOD_BASE+{bays}*P_JBOD_BAY,0)",
                     f"{bays} 盘位 SAS 扩展柜，单扩展器、含电源；不含硬盘。双扩展器在型号配置里新增 {EXP_PN}"))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        params, exp_price = build_params(db)
        # 参数
        order = (db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0) + 1
        if not db.query(ServerPricingParam).filter_by(is_section=True, section=SECTION).first():
            db.add(ServerPricingParam(sort_order=order, is_section=True, section=SECTION))
            order += 1
        for name, label, value, formula, note in params:
            if db.query(ServerPricingParam).filter_by(name=name).first():
                continue
            db.add(ServerPricingParam(sort_order=order, is_section=False, section=SECTION, name=name, label=label,
                                      value=value, formula=formula, note=f"{TODAY} {note}"))
            order += 1
            print(f"参数 {name}（{label}）= {formula or value}：{note}")
        # 扩展器部件
        if not db.query(ServerPricingPart).filter_by(pn=EXP_PN).first():
            db.add(ServerPricingPart(sort_order=(db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0) + 1,
                                     pn=EXP_PN, part_class="扩展模块", description="JBOD 第二块 SAS 扩展器模块",
                                     price_value=exp_price, price_type="参数推算", price_nature="推算",
                                     price_source="库内同型号单 / 双扩展器 JBOD 原价差中位", price_date=TODAY))
            print(f"部件 {EXP_PN} = {exp_price:g}")
        # 无 CPU 键与三十二路 CPU 键
        cm_order = (db.query(func.max(ServerPricingCpuMap.sort_order)).scalar() or 0) + 1
        sock, gen, tier = NO_CPU_KEY.split("|")
        if not db.query(ServerPricingCpuMap).filter_by(socket=sock, generation=gen, tier=tier).first():
            db.add(ServerPricingCpuMap(sort_order=cm_order, socket=sock, generation=gen, tier=tier, pn="CPU-NONE", qty=0))
            cm_order += 1
        for m in db.query(ServerPricingCpuMap).filter_by(socket="16S").all():
            if not db.query(ServerPricingCpuMap).filter_by(socket="32S", generation=m.generation, tier=m.tier).first():
                db.add(ServerPricingCpuMap(sort_order=cm_order, socket="32S", generation=m.generation, tier=m.tier,
                                           pn=m.pn, qty=32))
                cm_order += 1
        # 模板
        t_order = (db.query(func.max(ServerPricingTemplate.sort_order)).scalar() or 0) + 1
        new_tpls = templates() + [("T-R5-32S-D4", "5U 及以上机架三十二路", "=ROUND(B_4S*K_8S*K_16S*K_32S,0)",
                                   "三十二路 x86；32 颗 CPU；内存、硬盘同十六路模板")]
        for tid, form, formula, cfg in new_tpls:
            if db.query(ServerPricingTemplate).filter_by(template_id=tid).first():
                continue
            socket = "32S" if tid == "T-R5-32S-D4" else NO_CPU_SOCKET
            db.add(ServerPricingTemplate(sort_order=t_order, template_id=tid, form=form, socket=socket,
                                         base_generation="CL" if socket == "32S" else None,
                                         evidence=PROVISIONAL_EVIDENCE, base_formula=formula, standard_config=cfg,
                                         note=f"{TODAY} 新建（机框 / 小型机建模）"))
            t_order += 1
            print(f"模板 {tid}：{form}，底座 {formula}")
        db.flush()
        if not db.query(ServerPricingBom).filter_by(template_id="T-R5-32S-D4").first():
            b_order = (db.query(func.max(ServerPricingBom.sort_order)).scalar() or 0) + 1
            for b in db.query(ServerPricingBom).filter_by(template_id="T-R5-16S-D4").all():
                db.add(ServerPricingBom(sort_order=b_order, template_id="T-R5-32S-D4", pn=b.pn, qty=b.qty,
                                        qty_rule=b.qty_rule))
                b_order += 1

        # 设备
        plan = {}
        for i in BL_S:
            plan[i] = (CLS_BLADE_CH, "T-CH-BL-S", None, "刀片机箱（≤8 槽）")
        for i in BL_M:
            plan[i] = (CLS_BLADE_CH, "T-CH-BL-M", None, "刀片机箱（10~16 槽）")
        for i in BL_L:
            plan[i] = (CLS_BLADE_CH, "T-CH-BL-L", None, "刀片机箱（>16 槽 / 可组合）")
        for i, h in MN.items():
            plan[i] = (CLS_MN_CH, f"T-CH-MN-{h}", None, f"{h} 多节点机箱")
        for i, (bays, n) in JBOD.items():
            plan[i] = (CLS_JBOD, f"T-JBOD-{bays}", None, f"{bays} 盘位 JBOD，{'双' if n == 2 else '单'}扩展器")
        for i in EMPTY:
            plan[i] = (CLS_EMPTY, "T-CH-EMPTY", None, "空机箱 / 扩展柜")
        for i, (tid, s, gen, why) in BLADE_SERVERS.items():
            plan[i] = ("刀片", tid, s, why)
        for i, (tid, s, why) in MULTI_X86.items():
            plan[i] = ("多路(4/8路)", tid, s, why)
        plan.update(RECLASSIFIED)

        changed = 0
        for did, (cls, tid, sockets, why) in plan.items():
            d = db.get(ServerDevice, did)
            if d is None:
                continue
            target = {"machine_class": cls, "template_id": tid}
            if sockets is not None:
                target["cpu_sockets"] = float(sockets)
            if did in BLADE_SERVERS:
                target["generation"] = BLADE_SERVERS[did][2]
            if did in MULTI_X86_SLOTS:
                target["memory_slots"] = float(MULTI_X86_SLOTS[did])
            if (d.tier or "") == "":
                target["tier"] = "标准"
            diff = [(k, getattr(d, k), v) for k, v in target.items() if getattr(d, k) != v]
            if diff:
                for k, _, v in diff:
                    setattr(d, k, v)
                change = "，".join(f"{k} {o}→{v}" for k, o, v in diff)
                d.correction_note = "；".join(x for x in [d.correction_note, f"{TODAY} 机框 / 小型机建模：{change}（{why}）"] if x)
                changed += 1
            if did in JBOD and JBOD[did][1] == 2 and d.standard_id:
                if not db.query(ServerDeviceAdjustment).filter_by(standard_id=d.standard_id, action="新增", pn=EXP_PN).first():
                    db.add(ServerDeviceAdjustment(standard_id=d.standard_id, action="新增", pn=EXP_PN, qty=1,
                                                  reason="双扩展器（型号含 E2C / BE2C / ED 或 SBB 双控）", operator="系统"))
        for did, note in NOTES.items():
            d = db.get(ServerDevice, did)
            if d is not None and note not in (d.correction_note or ""):
                d.correction_note = "；".join(x for x in [d.correction_note, f"{TODAY} {note}"] if x)
        db.flush()
        print(f"\n设备改动 {changed} 台（计划 {len(plan)} 台）")

        ctx = build_context(db)
        groups = {}
        for did, (cls, tid, *_rest) in plan.items():
            d = db.get(ServerDevice, did)
            if d is None:
                continue
            r = ctx.compute_device(d)
            groups.setdefault(cls, []).append((d, r))
        for cls, items in groups.items():
            priced = [r["reference_price"] for _, r in items if r["price_status"] == "已计价"]
            bad = [(d.id, d.model, r["price_basis"]) for d, r in items if r["price_status"] != "已计价"]
            print(f"{cls}：{len(items)} 台，已计价 {len(priced)}" + (f"，中位 {statistics.median(priced):,.0f}" if priced else "")
                  + (f"；未计价 {bad}" if bad else ""))
        for did in (2464, 2461, 2474, 1245, 2451, 2433, 2496, 2497, 2502, 2015, 445, 446, 2479, 2456):
            d = db.get(ServerDevice, did)
            if d is None:
                continue
            r = ctx.compute_device(d)
            p = f"{r['reference_price']:,.0f}" if r["price_status"] == "已计价" else r["price_basis"]
            print(f"  {did} {d.manufacturer.split('/')[0]} {d.model.replace(chr(10), ' ')}｜{d.template_id}｜原价 "
                  f"{(d.original_price or 0):,.0f} → {p}（{r['confidence']}）")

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

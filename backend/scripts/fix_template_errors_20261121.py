"""修正 2026-11-17「按规格重归模板」留下的确定性错误（人工核对清单「新价与原价悬殊」排查结果）。

1. 路数误读：规格页「8 MB L3」被读成 8 路等，按原厂规格改回；
2. 塔式机挂在机架模板上：改回同路数、同内存代的塔式模板；
3. GPU 整机挂在普通双路模板上：按规格页 GPU 数量与形态改挂 HGX 八卡 / 八卡 / 四卡 GPU 模板
   （整机价仍不含 GPU，GPU 按 GPU 价格表另计）；
4. 缺的八卡 DDR4 模板与旧代际八卡 CPU 键按同代四卡键补齐。

只改有规格证据、结论确定的项；其余留在人工核对清单。默认预览，--apply 写库；可重复运行。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingBom, ServerPricingCpuMap, ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402
from audit_server_specs import load_fields  # noqa: E402

DATE = "2026-11-21"
MARK = "模板错误修正（2026-11-21）"

# {id: (路数, 依据)}
SOCKET_FIXES = {
    113: (2, "x3400 M3 为双路塔式（至强 5500/5600）；规格页「Up to 8 MB L3」误读为 8 路"),
    118: (2, "x3500 M3 为双路塔式（至强 5500/5600）；规格页「8 MB L3」误读为 8 路"),
    133: (2, "x3650 M3 为 2U 双路（至强 5500/5600）；规格页「8 MB L3」误读为 8 路"),
    5: (2, "SR530 为 1U 双路（至强可扩展）；原记 4 路无规格依据"),
    6: (2, "SR550 为 2U 双路（至强可扩展）；原记 4 路无规格依据"),
    1158: (8, "DL980 G7 为 8U 八路（至强 E7 / 7500）"),
    1019: (1, "DL325 Gen10 为 1U 单路 EPYC"),
    1020: (1, "DL325 Gen10 Plus 为 1U 单路 EPYC"),
}
RACK_FIXES = {
    1185: (4, "ML350 Gen10 为塔式，可转 4U 机架"),
    1186: (4, "ML350 Gen11 为塔式，可转 4U 机架"),
    1057: (4, "DL380a Gen11 为 4U 机架"),
}
# 规格页没写清 GPU 数量、按原厂资料指定：{id: (类别, 依据)}
GPU_MANUAL = {
    2080: ("HGX8", "DGX-1：8× Tesla V100 SXM2"),
    2081: ("HGX8", "DGX-2：16× Tesla V100 SXM3（NVSwitch），按八卡 HGX 底座"),
    530: ("HGX8", "华勤 H9236：8U，CPU 模组 + GPU 模组（54V GPU 电源）"),
    1057: ("GPU4", "DL380a Gen11：4 张双宽 GPU 加速机型"),
    1655: ("HGX8", "CS5698H3：8 颗 OAM 模组"),
    1656: ("NPU-TRAIN", "CS8468K2：4 颗鲲鹏 + 8 个 AI 训练模组，同 Atlas 800 训练服务器"),
    318: ("HGX8", "云达 D74H-7U：HGX H100 8-GPU"),
    665: ("HGX8", "宁畅 X660 G45：8× A800 SXM4"),
    666: ("HGX8", "宁畅 X660 G45 LP：8× A800 SXM4（液冷）"),
    667: ("HGX8", "宁畅 X680 G55：8 个 NVLink GPU 模组"),
    1618: ("HGX8", "曙光 X795-G30：8× V100 SXM2"),
    1485: ("HGX8", "R5500LC G5：HGX A800 8-GPU"),
    1207: ("HGX8", "HPE XD680：8× Gaudi 3 OAM"),
    1208: ("HGX8", "HPE XD685：8× H200 / B200 SXM（HGX）"),
    311: ("HGX8", "云达 D52G-4U：8 个 SXM2 槽"),
    1766: ("GPU4", "NF5448A6：4× A100 SXM4"),
    1608: ("GPU8", "曙光 W780-G20：8 个加速卡"),
    1408: ("GPU8", "技嘉 G482-Z51：8 个 FHFL x16 GPU 槽"),
    2318: ("GPU8", "超集 GO448-X4：8 张液冷 GPU"),
    2133: ("GPU8", "AS-4124GS-TNR+：8 张双宽 PCIe GPU"),
}
# 不在结构模板上、直接指定目标：{id: (模板, 类别, 路数, 依据)}
EXPLICIT = {
    1230: ("T-GPUBOX-16", "GPU", 0, "PowerEdge C410X 为 3U 16 卡 PCIe GPU 扩展箱，无 CPU"),
    380: ("T-NPU-TRAIN", "非x86", 4, "Atlas 800I A2：4 颗鲲鹏 920 + 8 个昇腾 910B 模组"),
    382: ("T-NPU-TRAIN", "非x86", 4, "Atlas 800T A2：4 颗鲲鹏 920 + 8 个昇腾 910B 模组"),
    390: ("T-HGX8-D4", "AI服务器(8卡)", 2, "Atlas 800 训练服务器 9010：2 颗至强 + 8 个昇腾 910 模组"),
}
GPU_TEMPLATES = {
    ("HGX8", 4): "T-HGX8-D4", ("HGX8", 5): "T-HGX8-D5",
    ("GPU8", 4): "T-GPU8-D4", ("GPU8", 5): "T-GPU8-D5",
    ("GPU4", 4): "T-GPU-ICX", ("GPU4", 5): "T-GPU-D5",
    ("NPU-TRAIN", 4): "T-NPU-TRAIN",
}
GPU_CLASS = {"HGX8": "AI服务器(8卡)", "GPU8": "AI服务器(8卡)", "GPU4": "GPU", "NPU-TRAIN": "非x86"}
NEW_GPU8_D4 = ("T-GPU8-D4", "八卡", "GPU8", "ICX", "=ROUND(B_GPU8,0)",
               "2 颗 CPU；16×32GB DDR4；2×960GB SSD。无独立 RAID 卡；不含 GPU / 加速卡",
               [("4X77A08633", 16), ("4XB7A72439", 2)])

STRUCT = re.compile(r"^T-(R\d|TW)-(\d+)S(E?)-D(\d)$")
GPU_FIELD = re.compile(r"GPU|加速|OAM|SXM|HGX|显卡|Gaudi", re.I)
SXM = re.compile(r"SXM|HGX|OAM|onboard GPU|NVSwitch|NVLink GPU", re.I)
NUM = r"(\d{1,2})"
DW_COUNT = re.compile(NUM + r"\s*(?:个|张|块|片|颗|x|X|×|\*)?\s*(?:FHFL\s*)?(?:全高全长)?\s*(?:双宽|double-width|DW)", re.I)
GPU_COUNT = re.compile(r"(?:Up to|支持|最多|最大|最高支持|多达|搭载|可支持)?\s*" + NUM +
                       r"\s*(?:个|张|块|片|颗|x|X|×|\*)?\s*(?:450W|600W)?\s*(?:NVIDIA\s*)?(?:Tesla\s*)?"
                       r"(?:主流\s*)?(?:GPU|加速卡|卡GPU|MTT|onboard|V100|计算加速卡|专业GPU)", re.I)
SINGLE = re.compile(NUM + r"\s*(?:个|张|块|片)?\s*(?:单宽|single-width|SW)", re.I)


def gpu_kind(model: str, fields) -> tuple[str, str] | None:
    """按规格页判 GPU 整机类别：HGX8 / GPU8 / GPU4；普通服务器返回 None。"""
    txt = " | ".join(f"{k}:{v}" for k, v in fields or [] if GPU_FIELD.search(f"{k}{v}"))
    if not txt:
        return None
    single = {int(n) for n in SINGLE.findall(txt)}
    dw = [int(n) for n in DW_COUNT.findall(txt)]
    gen = [int(n) for n in GPU_COUNT.findall(txt) if int(n) not in single]
    sxm = bool(SXM.search(txt))
    count = max(dw) if dw else max(gen, default=0)
    ev = re.sub(r"\s+", " ", txt)[:120]
    if sxm and count >= 8:
        return "HGX8", ev
    if sxm and count == 4:
        return "GPU4", ev
    if not sxm and count >= 8 and count <= 20:
        return "GPU8", ev
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        fields = load_fields(db)
        known = {t.template_id for t in db.query(ServerPricingTemplate)}
        known.add(NEW_GPU8_D4[0])
        devices = db.query(ServerDevice).order_by(ServerDevice.id).all()
        ctx0 = build_context(db)
        before = {d.id: ctx0.compute_device(d) for d in devices}
        gpu_gens = {c.generation for c in db.query(ServerPricingCpuMap).filter_by(socket="GPU")}

        plan, manual = {}, []
        for d in devices:
            if MARK in (d.correction_note or ""):
                continue
            tid = d.template_id or ""
            m = STRUCT.match(tid)
            ch, notes = {}, []
            sockets = int(d.cpu_sockets or 0)
            if d.id in SOCKET_FIXES and m:
                sockets, why = SOCKET_FIXES[d.id]
                if sockets != d.cpu_sockets:
                    ch["cpu_sockets"] = float(sockets)
                    notes.append(f"路数 {d.cpu_sockets:g}→{sockets}（{why}）")
            if d.id in RACK_FIXES:
                u, why = RACK_FIXES[d.id]
                if d.rack_units != u:
                    ch["rack_units"] = float(u)
                    notes.append(f"U数 {d.rack_units if d.rack_units is None else f'{d.rack_units:g}'}→{u}（{why}）")
            kind = None
            if d.id in EXPLICIT:
                target, cls, s, why = EXPLICIT[d.id]
                if d.template_id != target:
                    ch.update(template_id=target, machine_class=cls, cpu_sockets=float(s))
                    notes.append(f"模板 {tid}→{target}、类别 {d.machine_class}→{cls}、路数 {d.cpu_sockets:g}→{s}（{why}）")
                plan[d.id] = (d, ch, notes)
                continue
            if d.id in GPU_MANUAL:
                kind = GPU_MANUAL[d.id]
            elif m and m.group(1) in ("R4", "R5") and m.group(2) == "2":
                kind = gpu_kind(d.model, fields.get(d.spec_product_id))
            if kind and m:
                k, ev = kind
                target = GPU_TEMPLATES.get((k, int(m.group(4))))
                gen = (d.generation or "").strip()
                if not target or target not in known:
                    manual.append((d, f"GPU 整机（{k}）缺 D{m.group(4)} 模板"))
                elif k != "NPU-TRAIN" and gen not in gpu_gens:
                    manual.append((d, f"GPU 整机（{k}），{gen} 代没有 GPU 机型 CPU 键"))
                else:
                    ch["template_id"] = target
                    cls = d.machine_class
                    if cls != "非x86" or k == "NPU-TRAIN":
                        cls = GPU_CLASS[k]
                        ch["machine_class"] = cls
                    notes.append(f"模板 {tid}→{target}" + (f"、类别 {d.machine_class}→{cls}" if cls != d.machine_class else "")
                                 + f"（GPU 整机挂了普通模板；规格：{ev}）")
            elif m:
                form, _, entry, ddr = m.groups()
                if d.machine_class == "塔式" and form.startswith("R"):
                    form = "TW"
                s = int(m.group(2))
                if d.id in SOCKET_FIXES:
                    s = 8 if sockets >= 8 else 4 if sockets >= 3 else sockets
                cand = f"T-{form}-{s}S{entry if s == 1 else ''}-D{ddr}"
                if cand != tid:
                    if cand in known:
                        ch["template_id"] = cand
                        why = "塔式机原挂机架模板" if form == "TW" and not tid.startswith("T-TW") else "随路数调整"
                        notes.append(f"模板 {tid}→{cand}（{why}）")
                    else:
                        manual.append((d, f"缺模板 {cand}"))
                        ch = {}
            if ch:
                plan[d.id] = (d, ch, notes)

        need_gens = sorted({(d.generation or "").strip() for d, ch, _ in plan.values()
                            if ch.get("template_id", "").startswith(("T-HGX8", "T-GPU8"))})
        have = {(c.generation, c.tier) for c in db.query(ServerPricingCpuMap).filter_by(socket="GPU8")}
        new_keys = [c for c in db.query(ServerPricingCpuMap).filter_by(socket="GPU").order_by(ServerPricingCpuMap.sort_order)
                    if c.generation in need_gens and (c.generation, c.tier) not in have]

        for d, ch, notes in plan.values():
            print(f"{d.id:5} {d.manufacturer[:6]:6} {d.model.replace(chr(10), ' ')[:28]:28} " + "；".join(notes))
        for d, why in manual:
            print(f"人工 {d.id:5} {d.model[:28]:28} {why}")
        if NEW_GPU8_D4[0] not in {t.template_id for t in db.query(ServerPricingTemplate)}:
            print(f"新建模板 {NEW_GPU8_D4[0]}：{NEW_GPU8_D4[5]}")
        for c in new_keys:
            print(f"新增 CPU 键 GPU8|{c.generation}|{c.tier} → {c.pn}×{c.qty:g}（同代四卡键）")
        print(f"共 {len(plan)} 台修正，{len(manual)} 台留人工")

        if not args.apply:
            print("预览模式，加 --apply 写库")
            return

        if NEW_GPU8_D4[0] not in {t.template_id for t in db.query(ServerPricingTemplate)}:
            tid, form, socket, bgen, formula, cfg, bom = NEW_GPU8_D4
            ref = db.query(ServerPricingTemplate).filter_by(template_id="T-GPU8-D5").one()
            db.add(ServerPricingTemplate(sort_order=ref.sort_order, template_id=tid, form=form, socket=socket,
                                         base_generation=bgen, evidence=ref.evidence, unit=ref.unit,
                                         base_formula=formula, standard_config=cfg,
                                         note=f"{DATE} 新建：DDR4 代八卡 PCIe GPU 机型；底座同 T-GPU8-D5，"
                                              f"内存按 DDR4 同容量（16×32GB）；不含 GPU / 加速卡"))
            b_order = (db.query(func.max(ServerPricingBom.sort_order)).scalar() or 0) + 1
            for pn, qty in bom:
                db.add(ServerPricingBom(sort_order=b_order, template_id=tid, pn=pn, qty=qty))
                b_order += 1
        cm_order = (db.query(func.max(ServerPricingCpuMap.sort_order)).scalar() or 0) + 1
        for c in new_keys:
            db.add(ServerPricingCpuMap(sort_order=cm_order, socket="GPU8", generation=c.generation, tier=c.tier,
                                       pn=c.pn, qty=c.qty))
            cm_order += 1
        for d, ch, notes in plan.values():
            for k, v in ch.items():
                setattr(d, k, v)
            d.correction_note = "；".join(x for x in [d.correction_note, f"{MARK}：" + "；".join(notes)] if x)
        db.flush()

        ctx1 = build_context(db)
        bad = []
        for d, ch, notes in plan.values():
            r0, r1 = before[d.id], ctx1.compute_device(d)
            p0, p1 = r0.get("anchor_price"), r1.get("anchor_price")
            if p0 and not p1:
                bad.append((d, r1.get("warnings")))
            print(f"  {d.id:5} {d.model[:28]:28} {p0 or '—'} → {p1 or '—'}")
        if bad:
            for d, w in bad:
                print(f"修正后不出价：{d.id} {d.model} {w}")
            db.rollback()
            print("已回滚")
            return
        db.commit()
        print("已写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

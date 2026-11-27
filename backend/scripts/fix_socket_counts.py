"""复核 CPU 路数（2026-11-17）。

规格模板重建时，路数提取把「支持 1 颗或 2 颗」「Turbo 1/2/3/4」「per processor」等写法读成了 1 路，
覆盖了库里正确的路数。提取规则修正后，按规格库逐台重算：
- 新提取有值且与库内不同：改为新值；
- 规格页没写路数、但建库值被重建改错的：按 OVERRIDES 逐台确认的路数改正；
- 结构模板（T-R* / T-TW / T-BL / T-ND）的路数段同步，入门单路（1SE）升为多路时去掉 E。
另删除错误型号（DELETE）。

默认只预览，加 --apply 写库。用法（在 backend 目录）：
    venv/bin/python scripts/fix_socket_counts.py [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingTemplate  # noqa: E402
from app.server_pricing.engine import NO_CPU_CLASSES, NOT_APPLICABLE_CLASSES  # noqa: E402
from app.server_pricing.spec_extract import extract  # noqa: E402
from audit_server_specs import load_fields  # noqa: E402

DELETE = {811: "「曙光 3800E」型号不存在（误挂富士通 PRIMEQUEST 3800E 规格），按用户确认删除"}

# 规格页未写路数，按厂商公开规格逐台确认
OVERRIDES = {
    329: (1, "S900-X31A 为 24 节点微服务器，每节点 1 颗 Atom S1200"),
    2073: (1, "LZ847-GR AMD 版官网：最大支持 1 颗 EPYC 7763"),
    452: (2, "RH1285 为双路 1U"),
    619: (4, "xSeries 360 为四路至强 MP"),
    681: (2, "T350 F2 为双路塔式"),
    1126: (4, "DL560 Gen9 为四路 2U（E5-4600 v3/v4）"),
    1142: (4, "DL580 Gen7 为四路 4U（E7-4800）"),
    1154: (4, "DL740 规格页：(4) Intel Xeon Processor MP"),
    1183: (2, "ML350 G4 为双路塔式"),
    1320: (2, "R620 为双路 1U"),
    1893: (1, "SA3448M 为 12 节点微服务器，每节点 1 颗 Atom C2750/C2550"),
    2359: (1, "擎天 DF729 为飞腾 FT-2000+/64，该处理器只支持单路"),
}

# 规格页的路数写法本身不可靠，保留库内值
KEEP = {
    232: "ftServer 2710 为容错整机，规格页「2」指以太网口",
    1164: "整刀 4 个双路节点共 8 路，暂无 8 路 DDR5 刀片模板，维持现模板",
    1015: "DL320 Gen11 为单路",
    1927: "TS860G3 为 8 路（浪潮全产品手册 2018-08），规格页「4 路」只限 E7-48XX v2 配置",
    1195: "ML570 第一代为四路塔式（奔腾 III 至强最多 4 颗），规格页「1 或 2 颗」为标配数量",
}

# 模板重建把机架 / 塔式机误归到刀片（T-BL），按实际形态改回
FORM_FIXES = {1142: "R4", 987: "R1", 1012: "R1", 1131: "R4", 1154: "R4", 1183: "TW"}
RACK_FIXES = {1142: 4.0, 1131: 4.0, 987: 1.0, 1012: 1.0}
# DL740 为 SDRAM 时代的至强 MP 机型，库内代际 CL 有误
GEN_FIXES = {1154: ("OLD", "D2")}

# 采集包 4、模板错误修正（fix_template_errors_20261121.py）已按原厂资料核实过路数，规格页提取不再覆盖
SPEC_VERIFIED = ("规格核实采集包 4", "模板错误修正（2026-11-21）")

STRUCT = re.compile(r"^T-(R\d|TW|BL|ND)-(\d)S(E?)-(.+)$")


def new_template(tid: str | None, sockets: int, form: str | None, known: set[str],
                 gen_ddr: str | None = None) -> str | None:
    m = STRUCT.match(tid or "")
    if not m:
        return None
    f, _, entry, rest = m.groups()
    f = form or f
    if gen_ddr:
        rest = gen_ddr
    cand = f"T-{f}-{sockets}S{entry if sockets == 1 else ''}-{rest}"
    return cand if cand in known else f"缺模板 {cand}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    fields = load_fields(db)
    known = {t.template_id for t in db.query(ServerPricingTemplate)}
    changes = []
    for d in db.query(ServerDevice).order_by(ServerDevice.id):
        if d.id in DELETE or d.id in KEEP or d.machine_class in NOT_APPLICABLE_CLASSES | NO_CPU_CLASSES:
            continue
        if any(m in (d.correction_note or "") for m in SPEC_VERIFIED):
            continue
        target, reason = OVERRIDES.get(d.id, (None, ""))
        if target is None:
            fs = fields.get(d.spec_product_id)
            f = extract(fs) if fs else None
            if f and f.cpu_sockets is not None:
                target = f.cpu_sockets
                reason = "规格页：" + (f.evidence.get("CPU路数") or "").strip("…")[:60]
        if target is None and d.id in FORM_FIXES:
            target, reason = int(d.cpu_sockets), "路数不变"
        if target is None or (d.cpu_sockets == target and d.id not in FORM_FIXES):
            continue
        if d.id in FORM_FIXES:
            reason += f"；实际为{'塔式' if FORM_FIXES[d.id] == 'TW' else '机架'}，原误归刀片"
        gen = GEN_FIXES.get(d.id)
        tid = new_template(d.template_id, int(target), FORM_FIXES.get(d.id), known, gen[1] if gen else None)
        if d.cpu_sockets == target and tid == d.template_id:
            continue
        changes.append((d, target, tid, reason))

    for d, target, tid, reason in changes:
        tpl = f"{d.template_id} → {tid}" if tid and tid != d.template_id else (d.template_id or "")
        print(f"{d.id:5} {d.manufacturer[:6]:6} {d.model.replace(chr(10), ' ')[:26]:26} "
              f"路数 {d.cpu_sockets:g}→{target}  {tpl}  | {reason}")
    for i, why in DELETE.items():
        d = db.get(ServerDevice, i)
        print(f"删除 {i} {d.model if d else '（已删除）'}：{why}")
    print(f"共 {len(changes)} 台改路数，{sum(1 for c in changes if c[2] and c[2] != c[0].template_id)} 台改模板")

    if not args.apply:
        print("预览模式，加 --apply 写库")
        return
    for d, target, tid, reason in changes:
        note = f"路数复核 {d.cpu_sockets:g}→{target}（{reason}）"
        if tid and tid != d.template_id:
            note += f"；模板 {d.template_id}→{tid}"
            d.template_id = tid
        d.cpu_sockets = float(target)
        if d.id in RACK_FIXES:
            note += f"；U数 {d.rack_units:g}→{RACK_FIXES[d.id]:g}"
            d.rack_units = RACK_FIXES[d.id]
        if d.id in GEN_FIXES:
            note += f"；代际 {d.generation}→{GEN_FIXES[d.id][0]}"
            d.generation = GEN_FIXES[d.id][0]
        d.correction_note = f"{d.correction_note}；{note}" if d.correction_note else note
    for i in DELETE:
        d = db.get(ServerDevice, i)
        if d:
            db.delete(d)
    db.commit()
    print("已写库")


if __name__ == "__main__":
    main()

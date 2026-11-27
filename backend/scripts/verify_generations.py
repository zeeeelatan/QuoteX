"""阶段 4：核实设备代际依据（2026-11-17）。

逐台给出「代际依据」（server_device.generation_basis）：
- 规格处理器：规格库处理器描述判定的代际与库内一致（弱依据同平台也算一致）；
- 型号描述：型号 / 别名 / 官方定义里写明了处理器，判定结果与库内一致；
- 补采核实：规格补采、在售商品补入、厂商官方产品手册核对、逐台人工核实（review_unverified_generations.py）时核对过；
- 官方型号规则：按厂商命名规则（Gen10、M5、V6 等）归入；
- 未核实：以上都没有，代际为建库时的默认推定，可信等级降为 D。
规格强依据与库内代际冲突的逐台判断，确认是库内错的按 FIXES 改正，规格页本身不可靠的按 KEEP 保留。
未核实的型号输出核实清单（按参考价从高到低），供采集补处理器描述。

默认只预览，加 --apply 写库。用法（在 backend 目录）：
    venv/bin/python scripts/verify_generations.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Font, PatternFill  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
import re  # noqa: E402

from app.server_pricing.cpu_generation import (  # noqa: E402
    GEN_DDR_ALLOWED, GEN_DDR_DEFAULT, classify, classify_text, proposed_generation,
)
from app.server_pricing.engine import GEN_UNVERIFIED, NO_CPU_CLASSES, NOT_APPLICABLE_CLASSES  # noqa: E402
from app.server_pricing.spec_extract import extract  # noqa: E402
from audit_server_specs import load_fields  # noqa: E402
from dc_x86_classify import classify as naming_rule  # noqa: E402

DATE = "2026-11-17"
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "pilot" / "代际核实" / "代际核实清单_20261117.xlsx"

SPEC, TEXT, SUPPLEMENT, NAMING = "规格处理器", "型号描述", "补采核实", "官方型号规则"

GEN_LABEL = {
    "OLD": "2008 年前：至强 5000/7000 系列、皓龙 2000/8000、奔腾（DDR2）",
    "NHM": "至强 5500/5600、E7-4800/8800（Nehalem / Westmere，DDR3）；皓龙 6100/6200/6300",
    "SNB": "至强 E5-2600 / E5-2600 v2、E7 v2（Sandy / Ivy Bridge，DDR3）",
    "HSW": "至强 E5-2600 v3 / v4、E7 v3 / v4（Haswell / Broadwell，DDR4）",
    "SKL": "第一代至强可扩展（金牌 / 银牌 x1xx，DDR4）",
    "CL": "第二代至强可扩展（x2xx，DDR4）",
    "ICX": "第三代至强可扩展（x3xx，DDR4）",
    "SPR": "第四 / 五代至强可扩展（x4xx / x5xx，DDR5）",
    "XEON6": "至强 6（6xxxP / 6xxxE，DDR5）",
    "E": "单路至强 E3-1200 v5/v6、E-2100 ~ E-2400",
    "AMD": "EPYC 7001 / 7002 / 7003（Naples / Rome / Milan，DDR4）",
    "AMD9": "EPYC 9004 / 9005、8004、4004（DDR5）",
    "HYGON": "海光 3000 / 5000 / 7000",
    "KP": "鲲鹏 920", "KP916": "鲲鹏 916", "FT64": "飞腾 S5000C / FT-2000+/64", "S2500": "飞腾 S2500",
    "FT1500": "飞腾 FT-1500A", "D2000": "飞腾 D2000 / FT-2000/4", "ZX": "兆芯", "LS3B": "龙芯 3A/3B 4000",
    "LS3C": "龙芯 3C5000 / 3C6000", "ALTRA": "Ampere Altra / ThunderX2", "GRACE": "NVIDIA Grace / GH200 / GB200 超级芯片", "SW": "申威", "ATOM": "凌动",
}

# 规格强依据确认库内代际错误：{id: (新代际, 新模板 或 None, 说明)}
FIXES = {
    1967: ("LS3B", None, "规格：两颗龙芯 3B4000，原代际 SPR 有误"),
    282: ("HYGON", None, "原始备注「海光服务器」，HA 后缀为海光机型；原代际 CL 为建库默认值"),
    1946: ("HYGON", None, "原始备注「X86服务器-海光」；原代际 CL 为建库默认值"),
    1452: ("KP", None, "原始备注「鲲鹏920服务器」，新华三 R4x60 G3 为鲲鹏平台；原代际 SKL 有误"),
    1473: ("KP", None, "原始备注「鲲鹏920服务器」，新华三 R4960 G3 为鲲鹏平台；原代际 SKL 有误"),
    1154: ("OLD", "T-R4-4S-D2", "规格：(4) Intel Xeon Processor MP、133MHz SDRAM（规则未覆盖此写法）；原代际 CL 有误"),
}
# 建库时的通用模板 → 同结构的规格模板前缀
LEGACY_TEMPLATES = {"T-2U2S": "T-R2-2S", "T-1U2S": "T-R1-2S"}

# 形态归错的模板：{id: (新模板, 说明)}
TEMPLATE_FIXES = {1032: ("T-R1-2S-D2", "DL360 G4p 为 1U 机架服务器（DDR2），原挂刀片模板")}

# 安腾（Itanium）Integrity 刀片：小型机，需人工定价（D-054）；build_special_models 已归专属平台的不再改回
CLASS_FIXES = {i: "小型机" for i in range(955, 965)}
# 规格页与库内冲突但库内正确：{id: 说明}
KEEP = {
    1482: "R5500 G5 有 Intel（ICX）与 AMD 两个版本，规格页为 AMD 节点；库内按 Intel 版",
    1211: "XL220n Gen10 Plus 为第三代至强（ICX），规格页只泛称 AMD / Intel",
    1792: "NF5688G7 有 Intel SPR 与 AMD 9004 两个版本，库内按 Intel 版",
    23: "SR658H V2 为海光平台（H 后缀），规格页写飞腾 S2500 为录入错误",
    112: "x3400 M2 支持至强 5500（NHM），规格页同时列出奔腾，取最新一代",
    1608: "规格写 E5-2600 未注版本，但内存为 DDR4 2133，属 E5-2600 v3 / v4（HSW）",
}


def basis_of(d: ServerDevice, fields) -> tuple[str, str]:
    """返回 (代际依据, 依据片段)。按备注改正的型号（FIXES）须无规格处理器描述，避免越过规格依据。"""
    cur = (d.generation or "").strip()
    if (d.template_id or "").startswith("T-MINI-") and d.generation_basis in (SUPPLEMENT, NAMING):
        return d.generation_basis, "小型机定价模型（build_minicomputer_model.py）"
    if d.id in FIXES:
        return SPEC, FIXES[d.id][2]
    if d.id in KEEP:
        return NAMING, KEEP[d.id]
    if fields:
        gen, ev, _ = classify(fields)
        if gen is not None and (gen == cur or proposed_generation(cur, fields)[0] is None):
            return SPEC, ev or ""
    text = " | ".join(x for x in (d.model, d.alias, d.official_definition) if x)
    gen, ev, strong = classify_text(text)
    if strong and gen == cur:
        return TEXT, ev or ""
    if d.verify_status in ("规格库核对", "在售商品补入", "官方手册核对", "人工核实", "代际采集核实"):
        return SUPPLEMENT, d.verify_status
    if d.verify_status == "官方型号":
        return NAMING, ""
    named = naming_rule(d.manufacturer or "", d.series, d.model, d.category_3, d.rack_units)["gen"]
    if named and named == cur:
        return NAMING, "厂商命名规则（建库时未对上模板）"
    return GEN_UNVERIFIED, ""


def ddr_template(d: ServerDevice, fields, known) -> tuple[str, str, str] | None:
    """模板内存代与代际不符时，返回 (原模板, 同结构的代际内存代模板, 原因)；代际未核实且规格内存代与之矛盾的不动。"""
    m = re.search(r"^(.*)-D(\d)$", d.template_id or "")
    gen = (d.generation or "").strip()
    if not m or gen not in GEN_DDR_ALLOWED or int(m.group(2)) in GEN_DDR_ALLOWED[gen]:
        return None
    spec_ddr = extract(fields).ddr if fields else None
    if spec_ddr and spec_ddr not in GEN_DDR_ALLOWED[gen]:
        if d.generation_basis == GEN_UNVERIFIED:
            return None
        why = f"代际 {gen} 有{d.generation_basis}依据，规格页 DDR{spec_ddr} 视为笔误"
    else:
        why = f"代际 {gen} 平台为 DDR{'/'.join(map(str, sorted(GEN_DDR_ALLOWED[gen])))}"
    prefix = LEGACY_TEMPLATES.get(m.group(1), m.group(1))
    target = f"{prefix}-D{GEN_DDR_DEFAULT.get(gen) or min(GEN_DDR_ALLOWED[gen])}"
    return (d.template_id, target, why) if target in known and target != d.template_id else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    db = SessionLocal()
    try:
        fields = load_fields(db)
        devices = db.query(ServerDevice).order_by(ServerDevice.id).all()
        ctx0 = build_context(db)
        before = {d.id: ctx0.compute_device(d) for d in devices}

        fixed = []
        for d in devices:
            if d.id in FIXES:
                gen, tpl, note = FIXES[d.id]
                change = [f"代际 {d.generation}→{gen}"] + ([f"模板 {d.template_id}→{tpl}"] if tpl else [])
                if d.generation != gen or (tpl and d.template_id != tpl):
                    d.generation = gen
                    if tpl:
                        d.template_id = tpl
                    d.correction_note = "；".join(x for x in [d.correction_note,
                                                              f"{DATE} 代际核实：{'，'.join(change)}（{note}）"] if x)
                    fixed.append((d, change, note))

        for d in devices:
            cls = CLASS_FIXES.get(d.id)
            if cls and d.machine_class != cls and d.machine_class not in NO_CPU_CLASSES:
                d.correction_note = "；".join(x for x in [d.correction_note, f"{DATE} 机型类别 {d.machine_class}→{cls}"
                                                          f"（HP Integrity 安腾刀片，按 D-054 需人工定价）"] if x)
                fixed.append((d, [f"机型类别 {d.machine_class}→{cls}"], "安腾刀片"))
                d.machine_class = cls

        counts, by_class = Counter(), Counter()
        conflicts, pending = [], []
        for d in devices:
            fs = fields.get(d.spec_product_id)
            basis, ev = basis_of(d, fs)
            d.generation_basis = basis
            na = (d.machine_class or "").strip() in NOT_APPLICABLE_CLASSES | NO_CPU_CLASSES
            counts[basis] += 1
            if not na:
                by_class[basis] += 1
            if d.id in FIXES or d.id in KEEP:
                conflicts.append((d, "已改正" if d.id in FIXES else "保留库内", ev))
            if basis == GEN_UNVERIFIED and not na:
                pending.append((d, fs))
        db.flush()
        known = {t.template_id for t in build_context(db).templates}
        for d in devices:
            change = ((d.template_id, *TEMPLATE_FIXES[d.id]) if d.id in TEMPLATE_FIXES
                      else ddr_template(d, fields.get(d.spec_product_id), known))
            if change and change[0] == change[1]:
                change = None
            if change:
                old, new, why = change
                d.template_id = new
                d.correction_note = "；".join(x for x in [d.correction_note, f"{DATE} 模板内存代对齐：{old}→{new}（{why}）"] if x)
                fixed.append((d, [f"模板 {old}→{new}"], why))
        db.flush()

        ctx = build_context(db)
        after = {d.id: ctx.compute_device(d) for d in devices}
        write_report(args.out, ctx, after, conflicts, pending)

        print("代际依据（全部 / 适用本模型）：")
        for k in (SPEC, TEXT, SUPPLEMENT, NAMING, GEN_UNVERIFIED):
            print(f"  {k}：{counts[k]} / {by_class[k]}")
        print("改正代际：")
        for d, change, note in fixed:
            o, n = before[d.id]["corrected_price"], after[d.id]["corrected_price"]
            print(f"  #{d.id} {d.manufacturer} {d.model}：{'，'.join(change)}；整机价 {o} → {n}")
        grade = Counter(after[d.id]["confidence"] for d in devices if after[d.id]["confidence"])
        print("可信等级分布：", dict(grade))
        print(f"未核实清单 {len(pending)} 台 → {args.out}")
        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览模式，未写库（加 --apply 写入）")
    finally:
        db.close()


HEAD_FILL = PatternFill("solid", fgColor="D9E1F2")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")


def _sheet(wb, title, headers, rows, widths, inputs=()):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(1, c)
        cell.font = Font(bold=True)
        cell.fill = INPUT_FILL if h in inputs else HEAD_FILL
    for r in rows:
        ws.append(r)
    for c, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(1, c).column_letter].width = w
    ws.freeze_panes = "A2"
    return ws


def write_report(path: Path, ctx, after, conflicts, pending) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    rows = []
    for d, fs in pending:
        res = after[d.id]
        facts = extract(fs) if fs else None
        ddr = facts.ddr if facts else None
        cur = (d.generation or "").strip()
        ddr_note = ""
        if ddr and cur in GEN_DDR_ALLOWED and ddr not in GEN_DDR_ALLOWED[cur]:
            ddr_note = f"规格写 DDR{ddr}，与代际 {cur} 不符"
        hint, ev, _ = classify_text(" | ".join(x for x in (d.original_remark, d.official_definition) if x))
        rows.append([
            d.id, d.manufacturer, d.series, d.model, d.alias, d.machine_class, d.template_id, cur, d.tier,
            res.get("reference_price"), "有规格页（无处理器描述）" if fs else "无规格页", f"DDR{ddr}" if ddr else None,
            ddr_note or None, hint if hint and hint != cur else None, ev if hint and hint != cur else None,
            d.source_url, None, None, None,
        ])
    rows.sort(key=lambda r: -(r[9] or 0))
    _sheet(wb, "未核实清单", [
        "ID", "厂商", "系列", "型号", "别名", "机型类别", "模板", "现代际", "档次", "整机参考价", "规格库",
        "规格内存代", "内存代提示", "备注提示代际", "提示依据", "依据链接",
        "处理器描述（待填）", "核实代际（待填）", "来源链接（待填）",
    ], rows, [8, 18, 14, 26, 20, 14, 18, 8, 6, 12, 18, 10, 22, 10, 30, 30, 40, 12, 30],
        inputs=("处理器描述（待填）", "核实代际（待填）", "来源链接（待填）"))
    _sheet(wb, "规格冲突处理", ["ID", "厂商", "型号", "库内代际", "处理", "说明"],
           [[d.id, d.manufacturer, d.model, d.generation, act, ev] for d, act, ev in conflicts],
           [8, 18, 28, 10, 10, 70])
    _sheet(wb, "代际编码", ["代际编码", "说明"], [[g, GEN_LABEL.get(g, "")] for g in sorted({c.generation for c in ctx.cpu_maps})],
           [12, 70])
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


if __name__ == "__main__":
    main()

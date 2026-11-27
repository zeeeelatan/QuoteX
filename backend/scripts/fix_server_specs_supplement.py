"""待办清单补充与修正（2026-11-17），在 rebuild_spec_templates.py 之前运行。

1. 恢复上轮清空的库值：清空是按「代际错误时」的模板范围判定的，代际修正后由重建脚本重新判定。
2. 规格补充表的库级处理：
   - 型号不完整 / 同平台型号：关联代表型号规格（spec_match_method 注明）；
   - 型号笔误：改正型号，原写法存入别名；
   - 型号存疑：verify_status 置「型号存疑」，备注建议型号；
   - 官网核实：verify_status 置「官方型号」，来源写入 source_url；
   - 改为机框：机型类别改为「机框/刀箱」（不适用本模型）；
   - 代际列：按处理器平台改正代际。
3. 按规格页处理器描述改正代际（app/server_pricing/cpu_generation.py），补充表已给代际的以补充表为准。

用法（在 backend 目录）：
    venv/bin/python scripts/fix_server_specs_supplement.py          # 预览
    venv/bin/python scripts/fix_server_specs_supplement.py --apply  # 写库
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import Workbook, load_workbook  # noqa: E402
from openpyxl.styles import Font  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.server_pricing.cpu_generation import proposed_generation  # noqa: E402
from audit_server_specs import load_fields  # noqa: E402
from spec_supplement import ROOT, load_supplement  # noqa: E402

TODAY = "2026-11-17"
TODO = ROOT / "pilot" / "模板重建" / "待办清单_20261117.xlsx"
OUT = ROOT / "pilot" / "模板重建" / "补充修正预览_20261117.xlsx"

# 规格页与机型不符或一页多平台，代际以库值为准
GEN_EXCLUDE = {
    1792: "NF5688G7 规格页同时列出 Intel / AMD 两个平台",
    1211: "XL220n Gen10 Plus 规格页代际描述不明确",
    23: "SR658H V2 关联到飞腾规格页（错配）",
    1967: "超强 TL621-V3 关联到龙芯规格页（错配）",
    1482: "R5500 G5 规格页同时列出多个平台",
}
LINK_METHOD = {"型号不完整": "型号不完整-按代际代表型号", "型号笔误": "型号笔误修正", "同平台型号": "同平台型号规格"}
CLEARED = re.compile(r"(内存槽|盘位)库值 (\d+(?:\.\d+)?) 超出")


def add_note(d: ServerDevice, text: str) -> None:
    note = f"{TODAY} {text}"
    d.correction_note = f"{d.correction_note}；{note}" if d.correction_note else note


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    db = SessionLocal()
    log = []
    try:
        devs = {d.id: d for d in db.query(ServerDevice).all()}

        ws = load_workbook(TODO, read_only=True)["库值清空"]
        for row in list(ws.iter_rows(values_only=True))[1:]:
            m = CLEARED.search(row[4] or "")
            d = devs.get(row[0])
            if not m or d is None:
                continue
            attr = "memory_slots" if m.group(1) == "内存槽" else "max_drives"
            marker = f"恢复{m.group(1)}库值"
            if getattr(d, attr) is None and marker not in (d.correction_note or ""):
                setattr(d, attr, int(float(m.group(2))))
                add_note(d, f"{marker} {m.group(2)}（代际修正后由模板重建重判）")
                log.append((d.id, d.manufacturer, d.model, "恢复库值", f"{m.group(1)} {m.group(2)}", "代际修正后重判"))

        sup = load_supplement()
        for dev_id, r in sup.items():
            d = devs.get(dev_id)
            if d is None:
                print(f"补充表 ID {dev_id} 不在库中")
                continue
            kind = r["处理"]
            if r["规格ID"] and d.spec_product_id != int(r["规格ID"]):
                d.spec_product_id = int(r["规格ID"])
                d.spec_match_method = LINK_METHOD.get(kind, kind)
                add_note(d, f"关联规格 {r['建议型号'] or r['规格ID']}（{d.spec_match_method}）：{r['说明']}")
                log.append((d.id, d.manufacturer, d.model, kind, f"规格 {r['规格ID']} {r['建议型号']}", r["说明"]))
            if kind == "型号笔误" and d.model != r["建议型号"]:
                if not d.alias:
                    d.alias = d.model
                add_note(d, f"型号 {d.model}→{r['建议型号']}（笔误）")
                log.append((d.id, d.manufacturer, d.model, kind, f"型号→{r['建议型号']}", r["说明"]))
                d.model = r["建议型号"]
            elif kind == "型号存疑" and d.verify_status != "型号存疑":
                d.verify_status = "型号存疑"
                hint = f"，建议核对为 {r['建议型号']}" if r["建议型号"] else ""
                add_note(d, f"型号存疑：{r['说明']}{hint}")
                log.append((d.id, d.manufacturer, d.model, kind, r["建议型号"], r["说明"]))
            elif kind == "官网核实" and (d.verify_status != "官方型号" or d.source_url != r["来源"]):
                d.verify_status = "官方型号"
                d.source_url = r["来源"]
                add_note(d, f"官网核实：{r['说明']}")
                log.append((d.id, d.manufacturer, d.model, kind, r["来源"], r["说明"]))
            elif kind == "改为机框" and d.machine_class != "机框/刀箱":
                add_note(d, f"机型类别 {d.machine_class}→机框/刀箱：{r['说明']}")
                log.append((d.id, d.manufacturer, d.model, kind, f"{d.machine_class}→机框/刀箱", r["说明"]))
                d.machine_class = "机框/刀箱"
            elif kind == "型号不完整" and not r["规格ID"] and "型号不完整" not in (d.correction_note or ""):
                add_note(d, f"型号不完整：{r['说明']}")
                log.append((d.id, d.manufacturer, d.model, kind, "", r["说明"]))

        db.flush()
        fields = load_fields(db)
        gen_changes = Counter()
        for d in sorted(devs.values(), key=lambda x: x.id):
            r = sup.get(d.id)
            cur = (d.generation or "").strip() or None
            if r and r["代际"]:
                if r["代际"] != cur:
                    add_note(d, f"代际 {cur}→{r['代际']}（规格补充表：{r['说明']}）")
                    log.append((d.id, d.manufacturer, d.model, "代际(补充表)", f"{cur}→{r['代际']}", r["说明"]))
                    gen_changes[f"{cur}→{r['代际']}"] += 1
                    d.generation = r["代际"]
                continue
            if d.id in GEN_EXCLUDE:
                continue
            fs = fields.get(d.spec_product_id)
            if not fs:
                continue
            gen, ev = proposed_generation(cur, fs)
            if gen:
                add_note(d, f"代际 {cur}→{gen}（规格处理器：{ev}）")
                log.append((d.id, d.manufacturer, d.model, "代际(规格)", f"{cur}→{gen}", ev))
                gen_changes[f"{cur}→{gen}"] += 1
                d.generation = gen

        wb = Workbook()
        out = wb.active
        out.title = "修正明细"
        out.append(["ID", "厂商", "型号", "处理", "修改", "依据"])
        for row in log:
            out.append(list(row))
        for c in out[1]:
            c.font = Font(bold=True)
        for col, w in zip("ABCDEF", [7, 20, 30, 16, 30, 90]):
            out.column_dimensions[col].width = w
        out.freeze_panes = "A2"
        wb.save(OUT)

        kinds = Counter(r[3] for r in log)
        print(f"已输出 {OUT}")
        print("处理统计：", dict(kinds))
        print(f"代际修改 {sum(gen_changes.values())} 台：", dict(gen_changes.most_common(20)))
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

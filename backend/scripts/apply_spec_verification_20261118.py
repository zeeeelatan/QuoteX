"""采集包 4（待核设备规格核实）写库：路数、内存槽、盘位、高度 U、代际，以及非服务器类别。

取数规则（2026-11-21 用户确认）：
- 采集状态「已找到 / 部分找到」，来源等级 A / B，或 C 级且来源链接至少两条；
- 有核实结论（有差异 / 与库内一致）的行，以及部分找到但未填结论、已填规格值的行，按填了的字段写；
- 代际「其他」且处理器原文为 NVIDIA Grace 的写 GRACE（scripts/add_grace_generation.py 先建代际），其余「其他」只列出；
- 非服务器 → 机型类别「工控机」（不属于服务器定价范围），专属模型类别（小型机等）、机箱家族成员与型号不存在只列出；
- 路数、高度、代际变化时同步换结构模板 T-{形态}-{路数}S-D{内存代}，目标模板不存在的只列出；
- 修正说明写 MARK，fix_socket_counts.py 不再按规格页覆盖这些设备的路数。
预览列出每处改动与整机参考价变化，确认后加 --apply。可重复运行。

    venv/bin/python scripts/apply_spec_verification_20261118.py [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import load_workbook  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingTemplate  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.cpu_generation import GEN_DDR_ALLOWED, GEN_DDR_DEFAULT  # noqa: E402
from app.server_pricing.engine import NO_CPU_CLASSES, NOT_APPLICABLE_CLASSES, OUT_OF_SCOPE_CLASS  # noqa: E402

RESULT = (Path(__file__).resolve().parents[2] / "pilot" / "采集任务_20261118"
          / "4_待核设备规格核实_结果_2026-11-18.xlsx")
MARK = "规格核实采集包 4（2026-11-18）"
VERIFY_STATUS = "代际采集核实"
FIELDS = {"最大路数": "cpu_sockets", "内存槽数": "memory_slots", "最大盘位": "max_drives", "高度U": "rack_units"}
SPEC_VERDICTS = {"有差异（已填核实值）", "与库内一致", None}
GRACE_TEXT = re.compile(r"Grace|GH200|GB200", re.I)
STRUCT = re.compile(r"^T-(R\d|TW|BL|ND)-(\d)S(E?)-D(\d)$")


def text(v) -> str:
    return str(v).strip() if v is not None else ""


def number(v):
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def units_bucket(u: float) -> int:
    return 1 if u <= 1 else 2 if u <= 2 else 4 if u <= 4 else 5


def sockets_bucket(n: float) -> int:
    return 8 if n >= 8 else 4 if n >= 3 else int(n)


def accepted(r) -> str | None:
    """不合格原因；合格返回 None。"""
    if text(r.get("采集状态")) not in ("已找到", "部分找到"):
        return "无结果"
    level = text(r.get("来源等级"))
    links = [x for x in re.split(r"\s+", text(r.get("来源链接"))) if x.startswith("http")]
    if level not in ("A", "B", "C"):
        return f"来源等级 {level or '未填'}"
    if level == "C" and len(links) < 2:
        return "C 级只有一条来源"
    return None


def new_template(d: ServerDevice, known: set[str]) -> str | None:
    """按当前路数、高度、代际推结构模板；不是结构模板返回 None，目标不存在返回「缺模板 …」。"""
    m = STRUCT.match(d.template_id or "")
    if not m or not d.cpu_sockets:
        return None
    form, _, entry, ddr = m.groups()
    if form.startswith("R") and d.rack_units:
        form = f"R{units_bucket(float(d.rack_units))}"
    gen = (d.generation or "").strip()
    ddr = int(ddr)
    if gen in GEN_DDR_ALLOWED and ddr not in GEN_DDR_ALLOWED[gen]:
        ddr = GEN_DDR_DEFAULT.get(gen) or min(GEN_DDR_ALLOWED[gen])
    sockets = sockets_bucket(float(d.cpu_sockets))
    cand = f"T-{form}-{sockets}S{entry if sockets == 1 else ''}-D{ddr}"
    return cand if cand in known else f"缺模板 {cand}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    ws = load_workbook(RESULT, read_only=True)["采集清单"]
    rows = list(ws.iter_rows(values_only=True))
    data = [dict(zip(rows[0], r)) for r in rows[1:] if r and r[0] is not None]

    db = SessionLocal()
    try:
        known = {t.template_id for t in db.query(ServerPricingTemplate)}
        devices = {d.id: d for d in db.query(ServerDevice)}
        ctx0 = build_context(db)
        before = {i: ctx0.compute_device(d) for i, d in devices.items()}
        stats, manual, changes = Counter(), [], []

        for r in data:
            d = devices.get(int(r["ID"]))
            label = f"#{r['ID']} {text(r.get('厂商')).split('/')[0]} {text(r.get('型号'))}"
            why = "设备库无此 ID" if d is None else accepted(r)
            if why:
                stats[why] += 1
                continue
            verdict = text(r.get("核实结论")) or None
            cls = (d.machine_class or "").strip()
            level = text(r.get("来源等级"))
            if verdict == "机箱/刀箱":
                if cls in NO_CPU_CLASSES | NOT_APPLICABLE_CLASSES - {OUT_OF_SCOPE_CLASS}:
                    stats["机箱已在机箱类别"] += 1
                else:
                    manual.append(f"{label}：结论机箱 / 刀箱，库内类别「{cls}」")
                continue
            if verdict == "非服务器":
                if cls == OUT_OF_SCOPE_CLASS:
                    stats["非服务器已是工控机"] += 1
                elif cls in NO_CPU_CLASSES or d.chassis_family:
                    manual.append(f"{label}：结论非服务器，库内类别「{cls}」由专属模型 / 机箱家族维护")
                else:
                    changes.append((d, "machine_class", cls, OUT_OF_SCOPE_CLASS, level))
                continue
            if verdict == "型号不存在":
                manual.append(f"{label}：型号不存在（{text(r.get('备注'))[:60]}）")
                continue
            if verdict not in SPEC_VERDICTS:
                manual.append(f"{label}：结论「{verdict}」未处理")
                continue
            if cls in NO_CPU_CLASSES:
                stats["专属模型类别跳过"] += 1
                continue
            for col, attr in FIELDS.items():
                new = number(r.get(col))
                if new is None or (attr == "cpu_sockets" and new <= 0):
                    continue
                old = getattr(d, attr)
                if old is None or abs(float(old) - new) > 0.01:
                    changes.append((d, attr, old, new, level))
            gen = text(r.get("核实代际"))
            if gen == "其他":
                if GRACE_TEXT.search(text(r.get("处理器（原文）"))):
                    gen = "GRACE"
                else:
                    manual.append(f"{label}：代际「其他」（{text(r.get('处理器（原文）'))[:50]}）")
                    gen = ""
            if gen and gen != d.generation:
                changes.append((d, "generation", d.generation, gen, level))
            if gen and d.verify_status != VERIFY_STATUS:
                changes.append((d, "verify_status", d.verify_status, VERIFY_STATUS, level))

        touched: dict[int, list[str]] = {}
        for d, attr, old, new, level in changes:
            setattr(d, attr, new)
            if attr != "verify_status":
                touched.setdefault(d.id, []).append(f"{attr} {old}→{new:g}" if isinstance(new, float)
                                                    else f"{attr} {old}→{new}")
            else:
                touched.setdefault(d.id, [])
        for i in touched:
            d = devices[i]
            if (d.machine_class or "").strip() in NOT_APPLICABLE_CLASSES | NO_CPU_CLASSES:
                continue
            tid = new_template(d, known)
            if tid and tid.startswith("缺模板"):
                manual.append(f"#{i} {d.model}：{tid}（现 {d.template_id}），本台不写：{'，'.join(touched[i])}")
                for dd, attr, old, *_ in reversed(changes):
                    if dd.id == i:
                        setattr(dd, attr, old)
                touched[i] = None
            elif tid and tid != d.template_id:
                touched[i].append(f"模板 {d.template_id}→{tid}")
                d.template_id = tid
        skipped = {i for i, v in touched.items() if v is None}
        changes = [c for c in changes if c[0].id not in skipped]
        touched = {i: v for i, v in touched.items() if v is not None}
        for i, items in touched.items():
            d = devices[i]
            if MARK not in (d.correction_note or ""):
                note = f"{MARK}：{'，'.join(items)}" if items else f"{MARK}：核实与库内一致"
                d.correction_note = f"{d.correction_note}；{note}" if d.correction_note else note
        db.flush()

        ctx = build_context(db)
        moved = []
        for i in touched:
            b, a = before[i], ctx.compute_device(devices[i])
            if (b.get("reference_price"), b.get("price_status")) != (a.get("reference_price"), a.get("price_status")):
                moved.append((devices[i], b, a))
        for i, items in touched.items():
            if items:
                d = devices[i]
                print(f"  {i:>5} {d.manufacturer[:6]:<6} {d.model.replace(chr(10), ' ')[:28]:<28} {'，'.join(items)}")
        by_attr = Counter(attr for _, attr, *_ in changes)
        print(f"\n字段改动：{dict(by_attr)}；涉及 {len(touched)} 台，"
              f"换模板 {sum(1 for v in touched.values() if any(x.startswith('模板') for x in v))} 台")
        print(f"跳过：{dict(stats)}")
        ratios = sorted((a["reference_price"] or 0) / b["reference_price"]
                        for _, b, a in moved if b.get("reference_price") and a.get("reference_price"))
        if ratios:
            print(f"整机参考价变化 {len(moved)} 台，中位 ×{ratios[len(ratios) // 2]:.2f}，"
                  f"范围 ×{ratios[0]:.2f}~×{ratios[-1]:.2f}")
        for d, b, a in sorted(moved, key=lambda x: -abs((x[2].get("reference_price") or 0)
                                                       - (x[1].get("reference_price") or 0)))[:25]:
            print(f"  {d.id:>5} {d.model.replace(chr(10), ' ')[:30]:<30} {b.get('reference_price')} → "
                  f"{a.get('reference_price')}  {b.get('price_status')} → {a.get('price_status')}")
        if manual:
            print(f"\n需人工处理 {len(manual)} 条：")
            for x in manual:
                print("  " + x)
        if args.apply:
            db.commit()
            print("\n已写库。下一步：verify_generations.py --apply 对齐代际依据")
        else:
            db.rollback()
            print("\n预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

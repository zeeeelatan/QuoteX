"""采集包 4（待核设备规格核实）结果复核，只读。

按采集标准逐行检查：ID 与清单 / 设备库对应、状态与结论是否自洽、数字列格式、来源等级（C 级需两条独立来源）、
证据文件是否存在、核实代际与处理器原文是否一致；再把可用的核实值与设备库当前值对比，统计会改动的字段。

    venv/bin/python scripts/review_spec_verification.py [结果文件]
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402

PACK = ROOT.parent / "pilot" / "采集任务_20261118"
TASK = PACK / "4_待核设备规格核实.xlsx"
FIELDS = {  # 结果列 → (设备库字段, 库内对照列)
    "最大路数": ("cpu_sockets", "库内路数"),
    "内存槽数": ("memory_slots", "库内内存槽"),
    "最大盘位": ("max_drives", "库内盘位"),
    "高度U": ("rack_units", "库内高度U"),
    "核实代际": ("generation", "库内代际"),
}
NUMERIC = ("高度U", "最大路数", "内存槽数", "最大盘位", "最大GPU数")
NO_SPEC = {"机箱/刀箱", "非服务器", "型号不存在"}
# 处理器原文关键词 → 应填代际（只做明显矛盾检查）
GEN_HINTS = [
    (r"(?i)xeon\s*6|至强\s*6|6[579]\d\dP|6[579]\d\dE", "XEON6"),
    (r"(?i)5th gen.*epyc|epyc\s*9[0-9]{2}5|第五代.*epyc|turin", "AMD9"),
    (r"(?i)4th gen.*epyc|epyc\s*9[0-9]{3}|第四代.*epyc|genoa|bergamo|siena|epyc\s*8\d{3}", "AMD9"),
    (r"(?i)epyc\s*7\d{2}|2nd gen.*epyc|3rd gen.*epyc|rome|milan|naples", "AMD"),
    (r"(?i)第\s*[45]\s*代.*至强可扩展|[45]th gen.*xeon scalable|sapphire|emerald", "SPR"),
    (r"(?i)第\s*3\s*代.*至强可扩展|3rd gen.*xeon scalable|ice lake", "ICX"),
    (r"(?i)第\s*2\s*代.*至强可扩展|2nd gen.*xeon scalable|cascade", "CL"),
    (r"(?i)e5-2[6-9]\d\d\s*v[34]|e5-26\d\d\s*v[34]", "HSW"),
    (r"(?i)e5-2[4-6]\d\d\s*v?2?\b(?!\s*v[34])", "SNB"),
    (r"(?i)鲲鹏|kunpeng", "KP"),
    (r"(?i)海光|hygon", "HYGON"),
]


def num(v):
    if v is None or v == "":
        return None, True
    if isinstance(v, (int, float)):
        return float(v), True
    s = str(v).strip()
    return (float(s), True) if re.fullmatch(r"\d+(\.\d+)?", s) else (None, False)


def evidence_index() -> set:
    names = set()
    for d in PACK.rglob("*"):
        if d.is_file():
            names.add(d.name)
    return names


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted(PACK.glob("4_待核设备规格核实_结果_*.xlsx"))[-1]
    ws = openpyxl.load_workbook(path, read_only=True)["采集清单"]
    rows = list(ws.iter_rows(values_only=True))
    head = rows[0]
    data = [dict(zip(head, r)) for r in rows[1:] if any(v not in (None, "") for v in r)]
    task_rows = list(openpyxl.load_workbook(TASK, read_only=True)["采集清单"].iter_rows(values_only=True))
    task_ids = {r[0] for r in task_rows[1:] if r and r[0] is not None}
    ev = evidence_index()

    db = SessionLocal()
    devices = {d.id: d for d in db.query(ServerDevice).all()}
    print(f"结果 {len(data)} 行；原清单 {len(task_ids)} 行")

    issues = defaultdict(list)
    usable, extra = [], []
    for r in data:
        rid = r["ID"]
        tag = f"{rid} {r['厂商']} {r['型号']}"
        dev = devices.get(int(rid)) if str(rid).isdigit() else None
        if rid not in task_ids:
            extra.append(r)
        if dev is None:
            issues["ID 不在设备库"].append(tag)
            continue
        if (r.get("型号") or "").strip() != (dev.model or "").strip():
            issues["型号与设备库不一致（ID 对错行）"].append(f"{tag} ≠ 库内 {dev.model}")
        status, verdict, level = r.get("采集状态"), r.get("核实结论"), r.get("来源等级")
        if status == "无结果":
            if verdict or any(r.get(k) not in (None, "") for k in NUMERIC):
                issues["无结果却填了结论或规格"].append(tag)
            if not (r.get("备注") or "").strip():
                issues["无结果未写检索过程"].append(tag)
            continue
        if status in ("已找到", "部分找到") and not verdict:
            issues["已找到 / 部分找到但没填核实结论"].append(tag)
        if not r.get("来源链接"):
            issues["缺来源链接"].append(tag)
        files = [f.strip() for f in re.split(r"[；;，,\n]", r.get("证据文件") or "") if f.strip()]
        if not files:
            issues["缺证据文件"].append(tag)
        elif not any(f in ev for f in files):
            issues["证据文件在交付目录里找不到"].append(f"{tag}：{files[0]}")
        bad = [k for k in NUMERIC if not num(r.get(k))[1]]
        if bad:
            issues["数字列不是纯数字"].append(f"{tag}：" + "、".join(f"{k}={r.get(k)}" for k in bad))
        if verdict in NO_SPEC:
            usable.append((r, dev))
            continue
        raw = r.get("处理器（原文）") or ""
        gen = r.get("核实代际")
        for pat, want in GEN_HINTS:
            if re.search(pat, raw):
                if gen and gen != want and not (want == "SPR" and gen == "SPR"):
                    issues["核实代际与处理器原文矛盾"].append(f"{tag}：原文「{raw[:40]}」填 {gen}，应为 {want}")
                break
        if verdict == "与库内一致":
            diffs = [k for k, (_, col) in FIELDS.items()
                     if r.get(k) not in (None, "") and str(num(r.get(k))[0] if k != "核实代际" else r.get(k))
                     != str(num(r.get(col))[0] if k != "核实代际" else r.get(col))]
            if diffs:
                issues["选「与库内一致」但核实值与库内对照列不同"].append(f"{tag}：" + "、".join(diffs))
        if level == "C":
            issues["C 级来源（需两条独立来源）"].append(f"{tag}：{(r.get('来源链接') or '')[:60]}")
        usable.append((r, dev))

    print(f"清单外新增行 {len(extra)} 行（P{Counter(r['优先级'] for r in extra)}）")
    in_db = sum(1 for r in extra if str(r['ID']).isdigit() and int(r['ID']) in devices)
    print(f"  其中 ID 在设备库 {in_db} 行；状态 {Counter(r['采集状态'] for r in extra)}")
    print("\n问题汇总：")
    for k, v in sorted(issues.items(), key=lambda x: -len(x[1])):
        print(f"  {k}：{len(v)}")
        for s in v[:4]:
            print(f"    - {s}")

    print("\n与设备库当前值对比（有结论且非机箱 / 非服务器的行）：")
    change = Counter()
    fill = Counter()
    samples = defaultdict(list)
    for r, dev in usable:
        if r.get("核实结论") in NO_SPEC:
            continue
        for col, (attr, _) in FIELDS.items():
            v = r.get(col)
            if v in (None, ""):
                continue
            new = v if attr == "generation" else num(v)[0]
            cur = getattr(dev, attr)
            if new is None:
                continue
            if cur in (None, ""):
                fill[col] += 1
            elif (cur != new) if attr == "generation" else abs(float(cur) - float(new)) > 0.01:
                change[col] += 1
                samples[col].append(f"{dev.id} {dev.model}：{cur} → {new}")
    for col in FIELDS:
        print(f"  {col}：改 {change[col]} 台，补空 {fill[col]} 台")
        for s in samples[col][:3]:
            print(f"    - {s}")
    print(f"\n结论分布：{Counter(r.get('核实结论') for r in data)}")
    print(f"可进入写库评估：{len(usable)} 行（含机箱 / 非服务器 {sum(1 for r, _ in usable if r.get('核实结论') in NO_SPEC)}）")
    db.close()


if __name__ == "__main__":
    main()

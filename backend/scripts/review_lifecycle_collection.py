"""采集包 3（生命周期与第三方维保）结果复核，只读。

按采集标准逐行检查：ID 与清单 / 设备库对应、状态与填写是否自洽、日期格式与先后顺序、厂商原文日期名称与所填日期一致
（华为 / 联想 EOS 为停保）、日期依据类型「推断」须写规则、第三方维保「有限制 / 不可行」须写原因、
来源等级（C 级须第二来源）、证据文件是否存在、同一链接覆盖的型号；再与设备库当前日期对比，统计会改动的字段。

    venv/bin/python scripts/review_lifecycle_collection.py [结果文件]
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
TASK = PACK / "3_生命周期与第三方维保采集.xlsx"
DATE_COLS = ("上市日期", "停售日期", "停保日期")
DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
FEASIBLE = {"可行", "有限制", "不可行"}
TYPES = {"官方EOL公告", "官方生命周期页", "官方产品页或规格书", "第三方汇总", "推断"}
# 原文日期名称里的停售 / 停保关键词（华为 / 联想 EOS = 停保；EOFS 不是停保）
SALE_WORDS = re.compile(r"(?i)\bEOM\b|End[- ]of[- ]Sales?|End[- ]of[- ]Marketing|Last Order|WFM|Withdraw|停售|停产|停止销售|EOL\b")
SERVICE_WORDS = re.compile(r"(?i)EOSL|End[- ]of[- ]Service|End[- ]of[- ]Support|Last Date of Support|Wartung|\bEOS\b(?!\s*L)|停保|停止服务")
ANY_DATE = re.compile(r"(\d{4})[-/.年](\d{1,2})(?:[-/.月](\d{1,2}))?")
DMY = re.compile(r"\b(\d{1,2})[-/. ]([A-Za-z]{3,9}|\d{1,2})[-/., ]+(\d{4})\b")
MDY = re.compile(r"\b([A-Za-z]{3,9})\.? (\d{1,2}),? (\d{4})\b")
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def text(v) -> str:
    return str(v).strip() if v is not None else ""


def norm_date(v) -> tuple[str, bool]:
    """返回 (规范文本, 格式是否合格)。Excel 日期对象按 YYYY-MM-DD。"""
    if v in (None, ""):
        return "", True
    if hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d"), True
    s = text(v)
    if isinstance(v, (int, float)) and 1980 <= v <= 2040:
        return str(int(v)), True
    return s, bool(DATE_RE.match(s))


def key(s: str) -> tuple:
    parts = [int(x) for x in s.split("-")]
    return tuple(parts + [0] * (3 - len(parts)))


def dates_in(s: str) -> set[str]:
    out = set()
    for y, m, d in ANY_DATE.findall(s or ""):
        out.add(f"{y}-{int(m):02d}" + (f"-{int(d):02d}" if d else ""))
    for d, m, y in DMY.findall(s or ""):
        mm = MONTHS.get(m[:3].lower()) if m.isalpha() else int(m)
        if mm and 1 <= mm <= 12:
            out.add(f"{y}-{mm:02d}-{int(d):02d}")
    for m, d, y in MDY.findall(s or ""):
        mm = MONTHS.get(m[:3].lower())
        if mm:
            out.add(f"{y}-{mm:02d}-{int(d):02d}")
    return out


def evidence_index() -> set[str]:
    return {str(p.relative_to(PACK)) for p in PACK.rglob("*") if p.is_file()} | \
           {p.name for p in PACK.rglob("*") if p.is_file()}


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted(PACK.glob("3_生命周期与第三方维保采集_结果_*.xlsx"))[-1]
    rows = list(openpyxl.load_workbook(path, read_only=True)["采集清单"].iter_rows(values_only=True))
    head = rows[0]
    data = [dict(zip(head, r)) for r in rows[1:] if r and r[0] is not None]
    task_rows = list(openpyxl.load_workbook(TASK, read_only=True)["采集清单"].iter_rows(values_only=True))
    task_head = task_rows[0]
    task_ids = {r[0] for r in task_rows[1:] if r and r[0] is not None}
    ev = evidence_index()
    db = SessionLocal()
    devices = {d.id: d for d in db.query(ServerDevice)}

    print(f"结果 {len(data)} 行；原清单 {len(task_ids)} 行；表头{'一致' if head == task_head else '有改动'}")
    ids = Counter(r["ID"] for r in data)
    dup = [i for i, n in ids.items() if n > 1]
    print(f"重复 ID {len(dup)}：{dup[:10]}；清单外 {len(set(ids) - task_ids)}；缺行 {len(task_ids - set(ids))}")
    print(f"采集状态：{Counter(text(r.get('采集状态')) for r in data)}")
    print(f"按优先级：{ {p: dict(Counter(text(r.get('采集状态')) for r in data if r.get('优先级') == p)) for p in ('P1', 'P2', 'P3')} }")

    issues = defaultdict(list)
    link_rows = defaultdict(list)
    filled = []
    for r in data:
        rid = r["ID"]
        tag = f"{rid} {text(r.get('厂商')).split('/')[0]} {text(r.get('型号'))}"
        dev = devices.get(int(rid)) if str(rid).isdigit() else None
        if dev is None:
            issues["ID 不在设备库"].append(tag)
        elif text(r.get("型号")) != text(dev.model):
            issues["型号与设备库不一致"].append(f"{tag} ≠ 库内 {dev.model}")
        status = text(r.get("采集状态"))
        dates = {c: norm_date(r.get(c)) for c in DATE_COLS}
        has_date = any(v for v, _ in dates.values())
        feas = text(r.get("第三方维保可行性"))
        if status in ("未开始", ""):
            if has_date or feas:
                issues["未开始却有填写"].append(tag)
            continue
        if status == "无结果":
            if has_date:
                issues["无结果却填了日期"].append(tag)
            if not text(r.get("备注")):
                issues["无结果未写检索过程"].append(tag)
            if not feas:
                continue
        if status in ("已找到", "部分找到") and not has_date and not feas:
            issues["已找到 / 部分找到但日期和维保都没填"].append(tag)
        if status == "已找到" and not has_date:
            issues["已找到但没有日期"].append(tag)
        bad = [f"{c}={r.get(c)}" for c, (_, ok) in dates.items() if not ok]
        if bad:
            issues["日期格式不对"].append(f"{tag}：{'、'.join(bad)}")
        seq = [(c, v) for c, (v, ok) in dates.items() if v and ok]
        for (c1, v1), (c2, v2) in zip(seq, seq[1:]):
            if key(v1) > key(v2):
                issues["日期先后颠倒"].append(f"{tag}：{c1} {v1} > {c2} {v2}")
        for c, (v, ok) in dates.items():
            if v and ok and not (1985 <= key(v)[0] <= 2040):
                issues["日期年份不合理"].append(f"{tag}：{c} {v}")
        typ = text(r.get("日期依据类型"))
        if has_date and not typ:
            issues["有日期但没填日期依据类型"].append(tag)
        if typ and typ not in TYPES:
            issues["日期依据类型不在选项内"].append(f"{tag}：{typ}")
        if typ == "推断" and not re.search(r"规则|政策|policy|后\s*\d+\s*年", text(r.get("备注")), re.I):
            issues["推断但备注没写规则"].append(tag)
        names = text(r.get("厂商原文日期名称"))
        if has_date and not names:
            issues["有日期但没抄厂商原文日期名称"].append(tag)
        in_names = dates_in(names)
        for c in ("停售日期", "停保日期"):
            v = dates[c][0]
            if v and in_names and not any(x.startswith(v) or v.startswith(x) for x in in_names):
                issues["所填日期在原文日期名称里找不到"].append(f"{tag}：{c} {v}｜{names[:60]}")
        # 原文只出现停售类名称，却填了停保（或反之）
        if dates["停保日期"][0] and names and SALE_WORDS.search(names) and not SERVICE_WORDS.search(names):
            issues["原文只有停售类名称却填了停保日期"].append(f"{tag}：{names[:60]}")
        if text(r.get("厂商")).startswith(("华为", "联想", "超聚变")) and re.search(r"\bEOS\b", names):
            m = re.search(r"\bEOS\b\D{0,12}(\d{4}[-/.]\d{1,2}(?:[-/.]\d{1,2})?)", names)
            if m:
                eos = sorted(dates_in(m.group(1)))[0]
                if dates["停售日期"][0] and dates["停售日期"][0].startswith(eos[:7]) and not dates["停保日期"][0].startswith(eos[:7]):
                    issues["华为 / 联想 EOS 被填成停售"].append(f"{tag}：{names[:60]}")
        if feas and feas not in FEASIBLE:
            issues["第三方维保可行性不在选项内"].append(f"{tag}：{feas}")
        if feas in ("有限制", "不可行") and not text(r.get("限制原因")):
            issues["有限制 / 不可行但没写限制原因"].append(tag)
        level = text(r.get("来源等级"))
        link = text(r.get("来源链接"))
        if not link:
            issues["缺来源链接"].append(tag)
        if level not in ("A", "B", "C"):
            issues["来源等级未填或不在选项"].append(f"{tag}：{level}")
        if level == "C" and not text(r.get("第二来源链接")):
            issues["C 级没有第二来源"].append(tag)
        files = [f.strip() for f in re.split(r"[；;，,\n]", text(r.get("证据文件"))) if f.strip()]
        if not files:
            issues["缺证据文件"].append(tag)
        elif not any(f in ev or Path(f).name in ev for f in files):
            issues["证据文件找不到"].append(f"{tag}：{files[0]}")
        for l in link.split():
            link_rows[l].append(r)
        filled.append((r, dev, dates))

    print("\n问题汇总：")
    for k, v in sorted(issues.items(), key=lambda x: -len(x[1])):
        print(f"  {k}：{len(v)}")
        for s in v[:5]:
            print(f"    - {s}")

    print(f"\n有填写的行 {len(filled)}：日期依据类型 {Counter(text(r.get('日期依据类型')) for r, *_ in filled)}")
    print(f"  来源等级 {Counter(text(r.get('来源等级')) for r, *_ in filled)}")
    print(f"  第三方维保 {Counter(text(r.get('第三方维保可行性')) for r, *_ in filled)}")
    print(f"  限制原因 {Counter(text(r.get('限制原因')) for r, *_ in filled if text(r.get('限制原因')))}")
    print(f"  有上市 {sum(1 for *_, d in filled if d['上市日期'][0])}，有停售 {sum(1 for *_, d in filled if d['停售日期'][0])}，"
          f"有停保 {sum(1 for *_, d in filled if d['停保日期'][0])}")
    print(f"  厂商 {Counter(text(r.get('厂商')).split('/')[0] for r, *_ in filled).most_common(15)}")

    big = sorted(((l, rs) for l, rs in link_rows.items() if len(rs) >= 15), key=lambda x: -len(x[1]))
    print(f"\n同一链接复用 ≥15 行的 {len(big)} 个：")
    for l, rs in big[:8]:
        print(f"  {len(rs)} 行 {l[:90]}  例：{'、'.join(text(r.get('型号')) for r in rs[:4])}")

    change = Counter()
    samples = defaultdict(list)
    for r, dev, dates in filled:
        if dev is None:
            continue
        for c, attr in (("上市日期", "release_date"), ("停售日期", "eos_date"), ("停保日期", "eosl_date")):
            v = dates[c][0]
            if not v:
                continue
            cur = getattr(dev, attr)
            cur = cur.strftime("%Y-%m-%d") if hasattr(cur, "strftime") else text(cur)
            if not cur:
                change[c + " 补空"] += 1
            elif not (cur.startswith(v) or v.startswith(cur[:len(v)])) or cur[:4] != v[:4]:
                change[c + " 改"] += 1
                if cur and abs(int(cur[:4]) - int(v[:4])) >= 3:
                    samples[c].append(f"{dev.id} {dev.model}：{cur} → {v}（{dev.date_basis}）")
    print(f"\n与设备库对比：{dict(change)}")
    for c, s in samples.items():
        print(f"  {c} 相差 ≥3 年 {len(s)} 台，例：")
        for x in s[:5]:
            print(f"    - {x}")
    db.close()


if __name__ == "__main__":
    main()

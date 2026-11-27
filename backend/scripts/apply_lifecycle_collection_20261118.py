"""采集包 3（生命周期与第三方维保）写库：上市 / 停售 / 停保日期、日期依据、第三方维保。

取数规则（2026-11-21 用户确认）：
- 采集状态「已找到 / 部分找到」（无结果行只取第三方维保），来源等级 A / B，或 C 级且有第二来源链接；
- 上市日期按原文精度存（YYYY / YYYY-MM / YYYY-MM-DD）；停售、停保只到月或年的按期末存，日期依据注明原文精度；
- 日期依据：写明哪几个日期来自采集及依据类型；停售或停保仍为代际推算的保留「代际推算」字样，
  引擎据此仍按「待核（日期推算）」处理（D-036）；核实的停售晚于推算停保时，清掉推算停保；
- 第三方维保：可行→是、有限制→有限制、不可行→否，说明写限制原因与备注摘要；
  HPE「管理软件许可绑定」改为「固件或补丁需原厂授权」（Gen8 起 SPP 下载需有效保修或合同），采集原填写进说明。
预览列出改动与生命周期状态变化，确认后加 --apply。可重复运行。

    venv/bin/python scripts/apply_lifecycle_collection_20261118.py [--apply]
"""
from __future__ import annotations

import argparse
import calendar
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import load_workbook  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

RESULT = (Path(__file__).resolve().parents[2] / "pilot" / "采集任务_20261118"
          / "3_生命周期与第三方维保采集_结果_2026-11-18.xlsx")
TAG = "采集包3"
INFERRED = "代际推算"
THIRD = {"可行": "是", "有限制": "有限制", "不可行": "否"}
HPE_FIX = ("管理软件许可绑定", "固件或补丁需原厂授权",
           "HPE 自 2014 年起 Gen8 及以后机型 SPP 下载需有效保修或服务合同（采集标准第 6 条）")
DATE_RE = re.compile(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$")


def text(v) -> str:
    return str(v).strip() if v is not None else ""


def parse(v) -> tuple[str, str] | None:
    """返回 (原文规范文本, 精度 日 / 月 / 年)。"""
    if v in (None, ""):
        return None
    if hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d"), "日"
    s = str(int(v)) if isinstance(v, (int, float)) else text(v)
    m = DATE_RE.match(s)
    if not m:
        return None
    return s, "日" if m.group(3) else "月" if m.group(2) else "年"


def period_end(s: str) -> date:
    y, *rest = (int(x) for x in s.split("-"))
    if len(rest) == 2:
        return date(y, rest[0], rest[1])
    if len(rest) == 1:
        return date(y, rest[0], calendar.monthrange(y, rest[0])[1])
    return date(y, 12, 31)


def accepted(r) -> bool:
    level = text(r.get("来源等级"))
    if level in ("A", "B"):
        return True
    return level == "C" and bool(text(r.get("第二来源链接")))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    rows = list(load_workbook(RESULT, read_only=True)["采集清单"].iter_rows(values_only=True))
    data = [dict(zip(rows[0], r)) for r in rows[1:] if r and r[0] is not None]

    db = SessionLocal()
    try:
        devices = {d.id: d for d in db.query(ServerDevice)}
        ctx0 = build_context(db)
        before = {i: ctx0.compute_device(d).get("lifecycle_status") for i, d in devices.items()}
        stats, changes, notes = Counter(), [], {}
        for r in data:
            status = text(r.get("采集状态"))
            d = devices.get(int(r["ID"]))
            if status not in ("已找到", "部分找到", "无结果") or d is None:
                stats["未开始 / 不在库" if d is None or status != "无结果" else status] += 1
                continue
            if not accepted(r):
                stats["无结果" if status == "无结果" else "来源不合格"] += 1
                continue
            typ = text(r.get("日期依据类型")) or "官方资料"
            got = {}
            if status != "无结果":
                for col, attr in (("上市日期", "release_date"), ("停售日期", "eos_date"), ("停保日期", "eosl_date")):
                    p = parse(r.get(col))
                    if p:
                        got[attr] = p
            new = {}
            if "release_date" in got:
                new["release_date"] = got["release_date"][0]
            for attr in ("eos_date", "eosl_date"):
                if attr in got:
                    new[attr] = period_end(got[attr][0])
            old_inferred = INFERRED in (d.date_basis or "")
            if got:
                inferred_left = [lbl for attr, lbl in (("eos_date", "停售"), ("eosl_date", "停保"))
                                 if attr not in got and old_inferred and getattr(d, attr) is not None]
                if "eos_date" in new and "eosl_date" not in got and d.eosl_date and d.eosl_date < new["eos_date"]:
                    new["eosl_date"] = None
                    inferred_left = [x for x in inferred_left if x != "停保"]
                labels = [lbl for attr, lbl in (("release_date", "上市"), ("eos_date", "停售"), ("eosl_date", "停保"))
                          if attr in got]
                coarse = [f"{lbl}到{got[attr][1]}" for attr, lbl in (("eos_date", "停售"), ("eosl_date", "停保"))
                          if attr in got and got[attr][1] != "日"]
                basis = f"{TAG}：{'、'.join(labels)} {typ}" + (f"（{'，'.join(coarse)}）" if coarse else "")
                if inferred_left:
                    basis += f"；{'、'.join(inferred_left)}{INFERRED}"
                new["date_basis"] = basis[:64]
            feas = text(r.get("第三方维保可行性"))
            if feas in THIRD:
                reason = text(r.get("限制原因"))
                extra = ""
                if text(r.get("厂商")).startswith("惠普") and reason == HPE_FIX[0]:
                    reason, extra = HPE_FIX[1], f"（采集原填「{HPE_FIX[0]}」；{HPE_FIX[2]}）"
                note = f"{TAG}（{text(r.get('来源等级'))} 级）：{feas}" + (f"，{reason}" if reason else "") + extra
                remark = re.sub(r"\s+", " ", text(r.get("备注")))
                new["third_party"] = THIRD[feas]
                new["third_party_note"] = f"{note}。{remark[:300]}"
            diff = [(k, getattr(d, k), v) for k, v in new.items() if getattr(d, k) != v]
            if not diff:
                stats["无变化"] += 1
                continue
            for k, old, v in diff:
                setattr(d, k, v)
                changes.append((d, k, old, v))
            notes[d.id] = "，".join(f"{k} {o}→{v}" for k, o, v in diff if k not in ("third_party_note",))
        for i, n in notes.items():
            d = devices[i]
            mark = f"{TAG}生命周期（2026-11-18）"
            if mark not in (d.correction_note or ""):
                d.correction_note = f"{d.correction_note}；{mark}" if d.correction_note else mark
        db.flush()

        ctx = build_context(db)
        moved = Counter()
        for i in notes:
            a = ctx.compute_device(devices[i]).get("lifecycle_status")
            if a != before[i]:
                moved[f"{before[i]} → {a}"] += 1
        for i, n in list(notes.items())[:40]:
            print(f"  {i:>5} {devices[i].model.replace(chr(10), ' ')[:26]:<26} {n[:150]}")
        print(f"\n改动设备 {len(notes)} 台；字段 {dict(Counter(k for _, k, *_ in changes))}")
        print(f"跳过：{dict(stats)}")
        print(f"三方维保写入：{dict(Counter(v for _, k, _, v in changes if k == 'third_party'))}")
        print("生命周期状态变化：")
        for k, n in moved.most_common():
            print(f"  {k}：{n}")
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

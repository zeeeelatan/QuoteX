"""采集包 7 复核汇总（只读，不写库）：读 pilot/采集任务_20261118/7_刀箱部件与整框价格采集_结果_*.xlsx 全部批次。

- 价格折人民币含税：价格列优先；否则原币价格 × 汇率（FX_USD / FX_CAD / FX_EUR 参数）× K_VAT（不含税时），
  境外二手翻新价再 × K_CH_USED（折国内二手，D-064）；
- 是否可用（采集标准「来源等级」）：A / B 级一条即可；C 级要 ≥2 条独立来源（停产二手价按标准要 ≥3 条取中位）；
- 每个刀片家族拼「标配空机箱」估算 = 机箱本体 + 未含在本体的电源 / 风扇 / 管理模块 × 最大数量，与模型现价对比；
  缺价的部件列出，不估。
    venv/bin/python scripts/review_chassis_collection.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerPricingParam  # noqa: E402

DIR = Path(__file__).resolve().parents[2] / "pilot" / "采集任务_20261118"
PATTERN = "7_刀箱部件与整框价格采集_结果_*.xlsx"
FX_KEYS = {"USD": "FX_USD", "CAD": "FX_CAD", "EUR": "FX_EUR"}
CHASSIS_PARTS = ("电源", "风扇", "管理模块")


def num(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def load_rows():
    rows = {}
    for path in sorted(DIR.glob(PATTERN)):
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True)["采集清单"]
        it = ws.iter_rows(values_only=True)
        head = list(next(it))
        for r in it:
            if not r or not r[0]:
                continue
            rec = dict(zip(head, r))
            if rec.get("采集状态") in (None, "未开始"):
                continue
            key = (rec["编号"], rec.get("部件型号 / PN（原文）"))
            rec["批次文件"] = path.name
            rows[key] = rec
    return list(rows.values())


def to_cny(rec, params):
    if num(rec.get("价格")) is not None:
        return num(rec["价格"]), "价格列"
    raw = num(rec.get("原币价格"))
    if raw is None:
        return None, None
    cur = (rec.get("原币种") or "CNY").upper()
    fx = 1.0 if cur == "CNY" else params.get(FX_KEYS.get(cur, ""))
    if fx is None:
        return None, f"缺 {cur} 汇率"
    vat = params.get("K_VAT", 1.13) if rec.get("是否含税") == "不含税" else 1.0
    used = params.get("K_CH_USED", 0.6) if cur != "CNY" and rec.get("价格类型") == "二手翻新价" else 1.0
    how = f"{raw:g} {cur} × {fx:g}" + (f" × {vat:g}" if vat != 1 else "") + (f" × K_CH_USED {used:g}" if used != 1 else "")
    return round(raw * fx * vat * used), how


def usable(rec) -> str:
    level = (rec.get("来源等级") or "").upper()
    links = sum(1 for k in ("来源链接", "第二来源链接", "第三来源链接") if rec.get(k))
    n = int(num(rec.get("样本数")) or 0)
    used = rec.get("价格类型") == "二手翻新价"
    if used and n < 3:
        return f"不足（二手 {n} 条，需 ≥3）"
    if level in ("A", "B"):
        return "可用"
    return "可用" if max(n, links) >= 2 else "不足（C 级单一来源）"


def main() -> None:
    db = SessionLocal()
    try:
        params = {p.name: p.value for p in db.query(ServerPricingParam) if p.name and p.value is not None}
    finally:
        db.close()
    rows = load_rows()
    if not rows:
        print("没有已采集的行")
        return
    fams = defaultdict(dict)
    print(f"已采集 {len(rows)} 行（文件：{', '.join(sorted({r['批次文件'] for r in rows}))}）\n")
    print("编号  家族 / 部件角色  PN  人民币含税  折算  判定")
    for r in sorted(rows, key=lambda x: x["编号"]):
        cny, how = to_cny(r, params)
        r["_cny"], r["_ok"] = cny, usable(r) if cny is not None else "—"
        fams[r["机箱家族"]].setdefault(r["部件角色"], []).append(r)
        included = "含在本体" if r.get("是否含在机箱本体") == "是" else ""
        print(f"{r['编号']}  {r['机箱家族']} / {r['部件角色']}  {r.get('部件型号 / PN（原文）') or ''}  "
              f"{cny if cny is not None else included or '无价'}  {how or ''}  {r['_ok']}")

    print("\n标配空机箱估算（机箱本体 + 未含在本体的电源 / 风扇 / 管理模块 × 最大数量）")
    for fam, roles in fams.items():
        body = roles.get("机箱本体", [None])[0]
        if not body or body["_cny"] is None:
            continue
        total, gaps, parts = body["_cny"], [], [f"本体 {body['_cny']:,}"]
        for role in CHASSIS_PARTS:
            r = (roles.get(role) or [None])[0]
            if r is None:
                gaps.append(f"{role}未采")
                continue
            have = int(num(r.get("基础型号随附数量")) or 0)
            cap = int(num(r.get("最大数量")) or 0)
            extra = max(cap - have, 0) if r.get("是否含在机箱本体") == "是" else (cap or have)
            if extra and r["_cny"] is None:
                gaps.append(f"{role}缺单价")
            elif extra:
                total += extra * r["_cny"]
                parts.append(f"{role} {extra}×{r['_cny']:,}")
            elif not cap:
                gaps.append(f"{role}缺最大数量")
        model = num(body.get("模型现价"))
        ratio = f"，模型现价 {model:,.0f}，估算 / 模型 = {total / model:.2f}" if model else ""
        print(f"- {fam}：{' + '.join(parts)} = {total:,.0f}{ratio}" + (f"（不完整：{'、'.join(gaps)}）" if gaps else ""))


if __name__ == "__main__":
    main()

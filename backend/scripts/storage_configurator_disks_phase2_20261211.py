"""第二段试算：国内电商中位数给缺价硬盘规格件定价，补齐剩余 37 个型号选项，不写库。

前提：第一段已写库（main 67e0b5b）——135 硬盘具体件 + 软件许可具体件 + 38 型号 bom_complete。
本脚本：
  1. 读取 storage_disk_prices_20261211/disk_spec_prices_cn_20261211.json
  2. 事务内给有中位数的规格件写价（渠道公开价），并同步挂在其下的具体件价
  3. 为仍未配齐的 37 个型号挂硬盘/软件许可选项，默认盘规格件有价则置 bom_complete
  4. 试算新旧价 → 写出 Excel 第二段页
  5. 一律 rollback，不 commit

  cd backend && python -m scripts.storage_configurator_disks_phase2_20261211
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(SCRIPTS))

from app.database import SessionLocal  # noqa: E402
from app.models.pricing_catalog import PartPriceEvidence  # noqa: E402
from app.models.storage_pricing import StorageDevice, StorageDeviceOption, StoragePricingPart  # noqa: E402

from storage_configurator_disks_20261211 import (  # noqa: E402
    GROUP,
    MODEL_PLAN,
    REMARK_TAG,
    STAMP,
    XLSX,
    Planner,
    _delta,
    apply_plan,
    price_rows,
)

TZ = ZoneInfo("Asia/Shanghai")
PRICE_JSON = SCRIPTS / "storage_disk_prices_20261211" / "disk_spec_prices_cn_20261211.json"
XLSX_P2 = ROOT / "outputs" / f"存储配置器补硬盘件_第二段试算_{STAMP.replace('-', '')}.xlsx"
ORDER_CODE = f"storage-disk-cn-ecommerce-{STAMP.replace('-', '')}"


def load_prices() -> Dict[str, Any]:
    data = json.loads(PRICE_JSON.read_text(encoding="utf-8"))
    assert data.get("tax_included") is True
    return data


def apply_spec_prices(db, price_data: Dict[str, Any], *, commit_mode: bool = False) -> Dict[str, Dict[str, Any]]:
    """写规格件价 + 同步具体件价 + 证据行。仅 write_ok（中位数且样本≥2，或未复核但已有合格样本）的规格件。"""
    applied: Dict[str, Dict[str, Any]] = {}
    for spec in price_data["specs"]:
        pn = spec["spec_pn"]
        if not spec.get("write_ok", False):
            continue
        med = spec.get("median_cny")
        if med is None:
            continue
        med = float(med)
        part = db.query(StoragePricingPart).filter_by(pn=pn).one_or_none()
        if part is None:
            raise SystemExit(f"规格件不存在：{pn}")
        if part.price_value is not None or part.price_formula:
            raise SystemExit(f"规格件已有价，勿覆盖：{pn} = {part.price_value}/{part.price_formula}")
        part.price_value = med
        part.price_nature = "固定价"
        part.price_source = "渠道公开价"
        part.price_date = STAMP
        mode_txt = "写库" if commit_mode else "试算不写库"
        remark_extra = (
            f"{REMARK_TAG}第二段采价：国内电商/比价站全新含税中位数 ¥{med:g}，"
            f"样本 {spec.get('n_listings', 0)} 条；{mode_txt}。"
        )
        part.remark = ((part.remark or "") + " " + remark_extra).strip()

        children = (
            db.query(StoragePricingPart)
            .filter(
                StoragePricingPart.spec_pn == pn,
                StoragePricingPart.layer == "具体件",
                StoragePricingPart.part_class == "硬盘",
            )
            .all()
        )
        for c in children:
            if c.price_value is None and not c.price_formula:
                c.price_value = med
                c.price_nature = "固定价"
                c.price_source = f"沿用规格件 {pn}"
                c.price_date = STAMP

        listings = spec.get("listings") or []
        for L in listings:
            db.add(
                PartPriceEvidence(
                    domain="存储",
                    pn=pn,
                    price_kind="新品",
                    source_type="渠道公开价",
                    site=(L.get("shop") or "")[:32] or None,
                    order_code=ORDER_CODE,
                    url=L.get("url"),
                    title=(L.get("title") or "")[:500],
                    raw_price=float(L["price_cny"]),
                    currency="CNY",
                    tax_included=True,
                    fx_rate=1.0,
                    price_cny_ex_tax=None,
                    derivation=(
                        f"国内电商全新含税标价；中位数样本之一。品牌={L.get('brand')}；"
                        f"核验={L.get('verified_by') or '采集'}；{L.get('page_notes') or ''}"
                    )[:2000],
                    collected_at=date(2026, 12, 12),
                    confidence="中" if len(listings) >= 2 else "低",
                    note=(spec.get("notes") or "")[:2000],
                )
            )
        deriv = (
            f"中位数 = median([{', '.join(str(L['price_cny']) for L in listings)}]) = {med:g}。"
            f"{'写库' if commit_mode else '试算回滚'}。"
        )
        db.add(
            PartPriceEvidence(
                domain="存储",
                pn=pn,
                price_kind="新品",
                source_type="渠道公开价",
                site="汇总",
                order_code=ORDER_CODE,
                url=None,
                title=f"{pn} 国内电商全新含税中位数（n={len(listings)}）",
                raw_price=med,
                currency="CNY",
                tax_included=True,
                fx_rate=1.0,
                price_cny_ex_tax=None,
                derivation=deriv,
                collected_at=date(2026, 12, 12),
                confidence="中" if len(listings) >= 2 else "低",
                note=(spec.get("notes") or "")[:2000],
            )
        )
        applied[pn] = dict(median=med, n=len(listings), children=len(children), notes=spec.get("notes"))
    db.flush()
    return applied


class Phase2Planner(Planner):
    """只规划第一段后仍未配齐的 MODEL_PLAN 型号。"""

    def build(self) -> "Phase2Planner":
        sids = []
        for sid in MODEL_PLAN:
            d = self.db.query(StorageDevice).filter_by(standard_id=sid).one()
            if d.bom_complete:
                continue
            sids.append(sid)
            self.plan_model(d)
        if len(sids) != 37:
            raise SystemExit(f"期望 37 个未配齐型号，实际 {len(sids)}：{sids}")
        return self


def write_phase2_xlsx(
    pl: Phase2Planner,
    old: Dict[str, Any],
    new: Dict[str, Any],
    price_data: Dict[str, Any],
    applied: Dict[str, Dict[str, Any]],
    path: Path,
) -> Dict[str, Any]:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    wb = Workbook()
    bold = Font(bold=True)

    def sheet(title, header, rows, widths=None):
        ws = wb.create_sheet(title)
        ws.append(header)
        for c in ws[1]:
            c.font = bold
        for r in rows:
            ws.append(r)
        ws.freeze_panes = "A2"
        for i, w in enumerate(widths or [], start=1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = w
        return ws

    done = [m for m in pl.models if m["complete"]]
    todo = [m for m in pl.models if not m["complete"]]
    trial = []
    for m in pl.models:
        sid = m["standard_id"]
        o, n = old[sid], new[sid]
        trial.append(dict(m=m, o=o, n=n, d_std=_delta(o["std"], n["std"]), d_full=_delta(o["full"], n["full"])))
    changed = [t for t in trial if t["m"]["complete"]]

    def tot(key, side):
        vals = [t[side][key] for t in changed]
        return sum(v for v in vals if v is not None)

    write_specs = [s for s in price_data["specs"] if s.get("write_ok")]
    skip_reviewed = [s for s in price_data["specs"] if s.get("reviewed") and not s.get("write_ok")]

    summary = [
        ["项目", "数值", "说明"],
        ["阶段", "第二段复核后写库/试算", "2026-12-12 复核 6 弱样本后"],
        ["第一段主线提交", "67e0b5b（local main）", "已写 38 型号 + 硬盘/SW 具体件"],
        ["目标未配齐型号", 37, "MODEL_PLAN 中 bom_complete=false"],
        ["本批写价规格件数", len(write_specs), "、".join(s["spec_pn"] for s in write_specs)],
        ["复核后仍不写价（6 弱样本中）",
         "、".join(s["spec_pn"] for s in skip_reviewed) or "—",
         "可靠全新样本 <2"],
        ["试算/写库可补齐", len(done), "默认盘规格件有现价"],
        ["仍走模板价", len(todo), "见「补不了型号」；含 C250/EF560"],
        ["补齐型号 标配新品价 旧（模板）合计", tot("std", "o"), ""],
        ["补齐型号 标配新品价 新（配置器）合计", tot("std", "n"), ""],
        ["补齐型号 标配差额合计", tot("std", "n") - tot("std", "o"), ""],
        ["补齐型号 满配新品价 旧（模板）合计", tot("full", "o"), ""],
        ["补齐型号 满配新品价 新（配置器）合计", tot("full", "n"), ""],
        ["补齐型号 满配差额合计", tot("full", "n") - tot("full", "o"), ""],
        ["与两层改造前型号 BOM 价一致", sum(
            1 for t in changed if (t["n"]["std"], t["n"]["full"]) == pl.orig_price.get(t["m"]["standard_id"])),
         f"/ {len(changed)}"],
    ]
    ws = wb.active
    ws.title = "第二段汇总"
    for r in summary:
        ws.append(r)
    for c in ws[1]:
        c.font = bold
    ws.column_dimensions["A"].width = 48
    ws.column_dimensions["B"].width = 28
    ws.column_dimensions["C"].width = 60

    sheet(
        "规格件采价",
        ["规格件 PN", "描述", "是否 21", "是否解锁用", "样本数", "中位数含税CNY", "写价", "复核前中位", "复核前样本",
         "复核后变化", "备注", "样例链接"],
        [
            [
                s["spec_pn"],
                s.get("description"),
                "是" if s.get("for_21") else "",
                "是" if s.get("for_unlock_37") else "",
                s.get("n_listings", 0),
                s.get("median_cny"),
                "是" if s["spec_pn"] in applied else "",
                s.get("review_before_median"),
                s.get("review_before_n"),
                (
                    f"复核前 {s.get('review_before_median')}/{s.get('review_before_n')} → "
                    f"后 {s.get('median_cny')}/{s.get('n_listings')}"
                    if s.get("reviewed") else "未复核"
                ),
                s.get("notes"),
                (s.get("listings") or [{}])[0].get("url") if s.get("listings") else None,
            ]
            for s in price_data["specs"]
        ],
        [20, 24, 8, 10, 8, 16, 8, 12, 10, 36, 80, 60],
    )

    review_want = ["STO-HDD-SAS18", "STO-HDD-SAS09", "STO-HDD-NLSAS10",
                   "STO-HDD-SATA12", "STO-SSD-SAS080", "STO-SSD-SAS096"]
    by_pn = {s["spec_pn"]: s for s in price_data["specs"]}
    sheet(
        "复核前后_6弱样本",
        ["规格件 PN", "复核前中位", "复核前n", "复核后中位", "复核后n", "是否写价", "变化说明"],
        [
            [
                pn,
                by_pn[pn].get("review_before_median"),
                by_pn[pn].get("review_before_n"),
                by_pn[pn].get("median_cny"),
                by_pn[pn].get("n_listings"),
                "是" if by_pn[pn].get("write_ok") else "否",
                (
                    "保留并更新"
                    if by_pn[pn].get("write_ok") and by_pn[pn].get("review_before_median") is not None
                    else ("新采够样本写价" if by_pn[pn].get("write_ok") else "可靠全新不足2条，不写价")
                ),
            ]
            for pn in review_want if pn in by_pn
        ],
        [20, 12, 10, 12, 10, 8, 40],
    )

    listing_rows = []
    for s in price_data["specs"]:
        for L in s.get("listings") or []:
            listing_rows.append([
                s["spec_pn"], L.get("price_cny"), L.get("brand"), L.get("shop"), L.get("condition"),
                L.get("title"), L.get("url"),
            ])
    sheet(
        "采价明细",
        ["规格件 PN", "含税价CNY", "品牌", "店铺/站点", "成色", "标题", "链接"],
        listing_rows,
        [20, 12, 12, 24, 8, 60, 60],
    )

    sheet(
        "型号汇总",
        ["设备ID", "厂商", "系列", "型号", "能否补齐", "补不了原因", "默认盘具体件", "默认盘规格件",
         "标配", "满配", "选项数", "默认项依据"],
        [[m["standard_id"], m["manufacturer"], m["series"], m["model"],
          "能" if m["complete"] else "不能", m["reason"],
          m["default"]["pn"] if m["default"] else None,
          m["default"]["spec_pn"] if m["default"] else None,
          m["orig"][1], m["orig"][2], len(m["options"]), m["basis"]]
         for m in pl.models],
        [11, 20, 12, 16, 8, 80, 26, 18, 6, 6, 6, 80],
    )

    sheet(
        "补不了型号",
        ["设备ID", "厂商", "型号", "原因", "拟定默认盘规格件", "仍走模板价 标配", "满配"],
        [[m["standard_id"], m["manufacturer"], m["model"], m["reason"],
          m["default"]["spec_pn"] if m["default"] else None,
          old[m["standard_id"]]["std"], old[m["standard_id"]]["full"]]
         for m in todo],
        [11, 20, 16, 90, 18, 12, 12],
    )

    trial_rows = []
    for t in sorted(changed, key=lambda t: -abs(t["d_std"] or 0)):
        m, o, n = t["m"], t["o"], t["n"]
        pre_std, pre_full = pl.orig_price.get(m["standard_id"], (None, None))
        trial_rows.append([
            m["standard_id"], m["manufacturer"], m["model"], o["source"], n["source"],
            o["std"], n["std"], t["d_std"], o["full"], n["full"], t["d_full"],
            pre_std, pre_full, _delta(pre_std, n["std"]), _delta(pre_full, n["full"]),
            n["error"], o["bom"], n["bom"],
        ])
    sheet(
        "试算_型号",
        ["设备ID", "厂商", "型号", "旧取价来源", "新取价来源", "旧标配", "新标配", "标配差额",
         "旧满配", "新满配", "满配差额", "两层改造前标配", "两层改造前满配",
         "新标配−改造前", "新满配−改造前", "新价错误", "旧 BOM", "新 BOM"],
        trial_rows,
        [11, 20, 16, 16, 10, 12, 12, 12, 12, 12, 12, 14, 14, 12, 12, 20, 80, 80],
    )

    by_brand = defaultdict(lambda: [0, 0, 0, 0, 0])
    for t in changed:
        b = by_brand[t["m"]["manufacturer"]]
        b[0] += 1
        b[1] += t["o"]["std"] or 0
        b[2] += t["n"]["std"] or 0
        b[3] += t["o"]["full"] or 0
        b[4] += t["n"]["full"] or 0
    sheet(
        "试算_品牌",
        ["厂商", "补齐型号数", "旧标配合计", "新标配合计", "标配差额", "标配变化率",
         "旧满配合计", "新满配合计", "满配差额", "满配变化率"],
        [[k, v[0], v[1], v[2], v[2] - v[1], round((v[2] - v[1]) / v[1], 4) if v[1] else None,
          v[3], v[4], v[4] - v[3], round((v[4] - v[3]) / v[3], 4) if v[3] else None]
         for k, v in sorted(by_brand.items(), key=lambda kv: -kv[1][0])],
        [22, 10, 14, 14, 14, 10, 14, 14, 14, 10],
    )

    for ws in wb.worksheets:
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(vertical="top", wrap_text=isinstance(c.value, str) and len(c.value) > 40)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return {r[0]: r[1] for r in summary[1:]}


def snapshot_all(db) -> Dict[str, Dict[str, Any]]:
    from app.storage_pricing.engine import load_storage_context
    ctx = load_storage_context(db)
    out = {}
    for d in db.query(StorageDevice).filter(StorageDevice.is_archived == False).all():  # noqa: E712
        res = ctx.compute_device(d)
        out[d.standard_id] = dict(std=res.get("standard_price"), full=res.get("full_price"),
                                  source=res.get("price_source"))
    return out


def verify_write(db, expected: Dict[str, Dict[str, Any]], done_ids: set) -> List[str]:
    from app.storage_pricing.engine import load_storage_context
    ctx = load_storage_context(db)
    errs = []
    for d in db.query(StorageDevice).filter(StorageDevice.is_archived == False).all():  # noqa: E712
        res = ctx.compute_device(d)
        std, full = res.get("standard_price"), res.get("full_price")
        exp = expected.get(d.standard_id)
        if not exp:
            continue
        if (std, full) != (exp["std"], exp["full"]):
            errs.append(f"{d.standard_id} 写库后 {std}/{full} ≠ 期望 {exp['std']}/{exp['full']}")
        if d.standard_id in done_ids:
            if res.get("price_source") != "配置器":
                errs.append(f"{d.standard_id} 取价来源应为配置器，实际 {res.get('price_source')}")
            if not d.bom_complete:
                errs.append(f"{d.standard_id} bom_complete 应为 true")
        else:
            if d.standard_id in MODEL_PLAN and d.bom_complete and d.standard_id not in done_ids:
                # phase1 已 complete 的除外
                pass
    return errs


def main() -> None:
    import argparse
    from storage_configurator_disks_20261211 import pg_dump

    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="写库：pg_dump 后提交规格价/证据/选项/bom_complete")
    ap.add_argument("--xlsx", default=str(XLSX_P2))
    args = ap.parse_args()

    price_data = load_prices()
    db = SessionLocal()
    try:
        incomplete = [
            sid for sid in MODEL_PLAN
            if not db.query(StorageDevice).filter_by(standard_id=sid).one().bom_complete
        ]
        assert len(incomplete) == 37, incomplete
        old = price_rows(db, incomplete)
        before_all = snapshot_all(db) if args.write else None

        if args.write:
            dump = ROOT / "backups" / f"pre_storage_disk_phase2_{datetime.now(TZ):%Y%m%d_%H%M%S}.dump"
            dump.parent.mkdir(parents=True, exist_ok=True)
            pg_dump(dump)
            print(f"已备份 → {dump}")

        applied = apply_spec_prices(db, price_data, commit_mode=args.write)
        print(f"定价规格件 {len(applied)} 个：{sorted(applied)}")

        pl = Phase2Planner(db).build()
        done = [m for m in pl.models if m["complete"]]
        todo = [m for m in pl.models if not m["complete"]]
        print(f"可补齐 {len(done)} / 仍不可 {len(todo)}")
        for m in todo:
            print(f"  不可：{m['standard_id']} {m['model']} → {(m['reason'] or '')[:100]}")

        apply_plan(db, pl, phase1=True)
        new = price_rows(db, incomplete)

        bad = [m["standard_id"] for m in done if new[m["standard_id"]]["std"] is None]
        if bad:
            raise SystemExit(f"补齐后仍无配置器价：{bad}")
        for m in done:
            if new[m["standard_id"]]["source"] != "配置器":
                raise SystemExit(f"{m['standard_id']} 取价来源={new[m['standard_id']]['source']}")

        drift = [
            sid for sid in incomplete
            if not any(m["standard_id"] == sid and m["complete"] for m in pl.models)
            and (old[sid]["std"], old[sid]["full"]) != (new[sid]["std"], new[sid]["full"])
        ]
        if drift:
            raise SystemExit(f"未补齐型号价格漂移：{drift}")

        summary = write_phase2_xlsx(pl, old, new, price_data, applied, Path(args.xlsx))
        for k, v in summary.items():
            print(f"{k}：{v}")
        print(f"Excel → {args.xlsx}")

        if args.write:
            expected = dict(before_all)
            done_ids = {m["standard_id"] for m in done}
            for sid in done_ids:
                expected[sid] = dict(std=new[sid]["std"], full=new[sid]["full"], source="配置器")
            errs = verify_write(db, expected, done_ids)
            if errs:
                db.rollback()
                raise SystemExit("写库校验失败：\n" + "\n".join(errs[:40]))
            db.commit()
            # 全库再算一遍，差必须为 0
            after = snapshot_all(db)
            diffs = []
            for sid, exp in expected.items():
                got = after.get(sid) or {}
                if (got.get("std"), got.get("full")) != (exp["std"], exp["full"]):
                    diffs.append(f"{sid}: {got.get('std')}/{got.get('full')} ≠ {exp['std']}/{exp['full']}")
            if diffs:
                raise SystemExit("提交后全库重算仍有差：\n" + "\n".join(diffs[:40]))
            print(f"已写库：规格件价 {len(applied)}，补齐型号 {len(done)}，全库重算差 0")
        else:
            db.rollback()
            print("已回滚：试算模式未写库。")
    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    main()

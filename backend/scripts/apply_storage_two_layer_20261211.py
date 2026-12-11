#!/usr/bin/env python3
"""存储部件库两层改造第一步（D-068）：只改结构，单价与参数数值不动。

一次事务内完成：
  1. 补齐类别参数定义；
  2. 拆细规格件（-S2，沿用基础件公式）并改挂 SAS-2 模板 BOM；
  3. 标注 182 条部件的层级、所属规格件、品牌与类别参数；
  4. 拆开整机件（控制器 ×N + 机框），按所挂模板规格件价比分摊原整机参数，改写引用它们的型号 BOM；
  5. 清空型号 BOM 中引用 STO- 规格件的行；
  6. 全库按两层约束体检，必须 0 违规。

默认预览：在事务内算出改造后价格并回滚，不落库。--apply 先 pg_dump 备份再提交。可重复运行（已完成的步骤跳过）。

用法：
    backend/venv/bin/python backend/scripts/apply_storage_two_layer_20261211.py
    backend/venv/bin/python backend/scripts/apply_storage_two_layer_20261211.py --apply
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal, engine  # noqa: E402
from app.models.storage_pricing import (  # noqa: E402
    StorageDevice,
    StorageDeviceBom,
    StoragePricingBom,
    StoragePricingParam,
    StoragePricingPart,
)
from app.storage_pricing.layers import (  # noqa: E402
    LAYER_CONCRETE,
    LAYER_SPEC,
    LAYER_UNIQUE,
    ensure_class_params,
    iter_layer_errors,
    load_param_defs,
)
from app.storage_pricing.part_labels import (  # noqa: E402
    HA_HEAD_PNS,
    SPEC_ATTRS,
    SPEC_SPLITS,
    VENDOR_LABELS,
    WHOLE_MACHINE_PARTS,
    split_attrs,
)
from scripts.storage_price_snapshot_20261211 import compare, take_snapshot, write_xlsx  # noqa: E402

TZ = ZoneInfo("Asia/Shanghai")
TODAY = datetime.now(TZ).strftime("%Y%m%d")
MAIN_ROOT = Path(os.getenv("AIQ_MAIN_ROOT", "/Users/yangkun/Downloads/独立开发项目/AI报价系统"))
BACKUP_DIR = MAIN_ROOT / "pilot" / f"备份_{TODAY}_存储两层第一步"
OUTPUT_DIR = MAIN_ROOT / "outputs"
RECLASS = {"NTAP-FRM-AFF-8U-MOD": "引擎机框"}
SPLIT_REMARK = "分摊价：由整机件按规格件价比拆出，第二步采价替换"
_SINGLE_NAME = re.compile(r"^=\s*([A-Z_][A-Z0-9_]*)\s*$", re.I)


def _param_of(part: StoragePricingPart) -> str:
    m = _SINGLE_NAME.match(part.price_formula or "")
    if not m:
        raise SystemExit(f"规格件 {part.pn} 的公式不是单一参数引用，无法用于分摊：{part.price_formula}")
    return m.group(1)


def _next_sort(db) -> int:
    last = db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order.desc()).first()
    return (last.sort_order or 0) + 1 if last else 1


def step_spec_splits(db, parts: Dict[str, StoragePricingPart], log: List[str]) -> List[Dict]:
    rows = []
    order = _next_sort(db)
    for new_pn, base_pn, desc, templates in SPEC_SPLITS:
        base = parts[base_pn]
        if new_pn not in parts:
            pt = StoragePricingPart(
                sort_order=order, pn=new_pn, part_class=base.part_class, description=desc,
                apply_brand_coef=base.apply_brand_coef, price_value=base.price_value,
                price_formula=base.price_formula, price_nature=base.price_nature,
                price_source=f"拆细自 {base_pn}，沿用其单价公式", price_date=base.price_date,
                remark=f"D-068 规格件拆细：{base_pn} 的 SAS-2 口径",
                layer=LAYER_SPEC, attrs=split_attrs(new_pn, base_pn),
            )
            db.add(pt)
            parts[new_pn] = pt
            order += 1
        moved = 0
        for b in db.query(StoragePricingBom).filter(
            StoragePricingBom.template_id.in_(templates), StoragePricingBom.pn == base_pn,
        ).all():
            b.pn = new_pn
            moved += 1
        rows.append({"新规格件": new_pn, "拆自": base_pn, "公式": base.price_formula,
                     "改挂模板": "、".join(templates), "改挂BOM行": moved})
        log.append(f"规格件拆细 {new_pn} ← {base_pn}（{base.price_formula}），改挂模板 BOM {moved} 行")
    return rows


def step_labels(db, parts: Dict[str, StoragePricingPart], log: List[str]) -> Counter:
    stat: Counter = Counter()
    for pn, pt in parts.items():
        if pn in WHOLE_MACHINE_PARTS:
            continue
        if pn.startswith("STO-"):
            if pn not in SPEC_ATTRS and pt.layer != LAYER_SPEC:
                raise SystemExit(f"STO- 部件 {pn} 缺少规格件类别参数标注")
            pt.layer = LAYER_SPEC
            pt.spec_pn = None
            pt.brand = None
            if pn in SPEC_ATTRS:
                pt.attrs = dict(SPEC_ATTRS[pn])
            stat[LAYER_SPEC] += 1
            continue
        label = VENDOR_LABELS.get(pn)
        if label is None:
            if pt.layer in (LAYER_CONCRETE, LAYER_UNIQUE):
                stat[pt.layer] += 1
                continue
            raise SystemExit(f"厂商件 {pn} 缺少层级标注")
        layer, spec_pn, brand, attrs = label
        if pn in RECLASS and pt.part_class != RECLASS[pn]:
            log.append(f"部件类调整 {pn}：{pt.part_class} → {RECLASS[pn]}（与所属规格件 {spec_pn} 同类）")
            pt.part_class = RECLASS[pn]
        pt.layer, pt.spec_pn, pt.brand, pt.attrs = layer, spec_pn, brand, dict(attrs)
        stat[layer] += 1
    return stat


def step_split_whole(db, parts: Dict[str, StoragePricingPart], params: Dict[str, StoragePricingParam],
                     log: List[str]) -> List[Dict]:
    details = []
    order = _next_sort(db)
    for pn, (param, ctl_spec, frm_spec, n, brand, short) in WHOLE_MACHINE_PARTS.items():
        old = parts.get(pn)
        ctl_pn, frm_pn = f"{pn}-CTL", f"{pn}-FRM"
        if old is None:
            if ctl_pn in parts:
                continue
            raise SystemExit(f"整机件 {pn} 不存在")
        if (old.price_formula or "").strip() != f"={param}":
            raise SystemExit(f"整机件 {pn} 的公式 {old.price_formula} 与预期 ={param} 不符")
        if param not in params:
            raise SystemExit(f"整机参数 {param} 不存在")
        cspec = parts[ctl_spec]
        c_par = _param_of(cspec)
        if frm_spec:
            fspec = parts[frm_spec]
            f_par = _param_of(fspec)
            denom = f"({n}*{c_par}+{f_par})"
            ctl_formula = f"={param}*{c_par}/{denom}"
            frm_formula = f"={param}*{f_par}/{denom}"
            basis = f"按 {ctl_spec}×{n} : {frm_spec}×1 规格件价比分摊"
        else:
            fspec = None
            ctl_formula = f"={param}/{n}"
            frm_formula = None
            basis = f"控制器对 ÷{n}"
        src = f"由整机件 {pn}（{param}）{basis}；整机价来源：{old.price_source or old.price_nature}"
        common = dict(apply_brand_coef=old.apply_brand_coef, price_nature=old.price_nature,
                      price_date=old.price_date, remark=SPLIT_REMARK, layer=LAYER_CONCRETE, brand=brand)
        new_ctl = StoragePricingPart(
            sort_order=order, pn=ctl_pn, part_class=cspec.part_class,
            description=f"{short} 单控制器（拆自 {pn}）", price_formula=ctl_formula,
            price_source=src, spec_pn=ctl_spec, attrs=dict(cspec.attrs or SPEC_ATTRS.get(ctl_spec) or {}), **common,
        )
        db.add(new_ctl)
        parts[ctl_pn] = new_ctl
        order += 1
        new_frm = None
        if fspec is not None:
            new_frm = StoragePricingPart(
                sort_order=order, pn=frm_pn, part_class=fspec.part_class,
                description=f"{short} 机框（含中板/电源，拆自 {pn}）", price_formula=frm_formula,
                price_source=src, spec_pn=frm_spec, attrs=dict(fspec.attrs or SPEC_ATTRS.get(frm_spec) or {}), **common,
            )
            db.add(new_frm)
            parts[frm_pn] = new_frm
            order += 1

        rewrites = []
        for b in db.query(StorageDeviceBom).filter(StorageDeviceBom.pn == pn).all():
            q = float(b.qty or 0.0)
            fq = float(b.full_qty if b.full_qty is not None else q)
            db.add(StorageDeviceBom(
                standard_id=b.standard_id, sort_order=b.sort_order, pn=ctl_pn, qty=q * n, full_qty=fq * n,
                is_scalable=False, note=f"拆自 {pn}×{q:g}",
            ))
            if new_frm is not None:
                db.add(StorageDeviceBom(
                    standard_id=b.standard_id, sort_order=b.sort_order, pn=frm_pn, qty=q, full_qty=fq,
                    is_scalable=False, note=f"拆自 {pn}×{q:g}",
                ))
            rewrites.append(b.standard_id)
            db.delete(b)
        db.delete(old)
        parts.pop(pn, None)
        details.append({
            "整机件": pn, "原描述": old.description, "整机参数": param,
            "控制器具体件": f"{ctl_pn} ×{n} → {ctl_spec}", "控制器公式": ctl_formula,
            "机框具体件": f"{frm_pn} ×1 → {frm_spec}" if new_frm is not None else "—",
            "机框公式": frm_formula or "—",
            "机头类": "是" if pn in HA_HEAD_PNS else "",
            "改写型号BOM": "、".join(rewrites) or "（无引用）",
        })
        log.append(f"整机拆分 {pn} → {ctl_pn}×{n}" + (f" + {frm_pn}" if new_frm is not None else "")
                   + f"，改写型号 BOM {len(rewrites)} 份")
    return details


def step_clear_sto_rows(db, log: List[str]) -> List[Dict]:
    rows = db.query(StorageDeviceBom).filter(StorageDeviceBom.pn.like("STO-%")).all()
    out = []
    for b in rows:
        out.append({"standard_id": b.standard_id, "pn": b.pn, "qty": b.qty, "full_qty": b.full_qty})
        db.delete(b)
    sids = {r["standard_id"] for r in out}
    marked = 0
    for d in db.query(StorageDevice).filter(StorageDevice.standard_id.in_(sids)).all() if sids else []:
        if d.bom_complete is not False:
            d.bom_complete = False
            marked += 1
    log.append(f"清空型号 BOM 中的 STO- 行 {len(rows)} 行，涉及 {len(sids)} 个型号，标为「未配齐」{marked} 个")
    return out


def pg_dump(path: Path) -> None:
    url = engine.url
    env = dict(os.environ, PGPASSWORD=url.password or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["pg_dump", "-h", url.host or "localhost", "-p", str(url.port or 5432), "-U", url.username,
           "-Fc", "-f", str(path), url.database]
    subprocess.run(cmd, check=True, env=env)


def kept_old(parts_before, all_parts):
    return [p for p in all_parts if p.pn in parts_before]


def _value_rows(db):
    params = {p.name: (p.value, p.formula) for p in db.query(StoragePricingParam).filter(
        StoragePricingParam.is_section.is_(False)).all() if p.name}
    return params


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="备份后写库")
    args = ap.parse_args()

    db = SessionLocal()
    log: List[str] = []
    try:
        before = take_snapshot(db)
        params_before = _value_rows(db)
        parts_before = {p.pn: (p.price_value, p.price_formula, p.spare_value, p.spare_formula)
                        for p in db.query(StoragePricingPart).all()}

        log.append(f"补齐类别参数定义 {ensure_class_params(db)} 行")
        parts = {p.pn: p for p in db.query(StoragePricingPart).all()}
        params = {p.name: p for p in db.query(StoragePricingParam).all() if p.name}
        split_rows = step_spec_splits(db, parts, log)
        label_stat = step_labels(db, parts, log)
        whole_rows = step_split_whole(db, parts, params, log)
        # 中间态（STO- 行尚未清空）必然违反型号 BOM 约束，仅为测算拆分本身的价差；最终由全库体检兜底
        db.info["skip_storage_layer_guard"] = True
        db.flush()
        db.info.pop("skip_storage_layer_guard")
        mid = take_snapshot(db)
        split_only = [r for r in compare(before, mid, set(WHOLE_MACHINE_PARTS)) if r["price_changed"]]
        cleared = step_clear_sto_rows(db, log)
        db.flush()

        defs = load_param_defs(db)
        all_parts = db.query(StoragePricingPart).all()
        errors = iter_layer_errors(all_parts, db.query(StoragePricingBom).all(),
                                   db.query(StorageDeviceBom).all(), defs)
        layer_count = Counter(p.layer for p in all_parts)

        # 参数与既有部件单价不变
        params_after = _value_rows(db)
        param_changes = [n for n, v in params_before.items() if params_after.get(n) != v]
        param_added = sorted(set(params_after) - set(params_before))
        kept = {p.pn: (p.price_value, p.price_formula, p.spare_value, p.spare_formula) for p in all_parts}
        price_changes = [pn for pn, v in parts_before.items() if pn in kept and kept[pn] != v]
        removed = sorted(set(parts_before) - set(kept))

        after = take_snapshot(db)
        diff = compare(before, after, set(WHOLE_MACHINE_PARTS))
        priced = [r for r in diff if r["price_changed"]]
        unexpected = [r for r in priced if not r["reason"].startswith(("型号BOM", "整机件"))]
        split_price = split_only

        for line in log:
            print(line)
        new_specs = {s[0] for s in SPEC_SPLITS}
        orig_stat = Counter(p.layer for p in all_parts if p.pn in parts_before)
        print(f"\n改造后部件层级：{dict(layer_count)}（共 {len(all_parts)} 条）")
        print(f"原 182 条：{dict(orig_stat)}，整机件拆开后删除 {len(removed)} 条；"
              f"新增规格件 {len(new_specs)} 条，新增拆分具体件 {len(all_parts) - len(kept_old(parts_before, all_parts)) - len(new_specs)} 条")
        for r in split_only[:10]:
            print("  仅拆分即变价", r["standard_id"], r["model"], r["old_standard_price"], r["new_standard_price"])
        print(f"参数数值变化：{len(param_changes)}，新增参数：{len(param_added)}，既有部件单价/公式变化：{len(price_changes)}，删除部件：{len(removed)}")
        print(f"两层约束违规：{len(errors)}")
        for e in errors[:30]:
            print("  ", e)
        print(f"BOM 或价格变化型号 {len(diff)}，其中价格变化 {len(priced)}；仅因整机拆分而价格变化 {len(split_price)}；"
              f"未受第4、5条影响却有差异 {len(unexpected)}")

        report = {
            "spec_splits": split_rows, "whole_splits": whole_rows, "cleared_rows": cleared,
            "label_stat": dict(label_stat), "layer_count": dict(layer_count),
            "split_only_price_changes": [r["standard_id"] for r in split_only],
            "param_changes": param_changes, "param_added": param_added,
            "price_changes": price_changes, "removed_parts": removed, "errors": errors,
        }
        mode = "写库" if args.apply else "预览"
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        xlsx = OUTPUT_DIR / f"存储两层第一步_受影响型号新旧价对比_{TODAY}{'' if args.apply else '_预览'}.xlsx"
        summary = [
            ["模式", mode],
            ["改造前在用设备", len(before)], ["改造后在用设备", len(after)],
            ["BOM 或价格有变化的设备", len(diff)], ["其中价格有变化", len(priced)],
            ["仅因整机拆分而价格变化（应为 0）", len(split_price)],
            ["未受第4、5条影响却有价格差异（必须为 0）", len(unexpected)],
            ["清空 STO- 行", len(cleared)], ["参数数值变化", len(param_changes)],
            ["既有部件单价/公式变化", len(price_changes)], ["两层约束违规", len(errors)],
            ["标为「未配齐」的型号", sum(1 for v in after.values() if v.get("price_source") == "模板（型号BOM未配齐）")],
        ]
        for (o, n), cnt in sorted(Counter((r["old_source"], r["new_source"]) for r in diff).items()):
            summary.append([f"取价来源 {o} → {n}", cnt])
        summary.append(["改造后未定价（改造前有价）",
                        sum(1 for s, v in after.items() if v["standard_price"] is None and (before.get(s) or {}).get("standard_price") is not None)])
        for line in summary[-6:]:
            print(f"{line[0]}：{line[1]}")
        write_xlsx(diff, xlsx, summary)
        _append_detail_sheets(xlsx, split_rows, whole_rows)
        (BACKUP_DIR / f"report_{mode}.json").parent.mkdir(parents=True, exist_ok=True)
        (BACKUP_DIR / f"report_{mode}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"对比 Excel → {xlsx}")

        blocking = errors or param_changes or param_added or price_changes or unexpected or split_only
        if not args.apply:
            db.rollback()
            print("预览完成，已回滚。确认后加 --apply 写库。")
            return
        if blocking:
            db.rollback()
            raise SystemExit("存在违规或意外差异，未写库。")
        dump = BACKUP_DIR / f"before_apply_{datetime.now(TZ):%H%M%S}.dump"
        pg_dump(dump)
        print(f"已备份 → {dump}")
        db.commit()
        snap_path = BACKUP_DIR / "snapshot_after.json"
        snap_path.write_text(json.dumps(after, ensure_ascii=False, indent=1), encoding="utf-8")
        print("已写库。")
    finally:
        db.close()


def _append_detail_sheets(xlsx: Path, split_rows: List[Dict], whole_rows: List[Dict]) -> None:
    from openpyxl import load_workbook

    wb = load_workbook(xlsx)
    for title, rows in (("整机拆分明细", whole_rows), ("新拆规格件", split_rows)):
        ws = wb.create_sheet(title)
        if not rows:
            ws.append(["（无）"])
            continue
        keys = list(rows[0].keys())
        ws.append(keys)
        for r in rows:
            ws.append([r.get(k) for k in keys])
        for i in range(1, len(keys) + 1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = 28
    wb.save(xlsx)


if __name__ == "__main__":
    main()

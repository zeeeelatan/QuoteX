"""按 fc74c9d 试算确认写库：主机 Dell 底座 + 存储默认配置器含税价。

  cd backend && python -m scripts.dell_writeback_confirmed_20261211 --write
  cd backend && python -m scripts.dell_writeback_confirmed_20261211 --verify-only

写库内容：
1. 18 个 DELL-BASE-* 部件（含税）挂证据；16 个平台 Dell 型号调整替换底座。
2. 存储 9 个 Dell 价部件按 ME5212 默认配置器价 ×1.13 写入；ME4012/ME4024 generation_coef=0.7416。
3. 写后全库重算与期望价（同试算逻辑，含代际系数）差异应为 0。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "dell_server_pdp"))

from openpyxl import load_workbook  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.pricing_catalog import PartPriceEvidence  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerDeviceAdjustment, ServerPricingPart,
)
from app.models.storage_pricing import StorageDevice, StoragePricingPart  # noqa: E402
from app.server_pricing.engine import BASE_LINE  # noqa: E402
from app.storage_pricing.engine import load_storage_context  # noqa: E402

from dell_server_price_basis_20261211 import DELL, RAID_PN, VAT, chosen_bases, collect  # noqa: E402
from dell_tax_inclusive_preview_20261211 import (  # noqa: E402
    DELL_STORAGE_COEF, STO_CFG_FX, STO_CFG_ORDER, STO_CTL_PNS, STO_FACTORS, STORAGE_DELL_PNS,
    base_pn, compute_server, compute_storage, derive_storage_configurator, load_server_ctx,
    platform_key,
)

STAMP = "2026-12-11"
COLLECTED = date(2026, 12, 11)
GEN_COEF = 0.7416
GEN_BASIS = (
    "停产型号，与在售 {live} 共用入门通用模板。代际系数只乘控制器和底座，硬盘等通用件不打折。"
    "系数 = (2×控制器×1/1.5 + 机框×1/1.1) / (2×控制器 + 机框)，用 ME5212 默认配置器 "
    f"{STO_CFG_ORDER} 拆出的不含税人民币价加权，保留 4 位小数 = {GEN_COEF}。"
)
DISCONTINUED = {"ME4012": "ME5012", "ME4024": "ME5024"}
XLSX = ROOT / "outputs" / f"Dell价格基准_主机与存储含税_全库新旧价差异_{STAMP.replace('-', '')}.xlsx"
REASON = "D-069 方案 B：模板底座换成 Dell 独有底座部件（默认配置器含税价）"


def _clone(obj, **overrides):
    data = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    data.update(overrides)
    return SimpleNamespace(**data)


def build_host_plan(db) -> Dict[str, Any]:
    data = collect()
    bases = chosen_bases(data["pages"])
    for d in bases.values():
        sel = [o for o in d["page"]["options"] if o["selected"]]
        d["has_perc"] = any(
            "PERC" in (o["label"] or "") and "No PERC" not in (o["label"] or "") for o in sel
        )
    ctx0 = load_server_ctx(db)
    raid = ctx0.part_price(RAID_PN) or 0.0
    evidence = {
        e.pn: e for e in db.query(PartPriceEvidence).filter(
            PartPriceEvidence.domain == "主机",
            PartPriceEvidence.pn.like("%底座（机箱+主板）"),
            PartPriceEvidence.price_kind == "新品",
        ).all()
    }
    plans: Dict[str, Dict[str, Any]] = {}
    for platform, d in sorted(bases.items()):
        pn = base_pn(platform)
        ex = float(d["base_cny_ex_tax"])
        tax = round(ex * VAT, 2)
        deduct = raid if d.get("has_perc") else 0.0
        price = round(tax - deduct, 2)
        src = evidence.get(f"{platform} 底座（机箱+主板）")
        derivation = (
            f"美国站 _tm_ 配置器拆底座 {ex:,.2f} 元（不含税）× {VAT} = {tax:,.2f} 元（含税）"
            + (f"；扣模板 RAID {RAID_PN} 含税价 {deduct:,.2f}" if deduct else "")
            + "。Dell 独有底座乘品牌系数 1。"
        )
        plans[platform] = {
            "pn": pn, "ex_tax": ex, "tax_incl": tax, "raid_deduct": deduct, "price": price,
            "order_code": d.get("order_code"), "url": d.get("url"), "has_perc": bool(d.get("has_perc")),
            "source_evidence": src, "derivation": derivation, "devices": [],
        }
    for d in db.query(ServerDevice).filter(ServerDevice.manufacturer == DELL).all():
        key = platform_key(d.model)
        if key in plans:
            plans[key]["devices"].append(d)
    return plans


def upsert_host_evidence(db, plan: Dict[str, Any]) -> PartPriceEvidence:
    pn = plan["pn"]
    title = f"{pn} Dell 默认配置器含税新品价"
    found = (
        db.query(PartPriceEvidence)
        .filter(
            PartPriceEvidence.domain == "主机", PartPriceEvidence.pn == pn,
            PartPriceEvidence.price_kind == "新品", PartPriceEvidence.source_type == "推算",
            PartPriceEvidence.title == title,
        )
        .one_or_none()
    )
    src = plan["source_evidence"]
    fields = dict(
        site="en-us", order_code=plan["order_code"], url=plan.get("url") or (src.url if src else None),
        raw_price=plan["ex_tax"] / 6.6706 if plan["ex_tax"] else None,  # approx; prefer src
        currency="USD", tax_included=False, fx_rate=6.6706,
        price_cny_ex_tax=plan["ex_tax"],
        derivation=plan["derivation"] + f" 部件价取含税 {plan['price']}（已扣 RAID {plan['raid_deduct']}）。",
        collected_at=COLLECTED, confidence="中",
        note="D-069 方案 B 写库：主机 Dell 独有底座。证据保留不含税；部件价为含税成交口径。",
    )
    if src is not None:
        fields["raw_price"] = src.raw_price
        fields["currency"] = src.currency
        fields["tax_included"] = src.tax_included
        fields["fx_rate"] = src.fx_rate
        fields["url"] = src.url
        fields["order_code"] = src.order_code or plan["order_code"]
    if found:
        for k, v in fields.items():
            setattr(found, k, v)
        return found
    row = PartPriceEvidence(
        domain="主机", pn=pn, price_kind="新品", source_type="推算", title=title, **fields,
    )
    db.add(row)
    return row


def write_host(db, plans: Dict[str, Any]) -> Dict[str, Any]:
    max_sort = db.query(ServerPricingPart.sort_order).order_by(ServerPricingPart.sort_order.desc()).first()
    sort = int(max_sort[0] if max_sort and max_sort[0] is not None else 0)
    created_parts = updated_parts = created_adjs = updated_adjs = 0
    part_pns = []
    replaced = []
    for platform, plan in plans.items():
        ev = upsert_host_evidence(db, plan)
        db.flush()
        part = db.query(ServerPricingPart).filter(ServerPricingPart.pn == plan["pn"]).one_or_none()
        if part is None:
            sort += 1
            part = ServerPricingPart(
                sort_order=sort, pn=plan["pn"], alias=platform, part_class="底座",
                part_subclass="Dell独有", description=f"PowerEdge {platform} 底座（机箱+主板）",
                price_value=plan["price"], price_formula=None, price_type="固定值",
                price_nature="A级官网实价",
                price_source=f"Dell.com en-us {plan['order_code']} 默认配置器拆底座含税",
                price_date=STAMP, remark=plan["derivation"],
                price_evidence_id=ev.id,
            )
            db.add(part)
            created_parts += 1
        else:
            part.price_value = plan["price"]
            part.price_formula = None
            part.price_type = "固定值"
            part.price_nature = "A级官网实价"
            part.price_source = f"Dell.com en-us {plan['order_code']} 默认配置器拆底座含税"
            part.price_date = STAMP
            part.remark = plan["derivation"]
            part.price_evidence_id = ev.id
            part.part_class = "底座"
            part.part_subclass = "Dell独有"
            updated_parts += 1
        part_pns.append(plan["pn"])
        for d in plan["devices"]:
            adj = (
                db.query(ServerDeviceAdjustment)
                .filter(
                    ServerDeviceAdjustment.standard_id == d.standard_id,
                    ServerDeviceAdjustment.action == "替换",
                    ServerDeviceAdjustment.pn == BASE_LINE,
                )
                .one_or_none()
            )
            if adj is None:
                db.add(ServerDeviceAdjustment(
                    standard_id=d.standard_id, action="替换", pn=BASE_LINE, new_pn=plan["pn"],
                    qty=None, reason=REASON, operator="dell_writeback",
                ))
                created_adjs += 1
            else:
                adj.new_pn = plan["pn"]
                adj.reason = REASON
                adj.operator = "dell_writeback"
                updated_adjs += 1
            replaced.append({"standard_id": d.standard_id, "model": d.model, "base_pn": plan["pn"]})
    db.flush()
    return {
        "parts_created": created_parts, "parts_updated": updated_parts,
        "adjs_created": created_adjs, "adjs_updated": updated_adjs,
        "part_pns": part_pns, "replaced": replaced,
        "platforms_without_model": sorted(p for p, row in plans.items() if not row["devices"]),
    }


def upsert_storage_evidence(db, pn: str, ex: float, tax: float, usd: float, factor: float,
                            anchor: Dict[str, Any]) -> PartPriceEvidence:
    title = f"{pn} Dell 默认配置器含税新品价"
    found = (
        db.query(PartPriceEvidence)
        .filter(
            PartPriceEvidence.domain == "存储", PartPriceEvidence.pn == pn,
            PartPriceEvidence.price_kind == "新品", PartPriceEvidence.source_type == "推算",
            PartPriceEvidence.title == title,
        )
        .one_or_none()
    )
    factor_note = "" if factor == 1 else f"，乘代际比 {factor:.4f}"
    fields = dict(
        site="en-us", order_code=STO_CFG_ORDER,
        url=f"https://www.dell.com/en-us/shop/cty/pdp/spd/powervault-me5212/{STO_CFG_ORDER}",
        raw_price=usd * factor, currency="USD", tax_included=False, fx_rate=STO_CFG_FX,
        price_cny_ex_tax=ex,
        derivation=(
            f"{anchor['derivation']} 本件{factor_note}；不含税 {ex} × {VAT} = 含税 {tax}。"
            "证据表保留原价与不含税价，部件价取含税。"
        ),
        collected_at=COLLECTED, confidence="中",
        note="D-069 写库：存储 Dell 价改默认配置器 + 含税成交口径。",
    )
    if found:
        for k, v in fields.items():
            setattr(found, k, v)
        return found
    row = PartPriceEvidence(
        domain="存储", pn=pn, price_kind="新品", source_type="推算", title=title, **fields,
    )
    db.add(row)
    return row


def write_storage(db, anchor: Dict[str, Any]) -> Dict[str, Any]:
    written = {}
    for pn in STORAGE_DELL_PNS:
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).one()
        base_ex = anchor["ctl_ex"] if pn in STO_CTL_PNS else anchor["frm_ex"]
        factor = STO_FACTORS[pn]
        ex = round(base_ex * factor, 6)
        tax = round(ex * VAT, 2)
        usd = anchor["ctl_usd"] if pn in STO_CTL_PNS else anchor["chassis_usd"]
        ev = upsert_storage_evidence(db, pn, ex, tax, usd, factor, anchor)
        db.flush()
        if part.apply_brand_coef:
            part.price_formula = f"={tax}/{DELL_STORAGE_COEF}"
            part.price_value = None
        else:
            part.price_formula = None
            part.price_value = tax
        part.price_nature = "A级官网实价" if factor == 1.0 else "同族代差推算"
        part.price_source = f"Dell.com en-us ME5212 默认配置器 {STO_CFG_ORDER} 拆出含税（证据 #{ev.id}）"
        part.price_date = STAMP
        part.price_evidence_id = ev.id
        part.remark = (
            f"D-069 写库：默认配置器价含税。不含税 {ex:.2f} × {VAT} = {tax:.2f}。"
            f"{anchor['derivation']}"
        )
        written[pn] = {"ex": ex, "tax": tax, "formula": part.price_formula, "value": part.price_value,
                       "evidence_id": ev.id}
    gen_n = 0
    devices = db.query(StorageDevice).filter(StorageDevice.model.in_(list(DISCONTINUED))).all()
    for d in devices:
        live = DISCONTINUED[d.model]
        d.generation_coef = GEN_COEF
        d.generation_basis = GEN_BASIS.format(live=live)
        gen_n += 1
    db.flush()
    return {"parts": written, "generation_devices": gen_n,
            "generation_models": [d.model for d in devices]}


def expected_after_write(db) -> Tuple[Dict[int, Dict[str, Any]], Dict[int, Dict[str, Any]]]:
    """写库后期望价：主机同试算；存储含 ME4 代际系数 0.7416。"""
    plans = build_host_plan(db)
    # host expected from DB after write — just recompute from DB
    server_devices = db.query(ServerDevice).order_by(ServerDevice.id).all()
    host = compute_server(load_server_ctx(db), server_devices)

    sto_devices = (
        db.query(StorageDevice).filter(StorageDevice.is_archived.is_(False))
        .order_by(StorageDevice.id).all()
    )
    sto = compute_storage(load_storage_context(db), sto_devices)
    return host, sto


def verify_against_xlsx(host: Dict[int, Dict[str, Any]], sto: Dict[int, Dict[str, Any]],
                        skip_sto_models: Optional[set] = None) -> Dict[str, Any]:
    """与试算表「标配新价/满配新价」比对。skip_sto_models 内的存储型号跳过（代际系数已改）。"""
    skip_sto_models = skip_sto_models or set()
    wb = load_workbook(XLSX, data_only=False)
    out = {"host_diffs": 0, "host_seen": 0, "sto_diffs": 0, "sto_seen": 0, "sto_skipped": 0,
           "host_samples": [], "sto_samples": []}

    def check(sheet_name, results, key_std, key_full, is_sto=False):
        ws = wb[sheet_name]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] is None:
                continue
            did = int(row[0])
            model = row[4]
            if is_sto and model in skip_sto_models:
                out["sto_skipped"] += 1
                continue
            exp_std, exp_full = row[8], row[11]
            res = results.get(did)
            out["host_seen" if not is_sto else "sto_seen"] += 1
            if res is None:
                out["host_diffs" if not is_sto else "sto_diffs"] += 1
                continue
            got_std, got_full = res.get("std"), res.get("full")
            # 试算表存的是引擎取整后的数；允许 None 对 None
            ok = (got_std == exp_std or (got_std is None and exp_std is None) or
                  (got_std is not None and exp_std is not None and abs(float(got_std) - float(exp_std)) < 0.51))
            ok = ok and (got_full == exp_full or (got_full is None and exp_full is None) or
                         (got_full is not None and exp_full is not None and abs(float(got_full) - float(exp_full)) < 0.51))
            if not ok:
                out["host_diffs" if not is_sto else "sto_diffs"] += 1
                sample = {"id": did, "model": model, "exp_std": exp_std, "got_std": got_std,
                          "exp_full": exp_full, "got_full": got_full}
                bucket = out["host_samples"] if not is_sto else out["sto_samples"]
                if len(bucket) < 8:
                    bucket.append(sample)

    check("主机型号", host, "std", "full", False)
    check("存储型号", sto, "std", "full", True)
    return out


def verify_me4(db, sto: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    """ME4012/ME4024：用写库后引擎价自洽（系数已改），并与旧试算表差异仅作说明。"""
    rows = []
    wb = load_workbook(XLSX, data_only=False)["存储型号"]
    xlsx = {}
    for row in wb.iter_rows(min_row=2, values_only=True):
        if row[0] is None:
            continue
        if row[4] in DISCONTINUED:
            xlsx[int(row[0])] = {"model": row[4], "xlsx_std": row[8], "xlsx_full": row[11]}
    for d in db.query(StorageDevice).filter(StorageDevice.model.in_(list(DISCONTINUED))).all():
        r = sto[d.id]
        x = xlsx.get(d.id, {})
        rows.append({
            "model": d.model, "coef": d.generation_coef, "std": r["std"], "full": r["full"],
            "xlsx_std": x.get("xlsx_std"), "xlsx_full": x.get("xlsx_full"),
            "xlsx_delta_std": None if r["std"] is None or x.get("xlsx_std") is None
            else float(r["std"]) - float(x["xlsx_std"]),
        })
    return {"rows": rows}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--verify-only", action="store_true")
    args = ap.parse_args()
    if not args.write and not args.verify_only:
        ap.error("需要 --write 或 --verify-only")

    db = SessionLocal()
    summary: Dict[str, Any] = {"xlsx": str(XLSX), "backup_note": "see backups/ before write"}
    try:
        if args.write:
            plans = build_host_plan(db)
            anchor = derive_storage_configurator(db)
            if abs(anchor["gen_coef"] - GEN_COEF) > 1e-6:
                raise RuntimeError(f"锚点代际系数 {anchor['gen_coef']} ≠ 确认值 {GEN_COEF}")
            host_stats = write_host(db, plans)
            sto_stats = write_storage(db, anchor)
            db.commit()
            summary["wrote"] = True
            summary["host"] = host_stats
            summary["storage"] = sto_stats
            summary["anchor"] = {
                "order_code": anchor["order_code"], "ctl_usd": anchor["ctl_usd"],
                "chassis_usd": anchor["chassis_usd"], "gen_coef": anchor["gen_coef"],
            }
        else:
            summary["wrote"] = False

        # reload contexts after commit
        host, sto = expected_after_write(db)
        # 试算表生成时未改 ME4 系数；核对应跳过这两台，另报自洽
        v = verify_against_xlsx(host, sto, skip_sto_models=set(DISCONTINUED))
        me4 = verify_me4(db, sto)
        summary["verify"] = v
        summary["me4"] = me4
        # 主机+存储（除 ME4）差异必须为 0；ME4 以写库后引擎自洽为准
        summary["ok"] = v["host_diffs"] == 0 and v["sto_diffs"] == 0
        if not summary["ok"]:
            db.rollback()
            print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
            raise SystemExit(2)
        print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()

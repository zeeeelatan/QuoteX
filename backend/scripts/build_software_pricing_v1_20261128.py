#!/usr/bin/env python3
"""软件产品库(925条) + 软件定价模型 v1.1 + 规格库(任务16已核实A/B/C实证) 同步落库脚本。

数据源：
1. pilot/DC基础数据.xlsx（设备一级分类 == '软件'，925 条）
2. pilot/采集任务_20261128/16_软件全量授权规格与目录价采集_结果_2026-11-28.xlsx（第2轮实证）
3. backend/scripts/finalize_software_expert_model_20261128.py（v1.1 定稿参数、组件、模板与专家诊断逻辑）

用法：
  python3 backend/scripts/build_software_pricing_v1_20261128.py           # 预演校验（回滚）
  python3 backend/scripts/build_software_pricing_v1_20261128.py --apply   # 正式提交落库
"""
from __future__ import annotations

import argparse
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import openpyxl
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
ROOT_DIR = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(SCRIPT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.database import SessionLocal
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.software_pricing import (
    SoftwareDevice,
    SoftwarePricingBom,
    SoftwarePricingBrand,
    SoftwarePricingParam,
    SoftwarePricingPart,
    SoftwarePricingTemplate,
)
from app.software_pricing.engine import load_software_context
from finalize_software_expert_model_20261128 import (
    DC_XLSX,
    PARAMS,
    PARTS,
    R2_XLSX,
    TEMPLATES_DEF,
    assign_v11_template,
    expert_enrich_item,
    infer_vendor_tier,
)

COLLECT_DATE = "2026-11-28"
SPEC_SECTION = "软件授权规格与生命周期参数"


def _clean(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).replace("\xa0", " ").strip()
    return "" if s in ("nan", "None", "—") else s


def _extract_site(url: str) -> str:
    if not url:
        return "official"
    try:
        netloc = urlparse(url).netloc.lower()
        return netloc or "official"
    except Exception:
        return "official"


def _infer_license_mode(nature: str, tpl_id: str) -> str:
    if nature == "随硬件附带·不独立计价":
        return "随终端/网络/安全硬件附带内置系统"
    if nature == "跨类硬件一体机待归并":
        return "跨类物理硬件一体机SKU(归硬件库)"
    if nature == "开源软件·支持基准":
        if tpl_id == "T-SW-VIRT-BUILTIN":
            return "宿主OS内置免独立SKU·支持基准口径"
        return "开源协议免许可费·商业技术支持订阅等效基准"
    if tpl_id in ("T-SW-OS-LNX-SUB", "T-SW-OS-LNX-SAP", "T-SW-DB-CLOUD"):
        return "商业年度订阅折算等效基准"
    if tpl_id in (
        "T-SW-OS-WIN-STD", "T-SW-OS-WIN-DC", "T-SW-OS-UNIX",
        "T-SW-MW-ENT", "T-SW-MW-TUXEDO",
        "T-SW-DB-ENT-INTL", "T-SW-DB-REPL", "T-SW-DB-ORACLE", "T-SW-DB-RAC",
    ):
        return "商业按物理核(Per Core/Processor)生产授权"
    if tpl_id in ("T-SW-OS-LNX-DOM", "T-SW-VIRT-HCI", "T-SW-VIRT-MGR", "T-SW-VIRT-SRV", "T-SW-DB-DOM", "T-SW-STO-MP"):
        return "商业按物理路数/双路节点永久授权"
    if tpl_id in ("T-SW-OS-DESK-COM", "T-SW-OS-WIN-ESS", "T-SW-OS-RTOS-COM"):
        return "商业按终端席位/实例永久授权"
    return "商业平台底座 + 容量/并发/受管规模包授权"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入 PostgreSQL 数据库")
    args = parser.parse_args()

    if not DC_XLSX.exists():
        raise FileNotFoundError(f"未找到基础数据文件: {DC_XLSX}")
    if not R2_XLSX.exists():
        raise FileNotFoundError(f"未找到任务16第2轮采集结果文件: {R2_XLSX}")

    df_dc = pd.read_excel(DC_XLSX)
    df_sw = df_dc[df_dc["设备一级分类"] == "软件"].copy()
    assert len(df_sw) == 925, f"Expected 925 software rows, got {len(df_sw)}"

    wb_r2 = openpyxl.load_workbook(R2_XLSX, read_only=True, data_only=True)
    group_info: dict[str, dict[str, str]] = {}
    ws_grp = wb_r2["1_产品版本组_目录价与授权采集"]
    for row in list(ws_grp.iter_rows(values_only=True))[1:]:
        if not row or not row[1]:
            continue
        gid = _clean(row[1])
        group_info[gid] = {
            "license_type": _clean(row[11]) if len(row) > 11 else "",
            "metric_raw": _clean(row[12]) if len(row) > 12 else "",
            "min_qty_rule": _clean(row[13]) if len(row) > 13 else "",
            "price_note": _clean(row[24]) if len(row) > 24 else "",
        }

    r2_item_map: dict[str, dict[str, str]] = {}
    for sn in ("A_操作系统_699条", "B_基础软件_167条", "C_应用软件_59条"):
        ws = wb_r2[sn]
        for row in list(ws.iter_rows(values_only=True))[1:]:
            if not row or not row[1]:
                continue
            sid = _clean(row[1])
            r2_item_map[sid] = {
                "gid": _clean(row[2]),
                "std_name": _clean(row[14]),
                "ga": _clean(row[15])[:32],
                "eos": _clean(row[16])[:32],
                "eosl": _clean(row[17])[:32],
                "lc": _clean(row[18]),
                "srv": _clean(row[19]),
                "vst": _clean(row[20]),
                "vgr": _clean(row[21]),
                "url": _clean(row[22]),
                "evid": _clean(row[23]),
                "rem": _clean(row[24]),
            }

    tpl_meta = {
        tid: {"family": fam, "name": tname, "nature": nat, "metric": metric, "std_scope": std_s, "full_scope": full_s}
        for tid, fam, tname, nat, metric, std_s, full_s, _ in TEMPLATES_DEF
    }

    mfr_counts = df_sw["厂商"].value_counts()
    vendors_list = []
    for mfr_name in mfr_counts.index:
        ms = str(mfr_name).strip()
        tl, cf, vn = infer_vendor_tier(ms)
        vendors_list.append((ms, tl, cf, vn))

    parsed_rows: list[dict[str, Any]] = []
    for seq, (orig_idx, row) in enumerate(df_sw.iterrows(), start=1):
        sid = f"SW-{seq:05d}"
        mfr_s = str(row["厂商"] or "").strip()
        ser_s = _clean(row["设备系列"])
        raw_mod = str(row["设备型号"] or "").replace("\xa0", " ").strip()
        cat2_s = _clean(row["设备二级分类"])
        cat3_s = _clean(row["设备三级分类"])
        scen_s = _clean(row["业务场景"])
        grade_s = _clean(row["设备档次"])
        rem_s = _clean(row["备注"])
        raw_p = row["整机价格"]
        orig_p = float(raw_p) if pd.notna(raw_p) and float(raw_p) > 0 else None

        nat, in_p, fam, tid = assign_v11_template(row)
        in_standalone = (in_p == "是")
        r2 = r2_item_map[sid]
        gid = r2["gid"]
        g_meta = group_info.get(gid, {})

        is_r2_verified = (r2["vst"] != "无法核实" and bool(r2["vst"]))
        if is_r2_verified:
            canon_name = r2["std_name"] or raw_mod
            ga_str = r2["ga"] or None
            eos_str = r2["eos"] or None
            eosl_str = r2["eosl"] or None
            lc_str = r2["lc"] or None
            lc_basis = f"第2轮{r2['vgr']}级实证核实({r2['evid'] or '官方生命周期库'})"
            root_tag = "R0_第2轮已核实生命周期"
            source_lvl = r2["vgr"] or "A"
            verify_status = "官网已核实" if source_lvl == "A" else "官网部分核实"
        else:
            exp = expert_enrich_item(mfr_s, ser_s, raw_mod, cat2_s, cat3_s, rem_s)
            canon_name = exp["canon"]
            ga_str = exp["ga"]
            eos_str = None
            eosl_str = exp["eosl"]
            lc_str = exp["lc"]
            lc_basis = exp["basis"]
            root_tag = exp["root"]
            source_lvl = "专家补全"
            verify_status = "专家知识补全"

        tp = tpl_meta.get(tid)
        lic_mode = g_meta.get("license_type") or _infer_license_mode(nat, tid)
        metric_u = tp["metric"] if tp else "不独立计软件原值"
        std_scope = tp["std_scope"] if tp else nat
        srv_str = r2["srv"] or ("随硬件整体维保" if not in_standalone else "可独立维保")

        if in_standalone and tp:
            classify_basis = f"[{root_tag}] 归入 {tid}（{tp['name']}）；{lc_basis}"
            summary_parts = [
                f"标准产品：{canon_name}",
                f"属性：{nat}",
                f"授权度量：{metric_u}",
                f"标准起配：{std_scope}",
                f"生命周期：{lc_str or '—'}（GA: {ga_str or '—'} / EOSL: {eosl_str or '—'}）",
            ]
        else:
            classify_basis = f"[{root_tag}] {nat}，保留台账不独立重算软件原值；{lc_basis}"
            summary_parts = [
                f"标准名称：{canon_name}",
                f"软件属性标注：{nat}",
                f"维保口径：{srv_str}",
                f"说明：{lc_basis}",
            ]
        if r2["rem"]:
            summary_parts.append(f"采集备注：{r2['rem'][:160]}")

        parsed_rows.append({
            "seq_no": seq,
            "standard_id": sid,
            "orig_row": int(orig_idx) + 2,
            "group_id": gid,
            "manufacturer": mfr_s[:128],
            "series": ser_s[:128] or None,
            "model": raw_mod[:256],
            "canonical_name": canon_name[:256] if canon_name else None,
            "scenario": scen_s[:64] or None,
            "category_2": cat2_s[:64] or None,
            "category_3": cat3_s[:64] or None,
            "device_grade": grade_s[:32] or None,
            "orig_remark": rem_s or None,
            "software_nature": nat[:64],
            "in_standalone_pricing": in_standalone,
            "software_family": fam[:64],
            "template_id": tid[:64] if tid else None,
            "original_price": orig_p,
            "license_mode": lic_mode[:128] if lic_mode else None,
            "metric_unit": metric_u[:128] if metric_u else None,
            "std_scope_desc": std_scope,
            "serviceability": srv_str[:64] if srv_str else None,
            "root_cause_tag": root_tag[:128],
            "classify_basis": classify_basis,
            "verify_status": verify_status,
            "ga_date": ga_str[:64] if ga_str else None,
            "eos_date": eos_str[:64] if eos_str else None,
            "eosl_date": eosl_str[:64] if eosl_str else None,
            "lifecycle_status": lc_str[:64] if lc_str else None,
            "lifecycle_basis": lc_basis,
            "spec_summary": " | ".join(summary_parts)[:1500],
            "source_level": source_lvl[:32] if source_lvl else None,
            "source_url": r2["url"] or None,
            "evidence_file": r2["evid"][:256] if r2["evid"] else None,
            "is_verified_spec": is_r2_verified,
            "spec_fields": [
                ("标准产品名称", canon_name),
                ("软件属性标注", nat),
                ("所属软件报价族", fam),
                ("授权计价模式", lic_mode),
                ("计价度量单位(Metric)", metric_u),
                ("标准起配口径", std_scope),
                ("发布日期(GA)", ga_str or ""),
                ("主流支持截止(EOS)", eos_str or ""),
                ("扩展支持/停服日期(EOSL)", eosl_str or ""),
                ("当前生命周期状态", lc_str or ""),
                ("三方维保可服务性", srv_str),
                ("来源分级", source_lvl),
                ("证据存档文件", r2["evid"]),
                ("核实备注", (r2["rem"] or lc_basis)[:400]),
            ],
        })

    db = SessionLocal()
    changes = Counter()
    try:
        # 1. Upsert Params (62)
        ex_params = {p.name: p for p in db.query(SoftwarePricingParam).all()}
        for idx, (sec, name, label, val, calib_t, note) in enumerate(PARAMS, start=1):
            p = ex_params.get(name)
            if p is None:
                db.add(SoftwarePricingParam(
                    sort_order=idx, section=sec, name=name, label=label,
                    value=float(val), formula=None, calib_type=calib_t, note=note,
                ))
                changes["param_added"] += 1
            else:
                p.sort_order = idx
                p.section = sec
                p.label = label
                p.value = float(val)
                p.calib_type = calib_t
                p.note = note
                changes["param_updated"] += 1

        # 2. Upsert Parts (57)
        ex_parts = {pt.pn: pt for pt in db.query(SoftwarePricingPart).all()}
        for idx, (pn, pcls, desc, apply_bc, p_name, metric, p_nat, note) in enumerate(PARTS, start=1):
            pt = ex_parts.get(pn)
            bc_bool = (apply_bc == "是")
            if pt is None:
                db.add(SoftwarePricingPart(
                    sort_order=idx, pn=pn, part_class=pcls, description=desc,
                    apply_brand_coef=bc_bool, price_value=None, price_formula=p_name,
                    metric_unit=metric, price_nature=p_nat,
                    price_source="任务16软件定价模型v1.1", price_date=COLLECT_DATE, remark=note,
                ))
                changes["part_added"] += 1
            else:
                pt.sort_order = idx
                pt.part_class = pcls
                pt.description = desc
                pt.apply_brand_coef = bc_bool
                pt.price_formula = p_name
                pt.metric_unit = metric
                pt.price_nature = p_nat
                pt.remark = note
                changes["part_updated"] += 1

        # 3. Upsert Templates (36) & BOMs
        ex_tpls = {t.template_id: t for t in db.query(SoftwarePricingTemplate).all()}
        for idx, (tid, fam, tname, nat, metric, std_s, full_s, bom_items) in enumerate(TEMPLATES_DEF, start=1):
            t = ex_tpls.get(tid)
            if t is None:
                db.add(SoftwarePricingTemplate(
                    sort_order=idx, template_id=tid, family=fam, name=tname,
                    software_nature=nat, metric_unit=metric,
                    standard_config=std_s, full_config=full_s,
                    note="软件定价模型v1.1七级逻辑自洽阶梯",
                ))
                changes["template_added"] += 1
            else:
                t.sort_order = idx
                t.family = fam
                t.name = tname
                t.software_nature = nat
                t.metric_unit = metric
                t.standard_config = std_s
                t.full_config = full_s
                changes["template_updated"] += 1

            cur_boms = db.query(SoftwarePricingBom).filter(SoftwarePricingBom.template_id == tid).all()
            if not cur_boms:
                for b_idx, (pn, sq, fq, sc) in enumerate(bom_items, start=1):
                    db.add(SoftwarePricingBom(
                        sort_order=b_idx, template_id=tid, pn=pn,
                        qty=float(sq), full_qty=float(fq), is_scalable=(sc == "是"),
                    ))
                    changes["bom_added"] += 1

        # 4. Upsert Brands (69)
        ex_brands = {b.manufacturer: b for b in db.query(SoftwarePricingBrand).all()}
        for idx, (mfr_s, tier_lbl, coef, v_note) in enumerate(vendors_list, start=1):
            b = ex_brands.get(mfr_s)
            if b is None:
                db.add(SoftwarePricingBrand(
                    sort_order=idx, manufacturer=mfr_s[:128], tier_label=tier_lbl,
                    coefficient=float(coef), note=v_note,
                ))
                changes["brand_added"] += 1
            else:
                b.sort_order = idx
                b.tier_label = tier_lbl
                b.coefficient = float(coef)
                b.note = v_note
                changes["brand_updated"] += 1

        db.flush()

        # 5. Upsert DeviceSpecProduct for verified Task 16 items (A/B/C verified, 640 rows)
        existing_specs = {
            sp.product_code: sp
            for sp in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.device_category == "软件").all()
            if sp.product_code
        }
        spec_id_map: dict[str, int] = {}
        for item in parsed_rows:
            if not item["is_verified_spec"]:
                continue
            sid = item["standard_id"]
            sp = existing_specs.get(sid)
            fields_non_empty = [(k, v) for k, v in item["spec_fields"] if v]
            if sp is None:
                sp = DeviceSpecProduct(
                    batch="软件-任务16实证核实",
                    source="软件授权规格与生命周期采集(任务16)",
                    product_code=sid,
                    manufacturer=item["manufacturer"],
                    series=item["series"],
                    model=item["model"],
                    device_category="软件",
                    site=_extract_site(item["source_url"] or ""),
                    channel_type="官网" if item["source_level"] == "A" else "生命周期实证库",
                    page_url=item["source_url"] or "",
                    pdf_filename=(item["evidence_file"] or "")[:250] or None,
                    collect_date=COLLECT_DATE,
                    collection_result="已提取",
                    field_count=len(fields_non_empty),
                )
                db.add(sp)
                db.flush()
                for f_idx, (fk, fv) in enumerate(fields_non_empty, start=1):
                    db.add(DeviceSpecField(
                        product_id=sp.id,
                        section=SPEC_SECTION,
                        field_name=fk,
                        field_value=fv,
                        sort_order=f_idx,
                    ))
                existing_specs[sid] = sp
                changes["spec_added"] += 1
            spec_id_map[sid] = sp.id

        # 6. Upsert SoftwareDevice (925 rows)
        ex_devs = {d.standard_id: d for d in db.query(SoftwareDevice).all() if d.standard_id}
        dev_cols = (
            "seq_no", "orig_row", "group_id", "manufacturer", "series", "model", "canonical_name",
            "scenario", "category_2", "category_3", "device_grade", "orig_remark",
            "software_nature", "in_standalone_pricing", "software_family", "template_id",
            "original_price", "license_mode", "metric_unit", "std_scope_desc", "serviceability",
            "root_cause_tag", "classify_basis", "verify_status", "ga_date", "eos_date",
            "eosl_date", "lifecycle_status", "lifecycle_basis", "spec_summary",
            "source_level", "source_url", "evidence_file",
        )
        for item in parsed_rows:
            sid = item["standard_id"]
            sp_id = spec_id_map.get(sid)
            d = ex_devs.get(sid)
            if d is None:
                d = SoftwareDevice(
                    standard_id=sid,
                    spec_product_id=sp_id,
                    spec_match_method="task16_verified" if sp_id else None,
                    **{k: item[k] for k in dev_cols},
                )
                db.add(d)
                changes["device_added"] += 1
            else:
                for k in dev_cols:
                    setattr(d, k, item[k])
                d.spec_product_id = sp_id
                d.spec_match_method = "task16_verified" if sp_id else None
                changes["device_updated"] += 1

        db.flush()

        # 7. Engine Verification & Monotonic Ladder Assertions
        ctx = load_software_context(db)
        all_devs = db.query(SoftwareDevice).filter(SoftwareDevice.is_archived == False).order_by(SoftwareDevice.seq_no).all()
        assert len(all_devs) == 925, f"Expected 925 devices in DB, got {len(all_devs)}"

        priced_cnt = 0
        non_std_cnt = 0
        ratios = []
        fam_cnt = Counter()
        nat_cnt = Counter()
        for d in all_devs:
            res = ctx.compute_device(d)
            fam_cnt[d.software_family] += 1
            nat_cnt[d.software_nature] += 1
            if res["standard_price"] is not None:
                priced_cnt += 1
                if res["price_ratio"] is not None:
                    ratios.append(res["price_ratio"])
            else:
                non_std_cnt += 1

        assert priced_cnt == 827, f"Expected 827 standalone priced items, got {priced_cnt}"
        assert non_std_cnt == 98, f"Expected 98 non-standalone items, got {non_std_cnt}"

        def _tpl_std(tid: str, mfr: str) -> int:
            anc = ctx.compute_template_anchor(tid, brand_coef=ctx.get_brand_coef(mfr))
            return int(anc["standard_price"])

        os_chain = [
            _tpl_std("T-SW-OS-DESK-COM", "微软/Micorosoft"),
            _tpl_std("T-SW-OSS-OS-SRV", "红帽/Red Hat"),
            _tpl_std("T-SW-OS-WIN-ESS", "微软/Micorosoft"),
            _tpl_std("T-SW-OS-LNX-DOM", "麒麟软件/Kylinsoft"),
            _tpl_std("T-SW-OS-LNX-SUB", "红帽/Red Hat"),
            _tpl_std("T-SW-OS-WIN-STD", "微软/Micorosoft"),
            _tpl_std("T-SW-OS-LNX-SAP", "红帽/Red Hat"),
            _tpl_std("T-SW-OS-WIN-DC", "微软/Micorosoft"),
            _tpl_std("T-SW-OS-UNIX", "国际商业机器/IBM"),
            _tpl_std("T-SW-OS-MAINFRAME", "国际商业机器/IBM"),
        ]
        assert os_chain == sorted(os_chain) and len(set(os_chain)) == len(os_chain), f"OS inversion: {os_chain}"

        db_chain = [
            _tpl_std("T-SW-OSS-DB", "10gen/10gen"),
            _tpl_std("T-SW-DB-CLOUD", "阿里云/aliyun"),
            _tpl_std("T-SW-DB-DOM", "达梦/Dameng"),
            _tpl_std("T-SW-DB-ENT-INTL", "微软/Micorosoft"),
            _tpl_std("T-SW-DB-REPL", "甲骨文&SUN/ORACLE&SUN"),
            _tpl_std("T-SW-DB-ORACLE", "甲骨文&SUN/ORACLE&SUN"),
            _tpl_std("T-SW-DB-RAC", "甲骨文&SUN/ORACLE&SUN"),
        ]
        assert db_chain == sorted(db_chain) and len(set(db_chain)) == len(db_chain), f"DB inversion: {db_chain}"

        med = statistics.median(ratios) if ratios else 0.0
        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print(f"Total=925 | Priced={priced_cnt} | Non-standalone={non_std_cnt} | VerifiedSpecs={len(spec_id_map)}")
        print(f"Nature breakdown = {dict(nat_cnt)}")
        print(f"Family breakdown = {dict(fam_cnt)}")
        print(f"Median std/orig ratio = {med:.3f} | OS ladder = {os_chain} | DB ladder = {db_chain}")

        if args.apply:
            db.commit()
            print("Committed Software Product Library & Pricing Model v1.1 to PostgreSQL successfully.")
        else:
            db.rollback()
            print("Rolled back (use --apply to persist).")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()

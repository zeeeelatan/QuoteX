"""小型机恢复入库（2026-11-20，D-062 ⑧）。

建库时移出设备库的小型机（工作簿 pilot/主机设备-满配-新版.xlsx「小型机」页）按小型机模型推定为小型机或 HMC 的，
恢复到四处：
- server_device（设备数据库）：挂小型机模板、代际、路数，代际依据「官方型号规则」，机型类别「小型机」
  （HMC 为「小型机管理控制台（HMC）」）；
- device_inventory（主设备库，智能匹配用）：按 pilot/DC基础数据.xlsx 原行补回；
- lenovo_framework_models：按 dc_inventory 来源补回（与库内小型机一致）；
- device_spec_product：去掉备注「已移出设备库：小型机」，并关联到 server_device。
推定为 x86 的（如 Ultra 40、Superdome Flex）不恢复。已存在的跳过，可重复运行。默认只预览，加 --apply 写库。
    venv/bin/python scripts/restore_minicomputers.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import openpyxl  # noqa: E402
from sqlalchemy import func, text  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.importer import normalize_tier  # noqa: E402
from app.server_pricing.minicomputer import PLATFORM_NAME, classify, machine_class  # noqa: E402
from build_minicomputer_model import ROOT, TODAY, load_removed  # noqa: E402

DC_FILE = ROOT / "pilot" / "DC基础数据.xlsx"
REMOVED_MARK = "已移出设备库：小型机"
GEN_BASIS = "官方型号规则"
FRAMEWORK_NOTE = "来自 device_inventory.主机设备.小型机"
RESTORE_KINDS = {"小型机", "HMC"}


def _s(v) -> str:
    return str(v).strip() if v is not None else ""


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def load_dc():
    """DC 基础数据：(厂商, 型号) → (行号, 原行)；同名多行时优先主机设备。"""
    ws = openpyxl.load_workbook(DC_FILE, read_only=True)["基础数据"]
    index = {}
    for i, r in enumerate(ws.iter_rows(min_row=2, max_col=11, values_only=True), start=2):
        if not r[2]:
            continue
        key = (_s(r[0]), _s(r[2]))
        if key not in index or (r[5] == "主机设备" and index[key][1][5] != "主机设备"):
            index[key] = (i, r)
    return index


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()
    removed = load_removed()
    dc = load_dc()

    db = SessionLocal()
    try:
        have_sid = {s for (s,) in db.query(ServerDevice.standard_id).all()}
        have_model = {(_s(m), _s(x)) for m, x in db.query(ServerDevice.manufacturer, ServerDevice.model).all()}
        seq = db.query(func.max(ServerDevice.seq_no)).scalar() or 0
        specs = {code: pid for pid, code in db.execute(text(
            "select id, product_code from device_spec_product where product_code is not null and remark like :m"),
            {"m": f"%{REMOVED_MARK}%"}).all()}
        mfr_ids = {n: i for i, n in db.execute(text("select id, name from manufacturer")).all()}

        kinds, skipped, no_dc, new_devices = Counter(), [], [], []
        inv_added = fw_added = 0
        for r in removed:
            m = classify(r["manufacturer"], r["series"], r["model"])
            kinds[m.kind] += 1
            if m.kind not in RESTORE_KINDS:
                continue
            if not m.template_id:
                skipped.append((r["standard_id"], r["model"], "模型推不出模板"))
                continue
            key = (_s(r["manufacturer"]), _s(r["model"]))
            if r["standard_id"] in have_sid or key in have_model:
                dup = "本次重复" if key in {(_s(x.manufacturer), _s(x.model)) for x, _ in new_devices} else "设备库已有"
                skipped.append((r["standard_id"], r["model"], dup))
                continue
            row_no, dcr = dc.get(key, (None, None))
            if dcr is None:
                no_dc.append((r["standard_id"], r["model"]))
                dcr = (r["manufacturer"], r["series"], r["model"], "云端", "硬件", "主机设备", "小型机", None,
                       r["original_price"], None, None)
            grade = _s(dcr[9]) or None
            rack = _num(dcr[10])
            price = _num(dcr[8]) if dcr[8] is not None else r["original_price"]
            seq += 1
            d = ServerDevice(
                seq_no=seq, standard_id=r["standard_id"], manufacturer=r["manufacturer"], series=r["series"] or dcr[1],
                model=r["model"], alias="", scenario=dcr[3], category_1=dcr[4], category_2=dcr[5], category_3=dcr[6],
                machine_class=machine_class(m), template_id=m.template_id, tier=normalize_tier("标准", grade),
                generation=m.generation or "通用", rack_units=rack, device_grade=grade, original_price=price,
                verify_status="待核", source_row=str(row_no) if row_no else None, original_remark=dcr[7],
                machine_type="非x86服务器", third_party="待核", third_party_note="三方维保可行性待核（视主板/定制件而定）",
                cpu_sockets=float(m.sockets) if m.sockets else None, generation_basis=GEN_BASIS,
                spec_product_id=specs.get(r["standard_id"]), spec_match_method="标准ID" if r["standard_id"] in specs else None,
                correction_note=f"{TODAY} 小型机恢复入库（D-062，建库时移出）：{PLATFORM_NAME.get(m.platform, m.kind)}，"
                                f"{m.basis}",
            )
            db.add(d)
            new_devices.append((d, m))
            have_sid.add(r["standard_id"])
            have_model.add(key)

            exists = db.execute(text(
                "select id from device_inventory where btrim(manufacturer)=:a and btrim(model_number)=:b limit 1"),
                {"a": key[0], "b": key[1]}).scalar()
            if exists is None:
                exists = db.execute(text(
                    "insert into device_inventory (manufacturer, device_series, model_number, business_scenario, "
                    "primary_category, secondary_category, tertiary_category, remarks, device_price, device_grade, "
                    "rack_height_u, manufacturer_id, manufacturer_name) values (:mfr,:ser,:model,:scn,:c1,:c2,:c3,:rem,"
                    ":price,:grade,:rack,:mid,:mname) returning id"),
                    {"mfr": dcr[0], "ser": dcr[1], "model": dcr[2], "scn": dcr[3], "c1": dcr[4], "c2": dcr[5],
                     "c3": dcr[6], "rem": dcr[7], "price": price, "grade": grade,
                     "rack": int(rack) if rack else None, "mid": mfr_ids.get(_s(dcr[0])),
                     "mname": _s(dcr[0]) if _s(dcr[0]) in mfr_ids else None}).scalar()
                inv_added += 1
            fw_cat = "小型机" if dcr[6] == "小型机" else "服务器"
            fw = db.execute(text(
                "insert into lenovo_framework_models (device_category, brand, series, model, source, source_ref_id, notes) "
                "values (:cat,:brand,:ser,:model,'dc_inventory',:ref,:note) "
                "on conflict (device_category, brand, model) do nothing"),
                {"cat": fw_cat, "brand": key[0], "ser": dcr[1], "model": key[1], "ref": exists, "note": FRAMEWORK_NOTE})
            fw_added += fw.rowcount

        remark_fixed = db.execute(text(
            "update device_spec_product set remark = nullif(btrim(replace(replace(remark, :m || '；', ''), :m, ''), '；'), ''), "
            "updated_at = now() where product_code = any(:codes) and remark like :like"),
            {"m": REMOVED_MARK, "codes": [d.standard_id for d, _ in new_devices], "like": f"%{REMOVED_MARK}%"}).rowcount
        db.flush()

        ctx = build_context(db)
        status, unpriced, by_plat = Counter(), Counter(), {}
        for d, m in new_devices:
            res = ctx.compute_device(d, with_lines=False)
            status[(res["price_status"], res["confidence"])] += 1
            if res["price_status"] != "已计价":
                unpriced[res.get("price_basis")] += 1
            if res.get("reference_price"):
                by_plat.setdefault(PLATFORM_NAME.get(m.platform, m.kind), []).append(res["reference_price"])

        print(f"移出型号 {len(removed)} 个：{dict(kinds)}")
        print(f"恢复设备库 {len(new_devices)} 台；主设备库补回 {inv_added} 条；框架型号补回 {fw_added} 条；"
              f"规格库去备注 {remark_fixed} 条；关联规格 {sum(1 for d, _ in new_devices if d.spec_product_id)} 台")
        if no_dc:
            print(f"DC 基础数据找不到原行 {len(no_dc)} 个（按工作簿补默认分类）：{no_dc[:10]}")
        if skipped:
            print(f"跳过 {len(skipped)} 个：{skipped[:20]}")
        print(f"计价状态：{dict(status)}")
        if unpriced:
            print(f"未计价原因：{dict(unpriced)}")
        for p, vals in sorted(by_plat.items()):
            print(f"  {p}：{len(vals)} 台，合计 {sum(vals):,.0f}，中位 {sorted(vals)[len(vals) // 2]:,.0f}")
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

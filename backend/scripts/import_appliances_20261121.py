"""一体机入库（2026-11-21，D-065）。

把 device_inventory 里二级分类「一体机设备」的 494 个型号写入 server_device：
- 机型类别用三级分类（数据库 / 中间件 / 超融合 / 备份一体机），形态记在机型类型；
- 不挂服务器模板，引擎标「需人工定价（专属定价模型待建）」；
- 旧库整机价写入原整机价，只作参考，不当成模型价；
- 整机系数、品牌系数未标定，不在这里填。

浪潮 K1（K800 / K910 / K930 / K950）在旧库标成「大型机」，定价库里已经按安腾小型机入库，本脚本不碰。
已存在的厂商 + 型号跳过。默认只预览，加 --apply 写库。
    venv/bin/python scripts/import_appliances_20261121.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, text  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.engine import APPLIANCE_CLASSES, MANUAL_PRICING, PENDING_MODEL  # noqa: E402

TODAY = "2026-11-21"
NOTE = (f"{TODAY} 一体机入库：按三级分类记形态，旧库整机价只作参考；"
        "整机系数与品牌系数未标定，不挂服务器模板（D-065）")
FORM = {
    "超融合一体机": "节点型",
    "备份一体机": "容量型",
    "数据库一体机": "规模型",
    "中间件一体机": "规模型",
}
DEFINITION = {
    "节点型": "超融合节点。标准价=该节点官方标配部件合计×整机系数×档次系数×品牌系数。系数未标定，当前不自动计价。",
    "容量型": "备份一体机 SKU。标准价=系列规格档基准价×品牌系数。系数未标定，当前不自动计价。扩展柜单独定价。",
    "规模型": "配置点各自计价（1/8、1/4、1/2、满配，或节点数）。标准价=该配置点官方配置部件合计×整机系数×品牌系数。系数未标定，当前不自动计价。",
}
# 定价库里还没有这些厂商，前缀避开已有标准 ID。
NEW_PREFIX = {
    "路坦力/NUTANIX": "NUTA",
    "爱数/EISOO": "EISO",
    "Veritas/Veritas": "VERI",
    "鼎甲科技/SCUTECK": "SCUT",
    "飞康/FreeStor": "FREE",
    "木浪云/MuLangCloud": "MULA",
    "火星高科/MARSTOR": "MARS",
    "SmartX/SmartX": "SMTX",
    "华仪科技/HUAYITECH": "HUAY",
    "沃趣/Woqutech": "WOQU",
    "宏杉/MacroSAN": "MACR",
    "信核数据/Infocore": "INFO",
    "星辰天合/XSKY": "XSKY",
    "美创/MeiChuang": "MEIC",
    "科力锐/Clerware": "CLER",
    "浪擎/Wavetop": "WAVE",
    "天融信/TOPSEC": "TOPS",
    "成众志/ChengZhongZhi": "CZZH",
    "云祺/VINCHIN": "VINC",
    "中科同向/HeartsOne": "HERT",
    "青云/QingCloud": "QING",
    "数存/DatApp": "DTAP",
    "ARCSERVE/ARCSERVE": "ARCS",
    "德拓/DataTom": "DTOM",
    "天华星航/Tianhua Xinghang": "THXH",
    "和力记易/UPM": "UPM",
    "安超/ArcherOS": "ARCH",
}


def _s(v) -> str:
    return str(v).strip() if v is not None else ""


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def prefix_of(manufacturer: str, known: dict[str, str]) -> str:
    if manufacturer in known:
        return known[manufacturer]
    if manufacturer in NEW_PREFIX:
        return NEW_PREFIX[manufacturer]
    raise SystemExit(f"厂商没有标准 ID 前缀：{manufacturer}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        rows = db.execute(text(
            "select id, manufacturer, device_series, model_number, device_price, device_grade, "
            "rack_height_u, business_scenario, primary_category, secondary_category, tertiary_category, remarks "
            "from device_inventory where secondary_category='一体机设备' "
            "order by tertiary_category, manufacturer, model_number")).all()
        have = {(_s(m), _s(x)) for m, x in db.query(ServerDevice.manufacturer, ServerDevice.model).all()}
        used = {s for (s,) in db.query(ServerDevice.standard_id).all() if s}
        known: dict[str, str] = {}
        for mfr, sid in db.query(ServerDevice.manufacturer, ServerDevice.standard_id):
            if not sid or "-" not in sid:
                continue
            known.setdefault(_s(mfr), sid.split("-", 1)[0])
        seq = db.query(func.max(ServerDevice.seq_no)).scalar() or 0
        nxt = Counter()
        added, skipped = [], []
        for r in rows:
            key = (_s(r.manufacturer), _s(r.model_number))
            cls = _s(r.tertiary_category)
            if cls not in APPLIANCE_CLASSES:
                raise SystemExit(f"未登记的三级分类：{cls}（{key[1]}）")
            if key in have:
                skipped.append(key)
                continue
            pfx = prefix_of(key[0], known)
            n = nxt[pfx] + 1
            while f"{pfx}-A{n:04d}" in used:
                n += 1
            nxt[pfx] = n
            sid = f"{pfx}-A{n:04d}"
            used.add(sid)
            form = FORM[cls]
            seq += 1
            d = ServerDevice(
                seq_no=seq, standard_id=sid, manufacturer=key[0], series=_s(r.device_series) or None,
                model=key[1], alias="", scenario=_s(r.business_scenario) or None,
                category_1=_s(r.primary_category) or None, category_2=_s(r.secondary_category) or None,
                category_3=cls, machine_class=cls, machine_type=form, template_id=None,
                rack_units=_num(r.rack_height_u), device_grade=_s(r.device_grade) or None,
                original_price=_num(r.device_price), verify_status="待核", source_row=str(r.id),
                original_remark=_s(r.remarks) or None, official_definition=DEFINITION[form],
                generation_basis="未核实", correction_note=NOTE,
            )
            db.add(d)
            added.append(d)
            have.add(key)
        db.flush()

        ctx = build_context(db)
        status, bad = Counter(), []
        for d in added:
            res = ctx.compute_device(d)
            status[res["price_status"]] += 1
            if res["price_status"] != MANUAL_PRICING or PENDING_MODEL not in (res.get("price_basis") or ""):
                bad.append((d.standard_id, d.model, res["price_status"], res.get("price_basis"), res.get("reference_price")))
            if res.get("reference_price") is not None:
                bad.append((d.standard_id, d.model, "算出了参考价", res.get("reference_price")))

        by_cls = Counter(d.machine_class for d in added)
        print(f"旧库一体机 {len(rows)} 台，新写入 {len(added)} 台，已在定价库 {len(skipped)} 台")
        for cls, n in sorted(by_cls.items(), key=lambda kv: -kv[1]):
            print(f"  {cls}（{FORM[cls]}）：{n}")
        print(f"计价状态：{dict(status)}")
        if bad:
            print("不应自动计价的行：")
            for item in bad[:20]:
                print(" ", item)
            db.rollback()
            raise SystemExit(1)
        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

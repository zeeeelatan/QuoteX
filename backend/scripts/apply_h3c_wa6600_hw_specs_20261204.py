"""按 WA6600 硬件描述 6W100 补录各款型自己的规格表。

不把系列行 WA6600 写成某一款的规格。产品代码行与正文型号成对的，用同一张表。
PoE_OUT 只在写明 15W 时记入供电功率。功耗里的两套数字不选一个当作 PoE 功率。
本地电源不写「双」。毫米高度不换算成 U。不改模板，不改已有核实状态。
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.network_pricing.engine import load_network_context  # noqa: E402

PDF_SRC = ROOT / "pilot/H3C WA6600系列无线接入点 硬件描述-6W100-正文.pdf"
PDF_REL = "网络-新华三/H3C-WA6600-硬件描述-6W100.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "硬件描述6W100"
BATCH = "新华三硬件描述补录_20261204"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")

# poe_w 只来自「对外供电最大功耗为15W」。power 不含触发词。
SPECS = {
    "WA6620": dict(size="225×225×40mm", weight="1050g", poe_w=15, power="54V DC本地供电",
                   down="GE2，对外供电最大15W", up="GE1；2.5GE",
                   note="225×225×40mm，1050g。待机 4.5W。整机 ≤17.6W（不含 PoE_OUT 和 USB），≤35.1W（含）。GE2 对外供电最大 15W。内置全向天线。IP41。-10℃～55℃。"),
    "WA6620X": dict(size="250×250×79.5mm", weight="1800g", poe_w=15, power=None,
                    down="GE2，对外供电最大15W", up="GE1；GE3 SFP",
                    note="2.2 节标题同时覆盖 WA6620X 与 WA6620X-EX，规格表没有再拆列。250×250×79.5mm，1800g。待机 5W。整机 ≤16W（不含 PoE_OUT），≤31W（含）。GE2 对外供电最大 15W。IP68。-40℃～65℃。"),
    "WA6620X-EX": dict(size="250×250×79.5mm", weight="1800g", poe_w=15, power=None,
                       down="GE2，对外供电最大15W", up="GE1；GE3 SFP",
                       note="与 WA6620X 同节。250×250×79.5mm，1800g。待机 5W。整机 ≤16W（不含 PoE_OUT），≤31W（含）。GE2 对外供电最大 15W。IP68。-40℃～65℃。"),
    "WA6620X-LI": dict(size="250×250×79.5mm", weight="1800g", poe_w=15, power=None,
                       down="GE2，对外供电最大15W", up="GE1；GE3 SFP",
                       note="250×250×79.5mm，1800g。待机 5W。整机 ≤16W（不含 PoE_OUT），≤31W（含）。GE2 对外供电最大 15W。内置定向天线 2.4G/5G 各 11dBi。IP68。-40℃～65℃。"),
    "WA6620XE-LI": dict(size="250×250×79.5mm", weight="1800g", poe_w=None, power=None,
                        down="GE2，可对标准PD供电", up="GE1；GE3 SFP",
                        note="250×250×79.5mm，1800g。待机 5W。整机 ≤16W（不含 PoE_OUT），≤31W（含）。GE2 写明可对标准 PD 供电，未给出瓦数。外置全向天线。IP68。-40℃～65℃。"),
    "WA6622": dict(size="215×215×45mm", weight="940g", poe_w=15, power="54V DC本地供电",
                   down="GE，对外供电最大15W", up="5GE",
                   note="215×215×45mm（不含安装件），940g。待机 4.86W。整机 ≤22.5W（不含 PoE_OUT/USB），≤40W（含）。GE 对外供电最大 15W。IP42。-10℃～55℃。"),
    "WA6624X": dict(size="250×250×79.5mm", weight="1800g", poe_w=None, power=None,
                    down=None, up="GE1；GE2 SFP",
                    note="250×250×79.5mm，1800g。待机 5W。整机 ≤16.2W。规格表没有 PoE_OUT 瓦数。外置天线。IP68。-40℃～70℃。"),
    "WA6628": dict(size="239×236×52mm", weight="1300g", poe_w=None, power="54V DC本地供电",
                   down=None, up="10GE；GE",
                   note="239×236×52mm，1300g。待机 6.75W。整机 ≤26.22W（不含 USB），≤28.72W（含）。规格表没有对外供电瓦数。IP42。-10℃～55℃。"),
    "WA6628X": dict(size="280×280×85mm", weight="3.2kg", poe_w=None, power="100~264V AC",
                    down=None, up="GE；10GE1 SFP+；10GE2 SFP+",
                    note="280×280×85mm，3.2kg。待机 8W。整机 ≤37W（不含 PoE_OUT），≤52W（含）。未给出对外供电瓦数。外置天线。100~264V AC。IP68。-40℃～70℃。"),
    "WA6628E-T": dict(size="260×210×40mm", weight="2.4kg", poe_w=None, power="直流+110V或交流220V",
                      down=None, up="GE1/GE2；10GE SFP+",
                      note="260×210×40mm，2.4kg。待机 8W。整机 ≤40W。本地供电为直流 +110V 或交流 220V，不写成双电源。IP41。-40℃～70℃。"),
    "WA6630X": dict(size="260×260×394mm", weight="4000g", poe_w=None, power=None,
                    down=None, up=None,
                    note="260×260×394mm，4000g。待机 10W。整机 ≤48.6W（含 PoE_OUT）。规格表没有单独的对外供电瓦数，也没有以太网口清单。内置天线 2.4G 5dBi、5G 4dBi。IP68。-40℃～65℃。"),
    "WA6636": dict(size="225×225×46mm", weight="1050g", poe_w=15, power="54V DC本地供电",
                   down="GE2，对外供电最大15W", up="10GE；GE1",
                   note="225×225×46mm，1050g。待机 8W。整机 ≤22.5W（不含 PoE_OUT/USB），≤40W（含）。GE2 对外供电最大 15W。IP42。-10℃～55℃。"),
    "WA6638": dict(size="239×236×52mm", weight="1300g", poe_w=15, power="54V DC本地供电",
                   down="GE，对外供电最大15W", up="10GE",
                   note="239×236×52mm，1300g。待机 6.48W。整机 ≤29.75W（不含 PoE_OUT/USB），≤47.25W（含）。GE 对外供电最大 15W。IP42。-10℃～55℃。"),
    "WA6638i": dict(size="265×265×48mm", weight="2100g", poe_w=15, power="PoE、DC 54V或电源注入器",
                    down="GE，对外供电最大15W", up="10GE1；10GE2电口与10GE3 SFP+为Combo",
                    note="265×265×48mm，2100g。待机 18W。整机 ≤52.5W（不含 PoE_OUT/USB），≤70W（含）。GE 对外供电最大 15W。10GE2 电口与 10GE3 光口是 Combo，不能同时工作。供电方式为 PoE、DC 54V 或电源注入器。IP42。-10℃～55℃。"),
}
CODE_TO_MODEL = {
    "EWP-WA6620-FIT": "WA6620",
    "EWP-WA6620X-FIT": "WA6620X",
    "EWP-WA6628-FIT": "WA6628",
    "EWP-WA6638-FIT": "WA6638",
    "EWP-WA6638i-FIT": "WA6638i",
}
CREATE = ("WA6620", "WA6620X-EX", "WA6624X", "WA6638i")


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def alloc_ids(db):
    used, max_seq = set(), 0
    for sid, seq in db.query(NetworkDevice.standard_id, NetworkDevice.seq_no).all():
        if seq:
            max_seq = max(max_seq, int(seq))
        tail = (sid or "").split("-")[-1]
        if tail.isdigit():
            used.add(int(tail))
    return max(used or {0}) + 1, max_seq + 1, used


def add_fields(db, product, pairs):
    existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
    order = len(existing)
    for name, value in pairs:
        if (SECTION, name) in existing:
            continue
        db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
        order += 1
    db.flush()
    product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()


def ensure_product(db, device):
    product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
    if product is None:
        product = DeviceSpecProduct(
            batch=BATCH, source="原厂硬件描述", manufacturer=MFR, series=device.series or "WA",
            model=device.model, device_category="网络", collection_result="已提取", site="H3C官网",
            collect_date="2025-06-17", channel_type="原厂硬件描述",
            channel_note="WA6600 硬件描述 6W100，按款型规格表提取",
            pdf_filename=PDF_REL, field_count=0, remark="未改模板。未把系列行写成单型号。",
        )
        db.add(product)
        db.flush()
        device.spec_product_id = product.id
    return product


def apply_spec(device, spec):
    if spec["poe_w"] is not None and device.poe_power_w is None:
        device.poe_power_w = spec["poe_w"]
        if device.is_poe is not True:
            device.is_poe = True
    if device.power_spec in (None, "") and spec["power"]:
        device.power_spec = spec["power"]
    if not device.downlink_ports and not device.uplink_ports:
        if spec["down"]:
            device.downlink_ports = spec["down"]
        if spec["up"]:
            device.uplink_ports = spec["up"]
    if not device.spec_summary:
        device.spec_summary = "硬件描述6W100：" + spec["note"]
    elif "6W100" not in device.spec_summary:
        device.spec_summary = device.spec_summary.rstrip() + " | 硬件描述6W100：" + spec["note"]
    if device.verify_status in (None, "", "模型初算"):
        device.verify_status = "原厂手册已映射"
        if not device.spec_match_method:
            device.spec_match_method = "原厂手册/型号精确匹配"
    if not device.source_level:
        device.source_level = "A"
    if not device.evidence_file:
        device.evidence_file = PDF_REL


def main():
    apply = "--apply" in sys.argv
    for spec in SPECS.values():
        if spec["power"] and any(k in spec["power"].lower() for k in TRIGGERS):
            raise SystemExit(spec["power"])
    db = SessionLocal()
    try:
        number, seq_no, used = alloc_ids(db)
        created = []
        for name in CREATE:
            exists = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
            ).one_or_none()
            if exists:
                continue
            while number in used:
                number += 1
            device = NetworkDevice(
                seq_no=seq_no, standard_id=f"NET-{number:05d}", source_sheet="C_无线网络设备",
                manufacturer=MFR, series="WA", model=name, category_3="无线网络设备",
                network_family="无线网络设备", template_id="T-WL-AP-PRO",
                classify_basis="高端高密/室外无线AP", is_poe=False,
            )
            db.add(device)
            db.flush()
            used.add(number)
            number += 1
            seq_no += 1
            created.append(name)
        targets = []
        for device in db.query(NetworkDevice).filter(NetworkDevice.manufacturer == MFR, NetworkDevice.is_archived == False).all():
            key = CODE_TO_MODEL.get(device.model, device.model if device.model in SPECS else None)
            if key:
                targets.append((device, key))
        series = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "WA6600", NetworkDevice.is_archived == False,
        ).one()
        ctx = load_network_context(db)
        before = {d.id: price_of(ctx, d) for d, _k in targets}
        before_series = (series.expansion_slots, series.power_spec, series.spec_summary, price_of(ctx, series))
        for device, key in targets:
            spec = SPECS[key]
            product = ensure_product(db, device)
            add_fields(db, product, [
                ("外形", f"{spec['size']}，重量 {spec['weight']}。高度为毫米，不改机架 U 数。"),
                ("规格", spec["note"]),
                ("手册存档", PDF_REL),
            ])
            apply_spec(device, spec)
        db.flush()
        ctx2 = load_network_context(db)
        bad, changed = [], []
        for device, key in targets:
            after = price_of(ctx2, device)
            spec = SPECS[key]
            if spec["power"] and device.power_spec and any(k in device.power_spec.lower() for k in TRIGGERS):
                bad.append((device.model, device.power_spec))
            if device.rack_units not in (None, 0) and device.model in CREATE:
                bad.append((device.model, "rack", device.rack_units))
            if after != before[device.id]:
                bad.append((device.model, "price", before[device.id], after))
            print(device.standard_id, device.model, "poe", device.poe_power_w, "price", after, device.verify_status)
        if (series.expansion_slots, series.power_spec, series.spec_summary, price_of(ctx2, series)) != before_series:
            bad.append(("WA6600 series changed",))
        if bad:
            print(bad)
            raise SystemExit("mismatch")
        print("created", created)
        audit = {"pdf": str(PDF_SRC), "created": created, "updated": [d.model for d, _k in targets]}
        out = ROOT / "docs/数据纠偏记录" / f"H3C_WA6600_hw_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            PDF_DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF_SRC, PDF_DEST)
            out.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback")
    finally:
        db.close()


if __name__ == "__main__":
    main()

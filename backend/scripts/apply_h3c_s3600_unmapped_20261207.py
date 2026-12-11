"""按 S3600 安装手册 V1.03 表 1-15～1-17 补未映射整机。

只写手册点名的型号。系列行和 S3600V2/V3 不写。
43.6mm 不写成 U。交流和直流都支持时电源配置留空。
PoE 总功率有交流、直流两套数字时不写入 poe_power_w。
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

MFR = "新华三/H3C"
AC = "100V～240V AC，50/60Hz"
UP4 = "4个千兆SFP口"
UP2 = "2个千兆SFP口；2个10/100/1000M电口"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
HTML = ROOT / "pilot/H3C S3600系列以太网交换机安装手册-V1.03.html"
HTML_REL = "网络-新华三/H3C-S3600-安装手册-V1.03.html"
URL = "https://www.h3c.com/cn/d_200802/335251_30005_0.htm"
SECTION = "安装手册S3600V103"
CONTROLS = (
    "S3600", "S3600-EI", "S3600-SI",
    "S3600V2-EI", "S3600V2-SI", "S3600V3-EI", "S3600V3-SI",
    "S3600V2-28TP-SI",
)

# model, down, up, power or None, is_poe, note
JOBS = [
    ("S3600-28P-SI", "24个10/100M电口", UP4, AC, False,
     "440×260×43.6mm。3.5kg 按单元格宽度覆盖本列与 S3600-28TP-SI。最大功耗 40W。只支持交流。PoE远程受电不支持。43.6mm 未标 U。"),
    ("S3600-28TP-SI", "24个10/100M电口", UP2, AC, False,
     "440×260×43.6mm。与 S3600-28P-SI 共用 3.5kg。最大功耗 40W。只支持交流。上行是 2 个千兆 SFP 加 2 个千兆电口，不是 Combo。"),
    ("S3600-52P-SI", "48个10/100M电口", UP4, AC, False,
     "440×260×43.6mm，4kg。最大功耗 50W。只支持交流。PoE远程受电不支持。"),
    ("S3600-28P-EI", "24个10/100M电口", UP4, None, False,
     "440×260×43.6mm。3.5kg 按单元格宽度覆盖本列与 S3600-28F-EI。最大功耗 40W。交流和直流都支持，电源配置留空。"),
    ("S3600-28F-EI", "24个百兆SFP口", UP2, None, False,
     "440×260×43.6mm，与 S3600-28P-EI 共用 3.5kg。最大功耗 65W。下行是百兆 SFP，不是电口。交流和直流都支持。"),
    ("S3600-52P-EI", "48个10/100M电口", UP4, None, False,
     "440×260×43.6mm，4kg。最大功耗 50W。交流和直流都支持，电源配置留空。"),
    ("S3600-28P-PWR-EI", "24个10/100M电口", UP4, None, True,
     "与 S3600-28P-PWR-SI 同一列。440×420×43.6mm，5.8kg。端口支持 PoE 远程供电。交流 PoE 300W、直流 PoE 370W，不取单一总功率。整机交流 450W、直流 430W 不是 PoE 总功率。"),
    ("S3600-28P-PWR-SI", "24个10/100M电口", UP4, None, True,
     "与 S3600-28P-PWR-EI 同一列。440×420×43.6mm，5.8kg。交流 PoE 300W、直流 PoE 370W。电源配置留空。43.6mm 未标 U。"),
    ("S3600-52P-PWR-EI", "48个10/100M电口", UP4, None, True,
     "与 S3600-52P-PWR-SI 同一列。440×420×43.6mm，6.2kg。交流 PoE 300W、直流 PoE 740W，不取单一总功率。整机交流 465W、直流 820W 不是 PoE 总功率。"),
    ("S3600-52P-PWR-SI", "48个10/100M电口", UP4, None, True,
     "与 S3600-52P-PWR-EI 同一列。440×420×43.6mm，6.2kg。交流 PoE 300W、直流 PoE 740W。电源配置留空。"),
]


def next_standard_id(db):
    used = set()
    max_seq = 0
    for sid, seq in db.query(NetworkDevice.standard_id, NetworkDevice.seq_no).all():
        if seq:
            max_seq = max(max_seq, int(seq))
        tail = (sid or "").split("-")[-1]
        if tail.isdigit():
            used.add(int(tail))
    number = max(used or {0}) + 1
    while number in used:
        number += 1
    return f"NET-{number:05d}", max_seq + 1


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def snapshot(device):
    return (device.template_id, device.expansion_slots, device.rack_units, device.power_spec, device.downlink_ports, device.poe_power_w, device.verify_status, device.is_poe)


def main():
    apply = "--apply" in sys.argv
    for job in JOBS:
        if job[3] and any(word in job[3].lower() for word in TRIGGERS):
            raise SystemExit(job[0])
    db = SessionLocal()
    try:
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        base = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "S3600-28P-SI", NetworkDevice.is_archived == False,
        ).one()
        poe_sib = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "S3600-28P-PWR-EI", NetworkDevice.is_archived == False,
        ).one()
        ctx = load_network_context(db)
        before_controls = {c.id: (snapshot(c), price_of(ctx, c)) for c in controls}
        touched = []
        created_names = []
        for model, down, up, power, is_poe, note in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one_or_none()
            created = device is None
            if created:
                standard_id, seq_no = next_standard_id(db)
                device = NetworkDevice(
                    seq_no=seq_no, standard_id=standard_id, source_sheet=base.source_sheet,
                    manufacturer=MFR, series=base.series, model=model,
                    category_3=base.category_3, network_family=base.network_family,
                    template_id=poe_sib.template_id, classify_basis=poe_sib.classify_basis,
                    is_poe=is_poe, spec_match_method="原厂手册/型号精确匹配",
                    verify_status="原厂手册已映射", source_level="A",
                    source_url=URL, evidence_file=HTML_REL,
                )
                db.add(device)
                db.flush()
                created_names.append(model)
            old_price = price_of(ctx, device)
            old_tpl = device.template_id
            old_ru = device.rack_units
            old_slots = device.expansion_slots
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch="新华三未映射补录_20261207", source="原厂安装手册", manufacturer=MFR,
                    series=device.series or "S3600", model=model, device_category="网络",
                    collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2007-04-12",
                    channel_type="原厂安装手册", channel_note="安装手册 V1.03，只写该型号自己的列。",
                    field_count=0, remark="毫米不写成 U。两套 PoE 功率不写入单一总功率。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            elif not product.page_url:
                product.page_url = URL
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            fields = [("型号规格", note), ("页面存档", HTML_REL), ("页面地址", URL)]
            if power:
                fields.insert(1, ("输入电压", power))
            for name, value in fields:
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
                order += 1
            db.flush()
            product.field_count = order
            if not device.downlink_ports and not device.uplink_ports:
                device.downlink_ports = down
                device.uplink_ports = up
            if power and device.power_spec in (None, ""):
                device.power_spec = power
            if is_poe and not device.is_poe:
                device.is_poe = True
            if device.poe_power_w is not None and model.endswith(("PWR-EI", "PWR-SI")):
                raise SystemExit(f"{model} already has poe watt")
            if not device.evidence_file:
                device.evidence_file = HTML_REL
            if not device.source_url:
                device.source_url = URL
            if not device.spec_match_method:
                device.spec_match_method = "原厂手册/型号精确匹配"
            if device.verify_status in (None, "", "模型初算"):
                device.verify_status = "原厂手册已映射"
            if not device.source_level:
                device.source_level = "A"
            summary = device.spec_summary or ""
            if SECTION not in summary:
                device.spec_summary = (summary.rstrip() + " | " + SECTION + "：" + down + "；" + up).strip(" |")
            touched.append((device, created, old_price, old_tpl, old_ru, old_slots))
        ctx2 = load_network_context(db)
        bad = []
        for device, created, old_price, old_tpl, old_ru, old_slots in touched:
            after = price_of(ctx2, device)
            if not created and after != old_price:
                bad.append((device.model, "price", old_price, after))
            if device.template_id != old_tpl or device.rack_units != old_ru or device.expansion_slots is not None:
                bad.append((device.model, "frozen", device.template_id, device.expansion_slots, device.rack_units))
            if device.poe_power_w is not None:
                bad.append((device.model, "poe", device.poe_power_w))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger", device.power_spec))
            if device.model.endswith(("EI", "PWR-SI")) and device.power_spec:
                bad.append((device.model, "power", device.power_spec))
            print(("NEW " if created else "UPD "), device.standard_id, device.model, device.template_id, after, "poe", device.is_poe, device.power_spec)
        for control in controls:
            now = (snapshot(control), price_of(ctx2, control))
            if now != before_controls[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, control.verify_status, price_of(ctx2, control)[0])
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_unmapped_S3600_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/html" / HTML_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HTML, dest)
            out.write_text(json.dumps({"created": created_names, "left_unchanged": list(CONTROLS)}, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out, "created", len(created_names))
        else:
            db.rollback()
            print("preview rollback", len(touched))
    finally:
        db.close()


if __name__ == "__main__":
    main()

"""按 S10500X 官网彩页补四台整机。

业务板槽写入 expansion_slots。主控槽、交换网板槽不并入。
交换容量是无图例的两组数字，不写入 switching_cap_gbps。
交流和直流都列出，且订购必选 1 个电源，电源配置留空。
S10508X 网板“7（5+2）*”标注为后续路标，不当成当前槽位。
系列行 S10500X 和彩页未点名的 S10516X 不写。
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
PDF = ROOT / "pilot/H3C S10500X系列以太网核心交换机官网彩页.pdf"
PDF_REL = "网络-新华三/H3C-S10500X系列以太网核心交换机官网彩页.pdf"
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Core_Switch/S10500/S10500X/"
SECTION = "产品彩页S10500X"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
CONTROLS = ("S10500X", "S10516X", "S10508")

# model, slots, ru, mpps, price, note
JOBS = [
    ("S10506X", 6, 9, 345600, (480300, 735300),
     "业务板 6 槽。主控 2 槽。交换网板 5 槽，其中 2 个集成在主控，不并入业务槽。397×440×660mm，9RU。交换容量彩页写作 1071/3213Tbps，无图例，不取单一数值。包转发 345600Mpps。"),
    ("S10508X", 8, 14, 460800, (565300, 905300),
     "业务板 8 槽。主控 2 槽。交换网板格写作 7（5 个独立网板+2 个主控集成）并标*，页注为后续路标支持，不写入当前槽位。620×440×660mm，14RU。交换容量 1904/5752Tbps，无图例。包转发 460800Mpps。"),
    ("S10508X-V", 8, 21, 460800, (565300, 905300),
     "业务板 8 槽，竖式插槽。主控 2 槽。交换网板 5 槽，不并入业务槽。930×440×660mm，21RU。交换容量 1904/5752Tbps，无图例。包转发 460800Mpps。"),
    ("S10510X", 10, 15, 691200, (650300, 1075300),
     "业务板 10 槽。主控 2 槽。交换网板 5 槽，其中 2 个集成在主控，不并入业务槽。664×440×660mm，15RU。交换容量 2380/7190Tbps，无图例。包转发 691200Mpps。"),
]
COMMON = (
    "正交 CLOS。交流 100V～240V 与直流 -48V～-60V 都列出，订购必选 1 个电源模块，电源配置留空。"
    "主控 1+1、电源 M+N、网板 N+M 只记能力。0℃～45℃，湿度 5%～95%。"
    "单机最大 256 个 100GE、512 个 40GE 或 768 个万兆是选配业务板后的上限，不写入固定端口。"
)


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
    return (
        device.template_id, device.expansion_slots, device.rack_units, device.power_spec,
        device.switching_cap_gbps, device.forwarding_mpps, device.verify_status, device.form_factor,
    )


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        base = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "S10508X-V", NetworkDevice.is_archived == False,
        ).one()
        ctx = load_network_context(db)
        before_controls = {c.id: (snapshot(c), price_of(ctx, c)) for c in controls}
        touched = []
        created_names = []
        for model, slots, ru, mpps, expect, note in JOBS:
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
                    template_id=base.template_id, classify_basis=base.classify_basis,
                    is_poe=False, spec_match_method="官网彩页/型号精确匹配",
                    verify_status="官网已核实", source_level="A",
                    source_url=URL, evidence_file=PDF_REL, form_factor="框式",
                )
                db.add(device)
                db.flush()
                created_names.append(model)
            old_price = price_of(ctx, device)
            old_tpl = device.template_id
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch="新华三未映射补录_20261207", source="官网彩页", manufacturer=MFR,
                    series=device.series or "S10500", model=model, device_category="网络",
                    collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2026-11-02",
                    channel_type="官网彩页", channel_note="只写该型号自己的列。网板槽不并入业务槽。",
                    pdf_filename=PDF_REL, field_count=0,
                    remark="两组交换容量不取单一数值。标*为后续路标。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            if not product.pdf_filename:
                product.pdf_filename = PDF_REL
            if not product.page_url:
                product.page_url = URL
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            for name, value in (("型号规格", note), ("系列共性", COMMON), ("彩页存档", PDF_REL), ("页面地址", URL)):
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
                order += 1
            db.flush()
            product.field_count = order
            if device.expansion_slots is None:
                device.expansion_slots = slots
            if device.rack_units is None:
                device.rack_units = ru
            if device.forwarding_mpps is None:
                device.forwarding_mpps = mpps
            if not device.form_factor:
                device.form_factor = "框式"
            if not device.evidence_file:
                device.evidence_file = PDF_REL
            if not device.source_url:
                device.source_url = URL
            if not device.spec_match_method:
                device.spec_match_method = "官网彩页/型号精确匹配"
            if device.verify_status in (None, "", "模型初算"):
                device.verify_status = "官网已核实"
            if not device.source_level:
                device.source_level = "A"
            summary = device.spec_summary or ""
            marker = f"{SECTION}：业务板{slots}槽，{ru}RU"
            if marker not in summary:
                device.spec_summary = (summary.rstrip() + " | " + marker).strip(" |")
            touched.append((device, created, old_price, old_tpl, expect, slots, ru))
        ctx2 = load_network_context(db)
        bad = []
        for device, created, old_price, old_tpl, expect, slots, ru in touched:
            after = price_of(ctx2, device)
            if after != expect:
                bad.append((device.model, "price", old_price, after, expect))
            if device.template_id != old_tpl:
                bad.append((device.model, "template", old_tpl, device.template_id))
            if device.expansion_slots != slots or device.rack_units != ru:
                bad.append((device.model, "slots", device.expansion_slots, device.rack_units))
            if device.switching_cap_gbps is not None or device.power_spec or device.downlink_ports or device.uplink_ports:
                bad.append((device.model, "empty", device.switching_cap_gbps, device.power_spec, device.downlink_ports))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print(("NEW " if created else "UPD "), device.standard_id, device.model, device.template_id, old_price, "->", after, "slots", device.expansion_slots, "ru", device.rack_units)
        for control in controls:
            now = (snapshot(control), price_of(ctx2, control))
            if now != before_controls[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, control.verify_status, price_of(ctx2, control)[0], "slots", control.expansion_slots)
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S10500X_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF, dest)
            prices = {}
            for device, _created, old_price, _old_tpl, expect, slots, _ru in touched:
                prices[device.model] = {"before": list(old_price), "after": list(expect), "slots": slots}
            out.write_text(json.dumps({
                "created": created_names,
                "prices": prices,
                "left_unchanged": list(CONTROLS),
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out, "created", len(created_names))
        else:
            db.rollback()
            print("preview rollback", len(touched))
    finally:
        db.close()


if __name__ == "__main__":
    main()

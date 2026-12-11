"""按 S12500G-AF 官网彩页把已核对的槽位和高度写进设备行。

三台整机已有 2026-12-03 规格表。业务槽、高度、外形与彩页一致，原先只写在规格字段里。
彩页交换容量、包转发率与旧规格表不同，且容量是无图例的两组数字，不覆盖原字段，不写入单一数值。
交换网板 6 是三列合并，不并入业务槽。交流和直流都列出，电源配置留空。
系列行 S12500G-AF 不写。不改模板，不改核实状态。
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
PDF = ROOT / "pilot/H3C S12500G-AF智能融合核心交换机官网彩页.pdf"
PDF_REL = "网络-新华三/H3C-S12500G-AF智能融合核心交换机官网彩页.pdf"
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Core_Switch/S12500/S12500G-AF/"
SECTION = "产品彩页S12500G-AF"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")

# model, slots, ru, expect price, note
JOBS = [
    ("S12504G-AF", 4, 6, (136500, 186900),
     "业务板 4 槽，与原规格表一致。主控 2 槽。交换网板 6 为三列合并，不并入业务槽。264×440×857mm，6U。彩页交换容量 953/2859Tbps、包转发 230400Mpps；2026-12-03 规格表为 387T/1161T、115200M。两组容量无图例，不覆盖原字段，不写入单一数值。"),
    ("S12508G-AF", 8, 12, (565300, 905300),
     "业务板 8 槽，与原规格表一致。主控 2 槽。交换网板 6 为三列合并，不并入业务槽。531×440×857mm，12U。彩页交换容量 1906/5718Tbps、包转发 460800Mpps；2026-12-03 规格表为 645T/1935T、230400M。不覆盖原字段。"),
    ("S12516G-AF", 16, 21, (905300, 1585300),
     "业务板 16 槽，与原规格表一致。主控 2 槽。交换网板 6 为三列合并，不并入业务槽。931×440×857mm，21U。彩页交换容量 3813/11439Tbps、包转发 921600Mpps；2026-12-03 规格表为 1290T/3870T、460800M。不覆盖原字段。"),
]
COMMON = "正交 CLOS，框式。交流 100V～240V，直流 -48V～-60V 及 240V～380V DC。订购推荐起配 2 个电源，不是出厂标配双电源，电源配置留空。1+1、M+N、N+M 只记能力。"


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def snapshot(device):
    return (
        device.template_id, device.expansion_slots, device.rack_units, device.power_spec,
        device.switching_cap_gbps, device.forwarding_mpps, device.verify_status,
        device.source_url, device.evidence_file,
    )


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        control = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "S12500G-AF", NetworkDevice.is_archived == False,
        ).one()
        ctx = load_network_context(db)
        before_control = (snapshot(control), price_of(ctx, control))
        touched = []
        for model, slots, ru, expect, note in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one()
            if device.spec_product_id is None:
                raise SystemExit(f"{model} has no spec product")
            product = db.get(DeviceSpecProduct, device.spec_product_id)
            slot_field = db.query(DeviceSpecField).filter(
                DeviceSpecField.product_id == product.id,
                DeviceSpecField.field_name == "业务板槽位数",
            ).one()
            if slot_field.field_value.strip() != str(slots):
                raise SystemExit(f"{model} stored slots {slot_field.field_value}")
            old_price = price_of(ctx, device)
            old_tpl = device.template_id
            old_status = device.verify_status
            if not product.pdf_filename:
                product.pdf_filename = PDF_REL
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
            if not device.form_factor:
                device.form_factor = "框式"
            summary = device.spec_summary or ""
            marker = f"{SECTION}：业务板{slots}槽，{ru}U"
            if marker not in summary:
                device.spec_summary = (summary.rstrip() + " | " + marker).strip(" |")
            touched.append((device, old_price, old_tpl, old_status, expect, slots, ru))
        ctx2 = load_network_context(db)
        bad = []
        for device, old_price, old_tpl, old_status, expect, slots, ru in touched:
            after = price_of(ctx2, device)
            if after != expect:
                bad.append((device.model, "price", old_price, after, expect))
            if device.template_id != old_tpl or device.verify_status != old_status:
                bad.append((device.model, "frozen", device.template_id, device.verify_status))
            if device.expansion_slots != slots or device.rack_units != ru or device.form_factor != "框式":
                bad.append((device.model, "slots", device.expansion_slots, device.rack_units, device.form_factor))
            if device.switching_cap_gbps is not None or device.forwarding_mpps is not None or device.power_spec:
                bad.append((device.model, "numeric", device.switching_cap_gbps, device.forwarding_mpps, device.power_spec))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print("UPD", device.standard_id, device.model, device.template_id, old_price, "->", after, "slots", device.expansion_slots, "ru", device.rack_units, device.verify_status)
        if (snapshot(control), price_of(ctx2, control)) != before_control:
            bad.append((control.model, "control"))
        print("control", control.standard_id, control.model, control.verify_status, price_of(ctx2, control)[0], "slots", control.expansion_slots)
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S12500G-AF_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF, dest)
            prices = {
                device.model: {"before": list(old_price), "after": list(expect), "slots": slots, "ru": ru}
                for device, old_price, _tpl, _status, expect, slots, ru in touched
            }
            out.write_text(json.dumps({"prices": prices, "left_unchanged": ["S12500G-AF"]}, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback", len(touched))
    finally:
        db.close()


if __name__ == "__main__":
    main()

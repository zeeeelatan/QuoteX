"""按《Aolynk S1500L系列数字电视楼道交换机彩页》（2012-03-16）补两款楼道交换机。

彩页写明全系列只有 S1508L 和 S1516L。尺寸、电压、9W、防雷是两列合并，左列印一次。
背板带宽不是交换容量，不写入 switching_cap。Console 与端口 1 复用，不另计端口。
内置电源，电源字段不写「双」或「冗余」。正文写了 1U，空着的机架高度补 1。
已有端口不改。SOHO 行和系列行不写这页的规格。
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

PDF_SRC = ROOT / "pilot/Aolynk S1500L系列数字电视楼道交换机彩页.pdf"
PDF_REL = "网络-新华三/H3C-Aolynk-S1500L系列数字电视楼道交换机彩页.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品彩页S1500L"
PLACEHOLDER = "官方规格未列电源冗余方式"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
VOLT = "100～240V AC，50/60Hz"
SHARED = (
    "266×162×44mm。两列合并，只在左列印一次。输入电压、功耗 9W、共模 7KV、"
    "0℃～40℃、湿度 5%～95%、自然散热同样是合并单元格。内置电源，无风扇。1U 钢壳，11 英寸，可上机架。"
)

MODELS = {
    "Aolynk S1508L": dict(mpps=1.19, fill=False, note="8个10/100Base-TX，其中端口8为Uplink。端口1～7互相隔离，只能和端口8互通。Console与端口1复用。背板带宽1.6Gbps，转发能力1.19Mpps。MAC 8K。" + SHARED),
    "Aolynk S1516L": dict(mpps=2.38, fill=False, note="16个10/100Base-TX，其中端口16为Uplink。端口1～15互相隔离，只能和端口16互通。Console与端口1复用。背板带宽3.2Gbps，转发能力2.38Mpps。MAC 8K。" + SHARED),
    "S1508L": dict(mpps=1.19, fill=True,
                   down="8个10/100Base-TX，其中端口8为Uplink",
                   up="端口8为Uplink；Console与端口1复用，不另计端口",
                   note="8个10/100Base-TX，其中端口8为Uplink。端口1～7互相隔离。背板带宽1.6Gbps，转发能力1.19Mpps。MAC 8K。" + SHARED),
    "S1516L": dict(mpps=2.38, fill=True,
                   down="16个10/100Base-TX，其中端口16为Uplink",
                   up="端口16为Uplink；Console与端口1复用，不另计端口",
                   note="16个10/100Base-TX，其中端口16为Uplink。端口1～15互相隔离。背板带宽3.2Gbps，转发能力2.38Mpps。MAC 8K。" + SHARED),
}
CONTROLS = ["S1500", "SOHO-S1508L", "Aolynk S1505L"]


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def main():
    apply = "--apply" in sys.argv
    if any(word in VOLT.lower() for word in TRIGGERS):
        raise SystemExit(VOLT)
    db = SessionLocal()
    try:
        devices = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in MODELS]
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before = {d.id: (price_of(ctx, d), d.template_id, d.verify_status, d.is_poe, d.switching_cap_gbps, d.downlink_ports, d.uplink_ports, d.rack_units, d.form_factor) for d in devices}
        before_controls = {c.id: (c.power_spec, c.downlink_ports, c.uplink_ports, c.forwarding_mpps, c.rack_units, price_of(ctx, c)) for c in controls}
        for device in devices:
            spec = MODELS[device.model]
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch="新华三S1500L彩页_20261204", source="原厂彩页", manufacturer=MFR,
                    series=device.series or "S1500L", model=device.model, device_category="网络",
                    collection_result="已提取", site="H3C官网", collect_date="2012-03-16",
                    channel_type="原厂彩页", channel_note="Aolynk S1500L 彩页只有 S1508L 和 S1516L。",
                    pdf_filename=PDF_REL, field_count=0, remark="背板带宽不写入交换容量。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            elif not product.pdf_filename:
                product.pdf_filename = PDF_REL
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            for name, value in (("型号规格", spec["note"]), ("输入电压", VOLT + "。内置通用电源。"), ("手册存档", PDF_REL)):
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
                order += 1
            db.flush()
            product.field_count = order
            if device.power_spec in (None, "", PLACEHOLDER):
                device.power_spec = VOLT
            if device.forwarding_mpps is None:
                device.forwarding_mpps = spec["mpps"]
            if device.rack_units is None:
                device.rack_units = 1
            if not device.form_factor:
                device.form_factor = "机架式"
            if not device.evidence_file:
                device.evidence_file = PDF_REL
            if spec["fill"]:
                if device.downlink_ports or device.uplink_ports:
                    raise SystemExit(f"{device.model} already has ports")
                device.downlink_ports = spec["down"]
                device.uplink_ports = spec["up"]
            summary = device.spec_summary or ""
            if "彩页S1500L" not in summary:
                device.spec_summary = (summary.rstrip() + " | 彩页S1500L：" + spec["note"][:100]).strip(" |")
        ctx2 = load_network_context(db)
        bad = []
        for device in devices:
            spec = MODELS[device.model]
            after = price_of(ctx2, device)
            old_price, old_tpl, old_status, old_poe, old_sw, old_down, old_up, old_ru, old_ff = before[device.id]
            if after != old_price:
                bad.append((device.model, "price", old_price, after))
            if device.template_id != old_tpl or device.verify_status != old_status or device.is_poe != old_poe:
                bad.append((device.model, "frozen"))
            if device.switching_cap_gbps != old_sw:
                bad.append((device.model, "backplane-written", device.switching_cap_gbps))
            if not spec["fill"] and (device.downlink_ports, device.uplink_ports) != (old_down, old_up):
                bad.append((device.model, "ports-overwritten"))
            if old_ru is not None and device.rack_units != old_ru:
                bad.append((device.model, "rack"))
            if old_ff and device.form_factor != old_ff:
                bad.append((device.model, "form"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            if device.forwarding_mpps != spec["mpps"]:
                bad.append((device.model, "mpps", device.forwarding_mpps))
            print(device.standard_id, device.model, after, "mpps", device.forwarding_mpps, "ru", device.rack_units, "ff", device.form_factor, device.verify_status)
            print(" ", device.downlink_ports, "|", device.uplink_ports, "|", device.power_spec, "| sw", device.switching_cap_gbps)
        for control in controls:
            now = (control.power_spec, control.downlink_ports, control.uplink_ports, control.forwarding_mpps, control.rack_units, price_of(ctx2, control))
            if now != before_controls[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, price_of(ctx2, control))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S1500L_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        audit = {"pdf": PDF_REL, "models": list(MODELS), "created": [], "left_unchanged": CONTROLS,
                 "not_written": ["背板带宽不写入交换容量", "SOHO-S1508L", "系列行S1500"]}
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

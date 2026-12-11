"""按《Aolynk S1008A-G桌面型交换机产品》彩页（2012-03-16）补这一款。

彩页只列 S1008A-G。不把规格写到 S1008A、S1008AV 或 SOHO-S1008A-CN。
交换容量这一页明确写 1.6Gbps，空着的才写入。已有 1.6 和 1.19Mpps 不改。
高度是 34mm，彩页没有写 U。外置 9V AC，电源字段不写「双」或「冗余」。
已有端口不改。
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

PDF_SRC = ROOT / "pilot/Aolynk S1008A-G桌面型交换机产品.pdf"
PDF_REL = "网络-新华三/H3C-Aolynk-S1008A-G桌面型交换机.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品彩页S1008A-G"
PLACEHOLDER = "官方规格未列电源冗余方式"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
VOLT = "9V AC"
NOTE = (
    "无管理桌面型塑胶壳。150×110×34mm，彩页未标 U。8个10/100Mbps自适应以太网端口，没有单独的上联口。"
    "MAC 1K，缓存 768Kbits。包转发率 1.19Mpps，交换容量 1.6Gbps。功耗 4.5W。自然散热。"
    "运行 0℃～40℃，湿度 20%～85% 非凝露。存储 -10℃～70℃，湿度 10%～90%。"
)
CONTROLS = ["S1008A", "Aolynk S1008A", "SOHO-S1008A-CN"]
TARGETS = ["S1008A-G", "Aolynk S1008AG"]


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
        ).one() for name in TARGETS]
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before = {d.id: (price_of(ctx, d), d.template_id, d.verify_status, d.is_poe, d.downlink_ports, d.uplink_ports, d.switching_cap_gbps, d.forwarding_mpps, d.rack_units, d.form_factor) for d in devices}
        before_controls = {c.id: (c.power_spec, c.downlink_ports, c.switching_cap_gbps, c.forwarding_mpps, price_of(ctx, c)) for c in controls}
        for device in devices:
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch="新华三S1008AG彩页_20261204", source="原厂彩页", manufacturer=MFR,
                    series=device.series or "S1008A-G", model=device.model, device_category="网络",
                    collection_result="已提取", site="H3C官网", collect_date="2012-03-16",
                    channel_type="原厂彩页", channel_note="只适用于 S1008A-G。",
                    pdf_filename=PDF_REL, field_count=0, remark="34mm 不写成 U。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            elif not product.pdf_filename:
                product.pdf_filename = PDF_REL
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            for name, value in (("型号规格", NOTE), ("输入电压", VOLT), ("手册存档", PDF_REL)):
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
                order += 1
            db.flush()
            product.field_count = order
            if device.power_spec in (None, "", PLACEHOLDER):
                device.power_spec = VOLT
            if not device.downlink_ports and not device.uplink_ports:
                device.downlink_ports = "8个10/100Mbps自适应以太网端口"
                device.uplink_ports = "无"
            if device.switching_cap_gbps is None:
                device.switching_cap_gbps = 1.6
            if device.forwarding_mpps is None:
                device.forwarding_mpps = 1.19
            if not device.form_factor:
                device.form_factor = "桌面型"
            if not device.evidence_file:
                device.evidence_file = PDF_REL
            summary = device.spec_summary or ""
            if "彩页S1008A-G" not in summary:
                device.spec_summary = (summary.rstrip() + " | 彩页S1008A-G：8个10/100Mbps，9V AC，1.6Gbps，1.19Mpps").strip(" |")
        ctx2 = load_network_context(db)
        bad = []
        for device in devices:
            after = price_of(ctx2, device)
            old_price, old_tpl, old_status, old_poe, old_down, old_up, old_sw, old_mpps, old_ru, old_ff = before[device.id]
            if after != old_price:
                bad.append((device.model, "price", old_price, after))
            if (device.template_id, device.verify_status, device.is_poe, device.rack_units) != (old_tpl, old_status, old_poe, old_ru):
                bad.append((device.model, "frozen"))
            if old_down and device.downlink_ports != old_down:
                bad.append((device.model, "ports"))
            if old_up and device.uplink_ports != old_up:
                bad.append((device.model, "uplink"))
            if old_sw is not None and device.switching_cap_gbps != old_sw:
                bad.append((device.model, "sw"))
            if old_mpps is not None and device.forwarding_mpps != old_mpps:
                bad.append((device.model, "mpps"))
            if old_ff and device.form_factor != old_ff:
                bad.append((device.model, "form"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print(device.standard_id, device.model, device.template_id, after, "sw", device.switching_cap_gbps, "mpps", device.forwarding_mpps, "ru", device.rack_units, device.form_factor, device.verify_status)
            print(" ", device.downlink_ports, "|", device.uplink_ports, "|", device.power_spec)
        for control in controls:
            now = (control.power_spec, control.downlink_ports, control.switching_cap_gbps, control.forwarding_mpps, price_of(ctx2, control))
            if now != before_controls[control.id]:
                bad.append((control.model, "control", now))
            print("control", control.standard_id, control.model, control.forwarding_mpps, price_of(ctx2, control))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S1008AG_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            PDF_DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF_SRC, PDF_DEST)
            out.write_text(json.dumps({"pdf": PDF_REL, "models": TARGETS, "created": [], "left_unchanged": CONTROLS}, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback")
    finally:
        db.close()


if __name__ == "__main__":
    main()

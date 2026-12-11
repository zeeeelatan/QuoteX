"""按《H3C Mini 交换机产品彩页》（2020-01-14）补本页点名的型号。

无管理型的上行口与下行口共用，不另计端口。
44mm 不写成 U，已有 1U 保留。单端口 30W 不是 PoE 总功率，已有总功率不改。
电压按列拆开。电源字段不写「双」或「冗余」。
新版、系列合并行和 Mini S1324-E 不写这页的规格。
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

PDF_SRC = ROOT / "pilot/H3C Mini 交换机产品彩页.pdf"
PDF_REL = "网络-新华三/H3C-Mini交换机产品彩页.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品彩页Mini"
PLACEHOLDER = "官方规格未列电源冗余方式"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
AC = "100～240V AC，50/60Hz"
AC2 = "100～240V AC，50～60Hz"
DC12 = "12V DC，0.5A"
DC54 = "54V DC"
SHARE = "与下行口共用，不另计端口"
ENV = "运行 0℃～40℃。湿度 5%～95%。"

# stored model name -> down, up, power, note. sw/mpps only when the row is empty.
ROWS = {
    "Mini S26G": ("24个10/100/1000Base-T", "2个100/1000BASE-X SFP", AC,
                  "330×173×44mm。<18.6W。MAC 8K，三列合并。交换容量 52Gbps，包转发率 39Mpps。EEE。自然散热。订购描述为交流供电。"),
    "Mini S26": ("24个10/100Base-T", "1个10/100/1000Base-T；1个100/1000BASE-X SFP", AC,
                 "330×173×44mm。<10.5W。MAC 8K。交换容量 8.8Gbps，包转发率 6.6Mpps。订购描述为 24FE+1GE+1SFP，交流供电。"),
    "MiniS9G": ("8个10/100/1000Base-T", "1个100/1000BASE-X SFP", "12V DC",
                "235×105×27mm。<9W。MAC 8K。交换容量 18Gbps，包转发率 13.4Mpps。订购描述写成 9GE+1SFP、直流供电；系统特性表下行是 8 个千兆电口。"),
    "Mini S5G-U": ("5个10/100/1000Base-T", SHARE, DC12,
                   "105×90×27mm。<3.5W。MAC 2K。交换容量 10Gbps，包转发率 7.4Mpps。拨码开关这一格为 NA。直流 12V/0.5A 与 S8G-U 同一合并单元格。"),
    "Mini S8G-U": ("8个10/100/1000Base-T", SHARE, DC12,
                   "158×105×27mm。<3.5W。MAC 4K。交换容量 16Gbps，包转发率 12Mpps。拨码开关这一格为 NA。"),
    "Mini S16G-U": ("16个10/100/1000Base-T", SHARE, AC,
                    "330×173×44mm。<9.5W。MAC 8K。交换容量 32Gbps，包转发率 24Mpps。拨码开关与 S24G-U 同格，共三档。交流电压与 S24G-U、S24-U 同一合并单元格。"),
    "Mini S24G-U": ("24个10/100/1000Base-T", SHARE, AC,
                    "330×173×44mm。<16.5W。MAC 8K。交换容量 48Gbps，包转发率 36Mpps。拨码开关三档。"),
    "Mini S24-U": ("24个10/100Base-TX", SHARE, AC,
                   "330×173×44mm。<9.5W。MAC 8K。交换容量 4.8Gbps，包转发率 3.6Mpps。拨码开关这一格为 NA。"),
    "Mini S5-PWR": ("4个10/100Base-TX", "1个100Base-TX", DC54,
                    "158×105×27mm。PoE 总功率 57W，单端口最大 30W 不是总功率。功耗 <65W。MAC 1K。交换容量 1Gbps，包转发率 0.744Mpps。拨码支持一键 VLAN。无风扇。54V 与 S9-PWR 同一合并单元格。"),
    "Mini S9-PWR": ("8个10/100Base-TX", "1个100Base-TX", DC54,
                    "235×105×27mm。PoE 总功率 64W，单端口最大 30W 不是总功率。功耗 <70W。MAC 2K。交换容量 1.8Gbps，包转发率 1.34Mpps。拨码开关这一格为 NA。无风扇。"),
    "Mini S8-PWR-U": ("8个10/100Base-T", SHARE, AC2,
                      "160×88×27mm。PoE 总功率 60W，单端口最大 30W 不是总功率。功耗 <71W。MAC 2K。交换容量 1.6Gbps，包转发率 1.2Mpps。拨码开关这一格为 NA。无风扇。"),
    "Mini S8G-PWR-U": ("6个10/100/1000Base-T", "2个1000Base-TX", AC2,
                       "280×170×44mm。PoE 总功率 60W，单端口最大 30W 不是总功率。功耗 <73W。MAC 4K。交换容量 16Gbps，包转发率 11.9Mpps。4 级拨码开关。无风扇。订购描述为 8GE。"),
    "Mini S18G-PWR": ("16个10/100/1000Base-T", "2个100/1000BASE-X SFP", AC2,
                      "340×200×44mm。PoE 总功率 180W，单端口最大 30W 不是总功率。功耗 <212W。MAC 8K。交换容量 36Gbps，包转发率 26.8Mpps。4 级拨码开关。风扇散热。"),
}
CONTROLS = ["Mini S24G-U（新版）", "Mini S9G[S26][S26G]", "Mini S1324-E"]


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def main():
    apply = "--apply" in sys.argv
    for _, _, power, _ in ROWS.values():
        if any(word in power.lower() for word in TRIGGERS):
            raise SystemExit(power)
    db = SessionLocal()
    try:
        devices = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in ROWS]
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before = {d.id: (price_of(ctx, d), d.template_id, d.verify_status, d.is_poe, d.poe_power_w, d.switching_cap_gbps, d.forwarding_mpps, d.rack_units, d.form_factor, d.downlink_ports, d.uplink_ports) for d in devices}
        before_controls = {c.id: (c.power_spec, c.downlink_ports, c.switching_cap_gbps, c.forwarding_mpps, c.poe_power_w, price_of(ctx, c)) for c in controls}
        for device in devices:
            down, up, power, note = ROWS[device.model]
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch="新华三Mini彩页_20261204", source="原厂彩页", manufacturer=MFR,
                    series="Mini", model=device.model, device_category="网络", collection_result="已提取",
                    site="H3C官网", collect_date="2020-01-14", channel_type="原厂彩页",
                    channel_note="只写该型号自己的列。", pdf_filename=PDF_REL, field_count=0,
                    remark="共用上行口不另计。44mm 不写成 U。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            elif not product.pdf_filename:
                product.pdf_filename = PDF_REL
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            for name, value in (("型号规格", note + ENV), ("输入电压", power), ("手册存档", PDF_REL)):
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
                order += 1
            db.flush()
            product.field_count = order
            if device.power_spec in (None, "", PLACEHOLDER):
                device.power_spec = power
            if not device.downlink_ports and not device.uplink_ports:
                device.downlink_ports = down
                device.uplink_ports = up
            if device.model == "Mini S16G-U":
                if device.switching_cap_gbps is None:
                    device.switching_cap_gbps = 32
                if device.forwarding_mpps is None:
                    device.forwarding_mpps = 24
            if not device.evidence_file:
                device.evidence_file = PDF_REL
            summary = device.spec_summary or ""
            if "彩页Mini" not in summary:
                device.spec_summary = (summary.rstrip() + " | 彩页Mini：" + down + "；" + up).strip(" |")
        ctx2 = load_network_context(db)
        bad = []
        for device in devices:
            after = price_of(ctx2, device)
            old_price, old_tpl, old_status, old_poe, old_w, old_sw, old_mpps, old_ru, old_ff, old_down, old_up = before[device.id]
            if after != old_price or after != (680, 680):
                bad.append((device.model, "price", old_price, after))
            if (device.template_id, device.verify_status, device.is_poe, device.poe_power_w, device.rack_units, device.form_factor) != (old_tpl, old_status, old_poe, old_w, old_ru, old_ff):
                bad.append((device.model, "frozen"))
            if old_sw is not None and device.switching_cap_gbps != old_sw:
                bad.append((device.model, "sw"))
            if old_mpps is not None and device.forwarding_mpps != old_mpps:
                bad.append((device.model, "mpps"))
            if old_down and device.downlink_ports != old_down:
                bad.append((device.model, "ports"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print(device.standard_id, device.model, after, "sw", device.switching_cap_gbps, "mpps", device.forwarding_mpps, "w", device.poe_power_w, "ru", device.rack_units)
            print(" ", device.downlink_ports, "|", device.uplink_ports, "|", device.power_spec)
        for control in controls:
            now = (control.power_spec, control.downlink_ports, control.switching_cap_gbps, control.forwarding_mpps, control.poe_power_w, price_of(ctx2, control))
            if now != before_controls[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, price_of(ctx2, control))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_Mini_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            PDF_DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF_SRC, PDF_DEST)
            out.write_text(json.dumps({"pdf": PDF_REL, "models": list(ROWS), "created": [], "left_unchanged": CONTROLS}, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback", len(devices))
    finally:
        db.close()


if __name__ == "__main__":
    main()

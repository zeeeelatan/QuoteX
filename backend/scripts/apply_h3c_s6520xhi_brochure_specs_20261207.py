"""按 S6520X-HI 彩页写入该页点名的六台整机。

交换容量 2.56Tbps/25.6Tbps 跨六列合并，不取单一数值。
包转发率只有单一数字的型号才写入；1080/1620 和 720/1260 留空。
四台插槽款的 2 个扩展插槽是盒式插卡槽，不写入业务槽位。43.6mm 不记为 U。
主机不带电源和风扇。双模块化电源只记能力。
S6520X-30HF-HI、S6520X-54HF-HI 库中没有，按同页同端口规模的已有行新建。
系列行和 EI、SI 型号不写。接口卡、风扇和电源不建成整机。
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
PDF = ROOT / "pilot/H3C S6520X-HI系列万兆交换机彩页.pdf"
PDF_REL = "网络-新华三/H3C-S6520X-HI系列万兆交换机彩页.pdf"
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6500/S6520X-HI/"
SECTION = "产品彩页S6520X-HI"
POWER = "发货不带电源"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
CONTROLS = ("S6520X-HI", "S6520X-30HC-EI", "S6520X-54HC-EI", "S6520X-30QC-EI", "S6520X-54QC-EI", "S6520X-54HF-EI")

# model, create_from or None, mpps or None, price, downlink, uplink, note
JOBS = [
    ("S6520X-54QC-HI", None, None, (63500, 76300), "48个1/2.5/10GE SFP+", "2个40GE QSFP+",
     "48个1/2.5/10GE SFP+，2个40GE QSFP+。扩展插槽2个，盒式插卡槽不写入业务槽位。440×360×43.6mm，43.6mm不记为U。满配重量不大于7.2kg。包转发率1080Mpps/1620Mpps，不取单一数值。风扇为双模块。"),
    ("S6520X-54HC-HI", None, 1620, (63500, 76300), "48个1/2.5/10GE SFP+（1-8口仅10GE）", "2个40/100GE QSFP28",
     "48个SFP+，其中1-8口仅支持10GE，9-48口兼容1GE。2个40/100GE QSFP28，可拆分为4个25GE，不另计端口。扩展插槽2个，不写入业务槽位。440×360×43.6mm不记为U。满配重量不大于7.6kg。包转发率1620Mpps。风扇为双模块。"),
    ("S6520X-30QC-HI", None, None, (21200, 28400), "24个1/2.5/10GE SFP+", "2个40GE QSFP+",
     "24个1/2.5/10GE SFP+，2个40GE QSFP+。扩展插槽2个，不写入业务槽位。440×360×43.6mm不记为U。满配重量不大于7.0kg。包转发率720Mpps/1260Mpps，不取单一数值。风扇为双模块。"),
    ("S6520X-30HC-HI", None, 1260, (21200, 28400), "24个1/2.5/10GE SFP+", "2个40/100GE QSFP28",
     "24个1/2.5/10GE SFP+，2个40/100GE QSFP28。扩展插槽2个，不写入业务槽位。440×360×43.6mm不记为U。满配重量不大于7.4kg。包转发率1260Mpps。风扇为双模块。"),
    ("S6520X-30HF-HI", "S6520X-30HC-HI", 1260, (21200, 28400), "24个1/2.5/10GE SFP+", "6个40/100GE QSFP28",
     "24个1/2.5/10GE SFP+，6个40/100GE QSFP28。扩展插槽为N/A。440×360×43.6mm不记为U。满配重量不大于6kg。包转发率1260Mpps。风扇为三模块。模板沿用S6520X-30HC-HI。"),
    ("S6520X-54HF-HI", "S6520X-54HC-HI", 1620, (63500, 76300), "48个1/2.5/10GE SFP+", "6个40/100GE QSFP28",
     "48个1/2.5/10GE SFP+，6个40/100GE QSFP28。扩展插槽为N/A。440×360×43.6mm不记为U。满配重量不大于6.5kg。包转发率1620Mpps。风扇为三模块。模板沿用S6520X-54HC-HI。"),
]
COMMON = (
    "交换容量写作2.56Tbps/25.6Tbps，六列合并且无图例，不取单一数值。"
    "工作温度-5℃～45℃，湿度5%～95%非凝露。交流额定100V～240V，最大90V～264V；直流额定-48V～-60V，最大-36V～-72V。"
    "主机不带电源和风扇。双模块化电源只记能力。扩展板卡、风扇和电源模块不建成整机。"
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


def main():
    apply = "--apply" in sys.argv
    if any(word in POWER.lower() for word in TRIGGERS):
        raise SystemExit("power trigger")
    db = SessionLocal()
    try:
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before = {c.id: (c.template_id, c.expansion_slots, c.forwarding_mpps, c.verify_status, price_of(ctx, c)) for c in controls}
        touched = []
        for model, sibling_name, mpps, expect, down, up, note in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one_or_none()
            if sibling_name is None:
                if device is None or device.spec_product_id or device.verify_status not in (None, "", "模型初算"):
                    raise SystemExit(f"{model} unexpected")
                if any((device.expansion_slots, device.downlink_ports, device.uplink_ports, device.form_factor, device.power_spec, device.forwarding_mpps, device.switching_cap_gbps, device.rack_units)):
                    raise SystemExit(f"{model} fields filled")
                created = False
            else:
                if device is not None:
                    raise SystemExit(f"{model} already exists")
                sibling = db.query(NetworkDevice).filter(
                    NetworkDevice.manufacturer == MFR, NetworkDevice.model == sibling_name, NetworkDevice.is_archived == False,
                ).one()
                standard_id, seq_no = next_standard_id(db)
                device = NetworkDevice(
                    seq_no=seq_no, standard_id=standard_id, source_sheet=sibling.source_sheet,
                    manufacturer=MFR, series=sibling.series or "S6520", model=model,
                    category_3=sibling.category_3, network_family=sibling.network_family,
                    template_id=sibling.template_id, classify_basis=sibling.classify_basis,
                    is_poe=False,
                )
                db.add(device)
                db.flush()
                created = True
            product = DeviceSpecProduct(
                batch="新华三未映射补录_20261207", source="官网彩页", manufacturer=MFR,
                series=device.series or "S6520", model=model, device_category="网络",
                collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2024-06-27",
                channel_type="官网彩页", channel_note="2个扩展插槽不并入业务槽。斜线包转发率不取单一数值。",
                pdf_filename=PDF_REL, field_count=0,
                remark="主机不带电源和风扇。",
            )
            db.add(product)
            db.flush()
            device.spec_product_id = product.id
            for order, (name, value) in enumerate((
                ("型号规格", note), ("系列共性", COMMON), ("彩页存档", PDF_REL), ("页面地址", URL),
            )):
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
            product.field_count = 4
            device.downlink_ports = down
            device.uplink_ports = up
            device.form_factor = "盒式"
            device.forwarding_mpps = mpps
            device.power_spec = POWER
            device.is_poe = False
            device.evidence_file = PDF_REL
            device.source_url = URL
            device.spec_match_method = "官网彩页/型号精确匹配"
            device.verify_status = "官网已核实"
            device.source_level = "A"
            device.spec_summary = f"{SECTION}：{down}，上行{up}"
            touched.append((device, created, mpps, expect, down, up))
        ctx2 = load_network_context(db)
        bad = []
        for device, created, mpps, expect, down, up in touched:
            after = price_of(ctx2, device)
            if after != expect or device.expansion_slots is not None or device.rack_units is not None or device.switching_cap_gbps is not None:
                bad.append((device.model, "price", after, device.expansion_slots, device.switching_cap_gbps))
            if device.downlink_ports != down or device.uplink_ports != up or device.form_factor != "盒式":
                bad.append((device.model, "ports", device.downlink_ports, device.uplink_ports))
            if device.forwarding_mpps != mpps or device.power_spec != POWER or device.verify_status != "官网已核实":
                bad.append((device.model, "mpps", device.forwarding_mpps, device.power_spec))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print(("NEW" if created else "UPD"), device.standard_id, device.model, device.template_id, after, "mpps", device.forwarding_mpps)
        for control in controls:
            now = (control.template_id, control.expansion_slots, control.forwarding_mpps, control.verify_status, price_of(ctx2, control))
            if now != before[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, control.verify_status, control.forwarding_mpps, price_of(ctx2, control)[0])
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S6520X-HI_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF, dest)
            out.write_text(json.dumps({
                "rows": [
                    {"model": device.model, "standard_id": device.standard_id, "created": created, "price": list(expect), "mpps": mpps}
                    for device, created, mpps, expect, _d, _u in touched
                ],
                "left_unchanged": list(CONTROLS),
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback", len(touched))
    finally:
        db.close()


if __name__ == "__main__":
    main()

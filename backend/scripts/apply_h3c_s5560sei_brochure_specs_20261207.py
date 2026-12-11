"""按 S5560S-EI 彩页写入该页点名的八台整机。

交换容量是两组数字，不写入数值列。包转发率是单一数字，写入。
Combo 口不另加。43.6mm 不记为 U。可插拔双电源和交直流双输入不写入电源配置。
PoE 功率随电源配置有多组数字，不取单一值。只有 PWR 型号标为 PoE。
S5560S-28S-PWR-EI、S5560S-52S-PWR-EI、S5560S-28F-EI、S5560S-52F-EI 库中没有，按同系列汇聚模板新建。
订购表末行印成 S5560S-52-EI，规格表头印成 5560S-52F-EI，型号清单是 S5560S-52F-EI，只建这一台。
系列行 S5560S-EI 和 SI 型号不写。电源模块和光模块不建成整机。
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
PDF = ROOT / "pilot/H3C S5560S-EI系列交换机彩页.pdf"
PDF_REL = "网络-新华三/H3C-S5560S-EI系列交换机彩页.pdf"
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S5500/S5560S-EI/"
SECTION = "产品彩页S5560S-EI"
PRICE = (21200, 28400)
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
CONTROLS = ("S5560S-EI", "S5560S-28S-SI", "S5560S-28F-SI", "S5560S-52S-SI")

# model, create, poe, mpps, down, up, note
JOBS = [
    ("S5560S-28S-EI", False, False, 228, "24个10/100/1000Base-T，其中8个Combo", "4个万兆SFP+",
     "24个10/100/1000Base-T，其中8个Combo SFP，不另加端口。4个万兆SFP+。440×360×43.6mm，43.6mm不记为U。重量不大于8kg。交换容量1.28Tbps/12.8Tbps，不取单一数值。包转发率228Mpps。"),
    ("S5560S-52S-EI", False, False, 264, "48个10/100/1000Base-T", "4个万兆SFP+",
     "48个10/100/1000Base-T，4个万兆SFP+。440×360×43.6mm不记为U。重量不大于8.5kg。交换容量1.28Tbps/12.8Tbps，不取单一数值。包转发率264Mpps。"),
    ("S5560S-28P-EI", False, False, 126, "24个10/100/1000Base-T，其中8个Combo", "4个千兆SFP",
     "24个10/100/1000Base-T，其中8个Combo SFP，不另加端口。4个千兆SFP。440×360×43.6mm不记为U。重量不大于8kg。交换容量826Gbps/8.26Tbps，不取单一数值。包转发率126Mpps。"),
    ("S5560S-52P-EI", False, False, 166, "48个10/100/1000Base-T", "4个千兆SFP",
     "48个10/100/1000Base-T，4个千兆SFP。440×360×43.6mm不记为U。重量不大于8.5kg。交换容量826Gbps/8.26Tbps，不取单一数值。包转发率166Mpps。"),
    ("S5560S-28S-PWR-EI", True, True, 228, "24个10/100/1000Base-T，其中4个Combo", "4个万兆SFP+",
     "24个10/100/1000Base-T，其中4个Combo SFP，不另加端口。4个万兆SFP+。440×460×43.6mm不记为U。重量不大于8.5kg。交换容量826Gbps/8.26Tbps，不取单一数值。包转发率228Mpps。PoE功率随360W到1110W电源有280W到810W多组数字，不取单一值。模板沿用同系列汇聚交换机。"),
    ("S5560S-52S-PWR-EI", True, True, 264, "48个10/100/1000Base-T", "4个万兆SFP+",
     "48个10/100/1000Base-T，4个万兆SFP+。440×460×43.6mm不记为U。重量不大于9.5kg。交换容量826Gbps/8.26Tbps，不取单一数值。包转发率264Mpps。PoE功率随电源有280W到1680W多组数字，不取单一值。模板沿用同系列汇聚交换机。"),
    ("S5560S-28F-EI", True, False, 228, "24个100/1000BASE-X SFP（含8个GE Combo）", "4个万兆SFP+",
     "24个100/1000BASE-X SFP，含8个GE Combo，不另加端口。4个万兆SFP+。440×360×43.6mm不记为U。重量不大于6kg。交换容量1.28Tbps/12.8Tbps，不取单一数值。包转发率228Mpps。"),
    ("S5560S-52F-EI", True, False, 264, "48个100/1000BASE-X SFP（含2个GE Combo）", "4个万兆SFP+",
     "型号清单和封面为S5560S-52F-EI。规格表头印刷成5560S-52F-EI，订购行印刷成S5560S-52-EI，不另建缺字行。48个100/1000BASE-X SFP，含2个GE Combo，不另加端口。4个万兆SFP+。440×360×43.6mm不记为U。重量不大于8.5kg。交换容量1.28Tbps/12.8Tbps，不取单一数值。包转发率264Mpps。"),
]
COMMON = (
    "概述称1U设备，规格表只给43.6mm，不写机架U。交流额定100V～240V、50/60Hz，直流-36V～-72V。"
    "可插拔双电源和交流直流双输入是结构设计，电源模块选购为0-2，电源配置留空。"
    "工作温度-5℃～45℃，湿度5%～95%非凝露。系列可支持PoE，只有PWR型号按PoE记录。"
    "电源模块和光模块不建成整机。系列行S5560S-EI不写。"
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
    db = SessionLocal()
    try:
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        sibling = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "S5560S-28S-EI", NetworkDevice.is_archived == False,
        ).one()
        ctx = load_network_context(db)
        before = {c.id: (c.template_id, c.verify_status, c.forwarding_mpps, c.downlink_ports, price_of(ctx, c)) for c in controls}
        touched = []
        for model, create, poe, mpps, down, up, note in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one_or_none()
            if create:
                if device is not None:
                    raise SystemExit(f"{model} already exists")
                standard_id, seq_no = next_standard_id(db)
                device = NetworkDevice(
                    seq_no=seq_no, standard_id=standard_id, source_sheet=sibling.source_sheet,
                    manufacturer=MFR, series=sibling.series or "S5560", model=model,
                    category_3=sibling.category_3, network_family=sibling.network_family,
                    template_id=sibling.template_id, classify_basis=sibling.classify_basis,
                    is_poe=poe,
                )
                db.add(device)
                db.flush()
            else:
                if device is None or device.spec_product_id or device.verify_status not in (None, "", "模型初算"):
                    raise SystemExit(f"{model} unexpected")
                if device.template_id != "T-SW-AGG-10G":
                    raise SystemExit(f"{model} template")
                if any((device.downlink_ports, device.uplink_ports, device.form_factor, device.power_spec, device.switching_cap_gbps, device.forwarding_mpps, device.rack_units, device.expansion_slots)):
                    raise SystemExit(f"{model} fields filled")
            product = DeviceSpecProduct(
                batch="新华三未映射补录_20261207", source="官网彩页", manufacturer=MFR,
                series=device.series or "S5560", model=model, device_category="网络",
                collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2026-06-26",
                channel_type="官网彩页", channel_note="Combo不另加。两组交换容量不取单一数值。",
                pdf_filename=PDF_REL, field_count=0,
                remark="双电源不写入电源配置。PoE多组功率不取单一值。",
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
            device.is_poe = poe
            device.poe_power_w = None
            device.evidence_file = PDF_REL
            device.source_url = URL
            device.spec_match_method = "官网彩页/型号精确匹配"
            device.verify_status = "官网已核实"
            device.source_level = "A"
            device.spec_summary = f"{SECTION}：{down}，上行{up}"
            touched.append((device, create, poe, mpps, down, up))
        ctx2 = load_network_context(db)
        bad = []
        for device, create, poe, mpps, down, up in touched:
            after = price_of(ctx2, device)
            if after != PRICE or device.template_id != "T-SW-AGG-10G":
                bad.append((device.model, "price", after, device.template_id))
            if device.expansion_slots is not None or device.rack_units is not None or device.switching_cap_gbps is not None or device.power_spec or device.poe_power_w is not None:
                bad.append((device.model, "empty", device.expansion_slots, device.rack_units, device.power_spec, device.poe_power_w))
            if device.downlink_ports != down or device.uplink_ports != up or device.forwarding_mpps != mpps or device.is_poe != poe:
                bad.append((device.model, "ports", device.downlink_ports, device.forwarding_mpps, device.is_poe))
            if device.form_factor != "盒式" or device.verify_status != "官网已核实":
                bad.append((device.model, "status"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print(("NEW" if create else "UPD"), device.standard_id, device.model, after, "mpps", device.forwarding_mpps, "poe", device.is_poe)
        for control in controls:
            now = (control.template_id, control.verify_status, control.forwarding_mpps, control.downlink_ports, price_of(ctx2, control))
            if now != before[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, control.verify_status, price_of(ctx2, control)[0])
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S5560S-EI_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF, dest)
            out.write_text(json.dumps({
                "rows": [
                    {"model": device.model, "standard_id": device.standard_id, "created": create, "mpps": mpps, "poe": poe}
                    for device, create, poe, mpps, _d, _u in touched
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

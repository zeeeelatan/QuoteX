"""按 S7600X-G 彩页新建三台整机。

业务板槽写入 expansion_slots。主控、交换网板、风扇、电源槽不并入。
S7606X-G、S7608X-G 的交换容量是单一数字。S7612X-G 是无图例的两组数字，不写入。
规格表只写交流，订购表另有直流模块且必选 1 个电源，电源配置留空。
6 槽沿用 S7606-X 的中型框模板，8 槽、12 槽沿用同槽位 X 型号的核心框模板。
系列行 S7600 和 S7606-X、S7608-X、S7612-X 不改。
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
PDF = ROOT / "pilot/H3C S7600X-G系列以太网核心交换机彩页.pdf"
PDF_REL = "网络-新华三/H3C-S7600X-G系列以太网核心交换机彩页.pdf"
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S7600/S7600X-G/"
SECTION = "产品彩页S7600X-G"
SERIES = "S7600X-G"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
CONTROLS = ("S7600", "S7606-X", "S7608-X", "S7612-X")

# model, sibling, slots, ru, cap_gbps or None, mpps, price, note
JOBS = [
    ("S7606X-G", "S7606-X", 6, 10, 430000, 172800, (160500, 234900),
     "业务板 6 槽。主控 2、交换网板 4、风扇 2、电源模块 4，后四项不并入业务槽。宽×深×高 440×520×442mm，10U。交换容量 430Tbps。包转发 172800Mpps。模板沿用 S7606-X。"),
    ("S7608X-G", "S7608-X", 8, 12, 645000, 230400, (565300, 905300),
     "业务板 8 槽。主控 2、交换网板 4、风扇 2、电源模块 6，后四项不并入业务槽。440×640×531mm，12U。交换容量 645Tbps。包转发 230400Mpps。模板沿用 S7608-X。"),
    ("S7612X-G", "S7612-X", 12, 18, None, 460800, (735300, 1245300),
     "业务板 12 槽。主控 2、交换网板 4、风扇 2、电源模块 8，后四项不并入业务槽。440×640×796mm，18U。交换容量彩页写作 1290/3870Tbps，无图例，不取单一数值。包转发 460800Mpps。模板沿用 S7612-X。"),
]
COMMON = (
    "正交 CLOS，框式。规格表供电为交流 100V～240V；订购表另有直流 2000W 模块，必选 1 个电源，电源配置留空。"
    "主控 1+1、电源 M+N、网板冗余只记能力。0℃～45℃，湿度 5%～95%。"
    "线卡、主控、网板和电源模块不建成整机。应用硬件插卡行带*，彩页没有图例。"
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
    return (device.template_id, device.expansion_slots, device.rack_units, device.power_spec, device.switching_cap_gbps, device.verify_status)


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before_controls = {c.id: (snapshot(c), price_of(ctx, c)) for c in controls}
        touched = []
        created_names = []
        for model, sibling_name, slots, ru, cap, mpps, expect, note in JOBS:
            sibling = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == sibling_name, NetworkDevice.is_archived == False,
            ).one()
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one_or_none()
            if device is not None:
                raise SystemExit(f"{model} already exists")
            standard_id, seq_no = next_standard_id(db)
            device = NetworkDevice(
                seq_no=seq_no, standard_id=standard_id, source_sheet=sibling.source_sheet,
                manufacturer=MFR, series=SERIES, model=model,
                category_3=sibling.category_3, network_family=sibling.network_family,
                template_id=sibling.template_id, classify_basis=sibling.classify_basis,
                is_poe=False, form_factor="框式", expansion_slots=slots, rack_units=ru,
                forwarding_mpps=mpps, switching_cap_gbps=cap,
                spec_match_method="官网彩页/型号精确匹配", verify_status="官网已核实",
                source_level="A", source_url=URL, evidence_file=PDF_REL,
            )
            db.add(device)
            db.flush()
            created_names.append(model)
            product = DeviceSpecProduct(
                batch="新华三未映射补录_20261207", source="官网彩页", manufacturer=MFR,
                series=SERIES, model=model, device_category="网络",
                collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2026-04-27",
                channel_type="官网彩页", channel_note="只写该型号自己的列。网板、风扇、电源槽不并入业务槽。",
                pdf_filename=PDF_REL, field_count=0,
                remark="S7612X-G 两组交换容量不取单一数值。",
            )
            db.add(product)
            db.flush()
            device.spec_product_id = product.id
            for order, (name, value) in enumerate((
                ("型号规格", note), ("系列共性", COMMON), ("彩页存档", PDF_REL), ("页面地址", URL),
            )):
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
            product.field_count = 4
            device.spec_summary = f"{SECTION}：业务板{slots}槽，{ru}U"
            touched.append((device, sibling.template_id, expect, slots, ru, cap))
        ctx2 = load_network_context(db)
        bad = []
        for device, tpl, expect, slots, ru, cap in touched:
            after = price_of(ctx2, device)
            if after != expect:
                bad.append((device.model, "price", after, expect))
            if device.template_id != tpl or device.expansion_slots != slots or device.rack_units != ru:
                bad.append((device.model, "frozen", device.template_id, device.expansion_slots, device.rack_units))
            if device.switching_cap_gbps != cap or device.power_spec or device.downlink_ports:
                bad.append((device.model, "fields", device.switching_cap_gbps, device.power_spec))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print("NEW", device.standard_id, device.model, device.template_id, after, "slots", slots, "ru", ru, "cap", device.switching_cap_gbps)
        for control in controls:
            if (snapshot(control), price_of(ctx2, control)) != before_controls[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, control.template_id, price_of(ctx2, control)[0], "slots", control.expansion_slots)
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S7600X-G_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF, dest)
            out.write_text(json.dumps({
                "created": [
                    {"model": device.model, "standard_id": device.standard_id, "template": device.template_id, "price": list(expect), "slots": slots}
                    for device, _tpl, expect, slots, _ru, _cap in touched
                ],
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

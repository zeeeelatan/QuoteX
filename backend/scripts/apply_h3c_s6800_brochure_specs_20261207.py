"""按 S6800 官网彩页写入该页点名、库里尚无规格的整机。

交换容量是 4.8Tbps/96Tbps，无图例，不写入数值列。包转发率 2000Mpps 跨列合并，各列相同。
S6800-2C 的 2 个插卡槽是盒式扩展槽，不写入业务槽位。S6800-4C 的 4 个业务槽写入。
43.6、44、44.2、88.1 毫米不记为 U。主机不带电源和风扇。冗余和双模块化电源只记能力。
库内 S68002C 与手册型号 S6800-2C 归一，不另建。H1、H3 订购代码没有自己的列，不抄规格。
系列行 S6800、S6805、S6805-G 不写。接口卡、风扇、电源和授权不建成整机。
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
PDF = ROOT / "pilot/H3C S6800系列数据中心交换机彩页.pdf"
PDF_REL = "网络-新华三/H3C-S6800系列数据中心交换机彩页.pdf"
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6800/"
SECTION = "产品彩页S6800"
POWER = "发货不带电源"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
PRICE = (63500, 76300)
CONTROLS = (
    "S6800", "S6800-2C-H1", "S6800-32Q-H1", "S6800-4C-H1",
    "S6800-54QF-H3", "S6800-54QT-H3", "S6805", "S6805-G",
)

# model, slots or None, downlink or None, uplink or None, note
JOBS = [
    ("S6800-32Q", None, "32个40GE QSFP+", None,
     "32个40GE QSFP+。插卡槽位为“-”。440×660×43.6mm，43.6mm不记为U。满配重量不大于13kg。带外管理口1个。风扇为双可热插拔模块。"),
    ("S6800-54QF", None, "48个10GE SFP+", "6个40GE QSFP+",
     "48个10GE SFP+，6个40GE QSFP+。无插卡槽。440×400×44mm，44mm不记为U。满配重量不大于10kg。带外管理口2个。风扇3块。"),
    ("S6800-54QT", None, "48个10GE Base-T", "6个40GE QSFP+",
     "48个10GE Base-T，6个40GE QSFP+。无插卡槽。440×460×44mm，44mm不记为U。满配重量不大于10kg。带外管理口2个。风扇5块。"),
    ("S6800-54HF", None, "48个10GE SFP+", "6个100GE QSFP28",
     "48个10GE SFP+，6个100GE QSFP28。无插卡槽。440×460×43.6mm，43.6mm不记为U。满配重量不大于10kg。带外管理口2个。风扇为双模块。"),
    ("S6800-54HT", None, "48个10GE Base-T", "6个100GE QSFP28",
     "48个10GE Base-T，6个100GE QSFP28。无插卡槽。440×660×43.6mm，43.6mm不记为U。满配重量不大于13kg。带外管理口2个。风扇为双模块。"),
    ("S68002C", None, "2个40GE QSFP+", None,
     "手册型号 S6800-2C，与库内 S68002C 归一，不另建。固定口2个40GE QSFP+。另有2个业务插槽，属于盒式插卡槽，不写入业务槽位。440×660×44.2mm，44.2mm不记为U。满配重量不大于16kg。带外管理口1个。风扇为双模块。"),
    ("S6800-4C", 4, None, None,
     "4个业务插槽，彩页未列固定业务口。440×660×88.1mm，88.1mm不记为U。满配重量不大于27kg。电源位为四模块，带外管理口1个。风扇为双模块，不并入业务槽。"),
    ("S6805-54HF", None, "48个10GE SFP+", "6个100GE QSFP28",
     "48个10GE SFP+，6个100GE QSFP28。无插卡槽。440×400×44mm，44mm不记为U。满配重量不大于10kg。带外管理口2个。风扇5块。交流输入90V～290V，直流-36V～-72V。"),
    ("S6805-54HT", None, "48个10GE Base-T", "6个100GE QSFP28",
     "48个10GE Base-T，6个100GE QSFP28。无插卡槽。440×460×44mm，44mm不记为U。满配重量不大于10kg。带外管理口2个。风扇5块。交流输入90V～290V，直流-36V～-72V。"),
]
COMMON = (
    "交换容量写作4.8Tbps/96Tbps，跨型号合并且无图例，不取单一数值。包转发率2000Mpps，S6800七列合并、S6805两列合并。"
    "主机订购不带电源和风扇。可插拔冗余电源和双模块化电源只记能力。"
    "S6800交流100V～240V、直流-48V～-60V；工作温度0℃～45℃，湿度5%～95%非凝露。"
    "H1、H3订购代码没有自己的规格列，不抄到这些行。接口卡、风扇、电源和软件授权不建成整机。"
)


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
        before = {c.id: (c.template_id, c.expansion_slots, c.verify_status, c.power_spec, price_of(ctx, c)) for c in controls}
        touched = []
        for model, slots, down, up, note in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one()
            if device.template_id != "T-SW-DC-TOR" or device.spec_product_id or device.verify_status not in (None, "", "模型初算"):
                raise SystemExit(f"{model} unexpected state")
            if any((device.expansion_slots, device.downlink_ports, device.uplink_ports, device.switching_cap_gbps, device.forwarding_mpps, device.power_spec, device.rack_units, device.form_factor)):
                raise SystemExit(f"{model} fields already filled")
            product = DeviceSpecProduct(
                batch="新华三未映射补录_20261207", source="官网彩页", manufacturer=MFR,
                series=device.series or "S6800", model=model, device_category="网络",
                collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2022-06-20",
                channel_type="官网彩页", channel_note="只写该型号自己的列。2个盒式插卡槽不并入业务槽。",
                pdf_filename=PDF_REL, field_count=0,
                remark="交换容量两组数字不取单一数值。主机不带电源。",
            )
            db.add(product)
            db.flush()
            device.spec_product_id = product.id
            for order, (name, value) in enumerate((
                ("型号规格", note), ("系列共性", COMMON), ("彩页存档", PDF_REL), ("页面地址", URL),
            )):
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
            product.field_count = 4
            device.expansion_slots = slots
            device.downlink_ports = down
            device.uplink_ports = up
            device.form_factor = "盒式"
            device.forwarding_mpps = 2000
            device.power_spec = POWER
            device.is_poe = False
            device.evidence_file = PDF_REL
            device.source_url = URL
            device.spec_match_method = "官网彩页/型号精确匹配"
            device.verify_status = "官网已核实"
            device.source_level = "A"
            slot_text = "无插卡槽" if slots is None else f"业务槽{slots}"
            device.spec_summary = f"{SECTION}：{slot_text}，包转发2000Mpps"
            touched.append((device, slots, down, up))
        ctx2 = load_network_context(db)
        bad = []
        for device, slots, down, up in touched:
            after = price_of(ctx2, device)
            if after != PRICE or device.template_id != "T-SW-DC-TOR":
                bad.append((device.model, "price", after))
            if device.expansion_slots != slots or device.rack_units is not None or device.form_factor != "盒式":
                bad.append((device.model, "phys", device.expansion_slots, device.rack_units))
            if device.downlink_ports != down or device.uplink_ports != up or device.switching_cap_gbps is not None:
                bad.append((device.model, "ports", device.downlink_ports, device.switching_cap_gbps))
            if device.forwarding_mpps != 2000 or device.power_spec != POWER or device.verify_status != "官网已核实":
                bad.append((device.model, "status", device.forwarding_mpps, device.power_spec))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print("UPD", device.standard_id, device.model, after, "slots", device.expansion_slots, "down", device.downlink_ports, "up", device.uplink_ports)
        for control in controls:
            now = (control.template_id, control.expansion_slots, control.verify_status, control.power_spec, price_of(ctx2, control))
            if now != before[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, control.verify_status, price_of(ctx2, control)[0])
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S6800_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF, dest)
            out.write_text(json.dumps({
                "updated": [device.model for device, *_ in touched],
                "price": list(PRICE),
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

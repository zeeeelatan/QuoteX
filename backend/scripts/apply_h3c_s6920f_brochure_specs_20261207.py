"""按 S6920-F 彩页写入两台已有整机。

S6920-32H-F 无插卡槽位，风扇槽不计入。S6920-4F 的 4 个业务槽写入 expansion_slots。
两台都在数据中心盒式叶模板上，4 槽不缩放光模块，价格不变。
43.6mm、88.1mm 不记为 U。主机不带电源和风扇。1+1、2+2 和冗余只记能力。
系列行 S6920 不写。接口卡、风扇、电源、光模块和线缆不建成整机。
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
PDF = ROOT / "pilot/H3C S6920-F运营级数据中心智慧以太网交换机彩页.pdf"
PDF_REL = "网络-新华三/H3C-S6920-F运营级数据中心智慧以太网交换机彩页.pdf"
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/Operator/S6920-F/"
SECTION = "产品彩页S6920-F"
POWER = "发货不带电源"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
PRICE = (63500, 76300)

# model, slots or None, downlink, uplink or None, note
JOBS = [
    ("S6920-32H-F", None, "32个100G QSFP28", "2个1G/10G SFP+",
     "32个100G QSFP28，可100G/40G自适应；一分四最多128个25GE/10GE，不另计端口。另有2个1G/10G SFP+。带外管理2个千兆光电口，Console、Mini USB、USB 各1个。插卡槽位为“-”。风扇插槽6，不并入业务槽。宽×深×高440×540×43.6mm，43.6mm不记为U。满配重量不大于15kg。650W交直流1+1是备份能力，订购主机不带电源和风扇。静态功耗单交流280W、双交流290W、单直流270W、双直流275W；典型490/495/475/480W。交换容量6.4Tbps，包转发3200Mpps。"),
    ("S6920-4F", 4, "2个1G SFP", None,
     "业务插槽4个。固定口2个1G SFP，QSFP28口为0。风扇插槽2，不并入业务槽。440×660×88.1mm，88.1mm不记为U。满配重量不大于18kg。650W交直流2+2是备份能力，订购最少选配2个电源，主机不带电源和风扇。静态功耗双交流180W、双直流187W；典型功耗在满配8端口QSFP28接口卡时为双交流372W、双直流378W。交换容量6.4Tbps，包转发3200Mpps。流量监控支持sFlow/NetStream。"),
]
COMMON = (
    "概述写“高达3.2Tbps的转发能力”，规格表交换容量为6.4Tbps，数值列取规格表。包转发率3200Mpps。"
    "工作温度0℃～45℃，湿度10%～90%非凝露。交流90V～264V，直流-40V～-72V。"
    "“1U设备最高端口密度”是系列表述，两台高度都只给了毫米，不写机架U。"
    "可插拔冗余电源和冗余风扇只记能力。接口卡、风扇模块、电源模块、光模块和线缆不建成整机。"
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
        control = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "S6920", NetworkDevice.is_archived == False,
        ).one()
        ctx = load_network_context(db)
        before_control = (
            control.template_id, control.expansion_slots, control.rack_units, control.form_factor,
            control.verify_status, control.power_spec, price_of(ctx, control),
        )
        touched = []
        for model, slots, down, up, note in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one()
            if device.template_id != "T-SW-DC-TOR" or device.spec_product_id or device.expansion_slots is not None:
                raise SystemExit(f"{model} unexpected starting state")
            if device.downlink_ports or device.uplink_ports or device.switching_cap_gbps or device.forwarding_mpps or device.power_spec or device.rack_units or device.form_factor:
                raise SystemExit(f"{model} fields already filled")
            product = DeviceSpecProduct(
                batch="新华三未映射补录_20261207", source="官网彩页", manufacturer=MFR,
                series=device.series or "S6920-F", model=model, device_category="网络",
                collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2017-03-16",
                channel_type="官网彩页", channel_note="只写该型号自己的列。风扇槽不并入业务槽。",
                pdf_filename=PDF_REL, field_count=0,
                remark="主机不带电源和风扇。1+1与2+2不写入电源配置。",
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
            device.switching_cap_gbps = 6400
            device.forwarding_mpps = 3200
            device.power_spec = POWER
            device.is_poe = False
            device.evidence_file = PDF_REL
            device.source_url = URL
            device.spec_match_method = "官网彩页/型号精确匹配"
            device.verify_status = "官网已核实"
            device.source_level = "A"
            slot_text = "无插卡槽" if slots is None else f"业务槽{slots}"
            device.spec_summary = f"{SECTION}：{slot_text}，交换容量6.4Tbps"
            touched.append((device, slots, down, up))
        ctx2 = load_network_context(db)
        bad = []
        for device, slots, down, up in touched:
            after = price_of(ctx2, device)
            if after != PRICE or device.template_id != "T-SW-DC-TOR":
                bad.append((device.model, "price", after, device.template_id))
            if device.expansion_slots != slots or device.rack_units is not None or device.form_factor != "盒式":
                bad.append((device.model, "phys", device.expansion_slots, device.rack_units, device.form_factor))
            if device.downlink_ports != down or device.uplink_ports != up:
                bad.append((device.model, "ports", device.downlink_ports, device.uplink_ports))
            if device.switching_cap_gbps != 6400 or device.forwarding_mpps != 3200:
                bad.append((device.model, "cap", device.switching_cap_gbps, device.forwarding_mpps))
            if device.power_spec != POWER or any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "power", device.power_spec))
            if device.verify_status != "官网已核实":
                bad.append((device.model, "status", device.verify_status))
            print("UPD", device.standard_id, device.model, after, "slots", device.expansion_slots, "down", device.downlink_ports, "up", device.uplink_ports, device.form_factor, device.power_spec)
        after_control = (
            control.template_id, control.expansion_slots, control.rack_units, control.form_factor,
            control.verify_status, control.power_spec, price_of(ctx2, control),
        )
        if after_control != before_control:
            bad.append(("S6920", "control", after_control, before_control))
        print("control", control.standard_id, control.model, control.verify_status, price_of(ctx2, control)[0], "slots", control.expansion_slots)
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S6920-F_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF, dest)
            out.write_text(json.dumps({
                "updated": [device.model for device, *_ in touched],
                "price": list(PRICE),
                "left_unchanged": ["S6920"],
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

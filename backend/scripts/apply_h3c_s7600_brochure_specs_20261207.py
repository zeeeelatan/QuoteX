"""按 S7600 彩页写入七台已有整机的业务槽。

业务槽写入 expansion_slots。交换网槽和主控集成不并入。
三台 S7606 的“6（-V垂直插槽）”是同一合并单元格，槽数都是 6，垂直只说明 S7606-V。
交换容量和包转发率都是无图例的两组数字，不写入数值列。
高度只有毫米，不记为 U。1+1 冗余备份不写入电源配置。
S7602 只有图片标题、没有规格列，不写。系列行和 X 系列不写。
主控、单板和电源不建成整机。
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
PDF = ROOT / "pilot/H3C S7600系列运营级高端路由交换机彩页.pdf"
PDF_REL = "网络-新华三/H3C-S7600系列运营级高端路由交换机彩页.pdf"
URL = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S7600/S7600/"
SECTION = "产品彩页S7600"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
CONTROLS = (
    "S7600", "S7602", "S7604-X", "S7606-X", "S7608-X", "S7608-XV",
    "S7610-X", "S7612-X", "S7600E-X", "S7606X-G", "S7608X-G", "S7612X-G",
)

# model, slots, price, note
JOBS = [
    ("S7602-S", 2, (112500, 138900),
     "业务槽2。槽位总数4，交换网槽2且主控集成，不并入业务槽。宽×高×深436×175×420mm，175mm不记为U。满配重量不大于27kg。交换容量5.12Tbps/12.8Tbps，包转发率960Mpps/2400Mpps，均不取单一数值。"),
    ("S7603-S", 3, (136500, 162900),
     "业务槽3。槽位总数3，交换网槽2且主控集成，不并入业务槽。436×175×420mm，175mm不记为U。满配重量不大于27kg。交换容量19.2Tbps/48Tbps，包转发率2880Mpps/16500Mpps，与S7603共用该单元格，不取单一数值。"),
    ("S7603", 3, (136500, 162900),
     "业务槽3。槽位总数5，交换网槽2且主控集成，不并入业务槽。436×441×420mm，441mm不记为U。满配重量不大于63kg。交换容量19.2Tbps/48Tbps，包转发率2880Mpps/16500Mpps，与S7603-S共用该单元格，不取单一数值。"),
    ("S7606-S", 6, (160500, 234900),
     "业务槽6。槽位总数8，交换网槽2且主控集成，不并入业务槽。与S7606、S7606-V共用“6（-V垂直插槽）”，垂直插槽只说明S7606-V。436×575×420mm，575mm不记为U。满配重量不大于77kg。交换容量19.2Tbps/86.4Tbps，包转发率2880Mpps/26400Mpps，不取单一数值。"),
    ("S7606", 6, (160500, 234900),
     "业务槽6。槽位总数8，交换网槽2且主控集成，不并入业务槽。与S7606-S、S7606-V共用同一业务槽单元格。436×575×420mm，575mm不记为U。满配重量不大于77kg。交换容量19.2Tbps/86.4Tbps，包转发率2880Mpps/26400Mpps，不取单一数值。"),
    ("S7606-V", 6, (160500, 234900),
     "业务槽6，垂直插槽。槽位总数8，交换网槽2且主控集成，不并入业务槽。436×930×420mm，930mm不记为U。满配重量不大于94kg。交换容量19.2Tbps/86.4Tbps，包转发率2880Mpps/26400Mpps，不取单一数值。"),
    ("S7610", 10, (650300, 1075300),
     "业务槽10。槽位总数12，交换网槽2且主控集成，不并入业务槽。436×708×420mm，708mm不记为U。满配重量不大于96kg。交换容量28.8Tbps/153.6Tbps，包转发率4320Mpps/48600Mpps，不取单一数值。"),
]
COMMON = (
    "框式。交流100V～290V（47Hz～63Hz），直流-48V～-60V。彩页写1+1冗余备份，订购必选1个电源、最多2个，电源配置留空。"
    "工作温度0℃～45℃，非工作-40℃～70℃。工作湿度10%～95%，非工作5%～95%，无冷凝。"
    "主控板、业务单板和电源模块不建成整机。S7602没有自己的规格列。"
)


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
        ctx = load_network_context(db)
        before = {
            c.id: (c.template_id, c.expansion_slots, c.rack_units, c.switching_cap_gbps, c.forwarding_mpps, c.power_spec, c.verify_status, price_of(ctx, c))
            for c in controls
        }
        touched = []
        for model, slots, expect, note in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one()
            if device.spec_product_id or device.verify_status not in (None, "", "模型初算"):
                raise SystemExit(f"{model} unexpected status")
            if any((device.expansion_slots, device.rack_units, device.form_factor, device.power_spec, device.switching_cap_gbps, device.forwarding_mpps)):
                raise SystemExit(f"{model} fields filled")
            old_tpl = device.template_id
            old_price = price_of(ctx, device)
            product = DeviceSpecProduct(
                batch="新华三未映射补录_20261207", source="官网彩页", manufacturer=MFR,
                series=device.series or "S7600", model=model, device_category="网络",
                collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2022-06-23",
                channel_type="官网彩页", channel_note="只写业务槽。交换网槽不并入。两组容量不取单一数值。",
                pdf_filename=PDF_REL, field_count=0,
                remark="1+1冗余备份不写入电源配置。",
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
            device.form_factor = "框式"
            device.evidence_file = PDF_REL
            device.source_url = URL
            device.spec_match_method = "官网彩页/型号精确匹配"
            device.verify_status = "官网已核实"
            device.source_level = "A"
            device.spec_summary = f"{SECTION}：业务槽{slots}"
            touched.append((device, old_price, old_tpl, slots, expect))
        ctx2 = load_network_context(db)
        bad = []
        for device, old_price, old_tpl, slots, expect in touched:
            after = price_of(ctx2, device)
            if after != expect or device.template_id != old_tpl or device.expansion_slots != slots:
                bad.append((device.model, "price", old_price, after, expect, device.template_id, device.expansion_slots))
            if device.rack_units is not None or device.switching_cap_gbps is not None or device.forwarding_mpps is not None:
                bad.append((device.model, "numeric"))
            if device.form_factor != "框式" or device.verify_status != "官网已核实" or device.power_spec:
                bad.append((device.model, "status", device.form_factor, device.power_spec))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print("UPD", device.standard_id, device.model, device.template_id, old_price, "->", after, "slots", slots)
        for control in controls:
            now = (control.template_id, control.expansion_slots, control.rack_units, control.switching_cap_gbps, control.forwarding_mpps, control.power_spec, control.verify_status, price_of(ctx2, control))
            if now != before[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, control.verify_status, price_of(ctx2, control)[0], "slots", control.expansion_slots)
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S7600_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF, dest)
            out.write_text(json.dumps({
                "updated": [
                    {"model": device.model, "standard_id": device.standard_id, "before": list(old_price), "after": list(expect), "slots": slots}
                    for device, old_price, _t, slots, expect in touched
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

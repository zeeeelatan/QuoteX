"""按 S12500X-AF 硬件介绍 6W101 第 1 章，把业务槽和高度写进已有整机。

业务板槽写入 expansion_slots。主控、网板、风扇框、电源槽不并入。
S12501X-AF 只有 1 个业务槽，计价引擎不按 1 槽缩放。
发货不带电源。N+N、N+1 和冗余备份只记能力，不写入电源配置。
已有高度、形态、核实状态、来源和证据不覆盖。系列行 S12500X-AF 不写。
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
HTML = ROOT / "pilot/H3C S12500X-AF系列交换机硬件介绍-6W101-01产品介绍.html"
HTML_REL = "网络-新华三/H3C-S12500X-AF-硬件介绍-6W101-01产品介绍.html"
URL = "https://www.h3c.com/cn/d_202209/1691301_30005_0.htm"
SECTION = "硬件介绍6W101"
POWER = "发货不带电源"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")

# model, slots, ru, price, note
JOBS = [
    ("S12516X-AF", 16, 21, (905300, 1585300),
     "业务板 slot 2～17，共 16 槽。主控 slot 0～1。网板 slot 18～23，共 6 槽，不并入业务槽。电源槽 16，风扇框 2。机箱 86.1kg，931×440×857mm，21RU。常温噪声 67.8dBA。发货不带主控、业务板、电源和风扇框。"),
    ("S12512X-AF", 12, 17, (735300, 1245300),
     "业务板 slot 2～13，共 12 槽。主控 slot 0～1。网板 slot 14～19，共 6 槽，不并入业务槽。电源槽 12，风扇框 2。机箱 75.4kg，753×440×857mm，17RU。常温噪声 60.8dbA。发货不带电源。"),
    ("S12508X-AF", 8, 12, (565300, 905300),
     "业务板 slot 2～9，共 8 槽。主控 slot 0～1。网板 slot 10～15，共 6 槽，不并入业务槽。电源槽 8，风扇框 2。机箱 47.0kg，531×440×857mm，12RU。常温噪声 62.1dBA。"),
    ("S12504X-AF", 4, 6, (136500, 186900),
     "业务板 slot 0～3，共 4 槽。主控 slot 4～5。网板 slot 6～11，共 6 槽，不并入业务槽。电源槽 4，风扇框 2。机箱 36.0kg，264×440×857mm，6RU。常温噪声 67.5dBA。"),
    ("S12502X-AF", 2, 3, (112500, 138900),
     "业务板 slot 2～3，共 2 槽。主控 slot 0～1。网板与主机一体，不另计网板槽。电源槽 4，风扇框 2。机箱 23.8kg，133×440×895mm，3RU。常温噪声 62.4dBA。"),
    ("S12501X-AF", 1, 2, (160500, 234900),
     "业务板 slot 0，共 1 槽。主控和网板与主机一体。电源槽 2，风扇框 3，文档要求装齐 3 个风扇框。机箱 16.0kg，88×440×856mm，2RU。1 个业务槽不改变线卡数量。常温噪声 66.0dBA。"),
]
COMMON = "工作温度 0℃～40℃，贮存 -40℃～70℃。湿度 5%～95% 无冷凝。支持 N+N 和 N+1 是电源配置能力，订购必配但发货不带电源，电源配置不写冗余。"


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def snapshot(device):
    return (device.template_id, device.expansion_slots, device.rack_units, device.form_factor, device.verify_status, device.power_spec, device.evidence_file)


def main():
    apply = "--apply" in sys.argv
    if any(word in POWER.lower() for word in TRIGGERS):
        raise SystemExit("power trigger")
    db = SessionLocal()
    try:
        control = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "S12500X-AF", NetworkDevice.is_archived == False,
        ).one()
        ctx = load_network_context(db)
        before_control = (snapshot(control), price_of(ctx, control))
        touched = []
        for model, slots, ru, expect, note in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one()
            if device.rack_units is not None and float(device.rack_units) != float(ru):
                raise SystemExit(f"{model} ru {device.rack_units}")
            old_price = price_of(ctx, device)
            old_tpl = device.template_id
            old_status = device.verify_status
            old_form = device.form_factor
            old_ru = device.rack_units
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch="新华三未映射补录_20261207", source="原厂硬件介绍", manufacturer=MFR,
                    series=device.series or "S12500", model=model, device_category="网络",
                    collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2022-09-26",
                    channel_type="原厂硬件介绍", channel_note="只写该机型自己的槽位和尺寸。",
                    field_count=0, remark="网板、风扇和电源槽不并入业务槽。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            if not product.page_url:
                product.page_url = URL
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            for name, value in (("型号规格", note), ("系列共性", COMMON), ("页面存档", HTML_REL), ("页面地址", URL)):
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
            if device.power_spec in (None, ""):
                device.power_spec = POWER
            if not device.evidence_file:
                device.evidence_file = HTML_REL
            if not device.source_url:
                device.source_url = URL
            if not device.spec_match_method:
                device.spec_match_method = "原厂手册/型号精确匹配"
            if device.verify_status in (None, "", "模型初算"):
                device.verify_status = "原厂手册已映射"
            if not device.source_level:
                device.source_level = "A"
            marker = f"{SECTION}：业务板{slots}槽，{ru}RU"
            summary = device.spec_summary or ""
            if marker not in summary:
                device.spec_summary = (summary.rstrip() + " | " + marker).strip(" |")
            touched.append((device, old_price, old_tpl, old_status, old_form, old_ru, expect, slots, ru))
        ctx2 = load_network_context(db)
        bad = []
        for device, old_price, old_tpl, old_status, old_form, old_ru, expect, slots, ru in touched:
            after = price_of(ctx2, device)
            if after != expect:
                bad.append((device.model, "price", old_price, after, expect))
            if device.template_id != old_tpl or device.verify_status != (old_status if old_status not in (None, "", "模型初算") else "原厂手册已映射"):
                bad.append((device.model, "status", device.template_id, device.verify_status, old_status))
            if device.expansion_slots != slots or float(device.rack_units) != float(ru):
                bad.append((device.model, "slots", device.expansion_slots, device.rack_units))
            if old_form and device.form_factor != old_form:
                bad.append((device.model, "form", old_form, device.form_factor))
            if old_ru is not None and float(device.rack_units) != float(old_ru):
                bad.append((device.model, "ru"))
            if device.power_spec != POWER or any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "power", device.power_spec))
            print("UPD", device.standard_id, device.model, device.template_id, old_price, "->", after, "slots", device.expansion_slots, "ru", device.rack_units, device.form_factor, device.verify_status)
        if (snapshot(control), price_of(ctx2, control)) != before_control:
            bad.append((control.model, "control"))
        print("control", control.standard_id, control.model, control.verify_status, price_of(ctx2, control)[0], "slots", control.expansion_slots)
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S12500X-AF_hw_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/html" / HTML_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HTML, dest)
            prices = {
                device.model: {"before": list(old_price), "after": list(expect), "slots": slots, "ru": ru}
                for device, old_price, _t, _s, _f, _r, expect, slots, ru in touched
            }
            out.write_text(json.dumps({"prices": prices, "left_unchanged": ["S12500X-AF"]}, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback", len(touched))
    finally:
        db.close()


if __name__ == "__main__":
    main()

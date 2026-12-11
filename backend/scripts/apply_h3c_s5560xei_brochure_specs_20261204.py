"""按《S5560X-EI系列交换机》彩页补八个整机。

交换容量是八列合并单元格，斜杠没有图例，不改已有 Gbps / Mpps。
扩展槽是 1 个可选板卡槽，不写入框式业务槽。板卡、光模块、电源和风扇不新建。
PoE 随电源模块有多套功率，不选一个写入 poe_power_w。
可插拔双电源和固化电源都不写入「双」或「冗余」。
高度是 43.6mm，已有 1U 保留。系列行和 LS 产品代码不改。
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

PDF_SRC = ROOT / "pilot/S5560X-EI系列交换机.pdf"
PDF_REL = "网络-新华三/H3C-S5560X-EI系列交换机.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品彩页S5560X-EI"
PLACEHOLDER = "官方规格未列电源冗余方式"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
NON_POE = "100V～240V AC，50/60Hz；-48V～-60V DC"
POE = "360W/720W为100～240V AC；1110W为115～240V AC；560W为-48V～-60V DC"
PRICE = (21200, 28400)
SLOT_ONE = "扩展插槽：1个。可选板卡数量范围 0-1，互斥，不并入固定口。风扇槽和电源槽不计入业务槽。"
SLOT_NONE = "扩展插槽：无。固化电源和风扇，不计入业务槽。"
ORDER_PLUG = "选购表：主机支持双可插拔电源和双可插拔风扇，电源和风扇需要另外配置。不是出厂双电源，不写入电源配置。"
ORDER_FIXED = "选购表：固化电源、风扇，描述为交流输入 100V～240V AC、50/60Hz。系统特性表仍印有直流功耗，电源配置用非 PoE 款型的交直流额定范围。"
POE_NO = "本型号前面板没有 PoE。单端口 30W 是系列表述，不写入本型号。"
POE_30 = (
    "支持 PoE。单端口最高 30W 是端口能力。"
    "满负荷同时印有：单 1110W 交流 926W（含 720W PoE）；双 1110W 交流 928W（含 720W PoE）；"
    "单 560W 直流 486W（PoE 360W）；双 560W 直流 876W（PoE 720W）。多套同时列出，不选一个写入 PoE 功率。"
)
POE_54 = (
    "支持 PoE。单端口最高 30W 是端口能力。"
    "满负荷同时印有：单 1110W 交流 1090W（含 810W PoE）；双 1110W 交流 1742W（含 1440W PoE）；"
    "单 560W 直流 502W（PoE 360W）；双 560W 直流 1003W（PoE 810W）。多套同时列出，不选一个写入 PoE 功率。"
)
CAP = "756Gbps/7.56Tbps。八个型号同一合并单元格，斜杠两侧没有图例，不改已有交换容量。"
ENV = "运行 -5℃～45℃。相对湿度 5%～95%（非凝露）。"
CONSOLE = "1个RJ-45 Console口，1个Micro USB Console口。不能同时工作，Micro USB优先。USB口 1个，管理网口 1个，八列合并。"

MODELS = {
    "S5560X-30C-EI": dict(poe=False, power=NON_POE, down="24个10/100/1000BASE-T，其中8个与SFP Combo", up="4个1/10GE SFP+",
        fields=[("外形尺寸", "440×360×43.6mm。正文写毫米，未按型号标 RU。"), ("重量", "≤6.7kg。"),
                ("前面板", "24个千兆电口，其中 8 个与 SFP Combo，不另加端口。"), ("业务端口", "4个1/10GE SFP+。没有固化 40GE 口。"),
                ("扩展插槽", SLOT_ONE), ("包转发率", "222Mpps/396Mpps。斜杠没有图例，不改已有 222Mpps。"),
                ("功耗（静态）", "单交流 24W，单直流 24W，双交流 29W，双直流 28W。"),
                ("功耗（满负荷）", "单交流 87W，单直流 88W，双交流 91W，双直流 95W。"),
                ("选购", ORDER_PLUG), ("PoE", POE_NO)]),
    "S5560X-54C-EI": dict(poe=False, power=NON_POE, down="48个10/100/1000BASE-T", up="4个1/10GE SFP+",
        fields=[("外形尺寸", "440×360×43.6mm。正文写毫米，未按型号标 RU。"), ("重量", "≤7.0kg。"),
                ("前面板", "48个千兆电口。"), ("业务端口", "4个1/10GE SFP+。没有固化 40GE 口。"),
                ("扩展插槽", SLOT_ONE), ("包转发率", "252Mpps/432Mpps。斜杠没有图例，不改已有 252Mpps。"),
                ("功耗（静态）", "单交流 27W，单直流 24W，双交流 31W，双直流 29W。"),
                ("功耗（满负荷）", "单交流 88W，单直流 89W，双交流 93W，双直流 96W。"),
                ("选购", ORDER_PLUG), ("PoE", POE_NO)]),
    "S5560X-30F-EI": dict(poe=False, power=NON_POE, down="24个100/1000BASE-X SFP，其中8个与电口Combo", up="4个1/10GE SFP+",
        fields=[("外形尺寸", "440×360×43.6mm。正文写毫米，未按型号标 RU。"), ("重量", "≤6.6kg。"),
                ("前面板", "24个 SFP，其中 8 个与电口 Combo，不另加端口。"), ("业务端口", "4个1/10GE SFP+。没有固化 40GE 口。"),
                ("扩展插槽", SLOT_ONE), ("包转发率", "222Mpps/396Mpps。斜杠没有图例，不改已有 222Mpps。"),
                ("功耗（静态）", "单交流 24W，单直流 24W，双交流 29W，双直流 30W。"),
                ("功耗（满负荷）", "单交流 112W，单直流 113W，双交流 116W，双直流 122W。直流双电源一格印为 Dula。"),
                ("选购", ORDER_PLUG), ("PoE", POE_NO)]),
    "S5560X-54F-EI": dict(poe=False, power=NON_POE, down="48个100/1000BASE-X SFP", up="4个1/10GE SFP+",
        fields=[("外形尺寸", "440×360×43.6mm。正文写毫米，未按型号标 RU。"), ("重量", "≤6.7kg。"),
                ("前面板", "48个 SFP。"), ("业务端口", "4个1/10GE SFP+。没有固化 40GE 口。"),
                ("扩展插槽", SLOT_ONE), ("包转发率", "252Mpps/432Mpps。斜杠没有图例，不改已有 252Mpps。"),
                ("功耗（静态）", "单交流 30W，单直流 30W，双交流 36W，双直流 37W。"),
                ("功耗（满负荷）", "单交流 130W，单直流 132W，双交流 134W，双直流 140W。"),
                ("选购", ORDER_PLUG), ("PoE", POE_NO)]),
    "S5560X-30C-PWR-EI": dict(poe=True, power=POE, down="24个10/100/1000BASE-T（PoE）", up="4个1/10GE SFP+",
        fields=[("外形尺寸", "440×460×43.6mm。正文写毫米，未按型号标 RU。"), ("重量", "≤9.2kg。"),
                ("前面板", "24个千兆电口。"), ("业务端口", "4个1/10GE SFP+。没有固化 40GE 口。"),
                ("扩展插槽", SLOT_ONE), ("包转发率", "222Mpps/396Mpps。斜杠没有图例，不改已有 222Mpps。"),
                ("功耗（静态）", "单交流 31W，单直流 43W，双交流 31W，双直流 60W。"),
                ("功耗（满负荷）", "见 PoE。多套电源模块功率都保留。"),
                ("选购", ORDER_PLUG), ("PoE", POE_30)]),
    "S5560X-54C-PWR-EI": dict(poe=True, power=POE, down="48个10/100/1000BASE-T（PoE）", up="4个1/10GE SFP+",
        fields=[("外形尺寸", "440×460×43.6mm。正文写毫米，未按型号标 RU。"), ("重量", "≤9.6kg。"),
                ("前面板", "48个千兆电口。"), ("业务端口", "4个1/10GE SFP+。没有固化 40GE 口。"),
                ("扩展插槽", SLOT_ONE), ("包转发率", "252Mpps/432Mpps。斜杠没有图例，不改已有 252Mpps。"),
                ("功耗（静态）", "单交流 33W，单直流 48W，双交流 40W，双直流 66W。"),
                ("功耗（满负荷）", "见 PoE。多套电源模块功率都保留。"),
                ("选购", ORDER_PLUG), ("PoE", POE_54)]),
    "S5560X-34S-EI": dict(poe=False, power=NON_POE, down="28个10/100/1000BASE-T，其中4个与SFP Combo", up="4个1/10GE SFP+；2个40GE QSFP+",
        fields=[("外形尺寸", "440×260×43.6mm。正文写毫米，未按型号标 RU。"), ("重量", "≤3.6kg。"),
                ("前面板", "28个千兆电口，其中 4 个与 SFP Combo，不另加端口。"), ("业务端口", "4个1/10GE SFP+，2个40GE QSFP+。"),
                ("扩展插槽", SLOT_NONE), ("包转发率", "222Mpps。与库中已有值一致，不改。"),
                ("功耗（静态）", "单交流 19W，单直流 19W。表内没有双电源分列。"),
                ("功耗（满负荷）", "单交流 56W，单直流 57W。"),
                ("选购", ORDER_FIXED), ("PoE", POE_NO)]),
    "S5560X-54S-EI": dict(poe=False, power=NON_POE, down="48个10/100/1000BASE-T", up="4个1/10GE SFP+；2个40GE QSFP+",
        fields=[("外形尺寸", "440×260×43.6mm。正文写毫米，未按型号标 RU。"), ("重量", "≤3.9kg。"),
                ("前面板", "48个千兆电口。"), ("业务端口", "4个1/10GE SFP+，2个40GE QSFP+。"),
                ("扩展插槽", SLOT_NONE), ("包转发率", "252Mpps。与库中已有值一致，不改。"),
                ("功耗（静态）", "单交流 22W，单直流 22W。表内没有双电源分列。"),
                ("功耗（满负荷）", "单交流 66W，单直流 68W。"),
                ("选购", ORDER_FIXED), ("PoE", POE_NO)]),
}
CONTROLS = ["S5560X-EI", "LS-5560X-30C-EI"]
COMMON = [("管理串口", CONSOLE), ("交换容量", CAP), ("环境", ENV), ("防雷", "系列表述：业务端口防雷 10KV。"), ("手册存档", PDF_REL)]


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def frozen(device):
    return (
        device.template_id, device.rack_units, device.expansion_slots, device.switching_cap_gbps,
        device.forwarding_mpps, device.poe_power_w, device.verify_status, device.spec_match_method,
        device.original_price, device.evidence_file, device.is_poe, device.form_factor,
    )


def main():
    apply = "--apply" in sys.argv
    for spec in MODELS.values():
        if any(word in spec["power"].lower() for word in TRIGGERS):
            raise SystemExit(spec["power"])
    db = SessionLocal()
    try:
        devices = []
        for name in MODELS:
            devices.append(db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
            ).one())
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before = {d.id: (price_of(ctx, d), frozen(d), d.power_spec, d.downlink_ports, d.uplink_ports) for d in devices}
        before_controls = {c.model: (frozen(c), price_of(ctx, c), c.power_spec, c.downlink_ports) for c in controls}
        for device in devices:
            spec = MODELS[device.model]
            if device.downlink_ports or device.uplink_ports:
                raise SystemExit(f"{device.model} already has ports")
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                raise SystemExit(f"{device.model} has no spec")
            if not product.pdf_filename:
                product.pdf_filename = PDF_REL
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            for name, value in spec["fields"] + COMMON:
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
                order += 1
            db.flush()
            product.field_count = order
            if device.power_spec in (None, "", PLACEHOLDER):
                device.power_spec = spec["power"]
            device.downlink_ports = spec["down"]
            device.uplink_ports = spec["up"]
            summary = device.spec_summary or ""
            if "彩页S5560X-EI" not in summary:
                device.spec_summary = (summary.rstrip() + " | 彩页S5560X-EI：" + spec["down"] + "；" + spec["up"]).strip(" |")
        ctx2 = load_network_context(db)
        bad = []
        for device in devices:
            spec = MODELS[device.model]
            after = price_of(ctx2, device)
            old_price, old_frozen, old_power, old_down, old_up = before[device.id]
            if after != old_price or after != PRICE:
                bad.append((device.model, "price", old_price, after))
            if frozen(device) != old_frozen:
                bad.append((device.model, "frozen", old_frozen, frozen(device)))
            if device.power_spec != spec["power"] or device.downlink_ports != spec["down"] or device.uplink_ports != spec["up"]:
                bad.append((device.model, "ports"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger", device.power_spec))
            if device.poe_power_w is not None or device.expansion_slots is not None:
                bad.append((device.model, "slot-or-watt"))
            print(device.standard_id, device.model, after, device.verify_status, "rack", device.rack_units)
            print(" ", device.downlink_ports, "|", device.uplink_ports)
        for control in controls:
            now = (frozen(control), price_of(ctx2, control), control.power_spec, control.downlink_ports)
            if now != before_controls[control.model]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, price_of(ctx2, control))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S5560XEI_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        audit = {"pdf": PDF_REL, "models": list(MODELS), "created": [], "price": PRICE, "left_unchanged": CONTROLS,
                 "not_created": ["扩展板卡", "电源模块", "风扇", "光模块", "LS-5560X-30C-EI", "系列行"]}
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

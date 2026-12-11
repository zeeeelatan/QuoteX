"""按《S5130-HI系列交换机宣传彩页》（2023-03-09）补九个整机。

交换容量是九列合并单元格，斜杠没有图例，不改已有 Gbps / Mpps。
扩展槽是 1 个可选板卡槽，不写入框式业务槽。板卡、光模块、电源和风扇不新建。
PoE 随电源模块有多套功率，不选一个写入 poe_power_w。
可插拔双电源和交流直流双输入都不写入电源配置。
高度是 43.6mm，已有 1U 保留。系列行 S5130-HI 不写混合规格。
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

PDF_SRC = ROOT / "pilot/S5130-HI系列交换机宣传彩页.pdf"
PDF_REL = "网络-新华三/H3C-S5130-HI系列交换机宣传彩页.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品彩页S5130-HI"
PLACEHOLDER = "官方规格未列电源冗余方式"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
NON_POE_VOLT = "100V～240V AC，50/60Hz；-36V～-72V DC"
POE_VOLT = "360W/720W为100～240V AC；1110W为115～240V AC"
MM = "440×{d}×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"
CAP = "598Gbps/5.98Tbps。九个型号同一合并单元格，斜杠两侧没有图例，不改已有交换容量。"
ENV = "运行 0℃～45℃。相对湿度 5%～95%（非凝露）。"
SURGE = "系列表述：业务端口防雷 10KV。"
SLOT_NONE = "扩展插槽：无。风扇槽和电源槽不计入业务槽。"
SLOT_ONE = (
    "扩展插槽：1个。可选板卡为 2 端口万兆 SFP+、2 端口万兆电口、2 端口 QSFP+ 堆叠接口板，"
    "数量范围 0-1，互斥，不并入固定口。风扇槽和电源槽不计入业务槽。"
)
ORDER_FIXED = "选购表：S5130-30S-HI 与 S5130-54S-HI 为固化电源、固化风扇。交流直流双输入不写入电源配置。"
ORDER_QS = "选购表：S5130-54QS-HI 支持可插拔双电源，风扇固化。不是出厂双电源，不写入电源配置。"
ORDER_PLUG = "选购表：主机支持双可插拔电源和双可插拔风扇，电源和风扇需要另外配置。不是出厂双电源，不写入电源配置。"
POE_NO = "彩页写明 PoE+ 供电能力属于 PWR 款型。本型号前面板没有 PoE+。单端口 30W 和单机 1440W 是系列表述，不写入本型号。"
POE_30 = (
    "支持 PoE+。单端口最大 30W 是端口能力。"
    "满负荷同时印有：交流 1000W（含 740W PoE 输出）；单 560W 为 420W（PoE 360W）；"
    "双 560W 为 910W（PoE 810W）；双 720W 为 910W（PoE 810W）。"
    "多套同时列出，不选一个写入 PoE 功率。系列正文的单机 1440W 是 48 口满供电表述。"
)
POE_54 = (
    "支持 PoE+。单端口最大 30W 是端口能力。"
    "满负荷同时印有：交流 1800W（含 1440W PoE 输出）；单 560W 为 420W（PoE 360W）；"
    "双 560W 为 910W（PoE 810W）。多套同时列出，不选一个写入 PoE 功率。"
)

MODELS = {
    "S5130-30S-HI": {
        "poe": False, "power": NON_POE_VOLT,
        "down": "24个10/100/1000Base-T", "up": "4个10G/1G SFP+；2个QSFP+堆叠口",
        "fields": [
            ("外形尺寸", MM.format(d="260")), ("重量", "≤5kg。"),
            ("前面板", "24个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口，2个 QSFP+ 堆叠口。"),
            ("扩展插槽", SLOT_NONE), ("包转发率", "216Mpps。与库中已有值一致，不改。"),
            ("功耗（静态）", "交流 35W，直流 35W。固化电源，表内没有单电源/双电源分列。"),
            ("功耗（满负荷）", "交流 52W，直流 50W。"),
            ("选购", ORDER_FIXED), ("PoE", POE_NO),
        ],
    },
    "S5130-54S-HI": {
        "poe": False, "power": NON_POE_VOLT,
        "down": "48个10/100/1000Base-T", "up": "4个10G/1G SFP+；2个QSFP+堆叠口",
        "fields": [
            ("外形尺寸", MM.format(d="260")), ("重量", "≤5kg。"),
            ("前面板", "48个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口，2个 QSFP+ 堆叠口。"),
            ("扩展插槽", SLOT_NONE), ("包转发率", "252Mpps。与库中已有值一致，不改。"),
            ("功耗（静态）", "交流 45W，直流 44W。固化电源，表内没有单电源/双电源分列。"),
            ("功耗（满负荷）", "交流 64W，直流 64W。"),
            ("选购", ORDER_FIXED), ("PoE", POE_NO),
        ],
    },
    "S5130-54QS-HI": {
        "poe": False, "power": NON_POE_VOLT,
        "down": "48个10/100/1000Base-T", "up": "4个10G/1G SFP+；2个QSFP+堆叠口",
        "fields": [
            ("外形尺寸", MM.format(d="360")), ("重量", "≤7.5kg。"),
            ("前面板", "48个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口，2个 QSFP+ 堆叠口。风扇固化。"),
            ("扩展插槽", SLOT_NONE), ("包转发率", "252Mpps。与库中已有值一致，不改。"),
            ("功耗（静态）", "单交流 58W，单直流 62W，双交流 63W，双直流 67W。"),
            ("功耗（满负荷）", "单交流 90W，单直流 92W，双交流 94W，双直流 100W。"),
            ("选购", ORDER_QS), ("PoE", POE_NO),
        ],
    },
    "S5130-30C-HI": {
        "poe": False, "power": NON_POE_VOLT,
        "down": "24个10/100/1000Base-T", "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", MM.format(d="360")), ("重量", "≤7.5kg。"),
            ("前面板", "24个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 QSFP+ 堆叠口。"),
            ("扩展插槽", SLOT_ONE), ("包转发率", "216Mpps。与库中已有值一致，不改。"),
            ("功耗（静态）", "单交流 37W，单直流 37W，双交流 42W，双直流 42W。"),
            ("功耗（满负荷）", "单交流 72W，单直流 74W，双交流 77W，双直流 80W。"),
            ("选购", ORDER_PLUG), ("PoE", POE_NO),
        ],
    },
    "S5130-34C-HI": {
        "poe": False, "power": NON_POE_VOLT,
        "down": "28个10/100/1000Base-T，其中8个Combo", "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", MM.format(d="360")), ("重量", "≤7.5kg。"),
            ("前面板", "28个10/100/1000Base-T自适应以太网端口，其中 8 个是 Combo，不另加端口。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 QSFP+ 堆叠口。"),
            ("扩展插槽", SLOT_ONE), ("包转发率", "222Mpps。与库中已有值一致，不改。"),
            ("功耗（静态）", "单交流 37W，单直流 37W，双交流 42W，双直流 42W。"),
            ("功耗（满负荷）", "单交流 72W，单直流 74W，双交流 77W，双直流 80W。"),
            ("选购", ORDER_PLUG), ("PoE", POE_NO),
        ],
    },
    "S5130-54C-HI": {
        "poe": False, "power": NON_POE_VOLT,
        "down": "48个10/100/1000Base-T", "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", MM.format(d="360")), ("重量", "≤7.5kg。"),
            ("前面板", "48个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 QSFP+ 堆叠口。"),
            ("扩展插槽", SLOT_ONE), ("包转发率", "252Mpps。与库中已有值一致，不改。"),
            ("功耗（静态）", "单交流 45W，单直流 47W，双交流 50W，双直流 54W。"),
            ("功耗（满负荷）", "单交流 83W，单直流 84W，双交流 88W，双直流 93W。"),
            ("选购", ORDER_PLUG), ("PoE", POE_NO),
        ],
    },
    "S5130-30F-HI": {
        "poe": False, "power": NON_POE_VOLT,
        "down": "24个100/1000Base-X SFP，其中后8个与电口Combo", "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", MM.format(d="360")), ("重量", "≤7.5kg。"),
            ("前面板", "24个100/1000Base-X SFP，8个10/100/1000Base-T 与后 8 个 SFP 形成 Combo，不另加端口。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 QSFP+ 堆叠口。"),
            ("扩展插槽", SLOT_ONE), ("包转发率", "216Mpps。与库中已有值一致，不改。"),
            ("功耗（静态）", "单交流 34W，单直流 35W，双交流 39W，双直流 42W。"),
            ("功耗（满负荷）", "单交流 68W，单直流 69W，双交流 73W，双直流 78W。"),
            ("选购", ORDER_PLUG), ("PoE", POE_NO),
        ],
    },
    "S5130-30C-PWR-HI": {
        "poe": True, "power": POE_VOLT,
        "down": "24个10/100/1000Base-T（PoE+）", "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", MM.format(d="460")), ("重量", "≤10kg。"),
            ("前面板", "24个10/100/1000Base-T自适应以太网端口（PoE+）。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 QSFP+ 堆叠口。"),
            ("扩展插槽", SLOT_ONE), ("包转发率", "216Mpps。与库中已有值一致，不改。"),
            ("功耗（静态）", "单交流 44W，单直流 55W，双交流 53W，双直流 73W。"),
            ("功耗（满负荷）", "见 PoE。多套电源模块功率都保留。"),
            ("选购", ORDER_PLUG), ("PoE", POE_30),
        ],
    },
    "S5130-54C-PWR-HI": {
        "poe": True, "power": POE_VOLT,
        "down": "48个10/100/1000Base-T（PoE+）", "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", MM.format(d="460")), ("重量", "≤10.5kg。"),
            ("前面板", "48个10/100/1000Base-T自适应以太网端口（PoE+）。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 QSFP+ 堆叠口。"),
            ("扩展插槽", SLOT_ONE), ("包转发率", "252Mpps。与库中已有值一致，不改。"),
            ("功耗（静态）", "单交流 53W，单直流 60W，双交流 61W，双直流 79W。"),
            ("功耗（满负荷）", "见 PoE。多套电源模块功率都保留。"),
            ("选购", ORDER_PLUG), ("PoE", POE_54),
        ],
    },
}
CONTROLS = ["S5130-HI", "S5130S-HI"]
COMMON = [
    ("交换容量", CAP),
    ("MAC地址", "32k。九个型号同一合并单元格。"),
    ("输入电压", "非 PoE 款型：100V～240V AC，50/60Hz；-36V～-72V DC。PoE 款型：360W 与 720W 为 100V～240V AC，1110W 为 115V～240V AC。"),
    ("环境", ENV),
    ("防雷", SURGE),
    ("手册存档", PDF_REL),
]


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def frozen(device):
    return (
        device.template_id, device.rack_units, device.expansion_slots,
        device.switching_cap_gbps, device.forwarding_mpps, device.poe_power_w,
        device.verify_status, device.spec_match_method, device.original_price, device.evidence_file,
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
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
            ).one()
            devices.append(device)
        controls = [
            db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
            ).one()
            for name in CONTROLS
        ]
        ctx = load_network_context(db)
        before = {d.id: (price_of(ctx, d), frozen(d), d.power_spec, d.is_poe, d.downlink_ports, d.uplink_ports) for d in devices}
        before_controls = {c.model: (frozen(c), price_of(ctx, c), c.power_spec, c.is_poe, c.downlink_ports, c.uplink_ports) for c in controls}
        for device in devices:
            spec = MODELS[device.model]
            if device.downlink_ports or device.uplink_ports:
                raise SystemExit(f"{device.model} already has ports")
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch="新华三S5130HI彩页_20261204", source="原厂彩页", manufacturer=MFR,
                    series="S5130-HI", model=device.model, device_category="网络", collection_result="已提取",
                    site="H3C官网", collect_date="2023-03-09", channel_type="原厂彩页",
                    channel_note="S5130-HI 宣传彩页。只写该型号自己的列。",
                    pdf_filename=PDF_REL, field_count=0, remark="板卡和电源模块不另建整机。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            elif not product.pdf_filename:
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
            if device.is_poe != spec["poe"]:
                device.is_poe = spec["poe"]
            device.downlink_ports = spec["down"]
            device.uplink_ports = spec["up"]
            if not device.form_factor:
                device.form_factor = "盒式"
            summary = device.spec_summary or ""
            if "彩页S5130-HI" not in summary:
                device.spec_summary = (summary.rstrip() + " | 彩页S5130-HI：" + spec["down"] + "；" + spec["up"]).strip(" |")
        ctx2 = load_network_context(db)
        bad = []
        for device in devices:
            spec = MODELS[device.model]
            after = price_of(ctx2, device)
            old_price, old_frozen, old_power, old_poe, old_down, old_up = before[device.id]
            if after != old_price:
                bad.append((device.model, "price", old_price, after))
            if frozen(device) != old_frozen:
                bad.append((device.model, "frozen", old_frozen, frozen(device)))
            if device.power_spec != spec["power"]:
                bad.append((device.model, "power", device.power_spec))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger", device.power_spec))
            if device.is_poe != spec["poe"] or device.downlink_ports != spec["down"] or device.uplink_ports != spec["up"]:
                bad.append((device.model, "ports"))
            if device.poe_power_w is not None or device.expansion_slots is not None:
                bad.append((device.model, "slot-or-watt"))
            print(device.standard_id, device.model, device.template_id, "poe", old_poe, "->", device.is_poe, "price", after, "rack", device.rack_units, device.verify_status)
            print("  down", device.downlink_ports)
            print("  up", device.uplink_ports)
            print("  pwr", device.power_spec)
        for control in controls:
            now = (frozen(control), price_of(ctx2, control), control.power_spec, control.is_poe, control.downlink_ports, control.uplink_ports)
            if now != before_controls[control.model]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, price_of(ctx2, control))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        audit = {
            "pdf": PDF_REL, "models": list(MODELS), "created": [],
            "poe_power_w": None, "expansion_slots": None, "left_unchanged": CONTROLS,
            "not_created": ["扩展板卡", "电源模块", "风扇", "光模块", "防火墙模块", "license", "系列行"],
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S5130HI_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

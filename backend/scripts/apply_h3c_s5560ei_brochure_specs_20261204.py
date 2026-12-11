"""按《S5560-EI系列交换机宣传彩页》（2022-04-08）补九个整机。

交换容量是九列合并单元格，斜杠没有图例，不改已有 Gbps / Mpps。
扩展槽是 1 个可选板卡槽，不写入框式业务槽。板卡、光模块、电源和风扇不新建。
PoE 随电源模块有多套功率，不选一个写入 poe_power_w。
可插拔双电源是选配，电源和风扇需要另外配置，电源字段不写「双」或「冗余」。
高度是 43.6mm，彩页没有按型号标 RU，已有 1U 保留，空着的不补。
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

PDF_SRC = ROOT / "pilot/S5560-EI系列交换机宣传彩页.pdf"
PDF_REL = "网络-新华三/H3C-S5560-EI系列交换机宣传彩页.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品彩页S5560-EI"
PLACEHOLDER = "官方规格未列电源冗余方式"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
NON_POE_VOLT = "100V～240V AC，50/60Hz；-36V～-72V DC"
POE_VOLT = "360W/720W为100～240V AC；1110W为115～240V AC"
PRICE = (21200, 28400)

CONSOLE = "1个RJ-45 Console口，1个Mini USB Console口。不能同时工作，Mini USB优先。"
CAP = "598Gbps/5.98Tbps。九个型号同一合并单元格，斜杠两侧没有图例，不改已有交换容量。"
ENV = "运行 -5℃～45℃。相对湿度 5%～95%（非凝露）。"
SURGE = "系列表述：业务端口防雷 8KV。"
SLOT_NONE = "扩展插槽：无。2个风扇模块槽和2个电源模块槽不计入业务槽。"
SLOT_ONE = (
    "扩展插槽：1个。可选板卡互斥，数量范围 0-1，端口不并入固定口。"
    "12端口万兆光接口板卡标注后续支持。风扇槽和电源槽不计入业务槽。"
)
ORDER_FIXED = "选购表只覆盖 30S 和 54S：交流直流双输入，100V～240V AC、50/60Hz。这是输入方式，不写入电源配置。"
ORDER_PLUG = "选购表：主机支持双可插拔电源和双可插拔风扇，电源和风扇需要另外配置。不是出厂双电源，不写入电源配置。"
POE_NO = "彩页写明仅 PWR 款型支持 PoE。本型号前面板没有 PoE+。单端口 30W 和单机 1440W 是系列表述，不写入本型号。"
POE_30 = (
    "支持 PoE+。单端口最大 30W 是端口能力。"
    "满负荷随电源模块变化：单 360W 为 300W（PoE 180W）；双 360W 为 620W（PoE 450W）；"
    "单 720W 为 630W（PoE 450W）；单 1110W 为 1020W（PoE 810W）；"
    "双 720W 为 1025W（PoE 810W）；双 1110W 彩页印为 1010W（PoE 81W）。"
    "多套同时列出，不选一个写入 PoE 功率。系列正文的单机 1440W 不是本型号的单一供电值。"
)
POE_54 = (
    "支持 PoE+。单端口最大 30W 是端口能力。"
    "满负荷随电源模块变化：单 360W 为 325W（PoE 180W）；双 360W 为 633W（PoE 450W）；"
    "单 720W 为 635W（PoE 450W）；单 1110W 为 1046W（PoE 810W）；"
    "双 720W 为 1550W（PoE 1200W）；双 1110W 为 1985W（PoE 1680W）。"
    "多套同时列出，不选一个写入 PoE 功率。系列正文的单机 1440W 不是本型号的单一供电值。"
)

MODELS = {
    "S5560-30S-EI": {
        "poe": False,
        "power": NON_POE_VOLT,
        "down": "24个10/100/1000Base-T",
        "up": "4个10G/1G SFP+；2个40G QSFP+",
        "fields": [
            ("外形尺寸", "440×260×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"),
            ("重量", "≤5kg。"),
            ("管理网口", "0。"),
            ("前面板", "24个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口，2个40G QSFP+口。"),
            ("扩展插槽", SLOT_NONE),
            ("包转发率", "222Mpps。"),
            ("功耗（静态）", "AC 42W，DC 40W。表内没有单电源/双电源分列。"),
            ("功耗（满负荷）", "AC 66W，DC 68W。"),
            ("选购", ORDER_FIXED),
            ("PoE", POE_NO),
        ],
    },
    "S5560-54S-EI": {
        "poe": False,
        "power": NON_POE_VOLT,
        "down": "48个10/100/1000Base-T",
        "up": "4个10G/1G SFP+；2个40G QSFP+",
        "fields": [
            ("外形尺寸", "440×260×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"),
            ("重量", "≤5kg。"),
            ("管理网口", "0。"),
            ("前面板", "48个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口，2个40G QSFP+口。"),
            ("扩展插槽", SLOT_NONE),
            ("包转发率", "252Mpps。"),
            ("功耗（静态）", "AC 52W，DC 52W。表内没有单电源/双电源分列。"),
            ("功耗（满负荷）", "AC 80W，DC 82W。"),
            ("选购", ORDER_FIXED),
            ("PoE", POE_NO),
        ],
    },
    "S5560-30C-EI": {
        "poe": False,
        "power": NON_POE_VOLT,
        "down": "24个10/100/1000Base-T",
        "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", "440×360×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"),
            ("重量", "≤7.5kg。"),
            ("管理网口", "1。"),
            ("前面板", "24个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 40G 口。"),
            ("扩展插槽", SLOT_ONE),
            ("包转发率", "222Mpps/369Mpps。斜杠两侧没有图例，不改已有包转发率。"),
            ("功耗（静态）", "单交流 55W，单直流 57W，双交流 49W，双直流 51W。"),
            ("功耗（满负荷）", "单交流 107W，单直流 108W，双交流 111W，双直流 115W。直流双电源一格印为 Dula。"),
            ("选购", ORDER_PLUG),
            ("PoE", POE_NO),
        ],
    },
    "S5560-34C-EI": {
        "poe": False,
        "power": NON_POE_VOLT,
        "down": "28个10/100/1000Base-T，其中8个Combo",
        "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", "440×360×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"),
            ("重量", "≤5kg。"),
            ("管理网口", "1。"),
            ("前面板", "28个10/100/1000Base-T自适应以太网端口，其中8个是 Combo，不另加端口。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 40G 口。"),
            ("扩展插槽", SLOT_ONE),
            ("包转发率", "222Mpps/369Mpps。斜杠两侧没有图例，不改已有包转发率。"),
            ("功耗（静态）", "单交流 48W，单直流 53W，双交流 70W，双直流 60W。"),
            ("功耗（满负荷）", "单交流 120W，单直流 123W，双交流 146W，双直流 133W。"),
            ("选购", ORDER_PLUG),
            ("PoE", POE_NO),
        ],
    },
    "S5560-54C-EI": {
        "poe": False,
        "power": NON_POE_VOLT,
        "down": "48个10/100/1000Base-T",
        "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", "440×360×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"),
            ("重量", "≤7.5kg。"),
            ("管理网口", "1。"),
            ("前面板", "48个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 40G 口。"),
            ("扩展插槽", SLOT_ONE),
            ("包转发率", "252Mpps/432Mpps。斜杠两侧没有图例，不改已有包转发率。"),
            ("功耗（静态）", "单交流 70W，单直流 53W，双交流 59W，双直流 59W。"),
            ("功耗（满负荷）", "单交流 123W，单直流 123W，双交流 127W，双直流 130W。"),
            ("选购", ORDER_PLUG),
            ("PoE", POE_NO),
        ],
    },
    "S5560-30F-EI": {
        "poe": False,
        "power": NON_POE_VOLT,
        "down": "24个SFP，8个10/100/1000Base-T Combo",
        "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", "440×360×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"),
            ("重量", "≤5kg。"),
            ("管理网口", "1。"),
            ("前面板", "24个 SFP 端口，8个10/100/1000Base-T Combo。Combo 不另加端口。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 40G 口。"),
            ("扩展插槽", SLOT_ONE),
            ("包转发率", "222Mpps/369Mpps。斜杠两侧没有图例，不改已有包转发率。"),
            ("功耗（静态）", "单交流 48W，单直流 53W，双交流 70W，双直流 60W。"),
            ("功耗（满负荷）", "单交流 120W，单直流 123W，双交流 146W，双直流 133W。"),
            ("选购", ORDER_PLUG),
            ("PoE", POE_NO),
        ],
    },
    "S5560-30C-PWR-EI": {
        "poe": True,
        "power": POE_VOLT,
        "down": "24个10/100/1000Base-T（PoE+）",
        "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", "440×460×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"),
            ("重量", "≤10kg。"),
            ("管理网口", "1。"),
            ("前面板", "24个10/100/1000Base-T自适应以太网端口（PoE+）。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 40G 口。"),
            ("扩展插槽", SLOT_ONE),
            ("包转发率", "222Mpps/369Mpps。斜杠两侧没有图例，不改已有包转发率。"),
            ("功耗（静态）", "最小交流 67W。"),
            ("功耗（满负荷）", "见 PoE。多套电源模块功率都保留。"),
            ("选购", ORDER_PLUG),
            ("PoE", POE_30),
        ],
    },
    "S5560-54C-PWR-EI": {
        "poe": True,
        "power": POE_VOLT,
        "down": "48个10/100/1000Base-T（PoE+）",
        "up": "4个10G/1G SFP+",
        "fields": [
            ("外形尺寸", "440×460×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"),
            ("重量", "≤10kg。"),
            ("管理网口", "1。"),
            ("前面板", "48个10/100/1000Base-T自适应以太网端口（PoE+）。"),
            ("业务端口", "4个万兆 SFP+口。没有固化 40G 口。"),
            ("扩展插槽", SLOT_ONE),
            ("包转发率", "252Mpps/432Mpps。斜杠两侧没有图例，不改已有包转发率。"),
            ("功耗（静态）", "最小交流 75W。"),
            ("功耗（满负荷）", "见 PoE。多套电源模块功率都保留。"),
            ("选购", ORDER_PLUG),
            ("PoE", POE_54),
        ],
    },
    "S5560-54QS-EI": {
        "poe": False,
        "power": NON_POE_VOLT,
        "down": "48个10/100/1000Base-T",
        "up": "4个10G/1G SFP+；2个40G QSFP+",
        "fields": [
            ("外形尺寸", "440×360×43.6mm（宽×深×高）。正文写毫米，未按型号标 RU。"),
            ("重量", "≤7.5kg。"),
            ("管理网口", "2。"),
            ("前面板", "48个10/100/1000Base-T自适应以太网端口。"),
            ("业务端口", "4个万兆 SFP+口，2个40G QSFP+口。"),
            ("扩展插槽", SLOT_NONE),
            ("包转发率", "252Mpps。"),
            ("功耗（静态）", "单交流 88W，单直流 85W，双交流 77W，双直流 75W。"),
            ("功耗（满负荷）", "单交流 112W，单直流 112W，双交流 116W，双直流 120W。"),
            ("选购", ORDER_PLUG),
            ("PoE", POE_NO),
        ],
    },
}

CONTROLS = ["S5560-EI", "LS-5560-30C-EI", "S5560X-30C-EI", "S5560-30C-EI-G"]
COMMON = [
    ("管理串口", CONSOLE),
    ("交换容量", CAP),
    ("输入电压", "非 PoE 款型：交流 100V～240V AC，50/60Hz；直流 -36V～-72V DC。PoE 款型：360W 与 720W 为 100V～240V AC，1110W 为 115V～240V AC。"),
    ("环境", ENV),
    ("防雷", SURGE),
    ("手册存档", PDF_REL),
]


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def frozen(device):
    return (
        device.template_id,
        device.rack_units,
        device.expansion_slots,
        device.switching_cap_gbps,
        device.forwarding_mpps,
        device.poe_power_w,
        device.verify_status,
        device.spec_match_method,
        device.original_price,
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
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one()
            devices.append(device)
        controls = [
            db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one()
            for name in CONTROLS
        ]
        ctx = load_network_context(db)
        before = {d.id: (price_of(ctx, d), frozen(d), d.power_spec, d.is_poe, d.downlink_ports, d.uplink_ports) for d in devices}
        before_controls = {c.model: (frozen(c), price_of(ctx, c), c.power_spec, c.is_poe, c.downlink_ports, c.uplink_ports) for c in controls}
        for device in devices:
            spec = MODELS[device.model]
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                raise SystemExit(f"{device.model} has no spec")
            existing = {
                (f.section, f.field_name)
                for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
            }
            order = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            for name, value in spec["fields"] + COMMON:
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(
                    product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order,
                ))
                order += 1
            db.flush()
            product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            if not product.pdf_filename:
                product.pdf_filename = PDF_REL
            if device.power_spec in (None, "", PLACEHOLDER):
                device.power_spec = spec["power"]
            device.is_poe = spec["poe"]
            device.downlink_ports = spec["down"]
            device.uplink_ports = spec["up"]
            if not device.form_factor:
                device.form_factor = "盒式"
            note = spec["down"] + "；" + spec["up"]
            summary = device.spec_summary or ""
            summary = summary.replace("PoE:官方规格未列PoE", "PoE:彩页仅PWR款支持PoE+")
            if "彩页S5560-EI" not in summary:
                device.spec_summary = (summary.rstrip() + " | 彩页S5560-EI：" + note).strip(" |")
        ctx2 = load_network_context(db)
        bad = []
        for device in devices:
            spec = MODELS[device.model]
            after = price_of(ctx2, device)
            old_price, old_frozen, old_power, old_poe, old_down, old_up = before[device.id]
            if after != PRICE or after != old_price:
                bad.append((device.model, "price", old_price, after))
            if frozen(device) != old_frozen:
                bad.append((device.model, "frozen", old_frozen, frozen(device)))
            if device.power_spec != spec["power"]:
                bad.append((device.model, "power", old_power, device.power_spec))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger", device.power_spec))
            if device.is_poe != spec["poe"] or device.downlink_ports != spec["down"] or device.uplink_ports != spec["up"]:
                bad.append((device.model, "ports", device.downlink_ports, device.uplink_ports, device.is_poe))
            if device.poe_power_w is not None or device.expansion_slots is not None:
                bad.append((device.model, "slot-or-poe-w", device.expansion_slots, device.poe_power_w))
            print(
                device.standard_id, device.model,
                "poe", old_poe, "->", device.is_poe,
                "pwr", old_power, "->", device.power_spec,
                "down", old_down, "->", device.downlink_ports,
                "up", old_up, "->", device.uplink_ports,
                "price", after, "rack", device.rack_units, "status", device.verify_status,
            )
        for control in controls:
            now = (frozen(control), price_of(ctx2, control), control.power_spec, control.is_poe, control.downlink_ports, control.uplink_ports)
            if now != before_controls[control.model]:
                bad.append((control.model, "control", now))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        audit = {
            "pdf": PDF_REL,
            "models": list(MODELS),
            "created": [],
            "price": PRICE,
            "poe_power_w": None,
            "expansion_slots": None,
            "left_unchanged": CONTROLS,
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S5560EI_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

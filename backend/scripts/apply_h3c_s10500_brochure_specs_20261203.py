"""按《H3C S10500系列以太网核心交换机》彩页补录六个机箱型号。

业务板槽位写入 expansion_slots，由计价引擎重算线卡半配/满配。
主控槽和交换网板槽不并入业务槽。电源按订购说明必选 1 个，不把 M+N 写成标配冗余电源。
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

PDF_SRC = ROOT / "pilot/H3C S10500系列以太网核心交换机.pdf"
PDF_REL = "网络-新华三/H3C-S10500系列以太网核心交换机.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品彩页S10500"

COMMON = [
    ("硬件架构", "正交 CLOS 架构。业务板与交换网板正交连接，控制引擎和交换网板硬件相互独立。"),
    ("主控板槽位", "2。六个型号同格。"),
    ("交换网板槽位", "4。六个型号同一合并单元格，不并入业务板槽位。"),
    ("冗余设计", "主控、交换网板、电源、风扇（前后及左右风道）。主控 1+1；交换网板和电源为 M+N 能力。订购表写明交流/直流电源模块必选 1 个、最多 6 个，故不把冗余电源写入标配。"),
    ("供电", "100V～290V AC；50/60Hz；16A。"),
    ("环境", "0℃～45℃；相对湿度 10%～95%（非凝结）。"),
    ("PoE", "系列可支持 802.3af/802.3at，单端口最大 30W。PoE 业务板和 POE 外置电源框均为选配，不写入机箱 PoE 功率。"),
    ("固定端口", "彩页给出的是系列单机最大 576 个线速万兆或 96 个线速 40G，随业务板选配，不是机箱固定端口。"),
    ("无线", "原生融合 AC，也可选配无线 AC 业务板。彩页未给出管理 AP 数量。"),
]

MODELS = {
    "NET-09738": {
        "model": "S10504",
        "slots": 4,
        "rack_units": 8,
        "cap_gbps": 107200,
        "price": (136500, 186900),
        "fields": [
            ("业务板槽位", "4。"),
            ("交换容量", "107.2Tbps。"),
            ("包转发率", "24000 Mpps。"),
            ("外形尺寸", "353mm×440mm×660mm（高×宽×深），8RU。"),
        ],
    },
    "NET-09739": {
        "model": "S10506",
        "slots": 6,
        "rack_units": 8,
        "cap_gbps": 153600,
        "price": (480300, 735300),
        "fields": [
            ("业务板槽位", "6。"),
            ("交换容量", "153.6Tbps。"),
            ("包转发率", "36000 Mpps。"),
            ("外形尺寸", "353mm×440mm×660mm（高×宽×深），8RU。"),
        ],
    },
    "NET-09741": {
        "model": "S10508",
        "slots": 8,
        "rack_units": 14,
        "cap_gbps": 204800,
        "price": (565300, 905300),
        "fields": [
            ("业务板槽位", "8。"),
            ("交换容量", "204.8Tbps。"),
            ("包转发率", "48000 Mpps。"),
            ("外形尺寸", "620mm×440mm×660mm（高×宽×深），14RU。"),
        ],
    },
    "NET-09742": {
        "model": "S10508-V",
        "slots": 8,
        "rack_units": 20,
        "cap_gbps": 204800,
        "price": (565300, 905300),
        "fields": [
            ("业务板槽位", "8（竖式插槽）。"),
            ("交换容量", "204.8Tbps。"),
            ("包转发率", "48000 Mpps。"),
            ("外形尺寸", "886mm×440mm×660mm（高×宽×深），20U。"),
        ],
    },
    "NET-09744": {
        "model": "S10510",
        "slots": 10,
        "rack_units": 14,
        "cap_gbps": 256000,
        "price": (650300, 1075300),
        "fields": [
            ("业务板槽位", "10。"),
            ("交换容量", "256Tbps。"),
            ("包转发率", "72000 Mpps。"),
            ("外形尺寸", "620mm×440mm×660mm（高×宽×深），14RU。"),
        ],
    },
    "NET-09746": {
        "model": "S10512",
        "slots": 12,
        "rack_units": 18,
        "cap_gbps": 307200,
        "price": (735300, 1245300),
        "fields": [
            ("业务板槽位", "12。"),
            ("交换容量", "307.2Tbps。"),
            ("包转发率", "86400 Mpps。"),
            ("外形尺寸", "797mm×440mm×660mm（高×宽×深），18RU。"),
        ],
    },
}


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        devices = {
            d.standard_id: d
            for d in db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.is_archived == False,
                NetworkDevice.standard_id.in_(list(MODELS)),
            ).all()
        }
        missing = [sid for sid in MODELS if sid not in devices or devices[sid].model != MODELS[sid]["model"]]
        if missing:
            raise SystemExit(f"missing or mismatched {missing}")
        ctx = load_network_context(db)
        before = {d.id: price_of(ctx, d) for d in devices.values()}
        for sid, spec in MODELS.items():
            device = devices[sid]
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                raise SystemExit(f"{sid} has no spec to append")
            existing = {
                (f.section, f.field_name)
                for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
            }
            order = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            for name, value in COMMON + spec["fields"] + [("手册存档", PDF_REL)]:
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(
                    product_id=product.id,
                    section=SECTION,
                    field_name=name,
                    field_value=value,
                    sort_order=order,
                ))
                order += 1
            db.flush()
            product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            if device.expansion_slots is None:
                device.expansion_slots = spec["slots"]
            if device.rack_units is None:
                device.rack_units = spec["rack_units"]
            if device.switching_cap_gbps is None:
                device.switching_cap_gbps = spec["cap_gbps"]
            if not device.form_factor:
                device.form_factor = "框式"
            extra = f"业务板{spec['fields'][0][1].rstrip('。')}；{spec['fields'][3][1]}"
            if device.spec_summary and extra not in device.spec_summary:
                device.spec_summary = device.spec_summary.rstrip() + " | " + extra
            elif not device.spec_summary:
                device.spec_summary = extra
        ctx2 = load_network_context(db)
        changed = []
        for sid, spec in MODELS.items():
            device = devices[sid]
            db.flush()
            after = price_of(ctx2, device)
            if after != spec["price"]:
                changed.append((sid, device.model, before[device.id], after, spec["price"]))
        print("price_delta")
        for sid, spec in MODELS.items():
            device = devices[sid]
            print(device.model, before[device.id], "->", price_of(ctx2, device))
        if changed:
            print("unexpected", changed)
            raise SystemExit("price mismatch")
        audit = {
            "pdf": str(PDF_SRC),
            "prices": {
                devices[sid].model: {"before": before[devices[sid].id], "after": spec["price"], "slots": spec["slots"]}
                for sid, spec in MODELS.items()
            },
            "left_unchanged": ["S10500", "S10500X", "S10506X", "S10508X-V", "S10510X", "S10516X"],
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S10500_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

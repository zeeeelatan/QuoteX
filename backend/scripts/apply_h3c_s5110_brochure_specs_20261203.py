"""按《H3C S5110系列交换机产品彩页》补录六个明确型号。

彩页把非 PoE 与 PoE 款合列。只把单一 PoE 总功率写入 poe_power_w。
28P-PWR、52P-PWR 同时给出交流和直流两套功率，两套都保留在规格原文，功率字段留空。
原「官方规格未列电源冗余方式」含「冗余」二字，会误加标配冗余电源；改为彩页上的交流输入。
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

PDF_SRC = ROOT / "pilot/H3C S5110系列交换机产品彩页.pdf"
PDF_REL = "网络-新华三/H3C-S5110系列交换机产品彩页.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品彩页S5110"
PLACEHOLDER_PWR = "官方规格未列电源冗余方式"
VOLTAGE = "100V～240V AC，50/60Hz"

COMMON = [
    ("管理端口", "1 个 Console 口。三个规格列同格。"),
    ("交换容量", "256Gbps。三个规格列同一合并单元格。"),
    ("堆叠", "最大 32 台混合堆叠，系列最大扩展至 1664 个 100/1000M 端口。这是堆叠规模，不写入单机端口或槽位。"),
    ("输入电压", "AC：100V～240V AC，50/60Hz。彩页未写标配双电源。"),
    ("环境", "运行 0℃～45℃，存储 -40℃～70℃。湿度 5%～95%（非凝结）。"),
    ("防雷", "业务端口防雷 6KV。"),
]

MODELS = {
    "NET-10158": {
        "model": "S5110-10P",
        "is_poe": False,
        "poe_power_w": None,
        "price": (9500, 13700),
        "fields": [
            ("固定端口", "8 个 10/100/1000Base-TX 电口，2 个 100/1000Base-X SFP。规格表写 2 个 1000Base-X。电口与光口都在固定端口里，不把光口再记成额外上联。"),
            ("包转发率", "15/42Mpps。彩页未说明斜杠两侧分别对应什么，不改已有单一 Mpps。"),
            ("PoE", "规格表写明 S5110-PWR 款型支持 PoE+。本型号不是 PWR 款。"),
            ("外形尺寸", "266mm×162mm×44mm（长×宽×高）。正文写毫米，未写 U。"),
            ("重量", "满配置 ≤1kg。"),
            ("功耗", "静态 4.5W。满负荷 ≤9W。"),
        ],
    },
    "NET-10163": {
        "model": "S5110-28P",
        "is_poe": False,
        "poe_power_w": None,
        "price": (9500, 13700),
        "fields": [
            ("固定端口", "24 个 10/100/1000Base-TX 电口，4 个 100/1000Base-X SFP。规格表写 4 个 1000Base-X。"),
            ("包转发率", "42/96Mpps。彩页未说明斜杠两侧分别对应什么，不改已有单一 Mpps。"),
            ("PoE", "规格表写明 S5110-PWR 款型支持 PoE+。本型号不是 PWR 款。"),
            ("外形尺寸", "440mm×173mm×44mm（长×宽×高）。正文写毫米，未写 U。"),
            ("重量", "满配置 ≤2.2kg。"),
            ("功耗", "静态 9.5W。满负荷 ≤19W。"),
        ],
    },
    "NET-10168": {
        "model": "S5110-52P",
        "is_poe": False,
        "poe_power_w": None,
        "price": (9500, 13700),
        "fields": [
            ("固定端口", "48 个 10/100/1000Base-TX 电口，4 个 100/1000Base-X SFP。规格表写 4 个 1000Base-X。"),
            ("包转发率", "78/132Mpps。彩页未说明斜杠两侧分别对应什么，不改已有单一 Mpps。"),
            ("PoE", "规格表写明 S5110-PWR 款型支持 PoE+。本型号不是 PWR 款。"),
            ("外形尺寸", "440mm×238mm×44mm（长×宽×高）。正文写毫米，未写 U。"),
            ("重量", "满配置 ≤3.4kg。"),
            ("功耗", "静态 20W。满负荷 ≤32W。"),
        ],
    },
    "NET-10160": {
        "model": "S5110-10P-PWR",
        "is_poe": True,
        "poe_power_w": 190.0,
        "price": (9500, 13700),
        "fields": [
            ("固定端口", "8 个 10/100/1000Base-TX 电口，2 个 100/1000Base-X SFP。规格表写 2 个 1000Base-X。"),
            ("包转发率", "15/42Mpps。与 S5110-10P 同列，彩页未分开两款的转发率。"),
            ("PoE", "支持 PoE+。最大功率 190W，满负荷中的 PoE 供电总功率也是 190W。端口最大 30W。"),
            ("外形尺寸", "330mm×230mm×44mm（长×宽×高）。正文写毫米，未写 U。"),
            ("重量", "满配置 ≤2.5kg。"),
            ("功耗", "静态 13W。满负荷 ≤235W，其中 PoE 供电总功率 190W。"),
        ],
    },
    "NET-10165": {
        "model": "S5110-28P-PWR",
        "is_poe": True,
        "poe_power_w": None,
        "price": (9500, 13700),
        "fields": [
            ("固定端口", "24 个 10/100/1000Base-TX 电口，4 个 100/1000Base-X SFP。规格表写 4 个 1000Base-X。"),
            ("包转发率", "42/96Mpps。与 S5110-28P 同列，彩页未分开两款的转发率。"),
            ("PoE", "支持 PoE+。交流 PoE 总功率 385W，直流 RPS 时 PoE 总功率 740W。两套同时列出，不选一个写入 PoE 功率。端口最大 30W。"),
            ("外形尺寸", "440mm×260mm×44mm（长×宽×高）。正文写毫米，未写 U。"),
            ("重量", "满配置 ≤4kg。"),
            ("功耗", "静态 23W。交流满负荷 474W，其中 PoE 385W。直流满负荷 834W，其中 PoE 740W。"),
        ],
    },
    "NET-10170": {
        "model": "S5110-52P-PWR",
        "is_poe": True,
        "poe_power_w": None,
        "price": (9500, 13700),
        "fields": [
            ("固定端口", "48 个 10/100/1000Base-TX 电口，4 个 100/1000Base-X SFP。规格表写 4 个 1000Base-X。"),
            ("包转发率", "78/132Mpps。与 S5110-52P 同列，彩页未分开两款的转发率。"),
            ("PoE", "支持 PoE+。交流 PoE 总功率 385W，直流 RPS 时 PoE 总功率 740W。两套同时列出，不选一个写入 PoE 功率。端口最大 30W。"),
            ("外形尺寸", "440mm×400mm×44mm（长×宽×高）。正文写毫米，未写 U。"),
            ("重量", "满配置 ≤6kg。"),
            ("功耗", "静态 40W。交流满负荷 492W，其中 PoE 385W。直流满负荷 876W，其中 PoE 740W。"),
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
        missing = [sid for sid, spec in MODELS.items() if sid not in devices or devices[sid].model != spec["model"]]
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
            if device.power_spec in (None, "", PLACEHOLDER_PWR):
                device.power_spec = VOLTAGE
            if spec["is_poe"] is False and device.is_poe:
                device.is_poe = False
            if spec["is_poe"] and not device.is_poe:
                device.is_poe = True
            if device.poe_power_w is None and spec["poe_power_w"] is not None:
                device.poe_power_w = spec["poe_power_w"]
            note = spec["fields"][2][1]
            if device.spec_summary and "彩页S5110" not in device.spec_summary:
                text = device.spec_summary.replace("PoE:官方规格未列PoE", "PoE:彩页仅PWR款支持PoE+")
                device.spec_summary = text.rstrip() + " | 彩页S5110：" + note
            elif not device.spec_summary:
                device.spec_summary = note
        ctx2 = load_network_context(db)
        bad = []
        print("price_delta")
        for sid, spec in MODELS.items():
            device = devices[sid]
            db.flush()
            after = price_of(ctx2, device)
            print(device.model, before[device.id], "->", after, "poe", device.is_poe, device.poe_power_w, "pwr", device.power_spec)
            if after != spec["price"]:
                bad.append((device.model, after, spec["price"]))
        if bad:
            print("unexpected", bad)
            raise SystemExit("price mismatch")
        audit = {
            "pdf": str(PDF_SRC),
            "prices": {devices[sid].model: {"before": before[devices[sid].id], "after": spec["price"]} for sid, spec in MODELS.items()},
            "left_unchanged": ["S5110", "S5110-10P-D", "S5110-10P-PWR-D", "S5110-10P-SI", "S5110-28P-D", "S5110-28P-PWR-D", "S5110-28P-SI", "S5110-52P-D", "S5110-52P-SI", "S5110V2", "LS511028P", "LSS511028PPWR", "LSS511028PSI"],
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S5110_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

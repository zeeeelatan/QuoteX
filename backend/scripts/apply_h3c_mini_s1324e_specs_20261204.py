"""按 Mini S1324-E 产品页补录尚未落库的规格。

已有的 24 个千兆电口、48Gbps、100~240V AC、盒式和 1U 保持不变。
页面高度是 44mm，没有写成 RU，不改已有机架高度。
只新增转发能力 35.7Mpps。不改核实状态，不改模板。
同页没有点名的 S1324、S1324F 等型号不套用。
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

HTML_SRC = Path("/tmp/s1324e.html")
HTML_REL = "网络-新华三/H3C-Mini-S1324-E-产品页.html"
HTML_DEST = ROOT / "data/device_specs/html" / HTML_REL
SOURCE_URL = "https://www.h3c.com/cn/Products_And_Solution/SMB/products/Mini/Switches/S1324-E/"
MFR = "新华三/H3C"
MODEL = "Mini S1324-E"
SECTION = "产品页S1324-E"
CONTROLS = ("S1324", "S1324F", "S1324G-PWR", "SMB-S1324")

FIELDS = [
    ("资料", "H3C Mini S1324-E 全千兆云网交换机产品页。"),
    ("固定端口", "24 个 10/100/1000Base-T 电口。页面没有光口。"),
    ("转发", "端口交换容量 48Gbps。转发能力 35.7Mpps。包缓存 4Mb。MAC 地址表 8K。存储转发。"),
    ("外形", "294mm×179mm×44mm（宽×高×深）。页面没有给出 RU，不改已有机架高度。"),
    ("电源", "100~240V AC。专业内置电源。未写冗余。"),
    ("散热", "无风扇，自然散热。"),
    ("工作模式", "标准交换、网络克隆、汇聚上联、端口隔离。"),
    ("环境", "工作 0℃～40℃，存储 -40℃～70℃。湿度 5%～95%（非冷凝）。MTBF >50000H。3C 认证。"),
    ("订购", "主机 Mini S1324-E，描述为 24GE 交流供电国内版，BOM 9801A2BW。订购编码不另建型号。"),
]


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def snapshot(device):
    return (
        device.expansion_slots, device.rack_units, device.form_factor, device.power_spec,
        device.downlink_ports, device.uplink_ports, device.switching_cap_gbps,
        device.is_poe, device.template_id, device.verify_status, device.spec_match_method,
    )


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        device = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR,
            NetworkDevice.model == MODEL,
            NetworkDevice.is_archived == False,
        ).one()
        controls = [
            db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one()
            for name in CONTROLS
        ]
        ctx = load_network_context(db)
        before = price_of(ctx, device)
        frozen = snapshot(device)
        before_controls = {c.model: (snapshot(c), price_of(ctx, c)) for c in controls}
        if device.forwarding_mpps is None:
            device.forwarding_mpps = 35.7
        note = "转发 35.7Mpps。外形 294×179×44mm（宽×高×深）。无风扇。MAC 8K。包缓存 4Mb。"
        if not device.spec_summary:
            device.spec_summary = "产品页S1324-E：" + note
        elif "35.7" not in device.spec_summary:
            device.spec_summary = device.spec_summary.rstrip() + " | 产品页S1324-E：" + note
        product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
        if product is None:
            raise SystemExit("missing spec product")
        existing = {
            (f.section, f.field_name)
            for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
        }
        order = len(existing)
        for name, value in FIELDS + [("页面存档", HTML_REL)]:
            if (SECTION, name) in existing:
                continue
            db.add(DeviceSpecField(
                product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order,
            ))
            order += 1
        db.flush()
        product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
        ctx2 = load_network_context(db)
        after = price_of(ctx2, device)
        if snapshot(device) != frozen:
            raise SystemExit(f"changed frozen fields {snapshot(device)} vs {frozen}")
        if device.forwarding_mpps != 35.7:
            raise SystemExit(device.forwarding_mpps)
        if after != (680, 680) or after != before:
            raise SystemExit(f"price {before} -> {after}")
        for control in controls:
            now = (snapshot(control), price_of(ctx2, control))
            if now != before_controls[control.model]:
                raise SystemExit(f"control {control.model}")
        print(device.standard_id, "mpps", device.forwarding_mpps, "rack", device.rack_units, "price", after, "status", device.verify_status)
        audit = {
            "url": SOURCE_URL,
            "model": MODEL,
            "forwarding_mpps": 35.7,
            "price": after,
            "unchanged": list(CONTROLS),
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_Mini_S1324E_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            if not HTML_SRC.is_file():
                raise SystemExit(f"missing html {HTML_SRC}")
            HTML_DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HTML_SRC, HTML_DEST)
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

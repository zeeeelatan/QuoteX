"""按《H3C S12500R Hardware Reference-6W106》第 1 章补五款机箱。

业务板槽写入 expansion_slots。主控槽、网板槽、风扇槽和电源槽不并入。
手册写明发货不带电源。N+N、N+1 和主控冗余只留在规格说明，不写入电源配置。
S12500R-2XL 只写明风扇随设备提供，电源是否随设备提供没有单独一句，不从 2L 抄。
单板、风扇框、电源、电源线和假面板不建成整机。
不改 S12508CR、S12516CR、S12500R-48C6D、S12500R-48Y8C。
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

PDF_SRC = ROOT / "pilot/H3C S12500R Switch Router Series Hardware Reference-6W106-Hardware Information and Specifications.pdf"
PDF_REL = "网络-新华三/H3C-S12500R-硬件参考-6W106.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "硬件参考6W106"
ENV = "运行 0℃～40℃，湿度 5%～95% 非凝露。存储 -40℃～70℃，湿度 5%～95%。"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
CONTROLS = ("S12508CR", "S12516CR", "S12500R-48C6D", "S12500R-48Y8C")

# slots, rack, power, note. Interface-module slots only.
ROWS = {
    "S12516R": (16, 21, "16个电源槽，发货不带电源",
                "接口板槽 2～17 号共 16 个。主控槽 0 和 1 号共 2 个，网板槽 18～23 号共 6 个，风扇槽 FAN1/FAN2，都不并入业务槽。"
                "931mm（36.65 in）/21RU × 440mm × 857mm（高×宽×深）。机箱重量 86.1kg，含挂耳和假面板；尺寸不含挂耳、走线架、单板和电源。"
                "发货不带主控、接口板、网板、网板假面板、电源和风扇。网板安装 2～6 块。可只装 1 个风扇框短时运行。"),
    "S12508R": (8, 12, "8个电源槽，发货不带电源",
                "接口板槽 2～9 号共 8 个。主控槽 0 和 1 号共 2 个，网板槽 10～15 号共 6 个，风扇槽 FAN1/FAN2，都不并入业务槽。"
                "531mm（20.91 in）/12RU × 440mm × 857mm（高×宽×深）。机箱重量 47.0kg。"
                "发货不带主控、接口板、网板、电源和风扇。网板安装 2～6 块。"),
    "S12504R": (4, 6, "4个电源槽，发货不带电源",
                "接口板槽 0～3 号共 4 个。主控槽 4 和 5 号共 2 个，网板槽 6～11 号共 6 个，风扇槽 FAN1/FAN2，都不并入业务槽。"
                "264mm（10.39 in）/6RU × 440mm × 857mm（高×宽×深）。机箱重量 36.0kg。"
                "发货不带主控、接口板、网板、电源和风扇。网板安装 2～6 块。"),
    "S12500R-2L": (2, 3, "4个电源槽，发货不带电源",
                   "接口板槽 2 和 3 号共 2 个。主控槽 0 和 1 号共 2 个。没有网板区。风扇槽 FAN1/FAN2。主控槽、风扇槽和电源槽不并入业务槽。"
                   "133mm（5.24 in）/3RU × 440mm × 895mm（高×宽×深）。机箱重量 22.6kg。"
                   "发货不带主控、接口板、电源和风扇。可装 1 块或 2 块接口板。"),
    "S12500R-2XL": (2, 6, "4个电源槽",
                    "接口板槽 0 和 1 号共 2 个。主控槽 2 和 3 号共 2 个。没有网板区。风扇槽 FAN1/FAN2。主控槽、风扇槽和电源槽不并入业务槽。"
                    "264mm（10.39 in）/6RU × 440mm × 857mm（高×宽×深）。机箱重量 46.8kg。"
                    "风扇框随设备提供。本页没有单独写明电源是否随设备提供，不从 S12500R-2L 抄「发货不带电源」。"),
}
WANT_LC = {
    "S12516R": (8.0, 16.0),
    "S12508R": (4.0, 8.0),
    "S12504R": (2.0, 4.0),
    "S12500R-2L": (1.0, 2.0),
    "S12500R-2XL": (1.0, 2.0),
}


def price_of(ctx, device):
    res = ctx.compute_device(device)
    pn = "NET-LC-48G" if device.template_id == "T-SW-CHASSIS-M" else "NET-LC-100G"
    lc = next((x for x in res["bom_lines"] if x["pn"] == pn), None)
    if lc is None:
        return res["standard_price"], res["full_price"], None, None
    return res["standard_price"], res["full_price"], lc["qty"], lc["full_qty"]


def snapshot(device):
    return (
        device.template_id, device.expansion_slots, device.rack_units, device.power_spec,
        device.form_factor, device.verify_status, device.downlink_ports, device.uplink_ports,
        device.switching_cap_gbps,
    )


def main():
    apply = "--apply" in sys.argv
    for _, _, power, _ in ROWS.values():
        if any(word in power.lower() for word in TRIGGERS):
            raise SystemExit(power)
    db = SessionLocal()
    try:
        devices = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in ROWS]
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before = {d.id: (price_of(ctx, d), snapshot(d)) for d in devices}
        before_controls = {c.id: (snapshot(c), price_of(ctx, c)) for c in controls}
        for device in devices:
            slots, rack, power, note = ROWS[device.model]
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch="新华三S12500R硬件参考_20261206", source="原厂硬件参考", manufacturer=MFR,
                    series=device.series or "S12500R", model=device.model, device_category="网络",
                    collection_result="已提取", site="H3C官网", collect_date="6W106",
                    channel_type="原厂硬件参考", channel_note="只写该机箱自己的槽位和尺寸。",
                    pdf_filename=PDF_REL, field_count=0,
                    remark="业务槽不含主控槽和网板槽。N+N 不写入电源配置。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            elif not product.pdf_filename:
                product.pdf_filename = PDF_REL
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            for name, value in (("型号规格", note + ENV), ("电源配置说明", power), ("手册存档", PDF_REL)):
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
                order += 1
            db.flush()
            product.field_count = order
            if device.expansion_slots is None:
                device.expansion_slots = slots
            if device.rack_units is None:
                device.rack_units = rack
            if device.power_spec in (None, ""):
                device.power_spec = power
            if not device.form_factor:
                device.form_factor = "框式"
            if not device.evidence_file:
                device.evidence_file = PDF_REL
            if not device.spec_match_method:
                device.spec_match_method = "原厂手册/型号精确匹配"
            if device.verify_status in (None, "", "模型初算"):
                device.verify_status = "原厂手册已映射"
            summary = device.spec_summary or ""
            if "6W106" not in summary:
                device.spec_summary = (summary.rstrip() + " | 硬件参考6W106：" + note).strip(" |")
        ctx2 = load_network_context(db)
        bad = []
        for device in devices:
            after = price_of(ctx2, device)
            old_price, old_snap = before[device.id]
            if device.template_id != old_snap[0]:
                bad.append((device.model, "template"))
            if (after[2], after[3]) != WANT_LC[device.model]:
                bad.append((device.model, "lc", after))
            if device.downlink_ports or device.uplink_ports or device.switching_cap_gbps is not None:
                bad.append((device.model, "ports"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print(device.standard_id, device.model, old_price[:2], "->", after[:2], "lc", after[2:], "slots", device.expansion_slots, "ru", device.rack_units, device.power_spec)
        for control in controls:
            now = (snapshot(control), price_of(ctx2, control))
            if now != before_controls[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, price_of(ctx2, control)[:2])
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S12500R_hw_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            PDF_DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF_SRC, PDF_DEST)
            out.write_text(json.dumps({
                "pdf": PDF_REL,
                "models": list(ROWS),
                "created": [],
                "left_unchanged": list(CONTROLS),
                "prices": {d.model: price_of(ctx2, d)[:2] for d in devices},
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback", len(devices))
    finally:
        db.close()


if __name__ == "__main__":
    main()

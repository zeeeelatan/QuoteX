"""按硬件描述 6W110 补 IE4320 工业交换机。

电源插槽不是业务槽。出厂空槽加假面板，电源字段不写「双」或「冗余」。
PoE 有单直流和双直流两套功率时不写入 poe_power_w。
同一型号的多个产品代码不另建。LS 代码不新建。
43.6mm 不写成 U。已有 1U 保留。系列行 IE4320 不写混合规格。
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

PDF_SRC = ROOT / "pilot/H3C IE4320系列工业交换机 硬件描述-6W110-正文.pdf"
PDF_REL = "网络-新华三/H3C-硬件描述-6W110.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "硬件描述6W110"
PLACEHOLDER = "官方规格未列电源冗余方式"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
ALT = "海拔 -60～5000m，自 0m 最高温度起每升高 100m 降低 0.33℃。"
AC220 = "100V～240V AC，50/60Hz；220V DC"
AC240 = "100V～240V AC，50/60Hz；240V DC"
ACDC24 = "100V～240V AC，50/60Hz；24V～48V DC"
DC24 = "24V～48V DC"
DC53 = "53V～57V DC"
DC110 = "110V DC"
NONE = "无"
RACK = "机架式"
DIN = "导轨式"
GE = "T-SW-ACC-GE"
POE = "T-SW-ACC-POE"
PRICE = {GE: (5400, 9600), POE: (9500, 13700)}

# power 为 None 表示该列没有单一电压。poe_w 为 None 表示不写单一 PoE 总功率。
ROWS = {
    "IE4320S-26S": dict(poe=False, w=None, power=AC240, form=None,
        down="24个10/100/1000BASE-T", up="2个SFP+",
        note="440×360×43.6mm，≤6.5kg。与 50S 同列合并尺寸和重量。后面板 2 个电源槽，出厂槽 1 为空、槽 2 为假面板。静态单模块 18W、双模块 20W。满负荷单模块 30W、双模块 37W。运行 -40℃～75℃。"),
    "IE4320S-50S": dict(poe=False, w=None, power=AC240, form=None,
        down="48个10/100/1000BASE-T", up="2个SFP+",
        note="440×360×43.6mm，≤6.5kg。出厂两个电源槽都没有实配电源，槽 2 为假面板。静态单模块 18W、双模块 20W。满负荷单模块 41W、双模块 43W。运行 -40℃～75℃。"),
    "IE4320-28P": dict(poe=False, w=None, power=AC220, form=RACK, tpl=GE,
        down="24个10/100/1000BASE-T，其中后8个与SFP Combo", up="12个SFP，其中前8个与电口Combo",
        note="440×260×43.6mm，≤4kg。四列合并尺寸和重量。没有 SFP+。静态单交流 14W、双交流 15W。满负荷单交流 28W、双交流 30W。两个固定电源接口，单接口即可工作。运行 -40℃～85℃。IP40。"),
    "IE4320-28S": dict(poe=False, w=None, power=None, form=RACK, tpl=GE,
        down="24个10/100/1000BASE-T，其中后8个与SFP Combo", up="8个SFP Combo；4个SFP+",
        note="440×260×43.6mm，≤4kg。输入电压这一列是空的，不写入电源配置。满负荷单交流 30W、双交流 32W。静态功耗这一列也是空的。运行 -40℃～85℃。IP40。"),
    "IE4320-28S-PS1": dict(poe=False, w=None, power=ACDC24, form=RACK, tpl=GE,
        down="24个10/100/1000BASE-T，其中后8个与SFP Combo", up="8个SFP Combo；4个SFP+",
        note="440×260×43.6mm，≤4kg。后面板 1 个交流接口和 1 个直流接口。静态单交流 13W、单直流 16W、交直流同时 20W。满负荷单交流 28W、单直流 29W、交直流同时 36W。运行 -40℃～85℃。IP40。"),
    "IE4320-28P-S": dict(poe=False, w=None, power=AC220, form=RACK, tpl=GE,
        down="24个10/100/1000BASE-T", up="4个SFP",
        note="440×260×43.6mm，≤4kg。没有 Combo，没有 SFP+。静态单交流 14W、双交流 15W。满负荷单交流 28W、双交流 30W。运行 -40℃～85℃。IP40。"),
    "IE4320-28F": dict(poe=False, w=None, power=AC220, form=RACK, tpl=GE,
        down="8个10/100/1000BASE-T Combo；24个SFP，其中后8个与电口Combo", up="4个SFP+",
        note="440×320×43.6mm，≤5kg。三列合并尺寸、重量和输入电压。静态单交流 16W、双交流 17W。满负荷单交流 44W、双交流 46W。运行 -40℃～85℃。IP40。"),
    "IE4320-52P": dict(poe=False, w=None, power=AC220, form=RACK, tpl=GE,
        down="48个10/100/1000BASE-T", up="4个SFP",
        note="440×320×43.6mm，≤5kg。没有 SFP+。静态单交流 20W、双交流 21W。满负荷单交流 41W、双交流 42W。运行 -40℃～85℃。IP40。"),
    "IE4320-52S": dict(poe=False, w=None, power=AC220, form=RACK, tpl=GE,
        down="48个10/100/1000BASE-T", up="4个SFP+",
        note="440×320×43.6mm，≤5kg。没有 SFP 口。静态单交流 20W、双交流 21W。满负荷单交流 43W、双交流 44W。运行 -40℃～85℃。IP40。"),
    "IE4320-28S-HPWR": dict(poe=True, w=None, power=DC53, form=RACK, tpl=POE,
        down="24个10/100/1000BASE-T，前8个PoE++、后16个PoE+", up="4个SFP+",
        note="440×260×43.6mm，≤4kg。PoE 单直流 160W、双直流 360W，两套都保留。1～8 口最大 60W，9～24 口最大 30W。静态单直流 17W、双直流 19W。满负荷单直流 198W、双直流 415W。运行 -40℃～85℃。IP40。"),
    "IE4320-6P-AC": dict(poe=False, w=None, power="100V～240V AC，50/60Hz", form=DIN, tpl=GE,
        down="4个10/100/1000BASE-T", up="2个SFP",
        note="44×130×150mm，≤1kg。没有 SFP+。最大交流 85V～264V，45～65Hz。静态 7W，满负荷 10W。运行 -40℃～85℃。IP41。"),
    "IE4320-6P": dict(poe=False, w=None, power=DC24, form=DIN, tpl=GE,
        down="4个10/100/1000BASE-T", up="2个SFP",
        note="44×130×150mm，≤1kg。没有 SFP+。静态 8W，满负荷 11W。运行 -40℃～85℃。IP41。"),
    "IE4320-12P": dict(poe=False, w=None, power=DC24, form=DIN, tpl=GE,
        down="8个10/100/1000BASE-T", up="4个SFP",
        note="44×130×150mm，≤1kg。没有 SFP+。静态 8W，满负荷 17W。运行 -40℃～85℃。IP41。"),
    "IE4320-20P": dict(poe=False, w=None, power=DC24, form=DIN, tpl=GE,
        down="16个10/100/1000BASE-T", up="4个SFP",
        note="84×130×150mm，≤1.6kg。没有 SFP+。静态 9W，满负荷 19W。运行 -40℃～85℃。IP41。"),
    "IE4320-12P-UPWR": dict(poe=True, w=None, power=DC53, form=DIN, tpl=POE,
        down="8个10/100/1000BASE-T（PoE）", up="4个SFP",
        note="44×130×150mm，≤1kg。1～8 口最大 60W。PoE 单直流 160W、双直流 360W，两套都保留。静态单直流 13W、双直流 15W。满负荷单直流 205W、双直流 420W。运行 -40℃～85℃。IP41。"),
    "IE4320-10S": dict(poe=False, w=None, power=DC24, form=DIN, tpl=GE,
        down="8个10/100/1000BASE-T", up="2个SFP+",
        note="44×130×150mm，≤1kg。静态单直流 10W、双直流 11W。满负荷单直流 15W、双直流 16W。运行 -40℃～75℃。IP41。"),
    "IE4320-10S-UPWR": dict(poe=True, w=None, power=DC53, form=DIN, tpl=POE,
        down="8个10/100/1000BASE-T（PoE）", up="2个SFP+",
        note="44×130×150mm，≤1kg。1～8 口最大 60W。PoE 单直流 160W、双直流 360W，两套都保留。静态单直流 11W、双直流 12W。满负荷单直流 200W、双直流 400W。运行 -40℃～75℃。IP41。"),
    "IE4320-12P-PWR-M": dict(poe=True, w=125.0, power=None, form=RACK, tpl=POE,
        down="12个10/100/1000BASE-T，其中前8个PoE", up=NONE,
        note="三个产品代码不另建。尺寸都是 440×200×43.6mm，≤4.5kg。PoE 总功率都是 125W，1～8 口最大 30W。LS-IE4320-12P-PWR-M 为 110V DC、66V～160V，静态 12W，满负荷 165W，-40℃～85℃。X-LV 为 24V DC、18V～48V，-40℃～70℃。X-HV 为 110V DC、66V～160V，-40℃～70℃。电压不一致，不写入单一电源配置。IP54。"),
    "IE4320-12P-PWR-M-NAT": dict(poe=True, w=125.0, power=DC110, form=RACK, tpl=POE,
        down="12个10/100/1000BASE-T，其中前8个PoE", up=NONE,
        note="与产品代码 LS-IE4320-12P-PWR-M 同一列。440×200×43.6mm，≤4.5kg。额定 110V DC，最大 66V～160V。PoE 总功率 125W。静态 12W，满负荷 165W。运行 -40℃～85℃。IP54。"),
    "IE4320-12P-M": dict(poe=False, w=None, power=DC110, form=RACK, tpl=GE,
        down="12个10/100/1000BASE-T", up=NONE,
        note="440×200×43.6mm，≤4.5kg。额定 110V DC，最大 40V～160V。静态 12W，满负荷 30W。运行 -40℃～70℃。IP54。"),
}
CONTROLS = ["IE4320", "IE4300-12P-AC"]


def price_of(ctx, device):
    return (ctx.compute_device(device)["standard_price"], ctx.compute_device(device)["full_price"])


def frozen(device):
    return (
        device.template_id, device.rack_units, device.expansion_slots,
        device.switching_cap_gbps, device.forwarding_mpps, device.verify_status,
        device.spec_match_method, device.original_price, device.evidence_file,
    )


def alloc_ids(db):
    used, max_seq = set(), 0
    for sid, seq in db.query(NetworkDevice.standard_id, NetworkDevice.seq_no).all():
        if seq:
            max_seq = max(max_seq, int(seq))
        tail = (sid or "").split("-")[-1]
        if tail.isdigit():
            used.add(int(tail))
    return max(used or {0}) + 1, max_seq + 1, used


def ensure_product(db, device):
    product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
    if product is None:
        product = DeviceSpecProduct(
            batch="新华三IE4320硬件描述6W110_20261204", source="原厂硬件描述", manufacturer=MFR,
            series=device.series or "", model=device.model, device_category="网络", collection_result="已提取",
            site="H3C官网", collect_date="2026-12-04", channel_type="原厂硬件描述",
            channel_note="6W110 硬件描述。产品代码不同的同一型号不另建。",
            pdf_filename=PDF_REL, field_count=0, remark="只写该型号自己的列。",
        )
        db.add(product)
        db.flush()
        device.spec_product_id = product.id
    elif not product.pdf_filename:
        product.pdf_filename = PDF_REL
    return product


def add_fields(db, product, text):
    existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
    if (SECTION, "型号规格") in existing:
        return
    order = len(existing)
    for name, value in (("型号规格", text + ALT), ("手册存档", PDF_REL)):
        db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
        order += 1
    db.flush()
    product.field_count = order


def main():
    apply = "--apply" in sys.argv
    for spec in ROWS.values():
        if spec["power"] and any(word in spec["power"].lower() for word in TRIGGERS):
            raise SystemExit(spec["power"])
    db = SessionLocal()
    try:
        controls = [
            db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
            ).one()
            for name in CONTROLS
        ]
        ctx = load_network_context(db)
        before_controls = {c.model: (frozen(c), price_of(ctx, c), c.power_spec, c.downlink_ports, c.uplink_ports, c.poe_power_w, c.is_poe) for c in controls}
        updated, created = [], []
        number, seq_no, used = alloc_ids(db)
        for name, spec in ROWS.items():
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
            ).one_or_none()
            if device is None:
                while number in used:
                    number += 1
                device = NetworkDevice(
                    seq_no=seq_no, standard_id=f"NET-{number:05d}", source_sheet="A_以太网交换机",
                    manufacturer=MFR, series="IE4320", model=name, category_3="以太网交换机",
                    network_family="以太网交换机", template_id=spec["tpl"],
                    classify_basis="PoE+盒式接入交换机" if spec["tpl"] == POE else "千兆盒式网管接入交换机",
                    is_poe=spec["poe"], poe_power_w=spec["w"], form_factor=spec["form"],
                    downlink_ports=spec["down"], uplink_ports=spec["up"], power_spec=spec["power"],
                    verify_status="原厂手册已映射", spec_match_method="原厂手册/型号精确匹配",
                    spec_summary="硬件描述6W110：" + spec["note"][:160], evidence_file=PDF_REL,
                )
                db.add(device)
                db.flush()
                used.add(number)
                number += 1
                seq_no += 1
                add_fields(db, ensure_product(db, device), spec["note"])
                created.append(device)
                continue
            before = (price_of(ctx, device), frozen(device), device.power_spec, device.is_poe, device.downlink_ports, device.uplink_ports, device.poe_power_w, device.form_factor)
            if device.downlink_ports or device.uplink_ports:
                raise SystemExit(f"{name} already has ports")
            add_fields(db, ensure_product(db, device), spec["note"])
            if spec["power"] and device.power_spec in (None, "", PLACEHOLDER):
                device.power_spec = spec["power"]
            device.downlink_ports = spec["down"]
            device.uplink_ports = spec["up"]
            if spec["w"] is not None and device.poe_power_w is None:
                device.poe_power_w = spec["w"]
            summary = device.spec_summary or ""
            if "硬件描述6W110" not in summary:
                device.spec_summary = (summary.rstrip() + " | 硬件描述6W110：" + spec["note"][:120]).strip(" |")
            device._before = before
            updated.append(device)
        db.flush()
        ctx2 = load_network_context(db)
        bad = []
        print("--- updated ---")
        for device in updated:
            old_price, old_frozen, old_power, old_poe, old_down, old_up, old_w, old_form = device._before
            after = price_of(ctx2, device)
            if after != old_price:
                bad.append((device.model, "price", old_price, after))
            if frozen(device) != old_frozen or device.is_poe != old_poe or device.form_factor != old_form:
                bad.append((device.model, "frozen"))
            if device.expansion_slots is not None:
                bad.append((device.model, "slots"))
            if device.power_spec and any(word in device.power_spec.lower() for word in TRIGGERS):
                bad.append((device.model, "trigger", device.power_spec))
            print(device.standard_id, device.model, after, device.downlink_ports, "|", device.uplink_ports, "|", device.power_spec)
        print("--- created ---")
        for device in created:
            after = price_of(ctx2, device)
            if after != PRICE[device.template_id]:
                bad.append((device.model, "new-price", after))
            if device.expansion_slots is not None or device.rack_units is not None:
                bad.append((device.model, "rack-or-slot"))
            if device.power_spec and any(word in device.power_spec.lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print("NEW", device.standard_id, device.model, device.template_id, device.is_poe, device.poe_power_w, after, device.form_factor)
        for control in controls:
            now = (frozen(control), price_of(ctx2, control), control.power_spec, control.downlink_ports, control.uplink_ports, control.poe_power_w, control.is_poe)
            if now != before_controls[control.model]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, price_of(ctx2, control))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        audit = {
            "pdf": PDF_REL,
            "updated": [d.standard_id + " " + d.model for d in updated],
            "created": [d.standard_id + " " + d.model for d in created],
            "not_created": ["LS产品代码", "PSR75-12A", "DG-240-55XX", "系列行IE4320"],
            "left_unchanged": CONTROLS,
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_IE4320_hw_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            PDF_DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF_SRC, PDF_DEST)
            out.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback", "updated", len(updated), "created", len(created))
    finally:
        db.close()


if __name__ == "__main__":
    main()

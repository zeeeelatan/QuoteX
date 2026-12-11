"""按安装指导 6W109《安装指南》补挂耳，并新建指南里有、库里没有的整机。

温湿度写明见硬件描述，这里不改已有功耗、端口和槽位。
产品代码（LS- 开头）不另建型号。挂耳不改变价格。
"""
from __future__ import annotations

import json
import re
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

PDF_SRC = ROOT / "pilot/H3C S5560S-SI&S5500V3-SI&S5130S-SI[LI]&S5120V2-SI[LI]&S5110V2-SI&S5000V3-EI&S5000V5-EI&S3100V3-SI安装指导-6W109-安装指南.pdf"
PDF_REL = "网络-新华三/H3C-安装指导-6W109-安装指南.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "安装指导6W109安装"
BATCH = "新华三安装指导补录_20261204"

EAR_A = "挂耳A，标配。"
EAR_B = "挂耳B，标配。"
EAR_C = "挂耳C，选配，产品代码 SOHO-SWITCH-FL-02。"
EAR_D = "挂耳D，选配，产品代码 SOHO-SWITCH-FL-01。"

A = [
    "S5560S-28P-SI", "S5560S-52P-SI", "S5560S-28S-SI", "S5560S-52S-SI",
    "S5130S-28S-SI", "S5130S-28S-SI-MM", "S5130S-28S-SI-SM", "S5130S-52S-SI",
    "S5130S-28S-LI", "S5130S-28S-LI-MM", "S5130S-28S-LI-SM", "S5130S-52S-LI",
    "S5130S-28S-PWR-LI", "S5130S-28S-HPWR-LI", "S5130S-52S-PWR-LI",
    "S5120V2-28P-SI", "S5120V2-52P-SI", "S5120V2-28P-LI", "S5120V2-52P-LI",
    "S5120V2-28P-PWR-LI", "S5120V2-28P-HPWR-LI", "S5120V2-52P-PWR-LI",
    "S5110V2-28P-SI", "S5110V2-52P-SI",
    "S5024PV3-EI", "S5048PV3-EI", "S5024PV3-EI-PWR", "S5024PV3-EI-HPWR", "S5048PV3-EI-PWR",
    "S5024PV5-EI", "S5048PV5-EI", "S5024PV5-EI-PWR", "S5024PV5-EI-HPWR", "S5048PV5-EI-PWR",
    "S5024FV3-EI", "S5500V3-24P-SI",
]
B = [
    "S5500V3-48P-SI", "S3100V3-28TP-SI", "S3100V3-52TP-SI", "S3100V3-28TP-PWR-SI",
    "S5560S-28F-SI", "S5560S-28DP-SI",
    "S5500V3-28S-SI", "S5500V3-28PS-SI", "S5500V3-54S-SI", "S5500V3-54PS-SI", "S5500V3-36F-SI",
    "S5500V3-28S-DP-SI", "S5500V3-54S-DP-SI", "S5500V3-36F-DP-SI", "S5500V3-54F-DP-SI",
    "S5130S-28F-SI",
]
C = [
    "S5120V2-20P-LI", "S5120V2-10P-PWR-LI", "S5120V2-12TP-HPWR-LI",
    "S5008PV5-EI-HPWR", "S5016PV3-EI", "S5016PV5-EI",
    "S3100V3-10TP-PWR-SI", "S3100V3-20TP-PWR-SI",
]
D = ["S5008PV5-EI", "S5120V2-10P-SI", "S5120V2-10P-LI", "S3100V3-10TP-SI", "S3100V3-18TP-SI"]
EARS = {name: EAR_A for name in A}
EARS.update({name: EAR_B for name in B})
EARS.update({name: EAR_C for name in C})
EARS.update({name: EAR_D for name in D})

# 安装指南只区分 PoE / 非 PoE，没有功率。HPWR-LI 沿用同系列已有行的千兆接入模板。
NEW = {
    "S5130S-28S-SI-MM": ("T-SW-ACC-GE", False, "S5130"),
    "S5130S-28S-SI-SM": ("T-SW-ACC-GE", False, "S5130"),
    "S5130S-28S-LI-SM": ("T-SW-ACC-GE", False, "S5130"),
    "S5130S-28S-PWR-LI": ("T-SW-ACC-POE", True, "S5130"),
    "S5130S-52S-PWR-LI": ("T-SW-ACC-POE", True, "S5130"),
    "S5130S-28S-HPWR-LI": ("T-SW-ACC-GE", True, "S5130"),
    "S5120V2-12TP-HPWR-LI": ("T-SW-ACC-GE", True, "S5120"),
    "S5110V2-28P-SI": ("T-SW-ACC-GE", False, "S5110"),
    "S5500V3-28S-SI": ("T-SW-ACC-GE", False, "S5500"),
    "S5500V3-28PS-SI": ("T-SW-ACC-GE", False, "S5500"),
    "S5500V3-54S-SI": ("T-SW-ACC-GE", False, "S5500"),
    "S5500V3-54PS-SI": ("T-SW-ACC-GE", False, "S5500"),
    "S5500V3-36F-SI": ("T-SW-ACC-GE", False, "S5500"),
    "S5500V3-28S-DP-SI": ("T-SW-ACC-GE", False, "S5500"),
    "S5500V3-54S-DP-SI": ("T-SW-ACC-GE", False, "S5500"),
    "S5500V3-36F-DP-SI": ("T-SW-ACC-GE", False, "S5500"),
    "S5500V3-54F-DP-SI": ("T-SW-ACC-GE", False, "S5500"),
    "S5016PV5-EI": ("T-SW-ACC-GE", False, "S5000"),
    "S5048PV5-EI": ("T-SW-ACC-GE", False, "S5000"),
}
BASIS = {"T-SW-ACC-GE": "千兆盒式网管接入交换机", "T-SW-ACC-POE": "PoE+盒式接入交换机"}
PRICE = {"T-SW-ACC-GE": (5400, 9600), "T-SW-ACC-POE": (9500, 13700)}


def norm(value):
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def alloc_ids(db):
    used, max_seq = set(), 0
    for sid, seq in db.query(NetworkDevice.standard_id, NetworkDevice.seq_no).all():
        if seq:
            max_seq = max(max_seq, int(seq))
        tail = (sid or "").split("-")[-1]
        if tail.isdigit():
            used.add(int(tail))
    return max(used or {0}) + 1, max_seq + 1, used


def add_field(db, device, text):
    product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
    if product is None:
        product = DeviceSpecProduct(
            batch=BATCH, source="原厂安装指导", manufacturer=MFR, series=device.series,
            model=device.model, device_category="网络", collection_result="已提取", site="H3C官网",
            collect_date="2021-04-21", channel_type="原厂安装指导",
            channel_note="6W109 安装指南。具体温湿度见硬件描述。",
            pdf_filename=PDF_REL, field_count=0, remark="只补挂耳和室内安装说明。未改端口和电源。",
        )
        db.add(product)
        db.flush()
        device.spec_product_id = product.id
        if not device.evidence_file:
            device.evidence_file = PDF_REL
        if device.verify_status in (None, "", "模型初算"):
            device.verify_status = "原厂手册已映射"
            if not device.spec_match_method:
                device.spec_match_method = "原厂手册/型号精确匹配"
    existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
    if (SECTION, "挂耳") not in existing:
        order = len(existing)
        db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name="挂耳", field_value=text, sort_order=order))
        db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name="安装场所", field_value="安装指南要求室内使用，可进 19 英寸机柜或放在工作台。具体温湿度见硬件描述，本指南未给数值。", sort_order=order + 1))
        db.flush()
    product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()


def main():
    apply = "--apply" in sys.argv
    by_norm = {norm(name): name for name in EARS}
    db = SessionLocal()
    try:
        devices = []
        found = set()
        for device in db.query(NetworkDevice).filter(NetworkDevice.manufacturer == MFR, NetworkDevice.is_archived == False).all():
            key = norm(device.model)
            if key.startswith("LS"):
                continue
            if key in by_norm:
                devices.append(device)
                found.add(key)
        number, seq_no, used = alloc_ids(db)
        created = []
        for name, (template, poe, series) in NEW.items():
            if norm(name) in found:
                continue
            while number in used:
                number += 1
            device = NetworkDevice(
                seq_no=seq_no, standard_id=f"NET-{number:05d}", source_sheet="A_以太网交换机",
                manufacturer=MFR, series=series, model=name, category_3="以太网交换机",
                network_family="以太网交换机", template_id=template, classify_basis=BASIS[template],
                is_poe=poe,
            )
            db.add(device)
            db.flush()
            used.add(number)
            number += 1
            seq_no += 1
            created.append(device)
            devices.append(device)
        ctx = load_network_context(db)
        before = {d.id: price_of(ctx, d) for d in devices}
        frozen = {d.id: (d.expansion_slots, d.rack_units, d.power_spec, d.downlink_ports, d.uplink_ports, d.switching_cap_gbps) for d in devices}
        for device in devices:
            name = by_norm[norm(device.model)]
            add_field(db, device, EARS[name] + " 安装指南 6W109 表2-1。")
        db.flush()
        ctx2 = load_network_context(db)
        bad = []
        for device in devices:
            after = price_of(ctx2, device)
            if frozen[device.id] != (device.expansion_slots, device.rack_units, device.power_spec, device.downlink_ports, device.uplink_ports, device.switching_cap_gbps):
                bad.append((device.model, "columns"))
            if device.model in NEW:
                want = PRICE[NEW[device.model][0]]
                if after != want:
                    bad.append((device.model, after, want))
            elif after != before[device.id]:
                bad.append((device.model, "price", before[device.id], after))
        if bad:
            print(bad[:20], "count", len(bad))
            raise SystemExit("mismatch")
        print("updated", len(devices), "created", len(created))
        for device in created:
            print(" ", device.standard_id, device.model, device.template_id, device.is_poe, price_of(ctx2, device))
        audit = {"pdf": str(PDF_SRC), "created": [d.model for d in created], "updated": len(devices)}
        out = ROOT / "docs/数据纠偏记录" / f"H3C_6W109_install_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

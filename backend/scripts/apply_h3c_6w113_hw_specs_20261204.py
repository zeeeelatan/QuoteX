"""按硬件描述 6W113（2025-05-12）补交换机整机。

端口只在下行和上行都空时写入。已有电源不改。
PoE 只有单一总功率时写入；交流/直流两套功率留在说明里。
43.6mm 和 44mm 不写成 U。电源插槽不是业务槽。LS 产品代码不另建。
出厂单电源加假面板，电源字段不写「双」或「冗余」。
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

PDF_SRC = ROOT / "pilot/H3C S5560S-SI&S5500V3-SI&S5130S-SI[LI]&S5120V2-SI[LI]&S5110V2-SI&S5000V3[V5]-EI&S3100V3-SI硬件描述-6W113-硬件描述.pdf"
PDF_REL = "网络-新华三/H3C-硬件描述-6W113.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "硬件描述6W113"
BATCH = "新华三硬件描述6W113_20261204"
PLACEHOLDER = "官方规格未列电源冗余方式"
AC = "100V～240V AC，50/60Hz"
ACDC = "100V～240V AC，50/60Hz；-48V～-60V DC"
FVOLT = "100V～240V AC，50/60Hz；240V DC"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
ENV = "运行 -5℃～45℃。相对湿度 5%～95%（非凝露）。"

# down, up, poe_w, power, note. poe_w 为 None 表示不写单一功率。
ROWS = {
    "S5560S-28P-SI": (None, None, None, AC, "440×160×43.6mm，≤2.5kg。24个千兆电口，4个SFP。静态9W，满负荷23W。固定交流输入。无风扇。"),
    "S5560S-52P-SI": (None, None, None, AC, "440×230×43.6mm，≤3.5kg。48个千兆电口，4个SFP。静态18W，满负荷41W。固定风扇。"),
    "S5560S-28S-SI": (None, None, None, AC, "440×160×43.6mm，≤2.5kg。24个千兆电口，4个SFP+。静态10W，满负荷24W。串口和Micro USB不能同时使用。"),
    "S5560S-52S-SI": (None, None, None, AC, "440×230×43.6mm，≤3.5kg。48个千兆电口，4个SFP+。静态19W，满负荷44W。"),
    "S5560S-28F-SI": ("8个10/100/1000BASE-T Combo；24个SFP，其中8个与电口Combo", "4个SFP+；1个管理口", None, FVOLT, "440×360×43.6mm，≤6kg。后面板2个电源槽。出厂槽1预装一块电源，槽2是假面板。静态单模块15W、双模块17W。满负荷单45W、双48W。"),
    "S5560S-28DP-SI": ("8个10/100/1000BASE-T Combo", "12个SFP，其中8个与电口Combo；1个管理口；1个USB", None, FVOLT, "440×360×43.6mm，≤8kg。没有SFP+。出厂槽1预装PSR75-12A，槽2是假面板。静态单模块12W、双模块13W。"),
    "S5500V3-24P-SI": (None, None, None, AC, "440×160×43.6mm，≤2.5kg。24个千兆电口，2个SFP，2个SFP+。静态10W，满负荷24W。"),
    "S5500V3-48P-SI": (None, None, None, AC, "440×230×43.6mm，≤3.5kg。48个千兆电口。系统特性表的SFP和SFP+数量格没有印出数字，前面板标有这两种口。静态19W，满负荷44W。已有端口不改。"),
    "S5500V3-28S-SI": ("24个10/100/1000BASE-T", "4个SFP+", None, AC, "440×160×43.6mm，≤2.2kg。没有SFP口。静态17W，满负荷37W。"),
    "S5500V3-28PS-SI": ("24个10/100/1000BASE-T", "2个SFP；2个SFP+", None, AC, "440×160×43.6mm，≤2.2kg。静态17W，满负荷37W。"),
    "S5500V3-54S-SI": ("48个10/100/1000BASE-T", "6个SFP+", None, AC, "440×260×43.6mm，≤4.0kg。没有SFP口。静态19W，满负荷53W。"),
    "S5500V3-54PS-SI": ("48个10/100/1000BASE-T", "4个SFP；2个SFP+", None, AC, "440×260×43.6mm，≤4.0kg。静态19W，满负荷53W。"),
    "S5500V3-36F-SI": ("8个10/100/1000BASE-T；24个SFP", "4个SFP+", None, AC, "440×260×43.6mm，≤3.5kg。静态27W，满负荷54W。最大交流电压写的是90V～264V。"),
    "S5500V3-28S-DP-SI": ("24个10/100/1000BASE-T", "4个SFP+", None, ACDC, "440×360×43.6mm，≤5.6kg。可选交流或-48V直流电源模块。静态单交流16W。满负荷单交流37W。"),
    "S5500V3-54S-DP-SI": ("48个10/100/1000BASE-T", "6个SFP+", None, ACDC, "440×360×43.6mm，≤6.0kg。静态单交流18W。满负荷单交流55W。"),
    "S5500V3-36F-DP-SI": ("8个10/100/1000BASE-T；24个SFP", "4个SFP+", None, ACDC, "440×360×43.6mm，≤4.5kg。静态单交流29W。满负荷单交流52W。"),
    "S5500V3-54F-DP-SI": ("48个SFP", "6个SFP+；1个管理口", None, ACDC, "440×360×43.6mm，≤4.5kg。没有千兆电口。静态单交流36W。满负荷单交流77W。"),
    "S5130S-28S-SI": (None, None, None, AC, "440×160×43.6mm，≤2.5kg。24个千兆电口，4个SFP+。静态10W，满负荷24W。"),
    "S5130S-28S-LI": (None, None, None, AC, "与S5130S-28S-SI同列。440×160×43.6mm，≤2.5kg。24个千兆电口，4个SFP+。"),
    "S5130S-28S-SI-MM": ("24个10/100/1000BASE-T", "4个SFP+，28口内置光模块", None, AC, "与28S同列。440×160×43.6mm，≤2.5kg。编号28的SFP+内置光模块，参数见手册表4-16。"),
    "S5130S-28S-SI-SM": ("24个10/100/1000BASE-T", "4个SFP+，28口内置光模块", None, AC, "与28S同列。编号28的SFP+内置光模块。"),
    "S5130S-28S-LI-MM": ("24个10/100/1000BASE-T", "4个SFP+，28口内置光模块", None, AC, "与28S同列。编号28的SFP+内置光模块。"),
    "S5130S-28S-LI-SM": ("24个10/100/1000BASE-T", "4个SFP+，28口内置光模块", None, AC, "与28S同列。编号28的SFP+内置光模块。"),
    "S5130S-52S-SI": (None, None, None, AC, "440×230×43.6mm，≤3.5kg。48个千兆电口，4个SFP+。静态19W，满负荷44W。"),
    "S5130S-52S-LI": (None, None, None, AC, "与S5130S-52S-SI同列。48个千兆电口，4个SFP+。"),
    "S5130S-28F-SI": ("8个10/100/1000BASE-T Combo；24个SFP，其中8个与电口Combo", "4个SFP+；1个管理口", None, FVOLT, "440×360×43.6mm，≤6kg。后面板2个电源槽。静态单模块15W、双模块17W。满负荷单45W、双48W。"),
    "S5130S-28S-PWR-LI": ("24个10/100/1000BASE-T", "4个SFP+", 170.0, AC, "440×260×43.6mm，≤4kg。PoE总功率170W。单端口最大30W。静态20W，满负荷235W。本列不支持直流输入。"),
    "S5130S-52S-PWR-LI": ("48个10/100/1000BASE-T", "4个SFP+", None, AC, "440×400×43.6mm，≤6kg。PoE交流370W、直流740W，两套都保留，不写入PoE功率。静态交流37W，满负荷交流478W。"),
    "S5130S-28S-HPWR-LI": ("24个10/100/1000BASE-T，其中4个与SFP Combo", "4个SFP Combo；4个SFP+", None, AC, "440×260×43.6mm，≤4.5kg。PoE交流370W、直流740W，两套都保留。Combo电口是否供电本页未单列。"),
    "S5120V2-10P-SI": (None, None, None, AC, "266×161×43.6mm，≤1.5kg。8个千兆电口，2个SFP。静态7W，满负荷12W。无风扇。"),
    "S5120V2-10P-LI": (None, None, None, AC, "与10P-SI同列。8个千兆电口，2个SFP。无风扇。"),
    "S5120V2-20P-LI": (None, None, None, AC, "330×230×43.6mm，≤2kg。16个千兆电口，4个SFP。静态9W，满负荷19W。无风扇。"),
    "S5120V2-28P-SI": (None, None, None, AC, "440×160×43.6mm，≤2.5kg。24个千兆电口，4个SFP。静态9W，满负荷23W。无风扇。"),
    "S5120V2-28P-LI": (None, None, None, AC, "与28P-SI同列。24个千兆电口，4个SFP。"),
    "S5120V2-52P-SI": (None, None, None, AC, "440×230×43.6mm，≤3.5kg。48个千兆电口，4个SFP。静态18W，满负荷41W。"),
    "S5120V2-52P-LI": (None, None, None, AC, "与52P-SI同列。48个千兆电口，4个SFP。"),
    "S5120V2-10P-PWR-LI": (None, None, 125.0, AC, "330×230×43.6mm，≤3kg。8个千兆电口，2个SFP。PoE总功率125W。静态13W，满负荷153W。"),
    "S5120V2-28P-PWR-LI": (None, None, 170.0, AC, "440×260×43.6mm，≤4kg。24个千兆电口，4个SFP。PoE总功率170W。静态19W，满负荷230W。"),
    "S5120V2-52P-PWR-LI": (None, None, None, AC, "440×400×43.6mm，≤6kg。48个千兆电口，4个SFP。PoE交流370W、直流740W，两套都保留。"),
    "S5120V2-28P-HPWR-LI": (None, None, None, AC, "440×260×43.6mm，≤4.5kg。28个千兆电口中最后4个与SFP Combo，Combo电口不支持PoE。PoE交流370W、直流740W，两套都保留。"),
    "S5120V2-12TP-HPWR-LI": ("10个10/100/1000BASE-T，其中2个与SFP Combo", "4个SFP，其中2个与电口Combo", 125.0, AC, "330×230×43.6mm，≤3kg。Combo电口不支持PoE。PoE总功率125W。静态14W，满负荷156W。无风扇。"),
    "S5110V2-28P-SI": ("24个10/100/1000BASE-T", "4个SFP", None, AC, "440×160×43.6mm，≤2.5kg。静态9W，满负荷23W。无风扇。"),
    "S5110V2-52P-SI": (None, None, None, AC, "440×230×43.6mm，≤3.5kg。48个千兆电口，4个SFP。静态18W，满负荷41W。"),
    "S5016PV3-EI": (None, None, None, AC, "330×230×43.6mm，≤2kg。16个千兆电口，4个SFP。静态9W，满负荷19W。无风扇。"),
    "S5024PV3-EI": (None, None, None, AC, "440×160×43.6mm，≤2.5kg。24个千兆电口，4个SFP。静态9W，满负荷23W。无风扇。"),
    "S5048PV3-EI": (None, None, None, AC, "440×230×43.6mm，≤3.5kg。48个千兆电口，4个SFP。静态18W，满负荷41W。"),
    "S5024FV3-EI": ("2个10/100/1000BASE-T Combo", "28个SFP，其中25和26与电口Combo", None, AC, "440×260×43.6mm，≤3kg。静态12W，满负荷37W。"),
    "S5024PV3-EI-PWR": (None, None, 170.0, AC, "440×260×43.6mm，≤4kg。24个千兆电口，4个SFP。PoE总功率170W。静态19W，满负荷230W。本列不支持直流。"),
    "S5024PV3-EI-HPWR": (None, None, None, AC, "440×260×43.6mm，≤4.5kg。24个千兆电口，4个SFP。PoE交流370W、直流740W，两套都保留。"),
    "S5048PV3-EI-PWR": (None, None, None, AC, "440×400×43.6mm，≤6kg。48个千兆电口，4个SFP。PoE交流370W、直流740W，两套都保留。"),
    "S5008PV5-EI": (None, None, None, AC, "同一型号两个产品代码尺寸不同：LS-5008PV5-EI为264×162×44mm、≤1kg、静态5W、满负荷12W；LS-5008PV5-EI-H1为266×161×43.6mm、≤1.5kg、静态8W、满负荷14W。端口都是8个千兆电口和2个SFP。不把某一款的尺寸写成唯一值。"),
    "S5016PV5-EI": ("16个10/100/1000BASE-T", "4个SFP", None, AC, "330×230×43.6mm，≤2kg。静态9W，满负荷19W。无风扇。"),
    "S5024PV5-EI": (None, None, None, AC, "440×160×43.6mm，≤2.5kg。24个千兆电口，4个SFP。静态9W，满负荷23W。无风扇。"),
    "S5048PV5-EI": ("48个10/100/1000BASE-T", "4个SFP", None, AC, "440×230×43.6mm，≤3.5kg。静态18W，满负荷41W。"),
    "S5008PV5-EI-HPWR": (None, None, 125.0, AC, "两个产品代码都是PoE 125W。LS-5008PV5-EI-HPWR为330×230×44mm、≤1.5kg、静态5W、满负荷150W。H1为330×230×43.6mm、≤3kg、静态10W、满负荷155W。端口都是8个千兆电口和2个SFP。"),
    "S5024PV5-EI-PWR": (None, None, 240.0, AC, "440×260×43.6mm，≤4kg。24个千兆电口，4个SFP。PoE总功率240W。静态15W，满负荷294W。"),
    "S5024PV5-EI-HPWR": (None, None, 370.0, AC, "440×260×43.6mm，≤4.5kg。24个千兆电口，4个SFP。PoE总功率370W。静态19W，满负荷448W。"),
    "S5048PV5-EI-PWR": (None, None, 370.0, AC, "440×400×43.6mm，≤6kg。48个千兆电口，4个SFP。PoE总功率370W。静态36W，满负荷467W。"),
    "S3100V3-10TP-SI": (None, None, None, AC, "266×161×43.6mm，≤1.5kg。4个百兆电口，4个千兆电口，2个SFP。静态6.5W，满负荷11W。无风扇。"),
    "S3100V3-18TP-SI": (None, None, None, AC, "266×161×43.6mm，≤1.5kg。8个百兆电口，8个千兆电口，2个SFP。静态7W，满负荷15W。无风扇。"),
    "S3100V3-28TP-SI": (None, None, None, AC, "440×160×43.6mm，≤2.5kg。16个百兆电口，8个千兆电口，4个SFP。静态9W，满负荷19W。无风扇。"),
    "S3100V3-52TP-SI": (None, None, None, AC, "440×230×43.6mm，≤3.5kg。32个百兆电口，16个千兆电口，4个SFP。静态18W，满负荷33W。"),
    "S3100V3-10TP-PWR-SI": (None, None, 125.0, AC, "330×230×43.6mm，≤3kg。4个百兆电口，4个千兆电口，2个SFP。PoE总功率125W。静态13W，满负荷150W。无风扇。"),
    "S3100V3-20TP-PWR-SI": (None, None, 185.0, AC, "330×230×43.6mm，≤3kg。8个百兆电口，8个千兆电口，4个SFP。PoE总功率185W。两个产品代码静态功耗分别为18W和15W。"),
    "S3100V3-28TP-PWR-SI": (None, None, None, AC, "440×260×43.6mm，≤4.5kg。16个百兆电口，12个千兆电口中最后4个与SFP Combo。LS-3100V3-28TP-PWR-SI的PoE为交流370W、直流740W；H1为370W。两套都保留，不写入单一PoE功率。Combo电口不支持PoE。"),
}

NEW = {
    "S5008PV5-EI-S": dict(tpl="T-SW-ACC-GE", basis="千兆盒式网管接入交换机", poe=False, w=None,
                          down="8个10/100/1000BASE-T", up="2个SFP",
                          note="266×161×43.6mm，≤1.5kg。静态8W，满负荷14W。无风扇。"),
    "S5016PV5-EI-S": dict(tpl="T-SW-ACC-GE", basis="千兆盒式网管接入交换机", poe=False, w=None,
                          down="16个10/100/1000BASE-T", up="4个SFP",
                          note="330×230×43.6mm，≤2kg。静态9W，满负荷19W。无风扇。"),
    "S5024PV5-EI-S": dict(tpl="T-SW-ACC-GE", basis="千兆盒式网管接入交换机", poe=False, w=None,
                          down="24个10/100/1000BASE-T", up="2个SFP",
                          note="294×179×43.6mm，≤1.6kg。静态11W，满负荷20W。无风扇。"),
    "S5024FV5-EI": dict(tpl="T-SW-ACC-GE", basis="千兆盒式网管接入交换机", poe=False, w=None,
                        down="2个10/100/1000BASE-T Combo", up="28个SFP，其中25和26与电口Combo",
                        note="440×230×43.6mm，≤2.7kg。静态12W，典型14W，满负荷47W。固定风扇。"),
    "S5008PV5-EI-HPWR-S": dict(tpl="T-SW-ACC-POE", basis="PoE+盒式接入交换机", poe=True, w=125.0,
                               down="8个10/100/1000BASE-T", up="4个SFP",
                               note="266×161×43.6mm，≤2kg。PoE总功率125W。静态12W，满负荷160W。无风扇。"),
    "S5016PV5-EI-PWR-S": dict(tpl="T-SW-ACC-POE", basis="PoE+盒式接入交换机", poe=True, w=140.0,
                              down="16个10/100/1000BASE-T", up="2个SFP",
                              note="330×230×43.6mm，≤3kg。PoE总功率140W。静态18W，满负荷150W。无风扇。"),
    "S5024PV5-EI-PWR-S": dict(tpl="T-SW-ACC-POE", basis="PoE+盒式接入交换机", poe=True, w=140.0,
                              down="24个10/100/1000BASE-T", up="2个SFP",
                              note="330×230×43.6mm，≤3kg。PoE总功率140W。静态18W，满负荷150W。无风扇。"),
}
PRICE = {"T-SW-ACC-GE": (5400, 9600), "T-SW-ACC-POE": (9500, 13700)}
CONTROLS = ["S5560S-SI", "S5500V3-SI", "S5130S-SI", "S5120V2-SI", "S5110V2-SI", "S5000V5-EI", "S3100V3-SI"]


def norm(value):
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def frozen(device):
    return (device.template_id, device.rack_units, device.expansion_slots, device.original_price, device.verify_status)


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
            batch=BATCH, source="原厂硬件描述", manufacturer=MFR, series=device.series or "",
            model=device.model, device_category="网络", collection_result="已提取", site="H3C官网",
            collect_date="2025-05-12", channel_type="原厂硬件描述",
            channel_note="6W113 硬件描述。产品代码不同的同一型号不另建。",
            pdf_filename=PDF_REL, field_count=0, remark="只写该型号自己的接口和功耗。",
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
    for name, value in (("型号规格", text + ENV), ("手册存档", PDF_REL)):
        db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
        order += 1
    db.flush()
    product.field_count = order


def main():
    apply = "--apply" in sys.argv
    for power in {row[3] for row in ROWS.values()} | {AC}:
        if any(word in power.lower() for word in TRIGGERS):
            raise SystemExit(power)
    db = SessionLocal()
    try:
        devices = db.query(NetworkDevice).filter(NetworkDevice.manufacturer == MFR, NetworkDevice.is_archived == False).all()
        by = {}
        for device in devices:
            by.setdefault(norm(device.model), []).append(device)
        controls = []
        for name in CONTROLS:
            found = by.get(norm(name), [])
            if len(found) != 1:
                raise SystemExit(f"control {name} {len(found)}")
            controls.append(found[0])
        ctx = load_network_context(db)
        before = {}
        before_controls = {c.model: (frozen(c), c.power_spec, c.downlink_ports, c.uplink_ports, c.poe_power_w, price_of(ctx, c)) for c in controls}
        updated = []
        for name, (down, up, poe_w, power, note) in ROWS.items():
            found = by.get(norm(name), [])
            if len(found) != 1:
                raise SystemExit(f"match {name} -> {[d.model for d in found]}")
            device = found[0]
            before[device.id] = (price_of(ctx, device), device.power_spec, device.downlink_ports, device.uplink_ports, device.poe_power_w, device.is_poe, frozen(device))
            product = ensure_product(db, device)
            add_fields(db, product, note)
            if device.power_spec in (None, "", PLACEHOLDER):
                device.power_spec = power
            if not device.downlink_ports and not device.uplink_ports and down:
                device.downlink_ports = down
                device.uplink_ports = up
            if poe_w is not None and device.poe_power_w is None:
                device.poe_power_w = poe_w
            if not device.form_factor:
                device.form_factor = "盒式"
            if not device.evidence_file:
                device.evidence_file = PDF_REL
            if device.spec_summary and "6W113" not in device.spec_summary:
                device.spec_summary = device.spec_summary.rstrip() + " | 硬件描述6W113：" + note[:120]
            elif not device.spec_summary:
                device.spec_summary = "硬件描述6W113：" + note[:160]
            updated.append(device)
        number, seq_no, used = alloc_ids(db)
        created = []
        for name, spec in NEW.items():
            if by.get(norm(name)):
                raise SystemExit(f"already {name}")
            while number in used:
                number += 1
            device = NetworkDevice(
                seq_no=seq_no, standard_id=f"NET-{number:05d}", source_sheet="A_以太网交换机",
                manufacturer=MFR, series=name.split("-")[0], model=name, category_3="以太网交换机",
                network_family="以太网交换机", template_id=spec["tpl"], classify_basis=spec["basis"],
                is_poe=spec["poe"], poe_power_w=spec["w"], form_factor="盒式",
                downlink_ports=spec["down"], uplink_ports=spec["up"], power_spec=AC,
                verify_status="原厂手册已映射", spec_match_method="原厂手册/型号精确匹配",
                spec_summary="硬件描述6W113：" + spec["note"], evidence_file=PDF_REL,
            )
            db.add(device)
            db.flush()
            used.add(number)
            number += 1
            seq_no += 1
            product = ensure_product(db, device)
            add_fields(db, product, spec["note"])
            created.append(device)
        db.flush()
        ctx2 = load_network_context(db)
        bad = []
        print("--- updated ---")
        for device in updated:
            old_price, old_power, old_down, old_up, old_w, old_poe, old_frozen = before[device.id]
            after = price_of(ctx2, device)
            if after != old_price:
                bad.append((device.model, "price", old_price, after))
            if frozen(device) != old_frozen:
                bad.append((device.model, "frozen", old_frozen, frozen(device)))
            if device.is_poe != old_poe:
                bad.append((device.model, "poe-flag"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger", device.power_spec))
            if old_down or old_up:
                if (device.downlink_ports, device.uplink_ports) != (old_down, old_up):
                    bad.append((device.model, "ports-overwritten"))
            changed = (old_power != device.power_spec) or (old_down != device.downlink_ports) or (old_w != device.poe_power_w)
            if changed:
                print(device.standard_id, device.model, "pwr", old_power, "->", device.power_spec, "down", device.downlink_ports, "w", device.poe_power_w, after)
        print("--- created ---")
        for device in created:
            after = price_of(ctx2, device)
            expect = PRICE[device.template_id]
            if after != expect:
                bad.append((device.model, "new-price", after, expect))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print("NEW", device.standard_id, device.model, device.template_id, device.is_poe, device.poe_power_w, after)
        for control in controls:
            now = (frozen(control), control.power_spec, control.downlink_ports, control.uplink_ports, control.poe_power_w, price_of(ctx2, control))
            if now != before_controls[control.model]:
                bad.append((control.model, "control"))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        audit = {
            "pdf": PDF_REL,
            "updated": [d.standard_id + " " + d.model for d in updated],
            "created": [d.standard_id + " " + d.model for d in created],
            "not_created": ["LS产品代码", "同一型号的H1代码", "系列行"],
            "left_unchanged": CONTROLS,
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_6W113_hw_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

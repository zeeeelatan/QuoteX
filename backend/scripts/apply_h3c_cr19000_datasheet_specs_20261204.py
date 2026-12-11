"""按《H3C CR19000 Core Router Datasheet》（2025-09-04）补录库内同名机型。

只写特性表里该列印出的线卡槽、聚合吞吐、电源模块数、风扇框、尺寸和 RU。
主控槽、交换网板槽不并入业务槽。集群列的槽位是该列原文，不从单机相乘补写。
电源格写的是支持冗余，订购项另有电源框架和模块，不把 redundant 写入电源配置。
CR19000-16 正文只支持单机，库内「CR19000-16集群」不套用单机规格。
手册点名但库内没有的整机 CR19000-MC 直接新建；特性表没有该列，不补槽位和尺寸。
订购表中的电源、主控、网板、线卡和子卡不建成整机。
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

PDF_SRC = ROOT / "pilot/H3C CR19000 Core Router Datasheet.pdf"
PDF_REL = "网络-新华三/H3C-CR19000-Core-Router-Datasheet.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品彩页CR19000"
BATCH = "新华三彩页补录_20261204"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")

COMMON = [
    ("资料", "H3C CR19000 Core Router Datasheet，2025-09-04。特性表五列：CR19000-8、CR19000-8 背靠背集群、CR19000-16、CR19000-20、CR19000-20 3+12 集群。"),
    ("每槽容量", "特性页写单台每槽 1800G，端口最高 400Gbps。8×1.8=14.4Tbps，16×1.8=28.8Tbps，20×1.8=36Tbps，与特性表系统聚合吞吐一致。360 个 100G 是系列上限且写明还会增加，不写入端口栏。"),
    ("接口类型", "GE、10GE、40GE、100GE、400GE。端口行是全系列同一格的光口类型，不是本机框固定端口数。"),
    ("环境", "工作温度 0℃～45℃。湿度 5%～95%，非凝露。海拔 -60m～+5000m。"),
    ("CR19000-MC", "正文另有交换网板机箱 CR19000-MC，用于多台 CR19000-20 互联和统一控制。特性表五列没有该型号，不把其他机框的槽位和尺寸抄到这一行。该整机已单独建档。"),
]


def row(slots, cap, rack, size, mpu, fabric, power, fan, power_spec, note):
    return {
        "slots": slots,
        "cap": cap,
        "rack": rack,
        "power_spec": power_spec,
        "fields": [
            ("线卡槽", note),
            ("主控槽", mpu),
            ("交换网板槽", fabric),
            ("系统聚合吞吐", f"{cap / 1000:g} Tbps。按 Gbps 写入交换容量，便于页面以 Gbps 显示。"),
            ("电源模块", power),
            ("风扇框", fan),
            ("外形尺寸", size),
        ],
    }


PWR8 = "每机框 8 个电源模块，支持冗余和智能电源管理。订购项另有 CR-PEM 电源框架和 PSR 电源模块，不把冗余写入标配电源配置。"
PWR16 = "16 个电源模块，支持冗余和智能电源管理。该列没有写 per chassis。不把冗余写入标配电源配置。"
PWR20 = "每机框 24 个电源模块，支持冗余和智能电源管理。不把冗余写入标配电源配置。"
FAN8 = "每机框 6 个风扇框，支持冗余和智能散热。"
FAN16 = "2 个风扇框，支持冗余和智能散热。"
FAN20 = "每机框 33 个风扇框，支持冗余和智能散热。"
BLANK = "该列空白，不从相邻单机抄写。"

MODELS = {
    "CR19000-8单机": row(
        8, 14400, 19,
        "843×440×743mm（33.19×17.32×29.25 英寸），19 RU。尺寸为高×宽×深。",
        "2。不并入线卡槽。", "6。不并入线卡槽。",
        PWR8, FAN8, "每机框8个电源模块",
        "8。单机列。可单机或背靠背集群；本行只取单机列。",
    ),
    "CR19000-8集群": row(
        16, 28800, None,
        BLANK,
        "N/A。", "N/A。",
        BLANK, BLANK, None,
        "16。背靠背集群列原文，等于两台 8 槽单机的线卡槽合计。主控槽和交换网板槽为 N/A。尺寸、电源、风扇该列空白。",
    ),
    "CR19000-16单机": row(
        16, 28800, 21,
        "931×440×857mm（36.65×17.32×33.74 英寸），21 RU。尺寸为高×宽×深。",
        "2。不并入线卡槽。", "6。不并入线卡槽。",
        PWR16, FAN16, "16个电源模块",
        "16。正文写 CR19000-16 只支持单机模式。",
    ),
    "CR19000-20单机": row(
        20, 36000, 41,
        "1820×440×850mm（71.65×17.32×33.46 英寸），41 RU。尺寸为高×宽×深。",
        "2。不并入线卡槽。", "8。不并入线卡槽。",
        PWR20, FAN20, "每机框24个电源模块",
        "20。单机列。可单机、背靠背或集群；本行只取单机列。计价引擎把线卡满配封顶为 16 槽。",
    ),
    "CR19000-20 3+12集群": row(
        240, 432000, None,
        BLANK,
        "N/A。", "N/A。",
        BLANK, BLANK, None,
        "240。3+12 集群列原文，12 台 CR19000-20 的线卡槽合计。主控槽和交换网板槽为 N/A。240 超出计价引擎 2～24 槽的缩放范围，价格保持模板默认。",
    ),
}

# 引擎：full=min(16, slots)，std=ceil(full/2)。240 不落在 2～24，线卡数量保持模板 6/12。
WANT_LC = {
    "CR19000-8单机": (4.0, 8.0),
    "CR19000-8集群": (8.0, 16.0),
    "CR19000-16单机": (8.0, 16.0),
    "CR19000-20单机": (8.0, 16.0),
    "CR19000-20 3+12集群": (6.0, 12.0),
}


MC_FIELDS = [
    ("资料", "H3C CR19000 Core Router Datasheet，2025-09-04。系列型号包括 CR19000-8、CR19000-16、CR19000-20 和 CR19000-MC。"),
    ("型号定位", "交换网板机箱（Fabric Card Chassis），为多台 CR19000-20 提供互联和统一控制。"),
    ("特性表", "技术规格表的五列是 CR19000-8、CR19000-8 背靠背集群、CR19000-16、CR19000-20、CR19000-20 3+12 集群。没有 CR19000-MC 列，不补线卡槽、主控槽、交换网板槽、吞吐、电源、风扇和尺寸。"),
    ("手册存档", PDF_REL),
]


def next_standard_id(db) -> tuple[str, int]:
    used = set()
    max_seq = 0
    for sid, seq in db.query(NetworkDevice.standard_id, NetworkDevice.seq_no).all():
        if seq:
            max_seq = max(max_seq, int(seq))
        tail = (sid or "").split("-")[-1]
        if tail.isdigit():
            used.add(int(tail))
    number = max(used or {0}) + 1
    while number in used:
        number += 1
    return f"NET-{number:05d}", max_seq + 1


def ensure_mc(db):
    device = db.query(NetworkDevice).filter(
        NetworkDevice.manufacturer == MFR,
        NetworkDevice.model == "CR19000-MC",
        NetworkDevice.is_archived == False,
    ).one_or_none()
    created = device is None
    if created:
        standard_id, seq_no = next_standard_id(db)
        device = NetworkDevice(
            seq_no=seq_no,
            standard_id=standard_id,
            source_sheet="B_路由器",
            manufacturer=MFR,
            series="CR19000",
            model="CR19000-MC",
            category_3="路由器",
            network_family="路由器",
            template_id="T-RTR-CORE",
            classify_basis="运营商/核心集群框式路由器",
            is_poe=False,
            form_factor="框式",
            spec_summary="彩页CR19000：交换网板机箱，用于多台 CR19000-20 互联和统一控制。特性表没有本型号的槽位、高度和吞吐。",
            spec_match_method="原厂手册/型号精确匹配",
            verify_status="原厂手册已映射",
            source_level="A",
            evidence_file=PDF_REL,
        )
        db.add(device)
        db.flush()
    product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
    if product is None:
        product = DeviceSpecProduct(
            batch=BATCH,
            source="原厂彩页",
            manufacturer=MFR,
            series="CR19000",
            model="CR19000-MC",
            device_category="网络",
            collection_result="已提取",
            site="H3C官网",
            collect_date="2025-09-04",
            channel_type="原厂彩页",
            channel_note="CR19000 Core Router Datasheet 正文点名，特性表无单独列",
            pdf_filename=PDF_REL,
            field_count=0,
            remark="整机已新建。特性表没有该列，未抄其他机框规格，未改模板。",
        )
        db.add(product)
        db.flush()
        device.spec_product_id = product.id
    existing = {
        (f.section, f.field_name): f
        for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
    }
    order = len(existing)
    for name, value in MC_FIELDS:
        found = existing.get((SECTION, name))
        if found is None:
            db.add(DeviceSpecField(
                product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order,
            ))
            order += 1
        elif found.field_value != value:
            found.field_value = value
    db.flush()
    product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
    for product_id, in db.query(DeviceSpecField.product_id).filter(
        DeviceSpecField.section == SECTION,
        DeviceSpecField.field_name == "CR19000-MC",
    ).distinct():
        field = db.query(DeviceSpecField).filter(
            DeviceSpecField.product_id == product_id,
            DeviceSpecField.section == SECTION,
            DeviceSpecField.field_name == "CR19000-MC",
        ).one()
        field.field_value = COMMON[-1][1]
    return device, created


def price_of(ctx, device):
    res = ctx.compute_device(device)
    lc = next(x for x in res["bom_lines"] if x["pn"] == "NET-RTR-LC")
    return res["standard_price"], res["full_price"], lc["qty"], lc["full_qty"]


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        devices = []
        for device in db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR,
            NetworkDevice.is_archived == False,
        ).all():
            if device.model in MODELS:
                devices.append(device)
        found = {d.model for d in devices}
        missing = [name for name in MODELS if name not in found]
        if missing:
            raise SystemExit(f"library rows missing: {missing}")
        untouched = db.query(NetworkDevice).filter(
            NetworkDevice.model == "CR19000-16集群",
            NetworkDevice.manufacturer == MFR,
            NetworkDevice.is_archived == False,
        ).one()
        ctx = load_network_context(db)
        before = {d.id: price_of(ctx, d) for d in devices}
        before_untouched = (
            untouched.expansion_slots, untouched.rack_units, untouched.switching_cap_gbps,
            untouched.power_spec, price_of(ctx, untouched)[:2],
        )
        for device in devices:
            spec_row = MODELS[device.model]
            for word in TRIGGERS:
                if spec_row["power_spec"] and word in spec_row["power_spec"].lower():
                    raise SystemExit(f"power trigger in {device.model}")
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch=BATCH,
                    source="原厂彩页",
                    manufacturer=MFR,
                    series=device.series,
                    model=device.model,
                    device_category="网络",
                    collection_result="已提取",
                    site="H3C官网",
                    collect_date="2025-09-04",
                    channel_type="原厂彩页",
                    channel_note="CR19000 Core Router Datasheet，按特性表型号列提取",
                    pdf_filename=PDF_REL,
                    field_count=0,
                    remark="只补彩页原文。未改模板，未把电源冗余写入标配。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            existing = {
                (f.section, f.field_name)
                for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
            }
            order = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            for name, value in COMMON + spec_row["fields"] + [("手册存档", PDF_REL)]:
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(
                    product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order,
                ))
                order += 1
            db.flush()
            product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            if device.expansion_slots is None:
                device.expansion_slots = spec_row["slots"]
            if device.rack_units is None and spec_row["rack"] is not None:
                device.rack_units = spec_row["rack"]
            if device.switching_cap_gbps is None:
                device.switching_cap_gbps = spec_row["cap"]
            if device.form_factor in (None, ""):
                device.form_factor = "框式"
            if device.power_spec in (None, "") and spec_row["power_spec"]:
                device.power_spec = spec_row["power_spec"]
            note = spec_row["fields"][0][1]
            if not device.spec_summary:
                device.spec_summary = "彩页CR19000：" + note
            elif "彩页CR19000" not in device.spec_summary:
                device.spec_summary = device.spec_summary.rstrip() + " | 彩页CR19000：" + note
            if not device.spec_match_method:
                device.spec_match_method = "原厂手册/型号精确匹配"
            if device.verify_status in (None, "", "模型初算"):
                device.verify_status = "原厂手册已映射"
            if not device.source_level:
                device.source_level = "A"
            if not device.evidence_file:
                device.evidence_file = PDF_REL
        mc, mc_created = ensure_mc(db)
        db.flush()
        ctx2 = load_network_context(db)
        mc_price = price_of(ctx2, mc)
        if any((mc.expansion_slots, mc.rack_units, mc.switching_cap_gbps, mc.power_spec)):
            raise SystemExit(f"MC copied chassis specs: {mc.expansion_slots, mc.rack_units, mc.switching_cap_gbps, mc.power_spec}")
        if mc.form_factor != "框式" or mc.template_id != "T-RTR-CORE":
            raise SystemExit("MC template mismatch")
        if mc_price[:2] != (505800, 733800):
            raise SystemExit(f"MC price {mc_price}")
        bad = []
        changed = []
        for device in devices:
            after = price_of(ctx2, device)
            want_lc = WANT_LC[device.model]
            if (after[2], after[3]) != want_lc:
                bad.append((device.model, "lc", after[2:], want_lc))
            if device.expansion_slots != MODELS[device.model]["slots"]:
                bad.append((device.model, "slots", device.expansion_slots))
            if device.power_spec and any(k in device.power_spec.lower() for k in TRIGGERS):
                bad.append((device.model, "power", device.power_spec))
            if (after[0], after[1]) != before[device.id][:2]:
                changed.append((device.model, before[device.id][:2], after[:2], after[2:]))
        after_untouched = (
            untouched.expansion_slots, untouched.rack_units, untouched.switching_cap_gbps,
            untouched.power_spec, price_of(ctx2, untouched)[:2],
        )
        if after_untouched != before_untouched:
            bad.append(("CR19000-16集群", before_untouched, after_untouched))
        print("matched", len(devices), "mc_created", mc_created, mc.standard_id, mc_price[:2])
        print("price_changed", len(changed))
        for row_out in changed:
            print(" ", row_out)
        for device in devices:
            print(
                device.standard_id, device.model, "slots", device.expansion_slots,
                "rack", device.rack_units, "cap", device.switching_cap_gbps,
                "power", device.power_spec, "price", price_of(ctx2, device)[:2],
            )
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        audit = {
            "pdf": str(PDF_SRC),
            "matched": [d.model for d in devices],
            "created": [{"model": "CR19000-MC", "standard_id": mc.standard_id, "created_now": mc_created}],
            "left_unchanged": ["CR19000-16集群"],
            "price_changed": [
                {"model": a, "before": b, "after": c, "line_cards": d} for a, b, c, d in changed
            ],
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_CR19000_datasheet_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

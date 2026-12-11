"""按安装指导 6W102 附录 A 补录 CR16016-X。

只使用该页写明的机箱槽位、尺寸和重量。业务板槽写入 expansion_slots。
主控槽、网板槽不并入业务槽。931mm 未标成 RU，不换算机架高度。
发货不带电源，N+N / N+1 只留在规格说明，不写入电源配置。
单板、接口卡、电源模块和风扇框不建成整机。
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

HTML_SRC = Path("/tmp/cr16016x.html")
HTML_REL = "网络-新华三/H3C-CR16016-X-安装指导-6W102-附录A.html"
HTML_DEST = ROOT / "data/device_specs/html" / HTML_REL
SOURCE_URL = "https://www.h3c.com/cn/d_202003/1275927_30005_0.htm"
MFR = "新华三/H3C"
MODEL = "CR16016-X"
SECTION = "安装指导6W102附录A"
BATCH = "新华三安装指导补录_20261204"
POWER = "16个电源模块槽，发货不带电源"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
CONTROLS = ("CR16018", "CR16014-F", "CR16000-M16")

FIELDS = [
    ("资料", "H3C CR16016-X 核心路由器安装指导 6W102，附录 A 产品外观和规格。页面 https://www.h3c.com/cn/d_202003/1275927_30005_0.htm 。"),
    ("主控槽", "2 个。发货不带主控板。安装 1 块即可工作，安装 2 块时可做备份。单块可装在任一主控槽。不并入业务板槽。"),
    ("业务板槽", "16 个。发货不带业务板，可装在任一业务板槽。只把这 16 个写入业务槽位。"),
    ("网板", "发货时网板槽既没有网板也没有假面板。每机箱配置 2～6 块网板，空槽安装网板假面板。每个风扇框覆盖 3 个网板槽，风扇框为 FAN1 和 FAN2。网板槽不并入业务板槽。"),
    ("电源", "16 个电源模块槽，后面板左右各 8 个。发货不带电源。支持 N+N 和 N+1 两种配置方式，按机房配电和功耗选择数量。这两种方式不写入标配电源配置。适配模块为 PSR2400-54A、PSR2400-54D，各 1.9kg，100×332×41mm。"),
    ("风扇", "FAN1、FAN2 两个风扇框槽，发货不带风扇框。两个槽都应在位；一个故障时，在更换件备好前不要拆下。无风扇框不得带电运行，不要同时取下两个。风扇框型号 CR-FAN-16A，6.4kg，927×183×144mm（平放含把手），功耗 793W。"),
    ("外形尺寸", "440mm×857mm×931mm（宽×深×高）。机箱重量 86.1kg，含挂耳和假面板。满配重量 350.0kg。尺寸不含挂耳、走线架、单板和电源。正文只说明 1RU=44.45mm，没有给出本机箱的 RU 数，不换算机架高度。"),
    ("噪声", "安装两个风扇框时，常温调速 67.8dBA，全速 91.2dBA。测试方法 ISO7779 bystander 声压级。"),
    ("单板", "表 A-3 至表 A-6 是主控板、网板、业务板、接口卡、假面板、电源模块和风扇框的重量、尺寸、功耗。这些不是整机，不单独建档。"),
]


def price_of(ctx, device):
    res = ctx.compute_device(device)
    lc = next(x for x in res["bom_lines"] if x["pn"] == "NET-RTR-LC")
    return res["standard_price"], res["full_price"], lc["qty"], lc["full_qty"]


def snapshot(device):
    return (
        device.expansion_slots, device.rack_units, device.switching_cap_gbps,
        device.power_spec, device.form_factor, device.verify_status,
    )


def main():
    apply = "--apply" in sys.argv
    if any(word in POWER.lower() for word in TRIGGERS):
        raise SystemExit("power trigger")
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
        before_controls = {c.model: (snapshot(c), price_of(ctx, c)[:2]) for c in controls}
        product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
        if product is None:
            product = DeviceSpecProduct(
                batch=BATCH,
                source="原厂安装指导",
                manufacturer=MFR,
                series=device.series,
                model=device.model,
                device_category="网络",
                collection_result="已提取",
                site="H3C官网",
                page_url=SOURCE_URL,
                collect_date="2020-03",
                channel_type="原厂安装指导",
                channel_note="6W102 附录A，只取 CR16016-X 机箱",
                field_count=0,
                remark="业务槽 16。未把主控槽和网板槽并入，未把毫米换算成 RU，未改模板。",
            )
            db.add(product)
            db.flush()
            device.spec_product_id = product.id
        elif not product.page_url:
            product.page_url = SOURCE_URL
        existing = {
            (f.section, f.field_name)
            for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
        }
        order = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
        for name, value in FIELDS + [("页面存档", HTML_REL)]:
            if (SECTION, name) in existing:
                continue
            db.add(DeviceSpecField(
                product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order,
            ))
            order += 1
        db.flush()
        product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
        if device.expansion_slots is None:
            device.expansion_slots = 16
        if device.form_factor in (None, ""):
            device.form_factor = "框式"
        if device.power_spec in (None, ""):
            device.power_spec = POWER
        note = "16 个业务板槽。440×857×931mm（宽×深×高），机箱 86.1kg，满配 350.0kg。未标 RU。"
        if not device.spec_summary:
            device.spec_summary = "安装指导6W102附录A：" + note
        elif "6W102" not in device.spec_summary:
            device.spec_summary = device.spec_summary.rstrip() + " | 安装指导6W102附录A：" + note
        if not device.spec_match_method:
            device.spec_match_method = "原厂手册/型号精确匹配"
        if device.verify_status in (None, "", "模型初算"):
            device.verify_status = "原厂手册已映射"
        if not device.source_level:
            device.source_level = "A"
        if not device.source_url:
            device.source_url = SOURCE_URL
        if not device.evidence_file:
            device.evidence_file = HTML_REL
        db.flush()
        ctx2 = load_network_context(db)
        after = price_of(ctx2, device)
        if device.expansion_slots != 16 or device.rack_units is not None:
            raise SystemExit(f"slot/rack {device.expansion_slots} {device.rack_units}")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise SystemExit("invented capacity or ports")
        if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
            raise SystemExit(device.power_spec)
        if (after[2], after[3]) != (8.0, 16.0) or after[:2] != (581800, 885800):
            raise SystemExit(f"price {before} -> {after}")
        for control in controls:
            now = (snapshot(control), price_of(ctx2, control)[:2])
            if now != before_controls[control.model]:
                raise SystemExit(f"control changed {control.model}")
        print(device.standard_id, before[:2], "->", after[:2], "slots", device.expansion_slots, "rack", device.rack_units)
        audit = {
            "url": SOURCE_URL,
            "model": MODEL,
            "standard_id": device.standard_id,
            "before": before[:2],
            "after": after[:2],
            "line_cards": after[2:],
            "not_created": ["CR-MPU-16C", "CR-SFU-16C", "CR-LPU-*", "CR-HIC-*", "PSR2400-54A", "PSR2400-54D", "CR-FAN-16A"],
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_CR16016X_ig_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

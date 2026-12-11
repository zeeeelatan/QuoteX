"""按《H3C Mini S1200系列无管理以太网交换机 快速入门》5W103 补录库内对应型号。

只写手册里按型号列出的电口、光口、尺寸、重量和功耗。机架安装与桌面安装同时存在，
不把 44mm 改成 U，也不把汇聚模式里的 2 个 Uplink 从电口数里扣出来。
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

PDF_SRC = ROOT / "pilot/H3C Mini S1200系列无管理以太网交换机 快速入门-5W103-整本手册.pdf"
PDF_REL = "网络-新华三/H3C-Mini-S1200-快速入门-5W103.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "快速入门5W103"
PAGE_URL = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Home/Switches/00-Public/Quick_Starts/Quick_Installation/H3C_Mini_S1200_QS/"
BATCH = "新华三安装指导补录_20261203"

COMMON = [
    ("产品类型", "无管理型交换机。连接电源和线缆后各端口线速转发。"),
    ("工作模式", "一键切换四种：标准交换（缺省，流量控制+端口协商）、端口隔离（下行口之间二层隔离，只与 Uplink 通信）、汇聚上联（2 个 Uplink 光口或 2 个 Uplink 电口静态聚合，源 MAC+目的 MAC）、网络克隆（关闭流量控制，开启端口协商）。"),
    ("Uplink口", "具体 Uplink 口以端口丝印为准。汇聚上联的 2 个口是聚合成员，不从电口总数里另计。"),
    ("电口属性", "RJ-45。支持半双工、全双工、自协商，以及 MDI/MDI-X。"),
    ("输入电压", "100V～240V AC，50/60Hz。后面板 1 个交流电源接口。"),
    ("安装方式", "19 英寸标准机柜或工作台。挂耳只固定，机箱下方需托架承重。正文写毫米，未写 U。"),
    ("工作环境", "0ºC～40ºC；湿度 5%～95%，非凝露。"),
]

# 合并单元格按整列归属。S1218F-HPWR 库内没有对应行，不在此建型号。
MODELS = {
    "S1216": {
        "downlink_ports": "16个10/100/1000Base-T电口",
        "fields": [
            ("电口", "16 个 10/100/1000Base-T 电口。与 S1218F 同格。"),
            ("光口", "不支持。"),
            ("外形尺寸", "294mm×179mm×44mm（宽×深×高）。"),
            ("重量", "≤1.4kg。与 S1218F 同格。"),
            ("功耗", "静态 7.8W。满负荷 ≤11W。与 S1218F 同格。"),
            ("散热", "自然散热。"),
        ],
    },
    "S1218F": {
        "downlink_ports": "16个10/100/1000Base-T电口",
        "uplink_ports": "2个1000Base-X SFP光口",
        "fields": [
            ("电口", "16 个 10/100/1000Base-T 电口。与 S1216 同格。"),
            ("光口", "2 个 1000Base-X SFP 光口。前面板图例将该光口标为 Uplink 口。"),
            ("外形尺寸", "440mm×173mm×44mm（宽×深×高）。与 S1224、S1224R、S1224F 同格。"),
            ("重量", "≤1.4kg。与 S1216 同格。"),
            ("功耗", "静态 7.8W。满负荷 ≤11W。与 S1216 同格。"),
            ("散热", "自然散热。"),
        ],
    },
    "S1224": {
        "downlink_ports": "24个10/100/1000Base-T电口",
        "fields": [
            ("电口", "24 个 10/100/1000Base-T 电口。与 S1224R、S1224F 同格。"),
            ("光口", "不支持。与 S1224R 同格。"),
            ("外形尺寸", "440mm×173mm×44mm（宽×深×高）。与 S1218F、S1224R、S1224F 同格。"),
            ("重量", "≤1.6kg。"),
            ("功耗", "静态 7.8W。满负荷 ≤16.5W。满负荷与 S1224R 同格。"),
            ("散热", "自然散热。"),
        ],
    },
    "S1224R": {
        "downlink_ports": "24个10/100/1000Base-T电口",
        "fields": [
            ("电口", "24 个 10/100/1000Base-T 电口。与 S1224、S1224F 同格。"),
            ("光口", "不支持。与 S1224 同格。"),
            ("外形尺寸", "440mm×173mm×44mm（宽×深×高）。与 S1218F、S1224、S1224F 同格。"),
            ("重量", "≤2.0kg。与 S1224F 同格。"),
            ("功耗", "静态 7.8W。满负荷 ≤16.5W。满负荷与 S1224 同格。"),
            ("散热", "自然散热。"),
        ],
    },
    "S1224F": {
        "downlink_ports": "24个10/100/1000Base-T电口",
        "uplink_ports": "2个1000Base-X SFP光口",
        "fields": [
            ("电口", "24 个 10/100/1000Base-T 电口。与 S1224、S1224R 同格。"),
            ("光口", "2 个 1000Base-X SFP 光口。前面板图例将该光口标为 Uplink 口。"),
            ("外形尺寸", "440mm×173mm×44mm（宽×深×高）。与 S1218F、S1224、S1224R 同格。"),
            ("重量", "≤2.0kg。与 S1224R 同格。"),
            ("功耗", "静态 7.8W。满负荷 ≤18W。"),
            ("散热", "自然散热。"),
        ],
    },
    "S1248": {
        "downlink_ports": "48个10/100/1000Base-T电口",
        "fields": [
            ("电口", "48 个 10/100/1000Base-T 电口。"),
            ("光口", "不支持。"),
            ("外形尺寸", "440mm×210mm×44mm（宽×深×高）。"),
            ("重量", "≤3.4kg。"),
            ("功耗", "静态 20W。满负荷 ≤32W。"),
            ("散热", "风扇散热。"),
        ],
    },
    "S1216-PWR": {
        "downlink_ports": "16个10/100/1000Base-T电口",
        "is_poe": True,
        "poe_power_w": 120.0,
        "fields": [
            ("电口", "16 个 10/100/1000Base-T 电口。与 S1218F-HPWR 同格。"),
            ("光口", "不支持。"),
            ("PoE", "支持。单端口最大 30W。PoE 供电总功率 120W。PoE Max 保护功率 100W～120W。"),
            ("外形尺寸", "330mm×173mm×44mm（宽×深×高）。"),
            ("重量", "≤3.4kg。与 S1218F-HPWR、S1226F-PWR、S1226F-HPWR 同格。"),
            ("功耗", "静态 15W。满负荷 ≤150W，其中包含 PoE 供电总功率 120W。"),
            ("散热", "风扇散热。"),
        ],
    },
    "S1226F-PWR": {
        "downlink_ports": "24个10/100/1000Base-T电口",
        "uplink_ports": "2个1000Base-X SFP光口",
        "is_poe": True,
        "poe_power_w": 225.0,
        "fields": [
            ("电口", "24 个 10/100/1000Base-T 电口。与 S1226F-HPWR 同格。"),
            ("光口", "2 个 1000Base-X SFP 光口。与 S1218F-HPWR、S1226F-HPWR 同格。"),
            ("PoE", "支持。单端口最大 30W。PoE 供电总功率 225W。PoE Max 保护功率 205W～225W，与 S1218F-HPWR 同列。"),
            ("外形尺寸", "440mm×210mm×44mm（宽×深×高）。与 S1218F-HPWR、S1226F-HPWR 同格。"),
            ("重量", "≤3.4kg。"),
            ("功耗", "静态 20W。满负荷 ≤255W，其中包含 PoE 供电总功率 225W。与 S1218F-HPWR 同格。"),
            ("散热", "风扇散热。"),
        ],
    },
    "S1226F-HPWR": {
        "downlink_ports": "24个10/100/1000Base-T电口",
        "uplink_ports": "2个1000Base-X SFP光口",
        "is_poe": True,
        "poe_power_w": 370.0,
        "fields": [
            ("电口", "24 个 10/100/1000Base-T 电口。与 S1226F-PWR 同格。"),
            ("光口", "2 个 1000Base-X SFP 光口。与 S1218F-HPWR、S1226F-PWR 同格。"),
            ("PoE", "支持。单端口最大 30W。PoE 供电总功率 370W。PoE Max 保护功率 350W～370W。"),
            ("外形尺寸", "440mm×210mm×44mm（宽×深×高）。与 S1218F-HPWR、S1226F-PWR 同格。"),
            ("重量", "≤3.4kg。"),
            ("功耗", "静态 20W。满负荷 ≤400W，其中包含 PoE 供电总功率 370W。满负荷与 S1252F-PWR 同格。"),
            ("散热", "风扇散热。"),
        ],
    },
    "S1252F-PWR": {
        "downlink_ports": "48个10/100/1000Base-T电口",
        "uplink_ports": "4个1000Base-X SFP光口",
        "is_poe": True,
        "poe_power_w": 370.0,
        "fields": [
            ("电口", "48 个 10/100/1000Base-T 电口。"),
            ("光口", "4 个 1000Base-X SFP 光口。"),
            ("PoE", "支持。单端口最大 30W。PoE 供电总功率 370W。PoE Max 保护功率 350W～370W。仅此型号有电口/PoE 指示灯转换键。"),
            ("外形尺寸", "440mm×350mm×44mm（宽×深×高）。"),
            ("重量", "≤5.0kg。"),
            ("功耗", "静态 30W。满负荷 ≤400W，其中包含 PoE 供电总功率 370W。满负荷与 S1226F-HPWR 同格。"),
            ("散热", "风扇散热。"),
        ],
    },
}

# 只补名称能对上手册简称的行。Quidway 与 S1218F-PWR 不在此列。
TARGETS = {
    "NET-09448": "S1216",
    "NET-09449": "S1216-PWR",
    "NET-09450": "S1216-PWR",
    "NET-09451": "S1218F",
    "NET-09452": "S1224",
    "NET-09453": "S1224F",
    "NET-09454": "S1224R",
    "NET-09455": "S1226F-HPWR",
    "NET-09456": "S1226F-PWR",
    "NET-09460": "S1248",
    "NET-09461": "S1252F-PWR",
    "NET-09771": "S1216",
    "NET-09774": "S1218F",
    "NET-09776": "S1224",
    "NET-09778": "S1224F",
    "NET-09782": "S1224R",
    "NET-09785": "S1248",
}


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def summary_for(spec: dict) -> str:
    bits = [value for name, value in spec["fields"] if name in ("电口", "光口", "PoE", "外形尺寸")]
    return "；".join(bits)


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        devices = {
            d.standard_id: d
            for d in db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.is_archived == False,
                NetworkDevice.standard_id.in_(list(TARGETS)),
            ).all()
        }
        missing = [sid for sid in TARGETS if sid not in devices]
        if missing:
            raise SystemExit(f"missing devices {missing}")
        ctx = load_network_context(db)
        before = {d.id: price_of(ctx, d) for d in devices.values()}
        created = []
        for sid, key in TARGETS.items():
            device = devices[sid]
            spec = MODELS[key]
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch=BATCH,
                    source="原厂快速入门",
                    manufacturer=MFR,
                    series=device.series,
                    model=device.model,
                    device_category="网络",
                    collection_result="已提取",
                    site="H3C官网",
                    page_url=PAGE_URL,
                    collect_date="2022-12-07",
                    channel_type="原厂快速入门",
                    channel_note="资料版本5W103，按技术规格表的合并单元格归属型号",
                    pdf_filename=PDF_REL,
                    field_count=0,
                    remark="H3C Mini S1200 快速入门。只补规格原文，未改模板和机架高度。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
                created.append(device.standard_id)
            existing = {
                (f.section, f.field_name)
                for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
            }
            order = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            rows = COMMON + spec["fields"] + [("手册存档", PDF_REL)]
            for name, value in rows:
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
            if not device.downlink_ports and spec.get("downlink_ports"):
                device.downlink_ports = spec["downlink_ports"]
            if not device.uplink_ports and spec.get("uplink_ports"):
                device.uplink_ports = spec["uplink_ports"]
            if spec.get("is_poe") and not device.is_poe:
                device.is_poe = True
            if device.poe_power_w is None and spec.get("poe_power_w") is not None:
                device.poe_power_w = spec["poe_power_w"]
            if not device.power_spec:
                device.power_spec = "100V～240V AC，50/60Hz"
            if not device.spec_summary or device.spec_summary.strip() == "形态:1U":
                device.spec_summary = summary_for(spec)
            if not device.spec_match_method:
                device.spec_match_method = "原厂手册/型号精确匹配"
            if device.verify_status in (None, "", "模型初算"):
                device.verify_status = "原厂手册已映射"
            if not device.source_level:
                device.source_level = "A"
            if not device.source_url:
                device.source_url = PAGE_URL
            if not device.evidence_file:
                device.evidence_file = PDF_REL
        ctx2 = load_network_context(db)
        changed = []
        for device in devices.values():
            db.flush()
            after = price_of(ctx2, device)
            if after != before[device.id]:
                changed.append((device.standard_id, device.model, before[device.id], after))
        print("created", created)
        print("price_changed", changed)
        if changed:
            raise SystemExit("price changed")
        audit = {
            "pdf": str(PDF_SRC),
            "targets": {sid: TARGETS[sid] for sid in TARGETS},
            "created": created,
            "prices": {d.standard_id: {"model": d.model, "price": before[d.id]} for d in devices.values()},
            "not_in_library": ["S1218F-HPWR"],
            "left_unchanged": ["QuidwayS1216", "QuidwayS1224", "S1218F-PWR", "S1200"],
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_Mini_S1200_quickstart_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

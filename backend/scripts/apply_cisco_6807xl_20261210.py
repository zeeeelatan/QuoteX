"""把 NET-14030（WS-C6807）校正为 Catalyst 6807-XL，并写入该机箱数据表上的规格。

只使用 Cisco Catalyst 6807-XL Data Sheet（datasheet-c78-728229）里写给这台机箱的数字。
业务槽位取 Number of Module Slots = 5，不把总槽位 7 或主控槽 2 写成业务槽。
11.4 Tbps 与 VSS 22.8 Tbps 同时保留在规格字段里，不写入单一交换容量。
电源描述不使用会触发双冗余加价的字样。不改 template_id，不改原价。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import requests
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.network_pricing.engine import load_network_context  # noqa: E402

URL = "https://www.cisco.com/c/en/us/products/collateral/switches/catalyst-6807-xl-switch/datasheet-c78-728229.html"
STANDARD_ID = "NET-14030"
OLD_MODEL = "WS-C6807"
NEW_MODEL = "Catalyst 6807-XL"
ALIAS = "WS-C6807"
EVIDENCE_REL = "html/cisco/NET-14030_Catalyst6807-XL_datasheet-c78-728229.html"
AUDIT_DIR = ROOT / "docs" / "数据纠偏记录"

SUMMARY = (
    "Cisco Catalyst 6807-XL 模块化交换机机箱，订货号 C6807-XL。"
    "总槽位 7，其中主控槽 2、业务模块槽 5。机架高度 10 RU，外形 44.3×44.1×46 cm（高×宽×深）。"
    "机箱系统带宽最高 11.4 Tbps，VSS 时最高 22.8 Tbps，两个数字都保留，不写入单一交换容量。"
    "每槽能力最高 440 Gbps；配 Supervisor Engine 6T 时每槽最高 160 Gbps。"
    "电源最多 4 个 3000W AC（C6800-XL-3KW-AC）。"
    "库内原型号 WS-C6807 保留为别名；该数据表订货表未列出 WS-C6807。"
)
POWER_SPEC = "AC 3000W (up to 4)"
FIELDS = [
    ("产品名称", "Cisco Catalyst 6807-XL Chassis"),
    ("订货号", "C6807-XL"),
    ("备件订货号", "C6807-XL="),
    ("槽位", "总槽位 7；主控引擎槽 2；业务模块槽 5"),
    ("机架高度", "10 RU"),
    ("外形尺寸", "17.45 × 17.37 × 18.1 in；44.3 × 44.1 × 46 cm（高×宽×深）"),
    ("重量", "仅机箱 62 lb；满配 185 lb"),
    ("系统带宽", "机箱最高 11.4 Tbps；配置为 VSS 时系统最高 22.8 Tbps"),
    ("每槽带宽", "机箱能力最高 440 Gbps；配 Supervisor Engine 6T 及最新线卡时每槽最高 160 Gbps"),
    ("电源", "AC 3000W，最多 4 个（C6800-XL-3KW-AC）；输入 100–240 VAC，数据表另列 -48 至 -60 VDC"),
    ("兼容主控", "C6800-SUP6T、C6800-SUP6T-XL、VS-S2T-10G、VS-S2T-10G-XL"),
    ("别名", "WS-C6807（库内原型号；本数据表订货表未列此订货号）"),
]


def save_evidence() -> str | None:
    dest = ROOT / "data" / "device_specs" / EVIDENCE_REL
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and "Number of Module Slots" in dest.read_text(encoding="utf-8"):
        return EVIDENCE_REL
    try:
        resp = requests.get(URL, timeout=40, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"官网页面未能下载，且本地没有规格摘录：{exc}") from exc
    if "Number of Module Slots" not in resp.text:
        raise RuntimeError("下载页未包含 6807-XL 数据表正文")
    dest.write_text(resp.text, encoding="utf-8")
    return EVIDENCE_REL


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        db.execute(text("ALTER TABLE network_device ADD COLUMN IF NOT EXISTS alias TEXT"))
        db.commit()
        device = (
            db.query(NetworkDevice)
            .filter(NetworkDevice.standard_id == STANDARD_ID, NetworkDevice.is_archived == False)
            .one()
        )
        if device.model != OLD_MODEL:
            raise SystemExit(f"{STANDARD_ID} 当前型号是 {device.model}，不是 {OLD_MODEL}")
        occupied = (
            db.query(NetworkDevice)
            .filter(
                NetworkDevice.model == NEW_MODEL,
                NetworkDevice.id != device.id,
                NetworkDevice.is_archived == False,
            )
            .all()
        )
        if occupied:
            raise SystemExit(f"型号 {NEW_MODEL} 已被 {[d.standard_id for d in occupied]} 占用")
        if any(k in POWER_SPEC.lower() for k in ("双", "冗余", "redundant", "dual", "1+1")):
            raise SystemExit("电源描述含双冗余触发词")

        ctx = load_network_context(db)
        before = ctx.compute_device(device)
        evidence = save_evidence()

        device.model = NEW_MODEL
        device.alias = ALIAS
        device.series = "Catalyst 6800"
        device.verified_subclass = device.verified_subclass or "模块化交换机"
        device.form_factor = "框式"
        device.rack_units = 10
        device.expansion_slots = 5
        device.power_spec = POWER_SPEC
        device.spec_summary = SUMMARY
        device.source_level = "A"
        device.source_url = URL
        device.evidence_file = evidence
        device.verify_status = "官网已核实"
        device.spec_match_method = "官网数据表精确匹配"

        product = DeviceSpecProduct(
            batch="网络型号矫正_20261210",
            source="Cisco官网数据表",
            product_code=STANDARD_ID,
            manufacturer=device.manufacturer,
            series=device.series,
            model=NEW_MODEL,
            device_category="网络设备",
            collection_result="已提取",
            site="cisco.com",
            page_url=URL,
            collect_date="2026-12-10",
            channel_type="官网数据表",
            pdf_filename=evidence,
            field_count=len(FIELDS),
            remark="库内原型号 WS-C6807 改为标准名 Catalyst 6807-XL，原名保留为别名。",
        )
        db.add(product)
        db.flush()
        for i, (name, value) in enumerate(FIELDS, start=1):
            db.add(DeviceSpecField(
                product_id=product.id,
                section="Catalyst 6807-XL 数据表",
                field_name=name,
                field_value=value,
                sort_order=i,
            ))
        device.spec_product_id = product.id

        db.flush()
        after_ctx = load_network_context(db)
        after = after_ctx.compute_device(device)
        report = {
            "standard_id": STANDARD_ID,
            "model": f"{OLD_MODEL} -> {NEW_MODEL}",
            "alias": ALIAS,
            "template_id": device.template_id,
            "expansion_slots": 5,
            "rack_units": 10,
            "switching_cap_gbps": None,
            "price": {
                "standard": [before["standard_price"], after["standard_price"]],
                "full": [before["full_price"], after["full_price"]],
            },
            "source_url": URL,
            "evidence_file": evidence,
            "spec_product_id": product.id,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        AUDIT_DIR.mkdir(parents=True, exist_ok=True)
        if args.apply:
            db.commit()
            path = AUDIT_DIR / f"cisco_6807xl_{stamp}.json"
            path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"applied {path}")
        else:
            db.rollback()
            path = AUDIT_DIR / f"cisco_6807xl_{stamp}_preview.json"
            path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"preview {path}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

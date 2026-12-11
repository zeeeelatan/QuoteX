"""把经销商页上的 C9410R-96U-BNDL-A 补进网络设备库。

套餐组成以该页规格表为准。机箱槽位、高度和每槽带宽以思科 Catalyst 9400 数据表里
C9410R 这一列为准。经销商页的 480 Gbps 是配 C9400X-SUP-2XL 的每槽上限，
本套餐主控是 C9400-SUP-1XL，思科表为 80 Gbps/槽，因此不写单一交换容量。
不把每槽 PoE 写成整机总功率，不把主控/线卡/电源另建成整机，不改模板。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.network_pricing.engine import load_network_context  # noqa: E402

RESELLER = "https://www.router-switch.com/c9410r-96u-bndl-a.html"
OFFICIAL = "https://www.cisco.com/c/en/us/products/collateral/switches/catalyst-9400-series-switches/nb-06-cat9400-ser-data-sheet-cte-en.html"
STANDARD_ID = "NET-13980"
MODEL = "C9410R-96U-BNDL-A"
EVIDENCE = "html/cisco/NET-13980_C9410R-96U-BNDL-A.html"
POWER = "8个电源仓；随附型号 C9400-PWR-3200AC"
SUMMARY = (
    "C9410R-96U-BNDL-A 为 Catalyst 9400 套餐。经销商规格表：机箱 C9410R，"
    "主控型号 C9400-SUP-1XL（未写数量；页内问答所称双主控未采用），"
    "线卡 2×C9400-LC-48U（各 48 个 10/100/1000 UPOE），"
    "电源型号 C9400-PWR-3200AC（未写数量），Network Advantage 与 Cisco DNA Advantage。"
    "思科机箱数据表：总槽位 10，业务线卡槽 8（槽 1–4、7–10），主控槽 2（槽 5、6），"
    "13 RU，外形 57.43×43.94×41.40 cm，含风扇框重量 65.0 lb。"
    "本套餐主控在 C9410R 上为每槽 80 Gbps；经销商页的 480 Gbps 是配 C9400X-SUP-2XL 的每槽上限，不写入交换容量。"
    "经销商页每槽 PoE 2880W 对应所配 UPOE 线卡；思科机箱表现行线卡每槽最大 4320W，不写入整机 PoE 总功率。"
)
FIELDS = [
    ("套餐组成", "机箱 C9410R；主控型号 C9400-SUP-1XL；线卡 2×C9400-LC-48U；电源型号 C9400-PWR-3200AC；Network Advantage；Cisco DNA Advantage"),
    ("业务线卡槽", "8（槽 1–4、7–10）"),
    ("主控槽", "2（槽 5、6）；规格表未写本套餐主控数量"),
    ("机架高度", "13 RU"),
    ("外形尺寸", "22.61 × 17.30 × 16.30 in；57.43 × 43.94 × 41.40 cm（高×宽×深）"),
    ("机箱重量", "含风扇框 65.0 lb（29.48 kg）"),
    ("随附端口", "2×C9400-LC-48U，共 96×10/100/1000 RJ-45 UPOE"),
    ("每槽带宽", "配 C9400-SUP-1XL 为 80 Gbps/槽；机箱配 C9400X-SUP-2XL 才到 480 Gbps/槽"),
    ("PoE", "随附线卡为 UPOE。经销商页写每槽 2880W；思科机箱表现行线卡每槽最大 4320W，机箱能力约 4800W/槽"),
    ("电源仓", "8 个；随附型号 C9400-PWR-3200AC，页内未写装机数量"),
    ("经销商页", RESELLER),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    evidence = ROOT / "data" / "device_specs" / EVIDENCE
    if "80 Gbps" not in evidence.read_text(encoding="utf-8"):
        raise SystemExit("本地证据摘录缺少主控每槽带宽")
    if any(k in POWER.lower() for k in ("双", "冗余", "redundant", "dual", "1+1")):
        raise SystemExit("电源描述含双冗余触发词")

    db = SessionLocal()
    try:
        device = (
            db.query(NetworkDevice)
            .filter(NetworkDevice.standard_id == STANDARD_ID, NetworkDevice.is_archived == False)
            .one()
        )
        if device.model != MODEL:
            raise SystemExit(f"{STANDARD_ID} 当前型号是 {device.model}")
        if device.spec_product_id or device.expansion_slots or device.rack_units:
            raise SystemExit("该行已有规格，未覆盖")
        ctx = load_network_context(db)
        before = ctx.compute_device(device)
        device.form_factor = "框式"
        device.rack_units = 13
        device.expansion_slots = 8
        device.downlink_ports = "随附 2×C9400-LC-48U，共 96×10/100/1000 UPOE（RJ-45）"
        device.is_poe = True
        device.power_spec = POWER
        device.verified_subclass = device.verified_subclass or "10槽套餐，含2块48口UPOE线卡"
        device.spec_summary = SUMMARY
        device.source_level = "B"
        device.source_url = OFFICIAL
        device.evidence_file = EVIDENCE
        device.verify_status = "官网部分核实"
        device.spec_match_method = "官网数据表精确匹配"
        product = DeviceSpecProduct(
            batch="网络型号补录_20261210",
            source="Cisco官网数据表+经销商规格表",
            product_code=STANDARD_ID,
            manufacturer=device.manufacturer,
            series=device.series,
            model=MODEL,
            device_category="网络设备",
            collection_result="已提取",
            site="cisco.com",
            page_url=OFFICIAL,
            collect_date="2026-12-10",
            channel_type="官网数据表",
            channel_note="套餐组成来自 router-switch.com 规格表",
            pdf_filename=EVIDENCE,
            field_count=len(FIELDS),
            remark="未采用经销商页 480 Gbps 与问答中的双主控。",
        )
        db.add(product)
        db.flush()
        for i, (name, value) in enumerate(FIELDS, start=1):
            db.add(DeviceSpecField(
                product_id=product.id, section="C9410R-96U-BNDL-A",
                field_name=name, field_value=value, sort_order=i,
            ))
        device.spec_product_id = product.id
        db.flush()
        after = load_network_context(db).compute_device(device)
        report = {
            "standard_id": STANDARD_ID,
            "model": MODEL,
            "template_id": device.template_id,
            "expansion_slots": 8,
            "rack_units": 13,
            "switching_cap_gbps": None,
            "poe_power_w": None,
            "price": {
                "standard": [before["standard_price"], after["standard_price"]],
                "full": [before["full_price"], after["full_price"]],
            },
            "source_url": OFFICIAL,
            "reseller_url": RESELLER,
            "spec_product_id": product.id,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        audit_dir = ROOT / "docs" / "数据纠偏记录"
        audit_dir.mkdir(parents=True, exist_ok=True)
        suffix = "" if args.apply else "_preview"
        path = audit_dir / f"cisco_c9410r_96u_bndl_{stamp}{suffix}.json"
        if args.apply:
            db.commit()
        else:
            db.rollback()
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(("applied " if args.apply else "preview ") + str(path))
    finally:
        db.close()


if __name__ == "__main__":
    main()

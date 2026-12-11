"""按《H3C MSG360系列多业务网关 安装指导》6W111 补录库内对应型号。

只追加安装指导原文，并填空着的展示字段。不改模板、机架高度、PoE 瓦数、
管理 AP 数和电源配置里会触发冗余电源的写法。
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

PDF_SRC = ROOT / "pilot/H3C MSG360系列多业务网关 安装指导-6W111-正文.pdf"
PDF_REL = "网络-新华三/H3C-MSG360-安装指导-6W111.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "安装指导6W111"

COMMON = [
    ("系列定位", "中小企业多业务网关。支持 PPPoE Client、NAT、多 WAN 口备份，以及应用统计、URL 过滤、带宽管理。集成 AC，可管理小贝系列 AP，但正文未给出管理 AP 数量。"),
    ("CONSOLE接口", "1个（9600bps～115200bps），波特率缺省 9600bps。"),
    ("内存", "1GB DDR3。"),
    ("电源", "额定电压范围：100V AC～240V AC；50/60Hz。"),
    ("RESET按钮", "按住 0～5 秒复位设备；按住 5 秒以上恢复出厂配置。"),
]

MODELS = {
    "MSG360-4": {
        "form_factor": "桌面",
        "downlink_ports": "4个100/1000BASE-T：LAN 1～LAN 4",
        "uplink_ports": "1个100/1000BASE-T：WAN",
        "fields": [
            ("GE接口", "前面板 5 个 100/1000BASE-T：WAN，LAN 1～LAN 4。规格表同为 5 个 GE 电口。"),
            ("USB接口", "正文未列 MSG360-4 的 USB。"),
            ("存储", "512M NandFlash。"),
            ("外形尺寸", "220mm × 145.5mm × 27mm（宽×深×高，不含脚垫）。未标 U，不写入机架高度。"),
            ("重量", "1.4kg。"),
            ("整机功耗", "2.9W～8.3W。"),
            ("安装方式", "安装流程只列工作台。系列均支持工作台；墙面安装仅 MSG360-10-LTE。"),
        ],
    },
    "MSG360-4-PWR": {
        "form_factor": "桌面",
        "downlink_ports": "4个100/1000BASE-T PoE+：LAN 1～LAN 4",
        "uplink_ports": "1个100/1000BASE-T：WAN",
        "is_poe": True,
        "fields": [
            ("GE接口", "WAN 为 100/1000BASE-T；LAN 1～LAN 4 为 100/1000BASE-T PoE+。规格表合计 5 个 GE 电口。"),
            ("PoE", "LAN 口为 PoE+。功耗 5.3W～10.7W（不含 PoE）。未给出 PoE 供电瓦数。"),
            ("USB接口", "USB2.0，用于数据读写。前面板另有 USB 接口。"),
            ("存储", "512M NandFlash。"),
            ("外形尺寸", "220mm × 145.5mm × 27mm（宽×深×高，不含脚垫）。未标 U，不写入机架高度。"),
            ("重量", "1.45kg。"),
            ("整机功耗", "5.3W～10.7W（不含 PoE）。"),
            ("安装方式", "安装流程只列工作台。"),
        ],
    },
    "MSG360-10": {
        "form_factor": "桌面",
        "fields": [
            ("GE接口", "前面板 5 个 100/1000BASE-T：LAN 1～LAN 4，WAN。规格表同为 5 个 GE 电口。未写 PoE。"),
            ("USB接口", "USB2.0，用于数据读写。前面板有 USB 接口和 SD 卡插槽。"),
            ("存储", "1GB NandFlash。"),
            ("外形尺寸", "220mm × 147mm × 28mm（宽×深×高，不含脚垫）。未标 U，不写入机架高度。"),
            ("重量", "0.9kg。与 MSG360-20 同重。"),
            ("整机功耗", "5.8W～9.2W。与 MSG360-20 同列。"),
            ("安装方式", "安装流程只列工作台。后面板有防盗锁孔和接地螺钉。"),
        ],
    },
    "MSG360-20": {
        "form_factor": "桌面",
        "downlink_ports": "4个100/1000BASE-T：LAN 1～LAN 4",
        "uplink_ports": "1个100/1000BASE-T：WAN",
        "fields": [
            ("GE接口", "与 MSG360-10 共用前面板：5 个 100/1000BASE-T，LAN 1～LAN 4 和 WAN。规格表同为 5 个 GE 电口。未写 PoE。"),
            ("USB接口", "USB2.0，用于数据读写。前面板有 USB 接口和 SD 卡插槽。"),
            ("存储", "1GB NandFlash。"),
            ("外形尺寸", "220mm × 147mm × 28mm（宽×深×高，不含脚垫）。未标 U，不写入机架高度。"),
            ("重量", "0.9kg。与 MSG360-10 同重。"),
            ("整机功耗", "5.8W～9.2W。与 MSG360-10 同列。"),
            ("安装方式", "安装流程只列工作台。后面板有防盗锁孔和接地螺钉。"),
        ],
    },
    "MSG360-10-PWR": {
        "fields": [
            ("GE接口", "LAN 1～LAN 10 为 100/1000BASE-T PoE+；WAN 11～WAN 12 为 100/1000BASE-T。规格表合计 12 个 GE 电口。"),
            ("PoE", "10 个 LAN 口为 PoE+。整机功耗 15.2W～33.5W（不含 PoE）。安装指导未给出 PoE 供电瓦数，不覆盖已有 196W。"),
            ("USB接口", "USB2.0，用于数据读写。"),
            ("存储", "512M NandFlash。"),
            ("外形尺寸", "440mm × 260mm × 43.6mm（宽×深×高，不含脚垫）。正文写毫米，未写 U。"),
            ("重量", "3.6kg。"),
            ("整机功耗", "15.2W～33.5W（不含 PoE）。"),
            ("安装方式", "工作台或 19 英寸机柜。"),
        ],
    },
    "MSG360-40": {
        "fields": [
            ("GE接口", "前面板 8 个 100/1000BASE-T：WAN 1～WAN 2，LAN 1～LAN 6。规格表同为 8 个 GE 电口。未写 PoE。"),
            ("USB接口", "USB2.0，用于数据读写。前面板有 USB 接口和 SD 卡插槽。"),
            ("存储", "1GB NandFlash。"),
            ("外形尺寸", "330mm × 230mm × 43.6mm（宽×深×高，不含脚垫）。正文写毫米，未写 U。"),
            ("重量", "2kg。"),
            ("整机功耗", "20W～32W。"),
            ("安装方式", "工作台或 19 英寸机柜。后面板为电源插头、接地螺钉、防盗锁孔。"),
        ],
    },
}


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def summary_for(model: str, spec: dict) -> str:
    bits = [f"{name}：{value}" for name, value in spec["fields"] if name in ("GE接口", "外形尺寸", "重量", "整机功耗", "安装方式")]
    return "；".join(bits)


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        devices = {
            d.model: d
            for d in db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.is_archived == False,
                NetworkDevice.model.in_(list(MODELS)),
            ).all()
        }
        missing = [m for m in MODELS if m not in devices]
        if missing:
            raise SystemExit(f"missing devices {missing}")
        ctx = load_network_context(db)
        before = {d.id: price_of(ctx, d) for d in devices.values()}
        for model, spec in MODELS.items():
            device = devices[model]
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                raise SystemExit(f"{model} has no spec to append")
            existing = {
                (f.section, f.field_name)
                for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
            }
            start = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            order = start
            for name, value in COMMON + spec["fields"]:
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
            if not device.form_factor and spec.get("form_factor"):
                device.form_factor = spec["form_factor"]
            if not device.downlink_ports and spec.get("downlink_ports"):
                device.downlink_ports = spec["downlink_ports"]
            if not device.uplink_ports and spec.get("uplink_ports"):
                device.uplink_ports = spec["uplink_ports"]
            if spec.get("is_poe") and not device.is_poe:
                device.is_poe = True
            if not device.power_spec:
                device.power_spec = "100V AC～240V AC；50/60Hz"
            thin = not device.spec_summary or device.spec_summary.strip() in {"电源:100V AC~240V AC", "电源:100V AC～240V AC"}
            if not device.spec_summary or thin or device.spec_summary.startswith("PoE:GE接口"):
                device.spec_summary = summary_for(model, spec)
        ctx2 = load_network_context(db)
        changed = []
        for device in devices.values():
            db.flush()
            after = price_of(ctx2, device)
            if after != before[device.id]:
                changed.append((device.standard_id, device.model, before[device.id], after))
        print("price_changed", changed)
        if changed:
            raise SystemExit("price changed")
        audit = {
            "pdf": str(PDF_SRC),
            "models": list(MODELS),
            "prices": {d.standard_id: before[d.id] for d in devices.values()},
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_MSG360_install_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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

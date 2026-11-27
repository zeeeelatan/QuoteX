"""清华同方 TF-R618 收成超强 R618 的别名（人工核对 1960，2026-11-24）。

库内没有单独的超强 R618。标准名称改为超强 R618，TF-R618 保留为别名。
公开规格已是 1U、2 路、24 槽、10 盘，这些不改。
页面只写至强可扩展，未写第一代或第二代，代际维持 CL。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_chaoqiang_r618_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.lenovo_framework import normalize_alias  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.config_parser import ModelIndex  # noqa: E402

DEVICE_ID = 1960
SPEC_ID = 1883
INVENTORY_ID = 5767194
FRAME_ID = 11542
MFR = "清华同方/THTF"
OLD_MODEL = "TF-R618"
NEW_MODEL = "超强 R618"
PAGE = "http://www.81it.com/2020/0831/8806.html"
DEVICE_ALIASES = (OLD_MODEL, "超强R618")
RAW_ALIASES = (
    "TF-R618",
    "超强 R618",
    "超强R618",
    "同方超强R618",
    "清华同方 TF-R618",
    "清华同方 超强 R618",
)
FIELDS = (
    ("形态", "1U 双路机架服务器"),
    ("处理器", "支持2颗英特尔至强可扩展处理器，最高205W"),
    ("内存", "24个DDR4内存插槽，最大3TB（需128GB内存条）"),
    ("硬盘", "支持4个3.5英寸或10个2.5英寸热插拔SAS/SATA，或10个2.5英寸NVMe"),
    ("扩展", "简介写4个PCIe。后文写最多5个PCIe，其中2个标准槽"),
    ("电源", "可选550W/800W/1300W/1600W，80PLUS白金，支持交流或直流"),
)
NOTE = (
    "2026-11-24 用户确认 TF-R618 改为超强 R618 的别名。"
    "公开规格与原记录一致，路数、槽数、盘位、高度和代际未改"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"id {DEVICE_ID} 不是清华同方 TF-R618，未改")
        if (
            device.template_id != "T-1U2S-D4"
            or device.generation != "CL"
            or device.cpu_sockets != 2
            or device.memory_slots != 24
            or device.max_drives != 10
            or device.rack_units != 1
            or device.tier != "标准"
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 TF-R618，未改")
        taken = (
            db.query(DeviceSpecProduct)
            .filter(DeviceSpecProduct.model == NEW_MODEL, DeviceSpecProduct.id != SPEC_ID)
            .first()
        )
        if taken is not None:
            raise SystemExit(f"规格型号 {NEW_MODEL} 已被 id {taken.id} 占用，未改")
        inv = db.get(DeviceInventory, INVENTORY_ID)
        if inv is None or inv.manufacturer != MFR or inv.model_number not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 TF-R618，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 TF-R618，未改")
        clash = (
            db.query(LenovoFrameworkModel)
            .filter(
                LenovoFrameworkModel.device_category == frame.device_category,
                LenovoFrameworkModel.brand == MFR,
                LenovoFrameworkModel.model == NEW_MODEL,
                LenovoFrameworkModel.id != FRAME_ID,
            )
            .first()
        )
        if clash is not None:
            raise SystemExit(f"匹配表已有 {NEW_MODEL}（id {clash.id}），未改")
        other = (
            db.query(ServerDevice)
            .filter(ServerDevice.model == NEW_MODEL, ServerDevice.id != DEVICE_ID)
            .first()
        )
        if other is not None:
            raise SystemExit(f"定价库已有 {NEW_MODEL}（id {other.id}），未改")

        before = build_context(db).compute_device(device).get("reference_price")
        if device.model != NEW_MODEL:
            print(f"{DEVICE_ID} 型号 {device.model}→{NEW_MODEL}")
            device.model = NEW_MODEL
        else:
            print(f"{DEVICE_ID} 型号已是 {NEW_MODEL}")
        names = _aliases(device.alias)
        added = [name for name in DEVICE_ALIASES if name not in names]
        if added:
            device.alias = "；".join(names + added)
            print(f"{DEVICE_ID} 别名增加：{'；'.join(added)}")
        else:
            print(f"{DEVICE_ID} 别名已含 TF-R618")
        device.official_definition = "1U 机架服务器"
        device.generation_basis = "补采核实"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        if spec.model != NEW_MODEL:
            print(f"规格 {SPEC_ID} 型号 {spec.model}→{NEW_MODEL}")
            spec.model = NEW_MODEL
        spec.page_url = PAGE
        spec.site = "www.81it.com"
        spec.channel_type = "媒体"
        spec.collection_result = "已提取"
        spec.collect_date = "2026-11-24"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).all()}
        new_fields = 0
        for order, (name, value) in enumerate(FIELDS, 1):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=order))
            new_fields += 1
        if new_fields:
            print(f"规格 {SPEC_ID} 写入字段 {new_fields} 个")
        else:
            print(f"规格 {SPEC_ID} 字段已在")
        spec.field_count = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).count() + new_fields
        if inv.model_number != NEW_MODEL:
            print(f"设备库 {INVENTORY_ID} 型号 {inv.model_number}→{NEW_MODEL}")
            inv.model_number = NEW_MODEL
        if frame.model != NEW_MODEL:
            print(f"匹配表 {FRAME_ID} 型号 {frame.model}→{NEW_MODEL}")
            frame.model = NEW_MODEL
        wanted = []
        for raw in RAW_ALIASES:
            key = normalize_alias(raw)
            if key and key not in wanted:
                wanted.append(key)
        current = list(frame.aliases or [])
        missing = [key for key in wanted if key not in current]
        for key in missing:
            occupied = (
                db.query(LenovoFrameworkModel)
                .filter(
                    LenovoFrameworkModel.device_category == frame.device_category,
                    LenovoFrameworkModel.id != FRAME_ID,
                    LenovoFrameworkModel.aliases.contains([key]),
                )
                .first()
            )
            if occupied is not None:
                raise SystemExit(f"匹配表 {occupied.id} 已占用别名 {key}，未改")
        if missing:
            frame.aliases = current + missing
            print(f"匹配表 {FRAME_ID} 别名增加 {len(missing)} 条")
        db.flush()
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        old_hit, old_how = index.match(OLD_MODEL)
        new_hit, new_how = index.match(NEW_MODEL)
        if old_hit != DEVICE_ID or old_how != "别名" or new_hit != DEVICE_ID or new_how != "型号":
            raise SystemExit(f"匹配结果 TF-R618={old_hit}/{old_how}，超强 R618={new_hit}/{new_how}，未改")
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-5218R" and after.get("cpu_qty") == 2
        if price != 72200 or not cpu_ok or device.generation != "CL":
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')}，代际 {device.generation}，未改"
            )
        print(
            f"参考价 {before} → {price}；CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}"
        )
        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

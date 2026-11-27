"""新华三 B5800 G5 保留并改名为 B5800 G5 HDM（人工核对 1429，2026-11-24）。

用户指定的页面是 HDM 固件下载页，标题为 B5800 G5 HDM（2023/9/16），
版本 3.39，说明该软件用于 B5800 G5 服务器的 HDM 版本升级。
页面没有机箱分项，路数、内存槽、盘位、高度、代际、模板和档次不改。
原名 B5800 G5 保留为别名。B5800 G3 不改。不删报价历史。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/rename_b5800_g5_hdm_20261124.py [--apply]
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
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment, ServerDeviceImage  # noqa: E402
from app.routers.lenovo_framework import normalize_alias  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.config_parser import ModelIndex  # noqa: E402

MFR = "新华三/H3C"
OLD = "B5800 G5"
NEW = "B5800 G5 HDM"
DEVICE_ID = 1429
STANDARD_ID = "HC-H0007"
INVENTORY_ID = 5775719
FRAME_ID = 16899
SPEC_ID = 3084
PAGE = "https://www.h3c.com/cn/BizPortal/DownLoadAccessory/AccessoryDetail.aspx?ID=8f6db7cf-9f29-44bb-a857-8a2fe3deda22"
FIELDS = (
    ("名称", "B5800 G5 HDM（2023/9/16）"),
    ("类型", "固件-HDM"),
    ("版本", "3.39"),
    ("用途", "该软件用于B5800 G5服务器的HDM版本升级"),
)
RAW_ALIASES = (
    "B5800 G5",
    "H3C B5800 G5",
    "新华三 B5800 G5",
)
NOTE = (
    "2026-11-24 用户确认保留并改名为 B5800 G5 HDM。"
    "来源是 HDM 固件下载页，不是机箱规格页，路数、内存槽、盘位、高度、代际和模板未改。"
    "原名 B5800 G5 保留为别名"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def _same_box(device) -> bool:
    return (
        device.template_id == "T-BL-2S-D4"
        and device.generation == "ICX"
        and device.generation_basis == "补采核实"
        and device.cpu_sockets == 2
        and device.memory_slots == 24
        and device.max_drives is None
        and device.rack_units == 2
        and device.tier == "标准"
        and device.machine_class == "主流机架(1-2路)"
        and device.spec_product_id == SPEC_ID
        and device.original_price == 67000
    )


def _keep_g3(db) -> None:
    row = db.get(ServerDevice, 1428)
    if row is None or row.manufacturer != MFR or row.model != "B5800 G3" or row.standard_id != "HC-H0006":
        raise SystemExit("B5800 G3（1428）不在，未改")
    if row.generation != "CL" or row.max_drives != 14 or row.spec_product_id != 3083:
        raise SystemExit("B5800 G3 规格被误改，未改")
    spec = db.get(DeviceSpecProduct, 3083)
    if spec is None or spec.model != "B5800 G3" or (spec.field_count or 0) < 16:
        raise SystemExit("B5800 G3 规格字段不足，未改")
    inventory = db.get(DeviceInventory, 5775718)
    frame = db.get(LenovoFrameworkModel, 16898)
    if inventory is None or (inventory.model_number or "").strip() != "B5800 G3":
        raise SystemExit("设备库 B5800 G3 不在，未改")
    if frame is None or frame.model != "B5800 G3":
        raise SystemExit("匹配表 B5800 G3 不在，未改")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.standard_id != STANDARD_ID:
            raise SystemExit(f"id {DEVICE_ID} 不是新华三 B5800 G5，未改")
        if device.model not in (OLD, NEW):
            raise SystemExit(f"id {DEVICE_ID} 型号是 {device.model}，未改")
        if not _same_box(device):
            raise SystemExit("B5800 G5 的机箱字段已变，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if inventory is None or (inventory.manufacturer or "").strip() != MFR or (inventory.model_number or "").strip() not in (OLD, NEW):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 B5800 G5，未改")
        if spec is None or (spec.manufacturer or "").strip() != MFR or (spec.model or "").strip() not in (OLD, NEW):
            raise SystemExit(f"规格 {SPEC_ID} 不是 B5800 G5，未改")
        if frame is None or frame.brand != MFR or frame.model not in (OLD, NEW) or frame.device_category != "服务器":
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 B5800 G5，未改")
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
        clash = db.query(ServerDevice).filter(
            ServerDevice.manufacturer == MFR,
            ServerDevice.model == NEW,
            ServerDevice.id != DEVICE_ID,
        ).count()
        if clash:
            raise SystemExit(f"已有其他 {NEW}，未改")
        _keep_g3(db)

        if device.model != NEW:
            device.model = NEW
            print(f"定价库 {DEVICE_ID} 改名为 {NEW}")
        else:
            print(f"定价库 {DEVICE_ID} 已是 {NEW}")
        names = _aliases(device.alias)
        if OLD not in names:
            device.alias = "；".join(names + [OLD])
            print(f"别名增加：{OLD}")
        device.correction_note = _append(device.correction_note, NOTE)
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.source_url = PAGE
        device.official_definition = "固件-HDM 3.39，用于B5800 G5服务器的HDM版本升级"
        inventory.model_number = NEW
        frame.model = NEW
        spec.model = NEW
        spec.collection_result = "已提取"
        spec.site = "www.h3c.com"
        spec.page_url = PAGE
        spec.collect_date = "2026-11-24"
        spec.channel_type = "官网"
        spec.channel_note = "固件下载页，版本 3.39，日期 2023/9/16。页面没有机箱分项"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID)}
        added = 0
        for order, (name, value) in enumerate(FIELDS, 1):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=order))
            added += 1
        spec.field_count = len(existing) + added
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
                    LenovoFrameworkModel.device_category == "服务器",
                    LenovoFrameworkModel.id != FRAME_ID,
                    LenovoFrameworkModel.aliases.contains([key]),
                )
                .first()
            )
            if occupied is not None:
                raise SystemExit(f"匹配表 {occupied.id}（{occupied.model}）已占用别名 {key}，未改")
        if missing:
            frame.aliases = current + missing
            print(f"报价匹配别名增加 {len(missing)} 条")
        if not _same_box(device):
            raise SystemExit("改名时改动了机箱字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if priced.get("reference_price") != 74900 or priced.get("cpu_pn") != "CPU-5318Y" or priced.get("cpu_qty") != 2:
            raise SystemExit(
                f"计价变成 {priced.get('reference_price')} / {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改"
            )
        _keep_g3(db)
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        new_hit, new_how = index.match(NEW)
        old_hit, old_how = index.match(OLD)
        g3_hit, g3_how = index.match("B5800 G3")
        if new_hit != DEVICE_ID or new_how != "型号" or old_hit != DEVICE_ID or old_how != "别名":
            raise SystemExit(f"匹配结果 {NEW}={new_hit}/{new_how}，{OLD}={old_hit}/{old_how}，未改")
        if g3_hit != 1428 or g3_how != "型号":
            raise SystemExit(f"B5800 G3 匹配变成 {g3_hit}/{g3_how}，未改")
        print(f"规格字段 {spec.field_count} 个；参考价仍为 {priced.get('reference_price')}")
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

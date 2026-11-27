"""宝德 PR-2720G(GS2012RG) 按经销商页改名为 PR2720G（人工核对 748，2026-11-24）。

页面 http://www.dshtjt.com/index.php/td-2-132-474 标题为宝德自强双路云服务器 PR2720G。
按页面写入：2U，最多 2 颗至强 E5-2600 v4，24 个 DDR4 槽，
热插拔盘位取 26 个 2.5 英寸这一档，不把互斥配置相加。
库内 E5-2600 v4 仍用代际 HSW，档次维持入门。原型号保留为别名。
PR-2720TP、PR-2720TW 不改。不删报价历史。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/rename_pr2720g_20261124.py [--apply]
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

MFR = "宝德/PowerLeader"
OLD = "PR-2720G(GS2012RG)"
NEW = "PR2720G"
DEVICE_ID = 748
STANDARD_ID = "POWE-H0079"
INVENTORY_ID = 5782085
FRAME_ID = 19439
SPEC_ID = 1384
PAGE = "http://www.dshtjt.com/index.php/td-2-132-474"
FIELDS = (
    ("形态", "2U 机架"),
    ("处理器", "最多 2 颗 22 核英特尔至强 E5-2600 v4 系列"),
    ("内存", "24 个 DIMM 槽，最大 1.5TB 2400MHz DDR4"),
    (
        "硬盘",
        "最多 12 个 3.5 英寸加 2 个 2.5 英寸热插拔，或 26 个 2.5 英寸热插拔；"
        "可内置 2 个 2.5 英寸非热插拔。选择 SAS 需要选配 SAS 扩展套件。"
        "盘位按 26 个 2.5 英寸热插拔记录，未把互斥配置相加",
    ),
    ("扩展", "默认 6 个扩展槽，可选增至 8 个。板载 2 个千兆数据网口，1 个 1000M 远程管理网口"),
    ("电源", "可选 1+1 全冗余"),
)
RAW_ALIASES = (
    "PR2720G",
    "PR-2720G",
    "PR-2720G(GS2012RG)",
    "宝德 PR2720G",
    "宝德自强双路云服务器PR2720G",
)
NOTE = (
    "2026-11-24 按鼎盛华天页面改为 PR2720G。"
    "内存槽空→24，盘位 9→26。代际维持 HSW，档次维持入门。"
    "原型号 PR-2720G(GS2012RG) 保留为别名"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def _keep(db) -> None:
    tp = db.get(ServerDevice, 749)
    tw = db.get(ServerDevice, 750)
    if tp is None or tp.model != "PR-2720TP(GS2022HP)" or tp.generation != "CL":
        raise SystemExit("PR-2720TP（749）不在，未改")
    if tw is None or tw.model != "PR-2720TW" or tw.generation != "ICX":
        raise SystemExit("PR-2720TW（750）不在，未改")
    for spec_id, minimum, label in ((1386, 11, "PR-2720TP"), (1387, 10, "PR-2720TW")):
        spec = db.get(DeviceSpecProduct, spec_id)
        if spec is None or (spec.field_count or 0) < minimum:
            raise SystemExit(f"{label} 规格字段不足，未改")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.standard_id != STANDARD_ID:
            raise SystemExit(f"id {DEVICE_ID} 不是宝德 PR-2720G(GS2012RG)，未改")
        if device.model not in (OLD, NEW):
            raise SystemExit(f"id {DEVICE_ID} 型号是 {device.model}，未改")
        if (
            device.template_id != "T-R2-2S-D4"
            or device.generation != "HSW"
            or device.cpu_sockets != 2
            or device.memory_slots not in (None, 24)
            or device.max_drives not in (9, 26)
            or device.rack_units != 2
            or device.tier != "入门"
            or device.spec_product_id != SPEC_ID
        ):
            raise SystemExit("PR-2720G 机箱字段已变，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if inventory is None or (inventory.manufacturer or "").strip() != MFR or (inventory.model_number or "").strip() not in (OLD, NEW):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是该型号，未改")
        if spec is None or (spec.manufacturer or "").strip() != MFR or (spec.model or "").strip() not in (OLD, NEW):
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")
        if frame is None or frame.brand != MFR or frame.model not in (OLD, NEW) or frame.device_category != "服务器":
            raise SystemExit(f"匹配表 {FRAME_ID} 不是该型号，未改")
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
        _keep(db)

        device.model = NEW
        names = _aliases(device.alias)
        for extra in (OLD, "PR-2720G"):
            if extra not in names:
                names.append(extra)
        device.alias = "；".join(names)
        device.memory_slots = 24
        device.max_drives = 26
        device.generation_basis = "规格处理器"
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.source_url = PAGE
        device.official_definition = "2U 双路机架，最多 2 颗至强 E5-2600 v4，24 个 DDR4 槽"
        device.correction_note = _append(device.correction_note, NOTE)
        inventory.model_number = NEW
        frame.model = NEW
        spec.model = NEW
        spec.collection_result = "已提取"
        spec.site = "www.dshtjt.com"
        spec.page_url = PAGE
        spec.collect_date = "2026-11-24"
        spec.channel_type = "经销商"
        spec.channel_note = "页面标题为宝德自强双路云服务器PR2720G。盘位取 26 个 2.5 英寸热插拔，未把互斥配置相加"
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
        db.flush()
        priced = build_context(db).compute_device(device)
        if priced.get("reference_price") != 67100 or priced.get("cpu_pn") != "CPU-E5-2603V4" or priced.get("cpu_qty") != 2:
            raise SystemExit(f"计价 CPU 变成 {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改")
        if device.memory_slots != 24 or device.max_drives != 26 or device.generation != "HSW" or device.tier != "入门":
            raise SystemExit("机箱字段未按页面落上，未改")
        _keep(db)
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        for text, how in ((NEW, "型号"), (OLD, "别名"), ("PR-2720G", "别名")):
            hit, got = index.match(text)
            if hit != DEVICE_ID or got != how:
                raise SystemExit(f"匹配结果 {text}={hit}/{got}，未改")
        if index.match("PR-2720TP(GS2022HP)") != (749, "型号") or index.match("PR-2720TW") != (750, "型号"):
            raise SystemExit("邻型号匹配被误改，未改")
        print(
            f"宝德 {NEW}：内存槽 24，盘位 26，规格字段 {spec.field_count} 个；"
            f"参考价 {priced.get('reference_price')}，{priced.get('cpu_pn')} × {priced.get('cpu_qty')} @ {priced.get('cpu_unit_price')}"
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

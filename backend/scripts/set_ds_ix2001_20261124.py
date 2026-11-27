"""海康威视 DS1X2001-A3U/X 改为官网型号 DS-IX2001-A3U/X（人工核对 1929，2026-11-24）。

用户确认：标准名称改为 DS-IX2001-A3U/X，高度改为 2U，代际依据改为已核实。
官网标配 1 颗至强 Gold 6230（Cascade Lake），机箱高 86.8mm。
路数、内存槽、盘位、模板和类别不改。标配内存和硬盘不写入槽数、盘位。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_ds_ix2001_20261124.py [--apply]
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
from app.server_pricing.cpu_generation import classify_text  # noqa: E402

DEVICE_ID = 1929
SPEC_ID = 1735
INVENTORY_ID = 5758113
FRAME_ID = 5669
MFR = "海康威视/HIKVISION"
OLD_MODEL = "DS1X2001-A3U/X"
NEW_MODEL = "DS-IX2001-A3U/X"
PAGE = "https://www.hikvision.com/en/products/IP-Products/Data-Center/DeepinMind-Server/ds-ix2001-a3u-x/"
CPU_TEXT = "标配 Intel Xeon Gold 6230 × 1"
RAW_ALIASES = (
    "DS1X2001-A3U/X",
    "DS-IX2001-A3U/X",
    "海康威视 DS-IX2001-A3U/X",
    "海康威视 DS1X2001-A3U/X",
    "HIKVISION DS-IX2001-A3U/X",
)
FIELDS = (
    ("形态", "2U 智能融合服务器。机箱 715.5mm × 482mm × 86.8mm"),
    ("处理器", CPU_TEXT),
    ("内存", "标配 128GB。页面未给出内存插槽数量"),
    ("GPU", "NVIDIA Tesla T4 × 1"),
    ("硬盘", "标配 240GB M.2 × 1 + 480GB SSD × 2 + 8TB SATA × 3。页面未给出最大盘位"),
    ("网口", "千兆自适应 × 4"),
    ("电源", "热插拔 1+1 冗余"),
)
NOTE = (
    "2026-11-24 用户确认按官网改为 DS-IX2001-A3U/X，高度改为 2U，代际 CL 依据改为规格处理器。"
    "路数、内存槽、盘位、模板和类别未改"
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
    gen, _evidence, strong = classify_text(CPU_TEXT)
    if gen != "CL" or not strong:
        raise SystemExit(f"Gold 6230 未判为 CL 强依据（{gen}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"id {DEVICE_ID} 不是海康威视 DS1X2001-A3U/X，未改")
        if (
            device.template_id != "T-1U2S-D4"
            or device.generation != "CL"
            or device.cpu_sockets != 2
            or device.memory_slots != 24
            or device.max_drives != 10
            or device.tier != "标准"
            or device.machine_class != "主流机架(1-2路)"
            or device.rack_units not in (1, 2)
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格或类别已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")
        taken = (
            db.query(DeviceSpecProduct)
            .filter(DeviceSpecProduct.model == NEW_MODEL, DeviceSpecProduct.id != SPEC_ID)
            .first()
        )
        if taken is not None:
            raise SystemExit(f"规格型号 {NEW_MODEL} 已被 id {taken.id} 占用，未改")
        inv = db.get(DeviceInventory, INVENTORY_ID)
        if inv is None or inv.manufacturer != MFR or inv.model_number not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是该型号，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是该型号，未改")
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
        if OLD_MODEL not in names:
            device.alias = "；".join(names + [OLD_MODEL])
            print(f"{DEVICE_ID} 别名增加：{OLD_MODEL}")
        else:
            print(f"{DEVICE_ID} 别名已含旧型号")
        device.rack_units = 2
        device.official_definition = "2U 智能融合服务器"
        device.generation_basis = "规格处理器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        if spec.model != NEW_MODEL:
            print(f"规格 {SPEC_ID} 型号 {spec.model}→{NEW_MODEL}")
            spec.model = NEW_MODEL
        spec.page_url = PAGE
        spec.site = "www.hikvision.com"
        spec.channel_type = "官网"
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
        rows = db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all()
        hit, how = ModelIndex(rows).match(NEW_MODEL)
        if hit != DEVICE_ID or how != "型号":
            raise SystemExit(f"匹配结果 {NEW_MODEL}={hit}/{how}，未改")
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-5218R" and after.get("cpu_qty") == 2
        if price != 72200 or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}，未改"
            )
        if device.cpu_sockets != 2 or device.memory_slots != 24 or device.max_drives != 10:
            raise SystemExit("路数、槽数或盘位被改动，未改")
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

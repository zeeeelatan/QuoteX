"""浪潮 NP3000 收成 NP3020 G7 的别名，并按官网改规格（人工核对 1846，2026-11-24）。

用户确认 NP3000 是系列名。库内没有单独的 NP3020 G7。
标准名称改为 NP3020 G7，NP3000 保留为别名。
官网：1 颗至强 E（Tatlow）或奔腾，4 条 DDR4，4 个 3.5/2.5 寸盘，塔式。
M.2 不计入盘位。不改 NP3020、NP3020M2/M3/M4/M5。
计价仍用单路至强 E 标准件，不新增 E-2300 键。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_np3020_g7_20261124.py [--apply]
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

DEVICE_ID = 1846
SPEC_ID = 2750
INVENTORY_ID = 5763829
FRAME_ID = 9501
MFR = "浪潮/Inspur"
OLD_MODEL = "NP3000"
NEW_MODEL = "NP3020 G7"
PAGE = "https://www.ieisystem.com/product/server/11946.html"
DEVICE_ALIASES = (OLD_MODEL, "NP3020G7")
RAW_ALIASES = (
    "NP3000",
    "NP3020 G7",
    "NP3020G7",
    "浪潮 NP3000",
    "浪潮 NP3020 G7",
    "浪潮/Inspur NP3000",
    "英信 NP3020 G7",
)
FIELDS = (
    ("形态", "入门级单路塔式。机箱180mm（宽）×416mm（高）×454.6mm（深）"),
    ("处理器", "支持1颗英特尔至强 E系列（Tatlow platform）或奔腾系列处理器，最高8核，三级缓存16MB，TDP 95W"),
    ("芯片组", "英特尔 C252"),
    ("内存", "4个DDR4-3200内存插槽，单条最大32GB，最大容量128GB"),
    ("硬盘", "支持4块3.5英寸或4块2.5英寸SAS/SATA硬盘，或4块2.5英寸SATA SSD。另支持1块SATA/PCIe M.2"),
    ("电源", "支持300W/500W单电源，或500W 1+1冗余"),
)
NOTE = (
    "2026-11-24 用户确认 NP3000 为系列名，标准名称改为 NP3020 G7，NP3000 保留为别名。"
    "按官网改为单路塔式、至强 E、4槽、4盘。不改 NP3020 及 M2/M3/M4/M5"
)
KEEP = (
    (1847, "NP3020"),
    (1848, "NP NP3020M2"),
    (1849, "NP NP3020M3"),
    (1850, "NP NP3020M4"),
    (1851, "NP NP3020M5"),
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
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} NP3000，未改")
        if device.memory_slots != 4 or device.tier != "标准":
            raise SystemExit(f"id {DEVICE_ID} 槽数或档次已变，未改")
        if device.template_id not in ("T-1U2S-D4", "T-TW-1SE-D4") or device.generation not in ("CL", "E"):
            raise SystemExit(f"id {DEVICE_ID} 模板或代际已变，未改")
        if device.cpu_sockets not in (2, 1) or device.max_drives not in (8, 4):
            raise SystemExit(f"id {DEVICE_ID} 路数或盘位已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 NP3000，未改")
        taken = (
            db.query(DeviceSpecProduct)
            .filter(DeviceSpecProduct.model == NEW_MODEL, DeviceSpecProduct.id != SPEC_ID)
            .first()
        )
        if taken is not None:
            raise SystemExit(f"规格型号 {NEW_MODEL} 已被 id {taken.id} 占用，未改")
        inv = db.get(DeviceInventory, INVENTORY_ID)
        if inv is None or inv.manufacturer != MFR or inv.model_number not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 NP3000，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 NP3000，未改")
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
        for device_id, model in KEEP:
            row = db.get(ServerDevice, device_id)
            if row is None or row.manufacturer != MFR or row.model != model:
                raise SystemExit(f"应保留的 id {device_id} {model} 不在，未改")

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
            print(f"{DEVICE_ID} 别名已含 NP3000")
        device.template_id = "T-TW-1SE-D4"
        device.generation = "E"
        device.generation_basis = "补采核实"
        device.cpu_sockets = 1
        device.max_drives = 4
        device.machine_class = "塔式"
        device.official_definition = "入门单路塔式服务器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        if spec.model != NEW_MODEL:
            print(f"规格 {SPEC_ID} 型号 {spec.model}→{NEW_MODEL}")
            spec.model = NEW_MODEL
        spec.page_url = PAGE
        spec.site = "www.ieisystem.com"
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
        index = ModelIndex(rows)
        hit, how = index.match("NP3000")
        named, named_how = index.match("NP3020 G7")
        old = index.match("NP3020")
        if hit != DEVICE_ID or how != "别名" or named != DEVICE_ID or named_how != "型号" or old[0] != 1847:
            raise SystemExit(f"匹配结果 NP3000={hit}/{how}，NP3020 G7={named}/{named_how}，NP3020={old}，未改")
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-E-2236" and after.get("cpu_qty") == 1
        if price != 20700 or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}，未改"
            )
        for device_id, model in KEEP:
            row = db.get(ServerDevice, device_id)
            if row is None or row.model != model:
                raise SystemExit(f"应保留的 {model} 被改动，未改")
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

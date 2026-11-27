"""新华三 R4500 按官网 G7 改规格，并作为其别名（人工核对 1453，2026-11-24）。

官网 R4500 G7：4U，1 至 2 颗至强 6，32 条 DDR5，最多 60 个 3.5 寸盘。
用户确认按该页改规格，并把 R4500 作为 G7 的别名。
标准名称改为 UniServer R4500 G7。2/8/10 个 2.5 寸和可选 12 个 NVMe 不计入盘位。
16 条 MRDIMM 是另一种内存，不替代 32 条 DDR5。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_r4500_g7_20261124.py [--apply]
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

DEVICE_ID = 1453
SPEC_ID = 3115
INVENTORY_ID = 5782703
FRAME_ID = 19695
MFR = "新华三/H3C"
OLD_MODEL = "R4500"
NEW_MODEL = "UniServer R4500 G7"
PAGE = "https://www.h3c.com/cn/Products_And_Solution/Server/H3C/Products/RackServer/Products_Series/Application_Optimization_Storage/R4500_G7/"
DEVICE_ALIASES = (OLD_MODEL, "R4500 G7", "UniServer R4500")
RAW_ALIASES = (
    "R4500",
    "R4500 G7",
    "UniServer R4500",
    "UniServer R4500 G7",
    "H3C R4500",
    "H3C UniServer R4500 G7",
    "新华三 R4500",
    "新华三/H3C R4500",
    "新华三 UniServer R4500 G7",
)
FIELDS = (
    ("形态", "4U机箱"),
    ("处理器", "支持1至2颗英特尔至强6处理器，最大功耗350W"),
    ("内存", "支持32个DDR5内存槽位，速率最高6400MT/s。另支持16个MRDIMM槽位，速率最高8000MT/s"),
    ("硬盘", "支持60块3.5英寸SAS/SATA硬盘。另支持2/8/10块2.5英寸SAS/SATA/NVMe硬盘。可选支持12块NVMe U.2硬盘。支持2个M.2或Micro SD作为启动盘"),
    ("尺寸", "900mm×448mm×174.8mm（长×宽×高），不含挂耳和安全面板"),
)
NOTE = "2026-11-24 按官网 R4500 G7 改规格，标准名称改为 UniServer R4500 G7，R4500 保留为别名"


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
            raise SystemExit(f"id {DEVICE_ID} 不是 {MFR} 的 R4500，未改")
        if device.cpu_sockets != 2 or device.rack_units != 4:
            raise SystemExit(f"id {DEVICE_ID} 路数或高度已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 R4500，未改")
        taken = (db.query(DeviceSpecProduct)
                 .filter(DeviceSpecProduct.model == NEW_MODEL, DeviceSpecProduct.id != SPEC_ID)
                 .first())
        if taken is not None:
            raise SystemExit(f"规格型号 {NEW_MODEL} 已被 id {taken.id} 占用，未改")
        inv = db.get(DeviceInventory, INVENTORY_ID)
        if inv is None or inv.manufacturer != MFR or inv.model_number not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 R4500，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 R4500，未改")
        clash = (db.query(LenovoFrameworkModel)
                 .filter(LenovoFrameworkModel.device_category == frame.device_category,
                         LenovoFrameworkModel.brand == MFR,
                         LenovoFrameworkModel.model == NEW_MODEL,
                         LenovoFrameworkModel.id != FRAME_ID)
                 .first())
        if clash is not None:
            raise SystemExit(f"匹配表已有 {NEW_MODEL}（id {clash.id}），未改")
        other = (db.query(ServerDevice)
                 .filter(ServerDevice.model == NEW_MODEL, ServerDevice.id != DEVICE_ID)
                 .first())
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
        device.template_id = "T-R4-2S-D5"
        device.generation = "XEON6"
        device.generation_basis = "规格处理器"
        device.memory_slots = 32
        device.max_drives = 60
        device.official_definition = "4U 存储型机架服务器"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        if spec.model != NEW_MODEL:
            print(f"规格 {SPEC_ID} 型号 {spec.model}→{NEW_MODEL}")
            spec.model = NEW_MODEL
        spec.page_url = PAGE
        spec.site = "www.h3c.com"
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
        if missing:
            frame.aliases = current + missing
            print(f"匹配表 {FRAME_ID} 别名增加 {len(missing)} 条")
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-6530P" and after.get("cpu_qty") == 2
        if price != 218900 or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')}，未改"
            )
        print(f"参考价 {before} → {price}；CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}")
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

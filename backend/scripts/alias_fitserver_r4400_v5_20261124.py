"""烽火 R4400 收成 FitServer R4400 V5 的别名（人工核对 1973，2026-11-24）。

用户指定官网规格，并把裸名收成该型号的别名。库内没有单独的 V5。
官网：4U 四路，第二代至强可扩展，48 个 DDR4 槽，24 个盘位。
选配的 8 个 NVMe 不另加进盘位。24 个傲腾不另加进内存槽。
档次维持标准。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_fitserver_r4400_v5_20261124.py [--apply]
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

DEVICE_ID = 1973
SPEC_ID = 2090
INVENTORY_ID = 5756977
FRAME_ID = 4856
MFR = "烽火/FiberHome"
OLD_MODEL = "R4400"
NEW_MODEL = "FitServer R4400 V5"
PAGE = "https://www.fiberhome.com/gjyyslfwq2222/20221230/43883.html"
CPU_TEXT = (
    "支持4颗第二代英特尔至强可扩展处理器。"
    "规格表同时列出2或4颗第一代5100/6100/8100，以及2或4颗第二代5200/6200/8200，最大205W"
)
DEVICE_ALIASES = (OLD_MODEL, "FitServer R4400V5", "R4400 V5")
RAW_ALIASES = (
    "R4400",
    "FitServer R4400 V5",
    "FitServer R4400V5",
    "R4400 V5",
    "烽火 R4400",
    "烽火 FitServer R4400 V5",
)
FIELDS = (
    ("形态", "4U 机架服务器。高177mm × 宽437mm × 深876mm"),
    ("处理器", CPU_TEXT),
    ("芯片组", "英特尔 C621"),
    ("内存", "最多48个DDR4-2933 DIMM，最大6TB。另最多24个Intel Optane Memory，不另计插槽"),
    ("硬盘", "最多24个3.5或2.5英寸SAS/SATA/SSD盘位，可选配8个NVMe SSD"),
    ("网口", "板载最多4个10000/1000M自适应网口，可选双口千兆或万兆"),
    ("扩展", "最多16个PCIe 3.0插槽"),
    ("电源", "标配2个钛金1600W热插拔冗余电源，最多4个，支持N+1，可选240V高压直流"),
)
NOTE = (
    "2026-11-24 用户指定官网，并将 R4400 收成 FitServer R4400 V5 的别名。"
    "按官网改为4U四路、48槽、24盘。选配NVMe未计入盘位"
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
        raise SystemExit(f"第二代至强可扩展未判为 CL 强依据（{gen}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"id {DEVICE_ID} 不是烽火 R4400，未改")
        if device.spec_product_id not in (None, SPEC_ID):
            raise SystemExit(f"id {DEVICE_ID} 规格指针已变，未改")
        if (
            device.template_id not in ("T-1U2S-D4", "T-R4-4S-D4")
            or device.generation != "CL"
            or device.cpu_sockets not in (2, 4)
            or device.memory_slots not in (24, 48)
            or device.max_drives not in (10, 24)
            or device.rack_units not in (1, 4)
            or device.tier != "标准"
            or device.machine_class not in ("主流机架(1-2路)", "多路(4/8路)")
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 R4400，未改")
        taken = (
            db.query(DeviceSpecProduct)
            .filter(DeviceSpecProduct.model == NEW_MODEL, DeviceSpecProduct.id != SPEC_ID)
            .first()
        )
        if taken is not None:
            raise SystemExit(f"规格型号 {NEW_MODEL} 已被 id {taken.id} 占用，未改")
        inv = db.get(DeviceInventory, INVENTORY_ID)
        if inv is None or inv.manufacturer != MFR or inv.model_number not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 R4400，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 R4400，未改")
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
            print(f"{DEVICE_ID} 别名已含 R4400")
        device.template_id = "T-R4-4S-D4"
        device.generation = "CL"
        device.generation_basis = "规格处理器"
        device.cpu_sockets = 4
        device.memory_slots = 48
        device.max_drives = 24
        device.rack_units = 4
        device.machine_class = "多路(4/8路)"
        device.official_definition = "4U 机架服务器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        if spec.model != NEW_MODEL:
            print(f"规格 {SPEC_ID} 型号 {spec.model}→{NEW_MODEL}")
            spec.model = NEW_MODEL
        spec.page_url = PAGE
        spec.site = "www.fiberhome.com"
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
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        old_hit, old_how = index.match(OLD_MODEL)
        new_hit, new_how = index.match(NEW_MODEL)
        if old_hit != DEVICE_ID or old_how != "别名" or new_hit != DEVICE_ID or new_how != "型号":
            raise SystemExit(f"匹配结果 R4400={old_hit}/{old_how}，FitServer R4400 V5={new_hit}/{new_how}，未改")
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-5218" and after.get("cpu_qty") == 4
        if price != 160900 or not cpu_ok:
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}，未改"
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

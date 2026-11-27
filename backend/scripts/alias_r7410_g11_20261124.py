"""超云 R7410 收成 R7410 G11，并按经销商页改规格（人工核对 2100，2026-11-24）。

用户确认收成 G11。标准名称改为 R7410 G11，R7410 保留为别名。
页面：4U 四路，至强 Skylake 或 Cascade Lake，48 条 DDR4，24 个 3.5 寸盘。
16 个 3.5 寸加 8 个 NVMe 是替换方案，后置 2 个盘不另加。档次维持高配。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_r7410_g11_20261124.py [--apply]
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

DEVICE_ID = 2100
SPEC_ID = 1778
INVENTORY_ID = 5755269
FRAME_ID = 3660
MFR = "超云/SuperCloud"
OLD_MODEL = "R7410"
NEW_MODEL = "R7410 G11"
PAGE = "https://www.lexun.ltd/index.php?c=show&id=98"
CPU_TEXT = "4颗英特尔至强 Skylake 或 Cascade Lake 系列 Gold 及以上处理器，TDP 最高205W。芯片组英特尔 C621"
RAW_ALIASES = (
    "R7410",
    "R7410 G11",
    "R7410G11",
    "超云 R7410",
    "超云 R7410 G11",
)
FIELDS = (
    ("形态", "4U 四路机架服务器"),
    ("处理器", CPU_TEXT),
    ("内存", "48条DDR4 ECC 2933/2666/2400/2133，最高6TB"),
    ("硬盘", "24个3.5英寸热插拔SATA/SAS/SSD，或改为16个3.5英寸加8个U.2 NVMe。可选后置2个2.5英寸SATA"),
    ("扩展", "最多6个双宽GPU，16个PCIe 3.0插槽"),
    ("网口", "标配Intel X550 四个万兆电口"),
    ("电源", "1000W钛金 1+1冗余，可选2+2"),
)
NOTE = (
    "2026-11-24 用户确认收成 R7410 G11，R7410 保留为别名。"
    "路数改为 4，内存槽改为 48，盘位改为 24，高度改为 4U，"
    "类别改为多路(4/8路)，模板改为 T-R4-4S-D4。代际维持 CL"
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
        raise SystemExit(f"Cascade Lake 未判为 CL 强依据（{gen}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"id {DEVICE_ID} 不是超云 R7410，未改")
        if (
            device.template_id not in ("T-1U2S-D4", "T-R4-4S-D4")
            or device.generation != "CL"
            or device.cpu_sockets not in (2, 4)
            or device.memory_slots not in (24, 48)
            or device.max_drives not in (10, 24)
            or device.rack_units not in (1, 4)
            or device.tier != "高配"
            or device.machine_class not in ("主流机架(1-2路)", "多路(4/8路)")
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 R7410，未改")
        taken = (
            db.query(DeviceSpecProduct)
            .filter(DeviceSpecProduct.model == NEW_MODEL, DeviceSpecProduct.id != SPEC_ID)
            .first()
        )
        if taken is not None:
            raise SystemExit(f"规格型号 {NEW_MODEL} 已被 id {taken.id} 占用，未改")
        inv = db.get(DeviceInventory, INVENTORY_ID)
        if inv is None or inv.manufacturer != MFR or inv.model_number not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 R7410，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 R7410，未改")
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
            print(f"{DEVICE_ID} 别名已含 R7410")
        device.template_id = "T-R4-4S-D4"
        device.generation = "CL"
        device.generation_basis = "规格处理器"
        device.cpu_sockets = 4
        device.memory_slots = 48
        device.max_drives = 24
        device.rack_units = 4
        device.machine_class = "多路(4/8路)"
        device.official_definition = "4U 四路机架服务器"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        if spec.model != NEW_MODEL:
            print(f"规格 {SPEC_ID} 型号 {spec.model}→{NEW_MODEL}")
            spec.model = NEW_MODEL
        spec.page_url = PAGE
        spec.site = "lexun.ltd"
        spec.channel_type = "经销商"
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
            raise SystemExit(f"匹配结果 R7410={old_hit}/{old_how}，R7410 G11={new_hit}/{new_how}，未改")
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-8260" and after.get("cpu_qty") == 4
        if price != 285900 or not cpu_ok or device.max_drives != 24 or device.cpu_sockets != 4:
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

"""把曙光 I950 并入页面上的 I950r-G（人工核对 1587，2026-11-24）。

太平洋电脑网 I950r-G：5U，8 颗至强 E7-8830，64 条 DDR3，最多 16 个 2.5 寸盘。
库内已有 id 1588（原型号 I950R-G），规格与该页一致。标准名称改为 I950r-G，
I950、I950R-G 留作别名，并删除 I950 的独立条目。
规格字段「内存插槽数量」由 192 改为 64，与同页「64个内存插槽」一致。
不改模板、代际、路数、槽数、盘位、高度和价格。不改类别。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/merge_i950r_g_20261124.py [--apply]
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

CANON_ID = 1588
OLD_MODEL = "I950R-G"
NEW_MODEL = "I950r-G"
FRAME_ID = 19367
SPEC_ID = 1592
INVENTORY_ID = 5782000
BARE_ID = 1587
BARE_MODEL = "I950"
BARE_STANDARD = "SUGO-H0083"
BARE_INVENTORY = 5769692
BARE_FRAME = 1764
BARE_SPEC = 1545
MFR = "曙光/Sugon"
PAGE = "https://product.pconline.com.cn/server/dawning/548533_detail.html"
DEVICE_ALIASES = (BARE_MODEL, OLD_MODEL)
RAW_ALIASES = (
    "I950",
    "I950R-G",
    "I950r-G",
    "曙光 I950",
    "曙光 I950r-G",
    "曙光/Sugon I950",
    "中科曙光 I950r-G",
)
NOTE = (
    "2026-11-24 按太平洋电脑网并入 I950r-G，I950 与 I950R-G 保留为别名，并删除 I950 独立条目。"
    "页面为 5U、8 颗至强 E7、64 槽、16 个 2.5 寸盘，与本条原规格一致。规格槽数字段 192 改为 64"
)
EXTRA_FIELDS = (
    ("CPU型号", "Xeon E7-8830，八核，标配8颗"),
    ("尺寸", "220×425×680mm"),
    ("标配硬盘", "2×2.5寸10K SAS 300GB。最多16个2.5寸SATA或SAS硬盘"),
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _device_aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        canon = db.get(ServerDevice, CANON_ID)
        if canon is None or canon.manufacturer != MFR or canon.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"id {CANON_ID} 不是曙光 I950R-G，未改")
        if (
            canon.template_id != "T-R5-8S-D3"
            or canon.generation != "NHM"
            or canon.cpu_sockets != 8
            or canon.memory_slots != 64
            or canon.max_drives != 16
            or canon.rack_units != 5
        ):
            raise SystemExit(f"id {CANON_ID} 模板或规格已变，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 I950R-G，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是 I950R-G，未改")
        inv = db.get(DeviceInventory, INVENTORY_ID)
        if inv is None or inv.manufacturer != MFR or inv.model_number not in (OLD_MODEL, NEW_MODEL):
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是 I950R-G，未改")

        device = db.get(ServerDevice, BARE_ID)
        if device is not None and (device.manufacturer, device.model, device.standard_id) != (
            MFR, BARE_MODEL, BARE_STANDARD
        ):
            raise SystemExit(f"id {BARE_ID} 不是 {BARE_MODEL}，未改")
        inventory = db.get(DeviceInventory, BARE_INVENTORY)
        if inventory is not None and (inventory.manufacturer, (inventory.model_number or "").strip()) != (
            MFR, BARE_MODEL
        ):
            raise SystemExit(f"库存 {BARE_INVENTORY} 不是 {BARE_MODEL}，未改")
        bare_frame = db.get(LenovoFrameworkModel, BARE_FRAME)
        if bare_frame is not None and (bare_frame.brand, (bare_frame.model or "").strip()) != (MFR, BARE_MODEL):
            raise SystemExit(f"匹配表 {BARE_FRAME} 不是 {BARE_MODEL}，未改")
        bare_spec = db.get(DeviceSpecProduct, BARE_SPEC)
        if bare_spec is not None and (bare_spec.manufacturer, (bare_spec.model or "").strip()) != (MFR, BARE_MODEL):
            raise SystemExit(f"规格 {BARE_SPEC} 不是 {BARE_MODEL}，未改")
        if device is not None:
            extras = (
                db.query(ServerDeviceAdjustment).filter_by(standard_id=BARE_STANDARD).count()
                + db.query(ServerDeviceImage).filter_by(standard_id=BARE_STANDARD).count()
            )
            if extras:
                raise SystemExit(f"标准ID {BARE_STANDARD} 还有调整或图片，未改")
            linked = db.query(ServerDevice).filter(
                ServerDevice.spec_product_id == BARE_SPEC, ServerDevice.id != BARE_ID
            ).count()
            if linked:
                raise SystemExit(f"还有 {linked} 台其他型号挂着规格 {BARE_SPEC}，未改")
        others = (
            db.query(ServerDevice).filter(ServerDevice.model == BARE_MODEL, ServerDevice.id != BARE_ID).count()
            + db.query(DeviceInventory).filter(
                DeviceInventory.manufacturer == MFR,
                DeviceInventory.model_number == BARE_MODEL,
                DeviceInventory.id != BARE_INVENTORY,
            ).count()
            + db.query(LenovoFrameworkModel).filter(
                LenovoFrameworkModel.brand == MFR,
                LenovoFrameworkModel.model == BARE_MODEL,
                LenovoFrameworkModel.id != BARE_FRAME,
            ).count()
        )
        if others:
            raise SystemExit(f"还有 {others} 条其他 {BARE_MODEL}，未改")

        before_row = build_context(db).compute_device(canon)
        before = before_row.get("reference_price")
        if canon.model != NEW_MODEL:
            print(f"{CANON_ID} 型号 {canon.model}→{NEW_MODEL}")
            canon.model = NEW_MODEL
        else:
            print(f"{CANON_ID} 型号已是 {NEW_MODEL}")
        names = _device_aliases(canon.alias)
        added = [name for name in DEVICE_ALIASES if name not in names]
        if added:
            canon.alias = "；".join(names + added)
            print(f"{CANON_ID} 别名增加：{'、'.join(added)}")
        else:
            print(f"{CANON_ID} 别名已含 I950")
        canon.spec_product_id = SPEC_ID
        canon.spec_match_method = "人工核对"
        canon.official_definition = "5U 机架服务器"
        canon.correction_note = _append(canon.correction_note, NOTE)
        if spec.model != NEW_MODEL:
            print(f"规格 {SPEC_ID} 型号 {spec.model}→{NEW_MODEL}")
            spec.model = NEW_MODEL
        spec.page_url = PAGE
        spec.site = "product.pconline.com.cn"
        spec.channel_type = "太平洋电脑网"
        spec.channel_note = "原中关村在线页 https://detail.zol.com.cn/332/331194/param.shtml"
        spec.collection_result = "已提取"
        spec.collect_date = "2026-11-24"
        slot_field = (
            db.query(DeviceSpecField)
            .filter_by(product_id=SPEC_ID, field_name="内存插槽数量")
            .one_or_none()
        )
        if slot_field is not None and slot_field.field_value != "64":
            print(f"规格槽数 {slot_field.field_value}→64")
            slot_field.field_value = "64"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).all()}
        new_fields = 0
        base_order = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).count()
        for offset, (name, value) in enumerate(EXTRA_FIELDS, 1):
            if name in existing:
                continue
            db.add(DeviceSpecField(
                product_id=SPEC_ID, field_name=name, field_value=value, sort_order=base_order + offset
            ))
            new_fields += 1
        if new_fields:
            print(f"规格 {SPEC_ID} 补字段 {new_fields} 个")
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
            clash = (
                db.query(LenovoFrameworkModel)
                .filter(
                    LenovoFrameworkModel.device_category == frame.device_category,
                    LenovoFrameworkModel.id != FRAME_ID,
                    LenovoFrameworkModel.aliases.contains([key]),
                )
                .first()
            )
            if clash is not None:
                raise SystemExit(f"匹配表 {clash.id} 已占用别名 {key}，未改")
        if missing:
            frame.aliases = current + missing
            print(f"匹配表 {FRAME_ID} 别名增加 {len(missing)} 条")
        else:
            print(f"匹配表 {FRAME_ID} 别名已含 I950")

        gone = []
        if bare_spec is not None:
            fields = db.query(DeviceSpecField).filter_by(product_id=BARE_SPEC).all()
            for field in fields:
                db.delete(field)
            gone.append(f"删除规格字段 {len(fields)} 个")
        for label, row in (("定价库", device), ("设备库", inventory), ("规格库", bare_spec), ("报价匹配", bare_frame)):
            if row is None:
                gone.append(f"{label} 已不在")
            else:
                db.delete(row)
                gone.append(f"删除{label}")
        print("I950：" + "；".join(gone))
        db.flush()
        rows = db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all()
        index = ModelIndex(rows)
        hit, how = index.match("I950")
        named, named_how = index.match("I950r-G")
        old_named, old_how = index.match("I950R-G")
        if hit != CANON_ID or how != "别名" or named != CANON_ID or named_how != "型号" or old_named != CANON_ID:
            raise SystemExit(
                f"匹配结果 I950={hit}/{how}，I950r-G={named}/{named_how}，I950R-G={old_named}/{old_how}，未改"
            )
        after_row = build_context(db).compute_device(canon)
        after = after_row.get("reference_price")
        cpu_ok = after_row.get("cpu_pn") == "CPU-E7-4820" and after_row.get("cpu_qty") == 8
        if before != after or after != 235000 or not cpu_ok:
            raise SystemExit(
                f"计价变为 {before} → {after} / {after_row.get('cpu_pn')} × {after_row.get('cpu_qty')}，未改"
            )
        print(
            f"I950 现匹配 {hit}（{how}）；参考价 {before} → {after}；"
            f"CPU {after_row.get('cpu_pn')} × {after_row.get('cpu_qty')} @ {after_row.get('cpu_unit_price')}"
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

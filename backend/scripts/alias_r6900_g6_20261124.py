"""把新华三 R6900 收成 UniServer R6900 G6 的别名，并删除独立条目（2026-11-24）。

用户确认：裸名 R6900 作为已有 G6 的别名。别名写到定价库 id 1496
（UniServer R6900 G6）和报价匹配 id 19731（R6900 G6）。
删除定价库 1493、设备库 5782746、报价匹配 1840、规格库 3157。
规格 3157 没有字段。精确通配规则 590（H3C / R6900）会把裸名当成独立中端机型，一并删除。
不改 G6 的模板、代际和价格，不改 R6900 G3 / G5，不改 R690 G2。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/alias_r6900_g6_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel, LenovoPatternRule  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment, ServerDeviceImage  # noqa: E402
from app.routers.lenovo_framework import normalize_alias  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.config_parser import ModelIndex  # noqa: E402

G6_ID = 1496
G6_MODEL = "UniServer R6900 G6"
FRAME_ID = 19731
FRAME_MODEL = "R6900 G6"
BARE_ID = 1493
BARE_MODEL = "R6900"
BARE_STANDARD = "HC-H0081"
BARE_INVENTORY = 5782746
BARE_FRAME = 1840
BARE_SPEC = 3157
MFR = "新华三/H3C"
DEVICE_ALIASES = (BARE_MODEL,)
RAW_ALIASES = (
    "R6900",
    "H3C R6900",
    "新华三 R6900",
    "新华三/H3C R6900",
)
NOTE = "2026-11-24 用户确认 R6900 作为本型号别名，并删除其独立条目与空规格"
KEEP = (
    (1494, "UniServer R6900 G3"),
    (1495, "UniServer R6900 G5"),
    (1497, "R690 G2"),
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
        g6 = db.get(ServerDevice, G6_ID)
        if g6 is None or g6.manufacturer != MFR or g6.model != G6_MODEL:
            raise SystemExit(f"id {G6_ID} 不是 {MFR} {G6_MODEL}，未改")
        if g6.template_id != "T-R4-4S-D5" or g6.generation != "SPR" or g6.cpu_sockets != 4:
            raise SystemExit(f"id {G6_ID} 模板或代际已变，未改")
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if frame is None or frame.brand != MFR or frame.model != FRAME_MODEL:
            raise SystemExit(f"匹配表 {FRAME_ID} 不是 {FRAME_MODEL}，未改")
        for device_id, model in KEEP:
            row = db.get(ServerDevice, device_id)
            if row is None or row.manufacturer != MFR or row.model != model:
                raise SystemExit(f"应保留的 id {device_id} {model} 不在，未改")
        rule = db.get(LenovoPatternRule, 590)
        if rule is not None and (rule.brand, rule.pattern_raw, rule.pattern_regex) != ("H3C", "R6900", "^R6900$"):
            raise SystemExit("通配规则 590 不是 H3C R6900，未改")
        cisco = db.get(LenovoFrameworkModel, 587)
        if cisco is None or cisco.model != "Nexus 9372TX":
            raise SystemExit("Cisco Nexus 9372TX 不在，未改")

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
        spec = db.get(DeviceSpecProduct, BARE_SPEC)
        if spec is not None and (spec.manufacturer, (spec.model or "").strip()) != (MFR, BARE_MODEL):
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

        before_rows = db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all()
        before_index = ModelIndex(before_rows)
        before_hits = {text: before_index.match(text) for text in ("R6900 G3", "R6900 G5", "R690")}
        before_row = build_context(db).compute_device(g6)
        before = before_row.get("reference_price")
        names = _device_aliases(g6.alias)
        added = [name for name in DEVICE_ALIASES if name not in names]
        if added:
            g6.alias = "；".join(names + added)
            g6.correction_note = _append(g6.correction_note, NOTE)
            print(f"{G6_ID} 别名增加：{'、'.join(added)}")
        else:
            print(f"{G6_ID} 别名已含 R6900")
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
            print(f"匹配表 {FRAME_ID} 别名已含 R6900")

        gone = []
        if spec is not None:
            fields = db.query(DeviceSpecField).filter_by(product_id=BARE_SPEC).all()
            for field in fields:
                db.delete(field)
            gone.append(f"删除规格字段 {len(fields)} 个")
        for label, row in (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", bare_frame)):
            if row is None:
                gone.append(f"{label} 已不在")
            else:
                db.delete(row)
                gone.append(f"删除{label}")
        print("；".join(gone))
        if rule is None:
            print("通配规则 590 已不在")
        else:
            db.delete(rule)
            print("删除通配规则 590 R6900")
        db.flush()
        rows = db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all()
        index = ModelIndex(rows)
        hit, how = index.match("R6900")
        named, named_how = index.match(G6_MODEL)
        if hit != G6_ID or how != "别名" or named != G6_ID or named_how != "型号":
            raise SystemExit(f"匹配结果 R6900={hit}/{how}，{G6_MODEL}={named}/{named_how}，未改")
        for text, previous in before_hits.items():
            got = index.match(text)
            if got != previous:
                raise SystemExit(f"{text} 匹配由 {previous} 变为 {got}，未改")
        after_row = build_context(db).compute_device(g6)
        after = after_row.get("reference_price")
        cpu_ok = after_row.get("cpu_pn") == "CPU-8480+" and after_row.get("cpu_qty") == 4
        if before != after or not cpu_ok:
            raise SystemExit(
                f"R6900 G6 计价变为 {before} → {after} / {after_row.get('cpu_pn')} × {after_row.get('cpu_qty')}，未改"
            )
        for device_id, model in KEEP:
            row = db.get(ServerDevice, device_id)
            if row is None or row.model != model:
                raise SystemExit(f"应保留的 {model} 被误删，未改")
        if db.get(LenovoFrameworkModel, 587) is None:
            raise SystemExit("Cisco Nexus 9372TX 被误删，未改")
        print(
            f"R6900 现匹配 {hit}（{how}）；G6 参考价 {before} → {after}；"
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

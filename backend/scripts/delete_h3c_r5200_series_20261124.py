"""删除新华三 R5200 系列（2026-11-24）。

用户确认官网没有该系列，相关型号全部删除。
删除两套记录：
- R5200：定价库 1475（HC-H0062）、设备库 5782729、报价匹配 19719、规格 3140
- UniServer R5200 G3：定价库 1476（HC-H0063）、设备库 5782730、报价匹配 1841、规格 3141
G3 的设备库、报价匹配和规格型号是 R5200 G3。规格 3141 有 10 个字段，一并删除。
精确通配规则 593（H3C / R5200G3）只指向这个系列，一并删除。
不删中兴 R5200 G5，不删 ER5200 / GR5200 / MER5200，不删 ND5200，不删报价历史。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/delete_h3c_r5200_series_20261124.py [--apply]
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

MFR = "新华三/H3C"
ROWS = (
    {
        "label": "R5200",
        "device_id": 1475,
        "model": "R5200",
        "standard_id": "HC-H0062",
        "inventory_id": 5782729,
        "inventory_model": "R5200",
        "frame_id": 19719,
        "frame_model": "R5200",
        "spec_id": 3140,
        "spec_model": "R5200",
    },
    {
        "label": "UniServer R5200 G3",
        "device_id": 1476,
        "model": "UniServer R5200 G3",
        "standard_id": "HC-H0063",
        "inventory_id": 5782730,
        "inventory_model": "R5200 G3",
        "frame_id": 1841,
        "frame_model": "R5200 G3",
        "spec_id": 3141,
        "spec_model": "R5200 G3",
    },
)
KEEP = (
    (249, "中兴/ZTE", "R5200 G5"),
    (1431, "新华三/H3C", "BD-ND5200-G2-8SFF"),
    (1433, "新华三/H3C", "NaviData 5200 G3"),
    (1434, "新华三/H3C", "ND5200-G2"),
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        for device_id, manufacturer, model in KEEP:
            row = db.get(ServerDevice, device_id)
            if row is None or row.manufacturer != manufacturer or row.model != model:
                raise SystemExit(f"应保留的 id {device_id} {model} 不在，未改")
        rule = db.get(LenovoPatternRule, 593)
        if rule is not None and (rule.brand, rule.pattern_raw, rule.pattern_regex) != ("H3C", "R5200G3", "^R5200G3$"):
            raise SystemExit("通配规则 593 不是 H3C R5200G3，未改")
        huawei = db.get(LenovoFrameworkModel, 590)
        if huawei is None or huawei.model != "AP363、AP362":
            raise SystemExit("华为 AP363 匹配行不在，未改")

        for item in ROWS:
            device = db.get(ServerDevice, item["device_id"])
            if device is not None and (device.manufacturer, device.model, device.standard_id) != (
                MFR, item["model"], item["standard_id"]
            ):
                raise SystemExit(f"id {item['device_id']} 不是 {item['model']}，未改")
            inventory = db.get(DeviceInventory, item["inventory_id"])
            if inventory is not None and (inventory.manufacturer, (inventory.model_number or "").strip()) != (
                MFR, item["inventory_model"]
            ):
                raise SystemExit(f"库存 {item['inventory_id']} 不是 {item['inventory_model']}，未改")
            spec = db.get(DeviceSpecProduct, item["spec_id"])
            if spec is not None and (spec.manufacturer, (spec.model or "").strip()) != (MFR, item["spec_model"]):
                raise SystemExit(f"规格 {item['spec_id']} 不是 {item['spec_model']}，未改")
            frame = db.get(LenovoFrameworkModel, item["frame_id"])
            if frame is not None and (frame.brand, (frame.model or "").strip()) != (MFR, item["frame_model"]):
                raise SystemExit(f"匹配表 {item['frame_id']} 不是 {item['frame_model']}，未改")
            if device is not None:
                extras = (
                    db.query(ServerDeviceAdjustment).filter_by(standard_id=item["standard_id"]).count()
                    + db.query(ServerDeviceImage).filter_by(standard_id=item["standard_id"]).count()
                )
                if extras:
                    raise SystemExit(f"标准ID {item['standard_id']} 还有调整或图片，未改")
                linked = db.query(ServerDevice).filter(
                    ServerDevice.spec_product_id == item["spec_id"],
                    ServerDevice.id != item["device_id"],
                ).count()
                if linked:
                    raise SystemExit(f"还有 {linked} 台其他型号挂着规格 {item['spec_id']}，未改")
            others = (
                db.query(ServerDevice).filter(
                    ServerDevice.manufacturer == MFR,
                    ServerDevice.model == item["model"],
                    ServerDevice.id != item["device_id"],
                ).count()
                + db.query(DeviceInventory).filter(
                    DeviceInventory.manufacturer == MFR,
                    DeviceInventory.model_number == item["inventory_model"],
                    DeviceInventory.id != item["inventory_id"],
                ).count()
                + db.query(LenovoFrameworkModel).filter(
                    LenovoFrameworkModel.brand == MFR,
                    LenovoFrameworkModel.model == item["frame_model"],
                    LenovoFrameworkModel.id != item["frame_id"],
                ).count()
                + db.query(DeviceSpecProduct).filter(
                    DeviceSpecProduct.manufacturer == MFR,
                    DeviceSpecProduct.model == item["spec_model"],
                    DeviceSpecProduct.id != item["spec_id"],
                ).count()
            )
            if others:
                raise SystemExit(f"还有 {others} 条其他 {item['label']}，未改")

            gone = []
            if spec is not None:
                fields = db.query(DeviceSpecField).filter_by(product_id=item["spec_id"]).all()
                for field in fields:
                    db.delete(field)
                gone.append(f"删除规格字段 {len(fields)} 个")
            for label, row in (("定价库", device), ("设备库", inventory), ("规格库", spec), ("报价匹配", frame)):
                if row is None:
                    gone.append(f"{label} 已不在")
                else:
                    db.delete(row)
                    gone.append(f"删除{label}")
            print(f"{item['label']}：" + "；".join(gone))

        if rule is None:
            print("通配规则 593 已不在")
        else:
            db.delete(rule)
            print("删除通配规则 593 R5200G3")

        db.flush()
        left = db.query(ServerDevice).filter(
            ServerDevice.manufacturer == MFR,
            ServerDevice.model.op("~")("(^| )R5200"),
        ).count()
        if left:
            raise SystemExit(f"新华三仍有 {left} 条 R5200，未改")
        for device_id, manufacturer, model in KEEP:
            row = db.get(ServerDevice, device_id)
            if row is None or row.model != model:
                raise SystemExit(f"应保留的 {model} 被误删，未改")
        if db.get(LenovoFrameworkModel, 590) is None:
            raise SystemExit("华为 AP363 匹配行被误删，未改")
        for model_number in ("ER5200", "ER5200G2", "ER5200G3", "GR5200", "MER5200"):
            kept = db.query(DeviceInventory).filter_by(manufacturer=MFR, model_number=model_number).count()
            if kept != 1:
                raise SystemExit(f"网络设备 {model_number} 数量变为 {kept}，未改")
        print("中兴 R5200 G5、ND5200 和 ER5200/GR5200/MER5200 未改")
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

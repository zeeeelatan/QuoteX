"""步骤一：确立「大型机」「整机柜」独立类别，迁入库内已有 9 台并纠正 2 台错挂类别（2026-11-26）。

1. 从 device_inventory 导入 9 条已有但尚未进 server_device 的记录：
   - 大型机（1 条）：5757416 IBM LinuxONE III（同时修正 device_inventory 三级分类 小型机->大型机）
   - 整机柜（8 条）：5782751 H3C S30000、5764004 浪潮 SR4200、5763899 浪潮 ORS3000S、
     5763900 浪潮 ORS6000S、5759391 华为 Atlas 900 AI集群（型号：9000）、
     5759392 华为 Atlas 900 PoD（型号：9000）、5782452 华为 PoD Lite、
     5761254 黄河 Huanghe OceanAI 900A2
2. 纠正 server_device 中已有的 2 台错挂类别的整机柜：
   - 10146 华为 FusionPoD 600、10147 华为 FusionPoD 720：超融合一体机 -> 整机柜

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/import_mainframe_rack_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecProduct  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 大型机与整机柜步骤一"

IMPORTS = [
    (5757416, "IBM-H0460", "大型机", "IBM LinuxONE III", 42.0, "否", "IBM Z / LinuxONE 大型机强依赖原厂微码与备件"),
    (5782751, "HC-H0094", "整机柜", "S30000", 42.0, "待核", None),
    (5764004, "INSP-H0387", "整机柜", "SR4200", 42.0, "待核", None),
    (5763899, "INSP-H0388", "整机柜", "ORS3000S", 42.0, "待核", None),
    (5763900, "INSP-H0389", "整机柜", "ORS6000S", 42.0, "待核", None),
    (5759391, "HUAW-H0207", "整机柜", "Atlas 900 AI集群（型号：9000）", 47.0, "有限制", "昇腾 AI 整机柜集群关键部件与软件栈依赖原厂"),
    (5759392, "HUAW-H0208", "整机柜", "Atlas 900 PoD（型号：9000）", 47.0, "有限制", "昇腾 AI 整机柜关键部件依赖原厂"),
    (5782452, "HUAW-H0209", "整机柜", "PoD Lite", 42.0, "有限制", "昇腾风冷 AI 集群整机柜关键部件依赖原厂"),
    (5761254, "HUAN-H0015", "整机柜", "Huanghe OceanAI 900A2", 47.0, "有限制", "昇腾 AI 整机柜关键部件依赖原厂"),
]

RECLASSIFY = (
    (10146, "FusionPoD 600"),
    (10147, "FusionPoD 720"),
)


def _append(note: str | None, extra: str) -> str:
    if TAG in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        max_seq = db.query(func.max(ServerDevice.seq_no)).scalar() or 0
        inserted = 0
        updated = 0

        for inv_id, std_id, mclass, expected_model, u_val, tp, tp_note in IMPORTS:
            inv = db.get(DeviceInventory, inv_id)
            if inv is None:
                raise SystemExit(f"device_inventory id={inv_id} 不存在，未改")

            # 修正 LinuxONE III 在 device_inventory 的错误分类
            if inv_id == 5757416:
                if inv.tertiary_category != "大型机":
                    inv.tertiary_category = "大型机"
                    inv.remarks = "IBM LinuxONE III 大型机"
                    updated += 1

            exists = db.query(ServerDevice).filter(
                (ServerDevice.standard_id == std_id)
                | ((ServerDevice.manufacturer == inv.manufacturer) & (ServerDevice.model == inv.model_number))
            ).first()
            if exists is None:
                max_seq += 1
                sp = db.query(DeviceSpecProduct).filter(
                    DeviceSpecProduct.manufacturer == inv.manufacturer,
                    DeviceSpecProduct.model == inv.model_number,
                ).first()
                db.add(ServerDevice(
                    seq_no=max_seq,
                    standard_id=std_id,
                    manufacturer=inv.manufacturer,
                    series=inv.device_series,
                    model=inv.model_number,
                    scenario=inv.business_scenario or "数据中心",
                    category_1=inv.primary_category or "硬件",
                    category_2=inv.secondary_category or "主机设备",
                    category_3=mclass,
                    machine_class=mclass,
                    template_id=None,
                    rack_units=u_val,
                    device_grade=inv.device_grade,
                    original_price=float(inv.device_price) if inv.device_price is not None else None,
                    verify_status="人工核实",
                    correction_note=f"{TAG}：从 device_inventory({inv_id}) 迁入，归类「{mclass}」，专属定价模型待建",
                    original_remark=inv.remarks,
                    machine_type=mclass,
                    third_party=tp,
                    third_party_note=tp_note,
                    spec_product_id=sp.id if sp else None,
                ))
                inserted += 1

        for did, expected in RECLASSIFY:
            d = db.get(ServerDevice, did)
            if d is None or d.model != expected:
                raise SystemExit(f"server_device id={did} 不是 {expected}，未改")
            if d.machine_class != "整机柜" or TAG not in (d.correction_note or ""):
                d.machine_class = "整机柜"
                d.machine_type = "整机柜"
                d.category_3 = "整机柜"
                d.verify_status = "人工核实"
                d.correction_note = _append(d.correction_note, f"{TAG}：原备注为整机柜GPU服务器，由超融合一体机改归整机柜")
                updated += 1

        db.flush()
        ctx = build_context(db)
        # 校验全部 11 台引擎输出均为需人工定价（专属定价模型待建）
        check_std_ids = [x[1] for x in IMPORTS]
        for std_id in check_std_ids:
            d = db.query(ServerDevice).filter_by(standard_id=std_id).first()
            res = ctx.compute_device(d)
            print(f"  [{d.machine_class}] {d.standard_id} | {d.manufacturer} | {d.model} | orig={d.original_price} | basis={res.get('price_basis')}")
        for did, _ in RECLASSIFY:
            d = db.get(ServerDevice, did)
            res = ctx.compute_device(d)
            print(f"  [{d.machine_class}] {d.standard_id} | {d.manufacturer} | {d.model} | orig={d.original_price} | basis={res.get('price_basis')}")

        print(f"步骤一汇总：新迁入 {inserted} 台，更新/改类 {updated} 项")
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

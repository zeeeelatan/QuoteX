"""曙光 X780-G35（1614）与 X785-G40（1617）改挂 4U 八卡 AI 服务器模板（2026-11-26）。

参照库内同系 X785-G30（1616，AI服务器(8卡)，T-GPU8-D4，SKL）与公开产品资料：
- X780-G35（SUGO-H0128）：AI服务器(8卡)、T-GPU8-D4、代际 CL、4U、2 路、24 槽、12 盘
- X785-G40（SUGO-H0131）：AI服务器(8卡)、T-GPU8-D4、代际 ICX、4U、2 路、24 槽、24 盘
同步补写规格库字段（1580 / 1583）与设备库高度（5781988 / 5781990）。
保留同系 X780-G30（1613）、X785-G30（1616）不动。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_sugon_x780_x785_ai_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

MFR = "曙光/Sugon"

TARGETS = [
    {
        "id": 1614,
        "std_id": "SUGO-H0128",
        "model": "X780-G35",
        "inv_id": 5781988,
        "spec_id": 1580,
        "gen": "CL",
        "drives": 12.0,
        "def_text": "曙光 XMachine 4U 双路多卡异构 AI 服务器（不含 GPU）",
        "note": "2026-11-26 人工核对：原备注为 AI服务器(不含GPU)，参照 XMachine 系列改归 AI服务器(8卡)、T-GPU8-D4、CL、4U",
        "fields": [
            ("产品定位", "高密度异构 GPU / AI 服务器（XMachine 系列，不含 GPU）"),
            ("处理器", "双路 Intel 至强可扩展处理器（Cascade Lake 平台）"),
            ("内存", "支持 DDR4 ECC REG 内存（24 槽）"),
            ("形态高度", "4U 机架式"),
            ("加速卡支持", "支持多张全高全长双宽 GPU 加速卡"),
        ],
    },
    {
        "id": 1617,
        "std_id": "SUGO-H0131",
        "model": "X785-G40",
        "inv_id": 5781990,
        "spec_id": 1583,
        "gen": "ICX",
        "drives": 24.0,
        "def_text": "曙光 XMachine 4U 双路 8 卡全能型 AI 推理与训练服务器（不含 GPU）",
        "note": "2026-11-26 人工核对：公开资料为 4U 双路三代至强 8 卡 AI 服务器，参照同系 X785-G30 改归 AI服务器(8卡)、T-GPU8-D4、ICX、4U、24 盘位",
        "fields": [
            ("产品定位", "全能型智能推理与深度学习 AI 服务器（XMachine 系列，不含 GPU）"),
            ("处理器", "双路第三代 Intel 至强可扩展处理器（Ice Lake 平台）"),
            ("内存", "支持 DDR4 ECC REG 内存（24 槽）"),
            ("硬盘盘位", "最多支持 24 个 2.5 英寸热插拔盘位"),
            ("形态高度", "4U 机架式"),
            ("加速卡支持", "支持多达 8 张高性能训练/推理 GPU 加速卡"),
        ],
    },
]


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        # verify peers untouched
        peer_g30 = db.get(ServerDevice, 1616)
        if peer_g30 is None or peer_g30.model != "X785-G30":
            raise SystemExit("同系 X785-G30（1616）不在，未改")

        ctx_before = build_context(db)
        before_prices = {}
        changed = 0

        for cfg in TARGETS:
            d = db.get(ServerDevice, cfg["id"])
            if d is None or d.manufacturer != MFR or d.model != cfg["model"] or d.standard_id != cfg["std_id"]:
                raise SystemExit(f"id {cfg['id']} 校验失败，未改")
            before_prices[d.id] = ctx_before.compute_device(d).get("reference_price")

            d_changed = False
            updates = {
                "machine_class": "AI服务器(8卡)",
                "machine_type": "AI服务器",
                "template_id": "T-GPU8-D4",
                "generation": cfg["gen"],
                "generation_basis": "补采核实",
                "rack_units": 4.0,
                "max_drives": cfg["drives"],
                "verify_status": "人工核实",
                "spec_match_method": "人工核对",
                "official_definition": cfg["def_text"],
            }
            for k, v in updates.items():
                if getattr(d, k) != v:
                    setattr(d, k, v)
                    d_changed = True
            new_note = _append(d.correction_note, cfg["note"])
            if d.correction_note != new_note:
                d.correction_note = new_note
                d_changed = True

            inv = db.get(DeviceInventory, cfg["inv_id"])
            if inv is not None and inv.rack_height_u != 4:
                inv.rack_height_u = 4
                d_changed = True

            sp = db.get(DeviceSpecProduct, cfg["spec_id"])
            if sp is None or sp.model != cfg["model"]:
                raise SystemExit(f"规格 {cfg['spec_id']} 校验失败，未改")
            existing = {r.field_name for r in db.query(DeviceSpecField).filter_by(product_id=sp.id)}
            sort_idx = len(existing)
            for fname, fval in cfg["fields"]:
                if fname not in existing:
                    sort_idx += 1
                    db.add(DeviceSpecField(product_id=sp.id, field_name=fname, field_value=fval, sort_order=sort_idx))
                    d_changed = True
            sp.field_count = max(len(existing), sort_idx)
            sp.collect_date = "2026-11-26"

            if d_changed:
                changed += 1

        db.flush()
        ctx_after = build_context(db)
        for cfg in TARGETS:
            d = db.get(ServerDevice, cfg["id"])
            res = ctx_after.compute_device(d)
            print(
                f"曙光 {d.model} (id={d.id}): 类别={d.machine_class}, 模板={d.template_id}, "
                f"代际={d.generation}, U={d.rack_units}, 盘位={d.max_drives}, "
                f"参考价 {before_prices[d.id]} -> {res.get('reference_price')} ({res.get('cpu_pn')} × {res.get('cpu_qty')})"
            )

        print(f"本次改动 {changed} 台")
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

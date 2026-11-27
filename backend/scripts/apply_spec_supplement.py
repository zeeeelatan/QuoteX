"""规格补采表核实结果写入设备库（2026-11-17 阶段交付，A-机型规格中已完成 / 有官方依据的行）。

只写人工确认过的字段；改名的旧型号写入别名，便于客户清单按旧名匹配。默认只预览，加 --apply 才写库。

用法（在 backend 目录）：
    venv/bin/python scripts/apply_spec_supplement.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import load_workbook  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TABLE = Path(__file__).resolve().parents[2] / "pilot/整机价格采集/服务器规格与CPU价格补采_阶段交付_20261117.xlsx"
DATE = "2026-11-17"
VERIFIED = "规格库核对"

CHANGES = {
    1099: dict(model="ProLiant DL385p Gen8", note="型号更正为 DL385p Gen8（AMD 皓龙 6200/6300，2U 双路，24 DIMM，25 盘位）"),
    7596: dict(model="ThinkServer SE550 V2", series="ThinkServer",
               note="官方名称为 ThinkServer SE550 V2（7D68），2U 双路，16 DIMM，8 盘位"),
    1989: dict(model="Sun Blade 6000", machine_class="机框/刀箱",
               note="确认为 Sun Blade 6000 刀片机框（10 个模块槽），按 D-047 需人工定价"),
    1796: dict(machine_class="机框/刀箱", note="确认为 NF600 Center 刀片机箱，按 D-047 需人工定价"),
    7580: dict(max_drives=24.0, note="前置最大 24 盘位（不计中置 / 后置 / M.2）"),
    7597: dict(max_drives=24.0, memory_slots=32.0, note="32 DIMM，前置最大 24 盘位"),
    7598: dict(memory_slots=8.0, note="8 DIMM，前置 12 盘位（后置 2 不计）"),
    273: dict(cpu_sockets=8.0, template_id="T-R2-8S-D4", generation="SKL", machine_class="多路(4/8路)",
              note="官网：R8900 G4 为八路服务器，Skylake 平台（2017）；U 数未核实，沿用 2U"),
    2416: dict(note="1U 单路，16 DIMM，16 盘位（含 E3.S），与库内一致"),
    2417: dict(note="2U 单路，16 DIMM，32 盘位（含 E3.S），与库内一致"),
    7581: dict(note="前置热插拔盘位 0，盘位在机箱内部；盘位保留 4（按实际可装盘数计价）"),
}


def sources():
    ws = load_workbook(TABLE, read_only=True, data_only=True)["A-机型规格"]
    rows = ws.iter_rows(values_only=True)
    head = next(rows)
    out = {}
    for r in rows:
        r = dict(zip(head, r))
        if r["ID"] in CHANGES:
            out[r["ID"]] = f"{r['来源类型'] or ''} {r['来源链接'] or ''}".strip()
    return out


def add_alias(d: ServerDevice, name: str) -> None:
    names = [x for x in (d.alias or "").split("；") if x]
    if name and name not in names and name != d.model:
        d.alias = "；".join(names + [name])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    src = sources()
    db = SessionLocal()
    before = build_context(db)
    old_price = {i: before.compute_device(db.get(ServerDevice, i))["corrected_price"] for i in CHANGES}

    for i, ch in CHANGES.items():
        d = db.get(ServerDevice, i)
        fields = {k: v for k, v in ch.items() if k != "note"}
        diffs = [f"{k} {getattr(d, k)}→{v}" for k, v in fields.items() if getattr(d, k) != v]
        if "model" in fields and fields["model"] != d.model:
            old_model = d.model
            d.model = fields.pop("model")
            add_alias(d, old_model)
        for k, v in fields.items():
            setattr(d, k, v)
        d.verify_status = VERIFIED
        tail = f"{DATE} 规格补采核实：{ch['note']}" + (f"（{'；'.join(diffs)}）" if diffs else "") + \
            (f"；来源 {src[i]}" if src.get(i) else "")
        d.correction_note = "；".join(x for x in (d.correction_note, tail) if x)
    db.flush()

    after = build_context(db)
    for i in CHANGES:
        d = db.get(ServerDevice, i)
        new = after.compute_device(d)
        print(f"{i} {d.manufacturer} {d.model}：{old_price[i]} → {new['corrected_price'] or new['price_status']}")
    if args.apply:
        db.commit()
        print("已写库")
    else:
        db.rollback()
        print("预览完成，未写库（加 --apply 写库）")
    db.close()


if __name__ == "__main__":
    main()

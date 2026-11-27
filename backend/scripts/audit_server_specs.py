"""设备库结构参数与规格库核对（2026-11-17）。

逐台从规格库（device_spec_field）提取形态、U 数、CPU 路数、内存槽数、最大盘位、内存代际、
双宽 GPU 卡位，与 server_device 现有值比对，输出核对表供模板重建使用。只读，不写库。

用法（在 backend 目录）：
    venv/bin/python scripts/audit_server_specs.py [--out 路径]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Font, PatternFill  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.server_pricing.spec_extract import extract  # noqa: E402
from sqlalchemy import text  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "pilot" / "模板重建" / "规格核对_20261117.xlsx"
COMPARE = [("rack_units", "U数"), ("cpu_sockets", "CPU路数"), ("memory_slots", "内存槽数"), ("max_drives", "最大盘位")]


def load_fields(db):
    rows = db.execute(text(
        "select f.product_id, f.field_name, f.field_value from device_spec_field f "
        "where f.product_id in (select spec_product_id from server_device where spec_product_id is not null) "
        "order by f.product_id, f.sort_order")).all()
    out = defaultdict(list)
    for pid, name, value in rows:
        out[pid].append((name, value))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    db = SessionLocal()
    fields = load_fields(db)
    devices = db.query(ServerDevice).order_by(ServerDevice.id).all()

    header = ["ID", "厂商", "型号", "当前模板", "代际", "规格来源",
              "库U数", "库CPU路数", "库内存槽", "库盘位",
              "规格形态", "规格U数", "规格CPU路数", "规格内存槽", "规格盘位", "规格内存代际", "规格双宽GPU",
              "差异项", "依据"]
    out_rows = []
    have = Counter()
    diff = Counter()
    for d in devices:
        fs = fields.get(d.spec_product_id) or []
        f = extract(fs) if fs else None
        diffs = []
        if f:
            for attr, label in COMPARE:
                spec_v, db_v = getattr(f, attr), getattr(d, attr)
                if spec_v is not None:
                    have[label] += 1
                    if db_v is None or float(db_v) != float(spec_v):
                        diffs.append(label)
                        diff[label] += 1
        out_rows.append([
            d.id, d.manufacturer, d.model, d.template_id, d.generation,
            "有" if fs else "无",
            d.rack_units, d.cpu_sockets, d.memory_slots, d.max_drives,
            f.form if f else None, f.rack_units if f else None, f.cpu_sockets if f else None,
            f.memory_slots if f else None, f.max_drives if f else None,
            f"DDR{f.ddr}" if f and f.ddr else None, f.gpu_double if f else None,
            "、".join(diffs) or None,
            "\n".join(f"{k}｜{v}" for k, v in f.evidence.items()) if f else None,
        ])

    wb = Workbook()
    ws = wb.active
    ws.title = "规格核对"
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True)
    red = PatternFill("solid", fgColor="FDE2E1")
    for r in out_rows:
        ws.append(r)
        if r[17]:
            ws.cell(ws.max_row, 18).fill = red
    ws.freeze_panes = "D2"
    for col, w in zip("ABCDEFGHIJKLMNOPQRS", [7, 18, 26, 14, 8, 8, 7, 9, 9, 7, 8, 8, 10, 10, 8, 11, 10, 22, 90]):
        ws.column_dimensions[col].width = w
    args.out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(args.out)

    with_spec = sum(1 for r in out_rows if r[5] == "有")
    print(f"设备 {len(out_rows)} 台，有规格 {with_spec} 台")
    for _, label in COMPARE:
        print(f"  {label}：规格取到 {have[label]} 台，与库值不一致 {diff[label]} 台")
    forms = Counter(r[10] for r in out_rows if r[10])
    print("  规格形态：", dict(forms))
    print(f"  取到内存代际 {sum(1 for r in out_rows if r[15])} 台，双宽 GPU {sum(1 for r in out_rows if r[16])} 台")
    print(f"已输出 {args.out}")
    db.close()


if __name__ == "__main__":
    main()

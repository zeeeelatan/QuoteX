"""删除型号存疑的设备（2026-11-18，按用户确认）。

厂商没有这些型号或代次写法（惠普 BL660c Gen2~Gen7、DL560 Gen2~Gen7、DL160 G7 / Gen7、DL180 Gen7、
DL310、DL580 Gen6、DL350 Gen4 / Gen5、DL370 Gen5、DL465 Gen5，甲骨文 BLADE X6620），按用户确认直接删除，连同型号配置调整一起删。
已删除的 ID 跳过，可重复运行。

默认只预览，加 --apply 写库。用法（在 backend 目录）：
    venv/bin/python scripts/delete_doubtful_models.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment  # noqa: E402

DELETE = {
    938: "BL660c 只有 Gen8、Gen9、Gen10", 939: "BL660c 只有 Gen8、Gen9、Gen10", 940: "BL660c 只有 Gen8、Gen9、Gen10",
    941: "BL660c 只有 Gen8、Gen9、Gen10", 942: "BL660c 只有 Gen8、Gen9、Gen10", 943: "BL660c 只有 Gen8、Gen9、Gen10",
    980: "DL160 无 G7（G6 之后为 Gen8）", 986: "DL160 无 G7（G6 之后为 Gen8）", 999: "DL180 无 G7（G6 之后为 Gen9）",
    1009: "ProLiant 无 DL310 机型",
    1119: "DL560 G1 之后为 Gen8，无 G2~G7", 1120: "DL560 G1 之后为 Gen8，无 G2~G7",
    1121: "DL560 G1 之后为 Gen8，无 G2~G7", 1122: "DL560 G1 之后为 Gen8，无 G2~G7",
    1123: "DL560 G1 之后为 Gen8，无 G2~G7", 1124: "DL560 G1 之后为 Gen8，无 G2~G7",
    1141: "DL580 无 G6（G5 之后为 G7）",
    1999: "无 Sun Blade X6620",
    1025: "ProLiant 无 DL350（疑为 ML350 G4）", 1026: "ProLiant 无 DL350（疑为 ML350 G5）",
    1054: "DL370 只有 G6", 1113: "ProLiant 无 DL465",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        n = 0
        for did, why in DELETE.items():
            d = db.get(ServerDevice, did)
            if d is None:
                print(f"{did}：已删除，跳过")
                continue
            adj = db.query(ServerDeviceAdjustment).filter_by(standard_id=d.standard_id).all() if d.standard_id else []
            print(f"删除 {did} {d.standard_id} {d.manufacturer.split('/')[0]} {d.model}（{d.verify_status}）：{why}"
                  + (f"，连同型号配置 {len(adj)} 条" if adj else ""))
            for a in adj:
                db.delete(a)
            db.delete(d)
            n += 1
        print(f"共删除 {n} 台")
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

"""代际核实采集（2026-11-17 批）需人工确认的 6 台，按用户确认处理。

先运行 apply_gen_collection.py --apply 回填采集结果，再运行本脚本：
- GH200 / GB200 超级芯片整机 3 台 → 专用加速设备（人工定价，不按 Ampere Altra CPU 计价）；
- HPE Apollo70（ThunderX2）→ 按 ALTRA 估价，档次标准；
- 浪潮 NE1008N1（NVIDIA Jetson 边缘盒）→ 工控机；
- 联众 LZ847-GR（AMD 版官网最大 1 颗 EPYC 7763）→ 单路，换 1U 单路模板。
只改与目标不同的字段，可重复运行。之后运行 verify_generations.py --apply。

默认只预览，加 --apply 写库。用法（在 backend 目录）：
    venv/bin/python scripts/resolve_gen_collection_20261117.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402

TODAY = "2026-11-17"
STATUS = "代际采集核实"

DECISIONS = {
    1084: ({"machine_class": "专用加速设备"}, "NVIDIA GH200 超级芯片整机（CPU+GPU 一体），按专用加速设备人工定价"),
    327: ({"machine_class": "专用加速设备"}, "NVIDIA GH200 超级芯片整机（CPU+GPU 一体），按专用加速设备人工定价"),
    1163: ({"machine_class": "专用加速设备"}, "NVIDIA GB200 NVL4 加速刀片，按专用加速设备人工定价"),
    910: ({"generation": "ALTRA", "tier": "标准", "verify_status": STATUS},
          "处理器为 Cavium ThunderX2（Arm），无对应代际，按 ALTRA 估价"),
    1677: ({"machine_class": "工控机", "verify_status": STATUS},
           "元脑 EIS200(NE1008N1) 为 NVIDIA Jetson 边缘计算盒，不按服务器定价"),
    2073: ({"generation": "AMD", "cpu_sockets": 1.0, "template_id": "T-R1-1S-D4", "verify_status": STATUS},
           "AMD 版官网：标配 1 颗 EPYC 7763，最大支持 1 颗；另有 Intel ICX 双路版本"),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        for did, (fields, why) in DECISIONS.items():
            d = db.get(ServerDevice, did)
            diff = [(k, getattr(d, k), v) for k, v in fields.items() if getattr(d, k) != v]
            if not diff:
                print(f"#{did} {d.model}：已处理，跳过")
                continue
            change = "，".join(f"{k} {old}→{new}" for k, old, new in diff)
            for k, _, v in diff:
                setattr(d, k, v)
            d.correction_note = "；".join(x for x in [d.correction_note, f"{TODAY} 代际采集确认：{change}（{why}）"] if x)
            print(f"#{did} {d.model}：{change}")
        if args.apply:
            db.commit()
            print("已写库。下一步：venv/bin/python scripts/verify_generations.py --apply")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

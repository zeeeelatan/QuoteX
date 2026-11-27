"""刀片整框计价参数（D-064，2026-11-20）。默认预览，--apply 写库，可重复运行；已有参数不覆盖（可在参数页改）。

- K_CH_USED：美国翻新商挂牌价折国内二手价，沿用小型机 K_MINI_USED 口径（0.6），采集包 7 回填停产刀箱部件时使用；
- K_ICM_ETH / K_ICM_PT / K_ICM_FC：家族专属互联模块部件未采到前，整框里每个互联模块按「机箱价 × 系数」推算（D 级）。
    venv/bin/python scripts/build_chassis_frames.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import func

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerPricingParam  # noqa: E402

TODAY = "2026-11-20"
SECTION = "刀片整框（D-064，推算待校准）"
PARAMS = {
    "K_CH_USED": ("刀箱部件 美国翻新价 → 国内二手", 0.6,
                  "推算待校准：沿用小型机 K_MINI_USED 口径（美国翻新商挂牌价含质保与渠道加价），待采到国内二手价后比较"),
    "K_ICM_ETH": ("以太网交换模块 / 机箱（每个）", 0.5,
                  "推算待校准：c-Class 二手 VC FlexFabric 约为 c7000 裸箱的 0.3~0.6，新品 VC SE 40Gb 等高于机框本体；"
                  "家族专属部件采到后不再使用"),
    "K_ICM_PT": ("直通模块 / 机箱（每个）", 0.15, "推算待校准：直通模块无交换芯片，约为交换模块的 1/3"),
    "K_ICM_FC": ("FC 模块 / 机箱（每个）", 0.4, "推算待校准：FC 交换模块与以太网交换模块同量级，略低"),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        order = (db.query(func.max(ServerPricingParam.sort_order)).scalar() or 0) + 1
        changed = 0
        if not db.query(ServerPricingParam).filter_by(is_section=True, section=SECTION).first():
            db.add(ServerPricingParam(sort_order=order, is_section=True, section=SECTION, label=SECTION))
            order += 1
            changed += 1
            print(f"参数段 新建「{SECTION}」")
        for name, (label, value, note) in PARAMS.items():
            if db.query(ServerPricingParam).filter_by(name=name).first():
                continue
            db.add(ServerPricingParam(sort_order=order, is_section=False, section=SECTION, name=name, label=label,
                                      value=value, note=f"{TODAY} {note}"))
            order += 1
            changed += 1
            print(f"参数 新建 {name}（{label}）= {value}")
        print(f"共 {changed} 项改动")
        if args.apply and changed:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            if changed:
                print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

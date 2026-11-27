"""回填部件价格采集包 1 的结果（2026-11-18，默认预览，--apply 写库）。

采用：
- Ampere Altra Q80-30：三家渠道新品价 1,580 / 1,675.36 / 1,800.03 美元一致，取中间值 × FX_USD × 1.13；
- NVIDIA L20 / RTX PRO 5000：取后台 GPU 价格表（gpu_price），表里没有的跳过。
不采用：国产 CPU 单条整机成交价反推离散过大；老款 Intel 交回的是海外翻新零售价，与国内二手口径不符（P2 停采）。

用法（在 backend 目录）：
    venv/bin/python scripts/apply_part_collection_20261118.py [--apply]
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerPricingParam, ServerPricingPart  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

DATE = "2026-11-18"
ALTRA_USD = [1580.00, 1675.36, 1800.03]
ALTRA_SOURCES = "CompSource 1,675.36 / Derive 1,580.00 / Neutron 1,800.03 美元（同料号 AC108021002，New）"
# 部件 PN → 后台 GPU 价格表型号（ILIKE 模式）；表里还没有的跳过，录入后重跑即同步
GPU_FROM_TABLE = {"GPU-L20": "L20", "GPU-RTXPRO5000": "RTX PRO 5000%"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    pns = ("CPU-ALTRA", *GPU_FROM_TABLE)
    ctx = build_context(db)
    before = {pn: ctx.part_price(pn) for pn in pns}

    fx = db.query(ServerPricingParam).filter_by(name="FX_USD").one().value
    usd = statistics.median(ALTRA_USD)
    altra = round(usd * fx * 1.13, -2)
    p = db.query(ServerPricingParam).filter_by(name="P_CPU_ALTRA").one()
    if p.value != altra:
        print(f"P_CPU_ALTRA {p.value:,.0f} → {altra:,.0f}（{usd} 美元 × {fx} × 1.13）")
        p.value = altra
        p.note = f"单颗含税。三家渠道新品价中间值 {usd} 美元 × FX_USD × 1.13（{DATE} 采集）。80 核与 128 核不拆"
    part = db.query(ServerPricingPart).filter_by(pn="CPU-ALTRA").one()
    part.price_type, part.price_nature, part.price_date = "渠道新品价", "渠道价", DATE
    part.price_source = f"{ALTRA_SOURCES}，取中间值 × FX_USD × 1.13"

    for pn, model in GPU_FROM_TABLE.items():
        row = db.execute(text("select id, gpu_price, gpu_memory, updated_at::date from gpu_price "
                              "where model ilike :m and manufacturer like '英伟达%' order by updated_at desc limit 1"),
                         {"m": model}).first()
        part = db.query(ServerPricingPart).filter_by(pn=pn).one()
        if row is None:
            print(f"{pn}：GPU 价格表无 {model}，跳过")
            continue
        price = float(row.gpu_price)
        if part.price_value != price:
            print(f"{pn} {part.price_value} → {price:,.0f}（GPU 价格表 #{row.id} {model} {row.gpu_memory}，{row.updated_at}）")
        part.price_value, part.price_type, part.price_nature = price, "GPU价格表", "人工指定"
        part.price_source = f"后台 GPU 价格表 #{row.id} {model} {row.gpu_memory}（{row.updated_at}）"
        part.price_date = str(row.updated_at)
    db.flush()

    after = build_context(db)
    for pn in pns:
        print(f"  计价单价 {pn}: {before[pn]} → {after.part_price(pn)}")
    if args.apply:
        db.commit()
        print("已写库")
    else:
        db.rollback()
        print("预览完成（未写库），加 --apply 写库")
    db.close()


if __name__ == "__main__":
    main()

"""把主机库 H3C D23L（id=1432）迁入存储库 T-SDS-NODE，并归档主机原行。

只动这一台。不改 device_spec_product。运行前应已 pg_dump。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import text

from app.database import SessionLocal
from app.models.server_pricing import ServerDevice
from app.models.storage_pricing import StorageDevice
from app.storage_pricing.engine import load_storage_context

SERVER_ID = 1432
EXPECTED_STD = 150200
TEMPLATE_ID = "T-SDS-NODE"


def next_standard_id(db) -> tuple[str, int]:
    n = db.execute(text(
        "SELECT COALESCE(MAX(CAST(SUBSTRING(standard_id FROM 5) AS INT)), 0) "
        "FROM storage_device WHERE standard_id ~ '^STO-[0-9]+$'"
    )).scalar() or 0
    seq = db.execute(text("SELECT COALESCE(MAX(seq_no), 0) FROM storage_device")).scalar() or 0
    nxt = max(int(n), int(seq)) + 1
    return f"STO-{nxt:05d}", nxt


def main() -> None:
    db = SessionLocal()
    try:
        srv = db.get(ServerDevice, SERVER_ID)
        if srv is None or srv.model != "D23L":
            raise SystemExit(f"server_device {SERVER_ID} 不是 D23L")

        existing = db.query(StorageDevice).filter(
            StorageDevice.manufacturer == srv.manufacturer,
            StorageDevice.model == srv.model,
            StorageDevice.is_archived.is_(False),
        ).first()
        if existing:
            sid, seq = existing.standard_id, existing.seq_no
            print(f"already in storage {sid}")
        else:
            sid, seq = next_standard_id(db)
            page = None
            if srv.spec_product_id:
                page = db.execute(
                    text("SELECT page_url FROM device_spec_product WHERE id = :id"),
                    {"id": srv.spec_product_id},
                ).scalar()
            db.add(StorageDevice(
                seq_no=seq,
                standard_id=sid,
                manufacturer=srv.manufacturer,
                series=srv.series,
                model=srv.model,
                alias=srv.alias,
                category_3="分布式存储",
                storage_family="分布式存储",
                template_id=TEMPLATE_ID,
                original_price=srv.original_price,
                classify_basis="H3C S30000 机柜存储节点（23LFF）；迁自主机库 HC-H0010；挂 T-SDS-NODE",
                verify_status="迁移待核",
                spec_product_id=srv.spec_product_id,
                spec_match_method=srv.spec_match_method,
                original_remark=page or srv.source_url,
                is_archived=False,
                bom_complete=False,
            ))

        srv.is_archived = True
        srv.archive_reason = f"已迁至存储设备库 {sid}"
        db.commit()

        d = db.query(StorageDevice).filter(StorageDevice.standard_id == sid).first()
        ctx = load_storage_context(db)
        res = ctx.compute_device(d)
        got = res.get("standard_price")
        print(
            f"{sid} {d.manufacturer} {d.model} tpl={d.template_id} "
            f"coef={res.get('brand_coef')} std={got} full={res.get('full_price')} "
            f"orig={d.original_price} spec={d.spec_product_id} alias={d.alias!r}"
        )
        print("server", srv.id, srv.is_archived, srv.archive_reason, "class", srv.machine_class)
        if got != EXPECTED_STD:
            raise SystemExit(f"复算 {got} != 预览 {EXPECTED_STD}")
        print("DONE")
    finally:
        db.close()


if __name__ == "__main__":
    main()

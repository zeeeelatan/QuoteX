"""种子：存储模板按入门/中端与 SAS-2/SAS-3 拆分（只补齐，不改挂设备）。

Revision ID: 025
Revises: 024
"""
from __future__ import annotations

from alembic import op

revision = "025"
down_revision = "024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 数据种子走应用层幂等函数：只插入缺失的参数/部件/模板/BOM，
    # 不改写既有 P_STO_* 数值，也不改挂 storage_device。改挂由
    # backend/scripts/apply_storage_tier_templates_20261127.py 显式执行。
    from app.database import SessionLocal
    from app.storage_pricing.tier_templates import ensure_tier_templates

    db = SessionLocal()
    try:
        ensure_tier_templates(db)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def downgrade() -> None:
    # 新模板可能已被设备引用，降级不删除参数/部件/模板，以免破坏报价数据。
    pass

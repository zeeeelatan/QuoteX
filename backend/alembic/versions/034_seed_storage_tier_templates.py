"""种子：存储分档模板（原 025 的数据种子，挪到表结构齐全之后执行）。

Revision ID: 034
Revises: 033
Create Date: 2026-12-11
"""
from __future__ import annotations

from alembic import op


revision = "034"
down_revision = "033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 必须复用 alembic 的连接：迁移在同一事务里执行，另开连接会等
    # 前序迁移未提交的表锁而永久挂起。提交由 alembic 统一完成。
    from sqlalchemy.orm import Session
    from app.models.storage_pricing import StoragePricingTemplate
    from app.storage_pricing.tier_templates import TIER_TEMPLATES, ensure_tier_templates

    db = Session(bind=op.get_bind())
    try:
        # 空库没有基础模板、部件和类别参数，分档模板无从挂靠，交给建库脚本。
        if not db.query(StoragePricingTemplate).count():
            return
        tier_ids = [t[0] for t in TIER_TEMPLATES]
        # 已种过的库（含后续人工停用/删改过部件的库）不再补种，避免把删掉的行加回来。
        if db.query(StoragePricingTemplate).filter(StoragePricingTemplate.template_id.in_(tier_ids)).count():
            return
        ensure_tier_templates(db)
        db.flush()
    finally:
        db.close()


def downgrade() -> None:
    # 新模板可能已被设备引用，降级不删除参数/部件/模板，以免破坏报价数据。
    pass

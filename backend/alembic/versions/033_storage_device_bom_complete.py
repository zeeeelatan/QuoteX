"""存储型号 BOM 是否配齐（D-068 第一步）：未配齐时整单走模板价。

Revision ID: 033
Revises: 032
Create Date: 2026-12-11
"""
from alembic import op


revision = "033"
down_revision = "032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE storage_device ADD COLUMN IF NOT EXISTS bom_complete BOOLEAN NOT NULL DEFAULT true")


def downgrade() -> None:
    op.execute("ALTER TABLE storage_device DROP COLUMN IF EXISTS bom_complete")

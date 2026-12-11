"""Add network_device.alias for retained model names.

Revision ID: 031
Revises: 030
Create Date: 2026-12-10
"""
from alembic import op


revision = "031"
down_revision = "030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE network_device ADD COLUMN IF NOT EXISTS alias TEXT")


def downgrade() -> None:
    op.execute("ALTER TABLE network_device DROP COLUMN IF EXISTS alias")

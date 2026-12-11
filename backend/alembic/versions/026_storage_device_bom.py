"""Add storage_device_bom table for per-model standard & full BOM (D-067 Step 2).

Revision ID: 026
Revises: 025
Create Date: 2026-11-28
"""
from alembic import op
import sqlalchemy as sa


revision = "026"
down_revision = "025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "storage_device_bom" in inspector.get_table_names():
        return
    op.create_table(
        "storage_device_bom",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("standard_id", sa.String(length=64), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pn", sa.String(length=128), nullable=False),
        sa.Column("qty", sa.Float(), nullable=False, server_default="1"),
        sa.Column("full_qty", sa.Float(), nullable=True),
        sa.Column("is_scalable", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_storage_device_bom_standard_id", "storage_device_bom", ["standard_id"])
    op.create_index("ix_storage_device_bom_sort_order", "storage_device_bom", ["sort_order"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "storage_device_bom" not in inspector.get_table_names():
        return
    op.drop_index("ix_storage_device_bom_sort_order", table_name="storage_device_bom")
    op.drop_index("ix_storage_device_bom_standard_id", table_name="storage_device_bom")
    op.drop_table("storage_device_bom")

"""Add verified storage pricing factor columns (cache_gb, media_type, port_speed_gb, tape specs).

Revision ID: 024
Revises: 023
Create Date: 2026-11-27
"""
from alembic import op
import sqlalchemy as sa


revision = "024"
down_revision = "023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "storage_device" not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns("storage_device")}
    additions = [
        ("cache_gb", sa.Float()),
        ("media_type", sa.String(length=32)),
        ("port_speed_gb", sa.Float()),
        ("tape_max_drives", sa.Float()),
        ("tape_max_slots", sa.Float()),
        ("lto_gen", sa.String(length=16)),
    ]
    for name, col_type in additions:
        if name not in cols:
            op.add_column("storage_device", sa.Column(name, col_type, nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "storage_device" not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns("storage_device")}
    for name in ("lto_gen", "tape_max_slots", "tape_max_drives", "port_speed_gb", "media_type", "cache_gb"):
        if name in cols:
            op.drop_column("storage_device", name)

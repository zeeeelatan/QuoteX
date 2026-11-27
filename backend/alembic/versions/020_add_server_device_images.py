"""add server device images and node slots

Revision ID: 020
Revises: 019
Create Date: 2026-11-18
"""
import sqlalchemy as sa
from alembic import op

from app.models.server_pricing import ServerDeviceImage

revision = "020"
down_revision = "019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    ServerDeviceImage.__table__.create(bind=bind, checkfirst=True)
    cols = {c["name"] for c in sa.inspect(bind).get_columns("server_device")}
    if "node_slots" not in cols:
        op.add_column("server_device", sa.Column("node_slots", sa.Float(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in sa.inspect(bind).get_columns("server_device")}
    if "node_slots" in cols:
        op.drop_column("server_device", "node_slots")
    ServerDeviceImage.__table__.drop(bind=bind, checkfirst=True)

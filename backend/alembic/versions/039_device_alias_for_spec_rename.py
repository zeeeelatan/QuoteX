"""安全、动环、存储、软件、其它设备补 alias，供规格改名时保留原型号。

网络设备见 031，主机设备原本就有 alias。

Revision ID: 039
Revises: 038
Create Date: 2026-12-13
"""
from alembic import op


revision = "039"
down_revision = "038"
branch_labels = None
depends_on = None

TABLES = (
    "security_device",
    "facility_device",
    "storage_device",
    "software_device",
    "other_device",
)


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS alias TEXT")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} DROP COLUMN IF EXISTS alias")

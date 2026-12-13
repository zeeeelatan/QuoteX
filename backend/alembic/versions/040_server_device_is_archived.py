"""主机设备库补 is_archived / archive_reason，与其他设备库对齐。

Revision ID: 040
Revises: 039
Create Date: 2026-12-13
"""
from alembic import op


revision = "040"
down_revision = "039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE server_device "
        "ADD COLUMN IF NOT EXISTS is_archived BOOLEAN NOT NULL DEFAULT false"
    )
    op.execute(
        "ALTER TABLE server_device "
        "ADD COLUMN IF NOT EXISTS archive_reason TEXT"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_server_device_is_archived "
        "ON server_device (is_archived)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_server_device_is_archived")
    op.execute("ALTER TABLE server_device DROP COLUMN IF EXISTS archive_reason")
    op.execute("ALTER TABLE server_device DROP COLUMN IF EXISTS is_archived")

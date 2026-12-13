"""存储磁带库：单模块驱动器/槽位上限（识别模块化带库）。

Revision ID: 041
Revises: 040
Create Date: 2026-12-13

模块化磁带库（如 IBM/Lenovo TS4300）按模块堆叠扩展：tape_max_* 是满堆叠上限，
不能直接当模板标配。新增 tape_module_max_drives / tape_module_max_slots 表达单模块上限；
引擎在该字段有值时按「基础模块」标配（半高驱动器标配 ≤3），满配按至多 2 个模块封顶。
"""
from alembic import op
import sqlalchemy as sa


revision = "041"
down_revision = "040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "storage_device" not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns("storage_device")}
    if "tape_module_max_drives" not in cols:
        op.add_column("storage_device", sa.Column("tape_module_max_drives", sa.Float(), nullable=True))
    if "tape_module_max_slots" not in cols:
        op.add_column("storage_device", sa.Column("tape_module_max_slots", sa.Float(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "storage_device" not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns("storage_device")}
    if "tape_module_max_slots" in cols:
        op.drop_column("storage_device", "tape_module_max_slots")
    if "tape_module_max_drives" in cols:
        op.drop_column("storage_device", "tape_module_max_drives")

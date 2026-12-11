"""存储型号代际系数（D-069 写库）。

停产型号与在售同系列共用模板和规格件时，部件价分不开代际。代际系数只乘在控制器和底座
（apply_brand_coef 部件）上，硬盘、缓存等通用件不受影响；空值等于 1。

Revision ID: 037
Revises: 036
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa


revision = "037"
down_revision = "036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("storage_device", sa.Column("generation_coef", sa.Float(), nullable=True))
    op.add_column("storage_device", sa.Column("generation_basis", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("storage_device", "generation_basis")
    op.drop_column("storage_device", "generation_coef")

"""storage pricing params: is_section + nullable name for section header rows

Revision ID: 022
Revises: 021
Create Date: 2026-11-27
"""
import sqlalchemy as sa
from alembic import op

revision = "022"
down_revision = "021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "storage_pricing_param" not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns("storage_pricing_param")}
    if "is_section" not in cols:
        op.add_column(
            "storage_pricing_param",
            sa.Column("is_section", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
        op.alter_column("storage_pricing_param", "is_section", server_default=None)
    # 分组标题行没有参数名，需允许为空（UNIQUE 仍约束非空名称）
    op.alter_column("storage_pricing_param", "name", existing_type=sa.String(64), nullable=True)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "storage_pricing_param" not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns("storage_pricing_param")}
    if "is_section" in cols:
        op.drop_column("storage_pricing_param", "is_section")
    # 标题行若仍存在，恢复非空会失败，故降级时仅保留可空名称

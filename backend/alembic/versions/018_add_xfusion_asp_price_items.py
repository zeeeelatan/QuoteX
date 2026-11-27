"""add xfusion asp downstream price catalog

Revision ID: 018
Revises: 017
Create Date: 2026-11-04
"""

from alembic import op
import sqlalchemy as sa


revision = "018"
down_revision = "017"
branch_labels = None
depends_on = None


def _table_exists(conn, table_name: str) -> bool:
    return conn.execute(
        sa.text(
            """
            SELECT 1
            FROM information_schema.tables
            WHERE table_name = :table_name
            """
        ),
        {"table_name": table_name},
    ).fetchone() is not None


def upgrade() -> None:
    conn = op.get_bind()
    if _table_exists(conn, "xfusion_asp_price_item"):
        return
    op.create_table(
        "xfusion_asp_price_item",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("item_code", sa.String(length=32), nullable=False),
        sa.Column("excel_row", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(length=64), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=True),
        sa.Column("item_name", sa.String(length=255), nullable=False),
        sa.Column("industry", sa.String(length=64), nullable=True),
        sa.Column("level", sa.String(length=32), nullable=True),
        sa.Column("unit", sa.String(length=32), nullable=True),
        sa.Column("price_untaxed", sa.Numeric(20, 10), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_xfusion_asp_price_item_id", "xfusion_asp_price_item", ["id"])
    op.create_index("ix_xfusion_asp_price_item_item_code", "xfusion_asp_price_item", ["item_code"], unique=True)
    op.create_index("ix_xfusion_asp_price_item_section", "xfusion_asp_price_item", ["section"])
    op.create_index("ix_xfusion_asp_price_item_category", "xfusion_asp_price_item", ["category"])
    op.create_index(
        "ix_xfusion_asp_price_item_section_category",
        "xfusion_asp_price_item",
        ["section", "category"],
    )


def downgrade() -> None:
    conn = op.get_bind()
    if not _table_exists(conn, "xfusion_asp_price_item"):
        return
    op.drop_index("ix_xfusion_asp_price_item_section_category", table_name="xfusion_asp_price_item")
    op.drop_index("ix_xfusion_asp_price_item_category", table_name="xfusion_asp_price_item")
    op.drop_index("ix_xfusion_asp_price_item_section", table_name="xfusion_asp_price_item")
    op.drop_index("ix_xfusion_asp_price_item_item_code", table_name="xfusion_asp_price_item")
    op.drop_index("ix_xfusion_asp_price_item_id", table_name="xfusion_asp_price_item")
    op.drop_table("xfusion_asp_price_item")

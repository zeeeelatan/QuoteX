"""Add security_pricing tables for 安全设备库 & 安全定价模型.

Revision ID: 028
Revises: 027
Create Date: 2026-11-28
"""
from alembic import op
import sqlalchemy as sa


revision = "028"
down_revision = "027"
branch_labels = None
depends_on = None


def _table_exists(name: str) -> bool:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    return name in insp.get_table_names()


def upgrade() -> None:
    if not _table_exists("security_pricing_param"):
        op.create_table(
            "security_pricing_param",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("section", sa.String(128), nullable=True),
            sa.Column("name", sa.String(64), nullable=False, unique=True),
            sa.Column("label", sa.String(255), nullable=True),
            sa.Column("value", sa.Float(), nullable=True),
            sa.Column("formula", sa.Text(), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_security_pricing_param_name", "security_pricing_param", ["name"], unique=True)
        op.create_index("ix_security_pricing_param_sort", "security_pricing_param", ["sort_order"])

    if not _table_exists("security_pricing_part"):
        op.create_table(
            "security_pricing_part",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("pn", sa.String(128), nullable=False, unique=True),
            sa.Column("part_class", sa.String(64), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("apply_brand_coef", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("price_value", sa.Float(), nullable=True),
            sa.Column("price_formula", sa.Text(), nullable=True),
            sa.Column("price_nature", sa.String(32), nullable=True),
            sa.Column("price_source", sa.Text(), nullable=True),
            sa.Column("price_date", sa.String(32), nullable=True),
            sa.Column("remark", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_security_pricing_part_pn", "security_pricing_part", ["pn"], unique=True)
        op.create_index("ix_security_pricing_part_cls", "security_pricing_part", ["part_class"])

    if not _table_exists("security_pricing_template"):
        op.create_table(
            "security_pricing_template",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("template_id", sa.String(64), nullable=False, unique=True),
            sa.Column("family", sa.String(64), nullable=False),
            sa.Column("name", sa.String(128), nullable=False),
            sa.Column("standard_config", sa.Text(), nullable=True),
            sa.Column("std_unit_count", sa.Float(), nullable=True),
            sa.Column("full_unit_count", sa.Float(), nullable=True),
            sa.Column("unit_label", sa.String(32), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_security_pricing_tpl_id", "security_pricing_template", ["template_id"], unique=True)
        op.create_index("ix_security_pricing_tpl_fam", "security_pricing_template", ["family"])

    if not _table_exists("security_pricing_bom"):
        op.create_table(
            "security_pricing_bom",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("template_id", sa.String(64), nullable=False),
            sa.Column("pn", sa.String(128), nullable=False),
            sa.Column("qty", sa.Float(), nullable=False, server_default="1.0"),
            sa.Column("full_qty", sa.Float(), nullable=True),
            sa.Column("is_scalable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_security_pricing_bom_tpl", "security_pricing_bom", ["template_id"])

    if not _table_exists("security_pricing_brand"):
        op.create_table(
            "security_pricing_brand",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("manufacturer", sa.String(128), nullable=False, unique=True),
            sa.Column("tier_label", sa.String(64), nullable=True),
            sa.Column("coefficient", sa.Float(), nullable=False, server_default="1.0"),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_security_pricing_brand_mfr", "security_pricing_brand", ["manufacturer"], unique=True)

    if not _table_exists("security_device"):
        op.create_table(
            "security_device",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("seq_no", sa.Integer(), nullable=True),
            sa.Column("standard_id", sa.String(64), nullable=True, unique=True),
            sa.Column("source_sheet", sa.String(64), nullable=True),
            sa.Column("manufacturer", sa.String(128), nullable=False),
            sa.Column("series", sa.String(128), nullable=True),
            sa.Column("model", sa.String(256), nullable=False),
            sa.Column("category_3", sa.String(64), nullable=True),
            sa.Column("verified_subclass", sa.String(128), nullable=True),
            sa.Column("security_family", sa.String(64), nullable=True),
            sa.Column("template_id", sa.String(64), nullable=True),
            sa.Column("original_price", sa.Float(), nullable=True),
            sa.Column("classify_basis", sa.Text(), nullable=True),
            sa.Column("verify_status", sa.String(64), nullable=True, server_default="模型初算"),
            sa.Column("spec_product_id", sa.Integer(), nullable=True),
            sa.Column("spec_match_method", sa.String(32), nullable=True),
            sa.Column("rack_units", sa.Float(), nullable=True),
            sa.Column("form_factor", sa.String(64), nullable=True),
            sa.Column("expansion_slots", sa.Integer(), nullable=True),
            sa.Column("fw_throughput_gbps", sa.Float(), nullable=True),
            sa.Column("threat_throughput_gbps", sa.Float(), nullable=True),
            sa.Column("max_connections_w", sa.Float(), nullable=True),
            sa.Column("cps_w", sa.Float(), nullable=True),
            sa.Column("storage_tb", sa.Float(), nullable=True),
            sa.Column("interface_spec", sa.Text(), nullable=True),
            sa.Column("power_spec", sa.String(128), nullable=True),
            sa.Column("spec_summary", sa.Text(), nullable=True),
            sa.Column("source_level", sa.String(16), nullable=True),
            sa.Column("source_url", sa.Text(), nullable=True),
            sa.Column("evidence_file", sa.String(256), nullable=True),
            sa.Column("release_lifecycle", sa.String(128), nullable=True),
            sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("archive_reason", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_security_device_sid", "security_device", ["standard_id"], unique=True)
        op.create_index("ix_security_device_mfr", "security_device", ["manufacturer"])
        op.create_index("ix_security_device_fam", "security_device", ["security_family"])
        op.create_index("ix_security_device_tpl", "security_device", ["template_id"])
        op.create_index("ix_security_device_spec", "security_device", ["spec_product_id"])

    if not _table_exists("security_device_adjustment"):
        op.create_table(
            "security_device_adjustment",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("standard_id", sa.String(64), nullable=False),
            sa.Column("action", sa.String(16), nullable=False),
            sa.Column("pn", sa.String(128), nullable=True),
            sa.Column("new_pn", sa.String(128), nullable=True),
            sa.Column("qty", sa.Float(), nullable=True),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("operator", sa.String(64), nullable=True),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_security_dev_adj_sid", "security_device_adjustment", ["standard_id"])


def downgrade() -> None:
    for tbl in (
        "security_device_adjustment",
        "security_device",
        "security_pricing_brand",
        "security_pricing_bom",
        "security_pricing_template",
        "security_pricing_part",
        "security_pricing_param",
    ):
        if _table_exists(tbl):
            op.drop_table(tbl)

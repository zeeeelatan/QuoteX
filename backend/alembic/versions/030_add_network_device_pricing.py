"""Add network_pricing tables for 网络设备库 & 网络定价模型.

Revision ID: 030
Revises: 029
Create Date: 2026-11-28
"""
from alembic import op
import sqlalchemy as sa


revision = "030"
down_revision = "029"
branch_labels = None
depends_on = None


def _table_exists(name: str) -> bool:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    return name in insp.get_table_names()


def upgrade() -> None:
    if not _table_exists("network_pricing_param"):
        op.create_table(
            "network_pricing_param",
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
        op.create_index("ix_network_pricing_param_name", "network_pricing_param", ["name"], unique=True)
        op.create_index("ix_network_pricing_param_sort", "network_pricing_param", ["sort_order"])

    if not _table_exists("network_pricing_part"):
        op.create_table(
            "network_pricing_part",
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
        op.create_index("ix_network_pricing_part_pn", "network_pricing_part", ["pn"], unique=True)
        op.create_index("ix_network_pricing_part_cls", "network_pricing_part", ["part_class"])

    if not _table_exists("network_pricing_template"):
        op.create_table(
            "network_pricing_template",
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
        op.create_index("ix_network_pricing_tpl_id", "network_pricing_template", ["template_id"], unique=True)
        op.create_index("ix_network_pricing_tpl_fam", "network_pricing_template", ["family"])

    if not _table_exists("network_pricing_bom"):
        op.create_table(
            "network_pricing_bom",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("template_id", sa.String(64), nullable=False),
            sa.Column("pn", sa.String(128), nullable=False),
            sa.Column("qty", sa.Float(), nullable=False, server_default="1.0"),
            sa.Column("full_qty", sa.Float(), nullable=True),
            sa.Column("is_scalable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_network_pricing_bom_tpl", "network_pricing_bom", ["template_id"])

    if not _table_exists("network_pricing_brand"):
        op.create_table(
            "network_pricing_brand",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("manufacturer", sa.String(128), nullable=False, unique=True),
            sa.Column("tier_label", sa.String(64), nullable=True),
            sa.Column("coefficient", sa.Float(), nullable=False, server_default="1.0"),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_network_pricing_brand_mfr", "network_pricing_brand", ["manufacturer"], unique=True)

    if not _table_exists("network_device"):
        op.create_table(
            "network_device",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("seq_no", sa.Integer(), nullable=True),
            sa.Column("standard_id", sa.String(64), nullable=True, unique=True),
            sa.Column("source_sheet", sa.String(64), nullable=True),
            sa.Column("manufacturer", sa.String(128), nullable=False),
            sa.Column("series", sa.String(128), nullable=True),
            sa.Column("model", sa.String(256), nullable=False),
            sa.Column("category_3", sa.String(64), nullable=True),
            sa.Column("verified_subclass", sa.String(128), nullable=True),
            sa.Column("network_family", sa.String(64), nullable=True),
            sa.Column("template_id", sa.String(64), nullable=True),
            sa.Column("original_price", sa.Float(), nullable=True),
            sa.Column("classify_basis", sa.Text(), nullable=True),
            sa.Column("verify_status", sa.String(64), nullable=True, server_default="模型初算"),
            sa.Column("spec_product_id", sa.Integer(), nullable=True),
            sa.Column("spec_match_method", sa.String(32), nullable=True),
            sa.Column("rack_units", sa.Float(), nullable=True),
            sa.Column("form_factor", sa.String(64), nullable=True),
            sa.Column("expansion_slots", sa.Integer(), nullable=True),
            sa.Column("downlink_ports", sa.String(256), nullable=True),
            sa.Column("uplink_ports", sa.String(256), nullable=True),
            sa.Column("is_poe", sa.Boolean(), nullable=True, server_default=sa.text("false")),
            sa.Column("poe_power_w", sa.Float(), nullable=True),
            sa.Column("switching_cap_gbps", sa.Float(), nullable=True),
            sa.Column("forwarding_mpps", sa.Float(), nullable=True),
            sa.Column("max_ap_count", sa.Integer(), nullable=True),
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
        op.create_index("ix_network_device_sid", "network_device", ["standard_id"], unique=True)
        op.create_index("ix_network_device_mfr", "network_device", ["manufacturer"])
        op.create_index("ix_network_device_fam", "network_device", ["network_family"])
        op.create_index("ix_network_device_tpl", "network_device", ["template_id"])
        op.create_index("ix_network_device_spec", "network_device", ["spec_product_id"])

    if not _table_exists("network_device_adjustment"):
        op.create_table(
            "network_device_adjustment",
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
        op.create_index("ix_network_dev_adj_sid", "network_device_adjustment", ["standard_id"])


def downgrade() -> None:
    for tbl in (
        "network_device_adjustment",
        "network_device",
        "network_pricing_brand",
        "network_pricing_bom",
        "network_pricing_template",
        "network_pricing_part",
        "network_pricing_param",
    ):
        if _table_exists(tbl):
            op.drop_table(tbl)

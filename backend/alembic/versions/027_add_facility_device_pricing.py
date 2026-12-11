"""Add facility device pricing tables (7 tables for Power & Environment devices).

Revision ID: 027
Revises: 026
Create Date: 2026-11-28
"""
from alembic import op
import sqlalchemy as sa


revision = "027"
down_revision = "026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())

    if "facility_pricing_param" not in existing:
        op.create_table(
            "facility_pricing_param",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("section", sa.String(length=128)),
            sa.Column("name", sa.String(length=64), nullable=False, unique=True),
            sa.Column("label", sa.String(length=255)),
            sa.Column("value", sa.Float()),
            sa.Column("formula", sa.Text()),
            sa.Column("note", sa.Text()),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_facility_pricing_param_name", "facility_pricing_param", ["name"])

    if "facility_pricing_part" not in existing:
        op.create_table(
            "facility_pricing_part",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("pn", sa.String(length=128), nullable=False, unique=True),
            sa.Column("part_class", sa.String(length=64)),
            sa.Column("description", sa.Text()),
            sa.Column("apply_brand_coef", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("price_value", sa.Float()),
            sa.Column("price_formula", sa.Text()),
            sa.Column("price_nature", sa.String(length=32)),
            sa.Column("price_source", sa.Text()),
            sa.Column("price_date", sa.String(length=32)),
            sa.Column("remark", sa.Text()),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_facility_pricing_part_pn", "facility_pricing_part", ["pn"])

    if "facility_pricing_template" not in existing:
        op.create_table(
            "facility_pricing_template",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("template_id", sa.String(length=64), nullable=False, unique=True),
            sa.Column("family", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=128), nullable=False),
            sa.Column("standard_config", sa.Text()),
            sa.Column("std_unit_count", sa.Float()),
            sa.Column("full_unit_count", sa.Float()),
            sa.Column("unit_label", sa.String(length=32)),
            sa.Column("note", sa.Text()),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_facility_pricing_template_tid", "facility_pricing_template", ["template_id"])

    if "facility_pricing_bom" not in existing:
        op.create_table(
            "facility_pricing_bom",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("template_id", sa.String(length=64), nullable=False),
            sa.Column("pn", sa.String(length=128), nullable=False),
            sa.Column("qty", sa.Float(), nullable=False, server_default="1"),
            sa.Column("full_qty", sa.Float()),
            sa.Column("is_scalable", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_facility_pricing_bom_tid", "facility_pricing_bom", ["template_id"])

    if "facility_pricing_brand" not in existing:
        op.create_table(
            "facility_pricing_brand",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("manufacturer", sa.String(length=128), nullable=False, unique=True),
            sa.Column("tier_label", sa.String(length=64)),
            sa.Column("coefficient", sa.Float(), nullable=False, server_default="1"),
            sa.Column("note", sa.Text()),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )

    if "facility_device" not in existing:
        op.create_table(
            "facility_device",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("seq_no", sa.Integer()),
            sa.Column("standard_id", sa.String(length=64), unique=True),
            sa.Column("source_sheet", sa.String(length=64)),
            sa.Column("manufacturer", sa.String(length=128), nullable=False),
            sa.Column("series", sa.String(length=128)),
            sa.Column("model", sa.String(length=256), nullable=False),
            sa.Column("category_3", sa.String(length=64)),
            sa.Column("verified_subclass", sa.String(length=128)),
            sa.Column("facility_family", sa.String(length=64)),
            sa.Column("template_id", sa.String(length=64)),
            sa.Column("original_price", sa.Float()),
            sa.Column("classify_basis", sa.Text()),
            sa.Column("verify_status", sa.String(length=64), server_default="模型初算"),
            sa.Column("spec_product_id", sa.Integer()),
            sa.Column("spec_match_method", sa.String(length=32)),
            sa.Column("rack_units", sa.Float()),
            sa.Column("capacity_kva", sa.Float()),
            sa.Column("capacity_kw", sa.Float()),
            sa.Column("cooling_kw", sa.Float()),
            sa.Column("phase_type", sa.String(length=64)),
            sa.Column("topology_or_cooling", sa.String(length=128)),
            sa.Column("module_spec", sa.String(length=128)),
            sa.Column("spec_summary", sa.Text()),
            sa.Column("source_level", sa.String(length=16)),
            sa.Column("source_url", sa.Text()),
            sa.Column("evidence_file", sa.String(length=256)),
            sa.Column("release_lifecycle", sa.String(length=128)),
            sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("archive_reason", sa.Text()),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_facility_device_standard_id", "facility_device", ["standard_id"])
        op.create_index("ix_facility_device_mfr", "facility_device", ["manufacturer"])
        op.create_index("ix_facility_device_family", "facility_device", ["facility_family"])
        op.create_index("ix_facility_device_template_id", "facility_device", ["template_id"])

    if "facility_device_adjustment" not in existing:
        op.create_table(
            "facility_device_adjustment",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("standard_id", sa.String(length=64), nullable=False),
            sa.Column("action", sa.String(length=16), nullable=False),
            sa.Column("pn", sa.String(length=128)),
            sa.Column("new_pn", sa.String(length=128)),
            sa.Column("qty", sa.Float()),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("operator", sa.String(length=64)),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_facility_device_adj_sid", "facility_device_adjustment", ["standard_id"])


def downgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    for tbl in (
        "facility_device_adjustment",
        "facility_device",
        "facility_pricing_brand",
        "facility_pricing_bom",
        "facility_pricing_template",
        "facility_pricing_part",
        "facility_pricing_param",
    ):
        if tbl in existing:
            op.drop_table(tbl)

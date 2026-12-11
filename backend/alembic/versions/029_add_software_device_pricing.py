"""Add software_pricing tables for 软件产品库 & 软件定价模型.

Revision ID: 029
Revises: 028
Create Date: 2026-11-28
"""
from alembic import op
import sqlalchemy as sa


revision = "029"
down_revision = "028"
branch_labels = None
depends_on = None


def _table_exists(name: str) -> bool:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    return name in insp.get_table_names()


def upgrade() -> None:
    if not _table_exists("software_pricing_param"):
        op.create_table(
            "software_pricing_param",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("section", sa.String(128), nullable=True),
            sa.Column("name", sa.String(64), nullable=False, unique=True),
            sa.Column("label", sa.String(255), nullable=True),
            sa.Column("value", sa.Float(), nullable=True),
            sa.Column("formula", sa.Text(), nullable=True),
            sa.Column("calib_type", sa.String(128), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_software_pricing_param_name", "software_pricing_param", ["name"], unique=True)
        op.create_index("ix_software_pricing_param_sort", "software_pricing_param", ["sort_order"])

    if not _table_exists("software_pricing_part"):
        op.create_table(
            "software_pricing_part",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("pn", sa.String(128), nullable=False, unique=True),
            sa.Column("part_class", sa.String(64), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("apply_brand_coef", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("price_value", sa.Float(), nullable=True),
            sa.Column("price_formula", sa.Text(), nullable=True),
            sa.Column("metric_unit", sa.String(128), nullable=True),
            sa.Column("price_nature", sa.String(64), nullable=True),
            sa.Column("price_source", sa.Text(), nullable=True),
            sa.Column("price_date", sa.String(32), nullable=True),
            sa.Column("remark", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_software_pricing_part_pn", "software_pricing_part", ["pn"], unique=True)
        op.create_index("ix_software_pricing_part_cls", "software_pricing_part", ["part_class"])

    if not _table_exists("software_pricing_template"):
        op.create_table(
            "software_pricing_template",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("template_id", sa.String(64), nullable=False, unique=True),
            sa.Column("family", sa.String(64), nullable=False),
            sa.Column("name", sa.String(128), nullable=False),
            sa.Column("software_nature", sa.String(64), nullable=True),
            sa.Column("metric_unit", sa.String(128), nullable=True),
            sa.Column("standard_config", sa.Text(), nullable=True),
            sa.Column("full_config", sa.Text(), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_software_pricing_tpl_id", "software_pricing_template", ["template_id"], unique=True)
        op.create_index("ix_software_pricing_tpl_fam", "software_pricing_template", ["family"])

    if not _table_exists("software_pricing_bom"):
        op.create_table(
            "software_pricing_bom",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("template_id", sa.String(64), nullable=False),
            sa.Column("pn", sa.String(128), nullable=False),
            sa.Column("qty", sa.Float(), nullable=False, server_default="1.0"),
            sa.Column("full_qty", sa.Float(), nullable=True),
            sa.Column("is_scalable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_software_pricing_bom_tpl", "software_pricing_bom", ["template_id"])

    if not _table_exists("software_pricing_brand"):
        op.create_table(
            "software_pricing_brand",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("manufacturer", sa.String(128), nullable=False, unique=True),
            sa.Column("tier_label", sa.String(64), nullable=True),
            sa.Column("coefficient", sa.Float(), nullable=False, server_default="1.0"),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_software_pricing_brand_mfr", "software_pricing_brand", ["manufacturer"], unique=True)

    if not _table_exists("software_device"):
        op.create_table(
            "software_device",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("seq_no", sa.Integer(), nullable=True),
            sa.Column("standard_id", sa.String(64), nullable=True, unique=True),
            sa.Column("orig_row", sa.Integer(), nullable=True),
            sa.Column("group_id", sa.String(32), nullable=True),
            sa.Column("manufacturer", sa.String(128), nullable=False),
            sa.Column("series", sa.String(128), nullable=True),
            sa.Column("model", sa.String(256), nullable=False),
            sa.Column("canonical_name", sa.String(256), nullable=True),
            sa.Column("scenario", sa.String(64), nullable=True),
            sa.Column("category_2", sa.String(64), nullable=True),
            sa.Column("category_3", sa.String(64), nullable=True),
            sa.Column("device_grade", sa.String(32), nullable=True),
            sa.Column("orig_remark", sa.Text(), nullable=True),
            sa.Column("software_nature", sa.String(64), nullable=True),
            sa.Column("in_standalone_pricing", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("software_family", sa.String(64), nullable=True),
            sa.Column("template_id", sa.String(64), nullable=True),
            sa.Column("original_price", sa.Float(), nullable=True),
            sa.Column("license_mode", sa.String(128), nullable=True),
            sa.Column("metric_unit", sa.String(128), nullable=True),
            sa.Column("std_scope_desc", sa.Text(), nullable=True),
            sa.Column("serviceability", sa.String(64), nullable=True),
            sa.Column("root_cause_tag", sa.String(128), nullable=True),
            sa.Column("classify_basis", sa.Text(), nullable=True),
            sa.Column("verify_status", sa.String(64), nullable=True, server_default="专家知识补全"),
            sa.Column("spec_product_id", sa.Integer(), nullable=True),
            sa.Column("spec_match_method", sa.String(32), nullable=True),
            sa.Column("ga_date", sa.String(64), nullable=True),
            sa.Column("eos_date", sa.String(64), nullable=True),
            sa.Column("eosl_date", sa.String(64), nullable=True),
            sa.Column("lifecycle_status", sa.String(64), nullable=True),
            sa.Column("lifecycle_basis", sa.Text(), nullable=True),
            sa.Column("spec_summary", sa.Text(), nullable=True),
            sa.Column("source_level", sa.String(32), nullable=True),
            sa.Column("source_url", sa.Text(), nullable=True),
            sa.Column("evidence_file", sa.String(256), nullable=True),
            sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("archive_reason", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        op.create_index("ix_software_device_sid", "software_device", ["standard_id"], unique=True)
        op.create_index("ix_software_device_mfr", "software_device", ["manufacturer"])
        op.create_index("ix_software_device_nat", "software_device", ["software_nature"])
        op.create_index("ix_software_device_fam", "software_device", ["software_family"])
        op.create_index("ix_software_device_tpl", "software_device", ["template_id"])
        op.create_index("ix_software_device_spec", "software_device", ["spec_product_id"])

    if not _table_exists("software_device_adjustment"):
        op.create_table(
            "software_device_adjustment",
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
        op.create_index("ix_software_device_adj_sid", "software_device_adjustment", ["standard_id"])


def downgrade() -> None:
    for tbl in (
        "software_device_adjustment",
        "software_device",
        "software_pricing_brand",
        "software_pricing_bom",
        "software_pricing_template",
        "software_pricing_part",
        "software_pricing_param",
    ):
        if _table_exists(tbl):
            op.drop_table(tbl)

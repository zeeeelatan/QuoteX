"""存储部件库两层（D-068 第一步）：部件层级/归属/品牌/类别参数 + 类别参数定义表。

Revision ID: 032
Revises: 031
Create Date: 2026-12-11
"""
from alembic import op


revision = "032"
down_revision = "031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE storage_pricing_part ADD COLUMN IF NOT EXISTS layer VARCHAR(16)")
    op.execute("ALTER TABLE storage_pricing_part ADD COLUMN IF NOT EXISTS spec_pn VARCHAR(128)")
    op.execute("ALTER TABLE storage_pricing_part ADD COLUMN IF NOT EXISTS brand VARCHAR(128)")
    op.execute("ALTER TABLE storage_pricing_part ADD COLUMN IF NOT EXISTS attrs JSONB NOT NULL DEFAULT '{}'::jsonb")
    op.execute("CREATE INDEX IF NOT EXISTS ix_storage_pricing_part_layer ON storage_pricing_part (layer)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_storage_pricing_part_spec_pn ON storage_pricing_part (spec_pn)")
    op.execute("""
        DO $$ BEGIN
            ALTER TABLE storage_pricing_part ADD CONSTRAINT ck_storage_pricing_part_layer
                CHECK (layer IS NULL OR layer IN ('规格件', '具体件', '独有件'));
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS storage_part_class_param (
            id SERIAL PRIMARY KEY,
            part_class VARCHAR(64) NOT NULL,
            param_key VARCHAR(64) NOT NULL,
            label VARCHAR(64) NOT NULL,
            unit VARCHAR(16),
            value_type VARCHAR(16) NOT NULL DEFAULT '文本',
            enum_values JSONB,
            is_required BOOLEAN NOT NULL DEFAULT FALSE,
            is_spec_basis BOOLEAN NOT NULL DEFAULT FALSE,
            sort_order INTEGER NOT NULL DEFAULT 0,
            note TEXT,
            updated_at TIMESTAMP DEFAULT now(),
            CONSTRAINT uq_storage_part_class_param UNIQUE (part_class, param_key),
            CONSTRAINT ck_storage_part_class_param_type CHECK (value_type IN ('数值', '枚举', '文本', '布尔'))
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_storage_part_class_param_class ON storage_part_class_param (part_class)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS storage_part_class_param")
    op.execute("ALTER TABLE storage_pricing_part DROP CONSTRAINT IF EXISTS ck_storage_pricing_part_layer")
    op.execute("DROP INDEX IF EXISTS ix_storage_pricing_part_spec_pn")
    op.execute("DROP INDEX IF EXISTS ix_storage_pricing_part_layer")
    for col in ("attrs", "brand", "spec_pn", "layer"):
        op.execute(f"ALTER TABLE storage_pricing_part DROP COLUMN IF EXISTS {col}")

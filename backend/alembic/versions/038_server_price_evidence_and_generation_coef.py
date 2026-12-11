"""主机部件价格证据外键与型号代际系数（D-069 主机方案 B）。

- server_pricing_part 加 price_evidence_id / spare_evidence_id，照存储 035。
- server_device 加 generation_coef（空 = 1，只乘底座）。generation_basis 列已存在，
  主机上仍表示代际核实依据（规格处理器等），与存储上「代际系数说明」不同义，本迁移不改。

Revision ID: 038
Revises: 037
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa


revision = "038"
down_revision = "037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for col in ("price_evidence_id", "spare_evidence_id"):
        op.execute(f"ALTER TABLE server_pricing_part ADD COLUMN IF NOT EXISTS {col} INTEGER")
        op.execute(f"""
            DO $$ BEGIN
                ALTER TABLE server_pricing_part ADD CONSTRAINT fk_server_pricing_part_{col}
                    FOREIGN KEY ({col}) REFERENCES part_price_evidence (id) ON DELETE SET NULL;
            EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        """)
    op.execute("ALTER TABLE server_device ADD COLUMN IF NOT EXISTS generation_coef DOUBLE PRECISION")


def downgrade() -> None:
    op.execute("ALTER TABLE server_device DROP COLUMN IF EXISTS generation_coef")
    for col in ("spare_evidence_id", "price_evidence_id"):
        op.execute(f"ALTER TABLE server_pricing_part DROP CONSTRAINT IF EXISTS fk_server_pricing_part_{col}")
        op.execute(f"ALTER TABLE server_pricing_part DROP COLUMN IF EXISTS {col}")

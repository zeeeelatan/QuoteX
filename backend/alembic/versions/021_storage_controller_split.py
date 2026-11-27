"""storage pricing tables baseline + explicit controller count columns

存储定价 7 张表此前由脚本 create_all 建立，这里以 checkfirst 方式纳入迁移体系，
并为 storage_device 增加控制器显式计价字段（controller_count / max_controllers / controller_basis）。

Revision ID: 021
Revises: 020
Create Date: 2026-11-27
"""
import sqlalchemy as sa
from alembic import op

from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceAdjustment,
    StoragePricingBom,
    StoragePricingBrand,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)

revision = "021"
down_revision = "020"
branch_labels = None
depends_on = None

NEW_COLUMNS = [
    ("controller_count", sa.Float()),
    ("max_controllers", sa.Float()),
    ("controller_basis", sa.Text()),
]


def upgrade() -> None:
    bind = op.get_bind()
    for model in (
        StoragePricingParam,
        StoragePricingPart,
        StoragePricingTemplate,
        StoragePricingBom,
        StoragePricingBrand,
        StorageDevice,
        StorageDeviceAdjustment,
    ):
        model.__table__.create(bind=bind, checkfirst=True)
    cols = {c["name"] for c in sa.inspect(bind).get_columns("storage_device")}
    for name, col_type in NEW_COLUMNS:
        if name not in cols:
            op.add_column("storage_device", sa.Column(name, col_type, nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in sa.inspect(bind).get_columns("storage_device")}
    for name, _ in NEW_COLUMNS:
        if name in cols:
            op.drop_column("storage_device", name)

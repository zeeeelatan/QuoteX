"""add other device pricing model tables (KVM/KMM/NTP/Serial/USB/SDN)

Revision ID: 023
Revises: 022
Create Date: 2026-11-27
"""
from alembic import op

from app.models.other_pricing import (
    OtherDevice,
    OtherDeviceAdjustment,
    OtherPricingBom,
    OtherPricingBrand,
    OtherPricingParam,
    OtherPricingPart,
    OtherPricingTemplate,
)

revision = "023"
down_revision = "022"
branch_labels = None
depends_on = None

TABLES = (
    OtherPricingParam,
    OtherPricingPart,
    OtherPricingTemplate,
    OtherPricingBom,
    OtherPricingBrand,
    OtherDevice,
    OtherDeviceAdjustment,
)


def upgrade() -> None:
    bind = op.get_bind()
    for model in TABLES:
        model.__table__.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for model in reversed(TABLES):
        model.__table__.drop(bind=bind, checkfirst=True)

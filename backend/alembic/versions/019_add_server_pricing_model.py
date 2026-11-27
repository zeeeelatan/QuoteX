"""add server pricing model and server device library

Revision ID: 019
Revises: 018
Create Date: 2026-11-11
"""
from alembic import op

from app.models.server_pricing import (
    ServerDevice, ServerPricingBom, ServerPricingBrand, ServerPricingCpuMap,
    ServerPricingFieldNote, ServerPricingFrame, ServerPricingParam, ServerPricingPart,
    ServerPricingTemplate,
)

revision = "019"
down_revision = "018"
branch_labels = None
depends_on = None

TABLES = [
    ServerPricingParam, ServerPricingPart, ServerPricingCpuMap, ServerPricingTemplate,
    ServerPricingBom, ServerPricingFrame, ServerPricingFieldNote, ServerPricingBrand, ServerDevice,
]


def upgrade() -> None:
    bind = op.get_bind()
    for model in TABLES:
        model.__table__.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for model in reversed(TABLES):
        model.__table__.drop(bind=bind, checkfirst=True)

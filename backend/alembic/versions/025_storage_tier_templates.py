"""种子：存储模板按入门/中端与 SAS-2/SAS-3 拆分（只补齐，不改挂设备）。

Revision ID: 025
Revises: 024
"""
from __future__ import annotations


revision = "025"
down_revision = "024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 种子已移到 034：种子函数使用当前 ORM 模型，依赖 032 才加的部件层级字段，
    # 在这里执行会因列/表尚不存在而失败。
    pass


def downgrade() -> None:
    pass

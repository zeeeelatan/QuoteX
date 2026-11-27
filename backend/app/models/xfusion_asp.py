"""超聚变 ASP 框架下游基准价

来源：2026-2029年超聚变中国ASP框架采购服务条目及基准价。
含税价不入库，统一按未税价 × 1.06 计算，与原表 F 列公式一致。
"""
from sqlalchemy import Column, Integer, String, Numeric, Text, Index
from app.database import Base


class XfusionAspPriceItem(Base):
    __tablename__ = "xfusion_asp_price_item"
    __table_args__ = (
        Index("ix_xfusion_asp_price_item_section_category", "section", "category"),
    )

    id = Column(Integer, primary_key=True, index=True)
    item_code = Column(String(32), nullable=False, unique=True, index=True)
    excel_row = Column(Integer, nullable=False)
    section = Column(String(64), nullable=False, index=True)
    seq = Column(Integer, nullable=True)
    category = Column(String(64), nullable=True, index=True)
    item_name = Column(String(255), nullable=False)
    industry = Column(String(64), nullable=True)
    level = Column(String(32), nullable=True)
    unit = Column(String(32), nullable=True)
    price_untaxed = Column(Numeric(20, 10), nullable=True)
    description = Column(Text, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)

"""三类设备（存储 / 主机 / 网络）通用的部件价格证据与配置器选项组字典（D-069）。"""
from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime, Float, Integer, String, Text, UniqueConstraint, func, text
)
from sqlalchemy.dialects.postgresql import JSONB

from app.database import Base

DOMAINS = ("存储", "主机", "网络")
PRICE_KINDS = ("新品", "备件", "参考")
SOURCE_TYPES = ("Dell官网", "渠道公开价", "海外翻新", "原厂目录价", "推算")
SELECT_TYPES = ("单选", "数量")


class PartPriceEvidence(Base):
    """部件价格证据：部件表的新品价 / 备件价由选定证据写入，并记下证据 ID。"""
    __tablename__ = "part_price_evidence"
    __table_args__ = (
        CheckConstraint("domain IN ('存储', '主机', '网络')", name="ck_part_price_evidence_domain"),
        CheckConstraint("price_kind IN ('新品', '备件', '参考')", name="ck_part_price_evidence_kind"),
        CheckConstraint(
            "source_type IN ('Dell官网', '渠道公开价', '海外翻新', '原厂目录价', '推算')",
            name="ck_part_price_evidence_source",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    domain = Column(String(16), nullable=False)
    pn = Column(String(128), nullable=False)
    price_kind = Column(String(16), nullable=False)
    source_type = Column(String(32), nullable=False)
    site = Column(String(32))
    order_code = Column(String(128))
    url = Column(Text)
    title = Column(Text)
    raw_price = Column(Float)
    currency = Column(String(8))
    tax_included = Column(Boolean)
    fx_rate = Column(Float)
    price_cny_ex_tax = Column(Float)
    derivation = Column(Text)
    collected_at = Column(Date)
    confidence = Column(String(16))
    note = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class DeviceOptionGroup(Base):
    """配置器选项组字典：按设备类型维护组名、单选 / 数量，以及迁移与新增时默认归入的部件类别。"""
    __tablename__ = "device_option_group"
    __table_args__ = (
        UniqueConstraint("domain", "name", name="uq_device_option_group"),
        CheckConstraint("domain IN ('存储', '主机', '网络')", name="ck_device_option_group_domain"),
        CheckConstraint("select_type IN ('单选', '数量')", name="ck_device_option_group_type"),
    )

    id = Column(Integer, primary_key=True, index=True)
    domain = Column(String(16), nullable=False)
    name = Column(String(32), nullable=False)
    select_type = Column(String(8), nullable=False)
    part_classes = Column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    sort_order = Column(Integer, nullable=False, default=0)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey, Index, func
)
from sqlalchemy.orm import relationship
from app.database import Base


class DeviceSpecProduct(Base):
    """官网规格采集 · 型号级主表（含已提取 / 无官方规格页 / 未收集）"""
    __tablename__ = "device_spec_product"

    id = Column(Integer, primary_key=True, index=True)
    batch = Column(String(64), nullable=False, index=True)
    source = Column(String(64))
    product_code = Column(String(64), index=True)
    manufacturer = Column(String(128), nullable=False, index=True)
    series = Column(String(128), index=True)
    model = Column(String(256), nullable=False, index=True)
    device_category = Column(String(32), nullable=False, index=True)  # 主机 / 存储
    collection_result = Column(String(64), nullable=False, index=True)
    site = Column(String(128))
    page_url = Column(Text)
    collect_date = Column(String(32))
    channel_type = Column(String(64))
    channel_note = Column(String(255))
    pdf_filename = Column(String(255))
    field_count = Column(Integer, nullable=False, default=0)
    remark = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    fields = relationship(
        "DeviceSpecField",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="DeviceSpecField.sort_order",
    )

    __table_args__ = (
        Index("ix_device_spec_product_mfr_model", "manufacturer", "model"),
        Index("ix_device_spec_product_cat_result", "device_category", "collection_result"),
    )


class DeviceSpecField(Base):
    """官网规格采集 · 字段长表（一字段一行，原文）"""
    __tablename__ = "device_spec_field"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("device_spec_product.id", ondelete="CASCADE"), nullable=False, index=True)
    section = Column(String(255))
    field_name = Column(String(512), nullable=False)
    field_value = Column(Text, nullable=False)
    sort_order = Column(Integer, nullable=False, default=0)

    product = relationship("DeviceSpecProduct", back_populates="fields")

    __table_args__ = (
        Index("ix_device_spec_field_name", "field_name"),
    )

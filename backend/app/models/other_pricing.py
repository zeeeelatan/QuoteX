"""其它设备定价模型 + 其它设备库（严格遵循设备数据库与定价模型统一架构规范）。

覆盖 6 大品类（KVM 切换器 / LCD 控制台 KMM / NTP 时钟设备 / 串口管理器 / 网络 USB 服务器 / SDN 控制器），
完全独立于主机设备库（server_device）与存储设备库（storage_device），不破坏现有定价逻辑。
"""
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, func
from app.database import Base


class OtherPricingParam(Base):
    """其它设备推算规则：命名参数。"""
    __tablename__ = "other_pricing_param"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    section = Column(String(128))
    name = Column(String(64), unique=True, nullable=False, index=True)
    label = Column(String(255))
    value = Column(Float)
    formula = Column(Text)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class OtherPricingPart(Base):
    """其它设备部件库：PN 单价，apply_brand_coef=True 仅作用于核心主机/机箱底座。"""
    __tablename__ = "other_pricing_part"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    pn = Column(String(128), nullable=False, unique=True, index=True)
    part_class = Column(String(64), index=True)
    description = Column(Text)
    apply_brand_coef = Column(Boolean, nullable=False, default=False)
    price_value = Column(Float)
    price_formula = Column(Text)
    price_nature = Column(String(32))
    price_source = Column(Text)
    price_date = Column(String(32))
    remark = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class OtherPricingTemplate(Base):
    """其它设备标准配置模板（6 大报价族 × 13 套标准模板）。"""
    __tablename__ = "other_pricing_template"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    template_id = Column(String(64), nullable=False, unique=True, index=True)
    family = Column(String(64), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    standard_config = Column(Text)
    std_unit_count = Column(Float)
    full_unit_count = Column(Float)
    unit_label = Column(String(32))
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class OtherPricingBom(Base):
    """其它设备标准配置 BOM：模板 × PN × 标配(半配)数量 / 满配数量。"""
    __tablename__ = "other_pricing_bom"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    template_id = Column(String(64), nullable=False, index=True)
    pn = Column(String(128), nullable=False)
    qty = Column(Float, nullable=False, default=1.0)
    full_qty = Column(Float)
    is_scalable = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class OtherPricingBrand(Base):
    """其它设备品牌梯队系数（仅作用于核心底座）。"""
    __tablename__ = "other_pricing_brand"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    manufacturer = Column(String(128), nullable=False, unique=True, index=True)
    tier_label = Column(String(64))
    coefficient = Column(Float, nullable=False, default=1.0)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class OtherDevice(Base):
    """其它设备库（价格列由引擎动态计算，不落库；含 6 大详情板块所需规格上限/生命周期/来源字段）。"""
    __tablename__ = "other_device"

    id = Column(Integer, primary_key=True, index=True)
    seq_no = Column(Integer, index=True)
    standard_id = Column(String(64), unique=True, index=True)
    inv_id = Column(Integer, index=True)
    manufacturer = Column(String(128), nullable=False, index=True)
    series = Column(String(128), index=True)
    model = Column(String(256), nullable=False, index=True)
    alias = Column(Text)
    category_3 = Column(String(64), index=True)
    verified_subclass = Column(String(128))
    other_family = Column(String(64), index=True)
    template_id = Column(String(64), index=True)
    original_price = Column(Float)
    official_definition = Column(Text)
    classify_basis = Column(Text)
    verify_status = Column(String(64), default="模型初算")
    # 规格上限（决定价格的关键硬件边界）
    rack_units = Column(Float)
    form_factor = Column(String(128))
    port_count = Column(Float)
    port_spec = Column(String(255))
    remote_users = Column(Float)
    concurrent_users_spec = Column(String(128))
    oscillator_grade = Column(String(128))
    protocol_spec = Column(String(255))
    power_redundancy = Column(String(128))
    # 生命周期
    release_date = Column(String(64))
    eos_date = Column(String(64))
    eosl_date = Column(String(64))
    lifecycle_note = Column(Text)
    # 来源与规格库关联
    source_grade = Column(String(16))
    source_url = Column(Text)
    evidence_file = Column(String(255))
    spec_product_id = Column(Integer, index=True)
    spec_match_method = Column(String(32))
    is_archived = Column(Boolean, nullable=False, default=False, index=True)
    archive_reason = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class OtherDeviceAdjustment(Base):
    """其它设备型号级持久化配置调整。"""
    __tablename__ = "other_device_adjustment"

    id = Column(Integer, primary_key=True, index=True)
    standard_id = Column(String(64), nullable=False, index=True)
    action = Column(String(16), nullable=False)  # 改数量 / 替换 / 新增 / 移除
    pn = Column(String(128))
    new_pn = Column(String(128))
    qty = Column(Float)
    reason = Column(Text, nullable=False)
    operator = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())

"""软件定价模型 + 软件产品库（严格遵循设备数据库与定价模型统一架构规范）。

覆盖 925 条全量软件台账（827 条独立计价软件：商业授权软件 419 条 + 开源软件·支持基准 408 条；
98 条非独立计价：随硬件附带系统 94 条 + 跨类硬件一体机待归并 4 条），
7 大软件报价族 × 39 套逻辑自洽标准配置模板 × 57 个软件组件/授权包 × 62 个推算规则参数 × 69 家厂商系数。
完全独立于主机、存储、动环、安全与其它设备库。
"""
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, func
from app.database import Base


class SoftwarePricingParam(Base):
    """软件定价推算规则：命名参数（汇率、折算系数、各梯队底座与授权扩展包单价）。"""
    __tablename__ = "software_pricing_param"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    section = Column(String(128))
    name = Column(String(64), unique=True, nullable=False, index=True)
    label = Column(String(255))
    value = Column(Float)
    formula = Column(Text)
    calib_type = Column(String(128))
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class SoftwarePricingPart(Base):
    """软件组件与授权包库：apply_brand_coef=True 仅作用于商业软件平台基础包，扩容单元与开源支持包恒为 1.0。"""
    __tablename__ = "software_pricing_part"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    pn = Column(String(128), nullable=False, unique=True, index=True)
    part_class = Column(String(64), index=True)
    description = Column(Text)
    apply_brand_coef = Column(Boolean, nullable=False, default=False)
    price_value = Column(Float)
    price_formula = Column(Text)
    metric_unit = Column(String(128))
    price_nature = Column(String(64))
    price_source = Column(Text)
    price_date = Column(String(32))
    remark = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class SoftwarePricingTemplate(Base):
    """软件标准配置模板（7 大报价族 × 36 套标准配置模板）。"""
    __tablename__ = "software_pricing_template"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    template_id = Column(String(64), nullable=False, unique=True, index=True)
    family = Column(String(64), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    software_nature = Column(String(64))
    metric_unit = Column(String(128))
    standard_config = Column(Text)
    full_config = Column(Text)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class SoftwarePricingBom(Base):
    """软件标准配置 BOM：模板 × 组件PN × 标准起配数量 / 企业规模参考数量。"""
    __tablename__ = "software_pricing_bom"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    template_id = Column(String(64), nullable=False, index=True)
    pn = Column(String(128), nullable=False)
    qty = Column(Float, nullable=False, default=1.0)
    full_qty = Column(Float)
    is_scalable = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class SoftwarePricingBrand(Base):
    """软件厂商梯队系数（仅作用于商业软件基础底座包，开源支持包与扩容单元不乘品牌系数）。"""
    __tablename__ = "software_pricing_brand"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    manufacturer = Column(String(128), nullable=False, unique=True, index=True)
    tier_label = Column(String(64))
    coefficient = Column(Float, nullable=False, default=1.0)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class SoftwareDevice(Base):
    """软件产品库（925 条全量台账，参考价由引擎实时计算，不落库）。"""
    __tablename__ = "software_device"

    id = Column(Integer, primary_key=True, index=True)
    seq_no = Column(Integer, index=True)
    standard_id = Column(String(64), unique=True, index=True)
    orig_row = Column(Integer)
    group_id = Column(String(32), index=True)
    manufacturer = Column(String(128), nullable=False, index=True)
    series = Column(String(128), index=True)
    model = Column(String(256), nullable=False, index=True)
    alias = Column(Text)
    canonical_name = Column(String(256))
    scenario = Column(String(64))
    category_2 = Column(String(64), index=True)
    category_3 = Column(String(64), index=True)
    device_grade = Column(String(32))
    orig_remark = Column(Text)
    software_nature = Column(String(64), index=True)
    in_standalone_pricing = Column(Boolean, nullable=False, default=True, index=True)
    software_family = Column(String(64), index=True)
    template_id = Column(String(64), index=True)
    original_price = Column(Float)
    # 软件品类原生授权与规格边界（对应详情抽屉「规格上限」板块）
    license_mode = Column(String(128))
    metric_unit = Column(String(128))
    std_scope_desc = Column(Text)
    serviceability = Column(String(64), index=True)
    root_cause_tag = Column(String(128), index=True)
    classify_basis = Column(Text)
    verify_status = Column(String(64), default="专家知识补全", index=True)
    spec_product_id = Column(Integer, index=True)
    spec_match_method = Column(String(32))
    # 生命周期（对应详情抽屉「生命周期」板块）
    ga_date = Column(String(64))
    eos_date = Column(String(64))
    eosl_date = Column(String(64))
    lifecycle_status = Column(String(64), index=True)
    lifecycle_basis = Column(Text)
    # 产品摘要与来源证据（对应详情抽屉「官方产品定义」与「来源」板块）
    spec_summary = Column(Text)
    source_level = Column(String(32))
    source_url = Column(Text)
    evidence_file = Column(String(256))
    is_archived = Column(Boolean, nullable=False, default=False, index=True)
    archive_reason = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class SoftwareDeviceAdjustment(Base):
    """软件产品按型号持久化个性化配置调整（改数量 / 替换 / 新增 / 移除）。"""
    __tablename__ = "software_device_adjustment"

    id = Column(Integer, primary_key=True, index=True)
    standard_id = Column(String(64), nullable=False, index=True)
    action = Column(String(16), nullable=False)
    pn = Column(String(128))
    new_pn = Column(String(128))
    qty = Column(Float)
    reason = Column(Text, nullable=False)
    operator = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())

"""网络设备定价模型 + 网络设备库（严格遵循设备数据库与定价模型统一架构规范）。

覆盖 5 大报价族 / 9 个原三级分类（以太网交换机 / 路由器 / 无线网络设备 / 负载均衡 / 程控与光传输及其他），
完全独立于主机、存储、安全、动环与其它设备库。
"""
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, func
from app.database import Base


class NetworkPricingParam(Base):
    """网络设备推算规则：命名参数。"""
    __tablename__ = "network_pricing_param"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    section = Column(String(128))
    name = Column(String(64), unique=True, nullable=False, index=True)
    label = Column(String(255))
    value = Column(Float)
    formula = Column(Text)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class NetworkPricingPart(Base):
    """网络设备部件库：PN 单价，apply_brand_coef=True 仅作用于核心主机/框式机箱底座。"""
    __tablename__ = "network_pricing_part"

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


class NetworkPricingTemplate(Base):
    """网络设备标准配置模板（5 大报价族 × 24 套标准模板）。"""
    __tablename__ = "network_pricing_template"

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


class NetworkPricingBom(Base):
    """网络设备标准配置 BOM：模板 × PN × 标配(半配)数量 / 满配数量。"""
    __tablename__ = "network_pricing_bom"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    template_id = Column(String(64), nullable=False, index=True)
    pn = Column(String(128), nullable=False)
    qty = Column(Float, nullable=False, default=1.0)
    full_qty = Column(Float)
    is_scalable = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class NetworkPricingBrand(Base):
    """网络设备品牌梯队系数（仅作用于核心主机/机箱底座）。"""
    __tablename__ = "network_pricing_brand"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    manufacturer = Column(String(128), nullable=False, unique=True, index=True)
    tier_label = Column(String(64))
    coefficient = Column(Float, nullable=False, default=1.0)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class NetworkDevice(Base):
    """网络设备库（价格由引擎实时计算，不落库）。"""
    __tablename__ = "network_device"

    id = Column(Integer, primary_key=True, index=True)
    seq_no = Column(Integer, index=True)
    standard_id = Column(String(64), unique=True, index=True)
    source_sheet = Column(String(64), index=True)
    manufacturer = Column(String(128), nullable=False, index=True)
    series = Column(String(128), index=True)
    model = Column(String(256), nullable=False, index=True)
    alias = Column(Text)
    category_3 = Column(String(64), index=True)
    verified_subclass = Column(String(128), index=True)
    network_family = Column(String(64), index=True)
    template_id = Column(String(64), index=True)
    original_price = Column(Float)
    classify_basis = Column(Text)
    verify_status = Column(String(64), default="模型初算", index=True)
    spec_product_id = Column(Integer, index=True)
    spec_match_method = Column(String(32))
    # 网络品类原生价格决定因子（规格上限板块展示与引擎动态驱动）
    rack_units = Column(Float)                  # 机架高度 (U)
    form_factor = Column(String(64))            # 形态：桌面 / 盒式 / 框式 / 吸顶 / 室外
    expansion_slots = Column(Integer)           # 框式业务槽位数
    downlink_ports = Column(String(256))        # 下行固定口数与速率
    uplink_ports = Column(String(256))          # 上行口数与速率
    is_poe = Column(Boolean, default=False)     # 是否支持 PoE 供电
    poe_power_w = Column(Float)                 # PoE 总供电功率 (W)
    switching_cap_gbps = Column(Float)          # 交换容量 / 转发吞吐量 (Gbps)
    forwarding_mpps = Column(Float)             # 包转发率 (Mpps)
    max_ap_count = Column(Integer)              # 无线 AC 最大管理 AP 数
    power_spec = Column(String(128))            # 电源配置（单电源/双冗余电源）
    spec_summary = Column(Text)
    source_level = Column(String(16))
    source_url = Column(Text)
    evidence_file = Column(String(256))
    release_lifecycle = Column(String(128))
    is_archived = Column(Boolean, nullable=False, default=False, index=True)
    archive_reason = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class NetworkDeviceAdjustment(Base):
    """网络设备按型号持久化个性化配置调整（改数量 / 替换 / 新增 / 移除）。"""
    __tablename__ = "network_device_adjustment"

    id = Column(Integer, primary_key=True, index=True)
    standard_id = Column(String(64), nullable=False, index=True)
    action = Column(String(16), nullable=False)
    pn = Column(String(128))
    new_pn = Column(String(128))
    qty = Column(Float)
    reason = Column(Text, nullable=False)
    operator = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())

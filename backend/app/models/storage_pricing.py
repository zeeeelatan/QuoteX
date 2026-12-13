"""存储设备定价模型 + 存储设备库（参照主机定价模型 v0.5 架构）。

与产品数据库（device_inventory / office_device_inventory）和主机设备库（server_device）完全隔离。
支持三价分离（原整机价 / 标准配置参考价 / 满配参考价）、品牌系数仅作用于核心底座、
以及按部件增删改替换的动态调价试算。
"""
from sqlalchemy import (
    Boolean, CheckConstraint, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func, text
)
from sqlalchemy.dialects.postgresql import JSONB
from app.database import Base
from app.models import pricing_catalog as _pricing_catalog  # noqa: F401  part_price_evidence 外键目标


class StoragePricingParam(Base):
    """存储推算规则：命名参数（如 P_STO_CACHE32、P_STO_CTL_M），可为数值或公式。"""
    __tablename__ = "storage_pricing_param"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    is_section = Column(Boolean, nullable=False, default=False)
    section = Column(String(128))
    name = Column(String(64), unique=True, index=True)
    label = Column(String(255))
    value = Column(Float)
    formula = Column(Text)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class StoragePricingPart(Base):
    """存储部件库：PN 单价，支持新品价与备件采购价双口径（D-065）。

    apply_brand_coef=True 表示核心底座/机箱/导向器/库体，计价时乘以厂商梯队系数；
    apply_brand_coef=False 表示通用件（硬盘、SSD、缓存、LTO 驱动器、许可），系数恒为 1.0。
    """
    __tablename__ = "storage_pricing_part"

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
    spare_value = Column(Float)
    spare_formula = Column(Text)
    spare_nature = Column(String(32))
    spare_source = Column(Text)
    spare_date = Column(String(32))
    remark = Column(Text)
    # 两层粒度（D-068）：规格件 / 具体件 / 独有件；具体件经 spec_pn 挂到一个规格件
    layer = Column(String(16), index=True)
    spec_pn = Column(String(128), index=True)
    brand = Column(String(128))
    attrs = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    # 新品价 / 备件价所用价格证据（D-069），证据删除时置空
    price_evidence_id = Column(Integer, ForeignKey("part_price_evidence.id", ondelete="SET NULL"))
    spare_evidence_id = Column(Integer, ForeignKey("part_price_evidence.id", ondelete="SET NULL"))
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class StoragePartClassParam(Base):
    """部件类别参数定义：每个 part_class 有哪些参数，保存部件时按此校验 attrs。"""
    __tablename__ = "storage_part_class_param"
    __table_args__ = (UniqueConstraint("part_class", "param_key", name="uq_storage_part_class_param"),)

    id = Column(Integer, primary_key=True, index=True)
    part_class = Column(String(64), nullable=False, index=True)
    param_key = Column(String(64), nullable=False)
    label = Column(String(64), nullable=False)
    unit = Column(String(16))
    value_type = Column(String(16), nullable=False, default="文本")  # 数值 / 枚举 / 文本 / 布尔
    enum_values = Column(JSONB)
    is_required = Column(Boolean, nullable=False, default=False)
    is_spec_basis = Column(Boolean, nullable=False, default=False)
    sort_order = Column(Integer, nullable=False, default=0)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class StoragePricingTemplate(Base):
    """存储标准配置模板（9 大报价族 × 44 套标准模板）。"""
    __tablename__ = "storage_pricing_template"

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


class StoragePricingBom(Base):
    """存储标准配置 BOM：模板 × PN × 标准数量 / 满配数量。"""
    __tablename__ = "storage_pricing_bom"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    template_id = Column(String(64), nullable=False, index=True)
    pn = Column(String(128), nullable=False)
    qty = Column(Float, nullable=False, default=1.0)
    full_qty = Column(Float)
    is_scalable = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class StoragePricingBrand(Base):
    """存储品牌梯队系数（仅作用于核心底座，收敛于 0.90 ~ 1.20）。"""
    __tablename__ = "storage_pricing_brand"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    manufacturer = Column(String(128), nullable=False, unique=True, index=True)
    tier_label = Column(String(64))
    coefficient = Column(Float, nullable=False, default=1.0)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class StorageDevice(Base):
    """存储设备库（价格列由引擎动态计算，不落库）。"""
    __tablename__ = "storage_device"

    id = Column(Integer, primary_key=True, index=True)
    seq_no = Column(Integer, index=True)
    standard_id = Column(String(64), unique=True, index=True)
    source_row = Column(Integer, index=True)
    manufacturer = Column(String(128), nullable=False, index=True)
    series = Column(String(128), index=True)
    model = Column(String(256), nullable=False, index=True)
    alias = Column(Text)
    category_3 = Column(String(64), index=True)
    storage_family = Column(String(64), index=True)
    template_id = Column(String(64), index=True)
    original_price = Column(Float)
    original_remark = Column(Text)
    classify_basis = Column(Text)
    verify_status = Column(String(64), default="模型初算")
    spec_product_id = Column(Integer, index=True)
    spec_match_method = Column(String(32))
    rack_units = Column(Float)
    max_drives = Column(Float)
    port_count = Column(Float)
    # P1 核实定价因子：缓存上限(GB) / 介质协议 / 交换机端口速率(Gbps) / 磁带库驱动器与槽位及LTO代际
    cache_gb = Column(Float)
    media_type = Column(String(32))
    port_speed_gb = Column(Float)
    tape_max_drives = Column(Float)
    tape_max_slots = Column(Float)
    # 单模块上限：有值即视为模块化磁带库（按模块堆叠扩展）。模板标配按基础模块计，不用满堆叠 tape_max_*。
    tape_module_max_drives = Column(Float)
    tape_module_max_slots = Column(Float)
    lto_gen = Column(String(16))
    # 控制器显式计价（方案A）：标配控制器数覆盖（空=沿用模板标配）、官方最大控制器数、官方原文依据
    controller_count = Column(Float)
    max_controllers = Column(Float)
    controller_basis = Column(Text)
    # 代际系数：停产型号与在售同系列共用模板时，只乘在控制器和底座（apply_brand_coef 部件）上；空 = 1
    generation_coef = Column(Float)
    generation_basis = Column(Text)
    is_archived = Column(Boolean, nullable=False, default=False, index=True)
    archive_reason = Column(Text)
    # 型号 BOM 是否配齐：未配齐时整单走模板（保留自动推算），不使用型号 BOM
    bom_complete = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class StorageDeviceAdjustment(Base):
    """存储型号默认配置调整（在标准模板基础上记录该型号自身的配置差异）。"""
    __tablename__ = "storage_device_adjustment"

    id = Column(Integer, primary_key=True, index=True)
    standard_id = Column(String(64), nullable=False, index=True)
    action = Column(String(16), nullable=False)  # 改数量 / 替换 / 新增 / 移除
    pn = Column(String(128))
    new_pn = Column(String(128))
    qty = Column(Float)
    reason = Column(Text, nullable=False)
    operator = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())


class StorageDeviceOption(Base):
    """存储型号配置器可选件（D-069）：默认选中项按标配数量计标配，按上限计满配，满配不换件。"""
    __tablename__ = "storage_device_option"
    __table_args__ = (
        UniqueConstraint("standard_id", "option_group", "pn", name="uq_storage_device_option"),
        CheckConstraint("select_type IN ('单选', '数量')", name="ck_storage_device_option_type"),
        CheckConstraint(
            "default_qty >= 0 AND (max_qty IS NULL OR max_qty >= default_qty)",
            name="ck_storage_device_option_qty",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    standard_id = Column(String(64), nullable=False, index=True)
    option_group = Column(String(32), nullable=False)
    select_type = Column(String(8), nullable=False)
    pn = Column(String(128), nullable=False, index=True)
    is_default = Column(Boolean, nullable=False, default=False)
    default_qty = Column(Float, nullable=False, default=0.0)
    max_qty = Column(Float)
    sort_order = Column(Integer, nullable=False, default=0)
    note = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class StorageDeviceBom(Base):
    """存储型号自有 BOM（D-067，旧表）：D-069 起由 storage_device_option 取代，本表只读保留，引擎不再读取。"""
    __tablename__ = "storage_device_bom"

    id = Column(Integer, primary_key=True, index=True)
    standard_id = Column(String(64), nullable=False, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    pn = Column(String(128), nullable=False)
    qty = Column(Float, nullable=False, default=1.0)
    full_qty = Column(Float)
    is_scalable = Column(Boolean, nullable=False, default=False)
    note = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# 两层约束在 flush 前统一检查；导入放在末尾以免循环依赖
from app.storage_pricing import layers as _storage_layers  # noqa: E402,F401

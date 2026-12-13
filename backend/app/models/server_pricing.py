"""服务器定价模型 + 主机设备库。

与产品数据库（device_inventory / office_device_inventory）完全隔离。
推算规则、部件库、标准配置模板中的公式以文本保存，由
app.server_pricing.engine 在读取时统一求值，实现与原工作簿一致的联动。
"""
from sqlalchemy import (
    Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
)
from app.database import Base


class ServerPricingParam(Base):
    """推算规则：命名参数（如 K_1U、P_MEM32、B_2U），可为数值或公式。"""
    __tablename__ = "server_pricing_param"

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


class ServerPricingPart(Base):
    """部件库：PN 单价，可为固定值或引用推算规则的公式。

    price_* 是新品价（上市或最后在售时，计入市场价）；spare_* 是备件采购价（二手 / 拆机 / 翻新，
    用于 FRU 维修成本），两者不互相换算（D-065）。
    """
    __tablename__ = "server_pricing_part"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    pn = Column(String(128), nullable=False, unique=True, index=True)
    alias = Column(String(64), index=True)
    part_class = Column(String(64), index=True)
    part_subclass = Column(String(64))
    exclusion_flag = Column(String(32))
    description = Column(Text)
    key_param = Column(String(255))
    price_value = Column(Float)
    price_formula = Column(Text)
    price_type = Column(String(64))
    price_nature = Column(String(32))
    price_source = Column(Text)
    price_date = Column(String(32))
    remark = Column(Text)
    spare_value = Column(Float)
    spare_formula = Column(Text)
    spare_nature = Column(String(32))
    spare_source = Column(Text)
    spare_date = Column(String(32))
    # 新品价 / 备件价所用价格证据（D-069），与存储部件表同构
    price_evidence_id = Column(Integer, ForeignKey("part_price_evidence.id", ondelete="SET NULL"))
    spare_evidence_id = Column(Integer, ForeignKey("part_price_evidence.id", ondelete="SET NULL"))
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerPricingCpuMap(Base):
    """CPU对照：插座类|代际|档次 → CPU PN 与数量。"""
    __tablename__ = "server_pricing_cpu_map"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    socket = Column(String(32), nullable=False)
    generation = Column(String(32), nullable=False)
    tier = Column(String(32), nullable=False)
    pn = Column(String(128))
    qty = Column(Float)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerPricingTemplate(Base):
    """标准配置模板：底座公式；内存/硬盘/RAID/GPU 金额由 BOM 汇总。"""
    __tablename__ = "server_pricing_template"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    template_id = Column(String(64), nullable=False, unique=True, index=True)
    form = Column(String(64))
    socket = Column(String(32))
    base_generation = Column(String(32))
    evidence = Column(String(64))
    direct_models = Column(Text)
    unit = Column(String(32))
    standard_config = Column(Text)
    base_value = Column(Float)
    base_formula = Column(Text)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerPricingBom(Base):
    """标准配置BOM：模板 × PN × 数量。"""
    __tablename__ = "server_pricing_bom"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    template_id = Column(String(64), nullable=False, index=True)
    pn = Column(String(128), nullable=False)
    qty = Column(Float)
    # 数量规则：内存半槽 / 数据盘 / 盘位≥8，按设备规格计量；为空时按 qty 固定计
    qty_rule = Column(String(32))
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerPricingFrame(Base):
    """整框加总：节点数 × 节点锚价 + 机框。"""
    __tablename__ = "server_pricing_frame"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    frame_id = Column(String(64), nullable=False, unique=True, index=True)
    node_template = Column(String(64))
    tier = Column(String(32))
    generation = Column(String(32))
    node_count = Column(Float)
    frame_price_value = Column(Float)
    frame_price_formula = Column(Text)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerPricingFieldNote(Base):
    """字段说明。"""
    __tablename__ = "server_pricing_field_note"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    field = Column(String(128), nullable=False)
    location = Column(String(255))
    value_range = Column(Text)
    reason = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerPricingAnchorLog(Base):
    """底座锚定记录：每次重新标定或确认改价后，记下锚定所依赖的部件价 / 参数值，作为下次检查的基线。"""
    __tablename__ = "server_pricing_anchor_log"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, server_default=func.now(), index=True)
    action = Column(String(32), nullable=False)
    dep_prices = Column(Text, nullable=False)
    result = Column(Text)
    note = Column(Text)


class ServerPricingBrand(Base):
    """品牌系数。"""
    __tablename__ = "server_pricing_brand"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    manufacturer = Column(String(128), nullable=False, unique=True, index=True)
    coefficient = Column(Float)
    comparable_groups = Column(Integer)
    note = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerDevice(Base):
    """主机设备库（设备库 sheet 的输入列；价格列由引擎计算，不落库）。"""
    __tablename__ = "server_device"

    id = Column(Integer, primary_key=True, index=True)
    seq_no = Column(Integer, index=True)
    standard_id = Column(String(64), unique=True, index=True)
    manufacturer = Column(String(128), nullable=False, index=True)
    series = Column(String(128), index=True)
    model = Column(String(256), nullable=False, index=True)
    alias = Column(Text)
    scenario = Column(String(64))
    category_1 = Column(String(64))
    category_2 = Column(String(64))
    category_3 = Column(String(64), index=True)
    machine_class = Column(String(64), index=True)
    template_id = Column(String(64), index=True)
    tier = Column(String(32))
    generation = Column(String(32))
    rack_units = Column(Float)
    device_grade = Column(String(32))
    original_price = Column(Float)
    verify_status = Column(String(64))
    correction_note = Column(Text)
    source_row = Column(String(64))
    original_remark = Column(Text)
    sales_scope = Column(String(64))
    same_platform = Column(String(255))
    machine_type = Column(String(255), index=True)
    release_date = Column(String(32))
    date_basis = Column(String(64))
    eos_date = Column(Date)
    eosl_date = Column(Date)
    third_party = Column(String(32), index=True)
    third_party_note = Column(Text)
    cpu_sockets = Column(Float)
    memory_slots = Column(Float)
    max_drives = Column(Float)
    # 机箱类：刀片槽位或多节点机箱的节点数（采集包 5 核实）
    node_slots = Column(Float)
    cpu_tdp = Column(Float)
    source_url = Column(Text)
    official_definition = Column(Text)
    image_url = Column(Text)
    cpu_pn_override = Column(String(128))
    cpu_qty_override = Column(Float)
    spec_product_id = Column(Integer, index=True)
    spec_match_method = Column(String(32))
    # 代际依据：规格处理器 / 官方型号规则 / 补采核实 / 未核实（阶段 4）
    generation_basis = Column(String(32))
    # 代际系数（D-069）：只乘底座，空 = 1；停产型号用在售同系列价 × 本系数
    generation_coef = Column(Float)
    # 机箱家族（D-063）：同一家族的机箱与刀片 / 节点互相兼容；限制说明为该型号自身的例外（如仅 c7000）
    chassis_family = Column(String(64), index=True)
    chassis_note = Column(Text)
    # 软归档（与 other/storage/network 对齐）：迁出其他库等场景可逆标记
    is_archived = Column(Boolean, nullable=False, default=False, index=True)
    archive_reason = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerChassisFamily(Base):
    """机箱家族（D-063）：刀片机箱 / 多节点机箱与可插刀片、节点的兼容分组。"""
    __tablename__ = "server_chassis_family"

    id = Column(Integer, primary_key=True, index=True)
    sort_order = Column(Integer, nullable=False, default=0, index=True)
    name = Column(String(64), nullable=False, unique=True, index=True)
    chassis_type = Column(String(32))
    note = Column(Text)
    basis = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerDeviceAdjustment(Base):
    """型号默认配置：在配置类型（模板 × 代际 × 档次）的标准配置上，只记录该型号自身的平台事实（D-040）。

    按标准ID关联设备（导入工作簿会重建设备行）。action：改数量 / 替换 / 新增 / 移除；
    pn 为被调整的标准配置行（新增时为新增部件），new_pn 只用于替换，qty 用于改数量与新增。
    """
    __tablename__ = "server_device_adjustment"

    id = Column(Integer, primary_key=True, index=True)
    standard_id = Column(String(64), nullable=False, index=True)
    action = Column(String(16), nullable=False)
    pn = Column(String(128))
    new_pn = Column(String(128))
    qty = Column(Float)
    reason = Column(Text, nullable=False)
    operator = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ServerDeviceImage(Base):
    """设备图片：按标准ID关联（导入工作簿会重建设备行）。seq=1 为主图。

    文件存于 data/device_images/{original,detail,thumb}/ 下，file_name 为相对路径「标准ID/文件名」；
    原图按批次归档在 original/<batch>/ 下，同一标准ID再次导入时新批次覆盖旧记录。
    """
    __tablename__ = "server_device_image"

    id = Column(Integer, primary_key=True, index=True)
    standard_id = Column(String(64), nullable=False, index=True)
    seq = Column(Integer, nullable=False)
    is_main = Column(Boolean, nullable=False, default=False)
    view = Column(String(32))
    file_name = Column(String(255), nullable=False)
    batch = Column(String(64), nullable=False)
    width = Column(Integer)
    height = Column(Integer)
    file_kb = Column(Float)
    source_level = Column(String(8))
    source_type = Column(String(64))
    source_site = Column(String(255))
    source_image_url = Column(Text)
    source_page_url = Column(Text)
    collected_date = Column(String(32))
    match_level = Column(String(32))
    match_note = Column(Text)
    watermark = Column(String(16))
    note = Column(Text)
    created_at = Column(DateTime, server_default=func.now())

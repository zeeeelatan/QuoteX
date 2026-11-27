export type ColumnType = 'text' | 'longtext' | 'number' | 'money' | 'coef' | 'valueFormula' | 'tag' | 'refs'

export interface SheetColumn {
  key: string
  label: string
  type?: ColumnType
  editable?: boolean
  computed?: boolean
  width?: number
  minWidth?: number
  /** valueFormula 列：数值字段与公式字段 */
  valueKey?: string
  formulaKey?: string
  /** 只读列显示的计算结果字段（valueFormula 编辑后看这里） */
  sticky?: boolean
  align?: 'left' | 'right' | 'center'
}

export interface SheetConfig {
  key: string
  resource: string
  title: string
  icon: string
  intro: string
  chainStep: number
  columns: SheetColumn[]
  searchKeys: string[]
  createFields: Array<{ key: string; label: string; type?: 'text' | 'number' | 'formula' | 'longtext'; required?: boolean; placeholder?: string }>
  paged?: boolean
  sectionRows?: boolean
  groupFilterKey?: string
  groupFilterLabel?: string
  deletable?: boolean
}

export const CHAIN_STEPS = ['推算规则', '部件库', 'CPU对照', '标准配置模板 / BOM', '设备定价']

export const SERVER_PRICING_SHEETS: Record<string, SheetConfig> = {
  params: {
    key: 'params',
    resource: 'params',
    title: '推算规则',
    icon: 'function',
    chainStep: 0,
    intro: '命名参数是整条价格链的源头：CPU 单价、代际与形态系数、已核实整机报价，以及由报价倒推的底座。数值可直接改，也可输入以 = 开头的公式（支持 + − × ÷、括号、ROUND/MIN/MAX/ABS 与其他参数名）。',
    sectionRows: true,
    deletable: true,
    searchKeys: ['name', 'label', 'note', 'section'],
    columns: [
      { key: 'name', label: '参数名', type: 'tag', editable: true, width: 150, sticky: true },
      { key: 'label', label: '说明', editable: true, minWidth: 150 },
      { key: 'value', label: '值 / 公式', type: 'valueFormula', valueKey: 'value', formulaKey: 'formula', editable: true, minWidth: 220 },
      { key: 'computed', label: '计算结果', type: 'number', computed: true, width: 120, align: 'right' },
      { key: 'used_by', label: '被引用', type: 'number', computed: true, width: 76, align: 'right' },
      { key: 'note', label: '依据与备注', type: 'longtext', editable: true, minWidth: 320 },
    ],
    createFields: [
      { key: 'name', label: '参数名', required: true, placeholder: '如 K_NEW，字母开头，只含字母数字下划线' },
      { key: 'label', label: '说明' },
      { key: 'section', label: '所属分组' },
      { key: 'formula', label: '值或公式', type: 'formula', placeholder: '如 1.1 或 =B_2U*K_1U' },
      { key: 'note', label: '备注', type: 'longtext' },
    ],
  },
  parts: {
    key: 'parts',
    resource: 'parts',
    title: '部件库',
    icon: 'memory',
    chainStep: 1,
    intro: '每个 PN 存两个价（D-065）：新品价计入整机市场价，取上市或最后在售时的新品价；备件价是二手 / 拆机 / 翻新的采购价，只用于 FRU 维修成本，两者不互相换算。CPU 按型号（CPU-<型号>）计价，CPU 对照把每个代际 × 路数 × 档次指向一个代表型号：英特尔 / AMD 按官方建议价或发布价（美元 × FX_USD × K_VAT），国产 CPU 按国内现价；黄字部件用公式引用推算规则（如 =P_MOD_D），改参数后单价自动重算；带「名称」的部件（如 P_MEM32）又会被底座公式引用。原始单价按「报价性质」乘推算规则里的 CONV_* 换算系数，统一为含税成交价后参与计价（公布价、渠道价、目录价换算；成交价、官网价、推算、人工指定不换算）。',
    deletable: true,
    searchKeys: ['pn', 'alias', 'part_class', 'part_subclass', 'description', 'key_param', 'remark', 'price_nature'],
    columns: [
      { key: 'pn', label: 'PN', type: 'tag', editable: true, width: 150, sticky: true },
      { key: 'alias', label: '名称', editable: true, width: 120 },
      { key: 'part_class', label: '部件类', editable: true, width: 88 },
      { key: 'part_subclass', label: '子类', editable: true, width: 88 },
      { key: 'exclusion_flag', label: '剔除标记', editable: true, width: 80 },
      { key: 'description', label: '部件描述', editable: true, minWidth: 220 },
      { key: 'key_param', label: '关键参数', editable: true, width: 120 },
      { key: 'price_value', label: '新品价 / 公式', type: 'valueFormula', valueKey: 'price_value', formulaKey: 'price_formula', editable: true, minWidth: 200 },
      { key: 'raw_price', label: '原始单价', type: 'money', computed: true, width: 96, align: 'right' },
      { key: 'price_nature', label: '报价性质', editable: true, width: 84 },
      { key: 'conversion', label: '换算系数', type: 'coef', computed: true, width: 76, align: 'right' },
      { key: 'computed', label: '计价单价(元)', type: 'money', computed: true, width: 108, align: 'right' },
      { key: 'price_type', label: '价格类型', editable: true, width: 96 },
      { key: 'price_source', label: '价格来源', type: 'longtext', editable: true, minWidth: 200 },
      { key: 'price_date', label: '基准日期', editable: true, width: 104 },
      { key: 'remark', label: '备注', type: 'longtext', editable: true, minWidth: 260 },
      { key: 'spare_value', label: '备件价 / 公式', type: 'valueFormula', valueKey: 'spare_value', formulaKey: 'spare_formula', editable: true, minWidth: 180 },
      { key: 'spare_computed', label: '备件价(元)', type: 'money', computed: true, width: 96, align: 'right' },
      { key: 'spare_nature', label: '备件性质', editable: true, width: 96 },
      { key: 'spare_source', label: '备件来源', type: 'longtext', editable: true, minWidth: 200 },
      { key: 'spare_date', label: '备件日期', editable: true, width: 104 },
    ],
    createFields: [
      { key: 'pn', label: 'PN', required: true },
      { key: 'part_class', label: '部件类', placeholder: 'CPU / 内存 / 硬盘 / RAID/HBA / GPU …' },
      { key: 'part_subclass', label: '子类' },
      { key: 'description', label: '部件描述' },
      { key: 'price_formula', label: '单价或公式', type: 'formula', placeholder: '如 2199 或 =P_MEM32*2' },
      { key: 'price_type', label: '价格类型' },
      { key: 'price_nature', label: '报价性质', placeholder: '成交价 / 公布价 / 官网价 / 渠道价 / 目录价 / 推算 / 人工指定 / 待定' },
      { key: 'remark', label: '备注', type: 'longtext' },
    ],
  },
  'cpu-maps': {
    key: 'cpu-maps',
    resource: 'cpu-maps',
    title: 'CPU对照',
    icon: 'developer_board',
    chainStep: 2,
    intro: '设备的「模板插座类 | 代际组 | 档次」组成 CPU 键，在此查到 CPU PN 与颗数；单价取自部件库。新增一行即可让原先「缺CPU键」的型号获得锚价。档次为入门 / 标准 / 高配；高配没有专属行时沿用标准档。',
    deletable: true,
    searchKeys: ['key', 'pn', 'socket', 'generation', 'tier'],
    columns: [
      { key: 'key', label: 'CPU 键', type: 'tag', computed: true, width: 170, sticky: true },
      { key: 'socket', label: '插座类', editable: true, width: 90 },
      { key: 'generation', label: '代际', editable: true, width: 100 },
      { key: 'tier', label: '档次', editable: true, width: 90 },
      { key: 'pn', label: 'CPU PN', editable: true, width: 170 },
      { key: 'qty', label: '数量', type: 'number', editable: true, width: 80, align: 'right' },
      { key: 'unit_price', label: '单价(元)', type: 'money', computed: true, width: 110, align: 'right' },
      { key: 'subtotal', label: 'CPU 小计(元)', type: 'money', computed: true, width: 120, align: 'right' },
    ],
    createFields: [
      { key: 'socket', label: '插座类', required: true, placeholder: '1S / 2S / 4S / 8S / GPU …' },
      { key: 'generation', label: '代际', required: true, placeholder: 'CL / SPR / XEON6 / AMD9 …' },
      { key: 'tier', label: '档次', required: true, placeholder: '入门 / 标准 / 高配' },
      { key: 'pn', label: 'CPU PN' },
      { key: 'qty', label: '数量', type: 'number' },
    ],
  },
  templates: {
    key: 'templates',
    resource: 'templates',
    title: '标准配置模板',
    icon: 'view_quilt',
    chainStep: 3,
    intro: '底座按公式由推算规则得出（如 =ROUND(B_2U*K_1U,0)），内存、硬盘、RAID、GPU 金额与标准条数/块数由「标准配置BOM」汇总。设备默认按标准配置计价，满配槽位只用于「满配参考价」。',
    deletable: true,
    searchKeys: ['template_id', 'form', 'socket', 'base_generation', 'standard_config', 'note'],
    columns: [
      { key: 'template_id', label: '模板ID', type: 'tag', editable: true, width: 150, sticky: true },
      { key: 'form', label: '形态', editable: true, width: 96 },
      { key: 'socket', label: '插座类', editable: true, width: 72 },
      { key: 'base_generation', label: '基准代际', editable: true, width: 84 },
      { key: 'base_formula', label: '底座公式', type: 'valueFormula', valueKey: 'base_value', formulaKey: 'base_formula', editable: true, minWidth: 190 },
      { key: 'base_computed', label: '底座', type: 'money', computed: true, width: 92, align: 'right' },
      { key: 'memory', label: '内存', type: 'money', computed: true, width: 88, align: 'right' },
      { key: 'disk', label: '硬盘', type: 'money', computed: true, width: 88, align: 'right' },
      { key: 'raid', label: 'RAID', type: 'money', computed: true, width: 80, align: 'right' },
      { key: 'gpu', label: 'GPU', type: 'money', computed: true, width: 88, align: 'right' },
      { key: 'std_dimms', label: '标准条数', type: 'number', computed: true, width: 76, align: 'right' },
      { key: 'std_drives', label: '标准块数', type: 'number', computed: true, width: 76, align: 'right' },
      { key: 'device_count', label: '设备数', type: 'number', computed: true, width: 70, align: 'right' },
      { key: 'evidence', label: '证据口径', editable: true, width: 90 },
      { key: 'direct_models', label: '直接引用型号', editable: true, width: 130 },
      { key: 'standard_config', label: '标准配置', type: 'longtext', editable: true, minWidth: 260 },
      { key: 'note', label: '说明', type: 'longtext', editable: true, minWidth: 260 },
    ],
    createFields: [
      { key: 'template_id', label: '模板ID', required: true, placeholder: '如 T-2U2S-D6' },
      { key: 'form', label: '形态' },
      { key: 'socket', label: '插座类' },
      { key: 'base_generation', label: '基准代际' },
      { key: 'base_formula', label: '底座公式', type: 'formula', placeholder: '如 =ROUND(B_2U,0)' },
      { key: 'standard_config', label: '标准配置', type: 'longtext' },
    ],
  },
  boms: {
    key: 'boms',
    resource: 'boms',
    title: '标准配置BOM',
    icon: 'list_alt',
    chainStep: 3,
    intro: '每个模板的标准配置清单。部件类、单价从部件库带出；小计按部件类计入模板的内存 / 硬盘 / RAID，按剔除标记计入 GPU / SSD。改数量或换 PN 会直接改变模板金额。数量规则不为空时按设备自身规格计量：内存半槽 = 内存槽数 ÷ 2；数据盘 = max(2, 硬盘位 ÷ 4) 扣除固定盘；盘位≥8 = 硬盘位不少于 8 才计入。此时「数量」只在设备缺规格时兜底。',
    deletable: true,
    groupFilterKey: 'template_id',
    groupFilterLabel: '模板',
    searchKeys: ['template_id', 'pn', 'description', 'part_class'],
    columns: [
      { key: 'template_id', label: '模板ID', type: 'tag', editable: true, width: 150, sticky: true },
      { key: 'pn', label: 'PN', editable: true, width: 150 },
      { key: 'qty', label: '数量', type: 'number', editable: true, width: 72, align: 'right' },
      { key: 'qty_rule', label: '数量规则', editable: true, width: 96 },
      { key: 'part_class', label: '部件类', computed: true, width: 90 },
      { key: 'part_subclass', label: '子类', computed: true, width: 80 },
      { key: 'description', label: '部件描述', computed: true, minWidth: 200 },
      { key: 'exclusion_flag', label: '剔除标记', computed: true, width: 80 },
      { key: 'unit_price', label: '单价(元)', type: 'money', computed: true, width: 96, align: 'right' },
      { key: 'subtotal', label: '小计(元)', type: 'money', computed: true, width: 104, align: 'right' },
    ],
    createFields: [
      { key: 'template_id', label: '模板ID', required: true },
      { key: 'pn', label: 'PN', required: true },
      { key: 'qty', label: '数量', type: 'number' },
      { key: 'qty_rule', label: '数量规则', placeholder: '留空 = 固定数量；内存半槽 / 数据盘 / 盘位≥8' },
    ],
  },
  frames: {
    key: 'frames',
    resource: 'frames',
    title: '整框加总',
    icon: 'stacks',
    chainStep: 3,
    intro: '整框锚价 = 节点数 × 节点锚价 + 机框。节点锚价来自高密 / 液冷节点模板（CPU + 内存 + 硬盘 + RAID + GPU + 底座）；机框价可引用推算规则的 P_FRAME。节点数或机框为空时整框锚价留空。',
    deletable: true,
    searchKeys: ['frame_id', 'node_template', 'note'],
    columns: [
      { key: 'frame_id', label: '整框ID', type: 'tag', editable: true, width: 130, sticky: true },
      { key: 'node_template', label: '节点模板', editable: true, width: 110 },
      { key: 'tier', label: '档次', editable: true, width: 72 },
      { key: 'generation', label: '代际组', editable: true, width: 76 },
      { key: 'generation_basis', label: '代际依据', editable: true, width: 96 },
      { key: 'node_count', label: '节点数', type: 'number', editable: true, width: 72, align: 'right' },
      { key: 'frame_price_value', label: '机框 / 公式', type: 'valueFormula', valueKey: 'frame_price_value', formulaKey: 'frame_price_formula', editable: true, width: 140 },
      { key: 'frame_price', label: '机框(元)', type: 'money', computed: true, width: 96, align: 'right' },
      { key: 'node_cpu', label: '节点CPU', type: 'money', computed: true, width: 92, align: 'right' },
      { key: 'node_memory', label: '节点内存', type: 'money', computed: true, width: 92, align: 'right' },
      { key: 'node_disk', label: '节点硬盘', type: 'money', computed: true, width: 92, align: 'right' },
      { key: 'node_base', label: '节点底座', type: 'money', computed: true, width: 92, align: 'right' },
      { key: 'node_anchor', label: '节点锚价', type: 'money', computed: true, width: 100, align: 'right' },
      { key: 'frame_total', label: '整框锚价', type: 'money', computed: true, width: 108, align: 'right' },
      { key: 'note', label: '说明', type: 'longtext', editable: true, minWidth: 260 },
    ],
    createFields: [
      { key: 'frame_id', label: '整框ID', required: true },
      { key: 'node_template', label: '节点模板' },
      { key: 'tier', label: '档次' },
      { key: 'generation', label: '代际组' },
      { key: 'node_count', label: '节点数', type: 'number' },
      { key: 'frame_price_formula', label: '机框价或公式', type: 'formula', placeholder: '如 =P_FRAME' },
    ],
  },
  'field-notes': {
    key: 'field-notes',
    resource: 'field-notes',
    title: '字段说明',
    icon: 'menu_book',
    chainStep: -1,
    intro: '设备主数据字段的口径说明：放在哪、怎么取值、为什么需要。不参与计算，供维护设备库时对照。',
    deletable: true,
    searchKeys: ['field', 'location', 'value_range', 'reason'],
    columns: [
      { key: 'field', label: '字段', type: 'tag', editable: true, width: 150, sticky: true },
      { key: 'location', label: '放在哪', editable: true, width: 180 },
      { key: 'value_range', label: '取值', type: 'longtext', editable: true, minWidth: 220 },
      { key: 'reason', label: '为什么要', type: 'longtext', editable: true, minWidth: 380 },
    ],
    createFields: [
      { key: 'field', label: '字段', required: true },
      { key: 'location', label: '放在哪' },
      { key: 'value_range', label: '取值' },
      { key: 'reason', label: '为什么要', type: 'longtext' },
    ],
  },
  brands: {
    key: 'brands',
    resource: 'brands',
    title: '品牌系数',
    icon: 'sell',
    chainStep: 4,
    intro: '同模板、同档次、同代际下该品牌原价中位数 ÷ 联想，限制在 0.75–1.25；只乘在有模板的锚价上。国产 CPU 代际（鲲鹏、飞腾、龙芯等）固定按 1。',
    deletable: true,
    searchKeys: ['manufacturer', 'note'],
    columns: [
      { key: 'manufacturer', label: '厂商', type: 'tag', editable: true, width: 220, sticky: true },
      { key: 'coefficient', label: '系数', type: 'coef', editable: true, width: 90, align: 'right' },
      { key: 'comparable_groups', label: '可比组数', type: 'number', editable: true, width: 90, align: 'right' },
      { key: 'note', label: '说明', type: 'longtext', editable: true, minWidth: 420 },
    ],
    createFields: [
      { key: 'manufacturer', label: '厂商', required: true, placeholder: '与设备库厂商写法一致，如 联想/Lenovo' },
      { key: 'coefficient', label: '系数', type: 'number' },
      { key: 'note', label: '说明', type: 'longtext' },
    ],
  },
  devices: {
    key: 'devices',
    resource: 'devices',
    title: '设备定价',
    icon: 'dns',
    chainStep: 4,
    intro: '每台主机的定价变量：模板、档次、代际组决定 CPU 键与模板金额。整机价按标准配置计价，品牌系数只乘国内价 CPU 和底座（官网价 CPU 不乘）；同代际同路数下高档 CPU 单价不低于低档；内存槽数、最大硬盘位决定按规格计量的内存条数、硬盘块数与「满配参考价」（不低于标准配置价）。指定 CPU 等型号自身的平台事实改在主机设备库详情的「型号配置」里维护（改数量 / 替换 / 新增 / 移除，须写原因），本表只显示调整金额。整机参考价按百元取整并标可信等级，校准达标前最高 C 级。机框/刀箱、小型机（含容错服务器、32 路机型；16 路 x86 用十六路模板）、专用加速设备、工控机、数据库一体机、中间件一体机、超融合一体机、备份一体机、未归模板或缺 CPU 键的型号标「需人工定价」，原整机价只作参考。一体机四类已入库，整机系数和品牌系数还没标定，不按服务器模板计价。',
    paged: true,
    deletable: false,
    searchKeys: [],
    columns: [
      { key: 'model', label: '设备型号', type: 'tag', editable: true, width: 190, sticky: true },
      { key: 'manufacturer', label: '厂商', editable: true, width: 150 },
      { key: 'template_id', label: '模板ID', editable: true, width: 130 },
      { key: 'tier', label: '档次', editable: true, width: 64 },
      { key: 'generation', label: '代际组', editable: true, width: 76 },
      { key: 'memory_slots', label: '内存槽数', type: 'number', editable: true, width: 76, align: 'right' },
      { key: 'max_drives', label: '最大硬盘位', type: 'number', editable: true, width: 84, align: 'right' },
      { key: 'node_slots', label: '槽位/节点数', type: 'number', editable: true, width: 90, align: 'right' },
      { key: 'chassis_family', label: '机箱家族', editable: true, width: 170 },
      { key: 'chassis_note', label: '机箱限制', editable: true, width: 200 },
      { key: 'config_type_id', label: '配置类型', computed: true, width: 190 },
      { key: 'config_adjusted', label: '型号调整', computed: true, width: 90 },
      { key: 'original_price', label: '原整机价', type: 'money', editable: true, width: 96, align: 'right' },
      { key: 'cpu_pn', label: 'CPU PN', computed: true, width: 130 },
      { key: 'cpu_subtotal', label: 'CPU小计', type: 'money', computed: true, width: 92, align: 'right' },
      { key: 'memory_price', label: '内存', type: 'money', computed: true, width: 88, align: 'right' },
      { key: 'disk_price', label: '硬盘', type: 'money', computed: true, width: 88, align: 'right' },
      { key: 'base_price', label: '底座', type: 'money', computed: true, width: 88, align: 'right' },
      { key: 'adjust_price', label: '型号调整金额', type: 'money', computed: true, width: 104, align: 'right' },
      { key: 'anchor_price', label: '部件合计', type: 'money', computed: true, width: 96, align: 'right' },
      { key: 'brand_coefficient', label: '品牌系数', type: 'coef', computed: true, width: 76, align: 'right' },
      { key: 'corrected_price', label: '修正后整机价', type: 'money', computed: true, width: 110, align: 'right' },
      { key: 'reference_price', label: '整机参考价', type: 'money', computed: true, width: 100, align: 'right' },
      { key: 'confidence', label: '可信等级', computed: true, width: 72, align: 'center' },
      { key: 'full_price', label: '满配参考价', type: 'money', computed: true, width: 104, align: 'right' },
      { key: 'price_basis', label: '价格口径', computed: true, width: 150 },
      { key: 'price_deviation', label: '价格偏差', computed: true, width: 84 },
      { key: 'image_url', label: '图片地址', editable: true, minWidth: 200 },
    ],
    createFields: [],
  },
}

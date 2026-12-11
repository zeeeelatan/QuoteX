import { fmtMoney, fmtQty, type AdjustAction, type AdjustmentDraft } from '../server/serverConfig'

export type { AdjustAction, AdjustmentDraft }
export { fmtMoney, fmtQty, adjustSummary, fmtDelta, ADJUST_ACTIONS } from '../server/serverConfig'

export interface StorageBomLine {
  pn: string
  part_class: string
  description: string
  apply_brand_coef: boolean
  brand_coef: number
  unit_price: number | null
  qty: number
  full_qty: number
  std_qty?: number
  std_pn?: string | null
  is_scalable: boolean
  sizing_rule?: string | null
  subtotal: number | null
  full_subtotal: number | null
  error?: string | null
}

export type StoragePartLayer = '规格件' | '具体件' | '独有件'

export interface StoragePartOption {
  pn: string
  part_class?: string | null
  description?: string | null
  computed_price?: number | null
  computed?: number | null
  layer?: StoragePartLayer | null
  spec_pn?: string | null
  brand?: string | null
}

/** 配置器可选件只能引用具体件或独有件；规格件只给模板 BOM 用。 */
export function isDeviceBomPart(p: StoragePartOption) {
  return p.layer === '具体件' || p.layer === '独有件'
}

export type OptionSelectType = '单选' | '数量'

export interface StorageOptionGroupDef {
  id: number
  name: string
  select_type: OptionSelectType
  part_classes: string[]
  sort_order: number
  note?: string | null
  option_count?: number
}

export interface StorageOptionView {
  id: number
  pn: string
  part_class: string
  description: string
  layer?: StoragePartLayer | null
  is_default: boolean
  default_qty: number
  max_qty: number
  sort_order: number
  note?: string | null
  apply_brand_coef: boolean
  brand_coef: number
  unit_price: number | null
  spare_unit_price: number | null
  subtotal: number | null
  full_subtotal: number | null
  delta: number | null
}

export interface StorageOptionGroupView {
  group: string
  select_type: OptionSelectType
  note?: string | null
  options: StorageOptionView[]
  standard_subtotal: number | null
  full_subtotal: number | null
}

export interface StorageConfiguratorView {
  has_options: boolean
  bom_complete: boolean
  in_use: boolean
  brand_coef: number
  groups: StorageOptionGroupView[]
  standard_exact: number | null
  standard_price: number | null
  full_exact: number | null
  full_price: number | null
  spare_standard_exact: number | null
  spare_full_exact: number | null
}

export interface StorageTemplateQuote {
  template_id: string
  template_name?: string | null
  standard_config?: string | null
  brand_coef: number
  standard_price: number | null
  standard_exact: number | null
  full_price: number | null
  full_exact: number | null
  price_basis?: string | null
  formula_error?: string | null
  bom_lines: StorageBomLine[]
}

/** 取价来源的说明：配置器 / 模板兜底及原因。 */
export function priceSourceNote(detail: Record<string, any>): string {
  const tpl = detail.template_id ? `模板 ${detail.template_id}` : '模板'
  switch (detail.price_source) {
    case '配置器': return '按型号配置器默认选中项计价：标配按标配数量，满配按上限'
    case '模板（配置器未配齐）': return `配置器未配齐，整单退回${tpl}兜底（含自动推算）`
    case '模板': return `该型号还没有配置器，按${tpl}兜底（含自动推算）`
    default: return detail.price_basis || '需人工定价'
  }
}

/** 选项组的部件候选：组字典登记了部件类别时只列这些类别，否则列全部具体件 / 独有件。 */
export function partsForGroup(parts: StoragePartOption[], group?: StorageOptionGroupDef | null) {
  const pool = parts.filter(isDeviceBomPart)
  if (!group || !group.part_classes?.length) return pool
  return pool.filter(p => group.part_classes.includes(p.part_class || ''))
}

export function groupForClass(groups: StorageOptionGroupDef[], partClass?: string | null) {
  return groups.find(g => partClass && g.part_classes?.includes(partClass)) || groups.find(g => g.name === '其他') || null
}

export interface BreakdownRow {
  key: string
  label: string
  note: string
  value: number | null
}

/** 价格构成行的展示顺序：按存储定价因素，不套用主机 CPU/内存/RAID 分类。 */
export const PART_CLASS_ORDER = [
  '控制框',
  '引擎机框',
  'NAS机箱',
  '磁带库体',
  '备份底座',
  '分布式底座',
  '视频存储',
  '光盘存储',
  '存储网关',
  'SAN交换机',
  'IB交换机',
  '集群交换',
  '控制器模块',
  '缓存',
  '硬盘',
  '光模块',
  '扩展柜底座',
  '磁带驱动',
  '备份组件',
  '软件许可',
]

export function partPrice(p: StoragePartOption) {
  return p.computed_price ?? p.computed ?? null
}

export function lineChange(line: StorageBomLine): AdjustAction | null {
  const stdQty = line.std_qty
  if (stdQty === 0 && line.qty > 0) return '新增'
  if (line.std_pn && line.std_pn !== line.pn) return '替换'
  if (stdQty != null && stdQty !== line.qty) return '改数量'
  return null
}

function classCapNote(cls: string, qty: number, fullQty: number, detail: Record<string, any>): string {
  if (cls === '控制器模块') {
    const maxC = detail.max_controllers
    const head = `标准配置 ${fmtQty(qty)} 控`
    return maxC != null ? `${head}（上限 ${fmtQty(maxC)} 控）` : `${head}（满配 ${fmtQty(fullQty)} 控）`
  }
  if (cls === '硬盘') {
    const maxD = detail.max_drives
    const head = `标准配置 ${fmtQty(qty)} 块`
    return maxD != null ? `${head}（上限 ${fmtQty(maxD)} 块）` : `${head}（满配 ${fmtQty(fullQty)} 块）`
  }
  if (cls === '光模块' || cls === 'SAN交换机' || cls === 'IB交换机') {
    const ports = detail.port_count
    const head = `标准配置 ${fmtQty(qty)}`
    return ports != null ? `${head}（上限 ${fmtQty(ports)} 口）` : `${head}（满配 ${fmtQty(fullQty)}）`
  }
  if (cls === '引擎机框') return '每 2 控配 1 框，随控制器数量联动'
  if (qty !== fullQty) return `标准配置 ${fmtQty(qty)}（满配 ${fmtQty(fullQty)}）`
  return `标准配置 ${fmtQty(qty)}`
}

function lineDesc(line: StorageBomLine): string {
  const bits: string[] = []
  if (line.description) bits.push(line.description)
  else bits.push(line.pn)
  bits.push(`× ${fmtQty(line.qty)}`)
  if (line.unit_price != null) bits.push(`@ ${fmtMoney(line.unit_price)}`)
  if (line.sizing_rule) bits.push(line.sizing_rule)
  return bits.join(' ')
}

export function buildBreakdownRows(detail: Record<string, any>, lines: StorageBomLine[]): BreakdownRow[] {
  const groups = new Map<string, StorageBomLine[]>()
  for (const line of lines) {
    const cls = line.part_class || '其他'
    const arr = groups.get(cls) || []
    arr.push(line)
    groups.set(cls, arr)
  }
  const keys = [
    ...PART_CLASS_ORDER.filter(k => groups.has(k)),
    ...[...groups.keys()].filter(k => !PART_CLASS_ORDER.includes(k)),
  ]
  return keys.map(cls => {
    const items = groups.get(cls) || []
    const notes = items.map(lineDesc)
    const cap = classCapNote(
      cls,
      items.reduce((s, l) => s + Number(l.qty || 0), 0),
      items.reduce((s, l) => s + Number(l.full_qty || 0), 0),
      detail,
    )
    const uniqueNotes = notes.join('；')
    const missing = items.some(l => l.unit_price == null || l.subtotal == null)
    return {
      key: cls,
      label: cls,
      note: uniqueNotes && uniqueNotes !== cap ? `${uniqueNotes}；${cap}` : (uniqueNotes || cap),
      value: missing ? null : items.reduce((s, l) => s + Number(l.subtotal || 0), 0),
    }
  })
}

export function isUrl(v?: string | null) {
  return !!v && /^https?:\/\//.test(v)
}

export function display(v: any) {
  if (v === null || v === undefined || v === '') return '—'
  return v
}

export function moneyOrDash(n?: number | null) {
  return n == null ? '—' : fmtMoney(n)
}

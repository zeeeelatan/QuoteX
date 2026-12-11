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

/** 型号 BOM 只能引用具体件或独有件；规格件只给模板 BOM 用。 */
export function isDeviceBomPart(p: StoragePartOption) {
  return p.layer === '具体件' || p.layer === '独有件'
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
    const priced = items.every(l => l.subtotal != null && l.unit_price != null)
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

export type AdjustAction = '改数量' | '替换' | '新增' | '移除'
export type AdjustLayer = '型号' | '报价'

export const ADJUST_ACTIONS: AdjustAction[] = ['改数量', '替换', '新增', '移除']
export const CPU_CLASSES = ['CPU', '计算模块']
export const BASE_LINE = '底座'

export interface ConfigLine {
  kind: 'CPU' | 'BOM' | '底座'
  pn: string
  part_class: string
  description: string
  qty: number
  full_qty: number
  unit_price: number | null
  subtotal: number
  rule: string
  std_qty: number
  std_pn: string | null
  change: AdjustAction | null
}

export interface AdjustmentDraft {
  action: AdjustAction
  pn: string
  new_pn: string
  qty: number | null
  reason: string
  operator: string
}

export interface AdjustmentItem extends Partial<AdjustmentDraft> {
  id: number | null
  layer: AdjustLayer
  action: AdjustAction
  part_class: string | null
  delta: number
  full_delta: number
  std_qty: number | null
  error: string | null
}

export interface PartOption {
  pn: string
  part_class: string | null
  description: string | null
  computed: number | null
}

export const sameClass = (a?: string | null, b?: string | null) =>
  a === b || (CPU_CLASSES.includes(a || '') && CPU_CLASSES.includes(b || ''))

export function fmtMoney(v: number | null | undefined) {
  if (v == null) return '—'
  return Math.round(v).toLocaleString('zh-CN')
}

export function fmtDelta(v: number | null | undefined) {
  if (!v) return '0'
  return (v > 0 ? '+' : '−') + fmtMoney(Math.abs(v))
}

export function fmtQty(v: number | null | undefined) {
  if (v == null) return '—'
  return Number.isInteger(v) ? String(v) : v.toFixed(2)
}

export function adjustSummary(a: Partial<AdjustmentDraft>) {
  switch (a.action) {
    case '改数量': return `${a.pn} 数量改为 ${fmtQty(a.qty)}`
    case '替换': return `${a.pn || '标准 CPU'} → ${a.new_pn}`
    case '新增': return `新增 ${a.pn} × ${fmtQty(a.qty)}`
    case '移除': return `移除 ${a.pn}`
    default: return ''
  }
}

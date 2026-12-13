import { fmtMoney } from '../server/serverConfig'

export interface PriceSideItem {
  label: string
  /** 数字按金额格式化；字符串原样显示 */
  value: number | string | null | undefined
  /** 偏离提示高亮 */
  hit?: boolean
  /** 占满两列 */
  wide?: boolean
}

export interface TemplatePriceItem {
  label: string
  value: number | null | undefined
}

/** 按「标准配置模板 BOM + 型号调整」计价的设备库（网络 / 安全 / 动环 / 其它 / 软件）详情页共用口径。 */
export interface TemplateLabels {
  full?: string
  original?: string
  base?: string
  generic?: string
}

const DEFAULTS: Required<TemplateLabels> = {
  full: '满配参考价',
  original: '原整机价',
  base: '核心底座',
  generic: '通用部件',
}

function deviation(d: Record<string, any>) {
  if (['偏高', '偏低'].includes(d.price_deviation)) return d.price_deviation as string
  const r = d.price_ratio
  if (r == null) return null
  if (r >= 2) return '偏高'
  if (r <= 0.5) return '偏低'
  return null
}

export function templatePriceItems(d: Record<string, any>, labels: TemplateLabels = {}): PriceSideItem[] {
  const l = { ...DEFAULTS, ...labels }
  const dev = deviation(d)
  const ratio = d.price_ratio != null ? `${(d.price_ratio * 100).toFixed(1)}%` : null
  return [
    { label: l.full, value: d.full_price },
    { label: '取价来源', value: d.template_id && d.standard_price != null ? '标准配置模板' : null },
    { label: `品牌系数（${l.base}）`, value: d.brand_coef != null ? String(d.brand_coef) : null },
    { label: l.original, value: d.original_price },
    { label: '标配/原价', value: ratio && dev ? `${ratio}（${dev}，请复核）` : ratio, hit: !!dev, wide: true },
  ]
}

export function templateSourceNote(d: Record<string, any>) {
  if (!d.template_id) return '未套用标准配置模板'
  const n = (d.adjustments || []).length
  return `按模板 ${d.template_id} 推算${n ? `，含 ${n} 项型号调整` : ''}`
}

export function templatePrices(d: Record<string, any>, labels: TemplateLabels = {}): TemplatePriceItem[] {
  const full = (labels.full || DEFAULTS.full).replace(/参考价$/, '')
  return [
    { label: '标配价', value: d.standard_price },
    { label: '标配精确值', value: d.standard_exact },
    { label: `${full}价`, value: d.full_price },
    { label: `${full}精确值`, value: d.full_exact },
  ]
}

export function templateSplitNote(d: Record<string, any>, labels: TemplateLabels = {}) {
  const l = { ...DEFAULTS, ...labels }
  if (d.base_price == null && d.generic_price == null) return ''
  const money = (v: number | null | undefined) => (v == null ? '—' : fmtMoney(v))
  return `${l.base} ×${d.brand_coef ?? 1} 合计 ${money(d.base_price)}，${l.generic} ×1.0 合计 ${money(d.generic_price)}；下表为该型号的标配（半配）/ 满配部件构成，已含型号调整。`
}

export const NO_CONFIGURATOR_REASON =
  '本库还没有建选项组和可选件表，整机价按上方标准配置模板计价；型号级调整已并入标准配置模板的部件构成，并计入价格构成。'

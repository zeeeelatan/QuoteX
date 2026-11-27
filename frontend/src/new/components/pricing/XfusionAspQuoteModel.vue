<template>
  <div class="xfusion-model-page">
    <div class="page-header">
      <div class="breadcrumb">
        <span class="breadcrumb-item">首页</span>
        <span class="material-symbols-outlined breadcrumb-separator">chevron_right</span>
        <span class="breadcrumb-item">报价工具</span>
        <span class="material-symbols-outlined breadcrumb-separator">chevron_right</span>
        <span class="breadcrumb-item active">工程服务报价模型</span>
      </div>
      <div>
        <h1 class="page-title">工程服务报价模型</h1>
        <p class="page-subtitle">{{ catalog?.source_title || '2026-2029年超聚变中国ASP框架采购服务条目及基准价' }}</p>
      </div>
    </div>

    <div class="meta-bar" v-if="catalog">
      <span>{{ catalog.sheet }}</span>
      <span>{{ catalog.item_count }} 条服务条目</span>
      <span>{{ catalog.priced_count }} 条已有下游价</span>
      <span>{{ catalog.item_count - catalog.priced_count }} 条未定价</span>
      <span>含税 = 未税 × 1.06</span>
    </div>

    <div class="tabs-bar">
      <button
        v-for="tab in TABS"
        :key="tab.key"
        type="button"
        class="tab-btn"
        :class="{ active: activeTab === tab.key }"
        @click="activeTab = tab.key"
      >
        <span class="material-symbols-outlined">{{ tab.icon }}</span>
        {{ tab.label }}
      </button>
    </div>

    <div class="card filter-card">
      <div class="form-grid">
        <div class="form-item">
          <label>服务大类</label>
          <select v-model="sectionFilter">
            <option value="">全部</option>
            <option v-for="section in catalog?.sections || []" :key="section.name" :value="section.name">
              {{ section.name }}（{{ section.item_count }}）
            </option>
          </select>
        </div>
        <div class="form-item">
          <label>类别</label>
          <select v-model="categoryFilter">
            <option value="">全部</option>
            <option v-for="category in categoryOptions" :key="category" :value="category">{{ category }}</option>
          </select>
        </div>
        <div class="form-item">
          <label>定价</label>
          <select v-model="priceFilter">
            <option value="all">全部</option>
            <option value="priced">已有下游价</option>
            <option value="unpriced">未定价</option>
          </select>
        </div>
        <div class="form-item grow">
          <label>搜索条目</label>
          <input v-model="keyword" placeholder="ITEM、类别、级别、行业" />
        </div>
      </div>
    </div>

    <div v-if="activeTab === 'quote'" class="quote-layout">
      <section class="card">
        <div class="card-header">
          <span class="material-symbols-outlined card-icon">list_alt</span>
          <h3 class="card-title">服务条目</h3>
          <span class="card-hint">{{ filteredItems.length }} 条</span>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>条目</th>
                <th>级别</th>
                <th>量纲</th>
                <th class="num">未税单价</th>
                <th class="num">含税单价</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="catalogLoading">
                <td class="empty" colspan="6">正在加载基准价…</td>
              </tr>
              <tr v-else-if="pagedItems.length === 0">
                <td class="empty" colspan="6">没有符合条件的条目</td>
              </tr>
              <template v-for="item in pagedItems" :key="item.item_code">
                <tr>
                  <td>
                    <div class="item-name">{{ item.item_name }}</div>
                    <div class="item-meta">{{ item.section }} · {{ item.category || '未分类' }} · {{ item.industry || '—' }}</div>
                  </td>
                  <td>{{ item.level || '—' }}</td>
                  <td>{{ item.unit || '—' }}</td>
                  <td class="num">{{ money(item.price_untaxed) }}</td>
                  <td class="num">{{ money(item.price_taxed) }}</td>
                  <td class="actions">
                    <button type="button" class="text-btn" @click="toggleDesc(item.item_code)">说明</button>
                    <button type="button" class="btn-primary tiny" @click="addItem(item)">加入</button>
                  </td>
                </tr>
                <tr v-if="expandedCode === item.item_code" class="desc-row">
                  <td colspan="6">{{ item.description || '原表未提供详细描述。' }}</td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>
        <div class="pagination">
          <button type="button" class="page-btn" :disabled="page === 1" @click="page--">
            <span class="material-symbols-outlined">chevron_left</span>
          </button>
          <span class="page-cur">{{ page }} / {{ totalPages }}</span>
          <button type="button" class="page-btn" :disabled="page >= totalPages" @click="page++">
            <span class="material-symbols-outlined">chevron_right</span>
          </button>
        </div>
      </section>

      <section class="card">
        <div class="card-header">
          <span class="material-symbols-outlined card-icon">request_quote</span>
          <h3 class="card-title">报价清单</h3>
          <span class="card-hint">{{ quoteResult?.tax_note || '下游含税价 = 下游未税价 × 1.06' }}</span>
        </div>
        <div class="form-grid compact">
          <div class="form-item">
            <label>项目名称</label>
            <input v-model="projectName" placeholder="选填" />
          </div>
          <div class="form-item">
            <label>客户名称</label>
            <input v-model="customerName" placeholder="选填" />
          </div>
        </div>
        <div class="table-wrap cart-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>条目</th>
                <th>数量</th>
                <th class="num">含税小计</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="cart.length === 0">
                <td class="empty" colspan="4">从左侧加入服务条目</td>
              </tr>
              <tr v-for="line in cart" :key="line.item_code">
                <td>
                  <div class="item-name">{{ cartMeta(line.item_code).item_name }}</div>
                  <div class="item-meta">{{ cartMeta(line.item_code).section }} · {{ cartMeta(line.item_code).unit || '—' }} · 未税 {{ money(cartMeta(line.item_code).unit_untaxed) }}</div>
                </td>
                <td>
                  <input class="qty-input" type="number" min="1" step="1" v-model.number="line.quantity" />
                </td>
                <td class="num strong">{{ cartMeta(line.item_code).priced ? money(cartMeta(line.item_code).line_taxed) : '未定价' }}</td>
                <td>
                  <button type="button" class="icon-btn" title="移除" @click="removeItem(line.item_code)">
                    <span class="material-symbols-outlined">close</span>
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="totals" v-if="quoteResult">
          <div>
            <span>未税合计</span>
            <strong>{{ money(quoteResult.untaxed_total) }}</strong>
          </div>
          <div>
            <span>税额</span>
            <strong>{{ money(quoteResult.tax_total) }}</strong>
          </div>
          <div>
            <span>含税合计</span>
            <strong class="total-price">{{ money(quoteResult.taxed_total) }}</strong>
          </div>
        </div>
        <p v-if="quoteResult && quoteResult.unpriced_count" class="pending-note">
          {{ quoteResult.unpriced_count }} 条未定价，未计入合计。
        </p>
        <div class="form-actions">
          <button type="button" class="btn-primary" :disabled="!quoteResult || exporting" @click="exportExcel">
            <span class="material-symbols-outlined">download</span>
            导出 Excel
          </button>
          <button type="button" class="btn-secondary" :disabled="!quoteResult || saving" @click="saveHistory">
            <span class="material-symbols-outlined">history</span>
            {{ saving ? '保存中…' : '写入历史' }}
          </button>
          <button type="button" class="btn-secondary" :disabled="cart.length === 0" @click="clearCart">
            清空
          </button>
        </div>
      </section>
    </div>

    <div v-else class="card">
      <div class="card-header">
        <span class="material-symbols-outlined card-icon">table_view</span>
        <h3 class="card-title">基准价表</h3>
        <span class="card-hint">与原表一致，含税列按未税 × 1.06 计算</span>
      </div>
      <div class="table-wrap browse-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>大类</th>
              <th>类别</th>
              <th>ITEM</th>
              <th>行业</th>
              <th>级别</th>
              <th>量纲</th>
              <th class="num">下游未税</th>
              <th class="num">下游含税</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in pagedItems" :key="item.item_code">
              <td>{{ item.section }}</td>
              <td>{{ item.category || '—' }}</td>
              <td>{{ item.item_name }}</td>
              <td>{{ item.industry || '—' }}</td>
              <td>{{ item.level || '—' }}</td>
              <td>{{ item.unit || '—' }}</td>
              <td class="num">{{ money(item.price_untaxed, 4) }}</td>
              <td class="num">{{ money(item.price_taxed, 4) }}</td>
            </tr>
            <tr v-if="!catalogLoading && pagedItems.length === 0">
              <td class="empty" colspan="8">没有符合条件的条目</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <button type="button" class="page-btn" :disabled="page === 1" @click="page--">
          <span class="material-symbols-outlined">chevron_left</span>
        </button>
        <span class="page-cur">{{ page }} / {{ totalPages }}</span>
        <button type="button" class="page-btn" :disabled="page >= totalPages" @click="page++">
          <span class="material-symbols-outlined">chevron_right</span>
        </button>
        <select v-model.number="pageSize" class="page-size">
          <option :value="20">20 条/页</option>
          <option :value="50">50 条/页</option>
          <option :value="100">100 条/页</option>
        </select>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import * as XLSX from 'xlsx'
import { saveAs } from 'file-saver'
import api from '../../../api/index'
import { getUserId, getUserName } from '../../stores/authStore'
import { QUOTE_TYPE_XFUSION } from '../../utils/quoteTypes'

interface CatalogItem {
  id: number
  item_code: string
  section: string
  seq: number | null
  category: string | null
  item_name: string
  industry: string | null
  level: string | null
  unit: string | null
  price_untaxed: string | number | null
  price_taxed: string | number | null
  description: string | null
}

interface CatalogSection {
  name: string
  categories: string[]
  item_count: number
  priced_count: number
}

interface Catalog {
  source_title: string
  source_file: string
  sheet: string
  tax_rate: string | number
  tax_note: string
  item_count: number
  priced_count: number
  sections: CatalogSection[]
  items: CatalogItem[]
}

interface CartLine {
  item_code: string
  quantity: number
}

interface QuoteLine {
  item_code: string
  quantity: string | number
  section: string
  category: string | null
  item_name: string
  industry: string | null
  level: string | null
  unit: string | null
  description: string | null
  priced: boolean
  unit_untaxed: string | number | null
  unit_taxed: string | number | null
  line_untaxed: string | number | null
  line_taxed: string | number | null
}

interface QuoteResult {
  tax_note: string
  lines: QuoteLine[]
  untaxed_total: string | number
  tax_total: string | number
  taxed_total: string | number
  priced_count: number
  unpriced_count: number
}

const TABS = [
  { key: 'quote', label: '组价报价', icon: 'request_quote' },
  { key: 'browse', label: '基准价表', icon: 'table_view' },
] as const

const activeTab = ref<'quote' | 'browse'>('quote')
const catalog = ref<Catalog | null>(null)
const catalogLoading = ref(false)
const sectionFilter = ref('')
const categoryFilter = ref('')
const priceFilter = ref<'all' | 'priced' | 'unpriced'>('all')
const keyword = ref('')
const page = ref(1)
const pageSize = ref(8)
const expandedCode = ref('')
const cart = ref<CartLine[]>([])
const quoteResult = ref<QuoteResult | null>(null)
const projectName = ref('2026-2029年超聚变中国ASP框架采购')
const customerName = ref('')
const exporting = ref(false)
const saving = ref(false)
let quoteTimer = 0

const categoryOptions = computed(() => {
  const sections = catalog.value?.sections || []
  if (!sectionFilter.value) {
    const all: string[] = []
    for (const section of sections) {
      for (const category of section.categories) {
        if (!all.includes(category)) all.push(category)
      }
    }
    return all
  }
  return sections.find(section => section.name === sectionFilter.value)?.categories || []
})

const filteredItems = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  return (catalog.value?.items || []).filter(item => {
    if (sectionFilter.value && item.section !== sectionFilter.value) return false
    if (categoryFilter.value && item.category !== categoryFilter.value) return false
    const priced = item.price_untaxed !== null && item.price_untaxed !== undefined && item.price_untaxed !== ''
    if (priceFilter.value === 'priced' && !priced) return false
    if (priceFilter.value === 'unpriced' && priced) return false
    if (!query) return true
    return [item.item_name, item.category, item.section, item.level, item.industry]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
      .includes(query)
  })
})

const totalPages = computed(() => Math.max(1, Math.ceil(filteredItems.value.length / pageSize.value)))
const pagedItems = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filteredItems.value.slice(start, start + pageSize.value)
})

const quoteByCode = computed(() => {
  const map = new Map<string, QuoteLine>()
  for (const line of quoteResult.value?.lines || []) map.set(line.item_code, line)
  return map
})

function cartMeta(code: string) {
  const item = catalog.value?.items.find(entry => entry.item_code === code)
  const quoted = quoteByCode.value.get(code)
  return {
    item_name: quoted?.item_name || item?.item_name || code,
    section: quoted?.section || item?.section || '',
    unit: quoted?.unit || item?.unit,
    unit_untaxed: quoted?.unit_untaxed ?? item?.price_untaxed ?? null,
    line_taxed: quoted?.line_taxed ?? null,
    priced: quoted ? quoted.priced : item?.price_untaxed != null,
  }
}

watch([sectionFilter, categoryFilter, priceFilter, keyword, activeTab], () => {
  page.value = 1
})

watch(sectionFilter, () => {
  if (categoryFilter.value && !categoryOptions.value.includes(categoryFilter.value)) {
    categoryFilter.value = ''
  }
})

watch(activeTab, tab => {
  pageSize.value = tab === 'quote' ? 8 : 20
})

watch(totalPages, count => {
  if (page.value > count) page.value = count
})

watch(cart, () => {
  window.clearTimeout(quoteTimer)
  if (cart.value.length === 0) {
    quoteResult.value = null
    return
  }
  quoteTimer = window.setTimeout(refreshQuote, 200)
}, { deep: true })

function money(value: string | number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || value === '') return '未定价'
  const num = Number(value)
  if (!Number.isFinite(num)) return '未定价'
  return `¥${num.toLocaleString('zh-CN', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`
}

function toggleDesc(code: string) {
  expandedCode.value = expandedCode.value === code ? '' : code
}

function addItem(item: CatalogItem) {
  const existing = cart.value.find(line => line.item_code === item.item_code)
  if (existing) existing.quantity += 1
  else cart.value.push({ item_code: item.item_code, quantity: 1 })
}

function removeItem(code: string) {
  cart.value = cart.value.filter(line => line.item_code !== code)
}

function clearCart() {
  cart.value = []
  quoteResult.value = null
}

async function loadCatalog() {
  catalogLoading.value = true
  try {
    catalog.value = await api.get('/xfusion-asp/catalog')
  } catch {
    catalog.value = null
  } finally {
    catalogLoading.value = false
  }
}

async function refreshQuote() {
  const lines = cart.value
    .filter(line => Number(line.quantity) > 0)
    .map(line => ({ item_code: line.item_code, quantity: Number(line.quantity) }))
  if (!lines.length) {
    quoteResult.value = null
    return
  }
  try {
    quoteResult.value = await api.post('/xfusion-asp/quote', { lines })
  } catch {
    quoteResult.value = null
  }
}

function todayStamp(): string {
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${now.getFullYear()}${month}${day}`
}

function exportExcel() {
  if (!quoteResult.value) return
  exporting.value = true
  try {
    const rows = quoteResult.value.lines.map((line, index) => ({
      序号: index + 1,
      服务大类: line.section,
      类别: line.category || '',
      ITEM: line.item_name,
      行业: line.industry || '',
      级别: line.level || '',
      量纲: line.unit || '',
      数量: Number(line.quantity),
      下游未税单价: line.priced ? Number(line.unit_untaxed) : null,
      下游含税单价: line.priced ? Number(line.unit_taxed) : null,
      未税小计: line.priced ? Number(line.line_untaxed) : null,
      含税小计: line.priced ? Number(line.line_taxed) : null,
      备注: line.priced ? '' : '原表未给出下游基准价',
      详细描述: line.description || '',
    }))
    rows.push({
      序号: '',
      服务大类: '',
      类别: '',
      ITEM: '合计',
      行业: '',
      级别: '',
      量纲: '',
      数量: '',
      下游未税单价: '',
      下游含税单价: '',
      未税小计: Number(quoteResult.value.untaxed_total),
      含税小计: Number(quoteResult.value.taxed_total),
      备注: quoteResult.value.tax_note,
      详细描述: '',
    } as any)
    const sheet = XLSX.utils.json_to_sheet(rows)
    const book = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(book, sheet, '工程服务报价')
    const output = XLSX.write(book, { bookType: 'xlsx', type: 'array' })
    const name = `${projectName.value || '工程服务报价'}_${todayStamp()}.xlsx`
    saveAs(new Blob([output], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }), name)
  } finally {
    exporting.value = false
  }
}

async function saveHistory() {
  if (!quoteResult.value) return
  if (!getUserId()) {
    ElMessage.warning('请先登录后再写入历史记录')
    return
  }
  const lines = quoteResult.value.lines
  saving.value = true
  try {
    await api.post('/quote-history/', {
      file_name: `${projectName.value || '工程服务报价'}_${todayStamp()}.xlsx`,
      user_name: getUserName() || '系统用户',
      status: 'completed',
      quote_type: QUOTE_TYPE_XFUSION,
      total_amount: Number(quoteResult.value.taxed_total) || 0,
      device_count: lines.reduce((sum, line) => sum + Number(line.quantity || 0), 0),
      data_source: 'datacenter',
      quote_data: { lines },
      quote_metadata: {
        quote_type: QUOTE_TYPE_XFUSION,
        project_name: projectName.value,
        customer_name: customerName.value,
        tax_rate: 0.06,
        untaxed_total: Number(quoteResult.value.untaxed_total),
        tax_total: Number(quoteResult.value.tax_total),
        taxed_total: Number(quoteResult.value.taxed_total),
        table_data: lines,
      },
    })
    ElMessage.success('报价已写入历史记录')
  } catch {
    // 拦截器已提示
  } finally {
    saving.value = false
  }
}

onMounted(loadCatalog)
</script>

<style scoped>
.xfusion-model-page {
  padding: 1.5rem 2rem 2rem;
  color: #e5e7eb;
  background: #0a0e1a;
  min-height: 100%;
}
.page-header { margin-bottom: 1rem; }
.breadcrumb {
  display: flex;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.8rem;
  color: #6b7d96;
  margin-bottom: 0.75rem;
}
.breadcrumb-item.active { color: #c7d3e6; font-weight: 500; }
.breadcrumb-separator { font-size: 1rem; }
.page-title { margin: 0; font-size: 1.4rem; font-weight: 700; color: #f1f5f9; }
.page-subtitle { margin: 0.35rem 0 0; color: #8aa0c0; font-size: 0.9rem; }
.meta-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.meta-bar span {
  padding: 0.25rem 0.6rem;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.12);
  color: #9ec0ff;
  font-size: 0.78rem;
}
.tabs-bar {
  display: flex;
  gap: 0.35rem;
  margin-bottom: 1rem;
  border-bottom: 1px solid rgba(75, 97, 137, 0.25);
}
.tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.6rem 1rem;
  background: transparent;
  border: none;
  border-bottom: 2px solid transparent;
  color: #8aa0c0;
  cursor: pointer;
  font-size: 0.9rem;
}
.tab-btn.active { color: #74a8ff; border-bottom-color: #2563eb; font-weight: 600; }
.card {
  background: rgba(20, 30, 48, 0.6);
  border: 1px solid rgba(75, 97, 137, 0.25);
  border-radius: 0.6rem;
  padding: 1.1rem 1.2rem;
}
.filter-card { margin-bottom: 1rem; }
.quote-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(22rem, 0.9fr);
  gap: 1rem;
  align-items: start;
}
.card-header { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.85rem; }
.card-icon { color: #74a8ff; }
.card-title { margin: 0; font-size: 1rem; color: #e3eaf5; }
.card-hint { color: #6b7d96; font-size: 0.78rem; }
.form-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.8rem;
}
.form-grid.compact { grid-template-columns: 1fr 1fr; margin-bottom: 0.8rem; }
.form-item { display: flex; flex-direction: column; gap: 0.35rem; }
.form-item label { font-size: 0.78rem; color: #8aa0c0; }
.form-item input, .form-item select, .qty-input, .page-size {
  padding: 0.48rem 0.65rem;
  background: rgba(10, 16, 30, 0.8);
  border: 1px solid rgba(75, 97, 137, 0.4);
  border-radius: 0.4rem;
  color: #e3eaf5;
  font-size: 0.86rem;
}
.table-wrap {
  overflow: auto;
  border: 1px solid rgba(75, 97, 137, 0.25);
  border-radius: 0.5rem;
  max-height: 32rem;
}
.cart-wrap, .browse-wrap { max-height: 28rem; }
.data-table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
.data-table th {
  position: sticky;
  top: 0;
  text-align: left;
  padding: 0.5rem 0.7rem;
  background: #152033;
  color: #8aa0c0;
  font-weight: 500;
  white-space: nowrap;
}
.data-table td {
  padding: 0.5rem 0.7rem;
  border-top: 1px solid rgba(75, 97, 137, 0.16);
  vertical-align: top;
  color: #d6dfee;
}
.num { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.strong { color: #fbbf24; font-weight: 600; }
.item-name { color: #e8eef8; }
.item-meta { margin-top: 0.15rem; color: #6b7d96; font-size: 0.75rem; }
.empty { text-align: center; color: #6b7d96; padding: 1.4rem !important; }
.desc-row td { color: #b7c4d6; white-space: pre-wrap; line-height: 1.55; background: rgba(10, 16, 30, 0.35); }
.actions { white-space: nowrap; }
.btn-primary, .btn-secondary, .text-btn, .icon-btn, .page-btn {
  border: none;
  cursor: pointer;
}
.btn-primary, .btn-secondary {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  border-radius: 0.4rem;
  padding: 0.5rem 0.85rem;
  font-size: 0.84rem;
}
.btn-primary { background: #2563eb; color: #fff; }
.btn-primary.tiny { padding: 0.28rem 0.55rem; font-size: 0.76rem; }
.btn-primary:disabled, .btn-secondary:disabled { opacity: 0.45; cursor: not-allowed; }
.btn-secondary { background: rgba(75, 97, 137, 0.28); color: #e3eaf5; }
.text-btn { background: transparent; color: #8eb4ff; margin-right: 0.35rem; }
.icon-btn {
  width: 1.7rem;
  height: 1.7rem;
  background: transparent;
  color: #9fb0c8;
}
.qty-input { width: 4.5rem; }
.form-actions { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.9rem; }
.totals {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.6rem;
  margin-top: 0.85rem;
}
.totals div { display: flex; flex-direction: column; gap: 0.15rem; }
.totals span { color: #6b7d96; font-size: 0.75rem; }
.total-price { color: #fbbf24; font-size: 1.15rem; }
.pending-note { margin: 0.55rem 0 0; color: #fbbf24; font-size: 0.78rem; }
.pagination { display: flex; justify-content: flex-end; align-items: center; gap: 0.4rem; margin-top: 0.7rem; }
.page-btn {
  width: 2rem;
  height: 2rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: rgba(20, 30, 48, 0.6);
  border: 1px solid rgba(75, 97, 137, 0.3);
  border-radius: 0.35rem;
  color: #c7d3e6;
}
.page-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.page-cur { color: #c7d3e6; font-size: 0.82rem; }
@media (max-width: 1100px) {
  .quote-layout, .form-grid { grid-template-columns: 1fr; }
}
</style>

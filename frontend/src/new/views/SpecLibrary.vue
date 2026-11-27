<template>
  <div class="spec-library">
    <header class="page-hero">
      <div class="hero-inner">
        <div class="hero-copy">
          <p class="eyebrow">规格参数库</p>
          <h1>设备官方规格浏览</h1>
          <p class="subtitle">按厂商、系列、采集状态组合筛选；未收集到的型号也会列出，便于后续补齐</p>
        </div>
        <div class="hero-stats" v-if="stats">
          <div class="stat-pill">
            <span class="stat-num">{{ stats.total }}</span>
            <span class="stat-label">型号合计</span>
          </div>
          <div class="stat-pill ok">
            <span class="stat-num">{{ stats.with_fields }}</span>
            <span class="stat-label">已提取字段</span>
          </div>
          <div class="stat-pill warn">
            <span class="stat-num">{{ pendingCount }}</span>
            <span class="stat-label">待补充</span>
          </div>
        </div>
      </div>

      <div class="search-bar">
        <span class="material-symbols-outlined search-ico">search</span>
        <input
          v-model="keyword"
          type="text"
          placeholder="搜索型号、厂商、系列或编号…"
          @keydown.enter.prevent="reload(true)"
        />
        <button type="button" class="search-btn" @click="reload(true)">搜索</button>
        <button type="button" class="refresh-btn" :disabled="loading" @click="refreshData">刷新</button>
      </div>
    </header>

    <div class="workspace">
      <aside class="filter-rail">
        <div class="rail-head">
          <div>
            <h2>筛选条件</h2>
            <p>可多选组合</p>
          </div>
          <button v-if="activeFilterCount" type="button" class="text-btn" @click="clearFilters">清空</button>
        </div>

        <div v-for="facet in facetDefs" :key="facet.key" class="facet-block">
          <button type="button" class="facet-toggle" @click="toggleFacet(facet.key)">
            <span>{{ facet.label }}</span>
            <span class="facet-meta">
              <span v-if="(filters[facet.key] || []).length" class="chip-count">{{ filters[facet.key].length }}</span>
              <span class="material-symbols-outlined" :class="{ open: openFacets[facet.key] }">expand_more</span>
            </span>
          </button>
          <div v-show="openFacets[facet.key]" class="facet-body">
            <div v-if="loadingFacets" class="facet-empty">加载中…</div>
            <template v-else>
              <label
                v-for="val in (facetOptions[facet.key] || [])"
                :key="val"
                class="facet-option"
              >
                <input
                  type="checkbox"
                  :checked="(filters[facet.key] || []).includes(val)"
                  @change="toggleFilterValue(facet.key, val)"
                />
                <span class="opt-text" :title="val">{{ displayFacetValue(facet.key, val) }}</span>
              </label>
              <div v-if="!(facetOptions[facet.key] || []).length" class="facet-empty">暂无选项</div>
            </template>
          </div>
        </div>
      </aside>

      <section class="results-pane">
        <div class="results-toolbar">
          <div class="count-line">
            共 <strong>{{ total }}</strong> 个型号
            <span v-if="activeFilterCount" class="muted">· 已选 {{ activeFilterCount }} 组筛选</span>
          </div>
          <div class="toolbar-right">
            <label class="sort-wrap">
              排序
              <select v-model="sort" @change="reload(true)">
                <option value="model">型号</option>
                <option value="manufacturer">厂商</option>
                <option value="result">采集结果</option>
                <option value="fields_desc">字段数</option>
              </select>
            </label>
          </div>
        </div>

        <div v-if="loading" class="state-box">
          <div class="spinner"></div>
          <p>正在加载规格数据…</p>
        </div>

        <div v-else-if="!items.length" class="state-box">
          <span class="material-symbols-outlined empty-ico">inventory_2</span>
          <p>没有匹配的型号</p>
          <button type="button" class="ghost-btn" @click="clearFilters">清除筛选</button>
        </div>

        <div v-else class="list-wrap">
          <table class="spec-table">
            <thead>
              <tr>
                <th class="col-cat">类型</th>
                <th class="col-model">设备型号</th>
                <th class="col-mfr">厂商</th>
                <th class="col-series">系列</th>
                <th class="col-batch">批次</th>
                <th class="col-status">采集结果</th>
                <th class="col-fields">字段数</th>
                <th class="col-action">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in items"
                :key="item.id"
                :class="statusClass(item.collection_result)"
                @click="openDetail(item)"
              >
                <td class="col-cat">
                  <span class="cat-badge">{{ item.device_category }}</span>
                </td>
                <td class="col-model">
                  <div class="model-cell">
                    <span class="model-name">{{ item.model }}</span>
                    <span v-if="item.product_code" class="model-code">{{ item.product_code }}</span>
                  </div>
                </td>
                <td class="col-mfr" :title="item.manufacturer">{{ item.manufacturer }}</td>
                <td class="col-series" :title="item.series || ''">{{ item.series || '—' }}</td>
                <td class="col-batch" :title="item.batch || ''">{{ item.batch || '—' }}</td>
                <td class="col-status">
                  <span class="status-badge" :class="statusClass(item.collection_result)">
                    {{ statusLabel(item.collection_result) }}
                  </span>
                </td>
                <td class="col-fields">
                  <span class="field-count" :class="{ zero: !item.field_count }">{{ item.field_count || 0 }}</span>
                </td>
                <td class="col-action">
                  <button type="button" class="row-link" @click.stop="openDetail(item)">
                    {{ item.field_count ? '查看规格' : '查看占位' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="totalPages > 1" class="pager">
          <button type="button" class="ghost-btn" :disabled="page <= 1" @click="goPage(page - 1)">上一页</button>
          <span>{{ page }} / {{ totalPages }}</span>
          <button type="button" class="ghost-btn" :disabled="page >= totalPages" @click="goPage(page + 1)">下一页</button>
        </div>
      </section>
    </div>

    <div v-if="detail" class="detail-mask" @click.self="closeDetail">
      <aside class="detail-drawer">
        <header class="drawer-head">
          <div>
            <div class="drawer-badges">
              <span class="cat-badge">{{ detail.device_category }}</span>
              <span class="status-badge" :class="statusClass(detail.collection_result)">
                {{ statusLabel(detail.collection_result) }}
              </span>
            </div>
            <h2>{{ detail.model }}</h2>
            <p>{{ detail.manufacturer }}<template v-if="detail.series"> · {{ detail.series }}</template></p>
          </div>
          <button type="button" class="icon-close" @click="closeDetail">
            <span class="material-symbols-outlined">close</span>
          </button>
        </header>

        <div class="drawer-meta">
          <div v-if="detail.product_code"><label>编号</label><span>{{ detail.product_code }}</span></div>
          <div v-if="detail.batch"><label>批次</label><span>{{ detail.batch }}</span></div>
          <div v-if="detail.site"><label>站点</label><span>{{ detail.site }}</span></div>
          <div v-if="detail.collect_date"><label>采集日期</label><span>{{ detail.collect_date }}</span></div>
          <div v-if="detail.channel_type"><label>渠道</label><span>{{ detail.channel_type }}</span></div>
          <div v-if="detail.pdf_filename" class="full">
            <label>规格文件</label>
            <div class="pdf-row">
              <span class="pdf-name" :title="detail.pdf_filename">{{ pdfDisplayName(detail.pdf_filename) }}</span>
              <el-button
                v-if="detail.has_pdf"
                type="success"
                size="small"
                @click="downloadPdf(detail)"
              >下载 PDF</el-button>
              <span v-else class="pdf-missing">文件未入库</span>
            </div>
          </div>
          <div v-if="detail.page_url" class="full">
            <label>页面地址</label>
            <a :href="detail.page_url" target="_blank" rel="noopener">{{ detail.page_url }}</a>
          </div>
          <div v-if="detail.remark" class="full"><label>备注</label><span>{{ detail.remark }}</span></div>
        </div>

        <div v-if="detailLoading" class="state-box compact">
          <div class="spinner"></div>
        </div>

        <div v-else-if="!detail.fields?.length" class="empty-spec">
          <span class="material-symbols-outlined">pending_actions</span>
          <h3>{{ emptyTitle(detail.collection_result) }}</h3>
          <p>{{ emptyHint(detail.collection_result) }}</p>
        </div>

        <div v-else class="spec-sections">
          <div v-for="sec in detail.sections" :key="sec.name" class="spec-section">
            <button type="button" class="section-toggle" @click="toggleSection(sec.name)">
              <span>{{ sec.name }}</span>
              <span class="section-meta">
                {{ sec.fields.length }} 项
                <span class="material-symbols-outlined" :class="{ open: sectionOpen[sec.name] !== false }">expand_more</span>
              </span>
            </button>
            <table v-show="sectionOpen[sec.name] !== false">
              <tbody>
                <tr v-for="f in sec.fields" :key="f.id">
                  <th>{{ f.field_name }}</th>
                  <td>{{ f.field_value }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import api from '../../api'

const props = defineProps<{ focusSpecId?: number | null }>()

type SpecProduct = {
  id: number
  batch: string
  source?: string
  product_code?: string
  manufacturer: string
  series?: string
  model: string
  device_category: string
  collection_result: string
  site?: string
  page_url?: string
  collect_date?: string
  channel_type?: string
  channel_note?: string
  pdf_filename?: string
  field_count: number
  remark?: string
  has_pdf?: boolean
}

type SpecDetail = SpecProduct & {
  fields: Array<{ id: number; section?: string; field_name: string; field_value: string }>
  sections: Array<{ name: string; fields: Array<{ id: number; field_name: string; field_value: string }> }>
}

const facetDefs = [
  { key: 'device_category', label: '设备类型' },
  { key: 'collection_result', label: '采集结果' },
  { key: 'manufacturer', label: '厂商' },
  { key: 'series', label: '设备系列' },
  { key: 'batch', label: '批次' },
  { key: 'site', label: '站点' },
  { key: 'channel_type', label: '渠道类型' },
  { key: 'collect_date', label: '采集日期' },
] as const

const keyword = ref('')
const sort = ref('model')
const page = ref(1)
const pageSize = 40
const total = ref(0)
const items = ref<SpecProduct[]>([])
const loading = ref(false)
const loadingFacets = ref(false)
const filters = reactive<Record<string, string[]>>({})
const facetOptions = reactive<Record<string, string[]>>({})
const openFacets = reactive<Record<string, boolean>>({
  device_category: true,
  collection_result: true,
  manufacturer: true,
  series: false,
  batch: false,
  site: false,
  channel_type: false,
  collect_date: false,
})
const stats = ref<{ total: number; with_fields: number; by_result: Record<string, number> } | null>(null)
const detail = ref<SpecDetail | null>(null)
const detailLoading = ref(false)
const sectionOpen = reactive<Record<string, boolean>>({})

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const activeFilterCount = computed(() => Object.values(filters).filter(v => v?.length).length)
const pendingCount = computed(() => {
  if (!stats.value) return 0
  const r = stats.value.by_result || {}
  return (r['无官方规格页'] || 0) + (r['未收集'] || 0)
})

function statusLabel(result: string) {
  if (result?.startsWith('已提取')) return result === '已提取' ? '已提取' : result
  if (result === '无官方规格页') return '无官方规格页'
  if (result === '未收集') return '未收集'
  return result || '未知'
}

function statusClass(result: string) {
  if (result?.startsWith('已提取')) return 'is-ok'
  if (result === '无官方规格页') return 'is-empty'
  if (result === '未收集') return 'is-pending'
  return ''
}

function displayFacetValue(key: string, val: string) {
  if (key === 'collection_result') return statusLabel(val)
  return val
}

function emptyTitle(result: string) {
  if (result === '未收集') return '规格尚未采集'
  if (result === '无官方规格页') return '未找到官方规格页'
  return '暂无规格字段'
}

function emptyHint(result: string) {
  if (result === '未收集') return '该型号在采集批次中，但规格表尚未落行，后续可在此补充。'
  if (result === '无官方规格页') return '已检索官方渠道但未找到可用规格表，保留占位便于复查。'
  return '当前没有可展示的官网字段原文。'
}

function toggleFacet(key: string) {
  openFacets[key] = !openFacets[key]
}

function toggleFilterValue(key: string, val: string) {
  const cur = new Set(filters[key] || [])
  if (cur.has(val)) cur.delete(val)
  else cur.add(val)
  filters[key] = Array.from(cur)
  reload(true)
}

function clearFilters() {
  Object.keys(filters).forEach(k => { filters[k] = [] })
  keyword.value = ''
  reload(true)
}

function filterPayload() {
  const out: Record<string, string[]> = {}
  Object.entries(filters).forEach(([k, v]) => {
    if (v?.length) out[k] = v
  })
  return out
}

async function loadStats() {
  try {
    stats.value = await api.get('/device-specs/stats')
  } catch {
    stats.value = null
  }
}

async function loadFacets() {
  loadingFacets.value = true
  try {
    const data = await api.get('/device-specs/facets', {
      params: {
        keyword: keyword.value || undefined,
        field_filters: JSON.stringify(filterPayload()),
      },
    })
    facetDefs.forEach(f => {
      facetOptions[f.key] = data?.[f.key] || []
    })
  } finally {
    loadingFacets.value = false
  }
}

async function reload(resetPage = false) {
  if (resetPage) page.value = 1
  loading.value = true
  try {
    const data = await api.get('/device-specs/', {
      params: {
        keyword: keyword.value || undefined,
        field_filters: JSON.stringify(filterPayload()),
        page: page.value,
        page_size: pageSize,
        sort: sort.value,
      },
    })
    items.value = data?.items || []
    total.value = data?.total || 0
    await loadFacets()
  } finally {
    loading.value = false
  }
}

/** 手动刷新列表/统计/筛选项，保留关键词、筛选与当前页 */
async function refreshData() {
  await loadStats()
  await reload(false)
}

function goPage(p: number) {
  page.value = p
  reload(false)
}

async function openDetail(item: SpecProduct) {
  detail.value = { ...item, fields: [], sections: [] }
  detailLoading.value = true
  Object.keys(sectionOpen).forEach(k => delete sectionOpen[k])
  try {
    const data = await api.get(`/device-specs/${item.id}`)
    detail.value = data
    ;(data?.sections || []).forEach((sec: { name: string }) => {
      sectionOpen[sec.name] = true
    })
  } finally {
    detailLoading.value = false
  }
}

function toggleSection(name: string) {
  sectionOpen[name] = sectionOpen[name] === false
}

function closeDetail() {
  detail.value = null
}

function pdfDisplayName(path?: string) {
  if (!path) return ''
  const parts = path.replace(/\\/g, '/').split('/')
  return parts[parts.length - 1] || path
}

function downloadPdf(item: SpecProduct) {
  if (!item?.id || !item.has_pdf) return
  const base = (api.defaults.baseURL || '').replace(/\/$/, '')
  window.open(`${base}/device-specs/${item.id}/pdf`, '_blank')
}

function openFocusedSpec(id?: number | null) {
  if (!id) return
  openDetail({ id, model: '', manufacturer: '', batch: '', device_category: '主机', collection_result: '', field_count: 0 })
}

onMounted(async () => {
  openFocusedSpec(props.focusSpecId)
  await loadStats()
  await reload(true)
})

watch(() => props.focusSpecId, id => openFocusedSpec(id))

watch(keyword, () => {
  // facets refresh on explicit search
})
</script>

<style scoped>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700;900&family=Space+Grotesk:wght@500;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap');

.spec-library {
  --bg: #0f141d;
  --panel: #161d2a;
  --panel-2: #1b2433;
  --line: #2a3548;
  --text: #e8eef8;
  --muted: #8fa0b8;
  --accent: #2f6fed;
  --ok: #1f9d6a;
  --warn: #c9851a;
  --empty: #6b7c94;
  font-family: "Noto Sans SC", sans-serif;
  color: var(--text);
  background: var(--bg);
  min-height: 100%;
  display: flex;
  flex-direction: column;
  flex: 1;
}

.page-hero {
  padding: 1.25rem 1.5rem 1rem;
  border-bottom: 1px solid var(--line);
  background:
    radial-gradient(ellipse at 10% 0%, rgba(47, 111, 237, 0.18), transparent 45%),
    linear-gradient(180deg, #121925 0%, var(--bg) 100%);
}

.hero-inner {
  display: flex;
  justify-content: space-between;
  gap: 1.5rem;
  align-items: flex-end;
  max-width: 1400px;
  margin: 0 auto 1rem;
}

.eyebrow {
  margin: 0 0 0.35rem;
  color: #7ea2ff;
  font-size: 0.75rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.hero-copy h1 {
  margin: 0;
  font-family: "Space Grotesk", "Noto Sans SC", sans-serif;
  font-size: 1.65rem;
  font-weight: 700;
}

.subtitle {
  margin: 0.4rem 0 0;
  color: var(--muted);
  font-size: 0.9rem;
  max-width: 36rem;
}

.hero-stats {
  display: flex;
  gap: 0.75rem;
}

.stat-pill {
  min-width: 96px;
  padding: 0.65rem 0.85rem;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
}

.stat-pill.ok { border-color: rgba(31, 157, 106, 0.45); }
.stat-pill.warn { border-color: rgba(201, 133, 26, 0.45); }

.stat-num {
  font-family: "Space Grotesk", sans-serif;
  font-size: 1.25rem;
  font-weight: 700;
}

.stat-label {
  color: var(--muted);
  font-size: 0.75rem;
}

.search-bar {
  max-width: 1400px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.35rem 0.35rem 0.35rem 0.85rem;
}

.search-ico { color: var(--muted); }

.search-bar input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  color: var(--text);
  font-size: 0.95rem;
  height: 42px;
}

.search-btn {
  border: none;
  border-radius: 9px;
  background: var(--accent);
  color: white;
  font-weight: 700;
  padding: 0.65rem 1.15rem;
  cursor: pointer;
}

.refresh-btn {
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--panel-2);
  color: var(--text);
  font-weight: 700;
  padding: 0.65rem 1.15rem;
  cursor: pointer;
}

.refresh-btn:hover:not(:disabled) {
  border-color: var(--accent);
  color: var(--accent);
}

.refresh-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.workspace {
  flex: 1;
  display: grid;
  grid-template-columns: 280px 1fr;
  gap: 0;
  max-width: 1400px;
  width: 100%;
  margin: 0 auto;
  min-height: 0;
}

.filter-rail {
  border-right: 1px solid var(--line);
  background: #121925;
  padding: 1rem 0.85rem 2rem;
  overflow: auto;
}

.rail-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 0.85rem;
  padding: 0 0.25rem;
}

.rail-head h2 {
  margin: 0;
  font-size: 0.95rem;
}

.rail-head p {
  margin: 0.15rem 0 0;
  color: var(--muted);
  font-size: 0.75rem;
}

.text-btn, .ghost-btn {
  border: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  border-radius: 8px;
  padding: 0.35rem 0.65rem;
  cursor: pointer;
  font-size: 0.8rem;
}

.text-btn { border: none; color: #7ea2ff; }

.facet-block {
  border: 1px solid var(--line);
  border-radius: 10px;
  margin-bottom: 0.55rem;
  background: var(--panel);
  overflow: hidden;
}

.facet-toggle {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  padding: 0.65rem 0.75rem;
  background: transparent;
  border: none;
  color: var(--text);
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: 600;
}

.facet-meta {
  display: flex;
  align-items: center;
  gap: 0.25rem;
  color: var(--muted);
}

.facet-meta .material-symbols-outlined {
  transition: transform 0.15s;
}

.facet-meta .material-symbols-outlined.open {
  transform: rotate(180deg);
}

.chip-count {
  background: rgba(47, 111, 237, 0.2);
  color: #9cbcff;
  border-radius: 999px;
  padding: 0.05rem 0.45rem;
  font-size: 0.72rem;
}

.facet-body {
  max-height: 220px;
  overflow: auto;
  border-top: 1px solid var(--line);
  padding: 0.35rem 0.45rem 0.55rem;
}

.facet-option {
  display: flex;
  align-items: flex-start;
  gap: 0.45rem;
  padding: 0.3rem 0.35rem;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.8rem;
  color: #c9d4e5;
}

.facet-option:hover { background: rgba(255, 255, 255, 0.04); }

.opt-text {
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.facet-empty {
  color: var(--muted);
  font-size: 0.78rem;
  padding: 0.5rem;
}

.results-pane {
  padding: 1rem 1.15rem 2rem;
  overflow: auto;
}

.results-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.85rem;
}

.count-line strong { color: #fff; }
.muted { color: var(--muted); font-size: 0.85rem; }

.sort-wrap {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  color: var(--muted);
  font-size: 0.85rem;
}

.sort-wrap select {
  background: var(--panel);
  color: var(--text);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 0.4rem 0.55rem;
}

.list-wrap {
  border: 1px solid var(--line);
  border-radius: 12px;
  overflow: auto;
  background: var(--panel);
}

.spec-table {
  width: 100%;
  border-collapse: collapse;
  min-width: 860px;
}

.spec-table thead th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: #1a2231;
  color: #9aabbf;
  font-size: 0.75rem;
  font-weight: 600;
  text-align: left;
  padding: 0.7rem 0.75rem;
  border-bottom: 1px solid var(--line);
  white-space: nowrap;
}

.spec-table tbody td {
  padding: 0.72rem 0.75rem;
  border-bottom: 1px solid rgba(42, 53, 72, 0.75);
  font-size: 0.84rem;
  vertical-align: middle;
  color: #d5deec;
}

.spec-table tbody tr {
  cursor: pointer;
  transition: background 0.12s;
}

.spec-table tbody tr:hover {
  background: rgba(47, 111, 237, 0.08);
}

.spec-table tbody tr:last-child td {
  border-bottom: none;
}

.spec-table tbody tr.is-ok {
  box-shadow: inset 3px 0 0 var(--ok);
}

.spec-table tbody tr.is-empty {
  box-shadow: inset 3px 0 0 var(--empty);
}

.spec-table tbody tr.is-pending {
  box-shadow: inset 3px 0 0 var(--warn);
}

.col-cat { width: 72px; }
.col-model { min-width: 180px; }
.col-mfr { min-width: 140px; max-width: 200px; }
.col-series { min-width: 110px; max-width: 160px; }
.col-batch { min-width: 110px; max-width: 150px; }
.col-status { width: 130px; }
.col-fields { width: 72px; text-align: right; }
.col-action { width: 96px; text-align: right; }

.col-mfr,
.col-series,
.col-batch {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.model-cell {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
}

.model-name {
  font-weight: 700;
  color: #fff;
  line-height: 1.3;
  word-break: break-word;
}

.model-code {
  color: var(--muted);
  font-size: 0.72rem;
}

.cat-badge, .status-badge {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.12rem 0.5rem;
  font-size: 0.72rem;
  border: 1px solid var(--line);
  color: #c5d2e6;
  white-space: nowrap;
}

.status-badge {
  background: rgba(255, 255, 255, 0.04);
}

.status-badge.is-ok {
  color: #8fe0bc;
  border-color: rgba(31, 157, 106, 0.4);
}

.status-badge.is-pending {
  color: #f0c27a;
  border-color: rgba(201, 133, 26, 0.45);
}

.status-badge.is-empty {
  color: #a9b7cc;
}

.field-count {
  font-variant-numeric: tabular-nums;
  color: #c5d2e6;
  font-weight: 600;
}

.field-count.zero {
  color: var(--muted);
  font-weight: 500;
}

.row-link {
  border: none;
  background: transparent;
  color: #9cbcff;
  cursor: pointer;
  font-size: 0.8rem;
  padding: 0;
}

.row-link:hover {
  text-decoration: underline;
}

.state-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.65rem;
  min-height: 240px;
  color: var(--muted);
}

.state-box.compact { min-height: 120px; }

.empty-ico { font-size: 2.4rem; opacity: 0.55; }

.spinner {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: 3px solid rgba(255, 255, 255, 0.12);
  border-top-color: var(--accent);
  animation: spin 0.8s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

.pager {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0.85rem;
  margin-top: 1.25rem;
  color: var(--muted);
}

.detail-mask {
  position: fixed;
  inset: 0;
  background: rgba(6, 10, 16, 0.62);
  z-index: 80;
  display: flex;
  justify-content: flex-end;
}

.detail-drawer {
  width: min(560px, 100vw);
  height: 100%;
  background: #121925;
  border-left: 1px solid var(--line);
  overflow: auto;
  padding: 1.15rem 1.15rem 2rem;
  box-shadow: -18px 0 40px rgba(0, 0, 0, 0.35);
}

.drawer-head {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1rem;
}

.drawer-head h2 {
  margin: 0.45rem 0 0.2rem;
  font-size: 1.35rem;
}

.drawer-head p {
  margin: 0;
  color: var(--muted);
}

.drawer-badges {
  display: flex;
  gap: 0.4rem;
}

.icon-close {
  border: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  width: 36px;
  height: 36px;
  border-radius: 10px;
  cursor: pointer;
}

.drawer-meta {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.65rem;
  margin-bottom: 1.1rem;
  padding: 0.85rem;
  border-radius: 12px;
  background: var(--panel);
  border: 1px solid var(--line);
}

.drawer-meta div {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 0;
}

.drawer-meta .full { grid-column: 1 / -1; }

.drawer-meta label {
  color: var(--muted);
  font-size: 0.72rem;
}

.drawer-meta span, .drawer-meta a {
  color: var(--text);
  font-size: 0.84rem;
  word-break: break-all;
}

.drawer-meta a { color: #9cbcff; }

.pdf-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.pdf-name {
  flex: 1;
  min-width: 0;
  word-break: break-all;
}

.pdf-missing {
  color: #c4a574 !important;
  font-size: 0.78rem !important;
}

.empty-spec {
  text-align: center;
  padding: 2.5rem 1rem;
  color: var(--muted);
  border: 1px dashed var(--line);
  border-radius: 14px;
}

.empty-spec .material-symbols-outlined {
  font-size: 2rem;
  margin-bottom: 0.4rem;
}

.empty-spec h3 {
  margin: 0.2rem 0;
  color: var(--text);
}

.empty-spec p {
  margin: 0.35rem auto 0;
  max-width: 22rem;
  font-size: 0.85rem;
}

.spec-sections {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.section-toggle {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  margin: 0 0 0.45rem;
  padding: 0.45rem 0.55rem;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.03);
  color: #9cbcff;
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
}

.section-meta {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  color: var(--muted);
  font-size: 0.75rem;
  font-weight: 500;
}

.section-meta .material-symbols-outlined {
  font-size: 1.1rem;
  transition: transform 0.15s;
}

.section-meta .material-symbols-outlined.open {
  transform: rotate(180deg);
}

.spec-section table {
  width: 100%;
  border-collapse: collapse;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 12px;
  overflow: hidden;
}

.spec-section th,
.spec-section td {
  padding: 0.7rem 0.8rem;
  border-bottom: 1px solid var(--line);
  vertical-align: top;
  font-size: 0.84rem;
  text-align: left;
}

.spec-section th {
  width: 36%;
  color: #a9b7cc;
  font-weight: 500;
  background: rgba(255, 255, 255, 0.02);
}

.spec-section tr:last-child th,
.spec-section tr:last-child td {
  border-bottom: none;
}

.spec-section td {
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--text);
}

@media (max-width: 960px) {
  .workspace { grid-template-columns: 1fr; }
  .filter-rail {
    border-right: none;
    border-bottom: 1px solid var(--line);
    max-height: 320px;
  }
  .hero-inner { flex-direction: column; align-items: flex-start; }
}
</style>

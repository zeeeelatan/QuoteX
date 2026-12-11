<template>
  <div class="storage-device-library">
    <header class="page-hero">
      <div class="hero-inner">
        <div class="hero-copy">
          <p class="eyebrow">设备数据库</p>
          <h1>存储设备库 <span class="ver-badge">v1.0 标准配置模型</span></h1>
          <p class="subtitle">9 大报价族 · 44 套标准配置模板 · 三价分离（原整机价 / 标准配置参考价 / 满配参考价）· 型号配置器按选项组计价，未配齐时模板兜底</p>
        </div>
        <div v-if="summary" class="hero-stats">
          <div class="stat-pill">
            <span class="stat-num">{{ summary.priced_devices.toLocaleString() }}</span>
            <span class="stat-label">有效计价设备</span>
          </div>
          <div class="stat-pill">
            <span class="stat-num">{{ summary.template_count }}</span>
            <span class="stat-label">标准模板</span>
          </div>
          <div class="stat-pill info">
            <span class="stat-num">{{ summary.coverage_rate }}%</span>
            <span class="stat-label">有效覆盖率</span>
          </div>
          <div class="stat-pill">
            <span class="stat-num">{{ summary.median_ratio }}×</span>
            <span class="stat-label">标配/原价中位</span>
          </div>
        </div>
      </div>

      <div class="search-bar">
        <span class="material-symbols-outlined search-ico">search</span>
        <input
          v-model="keyword"
          type="text"
          placeholder="搜索厂商、系列、型号、标准ID…"
          @keydown.enter.prevent="loadDevices(true)"
        />
        <div class="actions">
          <el-button type="primary" :loading="loading" @click="loadDevices(true)">搜索</el-button>
          <el-button @click="exportExcel">导出核对表</el-button>
        </div>
      </div>
    </header>

    <div class="workspace">
      <DeviceFilterRail
        :facet-defs="facetDefs"
        :facet-options="facetOptions"
        :filters="filters"
        :active-filter-count="activeFilterCount"
        :default-open="['manufacturer', 'storage_family', 'category_3']"
        @toggle="toggleFilterValue"
        @clear="clearFilters"
      />

      <section class="results-pane">
        <div class="results-toolbar">
          <div class="count-line">
            共 <strong>{{ total.toLocaleString('zh-CN') }}</strong> 个型号
            <span v-if="activeFilterCount" class="muted">· 已选 {{ activeFilterCount }} 组筛选</span>
          </div>
        </div>

        <div v-if="loading" class="state-box">
          <div class="spinner"></div>
          <p>正在加载设备数据…</p>
        </div>

        <div v-else-if="!devices.length" class="state-box">
          <span class="material-symbols-outlined empty-ico">database</span>
          <p>没有匹配的型号</p>
          <button type="button" class="ghost-btn" @click="clearFilters">清除筛选</button>
        </div>

        <div v-else class="table-container">
      <table class="dev-table">
        <thead>
          <tr>
            <th style="width:100px">标准ID</th>
            <th style="width:155px">厂商</th>
            <th>设备型号 / 系列</th>
            <th style="width:95px">报价族</th>
            <th style="width:165px">标准模板</th>
            <th class="num" style="width:110px">原整机价</th>
            <th class="num" style="width:120px">标准配置参考价</th>
            <th class="num" style="width:120px">满配参考价</th>
            <th class="num" style="width:72px">比值</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="d in devices" :key="d.id" class="clickable" @click="openDetail(d)">
            <td class="mono muted">{{ d.standard_id }}</td>
            <td>{{ d.manufacturer }}</td>
            <td>
              <div class="model-name">{{ d.model }}</div>
              <div class="series-sub">{{ d.series || d.category_3 }}</div>
            </td>
            <td><span class="fam-tag">{{ d.storage_family }}</span></td>
            <td><span class="tpl-tag">{{ d.template_id }}</span> {{ d.template_name }}</td>
            <td class="num mono muted">{{ fmtMoney(d.original_price) }}</td>
            <td class="num mono price-main-cell">{{ fmtMoney(d.standard_price) }}</td>
            <td class="num mono">{{ fmtMoney(d.full_price) }}</td>
            <td class="num mono" :class="ratioClass(d.price_ratio)">
              {{ d.price_ratio != null ? `${d.price_ratio.toFixed(2)}×` : '—' }}
            </td>
          </tr>
        </tbody>
      </table>
        </div>

        <div v-if="totalPages > 1 && !loading" class="pager">
          <button type="button" class="ghost-btn" :disabled="page <= 1" @click="goPage(page - 1)">上一页</button>
          <span>{{ page }} / {{ totalPages }}</span>
          <button type="button" class="ghost-btn" :disabled="page >= totalPages" @click="goPage(page + 1)">下一页</button>
        </div>
      </section>
    </div>

    <!-- 设备详情抽屉（板块与样式对齐主机设备库） -->
    <div v-if="detail" class="detail-mask" @click.self="detail = null">
      <aside class="detail-drawer">
        <header class="drawer-head">
          <div class="drawer-hero">
            <div class="hero-media" :style="thumbStyle(detail.manufacturer)">
              <span class="material-symbols-outlined">database</span>
              <span class="media-hint">设备图片待补充</span>
            </div>
            <div class="hero-text">
              <div class="drawer-badges">
                <span v-if="detail.storage_family" class="cat-badge">{{ detail.storage_family }}</span>
                <span v-if="detail.category_3 && detail.category_3 !== detail.storage_family" class="cat-badge subtle">{{ detail.category_3 }}</span>
                <span v-if="detail.lifecycle_status" class="status-badge" :class="lifeClass(detail.lifecycle_status)">
                  {{ detail.lifecycle_status }}
                </span>
                <span v-if="detail.controller_qty != null" class="cat-badge subtle">
                  控制器 {{ detail.controller_qty }} 控<template v-if="detail.max_controllers"> / 最大 {{ detail.max_controllers }} 控</template>
                </span>
              </div>
              <h2>{{ detail.model }}</h2>
              <p>{{ detail.manufacturer }}<template v-if="detail.series"> · {{ detail.series }}</template></p>
              <div class="actions">
                <el-button
                  type="primary"
                  size="small"
                  :disabled="!detail.spec_product_id"
                  @click="openSpecOverlay"
                >
                  <span class="material-symbols-outlined btn-ico">developer_board</span>
                  查看规格库
                </el-button>
                <span v-if="detail.spec" class="map-note">
                  <template v-if="detail.spec_match_method">按{{ detail.spec_match_method }}映射 · </template>
                  {{ detail.spec.field_count }} 个规格字段
                </span>
                <span v-else class="map-note warn">规格库暂无该型号</span>
              </div>
            </div>
          </div>
          <button type="button" class="icon-close" @click="detail = null">
            <span class="material-symbols-outlined">close</span>
          </button>
        </header>

        <div v-if="detailLoading" class="state-box compact"><div class="spinner"></div></div>

        <template v-else>
          <section class="drawer-section">
            <h4>官方产品定义</h4>
            <p class="definition">{{ detail.official_definition || '—' }}</p>
          </section>

          <section class="drawer-section">
            <h4>价格构成</h4>
            <div class="price-summary">
              <div class="price-main">
                <label>整机参考价（百元取整）</label>
                <strong v-if="detail.standard_price != null">
                  ¥{{ fmtPlain(detail.standard_price) }}
                  <span v-if="detail.confidence" class="conf-badge large">{{ detail.confidence }} 级</span>
                </strong>
                <strong v-else class="muted">{{ detail.price_basis || '需人工定价' }}</strong>
                <span v-if="detail.standard_price != null" class="basis-tag">{{ detail.bom_source === 'device_bom' ? '配置器' : '模板兜底' }}</span>
                <span class="conf-note">{{ priceSourceNote(detail) }}</span>
              </div>
              <div class="price-side">
                <div><label>满配参考价</label><span>{{ moneyOrDash(detail.full_price) }}</span></div>
                <div><label>取价来源</label><span>{{ display(detail.price_source) }}</span></div>
                <div><label>品牌系数（核心底座）</label><span>{{ detail.brand_coef ?? '—' }}</span></div>
                <div><label>原整机价</label><span>{{ moneyOrDash(detail.original_price) }}</span></div>
                <div class="span-2">
                  <label>参考价/原价</label>
                  <span :class="{ 'deviation-hit': ['偏高', '偏低'].includes(detail.price_deviation) }">
                    {{ detail.price_ratio != null ? (detail.price_ratio * 100).toFixed(1) + '%' : '—' }}
                    <template v-if="['偏高', '偏低'].includes(detail.price_deviation)">（{{ detail.price_deviation }}，请复核）</template>
                  </span>
                </div>
              </div>
            </div>
            <p v-if="!detail.template_id && detail.bom_source !== 'device_bom'" class="muted small">未套用标准配置模板，报价时需人工定价；原整机价仅作参考。</p>
            <p v-else-if="detail.price_basis === '需人工定价'" class="muted small">当前配置无法完整求值，报价时需人工定价；原整机价仅作参考。</p>
            <p v-if="detail.formula_error" class="warn-line">{{ detail.formula_error }}</p>
          </section>

          <section class="drawer-section">
            <h4>标准配置模板</h4>
            <template v-if="tplQuote">
              <div class="tpl-meta">
                <span class="tpl-id">{{ tplQuote.template_id }}</span>
                <span class="tpl-name">{{ tplQuote.template_name || '—' }}</span>
                <span v-if="detail.bom_source !== 'device_bom'" class="basis-tag">当前取价</span>
                <span v-else class="muted small">配置器已配齐，模板价仅作对照</span>
              </div>
              <div class="kv-grid four tpl-prices">
                <div><label>模板标配价</label><span>{{ moneyOrDash(tplQuote.standard_price) }}</span></div>
                <div><label>标配精确值</label><span>{{ moneyOrDash(tplQuote.standard_exact) }}</span></div>
                <div><label>模板满配价</label><span>{{ moneyOrDash(tplQuote.full_price) }}</span></div>
                <div><label>满配精确值</label><span>{{ moneyOrDash(tplQuote.full_exact) }}</span></div>
              </div>
              <p v-if="tplQuote.standard_config" class="muted small tpl-cfg">{{ tplQuote.standard_config }}</p>
              <div v-if="tplRows.length" class="breakdown">
                <div v-for="row in tplRows" :key="row.key" class="bd-row">
                  <span class="bd-label">{{ row.label }}</span>
                  <span class="bd-note" :title="row.note">{{ row.note }}</span>
                  <span class="bd-val">{{ moneyOrDash(row.value) }}</span>
                </div>
                <div class="bd-row total">
                  <span class="bd-label">部件合计</span>
                  <span class="bd-note">底座×{{ tplQuote.brand_coef }}，通用×1.0</span>
                  <span class="bd-val">{{ moneyOrDash(tplQuote.standard_exact) }}</span>
                </div>
              </div>
              <p v-if="tplQuote.formula_error" class="warn-line">{{ tplQuote.formula_error }}</p>
            </template>
            <p v-else class="muted small">未套用标准配置模板。</p>
          </section>

          <section v-if="detail.standard_id && !detail.is_archived" class="drawer-section">
            <h4>型号配置器</h4>
            <StorageConfigPanel
              :device-id="detail.id"
              :api-base="API_URL"
              :configurator="detail.configurator || null"
              :option-groups="optionGroups"
              :parts="allParts"
              :template-id="detail.template_id"
              @changed="refreshDetail"
            />
          </section>

          <section class="drawer-section">
            <h4>基本信息</h4>
            <div class="kv-grid">
              <div v-for="f in basicFields" :key="f.key" :class="{ full: f.full }">
                <label>{{ f.label }}</label>
                <span>{{ display(detail[f.key]) }}</span>
              </div>
            </div>
          </section>

          <section class="drawer-section">
            <h4>规格上限</h4>
            <div class="kv-grid four">
              <div><label>机架高度(U)</label><span>{{ display(detail.rack_units) }}</span></div>
              <div><label>官方标配控制器</label><span>{{ display(detail.controller_count) }}</span></div>
              <div><label>最大控制器数</label><span>{{ display(detail.max_controllers) }}</span></div>
              <div><label>最大盘位数</label><span>{{ display(detail.max_drives) }}</span></div>
              <div><label>缓存上限(GB)</label><span>{{ detail.cache_gb != null ? `${detail.cache_gb} GB` : '—' }}</span></div>
              <div><label>介质协议</label><span>{{ display(detail.media_type) }}</span></div>
              <div><label>端口数上限</label><span>{{ display(detail.port_count) }}</span></div>
              <div><label>端口速率(Gbps)</label><span>{{ detail.port_speed_gb != null ? `${detail.port_speed_gb}G` : '—' }}</span></div>
              <div v-if="detail.tape_max_drives != null || detail.tape_max_slots != null || detail.lto_gen">
                <label>带库驱动器/槽位/LTO</label>
                <span>{{ [detail.tape_max_drives != null ? `${detail.tape_max_drives}驱` : null, detail.tape_max_slots != null ? `${detail.tape_max_slots}槽` : null, detail.lto_gen].filter(Boolean).join(' / ') || '—' }}</span>
              </div>
            </div>
            <p v-if="detail.controller_basis" class="ctl-basis">官方控制器规格：{{ detail.controller_basis }}</p>
            <div v-if="specLimitFields.length" class="kv-grid" style="margin-top: 0.85rem;">
              <div v-for="f in specLimitFields" :key="f.label" :class="{ full: (f.value || '').length > 24 }">
                <label>{{ f.label }}</label>
                <span>{{ display(f.value) }}</span>
              </div>
            </div>
          </section>

          <section class="drawer-section">
            <h4>生命周期与维保</h4>
            <div class="kv-grid">
              <div><label>发布日期</label><span>{{ display(detail.release_date) }}</span></div>
              <div><label>是否停产</label><span>{{ display(detail.is_discontinued) }}</span></div>
              <div><label>停产日期</label><span>{{ display(detail.eos_date) }}</span></div>
              <div><label>停保日期</label><span>{{ display(detail.eosl_date) }}</span></div>
              <div><label>支持三方维保</label><span>{{ display(detail.third_party) }}</span></div>
              <div class="full"><label>三方维保说明</label><span>{{ display(detail.third_party_note) }}</span></div>
            </div>
          </section>

          <section class="drawer-section">
            <h4>来源</h4>
            <div class="kv-grid">
              <div><label>核实状态</label><span>{{ display(detail.verify_status) }}</span></div>
              <div><label>原始行号</label><span>{{ display(detail.source_row) }}</span></div>
              <div><label>规格匹配</label><span>{{ display(detail.spec_match_method) }}</span></div>
              <div><label>来源分级</label><span>{{ display(detail.source_level) }}</span></div>
              <div class="full"><label>分类依据</label><span>{{ display(detail.classify_basis) }}</span></div>
              <div class="full"><label>规格来源</label>
                <a v-if="isUrl(detail.source_url)" :href="detail.source_url" target="_blank" rel="noopener">{{ detail.source_url }}</a>
                <span v-else>{{ display(detail.source_url) }}</span>
              </div>
              <div class="full"><label>原价说明</label><span>{{ display(detail.original_remark) }}</span></div>
            </div>
          </section>
        </template>
      </aside>
    </div>

    <!-- 规格库叠加抽屉（关闭返回当前存储设备详情，不跳转页面） -->
    <SpecDetailDrawer
      :spec-id="specOverlayOpen ? (detail?.spec_product_id ?? null) : null"
      @close="specOverlayOpen = false"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, reactive } from 'vue'
import axios from 'axios'
import DeviceFilterRail from '../components/device-library/DeviceFilterRail.vue'
import SpecDetailDrawer from '../components/server/SpecDetailDrawer.vue'
import StorageConfigPanel from '../components/storage/StorageConfigPanel.vue'
import {
  buildBreakdownRows, display, isUrl, moneyOrDash, priceSourceNote,
  type StorageOptionGroupDef, type StorageTemplateQuote,
} from '../components/storage/storageConfig'
import '../styles/device-detail-drawer.css'

const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002'

const loading = ref(false)
const detailLoading = ref(false)
const summary = ref<any>(null)
const templates = ref<any[]>([])
const allParts = ref<any[]>([])
const devices = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 50

const keyword = ref('')
const filters = reactive<Record<string, string[]>>({})
const facetOptions = reactive<Record<string, { value: string; count: number; label?: string }[]>>({})

const facetDefs = [
  { key: 'manufacturer', label: '厂商' },
  { key: 'storage_family', label: '报价族' },
  { key: 'category_3', label: '设备分类' },
  { key: 'series', label: '设备系列' },
  { key: 'template_id', label: '标准模板' },
  { key: 'verify_status', label: '核实状态' },
  { key: 'spec_status', label: '规格映射' },
  { key: 'rack_units', label: '机架高度' },
  { key: 'max_drives', label: '盘位规模' },
  { key: 'max_controllers', label: '最大控制器' },
] as const

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const activeFilterCount = computed(() => Object.values(filters).filter(v => v?.length).length)

const detail = ref<any>(null)
const specOverlayOpen = ref(false)

const basicFields = [
  { key: 'standard_id', label: '标准ID' },
  { key: 'series', label: '设备系列' },
  { key: 'category_3', label: '设备三级分类' },
  { key: 'storage_family', label: '报价族' },
  { key: 'template_id', label: '标准模板' },
  { key: 'template_name', label: '模板名称' },
  { key: 'rack_units', label: '机架高度(U)' },
  { key: 'verify_status', label: '核实状态' },
  { key: 'price_source', label: '取价来源' },
  { key: 'classify_basis', label: '分类依据', full: true },
  { key: 'controller_basis', label: '控制器规格依据', full: true },
]

const optionGroups = ref<StorageOptionGroupDef[]>([])
const tplQuote = computed<StorageTemplateQuote | null>(() => detail.value?.template_quote || null)
const tplRows = computed(() => (tplQuote.value ? buildBreakdownRows(detail.value || {}, tplQuote.value.bom_lines || []) : []))
const specLimitFields = computed(() => detail.value?.spec_limit_fields || [])

const BRAND_HUES = [212, 168, 262, 28, 340, 190, 128, 48]

function thumbStyle(mfr?: string) {
  let h = 0
  for (const ch of mfr || '') h = (h * 31 + ch.charCodeAt(0)) >>> 0
  const hue = BRAND_HUES[h % BRAND_HUES.length]
  return {
    background: `linear-gradient(140deg, hsla(${hue}, 60%, 42%, 0.32), hsla(${hue}, 50%, 22%, 0.18))`,
    borderColor: `hsla(${hue}, 60%, 55%, 0.35)`,
  }
}

function lifeClass(status?: string) {
  if (status === '在售') return 'is-ok'
  if (status === '停产仍在保') return 'is-pending'
  if (status === '已停保') return 'is-empty'
  if (status?.startsWith('待核')) return 'is-pending'
  return ''
}

function fmtMoney(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return `¥${Math.round(v).toLocaleString()}`
}

function fmtPlain(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return Math.round(v).toLocaleString('zh-CN')
}

function ratioClass(r: number | null | undefined) {
  if (r == null) return ''
  if (r >= 2 || r <= 0.5) return 'ratio-warn'
  if (r >= 0.7 && r <= 1.3) return 'ratio-ok'
  return ''
}

async function loadInit() {
  const [sRes, tRes, pRes, gRes] = await Promise.all([
    axios.get(`${API_URL}/api/storage-pricing/summary`),
    axios.get(`${API_URL}/api/storage-pricing/templates`),
    axios.get(`${API_URL}/api/storage-pricing/parts`),
    axios.get(`${API_URL}/api/storage-pricing/option-groups`),
  ])
  summary.value = sRes.data
  templates.value = tRes.data
  allParts.value = pRes.data
  optionGroups.value = gRes.data
}

function filterPayload() {
  const out: Record<string, string[]> = {}
  Object.entries(filters).forEach(([k, v]) => { if (v?.length) out[k] = v })
  return JSON.stringify(out)
}

function toggleFilterValue(key: string, val: string) {
  const cur = new Set(filters[key] || [])
  cur.has(val) ? cur.delete(val) : cur.add(val)
  filters[key] = Array.from(cur)
  loadDevices(true)
}

function clearFilters() {
  Object.keys(filters).forEach(k => { filters[k] = [] })
  keyword.value = ''
  loadDevices(true)
}

async function loadFacets() {
  const res = await axios.get(`${API_URL}/api/storage-pricing/devices/facets`, {
    params: { q: keyword.value || undefined, field_filters: filterPayload() },
  })
  const data = res.data || {}
  facetDefs.forEach(f => { facetOptions[f.key] = data?.[f.key] || [] })
}

async function loadDevices(resetPage: boolean | number = false) {
  if (resetPage === true) page.value = 1
  else if (typeof resetPage === 'number') page.value = resetPage
  loading.value = true
  try {
    const res = await axios.get(`${API_URL}/api/storage-pricing/devices`, {
      params: {
        page: page.value,
        page_size: pageSize,
        q: keyword.value || undefined,
        field_filters: filterPayload(),
      },
    })
    devices.value = res.data.items
    total.value = res.data.total
    await loadFacets()
  } finally {
    loading.value = false
  }
}

function goPage(p: number) {
  page.value = p
  loadDevices(false)
}

async function openDetail(d: any) {
  specOverlayOpen.value = false
  detail.value = { ...d }
  detailLoading.value = true
  try {
    const res = await axios.get(`${API_URL}/api/storage-pricing/devices/${d.id}`)
    detail.value = res.data
  } finally {
    detailLoading.value = false
  }
}

async function refreshDetail() {
  if (!detail.value) return
  const id = detail.value.id
  const [fresh] = await Promise.all([
    axios.get(`${API_URL}/api/storage-pricing/devices/${id}`),
    loadDevices(page.value),
  ])
  if (detail.value?.id === id) detail.value = fresh.data
}

function openSpecOverlay() {
  if (detail.value?.spec_product_id) specOverlayOpen.value = true
}

function exportExcel() {
  window.open(`${API_URL}/api/storage-pricing/export`, '_blank')
}

onMounted(async () => {
  await loadInit()
  await loadDevices(1)
})
</script>

<style scoped>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700;900&family=Space+Grotesk:wght@500;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap');
.storage-device-library {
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
  letter-spacing: 0.01em;
}

.page-hero {
  padding: 1.25rem 1.5rem 1rem;
  border-bottom: 1px solid var(--line);
  background:
    radial-gradient(ellipse at 10% 0%, rgba(47, 111, 237, 0.18), transparent 45%),
    radial-gradient(ellipse at 90% 0%, rgba(31, 157, 106, 0.1), transparent 40%),
    linear-gradient(180deg, #121925 0%, var(--bg) 100%);
}

.hero-inner {
  display: flex;
  justify-content: space-between;
  gap: 1.5rem;
  align-items: flex-end;
  max-width: 1480px;
  margin: 0 auto 1rem;
}

.eyebrow {
  margin: 0 0 0.35rem;
  color: #7ea2ff;
  font-size: 0.75rem;
  letter-spacing: 0.08em;
}

.hero-copy h1 {
  margin: 0;
  font-family: "Space Grotesk", "Noto Sans SC", sans-serif;
  font-size: 1.65rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  display: flex;
  align-items: center;
  gap: 10px;
}

.ver-badge {
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 999px;
  background: #1e3a8a;
  color: #93c5fd;
  font-weight: 500;
  font-family: "Noto Sans SC", sans-serif;
}

.subtitle {
  margin: 0.45rem 0 0;
  color: var(--muted);
  font-size: 0.9rem;
  line-height: 1.6;
  max-width: 42rem;
}

.hero-stats { display: flex; gap: 0.75rem; }

.stat-pill {
  min-width: 96px;
  padding: 0.65rem 0.85rem;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
}

.stat-pill.info { border-color: rgba(47, 111, 237, 0.45); }

.stat-num {
  font-family: "Space Grotesk", sans-serif;
  font-size: 1.25rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.stat-label { color: var(--muted); font-size: 0.75rem; }

.search-bar {
  max-width: 1480px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.35rem 0.45rem 0.35rem 0.85rem;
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

.search-bar :deep(.el-button) {
  height: 38px;
  padding: 0 1.15rem;
  border-radius: 9px;
  font-weight: 700;
}

.search-bar :deep(.el-button:not(.el-button--primary)) {
  background: var(--panel-2);
  border-color: var(--line);
  color: var(--text);
}

.workspace {
  flex: 1;
  display: grid;
  grid-template-columns: 272px 1fr;
  max-width: 1480px;
  width: 100%;
  margin: 0 auto;
  min-height: 0;
}

.results-pane { padding: 1rem 1.15rem 2rem; overflow: auto; min-width: 0; }

.results-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.85rem;
}

.count-line strong { color: #fff; font-variant-numeric: tabular-nums; }

.state-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  min-height: 240px;
  color: var(--muted);
}

.empty-ico { font-size: 2rem; opacity: 0.7; }

.spinner {
  width: 28px;
  height: 28px;
  border: 2px solid var(--line);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

.ghost-btn {
  border: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  border-radius: 8px;
  padding: 0.35rem 0.65rem;
  cursor: pointer;
  font-size: 0.8rem;
}

.ghost-btn:disabled { opacity: 0.45; cursor: not-allowed; }

.table-container {
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #111827;
}

.dev-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.dev-table th { position: sticky; top: 0; background: #1e293b; color: #94a3b8; padding: 10px 12px; text-align: left; font-weight: 600; border-bottom: 1px solid #334155; }
.dev-table td { padding: 9px 12px; border-bottom: 1px solid #1e293b; }
.dev-table tr.clickable:hover { background: #1e293b; cursor: pointer; }
.model-name { font-weight: 600; color: #f8fafc; }
.series-sub { font-size: 11px; color: #64748b; }
.fam-tag { padding: 2px 8px; border-radius: 6px; background: #1e3a8a; color: #93c5fd; font-size: 11px; }
.tpl-tag { padding: 2px 6px; border-radius: 5px; background: #334155; color: #e2e8f0; font-size: 11px; font-family: monospace; }
.num { text-align: right !important; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.muted { color: #94a3b8; }
.price-main-cell { color: #38bdf8; font-weight: 700; }
.ratio-ok { color: #34d399; }
.ratio-warn { color: #f87171; }
.pager { display: flex; justify-content: flex-end; align-items: center; gap: 12px; font-size: 12px; color: var(--muted); margin-top: 0.85rem; }
.actions { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.ctl-basis { margin: 0.65rem 0 0; font-size: 0.75rem; color: var(--muted); line-height: 1.55; }
.price-side .span-2 { grid-column: 1 / -1; }
.tpl-meta { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; margin-bottom: 0.75rem; }
.tpl-id {
  font-family: "Space Grotesk", monospace; font-size: 0.8rem; padding: 2px 8px; border-radius: 6px;
  background: rgba(47, 111, 237, 0.16); border: 1px solid rgba(47, 111, 237, 0.4); color: #cfe0ff;
}
.tpl-name { font-size: 0.88rem; color: #dbe6f7; }
.tpl-prices { margin-bottom: 0.6rem; }
.tpl-cfg { margin-bottom: 0.6rem; line-height: 1.55; }

@media (max-width: 1100px) {
  .hero-inner { flex-direction: column; align-items: flex-start; }
}

@media (max-width: 960px) {
  .workspace { grid-template-columns: 1fr; }
}
</style>

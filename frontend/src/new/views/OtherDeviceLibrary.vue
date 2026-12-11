<template>
  <div class="device-lib-page">
    <DeviceFilterRail
      :facet-defs="facetDefs"
      :facet-options="facetOptions"
      :filters="filters"
      :active-filter-count="activeFilterCount"
      :default-open="['other_family', 'manufacturer', 'spec_status']"
      @toggle="toggleFilter"
      @clear="clearFilters"
    />

    <section class="main-pane">
      <header class="pane-head">
        <div>
          <h1>其它设备库 <span class="ver-badge">v1.0 Spec-First</span></h1>
          <p class="sub">KVM 切换器 · LCD 控制台(KMM) · NTP 时钟 · 串口管理器 · 网络 USB 服务器 · SDN 控制器（共 {{ summary?.priced_devices ?? 0 }} 台）</p>
        </div>
        <div class="kpi-strip" v-if="summary">
          <div class="kpi"><span class="k-val">{{ summary.priced_devices }}</span><span class="k-lbl">有效计价设备</span></div>
          <div class="kpi"><span class="k-val">{{ summary.template_count }}</span><span class="k-lbl">标准模板</span></div>
          <div class="kpi"><span class="k-val">{{ summary.median_ratio }}×</span><span class="k-lbl">标配/原价中位</span></div>
          <div class="kpi"><span class="k-val">{{ summary.within_05_20 }}/{{ summary.priced_devices }}</span><span class="k-lbl">0.5~2.0× 区间</span></div>
        </div>
      </header>

      <div class="toolbar">
        <input v-model="keyword" class="search-input" placeholder="搜索厂商、系列、型号、标准ID…" @keydown.enter="loadDevices(1)" />
        <el-button type="primary" :loading="loading" @click="loadDevices(1)">查询</el-button>
        <el-button type="success" @click="exportExcel">导出核对表</el-button>
      </div>

      <div class="table-wrap">
        <table class="dev-table">
          <thead>
            <tr>
              <th style="width:96px">标准ID</th>
              <th style="width:155px">厂商</th>
              <th>设备型号 / 系列</th>
              <th style="width:115px">报价族</th>
              <th style="width:170px">标准模板</th>
              <th style="width:92px">核实状态</th>
              <th class="num" style="width:100px">原整机价</th>
              <th class="num" style="width:110px">标准配置价</th>
              <th class="num" style="width:110px">满配参考价</th>
              <th class="num" style="width:66px">比值</th>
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
              <td><span class="fam-tag">{{ d.other_family }}</span></td>
              <td><span class="tpl-tag">{{ d.template_id }}</span> {{ d.template_name }}</td>
              <td><span class="verify-tag" :class="verifyClass(d.verify_status)">{{ d.verify_status }}</span></td>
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

      <div class="pager">
        <el-button size="small" :disabled="page <= 1" @click="loadDevices(page - 1)">上一页</el-button>
        <span>第 {{ page }} / {{ totalPages }} 页（共 {{ total }} 台）</span>
        <el-button size="small" :disabled="page >= totalPages" @click="loadDevices(page + 1)">下一页</el-button>
      </div>
    </section>

    <!-- 详情抽屉（严格遵守 6 大必备板块规范：价格构成 / 型号配置 / 报价试算 / 规格上限 / 生命周期 / 来源） -->
    <div v-if="detail" class="detail-mask" @click.self="closeDetail">
      <aside class="detail-drawer">
        <header class="drawer-head">
          <div class="drawer-hero">
            <div class="hero-text">
              <div class="drawer-badges">
                <span class="cat-badge">{{ detail.other_family }}</span>
                <span class="cat-badge subtle">{{ detail.template_id }} · {{ detail.template_name }}</span>
                <span class="status-badge" :class="verifyClass(detail.verify_status)">{{ detail.verify_status }}</span>
              </div>
              <h2>{{ detail.model }}</h2>
              <p>{{ detail.manufacturer }}<template v-if="detail.series"> · {{ detail.series }}</template> · {{ detail.standard_id }}</p>
              <div class="actions">
                <el-button type="primary" size="small" :disabled="!detail.spec_product_id" @click="specOverlayOpen = true">
                  查看规格库
                </el-button>
                <span v-if="detail.spec" class="map-note">按{{ detail.spec_match_method }}映射 · {{ detail.spec.field_count }} 个规格字段</span>
                <span v-else class="map-note warn">规格库暂无该型号</span>
              </div>
            </div>
          </div>
          <button type="button" class="icon-close" @click="closeDetail">
            <span class="material-symbols-outlined">close</span>
          </button>
        </header>

        <div v-if="detailLoading" class="state-box compact"><div class="spinner"></div></div>

        <template v-else>
          <section class="drawer-section">
            <h4>官方产品定义</h4>
            <p class="definition">{{ detail.official_definition || '—' }}</p>
          </section>

          <!-- 1. 价格构成 -->
          <section class="drawer-section">
            <h4>价格构成</h4>
            <div class="price-summary">
              <div class="price-main">
                <label>标准配置参考价（百元取整）</label>
                <strong v-if="detail.standard_price != null">¥{{ fmtPlain(detail.standard_price) }}</strong>
                <strong v-else class="muted">需人工定价</strong>
                <span class="basis-tag">标准配置</span>
                <span class="conf-note">{{ detail.standard_config || '按标准配置模板推算' }}</span>
              </div>
              <div class="price-side">
                <div><label>标配精确值</label><span>{{ fmtMoney(detail.standard_exact) }}</span></div>
                <div><label>满配参考价</label><span>{{ fmtMoney(detail.full_price) }}</span></div>
                <div><label>核心底座 (×{{ detail.brand_coef }})</label><span>{{ fmtMoney(detail.base_price) }}</span></div>
                <div><label>通用部件 (×1.0)</label><span>{{ fmtMoney(detail.generic_price) }}</span></div>
                <div><label>原整机价</label><span>{{ fmtMoney(detail.original_price) }}</span></div>
                <div>
                  <label>标配/原价</label>
                  <span :class="{ 'deviation-hit': ['偏高', '偏低'].includes(detail.price_deviation) }">
                    {{ detail.price_ratio != null ? (detail.price_ratio * 100).toFixed(1) + '%' : '—' }}
                  </span>
                </div>
              </div>
            </div>
            <div v-if="detail.bom_lines?.length" class="breakdown">
              <div v-for="ln in detail.bom_lines" :key="ln.pn" class="bd-row">
                <span class="bd-label">{{ ln.part_class }}</span>
                <span class="bd-note">{{ ln.description }}（{{ ln.qty }} × {{ fmtPlain(ln.unit_price) }}{{ ln.apply_brand_coef && ln.brand_coef !== 1 ? ` × ${ln.brand_coef}` : '' }}）</span>
                <span class="bd-val">{{ fmtMoney(ln.subtotal) }}</span>
              </div>
              <div class="bd-row total">
                <span class="bd-label">部件合计</span>
                <span class="bd-note">模板 {{ detail.template_id }} · 底座×{{ detail.brand_coef }}，通用×1.0</span>
                <span class="bd-val">{{ fmtMoney(detail.standard_exact) }}</span>
              </div>
            </div>
          </section>

          <!-- 2. 型号配置（半配/满配对照 + 个性配置） -->
          <section class="drawer-section">
            <h4>型号配置</h4>
            <OtherConfigPanel
              :device-id="detail.id"
              :api-base="API_URL"
              :template-id="detail.template_id"
              :brand-coef="detail.brand_coef"
              :lines="detail.bom_lines || []"
              :adjustments="detail.adjustments || []"
              :parts="allParts"
              @changed="refreshDetail"
            />
          </section>

          <!-- 3. 报价试算（实际配置） -->
          <section class="drawer-section">
            <h4>报价试算（实际配置）</h4>
            <OtherQuoteTrial
              :device-id="detail.id"
              :api-base="API_URL"
              :base-price="detail.standard_price"
              :lines="detail.bom_lines || []"
              :parts="allParts"
            />
          </section>

          <!-- 4. 规格上限（决定价格的关键硬件边界，交叉核验型号配置） -->
          <section class="drawer-section">
            <h4>规格上限</h4>
            <div class="kv-grid four">
              <div><label>机架高度(U)</label><span>{{ display(detail.rack_units) }}</span></div>
              <div><label>端口数上限</label><span>{{ display(detail.port_count) }}</span></div>
              <div><label>远程并发用户数</label><span>{{ display(detail.remote_users) }}</span></div>
              <div><label>电源冗余</label><span>{{ display(detail.power_redundancy) }}</span></div>
            </div>
            <div class="kv-grid" style="margin-top: 0.75rem;">
              <div><label>核实子类</label><span>{{ display(detail.verified_subclass) }}</span></div>
              <div><label>形态规格</label><span>{{ display(detail.form_factor) }}</span></div>
              <div class="full"><label>端口/硬件配置原文</label><span>{{ display(detail.port_spec) }}</span></div>
              <div class="full"><label>并发用户/守时等级</label><span>{{ display(detail.concurrent_users_spec || detail.oscillator_grade) }}</span></div>
              <div class="full"><label>支持协议/网络接口</label><span>{{ display(detail.protocol_spec) }}</span></div>
            </div>
          </section>

          <!-- 5. 生命周期（允许暂空以 — 占位） -->
          <section class="drawer-section">
            <h4>生命周期</h4>
            <div class="kv-grid">
              <div><label>发布年份/日期</label><span>{{ display(detail.release_date) }}</span></div>
              <div><label>停售日期 (EOS)</label><span>{{ display(detail.eos_date) }}</span></div>
              <div><label>停服日期 (EOSL)</label><span>{{ display(detail.eosl_date) }}</span></div>
              <div class="full"><label>生命周期原文说明</label><span>{{ display(detail.lifecycle_note) }}</span></div>
            </div>
          </section>

          <!-- 6. 来源 -->
          <section class="drawer-section">
            <h4>来源</h4>
            <div class="kv-grid">
              <div><label>核实状态</label><span>{{ display(detail.verify_status) }}</span></div>
              <div><label>来源分级</label><span>{{ detail.source_grade ? `${detail.source_grade} 级` : '—' }}</span></div>
              <div><label>规格库映射</label><span>{{ display(detail.spec_match_method) }}</span></div>
              <div><label>证据存档文件</label><span>{{ display(detail.evidence_file) }}</span></div>
              <div class="full"><label>分类与定价依据</label><span>{{ display(detail.classify_basis) }}</span></div>
              <div class="full">
                <label>官方出处地址</label>
                <a v-if="isUrl(detail.source_url)" :href="detail.source_url" target="_blank" rel="noopener">{{ detail.source_url }}</a>
                <span v-else>{{ display(detail.source_url) }}</span>
              </div>
            </div>
          </section>
        </template>
      </aside>
    </div>

    <SpecDetailDrawer
      :spec-id="specOverlayOpen ? (detail?.spec_product_id ?? null) : null"
      @close="specOverlayOpen = false"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import axios from 'axios'
import DeviceFilterRail from '../components/device-library/DeviceFilterRail.vue'
import SpecDetailDrawer from '../components/server/SpecDetailDrawer.vue'
import OtherConfigPanel from '../components/other/OtherConfigPanel.vue'
import OtherQuoteTrial from '../components/other/OtherQuoteTrial.vue'
import '../styles/device-detail-drawer.css'

const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002'

const loading = ref(false)
const detailLoading = ref(false)
const summary = ref<any>(null)
const templates = ref<any[]>([])
const allParts = ref<any[]>([])
const allDevicesCache = ref<any[]>([])
const devices = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 50
const keyword = ref('')
const detail = ref<any>(null)
const specOverlayOpen = ref(false)

const filters = reactive<Record<string, string[]>>({ other_family: [], manufacturer: [], template_id: [], verify_status: [], spec_status: [] })
const facetDefs = [
  { key: 'other_family', label: '报价族' },
  { key: 'manufacturer', label: '厂商' },
  { key: 'template_id', label: '标准模板' },
  { key: 'verify_status', label: '核实状态' },
  { key: 'spec_status', label: '规格映射' },
] as const

const facetOptions = computed(() => {
  const mk = (fn: (d: any) => string, labelFn?: (v: string) => string) => {
    const map = new Map<string, number>()
    for (const d of allDevicesCache.value) {
      const k = fn(d)
      if (k) map.set(k, (map.get(k) || 0) + 1)
    }
    return [...map.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([value, count]) => ({ value, count, label: labelFn ? labelFn(value) : value }))
  }
  const tplName = new Map(templates.value.map(t => [t.template_id, `${t.template_id} · ${t.name}`]))
  return {
    other_family: mk(d => d.other_family),
    manufacturer: mk(d => d.manufacturer),
    template_id: mk(d => d.template_id, v => tplName.get(v) || v),
    verify_status: mk(d => d.verify_status),
    spec_status: (() => {
      const mapped = allDevicesCache.value.filter(d => d.spec_product_id != null).length
      const unmapped = allDevicesCache.value.length - mapped
      const items = []
      if (mapped) items.push({ value: '已映射', count: mapped, label: '已映射' })
      if (unmapped) items.push({ value: '未映射', count: unmapped, label: '未映射' })
      return items
    })(),
  }
})

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const activeFilterCount = computed(() => Object.values(filters).reduce((s, arr) => s + arr.length, 0))

function display(v: any) {
  if (v === null || v === undefined || v === '') return '—'
  return String(v)
}
function isUrl(v: any) {
  return typeof v === 'string' && /^https?:\/\//i.test(v)
}
function fmtPlain(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return Math.round(v).toLocaleString()
}
function fmtMoney(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return `¥${Math.round(v).toLocaleString()}`
}
function ratioClass(r: number | null | undefined) {
  if (r == null) return ''
  if (r >= 2 || r <= 0.5) return 'ratio-warn'
  if (r >= 0.7 && r <= 1.3) return 'ratio-ok'
  return ''
}
function verifyClass(s?: string) {
  if (s === '官网已核实') return 'is-ok'
  if (s === '官网部分核实') return 'is-part'
  return ''
}

function toggleFilter(key: string, val: string) {
  const arr = filters[key] || []
  const idx = arr.indexOf(val)
  if (idx >= 0) arr.splice(idx, 1)
  else arr.push(val)
  filters[key] = [...arr]
  applyLocalFilter(1)
}
function clearFilters() {
  Object.keys(filters).forEach(k => { filters[k] = [] })
  keyword.value = ''
  applyLocalFilter(1)
}

function applyLocalFilter(targetPage = 1) {
  page.value = targetPage
  const kw = keyword.value.trim().toLowerCase()
  const filtered = allDevicesCache.value.filter(d => {
    if (filters.other_family.length && !filters.other_family.includes(d.other_family)) return false
    if (filters.manufacturer.length && !filters.manufacturer.includes(d.manufacturer)) return false
    if (filters.template_id.length && !filters.template_id.includes(d.template_id)) return false
    if (filters.verify_status.length && !filters.verify_status.includes(d.verify_status)) return false
    if (filters.spec_status.length) {
      const mapped = d.spec_product_id != null
      const keep = (filters.spec_status.includes('已映射') && mapped) || (filters.spec_status.includes('未映射') && !mapped)
      if (!keep) return false
    }
    if (kw) {
      const hay = `${d.standard_id} ${d.manufacturer} ${d.series || ''} ${d.model} ${d.other_family}`.toLowerCase()
      if (!hay.includes(kw)) return false
    }
    return true
  })
  total.value = filtered.length
  const start = (page.value - 1) * pageSize
  devices.value = filtered.slice(start, start + pageSize)
}

async function loadInit() {
  loading.value = true
  try {
    const [sRes, tRes, pRes, dRes] = await Promise.all([
      axios.get(`${API_URL}/api/other-pricing/summary`),
      axios.get(`${API_URL}/api/other-pricing/templates`),
      axios.get(`${API_URL}/api/other-pricing/parts`),
      axios.get(`${API_URL}/api/other-pricing/devices`, { params: { page: 1, page_size: 200 } }),
    ])
    summary.value = sRes.data
    templates.value = tRes.data
    allParts.value = pRes.data
    allDevicesCache.value = dRes.data.items || []
    applyLocalFilter(1)
  } finally {
    loading.value = false
  }
}

async function loadDevices(targetPage = 1) {
  applyLocalFilter(targetPage)
}

async function openDetail(d: any) {
  specOverlayOpen.value = false
  detailLoading.value = true
  detail.value = d
  try {
    const res = await axios.get(`${API_URL}/api/other-pricing/devices/${d.id}`)
    detail.value = res.data
  } finally {
    detailLoading.value = false
  }
}

async function refreshDetail() {
  if (!detail.value) return
  const [dRes, listRes] = await Promise.all([
    axios.get(`${API_URL}/api/other-pricing/devices/${detail.value.id}`),
    axios.get(`${API_URL}/api/other-pricing/devices`, { params: { page: 1, page_size: 200 } }),
  ])
  detail.value = dRes.data
  allDevicesCache.value = listRes.data.items || []
  applyLocalFilter(page.value)
}

function closeDetail() {
  specOverlayOpen.value = false
  detail.value = null
}

function exportExcel() {
  window.open(`${API_URL}/api/other-pricing/export`, '_blank')
}

onMounted(loadInit)
</script>

<style scoped>
.device-lib-page {
  --bg: #0f141d;
  --panel: #161d2a;
  --panel-2: #1b2433;
  --line: #2a3548;
  --text: #e8eef8;
  --muted: #8fa0b8;
  --accent: #2f6fed;
  display: grid;
  grid-template-columns: 248px minmax(0, 1fr);
  flex: 1;
  min-height: 100%;
  height: 100%;
  background: var(--bg);
  color: var(--text);
  overflow: hidden;
}
.main-pane { display: flex; flex-direction: column; gap: 12px; padding: 18px 22px; overflow: hidden; min-width: 0; }
.pane-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 14px; flex-wrap: wrap; }
.pane-head h1 { margin: 0; font-size: 20px; display: flex; align-items: center; gap: 8px; }
.ver-badge { font-size: 11px; padding: 2px 9px; border-radius: 999px; background: #1e3a8a; color: #93c5fd; font-weight: 500; }
.sub { margin: 4px 0 0; font-size: 12px; color: #8fa0b8; }
.kpi-strip { display: flex; gap: 10px; flex-wrap: wrap; }
.kpi { padding: 7px 12px; border-radius: 10px; background: #161d2a; border: 1px solid #2a3548; display: flex; flex-direction: column; align-items: flex-end; }
.k-val { font-size: 15px; font-weight: 700; color: #38bdf8; }
.k-lbl { font-size: 11px; color: #8fa0b8; }
.toolbar { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.search-input { width: 280px; height: 34px; padding: 0 12px; border-radius: 8px; border: 1px solid #2a3548; background: #161d2a; color: #f1f5f9; font-size: 13px; }
.table-wrap { flex: 1; min-height: 0; overflow: auto; border: 1px solid #2a3548; border-radius: 10px; background: #121925; }
.dev-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.dev-table th { position: sticky; top: 0; z-index: 1; background: #161d2a; color: #8fa0b8; padding: 9px 10px; text-align: left; font-weight: 600; border-bottom: 1px solid #2a3548; white-space: nowrap; }
.dev-table td { padding: 8px 10px; border-bottom: 1px solid #1e293b; }
.dev-table tr.clickable:hover { background: #1b2433; cursor: pointer; }
.model-name { font-weight: 600; color: #f8fafc; }
.series-sub { font-size: 11px; color: #64748b; }
.fam-tag { padding: 2px 8px; border-radius: 6px; background: #1e3a8a; color: #93c5fd; font-size: 11px; white-space: nowrap; }
.tpl-tag { padding: 2px 6px; border-radius: 5px; background: #263248; color: #e2e8f0; font-size: 11px; font-family: monospace; }
.verify-tag { padding: 2px 7px; border-radius: 999px; font-size: 11px; background: #1e293b; color: #94a3b8; }
.verify-tag.is-ok { background: rgba(16, 185, 129, 0.16); color: #6ee7b7; }
.verify-tag.is-part { background: rgba(245, 158, 11, 0.16); color: #fcd34d; }
.num { text-align: right !important; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.muted { color: #8fa0b8; }
.price-main-cell { color: #38bdf8; font-weight: 700; }
.ratio-ok { color: #34d399; }
.ratio-warn { color: #f87171; }
.pager { display: flex; justify-content: flex-end; align-items: center; gap: 12px; font-size: 12px; color: #8fa0b8; }
.actions { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
@media (max-width: 960px) {
  .device-lib-page {
    grid-template-columns: 1fr;
    height: auto;
    overflow: visible;
  }
  .main-pane { overflow: visible; }
  .table-wrap { max-height: 70vh; }
}
</style>

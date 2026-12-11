<template>
  <div class="software-device-library">
    <DeviceFilterRail
      :facet-defs="facetDefs"
      :facet-options="facetOptions"
      :filters="filters"
      :active-filter-count="activeFilterCount"
      :default-open="['software_nature', 'software_family', 'manufacturer', 'spec_status']"
      @toggle="toggleFilterValue"
      @clear="clearFilters"
    />

    <section class="main-pane">
      <header class="pane-head">
        <div>
          <h1>软件产品库 <span class="ver-badge">v1.1 七级逻辑自洽</span></h1>
          <p class="sub">
            商业操作系统 · 开源软件支持基准 · 虚拟化与超融合 · 商业中间件 · 商业数据库 · 备份与存储软件 · 网络管控SDN与运维软件（全量 {{ (overview?.total_devices ?? total).toLocaleString('zh-CN') }} 条）
          </p>
        </div>
        <div v-if="overview" class="kpi-strip">
          <div class="kpi"><span class="k-val">{{ overview.total_devices.toLocaleString('zh-CN') }}</span><span class="k-lbl">在库软件台账</span></div>
          <div class="kpi"><span class="k-val">{{ overview.priced_devices.toLocaleString('zh-CN') }}</span><span class="k-lbl">独立计价软件</span></div>
          <div class="kpi"><span class="k-val">{{ overview.verified_devices.toLocaleString('zh-CN') }}</span><span class="k-lbl">实证核实版本</span></div>
          <div class="kpi"><span class="k-val">{{ overview.total_templates }}</span><span class="k-lbl">标准模板</span></div>
          <div class="kpi"><span class="k-val">{{ overview.total_parts }}</span><span class="k-lbl">授权组件 PN</span></div>
        </div>
      </header>

      <div class="toolbar">
        <input
          v-model="keyword"
          class="search-input"
          placeholder="搜索标准ID / 厂商 / 软件型号 / 纠偏标准名 / 模板…"
          @keydown.enter="onSearch"
        />
        <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        <el-button type="success" @click="exportExcel">导出核对表</el-button>
        <span v-if="activeFilterCount" class="filter-summary">已选 {{ activeFilterCount }} 组筛选</span>
      </div>

      <div class="table-wrap" v-loading="loading">
        <table class="dev-table">
          <thead>
            <tr>
              <th style="width:98px">标准ID</th>
              <th style="width:150px">厂商</th>
              <th>软件型号 / 标准名称纠偏</th>
              <th style="width:142px">软件属性</th>
              <th style="width:145px">报价族</th>
              <th style="width:165px">标准模板</th>
              <th style="width:110px">生命周期</th>
              <th class="num" style="width:105px">原表价格</th>
              <th class="num" style="width:120px">标准参考价</th>
              <th class="num" style="width:120px">规模参考价</th>
              <th class="num" style="width:66px">比值</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in items" :key="row.id" class="clickable" @click="openDetail(row)">
              <td class="mono muted">{{ row.standard_id }}</td>
              <td>{{ row.manufacturer }}</td>
              <td>
                <div class="model-name">{{ row.model }}</div>
                <div class="series-sub">
                  {{ row.canonical_name && row.canonical_name !== row.model ? row.canonical_name : (row.series || row.category_3 || '—') }}
                </div>
              </td>
              <td>
                <span class="nature-tag" :class="natureClass(row.software_nature)">
                  {{ row.software_nature || '—' }}
                </span>
              </td>
              <td><span class="fam-tag">{{ row.software_family || '—' }}</span></td>
              <td>
                <template v-if="row.template_id">
                  <span class="tpl-tag">{{ row.template_id }}</span>
                  <div class="series-sub">{{ row.template_name }}</div>
                </template>
                <span v-else class="muted">—</span>
              </td>
              <td>
                <span class="verify-tag" :class="lifecycleClass(row.lifecycle_status)">
                  {{ row.lifecycle_status || '—' }}
                </span>
              </td>
              <td class="num mono muted">{{ money(row.original_price) }}</td>
              <td class="num mono price-main-cell">
                <template v-if="row.standard_price != null">{{ money(row.standard_price) }}</template>
                <span v-else class="non-price-pill">{{ shortNonPricing(row.software_nature) }}</span>
              </td>
              <td class="num mono">{{ money(row.full_price) }}</td>
              <td class="num mono" :class="ratioClass(row.price_ratio)">
                {{ row.price_ratio != null ? `${row.price_ratio.toFixed(2)}×` : '—' }}
              </td>
            </tr>
            <tr v-if="!loading && !items.length">
              <td colspan="11" class="empty">暂无匹配的软件产品记录</td>
            </tr>
          </tbody>
        </table>
      </div>

      <footer class="pager">
        <span class="muted">第 {{ page }} / {{ totalPages }} 页（共 {{ total.toLocaleString('zh-CN') }} 条）</span>
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[30, 50, 100]"
          layout="sizes, prev, pager, next"
          @current-change="loadList"
          @size-change="() => { page = 1; loadList() }"
        />
      </footer>
    </section>

    <!-- 详情抽屉（严格遵守 6 大必备板块规范：价格构成 / 型号配置 / 报价试算 / 规格上限 / 生命周期 / 来源） -->
    <div v-if="detail" class="detail-mask" @click.self="closeDetail">
      <aside class="detail-drawer">
        <header class="drawer-head">
          <div class="drawer-hero">
            <div class="hero-text">
              <div class="drawer-badges">
                <span v-if="detail.software_nature" class="cat-badge">{{ detail.software_nature }}</span>
                <span v-if="detail.software_family" class="cat-badge subtle">{{ detail.software_family }}</span>
                <span v-if="detail.template_id" class="cat-badge subtle">
                  {{ detail.template_id }}<template v-if="detail.template_name"> · {{ detail.template_name }}</template>
                </span>
                <span v-if="detail.verify_status" class="status-badge" :class="verifyBadgeClass(detail.verify_status)">
                  {{ detail.verify_status }}
                </span>
              </div>
              <h2>{{ detail.model }}</h2>
              <p>
                {{ detail.manufacturer }}
                <template v-if="detail.series"> · {{ detail.series }}</template>
                <template v-if="detail.canonical_name && detail.canonical_name !== detail.model"> · 标准名：{{ detail.canonical_name }}</template>
                · {{ detail.standard_id }}
              </p>
              <div class="actions">
                <el-button
                  type="primary"
                  size="small"
                  :disabled="!detail.spec_product_id"
                  @click="specDrawerId = detail.spec_product_id"
                >
                  查看规格库
                </el-button>
                <span v-if="detail.spec" class="map-note">已映射规格库 · {{ detail.spec.field_count }} 个核实字段</span>
                <span v-else class="map-note warn">专家补全版本（规格库仅收录A/B/C实证项）</span>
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
            <h4>官方产品与授权定义</h4>
            <p class="definition">{{ detail.spec_summary || '—' }}</p>
          </section>

          <!-- 1. 价格构成 -->
          <section class="drawer-section">
            <h4>价格构成</h4>
            <div class="price-summary">
              <div class="price-main">
                <label>
                  {{ detail.software_nature === '开源软件·支持基准' ? '商业支持订阅等效基准（百元取整）' : '标准配置参考价（百元取整）' }}
                </label>
                <strong v-if="detail.standard_price != null">¥{{ fmt(detail.standard_price) }}</strong>
                <strong v-else class="muted">{{ detail.non_pricing_label || '不独立计软件原值' }}</strong>
                <span class="basis-tag">{{ detail.software_nature || '标准口径' }}</span>
                <span class="conf-note">{{ detail.std_scope_desc || detail.classify_basis || '—' }}</span>
              </div>
              <div class="price-side">
                <div><label>标配精确值</label><span>{{ money(detail.standard_exact) }}</span></div>
                <div><label>企业规模参考价</label><span>{{ money(detail.full_price) }}</span></div>
                <div><label>平台底座 (×{{ detail.brand_coef ?? '—' }})</label><span>{{ money(detail.base_price) }}</span></div>
                <div><label>授权/支持包 (×1.0)</label><span>{{ money(detail.generic_price) }}</span></div>
                <div><label>原表登记价</label><span>{{ money(detail.original_price) }}</span></div>
                <div>
                  <label>标配/原价</label>
                  <span :class="{ 'deviation-hit': detail.price_ratio != null && (detail.price_ratio >= 2 || detail.price_ratio <= 0.5) }">
                    {{ detail.price_ratio != null ? (detail.price_ratio * 100).toFixed(1) + '%' : '—' }}
                  </span>
                </div>
              </div>
            </div>
            <div v-if="detail.bom_lines?.length" class="breakdown">
              <div v-for="l in detail.bom_lines" :key="l.pn" class="bd-row">
                <span class="bd-label">{{ l.part_class || l.pn }}</span>
                <span class="bd-note">
                  {{ l.description }}（{{ l.qty }} × {{ fmt(l.unit_price) }}{{ l.apply_brand_coef && l.brand_coef !== 1 ? ` × ${l.brand_coef}` : '' }}）
                </span>
                <span class="bd-val">{{ money(l.subtotal) }}</span>
              </div>
              <div class="bd-row total">
                <span class="bd-label">标准起配合计</span>
                <span class="bd-note">
                  模板 {{ detail.template_id }}
                  <template v-if="detail.est_annual_maint != null"> · 模拟8%维保年费约 ¥{{ fmt(detail.est_annual_maint) }}</template>
                </span>
                <span class="bd-val">{{ money(detail.standard_exact) }}</span>
              </div>
            </div>
          </section>

          <!-- 2. 型号配置 -->
          <section class="drawer-section">
            <h4>型号配置</h4>
            <SoftwareConfigPanel
              :device-id="detail.id"
              :api-base="API_URL"
              :template-id="detail.template_id"
              :in-standalone-pricing="detail.in_standalone_pricing"
              :lines="detail.bom_lines || []"
              :adjustments="detail.adjustments || []"
              :parts="allParts"
              @changed="refreshDetail"
            />
          </section>

          <!-- 3. 报价试算（实际配置） -->
          <section class="drawer-section">
            <h4>报价试算（实际配置）</h4>
            <SoftwareQuoteTrial
              :device-id="detail.id"
              :api-base="API_URL"
              :in-standalone-pricing="detail.in_standalone_pricing"
              :default-part-pn="scalablePartPn"
              :parts="allParts"
              :model-standard-price="detail.standard_price"
            />
          </section>

          <!-- 4. 规格上限 -->
          <section class="drawer-section">
            <h4>规格上限</h4>
            <div class="kv-grid four">
              <div><label>软件属性标注</label><span>{{ display(detail.software_nature) }}</span></div>
              <div><label>计价度量单位</label><span>{{ display(detail.metric_unit) }}</span></div>
              <div><label>三方维保可服务性</label><span>{{ display(detail.serviceability) }}</span></div>
              <div><label>原二/三级分类</label><span>{{ display(detail.category_2) }} / {{ display(detail.category_3) }}</span></div>
            </div>
            <div class="kv-grid" style="margin-top: 0.75rem;">
              <div><label>授权计价模式</label><span>{{ display(detail.license_mode) }}</span></div>
              <div><label>标准产品名纠偏</label><span>{{ display(detail.canonical_name) }}</span></div>
              <div class="full"><label>标准起配口径（半配/标配）</label><span>{{ display(detail.std_scope_desc) }}</span></div>
              <div class="full"><label>企业规模参考口径（集群/高可用满配对照）</label><span>{{ display(detail.full_scope_desc) }}</span></div>
            </div>
          </section>

          <!-- 5. 生命周期 -->
          <section class="drawer-section">
            <h4>生命周期</h4>
            <div class="kv-grid four">
              <div><label>GA 发布日期</label><span>{{ display(detail.ga_date) }}</span></div>
              <div><label>主流支持截止(EOS)</label><span>{{ display(detail.eos_date) }}</span></div>
              <div><label>扩展支持/停服(EOSL)</label><span>{{ display(detail.eosl_date) }}</span></div>
              <div><label>当前生命周期状态</label><span>{{ display(detail.lifecycle_status) }}</span></div>
            </div>
            <div class="kv-grid" style="margin-top: 0.75rem;">
              <div class="full"><label>生命周期核定依据</label><span>{{ display(detail.lifecycle_basis) }}</span></div>
            </div>
          </section>

          <!-- 6. 来源 -->
          <section class="drawer-section">
            <h4>来源</h4>
            <div class="kv-grid">
              <div><label>核实状态</label><span>{{ display(detail.verify_status) }}</span></div>
              <div><label>来源分级</label><span>{{ detail.source_level ? `${detail.source_level}` : '—' }}</span></div>
              <div class="full"><label>数据治理与根因诊断</label><span>{{ display(detail.root_cause_tag) }}</span></div>
              <div class="full"><label>分类与定价依据</label><span>{{ display(detail.classify_basis) }}</span></div>
              <div class="full"><label>证据存档文件</label><span>{{ display(detail.evidence_file) }}</span></div>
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

    <SpecDetailDrawer :spec-id="specDrawerId" @close="specDrawerId = null" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import axios from 'axios'
import DeviceFilterRail, { type FacetOption } from '../components/device-library/DeviceFilterRail.vue'
import SpecDetailDrawer from '../components/server/SpecDetailDrawer.vue'
import SoftwareConfigPanel from '../components/software/SoftwareConfigPanel.vue'
import SoftwareQuoteTrial from '../components/software/SoftwareQuoteTrial.vue'
import '../styles/device-detail-drawer.css'

const API_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002').replace(/\/$/, '')

const facetDefs = [
  { key: 'software_nature', label: '软件属性标注' },
  { key: 'software_family', label: '软件报价族' },
  { key: 'category_2', label: '原二级分类' },
  { key: 'category_3', label: '原三级分类' },
  { key: 'manufacturer', label: '厂商' },
  { key: 'template_id', label: '标准配置模板' },
  { key: 'lifecycle_status', label: '生命周期状态' },
  { key: 'verify_status', label: '核实状态' },
  { key: 'spec_status', label: '规格映射' },
] as const

const keyword = ref('')
const filters = reactive<Record<string, string[]>>({
  software_nature: [],
  software_family: [],
  category_2: [],
  category_3: [],
  manufacturer: [],
  template_id: [],
  lifecycle_status: [],
  verify_status: [],
  spec_status: [],
})
const facetOptions = reactive<Record<string, FacetOption[]>>({})
const overview = ref<any>(null)
const items = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const loading = ref(false)

const detailLoading = ref(false)
const detail = ref<any>(null)
const allParts = ref<any[]>([])
const specDrawerId = ref<number | null>(null)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)))
const activeFilterCount = computed(() => Object.values(filters).reduce((sum, arr) => sum + (arr?.length || 0), 0))
const scalablePartPn = computed(() => {
  const lines = detail.value?.bom_lines || []
  const sc = lines.find((l: any) => l.is_scalable) || lines[0]
  return sc?.pn || ''
})

const fmt = (n: number | null | undefined) => n == null || Number.isNaN(n) ? '—' : Math.round(n).toLocaleString('zh-CN')
const money = (n: number | null | undefined) => n == null || Number.isNaN(n) ? '—' : `¥${Math.round(n).toLocaleString('zh-CN')}`
const display = (v: any) => (v == null || v === '') ? '—' : String(v)
const isUrl = (v: any) => typeof v === 'string' && /^https?:\/\//i.test(v)

function natureClass(s?: string) {
  if (s === '商业授权软件') return 'is-comm'
  if (s === '开源软件·支持基准') return 'is-oss'
  if (s === '随硬件附带·不独立计价') return 'is-bundled'
  if (s === '跨类硬件一体机待归并') return 'is-hw'
  return ''
}

function shortNonPricing(s?: string) {
  if (s === '跨类硬件一体机待归并') return '硬件一体机'
  return '随硬件附带'
}

function lifecycleClass(s?: string) {
  if (!s) return ''
  if (s.includes('在售') || s.includes('主流')) return 'is-ok'
  if (s.includes('扩展') || s.includes('通配')) return 'is-part'
  if (s.includes('停服') || s.includes('EOSL')) return 'is-eosl'
  return ''
}

function verifyBadgeClass(s?: string) {
  if (s === '官网已核实') return 'is-ok'
  if (s === '官网部分核实') return 'is-pending'
  return ''
}

function ratioClass(r: number | null | undefined) {
  if (r == null) return ''
  if (r >= 2 || r <= 0.5) return 'ratio-warn'
  if (r >= 0.7 && r <= 1.3) return 'ratio-ok'
  return ''
}

function filterPayload() {
  const out: Record<string, string[]> = {}
  Object.entries(filters).forEach(([k, v]) => {
    if (v?.length) out[k] = v
  })
  return JSON.stringify(out)
}

async function loadFacets() {
  const { data } = await axios.get(`${API_URL}/api/software-pricing/devices/facets`, {
    params: { keyword: keyword.value || undefined, field_filters: filterPayload() },
  })
  facetDefs.forEach(f => {
    facetOptions[f.key] = data?.[f.key] || []
  })
}

async function loadList() {
  loading.value = true
  try {
    const { data } = await axios.get(`${API_URL}/api/software-pricing/devices`, {
      params: {
        keyword: keyword.value || undefined,
        field_filters: filterPayload(),
        page: page.value,
        page_size: pageSize.value,
      },
    })
    items.value = data.items || []
    total.value = data.total || 0
  } finally {
    loading.value = false
  }
}

function onSearch() {
  page.value = 1
  loadFacets()
  loadList()
}

function toggleFilterValue(key: string, val: string) {
  const arr = filters[key] || []
  const idx = arr.indexOf(val)
  if (idx >= 0) arr.splice(idx, 1)
  else arr.push(val)
  filters[key] = [...arr]
  page.value = 1
  loadFacets()
  loadList()
}

function clearFilters() {
  Object.keys(filters).forEach(k => { filters[k] = [] })
  keyword.value = ''
  page.value = 1
  loadFacets()
  loadList()
}

async function openDetail(row: any) {
  specDrawerId.value = null
  detailLoading.value = true
  detail.value = row
  try {
    const { data } = await axios.get(`${API_URL}/api/software-pricing/devices/${row.id}`)
    detail.value = data
  } finally {
    detailLoading.value = false
  }
}

function closeDetail() {
  specDrawerId.value = null
  detail.value = null
}

async function refreshDetail() {
  if (!detail.value?.id) return
  const { data } = await axios.get(`${API_URL}/api/software-pricing/devices/${detail.value.id}`)
  detail.value = data
  loadList()
}

function exportExcel() {
  window.open(`${API_URL}/api/software-pricing/export`, '_blank')
}

onMounted(async () => {
  loadFacets()
  loadList()
  try {
    const [ovRes, partsRes] = await Promise.all([
      axios.get(`${API_URL}/api/software-pricing/overview`),
      axios.get(`${API_URL}/api/software-pricing/parts`),
    ])
    overview.value = ovRes.data
    allParts.value = partsRes.data || []
  } catch {}
})
</script>

<style scoped>
.software-device-library {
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
.sub { margin: 4px 0 0; font-size: 12px; color: var(--muted); }
.kpi-strip { display: flex; gap: 10px; flex-wrap: wrap; }
.kpi { padding: 7px 12px; border-radius: 10px; background: var(--panel); border: 1px solid var(--line); display: flex; flex-direction: column; align-items: flex-end; }
.k-val { font-size: 15px; font-weight: 700; color: #38bdf8; font-variant-numeric: tabular-nums; }
.k-lbl { font-size: 11px; color: var(--muted); }
.toolbar { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.search-input { width: 310px; height: 34px; padding: 0 12px; border-radius: 8px; border: 1px solid var(--line); background: var(--panel); color: #f1f5f9; font-size: 13px; }
.filter-summary { font-size: 12px; color: var(--muted); }
.table-wrap { flex: 1; min-height: 0; overflow: auto; border: 1px solid var(--line); border-radius: 10px; background: #121925; }
.dev-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.dev-table th { position: sticky; top: 0; z-index: 1; background: var(--panel); color: var(--muted); padding: 9px 10px; text-align: left; font-weight: 600; border-bottom: 1px solid var(--line); white-space: nowrap; }
.dev-table td { padding: 8px 10px; border-bottom: 1px solid #1e293b; }
.dev-table tr.clickable:hover { background: var(--panel-2); cursor: pointer; }
.model-name { font-weight: 600; color: #f8fafc; }
.series-sub { font-size: 11px; color: #64748b; margin-top: 2px; }
.nature-tag { display: inline-block; padding: 2px 7px; border-radius: 6px; font-size: 11px; white-space: nowrap; background: #1e293b; color: #cbd5e1; }
.nature-tag.is-comm { background: rgba(47, 111, 237, 0.2); color: #93c5fd; }
.nature-tag.is-oss { background: rgba(16, 185, 129, 0.16); color: #6ee7b7; }
.nature-tag.is-bundled { background: rgba(148, 163, 184, 0.14); color: #94a3b8; }
.nature-tag.is-hw { background: rgba(245, 158, 11, 0.18); color: #fcd34d; }
.fam-tag { display: inline-block; padding: 2px 8px; border-radius: 6px; background: #1e293b; color: #bae6fd; font-size: 11px; white-space: nowrap; }
.tpl-tag { padding: 2px 6px; border-radius: 5px; background: #263248; color: #e2e8f0; font-size: 11px; font-family: monospace; }
.verify-tag { display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 11px; background: #1e293b; color: #94a3b8; white-space: nowrap; }
.verify-tag.is-ok { background: rgba(16, 185, 129, 0.16); color: #6ee7b7; }
.verify-tag.is-part { background: rgba(245, 158, 11, 0.16); color: #fcd34d; }
.verify-tag.is-eosl { background: rgba(239, 68, 68, 0.14); color: #fca5a5; }
.non-price-pill { font-size: 11px; color: #94a3b8; font-family: "Noto Sans SC", sans-serif; font-weight: 400; }
.num { text-align: right !important; font-variant-numeric: tabular-nums; white-space: nowrap; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.muted { color: var(--muted); }
.price-main-cell { color: #38bdf8; font-weight: 700; }
.ratio-ok { color: #34d399; }
.ratio-warn { color: #f87171; }
.empty { text-align: center; padding: 2rem; color: #64748b; }
.pager { display: flex; justify-content: space-between; align-items: center; gap: 12px; font-size: 12px; color: var(--muted); flex-wrap: wrap; }
.actions { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }

@media (max-width: 960px) {
  .software-device-library {
    grid-template-columns: 1fr;
    height: auto;
    overflow: visible;
  }
  .main-pane { overflow: visible; }
  .table-wrap { max-height: 70vh; }
}
</style>

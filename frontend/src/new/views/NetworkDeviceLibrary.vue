<template>
  <div class="network-device-library">
    <DeviceFilterRail
      :facet-defs="facetDefs"
      :facet-options="facetOptions"
      :filters="filters"
      :active-filter-count="activeFilterCount"
      :default-open="['network_family', 'manufacturer', 'spec_status']"
      @toggle="toggleFilterValue"
      @clear="clearFilters"
    />

    <section class="main-pane">
      <header class="pane-head">
        <div>
          <h1>网络设备库 <span class="ver-badge">v1.0 Spec-First</span></h1>
          <p class="sub">
            以太网交换机 · 路由器 · 无线网络设备(AP/AC) · 负载均衡 · 程控与光传输及其他（共 {{ (overview?.total_devices ?? total).toLocaleString('zh-CN') }} 台）
          </p>
        </div>
        <div v-if="overview" class="kpi-strip">
          <div class="kpi"><span class="k-val">{{ overview.total_devices.toLocaleString('zh-CN') }}</span><span class="k-lbl">有效计价设备</span></div>
          <div class="kpi"><span class="k-val">{{ overview.verified_devices.toLocaleString('zh-CN') }}</span><span class="k-lbl">官网核实型号</span></div>
          <div class="kpi"><span class="k-val">{{ overview.total_templates }}</span><span class="k-lbl">标准模板</span></div>
          <div class="kpi"><span class="k-val">{{ overview.total_parts }}</span><span class="k-lbl">部件库 PN</span></div>
        </div>
      </header>

      <div class="toolbar">
        <input
          v-model="keyword"
          class="search-input"
          placeholder="搜索标准ID / 厂商 / 型号 / 分类 / 模板…"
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
              <th style="width:104px">标准ID</th>
              <th style="width:155px">厂商</th>
              <th>设备型号 / 系列</th>
              <th style="width:140px">报价族</th>
              <th style="width:170px">标准模板</th>
              <th style="width:96px">核实状态</th>
              <th class="num" style="width:105px">原整机价</th>
              <th class="num" style="width:115px">标准配置价</th>
              <th class="num" style="width:115px">满配参考价</th>
              <th class="num" style="width:68px">比值</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in items" :key="row.id" class="clickable" @click="openDetail(row)">
              <td class="mono muted">{{ row.standard_id }}</td>
              <td>{{ row.manufacturer }}</td>
              <td>
                <div class="model-name">{{ row.model }}</div>
                <div v-if="row.alias" class="series-sub">别名 {{ row.alias }}</div>
                <div class="series-sub">{{ row.series || row.verified_subclass || row.category_3 || '—' }}</div>
              </td>
              <td><span class="fam-tag">{{ row.network_family || '—' }}</span></td>
              <td>
                <template v-if="row.template_id">
                  <span class="tpl-tag">{{ row.template_id }}</span> {{ row.template_name }}
                </template>
                <span v-else class="muted">—</span>
              </td>
              <td>
                <span class="verify-tag" :class="verifyClass(row.verify_status)">
                  {{ row.verify_status || '—' }}
                </span>
              </td>
              <td class="num mono muted">{{ money(row.original_price) }}</td>
              <td class="num mono price-main-cell">{{ money(row.standard_price) }}</td>
              <td class="num mono">{{ money(row.full_price) }}</td>
              <td class="num mono" :class="ratioClass(row.price_ratio)">
                {{ row.price_ratio != null ? `${row.price_ratio.toFixed(2)}×` : '—' }}
              </td>
            </tr>
            <tr v-if="!loading && !items.length">
              <td colspan="10" class="empty">暂无匹配的网络设备</td>
            </tr>
          </tbody>
        </table>
      </div>

      <footer class="pager">
        <span class="muted">第 {{ page }} / {{ totalPages }} 页（共 {{ total.toLocaleString('zh-CN') }} 台）</span>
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
                <span v-if="detail.network_family" class="cat-badge">{{ detail.network_family }}</span>
                <span v-if="detail.template_id" class="cat-badge subtle">
                  {{ detail.template_id }}<template v-if="detail.template_name"> · {{ detail.template_name }}</template>
                </span>
                <span v-if="detail.verify_status" class="status-badge" :class="verifyBadgeClass(detail.verify_status)">
                  {{ detail.verify_status }}
                </span>
              </div>
              <h2>{{ detail.model }}</h2>
              <p>{{ detail.manufacturer }}<template v-if="detail.series"> · {{ detail.series }}</template> · {{ detail.standard_id }}<template v-if="detail.alias"> · 别名 {{ detail.alias }}</template></p>
              <div class="actions">
                <el-button
                  type="primary"
                  size="small"
                  :disabled="!detail.spec_product_id"
                  @click="specDrawerId = detail.spec_product_id"
                >
                  查看规格库
                </el-button>
                <span v-if="detail.spec" class="map-note">已映射规格库 · {{ detail.spec.field_count }} 个规格字段</span>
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
            <p class="definition">{{ detail.spec_summary || '—' }}</p>
          </section>

          <!-- 1. 价格构成 -->
          <section class="drawer-section">
            <h4>价格构成</h4>
            <div class="price-summary">
              <div class="price-main">
                <label>标准配置参考价（百元取整）</label>
                <strong v-if="detail.standard_price != null">¥{{ fmt(detail.standard_price) }}</strong>
                <strong v-else class="muted">需人工定价</strong>
                <span class="basis-tag">标准配置</span>
                <span class="conf-note">{{ detail.classify_basis || '按标准配置模板推算' }}</span>
              </div>
              <div class="price-side">
                <div><label>标配精确值</label><span>{{ money(detail.standard_exact) }}</span></div>
                <div><label>满配参考价</label><span>{{ money(detail.full_price) }}</span></div>
                <div><label>核心底座 (×{{ detail.brand_coef ?? 1 }})</label><span>{{ money(detail.base_price) }}</span></div>
                <div><label>通用部件 (×1.0)</label><span>{{ money(detail.generic_price) }}</span></div>
                <div><label>原整机价</label><span>{{ money(detail.original_price) }}</span></div>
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
                <span class="bd-note">{{ l.description }}（{{ l.qty }} × {{ fmt(l.unit_price) }}{{ l.apply_brand_coef && l.brand_coef !== 1 ? ` × ${l.brand_coef}` : '' }}）</span>
                <span class="bd-val">{{ money(l.subtotal) }}</span>
              </div>
              <div class="bd-row total">
                <span class="bd-label">部件合计</span>
                <span class="bd-note">模板 {{ detail.template_id }} · 底座×{{ detail.brand_coef }}，通用×1.0</span>
                <span class="bd-val">{{ money(detail.standard_exact) }}</span>
              </div>
            </div>
          </section>

          <!-- 2. 型号配置 -->
          <section class="drawer-section">
            <h4>型号配置</h4>
            <NetworkConfigPanel
              :device-id="detail.id"
              :api-base="API_URL"
              :template-id="detail.template_id"
              :lines="detail.bom_lines || []"
              :adjustments="detail.adjustments || []"
              :parts="allParts"
              @changed="refreshDetail"
            />
          </section>

          <!-- 3. 报价试算（实际配置） -->
          <section class="drawer-section">
            <h4>报价试算（实际配置）</h4>
            <NetworkQuoteTrial
              :device-id="detail.id"
              :api-base="API_URL"
              :parts="allParts"
              :model-standard-price="detail.standard_price"
            />
          </section>

          <!-- 4. 规格上限 -->
          <section class="drawer-section">
            <h4>规格上限</h4>
            <div class="kv-grid four">
              <div><label>机架高度(U)</label><span>{{ detail.rack_units != null ? `${detail.rack_units} U` : '—' }}</span></div>
              <div><label>形态 / 业务槽位</label><span>{{ detail.form_factor || '—' }}{{ detail.expansion_slots != null ? ` / ${detail.expansion_slots}槽` : '' }}</span></div>
              <div><label>交换容量</label><span>{{ detail.switching_cap_gbps != null ? `${detail.switching_cap_gbps} Gbps` : '—' }}</span></div>
              <div><label>包转发率</label><span>{{ detail.forwarding_mpps != null ? `${detail.forwarding_mpps} Mpps` : '—' }}</span></div>
            </div>
            <div class="kv-grid four" style="margin-top: 0.75rem;">
              <div><label>PoE / 供电功率</label><span>{{ detail.is_poe ? (detail.poe_power_w != null ? `支持 (${detail.poe_power_w} W)` : '支持 PoE') : '—' }}</span></div>
              <div><label>最大管理 AP 数</label><span>{{ detail.max_ap_count != null ? `${detail.max_ap_count} AP` : '—' }}</span></div>
              <div><label>核实子类</label><span>{{ display(detail.verified_subclass || detail.category_3) }}</span></div>
              <div><label>数据来源表</label><span>{{ display(detail.source_sheet) }}</span></div>
            </div>
            <div class="kv-grid" style="margin-top: 0.75rem;">
              <div class="full"><label>下行接入端口</label><span>{{ display(detail.downlink_ports) }}</span></div>
              <div class="full"><label>上行光口 / 速率</label><span>{{ display(detail.uplink_ports) }}</span></div>
              <div class="full"><label>电源配置</label><span>{{ display(detail.power_spec) }}</span></div>
            </div>
          </section>

          <!-- 5. 生命周期 -->
          <section class="drawer-section">
            <h4>生命周期</h4>
            <div class="kv-grid">
              <div class="full"><label>发布年份 / EOS / EOSL</label><span>{{ display(detail.release_lifecycle) }}</span></div>
            </div>
          </section>

          <!-- 6. 来源 -->
          <section class="drawer-section">
            <h4>来源</h4>
            <div class="kv-grid">
              <div><label>核实状态</label><span>{{ display(detail.verify_status) }}</span></div>
              <div><label>来源分级</label><span>{{ detail.source_level ? `${detail.source_level} 级` : '—' }}</span></div>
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
import NetworkConfigPanel from '../components/network/NetworkConfigPanel.vue'
import NetworkQuoteTrial from '../components/network/NetworkQuoteTrial.vue'
import '../styles/device-detail-drawer.css'

const API_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002').replace(/\/$/, '')

const facetDefs = [
  { key: 'network_family', label: '网络报价族' },
  { key: 'category_3', label: '原三级分类' },
  { key: 'manufacturer', label: '厂商' },
  { key: 'template_id', label: '标准配置模板' },
  { key: 'verify_status', label: '核实状态' },
  { key: 'spec_status', label: '规格映射' },
] as const

const keyword = ref('')
const filters = reactive<Record<string, string[]>>({
  network_family: [],
  category_3: [],
  manufacturer: [],
  template_id: [],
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

const fmt = (n: number | null | undefined) => n == null || Number.isNaN(n) ? '—' : Math.round(n).toLocaleString('zh-CN')
const money = (n: number | null | undefined) => n == null || Number.isNaN(n) ? '—' : `¥${Math.round(n).toLocaleString('zh-CN')}`
const display = (v: any) => (v == null || v === '') ? '—' : String(v)
const isUrl = (v: any) => typeof v === 'string' && /^https?:\/\//i.test(v)

function verifyClass(s?: string) {
  if (s === '官网已核实') return 'is-ok'
  if (s === '官网部分核实') return 'is-part'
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
  const { data } = await axios.get(`${API_URL}/api/network-pricing/devices/facets`, {
    params: { keyword: keyword.value || undefined, field_filters: filterPayload() },
  })
  facetDefs.forEach(f => {
    facetOptions[f.key] = data?.[f.key] || []
  })
}

async function loadList() {
  loading.value = true
  try {
    const { data } = await axios.get(`${API_URL}/api/network-pricing/devices`, {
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
    const { data } = await axios.get(`${API_URL}/api/network-pricing/devices/${row.id}`)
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
  const { data } = await axios.get(`${API_URL}/api/network-pricing/devices/${detail.value.id}`)
  detail.value = data
  loadList()
}

function exportExcel() {
  window.open(`${API_URL}/api/network-pricing/export`, '_blank')
}

onMounted(async () => {
  loadFacets()
  loadList()
  try {
    const [ovRes, partsRes] = await Promise.all([
      axios.get(`${API_URL}/api/network-pricing/overview`),
      axios.get(`${API_URL}/api/network-pricing/parts`),
    ])
    overview.value = ovRes.data
    allParts.value = partsRes.data || []
  } catch {}
})
</script>

<style scoped>
.network-device-library {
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
.search-input { width: 280px; height: 34px; padding: 0 12px; border-radius: 8px; border: 1px solid var(--line); background: var(--panel); color: #f1f5f9; font-size: 13px; }
.filter-summary { font-size: 12px; color: var(--muted); }
.table-wrap { flex: 1; min-height: 0; overflow: auto; border: 1px solid var(--line); border-radius: 10px; background: #121925; }
.dev-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.dev-table th { position: sticky; top: 0; z-index: 1; background: var(--panel); color: var(--muted); padding: 9px 10px; text-align: left; font-weight: 600; border-bottom: 1px solid var(--line); white-space: nowrap; }
.dev-table td { padding: 8px 10px; border-bottom: 1px solid #1e293b; }
.dev-table tr.clickable:hover { background: var(--panel-2); cursor: pointer; }
.model-name { font-weight: 600; color: #f8fafc; }
.series-sub { font-size: 11px; color: #64748b; }
.fam-tag { display: inline-block; padding: 2px 8px; border-radius: 6px; background: #1e3a8a; color: #93c5fd; font-size: 11px; white-space: nowrap; }
.tpl-tag { padding: 2px 6px; border-radius: 5px; background: #263248; color: #e2e8f0; font-size: 11px; font-family: monospace; }
.verify-tag { display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 11px; background: #1e293b; color: #94a3b8; white-space: nowrap; }
.verify-tag.is-ok { background: rgba(16, 185, 129, 0.16); color: #6ee7b7; }
.verify-tag.is-part { background: rgba(245, 158, 11, 0.16); color: #fcd34d; }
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
  .network-device-library {
    grid-template-columns: 1fr;
    height: auto;
    overflow: visible;
  }
  .main-pane { overflow: visible; }
  .table-wrap { max-height: 70vh; }
}
</style>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import api from '../../../api'
import { fmtMoney, fmtQty } from '../server/serverConfig'

interface ConfigType {
  config_type_id: string
  template_id: string
  generation: string | null
  tier: string | null
  form: string | null
  standard_config: string | null
  cpu_pn: string | null
  cpu_qty: number | null
  cpu_unit_price: number | null
  cpu_source: string | null
  standard_amount: number | null
  device_count: number
  adjusted_count: number
  manual_count: number
  price_min: number | null
  price_max: number | null
  sample_models: string
}

interface TypeLine {
  kind: string
  pn: string
  qty: number
  unit_price: number | null
  subtotal: number
  part_class: string
  description: string
  rule: string
  note: string
}

interface TypeDevice {
  id: number
  standard_id: string
  manufacturer: string
  model: string
  memory_slots: number | null
  max_drives: number | null
  cpu_sockets: number | null
  corrected_price: number | null
  confidence: string | null
  adjust_price: number
  adjustments: string[]
}

interface TypeDetail extends ConfigType {
  lines: TypeLine[]
  devices: TypeDevice[]
}

const PAGE_SIZE = 50

const rows = ref<ConfigType[]>([])
const loading = ref(false)
const keyword = ref('')
const onlyAdjusted = ref(false)
const page = ref(1)
const selectedId = ref<string | null>(null)
const detail = ref<TypeDetail | null>(null)
const detailLoading = ref(false)

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return rows.value.filter(r =>
    (!onlyAdjusted.value || r.adjusted_count > 0)
    && (!kw || [r.config_type_id, r.template_id, r.form, r.cpu_pn, r.sample_models]
      .some(v => (v || '').toLowerCase().includes(kw))),
  )
})
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / PAGE_SIZE)))
const pageRows = computed(() => filtered.value.slice((page.value - 1) * PAGE_SIZE, page.value * PAGE_SIZE))
const stats = computed(() => ({
  types: rows.value.length,
  single: rows.value.filter(r => r.device_count === 1).length,
  adjusted: rows.value.reduce((n, r) => n + r.adjusted_count, 0),
}))

watch([keyword, onlyAdjusted], () => { page.value = 1 })

async function load() {
  loading.value = true
  try {
    rows.value = await api.get('/server-pricing/config-types')
    if (selectedId.value) await select(selectedId.value)
  } finally {
    loading.value = false
  }
}

async function select(id: string) {
  selectedId.value = id
  detailLoading.value = true
  try {
    detail.value = await api.get(`/server-pricing/config-types/${encodeURIComponent(id)}`)
  } finally {
    detailLoading.value = false
  }
}

const priceRange = (r: ConfigType) =>
  r.price_min == null ? '—' : r.price_min === r.price_max ? fmtMoney(r.price_min) : `${fmtMoney(r.price_min)} ~ ${fmtMoney(r.price_max)}`

const specNote = (d: TypeDevice) =>
  [d.cpu_sockets && `${d.cpu_sockets} 路`, d.memory_slots && `${d.memory_slots} 槽`, d.max_drives && `${d.max_drives} 盘位`]
    .filter(Boolean).join(' / ') || '—'

onMounted(load)
</script>

<template>
  <div class="cfg-types">
    <section class="sheet-intro">
      <div class="intro-icon"><span class="material-symbols-outlined">category</span></div>
      <div class="intro-body">
        <h2>配置类型</h2>
        <p>
          配置类型 = 模板 × 代际 × 档次，CPU 作为一行配置进入标准配置；由「标准配置模板 / BOM / CPU对照」自动组合，不单独维护。
          型号只在平台事实不同（固定 1 路、板载 RAID、自带 GPU 等）时，在主机设备库详情「型号配置」里加调整并写原因；询价配置差异在报价试算里处理，不回写型号。
        </p>
      </div>
    </section>

    <div class="toolbar">
      <div class="actions">
        <el-button type="primary" :loading="loading" @click="load">
          <span class="material-symbols-outlined btn-ico">refresh</span>刷新
        </el-button>
        <label class="check"><input v-model="onlyAdjusted" type="checkbox" />只看有型号调整</label>
      </div>
      <div class="search-box">
        <span class="material-symbols-outlined">search</span>
        <input v-model="keyword" type="text" placeholder="搜索配置类型、模板、CPU、型号…" />
      </div>
    </div>

    <div class="status-line">
      <span>配置类型 <strong>{{ stats.types }}</strong></span>
      <span>仅 1 台设备 <strong>{{ stats.single }}</strong></span>
      <span>型号调整 <strong>{{ stats.adjusted }}</strong> 台</span>
      <span v-if="filtered.length !== stats.types">筛选后 <strong>{{ filtered.length }}</strong></span>
    </div>

    <div class="split">
      <div class="table-wrap" :class="{ busy: loading }">
        <table class="sheet-table">
          <thead>
            <tr>
              <th>配置类型ID</th><th>形态</th><th>CPU</th>
              <th class="al-right">标准配置金额</th><th class="al-right">设备</th><th class="al-right">调整</th>
              <th class="al-right">修正后整机价区间</th><th>示例型号</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="r in pageRows"
              :key="r.config_type_id"
              :class="{ active: r.config_type_id === selectedId }"
              @click="select(r.config_type_id)"
            >
              <td class="mono">{{ r.config_type_id }}</td>
              <td>{{ r.form || '—' }}</td>
              <td class="mono">
                {{ r.cpu_pn || '—' }}<template v-if="r.cpu_qty"> × {{ fmtQty(r.cpu_qty) }}</template>
              </td>
              <td class="al-right num">{{ fmtMoney(r.standard_amount) }}</td>
              <td class="al-right num">{{ r.device_count }}</td>
              <td class="al-right num" :class="{ hot: r.adjusted_count }">{{ r.adjusted_count || '' }}</td>
              <td class="al-right num">{{ priceRange(r) }}</td>
              <td class="long">{{ r.sample_models }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="!loading && !pageRows.length" class="empty-state">
          <span class="material-symbols-outlined">inbox</span>没有匹配的配置类型
        </div>
      </div>

      <aside v-if="selectedId" class="detail-pane" :class="{ busy: detailLoading }">
        <template v-if="detail">
          <header class="detail-head">
            <div>
              <div class="mono strong">{{ detail.config_type_id }}</div>
              <div class="muted">{{ detail.template_id }} · {{ detail.generation || '无代际' }} · {{ detail.tier || '无档次' }}</div>
            </div>
            <el-button size="small" @click="selectedId = null; detail = null">关闭</el-button>
          </header>
          <p class="muted small">{{ detail.standard_config }}</p>

          <h3>标准配置行（模板中位规格）</h3>
          <table class="mini-table">
            <thead><tr><th>部件</th><th>规则</th><th class="al-right">数量</th><th class="al-right">单价</th><th class="al-right">小计</th></tr></thead>
            <tbody>
              <tr v-for="l in detail.lines" :key="l.kind + l.pn">
                <td>
                  <div>{{ l.description || l.pn }}</div>
                  <div class="muted tiny">{{ l.part_class }} · {{ l.pn }}<template v-if="l.note"> · {{ l.note }}</template></div>
                </td>
                <td class="muted">{{ l.rule || '—' }}</td>
                <td class="al-right num">{{ fmtQty(l.qty) }}</td>
                <td class="al-right num">{{ fmtMoney(l.unit_price) }}</td>
                <td class="al-right num">{{ fmtMoney(l.subtotal) }}</td>
              </tr>
              <tr class="total">
                <td colspan="4">合计（未乘品牌系数）</td>
                <td class="al-right num">{{ fmtMoney(detail.standard_amount) }}</td>
              </tr>
            </tbody>
          </table>
          <p class="muted tiny">按规格计量的模板，每台设备的内存条数、硬盘块数按其槽数 / 盘位换算，金额与此处中位规格不同。</p>

          <h3>引用设备（{{ detail.devices.length }}）</h3>
          <table class="mini-table">
            <thead><tr><th>型号</th><th>规格</th><th class="al-right">修正后整机价</th><th>型号调整</th></tr></thead>
            <tbody>
              <tr v-for="d in detail.devices" :key="d.id">
                <td>
                  <div>{{ d.model }}</div>
                  <div class="muted tiny">{{ d.manufacturer }} · {{ d.standard_id }}</div>
                </td>
                <td class="muted">{{ specNote(d) }}</td>
                <td class="al-right num">{{ fmtMoney(d.corrected_price) }}<span class="conf">{{ d.confidence }}</span></td>
                <td>
                  <div v-for="a in d.adjustments" :key="a" class="adj">{{ a }}</div>
                  <span v-if="!d.adjustments.length" class="muted">—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </template>
      </aside>
    </div>

    <div v-if="totalPages > 1" class="pager">
      <el-button size="small" :disabled="page <= 1" @click="page--">上一页</el-button>
      <span>{{ page }} / {{ totalPages }}</span>
      <el-button size="small" :disabled="page >= totalPages" @click="page++">下一页</el-button>
    </div>
  </div>
</template>

<style scoped>
.cfg-types { display: flex; flex-direction: column; gap: 14px; height: 100%; min-height: 0; color: #e2e8f0; }
.actions { display: flex; gap: 12px; align-items: center; }
.sheet-intro {
  display: flex; gap: 14px; padding: 14px 16px; border-radius: 10px;
  background: linear-gradient(120deg, rgba(19, 91, 236, 0.14), rgba(30, 41, 59, 0.6) 55%); border: 1px solid #334155;
}
.intro-icon {
  flex: none; width: 40px; height: 40px; border-radius: 10px; display: flex; align-items: center; justify-content: center;
  background: rgba(19, 91, 236, 0.22); color: #93b4ff;
}
.intro-body h2 { margin: 0; font-size: 1rem; font-weight: 600; color: #f1f5f9; letter-spacing: 0.04em; }
.intro-body p { margin: 6px 0 0; font-size: 0.82rem; line-height: 1.7; color: #94a3b8; max-width: 980px; }
.toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.btn-ico { font-size: 1.05rem; margin-right: 4px; }
.check { display: inline-flex; align-items: center; gap: 6px; font-size: 0.83rem; color: #cbd5e1; cursor: pointer; }
.search-box {
  display: flex; align-items: center; gap: 6px; background: #1e293b; border: 1px solid #334155; border-radius: 6px; padding: 6px 10px;
}
.search-box .material-symbols-outlined { font-size: 1.1rem; color: #64748b; }
.search-box input { background: transparent; border: none; color: #e2e8f0; font-size: 0.85rem; width: 260px; outline: none; }
.status-line { display: flex; gap: 18px; font-size: 0.78rem; color: #94a3b8; flex-wrap: wrap; }
.status-line strong { color: #f1f5f9; font-variant-numeric: tabular-nums; }

.split { flex: 1; min-height: 0; display: flex; gap: 14px; }
.table-wrap {
  flex: 1; min-width: 0; min-height: 320px; overflow: auto;
  background: #1e293b; border: 1px solid #334155; border-radius: 8px; transition: opacity 0.15s;
}
.busy { opacity: 0.6; }
.sheet-table { width: max-content; min-width: 100%; border-collapse: separate; border-spacing: 0; }
.sheet-table th {
  position: sticky; top: 0; z-index: 2; background: #0f172a; padding: 10px 12px; font-size: 0.74rem; font-weight: 600;
  color: #94a3b8; letter-spacing: 0.05em; white-space: nowrap; border-bottom: 1px solid #334155; text-align: left;
}
.sheet-table td {
  padding: 8px 12px; font-size: 0.83rem; line-height: 1.5; border-bottom: 1px solid rgba(51, 65, 85, 0.75);
  vertical-align: top; background: #1e293b; cursor: pointer;
}
.sheet-table tbody tr:hover td { background: #233149; }
.sheet-table tbody tr.active td { background: rgba(19, 91, 236, 0.18); }
.al-right { text-align: right !important; }
.num { font-variant-numeric: tabular-nums; white-space: nowrap; }
.mono { font-family: "JetBrains Mono", "SFMono-Regular", Menlo, monospace; font-size: 0.78rem; }
.hot { color: #fbbf24; font-weight: 600; }
.long { max-width: 260px; color: #cbd5e1; }
.empty-state { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 56px 24px; color: #64748b; font-size: 0.85rem; }
.empty-state .material-symbols-outlined { font-size: 2.6rem; }

.detail-pane {
  width: 520px; flex: none; overflow: auto; padding: 14px 16px; border-radius: 8px;
  background: #172033; border: 1px solid #334155; transition: opacity 0.15s;
}
.detail-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.detail-pane h3 { margin: 16px 0 8px; font-size: 0.8rem; color: #93b4ff; font-weight: 600; letter-spacing: 0.05em; }
.strong { font-weight: 600; color: #f1f5f9; }
.muted { color: #94a3b8; }
.small { font-size: 0.8rem; line-height: 1.6; margin: 10px 0 0; }
.tiny { font-size: 0.72rem; margin: 4px 0 0; }
.mini-table { width: 100%; border-collapse: collapse; font-size: 0.78rem; }
.mini-table th { text-align: left; font-weight: 500; color: #94a3b8; padding: 6px; border-bottom: 1px solid #334155; }
.mini-table td { padding: 6px; border-bottom: 1px solid rgba(51, 65, 85, 0.6); vertical-align: top; }
.mini-table tr.total td { font-weight: 600; color: #f1f5f9; border-bottom: none; }
.conf { margin-left: 6px; font-size: 0.7rem; color: #94a3b8; }
.adj { font-size: 0.74rem; color: #fbbf24; }

.pager { display: flex; justify-content: center; align-items: center; gap: 12px; color: #94a3b8; font-size: 0.85rem; }
.pager :deep(.el-button) { background: #334155; border-color: #334155; color: #e2e8f0; }
.pager :deep(.el-button.is-disabled) { background: #1e293b; color: #475569; }
.detail-head :deep(.el-button) { background: #334155; border-color: #334155; color: #e2e8f0; }
</style>

<template>
  <div class="storage-device-library">
    <!-- 顶部概览 -->
    <header class="lib-header">
      <div>
        <h1>存储设备库 <span class="ver-badge">v1.0 标准配置模型</span></h1>
        <p class="sub">9 大报价族 · 44 套标准配置模板 · 三价分离（原整机价 / 标准配置参考价 / 满配参考价）· 支持按部件实时调价试算</p>
      </div>
      <div class="kpi-strip" v-if="summary">
        <div class="kpi"><span class="k-val">{{ summary.priced_devices.toLocaleString() }}</span><span class="k-lbl">有效计价设备</span></div>
        <div class="kpi"><span class="k-val">{{ summary.template_count }}</span><span class="k-lbl">标准模板</span></div>
        <div class="kpi"><span class="k-val">{{ summary.coverage_rate }}%</span><span class="k-lbl">有效覆盖率</span></div>
        <div class="kpi"><span class="k-val">{{ summary.median_ratio }}×</span><span class="k-lbl">标配/原价中位</span></div>
      </div>
    </header>

    <!-- 报价族筛选条 -->
    <div class="family-tabs" v-if="summary">
      <button class="fam-pill" :class="{ active: selectedFamily === '' }" @click="selectFamily('')">
        全部 <span>{{ summary.priced_devices }}</span>
      </button>
      <button
        v-for="f in summary.by_family.filter((x: any) => x.family !== '非存储(归档)')"
        :key="f.family"
        class="fam-pill"
        :class="{ active: selectedFamily === f.family }"
        @click="selectFamily(f.family)"
      >
        {{ f.family }} <span>{{ f.count }}</span>
      </button>
    </div>

    <!-- 搜索与过滤 -->
    <div class="filter-bar">
      <input v-model="keyword" class="search-input" placeholder="搜索厂商、系列、型号、标准ID…" @keydown.enter="loadDevices(1)" />
      <select v-model="selectedTemplate" class="select-input" @change="loadDevices(1)">
        <option value="">全部标准模板</option>
        <option v-for="t in templates" :key="t.template_id" :value="t.template_id">
          {{ t.template_id }} · {{ t.name }} ({{ t.device_count }})
        </option>
      </select>
      <el-button type="primary" :loading="loading" @click="loadDevices(1)">查询</el-button>
      <el-button type="success" @click="exportExcel">导出核对表</el-button>
    </div>

    <!-- 设备主表 -->
    <div class="table-container">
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
            <td class="num mono price-main">{{ fmtMoney(d.standard_price) }}</td>
            <td class="num mono">{{ fmtMoney(d.full_price) }}</td>
            <td class="num mono" :class="ratioClass(d.price_ratio)">
              {{ d.price_ratio != null ? `${d.price_ratio.toFixed(2)}×` : '—' }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 分页 -->
    <div class="pager">
      <el-button size="small" :disabled="page <= 1" @click="loadDevices(page - 1)">上一页</el-button>
      <span>第 {{ page }} / {{ Math.max(1, Math.ceil(total / pageSize)) }} 页（共 {{ total }} 台）</span>
      <el-button size="small" :disabled="page * pageSize >= total" @click="loadDevices(page + 1)">下一页</el-button>
    </div>

    <!-- 设备详情 + 实时调价试算抽屉 -->
    <div v-if="detail" class="drawer-mask" @click.self="detail = null">
      <aside class="detail-drawer">
        <div class="drawer-head">
          <div>
            <div class="head-badges">
              <span class="fam-tag">{{ detail.storage_family }}</span>
              <span class="tpl-tag">{{ detail.template_id }} · {{ detail.template_name }}</span>
              <span v-if="(trialResult || detail).controller_qty != null" class="ctl-tag">
                控制器 {{ (trialResult || detail).controller_qty }} 控<template v-if="detail.max_controllers"> / 最大 {{ detail.max_controllers }} 控</template>
              </span>
            </div>
            <h2>{{ detail.model }}</h2>
            <p class="sub">{{ detail.manufacturer }} · {{ detail.series || detail.category_3 }} · {{ detail.standard_id }}</p>
            <p v-if="detail.controller_basis" class="ctl-basis">官方控制器规格：{{ detail.controller_basis }}</p>
            <div class="head-actions">
              <el-button v-if="detail.spec_product_id" type="primary" size="small" @click="openSpecOverlay">
                查看规格库
              </el-button>
              <span v-else class="muted">暂未关联规格库记录</span>
            </div>
          </div>
          <button class="close-btn" @click="detail = null">×</button>
        </div>

        <!-- 三价分离卡片 -->
        <section class="price-card">
          <div class="price-primary">
            <div class="lbl">{{ trialResult ? '试算后配置参考价' : '标准配置参考价（百元取整）' }}</div>
            <div class="big-price">
              {{ fmtMoney((trialResult || detail).standard_price) }}
              <span v-if="trialResult && trialDelta !== 0" class="delta-badge" :class="trialDelta > 0 ? 'up' : 'down'">
                {{ trialDelta > 0 ? '+' : '' }}{{ fmtMoney(trialDelta) }}
              </span>
            </div>
            <div class="cfg-desc">{{ detail.standard_config }}</div>
          </div>
          <div class="price-grid">
            <div><span class="pl">满配参考价</span><strong class="mono">{{ fmtMoney((trialResult || detail).full_price) }}</strong></div>
            <div><span class="pl">原整机价</span><strong class="mono">{{ fmtMoney(detail.original_price) }}</strong></div>
            <div><span class="pl">核心底座 (×{{ detail.brand_coef }})</span><strong class="mono">{{ fmtMoney((trialResult || detail).base_price) }}</strong></div>
            <div><span class="pl">通用部件 (×1.0)</span><strong class="mono">{{ fmtMoney((trialResult || detail).generic_price) }}</strong></div>
          </div>
        </section>

        <!-- 价格构成（对齐主机型号配置风格：逐项列明部件、单价、半配算式与小计、满配算式与小计） -->
        <section class="breakdown-card">
          <div class="card-head-row">
            <h3>价格构成</h3>
            <span class="card-sub">半配(标配) 与 满配 逐项算式对照</span>
          </div>
          <table class="breakdown-table">
            <thead>
              <tr>
                <th>部件</th>
                <th class="num" style="width:92px">单价</th>
                <th class="num" style="width:158px">半配(标配)</th>
                <th class="num" style="width:158px">满配</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="line in activeBomLines" :key="`bd-${line.pn}`">
                <td>
                  <div class="bd-lbl">{{ line.description }}</div>
                  <div class="bom-meta">
                    <span>{{ line.part_class }}</span>
                    <span>·</span>
                    <span class="mono">{{ line.pn }}</span>
                    <span v-if="line.sizing_rule" class="rule-pill">{{ line.sizing_rule }}</span>
                  </div>
                </td>
                <td class="num mono">
                  <div class="bd-unit">{{ fmtPlain(line.unit_price) }}</div>
                  <div class="bd-coef" :class="line.apply_brand_coef ? 'is-base' : ''">
                    {{ line.apply_brand_coef ? `×${line.brand_coef}` : '×1.0' }}
                  </div>
                </td>
                <td class="num mono">
                  <div class="bd-val">{{ fmtPlain(line.subtotal) }}</div>
                  <div class="bd-formula">{{ fmtLineFormula(line.qty, line.unit_price, line.apply_brand_coef, line.brand_coef) }}</div>
                </td>
                <td class="num mono">
                  <div class="bd-val-full" :class="{ diff: line.full_subtotal !== line.subtotal }">
                    {{ fmtPlain(line.full_subtotal) }}
                  </div>
                  <div class="bd-formula" :class="{ diff: line.full_qty !== line.qty }">
                    {{ fmtLineFormula(line.full_qty, line.unit_price, line.apply_brand_coef, line.brand_coef) }}
                  </div>
                </td>
              </tr>
              <tr class="bd-total-row">
                <td>
                  <div class="bd-lbl">部件合计</div>
                  <div class="bd-desc">模板 {{ detail.template_id }} · 底座×{{ detail.brand_coef }}，通用×1.0</div>
                </td>
                <td class="num muted">—</td>
                <td class="num mono">
                  <div class="bd-total">{{ fmtPlain((trialResult || detail).standard_exact) }}</div>
                  <div class="bd-formula">百元取整 {{ fmtMoney((trialResult || detail).standard_price) }}</div>
                </td>
                <td class="num mono">
                  <div class="bd-total-full">{{ fmtPlain(activeFullExact) }}</div>
                  <div class="bd-formula">百元取整 {{ fmtMoney((trialResult || detail).full_price) }}</div>
                </td>
              </tr>
            </tbody>
          </table>
        </section>

        <!-- 型号配置（BOM 逐行对照：半配数量/小计 vs 满配数量/小计 + 实时调价试算） -->
        <section class="bom-section">
          <div class="sec-head">
            <div class="sec-title-group">
              <h3>型号配置</h3>
              <span class="cfg-pill">{{ detail.template_id }}</span>
              <span class="cfg-note">
                {{ detail.adjustments?.length ? `已含 ${detail.adjustments.length} 项型号调整` : '沿用标准模板配置' }}
              </span>
            </div>
            <div class="sec-actions">
              <el-button v-if="trialAdjs.length" size="small" @click="resetTrial">重置试算</el-button>
              <el-button v-if="trialAdjs.length" type="warning" size="small" @click="saveTrialAsPersistent">保存为型号默认调整</el-button>
            </div>
          </div>

          <!-- 控制器数量快捷切换（方案A：显式可调控制器数量，多控自动联动引擎机框） -->
          <div v-if="controllerBomLine" class="ctl-quick-bar">
            <span class="ctl-quick-lbl">控制器数量快捷调整：</span>
            <div class="ctl-quick-btns">
              <button
                v-for="n in controllerQuickOptions"
                :key="n"
                class="ctl-pill"
                :class="{ active: controllerBomLine.qty === n }"
                @click="onQtyChange(controllerBomLine.pn, n)"
              >
                {{ n }} 控
              </button>
            </div>
          </div>

          <table class="bom-table">
            <thead>
              <tr>
                <th>部件</th>
                <th class="num" style="width:82px">单价</th>
                <th class="num" style="width:88px">标配(半配)</th>
                <th class="num" style="width:94px">标配小计</th>
                <th class="num" style="width:66px">满配数</th>
                <th class="num" style="width:94px">满配小计</th>
                <th style="width:46px"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="line in activeBomLines" :key="line.pn">
                <td>
                  <div class="bom-desc">{{ line.description }}</div>
                  <div class="bom-meta">
                    <span>{{ line.part_class }}</span>
                    <span>·</span>
                    <span class="mono">{{ line.pn }}</span>
                    <span class="coef-pill" :class="line.apply_brand_coef ? 'base' : 'gen'">
                      {{ line.apply_brand_coef ? `底座×${line.brand_coef}` : '通用×1.0' }}
                    </span>
                  </div>
                </td>
                <td class="num mono">{{ fmtPlain(line.unit_price) }}</td>
                <td class="num">
                  <input
                    class="qty-input"
                    type="number"
                    min="0"
                    step="1"
                    :value="line.qty"
                    @change="onQtyChange(line.pn, Number(($event.target as HTMLInputElement).value))"
                  />
                </td>
                <td class="num mono sub-std">{{ fmtPlain(line.subtotal) }}</td>
                <td class="num mono" :class="{ 'qty-diff': line.full_qty !== line.qty }">
                  {{ line.full_qty }}
                </td>
                <td class="num mono sub-full" :class="{ 'qty-diff': line.full_subtotal !== line.subtotal }">
                  {{ fmtPlain(line.full_subtotal) }}
                </td>
                <td>
                  <el-button type="danger" link size="small" @click="onRemovePart(line.pn)">移除</el-button>
                </td>
              </tr>
            </tbody>
          </table>

          <p class="bom-footnote">
            小计已按部件属性计算品牌系数（核心底座/控制框/控制器模块 ×{{ detail.brand_coef }}，缓存/硬盘/光模块/软件许可 ×1.0）；最终标配与满配参考价按百元取整。
          </p>

          <!-- 快捷加配部件 -->
          <div class="add-part-row">
            <select v-model="addPartPn" class="select-input">
              <option value="">+ 添加可选部件（如光模块、硬盘、扩展柜…）</option>
              <option v-for="p in allParts" :key="p.pn" :value="p.pn">{{ p.pn }} · {{ p.description }} ({{ fmtMoney(p.computed_price) }})</option>
            </select>
            <input v-model.number="addPartQty" type="number" min="1" class="qty-input" style="width:68px" />
            <el-button type="primary" size="small" :disabled="!addPartPn" @click="onAddPart">加入试算</el-button>
          </div>

          <!-- 已保存的型号持久化调整 -->
          <div v-if="detail.adjustments && detail.adjustments.length" class="saved-adjs">
            <h4>已保存的型号默认调整</h4>
            <div v-for="a in detail.adjustments" :key="a.id" class="adj-item">
              <span>{{ a.action }} · <strong class="mono">{{ a.pn }}</strong> {{ a.qty != null ? `→ 数量 ${a.qty}` : '' }}（{{ a.reason }}）</span>
              <el-button type="danger" link size="small" @click="deleteSavedAdj(a.id)">撤销</el-button>
            </div>
          </div>
        </section>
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
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import SpecDetailDrawer from '../components/server/SpecDetailDrawer.vue'

const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002'

const loading = ref(false)
const summary = ref<any>(null)
const templates = ref<any[]>([])
const allParts = ref<any[]>([])
const devices = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 50

const selectedFamily = ref('')
const selectedTemplate = ref('')
const keyword = ref('')

const detail = ref<any>(null)
const specOverlayOpen = ref(false)
const trialAdjs = ref<Array<{ action: string; pn: string; qty?: number }>>([])
const trialResult = ref<any>(null)
const addPartPn = ref('')
const addPartQty = ref(1)

const activeBomLines = computed(() => (trialResult.value || detail.value)?.bom_lines || [])
const activeFullExact = computed(() => {
  return activeBomLines.value.reduce((acc: number, ln: any) => acc + Number(ln.full_subtotal || 0), 0)
})
const controllerBomLine = computed(() => activeBomLines.value.find((ln: any) => ln.part_class === '控制器模块') || null)
const controllerQuickOptions = computed(() => {
  const maxC = Number(detail.value?.max_controllers || 0)
  const base = [1, 2, 4, 8, 16, 32]
  if (maxC >= 2) {
    const opts = base.filter(n => n <= maxC)
    if (!opts.includes(maxC) && maxC <= 64) opts.push(maxC)
    return opts
  }
  const cur = Number(controllerBomLine.value?.qty || 2)
  return cur >= 4 ? [2, 4, 8, 16] : [1, 2, 4, 8]
})
const trialDelta = computed(() => {
  if (!trialResult.value || !detail.value) return 0
  return (trialResult.value.standard_price || 0) - (detail.value.standard_price || 0)
})

function fmtMoney(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return `¥${Math.round(v).toLocaleString()}`
}

function fmtPlain(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return Math.round(v).toLocaleString()
}

function fmtLineFormula(qty: number, unitPrice: number, applyCoef: boolean, coef: number) {
  const base = `${qty} × ${Math.round(unitPrice).toLocaleString()}`
  if (applyCoef && coef !== 1) return `${base} × ${coef}`
  return base
}

function ratioClass(r: number | null | undefined) {
  if (r == null) return ''
  if (r >= 2 || r <= 0.5) return 'ratio-warn'
  if (r >= 0.7 && r <= 1.3) return 'ratio-ok'
  return ''
}

async function loadInit() {
  const [sRes, tRes, pRes] = await Promise.all([
    axios.get(`${API_URL}/api/storage-pricing/summary`),
    axios.get(`${API_URL}/api/storage-pricing/templates`),
    axios.get(`${API_URL}/api/storage-pricing/parts`),
  ])
  summary.value = sRes.data
  templates.value = tRes.data
  allParts.value = pRes.data
}

async function loadDevices(targetPage = 1) {
  page.value = targetPage
  loading.value = true
  try {
    const res = await axios.get(`${API_URL}/api/storage-pricing/devices`, {
      params: {
        page: page.value,
        page_size: pageSize,
        family: selectedFamily.value || undefined,
        template_id: selectedTemplate.value || undefined,
        q: keyword.value || undefined,
      },
    })
    devices.value = res.data.items
    total.value = res.data.total
  } finally {
    loading.value = false
  }
}

function selectFamily(fam: string) {
  selectedFamily.value = fam
  loadDevices(1)
}

async function openDetail(d: any) {
  specOverlayOpen.value = false
  trialAdjs.value = []
  trialResult.value = null
  const res = await axios.get(`${API_URL}/api/storage-pricing/devices/${d.id}`)
  detail.value = res.data
}

function openSpecOverlay() {
  if (detail.value?.spec_product_id) specOverlayOpen.value = true
}

async function runSimulate() {
  if (!detail.value) return
  if (!trialAdjs.value.length) {
    trialResult.value = null
    return
  }
  const res = await axios.post(`${API_URL}/api/storage-pricing/devices/${detail.value.id}/simulate`, {
    adjustments: trialAdjs.value,
  })
  trialResult.value = res.data
}

function onQtyChange(pn: string, qty: number) {
  const idx = trialAdjs.value.findIndex(a => a.pn === pn && a.action === '改数量')
  if (idx >= 0) trialAdjs.value[idx].qty = qty
  else trialAdjs.value.push({ action: '改数量', pn, qty })
  runSimulate()
}

function onRemovePart(pn: string) {
  trialAdjs.value = trialAdjs.value.filter(a => a.pn !== pn)
  trialAdjs.value.push({ action: '移除', pn })
  runSimulate()
}

function onAddPart() {
  if (!addPartPn.value) return
  trialAdjs.value.push({ action: '新增', pn: addPartPn.value, qty: addPartQty.value || 1 })
  addPartPn.value = ''
  addPartQty.value = 1
  runSimulate()
}

function resetTrial() {
  trialAdjs.value = []
  trialResult.value = null
}

async function saveTrialAsPersistent() {
  if (!detail.value || !trialAdjs.value.length) return
  try {
    let latest = detail.value
    for (const a of trialAdjs.value) {
      const res = await axios.post(`${API_URL}/api/storage-pricing/devices/${detail.value.id}/adjustments`, {
        ...a,
        reason: '存储设备库前端调价保存',
      })
      latest = res.data
    }
    detail.value = latest
    trialAdjs.value = []
    trialResult.value = null
    ElMessage.success('已保存为该型号默认配置调整')
    loadDevices(page.value)
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  }
}

async function deleteSavedAdj(adjId: number) {
  const res = await axios.delete(`${API_URL}/api/storage-pricing/adjustments/${adjId}`)
  detail.value = res.data
  ElMessage.success('已撤销调整')
  loadDevices(page.value)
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
.storage-device-library { display: flex; flex-direction: column; gap: 14px; height: 100%; padding: 20px 24px; background: #0f172a; color: #e2e8f0; overflow: hidden; box-sizing: border-box; }
.lib-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
.lib-header h1 { margin: 0; font-size: 20px; display: flex; align-items: center; gap: 10px; color: #f8fafc; }
.ver-badge { font-size: 12px; padding: 2px 10px; border-radius: 999px; background: #1e3a8a; color: #93c5fd; font-weight: 500; }
.sub { margin: 4px 0 0; font-size: 12px; color: #94a3b8; }
.kpi-strip { display: flex; gap: 12px; }
.kpi { padding: 8px 14px; border-radius: 10px; background: #1e293b; border: 1px solid #334155; display: flex; flex-direction: column; align-items: flex-end; }
.k-val { font-size: 16px; font-weight: 700; color: #38bdf8; }
.k-lbl { font-size: 11px; color: #94a3b8; }
.family-tabs { display: flex; gap: 8px; flex-wrap: wrap; }
.fam-pill { padding: 5px 12px; border-radius: 999px; border: 1px solid #334155; background: #1e293b; color: #cbd5e1; font-size: 12px; cursor: pointer; display: inline-flex; align-items: center; gap: 6px; }
.fam-pill.active { background: #2563eb; border-color: #3b82f6; color: #fff; font-weight: 600; }
.fam-pill span { opacity: 0.75; font-size: 11px; }
.filter-bar { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.search-input, .select-input { height: 34px; padding: 0 12px; border-radius: 8px; border: 1px solid #334155; background: #1e293b; color: #f1f5f9; font-size: 13px; }
.search-input { width: 260px; }
.table-container { flex: 1; overflow: auto; border: 1px solid #1e293b; border-radius: 10px; background: #111827; }
.dev-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.dev-table th { position: sticky; top: 0; background: #1e293b; color: #94a3b8; padding: 10px 12px; text-align: left; font-weight: 600; border-bottom: 1px solid #334155; }
.dev-table td { padding: 9px 12px; border-bottom: 1px solid #1e293b; }
.dev-table tr.clickable:hover { background: #1e293b; cursor: pointer; }
.model-name { font-weight: 600; color: #f8fafc; }
.series-sub { font-size: 11px; color: #64748b; }
.fam-tag { padding: 2px 8px; border-radius: 6px; background: #1e3a8a; color: #93c5fd; font-size: 11px; }
.tpl-tag { padding: 2px 6px; border-radius: 5px; background: #334155; color: #e2e8f0; font-size: 11px; font-family: monospace; }
.ctl-tag { padding: 2px 8px; border-radius: 6px; background: #064e3b; color: #6ee7b7; font-size: 11px; font-weight: 600; }
.ctl-basis { margin: 4px 0 0; font-size: 11px; color: #94a3b8; }
.ctl-quick-bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 8px 12px; border-radius: 8px; background: #1e293b; border: 1px solid #334155; }
.ctl-quick-lbl { font-size: 12px; color: #94a3b8; }
.ctl-quick-btns { display: flex; gap: 6px; flex-wrap: wrap; }
.ctl-pill { padding: 3px 10px; border-radius: 999px; border: 1px solid #475569; background: #0f172a; color: #cbd5e1; font-size: 12px; cursor: pointer; }
.ctl-pill.active { background: #059669; border-color: #10b981; color: #fff; font-weight: 600; }
.num { text-align: right !important; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.muted { color: #94a3b8; }
.price-main { color: #38bdf8; font-weight: 700; }
.ratio-ok { color: #34d399; }
.ratio-warn { color: #f87171; }
.pager { display: flex; justify-content: flex-end; align-items: center; gap: 12px; font-size: 12px; color: #94a3b8; }
.drawer-mask { position: fixed; inset: 0; background: rgba(2, 6, 23, 0.72); z-index: 100; display: flex; justify-content: flex-end; }
.detail-drawer { width: min(820px, 95vw); height: 100%; background: #0f172a; border-left: 1px solid #334155; padding: 22px 24px; overflow-y: auto; display: flex; flex-direction: column; gap: 16px; }
.drawer-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.drawer-head h2 { margin: 8px 0 2px; font-size: 20px; color: #f8fafc; }
.head-badges { display: flex; gap: 8px; flex-wrap: wrap; }
.head-actions { margin-top: 10px; display: flex; align-items: center; gap: 12px; }
.close-btn { width: 34px; height: 34px; border-radius: 50%; border: 1px solid #334155; background: #1e293b; color: #cbd5e1; font-size: 20px; cursor: pointer; }
.price-card { padding: 16px; border-radius: 12px; background: #1e293b; border: 1px solid #334155; display: flex; flex-direction: column; gap: 14px; }
.price-primary .lbl { font-size: 12px; color: #94a3b8; }
.big-price { font-size: 28px; font-weight: 800; color: #38bdf8; display: flex; align-items: center; gap: 10px; margin-top: 4px; }
.delta-badge { font-size: 13px; padding: 2px 8px; border-radius: 6px; }
.delta-badge.up { background: rgba(248, 113, 113, 0.2); color: #fca5a5; }
.delta-badge.down { background: rgba(52, 211, 153, 0.2); color: #6ee7b7; }
.cfg-desc { font-size: 12px; color: #cbd5e1; margin-top: 4px; }
.price-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; padding-top: 10px; border-top: 1px solid #334155; font-size: 12px; }
.price-grid .pl { display: block; color: #94a3b8; margin-bottom: 2px; }
.bom-section { display: flex; flex-direction: column; gap: 12px; padding: 16px; border-radius: 12px; background: #111827; border: 1px solid #273449; }
.breakdown-card { padding: 16px; border-radius: 12px; background: #111827; border: 1px solid #273449; display: flex; flex-direction: column; gap: 10px; }
.card-head-row { display: flex; justify-content: space-between; align-items: baseline; }
.card-head-row h3 { margin: 0; font-size: 15px; color: #93c5fd; }
.card-sub { font-size: 11px; color: #64748b; }
.breakdown-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.breakdown-table th { text-align: left; padding: 6px 8px; color: #64748b; font-weight: 500; border-bottom: 1px solid #1e293b; }
.breakdown-table td { padding: 8px; border-bottom: 1px solid #1e293b; vertical-align: middle; }
.bd-lbl { color: #f1f5f9; font-weight: 600; }
.bd-desc { color: #94a3b8; font-size: 11px; margin-top: 2px; word-break: break-word; }
.bd-unit { color: #e2e8f0; }
.bd-coef { font-size: 11px; color: #64748b; margin-top: 2px; }
.bd-coef.is-base { color: #93c5fd; }
.bd-val { color: #f8fafc; font-weight: 700; }
.bd-val-full { color: #cbd5e1; font-weight: 600; }
.bd-val-full.diff { color: #38bdf8; font-weight: 700; }
.bd-formula { font-size: 11px; color: #64748b; margin-top: 2px; white-space: nowrap; }
.bd-formula.diff { color: #7dd3fc; }
.bd-total-row td { border-bottom: none; padding-top: 10px; border-top: 1px solid #334155; }
.bd-total { color: #f8fafc; font-weight: 800; font-size: 13px; }
.bd-total-full { color: #38bdf8; font-weight: 800; font-size: 13px; }
.sec-title-group { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.cfg-pill { padding: 2px 9px; border-radius: 6px; background: rgba(37, 99, 235, 0.2); border: 1px solid rgba(59, 130, 246, 0.45); color: #93c5fd; font-size: 11px; font-family: monospace; font-weight: 600; }
.cfg-note { font-size: 12px; color: #94a3b8; }
.sub-std { color: #f1f5f9; font-weight: 600; }
.sub-full { color: #94a3b8; }
.qty-diff { color: #38bdf8 !important; font-weight: 600; }
.bom-footnote { margin: 2px 0 0; font-size: 11px; color: #64748b; }
.sec-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.sec-head h3 { margin: 0; font-size: 15px; color: #93c5fd; }
.sec-actions { display: flex; gap: 10px; }
.bom-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.bom-table th { text-align: left; padding: 8px; color: #94a3b8; border-bottom: 1px solid #334155; }
.bom-table td { padding: 8px; border-bottom: 1px solid #1e293b; vertical-align: middle; }
.bom-desc { color: #f1f5f9; font-weight: 500; }
.bom-meta { display: flex; gap: 6px; align-items: center; margin-top: 2px; font-size: 11px; color: #94a3b8; }
.coef-pill { padding: 1px 6px; border-radius: 4px; font-size: 10px; }
.coef-pill.base { background: #1e3a8a; color: #93c5fd; }
.coef-pill.gen { background: #1f2937; color: #9ca3af; }
.rule-pill { padding: 1px 6px; border-radius: 4px; font-size: 10px; background: rgba(14, 165, 233, 0.16); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.35); }
.qty-input { width: 72px; height: 28px; padding: 0 8px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; text-align: right; font-family: monospace; }
.add-part-row { display: flex; gap: 10px; align-items: center; }
.add-part-row .select-input { flex: 1; }
.saved-adjs { padding: 12px; border-radius: 8px; background: #1e293b; border: 1px solid #334155; }
.saved-adjs h4 { margin: 0 0 8px; font-size: 13px; color: #fbbf24; }
.adj-item { display: flex; justify-content: space-between; align-items: center; font-size: 12px; padding: 4px 0; }
</style>

<template>
  <div class="sp-sheet">
    <section class="sheet-intro">
      <div class="intro-icon">
        <span class="material-symbols-outlined">{{ config.icon }}</span>
      </div>
      <div class="intro-body">
        <div class="intro-head">
          <h2>{{ config.title }}</h2>
          <div v-if="config.chainStep >= 0" class="chain">
            <template v-for="(step, i) in CHAIN_STEPS" :key="step">
              <span class="chain-step" :class="{ on: i === config.chainStep, past: i < config.chainStep }">{{ step }}</span>
              <span v-if="i < CHAIN_STEPS.length - 1" class="material-symbols-outlined chain-arrow">chevron_right</span>
            </template>
          </div>
        </div>
        <p>{{ config.intro }}</p>
      </div>
    </section>

    <div class="toolbar">
      <div class="actions">
        <el-button type="primary" :loading="loading" @click="load()">
          <span class="material-symbols-outlined btn-ico">refresh</span>刷新
        </el-button>
        <el-button type="success" @click="exportWorkbook">
          <span class="material-symbols-outlined btn-ico">download</span>导出工作簿
        </el-button>
        <el-button type="warning" :loading="importing" @click="fileInput?.click()">
          <span class="material-symbols-outlined btn-ico">upload_file</span>导入工作簿
        </el-button>
        <input ref="fileInput" type="file" accept=".xlsx,.xlsm" class="hidden-input" @change="handleImport" />
        <el-button v-if="config.createFields.length" type="primary" plain @click="openCreate">
          <span class="material-symbols-outlined btn-ico">add</span>新增行
        </el-button>
      </div>
      <div class="actions">
        <select v-if="config.groupFilterKey" v-model="groupFilter" class="group-select">
          <option value="">全部{{ config.groupFilterLabel }}</option>
          <option v-for="g in groupOptions" :key="g" :value="g">{{ g }}</option>
        </select>
        <div class="search-box">
          <span class="material-symbols-outlined">search</span>
          <input
            v-model="keyword"
            type="text"
            :placeholder="config.paged ? '搜索型号、厂商、标准ID…' : `搜索${config.title}…`"
            @keydown.enter="config.paged && load(true)"
          />
        </div>
      </div>
    </div>

    <div class="status-line">
      <span>共 <strong>{{ config.paged ? total : visibleRows.filter(r => !r.is_section).length }}</strong> 行</span>
      <span class="legend"><i class="dot editable"></i>可编辑（单击单元格）</span>
      <span class="legend"><i class="dot computed"></i>公式计算</span>
      <span v-if="lastImpact" class="impact" :class="{ zero: !lastImpact.changed_devices }">
        <span class="material-symbols-outlined">bolt</span>
        上次修改联动 {{ lastImpact.changed_devices }} 台设备
        <template v-if="lastImpact.changed_devices">，整机价合计 {{ lastImpact.total_delta >= 0 ? '+' : '' }}{{ fmtMoney(lastImpact.total_delta) }}</template>
      </span>
    </div>

    <div v-if="anchor && anchor.status !== 'ok'" class="anchor-banner">
      <span class="material-symbols-outlined">anchor</span>
      <div class="anchor-text">
        <template v-if="anchor.status === 'stale'">
          <strong>底座锚定依据已变化</strong>：{{ anchorChangedText }}。
          若是纠正价格证据，建议重新标定底座；若是行情变动，忽略即可（底座不动，改价直接传到整机价）。
        </template>
        <template v-else>
          <strong>尚未记录底座锚定基线</strong>：记录后，改到锚定样本用到的部件价时会提示是否重新标定。
        </template>
      </div>
      <div class="actions">
        <el-button v-if="anchor.status === 'stale'" type="primary" size="small" @click="anchorOpen = true">预览并重新标定</el-button>
        <el-button size="small" :loading="anchorBusy" @click="ignoreAnchor">
          {{ anchor.status === 'stale' ? '忽略（行情变动）' : '以当前值记录基线' }}
        </el-button>
      </div>
    </div>

    <div class="table-wrap" :class="{ busy: loading }">
      <table class="sheet-table">
        <thead>
          <tr>
            <th
              v-for="col in config.columns"
              :key="col.key"
              :class="[{ computed: col.computed, sticky: col.sticky }, `al-${col.align || 'left'}`]"
              :style="colStyle(col)"
            >{{ col.label }}</th>
            <th v-if="config.deletable" class="op-col">操作</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="row in visibleRows" :key="row.id">
            <tr v-if="row.is_section" class="section-row" :class="{ note: (row.label || '').length > 36 }">
              <td :colspan="config.columns.length + (config.deletable ? 1 : 0)">
                <span class="material-symbols-outlined">{{ (row.label || '').length > 36 ? 'info' : 'label' }}</span>
                {{ row.label }}
              </td>
            </tr>
            <tr v-else :class="{ flash: flashRows.has(row.id) }">
              <td
                v-for="col in config.columns"
                :key="col.key"
                :class="[
                  `al-${col.align || 'left'}`,
                  { computed: col.computed, editable: col.editable, sticky: col.sticky, editing: isEditing(row, col), 'flash-cell': flashCells.has(`${row.id}:${col.key}`) },
                ]"
                :style="colStyle(col)"
                @click="startEdit(row, col)"
              >
                <template v-if="isEditing(row, col)">
                  <textarea
                    v-if="col.type === 'longtext'"
                    ref="editorEl"
                    v-model="draft"
                    rows="3"
                    class="cell-editor"
                    @keydown.esc.prevent="cancelEdit"
                    @keydown.enter.exact.prevent="commitEdit"
                    @blur="commitEdit"
                  ></textarea>
                  <input
                    v-else
                    ref="editorEl"
                    v-model="draft"
                    class="cell-editor"
                    :class="{ mono: col.type === 'valueFormula' }"
                    @keydown.esc.prevent="cancelEdit"
                    @keydown.enter.prevent="commitEdit"
                    @blur="commitEdit"
                  />
                </template>
                <template v-else>
                  <span v-if="col.type === 'valueFormula'" class="vf">
                    <code v-if="row[col.formulaKey!]" class="formula" :title="refsTitle(row)">{{ row[col.formulaKey!] }}</code>
                    <span v-else-if="row[col.valueKey!] != null" class="num">{{ fmtNumber(row[col.valueKey!]) }}</span>
                    <span v-else class="empty">—</span>
                  </span>
                  <span v-else-if="col.type === 'tag'" class="tag-text">{{ row[col.key] ?? '—' }}</span>
                  <span v-else-if="col.type === 'money'" class="num">
                    <template v-if="col.computed && row.error && (col.key === 'computed' || col.key === 'base_computed')">
                      <span class="err" :title="row.error"><span class="material-symbols-outlined">error</span>错误</span>
                    </template>
                    <template v-else>{{ row[col.key] == null ? '—' : fmtMoney(row[col.key]) }}</template>
                  </span>
                  <span v-else-if="col.type === 'number' || col.type === 'coef'" class="num">
                    <template v-if="col.computed && row.error && col.key === 'computed'">
                      <span class="err" :title="row.error"><span class="material-symbols-outlined">error</span>错误</span>
                    </template>
                    <template v-else>{{ row[col.key] == null ? '—' : fmtNumber(row[col.key]) }}</template>
                  </span>
                  <span v-else-if="col.type === 'longtext'" class="long" :title="row[col.key] || ''">{{ row[col.key] || '—' }}</span>
                  <span v-else class="plain" :class="{ warn: row[col.key] === '缺CPU键' }" :title="row[col.key] || ''">{{ row[col.key] ?? '—' }}</span>
                </template>
              </td>
              <td v-if="config.deletable" class="op-col">
                <button type="button" class="icon-btn danger" title="删除" @click.stop="removeRow(row)">
                  <span class="material-symbols-outlined">delete</span>
                </button>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
      <div v-if="!loading && !visibleRows.length" class="empty-state">
        <span class="material-symbols-outlined">table_view</span>
        <p>暂无数据，可通过「导入工作簿」载入《主机设备定价模型》工作簿</p>
      </div>
    </div>

    <div v-if="config.paged && totalPages > 1" class="pager">
      <el-button size="small" :disabled="page <= 1" @click="goPage(page - 1)">上一页</el-button>
      <span>{{ page }} / {{ totalPages }}</span>
      <el-button size="small" :disabled="page >= totalPages" @click="goPage(page + 1)">下一页</el-button>
    </div>

    <div v-if="createOpen" class="dialog-overlay" @click.self="createOpen = false">
      <div class="dialog">
        <div class="dialog-header">
          <h3>新增 · {{ config.title }}</h3>
          <button type="button" class="icon-btn" @click="createOpen = false">
            <span class="material-symbols-outlined">close</span>
          </button>
        </div>
        <div class="dialog-body">
          <label v-for="f in config.createFields" :key="f.key" class="form-group">
            <span>{{ f.label }}<em v-if="f.required">*</em></span>
            <textarea v-if="f.type === 'longtext'" v-model="createForm[f.key]" rows="3" :placeholder="f.placeholder"></textarea>
            <input v-else v-model="createForm[f.key]" :class="{ mono: f.type === 'formula' }" :placeholder="f.placeholder" />
          </label>
        </div>
        <div class="dialog-footer actions">
          <el-button @click="createOpen = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="submitCreate">保存并重算</el-button>
        </div>
      </div>
    </div>

    <div v-if="anchorOpen && anchor?.status === 'stale'" class="dialog-overlay" @click.self="anchorOpen = false">
      <div class="dialog wide">
        <div class="dialog-header">
          <h3>重新标定底座 · 预览</h3>
          <button type="button" class="icon-btn" @click="anchorOpen = false">
            <span class="material-symbols-outlined">close</span>
          </button>
        </div>
        <div class="dialog-body">
          <p class="anchor-hint">上次锚定 / 确认：{{ anchor.anchored_at }}（{{ anchor.last_action }}）。以下按当前部件价重新倒推，变化相对当前价格（已含本次改价）。</p>
          <h4>改价的锚定依据</h4>
          <table class="mini-table">
            <thead><tr><th>部件 / 参数</th><th class="al-right">锚定时</th><th class="al-right">现在</th></tr></thead>
            <tbody>
              <tr v-for="c in anchor.changed || []" :key="c.name">
                <td>{{ c.name }}</td>
                <td class="al-right num">{{ c.before == null ? '—' : fmtNumber(c.before) }}</td>
                <td class="al-right num">{{ c.after == null ? '—' : fmtNumber(c.after) }}</td>
              </tr>
            </tbody>
          </table>
          <h4>标定结果</h4>
          <table class="mini-table">
            <thead><tr><th>参数</th><th class="al-right">现值</th><th class="al-right">标定后</th><th class="al-right">变化</th><th>依据</th></tr></thead>
            <tbody>
              <tr v-for="p in anchor.proposals || []" :key="p.name" :class="{ dim: !p.delta }">
                <td class="mono">{{ p.name }}</td>
                <td class="al-right num">{{ p.current == null ? '—' : fmtMoney(p.current) }}</td>
                <td class="al-right num">{{ fmtMoney(p.proposed) }}</td>
                <td class="al-right num" :class="p.delta > 0 ? 'up' : p.delta < 0 ? 'down' : ''">{{ fmtSigned(p.delta) }}</td>
                <td class="basis">{{ p.basis }}</td>
              </tr>
            </tbody>
          </table>
          <h4>对整机价的影响</h4>
          <p class="anchor-hint">
            {{ anchor.preview?.changed_devices ?? 0 }} 台设备价格变化，合计 {{ fmtSigned(anchor.preview?.total_delta ?? 0) }} 元
          </p>
          <table class="mini-table">
            <thead><tr><th>底座</th><th class="al-right">台数</th><th class="al-right">新/现 中位</th><th class="al-right">范围</th></tr></thead>
            <tbody>
              <tr v-for="g in anchor.preview?.by_base || []" :key="g.base">
                <td class="mono">{{ g.base }}</td>
                <td class="al-right num">{{ g.devices }}</td>
                <td class="al-right num">{{ g.median_ratio }}</td>
                <td class="al-right num">{{ g.min_ratio }} ~ {{ g.max_ratio }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="dialog-footer actions">
          <el-button @click="anchorOpen = false">取消</el-button>
          <el-button :loading="anchorBusy" @click="ignoreAnchor">忽略（行情变动）</el-button>
          <el-button type="primary" :loading="anchorBusy" @click="applyAnchor">确认重新标定</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../../../api'
import { CHAIN_STEPS, SERVER_PRICING_SHEETS, type SheetColumn } from './serverPricingSheets'

const props = defineProps<{ sheetKey: string }>()

type Row = Record<string, any>
type Impact = { changed_devices: number; total_delta: number }

const config = computed(() => SERVER_PRICING_SHEETS[props.sheetKey])
const base = '/server-pricing'

const rows = ref<Row[]>([])
const loading = ref(false)
const importing = ref(false)
const saving = ref(false)
const keyword = ref('')
const groupFilter = ref('')
const page = ref(1)
const pageSize = 50
const total = ref(0)
const lastImpact = ref<Impact | null>(null)
const flashRows = ref(new Set<number>())
const flashCells = ref(new Set<string>())
const fileInput = ref<HTMLInputElement | null>(null)

function exportWorkbook() {
  const apiBase = (api.defaults.baseURL || '').replace(/\/$/, '')
  window.open(`${apiBase}${base}/export`, '_blank')
}
const editorEl = ref<HTMLInputElement[] | HTMLInputElement | null>(null)

const editing = ref<{ id: number; key: string } | null>(null)
const draft = ref('')
let committing = false

const createOpen = ref(false)
const createForm = reactive<Record<string, string>>({})

type AnchorCheck = {
  status: 'ok' | 'stale' | 'no_baseline'
  anchored_at?: string
  last_action?: string
  changed?: { name: string; before: number | null; after: number | null }[]
  proposals?: { name: string; current: number | null; proposed: number; delta: number; basis: string }[]
  preview?: { changed_devices: number; total_delta: number; by_base: { base: string; devices: number; median_ratio: number; min_ratio: number; max_ratio: number }[] }
}
const anchor = ref<AnchorCheck | null>(null)
const anchorOpen = ref(false)
const anchorBusy = ref(false)

const anchorChangedText = computed(() => {
  const list = anchor.value?.changed || []
  const shown = list.slice(0, 3).map(c => `${c.name.replace(/^(部件|参数) /, '')} ${c.before == null ? '—' : fmtNumber(c.before)} → ${c.after == null ? '—' : fmtNumber(c.after)}`)
  return shown.join('、') + (list.length > 3 ? ` 等 ${list.length} 项` : '')
})

async function checkAnchor() {
  try {
    anchor.value = (await api.get(`${base}/anchor/check`)) as unknown as AnchorCheck
  } catch {
    anchor.value = null
  }
}

async function applyAnchor() {
  anchorBusy.value = true
  try {
    const res: any = await api.post(`${base}/anchor/apply`, {})
    anchorOpen.value = false
    reportImpact(res?.impact)
    await load(false, true)
  } finally {
    anchorBusy.value = false
  }
}

async function ignoreAnchor() {
  anchorBusy.value = true
  try {
    await api.post(`${base}/anchor/ignore`, {})
    anchorOpen.value = false
    ElMessage.success(anchor.value?.status === 'stale' ? '已确认为行情变动，底座不变' : '已记录锚定基线')
    await checkAnchor()
  } finally {
    anchorBusy.value = false
  }
}

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

const groupOptions = computed(() => {
  const key = config.value.groupFilterKey
  if (!key) return []
  return Array.from(new Set(rows.value.map(r => r[key]).filter(Boolean)))
})

const visibleRows = computed(() => {
  if (config.value.paged) return rows.value
  let list = rows.value
  const gk = config.value.groupFilterKey
  if (gk && groupFilter.value) list = list.filter(r => r[gk] === groupFilter.value)
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return list
  return list.filter(r => !r.is_section && config.value.searchKeys.some(k => String(r[k] ?? '').toLowerCase().includes(kw)))
})

function colStyle(col: SheetColumn) {
  const s: Record<string, string> = {}
  if (col.width) { s.width = `${col.width}px`; s.minWidth = `${col.width}px` }
  if (col.minWidth) s.minWidth = `${col.minWidth}px`
  return s
}

function fmtMoney(n: number) {
  return Math.round(Number(n)).toLocaleString('zh-CN')
}

function fmtSigned(n: number) {
  return (n > 0 ? '+' : '') + fmtMoney(n)
}

function fmtNumber(n: number) {
  const v = Number(n)
  if (Number.isInteger(v)) return v.toLocaleString('zh-CN')
  return Number(v.toFixed(4)).toString()
}

function refsTitle(row: Row) {
  return row.refs?.length ? `引用：${row.refs.join('、')}` : ''
}

function computedKeys() {
  return config.value.columns.filter(c => c.computed).map(c => c.key)
}

function markFlash(before: Map<number, Row>) {
  const keys = computedKeys()
  const cells = new Set<string>()
  const changedRows = new Set<number>()
  rows.value.forEach(r => {
    const old = before.get(r.id)
    if (!old) return
    keys.forEach(k => {
      if ((old[k] ?? null) !== (r[k] ?? null)) {
        cells.add(`${r.id}:${k}`)
        changedRows.add(r.id)
      }
    })
  })
  flashCells.value = cells
  flashRows.value = changedRows
  if (cells.size) {
    setTimeout(() => { flashCells.value = new Set(); flashRows.value = new Set() }, 2400)
  }
}

async function load(resetPage = false, flash = false) {
  if (resetPage) page.value = 1
  const before = new Map(rows.value.map(r => [r.id, { ...r }]))
  loading.value = true
  try {
    if (config.value.paged) {
      const data: any = await api.get(`${base}/devices`, {
        params: { keyword: keyword.value || undefined, page: page.value, page_size: pageSize },
      })
      rows.value = data?.items || []
      total.value = data?.total || 0
    } else {
      rows.value = (await api.get(`${base}/${config.value.resource}`)) as unknown as Row[]
    }
    if (flash) markFlash(before)
  } finally {
    loading.value = false
  }
}

function goPage(p: number) {
  page.value = p
  load()
}

function isEditing(row: Row, col: SheetColumn) {
  return editing.value?.id === row.id && editing.value?.key === col.key
}

function startEdit(row: Row, col: SheetColumn) {
  if (!col.editable || row.is_section || isEditing(row, col)) return
  editing.value = { id: row.id, key: col.key }
  if (col.type === 'valueFormula') {
    draft.value = row[col.formulaKey!] || (row[col.valueKey!] ?? '').toString()
  } else {
    draft.value = row[col.key] == null ? '' : String(row[col.key])
  }
  nextTick(() => {
    const el = Array.isArray(editorEl.value) ? editorEl.value[0] : editorEl.value
    el?.focus()
    el?.select?.()
  })
}

function cancelEdit() {
  editing.value = null
}

function buildPatch(row: Row, col: SheetColumn): Record<string, any> | null {
  const text = draft.value.trim()
  if (col.type === 'valueFormula') {
    const curFormula = row[col.formulaKey!] || ''
    const curValue = row[col.valueKey!]
    if (text.startsWith('=')) {
      if (text === curFormula) return null
      return { [col.formulaKey!]: text, [col.valueKey!]: null }
    }
    if (text === '') {
      if (!curFormula && curValue == null) return null
      return { [col.formulaKey!]: null, [col.valueKey!]: null }
    }
    const num = Number(text.replace(/,/g, ''))
    if (Number.isNaN(num)) throw new Error('请输入数字，或以 = 开头的公式')
    if (!curFormula && curValue === num) return null
    return { [col.formulaKey!]: null, [col.valueKey!]: num }
  }
  if (['number', 'money', 'coef'].includes(col.type || '')) {
    if (text === '') return row[col.key] == null ? null : { [col.key]: null }
    const num = Number(text.replace(/,/g, ''))
    if (Number.isNaN(num)) throw new Error('请输入数字')
    return row[col.key] === num ? null : { [col.key]: num }
  }
  const cur = row[col.key] == null ? '' : String(row[col.key])
  return text === cur ? null : { [col.key]: text || null }
}

function reportImpact(impact?: Impact) {
  if (!impact) {
    ElMessage.success('已保存')
    return
  }
  lastImpact.value = impact
  checkAnchor()
  if (impact.changed_devices) {
    const sign = impact.total_delta >= 0 ? '+' : ''
    ElMessage.success(`已保存并重算：${impact.changed_devices} 台设备价格变化（合计 ${sign}${fmtMoney(impact.total_delta)} 元）`)
  } else {
    ElMessage.success('已保存，设备价格无变化')
  }
}

async function commitEdit() {
  if (!editing.value || committing) return
  const row = rows.value.find(r => r.id === editing.value!.id)
  const col = config.value.columns.find(c => c.key === editing.value!.key)
  if (!row || !col) return cancelEdit()
  let patch: Record<string, any> | null
  try {
    patch = buildPatch(row, col)
  } catch (e: any) {
    ElMessage.warning(e.message)
    return
  }
  if (!patch) return cancelEdit()
  committing = true
  try {
    const path = config.value.paged ? `${base}/devices/${row.id}` : `${base}/${config.value.resource}/${row.id}`
    const res: any = await api.put(path, patch)
    editing.value = null
    reportImpact(res?.impact)
    await load(false, true)
  } catch {
    // 错误提示由 api 拦截器统一弹出，保留编辑态便于修改
  } finally {
    committing = false
  }
}

function openCreate() {
  Object.keys(createForm).forEach(k => delete createForm[k])
  createOpen.value = true
}

async function submitCreate() {
  const payload: Record<string, any> = {}
  for (const f of config.value.createFields) {
    const raw = (createForm[f.key] || '').trim()
    if (f.required && !raw) {
      ElMessage.warning(`请填写${f.label}`)
      return
    }
    if (!raw) continue
    if (f.type === 'formula') {
      if (raw.startsWith('=')) {
        payload[f.key] = raw
      } else {
        const num = Number(raw.replace(/,/g, ''))
        if (Number.isNaN(num)) {
          ElMessage.warning(`${f.label}：请输入数字，或以 = 开头的公式`)
          return
        }
        const vf = config.value.columns.find(c => c.formulaKey === f.key)
        payload[vf?.valueKey || f.key] = num
      }
    } else if (f.type === 'number') {
      const num = Number(raw)
      if (Number.isNaN(num)) {
        ElMessage.warning(`${f.label} 必须是数字`)
        return
      }
      payload[f.key] = num
    } else {
      payload[f.key] = raw
    }
  }
  saving.value = true
  try {
    const res: any = await api.post(`${base}/${config.value.resource}`, payload)
    createOpen.value = false
    reportImpact(res?.impact)
    await load(false, true)
  } finally {
    saving.value = false
  }
}

async function removeRow(row: Row) {
  const label = row.name || row.pn || row.template_id || row.frame_id || row.manufacturer || row.field || row.key || `#${row.id}`
  try {
    await ElMessageBox.confirm(`确定删除「${label}」吗？相关公式与设备价格会立即重算。`, '删除确认', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消',
    })
  } catch {
    return
  }
  const res: any = await api.delete(`${base}/${config.value.resource}/${row.id}`)
  reportImpact(res?.impact)
  await load(false, true)
}

async function handleImport(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  try {
    await ElMessageBox.confirm(
      '导入会用工作簿内容整体替换服务器定价模型的全部子表与主机设备库（已维护的设备图片与指定 CPU 会保留），并重新映射设备规格库。是否继续？',
      '导入工作簿',
      { type: 'warning', confirmButtonText: '导入', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  const form = new FormData()
  form.append('file', file)
  importing.value = true
  try {
    const res: any = await api.post(`${base}/import`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 180000,
    })
    const s = res?.stats || {}
    ElMessage.success(`导入完成：设备 ${s.devices ?? 0} 台，部件 ${s.parts ?? 0} 个，规格映射 ${s.spec_by_code + s.spec_by_model || 0} 台`)
    await load(true)
  } finally {
    importing.value = false
  }
}

onMounted(() => {
  load(true)
  checkAnchor()
})
</script>

<style scoped>
.sp-sheet {
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: 100%;
  min-height: 0;
  color: #e2e8f0;
  letter-spacing: 0.01em;
}

.actions {
  display: flex;
  gap: 12px;
  align-items: center;
}

.sheet-intro {
  display: flex;
  gap: 14px;
  padding: 14px 16px;
  border-radius: 10px;
  background: linear-gradient(120deg, rgba(19, 91, 236, 0.14), rgba(30, 41, 59, 0.6) 55%);
  border: 1px solid #334155;
}

.intro-icon {
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(19, 91, 236, 0.22);
  color: #93b4ff;
}

.intro-body { min-width: 0; flex: 1; }

.intro-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.intro-head h2 {
  margin: 0;
  font-size: 1rem;
  font-weight: 600;
  color: #f1f5f9;
  letter-spacing: 0.04em;
}

.intro-body p {
  margin: 6px 0 0;
  font-size: 0.82rem;
  line-height: 1.7;
  color: #94a3b8;
  max-width: 980px;
}

.chain { display: flex; align-items: center; gap: 2px; flex-wrap: wrap; }

.chain-step {
  font-size: 0.72rem;
  padding: 2px 9px;
  border-radius: 999px;
  color: #64748b;
  border: 1px solid transparent;
  white-space: nowrap;
}

.chain-step.past { color: #94a3b8; }
.chain-step.on { color: #dbe6ff; background: rgba(19, 91, 236, 0.28); border-color: rgba(19, 91, 236, 0.55); }
.chain-arrow { font-size: 0.95rem; color: #475569; }

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.btn-ico { font-size: 1.05rem; margin-right: 4px; }
.hidden-input { display: none; }

.toolbar :deep(.el-button.is-plain.el-button--primary) {
  background: transparent;
  color: #93b4ff;
  border-color: rgba(19, 91, 236, 0.6);
}

.group-select {
  background: #1e293b;
  border: 1px solid #334155;
  color: #e2e8f0;
  border-radius: 6px;
  padding: 7px 10px;
  font-size: 0.85rem;
  max-width: 220px;
}

.search-box {
  display: flex;
  align-items: center;
  gap: 6px;
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 6px;
  padding: 6px 10px;
}

.search-box .material-symbols-outlined { font-size: 1.1rem; color: #64748b; }

.search-box input {
  background: transparent;
  border: none;
  color: #e2e8f0;
  font-size: 0.85rem;
  width: 220px;
  outline: none;
}

.status-line {
  display: flex;
  align-items: center;
  gap: 18px;
  font-size: 0.78rem;
  color: #94a3b8;
  flex-wrap: wrap;
}

.status-line strong { color: #f1f5f9; font-variant-numeric: tabular-nums; }
.legend { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
.dot.editable { background: #1e293b; border: 1px dashed #64748b; }
.dot.computed { background: rgba(16, 185, 129, 0.18); border: 1px solid rgba(16, 185, 129, 0.5); }

.impact {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #fbbf24;
  margin-left: auto;
}

.impact.zero { color: #94a3b8; }
.impact .material-symbols-outlined { font-size: 1rem; }

.table-wrap {
  flex: 1;
  min-height: 320px;
  overflow: auto;
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 8px;
  transition: opacity 0.15s;
}

.table-wrap.busy { opacity: 0.6; }

.sheet-table {
  width: max-content;
  min-width: 100%;
  border-collapse: separate;
  border-spacing: 0;
}

.sheet-table th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: #0f172a;
  padding: 10px 12px;
  font-size: 0.74rem;
  font-weight: 600;
  color: #94a3b8;
  letter-spacing: 0.05em;
  white-space: nowrap;
  border-bottom: 1px solid #334155;
  text-align: left;
}

.sheet-table th.computed { color: #6ee7b7; }

.sheet-table td {
  padding: 8px 12px;
  font-size: 0.83rem;
  line-height: 1.5;
  border-bottom: 1px solid rgba(51, 65, 85, 0.75);
  vertical-align: top;
  background: #1e293b;
}

.sheet-table th.sticky, .sheet-table td.sticky {
  position: sticky;
  left: 0;
  z-index: 1;
  box-shadow: 1px 0 0 #334155;
}

.sheet-table th.sticky { z-index: 3; }
.al-right { text-align: right !important; }
.al-center { text-align: center !important; }

.sheet-table tbody tr:hover td { background: #233149; }
.sheet-table td.computed { background: rgba(16, 185, 129, 0.06); }
.sheet-table tbody tr:hover td.computed { background: rgba(16, 185, 129, 0.11); }
.sheet-table td.editable { cursor: text; }
.sheet-table td.editable:hover { box-shadow: inset 0 0 0 1px rgba(100, 116, 139, 0.7); }
.sheet-table td.editing { padding: 4px 6px; box-shadow: inset 0 0 0 2px #135bec; }

.sheet-table td.flash-cell { animation: flash 2.4s ease-out; }

@keyframes flash {
  0%, 30% { background: rgba(251, 191, 36, 0.32); }
  100% { background: rgba(16, 185, 129, 0.06); }
}

.section-row td {
  background: #172033 !important;
  color: #93b4ff;
  font-weight: 600;
  font-size: 0.8rem;
  letter-spacing: 0.04em;
  padding: 9px 12px;
}

.section-row.note td { color: #94a3b8; font-weight: 400; letter-spacing: 0; }
.section-row .material-symbols-outlined { font-size: 1rem; vertical-align: -3px; margin-right: 6px; }

.cell-editor {
  width: 100%;
  min-width: 80px;
  background: #0f172a;
  border: none;
  outline: none;
  color: #f8fafc;
  font-size: 0.83rem;
  padding: 4px 6px;
  border-radius: 4px;
  font-family: inherit;
  resize: vertical;
}

.mono, .formula {
  font-family: "JetBrains Mono", "SFMono-Regular", Menlo, monospace;
  font-size: 0.78rem;
}

.formula {
  color: #fcd34d;
  background: rgba(252, 211, 77, 0.08);
  border: 1px solid rgba(252, 211, 77, 0.22);
  border-radius: 4px;
  padding: 1px 6px;
  word-break: break-all;
}

.num { font-variant-numeric: tabular-nums; }
.empty { color: #475569; }
.tag-text { font-weight: 600; color: #f1f5f9; font-family: "Inter", "Noto Sans SC", sans-serif; }
.plain.warn { color: #fbbf24; }

.long {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  color: #cbd5e1;
}

.err { color: #f87171; display: inline-flex; align-items: center; gap: 2px; cursor: help; }
.err .material-symbols-outlined { font-size: 1rem; }

.op-col { width: 56px; text-align: center !important; }

.icon-btn {
  background: transparent;
  border: none;
  color: #64748b;
  padding: 3px;
  border-radius: 4px;
  cursor: pointer;
  display: inline-flex;
}

.icon-btn .material-symbols-outlined { font-size: 1.15rem; }
.icon-btn.danger:hover { color: #ef4444; background: rgba(239, 68, 68, 0.12); }

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 56px 24px;
  color: #64748b;
  font-size: 0.85rem;
}

.empty-state .material-symbols-outlined { font-size: 2.6rem; }

.pager {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 12px;
  color: #94a3b8;
  font-size: 0.85rem;
}

.pager :deep(.el-button), .dialog-footer :deep(.el-button:not(.el-button--primary)) {
  background: #334155;
  border-color: #334155;
  color: #e2e8f0;
}

.pager :deep(.el-button.is-disabled) {
  background: #1e293b;
  color: #475569;
}

.dialog-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.65);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
}

.dialog {
  width: min(520px, 92vw);
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 10px;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
}

.dialog-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  border-bottom: 1px solid #334155;
}

.dialog-header h3 { margin: 0; font-size: 1rem; color: #f1f5f9; font-weight: 600; letter-spacing: 0.03em; }

.dialog-body {
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  max-height: 60vh;
  overflow: auto;
}

.form-group { display: flex; flex-direction: column; gap: 6px; font-size: 0.82rem; color: #94a3b8; }
.form-group em { color: #f87171; font-style: normal; margin-left: 2px; }

.form-group input, .form-group textarea {
  background: #0f172a;
  border: 1px solid #334155;
  border-radius: 6px;
  color: #e2e8f0;
  padding: 8px 10px;
  font-size: 0.85rem;
  font-family: inherit;
  outline: none;
}

.form-group input.mono { font-family: "JetBrains Mono", Menlo, monospace; }
.form-group input:focus, .form-group textarea:focus { border-color: #135bec; }

.anchor-banner {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border-radius: 8px;
  background: rgba(251, 191, 36, 0.1);
  border: 1px solid rgba(251, 191, 36, 0.4);
  color: #fde68a;
  font-size: 0.82rem;
  line-height: 1.6;
}

.anchor-banner > .material-symbols-outlined { font-size: 1.3rem; color: #fbbf24; }
.anchor-text { flex: 1; min-width: 0; }
.anchor-text strong { color: #fef3c7; }

.dialog.wide { width: min(880px, 94vw); }
.dialog-body h4 { margin: 4px 0 0; font-size: 0.85rem; color: #e2e8f0; font-weight: 600; }
.anchor-hint { margin: 0; font-size: 0.8rem; color: #94a3b8; line-height: 1.6; }

.mini-table { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
.mini-table th { text-align: left; color: #94a3b8; font-weight: 600; padding: 6px 8px; border-bottom: 1px solid #334155; }
.mini-table td { padding: 6px 8px; border-bottom: 1px solid rgba(51, 65, 85, 0.6); color: #e2e8f0; vertical-align: top; }
.mini-table tr.dim td { color: #64748b; }
.mini-table td.basis { color: #94a3b8; font-size: 0.76rem; }
.mini-table td.up { color: #f87171; }
.mini-table td.down { color: #34d399; }

.dialog-footer {
  justify-content: flex-end;
  padding: 12px 20px;
  border-top: 1px solid #334155;
}
</style>

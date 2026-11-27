<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import axios from 'axios'
import StorageAdjustmentDialog from './StorageAdjustmentDialog.vue'
import {
  adjustSummary, fmtDelta, fmtMoney, moneyOrDash,
  type AdjustmentDraft, type StorageBomLine, type StoragePartOption,
} from './storageConfig'

const props = defineProps<{
  deviceId: number
  apiBase: string
  lines: StorageBomLine[]
  parts: StoragePartOption[]
  brandCoef?: number | null
  controllerMax?: number | null
  modelStandardPrice?: number | null
  modelStandardExact?: number | null
}>()

const drafts = ref<AdjustmentDraft[]>([])
const result = ref<Record<string, any> | null>(null)
const loading = ref(false)
const dialogVisible = ref(false)
const editIndex = ref<number | null>(null)
const errorText = ref('')

const editing = computed(() => (editIndex.value == null ? null : drafts.value[editIndex.value]))
const resultLines = computed<StorageBomLine[]>(() => result.value?.bom_lines || [])
const quoteDelta = computed(() => {
  if (result.value?.standard_price == null) return null
  const base = result.value.model_standard_price
  if (base == null) return null
  return result.value.standard_price - base
})

const controllerLine = computed(() => resultLines.value.find(l => l.part_class === '控制器模块')
  || props.lines.find(l => l.part_class === '控制器模块')
  || null)

const controllerQuickOptions = computed(() => {
  const maxC = Number(props.controllerMax || 0)
  const base = [1, 2, 4, 8, 16, 32]
  if (maxC >= 2) {
    const opts = base.filter(n => n <= maxC)
    if (!opts.includes(maxC) && maxC <= 64) opts.push(maxC)
    return opts
  }
  const cur = Number(controllerLine.value?.qty || 2)
  return cur >= 4 ? [2, 4, 8, 16] : [1, 2, 4, 8]
})

watch(() => props.deviceId, () => {
  drafts.value = []
  result.value = null
  errorText.value = ''
})

function openDraft(index: number | null) {
  editIndex.value = index
  dialogVisible.value = true
}

function saveDraft(draft: AdjustmentDraft) {
  if (editIndex.value == null) drafts.value.push(draft)
  else drafts.value.splice(editIndex.value, 1, draft)
  dialogVisible.value = false
}

function setControllerQty(n: number) {
  const line = controllerLine.value
  if (!line) return
  const idx = drafts.value.findIndex(a => a.action === '改数量' && a.pn === line.pn)
  const draft: AdjustmentDraft = { action: '改数量', pn: line.pn, new_pn: '', qty: n, reason: '试算控制器数量', operator: '' }
  if (idx >= 0) drafts.value.splice(idx, 1, draft)
  else drafts.value.push(draft)
}

async function run() {
  if (!drafts.value.length) {
    result.value = null
    return
  }
  loading.value = true
  errorText.value = ''
  try {
    const res = await axios.post(`${props.apiBase}/api/storage-pricing/devices/${props.deviceId}/simulate`, {
      adjustments: drafts.value,
    })
    result.value = {
      ...res.data,
      model_standard_price: props.modelStandardPrice ?? null,
      model_standard_exact: props.modelStandardExact ?? null,
    }
  } catch (e: any) {
    errorText.value = e?.response?.data?.detail || e.message || '试算失败'
    result.value = null
  } finally {
    loading.value = false
  }
}

const breakdownChips = computed(() => {
  if (!result.value) return []
  const chips: Array<{ key: string; label: string; value: string }> = []
  if (result.value.base_price != null) chips.push({ key: 'base', label: '核心底座', value: fmtMoney(result.value.base_price) })
  if (result.value.generic_price != null) chips.push({ key: 'gen', label: '通用部件', value: fmtMoney(result.value.generic_price) })
  if (result.value.brand_coef != null) chips.push({ key: 'brand', label: '品牌系数', value: String(result.value.brand_coef) })
  if (result.value.full_price != null) chips.push({ key: 'full', label: '满配参考价', value: fmtMoney(result.value.full_price) })
  return chips
})
</script>

<template>
  <div class="quote-trial">
    <div class="trial-head">
      <span class="muted small">按调整项试算实际配置。只试算不保存，不回写型号默认配置。</span>
    </div>

    <div v-if="controllerLine" class="ctl-quick-bar">
      <span class="ctl-quick-lbl">控制器数量快捷试算</span>
      <div class="ctl-quick-btns">
        <button
          v-for="n in controllerQuickOptions"
          :key="n"
          type="button"
          class="ctl-pill"
          :class="{ active: (drafts.find(d => d.action === '改数量' && d.pn === controllerLine?.pn)?.qty ?? controllerLine?.qty) === n }"
          @click="setControllerQty(n)"
        >{{ n }} 控</button>
      </div>
    </div>

    <div class="draft-list">
      <div v-for="(d, i) in drafts" :key="i" class="draft-row">
        <span class="tag">{{ d.action }}</span>
        <span class="draft-text">{{ adjustSummary(d) }}</span>
        <div class="actions">
          <el-button size="small" link type="primary" @click="openDraft(i)">编辑</el-button>
          <el-button size="small" link type="danger" @click="drafts.splice(i, 1)">删除</el-button>
        </div>
      </div>
      <p v-if="!drafts.length" class="muted small">还没有调整项，在型号默认配置上加减部件后试算。询价文本解析尚未接入。</p>
    </div>

    <div class="actions">
      <el-button size="small" @click="openDraft(null)">添加调整项</el-button>
      <el-button size="small" type="primary" :loading="loading" :disabled="!drafts.length" @click="run">试算</el-button>
    </div>

    <p v-if="errorText" class="warn-line">{{ errorText }}</p>

    <div v-if="result" class="trial-result">
      <div class="result-main">
        <div>
          <label>报价试算价</label>
          <strong v-if="result.standard_price != null">¥{{ fmtMoney(result.standard_price) }}</strong>
          <strong v-else class="muted">{{ result.price_basis || '需人工定价' }}</strong>
        </div>
        <div>
          <label>型号默认价</label>
          <span>{{ result.model_standard_price != null ? '¥' + fmtMoney(result.model_standard_price) : '—' }}</span>
        </div>
        <div>
          <label>差额</label>
          <span :class="{ up: (quoteDelta || 0) > 0, down: (quoteDelta || 0) < 0 }">{{ fmtDelta(quoteDelta) }}</span>
        </div>
      </div>
      <p class="muted small">
        精确值 {{ moneyOrDash(result.standard_exact) }}
        · 满配 {{ moneyOrDash(result.full_price) }}
        · 品牌系数（核心底座）{{ result.brand_coef ?? brandCoef ?? '—' }}
      </p>
      <div v-if="breakdownChips.length" class="breakdown-chips">
        <span v-for="b in breakdownChips" :key="b.key" class="chip">{{ b.label }} {{ b.value }}</span>
      </div>
      <p v-if="result.formula_error" class="warn-line">{{ result.formula_error }}</p>
    </div>

    <StorageAdjustmentDialog
      v-model="dialogVisible"
      layer="报价"
      :lines="resultLines.length ? resultLines : lines"
      :parts="parts"
      :initial="editing"
      @submit="saveDraft"
    />
  </div>
</template>

<style scoped>
.quote-trial { display: flex; flex-direction: column; gap: 0.6rem; }
.quote-trial :deep(.el-button:not(.el-button--primary):not(.is-link)) {
  background: var(--panel-2); border-color: var(--line); color: var(--text);
}
.actions { display: flex; gap: 12px; align-items: center; }
.trial-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.muted { color: var(--muted); }
.small { font-size: 0.78rem; margin: 0; }
.draft-list { display: flex; flex-direction: column; gap: 0.35rem; }
.draft-row {
  display: flex; align-items: center; gap: 0.6rem; font-size: 0.8rem;
  padding: 0.35rem 0.5rem; border-radius: 8px; background: var(--panel-2);
}
.draft-text { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.tag {
  font-size: 0.7rem; padding: 1px 7px; border-radius: 999px;
  background: rgba(47, 111, 237, 0.2); color: #9cbcff; white-space: nowrap;
}
.trial-result {
  display: flex; flex-direction: column; gap: 0.45rem;
  padding: 0.75rem; border-radius: 10px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.02);
}
.result-main { display: grid; grid-template-columns: 1.2fr 1.2fr 0.8fr; gap: 0.6rem; }
.result-main label { display: block; font-size: 0.72rem; color: var(--muted); margin-bottom: 2px; }
.result-main strong { font-size: 1.15rem; font-family: "Space Grotesk", sans-serif; }
.result-main strong.muted { font-size: 0.95rem; color: var(--muted); }
.result-main span { font-size: 0.85rem; font-variant-numeric: tabular-nums; }
.up { color: #f0a35e; }
.down { color: #5fd3a1; }
.breakdown-chips { display: flex; flex-wrap: wrap; gap: 0.35rem; }
.chip { font-size: 0.72rem; padding: 2px 8px; border-radius: 6px; background: var(--panel-2); color: var(--muted); }
.warn-line { margin: 0; font-size: 0.78rem; color: #f0c27a; }
.ctl-quick-bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.ctl-quick-lbl { font-size: 0.75rem; color: var(--muted); }
.ctl-quick-btns { display: flex; gap: 6px; flex-wrap: wrap; }
.ctl-pill {
  padding: 3px 10px; border-radius: 999px; border: 1px solid var(--line);
  background: var(--panel-2); color: var(--text); font-size: 0.75rem; cursor: pointer;
}
.ctl-pill.active { background: #059669; border-color: #10b981; color: #fff; font-weight: 600; }
</style>

<script setup lang="ts">
import { computed, ref } from 'vue'
import api from '../../../api'
import AdjustmentDialog from './AdjustmentDialog.vue'
import {
  adjustSummary, fmtDelta, fmtMoney,
  type AdjustmentDraft, type AdjustmentItem, type ConfigLine, type PartOption,
} from './serverConfig'

const props = defineProps<{
  deviceId: number
  lines: ConfigLine[]
  parts: PartOption[]
}>()

interface QuoteResult {
  model_price: number | null
  model_confidence: string | null
  quote_price: number | null
  basis: string
  warnings: string[]
  notes: string[]
  items: AdjustmentItem[]
  breakdown?: Record<string, number>
}

const BREAKDOWN_LABELS: Record<string, string> = {
  cpu: 'CPU', base: '底座', brand: '品牌系数', memory: '内存', disk: '硬盘', raid: 'RAID', gpu: 'GPU', other: '其他',
}

const mode = ref<'text' | 'adjust'>('text')
const text = ref('')
const drafts = ref<AdjustmentDraft[]>([])
const result = ref<QuoteResult | null>(null)
const loading = ref(false)
const dialogVisible = ref(false)
const editIndex = ref<number | null>(null)

const editing = computed(() => (editIndex.value == null ? null : drafts.value[editIndex.value]))
const quoteDelta = computed(() =>
  result.value?.quote_price != null && result.value.model_price != null
    ? result.value.quote_price - result.value.model_price
    : null,
)
const breakdownRows = computed(() =>
  Object.entries(result.value?.breakdown || {})
    .filter(([k, v]) => k === 'brand' || v)
    .map(([k, v]) => ({ key: k, label: BREAKDOWN_LABELS[k] || k, value: k === 'brand' ? String(v) : fmtMoney(v) })),
)

function openDraft(index: number | null) {
  editIndex.value = index
  dialogVisible.value = true
}

function saveDraft(draft: AdjustmentDraft) {
  if (editIndex.value == null) drafts.value.push(draft)
  else drafts.value.splice(editIndex.value, 1, draft)
  dialogVisible.value = false
}

async function run() {
  const body = mode.value === 'text' ? { text: text.value.trim() } : { adjustments: drafts.value }
  if (mode.value === 'text' && !body.text) return
  loading.value = true
  try {
    result.value = await api.post(`/server-pricing/devices/${props.deviceId}/quote`, body)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="quote-trial">
    <div class="trial-head">
      <el-radio-group v-model="mode" size="small" @change="result = null">
        <el-radio-button value="text">按询价配置文本</el-radio-button>
        <el-radio-button value="adjust">按调整项</el-radio-button>
      </el-radio-group>
      <span class="muted small">只试算不保存，不回写型号默认配置</span>
    </div>

    <el-input
      v-if="mode === 'text'"
      v-model="text"
      type="textarea"
      :rows="3"
      placeholder="粘贴询价单里的配置，如：2*Xeon Silver 4210 / 4*32GB / 2*960GB SSD / RAID 930-8i"
    />
    <div v-else class="draft-list">
      <div v-for="(d, i) in drafts" :key="i" class="draft-row">
        <span class="tag">{{ d.action }}</span>
        <span class="draft-text">{{ adjustSummary(d) }}</span>
        <div class="actions">
          <el-button size="small" link type="primary" @click="openDraft(i)">编辑</el-button>
          <el-button size="small" link type="danger" @click="drafts.splice(i, 1)">删除</el-button>
        </div>
      </div>
      <p v-if="!drafts.length" class="muted small">还没有调整项，在型号默认配置上加减部件后试算。</p>
    </div>

    <div class="actions">
      <el-button v-if="mode === 'adjust'" size="small" @click="openDraft(null)">添加调整项</el-button>
      <el-button size="small" type="primary" :loading="loading" @click="run">试算</el-button>
    </div>

    <div v-if="result" class="trial-result">
      <div class="result-main">
        <div><label>报价试算价</label><strong>¥{{ fmtMoney(result.quote_price) }}</strong></div>
        <div><label>型号默认价</label><span>¥{{ fmtMoney(result.model_price) }}（{{ result.model_confidence }} 级）</span></div>
        <div><label>差额</label><span :class="{ up: (quoteDelta || 0) > 0, down: (quoteDelta || 0) < 0 }">{{ fmtDelta(quoteDelta) }}</span></div>
      </div>
      <p class="muted small">依据：{{ result.basis }}</p>
      <div v-if="breakdownRows.length" class="breakdown-chips">
        <span v-for="b in breakdownRows" :key="b.key" class="chip">{{ b.label }} {{ b.value }}</span>
      </div>
      <div v-for="it in result.items" :key="adjustSummary(it)" class="item-line">
        <span>{{ adjustSummary(it) }}</span>
        <span :class="it.error ? 'warn' : 'num'">{{ it.error || fmtDelta(it.delta) }}</span>
      </div>
      <p v-for="n in result.notes" :key="n" class="note-line">{{ n }}</p>
      <p v-for="w in result.warnings" :key="w" class="warn-line">{{ w }}</p>
    </div>

    <AdjustmentDialog
      v-model="dialogVisible"
      layer="报价"
      :lines="lines"
      :parts="parts"
      :initial="editing"
      @submit="saveDraft"
    />
  </div>
</template>

<style scoped>
.quote-trial { display: flex; flex-direction: column; gap: 0.6rem; }
.quote-trial :deep(.el-textarea__inner) {
  background: var(--panel-2); color: var(--text); box-shadow: 0 0 0 1px var(--line) inset;
}
.quote-trial :deep(.el-radio-button__inner) {
  background: var(--panel-2); border-color: var(--line); color: var(--muted);
}
.quote-trial :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
  background: var(--accent); border-color: var(--accent); color: #fff;
}
.quote-trial :deep(.el-button:not(.el-button--primary):not(.is-link)) {
  background: var(--panel-2); border-color: var(--line); color: var(--text);
}
.actions { display: flex; gap: 12px; align-items: center; }
.trial-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.muted { color: var(--muted); }
.small { font-size: 0.78rem; margin: 0; }
.draft-list { display: flex; flex-direction: column; gap: 0.35rem; }
.draft-row, .item-line {
  display: flex; align-items: center; gap: 0.6rem; font-size: 0.8rem;
  padding: 0.35rem 0.5rem; border-radius: 8px; background: var(--panel-2);
}
.draft-text { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.item-line { justify-content: space-between; }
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
.result-main span { font-size: 0.85rem; font-variant-numeric: tabular-nums; }
.up { color: #f0a35e; }
.down { color: #5fd3a1; }
.num { font-variant-numeric: tabular-nums; }
.warn { color: #f0c27a; }
.breakdown-chips { display: flex; flex-wrap: wrap; gap: 0.35rem; }
.chip { font-size: 0.72rem; padding: 2px 8px; border-radius: 6px; background: var(--panel-2); color: var(--muted); }
.note-line { margin: 0; font-size: 0.76rem; color: var(--muted); }
.warn-line { margin: 0; font-size: 0.78rem; color: #f0c27a; }
</style>

<template>
  <div class="other-trial">
    <div class="trial-head">
      <div>
        <span class="trial-tag">非持久化试算</span>
        <span class="trial-sub">按客户实际配置增减端口模块、并发通道、守时模块或冗余电源，不影响库内标准价</span>
      </div>
      <el-button v-if="trialAdjs.length" size="small" @click="resetTrial">重置试算</el-button>
    </div>

    <div v-if="result" class="trial-result-bar">
      <div>
        <label>试算实际配置价（百元取整）</label>
        <strong class="trial-price">¥{{ fmtPlain(result.standard_price) }}</strong>
        <span v-if="delta !== 0" class="trial-delta" :class="delta > 0 ? 'up' : 'down'">
          {{ delta > 0 ? '+' : '' }}¥{{ fmtPlain(delta) }}
        </span>
      </div>
      <div class="trial-meta">
        <span>精确值 ¥{{ fmtPlain(result.standard_exact) }}</span>
        <span>底座 ¥{{ fmtPlain(result.base_price) }}</span>
        <span>通用 ¥{{ fmtPlain(result.generic_price) }}</span>
      </div>
    </div>

    <table class="cfg-table">
      <thead>
        <tr>
          <th>部件</th>
          <th class="num" style="width:76px">单价</th>
          <th class="num" style="width:92px">实际数量</th>
          <th class="num" style="width:92px">试算小计</th>
          <th style="width:48px"></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="ln in activeLines" :key="ln.pn">
          <td>
            <div class="ln-name">{{ ln.description }}</div>
            <div class="ln-meta">{{ ln.part_class }} · <span class="mono">{{ ln.pn }}</span></div>
          </td>
          <td class="num mono">{{ fmtPlain(ln.unit_price) }}</td>
          <td class="num">
            <input
              class="qty-input"
              type="number"
              min="0"
              step="1"
              :value="ln.qty"
              @change="onQty(ln.pn, Number(($event.target as HTMLInputElement).value))"
            />
          </td>
          <td class="num mono">{{ fmtPlain(ln.subtotal) }}</td>
          <td>
            <el-button type="danger" link size="small" @click="onRemove(ln.pn)">移除</el-button>
          </td>
        </tr>
      </tbody>
    </table>

    <div class="trial-add">
      <select v-model="addPn" class="trial-select">
        <option value="">+ 加配其它部件（CIM模块、并发通道、守时模块、冗余电源…）</option>
        <option v-for="p in parts" :key="p.pn" :value="p.pn">
          {{ p.pn }} · {{ p.description }} (¥{{ fmtPlain(p.computed_price) }})
        </option>
      </select>
      <input v-model.number="addQty" type="number" min="1" class="qty-input" style="width:68px" />
      <el-button type="primary" size="small" :disabled="!addPn" @click="onAdd">加入试算</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import axios from 'axios'

const props = defineProps<{
  deviceId: number
  apiBase: string
  basePrice?: number | null
  lines: any[]
  parts: any[]
}>()

const trialAdjs = ref<Array<{ action: string; pn: string; qty?: number }>>([])
const result = ref<any>(null)
const addPn = ref('')
const addQty = ref(1)

watch(() => props.deviceId, () => {
  trialAdjs.value = []
  result.value = null
})

const activeLines = computed(() => result.value?.bom_lines || props.lines || [])
const delta = computed(() => {
  if (!result.value || props.basePrice == null) return 0
  return (result.value.standard_price || 0) - props.basePrice
})

function fmtPlain(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return Math.round(v).toLocaleString()
}

async function runSim() {
  if (!trialAdjs.value.length) {
    result.value = null
    return
  }
  const res = await axios.post(`${props.apiBase}/api/other-pricing/devices/${props.deviceId}/simulate`, {
    adjustments: trialAdjs.value,
  })
  result.value = res.data
}

function onQty(pn: string, qty: number) {
  const idx = trialAdjs.value.findIndex(a => a.pn === pn && a.action === '改数量')
  if (idx >= 0) trialAdjs.value[idx].qty = qty
  else trialAdjs.value.push({ action: '改数量', pn, qty })
  runSim()
}

function onRemove(pn: string) {
  trialAdjs.value = trialAdjs.value.filter(a => a.pn !== pn)
  trialAdjs.value.push({ action: '移除', pn })
  runSim()
}

function onAdd() {
  if (!addPn.value) return
  trialAdjs.value.push({ action: '新增', pn: addPn.value, qty: addQty.value || 1 })
  addPn.value = ''
  addQty.value = 1
  runSim()
}

function resetTrial() {
  trialAdjs.value = []
  result.value = null
}
</script>

<style scoped>
.other-trial { display: flex; flex-direction: column; gap: 10px; }
.trial-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
.trial-tag { font-size: 11px; padding: 2px 8px; border-radius: 999px; background: rgba(16, 185, 129, 0.16); color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.35); margin-right: 8px; }
.trial-sub { font-size: 12px; color: #8fa0b8; }
.trial-result-bar { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; padding: 10px 12px; border-radius: 10px; background: #161d2a; border: 1px solid #2a3548; }
.trial-result-bar label { display: block; font-size: 11px; color: #8fa0b8; }
.trial-price { font-size: 20px; color: #38bdf8; margin-right: 8px; }
.trial-delta { font-size: 12px; padding: 2px 7px; border-radius: 6px; }
.trial-delta.up { background: rgba(248, 113, 113, 0.18); color: #fca5a5; }
.trial-delta.down { background: rgba(52, 211, 153, 0.18); color: #6ee7b7; }
.trial-meta { display: flex; gap: 12px; font-size: 12px; color: #94a3b8; font-variant-numeric: tabular-nums; }
.cfg-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.cfg-table th { text-align: left; padding: 7px 6px; color: #8fa0b8; border-bottom: 1px solid #2a3548; font-weight: 500; }
.cfg-table td { padding: 7px 6px; border-bottom: 1px solid #1e293b; vertical-align: middle; }
.num { text-align: right !important; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.ln-name { color: #e8eef8; font-weight: 500; }
.ln-meta { font-size: 11px; color: #8fa0b8; margin-top: 2px; }
.qty-input { width: 72px; height: 28px; padding: 0 8px; border-radius: 6px; border: 1px solid #3a4760; background: #0f141d; color: #f8fafc; text-align: right; font-family: monospace; }
.trial-add { display: flex; gap: 10px; align-items: center; }
.trial-select { flex: 1; height: 32px; padding: 0 10px; border-radius: 8px; border: 1px solid #2a3548; background: #161d2a; color: #e8eef8; font-size: 12px; }
</style>

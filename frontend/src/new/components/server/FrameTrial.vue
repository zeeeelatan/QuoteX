<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import api from '../../../api'
import { fmtMoney } from './serverConfig'

interface Peer {
  id: number
  model: string
  machine_class: string
  node_slots: number | null
  slot_width: number
  reference_price: number | null
}
interface FrameLine {
  id?: number
  pn?: string | null
  model?: string
  name?: string
  type?: string
  qty: number
  slot_width?: number
  unit_price: number | null
  subtotal: number | null
  basis?: string
}
export interface FrameResult {
  kind?: string
  chassis: FrameLine
  members: FrameLine[]
  modules: FrameLine[]
  external: string[]
  slots: { capacity: number | null; used: number; min_chassis: number | null }
  bays: { capacity: number | null; used: number }
  total: number
  reference_total: number | null
  confidence: string | null
  warnings: string[]
}
interface Compat {
  role: string
  peers: Peer[]
  slot_width: number | null
  module_types: string[]
  module_parts: { pn: string; type: string; name: string; price: number | null }[]
  example: FrameResult | null
}

const props = defineProps<{ deviceId: number; compat: Compat }>()

const isChassis = computed(() => props.compat.role === '机箱')
const chassisId = ref<number | null>(null)
const chassisQty = ref(1)
const members = ref<{ id: number | null; qty: number }[]>([])
const modules = ref<{ key: string; qty: number }[]>([])
const result = ref<FrameResult | null>(null)
const loading = ref(false)

const moduleOptions = computed(() => [
  ...props.compat.module_parts.map(p => ({ key: `pn:${p.pn}`, label: `${p.name}（¥${fmtMoney(p.price)}）` })),
  ...props.compat.module_types.map(t => ({ key: `type:${t}`, label: `${t}模块（推算）` })),
])
const shown = computed(() => result.value || props.compat.example)

function reset() {
  result.value = null
  chassisQty.value = 1
  const ex = props.compat.example
  if (isChassis.value) {
    chassisId.value = props.deviceId
    const seeded = (ex?.members || []).filter(m => m.id != null)
    members.value = seeded.length
      ? seeded.map(m => ({ id: m.id ?? null, qty: m.qty }))
      : [{ id: props.compat.peers[0]?.id ?? null, qty: 1 }]
  } else {
    chassisId.value = ex?.chassis.id ?? props.compat.peers[0]?.id ?? null
    members.value = [{ id: props.deviceId, qty: ex?.members[0]?.qty ?? 1 }]
  }
  modules.value = (ex?.modules || []).map(m => ({ key: m.pn ? `pn:${m.pn}` : `type:${m.type}`, qty: m.qty }))
}
watch(() => props.deviceId, reset, { immediate: true })

async function run() {
  if (!chassisId.value) return
  loading.value = true
  try {
    result.value = await api.post('/server-pricing/frames/compose', {
      chassis_id: chassisId.value,
      chassis_qty: chassisQty.value,
      members: members.value.filter(m => m.id && m.qty > 0),
      modules: modules.value.filter(m => m.qty > 0).map(m => {
        const [kind, value] = m.key.split(':')
        return kind === 'pn' ? { pn: value, qty: m.qty } : { type: value, qty: m.qty }
      }),
    })
  } finally {
    loading.value = false
  }
}

function lineName(l: FrameLine) {
  return l.model || l.name || l.pn || l.type || ''
}
</script>

<template>
  <div class="frame-trial">
    <div v-if="shown" class="frame-result">
      <div class="result-head">
        <span class="muted small">{{ result ? '整框试算' : shown.kind }}</span>
        <span class="total">
          ¥{{ fmtMoney(shown.reference_total ?? shown.total) }}
          <em v-if="shown.confidence">{{ shown.confidence }} 级</em>
          <em v-else-if="shown.reference_total == null">合计不完整</em>
        </span>
      </div>
      <div class="line">
        <span class="tag">机箱</span><span class="name">{{ shown.chassis.model }}</span>
        <span class="qty">× {{ shown.chassis.qty }}</span>
        <span class="num">{{ shown.chassis.subtotal != null ? '¥' + fmtMoney(shown.chassis.subtotal) : '—' }}</span>
      </div>
      <div v-for="m in shown.members" :key="'m' + m.id" class="line">
        <span class="tag">{{ isChassis ? '刀片 / 节点' : '本机' }}</span>
        <span class="name">{{ lineName(m) }}<small v-if="(m.slot_width || 1) > 1">（占 {{ m.slot_width }} 槽）</small></span>
        <span class="qty">× {{ m.qty }}</span>
        <span class="num">{{ m.subtotal != null ? '¥' + fmtMoney(m.subtotal) : '不计入' }}</span>
      </div>
      <div v-for="(m, i) in shown.modules" :key="'x' + i" class="line">
        <span class="tag">互联</span><span class="name" :title="m.basis">{{ lineName(m) }}</span>
        <span class="qty">× {{ m.qty }}</span>
        <span class="num">{{ m.subtotal != null ? '¥' + fmtMoney(m.subtotal) : '—' }}</span>
      </div>
      <p class="muted small">
        槽位 {{ shown.slots.used }} / {{ shown.slots.capacity ?? '未知' }}（每台机箱）
        <template v-if="shown.bays.capacity">· 互联模块位 {{ shown.bays.used }} / {{ shown.bays.capacity }}</template>
      </p>
      <p v-for="e in shown.external" :key="e" class="note-line">另需（不计入合计）：{{ e }}</p>
      <p v-for="w in shown.warnings" :key="w" class="warn-line">{{ w }}</p>
    </div>
    <p v-else class="muted small">库内没有可用的机箱，无法组合整框。</p>

    <div v-if="compat.peers.length" class="trial-form">
      <div class="form-row">
        <label>机箱</label>
        <el-select v-if="!isChassis" v-model="chassisId" size="small" class="grow">
          <el-option
            v-for="p in compat.peers"
            :key="p.id"
            :value="p.id"
            :label="`${p.model}（${p.node_slots ?? '?'} 槽，¥${fmtMoney(p.reference_price)}）`"
          />
        </el-select>
        <span v-else class="grow">本机</span>
        <el-input-number v-model="chassisQty" :min="1" :max="20" size="small" />
        <span class="muted small">台</span>
      </div>
      <div v-for="(m, i) in members" :key="'mf' + i" class="form-row">
        <label>{{ isChassis ? '刀片 / 节点' : '本机' }}</label>
        <el-select v-if="isChassis" v-model="m.id" size="small" class="grow" filterable>
          <el-option
            v-for="p in compat.peers"
            :key="p.id"
            :value="p.id"
            :label="`${p.model}（¥${fmtMoney(p.reference_price)}${p.slot_width > 1 ? '，占 ' + p.slot_width + ' 槽' : ''}）`"
          />
        </el-select>
        <span v-else class="grow">本机型号</span>
        <el-input-number v-model="m.qty" :min="0" :max="200" size="small" />
        <el-button v-if="isChassis && members.length > 1" size="small" link type="danger" @click="members.splice(i, 1)">删除</el-button>
      </div>
      <div v-for="(m, i) in modules" :key="'xf' + i" class="form-row">
        <label>互联模块</label>
        <el-select v-model="m.key" size="small" class="grow">
          <el-option v-for="o in moduleOptions" :key="o.key" :value="o.key" :label="o.label" />
        </el-select>
        <el-input-number v-model="m.qty" :min="0" :max="16" size="small" />
        <el-button size="small" link type="danger" @click="modules.splice(i, 1)">删除</el-button>
      </div>
      <div class="actions">
        <el-button v-if="isChassis" size="small" @click="members.push({ id: compat.peers[0]?.id ?? null, qty: 1 })">添加刀片 / 节点</el-button>
        <el-button size="small" @click="modules.push({ key: moduleOptions[0]?.key || 'type:以太网交换', qty: 2 })">添加互联模块</el-button>
        <el-button size="small" @click="reset">恢复示例</el-button>
        <el-button size="small" type="primary" :loading="loading" @click="run">整框试算</el-button>
      </div>
      <p class="muted small">只试算不保存。互联模块未采到家族部件前按机箱价比例推算（D 级）。</p>
    </div>
  </div>
</template>

<style scoped>
.frame-trial { display: flex; flex-direction: column; gap: 0.7rem; }
.frame-trial :deep(.el-input__wrapper),
.frame-trial :deep(.el-select__wrapper),
.frame-trial :deep(.el-input-number__decrease),
.frame-trial :deep(.el-input-number__increase) {
  background: var(--panel-2); box-shadow: 0 0 0 1px var(--line) inset; color: var(--text);
}
.frame-trial :deep(.el-select__selected-item),
.frame-trial :deep(.el-input__inner) { color: var(--text); }
.frame-trial :deep(.el-button:not(.el-button--primary):not(.is-link)) {
  background: var(--panel-2); border-color: var(--line); color: var(--text);
}
.frame-result {
  display: flex; flex-direction: column; gap: 0.35rem;
  padding: 0.75rem; border-radius: 10px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.02);
}
.result-head { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
.total { font-size: 1.1rem; font-family: "Space Grotesk", sans-serif; font-variant-numeric: tabular-nums; }
.total em { font-style: normal; font-size: 0.72rem; color: var(--muted); margin-left: 0.4rem; }
.line {
  display: grid; grid-template-columns: auto 1fr auto auto; gap: 0.6rem; align-items: center;
  font-size: 0.8rem; padding: 0.3rem 0.5rem; border-radius: 8px; background: var(--panel-2);
}
.name { min-width: 0; overflow-wrap: anywhere; }
.name small { color: var(--muted); }
.qty { color: var(--muted); font-variant-numeric: tabular-nums; }
.num { font-variant-numeric: tabular-nums; text-align: right; min-width: 6rem; }
.tag {
  font-size: 0.7rem; padding: 1px 7px; border-radius: 999px;
  background: rgba(47, 111, 237, 0.2); color: #9cbcff; white-space: nowrap;
}
.trial-form { display: flex; flex-direction: column; gap: 0.45rem; }
.form-row { display: flex; align-items: center; gap: 12px; font-size: 0.8rem; }
.form-row label { width: 5.5rem; color: var(--muted); flex-shrink: 0; }
.grow { flex: 1; min-width: 0; }
.actions { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.muted { color: var(--muted); }
.small { font-size: 0.78rem; margin: 0; }
.note-line { margin: 0; font-size: 0.76rem; color: var(--muted); }
.warn-line { margin: 0; font-size: 0.78rem; color: #f0c27a; }
</style>

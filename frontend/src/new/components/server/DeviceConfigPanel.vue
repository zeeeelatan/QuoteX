<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../../../api'
import AdjustmentDialog from './AdjustmentDialog.vue'
import QuoteTrial from './QuoteTrial.vue'
import {
  adjustSummary, fmtDelta, fmtMoney, fmtQty,
  type AdjustmentDraft, type AdjustmentItem, type ConfigLine, type PartOption,
} from './serverConfig'

const props = defineProps<{ deviceId: number }>()
const emit = defineEmits<{ (e: 'changed'): void }>()

interface DeviceConfig {
  configuration_note?: string
  config_type_id: string | null
  brand_coefficient: number | null
  adjust_price: number
  adjust_full_price: number
  adjustments: AdjustmentItem[]
  config_lines: ConfigLine[]
}

const config = ref<DeviceConfig | null>(null)
const parts = ref<PartOption[]>([])
const loading = ref(false)
const saving = ref(false)
const dialogVisible = ref(false)
const editing = ref<AdjustmentItem | null>(null)

const lines = computed(() => config.value?.config_lines || [])
const items = computed(() => config.value?.adjustments || [])
const initial = computed<AdjustmentDraft | null>(() => editing.value && {
  action: editing.value.action,
  pn: editing.value.pn || '',
  new_pn: editing.value.new_pn || '',
  qty: editing.value.qty ?? null,
  reason: editing.value.reason || '',
  operator: editing.value.operator || '',
})

async function load() {
  loading.value = true
  try {
    const [cfg, partRows] = await Promise.all([
      api.get(`/server-pricing/devices/${props.deviceId}/config`),
      parts.value.length ? Promise.resolve(parts.value) : api.get('/server-pricing/parts'),
    ])
    config.value = cfg as unknown as DeviceConfig
    parts.value = (partRows as unknown as PartOption[]).filter(p => p.pn && p.computed != null)
  } finally {
    loading.value = false
  }
}

watch(() => props.deviceId, load, { immediate: true })

function openDialog(item: AdjustmentItem | null) {
  editing.value = item
  dialogVisible.value = true
}

function reportImpact(res: { warnings?: string[]; impact?: { total_delta: number } }, verb: string) {
  const delta = res.impact?.total_delta || 0
  ElMessage.success(`${verb}，修正后整机价 ${delta ? fmtDelta(delta) : '不变'}`)
  for (const w of res.warnings || []) ElMessage({ type: 'warning', message: w, duration: 6000 })
}

async function save(draft: AdjustmentDraft) {
  const base = `/server-pricing/devices/${props.deviceId}/adjustments`
  saving.value = true
  try {
    const res = editing.value?.id
      ? await api.put(`${base}/${editing.value.id}`, draft)
      : await api.post(base, draft)
    dialogVisible.value = false
    reportImpact(res as any, '已保存')
    await load()
    emit('changed')
  } catch {
    // 校验失败信息由全局拦截器提示，弹窗保持打开以便修改
  } finally {
    saving.value = false
  }
}

async function remove(item: AdjustmentItem) {
  try {
    await ElMessageBox.confirm(`删除型号调整「${adjustSummary(item)}」？`, '删除确认', { type: 'warning' })
  } catch {
    return
  }
  const res = await api.delete(`/server-pricing/devices/${props.deviceId}/adjustments/${item.id}`)
  reportImpact(res as any, '已删除')
  await load()
  emit('changed')
}

const lineState = (l: ConfigLine) => (l.change ? `chg-${l.change}` : '')
</script>

<template>
  <div class="config-panel">
    <div v-if="loading && !config" class="muted small">加载型号配置…</div>
    <template v-else-if="config">
      <div class="meta-row">
        <div class="meta">
          <span class="cfg-id">{{ config.config_type_id || '无配置类型' }}</span>
          <span v-if="items.length" class="muted small">
            型号调整 {{ fmtDelta(config.adjust_price) }}（满配 {{ fmtDelta(config.adjust_full_price) }}）
          </span>
          <span v-else class="muted small">沿用配置类型的标准配置</span>
        </div>
        <div class="actions">
          <el-button size="small" type="primary" @click="openDialog(null)">新增型号调整</el-button>
        </div>
      </div>

      <p v-if="config.configuration_note" class="muted small">{{ config.configuration_note }}</p>
      <table class="line-table">
        <thead>
          <tr><th>部件</th><th>规则</th><th class="num">标准</th><th class="num">型号</th><th class="num">满配</th><th class="num">单价</th><th class="num">小计</th></tr>
        </thead>
        <tbody>
          <tr v-for="l in lines" :key="l.kind + l.pn" :class="lineState(l)">
            <td>
              <div class="part-name">
                {{ l.description || l.pn }}
                <span v-if="l.change" class="chg-tag">{{ l.change }}</span>
              </div>
              <div class="part-pn">
                {{ l.part_class }} · {{ l.pn }}
                <template v-if="l.std_pn && l.std_pn !== l.pn">（标准 {{ l.std_pn }}）</template>
              </div>
            </td>
            <td class="rule">{{ l.rule || '—' }}</td>
            <td class="num">{{ fmtQty(l.std_qty) }}</td>
            <td class="num strong">{{ fmtQty(l.qty) }}</td>
            <td class="num">{{ fmtQty(l.full_qty) }}</td>
            <td class="num">{{ fmtMoney(l.unit_price) }}</td>
            <td class="num">{{ fmtMoney(l.subtotal) }}</td>
          </tr>
        </tbody>
      </table>
      <p class="muted small">
        小计未乘品牌系数；品牌系数 {{ config.brand_coefficient ?? '—' }} 只乘国内价 CPU 与底座，合计见上方价格构成。
      </p>

      <div v-if="items.length" class="adjust-list">
        <div v-for="it in items" :key="it.id ?? adjustSummary(it)" class="adjust-row" :class="{ invalid: it.error }">
          <span class="tag">{{ it.action }}</span>
          <div class="adjust-body">
            <div>{{ adjustSummary(it) }}</div>
            <div class="muted small">{{ it.reason }}<template v-if="it.operator"> · {{ it.operator }}</template></div>
            <div v-if="it.error" class="warn small">失效：{{ it.error }}</div>
          </div>
          <span class="num delta">{{ fmtDelta(it.delta) }}</span>
          <div class="actions">
            <el-button size="small" link type="primary" @click="openDialog(it)">编辑</el-button>
            <el-button size="small" link type="danger" @click="remove(it)">删除</el-button>
          </div>
        </div>
      </div>

      <h5>报价试算（实际配置）</h5>
      <QuoteTrial :device-id="deviceId" :lines="lines" :parts="parts" />
    </template>

    <AdjustmentDialog
      v-model="dialogVisible"
      layer="型号"
      :lines="lines"
      :parts="parts"
      :initial="initial"
      :saving="saving"
      @submit="save"
    />
  </div>
</template>

<style scoped>
.config-panel { display: flex; flex-direction: column; gap: 0.65rem; }
.actions { display: flex; gap: 12px; align-items: center; }
.muted { color: var(--muted); }
.small { font-size: 0.76rem; margin: 0; }
.warn { color: #f0c27a; }
.meta-row { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.meta { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
.cfg-id {
  font-family: "Space Grotesk", monospace; font-size: 0.8rem; padding: 2px 8px; border-radius: 6px;
  background: rgba(47, 111, 237, 0.16); border: 1px solid rgba(47, 111, 237, 0.4); color: #cfe0ff;
}
.line-table { width: 100%; border-collapse: collapse; font-size: 0.78rem; }
.line-table th {
  text-align: left; font-weight: 500; color: var(--muted); padding: 0.35rem 0.4rem; border-bottom: 1px solid var(--line);
}
.line-table td { padding: 0.4rem; border-bottom: 1px solid rgba(255, 255, 255, 0.04); vertical-align: top; }
.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.strong { font-weight: 600; color: #fff; }
.rule { color: var(--muted); white-space: nowrap; }
.part-name { display: flex; align-items: center; gap: 0.4rem; }
.part-pn { color: var(--muted); font-size: 0.72rem; margin-top: 1px; }
.chg-tag {
  font-size: 0.66rem; padding: 0 6px; border-radius: 999px; background: rgba(201, 133, 26, 0.22); color: #f0c27a;
}
tr.chg-新增 .chg-tag { background: rgba(31, 157, 106, 0.22); color: #5fd3a1; }
tr.chg-移除 td { opacity: 0.55; }
tr.chg-移除 .part-name { text-decoration: line-through; }
.adjust-list { display: flex; flex-direction: column; gap: 0.4rem; }
.adjust-row {
  display: flex; align-items: center; gap: 0.6rem; font-size: 0.8rem;
  padding: 0.45rem 0.6rem; border-radius: 8px; background: var(--panel-2); border: 1px solid transparent;
}
.adjust-row.invalid { border-color: rgba(240, 194, 122, 0.5); }
.adjust-body { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.delta { min-width: 64px; }
.tag {
  font-size: 0.7rem; padding: 1px 7px; border-radius: 999px;
  background: rgba(47, 111, 237, 0.2); color: #9cbcff; white-space: nowrap;
}
h5 { margin: 0.5rem 0 0; font-size: 0.78rem; color: #9cbcff; font-weight: 600; letter-spacing: 0.06em; }
</style>

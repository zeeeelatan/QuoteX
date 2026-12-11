<template>
  <div class="trial-box">
    <template v-if="inStandalonePricing">
      <div class="trial-head">
        <span class="trial-hint">按客户实际物理核数 / CPU路数 / 实例数 / 容量TB / 受管网元 / 并发用户试算（仅本次测算，不回写产品库）</span>
        <el-button size="small" type="primary" plain @click="addRow">添加授权试算项</el-button>
      </div>

      <div v-if="drafts.length" class="draft-list">
        <div v-for="(d, idx) in drafts" :key="idx" class="draft-row">
          <el-select v-model="d.action" size="small" style="width: 105px">
            <el-option label="改包数量" value="set_qty" />
            <el-option label="加选件包" value="add" />
            <el-option label="移除组件" value="remove" />
          </el-select>
          <el-select v-model="d.pn" size="small" filterable placeholder="选择授权包/支持单元" style="flex: 1">
            <el-option
              v-for="p in parts"
              :key="p.pn"
              :label="`${p.pn} · ${p.description} (¥${p.unit_price}/${p.metric_unit || '包'})`"
              :value="p.pn"
            />
          </el-select>
          <el-input-number v-if="d.action !== 'remove'" v-model="d.qty" size="small" :min="0" :max="500" style="width: 105px" />
          <el-button size="small" type="danger" link @click="removeRow(idx)">删除</el-button>
        </div>
        <div class="trial-actions">
          <el-button size="small" type="primary" :loading="loading" @click="runTrial">立即试算</el-button>
          <el-button size="small" @click="resetTrial">清空试算</el-button>
        </div>
      </div>

      <div v-if="result" class="trial-result">
        <div class="res-card">
          <label>试算软件基准原值（百元取整）</label>
          <strong>¥{{ fmt(result.standard_price) }}</strong>
          <span class="delta" :class="{ up: delta > 0, down: delta < 0 }">
            较标准起配 {{ delta >= 0 ? '+' : '' }}¥{{ fmt(delta) }}
          </span>
          <span v-if="result.est_annual_maint != null" class="maint-est">
            折算典型年维保(8%×1.06)：约 ¥{{ fmt(result.est_annual_maint) }}/年
          </span>
        </div>
      </div>
    </template>
    <div v-else class="non-standalone-hint">
      —（当前软件随终端/网安硬件附带或属物理硬件一体机，请前往对应硬件设备库进行整机报价试算）
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const props = defineProps<{
  deviceId: number
  apiBase: string
  inStandalonePricing?: boolean
  defaultPartPn?: string
  parts: Array<{ pn: string; description: string; unit_price: number; metric_unit?: string }>
  modelStandardPrice?: number | null
}>()

const drafts = ref<Array<{ action: string; pn: string; qty: number }>>([])
const loading = ref(false)
const result = ref<any>(null)

watch(() => props.deviceId, () => {
  drafts.value = []
  result.value = null
})

const delta = computed(() => {
  if (!result.value || result.value.standard_price == null || props.modelStandardPrice == null) return 0
  return result.value.standard_price - props.modelStandardPrice
})

const fmt = (n: number | null | undefined) => n == null ? '—' : Math.round(n).toLocaleString('zh-CN')
const addRow = () => drafts.value.push({
  action: 'set_qty',
  pn: props.defaultPartPn || props.parts[0]?.pn || '',
  qty: 2,
})
const removeRow = (i: number) => drafts.value.splice(i, 1)
const resetTrial = () => { drafts.value = []; result.value = null }

async function runTrial() {
  loading.value = true
  try {
    const { data } = await axios.post(`${props.apiBase}/api/software-pricing/devices/${props.deviceId}/simulate`, {
      adjustments: drafts.value.map(d => ({ ...d, reason: '前端实际规模试算' })),
    })
    result.value = data
  } catch (e: any) {
    ElMessage.error(`试算失败: ${e?.response?.data?.detail || e.message}`)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.trial-box { display: flex; flex-direction: column; gap: 10px; }
.trial-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.trial-hint { font-size: 0.76rem; color: var(--muted); }
.draft-list { display: flex; flex-direction: column; gap: 8px; }
.draft-row { display: flex; gap: 8px; align-items: center; }
.trial-actions { display: flex; gap: 12px; }
.trial-result { padding: 10px 12px; border-radius: 8px; background: rgba(47, 111, 237, 0.12); border: 1px solid rgba(47, 111, 237, 0.35); }
.res-card { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
.res-card label { font-size: 0.76rem; color: var(--muted); }
.res-card strong { font-size: 1.05rem; color: #fff; }
.delta { font-size: 0.78rem; color: #94a3b8; }
.delta.up { color: #f59e0b; }
.delta.down { color: #10b981; }
.maint-est { font-size: 0.76rem; color: #38bdf8; margin-left: auto; }
.non-standalone-hint { font-size: 0.78rem; color: var(--muted); padding: 4px 0; }
</style>

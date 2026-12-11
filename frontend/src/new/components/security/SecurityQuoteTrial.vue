<template>
  <div class="trial-box">
    <div class="trial-head">
      <span class="trial-hint">按客户实际配置试算（仅本次测算，不回写型号库）</span>
      <el-button size="small" type="primary" plain @click="addRow">添加试算调整</el-button>
    </div>

    <div v-if="drafts.length" class="draft-list">
      <div v-for="(d, idx) in drafts" :key="idx" class="draft-row">
        <el-select v-model="d.action" size="small" style="width: 90px">
          <el-option label="改数量" value="set_qty" />
          <el-option label="新增" value="add" />
          <el-option label="移除" value="remove" />
        </el-select>
        <el-select v-model="d.pn" size="small" filterable placeholder="选择部件" style="flex: 1">
          <el-option v-for="p in parts" :key="p.pn" :label="`${p.pn} · ${p.description} (¥${p.unit_price})`" :value="p.pn" />
        </el-select>
        <el-input-number v-if="d.action !== 'remove'" v-model="d.qty" size="small" :min="0" :max="200" style="width: 100px" />
        <el-button size="small" type="danger" link @click="removeRow(idx)">删除</el-button>
      </div>
      <div class="trial-actions">
        <el-button size="small" type="primary" :loading="loading" @click="runTrial">立即试算</el-button>
        <el-button size="small" @click="resetTrial">清空试算</el-button>
      </div>
    </div>

    <div v-if="result" class="trial-result">
      <div class="res-card">
        <label>试算整机价（百元取整）</label>
        <strong>¥{{ fmt(result.standard_price) }}</strong>
        <span class="delta" :class="{ up: delta > 0, down: delta < 0 }">
          较标准配置 {{ delta >= 0 ? '+' : '' }}¥{{ fmt(delta) }}
        </span>
      </div>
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
  parts: Array<{ pn: string; description: string; unit_price: number }>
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
const addRow = () => drafts.value.push({ action: 'set_qty', pn: props.parts[0]?.pn || '', qty: 1 })
const removeRow = (i: number) => drafts.value.splice(i, 1)
const resetTrial = () => { drafts.value = []; result.value = null }

async function runTrial() {
  loading.value = true
  try {
    const { data } = await axios.post(`${props.apiBase}/api/security-pricing/devices/${props.deviceId}/simulate`, {
      adjustments: drafts.value.map(d => ({ ...d, reason: '前端试算' })),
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
.trial-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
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
</style>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import axios from 'axios'
import StorageAdjustmentDialog from './StorageAdjustmentDialog.vue'
import StorageQuoteTrial from './StorageQuoteTrial.vue'
import {
  adjustSummary, fmtMoney, fmtQty, lineChange,
  type AdjustmentDraft, type StorageAdjustment, type StorageBomLine, type StoragePartOption,
} from './storageConfig'

const props = defineProps<{
  deviceId: number
  apiBase: string
  templateId?: string | null
  brandCoef?: number | null
  controllerMax?: number | null
  standardPrice?: number | null
  standardExact?: number | null
  lines: StorageBomLine[]
  adjustments: StorageAdjustment[]
  parts: StoragePartOption[]
}>()
const emit = defineEmits<{ (e: 'changed'): void }>()

const saving = ref(false)
const dialogVisible = ref(false)
const editing = ref<StorageAdjustment | null>(null)

const items = computed(() => props.adjustments || [])
const initial = computed<AdjustmentDraft | null>(() => editing.value && {
  action: editing.value.action,
  pn: editing.value.pn || '',
  new_pn: editing.value.new_pn || '',
  qty: editing.value.qty ?? null,
  reason: editing.value.reason || '',
  operator: editing.value.operator || '',
})

function openDialog(item: StorageAdjustment | null) {
  editing.value = item
  dialogVisible.value = true
}

async function save(draft: AdjustmentDraft) {
  saving.value = true
  try {
    if (editing.value?.id) {
      await axios.put(`${props.apiBase}/api/storage-pricing/adjustments/${editing.value.id}`, draft)
    } else {
      await axios.post(`${props.apiBase}/api/storage-pricing/devices/${props.deviceId}/adjustments`, draft)
    }
    dialogVisible.value = false
    ElMessage.success('已保存型号默认调整')
    emit('changed')
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  } finally {
    saving.value = false
  }
}

async function remove(item: StorageAdjustment) {
  if (!item.id) return
  try {
    await ElMessageBox.confirm(`删除型号调整「${adjustSummary(item)}」？`, '删除确认', { type: 'warning' })
  } catch {
    return
  }
  await axios.delete(`${props.apiBase}/api/storage-pricing/adjustments/${item.id}`)
  ElMessage.success('已撤销调整')
  emit('changed')
}

const lineState = (l: StorageBomLine) => {
  const chg = lineChange(l)
  return chg ? `chg-${chg}` : ''
}
</script>

<template>
  <div class="config-panel">
    <div class="meta-row">
      <div class="meta">
        <span class="cfg-id">{{ templateId || '无配置模板' }}</span>
        <span v-if="items.length" class="muted small">已含 {{ items.length }} 项型号调整</span>
        <span v-else class="muted small">沿用配置型的标准配置</span>
      </div>
      <div class="actions">
        <el-button size="small" type="primary" @click="openDialog(null)">新增型号调整</el-button>
      </div>
    </div>

    <table class="line-table">
      <thead>
        <tr>
          <th>部件</th>
          <th>规则</th>
          <th class="num">标准</th>
          <th class="num">型号</th>
          <th class="num">满配</th>
          <th class="num">单价</th>
          <th class="num">小计</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="l in lines" :key="l.pn" :class="lineState(l)">
          <td>
            <div class="part-name">
              {{ l.description || l.pn }}
              <span v-if="lineChange(l)" class="chg-tag">{{ lineChange(l) }}</span>
            </div>
            <div class="part-pn">
              {{ l.part_class }} · {{ l.pn }}
              <template v-if="l.std_pn && l.std_pn !== l.pn">（标准 {{ l.std_pn }}）</template>
              <span class="coef-pill" :class="l.apply_brand_coef ? 'base' : 'gen'">
                {{ l.apply_brand_coef ? `底座×${l.brand_coef}` : '通用×1.0' }}
              </span>
            </div>
          </td>
          <td class="rule">{{ l.sizing_rule || (l.is_scalable ? '可扩展' : '—') }}</td>
          <td class="num">{{ fmtQty(l.std_qty ?? l.qty) }}</td>
          <td class="num strong">{{ fmtQty(l.qty) }}</td>
          <td class="num" :class="{ diff: l.full_qty !== l.qty }">{{ fmtQty(l.full_qty) }}</td>
          <td class="num">{{ l.unit_price == null ? '—' : fmtMoney(l.unit_price) }}</td>
          <td class="num">{{ l.subtotal == null ? '—' : fmtMoney(l.subtotal) }}</td>
        </tr>
      </tbody>
    </table>
    <p class="muted small">
      小计已按部件属性计算品牌系数（核心底座 / 控制框 / 控制器模块 ×{{ brandCoef ?? '—' }}，缓存 / 硬盘 / 光模块 / 软件许可 ×1.0）；标配与满配参考价按百元取整，合计见上方价格构成。
    </p>

    <div v-if="items.length" class="adjust-list">
      <div v-for="it in items" :key="it.id ?? adjustSummary(it)" class="adjust-row">
        <span class="tag">{{ it.action }}</span>
        <div class="adjust-body">
          <div>{{ adjustSummary(it) }}</div>
          <div class="muted small">{{ it.reason }}<template v-if="it.operator"> · {{ it.operator }}</template></div>
        </div>
        <div class="actions">
          <el-button size="small" link type="primary" @click="openDialog(it)">编辑</el-button>
          <el-button size="small" link type="danger" @click="remove(it)">删除</el-button>
        </div>
      </div>
    </div>

    <h5>报价试算（实际配置）</h5>
    <StorageQuoteTrial
      :device-id="deviceId"
      :api-base="apiBase"
      :lines="lines"
      :parts="parts"
      :brand-coef="brandCoef"
      :controller-max="controllerMax"
      :model-standard-price="standardPrice"
      :model-standard-exact="standardExact"
    />

    <StorageAdjustmentDialog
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
.diff { color: #7ea2ff; font-weight: 600; }
.rule { color: var(--muted); white-space: nowrap; }
.part-name { display: flex; align-items: center; gap: 0.4rem; flex-wrap: wrap; }
.part-pn { color: var(--muted); font-size: 0.72rem; margin-top: 1px; display: flex; align-items: center; gap: 0.35rem; flex-wrap: wrap; }
.chg-tag {
  font-size: 0.66rem; padding: 0 6px; border-radius: 999px; background: rgba(201, 133, 26, 0.22); color: #f0c27a;
}
tr.chg-新增 .chg-tag { background: rgba(31, 157, 106, 0.22); color: #5fd3a1; }
tr.chg-移除 td { opacity: 0.55; }
tr.chg-移除 .part-name { text-decoration: line-through; }
.coef-pill { padding: 1px 6px; border-radius: 4px; font-size: 0.66rem; }
.coef-pill.base { background: rgba(47, 111, 237, 0.2); color: #9cbcff; }
.coef-pill.gen { background: rgba(255, 255, 255, 0.04); color: #8fa0b8; }
.adjust-list { display: flex; flex-direction: column; gap: 0.4rem; }
.adjust-row {
  display: flex; align-items: center; gap: 0.6rem; font-size: 0.8rem;
  padding: 0.45rem 0.6rem; border-radius: 8px; background: var(--panel-2); border: 1px solid transparent;
}
.adjust-body { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.tag {
  font-size: 0.7rem; padding: 1px 7px; border-radius: 999px;
  background: rgba(47, 111, 237, 0.2); color: #9cbcff; white-space: nowrap;
}
h5 { margin: 0.5rem 0 0; font-size: 0.78rem; color: #9cbcff; font-weight: 600; letter-spacing: 0.06em; }
</style>

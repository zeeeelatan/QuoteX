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

interface DeviceBomDraftRow {
  pn: string
  qty: number
  full_qty: number
  is_scalable: boolean
  note: string
}

const props = defineProps<{
  deviceId: number
  apiBase: string
  templateId?: string | null
  bomSource?: string | null
  deviceBom?: Array<{ id?: number; pn: string; qty: number; full_qty?: number | null; is_scalable?: boolean; note?: string }>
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
const bomDialogVisible = ref(false)
const bomSaving = ref(false)
const bomDraft = ref<DeviceBomDraftRow[]>([])

const isOwnBom = computed(() => props.bomSource === 'device_bom')

async function initOwnBomFromTemplate() {
  try {
    await ElMessageBox.confirm(
      '将当前模板配置拷贝为该型号的自有标准/满配 BOM？拷贝后该型号不再受模板修改自动覆盖。',
      '拷贝为型号自有 BOM',
      { type: 'info' },
    )
  } catch {
    return
  }
  bomSaving.value = true
  try {
    await axios.post(`${props.apiBase}/api/storage-pricing/devices/${props.deviceId}/bom/init-from-template`)
    ElMessage.success('已生成型号自有 BOM，可随时按该机型硬件编辑')
    emit('changed')
  } catch (e: any) {
    ElMessage.error(`初始化失败: ${e?.response?.data?.detail || e.message}`)
  } finally {
    bomSaving.value = false
  }
}

function openBomEditor() {
  const src = (props.deviceBom && props.deviceBom.length)
    ? props.deviceBom
    : (props.lines || []).map(l => ({
        pn: l.pn,
        qty: l.qty,
        full_qty: l.full_qty,
        is_scalable: !!l.is_scalable,
        note: l.sizing_rule || '',
      }))
  bomDraft.value = src.map(r => ({
    pn: r.pn,
    qty: Number(r.qty ?? 1),
    full_qty: Number(r.full_qty ?? r.qty ?? 1),
    is_scalable: !!r.is_scalable,
    note: r.note || '',
  }))
  bomDialogVisible.value = true
}

function addBomDraftRow() {
  bomDraft.value.push({ pn: '', qty: 1, full_qty: 1, is_scalable: false, note: '' })
}

function removeBomDraftRow(idx: number) {
  bomDraft.value.splice(idx, 1)
}

async function saveOwnBom() {
  const validRows = bomDraft.value.filter(r => r.pn)
  if (!validRows.length) {
    ElMessage.warning('请至少选择 1 个部件 PN')
    return
  }
  bomSaving.value = true
  try {
    await axios.put(`${props.apiBase}/api/storage-pricing/devices/${props.deviceId}/bom`, {
      rows: validRows,
    })
    bomDialogVisible.value = false
    ElMessage.success('已保存型号自有标准/满配 BOM')
    emit('changed')
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  } finally {
    bomSaving.value = false
  }
}

async function clearOwnBom() {
  try {
    await ElMessageBox.confirm('清空该型号的自有 BOM 并恢复沿用标准配置模板？', '恢复模板兜底', { type: 'warning' })
  } catch {
    return
  }
  bomSaving.value = true
  try {
    await axios.delete(`${props.apiBase}/api/storage-pricing/devices/${props.deviceId}/bom`)
    ElMessage.success('已恢复沿用模板配置')
    emit('changed')
  } catch (e: any) {
    ElMessage.error(`操作失败: ${e?.response?.data?.detail || e.message}`)
  } finally {
    bomSaving.value = false
  }
}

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
        <span v-if="isOwnBom" class="own-bom-pill">型号自有 BOM（独立于模板）</span>
        <span v-else-if="items.length" class="muted small">已含 {{ items.length }} 项型号调整</span>
        <span v-else class="muted small">沿用配置模板兜底</span>
      </div>
      <div class="actions">
        <el-button v-if="!isOwnBom" size="small" type="warning" :loading="bomSaving" @click="initOwnBomFromTemplate">拷贝为型号自有BOM</el-button>
        <el-button v-if="isOwnBom" size="small" type="primary" :loading="bomSaving" @click="openBomEditor">编辑型号BOM</el-button>
        <el-button v-if="isOwnBom" size="small" type="danger" plain :loading="bomSaving" @click="clearOwnBom">恢复模板兜底</el-button>
        <el-button size="small" type="primary" plain @click="openDialog(null)">新增型号调整</el-button>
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

    <el-dialog v-model="bomDialogVisible" title="编辑型号自有标准/满配 BOM（独立于模板）" width="760px" append-to-body>
      <div class="bom-editor-list">
        <div v-for="(row, idx) in bomDraft" :key="idx" class="bom-editor-row">
          <el-select v-model="row.pn" filterable placeholder="选择部件 PN" style="flex: 2.2;">
            <el-option
              v-for="p in parts"
              :key="p.pn"
              :label="`${p.pn} · ${p.description || p.part_class}`"
              :value="p.pn"
            />
          </el-select>
          <el-input-number v-model="row.qty" :min="0" :max="999" size="small" controls-position="right" style="width: 90px;" />
          <el-input-number v-model="row.full_qty" :min="0" :max="999" size="small" controls-position="right" style="width: 90px;" />
          <el-input v-model="row.note" size="small" placeholder="规格/配置依据说明" style="flex: 1.4;" />
          <el-button size="small" type="danger" link @click="removeBomDraftRow(idx)">删除</el-button>
        </div>
        <div class="bom-editor-actions">
          <el-button size="small" type="primary" plain @click="addBomDraftRow">+ 添加部件行</el-button>
          <span class="muted small">左列数字为「标配数量」，右列数字为「满配数量」；保存后按共用部件库实时重算。</span>
        </div>
      </div>
      <template #footer>
        <div class="actions" style="justify-content: flex-end;">
          <el-button @click="bomDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="bomSaving" @click="saveOwnBom">保存型号 BOM</el-button>
        </div>
      </template>
    </el-dialog>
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
.own-bom-pill {
  font-size: 0.72rem; padding: 2px 8px; border-radius: 999px;
  background: rgba(31, 157, 106, 0.18); border: 1px solid rgba(31, 157, 106, 0.45); color: #6ee7b7;
}
.bom-editor-list { display: flex; flex-direction: column; gap: 10px; }
.bom-editor-row { display: flex; gap: 8px; align-items: center; }
.bom-editor-actions { display: flex; gap: 12px; align-items: center; margin-top: 4px; }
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

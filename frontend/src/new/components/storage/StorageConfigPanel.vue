<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import axios from 'axios'
import {
  fmtDelta, fmtMoney, fmtQty, groupForClass, partsForGroup, moneyOrDash,
  type StorageConfiguratorView, type StorageOptionGroupDef, type StoragePartOption,
} from './storageConfig'

interface OptionDraftRow {
  option_group: string
  pn: string
  is_default: boolean
  default_qty: number
  max_qty: number
  note: string
}

const props = defineProps<{
  deviceId: number
  apiBase: string
  configurator: StorageConfiguratorView | null
  optionGroups: StorageOptionGroupDef[]
  parts: StoragePartOption[]
  templateId?: string | null
}>()
const emit = defineEmits<{ (e: 'changed'): void }>()

const saving = ref(false)
const dialogVisible = ref(false)
const draft = ref<OptionDraftRow[]>([])

const view = computed(() => props.configurator)
const hasOptions = computed(() => !!view.value?.has_options)
const incomplete = computed(() => hasOptions.value && view.value?.bom_complete === false)
const groupDefs = computed(() => new Map(props.optionGroups.map(g => [g.name, g])))
const partByPn = computed(() => new Map(props.parts.map(p => [p.pn, p])))

function errMsg(e: any) {
  return e?.response?.data?.detail || e?.message || '未知错误'
}

function openEditor() {
  draft.value = (view.value?.groups || []).flatMap(g => g.options.map(o => ({
    option_group: g.group,
    pn: o.pn,
    is_default: o.is_default,
    default_qty: Number(o.default_qty ?? 0),
    max_qty: Number(o.max_qty ?? o.default_qty ?? 0),
    note: o.note || '',
  })))
  if (!draft.value.length) addRow()
  dialogVisible.value = true
}

function addRow() {
  draft.value.push({ option_group: '', pn: '', is_default: true, default_qty: 1, max_qty: 1, note: '' })
}

function removeRow(idx: number) {
  draft.value.splice(idx, 1)
}

function rowParts(row: OptionDraftRow) {
  const list = partsForGroup(props.parts, groupDefs.value.get(row.option_group))
  const cur = row.pn && partByPn.value.get(row.pn)
  return cur && !list.includes(cur) ? [cur, ...list] : list
}

function onPickPart(row: OptionDraftRow) {
  if (row.option_group) return
  const g = groupForClass(props.optionGroups, partByPn.value.get(row.pn)?.part_class)
  if (g) row.option_group = g.name
}

function onDefaultToggle(row: OptionDraftRow) {
  const g = groupDefs.value.get(row.option_group)
  if (!row.is_default || g?.select_type !== '单选') return
  draft.value.forEach(r => {
    if (r !== row && r.option_group === row.option_group) r.is_default = false
  })
}

async function saveOptions() {
  const rows = draft.value.filter(r => r.pn)
  if (!rows.length) {
    ElMessage.warning('请至少添加 1 个可选件')
    return
  }
  saving.value = true
  try {
    await axios.put(`${props.apiBase}/api/storage-pricing/devices/${props.deviceId}/options`, {
      options: rows.map((r, i) => ({ ...r, sort_order: i + 1 })),
    })
    dialogVisible.value = false
    ElMessage.success('已保存型号配置器')
    emit('changed')
  } catch (e: any) {
    ElMessage.error(`保存失败：${errMsg(e)}`)
  } finally {
    saving.value = false
  }
}

async function clearOptions() {
  try {
    await ElMessageBox.confirm('清空该型号的配置器？清空后整单按标准配置模板计价。', '清空配置器', { type: 'warning' })
  } catch {
    return
  }
  saving.value = true
  try {
    await axios.delete(`${props.apiBase}/api/storage-pricing/devices/${props.deviceId}/options`)
    ElMessage.success('已清空配置器，改按模板兜底')
    emit('changed')
  } catch (e: any) {
    ElMessage.error(`操作失败：${errMsg(e)}`)
  } finally {
    saving.value = false
  }
}

async function markComplete() {
  try {
    await ElMessageBox.confirm('确认该型号配置器已配齐？标记后整单按配置器计价，不再走模板。', '标为已配齐', { type: 'warning' })
  } catch {
    return
  }
  saving.value = true
  try {
    await axios.put(`${props.apiBase}/api/storage-pricing/devices/${props.deviceId}`, { bom_complete: true })
    ElMessage.success('已标为已配齐，改按配置器计价')
    emit('changed')
  } catch (e: any) {
    ElMessage.error(`操作失败：${errMsg(e)}`)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="config-panel">
    <div class="meta-row">
      <div class="meta">
        <span v-if="view?.in_use" class="ok-pill">已配齐 · 按配置器计价</span>
        <span v-else-if="incomplete" class="warn-pill">未配齐 · 整单走模板{{ templateId ? ` ${templateId}` : '' }}</span>
        <span v-else class="muted small">尚未建立配置器</span>
        <span v-if="hasOptions" class="muted small">底座 / 控制器 ×{{ view?.brand_coef ?? '—' }}，通用件 ×1.0</span>
      </div>
      <div class="actions">
        <el-button size="small" type="primary" :loading="saving" @click="openEditor">{{ hasOptions ? '编辑可选件' : '新建配置器' }}</el-button>
        <el-button v-if="incomplete" size="small" type="success" :loading="saving" @click="markComplete">标为已配齐</el-button>
        <el-button v-if="hasOptions" size="small" type="danger" plain :loading="saving" @click="clearOptions">清空配置器</el-button>
      </div>
    </div>

    <div v-if="!hasOptions" class="empty-box">
      <span class="material-symbols-outlined">tune</span>
      <p>该型号还没有配置器，整单按标准配置模板计价。</p>
      <p class="muted small">配置器按选项组列出该型号的具体件或独有件：单选组给相对默认项的差价，数量组给每件单价；满配只改数量、不换件。</p>
    </div>

    <template v-else>
      <div v-for="g in view?.groups || []" :key="g.group" class="opt-group">
        <div class="group-head">
          <span class="group-name">{{ g.group }}</span>
          <span class="type-pill" :class="g.select_type === '单选' ? 'single' : 'qty'">{{ g.select_type }}</span>
          <span class="group-sum">
            标配 {{ moneyOrDash(g.standard_subtotal) }}<template v-if="g.full_subtotal !== g.standard_subtotal"> · 满配 {{ moneyOrDash(g.full_subtotal) }}</template>
          </span>
        </div>

        <div
          v-for="o in g.options"
          :key="o.id"
          class="opt-row"
          :class="{ selected: o.is_default, unselected: !o.is_default }"
        >
          <span class="mark material-symbols-outlined">
            {{ g.select_type === '单选' ? (o.is_default ? 'radio_button_checked' : 'radio_button_unchecked') : (o.is_default ? 'check_box' : 'check_box_outline_blank') }}
          </span>
          <div class="opt-main">
            <div class="part-name">{{ o.description || o.pn }}</div>
            <div class="part-pn">
              {{ o.part_class }} · {{ o.pn }}<template v-if="o.layer"> · {{ o.layer }}</template>
              <template v-if="o.note"> · {{ o.note }}</template>
            </div>
          </div>
          <template v-if="g.select_type === '单选'">
            <div class="opt-qty">× {{ fmtQty(o.default_qty) }}<template v-if="o.max_qty !== o.default_qty"> / 满配 {{ fmtQty(o.max_qty) }}</template></div>
            <div class="opt-price">
              <template v-if="o.is_default">
                <span class="sel-tag">Selected</span>
                <span class="strong">{{ moneyOrDash(o.subtotal) }}</span>
              </template>
              <span v-else-if="o.delta != null" :class="o.delta > 0 ? 'delta-up' : 'delta-down'">{{ fmtDelta(o.delta) }}</span>
              <span v-else class="muted">—</span>
            </div>
          </template>
          <template v-else>
            <div class="opt-qty">
              <span class="unit">{{ o.unit_price == null ? '—' : `${fmtMoney(o.unit_price)}/件` }}</span>
              <span>标配 {{ fmtQty(o.default_qty) }} · 上限 {{ fmtQty(o.max_qty) }}</span>
            </div>
            <div class="opt-price">
              <template v-if="o.is_default">
                <span class="strong">{{ moneyOrDash(o.subtotal) }}</span>
                <span class="muted tiny">满配 {{ moneyOrDash(o.full_subtotal) }}</span>
              </template>
              <span v-else class="muted">未选</span>
            </div>
          </template>
        </div>
      </div>

      <div class="totals">
        <div><label>标配价（新品）</label><strong>{{ moneyOrDash(view?.standard_price) }}</strong><small>精确 {{ moneyOrDash(view?.standard_exact) }}</small></div>
        <div><label>满配价（新品）</label><strong>{{ moneyOrDash(view?.full_price) }}</strong><small>精确 {{ moneyOrDash(view?.full_exact) }}</small></div>
        <div><label>标配价（备件）</label><strong>{{ moneyOrDash(view?.spare_standard_exact) }}</strong><small>备件价缺任一项即为 —</small></div>
        <div><label>满配价（备件）</label><strong>{{ moneyOrDash(view?.spare_full_exact) }}</strong><small>与新品价不互相换算</small></div>
      </div>
    </template>

    <el-dialog v-model="dialogVisible" title="编辑型号配置器可选件" width="980px" append-to-body>
      <div class="editor-head">
        <span style="width: 120px;">选项组</span>
        <span style="flex: 2.2;">部件（具体件 / 独有件）</span>
        <span style="width: 52px;">默认</span>
        <span style="width: 92px;">标配数量</span>
        <span style="width: 92px;">上限</span>
        <span style="flex: 1.2;">备注</span>
        <span style="width: 40px;"></span>
      </div>
      <div class="editor-list">
        <div v-for="(row, idx) in draft" :key="idx" class="editor-row">
          <el-select v-model="row.option_group" size="small" placeholder="选项组" style="width: 120px;">
            <el-option v-for="g in optionGroups" :key="g.id" :label="`${g.name}（${g.select_type}）`" :value="g.name" />
          </el-select>
          <el-select v-model="row.pn" filterable size="small" placeholder="选择具体件 / 独有件" style="flex: 2.2;" @change="onPickPart(row)">
            <el-option
              v-for="p in rowParts(row)"
              :key="p.pn"
              :label="`${p.pn} · ${p.layer} · ${p.description || p.part_class}`"
              :value="p.pn"
            />
          </el-select>
          <el-checkbox v-model="row.is_default" style="width: 52px;" @change="onDefaultToggle(row)" />
          <el-input-number v-model="row.default_qty" :min="0" :max="9999" size="small" controls-position="right" style="width: 92px;" />
          <el-input-number v-model="row.max_qty" :min="0" :max="9999" size="small" controls-position="right" style="width: 92px;" />
          <el-input v-model="row.note" size="small" placeholder="规格 / 配置依据" style="flex: 1.2;" />
          <el-button size="small" type="danger" link style="width: 40px;" @click="removeRow(idx)">删除</el-button>
        </div>
      </div>
      <div class="actions" style="margin-top: 10px;">
        <el-button size="small" type="primary" plain @click="addRow">+ 添加可选件</el-button>
        <span class="muted small">单选组恰好一个默认项（如控制器、电源）；数量组标配数量可为 0，表示只在满配出现。可选件只能是具体件或独有件。</span>
      </div>
      <template #footer>
        <div class="actions" style="justify-content: flex-end;">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="saveOptions">保存配置器</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.config-panel { display: flex; flex-direction: column; gap: 0.65rem; }
.actions { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.muted { color: var(--muted); }
.small { font-size: 0.76rem; margin: 0; }
.tiny { font-size: 0.68rem; }
.strong { font-weight: 600; color: #fff; }
.meta-row { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.meta { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
.ok-pill, .warn-pill { font-size: 0.72rem; padding: 2px 8px; border-radius: 999px; }
.ok-pill { background: rgba(31, 157, 106, 0.18); border: 1px solid rgba(31, 157, 106, 0.45); color: #6ee7b7; }
.warn-pill { background: rgba(201, 133, 26, 0.2); border: 1px solid rgba(201, 133, 26, 0.5); color: #f0c27a; }

.empty-box {
  border: 1px dashed var(--line); border-radius: 10px; padding: 1rem 1.1rem;
  display: flex; flex-direction: column; align-items: flex-start; gap: 0.35rem;
}
.empty-box .material-symbols-outlined { color: var(--muted); font-size: 1.5rem; }
.empty-box p { margin: 0; font-size: 0.85rem; }

.opt-group { border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }
.group-head {
  display: flex; align-items: center; gap: 0.5rem; padding: 0.45rem 0.7rem;
  background: rgba(255, 255, 255, 0.03); border-bottom: 1px solid var(--line);
}
.group-name { font-weight: 600; font-size: 0.82rem; color: #dbe6f7; }
.type-pill { font-size: 0.66rem; padding: 0 6px; border-radius: 4px; }
.type-pill.single { background: rgba(47, 111, 237, 0.2); color: #9cbcff; }
.type-pill.qty { background: rgba(31, 157, 106, 0.18); color: #7fdcb5; }
.group-sum { margin-left: auto; font-size: 0.75rem; color: var(--muted); font-variant-numeric: tabular-nums; }

.opt-row {
  display: grid; grid-template-columns: 22px 1fr 190px 130px; gap: 0.6rem; align-items: center;
  padding: 0.5rem 0.7rem; font-size: 0.78rem; border-bottom: 1px solid rgba(255, 255, 255, 0.04);
}
.opt-row:last-child { border-bottom: none; }
.opt-row.selected { background: rgba(47, 111, 237, 0.06); }
.opt-row.unselected .part-name { color: #b3c0d4; }
.mark { font-size: 1.05rem; color: var(--muted); }
.opt-row.selected .mark { color: #7ea2ff; }
.opt-main { min-width: 0; }
.part-name { color: #e8eef8; }
.part-pn { color: var(--muted); font-size: 0.7rem; margin-top: 1px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.opt-qty { display: flex; flex-direction: column; gap: 1px; color: var(--muted); font-variant-numeric: tabular-nums; }
.opt-qty .unit { color: #dbe6f7; }
.opt-price { display: flex; flex-direction: column; align-items: flex-end; gap: 1px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.sel-tag { font-size: 0.64rem; padding: 0 6px; border-radius: 999px; background: rgba(47, 111, 237, 0.22); color: #b8cdfa; }
.delta-up { color: #f0c27a; font-weight: 600; }
.delta-down { color: #6ee7b7; font-weight: 600; }

.totals {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.75rem;
  padding: 0.75rem 0.85rem; border-radius: 10px; background: rgba(255, 255, 255, 0.03); border: 1px solid var(--line);
}
.totals div { display: flex; flex-direction: column; gap: 0.15rem; min-width: 0; }
.totals label { color: var(--muted); font-size: 0.72rem; }
.totals strong { font-size: 1rem; font-variant-numeric: tabular-nums; color: #fff; }
.totals small { color: var(--muted); font-size: 0.68rem; }

.editor-head { display: flex; gap: 8px; font-size: 0.75rem; color: #909399; margin-bottom: 6px; }
.editor-list { display: flex; flex-direction: column; gap: 8px; max-height: 56vh; overflow: auto; }
.editor-row { display: flex; gap: 8px; align-items: center; }
</style>

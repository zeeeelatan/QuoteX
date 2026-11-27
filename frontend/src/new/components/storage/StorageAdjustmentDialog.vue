<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  ADJUST_ACTIONS, fmtMoney, fmtQty, partPrice,
  type AdjustmentDraft, type StorageBomLine, type StoragePartOption,
} from './storageConfig'

const props = defineProps<{
  layer: '型号' | '报价'
  lines: StorageBomLine[]
  parts: StoragePartOption[]
  initial: AdjustmentDraft | null
  saving?: boolean
}>()
const visible = defineModel<boolean>({ required: true })
const emit = defineEmits<{ (e: 'submit', draft: AdjustmentDraft): void }>()

const empty = (): AdjustmentDraft => ({ action: '改数量', pn: '', new_pn: '', qty: null, reason: '', operator: '' })
const form = reactive<AdjustmentDraft>(empty())

watch(visible, open => {
  if (open) Object.assign(form, empty(), props.initial || {})
})

const isModel = computed(() => props.layer === '型号')
const needsQty = computed(() => form.action === '改数量' || form.action === '新增')

const lineLabel = (l: StorageBomLine) =>
  `${l.description || l.pn}（${l.pn}）· ${l.part_class || '—'} · 现 ${fmtQty(l.qty)}`
const partLabel = (p: StoragePartOption) =>
  `${p.description || p.pn}（${p.pn}）· ${p.part_class || '—'} · ¥${fmtMoney(partPrice(p))}`

const targetOptions = computed(() => {
  if (form.action === '新增') {
    const used = new Set(props.lines.map(l => l.pn))
    return props.parts
      .filter(p => p.pn && !used.has(p.pn) && partPrice(p) != null)
      .map(p => ({ value: p.pn, label: partLabel(p) }))
  }
  return props.lines.map(l => ({ value: l.pn, label: lineLabel(l) }))
})

const targetClass = computed(() => {
  if (!form.pn) return null
  return props.lines.find(l => l.pn === form.pn)?.part_class
    ?? props.parts.find(p => p.pn === form.pn)?.part_class ?? null
})

const replaceOptions = computed(() =>
  props.parts
    .filter(p => p.pn !== form.pn && targetClass.value && p.part_class === targetClass.value)
    .map(p => ({ value: p.pn, label: partLabel(p) })),
)

watch(() => form.action, () => {
  if (!targetOptions.value.some(o => o.value === form.pn)) form.pn = ''
  form.new_pn = ''
})
watch(() => form.pn, () => {
  if (!replaceOptions.value.some(o => o.value === form.new_pn)) form.new_pn = ''
})

function submit() {
  if (!form.pn) return ElMessage.warning('请选择要调整的部件')
  if (form.action === '替换' && !form.new_pn) return ElMessage.warning('请选择替换后的部件')
  if (needsQty.value && (form.qty == null || form.qty < 0)) return ElMessage.warning('请填写数量')
  if (isModel.value && !form.reason.trim()) return ElMessage.warning('型号层调整必须写明原因')
  emit('submit', {
    ...form,
    new_pn: form.action === '替换' ? form.new_pn : '',
    qty: needsQty.value ? form.qty : null,
  })
}
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="`${initial ? '编辑' : '新增'}${layer}层调整`"
    width="560px"
    append-to-body
    destroy-on-close
  >
    <p class="hint">
      <template v-if="isModel">型号层只记录该型号自身的配置事实（如官方单控、本机盘位数、端口满配差异），保存后会写入该型号默认配置并重算参考价。控制器数量变更时，引擎机框会按每 2 控配 1 框自动联动。</template>
      <template v-else>报价层只用于本次试算，不保存、不回写型号默认配置。</template>
    </p>
    <el-form label-width="88px" @submit.prevent>
      <el-form-item label="调整类型">
        <el-radio-group v-model="form.action">
          <el-radio-button v-for="a in ADJUST_ACTIONS" :key="a" :value="a">{{ a }}</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item :label="form.action === '新增' ? '新增部件' : '目标部件'">
        <el-select v-model="form.pn" filterable placeholder="选择部件" class="full">
          <el-option v-for="o in targetOptions" :key="o.value" :value="o.value" :label="o.label" />
        </el-select>
      </el-form-item>
      <el-form-item v-if="form.action === '替换'" label="替换为">
        <el-select v-model="form.new_pn" filterable placeholder="同部件类的部件" class="full">
          <el-option v-for="o in replaceOptions" :key="o.value" :value="o.value" :label="o.label" />
        </el-select>
      </el-form-item>
      <el-form-item v-if="needsQty" label="数量">
        <el-input-number v-model="form.qty" :min="0" :step="1" :precision="0" />
        <span class="hint inline">改数量填调整后的总数</span>
      </el-form-item>
      <el-form-item label="原因" :required="isModel">
        <el-input v-model="form.reason" type="textarea" :rows="2" :placeholder="isModel ? '如：官网规格为单控平台，只支持 1 个控制器' : '可选'" />
      </el-form-item>
      <el-form-item v-if="isModel" label="操作人">
        <el-input v-model="form.operator" placeholder="可选" />
      </el-form-item>
    </el-form>
    <template #footer>
      <div class="actions end">
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">{{ isModel ? '保存' : '加入试算' }}</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.actions { display: flex; gap: 12px; align-items: center; }
.actions.end { justify-content: flex-end; }
.hint { margin: 0 0 14px; font-size: 0.8rem; line-height: 1.6; color: var(--el-text-color-secondary); }
.hint.inline { margin: 0 0 0 10px; }
.full { width: 100%; }
</style>

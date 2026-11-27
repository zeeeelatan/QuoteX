<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  ADJUST_ACTIONS, BASE_LINE, CPU_CLASSES, fmtMoney, fmtQty, sameClass,
  type AdjustLayer, type AdjustmentDraft, type ConfigLine, type PartOption,
} from './serverConfig'

const props = defineProps<{
  layer: AdjustLayer
  lines: ConfigLine[]
  parts: PartOption[]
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
const hasCpuLine = computed(() => props.lines.some(l => l.kind === 'CPU'))

const lineLabel = (l: ConfigLine) =>
  `${l.description || l.pn}（${l.pn}）· ${l.part_class} · 现 ${fmtQty(l.qty)}`
const partLabel = (p: PartOption) =>
  `${p.description || p.pn}（${p.pn}）· ${p.part_class || '—'} · ¥${fmtMoney(p.computed)}`

const targetOptions = computed(() => {
  if (form.action === '新增') {
    const used = new Set(props.lines.map(l => l.pn))
    return props.parts
      .filter(p => !used.has(p.pn) && !CPU_CLASSES.includes(p.part_class || ''))
      .map(p => ({ value: p.pn, label: partLabel(p) }))
  }
  return props.lines
    .filter(l => l.kind !== BASE_LINE)
    .filter(l => l.change !== '移除' || l.pn === props.initial?.pn)
    .filter(l => form.action !== '移除' || l.kind !== 'CPU')
    .map(l => ({ value: l.pn, label: lineLabel(l) }))
})

const targetClass = computed(() => {
  if (!form.pn) return hasCpuLine.value ? null : 'CPU'
  return props.lines.find(l => l.pn === form.pn)?.part_class
    ?? props.parts.find(p => p.pn === form.pn)?.part_class ?? null
})

const replaceOptions = computed(() =>
  props.parts
    .filter(p => p.pn !== form.pn && targetClass.value && sameClass(p.part_class, targetClass.value))
    .map(p => ({ value: p.pn, label: partLabel(p) })),
)

const canSkipTarget = computed(() => form.action === '替换' && !hasCpuLine.value)

watch(() => form.action, () => {
  if (!targetOptions.value.some(o => o.value === form.pn)) form.pn = ''
  form.new_pn = ''
})
watch(() => form.pn, () => {
  if (!replaceOptions.value.some(o => o.value === form.new_pn)) form.new_pn = ''
})

function submit() {
  if (!form.pn && !canSkipTarget.value) return ElMessage.warning('请选择要调整的部件')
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
      <template v-if="isModel">型号层只记录该型号自身的平台事实（如固定 1 路、板载 RAID、自带 GPU），保存前会校验规格上限，超出直接拦截。</template>
      <template v-else>报价层只用于本次试算，不保存、不回写型号；超出型号规格只提示不拦截。</template>
    </p>
    <el-form label-width="88px" @submit.prevent>
      <el-form-item label="调整类型">
        <el-radio-group v-model="form.action">
          <el-radio-button v-for="a in ADJUST_ACTIONS" :key="a" :value="a">{{ a }}</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item :label="form.action === '新增' ? '新增部件' : '目标部件'">
        <el-select
          v-model="form.pn"
          filterable
          :clearable="canSkipTarget"
          :placeholder="canSkipTarget ? '该型号无标准 CPU，可留空直接指定 CPU' : '选择部件'"
          class="full"
        >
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
        <el-input v-model="form.reason" type="textarea" :rows="2" :placeholder="isModel ? '如：官网规格为单路平台，只支持 1 颗 CPU' : '可选'" />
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

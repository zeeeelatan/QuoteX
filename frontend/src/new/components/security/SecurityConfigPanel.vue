<template>
  <div class="config-panel">
    <div class="meta-row">
      <div class="meta">
        <span class="cfg-id">{{ templateId || '无配置模板' }}</span>
        <span v-if="adjustments.length" class="muted small">已含 {{ adjustments.length }} 项型号调整</span>
        <span v-else class="muted small">沿用标准配置模板（支持按型号持久化调整）</span>
      </div>
      <div class="actions">
        <el-button size="small" type="primary" @click="dialogVisible = true">新增型号调整</el-button>
      </div>
    </div>

    <table class="line-table">
      <thead>
        <tr>
          <th>部件</th>
          <th>规则</th>
          <th class="num">半配(标配)</th>
          <th class="num">满配</th>
          <th class="num">单价</th>
          <th class="num">标配小计</th>
          <th class="num">满配小计</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="l in lines" :key="l.pn">
          <td>
            <div class="part-name">{{ l.description || l.pn }}</div>
            <div class="part-pn">
              {{ l.part_class }} · {{ l.pn }}
              <span class="coef-pill" :class="l.apply_brand_coef ? 'base' : 'gen'">
                {{ l.apply_brand_coef ? `底座×${l.brand_coef}` : '通用×1.0' }}
              </span>
            </div>
          </td>
          <td class="rule">{{ l.sizing_rule || (l.is_scalable ? '可扩展' : '—') }}</td>
          <td class="num strong">{{ l.qty }}</td>
          <td class="num" :class="{ diff: l.full_qty !== l.qty }">{{ l.full_qty }}</td>
          <td class="num">¥{{ fmt(l.unit_price) }}</td>
          <td class="num">¥{{ fmt(l.subtotal) }}</td>
          <td class="num">¥{{ fmt(l.full_subtotal) }}</td>
        </tr>
      </tbody>
    </table>

    <div v-if="adjustments.length" class="adj-list">
      <div v-for="a in adjustments" :key="a.id" class="adj-row">
        <span class="tag">{{ actionLabel(a.action) }}</span>
        <span class="adj-txt">{{ a.pn }} {{ a.qty != null ? `× ${a.qty}` : '' }}（{{ a.reason }}）</span>
        <el-button size="small" type="danger" link @click="removeAdj(a.id)">删除</el-button>
      </div>
    </div>

    <el-dialog v-model="dialogVisible" title="新增型号默认调整（持久化）" width="480px" append-to-body>
      <el-form label-width="80px" size="small">
        <el-form-item label="操作">
          <el-select v-model="draft.action" style="width: 100%">
            <el-option label="改数量" value="set_qty" />
            <el-option label="新增" value="add" />
            <el-option label="移除" value="remove" />
          </el-select>
        </el-form-item>
        <el-form-item label="部件">
          <el-select v-model="draft.pn" filterable style="width: 100%">
            <el-option v-for="p in parts" :key="p.pn" :label="`${p.pn} · ${p.description}`" :value="p.pn" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="draft.action !== 'remove'" label="数量">
          <el-input-number v-model="draft.qty" :min="0" :max="200" />
        </el-form-item>
        <el-form-item label="原因">
          <el-input v-model="draft.reason" placeholder="填写该型号硬件事实或调整依据" />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="actions" style="justify-content: flex-end">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="saveAdj">保存</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const props = defineProps<{
  deviceId: number
  apiBase: string
  templateId?: string | null
  lines: any[]
  adjustments: any[]
  parts: any[]
}>()
const emit = defineEmits<{ (e: 'changed'): void }>()

const dialogVisible = ref(false)
const saving = ref(false)
const draft = ref({ action: 'set_qty', pn: '', qty: 1, reason: '' })
const fmt = (n: number | null | undefined) => n == null ? '—' : Math.round(n).toLocaleString('zh-CN')
const actionLabel = (a: string) => ({ set_qty: '改数量', add: '新增', remove: '移除', replace: '替换' }[a] || a)

async function saveAdj() {
  if (!draft.value.pn) { ElMessage.warning('请选择部件'); return }
  saving.value = true
  try {
    await axios.post(`${props.apiBase}/api/security-pricing/devices/${props.deviceId}/adjustments`, {
      ...draft.value,
      reason: draft.value.reason || '型号个性配置',
    })
    dialogVisible.value = false
    ElMessage.success('已保存型号调整')
    emit('changed')
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  } finally {
    saving.value = false
  }
}

async function removeAdj(id: number) {
  await axios.delete(`${props.apiBase}/api/security-pricing/adjustments/${id}`)
  ElMessage.success('已撤销调整')
  emit('changed')
}
</script>

<style scoped>
.config-panel { display: flex; flex-direction: column; gap: 0.65rem; }
.meta-row { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.meta { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
.actions { display: flex; gap: 12px; align-items: center; }
.cfg-id { font-family: "Space Grotesk", monospace; font-size: 0.8rem; padding: 2px 8px; border-radius: 6px; background: rgba(47, 111, 237, 0.16); border: 1px solid rgba(47, 111, 237, 0.4); color: #cfe0ff; }
.muted { color: var(--muted); }
.small { font-size: 0.76rem; }
.line-table { width: 100%; border-collapse: collapse; font-size: 0.78rem; }
.line-table th { text-align: left; font-weight: 500; color: var(--muted); padding: 0.35rem 0.4rem; border-bottom: 1px solid var(--line); }
.line-table td { padding: 0.4rem; border-bottom: 1px solid rgba(255, 255, 255, 0.04); vertical-align: top; }
.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.strong { font-weight: 600; color: #fff; }
.diff { color: #7ea2ff; font-weight: 600; }
.rule { color: var(--muted); font-size: 0.74rem; }
.part-pn { color: var(--muted); font-size: 0.72rem; margin-top: 2px; display: flex; gap: 6px; align-items: center; }
.coef-pill { padding: 1px 6px; border-radius: 4px; font-size: 0.66rem; }
.coef-pill.base { background: rgba(47, 111, 237, 0.2); color: #9cbcff; }
.coef-pill.gen { background: rgba(255, 255, 255, 0.04); color: #8fa0b8; }
.adj-list { display: flex; flex-direction: column; gap: 6px; }
.adj-row { display: flex; align-items: center; gap: 8px; padding: 6px 8px; border-radius: 6px; background: var(--panel-2); font-size: 0.78rem; }
.tag { font-size: 0.7rem; padding: 1px 7px; border-radius: 999px; background: rgba(47, 111, 237, 0.2); color: #9cbcff; }
.adj-txt { flex: 1; }
</style>

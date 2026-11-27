<template>
  <div class="other-cfg">
    <div class="cfg-head">
      <div class="cfg-title">
        <span class="tpl-pill">{{ templateId }}</span>
        <span class="cfg-hint">{{ adjustments.length ? `已保存 ${adjustments.length} 项型号个性调整` : '沿用标准模板半配 / 满配配置' }}</span>
      </div>
      <el-button type="primary" size="small" @click="showAdd = !showAdd">
        {{ showAdd ? '收起调整' : '新增型号调整' }}
      </el-button>
    </div>

    <!-- 新增持久化型号个性调整表单 -->
    <div v-if="showAdd" class="adj-form">
      <select v-model="draft.action" class="adj-input" style="width:92px">
        <option value="改数量">改数量</option>
        <option value="新增">新增</option>
        <option value="移除">移除</option>
        <option value="替换">替换</option>
      </select>
      <select v-model="draft.pn" class="adj-input" style="flex:1">
        <option value="">选择目标部件 PN</option>
        <option v-for="p in parts" :key="p.pn" :value="p.pn">{{ p.pn }} · {{ p.description }}</option>
      </select>
      <select v-if="draft.action === '替换'" v-model="draft.new_pn" class="adj-input" style="flex:1">
        <option value="">替换为新部件 PN</option>
        <option v-for="p in parts" :key="p.pn" :value="p.pn">{{ p.pn }} · {{ p.description }}</option>
      </select>
      <input
        v-if="draft.action !== '移除'"
        v-model.number="draft.qty"
        type="number"
        min="0"
        step="1"
        placeholder="数量"
        class="adj-input"
        style="width:74px"
      />
      <input v-model="draft.reason" type="text" placeholder="调整依据/备注" class="adj-input" style="width:150px" />
      <el-button type="warning" size="small" :loading="saving" :disabled="!draft.pn" @click="saveAdj">保存</el-button>
    </div>

    <!-- 半配(标配) vs 满配 逐项对照表 -->
    <table class="cfg-table">
      <thead>
        <tr>
          <th>部件</th>
          <th style="width:92px">规则</th>
          <th class="num" style="width:70px">单价</th>
          <th class="num" style="width:54px">半配</th>
          <th class="num" style="width:80px">半配小计</th>
          <th class="num" style="width:54px">满配</th>
          <th class="num" style="width:80px">满配小计</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="ln in lines" :key="ln.pn">
          <td>
            <div class="ln-name">{{ ln.description }}</div>
            <div class="ln-meta">
              {{ ln.part_class }} · <span class="mono">{{ ln.pn }}</span>
              <span class="coef-tag" :class="ln.apply_brand_coef ? 'base' : 'gen'">
                {{ ln.apply_brand_coef ? `×${ln.brand_coef}` : '×1.0' }}
              </span>
            </div>
          </td>
          <td><span v-if="ln.sizing_rule" class="rule-tag">{{ ln.sizing_rule }}</span><span v-else class="muted">—</span></td>
          <td class="num mono">{{ fmtPlain(ln.unit_price) }}</td>
          <td class="num mono strong">{{ ln.qty }}</td>
          <td class="num mono strong">{{ fmtPlain(ln.subtotal) }}</td>
          <td class="num mono" :class="{ diff: ln.full_qty !== ln.qty }">{{ ln.full_qty }}</td>
          <td class="num mono" :class="{ diff: ln.full_subtotal !== ln.subtotal }">{{ fmtPlain(ln.full_subtotal) }}</td>
        </tr>
      </tbody>
    </table>

    <p class="cfg-foot">
      核心主机底座乘以品牌系数 ×{{ brandCoef ?? 1.0 }}，通用接口模块/通道板/守时模块/许可恒为 ×1.0；最终参考价按百元取整。
    </p>

    <div v-if="adjustments.length" class="saved-box">
      <div class="saved-title">已生效的型号个性调整（持久化）</div>
      <div v-for="a in adjustments" :key="a.id" class="saved-row">
        <span>
          <strong>{{ a.action }}</strong> · <span class="mono">{{ a.pn }}</span>
          <template v-if="a.new_pn"> → <span class="mono">{{ a.new_pn }}</span></template>
          <template v-if="a.qty != null">（数量 {{ a.qty }}）</template>
          <span class="muted"> — {{ a.reason }}</span>
        </span>
        <el-button type="danger" link size="small" @click="removeAdj(a.id)">撤销</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const props = defineProps<{
  deviceId: number
  apiBase: string
  templateId?: string | null
  brandCoef?: number | null
  lines: any[]
  adjustments: any[]
  parts: any[]
}>()
const emit = defineEmits<{ (e: 'changed'): void }>()

const showAdd = ref(false)
const saving = ref(false)
const draft = reactive({ action: '改数量', pn: '', new_pn: '', qty: 1, reason: '型号个性配置' })

function fmtPlain(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return Math.round(v).toLocaleString()
}

async function saveAdj() {
  if (!draft.pn) return
  saving.value = true
  try {
    await axios.post(`${props.apiBase}/api/other-pricing/devices/${props.deviceId}/adjustments`, {
      action: draft.action,
      pn: draft.pn,
      new_pn: draft.action === '替换' ? draft.new_pn : null,
      qty: draft.action === '移除' ? null : draft.qty,
      reason: draft.reason || '型号个性配置',
    })
    ElMessage.success('已保存型号个性调整')
    showAdd.value = false
    draft.pn = ''
    draft.new_pn = ''
    emit('changed')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function removeAdj(id: number) {
  await axios.delete(`${props.apiBase}/api/other-pricing/adjustments/${id}`)
  ElMessage.success('已撤销调整')
  emit('changed')
}
</script>

<style scoped>
.other-cfg { display: flex; flex-direction: column; gap: 10px; }
.cfg-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
.cfg-title { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tpl-pill { padding: 2px 9px; border-radius: 6px; background: rgba(47, 111, 237, 0.16); border: 1px solid rgba(47, 111, 237, 0.4); color: #9cbcff; font-size: 11px; font-family: monospace; font-weight: 600; }
.cfg-hint { font-size: 12px; color: #8fa0b8; }
.adj-form { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; padding: 10px; border-radius: 8px; background: #161d2a; border: 1px solid #2a3548; }
.adj-input { height: 30px; padding: 0 8px; border-radius: 6px; border: 1px solid #3a4760; background: #0f141d; color: #e8eef8; font-size: 12px; }
.cfg-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.cfg-table th { text-align: left; padding: 7px 6px; color: #8fa0b8; border-bottom: 1px solid #2a3548; font-weight: 500; }
.cfg-table td { padding: 7px 6px; border-bottom: 1px solid #1e293b; vertical-align: middle; }
.num { text-align: right !important; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.strong { color: #f8fafc; font-weight: 600; }
.diff { color: #38bdf8; font-weight: 600; }
.muted { color: #64748b; }
.ln-name { color: #e8eef8; font-weight: 500; }
.ln-meta { font-size: 11px; color: #8fa0b8; margin-top: 2px; display: flex; gap: 5px; align-items: center; flex-wrap: wrap; }
.coef-tag { padding: 0 5px; border-radius: 4px; font-size: 10px; }
.coef-tag.base { background: rgba(47, 111, 237, 0.2); color: #9cbcff; }
.coef-tag.gen { background: #1f2937; color: #9ca3af; }
.rule-tag { padding: 1px 6px; border-radius: 4px; font-size: 10px; background: rgba(14, 165, 233, 0.16); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.35); white-space: nowrap; }
.cfg-foot { margin: 2px 0 0; font-size: 11px; color: #64748b; }
.saved-box { padding: 10px 12px; border-radius: 8px; background: #161d2a; border: 1px solid #3a4760; }
.saved-title { font-size: 12px; font-weight: 600; color: #fbbf24; margin-bottom: 6px; }
.saved-row { display: flex; justify-content: space-between; align-items: center; font-size: 12px; padding: 3px 0; }
</style>

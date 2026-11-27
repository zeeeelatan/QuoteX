<template>
  <div class="other-sheet">
    <section class="sheet-intro">
      <div>
        <h2>其它设备定价模型 · {{ meta.title }}</h2>
        <p>{{ meta.desc }}</p>
      </div>
      <div class="actions">
        <el-button type="primary" :loading="loading" @click="load">刷新</el-button>
        <el-button type="success" @click="exportWorkbook">导出工作簿</el-button>
      </div>
    </section>

    <div class="toolbar">
      <input v-model="keyword" class="search-input" placeholder="搜索关键字…" />
      <span class="muted">共 <strong>{{ filteredRows.length }}</strong> 行</span>
      <span v-if="lastImpact" class="impact">
        已联动更新 {{ lastImpact.changed_devices }} 台设备（合计变化 ¥{{ Math.round(lastImpact.total_delta).toLocaleString() }}）
      </span>
    </div>

    <div class="table-wrap">
      <!-- 参数表 -->
      <table v-if="sheetKey === 'params'" class="data-table">
        <thead>
          <tr><th>分组</th><th>参数名</th><th>说明</th><th class="num">数值(元)</th><th>备注</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td>{{ r.section }}</td>
            <td class="mono">{{ r.name }}</td>
            <td>{{ r.label }}</td>
            <td class="num">
              <input class="edit-num" type="number" :value="r.value" @change="saveParam(r, Number(($event.target as HTMLInputElement).value))" />
            </td>
            <td class="muted">{{ r.note }}</td>
          </tr>
        </tbody>
      </table>

      <!-- 部件库 -->
      <table v-else-if="sheetKey === 'parts'" class="data-table">
        <thead>
          <tr><th>部件PN</th><th>部件类</th><th>说明</th><th>乘品牌系数</th><th class="num">计算单价</th><th>公式</th><th>性质</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td class="mono">{{ r.pn }}</td>
            <td>{{ r.part_class }}</td>
            <td>{{ r.description }}</td>
            <td>{{ r.apply_brand_coef ? '是(底座)' : '否(通用)' }}</td>
            <td class="num mono price">¥{{ fmt(r.computed_price) }}</td>
            <td class="mono muted">{{ r.price_formula || '—' }}</td>
            <td>{{ r.price_nature }}</td>
          </tr>
        </tbody>
      </table>

      <!-- 标准配置模板 -->
      <table v-else-if="sheetKey === 'templates'" class="data-table">
        <thead>
          <tr><th>模板ID</th><th>报价族</th><th>模板名称</th><th>标准配置说明</th><th class="num">设备数</th><th class="num">标配锚价</th><th class="num">满配锚价</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td class="mono">{{ r.template_id }}</td>
            <td>{{ r.family }}</td>
            <td>{{ r.name }}</td>
            <td class="muted">{{ r.standard_config }}</td>
            <td class="num">{{ r.device_count }}</td>
            <td class="num mono price">¥{{ fmt(r.standard_price) }}</td>
            <td class="num mono">¥{{ fmt(r.full_price) }}</td>
          </tr>
        </tbody>
      </table>

      <!-- BOM 明细 -->
      <table v-else-if="sheetKey === 'boms'" class="data-table">
        <thead>
          <tr><th>模板ID</th><th>报价族</th><th>部件PN</th><th>说明</th><th class="num">单价</th><th class="num">标配数</th><th class="num">满配数</th><th class="num">标配小计</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td class="mono">{{ r.template_id }}</td>
            <td>{{ r.family }}</td>
            <td class="mono">{{ r.pn }}</td>
            <td>{{ r.description }}</td>
            <td class="num mono">{{ fmt(r.unit_price) }}</td>
            <td class="num">
              <input class="edit-num" type="number" :value="r.qty" @change="saveBom(r, 'qty', Number(($event.target as HTMLInputElement).value))" />
            </td>
            <td class="num">
              <input class="edit-num" type="number" :value="r.full_qty" @change="saveBom(r, 'full_qty', Number(($event.target as HTMLInputElement).value))" />
            </td>
            <td class="num mono price">¥{{ fmt(r.subtotal) }}</td>
          </tr>
        </tbody>
      </table>

      <!-- 品牌系数 -->
      <table v-else-if="sheetKey === 'brands'" class="data-table">
        <thead>
          <tr><th>厂商</th><th>梯队</th><th class="num">底座品牌系数</th><th class="num">设备数</th><th>说明</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td>{{ r.manufacturer }}</td>
            <td>{{ r.tier_label }}</td>
            <td class="num">
              <input class="edit-num" type="number" step="0.05" :value="r.coefficient" @change="saveBrand(r, Number(($event.target as HTMLInputElement).value))" />
            </td>
            <td class="num">{{ r.device_count }}</td>
            <td class="muted">{{ r.note }}</td>
          </tr>
        </tbody>
      </table>

      <!-- 设备清单 -->
      <table v-else class="data-table">
        <thead>
          <tr><th>标准ID</th><th>厂商</th><th>型号</th><th>报价族</th><th>模板ID</th><th class="num">原价</th><th class="num">标配价</th><th class="num">满配价</th><th class="num">比值</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td class="mono">{{ r.standard_id }}</td>
            <td>{{ r.manufacturer }}</td>
            <td>{{ r.model }}</td>
            <td>{{ r.other_family }}</td>
            <td class="mono">{{ r.template_id }}</td>
            <td class="num mono muted">{{ fmt(r.original_price) }}</td>
            <td class="num mono price">¥{{ fmt(r.standard_price) }}</td>
            <td class="num mono">¥{{ fmt(r.full_price) }}</td>
            <td class="num mono">{{ r.price_ratio != null ? `${r.price_ratio.toFixed(2)}×` : '—' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const props = defineProps<{ sheetKey: string }>()
const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002'

const META: Record<string, { title: string; desc: string }> = {
  params: { title: '推算规则与参数', desc: '管理其它设备核心底座与通用功能模块的单价参数，修改后全库自动重算。' },
  parts: { title: '部件库', desc: '其它设备部件 PN 单价及品牌系数作用范围（仅核心底座乘品牌系数）。' },
  templates: { title: '标准配置模板', desc: '6 大报价族 × 13 套标准配置模板（KVM / KMM / NTP / 串口 / 网络USB / SDN）。' },
  boms: { title: '模板 BOM', desc: '各模板标准(半配)数量与满配数量构成，支持在线编辑联动。' },
  brands: { title: '品牌系数', desc: '厂商梯队系数（0.95~1.15），仅作用于核心主机/机箱底座。' },
  devices: { title: '其它设备清单', desc: '128 台其它设备三价分离视图（原整机价 / 标准配置价 / 满配参考价）。' },
}

const meta = computed(() => META[props.sheetKey] || META.params)
const loading = ref(false)
const rows = ref<any[]>([])
const keyword = ref('')
const lastImpact = ref<any>(null)

const filteredRows = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return rows.value
  return rows.value.filter(r => JSON.stringify(r).toLowerCase().includes(kw))
})

function fmt(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return Math.round(v).toLocaleString()
}

async function load() {
  loading.value = true
  try {
    const endpoint = props.sheetKey === 'devices'
      ? `${API_URL}/api/other-pricing/devices?page=1&page_size=200`
      : `${API_URL}/api/other-pricing/${props.sheetKey}`
    const res = await axios.get(endpoint)
    rows.value = props.sheetKey === 'devices' ? (res.data.items || []) : (res.data || [])
  } finally {
    loading.value = false
  }
}

async function saveParam(r: any, value: number) {
  const res = await axios.put(`${API_URL}/api/other-pricing/params/${r.id}`, { value })
  lastImpact.value = res.data.impact
  ElMessage.success('参数已更新')
  load()
}

async function saveBom(r: any, field: 'qty' | 'full_qty', val: number) {
  const res = await axios.put(`${API_URL}/api/other-pricing/boms/${r.id}`, { [field]: val })
  lastImpact.value = res.data.impact
  ElMessage.success('BOM 已更新')
  load()
}

async function saveBrand(r: any, coefficient: number) {
  const res = await axios.put(`${API_URL}/api/other-pricing/brands/${r.id}`, { coefficient })
  lastImpact.value = res.data.impact
  ElMessage.success('品牌系数已更新')
  load()
}

function exportWorkbook() {
  window.open(`${API_URL}/api/other-pricing/export`, '_blank')
}

watch(() => props.sheetKey, load)
onMounted(load)
</script>

<style scoped>
.other-sheet { display: flex; flex-direction: column; gap: 14px; color: #e8eef8; }
.sheet-intro { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 14px 18px; border-radius: 12px; background: #151e32; border: 1px solid #232f48; flex-wrap: wrap; }
.sheet-intro h2 { margin: 0; font-size: 16px; }
.sheet-intro p { margin: 4px 0 0; font-size: 12px; color: #94a3b8; }
.actions { display: flex; gap: 12px; }
.toolbar { display: flex; gap: 14px; align-items: center; flex-wrap: wrap; }
.search-input { width: 260px; height: 34px; padding: 0 12px; border-radius: 8px; border: 1px solid #2a3548; background: #161d2a; color: #f8fafc; font-size: 13px; }
.impact { font-size: 12px; color: #6ee7b7; }
.muted { color: #8fa0b8; font-size: 12px; }
.table-wrap { overflow: auto; border: 1px solid #232f48; border-radius: 10px; background: #121925; max-height: calc(100vh - 280px); }
.data-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.data-table th { position: sticky; top: 0; background: #161d2a; color: #8fa0b8; padding: 9px 10px; text-align: left; border-bottom: 1px solid #2a3548; }
.data-table td { padding: 8px 10px; border-bottom: 1px solid #1e293b; }
.num { text-align: right !important; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.price { color: #38bdf8; font-weight: 600; }
.edit-num { width: 84px; height: 26px; padding: 0 6px; border-radius: 5px; border: 1px solid #3a4760; background: #0f141d; color: #f8fafc; text-align: right; font-family: monospace; }
</style>

<template>
  <div class="sto-sheet">
    <!-- 顶部说明卡片 -->
    <section class="sheet-intro">
      <div class="intro-icon">
        <span class="material-symbols-outlined">{{ meta.icon }}</span>
      </div>
      <div class="intro-body">
        <div class="intro-head">
          <h2>{{ meta.title }}</h2>
          <div class="chain">
            <template v-for="(step, i) in CHAIN_STEPS" :key="step">
              <span class="chain-step" :class="{ on: i === meta.step, past: i < meta.step }">{{ step }}</span>
              <span v-if="i < CHAIN_STEPS.length - 1" class="material-symbols-outlined chain-arrow">chevron_right</span>
            </template>
          </div>
        </div>
        <p>{{ meta.intro }}</p>
      </div>
    </section>

    <!-- 工具栏 -->
    <div class="toolbar">
      <div class="actions">
        <el-button type="primary" :loading="loading" @click="load()">刷新</el-button>
        <el-button type="success" @click="exportWorkbook">导出工作簿</el-button>
        <el-button v-if="sheetKey === 'boms'" type="warning" @click="openAddBom">新增 BOM 行</el-button>
      </div>
      <div class="actions">
        <select v-if="groupOptions.length" v-model="groupFilter" class="filter-select" @change="sheetKey === 'devices' && load(1)">
          <option value="">全部{{ groupLabel }}</option>
          <option v-for="g in groupOptions" :key="g" :value="g">{{ g }}</option>
        </select>
        <div class="search-box">
          <span class="material-symbols-outlined">search</span>
          <input
            v-model="keyword"
            type="text"
            :placeholder="`搜索${meta.title}…`"
            @keydown.enter="sheetKey === 'devices' && load(1)"
          />
        </div>
      </div>
    </div>

    <!-- 状态与联动提示 -->
    <div class="status-line">
      <span>共 <strong>{{ sheetKey === 'devices' ? total : filteredRows.length }}</strong> 行</span>
      <span class="legend"><i class="dot editable"></i>蓝色底单元格可直接修改并回车保存</span>
      <span v-if="lastImpact" class="impact" :class="{ zero: !lastImpact.changed_devices }">
        <span class="material-symbols-outlined">bolt</span>
        上次修改联动 <strong>{{ lastImpact.changed_devices }}</strong> 台存储设备
        <template v-if="lastImpact.changed_devices">，标准配置价合计 {{ lastImpact.total_delta >= 0 ? '+' : '' }}{{ fmtMoney(lastImpact.total_delta) }}</template>
      </span>
    </div>

    <!-- 数据表格 -->
    <div class="table-wrap" :class="{ busy: loading }">
      <!-- 1. 推算规则 -->
      <table v-if="sheetKey === 'params'" class="sheet-table">
        <thead>
          <tr>
            <th style="width:110px">分组</th>
            <th style="width:180px">参数名</th>
            <th style="width:220px">说明</th>
            <th class="al-right" style="width:140px">数值(元) ✎</th>
            <th class="al-right computed" style="width:130px">生效值</th>
            <th>备注 ✎</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td><span class="tag">{{ r.section }}</span></td>
            <td class="mono">{{ r.name }}</td>
            <td>{{ r.label }}</td>
            <td class="al-right editable">
              <input class="cell-input num" type="number" :value="r.value" @change="saveParam(r, 'value', Number(($event.target as HTMLInputElement).value))" />
            </td>
            <td class="al-right computed mono">{{ fmtMoney(r.computed_value) }}</td>
            <td class="editable">
              <input class="cell-input" type="text" :value="r.note || ''" @change="saveParam(r, 'note', ($event.target as HTMLInputElement).value)" />
            </td>
          </tr>
        </tbody>
      </table>

      <!-- 2. 部件库 -->
      <table v-else-if="sheetKey === 'parts'" class="sheet-table">
        <thead>
          <tr>
            <th style="width:160px">部件 PN</th>
            <th style="width:100px">部件类</th>
            <th style="width:220px">说明</th>
            <th style="width:100px">乘品牌系数 ✎</th>
            <th style="width:160px">公式 / 固定价 ✎</th>
            <th class="al-right computed" style="width:120px">生效单价</th>
            <th style="width:110px">价格性质</th>
            <th>来源说明</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td class="mono">{{ r.pn }}</td>
            <td><span class="tag">{{ r.part_class }}</span></td>
            <td>{{ r.description }}</td>
            <td class="editable">
              <select class="cell-select" :value="String(r.apply_brand_coef)" @change="savePart(r, { apply_brand_coef: ($event.target as HTMLSelectElement).value === 'true' })">
                <option value="true">是(底座)</option>
                <option value="false">否(通用)</option>
              </select>
            </td>
            <td class="editable">
              <input
                class="cell-input mono"
                type="text"
                :value="r.price_formula || (r.price_value ?? '')"
                @change="savePartPrice(r, ($event.target as HTMLInputElement).value)"
              />
            </td>
            <td class="al-right computed mono">{{ fmtMoney(r.computed_price) }}</td>
            <td><span class="nature-tag" :class="r.price_nature === '推算待校准' ? 'warn' : 'ok'">{{ r.price_nature }}</span></td>
            <td class="muted">{{ r.price_source }}</td>
          </tr>
        </tbody>
      </table>

      <!-- 3. 标准配置模板 -->
      <table v-else-if="sheetKey === 'templates'" class="sheet-table">
        <thead>
          <tr>
            <th style="width:130px">模板 ID</th>
            <th style="width:100px">报价族</th>
            <th style="width:160px">模板名称 ✎</th>
            <th>标准配置说明 ✎</th>
            <th class="al-right computed" style="width:80px">设备数</th>
            <th class="al-right computed" style="width:120px">底座(系数1)</th>
            <th class="al-right computed" style="width:110px">通用件</th>
            <th class="al-right computed" style="width:125px">标准配置锚价</th>
            <th class="al-right computed" style="width:125px">满配参考锚价</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td class="mono">{{ r.template_id }}</td>
            <td><span class="tag">{{ r.family }}</span></td>
            <td class="editable">
              <input class="cell-input" type="text" :value="r.name" @change="saveTemplate(r, { name: ($event.target as HTMLInputElement).value })" />
            </td>
            <td class="editable">
              <input class="cell-input" type="text" :value="r.standard_config || ''" @change="saveTemplate(r, { standard_config: ($event.target as HTMLInputElement).value })" />
            </td>
            <td class="al-right computed">{{ r.device_count }}</td>
            <td class="al-right computed mono">{{ fmtMoney(r.base_price) }}</td>
            <td class="al-right computed mono">{{ fmtMoney(r.generic_price) }}</td>
            <td class="al-right computed mono strong">{{ fmtMoney(r.standard_price) }}</td>
            <td class="al-right computed mono">{{ fmtMoney(r.full_price) }}</td>
          </tr>
        </tbody>
      </table>

      <!-- 4. 标准配置BOM -->
      <table v-else-if="sheetKey === 'boms'" class="sheet-table">
        <thead>
          <tr>
            <th style="width:130px">模板 ID</th>
            <th style="width:140px">模板名称</th>
            <th style="width:150px">部件 PN</th>
            <th>部件说明</th>
            <th class="al-right computed" style="width:100px">单价</th>
            <th class="al-right" style="width:90px">标准数量 ✎</th>
            <th class="al-right" style="width:90px">满配数量 ✎</th>
            <th class="al-right computed" style="width:115px">标准小计</th>
            <th class="al-right computed" style="width:115px">满配小计</th>
            <th style="width:70px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td class="mono">{{ r.template_id }}</td>
            <td>{{ r.template_name }}</td>
            <td class="mono">{{ r.pn }}</td>
            <td>{{ r.description }} <span v-if="r.apply_brand_coef" class="badge-base">底座</span></td>
            <td class="al-right computed mono">{{ fmtMoney(r.unit_price) }}</td>
            <td class="al-right editable">
              <input class="cell-input num" type="number" :value="r.qty" @change="saveBom(r, { qty: Number(($event.target as HTMLInputElement).value) })" />
            </td>
            <td class="al-right editable">
              <input class="cell-input num" type="number" :value="r.full_qty" @change="saveBom(r, { full_qty: Number(($event.target as HTMLInputElement).value) })" />
            </td>
            <td class="al-right computed mono">{{ fmtMoney(r.subtotal) }}</td>
            <td class="al-right computed mono">{{ fmtMoney(r.full_subtotal) }}</td>
            <td>
              <el-button type="danger" size="small" link @click="removeBom(r)">删除</el-button>
            </td>
          </tr>
        </tbody>
      </table>

      <!-- 5. 品牌系数 -->
      <table v-else-if="sheetKey === 'brands'" class="sheet-table">
        <thead>
          <tr>
            <th style="width:220px">厂商</th>
            <th style="width:130px">梯队 ✎</th>
            <th class="al-right" style="width:130px">底座系数 ✎</th>
            <th class="al-right computed" style="width:90px">设备数</th>
            <th>说明 ✎</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in filteredRows" :key="r.id">
            <td><strong>{{ r.manufacturer }}</strong></td>
            <td class="editable">
              <input class="cell-input" type="text" :value="r.tier_label || ''" @change="saveBrand(r, { tier_label: ($event.target as HTMLInputElement).value })" />
            </td>
            <td class="al-right editable">
              <input class="cell-input num" type="number" step="0.05" min="0.7" max="1.5" :value="r.coefficient" @change="saveBrand(r, { coefficient: Number(($event.target as HTMLInputElement).value) })" />
            </td>
            <td class="al-right computed">{{ r.device_count }}</td>
            <td class="editable">
              <input class="cell-input" type="text" :value="r.note || ''" @change="saveBrand(r, { note: ($event.target as HTMLInputElement).value })" />
            </td>
          </tr>
        </tbody>
      </table>

      <!-- 6. 存储设备库 -->
      <table v-else-if="sheetKey === 'devices'" class="sheet-table">
        <thead>
          <tr>
            <th style="width:105px">标准ID</th>
            <th style="width:160px">厂商</th>
            <th style="width:200px">设备型号</th>
            <th style="width:100px">报价族</th>
            <th style="width:185px">定价模板 ✎</th>
            <th class="al-right computed" style="width:70px">系数</th>
            <th class="al-right computed" style="width:110px">原整机价</th>
            <th class="al-right computed" style="width:120px">标准配置价</th>
            <th class="al-right computed" style="width:120px">满配参考价</th>
            <th class="al-right computed" style="width:75px">比值</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.id">
            <td class="mono">{{ r.standard_id }}</td>
            <td>{{ r.manufacturer }}</td>
            <td><strong>{{ r.model }}</strong></td>
            <td><span class="tag">{{ r.storage_family || '已归档' }}</span></td>
            <td class="editable">
              <select class="cell-select" :value="r.template_id || ''" @change="saveDeviceTemplate(r, ($event.target as HTMLSelectElement).value)">
                <option value="">(未归类/归档)</option>
                <option v-for="t in templateOptions" :key="t.template_id" :value="t.template_id">
                  {{ t.template_id }} · {{ t.name }}
                </option>
              </select>
            </td>
            <td class="al-right computed mono">{{ r.brand_coef }}</td>
            <td class="al-right computed mono">{{ fmtMoney(r.original_price) }}</td>
            <td class="al-right computed mono strong">{{ fmtMoney(r.standard_price) }}</td>
            <td class="al-right computed mono">{{ fmtMoney(r.full_price) }}</td>
            <td class="al-right computed mono" :class="ratioClass(r.price_ratio)">
              {{ r.price_ratio != null ? `${r.price_ratio.toFixed(2)}×` : '—' }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 分页（仅 devices） -->
    <div v-if="sheetKey === 'devices'" class="pager">
      <el-button size="small" :disabled="page <= 1" @click="load(page - 1)">上一页</el-button>
      <span>第 {{ page }} / {{ Math.max(1, Math.ceil(total / pageSize)) }} 页（共 {{ total }} 条）</span>
      <el-button size="small" :disabled="page * pageSize >= total" @click="load(page + 1)">下一页</el-button>
    </div>

    <!-- 新增 BOM 弹窗 -->
    <el-dialog v-model="addBomOpen" title="新增标准配置 BOM 行" width="460px">
      <div class="form-grid">
        <label>模板 ID</label>
        <select v-model="bomDraft.template_id" class="filter-select">
          <option v-for="t in templateOptions" :key="t.template_id" :value="t.template_id">{{ t.template_id }} · {{ t.name }}</option>
        </select>
        <label>部件 PN</label>
        <select v-model="bomDraft.pn" class="filter-select">
          <option v-for="p in partOptions" :key="p.pn" :value="p.pn">{{ p.pn }} · {{ p.description }}</option>
        </select>
        <label>标准数量</label>
        <input v-model.number="bomDraft.qty" type="number" class="cell-input" />
        <label>满配数量</label>
        <input v-model.number="bomDraft.full_qty" type="number" class="cell-input" />
      </div>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="addBomOpen = false">取消</el-button>
          <el-button type="primary" @click="submitAddBom">确定新增</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const props = defineProps<{ sheetKey: string }>()
const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002'

const CHAIN_STEPS = ['推算规则', '部件库', '标准配置模板', '标准配置BOM', '品牌系数', '存储设备库']

const META_MAP: Record<string, { title: string; icon: string; step: number; intro: string }> = {
  params: { title: '推算规则', icon: 'functions', step: 0, intro: '存储通用件与核心底座基准单价，修改后自动联动部件库、44 套标准配置模板及 3,412 台有效存储设备参考价。' },
  parts: { title: '部件库', icon: 'memory', step: 1, intro: '存储 PN 单价库。勾选「乘品牌系数」的核心底座按厂商梯队调价，硬盘/SSD/缓存/LTO/许可等通用件系数恒为 1.0。' },
  templates: { title: '标准配置模板', icon: 'dashboard_customize', step: 2, intro: '9 大存储报价族 × 44 套标准配置模板，同时展示标准配置锚价（扩展柜按半配）与满配参考锚价。' },
  boms: { title: '标准配置BOM', icon: 'list_alt', step: 3, intro: '每个存储模板的细化部件清单（标准数量 vs 满配数量），修改数量实时重算模板锚价与关联设备价格。' },
  brands: { title: '品牌系数', icon: 'workspace_premium', step: 4, intro: '厂商梯队系数（收敛于 0.90~1.20），仅作用于控制器/机箱/导向器/库体等核心底座，不乘通用硬盘。' },
  devices: { title: '存储设备库', icon: 'storage', step: 5, intro: '3,416 台存储设备逐台定价表，可直接切换模板并实时查看原整机价、标准配置参考价与满配参考价。' },
}

const meta = computed(() => META_MAP[props.sheetKey] || META_MAP.params)

const loading = ref(false)
const rows = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 50
const keyword = ref('')
const groupFilter = ref('')
const lastImpact = ref<{ changed_devices: number; total_delta: number } | null>(null)
const templateOptions = ref<any[]>([])
const partOptions = ref<any[]>([])

const addBomOpen = ref(false)
const bomDraft = ref({ template_id: 'T-HYB-M', pn: 'STO-HDD-SAS24', qty: 1, full_qty: 1 })

const groupLabel = computed(() => {
  if (props.sheetKey === 'params') return '分组'
  if (props.sheetKey === 'parts') return '部件类'
  if (props.sheetKey === 'templates' || props.sheetKey === 'devices') return '报价族'
  if (props.sheetKey === 'boms') return '模板'
  return ''
})

const groupOptions = computed(() => {
  if (props.sheetKey === 'devices') {
    return ['混合阵列', '全闪阵列', 'SAN交换机', 'IB交换机', '磁带存储', '分布式存储', '存储扩展柜', '备份一体机', '桌面NAS', '机架NAS', '视频存储', '存储网关', '光盘存储']
  }
  const key = props.sheetKey === 'params' ? 'section'
    : props.sheetKey === 'parts' ? 'part_class'
    : props.sheetKey === 'templates' ? 'family'
    : props.sheetKey === 'boms' ? 'template_id' : ''
  if (!key) return []
  return Array.from(new Set(rows.value.map(r => r[key]).filter(Boolean)))
})

const filteredRows = computed(() => {
  if (props.sheetKey === 'devices') return rows.value
  const kw = keyword.value.trim().toLowerCase()
  const gf = groupFilter.value
  return rows.value.filter(r => {
    if (gf) {
      const val = r.section || r.part_class || r.family || r.template_id
      if (props.sheetKey === 'boms' ? r.template_id !== gf : val !== gf) return false
    }
    if (!kw) return true
    return JSON.stringify(r).toLowerCase().includes(kw)
  })
})

function fmtMoney(v: number | null | undefined) {
  if (v == null || Number.isNaN(v)) return '—'
  return `¥${Math.round(v).toLocaleString()}`
}

function ratioClass(r: number | null | undefined) {
  if (r == null) return ''
  if (r >= 2 || r <= 0.5) return 'ratio-warn'
  if (r >= 0.7 && r <= 1.3) return 'ratio-ok'
  return ''
}

async function load(targetPage?: number) {
  if (targetPage) page.value = targetPage
  loading.value = true
  try {
    if (props.sheetKey === 'devices') {
      const [devRes, tplRes] = await Promise.all([
        axios.get(`${API_URL}/api/storage-pricing/devices`, {
          params: {
            page: page.value,
            page_size: pageSize,
            q: keyword.value || undefined,
            family: groupFilter.value || undefined,
            include_archived: true,
          },
        }),
        templateOptions.value.length ? Promise.resolve(null) : axios.get(`${API_URL}/api/storage-pricing/templates`),
      ])
      rows.value = devRes.data.items
      total.value = devRes.data.total
      if (tplRes) templateOptions.value = tplRes.data
    } else {
      const res = await axios.get(`${API_URL}/api/storage-pricing/${props.sheetKey}`)
      rows.value = res.data
      if (props.sheetKey === 'boms' && !templateOptions.value.length) {
        const [tRes, pRes] = await Promise.all([
          axios.get(`${API_URL}/api/storage-pricing/templates`),
          axios.get(`${API_URL}/api/storage-pricing/parts`),
        ])
        templateOptions.value = tRes.data
        partOptions.value = pRes.data
      }
    }
  } catch (e: any) {
    ElMessage.error(`加载失败: ${e?.response?.data?.detail || e.message}`)
  } finally {
    loading.value = false
  }
}

async function saveParam(r: any, field: string, val: any) {
  try {
    const res = await axios.put(`${API_URL}/api/storage-pricing/params/${r.id}`, { [field]: val })
    Object.assign(r, res.data.item)
    lastImpact.value = res.data.impact
    ElMessage.success('参数已更新并实时重算')
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  }
}

async function savePart(r: any, payload: Record<string, any>) {
  try {
    const res = await axios.put(`${API_URL}/api/storage-pricing/parts/${r.id}`, payload)
    Object.assign(r, res.data.item)
    lastImpact.value = res.data.impact
    ElMessage.success('部件已更新并联动重算')
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  }
}

async function savePartPrice(r: any, raw: string) {
  const s = raw.trim()
  if (s.startsWith('=')) {
    await savePart(r, { price_formula: s, price_value: null })
  } else {
    const num = Number(s)
    if (Number.isNaN(num)) return ElMessage.warning('请输入有效数字或以 = 开头的公式')
    await savePart(r, { price_value: num })
  }
}

async function saveTemplate(r: any, payload: Record<string, any>) {
  try {
    const res = await axios.put(`${API_URL}/api/storage-pricing/templates/${r.id}`, payload)
    Object.assign(r, res.data.item)
    ElMessage.success('模板信息已更新')
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  }
}

async function saveBom(r: any, payload: Record<string, any>) {
  try {
    const res = await axios.put(`${API_URL}/api/storage-pricing/boms/${r.id}`, payload)
    lastImpact.value = res.data.impact
    await load()
    ElMessage.success('BOM 数量已更新并联动重算')
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  }
}

function openAddBom() {
  if (templateOptions.value.length) bomDraft.value.template_id = groupFilter.value || templateOptions.value[0].template_id
  if (partOptions.value.length) bomDraft.value.pn = partOptions.value[0].pn
  addBomOpen.value = true
}

async function submitAddBom() {
  try {
    const res = await axios.post(`${API_URL}/api/storage-pricing/boms`, bomDraft.value)
    lastImpact.value = res.data.impact
    addBomOpen.value = false
    await load()
    ElMessage.success('BOM 行已新增')
  } catch (e: any) {
    ElMessage.error(`新增失败: ${e?.response?.data?.detail || e.message}`)
  }
}

async function removeBom(r: any) {
  try {
    const res = await axios.delete(`${API_URL}/api/storage-pricing/boms/${r.id}`)
    lastImpact.value = res.data.impact
    await load()
    ElMessage.success('BOM 行已删除')
  } catch (e: any) {
    ElMessage.error(`删除失败: ${e?.response?.data?.detail || e.message}`)
  }
}

async function saveBrand(r: any, payload: Record<string, any>) {
  try {
    const res = await axios.put(`${API_URL}/api/storage-pricing/brands/${r.id}`, payload)
    Object.assign(r, res.data.item)
    lastImpact.value = res.data.impact
    ElMessage.success('品牌系数已更新并联动重算')
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  }
}

async function saveDeviceTemplate(r: any, templateId: string) {
  try {
    const payload = templateId ? { template_id: templateId, is_archived: false } : { template_id: null, is_archived: true }
    const res = await axios.put(`${API_URL}/api/storage-pricing/devices/${r.id}`, payload)
    Object.assign(r, res.data.item)
    lastImpact.value = res.data.impact
    ElMessage.success('设备模板已更新')
  } catch (e: any) {
    ElMessage.error(`更新失败: ${e?.response?.data?.detail || e.message}`)
  }
}

function exportWorkbook() {
  window.open(`${API_URL}/api/storage-pricing/export`, '_blank')
}

watch(() => props.sheetKey, () => {
  keyword.value = ''
  groupFilter.value = ''
  lastImpact.value = null
  page.value = 1
  load()
})

onMounted(() => load())
</script>

<style scoped>
.sto-sheet { display: flex; flex-direction: column; gap: 14px; height: 100%; }
.sheet-intro { display: flex; gap: 14px; align-items: flex-start; padding: 14px 18px; background: #fff; border: 1px solid #e5e7eb; border-radius: 10px; }
.intro-icon { width: 40px; height: 40px; border-radius: 10px; background: #eff6ff; color: #2563eb; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.intro-body { flex: 1; }
.intro-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.intro-head h2 { margin: 0; font-size: 16px; color: #111827; }
.intro-body p { margin: 6px 0 0; font-size: 13px; color: #6b7280; }
.chain { display: flex; align-items: center; gap: 4px; font-size: 12px; flex-wrap: wrap; }
.chain-step { padding: 2px 8px; border-radius: 999px; background: #f3f4f6; color: #6b7280; }
.chain-step.on { background: #2563eb; color: #fff; font-weight: 600; }
.chain-step.past { background: #dbeafe; color: #1d4ed8; }
.chain-arrow { font-size: 15px; color: #9ca3af; }
.toolbar { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.actions { display: flex; align-items: center; gap: 12px; }
.filter-select { height: 32px; padding: 0 10px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; font-size: 13px; color: #111827; }
.search-box { display: flex; align-items: center; gap: 6px; height: 32px; padding: 0 10px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; }
.search-box input { border: none; outline: none; font-size: 13px; width: 200px; }
.search-box .material-symbols-outlined { font-size: 18px; color: #9ca3af; }
.status-line { display: flex; align-items: center; gap: 16px; font-size: 12px; color: #4b5563; flex-wrap: wrap; }
.legend { display: inline-flex; align-items: center; gap: 5px; }
.dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.dot.editable { background: #3b82f6; }
.impact { display: inline-flex; align-items: center; gap: 4px; padding: 3px 10px; border-radius: 999px; background: #ecfdf5; color: #047857; }
.impact.zero { background: #f3f4f6; color: #6b7280; }
.impact .material-symbols-outlined { font-size: 15px; }
.table-wrap { flex: 1; overflow: auto; background: #fff; border: 1px solid #e5e7eb; border-radius: 10px; }
.table-wrap.busy { opacity: 0.6; pointer-events: none; }
.sheet-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.sheet-table th { position: sticky; top: 0; z-index: 2; background: #f9fafb; color: #374151; font-weight: 600; text-align: left; padding: 10px 10px; border-bottom: 1px solid #e5e7eb; white-space: nowrap; }
.sheet-table td { padding: 7px 10px; border-bottom: 1px solid #f3f4f6; color: #1f2937; vertical-align: middle; }
.sheet-table th.computed, .sheet-table td.computed { background: #f8fafc; }
.sheet-table td.editable { background: #f0f7ff; }
.al-right { text-align: right !important; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.strong { font-weight: 600; color: #1d4ed8; }
.muted { color: #6b7280; font-size: 12px; }
.tag { display: inline-block; padding: 2px 8px; border-radius: 6px; background: #eef2ff; color: #3730a3; font-size: 12px; }
.nature-tag { display: inline-block; padding: 2px 7px; border-radius: 6px; font-size: 11px; }
.nature-tag.ok { background: #ecfdf5; color: #047857; }
.nature-tag.warn { background: #fef3c7; color: #b45309; }
.badge-base { display: inline-block; margin-left: 6px; padding: 1px 6px; border-radius: 4px; background: #dbeafe; color: #1e40af; font-size: 11px; }
.cell-input { width: 100%; padding: 4px 6px; border: 1px solid transparent; border-radius: 4px; background: transparent; font-size: 13px; color: #111827; box-sizing: border-box; }
.cell-input:focus { border-color: #3b82f6; background: #fff; outline: none; }
.cell-input.num { text-align: right; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.cell-select { width: 100%; padding: 4px 6px; border: 1px solid #bfdbfe; border-radius: 4px; background: #fff; font-size: 12px; color: #111827; }
.ratio-ok { color: #059669; font-weight: 600; }
.ratio-warn { color: #dc2626; font-weight: 600; }
.pager { display: flex; justify-content: flex-end; align-items: center; gap: 12px; font-size: 13px; color: #4b5563; }
.form-grid { display: grid; grid-template-columns: 90px 1fr; gap: 12px; align-items: center; }
.dialog-footer { display: flex; justify-content: flex-end; gap: 12px; }
</style>

<template>
  <div class="sec-sheet" v-loading="loading">
    <div class="sheet-toolbar">
      <el-input v-model="search" placeholder="筛选关键字…" clearable size="small" style="width: 240px" />
      <div class="toolbar-actions">
        <el-button size="small" type="primary" @click="loadData">刷新</el-button>
        <el-button size="small" type="success" @click="exportExcel">导出 Excel</el-button>
      </div>
    </div>

    <el-table :data="filteredRows" border stripe height="calc(100vh - 230px)" size="small">
      <template v-if="sheetKey === 'params'">
        <el-table-column prop="section" label="分组" width="140" />
        <el-table-column prop="name" label="参数名" width="200" />
        <el-table-column prop="label" label="说明" min-width="200" />
        <el-table-column prop="computed_value" label="当前值(元)" width="120" align="right" />
        <el-table-column prop="note" label="备注" min-width="220" />
      </template>

      <template v-else-if="sheetKey === 'parts'">
        <el-table-column prop="pn" label="部件 PN" width="180" />
        <el-table-column prop="part_class" label="部件类" width="100" />
        <el-table-column prop="description" label="描述" min-width="220" />
        <el-table-column prop="apply_brand_coef" label="乘品牌系数" width="95">
          <template #default="{ row }">{{ row.apply_brand_coef ? '是(底座)' : '否(通用)' }}</template>
        </el-table-column>
        <el-table-column prop="unit_price" label="单价(元)" width="110" align="right" />
        <el-table-column prop="price_nature" label="口径" width="100" />
        <el-table-column prop="price_source" label="来源" min-width="180" />
      </template>

      <template v-else-if="sheetKey === 'templates'">
        <el-table-column prop="template_id" label="模板 ID" width="145" />
        <el-table-column prop="family" label="报价族" width="150" />
        <el-table-column prop="name" label="模板名称" width="195" />
        <el-table-column prop="device_count" label="设备数" width="80" align="right" />
        <el-table-column prop="standard_price" label="标配参考价" width="115" align="right" />
        <el-table-column prop="full_price" label="满配参考价" width="115" align="right" />
        <el-table-column prop="standard_config" label="标准配置说明" min-width="260" />
      </template>

      <template v-else-if="sheetKey === 'boms'">
        <el-table-column prop="template_id" label="模板 ID" width="145" />
        <el-table-column prop="family" label="报价族" width="140" />
        <el-table-column prop="pn" label="部件 PN" width="175" />
        <el-table-column prop="description" label="部件描述" min-width="200" />
        <el-table-column prop="qty" label="标配数" width="80" align="right" />
        <el-table-column prop="full_qty" label="满配数" width="80" align="right" />
        <el-table-column prop="unit_price" label="单价" width="100" align="right" />
        <el-table-column prop="subtotal" label="标配小计" width="110" align="right" />
      </template>

      <template v-else-if="sheetKey === 'brands'">
        <el-table-column prop="manufacturer" label="厂商" min-width="220" />
        <el-table-column prop="tier_label" label="梯队" width="130" />
        <el-table-column prop="coefficient" label="品牌系数" width="100" align="right" />
        <el-table-column prop="device_count" label="设备数" width="90" align="right" />
        <el-table-column prop="note" label="说明" min-width="240" />
      </template>

      <template v-else>
        <el-table-column prop="standard_id" label="标准ID" width="115" />
        <el-table-column prop="security_family" label="报价族" width="145" />
        <el-table-column prop="manufacturer" label="厂商" width="165" />
        <el-table-column prop="model" label="型号" min-width="180" />
        <el-table-column prop="template_id" label="模板" width="135" />
        <el-table-column prop="standard_price" label="标配价" width="105" align="right" />
        <el-table-column prop="full_price" label="满配价" width="105" align="right" />
        <el-table-column prop="original_price" label="原整机价" width="105" align="right" />
        <el-table-column prop="verify_status" label="核实状态" width="105" />
      </template>
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import axios from 'axios'

const props = defineProps<{ sheetKey: string }>()
const API_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002').replace(/\/$/, '')

const loading = ref(false)
const rows = ref<any[]>([])
const search = ref('')

const filteredRows = computed(() => {
  const kw = search.value.trim().toLowerCase()
  if (!kw) return rows.value
  return rows.value.filter(r => JSON.stringify(r).toLowerCase().includes(kw))
})

async function loadData() {
  loading.value = true
  try {
    if (props.sheetKey === 'devices') {
      const { data } = await axios.get(`${API_URL}/api/security-pricing/devices`, { params: { page: 1, page_size: 200 } })
      rows.value = data.items || []
    } else {
      const { data } = await axios.get(`${API_URL}/api/security-pricing/${props.sheetKey}`)
      rows.value = Array.isArray(data) ? data : []
    }
  } finally {
    loading.value = false
  }
}

function exportExcel() {
  window.open(`${API_URL}/api/security-pricing/export`, '_blank')
}

watch(() => props.sheetKey, loadData)
onMounted(loadData)
</script>

<style scoped>
.sec-sheet { display: flex; flex-direction: column; gap: 12px; height: 100%; }
.sheet-toolbar { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.toolbar-actions { display: flex; gap: 12px; align-items: center; }
</style>

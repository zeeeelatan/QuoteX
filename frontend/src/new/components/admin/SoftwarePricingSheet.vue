<template>
  <div class="sw-sheet" v-loading="loading">
    <div class="sheet-toolbar">
      <el-input v-model="search" placeholder="筛选参数 / 组件PN / 模板 / 厂商 / 软件型号…" clearable size="small" style="width: 280px" />
      <div class="toolbar-actions">
        <el-button size="small" type="primary" @click="loadData">刷新</el-button>
        <el-button size="small" type="success" @click="exportExcel">导出 Excel</el-button>
      </div>
    </div>

    <el-table :data="filteredRows" border stripe height="calc(100vh - 230px)" size="small">
      <template v-if="sheetKey === 'params'">
        <el-table-column prop="section" label="参数分组" width="145" />
        <el-table-column prop="name" label="参数名" width="195" />
        <el-table-column prop="label" label="说明" min-width="230" />
        <el-table-column prop="computed_value" label="当前值(元/系数)" width="135" align="right" />
        <el-table-column prop="calib_type" label="校准依据类型" width="165" />
        <el-table-column prop="note" label="实证与逻辑定位说明" min-width="240" />
        <el-table-column label="操作" width="76" align="center" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openEditParam(row)">调参</el-button>
          </template>
        </el-table-column>
      </template>

      <template v-else-if="sheetKey === 'parts'">
        <el-table-column prop="pn" label="组件 PN" width="180" />
        <el-table-column prop="part_class" label="组件类" width="115" />
        <el-table-column prop="description" label="软件组件与授权包描述" min-width="230" />
        <el-table-column prop="apply_brand_coef" label="乘厂商系数" width="105">
          <template #default="{ row }">{{ row.apply_brand_coef ? '是(商业底座)' : '否(单元/开源)' }}</template>
        </el-table-column>
        <el-table-column prop="unit_price" label="单价(元)" width="115" align="right" />
        <el-table-column prop="metric_unit" label="计价度量单位" width="155" />
        <el-table-column prop="price_nature" label="价格性质" width="130" />
        <el-table-column prop="remark" label="说明" min-width="190" />
      </template>

      <template v-else-if="sheetKey === 'templates'">
        <el-table-column prop="template_id" label="模板 ID" width="165" />
        <el-table-column prop="family" label="软件报价族" width="150" />
        <el-table-column prop="name" label="模板名称" width="215" />
        <el-table-column prop="software_nature" label="适用属性" width="135" />
        <el-table-column prop="device_count" label="覆盖数" width="80" align="right" />
        <el-table-column prop="standard_price" label="标配锚价(×1.0)" width="125" align="right" />
        <el-table-column prop="full_price" label="规模锚价(×1.0)" width="125" align="right" />
        <el-table-column prop="metric_unit" label="计价度量单位" width="175" />
        <el-table-column prop="standard_config" label="标准起配口径" min-width="250" />
      </template>

      <template v-else-if="sheetKey === 'boms'">
        <el-table-column prop="template_id" label="模板 ID" width="165" />
        <el-table-column prop="family" label="软件报价族" width="145" />
        <el-table-column prop="pn" label="组件 PN" width="175" />
        <el-table-column prop="description" label="组件描述" min-width="220" />
        <el-table-column prop="qty" label="标准起配" width="88" align="right" />
        <el-table-column prop="full_qty" label="规模参考" width="88" align="right" />
        <el-table-column prop="unit_price" label="单价" width="105" align="right" />
        <el-table-column prop="subtotal" label="标配小计" width="115" align="right" />
        <el-table-column prop="full_subtotal" label="规模小计" width="115" align="right" />
      </template>

      <template v-else-if="sheetKey === 'brands'">
        <el-table-column prop="manufacturer" label="厂商" min-width="210" />
        <el-table-column prop="tier_label" label="商业/开源梯队" width="150" />
        <el-table-column prop="coefficient" label="梯队系数" width="95" align="right" />
        <el-table-column prop="device_count" label="总记录数" width="90" align="right" />
        <el-table-column prop="priced_count" label="独立计价数" width="100" align="right" />
        <el-table-column prop="note" label="拼写纠偏与归属核查说明" min-width="260" />
        <el-table-column label="操作" width="76" align="center" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openEditBrand(row)">调系数</el-button>
          </template>
        </el-table-column>
      </template>

      <template v-else>
        <el-table-column prop="standard_id" label="标准ID" width="105" />
        <el-table-column prop="software_nature" label="软件属性" width="145" />
        <el-table-column prop="software_family" label="报价族" width="145" />
        <el-table-column prop="manufacturer" label="厂商" width="165" />
        <el-table-column prop="model" label="原表型号" min-width="175" />
        <el-table-column prop="canonical_name" label="标准名纠偏" min-width="200" />
        <el-table-column prop="template_id" label="模板ID" width="155" />
        <el-table-column prop="standard_price" label="标准参考价" width="110" align="right" />
        <el-table-column prop="full_price" label="规模参考价" width="110" align="right" />
        <el-table-column prop="original_price" label="原表价格" width="105" align="right" />
        <el-table-column prop="lifecycle_status" label="生命周期" width="125" />
      </template>
    </el-table>

    <el-dialog v-model="paramDialog" title="调整软件定价规则参数（实时联动全库）" width="460px" append-to-body>
      <el-form v-if="editingParam" label-width="92px" size="small">
        <el-form-item label="参数名">
          <el-input :model-value="editingParam.name" disabled />
        </el-form-item>
        <el-form-item label="参数说明">
          <el-input v-model="editingParam.label" />
        </el-form-item>
        <el-form-item label="参数值">
          <el-input-number v-model="editingParam.value" :min="0" :step="100" style="width: 100%" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="editingParam.note" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="toolbar-actions" style="justify-content: flex-end">
          <el-button @click="paramDialog = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="saveParam">保存并重算</el-button>
        </div>
      </template>
    </el-dialog>

    <el-dialog v-model="brandDialog" title="调整软件厂商梯队系数" width="440px" append-to-body>
      <el-form v-if="editingBrand" label-width="92px" size="small">
        <el-form-item label="厂商">
          <el-input :model-value="editingBrand.manufacturer" disabled />
        </el-form-item>
        <el-form-item label="梯队名称">
          <el-input v-model="editingBrand.tier_label" />
        </el-form-item>
        <el-form-item label="品牌系数">
          <el-input-number v-model="editingBrand.coefficient" :min="0.5" :max="2.0" :step="0.05" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="editingBrand.note" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="toolbar-actions" style="justify-content: flex-end">
          <el-button @click="brandDialog = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="saveBrand">保存并重算</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const props = defineProps<{ sheetKey: string }>()
const API_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002').replace(/\/$/, '')

const loading = ref(false)
const saving = ref(false)
const rows = ref<any[]>([])
const search = ref('')

const paramDialog = ref(false)
const editingParam = ref<any>(null)
const brandDialog = ref(false)
const editingBrand = ref<any>(null)

const filteredRows = computed(() => {
  const kw = search.value.trim().toLowerCase()
  if (!kw) return rows.value
  return rows.value.filter(r => JSON.stringify(r).toLowerCase().includes(kw))
})

async function loadData() {
  loading.value = true
  try {
    if (props.sheetKey === 'devices') {
      const { data } = await axios.get(`${API_URL}/api/software-pricing/devices`, { params: { page: 1, page_size: 200 } })
      rows.value = data.items || []
    } else {
      const { data } = await axios.get(`${API_URL}/api/software-pricing/${props.sheetKey}`)
      rows.value = Array.isArray(data) ? data : []
    }
  } finally {
    loading.value = false
  }
}

function openEditParam(row: any) {
  editingParam.value = { ...row }
  paramDialog.value = true
}

async function saveParam() {
  if (!editingParam.value) return
  saving.value = true
  try {
    await axios.put(`${API_URL}/api/software-pricing/params/${editingParam.value.id}`, {
      label: editingParam.value.label,
      value: editingParam.value.value,
      note: editingParam.value.note,
    })
    paramDialog.value = false
    ElMessage.success('参数已更新并实时联动生效')
    await loadData()
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  } finally {
    saving.value = false
  }
}

function openEditBrand(row: any) {
  editingBrand.value = { ...row }
  brandDialog.value = true
}

async function saveBrand() {
  if (!editingBrand.value) return
  saving.value = true
  try {
    await axios.put(`${API_URL}/api/software-pricing/brands/${editingBrand.value.id}`, {
      tier_label: editingBrand.value.tier_label,
      coefficient: editingBrand.value.coefficient,
      note: editingBrand.value.note,
    })
    brandDialog.value = false
    ElMessage.success('厂商系数已更新并实时联动生效')
    await loadData()
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  } finally {
    saving.value = false
  }
}

function exportExcel() {
  window.open(`${API_URL}/api/software-pricing/export`, '_blank')
}

watch(() => props.sheetKey, loadData)
onMounted(loadData)
</script>

<style scoped>
.sw-sheet { display: flex; flex-direction: column; gap: 12px; height: 100%; }
.sheet-toolbar { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.toolbar-actions { display: flex; gap: 12px; align-items: center; }
</style>

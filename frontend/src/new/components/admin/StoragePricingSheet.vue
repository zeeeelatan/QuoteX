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
        <el-button type="primary" :loading="loading" @click="load()">
          <span class="material-symbols-outlined btn-ico">refresh</span>刷新
        </el-button>
        <el-button type="success" @click="exportWorkbook">
          <span class="material-symbols-outlined btn-ico">download</span>导出工作簿
        </el-button>
        <el-button type="warning" :loading="importing" @click="fileInput?.click()">
          <span class="material-symbols-outlined btn-ico">upload_file</span>导入工作簿
        </el-button>
        <input ref="fileInput" type="file" accept=".xlsx,.xlsm" class="hidden-input" @change="handleImport" />
        <el-button v-if="sheetKey === 'params'" type="primary" plain @click="openCreateParam">
          <span class="material-symbols-outlined btn-ico">add</span>新增行
        </el-button>
        <el-button v-if="sheetKey === 'boms'" type="warning" @click="openAddBom">
          <span class="material-symbols-outlined btn-ico">add</span>新增 BOM 行
        </el-button>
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
      <span>共 <strong>{{ sheetKey === 'devices' ? total : (sheetKey === 'params' ? filteredRows.filter(r => !r.is_section).length : filteredRows.length) }}</strong> 行</span>
      <span class="legend"><i class="dot editable"></i>可编辑（直接修改后回车/失焦保存）</span>
      <span class="legend"><i class="dot computed"></i>公式计算</span>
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
            <th style="width:150px">参数名 ✎</th>
            <th style="width:200px">说明 ✎</th>
            <th style="width:220px">值 / 公式 ✎</th>
            <th class="al-right computed" style="width:120px">计算结果</th>
            <th class="al-right computed" style="width:76px">被引用</th>
            <th>依据与备注 ✎</th>
            <th style="width:56px">操作</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="r in filteredRows" :key="r.id">
            <tr v-if="r.is_section" class="section-row">
              <td colspan="7">{{ r.label || r.section }}</td>
            </tr>
            <tr v-else>
              <td class="editable">
                <input class="cell-input mono" :value="r.name || ''" @change="saveParam(r, { name: ($event.target as HTMLInputElement).value })" />
              </td>
              <td class="editable">
                <input class="cell-input" :value="r.label || ''" @change="saveParam(r, { label: ($event.target as HTMLInputElement).value })" />
              </td>
              <td class="editable">
                <input
                  class="cell-input mono"
                  :value="r.formula || (r.value ?? '')"
                  @change="saveParamValue(r, ($event.target as HTMLInputElement).value)"
                />
              </td>
              <td class="al-right computed mono">
                <span v-if="r.error" class="err" :title="r.error">错误</span>
                <span v-else>{{ r.computed != null ? r.computed : (r.computed_value != null ? r.computed_value : '—') }}</span>
              </td>
              <td class="al-right computed">{{ r.used_by ?? 0 }}</td>
              <td class="editable">
                <input class="cell-input" :value="r.note || ''" @change="saveParam(r, { note: ($event.target as HTMLInputElement).value })" />
              </td>
              <td>
                <button type="button" class="icon-btn danger" title="删除" @click="removeParam(r)">删除</button>
              </td>
            </tr>
          </template>
        </tbody>
      </table>

      <!-- 2. 部件库 -->
      <table v-else-if="sheetKey === 'parts'" class="sheet-table">
        <thead>
          <tr>
            <th style="width:160px">部件 PN</th>
            <th style="width:100px">部件类</th>
            <th style="width:96px">层级 ✎</th>
            <th style="width:170px">所属规格件 ✎</th>
            <th style="width:100px">品牌 ✎</th>
            <th style="width:220px">说明</th>
            <th style="width:220px">类别参数 ✎</th>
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
            <td class="editable">
              <select class="cell-select" :value="r.layer || ''" @change="savePartLayer(r, ($event.target as HTMLSelectElement).value)">
                <option value="" disabled>未标注</option>
                <option v-for="l in PART_LAYERS" :key="l" :value="l">{{ l }}</option>
              </select>
              <div v-if="r.layer === '规格件' && r.child_count" class="muted small-note">{{ r.child_count }} 个具体件</div>
            </td>
            <td :class="{ editable: r.layer === '具体件' }">
              <select
                v-if="r.layer === '具体件'"
                class="cell-select mono"
                :value="r.spec_pn || ''"
                @change="savePart(r, { spec_pn: ($event.target as HTMLSelectElement).value })"
              >
                <option value="" disabled>选择规格件</option>
                <option v-for="s in specOptions(r.part_class)" :key="s.pn" :value="s.pn">{{ s.pn }}</option>
              </select>
              <span v-else class="muted">—</span>
            </td>
            <td :class="{ editable: r.layer !== '规格件' }">
              <input
                v-if="r.layer !== '规格件'"
                class="cell-input"
                :value="r.brand || ''"
                @change="savePart(r, { brand: ($event.target as HTMLInputElement).value })"
              />
              <span v-else class="muted">—</span>
            </td>
            <td>
              {{ r.description }}
              <div v-if="r.layer === '规格件' && r.spec_name" class="muted small-note">规格名：{{ r.spec_name }}</div>
            </td>
            <td class="editable attr-cell" @click="openAttrs(r)">
              <span v-if="attrSummary(r)">{{ attrSummary(r) }}</span>
              <span v-else class="err">未填写</span>
            </td>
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
            <td class="al-right computed mono strong">
              <span v-if="r.standard_price == null" class="manual" :title="r.formula_error || r.price_basis">{{ r.price_basis || '需人工定价' }}</span>
              <span v-else>{{ fmtMoney(r.standard_price) }}</span>
            </td>
            <td class="al-right computed mono">
              <span v-if="r.full_price == null" class="manual">{{ r.price_basis || '需人工定价' }}</span>
              <span v-else>{{ fmtMoney(r.full_price) }}</span>
            </td>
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

    <!-- 新增推算规则 -->
    <el-dialog v-model="createParamOpen" title="新增 · 推算规则" width="480px" class="sto-pricing-dialog" modal-class="sto-pricing-overlay">
      <div class="form-grid">
        <label>参数名</label>
        <input v-model="paramDraft.name" class="cell-input" placeholder="如 P_STO_NEW，字母开头，只含字母数字下划线" />
        <label>说明</label>
        <input v-model="paramDraft.label" class="cell-input" />
        <label>所属分组</label>
        <input v-model="paramDraft.section" class="cell-input" />
        <label>值或公式</label>
        <input v-model="paramDraft.formula" class="cell-input mono" placeholder="如 1.1 或 =P_STO_CACHE32*2" />
        <label>备注</label>
        <input v-model="paramDraft.note" class="cell-input" />
      </div>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="createParamOpen = false">取消</el-button>
          <el-button type="primary" @click="submitCreateParam">确定新增</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 类别参数弹窗 -->
    <el-dialog v-model="attrOpen" :title="`类别参数 · ${attrPart?.pn || ''}`" width="520px" class="sto-pricing-dialog" modal-class="sto-pricing-overlay">
      <div v-if="attrPart" class="form-grid">
        <template v-for="d in attrDefs" :key="d.param_key">
          <label>{{ d.label }}<template v-if="d.unit">（{{ d.unit }}）</template><span v-if="d.is_required" class="err"> *</span><span v-if="d.is_spec_basis" class="muted"> 规格依据</span></label>
          <el-select v-if="d.value_type === '枚举'" v-model="attrDraft[d.param_key]" clearable placeholder="请选择">
            <el-option v-for="v in d.enum_values || []" :key="v" :label="v" :value="v" />
          </el-select>
          <el-input-number v-else-if="d.value_type === '数值'" v-model="attrDraft[d.param_key]" :min="0" controls-position="right" />
          <el-switch v-else-if="d.value_type === '布尔'" v-model="attrDraft[d.param_key]" />
          <el-input v-else v-model="attrDraft[d.param_key]" clearable />
        </template>
        <p v-if="!attrDefs.length" class="err">类别「{{ attrPart.part_class }}」没有类别参数定义</p>
      </div>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="attrOpen = false">取消</el-button>
          <el-button type="primary" @click="submitAttrs">保存</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 新增 BOM 弹窗 -->
    <el-dialog v-model="addBomOpen" title="新增标准配置 BOM 行" width="460px" class="sto-pricing-dialog" modal-class="sto-pricing-overlay">
      <div class="form-grid">
        <label>模板 ID</label>
        <select v-model="bomDraft.template_id" class="filter-select">
          <option v-for="t in templateOptions" :key="t.template_id" :value="t.template_id">{{ t.template_id }} · {{ t.name }}</option>
        </select>
        <label>部件 PN</label>
        <select v-model="bomDraft.pn" class="filter-select">
          <option v-for="p in partOptions.filter(p => p.layer === '规格件')" :key="p.pn" :value="p.pn">{{ p.pn }} · {{ p.description }}</option>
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
import { ElMessage, ElMessageBox } from 'element-plus'

const props = defineProps<{ sheetKey: string }>()
const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002'

const CHAIN_STEPS = ['推算规则', '部件库', '标准配置模板', '标准配置BOM', '品牌系数', '存储设备库']

const META_MAP: Record<string, { title: string; icon: string; step: number; intro: string }> = {
  params: { title: '推算规则', icon: 'functions', step: 0, intro: '命名参数是整条价格链的源头。数值可直接改，也可输入以 = 开头的公式（支持四则运算、括号、ROUND/MIN/MAX/ABS 与其他参数名）。修改后自动联动部件库、模板与存储设备参考价。' },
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
const createParamOpen = ref(false)
const paramDraft = ref({ name: '', label: '', section: '', formula: '', note: '' })
const fileInput = ref<HTMLInputElement | null>(null)
const importing = ref(false)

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
      if (props.sheetKey === 'parts' && !Object.keys(classParams.value).length) await loadClassParams()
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

async function saveParam(r: any, payload: Record<string, any>) {
  try {
    const res = await axios.put(`${API_URL}/api/storage-pricing/params/${r.id}`, payload)
    lastImpact.value = res.data.impact
    ElMessage.success('参数已更新并实时重算')
    await load()
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e?.response?.data?.detail || e.message}`)
  }
}

async function saveParamValue(r: any, raw: string) {
  const s = raw.trim()
  if (s.startsWith('=')) {
    await saveParam(r, { formula: s, value: null })
    return
  }
  if (s === '') {
    await saveParam(r, { formula: null, value: null })
    return
  }
  const num = Number(s.replace(/,/g, ''))
  if (Number.isNaN(num)) return ElMessage.warning('请输入有效数字或以 = 开头的公式')
  await saveParam(r, { formula: null, value: num })
}

function openCreateParam() {
  paramDraft.value = { name: '', label: '', section: groupFilter.value || '', formula: '', note: '' }
  createParamOpen.value = true
}

async function submitCreateParam() {
  const d = paramDraft.value
  if (!d.name.trim()) return ElMessage.warning('请填写参数名')
  const payload: Record<string, any> = { name: d.name.trim(), label: d.label || null, section: d.section || null, note: d.note || null }
  const raw = (d.formula || '').trim()
  if (raw.startsWith('=')) payload.formula = raw
  else if (raw) {
    const num = Number(raw.replace(/,/g, ''))
    if (Number.isNaN(num)) return ElMessage.warning('值或公式：请输入数字，或以 = 开头的公式')
    payload.value = num
  }
  try {
    const res = await axios.post(`${API_URL}/api/storage-pricing/params`, payload)
    lastImpact.value = res.data.impact
    createParamOpen.value = false
    ElMessage.success('参数已新增')
    await load()
  } catch (e: any) {
    ElMessage.error(`新增失败: ${e?.response?.data?.detail || e.message}`)
  }
}

async function removeParam(r: any) {
  try {
    await ElMessageBox.confirm(`确定删除「${r.name || r.label}」吗？相关公式与设备价格会立即重算。`, '删除确认', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    const res = await axios.delete(`${API_URL}/api/storage-pricing/params/${r.id}`)
    lastImpact.value = res.data.impact
    ElMessage.success('参数已删除')
    await load()
  } catch (e: any) {
    ElMessage.error(`删除失败: ${e?.response?.data?.detail || e.message}`)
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

const PART_LAYERS = ['规格件', '具体件', '独有件'] as const

interface ClassParamDef {
  param_key: string
  label: string
  unit?: string | null
  value_type: '数值' | '枚举' | '文本' | '布尔'
  enum_values?: string[] | null
  is_required: boolean
  is_spec_basis: boolean
}

const classParams = ref<Record<string, ClassParamDef[]>>({})
const attrOpen = ref(false)
const attrPart = ref<any | null>(null)
const attrDraft = ref<Record<string, any>>({})
const attrDefs = computed(() => (attrPart.value && classParams.value[attrPart.value.part_class]) || [])

async function loadClassParams() {
  const res = await axios.get(`${API_URL}/api/storage-pricing/part-class-params`)
  classParams.value = res.data.classes || {}
}

function specOptions(partClass: string) {
  return rows.value.filter(p => p.layer === '规格件' && p.part_class === partClass)
}

function attrSummary(r: any) {
  const defs = classParams.value[r.part_class] || []
  const attrs = r.attrs || {}
  return defs
    .filter(d => attrs[d.param_key] !== undefined && attrs[d.param_key] !== null && attrs[d.param_key] !== '')
    .map(d => {
      const v = attrs[d.param_key]
      if (d.value_type === '布尔') return v ? d.label : `无${d.label}`
      return `${v}${d.unit && d.value_type === '数值' ? d.unit : ''}`
    })
    .join(' · ')
}

async function savePartLayer(r: any, layer: string) {
  const payload: Record<string, any> = { layer }
  if (layer !== '具体件') payload.spec_pn = null
  if (layer === '规格件') payload.brand = null
  await savePart(r, payload)
}

function openAttrs(r: any) {
  attrPart.value = r
  attrDraft.value = { ...(r.attrs || {}) }
  attrOpen.value = true
}

async function submitAttrs() {
  const missing = attrDefs.value.filter(d => {
    const v = attrDraft.value[d.param_key]
    return d.is_required && (v === undefined || v === null || v === '')
  })
  if (missing.length) return ElMessage.warning(`请填写：${missing.map(d => d.label).join('、')}`)
  const attrs: Record<string, any> = {}
  for (const d of attrDefs.value) {
    const v = attrDraft.value[d.param_key]
    if (v === undefined || v === null || v === '') continue
    if (d.value_type === '数值' && Number.isNaN(Number(v))) return ElMessage.warning(`${d.label} 应为数值`)
    attrs[d.param_key] = d.value_type === '数值' ? Number(v) : v
  }
  await savePart(attrPart.value, { attrs })
  attrOpen.value = false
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
  const firstSpec = partOptions.value.find(p => p.layer === '规格件')
  if (firstSpec) bomDraft.value.pn = firstSpec.pn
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

async function handleImport(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  try {
    await ElMessageBox.confirm(
      '导入会按工作簿更新推算规则与部件库单价/公式，不会清空存储设备库。是否继续？',
      '导入工作簿',
      { type: 'warning', confirmButtonText: '导入', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  const form = new FormData()
  form.append('file', file)
  importing.value = true
  try {
    const res = await axios.post(`${API_URL}/api/storage-pricing/import`, form)
    ElMessage.success(`导入完成：更新参数 ${res.data.params_updated || 0} 条，新增 ${res.data.params_created || 0} 条`)
    await load()
  } catch (err: any) {
    ElMessage.error(`导入失败: ${err?.response?.data?.detail || err.message}`)
  } finally {
    importing.value = false
  }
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
.sto-sheet {
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: 100%;
  min-height: 0;
  color: #e2e8f0;
  letter-spacing: 0.01em;
}

.actions {
  display: flex;
  gap: 12px;
  align-items: center;
}

.sheet-intro {
  display: flex;
  gap: 14px;
  padding: 14px 16px;
  border-radius: 10px;
  background: linear-gradient(120deg, rgba(19, 91, 236, 0.14), rgba(30, 41, 59, 0.6) 55%);
  border: 1px solid #334155;
}

.intro-icon {
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(19, 91, 236, 0.22);
  color: #93b4ff;
}

.intro-body { min-width: 0; flex: 1; }

.intro-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.intro-head h2 {
  margin: 0;
  font-size: 1rem;
  font-weight: 600;
  color: #f1f5f9;
  letter-spacing: 0.04em;
}

.intro-body p {
  margin: 6px 0 0;
  font-size: 0.82rem;
  line-height: 1.7;
  color: #94a3b8;
  max-width: 980px;
}

.chain { display: flex; align-items: center; gap: 2px; flex-wrap: wrap; }

.chain-step {
  font-size: 0.72rem;
  padding: 2px 9px;
  border-radius: 999px;
  color: #64748b;
  border: 1px solid transparent;
  white-space: nowrap;
}

.chain-step.past { color: #94a3b8; }
.chain-step.on { color: #dbe6ff; background: rgba(19, 91, 236, 0.28); border-color: rgba(19, 91, 236, 0.55); }
.chain-arrow { font-size: 0.95rem; color: #475569; }

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.btn-ico { font-size: 1.05rem; margin-right: 4px; }
.hidden-input { display: none; }

.toolbar :deep(.el-button.is-plain.el-button--primary) {
  background: transparent;
  color: #93b4ff;
  border-color: rgba(19, 91, 236, 0.6);
}

.filter-select {
  background: #1e293b;
  border: 1px solid #334155;
  color: #e2e8f0;
  border-radius: 6px;
  padding: 7px 10px;
  font-size: 0.85rem;
  max-width: 280px;
  font-family: inherit;
}

.search-box {
  display: flex;
  align-items: center;
  gap: 6px;
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 6px;
  padding: 6px 10px;
}

.search-box .material-symbols-outlined { font-size: 1.1rem; color: #64748b; }

.search-box input {
  background: transparent;
  border: none;
  color: #e2e8f0;
  font-size: 0.85rem;
  width: 220px;
  outline: none;
  font-family: inherit;
}

.search-box input::placeholder { color: #64748b; }

.status-line {
  display: flex;
  align-items: center;
  gap: 18px;
  font-size: 0.78rem;
  color: #94a3b8;
  flex-wrap: wrap;
}

.status-line strong { color: #f1f5f9; font-variant-numeric: tabular-nums; }
.legend { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
.dot.editable { background: #1e293b; border: 1px dashed #64748b; }
.dot.computed { background: rgba(16, 185, 129, 0.18); border: 1px solid rgba(16, 185, 129, 0.5); }

.impact {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #fbbf24;
  margin-left: auto;
}

.impact.zero { color: #94a3b8; }
.impact .material-symbols-outlined { font-size: 1rem; }

.table-wrap {
  flex: 1;
  min-height: 320px;
  overflow: auto;
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 8px;
  transition: opacity 0.15s;
}

.table-wrap.busy { opacity: 0.6; }

.sheet-table {
  width: max-content;
  min-width: 100%;
  border-collapse: separate;
  border-spacing: 0;
}

.sheet-table th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: #0f172a;
  padding: 10px 12px;
  font-size: 0.74rem;
  font-weight: 600;
  color: #94a3b8;
  letter-spacing: 0.05em;
  white-space: nowrap;
  border-bottom: 1px solid #334155;
  text-align: left;
}

.sheet-table th.computed { color: #6ee7b7; }

.sheet-table td {
  padding: 8px 12px;
  font-size: 0.83rem;
  line-height: 1.5;
  border-bottom: 1px solid rgba(51, 65, 85, 0.75);
  vertical-align: middle;
  background: #1e293b;
  color: #e2e8f0;
}

.sheet-table strong { color: #f1f5f9; font-weight: 600; }

.al-right { text-align: right !important; }

.sheet-table tbody tr:hover td { background: #233149; }
.sheet-table td.computed { background: rgba(16, 185, 129, 0.06); }
.sheet-table tbody tr:hover td.computed { background: rgba(16, 185, 129, 0.11); }
.sheet-table td.editable { cursor: text; }
.sheet-table td.editable:hover { box-shadow: inset 0 0 0 1px rgba(100, 116, 139, 0.7); }

.section-row td {
  background: #172033 !important;
  color: #93b4ff;
  font-weight: 600;
  font-size: 0.8rem;
  letter-spacing: 0.04em;
  padding: 9px 12px;
}

.mono {
  font-family: "JetBrains Mono", "SFMono-Regular", Menlo, monospace;
  font-size: 0.78rem;
}

.err { color: #f87171; display: inline-flex; align-items: center; gap: 2px; cursor: help; font-weight: 600; }
.manual { color: #fbbf24; font-weight: 600; }
.muted { color: #94a3b8; font-size: 0.78rem; }
.small-note { display: block; font-size: 0.72rem; margin-top: 2px; }
.attr-cell { cursor: pointer; font-size: 0.78rem; }
.strong { font-weight: 600; color: #dbe6ff; }

.icon-btn {
  background: transparent;
  border: none;
  color: #64748b;
  padding: 3px;
  border-radius: 4px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  font-size: 0.78rem;
  font-family: inherit;
}

.icon-btn.danger:hover { color: #ef4444; background: rgba(239, 68, 68, 0.12); }

.sheet-table :deep(.el-button.is-link.el-button--danger) {
  color: #f87171;
}

.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 6px;
  background: rgba(19, 91, 236, 0.18);
  color: #93b4ff;
  font-size: 0.72rem;
  font-weight: 600;
}

.nature-tag {
  display: inline-block;
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 0.72rem;
  font-weight: 600;
}

.nature-tag.ok { background: rgba(16, 185, 129, 0.16); color: #6ee7b7; }
.nature-tag.warn { background: rgba(251, 191, 36, 0.16); color: #fbbf24; }

.badge-base {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(19, 91, 236, 0.22);
  color: #93b4ff;
  font-size: 0.72rem;
}

.cell-input {
  width: 100%;
  padding: 4px 6px;
  border: 1px solid transparent;
  border-radius: 4px;
  background: transparent;
  font-size: 0.83rem;
  color: #f8fafc;
  font-family: inherit;
  box-sizing: border-box;
  outline: none;
}

.cell-input::placeholder { color: #64748b; }
.cell-input:focus { border-color: #135bec; background: #0f172a; }
.cell-input.mono { font-family: "JetBrains Mono", "SFMono-Regular", Menlo, monospace; font-size: 0.78rem; }
.cell-input.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-family: "JetBrains Mono", "SFMono-Regular", Menlo, monospace;
  font-size: 0.78rem;
}

.cell-select {
  width: 100%;
  padding: 4px 6px;
  border: 1px solid #334155;
  border-radius: 4px;
  background: #0f172a;
  font-size: 0.82rem;
  color: #e2e8f0;
  font-family: inherit;
  outline: none;
}

.cell-select:focus { border-color: #135bec; }

.ratio-ok { color: #34d399; font-weight: 600; }
.ratio-warn { color: #f87171; font-weight: 600; }

.pager {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 12px;
  color: #94a3b8;
  font-size: 0.85rem;
}

.pager :deep(.el-button), .dialog-footer :deep(.el-button:not(.el-button--primary)) {
  background: #334155;
  border-color: #334155;
  color: #e2e8f0;
}

.pager :deep(.el-button.is-disabled) {
  background: #1e293b;
  color: #475569;
}

.form-grid {
  display: grid;
  grid-template-columns: 90px 1fr;
  gap: 12px;
  align-items: center;
  font-size: 0.82rem;
  color: #94a3b8;
}

.form-grid .cell-input,
.form-grid .filter-select {
  background: #0f172a;
  border: 1px solid #334155;
  border-radius: 6px;
  color: #e2e8f0;
  padding: 8px 10px;
  font-size: 0.85rem;
  max-width: none;
}

.form-grid .cell-input:focus,
.form-grid .filter-select:focus { border-color: #135bec; }

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>

<style>
/* el-dialog 默认挂到 body，需非 scoped 才能罩住弹窗铬，类名限定在存储定价模型 */
.sto-pricing-overlay {
  background: rgba(0, 0, 0, 0.65) !important;
}

.sto-pricing-dialog {
  background: #1e293b !important;
  border: 1px solid #334155;
  border-radius: 10px;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
}

.sto-pricing-dialog .el-dialog__header {
  padding: 14px 20px;
  margin-right: 0;
  border-bottom: 1px solid #334155;
}

.sto-pricing-dialog .el-dialog__title {
  font-size: 1rem;
  color: #f1f5f9;
  font-weight: 600;
  letter-spacing: 0.03em;
}

.sto-pricing-dialog .el-dialog__headerbtn .el-dialog__close {
  color: #94a3b8;
}

.sto-pricing-dialog .el-dialog__headerbtn:hover .el-dialog__close {
  color: #f1f5f9;
}

.sto-pricing-dialog .el-dialog__body {
  padding: 18px 20px;
  color: #e2e8f0;
}

.sto-pricing-dialog .el-dialog__footer {
  padding: 12px 20px;
  border-top: 1px solid #334155;
}
</style>

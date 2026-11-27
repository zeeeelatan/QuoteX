<template>
  <div v-if="specId != null" class="spec-detail-mask" @click.self="close">
    <aside class="spec-detail-drawer">
      <header class="drawer-head">
        <div>
          <div class="drawer-badges">
            <span v-if="spec?.device_category" class="cat-badge">{{ spec.device_category }}</span>
            <span v-if="spec?.collection_result" class="status-badge" :class="statusClass(spec.collection_result)">
              {{ statusLabel(spec.collection_result) }}
            </span>
          </div>
          <h2>{{ spec?.model || '加载中…' }}</h2>
          <p v-if="spec?.manufacturer">
            {{ spec.manufacturer }}<template v-if="spec.series"> · {{ spec.series }}</template>
          </p>
        </div>
        <button type="button" class="icon-close" title="关闭并返回型号详情" @click="close">
          <span class="material-symbols-outlined">close</span>
        </button>
      </header>

      <div v-if="loading" class="state-box compact">
        <div class="spinner"></div>
      </div>

      <template v-else-if="spec">
        <div class="drawer-meta">
          <div v-if="spec.product_code"><label>编号</label><span>{{ spec.product_code }}</span></div>
          <div v-if="spec.batch"><label>批次</label><span>{{ spec.batch }}</span></div>
          <div v-if="spec.site"><label>站点</label><span>{{ spec.site }}</span></div>
          <div v-if="spec.collect_date"><label>采集日期</label><span>{{ spec.collect_date }}</span></div>
          <div v-if="spec.channel_type"><label>渠道</label><span>{{ spec.channel_type }}</span></div>
          <div v-if="spec.pdf_filename" class="full">
            <label>规格文件</label>
            <div class="pdf-row">
              <span class="pdf-name" :title="spec.pdf_filename">{{ pdfDisplayName(spec.pdf_filename) }}</span>
              <el-button
                v-if="spec.has_pdf"
                type="success"
                size="small"
                @click="downloadPdf(spec)"
              >下载 PDF</el-button>
              <span v-else class="pdf-missing">文件未入库</span>
            </div>
          </div>
          <div v-if="spec.page_url" class="full">
            <label>页面地址</label>
            <a :href="spec.page_url" target="_blank" rel="noopener">{{ spec.page_url }}</a>
          </div>
          <div v-if="spec.remark" class="full"><label>备注</label><span>{{ spec.remark }}</span></div>
        </div>

        <div v-if="!spec.fields?.length" class="empty-spec">
          <span class="material-symbols-outlined">pending_actions</span>
          <h3>{{ emptyTitle(spec.collection_result) }}</h3>
          <p>{{ emptyHint(spec.collection_result) }}</p>
        </div>

        <div v-else class="spec-sections">
          <div v-for="sec in spec.sections" :key="sec.name" class="spec-section">
            <button type="button" class="section-toggle" @click="toggleSection(sec.name)">
              <span>{{ sec.name }}</span>
              <span class="section-meta">
                {{ sec.fields.length }} 项
                <span class="material-symbols-outlined" :class="{ open: sectionOpen[sec.name] !== false }">expand_more</span>
              </span>
            </button>
            <table v-show="sectionOpen[sec.name] !== false">
              <tbody>
                <tr v-for="f in sec.fields" :key="f.id">
                  <th>{{ f.field_name }}</th>
                  <td>{{ f.field_value }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>

      <div v-else class="empty-spec">
        <span class="material-symbols-outlined">error_outline</span>
        <h3>未能加载规格详情</h3>
        <p>请稍后重试或关闭返回型号详情。</p>
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import api from '../../../api'

const props = defineProps<{ specId: number | null }>()
const emit = defineEmits<{ (e: 'close'): void }>()

type SpecDetail = {
  id: number
  batch?: string
  product_code?: string
  manufacturer?: string
  series?: string
  model?: string
  device_category?: string
  collection_result?: string
  site?: string
  page_url?: string
  collect_date?: string
  channel_type?: string
  pdf_filename?: string
  field_count?: number
  remark?: string
  has_pdf?: boolean
  fields?: Array<{ id: number; section?: string; field_name: string; field_value: string }>
  sections?: Array<{ name: string; fields: Array<{ id: number; field_name: string; field_value: string }> }>
}

const spec = ref<SpecDetail | null>(null)
const loading = ref(false)
const sectionOpen = reactive<Record<string, boolean>>({})

function close() {
  emit('close')
}

function statusLabel(result?: string) {
  if (!result) return '未知'
  if (result.startsWith('已提取')) return result === '已提取' ? '已提取' : result
  if (result === '无官方规格页') return '无官方规格页'
  if (result === '未收集') return '未收集'
  return result
}

function statusClass(result?: string) {
  if (result?.startsWith('已提取')) return 'is-ok'
  if (result === '无官方规格页') return 'is-empty'
  if (result === '未收集') return 'is-pending'
  return ''
}

function emptyTitle(result?: string) {
  if (result === '未收集') return '规格尚未采集'
  if (result === '无官方规格页') return '未找到官方规格页'
  return '暂无规格字段'
}

function emptyHint(result?: string) {
  if (result === '未收集') return '该型号在采集批次中，但规格表尚未落行，后续可在此补充。'
  if (result === '无官方规格页') return '已检索官方渠道但未找到可用规格表，保留占位便于复查。'
  return '当前没有可展示的官网字段原文。'
}

function toggleSection(name: string) {
  sectionOpen[name] = sectionOpen[name] === false
}

function pdfDisplayName(path?: string) {
  if (!path) return ''
  const parts = path.replace(/\\/g, '/').split('/')
  return parts[parts.length - 1] || path
}

function downloadPdf(item: SpecDetail) {
  if (!item?.id || !item.has_pdf) return
  const base = (api.defaults.baseURL || '').replace(/\/$/, '')
  window.open(`${base}/device-specs/${item.id}/pdf`, '_blank')
}

async function loadSpec(id: number | null) {
  if (id == null) {
    spec.value = null
    return
  }
  loading.value = true
  spec.value = null
  Object.keys(sectionOpen).forEach(k => delete sectionOpen[k])
  try {
    const data = (await api.get(`/device-specs/${id}`)) as unknown as SpecDetail
    if (props.specId !== id) return
    spec.value = data
    ;(data?.sections || []).forEach(sec => {
      sectionOpen[sec.name] = true
    })
  } catch {
    if (props.specId === id) spec.value = null
  } finally {
    if (props.specId === id) loading.value = false
  }
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && props.specId != null) {
    close()
  }
}

watch(() => props.specId, id => {
  loadSpec(id)
}, { immediate: true })

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<style scoped>
.spec-detail-mask {
  --panel: #161d2a;
  --line: #2a3548;
  --text: #e8eef8;
  --muted: #8fa0b8;
  --accent: #2f6fed;
  position: fixed;
  inset: 0;
  background: rgba(6, 10, 16, 0.68);
  z-index: 120;
  display: flex;
  justify-content: flex-end;
}

.spec-detail-drawer {
  width: min(560px, 100vw);
  height: 100%;
  background: #121925;
  border-left: 1px solid var(--line);
  overflow: auto;
  padding: 1.15rem 1.15rem 2rem;
  box-shadow: -18px 0 40px rgba(0, 0, 0, 0.45);
  color: var(--text);
}

.drawer-head {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1rem;
}

.drawer-head h2 {
  margin: 0.45rem 0 0.2rem;
  font-size: 1.35rem;
}

.drawer-head p {
  margin: 0;
  color: var(--muted);
}

.drawer-badges {
  display: flex;
  gap: 0.4rem;
  flex-wrap: wrap;
}

.cat-badge {
  display: inline-block;
  padding: 0.14rem 0.5rem;
  border-radius: 999px;
  font-size: 0.72rem;
  background: rgba(47, 111, 237, 0.16);
  color: #9cbcff;
  border: 1px solid rgba(47, 111, 237, 0.35);
}

.status-badge {
  display: inline-block;
  padding: 0.14rem 0.5rem;
  border-radius: 999px;
  font-size: 0.72rem;
  border: 1px solid var(--line);
  color: var(--muted);
}

.status-badge.is-ok {
  background: rgba(31, 157, 106, 0.16);
  border-color: rgba(31, 157, 106, 0.45);
  color: #63dfaa;
}

.status-badge.is-empty {
  background: rgba(107, 124, 148, 0.16);
  color: #a8b7cc;
}

.status-badge.is-pending {
  background: rgba(201, 133, 26, 0.16);
  border-color: rgba(201, 133, 26, 0.45);
  color: #f0be67;
}

.icon-close {
  border: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  width: 36px;
  height: 36px;
  border-radius: 10px;
  cursor: pointer;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.icon-close:hover {
  color: var(--text);
  border-color: #465773;
}

.state-box {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 140px;
}

.spinner {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: 3px solid rgba(255, 255, 255, 0.12);
  border-top-color: var(--accent);
  animation: spin 0.8s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

.drawer-meta {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.65rem;
  margin-bottom: 1.1rem;
  padding: 0.85rem;
  border-radius: 12px;
  background: var(--panel);
  border: 1px solid var(--line);
}

.drawer-meta div {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 0;
}

.drawer-meta .full { grid-column: 1 / -1; }

.drawer-meta label {
  color: var(--muted);
  font-size: 0.72rem;
}

.drawer-meta span, .drawer-meta a {
  color: var(--text);
  font-size: 0.84rem;
  word-break: break-all;
}

.drawer-meta a { color: #9cbcff; }

.pdf-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.pdf-name {
  flex: 1;
  min-width: 0;
  word-break: break-all;
}

.pdf-missing {
  color: #c4a574 !important;
  font-size: 0.78rem !important;
}

.empty-spec {
  text-align: center;
  padding: 2.5rem 1rem;
  color: var(--muted);
  border: 1px dashed var(--line);
  border-radius: 14px;
}

.empty-spec .material-symbols-outlined {
  font-size: 2rem;
  margin-bottom: 0.4rem;
}

.empty-spec h3 {
  margin: 0.2rem 0;
  color: var(--text);
}

.empty-spec p {
  margin: 0.35rem auto 0;
  max-width: 22rem;
  font-size: 0.85rem;
}

.spec-sections {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.section-toggle {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  margin: 0 0 0.45rem;
  padding: 0.45rem 0.55rem;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.03);
  color: #9cbcff;
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
}

.section-meta {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  color: var(--muted);
  font-size: 0.75rem;
  font-weight: 500;
}

.section-meta .material-symbols-outlined {
  font-size: 1.1rem;
  transition: transform 0.15s;
}

.section-meta .material-symbols-outlined.open {
  transform: rotate(180deg);
}

.spec-section table {
  width: 100%;
  border-collapse: collapse;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 12px;
  overflow: hidden;
}

.spec-section th,
.spec-section td {
  padding: 0.7rem 0.8rem;
  border-bottom: 1px solid var(--line);
  vertical-align: top;
  font-size: 0.84rem;
  text-align: left;
}

.spec-section th {
  width: 36%;
  color: #a9b7cc;
  font-weight: 500;
  background: rgba(255, 255, 255, 0.02);
}

.spec-section tr:last-child th,
.spec-section tr:last-child td {
  border-bottom: none;
}

.spec-section td {
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--text);
}
</style>

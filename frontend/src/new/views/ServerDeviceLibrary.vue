<template>
  <div class="server-device-library">
    <header class="page-hero">
      <div class="hero-inner">
        <div class="hero-copy">
          <p class="eyebrow">设备数据库</p>
          <h1>主机设备库</h1>
          <p class="subtitle">主机型号的分类、机器类型与官方产品定义；整机价按标准配置测算，随「服务器定价模型」实时联动</p>
        </div>
        <div v-if="stats" class="hero-stats">
          <div class="stat-pill">
            <span class="stat-num">{{ fmtInt(stats.total) }}</span>
            <span class="stat-label">型号合计</span>
          </div>
          <div class="stat-pill">
            <span class="stat-num">{{ stats.manufacturers }}</span>
            <span class="stat-label">厂商</span>
          </div>
          <div class="stat-pill ok">
            <span class="stat-num">{{ fmtInt(stats.anchored) }}</span>
            <span class="stat-label">已锚价</span>
          </div>
          <div class="stat-pill info">
            <span class="stat-num">{{ fmtInt(stats.spec_mapped) }}</span>
            <span class="stat-label">已映射规格</span>
          </div>
          <div class="stat-pill warn">
            <span class="stat-num">{{ fmtInt(stats.deviation) }}</span>
            <span class="stat-label">价格偏差较大</span>
          </div>
          <div class="stat-pill warn">
            <span class="stat-num">{{ fmtInt(stats.manual_pricing) }}</span>
            <span class="stat-label">需人工定价</span>
          </div>
        </div>
      </div>

      <div class="search-bar">
        <span class="material-symbols-outlined search-ico">search</span>
        <input
          v-model="keyword"
          type="text"
          placeholder="搜索型号、厂商、系列、机器类型或标准ID…"
          @keydown.enter.prevent="reload(true)"
        />
        <div class="actions">
          <el-button type="primary" @click="reload(true)">搜索</el-button>
          <el-button :loading="loading" @click="refreshData">刷新</el-button>
        </div>
      </div>
    </header>

    <div class="workspace">
      <DeviceFilterRail
        :facet-defs="facetDefs"
        :facet-options="facetOptions"
        :filters="filters"
        :active-filter-count="activeFilterCount"
        :default-open="['manufacturer', 'machine_class', 'lifecycle_status', 'price_deviation']"
        @toggle="toggleFilterValue"
        @clear="clearFilters"
      />

      <section class="results-pane">
        <div class="results-toolbar">
          <div class="count-line">
            共 <strong>{{ fmtInt(total) }}</strong> 个型号
            <span v-if="activeFilterCount" class="muted">· 已选 {{ activeFilterCount }} 组筛选</span>
          </div>
          <div class="toolbar-right">
            <label class="sort-wrap">
              排序
              <select v-model="sortKey" @change="reload(true)">
                <option value="seq_no">默认序号</option>
                <option value="model">型号</option>
                <option value="manufacturer">厂商</option>
                <option value="machine_class">机型类别</option>
                <option value="corrected_price:desc">整机价 高→低</option>
                <option value="corrected_price:asc">整机价 低→高</option>
                <option value="release_date:desc">发布日期 新→旧</option>
              </select>
            </label>
            <div class="view-switch">
              <button type="button" :class="{ on: viewMode === 'table' }" title="列表" @click="viewMode = 'table'">
                <span class="material-symbols-outlined">view_list</span>
              </button>
              <button type="button" :class="{ on: viewMode === 'grid' }" title="卡片" @click="viewMode = 'grid'">
                <span class="material-symbols-outlined">grid_view</span>
              </button>
            </div>
          </div>
        </div>

        <div v-if="loading" class="state-box">
          <div class="spinner"></div>
          <p>正在加载设备数据…</p>
        </div>

        <div v-else-if="loadError" class="state-box">
          <span class="material-symbols-outlined empty-ico">cloud_off</span>
          <p>设备数据加载失败</p>
          <button type="button" class="ghost-btn" @click="refreshData">重新加载</button>
        </div>

        <div v-else-if="!items.length" class="state-box">
          <span class="material-symbols-outlined empty-ico">dns</span>
          <p>没有匹配的型号</p>
          <button type="button" class="ghost-btn" @click="clearFilters">清除筛选</button>
        </div>

        <div v-else-if="viewMode === 'table'" class="list-wrap">
          <table class="device-table">
            <thead>
              <tr>
                <th class="col-model">设备型号</th>
                <th class="col-mfr">厂商</th>
                <th class="col-series">设备系列</th>
                <th class="col-class">机型类别</th>
                <th class="col-type">机器类型</th>
                <th class="col-def">官方产品定义</th>
                <th class="col-life">生命周期</th>
                <th class="col-price">整机参考价(元)</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in items" :key="item.id" :class="lifeClass(item.lifecycle_status)" @click="openDetail(item)">
                <td class="col-model">
                  <div class="model-cell">
                    <div class="thumb" :style="thumbStyle(item.manufacturer)">
                      <img v-if="item.image_url" :src="imgSrc(item.image_thumb_url || item.image_url)" :alt="item.model" loading="lazy" />
                      <template v-else>
                        <span class="material-symbols-outlined">dns</span>
                        <span class="thumb-brand">{{ brandShort(item.manufacturer) }}</span>
                      </template>
                    </div>
                    <div class="model-text">
                      <span class="model-name">{{ item.model }}</span>
                      <span class="model-code">
                        {{ item.standard_id }}
                        <span v-if="item.spec_product_id" class="spec-dot" title="已映射设备规格库"></span>
                      </span>
                    </div>
                  </div>
                </td>
                <td class="col-mfr" :title="item.manufacturer">{{ item.manufacturer }}</td>
                <td class="col-series" :title="item.series || ''">{{ item.series || '—' }}</td>
                <td class="col-class"><span class="cat-badge">{{ item.machine_class || '—' }}</span></td>
                <td class="col-type" :title="item.machine_type || ''">{{ item.machine_type || '—' }}</td>
                <td class="col-def" :title="item.official_definition || ''">{{ item.official_definition || '—' }}</td>
                <td class="col-life">
                  <span v-if="item.lifecycle_status" class="status-badge" :class="lifeClass(item.lifecycle_status)">
                    {{ item.lifecycle_status }}
                  </span>
                  <span v-else class="muted">—</span>
                </td>
                <td class="col-price">
                  <template v-if="item.reference_price != null">
                    <span class="price">{{ fmtMoney(item.reference_price) }}</span>
                    <span class="conf-badge" :title="item.confidence_note">{{ item.confidence }}</span>
                  </template>
                  <span v-else class="muted">{{ item.price_status }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-else class="card-grid">
          <article v-for="item in items" :key="item.id" class="device-card" @click="openDetail(item)">
            <div class="card-media" :style="thumbStyle(item.manufacturer)">
              <img v-if="item.image_url" :src="imgSrc(item.image_thumb_url || item.image_url)" :alt="item.model" loading="lazy" />
              <template v-else>
                <span class="material-symbols-outlined">dns</span>
                <span class="media-brand">{{ brandShort(item.manufacturer) }}</span>
                <span class="media-hint">图片待补充</span>
              </template>
              <span v-if="item.lifecycle_status" class="status-badge floating" :class="lifeClass(item.lifecycle_status)">
                {{ item.lifecycle_status }}
              </span>
            </div>
            <div class="card-body">
              <div class="card-mfr">{{ item.manufacturer }}<template v-if="item.series"> · {{ item.series }}</template></div>
              <h3>{{ item.model }}</h3>
              <div class="card-tags">
                <span v-if="item.machine_class" class="cat-badge">{{ item.machine_class }}</span>
                <span v-if="item.machine_type" class="cat-badge subtle">{{ item.machine_type }}</span>
              </div>
              <p class="card-def">{{ item.official_definition || '暂无官方产品定义' }}</p>
              <div class="card-foot">
                <span class="model-code">{{ item.standard_id }}</span>
                <span v-if="item.reference_price != null" class="price">
                  ¥{{ fmtMoney(item.reference_price) }}<span class="conf-badge" :title="item.confidence_note">{{ item.confidence }}</span>
                </span>
                <span v-else class="muted">{{ item.price_status }}</span>
              </div>
            </div>
          </article>
        </div>

        <div v-if="totalPages > 1" class="pager">
          <button type="button" class="ghost-btn" :disabled="page <= 1" @click="goPage(page - 1)">上一页</button>
          <span>{{ page }} / {{ totalPages }}</span>
          <button type="button" class="ghost-btn" :disabled="page >= totalPages" @click="goPage(page + 1)">下一页</button>
        </div>
      </section>
    </div>

    <div v-if="detail" class="detail-mask" @click.self="detail = null">
      <aside class="detail-drawer">
        <header class="drawer-head">
          <div class="drawer-hero">
            <div class="hero-media" :style="thumbStyle(detail.manufacturer)">
              <a v-if="activeImage" :href="imgSrc(activeImage.url)" target="_blank" rel="noopener" title="查看大图">
                <img :src="imgSrc(activeImage.url)" :alt="detail.model" />
              </a>
              <img v-else-if="detail.image_url" :src="imgSrc(detail.image_url)" :alt="detail.model" />
              <template v-else>
                <span class="material-symbols-outlined">dns</span>
                <span class="media-hint">设备图片待补充</span>
              </template>
              <div v-if="activeImage" class="img-flags">
                <span v-if="isRepresentative(activeImage)" class="img-flag">代表图</span>
                <span v-if="isThirdParty(activeImage)" class="img-flag warn">第三方图片</span>
              </div>
            </div>
            <div class="hero-text">
              <div class="drawer-badges">
                <span v-if="detail.machine_class" class="cat-badge">{{ detail.machine_class }}</span>
                <span v-if="detail.is_archived" class="status-badge warn">已归档</span>
                <span v-if="detail.lifecycle_status" class="status-badge" :class="lifeClass(detail.lifecycle_status)">
                  {{ detail.lifecycle_status }}
                </span>
              </div>
              <h2>{{ detail.model }}</h2>
              <p>{{ detail.manufacturer }}<template v-if="detail.series"> · {{ detail.series }}</template></p>
              <p v-if="detail.is_archived" class="map-note warn">{{ detail.archive_reason || '已归档，默认列表不展示' }}</p>
              <div class="actions">
                <el-button
                  type="primary"
                  size="small"
                  :disabled="!detail.spec_product_id"
                  @click="activeSpecId = detail.spec_product_id"
                >
                  <span class="material-symbols-outlined btn-ico">developer_board</span>
                  查看规格库
                </el-button>
                <span v-if="detail.spec" class="map-note">按{{ detail.spec_match_method }}映射 · {{ detail.spec.field_count }} 个规格字段</span>
                <span v-else class="map-note warn">规格库暂无该型号</span>
              </div>
            </div>
          </div>
          <button type="button" class="icon-close" @click="detail = null">
            <span class="material-symbols-outlined">close</span>
          </button>
        </header>

        <div v-if="detailLoading" class="state-box compact"><div class="spinner"></div></div>

        <template v-else>
          <section class="drawer-section">
            <h4>官方产品定义</h4>
            <p class="definition">{{ detail.official_definition || '—' }}</p>
          </section>

          <section v-if="detail.is_archived" class="drawer-section">
            <h4>归档说明</h4>
            <p class="definition">{{ detail.archive_reason || '已归档' }}</p>
          </section>

          <section v-if="detail.images?.length" class="drawer-section">
            <h4>设备图片（{{ detail.images.length }}）</h4>
            <div class="img-strip">
              <button
                v-for="(im, i) in detail.images"
                :key="im.seq"
                type="button"
                class="img-thumb"
                :class="{ active: i === activeImageIndex }"
                :title="im.view"
                @click="activeImageIndex = i"
              >
                <img :src="imgSrc(im.thumb_url)" :alt="`${detail.model} ${im.view || ''}`" loading="lazy" />
                <span v-if="im.is_main" class="img-main-tag">主图</span>
              </button>
            </div>
            <div v-if="activeImage" class="img-caption">
              <span>{{ activeImage.view || '—' }}</span>
              <span>{{ activeImage.match_level }}<template v-if="activeImage.match_note">：{{ activeImage.match_note }}</template></span>
              <span>来源 {{ activeImage.source_level }} 级 · {{ activeImage.source_type }} · {{ activeImage.source_site }}</span>
              <a v-if="isUrl(activeImage.source_page_url)" :href="activeImage.source_page_url" target="_blank" rel="noopener">来源页面</a>
            </div>
          </section>

          <DetailPriceSummary
            :price="detail.reference_price"
            :empty-text="detail.price_status"
            :confidence="detail.reference_price != null ? detail.confidence : null"
            :basis="detail.price_basis"
            :note="detail.confidence_note"
            :items="priceItems"
          >
            <div v-if="modelAdjustments.length" class="adjust-brief">
              <div class="adjust-brief-head">型号调整（已计入整机价，明细见下方标准配置模板）</div>
              <div v-for="a in modelAdjustments" :key="a.id ?? adjustSummary(a)" class="bd-row">
                <span class="bd-label">{{ a.action }}</span>
                <span class="bd-note" :title="a.reason || ''">{{ adjustSummary(a) }}<template v-if="isBaseSwap(a)">（Dell 独有底座，按部件价、品牌系数 {{ detail.base_brand_coefficient ?? '—' }}）</template><template v-else-if="a.reason"> · {{ a.reason }}</template></span>
                <span class="bd-val">{{ isBaseSwap(a) ? '计入底座' : fmtDelta(a.delta) }}</span>
              </div>
            </div>
            <p v-if="detail.pricing_scope === '不适用本模型'" class="muted small">
              {{ detail.machine_class }} 将单独建立专属定价模型（待建），目前报价时需人工定价；原整机价仅作参考。
            </p>
            <p v-else-if="!detail.template_id" class="muted small">未套用标准配置模板，报价时需人工定价；原整机价仅作参考。</p>
            <p v-for="w in detail.warnings" :key="w" class="warn-line">{{ w }}</p>
          </DetailPriceSummary>

          <DetailTemplateSection
            :template-id="detail.pricing_scope !== '不适用本模型' ? detail.template_id : null"
            :template-name="detail.template?.form ? `${detail.template.form} · ${detail.tier || '—'} · ${detail.generation || '—'}` : null"
            tag="当前取价"
            :prices="[
              { label: '部件合计', value: detail.anchor_price },
              { label: '修正后整机价', value: detail.corrected_price },
              { label: '满配参考价', value: detail.full_price },
              { label: '型号调整（非底座）', value: detail.adjust_price },
            ]"
            :config="detail.template?.standard_config"
            :empty-text="detail.pricing_scope === '不适用本模型' ? `${detail.machine_class || '该类'}不适用标准配置模板，待建专属定价模型。` : '未套用标准配置模板。'"
          >
            <div class="breakdown">
              <div class="bd-row">
                <span class="bd-label">CPU / 模块</span>
                <span class="bd-note">{{ detail.cpu_pn || '—' }}<template v-if="detail.cpu_qty"> × {{ detail.cpu_qty }}</template><template v-if="detail.cpu_unit_price != null"> @ {{ fmtMoney(detail.cpu_unit_price) }}</template></span>
                <span class="bd-val">{{ moneyOrDash(detail.cpu_subtotal) }}</span>
              </div>
              <div class="bd-row"><span class="bd-label">内存</span><span class="bd-note">{{ slotNote(detail.memory_slots, detail.template?.std_dimms, '条') }}</span><span class="bd-val">{{ moneyOrDash(detail.memory_price) }}</span></div>
              <div class="bd-row"><span class="bd-label">硬盘</span><span class="bd-note">{{ slotNote(detail.max_drives, detail.template?.std_drives, '块') }}</span><span class="bd-val">{{ moneyOrDash(detail.disk_price) }}</span></div>
              <div class="bd-row"><span class="bd-label">RAID</span><span class="bd-note"></span><span class="bd-val">{{ moneyOrDash(detail.raid_price) }}</span></div>
              <div class="bd-row"><span class="bd-label">GPU</span><span class="bd-note"></span><span class="bd-val">{{ moneyOrDash(detail.gpu_price) }}</span></div>
              <div v-if="detail.other_price" class="bd-row"><span class="bd-label">机柜 / 扩展组件</span><span class="bd-note">节点、供电散热、互联等 BOM 合计（明细见下方型号配置）</span><span class="bd-val">{{ moneyOrDash(detail.other_price) }}</span></div>
              <div class="bd-row"><span class="bd-label">底座</span><span class="bd-note" :title="baseNote">{{ baseNote }}</span><span class="bd-val">{{ moneyOrDash(detail.base_price) }}</span></div>
              <div v-if="detail.adjust_price" class="bd-row"><span class="bd-label">型号调整</span><span class="bd-note">非 CPU、非底座调整，不乘品牌系数；明细见下表</span><span class="bd-val">{{ moneyOrDash(detail.adjust_price) }}</span></div>
              <div class="bd-row total"><span class="bd-label">部件合计</span><span class="bd-note">模板 {{ detail.template_id }} · {{ detail.config_type_id || '—' }}<template v-if="detail.generation_basis">（{{ detail.generation_basis }}）</template> · 未乘品牌系数</span><span class="bd-val">{{ moneyOrDash(detail.anchor_price) }}</span></div>
            </div>
            <DeviceConfigPanel v-if="detail.standard_id" :device-id="detail.id" @changed="refreshDetail" />
          </DetailTemplateSection>

          <DetailConfiguratorSection
            :empty="true"
            :title="detail.is_archived ? '该型号已归档，不建配置器。' : '主机暂无型号配置器。'"
            :reason="detail.is_archived
              ? (detail.archive_reason || '已归档')
              : '主机还没有建选项组和可选件表，整机价按上方标准配置模板计价；型号调整（含 Dell 独有底座替换）已在标准配置模板的部件构成里逐行标出，并计入价格构成。'"
          />

          <section v-if="detail.chassis_compat" class="drawer-section">
            <h4>机箱兼容 · {{ detail.chassis_compat.family }}</h4>
            <p class="compat-lead">
              <template v-if="detail.chassis_compat.price_includes_nodes">
                本机参考价已是满配整箱（空机箱 + 全部节点）。下面是单台节点价，报价时不要再加一遍。
              </template>
              <template v-else-if="detail.chassis_compat.role === '机箱'">
                可插以下刀片 / 节点（{{ detail.chassis_compat.peers.length }} 个），刀片 / 节点单独计价，未含在本机箱参考价内。
              </template>
              <template v-else>
                需另配以下机箱之一，机箱单独计价，未含在本机参考价内。
              </template>
            </p>
            <p v-if="detail.chassis_compat.device_note" class="warn-line">本型号限制：{{ detail.chassis_compat.device_note }}</p>
            <div v-if="detail.chassis_compat.peers.length" class="compat-list">
              <el-button
                v-for="p in detail.chassis_compat.peers"
                :key="p.id"
                size="small"
                plain
                class="compat-chip"
                :title="p.chassis_note || ''"
                @click="openDetail(p)"
              >
                {{ p.model }}<span class="compat-price">{{ p.reference_price != null ? '¥' + fmtMoney(p.reference_price) : '—' }}</span>
              </el-button>
            </div>
            <p v-else class="muted small">
              库内未收录{{ detail.chassis_compat.role === '机箱' ? '可插的刀片 / 节点' : '对应机箱' }}。
            </p>
            <p v-if="detail.chassis_compat.note" class="muted small compat-note">{{ detail.chassis_compat.note }}</p>
            <p v-if="detail.chassis_compat.basis" class="muted small compat-note">依据：{{ detail.chassis_compat.basis }}</p>
            <h4 class="compat-sub">整框价（机箱 + 刀片 / 节点 + 互联模块）</h4>
            <FrameTrial :device-id="detail.id" :compat="detail.chassis_compat" />
          </section>

          <section class="drawer-section">
            <h4>基本信息</h4>
            <div class="kv-grid">
              <div v-for="f in basicFields" :key="f.key" :class="{ full: f.full }">
                <label>{{ f.label }}</label>
                <span>{{ display(detail[f.key]) }}</span>
              </div>
            </div>
          </section>

          <section class="drawer-section">
            <h4>规格上限</h4>
            <div class="kv-grid">
              <div><label>核验产品系列</label><span>{{ display(detail.spec_review?.identity?.series) }}</span></div>
              <div><label>型号家族机器类型编码</label><span>{{ detail.spec_review?.identity?.machine_types?.join(' / ') || '—' }}</span></div>
              <div class="full"><label>身份核验口径</label><span>{{ detail.spec_review?.identity?.scope || '待核实系列、型号、机器类型编码与代际' }}</span></div>
            </div>
            <div class="kv-grid four">
              <div><label>CPU 插槽</label><span>{{ display(detail.cpu_sockets) }}</span></div>
              <div><label>内存槽数</label><span>{{ display(detail.memory_slots) }}</span></div>
              <div><label>最大硬盘位</label><span>{{ display(detail.max_drives) }}</span></div>
              <div><label>CPU 功耗(W)</label><span>{{ display(detail.cpu_tdp) }}</span></div>
              <div v-if="detail.node_slots != null"><label>刀片槽位 / 节点数</label><span>{{ display(detail.node_slots) }}</span></div>
            </div>
            <div class="kv-grid">
              <div class="full"><label>盘位分型核验</label><span>{{ detail.spec_review?.pricing_note || '—（待补尺寸、位置、背板及互斥配置）' }}</span></div>
              <div v-for="(bay, index) in (detail.spec_review?.drive_options || [])" :key="index" class="full">
                <label>{{ bay.size }} 英寸 · {{ bay.position }}</label>
                <span>{{ bay.max_count == null ? '数量待核实' : `最多 ${bay.max_count} 个` }} · {{ bay.backplane }} · {{ bay.status }}</span>
              </div>
              <div class="full"><label>核验来源</label><span>{{ detail.spec_review ? `${detail.spec_review.source_grade} · ${detail.spec_review.document_version} · ${detail.spec_review.source}` : '—' }}</span></div>
              <div class="full"><label>同配置比较待补项</label><span>{{ detail.spec_review?.pending?.join('、') || '—' }}</span></div>
            </div>
          </section>

          <section class="drawer-section">
            <h4>生命周期与维保</h4>
            <div class="kv-grid">
              <div><label>发布日期</label><span>{{ display(detail.release_date) }}<small v-if="detail.date_basis">（{{ detail.date_basis }}）</small></span></div>
              <div><label>是否停产</label><span>{{ display(detail.is_discontinued) }}<small v-if="detail.lifecycle_hint">（按推算日期为「{{ detail.lifecycle_hint }}」，仅供参考）</small></span></div>
              <div><label>停产日期</label><span>{{ display(detail.eos_date) }}</span></div>
              <div><label>停保日期</label><span>{{ display(detail.eosl_date) }}</span></div>
              <div><label>支持三方维保</label><span>{{ display(detail.third_party) }}</span></div>
              <div class="full"><label>三方维保说明</label><span>{{ display(detail.third_party_note) }}</span></div>
            </div>
          </section>

          <section class="drawer-section">
            <h4>来源</h4>
            <div class="kv-grid">
              <div><label>核实状态</label><span>{{ display(detail.verify_status) }}</span></div>
              <div><label>原始行号</label><span>{{ display(detail.source_row) }}</span></div>
              <div class="full"><label>依据</label>
                <a v-if="isUrl(detail.source_url)" :href="detail.source_url" target="_blank" rel="noopener">{{ detail.source_url }}</a>
                <span v-else>{{ display(detail.source_url) }}</span>
              </div>
              <div class="full"><label>修正说明</label><span>{{ display(detail.correction_note) }}</span></div>
            </div>
          </section>
        </template>
      </aside>
    </div>

    <SpecDetailDrawer :spec-id="activeSpecId" @close="activeSpecId = null" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import api from '../../api'
import DeviceFilterRail from '../components/device-library/DeviceFilterRail.vue'
import DeviceConfigPanel from '../components/server/DeviceConfigPanel.vue'
import FrameTrial from '../components/server/FrameTrial.vue'
import SpecDetailDrawer from '../components/server/SpecDetailDrawer.vue'
import { BASE_LINE, adjustSummary, fmtDelta, type AdjustmentItem } from '../components/server/serverConfig'
import DetailPriceSummary from '../components/device-library/DetailPriceSummary.vue'
import type { PriceSideItem } from '../components/device-library/templateDetail'
import DetailTemplateSection from '../components/device-library/DetailTemplateSection.vue'
import DetailConfiguratorSection from '../components/device-library/DetailConfiguratorSection.vue'

defineEmits<{ (e: 'open-spec', specId: number): void }>()
const activeSpecId = ref<number | null>(null)

type FacetOption = { value: string; count: number }
type DeviceRow = Record<string, any>

const facetDefs = [
  { key: 'manufacturer', label: '厂商' },
  { key: 'machine_class', label: '机型类别' },
  { key: 'machine_type', label: '机器类型' },
  { key: 'series', label: '设备系列' },
  { key: 'tier', label: '档次' },
  { key: 'lifecycle_status', label: '生命周期' },
  { key: 'third_party', label: '三方维保' },
  { key: 'price_status', label: '计价状态' },
  { key: 'confidence', label: '可信等级' },
  { key: 'price_basis', label: '价格口径' },
  { key: 'price_deviation', label: '价格偏差（对比原价）' },
  { key: 'spec_status', label: '规格映射' },
  { key: 'generation_basis', label: '代际依据' },
  { key: 'config_adjusted', label: '型号配置调整' },
  { key: 'chassis_family', label: '机箱家族' },
] as const

const basicFields = [
  { key: 'standard_id', label: '标准ID' },
  { key: 'alias', label: '别名' },
  { key: 'scenario', label: '业务场景' },
  { key: 'category_3', label: '设备三级分类' },
  { key: 'machine_type', label: '机器类型' },
  { key: 'rack_units', label: '机架高度(U)' },
  { key: 'tier', label: '档次' },
  { key: 'sales_scope', label: '销售范围' },
  { key: 'same_platform', label: '同平台型号', full: true },
]

const keyword = ref('')
const sortKey = ref('seq_no')
const viewMode = ref<'table' | 'grid'>('table')
const page = ref(1)
const pageSize = 40
const total = ref(0)
const items = ref<DeviceRow[]>([])
const loading = ref(false)
const loadError = ref(false)
const filters = reactive<Record<string, string[]>>({})
const facetOptions = reactive<Record<string, FacetOption[]>>({})
const stats = ref<Record<string, number> | null>(null)
const detail = ref<DeviceRow | null>(null)
const detailLoading = ref(false)
const activeImageIndex = ref(0)
const activeImage = computed(() => detail.value?.images?.[activeImageIndex.value] ?? null)

const modelAdjustments = computed<AdjustmentItem[]>(() =>
  (detail.value?.adjustments || []).filter((a: AdjustmentItem) => a.layer === '型号'))

function isBaseSwap(a: AdjustmentItem) {
  return a.action === '替换' && (a.pn === BASE_LINE || a.part_class === BASE_LINE)
}

const priceItems = computed<PriceSideItem[]>(() => {
  const d = detail.value || {}
  const hit = ['偏高', '偏低'].includes(d.price_deviation)
  const ratio = d.corrected_ratio != null ? `${(d.corrected_ratio * 100).toFixed(1)}%` : null
  const k = d.brand_coefficient
  const baseK = d.base_brand_coefficient
  const coef = k == null ? null : (baseK != null && baseK !== k ? `CPU ${k} · 底座 ${baseK}` : String(k))
  return [
    { label: '修正后整机价（精确）', value: d.corrected_price },
    { label: '满配参考价', value: d.full_price },
    { label: '品牌系数（CPU+底座）', value: coef },
    { label: '原整机价', value: d.original_price },
    { label: '修正/原价', value: ratio && hit ? `${ratio}（${d.price_deviation}，请复核）` : ratio, hit, wide: true },
  ]
})

const baseNote = computed(() => {
  const d = detail.value
  if (!d) return ''
  const swap = modelAdjustments.value.find(isBaseSwap)
  const formula = d.template?.base_formula || ''
  if (!swap) return formula
  const tplBase = d.template?.base_computed
  return `型号调整：模板底座${tplBase != null ? ` ${fmtMoney(tplBase)}` : ''}（${formula || '模板公式'}）替换为 ${swap.new_pn}，按部件价计，品牌系数 ${d.base_brand_coefficient ?? '—'}`
})

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const activeFilterCount = computed(() => Object.values(filters).filter(v => v?.length).length)

const BRAND_HUES = [212, 168, 262, 28, 340, 190, 128, 48]

function brandShort(mfr?: string) {
  if (!mfr) return ''
  const latin = mfr.includes('/') ? mfr.split('/').pop() || mfr : mfr
  return latin.split('&')[0].trim().slice(0, 10)
}

function thumbStyle(mfr?: string) {
  let h = 0
  for (const ch of mfr || '') h = (h * 31 + ch.charCodeAt(0)) >>> 0
  const hue = BRAND_HUES[h % BRAND_HUES.length]
  return {
    background: `linear-gradient(140deg, hsla(${hue}, 60%, 42%, 0.32), hsla(${hue}, 50%, 22%, 0.18))`,
    borderColor: `hsla(${hue}, 60%, 55%, 0.35)`,
  }
}

function lifeClass(status?: string) {
  if (status === '在售') return 'is-ok'
  if (status === '停产仍在保') return 'is-pending'
  if (status === '已停保') return 'is-empty'
  if (status?.startsWith('待核')) return 'is-pending'
  return ''
}

function fmtInt(n?: number) {
  return (n ?? 0).toLocaleString('zh-CN')
}

function fmtMoney(n?: number | null) {
  if (n == null) return ''
  return Math.round(n).toLocaleString('zh-CN')
}

function moneyOrDash(n?: number | null) {
  return n == null ? '—' : fmtMoney(n)
}

function display(v: any) {
  if (v === null || v === undefined || v === '') return '—'
  return v
}

function isUrl(v?: string) {
  return !!v && /^https?:\/\//.test(v)
}

// 库内图片是后端相对路径，需拼 API 前缀；外链原样返回
function imgSrc(url?: string) {
  if (!url || isUrl(url)) return url || ''
  return (api.defaults.baseURL || '').replace(/\/$/, '') + url
}

function isRepresentative(im: DeviceRow) {
  return im.match_level === '同系列代表图'
}

function isThirdParty(im: DeviceRow) {
  return im.source_level === 'C' || im.source_level === 'D'
}

function slotNote(slots?: number | null, std?: number | null, unit = '') {
  if (!std) return ''
  return slots == null ? `标准配置 ${std}${unit}` : `标准配置 ${std}${unit}（上限 ${slots}${unit}）`
}

function filterPayload() {
  const out: Record<string, string[]> = {}
  Object.entries(filters).forEach(([k, v]) => { if (v?.length) out[k] = v })
  return JSON.stringify(out)
}

function toggleFilterValue(key: string, val: string) {
  const cur = new Set(filters[key] || [])
  cur.has(val) ? cur.delete(val) : cur.add(val)
  filters[key] = Array.from(cur)
  reload(true)
}

function clearFilters() {
  Object.keys(filters).forEach(k => { filters[k] = [] })
  keyword.value = ''
  reload(true)
}

async function loadStats() {
  try {
    stats.value = await api.get('/server-pricing/devices/stats')
  } catch {
    stats.value = null
  }
}

async function loadFacets() {
  const data: Record<string, FacetOption[]> = await api.get('/server-pricing/devices/facets', {
    params: { keyword: keyword.value || undefined, field_filters: filterPayload() },
  })
  facetDefs.forEach(f => { facetOptions[f.key] = data?.[f.key] || [] })
}

async function reload(resetPage = false) {
  if (resetPage) page.value = 1
  loading.value = true
  const [sort, order] = sortKey.value.split(':')
  try {
    const data: any = await api.get('/server-pricing/devices', {
      params: {
        keyword: keyword.value || undefined,
        field_filters: filterPayload(),
        page: page.value,
        page_size: pageSize,
        sort,
        order: order || 'asc',
      },
    })
    items.value = data?.items || []
    total.value = data?.total || 0
    loadError.value = false
    await loadFacets()
  } catch {
    loadError.value = true
  } finally {
    loading.value = false
  }
}

async function refreshData() {
  await loadStats()
  await reload(false)
}

function goPage(p: number) {
  page.value = p
  reload(false)
}

async function openDetail(item: DeviceRow) {
  detail.value = { ...item }
  activeImageIndex.value = 0
  detailLoading.value = true
  try {
    detail.value = await api.get(`/server-pricing/devices/${item.id}`)
  } finally {
    detailLoading.value = false
  }
}

async function refreshDetail() {
  if (!detail.value) return
  const id = detail.value.id
  const [fresh] = await Promise.all([api.get(`/server-pricing/devices/${id}`), reload()])
  if (detail.value?.id === id) detail.value = fresh as unknown as DeviceRow
}

onMounted(async () => {
  await loadStats()
  await reload(true)
})
</script>

<style scoped>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700;900&family=Space+Grotesk:wght@500;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap');

.server-device-library {
  --bg: #0f141d;
  --panel: #161d2a;
  --panel-2: #1b2433;
  --line: #2a3548;
  --text: #e8eef8;
  --muted: #8fa0b8;
  --accent: #2f6fed;
  --ok: #1f9d6a;
  --warn: #c9851a;
  --empty: #6b7c94;
  font-family: "Noto Sans SC", sans-serif;
  color: var(--text);
  background: var(--bg);
  min-height: 100%;
  display: flex;
  flex-direction: column;
  flex: 1;
  letter-spacing: 0.01em;
}

.actions {
  display: flex;
  gap: 12px;
  align-items: center;
}

.page-hero {
  padding: 1.25rem 1.5rem 1rem;
  border-bottom: 1px solid var(--line);
  background:
    radial-gradient(ellipse at 10% 0%, rgba(47, 111, 237, 0.18), transparent 45%),
    radial-gradient(ellipse at 90% 0%, rgba(31, 157, 106, 0.1), transparent 40%),
    linear-gradient(180deg, #121925 0%, var(--bg) 100%);
}

.hero-inner {
  display: flex;
  justify-content: space-between;
  gap: 1.5rem;
  align-items: flex-end;
  max-width: 1480px;
  margin: 0 auto 1rem;
}

.eyebrow {
  margin: 0 0 0.35rem;
  color: #7ea2ff;
  font-size: 0.75rem;
  letter-spacing: 0.08em;
}

.hero-copy h1 {
  margin: 0;
  font-family: "Space Grotesk", "Noto Sans SC", sans-serif;
  font-size: 1.65rem;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.subtitle {
  margin: 0.45rem 0 0;
  color: var(--muted);
  font-size: 0.9rem;
  line-height: 1.6;
  max-width: 40rem;
}

.hero-stats { display: flex; gap: 0.75rem; }

.stat-pill {
  min-width: 96px;
  padding: 0.65rem 0.85rem;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
}

.stat-pill.ok { border-color: rgba(31, 157, 106, 0.45); }
.stat-pill.info { border-color: rgba(47, 111, 237, 0.45); }
.stat-pill.warn { border-color: rgba(214, 140, 38, 0.5); }

.stat-num {
  font-family: "Space Grotesk", sans-serif;
  font-size: 1.25rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.stat-label { color: var(--muted); font-size: 0.75rem; }

.search-bar {
  max-width: 1480px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.35rem 0.45rem 0.35rem 0.85rem;
}

.search-ico { color: var(--muted); }

.search-bar input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  color: var(--text);
  font-size: 0.95rem;
  height: 42px;
}

.search-bar :deep(.el-button) {
  height: 38px;
  padding: 0 1.15rem;
  border-radius: 9px;
  font-weight: 700;
}

.search-bar :deep(.el-button:not(.el-button--primary)) {
  background: var(--panel-2);
  border-color: var(--line);
  color: var(--text);
}

.workspace {
  flex: 1;
  display: grid;
  grid-template-columns: 272px 1fr;
  max-width: 1480px;
  width: 100%;
  margin: 0 auto;
  min-height: 0;
}

.ghost-btn {
  border: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  border-radius: 8px;
  padding: 0.35rem 0.65rem;
  cursor: pointer;
  font-size: 0.8rem;
}

.ghost-btn:disabled { opacity: 0.45; cursor: not-allowed; }

.results-pane { padding: 1rem 1.15rem 2rem; overflow: auto; min-width: 0; }

.results-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.85rem;
}

.toolbar-right { display: flex; align-items: center; gap: 12px; }
.count-line strong { color: #fff; font-variant-numeric: tabular-nums; }
.muted { color: var(--muted); font-size: 0.85rem; }
.small { font-size: 0.8rem; }

.sort-wrap { display: flex; align-items: center; gap: 0.45rem; color: var(--muted); font-size: 0.85rem; }

.sort-wrap select {
  background: var(--panel);
  color: var(--text);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 0.4rem 0.55rem;
}

.view-switch {
  display: flex;
  border: 1px solid var(--line);
  border-radius: 8px;
  overflow: hidden;
}

.view-switch button {
  background: var(--panel);
  border: none;
  color: var(--muted);
  padding: 0.3rem 0.5rem;
  cursor: pointer;
  display: flex;
}

.view-switch button.on { background: rgba(47, 111, 237, 0.22); color: #cfe0ff; }
.view-switch .material-symbols-outlined { font-size: 1.15rem; }

.list-wrap {
  border: 1px solid var(--line);
  border-radius: 12px;
  overflow: auto;
  background: var(--panel);
}

.device-table { width: 100%; border-collapse: collapse; min-width: 1080px; }

.device-table thead th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: #1a2231;
  color: #9aabbf;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-align: left;
  padding: 0.75rem 0.85rem;
  border-bottom: 1px solid var(--line);
  white-space: nowrap;
}

.device-table tbody td {
  padding: 0.7rem 0.85rem;
  border-bottom: 1px solid rgba(42, 53, 72, 0.75);
  font-size: 0.84rem;
  vertical-align: middle;
  color: #d5deec;
}

.device-table tbody tr { cursor: pointer; transition: background 0.12s; }
.device-table tbody tr:hover { background: rgba(47, 111, 237, 0.08); }
.device-table tbody tr:last-child td { border-bottom: none; }
.device-table tbody tr.is-ok { box-shadow: inset 3px 0 0 var(--ok); }
.device-table tbody tr.is-pending { box-shadow: inset 3px 0 0 var(--warn); }
.device-table tbody tr.is-empty { box-shadow: inset 3px 0 0 var(--empty); }

.col-model { min-width: 240px; }
.col-mfr { min-width: 130px; max-width: 170px; }
.col-series { min-width: 100px; max-width: 140px; }
.col-class { width: 110px; }
.col-type { min-width: 120px; max-width: 170px; }
.col-def { min-width: 180px; max-width: 280px; }
.col-life { width: 104px; }
.col-price { width: 112px; text-align: right !important; }

.col-mfr, .col-series, .col-type, .col-def {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.model-cell { display: flex; align-items: center; gap: 0.75rem; min-width: 0; }

.thumb {
  flex: none;
  width: 52px;
  height: 40px;
  border-radius: 8px;
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  color: rgba(232, 238, 248, 0.82);
}

.thumb img, .card-media img, .hero-media img { width: 100%; height: 100%; object-fit: contain; background: #0b1018; }
.thumb .material-symbols-outlined { font-size: 1.05rem; line-height: 1; }

.thumb-brand {
  font-family: "Space Grotesk", sans-serif;
  font-size: 0.56rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  margin-top: 2px;
  max-width: 48px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.model-text { display: flex; flex-direction: column; gap: 0.2rem; min-width: 0; }
.model-name { font-weight: 700; color: #fff; line-height: 1.3; word-break: break-word; }

.model-code {
  color: var(--muted);
  font-size: 0.72rem;
  font-family: "Space Grotesk", "Noto Sans SC", sans-serif;
  letter-spacing: 0.03em;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.spec-dot { width: 6px; height: 6px; border-radius: 50%; background: #5b8cff; display: inline-block; }

.cat-badge, .status-badge {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.12rem 0.55rem;
  font-size: 0.72rem;
  border: 1px solid var(--line);
  color: #c5d2e6;
  white-space: nowrap;
}

.cat-badge { background: rgba(47, 111, 237, 0.1); border-color: rgba(47, 111, 237, 0.32); color: #b8cdfa; }
.cat-badge.subtle { background: rgba(255, 255, 255, 0.03); border-color: var(--line); color: #b3c0d4; }
.status-badge { background: rgba(255, 255, 255, 0.04); }
.status-badge.is-ok { color: #8fe0bc; border-color: rgba(31, 157, 106, 0.4); }
.status-badge.is-pending { color: #f0c27a; border-color: rgba(201, 133, 26, 0.45); }
.status-badge.is-empty { color: #a9b7cc; }

.price {
  font-family: "Space Grotesk", sans-serif;
  font-weight: 700;
  color: #fff;
  font-variant-numeric: tabular-nums;
}

.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 14px;
}

.device-card {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 14px;
  overflow: hidden;
  cursor: pointer;
  transition: border-color 0.15s, transform 0.15s;
  display: flex;
  flex-direction: column;
}

.device-card:hover { border-color: rgba(47, 111, 237, 0.6); transform: translateY(-2px); }

.card-media {
  position: relative;
  height: 128px;
  border-bottom: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: rgba(232, 238, 248, 0.85);
  gap: 0.2rem;
}

.card-media .material-symbols-outlined { font-size: 2rem; }
.media-brand { font-family: "Space Grotesk", sans-serif; font-weight: 700; letter-spacing: 0.08em; font-size: 0.85rem; }
.media-hint { font-size: 0.7rem; color: rgba(232, 238, 248, 0.55); }
.status-badge.floating { position: absolute; top: 10px; right: 10px; background: rgba(15, 20, 29, 0.7); }

.card-body { padding: 0.85rem 0.95rem 0.9rem; display: flex; flex-direction: column; gap: 0.45rem; flex: 1; }
.card-mfr { color: var(--muted); font-size: 0.75rem; }
.card-body h3 { margin: 0; font-size: 1rem; line-height: 1.35; color: #fff; }
.card-tags { display: flex; flex-wrap: wrap; gap: 0.35rem; }

.card-def {
  margin: 0;
  color: #b9c6d9;
  font-size: 0.8rem;
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  flex: 1;
}

.card-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 0.55rem;
  border-top: 1px dashed var(--line);
}

.state-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.65rem;
  min-height: 240px;
  color: var(--muted);
}

.state-box.compact { min-height: 120px; }
.empty-ico { font-size: 2.4rem; opacity: 0.55; }

.spinner {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: 3px solid rgba(255, 255, 255, 0.12);
  border-top-color: var(--accent);
  animation: spin 0.8s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

.pager {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0.85rem;
  margin-top: 1.25rem;
  color: var(--muted);
}

.detail-mask {
  position: fixed;
  inset: 0;
  background: rgba(6, 10, 16, 0.62);
  z-index: 80;
  display: flex;
  justify-content: flex-end;
}

.detail-drawer {
  width: min(640px, 100vw);
  height: 100%;
  background: #121925;
  border-left: 1px solid var(--line);
  overflow: auto;
  padding: 1.25rem 1.25rem 2.5rem;
  box-shadow: -18px 0 40px rgba(0, 0, 0, 0.35);
}

.drawer-head { display: flex; justify-content: space-between; gap: 1rem; margin-bottom: 1.1rem; }
.drawer-hero { display: flex; gap: 1rem; min-width: 0; }

.hero-media {
  flex: none;
  width: 148px;
  height: 112px;
  border-radius: 12px;
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.25rem;
  overflow: hidden;
  color: rgba(232, 238, 248, 0.85);
}

.hero-media .material-symbols-outlined { font-size: 2.2rem; }
.hero-media { position: relative; }
.hero-media > a { display: block; width: 100%; height: 100%; }
.img-flags { position: absolute; left: 4px; bottom: 4px; display: flex; gap: 4px; }
.img-flag {
  padding: 1px 6px;
  border-radius: 6px;
  font-size: 0.68rem;
  background: rgba(11, 16, 24, 0.82);
  border: 1px solid rgba(156, 188, 255, 0.45);
  color: #b8cdfa;
}
.img-flag.warn { border-color: rgba(240, 194, 122, 0.55); color: #f0c27a; }

.img-strip { display: flex; gap: 8px; flex-wrap: wrap; }
.img-thumb {
  position: relative;
  width: 76px;
  height: 58px;
  padding: 0;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: #0b1018;
  overflow: hidden;
  cursor: pointer;
}
.img-thumb.active { border-color: #4d8bff; box-shadow: 0 0 0 1px #4d8bff; }
.img-thumb img { width: 100%; height: 100%; object-fit: contain; }
.img-main-tag {
  position: absolute;
  top: 2px;
  left: 2px;
  padding: 0 4px;
  border-radius: 4px;
  font-size: 0.62rem;
  background: rgba(47, 111, 237, 0.85);
  color: #fff;
}
.img-caption {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  margin-top: 0.6rem;
  color: var(--muted);
  font-size: 0.75rem;
}
.img-caption a { color: #9cbcff; }
.hero-text { min-width: 0; display: flex; flex-direction: column; }
.hero-text h2 { margin: 0.45rem 0 0.2rem; font-size: 1.35rem; line-height: 1.3; }
.hero-text p { margin: 0 0 0.7rem; color: var(--muted); font-size: 0.85rem; }
.drawer-badges { display: flex; gap: 0.4rem; flex-wrap: wrap; }
.btn-ico { font-size: 1rem; margin-right: 4px; }
.map-note { color: var(--muted); font-size: 0.75rem; }
.map-note.warn { color: #f0c27a; }

.icon-close {
  flex: none;
  border: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  width: 36px;
  height: 36px;
  border-radius: 10px;
  cursor: pointer;
}

.drawer-section {
  margin-bottom: 1rem;
  padding: 0.9rem 0.95rem;
  border-radius: 12px;
  background: var(--panel);
  border: 1px solid var(--line);
}

.drawer-section h4 {
  margin: 0 0 0.7rem;
  font-size: 0.82rem;
  color: #9cbcff;
  font-weight: 600;
  letter-spacing: 0.06em;
}

.definition { margin: 0; line-height: 1.7; font-size: 0.88rem; }

.compat-lead { margin: 0 0 0.6rem; font-size: 0.82rem; line-height: 1.6; }
.adjust-brief { border-top: 1px solid var(--line); margin-top: 0.2rem; }
.adjust-brief-head { padding: 0.55rem 0 0.15rem; font-size: 0.74rem; color: #f0c27a; }
.compat-list { display: flex; flex-wrap: wrap; gap: 8px; }
.compat-list :deep(.el-button + .el-button) { margin-left: 0; }
.compat-price { margin-left: 0.5rem; opacity: 0.7; font-variant-numeric: tabular-nums; }
.compat-note { margin: 0.5rem 0 0; line-height: 1.6; }
.drawer-section h4.compat-sub { margin: 1rem 0 0.6rem; }

.price-summary {
  display: grid;
  grid-template-columns: 1.1fr 1fr;
  gap: 0.9rem;
  margin-bottom: 0.8rem;
}

.price-main {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding: 0.75rem 0.85rem;
  border-radius: 10px;
  background: linear-gradient(140deg, rgba(47, 111, 237, 0.22), rgba(47, 111, 237, 0.06));
  border: 1px solid rgba(47, 111, 237, 0.35);
}

.price-main label, .price-side label, .kv-grid label { color: var(--muted); font-size: 0.72rem; }

.price-main strong {
  font-family: "Space Grotesk", sans-serif;
  font-size: 1.6rem;
  font-variant-numeric: tabular-nums;
}

.basis-tag {
  align-self: flex-start;
  font-size: 0.7rem;
  color: #cfe0ff;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 999px;
  padding: 0.1rem 0.5rem;
}

.price-side { display: grid; grid-template-columns: 1fr 1fr; gap: 0.55rem; align-content: center; }
.price-side div, .kv-grid div { display: flex; flex-direction: column; gap: 0.2rem; min-width: 0; }
.price-side span { font-variant-numeric: tabular-nums; font-size: 0.9rem; }
.price-side span.deviation-hit { color: #e0a040; }

.conf-badge {
  display: inline-block;
  margin-left: 0.35rem;
  padding: 0 0.35rem;
  border: 1px solid rgba(207, 224, 255, 0.35);
  border-radius: 4px;
  font-size: 0.68rem;
  font-weight: 600;
  line-height: 1.4;
  color: #cfe0ff;
  vertical-align: middle;
}
.conf-badge.large { font-size: 0.75rem; }
.conf-note { font-size: 0.72rem; color: var(--muted); }

.breakdown { border-top: 1px solid var(--line); }

.bd-row {
  display: grid;
  grid-template-columns: 88px 1fr 96px;
  gap: 0.6rem;
  padding: 0.5rem 0;
  border-bottom: 1px dashed rgba(42, 53, 72, 0.9);
  font-size: 0.82rem;
  align-items: baseline;
}

.bd-label { color: #c5d2e6; }
.bd-note { color: var(--muted); font-size: 0.74rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.bd-val { text-align: right; font-variant-numeric: tabular-nums; }
.bd-row.total { border-bottom: none; font-weight: 700; }
.bd-row.total .bd-val { color: #fff; }

.warn-line { margin: 0.5rem 0 0; color: #f0c27a; font-size: 0.78rem; }

.kv-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem 1rem; }
.kv-grid.four { grid-template-columns: repeat(4, 1fr); }
.kv-grid .full { grid-column: 1 / -1; }
.kv-grid span, .kv-grid a { font-size: 0.85rem; word-break: break-word; line-height: 1.5; }
.kv-grid small { color: var(--muted); }
.kv-grid a { color: #9cbcff; word-break: break-all; }

@media (max-width: 1100px) {
  .hero-inner { flex-direction: column; align-items: flex-start; }
}

@media (max-width: 960px) {
  .workspace { grid-template-columns: 1fr; }
  .price-summary { grid-template-columns: 1fr; }
  .kv-grid.four { grid-template-columns: 1fr 1fr; }
}
</style>

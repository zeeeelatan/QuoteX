<script setup lang="ts">
import { fmtMoney } from '../server/serverConfig'
import type { TemplatePriceItem } from './templateDetail'

withDefaults(defineProps<{
  templateId?: string | null
  templateName?: string | null
  /** 模板编号旁的标签，如「当前取价」 */
  tag?: string | null
  /** 标签位置的弱提示，与 tag 二选一 */
  hint?: string | null
  prices?: TemplatePriceItem[]
  config?: string | null
  /** 没有模板时的说明 */
  emptyText?: string
}>(), {
  templateId: null,
  templateName: null,
  tag: null,
  hint: null,
  prices: () => [],
  config: null,
  emptyText: '未套用标准配置模板。',
})
</script>

<template>
  <section class="drawer-section">
    <h4>标准配置模板</h4>
    <template v-if="templateId">
      <div class="tpl-meta">
        <span class="tpl-id">{{ templateId }}</span>
        <span class="tpl-name">{{ templateName || '—' }}</span>
        <span v-if="tag" class="basis-tag">{{ tag }}</span>
        <span v-else-if="hint" class="muted small">{{ hint }}</span>
      </div>
      <div v-if="prices.length" class="kv-grid four tpl-prices">
        <div v-for="p in prices" :key="p.label">
          <label>{{ p.label }}</label>
          <span>{{ p.value == null ? '—' : fmtMoney(p.value) }}</span>
        </div>
      </div>
      <p v-if="config" class="muted small tpl-cfg">{{ config }}</p>
      <slot />
    </template>
    <template v-else>
      <p class="muted small">{{ emptyText }}</p>
      <slot name="empty" />
    </template>
  </section>
</template>

<style scoped>
.tpl-meta { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; margin-bottom: 0.75rem; }
.tpl-id {
  font-family: "Space Grotesk", monospace; font-size: 0.8rem; padding: 2px 8px; border-radius: 6px;
  background: rgba(47, 111, 237, 0.16); border: 1px solid rgba(47, 111, 237, 0.4); color: #cfe0ff;
}
.tpl-name { font-size: 0.88rem; color: #dbe6f7; }
.tpl-prices { margin-bottom: 0.6rem; }
.tpl-cfg { margin-bottom: 0.6rem; line-height: 1.55; }
</style>

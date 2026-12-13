<script setup lang="ts">
import { fmtMoney } from '../server/serverConfig'
import type { PriceSideItem } from './templateDetail'

withDefaults(defineProps<{
  label?: string
  price: number | null | undefined
  emptyText?: string
  confidence?: string | null
  basis?: string | null
  note?: string | null
  items: PriceSideItem[]
}>(), {
  label: '整机参考价（百元取整）',
  emptyText: '需人工定价',
  confidence: null,
  basis: null,
  note: null,
})

function show(v: PriceSideItem['value']) {
  if (v == null || v === '') return '—'
  return typeof v === 'number' ? fmtMoney(v) : v
}
</script>

<template>
  <section class="drawer-section">
    <h4>价格构成</h4>
    <div class="price-summary">
      <div class="price-main">
        <label>{{ label }}</label>
        <strong v-if="price != null">
          ¥{{ fmtMoney(price) }}
          <span v-if="confidence" class="conf-badge large">{{ confidence }} 级</span>
        </strong>
        <strong v-else class="muted">{{ emptyText }}</strong>
        <span v-if="basis" class="basis-tag">{{ basis }}</span>
        <span v-if="note" class="conf-note">{{ note }}</span>
      </div>
      <div class="price-side">
        <div v-for="it in items" :key="it.label" :class="{ 'span-2': it.wide }">
          <label>{{ it.label }}</label>
          <span :class="{ 'deviation-hit': it.hit }">{{ show(it.value) }}</span>
        </div>
      </div>
    </div>
    <slot />
  </section>
</template>

<style scoped>
.price-side .span-2 { grid-column: 1 / -1; }
</style>

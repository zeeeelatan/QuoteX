<script setup lang="ts">
withDefaults(defineProps<{
  /** 为 true 时只显示空状态，不渲染默认插槽 */
  empty?: boolean
  title?: string
  reason?: string
}>(), {
  empty: false,
  title: '该型号还没有配置器。',
  reason: '',
})
</script>

<template>
  <section class="drawer-section">
    <h4>型号配置器</h4>
    <div v-if="empty" class="cfg-empty">
      <span class="material-symbols-outlined">tune</span>
      <p>{{ title }}</p>
      <p v-if="reason" class="muted small">{{ reason }}</p>
    </div>
    <slot v-else />
  </section>
</template>

<style scoped>
.cfg-empty {
  border: 1px dashed var(--line); border-radius: 10px; padding: 1rem 1.1rem;
  display: flex; flex-direction: column; align-items: flex-start; gap: 0.35rem;
}
.cfg-empty .material-symbols-outlined { color: var(--muted); font-size: 1.5rem; }
.cfg-empty p { margin: 0; font-size: 0.85rem; line-height: 1.55; }
.cfg-empty p.small { font-size: 0.76rem; }
</style>

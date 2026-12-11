<template>
  <aside class="filter-rail">
    <div class="rail-head">
      <div>
        <h2>筛选条件</h2>
        <p>可多选组合</p>
      </div>
      <button v-if="activeFilterCount" type="button" class="text-btn" @click="emit('clear')">清空</button>
    </div>

    <div v-for="facet in facetDefs" :key="facet.key" class="facet-block">
      <button type="button" class="facet-toggle" @click="toggleOpen(facet.key)">
        <span>{{ facet.label }}</span>
        <span class="facet-meta">
          <span v-if="(filters[facet.key] || []).length" class="chip-count">{{ filters[facet.key].length }}</span>
          <span class="material-symbols-outlined" :class="{ open: openFacets[facet.key] }">expand_more</span>
        </span>
      </button>
      <div v-show="openFacets[facet.key]" class="facet-body">
        <label v-for="opt in (facetOptions[facet.key] || [])" :key="opt.value" class="facet-option">
          <input
            type="checkbox"
            :checked="(filters[facet.key] || []).includes(opt.value)"
            @change="emit('toggle', facet.key, opt.value)"
          />
          <span class="opt-text" :title="optionLabel(opt)">{{ optionLabel(opt) }}</span>
          <span class="opt-count">{{ opt.count }}</span>
        </label>
        <div v-if="!(facetOptions[facet.key] || []).length" class="facet-empty">暂无选项</div>
      </div>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { reactive } from 'vue'

export type FacetDef = { key: string; label: string }
export type FacetOption = { value: string; count: number; label?: string }

const props = withDefaults(defineProps<{
  facetDefs: readonly FacetDef[]
  facetOptions: Record<string, FacetOption[]>
  filters: Record<string, string[]>
  activeFilterCount: number
  defaultOpen?: string[]
}>(), {
  defaultOpen: () => [],
})

const emit = defineEmits<{
  (e: 'toggle', key: string, value: string): void
  (e: 'clear'): void
}>()

const openFacets = reactive<Record<string, boolean>>(
  Object.fromEntries((props.facetDefs || []).map(f => [f.key, (props.defaultOpen || []).includes(f.key)])),
)

function toggleOpen(key: string) {
  openFacets[key] = !openFacets[key]
}

function optionLabel(opt: FacetOption) {
  return opt.label || opt.value
}
</script>

<style scoped>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700;900&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap');

.filter-rail {
  --bg: #0f141d;
  --panel: #161d2a;
  --panel-2: #1b2433;
  --line: #2a3548;
  --text: #e8eef8;
  --muted: #8fa0b8;
  --accent: #2f6fed;
  border-right: 1px solid var(--line);
  background: #121925;
  padding: 1rem 0.85rem 2rem;
  overflow: auto;
  color: var(--text);
  font-family: "Noto Sans SC", sans-serif;
}

.rail-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 0.85rem;
  padding: 0 0.25rem;
}

.rail-head h2 { margin: 0; font-size: 0.95rem; }
.rail-head p { margin: 0.15rem 0 0; color: var(--muted); font-size: 0.75rem; }

.text-btn {
  border: none;
  background: transparent;
  color: #7ea2ff;
  border-radius: 8px;
  padding: 0.35rem 0.65rem;
  cursor: pointer;
  font-size: 0.8rem;
}

.facet-block {
  border: 1px solid var(--line);
  border-radius: 10px;
  margin-bottom: 0.55rem;
  background: var(--panel);
  overflow: hidden;
}

.facet-toggle {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.65rem 0.75rem;
  background: transparent;
  border: none;
  color: var(--text);
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: 600;
}

.facet-meta { display: flex; align-items: center; gap: 0.25rem; color: var(--muted); }
.facet-meta .material-symbols-outlined { transition: transform 0.15s; }
.facet-meta .material-symbols-outlined.open { transform: rotate(180deg); }

.chip-count {
  background: rgba(47, 111, 237, 0.2);
  color: #9cbcff;
  border-radius: 999px;
  padding: 0.05rem 0.45rem;
  font-size: 0.72rem;
}

.facet-body {
  max-height: 240px;
  overflow: auto;
  border-top: 1px solid var(--line);
  padding: 0.35rem 0.45rem 0.55rem;
}

.facet-option {
  display: flex;
  align-items: flex-start;
  gap: 0.45rem;
  padding: 0.3rem 0.35rem;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.8rem;
  color: #c9d4e5;
}

.facet-option:hover { background: rgba(255, 255, 255, 0.04); }

.opt-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.opt-count {
  color: var(--muted);
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
}

.facet-empty { color: var(--muted); font-size: 0.78rem; padding: 0.5rem; }

@media (max-width: 960px) {
  .filter-rail {
    border-right: none;
    border-bottom: 1px solid var(--line);
    max-height: 320px;
  }
}
</style>

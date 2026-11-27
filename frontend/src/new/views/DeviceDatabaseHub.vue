<template>
  <div class="device-database-hub">
    <header class="hub-hero">
      <p class="eyebrow">设备数据库</p>
      <h1>选择要查看的设备库</h1>
      <p class="subtitle">主机与存储型号从这里进入；后续新增的设备类型也会收在同一入口下，避免首页菜单过长。</p>
    </header>

    <div class="hub-grid">
      <button type="button" class="hub-card" @click="$emit('open', 'server-devices')">
        <span class="material-symbols-outlined hub-icon">dns</span>
        <div class="hub-copy">
          <h2>主机设备库</h2>
          <p>服务器、小型机等主机型号的分类、官方产品定义与标准配置价格，随服务器定价模型联动。</p>
        </div>
        <span class="material-symbols-outlined hub-arrow">arrow_forward</span>
      </button>

      <button type="button" class="hub-card" @click="$emit('open', 'storage-devices')">
        <span class="material-symbols-outlined hub-icon">storage</span>
        <div class="hub-copy">
          <h2>存储设备库</h2>
          <p>存储阵列、带库等型号的标准配置价格、型号配置与实际配置试算。</p>
        </div>
        <span class="material-symbols-outlined hub-arrow">arrow_forward</span>
      </button>

      <button type="button" class="hub-card" @click="$emit('open', 'other-devices')">
        <span class="material-symbols-outlined hub-icon">devices_other</span>
        <div class="hub-copy">
          <h2>其它设备库</h2>
          <p>KVM切换器、LCD控制台/KMM、NTP时钟、串口管理器、网络USB与SDN控制器的标准配置价格与实际配置试算。</p>
        </div>
        <span class="material-symbols-outlined hub-arrow">arrow_forward</span>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
defineEmits<{
  open: [view: 'server-devices' | 'storage-devices' | 'other-devices']
}>()
</script>

<style scoped>
.device-database-hub {
  flex: 1;
  min-height: 100%;
  padding: 2rem 2.25rem 3rem;
  background: #0B1120;
  color: #f8fafc;
  font-family: "Space Grotesk", "Noto Sans SC", sans-serif;
}

.hub-hero {
  max-width: 920px;
  margin-bottom: 1.75rem;
}

.eyebrow {
  margin: 0 0 0.35rem;
  color: #7ea2ff;
  font-size: 0.75rem;
  letter-spacing: 0.08em;
}

.hub-hero h1 {
  margin: 0;
  font-size: 1.65rem;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.subtitle {
  margin: 0.5rem 0 0;
  color: #94a3b8;
  font-size: 0.9rem;
  line-height: 1.6;
}

.hub-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 1rem;
  max-width: 920px;
}

.hub-card {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  padding: 1.25rem 1.15rem;
  text-align: left;
  border: 1px solid #232f48;
  border-radius: 0.85rem;
  background: #151e32;
  color: inherit;
  cursor: pointer;
  transition: border-color 0.2s, background-color 0.2s, transform 0.2s;
}

.hub-card:hover {
  border-color: #135bec;
  background: #18233c;
  transform: translateY(-1px);
}

.hub-icon {
  font-size: 1.75rem;
  color: #135bec;
  margin-top: 0.1rem;
}

.hub-copy {
  flex: 1;
  min-width: 0;
}

.hub-copy h2 {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 600;
}

.hub-copy p {
  margin: 0.4rem 0 0;
  color: #94a3b8;
  font-size: 0.85rem;
  line-height: 1.55;
}

.hub-arrow {
  font-size: 1.25rem;
  color: #64748b;
  margin-top: 0.15rem;
}

.hub-card:hover .hub-arrow {
  color: #135bec;
}
</style>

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

      <button type="button" class="hub-card" @click="$emit('open', 'facility-devices')">
        <span class="material-symbols-outlined hub-icon">bolt</span>
        <div class="hub-copy">
          <h2>动环设备库</h2>
          <p>UPS电源、精密空调、机柜/微模块、柴发、配电/PDU与动环监控的标准配置参考价、型号配置与实际配置试算。</p>
        </div>
        <span class="material-symbols-outlined hub-arrow">arrow_forward</span>
      </button>

      <button type="button" class="hub-card" @click="$emit('open', 'security-devices')">
        <span class="material-symbols-outlined hub-icon">shield</span>
        <div class="hub-copy">
          <h2>安全设备库</h2>
          <p>防火墙/UTM、IPS/IDS/抗DDoS、安全审计/堡垒机/漏扫、VPN/网闸与WAF/态势感知的标准配置参考价与试算。</p>
        </div>
        <span class="material-symbols-outlined hub-arrow">arrow_forward</span>
      </button>

      <button type="button" class="hub-card" @click="$emit('open', 'network-devices')">
        <span class="material-symbols-outlined hub-icon">lan</span>
        <div class="hub-copy">
          <h2>网络设备库</h2>
          <p>以太网交换机、路由器、无线AP/AC、负载均衡与程控/光传输设备的标准配置参考价、型号配置与实际配置试算。</p>
        </div>
        <span class="material-symbols-outlined hub-arrow">arrow_forward</span>
      </button>

      <button type="button" class="hub-card" @click="$emit('open', 'software-devices')">
        <span class="material-symbols-outlined hub-icon">terminal</span>
        <div class="hub-copy">
          <h2>软件产品库</h2>
          <p>商业操作系统、数据库、中间件、虚拟化/超融合、备份双活、网络SDN与开源软件支持基准的参考价与实际规模试算。</p>
        </div>
        <span class="material-symbols-outlined hub-arrow">arrow_forward</span>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
defineEmits<{
  open: [view: 'server-devices' | 'storage-devices' | 'other-devices' | 'facility-devices' | 'security-devices' | 'network-devices' | 'software-devices']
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

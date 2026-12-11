<template>
  <div class="admin-dashboard">
    <!-- Sidebar -->
    <aside class="sidebar" :class="{ collapsed: sidebarCollapsed }">
      <div class="sidebar-header">
        <div class="logo">
          <span class="material-symbols-outlined">smart_toy</span>
          <span v-show="!sidebarCollapsed" class="logo-text">AI Quote Admin</span>
        </div>
        <button class="collapse-btn" @click="toggleSidebar">
          <span class="material-symbols-outlined">{{ sidebarCollapsed ? 'chevron_right' : 'chevron_left' }}</span>
        </button>
      </div>

      <nav class="sidebar-nav">
        <div class="nav-section">
          <div v-show="!sidebarCollapsed" class="nav-section-title">数据管理</div>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'itinfra' }"
            @click.prevent="switchModule('itinfra')"
          >
            <span class="material-symbols-outlined">storage</span>
            <span v-show="!sidebarCollapsed" class="nav-text">设备库管理</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'manufacturer' }"
            @click.prevent="switchModule('manufacturer')"
          >
            <span class="material-symbols-outlined">factory</span>
            <span v-show="!sidebarCollapsed" class="nav-text">品牌管理</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'field-config' }"
            @click.prevent="switchModule('field-config')"
          >
            <span class="material-symbols-outlined">tune</span>
            <span v-show="!sidebarCollapsed" class="nav-text">字段配置</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'lenovo-models' }"
            @click.prevent="switchModule('lenovo-models')"
          >
            <span class="material-symbols-outlined">database</span>
            <span v-show="!sidebarCollapsed" class="nav-text">联想框架机型库</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'gpu' }"
            @click.prevent="switchModule('gpu')"
          >
            <span class="material-symbols-outlined">memory</span>
            <span v-show="!sidebarCollapsed" class="nav-text">GPU 价格</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'spare' }"
            @click.prevent="switchModule('spare')"
          >
            <span class="material-symbols-outlined">inventory_2</span>
            <span v-show="!sidebarCollapsed" class="nav-text">备件管理</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'manual' }"
            @click.prevent="switchModule('manual')"
          >
            <span class="material-symbols-outlined">handyman</span>
            <span v-show="!sidebarCollapsed" class="nav-text">手动匹配</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'semantic-dict' }"
            @click.prevent="switchModule('semantic-dict')"
          >
            <span class="material-symbols-outlined">spellcheck</span>
            <span v-show="!sidebarCollapsed" class="nav-text">语义词典</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'personnel' }"
            @click.prevent="switchModule('personnel')"
          >
            <span class="material-symbols-outlined">badge</span>
            <span v-show="!sidebarCollapsed" class="nav-text">服务人员数据</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'single-service' }"
            @click.prevent="switchModule('single-service')"
          >
            <span class="material-symbols-outlined">confirmation_number</span>
            <span v-show="!sidebarCollapsed" class="nav-text">单次服务数据</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'outsourced' }"
            @click.prevent="switchModule('outsourced')"
          >
            <span class="material-symbols-outlined">work</span>
            <span v-show="!sidebarCollapsed" class="nav-text">驻场人员岗位薪资</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'dispatch-service' }"
            @click.prevent="switchModule('dispatch-service')"
          >
            <span class="material-symbols-outlined">local_shipping</span>
            <span v-show="!sidebarCollapsed" class="nav-text">派单服务数据</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'superimposed-price' }"
            @click.prevent="switchModule('superimposed-price')"
          >
            <span class="material-symbols-outlined">layers</span>
            <span v-show="!sidebarCollapsed" class="nav-text">叠加单价数据</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'city-social-insurance' }"
            @click.prevent="switchModule('city-social-insurance')"
          >
            <span class="material-symbols-outlined">location_city</span>
            <span v-show="!sidebarCollapsed" class="nav-text">城市社保基准</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'relocation-vehicle' }"
            @click.prevent="switchModule('relocation-vehicle')"
          >
            <span class="material-symbols-outlined">local_shipping</span>
            <span v-show="!sidebarCollapsed" class="nav-text">机房搬迁车型数据</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'china-city-tier' }"
            @click.prevent="switchModule('china-city-tier')"
          >
            <span class="material-symbols-outlined">map</span>
            <span v-show="!sidebarCollapsed" class="nav-text">中国城市分级表</span>
          </a>
        </div>

        <div class="nav-section">
          <div v-show="!sidebarCollapsed" class="nav-section-title">产品管理</div>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'product-mgmt' }"
            @click.prevent="switchModule('product-mgmt')"
          >
            <span class="material-symbols-outlined">category</span>
            <span v-show="!sidebarCollapsed" class="nav-text">产品分类管理</span>
          </a>
        </div>

        <div class="nav-section">
          <div v-show="!sidebarCollapsed" class="nav-section-title">价格因子</div>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'rate' }"
            @click.prevent="switchModule('rate')"
          >
            <span class="material-symbols-outlined">tune</span>
            <span v-show="!sidebarCollapsed" class="nav-text">维保费率</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'service' }"
            @click.prevent="switchModule('service')"
          >
            <span class="material-symbols-outlined">verified</span>
            <span v-show="!sidebarCollapsed" class="nav-text">服务级别</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'parameter' }"
            @click.prevent="switchModule('parameter')"
          >
            <span class="material-symbols-outlined">settings_applications</span>
            <span v-show="!sidebarCollapsed" class="nav-text">调价参数</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'lenovo-framework' }"
            @click.prevent="switchModule('lenovo-framework')"
          >
            <span class="material-symbols-outlined">corporate_fare</span>
            <span v-show="!sidebarCollapsed" class="nav-text">联想框架报价</span>
          </a>
        </div>

        <div class="nav-section">
          <button
            type="button"
            class="nav-group-toggle"
            :class="{ open: pricingModelNavOpen, active: isPricingSectionActive }"
            @click="togglePricingModelNav"
            :title="sidebarCollapsed ? '定价模型' : undefined"
          >
            <span class="material-symbols-outlined">account_tree</span>
            <span v-show="!sidebarCollapsed" class="nav-text">定价模型</span>
            <span v-show="!sidebarCollapsed" class="material-symbols-outlined nav-caret" :class="{ open: pricingModelNavOpen }">expand_more</span>
          </button>

          <div v-show="pricingModelNavOpen || sidebarCollapsed" class="nav-group-body">
            <button
              v-show="!sidebarCollapsed"
              type="button"
              class="nav-subgroup-title"
              @click="serverPricingGroupOpen = !serverPricingGroupOpen"
            >
              <span>服务器定价模型</span>
              <span class="material-symbols-outlined nav-caret" :class="{ open: serverPricingGroupOpen }">expand_more</span>
            </button>
            <template v-if="serverPricingGroupOpen || sidebarCollapsed">
              <a
                v-for="item in serverPricingNav"
                :key="item.module"
                href="#"
                class="nav-item nav-child"
                :class="{ active: activeModule === item.module }"
                @click.prevent="switchModule(item.module)"
              >
                <span class="material-symbols-outlined">{{ item.icon }}</span>
                <span v-show="!sidebarCollapsed" class="nav-text">{{ item.title }}</span>
              </a>
            </template>

            <button
              v-show="!sidebarCollapsed"
              type="button"
              class="nav-subgroup-title"
              @click="storagePricingGroupOpen = !storagePricingGroupOpen"
            >
              <span>存储定价模型</span>
              <span class="material-symbols-outlined nav-caret" :class="{ open: storagePricingGroupOpen }">expand_more</span>
            </button>
            <template v-if="storagePricingGroupOpen || sidebarCollapsed">
              <a
                v-for="item in storagePricingNav"
                :key="item.module"
                href="#"
                class="nav-item nav-child"
                :class="{ active: activeModule === item.module }"
                @click.prevent="switchModule(item.module)"
              >
                <span class="material-symbols-outlined">{{ item.icon }}</span>
                <span v-show="!sidebarCollapsed" class="nav-text">{{ item.title }}</span>
              </a>
            </template>

            <button
              v-show="!sidebarCollapsed"
              type="button"
              class="nav-subgroup-title"
              @click="otherPricingGroupOpen = !otherPricingGroupOpen"
            >
              <span>其它设备定价模型</span>
              <span class="material-symbols-outlined nav-caret" :class="{ open: otherPricingGroupOpen }">expand_more</span>
            </button>
            <template v-if="otherPricingGroupOpen || sidebarCollapsed">
              <a
                v-for="item in otherPricingNav"
                :key="item.module"
                href="#"
                class="nav-item nav-child"
                :class="{ active: activeModule === item.module }"
                @click.prevent="switchModule(item.module)"
              >
                <span class="material-symbols-outlined">{{ item.icon }}</span>
                <span v-show="!sidebarCollapsed" class="nav-text">{{ item.title }}</span>
              </a>
            </template>

            <button
              v-show="!sidebarCollapsed"
              type="button"
              class="nav-subgroup-title"
              @click="facilityPricingGroupOpen = !facilityPricingGroupOpen"
            >
              <span>动环定价模型</span>
              <span class="material-symbols-outlined nav-caret" :class="{ open: facilityPricingGroupOpen }">expand_more</span>
            </button>
            <template v-if="facilityPricingGroupOpen || sidebarCollapsed">
              <a
                v-for="item in facilityPricingNav"
                :key="item.module"
                href="#"
                class="nav-item nav-child"
                :class="{ active: activeModule === item.module }"
                @click.prevent="switchModule(item.module)"
              >
                <span class="material-symbols-outlined">{{ item.icon }}</span>
                <span v-show="!sidebarCollapsed" class="nav-text">{{ item.title }}</span>
              </a>
            </template>

            <button
              v-show="!sidebarCollapsed"
              type="button"
              class="nav-subgroup-title"
              @click="securityPricingGroupOpen = !securityPricingGroupOpen"
            >
              <span>安全定价模型</span>
              <span class="material-symbols-outlined nav-caret" :class="{ open: securityPricingGroupOpen }">expand_more</span>
            </button>
            <template v-if="securityPricingGroupOpen || sidebarCollapsed">
              <a
                v-for="item in securityPricingNav"
                :key="item.module"
                href="#"
                class="nav-item nav-child"
                :class="{ active: activeModule === item.module }"
                @click.prevent="switchModule(item.module)"
              >
                <span class="material-symbols-outlined">{{ item.icon }}</span>
                <span v-show="!sidebarCollapsed" class="nav-text">{{ item.title }}</span>
              </a>
            </template>

            <button
              v-show="!sidebarCollapsed"
              type="button"
              class="nav-subgroup-title"
              @click="networkPricingGroupOpen = !networkPricingGroupOpen"
            >
              <span>网络定价模型</span>
              <span class="material-symbols-outlined nav-caret" :class="{ open: networkPricingGroupOpen }">expand_more</span>
            </button>
            <template v-if="networkPricingGroupOpen || sidebarCollapsed">
              <a
                v-for="item in networkPricingNav"
                :key="item.module"
                href="#"
                class="nav-item nav-child"
                :class="{ active: activeModule === item.module }"
                @click.prevent="switchModule(item.module)"
              >
                <span class="material-symbols-outlined">{{ item.icon }}</span>
                <span v-show="!sidebarCollapsed" class="nav-text">{{ item.title }}</span>
              </a>
            </template>

            <button
              v-show="!sidebarCollapsed"
              type="button"
              class="nav-subgroup-title"
              @click="softwarePricingGroupOpen = !softwarePricingGroupOpen"
            >
              <span>软件定价模型</span>
              <span class="material-symbols-outlined nav-caret" :class="{ open: softwarePricingGroupOpen }">expand_more</span>
            </button>
            <template v-if="softwarePricingGroupOpen || sidebarCollapsed">
              <a
                v-for="item in softwarePricingNav"
                :key="item.module"
                href="#"
                class="nav-item nav-child"
                :class="{ active: activeModule === item.module }"
                @click.prevent="switchModule(item.module)"
              >
                <span class="material-symbols-outlined">{{ item.icon }}</span>
                <span v-show="!sidebarCollapsed" class="nav-text">{{ item.title }}</span>
              </a>
            </template>
          </div>
        </div>

        <div class="nav-section">
          <div v-show="!sidebarCollapsed" class="nav-section-title">系统</div>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'settings' }"
            @click.prevent="switchModule('settings')"
          >
            <span class="material-symbols-outlined">settings</span>
            <span v-show="!sidebarCollapsed" class="nav-text">系统设置</span>
          </a>
          <a
            href="#"
            class="nav-item"
            :class="{ active: activeModule === 'terms' }"
            @click.prevent="switchModule('terms')"
          >
            <span class="material-symbols-outlined">gavel</span>
            <span v-show="!sidebarCollapsed" class="nav-text">服务条款</span>
          </a>
        </div>
      </nav>

      <div class="sidebar-footer">
        <button class="logout-btn" @click="handleLogout">
          <span class="material-symbols-outlined">logout</span>
          <span v-show="!sidebarCollapsed" class="nav-text">退出登录</span>
        </button>
      </div>
    </aside>

    <!-- Main Content -->
    <main class="main-content">
      <!-- Header -->
      <header class="header">
        <div class="header-left">
          <h1 class="page-title">{{ moduleTitles[activeModule] }}</h1>
          <p class="page-subtitle">{{ moduleDescriptions[activeModule] }}</p>
        </div>
        <div class="header-right">
          <div class="user-info">
            <span class="material-symbols-outlined user-icon">account_circle</span>
            <span class="user-name">{{ displayUsername }}</span>
          </div>
          <a href="/" class="back-to-app">
            <span class="material-symbols-outlined">home</span>
            返回应用
          </a>
        </div>
      </header>

      <!-- Content Area -->
      <div class="content-area">
        <!-- 数据管理模块 -->
        <!-- 设备库管理（统一，内含数据源切换） -->
        <div v-show="activeModule === 'itinfra'" class="module-content full-height">
          <ITInfrastructureLibrary />
        </div>

        <!-- 品牌管理 -->
        <div v-show="activeModule === 'manufacturer'" class="module-content full-height">
          <ManufacturerManagement />
        </div>

        <!-- 字段配置 -->
        <div v-show="activeModule === 'field-config'" class="module-content full-height">
          <DeviceFieldConfigManagement />
        </div>

        <!-- 联想框架机型库 -->
        <div v-show="activeModule === 'lenovo-models'" class="module-content full-height">
          <LenovoFrameworkModelsManagement />
        </div>

        <!-- GPU 价格管理 -->
        <div v-show="activeModule === 'gpu'" class="module-content">
          <GPUPriceManagement @api-call="makeApiCall" />
        </div>

        <!-- 备件管理 -->
        <div v-show="activeModule === 'spare'" class="module-content">
          <SparePartsManagement @api-call="makeApiCall" />
        </div>

        <!-- 手动匹配管理 -->
        <div v-show="activeModule === 'manual'" class="module-content">
          <ManualMatchingManagement />
        </div>

        <!-- 语义词典管理 -->
        <div v-show="activeModule === 'semantic-dict'" class="module-content full-height">
          <SemanticDictionaryManagement />
        </div>

        <!-- 服务人员数据管理 -->
        <div v-show="activeModule === 'personnel'" class="module-content full-height">
          <ServicePersonnelManagement />
        </div>

        <!-- 单次服务数据管理 -->
        <div v-show="activeModule === 'single-service'" class="module-content full-height">
          <SingleServiceManagement />
        </div>

        <!-- 驻场人员岗位及薪资管理 -->
        <div v-show="activeModule === 'outsourced'" class="module-content full-height">
          <JobPositionManagement />
        </div>

        <!-- 派单服务数据管理 -->
        <div v-show="activeModule === 'dispatch-service'" class="module-content full-height">
          <DispatchServiceManagement />
        </div>

        <!-- 叠加单价数据管理 -->
        <div v-show="activeModule === 'superimposed-price'" class="module-content full-height">
          <SuperimposedPriceManagement />
        </div>

        <!-- 城市社保基准管理 -->
        <div v-show="activeModule === 'city-social-insurance'" class="module-content full-height">
          <CitySocialInsurance />
        </div>

        <!-- 机房搬迁车型数据 -->
        <div v-show="activeModule === 'relocation-vehicle'" class="module-content full-height">
          <RelocationVehicleManagement />
        </div>

        <!-- 中国城市分级表 -->
        <div v-show="activeModule === 'china-city-tier'" class="module-content full-height">
          <ChinaCityTierManagement />
        </div>

        <!-- 产品管理模块 -->
        <div v-show="activeModule === 'product-mgmt'" class="module-content full-height">
          <ProductManagement />
        </div>

        <!-- 价格因子模块 -->
        <!-- 维保费率管理 -->
        <div v-show="activeModule === 'rate'" class="module-content">
          <RateManagement @api-call="makeApiCall" />
        </div>

        <!-- 服务级别管理 -->
        <div v-show="activeModule === 'service'" class="module-content">
          <ServiceLevelManagement @api-call="makeApiCall" />
        </div>

        <!-- 调价参数管理 -->
        <div v-show="activeModule === 'parameter'" class="module-content">
          <ProductParameterManagement />
        </div>

        <!-- 联想框架报价管理 -->
        <div v-show="activeModule === 'lenovo-framework'" class="module-content">
          <LenovoFrameworkManagement />
        </div>

        <!-- 服务器定价模型：切换时重新挂载，保证看到联动后的最新计算结果 -->
        <div v-if="activeModule === 'sp-config-types'" class="module-content full-height">
          <ServerConfigTypes />
        </div>
        <div v-else-if="activeModule.startsWith('sp-')" class="module-content full-height">
          <ServerPricingSheet :key="activeModule" :sheet-key="activeModule.slice(3)" />
        </div>

        <!-- 存储定价模型 -->
        <div v-else-if="activeModule.startsWith('sto-')" class="module-content full-height">
          <StoragePricingSheet :key="activeModule" :sheet-key="activeModule.slice(4)" />
        </div>

        <!-- 其它设备定价模型 -->
        <div v-else-if="activeModule.startsWith('oth-')" class="module-content full-height">
          <OtherPricingSheet :key="activeModule" :sheet-key="activeModule.slice(4)" />
        </div>

        <!-- 动环定价模型 -->
        <div v-else-if="activeModule.startsWith('fac-')" class="module-content full-height">
          <FacilityPricingSheet :key="activeModule" :sheet-key="activeModule.slice(4)" />
        </div>

        <!-- 安全定价模型 -->
        <div v-else-if="activeModule.startsWith('sec-')" class="module-content full-height">
          <SecurityPricingSheet :key="activeModule" :sheet-key="activeModule.slice(4)" />
        </div>

        <!-- 网络定价模型 -->
        <div v-else-if="activeModule.startsWith('net-')" class="module-content full-height">
          <NetworkPricingSheet :key="activeModule" :sheet-key="activeModule.slice(4)" />
        </div>

        <!-- 软件定价模型 -->
        <div v-else-if="activeModule.startsWith('sw-')" class="module-content full-height">
          <SoftwarePricingSheet :key="activeModule" :sheet-key="activeModule.slice(3)" />
        </div>

        <!-- 系统模块 -->
        <!-- 系统设置 -->
        <div v-show="activeModule === 'settings'" class="module-content">
          <SystemSettings />
        </div>

        <!-- 服务条款管理 -->
        <div v-show="activeModule === 'terms'" class="module-content">
          <ServiceTermsManagement />
        </div>
      </div>
    </main>

    <!-- Toast Notification -->
    <div v-if="toast.show" class="toast" :class="toast.type">
      <span class="material-symbols-outlined">{{ toast.icon }}</span>
      <span>{{ toast.message }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import RateManagement from '../components/admin/RateManagement.vue'
import ServiceLevelManagement from '../components/admin/ServiceLevelManagement.vue'
import ProductParameterManagement from '../components/admin/ProductParameterManagement.vue'
import GPUPriceManagement from '../components/admin/GPUPriceManagement.vue'
import SparePartsManagement from '../components/admin/SparePartsManagement.vue'
import ManualMatchingManagement from '../components/admin/ManualMatchingManagement.vue'
import SemanticDictionaryManagement from '../components/admin/SemanticDictionaryManagement.vue'
import SystemSettings from '../components/admin/SystemSettings.vue'
import ServiceTermsManagement from '../components/admin/ServiceTermsManagement.vue'
import ITInfrastructureLibrary from '../components/admin/ITInfrastructureLibrary.vue'
import ManufacturerManagement from '../components/admin/ManufacturerManagement.vue'
import DeviceFieldConfigManagement from '../components/admin/DeviceFieldConfigManagement.vue'
import ProductManagement from '../components/admin/ProductManagement.vue'
import ServicePersonnelManagement from '../components/admin/ServicePersonnelManagement.vue'
import SingleServiceManagement from '../components/admin/SingleServiceManagement.vue'
import JobPositionManagement from '../components/admin/JobPositionManagement.vue'
import DispatchServiceManagement from '../components/admin/DispatchServiceManagement.vue'
import SuperimposedPriceManagement from '../components/admin/SuperimposedPriceManagement.vue'
import CitySocialInsurance from '../components/admin/CitySocialInsurance.vue'
import RelocationVehicleManagement from '../components/admin/RelocationVehicleManagement.vue'
import ChinaCityTierManagement from '../components/admin/ChinaCityTierManagement.vue'
import LenovoFrameworkManagement from '../components/admin/LenovoFrameworkManagement.vue'
import LenovoFrameworkModelsManagement from '../components/admin/LenovoFrameworkModelsManagement.vue'
import ServerPricingSheet from '../components/admin/ServerPricingSheet.vue'
import ServerConfigTypes from '../components/admin/ServerConfigTypes.vue'
import StoragePricingSheet from '../components/admin/StoragePricingSheet.vue'
import OtherPricingSheet from '../components/admin/OtherPricingSheet.vue'
import FacilityPricingSheet from '../components/admin/FacilityPricingSheet.vue'
import SecurityPricingSheet from '../components/admin/SecurityPricingSheet.vue'
import NetworkPricingSheet from '../components/admin/NetworkPricingSheet.vue'
import SoftwarePricingSheet from '../components/admin/SoftwarePricingSheet.vue'
import { SERVER_PRICING_SHEETS } from '../components/admin/serverPricingSheets'

const SOFTWARE_PRICING_META: Array<{ key: string; title: string; icon: string; desc: string }> = [
  { key: 'params', title: '推算规则', icon: 'functions', desc: '软件定价七级逻辑阶梯参数（62项底座、授权扩展包与开源支持基数），修改后实时联动全库 925 条软件台账' },
  { key: 'parts', title: '授权组件库', icon: 'extension', desc: '57 个标准软件组件与授权包 PN；仅商业基础底座乘厂商梯队系数，扩容单元与开源支持包恒为 1.0' },
  { key: 'templates', title: '标准配置模板', icon: 'dashboard_customize', desc: '7 大软件报价族 × 39 套标准配置模板（严格单调递增，零价格倒挂）' },
  { key: 'boms', title: '标准配置BOM', icon: 'list_alt', desc: '各软件模板标准起配数量 vs 企业集群规模参考数量清单，支持实际核数/容量/网元试算' },
  { key: 'brands', title: '厂商系数', icon: 'workspace_premium', desc: '69 家软件厂商商业/开源梯队系数（含原表拼写笔误与并购更名治理标注）' },
  { key: 'devices', title: '软件产品库', icon: 'terminal', desc: '925 条软件台账全量映射（827 条独立计价软件 + 98 条随硬件附带/跨类一体机）' },
]
const softwarePricingNav = SOFTWARE_PRICING_META.map(x => ({
  module: `sw-${x.key}`,
  title: x.title,
  icon: x.icon,
}))

const NETWORK_PRICING_META: Array<{ key: string; title: string; icon: string; desc: string }> = [
  { key: 'params', title: '推算规则', icon: 'functions', desc: '网络设备通用线卡/光模块/AP许可与核心主机/机箱底座基准单价，修改后实时联动部件、模板及 14,059 台设备参考价' },
  { key: 'parts', title: '部件库', icon: 'memory', desc: '网络部件 PN 单价库；底座类乘品牌系数，业务板卡/光模块/冗余电源/PoE升级/AP许可/负载均衡软件恒为 1.0' },
  { key: 'templates', title: '标准配置模板', icon: 'dashboard_customize', desc: '5 大报价族 × 24 套标准配置模板（以太网交换机 / 路由器 / 无线网络设备 / 负载均衡 / 程控与光传输及其他）' },
  { key: 'boms', title: '标准配置BOM', icon: 'list_alt', desc: '各模板细化部件清单（半配 vs 满配），支持按框式槽位数 / AC最大管理AP数 / 双冗余电源动态驱动' },
  { key: 'brands', title: '品牌系数', icon: 'workspace_premium', desc: '厂商梯队系数（0.88~1.25），仅作用于核心网络主机/框式机箱底座，不乘通用扩展件' },
  { key: 'devices', title: '网络设备库', icon: 'lan', desc: '14,059 台网络设备三价分离视图（原价 / 标配参考价 / 满配参考价）' },
]
const networkPricingNav = NETWORK_PRICING_META.map(x => ({
  module: `net-${x.key}`,
  title: x.title,
  icon: x.icon,
}))

const SECURITY_PRICING_META: Array<{ key: string; title: string; icon: string; desc: string }> = [
  { key: 'params', title: '推算规则', icon: 'functions', desc: '安全设备通用模块/板卡/许可与核心底座基准单价，修改后实时联动部件、模板及 6,930 台设备参考价' },
  { key: 'parts', title: '部件库', icon: 'memory', desc: '安全部件 PN 单价库；底座类乘品牌系数，业务板卡/接口卡/特征库许可/冗余电源/审计盘恒为 1.0' },
  { key: 'templates', title: '标准配置模板', icon: 'dashboard_customize', desc: '5 大报价族 × 22 套标准配置模板（防火墙与UTM / IPS与抗DDoS / 安全审计与堡垒机 / VPN与网闸 / WAF与态势感知）' },
  { key: 'boms', title: '标准配置BOM', icon: 'list_alt', desc: '各模板细化部件清单（半配 vs 满配），支持按框式槽位数 / 吞吐量Gbps / 审计存储TB / 冗余电源动态驱动' },
  { key: 'brands', title: '品牌系数', icon: 'workspace_premium', desc: '厂商梯队系数（0.92~1.25），仅作用于核心安全主机/机箱底座，不乘通用扩展件' },
  { key: 'devices', title: '安全设备库', icon: 'shield', desc: '6,930 台安全设备三价分离视图（原价 / 标配参考价 / 满配参考价）' },
]
const securityPricingNav = SECURITY_PRICING_META.map(x => ({
  module: `sec-${x.key}`,
  title: x.title,
  icon: x.icon,
}))

const FACILITY_PRICING_META: Array<{ key: string; title: string; icon: string; desc: string }> = [
  { key: 'params', title: '推算规则', icon: 'functions', desc: '动环设备通用模块与核心底座基准单价，修改后实时联动部件、模板及 5,586 台设备参考价' },
  { key: 'parts', title: '部件库', icon: 'memory', desc: '动环部件 PN 单价库；底座类乘品牌系数，功率模块/制冷核心/电池/支路恒为 1.0' },
  { key: 'templates', title: '标准配置模板', icon: 'dashboard_customize', desc: '6 大报价族 × 22 套标准配置模板（UPS / 精密空调 / 机柜与微模块 / 柴发 / 配电PDU / 动环监控）' },
  { key: 'boms', title: '标准配置BOM', icon: 'list_alt', desc: '各模板细化部件清单（半配 vs 满配），支持按 kVA / 制冷量kW / 柴发kW 动态驱动' },
  { key: 'brands', title: '品牌系数', icon: 'workspace_premium', desc: '厂商梯队系数（0.85~1.25），仅作用于核心底座，不乘通用扩展组件' },
  { key: 'devices', title: '动环设备库', icon: 'bolt', desc: '5,586 台动环设备三价分离视图（原价 / 标配参考价 / 满配参考价）' },
]
const facilityPricingNav = FACILITY_PRICING_META.map(x => ({
  module: `fac-${x.key}`,
  title: x.title,
  icon: x.icon,
}))

const OTHER_PRICING_META: Array<{ key: string; title: string; icon: string; desc: string }> = [
  { key: 'params', title: '推算规则', icon: 'functions', desc: '其它设备通用模块与核心底座基准单价，修改后实时联动部件、模板及 128 台设备参考价' },
  { key: 'parts', title: '部件库', icon: 'memory', desc: '其它设备部件 PN 单价库；底座类乘品牌系数，CIM/通道/授权/通用件恒为 1.0' },
  { key: 'templates', title: '标准配置模板', icon: 'dashboard_customize', desc: '6 大报价族 × 13 套标准配置模板（KVM / KMM / NTP / 串口 / 网络USB / SDN）' },
  { key: 'boms', title: '标准配置BOM', icon: 'list_alt', desc: '各模板细化部件清单（半配数量 vs 满配数量），支持动态端口/并发数缩放与增删改' },
  { key: 'brands', title: '品牌系数', icon: 'workspace_premium', desc: '厂商梯队系数（0.70~1.30），仅作用于核心底座，不乘通用附件/模块' },
  { key: 'devices', title: '其它设备库', icon: 'devices_other', desc: '128 台其它设备逐台模板调整与三价分离视图（原价 / 半配参考价 / 满配参考价）' },
]
const otherPricingNav = OTHER_PRICING_META.map(x => ({
  module: `oth-${x.key}`,
  title: x.title,
  icon: x.icon,
}))

const STORAGE_PRICING_META: Array<{ key: string; title: string; icon: string; desc: string }> = [
  { key: 'params', title: '推算规则', icon: 'functions', desc: '存储通用件与核心底座基准单价，修改后实时联动部件、模板及 3,412 台设备参考价' },
  { key: 'parts', title: '部件库', icon: 'memory', desc: '存储部件 PN 单价库；底座类乘品牌系数，通用盘/缓存/LTO/许可恒为 1.0' },
  { key: 'templates', title: '标准配置模板', icon: 'dashboard_customize', desc: '9 大报价族 × 44 套标准配置模板（扩展柜按半配，含超旗舰大型机 VTL）' },
  { key: 'boms', title: '标准配置BOM', icon: 'list_alt', desc: '各存储模板的细化部件清单（标准数量 vs 满配数量），支持增删改实时重算' },
  { key: 'brands', title: '品牌系数', icon: 'workspace_premium', desc: '厂商梯队系数（0.90~1.20），仅作用于核心底座，不乘通用硬盘' },
  { key: 'devices', title: '存储设备库', icon: 'storage', desc: '3,416 台存储设备逐台模板调整与三价分离视图（原价 / 标准配置价 / 满配参考价）' },
]
const storagePricingNav = STORAGE_PRICING_META.map(x => ({
  module: `sto-${x.key}`,
  title: x.title,
  icon: x.icon,
}))

const SERVER_PRICING_ORDER = ['params', 'parts', 'cpu-maps', 'templates', 'boms', 'config-types', 'frames', 'field-notes', 'brands', 'devices']
// 配置类型由模板、BOM、CPU对照组合而成，只读，单独页面展示
const SERVER_PRICING_VIEWS: Record<string, { title: string; icon: string }> = {
  'config-types': { title: '配置类型', icon: 'category' },
}
const sheetMeta = (key: string) => SERVER_PRICING_SHEETS[key] ?? SERVER_PRICING_VIEWS[key]
const serverPricingNav = SERVER_PRICING_ORDER.map(key => ({
  module: `sp-${key}`,
  title: sheetMeta(key).title,
  icon: sheetMeta(key).icon,
}))
const SERVER_PRICING_DESCRIPTIONS: Record<string, string> = {
  params: '命名参数与底座倒推公式，修改后部件单价、模板金额与全部设备锚价实时联动',
  parts: '部件 PN 单价，可为固定值或引用推算规则的公式',
  'cpu-maps': '插座类 | 代际 | 档次 → CPU PN 与颗数',
  templates: '标准配置模板的底座公式与 BOM 汇总金额',
  boms: '各模板的标准配置清单，决定模板内存 / 硬盘 / RAID / GPU 金额',
  frames: '高密 / 液冷整框：节点数 × 节点锚价 + 机框',
  'field-notes': '设备主数据字段口径说明',
  brands: '厂商品牌系数，乘在有模板的锚价上',
  devices: '逐台调整主机定价变量（模板、档次、代际、满配槽位），实时查看标准配置整机价与满配参考价',
  'config-types': '模板 × 代际 × 档次组合成的标准配置，CPU 进配置行；查看各配置类型的配置行、引用设备与型号调整',
}

const router = useRouter()

// API Base URL
const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002'

// State
const sidebarCollapsed = ref(false)
const activeModule = ref('rate')
const displayUsername = ref('')

const pricingModelNavOpen = ref(true)
const serverPricingGroupOpen = ref(true)
const storagePricingGroupOpen = ref(true)
const otherPricingGroupOpen = ref(true)
const facilityPricingGroupOpen = ref(true)
const securityPricingGroupOpen = ref(true)
const networkPricingGroupOpen = ref(true)
const softwarePricingGroupOpen = ref(true)
const isPricingSectionActive = computed(() =>
  activeModule.value.startsWith('sp-') || activeModule.value.startsWith('sto-') || activeModule.value.startsWith('oth-') || activeModule.value.startsWith('fac-') || activeModule.value.startsWith('sec-') || activeModule.value.startsWith('net-') || activeModule.value.startsWith('sw-')
)

function togglePricingModelNav() {
  if (sidebarCollapsed.value) {
    sidebarCollapsed.value = false
    pricingModelNavOpen.value = true
    return
  }
  pricingModelNavOpen.value = !pricingModelNavOpen.value
}

const moduleTitles: Record<string, string> = {
  itinfra: 'IT基础架构库',
  office: '终端设备库',
  'product-mgmt': '产品分类管理',
  rate: '维保费率管理',
  service: '服务级别管理',
  parameter: '调价参数管理',
  'lenovo-framework': '联想框架报价管理',
  'lenovo-models': '联想框架机型库',
  gpu: 'GPU 价格管理',
  spare: '备件管理',
  manual: '手动匹配管理',
  'semantic-dict': '语义词典管理',
  personnel: '服务人员数据管理',
  'single-service': '单次服务数据管理',
  outsourced: '驻场人员岗位及薪资管理',
  'dispatch-service': '派单服务数据管理',
  'superimposed-price': '叠加单价数据管理',
  'city-social-insurance': '城市社保基准管理',
  'relocation-vehicle': '机房搬迁车型数据',
  'china-city-tier': '中国城市分级表',
  settings: '系统设置',
  terms: '服务条款管理',
  ...Object.fromEntries(SERVER_PRICING_ORDER.map(k => [`sp-${k}`, `服务器定价模型 · ${sheetMeta(k).title}`])),
  ...Object.fromEntries(STORAGE_PRICING_META.map(x => [`sto-${x.key}`, `存储定价模型 · ${x.title}`])),
  ...Object.fromEntries(OTHER_PRICING_META.map(x => [`oth-${x.key}`, `其它设备定价模型 · ${x.title}`])),
  ...Object.fromEntries(FACILITY_PRICING_META.map(x => [`fac-${x.key}`, `动环定价模型 · ${x.title}`])),
  ...Object.fromEntries(SECURITY_PRICING_META.map(x => [`sec-${x.key}`, `安全定价模型 · ${x.title}`])),
  ...Object.fromEntries(NETWORK_PRICING_META.map(x => [`net-${x.key}`, `网络定价模型 · ${x.title}`])),
  ...Object.fromEntries(SOFTWARE_PRICING_META.map(x => [`sw-${x.key}`, `软件定价模型 · ${x.title}`])),
}

const moduleDescriptions: Record<string, string> = {
  itinfra: '管理数据中心设备库，支持增删改查和批量导入导出',
  office: '管理办公设备库，支持增删改查和批量导入导出',
  'product-mgmt': '配置各类服务产品的定价参数、AI报价逻辑及报价单模板',
  rate: '管理设备维护费率配置',
  service: '配置服务级别和响应时间',
  parameter: '配置报价引擎的核心费率、时效因子及成本基数',
  'lenovo-framework': '管理联想框架报价的机型分类、通配规则与各大类价格表（独立于标准报价口径）',
  'lenovo-models': '统一机型库（型号 → 端型 / 子类）：分类表 + 通配展开 + 设备库导入 + 用户确认，报价时直查',
  gpu: '管理 GPU 设备价格信息',
  spare: '管理备件库存和价格',
  manual: '管理手动匹配覆盖记录',
  'semantic-dict': '管理智能匹配的设备类型/噪声词库，审核自动挖掘的候选词使其生效',
  personnel: '管理可用于项目报价的技术服务人员及其费率标准',
  'single-service': '管理单次服务报价数据，包含操作实施、安装调试、备件更换等服务项及定价标准',
  outsourced: '管理驻场岗位职级（技术/管理序列）及各城市薪资标准，支持Excel导入',
  'dispatch-service': '管理派单服务定价数据，包含不同工时、时间窗口、响应时效和城市等级的价格标准',
  'superimposed-price': '管理叠加单价数据，包含单价说明、收费标准及适用产品配置',
  'city-social-insurance': '管理各城市社保缴纳基数和比例，支持批量导入Excel',
  'relocation-vehicle': '管理机房搬迁车型数据，支持从 Excel（机房搬迁车型数据大全.xlsx）导入',
  'china-city-tier': '管理中国城市分级数据（城市等级、行政级别、物流枢纽等级等），支持 Excel 导入',
  settings: '系统配置和偏好设置',
  terms: '管理所有报价单中使用的法律条款和条件模板',
  ...Object.fromEntries(SERVER_PRICING_ORDER.map(k => [`sp-${k}`, SERVER_PRICING_DESCRIPTIONS[k]])),
  ...Object.fromEntries(STORAGE_PRICING_META.map(x => [`sto-${x.key}`, x.desc])),
  ...Object.fromEntries(OTHER_PRICING_META.map(x => [`oth-${x.key}`, x.desc])),
  ...Object.fromEntries(FACILITY_PRICING_META.map(x => [`fac-${x.key}`, x.desc])),
  ...Object.fromEntries(SECURITY_PRICING_META.map(x => [`sec-${x.key}`, x.desc])),
  ...Object.fromEntries(NETWORK_PRICING_META.map(x => [`net-${x.key}`, x.desc])),
  ...Object.fromEntries(SOFTWARE_PRICING_META.map(x => [`sw-${x.key}`, x.desc])),
}

// Toast notification
const toast = ref({
  show: false,
  message: '',
  type: 'success',
  icon: 'check_circle'
})

// Check login status on mount
onMounted(() => {
  const isLoggedIn = localStorage.getItem('admin_logged_in')
  if (!isLoggedIn) {
    router.push('/admin')
  }
  const username = localStorage.getItem('admin_username_display')
  displayUsername.value = username || 'Admin'
})

// Toggle sidebar
function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
}

// Switch module
function switchModule(module: string) {
  activeModule.value = module
  if (module.startsWith('sp-')) {
    pricingModelNavOpen.value = true
    serverPricingGroupOpen.value = true
  } else if (module.startsWith('sto-')) {
    pricingModelNavOpen.value = true
    storagePricingGroupOpen.value = true
  } else if (module.startsWith('oth-')) {
    pricingModelNavOpen.value = true
    otherPricingGroupOpen.value = true
  } else if (module.startsWith('fac-')) {
    pricingModelNavOpen.value = true
    facilityPricingGroupOpen.value = true
  } else if (module.startsWith('sec-')) {
    pricingModelNavOpen.value = true
    securityPricingGroupOpen.value = true
  } else if (module.startsWith('net-')) {
    pricingModelNavOpen.value = true
    networkPricingGroupOpen.value = true
  } else if (module.startsWith('sw-')) {
    pricingModelNavOpen.value = true
    softwarePricingGroupOpen.value = true
  }
}

// Handle logout
function handleLogout() {
  localStorage.removeItem('admin_logged_in')
  localStorage.removeItem('admin_username_display')
  router.push('/admin')
}

// Show toast notification
function showToast(message: string, type: 'success' | 'error' = 'success') {
  toast.value = {
    show: true,
    message,
    type,
    icon: type === 'success' ? 'check_circle' : 'error'
  }
  setTimeout(() => {
    toast.value.show = false
  }, 3000)
}

// API call handler for child components
async function makeApiCall(config: any) {
  try {
    const response = await axios({
      ...config,
      baseURL: API_URL
    })
    showToast('操作成功', 'success')
    return response.data
  } catch (error: any) {
    const message = error.response?.data?.detail || error.message || '操作失败'
    showToast(message, 'error')
    throw error
  }
}

// Expose API URL and function for child components
defineExpose({
  API_URL,
  showToast
})
</script>

<style scoped>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Noto+Sans+SC:wght@300;400;500;700;900&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap');

.admin-dashboard {
  font-family: "Inter", "Noto Sans SC", sans-serif;
  background-color: #0f172a;
  color: #e2e8f0;
  display: flex;
  height: 100vh;
  overflow: hidden;
}

/* Sidebar */
.sidebar {
  width: 260px;
  background-color: #1e293b;
  border-right: 1px solid #334155;
  display: flex;
  flex-direction: column;
  transition: width 0.3s;
}

.sidebar.collapsed {
  width: 70px;
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1rem;
  border-bottom: 1px solid #334155;
}

.logo {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.logo .material-symbols-outlined {
  font-size: 1.5rem;
  color: #135bec;
}

.logo-text {
  font-size: 1rem;
  font-weight: 700;
  color: #f1f5f9;
}

.collapse-btn {
  background: transparent;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.25rem;
  border-radius: 0.25rem;
  transition: all 0.2s;
}

.collapse-btn:hover {
  background-color: #334155;
  color: #94a3b8;
}

.sidebar-nav {
  flex: 1;
  overflow-y: auto;
  padding: 1rem 0;
}

.nav-section {
  margin-bottom: 1.5rem;
}

.nav-section-title {
  font-size: 0.75rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 0 1rem;
  margin-bottom: 0.5rem;
}

.nav-group-toggle {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  width: calc(100% - 1rem);
  padding: 0.75rem 1rem;
  margin: 0.125rem 0.5rem;
  border: none;
  border-radius: 0.375rem;
  background: transparent;
  color: #94a3b8;
  text-align: left;
  cursor: pointer;
  transition: all 0.2s;
}

.nav-group-toggle:hover {
  background-color: #334155;
  color: #f1f5f9;
}

.nav-group-toggle.active {
  background-color: rgba(19, 91, 236, 0.15);
  color: #135bec;
}

.nav-group-toggle .material-symbols-outlined {
  font-size: 1.25rem;
}

.nav-caret {
  margin-left: auto;
  font-size: 1.1rem !important;
  color: #64748b;
  transition: transform 0.2s;
}

.nav-caret.open {
  transform: rotate(180deg);
}

.nav-group-body {
  display: flex;
  flex-direction: column;
}

.nav-subgroup-title {
  display: flex;
  align-items: center;
  width: calc(100% - 1.5rem);
  margin: 0.5rem 0.75rem 0.25rem 1.25rem;
  padding: 0;
  border: none;
  background: transparent;
  color: #64748b;
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  cursor: pointer;
  text-align: left;
}

.nav-subgroup-title:hover {
  color: #94a3b8;
}

.nav-item.nav-child {
  margin-left: 0.9rem;
  padding-left: 0.9rem;
}

.sidebar.collapsed .nav-item.nav-child {
  margin-left: 0.5rem;
  padding-left: 1rem;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem 1rem;
  color: #94a3b8;
  text-decoration: none;
  transition: all 0.2s;
  margin: 0.125rem 0.5rem;
  border-radius: 0.375rem;
}

.nav-item:hover {
  background-color: #334155;
  color: #f1f5f9;
}

.nav-item.active {
  background-color: rgba(19, 91, 236, 0.15);
  color: #135bec;
}

.nav-item .material-symbols-outlined {
  font-size: 1.25rem;
}

.nav-text {
  font-size: 0.875rem;
  font-weight: 500;
  white-space: nowrap;
}

.sidebar-footer {
  padding: 1rem;
  border-top: 1px solid #334155;
}

.logout-btn {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem;
  background: transparent;
  border: none;
  border-radius: 0.375rem;
  color: #ef4444;
  cursor: pointer;
  transition: all 0.2s;
}

.logout-btn:hover {
  background-color: rgba(239, 68, 68, 0.1);
}

/* Main Content */
.main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1rem 2rem;
  background-color: #1e293b;
  border-bottom: 1px solid #334155;
}

.header-left {
  display: flex;
  flex-direction: column;
}

.page-title {
  font-size: 1.5rem;
  font-weight: 700;
  color: #f1f5f9;
}

.page-subtitle {
  font-size: 0.875rem;
  color: #64748b;
  margin-top: 0.125rem;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 1.5rem;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.user-icon {
  font-size: 1.75rem;
  color: #64748b;
}

.user-name {
  font-size: 0.875rem;
  color: #cbd5e1;
}

.back-to-app {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 1rem;
  background-color: #334155;
  color: #94a3b8;
  text-decoration: none;
  border-radius: 0.375rem;
  font-size: 0.875rem;
  transition: all 0.2s;
}

.back-to-app:hover {
  background-color: #475569;
  color: #f1f5f9;
}

.content-area {
  flex: 1;
  overflow-y: auto;
  padding: 2rem;
}

.module-content {
  height: 100%;
}

.module-content.full-height {
  overflow: hidden;
}

/* Toast Notification */
.toast {
  position: fixed;
  bottom: 2rem;
  right: 2rem;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 1rem 1.5rem;
  background-color: #1e293b;
  border-radius: 0.5rem;
  box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.3);
  z-index: 100;
  animation: slideIn 0.3s ease-out;
}

.toast.success {
  border-left: 4px solid #22c55e;
}

.toast.error {
  border-left: 4px solid #ef4444;
}

.toast .material-symbols-outlined {
  font-size: 1.25rem;
}

.toast.success .material-symbols-outlined {
  color: #22c55e;
}

.toast.error .material-symbols-outlined {
  color: #ef4444;
}

@keyframes slideIn {
  from {
    transform: translateY(100%);
    opacity: 0;
  }
  to {
    transform: translateY(0);
    opacity: 1;
  }
}

/* Scrollbar */
::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

::-webkit-scrollbar-track {
  background: #1e293b;
}

::-webkit-scrollbar-thumb {
  background: #475569;
  border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
  background: #64748b;
}
</style>

<template>
  <div class="homepage-container">
    <aside class="sidebar">
      <button type="button" class="sidebar-header" @click="goToHome" title="返回首页">
        <div class="logo-icon">
          <span class="material-symbols-outlined">smart_toy</span>
        </div>
        <h1 class="logo-text">AI 智能报价系统</h1>
      </button>

      <div class="sidebar-content">
        <div class="menu-section">
          <h3 class="menu-title">快捷操作</h3>
          <button class="menu-item active-item" @click="navigateToDocumentRecognition">
            <span class="material-symbols-outlined">add</span>
            <span class="item-text">发起询价</span>
          </button>
          <button class="menu-item" type="button" @click="triggerBomImport">
            <span class="material-symbols-outlined">upload</span>
            <span class="item-text">导入 BOM 清单</span>
          </button>
          <input
            ref="bomInputRef"
            type="file"
            class="file-input-hidden"
            accept=".xlsx,.xls,.pdf,.docx,.txt"
            multiple
            @change="onBomImport"
          />
          <button class="menu-item" @click="currentView = 'draft-box'" :class="{ 'nav-active': currentView === 'draft-box' }">
            <span class="material-symbols-outlined">description</span>
            <span class="item-text">草稿箱</span>
          </button>
        </div>

        <div class="menu-section">
          <h3 class="menu-title">功能菜单</h3>
          <a href="#" class="menu-item" @click.prevent="goToHome" :class="{ 'nav-active': currentView === 'home' }">
            <span class="material-symbols-outlined">home</span>
            <span class="item-text">首页概览</span>
          </a>
          <a href="#" class="menu-item" @click.prevent="currentView = 'product-database'" :class="{ 'nav-active': currentView === 'product-database' }">
            <span class="material-symbols-outlined">inventory_2</span>
            <span class="item-text">产品数据库</span>
          </a>
          <div class="menu-group">
            <a
              href="#"
              class="menu-item"
              :class="{ 'nav-active': currentView === 'device-database' }"
              @click.prevent="onDeviceDatabaseRootClick"
            >
              <span class="material-symbols-outlined">database</span>
              <span class="item-text">设备数据库</span>
              <span class="material-symbols-outlined menu-caret" :class="{ open: deviceDatabaseNavOpen }">expand_more</span>
            </a>
            <div v-show="deviceDatabaseNavOpen" class="menu-subitems">
              <a
                href="#"
                class="menu-item menu-subitem"
                :class="{ 'nav-active': currentView === 'server-devices' }"
                @click.prevent="openDeviceLibrary('server-devices')"
              >
                <span class="material-symbols-outlined">dns</span>
                <span class="item-text">主机设备库</span>
              </a>
              <a
                href="#"
                class="menu-item menu-subitem"
                :class="{ 'nav-active': currentView === 'storage-devices' }"
                @click.prevent="openDeviceLibrary('storage-devices')"
              >
                <span class="material-symbols-outlined">storage</span>
                <span class="item-text">存储设备库</span>
              </a>
              <a
                href="#"
                class="menu-item menu-subitem"
                :class="{ 'nav-active': currentView === 'other-devices' }"
                @click.prevent="openDeviceLibrary('other-devices')"
              >
                <span class="material-symbols-outlined">devices_other</span>
                <span class="item-text">其它设备库</span>
              </a>
              <a
                href="#"
                class="menu-item menu-subitem"
                :class="{ 'nav-active': currentView === 'facility-devices' }"
                @click.prevent="openDeviceLibrary('facility-devices')"
              >
                <span class="material-symbols-outlined">bolt</span>
                <span class="item-text">动环设备库</span>
              </a>
              <a
                href="#"
                class="menu-item menu-subitem"
                :class="{ 'nav-active': currentView === 'security-devices' }"
                @click.prevent="openDeviceLibrary('security-devices')"
              >
                <span class="material-symbols-outlined">shield</span>
                <span class="item-text">安全设备库</span>
              </a>
              <a
                href="#"
                class="menu-item menu-subitem"
                :class="{ 'nav-active': currentView === 'network-devices' }"
                @click.prevent="openDeviceLibrary('network-devices')"
              >
                <span class="material-symbols-outlined">lan</span>
                <span class="item-text">网络设备库</span>
              </a>
              <a
                href="#"
                class="menu-item menu-subitem"
                :class="{ 'nav-active': currentView === 'software-devices' }"
                @click.prevent="openDeviceLibrary('software-devices')"
              >
                <span class="material-symbols-outlined">terminal</span>
                <span class="item-text">软件产品库</span>
              </a>
            </div>
          </div>
          <a href="#" class="menu-item" @click.prevent="openSpecLibrary(null)" :class="{ 'nav-active': currentView === 'device-specs' }">
            <span class="material-symbols-outlined">developer_board</span>
            <span class="item-text">设备规格库</span>
          </a>
          <a href="#" class="menu-item" @click.prevent="currentView = 'quote-history'" :class="{ 'nav-active': currentView === 'quote-history' }">
            <span class="material-symbols-outlined">history</span>
            <span class="item-text">历史记录</span>
          </a>
        </div>

        <div class="menu-section">
          <h3 class="menu-title">报价工具</h3>
          <a href="#" class="menu-item" @click.prevent="currentView = 'onsite-calculator'" :class="{ 'nav-active': currentView === 'onsite-calculator' }">
            <span class="material-symbols-outlined">calculate</span>
            <span class="item-text">驻场服务测算模型</span>
          </a>
          <a href="#" class="menu-item" @click.prevent="currentView = 'relocation-calculator'" :class="{ 'nav-active': currentView === 'relocation-calculator' }">
            <span class="material-symbols-outlined">local_shipping</span>
            <span class="item-text">搬迁服务测算模型</span>
          </a>
          <a href="#" class="menu-item" @click.prevent="currentView = 'lenovo-quote-model'" :class="{ 'nav-active': currentView === 'lenovo-quote-model' }">
            <span class="material-symbols-outlined">corporate_fare</span>
            <span class="item-text">联想框架报价模型</span>
          </a>
          <a href="#" class="menu-item" @click.prevent="currentView = 'xfusion-quote-model'" :class="{ 'nav-active': currentView === 'xfusion-quote-model' }">
            <span class="material-symbols-outlined">engineering</span>
            <span class="item-text">工程服务报价模型</span>
          </a>
        </div>
      </div>

      <div class="sidebar-footer">
        <button class="logout-btn" @click="handleLogout">
          <span class="material-symbols-outlined">logout</span>
          <span class="logout-text">退出登录</span>
        </button>
      </div>
    </aside>

    <main class="main-content">
      <header class="top-header">
        <div class="mobile-header">
          <span class="material-symbols-outlined">menu</span>
          <span class="mobile-title">AI 智能报价</span>
        </div>

        <div class="search-container">
          <div class="search-wrapper">
            <div class="search-icon">
              <span class="material-symbols-outlined">search</span>
            </div>
            <input
              v-model="headerSearchText"
              class="search-input"
              placeholder="搜索设备型号、SKU 或历史报价..."
              type="text"
              @keydown.enter.prevent="runHeaderSearch"
            />
          </div>
        </div>

        <div class="header-actions">
          <button class="icon-button notification-btn">
            <span class="material-symbols-outlined">notifications</span>
            <span class="notification-badge"></span>
          </button>
          <button class="icon-button help-btn">
            <span class="material-symbols-outlined">help</span>
          </button>
          <div class="header-divider"></div>
          <template v-if="isLoggedInRef">
            <div class="header-user-info" ref="userInfoRef" @click="toggleUserMenu">
              <div class="header-user-avatar" :style="userProfile.avatar ? { backgroundImage: `url(${userProfile.avatar})`, backgroundSize: 'cover' } : {}"></div>
              <div class="header-user-details">
                <span class="header-user-name">{{ userProfile.name }}</span>
                <span class="header-user-role">{{ userProfile.position }}</span>
              </div>
              <span class="material-symbols-outlined dropdown-arrow" :class="{ 'expanded': isUserMenuOpen }">expand_more</span>
            </div>
            <Teleport to="body">
              <div v-if="isUserMenuOpen" class="user-dropdown-menu" :style="userDropdownStyle">
                <div class="dropdown-header">
                  <div class="dropdown-avatar" :style="userProfile.avatar ? { backgroundImage: `url(${userProfile.avatar})`, backgroundSize: 'cover' } : {}"></div>
                  <div class="dropdown-info">
                    <span class="dropdown-name">{{ userProfile.name }}</span>
                    <span class="dropdown-role">{{ userProfile.position }}</span>
                  </div>
                </div>
                <div class="dropdown-divider"></div>
                <a href="#" class="dropdown-item" @click.prevent="navigateToSystemSettings">
                  <span class="material-symbols-outlined">settings</span>
                  <span>系统设置</span>
                </a>
                <a href="#" class="dropdown-item" @click.prevent="navigateToPersonalSettings">
                  <span class="material-symbols-outlined">person</span>
                  <span>个人设置</span>
                </a>
                <div class="dropdown-divider"></div>
                <a href="#" class="dropdown-item logout-item" @click.prevent="handleLogout">
                  <span class="material-symbols-outlined">logout</span>
                  <span>退出登录</span>
                </a>
              </div>
            </Teleport>
          </template>
          <template v-else>
            <div class="header-auth-buttons">
              <button type="button" class="header-auth-btn register" @click="openRegisterModal">注册</button>
              <button type="button" class="header-auth-btn login" @click="openLoginModal">登录</button>
            </div>
          </template>
        </div>
      </header>

      <div class="content-area" :class="{ 'embedded-view': currentView === 'product-database' || currentView === 'device-database' || currentView === 'server-devices' || currentView === 'storage-devices' || currentView === 'other-devices' || currentView === 'facility-devices' || currentView === 'security-devices' || currentView === 'network-devices' || currentView === 'software-devices' || currentView === 'device-specs' || currentView === 'quote-history' || currentView === 'onsite-calculator' || currentView === 'relocation-calculator' || currentView === 'lenovo-quote-model' || currentView === 'xfusion-quote-model', 'draft-view': currentView === 'draft-box', 'chat-active': currentView === 'home' && chatMode }">
        <!-- Product Database View -->
        <ProductDatabase v-if="currentView === 'product-database'" @go-home="currentView = 'home'" />

        <DeviceDatabaseHub v-if="currentView === 'device-database'" @open="openDeviceLibrary" />
        <ServerDeviceLibrary v-if="currentView === 'server-devices'" @open-spec="openSpecLibrary" />
        <StorageDeviceLibrary v-if="currentView === 'storage-devices'" />
        <OtherDeviceLibrary v-if="currentView === 'other-devices'" />
        <FacilityDeviceLibrary v-if="currentView === 'facility-devices'" />
        <SecurityDeviceLibrary v-if="currentView === 'security-devices'" />
        <NetworkDeviceLibrary v-if="currentView === 'network-devices'" />
        <SoftwareDeviceLibrary v-if="currentView === 'software-devices'" />
        <SpecLibrary v-if="currentView === 'device-specs'" :focus-spec-id="focusSpecId" />

        <!-- Quote History View -->
        <QuoteHistory v-if="currentView === 'quote-history'" @go-home="currentView = 'home'" />

        <!-- Draft Box View -->
        <div v-if="currentView === 'draft-box'" class="draft-view-container">
          <DraftBox ref="draftBoxRef" />
        </div>

        <!-- Onsite Service Calculator View -->
        <OnsiteServiceCalculator v-if="currentView === 'onsite-calculator'" @quote-completed="currentView = 'quote-history'" />

        <!-- Relocation Service Calculator View -->
        <RelocationServiceCalculator v-if="currentView === 'relocation-calculator'" />

        <!-- 联想框架报价模型 -->
        <LenovoQuoteModel v-if="currentView === 'lenovo-quote-model'" />

        <!-- 工程服务报价模型 -->
        <XfusionAspQuoteModel v-if="currentView === 'xfusion-quote-model'" />

        <!-- Home Content -->
        <div v-if="currentView === 'home'" class="home-content">
        <!-- 交互模式：AI 对话界面 -->
        <template v-if="chatMode">
          <section class="chat-mode-section">
            <!-- 顶部返回按钮 -->
            <div class="chat-top-bar">
              <button type="button" class="chat-back-btn" @click="exitChatMode">
                <span class="material-symbols-outlined">arrow_back</span>
                <span>返回主页</span>
              </button>
            </div>
            <!-- 可滚动的消息区域 -->
            <div class="chat-scroll-area" ref="chatMessagesRef">
              <div class="chat-center-col">
                <!-- 欢迎区域（无消息时显示） -->
                <div v-if="chatMessages.length === 0" class="chat-welcome">
                  <div class="chat-welcome-icon">
                    <span class="material-symbols-outlined">smart_toy</span>
                  </div>
                  <h3 class="chat-welcome-title">您好，我是您的智能报价助手</h3>
                  <p class="chat-welcome-desc">您可以上传设备清单、输入报价需求，或者直接询问我关于成本核算的细节。我将为您提供精准的报价建议。</p>
                </div>

                <!-- 消息列表 -->
                <template v-for="(msg, idx) in chatMessages" :key="idx">
                  <!-- AI 消息 -->
                  <div v-if="msg.role === 'assistant'" class="cmsg cmsg-ai">
                    <div class="cmsg-avatar">
                      <span class="material-symbols-outlined">auto_awesome</span>
                      <div class="cmsg-avatar-dot"></div>
                    </div>
                    <div class="cmsg-body">
                      <div class="cmsg-bubble cmsg-bubble-ai" :class="{ 'cmsg-bubble-wide': msg.structured }">
                        <p v-if="msg.content || msg.structured" class="cmsg-source-hint">{{ msg.structured ? '基于系统设备库实时匹配计算' : '已结合维保费率、服务级别、设备库等后台数据生成' }}</p>
                        <div v-if="msg.pending" class="cmsg-progress" role="status" aria-live="polite">
                          <span class="material-symbols-outlined cmsg-progress-icon">progress_activity</span>
                          <div class="cmsg-progress-copy">
                            <div class="cmsg-progress-title">
                              <span>{{ msg.statusText || '正在思考' }}</span>
                              <span class="cmsg-progress-dots" aria-hidden="true"><i></i><i></i><i></i></span>
                            </div>
                            <div v-if="msg.toolTrace?.length" class="cmsg-progress-steps">
                              <span v-for="(step, stepIdx) in msg.toolTrace" :key="`${step}-${stepIdx}`" class="cmsg-progress-step">
                                <span class="material-symbols-outlined">check_circle</span>
                                {{ step }}
                              </span>
                            </div>
                          </div>
                        </div>
                        <div v-if="msg.content" class="cmsg-ai-content" v-html="formatAnalysis(msg.content, msg.isHtml)"></div>
                      </div>
                      <div v-if="!msg.pending && (msg.content || msg.structured)" class="cmsg-actions">
                        <button
                          v-if="msg.structured && msg.structured.requires_confirmation && !msg.structured.confirmed"
                          type="button"
                          class="cmsg-action-btn cmsg-action-primary"
                          @click="confirmStructuredQuote(idx)"
                        >
                          <span class="material-symbols-outlined">check_circle</span>
                          确认匹配结果
                        </button>
                        <button
                          v-if="msg.structured"
                          type="button"
                          class="cmsg-action-btn"
                          :class="{ 'cmsg-action-primary': msg.structured.confirmed || !msg.structured.requires_confirmation }"
                          @click="exportQuotation(msg.structured, 'excel')"
                        >
                          <span class="material-symbols-outlined">download</span>
                          导出 Excel
                        </button>
                        <button
                          v-if="msg.structured"
                          type="button"
                          class="cmsg-action-btn"
                          @click="exportQuotation(msg.structured, 'pdf')"
                        >
                          <span class="material-symbols-outlined">picture_as_pdf</span>
                          导出 PDF
                        </button>
                        <button type="button" class="cmsg-action-btn" @click="goToDocumentRecognition">
                          <span class="material-symbols-outlined">receipt_long</span>
                          去发起询价
                        </button>
                        <button type="button" class="cmsg-action-btn" @click="reanalyzeLast(idx)">
                          <span class="material-symbols-outlined">refresh</span>
                          重新分析
                        </button>
                      </div>
                      <p v-if="msg.structured?.unmatched_count" class="cmsg-warn">
                        有 {{ msg.structured.unmatched_count }} 项未匹配，未匹配行不含编造价格。
                      </p>
                      <p v-if="msg.structured?.low_confidence_count" class="cmsg-warn">
                        有 {{ msg.structured.low_confidence_count }} 项匹配率偏低，请核对后再确认导出。
                      </p>
                    </div>
                  </div>

                  <!-- 用户消息 -->
                  <div v-else class="cmsg cmsg-user">
                    <div class="cmsg-body">
                      <div class="cmsg-bubble cmsg-bubble-user">{{ msg.content }}</div>
                      <div v-if="msg.fileNames?.length" class="cmsg-user-files">
                        <div v-for="(fn, i) in msg.fileNames" :key="i" class="cmsg-file-card">
                          <div class="cmsg-file-icon">
                            <span class="material-symbols-outlined">description</span>
                          </div>
                          <div class="cmsg-file-meta">
                            <p class="cmsg-file-name">{{ fn }}</p>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </template>
              </div>
            </div>

            <!-- 底部浮动输入区 -->
            <div class="chat-float-bar">
              <div class="chat-float-inner">
                <!-- 快捷建议 -->
                <div class="chat-suggest-row">
                  <button type="button" class="chat-suggest-pill" @click="setExample('查询戴尔 PowerEdge R740 设备价格')">查产品库</button>
                  <button type="button" class="chat-suggest-pill" @click="setExample('50台戴尔 PowerEdge 服务器做维保报价')">维保报价</button>
                  <button type="button" class="chat-suggest-pill" @click="setExample('北京驻场 2 名高级工程师 12 个月')">驻场测算</button>
                  <button type="button" class="chat-suggest-pill" @click="setExample('确认当前报价并说明如何导出')">确认并导出</button>
                </div>
                <!-- 输入卡片 -->
                <div class="chat-input-card" :class="{ focused: chatInputFocused }">
                  <div class="chat-input-row">
                    <button type="button" class="chat-attach-btn" @click="triggerChatFileInput" title="附件导入">
                      <span class="material-symbols-outlined">attach_file</span>
                    </button>
                    <input ref="chatFileInputRef" type="file" class="file-input-hidden" accept=".pdf,.doc,.docx,.xls,.xlsx,.txt" multiple @change="onFileSelect" />
                    <input
                      v-model="requirementText"
                      class="chat-text-input"
                      placeholder="输入指令或询问报价细节..."
                      @keydown.enter.prevent="handleGenerate"
                      @focus="chatInputFocused = true"
                      @blur="chatInputFocused = false"
                    />
                    <button
                      type="button"
                      class="chat-send-btn"
                      :disabled="isGenerating || (!requirementText.trim() && attachedFiles.length === 0)"
                      @click="handleGenerate"
                    >
                      <span v-if="isGenerating" class="btn-loading"></span>
                      <span v-else class="material-symbols-outlined">send</span>
                    </button>
                  </div>
                  <div class="chat-attached-row" v-if="attachedFiles.length > 0">
                    <span class="chat-attached-label">已附加:</span>
                    <span v-for="(f, i) in attachedFiles" :key="i" class="chat-attached-tag">
                      {{ f.name }}
                      <button type="button" class="chat-attached-remove" @click="removeAttachedFile(i)">×</button>
                    </span>
                  </div>
                </div>
                <p class="chat-disclaimer">AI 可能会产生误差，请务必核对关键数据。</p>
              </div>
            </div>
          </section>
        </template>

        <!-- 首页：Hero + 问询框 -->
        <template v-else>
        <section class="hero-section">
          <div class="hero-content">
            <div class="hero-text">
              <div class="version-badge">
                <span class="badge-dot"></span>
                AI 驱动 V2.0
              </div>
              <h1 class="hero-title">智能报价助手</h1>
              <p class="hero-description">
                利用先进的生成式 AI,即时创建<b>数据中心</b>、<b>办公设备</b>及<b>安防监控</b>的专业报价方案。只需简单描述您的项目需求。
              </p>
            </div>

            <div class="search-box-container">
              <div class="search-box-wrapper">
                <div class="search-box" :class="{ 'has-files': attachedFiles.length > 0 }">
                  <div class="search-box-icon">
                    <span class="material-symbols-outlined">auto_awesome</span>
                  </div>
                  <div class="search-box-body">
                    <input
                      v-model="requirementText"
                      class="search-box-input"
                      placeholder="询问任何事。输入 @ 以提及和 / 以使用快捷方式。"
                      @keydown.enter.prevent="handleGenerate"
                    />
                    <div class="attach-files-row" v-if="attachedFiles.length > 0">
                      <span class="attach-label">已附加文档:</span>
                      <span v-for="(f, i) in attachedFiles" :key="i" class="file-tag">
                        {{ f.name }}
                        <button type="button" class="file-tag-remove" @click="removeAttachedFile(i)" title="移除">×</button>
                      </span>
                    </div>
                  </div>
                  <div class="search-box-actions-bar">
                    <input
                      ref="fileInputRef"
                      type="file"
                      class="file-input-hidden"
                      accept=".pdf,.doc,.docx,.xls,.xlsx,.txt"
                      multiple
                      @change="onFileSelect"
                    />
                    <button type="button" class="toolbar-icon" title="附件导入" @click="triggerFileInput">
                      <span class="material-symbols-outlined">attach_file</span>
                    </button>
                    <button
                      type="button"
                      class="generate-button generate-button-inline"
                      :disabled="isGenerating || (!requirementText.trim() && attachedFiles.length === 0)"
                      @click="handleGenerate"
                    >
                      <span v-if="isGenerating" class="btn-loading"></span>
                      <span v-else>立即生成</span>
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <div class="quick-examples">
              <span class="examples-label">试一试:</span>
              <button type="button" class="example-link" @click="setExample('50台戴尔 PowerEdge 服务器')">"50台戴尔 PowerEdge 服务器"</button>
              <span class="example-separator">•</span>
              <button type="button" class="example-link" @click="setExample('100人规模办公室全套 IT 设备')">"100人规模办公室全套 IT 设备"</button>
              <span class="example-separator">•</span>
              <button type="button" class="example-link" @click="setExample('智能园区安防监控方案')">"智能园区安防监控方案"</button>
            </div>
          </div>
        </section>
        </template>

        <section v-if="!chatMode" class="stats-section">
          <div class="stat-card">
            <div class="stat-header">
              <p class="stat-label">今日生成报价单</p>
              <span class="material-symbols-outlined stat-icon">receipt_long</span>
            </div>
            <div class="stat-content">
              <h4 class="stat-value">{{ todayQuoteCount }}</h4>
              <span class="stat-trend" :class="quoteTrend.direction">
                <span class="material-symbols-outlined">{{ quoteTrend.direction === 'negative' ? 'trending_down' : 'trending_up' }}</span>
                {{ quoteTrend.pct }}
              </span>
            </div>
          </div>

          <div class="stat-card">
            <div class="stat-header">
              <p class="stat-label">报价单总数</p>
              <span class="material-symbols-outlined stat-icon orange">description</span>
            </div>
            <div class="stat-content">
              <h4 class="stat-value">{{ totalQuoteCount }}</h4>
              <span class="stat-subtitle">累计生成</span>
            </div>
          </div>

          <div class="stat-card">
            <div class="stat-header">
              <p class="stat-label">在线用户数</p>
              <span class="material-symbols-outlined stat-icon green">group</span>
            </div>
            <div class="stat-content">
              <h4 class="stat-value">{{ onlineUserCount }}</h4>
              <span class="stat-subtitle green">近 15 分钟活跃</span>
            </div>
          </div>
        </section>

        <section v-if="!chatMode" class="categories-section">
          <div class="section-header">
            <h2 class="section-title">
              <span class="title-marker"></span>
              浏览分类
            </h2>
            <a href="#" class="view-all-link">
              查看全部
              <span class="material-symbols-outlined">arrow_forward</span>
            </a>
          </div>

          <div class="categories-grid">
            <div class="category-card">
              <div class="category-image datacenter"></div>
              <div class="category-content">
                <div class="category-icon-wrapper">
                  <span class="material-symbols-outlined">dns</span>
                </div>
                <h3 class="category-title">数据中心解决方案</h3>
                <p class="category-description">核心服务器、海量存储阵列、精密空调及智能电源管理系统。</p>
                <div class="category-tags">
                  <span class="tag">机架式服务器</span>
                  <span class="tag">交换机</span>
                </div>
              </div>
            </div>

            <div class="category-card">
              <div class="category-image office"></div>
              <div class="category-content">
                <div class="category-icon-wrapper">
                  <span class="material-symbols-outlined">computer</span>
                </div>
                <h3 class="category-title">智慧办公 IT 设备</h3>
                <p class="category-description">企业级笔记本、高性能工作站、4K 显示器及会议室外设。</p>
                <div class="category-tags">
                  <span class="tag">笔记本电脑</span>
                  <span class="tag">显示器</span>
                </div>
              </div>
            </div>

            <div class="category-card">
              <div class="category-image security"></div>
              <div class="category-content">
                <div class="category-icon-wrapper">
                  <span class="material-symbols-outlined">videocam</span>
                </div>
                <h3 class="category-title">智能安防监控</h3>
                <p class="category-description">高清 IP 摄像机、NVR 网络存储、门禁控制系统及安防传感器。</p>
                <div class="category-tags">
                  <span class="tag">IPC 摄像机</span>
                  <span class="tag">NVR 录像机</span>
                </div>
              </div>
            </div>
          </div>
        </section>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import axios from 'axios'
import { marked } from 'marked'
import * as XLSX from 'xlsx'
import { saveAs } from 'file-saver'
import { jsPDF } from 'jspdf'
import autoTable from 'jspdf-autotable'
import { ElMessage } from 'element-plus'
import { isLoggedInRef, openLoginModal, openRegisterModal, clearAuth, userProfileRef, loadUserProfile, refreshUserProfile } from '../stores/authStore'
import { openSystemSettings, openPersonalSettings, currentSettingsDialog } from '../stores/settingsDialogStore'
import ProductDatabase from './ProductDatabase.vue'
import SpecLibrary from './SpecLibrary.vue'
import DeviceDatabaseHub from './DeviceDatabaseHub.vue'
import ServerDeviceLibrary from './ServerDeviceLibrary.vue'
import StorageDeviceLibrary from './StorageDeviceLibrary.vue'
import OtherDeviceLibrary from './OtherDeviceLibrary.vue'
import FacilityDeviceLibrary from './FacilityDeviceLibrary.vue'
import SecurityDeviceLibrary from './SecurityDeviceLibrary.vue'
import NetworkDeviceLibrary from './NetworkDeviceLibrary.vue'
import SoftwareDeviceLibrary from './SoftwareDeviceLibrary.vue'
import QuoteHistory from './QuoteHistory.vue'
import DraftBox from '../components/DraftBox.vue'
import OnsiteServiceCalculator from '../components/pricing/OnsiteServiceCalculator.vue'
import RelocationServiceCalculator from '../components/pricing/RelocationServiceCalculator.vue'
import LenovoQuoteModel from '../components/pricing/LenovoQuoteModel.vue'
import XfusionAspQuoteModel from '../components/pricing/XfusionAspQuoteModel.vue'

const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5002'
const API_BASE = API_URL.replace(/\/$/, '')

// 今日报价单统计
const todayQuoteCount = ref(0)
const yesterdayQuoteCount = ref(0)
const totalQuoteCount = ref(0)
const onlineUserCount = ref(0)

const quoteTrend = computed(() => {
  if (yesterdayQuoteCount.value === 0) {
    return todayQuoteCount.value > 0 ? { pct: '+100%', direction: 'positive' } : { pct: '0%', direction: 'positive' }
  }
  const change = ((todayQuoteCount.value - yesterdayQuoteCount.value) / yesterdayQuoteCount.value) * 100
  const rounded = Math.round(change)
  if (rounded > 0) return { pct: `+${rounded}%`, direction: 'positive' }
  if (rounded < 0) return { pct: `${rounded}%`, direction: 'negative' }
  return { pct: '0%', direction: 'positive' }
})

async function loadTodayQuoteCount() {
  try {
    const res = await axios.get(`${API_BASE}/quote-history/today-count`)
    todayQuoteCount.value = res.data?.today_count ?? 0
    yesterdayQuoteCount.value = res.data?.yesterday_count ?? 0
    totalQuoteCount.value = res.data?.total_count ?? 0
    onlineUserCount.value = res.data?.online_count ?? 0
  } catch (err) {
    console.error('加载今日报价单数量失败', err)
  }
}

// 首页智能报价输入
const requirementText = ref('')
const attachedFiles = ref<File[]>([])
const fileInputRef = ref<HTMLInputElement | null>(null)
const chatFileInputRef = ref<HTMLInputElement | null>(null)
const bomInputRef = ref<HTMLInputElement | null>(null)
const isGenerating = ref(false)
const chatInputFocused = ref(false)
const showResultModal = ref(false)
const aiResultAnalysis = ref('')
const agentSessionId = ref<string>(localStorage.getItem('ai_agent_session_id') || '')
const headerSearchText = ref('')

async function runHeaderSearch() {
  const q = headerSearchText.value.trim()
  if (!q) return
  requirementText.value = `查询产品库：${q}`
  headerSearchText.value = ''
  chatMode.value = true
  currentView.value = 'home'
  await handleGenerate()
}

// 交互模式与对话记录
const chatMode = ref(false)
interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  fileNames?: string[]
  structured?: any  // 结构化报价数据
  isHtml?: boolean  // 是否为 HTML 富文本
  toolTrace?: string[]
  pending?: boolean
  statusText?: string
}
const chatMessages = ref<ChatMessage[]>([])
const chatMessagesRef = ref<HTMLElement | null>(null)

const toolProgressLabels: Record<string, string> = {
  search_products: '查询产品数据库',
  list_service_levels: '读取服务级别',
  describe_quote_type: '确认报价类型',
  parse_bom_from_files: '解析附件清单',
  match_devices: '匹配设备型号',
  create_maintenance_quote: '计算维保报价',
  confirm_pending_quote: '确认报价结果',
  lenovo_quote: '计算联想框架报价',
  list_job_positions: '读取岗位薪资',
  query_city_social: '查询城市社保标准',
  onsite_quote_estimate: '计算驻场服务报价',
  list_relocation_vehicles: '读取搬迁车型',
  relocation_quote_estimate: '计算搬迁服务报价',
}

function toolProgressLabel(name: string) {
  return toolProgressLabels[name] || '处理系统数据'
}

// 模型选择（仅用于接口，无 UI）
const availableModels = ref<string[]>(['gpt-4.1-mini'])
const selectedModel = ref('gpt-4.1-mini')

function persistSessionId(id: string) {
  if (!id) return
  agentSessionId.value = id
  localStorage.setItem('ai_agent_session_id', id)
}

function triggerFileInput() {
  fileInputRef.value?.click()
}

function triggerChatFileInput() {
  chatFileInputRef.value?.click()
}

function triggerBomImport() {
  bomInputRef.value?.click()
}

async function onBomImport(e: Event) {
  const input = e.target as HTMLInputElement
  const files = input.files
  if (!files?.length) return
  attachedFiles.value = Array.from(files).slice(0, 5)
  requirementText.value = requirementText.value.trim() || '请解析附件 BOM 并生成维保报价'
  chatMode.value = true
  currentView.value = 'home'
  input.value = ''
  await handleGenerate()
}

async function loadModels() {
  try {
    const res = await axios.get(`${API_BASE}/ai-quote/models`, { timeout: 5000 })
    if (Array.isArray(res.data?.models) && res.data.models.length > 0) {
      availableModels.value = res.data.models
      if (!res.data.models.includes(selectedModel.value)) {
        selectedModel.value = res.data.models[0]
      }
    }
  } catch (_) {
    // 使用默认列表
  }
}

function exitChatMode() {
  chatMode.value = false
  chatMessages.value = []
}

/** 返回首页：任意情况下回到首页（含退出交互对话模式） */
function goToHome() {
  currentView.value = 'home'
  chatMode.value = false
  chatMessages.value = []
}

function onFileSelect(e: Event) {
  const input = e.target as HTMLInputElement
  const files = input.files
  if (files?.length) {
    const list = Array.from(files)
    if (attachedFiles.value.length + list.length > 5) {
      ElMessage.warning('最多附加 5 个文档')
      list.splice(5 - attachedFiles.value.length)
    }
    attachedFiles.value.push(...list)
  }
  input.value = ''
}

function removeAttachedFile(index: number) {
  attachedFiles.value.splice(index, 1)
}

function setExample(text: string) {
  requirementText.value = text
}

function formatAnalysis(text: string, isHtml?: boolean): string {
  if (!text) return ''
  // 如果已经是 HTML 格式（包含标签），直接返回
  if (isHtml || text.includes('<table') || text.includes('<div')) {
    return text
  }
  // 使用 marked 渲染 Markdown
  return marked.parse(text, { async: false, breaks: true }) as string
}

function goToDocumentRecognition() {
  showResultModal.value = false
  router.push('/document-recognition')
}

function assertExportAllowed(structured: any): boolean {
  if (!structured?.devices?.length) {
    ElMessage.warning('无可导出的报价数据')
    return false
  }
  if (structured.requires_confirmation && !structured.confirmed) {
    ElMessage.warning('请先确认匹配结果，再导出报价单')
    return false
  }
  return true
}

function buildExportRows(structured: any) {
  const rows = structured.devices.map((d: any, idx: number) => ({
    '序号': idx + 1,
    '厂商': d.manufacturer || '',
    '匹配型号': d.matched_model || d.input_model || '',
    '匹配率': `${(d.match_rate || 0).toFixed(0)}%`,
    '设备价格(元)': d.device_price ?? '',
    '维保费率': d.rate != null ? `${(d.rate * 100).toFixed(2)}%` : '',
    '维保单价(元)': d.price || 0,
    '数量': d.quantity || 1,
    '小计(元)': d.subtotal || 0,
    '一级分类': d.primary_category || '',
    '二级分类': d.secondary_category || '',
    '三级分类': d.tertiary_category || '',
  }))

  rows.push({
    '序号': '',
    '厂商': '',
    '匹配型号': '',
    '匹配率': '',
    '设备价格(元)': '',
    '维保费率': '',
    '维保单价(元)': '',
    '数量': '合计',
    '小计(元)': structured.total_base || 0,
    '一级分类': '',
    '二级分类': '',
    '三级分类': '',
  })

  if (structured.matched_service_level) {
    rows.push({
      '序号': '',
      '厂商': '',
      '匹配型号': '',
      '匹配率': '',
      '设备价格(元)': '',
      '维保费率': '',
      '维保单价(元)': '',
      '数量': `服务级别 ${structured.matched_service_level.level_code} (×${structured.matched_service_level.coefficient})`,
      '小计(元)': structured.total_adjusted || 0,
      '一级分类': '',
      '二级分类': '',
      '三级分类': '',
    })
  }
  return rows
}

function exportQuotation(structured: any, format: 'excel' | 'pdf' = 'excel') {
  if (!assertExportAllowed(structured)) return
  const rows = buildExportRows(structured)
  const now = new Date().toISOString().slice(0, 10)
  const typeLabel = structured.quote_type || 'quote'
  if (format === 'excel') {
    const ws = XLSX.utils.json_to_sheet(rows)
    const wb = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(wb, ws, '报价明细')
    const wbout = XLSX.write(wb, { bookType: 'xlsx', type: 'array' })
    saveAs(new Blob([wbout]), `报价单_${typeLabel}_${now}.xlsx`)
    ElMessage.success('Excel 报价单已导出')
    return
  }

  const doc = new jsPDF({ orientation: 'landscape' })
  doc.setFontSize(14)
  doc.text(`AI Quote - ${typeLabel}`, 14, 16)
  doc.setFontSize(10)
  doc.text(`Total: ${structured.total_adjusted ?? structured.total_base ?? 0}`, 14, 24)
  autoTable(doc, {
    startY: 30,
    head: [['#', 'Mfr', 'Model', 'Match%', 'Unit', 'Qty', 'Subtotal']],
    body: structured.devices.map((d: any, idx: number) => [
      idx + 1,
      d.manufacturer || '',
      d.matched_model || d.input_model || '',
      `${(d.match_rate || 0).toFixed(0)}%`,
      d.price || 0,
      d.quantity || 1,
      d.subtotal || 0,
    ]),
  })
  doc.save(`报价单_${typeLabel}_${now}.pdf`)
  ElMessage.success('PDF 报价单已导出')
}

async function confirmStructuredQuote(msgIdx: number) {
  const msg = chatMessages.value[msgIdx]
  if (!msg?.structured) return
  if (!agentSessionId.value) {
    msg.structured.confirmed = true
    ElMessage.success('已确认（本地）')
    return
  }
  try {
    const res = await axios.post(`${API_BASE}/ai-quote/confirm`, {
      session_id: agentSessionId.value,
    })
    if (res.data?.structured) {
      msg.structured = res.data.structured
    } else {
      msg.structured.confirmed = true
    }
    ElMessage.success(res.data?.message || '报价已确认，可以导出')
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '确认失败')
  }
}

async function reanalyzeLast(msgIdx: number) {
  // 找到该 assistant 前一条用户消息
  let userMsg = ''
  for (let i = msgIdx - 1; i >= 0; i--) {
    if (chatMessages.value[i].role === 'user') {
      userMsg = chatMessages.value[i].content || ''
      break
    }
  }
  if (!userMsg.trim()) {
    ElMessage.warning('没有可重新分析的用户需求')
    return
  }
  requirementText.value = userMsg
  await handleGenerate()
}

async function handleGenerate() {
  if (!requirementText.value.trim() && attachedFiles.value.length === 0) {
    ElMessage.warning('请描述需求或上传需求文档')
    return
  }
  const userContent = requirementText.value.trim()
  const fileNames = attachedFiles.value.map((f) => f.name)
  isGenerating.value = true
  aiResultAnalysis.value = ''

  chatMessages.value.push(
    { role: 'user', content: userContent, fileNames: fileNames.length ? fileNames : undefined },
    {
      role: 'assistant',
      content: '',
      isHtml: false,
      toolTrace: [],
      pending: true,
      statusText: fileNames.length ? '正在读取附件并理解需求' : '正在理解您的需求',
    }
  )
  chatMode.value = true
  const assistantIdx = chatMessages.value.length - 1
  const inputText = requirementText.value
  requirementText.value = ''
  const filesToSend = [...attachedFiles.value]
  attachedFiles.value = []

  try {
    const form = new FormData()
    form.append('requirement', inputText.trim())
    form.append('model', selectedModel.value)
    if (agentSessionId.value) {
      form.append('session_id', agentSessionId.value)
    }
    if (chatMessages.value.length > 2) {
      const history = chatMessages.value.slice(0, -2).map(m => {
        if (m.role === 'assistant' && m.structured) {
          const s = m.structured
          const devSummary = (s.devices || []).map((d: any) =>
            `${d.manufacturer} ${d.matched_model} ×${d.quantity} 单价¥${d.price}`
          ).join('; ')
          return { role: m.role, content: `[报价结果] ${devSummary} | 总价¥${s.total_base}` }
        }
        return { role: m.role, content: (m.content || '').slice(0, 500) }
      })
      form.append('history', JSON.stringify(history))
    }
    for (const f of filesToSend) {
      form.append('files', f)
    }

    const resp = await fetch(`${API_BASE}/ai-quote/analyze-stream`, {
      method: 'POST',
      body: form,
    })

    if (!resp.ok) {
      const errBody = await resp.text().catch(() => '')
      let detail = `HTTP ${resp.status}`
      try { detail = JSON.parse(errBody).detail || detail } catch {}
      throw new Error(detail)
    }

    chatMessages.value[assistantIdx].statusText = '正在分析需求'

    const reader = resp.body?.getReader()
    if (!reader) throw new Error('浏览器不支持流式读取')

    const decoder = new TextDecoder()
    let buffer = ''
    let fullText = ''
    let streamDone = false
    let streamError = ''
    let structured: any = null

    while (!streamDone) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (!line.startsWith('data:')) continue
        const dataStr = line.slice(5).trim()
        if (!dataStr) continue
        try {
          const parsed = JSON.parse(dataStr)
          if (parsed.session_id) {
            persistSessionId(parsed.session_id)
          }
          if (parsed.error) {
            streamError = parsed.error
            streamDone = true
            break
          }
          if (parsed.done) {
            streamDone = true
            break
          }
          if (parsed.structured) {
            structured = parsed.structured
            const msg = chatMessages.value[assistantIdx]
            msg.structured = structured
            msg.statusText = '正在整理报价结果'
          }
          if (parsed.tool_call?.name) {
            const msg = chatMessages.value[assistantIdx]
            msg.toolTrace = msg.toolTrace || []
            const stepLabel = toolProgressLabel(parsed.tool_call.name)
            msg.statusText = `正在${stepLabel}`
          }
          if (parsed.tool_result?.name) {
            const msg = chatMessages.value[assistantIdx]
            const stepLabel = toolProgressLabel(parsed.tool_result.name)
            msg.toolTrace = msg.toolTrace || []
            if (!msg.toolTrace.includes(stepLabel)) {
              msg.toolTrace.push(stepLabel)
            }
            msg.statusText = '正在继续分析'
          }
          if (parsed.content) {
            fullText += parsed.content
            const msg = chatMessages.value[assistantIdx]
            msg.content = fullText
            msg.isHtml = fullText.includes('<table') || fullText.includes('<div')
            msg.statusText = '正在生成答复'
          }
        } catch {
          // ignore
        }
      }

      await nextTick()
      chatMessagesRef.value?.scrollTo({ top: chatMessagesRef.value.scrollHeight })
    }

    if (streamError) {
      ElMessage.error(streamError)
    }

    aiResultAnalysis.value = fullText
    const finalMsg = chatMessages.value[assistantIdx]
    if (!fullText && structured) {
      const s = structured
      fullText = `已生成${s.quote_type || ''}报价：共 ${(s.devices || []).length} 行，合计 ¥${s.total_adjusted ?? s.total_base ?? 0}。`
      if (s.requires_confirmation && !s.confirmed) {
        fullText += '请确认匹配结果后再导出。'
      }
    }
    finalMsg.content = fullText || '未返回分析内容'
    finalMsg.isHtml = fullText.includes('<table') || fullText.includes('<div')
    finalMsg.pending = false
    finalMsg.statusText = undefined
    if (structured) finalMsg.structured = structured
  } catch (err: any) {
    console.error('[AI Stream] Error:', err)
    const msg = err?.message ?? '分析失败，请重试'
    ElMessage.error(msg)
    if (!chatMessages.value[assistantIdx]?.content && !chatMessages.value[assistantIdx]?.structured) {
      chatMessages.value.splice(assistantIdx - 1, 2)
    }
  } finally {
    const finalMsg = chatMessages.value[assistantIdx]
    if (finalMsg) {
      finalMsg.pending = false
      finalMsg.statusText = undefined
    }
    isGenerating.value = false
    await nextTick()
    chatMessagesRef.value?.scrollTo({ top: chatMessagesRef.value.scrollHeight, behavior: 'smooth' })
  }
}

const router = useRouter()
const route = useRoute()
const currentView = ref<'home' | 'product-database' | 'device-database' | 'server-devices' | 'storage-devices' | 'other-devices' | 'facility-devices' | 'security-devices' | 'network-devices' | 'software-devices' | 'device-specs' | 'quote-history' | 'draft-box' | 'onsite-calculator' | 'relocation-calculator' | 'lenovo-quote-model' | 'xfusion-quote-model'>('home')
const focusSpecId = ref<number | null>(null)

function openSpecLibrary(specId: number | null) {
  focusSpecId.value = specId
  currentView.value = 'device-specs'
}

const deviceDatabaseNavOpen = ref(true)

function openDeviceLibrary(view: 'server-devices' | 'storage-devices' | 'other-devices' | 'facility-devices' | 'security-devices' | 'network-devices' | 'software-devices') {
  deviceDatabaseNavOpen.value = true
  currentView.value = view
}

function onDeviceDatabaseRootClick() {
  if (currentView.value !== 'device-database') {
    deviceDatabaseNavOpen.value = true
    currentView.value = 'device-database'
    return
  }
  deviceDatabaseNavOpen.value = !deviceDatabaseNavOpen.value
}

const VIEW_DOCUMENT_TITLES: Record<string, string> = {
  'device-database': '设备数据库',
  'server-devices': '主机设备库',
  'storage-devices': '存储设备库',
  'other-devices': '其它设备库',
  'facility-devices': '动环设备库',
  'security-devices': '安全设备库',
  'network-devices': '网络设备库',
  'software-devices': '软件产品库',
}

watch(currentView, (view) => {
  const pageTitle = VIEW_DOCUMENT_TITLES[view]
  document.title = pageTitle ? `${pageTitle} · AI智能报价系统` : 'AI智能报价系统'
}, { immediate: true })

// 从路由 query 打开设置弹窗
function applyRouteView() {
  const view = route.query.view as string | undefined
  if (view === 'personal-settings') {
    openPersonalSettings()
  } else if (view === 'system-settings') {
    openSystemSettings()
  } else if (view === 'device-database') {
    deviceDatabaseNavOpen.value = true
    currentView.value = 'device-database'
  } else if (view === 'server-devices' || view === 'host-devices' || view === '主机设备库' || view === '设备数据库') {
    // 旧「设备数据库」入口与深链都落到主机设备库
    openDeviceLibrary('server-devices')
  } else if (view === 'storage-devices' || view === '存储设备库') {
    openDeviceLibrary('storage-devices')
  } else if (view === 'other-devices' || view === '其它设备库' || view === '其他设备库') {
    openDeviceLibrary('other-devices')
  } else if (view === 'facility-devices' || view === '动环设备库') {
    openDeviceLibrary('facility-devices')
  } else if (view === 'security-devices' || view === '安全设备库') {
    openDeviceLibrary('security-devices')
  } else if (view === 'network-devices' || view === '网络设备库') {
    openDeviceLibrary('network-devices')
  } else if (view === 'software-devices' || view === '软件产品库' || view === '软件设备库') {
    openDeviceLibrary('software-devices')
  }
}

// 用户资料（使用全局缓存，避免组件重建时闪烁）
const userProfile = userProfileRef

// 监听设置弹窗关闭，刷新用户资料
watch(currentSettingsDialog, (newVal, oldVal) => {
  if (oldVal === 'personal-settings' && newVal === null) {
    refreshUserProfile()
  }
})

// 用户下拉菜单
const isUserMenuOpen = ref(false)
const userInfoRef = ref<HTMLElement | null>(null)
const userDropdownPosition = ref<{ top: number; right: number }>({ top: 0, right: 0 })

// 计算用户下拉菜单位置
const updateUserDropdownPosition = () => {
  if (userInfoRef.value) {
    const rect = userInfoRef.value.getBoundingClientRect()
    userDropdownPosition.value = {
      top: rect.bottom + window.scrollY + 8,
      right: window.innerWidth - rect.right
    }
  }
}

// 用户下拉菜单样式
const userDropdownStyle = computed(() => ({
  position: 'fixed',
  top: `${userDropdownPosition.value.top}px`,
  right: `${userDropdownPosition.value.right}px`
}))

const navigateToDocumentRecognition = () => {
  router.push('/document-recognition')
}

const navigateToSystemSettings = () => {
  if (!isLoggedInRef.value) {
    ElMessage.warning('此功能需要登录')
    openLoginModal()
    isUserMenuOpen.value = false
    return
  }
  openSystemSettings()
  isUserMenuOpen.value = false
}

const navigateToPersonalSettings = () => {
  if (!isLoggedInRef.value) {
    ElMessage.warning('此功能需要登录')
    openLoginModal()
    isUserMenuOpen.value = false
    return
  }
  openPersonalSettings()
  isUserMenuOpen.value = false
}

const handleLogout = () => {
  clearAuth()
  isUserMenuOpen.value = false
}

const toggleUserMenu = () => {
  isUserMenuOpen.value = !isUserMenuOpen.value
  if (isUserMenuOpen.value) {
    // 使用 nextTick 确保 DOM 更新后再计算位置
    nextTick(() => {
      updateUserDropdownPosition()
    })
  }
}

// 点击外部关闭下拉菜单
const handleClickOutside = (event: MouseEvent) => {
  const target = event.target as Node
  const isClickInsideUserInfo = userInfoRef.value && userInfoRef.value.contains(target)
  const isClickInsideDropdown = (target as HTMLElement).closest('.user-dropdown-menu')
  if (!isClickInsideUserInfo && !isClickInsideDropdown) {
    isUserMenuOpen.value = false
  }
}

watch(() => route.query.view, applyRouteView)
watch(isLoggedInRef, (loggedIn) => {
  if (loggedIn) loadUserProfile()
})

onMounted(() => {
  document.addEventListener('click', handleClickOutside)
  loadModels()
  loadTodayQuoteCount()
  if (isLoggedInRef.value) loadUserProfile()
  applyRouteView()
})

onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside)
})
</script>

<style scoped>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@300;400;500;700&family=Space+Grotesk:wght@300;400;500;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap');

.homepage-container {
  font-family: "Space Grotesk", "Noto Sans SC", sans-serif;
  background-color: #0B1120;
  color: white;
  overflow: hidden;
  height: 100vh;
  display: flex;
}

/* Sidebar Styles */
.sidebar {
  width: 16rem;
  height: 100%;
  display: flex;
  flex-direction: column;
  border-right: 1px solid #232f48;
  background-color: #0B1120;
  flex-shrink: 0;
  z-index: 20;
}

.sidebar-header {
  width: 100%;
  padding: 1.5rem;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  border: none;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: opacity 0.2s;
}

.sidebar-header:hover {
  opacity: 0.9;
}

.logo-icon {
  width: 2rem;
  height: 2rem;
  color: #135bec;
}

.logo-icon .material-symbols-outlined {
  font-size: 1.875rem;
}

.logo-text {
  font-size: 1.125rem;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: white;
}

.sidebar-content {
  flex: 1;
  overflow-y: auto;
  padding: 0.5rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.menu-section {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.menu-title {
  font-size: 0.75rem;
  font-weight: 600;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 0 0.5rem;
}

.menu-item {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.625rem 0.75rem;
  border-radius: 0.5rem;
  color: #cbd5e1;
  transition: all 0.2s;
  cursor: pointer;
  background: transparent;
  border: none;
  text-decoration: none;
  width: 100%;
}

.menu-item:hover {
  background-color: #151e32;
  color: white;
}

.menu-item.active-item {
  background-color: #135bec;
  color: white;
  box-shadow: 0 10px 15px -3px rgba(19, 91, 236, 0.2);
}

.menu-item.nav-active {
  background-color: #151e32;
  color: #135bec;
  font-weight: 500;
  border-left: 4px solid #135bec;
}

.menu-item .material-symbols-outlined {
  font-size: 1.25rem;
}

.menu-group {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.menu-item .menu-caret {
  margin-left: auto;
  font-size: 1.1rem;
  color: #64748b;
  transition: transform 0.2s;
}

.menu-item .menu-caret.open {
  transform: rotate(180deg);
}

.menu-subitems {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding-left: 0.75rem;
}

.menu-subitem {
  padding-left: 0.85rem;
}

.item-text {
  font-size: 0.875rem;
  font-weight: 500;
}

.sidebar-footer {
  padding: 1rem;
  border-top: 1px solid #232f48;
}

.logout-btn {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.625rem 0.75rem;
  width: 100%;
  border-radius: 0.5rem;
  color: #ef4444;
  background: transparent;
  border: none;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 0.875rem;
  font-weight: 500;
}

.logout-btn:hover {
  background-color: rgba(239, 68, 68, 0.1);
  color: #f87171;
}

.logout-btn .material-symbols-outlined {
  font-size: 1.25rem;
}

/* Main Content Styles */
.main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
  background-color: #0B1120;
  position: relative;
}

.top-header {
  height: 4rem;
  border-bottom: 1px solid #232f48;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 1.5rem;
  flex-shrink: 0;
  background-color: rgba(11, 17, 32, 0.9);
  backdrop-filter: blur(12px);
  z-index: 10;
}

.mobile-header {
  display: none;
  align-items: center;
  gap: 0.75rem;
  color: white;
}

.mobile-title {
  font-weight: 700;
  font-size: 1.125rem;
}

/* Navigation Buttons */
.nav-buttons {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.nav-btn {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.875rem;
  border-radius: 0.5rem;
  color: #94a3b8;
  text-decoration: none;
  font-size: 0.875rem;
  font-weight: 500;
  transition: all 0.2s;
  white-space: nowrap;
}

.nav-btn:hover {
  color: #ffffff;
  background-color: rgba(255, 255, 255, 0.05);
}

.nav-btn.active {
  color: #135bec;
  background-color: rgba(19, 91, 236, 0.1);
}

.nav-btn .material-symbols-outlined {
  font-size: 1.125rem;
}

.search-container {
  display: flex;
  flex: 1;
  max-width: 36rem;
}

.search-wrapper {
  position: relative;
  width: 100%;
}

.search-icon {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  padding-left: 0.75rem;
  display: flex;
  align-items: center;
  pointer-events: none;
}

.search-icon .material-symbols-outlined {
  color: #94a3b8;
}

.search-input {
  display: block;
  width: 100%;
  padding: 0.5rem 0.75rem 0.5rem 2.5rem;
  border: 1px solid #232f48;
  border-radius: 0.5rem;
  background-color: #151e32;
  color: white;
  font-size: 0.875rem;
  transition: all 0.2s;
}

.search-input::placeholder {
  color: #94a3b8;
}

.search-input:focus {
  outline: none;
  border-color: #135bec;
  ring: 1px solid rgba(19, 91, 236, 0.5);
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.header-divider {
  width: 1px;
  height: 1.5rem;
  background-color: #232f48;
}

.header-auth-buttons {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.header-auth-btn {
  padding: 0.5rem 1rem;
  border-radius: 0.5rem;
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  border: none;
}
.header-auth-btn.register {
  color: #94a3b8;
  background: transparent;
}
.header-auth-btn.register:hover {
  color: #e2e8f0;
  background: rgba(255, 255, 255, 0.05);
}
.header-auth-btn.login {
  color: white;
  background: #135bec;
}
.header-auth-btn.login:hover {
  background: #1d64f2;
}

.header-user-info {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.375rem 0.5rem;
  border-radius: 0.5rem;
  cursor: pointer;
  transition: background-color 0.2s;
}

.header-user-info:hover {
  background-color: rgba(255, 255, 255, 0.05);
}

.header-user-avatar {
  width: 2rem;
  height: 2rem;
  border-radius: 9999px;
  background-color: #1e293b;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%2364748b'%3E%3Cpath d='M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z'/%3E%3C/svg%3E");
  background-size: 60%;
  background-position: center;
  background-repeat: no-repeat;
  background-position: center;
}

.header-user-details {
  display: flex;
  flex-direction: column;
}

.header-user-name {
  font-size: 0.875rem;
  font-weight: 500;
  color: white;
}

.header-user-role {
  font-size: 0.75rem;
  color: #94a3b8;
}

.dropdown-arrow {
  font-size: 1.25rem;
  color: #94a3b8;
  transition: transform 0.2s;
}

.dropdown-arrow.expanded {
  transform: rotate(180deg);
}

/* 用户下拉菜单 - 使用 Teleport 渲染到 body，position 由内联样式控制 */
.user-dropdown-menu {
  min-width: 16rem;
  background-color: #151e32;
  border: 1px solid #232f48;
  border-radius: 0.75rem;
  box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.5);
  z-index: 99999;
  overflow: hidden;
  animation: dropdownFadeIn 0.2s ease-out;
}

@keyframes dropdownFadeIn {
  from {
    opacity: 0;
    transform: translateY(-0.5rem);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.dropdown-header {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 1rem;
  border-bottom: 1px solid #232f48;
}

.dropdown-avatar {
  width: 2.5rem;
  height: 2.5rem;
  border-radius: 9999px;
  background-color: #1e293b;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%2364748b'%3E%3Cpath d='M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z'/%3E%3C/svg%3E");
  background-size: 60%;
  background-position: center;
  background-repeat: no-repeat;
  background-position: center;
}

.dropdown-info {
  display: flex;
  flex-direction: column;
}

.dropdown-name {
  font-size: 0.875rem;
  font-weight: 500;
  color: white;
}

.dropdown-role {
  font-size: 0.75rem;
  color: #94a3b8;
}

.dropdown-divider {
  height: 1px;
  background-color: #232f48;
  margin: 0;
}

.dropdown-item {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem 1rem;
  color: #cbd5e1;
  text-decoration: none;
  font-size: 0.875rem;
  transition: all 0.2s;
  cursor: pointer;
}

.dropdown-item:hover {
  background-color: rgba(19, 91, 236, 0.1);
  color: #135bec;
}

.dropdown-item .material-symbols-outlined {
  font-size: 1.125rem;
}

.dropdown-item.logout-item {
  color: #ef4444;
}

.dropdown-item.logout-item:hover {
  background-color: rgba(239, 68, 68, 0.1);
  color: #f87171;
}

.icon-button {
  position: relative;
  padding: 0.5rem;
  color: #cbd5e1;
  background: transparent;
  border: none;
  cursor: pointer;
  transition: color 0.2s;
}

.icon-button:hover {
  color: white;
}

.notification-badge {
  position: absolute;
  top: 0.375rem;
  right: 0.375rem;
  width: 0.5rem;
  height: 0.5rem;
  background-color: #ef4444;
  border-radius: 9999px;
  animation: pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite;
}

@keyframes pulse {
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}

/* Content Area */
.content-area {
  flex: 1;
  overflow-y: auto;
  padding: 2.5rem;
  display: flex;
  flex-direction: column;
  gap: 2rem;
}

/* Chat active: no padding, fill height */
.content-area.chat-active {
  padding: 0;
  overflow: hidden;
}

.content-area.chat-active .home-content {
  height: 100%;
  display: flex;
  flex-direction: column;
}

/* Hero Section */
.hero-section {
  position: relative;
  border-radius: 1rem;
  overflow: hidden;
  min-height: 420px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 2rem;
  text-align: center;
  background-image: linear-gradient(rgba(11, 17, 32, 0.85), rgba(11, 17, 32, 0.7)),
                    url("/images/homepage/hero-bg.jpg");
  background-size: cover;
  background-position: center;
}

.hero-content {
  position: relative;
  z-index: 10;
  max-width: 64rem;
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
  align-items: center;
}

.hero-text {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.version-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0.25rem 0.75rem;
  border-radius: 9999px;
  background-color: rgba(59, 130, 246, 0.1);
  border: 1px solid rgba(59, 130, 246, 0.2);
  backdrop-filter: blur(4px);
  margin-bottom: 0.5rem;
  width: fit-content;
  margin-left: auto;
  margin-right: auto;
  color: #60a5fa;
  font-size: 0.75rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  display: flex;
  align-items: center;
  gap: 0.25rem;
}

.badge-dot {
  width: 0.375rem;
  height: 0.375rem;
  border-radius: 9999px;
  background-color: #60a5fa;
  animation: pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite;
}

.hero-title {
  color: white;
  font-size: 3rem;
  font-weight: 700;
  letter-spacing: -0.025em;
  line-height: 1.2;
}

.hero-description {
  color: #cbd5e1;
  font-size: 1.125rem;
  font-weight: 300;
  max-width: 42rem;
  margin: 0 auto;
  line-height: 1.625;
}

.search-box-container {
  width: 100%;
  max-width: 42rem;
  margin-top: 1.5rem;
}

.search-box-wrapper {
  display: flex;
  flex-direction: column;
  width: 100%;
  min-height: 3.5rem;
  position: relative;
}

.search-box {
  display: flex;
  flex-direction: row;
  flex-wrap: nowrap;
  width: 100%;
  align-items: stretch;
  min-height: 3.5rem;
  border-radius: 0.75rem;
  box-shadow: 0 25px 50px -12px rgba(19, 91, 236, 0.2);
  background-color: rgba(21, 30, 50, 0.8);
  backdrop-filter: blur(12px);
  border: 1px solid #232f48;
  transition: all 0.3s;
  overflow: hidden;
}

.search-box.has-files {
  flex-wrap: wrap;
}

.search-box.has-files .search-box-body {
  min-height: 2.5rem;
}

.search-box:focus-within {
  border-color: #135bec;
  box-shadow: 0 0 0 1px rgba(19, 91, 236, 0.5);
}

.search-box-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 3rem;
  padding: 0 0.5rem;
  border-radius: 0.75rem 0 0 0.75rem;
  color: #60a5fa;
}

.search-box-icon .material-symbols-outlined {
  font-size: 1.5rem;
  animation: pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite;
}

.search-box-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 0.5rem 0;
}

.search-box-input {
  width: 100%;
  min-width: 0;
  background: transparent;
  border: none;
  color: white;
  padding: 0 0.75rem;
  font-size: 1rem;
  font-weight: 500;
  line-height: 1.5;
  box-shadow: none;
  outline: none;
}

.search-box-input::placeholder {
  color: #64748b;
}

.search-box-input:focus {
  outline: none;
}

.attach-files-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  padding: 0.25rem 0.75rem 0 0;
  font-size: 0.75rem;
  color: #94a3b8;
  margin-top: 0.25rem;
}

.attach-label {
  margin-right: 0.25rem;
}

.file-tag {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.2rem 0.5rem;
  background: rgba(19, 91, 236, 0.15);
  border: 1px solid rgba(19, 91, 236, 0.3);
  border-radius: 0.375rem;
  color: #93c5fd;
}

.file-tag-remove {
  background: none;
  border: none;
  color: #94a3b8;
  cursor: pointer;
  padding: 0 0.125rem;
  font-size: 1rem;
  line-height: 1;
}

.file-tag-remove:hover {
  color: #f87171;
}

.search-box-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding-right: 0.5rem;
}

.search-box-actions-bar {
  display: flex;
  align-items: stretch;
  flex-shrink: 0;
  gap: 0.25rem;
  padding: 0.375rem 0.5rem 0.375rem 0;
}

.search-box-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 0.5rem 0.75rem 0.5rem 0;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.toolbar-left,
.toolbar-right {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.toolbar-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.25rem;
  width: 2rem;
  height: 2rem;
  border: none;
  border-radius: 0.5rem;
  background: transparent;
  color: #94a3b8;
  cursor: pointer;
  transition: all 0.2s;
}

.toolbar-icon:hover {
  color: #e2e8f0;
  background: rgba(255, 255, 255, 0.06);
}

.toolbar-icon.active {
  background: rgba(19, 91, 236, 0.2);
  color: #60a5fa;
  border-radius: 9999px;
  padding: 0 0.5rem;
  width: auto;
}

.toolbar-model-wrap {
  position: relative;
}

.toolbar-model-wrap .toolbar-icon .model-name {
  max-width: 6rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.75rem;
}

.model-dropdown {
  position: absolute;
  bottom: 100%;
  left: 0;
  margin-bottom: 0.25rem;
  min-width: 12rem;
  max-height: 14rem;
  overflow-y: auto;
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 0.5rem;
  box-shadow: 0 10px 25px rgba(0, 0, 0, 0.3);
  z-index: 50;
  padding: 0.25rem;
}

.model-option {
  display: block;
  width: 100%;
  padding: 0.5rem 0.75rem;
  text-align: left;
  border: none;
  border-radius: 0.375rem;
  background: transparent;
  color: #e2e8f0;
  font-size: 0.875rem;
  cursor: pointer;
}

.model-option:hover,
.model-option.active {
  background: rgba(19, 91, 236, 0.2);
  color: #60a5fa;
}

.voice-btn.recording {
  background: rgba(34, 197, 94, 0.25);
  color: #4ade80;
}

.inline-generate {
  padding: 0.5rem 0.75rem;
  min-width: 2.5rem;
}

.inline-generate .material-symbols-outlined {
  font-size: 1.25rem;
}

/* ========== 交互模式（AI 对话页） ========== */
.chat-mode-section {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 420px;
}

/* 顶部返回按钮栏 */
.chat-top-bar {
  display: flex;
  align-items: center;
  padding: 12px 24px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  flex-shrink: 0;
}

.chat-back-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.1);
  color: #cbd5e1;
  padding: 6px 16px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.875rem;
  transition: all 0.2s;
}

.chat-back-btn:hover {
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
  border-color: rgba(255, 255, 255, 0.2);
}

.chat-back-btn .material-symbols-outlined {
  font-size: 18px;
}

/* 滚动消息区域 */
.chat-scroll-area {
  flex: 1;
  overflow-y: auto;
  padding: 2rem 1rem 10rem;
  scroll-behavior: smooth;
}

.chat-center-col {
  max-width: 56rem;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 2.5rem;
}

/* 欢迎区域 */
.chat-welcome {
  text-align: center;
  padding: 3rem 0 2rem;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1rem;
}

.chat-welcome-icon {
  width: 4rem;
  height: 4rem;
  background: rgba(19, 91, 236, 0.2);
  border-radius: 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 0 1px rgba(19, 91, 236, 0.5), 0 8px 24px rgba(19, 91, 236, 0.2);
}

.chat-welcome-icon .material-symbols-outlined {
  font-size: 2rem;
  color: #135bec;
}

.chat-welcome-title {
  font-size: 1.5rem;
  font-weight: 700;
  color: white;
  margin: 0;
}

.chat-welcome-desc {
  font-size: 0.875rem;
  color: #94a3b8;
  max-width: 28rem;
  line-height: 1.7;
  margin: 0;
}

/* --- 消息行 --- */
.cmsg {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
}

.cmsg-ai {
  justify-content: flex-start;
}

.cmsg-user {
  justify-content: flex-end;
}

/* AI 头像 */
.cmsg-avatar {
  width: 2rem;
  height: 2rem;
  border-radius: 0.5rem;
  background: #135bec;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
}

.cmsg-avatar .material-symbols-outlined {
  font-size: 1.125rem;
  color: white;
}

.cmsg-avatar-dot {
  position: absolute;
  bottom: -3px;
  right: -3px;
  width: 0.75rem;
  height: 0.75rem;
  background: #22c55e;
  border-radius: 9999px;
  border: 2px solid #0B1120;
}

/* 消息体 */
.cmsg-body {
  max-width: 85%;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.cmsg-user .cmsg-body {
  align-items: flex-end;
}

/* 气泡 */
.cmsg-bubble {
  padding: 1.25rem;
  line-height: 1.7;
  font-size: 0.9375rem;
  word-break: break-word;
  white-space: pre-wrap;
}

.cmsg-bubble-ai {
  background: rgba(22, 27, 38, 0.5);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 1rem 1rem 1rem 0;
  color: #e2e8f0;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.cmsg-bubble-user {
  background: #135bec;
  color: white;
  border-radius: 1rem 1rem 0 1rem;
  box-shadow: 0 4px 12px rgba(19, 91, 236, 0.15);
}

/* AI 消息内部 */
.cmsg-source-hint {
  font-size: 0.75rem;
  color: #64748b;
  margin: 0 0 0.75rem;
  padding-bottom: 0.5rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.05);
}

.cmsg-progress {
  width: min(18rem, calc(100vw - 7rem));
  min-width: 0;
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  color: #cbd5e1;
}

.cmsg-progress-icon {
  flex-shrink: 0;
  margin-top: 0.125rem;
  color: #60a5fa;
  font-size: 1.25rem;
  animation: cmsg-progress-spin 1.4s linear infinite;
}

.cmsg-progress-copy {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}

.cmsg-progress-title {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  min-height: 1.5rem;
  font-weight: 600;
  color: #e2e8f0;
}

.cmsg-progress-dots {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
}

.cmsg-progress-dots i {
  width: 0.25rem;
  height: 0.25rem;
  border-radius: 50%;
  background: #60a5fa;
  animation: cmsg-dot-pulse 1.2s ease-in-out infinite;
}

.cmsg-progress-dots i:nth-child(2) { animation-delay: 0.16s; }
.cmsg-progress-dots i:nth-child(3) { animation-delay: 0.32s; }

.cmsg-progress-steps {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
}

.cmsg-progress-step {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.25rem 0.5rem;
  border: 1px solid rgba(34, 197, 94, 0.2);
  border-radius: 0.375rem;
  background: rgba(34, 197, 94, 0.08);
  color: #86efac;
  font-size: 0.75rem;
  line-height: 1.25;
}

.cmsg-progress-step .material-symbols-outlined {
  font-size: 0.875rem;
}

@keyframes cmsg-progress-spin {
  to { transform: rotate(360deg); }
}

@keyframes cmsg-dot-pulse {
  0%, 60%, 100% { opacity: 0.25; transform: translateY(0); }
  30% { opacity: 1; transform: translateY(-0.15rem); }
}

@media (prefers-reduced-motion: reduce) {
  .cmsg-progress-icon,
  .cmsg-progress-dots i {
    animation: none;
  }
}

.cmsg-ai-content {
  font-size: 0.9375rem;
  color: #e2e8f0;
  line-height: 1.7;
}

.cmsg-ai-content :deep(strong) {
  color: #93c5fd;
  font-weight: 600;
}

.cmsg-ai-content :deep(b) {
  color: #60a5fa;
  font-weight: 600;
}

/* Markdown 渲染样式 */
.cmsg-ai-content :deep(h1),
.cmsg-ai-content :deep(h2),
.cmsg-ai-content :deep(h3),
.cmsg-ai-content :deep(h4) {
  color: #f1f5f9;
  margin: 1rem 0 0.5rem;
  font-weight: 600;
}
.cmsg-ai-content :deep(h1) { font-size: 1.25rem; }
.cmsg-ai-content :deep(h2) { font-size: 1.125rem; }
.cmsg-ai-content :deep(h3) { font-size: 1rem; }
.cmsg-ai-content :deep(h4) { font-size: 0.9375rem; }

.cmsg-ai-content :deep(p) {
  margin: 0.4rem 0;
}

.cmsg-ai-content :deep(ul),
.cmsg-ai-content :deep(ol) {
  margin: 0.4rem 0;
  padding-left: 1.5rem;
}

.cmsg-ai-content :deep(li) {
  margin: 0.2rem 0;
}

.cmsg-ai-content :deep(blockquote) {
  border-left: 3px solid #3b82f6;
  padding: 0.25rem 0.75rem;
  margin: 0.5rem 0;
  color: #94a3b8;
  background: rgba(59, 130, 246, 0.05);
  border-radius: 0 6px 6px 0;
}

.cmsg-ai-content :deep(hr) {
  border: none;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  margin: 0.75rem 0;
}

.cmsg-ai-content :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 0.5rem 0;
  font-size: 0.875rem;
}

.cmsg-ai-content :deep(th),
.cmsg-ai-content :deep(td) {
  border: 1px solid rgba(255, 255, 255, 0.1);
  padding: 0.4rem 0.6rem;
  text-align: left;
}

.cmsg-ai-content :deep(th) {
  background: rgba(59, 130, 246, 0.15);
  color: #93c5fd;
  font-weight: 600;
}

.cmsg-ai-content :deep(tr:nth-child(even)) {
  background: rgba(255, 255, 255, 0.02);
}

.cmsg-ai-content :deep(code) {
  background: rgba(255, 255, 255, 0.08);
  padding: 0.1rem 0.35rem;
  border-radius: 4px;
  font-size: 0.85em;
  color: #fbbf24;
}

.cmsg-ai-content :deep(pre) {
  background: rgba(0, 0, 0, 0.3);
  padding: 0.75rem;
  border-radius: 6px;
  overflow-x: auto;
  margin: 0.5rem 0;
}

.cmsg-ai-content :deep(pre code) {
  background: none;
  padding: 0;
  color: #e2e8f0;
}

/* 宽气泡（结构化报价结果） - 让表格有足够空间 */
.cmsg-bubble-wide {
  max-width: none !important;
  width: 100%;
}

.cmsg-ai .cmsg-body:has(.cmsg-bubble-wide) {
  max-width: 95%;
}

/* 快捷操作按钮 */
.cmsg-actions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.cmsg-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  padding: 0.375rem 0.75rem;
  border-radius: 0.5rem;
  border: 1px solid rgba(255, 255, 255, 0.05);
  background: rgba(255, 255, 255, 0.05);
  color: #94a3b8;
  font-size: 0.75rem;
  cursor: pointer;
  transition: all 0.2s;
}

.cmsg-action-btn:hover {
  color: white;
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.1);
}

.cmsg-action-btn .material-symbols-outlined {
  font-size: 0.875rem;
}

.cmsg-action-btn.cmsg-action-primary {
  background: rgba(19, 91, 236, 0.2);
  border-color: rgba(19, 91, 236, 0.3);
  color: #60a5fa;
}

.cmsg-warn {
  margin: 8px 0 0;
  font-size: 12px;
  color: #f0b429;
  line-height: 1.4;
}

.cmsg-action-btn.cmsg-action-primary:hover {
  background: rgba(19, 91, 236, 0.3);
  color: white;
}

/* 用户文件卡片 */
.cmsg-user-files {
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.cmsg-file-card {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem;
  background: rgba(22, 27, 38, 1);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 0.75rem;
  min-width: 14rem;
}

.cmsg-file-icon {
  width: 2.5rem;
  height: 2.5rem;
  background: rgba(239, 68, 68, 0.2);
  border-radius: 0.375rem;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.cmsg-file-icon .material-symbols-outlined {
  font-size: 1.25rem;
  color: #ef4444;
}

.cmsg-file-name {
  margin: 0;
  font-size: 0.75rem;
  font-weight: 600;
  color: white;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 10rem;
}

/* ========== 底部浮动输入区 ========== */
.chat-float-bar {
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  padding: 1.5rem;
  background: linear-gradient(to top, #0B1120 40%, rgba(11, 17, 32, 0.95) 70%, transparent 100%);
  z-index: 10;
}

.chat-float-inner {
  max-width: 56rem;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

/* 快捷建议 */
.chat-suggest-row {
  display: flex;
  gap: 0.5rem;
  overflow-x: auto;
  padding-bottom: 0.25rem;
}

.chat-suggest-pill {
  flex-shrink: 0;
  padding: 0.5rem 1rem;
  border-radius: 9999px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  background: rgba(255, 255, 255, 0.05);
  color: #cbd5e1;
  font-size: 0.8125rem;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}

.chat-suggest-pill:hover {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.15);
  color: white;
}

/* 输入卡片 */
.chat-input-card {
  background: rgba(22, 27, 38, 1);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 1rem;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.4);
  padding: 0.5rem;
  transition: all 0.2s;
}

.chat-input-card.focused {
  border-color: rgba(19, 91, 236, 0.4);
  box-shadow: 0 0 0 2px rgba(19, 91, 236, 0.15), 0 4px 20px rgba(0, 0, 0, 0.4);
}

.chat-input-row {
  display: flex;
  align-items: center;
  gap: 0.25rem;
}

.chat-attach-btn {
  width: 2.5rem;
  height: 2.5rem;
  flex-shrink: 0;
  border-radius: 0.75rem;
  display: flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  border: none;
  color: #94a3b8;
  cursor: pointer;
  transition: all 0.2s;
}

.chat-attach-btn:hover {
  color: white;
  background: rgba(255, 255, 255, 0.05);
}

.chat-text-input {
  flex: 1;
  min-width: 0;
  background: transparent;
  border: none;
  color: white;
  font-size: 0.9375rem;
  padding: 0.5rem 0.25rem;
  outline: none;
}

.chat-text-input::placeholder {
  color: #64748b;
}

.chat-input-btns {
  display: flex;
  gap: 0.25rem;
  padding-right: 0.25rem;
}

.chat-send-btn {
  width: 2.25rem;
  height: 2.25rem;
  border-radius: 0.75rem;
  background: #135bec;
  color: white;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s;
  box-shadow: 0 4px 12px rgba(19, 91, 236, 0.2);
}

.chat-send-btn:hover:not(:disabled) {
  background: #2563eb;
}

.chat-send-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.chat-send-btn .material-symbols-outlined {
  font-size: 1.125rem;
}

.chat-send-btn .btn-loading {
  width: 1rem;
  height: 1rem;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

/* 已附加文件 */
.chat-attached-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  padding: 0.25rem 0.75rem 0.5rem;
  font-size: 0.75rem;
}

.chat-attached-label {
  color: #94a3b8;
}

.chat-attached-tag {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.2rem 0.5rem;
  background: rgba(19, 91, 236, 0.15);
  border: 1px solid rgba(19, 91, 236, 0.3);
  border-radius: 0.375rem;
  color: #93c5fd;
  font-size: 0.75rem;
}

.chat-attached-remove {
  background: none;
  border: none;
  color: #94a3b8;
  cursor: pointer;
  padding: 0;
  font-size: 1rem;
  line-height: 1;
}

.chat-attached-remove:hover {
  color: #f87171;
}

/* 免责声明 */
.chat-disclaimer {
  text-align: center;
  font-size: 0.625rem;
  color: #475569;
  margin: 0;
}

.file-input-hidden {
  position: absolute;
  width: 0;
  height: 0;
  opacity: 0;
  pointer-events: none;
}

.attach-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2.25rem;
  height: 2.25rem;
  border-radius: 0.5rem;
  background: transparent;
  border: 1px solid #334155;
  color: #94a3b8;
  cursor: pointer;
  transition: all 0.2s;
}

.attach-btn:hover {
  border-color: #135bec;
  color: #60a5fa;
}

.attach-btn .material-symbols-outlined {
  font-size: 1.25rem;
}

.search-box-button {
  display: flex;
  align-items: center;
  justify-content: center;
}

.generate-button {
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: #135bec;
  color: white;
  font-weight: 700;
  border-radius: 0.5rem;
  padding: 0.625rem 1.5rem;
  transition: all 0.2s;
  border: none;
  cursor: pointer;
  box-shadow: 0 10px 15px -3px rgba(19, 91, 236, 0.3);
}

.generate-button-inline {
  align-self: stretch;
  border-radius: 0 0.75rem 0.75rem 0;
  padding: 0 1.25rem;
  min-height: 2.5rem;
}

.generate-button:hover:not(:disabled) {
  background-color: #1e40af;
  box-shadow: 0 10px 15px -3px rgba(59, 130, 246, 0.3);
}

.generate-button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.generate-button .btn-loading {
  width: 1rem;
  height: 1rem;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* AI 分析结果弹窗 */
.result-modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 1rem;
}

.result-modal {
  width: 100%;
  max-width: 36rem;
  max-height: 85vh;
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 1rem;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
  display: flex;
  flex-direction: column;
}

.result-modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1rem 1.25rem;
  border-bottom: 1px solid #334155;
}

.result-modal-header h3 {
  margin: 0;
  font-size: 1.125rem;
  font-weight: 700;
  color: #f1f5f9;
}

.result-modal-close {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  border-radius: 0.5rem;
  background: transparent;
  border: none;
  color: #94a3b8;
  cursor: pointer;
  transition: color 0.2s;
}

.result-modal-close:hover {
  color: #f1f5f9;
}

.result-modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.25rem;
}

.result-analysis {
  font-size: 0.9375rem;
  line-height: 1.6;
  color: #e2e8f0;
}

.result-analysis :deep(strong) {
  color: #f1f5f9;
}

.result-modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
  padding: 1rem 1.25rem;
  border-top: 1px solid #334155;
}

.result-btn {
  padding: 0.5rem 1.25rem;
  border-radius: 0.5rem;
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  border: none;
}

.result-btn.secondary {
  background: #334155;
  color: #e2e8f0;
}

.result-btn.secondary:hover {
  background: #475569;
}

.result-btn.primary {
  background: #135bec;
  color: white;
}

.result-btn.primary:hover {
  background: #1e40af;
}

.quick-examples {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 1rem;
  margin-top: 1rem;
  color: #94a3b8;
  font-size: 0.875rem;
}

.examples-label {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  font-weight: 600;
  color: #64748b;
  padding-top: 0.125rem;
}

.example-link {
  color: inherit;
  background: transparent;
  border: none;
  cursor: pointer;
  transition: all 0.2s;
}

.example-link:hover {
  color: #135bec;
  text-decoration: underline;
}

.example-separator {
  color: #475569;
}

/* Stats Section */
.stats-section {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1.5rem;
}

.stat-card {
  background-color: #151e32;
  padding: 1.5rem;
  border-radius: 0.75rem;
  border: 1px solid #232f48;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1);
  transition: border-color 0.2s;
}

.stat-card:hover {
  border-color: rgba(19, 91, 236, 0.3);
}

.stat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.stat-label {
  color: #94a3b8;
  font-size: 0.875rem;
  font-weight: 500;
}

.stat-icon {
  color: #135bec;
  font-size: 1.25rem;
}

.stat-icon.orange {
  color: #f97316;
}

.stat-icon.green {
  color: #22c55e;
}

.stat-content {
  display: flex;
  align-items: baseline;
  gap: 0.75rem;
  margin-top: 0.5rem;
}

.stat-value {
  font-size: 1.875rem;
  font-weight: 700;
  color: white;
}

.stat-trend {
  font-size: 0.875rem;
  font-weight: 500;
  padding: 0.125rem 0.5rem;
  border-radius: 0.25rem;
  display: flex;
  align-items: center;
  gap: 0.25rem;
}

.stat-trend.positive {
  color: #22c55e;
  background-color: rgba(34, 197, 94, 0.1);
}

.stat-trend.negative {
  color: #ef4444;
  background-color: rgba(239, 68, 68, 0.1);
}

.stat-trend .material-symbols-outlined {
  font-size: 0.75rem;
}

.stat-subtitle {
  color: #94a3b8;
  font-size: 0.875rem;
  font-weight: 400;
}

.stat-subtitle.green {
  color: #22c55e;
  font-weight: 500;
}

/* Categories Section */
.categories-section {
  display: flex;
  flex-direction: column;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1.5rem;
}

.section-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: white;
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.title-marker {
  width: 0.25rem;
  height: 1.5rem;
  background-color: #135bec;
  border-radius: 9999px;
}

.view-all-link {
  font-size: 0.875rem;
  color: #135bec;
  font-weight: 500;
  display: flex;
  align-items: center;
  gap: 0.25rem;
  transition: all 0.2s;
  text-decoration: none;
}

.view-all-link:hover {
  color: #60a5fa;
  gap: 0.5rem;
}

.view-all-link .material-symbols-outlined {
  font-size: 1rem;
}

.categories-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1.5rem;
}

.category-card {
  position: relative;
  background-color: #151e32;
  border-radius: 0.75rem;
  overflow: hidden;
  border: 1px solid #232f48;
  cursor: pointer;
  box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1);
  transition: all 0.3s;
}

.category-card:hover {
  border-color: rgba(19, 91, 236, 0.5);
  box-shadow: 0 20px 25px -5px rgba(19, 91, 236, 0.05);
}

.category-image {
  height: 12rem;
  background-size: cover;
  background-position: center;
  position: relative;
  transition: transform 0.7s;
}

.category-card:hover .category-image {
  transform: scale(1.05);
}

.category-image::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(to top, #151e32, rgba(21, 30, 50, 0.5), transparent);
  opacity: 0.9;
}

.category-image.datacenter {
  background-image: url("/images/homepage/category-datacenter.jpg");
}

.category-image.office {
  background-image: url("/images/homepage/category-office.jpg");
}

.category-image.security {
  background-image: url("/images/homepage/category-security.jpg");
}

.category-content {
  padding: 1.25rem;
  position: relative;
}

.category-icon-wrapper {
  position: absolute;
  top: -2rem;
  right: 1.25rem;
  width: 3.5rem;
  height: 3.5rem;
  background: linear-gradient(135deg, #135bec, #1e40af);
  border-radius: 0.75rem;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.3);
  color: white;
  transition: transform 0.3s;
}

.category-card:hover .category-icon-wrapper {
  transform: translateY(-0.25rem);
}

.category-icon-wrapper .material-symbols-outlined {
  font-size: 1.875rem;
}

.category-title {
  font-size: 1.125rem;
  font-weight: 700;
  color: white;
  margin-bottom: 0.5rem;
  transition: color 0.2s;
}

.category-card:hover .category-title {
  color: #135bec;
}

.category-description {
  color: #94a3b8;
  font-size: 0.875rem;
  margin-bottom: 1.25rem;
  height: 2.5rem;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.category-tags {
  display: flex;
  align-items: center;
  font-size: 0.75rem;
  font-weight: 500;
  color: #94a3b8;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.tag {
  background-color: #1e293b;
  border: 1px solid #334155;
  padding: 0.25rem 0.625rem;
  border-radius: 0.375rem;
  color: #cbd5e1;
}

/* Scrollbar Styles */
::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

::-webkit-scrollbar-track {
  background: #0B1120;
}

::-webkit-scrollbar-thumb {
  background: #232f48;
  border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
  background: #324467;
}

/* Embedded View (Product Database, Quote History, System Settings) */
.content-area.embedded-view {
  padding: 0;
  min-height: 0;
  overflow: auto;
  display: flex;
  flex-direction: column;
}

.content-area.embedded-view > :deep(.product-database),
.content-area.embedded-view > :deep(.spec-library),
.content-area.embedded-view > :deep(.device-database-hub),
.content-area.embedded-view > :deep(.server-device-library),
.content-area.embedded-view > :deep(.storage-device-library),
.content-area.embedded-view > :deep(.quote-history-page),
.content-area.embedded-view > :deep(.onsite-calculator-page),
.content-area.embedded-view > :deep(.relocation-calculator-page) {
  min-height: 100%;
  display: flex;
  flex-direction: column;
}

.content-area.embedded-view > :deep(.device-lib-page),
.content-area.embedded-view > :deep(.facility-device-library),
.content-area.embedded-view > :deep(.security-device-library),
.content-area.embedded-view > :deep(.network-device-library) {
  min-height: 100%;
  flex: 1;
}

.content-area.embedded-view > :deep(.product-database) > *,
.content-area.embedded-view > :deep(.quote-history-page) > *,
.content-area.embedded-view > :deep(.onsite-calculator-page) > *,
.content-area.embedded-view > :deep(.relocation-calculator-page) > * {
  border-radius: 0;
}

.content-area.embedded-view > :deep(.product-database) .page-header,
.content-area.embedded-view > :deep(.quote-history-page) .page-header,
.content-area.embedded-view > :deep(.onsite-calculator-page) .page-header,
.content-area.embedded-view > :deep(.relocation-calculator-page) .page-header {
  border-radius: 0;
}

/* Draft View */
.content-area.draft-view {
  display: block;
  padding: 2rem;
  height: calc(100vh - 5rem);
}

.draft-view-container {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

/* Responsive Design */
@media (max-width: 768px) {
  .sidebar {
    display: none;
  }

  .mobile-header {
    display: flex;
  }

  .search-container {
    display: none;
  }

  .stats-section {
    grid-template-columns: 1fr;
  }

  .categories-grid {
    grid-template-columns: 1fr;
  }

  .hero-title {
    font-size: 2rem;
  }

  .content-area {
    padding: 1.5rem;
  }
}

@media (max-width: 980px) {
  .categories-grid {
    grid-template-columns: 1fr;
  }
}
</style>

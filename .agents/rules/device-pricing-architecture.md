# 设备数据库与定价模型统一架构规范

本规范适用于**所有现有与后续新增的设备类型**（主机、存储、网络、安全、动环、其它设备等）在前后端、规格库与后台管理中的设计与开发。

---

## 1. 导航与模块归属（严格收口）

1. **前台「设备数据库」根入口**：
   - 所有设备类型库统一收口到 [DeviceDatabaseHub.vue](frontend/src/new/views/DeviceDatabaseHub.vue) 下的「设备数据库」入口，不在首页一级菜单平铺新增设备库。
   - 列表页统一复用左侧筛选栏 [DeviceFilterRail.vue](frontend/src/new/components/device-library/DeviceFilterRail.vue)，详情抽屉统一复用共享样式 [device-detail-drawer.css](frontend/src/new/styles/device-detail-drawer.css) 与规格库叠加抽屉 [SpecDetailDrawer.vue](frontend/src/new/components/server/SpecDetailDrawer.vue)（注意传递 `:spec-id`）。
2. **后台「定价模型」根入口**：
   - 所有品类的定价参数表、部件库、标准配置模板、BOM、品牌系数、设备映射表等后台配置页面，统一收口在 [AdminDashboard.vue](frontend/src/new/views/AdminDashboard.vue) 的「定价模型」导航分组下（如 `服务器定价模型`、`存储定价模型`、后续 `<品类>定价模型`）。

---

## 2. 「设备数据库」型号详情页统一展示规范

所有设备类型的详情抽屉，按以下顺序组织（负责人 2026-12-13 确认，以存储设备库为样板，全部设备库一致）：官方产品定义 → 价格构成 → 标准配置模板 → 型号配置器 → 基本信息、规格上限、生命周期、来源。共用组件在 `frontend/src/new/components/device-library/`（`DetailPriceSummary.vue`、`DetailTemplateSection.vue`、`DetailConfiguratorSection.vue`、`templateDetail.ts`），新库直接复用，不要复制一份。

1. **价格构成（精简）**：
   - 只留最终采用的整机参考价（百元取整）、满配参考价、取价来源、品牌系数、原整机价及偏差提示；
   - 改变型号价的型号调整（如主机 Dell 独有底座替换）在这里列出，部件明细放到下面两块。
2. **标准配置模板**：
   - 模板编号与名称、模板标配价与满配价、部件构成明细（单价、半配(标配)数量与小计、满配数量与小计、动态规则标签）；
   - 型号级持久化调整（`AdjustmentDialog` / `<Category>ConfigPanel.vue`）放在这里，并在部件行上标出改动；没有模板的型号写明原因。
3. **型号配置器**：
   - 按选项组展示可选件、默认项、差价或单价、标配价与满配价（存储 `StorageConfigPanel.vue`）；
   - 还没有配置器表的库或型号也要显示本板块，给空状态与说明。
   - 「报价试算」不再放在详情页，`<Category>QuoteTrial.vue` 与试算接口保留，以后做成单独工具。
4. **规格上限（决定价格的硬件边界）**：
   - 从该型号已核实的官方规格参数中，抽取出**直接决定价格的关键硬件上限**集中展示（例如：主机为 CPU 路数/内存槽数/最大盘位/TDP；存储为机架 U 数/官方标配与最大控制器数/最大盘位数/端口数；网络为 U 数/槽位数/下行上行口数/PoE/交换容量；动环为 kVA/kW/制冷量/U 数）。
   - 核心目的：让业务与数据人员**一眼交叉核验「型号配置」的半配/满配计算逻辑是否有误**。
5. **生命周期（Release / EOS / EOSL）**：
   - 集中展示发布时间、停售（EOS）、停服（EOSL）及当前生命周期状态，辅助维保报价与风险判断。
6. **来源（官方出处与可追溯性）**：
   - 集中展示官方出处链接（`page_url`）、站点、渠道分级（A/B/C）、采集日期、本地证据文件及「查看规格库」跳转入口。

> **空值占位红线**：即使某个品类或型号当前在「规格上限」「生命周期」「来源」「官方产品定义」中部分字段为空（待进一步采集），**上述关键板块也必须完整存在并显示 `—` 占位**，绝不隐藏板块，以便直观暴露数据缺口、验证定价模型根基是否完备。

---

## 3. 建模与开发核心红线（Spec-First & 逻辑复用不照抄）

1. **先规格、后模板（Spec-First）**：
   - 新增任何设备类型的定价模型，必须先核实全量型号的官方规格参数与出处（A/B 级 URL + 本地证据归档），再基于真实规格归纳报价族、标准配置模板与 BOM，严禁凭型号字符猜测参数。
2. **参考主机逻辑，严禁照抄主机价格因子**：
   - 主机设备库（`ServerDeviceLibrary.vue` + `components/server/`）和存储设备库（`StorageDeviceLibrary.vue` + `components/storage/`）提供的是**架构范式与交互逻辑**（三价分离、型号硬件上限驱动半配/满配、持久化型号调整、非持久化实际配置试算）。
   - 每个新品类的价格构成要素（部件类、品牌系数作用边界、可伸缩规则）必须从该品类自身的规格参数中独立提炼；**调整或新增品类时严禁破坏已验证通过的主机/存储定价逻辑**。
3. **新增设备类型的标准组件落位**：
   - 前端列表与详情：`frontend/src/new/views/<Category>DeviceLibrary.vue`（注册进 `DeviceDatabaseHub.vue`）
   - 前端专属配置/试算组件：`frontend/src/new/components/<category>/`（`<Category>ConfigPanel.vue`、`<Category>QuoteTrial.vue`、`<Category>AdjustmentDialog.vue`、`<category>Config.ts`）
   - 后台定价模型页：`frontend/src/new/components/admin/<Category>PricingSheet.vue`（注册进 `AdminDashboard.vue` 的「定价模型」分组）
   - 后端定价引擎与路由：`backend/app/<category>_pricing/`、`backend/app/models/<category>_pricing.py`、`backend/app/routers/<category>_pricing.py` 及对应 Alembic 迁移与单元测试。

4. **存储模块化磁带库标配规则（2026-12-13）**：
   - 问题：`tape_max_drives` / `tape_max_slots` 记的是满堆叠上限（如 TS4300 十六模块 48 驱 / 640 槽）。旧引擎对 T-LIB-* 按「满配=tape_max_drives、标配=ceil(满配/2)」计价，会把模块化带库算成二十多驱的模板价。
   - 识别方式：不写死型号名。`storage_device.tape_module_max_drives`（及配套 `tape_module_max_slots`）有值即视为**模块化**（按模块堆叠扩展）；空则仍按非模块化原规则。
   - 模块化计价：标配 = 基础模块（半高驱动器 ≤3，扩展模块 0）；满配 = 基础 + 1×`STO-LIB-EXP` 扩展模块，驱动器 ≤2×单模块。若本 SKU 的 `tape_max_slots` 落在 `(单模块槽, 2×单模块槽]`（如 TS4300-80），则**标配即含 1 个扩展模块**，驱动器标配与满配对齐。家族/满堆叠行（槽位 > 2×单模块）标配仍为基础模块。
   - 扩展模块单价：由 IBM 中国官网两档 TS4300 指示价差额反推（扣 2 台驱动器与 FC 接口差异后 ×0.75），证据 `source_type=推算`，见预览脚本与 `part_price_evidence` 拟写入行。
   - 非模块化：保持原规则（满配=`tape_max_drives`，标配=ceil(满配/2)，且仅在 1–64 驱范围内覆写）。
   - 字段/部件/设备价写库需负责人确认；预览不落库内设备字段。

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

所有设备类型的详情抽屉，必须按以下 **6 大核心板块** 组织信息与交互逻辑：

1. **价格构成（标准模板当前价）**：
   - 展示按标准配置模板生成的当前整机参考价（百元取整）、精确值、品牌系数、满配参考价、原整机价及偏差提示；
   - 按该品类核心成本项逐类列出构成明细与部件合计，让价格来源一目了然。
2. **型号配置（半配 / 满配对照 + 独立个性配置）**：
   - 明确列出每个部件的 **单价、半配(标配)数量与小计、满配数量与小计、以及动态规则标签**（如盘位半配、内存半槽、端口满配等）；
   - 支持对该型号保存独立的持久化配置调整（`AdjustmentDialog` / `<Category>ConfigPanel.vue`），不影响同模板下的其他型号。
3. **报价试算（实际配置）**：
   - 提供非持久化的精确测算面板（`<Category>QuoteTrial.vue`），当客户给出实际配置（如具体控制器数、硬盘数、内存条数、端口/光模块数、许可包等）时，实时计算实际配置价格及与标配的差价。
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

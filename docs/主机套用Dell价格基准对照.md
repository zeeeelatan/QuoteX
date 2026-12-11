# 主机套用 Dell 价格基准对照（D-068 / D-069 扩展到主机，2026-12-11）

接续 `docs/存储部件库两层设计.md`（D-068）和 `docs/Dell价格基准与型号配置器设计.md`（D-069）。采集结果见 `outputs/Dell服务器价格证据_20261211.xlsx`；方案 B + 含税预览见 `outputs/Dell价格基准_主机与存储含税_全库新旧价差异_*.xlsx`。

## 1. 结论（负责人 2026-12-11 已定）

1. 证据表 `part_price_evidence` 和选项组字典 `device_option_group` 本来就按三类设备设计，主机直接用。已把 Dell PowerEdge 证据写进 `part_price_evidence`（domain='主机'）。
2. **底座走方案 B**：每个有锚点的 Dell 在售平台建独有底座部件（如 `DELL-BASE-R760`），价格挂证据；Dell 型号用 `server_device_adjustment` 把模板底座替换成该部件。共用参数 `B_2U` / `B_E` / `B_4S` / `B_GPU` 和形态系数不动。引擎认 `DELL-BASE-*` 乘品牌系数 **1**（不再乘戴尔 0.86）。
3. **代际系数**：`server_device.generation_coef` 已加（空 = 1），只乘底座；本次全部先空着。主机原有 `generation_basis` 仍表示代际核实依据，与存储上「系数说明」不同义。
4. **官网价**：美国站默认配置器（`_tm_`）价；数字目录码与中国站只作参考。
5. **税**：Dell 价 × 1.13 写成含税，与库内通用件成交价一致；证据表保留原价与不含税价。
6. **PERC / BOSS / iDRAC 高级许可**：按通用件保留现价，不建 Dell 件。
7. 主机型号配置仍是「模板 + `server_device_adjustment`」；配置器表结构本段不做。

## 2. 结构对照

| 方面 | 主机现状 | 存储（D-068 / D-069） | 套到主机要做什么 |
|---|---|---|---|
| 部件表 | `server_pricing_part` 单层，按 `part_class` 分 CPU 170、硬盘 51、内存 44、平台差额 36、RAID/HBA 2 等 | `storage_pricing_part` 两层：规格件 / 具体件 / 独有件，`spec_pn` 挂规格件，`attrs` 按类别参数校验 | 主机的 CPU、内存、硬盘部件本身就是按规格建的通用件，相当于规格件，可以暂不分层。Dell 特有的底座、PERC、BOSS 如果建部件，按独有件处理 |
| 核心件标记 | 没有字段。引擎写死：品牌系数只乘底座和国内价 CPU（D-033）；`DELL-BASE-*` 独有底座固定乘 1（D-069 方案 B） | `apply_brand_coef` 布尔字段，控制器、机框为真，通用件为假 | 主机不另加布尔字段；按 PN 前缀 `DELL-BASE-` + 部件类「底座」识别 |
| 价格证据 | `price_evidence_id` / `spare_evidence_id`（迁移 038） | 同左 | 已加 |
| 底座 | 方案 B：Dell 型号用调整替换为 `DELL-BASE-*`；其他品牌仍用模板公式参数 | 模板 BOM 里的机框部件行 | 已定 B；参数与形态系数不动 |
| 品牌系数 | 戴尔 0.86 等保持；Dell 独有底座例外乘 1 | `storage_pricing_brand` | 不重定全品牌系数 |
| 代际 | `generation_coef` 只乘底座，空 = 1（038）；`generation_basis` 仍是代际核实依据 | `storage_device.generation_coef` 乘控制器和底座 | 字段已加，系数值本次全空 |
| 型号配置 | `server_device_adjustment`：在模板上改数量 / 替换 / 新增 / 移除 | `storage_device_option`：按选项组列默认件、标配数量、上限；满配不换件 | 新建 `server_device_option`，结构照抄；`device_option_group` 插 domain='主机' 的组（处理器、内存、硬盘、RAID、网卡、GPU、电源、导轨、iDRAC、BOSS），现在主机组为 0 行 |
| 详情页 | `DeviceConfigPanel.vue`（半配 / 满配）、`QuoteTrial.vue`（试算）、`SpecDetailDrawer.vue` | `StorageConfigPanel.vue` 两块：模板价 / 配置器价 | 价格构成里加「Dell 证据」一栏（订单码、原价、汇率、推算式）；配置器那块等 `server_device_option` 落地后照存储做 |

## 3. 主机的核心件建议

存储的核心件是控制器和机框。主机建议：

- 用 Dell 价：底座（机箱 + 主板），含电源、风扇、Riser、默认 LOM / OCP 网卡、iDRAC 基础许可、默认 PERC / HBA、挡板、电源线。这些件在 Dell 配置页上跟着机箱走，机箱、电源、风扇等单选组的互切差价很多只有几十美元（如 R670 机箱 +$78.30、R6625 800W 冗余电源 +$40.28），拆开意义不大。
- **不用 Dell 价（已定）**：PERC 阵列卡、BOSS 启动卡、iDRAC Enterprise / Datacenter 许可 — 保留通用件现价，不建 Dell 件。
- 保留现价（通用件）：CPU、内存、硬盘 / SSD、GPU、附加网卡。Dell 页上这些件的单价只进证据表作参考。

## 4. 底座方案（已定 B）

| 方案 | 做法 | 状态 |
|---|---|---|
| A 改共用参数 | `B_2U` 等按 Dell 中位 ÷ 0.86 | 仅作对照参考，不采用 |
| **B 新建 Dell 底座部件** | `DELL-BASE-*` + 型号调整替换模板底座；其他品牌不动 | **已定**；结构已落地，价与替换待确认后写库 |
| C 改形态系数 | 按 Dell 型号之比重定 `K_*` | 不采用 |

替换办法选 `server_device_adjustment`（`替换` / `底座` → `DELL-BASE-*`），不新加 `base_pn` 列：主机仍是「模板 + 型号调整」架构，引擎已允许底座替换并走独有底座系数 1。

## 5. 已定口径与遗留

已定：`_tm_` 作标准配置器价；目录码 / 中国站参考；方案 B；`generation_coef` 字段先空；PERC/BOSS/iDRAC 不建 Dell 件；Dell 价 ×1.13 含税。

遗留：停产代际系数取值；无美国站配置器锚点的机型（R660xs、R760xa、R860、R960 等）是否用中国站折算；部件价与底座替换写库需负责人确认试算后再做。

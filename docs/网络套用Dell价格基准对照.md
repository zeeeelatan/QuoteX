# 网络套用 Dell 价格基准对照（D-068 / D-069 扩展到网络，2026-12-12）

接续 `docs/存储部件库两层设计.md`（D-068）、`docs/Dell价格基准与型号配置器设计.md`（D-069）、`docs/主机套用Dell价格基准对照.md`。采集结果见 `outputs/Dell网络价格证据_20261212.xlsx`；全库试算见 `outputs/Dell网络价格基准_全库新旧价差异_20261212.xlsx`。

本期只读与采集：证据可入库 `part_price_evidence`（domain='网络'），**不改任何部件价格 / 推算参数 / 跨品牌系数**。

## 1. 结论摘要

1. 证据表 `part_price_evidence` 与选项组字典 `device_option_group` 已按三类设备设计；网络可直接写证据。当前 `device_option_group` 只有存储 12 组，主机与网络均为 0 行。
2. 网络定价是「模板 BOM + 命名参数底座 + 品牌系数」，**没有**存储两层（规格件/具体件）、**没有**型号配置器表、**没有** `generation_coef` / `price_evidence_id`。型号调整表 `network_device_adjustment` 有结构但全库 0 行。
3. 建议落地口径（待负责人确认）：**只把 Dell 价落到 Dell 独有交换底座**（新建 `DELL-BASE-*` 或等价独有件，经型号调整替换模板底座；引擎对 `apply_brand_coef=True` 的独有底座乘系数 **1**，与主机方案 B 对齐）。光模块、冗余电源、业务板卡、OS/许可、线缆等**通用件保留现价**；Dell 页上这些选项的单价只进证据表作参考。
4. 官网价：美国站默认配置器（订单码常带 `_tm_` / `promo_`）；数字目录码与中国站只作参考。Dell 价 × 1.13 写含税；证据保留原价、汇率、不含税人民币。
5. 代际：建议照存储 037 / 主机 038 给 `network_device` 加 `generation_coef`（空=1）与 `generation_basis`，本期字段可先不加或只出方案；停产型号先按系数 1 试算。

## 2. 结构对照

| 方面 | 网络现状 | 存储（D-068/069） | 主机（D-069 扩展） | 套到网络要做什么 |
|---|---|---|---|---|
| 部件表 | `network_pricing_part` 单层；24 个核心底座（`apply_brand_coef=True`）+ 12 个通用件；价挂命名参数（如 `=P_NET_SW_DC_TOR`） | `storage_pricing_part` 两层：规格件/具体件/独有件；`apply_brand_coef`；`price_evidence_id` | `server_pricing_part` 单层；`DELL-BASE-*` 独有底座；`price_evidence_id` | 本期不建两层。Dell 独有底座按独有件处理；部件表需加 `price_evidence_id`（可与主机同迁移）后才能挂证据 |
| 核心件标记 | 已有 `apply_brand_coef`：交换/路由/无线/负载/光传/程控底座为真；光模块、电源、板卡、许可为假 | 控制器、机框为真 | 无布尔字段；按 `DELL-BASE-` + 部件类识别 | **复用**现有布尔字段；Dell 独有底座保持 True，系数改走 1 |
| 价格证据 | 网络 domain 证据 0 行 | 已有 | 已有 | **直接复用** `part_price_evidence`，写 domain='网络' |
| 底座 | 模板级共用参数（`P_NET_SW_*`），戴尔品牌系数 0.92 | 模板机框 + 型号配置器 | 方案 B：`DELL-BASE-*` + `server_device_adjustment` 替换 | **建议方案 B**：不改共用 `P_NET_SW_*`（避免波及其他品牌）；Dell 型号用 `network_device_adjustment` 把底座换成 `DELL-BASE-*` |
| 品牌系数 | 戴尔 0.92（标「国产主流」）；思科/瞻博等 1.25 | `storage_pricing_brand` | 戴尔 0.86，独有底座例外乘 1 | 不重定全品牌系数；Dell 独有底座引擎例外乘 1（与主机一致，需改引擎） |
| 代际 | **无** `generation_coef` | `storage_device.generation_coef` 乘控制器和底座 | `server_device.generation_coef` 只乘底座 | 加字段（空=1），只乘核心底座；本期试算先按 1 |
| 型号配置 | 仅模板；`network_device_adjustment` 空 | `storage_device_option` 配置器 | 仍是模板 + adjustment；配置器未做 | 本段不做配置器；写库阶段用 adjustment 替换底座即可。若要做配置器，插 `device_option_group` domain='网络'（底座、电源、风扇方向、OS/许可、光模块、维保、导轨等） |
| 引擎 | `network_pricing.engine`：模板 BOM × 品牌系数（仅核心件）+ 规格驱动可扩展数量 + adjustment | 配置器/模板二选一 + 代际 | 模板 + adjustment + 独有底座系数 1 | 改引擎识别 `DELL-BASE-*`（或 `brand=戴尔` 的独有底座）乘 1；通用件恒 1.0 **已具备** |
| 详情页 | `NetworkConfigPanel.vue`（半配/满配 + 调整）、`NetworkQuoteTrial.vue`、`SpecDetailDrawer` | 模板价 / 配置器价两块 | 类似主机半配满配 | 价格构成加「Dell 证据」栏；配置器块等选项表落地后再做 |
| 设备库覆盖 | Dell 101 台：PowerConnect 47、NETWORKING 28、PowerSwitch 22、Force10 4；全部以太网交换机模板 | — | — | 在售锚点优先 PowerSwitch S/N/Z；PowerConnect / 老 Force10 多数停产，走代际或缺口 |

## 3. 网络核心件建议（请负责人定）

对照存储（控制器+机框）与主机（`DELL-BASE-*` 含机箱+主板+默认附带件）：

| 类别 | 建议 | 理由 |
|---|---|---|
| **用 Dell 价** | 交换整机底座（盒式固定口交换机的机箱+主板+默认风扇方向+默认电源形态；框式则为主控机箱） | Dell 特有；配置页起价减去可拆出的数量件/维保后即底座；对应现有 `NET-SW-*` / 拟建 `DELL-BASE-S5248F` 等 |
| **可选：用 Dell 价（待定）** | 原厂 OS / SmartFabric / Enterprise SONiC 许可（若默认配置不含且差价可拆） | 偏软件许可、各品牌不通用；也可先只留证据不写价 |
| **不用 Dell 价（通用件，保留现价）** | 光模块（SFP+/QSFP）、DAC/光纤线缆、冗余电源升级模块、PoE 供电升级、维保/ProSupport、导轨、收发器 | 跨品牌通用或服务项；与存储「硬盘保留现价」、主机「CPU/内存/盘保留现价」一致 |
| **不用 Dell 价** | 业务板卡、路由板卡、无线 AP 许可包等模板通用件 | 库内已是规格级通用件；Dell 页差价只作参考证据 |
| **不改** | 其他品牌型号、共用参数 `P_NET_SW_*`、品牌系数表 | Dell 价只落 Dell 自己的部件和型号 |

**推荐默认方案（与主机 B 对齐）**：底座含「默认单电源或默认冗余、默认风扇气流、基础 OS」；可单独计价且跨品牌通用的光模块/线缆/维保从起价中扣掉后再得底座；扣不干净的小额电源/风扇互切差价留在底座里。

## 4. 底座方案（建议 B，待确认后写库）

| 方案 | 做法 | 评价 |
|---|---|---|
| A 改共用参数 | 用 Dell 中位底座 ÷ 0.92 改 `P_NET_SW_DC_TOR` 等 | 会拉动全库同模板非 Dell 机型，违背「不改跨品牌」 |
| **B 新建 Dell 底座部件** | `DELL-BASE-<型号>` + `network_device_adjustment` 替换；引擎对独有底座乘 1 | **推荐**；与主机已定 B 一致 |
| C 只改戴尔品牌系数 | 调 0.92 使乘积贴近 Dell | 无法表达型号间底座差，且影响同品牌所有模板 |

停产型号：在售同系列锚点 × `generation_coef`（先 1）；PowerConnect / 早期 S40xx 等无在售锚点的记缺口。

## 5. 可复用 vs 要改

**可直接复用**

- `part_price_evidence` 表结构与导入模式（对照主机脚本 `dell_server_price_basis_20261211.py --import`）
- 采价口径：美国站默认配置器、×1.13 含税、Frankfurter 汇率留证
- 拆价思路：起价 − 默认数量件 − 默认维保差价 ≈ 底座
- 前端按钮与详情抽屉骨架

**本段要做 / 已做**

- 结构对照本文；采集在售 PowerSwitch 配置页；证据 xlsx + 说明；证据入库（可选）；全库试算预览（只出表）

**写库前还要改（不在本段）**

- `network_pricing_part` 增加 `price_evidence_id`（及可选 `brand`/`layer`）
- `network_device` 增加 `generation_coef` / `generation_basis`
- 引擎：`DELL-BASE-*` 乘品牌系数 1
- 建 Dell 独有底座部件 + 型号 adjustment；负责人确认试算后再写价
- （可选）`device_option_group` 插入网络组；远期 `network_device_option` 配置器

## 6. 要负责人定的问题

1. 网络核心件是否采纳「仅交换底座用 Dell 价；光模块/电源升级/维保/OS 许可保留现价或只留证据」？OS/SONiC 是否单独用 Dell 价？
2. 底座落地是否确认方案 B（`DELL-BASE-*` + adjustment），还是接受改共用 `P_NET_SW_*`（会动其他品牌）？
3. 戴尔品牌系数 0.92 是否维持？独有底座是否与主机一样固定乘 1？
4. 停产 PowerConnect / 老 S4810 等：代际系数取值规则，还是长期缺口不估？
5. 美国站无在线配置器、只有「联系销售」的型号（部分 Z 系列高端），是否允许渠道公开价作锚（可信等级低于官网）？

## 7. 采集与试算指向

- 证据：`outputs/Dell网络价格证据_20261212.xlsx` + `_说明.md`
- 原始页：`pilot/Dell网络采价_20261212/`（不入库）
- 试算：`outputs/Dell网络价格基准_全库新旧价差异_20261212.xlsx`（内存改价后回滚，不写库）
- 脚本：`backend/scripts/dell_network_price_basis_20261212.py`

## 8. 本期采集结果（2026-12-12）

- **Dell 美国站 / 中国站均无 PowerSwitch 默认配置器在线价**（headed Chrome 实看 + grok-4.7 子 agent）：overview「Contact Us」，无订单码差价可拆。
- 渠道残价：Provantage N3248TE-ONF $6,147.41（库外）；CDW S5248F-ON 停产目录 $28,338.99（参考）。
- 证据已入 `part_price_evidence`（domain='网络'）58 行；部件价未动。
- 全库试算主方案：14,198 台，变化 0（无官网锚点）。渠道敏感性仅 S5248F-ON 一台有差，总额 +0.02%，不作写库依据。

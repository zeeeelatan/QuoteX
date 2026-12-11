# 存储模板档位/代数拆分 - 价格影响清单

- 生成时间：2026-11-27 23:06 (Asia/Shanghai)
- 模式：已落库
- 分支 / HEAD：`feature/server-storage-pricing` / `0bb250c`
- 种子补齐：参数 11，部件 11，模板 12，BOM 行 60
- 既有 P_STO_* 数值：本次脚本未改写（新参数全部为公式引用）

## 1. 关键型号（NetApp 4U60 一线）

| 型号 | 原模板 | 新模板 | 原标准价 | 新标准价 | 标准价差额 | 原满配价 | 新满配价 | 满配价差额 | 设备数 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E2660 | T-HYB-M-CAP | T-HYB-E-CAP-S2A | 309,400 | 213,100 | -96,300 | 411,800 | 306,100 | -105,700 | 1 |
| E2760 | T-HYB-M-CAP | T-HYB-E-CAP-S2B | 309,400 | 229,700 | -79,700 | 411,800 | 322,700 | -89,100 | 1 |
| E2860 | T-HYB-M-CAP | T-HYB-E-CAP-S3 | 309,400 | 251,300 | -58,100 | 411,800 | 346,600 | -65,200 | 1 |
| E5460 | T-HYB-M-CAP | T-HYB-M-CAP-S2 | 309,400 | 307,900 | -1,500 | 411,800 | 403,200 | -8,600 | 1 |
| E5760 | T-HYB-M-CAP | T-HYB-M-CAP-S3 | 309,400 | 354,800 | 45,400 | 411,800 | 454,800 | 43,000 | 1 |

## 2. 全部改挂（按新模板汇总）

| 新模板 | 设备数 | 原模板分布 | 标准价（改前->改后，取该组首条代表性价格） | 满配价（改前->改后） |
| --- | ---: | --- | --- | --- |
| T-HYB-E-S2A | 2 | T-HYB-Mx2 | 220,400 -> 95,400 | 256,800 -> 122,400 |
| T-HYB-E-S2B | 3 | T-HYB-Mx2, T-HYB-Ex1 | 220,400 -> 111,900 | 256,800 -> 138,900 |
| T-HYB-E-S3 | 4 | T-HYB-Mx3, T-HYB-Ex1 | 220,400 -> 119,400 | 256,800 -> 130,700 |
| T-HYB-M-S2 | 9 | T-HYB-Mx9 | 206,900 -> 205,400 | 229,800 -> 221,200 |
| T-HYB-M-S3 | 2 | T-HYB-Mx2 | 220,400 -> 263,500 | 256,800 -> 297,500 |
| T-HYB-E-CAP-S2A | 1 | T-HYB-M-CAPx1 | 309,400 -> 213,100 | 411,800 -> 306,100 |
| T-HYB-E-CAP-S2B | 1 | T-HYB-M-CAPx1 | 309,400 -> 229,700 | 411,800 -> 322,700 |
| T-HYB-E-CAP-S3 | 1 | T-HYB-M-CAPx1 | 309,400 -> 251,300 | 411,800 -> 346,600 |
| T-HYB-M-CAP-S2 | 3 | T-HYB-M-CAPx3 | 309,400 -> 307,900 | 411,800 -> 403,200 |
| T-HYB-M-CAP-S3 | 1 | T-HYB-M-CAPx1 | 309,400 -> 354,800 | 411,800 -> 454,800 |
| T-AFA-M-S2 | 2 | T-AFA-Mx2 | 349,800 -> 338,900 | 446,600 -> 421,600 |
| T-AFA-M-S3 | 1 | T-AFA-Mx1 | 349,800 -> 397,300 | 446,600 -> 482,300 |

### 2.1 改挂明细（每台）

| 标准编号 | 厂商 | 型号 | 原模板 | 新模板 | 原标准价 | 新标准价 | 原满配价 | 新满配价 |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| STO-00074 | NetApp/NetApp | EF550 | T-AFA-M | T-AFA-M-S2 | 349,800 | 338,900 | 446,600 | 421,600 |
| STO-00075 | NetApp/NetApp | EF560 | T-AFA-M | T-AFA-M-S2 | 349,800 | 338,900 | 446,600 | 421,600 |
| STO-00076 | NetApp/NetApp | EF570 | T-AFA-M | T-AFA-M-S3 | 349,800 | 397,300 | 446,600 | 482,300 |
| STO-00043 | NetApp/NetApp | E2660 | T-HYB-M-CAP | T-HYB-E-CAP-S2A | 309,400 | 213,100 | 411,800 | 306,100 |
| STO-00047 | NetApp/NetApp | E2760 | T-HYB-M-CAP | T-HYB-E-CAP-S2B | 309,400 | 229,700 | 411,800 | 322,700 |
| STO-00053 | NetApp/NetApp | E2860 | T-HYB-M-CAP | T-HYB-E-CAP-S3 | 309,400 | 251,300 | 411,800 | 346,600 |
| STO-00041 | NetApp/NetApp | E2612 | T-HYB-M | T-HYB-E-S2A | 206,900 | 81,900 | 229,800 | 95,400 |
| STO-00042 | NetApp/NetApp | E2624 | T-HYB-M | T-HYB-E-S2A | 220,400 | 95,400 | 256,800 | 122,400 |
| STO-00044 | NetApp/NetApp | E2700A | T-HYB-E | T-HYB-E-S2B | 86,000 | 102,900 | 99,600 | 111,900 |
| STO-00045 | NetApp/NetApp | E2712 | T-HYB-M | T-HYB-E-S2B | 206,900 | 98,400 | 229,800 | 111,900 |
| STO-00046 | NetApp/NetApp | E2724 | T-HYB-M | T-HYB-E-S2B | 220,400 | 111,900 | 256,800 | 138,900 |
| STO-00049 | NetApp/NetApp | E2800 | T-HYB-E | T-HYB-E-S3 | 95,000 | 128,400 | 126,600 | 157,700 |
| STO-00050 | NetApp/NetApp | E2806 | T-HYB-M | T-HYB-E-S3 | 220,400 | 119,400 | 256,800 | 130,700 |
| STO-00051 | NetApp/NetApp | E2812 | T-HYB-M | T-HYB-E-S3 | 206,900 | 114,900 | 229,800 | 130,700 |
| STO-00052 | NetApp/NetApp | E2824 | T-HYB-M | T-HYB-E-S3 | 220,400 | 128,400 | 256,800 | 157,700 |
| STO-00059 | NetApp/NetApp | E5460 | T-HYB-M-CAP | T-HYB-M-CAP-S2 | 309,400 | 307,900 | 411,800 | 403,200 |
| STO-00063 | NetApp/NetApp | E5560 | T-HYB-M-CAP | T-HYB-M-CAP-S2 | 309,400 | 307,900 | 411,800 | 403,200 |
| STO-00067 | NetApp/NetApp | E5660 | T-HYB-M-CAP | T-HYB-M-CAP-S2 | 309,400 | 307,900 | 411,800 | 403,200 |
| STO-00070 | NetApp/NetApp | E5760 | T-HYB-M-CAP | T-HYB-M-CAP-S3 | 309,400 | 354,800 | 411,800 | 454,800 |
| STO-00056 | NetApp/NetApp | E5400 | T-HYB-M | T-HYB-M-S2 | 220,400 | 218,900 | 256,800 | 248,200 |
| STO-00057 | NetApp/NetApp | E5412 | T-HYB-M | T-HYB-M-S2 | 206,900 | 205,400 | 229,800 | 221,200 |
| STO-00058 | NetApp/NetApp | E5424 | T-HYB-M | T-HYB-M-S2 | 220,400 | 218,900 | 256,800 | 248,200 |
| STO-00060 | NetApp/NetApp | E5500 | T-HYB-M | T-HYB-M-S2 | 220,400 | 218,900 | 256,800 | 248,200 |
| STO-00061 | NetApp/NetApp | E5512 | T-HYB-M | T-HYB-M-S2 | 206,900 | 205,400 | 229,800 | 221,200 |
| STO-00062 | NetApp/NetApp | E5524 | T-HYB-M | T-HYB-M-S2 | 220,400 | 218,900 | 256,800 | 248,200 |
| STO-00064 | NetApp/NetApp | E5600 | T-HYB-M | T-HYB-M-S2 | 260,900 | 259,400 | 337,800 | 329,200 |
| STO-00065 | NetApp/NetApp | E5612 | T-HYB-M | T-HYB-M-S2 | 206,900 | 205,400 | 229,800 | 221,200 |
| STO-00066 | NetApp/NetApp | E5624 | T-HYB-M | T-HYB-M-S2 | 220,400 | 218,900 | 256,800 | 248,200 |
| STO-00068 | NetApp/NetApp | E5700 | T-HYB-M | T-HYB-M-S3 | 220,400 | 263,500 | 256,800 | 297,500 |
| STO-00069 | NetApp/NetApp | E5724 | T-HYB-M | T-HYB-M-S3 | 220,400 | 263,500 | 256,800 | 297,500 |

## 3. 未改挂设备（原因汇总）

活跃设备总数见下方统计。以下只列出看起来可能相关但未改挂的样本统计，其余原模板设备保持不变。

| 原因 | 设备数 | 厂商/系列/型号样例 |
| --- | ---: | --- |
| FAS/AFF 为 ONTAP 架构，不能按 E 系列档位/代数规则映射，保留原模板 | 118 | NetApp/NetApp AFF A150 (T-AFA-E); NetApp/NetApp AFF A200 (T-AFA-E); NetApp/NetApp AFF A220 (T-AFA-E); NetApp/NetApp AFF A250 (T-AFA-M); NetApp/NetApp AFF A300 (T-AFA-M) 等 118 台 |
| NetApp 其它产品线，型号规则不足以映射，保留原模板 | 26 | NetApp/NetApp DS-2246 (T-JBOD-24); NetApp/NetApp DS-4246 (T-JBOD-4U24); NetApp/NetApp NAF1601 (T-HYB-M); NetApp/NetApp 扩展柜 (T-JBOD-24); NetApp/NetApp SF-19210 (T-JBOD-60) 等 26 台 |
| 联想 ThinkSystem DE 虽与 NetApp E 系列有 OEM 关系，但 DE2/4/6xxx 编号不能可靠对应 E26-E57 的档位与 SAS 代数，故保留原模板 | 11 | 联想/Lenovo DE4000F (T-AFA-M); 联想/Lenovo DE6000F (T-AFA-M); 联想/Lenovo DE6000H (T-HYB-M-CAP); 联想/Lenovo DE600S (T-JBOD-60); 联想/Lenovo DE6400F (T-AFA-M) 等 11 台 |
| NetApp 邻近型号但无法从型号/系列稳定解析出档位与代数，保留原模板 | 7 | NetApp/NetApp E1600 (T-HYB-M); NetApp/NetApp E280 (T-JBOD-24); NetApp/NetApp E540 (T-JBOD-24); NetApp/NetApp E6600 (T-HYB-M); NetApp/NetApp DE1600 (T-JBOD-60) 等 7 台 |
| IBM DS 编号不能可靠对应本次 E 系列档位/代数规则，故保留原模板 | 4 | 国际商业机器/IBM DS3512 (T-HYB-M); 国际商业机器/IBM DS3524 (T-HYB-M); 国际商业机器/IBM DS3950 (T-HYB-M); 国际商业机器/IBM DS3500 (T-HYB-E) |
| EF300/EF600 等较新 NVMe 全闪与 EF550/560/570 的 SAS 代数不能可靠对应，保留原模板 | 2 | NetApp/NetApp EF600 (T-AFA-M); NetApp/NetApp EF300 (T-AFA-M) |

## 4. 统计

- 扫描活跃设备：3412
- 命中分档规则（含已在目标模板上、无需再改）：30
- 实际改挂：30
- 未改挂（规则未命中）：3382

新模板默认 BOM 依据已核实硬件（控制器档、缓存条数封顶近似、托盘 SAS 代、主机接口卡当量）；
缓存低于现有最小 32GB 条时用 1 条封顶，不新造更小颗粒，不用原整机价反推。


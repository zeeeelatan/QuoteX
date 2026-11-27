"""步骤二：四库联动补录主流大型机（19）、整机柜（9）、数据库一体机（18），共 46 台（2026-11-26）。

同步写入：
- server_device（定价库）
- device_inventory（设备库）
- lenovo_framework_models（报价匹配与别名）
- device_spec_product / device_spec_field（基础规格字段）

全部归属对应独立类别（大型机 / 整机柜 / 数据库一体机），在步骤三专属定价模型建立前
由引擎统一标示「需人工定价（专属定价模型待建）」。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/add_mainframe_rack_appliances_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.lenovo_framework import normalize_alias  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 大型机与整机柜步骤二补录"

IBM = "国际商业机器/IBM"
INSPUR = "浪潮/Inspur"
XFUSION = "超聚变/XFusion"
HUAWEI = "华为/HUAWEI"
NVIDIA = "英伟达/Nvidia"
ORACLE = "甲骨文&SUN/ORACLE&SUN"

# (std_id, mfr, series, model, alias, mclass, inv_cat2, inv_cat3, u, release, tp, tp_note, definition, spec_fields)
RECORDS = [
    # ===== A. 大型机（IBM Z & LinuxONE，19 台） =====
    ("IBM-H0461", IBM, "IBM Z", "IBM z16 A01", "z16 A01；3931；3931-A01", "大型机", "主机设备", "大型机", 42.0, "2022", "否", "IBM Z 大型机强依赖原厂微码、授权与备件", "IBM z16 3931 多框旗舰大型机（1–4 框，Telum 处理器）",
     [("机器类型", "3931-A01"), ("形态", "多框大型机（1–4 框，19 英寸标准机柜）"), ("处理器", "IBM Telum（5.2GHz，最多 200 颗可配置核）"), ("内存上限", "最大 40TB RAIM 内存"), ("发布年份", "2022")]),
    ("IBM-H0462", IBM, "IBM Z", "IBM z16 A02", "z16 A02；3932；3932-A02", "大型机", "主机设备", "大型机", 42.0, "2023", "否", "IBM Z 大型机强依赖原厂微码、授权与备件", "IBM z16 3932 单框大型机（19 英寸单机柜，Telum 处理器）",
     [("机器类型", "3932-A02"), ("形态", "单框大型机（19 英寸单机柜）"), ("处理器", "IBM Telum（最多 68 颗可配置核）"), ("内存上限", "最大 16TB RAIM 内存"), ("发布年份", "2023")]),
    ("IBM-H0463", IBM, "IBM Z", "IBM z16 AGZ", "z16 AGZ；3932-AGZ", "大型机", "主机设备", "大型机", 16.0, "2023", "否", "IBM Z 大型机强依赖原厂微码、授权与备件", "IBM z16 3932 机架安装型大型机（Rack Mount，客户标准 19 寸机柜）",
     [("机器类型", "3932-AGZ"), ("形态", "机架安装型大型机（Rack Mount）"), ("处理器", "IBM Telum（最多 68 颗可配置核）"), ("内存上限", "最大 16TB RAIM 内存"), ("发布年份", "2023")]),
    ("IBM-H0464", IBM, "IBM Z", "IBM z15 T01", "z15 T01；8561；8561-T01", "大型机", "主机设备", "大型机", 42.0, "2019", "否", "IBM Z 大型机强依赖原厂微码、授权与备件", "IBM z15 8561 多框大型机（1–4 框）",
     [("机器类型", "8561-T01"), ("形态", "多框大型机（1–4 框）"), ("处理器", "IBM z15（5.2GHz，最多 190 颗可配置核）"), ("内存上限", "最大 40TB RAIM 内存"), ("发布年份", "2019")]),
    ("IBM-H0465", IBM, "IBM Z", "IBM z15 T02", "z15 T02；8562；8562-T02", "大型机", "主机设备", "大型机", 42.0, "2020", "否", "IBM Z 大型机强依赖原厂微码、授权与备件", "IBM z15 8562 单框大型机（19 英寸单机柜）",
     [("机器类型", "8562-T02"), ("形态", "单框大型机（19 英寸单机柜）"), ("处理器", "IBM z15（最多 65 颗可配置核）"), ("内存上限", "最大 16TB RAIM 内存"), ("发布年份", "2020")]),
    ("IBM-H0466", IBM, "IBM Z", "IBM z14 M01-M05", "z14；3906；IBM z14", "大型机", "主机设备", "大型机", 42.0, "2017", "有限制", "停产老代际 IBM Z，微码与授权仍受原厂限制", "IBM z14 3906 多框大型机（M01–M05）",
     [("机器类型", "3906（M01–M05）"), ("形态", "多框大型机"), ("处理器", "IBM z14（5.2GHz，最多 170 颗可配置核）"), ("内存上限", "最大 32TB RAIM 内存"), ("发布年份", "2017")]),
    ("IBM-H0467", IBM, "IBM Z", "IBM z14 ZR1", "z14 ZR1；3907；3907-ZR1", "大型机", "主机设备", "大型机", 42.0, "2018", "有限制", "停产老代际 IBM Z，微码与授权仍受原厂限制", "IBM z14 3907 单框大型机（19 英寸单机柜）",
     [("机器类型", "3907-ZR1"), ("形态", "单框大型机（19 英寸单机柜）"), ("处理器", "IBM z14（最多 30 颗可配置核）"), ("内存上限", "最大 8TB RAIM 内存"), ("发布年份", "2018")]),
    ("IBM-H0468", IBM, "IBM Z", "IBM z13", "z13；2964；IBM z13 2964", "大型机", "主机设备", "大型机", 42.0, "2015", "有限制", "停产老代际 IBM Z，微码与备件受原厂限制", "IBM z13 2964 多框大型机",
     [("机器类型", "2964"), ("形态", "多框大型机"), ("处理器", "IBM z13（5.0GHz，最多 141 颗可配置核）"), ("内存上限", "最大 10TB RAIM 内存"), ("发布年份", "2015")]),
    ("IBM-H0469", IBM, "IBM Z", "IBM z13s", "z13s；2965；IBM z13s 2965", "大型机", "主机设备", "大型机", 42.0, "2016", "有限制", "停产老代际 IBM Z，微码与备件受原厂限制", "IBM z13s 2965 单框大型机",
     [("机器类型", "2965"), ("形态", "单框大型机"), ("处理器", "IBM z13s（4.3GHz，最多 20 颗可配置核）"), ("内存上限", "最大 4TB RAIM 内存"), ("发布年份", "2016")]),
    ("IBM-H0470", IBM, "IBM Z", "IBM zEC12", "zEC12；2827；zEnterprise EC12", "大型机", "主机设备", "大型机", 42.0, "2012", "有限制", "停保老代际 IBM Z，备件依赖二手/专业三方", "IBM zEnterprise EC12（2827）多框大型机",
     [("机器类型", "2827"), ("形态", "多框大型机"), ("处理器", "IBM zEC12（5.5GHz，最多 101 颗可配置核）"), ("内存上限", "最大 3TB 内存"), ("发布年份", "2012")]),
    ("IBM-H0471", IBM, "IBM Z", "IBM zBC12", "zBC12；2828；zEnterprise BC12", "大型机", "主机设备", "大型机", 42.0, "2013", "有限制", "停保老代际 IBM Z，备件依赖二手/专业三方", "IBM zEnterprise BC12（2828）单框大型机",
     [("机器类型", "2828"), ("形态", "单框大型机"), ("处理器", "IBM zBC12（4.2GHz，最多 13 颗可配置核）"), ("内存上限", "最大 496GB 内存"), ("发布年份", "2013")]),
    ("IBM-H0472", IBM, "IBM Z", "IBM z196", "z196；2817；zEnterprise 196", "大型机", "主机设备", "大型机", 42.0, "2010", "有限制", "停保老代际 IBM Z，备件稀缺", "IBM zEnterprise 196（2817）多框大型机",
     [("机器类型", "2817"), ("形态", "多框大型机"), ("处理器", "IBM z196（5.2GHz，最多 80 颗可配置核）"), ("内存上限", "最大 3TB 内存"), ("发布年份", "2010")]),
    ("IBM-H0473", IBM, "IBM Z", "IBM z114", "z114；2818；zEnterprise 114", "大型机", "主机设备", "大型机", 42.0, "2011", "有限制", "停保老代际 IBM Z，备件稀缺", "IBM zEnterprise 114（2818）单框大型机",
     [("机器类型", "2818"), ("形态", "单框大型机"), ("处理器", "IBM z114（3.8GHz，最多 10 颗可配置核）"), ("内存上限", "最大 248GB 内存"), ("发布年份", "2011")]),
    ("IBM-H0474", IBM, "LinuxONE", "IBM LinuxONE Emperor 4", "LinuxONE Emperor 4；3931-LA1", "大型机", "主机设备", "大型机", 42.0, "2022", "否", "IBM LinuxONE 强依赖原厂微码与备件", "IBM LinuxONE Emperor 4（3931-LA1）多框 Linux 大型机",
     [("机器类型", "3931-LA1"), ("形态", "多框 Linux 大型机（1–4 框）"), ("处理器", "IBM Telum（最多 200 颗 IFL 核）"), ("内存上限", "最大 40TB 内存"), ("发布年份", "2022")]),
    ("IBM-H0475", IBM, "LinuxONE", "IBM LinuxONE Rockhopper 4", "LinuxONE Rockhopper 4；3932-LA2；3932-AGL", "大型机", "主机设备", "大型机", 42.0, "2023", "否", "IBM LinuxONE 强依赖原厂微码与备件", "IBM LinuxONE Rockhopper 4（3932-LA2/AGL）单框/机架 Linux 大型机",
     [("机器类型", "3932-LA2 / AGL"), ("形态", "单框或机架安装型 Linux 大型机"), ("处理器", "IBM Telum（最多 68 颗 IFL 核）"), ("内存上限", "最大 16TB 内存"), ("发布年份", "2023")]),
    ("IBM-H0476", IBM, "LinuxONE", "IBM LinuxONE III LT1", "LinuxONE III LT1；8561-LT1", "大型机", "主机设备", "大型机", 42.0, "2019", "否", "IBM LinuxONE 强依赖原厂微码与备件", "IBM LinuxONE III LT1（8561）多框 Linux 大型机",
     [("机器类型", "8561-LT1"), ("形态", "多框 Linux 大型机（1–4 框）"), ("处理器", "IBM z15 架构（最多 190 颗 IFL 核）"), ("内存上限", "最大 40TB 内存"), ("发布年份", "2019")]),
    ("IBM-H0477", IBM, "LinuxONE", "IBM LinuxONE III LT2", "LinuxONE III LT2；8562-LT2", "大型机", "主机设备", "大型机", 42.0, "2019", "否", "IBM LinuxONE 强依赖原厂微码与备件", "IBM LinuxONE III LT2（8562）单框 Linux 大型机",
     [("机器类型", "8562-LT2"), ("形态", "单框 Linux 大型机（19 英寸单机柜）"), ("处理器", "IBM z15 架构（最多 65 颗 IFL 核）"), ("内存上限", "最大 16TB 内存"), ("发布年份", "2019")]),
    ("IBM-H0478", IBM, "LinuxONE", "IBM LinuxONE Emperor II", "LinuxONE Emperor II；3906-LM1", "大型机", "主机设备", "大型机", 42.0, "2017", "有限制", "停产 IBM LinuxONE，微码与备件受原厂限制", "IBM LinuxONE Emperor II（3906）多框 Linux 大型机",
     [("机器类型", "3906-LM1"), ("形态", "多框 Linux 大型机"), ("处理器", "IBM z14 架构（最多 170 颗 IFL 核）"), ("内存上限", "最大 32TB 内存"), ("发布年份", "2017")]),
    ("IBM-H0479", IBM, "LinuxONE", "IBM LinuxONE Rockhopper II", "LinuxONE Rockhopper II；3907-LR1", "大型机", "主机设备", "大型机", 42.0, "2018", "有限制", "停产 IBM LinuxONE，微码与备件受原厂限制", "IBM LinuxONE Rockhopper II（3907）单框 Linux 大型机",
     [("机器类型", "3907-LR1"), ("形态", "单框 Linux 大型机（19 英寸单机柜）"), ("处理器", "IBM z14 架构（最多 30 颗 IFL 核）"), ("内存上限", "最大 8TB 内存"), ("发布年份", "2018")]),

    # ===== B. 整机柜（9 台） =====
    ("INSP-H0390", INSPUR, "SR-AI", "SR-AI 整机柜", "SR-AI；浪潮SR-AI；SR-AI整机柜", "整机柜", "主机设备", "整机柜", 42.0, "2018", "待核", None, "浪潮 SR-AI 人工智能整机柜服务器（集中供电散热，配套 SN5160M4/M5 头节点与 GX4/SN3410G4 GPU Box）",
     [("形态", "42U 整机柜（集中供电、集中散热、统一管理）"), ("配套计算节点", "SN5160M4 / SN5160M5 等头节点"), ("配套加速扩展", "GX4（4卡）/ SN3410G4（16卡）GPU Box"), ("发布年份", "2018")]),
    ("INSP-H0391", INSPUR, "SR", "SR4.5", "浪潮 SR4.5；SR4.5整机柜", "整机柜", "主机设备", "整机柜", 42.0, "2017", "待核", None, "浪潮天蝎标准 SR4.5 通用整机柜服务器（42U 集中供电散热）",
     [("形态", "42U 天蝎标准整机柜"), ("节点支持", "支持多达 16~32 个半宽/全宽计算或存储节点"), ("供电散热", "集中供电电源框 + 背部风扇墙"), ("发布年份", "2017")]),
    ("INSP-H0392", INSPUR, "ORS", "ORS3000S G2", "浪潮 ORS3000S G2", "整机柜", "主机设备", "整机柜", 42.0, "2022", "待核", None, "浪潮新一代 ORS3000S G2 液冷/风冷整机柜服务器（开放计算架构）",
     [("形态", "42U 开放计算整机柜（支持风冷/冷板液冷）"), ("供电散热", "集中供电 + 盲插液冷/风冷散热"), ("发布年份", "2022")]),
    ("XFUS-H0033", XFUSION, "FusionPoD", "FusionPoD for AI", "超聚变 FusionPoD for AI；FusionPoD液冷整机柜", "整机柜", "主机设备", "整机柜", 42.0, "2023", "有限制", "液冷整机柜与高密 AI 节点关键件依赖原厂", "超聚变 FusionPoD for AI 42U 整机柜液冷 AI 服务器（支持高密多卡 GPU 节点）",
     [("形态", "42U 整机柜液冷 AI 服务器"), ("散热方式", "全液冷冷板式（电、网、液三总线盲插）"), ("发布年份", "2023")]),
    ("HUAW-H0210", HUAWEI, "Atlas 900", "Atlas 900 A2 PoD", "Atlas 900 A2；昇腾 Atlas 900 A2 PoD", "整机柜", "主机设备", "整机柜", 47.0, "2023", "有限制", "昇腾 910B 整机柜集群关键部件与软件栈依赖原厂", "华为 Atlas 900 A2 PoD（基于昇腾 910B 的液冷 AI 集群整机柜）",
     [("形态", "47U 液冷 AI 集群整机柜"), ("核心算力", "鲲鹏 920 + 昇腾 910B 训练模组集群"), ("发布年份", "2023")]),
    ("HUAW-H0211", HUAWEI, "CloudMatrix", "CloudMatrix 384", "昇腾 CloudMatrix 384；CM384", "整机柜", "主机设备", "整机柜", 47.0, "2025", "否", "超节点全光互联整机柜集群强依赖原厂软硬件", "华为昇腾 CloudMatrix 384 超节点整机柜集群（384 颗昇腾 NPU 全互联）",
     [("形态", "多机柜液冷超节点集群（12 计算柜 + 4 总线柜）"), ("核心算力", "384 颗昇腾 NPU + 192 颗鲲鹏 CPU 全对等互联"), ("发布年份", "2025")]),
    ("NVID-H0003", NVIDIA, "GB200", "GB200 NVL72", "NVIDIA GB200 NVL72；DGX GB200", "整机柜", "主机设备", "整机柜", 42.0, "2024", "否", "NVIDIA 全液冷 NVLink 整机柜强依赖原厂/ODM 服务", "NVIDIA GB200 NVL72 液冷机架级 AI 超级计算机（36 Grace CPU + 72 Blackwell GPU）",
     [("形态", "42U 全液冷整机柜（18 个计算托盘 + 9 个 NVLink 交换托盘）"), ("核心算力", "36 颗 NVIDIA Grace CPU + 72 颗 Blackwell B200 GPU"), ("互联", "第 5 代 NVLink 全互联（130TB/s 带宽）"), ("发布年份", "2024")]),
    ("NVID-H0004", NVIDIA, "GB300", "GB300 NVL72", "NVIDIA GB300 NVL72；Blackwell Ultra NVL72", "整机柜", "主机设备", "整机柜", 42.0, "2025", "否", "NVIDIA 全液冷 NVLink 整机柜强依赖原厂/ODM 服务", "NVIDIA GB300 NVL72 液冷机架级 AI 超级计算机（Blackwell Ultra 平台）",
     [("形态", "42U 全液冷整机柜"), ("核心算力", "36 颗 Grace CPU + 72 颗 Blackwell Ultra B300 GPU"), ("发布年份", "2025")]),
    ("NVID-H0005", NVIDIA, "DGX", "DGX SuperPOD", "NVIDIA DGX SuperPOD", "整机柜", "主机设备", "整机柜", 42.0, "2023", "否", "NVIDIA 多机柜 AI 超算集群依赖原厂服务", "NVIDIA DGX SuperPOD 交钥匙多机柜 AI 超级计算集群",
     [("形态", "多机柜交钥匙 AI 超算集群（含计算柜、网络柜、存储柜）"), ("互联", "Quantum InfiniBand / Spectrum-X 高速网络"), ("发布年份", "2023")]),

    # ===== C. 数据库一体机补齐（Oracle Exadata X9M-2 / X10M / X11M、ODA X9-2 + IBM Netezza，18 台） =====
    ("ORAC-A0069", ORACLE, "Exadata", "EXADATA X9M-2 1/8配置", "Exadata X9M-2 Eighth Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2021", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X9M-2（1/8 机柜配置，ICX 平台 + RoCE）",
     [("架构平台", "第三代 Intel 至强可扩展（Ice Lake）+ 100Gb RoCE"), ("配置规模", "1/8 机柜（2 台计算节点 + 3 台存储节点，半核激活）"), ("发布年份", "2021")]),
    ("ORAC-A0070", ORACLE, "Exadata", "EXADATA X9M-2 1/4配置", "Exadata X9M-2 Quarter Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2021", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X9M-2（1/4 机柜配置，ICX 平台 + RoCE）",
     [("架构平台", "第三代 Intel 至强可扩展（Ice Lake）+ 100Gb RoCE"), ("配置规模", "1/4 机柜（2 台计算节点 + 3 台存储节点）"), ("发布年份", "2021")]),
    ("ORAC-A0071", ORACLE, "Exadata", "EXADATA X9M-2 1/2配置", "Exadata X9M-2 Half Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2021", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X9M-2（1/2 机柜配置，ICX 平台 + RoCE）",
     [("架构平台", "第三代 Intel 至强可扩展（Ice Lake）+ 100Gb RoCE"), ("配置规模", "1/2 机柜（4 台计算节点 + 7 台存储节点）"), ("发布年份", "2021")]),
    ("ORAC-A0072", ORACLE, "Exadata", "EXADATA X9M-2 满配配置", "Exadata X9M-2 Full Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2021", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X9M-2（满配整机柜，ICX 平台 + RoCE）",
     [("架构平台", "第三代 Intel 至强可扩展（Ice Lake）+ 100Gb RoCE"), ("配置规模", "满配整机柜（8 台计算节点 + 14 台存储节点）"), ("发布年份", "2021")]),

    ("ORAC-A0073", ORACLE, "Exadata", "EXADATA X10M 1/8配置", "Exadata X10M Eighth Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2023", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X10M（1/8 机柜配置，AMD EPYC 9004 平台）",
     [("架构平台", "第四代 AMD EPYC 9004（Genoa）+ 100Gb RoCE"), ("配置规模", "1/8 机柜弹性配置（2 台 96 核×2 计算节点 + 3 台存储节点）"), ("发布年份", "2023")]),
    ("ORAC-A0074", ORACLE, "Exadata", "EXADATA X10M 1/4配置", "Exadata X10M Quarter Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2023", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X10M（1/4 机柜配置，AMD EPYC 9004 平台）",
     [("架构平台", "第四代 AMD EPYC 9004（Genoa）+ 100Gb RoCE"), ("配置规模", "1/4 机柜（2 台计算节点 + 3 台存储节点）"), ("发布年份", "2023")]),
    ("ORAC-A0075", ORACLE, "Exadata", "EXADATA X10M 1/2配置", "Exadata X10M Half Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2023", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X10M（1/2 机柜配置，AMD EPYC 9004 平台）",
     [("架构平台", "第四代 AMD EPYC 9004（Genoa）+ 100Gb RoCE"), ("配置规模", "1/2 机柜（4 台计算节点 + 7 台存储节点）"), ("发布年份", "2023")]),
    ("ORAC-A0076", ORACLE, "Exadata", "EXADATA X10M 满配配置", "Exadata X10M Full Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2023", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X10M（满配整机柜，AMD EPYC 9004 平台）",
     [("架构平台", "第四代 AMD EPYC 9004（Genoa）+ 100Gb RoCE"), ("配置规模", "满配整机柜（8 台计算节点 + 14 台存储节点）"), ("发布年份", "2023")]),

    ("ORAC-A0077", ORACLE, "Exadata", "EXADATA X11M 1/8配置", "Exadata X11M Eighth Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2025", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X11M（1/8 机柜配置，AMD EPYC 9005 平台）",
     [("架构平台", "第五代 AMD EPYC 9005（Turin）+ 100Gb RoCE"), ("配置规模", "1/8 机柜配置（2 台计算节点 + 3 台存储节点）"), ("发布年份", "2025")]),
    ("ORAC-A0078", ORACLE, "Exadata", "EXADATA X11M 1/4配置", "Exadata X11M Quarter Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2025", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X11M（1/4 机柜配置，AMD EPYC 9005 平台）",
     [("架构平台", "第五代 AMD EPYC 9005（Turin）+ 100Gb RoCE"), ("配置规模", "1/4 机柜（2 台计算节点 + 3 台存储节点）"), ("发布年份", "2025")]),
    ("ORAC-A0079", ORACLE, "Exadata", "EXADATA X11M 1/2配置", "Exadata X11M Half Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2025", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X11M（1/2 机柜配置，AMD EPYC 9005 平台）",
     [("架构平台", "第五代 AMD EPYC 9005（Turin）+ 100Gb RoCE"), ("配置规模", "1/2 机柜（4 台计算节点 + 7 台存储节点）"), ("发布年份", "2025")]),
    ("ORAC-A0080", ORACLE, "Exadata", "EXADATA X11M 满配配置", "Exadata X11M Full Rack", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2025", "有限制", "Oracle 工程系统含原厂数据库软件栈与 Exadata 存储软件", "Oracle Exadata Database Machine X11M（满配整机柜，AMD EPYC 9005 平台）",
     [("架构平台", "第五代 AMD EPYC 9005（Turin）+ 100Gb RoCE"), ("配置规模", "满配整机柜（8 台计算节点 + 14 台存储节点）"), ("发布年份", "2025")]),

    ("ORAC-A0081", ORACLE, "ODA", "Database Appliance X9-2S", "ODA X9-2S", "数据库一体机", "一体机设备", "数据库一体机", 2.0, "2021", "有限制", "Oracle 数据库一体机含原厂软件栈", "Oracle Database Appliance X9-2S（2U 单路 ICX 入门数据库一体机）",
     [("形态", "2U 单节点机架"), ("处理器", "1 颗 Intel Xeon Silver 4314（16 核）"), ("内存", "标配 256GB（可扩展至 1TB）"), ("发布年份", "2021")]),
    ("ORAC-A0082", ORACLE, "ODA", "Database Appliance X9-2L", "ODA X9-2L", "数据库一体机", "一体机设备", "数据库一体机", 2.0, "2021", "有限制", "Oracle 数据库一体机含原厂软件栈", "Oracle Database Appliance X9-2L（2U 双路 ICX 中端数据库一体机）",
     [("形态", "2U 单节点机架"), ("处理器", "2 颗 Intel Xeon Silver 4314（32 核）"), ("内存", "标配 256GB（可扩展至 2TB）"), ("发布年份", "2021")]),
    ("ORAC-A0083", ORACLE, "ODA", "Database Appliance X9-2-HA", "ODA X9-2-HA", "数据库一体机", "一体机设备", "数据库一体机", 6.0, "2021", "有限制", "Oracle 高可用数据库一体机含原厂软件栈", "Oracle Database Appliance X9-2-HA（双节点高可用数据库一体机 + 共享存储柜）",
     [("形态", "6U（2×2U 计算节点 + 2U 存储柜）"), ("处理器", "每节点 2 颗 Intel Xeon Gold 6342（共 4 颗 96 核）"), ("发布年份", "2021")]),

    ("IBM-H0480", IBM, "Netezza", "IBM Netezza Performance Server (NPS)", "Netezza NPS；IBM NPS；Netezza Cloud Pak", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2020", "有限制", "IBM 数据仓库一体机含原厂软件栈与专用加速硬件", "IBM Netezza Performance Server（NPS）新一代数据仓库一体机",
     [("形态", "超融合/整机柜数据仓库一体机"), ("定位", "企业级 MPP 数据仓库与分析一体机"), ("发布年份", "2020")]),
    ("IBM-H0481", IBM, "PureData", "IBM PureData System for Analytics N3001", "Netezza N3001；PureData N3001", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2014", "有限制", "IBM Netezza 数据仓库一体机含专用 FPGA 加速卡与原厂软件", "IBM PureData System for Analytics N3001（Netezza 数据仓库一体机）",
     [("形态", "42U 整机柜（1/4、1/2、满配等规模）"), ("定位", "MPP 数据仓库一体机（含 FPGA 加速）"), ("发布年份", "2014")]),
    ("IBM-H0482", IBM, "PureData", "IBM PureData System for Analytics N2002", "Netezza N2002；PureData N2002", "数据库一体机", "一体机设备", "数据库一体机", 42.0, "2013", "有限制", "IBM Netezza 数据仓库一体机含专用 FPGA 加速卡与原厂软件", "IBM PureData System for Analytics N2002（Netezza 数据仓库一体机）",
     [("形态", "42U 整机柜"), ("定位", "MPP 数据仓库一体机（含 FPGA 加速）"), ("发布年份", "2013")]),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        max_seq = db.query(func.max(ServerDevice.seq_no)).scalar() or 0
        ins_sd = ins_inv = ins_fm = ins_sp = 0

        for (
            std_id, mfr, series, model, alias, mclass,
            inv_cat2, inv_cat3, u_val, rel_date, tp, tp_note, definition, spec_fields
        ) in RECORDS:
            # 1. DeviceSpecProduct
            sp = db.query(DeviceSpecProduct).filter_by(manufacturer=mfr, model=model).first()
            if sp is None:
                sp = DeviceSpecProduct(
                    batch="manual-20261126",
                    source="manual",
                    manufacturer=mfr,
                    series=series,
                    model=model,
                    device_category="主机",
                    collection_result="已提取",
                    collect_date="2026-11-26",
                    field_count=len(spec_fields),
                    channel_note=TAG,
                )
                db.add(sp)
                db.flush()
                for idx, (fn, fv) in enumerate(spec_fields, start=1):
                    db.add(DeviceSpecField(product_id=sp.id, field_name=fn, field_value=fv, sort_order=idx))
                ins_sp += 1

            # 2. DeviceInventory
            inv = db.query(DeviceInventory).filter(
                DeviceInventory.manufacturer == mfr,
                DeviceInventory.model_number == model,
            ).first()
            if inv is None:
                db.add(DeviceInventory(
                    manufacturer=mfr,
                    manufacturer_name=mfr,
                    device_series=series,
                    model_number=model,
                    business_scenario="数据中心",
                    primary_category="硬件",
                    secondary_category=inv_cat2,
                    tertiary_category=inv_cat3,
                    rack_height_u=int(u_val) if u_val else None,
                    remarks=definition,
                ))
                ins_inv += 1

            # 3. LenovoFrameworkModel (quote matching)
            fm_cat = "服务器"
            fm = db.query(LenovoFrameworkModel).filter_by(brand=mfr, model=model, device_category=fm_cat).first()
            if fm is None:
                alias_list = []
                for raw in [model] + [a.strip() for a in alias.replace(";", "；").split("；") if a.strip()]:
                    k = normalize_alias(raw)
                    if k and k not in alias_list:
                        alias_list.append(k)
                db.add(LenovoFrameworkModel(
                    brand=mfr,
                    model=model,
                    device_category=fm_cat,
                    aliases=alias_list,
                    source="manual_20261126",
                ))
                ins_fm += 1

            # 4. ServerDevice
            sd = db.query(ServerDevice).filter(
                (ServerDevice.standard_id == std_id)
                | ((ServerDevice.manufacturer == mfr) & (ServerDevice.model == model))
            ).first()
            if sd is None:
                max_seq += 1
                db.add(ServerDevice(
                    seq_no=max_seq,
                    standard_id=std_id,
                    manufacturer=mfr,
                    series=series,
                    model=model,
                    alias=alias,
                    scenario="数据中心",
                    category_1="硬件",
                    category_2=inv_cat2,
                    category_3=inv_cat3,
                    machine_class=mclass,
                    template_id=None,
                    rack_units=u_val,
                    verify_status="人工核实",
                    correction_note=f"{TAG}：补录主流{mclass}型号，专属定价模型待建",
                    original_remark=mclass,
                    machine_type=mclass,
                    release_date=rel_date,
                    date_basis="官方发布年份",
                    third_party=tp,
                    third_party_note=tp_note,
                    official_definition=definition,
                    spec_product_id=sp.id,
                    spec_match_method="人工核对",
                ))
                ins_sd += 1

        db.flush()
        ctx = build_context(db)
        # verify all 46 compute cleanly as PENDING_MODEL
        for rec in RECORDS:
            sd = db.query(ServerDevice).filter_by(standard_id=rec[0]).first()
            res = ctx.compute_device(sd)
            if "专属定价模型待建" not in (res.get("price_basis") or ""):
                raise SystemExit(f"{rec[0]} {rec[3]} price_basis 异常: {res.get('price_basis')}")

        print(
            f"步骤二补录（46 台：大型机 19 + 整机柜 9 + 数据库一体机 18）："
            f"新增定价库 {ins_sd}、设备库 {ins_inv}、报价匹配 {ins_fm}、规格库 {ins_sp}"
        )
        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()

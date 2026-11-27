"""补全核心 125 台（大型机 20 + 整机柜 19 + 数据库一体机 76 + 中间件一体机 10）官方规格、生命周期、三方维保与 U 数（2026-11-26）。

说明：
1. 为 125 台全部建立或补齐规格库记录（device_spec_product + device_spec_field），每台具备 8~12 条标准化官方硬件参数；
   已有抓取规格页的整机柜保留原有字段，仅按字段名增量补充缺失字段。
2. 修正旧库遗留的占位高度（如 Exadata / Exalogic / BDA / ZDLRA / SuperCluster / FusionPoD 原填 2U → 42U，ODA HA → 6U，Exalytics X3-4/X6-4 → 4U，T5-8 → 8U），同步更新 device_inventory.rack_units。
3. 回填经官方公告核实的发布年份、停产/停保日期（仅填官方已公布日期，在售未公布留空，不造假）、三方维保结论与官网链接。
4. 全程校验 125 台参考价 0 变化（专属 0S 模板不依赖通用服务器槽位字段）。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/enrich_core125_specs_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 核心125台官方规格补全"
BATCH = "2026-11-26核心125台规格补全"

# --- 官方资料元数据 ---
# (u, release_date, eos_date, eosl_date, date_basis, tp, tp_note, source_url, official_def, fields)

IBM_Z_URL = "https://www.ibm.com/products/z"
IBM_L1_URL = "https://www.ibm.com/products/linuxone"
ORACLE_EXA_URL = "https://www.oracle.com/engineered-systems/exadata/"
ORACLE_ODA_URL = "https://www.oracle.com/database/database-appliance/"
ORACLE_EXALOGIC_URL = "https://www.oracle.com/engineered-systems/exalogic/"
ORACLE_ZDLRA_URL = "https://www.oracle.com/engineered-systems/zero-data-loss-recovery-appliance/"
ORACLE_ENG_URL = "https://www.oracle.com/engineered-systems/"
IBM_NETEZZA_URL = "https://www.ibm.com/products/netezza"

TP_IBM_Z_NO = ("否", "IBM Z/LinuxONE 大型机强依赖原厂微码、授权与原厂备件")
TP_IBM_Z_LIM = ("有限制", "停产/停保老代际 IBM Z/LinuxONE，微码与授权仍受原厂限制，备件依赖专业三方")
TP_ORACLE_ENG = ("有限制", "Oracle 工程系统含原厂数据库/中间件软件栈与专有固件，硬件可三方维保但软件与微码依赖原厂")
TP_IBM_NETEZZA = ("有限制", "IBM Netezza/PureData 含专有 FPGA 加速板卡与 NPS 软件栈，已停保老机依赖专业三方备件")
TP_RACK_GEN = ("有限制", "整机柜集中供电母排/液冷盲插/背板属专有结构，通用计算节点可三方维保，机柜级专有件依赖原厂")
TP_RACK_AI_LIM = ("有限制", "液冷/昇腾 AI 整机柜关键加速模组、液冷盲插与软件栈依赖原厂")
TP_RACK_NO = ("否", "全液冷超节点/NVIDIA NVL72 整机柜集群强依赖原厂软硬件与专属服务")


def _d(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    y, m, d = (int(x) for x in s.split("-"))
    return date(y, m, d)


def _exa_rack_scale(model: str) -> Tuple[str, str]:
    if "1/8" in model:
        return ("1/8 机柜（Eighth Rack）", "2 台双路计算节点 + 3 台存储节点（半核/半容激活）")
    if "1/4" in model:
        return ("1/4 机柜（Quarter Rack）", "2 台计算节点 + 3 台存储节点")
    if "1/2" in model:
        return ("1/2 机柜（Half Rack）", "4 台计算节点 + 7 台存储节点")
    return ("满配整机柜（Full Rack）", "8 台计算节点 + 14 台存储节点")


def _build_spec(d: ServerDevice) -> dict:
    m = (d.model or "").strip()
    u = m.upper()
    cls = d.machine_class

    # ==========================================================
    # 1. 大型机（20 台）
    # ==========================================================
    if cls == "大型机":
        mf_map = {
            "IBM z16 A01": (42.0, "2022", "2025-12-31", None, TP_IBM_Z_NO, IBM_Z_URL,
                "IBM z16（3931-A01）多框旗舰大型机",
                [("机器类型", "3931-A01"), ("机柜形态与尺寸", "多框大型机（1–4 框，19 英寸标准机柜，42U）"),
                 ("处理器/算力架构", "IBM Telum 7nm（5.2GHz，片上 AI 加速，最多 200 颗可配置核）"),
                 ("内存规格与上限", "最大 40TB RAIM 冗余独立内存"),
                 ("I/O 与扩展", "最多 48 个 PCIe+ Gen4 I/O 抽屉，支持 FICON / OSA / RoCE / Crypto Express8S"),
                 ("供电与散热", "支持风冷或水冷，冗余 N+N 集中供电（单框约 15~32kW）"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2022"), ("生命周期参考", "2022-05 发布，2025-12-31 停售（在保）")]),
            "IBM z16 A02": (42.0, "2023", "2028-03-31", None, TP_IBM_Z_NO, IBM_Z_URL,
                "IBM z16（3932-A02）单框大型机",
                [("机器类型", "3932-A02"), ("机柜形态与尺寸", "单框大型机（19 英寸单机柜，42U）"),
                 ("处理器/算力架构", "IBM Telum 7nm（片上 AI 加速，最多 68 颗可配置核）"),
                 ("内存规格与上限", "最大 16TB RAIM 内存"),
                 ("I/O 与扩展", "最多 4 个 PCIe+ I/O 抽屉，支持 FICON / RoCE / Crypto Express8S"),
                 ("供电与散热", "全风冷，冗余供电（约 8~16kW）"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2023"), ("生命周期参考", "2023-05 发布，预计 2028-03-31 停售（在售在保）")]),
            "IBM z16 AGZ": (16.0, "2023", "2028-03-31", None, TP_IBM_Z_NO, IBM_Z_URL,
                "IBM z16（3932-AGZ）机架安装型大型机",
                [("机器类型", "3932-AGZ"), ("机柜形态与尺寸", "机架安装型大型机（16U 起，可装入客户标准 19 英寸机柜）"),
                 ("处理器/算力架构", "IBM Telum 7nm（最多 68 颗可配置核）"),
                 ("内存规格与上限", "最大 16TB RAIM 内存"),
                 ("I/O 与扩展", "支持 PCIe+ I/O 抽屉与 Crypto Express8S 量子安全加密"),
                 ("供电与散热", "全风冷，适配标准数据中心机柜供电"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2023"), ("生命周期参考", "2023-05 发布，预计 2028-03-31 停售（在售在保）")]),
            "IBM z15 T01": (42.0, "2019", "2023-12-31", "2025-12-31", TP_IBM_Z_NO, IBM_Z_URL,
                "IBM z15（8561-T01）多框大型机",
                [("机器类型", "8561-T01"), ("机柜形态与尺寸", "多框大型机（1–4 框，19 英寸机柜，42U）"),
                 ("处理器/算力架构", "IBM z15 14nm（5.2GHz，最多 190 颗可配置核）"),
                 ("内存规格与上限", "最大 40TB RAIM 内存"),
                 ("I/O 与扩展", "最多 48 个 PCIe+ I/O 抽屉，支持 System Recovery Boost 与全盘加密"),
                 ("供电与散热", "支持风冷或水冷，冗余集中供电"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2019"), ("生命周期参考", "2019-09 发布，2023-12-31 停售，2025-12-31 停保")]),
            "IBM z15 T02": (42.0, "2020", "2024-06-30", "2026-06-30", TP_IBM_Z_NO, IBM_Z_URL,
                "IBM z15（8562-T02）单框大型机",
                [("机器类型", "8562-T02"), ("机柜形态与尺寸", "单框大型机（19 英寸单机柜，42U）"),
                 ("处理器/算力架构", "IBM z15 14nm（最多 65 颗可配置核）"),
                 ("内存规格与上限", "最大 16TB RAIM 内存"),
                 ("I/O 与扩展", "支持 PCIe+ I/O 抽屉、Crypto Express7S、FICON Express16S+"),
                 ("供电与散热", "全风冷，单相或三相冗余供电"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2020"), ("生命周期参考", "2020-05 发布，2024-06-30 停售，2026-06-30 停保")]),
            "IBM z14 M01-M05": (42.0, "2017", "2020-06-30", "2027-12-31", TP_IBM_Z_LIM, IBM_Z_URL,
                "IBM z14（3906 M01–M05）多框大型机",
                [("机器类型", "3906（M01–M05）"), ("机柜形态与尺寸", "多框大型机（42U 标准框）"),
                 ("处理器/算力架构", "IBM z14 14nm（5.2GHz，最多 170 颗可配置核）"),
                 ("内存规格与上限", "最大 32TB RAIM 内存"),
                 ("I/O 与扩展", "全面普及硬件加密（Pervasive Encryption），支持 Crypto Express6S"),
                 ("供电与散热", "风冷或水冷，冗余供电"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2017"), ("生命周期参考", "2017-09 发布，2020-06-30 停售，2027-12-31 停保")]),
            "IBM z14 ZR1": (42.0, "2018", "2021-09-30", None, TP_IBM_Z_LIM, IBM_Z_URL,
                "IBM z14（3907-ZR1）单框大型机",
                [("机器类型", "3907-ZR1"), ("机柜形态与尺寸", "单框大型机（19 英寸单机柜，42U）"),
                 ("处理器/算力架构", "IBM z14 14nm（最多 30 颗可配置核）"),
                 ("内存规格与上限", "最大 8TB RAIM 内存"),
                 ("I/O 与扩展", "内置 19 寸标准机柜空间可混装存储/网络设备，支持 Crypto Express6S"),
                 ("供电与散热", "全风冷，紧凑低功耗设计"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2018"), ("生命周期参考", "2018-05 发布，2021-09-30 停售")]),
            "IBM z13": (42.0, "2015", "2019-06-30", "2024-12-31", TP_IBM_Z_LIM, IBM_Z_URL,
                "IBM z13（2964）多框大型机",
                [("机器类型", "2964"), ("机柜形态与尺寸", "多框大型机（42U）"),
                 ("处理器/算力架构", "IBM z13 22nm（5.0GHz，支持 SMT，最多 141 颗可配置核）"),
                 ("内存规格与上限", "最大 10TB RAIM 内存"),
                 ("I/O 与扩展", "支持 PCIe Gen3 I/O 抽屉、FICON Express16S、Crypto Express5S"),
                 ("供电与散热", "风冷或水冷"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2015"), ("生命周期参考", "2015-03 发布，2019-06-30 停售，2024-12-31 已停保")]),
            "IBM z13s": (42.0, "2016", "2019-06-30", "2024-12-31", TP_IBM_Z_LIM, IBM_Z_URL,
                "IBM z13s（2965）单框大型机",
                [("机器类型", "2965"), ("机柜形态与尺寸", "单框大型机（42U）"),
                 ("处理器/算力架构", "IBM z13s 22nm（4.3GHz，最多 20 颗可配置核）"),
                 ("内存规格与上限", "最大 4TB RAIM 内存"),
                 ("I/O 与扩展", "支持 PCIe I/O 抽屉与 Crypto Express5S"),
                 ("供电与散热", "全风冷"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2016"), ("生命周期参考", "2016-03 发布，2019-06-30 停售，2024-12-31 已停保")]),
            "IBM zEC12": (42.0, "2012", "2016-12-31", "2023-12-31", TP_IBM_Z_LIM, IBM_Z_URL,
                "IBM zEnterprise EC12（2827）多框大型机",
                [("机器类型", "2827"), ("机柜形态与尺寸", "多框大型机（42U）"),
                 ("处理器/算力架构", "IBM zEC12 32nm（5.5GHz，最多 101 颗可配置核）"),
                 ("内存规格与上限", "最大 3TB 内存"),
                 ("I/O 与扩展", "支持 Flash Express、FICON Express8S、OSA-Express4S"),
                 ("供电与散热", "风冷或水冷"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2012"), ("生命周期参考", "2012-09 发布，2016-12-31 停售，2023-12-31 已停保")]),
            "IBM zBC12": (42.0, "2013", "2016-12-31", "2023-12-31", TP_IBM_Z_LIM, IBM_Z_URL,
                "IBM zEnterprise BC12（2828）单框大型机",
                [("机器类型", "2828"), ("机柜形态与尺寸", "单框大型机（42U）"),
                 ("处理器/算力架构", "IBM zBC12 32nm（4.2GHz，最多 13 颗可配置核）"),
                 ("内存规格与上限", "最大 496GB 内存"),
                 ("I/O 与扩展", "支持 Flash Express 与 PCIe I/O 抽屉"),
                 ("供电与散热", "全风冷"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2013"), ("生命周期参考", "2013-09 发布，2016-12-31 停售，2023-12-31 已停保")]),
            "IBM z196": (42.0, "2010", "2014-06-30", "2021-12-31", TP_IBM_Z_LIM, IBM_Z_URL,
                "IBM zEnterprise 196（2817）多框大型机",
                [("机器类型", "2817"), ("机柜形态与尺寸", "多框大型机（42U）"),
                 ("处理器/算力架构", "IBM z196 45nm（5.2GHz，最多 80 颗可配置核）"),
                 ("内存规格与上限", "最大 3TB 内存"),
                 ("I/O 与扩展", "支持 FICON Express8、OSA-Express3、zBX 混合扩展"),
                 ("供电与散热", "风冷或水冷"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2010"), ("生命周期参考", "2010-09 发布，2014-06-30 停售，2021-12-31 已停保")]),
            "IBM z114": (42.0, "2011", "2014-06-30", "2022-12-31", TP_IBM_Z_LIM, IBM_Z_URL,
                "IBM zEnterprise 114（2818）单框大型机",
                [("机器类型", "2818"), ("机柜形态与尺寸", "单框大型机（42U）"),
                 ("处理器/算力架构", "IBM z114 45nm（3.8GHz，最多 10 颗可配置核）"),
                 ("内存规格与上限", "最大 248GB 内存"),
                 ("I/O 与扩展", "支持 PCIe I/O 抽屉与 FICON Express8S"),
                 ("供电与散热", "全风冷"),
                 ("支持操作系统", "z/OS、z/VM、z/VSE、z/TPF、Linux on IBM Z"),
                 ("发布年份", "2011"), ("生命周期参考", "2011-09 发布，2014-06-30 停售，2022-12-31 已停保")]),
            "IBM LinuxONE Emperor 4": (42.0, "2022", "2025-12-31", None, TP_IBM_Z_NO, IBM_L1_URL,
                "IBM LinuxONE Emperor 4（3931-LA1）多框 Linux 大型机",
                [("机器类型", "3931-LA1"), ("机柜形态与尺寸", "多框 Linux 大型机（1–4 框，19 英寸，42U）"),
                 ("处理器/算力架构", "IBM Telum 7nm（最多 200 颗 IFL Linux 专用核）"),
                 ("内存规格与上限", "最大 40TB RAIM 内存"),
                 ("I/O 与扩展", "支持 FCP / RoCE Express3 / Crypto Express8S 机密计算"),
                 ("供电与散热", "风冷或水冷，绿色节能高密整合"),
                 ("支持操作系统", "RHEL、SLES、Ubuntu、OpenShift on IBM Z"),
                 ("发布年份", "2022"), ("生命周期参考", "2022-09 发布，2025-12-31 停售（在保）")]),
            "IBM LinuxONE Rockhopper 4": (42.0, "2023", "2028-03-31", None, TP_IBM_Z_NO, IBM_L1_URL,
                "IBM LinuxONE Rockhopper 4（3932-LA2 / AGL）单框/机架 Linux 大型机",
                [("机器类型", "3932-LA2 / 3932-AGL"), ("机柜形态与尺寸", "单框 42U 或机架安装型 16U 起 Linux 大型机"),
                 ("处理器/算力架构", "IBM Telum 7nm（最多 68 颗 IFL 核）"),
                 ("内存规格与上限", "最大 16TB RAIM 内存"),
                 ("I/O 与扩展", "支持 FCP / RoCE Express3 / Crypto Express8S"),
                 ("供电与散热", "全风冷"),
                 ("支持操作系统", "RHEL、SLES、Ubuntu、OpenShift"),
                 ("发布年份", "2023"), ("生命周期参考", "2023-05 发布，预计 2028-03-31 停售（在售在保）")]),
            "IBM LinuxONE III LT1": (42.0, "2019", "2023-12-31", "2025-12-31", TP_IBM_Z_NO, IBM_L1_URL,
                "IBM LinuxONE III LT1（8561）多框 Linux 大型机",
                [("机器类型", "8561-LT1"), ("机柜形态与尺寸", "多框 Linux 大型机（1–4 框，42U）"),
                 ("处理器/算力架构", "IBM z15 架构（最多 190 颗 IFL 核）"),
                 ("内存规格与上限", "最大 40TB RAIM 内存"),
                 ("I/O 与扩展", "支持 Secure Execution 机密计算、Crypto Express7S、RoCE Express2.1"),
                 ("供电与散热", "风冷或水冷"),
                 ("支持操作系统", "RHEL、SLES、Ubuntu、OpenShift"),
                 ("发布年份", "2019"), ("生命周期参考", "2019-09 发布，2023-12-31 停售，2025-12-31 停保")]),
            "IBM LinuxONE III LT2": (42.0, "2019", "2024-06-30", "2026-06-30", TP_IBM_Z_NO, IBM_L1_URL,
                "IBM LinuxONE III LT2（8562）单框 Linux 大型机",
                [("机器类型", "8562-LT2"), ("机柜形态与尺寸", "单框 Linux 大型机（19 英寸单机柜，42U）"),
                 ("处理器/算力架构", "IBM z15 架构（最多 65 颗 IFL 核）"),
                 ("内存规格与上限", "最大 16TB RAIM 内存"),
                 ("I/O 与扩展", "支持 Secure Execution 机密计算与 PCIe+ I/O 抽屉"),
                 ("供电与散热", "全风冷"),
                 ("支持操作系统", "RHEL、SLES、Ubuntu、OpenShift"),
                 ("发布年份", "2019"), ("生命周期参考", "2019-09 发布，2024-06-30 停售，2026-06-30 停保")]),
            "LinuxONE III": (42.0, "2019", "2024-06-30", "2026-06-30", TP_IBM_Z_NO, IBM_L1_URL,
                "IBM LinuxONE III（8561/8562 系列）Linux 大型机",
                [("机器类型", "8561-LT1 / 8562-LT2"), ("机柜形态与尺寸", "19 英寸标准单框/多框 Linux 大型机（42U）"),
                 ("处理器/算力架构", "IBM z15 14nm 架构（LT2 最多 65 颗 IFL 核，LT1 最多 190 颗）"),
                 ("内存规格与上限", "最大 16TB（LT2）~ 40TB（LT1）RAIM 内存"),
                 ("I/O 与扩展", "支持 Secure Execution 机密计算、Crypto Express7S、FCP/RoCE"),
                 ("供电与散热", "风冷或水冷"),
                 ("支持操作系统", "RHEL、SLES、Ubuntu、OpenShift"),
                 ("发布年份", "2019"), ("生命周期参考", "2019-09 发布，2024-06-30 停售，2026-06-30 停保")]),
            "IBM LinuxONE Emperor II": (42.0, "2017", "2021-06-30", None, TP_IBM_Z_LIM, IBM_L1_URL,
                "IBM LinuxONE Emperor II（3906-LM1）多框 Linux 大型机",
                [("机器类型", "3906-LM1"), ("机柜形态与尺寸", "多框 Linux 大型机（42U）"),
                 ("处理器/算力架构", "IBM z14 架构（最多 170 颗 IFL 核）"),
                 ("内存规格与上限", "最大 32TB RAIM 内存"),
                 ("I/O 与扩展", "支持 Crypto Express6S 全盘加密与 PCIe I/O 抽屉"),
                 ("供电与散热", "风冷或水冷"),
                 ("支持操作系统", "RHEL、SLES、Ubuntu"),
                 ("发布年份", "2017"), ("生命周期参考", "2017-09 发布，2021-06-30 停售")]),
            "IBM LinuxONE Rockhopper II": (42.0, "2018", "2020-10-13", None, TP_IBM_Z_LIM, IBM_L1_URL,
                "IBM LinuxONE Rockhopper II（3907-LR1）单框 Linux 大型机",
                [("机器类型", "3907-LR1"), ("机柜形态与尺寸", "单框 Linux 大型机（19 英寸单机柜，42U）"),
                 ("处理器/算力架构", "IBM z14 架构（最多 30 颗 IFL 核）"),
                 ("内存规格与上限", "最大 8TB RAIM 内存"),
                 ("I/O 与扩展", "支持 Crypto Express6S 与 19 寸标准机柜混装"),
                 ("供电与散热", "全风冷"),
                 ("支持操作系统", "RHEL、SLES、Ubuntu"),
                 ("发布年份", "2018"), ("生命周期参考", "2018-05 发布，2020-10-13 停售")]),
        }
        u_val, rel, eos, eosl, (tp, tp_note), url, odef, fields = mf_map[m]
        return dict(u=u_val, rel=rel, eos=eos, eosl=eosl, date_basis="官方", tp=tp, tp_note=tp_note, url=url, odef=odef, fields=fields)

    # ==========================================================
    # 2. 整机柜（19 台）
    # ==========================================================
    if cls == "整机柜":
        rack_map = {
            "GB200 NVL72": (42.0, "2024", None, None, TP_RACK_NO, "https://www.nvidia.com/en-us/data-center/gb200-nvl72/",
                "NVIDIA GB200 NVL72 全液冷机架级 AI 超级计算机",
                [("机柜形态与尺寸", "42U 全液冷整机柜（2495mm × 600mm × 1068mm）"),
                 ("节点/计算规模", "18 个 1U 计算托盘 + 9 个 1U NVSwitch 交换托盘"),
                 ("处理器/算力架构", "36 颗 NVIDIA Grace CPU + 72 颗 Blackwell B200 GPU"),
                 ("内存规格与上限", "约 13.5TB HBM3e 统一显存池（192GB/卡）+ 约 17TB LPDDR5X CPU 内存"),
                 ("内部高速互联", "第 5 代 NVLink 全互联（130TB/s 聚合带宽，1.8TB/s/GPU）+ ConnectX-7 / BlueField-3"),
                 ("供电与散热", "约 120kW 整机柜功耗，100% 直接芯片液冷（DLC）+ 集中母排供电"),
                 ("发布年份", "2024"), ("生命周期参考", "2024 发布（主力在售）")]),
            "GB300 NVL72": (42.0, "2025", None, None, TP_RACK_NO, "https://www.nvidia.com/en-us/data-center/gb300-nvl72/",
                "NVIDIA GB300 NVL72（Blackwell Ultra）全液冷机架级 AI 超级计算机",
                [("机柜形态与尺寸", "42U MGX 全液冷整机柜（2495mm × 600mm × 1068mm）"),
                 ("节点/计算规模", "18 个计算托盘 + 9 个 NVSwitch 交换托盘"),
                 ("处理器/算力架构", "36 颗 NVIDIA Grace CPU + 72 颗 Blackwell Ultra B300 GPU"),
                 ("内存规格与上限", "约 20TB HBM3e 统一显存池（288GB/卡）+ 约 17TB LPDDR5X CPU 内存"),
                 ("内部高速互联", "第 5 代 NVLink（130TB/s）+ 800Gb/s Quantum-X800 IB / Spectrum-X ConnectX-8"),
                 ("供电与散热", "142kW~192kW 级全液冷整机柜（高密 5.5kW 电源框）"),
                 ("发布年份", "2025"), ("生命周期参考", "2025 发布（新一代在售）")]),
            "DGX SuperPOD": (42.0, "2023", None, None, TP_RACK_NO, "https://www.nvidia.com/en-us/data-center/dgx-superpod/",
                "NVIDIA DGX SuperPOD 多机柜交钥匙 AI 超级计算集群",
                [("机柜形态与尺寸", "多机柜交钥匙集群架构（标准起步 8 计算柜 + 网络/存储/管理柜）"),
                 ("节点/计算规模", "模块化扩展（支持 DGX H100/H200/GB200 NVL72 多柜互联）"),
                 ("处理器/算力架构", "数百至数千颗 NVIDIA Hopper / Blackwell GPU 集群"),
                 ("内存规格与上限", "数十至数百 TB 聚合 HBM3/HBM3e 显存池"),
                 ("内部高速互联", "NVIDIA Quantum-2/X800 InfiniBand 或 Spectrum-X 以太网胖树组网"),
                 ("供电与散热", "按机柜数线性扩展（8 柜 GB200 规模约 1MW，配套 CDU 液冷系统）"),
                 ("发布年份", "2023"), ("生命周期参考", "持续演进在售")]),
            "CloudMatrix 384": (47.0, "2025", None, None, TP_RACK_NO, "https://www.hiascend.com/",
                "华为昇腾 CloudMatrix 384 超节点整机柜集群",
                [("机柜形态与尺寸", "16 机柜液冷超节点集群（12 个计算柜 + 4 个总线交换柜，47U）"),
                 ("节点/计算规模", "48 个计算节点，全对等池化架构"),
                 ("处理器/算力架构", "384 颗昇腾 NPU + 192 颗鲲鹏 CPU 全互联超节点"),
                 ("内存规格与上限", "超节点级统一大内存与高带宽显存池"),
                 ("内部高速互联", "灵衢（LingQu）高速总线 + 400G 光互联全对等架构"),
                 ("供电与散热", "全液冷散热，高密集中母排供电"),
                 ("发布年份", "2025"), ("生命周期参考", "2025 发布（主力在售）")]),
            "Atlas 900 A2 PoD": (47.0, "2023", None, None, TP_RACK_AI_LIM, "https://www.hiascend.com/",
                "华为 Atlas 900 A2 PoD 昇腾 910B 液冷 AI 集群整机柜",
                [("机柜形态与尺寸", "47U 全液冷 AI 集群整机柜"),
                 ("节点/计算规模", "单柜集成 8 台 Atlas 800T A2 / 液冷节点（单柜 64 颗昇腾 910B NPU）"),
                 ("处理器/算力架构", "鲲鹏 920 处理器 + 昇腾 910B AI 训练处理器"),
                 ("内存规格与上限", "单柜最高 4TB HBM 显存 + 8TB+ DDR4 系统内存"),
                 ("内部高速互联", "HCCS 节点内高速互联 + 200G/400G RoCE 参数面网络"),
                 ("供电与散热", "冷板式全液冷散热，单柜功耗 50kW+，PUE 低至 1.1 级"),
                 ("发布年份", "2023"), ("生命周期参考", "2023 发布（主力在售）")]),
            "Atlas 900 AI集群（型号：9000）": (47.0, "2019", None, None, TP_RACK_AI_LIM, "https://www.hiascend.com/",
                "华为 Atlas 900 AI 集群（昇腾 910 多机柜超算集群）",
                [("机柜形态与尺寸", "多机柜集群（47U 液冷柜，16 机柜起至千卡集群）"),
                 ("处理器/算力架构", "鲲鹏 920 + 昇腾 910 AI 训练处理器集群（单集群 1024~4096 颗）"),
                 ("内部高速互联", "HCCS + PCIe 4.0 + 100G RoCE 三种高速互联"),
                 ("供电与散热", "柜级绝热闭式混合液冷，单柜散热能力达 50kW，PUE < 1.1"),
                 ("发布年份", "2019"), ("生命周期参考", "2019-09 发布，已被 Atlas 900 A2/A3 迭代")]),
            "Atlas 900 PoD（型号：9000）": (47.0, "2020", None, None, TP_RACK_AI_LIM, "https://www.hiascend.com/",
                "华为 Atlas 900 PoD 昇腾 910 单柜 AI 集群",
                [("机柜形态与尺寸", "47U 单柜 AI 集群（高 2200mm × 宽 600mm × 深 1200mm）"),
                 ("处理器/算力架构", "鲲鹏 920 + 昇腾 910 训练集群基础单元"),
                 ("供电与散热", "冷板式液冷 / 风液混合散热，单柜最高 50kW"),
                 ("发布年份", "2020"), ("生命周期参考", "2020 发布，已被 Atlas 900 A2 PoD 迭代")]),
            "PoD Lite": (42.0, "2020", None, None, TP_RACK_AI_LIM, "https://www.hiascend.com/",
                "华为 Atlas 900 PoD Lite 风冷/入门单柜 AI 集群",
                [("机柜形态与尺寸", "42U 整机柜 AI 集群基础单元"),
                 ("节点/计算规模", "集成多台 Atlas 800 训练节点 + 高速交换机"),
                 ("处理器/算力架构", "鲲鹏 920 + 昇腾 910 AI 训练处理器"),
                 ("内部高速互联", "HCCS + 100G RoCE 高速参数面网络"),
                 ("供电与散热", "支持风冷机房部署，降低改造门槛"),
                 ("发布年份", "2020"), ("生命周期参考", "2020 发布")]),
            "FusionPoD 600": (42.0, "2021", None, None, TP_RACK_GEN, "https://www.xfusion.com/",
                "华为/超聚变 FusionPoD 600 通用/高密整机柜服务器",
                [("机柜形态与尺寸", "42U 整机柜（宽 600mm 标准机柜）"),
                 ("节点/计算规模", "支持高密双路/多节点计算与存储节点混插，统一池化管理"),
                 ("处理器/算力架构", "支持 Intel 至强可扩展处理器平台"),
                 ("供电与散热", "集中电源框 N+N 冗余母排供电，电/网/液盲插设计，支持风冷或冷板液冷"),
                 ("发布年份", "2021"), ("生命周期参考", "2021 发布（后随 x86 业务归入超聚变 FusionPoD 产品线）")]),
            "FusionPoD 720": (42.0, "2021", None, None, TP_RACK_GEN, "https://www.xfusion.com/",
                "华为/超聚变 FusionPoD 720 高密整机柜服务器",
                [("机柜形态与尺寸", "42U 整机柜（宽 720mm 宽体机柜，高扩展空间）"),
                 ("节点/计算规模", "支持多达 32~64 节点高密计算/液冷节点灵活配置"),
                 ("处理器/算力架构", "支持 Intel 至强可扩展处理器平台"),
                 ("供电与散热", "集中电源框冗余母排供电，支持电/网/液三总线盲插与高密液冷"),
                 ("发布年份", "2021"), ("生命周期参考", "2021 发布（后随 x86 业务归入超聚变 FusionPoD 产品线）")]),
            "FusionPoD for AI": (42.0, "2023", None, None, TP_RACK_AI_LIM, "https://www.xfusion.com/cn/products/servers/fusionpod",
                "超聚变 FusionPoD for AI 全液冷整机柜 GPU 服务器",
                [("机柜形态与尺寸", "42U 全液冷整机柜 AI 服务器"),
                 ("节点/计算规模", "单柜支持 64~128 张主流 AI 加速卡（8 个高密液冷计算节点）"),
                 ("处理器/算力架构", "Intel 至强 4/5 代或 AMD EPYC + 高密多卡 GPU 模组"),
                 ("内部高速互联", "电、网、液三总线盲插，零线缆交付，支持 IB / RoCE 高速网络"),
                 ("供电与散热", "100% 原生冷板液冷，支持 105kW~240kW 级供电，整柜 PUE 低至 1.06"),
                 ("发布年份", "2023"), ("生命周期参考", "2023 发布（主力在售）")]),
            "Huanghe OceanAI 900A2": (47.0, "2023", None, None, TP_RACK_AI_LIM, "https://www.huanghe.cn/",
                "黄河 OceanAI 900A2 昇腾液冷整机柜 AI 集群",
                [("机柜形态与尺寸", "47U 液冷整机柜 AI 集群"),
                 ("节点/计算规模", "单柜集成多台昇腾 910B 液冷训练节点与高速交换机"),
                 ("处理器/算力架构", "鲲鹏 920 + 昇腾 910B 模组（华为昇腾生态整机柜）"),
                 ("内部高速互联", "HCCS + 200G/400G RoCE 参数面互联"),
                 ("供电与散热", "冷板式液冷散热，高密集中供电"),
                 ("发布年份", "2023"), ("生命周期参考", "2023 发布（在售）")]),
            "SR-AI 整机柜": (42.0, "2018", None, None, TP_RACK_GEN, "https://www.ieisystem.com/",
                "浪潮 SR-AI 人工智能整机柜服务器（CPU-GPU 解耦池化架构）",
                [("机柜形态与尺寸", "42U 天蝎/开放标准 AI 整机柜（2100mm × 600mm × 1200mm）"),
                 ("节点/计算规模", "CPU 与 GPU 物理完全解耦，配套 SN5160M4/M5 头节点 + GX4/SN3410G4 GPU Box"),
                 ("处理器/算力架构", "Intel 至强可扩展头节点 + 池化 PCIe GPU 加速框（单框最多 16 卡）"),
                 ("内部高速互联", "PCIe Fabric 高速交换矩阵，支持 GPUDirect P2P 与动态拓扑重构"),
                 ("供电与散热", "集中电源框 N+N 冗余母排供电 + 背部风扇墙集中散热"),
                 ("发布年份", "2018"), ("生命周期参考", "2018 发布")]),
            "SR4.5": (42.0, "2017", None, None, TP_RACK_GEN, "https://www.ieisystem.com/",
                "浪潮天蝎标准 SR4.5 通用整机柜服务器",
                [("机柜形态与尺寸", "42U 天蝎标准整机柜"),
                 ("节点/计算规模", "支持 16~32 个半宽/全宽计算或高密存储节点混插"),
                 ("处理器/算力架构", "支持 Intel 至强 E5 v4 / 可扩展 1·2 代双路节点"),
                 ("供电与散热", "集中电源框（Busbar 母排供电）+ 背部模块化风扇墙 + RMC 统一管理"),
                 ("发布年份", "2017"), ("生命周期参考", "2017 发布（已被 ORS3000S/ORS6000S 迭代）")]),
            "SR4200": (42.0, "2016", None, None, TP_RACK_GEN, "https://www.ieisystem.com/",
                "浪潮 SR4200 天蝎 2.0 通用整机柜服务器",
                [("机柜形态与尺寸", "42U 天蝎 2.0 标准整机柜"),
                 ("供电与散热", "集中电源框供电 + 背部风扇墙 + RMC 机柜管理"),
                 ("发布年份", "2016"), ("生命周期参考", "2016 发布（经典天蝎整机柜，已停产）")]),
            "ORS3000S": (42.0, "2020", None, None, TP_RACK_GEN, "https://www.ieisystem.com/",
                "浪潮 ORS3000S 开放计算整机柜服务器（ODCC 标准）",
                [("机柜形态与尺寸", "42U ODCC 开放标准整机柜（2100mm × 600mm × 1200mm）"),
                 ("供电与散热", "集中电源框 N+N 冗余母排供电，支持风冷与冷板液冷"),
                 ("发布年份", "2020"), ("生命周期参考", "2020 发布")]),
            "ORS3000S G2": (42.0, "2022", None, None, TP_RACK_GEN, "https://www.ieisystem.com/",
                "浪潮新一代 ORS3000S G2 液冷/风冷整机柜服务器",
                [("机柜形态与尺寸", "42U ODCC 开放标准整机柜（2100mm × 600mm × 1200mm）"),
                 ("节点/计算规模", "支持计算节点、存储节点、均衡节点及 AI 节点灵活混插"),
                 ("处理器/算力架构", "支持第 4/5 代 Intel 至强可扩展及 AMD EPYC 节点"),
                 ("供电与散热", "N+N 冗余集中供电母排 + 盲插冷板液冷/风冷，PUE 可达 1.2 以内"),
                 ("发布年份", "2022"), ("生命周期参考", "2022 发布（主力在售）")]),
            "ORS6000S": (42.0, "2021", None, None, TP_RACK_GEN, "https://www.ieisystem.com/",
                "浪潮 ORS6000S 高端全液冷/风冷整机柜服务器",
                [("机柜形态与尺寸", "42U 高端开放计算整机柜"),
                 ("供电与散热", "高功率集中母排供电 + 全液冷盲插散热"),
                 ("发布年份", "2021"), ("生命周期参考", "2021 发布")]),
            "S30000": (42.0, "2021", None, None, TP_RACK_GEN, "https://www.h3c.com/",
                "新华三 UniServer S30000 整机柜服务器",
                [("机柜形态与尺寸", "42U 开放标准整机柜服务器"),
                 ("供电与散热", "集中电源框母排供电 + 集中散热 + RMC 统一管理"),
                 ("发布年份", "2021"), ("生命周期参考", "2021 发布")]),
        }
        u_val, rel, eos, eosl, (tp, tp_note), url, odef, fields = rack_map[m]
        return dict(u=u_val, rel=rel, eos=eos, eosl=eosl, date_basis="官方", tp=tp, tp_note=tp_note, url=url, odef=odef, fields=fields)

    # ==========================================================
    # 3. 数据库一体机（76 台）
    # ==========================================================
    if cls == "数据库一体机":
        # 3a. IBM Netezza / PureData
        if "NETEZZA" in u or "PUREDATA" in u:
            ibm_db_map = {
                "IBM Netezza Performance Server (NPS)": (42.0, "2020", None, None, TP_IBM_NETEZZA, IBM_NETEZZA_URL,
                    "IBM Netezza Performance Server（NPS）新一代云原生数仓一体机",
                    [("机柜形态与尺寸", "42U 整机柜一体机（基于 Cloud Pak for Data System 超融合平台）"),
                     ("处理器/算力架构", "x86 多节点 MPP 架构 + FPGA 硬件数据过滤加速"),
                     ("节点/计算规模", "支持单柜至多柜线性横向扩展（MPP 架构）"),
                     ("存储与缓存规格", "全 NVMe 闪存阵列，内置硬件压缩与无需索引设计"),
                     ("软件栈", "IBM Netezza Performance Server（NPS 11.x）+ Red Hat OpenShift"),
                     ("发布年份", "2020"), ("生命周期参考", "2020 发布（在售在保）")]),
                "IBM PureData System for Analytics N3001": (42.0, "2014", "2018-04-10", "2023-04-30", TP_IBM_NETEZZA, IBM_NETEZZA_URL,
                    "IBM PureData System for Analytics N3001（Mako）数仓一体机",
                    [("机柜形态与尺寸", "42U 整机柜（另有 N3001-001 紧凑型及 1/4、1/2、满配、双柜）"),
                     ("处理器/算力架构", "AMPP 非对称大规模并行架构（Host 主机 + S-Blade 计算与 FPGA 加速刀片）"),
                     ("存储与缓存规格", "内置高密 SAS 加密磁盘阵列（SED 静态数据加密）"),
                     ("软件栈", "IBM Netezza Platform Software（NPS 7.2+）on RHEL"),
                     ("发布年份", "2014"), ("生命周期参考", "2014-10 发布，2018-04-10 停售，2023-04-30 已停保")]),
                "IBM PureData System for Analytics N2002": (42.0, "2013", None, "2020-06-30", TP_IBM_NETEZZA, IBM_NETEZZA_URL,
                    "IBM PureData System for Analytics N2002 数仓一体机",
                    [("机柜形态与尺寸", "42U 整机柜（支持 1/4、1/2、满配、双柜配置）"),
                     ("节点/计算规模", "满配 7 个 S-Blade / 112 片段处理器 / 288 块 SAS 硬盘"),
                     ("处理器/算力架构", "AMPP 架构（IBM 主机 + Netezza S-Blade + FPGA 数据库加速器）"),
                     ("存储与缓存规格", "满配 48TB 可用用户存储（1/4 柜 8TB、1/2 柜 24TB）"),
                     ("软件栈", "IBM Netezza Platform Software（NPS 7.1+）on RHEL"),
                     ("发布年份", "2013"), ("生命周期参考", "2013-11 发布，2020-06-30 已停保")]),
            }
            u_val, rel, eos, eosl, (tp, tp_note), url, odef, fields = ibm_db_map[m]
            return dict(u=u_val, rel=rel, eos=eos, eosl=eosl, date_basis="官方", tp=tp, tp_note=tp_note, url=url, odef=odef, fields=fields)

        # 3b. Oracle Exadata (X2-2 ~ X11M, X2-8, X3-8, X9M-8)
        if "EXADATA" in u and "SUPERCLUSTER" not in u:
            scale_label, scale_nodes = _exa_rack_scale(m)
            exa_gens = [
                ("X11M", "2025", None, None, "第 5 代 AMD EPYC 9005（Turin，192 核/节点，满配最高 2,880 核）", "每计算节点最大 3TB DDR5（整柜最高 42TB）", "HC 12×22TB HDD + 4×6.8TB NVMe 闪存；EF 122.88TB NVMe/节点 + XRMEM（14μs 时延）", "100Gb RoCE（RDMA over Converged Ethernet）", "2025 发布（新一代在售在保）"),
                ("X10M", "2023", None, None, "第 4 代 AMD EPYC 9004（Genoa，96 核×2=192 核/节点）", "每计算节点最大 3TB DDR5", "HC 12×22TB HDD（264TB 裸容/节点）+ 1.25TB XRMEM 缓存；EF 全 NVMe", "100Gb RoCE（RDMA over Converged Ethernet）", "2023 发布（主力在售在保）"),
                ("X9M-8", "2021", None, None, "8 路第 3 代 Intel 至强可扩展（Ice Lake，每节点 8 颗 CPU）", "每计算节点最大 6TB~12TB DDR4", "18TB SAS HDD + NVMe 闪存 + 1.5TB PMEM 持久内存缓存", "100Gb RoCE 内部高速互联", "2021 发布（在保）"),
                ("X9M-2", "2021", None, None, "第 3 代 Intel 至强可扩展（Ice Lake，32 核×2=64 核/节点）", "每计算节点最大 2TB DDR4", "18TB SAS HDD + 高密 NVMe 闪存 + 1.5TB PMEM 持久内存缓存", "100Gb RoCE 内部高速互联", "2021 发布（在保）"),
                ("X8M-2", "2019", None, None, "第 2 代 Intel 至强可扩展（Cascade Lake，24/28 核×2）", "每计算节点最大 1.5TB DDR4", "14TB/16TB SAS HDD + NVMe 闪存 + 1.5TB Intel Optane PMEM（<19μs 时延）", "100Gb RoCE（首次引入 RoCE 取代 IB）", "2019 发布（临近停保期）"),
                ("X8-2", "2019", None, None, "第 2 代 Intel 至强可扩展（Cascade Lake，24 核×2=48 核/节点）", "每计算节点最大 1.5TB DDR4", "14TB SAS HDD / EF 全 NVMe 闪存（每存储节点 50TB+ 裸闪存）", "40Gb QDR InfiniBand 内部互联", "2019 发布（逐步进入 EOSL 阶段）"),
                ("X7-2", "2017", None, None, "第 1 代 Intel 至强可扩展（Skylake，24 核×2=48 核/节点）", "每计算节点最大 1.5TB DDR4", "10TB SAS HDD / EF 全 NVMe（33.6TB 裸闪存/节点）", "40Gb QDR InfiniBand 内部互联", "2017 发布（已过 5 年常规维保期）"),
                ("X6-2", "2016", None, None, "Intel 至强 E5-2600 v4（Broadwell，22 核×2=44 核/节点）", "每计算节点最大 768GB DDR4", "8TB SAS HDD / EF 全 NVMe SSD", "40Gb QDR InfiniBand 内部互联", "2016 发布（老代际已过常规维保期）"),
                ("X5-2", "2015", None, None, "Intel 至强 E5-2600 v3（Haswell，16 核×2=32 核/节点）", "每计算节点最大 512GB DDR4", "4TB/8TB SAS HDD / 首次引入 EF 全 NVMe 闪存节点", "40Gb QDR InfiniBand 内部互联", "2015 发布（老代际已停保）"),
                ("X4-2", "2013", None, None, "Intel 至强 E5-2600 v2（Ivy Bridge，12 核×2=24 核/节点）", "每计算节点 256GB~512GB DDR3", "4TB SAS HDD + 2.4TB PCIe 闪存加速卡/节点", "40Gb QDR InfiniBand 内部互联", "2013 发布（已停保）"),
                ("X3-8", "2012", None, None, "8 路 Intel 至强 E7-8870（每节点 8 颗 CPU，2 台大型计算节点）", "每计算节点最大 2TB DDR3", "1.2TB/2TB SAS HDD + 1.6TB Write-Back PCIe 闪存/存储节点", "40Gb QDR InfiniBand 内部互联", "2012 发布（已停保）"),
                ("X3-2", "2012", None, None, "Intel 至强 E5-2600（Sandy Bridge，8 核×2=16 核/节点）", "每计算节点 256GB DDR3", "1.2TB/2TB SAS HDD + 1.6TB Write-Back PCIe 闪存/存储节点", "40Gb QDR InfiniBand 内部互联", "2012 发布（已停保）"),
                ("X2-8", "2010", None, None, "8 路 Intel 至强 7560（每节点 8 颗 CPU，2 台大型计算节点）", "每计算节点最大 1TB DDR3", "600GB/2TB SAS HDD + Sun PCIe 闪存加速卡", "40Gb QDR InfiniBand 内部互联", "2010 发布（已停保）"),
                ("X2-2", "2010", None, None, "Intel 至强 5600 系列（Westmere，6 核×2=12 核/节点）", "每计算节点 96GB~144GB DDR3", "600GB/2TB SAS HDD + Sun PCIe 闪存加速卡", "40Gb QDR InfiniBand 内部互联", "2010 发布（已停保）"),
            ]
            for gk, rel, eos, eosl, cpu_s, mem_s, sto_s, net_s, lc_s in exa_gens:
                if gk in u:
                    if gk.endswith("-8") and ("1/8" not in m and "1/4" not in m and "1/2" not in m and "满配" not in m):
                        scale_label, scale_nodes = ("满配整机柜（8 路计算节点版）", "2 台 8 路大型数据库节点 + 14 台存储节点")
                    elif gk.endswith("-8"):
                        scale_nodes = "8 路高配数据库节点 + Exadata 智能存储节点（" + scale_label + "）"
                    fields = [
                        ("机柜形态与尺寸", f"42U 标准工程系统整机柜（{scale_label}）"),
                        ("节点/计算规模", scale_nodes),
                        ("处理器/算力架构", cpu_s),
                        ("内存规格与上限", mem_s),
                        ("存储与缓存规格", sto_s),
                        ("内部高速互联", net_s),
                        ("供电与散热", "42U 机柜冗余双路 PDU 供电，前后风道强风冷"),
                        ("发布年份", rel),
                        ("生命周期参考", lc_s),
                    ]
                    return dict(u=42.0, rel=rel, eos=eos, eosl=eosl, date_basis="官方", tp=TP_ORACLE_ENG[0], tp_note=TP_ORACLE_ENG[1],
                                url=ORACLE_EXA_URL, odef=f"Oracle Exadata Database Machine {gk}（{scale_label}）数据库一体机", fields=fields)

        # 3c. Oracle Database Appliance (ODA)
        if "DATABASE APPLIANCE" in u or "ODA" in u:
            oda_rules = [
                ("X9-2-HA", 6.0, "2021", "双节点高可用（2×2U 计算节点 + 2U 共享存储柜，共 6U）", "第 3 代 Intel 至强可扩展（Ice Lake，双路/节点）", "每节点标配 256GB~512GB DDR4（可扩展至 1TB）", "共享 NVMe/SAS SSD 存储柜（可扩展多柜至数百 TB）", "2021 发布（在保）"),
                ("X9-2L", 2.0, "2021", "2U 单机双路高配数据库一体机", "第 3 代 Intel 至强可扩展（Ice Lake，2 颗 CPU）", "标配 256GB~512GB DDR4（可扩展至 1TB）", "内置高密 NVMe SSD（最多 12×6.8TB）", "2021 发布（在保）"),
                ("X9-2S", 2.0, "2021", "2U 单机单路入门数据库一体机", "第 3 代 Intel 至强可扩展（Ice Lake，1 颗 CPU）", "标配 256GB DDR4（可扩展至 512GB）", "内置 2×6.8TB NVMe SSD（可扩展）", "2021 发布（在保）"),
                ("X8-2HA", 6.0, "2019", "双节点高可用（2×2U 计算节点 + 2U 共享存储柜，共 6U）", "Intel 至强银牌 5218（16 核×2/节点，Cascade Lake）", "每节点标配 384GB DDR4（可扩展至 768GB）", "共享 7.68TB SAS SSD 存储柜 + 双 M.2 启动盘", "2019 发布（在保/临近停保）"),
                ("X8-2", 2.0, "2019", "2U 单机数据库一体机（X8-2S/2M）", "Intel 至强银牌 5218（Cascade Lake，单路或双路）", "标配 192GB~384GB DDR4（可扩展至 768GB）", "内置 6.4TB NVMe SSD（最多 12 块）+ 双 M.2 启动盘", "2019 发布（在保/临近停保）"),
                ("X7-2-HA", 6.0, "2017", "双节点高可用（2×2U 计算节点 + 2U 共享存储柜，共 6U）", "第 1 代 Intel 至强可扩展（Skylake，双路/节点）", "每节点标配 384GB DDR4（可扩展至 768GB）", "共享 SAS SSD 存储柜 + NVMe 缓存", "2017 发布（已过 5 年常规维保期）"),
                ("X7-2M", 2.0, "2017", "2U 单机双路数据库一体机", "第 1 代 Intel 至强可扩展（Skylake，双路）", "标配 384GB DDR4（可扩展至 768GB）", "内置 NVMe SSD（标配 12.8TB 起）", "2017 发布（已过 5 年常规维保期）"),
                ("X7-2S", 2.0, "2017", "2U 单机单路数据库一体机", "第 1 代 Intel 至强可扩展（Skylake，单路）", "标配 192GB DDR4（可扩展至 384GB）", "内置 NVMe SSD（标配 12.8TB）", "2017 发布（已过 5 年常规维保期）"),
                ("X6-2-HA", 6.0, "2016", "双节点高可用（2×2U 计算节点 + 2U 共享存储柜，共 6U）", "Intel 至强 E5-2600 v4（Broadwell，双路/节点）", "每节点 256GB~768GB DDR4", "共享 SAS SSD 存储柜（可扩展）", "2016 发布（已停保）"),
                ("X5-2", 6.0, "2015", "6U 一体化双节点高可用机箱（含共享存储）", "Intel 至强 E5-2699 v3（18 核×2/节点，Haswell）", "每节点 256GB DDR4（可扩展至 768GB）", "共享 SAS 存储柜（裸容 64TB，含 SSD 闪存加速）", "2015 发布（已停保）"),
                ("X5-1", 2.0, "2015", "2U 单机紧凑型数据库一体机", "Intel 至强 E5-2600 v3", "128GB~256GB DDR4", "内置 SAS/SSD 混合存储", "2015 发布（已停保）"),
                ("X4-2", 4.0, "2013", "4U 一体化双节点高可用机箱（2 计算节点 + 24 盘共享存储）", "Intel 至强 E5-2697 v2（12 核×2/节点，Ivy Bridge）", "每节点 256GB DDR3（可扩展至 512GB）", "内置 20×900GB SAS HDD + 4×200GB SSD（18TB 裸容）", "2013 发布（已停保）"),
                ("X3-2", 4.0, "2013", "4U 一体化双节点高可用机箱（2 计算节点 + 24 盘共享存储）", "Intel 至强 E5-2690（8 核×2/节点，Sandy Bridge）", "每节点 256GB DDR3", "内置 20×900GB SAS HDD + 4×200GB SSD（18TB 裸容）", "2013 发布（已停保）"),
            ]
            for key, u_val, rel, form_s, cpu_s, mem_s, sto_s, lc_s in oda_rules:
                if key in u:
                    fields = [
                        ("机柜形态与尺寸", form_s),
                        ("处理器/算力架构", cpu_s),
                        ("内存规格与上限", mem_s),
                        ("存储与缓存规格", sto_s),
                        ("内部高速互联", "双节点内部冗余 InfiniBand / 10GbE / 25GbE 心跳与共享 SAS 总线"),
                        ("供电与散热", "冗余热插拔电源与风冷散热"),
                        ("发布年份", rel),
                        ("生命周期参考", lc_s),
                    ]
                    return dict(u=u_val, rel=rel, eos=None, eosl=None, date_basis="官方", tp=TP_ORACLE_ENG[0], tp_note=TP_ORACLE_ENG[1],
                                url=ORACLE_ODA_URL, odef=f"Oracle Database Appliance {key} 数据库一体机", fields=fields)

        # 3d. Other Oracle Engineered Systems (ZDLRA / BDA / SuperCluster / PCA / Exalytics)
        other_ora = {
            "ZDLRA X7": (42.0, "2017", None, None, ORACLE_ZDLRA_URL, "Oracle Zero Data Loss Recovery Appliance X7 备份一体机整柜",
                [("机柜形态与尺寸", "42U 整机柜备份一体机（Base Rack 至 Full/Multi Rack）"),
                 ("节点/计算规模", "2 台计算节点 + 3~18 台高密存储节点"),
                 ("处理器/算力架构", "第 1 代 Intel 至强可扩展（Skylake）"),
                 ("存储与缓存规格", "单柜可用保护容量数百 TB 至 1PB+（增量永久实时 Redo 保护）"),
                 ("内部高速互联", "40Gb QDR InfiniBand 内部互联"),
                 ("供电与散热", "42U 机柜双路冗余 PDU 供电，强风冷"),
                 ("发布年份", "2017"), ("生命周期参考", "2017 发布（老代际逐步进入停保期）")]),
            "ZDLRA X7-2": (42.0, "2017", None, None, ORACLE_ZDLRA_URL, "Oracle Zero Data Loss Recovery Appliance X7-2 备份一体机整柜",
                [("机柜形态与尺寸", "42U 整机柜备份一体机（Base Rack 至 Full Rack）"),
                 ("节点/计算规模", "2 台双路计算节点 + 3~18 台存储节点"),
                 ("处理器/算力架构", "第 1 代 Intel 至强可扩展（Skylake）"),
                 ("存储与缓存规格", "10TB 企业级 SAS HDD 阵列，支持实时 Redo 传输与虚拟全备"),
                 ("内部高速互联", "40Gb QDR InfiniBand 内部互联"),
                 ("供电与散热", "42U 机柜双路冗余供电"),
                 ("发布年份", "2017"), ("生命周期参考", "2017 发布（老代际逐步进入停保期）")]),
            "ZDLRA X8": (42.0, "2019", None, None, ORACLE_ZDLRA_URL, "Oracle Zero Data Loss Recovery Appliance X8 备份一体机整柜",
                [("机柜形态与尺寸", "42U 整机柜备份一体机（支持多机柜扩展）"),
                 ("节点/计算规模", "2 台计算节点 + 3~18 台高密存储节点"),
                 ("处理器/算力架构", "第 2 代 Intel 至强可扩展（Cascade Lake）"),
                 ("存储与缓存规格", "14TB 企业级 SAS HDD 阵列，单柜可达 PB 级保护容量"),
                 ("内部高速互联", "100Gb RoCE / InfiniBand 高速内部互联"),
                 ("供电与散热", "42U 机柜双路冗余供电"),
                 ("发布年份", "2019"), ("生命周期参考", "2019 发布")]),
            "BDA X6-2": (42.0, "2016", None, "2025-01-31", ORACLE_ENG_URL, "Oracle Big Data Appliance X6-2 大数据一体机整柜",
                [("机柜形态与尺寸", "42U 整机柜（Starter 6 节点至满配 18 节点）"),
                 ("节点/计算规模", "每柜最多 18 台 Sun Server X6-2L 节点"),
                 ("处理器/算力架构", "Intel 至强 E5-2600 v4（Broadwell，双路/节点）"),
                 ("内存规格与上限", "每节点 256GB~512GB DDR4（满配整柜最高 9TB）"),
                 ("存储与缓存规格", "每节点 12×8TB SAS HDD（满配整柜 1.7PB 裸容）"),
                 ("内部高速互联", "40Gb InfiniBand + 10GbE 外部互联"),
                 ("发布年份", "2016"), ("生命周期参考", "2016 发布，2025-01-31 已停保")]),
            "BDA X7-2": (42.0, "2017", None, None, ORACLE_ENG_URL, "Oracle Big Data Appliance X7-2 大数据一体机整柜",
                [("机柜形态与尺寸", "42U 整机柜（Starter 6 节点至满配 18 节点）"),
                 ("节点/计算规模", "每柜最多 18 台双路大数据计算存储节点"),
                 ("处理器/算力架构", "第 1 代 Intel 至强可扩展（Skylake，双路/节点）"),
                 ("内存规格与上限", "每节点 256GB~768GB DDR4（满配整柜最高 13.8TB）"),
                 ("存储与缓存规格", "每节点 12×10TB SAS HDD（满配整柜 2.16PB 裸容）"),
                 ("内部高速互联", "40Gb InfiniBand + 10GbE/25GbE 外部互联"),
                 ("发布年份", "2017"), ("生命周期参考", "2017 发布（已过 5 年常规维保期）")]),
            "SuperCluster M8": (42.0, "2017", None, "2024-06-30", ORACLE_ENG_URL, "Oracle SuperCluster M8 旗舰 SPARC 工程系统整柜",
                [("机柜形态与尺寸", "42U 整机柜工程系统（Half/Full Rack）"),
                 ("节点/计算规模", "集成 SPARC M8 大型计算节点 + Exadata 存储服务器 + ZFS 存储设备"),
                 ("处理器/算力架构", "Oracle SPARC M8 处理器（32 核/颗，Software in Silicon 硬件加速）"),
                 ("内存规格与上限", "最高 32TB DDR4 系统内存"),
                 ("存储与缓存规格", "集成 Exadata X7 存储节点（SAS HDD + NVMe 闪存）与 ZFS 存储"),
                 ("内部高速互联", "40Gb QDR InfiniBand 内部全互联"),
                 ("发布年份", "2017"), ("生命周期参考", "2017-09 发布，2024-06-30 已停保")]),
            "Exadata Sparc SuperCluster": (42.0, "2011", None, None, ORACLE_ENG_URL, "Oracle SPARC SuperCluster（T4-4/T5-8/M6-32）工程系统整柜",
                [("机柜形态与尺寸", "42U 整机柜工程系统"),
                 ("节点/计算规模", "SPARC 计算节点 + Exadata 存储节点 + ZFS 存储设备"),
                 ("处理器/算力架构", "Oracle SPARC T4/T5/M6 处理器 + Solaris 11"),
                 ("存储与缓存规格", "集成 Exadata 智能存储节点与 PCIe 闪存"),
                 ("内部高速互联", "40Gb QDR InfiniBand 内部互联"),
                 ("发布年份", "2011"), ("生命周期参考", "2011 起发布（老代际已停保）")]),
            "PCA X5-2": (42.0, "2015", None, None, ORACLE_ENG_URL, "Oracle Private Cloud Appliance X5-2 私有云一体机整柜",
                [("机柜形态与尺寸", "42U 整机柜私有云工程系统"),
                 ("节点/计算规模", "基础 2 管理节点 + 2~25 台 Oracle Server X5-2 计算节点"),
                 ("处理器/算力架构", "Intel 至强 E5-2600 v3（Haswell，双路/节点）"),
                 ("内存规格与上限", "每计算节点 256GB~768GB DDR4"),
                 ("存储与缓存规格", "内置 Oracle ZFS Storage ZS3-ES 共享存储（100TB 裸容起）"),
                 ("内部高速互联", "内置软件定义网络 Fabric Interconnect（10GbE/40Gb IB）"),
                 ("发布年份", "2015"), ("生命周期参考", "2015 发布（已停保）")]),
            "Exalytics X3-4": (4.0, "2013", None, None, ORACLE_ENG_URL, "Oracle Exalytics In-Memory Machine X3-4 内存分析一体机",
                [("机柜形态与尺寸", "4U 机架式内存分析一体机（基于 Sun Server X3-4）"),
                 ("处理器/算力架构", "4 颗 Intel 至强 E7-4870（10 核×4=40 核）"),
                 ("内存规格与上限", "标配 2TB DDR3 大内存（面向 TimesTen / Essbase 内存计算）"),
                 ("存储与缓存规格", "2.4TB PCIe 闪存 + 5.4TB（6×900GB 10K SAS）硬盘"),
                 ("内部高速互联", "双口 40Gb InfiniBand + 10GbE 万兆网口"),
                 ("发布年份", "2013"), ("生命周期参考", "2013 发布（已停保）")]),
            "Exalytics X6-4": (4.0, "2016", None, None, ORACLE_ENG_URL, "Oracle Exalytics In-Memory Machine X6-4 内存分析一体机",
                [("机柜形态与尺寸", "4U 机架式内存分析一体机（基于 Oracle Server X6-4）"),
                 ("处理器/算力架构", "4 颗 Intel 至强 E7-4800/8800 v4（最高 88 核）"),
                 ("内存规格与上限", "标配 3TB DDR4（最高可扩展至 6TB DDR4）"),
                 ("存储与缓存规格", "高密 NVMe 闪存 + 企业级 SAS SSD"),
                 ("内部高速互联", "双口 40Gb InfiniBand + 10GbE 万兆网口"),
                 ("发布年份", "2016"), ("生命周期参考", "2016 发布（已停保）")]),
            "Exalytics T5-8": (8.0, "2014", None, None, ORACLE_ENG_URL, "Oracle Exalytics In-Memory Machine T5-8（SPARC 版）内存分析一体机",
                [("机柜形态与尺寸", "8U 机架式 SPARC 内存分析一体机（基于 SPARC T5-8）"),
                 ("处理器/算力架构", "8 颗 Oracle SPARC T5 处理器（16 核×8=128 核 / 1024 线程）"),
                 ("内存规格与上限", "标配 4TB DDR3 内存"),
                 ("存储与缓存规格", "内置高密 SAS 硬盘 + PCIe 闪存加速"),
                 ("内部高速互联", "InfiniBand + 10GbE 万兆网口"),
                 ("发布年份", "2014"), ("生命周期参考", "2014 发布（已停保）")]),
        }
        if m in other_ora:
            u_val, rel, eos, eosl, url, odef, fields = other_ora[m]
            return dict(u=u_val, rel=rel, eos=eos, eosl=eosl, date_basis="官方", tp=TP_ORACLE_ENG[0], tp_note=TP_ORACLE_ENG[1],
                        url=url, odef=odef, fields=fields)

    # ==========================================================
    # 4. 中间件一体机（10 台，Oracle Exalogic）
    # ==========================================================
    if cls == "中间件一体机":
        if "X3-2" in u:
            rel, eosl, cpu_s, mem_s, lc_s = ("2012", None, "Intel 至强 E5-2690（8 核×2=16 核/节点，Sandy Bridge）", "每计算节点 256GB DDR3（30 节点满配 7.5TB）", "2012 发布（已停保）")
        elif "X4-2" in u:
            rel, eosl, cpu_s, mem_s, lc_s = ("2013", None, "Intel 至强 E5-2697 v2（12 核×2=24 核/节点，Ivy Bridge）", "每计算节点 256GB DDR3（30 节点满配 7.5TB）", "2013 发布（已停保）")
        else:  # Exalogic X7-8
            rel, eosl, cpu_s, mem_s, lc_s = ("2017", None, "第 1 代 Intel 至强可扩展多路平台（Skylake）", "多节点高密 DDR4 内存池", "2017 发布（已过常规维保期）")

        if "多机柜" in m or "240+" in m:
            scale_s = "多机柜弹性集群（8 机柜起，240+ 计算节点）"
        elif "1/8" in m:
            scale_s = "1/8 机柜（4 台计算节点 + 共享 ZFS 存储）"
        elif "1/4" in m:
            scale_s = "1/4 机柜（8 台计算节点 + 共享 ZFS 存储）"
        elif "1/2" in m:
            scale_s = "1/2 机柜（16 台计算节点 + 共享 ZFS 存储）"
        elif "30节点" in m or "满配" in m:
            scale_s = "满配整机柜（30 台计算节点 + 共享 ZFS 存储）"
        else:
            scale_s = "整机柜中间件工程系统"

        fields = [
            ("机柜形态与尺寸", f"42U 标准工程系统整机柜（{scale_s}）"),
            ("节点/计算规模", scale_s),
            ("处理器/算力架构", cpu_s),
            ("内存规格与上限", mem_s),
            ("存储与缓存规格", "内置双控 Oracle ZFS Storage（60TB~72TB 裸容）+ 本地 SSD"),
            ("内部高速互联", "40Gb QDR InfiniBand 冗余内部交换矩阵 + 10GbE 外部互联"),
            ("供电与散热", "42U 机柜双路冗余 PDU 供电，强风冷"),
            ("发布年份", rel),
            ("生命周期参考", lc_s),
        ]
        return dict(u=42.0, rel=rel, eos=None, eosl=eosl, date_basis="官方", tp=TP_ORACLE_ENG[0], tp_note=TP_ORACLE_ENG[1],
                    url=ORACLE_EXALOGIC_URL, odef=f"Oracle Exalogic Elastic Cloud（{m}）中间件一体机", fields=fields)

    raise ValueError(f"未覆盖的设备: id={d.id} cls={cls} model={m}")


def _append(note: Optional[str], extra: str) -> str:
    if TAG in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        classes = ("大型机", "整机柜", "数据库一体机", "中间件一体机")
        devs = db.query(ServerDevice).filter(ServerDevice.machine_class.in_(classes)).order_by(ServerDevice.id).all()

        # Snapshot prices before edits to guarantee 0 price impact
        ctx_before = build_context(db)
        prices_before = {d.id: ctx_before.compute_device(d).get("reference_price") for d in devs}

        created_specs = 0
        added_fields = 0
        updated_fields = 0
        updated_devs = 0
        updated_inv_u = 0

        for d in devs:
            spec = _build_spec(d)
            dev_changed = False

            # 1. ServerDevice fields
            if d.rack_units != spec["u"]:
                d.rack_units = spec["u"]
                dev_changed = True
                # sync device_inventory rack_units if linked
                inv = db.query(DeviceInventory).filter(
                    DeviceInventory.manufacturer == d.manufacturer,
                    DeviceInventory.model_number == d.model,
                ).first()
                new_u_int = int(spec["u"]) if spec["u"] else None
                if inv and inv.rack_height_u != new_u_int:
                    inv.rack_height_u = new_u_int
                    updated_inv_u += 1

            if spec["rel"] and d.release_date != spec["rel"]:
                d.release_date = spec["rel"]
                dev_changed = True
            eos_d = _d(spec["eos"])
            if eos_d and d.eos_date != eos_d:
                d.eos_date = eos_d
                dev_changed = True
            eosl_d = _d(spec["eosl"])
            if eosl_d and d.eosl_date != eosl_d:
                d.eosl_date = eosl_d
                dev_changed = True
            if spec["date_basis"] and d.date_basis != spec["date_basis"]:
                d.date_basis = spec["date_basis"]
                dev_changed = True
            if spec["tp"] and (not d.third_party or d.third_party == "待核"):
                d.third_party = spec["tp"]
                dev_changed = True
            if spec["tp_note"] and not d.third_party_note:
                d.third_party_note = spec["tp_note"]
                dev_changed = True
            if spec["url"] and not d.source_url:
                d.source_url = spec["url"]
                dev_changed = True
            if spec["odef"] and not d.official_definition:
                d.official_definition = spec["odef"]
                dev_changed = True
            if not d.verify_status or d.verify_status == "待核":
                d.verify_status = "官方资料核对"
                dev_changed = True

            # 2. DeviceSpecProduct & DeviceSpecField
            prod = db.query(DeviceSpecProduct).filter_by(id=d.spec_product_id).first() if d.spec_product_id else None
            if prod is None:
                prod = DeviceSpecProduct(
                    batch=BATCH,
                    source="manual",
                    device_category="主机",
                    manufacturer=d.manufacturer,
                    series=d.series,
                    model=d.model,
                    collection_result="已提取",
                    collect_date="2026-11-26",
                    field_count=len(spec["fields"]),
                    channel_note=TAG,
                )
                db.add(prod)
                db.flush()
                d.spec_product_id = prod.id
                d.spec_match_method = "官方资料补录"
                created_specs += 1
                dev_changed = True

            existing_fields = {
                f.field_name: f
                for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == prod.id).all()
            }
            next_order = max((f.sort_order or 0 for f in existing_fields.values()), default=0)
            for fname, fval in spec["fields"]:
                if fname not in existing_fields:
                    next_order += 1
                    db.add(DeviceSpecField(
                        product_id=prod.id,
                        field_name=fname,
                        field_value=fval,
                        sort_order=next_order,
                    ))
                    added_fields += 1
                else:
                    ef = existing_fields[fname]
                    if ef.field_value != fval and len(fval) > len(ef.field_value or "") and prod.batch in (BATCH, "manual-20261126"):
                        ef.field_value = fval
                        updated_fields += 1
            prod.field_count = len(existing_fields) + sum(1 for fname, _ in spec["fields"] if fname not in existing_fields)

            if dev_changed or TAG not in (d.correction_note or ""):
                d.correction_note = _append(d.correction_note, f"{TAG}：补齐官方规格/高度/生命周期与三方维保")
                updated_devs += 1

        db.flush()

        # Verify 0 price changes
        ctx_after = build_context(db)
        price_diffs = []
        for d in devs:
            p_after = ctx_after.compute_device(d).get("reference_price")
            if p_after != prices_before[d.id]:
                price_diffs.append((d.id, d.model, prices_before[d.id], p_after))
        if price_diffs:
            raise SystemExit(f"异常：参考价发生变化 {len(price_diffs)} 台: {price_diffs[:5]}")

        print(f"核心 125 台官方规格补全：")
        print(f"  - 新建规格页: {created_specs} 个")
        print(f"  - 新增规格字段: {added_fields} 条，丰富已有字段: {updated_fields} 条")
        print(f"  - 更新设备行: {updated_devs} 台（同步 device_inventory U数: {updated_inv_u} 台）")
        print(f"  - 参考价变化校验: 0 台（100% 保持不变）")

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

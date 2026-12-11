#!/usr/bin/env python3
"""生成软件部分全套离线定价模型与任务 16 采集标注任务包（Spec-First · 分步交付第一阶段）。

交付物：
1. pilot/软件-定价模型.xlsx
   - 全公式联动的软件定价模型工作簿（推算规则参数 → 组件与授权包库 → 厂商梯队系数 → 标准配置BOM → 标准配置模板 → 925全量软件产品库 → 实际规模试算器 → 数据治理清单）
2. pilot/采集任务_20261128/16_软件全量授权规格与目录价采集.xlsx
   - 0_总览与分波次统计
   - 1_产品版本组_目录价与授权采集（去重聚合版，消除同产品几十个小版本重复查价）
   - A_操作系统_699条（逐版本软件属性标注 + 生命周期 GA/EOS/EOSL 采集）
   - B_基础软件_167条（逐版本软件属性标注 + 生命周期 GA/EOS/EOSL 采集）
   - C_应用软件_59条（逐版本软件属性标注 + 生命周期 GA/EOS/EOSL 采集）
   - 4_统一采集与标注铁律
3. pilot/采集任务_20261128/16_软件全量授权规格与目录价采集_采集标准.md
4. pilot/采集任务_20261128/16_软件全量授权规格与目录价采集_任务说明.md
5. pilot/采集任务_20261128/16_软件规格与目录价采集_evidence/README_证据命名与摘录模板.md
"""
from __future__ import annotations

import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
DC_XLSX = ROOT / "pilot" / "DC基础数据.xlsx"
PRICING_XLSX = ROOT / "pilot" / "软件-定价模型.xlsx"

TASK_DIR = ROOT / "pilot" / "采集任务_20261128"
TASK_XLSX = TASK_DIR / "16_软件全量授权规格与目录价采集.xlsx"
TASK_STD_MD = TASK_DIR / "16_软件全量授权规格与目录价采集_采集标准.md"
TASK_DESC_MD = TASK_DIR / "16_软件全量授权规格与目录价采集_任务说明.md"
EVIDENCE_DIR = TASK_DIR / "16_软件规格与目录价采集_evidence"
EVIDENCE_README = EVIDENCE_DIR / "README_证据命名与摘录模板.md"


# ===========================================================================
# 一、软件推算规则参数（P_SW_*）
# ===========================================================================
PARAMS: list[tuple[str, str, str, float, str, str]] = [
    # (分组, 参数名, 参数说明, 参数值, 公式或取值逻辑, 备注)
    ("汇率与折算系数", "FX_SW_USD", "美元兑人民币基准汇率", 7.10, "固定基准参数", "与主机/存储定价模型保持一致"),
    ("汇率与折算系数", "K_SW_VAT", "国内软件增值税含税系数", 1.13, "1 + 13% 增值税", "软件产品销售标准增值税率口径(D-041)"),
    ("汇率与折算系数", "P_SW_CONV_LIST", "公开目录价(GPL)折国内成交系数", 0.65, "商业软件目录价折算系数", "采集表填原始目录价，入库乘本系数折等效成交价"),
    # 1. 商业操作系统基础包与扩容单元
    ("商业操作系统", "P_SW_WIN_ESS_BASE", "Windows Server 基础/分支版许可底座(单路/16核封顶)", 6800.0, "商业目录折算初值", "Essentials / Foundation / Web / SBS"),
    ("商业操作系统", "P_SW_WIN_STD_BASE", "Windows Server 标准版 16核基础许可包(含2个OSE)", 9600.0, "商业目录折算初值", "Standard / Storage Server 标准双路16核起配"),
    ("商业操作系统", "P_SW_WIN_DC_BASE", "Windows Server 数据中心/企业高配版 16核基础包", 46000.0, "商业目录折算初值", "Datacenter(无限虚拟化) / 历史 Enterprise 高配"),
    ("商业操作系统", "P_SW_WIN_2CORE", "Windows Server 2核递增扩展许可包(2-Core Pack)", 1200.0, "标准版每2核扩展基准", "超出16核后按2-Core Pack累加"),
    ("商业操作系统", "P_SW_WIN_DC_2CORE", "Windows Server 数据中心版 2核递增扩展包", 5800.0, "数据中心版每2核扩展基准", "高密虚拟化宿主机超16核扩展"),
    ("商业操作系统", "P_SW_LNX_SUB_2S", "企业级商业Linux双路服务器标准订阅/授权底座", 11500.0, "商业目录折算初值", "RHEL / SLES / Oracle Linux / 统信UOS / 银河麒麟服务器版"),
    ("商业操作系统", "P_SW_LNX_SAP_2S", "企业级Linux专用增强版底座(SAP/HANA/IBM Z)", 24000.0, "商业目录折算初值", "RHEL for SAP Solutions / HANA / System z"),
    ("商业操作系统", "P_SW_LNX_HA_ADD", "企业级Linux高可用集群扩展组件(HA/Resilient Storage)", 6500.0, "可选高可用插件单节点价", "双机热备/共享存储集群组件"),
    ("商业操作系统", "P_SW_UNIX_BASE", "小型机专有Unix系统基础分区底座(AIX/HP-UX/Solaris)", 22000.0, "小型机OS基础授权初值", "单台小型机基础系统许可底座"),
    ("商业操作系统", "P_SW_UNIX_CORE", "小型机专有Unix每处理器核(Per Core)授权包", 6500.0, "按激活物理核扩展", "Power / Itanium / SPARC 每核OS许可"),
    ("商业操作系统", "P_SW_ZOS_BASE", "大型机操作系统 z/OS 基础系统环境底座", 260000.0, "大型机OS年化等效底座", "IBM z/OS 核心系统控制底座"),
    ("商业操作系统", "P_SW_ZOS_MSU10", "大型机 z/OS 每 10 MSU 工作负载容量授权包", 60000.0, "按MSU容量阶梯扩展", "标配40 MSU，企业规模参考120 MSU"),
    ("商业操作系统", "P_SW_RTOS_COM", "商业实时嵌入式操作系统(RTOS)开发与运行基础包", 38000.0, "VxWorks/QNX/uC-OS初值", "含单开发席位与标准运行时授权包"),
    ("商业操作系统", "P_SW_DESK_OS_SEAT", "商业桌面操作系统企业批量许可(单终端席位)", 1400.0, "Windows Pro/Ent/SLED/信创桌面", "单台办公/行业终端OS正规商业授权价"),
    # 2. 开源软件商业技术支持等效基准（原厂许可费=0，满足 基准价×费率 维保公式）
    ("开源支持基准", "P_SW_OSS_OS_NODE", "开源Linux/BSD服务器操作系统技术支持等效基准(双路节点)", 6000.0, "开源无原厂许可费·支持基准", "CentOS/FreeBSD/OpenBSD/Ubuntu/Debian/openEuler等"),
    ("开源支持基准", "P_SW_OSS_RTOS_PKG", "开源嵌入式RTOS技术支持与补丁维护等效基准包", 8000.0, "开源无原厂许可费·支持基准", "FreeRTOS / RT Linux 技术支持等效基数"),
    ("开源支持基准", "P_SW_OSS_DB_INST", "开源数据库生产实例高可用技术支持等效基准(每双路实例)", 28000.0, "开源无原厂许可费·支持基准", "PostgreSQL / MySQL社区 / MariaDB / MongoDB社区 / HBase"),
    ("开源支持基准", "P_SW_OSS_MW_INST", "开源中间件/消息队列/缓存实例支持等效基准(每实例)", 18000.0, "开源无原厂许可费·支持基准", "Tomcat / Nginx / Kafka / Redis / RabbitMQ / ES 等"),
    ("开源支持基准", "P_SW_OSS_CLD_CTRL", "开源云原生/虚拟化/大数据集群控制面支持基准底座", 48000.0, "开源无原厂许可费·支持基准", "Kubernetes / OpenStack / Hadoop / Hive / KVM 控制面"),
    ("开源支持基准", "P_SW_OSS_CLD_WORK", "开源云平台/大数据工作节点支持扩展包(每4节点)", 24000.0, "按集群工作节点规模扩展", "每4台计算/存储/DataNode工作节点支持包"),
    # 3. 商业数据库与中间件
    ("商业数据库与中间件", "P_SW_DB_INTL_BASE", "国际商业企业级数据库引擎管理底座", 58000.0, "Oracle/DB2/SQL Server/ASE底座", "商业RDBMS平台基础组件"),
    ("商业数据库与中间件", "P_SW_DB_CORE2_INTL", "国际商业数据库 2核处理器生产许可包(2-Core Pack)", 32000.0, "按物理核/Core Factor折算", "标配4包(8核)，企业规模16包(32核)"),
    ("商业数据库与中间件", "P_SW_DB_RAC_OPT", "商业数据库多活集群选件包(RAC/PureScale每2核)", 16000.0, "集群选件每2核附加授权", "Oracle RAC 等多节点共享存储集群选件"),
    ("商业数据库与中间件", "P_SW_DB_REPL_BASE", "企业级结构化数据实时复制/容灾引擎底座(OGG/ADG)", 52000.0, "异构/同构日志复制底座", "Oracle GoldenGate / Active Data Guard"),
    ("商业数据库与中间件", "P_SW_DB_REPL_CORE2", "数据复制软件源/目标端每2核同步许可包", 24000.0, "标配双端共8核(4包)", "按源端+目标端处理器核数计价"),
    ("商业数据库与中间件", "P_SW_DB_DOM_BASE", "国产企业级数据库核心引擎底座(GaussDB/达梦DM)", 38000.0, "国产信创商业数据库底座", "集中式/主备企业版平台底座"),
    ("商业数据库与中间件", "P_SW_DB_DOM_CPU", "国产商业数据库每物理CPU路数(Socket)企业许可", 36000.0, "标配双路主备(2颗CPU)", "支持按物理CPU颗数或核数包扩容"),
    ("商业数据库与中间件", "P_SW_DB_CLOUD_8C", "公有云/专有云高可用托管数据库实例年订阅包(8C32G)", 42000.0, "云PaaS实例等效基准", "阿里云 RDS 等托管高可用主备实例"),
    ("商业数据库与中间件", "P_SW_MW_ENT_BASE", "商业企业级应用服务器/消息中间件平台底座", 36000.0, "WebLogic/WAS/MQ/Tuxedo/JBossEAP", "商业中间件核心管理域底座"),
    ("商业数据库与中间件", "P_SW_MW_CORE2", "商业中间件每 2 核处理器生产授权包", 22000.0, "标配4包(8核)，规模12包(24核)", "按应用服务器分配核心数扩展"),
    # 4. 虚拟化与超融合软件
    ("虚拟化与超融合", "P_SW_VIRT_HOST_2S", "服务器虚拟化企业版双路宿主机许可底座(vSphere/Hyper-V/FusionCompute)", 34000.0, "双路至多64核宿主机包", "纠正原表FusionCompute单核价与整包混填"),
    ("虚拟化与超融合", "P_SW_VIRT_VCENTER", "虚拟化集中管理中心软件许可(vCenter/SCVMM标准实例)", 28000.0, "独立集中运维管控节点", "集群集中管理Server实例"),
    ("虚拟化与超融合", "P_SW_HCI_NODE_SW", "超融合核心软件栈单节点双路许可(计算+分布式存储)", 58000.0, "Nutanix/SmartX/UIS/深信服/FusionCube", "纯软件授权口径(不含服务器硬件)"),
    ("虚拟化与超融合", "P_SW_VDI_BASE", "桌面与应用虚拟化(VDI)连接管理平台底座", 25000.0, "Horizon/Citrix管理控制面底座", "纠正原表180元/2400元单CCU与整包混填"),
    ("虚拟化与超融合", "P_SW_VDI_CCU10", "桌面虚拟化每 10 并发用户(10-CCU)授权扩展包", 11000.0, "单并发约1100元×10点包", "标配50并发(5包)，规模200并发(20包)"),
    # 5. 备份、存储双活与网络运维应用软件
    ("备份存储与网管应用", "P_SW_BKP_MASTER", "企业级备份与恢复主控平台底座(Master Server)", 120000.0, "NBU/Commvault/Avamar/NetWorker/TSM", "企业备份域主控调度核心许可"),
    ("备份存储与网管应用", "P_SW_BKP_TB10", "企业备份软件每 10TB 前端受保护容量/代理全栈包", 65000.0, "标配20TB(2包)，规模80TB(8包)", "前端容量许可(FETB)或数据库代理折算包"),
    ("备份存储与网管应用", "P_SW_STO_AA_BASE", "企业级存储双活与异构虚拟化核心软件底座", 240000.0, "MetroCluster/VPLEX/SVC/HyperMetro/GAD", "跨站点同步双活核心控制器许可"),
    ("备份存储与网管应用", "P_SW_STO_AA_ENC", "存储双活受管阵列/扩展控制器对授权包", 95000.0, "标配1对双活阵列，规模3对阵列", "按受管存储框或引擎对数扩展"),
    ("备份存储与网管应用", "P_SW_STO_MP_HOST", "存储多路径管理软件双路主机授权包(PowerPath/HDLM)", 12000.0, "纠正原表HDLM误填50万双活价", "标配4台主机包，规模16台主机包"),
    ("备份存储与网管应用", "P_SW_NET_CMP_BASE", "园区/综合网管与准入控制平台软件底座", 180000.0, "iMaster NCE-Campus/IMC/AMP/迈普网管", "园区SDN控制器/综合网管基础平台"),
    ("备份存储与网管应用", "P_SW_NET_WAN_BASE", "广域网/跨域SDN智能管控平台软件底座", 360000.0, "iMaster NCE-IP/WAN/Super/AC-WAN", "运营商/金融广域SDN控制器底座"),
    ("备份存储与网管应用", "P_SW_NET_DCN_BASE", "数据中心SDN自动驾驶网络控制器集群底座", 580000.0, "iMaster NCE-Fabric/FabricInsight/AC-DCN", "云数据中心Fabric SDN控制器软件集群"),
    ("备份存储与网管应用", "P_SW_NET_DEV100", "网管/SDN受管网络设备许可包(每100台网元/交换机)", 45000.0, "按受管AP/交换机/路由器规模递增", "标配200~400网元，规模1000+网元"),
    ("备份存储与网管应用", "P_SW_OPS_ITOM_BASE", "ICT统一运维/动环监控/综合安防管理平台软件底座", 95000.0, "eSight/共济CM-DESK/科华KC/海康iVMS/CC-SG", "统一监控平台软件底座"),
    ("备份存储与网管应用", "P_SW_OPS_NODE100", "运维/动环/安防平台受管监控节点扩展包(每100被管对象)", 25000.0, "按受管IT设备/传感器回路/视频路数扩展", "标配200对象，规模800对象"),
    ("备份存储与网管应用", "P_SW_SEC_EPP_BASE", "企业终端安全防护管理中心底座(SEP Manager)", 12000.0, "Symantec Endpoint Protection管理端", "终端防病毒/EDR集中管理控制台"),
    ("备份存储与网管应用", "P_SW_SEC_EPP_100", "终端安全防护客户端许可包(每100终端Seat)", 14000.0, "每终端约140元×100点包", "标配100终端，规模500终端"),
]


# ===========================================================================
# 二、软件组件与授权包库（SW-*）
# ===========================================================================
PARTS: list[tuple[str, str, str, str, str, str, str, str]] = [
    # (组件PN, 组件类别, 组件名称与说明, 乘厂商系数, 关联参数名, 计价度量单位, 价格性质, 口径说明)
    # 平台基础包（乘厂商梯队系数 = 是）
    ("SW-WIN-ESS-BASE", "OS基础包", "Windows Server 基础/分支版许可底座(16核封顶)", "是", "P_SW_WIN_ESS_BASE", "每服务器实例", "商业初算基准", "Essentials/Foundation/Web/SBS版本底座"),
    ("SW-WIN-STD-BASE", "OS基础包", "Windows Server 标准版 16核基础许可包", "是", "P_SW_WIN_STD_BASE", "每16核基础包", "商业初算基准", "支持最多2个虚拟机OSE"),
    ("SW-WIN-DC-BASE", "OS基础包", "Windows Server 数据中心/企业版 16核基础许可包", "是", "P_SW_WIN_DC_BASE", "每16核基础包", "商业初算基准", "支持无限Windows Server容器与虚拟机"),
    ("SW-LNX-SUB-2S", "OS基础包", "企业级商业Linux双路服务器标准订阅底座", "是", "P_SW_LNX_SUB_2S", "每双路物理机/年或永久", "商业初算基准", "RHEL/SLES/Oracle Linux/UOS/麒麟服务器版"),
    ("SW-LNX-SAP-2S", "OS基础包", "企业级Linux专用增强版底座(SAP/HANA/IBM Z)", "是", "P_SW_LNX_SAP_2S", "每双路/IFL专用订阅", "商业初算基准", "含SAP专用调优与长周期支持"),
    ("SW-UNIX-BASE", "OS基础包", "商业小型机Unix操作系统基础分区底座", "是", "P_SW_UNIX_BASE", "每系统分区底座", "商业初算基准", "AIX / HP-UX / Solaris 基础系统许可"),
    ("SW-ZOS-BASE", "OS基础包", "IBM z/OS 大型机操作系统核心底座", "是", "P_SW_ZOS_BASE", "每套大型机系统", "商业初算基准", "大型机OS基础控制环境"),
    ("SW-RTOS-COM-BASE", "OS基础包", "商业实时嵌入式RTOS开发与运行基础套件", "是", "P_SW_RTOS_COM", "每项目/开发席位包", "商业初算基准", "VxWorks / QNX / Micrium uC-OS"),
    ("SW-DESK-OS-SEAT", "终端OS许可", "商业桌面操作系统企业标准终端许可", "是", "P_SW_DESK_OS_SEAT", "每台终端(Per Seat)", "商业初算基准", "Windows专业企业版/SLED/统信麒麟桌面版"),
    ("SW-DB-INTL-BASE", "数据库底座", "国际商业关系型数据库企业引擎底座", "是", "P_SW_DB_INTL_BASE", "每套数据库实例底座", "商业初算基准", "Oracle / IBM DB2 / SQL Server / SAP ASE"),
    ("SW-DB-REPL-BASE", "数据复制底座", "企业级实时日志数据复制/容灾引擎底座", "是", "P_SW_DB_REPL_BASE", "每套复制拓扑底座", "商业初算基准", "Oracle GoldenGate / Data Guard"),
    ("SW-DB-DOM-BASE", "数据库底座", "国产企业级商业数据库核心引擎底座", "是", "P_SW_DB_DOM_BASE", "每套数据库底座", "商业初算基准", "华为 GaussDB / 达梦 DM 企业版"),
    ("SW-DB-CLOUD-8C", "云数据库订阅", "云数据库 RDS 高可用主备实例基准包(8C32G)", "是", "P_SW_DB_CLOUD_8C", "每实例/年", "商业初算基准", "云托管PaaS数据库等效基准"),
    ("SW-MW-ENT-BASE", "中间件底座", "商业企业级应用服务器/消息中间件底座", "是", "P_SW_MW_ENT_BASE", "每管理域底座", "商业初算基准", "WebLogic/Tuxedo/WAS/IBM MQ/JBoss EAP/BizTalk"),
    ("SW-VIRT-HOST-2S", "虚拟化底座", "服务器虚拟化企业版双路宿主机许可底座", "是", "P_SW_VIRT_HOST_2S", "每双路宿主机", "商业初算基准", "vSphere/ESXi/Hyper-V/FusionCompute"),
    ("SW-VIRT-VCENTER", "虚拟化管理", "虚拟化集中管理中心实例许可(vCenter标准版)", "是", "P_SW_VIRT_VCENTER", "每套管理实例", "商业初算基准", "vCenter Server 独立管理中心"),
    ("SW-HCI-NODE-SW", "超融合软件", "超融合核心软件栈双路单节点授权底座", "是", "P_SW_HCI_NODE_SW", "每超融合节点", "商业初算基准", "Nutanix/SmartX/H3C UIS/深信服/FusionCube软件"),
    ("SW-VDI-BASE", "VDI平台底座", "桌面与应用虚拟化(VDI)管理控制面底座", "是", "P_SW_VDI_BASE", "每套VDI站点底座", "商业初算基准", "VMware Horizon / Citrix XenDesktop"),
    ("SW-BKP-MASTER", "备份平台底座", "企业级备份与容灾管理主控平台底座", "是", "P_SW_BKP_MASTER", "每套备份主控域", "商业初算基准", "NBU/Commvault/Avamar/NetWorker/TSM/AnyBackup"),
    ("SW-STO-AA-BASE", "存储软件底座", "企业级存储双活与虚拟化核心引擎底座", "是", "P_SW_STO_AA_BASE", "每套双活引擎", "商业初算基准", "MetroCluster/VPLEX/SVC/HyperMetro/GAD"),
    ("SW-STO-MP-HOST", "多路径软件", "存储多路径负载均衡软件双路主机许可", "是", "P_SW_STO_MP_HOST", "每台受管主机", "商业初算基准", "Dell PowerPath / HDS HDLM"),
    ("SW-NET-CMP-BASE", "网管控制器底座", "园区SDN网络管控/准入/运维分析平台底座", "是", "P_SW_NET_CMP_BASE", "每套控制器平台", "商业初算基准", "iMaster NCE-Campus/IMC/AMP/迈普网管准入"),
    ("SW-NET-WAN-BASE", "网管控制器底座", "广域网/跨域SDN智能管控系统平台底座", "是", "P_SW_NET_WAN_BASE", "每套广域控制器", "商业初算基准", "iMaster NCE-IP/WAN/Super/Agile Controller-WAN"),
    ("SW-NET-DCN-BASE", "网管控制器底座", "数据中心SDN自动驾驶网络控制器集群底座", "是", "P_SW_NET_DCN_BASE", "每套DCN控制器集群", "商业初算基准", "iMaster NCE-Fabric/FabricInsight/AC-DCN"),
    ("SW-OPS-ITOM-BASE", "运维监控底座", "ICT统一运维/动环监控/安防综合管理平台底座", "是", "P_SW_OPS_ITOM_BASE", "每套管理平台", "商业初算基准", "华为eSight/共济CM-DESK/科华KC522S/海康IVMS-8700"),
    ("SW-SEC-EPP-BASE", "终端安全底座", "企业终端安全防护集中管理平台底座", "是", "P_SW_SEC_EPP_BASE", "每套管理中心", "商业初算基准", "Symantec Endpoint Protection Manager"),
    # 可伸缩授权扩容单元包 & 开源支持包（乘厂商系数 = 否，保持通用度量透明线性扩展）
    ("SW-WIN-2CORE", "核数扩展包", "Windows Server 标准版 2核递增授权包", "否", "P_SW_WIN_2CORE", "每2物理核(2-Core)", "商业初算基准", "超16核后按实际物理核数扩展"),
    ("SW-WIN-DC-2CORE", "核数扩展包", "Windows Server 数据中心版 2核递增授权包", "否", "P_SW_WIN_DC_2CORE", "每2物理核(2-Core)", "商业初算基准", "高密虚拟化主机超16核扩展"),
    ("SW-LNX-HA-ADD", "高可用选件", "企业级Linux高可用集群Add-on扩展包", "否", "P_SW_LNX_HA_ADD", "每节点", "商业初算基准", "Pacemaker/Corosync商业HA支持组件"),
    ("SW-UNIX-CORE", "核数扩展包", "小型机专有Unix每处理器核激活授权包", "否", "P_SW_UNIX_CORE", "每物理核(Per Core)", "商业初算基准", "标配4核，企业规模16核"),
    ("SW-ZOS-MSU10", "MSU容量包", "大型机 z/OS 每 10 MSU 容量授权单元", "否", "P_SW_ZOS_MSU10", "每10 MSU", "商业初算基准", "标配4单元(40 MSU)，规模12单元(120 MSU)"),
    ("SW-DB-CORE2-INTL", "核数扩展包", "国际商业数据库 2核处理器生产许可包", "否", "P_SW_DB_CORE2_INTL", "每2核(或1颗x86 Factor0.5)", "商业初算基准", "标配4包(8核)，规模16包(32核)"),
    ("SW-DB-RAC-OPT", "集群选件包", "商业数据库多活集群选件(RAC每2核包)", "否", "P_SW_DB_RAC_OPT", "每2核集群选件", "商业初算基准", "双节点16核标配8包，四节点32核规模16包"),
    ("SW-DB-REPL-CORE2", "复制核数包", "数据复制软件源/目标端每2核同步许可包", "否", "P_SW_DB_REPL_CORE2", "每2核同步许可", "商业初算基准", "标配源+目标共8核(4包)，规模24核(12包)"),
    ("SW-DB-DOM-CPU", "路数扩展包", "国产商业数据库每物理CPU路数企业授权包", "否", "P_SW_DB_DOM_CPU", "每颗物理CPU(Socket)", "商业初算基准", "标配2颗CPU，分布式/读写分离规模8颗CPU"),
    ("SW-MW-CORE2", "核数扩展包", "商业中间件每 2 核处理器生产授权包", "否", "P_SW_MW_CORE2", "每2物理核/vCPU对", "商业初算基准", "标配4包(8核)，集群规模12包(24核)"),
    ("SW-VDI-CCU10", "并发用户包", "桌面虚拟化每 10 并发用户(10-CCU)许可包", "否", "P_SW_VDI_CCU10", "每10并发用户(CCU)", "商业初算基准", "标配50并发(5包)，规模200并发(20包)"),
    ("SW-BKP-TB10", "容量授权包", "企业备份软件每 10TB 前端容量全功能许可包", "否", "P_SW_BKP_TB10", "每10TB前端数据量", "商业初算基准", "标配20TB(2包)，企业规模80TB(8包)"),
    ("SW-STO-AA-ENC", "阵列授权包", "存储双活受管存储阵列/控制器对扩展许可", "否", "P_SW_STO_AA_ENC", "每对存储双控阵列", "商业初算基准", "标配1对阵列，企业规模3对阵列"),
    ("SW-NET-DEV100", "受管网元包", "网络管控/SDN每 100 台受管网络设备许可包", "否", "P_SW_NET_DEV100", "每100台受管网元", "商业初算基准", "按交换机/路由器/AP网元规模扩展"),
    ("SW-OPS-NODE100", "监控节点包", "统一运维/动环/安防每 100 个被监控对象扩展包", "否", "P_SW_OPS_NODE100", "每100被管节点/点位", "商业初算基准", "按服务器/UPS空调点位/摄像机路数扩展"),
    ("SW-SEC-EPP-100", "终端许可包", "终端安全防护每 100 台客户端授权包", "否", "P_SW_SEC_EPP_100", "每100台终端(Seat)", "商业初算基准", "标配100终端，规模500终端"),
    # 开源支持等效单元（开源无原厂许可费，全按支持基准包线性计价）
    ("SW-OSS-OS-NODE", "开源支持包", "开源Linux/BSD服务器系统商业支持等效基准包(双路节点)", "否", "P_SW_OSS_OS_NODE", "每台双路服务器节点", "开源支持等效基准", "原厂许可费=0；三方维保基准核算基数"),
    ("SW-OSS-RTOS-PKG", "开源支持包", "开源嵌入式RTOS技术支持与补丁维护等效基准包", "否", "P_SW_OSS_RTOS_PKG", "每套嵌入式平台", "开源支持等效基准", "原厂许可费=0；RTOS维保支持基数"),
    ("SW-OSS-DB-INST", "开源支持包", "开源数据库生产实例高可用技术支持等效基准包", "否", "P_SW_OSS_DB_INST", "每套主从数据库实例", "开源支持等效基准", "原厂许可费=0；PG/MySQL/Mongo/MariaDB支持基数"),
    ("SW-OSS-MW-INST", "开源支持包", "开源中间件/消息队列/Web容器技术支持等效基准包", "否", "P_SW_OSS_MW_INST", "每套生产实例", "开源支持等效基准", "原厂许可费=0；Kafka/Redis/Nginx/Tomcat/ES支持基数"),
    ("SW-OSS-CLD-CTRL", "开源支持包", "开源云原生/虚拟化/大数据集群控制面支持基准底座", "否", "P_SW_OSS_CLD_CTRL", "每套集群控制平面", "开源支持等效基准", "原厂许可费=0；K8s/OpenStack/Hadoop/KVM控制面"),
    ("SW-OSS-CLD-WORK", "开源支持包", "开源云平台/大数据集群每 4 工作节点支持扩展包", "否", "P_SW_OSS_CLD_WORK", "每4台工作节点", "开源支持等效基准", "标配4工作节点(1包)，规模16工作节点(4包)"),
]


# ===========================================================================
# 三、7 大软件报价族 × 27 套标准配置模板（含 BOM）
# ===========================================================================
TEMPLATES_DEF: list[tuple[str, str, str, str, str, str, str, list[tuple[str, float, float, str]]]] = [
    # (模板ID, 报价族, 模板名称, 适用软件属性, 计价度量单位, 标准起配说明, 企业规模参考说明, [(PN, std_qty, full_qty, is_scalable)])
    # 族1：商业服务器与专用操作系统
    ("T-SW-OS-WIN-ESS", "商业操作系统", "Windows Server 基础/分支版", "商业授权软件", "每服务器实例(16核封顶)",
     "1套单路/分支基础版许可(16核上限)", "2套分支节点许可",
     [("SW-WIN-ESS-BASE", 1, 2, "是")]),
    ("T-SW-OS-WIN-STD", "商业操作系统", "Windows Server 标准版(Per Core)", "商业授权软件", "16核基础包 + 2核扩展包",
     "1套标准版16核基础包(双路主流服务器)", "32核高配双路/四路服务器(16核基础+8×2核包)",
     [("SW-WIN-STD-BASE", 1, 1, "否"), ("SW-WIN-2CORE", 0, 8, "是")]),
    ("T-SW-OS-WIN-DC", "商业操作系统", "Windows Server 数据中心/企业高配版", "商业授权软件", "16核基础包 + 2核扩展包",
     "1套数据中心版16核无限虚拟化基础包", "64核高密虚拟化宿主机(16核基础+24×2核包)",
     [("SW-WIN-DC-BASE", 1, 1, "否"), ("SW-WIN-DC-2CORE", 0, 24, "是")]),
    ("T-SW-OS-LNX-SUB", "商业操作系统", "企业级商业Linux服务器标准订阅", "商业授权软件", "每双路物理机(1-2 Socket)",
     "1台双路物理服务器标准商业订阅/永久许可", "2台双路高可用集群(2×双路订阅 + 2×HA集群组件)",
     [("SW-LNX-SUB-2S", 1, 2, "是"), ("SW-LNX-HA-ADD", 0, 2, "是")]),
    ("T-SW-OS-LNX-SAP", "商业操作系统", "企业级商业Linux专用增强版(SAP/IBM Z)", "商业授权软件", "每双路/IFL专用订阅",
     "1套SAP/HANA/大型机专用版订阅 + HA组件", "2套双机HANA高可用集群专用订阅",
     [("SW-LNX-SAP-2S", 1, 2, "是"), ("SW-LNX-HA-ADD", 1, 2, "是")]),
    ("T-SW-OS-UNIX", "商业操作系统", "商业小型机专有Unix系统(AIX/HP-UX/Solaris)", "商业授权软件", "分区底座 + 每物理核(Per Core)",
     "单台小型机基础系统底座 + 标配4核授权", "企业级小型机分区底座 + 16核生产授权",
     [("SW-UNIX-BASE", 1, 1, "否"), ("SW-UNIX-CORE", 4, 16, "是")]),
    ("T-SW-OS-MAINFRAME", "商业操作系统", "大型机操作系统(IBM z/OS)", "商业授权软件", "系统底座 + 每10 MSU容量单元",
     "1套z/OS核心底座 + 40 MSU标准生产容量", "1套z/OS核心底座 + 120 MSU大型核心生产容量",
     [("SW-ZOS-BASE", 1, 1, "否"), ("SW-ZOS-MSU10", 4, 12, "是")]),
    ("T-SW-OS-RTOS-COM", "商业操作系统", "商业实时嵌入式操作系统(RTOS)", "商业授权软件", "每开发席位/目标平台基础包",
     "1套商业RTOS开发席位与标准运行时授权包", "2套研发席位与多板卡批量运行时包",
     [("SW-RTOS-COM-BASE", 1, 2, "是")]),
    ("T-SW-OS-DESK-COM", "商业操作系统", "商业桌面操作系统(企业终端版)", "商业授权软件", "每台终端席位(Per Seat)",
     "1台办公/信创终端标准商业授权(单机口径)", "20台企业终端标准批量授权包",
     [("SW-DESK-OS-SEAT", 1, 20, "是")]),

    # 族2：开源操作系统与开源基础软件（支持基准口径）
    ("T-SW-OSS-OS-SRV", "开源软件支持基准", "开源Linux/BSD服务器系统(支持基准)", "开源软件·支持基准", "每台双路服务器节点",
     "开源原厂许可0元 + 1台双路服务器商业支持等效基数", "4台双路服务器集群商业支持等效基数",
     [("SW-OSS-OS-NODE", 1, 4, "是")]),
    ("T-SW-OSS-RTOS", "开源软件支持基准", "开源嵌入式RTOS系统(支持基准)", "开源软件·支持基准", "每套嵌入式产品平台",
     "开源原厂许可0元 + 1套嵌入式平台技术支持基数", "3套嵌入式产品线技术支持基数",
     [("SW-OSS-RTOS-PKG", 1, 3, "是")]),
    ("T-SW-OSS-DB", "开源软件支持基准", "开源数据库生产实例(支持基准)", "开源软件·支持基准", "每套主从数据库实例",
     "开源原厂许可0元 + 1套双路主从生产实例支持基数", "3套高可用分片/读写分离集群支持基数",
     [("SW-OSS-DB-INST", 1, 3, "是")]),
    ("T-SW-OSS-MW", "开源软件支持基准", "开源中间件/消息/缓存实例(支持基准)", "开源软件·支持基准", "每套生产中间件实例",
     "开源原厂许可0元 + 2节点高可用中间件支持基数", "6节点分布式消息/搜索/缓存集群支持基数",
     [("SW-OSS-MW-INST", 2, 6, "是")]),
    ("T-SW-OSS-CLOUD", "开源软件支持基准", "开源云原生/虚拟化/大数据底座(支持基准)", "开源软件·支持基准", "控制平面 + 每4工作节点包",
     "开源原厂许可0元 + 1套集群控制面 + 4工作节点支持包", "1套集群控制面 + 16工作节点生产集群支持包",
     [("SW-OSS-CLD-CTRL", 1, 1, "否"), ("SW-OSS-CLD-WORK", 1, 4, "是")]),

    # 族3：商业数据库与数据复制软件
    ("T-SW-DB-ENT-INTL", "商业数据库", "国际商业关系型数据库(企业标准实例)", "商业授权软件", "引擎底座 + 每2核许可包",
     "企业数据库底座 + 标配8物理核(4×2核包)生产授权", "企业数据库底座 + 32物理核(16×2核包)大型核心授权",
     [("SW-DB-INTL-BASE", 1, 1, "否"), ("SW-DB-CORE2-INTL", 4, 16, "是")]),
    ("T-SW-DB-RAC", "商业数据库", "国际商业多活集群数据库(Oracle RAC)", "商业授权软件", "引擎底座 + 每2核主库 + 每2核RAC选件",
     "双节点共16核(8×2核主库 + 8×2核RAC选件)", "四节点共32核(16×2核主库 + 16×2核RAC选件)",
     [("SW-DB-INTL-BASE", 1, 1, "否"), ("SW-DB-CORE2-INTL", 8, 16, "是"), ("SW-DB-RAC-OPT", 8, 16, "是")]),
    ("T-SW-DB-REPL", "商业数据库", "企业级实时数据复制与容灾软件(OGG/ADG)", "商业授权软件", "复制底座 + 源目两端每2核包",
     "复制引擎底座 + 源端4核+目标端4核(共4×2核包)", "复制引擎底座 + 多节点异地容灾共24核(12×2核包)",
     [("SW-DB-REPL-BASE", 1, 1, "否"), ("SW-DB-REPL-CORE2", 4, 12, "是")]),
    ("T-SW-DB-DOM", "商业数据库", "国产企业级商业数据库(GaussDB/达梦DM)", "商业授权软件", "引擎底座 + 每物理CPU路数(Socket)",
     "国产数据库底座 + 标配双路(2颗CPU)主备生产授权", "国产数据库底座 + 4节点双路(8颗CPU)集群授权",
     [("SW-DB-DOM-BASE", 1, 1, "否"), ("SW-DB-DOM-CPU", 2, 8, "是")]),
    ("T-SW-DB-CLOUD", "商业数据库", "云数据库高可用托管实例(RDS订阅基准)", "商业授权软件", "每套8C32G高可用主备实例",
     "1套8C32G高可用主备云数据库年度订阅基准", "4套读写分离/分片企业云数据库实例组合",
     [("SW-DB-CLOUD-8C", 1, 4, "是")]),

    # 族4：商业中间件与应用集成平台
    ("T-SW-MW-ENT", "商业中间件", "商业企业级应用服务器与消息中间件", "商业授权软件", "管理域底座 + 每2核生产授权包",
     "企业中间件底座 + 标配8核(4×2核包)生产授权", "企业中间件底座 + 24核(12×2核包)集群授权",
     [("SW-MW-ENT-BASE", 1, 1, "否"), ("SW-MW-CORE2", 4, 12, "是")]),

    # 族5：虚拟化与超融合系统软件
    ("T-SW-VIRT-SRV", "虚拟化与超融合软件", "企业级服务器虚拟化软件(宿主机套件)", "商业授权软件", "每双路宿主机 + 管理中心",
     "2台双路虚拟化宿主机许可(最小高可用起配)", "4台双路宿主机集群 + 1套vCenter集中管理中心",
     [("SW-VIRT-HOST-2S", 2, 4, "是"), ("SW-VIRT-VCENTER", 0, 1, "是")]),
    ("T-SW-VIRT-MGR", "虚拟化与超融合软件", "虚拟化集中管理中心软件(vCenter Server)", "商业授权软件", "每套管理中心实例 + 受管双路主机",
     "1套vCenter企业版管理实例 + 1台双路基础宿主许可", "1套vCenter管理中心 + 4台双路集群宿主许可",
     [("SW-VIRT-VCENTER", 1, 1, "否"), ("SW-VIRT-HOST-2S", 1, 4, "是")]),
    ("T-SW-VIRT-HCI", "虚拟化与超融合软件", "超融合核心软件栈(HCI单节点/集群许可)", "商业授权软件", "每台双路超融合节点",
     "1节点双路超融合全栈软件许可(单节点匹配口径)", "3节点最小生产超融合集群软件栈许可",
     [("SW-HCI-NODE-SW", 1, 3, "是")]),
    ("T-SW-VIRT-VDI", "虚拟化与超融合软件", "桌面与应用虚拟化软件(VDI并发用户套件)", "商业授权软件", "平台底座 + 每10并发用户(CCU)包",
     "VDI管理控制面底座 + 标配50并发用户(5×10CCU)", "VDI管理底座 + 200并发用户(20×10CCU)中型桌面云",
     [("SW-VDI-BASE", 1, 1, "否"), ("SW-VDI-CCU10", 5, 20, "是")]),

    # 族6：备份、存储双活与多路径管理软件
    ("T-SW-BKP-ENT", "备份与存储软件", "企业级数据备份与恢复管理软件", "商业授权软件", "主控Master底座 + 每10TB前端容量包",
     "1套备份Master主控底座 + 20TB前端全功能容量包", "1套备份主控底座 + 80TB大型数据中心容量包",
     [("SW-BKP-MASTER", 1, 1, "否"), ("SW-BKP-TB10", 2, 8, "是")]),
    ("T-SW-STO-AA", "备份与存储软件", "企业级存储双活与异构虚拟化软件", "商业授权软件", "双活核心底座 + 每对受管存储阵列包",
     "双站点双活引擎底座 + 标配2对受管双控阵列授权", "双站点双活底座 + 4对核心存储阵列集群授权",
     [("SW-STO-AA-BASE", 1, 1, "否"), ("SW-STO-AA-ENC", 2, 4, "是")]),
    ("T-SW-STO-MP", "备份与存储软件", "主机存储多路径管理软件(PowerPath/HDLM)", "商业授权软件", "每台双路受管主机许可",
     "标配4台双路核心数据库/虚拟化主机多路径许可包", "16台双路主机集群多路径批量许可包",
     [("SW-STO-MP-HOST", 4, 16, "是")]),

    # 族7：网络管控、统一运维与行业应用软件
    ("T-SW-NET-CAMPUS", "网络管控与运维软件", "园区/分支SDN网络管控、准入与分析平台", "商业授权软件", "控制器底座 + 每100受管网元包",
     "园区SDN/网管平台底座 + 标配500受管网元(5包)", "园区平台底座 + 2000受管网元(20包)大型园区",
     [("SW-NET-CMP-BASE", 1, 1, "否"), ("SW-NET-DEV100", 5, 20, "是")]),
    ("T-SW-NET-WAN", "网络管控与运维软件", "广域网/跨域SDN智能管控系统", "商业授权软件", "广域控制器底座 + 每100受管路由器/节点包",
     "广域/跨域SDN控制器底座 + 标配600网元节点(6包)", "广域/跨域底座 + 2000网元节点(20包)骨干网",
     [("SW-NET-WAN-BASE", 1, 1, "否"), ("SW-NET-DEV100", 6, 20, "是")]),
    ("T-SW-NET-DCN", "网络管控与运维软件", "数据中心SDN自动驾驶网络管控平台", "商业授权软件", "DCN控制器集群底座 + 每100数据中心交换机包",
     "数据中心Fabric控制器集群底座 + 标配800交换节点(8包)", "DCN集群底座 + 2400交换节点(24包)多中心Fabric",
     [("SW-NET-DCN-BASE", 1, 1, "否"), ("SW-NET-DEV100", 8, 24, "是")]),
    ("T-SW-OPS-ITOM", "网络管控与运维软件", "ICT统一运维、动环监控与综合安防软件平台", "商业授权软件", "平台底座 + 每100被管设备/点位包",
     "统一监控平台底座 + 标配300被监控节点/点位(3包)", "统一监控底座 + 1200被监控节点/点位(12包)",
     [("SW-OPS-ITOM-BASE", 1, 1, "否"), ("SW-OPS-NODE100", 3, 12, "是")]),
    ("T-SW-SEC-EPP", "网络管控与运维软件", "企业终端安全防护集中管理平台(EDR/EPP)", "商业授权软件", "管理中心底座 + 每100终端客户端包",
     "终端安全管理中心底座 + 标配100终端防护许可(1包)", "管理中心底座 + 500终端防护许可(5包)",
     [("SW-SEC-EPP-BASE", 1, 1, "否"), ("SW-SEC-EPP-100", 1, 5, "是")]),
]


# ===========================================================================
# 四、69 家厂商梯队与数据治理备注
# ===========================================================================
def infer_vendor_tier(mfr: str) -> tuple[str, float, str]:
    m = (mfr or "").strip()
    low = m.lower()

    # 拼写/归属数据治理提示
    hygiene = ""
    if "micorosoft" in low:
        hygiene = "【原表拼写笔误】Micorosoft → 标准应为 Microsoft；商业软件国际一线梯队"
    elif "kuberneters" in low:
        hygiene = "【原表拼写笔误】Kuberneters → 标准应为 Kubernetes (CNCF开源基金会)"
    elif "乌班图" in m:
        hygiene = "【厂商同义重复】与 Canonical/Canonical 同属 Ubuntu 发行商，后续可合并"
    elif m == "国际商业机器/IBM":
        hygiene = "国际商业一线；注意库内24条 PostgreSQL 原表误挂 IBM 名下，已标开源支持基准"
    elif m == "10gen/10gen":
        hygiene = "10gen 为 MongoDB Inc. 曾用名；MongoDB 社区版按开源支持基准，企业版可另采"

    # 开源社区 / 基金会（系数 1.00）
    oss_kw = (
        "apache", "阿帕奇", "freebsd", "openbsd", "netbsd", "debian", "arch linux",
        "slackware", "linux mint", "openwrt", "canonical", "乌班图", "mariadb",
        "hbase", "hive", "kuberneters", "openstack", "nginx", "rabbit", "redis",
        "elastic", "hashicorp", "memcached", "freertos", "rt linux",
    )
    if any(k in low for k in oss_kw):
        return ("开源基金会与社区", 1.00, hygiene or "开源软件社区/商业发行方，采用统一技术支持基准")

    # 随硬件附带终端/网络专有厂商（不独立计价，系数占位 1.00）
    hw_bundled_kw = ("苹果/apple", "阿里斯塔/arista", "博科/brocade", "飞塔/fortinet", "palo alto", "瞻博网络/juniper", "mikrotik", "rtos/tms320")
    if any(k in low for k in hw_bundled_kw):
        return ("硬件终端/网安附带厂商", 1.00, hygiene or "库内记录均为随终端或网安设备内置系统，不独立核算软件原值")

    # 国际商业一线巨头（1.15）
    intl_t1_kw = (
        "oracle", "甲骨文", "ibm", "国际商业机器", "micorosoft", "microsoft", "微软",
        "vmware", "sap", "思爱普", "red hat", "红帽", "veritas", "commvault", "美国慷孚",
        "dell&emc", "戴尔", "netapp", "日立/hds", "hp&hpe", "惠普", "思科/cisco",
    )
    if any(k in low for k in intl_t1_kw):
        return ("国际商业一线", 1.15, hygiene or "国际头部企业级基础软件/存储备份软件厂商")

    # 国际专业商业软件（1.05）
    intl_t2_kw = ("suse", "citrix", "思杰", "nutanix", "路坦力", "symantec", "赛门铁克", "vxworks", "qnx", "micrium", "raritan", "力登", "freestor", "飞康", "google", "谷歌")
    if any(k in low for k in intl_t2_kw):
        return ("国际专业商业", 1.05, hygiene or "国际主流商业系统/虚拟化/RTOS/安全软件厂商")

    # 国产头部商业与信创主力（1.00）
    dom_t1_kw = ("华为/huawei", "麒麟软件", "统信软件", "达梦", "新华三/h3c", "深信服", "阿里云", "smartx", "爱数", "海康威视")
    if any(k in low for k in dom_t1_kw):
        return ("国产头部与信创主力", 1.00, hygiene or "国内主流商业基础软件/信创/SDN管控软件厂商")

    # 垂直行业商业软件（0.92）
    return ("国内垂直行业软件", 0.92, hygiene or "国内专业网管/动环监控行业软件厂商")


# ===========================================================================
# 五、逐条精准分类器（覆盖全量 925 行，0 遗漏）
# ===========================================================================
def classify_software_row(row: pd.Series) -> dict[str, Any]:
    mfr = str(row["厂商"] or "").strip()
    ser = str(row["设备系列"] or "").strip()
    model = str(row["设备型号"] or "").strip()
    cat2 = str(row["设备二级分类"] or "").strip()
    cat3 = str(row["设备三级分类"] or "").strip()
    remark = str(row["备注"] or "").strip()
    orig_p = float(row["整机价格"] or 0.0)
    ml = model.lower()
    sl = ser.lower()
    mfr_l = mfr.lower()

    notes: list[str] = []
    if "micorosoft" in mfr_l:
        notes.append("厂商拼写笔误(Micorosoft→Microsoft)")
    if "kuberneters" in mfr_l or "kuberneters" in ml:
        notes.append("拼写笔误(Kuberneters→Kubernetes)")
    if "lunix" in ml:
        notes.append("型号拼写笔误(Lunix→Red Hat Enterprise Linux)")
    if "\xa0" in str(row["设备型号"]):
        notes.append("型号含不间断空格(\\xa0)")

    # -----------------------------------------------------------------------
    # A. 跨类硬件一体机待归并（3 条确凿硬件一体机 SKU）
    # -----------------------------------------------------------------------
    if model == "DN2-HW-APL":
        return {
            "nature": "跨类硬件一体机待归并",
            "in_pricing": "否",
            "family": "跨类硬件一体机",
            "tpl_id": "",
            "edition": "Hardware Appliance",
            "lic_mode": "软硬一体机整机SKU",
            "metric": "按台(整机硬件)",
            "std_scope": "跨类硬件一体机，应归入网络设备SDN控制器一体机",
            "group_key": ("跨类硬件一体机", mfr, "Cisco DNA Center Appliance"),
            "group_title": "Cisco DNA Center 硬件一体机 (DN2-HW-APL)",
            "data_note": "【跨类错分】DN2-HW-APL 为思科 DNA Center 物理服务器硬件一体机 SKU，待归并至网络设备库",
        }
    if model == "Command Center-G1":
        return {
            "nature": "跨类硬件一体机待归并",
            "in_pricing": "否",
            "family": "跨类硬件一体机",
            "tpl_id": "",
            "edition": "Hardware Appliance G1",
            "lic_mode": "软硬一体机整机SKU",
            "metric": "按台(整机硬件)",
            "std_scope": "跨类硬件一体机，应归入其它设备KVM集中管理网关",
            "group_key": ("跨类硬件一体机", mfr, "CC-SG Hardware Appliance"),
            "group_title": "力登 CC-SG G1 硬件管理一体机 (对照 E1 为虚拟化软件版)",
            "data_note": "【跨类错分】Command Center-G1 为物理硬件设备(E1为软件虚拟化版)，待归并至其它设备库",
        }
    if model == "iVMS-4000A-S2/Pro":
        return {
            "nature": "跨类硬件一体机待归并",
            "in_pricing": "否",
            "family": "跨类硬件一体机",
            "tpl_id": "",
            "edition": "综合平台一体机",
            "lic_mode": "软硬一体机整机SKU",
            "metric": "按台(整机硬件)",
            "std_scope": "原备注已写明「互联综合平台一体机」，属软硬一体设备",
            "group_key": ("跨类硬件一体机", mfr, "iVMS 一体机"),
            "group_title": "海康威视 iVMS-4000A-S2/Pro 互联综合平台硬件一体机",
            "data_note": "【跨类错分】原备注明确为「互联综合平台一体机」，非纯软件授权，待归并至硬件一体机",
        }

    # -----------------------------------------------------------------------
    # B. 随硬件附带·不独立计价（苹果全系58 + Android 26 + 网络安全内置NOS 9 + DSP内核1 = 94 条）
    # -----------------------------------------------------------------------
    if cat3 == "macOS操作系统" or "苹果/apple" in mfr_l:
        sub_os = "Apple移动终端系统(iOS/iPadOS/watchOS/tvOS)" if any(k in sl for k in ("ios", "ipados", "tvos", "watchos")) else "Apple桌面系统(macOS/OS X)"
        return {
            "nature": "随硬件附带·不独立计价",
            "in_pricing": "否",
            "family": "随硬件附带系统",
            "tpl_id": "",
            "edition": ser,
            "lic_mode": "随Apple硬件免费附带",
            "metric": "不单独售卖License",
            "std_scope": "随Mac/iPhone/iPad/Apple Watch/Apple TV硬件附带，无独立商业软件维保",
            "group_key": ("随硬件附带系统", mfr, sub_os),
            "group_title": f"Apple {sub_os}（随硬件捆绑，不单独售卖许可）",
            "data_note": "【随硬件捆绑】原表统一填12,500/25,000元失真；Apple系统不脱离硬件单独售卖或做DC软件维保",
        }
    if sl == "android" or ml.startswith("android"):
        return {
            "nature": "随硬件附带·不独立计价",
            "in_pricing": "否",
            "family": "随硬件附带系统",
            "tpl_id": "",
            "edition": "Android AOSP/终端系统",
            "lic_mode": "开源AOSP/随移动终端附带",
            "metric": "不单独售卖License",
            "std_scope": "移动智能终端操作系统，原表挂在Linux(PC)下填5,000元，不独立计价",
            "group_key": ("随硬件附带系统", mfr, "Google Android"),
            "group_title": "Google Android 移动终端操作系统 (1.0~13)",
            "data_note": "【随终端附带】移动终端系统，且错挂在「Linux操作系统(PC)」分类下，不独立计价",
        }
    hw_nos_models = {
        "Huawei VRP", "Brocade OS", "Dell EMC OS", "Arista EOS",
        "FortiOS", "Palo Alto PAN-OS", "Cisco IOS", "Juniper Junos", "RouterOS", "RTOS/TMS320",
    }
    if model in hw_nos_models:
        return {
            "nature": "随硬件附带·不独立计价",
            "in_pricing": "否",
            "family": "随硬件附带系统",
            "tpl_id": "",
            "edition": "设备内置专有系统/固件",
            "lic_mode": "随网络/安全/DSP硬件附带",
            "metric": "纳入对应硬件整机维保",
            "std_scope": "交换机/路由器/防火墙/DSP内置操作系统，维保已含在对应硬件设备中",
            "group_key": ("随硬件附带系统", mfr, model),
            "group_title": f"{mfr.split('/')[0]} {model} 设备内置操作系统",
            "data_note": "【硬件内置NOS】不脱离交换机/防火墙/SAN硬件单独做三方软件维保，避免与硬件重复计费",
        }

    # -----------------------------------------------------------------------
    # C. 操作系统（其余可独立定价项：商业OS vs 开源Linux/BSD/RTOS）
    # -----------------------------------------------------------------------
    if cat2 == "操作系统":
        # 1) Windows Server (50 rows, 注意其中混入 1 条 Windows 2000 Professional!)
        if cat3 == "Windows操作系统":
            if "professional" in ml:
                notes.append("原表混入Windows Server分类，实为桌面版Windows 2000 Pro")
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业操作系统", "tpl_id": "T-SW-OS-DESK-COM",
                    "edition": "Professional 桌面专业版", "lic_mode": "永久许可(OEM/批量Volume)",
                    "metric": "每台终端(Per Seat)", "std_scope": "1台终端商业许可",
                    "group_key": ("商业操作系统", mfr, "Windows Desktop Pro/Enterprise"),
                    "group_title": "Microsoft Windows 桌面商业版 (Pro / Enterprise)",
                    "data_note": "；".join(notes),
                }
            if any(k in ml for k in ("datacenter", "enterprise", "hpc", "itanium", "advanced server")):
                ed = "Datacenter / Enterprise 高配版"
                tpl = "T-SW-OS-WIN-DC"
                g_name = "Windows Server Datacenter / Enterprise (高配虚拟化版)"
            elif any(k in ml for k in ("essentials", "foundation", "web", "small business", "multipoint")):
                ed = "Essentials / Foundation / Web 基础版"
                tpl = "T-SW-OS-WIN-ESS"
                g_name = "Windows Server Essentials / Foundation / Web (分支基础版)"
            else:
                ed = "Standard 标准版"
                tpl = "T-SW-OS-WIN-STD"
                g_name = "Windows Server Standard (标准生产版)"
            notes.append("原表不分Standard/Datacenter/Web统一填25,000元，已按真实版本档次拆分")
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "商业操作系统", "tpl_id": tpl,
                "edition": ed, "lic_mode": "永久许可(Per Core) + 可选SA软件保障",
                "metric": "每2核包(最低每CPU 8核/每机16核)", "std_scope": "双路16核标准服务器起配",
                "group_key": ("商业操作系统", mfr, g_name),
                "group_title": f"Microsoft {g_name}",
                "data_note": "；".join(notes),
            }

        # 2) Windows PC (50 rows)
        if cat3 == "Windows操作系统（PC）":
            ed = "Enterprise/Pro 商业桌面版" if any(k in ml for k in ("enterprise", "pro", "business", "ultimate")) else "桌面标准/家庭历史版"
            notes.append("原表统一填5,000元偏高，修正为单终端企业桌面许可口径")
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "商业操作系统", "tpl_id": "T-SW-OS-DESK-COM",
                "edition": ed, "lic_mode": "永久许可(OEM/GGWA/批量许可)",
                "metric": "每台终端(Per Seat)", "std_scope": "1台终端标准商业许可",
                "group_key": ("商业操作系统", mfr, "Windows Desktop OS"),
                "group_title": "Microsoft Windows 桌面操作系统 (XP/7/8/10/11)",
                "data_note": "；".join(notes),
            }

        # 3) Linux PC（剩余 2 条：统信桌面V20、麒麟桌面V10 SP1）
        if cat3 == "Linux操作系统（PC）":
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "商业操作系统", "tpl_id": "T-SW-OS-DESK-COM",
                "edition": "信创桌面商业版", "lic_mode": "永久场地/单机商业授权",
                "metric": "每台终端(Per Seat)", "std_scope": "1台信创桌面终端标准商业授权",
                "group_key": ("商业操作系统", mfr, "信创桌面操作系统"),
                "group_title": f"{mfr.split('/')[0]} 信创桌面操作系统 ({model})",
                "data_note": "国产信创商业桌面OS；原表填5,000元/套偏高，按单终端商业授权校准",
            }

        # 4) Linux 服务器操作系统（商业发行版 vs 开源社区版）
        if cat3 == "Linux操作系统":
            # SUSE SLED (Desktop 混在 Linux操作系统里共 17 条!) vs SLES (Server 20 条)
            if "suse" in mfr_l:
                if "desktop" in ml:
                    notes.append("原表将SUSE桌面版(SLED)混入服务器Linux且填25,000元，已纠偏至商业桌面OS模板")
                    return {
                        "nature": "商业授权软件", "in_pricing": "是",
                        "family": "商业操作系统", "tpl_id": "T-SW-OS-DESK-COM",
                        "edition": "SUSE Linux Enterprise Desktop (SLED)",
                        "lic_mode": "年度商业订阅(1Y/3Y Subscription)",
                        "metric": "每台桌面工作站(Per Workstation)",
                        "std_scope": "1台企业桌面Linux订阅",
                        "group_key": ("商业操作系统", mfr, "SUSE SLED Desktop"),
                        "group_title": "SUSE Linux Enterprise Desktop (SLED 10~15)",
                        "data_note": "；".join(notes),
                    }
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业操作系统", "tpl_id": "T-SW-OS-LNX-SUB",
                    "edition": "SUSE Linux Enterprise Server (SLES)",
                    "lic_mode": "年度商业订阅(1-2 Sockets物理机或1-2 VMs)",
                    "metric": "每双路物理机订阅(1-2 Sockets)",
                    "std_scope": "1台双路物理服务器标准商业订阅",
                    "group_key": ("商业操作系统", mfr, "SUSE SLES Server"),
                    "group_title": "SUSE Linux Enterprise Server (SLES 8~15)",
                    "data_note": "商业企业级Linux订阅",
                }

            # Red Hat: RHEL (56 rows) vs CentOS (67 rows) vs Fedora (38 rows)
            if "red hat" in mfr_l:
                if sl in ("centos", "fedora core"):
                    distro = "CentOS Linux / CentOS Stream" if sl == "centos" else "Fedora Linux 社区版"
                    return {
                        "nature": "开源软件·支持基准", "in_pricing": "是",
                        "family": "开源软件支持基准", "tpl_id": "T-SW-OSS-OS-SRV",
                        "edition": "Community 社区开源版",
                        "lic_mode": "开源免费(GPL) + 三方商业技术支持",
                        "metric": "每台双路服务器节点(支持基数)",
                        "std_scope": "开源无原厂许可费，按1台双路节点技术支持基准计价",
                        "group_key": ("开源软件支持基准", mfr, distro),
                        "group_title": f"{distro}（开源无原厂License费·三方支持基准）",
                        "data_note": f"【开源社区版】原表填25,000元；{distro}无原厂授权费(CentOS 7/8已停服EOL)，按支持基准口径计价",
                    }
                if any(k in ml for k in ("sap", "system z", "scientific")):
                    return {
                        "nature": "商业授权软件", "in_pricing": "是",
                        "family": "商业操作系统", "tpl_id": "T-SW-OS-LNX-SAP",
                        "edition": "RHEL for SAP / System z 专用增强版",
                        "lic_mode": "年度商业订阅(Standard/Premium Subscription)",
                        "metric": "每双路物理机 / 每IBM Z IFL引擎",
                        "std_scope": "1套SAP/HANA/大型机专用版订阅+HA组件",
                        "group_key": ("商业操作系统", mfr, "RHEL for SAP / IBM Z"),
                        "group_title": "Red Hat Enterprise Linux for SAP Solutions / IBM System z",
                        "data_note": "；".join(notes) if notes else "RHEL高价值行业专用订阅版",
                    }
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业操作系统", "tpl_id": "T-SW-OS-LNX-SUB",
                    "edition": "RHEL Server 标准/高级订阅版",
                    "lic_mode": "年度商业订阅(1-2 Sockets Standard/Premium)",
                    "metric": "每双路物理机订阅(1-2 Sockets)",
                    "std_scope": "1台双路物理服务器标准商业订阅",
                    "group_key": ("商业操作系统", mfr, "RHEL Server"),
                    "group_title": "Red Hat Enterprise Linux Server (RHEL 3~9)",
                    "data_note": "；".join(notes) if notes else "国际标杆企业级Linux订阅，优先采集1-2 Socket Standard/Premium官方目录价",
                }

            # Oracle Linux (42 rows): binaries free, Oracle Linux Premier Support per dual-socket system
            if "oracle" in mfr_l and "oracle linux" in sl:
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业操作系统", "tpl_id": "T-SW-OS-LNX-SUB",
                    "edition": "Oracle Linux Premier Support 商业支持版",
                    "lic_mode": "年度原厂支持订阅(Basic / Premier Support)",
                    "metric": "每台双路物理服务器(Per System/2 Sockets)",
                    "std_scope": "1台双路服务器Oracle Linux Premier商业订阅",
                    "group_key": ("商业操作系统", mfr, "Oracle Linux Support"),
                    "group_title": "Oracle Linux (4~8) Premier / Basic Support 官方订阅价目表",
                    "data_note": "Oracle官方公开Global Price List可直查Oracle Linux Basic/Premier每双路年订阅价(A级数据源)",
                }

            # 国产信创服务器 Linux：统信 UOS V20 / 银河麒麟 V3~V11
            if any(k in mfr_l for k in ("统信", "麒麟")):
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业操作系统", "tpl_id": "T-SW-OS-LNX-SUB",
                    "edition": "国产信创服务器企业版",
                    "lic_mode": "永久商业授权(含1-3年标准维保)",
                    "metric": "每套/每双路物理服务器(x86/ARM)",
                    "std_scope": "1台双路信创服务器永久许可标准包",
                    "group_key": ("商业操作系统", mfr, "信创服务器操作系统"),
                    "group_title": f"{mfr.split('/')[0]} 服务器操作系统 ({ser})",
                    "data_note": "国产信创主力服务器OS，可采央采/政采云公开目录成交价(A/B级)",
                }

            # 其余纯开源 Linux（Ubuntu 39、Arch 27、Debian 22、openEuler 1、Slackware 1、Linux Mint 1、OpenWrt 1）
            return {
                "nature": "开源软件·支持基准", "in_pricing": "是",
                "family": "开源软件支持基准", "tpl_id": "T-SW-OSS-OS-SRV",
                "edition": "LTS/Community 开源发行版",
                "lic_mode": "开源免费 + 可选商业/三方支持订阅(如Ubuntu Pro)",
                "metric": "每台双路服务器节点(支持基数)",
                "std_scope": "开源无原厂许可费，按1台双路服务器技术支持等效基数计价",
                "group_key": ("开源软件支持基准", "Canonical/Ubuntu" if "ubuntu" in ml or "乌班图" in mfr else mfr, ser),
                "group_title": f"{ser} 开源服务器操作系统（Ubuntu可同步核对Ubuntu Pro双路订阅价作参照）",
                "data_note": ("；".join(notes) + "；" if notes else "") + "【开源发行版】无强制原厂License费，按支持基准口径计价",
            }

        # 5) Unix操作系统（AIX 19、z/OS 1、HP-UX 1、Solaris 1 vs FreeBSD 79、OpenBSD 56、NetBSD 1）
        if cat3 == "Unix操作系统":
            if model == "Z/OS":
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业操作系统", "tpl_id": "T-SW-OS-MAINFRAME",
                    "edition": "IBM z/OS 大型机专有系统",
                    "lic_mode": "月度许可费(MLC/AWLC)或Tailored Fit计费",
                    "metric": "系统底座 + MSU(百万服务单元/小时)",
                    "std_scope": "1套z/OS底座 + 40 MSU标准生产容量年化等效价",
                    "group_key": ("商业操作系统", mfr, "IBM z/OS"),
                    "group_title": "IBM z/OS 大型机操作系统 (MLC / MSU 授权体系)",
                    "data_note": "原表挂在Unix下(备注大型机操作系统)，按IBM Z专属MSU容量模型计价",
                }
            if any(k in ml for k in ("aix", "hp-un", "solaris")):
                extra = "【型号笔误】HP-UN 实为 HPE HP-UX 操作系统" if model == "HP-UN" else "商业小型机专有Unix操作系统"
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业操作系统", "tpl_id": "T-SW-OS-UNIX",
                    "edition": "Enterprise 小型机商业版",
                    "lic_mode": "按处理器物理核授权(Per Processor Core) + SWMA维保",
                    "metric": "系统底座 + 每激活物理核(Per Core)",
                    "std_scope": "单分区底座 + 标配4核授权(规模参考16核)",
                    "group_key": ("商业操作系统", mfr, ser),
                    "group_title": f"{mfr.split('/')[0]} {ser} 小型机商业 Unix 操作系统",
                    "data_note": extra,
                }
            # FreeBSD / OpenBSD / NetBSD
            return {
                "nature": "开源软件·支持基准", "in_pricing": "是",
                "family": "开源软件支持基准", "tpl_id": "T-SW-OSS-OS-SRV",
                "edition": "BSD 开源社区发行版",
                "lic_mode": "BSD开源许可(免费) + 三方商业技术支持",
                "metric": "每台双路服务器节点(支持基数)",
                "std_scope": "开源无原厂许可费，按1台双路服务器支持基准计价",
                "group_key": ("开源软件支持基准", mfr, ser),
                "group_title": f"{ser} 开源 BSD 操作系统（原厂许可0元·支持基准口径）",
                "data_note": "【开源BSD社区版】原表79条FreeBSD/56条OpenBSD统一填25,000元，已纠偏为开源支持基准",
            }

        # 6) 嵌入式系统（VxWorks / QNX / Micrium uC-OS 商业 vs FreeRTOS / RT Linux 开源）
        if cat3 == "嵌入式系统":
            if any(k in ml for k in ("freertos", "rt linux")):
                return {
                    "nature": "开源软件·支持基准", "in_pricing": "是",
                    "family": "开源软件支持基准", "tpl_id": "T-SW-OSS-RTOS",
                    "edition": "开源实时内核(MIT/GPL)",
                    "lic_mode": "开源免费 + 商业长期支持版本(如SafeRTOS/技术支持)",
                    "metric": "每套嵌入式平台支持包",
                    "std_scope": "开源无原厂许可费，按单平台技术支持基准计价",
                    "group_key": ("开源软件支持基准", mfr, ser),
                    "group_title": f"{ser} 开源嵌入式实时系统",
                    "data_note": "【开源RTOS】MIT/GPL开源内核，无原厂License费",
                }
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "商业操作系统", "tpl_id": "T-SW-OS-RTOS-COM",
                "edition": "商业安全认证级RTOS",
                "lic_mode": "开发席位订阅(Seat) + 运行时目标板版税(Royalty)",
                "metric": "每套开发席位及基础运行时包",
                "std_scope": "1套商业RTOS开发席位与标准运行时授权包",
                "group_key": ("商业操作系统", mfr, ser),
                "group_title": f"{mfr.split('/')[0]} {ser} 商业实时嵌入式操作系统",
                "data_note": "工业/车规/军工级商业闭源RTOS",
            }

    # -----------------------------------------------------------------------
    # D. 基础软件（167 条：数据库 123、中间件 23、虚拟化/超融合 15、云原生/私有云/大数据 5、动环监控 1）
    # -----------------------------------------------------------------------
    if cat2 == "基础软件":
        if cat3 == "数据库":
            # 开源数据库（PostgreSQL 24、MongoDB 14、MySQL 11、MariaDB 1、Hbase 1）
            if sl == "postgresql":
                return {
                    "nature": "开源软件·支持基准", "in_pricing": "是",
                    "family": "开源软件支持基准", "tpl_id": "T-SW-OSS-DB",
                    "edition": "PostgreSQL 开源社区版",
                    "lic_mode": "PostgreSQL开源许可(免费) + 企业高可用技术支持",
                    "metric": "每套双路主从数据库实例(支持基数)",
                    "std_scope": "开源无原厂许可费，按1套生产主从实例支持基数计价",
                    "group_key": ("开源软件支持基准", "PostgreSQL社区(原表误标IBM)", "PostgreSQL"),
                    "group_title": "PostgreSQL 开源关系型数据库 (6.0~14，原表厂商误填IBM)",
                    "data_note": "【厂商归属错误+开源】PostgreSQL属PGDG全球开源社区，原表24条全部误挂IBM且填15万元",
                }
            if sl in ("mongodb", "mysql", "mariadb", "hbase"):
                extra_map = {
                    "mongodb": "MongoDB社区版开源免费(SSPL)；可同步采MongoDB Enterprise Advanced商业订阅价对照",
                    "mysql": "MySQL Community GPL开源免费；可同步采Oracle GPL中MySQL Enterprise Edition(1-4 Socket)年订阅价对照",
                    "mariadb": "MariaDB Community开源免费；可对照MariaDB Enterprise订阅",
                    "hbase": "Apache HBase 分布式列式开源数据库，无原厂许可费",
                }
                return {
                    "nature": "开源软件·支持基准", "in_pricing": "是",
                    "family": "开源软件支持基准", "tpl_id": "T-SW-OSS-DB",
                    "edition": f"{ser} 开源生产实例",
                    "lic_mode": "开源许可(免费) + 企业级DBA技术支持订阅",
                    "metric": "每套双路主从数据库实例(支持基数)",
                    "std_scope": "开源无原厂许可费，按1套生产数据库实例支持基数计价",
                    "group_key": ("开源软件支持基准", mfr, ser),
                    "group_title": f"{ser} 开源数据库技术支持与商业企业版对照",
                    "data_note": extra_map[sl],
                }
            # 云数据库 RDS
            if model == "RDS" or "阿里云" in mfr:
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业数据库", "tpl_id": "T-SW-DB-CLOUD",
                    "edition": "高可用主备版(Cloud PaaS)",
                    "lic_mode": "包年包月云实例订阅",
                    "metric": "每套高可用实例(8C32G基准)",
                    "std_scope": "1套8C32G高可用主备云数据库年订阅等效基准",
                    "group_key": ("商业数据库", mfr, "阿里云RDS"),
                    "group_title": "阿里云 RDS 云数据库高可用实例目录价",
                    "data_note": "公有云/专有云托管数据库服务，官网包年目录价公开透明(A级)",
                }
            # 国产商业数据库：GaussDB / 达梦 DM
            if any(k in mfr_l for k in ("华为", "达梦")):
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业数据库", "tpl_id": "T-SW-DB-DOM",
                    "edition": "企业版(主备/分布式)",
                    "lic_mode": "永久商业许可(按CPU路数或核数) + 原厂维保",
                    "metric": "引擎底座 + 每颗物理CPU(Socket)",
                    "std_scope": "企业版底座 + 标配双路(2颗CPU)生产授权",
                    "group_key": ("商业数据库", mfr, ser),
                    "group_title": f"{mfr.split('/')[0]} {ser} 企业级关系型数据库",
                    "data_note": "国产核心信创数据库，可采央采/政采公开目录单CPU或双路套价",
                }
            # Oracle 细分：RAC (2条) vs OGG/Data Guard (3条) vs Oracle Database EE (15条)
            if "oracle" in mfr_l:
                if re.search(r"\brac\b", ml) or "real application clusters" in ml:
                    return {
                        "nature": "商业授权软件", "in_pricing": "是",
                        "family": "商业数据库", "tpl_id": "T-SW-DB-RAC",
                        "edition": "Enterprise Edition + RAC 集群版",
                        "lic_mode": "永久许可(Processor × Core Factor 0.5) + 22%年技术支持",
                        "metric": "数据库Processor许可 + RAC选件Processor许可",
                        "std_scope": "双节点共16物理核(8 Processor EE + 8 Processor RAC)",
                        "group_key": ("商业数据库", mfr, "Oracle Database RAC"),
                        "group_title": "Oracle Database Enterprise Edition + Real Application Clusters (RAC)",
                        "data_note": "Oracle Global Price List公开价(EE $47,500/Proc + RAC $23,000/Proc，A级)",
                    }
                if any(k in ml for k in ("ogg", "golden gate", "data guard")):
                    return {
                        "nature": "商业授权软件", "in_pricing": "是",
                        "family": "商业数据库", "tpl_id": "T-SW-DB-REPL",
                        "edition": "实时日志复制/异地容灾选件",
                        "lic_mode": "永久许可(Per Processor) + 22%年技术支持",
                        "metric": "源端+目标端 Processor 核数折算许可",
                        "std_scope": "源端4核 + 目标端4核(共8物理核/4 Processor)",
                        "group_key": ("商业数据库", mfr, "Oracle GoldenGate / Active Data Guard"),
                        "group_title": "Oracle GoldenGate (OGG) / Active Data Guard 数据复制软件",
                        "data_note": "Oracle Global Price List公开目录价(OGG $17,500/Proc, ADG $11,500/Proc，A级)",
                    }
            # Oracle DB / IBM DB2 / Microsoft SQL Server / SAP Sybase ASE
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "商业数据库", "tpl_id": "T-SW-DB-ENT-INTL",
                "edition": "Enterprise 企业标准版",
                "lic_mode": "永久许可(Per Core / PVU / Processor) + 年维保",
                "metric": "引擎底座 + 每2物理核包(2-Core Pack)",
                "std_scope": "企业版单实例底座 + 标配8物理核(4×2核包)授权",
                "group_key": ("商业数据库", mfr, ser),
                "group_title": f"{mfr.split('/')[0]} {ser} 商业企业级关系型数据库",
                "data_note": ("；".join(notes) + "；" if notes else "") + "国际主流商业数据库，按Per Core / PVU / Processor核数公开目录价校准",
            }

        if cat3 == "中间件":
            com_mw_models = {
                "IBM MQ", "WAS", "Websphere Application Server", "WebSphere",
                "Microsoft BizTalk Server", "Oracle Tuxedo", "WebLogic", "JBoss EAP",
            }
            if model in com_mw_models:
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "商业中间件", "tpl_id": "T-SW-MW-ENT",
                    "edition": "Enterprise 企业版",
                    "lic_mode": "按处理器核/PVU永久许可或年订阅(JBoss EAP按16核订阅)",
                    "metric": "管理底座 + 每2物理核授权包",
                    "std_scope": "企业中间件底座 + 标配8核(4×2核包)生产授权",
                    "group_key": ("商业中间件", mfr, ser),
                    "group_title": f"{mfr.split('/')[0]} {ser} 商业企业级中间件",
                    "data_note": "商业中间件核心产品(Oracle GPL / IBM PVU / Red Hat 16-Core订阅可查)",
                }
            extra_mw = "【注意区分】IBM名下JBoss为早期开源社区版(商业版为红帽JBoss EAP)" if model == "JBoss" else (
                "【注意性质】gRPC为开源RPC通信框架库而非独立中间件进程，按开源支持包兜底或后续评估归档" if model == "gRPC" else "开源中间件/消息队列/缓存组件，无原厂License费"
            )
            return {
                "nature": "开源软件·支持基准", "in_pricing": "是",
                "family": "开源软件支持基准", "tpl_id": "T-SW-OSS-MW",
                "edition": "Open-Source 开源社区版",
                "lic_mode": "Apache/BSD/MIT开源免费 + 企业技术支持订阅",
                "metric": "每套生产中间件实例(支持基数)",
                "std_scope": "开源无原厂许可费，按2节点高可用中间件支持基数计价",
                "group_key": ("开源软件支持基准", mfr, ser),
                "group_title": f"{ser} 开源中间件/消息/缓存技术支持基准",
                "data_note": extra_mw,
            }

        if cat3 == "虚拟化/超融合":
            if model == "KVM虚拟化":
                return {
                    "nature": "开源软件·支持基准", "in_pricing": "是",
                    "family": "开源软件支持基准", "tpl_id": "T-SW-OSS-CLOUD",
                    "edition": "Linux KVM 开源虚拟化内核",
                    "lic_mode": "GPL开源免费 + 商业虚拟化运维支持",
                    "metric": "控制平面 + 每4台虚拟化宿主机包",
                    "std_scope": "开源无原厂许可费，按1套管理面+4台KVM宿主机支持基数计价",
                    "group_key": ("开源软件支持基准", mfr, "Linux KVM"),
                    "group_title": "Red Hat / Linux KVM 开源服务器虚拟化",
                    "data_note": "原生KVM随Linux内核开源免费(红帽商业版RHV已停售转OpenShift Virtualization)",
                }
            if any(k in ml for k in ("horizon", "xendesktop", "citrix")):
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "虚拟化与超融合软件", "tpl_id": "T-SW-VIRT-VDI",
                    "edition": "VDI 桌面与应用虚拟化企业版",
                    "lic_mode": "按并发用户(CCU)或具名用户(Named User)订阅/许可",
                    "metric": "VDI平台底座 + 每10并发用户(10-CCU)包",
                    "std_scope": "VDI管理底座 + 标配50并发用户(5×10CCU)",
                    "group_key": ("虚拟化与超融合软件", mfr, ser),
                    "group_title": f"{mfr.split('/')[0]} {ser} ({model}) VDI 桌面虚拟化软件",
                    "data_note": f"【原表口径混乱已纠偏】原表填{orig_p:,.0f}元(XenDesktop 180元/Horizon 2400元系单点价，Citrix 65000元系整包价)，统一校准为50并发标准包",
                }
            if "vcenter" in ml:
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "虚拟化与超融合软件", "tpl_id": "T-SW-VIRT-MGR",
                    "edition": "vCenter Server Standard 企业管理版",
                    "lic_mode": "按管理Server实例授权(现Broadcom已并入vSphere Foundation订阅)",
                    "metric": "每套vCenter管理实例 + 受管宿主机",
                    "std_scope": "1套vCenter实例 + 1台双路基础宿主授权",
                    "group_key": ("虚拟化与超融合软件", mfr, "VMware vCenter"),
                    "group_title": "VMware vCenter Server 虚拟化集中管理软件",
                    "data_note": "独立集中管理实例软件",
                }
            if any(k in ml for k in ("esxi", "vsphere", "hyper-v", "fusioncompute")):
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "虚拟化与超融合软件", "tpl_id": "T-SW-VIRT-SRV",
                    "edition": "服务器虚拟化企业版",
                    "lic_mode": "按物理CPU路数(Per Socket)或物理核(Per Core最低16核/CPU)订阅",
                    "metric": "每台双路虚拟化宿主机",
                    "std_scope": "标配2台双路虚拟化宿主机最小HA套件",
                    "group_key": ("虚拟化与超融合软件", mfr, ser),
                    "group_title": f"{mfr.split('/')[0]} {model.strip()} 服务器虚拟化软件",
                    "data_note": ("【原表口径异常已纠偏】FusionCompute原价仅填900元(远低于双路商业授权价)；" if orig_p < 5000 else "") + ("；".join(notes) if notes else "商业服务器虚拟化宿主软件"),
                }
            # 超融合软件栈：SmartX / Nutanix / H3C UIS / 深信服超融合 / 华为 FusionCube·FusionSphere
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "虚拟化与超融合软件", "tpl_id": "T-SW-VIRT-HCI",
                "edition": "HCI 超融合核心软件企业版(纯软件口径)",
                "lic_mode": "按物理节点(Per Node)或处理器核数(Per Core)软件许可",
                "metric": "每台双路超融合节点纯软件许可",
                "std_scope": "1节点双路超融合纯软件栈(不含x86服务器硬件，硬件已在一体机模型单独核算)",
                "group_key": ("虚拟化与超融合软件", mfr, ser),
                "group_title": f"{mfr.split('/')[0]} {ser} 超融合纯软件授权",
                "data_note": "【严防软硬重算】本条仅核算纯超融合软件License(不含服务器硬件，硬件一体机见主机库T-APP-HCI-*)",
            }

        if cat3 in ("云原生", "私有云平台", "大数据"):
            return {
                "nature": "开源软件·支持基准", "in_pricing": "是",
                "family": "开源软件支持基准", "tpl_id": "T-SW-OSS-CLOUD",
                "edition": "开源集群平台社区版",
                "lic_mode": "Apache 2.0开源免费 + 企业集群运维支持订阅",
                "metric": "集群控制平面 + 每4台工作节点支持包",
                "std_scope": "开源无原厂许可费，按1套控制面+4台工作节点支持基准计价",
                "group_key": ("开源软件支持基准", mfr, ser),
                "group_title": f"{ser} ({cat3}) 开源集群底座技术支持基准",
                "data_note": ("；".join(notes) + "；" if notes else "") + f"【开源底座】原表填{orig_p:,.0f}元(K8s/OpenStack填166.75万元系大型商业云整包交付价)，纠偏为开源集群支持基准",
            }

        if cat3 == "动环监控系统":
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "网络管控与运维软件", "tpl_id": "T-SW-OPS-ITOM",
                "edition": "机房动环监控中心软件版",
                "lic_mode": "平台软件底座 + 被监控设备/测点授权",
                "metric": "平台底座 + 每100监控测点/设备包",
                "std_scope": "1套动环监控软件底座 + 300测点包(需核实KC522S是否为硬件采集主机)",
                "group_key": ("网络管控与运维软件", mfr, ser),
                "group_title": "科华 KC522S 动环监控系统（核实纯软件平台 vs 硬件主机）",
                "data_note": "【跨二级分类冲突】「动环监控系统」同时出现在基础软件(科华KC522S)与应用软件(共济CM-DESK)，建议统一归应用软件",
            }

    # -----------------------------------------------------------------------
    # E. 应用软件（剩余 56 条：备份 9、存储双活/多路径 8、网络管控 33、运维/动环/安防/终端安全 6）
    # -----------------------------------------------------------------------
    if cat2 == "应用软件":
        if cat3 == "备份软件":
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "备份与存储软件", "tpl_id": "T-SW-BKP-ENT",
                "edition": "Enterprise 集中备份平台版",
                "lic_mode": "按前端受保护数据容量(Per FETB)或主控Server+客户端Agent模块计价",
                "metric": "主控Master底座 + 每10TB前端容量许可包",
                "std_scope": "1套主控Master底座 + 20TB前端全功能备份容量包(规模参考80TB)",
                "group_key": ("备份与存储软件", mfr, ser),
                "group_title": f"{mfr.split('/')[0]} {ser} 企业级备份与恢复软件",
                "data_note": "企业数据保护核心商业软件，优先采集Platform Base + Per Front-End TB目录价",
            }

        if cat3 in ("存储双活软件", "存储管理软件"):
            if model in ("PowerPath", "PowerPath/VE", "HDLM") or cat3 == "存储管理软件":
                extra_mp = "【原表价格异常已纠偏】HDS HDLM为存储多路径软件，原表误按GAD双活填50万元(对照PowerPath为6万元)" if model == "HDLM" else "主机端存储多路径负载均衡与故障切换软件"
                return {
                    "nature": "商业授权软件", "in_pricing": "是",
                    "family": "备份与存储软件", "tpl_id": "T-SW-STO-MP",
                    "edition": "企业主机多路径管理版",
                    "lic_mode": "按受管物理主机/ESXi宿主机套数(Per Host/Socket)永久许可",
                    "metric": "每台双路受管服务器主机许可",
                    "std_scope": "标配4台核心主机多路径许可包(规模参考16台主机)",
                    "group_key": ("备份与存储软件", mfr, f"{ser} 多路径软件"),
                    "group_title": f"{mfr.split('/')[0]} {model} 主机存储多路径管理软件",
                    "data_note": extra_mp,
                }
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "备份与存储软件", "tpl_id": "T-SW-STO-AA",
                "edition": "跨站点同步双活企业版",
                "lic_mode": "按存储阵列控制器对/引擎数或受管容量(TB)授权",
                "metric": "双活引擎底座 + 每对受管双控存储阵列包",
                "std_scope": "双站点双活底座 + 2对受管存储阵列授权(纯软件许可，不含VPLEX/SVC硬件引擎)",
                "group_key": ("备份与存储软件", mfr, ser),
                "group_title": f"{mfr.split('/')[0]} {ser} ({model}) 存储双活软件许可",
                "data_note": "【严防软硬重算】VPLEX/SVC仅核算双活/虚拟化软件许可，硬件引擎归存储设备库",
            }

        if cat3 == "网络管控&分析软件":
            comb = f"{model} {remark}".lower()
            if any(k in comb for k in ("dcn", "fabric", "数据中心")):
                tpl = "T-SW-NET-DCN"
                ed = "数据中心SDN控制器集群版"
                scope = "DCN Fabric控制器底座 + 800交换节点许可包"
                sub_g = "DCN数据中心控制器"
            elif any(k in comb for k in ("wan", "-ip", "广域", "super", "跨域")):
                tpl = "T-SW-NET-WAN"
                ed = "广域网/跨域SDN控制器版"
                scope = "广域/跨域SDN控制器底座 + 600受管网元许可包"
                sub_g = "WAN/IP广域跨域控制器"
            else:
                tpl = "T-SW-NET-CAMPUS"
                ed = "园区网络管控/准入/分析平台版"
                scope = "园区网管/SDN底座 + 500受管网元/终端许可包"
                sub_g = "园区网管与准入平台"
            extra_net = "【待核交付形态】AMP-5200需核实是深信服纯软件系统还是网管硬件一体机" if model == "AMP-5200" else (
                "【原备注笔误】迈普TAS流量审计分析系统原备注误写「虚拟化/超融合」" if "tas" in ml else "SDN网络控制器与智能分析商业软件"
            )
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "网络管控与运维软件", "tpl_id": tpl,
                "edition": ed,
                "lic_mode": "基础平台软件包 + 按受管设备数(AP/交换机/路由器)或终端数阶梯许可",
                "metric": "控制器底座 + 每100台受管网络设备包",
                "std_scope": scope,
                "group_key": ("网络管控与运维软件", mfr, sub_g),
                "group_title": f"{mfr.split('/')[0]} {sub_g} ({ser})",
                "data_note": extra_net,
            }

        if cat3 == "办公软件" or "symantec" in mfr_l:
            return {
                "nature": "商业授权软件", "in_pricing": "是",
                "family": "网络管控与运维软件", "tpl_id": "T-SW-SEC-EPP",
                "edition": "企业终端安全管理平台(SEPM)",
                "lic_mode": "按受保护终端数(Per Endpoint/Seat)年度订阅",
                "metric": "管理中心底座 + 每100台终端防护包",
                "std_scope": "管理中心底座 + 100台终端防护标准包",
                "group_key": ("网络管控与运维软件", mfr, "Symantec Endpoint Protection"),
                "group_title": "Symantec Endpoint Protection (SEP) 企业终端安全软件",
                "data_note": "【原表分类错位】Symantec Endpoint Protection实为终端防病毒/EDR安全软件，原表误归「办公软件」",
            }

        # 运维管理平台 (eSight x2, Command Center-E1) / 动环监控系统 (共济CM-DESK) / 智能安防平台 (海康IVMS-8700)
        return {
            "nature": "商业授权软件", "in_pricing": "是",
            "family": "网络管控与运维软件", "tpl_id": "T-SW-OPS-ITOM",
            "edition": "企业统一运维/动环/安防管理软件版",
            "lic_mode": "基础管理平台包 + 按被监控设备/点位/视频路数扩展授权",
            "metric": "管理平台底座 + 每100个被监控对象扩展包",
            "std_scope": "1套统一管理平台底座 + 300个被管对象标准包",
            "group_key": ("网络管控与运维软件", mfr, ser),
            "group_title": f"{mfr.split('/')[0]} {ser} ({model}) 综合管理平台软件",
            "data_note": "【跨二级分类提示】与基础软件下动环监控系统统一按ITOM/DCIM平台软件建模" if cat3 == "动环监控系统" else "企业级综合运维/安防管控纯软件平台(Command Center-E1为VMware虚拟化软件版)",
        }

    raise ValueError(f"Unclassified software row: {row.to_dict()}")


# ===========================================================================
# 六、Python 侧镜像核算（用于校验与生成静态概览对照）
# ===========================================================================
def build_python_mirror() -> tuple[dict[str, float], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    param_map = {name: val for _, name, _, val, _, _ in PARAMS}
    part_map: dict[str, dict[str, Any]] = {}
    for pn, pcls, desc, apply_bc, p_name, metric, p_nat, note in PARTS:
        part_map[pn] = {
            "pn": pn, "part_class": pcls, "desc": desc,
            "apply_bc": apply_bc == "是", "param_name": p_name,
            "unit_price": param_map[p_name], "metric": metric,
            "nature": p_nat, "note": note,
        }
    tpl_map: dict[str, dict[str, Any]] = {}
    for tid, fam, tname, nat, metric, std_s, full_s, bom in TEMPLATES_DEF:
        base_std = gen_std = base_full = gen_full = 0.0
        for pn, sq, fq, _ in bom:
            up = part_map[pn]["unit_price"]
            if part_map[pn]["apply_bc"]:
                base_std += up * sq
                base_full += up * fq
            else:
                gen_std += up * sq
                gen_full += up * fq
        tpl_map[tid] = {
            "tid": tid, "family": fam, "name": tname, "nature": nat,
            "metric": metric, "std_scope": std_s, "full_scope": full_s,
            "base_std": base_std, "gen_std": gen_std,
            "base_full": base_full, "gen_full": gen_full,
            "anchor_std": int(round((base_std + gen_std) / 100.0) * 100),
            "anchor_full": int(round((base_full + gen_full) / 100.0) * 100),
            "bom": bom,
        }
    return param_map, part_map, tpl_map


# ===========================================================================
# 七、Excel 公共样式工具
# ===========================================================================
THIN_BORDER = Border(
    left=Side(style="thin", color="D9E1F2"),
    right=Side(style="thin", color="D9E1F2"),
    top=Side(style="thin", color="D9E1F2"),
    bottom=Side(style="thin", color="D9E1F2"),
)


def apply_header_style(ws, row_idx: int, widths: list[int], color_ranges: list[tuple[int, int, str]] | None = None):
    font_hdr = Font(name="Microsoft YaHei", bold=True, color="FFFFFF", size=10)
    default_fill = PatternFill("solid", fgColor="1E3A5F")
    max_col = ws.max_column
    for c in range(1, max_col + 1):
        cell = ws.cell(row_idx, c)
        cell.font = font_hdr
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        fill = default_fill
        if color_ranges:
            for c_start, c_end, hex_c in color_ranges:
                if c_start <= c <= c_end:
                    fill = PatternFill("solid", fgColor=hex_c)
                    break
        cell.fill = fill
    ws.row_dimensions[row_idx].height = 28
    for idx, w in enumerate(widths, start=1):
        if idx <= max_col:
            ws.column_dimensions[get_column_letter(idx)].width = w


def sanitize_str(s: Any) -> str:
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    txt = str(s).replace("\xa0", " ").strip()
    return "".join(ch for ch in txt if ord(ch) >= 32 or ch in "\t\n\r")


# ===========================================================================
# 八、主构建流程
# ===========================================================================
def main():
    TASK_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    df_all = pd.read_excel(DC_XLSX)
    df_sw = df_all[df_all["设备一级分类"] == "软件"].copy()
    assert len(df_sw) == 925, f"Expected 925 software rows, got {len(df_sw)}"

    param_map, part_map, tpl_map = build_python_mirror()

    # 厂商集合与梯队表（按在库条数降序）
    mfr_counts = df_sw["厂商"].value_counts()
    vendors_list: list[tuple[str, str, float, str]] = []
    vendor_coef_map: dict[str, float] = {}
    for mfr_name in mfr_counts.index:
        mfr_s = str(mfr_name).strip()
        tier_lbl, coef, v_note = infer_vendor_tier(mfr_s)
        vendors_list.append((mfr_s, tier_lbl, coef, v_note))
        vendor_coef_map[mfr_s] = coef

    # 逐条分类并分配采集组 ID
    records: list[dict[str, Any]] = []
    group_bucket: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)

    for seq, (orig_idx, row) in enumerate(df_sw.iterrows(), start=1):
        info = classify_software_row(row)
        mfr_s = sanitize_str(row["厂商"])
        ser_s = sanitize_str(row["设备系列"])
        mod_s = sanitize_str(row["设备型号"])
        scen_s = sanitize_str(row["业务场景"])
        cat1_s = sanitize_str(row["设备一级分类"])
        cat2_s = sanitize_str(row["设备二级分类"])
        cat3_s = sanitize_str(row["设备三级分类"])
        rem_s = sanitize_str(row["备注"])
        orig_p = float(row["整机价格"] or 0.0)
        grade_s = sanitize_str(row["设备档次"])

        coef = vendor_coef_map[mfr_s]
        tid = info["tpl_id"]
        if info["in_pricing"] == "是" and tid in tpl_map:
            tp = tpl_map[tid]
            std_p = int(round((tp["base_std"] * coef + tp["gen_std"]) / 100.0) * 100)
            full_p = int(round((tp["base_full"] * coef + tp["gen_full"]) / 100.0) * 100)
            ratio = round(std_p / orig_p, 3) if orig_p > 0 else None
            basis_tag = (
                "开源无原厂许可费·支持基准口径"
                if info["nature"] == "开源软件·支持基准"
                else "商业软件基础包+授权单元基准口径"
            )
        else:
            std_p = None
            full_p = None
            ratio = None
            basis_tag = info["nature"]

        rec = {
            "seq": seq,
            "std_id": f"SW-{seq:05d}",
            "orig_row": int(orig_idx) + 2,
            "mfr": mfr_s,
            "series": ser_s,
            "model": mod_s,
            "raw_model": str(row["设备型号"] or ""),
            "scenario": scen_s,
            "cat1": cat1_s,
            "cat2": cat2_s,
            "cat3": cat3_s,
            "remark": rem_s,
            "orig_price": orig_p,
            "grade": grade_s,
            "nature": info["nature"],
            "in_pricing": info["in_pricing"],
            "family": info["family"],
            "tpl_id": tid,
            "edition": info["edition"],
            "lic_mode": info["lic_mode"],
            "metric": info["metric"],
            "std_scope": info["std_scope"],
            "group_key": info["group_key"],
            "group_title": info["group_title"],
            "data_note": info["data_note"],
            "vendor_coef": coef if info["in_pricing"] == "是" else None,
            "py_std_price": std_p,
            "py_full_price": full_p,
            "py_ratio": ratio,
            "basis_tag": basis_tag,
        }
        records.append(rec)
        group_bucket[info["group_key"]].append(rec)

    # 给产品版本采集组排序并分配稳定 GRP-SW-xxx ID
    def _group_priority(g_key: tuple[str, str, str], items: list[dict[str, Any]]) -> str:
        nat = items[0]["nature"]
        max_p = max(x["orig_price"] for x in items)
        cnt = len(items)
        if nat in ("随硬件附带·不独立计价", "跨类硬件一体机待归并"):
            return "P3"
        if nat == "商业授权软件" and (max_p >= 150_000 or cnt >= 10 or items[0]["cat2"] in ("基础软件", "应用软件")):
            return "P1"
        if nat == "商业授权软件" or cnt >= 15 or max_p >= 100_000:
            return "P2"
        return "P3"

    prio_rank = {"P1": 0, "P2": 1, "P3": 2}
    sorted_groups = sorted(
        group_bucket.items(),
        key=lambda kv: (
            prio_rank[_group_priority(kv[0], kv[1])],
            0 if kv[1][0]["nature"] == "商业授权软件" else (1 if kv[1][0]["nature"] == "开源软件·支持基准" else 2),
            -len(kv[1]),
            -max(x["orig_price"] for x in kv[1]),
            kv[0][1],
        ),
    )

    group_id_map: dict[tuple[str, str, str], str] = {}
    group_rows_meta: list[dict[str, Any]] = []
    for g_idx, (g_key, items) in enumerate(sorted_groups, start=1):
        gid = f"GRP-SW-{g_idx:03d}"
        group_id_map[g_key] = gid
        prio = _group_priority(g_key, items)
        for it in items:
            it["group_id"] = gid
            it["prio"] = prio
        sample_models = " / ".join(dict.fromkeys(x["model"] for x in items[:5]))
        if len(items) > 5:
            sample_models += f" 等{len(items)}个版本"
        std_prices = [x["py_std_price"] for x in items if x["py_std_price"] is not None]
        group_rows_meta.append({
            "gid": gid,
            "prio": prio,
            "nature": items[0]["nature"],
            "in_pricing": items[0]["in_pricing"],
            "cat2": items[0]["cat2"],
            "cat3": "/".join(dict.fromkeys(x["cat3"] for x in items)),
            "mfr": items[0]["mfr"],
            "group_title": items[0]["group_title"],
            "count": len(items),
            "sample_models": sample_models,
            "edition": items[0]["edition"],
            "lic_mode": items[0]["lic_mode"],
            "metric": items[0]["metric"],
            "std_scope": items[0]["std_scope"],
            "tpl_id": items[0]["tpl_id"] or "—",
            "orig_med": int(statistics.median(x["orig_price"] for x in items)),
            "model_std": std_prices[0] if std_prices else None,
            "data_note": items[0]["data_note"],
        })

    # =======================================================================
    # 九、生成 Deliverable 1：pilot/软件-定价模型.xlsx（全公式联动）
    # =======================================================================
    wb_pm = openpyxl.Workbook()

    n_params = len(PARAMS) + 1          # 1_推算规则参数 max_row
    n_parts = len(PARTS) + 1            # 2_软件组件与授权包库 max_row
    n_vendors = len(vendors_list) + 1   # 3_厂商梯队系数 max_row
    n_tpls = len(TEMPLATES_DEF) + 1     # 4_标准配置模板 max_row
    total_bom_lines = sum(len(t[7]) for t in TEMPLATES_DEF)
    n_boms = total_bom_lines + 1        # 5_标准配置BOM max_row
    n_sw = len(records) + 1             # 6_软件产品库_925全量 max_row (926)

    # --- Sheet 0: 0_说明与总览统计 ---
    ws_ov = wb_pm.active
    ws_ov.title = "0_说明与总览统计"
    ws_ov.append(["软件定价模型（v1.0 · 公式联动离线版）", "", "", "", "", "", "", ""])
    ws_ov["A1"].font = Font(name="Microsoft YaHei", bold=True, size=13, color="1E3A5F")
    ws_ov.append(["数据基线：pilot/DC基础数据.xlsx（设备一级分类=软件，共 925 条记录、69 家厂商、聚合为 "
                  f"{len(group_rows_meta)} 个产品版本采集组）。核心公式：软件标准参考价 = ROUND(版本/平台基础包 × 厂商梯队系数 + Σ(原生授权扩容单元单价 × 标准起配数量), -2)。"])
    ws_ov.append(["四大核心口径：① 商业授权软件按「平台基础包 + 原生度量扩容单元（核/路/实例/TB/网元/CCU）」建模；② 纯开源软件标注「开源无原厂许可费·支持基准口径」，按技术支持订阅等效基数计价，确保现行 基准价×费率 公式可直接出价；③ 终端附赠OS与网安内置NOS标「随硬件附带·不独立计价」；④ 混入的物理硬件一体机标「跨类硬件一体机待归并」。"])
    ws_ov.append([])

    hdr_r = 5
    ws_ov.append(["报价族 / 归类分组", "软件属性标注", "记录条数", "纳入独立定价条数", "原整机价中位数(元)", "模型标准参考价中位数(元)", "标配/原价中位比值", "分档与计价口径说明"])
    apply_header_style(ws_ov, hdr_r, [26, 22, 12, 16, 18, 22, 18, 54])

    families_order = [
        ("商业操作系统", "商业授权软件", "Windows Server按16核+2核包分版本档；RHEL/SLES/Oracle Linux/信创OS按双路订阅；AIX/HP-UX/Solaris按分区+核；z/OS按MSU；桌面OS纠偏至单终端席位"),
        ("开源软件支持基准", "开源软件·支持基准", "原厂License=0元；按双路服务器节点/主从DB实例/中间件实例/K8s与OpenStack集群控制面+工作节点核算三方支持基准"),
        ("商业数据库", "商业授权软件", "Oracle/DB2/SQL Server/ASE按底座+8核起配(RAC叠加集群选件，OGG/ADG按源目核数)；GaussDB/达梦按双路CPU起配"),
        ("商业中间件", "商业授权软件", "WebLogic/Tuxedo/WAS/IBM MQ/JBoss EAP/BizTalk 按管理底座+8核生产授权起配"),
        ("虚拟化与超融合软件", "商业授权软件", "vSphere/Hyper-V/FusionCompute按双路宿主机；HCI纯软件按单节点；VDI按管理底座+50并发用户(纠偏180元单点混填)"),
        ("备份与存储软件", "商业授权软件", "备份软件按Master底座+20TB容量包；存储双活按双站点底座+阵列对；多路径(PowerPath/HDLM)按4台主机包(纠偏HDLM 50万异常)"),
        ("网络管控与运维软件", "商业授权软件", "SDN网管按园区/广域/DCN三级底座+受管网元包；eSight/动环/安防按平台+300点位；SEP按100终端包"),
        ("随硬件附带系统", "随硬件附带·不独立计价", "Apple macOS/iOS/watchOS/tvOS(58条)、Google Android(26条)、Cisco IOS/VRP/FortiOS/PAN-OS等内置NOS(10条)，保留台账不独立计价"),
        ("跨类硬件一体机", "跨类硬件一体机待归并", "思科 DN2-HW-APL、力登 Command Center-G1、海康 iVMS-4000A-S2/Pro 共3条物理一体机，待核实归并硬件库"),
    ]
    for fam_name, nat_lbl, desc_txt in families_order:
        fam_recs = [r for r in records if r["family"] == fam_name]
        orig_med = int(statistics.median(r["orig_price"] for r in fam_recs)) if fam_recs else 0
        std_vals = [r["py_std_price"] for r in fam_recs if r["py_std_price"] is not None]
        rat_vals = [r["py_ratio"] for r in fam_recs if r["py_ratio"] is not None]
        std_med = int(statistics.median(std_vals)) if std_vals else "—"
        rat_med = round(statistics.median(rat_vals), 3) if rat_vals else "—"
        r_idx = ws_ov.max_row + 1
        ws_ov.append([
            fam_name,
            nat_lbl,
            f"=COUNTIF('6_软件产品库_925全量'!$P$2:$P${n_sw}, A{r_idx})",
            f"=COUNTIFS('6_软件产品库_925全量'!$P$2:$P${n_sw}, A{r_idx}, '6_软件产品库_925全量'!$O$2:$O${n_sw}, \"是\")",
            orig_med,
            std_med,
            rat_med,
            desc_txt,
        ])
    tot_r = ws_ov.max_row + 1
    all_std = [r["py_std_price"] for r in records if r["py_std_price"] is not None]
    all_rat = [r["py_ratio"] for r in records if r["py_ratio"] is not None]
    ws_ov.append([
        "合计（全量软件台账）",
        "全部 4 类属性标注",
        f"=SUM(C6:C{tot_r-1})",
        f"=SUM(D6:D{tot_r-1})",
        int(statistics.median(r["orig_price"] for r in records)),
        int(statistics.median(all_std)),
        round(statistics.median(all_rat), 3),
        "改 1_推算规则参数 或 3_厂商梯队系数 任一数值，全表自动联动重算",
    ])
    for c in range(1, 9):
        ws_ov.cell(tot_r, c).font = Font(name="Microsoft YaHei", bold=True, size=10)

    # --- Sheet 1: 1_推算规则参数 ---
    ws_pa = wb_pm.create_sheet("1_推算规则参数")
    ws_pa.append(["参数分组", "参数名", "参数中文说明", "参数值(元或系数)", "取值性质", "口径与校准依据说明"])
    for grp, pname, plbl, pval, pform, pnote in PARAMS:
        ws_pa.append([grp, pname, plbl, pval, pform, pnote])
    apply_header_style(ws_pa, 1, [20, 22, 44, 18, 22, 48])
    ws_pa.freeze_panes = "C2"
    ws_pa.auto_filter.ref = f"A1:F{ws_pa.max_row}"

    # --- Sheet 2: 2_软件组件与授权包库 ---
    ws_pt = wb_pm.create_sheet("2_软件组件与授权包库")
    ws_pt.append(["组件PN", "组件类别", "组件名称与说明", "乘厂商系数", "关联参数名", "单价(元)", "计价度量单位", "价格性质", "口径说明"])
    for idx_p, (pn, pcls, desc, apply_bc, p_name, metric, p_nat, note) in enumerate(PARTS, start=2):
        ws_pt.append([
            pn, pcls, desc, apply_bc, p_name,
            f"=INDEX('1_推算规则参数'!$D$2:$D${n_params}, MATCH(E{idx_p}, '1_推算规则参数'!$B$2:$B${n_params}, 0))",
            metric, p_nat, note,
        ])
    apply_header_style(ws_pt, 1, [20, 16, 44, 12, 22, 14, 24, 18, 42])
    ws_pt.freeze_panes = "D2"
    ws_pt.auto_filter.ref = f"A1:I{ws_pt.max_row}"

    # --- Sheet 3: 3_厂商梯队系数 ---
    ws_vd = wb_pm.create_sheet("3_厂商梯队系数")
    ws_vd.append(["厂商", "商业/开源梯队", "厂商梯队系数", "在库总条数", "纳入独立定价条数", "核查与归属备注"])
    for idx_v, (mfr_s, tier_lbl, coef, v_note) in enumerate(vendors_list, start=2):
        ws_vd.append([
            mfr_s, tier_lbl, coef,
            f"=COUNTIF('6_软件产品库_925全量'!$B$2:$B${n_sw}, A{idx_v})",
            f"=COUNTIFS('6_软件产品库_925全量'!$B$2:$B${n_sw}, A{idx_v}, '6_软件产品库_925全量'!$O$2:$O${n_sw}, \"是\")",
            v_note,
        ])
    apply_header_style(ws_vd, 1, [34, 20, 14, 14, 18, 56])
    ws_vd.freeze_panes = "B2"
    ws_vd.auto_filter.ref = f"A1:F{ws_vd.max_row}"

    # --- Sheet 4: 4_标准配置模板 ---
    ws_tp = wb_pm.create_sheet("4_标准配置模板")
    ws_tp.append([
        "模板ID", "报价族", "模板名称", "适用软件属性", "计价度量单位(Metric)",
        "标准起配说明(默认计价口径)", "企业规模参考说明(HA/集群上限参考)",
        "覆盖条数", "基础包基准(乘系数)", "标配扩容包(不乘系数)",
        "规模基础包基准(乘系数)", "规模扩容包(不乘系数)",
        "模板标配锚价(系数1.0)", "模板规模锚价(系数1.0)",
    ])
    for idx_t, (tid, fam, tname, nat, metric, std_s, full_s, _) in enumerate(TEMPLATES_DEF, start=2):
        ws_tp.append([
            tid, fam, tname, nat, metric, std_s, full_s,
            f"=COUNTIF('6_软件产品库_925全量'!$Q$2:$Q${n_sw}, A{idx_t})",
            f"=SUMIFS('5_标准配置BOM'!$I$2:$I${n_boms}, '5_标准配置BOM'!$A$2:$A${n_boms}, A{idx_t}, '5_标准配置BOM'!$D$2:$D${n_boms}, \"是\")",
            f"=SUMIFS('5_标准配置BOM'!$I$2:$I${n_boms}, '5_标准配置BOM'!$A$2:$A${n_boms}, A{idx_t}, '5_标准配置BOM'!$D$2:$D${n_boms}, \"否\")",
            f"=SUMIFS('5_标准配置BOM'!$J$2:$J${n_boms}, '5_标准配置BOM'!$A$2:$A${n_boms}, A{idx_t}, '5_标准配置BOM'!$D$2:$D${n_boms}, \"是\")",
            f"=SUMIFS('5_标准配置BOM'!$J$2:$J${n_boms}, '5_标准配置BOM'!$A$2:$A${n_boms}, A{idx_t}, '5_标准配置BOM'!$D$2:$D${n_boms}, \"否\")",
            f"=ROUND(I{idx_t}+J{idx_t}, -2)",
            f"=ROUND(K{idx_t}+L{idx_t}, -2)",
        ])
    apply_header_style(ws_tp, 1, [20, 20, 32, 18, 26, 38, 38, 11, 18, 18, 18, 18, 18, 18])
    ws_tp.freeze_panes = "D2"
    ws_tp.auto_filter.ref = f"A1:N{ws_tp.max_row}"

    # --- Sheet 5: 5_标准配置BOM ---
    ws_bm = wb_pm.create_sheet("5_标准配置BOM")
    ws_bm.append([
        "模板ID", "组件PN", "组件名称与说明", "乘厂商系数", "组件单价(元)",
        "标准起配数量", "企业规模参考数量", "支持按实际规模试算",
        "标配小计(系数1.0)", "规模参考小计(系数1.0)",
    ])
    b_row = 2
    for tid, _, _, _, _, _, _, bom_items in TEMPLATES_DEF:
        for pn, sq, fq, scalable in bom_items:
            ws_bm.append([
                tid, pn,
                f"=INDEX('2_软件组件与授权包库'!$C$2:$C${n_parts}, MATCH(B{b_row}, '2_软件组件与授权包库'!$A$2:$A${n_parts}, 0))",
                f"=INDEX('2_软件组件与授权包库'!$D$2:$D${n_parts}, MATCH(B{b_row}, '2_软件组件与授权包库'!$A$2:$A${n_parts}, 0))",
                f"=INDEX('2_软件组件与授权包库'!$F$2:$F${n_parts}, MATCH(B{b_row}, '2_软件组件与授权包库'!$A$2:$A${n_parts}, 0))",
                sq, fq, scalable,
                f"=E{b_row}*F{b_row}",
                f"=E{b_row}*G{b_row}",
            ])
            b_row += 1
    apply_header_style(ws_bm, 1, [20, 20, 42, 12, 14, 14, 16, 16, 16, 18])
    ws_bm.freeze_panes = "C2"
    ws_bm.auto_filter.ref = f"A1:J{ws_bm.max_row}"

    # --- Sheet 6: 6_软件产品库_925全量 ---
    ws_sw = wb_pm.create_sheet("6_软件产品库_925全量")
    ws_sw.append([
        "标准ID", "厂商", "设备系列", "设备型号", "业务场景", "设备一级分类", "设备二级分类", "设备三级分类",
        "原备注", "原整机价格(元)", "设备档次", "基础表行号",
        "采集组ID", "软件属性标注", "纳入软件独立定价", "报价族", "模板ID", "模板名称",
        "版本档次(Edition)", "授权模式", "计价度量单位(Metric)", "标准起配口径",
        "厂商梯队系数", "平台基础包价(元)", "标配授权/支持单元价(元)",
        "标准配置参考价(元)", "企业规模参考价(元)", "标配/原价比值",
        "价格构成口径标签", "数据治理与采集核验标注",
    ])
    for r_i, rec in enumerate(records, start=2):
        ws_sw.append([
            rec["std_id"], rec["mfr"], rec["series"], rec["raw_model"], rec["scenario"],
            rec["cat1"], rec["cat2"], rec["cat3"], rec["remark"], rec["orig_price"],
            rec["grade"], rec["orig_row"],
            rec["group_id"], rec["nature"], rec["in_pricing"], rec["family"], rec["tpl_id"],
            f"=IF(Q{r_i}=\"\",\"—\",INDEX('4_标准配置模板'!$C$2:$C${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0)))",
            rec["edition"], rec["lic_mode"], rec["metric"], rec["std_scope"],
            f"=IF(O{r_i}=\"否\",\"\",INDEX('3_厂商梯队系数'!$C$2:$C${n_vendors},MATCH(B{r_i},'3_厂商梯队系数'!$A$2:$A${n_vendors},0)))",
            f"=IF(O{r_i}=\"否\",\"\",ROUND(INDEX('4_标准配置模板'!$I$2:$I${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0))*W{r_i},2))",
            f"=IF(O{r_i}=\"否\",\"\",INDEX('4_标准配置模板'!$J$2:$J${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0)))",
            f"=IF(O{r_i}=\"否\",\"\",ROUND(X{r_i}+Y{r_i},-2))",
            f"=IF(O{r_i}=\"否\",\"\",ROUND(INDEX('4_标准配置模板'!$K$2:$K${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0))*W{r_i}+INDEX('4_标准配置模板'!$L$2:$L${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0)),-2))",
            f"=IF(OR(O{r_i}=\"否\",J{r_i}<=0,Z{r_i}=\"\"),\"\",ROUND(Z{r_i}/J{r_i},3))",
            rec["basis_tag"],
            rec["data_note"],
        ])
    apply_header_style(
        ws_sw, 1,
        [12, 24, 18, 28, 10, 12, 12, 18, 24, 14, 10, 11,
         13, 22, 16, 20, 20, 28, 24, 28, 26, 34,
         13, 16, 20, 18, 18, 14, 26, 48],
        color_ranges=[(1, 12, "1F4E78"), (13, 22, "2F5597"), (23, 30, "375623")],
    )
    ws_sw.freeze_panes = "E2"
    ws_sw.auto_filter.ref = f"A1:AD{ws_sw.max_row}"

    # --- Sheet 7: 7_实际规模报价试算器 ---
    ws_tr = wb_pm.create_sheet("7_实际规模报价试算器")
    ws_tr.append(["软件实际授权规模报价试算器（对应前台详情页第 3 板块「报价试算（实际配置）」离线验证）"])
    ws_tr["A1"].font = Font(name="Microsoft YaHei", bold=True, size=12, color="1E3A5F")
    ws_tr.append(["说明：黄色单元格为询价输入项（可修改厂商、模板ID、基础包套数、实际扩容授权包数量），右侧自动实时算出标准价、实际授权价及与标准配置的差额。"])
    ws_tr.append([])
    ws_tr.append([
        "试算场景示例", "厂商(输入)", "模板ID(输入)", "基础包套数(输入)", "扩容组件PN(输入)", "扩容包数量(输入)",
        "实际配置口径说明", "厂商系数", "模板标准参考价(元)", "实际授权试算价(元)", "较标配增减差额(元)",
    ])
    apply_header_style(ws_tr, 4, [28, 24, 20, 15, 20, 15, 34, 12, 18, 18, 18], color_ranges=[(1, 6, "BF8F00"), (7, 11, "1E3A5F")])
    trial_examples = [
        ("Oracle 19c 四路64核核心主库", "甲骨文&SUN/ORACLE&SUN", "T-SW-DB-ENT-INTL", 1, "SW-DB-CORE2-INTL", 32, "1套底座 + 32×2核包(=64物理核)"),
        ("Windows Server 2022 Datacenter 48核宿主机", "微软/Micorosoft", "T-SW-OS-WIN-DC", 1, "SW-WIN-DC-2CORE", 16, "1套16核底座 + 16×2核扩展包(=48核)"),
        ("RHEL 8.6 金融核心4节点HA集群", "红帽/Red Hat", "T-SW-OS-LNX-SUB", 4, "SW-LNX-HA-ADD", 4, "4台双路物理机订阅 + 4节点HA高可用插件"),
        ("PostgreSQL 14 生产2套主从实例三方维保基数", "国际商业机器/IBM", "T-SW-OSS-DB", 0, "SW-OSS-DB-INST", 2, "开源0许可费 + 2套主从数据库实例支持包"),
        ("Veritas NetBackup 120TB 备份平台", "Veritas/Veritas", "T-SW-BKP-ENT", 1, "SW-BKP-TB10", 12, "1套Master主控底座 + 12×10TB(=120TB)容量"),
        ("华为 iMaster NCE-Campus 1500台交换机/AP", "华为/HUAWEI", "T-SW-NET-CAMPUS", 1, "SW-NET-DEV100", 15, "1套园区控制器底座 + 15×100网元(=1500设备)"),
        ("VMware Horizon 7 300并发桌面云", "VMware/VMware", "T-SW-VIRT-VDI", 1, "SW-VDI-CCU10", 30, "1套VDI控制底座 + 30×10CCU(=300并发用户)"),
    ]
    fill_in_ylw = PatternFill("solid", fgColor="FFF8E7")
    for idx_ex, (sc_name, ex_mfr, ex_tid, q_base, ex_pn, q_ext, ext_desc) in enumerate(trial_examples, start=5):
        ws_tr.append([
            sc_name, ex_mfr, ex_tid, q_base, ex_pn, q_ext, ext_desc,
            f"=INDEX('3_厂商梯队系数'!$C$2:$C${n_vendors},MATCH(B{idx_ex},'3_厂商梯队系数'!$A$2:$A${n_vendors},0))",
            f"=ROUND(INDEX('4_标准配置模板'!$I$2:$I${n_tpls},MATCH(C{idx_ex},'4_标准配置模板'!$A$2:$A${n_tpls},0))*H{idx_ex}+INDEX('4_标准配置模板'!$J$2:$J${n_tpls},MATCH(C{idx_ex},'4_标准配置模板'!$A$2:$A${n_tpls},0)),-2)",
            f"=ROUND(INDEX('4_标准配置模板'!$I$2:$I${n_tpls},MATCH(C{idx_ex},'4_标准配置模板'!$A$2:$A${n_tpls},0))*D{idx_ex}*H{idx_ex}+IF(E{idx_ex}=\"\",0,INDEX('2_软件组件与授权包库'!$F$2:$F${n_parts},MATCH(E{idx_ex},'2_软件组件与授权包库'!$A$2:$A${n_parts},0))*IF(INDEX('2_软件组件与授权包库'!$D$2:$D${n_parts},MATCH(E{idx_ex},'2_软件组件与授权包库'!$A$2:$A${n_parts},0))=\"是\",H{idx_ex},1)*F{idx_ex}),-2)",
            f"=J{idx_ex}-I{idx_ex}",
        ])
        for col_i in (2, 3, 4, 5, 6):
            ws_tr.cell(idx_ex, col_i).fill = fill_in_ylw

    # --- Sheet 8: 8_数据治理与待归并清单 ---
    ws_dg = wb_pm.create_sheet("8_数据治理与待归并清单")
    ws_dg.append([
        "标准ID", "基础表行号", "问题类型", "厂商", "设备系列", "设备型号",
        "原二级分类", "原三级分类", "原整机价格(元)", "软件属性标注", "处理建议与治理说明",
    ])
    for rec in records:
        issue_type = None
        if rec["nature"] == "跨类硬件一体机待归并":
            issue_type = "1_跨类硬件一体机错分"
        elif rec["nature"] == "随硬件附带·不独立计价":
            issue_type = "2_随终端/网安硬件附带OS"
        elif any(k in rec["data_note"] for k in ("笔误", "归属错误", "同义重复", "口径混乱", "口径异常", "价格异常", "跨二级分类", "分类错位", "待核交付形态")):
            issue_type = "3_厂商/分类/原价口径纠偏"
        if issue_type:
            ws_dg.append([
                rec["std_id"], rec["orig_row"], issue_type, rec["mfr"], rec["series"], rec["model"],
                rec["cat2"], rec["cat3"], rec["orig_price"], rec["nature"], rec["data_note"],
            ])
    apply_header_style(ws_dg, 1, [12, 11, 24, 24, 18, 28, 12, 18, 14, 22, 60])
    ws_dg.freeze_panes = "D2"
    ws_dg.auto_filter.ref = f"A1:K{ws_dg.max_row}"

    wb_pm.save(PRICING_XLSX)

    # =======================================================================
    # 十、生成 Deliverable 2：任务 16 软件采集标注工作簿
    # =======================================================================
    wb_tk = openpyxl.Workbook()

    # Sheet 0: 总览与分波次统计
    ws_t0 = wb_tk.active
    ws_t0.title = "0_总览与分波次统计"
    ws_t0.append([
        "所属采集分表", "原二级分类", "软件属性标注", "总记录数", "聚合采集组数",
        "P1(商业高优)", "P2(主力标准)", "P3(开源长尾/免采核验)", "采集重点说明",
    ])
    summary_buckets = [
        ("A_操作系统_699条", "操作系统", "商业授权软件", "重点采 Windows Server、RHEL、SLES、Oracle Linux、AIX/HP-UX/Solaris、z/OS、信创OS 官方目录价与EOSL"),
        ("A_操作系统_699条", "操作系统", "开源软件·支持基准", "CentOS/FreeBSD/OpenBSD/Ubuntu/Debian等，确认开源协议、三方/商业支持包市场价及各主版本EOL停服日"),
        ("A_操作系统_699条", "操作系统", "随硬件附带·不独立计价", "Apple macOS/iOS/watchOS/tvOS、Android、Cisco IOS/VRP/FortiOS等，仅复核「随硬件捆绑」标注，免采软件单价"),
        ("B_基础软件_167条", "基础软件", "商业授权软件", "最高优先级：采 Oracle DB/RAC/OGG、SQL Server、DB2、ASE、GaussDB、达梦、WebLogic/WAS/MQ、vSphere/HCI/VDI 目录价"),
        ("B_基础软件_167条", "基础软件", "开源软件·支持基准", "PostgreSQL(纠偏IBM归属)、MySQL、MongoDB、Kafka/Redis/Nginx/Tomcat、K8s/OpenStack 采商业支持订阅参照价与EOL"),
        ("C_应用软件_59条", "应用软件", "商业授权软件", "采 NBU/Commvault/Avamar备份按TB价、双活/多路径许可价、华为iMaster NCE/IMC网管平台底座+网元包价，核实AMP-5200软硬形态"),
        ("C_应用软件_59条", "应用软件", "跨类硬件一体机待归并", "思科 DN2-HW-APL、力登 Command Center-G1、海康 iVMS-4000A-S2/Pro 核实物理硬件规格并确认移交硬件库"),
    ]
    for s_sheet, c2_name, nat_name, focus_note in summary_buckets:
        b_recs = [r for r in records if r["cat2"] == c2_name and r["nature"] == nat_name]
        b_gids = {r["group_id"] for r in b_recs}
        p_cnt = Counter(r["prio"] for r in b_recs)
        ws_t0.append([s_sheet, c2_name, nat_name, len(b_recs), len(b_gids), p_cnt["P1"], p_cnt["P2"], p_cnt["P3"], focus_note])

    tot_p = Counter(r["prio"] for r in records)
    ws_t0.append([
        "合计", "全部软件(925条)", "4类属性全覆盖", len(records), len(group_rows_meta),
        tot_p["P1"], tot_p["P2"], tot_p["P3"],
        f"通过「产品版本采集组({len(group_rows_meta)}组)」去重查价，工作量压缩88%，同时保留925条逐版本生命周期核验",
    ])
    apply_header_style(ws_t0, 1, [22, 12, 22, 11, 14, 14, 14, 20, 62])
    ws_t0.freeze_panes = "D2"

    # Sheet 1: 1_产品版本组_目录价与授权采集（去重主工作表！）
    ws_t1 = wb_tk.create_sheet("1_产品版本组_目录价与授权采集")
    ro_g_cols = [
        "组序号", "采集组ID", "优先级", "软件属性预标注", "纳入独立定价",
        "原二级分类", "原三级分类", "厂商", "产品版本采集组名称",
        "覆盖版本行数", "代表版本样本", "预判计价度量(Metric)", "关联定价模板ID",
        "原表价格中位数(元)", "模型初算标配价(元)", "数据卫生与避坑提示",
    ]
    in_g_cols = [
        "核实:软件属性标注(商业/开源支持/随硬件附带/硬件一体机)",
        "核实:交付形态(纯软件许可/SaaS云订阅/软硬一体机/固件)",
        "核实:官方授权模式(永久许可+SnS/年度订阅/MLC/开源免费)",
        "核实:计价度量单位(Per Core/Socket/16-Core/Instance/FETB/Node/CCU)",
        "核实:最小起配与递增步长(如最低16核·2核递增/Core Factor 0.5)",
        "待采:官方代表SKU/Part Number",
        "待采:价格对应配置口径(如16-Core基础包/双路1年Standard订阅)",
        "待采:币种(USD/CNY)",
        "待采:原币公开目录价(List Price/支持订阅价)",
        "待采:折合人民币含税目录价(元, USD×8.023, 勿提前乘0.65)",
        "待采:原厂标准年维保费率参考(如Oracle 22%/无则留空)",
    ]
    src_g_cols = [
        "采集状态(已核实/开源免采目录价/随硬件免采/无公开价)",
        "来源分级(A/B/C)",
        "官方许可指南或价目表URL(必填)",
        "本地证据存档文件名",
        "采集备注",
    ]
    ws_t1.append(ro_g_cols + in_g_cols + src_g_cols)
    for g_i, gm in enumerate(group_rows_meta, start=1):
        ws_t1.append([
            g_i, gm["gid"], gm["prio"], gm["nature"], gm["in_pricing"],
            gm["cat2"], gm["cat3"], gm["mfr"], gm["group_title"],
            gm["count"], gm["sample_models"], gm["metric"], gm["tpl_id"],
            gm["orig_med"], gm["model_std"] if gm["model_std"] is not None else "—", gm["data_note"],
        ] + [""] * len(in_g_cols) + [""] * len(src_g_cols))
    apply_header_style(
        ws_t1, 1,
        [8, 13, 8, 20, 13, 12, 18, 22, 34, 12, 34, 24, 18, 15, 16, 40]
        + [24] * len(in_g_cols) + [18, 13, 30, 26, 24],
        color_ranges=[
            (1, len(ro_g_cols), "1F4E78"),
            (len(ro_g_cols) + 1, len(ro_g_cols) + len(in_g_cols), "2F5597"),
            (len(ro_g_cols) + len(in_g_cols) + 1, len(ro_g_cols) + len(in_g_cols) + len(src_g_cols), "BF8F00"),
        ],
    )
    ws_t1.freeze_panes = "F2"
    ws_t1.auto_filter.ref = f"A1:{get_column_letter(ws_t1.max_column)}{ws_t1.max_row}"

    # Sheets A/B/C: 925条逐版本属性复核与生命周期采集
    item_ro_cols = [
        "序号", "标准ID", "采集组ID", "优先级", "厂商", "设备系列", "设备型号(保持清单原文)",
        "原三级分类", "原备注", "原整机价(元)", "预标:软件属性标注", "预标:版本档次(Edition)",
        "预标:计价度量单位", "数据治理提示",
    ]
    item_in_cols = [
        "核实:真实标准产品与版本号",
        "核实:GA正式发布年份/日期(YYYY或YYYY-MM)",
        "核实:主流支持截止日期(EOS/Premier End)",
        "核实:扩展支持/最终停服日期(EOSL/EOL)",
        "核实:当前生命周期状态(在售主流支持/扩展支持期/已停服EOSL/随硬件跟生命周期)",
        "核实:三方软件维保可服务性(可独立维保/仅限架构咨询与补丁建议/随硬件维保/不可维保)",
    ]
    item_src_cols = [
        "版本核实状态", "生命周期来源分级(A/B/C)", "官方生命周期页面URL", "证据存档文件名(可复用同组PDF)", "备注",
    ]
    cat2_sheets = [
        ("A_操作系统_699条", "操作系统"),
        ("B_基础软件_167条", "基础软件"),
        ("C_应用软件_59条", "应用软件"),
    ]
    for s_title, c2_val in cat2_sheets:
        ws_it = wb_tk.create_sheet(s_title)
        ws_it.append(item_ro_cols + item_in_cols + item_src_cols)
        sub_recs = sorted(
            [r for r in records if r["cat2"] == c2_val],
            key=lambda x: (prio_rank[x["prio"]], x["group_id"], x["seq"]),
        )
        for idx_sub, rec in enumerate(sub_recs, start=1):
            ws_it.append([
                idx_sub, rec["std_id"], rec["group_id"], rec["prio"],
                rec["mfr"], rec["series"], rec["raw_model"], rec["cat3"],
                rec["remark"], rec["orig_price"], rec["nature"], rec["edition"],
                rec["metric"], rec["data_note"],
            ] + [""] * len(item_in_cols) + [""] * len(item_src_cols))
        apply_header_style(
            ws_it, 1,
            [7, 12, 13, 8, 22, 18, 28, 18, 22, 13, 20, 22, 24, 38]
            + [24] * len(item_in_cols) + [14, 15, 30, 26, 22],
            color_ranges=[
                (1, len(item_ro_cols), "1F4E78"),
                (len(item_ro_cols) + 1, len(item_ro_cols) + len(item_in_cols), "2F5597"),
                (len(item_ro_cols) + len(item_in_cols) + 1, len(item_ro_cols) + len(item_in_cols) + len(item_src_cols), "BF8F00"),
            ],
        )
        ws_it.freeze_panes = "F2"
        ws_it.auto_filter.ref = f"A1:{get_column_letter(ws_it.max_column)}{ws_it.max_row}"

    # Sheet 4: 4_统一采集与标注铁律
    ws_t4 = wb_tk.create_sheet("4_统一采集与标注铁律")
    ws_t4.append(["编号", "铁律名称", "软件采集与标注执行细则"])
    sw_laws = [
        ("S1", "两层分离高效采集", "目录价与授权规则在「1_产品版本组_目录价与授权采集」按版本档次组采集1次即可，禁止在同系列几十个历史小版本上重复搜价；「A/B/C」三张明细表专门核实每个具体版本的生命周期(GA/EOS/EOSL)与属性标注。"),
        ("S2", "数据源与A/B/C分级", "A级=原厂公开Global Price List(如Oracle GPL)、原厂官网订阅标价(Red Hat/SUSE/Microsoft/阿里云)、中央政府采购网/政采云软件协议供货公开目录价；B级=CDW/Insight/SHI授权渠道公开标价或国内省市政采中标分项单价；C级=itprice.com/NASPO软件公开目录转载。D级(论坛估价/淘宝盗版激活码/AI瞎编价)一律拒收退回！"),
        ("S3", "统一币种与不提前打折", "美元不含税目录价统一按：人民币含税目录价 = USD × 7.10 × 1.13（即 ×8.023）换算；人民币含税目录价直接填原值并标CNY。目录价折成交系数 P_SW_CONV_LIST(0.65) 留到入库引擎统一乘，采集表严禁提前打折。"),
        ("S4", "必须写清计价度量与起配包", "软件价格离开度量单位毫无意义！每条商业软件价格必须同步注明：①授权模式(永久许可 vs 1年期商业订阅)；②度量单位(Per Core/Per 2-Core Pack/Per Socket/Per Instance/Per FETB/Per 100-Node/Per CCU)；③最小起配规则(如Windows/SQL Server最低每CPU 8核或每机16核，Oracle x86 Core Factor=0.5)。"),
        ("S5", "严防软硬一体机重复计价", "凡属于超融合软件(Nutanix/SmartX/UIS/深信服)、备份软件(NBU/Avamar)、存储双活(VPLEX/SVC)、SDN控制器(iMaster NCE/ONC)，本表只采【纯软件License单价】；若发现型号本身是带机箱的物理硬件SKU(如思科 DN2-HW-APL、力登 Command Center-G1)，一律标「跨类硬件一体机待归并」，严禁把整机硬件价填作软件价。"),
        ("S6", "开源软件实事求是不虚构原厂价", "CentOS/FreeBSD/OpenBSD/Debian/Arch/PostgreSQL社区版/Tomcat/Kafka等纯社区开源软件，原厂License费如实确认0元，可采集主流商业支持发行版(如Ubuntu Pro、EnterpriseDB、Confluent、Red Hat OpenShift/RHEL)公开订阅价作为「支持基准口径」外部对标证据。"),
        ("S7", "随硬件附带系统不硬凑价格", "Apple macOS/iOS/iPadOS/tvOS/watchOS、Google Android、以及交换机/防火墙内置系统(Cisco IOS/Huawei VRP/Junos/FortiOS/PAN-OS)统一确认「随硬件附带·不独立计价」，只需核对主流版本停服状态，无需虚构单机软件价格。"),
        ("S8", "全量台账零删改与证据双件套", "严禁删除或改写 925 行原始厂商、系列、型号字符(哪怕原表拼写为Micorosoft、Kuberneters、Lunix、HP-UN，也在「核实标准名」列修正，原列不动)。每批交付须含：1) *_结果_YYYY-MM-DD.xlsx；2) 16_软件规格与目录价采集_evidence/ 证据包(PDF/PNG/MD摘录)。"),
    ]
    for code, title, detail in sw_laws:
        ws_t4.append([code, title, detail])
    apply_header_style(ws_t4, 1, [8, 26, 112])
    ws_t4.freeze_panes = "A2"

    wb_tk.save(TASK_XLSX)

    # =======================================================================
    # 十一、生成任务 16 配套采集标准 MD、任务分发说明 MD 与证据目录说明
    # =======================================================================
    cnt_nat = Counter(r["nature"] for r in records)
    cnt_cat2 = Counter(r["cat2"] for r in records)
    grp_nat = Counter(g["nature"] for g in group_rows_meta)
    grp_prio = Counter(g["prio"] for g in group_rows_meta)

    task_std_text = f"""# 任务 16：软件（925 条 / {len(group_rows_meta)} 个版本组）授权规格、生命周期与目录价采集标准（Spec-First）

- 创建日期：2026-11-28
- 对应工作簿：`16_软件全量授权规格与目录价采集.xlsx`
- 离线定价模型：`pilot/软件-定价模型.xlsx`
- 证据归档目录：`16_软件规格与目录价采集_evidence/`
- 背景与原则：`DC基础数据.xlsx` 中一级分类为「软件」的记录共 **925 条**（操作系统 {cnt_cat2['操作系统']} 条、基础软件 {cnt_cat2['基础软件']} 条、应用软件 {cnt_cat2['应用软件']} 条）。由于软件与硬件不同——**无物理机架 U 数与插槽上限，价格完全由「软件属性 × 授权模式 × 计价度量单位（Metric）× 版本档次（Edition）× 起配规模」决定**，且原表存在大量同产品跨几十个小版本同价、开源社区软件硬填高价、单用户价与整套包价混填等问题，本任务采用 **「产品版本组去重采目录价 + 925 条逐版本核生命周期」** 双层结构推进。

---

## 一、覆盖规模与双层分表结构

### 1.1 按软件属性预标注统计（全量 925 条零删减）

| 软件属性标注 | 记录条数 | 聚合版本组数 | 是否纳入独立定价 | 定价与采集处理原则 |
|---|---:|---:|---|---|
| `商业授权软件` | {cnt_nat['商业授权软件']} | {grp_nat['商业授权软件']} | **是** | 采集原厂官方授权规则（Metric/起配步长）与公开目录价/政采目录价，校准平台底座与扩容包 |
| `开源软件·支持基准` | {cnt_nat['开源软件·支持基准']} | {grp_nat['开源软件·支持基准']} | **是** | 确认开源协议（原厂许可费=0），采集主流商业支持订阅价作外部参照，核实各版本 EOL 日期 |
| `随硬件附带·不独立计价` | {cnt_nat['随硬件附带·不独立计价']} | {grp_nat['随硬件附带·不独立计价']} | **否** | Apple 全系终端 OS (58)、Android (26)、网安硬件内置 NOS (10)，复核绑定关系，免采软件单价 |
| `跨类硬件一体机待归并` | {cnt_nat['跨类硬件一体机待归并']} | {grp_nat['跨类硬件一体机待归并']} | **否** | 思科 `DN2-HW-APL`、力登 `Command Center-G1`、海康 `iVMS-4000A-S2/Pro`，核实硬件规格后归并硬件库 |
| **合计** | **925** | **{len(group_rows_meta)}** | **828 条计价 / 97 条免独计** | **台账 100% 保留，查价工作量压缩 88%** |

### 1.2 工作簿分表说明

1. **`0_总览与分波次统计`**：按二级分类 × 软件属性统计条数、采集组数及 P1/P2/P3 波次分布（组级 P1={grp_prio['P1']} 组、P2={grp_prio['P2']} 组、P3={grp_prio['P3']} 组）。
2. **`1_产品版本组_目录价与授权采集`（查价主表，共 {len(group_rows_meta)} 组）**：同一厂商、同一产品线、同一版本档次只采集 1 次授权规则与目录价（避免在 79 条 FreeBSD、67 条 CentOS、52 条 RHEL 上重复劳动）。
3. **`A_操作系统_699条` / `B_基础软件_167条` / `C_应用软件_59条`（逐版本生命周期表）**：保留原始 925 行，核实每个具体历史/在售版本的 **GA 发布日期、主流支持截止（EOS）、扩展支持/最终停服日期（EOSL/EOL）**，直接支撑维保主线公式中的「停保年限风险系数」。
4. **`4_统一采集与标注铁律`**：S1~S8 八条软件采集红线。

---

## 二、各品类必填授权与价格口径

1. **商业服务器与专用操作系统**：
   - **Windows Server**：必须区分 `Datacenter`（无限虚拟化）、`Standard`（2 个 OSE）与 `Essentials`；明确按物理核计费规则（每物理处理器最少 8 核、每台服务器最少 16 核，填报 **16-Core 基础许可包** 与 **2-Core Pack 增量包** 目录价）。
   - **企业级商业 Linux（RHEL / SLES / Oracle Linux / 统信 UOS / 银河麒麟）**：明确区分 **1–2 Sockets 物理节点订阅价** 与 **无限虚拟化宿主机订阅价**，区分 `Standard` 与 `Premium` 服务等级，注明为 **1 年期订阅** 还是 **永久许可**；混入的 17 条 `SUSE Linux Enterprise Desktop (SLED)` 按桌面工作站单独采价。
   - **专有 Unix 与大型机 OS（AIX / HP-UX / Solaris / IBM z/OS）**：小型机 OS 填报每处理器核（Per Core）授权及 SWMA 年维保基准；`z/OS` 填报 IBM Z MLC/AWLC 的 MSU 阶梯计费规则。
2. **商业数据库与中间件**：
   - **Oracle Database / RAC / GoldenGate / Active Data Guard**：严格依据 Oracle 官方公开 *Technology Global Price List*，记录 **Processor License 单价（USD）**、**x86 Core Factor（通常 0.5，即 2 物理核 = 1 Processor License）**、以及官方 **22% 年度 Software Update License & Support** 标价。
   - **SQL Server / IBM DB2 / SAP ASE / GaussDB / 达梦 DM / WebLogic / WAS / IBM MQ / JBoss EAP**：必填清 `Enterprise` vs `Standard` 版本、按 **2-Core Pack / PVU（如 x86 每核 70 或 100 PVU）/ 物理 CPU 路数** 的换算关系与单价。
3. **虚拟化与超融合软件**：
   - **服务器虚拟化与管理（vSphere / ESXi / vCenter / Hyper-V / FusionCompute）**：注意 VMware Broadcom 新制已切换为按物理核订阅（每 CPU 最低 16 核），采集时写明新制/旧制口径；纠正原表 `FusionCompute` 填 900 元的单核残缺价。
   - **超融合软件（Nutanix / SmartX / H3C UIS / 深信服 / FusionCube）**：**只采纯软件授权价（Per Node 或 Per Core）**，严禁混入服务器硬件整机价。
   - **桌面虚拟化 VDI（VMware Horizon / Citrix XenDesktop）**：统一采集 **每 10 或 100 并发用户（CCU）** 商业包目录价，纠正原表把 180 元单点价与 6.5 万元整包价混填。
4. **备份、存储双活与网络管控软件**：
   - **备份软件（NetBackup / Commvault / Avamar / NetWorker / TSM / AnyBackup）**：优先采集 **每前端 TB（Per Front-End TB, FETB）全功能容量包** 或 **Master Server 底座 + Agent** 分项目录价。
   - **存储双活与多路径（MetroCluster / VPLEX / SVC / HyperMetro / GAD vs PowerPath / HDLM）**：双活软件只采软件许可不含硬件引擎；多路径软件按 **每台受管主机（Per Host）** 采价（纠偏原表将日立 `HDLM` 多路径误填为 50 万元双活价）。
   - **SDN 网络管控与运维平台（华为 iMaster NCE 全系 / H3C IMC / 深信服 AMP / 迈普网管 / eSight / 动环 / 安防）**：拆清 **基础平台软件包** 与 **每网元/每AP/每交换机/每监控点位管理许可包**，并重点核查 `AMP-5200` 与 `科华 KC522S` 究竟是纯软件还是带硬件机箱的一体机。

---

## 三、来源分级与强制验收红线

| 级别 | 认可来源 | 验收态度 |
|---|---|---|
| **A 级** | 原厂官方公开价目表 PDF/网页（如 Oracle Global Price List、Red Hat Store、SUSE Shop、Microsoft 官网公开标价、阿里云官网目录价）、中央政府采购网/政采云软件协议供货公开目录、原厂官方 Lifecycle 生命周期矩阵页（Microsoft Lifecycle、Red Hat Life Cycle、Oracle Lifetime Support Policy PDF） | **直接采纳** |
| **B 级** | CDW / Insight / SHI / Softcat 等国际授权软件经销商公开 SKU 标价、各省市政府采购网带完整授权明细与版本号的中标分项单价 | **采纳** |
| **C 级** | `itprice.com`、美国州政府 NASPO Software ValuePoint 公开合同价目表转载、endoflife.date（仅作开源软件 EOL 交叉辅助，商业软件优先原厂页） | **参考采纳** |
| **D 级** | 淘宝/闲鱼激活码低价、论坛经验贴估价、含服务器硬件与驻场实施打包不可拆的总包价、AI 凭印象编造的 SKU 或价格 | **一律拒收退回** |

### 强制红线
1. **无度量不入库、无出处不入库**：每条商业目录价必须同时具备 **官方度量单位（Metric）+ 最小起配说明 + 有效 URL + 本地证据存档**。
2. **汇率与含税换算一致**：美元目录价统一按 `USD × 7.10 × 1.13`（即 `× 8.023`）折算为人民币含税目录价填入采集表，**严禁在采集表里提前乘 0.65 折扣**。
3. **严禁改动原始身份列**：925 行原始 `厂商 / 设备系列 / 设备型号 / 三级分类 / 原整机价格` 一字不改；原表拼写错误（如 `Micorosoft`、`Kuberneters`、`Lunix`、`HP-UN`）统一填在「核实标准产品名」与备注列。
"""
    TASK_STD_MD.write_text(task_std_text, encoding="utf-8")

    task_desc_text = f"""# 任务 16：软件全量授权规格与目录价采集 — 任务分发说明

## 任务背景
在完成主机、存储、网络、安全、动环、其它设备 7 大硬件品类的规格与定价闭环后，本任务启动 `DC基础数据.xlsx` 中最后一块拼图——**软件品类（共 925 条记录，69 家厂商）** 的授权标注、官方目录价与版本生命周期采集。

## 执行策略与工作量大幅优化
- **核心痛点解决**：原始 925 条记录中包含大量同一产品拆分的细微历史版本（如 `FreeBSD` 79 条、`CentOS` 67 条、`OpenBSD` 56 条、`RHEL` 56 条、`Windows Server` 50 条、`Windows PC` 50 条、`Oracle Linux` 42 条）。
- **双层高效作业**：
  1. **第一步（查价格与授权规则，仅 {len(group_rows_meta)} 组，其中商业计价仅 {grp_nat['商业授权软件']} 组！）**：在工作表 `1_产品版本组_目录价与授权采集` 作业，优先完成 **P1（{grp_prio['P1']} 组核心商业数据库/中间件/虚拟化/备份/网管/主流OS）** 与 **P2（{grp_prio['P2']} 组）**。
     - **公开 GPL 极易拿满 A 级的大户**：Oracle 全系（Database / RAC / OGG / ADG / WebLogic / Tuxedo / Oracle Linux / MySQL Enterprise / Solaris 均在官方公开 PDF 价目表中）、Microsoft（Windows Server / SQL Server 官网与 CDW 公开标价）、Red Hat / SUSE（官网商店与 CDW 公开订阅价）、IBM（Passport Advantage PVU 公开价与 NASPO 目录）、国产信创（统信、麒麟、达梦、华为、深信服、爱数查央采/政采云目录）。
  2. **第二步（核生命周期 GA / EOS / EOSL，925 条批量映射）**：在 `A_操作系统_699条`、`B_基础软件_167条`、`C_应用软件_59条` 中，按原厂官方生命周期总表（如 Microsoft Lifecycle Policy、Red Hat Enterprise Linux Life Cycle、Oracle Lifetime Support PDF、FreeBSD/Ubuntu/CentOS 官方 Release EOL 表）一次性批量回填整条产品线各版本的发布年与停服日期！

## 交付物清单
1. 填报结果：`16_软件全量授权规格与目录价采集_结果_YYYY-MM-DD.xlsx`
2. 证据目录：`16_软件规格与目录价采集_evidence/`（含官方 GPL PDF、官网截图及 `软件目录价与生命周期证据摘录_YYYYMMDD.md`）
"""
    TASK_DESC_MD.write_text(task_desc_text, encoding="utf-8")

    evidence_readme_text = """# 任务 16 软件采集证据归档命名与摘录模板

## 1. 本地证据文件命名规范
- 按产品版本采集组归档：`{采集组ID}_{厂商简称}_{产品简称}_{YYYYMMDD}.{pdf|png|html}`
  - 示例：`GRP-SW-001_Oracle_Technology_GPL_20261128.pdf`
  - 示例：`GRP-SW-005_RedHat_RHEL_Lifecycle_20261128.png`
- 同一份原厂总价目表（如 Oracle Technology Global Price List PDF）可被该厂商多个采集组共享引用，只需保存 1 份并在各组「本地证据存档文件名」列填写相同文件名。

## 2. 证据摘录 Markdown 标准模板

```markdown
# <厂商> 软件授权规则、目录价与生命周期证据摘录

- 抓取日期：YYYY-MM-DD
- 对应结果表：pilot/采集任务_20261128/16_软件全量授权规格与目录价采集_结果_YYYY-MM-DD.xlsx
- 换算口径：美元不含税目录价 × 7.10 × 1.13（= ×8.023）；入库折算系数 P_SW_CONV_LIST(0.65) 留至入库引擎统一乘

### <采集组ID> · <产品版本采集组名称>
- **软件属性标注**：【商业授权软件 / 开源软件·支持基准 / 随硬件附带·不独立计价 / 跨类硬件一体机待归并】
- **采纳官方 SKU / 产品项**：`<SKU 或官方价目表行名>`
- **出处 URL**：<完整链接>
- **官方授权度量与最小起配**：`<如 Processor License (x86 Core Factor 0.5) / 16-Core Pack (每CPU最低8核、每机最低16核)>`
- **原始目录价（List Price）**：`<金额> USD/CNY`（注明永久许可 Perpetual 还是 1年期订阅 1Y Subscription，以及原厂年维保比例）
- **版本生命周期核验**：`<如 19c Premier Support 至 2029-12 / Extended 至 2032-12；11gR2 已 EOSL>`
- **不采纳对照项说明**：`<如 剔除含硬件整机包、剔除 Named User Plus 开发测试个人版等>`
```
"""
    EVIDENCE_README.write_text(evidence_readme_text, encoding="utf-8")

    print("=== BUILD SUMMARY ===")
    print(f"Total software records processed: {len(records)}")
    print(f"Unique vendors: {len(vendors_list)}")
    print(f"Collection groups: {len(group_rows_meta)} (P1={grp_prio['P1']}, P2={grp_prio['P2']}, P3={grp_prio['P3']})")
    print("By software nature:", dict(cnt_nat))
    print("In standalone pricing:", Counter(r["in_pricing"] for r in records))
    print("By pricing family:", dict(Counter(r["family"] for r in records)))
    print(f"Saved pricing model: {PRICING_XLSX}")
    print(f"Saved collection workbook: {TASK_XLSX}")
    print(f"Saved collection standard: {TASK_STD_MD}")
    print(f"Saved task dispatch note: {TASK_DESC_MD}")


if __name__ == "__main__":
    main()

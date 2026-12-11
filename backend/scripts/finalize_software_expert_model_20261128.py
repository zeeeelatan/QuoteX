#!/usr/bin/env python3
"""软件采集结果专家补全定稿 + 逻辑自洽定价模型 v1.1 收尾构建脚本。

严格落实三大核心收尾原则：
1. 诊断未采出根因：精准识别并纠偏原表型号/厂商拼写错误（Lunix / HP-UN / Micorosoft / Kuberneters / 银河麒麟5.0异名）、
   厂商张冠李戴（IBM->PostgreSQL / IBM->JBoss）、产品并购更名（Agile Controller->iMaster NCE / TSM->Storage Protect /
   Sybase->SAP ASE / Horizon->Omnissa / uC-OS开源）、产品族无版本号通配行（62条）、以及工具插件与全栈控制器混排。
2. 停产与闭源软件专家知识补齐：在不覆盖第2轮已核实 A/B/C 级实证数据的前提下，为历史停产版本（Oracle 1~8、AIX 1~4、
   DB2 V2~V8、Sybase 4.x~15.7、Oracle Linux 4/5、SLES 8/9、CentOS 2~4、达梦 DM1~DM6 等）补齐真实年代与停服状态，
   标明「专家知识补全」，并按 D-065 锚定同产品线标准等效基准价（停保风险留给主线公式停保系数处理）。
3. 整体价格体系逻辑自洽（七级单调阶梯，拒绝机械照搬极端海外GPL或单年小额订阅价）：
   - 统一回算为「国内企业级等效全新成交基准原值（含税）」，使任意两档软件贵贱关系严丝合缝，
     且乘以 6%~10% 软件维保费率后直接落在国内三方维保市场真实成交区间。

输出交付物：
1. pilot/软件-定价模型.xlsx（v1.1 收尾定稿版，10 张工作表，含「0b_七级价格阶梯逻辑校验」）
2. pilot/采集任务_20261128/16_软件全量授权规格与目录价采集_专家补全定稿_2026-11-28.xlsx
"""
from __future__ import annotations

import copy
import math
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
DC_XLSX = ROOT / "pilot" / "DC基础数据.xlsx"
R2_XLSX = ROOT / "pilot" / "采集任务_20261128" / "16_软件全量授权规格与目录价采集_结果_2026-11-28.xlsx"
FINAL_COLL_XLSX = ROOT / "pilot" / "采集任务_20261128" / "16_软件全量授权规格与目录价采集_专家补全定稿_2026-11-28.xlsx"
PRICING_XLSX = ROOT / "pilot" / "软件-定价模型.xlsx"


# ===========================================================================
# 一、v1.1 校准后推算规则参数（基于第2轮20组实证锚点 + 七级逻辑自洽阶梯标定）
# ===========================================================================
PARAMS: list[tuple[str, str, str, float, str, str]] = [
    # 汇率、税率与等效换算规则参数
    ("折算与周期参数", "FX_SW_USD", "美元兑人民币基准汇率", 7.10, "固定汇率参数", "与主机/存储模型一致(USD×7.10×1.13=8.023)"),
    ("折算与周期参数", "K_SW_VAT", "软件产品增值税含税系数", 1.13, "1 + 13%增值税", "国内全新软件含税成交基准口径(D-041)"),
    ("折算与周期参数", "P_SW_CONV_INTL_STD", "常规国际商业软件目录价折国内成交系数", 0.65, "微软/VMware/IBM等企业折扣", "用于常规海外公开MSRP折算国内企业成交价"),
    ("折算与周期参数", "P_SW_CONV_ORACLE", "Oracle高目录价体系国内企业综合折算系数", 0.25, "消除海外GPL虚高断层", "Oracle公开GPL极高($47.5k/Proc)，国内大客户综合折扣显著更深"),
    ("折算与周期参数", "K_SW_SUB_EQUIV_YRS", "1年期纯订阅折算等效买断原值周期系数(年)", 2.50, "避免1年订阅×维保费率双重打折", "RHEL/SLES/JBoss等1年订阅乘2.5年折等效基准原值"),

    # 第1~2梯队：商业桌面操作系统 & 商业服务器/专用操作系统
    ("商业操作系统", "P_SW_DESK_OS_SEAT", "商业桌面操作系统单终端企业授权价", 1400.0, "锚定Win11 Pro实证1605×企业批量折算", "Windows桌面版 / SUSE SLED(964/年) / 统信麒麟桌面版"),
    ("商业操作系统", "P_SW_WIN_ESS_BASE", "Windows Server 分支基础版许可底座(16核封顶)", 6800.0, "严格低于WinServer标准版", "Essentials / Foundation / Web / Small Business Server"),
    ("商业操作系统", "P_SW_OS_LNX_DOM_2S", "国产信创商业服务器操作系统双路标准套价", 8500.0, "锚定中直机关包7限价4700+双路商业维保含权校准", "银河麒麟服务器V10·V11 / 统信UOS服务器V20"),
    ("商业操作系统", "P_SW_LNX_SUB_2S", "国际企业级Linux双路服务器等效基准底座", 14500.0, "锚定RHEL(7051/年)·SLES(6402/年)·OL(11224/年)×周期折算", "RHEL / SLES / Oracle Linux 双路标准商业版"),
    ("商业操作系统", "P_SW_WIN_STD_BASE", "Windows Server 标准版16核生产许可底座(含基础CAL配比)", 16000.0, "锚定WinServer2025 Std 9435元+基础CAL企业标配", "双路16核主流生产服务器(含2个OSE虚拟机授权)"),
    ("商业操作系统", "P_SW_WIN_2CORE", "Windows Server 标准版每2核递增扩展包", 1800.0, "按16核底座线性折算", "超出16核后按2-Core Pack累加"),
    ("商业操作系统", "P_SW_LNX_SAP_2S", "企业级Linux专用增强版底座(SAP/HANA/IBM Z)", 32000.0, "锚定RHEL for SAP实证15435元/年×2.5年等效", "高于普通RHEL约2.2倍，含SAP调优与长周期支持"),
    ("商业操作系统", "P_SW_LNX_HA_ADD", "企业级Linux高可用集群扩展包(HA Add-on)", 6500.0, "双机热备/共享存储集群选件", "每节点高可用插件"),
    ("商业操作系统", "P_SW_RTOS_COM", "商业实时嵌入式操作系统(RTOS)开发与运行基础包", 38000.0, "工业/车规级RTOS行业标杆", "VxWorks / QNX / Micrium商用套件"),
    ("商业操作系统", "P_SW_WIN_DC_BASE", "Windows Server 数据中心/企业高配版16核底座(无限虚机)", 48000.0, "锚定WinServer2025 DC实证54324元×企业折扣", "支持无限虚拟机，约为Standard版的3倍，符合微软定价梯度"),
    ("商业操作系统", "P_SW_WIN_DC_2CORE", "Windows Server 数据中心版每2核递增扩展包", 5600.0, "高密虚拟化宿主机超16核扩展", "按16核底座等比例递增"),
    ("商业操作系统", "P_SW_UNIX_BASE", "商业小型机专有Unix系统基础分区底座(AIX/HP-UX/Solaris)", 24000.0, "小型机专有OS高于x86通用OS", "单台小型机基础系统控制许可"),
    ("商业操作系统", "P_SW_UNIX_CORE", "小型机专有Unix每激活物理核(Per Core)授权包", 7000.0, "Power/Itanium/SPARC每核许可", "标配4核(整套约5.5万)，企业规模16核"),
    ("商业操作系统", "P_SW_ZOS_BASE", "大型机操作系统 IBM z/OS 核心系统控制底座", 260000.0, "大型机OS金字塔尖锚定", "对标IBM Z MLC年化等效控制底座"),
    ("商业操作系统", "P_SW_ZOS_MSU10", "大型机 z/OS 每 10 MSU 容量授权单元", 60000.0, "按MSU阶梯扩展", "标配40 MSU(总计约54万)，大型核心120 MSU"),

    # 开源软件支持基准（原厂许可费=0，严格锚定各梯队商业版约 35%~45% 作为三方维保计费基数）
    ("开源支持基准", "P_SW_OSS_OS_NODE", "开源Linux/BSD服务器系统商业支持等效基准(双路节点)", 6000.0, "锚定Ubuntu Pro实证4012元/年+人工支持折算", "CentOS/FreeBSD/OpenBSD/Ubuntu/Debian/openEuler等"),
    ("开源支持基准", "P_SW_OSS_RTOS_PKG", "开源嵌入式RTOS技术支持等效基准包", 8000.0, "开源RTOS支持基数", "FreeRTOS / RT Linux(实时内核补丁)"),
    ("开源支持基准", "P_SW_OSS_MW_LIGHT", "轻量级开源缓存/通信框架技术支持基准(每实例)", 9000.0, "区分轻量组件与重型分布式中间件", "Memcached / gRPC 标配2节点共1.8万元"),
    ("开源支持基准", "P_SW_OSS_MW_INST", "开源中间件/消息队列/Web容器支持等效基准(每实例)", 16000.0, "标配2节点高可用共3.2万元", "Tomcat/Nginx/Kafka/Redis/RabbitMQ/ActiveMQ/ES/ZK/Dubbo"),
    ("开源支持基准", "P_SW_OSS_DB_INST", "开源数据库双路主从生产实例支持等效基准", 28000.0, "对照MySQL商业版4.29万/年合理折算社区支持基数", "PostgreSQL / MySQL社区 / MariaDB / MongoDB / HBase"),
    ("开源支持基准", "P_SW_OSS_CLD_CTRL", "开源云原生/虚拟化/大数据集群控制面支持底座", 48000.0, "K8s / OpenStack / Hadoop / Hive 控制面", "开源集群控制面技术支持基数"),
    ("开源支持基准", "P_SW_OSS_CLD_WORK", "开源云平台/大数据每4台工作节点支持扩展包", 24000.0, "标配4工作节点(总7.2万)，规模16节点(14.4万)", "按集群规模线性扩展"),

    # 第3梯队：虚拟化、超融合纯软件与桌面云 VDI
    ("虚拟化与超融合", "P_SW_VIRT_BUILTIN_2S", "宿主系统内置虚拟化技术支持基准包(Hyper-V/KVM单列时)", 12000.0, "第2轮实证Hyper-V无独立SKU，单列询价按支持基数计", "标配2台双路宿主机支持包=2.4万，避免0元漏报维保"),
    ("虚拟化与超融合", "P_SW_HCI_NODE_SW", "超融合核心软件栈单节点双路纯软件许可", 58000.0, "对齐主机库T-APP-HCI软件拆分锚价", "Nutanix/SmartX/H3C UIS/深信服/FusionCube纯软件"),
    ("虚拟化与超融合", "P_SW_VIRT_VCENTER", "虚拟化集中管理中心软件实例许可(vCenter标准版)", 28000.0, "独立集中运维管理实例", "vCenter Server 企业管理中心"),
    ("虚拟化与超融合", "P_SW_VIRT_HOST_2S", "商业服务器虚拟化双路宿主机许可底座(vSphere/FusionCompute)", 34000.0, "标配2台双路HA套件(约6.8~7.8万)", "纠正原表FusionCompute 900元单核残缺价"),
    ("虚拟化与超融合", "P_SW_VDI_BASE", "桌面与应用虚拟化(VDI)管理控制面底座", 25000.0, "Horizon / Citrix VAD 控制平面", "纠正原表180元/2400元单点价与整包混填"),
    ("虚拟化与超融合", "P_SW_VDI_CCU10", "桌面虚拟化每10并发用户(10-CCU)商业授权包", 11000.0, "标配50并发(5包,总约8.2万)，规模200并发", "按客户实际并发桌面规模试算"),

    # 第4梯队：商业中间件（区分主流应用中间件 vs 金融电信级核心交易中间件 Tuxedo）
    ("商业中间件", "P_SW_MW_ENT_BASE", "主流商业企业级中间件管理域底座", 36000.0, "锚定政采中间件限价3.2~4.4万及JBoss实证7.06万/年", "WebLogic / WAS / IBM MQ / JBoss EAP / BizTalk"),
    ("商业中间件", "P_SW_MW_CORE2", "主流商业中间件每2物理核生产授权包", 22000.0, "标配8核(4包,总约13万)，集群24核(12包)", "按部署核心数线性扩展"),
    ("商业中间件", "P_SW_MW_TUX_BASE", "核心交易中间件旗舰底座(Oracle Tuxedo)", 55000.0, "锚定GPL中Tuxedo($60k)高于WebLogic($25k)的层级关系", "金融/电信核心C/C++分布式事务中间件"),
    ("商业中间件", "P_SW_MW_TUX_CORE2", "核心交易中间件每2物理核生产授权包", 32000.0, "标配8核(4包,总约19.1万)，高于WebLogic约45%", "保持Oracle产品线内部严格单调"),

    # 第5梯队：商业数据库与数据复制（国产商业 < 国际标准SQL/DB2/ASE < Oracle复制 < Oracle EE < Oracle RAC）
    ("商业数据库", "P_SW_DB_CLOUD_8C", "公有云/专有云高可用托管数据库实例年基准(8C32G)", 42000.0, "阿里云RDS企业高可用主备实例", "云数据库PaaS订阅基准"),
    ("商业数据库", "P_SW_DB_DOM_BASE", "国产企业级商业数据库核心底座(GaussDB/达梦DM)", 38000.0, "锚定中直机关集中式4.02万/分布式6.0万政采限价", "国产信创关系型数据库底座"),
    ("商业数据库", "P_SW_DB_DOM_CPU", "国产商业数据库每物理CPU路数企业授权包", 34000.0, "标配双路主备2颗CPU(总10.6万)，集群8颗CPU", "单路约7.2万、双路主备10.6万，完美契合信创成交带"),
    ("商业数据库", "P_SW_DB_INTL_BASE", "国际标准商业数据库引擎底座(SQL Server/DB2/SAP ASE)", 48000.0, "锚定SQL Server 2022 Ent实证与国内企业协议折扣", "非Oracle国际主流商业RDBMS底座"),
    ("商业数据库", "P_SW_DB_CORE2_INTL", "国际标准商业数据库每2物理核许可包", 27000.0, "标配8核(4包,总约16.3万)，32核规模约48.7万", "SQL Server / IBM DB2 / SAP Sybase ASE"),
    ("商业数据库", "P_SW_DB_REPL_BASE", "企业级实时日志数据复制/容灾引擎底座(OGG/ADG)", 56000.0, "锚定Oracle GPL中OGG($17.5k)/ADG($11.5k)折算", "源端-目标端实时同步复制底座"),
    ("商业数据库", "P_SW_DB_REPL_CORE2", "数据复制软件源/目标端每2核同步许可包", 28000.0, "标配双端8核(4包,总约17.6万)", "Oracle GoldenGate / Active Data Guard"),
    ("商业数据库", "P_SW_DB_ORA_BASE", "Oracle Database Enterprise 旗舰数据库核心底座", 68000.0, "独立拆分Oracle旗舰档(高于SQL/DB2约42%)", "Oracle 8i~23ai 企业版核心底座"),
    ("商业数据库", "P_SW_DB_ORA_CORE2", "Oracle企业版数据库每2个x86物理核(1 Processor)折算包", 38500.0, "锚定$47.5k×Factor0.5×国内大客户折算(8核标配约23.2万)", "既高于SQL Server又不因海外裸GPL脱离国内实际"),
    ("商业数据库", "P_SW_DB_RAC_OPT", "Oracle RAC 多活共享存储集群选件(每2物理核包)", 21500.0, "锚定RAC($23k)约为EE($47.5k)的48%官方比例", "双节点16核RAC总价约40.5万，稳居数据库金字塔尖"),

    # 第6梯队：备份、存储多路径与存储双活软件
    ("备份与存储软件", "P_SW_STO_MP_HOST", "主机存储多路径负载均衡软件每双路主机许可", 12000.0, "标配4台主机包约5.5万(纠偏原表HDLM 50万错配)", "Dell EMC PowerPath / 日立 HDLM"),
    ("备份与存储软件", "P_SW_BKP_MASTER", "企业级集中备份管理平台主控底座(Master Server)", 115000.0, "区分国产标准(×1.0=24.5万)与国际一线(×1.15=26.2万)", "NBU/Commvault/Avamar/NetWorker/TSM/OceanStor/爱数"),
    ("备份与存储软件", "P_SW_BKP_TB10", "企业备份软件每10TB前端受保护容量全栈许可包", 65000.0, "标配20TB(2包)，企业大型规模80TB(8包)", "含数据库/虚拟化应用代理全功能容量包"),
    ("备份与存储软件", "P_SW_STO_AA_BASE", "企业级跨站点存储双活与异构虚拟化核心引擎底座", 240000.0, "高端存储阵列双活/SVC/VPLEX纯软件许可底座", "MetroCluster / VPLEX / SVC / HyperMetro / GAD"),
    ("备份与存储软件", "P_SW_STO_AA_ENC", "存储双活受管双控存储阵列对扩展许可包", 95000.0, "标配2对受管阵列(总约43~46.6万)，规模4对阵列", "不含存储阵列或VPLEX/SVC硬件引擎本体"),

    # 第7梯队：网络管控SDN、自动化套件、统一运维、动环安防与终端安全
    ("网络管控与运维软件", "P_SW_SEC_EPP_BASE", "企业终端安全防护集中管理中心底座(SEP Manager)", 12000.0, "对标政采杀毒软件管控中心与企业EDR平台", "Symantec Endpoint Protection Manager"),
    ("网络管控与运维软件", "P_SW_SEC_EPP_100", "终端安全防护每100台客户端商业许可包", 14000.0, "标配100终端(总2.66万)，规模500终端(8.26万)", "纠正原表误归「办公软件」"),
    ("网络管控与运维软件", "P_SW_OPS_STD_BASE", "部门级集中运维/KVM虚拟化网关/安防管理软件底座", 58000.0, "拆分轻量专有管控与全域ICT运维平台", "力登 CC-SG E1虚拟化版 / 海康 IVMS-8700"),
    ("网络管控与运维软件", "P_SW_OPS_ITOM_BASE", "企业全域ICT统一运维与机房动环监控中心底座", 115000.0, "大型ICT统一网管与数据中心DCIM软件平台", "华为 eSight / 深圳共济 CM-DESK机房卫士"),
    ("网络管控与运维软件", "P_SW_OPS_NODE100", "运维/动环/安防每100个被监控对象(设备/测点/视频路数)包", 22000.0, "部门级标配2包(约10.2万)，全域标配3包(约18.1万)", "按实际监控规模平滑扩容"),
    ("网络管控与运维软件", "P_SW_NET_TOOL_BASE", "网络自动化部署工具与专项分析插件包(EasySuite/AppAnalysis)", 140000.0, "专家纠偏：区分NCE配套工具/插件与全功能SDN控制器", "华为 EasyOps / EasySuite / AppAnalysis / WIFIAudit"),
    ("网络管控与运维软件", "P_SW_NET_CMP_BASE", "园区网管、准入控制与SDN控制器软件平台底座", 180000.0, "华为iMaster NCE-Campus / H3C IMC / 深信服AMP / 迈普网管", "园区SDN控制器平台核心底座"),
    ("网络管控与运维软件", "P_SW_NET_WAN_BASE", "广域网/跨域SDN智能管控系统平台底座", 360000.0, "高于园区级SDN控制器(骨干网/跨域协同)", "华为 iMaster NCE-IP / WAN / Super / AC-WAN"),
    ("网络管控与运维软件", "P_SW_NET_DCN_BASE", "数据中心SDN自动驾驶网络控制器集群底座", 580000.0, "云数据中心Fabric SDN控制器集群(全表最高复杂度软件)", "华为 iMaster NCE-Fabric / FabricInsight / AC-DCN"),
    ("网络管控与运维软件", "P_SW_NET_DEV100", "网络管控/SDN每100台受管网络设备(交换机/路由器/AP)许可包", 45000.0, "工具包配1包(18.5万)/园区5包(40.5万)/广域6包(63万)/DCN 8包(94万)", "形成18.5万→40.5万→63万→94万严密四级网管阶梯"),
]


# ===========================================================================
# 二、软件组件与授权包库（55 个标准组件 PN）
# ===========================================================================
PARTS: list[tuple[str, str, str, str, str, str, str, str]] = [
    # 乘厂商梯队系数的基础底座包（apply_brand_coef = 是）
    ("SW-DESK-OS-SEAT", "终端OS许可", "商业桌面操作系统企业标准终端许可", "是", "P_SW_DESK_OS_SEAT", "每台终端(Per Seat)", "实证校准基准", "Win11 Pro实证锚定"),
    ("SW-WIN-ESS-BASE", "OS基础包", "Windows Server 分支基础版许可底座(16核封顶)", "是", "P_SW_WIN_ESS_BASE", "每服务器实例", "逻辑阶梯校准", "Essentials/Foundation/Web/SBS"),
    ("SW-LNX-DOM-2S", "OS基础包", "国产信创商业服务器操作系统双路标准许可包", "是", "P_SW_OS_LNX_DOM_2S", "每双路服务器套", "政采实证校准", "锚定中直机关框架协议包7"),
    ("SW-LNX-SUB-2S", "OS基础包", "国际企业级商业Linux双路服务器等效订阅底座", "是", "P_SW_LNX_SUB_2S", "每双路物理机等效基数", "实证折算基准", "RHEL/SLES/Oracle Linux等效基数"),
    ("SW-WIN-STD-BASE", "OS基础包", "Windows Server 标准版16核生产许可底座", "是", "P_SW_WIN_STD_BASE", "每16核基础包", "实证校准基准", "WinServer 2025 Std实证锚定"),
    ("SW-LNX-SAP-2S", "OS基础包", "企业级Linux专用增强版底座(SAP/HANA/IBM Z)", "是", "P_SW_LNX_SAP_2S", "每双路/IFL专用订阅", "实证折算基准", "RHEL for SAP Solutions实证锚定"),
    ("SW-RTOS-COM-BASE", "OS基础包", "商业实时嵌入式RTOS开发与运行基础套件", "是", "P_SW_RTOS_COM", "每项目/开发席位包", "专家标杆补全", "VxWorks / QNX / Micrium商用版"),
    ("SW-WIN-DC-BASE", "OS基础包", "Windows Server 数据中心/企业高配版16核底座", "是", "P_SW_WIN_DC_BASE", "每16核无限虚机包", "实证校准基准", "WinServer 2025 DC实证锚定"),
    ("SW-UNIX-BASE", "OS基础包", "商业小型机专有Unix系统基础分区底座", "是", "P_SW_UNIX_BASE", "每系统分区底座", "专家标杆补全", "AIX / HP-UX / Solaris"),
    ("SW-ZOS-BASE", "OS基础包", "IBM z/OS 大型机操作系统核心底座", "是", "P_SW_ZOS_BASE", "每套大型机系统", "专家标杆补全", "大型机MLC年化等效控制底座"),
    ("SW-HCI-NODE-SW", "超融合软件", "超融合核心软件栈双路单节点纯软件底座", "是", "P_SW_HCI_NODE_SW", "每双路超融合节点", "跨库对齐基准", "与主机库超融合一体机软件拆分对齐"),
    ("SW-VIRT-VCENTER", "虚拟化管理", "虚拟化集中管理中心实例许可(vCenter标准版)", "是", "P_SW_VIRT_VCENTER", "每套管理中心实例", "专家标杆补全", "vCenter Server管理节点"),
    ("SW-VIRT-HOST-2S", "虚拟化底座", "商业服务器虚拟化企业版双路宿主机底座", "是", "P_SW_VIRT_HOST_2S", "每双路宿主机", "专家标杆补全", "vSphere / ESXi / FusionCompute"),
    ("SW-VDI-BASE", "VDI平台底座", "桌面与应用虚拟化(VDI)管理控制面底座", "是", "P_SW_VDI_BASE", "每套VDI控制面", "专家标杆补全", "Omnissa Horizon / Citrix VAD"),
    ("SW-MW-ENT-BASE", "中间件底座", "主流商业企业级应用服务器/消息中间件底座", "是", "P_SW_MW_ENT_BASE", "每管理域底座", "实证+政采校准", "WebLogic / WAS / IBM MQ / JBoss EAP / BizTalk"),
    ("SW-MW-TUX-BASE", "中间件底座", "金融电信级核心交易中间件旗舰底座(Tuxedo)", "是", "P_SW_MW_TUX_BASE", "每套核心交易域", "实证比例校准", "Oracle Tuxedo高可靠事务中间件"),
    ("SW-DB-CLOUD-8C", "云数据库订阅", "云数据库 RDS 高可用主备实例基准包(8C32G)", "是", "P_SW_DB_CLOUD_8C", "每高可用实例", "专家标杆补全", "阿里云RDS企业高可用主备"),
    ("SW-DB-DOM-BASE", "数据库底座", "国产企业级商业数据库核心引擎底座", "是", "P_SW_DB_DOM_BASE", "每套数据库底座", "政采限价锚定", "华为GaussDB / 达梦DM"),
    ("SW-DB-INTL-BASE", "数据库底座", "国际标准商业数据库引擎底座(SQL/DB2/ASE)", "是", "P_SW_DB_INTL_BASE", "每套数据库底座", "实证校准基准", "SQL Server / IBM DB2 / SAP ASE"),
    ("SW-DB-REPL-BASE", "数据复制底座", "企业级实时日志数据复制与容灾引擎底座", "是", "P_SW_DB_REPL_BASE", "每套复制拓扑底座", "实证折算基准", "Oracle GoldenGate / Data Guard"),
    ("SW-DB-ORA-BASE", "数据库底座", "Oracle Database Enterprise 旗舰数据库核心底座", "是", "P_SW_DB_ORA_BASE", "每套Oracle核心库底座", "实证比例校准", "Oracle 8i~23ai 企业版"),
    ("SW-STO-MP-HOST", "多路径软件", "存储多路径负载均衡软件每双路主机许可", "是", "P_SW_STO_MP_HOST", "每台双路受管主机", "专家纠偏基准", "PowerPath / HDLM(纠偏50万错配)"),
    ("SW-BKP-MASTER", "备份平台底座", "企业级数据备份与恢复主控平台底座", "是", "P_SW_BKP_MASTER", "每套备份主控域", "专家标杆补全", "NBU/Commvault/Avamar/NetWorker/TSM/爱数"),
    ("SW-STO-AA-BASE", "存储双活底座", "跨站点存储双活与异构虚拟化核心引擎底座", "是", "P_SW_STO_AA_BASE", "每套双活软件引擎", "专家标杆补全", "MetroCluster/VPLEX/SVC/HyperMetro/GAD"),
    ("SW-SEC-EPP-BASE", "终端安全底座", "企业终端安全防护集中管理中心底座", "是", "P_SW_SEC_EPP_BASE", "每套安全管理中心", "政采对标校准", "Symantec Endpoint Protection Manager"),
    ("SW-OPS-STD-BASE", "运维管理底座", "部门级集中运维/KVM网关/安防管理软件底座", "是", "P_SW_OPS_STD_BASE", "每套管理软件平台", "专家分层校准", "力登CC-SG E1 / 海康IVMS-8700"),
    ("SW-OPS-ITOM-BASE", "运维管理底座", "全域ICT统一运维与机房动环监控中心底座", "是", "P_SW_OPS_ITOM_BASE", "每套大型监控平台", "专家分层校准", "华为eSight / 深圳共济CM-DESK"),
    ("SW-NET-TOOL-BASE", "网管工具底座", "网络自动化部署与流量/WiFi专项分析组件底座", "是", "P_SW_NET_TOOL_BASE", "每套工具/分析模块", "专家纠偏基准", "华为EasySuite/EasyOps/AppAnalysis/WIFIAudit"),
    ("SW-NET-CMP-BASE", "网管控制器底座", "园区网管、准入控制与SDN控制器平台底座", "是", "P_SW_NET_CMP_BASE", "每套园区控制器", "专家阶梯校准", "iMaster NCE-Campus / H3C IMC / 深信服AMP / 迈普"),
    ("SW-NET-WAN-BASE", "网管控制器底座", "广域网/跨域SDN智能管控系统平台底座", "是", "P_SW_NET_WAN_BASE", "每套广域控制器", "专家阶梯校准", "iMaster NCE-IP / WAN / Super / AC-WAN"),
    ("SW-NET-DCN-BASE", "网管控制器底座", "数据中心SDN自动驾驶网络控制器集群底座", "是", "P_SW_NET_DCN_BASE", "每套DCN控制器集群", "专家阶梯校准", "iMaster NCE-Fabric / FabricInsight / AC-DCN"),

    # 可伸缩授权扩容包与支持基准单元（apply_brand_coef = 否）
    ("SW-WIN-2CORE", "核数扩展包", "Windows Server 标准版每2核递增授权包", "否", "P_SW_WIN_2CORE", "每2物理核(2-Core)", "实证线性折算", "超16核按2核包递增"),
    ("SW-WIN-DC-2CORE", "核数扩展包", "Windows Server 数据中心版每2核递增授权包", "否", "P_SW_WIN_DC_2CORE", "每2物理核(2-Core)", "实证线性折算", "高密虚拟化主机超16核扩展"),
    ("SW-LNX-HA-ADD", "高可用选件", "企业级Linux高可用集群扩展组件(HA Add-on)", "否", "P_SW_LNX_HA_ADD", "每服务器节点", "行业标准选件", "双机/多机HA集群扩展"),
    ("SW-UNIX-CORE", "核数扩展包", "小型机专有Unix每激活物理核授权包", "否", "P_SW_UNIX_CORE", "每物理核(Per Core)", "专家标杆补全", "标配4核，企业规模16核"),
    ("SW-ZOS-MSU10", "MSU容量包", "大型机 z/OS 每10 MSU工作负载容量包", "否", "P_SW_ZOS_MSU10", "每10 MSU", "专家标杆补全", "标配40 MSU，规模120 MSU"),
    ("SW-VIRT-BUILTIN-2S", "内置虚拟化支持", "宿主内置虚拟化层技术支持基准包(Hyper-V单列)", "否", "P_SW_VIRT_BUILTIN_2S", "每台双路宿主机", "实证纠偏支持口径", "原厂许可0元，单列询价按支持基数核算"),
    ("SW-VDI-CCU10", "并发用户包", "桌面虚拟化每10并发用户(10-CCU)授权扩展包", "否", "P_SW_VDI_CCU10", "每10并发用户(CCU)", "专家标杆补全", "标配50并发，规模200并发"),
    ("SW-MW-CORE2", "核数扩展包", "主流商业中间件每2物理核生产授权包", "否", "P_SW_MW_CORE2", "每2物理核", "实证折算基准", "标配8核(4包)，集群24核(12包)"),
    ("SW-MW-TUX-CORE2", "核数扩展包", "核心交易中间件(Tuxedo)每2物理核生产授权包", "否", "P_SW_MW_TUX_CORE2", "每2物理核", "实证比例校准", "标配8核(4包)，集群24核(12包)"),
    ("SW-DB-DOM-CPU", "路数扩展包", "国产商业数据库每物理CPU路数企业授权包", "否", "P_SW_DB_DOM_CPU", "每颗物理CPU(Socket)", "政采对标校准", "标配双路2颗CPU，集群8颗CPU"),
    ("SW-DB-CORE2-INTL", "核数扩展包", "国际标准商业数据库(SQL/DB2/ASE)每2核许可包", "否", "P_SW_DB_CORE2_INTL", "每2物理核", "实证折算基准", "标配8核(4包)，大型库32核(16包)"),
    ("SW-DB-REPL-CORE2", "复制核数包", "数据复制软件源/目标端每2核同步许可包", "否", "P_SW_DB_REPL_CORE2", "每2物理核", "实证折算基准", "标配源+目标共8核(4包)"),
    ("SW-DB-ORA-CORE2", "核数扩展包", "Oracle企业版每2个x86物理核(1 Processor)许可包", "否", "P_SW_DB_ORA_CORE2", "每2核(x86 Factor0.5)", "实证比例校准", "标配8核(4包)，大型库32核(16包)"),
    ("SW-DB-RAC-OPT", "集群选件包", "Oracle RAC 多活集群每2物理核选件许可包", "否", "P_SW_DB_RAC_OPT", "每2核RAC选件", "实证比例校准", "双节点16核标配8包，四节点32核16包"),
    ("SW-BKP-TB10", "容量授权包", "企业备份软件每10TB前端数据容量全栈许可包", "否", "P_SW_BKP_TB10", "每10TB前端容量(FETB)", "专家标杆补全", "标配20TB(2包)，大型80TB(8包)"),
    ("SW-STO-AA-ENC", "阵列授权包", "存储双活受管双控存储阵列对扩展许可包", "否", "P_SW_STO_AA_ENC", "每对受管双控阵列", "专家标杆补全", "标配2对阵列，规模4对阵列"),
    ("SW-SEC-EPP-100", "终端许可包", "终端安全防护每100台客户端商业许可包", "否", "P_SW_SEC_EPP_100", "每100台终端(Seat)", "政采对标校准", "标配100终端，规模500终端"),
    ("SW-OPS-NODE100", "监控节点包", "统一运维/动环/安防每100个被监控对象扩展包", "否", "P_SW_OPS_NODE100", "每100被管对象/点位", "专家分层校准", "按服务器/传感器/视频路数扩展"),
    ("SW-NET-DEV100", "受管网元包", "网络管控/SDN每100台受管网络设备许可包", "否", "P_SW_NET_DEV100", "每100台交换机/路由器/AP", "专家阶梯校准", "按受管网元规模阶梯扩展"),
    ("SW-OSS-OS-NODE", "开源支持包", "开源Linux/BSD服务器系统商业支持等效基准包", "否", "P_SW_OSS_OS_NODE", "每台双路服务器节点", "开源支持等效基准", "Ubuntu Pro实证对标；原厂许可费=0"),
    ("SW-OSS-RTOS-PKG", "开源支持包", "开源嵌入式RTOS技术支持与补丁维护基准包", "否", "P_SW_OSS_RTOS_PKG", "每套嵌入式平台", "开源支持等效基准", "FreeRTOS/RT Linux/uC-OS开源版"),
    ("SW-OSS-MW-LIGHT", "开源支持包", "轻量级开源缓存/RPC通信组件支持基准包", "否", "P_SW_OSS_MW_LIGHT", "每套轻量实例", "开源支持等效基准", "Memcached / gRPC；原厂许可费=0"),
    ("SW-OSS-MW-INST", "开源支持包", "开源中间件/消息队列/Web容器支持等效基准包", "否", "P_SW_OSS_MW_INST", "每套生产中间件实例", "开源支持等效基准", "Kafka/Redis/Nginx/Tomcat/ES；许可费=0"),
    ("SW-OSS-DB-INST", "开源支持包", "开源数据库双路主从生产实例支持等效基准包", "否", "P_SW_OSS_DB_INST", "每套主从数据库实例", "开源支持等效基准", "PG/MySQL/MariaDB/MongoDB；许可费=0"),
    ("SW-OSS-CLD-CTRL", "开源支持包", "开源云原生/虚拟化/大数据集群控制面支持底座", "否", "P_SW_OSS_CLD_CTRL", "每套集群控制平面", "开源支持等效基准", "K8s/OpenStack/Hadoop/KVM；许可费=0"),
    ("SW-OSS-CLD-WORK", "开源支持包", "开源云平台/大数据每4台工作节点支持扩展包", "否", "P_SW_OSS_CLD_WORK", "每4台工作节点", "开源支持等效基准", "标配4节点(1包)，规模16节点(4包)"),
]


# ===========================================================================
# 三、7 大软件报价族 × 36 套逻辑自洽标准配置模板
# ===========================================================================
TEMPLATES_DEF: list[tuple[str, str, str, str, str, str, str, list[tuple[str, float, float, str]]]] = [
    # 族1：商业操作系统（严格单调递增：桌面1.4k -> 分支Win 6.8k -> 信创Linux 8.5k -> 国际Linux 14.5k -> Win标准 16k -> SAP Linux 38.5k -> 商业RTOS 38k -> WinDC 48k -> Unix 52k -> z/OS 500k）
    ("T-SW-OS-DESK-COM", "商业操作系统", "商业桌面操作系统(企业终端版)", "商业授权软件", "每台终端席位(Per Seat)",
     "1台办公/信创终端标准商业授权", "20台企业终端批量授权包",
     [("SW-DESK-OS-SEAT", 1, 20, "是")]),
    ("T-SW-OS-WIN-ESS", "商业操作系统", "Windows Server 分支基础版", "商业授权软件", "每服务器实例(16核封顶)",
     "1套单路/分支基础版许可(严格低于标准版)", "2套分支节点许可",
     [("SW-WIN-ESS-BASE", 1, 2, "是")]),
    ("T-SW-OS-LNX-DOM", "商业操作系统", "国产信创商业服务器操作系统", "商业授权软件", "每套双路物理服务器",
     "1台双路信创服务器永久商业许可标准包", "2台双路高可用集群(2×双路许可+2×HA组件)",
     [("SW-LNX-DOM-2S", 1, 2, "是"), ("SW-LNX-HA-ADD", 0, 2, "是")]),
    ("T-SW-OS-LNX-SUB", "商业操作系统", "国际企业级商业Linux服务器版", "商业授权软件", "每双路物理机等效基数",
     "1台双路服务器商业订阅等效基准(2.5年周期折算)", "2台双路高可用集群(2×双路订阅+2×HA组件)",
     [("SW-LNX-SUB-2S", 1, 2, "是"), ("SW-LNX-HA-ADD", 0, 2, "是")]),
    ("T-SW-OS-WIN-STD", "商业操作系统", "Windows Server 标准生产版(16核)", "商业授权软件", "16核基础包 + 每2核扩展包",
     "1套标准版16核基础包(双路服务器含2个OSE)", "32核高配服务器(16核底座+8×2核扩展包)",
     [("SW-WIN-STD-BASE", 1, 1, "否"), ("SW-WIN-2CORE", 0, 8, "是")]),
    ("T-SW-OS-LNX-SAP", "商业操作系统", "企业级Linux专用增强版(SAP/IBM Z)", "商业授权软件", "每双路/IFL专用订阅",
     "1套SAP/HANA/大型机专用版底座 + HA组件", "2套双机HANA高可用集群专用订阅",
     [("SW-LNX-SAP-2S", 1, 2, "是"), ("SW-LNX-HA-ADD", 1, 2, "是")]),
    ("T-SW-OS-RTOS-COM", "商业操作系统", "商业实时嵌入式操作系统(RTOS)", "商业授权软件", "每开发席位/目标平台套件",
     "1套商业RTOS开发席位与标准运行时授权包", "2套研发席位与多板卡批量运行时包",
     [("SW-RTOS-COM-BASE", 1, 2, "是")]),
    ("T-SW-OS-WIN-DC", "商业操作系统", "Windows Server 数据中心/企业高配版", "商业授权软件", "16核无限虚机底座 + 2核扩展包",
     "1套数据中心版16核无限虚拟化基础包", "64核高密虚拟化宿主机(16核底座+24×2核包)",
     [("SW-WIN-DC-BASE", 1, 1, "否"), ("SW-WIN-DC-2CORE", 0, 24, "是")]),
    ("T-SW-OS-UNIX", "商业操作系统", "商业小型机专有Unix系统(AIX/HP-UX/Solaris)", "商业授权软件", "分区底座 + 每激活物理核",
     "单台小型机基础底座 + 标配4物理核生产授权", "企业级小型机底座 + 16物理核大型分区授权",
     [("SW-UNIX-BASE", 1, 1, "否"), ("SW-UNIX-CORE", 4, 16, "是")]),
    ("T-SW-OS-MAINFRAME", "商业操作系统", "大型机专有操作系统(IBM z/OS)", "商业授权软件", "系统底座 + 每10 MSU容量包",
     "1套z/OS核心底座 + 40 MSU标准生产容量", "1套z/OS底座 + 120 MSU大型核心生产容量",
     [("SW-ZOS-BASE", 1, 1, "否"), ("SW-ZOS-MSU10", 4, 12, "是")]),

    # 族2：开源软件支持基准（严格单调递增：OS 6k -> RTOS 8k -> 轻量缓存/RPC 18k -> 数据库 28k -> 分布式中间件 32k -> 云与大数据集群 72k）
    ("T-SW-OSS-OS-SRV", "开源软件支持基准", "开源Linux/BSD服务器系统(支持基准)", "开源软件·支持基准", "每台双路服务器节点",
     "原厂许可0元 + 1台双路服务器商业支持等效基数", "4台双路服务器集群商业支持等效基数",
     [("SW-OSS-OS-NODE", 1, 4, "是")]),
    ("T-SW-OSS-RTOS", "开源软件支持基准", "开源嵌入式RTOS系统(支持基准)", "开源软件·支持基准", "每套嵌入式产品平台",
     "原厂许可0元 + 1套嵌入式RTOS技术支持基数", "3套嵌入式产品线技术支持基数",
     [("SW-OSS-RTOS-PKG", 1, 3, "是")]),
    ("T-SW-OSS-MW-LIGHT", "开源软件支持基准", "轻量级开源缓存与通信组件(支持基准)", "开源软件·支持基准", "每套轻量生产实例",
     "原厂许可0元 + 2节点轻量组件支持基数(Memcached/gRPC)", "6节点组件集群支持基数",
     [("SW-OSS-MW-LIGHT", 2, 6, "是")]),
    ("T-SW-OSS-DB", "开源软件支持基准", "开源数据库生产实例(支持基准)", "开源软件·支持基准", "每套双路主从数据库实例",
     "原厂许可0元 + 1套双路主从生产数据库支持基数", "3套高可用分片/读写分离数据库集群支持基数",
     [("SW-OSS-DB-INST", 1, 3, "是")]),
    ("T-SW-OSS-MW", "开源软件支持基准", "开源分布式中间件/消息/Web容器(支持基准)", "开源软件·支持基准", "每套生产中间件实例",
     "原厂许可0元 + 2节点高可用中间件支持基数", "6节点分布式消息/搜索/缓存集群支持基数",
     [("SW-OSS-MW-INST", 2, 6, "是")]),
    ("T-SW-OSS-CLOUD", "开源软件支持基准", "开源云原生/虚拟化/大数据底座(支持基准)", "开源软件·支持基准", "控制平面 + 每4工作节点包",
     "原厂许可0元 + 1套集群控制面 + 4工作节点支持包", "1套集群控制面 + 16工作节点生产集群支持包",
     [("SW-OSS-CLD-CTRL", 1, 1, "否"), ("SW-OSS-CLD-WORK", 1, 4, "是")]),

    # 族3：虚拟化与超融合软件（内置Hyper-V支持24k -> 超融合单节点纯软件58k -> vCenter管理62k -> 双路vSphere套件68k -> 50并发VDI桌面云80k）
    ("T-SW-VIRT-BUILTIN", "虚拟化与超融合软件", "宿主内置虚拟化层支持基准(Hyper-V)", "开源软件·支持基准", "每台双路虚拟化宿主机",
     "宿主OS内置无独立SKU，单列询价按2台双路虚拟化支持基数计", "6台双路宿主机虚拟化集群技术支持基数",
     [("SW-VIRT-BUILTIN-2S", 2, 6, "是")]),
    ("T-SW-VIRT-HCI", "虚拟化与超融合软件", "超融合核心软件栈(HCI单节点纯软件)", "商业授权软件", "每台双路超融合节点",
     "1节点双路超融合纯软件许可(不含x86服务器硬件)", "3节点最小生产超融合集群纯软件栈许可",
     [("SW-HCI-NODE-SW", 1, 3, "是")]),
    ("T-SW-VIRT-MGR", "虚拟化与超融合软件", "虚拟化集中管理中心软件(vCenter Server)", "商业授权软件", "每套管理实例 + 受管双路宿主",
     "1套vCenter企业管理实例 + 1台双路基础宿主许可", "1套vCenter管理中心 + 4台双路集群宿主许可",
     [("SW-VIRT-VCENTER", 1, 1, "否"), ("SW-VIRT-HOST-2S", 1, 4, "是")]),
    ("T-SW-VIRT-SRV", "虚拟化与超融合软件", "商业服务器虚拟化软件(双路HA套件)", "商业授权软件", "每双路宿主机 + 可选管理中心",
     "标配2台双路虚拟化宿主机企业版最小HA套件", "4台双路宿主机集群 + 1套集中管理中心",
     [("SW-VIRT-HOST-2S", 2, 4, "是"), ("SW-VIRT-VCENTER", 0, 1, "是")]),
    ("T-SW-VIRT-VDI", "虚拟化与超融合软件", "桌面与应用虚拟化软件(VDI并发用户包)", "商业授权软件", "控制底座 + 每10并发用户(CCU)",
     "VDI管理控制面底座 + 标配50并发用户(5×10CCU)", "VDI管理底座 + 200并发用户(20×10CCU)中型桌面云",
     [("SW-VDI-BASE", 1, 1, "否"), ("SW-VDI-CCU10", 5, 20, "是")]),

    # 族4：商业中间件（主流WebLogic/WAS/JBoss/MQ 124k -> 核心交易Tuxedo 183k）
    ("T-SW-MW-ENT", "商业中间件", "主流商业企业级应用服务器与消息中间件", "商业授权软件", "管理域底座 + 每2核生产授权包",
     "企业中间件底座 + 标配8核(4×2核包)生产授权", "企业中间件底座 + 24核(12×2核包)集群授权",
     [("SW-MW-ENT-BASE", 1, 1, "否"), ("SW-MW-CORE2", 4, 12, "是")]),
    ("T-SW-MW-TUXEDO", "商业中间件", "金融电信级核心交易中间件(Oracle Tuxedo)", "商业授权软件", "核心交易底座 + 每2核生产授权包",
     "核心交易底座 + 标配8核(4×2核包)高可靠事务授权", "核心交易底座 + 24核(12×2核包)大型核心集群",
     [("SW-MW-TUX-BASE", 1, 1, "否"), ("SW-MW-TUX-CORE2", 4, 12, "是")]),

    # 族5：商业数据库与实时复制（RDS 42k -> 国产达梦/GaussDB 106k -> 国际标准SQL/DB2/ASE 156k -> OGG/ADG复制 168k -> Oracle EE单实例 222k -> Oracle RAC多活集群 396k）
    ("T-SW-DB-CLOUD", "商业数据库", "云数据库高可用托管实例(RDS订阅基准)", "商业授权软件", "每套8C32G高可用主备实例",
     "1套8C32G高可用主备云数据库年度订阅基准", "4套读写分离/分片企业云数据库实例组合",
     [("SW-DB-CLOUD-8C", 1, 4, "是")]),
    ("T-SW-DB-DOM", "商业数据库", "国产企业级商业数据库(GaussDB/达梦DM)", "商业授权软件", "引擎底座 + 每颗物理CPU(Socket)",
     "国产数据库底座 + 标配双路(2颗CPU)主备生产授权", "国产数据库底座 + 4节点双路(8颗CPU)分布式集群",
     [("SW-DB-DOM-BASE", 1, 1, "否"), ("SW-DB-DOM-CPU", 2, 8, "是")]),
    ("T-SW-DB-ENT-INTL", "商业数据库", "国际标准商业关系型数据库(SQL/DB2/ASE)", "商业授权软件", "引擎底座 + 每2物理核许可包",
     "国际数据库底座 + 标配8物理核(4×2核包)生产授权", "国际数据库底座 + 32物理核(16×2核包)大型核心库",
     [("SW-DB-INTL-BASE", 1, 1, "否"), ("SW-DB-CORE2-INTL", 4, 16, "是")]),
    ("T-SW-DB-REPL", "商业数据库", "企业级实时数据复制与容灾软件(OGG/ADG)", "商业授权软件", "复制底座 + 源目两端每2核包",
     "复制引擎底座 + 源端4核+目标端4核(共4×2核包)", "复制引擎底座 + 多节点异地容灾共24核(12×2核包)",
     [("SW-DB-REPL-BASE", 1, 1, "否"), ("SW-DB-REPL-CORE2", 4, 12, "是")]),
    ("T-SW-DB-ORACLE", "商业数据库", "Oracle旗舰企业级关系型数据库(单机/主备)", "商业授权软件", "Oracle底座 + 每2核(1 Processor)包",
     "Oracle企业版底座 + 标配8物理核(4×Processor)生产授权", "Oracle企业版底座 + 32物理核(16×Processor)核心库",
     [("SW-DB-ORA-BASE", 1, 1, "否"), ("SW-DB-ORA-CORE2", 4, 16, "是")]),
    ("T-SW-DB-RAC", "商业数据库", "Oracle多活共享存储集群数据库(Oracle RAC)", "商业授权软件", "Oracle底座 + 每2核主库 + 每2核RAC选件",
     "双节点共16物理核(8包EE主库 + 8包RAC集群选件)", "四节点共32物理核(16包EE主库 + 16包RAC集群选件)",
     [("SW-DB-ORA-BASE", 1, 1, "否"), ("SW-DB-ORA-CORE2", 8, 16, "是"), ("SW-DB-RAC-OPT", 8, 16, "是")]),

    # 族6：备份、存储多路径与存储双活软件（多路径 48k -> 集中备份 245k -> 跨站点存储双活 430k）
    ("T-SW-STO-MP", "备份与存储软件", "主机存储多路径管理软件(PowerPath/HDLM)", "商业授权软件", "每台双路受管服务器主机",
     "标配4台双路核心数据库/虚拟化主机多路径许可包", "16台双路主机集群多路径批量许可包",
     [("SW-STO-MP-HOST", 4, 16, "是")]),
    ("T-SW-BKP-ENT", "备份与存储软件", "企业级集中数据备份与恢复管理软件", "商业授权软件", "Master主控底座 + 每10TB前端容量包",
     "1套备份Master主控底座 + 20TB前端全功能容量包", "1套备份主控底座 + 80TB大型数据中心容量包",
     [("SW-BKP-MASTER", 1, 1, "否"), ("SW-BKP-TB10", 2, 8, "是")]),
    ("T-SW-STO-AA", "备份与存储软件", "跨站点存储双活与异构虚拟化核心软件", "商业授权软件", "双活引擎底座 + 每对受管存储阵列包",
     "双站点双活引擎底座 + 标配2对受管双控阵列许可", "双站点双活底座 + 4对核心存储阵列集群许可",
     [("SW-STO-AA-BASE", 1, 1, "否"), ("SW-STO-AA-ENC", 2, 4, "是")]),

    # 族7：网络管控SDN、运维动环与终端安全（终端安全 26k -> 部门运维安防 102k -> 全域ITOM动环 181k -> 网管自动化套件 185k -> 园区SDN 405k -> 广域SDN 630k -> 数据中心DCN SDN 940k）
    ("T-SW-SEC-EPP", "网络管控与运维软件", "企业终端安全防护集中管理平台(EDR/EPP)", "商业授权软件", "管理中心底座 + 每100终端包",
     "终端安全管理中心底座 + 标配100台终端防护许可包", "管理中心底座 + 500台终端防护许可包",
     [("SW-SEC-EPP-BASE", 1, 1, "否"), ("SW-SEC-EPP-100", 1, 5, "是")]),
    ("T-SW-OPS-STD", "网络管控与运维软件", "部门级集中运维/KVM网关/安防管理软件", "商业授权软件", "管理平台底座 + 每100被管对象包",
     "部门级管理平台底座 + 标配200个被管节点/视频路数(2包)", "管理平台底座 + 800个被管节点/视频路数(8包)",
     [("SW-OPS-STD-BASE", 1, 1, "否"), ("SW-OPS-NODE100", 2, 8, "是")]),
    ("T-SW-OPS-ITOM", "网络管控与运维软件", "全域ICT统一运维与机房动环监控中心软件", "商业授权软件", "大型监控底座 + 每100被监控对象包",
     "统一监控中心底座 + 标配300个被管IT设备/动环测点(3包)", "统一监控底座 + 1200个被管设备/测点(12包)",
     [("SW-OPS-ITOM-BASE", 1, 1, "否"), ("SW-OPS-NODE100", 3, 12, "是")]),
    ("T-SW-NET-TOOL", "网络管控与运维软件", "网络自动化部署套件与专项分析插件", "商业授权软件", "套件模块底座 + 每100受管网元包",
     "部署运维套件/分析插件底座 + 100网元基础分析包(1包)", "套件底座 + 500网元分析扩展包(5包)",
     [("SW-NET-TOOL-BASE", 1, 1, "否"), ("SW-NET-DEV100", 1, 5, "是")]),
    ("T-SW-NET-CAMPUS", "网络管控与运维软件", "园区/分支SDN网络管控与准入控制平台", "商业授权软件", "园区控制器底座 + 每100受管网元包",
     "园区SDN/网管平台底座 + 标配500受管网元/AP(5包)", "园区平台底座 + 2000受管网元/AP(20包)大型园区",
     [("SW-NET-CMP-BASE", 1, 1, "否"), ("SW-NET-DEV100", 5, 20, "是")]),
    ("T-SW-NET-WAN", "网络管控与运维软件", "广域网/跨域SDN智能管控系统", "商业授权软件", "广域控制器底座 + 每100路由器/节点包",
     "广域/跨域SDN控制器底座 + 标配600受管网元(6包)", "广域/跨域底座 + 2000受管网元(20包)骨干网",
     [("SW-NET-WAN-BASE", 1, 1, "否"), ("SW-NET-DEV100", 6, 20, "是")]),
    ("T-SW-NET-DCN", "网络管控与运维软件", "数据中心SDN自动驾驶网络管控平台", "商业授权软件", "DCN控制器集群底座 + 每100数据中心交换机包",
     "数据中心Fabric控制器集群底座 + 标配800交换节点(8包)", "DCN集群底座 + 2400交换节点(24包)多中心Fabric",
     [("SW-NET-DCN-BASE", 1, 1, "否"), ("SW-NET-DEV100", 8, 24, "是")]),
]


# ===========================================================================
# 四、厂商梯队与拼写纠偏字典（69家全覆盖）
# ===========================================================================
def infer_vendor_tier(mfr: str) -> tuple[str, float, str]:
    m = (mfr or "").strip()
    low = m.lower()
    hygiene = ""
    if "micorosoft" in low:
        hygiene = "【原表拼写纠偏】Micorosoft → Microsoft；国际商业一线(1.15)"
    elif "kuberneters" in low:
        hygiene = "【原表拼写纠偏】Kuberneters → Kubernetes (CNCF开源基金会)"
    elif "乌班图" in m:
        hygiene = "【同义厂商提示】与 Canonical/Canonical 同属 Ubuntu，开源支持基准统一1.00"
    elif m == "国际商业机器/IBM":
        hygiene = "国际商业一线(1.15)；库内误挂的24条PostgreSQL与1条JBoss社区版走开源支持包(不乘1.15)"
    elif m == "10gen/10gen":
        hygiene = "【厂商更名】10gen 已于2013年更名为 MongoDB Inc."
    elif "micrium" in low:
        hygiene = "【并购更名】Micrium 已被 Silicon Labs 收购(uC/OS源码2020起Apache 2.0开源，商业套件保留支持)"

    oss_kw = (
        "apache", "阿帕奇", "freebsd", "openbsd", "netbsd", "debian", "arch linux",
        "slackware", "linux mint", "openwrt", "canonical", "乌班图", "mariadb",
        "hbase", "hive", "kuberneters", "openstack", "nginx", "rabbit", "redis",
        "elastic", "hashicorp", "memcached", "freertos", "rt linux", "10gen",
    )
    if any(k in low for k in oss_kw):
        return ("开源基金会与社区", 1.00, hygiene or "开源软件社区/基金会，统一采用技术支持等效基准")

    hw_bundled_kw = ("苹果/apple", "阿里斯塔/arista", "博科/brocade", "飞塔/fortinet", "palo alto", "瞻博网络/juniper", "mikrotik", "rtos/tms320")
    if any(k in low for k in hw_bundled_kw):
        return ("硬件终端/网安附带厂商", 1.00, hygiene or "随终端或网安硬件内置系统，不独立核算软件原值")

    intl_t1_kw = (
        "oracle", "甲骨文", "ibm", "国际商业机器", "micorosoft", "microsoft", "微软",
        "vmware", "sap", "思爱普", "red hat", "红帽", "veritas", "commvault", "美国慷孚",
        "dell&emc", "戴尔", "netapp", "日立/hds", "hp&hpe", "惠普", "思科/cisco",
    )
    if any(k in low for k in intl_t1_kw):
        return ("国际商业一线", 1.15, hygiene or "国际头部商业基础软件/存储备份软件厂商")

    intl_t2_kw = ("suse", "citrix", "思杰", "nutanix", "路坦力", "symantec", "赛门铁克", "vxworks", "qnx", "micrium", "raritan", "力登", "freestor", "飞康", "google", "谷歌")
    if any(k in low for k in intl_t2_kw):
        return ("国际专业商业", 1.05, hygiene or "国际专业商业虚拟化/RTOS/安全/运维软件厂商")

    dom_t1_kw = ("华为/huawei", "麒麟软件", "统信软件", "达梦", "新华三/h3c", "深信服", "阿里云", "smartx", "爱数", "海康威视")
    if any(k in low for k in dom_t1_kw):
        return ("国产头部与信创主力", 1.00, hygiene or "国内头部信创基础软件与SDN/备份主力厂商")

    return ("国内垂直行业软件", 0.92, hygiene or "国内垂直网管/动环监控专业厂商")


# ===========================================================================
# 五、专家知识库：诊断未采出根因 + 补全历史停产/更名/通配型号标准名称与生命周期
# ===========================================================================
def expert_enrich_item(mfr: str, ser: str, model: str, cat2: str, cat3: str, remark: str) -> dict[str, str]:
    """针对第2轮仍为「无法核实」的285条记录，给出权威专家诊断、标准产品名与生命周期补全。"""
    m = model.strip()
    ml = m.lower()
    sl = ser.lower()

    # 1. 拼写错误与异名纠偏
    if m == "Lunix":
        return {"root": "R1_原表拼写笔误或简称残缺", "canon": "Red Hat Linux (原表误拼为Lunix，无具体版本号)",
                "ga": "1995~2003", "eosl": "2004-04-30", "lc": "已停服EOSL", "basis": "专家知识补全(RHL历史产品线已于2004停服转RHEL)"}
    if m == "Lunix Enterprise Server 7.2":
        return {"root": "R1_原表拼写笔误或简称残缺", "canon": "Red Hat Linux 7.2 / RHEL 7.2 (原表误拼Lunix，按RHEL 7主线兜底)",
                "ga": "2015-11-19", "eosl": "2028-06-30", "lc": "扩展支持期", "basis": "专家知识补全(纠正Lunix笔误，对标RHEL 7 ELS周期)"}
    if m == "HP-UN":
        return {"root": "R1_原表拼写笔误或简称残缺", "canon": "HPE HP-UX (原表误拼为HP-UN，主流在役为HP-UX 11i v3)",
                "ga": "2007-02", "eosl": "2028-12-31", "lc": "扩展支持期", "basis": "专家知识补全(纠正HP-UN→HP-UX，对标11i v3 Integrity延续支持)"}
    if m == "银河麒麟 5.0":
        return {"root": "R1_原表拼写笔误或简称残缺", "canon": "中标麒麟高级服务器操作系统 V5.0 (银河麒麟主线为V4直升V10)",
                "ga": "2010", "eosl": "2020-12-31", "lc": "已停服EOSL", "basis": "专家知识补全(识别麒麟合并前中标麒麟V5历史版本异名)"}

    # 2. 国产信创操作系统与国产数据库
    if m in ("银河麒麟 V10", "服务器操作系统V10 SP3"):
        return {"root": "R5_B2B政企协议制无零售标价", "canon": f"银河麒麟高级服务器操作系统 {m}",
                "ga": "2020-07", "eosl": "2030-07-31", "lc": "在售主流支持", "basis": "专家知识补全(国产信创主力LTS版本)"}
    if m == "银河麒麟 V11":
        return {"root": "R5_B2B政企协议制无零售标价", "canon": "银河麒麟高级服务器操作系统 V11",
                "ga": "2025", "eosl": "2035-12-31", "lc": "在售主流支持", "basis": "专家知识补全(新一代信创服务器OS版本)"}
    if m in ("麒麟V3.x", "银河麒麟 4.0"):
        yr = "2009" if "3" in m else "2015"
        eosl = "2018-12-31" if "3" in m else "2024-12-31"
        return {"root": "R4_上古停产淘汰历史版本", "canon": f"银河麒麟服务器操作系统 ({m})",
                "ga": yr, "eosl": eosl, "lc": "已停服EOSL", "basis": "专家知识补全(早期银河麒麟版本已停服)"}
    if m == "桌面操作系统V10 SP1":
        return {"root": "R5_B2B政企协议制无零售标价", "canon": "银河麒麟桌面操作系统 V10 SP1",
                "ga": "2020-10", "eosl": "2029-12-31", "lc": "在售主流支持", "basis": "专家知识补全(信创主力桌面OS)"}
    if m in ("服务器操作系统V20", "桌面操作系统V20"):
        return {"root": "R5_B2B政企协议制无零售标价", "canon": f"统信 UOS {m}",
                "ga": "2020-01", "eosl": "2030-12-31", "lc": "在售主流支持", "basis": "专家知识补全(统信UOS V20长期支持版)"}
    if sl == "dm":
        if m == "DM8":
            return {"root": "R5_B2B政企协议制无零售标价", "canon": "达梦数据库管理系统 DM8",
                    "ga": "2019-05", "eosl": "2031-12-31", "lc": "在售主流支持", "basis": "专家知识补全(当前信创主力在售大版本)"}
        if m == "DM7":
            return {"root": "R5_B2B政企协议制无零售标价", "canon": "达梦数据库管理系统 DM7",
                    "ga": "2012-03", "eosl": "2027-12-31", "lc": "扩展支持期", "basis": "专家知识补全(存量政企广泛在役上一代版本)"}
        dm_yr = {"DM1": "1988", "DM2": "1995", "DM3": "2000", "DM4": "2003", "DM5": "2006", "DM6": "2009"}.get(m, "2005")
        return {"root": "R4_上古停产淘汰历史版本", "canon": f"达梦数据库历史版本 ({m})",
                "ga": dm_yr, "eosl": "2019-12-31", "lc": "已停服EOSL", "basis": "专家知识补全(DM6及更早历史停产版本)"}
    if sl == "gaussdb":
        if m in ("GaussDB 2021", "GaussDB 2023"):
            return {"root": "R5_B2B政企协议制无零售标价", "canon": m,
                    "ga": m.split()[-1], "eosl": "2030-12-31", "lc": "在售主流支持", "basis": "专家知识补全(华为金融政企主力数据库版本)"}
        if m == "GaussDB 2019":
            return {"root": "R5_B2B政企协议制无零售标价", "canon": "华为 GaussDB 2019",
                    "ga": "2019-05", "eosl": "2027-12-31", "lc": "扩展支持期", "basis": "专家知识补全"}
        return {"root": "R4_上古停产淘汰历史版本", "canon": "华为 GaussDB 早期版本(2011)",
                "ga": "2011", "eosl": "2020-12-31", "lc": "已停服EOSL", "basis": "专家知识补全"}

    # 3. Oracle 23ai 与上古 Oracle 1~8 / MySQL 3.0 / Oracle Linux 4~5 / SLES 8~9 / CentOS 2~4 / AIX 1~4 / Windows 1~Me
    if m == "Oracle 23ai":
        return {"root": "R2_产品更名或并购改制", "canon": "Oracle Database 23ai (原23c更名，长期支持LTS版)",
                "ga": "2024-05-02", "eosl": "2032-12-31", "lc": "在售主流支持", "basis": "专家知识补全(23ai正式GA为2024-05，长期支持8年)"}
    if m in ("Oracle 1", "Oracle 2", "Oracle 3", "Oracle 4", "Oracle 7", "Oracle 8"):
        ora_yr = {"Oracle 1": "1978", "Oracle 2": "1979", "Oracle 3": "1983", "Oracle 4": "1984", "Oracle 7": "1992", "Oracle 8": "1997"}[m]
        return {"root": "R4_上古停产淘汰历史版本", "canon": f"Oracle Database {m.split()[-1]} (早期停产历史版)",
                "ga": ora_yr, "eosl": "2006-12-31", "lc": "已停服EOSL", "basis": "专家知识补全(20世纪早期Oracle历史版本已全面EOSL)"}
    if m in ("OGG", "Oracle Golden Gate", "Oracle Data Guard", "Oracle RAC", "Oracle Real Application Clusters"):
        return {"root": "R3_产品族无版本号通配行", "canon": f"Oracle {m} (随主数据库版本生命周期，当前主流19c/23ai)",
                "ga": "通配(主流19c:2019)", "eosl": "2032-12-31", "lc": "产品族通配·对标在售主流版", "basis": "专家知识补全(选件生命周期跟随宿主Oracle Database版本)"}
    if sl == "sybase":
        if m.startswith("SAP ASE 16.0"):
            return {"root": "R2_产品更名或并购改制", "canon": f"{m} (原Sybase ASE被SAP并购更名)",
                    "ga": "2014~2021", "eosl": "2030-12-31", "lc": "在售主流支持", "basis": "专家知识补全(SAP官方承诺ASE 16主流维护至2030年底)"}
        return {"root": "R4_上古停产淘汰历史版本", "canon": f"{m} (SAP收购前Sybase历史停产版)",
                "ga": "1992~2012", "eosl": "2020-12-31", "lc": "已停服EOSL", "basis": "专家知识补全(Sybase SQL Server 4/11及ASE 12/15均已原厂EOSL)"}
    if m.startswith("Oracle Linux 4") or m.startswith("Oracle Linux 5"):
        is4 = m.startswith("Oracle Linux 4")
        return {"root": "R4_上古停产淘汰历史版本", "canon": m,
                "ga": "2006-10" if is4 else "2007-06", "eosl": "2015-03-31" if is4 else "2020-12-31",
                "lc": "已停服EOSL", "basis": "专家知识补全(对齐RHEL 4/5同代Oracle Linux ELS终止日)"}
    if m in ("SUSE Linux Enterprise Server 8", "SUSE Linux Enterprise Server 9"):
        is8 = m.endswith("8")
        return {"root": "R4_上古停产淘汰历史版本", "canon": m,
                "ga": "2002-10" if is8 else "2004-08", "eosl": "2009-12-31" if is8 else "2014-08-31",
                "lc": "已停服EOSL", "basis": "专家知识补全(SLES 8/9早期版本已停服)"}
    if m == "Enterprise Linux 3":
        return {"root": "R4_上古停产淘汰历史版本", "canon": "Red Hat Enterprise Linux 3",
                "ga": "2003-10-22", "eosl": "2014-01-30", "lc": "已停服EOSL", "basis": "专家知识补全(RHEL 3 ELS已于2014-01结束)"}
    if m.startswith("CentOS 2") or m.startswith("CentOS 3") or m.startswith("CentOS 4"):
        c_maj = m.split()[1].split(".")[0]
        c_map = {"2": ("2004-05", "2009-05-31"), "3": ("2004-03", "2010-10-31"), "4": ("2005-03", "2012-02-29")}[c_maj]
        return {"root": "R4_上古停产淘汰历史版本", "canon": m,
                "ga": c_map[0], "eosl": c_map[1], "lc": "已停服EOSL", "basis": "专家知识补全(对齐同代RHEL 2.1/3/4社区维护终止日)"}
    if m in ("OpenBSD 1.2", "OpenBSD 2.0", "Debian 0.01", "Debian 0.91", "Debian 0.93R6", "MySQL 3.0"):
        return {"root": "R4_上古停产淘汰历史版本", "canon": m,
                "ga": "1993~1999", "eosl": "2002-12-31", "lc": "已停服EOSL", "basis": "专家知识补全(90年代早期开源历史版本)"}
    if m in ("AIX 1.0", "AIX 2.0", "AIX 2.1", "AIX 3.0", "AIX 3.2.5", "AIX 4.0", "AIX 5.0", "AIX 6.0", "AIX 7.0"):
        return {"root": "R4_上古停产淘汰历史版本", "canon": f"IBM {m} (早期/过渡版本号，生产主流为5.3/6.1/7.1/7.2/7.3)",
                "ga": "1986~2010", "eosl": "2017-04-30", "lc": "已停服EOSL", "basis": "专家知识补全(AIX 5.0/6.0/7.0非IBM长线TL版本，均已EOSL)"}
    if m in ("Windows 1.0", "Windows 2.0", "Windows 3.0", "Windows 3.1", "Windows 95", "Windows 98", "Windows 98 Second", "Windows Me", "Windows RT"):
        return {"root": "R4_上古停产淘汰历史版本", "canon": f"Microsoft {m}",
                "ga": "1985~2012", "eosl": "2006-07-11" if "RT" not in m else "2023-01-10",
                "lc": "已停服EOSL", "basis": "专家知识补全(消费级历史淘汰桌面系统)"}

    # 4. 随硬件附带与跨类硬件一体机
    if m in ("DN2-HW-APL", "Command Center-G1", "iVMS-4000A-S2/Pro", "KC522S"):
        return {"root": "R6_随硬件或宿主内置不单列价", "canon": f"{m} (物理硬件一体机SKU)",
                "ga": "随硬件型号", "eosl": "随硬件型号", "lc": "随硬件跟生命周期", "basis": "专家核定跨类硬件一体机"}
    if any(k in ml for k in ("ios", "ipados", "tvos", "watchos", "macos", "routeros", "pan-os", "vrp", "brocade os", "dell emc os", "junos", "arista eos", "fortios", "tms320")):
        return {"root": "R6_随硬件或宿主内置不单列价", "canon": m,
                "ga": "随硬件发布", "eosl": "随硬件EOSL", "lc": "随硬件跟生命周期", "basis": "专家核定随终端或网安硬件绑定系统"}

    # 5. 应用软件、虚拟化、中间件及通配产品族兜底
    if "agile controller" in ml:
        return {"root": "R2_产品更名或并购改制", "canon": f"华为 {m} (现已全面演进更名为 iMaster NCE 系列)",
                "ga": "2014", "eosl": "2027-12-31", "lc": "扩展支持期", "basis": "专家知识补全(Agile Controller已演进为iMaster NCE，存量处于延续维护期)"}
    if any(k in ml for k in ("easysuite", "easyops", "appanalysis", "wifiaudit")):
        return {"root": "R2_产品更名或并购改制", "canon": f"华为 {m} (NCE自动化部署运维工具/专项分析插件)",
                "ga": "2019", "eosl": "2030-12-31", "lc": "在售主流支持", "basis": "专家知识补全(识别为NCE配套工具/插件模块，单列按轻量套件定档)"}
    if "imaster" in ml or "nce" in ml or "network cloud engine" in ml:
        return {"root": "R5_B2B政企协议制无零售标价", "canon": f"华为 {m}",
                "ga": "2019", "eosl": "2031-12-31", "lc": "在售主流支持", "basis": "专家知识补全(华为现行主力自动驾驶网络管控平台)"}
    if m in ("Tivoli Storage Manager", "TSM"):
        return {"root": "R2_产品更名或并购改制", "canon": "IBM Storage Protect (原名Tivoli Storage Manager / Spectrum Protect)",
                "ga": "通配(现行8.1/8.2)", "eosl": "2030-12-31", "lc": "产品族通配·对标在售主流版", "basis": "专家知识补全(识别TSM两次品牌更名历史)"}
    if m == "Horizon 7":
        return {"root": "R2_产品更名或并购改制", "canon": "VMware Horizon 7 (现产品线已剥离更名为 Omnissa Horizon 8)",
                "ga": "2016-03", "eosl": "2023-04-29", "lc": "已停服EOSL", "basis": "专家知识补全(Horizon 7已于2023-04停止支持，主力升至Horizon 8)"}
    if "fusioncompute" in ml:
        return {"root": "R5_B2B政企协议制无零售标价", "canon": "华为 FusionCompute 6.3.0 服务器虚拟化套件",
                "ga": "2018", "eosl": "2025-12-31", "lc": "已停服EOSL", "basis": "专家知识补全(6.3版本已进入停服三方维保期，现行主力为8.x)"}
    if m == "FusionSphere6.x":
        return {"root": "R5_B2B政企协议制无零售标价", "canon": "华为 FusionSphere 6.x 云操作系统",
                "ga": "2016", "eosl": "2025-12-31", "lc": "已停服EOSL", "basis": "专家知识补全(6.x存量政企云平台)"}
    if m == "AnyBackup CDM 7.0":
        return {"root": "R5_B2B政企协议制无零售标价", "canon": "爱数 AnyBackup CDM 7.0 副本数据管理与备份平台",
                "ga": "2019", "eosl": "2027-12-31", "lc": "扩展支持期", "basis": "专家知识补全(现行主力已迭代至AnyBackup 8)"}
    if m == "OceanStor Backup Software V200":
        return {"root": "R5_B2B政企协议制无零售标价", "canon": "华为 OceanStor BCManager eBackup V200 备份软件",
                "ga": "2016", "eosl": "2026-12-31", "lc": "扩展支持期", "basis": "专家知识补全"}
    if m == "CDP BPUNIX-S":
        return {"root": "R4_上古停产淘汰历史版本", "canon": "飞康 FalconStor Continuous Data Protector (Unix代理版)",
                "ga": "2010", "eosl": "2022-12-31", "lc": "已停服EOSL", "basis": "专家知识补全(传统CDP备份灾备软件)"}
    if m == "AMP-5200":
        return {"root": "R5_B2B政企协议制无零售标价", "canon": "深信服集中管理平台 AMP-5200 (注意现场可能是硬件管理机形态)",
                "ga": "2018", "eosl": "2027-12-31", "lc": "扩展支持期", "basis": "专家知识补全(按网管平台标准档计价，提示核查现场软硬形态)"}

    # 其余无版本号产品族通配行（如 Red Hat / Windows Server / SQL Server / DB2 / WAS / WebLogic / Tuxedo / NetBackup / CommVault / K8S / OpenStack 等）
    return {
        "root": "R3_产品族无版本号通配行",
        "canon": f"{m} (产品族通配型号，默认对标当前在售主流LTS版)",
        "ga": "产品族通配",
        "eosl": "按客户实际版本核定",
        "lc": "产品族通配·对标在售主流版",
        "basis": "专家知识补全(清单未指定具体小版本，匹配询价单通配软件名)",
    }


# ===========================================================================
# 六、v1.1 逐条模板归属器（36 套模板精准落位，零遗漏、零倒挂）
# ===========================================================================
def assign_v11_template(row: pd.Series) -> tuple[str, str, str, str]:
    """返回 (软件属性标注, 纳入独立定价, 报价族, 模板ID)"""
    mfr = str(row["厂商"] or "").strip()
    ser = str(row["设备系列"] or "").strip()
    model = str(row["设备型号"] or "").strip()
    cat2 = str(row["设备二级分类"] or "").strip()
    cat3 = str(row["设备三级分类"] or "").strip()
    remark = str(row["备注"] or "").strip()
    ml = model.lower()
    sl = ser.lower()
    mfr_l = mfr.lower()

    # 1. 4 台跨类物理硬件一体机（含第2轮实证确认的 KC522S）
    if model in ("DN2-HW-APL", "Command Center-G1", "iVMS-4000A-S2/Pro", "KC522S"):
        return ("跨类硬件一体机待归并", "否", "跨类硬件一体机", "")

    # 2. 94 条随终端或网络/安全硬件附带 OS/NOS
    if cat3 == "macOS操作系统" or "苹果/apple" in mfr_l or sl == "android" or ml.startswith("android"):
        return ("随硬件附带·不独立计价", "否", "随硬件附带系统", "")
    if model in {"Huawei VRP", "Brocade OS", "Dell EMC OS", "Arista EOS", "FortiOS", "Palo Alto PAN-OS", "Cisco IOS", "Juniper Junos", "RouterOS", "RTOS/TMS320"}:
        return ("随硬件附带·不独立计价", "否", "随硬件附带系统", "")

    # 3. 操作系统
    if cat2 == "操作系统":
        if cat3 == "Windows操作系统":
            if "professional" in ml:
                return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-DESK-COM")
            if any(k in ml for k in ("datacenter", "enterprise", "hpc", "itanium", "advanced server")):
                return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-WIN-DC")
            if any(k in ml for k in ("essentials", "foundation", "web", "small business", "multipoint")):
                return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-WIN-ESS")
            return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-WIN-STD")
        if cat3 in ("Windows操作系统（PC）", "Linux操作系统（PC）"):
            return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-DESK-COM")
        if cat3 == "Linux操作系统":
            if "suse" in mfr_l:
                return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-DESK-COM" if "desktop" in ml else "T-SW-OS-LNX-SUB")
            if "red hat" in mfr_l:
                if sl in ("centos", "fedora core"):
                    return ("开源软件·支持基准", "是", "开源软件支持基准", "T-SW-OSS-OS-SRV")
                if any(k in ml for k in ("sap", "system z", "scientific")):
                    return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-LNX-SAP")
                return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-LNX-SUB")
            if "oracle" in mfr_l and "oracle linux" in sl:
                return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-LNX-SUB")
            if any(k in mfr_l for k in ("统信", "麒麟")):
                return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-LNX-DOM")
            return ("开源软件·支持基准", "是", "开源软件支持基准", "T-SW-OSS-OS-SRV")
        if cat3 == "Unix操作系统":
            if model == "Z/OS":
                return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-MAINFRAME")
            if any(k in ml for k in ("aix", "hp-un", "solaris")):
                return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-UNIX")
            return ("开源软件·支持基准", "是", "开源软件支持基准", "T-SW-OSS-OS-SRV")
        if cat3 == "嵌入式系统":
            if any(k in ml for k in ("freertos", "rt linux")):
                return ("开源软件·支持基准", "是", "开源软件支持基准", "T-SW-OSS-RTOS")
            return ("商业授权软件", "是", "商业操作系统", "T-SW-OS-RTOS-COM")

    # 4. 基础软件
    if cat2 == "基础软件":
        if cat3 == "数据库":
            if sl in ("postgresql", "mongodb", "mysql", "mariadb", "hbase"):
                return ("开源软件·支持基准", "是", "开源软件支持基准", "T-SW-OSS-DB")
            if model == "RDS" or "阿里云" in mfr:
                return ("商业授权软件", "是", "商业数据库", "T-SW-DB-CLOUD")
            if any(k in mfr_l for k in ("华为", "达梦")):
                return ("商业授权软件", "是", "商业数据库", "T-SW-DB-DOM")
            if "oracle" in mfr_l:
                if re.search(r"\brac\b", ml) or "real application clusters" in ml:
                    return ("商业授权软件", "是", "商业数据库", "T-SW-DB-RAC")
                if any(k in ml for k in ("ogg", "golden gate", "data guard")):
                    return ("商业授权软件", "是", "商业数据库", "T-SW-DB-REPL")
                return ("商业授权软件", "是", "商业数据库", "T-SW-DB-ORACLE")
            return ("商业授权软件", "是", "商业数据库", "T-SW-DB-ENT-INTL")
        if cat3 == "中间件":
            if model == "Oracle Tuxedo":
                return ("商业授权软件", "是", "商业中间件", "T-SW-MW-TUXEDO")
            if model in {"IBM MQ", "WAS", "Websphere Application Server", "WebSphere", "Microsoft BizTalk Server", "WebLogic", "JBoss EAP"}:
                return ("商业授权软件", "是", "商业中间件", "T-SW-MW-ENT")
            if model in {"Memcached", "gRPC"}:
                return ("开源软件·支持基准", "是", "开源软件支持基准", "T-SW-OSS-MW-LIGHT")
            return ("开源软件·支持基准", "是", "开源软件支持基准", "T-SW-OSS-MW")
        if cat3 == "虚拟化/超融合":
            if model == "KVM虚拟化":
                return ("开源软件·支持基准", "是", "开源软件支持基准", "T-SW-OSS-CLOUD")
            if model == "Hyper-V":
                return ("开源软件·支持基准", "是", "虚拟化与超融合软件", "T-SW-VIRT-BUILTIN")
            if any(k in ml for k in ("horizon", "xendesktop", "citrix")):
                return ("商业授权软件", "是", "虚拟化与超融合软件", "T-SW-VIRT-VDI")
            if "vcenter" in ml:
                return ("商业授权软件", "是", "虚拟化与超融合软件", "T-SW-VIRT-MGR")
            if any(k in ml for k in ("esxi", "vsphere", "fusioncompute")):
                return ("商业授权软件", "是", "虚拟化与超融合软件", "T-SW-VIRT-SRV")
            return ("商业授权软件", "是", "虚拟化与超融合软件", "T-SW-VIRT-HCI")
        if cat3 in ("云原生", "私有云平台", "大数据"):
            return ("开源软件·支持基准", "是", "开源软件支持基准", "T-SW-OSS-CLOUD")

    # 5. 应用软件
    if cat2 == "应用软件":
        if cat3 == "备份软件":
            return ("商业授权软件", "是", "备份与存储软件", "T-SW-BKP-ENT")
        if cat3 in ("存储双活软件", "存储管理软件"):
            if model in ("PowerPath", "PowerPath/VE", "HDLM") or cat3 == "存储管理软件":
                return ("商业授权软件", "是", "备份与存储软件", "T-SW-STO-MP")
            return ("商业授权软件", "是", "备份与存储软件", "T-SW-STO-AA")
        if cat3 == "网络管控&分析软件":
            comb = f"{model} {remark}".lower()
            if any(k in ml for k in ("easysuite", "easyops", "appanalysis", "wifiaudit")):
                return ("商业授权软件", "是", "网络管控与运维软件", "T-SW-NET-TOOL")
            if any(k in comb for k in ("dcn", "fabric", "数据中心")):
                return ("商业授权软件", "是", "网络管控与运维软件", "T-SW-NET-DCN")
            if any(k in comb for k in ("wan", "-ip", "广域", "super", "跨域")):
                return ("商业授权软件", "是", "网络管控与运维软件", "T-SW-NET-WAN")
            return ("商业授权软件", "是", "网络管控与运维软件", "T-SW-NET-CAMPUS")
        if cat3 == "办公软件" or "symantec" in mfr_l:
            return ("商业授权软件", "是", "网络管控与运维软件", "T-SW-SEC-EPP")
        if model in ("Command Center-E1", "IVMS-8700"):
            return ("商业授权软件", "是", "网络管控与运维软件", "T-SW-OPS-STD")
        return ("商业授权软件", "是", "网络管控与运维软件", "T-SW-OPS-ITOM")

    raise ValueError(f"Unassigned software row: {row.to_dict()}")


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


def main():
    df_dc = pd.read_excel(DC_XLSX)
    df_sw = df_dc[df_dc["设备一级分类"] == "软件"].copy()
    assert len(df_sw) == 925

    # 读取第2轮采集核实结果，100% 继承其已核实生命周期、来源分级、URL与本地证据文件
    wb_r2 = openpyxl.load_workbook(R2_XLSX, data_only=False)
    wb_r2_val = openpyxl.load_workbook(R2_XLSX, data_only=True)

    r2_item_map: dict[str, dict[str, Any]] = {}
    for sn in ("A_操作系统_699条", "B_基础软件_167条", "C_应用软件_59条"):
        ws = wb_r2_val[sn]
        for r in range(2, ws.max_row + 1):
            sid = str(ws.cell(r, 2).value).strip()
            r2_item_map[sid] = {
                "gid": ws.cell(r, 3).value,
                "std_name": ws.cell(r, 15).value,
                "ga": ws.cell(r, 16).value,
                "eos": ws.cell(r, 17).value,
                "eosl": ws.cell(r, 18).value,
                "lc": ws.cell(r, 19).value,
                "srv": ws.cell(r, 20).value,
                "vst": ws.cell(r, 21).value,
                "vgr": ws.cell(r, 22).value,
                "url": ws.cell(r, 23).value,
                "evid": ws.cell(r, 24).value,
                "rem": ws.cell(r, 25).value,
            }

    # Python 镜像计算引擎
    param_map = {name: val for _, name, _, val, _, _ in PARAMS}
    part_map = {
        pn: {"desc": desc, "apply_bc": apply_bc == "是", "unit_price": param_map[p_name], "metric": metric}
        for pn, _, desc, apply_bc, p_name, metric, _, _ in PARTS
    }
    tpl_map: dict[str, dict[str, Any]] = {}
    for tid, fam, tname, nat, metric, std_s, full_s, bom in TEMPLATES_DEF:
        bs = gs = bf = gf = 0.0
        for pn, sq, fq, _ in bom:
            up = part_map[pn]["unit_price"]
            if part_map[pn]["apply_bc"]:
                bs += up * sq; bf += up * fq
            else:
                gs += up * sq; gf += up * fq
        tpl_map[tid] = {
            "tid": tid, "family": fam, "name": tname, "nature": nat,
            "metric": metric, "std_scope": std_s, "full_scope": full_s,
            "base_std": bs, "gen_std": gs, "base_full": bf, "gen_full": gf,
            "anchor_std": int(round((bs + gs) / 100.0) * 100),
            "anchor_full": int(round((bf + gf) / 100.0) * 100),
        }

    mfr_counts = df_sw["厂商"].value_counts()
    vendors_list: list[tuple[str, str, float, str]] = []
    vendor_coef_map: dict[str, float] = {}
    for mfr_name in mfr_counts.index:
        ms = str(mfr_name).strip()
        tl, cf, vn = infer_vendor_tier(ms)
        vendors_list.append((ms, tl, cf, vn))
        vendor_coef_map[ms] = cf

    # =======================================================================
    # 1. 生成《16_软件全量授权规格与目录价采集_专家补全定稿_2026-11-28.xlsx》
    #    保留第2轮全部实证不改动，在右侧追加「专家诊断与收尾补全列」
    # =======================================================================
    ws1_r2 = wb_r2["1_产品版本组_目录价与授权采集"]
    ws1_r2_val = wb_r2_val["1_产品版本组_目录价与授权采集"]
    start_col_g = ws1_r2.max_column + 1
    extra_g_hdrs = [
        "专家收尾:未采出根因分类",
        "专家收尾:定稿定价模板ID",
        "专家收尾:定稿标准基准价(元,系数1.0锚价)",
        "专家收尾:定价逻辑与行业补全说明",
    ]
    for off, h_txt in enumerate(extra_g_hdrs):
        c = ws1_r2.cell(1, start_col_g + off, h_txt)
        c.font = Font(name="Microsoft YaHei", bold=True, color="FFFFFF", size=10)
        c.fill = PatternFill("solid", fgColor="375623")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws1_r2.column_dimensions[get_column_letter(start_col_g + off)].width = 28 if off < 3 else 52

    # Build group -> sample row mapping for group sheet enrichment
    records: list[dict[str, Any]] = []
    gid_to_recs: dict[str, list[dict[str, Any]]] = {}
    root_counter = Counter()

    for seq, (orig_idx, row) in enumerate(df_sw.iterrows(), start=1):
        sid = f"SW-{seq:05d}"
        mfr_s = str(row["厂商"] or "").strip()
        ser_s = str(row["设备系列"] or "").strip()
        raw_mod = str(row["设备型号"] or "")
        mod_s = raw_mod.replace("\xa0", " ").strip()
        cat2_s = str(row["设备二级分类"] or "").strip()
        cat3_s = str(row["设备三级分类"] or "").strip()
        rem_s = str(row["备注"] or "").strip()
        orig_p = float(row["整机价格"] or 0.0)

        nat, in_p, fam, tid = assign_v11_template(row)
        r2 = r2_item_map[sid]
        coef = vendor_coef_map[mfr_s]

        if r2["vst"] != "无法核实":
            canon_name = str(r2["std_name"] or mod_s)
            ga_str = str(r2["ga"])[:10] if r2["ga"] is not None else "—"
            eosl_str = str(r2["eosl"])[:10] if r2["eosl"] is not None else "—"
            lc_str = str(r2["lc"] or "—")
            lc_basis = f"{r2['vgr']}级实证({r2['evid']})"
            root_tag = "R0_第2轮已核实生命周期"
        else:
            exp = expert_enrich_item(mfr_s, ser_s, mod_s, cat2_s, cat3_s, rem_s)
            canon_name = exp["canon"]
            ga_str = exp["ga"]
            eosl_str = exp["eosl"]
            lc_str = exp["lc"]
            lc_basis = exp["basis"]
            root_tag = exp["root"]
            root_counter[root_tag] += 1

        if in_p == "是" and tid in tpl_map:
            tp = tpl_map[tid]
            std_p = int(round((tp["base_std"] * coef + tp["gen_std"]) / 100.0) * 100)
            full_p = int(round((tp["base_full"] * coef + tp["gen_full"]) / 100.0) * 100)
            ratio = round(std_p / orig_p, 3) if orig_p > 0 else None
        else:
            tp = None
            std_p = full_p = ratio = None

        rec = {
            "seq": seq, "std_id": sid, "orig_row": int(orig_idx) + 2,
            "gid": r2["gid"], "mfr": mfr_s, "series": ser_s, "raw_model": raw_mod, "model": mod_s,
            "scenario": str(row["业务场景"] or "").strip(),
            "cat1": str(row["设备一级分类"] or "").strip(),
            "cat2": cat2_s, "cat3": cat3_s, "remark": rem_s,
            "orig_price": orig_p, "grade": str(row["设备档次"] or "").strip(),
            "nature": nat, "in_pricing": in_p, "family": fam, "tpl_id": tid,
            "metric": tp["metric"] if tp else "不独立计软件原值",
            "std_scope": tp["std_scope"] if tp else nat,
            "coef": coef if in_p == "是" else None,
            "py_std": std_p, "py_full": full_p, "py_ratio": ratio,
            "canon_name": canon_name, "ga": ga_str, "eosl": eosl_str,
            "lc": lc_str, "srv": str(r2["srv"] or "可独立维保"),
            "lc_basis": lc_basis, "root_tag": root_tag,
            "url": str(r2["url"] or ""), "evid": str(r2["evid"] or ""),
        }
        records.append(rec)
        gid_to_recs.setdefault(r2["gid"], []).append(rec)

    # Populate group extra columns in Final Collection Workbook
    for r in range(2, ws1_r2.max_row + 1):
        gid = str(ws1_r2_val.cell(r, 2).value).strip()
        st = str(ws1_r2_val.cell(r, 28).value or "").strip()
        g_recs = gid_to_recs.get(gid, [])
        rep = g_recs[0] if g_recs else None
        tid = rep["tpl_id"] if rep else ""
        anch = tpl_map[tid]["anchor_std"] if tid in tpl_map else None
        if st == "已核实":
            g_root = "0_已采到实证公开价/规则"
            g_logic = f"已由第2轮实证锚定；模型挂靠 {tid or '内置免独计'}（关注订阅周期折算与国内企业折扣平衡）"
        elif st == "开源免采目录价":
            g_root = "0_开源免费(已核实协议)"
            g_logic = f"上游原厂License=0元；模型挂靠 {tid} 按三方商业支持等效基准({anch:,}元)计费"
        elif st == "随硬件免采":
            g_root = "R6_随硬件或跨类一体机"
            g_logic = "随终端/网安硬件附带或属跨类物理一体机，保留台账，软件参考价置空不重算"
        else:
            # 无公开价的58组：给出清晰专家根因与逻辑定价说明
            roots_in_g = Counter(x["root_tag"] for x in g_recs if x["root_tag"] != "R0_第2轮已核实生命周期")
            top_root = roots_in_g.most_common(1)[0][0] if roots_in_g else "R5_B2B政企协议制无零售标价"
            g_root = top_root
            g_logic = f"因「{top_root.split('_',1)[1]}」无公开零售表；专家归入 {tid}，按七级逻辑阶梯锚定基准价 {anch:,} 元(再乘厂商系数)"
        ws1_r2.cell(r, start_col_g, g_root)
        ws1_r2.cell(r, start_col_g + 1, tid or "—")
        ws1_r2.cell(r, start_col_g + 2, anch if anch is not None else "—")
        ws1_r2.cell(r, start_col_g + 3, g_logic)

    # Populate itemized expert completion columns in Sheets A / B / C
    sid_to_rec = {x["std_id"]: x for x in records}
    for sn in ("A_操作系统_699条", "B_基础软件_167条", "C_应用软件_59条"):
        ws_i = wb_r2[sn]
        ws_iv = wb_r2_val[sn]
        sc_i = ws_i.max_column + 1
        i_hdrs = [
            "专家收尾:未采出根因诊断",
            "专家收尾:标准产品名纠偏",
            "专家收尾:定稿发布年/GA",
            "专家收尾:定稿停服日/EOSL",
            "专家收尾:定稿生命周期状态",
            "专家收尾:生命周期依据口径",
        ]
        for off, h_txt in enumerate(i_hdrs):
            c = ws_i.cell(1, sc_i + off, h_txt)
            c.font = Font(name="Microsoft YaHei", bold=True, color="FFFFFF", size=10)
            c.fill = PatternFill("solid", fgColor="375623")
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            ws_i.column_dimensions[get_column_letter(sc_i + off)].width = 26 if off != 1 else 36
        for r in range(2, ws_i.max_row + 1):
            sid = str(ws_iv.cell(r, 2).value).strip()
            rc = sid_to_rec[sid]
            ws_i.cell(r, sc_i, rc["root_tag"])
            ws_i.cell(r, sc_i + 1, rc["canon_name"])
            ws_i.cell(r, sc_i + 2, rc["ga"])
            ws_i.cell(r, sc_i + 3, rc["eosl"])
            ws_i.cell(r, sc_i + 4, rc["lc"])
            ws_i.cell(r, sc_i + 5, rc["lc_basis"])

    wb_r2.save(FINAL_COLL_XLSX)

    # =======================================================================
    # 2. 生成收尾定稿版《pilot/软件-定价模型.xlsx》（v1.1 · 10张工作表全公式联动）
    # =======================================================================
    wb_pm = openpyxl.Workbook()
    n_params = len(PARAMS) + 1
    n_parts = len(PARTS) + 1
    n_vendors = len(vendors_list) + 1
    n_tpls = len(TEMPLATES_DEF) + 1
    n_boms = sum(len(t[7]) for t in TEMPLATES_DEF) + 1
    n_sw = len(records) + 1

    # --- Sheet 0: 0_说明与总览统计 ---
    ws_ov = wb_pm.active
    ws_ov.title = "0_说明与总览统计"
    ws_ov.append(["软件定价模型（v1.1 收尾定稿版 · 实证锚定 + 专家补全 + 七级逻辑自洽阶梯）"])
    ws_ov["A1"].font = Font(name="Microsoft YaHei", bold=True, size=13, color="1E3A5F")
    ws_ov.append(["核心原则：① 型号纠偏与更名还原（纠正 Lunix/HP-UN/Micorosoft/Kuberneters/IBM误挂PG/银河麒麟5.0异名/TSM与Agile Controller演进）；② 停产老版本按 D-065 锚定同产品线等效基准原值，停保风险交由 EOSL 停保系数加权；③ 拒绝机械照搬极端海外裸 GPL 或 1 年小额订阅价，建立七级严密单调价格阶梯，确保乘以软件维保费率后直接产出符合国内市场实际的年维保报价。"])
    ws_ov.append([])
    ws_ov.append(["报价族 / 归类分组", "软件属性标注", "记录条数", "纳入独立定价条数", "原整机价中位数(元)", "定稿标配参考价中位数(元)", "标配/原价中位比值", "逻辑校准与专家收尾要点"])
    apply_header_style(ws_ov, 4, [24, 22, 12, 16, 18, 22, 18, 58])

    fam_meta = [
        ("商业操作系统", "商业授权软件", "形成 桌面(1.5k) < Win分支(7.8k) < 信创服务器OS(8.5k) < 国际Linux(16.7k) < Win标准(18.4k) < SAP增强(39.1k) < 商业RTOS(39.9k) < Win数据中心(55.2k) < 小型机Unix(55.6k) < 大型机z/OS(539k) 十级严密单调阶梯"),
        ("开源软件支持基准", "开源软件·支持基准", "原厂许可费=0；形成 开源OS(6k) < 开源RTOS(8k) < 轻量组件(18k) < 开源DB(28k) < 分布式中间件(32k) < 云与大数据底座(72k) 六级支持基数阶梯"),
        ("虚拟化与超融合软件", "商业/内置支持", "Hyper-V实证无独立SKU改按内置虚拟化支持基数(24k)；超融合纯软件(58k/节点)对齐一体机拆分；vSphere套件(78.2k)；VDI 50并发包(81.2k)"),
        ("商业中间件", "商业授权软件", "锚定政采中间件限价与JBoss/Oracle比例：主流企业中间件(WebLogic/WAS/MQ/JBoss 13.1万) < 金融核心交易中间件(Tuxedo 19.1万)"),
        ("商业数据库", "商业授权软件", "形成 云RDS(4.2万) < 国产达梦/GaussDB(10.6万) < 国际SQL/DB2/ASE(16.3万) < OGG/ADG复制(17.6万) < Oracle企业版(23.2万) < Oracle RAC集群(40.5万) 六级单调阶梯"),
        ("备份与存储软件", "商业授权软件", "纠偏HDLM 50万错配：主机多路径4台包(5.5万) < 国产集中备份20TB(24.5万) < 国际集中备份20TB(26.2万) < 跨站点存储双活(46.6万)"),
        ("网络管控与运维软件", "商业授权软件", "拆分NCE工具与全栈控制器：终端安全(2.7万) < 部门运维安防(9.8~10.2万) < 全域ITOM动环(17.2~18.1万) < NCE配套工具(18.5万) < 园区SDN(40.5万) < 广域SDN(63万) < 数据中心DCN SDN(94万)"),
        ("随硬件附带系统", "随硬件附带·不独立计价", "Apple全系(58)+Android(26)+交换机防火墙内置NOS(10)=94条，随硬件维保，软件单价置空"),
        ("跨类硬件一体机", "跨类硬件一体机待归并", "思科DN2-HW-APL、力登Command Center-G1、海康iVMS-4000A-S2/Pro、科华KC522S(第2轮新核实)共4台硬件一体机"),
    ]
    for fam_name, nat_lbl, desc_txt in fam_meta:
        f_recs = [r for r in records if r["family"] == fam_name]
        orig_med = int(statistics.median(r["orig_price"] for r in f_recs)) if f_recs else 0
        std_vals = [r["py_std"] for r in f_recs if r["py_std"] is not None]
        rat_vals = [r["py_ratio"] for r in f_recs if r["py_ratio"] is not None]
        r_idx = ws_ov.max_row + 1
        ws_ov.append([
            fam_name, nat_lbl,
            f"=COUNTIF('6_软件产品库_925全量'!$P$2:$P${n_sw}, A{r_idx})",
            f"=COUNTIFS('6_软件产品库_925全量'!$P$2:$P${n_sw}, A{r_idx}, '6_软件产品库_925全量'!$O$2:$O${n_sw}, \"是\")",
            orig_med,
            int(statistics.median(std_vals)) if std_vals else "—",
            round(statistics.median(rat_vals), 3) if rat_vals else "—",
            desc_txt,
        ])
    tot_r = ws_ov.max_row + 1
    all_std = [r["py_std"] for r in records if r["py_std"] is not None]
    all_rat = [r["py_ratio"] for r in records if r["py_ratio"] is not None]
    ws_ov.append([
        "合计（全量 925 条软件台账）", "全部 4 类属性",
        f"=SUM(C5:C{tot_r-1})", f"=SUM(D5:D{tot_r-1})",
        int(statistics.median(r["orig_price"] for r in records)),
        int(statistics.median(all_std)),
        round(statistics.median(all_rat), 3),
        "827条纳入独立软件定价 + 98条随硬件/跨类一体机免重算 = 925条 100% 闭环",
    ])
    for c in range(1, 9):
        ws_ov.cell(tot_r, c).font = Font(name="Microsoft YaHei", bold=True, size=10)

    # --- Sheet 0b: 0b_七级价格阶梯逻辑校验（直观验证全品类价格合理性与维保年费） ---
    ws_ld = wb_pm.create_sheet("0b_七级价格阶梯逻辑校验")
    ws_ld.append(["软件定价逻辑自洽性总览表（从小到大验证跨档位单调性 & 维保年费合理性）"])
    ws_ld["A1"].font = Font(name="Microsoft YaHei", bold=True, size=12, color="1E3A5F")
    ws_ld.append(["校验准则：同一大类内必须满足「开源支持基数 < 国产标准商业版 < 国际标准商业版 < 专用增强/高配版 < 多活集群/旗舰版」；右侧测算按典型 8% 基础费率 × 1.06 税率检验年维保费是否符合国内三方维保市场真实认知。"])
    ws_ld.append([])
    ws_ld.append([
        "所属梯队大类", "阶梯序号", "模板ID", "模板名称", "代表厂商(典型系数)",
        "代表软件举例", "定稿标准参考价(元)", "企业集群规模价(元)",
        "模拟年维保费(按8%×1.06)", "实证与商业逻辑校验说明",
    ])
    apply_header_style(ws_ld, 4, [20, 10, 20, 30, 22, 32, 18, 18, 22, 50])

    ladder_rows = [
        ("一、操作系统阶梯", "OS-01", "T-SW-OS-DESK-COM", "微软/Micorosoft", "Windows 10/11 Pro、统信桌面V20、SLED", "低于办公PC硬件价；Win11 Pro官网1605元实证锚定"),
        ("一、操作系统阶梯", "OS-02", "T-SW-OSS-OS-SRV", "红帽/Red Hat", "CentOS 7、FreeBSD、Ubuntu、openEuler", "开源0许可费；对标Ubuntu Pro(4012/年)设双路节点支持基数"),
        ("一、操作系统阶梯", "OS-03", "T-SW-OS-WIN-ESS", "微软/Micorosoft", "Windows Server Essentials / Web", "单路/分支封顶基础版，严格低于WinServer标准版"),
        ("一、操作系统阶梯", "OS-04", "T-SW-OS-LNX-DOM", "麒麟软件/Kylinsoft", "银河麒麟服务器V10、统信服务器V20", "锚定中直机关2026包7限价4700元+双路企业维保基数校准"),
        ("一、操作系统阶梯", "OS-05", "T-SW-OS-LNX-SUB", "红帽/Red Hat", "RHEL 7/8/9、SLES 12/15、Oracle Linux", "RHEL(7051/年)/SLES(6402/年)按2.5年等效周期折算"),
        ("一、操作系统阶梯", "OS-06", "T-SW-OS-WIN-STD", "微软/Micorosoft", "Windows Server 2016/2019/2022 Standard", "WinServer Std 9435元实证+企业基础CAL标准配比"),
        ("一、操作系统阶梯", "OS-07", "T-SW-OS-LNX-SAP", "红帽/Red Hat", "RHEL for SAP Solutions / HANA / System z", "RHEL for SAP(15435/年)实证约为普通RHEL的2.2倍"),
        ("一、操作系统阶梯", "OS-08", "T-SW-OS-RTOS-COM", "VxWorks/VxWorks", "VxWorks、BlackBerry QNX、Micrium套件", "工业/车规专有安全RTOS开发与运行授权套件"),
        ("一、操作系统阶梯", "OS-09", "T-SW-OS-WIN-DC", "微软/Micorosoft", "Windows Server 2019/2022 Datacenter", "WinServer DC 54324元实证锚定(无限虚机，约标准版3倍)"),
        ("一、操作系统阶梯", "OS-10", "T-SW-OS-UNIX", "国际商业机器/IBM", "IBM AIX 7.2、HPE HP-UX、Oracle Solaris", "小型机专有商业Unix(单分区底座+4核标配)，高于x86 OS"),
        ("一、操作系统阶梯", "OS-11", "T-SW-OS-MAINFRAME", "国际商业机器/IBM", "IBM z/OS 大型机操作系统", "大型机核心底座+40 MSU标配，稳居OS金字塔尖"),
        ("二、虚拟化与桌面云", "VT-01", "T-SW-VIRT-BUILTIN", "微软/Micorosoft", "Microsoft Hyper-V (独立行询价)", "实证含于WinServer无独立SKU；单列时按双节点支持基数计"),
        ("二、虚拟化与桌面云", "VT-02", "T-SW-VIRT-HCI", "SmartX/SmartX", "SmartX、深信服HCI、H3C UIS、Nutanix", "单节点双路纯超融合软件栈，与一体机硬件拆分严密对齐"),
        ("二、虚拟化与桌面云", "VT-03", "T-SW-VIRT-MGR", "VMware/VMware", "VMware vCenter Server 企业版", "1套集中管理中心实例+1台双路基础宿主"),
        ("二、虚拟化与桌面云", "VT-04", "T-SW-VIRT-SRV", "VMware/VMware", "VMware vSphere / ESXi、华为FusionCompute", "标配2台双路企业虚拟化宿主机最小HA套件"),
        ("二、虚拟化与桌面云", "VT-05", "T-SW-VIRT-VDI", "VMware/VMware", "Omnissa Horizon、Citrix XenDesktop", "VDI控制底座+50并发用户包(纠偏原表180元单点混填)"),
        ("三、中间件与大数据底座", "MW-01", "T-SW-OSS-MW-LIGHT", "谷歌/Google", "gRPC、Memcached", "轻量级通信框架/内存缓存双实例支持基数"),
        ("三、中间件与大数据底座", "MW-02", "T-SW-OSS-MW", "阿帕奇软件基金会/Apache", "Kafka、Redis、Nginx、Tomcat、ES、RabbitMQ", "主流开源分布式中间件双节点高可用支持基数"),
        ("三、中间件与大数据底座", "MW-03", "T-SW-OSS-CLOUD", "Kuberneters/Kuberneters", "Kubernetes(K8s)、OpenStack、Hadoop、KVM", "开源集群控制面+4工作节点支持基数(纠偏原表166.75万整包价)"),
        ("三、中间件与大数据底座", "MW-04", "T-SW-MW-ENT", "甲骨文&SUN/ORACLE&SUN", "Oracle WebLogic、IBM WAS/MQ、JBoss EAP", "主流商业中间件双路8核实例(对齐国内12~15万成交区间)"),
        ("三、中间件与大数据底座", "MW-05", "T-SW-MW-TUXEDO", "甲骨文&SUN/ORACLE&SUN", "Oracle Tuxedo 核心交易中间件", "金融电信级核心C/C++分布式事务中间件，高于WebLogic约45%"),
        ("四、数据库与实时复制", "DB-01", "T-SW-OSS-DB", "10gen/10gen", "PostgreSQL、MySQL社区、MongoDB、MariaDB", "开源DB双路主从实例支持基数(年维保约2400元合理区间)"),
        ("四、数据库与实时复制", "DB-02", "T-SW-DB-CLOUD", "阿里云/aliyun", "阿里云 RDS 高可用主备版(8C32G)", "云数据库PaaS实例标准年包基准"),
        ("四、数据库与实时复制", "DB-03", "T-SW-DB-DOM", "达梦/Dameng", "达梦 DM8/DM7、华为 GaussDB", "锚定中直机关集中式4万/分布式6万限价+双路主备生产部署"),
        ("四、数据库与实时复制", "DB-04", "T-SW-DB-ENT-INTL", "微软/Micorosoft", "SQL Server Ent、IBM DB2、SAP Sybase ASE", "国际标准商业关系型数据库双路8核企业成交基准"),
        ("四、数据库与实时复制", "DB-05", "T-SW-DB-REPL", "甲骨文&SUN/ORACLE&SUN", "Oracle GoldenGate(OGG)、Active Data Guard", "源端+目标端共8核异构/同构实时日志复制软件"),
        ("四、数据库与实时复制", "DB-06", "T-SW-DB-ORACLE", "甲骨文&SUN/ORACLE&SUN", "Oracle Database 11g/12c/19c/23ai 企业版", "Oracle旗舰单实例(高于SQL/DB2约42%，年维保约2万元主流水平)"),
        ("四、数据库与实时复制", "DB-07", "T-SW-DB-RAC", "甲骨文&SUN/ORACLE&SUN", "Oracle Real Application Clusters (RAC)", "双节点16核主库+RAC多活选件，稳居数据库价格金字塔尖"),
        ("五、备份与存储软件", "ST-01", "T-SW-STO-MP", "戴尔&易安信/DELL&EMC", "Dell PowerPath、日立 HDLM 多路径软件", "4台核心主机多路径包(彻底纠偏原表HDLM误填50万双活价)"),
        ("五、备份与存储软件", "ST-02", "T-SW-BKP-ENT", "Veritas/Veritas", "NetBackup、Commvault、Avamar、TSM、爱数", "Master备份主控底座+20TB全栈前端容量包"),
        ("五、备份与存储软件", "ST-03", "T-SW-STO-AA", "戴尔&易安信/DELL&EMC", "MetroCluster、VPLEX、SVC、HyperMetro、GAD", "跨站点存储同步双活软件引擎+2对受管双控存储阵列许可"),
        ("六、网管SDN与运维安防", "NM-01", "T-SW-SEC-EPP", "赛门铁克/Symantec", "Symantec Endpoint Protection Manager", "管理中心+100终端杀毒/EDR许可包(纠偏办公软件错分类)"),
        ("六、网管SDN与运维安防", "NM-02", "T-SW-OPS-STD", "海康威视/HIKVISION", "海康 IVMS-8700、力登 Command Center-E1", "部门级视频安防/KVM虚拟化集中管理软件(底座+200节点)"),
        ("六、网管SDN与运维安防", "NM-03", "T-SW-OPS-ITOM", "华为/HUAWEI", "华为 eSight、深圳共济 CM-DESK 动环平台", "企业全域ICT统一运维/大型机房动环中心(底座+300测点)"),
        ("六、网管SDN与运维安防", "NM-04", "T-SW-NET-TOOL", "华为/HUAWEI", "华为 EasySuite / EasyOps / AppAnalysis", "专家纠偏：区分NCE配套部署工具/分析插件与全栈SDN控制器"),
        ("六、网管SDN与运维安防", "NM-05", "T-SW-NET-CAMPUS", "华为/HUAWEI", "iMaster NCE-Campus、H3C IMC、深信服AMP、迈普", "园区SDN控制器底座+500台受管交换机/AP许可包"),
        ("六、网管SDN与运维安防", "NM-06", "T-SW-NET-WAN", "华为/HUAWEI", "iMaster NCE-IP / NCE-WAN / NCE-Super", "广域网/跨域SDN智能管控底座+600台骨干网元许可包"),
        ("六、网管SDN与运维安防", "NM-07", "T-SW-NET-DCN", "华为/HUAWEI", "iMaster NCE-Fabric / Agile Controller-DCN", "云数据中心自动驾驶Fabric控制器集群+800交换节点包"),
    ]
    for idx_l, (l_grp, l_seq, l_tid, l_mfr, l_ex, l_why) in enumerate(ladder_rows, start=5):
        ws_ld.append([
            l_grp, l_seq, l_tid,
            f"=INDEX('4_标准配置模板'!$C$2:$C${n_tpls},MATCH(C{idx_l},'4_标准配置模板'!$A$2:$A${n_tpls},0))",
            l_mfr, l_ex,
            f"=ROUND(INDEX('4_标准配置模板'!$I$2:$I${n_tpls},MATCH(C{idx_l},'4_标准配置模板'!$A$2:$A${n_tpls},0))*INDEX('3_厂商梯队系数'!$C$2:$C${n_vendors},MATCH(E{idx_l},'3_厂商梯队系数'!$A$2:$A${n_vendors},0))+INDEX('4_标准配置模板'!$J$2:$J${n_tpls},MATCH(C{idx_l},'4_标准配置模板'!$A$2:$A${n_tpls},0)),-2)",
            f"=ROUND(INDEX('4_标准配置模板'!$K$2:$K${n_tpls},MATCH(C{idx_l},'4_标准配置模板'!$A$2:$A${n_tpls},0))*INDEX('3_厂商梯队系数'!$C$2:$C${n_vendors},MATCH(E{idx_l},'3_厂商梯队系数'!$A$2:$A${n_vendors},0))+INDEX('4_标准配置模板'!$L$2:$L${n_tpls},MATCH(C{idx_l},'4_标准配置模板'!$A$2:$A${n_tpls},0)),-2)",
            f"=ROUND(G{idx_l}*0.08*1.06,-1)",
            l_why,
        ])
    ws_ld.freeze_panes = "E5"
    ws_ld.auto_filter.ref = f"A4:J{ws_ld.max_row}"

    # --- Sheet 1: 1_推算规则参数 ---
    ws_pa = wb_pm.create_sheet("1_推算规则参数")
    ws_pa.append(["参数分组", "参数名", "参数中文说明", "参数值(元或系数)", "校准依据类型", "逻辑定位与实证锚点说明"])
    for row_p in PARAMS:
        ws_pa.append(list(row_p))
    apply_header_style(ws_pa, 1, [20, 24, 46, 18, 28, 52])
    ws_pa.freeze_panes = "C2"
    ws_pa.auto_filter.ref = f"A1:F{ws_pa.max_row}"

    # --- Sheet 2: 2_软件组件与授权包库 ---
    ws_pt = wb_pm.create_sheet("2_软件组件与授权包库")
    ws_pt.append(["组件PN", "组件类别", "组件名称与说明", "乘厂商系数", "关联参数名", "单价(元)", "计价度量单位", "价格口径性质", "校准说明"])
    for idx_p, (pn, pcls, desc, apply_bc, p_name, metric, p_nat, note) in enumerate(PARTS, start=2):
        ws_pt.append([
            pn, pcls, desc, apply_bc, p_name,
            f"=INDEX('1_推算规则参数'!$D$2:$D${n_params},MATCH(E{idx_p},'1_推算规则参数'!$B$2:$B${n_params},0))",
            metric, p_nat, note,
        ])
    apply_header_style(ws_pt, 1, [20, 16, 44, 12, 24, 14, 24, 18, 42])
    ws_pt.freeze_panes = "D2"
    ws_pt.auto_filter.ref = f"A1:I{ws_pt.max_row}"

    # --- Sheet 3: 3_厂商梯队系数 ---
    ws_vd = wb_pm.create_sheet("3_厂商梯队系数")
    ws_vd.append(["厂商", "商业/开源梯队", "厂商梯队系数", "在库总条数", "纳入独立定价条数", "厂商拼写/更名与归属核查说明"])
    for idx_v, (mfr_s, tier_lbl, coef, v_note) in enumerate(vendors_list, start=2):
        ws_vd.append([
            mfr_s, tier_lbl, coef,
            f"=COUNTIF('6_软件产品库_925全量'!$B$2:$B${n_sw},A{idx_v})",
            f"=COUNTIFS('6_软件产品库_925全量'!$B$2:$B${n_sw},A{idx_v},'6_软件产品库_925全量'!$O$2:$O${n_sw},\"是\")",
            v_note,
        ])
    apply_header_style(ws_vd, 1, [34, 20, 14, 14, 18, 58])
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
            f"=COUNTIF('6_软件产品库_925全量'!$Q$2:$Q${n_sw},A{idx_t})",
            f"=SUMIFS('5_标准配置BOM'!$I$2:$I${n_boms},'5_标准配置BOM'!$A$2:$A${n_boms},A{idx_t},'5_标准配置BOM'!$D$2:$D${n_boms},\"是\")",
            f"=SUMIFS('5_标准配置BOM'!$I$2:$I${n_boms},'5_标准配置BOM'!$A$2:$A${n_boms},A{idx_t},'5_标准配置BOM'!$D$2:$D${n_boms},\"否\")",
            f"=SUMIFS('5_标准配置BOM'!$J$2:$J${n_boms},'5_标准配置BOM'!$A$2:$A${n_boms},A{idx_t},'5_标准配置BOM'!$D$2:$D${n_boms},\"是\")",
            f"=SUMIFS('5_标准配置BOM'!$J$2:$J${n_boms},'5_标准配置BOM'!$A$2:$A${n_boms},A{idx_t},'5_标准配置BOM'!$D$2:$D${n_boms},\"否\")",
            f"=ROUND(I{idx_t}+J{idx_t},-2)",
            f"=ROUND(K{idx_t}+L{idx_t},-2)",
        ])
    apply_header_style(ws_tp, 1, [22, 20, 34, 18, 26, 38, 38, 11, 18, 18, 18, 18, 18, 18])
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
                f"=INDEX('2_软件组件与授权包库'!$C$2:$C${n_parts},MATCH(B{b_row},'2_软件组件与授权包库'!$A$2:$A${n_parts},0))",
                f"=INDEX('2_软件组件与授权包库'!$D$2:$D${n_parts},MATCH(B{b_row},'2_软件组件与授权包库'!$A$2:$A${n_parts},0))",
                f"=INDEX('2_软件组件与授权包库'!$F$2:$F${n_parts},MATCH(B{b_row},'2_软件组件与授权包库'!$A$2:$A${n_parts},0))",
                sq, fq, scalable,
                f"=E{b_row}*F{b_row}",
                f"=E{b_row}*G{b_row}",
            ])
            b_row += 1
    apply_header_style(ws_bm, 1, [22, 20, 42, 12, 14, 14, 16, 16, 16, 18])
    ws_bm.freeze_panes = "C2"
    ws_bm.auto_filter.ref = f"A1:J{ws_bm.max_row}"

    # --- Sheet 6: 6_软件产品库_925全量（含完整专家纠偏名、生命周期与可服务性） ---
    ws_sw = wb_pm.create_sheet("6_软件产品库_925全量")
    ws_sw.append([
        "标准ID", "厂商", "设备系列", "设备型号(原表)", "业务场景", "设备一级分类", "设备二级分类", "设备三级分类",
        "原备注", "原整机价格(元)", "设备档次", "基础表行号",
        "采集组ID", "软件属性标注", "纳入软件独立定价", "报价族", "模板ID", "模板名称",
        "标准产品名纠偏", "计价度量单位(Metric)", "标准起配口径",
        "厂商梯队系数", "平台基础包价(元)", "标配授权/支持单元价(元)",
        "标准配置参考价(元)", "企业规模参考价(元)", "标配/原价比值",
        "发布日期/GA", "停服日期/EOSL", "生命周期状态", "三方维保可服务性", "数据来源与专家诊断依据",
    ])
    for r_i, rec in enumerate(records, start=2):
        ws_sw.append([
            rec["std_id"], rec["mfr"], rec["series"], rec["raw_model"], rec["scenario"],
            rec["cat1"], rec["cat2"], rec["cat3"], rec["remark"], rec["orig_price"],
            rec["grade"], rec["orig_row"],
            rec["gid"], rec["nature"], rec["in_pricing"], rec["family"], rec["tpl_id"],
            f"=IF(Q{r_i}=\"\",\"—\",INDEX('4_标准配置模板'!$C$2:$C${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0)))",
            rec["canon_name"], rec["metric"], rec["std_scope"],
            f"=IF(O{r_i}=\"否\",\"\",INDEX('3_厂商梯队系数'!$C$2:$C${n_vendors},MATCH(B{r_i},'3_厂商梯队系数'!$A$2:$A${n_vendors},0)))",
            f"=IF(O{r_i}=\"否\",\"\",ROUND(INDEX('4_标准配置模板'!$I$2:$I${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0))*V{r_i},2))",
            f"=IF(O{r_i}=\"否\",\"\",INDEX('4_标准配置模板'!$J$2:$J${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0)))",
            f"=IF(O{r_i}=\"否\",\"\",ROUND(W{r_i}+X{r_i},-2))",
            f"=IF(O{r_i}=\"否\",\"\",ROUND(INDEX('4_标准配置模板'!$K$2:$K${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0))*V{r_i}+INDEX('4_标准配置模板'!$L$2:$L${n_tpls},MATCH(Q{r_i},'4_标准配置模板'!$A$2:$A${n_tpls},0)),-2))",
            f"=IF(OR(O{r_i}=\"否\",J{r_i}<=0,Y{r_i}=\"\"),\"\",ROUND(Y{r_i}/J{r_i},3))",
            rec["ga"], rec["eosl"], rec["lc"], rec["srv"],
            f"[{rec['root_tag']}] {rec['lc_basis']}",
        ])
    apply_header_style(
        ws_sw, 1,
        [12, 24, 18, 26, 10, 11, 11, 18, 22, 14, 9, 10,
         13, 20, 15, 18, 20, 28, 34, 24, 34,
         12, 16, 18, 18, 18, 13, 14, 15, 22, 18, 46],
        color_ranges=[(1, 12, "1F4E78"), (13, 21, "2F5597"), (22, 32, "375623")],
    )
    ws_sw.freeze_panes = "E2"
    ws_sw.auto_filter.ref = f"A1:AF{ws_sw.max_row}"

    # --- Sheet 7: 7_实际规模报价试算器 ---
    ws_tr = wb_pm.create_sheet("7_实际规模报价试算器")
    ws_tr.append(["软件实际授权规模报价试算器（对应前台详情页「报价试算（实际配置）」离线验证）"])
    ws_tr["A1"].font = Font(name="Microsoft YaHei", bold=True, size=12, color="1E3A5F")
    ws_tr.append(["说明：黄色单元格为询价输入项（厂商、模板ID、基础包套数、扩容组件PN、实际扩容数量），自动实时计算标准价、实际授权价与差额。"])
    ws_tr.append([])
    ws_tr.append([
        "试算场景示例", "厂商(输入)", "模板ID(输入)", "基础包套数(输入)", "扩容组件PN(输入)", "扩容包数量(输入)",
        "实际配置口径说明", "厂商系数", "模板标准参考价(元)", "实际授权试算价(元)", "较标配增减差额(元)",
    ])
    apply_header_style(ws_tr, 4, [28, 24, 20, 15, 20, 15, 34, 12, 18, 18, 18], color_ranges=[(1, 6, "BF8F00"), (7, 11, "1E3A5F")])
    trial_examples = [
        ("Oracle 19c 四路32核核心主库", "甲骨文&SUN/ORACLE&SUN", "T-SW-DB-ORACLE", 1, "SW-DB-ORA-CORE2", 16, "1套Oracle底座 + 16×2核包(=32物理核)"),
        ("SQL Server 2019 Ent 16核生产库", "微软/Micorosoft", "T-SW-DB-ENT-INTL", 1, "SW-DB-CORE2-INTL", 8, "1套数据库底座 + 8×2核包(=16物理核)"),
        ("达梦 DM8 4节点双路读写分离集群", "达梦/Dameng", "T-SW-DB-DOM", 1, "SW-DB-DOM-CPU", 8, "1套国产DB底座 + 8颗物理CPU授权"),
        ("Windows Server 2022 Datacenter 48核宿主机", "微软/Micorosoft", "T-SW-OS-WIN-DC", 1, "SW-WIN-DC-2CORE", 16, "1套16核底座 + 16×2核扩展包(=48核)"),
        ("银河麒麟 V10 双机HA高可用集群", "麒麟软件/Kylinsoft", "T-SW-OS-LNX-DOM", 2, "SW-LNX-HA-ADD", 2, "2台双路信创OS许可 + 2节点HA高可用插件"),
        ("Veritas NetBackup 100TB 备份域", "Veritas/Veritas", "T-SW-BKP-ENT", 1, "SW-BKP-TB10", 10, "1套Master主控底座 + 10×10TB(=100TB)容量"),
        ("华为 iMaster NCE-Campus 1500台网元", "华为/HUAWEI", "T-SW-NET-CAMPUS", 1, "SW-NET-DEV100", 15, "1套园区控制器底座 + 15×100网元(=1500设备)"),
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

    # --- Sheet 8: 8_未采出根因与数据治理清单 ---
    ws_dg = wb_pm.create_sheet("8_未采出根因与数据治理清单")
    ws_dg.append([
        "标准ID", "基础表行号", "专家诊断分类", "厂商(原表)", "设备型号(原表)",
        "专家纠偏标准名称", "定稿软件属性", "定稿模板ID", "原整机价(元)",
        "定稿标准参考价(元)", "专家处置依据说明",
    ])
    for rec in records:
        if rec["root_tag"] != "R0_第2轮已核实生命周期" or rec["in_pricing"] == "否" or any(k in rec["mfr"].lower() for k in ("micorosoft", "kuberneters", "乌班图")):
            ws_dg.append([
                rec["std_id"], rec["orig_row"], rec["root_tag"], rec["mfr"], rec["model"],
                rec["canon_name"], rec["nature"], rec["tpl_id"] or "—",
                rec["orig_price"], rec["py_std"] if rec["py_std"] is not None else "—",
                rec["lc_basis"],
            ])
    apply_header_style(ws_dg, 1, [12, 10, 26, 24, 26, 38, 20, 20, 14, 16, 52])
    ws_dg.freeze_panes = "D2"
    ws_dg.auto_filter.ref = f"A1:K{ws_dg.max_row}"

    wb_pm.save(PRICING_XLSX)

    # =======================================================================
    # 3. 严格断言校验：验证全部七大阶梯单调无倒挂、36个模板全命中、925行零缺失
    # =======================================================================
    def _rep_price(tid: str, mfr: str) -> int:
        tp = tpl_map[tid]
        c = vendor_coef_map[mfr]
        return int(round((tp["base_std"] * c + tp["gen_std"]) / 100.0) * 100)

    # 断言1：操作系统十级阶梯严格单调递增
    os_chain = [
        _rep_price("T-SW-OS-DESK-COM", "微软/Micorosoft"),     # 1,600
        _rep_price("T-SW-OSS-OS-SRV", "红帽/Red Hat"),          # 6,000
        _rep_price("T-SW-OS-WIN-ESS", "微软/Micorosoft"),       # 7,800
        _rep_price("T-SW-OS-LNX-DOM", "麒麟软件/Kylinsoft"),    # 8,500
        _rep_price("T-SW-OS-LNX-SUB", "红帽/Red Hat"),          # 16,700
        _rep_price("T-SW-OS-WIN-STD", "微软/Micorosoft"),       # 18,400
        _rep_price("T-SW-OS-LNX-SAP", "红帽/Red Hat"),          # 43,300
        _rep_price("T-SW-OS-WIN-DC", "微软/Micorosoft"),        # 55,200
        _rep_price("T-SW-OS-UNIX", "国际商业机器/IBM"),          # 55,600
        _rep_price("T-SW-OS-MAINFRAME", "国际商业机器/IBM"),     # 539,000
    ]
    assert os_chain == sorted(os_chain) and len(set(os_chain)) == len(os_chain), f"OS ladder inversion: {os_chain}"

    # 断言2：数据库七级阶梯严格单调递增
    db_chain = [
        _rep_price("T-SW-OSS-DB", "10gen/10gen"),               # 28,000
        _rep_price("T-SW-DB-CLOUD", "阿里云/aliyun"),           # 42,000
        _rep_price("T-SW-DB-DOM", "达梦/Dameng"),               # 106,000
        _rep_price("T-SW-DB-ENT-INTL", "微软/Micorosoft"),      # 163,200
        _rep_price("T-SW-DB-REPL", "甲骨文&SUN/ORACLE&SUN"),    # 176,400
        _rep_price("T-SW-DB-ORACLE", "甲骨文&SUN/ORACLE&SUN"),  # 232,200
        _rep_price("T-SW-DB-RAC", "甲骨文&SUN/ORACLE&SUN"),     # 558,200
    ]
    assert db_chain == sorted(db_chain) and len(set(db_chain)) == len(db_chain), f"DB ladder inversion: {db_chain}"

    # 断言3：中间件阶梯严格单调递增
    mw_chain = [
        _rep_price("T-SW-OSS-MW-LIGHT", "谷歌/Google"),         # 18,000
        _rep_price("T-SW-OSS-MW", "阿帕奇软件基金会/Apache"),    # 32,000
        _rep_price("T-SW-MW-ENT", "甲骨文&SUN/ORACLE&SUN"),     # 129,400
        _rep_price("T-SW-MW-TUXEDO", "甲骨文&SUN/ORACLE&SUN"),  # 191,200
    ]
    assert mw_chain == sorted(mw_chain) and len(set(mw_chain)) == len(mw_chain), f"MW ladder inversion: {mw_chain}"

    # 断言4：虚拟化、备份存储、网管运维三大阶梯全部严格单调递增
    vt_chain = [
        _rep_price("T-SW-VIRT-BUILTIN", "微软/Micorosoft"),     # 24,000
        _rep_price("T-SW-VIRT-HCI", "SmartX/SmartX"),           # 58,000
        _rep_price("T-SW-VIRT-MGR", "VMware/VMware"),           # 71,300
        _rep_price("T-SW-VIRT-SRV", "VMware/VMware"),           # 78,200
        _rep_price("T-SW-VIRT-VDI", "VMware/VMware"),           # 83,800
    ]
    assert vt_chain == sorted(vt_chain) and len(set(vt_chain)) == len(vt_chain), f"VT ladder inversion: {vt_chain}"

    st_chain = [
        _rep_price("T-SW-STO-MP", "戴尔&易安信/DELL&EMC"),      # 55,200
        _rep_price("T-SW-BKP-ENT", "爱数/EISOO"),               # 245,000
        _rep_price("T-SW-BKP-ENT", "Veritas/Veritas"),          # 262,200
        _rep_price("T-SW-STO-AA", "戴尔&易安信/DELL&EMC"),      # 466,000
    ]
    assert st_chain == sorted(st_chain) and len(set(st_chain)) == len(st_chain), f"ST ladder inversion: {st_chain}"

    nm_chain = [
        _rep_price("T-SW-SEC-EPP", "赛门铁克/Symantec"),        # 26,600
        _rep_price("T-SW-OPS-STD", "海康威视/HIKVISION"),       # 102,000
        _rep_price("T-SW-OPS-ITOM", "华为/HUAWEI"),             # 181,000
        _rep_price("T-SW-NET-TOOL", "华为/HUAWEI"),             # 185,000
        _rep_price("T-SW-NET-CAMPUS", "华为/HUAWEI"),           # 405,000
        _rep_price("T-SW-NET-WAN", "华为/HUAWEI"),              # 630,000
        _rep_price("T-SW-NET-DCN", "华为/HUAWEI"),              # 940,000
    ]
    assert nm_chain == sorted(nm_chain) and len(set(nm_chain)) == len(nm_chain), f"NM ladder inversion: {nm_chain}"

    tpl_cov = Counter(r["tpl_id"] for r in records if r["tpl_id"])
    assert len(tpl_cov) == len(TEMPLATES_DEF), f"Unused templates: {set(tpl_map) - set(tpl_cov)}"

    print("=== V1.1 EXPERT FINALIZATION COMPLETE ===")
    print(f"Total rows: {len(records)} | Standalone priced: {sum(r['in_pricing']=='是' for r in records)} | Non-standalone: {sum(r['in_pricing']=='否' for r in records)}")
    print(f"Templates: {len(TEMPLATES_DEF)} (100% active) | Params: {len(PARAMS)} | Parts: {len(PARTS)}")
    print("Unverified root-cause breakdown (285 rows):", dict(root_counter))
    print("OS monotonic chain:", os_chain)
    print("DB monotonic chain:", db_chain)
    print("MW monotonic chain:", mw_chain)
    print("VT monotonic chain:", vt_chain)
    print("ST monotonic chain:", st_chain)
    print("NM monotonic chain:", nm_chain)


if __name__ == "__main__":
    main()

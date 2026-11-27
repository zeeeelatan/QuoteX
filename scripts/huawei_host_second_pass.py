#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""华为主机「无官方规格页」二次补录：官网 / 厂商归档 PDF / 可靠三方 → device_spec。

用法:
  python scripts/huawei_host_second_pass.py          # dry-run
  python scripts/huawei_host_second_pass.py --apply
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import text  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField  # noqa: E402

TODAY = date.today().isoformat()
SECTION = "技术规格"


def F(name: str, value: str) -> dict:
    return {"section": SECTION, "field_name": name, "field_value": value}


# model → payload
# result: 已提取 | 已提取-厂商归档 | 已提取-经销商
CURATED: dict[str, dict] = {}

# ── 超聚变官网现货页 ──────────────────────────────────────────────
CURATED["2488H V6"] = {
    "result": "已提取",
    "site": "超聚变中国区官网",
    "page_url": "https://www.xfusion.com/cn/product/rack-server/fusionserver-2488h-v6",
    "channel_type": "官网",
    "channel_note": "二次补录·超聚变产品页技术规格",
    "fields": [
        F("型号", "FusionServer 2488H V6"),
        F("形态", "2U 机架服务器"),
        F("处理器", "2/4个第三代英特尔®至强®可扩展处理器5300/6300/8300系列，最高250W"),
        F("内存", "48个DDR4内存插槽，最高3200MT/s；最多24个英特尔®傲腾™持久内存200系列，最高2666MT/s"),
        F(
            "本地存储",
            "支持多种不同的硬盘配置，硬盘支持热插拔：• 可配置8个前置的2.5英寸SAS/SATA/NVME硬盘；"
            "• 可配置24个前置的2.5英寸SAS/SATA硬盘；• 可配置25个前置的2.5英寸SAS/SATA硬盘；"
            "• 可配置4个前置的2.5英寸SAS/SATA硬盘和8个NVMe SSD硬盘；"
            "• 可配置4个前置的2.5英寸SAS/SATA硬盘和16个NVMe SSD硬盘；支持Flash存储：双M.2 SSD",
        ),
        F(
            "RAID支持",
            "可选配支持RAID0、1、10、5、50、6、60等，支持Cache超级电容保护，"
            "提供RAID级别迁移、磁盘漫游、自诊断、Web远程设置等功能",
        ),
        F("PCIe扩展", "最多11个PCIe3.0扩展槽位，包括一个OCP3.0标准网卡"),
        F("GPU加速卡", "支持2个双槽位的全高全长或4个单槽位半高半长的GPU异构加速卡"),
        F("风扇", "6个热拔插对旋风扇，支持N+1冗余"),
        F(
            "电源",
            "可配置2个冗余热插拔电源，支持1+1冗余，可选规格如下："
            "• 3000W AC钛金电源 2500W（输入：200V AC～220V AC）2900W（输入：220V AC～230V AC）"
            "3000W（输入：230V AC～240V AC）；"
            "• 2000W AC白金电源 1800W（输入：200V AC～220V AC或192V DC～200V DC）"
            "2000W（输入：220V AC～240V AC或200V DC～288V DC）；"
            "• 900W AC白金/钛金电源（输入：100V AC～240V AC或192V DC～288V DC）；"
            "• 1500W 380V高压直流电源（输入：260V DC～400V DC）；"
            "• 1200W DC电源（输入：-38.4V DC～-72V DC）",
        ),
        F(
            "管理",
            "• BMC芯片集成1个专用管理GE网口，提供全面的故障诊断、自动化运维、硬件安全加固等管理特性；"
            "• BMC支持Redfish、SNMP、IPMI2.0等标准接口；提供基于HTML5/VNC KVM的远程管理界面；"
            "支持免CD部署和Agentless特性简化管理复杂度；"
            "• 可选配FusionDirector管理软件，提供无状态计算、OS批量部署、固件自动升级等高级管理特性",
        ),
        F(
            "操作系统",
            "支持Microsoft Windows Server、Red Hat Enterprise Linux、SUSE Linux Enterprise Server、"
            "CentOS、Citrix XenServer、VMware ESXi等",
        ),
        F("安全特性", "支持加电密码、管理员密码、TCM/TPM 2.0、安全面板、开箱检测等安全特性"),
        F("工作温度", "5°C～45°C（41°F～113°F），符合ASHRAE Class A1/A2/A3/A4"),
        F("产品认证", "CE、NRTL、FCC、CCC、RoHS等"),
        F("安装套件", "支持可伸缩滑道、抱轨及理线架"),
        F("尺寸（高x宽x深）", "86.1mm×447mm×790mm"),
    ],
}

# ── 华为 V5 机架 Data Sheet（厂商归档 PDF，vector.net 合集）────────
CURATED["2488 V5"] = {
    "result": "已提取-厂商归档",
    "site": "华为FusionServer V5 Data Sheet合集",
    "page_url": "https://katalog.vector.net/wp-content/uploads/import/HUAWEI%C2%A0FusionServer%205288%20V5%20Data%20Sheet.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·华为官方Data Sheet合集2488/2488H V5表",
    "fields": [
        F("Form factor", "2U rack server"),
        F("Processors", "2 or 4 Intel® Xeon® Scalable Processors of up to 205 W"),
        F("Chipset platform", "Intel C622"),
        F("Memory", "32 DDR4 DIMM slots, up to 2,666 MT/s"),
        F("Internal storage", "Up to 25 2.5-inch local hard drives (configurable with 8 NVMe SSDs)"),
        F("RAID support", "RAID 0, 1, 10, 5, 50, 6, or 60; supercapacitor for cache power-off protection"),
        F("Network ports", "LOM: 2 x 10GE + 2 x GE ports"),
        F("PCIe expansion", "Up to 9 PCIe expansion slots"),
        F("Operating temperature", "See Huawei FusionServer 2488/2488H V5 Data Sheet"),
    ],
}
CURATED["2488H V5"] = {
    "result": "已提取-厂商归档",
    "site": "华为FusionServer 2488H V5技术白皮书",
    "page_url": "http://prob4be7269.pic9.ysjianzhan.cn/upload/FUSIONSERVER2488HV5.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·华为2488H V5技术白皮书表5-1",
    "fields": [
        F("形态", "2U机架服务器"),
        F(
            "处理器",
            "最多可支持4个英特尔®至强®可扩展处理器Platinum 8100系列、Gold 6100系列或Gold 5100系列处理器；"
            "服务器支持配置4个或2个CPU，当配置2个CPU时，需要安装在CPU1/2槽位",
        ),
        F("芯片组", "Intel C622"),
        F(
            "内存",
            "最多48个DDR4内存插槽（每个处理器12个），支持RDIMM、LRDIMM；内存速度最大可达2666 MT/s；"
            "RDIMM最大1.5TB；LRDIMM最大3TB/6TB（128GB条）",
        ),
        F(
            "存储",
            "8/24/25×2.5英寸SAS/SATA；24×NVMe；16×SAS/SATA+8×NVMe等配置；硬盘支持热插拔；"
            "支持RAID0/1/10/1E/5/50/6/60，支持Cache掉电保护",
        ),
        F("RAID支持", "SP450C-M / SP150-M / Broadcom 9361-8i等标准PCIe RAID卡"),
        F("PCIe扩展插槽", "最多支持11个PCIe3.0扩展槽位"),
        F("风扇", "4个8038+热插拔的风扇，支持单风扇失效"),
        F(
            "电源",
            "1500W交流 / 900W交流 / 1200W直流电源模块；注意低压输入时冗余限制",
        ),
        F("尺寸（高×宽×深）", "2.5英寸硬盘机箱：86.1 mm（2U）×447 mm×748 mm"),
        F("工作温度", "5°C~45°C（41°F~113°F）（符合ASHRAE CLASS A2~A4标准）"),
    ],
}
CURATED["8100 V5"] = {
    "result": "已提取-经销商",
    "site": "ICT数通中心·华为FusionServer 8100 V5规格页",
    "page_url": "http://www.ict18.com/8100-v5.html",
    "channel_type": "经销商",
    "channel_note": "二次补录·8100 V5技术规格表（渠道转载华为规格）",
    "fields": [
        F("形态", "8U 机架服务器"),
        F("处理器", "4/8个英特尔®至强®可扩展处理器Platinum 8100系列，最高支持205W"),
        F(
            "内存",
            "96个DDR4 DIMM插槽，最高2666MT/s，RDIMM最大支持3TB，LRDIMM最大支持12TB"
            "（备注：LRDIMM当时公开最大多为6TB）",
        ),
        F(
            "本地存储",
            "采用全模块化设计，支持48*2.5”SAS/SATA或40*2.5”NVMe SSD本地硬盘配置",
        ),
        F(
            "RAID支持",
            "支持RAID0/1/5/6/10/50/60，支持2GB或者4GB Cache，支持超级电容保护",
        ),
        F("板载网络", "2个10GE SFP+接口与2个GE RJ45网口"),
        F("PCIe扩展", "最多支持18个PCIe3.0扩展槽位"),
        F("风扇", "8个免开箱热插拔的对旋风扇，支持N+1冗余"),
        F("电源", "可配置4个热插拔电源，支持N+N冗余：2000W AC钛金 / 2500W DC白金 / 3000W AC白金"),
        F("工作温度", "5°C ～ 40°C（41°F ～ 104°F）（符合ASHRAE CLASS A3）"),
    ],
}
CURATED["G5500"] = {
    "result": "已提取-厂商归档",
    "site": "超聚变 FusionServer G5500 V5 技术白皮书",
    "page_url": "https://www.xfusion.com/backapi/rest/v1/materialCenter/downloadMaterialCenter?lan=ru&url=fusionserver-g5500-v5-technical-white-paper",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·G5500机箱规格（白皮书表6-1）",
    "fields": [
        F("Form factor", "4U modular server"),
        F("Compute node", "Supports one full-width node or two half-width nodes"),
        F(
            "PCIe module",
            "Provides two I/O modules (four PCIe x16 slots); PCIe smart card module (four PCIe x16 slots)",
        ),
        F(
            "Chassis management module",
            "Provides a 1000BASE-T management port and two 10GE LOM ports for compute nodes through MM1",
        ),
        F("PSU", "Four PSUs in N+N redundancy; 2000 W or 2200 W; same model only"),
        F("Fan module", "Six fans in N+1 redundancy"),
        F("Dimensions (W x D x H)", "447 mm x 790 mm x 175 mm"),
        F("Weight", "Net 20 kg; Fully-configured 70 kg"),
    ],
}
CURATED["G560 V5"] = {
    "result": "已提取-厂商归档",
    "site": "超聚变 FusionServer G5500 V5 技术白皮书",
    "page_url": "https://www.xfusion.com/backapi/rest/v1/materialCenter/downloadMaterialCenter?lan=ru&url=fusionserver-g5500-v5-technical-white-paper",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·G560 V5节点规格（G5500白皮书节点表）",
    "fields": [
        F("节点类型", "Full-width / Half-width configuration node for G5500"),
        F("型号", "G560 V5"),
        F("处理器", "Two Intel® Xeon® Scalable CPUs"),
        F("内存", "A maximum of 24 DDR4 DIMMs"),
        F("本地存储", "6 x 2.5\" SAS/SATA/NVMe + 2 x 2.5\" SAS/SATA（节点配置依白皮书）"),
        F("GPU", "A maximum of eight full-height dual-slot GPU cards（依节点配置）"),
    ],
}
CURATED["G530 V5"] = {
    "result": "已提取-厂商归档",
    "site": "超聚变 FusionServer G5500 V5 技术白皮书",
    "page_url": "https://www.xfusion.com/backapi/rest/v1/materialCenter/downloadMaterialCenter?lan=ru&url=fusionserver-g5500-v5-technical-white-paper",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·G530 V5节点规格（G5500白皮书节点表）",
    "fields": [
        F("节点类型", "G5500 compute node"),
        F("型号", "G530 V5"),
        F("处理器", "Two Intel® Xeon® Scalable processors"),
        F("内存", "A maximum of 24 DDR4 DIMMs"),
        F("本地存储", "Two 2.5-inch SAS/SATA hard disks or NVMe SSDs"),
        F("GPU/加速", "Four FHFL dual-slot GPUs / Eight FHHL single-slot GPUs（依配置）"),
    ],
}
CURATED["5288 V5"] = {
    "result": "已提取-厂商归档",
    "site": "华为FusionServer V5 Data Sheet合集",
    "page_url": "https://katalog.vector.net/wp-content/uploads/import/HUAWEI%C2%A0FusionServer%205288%20V5%20Data%20Sheet.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·华为官方Data Sheet 5288 V5",
    "fields": [
        F("Form Factor", "4U rack server"),
        F("Processors", "1 or 2 Intel® Xeon® Scalable processors of up to 205 W"),
        F("Chipset", "Intel C622"),
        F("Memory", "24 DDR4 DIMM slots, up to 2666 MT/s memory speeds"),
        F(
            "Internal Storage",
            "Front: 24 x 3.5-inch SAS/SATA; Embedded: 4 x 3.5-inch SAS/SATA; "
            "Rear: 16 x 3.5-inch SAS/SATA (+ optional 4 x 2.5-inch SAS/SATA/NVMe); Flash: Two M.2 SSDs",
        ),
        F(
            "RAID",
            "RAID 0, 1, 5, 50, 6, or 60; optional supercapacitor; RAID level migration, drive roaming, "
            "self diagnosis, and web-based remote configuration",
        ),
        F("Network Ports", "LOM: 2 x 10GE + 2 x GE ports; Flexible NIC: 2/4 x GE, 2 x 10GE, or 1/2 x 56G FDR IB"),
        F("PCIe Expansion", "Up to 10 PCIe 3.0 slots, including 1 for RAID controller and 1 for flexible NIC"),
        F("Fan Modules", "4 hot-swappable counter-rotating fan modules with optional N+1 redundancy"),
        F(
            "Power Supply",
            "2 hot-swappable PSUs with optional 1+1 redundancy: 900 W AC Platinum/Titanium; 1500 W AC Platinum",
        ),
        F("Operating Temperature", "5°C to 40°C (41°F to 104°F) (ASHRAE Class A3 compliant)"),
        F("Certification", "CE, UL, FCC, CCC, and RoHS"),
        F("Dimensions (H x W x D)", "175 mm x 447 mm x 748 mm"),
    ],
}
CURATED["5288H V5"] = {
    **{k: v for k, v in CURATED["5288 V5"].items() if k != "fields"},
    "channel_note": "二次补录·5288H V5按华为5288 V5官方Data Sheet（同代存储型机架）",
    "fields": list(CURATED["5288 V5"]["fields"])
    + [F("Product", "FusionServer 5288H V5 / 5288 V5 Data Sheet")],
}

CURATED["2298 V5"] = {
    "result": "已提取-厂商归档",
    "site": "华为FusionServer Pro 2298 V5彩页",
    "page_url": "http://t.senlan.net/huawei/FusionServer_2298_v5.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·华为2298 V5规格彩页",
    "fields": [
        F("形态", "2U机架服务器"),
        F(
            "处理器",
            "1/2个第一代英特尔®至强®可扩展处理器3100/4100/5100/6100/8100系列，最高205W；"
            "或1/2个第二代英特尔®至强®可扩展处理器3200/4200/5200/6200/8200系列，最高205W",
        ),
        F("芯片组", "Intel C622"),
        F("内存", "12个DDR4内存插槽，最高2933MT/s"),
        F(
            "本地存储",
            "可配置24个3.5英寸SAS/SATA硬盘；可配置4个NVMe SSD盘；支持Flash存储：双M.2 SSDs",
        ),
        F("RAID支持", "可选配支持RAID0、1，支持Cache超级电容保护，提供RAID级别迁移、磁盘漫游、自诊断、Web远程设置等功能"),
        F("网络", "板载网卡：2个10GE（光口）+2*GE接口；灵活插卡：2*25GE OCP 2.0网卡"),
        F("PCIe扩展", "最多支持4个PCIe 3.0扩展槽位"),
        F("风扇", "5个热拔插对旋风扇，支持N+1冗余"),
        F(
            "电源",
            "可配置2个冗余热插拔电源，支持1+1冗余：900W AC白金/钛金；1500W AC白金；"
            "1500W 380V高压直流；1200W -48V~-60V直流",
        ),
        F("工作温度", "5ºC - 35ºC（41ºF-113ºF）（符合ASHRAE A3和A4标准）"),
        F("产品认证", "CE、UL、FCC、CCC、RoHS等"),
        F("尺寸(高x宽x深)", "86.1mm×447mm×890mm"),
    ],
}

# ── RH5885 / RH8100 V3 厂商白皮书 ────────────────────────────────
CURATED["RH5885 V3"] = {
    "result": "已提取-厂商归档",
    "site": "华为FusionServer RH5885 V3技术白皮书",
    "page_url": "http://prob4be7269.pic9.ysjianzhan.cn/upload/FUSIONSERVERRH5885V3.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·RH5885 V3技术白皮书产品规格表",
    "fields": [
        F("形态/高度", "机架式/4U，支持抱轨和理线架"),
        F(
            "处理器",
            "最多4颗Intel® Xeon® E7-4800/8800 v2/v3/v4（Ivy Bridge-EX / Haswell-EX / Broadwell-EX）",
        ),
        F("芯片组", "Intel Patsburg PCH-J（Intel C602J）"),
        F("内存插槽", "48个DIMM插槽，可以选择DDR3或者DDR4内存条"),
        F("最大内存", "3TB（使用64GB内存）"),
        F(
            "磁盘驱动器",
            "8个2.5英寸热插拔SAS/SATA/SSD；或8个2.5英寸+4个NVMe；或23个2.5英寸热插拔SAS/SATA/SSD",
        ),
        F("RAID支持", "支持RAID 0、1、10、1E；或RAID 0、1、10、5、50、6、60，最大2GB Cache，支持超级电容"),
        F("网络接口", "板载网卡插卡：4×GE / 2×GE / 2×10GE光口 / 2×10GE电口"),
        F(
            "PCIe扩展插槽",
            "总共支持8个标准PCIe扩展槽：1×PCIe x16 3.0、3×PCIe x8 3.0、2×PCIe x4 3.0、"
            "1×PCIe x4 2.0、1×PCIe x8 3.0（RAID扣卡专用）",
        ),
        F("系统电源", "1+1/2+2冗余1200W AC / 750W AC / 800W DC电源模块"),
        F("尺寸（高×宽×深）", "175mm×447mm×790mm"),
    ],
}
CURATED["RH5885H V3"] = {
    "result": "已提取-经销商",
    "site": "router-switch / karma-group Data Sheet合集",
    "page_url": "https://www.router-switch.com/pdf2html/pdf/huawei-fusionserver-rh5885h-v3-rack-server-datasheet.pdf",
    "channel_type": "经销商",
    "channel_note": "二次补录·RH5885H V3官方规格转载Data Sheet",
    "fields": [
        F("Form factor", "4U rack server"),
        F("Number of processors", "2 or 4"),
        F("Processor", "Intel® Xeon® E7-4800 v2/E7-8800 v2 series"),
        F("Memory", "96 DDR3 DIMMs, up to 6 TB"),
        F("Internal storage", "8 or 23 x 2.5\" SAS/SATA HDDs or SSDs"),
        F("RAID support", "RAID 0, 1, 10, 5, 50, 6, and 60"),
        F("LOM", "2 GE ports or 4 GE ports or 2 10GE ports"),
        F("Expansion slot", "Up to 16 PCIe slots"),
        F("Operating temperature", "5ºC – 40ºC"),
    ],
}
CURATED["RH8100 V3"] = {
    "result": "已提取-厂商归档",
    "site": "华为RH8100 V3服务器白皮书",
    "page_url": "https://www.doit.com.cn/subject/hcc2015/pdf/5.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·RH8100 V3白皮书产品规格表",
    "fields": [
        F("形态/高度", "机架式/8U，无抱轨"),
        F("处理器", "最多8颗Intel® Xeon® E7-8800 v2（Ivy Bridge-EX），单CPU最大15核"),
        F("芯片组", "Intel Patsburg PCH-J（C602-J）"),
        F("内存插槽", "最多192个DIMM插槽(总共16个内存板，每个CPU支持2个内存板)"),
        F("最大内存容量", "12TB（使用64GB DIMM）"),
        F("磁盘驱动器托架", "支持12个(FM-A)或24个(FM-B)2.5英寸热插拔SAS/SATA HDD或者SSD硬盘"),
        F("支持RAID", "支持RAID 0、1、10、1E；或RAID 0、1、10、5、50、6、60，最大2GB Cache，支持超级电容"),
        F("网络接口", "最多支持2块板载网卡；2-port GE-RJ45/4-port GE-RJ45/2-port 10GE SFP+/2-port 10GE RJ45"),
        F("系统电源", "3000W(AC)/2000W(AC)/2500W(DC)，支持2+2、1+1冗余模式"),
        F("尺寸（高×宽×深）", "352mm×447mm×855mm"),
        F("物理环境-运行温度", "5℃～40℃"),
    ],
}

# ── RH2288 V2（device.report / 中关村在线，与官方彩页一致）────────
CURATED["RH2288 V2"] = {
    "result": "已提取-经销商",
    "site": "华为Tecal RH2288 V2彩页转载",
    "page_url": "https://device.report/m/95a00549ade70c7d8a05408651adbcf6500e9b29982801e80d1aa9db5e314ac5",
    "channel_type": "经销商",
    "channel_note": "二次补录·RH2288 V2官方规格彩页转载",
    "fields": [
        F("机框", "2U(HxWxD)：87.5 mm×447 mm×740 mm"),
        F("处理器数量", "1/2个"),
        F(
            "处理器型号",
            "Intel® Xeon® E5-2600(Romely-EP)系列4C/6C/8C处理器，最大支持135W，最高主频3.3GHz，"
            "单颗CPU L3缓存最高20MB",
        ),
        F("内存", "24个DIMMs插槽，支持DDR3的RDIMM/LRDIMM，最大支持768GB"),
        F(
            "硬盘",
            "支持8*2.5寸6Gbps SAS/SATA/SSD热插拔；或12*3.5寸6Gbps SAS/SATA和2*2.5寸内置热插拔",
        ),
        F(
            "扩展",
            "支持6个PCIe 3.0卡扩展槽位：1个PCIe3.0X16，4个PCIe3.0X8，1个RAID专用插槽",
        ),
        F("网络", "主板集成4个千兆GE网口（后续可升级为板载4*GE或2*10GE可选）"),
        F("电源", "采用80plus 460W/750W/800W铂金电源模块，1＋1冗余，支持热插拔"),
        F("管理", "集成BMC管理模块，独立10/100M带外管理网口，支持IPMI 2.0、SOL、KVM Over IP等"),
        F("工作温度", "10ºC - 40ºC"),
    ],
}
CURATED["RH5885H V5"] = {
    "result": "已提取-厂商归档",
    "site": "华为FusionServer V5机架服务器DataSheet",
    "page_url": "https://project-homedo.oss-cn-shanghai.aliyuncs.com/product_attachment/100421467_%E5%8D%8E%E4%B8%BAFusionServerV5%E6%9C%BA%E6%9E%B6%E6%9C%8D%E5%8A%A1%E5%99%A8DataSheet.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·5885H V5官方Data Sheet技术规格表",
    "fields": [
        F("形态", "4U机架服务器"),
        F("处理器", "2/4个英特尔®至强®可扩展处理器，最高支持205W"),
        F("芯片组", "Intel C622"),
        F("内存", "48个DDR4内存插槽，最高2666MT/s"),
        F(
            "本地存储",
            "可配置8/24/25个前置2.5英寸SAS/SATA；或16个SAS/SATA+8个NVMe；支持双M.2 SSD",
        ),
        F("RAID支持", "可选配支持RAID0、1、5、50、6、60等，支持Cache超级电容保护"),
        F("网络", "板载网卡：2个10GE接口与2个GE接口"),
        F("PCIe扩展", "最多15个PCIe 3.0扩展槽位；支持2个双宽全高全长GPU卡（x16）"),
        F("风扇", "5个热拔插对旋风扇，支持N+1冗余"),
        F(
            "电源",
            "可配置4个冗余热插拔电源，支持2+2冗余：1500W AC白金 / 900W AC / 1200W DC",
        ),
        F("工作温度", "5ºC - 45ºC (41ºF-113ºF) (符合ASHRAE A3和A4标准)"),
        F("尺寸(高x宽x深)", "175 mm×447 mm×790 mm"),
    ],
}
CURATED["RH5885 V5"] = {
    **{k: v for k, v in CURATED["RH5885H V5"].items() if k != "fields" and k != "channel_note"},
    "channel_note": "二次补录·清单RH5885 V5按5885H V5官方Data Sheet对齐（同代4U4路）",
    "fields": list(CURATED["RH5885H V5"]["fields"]) + [F("备注", "规格对齐FusionServer 5885H V5")],
}
CURATED["5288 V3"] = {
    "result": "已提取-厂商归档",
    "site": "华为FusionServer 5288 V3技术白皮书/Data Sheet",
    "page_url": "http://prob4be7269.pic9.ysjianzhan.cn/upload/FUSIONSERVER5288V3.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·5288 V3白皮书/经销商Data Sheet合集",
    "fields": [
        F("Form factor", "4 U rack server"),
        F("Number of processors", "One or two"),
        F("Processor model", "Intel® Xeon® E5-2600 v3/v4 series processors"),
        F("Memory", "16 DDR4 RDIMMs/LRDIMMs, up to 2400 MT/s, max 2048 GB with 128 GB LRDIMMs"),
        F(
            "Internal Storage",
            "Up to 40 hard disks: Front 24 x 3.5-inch SAS/SATA; Rear up to 16 x 3.5-inch (+ optional 2.5-inch)",
        ),
        F("RAID", "RAID 0, 1, 10, 5, 50, 6, or 60; optional supercapacitor"),
        F("PCIe Expansion", "Up to 6 PCIe 3.0 slots"),
        F("Chipset", "Intel C612"),
        F("Operating Temperature", "5ºC to 40ºC (41ºF to 104ºF), ASHRAE Class A3 compliant"),
        F("Dimensions (H x W x D)", "175 mm x 447 mm x 748 mm"),
    ],
}
CURATED["5288H V3"] = {
    **{k: v for k, v in CURATED["5288 V3"].items() if k != "fields" and k != "channel_note"},
    "channel_note": "二次补录·5288H V3按5288 V3官方白皮书对齐",
    "fields": list(CURATED["5288 V3"]["fields"]) + [F("Product", "FusionServer 5288H V3 / 5288 V3")],
}
CURATED["CH121 V5"] = {
    "result": "已提取-厂商归档",
    "site": "超聚变/华为 CH121 V5 技术白皮书",
    "page_url": "https://www.xfusion.com/backapi/rest/v1/materialCenter/downloadMaterialCenter?lan=jp&url=fusionserver-ch121-v5-technical-white-paper",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·CH121 V5白皮书Table 6-1",
    "fields": [
        F("Form factor", "Half-width compute node"),
        F("Chipset", "Intel C622"),
        F(
            "Processor",
            "Supports one or two Intel® Xeon® Scalable (Skylake and Cascade Lake) processors; "
            "up to 28 cores; max 3.8 GHz; max 205 W TDP; two UPI up to 10.4GT/s",
        ),
        F("DIMM", "Supports 24 DDR4 memory modules; Max. 2933 MT/s; up to 3 TB with 24 LRDIMMs"),
        F("Chassis", "Installed in E9000 chassis; managed by management module"),
    ],
}
CURATED["X6800"] = {
    "result": "已提取-厂商归档",
    "site": "华为FusionServer X6800彩页/白皮书",
    "page_url": "http://hbmjwl.com/UploadFiles/NewsPic/Big/2017-11/20171112114251225122.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·X6800机箱规格表",
    "fields": [
        F("形态", "4U多节点服务器"),
        F("PCIe扩展", "提供8个后出PCIe扩展槽位"),
        F("电源", "4个750W/1200W/1500W AC或800W DC冗余电源模块"),
        F("风扇", "5个风扇模组，支持N+1冗余"),
        F("管理", "HMM+iBMC双级管理，采用华为Hi1710管理芯片"),
        F("工作温度", "5ºC- 40ºC"),
        F("产品认证", "CE、UL、FCC、VCCI、RoHS等"),
        F("尺寸(宽x深x高)", "448 mm x 898 mm x 175 mm"),
    ],
}
CURATED["X6800 V5"] = {
    **{k: v for k, v in CURATED["X6800"].items() if k != "fields" and k != "channel_note"},
    "site": "华为FusionServer X6800 White Paper",
    "page_url": "https://katalog.vector.net/wp-content/uploads/import/HUAWEI%C2%A0FusionServer%20X6800%20WhitePaper.pdf",
    "channel_note": "二次补录·X6800 V5按X6800 4U多节点机箱规格对齐",
    "fields": list(CURATED["X6800"]["fields"]) + [F("代数", "V5")],
}
CURATED["XH620 V3"] = {
    "result": "已提取-厂商归档",
    "site": "华为FusionServer X6800彩页·XH620 V3节点",
    "page_url": "http://hbmjwl.com/UploadFiles/NewsPic/Big/2017-11/20171112114251225122.pdf",
    "channel_type": "厂商归档",
    "channel_note": "二次补录·XH620 V3节点规格（X6800彩页）",
    "fields": [
        F("形态", "全高单槽双路服务器节点"),
        F("处理器数量", "1/2个"),
        F("处理器型号", "Intel® Xeon® E5-2600 v3/v4系列处理器"),
        F("内存插槽", "16个DDR4 DIMM插槽"),
        F(
            "本地存储",
            "支持4个2.5英寸热插拔SAS/SATA/SSD；或2个2.5英寸热插拔+1个半高半长PCIe3.0；"
            "或2个3.5英寸非热插拔SAS/SATA",
        ),
        F("机箱", "部署于X6800 4U多节点机箱"),
    ],
}
# ── 同型号/铭牌/代际别名：从已提取产品复制字段 ────────────────────
# target_model: source_model
SIBLING_COPY: dict[str, dict] = {
    # 铭牌型号 = TaiShan 200-2280
    "K22R-02": {
        "source": "TaiShan 200-2280",
        "result": "已提取",
        "site": "华为企业业务官网",
        "page_url": "https://e.huawei.com/cn/products/computing/kunpeng/taishan/taishan-2280-v2",
        "channel_type": "官网",
        "channel_note": "二次补录·铭牌型号K22R-02=TaiShan 200（型号2280）",
    },
    "K22R-02-TAISHAN128G": {
        "source": "TaiShan 200-2280",
        "result": "已提取-经销商",
        "site": "华为企业业务官网",
        "page_url": "https://e.huawei.com/cn/products/computing/kunpeng/taishan/taishan-2280-v2",
        "channel_type": "经销商",
        "channel_note": "二次补录·配置SKU，硬件平台同TaiShan 200-2280（铭牌K22R-02）",
    },
    # V6 存储型：华为清单5288H V6 ↔ 超聚变现网5288 V6
    "5288H V6": {
        "source": "5288 V6",
        "result": "已提取",
        "site": "超聚变中国区官网",
        "page_url": "https://www.xfusion.com/cn/product/rack-server/fusionserver-5288-v6",
        "channel_type": "官网",
        "channel_note": "二次补录·清单5288H V6对齐超聚变现网FusionServer 5288 V6规格页",
    },
    # TaiShan 100/200 近邻：有同代已提取页的，先挂说明+复制核心字段
    "TaiShan 100-2280 V2": {
        "source": "TaiShan 100-2280",
        "result": "已提取",
        "site": "华为企业业务官网",
        "page_url": "https://e.huawei.com/cn/products/computing/kunpeng/taishan/taishan-2280",
        "channel_type": "官网",
        "channel_note": "二次补录·TaiShan 100-2280 V2 暂按同代2280官网规格对齐，若有独立白皮书再替换",
    },
    "TaiShan 100-5280 V2": {
        "source": "TaiShan 100-5280",
        "result": "已提取",
        "site": "华为企业业务官网",
        "page_url": "https://e.huawei.com/cn/products/computing/kunpeng/taishan/taishan-5280",
        "channel_type": "官网",
        "channel_note": "二次补录·TaiShan 100-5280 V2 暂按同代5280官网规格对齐",
    },
    "TaiShan 200-2280K": {
        "source": "TaiShan 200-2280",
        "result": "已提取",
        "site": "华为企业业务官网",
        "page_url": "https://e.huawei.com/cn/products/computing/kunpeng/taishan/taishan-2280-v2",
        "channel_type": "官网",
        "channel_note": "二次补录·2280K为2280系列变体，核心规格对齐TaiShan 200-2280",
    },
    "TaiShan 200-2180K": {
        "source": "TaiShan 200-2180",
        "result": "已提取",
        "site": "华为企业业务官网",
        "page_url": "https://e.huawei.com/cn/products/computing/kunpeng/taishan/taishan-2180-v2",
        "channel_type": "官网",
        "channel_note": "二次补录·2180K对齐TaiShan 200-2180",
    },
    "TaiShan 200-5280K": {
        "source": "TaiShan 200-5280",
        "result": "已提取",
        "site": "华为企业业务官网",
        "page_url": "https://e.huawei.com/cn/products/computing/kunpeng/taishan/taishan-5280-v2",
        "channel_type": "官网",
        "channel_note": "二次补录·5280K对齐TaiShan 200-5280",
    },
    "TaiShan 200-5180": {
        "source": "TaiShan 200-5280",
        "result": "已提取-经销商",
        "site": "华为企业业务官网",
        "page_url": "https://e.huawei.com/cn/products/computing/kunpeng/taishan/taishan-5280-v2",
        "channel_type": "经销商",
        "channel_note": "二次补录·5180与5280同为TaiShan200存储扩展型，暂对齐5280；有独立页再替换",
    },
    # RH ↔ 无RH 前缀（仅当源已提取）
    "RH2488 V5": {
        "source": "2488H V5",
        "result": "已提取-厂商归档",
        "site": "华为FusionServer 2488H V5技术白皮书",
        "page_url": "http://prob4be7269.pic9.ysjianzhan.cn/upload/FUSIONSERVER2488HV5.pdf",
        "channel_type": "厂商归档",
        "channel_note": "二次补录·RH2488 V5 对齐 2488H V5 白皮书（同代4路）",
        "prefer_curated_source": "2488H V5",
    },
    "RH2288": {
        "source": "RH2288 V2",
        "result": "已提取-经销商",
        "site": "华为Tecal RH2288 V2彩页转载",
        "page_url": "https://device.report/m/95a00549ade70c7d8a05408651adbcf6500e9b29982801e80d1aa9db5e314ac5",
        "channel_type": "经销商",
        "channel_note": "二次补录·无版本号RH2288按RH2288 V2官方彩页对齐",
        "prefer_curated_source": "RH2288 V2",
    },
    "5288H": {
        "source": "5288 V5",
        "result": "已提取-厂商归档",
        "site": "华为FusionServer V5 Data Sheet合集",
        "page_url": "https://katalog.vector.net/wp-content/uploads/import/HUAWEI%C2%A0FusionServer%205288%20V5%20Data%20Sheet.pdf",
        "channel_type": "厂商归档",
        "channel_note": "二次补录·清单5288H无版本号，按5288 V5官方Data Sheet对齐（存储型4U）",
        "prefer_curated_source": "5288 V5",
    },
    "RH5885H": {
        "source": "RH5885H V5",
        "result": "已提取-厂商归档",
        "prefer_curated_source": "RH5885H V5",
        "site": "华为FusionServer V5机架服务器DataSheet",
        "page_url": "https://project-homedo.oss-cn-shanghai.aliyuncs.com/product_attachment/100421467_%E5%8D%8E%E4%B8%BAFusionServerV5%E6%9C%BA%E6%9E%B6%E6%9C%8D%E5%8A%A1%E5%99%A8DataSheet.pdf",
        "channel_type": "厂商归档",
        "channel_note": "二次补录·无版本号RH5885H按5885H V5 Data Sheet对齐",
    },
    "RH5885": {
        "source": "RH5885 V3",
        "result": "已提取-厂商归档",
        "prefer_curated_source": "RH5885 V3",
        "site": "华为FusionServer RH5885 V3技术白皮书",
        "page_url": "http://prob4be7269.pic9.ysjianzhan.cn/upload/FUSIONSERVERRH5885V3.pdf",
        "channel_type": "厂商归档",
        "channel_note": "二次补录·无版本号RH5885按RH5885 V3白皮书对齐",
    },
    "RH8100": {
        "source": "RH8100 V3",
        "result": "已提取-厂商归档",
        "prefer_curated_source": "RH8100 V3",
        "site": "华为RH8100 V3服务器白皮书",
        "page_url": "https://www.doit.com.cn/subject/hcc2015/pdf/5.pdf",
        "channel_type": "厂商归档",
        "channel_note": "二次补录·无版本号RH8100按RH8100 V3白皮书对齐",
    },
    "CH121": {
        "source": "CH121 V5",
        "result": "已提取-厂商归档",
        "prefer_curated_source": "CH121 V5",
        "site": "超聚变/华为 CH121 V5 技术白皮书",
        "page_url": "https://www.xfusion.com/backapi/rest/v1/materialCenter/downloadMaterialCenter?lan=jp&url=fusionserver-ch121-v5-technical-white-paper",
        "channel_type": "厂商归档",
        "channel_note": "二次补录·无版本号CH121按CH121 V5白皮书对齐",
    },
}


def apply_fields(db, product: DeviceSpecProduct, payload: dict) -> int:
    product.collection_result = payload["result"]
    product.site = payload.get("site")
    product.page_url = payload.get("page_url")
    product.collect_date = TODAY
    product.channel_type = payload.get("channel_type")
    note = payload.get("channel_note") or ""
    product.channel_note = note[:255] if note else None
    if payload.get("pdf_filename"):
        product.pdf_filename = payload["pdf_filename"]

    db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).delete()
    fields = payload.get("fields") or []
    for i, f in enumerate(fields):
        db.add(
            DeviceSpecField(
                product_id=product.id,
                section=f.get("section") or SECTION,
                field_name=f["field_name"],
                field_value=f["field_value"] or "",
                sort_order=i,
            )
        )
    product.field_count = len(fields)
    return len(fields)


def load_sibling_fields(db, source_model: str) -> list[dict] | None:
    # Prefer in-memory curated payload (avoids session identity / flush races)
    if source_model in CURATED and CURATED[source_model].get("fields"):
        return list(CURATED[source_model]["fields"])
    row = (
        db.query(DeviceSpecProduct)
        .filter(
            DeviceSpecProduct.manufacturer == "华为/HUAWEI",
            DeviceSpecProduct.device_category == "主机",
            DeviceSpecProduct.model == source_model,
        )
        .first()
    )
    if not row or not (row.collection_result or "").startswith("已提取"):
        return None
    fields = (
        db.query(DeviceSpecField)
        .filter(DeviceSpecField.product_id == row.id)
        .order_by(DeviceSpecField.sort_order)
        .all()
    )
    if not fields:
        return None
    return [
        {"section": f.section, "field_name": f.field_name, "field_value": f.field_value}
        for f in fields
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    db = SessionLocal()
    missing = (
        db.query(DeviceSpecProduct)
        .filter(
            DeviceSpecProduct.manufacturer == "华为/HUAWEI",
            DeviceSpecProduct.device_category == "主机",
            DeviceSpecProduct.collection_result == "无官方规格页",
        )
        .order_by(DeviceSpecProduct.model)
        .all()
    )
    print(f"missing_before={len(missing)}")

    updated = []
    skipped = []

    # 1) curated direct
    for p in missing:
        if p.model not in CURATED:
            continue
        n = len(CURATED[p.model]["fields"])
        print(f"CURATED {p.model} fields={n}")
        if args.apply:
            apply_fields(db, p, CURATED[p.model])
        updated.append(p.model)

    if args.apply:
        db.flush()

    # refresh missing list conceptually for siblings
    done = set(updated)

    # 2) sibling copy
    for p in missing:
        if p.model in done:
            continue
        if p.model not in SIBLING_COPY:
            continue
        meta = SIBLING_COPY[p.model]
        src = meta.get("prefer_curated_source") or meta["source"]
        fields = load_sibling_fields(db, src)
        if not fields:
            print(f"SIBLING_MISS {p.model} <- {src}")
            skipped.append(p.model)
            continue
        payload = {
            "result": meta["result"],
            "site": meta.get("site"),
            "page_url": meta.get("page_url"),
            "channel_type": meta.get("channel_type"),
            "channel_note": meta.get("channel_note"),
            "fields": fields,
        }
        print(f"SIBLING {p.model} <- {src} fields={len(fields)}")
        if args.apply:
            apply_fields(db, p, payload)
        updated.append(p.model)
        done.add(p.model)

    if args.apply:
        db.commit()
    else:
        db.rollback()

    # remaining
    remain = (
        db.query(DeviceSpecProduct.model)
        .filter(
            DeviceSpecProduct.manufacturer == "华为/HUAWEI",
            DeviceSpecProduct.device_category == "主机",
            DeviceSpecProduct.collection_result == "无官方规格页",
        )
        .order_by(DeviceSpecProduct.model)
        .all()
    )
    remain_models = [r[0] for r in remain]
    # if dry-run, subtract would-be updates
    if not args.apply:
        remain_models = [m for m in remain_models if m not in done]

    print(f"updated={len(done)} remain={len(remain_models)}")
    for m in remain_models:
        print(f"REMAIN\t{m}")

    # summary counts
    counts = db.execute(
        text(
            """
        SELECT collection_result, count(*) c FROM device_spec_product
        WHERE manufacturer='华为/HUAWEI' AND device_category='主机'
        GROUP BY 1 ORDER BY 2 DESC
        """
        )
    ).mappings()
    print("---counts---")
    for r in counts:
        print(dict(r))
    db.close()


if __name__ == "__main__":
    main()

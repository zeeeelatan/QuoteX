"""安全库第十六批 50 条补采。窗口 SEC-00796 到 SEC-00845。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.security_pricing import SecurityDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_安全_20261222.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
NET_GUARD = {44720: 11, 44721: 11}
GUARD_SPECS = {
    47893: (3, "VPN1000-ME"),
    47896: (12, "NF500"),
    47897: (14, "NF5000"),
    47898: (48, "USG110"),
}
VPN_ME_ZOL = "https://detail.zol.com.cn/1361/1360050/param.shtml"
VPN_ME_SUNING = "https://product.suning.com/0071619978/12446931923.html"
HUAWEI = "华为/HUAWEI"
NIP_PDF = "Huawei_NIP_quick_hw_260550.pdf"
FH_PDF = "Huawei_FireHunter6000_sandbox_20251013.pdf"
NIP_URL = "http://enterprise.huawei.com/ucmf/groups/entpublic/documents/enterprise_webasset/hw_260550.pdf"
FH_URL = (
    "https://e.huawei.com/marketingcloud/pep/asset/20000001/Material/"
    "7493a25f8a834daa9d4a88f852fcab30/M3T1A590N1184538592901992504/"
    "%E5%8D%8E%E4%B8%BAFireHunter6000_%E4%BA%91%E6%B2%99%E7%AE%B1%E6%9C%8D%E5%8A%A1%E5%BD%A9%E9%A1%B5_20251013.pdf"
)
NLA_D = "https://enterprise.huawei.com/nla/products/network/security/intrusion-detection-system/hw-356685.htm"
ASG_SUPPORT = "https://support.huawei.com/enterprise/zh/security/asg5320-pid-22717428"
ASG_DOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1100284748"
ASG_5500 = "https://support.huawei.com/enterprise/zh/subcategory/asg5500-pid-23176277"
DAS_VENUE = (
    "https://e.huawei.com/marketingcloud/pep/asset/20000001/Material/"
    "cb1ce65c5ffc44a2a3c0a2ffc4760e74/M2T1A669N1027600677634179300/"
    "%E5%9C%BA%E9%A6%86%E5%AE%89%E9%98%B2%E5%92%8C%E7%BD%91%E7%BB%9C%E8%A7%A3%E5%86%B3%E6%96%B9%E6%A1%88-%E5%BD%A9%E9%A1%B5_24H2_.pdf"
)
NFA_LIST = "https://support.huawei.com/enterprise/my/all-products.html"
NIP5000I = "https://support.huawei.ru/enterprise/en/bulletins-product/ENEWS2000010339"
NIP6610ED = "https://support.huawei.com/enterprise/my/all-products.html"
NIP6320 = "https://support.huawei.ru/enterprise/en/doc/EDOC1100059239/2a5416c6/nip6320"
NIP6330 = "https://support.huawei.ru/enterprise/en/doc/EDOC1100059239/58c089b7/nip6330"
NIP6610 = "https://support.huawei.ru/enterprise/en/doc/EDOC1100059239/c569b326/nip6610"
NIP6000D = "https://support.huawei.ru/enterprise/zh/doc/EDOC1000147627"
LIANYUN = "https://www.lianyunsd.com/static/upload/pdf/ASG5000.pdf"
ICT6 = "http://www.6ict.com/asg5000.html"

WANTED = [f"SEC-{n:05d}" for n in range(796, 846)]
WRITE_IDS = [
    "SEC-00806", "SEC-00807", "SEC-00808", "SEC-00809",
    "SEC-00811", "SEC-00812", "SEC-00813", "SEC-00814", "SEC-00815", "SEC-00816",
    "SEC-00817", "SEC-00818", "SEC-00819", "SEC-00820", "SEC-00822", "SEC-00823",
    "SEC-00824", "SEC-00825", "SEC-00826", "SEC-00827", "SEC-00828", "SEC-00829",
    "SEC-00830", "SEC-00832", "SEC-00834", "SEC-00836", "SEC-00838", "SEC-00839",
    "SEC-00840", "SEC-00841", "SEC-00843", "SEC-00845",
]
NEW_SPEC_IDS = list(range(47912, 47944))


def pending(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "brand": HUAWEI, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def official(standard_id, model, url, source_name, fields, basis, disposition, pdf=None):
    return {
        "standard_id": standard_id, "brand": HUAWEI, "model": model,
        "disposition": disposition, "new_model": model, "alias": None,
        "url": url, "pdf": pdf, "fields": fields, "basis": basis,
        "confidence": None, "source_type": "官网", "source_name": source_name,
    }


def pairs(section, items):
    return [(section, name, value) for name, value in items]


IPS6515E = pairs("概述", [
    ("部件编码", "02353BTX / 02353BTX-001 / 02353BTX-004"),
    ("型号", "IPS6515E-AC"),
]) + pairs("接口", [
    ("光电互斥接口（Combo接口，0～7）", "Combo接口是一个逻辑接口，一个Combo接口对应面板上一个电接口和一个光接口"),
    ("10GE光接口（0～1）", "2个10GE以太网光接口"),
    ("WAN接口（0～1）", "2个10/100/1000M自适应以太网电接口"),
]) + pairs("技术指标", [
    ("安装方式", "机架 工作台"),
    ("安装机柜标准", "600mm及以上深度的机柜"),
    ("尺寸（宽 x 深 x 高，不含包材） [mm]", "典型尺寸（深度不包含前后面板突出的结构件的距离）：442mm x 420mm x 43.6mm 最大尺寸（深度为前面板突出的端口到后面板模块把手的最大距离）：442mm x 453mm x 43.6mm"),
    ("尺寸（宽 x 深 x 高，含包材） [mm]", "550mm x 530mm x 220mm"),
    ("机箱高度 [U]", "1U"),
    ("重量（含包材） [kg]", "IPS6515E-AC（02353BTX-001）：7.93kg IPS6515E-AC（02353BTX-004）：7.93kg IPS6515E-AC（02353BTX）：8.75kg"),
    ("重量（不含包材） [kg]", "IPS6515E-AC（02353BTX-001）：5.95kg IPS6515E-AC（02353BTX-004）：5.95kg IPS6515E-AC（02353BTX）：5.8kg"),
    ("处理器规格", "1个CPU，4核/CPU，主频1.4GHz"),
    ("内存", "DDR4 4GB，支持ECC"),
    ("NOR Flash规格", "32MB 说明： 后期发货设备的NOR Flash规格为64MB，可用display version命令查看设备NOR Flash规格值。"),
    ("NAND Flash规格", "2GB"),
    ("硬盘", "选配，M.2固态硬盘，可热插拔。具体请查看此产品对应的《硬件指南 > 硬件介绍 > 存储介质 > 硬盘》章节中关于M.2的描述。"),
    ("Console接口类型", "RJ45"),
    ("Eth管理网口类型", "RJ45"),
    ("典型功耗 [W]", "IPS6515E-AC（02353BTX-001）：25W IPS6515E-AC（02353BTX-004）：25W IPS6515E-AC（02353BTX）：35W"),
    ("典型散热值 [BTU/hour]", "IPS6515E-AC（02353BTX-001）：85.4BTU/hour IPS6515E-AC（02353BTX-004）：85.4BTU/hour IPS6515E-AC（02353BTX）：119.42BTU/hour"),
    ("最大功耗 [W]", "IPS6515E-AC（02353BTX-001）：45.3W IPS6515E-AC（02353BTX-004）：45.3W IPS6515E-AC（02353BTX）：40W"),
    ("最大散热值 [BTU/hour]", "IPS6515E-AC（02353BTX-001）：154.4BTU/hour IPS6515E-AC（02353BTX-004）：154.4BTU/hour IPS6515E-AC（02353BTX）：136.8BTU/hour"),
    ("MTBF [years]", "68.98years"),
    ("MTTR [hours]", "1.4hours"),
    ("可用度", "0.999998"),
    ("供电制式", "AC可插拔"),
    ("电源模块数量", "1"),
    ("电源冗余", "支持选购双电源，形成1+1冗余备份。"),
    ("额定输入电压 [V]", "100V～240V，50Hz/60Hz"),
    ("输入电压范围 [V]", "90V～290V，47Hz～63Hz"),
    ("最大输入电流 [A]", "2A/电源模块"),
    ("额定输出功率 [W]", "60W/12V"),
    ("最大输出功率 [W]", "60W/电源模块"),
    ("风扇类型", "可插拔风扇"),
    ("风扇模块数量", "1"),
    ("风扇自动调速", "支持"),
    ("散热方式", "抽风散热"),
    ("气流走向", "前面板进，后面板出"),
    ("常温噪声（声功率） [dB(A)]", "≤55dB(A)"),
    ("长期工作环境温度 [°C]", "0°C～45°C"),
    ("存储温度 [°C]", "-40°C～+70°C"),
    ("存储环境", "ETSI EN 300 019-1-1 Class 1.2 说明： 产品有效存储期为一年。 有效存储期指产品在满足上述标准要求的存储环境条件下带包材存放，其质量能满足要求的期限。"),
    ("长期工作环境相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("存储相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("长期工作海拔高度 [m]", "0m～5000m"),
    ("存储海拔高度 [m]", "0m～5000m"),
])

IPS6555E = pairs("概述", [
    ("部件编码", "02353BTY / 02353MAT"),
    ("型号", "IPS6555E-AC / IPS6555E-DC"),
]) + pairs("接口", [
    ("GE电接口（0～15）", "16个10/100/1000M自适应以太网电接口"),
    ("10GE光接口（0～11）", "12个GE/10GE自适应以太网光接口"),
    ("40GE光接口（0～1）", "2个40GE以太网光接口"),
]) + pairs("技术指标", [
    ("安装方式", "机架"),
    ("安装机柜标准", "600mm及以上深度的机柜"),
    ("尺寸（宽 x 深 x 高，不含包材） [mm]", "典型尺寸（深度不包含前后面板突出的结构件的距离）：442mm x 420mm x 43.6mm 最大尺寸（深度为前面板突出的端口到后面板模块把手的最大距离）：442mm x 453mm x 43.6mm"),
    ("尺寸（宽 x 深 x 高，含包材） [mm]", "550mm x 530mm x 225mm"),
    ("机箱高度 [U]", "1U"),
    ("重量（含包材） [kg]", "11.88kg"),
    ("重量（不含包材） [kg]", "7.75kg"),
    ("处理器规格", "2个CPU，16核/CPU，主频1.85GHz"),
    ("内存", "DDR4 32GB，支持ECC，16GB/CPU"),
    ("NOR Flash规格", "128MB，64MB/CPU"),
    ("NAND Flash规格", "2GB"),
    ("硬盘", "选配，请根据需要从华为公司选购一块2.5英寸SATA硬盘，可热插拔。具体请查看此产品对应的《硬件指南 > 硬件介绍 > 存储介质 > 硬盘》章节中关于HDD和SSD的描述。"),
    ("Console接口类型", "RJ45"),
    ("Eth管理网口类型", "RJ45"),
    ("典型功耗 [W]", "IPS6555E-AC（02353BTY）：136.1W IPS6555E-DC（02353MAT）：133.9W"),
    ("典型散热值 [BTU/hour]", "IPS6555E-AC（02353BTY）：464.37BTU/hour IPS6555E-DC（02353MAT）：457.9BTU/hour"),
    ("最大功耗 [W]", "IPS6555E-AC（02353BTY）：156W IPS6555E-DC（02353MAT）：152.2W"),
    ("最大散热值 [BTU/hour]", "IPS6555E-AC（02353BTY）：533.4BTU/hour IPS6555E-DC（02353MAT）：520.5BTU/hour"),
    ("MTBF [years]", "31.63years"),
    ("MTTR [hours]", "IPS6555E-AC（02353BTY）：3.79hours IPS6555E-DC（02353MAT）：2hours"),
    ("可用度", "IPS6555E-AC（02353BTY）：0.999986 IPS6555E-DC（02353MAT）：0.999993"),
    ("供电制式", "IPS6555E-AC（02353BTY）：AC可插拔 IPS6555E-DC（02353MAT）：DC可插拔"),
    ("电源模块数量", "2"),
    ("电源冗余", "1+1"),
    ("额定输入电压 [V]", "IPS6555E-AC（02353BTY）：100V～240V，50Hz/60Hz IPS6555E-DC（02353MAT）：-48V～-60V"),
    ("输入电压范围 [V]", "IPS6555E-AC（02353BTY）：90V～290V，47Hz～63Hz IPS6555E-DC（02353MAT）：-38.4V～-72V"),
    ("最大输入电流 [A]", "IPS6555E-AC（02353BTY）：8A/电源模块 IPS6555E-DC（02353MAT）：30A/电源模块"),
    ("额定输出功率 [W]", "IPS6555E-AC（02353BTY）：600W/12V IPS6555E-DC（02353MAT）：1000W/12V"),
    ("最大输出功率 [W]", "IPS6555E-AC（02353BTY）：600W/电源模块 IPS6555E-DC（02353MAT）：1000W/电源模块"),
    ("风扇类型", "可插拔风扇"),
    ("风扇模块数量", "4"),
    ("风扇自动调速", "支持"),
    ("散热方式", "抽风散热"),
    ("气流走向", "IPS6555E-AC（02353BTY）：前面板进，后面板出 IPS6555E-DC（02353MAT）：端口面板进风，风扇面板出风"),
    ("风扇冗余", "3+1"),
    ("常温噪声（声功率） [dB(A)]", "≤72dB(A)"),
    ("长期工作环境温度 [°C]", "无机械硬盘：0°C～45°C 带机械硬盘：5°C～40°C"),
    ("存储温度 [°C]", "-40°C～+70°C"),
    ("存储环境", "ETSI EN 300 019-1-1 Class 1.2 说明： 产品有效存储期为一年。 有效存储期指产品在满足上述标准要求的存储环境条件下带包材存放，其质量能满足要求的期限。"),
    ("长期工作环境相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("存储相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("长期工作海拔高度 [m]", "无机械硬盘：0m～5000m 带机械硬盘：0m～3000m"),
    ("存储海拔高度 [m]", "0m～5000m"),
])

IPS6555ED = pairs("概述", [
    ("部件编码", "02353BUA"),
    ("型号", "IPS6555ED-AC"),
]) + pairs("接口", [
    ("GE电接口（0～15）", "16个10/100/1000M自适应以太网电接口"),
    ("10GE光接口（0～11）", "12个GE/10GE自适应以太网光接口"),
    ("40GE光接口（0～1）", "2个40GE以太网光接口"),
]) + pairs("技术指标", [
    ("安装方式", "机架"),
    ("安装机柜标准", "600mm及以上深度的机柜"),
    ("尺寸（宽 x 深 x 高，不含包材） [mm]", "典型尺寸（深度不包含前后面板突出的结构件的距离）：442mm x 420mm x 43.6mm 最大尺寸（深度为前面板突出的端口到后面板模块把手的最大距离）：442mm x 453mm x 43.6mm"),
    ("尺寸（宽 x 深 x 高，含包材） [mm]", "550mm x 530mm x 225mm"),
    ("机箱高度 [U]", "1U"),
    ("重量（含包材） [kg]", "11.88kg"),
    ("重量（不含包材） [kg]", "7.75kg"),
    ("处理器规格", "2个CPU，16核/CPU，主频1.85GHz"),
    ("内存", "DDR4 32GB，支持ECC，16GB/CPU"),
    ("NOR Flash规格", "128MB，64MB/CPU"),
    ("NAND Flash规格", "2GB"),
    ("硬盘", "选配，请根据需要从华为公司选购一块2.5英寸SATA硬盘，可热插拔。具体请查看此产品对应的《硬件指南 > 硬件介绍 > 存储介质 > 硬盘》章节中关于HDD和SSD的描述。"),
    ("Console接口类型", "RJ45"),
    ("Eth管理网口类型", "RJ45"),
    ("典型功耗 [W]", "136.1W"),
    ("典型散热值 [BTU/hour]", "464.37BTU/hour"),
    ("最大功耗 [W]", "156W"),
    ("最大散热值 [BTU/hour]", "533.4BTU/hour"),
    ("MTBF [years]", "31.63years"),
    ("MTTR [hours]", "3.79hours"),
    ("可用度", "0.999986"),
    ("供电制式", "AC可插拔"),
    ("电源模块数量", "2"),
    ("电源冗余", "1+1"),
    ("额定输入电压 [V]", "100V～240V，50Hz/60Hz"),
    ("输入电压范围 [V]", "90V～290V，47Hz～63Hz"),
    ("最大输入电流 [A]", "8A/电源模块"),
    ("额定输出功率 [W]", "600W/12V"),
    ("最大输出功率 [W]", "600W/电源模块"),
    ("风扇类型", "可插拔风扇"),
    ("风扇模块数量", "4"),
    ("风扇自动调速", "支持"),
    ("散热方式", "抽风散热"),
    ("气流走向", "前面板进，后面板出"),
    ("风扇冗余", "3+1"),
    ("常温噪声（声功率） [dB(A)]", "≤72dB(A)"),
    ("长期工作环境温度 [°C]", "无机械硬盘：0°C～45°C 带机械硬盘：5°C～40°C"),
    ("存储温度 [°C]", "-40°C～+70°C"),
    ("存储环境", "ETSI EN 300 019-1-1 Class 1.2 说明： 产品有效存储期为一年。 有效存储期指产品在满足上述标准要求的存储环境条件下带包材存放，其质量能满足要求的期限。"),
    ("长期工作环境相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("存储相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("长期工作海拔高度 [m]", "无机械硬盘：0m～5000m 带机械硬盘：0m～3000m"),
    ("存储海拔高度 [m]", "0m～5000m"),
])


def nip_small(part, model):
    return pairs("概述", [
        ("部件编码", part),
        ("型号", model),
    ]) + pairs("接口", [
        ("GE电接口（0～15）", "16个10/100/1000M自适应以太网电接口"),
        ("光电互斥接口（Combo接口，16～23）", "Combo接口是一个逻辑接口，一个Combo接口对应面板上一个电接口和一个光接口"),
        ("10GE光接口（0～1）", "2个10GE以太网光接口，不兼容GE光模块"),
        ("WAN接口（0～1）", "2个10/100/1000M自适应以太网电接口"),
    ]) + pairs("技术指标", [
        ("安装方式", "机架 工作台"),
        ("安装机柜标准", "600mm及以上深度的机柜"),
        ("尺寸（宽 x 深 x 高，不含包材） [mm]", "典型尺寸（深度不包含前后面板突出的结构件的距离）：442mm x 420mm x 43.6mm 最大尺寸（深度为前面板突出的端口到后面板模块把手的最大距离）：442mm x 453mm x 43.6mm"),
        ("尺寸（宽 x 深 x 高，含包材） [mm]", "550mm x 530mm x 220mm"),
        ("机箱高度 [U]", "1U"),
        ("重量（含包材） [kg]", "8.1kg"),
        ("重量（不含包材） [kg]", "5.71kg"),
        ("处理器规格", "1个CPU，4核/CPU，主频1.4GHz"),
        ("内存", "DDR4 4GB，支持ECC"),
        ("NOR Flash规格", "32MB"),
        ("NAND Flash规格", "2GB"),
        ("硬盘", "选配，M.2固态硬盘，可热插拔。具体请查看此产品对应的《硬件指南 > 硬件介绍 > 存储介质 > 硬盘》章节中关于M.2的描述。"),
        ("Console接口类型", "RJ45"),
        ("Eth管理网口类型", "RJ45"),
        ("典型功耗 [W]", "32.4W"),
        ("最大功耗 [W]", "46.4W"),
        ("最大散热值 [BTU/hour]", "158.7BTU/hour"),
        ("MTBF [years]", "45.56years"),
        ("MTTR [hours]", "2hours"),
        ("可用度", "0.999995"),
        ("供电制式", "AC可插拔"),
        ("电源模块数量", "1"),
        ("电源冗余", "支持选购双电源，形成1+1冗余备份。"),
        ("额定输入电压 [V]", "100V～240V，50Hz/60Hz"),
        ("输入电压范围 [V]", "90V～264V，47Hz～63Hz"),
        ("最大输入电流 [A]", "2A/电源模块"),
        ("额定输出功率 [W]", "60W/12V"),
        ("最大输出功率 [W]", "60W/电源模块"),
        ("风扇类型", "可插拔风扇"),
        ("风扇模块数量", "1"),
        ("风扇自动调速", "支持"),
        ("散热方式", "抽风散热"),
        ("气流走向", "前面板进，后面板出"),
        ("常温噪声（声功率） [dB(A)]", "≤55dB(A)"),
        ("长期工作环境温度 [°C]", "0°C～45°C"),
        ("存储温度 [°C]", "-40°C～+70°C"),
        ("存储环境", "ETSI EN 300 019-1-1 Class 1.2 说明： 产品有效存储期为一年。 有效存储期指产品在满足上述标准要求的存储环境条件下带包材存放，其质量能满足要求的期限。"),
        ("长期工作环境相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
        ("存储相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
        ("长期工作海拔高度 [m]", "0m～5000m"),
        ("存储海拔高度 [m]", "0m～5000m"),
    ])


def nip_6550(part, model, prefix):
    return pairs("概述", [
        ("部件编码", part),
        ("型号", model),
    ]) + pairs("接口", [
        ("GE电接口（0～11）", "12个10/100/1000M自适应以太网电接口"),
        ("10GE光接口（0～11）", "12个GE/10GE自适应以太网光接口"),
        ("40GE光接口（0～1）", "2个40GE以太网光接口"),
    ]) + pairs("技术指标", [
        ("安装方式", "机架"),
        ("安装机柜标准", "600mm及以上深度的机柜"),
        ("尺寸（宽 x 深 x 高，不含包材） [mm]", "典型尺寸（深度不包含前后面板突出的结构件的距离）：442mm x 420mm x 43.6mm 最大尺寸（深度为前面板突出的端口到后面板模块把手的最大距离）：442mm x 453mm x 43.6mm"),
        ("尺寸（宽 x 深 x 高，含包材） [mm]", "550mm x 530mm x 215mm"),
        ("机箱高度 [U]", "1U"),
        ("重量（含包材） [kg]", f"{prefix}-AC（{part.split(' / ')[1]}）：10.2kg {prefix}-AC（{part.split(' / ')[2]}）：10.2kg {prefix}-AC（{part.split(' / ')[0]}）：10.9kg"),
        ("重量（不含包材） [kg]", f"{prefix}-AC（{part.split(' / ')[1]}）：7.5kg {prefix}-AC（{part.split(' / ')[2]}）：7.5kg {prefix}-AC（{part.split(' / ')[0]}）：7.9kg"),
        ("处理器规格", "1个CPU，8核/CPU，主频2.3GHz"),
        ("内存", "DDR4 16GB，支持ECC"),
        ("存储", "32GB"),
        ("NOR Flash规格", f"{prefix}-AC（{part.split(' / ')[1]}）：64MB {prefix}-AC（{part.split(' / ')[2]}）：64MB {prefix}-AC（{part.split(' / ')[0]}）：32MB"),
        ("硬盘", "选配，请根据需要从华为公司选购一块2.5英寸SATA硬盘，可热插拔。具体请查看此产品对应的《硬件指南 > 硬件介绍 > 存储介质 > 硬盘》章节中关于HDD和SSD的描述。"),
        ("Console接口类型", "RJ45"),
        ("Eth管理网口类型", "RJ45"),
        ("典型功耗 [W]", "134.34W"),
        ("典型散热值 [BTU/hour]", "458.37BTU/hour"),
        ("最大功耗 [W]", f"{prefix}-AC（{part.split(' / ')[1]}）：171.7W {prefix}-AC（{part.split(' / ')[2]}）：171.7W {prefix}-AC（{part.split(' / ')[0]}）：191W"),
        ("最大散热值 [BTU/hour]", f"{prefix}-AC（{part.split(' / ')[1]}）：585.84BTU/hour {prefix}-AC（{part.split(' / ')[2]}）：585.84BTU/hour {prefix}-AC（{part.split(' / ')[0]}）：651.7BTU/hour"),
        ("MTBF [years]", "29.34years"),
        ("MTTR [hours]", "2hours"),
        ("可用度", "0.999992"),
        ("供电制式", "AC可插拔"),
        ("电源模块数量", "2"),
        ("电源冗余", "1+1"),
        ("额定输入电压 [V]", "100V～240V，50Hz/60Hz"),
        ("输入电压范围 [V]", "90V～290V，47Hz～63Hz"),
        ("最大输入电流 [A]", "9A/电源模块"),
        ("额定输出功率 [W]", "600W/12V"),
        ("最大输出功率 [W]", "600W/电源模块"),
        ("风扇类型", "可插拔风扇"),
        ("风扇模块数量", "3"),
        ("风扇自动调速", "支持"),
        ("散热方式", "抽风散热"),
        ("气流走向", "前面板进，后面板出"),
        ("风扇冗余", "2+1"),
        ("常温噪声（声功率） [dB(A)]", "≤72db(A)"),
        ("长期工作环境温度 [°C]", "无机械硬盘：0°C～45°C 带机械硬盘：5°C～40°C"),
        ("存储温度 [°C]", "-40°C～+70°C"),
        ("存储环境", "ETSI EN 300 019-1-1 Class 1.2 说明： 产品有效存储期为一年。 有效存储期指产品在满足上述标准要求的存储环境条件下带包材存放，其质量能满足要求的期限。"),
        ("长期工作环境相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
        ("存储相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
        ("长期工作海拔高度 [m]", "无机械硬盘：0m～5000m 带机械硬盘：0m～3000m"),
        ("存储海拔高度 [m]", "0m～5000m"),
    ])


NIP6610E = pairs("概述", [
    ("部件编码", "02352CPV / 02352CPV-001"),
    ("型号", "NIP6610E-AC"),
]) + pairs("接口", [
    ("10GE光接口（0～27）", "28个GE/10GE自适应以太网光接口"),
    ("40GE光接口（0～3）", "4个40GE以太网光接口"),
    ("HA（0～1）", "双机热备心跳接口"),
]) + pairs("技术指标", [
    ("安装方式", "机架"),
    ("安装机柜标准", "800mm及以上深度的机柜"),
    ("尺寸（宽 x 深 x 高，不含包材） [mm]", "典型尺寸（深度不包含前后面板突出的结构件的距离）：442mm x 600mm x 43.6mm 最大尺寸（深度为前面板突出的端口到后面板模块把手的最大距离）：442mm x 633mm x 43.6mm"),
    ("尺寸（宽 x 深 x 高，含包材） [mm]", "590mm x 790mm x 225mm"),
    ("机箱高度 [U]", "1U"),
    ("重量（含包材） [kg]", "19.12kg"),
    ("重量（不含包材） [kg]", "14.8kg"),
    ("处理器规格", "2个CPU，8核/CPU，主频2.3GHz"),
    ("内存", "DDR4 32GB，支持ECC，16GB/CPU"),
    ("存储", "32GB"),
    ("NOR Flash规格", "64MB，32MB/CPU"),
    ("硬盘", "选配，请根据需要从华为公司选购一块2.5英寸SATA硬盘，可热插拔。具体请查看此产品对应的《硬件指南 > 硬件介绍 > 存储介质 > 硬盘》章节中关于HDD和SSD的描述。"),
    ("Console接口类型", "RJ45"),
    ("Eth管理网口类型", "RJ45"),
    ("典型功耗 [W]", "346W"),
    ("典型散热值 [BTU/hour]", "1183.04BTU/hour"),
    ("最大功耗 [W]", "488.3W"),
    ("最大散热值 [BTU/hour]", "1669.6BTU/hour"),
    ("MTBF [years]", "25years"),
    ("MTTR [hours]", "2hours"),
    ("可用度", "0.999991"),
    ("供电制式", "AC可插拔"),
    ("电源模块数量", "2"),
    ("电源冗余", "1+1"),
    ("额定输入电压 [V]", "交流：100V AC～130V AC/200V AC～240V AC；50/60Hz 高压直流：240V"),
    ("输入电压范围 [V]", "交流：90V AC～290V AC；47Hz～63Hz"),
    ("最大输入电流 [A]", "11A/电源模块"),
    ("额定输出功率 [W]", "800W（100V AC～130V AC） 1200W（200V AC～240V AC） 1200W（240V DC）"),
    ("最大输出功率 [W]", "800W（100V AC～130V AC）/电源模块 1200W（200V AC～240V AC）/电源模块 1200W（240V DC）/电源模块"),
    ("风扇类型", "可插拔风扇"),
    ("风扇模块数量", "4"),
    ("风扇自动调速", "支持"),
    ("散热方式", "抽风散热"),
    ("气流走向", "前面板进，后面板出"),
    ("风扇冗余", "3+1"),
    ("常温噪声（声功率） [dB(A)]", "≤72dB(A)"),
    ("长期工作环境温度 [°C]", "无机械硬盘：0°C～45°C 带机械硬盘：5°C～40°C"),
    ("存储温度 [°C]", "-40°C～+70°C"),
    ("存储环境", "ETSI EN 300 019-1-1 Class 1.2 说明： 产品有效存储期为一年。 有效存储期指产品在满足上述标准要求的存储环境条件下带包材存放，其质量能满足要求的期限。"),
    ("长期工作环境相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("存储相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("长期工作海拔高度 [m]", "无机械硬盘：0m～5000m 带机械硬盘：0m～3000m"),
    ("存储海拔高度 [m]", "0m～5000m"),
])


def nip_v500(part, cpu, memory, flash, dims, weight, typical, maximum, typical_heat, maximum_heat, ac, max_out, usb, ports, extra=None):
    items = [
        ("Part number", part),
        ("CPU", cpu),
        ("Memory", memory),
        ("Flash", flash),
        ("CF card", "2 GB"),
        ("Hard disk", "Optional hot-swappable 300GB, 600GB or 1200GB 2.5-inch SAS hard disk. The hard disk unit is hot-swappable, but the hard disk combination is not hot-swappable."),
        ("SPUB (the service engine)", "Not supported"),
        ("Dimensions (H^a x W^b x D)", dims),
        ("机箱高度", "1U"),
        ("Weight", weight),
        ("Typical power consumption", typical),
        ("Maximum power consumption", maximum),
        ("Typical heat consumption", typical_heat),
        ("Maximum heat consumption", maximum_heat),
        ("AC model", ac),
        ("Rated input voltage (AC)", "100 V to 240 V, 50 Hz/60 Hz"),
        ("Maximum input voltage (AC)", "90 V to 264 V, 47 Hz to 63 Hz"),
        ("Maximum input current (AC)", "2.5 A" if "2.5A" not in max_out else "2.5A"),
        ("Maximum output power (AC)", max_out),
        ("DC model", "Not supported"),
        ("Fan module", "Built-in fan module, cannot be removed."),
        ("Number of fans", "5"),
        ("Air flow (hot air flow, viewed facing the rear panel)", "Intake on the front and left sides, exhaust on the right side"),
        ("Out-of-band management port", "1 (RJ45)"),
        ("Console port", "1 (RJ45)"),
        ("USB 2.0 port", usb),
        ("Service ports in standard configuration", ports),
        ("Expansion slot", "2×WSIC"),
        ("Types of expansion cards", "8GE-WSIC-8×1GE RJ45 interface card 2XG8GE-WSIC-8×1GE RJ45+2×10GE SFP+ interface card 8GEF-WSIC-8×1GE SFP interface card 4GE-BYPASS-WSIC-2×electrical links Bypass card"),
        ("MTBF (year)", extra[0]),
        ("MTTR (hour)", "1"),
        ("Short-term^d", "Without hard disk: -5°C to 55°C With hard disk(s)^e: 5°C to 40°C"),
        ("Long-term", "Without hard disk: 0°C to 45°C With hard disk(s)^e: 5°C to 40°C"),
        ("Storage ambient temperature", "-40°C to 70°C"),
        ("Operating ambient relative humidity", "Without hard disk: 5% RH to 95% RH, non-condensing With hard disk(s): 5% RH to 90% RH, non-condensing"),
        ("Storage ambient relative humidity", "Without hard disk: 5% RH to 95% RH, non-condensing With hard disk(s): 5% RH to 90% RH, non-condensing"),
        ("Altitude", "Without hard disk: 5,000 m With hard disk(s): 3,000 m"),
    ]
    if extra and len(extra) > 1:
        items.extend(extra[1])
    return pairs("Technical Specifications", items)


NIP6320_F = nip_v500(
    "02350CWA", "Multi-core 1.0 GHz processor", "DDR3 4GB", "16MB",
    "44.4 mm x 442 mm x 421 mm (1.75 in. x 17.4 in. x 16.57 in, 1 U)",
    "Standard: 6 kg Fully configured: 8 kg", "43.4 W", "44.6 W", "148.0 BTU/hour", "152.3 BTU/hour",
    "Supported; 150 W built-in power module (default) and 170 W hotswappable power module (optional)",
    "150 W (default) or 170 W (optional)", "1",
    "2 GE Combo ports 4 10/100/1000M autosensing Ethernet electrical ports",
    ("11.58",),
)
NIP6320_F = [(s, n if n != "Maximum input current (AC)" else n, v if n != "Maximum input current (AC)" else "2.5A") for s, n, v in NIP6320_F]
NIP6330_F = nip_v500(
    "02350CWC", "Multi-core 1.1 GHz processor", "DDR3 4GB", "16MB",
    "44.4 mm x 442 mm x 421 mm (1.75 in. x 17.4 in. x 16.57 in., 1 U)",
    "Standard: 6 kg Fully configured: 8.6 kg", "73.2 W", "74.1 W", "249.8 BTU/hour", "252.8 BTU/hour",
    "Supported. By default, one power module is provided. If two power modules are used and one module fails, you can hot-swap the faulty power module.",
    "170 W", "2",
    "4 GE optical ports 8 10/100/1000M autosensing Ethernet electrical ports",
    ("11.96",),
)
NIP6610_F = nip_v500(
    "02350CVY", "Multi-core 1.0 GHz processor", "DDR3 4 GB", "16 MB",
    "44.4 mm x 442 mm x 421 mm (1.75 in. x 17.4 in. x 16.57 in., 1 U)",
    "Standard: 6 kg Fully configured: 8 kg", "43.4 W", "44.6 W", "148.0 BTU/hour", "152.3 BTU/hour",
    "Supported; 150 W built-in power module (default) and 170 W hotswappable power module (optional)",
    "150 W (default) or 170 W (optional)", "1",
    "2 GE Combo ports 4 10/100/1000M autosensing Ethernet electrical ports",
    ("11.58",),
)
NIP6620_F = nip_v500(
    "02350CWU", "Multi-core 1.1 GHz processor", "DDR3 4 GB", "16 MB",
    "44.4 mm x 442 mm x 421 mm (1.75 in. x 17.4 in. x 16.57 in., 1 U)",
    "Standard: 6 kg Fully configured: 8.6 kg", "73.2 W", "74.1 W", "249.8 BTU/hour", "252.8 BTU/hour",
    "Supported. By default, one power module is provided, but two power modules are supported. If two power modules are used and one module fails, you can hot-swap the faulty power module.",
    "170W", "2",
    "4 GE optical ports 8 10/100/1000M autosensing Ethernet electrical ports",
    ("11.96", [("Maximum output power", "170 W")]),
)
NIP6620_F = [
    (s, n, "2.5A" if n == "Maximum input current (AC)" else ("Not supported." if n == "DC model" else v))
    for s, n, v in NIP6620_F
]


def nip_d_hw(part, cpu, weight, typical, maximum, typical_heat, maximum_heat, ac, max_out, usb, ports, cards, mtbf):
    return pairs("技术指标", [
        ("部件编码", part),
        ("CPU", cpu),
        ("内存", "DDR3 4GB"),
        ("Flash", "16MB"),
        ("CF卡", "2GB"),
        ("硬盘", "选配2.5英寸300GB、600GB或1200GB SAS单硬盘。硬盘单元支持热插拔，硬盘组合不支持热插拔"),
        ("业务引擎板SPUB", "不支持"),
        ("外形尺寸（宽a×深×高b）", "442mm×421mm×44.4mm（1U）"),
        ("机箱高度", "1U"),
        ("重量", weight),
        ("典型功耗", typical),
        ("最大功耗", maximum),
        ("典型热耗", typical_heat),
        ("最大热耗", maximum_heat),
        ("交流机型", ac),
        ("额定输入电压（AC）", "100V～240V，50Hz/60Hz"),
        ("最大输入电压（AC）", "90V～264V，47Hz～63Hz"),
        ("最大输入电流（AC）", "2.5A"),
        ("最大输出功率（AC）", max_out),
        ("直流机型", "不支持"),
        ("风扇", "内置风扇，不可插拔"),
        ("风扇个数", "5个"),
        ("风道（面朝后面板，热风方向）", "前进、左进、右出"),
        ("带外管理口", "1个（RJ45）"),
        ("Console接口", "1个（RJ45）"),
        ("USB 2.0接口", usb),
        ("标配业务接口", ports),
        ("扩展插槽", "2×WSIC"),
        ("扩展卡类型", cards),
        ("MTBF（年）", mtbf),
        ("MTTR（小时）", "1"),
        ("短期d", "无硬盘：-5℃～55℃ 带硬盘e：5℃～40℃"),
        ("长期", "无硬盘：0℃～45℃ 带硬盘e：5℃～40℃"),
        ("存储环境温度", "-40℃～70℃"),
        ("工作环境相对湿度", "无硬盘：5%RH～95%RH，无冷凝 带硬盘：5%RH～90%RH，无冷凝"),
        ("存储环境相对湿度", "无硬盘：5%RH～95%RH，无冷凝 带硬盘：5%RH～90%RH，无冷凝"),
        ("海拔", "无硬盘：5000m 带硬盘：3000m"),
    ])


NIP6320D_F = nip_d_hw(
    "02350CWB", "多核1.0GHz处理器", "裸机：6kg 满配：8kg", "43.4W", "44.6W", "148.0BTU/hour", "152.3BTU/hour",
    "支持，标配单电源（内置150W），不可插拔。选配冗余电源（170W），可热插拔",
    "标配150W，冗余电源170W", "1个",
    "2个千兆光电互斥口 4个10/100/1000M自适应以太网电接口",
    "8GE-WSIC-8×1GE RJ45接口卡 2XG8GE-WSIC-8×1GE RJ45接口+2×10GE SFP+接口卡 8GEF-WSIC-8×1GE SFP接口卡 4GE-BYPASS-WSIC-2×电链路Bypass卡",
    "11.58",
)
NIP6330D_F = nip_d_hw(
    "02350CWT", "多核1.1GHz处理器", "裸机：6kg 满配：8.6kg", "73.2W", "74.1W", "249.8BTU/hour", "252.8BTU/hour",
    "支持，标配单电源，选配双电源，可热插拔",
    "170W", "2个",
    "4个千兆以太网光接口 8个10/100/1000M自适应以太网电接口",
    "8GE-WSIC-8×1GE RJ45接口卡 2XG8GE-WSIC-8×1GE RJ45接口+2×10GE SFP+接口卡 8GEF-WSIC-8×1GE SFP接口卡",
    "11.96",
)


def nip_ips(perf, slots, size, power, extra_ports="", ext=None, power_src=None):
    ports = "4×GE(RJ45) 4×GE(combo)" + ((" " + extra_ports) if extra_ports else "")
    return pairs("NIP2000/5000 技术规格", [
        ("产品性能", perf),
        ("专用管理口", "1×GE(RJ45)"),
        ("固定接口", ports),
        ("扩展槽位", slots),
        ("扩展网络接口", ext),
        ("尺寸（W×D×H）mm", size),
        ("功率", power),
        ("电源", power_src or "AC:100～240V 50/60Hz 支持冗余"),
        ("工作环境", "温度:0~40℃ 湿度:10%～85%不结露"),
        ("MTBF", "12.67 年"),
    ])


def nip_d(perf, ports, slots, ext, power, power_src):
    return pairs("NIP2000D/5000D 技术规格", [
        ("产品性能", perf),
        ("专用管理口", "1×GE(RJ45)"),
        ("固定接口", ports),
        ("扩展槽位", slots),
        ("扩展网络接口", ext),
        ("尺寸（W×D×H）", "442×560×43.6（mm）"),
        ("电源", power_src),
        ("最大功率", power),
        ("工作环境", "温度：0~40℃ 湿度：10%～85% 不结露"),
        ("MTBF", "12.67 年"),
    ])


EXT_2000 = "BYPASS: 4×GE(RJ45) 2Line(LC/UPC) 接口： 8×GE(RJ45)、 8×GE(SFP)"
EXT_5100 = "BYPASS ： 4×GE(RJ45) 2Line(LC/UPC) 接口： 8×GE(RJ45)、 8×GE(SFP) 2×10GE 2×10GE+8GE"
EXT_5500 = "BPASS： 4×GE(RJ45) 2Line(LC/UPC) 接口： 8×GE(RJ45)、 8×GE(SFP) 2×10GE"
FH_FIELDS = pairs("产品规格", [
    ("支持的操作系统", "Windows、Linux、Android"),
    ("文件检测类型", "压缩文件 gz，rar，cab，7zip，tar，bz2，zip；Windows PE exe，dll，sys；Linux可执行文件 Elf, .o, .so；安卓文件 apk；Office类文件 doc，xls，ppt，docx，xlsx，pptx，docm，dotx，dotm， xmsm，xmtx，xltm，xlam， pptm，potx，potm，ppsx，ppsm，ppam；RTF rtf；图片 jpg，jpeg，png，tif，gif，bmp；WPS wps，dt，dps；WEB页面 htm，html，js；Flash swf；JAVA jar，class；PDF pdf；Python py，pyc，pyo；可执行脚本 cmd，bat，vbs，vbe，ruby，ps1，py"),
    ("威胁检测类型", "支持检测包括但不限于恶意广告软件、后门程序、病毒、漏洞利用、灰色软件、蠕虫、间谍软件、木马/僵尸网络、勒索软件、黑客工具、钓鱼等"),
    ("高级威胁检测（等效防火墙吞吐）", "Firehunter 6200: 1.5 Gbps"),
    ("每日文件检测数（动态分析）", "Firehunter 6200: 50000"),
    ("每小时文件检测数（静态分析）", "Firehunter 6200: 50000"),
    ("每小时文件检测数（静态最大性能分析）", "Firehunter 6200: 80000"),
    ("虚拟执行环境数量", "Firehunter 6200: 14"),
    ("ATT&CK", "沙箱高级行为检测，覆盖ATT&CK 12类攻击战术、50+攻击技术，实现攻击链重建与威胁可视化，把孤立行为变为完整攻击图谱。"),
    ("内置AV检测", "沙箱内置AV，除支持上述检测文件类型，还支持检测chm、asp、php、com、elf格式文件"),
    ("报表", "日报、周报、月报，用户订阅周期性报表，发送到指定邮箱"),
    ("告警通知", "高危恶意文件通过短信、邮件进行告警通知"),
    ("系统安全", "支持多租户，支持工作组级分域管理，操作日志管理等"),
    ("开放", "支持检测结果以Syslog方式发送给第三方用户，支持同时向最多10个外部Syslog服务器发送日志，支持第三方用户通过OpenAPI上传文件检测"),
    ("升级", "支持检测引擎和特征库在线升级、离线升级和定时升级"),
    ("运维管理", "备份恢复、全景监控、异常事件、健康检查、数据采集"),
    ("可靠性", "支持分布式集群部署，单节点故障不影响系统运行，集群故障不影响现网业务。"),
    ("数据隐私", "持在配置文件中以加密格式存储密码"),
])
NIP2050D_F = pairs("Hardware Specifications（NIP2000D）", [
    ("Product performance", "Low-end megabit"),
    ("Dedicated management port", "1×GE(RJ45)"),
    ("Fixed interface", "4×GE(RJ45) 4×GE(combo)"),
])

ASG_BASIS = (
    "官网支持页和交付一本通只点名型号，没有打开到该型号硬件规格表。"
    f"经销商联云时代彩页 {LIANYUN} 与九州云联页 {ICT6} 同一栏对不上："
    "ASG5530 尺寸一处写 440mm×263mm×89mm，另一处写 440×300×89；"
    "固定接口一处写 12SFP，另一处表内写 12SPF。"
    "官网没有规格、只靠三方时两份三方同一栏对不上，整条待核。"
)

ROWS = [
    pending("SEC-00796", "ASG5320", ASG_SUPPORT, ASG_BASIS + " 九州云联页接口行点名 ASG5320，联云时代彩页硬件表没有 ASG5320 列。没有并进 ASG5505、ASG5510、ASG5520、ASG5530、ASG5550 或 ASG5610。"),
    pending("SEC-00797", "ASG5505", ASG_5500, ASG_BASIS + " 没有并进 ASG5510，也没有并进上一批待核的 ASG5000、ASG5303、ASG5305、ASG5310。"),
    pending("SEC-00798", "ASG5510", ASG_DOC, ASG_BASIS + " 没有并进 ASG5520。"),
    pending("SEC-00799", "ASG5520", ASG_DOC, ASG_BASIS + " 没有并进 ASG5530。"),
    pending("SEC-00800", "ASG5530", ASG_5500, ASG_BASIS + " 没有并进 ASG5550。"),
    pending("SEC-00801", "ASG5550", ASG_5500, ASG_BASIS + " 没有并进 ASG5610。"),
    pending("SEC-00802", "ASG5610", ASG_SUPPORT, ASG_BASIS),
    pending("SEC-00803", "DAS-TCLOUD-HW-A2500", DAS_VENUE, "官网场馆彩页只点名 DAS-TCLOUD-HW-A2500（转售），没有硬件规格表。价格页硬件栏为空。相近 DAS1500 页不能确认是同一产品。没有并进 DAS-TCLOUD-HW-A4500 或 DAS-TCLOUD-HW-LOG950。"),
    pending("SEC-00804", "DAS-TCLOUD-HW-A4500", DAS_VENUE, "官网场馆彩页只点名 DAS-TCLOUD-HW-A4500（转售），没有硬件规格表。相近页不能确认是同一产品。没有并进 DAS-TCLOUD-HW-A2500 或 DAS-TCLOUD-HW-LOG950。"),
    pending("SEC-00805", "DAS-TCLOUD-HW-LOG950", DAS_VENUE, "官网场馆彩页没有点名 DAS-TCLOUD-HW-LOG950 的硬件表。采购公告不能当三方规格。相近 DAS-LOG 页不能确认是同一产品。没有并进 DAS-TCLOUD-HW-A2500 或 DAS-TCLOUD-HW-A4500。"),
    official("SEC-00806", "FireHunter6200", FH_URL, "华为官网", FH_FIELDS, "官网彩页产品规格表点名 Firehunter 6200。只抄 Firehunter 6200 的吞吐和检测数字。表头写明 Firehunter 6200，Firehunter 6300，Firehunter 6000-C，其后通栏适用于这些型号。官网写法与库内差空格和大小写，没有只差空格或连字符，不改名。没有并进 NFA2000V 或 NIP 型号。", "系列级参数", FH_PDF),
    official("SEC-00807", "IPS6515E", "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069151/a85b6db4", "华为官网", IPS6515E, "官网硬件指南专页写明 IPS6515E。只抄该型号页。没有抄产品页 IPS6309E/IPS6315E/IPS6515E 合并列。页面写了 1U，只写入机箱高度，不改 rack_units。没有并进 IPS6555E 或 IPS6555ED。", "完全匹配"),
    official("SEC-00808", "IPS6555E", "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069151/af52c568", "华为官网", IPS6555E, "官网硬件指南专页写明 IPS6555E。只抄该型号页。没有并进 IPS6555ED。", "完全匹配"),
    official("SEC-00809", "IPS6555ED", "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069152/e075d1ab", "华为官网", IPS6555ED, "官网硬件指南专页写明 IPS6555ED。只抄该型号页。没有并进 IPS6555E。", "完全匹配"),
    pending("SEC-00810", "NFA2000V", NFA_LIST, "官网产品清单本次打开后没有看到 NFA2000V 硬件规格表。博客和论坛不写入。相近 AntiDDoS 页不能确认是同一产品。没有并进 FireHunter6200。"),
    official("SEC-00811", "NIP2050", NIP_URL, "华为官网", nip_ips("低端百兆", "2×FIC", "442×560×43.6", "150W", ext=EXT_2000), "官网速查手册 NIP2000/5000 技术规格表出现 NIP2050 列。只抄该列。工作环境是通栏。没有并进 NIP2050D。", "系列级参数", NIP_PDF),
    official("SEC-00812", "NIP2050D", NLA_D, "华为官网", NIP2050D_F, "官网 NLA 页 Hardware Specifications（NIP2000D）出现 NIP2050D 列。速查手册 D 表第一列表头写成 NIP2050，没有抄那一列。没有并进 NIP2050。", "系列级参数"),
    official("SEC-00813", "NIP2100", NIP_URL, "华为官网", nip_ips("高端百兆", "2×FIC", "442×560×43.6", "150W", ext=EXT_2000), "官网速查手册出现 NIP2100 列。产品性能高端百兆是 NIP2100 与 NIP2130 的通栏。没有并进 NIP2100D。", "系列级参数", NIP_PDF),
    official("SEC-00814", "NIP2100D", NIP_URL, "华为官网", nip_d("高端百兆", "4×GE(RJ45) 4×GE(combo)", "—", "—", "150W", "AC：100～240V 50/60Hz 支持冗余"), "官网速查手册 D 表出现 NIP2100D 列。尺寸和电源是通栏。没有并进 NIP2100。", "系列级参数", NIP_PDF),
    official("SEC-00815", "NIP2130", NIP_URL, "华为官网", nip_ips("高端百兆", "2×FIC", "442×560×43.6", "150W", ext=EXT_2000), "官网速查手册出现 NIP2130 列。没有并进 NIP2130D。", "系列级参数", NIP_PDF),
    official("SEC-00816", "NIP2130D", NIP_URL, "华为官网", nip_d("高端百兆", "4×GE(RJ45) 4×GE(combo)", "—", "—", "150W", "AC：100～240V 50/60Hz 支持冗余"), "官网速查手册 D 表出现 NIP2130D 列。没有并进 NIP2130。", "系列级参数", NIP_PDF),
    official("SEC-00817", "NIP2150", NIP_URL, "华为官网", nip_ips("低端千兆", "3×FIC", "442×415×130.5", "300W", ext=EXT_2000), "官网速查手册出现 NIP2150 列。没有并进 NIP2150D。页面没有写 U，不补机箱高度。", "系列级参数", NIP_PDF),
    official("SEC-00818", "NIP2150D", NIP_URL, "华为官网", nip_d("基础千兆", "4×GE(RJ45) 4×GE(combo)", "—", "—", "150W", "AC：100～240V 50/60Hz 支持冗余"), "官网速查手册 D 表出现 NIP2150D 列。没有并进 NIP2150。", "系列级参数", NIP_PDF),
    official("SEC-00819", "NIP2200", NIP_URL, "华为官网", nip_ips("低端千兆", "3×FIC", "442×415×130.5", "300W", ext=EXT_2000), "官网速查手册出现 NIP2200 列。没有并进 NIP2200D。", "系列级参数", NIP_PDF),
    official("SEC-00820", "NIP2200D", NIP_URL, "华为官网", nip_d("基础千兆", "4×GE(RJ45) 4×GE(combo)", "—", "—", "150W", "AC：100～240V 50/60Hz 支持冗余"), "官网速查手册 D 表出现 NIP2200D 列。没有并进 NIP2200。", "系列级参数", NIP_PDF),
    pending("SEC-00821", "NIP5000I", NIP5000I, "官网 EOS 公告点名 NIP5000I，没有硬件规格。速查手册没有 NIP5000I 列。相近 NIP5000 不能确认是同一产品。"),
    official("SEC-00822", "NIP5100", NIP_URL, "华为官网", nip_ips("中端千兆", "3×FIC", "442×415×130.5", "300W", ext=EXT_5100), "官网速查手册出现 NIP5100 列。没有并进 NIP5100D。", "系列级参数", NIP_PDF),
    official("SEC-00823", "NIP5100D", NIP_URL, "华为官网", nip_d("中端千兆", "4×GE(RJ45) 4×GE(combo)", "3×FIC", "8×GE(RJ45)、8×GE(SFP) 2×10GE，2×10GE+8GE", "300W", "AC：100～240V 50/60Hz DC：-48～-60V 支持冗余"), "官网速查手册 D 表出现 NIP5100D 列。固定接口按打开后的规格图抄 4×GE(RJ45) 4×GE(combo)。没有并进 NIP5100。", "系列级参数", NIP_PDF),
    official("SEC-00824", "NIP5200", NIP_URL, "华为官网", nip_ips("高端千兆", "3×FIC", "442×415×130.5", "300W", ext=EXT_5100), "官网速查手册出现 NIP5200 列。没有并进 NIP5200D。", "系列级参数", NIP_PDF),
    official("SEC-00825", "NIP5200D", NIP_URL, "华为官网", nip_d("高端千兆", "4×GE(RJ45) 4×GE(combo)", "3×FIC", "8×GE(RJ45)、8×GE(SFP) 2×10GE，2×10GE+8GE", "300W", "AC：100～240V 50/60Hz DC：-48～-60V 支持冗余"), "官网速查手册 D 表出现 NIP5200D 列。没有并进 NIP5200。", "系列级参数", NIP_PDF),
    official("SEC-00826", "NIP5500", NIP_URL, "华为官网", nip_ips("万兆", "2×FIC", "442×415×130.5", "300W", "2×10GE(SFP)", EXT_5500, "AC:100～240V 50/60Hz DC：-48～-60V 支持冗余"), "官网速查手册出现 NIP5500 列。电源通栏写明 NIP5500 有交流和直流。没有并进 NIP5500D。", "系列级参数", NIP_PDF),
    official("SEC-00827", "NIP5500D", NIP_URL, "华为官网", nip_d("万兆", "4×GE(RJ45) 4×GE(combo) 2×10GE(SFP)", "2×FIC", "8×GE(RJ45)、8×GE(SFP) 2×10GE", "300W", "AC：100～240V 50/60Hz DC：-48～-60V 支持冗余"), "官网速查手册 D 表出现 NIP5500D 列。没有并进 NIP5500。", "系列级参数", NIP_PDF),
    official("SEC-00828", "NIP6305E", "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069151/f2e5faf5", "华为官网", nip_small("02352CBV", "NIP6305E-AC"), "官网硬件指南专页写明 NIP6305E。没有并进 NIP6310E。", "完全匹配"),
    official("SEC-00829", "NIP6310E", "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069151/8e506487", "华为官网", nip_small("02352CBW", "NIP6310E-AC"), "官网硬件指南专页写明 NIP6310E。没有并进 NIP6305E。", "完全匹配"),
    official("SEC-00830", "NIP6320", NIP6320, "华为官网", NIP6320_F, "官网硬件指南专页写明 NIP6320。页面写了 1 U，只写入机箱高度。没有并进 NIP6320-AC、NIP6320D 或 NIP6320D-AC。", "完全匹配"),
    pending("SEC-00831", "NIP6320-AC", NIP6320, "官网硬件指南写的是 NIP6320，没有写出 NIP6320-AC。页面说明该型号只有交流机型，但库内后缀是独立型号字符串，不能并进 NIP6320。"),
    official("SEC-00832", "NIP6320D", NIP6000D, "华为官网", NIP6320D_F, "官网 NIP6000D 硬件指南机箱章写明 NIP6320D 技术指标。只抄该型号表。没有并进 NIP6320、NIP6320-AC 或 NIP6320D-AC。", "完全匹配"),
    pending("SEC-00833", "NIP6320D-AC", NIP6000D, "官网硬件指南写的是 NIP6320D，没有写出 NIP6320D-AC。没有并进 NIP6320D。"),
    official("SEC-00834", "NIP6330", NIP6330, "华为官网", NIP6330_F, "官网硬件指南专页写明 NIP6330。没有并进 NIP6330-AC、NIP6330D 或 NIP6330D-AC。", "完全匹配"),
    pending("SEC-00835", "NIP6330-AC", NIP6330, "官网硬件指南写的是 NIP6330，没有写出 NIP6330-AC。没有并进 NIP6330。"),
    official("SEC-00836", "NIP6330D", NIP6000D, "华为官网", NIP6330D_F, "官网 NIP6000D 硬件指南机箱章写明 NIP6330D 技术指标。扩展卡类型按该页原文抄，没有补 4GE-BYPASS。没有并进 NIP6330 或 NIP6330D-AC。", "完全匹配"),
    pending("SEC-00837", "NIP6330D-AC", NIP6000D, "官网硬件指南写的是 NIP6330D，没有写出 NIP6330D-AC。没有并进 NIP6330D。"),
    official("SEC-00838", "NIP6510E", "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069151/ab3b3b5b", "华为官网", nip_small("02352CBX", "NIP6510E-AC"), "官网硬件指南专页写明 NIP6510E。没有并进 NIP6550E 或 NIP6550ED。", "完全匹配"),
    official("SEC-00839", "NIP6550E", "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069151/ac329387", "华为官网", nip_6550("02352DAS / 02352DAS-001 / 02352DAS-002", "NIP6550E-AC", "NIP6550E"), "官网硬件指南专页写明 NIP6550E。没有抄产品页 NIP6550E/NIP6550ED 合并列。没有并进 NIP6550ED。", "完全匹配"),
    official("SEC-00840", "NIP6550ED", "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069152/d0c34e14", "华为官网", nip_6550("02352ETN / 02352ETN-001 / 02352ETN-002", "NIP6550ED-AC", "NIP6550ED"), "官网硬件指南专页写明 NIP6550ED。没有并进 NIP6550E。", "完全匹配"),
    official("SEC-00841", "NIP6610", NIP6610, "华为官网", NIP6610_F, "官网硬件指南专页写明 NIP6610。没有并进 NIP6610-AC、NIP6610E 或 NIP6610ED。", "完全匹配"),
    pending("SEC-00842", "NIP6610-AC", NIP6610, "官网硬件指南写的是 NIP6610，没有写出 NIP6610-AC。没有并进 NIP6610。"),
    official("SEC-00843", "NIP6610E", "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069151/b98e94b5", "华为官网", NIP6610E, "官网硬件指南专页写明 NIP6610E。没有并进 NIP6610 或 NIP6610ED。", "完全匹配"),
    pending("SEC-00844", "NIP6610ED", NIP6610ED, "官网产品清单点名 NIP6610ED，但没有打开到该型号硬件规格表。相近 IPS6610ED-K 和 NIP6610E 不能确认是同一产品。没有并进 NIP6610E。"),
    official("SEC-00845", "NIP6620", "https://support.huawei.ru/enterprise/en/doc/EDOC1100059239/b2f761d6/nip6620", "华为官网", NIP6620_F, "官网硬件指南专页写明 NIP6620。没有并进 NIP6610，也没有抄 NIP6620E。", "完全匹配"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    if ids != WANTED:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    expected = {"待核": 18, "完全匹配": 15, "系列级参数": 17}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "ASG5320" or ROWS[-1]["model"] != "NIP6620":
        raise RuntimeError("models")
    for name in (NIP_PDF, FH_PDF):
        pdf = ROOT / "data" / "device_specs" / "pdfs" / name
        if not pdf.is_file() or pdf.read_bytes()[:5] != b"%PDF-":
            raise RuntimeError(name)
    if NIP6320D_F[7][1] != "外形尺寸（宽a×深×高b）":
        raise RuntimeError(NIP6320D_F[7])
    if any(name == "环境参数c" for _, name, _ in NIP6320D_F):
        raise RuntimeError("invented field")
    if any(name == "Maximum output power" for _, name, _ in NIP6620_F) is False:
        raise RuntimeError("NIP6620 extra")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b16_{datetime.now():%Y%m%d_%H%M%S}.dump"
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        ["pg_dump", "-Fc", "-h", engine.url.host or "localhost", "-p", str(engine.url.port or 5432),
         "-U", engine.url.username or "device_inventory_user",
         "-d", engine.url.database or "device_inventory_ai_quote_test", "-f", str(dest)],
        check=True, env=env,
    )
    print("backup", dest)
    return dest


def one(db: Session, standard_id: str) -> SecurityDevice:
    return db.query(SecurityDevice).filter(SecurityDevice.standard_id == standard_id).one()


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47911:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47911, True):
        raise RuntimeError("sequence")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47895).first() is not None:
        raise RuntimeError("47895 filled")
    soc = one(db, "SEC-00686")
    if soc.spec_product_id or soc.model != "SOC6000-X7-5330":
        raise RuntimeError(("SEC-00686", soc.spec_product_id, soc.model))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in GUARD_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError((spec_id, product.field_count, product.model))
    spec_591 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47893).one()
    if VPN_ME_ZOL not in (spec_591.page_url or "") or VPN_ME_SUNING not in (spec_591.page_url or ""):
        raise RuntimeError(("47893 page_url", spec_591.page_url))
    fields_591 = {
        row.field_name: row.field_value
        for row in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47893).all()
    }
    if fields_591.get("接口") != "8个千兆电口+2个千兆光口":
        raise RuntimeError(fields_591)
    if fields_591.get("产品尺寸") != "40*263*44毫米":
        raise RuntimeError(fields_591)
    if fields_591.get("净重量（不含外包装）") != "3.45千克":
        raise RuntimeError(fields_591)
    usg110_fields = {
        row.field_name: row.field_value
        for row in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47898).all()
    }
    if usg110_fields.get("SPI firewall throughput (Mbps)*2") != "1,600":
        raise RuntimeError(usg110_fields)
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47911).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00795")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47912
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-16",
            source="官网",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-23",
            channel_type="官网",
            channel_note=None,
            pdf_filename=row["pdf"],
            field_count=len(row["fields"]),
            remark=row["disposition"],
        )
        db.add(product)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"], 1):
            db.add(DeviceSpecField(
                product_id=product.id, section=section, field_name=name, field_value=value, sort_order=index,
            ))
        item.spec_product_id = product.id
        item.spec_match_method = row["disposition"]
        item.source_url = row["url"]
        item.evidence_file = row["pdf"]
        item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47943, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["new_model"]:
            raise RuntimeError(("model", row["standard_id"], item.model, row["new_model"]))
        if item.manufacturer != row["brand"]:
            raise RuntimeError(("brand", row["standard_id"]))
        if row["fields"]:
            if item.spec_product_id is None:
                raise RuntimeError(("missing spec", row["standard_id"]))
        elif item.spec_product_id:
            raise RuntimeError(("unexpected spec", row["standard_id"], item.spec_product_id))
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00795")).all()
    }
    if after_prior != before_prior:
        raise RuntimeError("prior batches changed")
    soc = one(db, "SEC-00686")
    if soc.spec_product_id:
        raise RuntimeError("SEC-00686 changed")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47895).first() is not None:
        raise RuntimeError("47895 filled after")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    spec_591 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47893).one()
    if VPN_ME_ZOL not in (spec_591.page_url or "") or VPN_ME_SUNING not in (spec_591.page_url or ""):
        raise RuntimeError(("47893 page_url after", spec_591.page_url))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47943:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47943:
        raise RuntimeError("sequence after")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending_ws, third_ws, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["汇总"],
    )
    if detail.cell(751, 2).value != "SEC-00795" or detail.cell(752, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    new_spec_ids = []
    next_id = 47912
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        if written:
            summary_text = "；".join(f"{name} {value}" for _, name, value in row["fields"][:4])
            new_spec_ids.append(next_id)
            next_id += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            row["confidence"], row["source_type"], row["source_name"],
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 752 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["new_model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 174, 1, "第十六批 50 条")
    _put(summary, 175, 1, "窗口 SEC-00796 到 SEC-00845。")
    _put(summary, 176, 1, "完全匹配")
    _put(summary, 176, 2, counts["完全匹配"])
    _put(summary, 177, 1, "系列级参数")
    _put(summary, 177, 2, counts["系列级参数"])
    _put(summary, 178, 1, "三方")
    _put(summary, 178, 2, counts["三方"])
    _put(summary, 179, 1, "仍未找到")
    _put(summary, 179, 2, counts["仍未找到"])
    _put(summary, 180, 1, "待核")
    _put(summary, 180, 2, counts["待核"])
    _put(summary, 181, 1, "并入别名")
    _put(summary, 181, 2, counts["并入别名"])
    _put(summary, 182, 1, "改名")
    _put(summary, 182, 2, counts["写法偏差改名"])
    _put(summary, 183, 1, "新规格号")
    _put(summary, 183, 2, "47912-47943")
    _put(summary, 184, 1, "明细结束行")
    _put(summary, 184, 2, 801)
    if detail.cell(801, 2).value != "SEC-00845" or detail.cell(802, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00844":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_ws.max_row, 2).value != "SEC-00773":
        raise RuntimeError(("third tail", third_ws.cell(third_ws.max_row, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 801, counts, "pending_end", pending_row - 1, "param_end", params.max_row)


def main() -> None:
    check_lists()
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    write_excel()
    print("specs", new_ids)


if __name__ == "__main__":
    main()

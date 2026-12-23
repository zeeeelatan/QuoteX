"""安全库第十七批 50 条补采。窗口 SEC-00846 到 SEC-00901，跳过已有规格的窗口行。"""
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
HUAWEI = "华为/HUAWEI"
ARRAY = "华耀/Array"
HPE = "惠普&慧与/HP&HPE"
HUIXUN = "惠讯/HuiXun"
HM = "慧敏/HM"
MARSTOR = "火星高科/MARSTOR"
UMA_PDF = "Huawei_UMA1000_brochure.pdf"
VSCAN_PDF = "Huawei_VSCAN_brochure.pdf"
ARRAY_PDF = "Array_AG_cn_brochure.pdf"
UMA_URL = (
    "https://e.huawei.com/marketingcloud/pep/asset/20000001/Material/"
    "6c7e54522f0f40858b216d7919062bba/M3T1A590N1132701813410893869/"
    "%E5%8D%8E%E4%B8%BAUMA1000%E7%B3%BB%E5%88%97%E7%BB%9F%E4%B8%80%E8%BF%90%E7%BB%B4%E5%AE%A1%E8%AE%A1%E4%BA%A7%E5%93%81%E8%AF%A6%E7%89%88%E5%BD%A9%E9%A1%B5.pdf"
)
VSCAN_URL = (
    "https://e.huawei.com/marketingcloud/pep/asset/20000001/Material/"
    "4aa44920a25046948875c0c28559bf88/M3T1A590N1143951110186344742/"
    "HUAWEI%20VSCAN%20V200R023C00%20%E6%BC%8F%E6%B4%9E%E6%89%AB%E6%8F%8F%E7%B3%BB%E7%BB%9F%E4%B8%AD%E6%96%87%E7%AE%80%E7%89%88%E5%BD%A9%E9%A1%B5.pdf"
)
ARRAY_URL = "https://www.arraynetworks.com.cn/h-col-156.html"
NIP6620 = "https://support.huawei.ru/enterprise/zh/doc/EDOC1100059241/b2f761d6"
NIP6650 = "https://support.huawei.ru/enterprise/zh/doc/EDOC1100059241/c365c5d8"
NIP6680 = "https://support.huawei.ru/enterprise/zh/doc/EDOC1100059241/94984177"
NIP6860 = "https://support.huawei.ru/enterprise/en/doc/EDOC1100059253/e52fc994/nip6860"
NIP6620E = "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069151/bbc82aec"
NIP6000D = "https://support.huawei.ru/enterprise/zh/doc/EDOC1000147627/26f873fd"
NIP6620ED = "https://support.huawei.ru/enterprise/zh/security/nip6620ed-pid-23156522?offeringId=253655251"
NIP6000ED = "https://support.huawei.ru/enterprise/zh/doc/EDOC1100069152/26f873fd"
ESIGHT = "https://e.huawei.com/en/products/esight"
NSH_CPOOO = "http://www.cpooo.com/products/184196639.html"
NSH_HW24 = "https://huawei24.ru/product/programmnoe-obespechenie-esight-nshspltstd01"
CISCO_350 = "https://www.cisco.com/c/en/us/support/switches/350-series-managed-switches/series.html"
HILLSTONE = "https://www.hillstonenet.com/"
SVN_EOS = "https://support.huawei.cn/enterprise/zh/bulletins-product/ENEWS2000001901"
SVN2230_ZOL = "https://detail.zol.com.cn/vpn_sslvpn/index340791.shtml"
SVN2230_CB = "https://product.chinabyte.com/product/936/936751/param.shtml"
SVN2260_ZOL = "https://net.zol.com.cn/336/3367150.html"
SVN5560_CB = "https://product.chinabyte.com/product/936/936835/param.shtml"
SVN_QIG = "https://www.manualslib.com/manual/1866173/Huawei-Svn2000-Series.html"
SVN5600_DOC = "https://support.huawei.ru/enterprise/zh/doc/EDOC1000057191"
SVN5800_SUPPORT = "https://support.huawei.ru/enterprise/en/security/svn5800-pid-21234779"
SVN5800C_SUPPORT = "https://support.huawei.ru/enterprise/en/security/svn5800-c-pid-21234781"
HPE_N = "https://support.hpe.com/hpesc/public/docDisplay?docId=c04111570&docLocale=en_US"
HPE_S = "https://support.hpe.com/hpesc/public/docDisplay?docId=c04111655&docLocale=en_US"
TP_N = "https://www.trendmicro.com/"
WELLSOON = "http://www.wellsoon.com/"
HUIXUN_CAT = "https://news.21csp.com.cn/c243/201305/59763.html"
SINOGRID = "https://www.sinogrid.com/"
ADC3500_ZOL = "https://detail.zol.com.cn/load_leveling/index1208945.shtml"
ADC6000_ZOL = "https://detail.zol.com.cn/load_leveling/index1208944.shtml"
ADC10000_ZOL = "https://detail.zol.com.cn/load_leveling/index392399.shtml"
MARSTOR_HOME = "http://www.marstor.com/"

WANTED = [
    "SEC-00846", "SEC-00847", "SEC-00848", "SEC-00849", "SEC-00850",
    "SEC-00851", "SEC-00852", "SEC-00853", "SEC-00854", "SEC-00855",
    "SEC-00856", "SEC-00858", "SEC-00859", "SEC-00860", "SEC-00861",
    "SEC-00862", "SEC-00863", "SEC-00864", "SEC-00865", "SEC-00866",
    "SEC-00867", "SEC-00868", "SEC-00869", "SEC-00870", "SEC-00871",
    "SEC-00872", "SEC-00873", "SEC-00874", "SEC-00875", "SEC-00876",
    "SEC-00877", "SEC-00878", "SEC-00880", "SEC-00881", "SEC-00883",
    "SEC-00884", "SEC-00886", "SEC-00889", "SEC-00890", "SEC-00891",
    "SEC-00892", "SEC-00893", "SEC-00894", "SEC-00895", "SEC-00896",
    "SEC-00897", "SEC-00898", "SEC-00899", "SEC-00900", "SEC-00901",
]
SKIPPED = {
    "SEC-00857": 44905,
    "SEC-00879": 37328,
    "SEC-00882": 37329,
    "SEC-00885": 37325,
    "SEC-00887": 37326,
    "SEC-00888": 37327,
}
WRITE_IDS = [
    "SEC-00847", "SEC-00849", "SEC-00851", "SEC-00852", "SEC-00853",
    "SEC-00855", "SEC-00856", "SEC-00858", "SEC-00859",
    "SEC-00866", "SEC-00874", "SEC-00875", "SEC-00876", "SEC-00877",
    "SEC-00878", "SEC-00880", "SEC-00884",
]
NEW_SPEC_IDS = list(range(47944, 47961))


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def third(standard_id, brand, model, url, source_name, fields, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "三方", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": fields, "basis": basis,
        "confidence": "低", "source_type": "三方", "source_name": source_name,
    }


def official(standard_id, brand, model, url, source_name, fields, basis, disposition, pdf=None):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": disposition, "new_model": model, "alias": None,
        "url": url, "pdf": pdf, "fields": fields, "basis": basis,
        "confidence": None, "source_type": "官网", "source_name": source_name,
    }


def rename(standard_id, brand, model, new_model, url, source_name, fields, basis, pdf=None):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "写法偏差改名", "new_model": new_model, "alias": model,
        "url": url, "pdf": pdf, "fields": fields, "basis": basis,
        "confidence": None, "source_type": "官网", "source_name": source_name,
    }


def pairs(section, items):
    return [(section, name, value) for name, value in items]


NIP6620D_F = pairs("技术指标", [
    ("部件编码", "02350CWV"),
    ("CPU", "多核1.1GHz处理器"),
    ("内存", "DDR3 4GB"),
    ("Flash", "16MB"),
    ("CF卡", "2GB"),
    ("硬盘", "选配2.5英寸300GB、600GB或1200GB SAS单硬盘。硬盘单元支持热插拔，硬盘组合不支持热插拔"),
    ("业务引擎板SPUB", "不支持"),
    ("外形尺寸（宽a×深×高b）", "442mm×421mm×44.4mm（1U）"),
    ("机箱高度", "1U"),
    ("重量", "裸机：6kg 满配：8.6kg"),
    ("典型功耗", "73.2W"),
    ("最大功耗", "74.1W"),
    ("典型热耗", "249.8BTU/hour"),
    ("最大热耗", "252.8BTU/hour"),
    ("交流机型", "支持，标配单电源，选配双电源，可热插拔"),
    ("额定输入电压（AC）", "100V～240V，50Hz/60Hz"),
    ("最大输入电压（AC）", "90V～264V，47Hz～63Hz"),
    ("最大输入电流（AC）", "2.5A"),
    ("最大输出功率（AC）", "170W"),
    ("直流机型", "不支持"),
    ("风扇", "内置风扇，不可插拔"),
    ("风扇个数", "5个"),
    ("风道（面朝后面板，热风方向）", "前进、左进、右出"),
    ("带外管理口", "1个（RJ45）"),
    ("Console接口", "1个（RJ45）"),
    ("USB 2.0接口", "2个"),
    ("标配业务接口", "4个千兆以太网光接口 8个10/100/1000M自适应以太网电接口"),
    ("扩展插槽", "2×WSIC"),
    ("扩展卡类型", "8GE-WSIC-8×1GE RJ45接口卡 2XG8GE-WSIC-8×1GE RJ45接口+2×10GE SFP+接口卡 8GEF-WSIC-8×1GE SFP接口卡 4GE-BYPASS-WSIC-2×电链路Bypass卡"),
    ("MTBF（年）", "11.96"),
    ("MTTR（小时）", "1"),
    ("短期d", "无硬盘：-5℃～55℃ 带硬盘e：5℃～40℃"),
    ("长期", "无硬盘：0℃～45℃ 带硬盘e：5℃～40℃"),
    ("存储环境温度", "-40℃～70℃"),
    ("工作环境相对湿度", "无硬盘：5%RH～95%RH，无冷凝 带硬盘：5%RH～90%RH，无冷凝"),
    ("存储环境相对湿度", "无硬盘：5%RH～95%RH，无冷凝 带硬盘：5%RH～90%RH，无冷凝"),
    ("海拔", "无硬盘：5000m 带硬盘：3000m"),
])

NIP6650_F = pairs("技术指标", [
    ("部件编码", "NIP6650-AC：02350CWD NIP6650-DC：02350CWE"),
    ("CPU", "多核1.0GHz处理器"),
    ("内存", "DDR3 8GB"),
    ("Flash", "16MB"),
    ("CF卡", "2GB"),
    ("硬盘", "选配2.5英寸300GB、600GB或1200GB SAS单硬盘。硬盘单元支持热插拔，硬盘组合不支持热插拔"),
    ("业务引擎板SPUB", "不支持"),
    ("外形尺寸（宽a×深×高b）", "442mm×421mm×44.4mm（1U）"),
    ("机箱高度", "1U"),
    ("重量", "裸机：6kg 满配：8.7kg"),
    ("典型功耗", "107.7W"),
    ("最大功耗", "110W"),
    ("典型热耗", "367.6BTU/hour"),
    ("最大热耗", "375.3BTU/hour"),
    ("交流机型", "支持，标配双电源，可热插拔"),
    ("额定输入电压（AC）", "100V～240V，50Hz/60Hz"),
    ("最大输入电压（AC）", "90V～264V，47Hz～63Hz"),
    ("最大输入电流（AC）", "2.5A"),
    ("最大输出功率（AC）", "170W"),
    ("直流机型", "支持，标配双电源，可热插拔"),
    ("额定输入电压（DC）", "-48V～-60V"),
    ("最大输入电压（DC）", "-40V～-72V"),
    ("最大输入电流（DC）", "6A"),
    ("最大输出功率（DC）", "170W"),
    ("风扇", "内置风扇，不可插拔"),
    ("风扇个数", "5个"),
    ("风道（面朝后面板，热风方向）", "前进、左进、右出"),
    ("带外管理口", "1个（RJ45）"),
    ("Console接口", "1个（RJ45）"),
    ("USB 2.0接口", "2个"),
    ("标配业务接口", "4个千兆以太网光接口 8个10/100/1000M自适应以太网电接口"),
    ("扩展插槽", "2×WSIC"),
    ("扩展卡类型", "8GE-WSIC-8×1GE RJ45接口卡 2XG8GE-WSIC-8×1GE RJ45接口+2×10GE SFP+接口卡 8GEF-WSIC-8×1GE SFP接口卡 4GE-BYPASS-WSIC-2×电链路Bypass卡"),
    ("MTBF（年）", "10.08"),
    ("MTTR（小时）", "1"),
    ("短期d", "无硬盘：-5℃～55℃ 带硬盘e：5℃～40℃"),
    ("长期", "无硬盘：0℃～45℃ 带硬盘e：5℃～40℃"),
    ("存储环境温度", "-40℃～70℃"),
    ("工作环境相对湿度", "无硬盘：5%RH～95%RH，无冷凝 带硬盘：5%RH～90%RH，无冷凝"),
    ("存储环境相对湿度", "无硬盘：5%RH～95%RH，无冷凝 带硬盘：5%RH～90%RH，无冷凝"),
    ("海拔", "无硬盘：5000m 带硬盘：3000m"),
])

NIP6650_AC_F = [
    (section, name, "NIP6650-AC：02350CWD" if name == "部件编码" else value)
    for section, name, value in NIP6650_F
    if name not in {"直流机型", "额定输入电压（DC）", "最大输入电压（DC）", "最大输入电流（DC）", "最大输出功率（DC）"}
]

NIP6650D_F = [
    (section, name, "NIP6650-AC：02350CWF NIP6650-DC：02350CWG" if name == "部件编码" else (
        "8GE-WSIC-8×1GE RJ45接口卡 2XG8GE-WSIC-8×1GE RJ45接口+2×10GE SFP+接口卡 8GEF-WSIC-8×1GE SFP接口卡" if name == "扩展卡类型" else value
    ))
    for section, name, value in NIP6650_F
]

NIP6680_F = pairs("技术指标", [
    ("部件编码", "NIP6680-AC：02350CWH NIP6680-DC：02350CWJ"),
    ("CPU", "多核1.2GHz处理器"),
    ("内存", "DDR3 16GB"),
    ("Flash", "64MB"),
    ("CF卡", "2GB"),
    ("硬盘", "选配，请根据需要从华为公司选购一块或两块2.5英寸SAS硬盘（300GB/600GB/1200GB可选），两块相同容量的硬盘支持RAID1备份，可热插拔 说明： NIP6680-AC支持选配300GB、600GB和1200GB三种规格的硬盘， NIP6680-DC仅支持300GB硬盘。"),
    ("业务引擎板SPUB", "支持"),
    ("外形尺寸（宽a×深×高b）", "442mm×470mm×130.5mm（3U）"),
    ("机箱高度", "3U"),
    ("重量", "裸机：20kg 满配：26kg"),
    ("典型功耗", "181.1W"),
    ("最大功耗", "286W"),
    ("典型热耗", "617.9BTU/hour"),
    ("最大热耗", "975.9BTU/hour"),
    ("交流机型", "支持，双电源，可热插拔"),
    ("额定输入电压（AC）", "100V～240V，50Hz/60Hz"),
    ("最大输入电压（AC）", "90V～264V，47Hz～63Hz"),
    ("最大输入电流（AC）", "10A"),
    ("最大输出功率（AC）", "700W"),
    ("直流机型", "支持，双电源，可热插拔"),
    ("额定输入电压（DC）", "-48V～-60V"),
    ("最大输入电压（DC）", "-40V～-72V"),
    ("最大输入电流（DC）", "9.6A"),
    ("最大输出功率（DC）", "350W"),
    ("风扇", "支持，可热插拔"),
    ("风扇个数", "3个"),
    ("风道（面朝后面板，热风方向）", "前进、左进、右出"),
    ("带外管理口", "1个（RJ45）"),
    ("Console接口", "1个（RJ45）或1个（Mini USB）"),
    ("USB 2.0接口", "2个"),
    ("标配业务接口", "8个千兆以太网光接口 16个10/100/1000M自适应以太网电接口 4个万兆以太网光接口"),
    ("扩展插槽", "NIP6680-AC： 5×WSIC NIP6680-DC：2×WSIC（含2XG8GE）或3×WSIC（不含2XG8GE）"),
    ("扩展卡类型", "8GE-WSIC-8×1GE RJ45接口卡 2XG8GE-WSIC-8×1GE RJ45接口+2×10GE SFP+接口卡 8GEF-WSIC-8×1GE SFP接口卡 4GE-BYPASS-WSIC-2×电链路Bypass卡"),
    ("MTBF（年）", "19.18"),
    ("MTTR（小时）", "1"),
    ("短期e", "无硬盘：-5℃～55℃ 带硬盘f：5℃～40℃"),
    ("长期", "无硬盘：0℃～45℃ 带硬盘f：5℃～40℃"),
    ("存储环境温度", "-40℃～70℃"),
    ("工作环境相对湿度", "无硬盘：5%RH～95%RH，无冷凝 带硬盘：5%RH～90%RH，无冷凝"),
    ("存储环境相对湿度", "无硬盘：5%RH～95%RH，无冷凝 带硬盘：5%RH～90%RH，无冷凝"),
    ("海拔", "无硬盘：5000m 带硬盘：3000m"),
])

NIP6680_AC_F = []
for section, name, value in NIP6680_F:
    if name in {"直流机型", "额定输入电压（DC）", "最大输入电压（DC）", "最大输入电流（DC）", "最大输出功率（DC）"}:
        continue
    if name == "部件编码":
        value = "NIP6680-AC：02350CWH"
    elif name == "硬盘":
        value = "选配，请根据需要从华为公司选购一块或两块2.5英寸SAS硬盘（300GB/600GB/1200GB可选），两块相同容量的硬盘支持RAID1备份，可热插拔 说明： NIP6680-AC支持选配300GB、600GB和1200GB三种规格的硬盘"
    elif name == "扩展插槽":
        value = "NIP6680-AC： 5×WSIC"
    NIP6680_AC_F.append((section, name, value))

NIP6860_F = pairs("Technical Specifications", [
    ("Part number", "02351BQK"),
    ("Processing unit of the SRU", "Main frequency: 1.5 GHz"),
    ("BootROM capacity of the SRU", "8 MB"),
    ("SDRAM capacity of the SRU", "4 GB"),
    ("NVRAM capacity of the SRU", "4 MB"),
    ("Flash capacity of the SRU", "32 MB"),
    ("CF card", "2 x 2 GB"),
    ("Number of slots SRU", "2 (slots 9 and 10)"),
    ("Number of slots SFU", "1 (slot 11)"),
    ("Number of slots LPU/SPU", "8 (slots 1 to 8)"),
    ("Dimensions (Ha x Wb x D)", "620 mm x 442 mm x 650 mm (24.41 in. x 17.4 in. x 25.59 in., 14 U). The depth is 770 mm covering the dust filter and cable rack."),
    ("机箱高度", "14 U"),
    ("Installation position", "N68E cabinet or a standard 19-inch cabinet"),
    ("Weight Empty chassis", "43.2 kg"),
    ("Weight Full configuration (maximum)", "112.9 kg"),
    ("Power supply mode DC", "4 hot-swappable PEMs"),
    ("Power supply mode AC", "4 PEMs+1 external AC power chassis"),
    ("Rated input voltage range DC", "-48 V DC to -60 V DC"),
    ("Rated input voltage range AC", "220 V rated voltage: 200 V AC to 240 V AC, 50/60 Hz 110 V rated voltage: 100 V AC to 120 V AC, 50/60 Hz"),
    ("Maximum input voltage range DC", "-72 V DC to -38 V DC"),
    ("Maximum input voltage range AC", "220 V rated voltage: 175 V AC to 264 V AC, 47 Hz to 63 Hz 110 V rated voltage: 90 V AC to 175 V AC, 47 Hz to 63 Hz (The output power reduces to half of the maximum output when the input voltage is in the range of 90 V AC to 175 V AC.)"),
    ("Typical power (Four LPUF-240s and four SPUs are configured.) DC", "3760 W"),
    ("Typical power (Four LPUF-240s and four SPUs are configured.) AC", "4000 W"),
    ("Maximum power (Four LPUF-240s, and four SPUs are configured.) DC", "4919W"),
    ("Maximum power (Four LPUF-240s, and four SPUs are configured.) AC", "5209W"),
    ("Fan module", "2 hot-swappable fan modules, each with one fan"),
    ("Air flow", "Front-to-back airflow"),
    ("Air filter", "1 air filter in the air intake vent of the air channel"),
    ("MTBF (year)", "25"),
    ("MTTR (hour)", "0.5"),
    ("Ambient temperature Long-term", "0°C to 45°C"),
    ("Ambient temperature Short-term", "-5°C to 50°C"),
    ("Storage temperature", "-40°C to 70°C"),
    ("Ambient relative humidity Long-term", "5% RH to 85% RH, no coagulation"),
    ("Ambient relative humidity Short-term", "5% RH to 95% RH, no coagulation"),
    ("Storage relative humidity", "0% RH to 95% RH"),
    ("Long-term altitude", "Lower than 3000 m"),
    ("Storage altitude", "Lower than 5000 m"),
])

NIP6620E_F = pairs("概述", [
    ("部件编码", "02352CPP / 02352CPP-001 / 02352EVT / 02352EVT-001"),
    ("型号", "NIP6620E-AC / NIP6620E-DC"),
]) + pairs("接口", [
    ("10GE光接口（0～19）", "20个GE/10GE自适应以太网光接口"),
    ("40GE光接口（0～3）", "4个40GE以太网光接口"),
    ("HA（0～1）", "双机热备心跳接口"),
    ("100GE光接口（0～1）", "2个100GE以太网光接口"),
]) + pairs("技术指标", [
    ("安装方式", "机架"),
    ("安装机柜标准", "800mm及以上深度的机柜"),
    ("尺寸（宽 x 深 x 高，不含包材） [mm]", "典型尺寸（深度不包含前后面板突出的结构件的距离）：442mm x 600mm x 43.6mm 最大尺寸（深度为前面板突出的端口到后面板模块把手的最大距离）：442mm x 633mm x 43.6mm"),
    ("尺寸（宽 x 深 x 高，含包材） [mm]", "590mm x 790mm x 225mm"),
    ("机箱高度 [U]", "1U"),
    ("重量（含包材） [kg]", "17.6kg"),
    ("重量（不含包材） [kg]", "12kg"),
    ("处理器规格", "2个CPU，14核/CPU，主频1.9GHz"),
    ("内存", "DDR4 64GB，支持ECC，32GB/CPU"),
    ("存储", "32GB"),
    ("NOR Flash规格", "64MB，32MB/CPU"),
    ("硬盘", "选配，请根据需要从华为公司选购一块2.5英寸SATA硬盘，可热插拔。具体请查看此产品对应的《硬件指南 > 硬件介绍 > 存储介质 > 硬盘》章节中关于HDD和SSD的描述。"),
    ("Console接口类型", "RJ45"),
    ("Eth管理网口类型", "RJ45"),
    ("典型功耗 [W]", "NIP6620E-AC（02352CPP-001）：382.9W NIP6620E-AC（02352CPP）：382.9W NIP6620E-DC（02352EVT-001）：381.5W NIP6620E-DC（02352EVT）：381.5W"),
    ("典型散热值 [BTU/hour]", "NIP6620E-AC（02352CPP-001）：1309.21BTU/hour NIP6620E-AC（02352CPP）：1309.21BTU/hour NIP6620E-DC（02352EVT-001）：1304.44BTU/hour NIP6620E-DC（02352EVT）：1304.44BTU/hour"),
    ("最大功耗 [W]", "NIP6620E-AC（02352CPP-001）：566W NIP6620E-AC（02352CPP）：566W NIP6620E-DC（02352EVT-001）：569.6W NIP6620E-DC（02352EVT）：569.6W"),
    ("最大散热值 [BTU/hour]", "NIP6620E-AC（02352CPP-001）：1935.27BTU/hour NIP6620E-AC（02352CPP）：1935.27BTU/hour NIP6620E-DC（02352EVT-001）：1947.6BTU/hour NIP6620E-DC（02352EVT）：1947.6BTU/hour"),
    ("MTBF [years]", "25years"),
    ("MTTR [hours]", "2hours"),
    ("可用度", "0.999991"),
    ("供电制式", "NIP6620E-AC（02352CPP-001）：AC可插拔 NIP6620E-AC（02352CPP）：AC可插拔 NIP6620E-DC（02352EVT-001）：DC可插拔 NIP6620E-DC（02352EVT）：DC可插拔"),
    ("电源模块数量", "2"),
    ("电源冗余", "1+1"),
    ("额定输入电压 [V]", "NIP6620E-AC（02352CPP-001）： 交流：100V AC～130V AC/200V AC～240V AC；50/60Hz 高压直流：240V NIP6620E-AC（02352CPP）： 交流：100V AC～130V AC/200V AC～240V AC；50/60Hz 高压直流：240V NIP6620E-DC（02352EVT-001）：-48V～-60V NIP6620E-DC（02352EVT）：-48V～-60V"),
    ("输入电压范围 [V]", "NIP6620E-AC（02352CPP-001）：交流：90V AC～290V AC；47Hz～63Hz NIP6620E-AC（02352CPP）：交流：90V AC～290V AC；47Hz～63Hz NIP6620E-DC（02352EVT-001）：-38.4V～-72V NIP6620E-DC（02352EVT）：-38.4V～-72V"),
    ("最大输入电流 [A]", "NIP6620E-AC（02352CPP-001）：11A/电源模块 NIP6620E-AC（02352CPP）：11A/电源模块 NIP6620E-DC（02352EVT-001）：38A/电源模块 NIP6620E-DC（02352EVT）：38A/电源模块"),
    ("额定输出功率 [W]", "NIP6620E-AC（02352CPP-001）： 800W（100V AC～130V AC） 1200W（200V AC～240V AC） 1200W（240V DC） NIP6620E-AC（02352CPP）： 800W（100V AC～130V AC） 1200W（200V AC～240V AC） 1200W（240V DC） NIP6620E-DC（02352EVT-001）：1200W/12V NIP6620E-DC（02352EVT）：1200W/12V"),
    ("最大输出功率 [W]", "NIP6620E-AC（02352CPP-001）： 800W（100V AC～130V AC）/电源模块 1200W（200V AC～240V AC）/电源模块 1200W（240V DC）/电源模块 NIP6620E-AC（02352CPP）： 800W（100V AC～130V AC）/电源模块 1200W（200V AC～240V AC）/电源模块 1200W（240V DC）/电源模块 NIP6620E-DC（02352EVT-001）：1200W/电源模块 NIP6620E-DC（02352EVT）：1200W/电源模块"),
    ("风扇类型", "可插拔风扇"),
    ("风扇模块数量", "5"),
    ("风扇自动调速", "支持"),
    ("散热方式", "抽风散热"),
    ("气流走向", "前面板进，后面板出"),
    ("风扇冗余", "4+1"),
    ("常温噪声（声功率） [dB(A)]", "≤72dB(A)"),
    ("长期工作环境温度 [°C]", "无机械硬盘：0°C～45°C 带机械硬盘：5°C～40°C"),
    ("存储温度 [°C]", "-40°C～+70°C"),
    ("存储环境", "ETSI EN 300 019-1-1 Class 1.2 说明： 产品有效存储期为一年。 有效存储期指产品在满足上述标准要求的存储环境条件下带包材存放，其质量能满足要求的期限。"),
    ("长期工作环境相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("存储相对湿度 [RH]", "5%RH～95%RH，无冷凝"),
    ("长期工作海拔高度 [m]", "无机械硬盘：0m～5000m 带机械硬盘：0m～3000m"),
    ("存储海拔高度 [m]", "0m～5000m"),
])

UMA_HW = [
    ("固定端口", "4*GE电口，2*10GE光口（不含光模块）"),
    ("产品形态", "2U"),
    ("机箱高度", "2U"),
    ("尺寸（W×D×H）", "447mm×748mm×86.1mm"),
    ("重量（净重）", "25.1kg"),
    ("冗余电源", "标配1+1冗余电源"),
    ("最大功率", "550W"),
    ("电源AC", "100～240V，50～60Hz"),
    ("工作环境", "温度5～40℃（41～104°F） 湿度20～90%RH"),
]
UMA_FUNC = [
    ("可管理设备类型", "路由器，交换机，防火墙，Windows/Linux/Unix服务器等（支持多个主流厂家设备类型）"),
    ("可管理应用类型", "UMA主机默认支持字符型应用、图形终端应用、文件传输应用和数据库型应用等 应用发布中心支持Web应用、数据库应用、远程图形控制应用、KVM应用等 支持某些私有运维系统，如华为U2000网管等"),
    ("用户管理", "预定义角色：超级管理员（super用户）、管理员、普通用户、审计员等多种角色 自定义角色"),
    ("认证管理", "本地认证、RADIUS认证、AD域认证、LDAP域认证、证书认证等 多种双因素认证"),
    ("设备管理", "支持设备、设备组管理、设备账号管理 账号密码支持单次修改、定期修改、自动生成和发送等"),
    ("授权管理", "以设备IP、协议类型、账号密码三元组为单位，对用户授权 不同的运维人员，只能看到自己有权限管理的设备 支持设备组、用户组维度授权"),
    ("安全审计", "支持命令行操作、图形视频、键盘命令、操作日志回放等 支持对图形操作进行文本摘要处理，智能识别操作信息 可定义高危命令策略，并自动识别与阻断 支持实时监控与切断"),
    ("部署模式", "旁挂部署架构，不改变原有网络结构 支持单机、双机、集群部署"),
]


def uma_hw(customer, managed):
    return pairs("产品规格", [("面向客户", customer)] + UMA_HW + [("可管理的设备数量", managed)] + UMA_FUNC)


UMA1500V_F = pairs("产品规格", [
    ("面向客户", "云数据中心等虚拟化场景"),
    ("固定端口", "虚拟化系统（镜像）"),
    ("产品形态", "虚拟化系统（镜像）"),
    ("尺寸（W×D×H）", "虚拟化系统（镜像）"),
    ("重量（净重）", "虚拟化系统（镜像）"),
    ("冗余电源", "虚拟化系统（镜像）"),
    ("最大功率", "虚拟化系统（镜像）"),
    ("电源AC", "虚拟化系统（镜像）"),
    ("工作环境", "虚拟化系统（镜像）"),
    ("可管理的设备数量", "300/600/800视license确定"),
] + UMA_FUNC)


def vscan(ports, form, size, weight, power, max_power):
    return pairs("硬件规格", [
        ("固定接口", ports),
        ("产品形态", form),
        ("机箱高度", form),
        ("尺寸(W×D×H）", size),
        ("净重", weight),
        ("冗余电源", power),
        ("最大功率", max_power),
    ])


def array_fields(users, sites):
    return pairs("产品规格", [
        ("最大并发用户数", users),
        ("最大虚拟站点数", sites),
        ("SSL处理", "支持"),
        ("压缩", "支持"),
        ("集群", "主/主和主/备"),
        ("设备机架单位", "1U"),
        ("机箱高度", "1U"),
        ("工作电源", "双电源：100-240VAC,4-8A,50-60Hz"),
        ("尺寸", "435mm(W)×537mm(D)×44.5mm(H)"),
        ("重量", "8.35公斤（18.4磅）"),
        ("标准", "10/100/1000 Base-TX(GbE), 1G SFP, 10GbE, 10G SFP+, IP, SSH, HTTP 1.0/1.1, SSL, SNMP, RS232"),
        ("工作环境", "工作温度：0~45°C；湿度：0%~90%；无冷凝"),
        ("法规遵从", "ICES-003, EN 55024, CISPR 22, AS/NZS 3548, FCC, 47FR part 15 Class A, VCCI-A"),
        ("安全", "CSA, C/US, CE, IEC 60950-1, UL/CSA 60950-1, EN 60950-1"),
    ])


NSH_F = pairs("订货信息", [
    ("部件编码", "88032VEW"),
    ("型号", "NSHSPLTSTD01"),
    ("描述", "eSight 平台-标准版"),
])
SVN5560_F = pairs("参数", [
    ("产品型号", "SVN5560"),
    ("设备类型", "安全接入网关"),
    ("接口", "4个GE(RJ45)端口 4个GE(combo)端口 1个GE管理口 2个USB接口"),
    ("额定电压（V）", "AC 100-240V，50-60Hz DC -48--60V，支持冗余"),
    ("性能概述", "支持5种VPN接入手段，包括SSL VPN、IPSec VPN、GRE VPN、L2TP VPN、MPLS VPN ；支持Web代理、文件共享、端口转发、网络扩展等；支持访问Web资源、C/S资源、多媒体资源、基于IPv4/IPv6的资源、支持虚拟桌面功能；单臂或双臂部署"),
])

ROWS = [
    pending("SEC-00846", HUAWEI, "NIP6620-AC", NIP6620, "官网硬件指南写的是 NIP6620，没有写出 NIP6620-AC。页面说明该型号只有交流机型，但库内后缀是独立型号字符串，不能并进 NIP6620。"),
    official("SEC-00847", HUAWEI, "NIP6620D", NIP6000D, "华为官网", NIP6620D_F, "官网 NIP6000D 硬件指南机箱章写明 NIP6620D 技术指标。只抄该型号表。没有并进 NIP6620、NIP6620-AC、NIP6620D-AC、NIP6620E 或 NIP6620ED。", "完全匹配"),
    pending("SEC-00848", HUAWEI, "NIP6620D-AC", NIP6000D, "官网硬件指南写的是 NIP6620D，没有写出 NIP6620D-AC。没有并进 NIP6620D。"),
    official("SEC-00849", HUAWEI, "NIP6620E", NIP6620E, "华为官网", NIP6620E_F, "官网硬件指南专页写明 NIP6620E。型号列写的是 NIP6620E-AC / NIP6620E-DC，页面说明这是同一型号的交直流写法，库内型号保持 NIP6620E，不改名。没有并进 NIP6620 或 NIP6620ED。", "完全匹配"),
    pending("SEC-00850", HUAWEI, "NIP6620ED", NIP6620ED, "官网产品页点名 NIP6620ED，但没有打开到该型号硬件规格表。NIP6000ED 硬件指南目录只有 IPS6555ED、IPS6610ED-K 和 NIP6550ED。相近 NIP6620E 不能确认是同一产品。没有并进 NIP6620E。"),
    official("SEC-00851", HUAWEI, "NIP6650", NIP6650, "华为官网", NIP6650_F, "官网硬件指南专页写明 NIP6650。没有并进 NIP6650-AC、NIP6650D 或 NIP6650D-AC。", "完全匹配"),
    official("SEC-00852", HUAWEI, "NIP6650-AC", NIP6650, "华为官网", NIP6650_AC_F, "官网 NIP6650 技术指标表部件编码行写明 NIP6650-AC。只抄交流机型适用行，没有抄直流机型行。没有并进 NIP6650。", "系列级参数"),
    official("SEC-00853", HUAWEI, "NIP6650D", NIP6000D, "华为官网", NIP6650D_F, "官网 NIP6000D 硬件指南机箱章写明 NIP6650D 技术指标。部件编码行原文写成 NIP6650-AC / NIP6650-DC，按该页原文抄。没有并进 NIP6650、NIP6650-AC 或 NIP6650D-AC。", "完全匹配"),
    pending("SEC-00854", HUAWEI, "NIP6650D-AC", NIP6000D, "官网硬件指南写的是 NIP6650D，部件编码行写的是 NIP6650-AC，没有写出 NIP6650D-AC。没有并进 NIP6650D。"),
    official("SEC-00855", HUAWEI, "NIP6680", NIP6680, "华为官网", NIP6680_F, "官网硬件指南专页写明 NIP6680。没有并进 NIP6680-AC。", "完全匹配"),
    official("SEC-00856", HUAWEI, "NIP6680-AC", NIP6680, "华为官网", NIP6680_AC_F, "官网 NIP6680 技术指标表写明 NIP6680-AC。只抄交流机型适用行，扩展插槽和硬盘按 NIP6680-AC 原文抄。没有并进 NIP6680。", "系列级参数"),
    official("SEC-00858", HUAWEI, "NIP6860", NIP6860, "华为官网", NIP6860_F, "官网硬件指南专页写明 NIP6860。没有并进已有规格的 NIP6830。", "完全匹配"),
    third("SEC-00859", HUAWEI, "NSHSPLTSTD01", NSH_CPOOO, "产品网", NSH_F, "官网 eSight 产品页和彩页本次打开后没有写出 NSHSPLTSTD01。经销商页写出 88032VEW、NSHSPLTSTD01 和 eSight 平台-标准版。另一经销商页写出 NSHSPLTSTD01 和 eSight Platform,Standard。两页型号一致。"),
    pending("SEC-00860", HUAWEI, "SG-350", CISCO_350, "库内品牌是华为。打开后的 Cisco 350 系列支持页写的是 SG350 系列交换机，没有写出 SG-350。山石官网首页本次打开后没有写出 SG-350。相近页不能确认是同一华为产品。"),
    pending("SEC-00861", HUAWEI, "SVN2230", SVN2230_ZOL, "官网 EOS 公告点名 SVN2230 已停止服务，没有硬件规格表。ZOL 页写出 SVN2230，输入电压只有 AC 100V-240V。比特网页写出 SVN2230，额定电压含 DC -48--60V。两份三方同一栏对不上，整条待核。"),
    pending("SEC-00862", HUAWEI, "SVN2260", SVN2260_ZOL, "官网 EOS 公告点名 SVN2260 已停止服务，没有硬件规格表。打开后的中关村在线文章点名 SVN2260，并写明与 SVN2230 共用接口和扩展槽位，但这是评测文章，不是经销商、卖场或百科规格页。采购页点名 SVN2260，不能当三方规格。itprice 页本次打开后停在安全验证，没有读到正文。相近 SVN2230 不能确认是同一产品。没有并进 SVN2230。"),
    pending("SEC-00863", HUAWEI, "SVN5530", SVN_EOS, "官网 EOS 公告点名 SVN5530 已停止服务。安装手册点名 SVN5530，但没有该型号硬件规格表。经销商资料把 SVN5530 与 SVN5560 写在同一组参数里，不能确认是 SVN5530 自己的列。没有并进 SVN5530-C1 或 SVN5530-C3。"),
    pending("SEC-00864", HUAWEI, "SVN5530-C1", SVN_QIG, "官网支持页此前没有规格数据。安装手册点名 SVN5530-C1，并写明不带加密卡，但没有硬件规格表。相近 SVN5530 不能确认是同一产品。没有并进 SVN5530。"),
    pending("SEC-00865", HUAWEI, "SVN5530-C3", SVN_QIG, "安装手册点名 SVN5530-C3，并写明支持加密卡，但没有硬件规格表。相近 SVN5530 不能确认是同一产品。没有并进 SVN5530 或 SVN5530-C1。"),
    third("SEC-00866", HUAWEI, "SVN5560", SVN5560_CB, "比特网", SVN5560_F, "官网 EOS 公告点名 SVN5560 已停止服务，没有硬件规格表。打开后的比特网参数页写出 SVN5560 的接口和额定电压。没有并进 SVN5530。"),
    pending("SEC-00867", HUAWEI, "SVN5630", SVN5600_DOC, "官网硬件规格速查表需要下载后查看，本次下载没有拿到 PDF 正文。经销商页写出 SVN5630，但不能代替未打开的官网规格正文。没有并进 SVN5660。"),
    pending("SEC-00868", HUAWEI, "SVN5660", SVN5600_DOC, "官网硬件规格速查表需要下载后查看，本次下载没有拿到 PDF 正文。经销商页有的写成 SVN5660-AC，不能抄到不带后缀的 SVN5660。没有并进 SVN5630。"),
    pending("SEC-00869", HUAWEI, "SVN5800-C", SVN5800C_SUPPORT, "官网支持页本次打开后没有该型号硬件规格表。已打开的 SVN5800 彩页列出 SVN5830、SVN5850、SVN5860、SVN5880，没有 SVN5800-C 列。相近页不能确认是同一产品。"),
    pending("SEC-00870", HUAWEI, "SVN5830", SVN5800_SUPPORT, "官网硬件规格速查表需要下载后查看，本次下载没有拿到 PDF 正文。第三方彩页列出 SVN5830 列，但不能代替未打开的官网规格正文。没有并进 SVN5850、SVN5860 或 SVN5880。"),
    pending("SEC-00871", HUAWEI, "SVN5850", SVN5800_SUPPORT, "官网硬件规格速查表正文未打开。第三方彩页的 SVN5850 列不能代替官网规格。没有并进 SVN5830。"),
    pending("SEC-00872", HUAWEI, "SVN5860", SVN5800_SUPPORT, "官网硬件规格速查表正文未打开。第三方彩页的 SVN5860 列不能代替官网规格。没有并进 SVN5880。"),
    pending("SEC-00873", HUAWEI, "SVN5880", SVN5800_SUPPORT, "官网硬件规格速查表正文未打开。第三方彩页的 SVN5880 列不能代替官网规格。没有并进 SVN5860。"),
    official("SEC-00874", HUAWEI, "UMA1500-V", UMA_URL, "华为官网", UMA1500V_F, "官网彩页规格图出现 UMA1500-V 列。固定端口到工作环境是合并单元格，原文为虚拟化系统（镜像），没有抄 UMA1520E 或 UMA1550E 的硬件行。可管理的设备数量抄该列 300/600/800视license确定。功能特性是三列通栏。", "系列级参数", UMA_PDF),
    official("SEC-00875", HUAWEI, "UMA1520E", UMA_URL, "华为官网", uma_hw("中小型企业", "700/视license确定"), "官网彩页规格图出现 UMA1520E 列。固定端口到工作环境是 UMA1520E 与 UMA1550E 的合并单元格，按打开后的规格图抄。可管理的设备数量抄该列。没有并进 UMA1550E 或 UMA1500-V。", "系列级参数", UMA_PDF),
    official("SEC-00876", HUAWEI, "UMA1550E", UMA_URL, "华为官网", uma_hw("大型企业", "1500/视license确定"), "官网彩页规格图出现 UMA1550E 列。硬件行与 UMA1520E 合并，按打开后的规格图抄。可管理的设备数量抄该列。没有并进 UMA1520E。", "系列级参数", UMA_PDF),
    official("SEC-00877", HUAWEI, "VSCAN1506", VSCAN_URL, "华为官网", vscan("6GE", "1U", "440mm×400mm×44mm", "7.2kg", "-", "250W"), "官网彩页规格图出现 VSCAN1506 列。只抄该列。电源AC 和工作环境在图上是空单元格，没有补写。没有并进 VSCAN1508。", "系列级参数", VSCAN_PDF),
    official("SEC-00878", HUAWEI, "VSCAN1508", VSCAN_URL, "华为官网", vscan("6GE", "2U", "440mm×400mm×88mm", "9.5kg", "标配", "300W"), "官网彩页规格图出现 VSCAN1508 列。只抄该列。电源AC 和工作环境在图上是空单元格，没有补写。没有并进 VSCAN1506。", "系列级参数", VSCAN_PDF),
    rename("SEC-00880", ARRAY, "AG100v5", "AG100 v5", ARRAY_URL, "华耀官网", array_fields("100", "5"), "官网中国彩页规格图列名是 AG100 v5，与库内只差空格。只抄 AG100 v5 列和写明适用于各型号的通栏。没有并进已有规格的 AG1000v5。", ARRAY_PDF),
    pending("SEC-00881", ARRAY, "AG1100", ARRAY_URL, "官网中国彩页规格图列出 AG1100 v5，产品页还写出 AG 1100 GM，没有写出不带后缀的 AG1100。相近页不能确认是同一产品。没有并进 AG1100v5。"),
    pending("SEC-00883", ARRAY, "AG1150", ARRAY_URL, "官网中国彩页规格图列出 AG1150 v5，没有写出不带后缀的 AG1150。相近页不能确认是同一产品。没有并进 AG1150v5。"),
    rename("SEC-00884", ARRAY, "AG1150v5", "AG1150 v5", ARRAY_URL, "华耀官网", array_fields("12,000", "256"), "官网中国彩页规格图列名是 AG1150 v5，与库内只差空格。只抄 AG1150 v5 列和通栏。没有并进 AG1150。", ARRAY_PDF),
    pending("SEC-00886", ARRAY, "AG1500", ARRAY_URL, "官网中国彩页规格图列出 AG1500 v5，没有写出不带后缀的 AG1500。相近页不能确认是同一产品。没有并进已有规格的 AG1500v5。"),
    pending("SEC-00889", HPE, "TIPPINGPOINT IPS", HPE_N, "打开后的官方 QuickSpecs 列出的是具体 IPS 型号，没有把 TIPPINGPOINT IPS 写成一个整机型号。没有并进 S2500N 或 S330。"),
    pending("SEC-00890", HPE, "TIPPINGPOINT S2500N", HPE_N, "官网 HPE QuickSpecs 写的是 HP S2500N。另一份官方硬件指南写的是 TippingPoint 2500N，部件号同为 JC021A。两份官方型号写法不一致，库内字符串 TIPPINGPOINT S2500N 也没有出现在这两份正文里。不改名，不写规格。"),
    pending("SEC-00891", HPE, "TIPPINGPOINT S330", HPE_S, "官网 HPE QuickSpecs 写的是 HP S330，没有写出 TIPPINGPOINT S330。相近页不能按库内字符串确认后改名。没有并进 S2500N。"),
    pending("SEC-00892", HUIXUN, "HX-100", WELLSOON, "惠讯官网本次未能打开正文。打开后的其他厂商 HX-100 页面不能确认是惠讯产品。没有并进 HX-50、HX-200 或 HX-500。"),
    pending("SEC-00893", HUIXUN, "HX-200", WELLSOON, "惠讯官网本次未能打开正文。打开后的其他厂商 HX-200 页面不能确认是惠讯产品。没有并进其他 HX 型号。"),
    pending("SEC-00894", HUIXUN, "HX-50", WELLSOON, "惠讯官网本次未能打开正文。打开后的其他厂商 HX-50 页面不能确认是惠讯产品。没有并进其他 HX 型号。"),
    pending("SEC-00895", HUIXUN, "HX-500", WELLSOON, "惠讯官网本次未能打开正文。打开后的其他厂商 HX-500 页面不能确认是惠讯产品。没有并进其他 HX 型号。"),
    pending("SEC-00896", HUIXUN, "慧讯V2.0", HUIXUN_CAT, "打开后的检测目录写的是慧讯网络视频关了平台软件V2.0，没有写出库内字符串 慧讯V2.0。相近页不能确认是同一产品。没有并进 慧讯V3.0。"),
    pending("SEC-00897", HUIXUN, "慧讯V3.0", HUIXUN_CAT, "打开后的检测目录没有写出 慧讯V3.0。相近的 V2.0 目录项不能确认是同一产品。没有并进 慧讯V2.0。"),
    pending("SEC-00898", HM, "ADC-10000", ADC10000_ZOL, "慧敏官网本次连接关闭，没有打开到官方参数页。ZOL 页写的是 ADC10000，没有写出 ADC-10000。连字符差别只能按官方参数页改名。没有并进 ADC-3500 或 ADC-6000。"),
    pending("SEC-00899", HM, "ADC-3500", ADC3500_ZOL, "慧敏官网本次连接关闭。ZOL 产品页写的是 ADC3500，没有在参数正文写出 ADC-3500。评论里的 ADC-3500 不写入。没有并进其他 ADC 型号。"),
    pending("SEC-00900", HM, "ADC-6000", ADC6000_ZOL, "慧敏官网本次连接关闭。ZOL 页写的是 ADC6000（L）和别名 ADC6000，没有写出 ADC-6000。没有并进其他 ADC 型号。"),
    pending("SEC-00901", MARSTOR, "MSA-BFA-BJ3100", MARSTOR_HOME, "官网首页本次打开后没有写出 MSA-BFA-BJ3100。相近火星舱型号页不能确认是同一产品。"),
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
    expected = {"待核": 33, "完全匹配": 6, "系列级参数": 7, "三方": 2, "写法偏差改名": 2}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "NIP6620-AC" or ROWS[-1]["model"] != "MSA-BFA-BJ3100":
        raise RuntimeError("models")
    for name in (UMA_PDF, VSCAN_PDF, ARRAY_PDF):
        pdf = ROOT / "data" / "device_specs" / "pdfs" / name
        if not pdf.is_file() or pdf.read_bytes()[:5] != b"%PDF-":
            raise RuntimeError(name)
    uma_v = next(row for row in ROWS if row["standard_id"] == "SEC-00874")
    values = {value for _, _, value in uma_v["fields"]}
    if "550W" in values or "447mm×748mm×86.1mm" in values or "25.1kg" in values:
        raise RuntimeError("UMA1500-V copied hardware")
    if "虚拟化系统（镜像）" not in values:
        raise RuntimeError("UMA1500-V missing image cell")
    ac = next(row for row in ROWS if row["standard_id"] == "SEC-00852")
    if any(name.startswith("直流") or "（DC）" in name for _, name, _ in ac["fields"]):
        raise RuntimeError("NIP6650-AC copied DC")
    if any(row["model"] in {"NIP6620", "NIP6650", "NIP6680"} and row["disposition"] != "待核" and row["standard_id"] in {"SEC-00846", "SEC-00852", "SEC-00856"} for row in ROWS):
        raise RuntimeError("merged -AC")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b17_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47943:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47943, True):
        raise RuntimeError("sequence")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(missing)
    soc = one(db, "SEC-00686")
    if soc.spec_product_id:
        raise RuntimeError(("SEC-00686", soc.spec_product_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    before_skip = {
        standard_id: one(db, standard_id).spec_product_id
        for standard_id in SKIPPED
    }
    if before_skip != SKIPPED:
        raise RuntimeError(("skip", before_skip))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47943).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00845")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47944
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official_row = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-17",
            source="官网" if official_row else "三方",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-23",
            channel_type="官网" if official_row else "三方",
            channel_note=None if official_row else "低置信",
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
        if official_row:
            item.source_level = "A"
        if row["disposition"] == "写法偏差改名":
            item.model = row["new_model"]
            item.alias = row["alias"] if not item.alias else f"{item.alias};{row['alias']}"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47960, true)"))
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
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00845")).all()
    }
    if after_prior != before_prior:
        raise RuntimeError("prior batches changed")
    after_skip = {standard_id: one(db, standard_id).spec_product_id for standard_id in SKIPPED}
    if after_skip != SKIPPED:
        raise RuntimeError(("skip after", after_skip))
    soc = one(db, "SEC-00686")
    if soc.spec_product_id:
        raise RuntimeError("SEC-00686 changed")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47960:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47960:
        raise RuntimeError("sequence after")
    renamed_100 = one(db, "SEC-00880")
    renamed_1150 = one(db, "SEC-00884")
    if renamed_100.model != "AG100 v5" or renamed_100.alias != "AG100v5":
        raise RuntimeError(("alias", renamed_100.model, renamed_100.alias))
    if renamed_1150.model != "AG1150 v5" or renamed_1150.alias != "AG1150v5":
        raise RuntimeError(("alias", renamed_1150.model, renamed_1150.alias))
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
    if detail.cell(801, 2).value != "SEC-00845" or detail.cell(802, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    def next_row(ws):
        row = ws.max_row
        while row > 1 and not ws.cell(row, 2).value:
            row -= 1
        return row + 1

    pending_row = next_row(pending_ws)
    param_row = next_row(params)
    third_row = next_row(third_ws)
    new_spec_ids = []
    next_id = 47944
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
            _put(detail, 802 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
        if row["disposition"] == "三方":
            for col, value in enumerate([
                "安全", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"],
            ], 1):
                _put(third_ws, third_row, col, value)
            third_row += 1
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["new_model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 185, 1, "第十七批 50 条")
    _put(summary, 186, 1, "窗口 SEC-00846 到 SEC-00901，跳过已有规格的 SEC-00857、SEC-00879、SEC-00882、SEC-00885、SEC-00887、SEC-00888。")
    _put(summary, 187, 1, "完全匹配")
    _put(summary, 187, 2, counts["完全匹配"])
    _put(summary, 188, 1, "系列级参数")
    _put(summary, 188, 2, counts["系列级参数"])
    _put(summary, 189, 1, "三方")
    _put(summary, 189, 2, counts["三方"])
    _put(summary, 190, 1, "仍未找到")
    _put(summary, 190, 2, counts["仍未找到"])
    _put(summary, 191, 1, "待核")
    _put(summary, 191, 2, counts["待核"])
    _put(summary, 192, 1, "并入别名")
    _put(summary, 192, 2, counts["并入别名"])
    _put(summary, 193, 1, "改名")
    _put(summary, 193, 2, counts["写法偏差改名"])
    _put(summary, 194, 1, "新规格号")
    _put(summary, 194, 2, "47944-47960")
    _put(summary, 195, 1, "明细结束行")
    _put(summary, 195, 2, 851)
    if detail.cell(851, 2).value != "SEC-00901" or detail.cell(852, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00901":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00866":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 851, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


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

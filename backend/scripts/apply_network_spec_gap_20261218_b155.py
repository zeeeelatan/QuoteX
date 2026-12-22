"""追加 NET-12945 到 NET-13013 这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261218-b155"
START = 7619
HW = "华为/HUAWEI"
SD = "信锐/SUNDRAY"
SS = "山水广电/山水广电"
DE = "戴尔&易安信/DELL&EMC"
PA = "松下/Panasonic"
EB = "EB-LINK/EB-LINK"
RC = "瑞斯康达/raisecom"
DP = "迪普/Dptech"
HK = "海康威视/HIKVISION"
MISS = "中关村检索没有打开标题正好是这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
NAC6380 = "https://download.sundray.com.cn/upload/data/nac_6380.pdf"
NAC6380_OLD = "http://download.sundray.com.cn/upload/data/2017010914433330.pdf"
NAC6600 = "https://download.sundray.com.cn/upload/data/nac_6600.pdf"
NAC6600_OLD = "http://download.sundray.com.cn/upload/data/2017010413140710.pdf"
DELL = "https://downloads.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_networking/networking-s5048f-on_deployment-guide_en-us.pdf"
DELL_USERS = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_networking/networking-s5048f-on_Users-Guide_en-us.pdf"
DELL_PDF = "network/dell-s5048f-on-deployment-guide.pdf"
IPA = "http://www.ssdx.com.cn/Products.html"
PANASONIC = "https://docs.connect.panasonic.com/office/products/pbx/products/pbx/kx_ns300/specifications/index.html"
HUAWEI = "https://e.huawei.com/cn/products/switches/campus-switches"

GAPS = [
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788,
]
KEEP = {
    47770: ("T4000", (("机箱高度", "approximately 21.4 U"),)),
    47780: ("T1600", (("机箱高度", "approximately 21.4 U"),)),
    47781: ("ZXWE C510", (("机箱高度", "1U"),)),
    47782: ("S10600X-12-G", (("机箱高度", "18RU"),)),
    47783: ("S6600X-26C-SI", (("端口", "24个1/2.5/10GE SFP Plus端口"),)),
    47784: ("7750 SR-7", (("机箱高度", "8RU"),)),
    47785: ("MX5-T-AC", (("机箱高度", "approximately 2 U"),)),
    47786: ("RC953E-GESTM1", (("端口", "1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)"),)),
    47787: ("NPort 5650-8-DT-T", (("端口", "2个10/100BaseT(X) Ports，8个RS-232/422/485串口"),)),
    47789: ("CE3000-32F-EI", (("端口", "24个100/1000Base-X SFP口，4个SFP+口"),)),
}
HELD_MODELS = (
    "MX10", "MX2008", "MX480", "QFX5700", "NC5200C",
    "R9900-06-S", "R9900-08", "R9900-16",
    "S12600-04-G", "S12600-08-G", "S12600-16-G",
    "SIC-3100", "SI-DAS-M1200", "UNIS S7800XP-48X8C-G",
)
STAY_MISS_MODELS = (
    "MAG2600", "MAG4610", "MAG4611", "MAG6610", "MAG6611",
    "PTX3000BASE", "PTX5000BASE2", "WLA371", "WLA422", "WLA522-WW",
    "WLC2", "WLC200", "WLC2800", "WLC8", "WLC800", "WLC800R",
    "NTC4482", "7048L", "PT9250", "TEWA-766G", "MSG9000",
    "ZXSEC US350", "ZXSEC US515", "ZXSEC US70",
    "ZXR10 T160G", "ZXR10 T40G", "ZXR10 T64G",
    "RS-8902-AC", "RS-8905-AC", "RS-8905-CMP-AC", "RS-8908-AC",
    "ZXR10 8902", "ZXR10 8905", "ZXR10 8908", "ZXR10 8912", "ZXR10 8912E-H",
    "ZXR10 8905E", "ZXR10 8905E-S", "ZXR10 8908E", "ZXR10 8908E-H", "ZXR10 8908E-S", "ZXR10 8912E",
    "ZXR10 C89E-4", "ZXR10 C89E-8", "ZXR10 S600E-12", "ZXR10 S600E-4", "ZXR10 S600E-8",
    "W811N", "W812N V2", "ZXWE C610", "ZXWE C810",
    "ZXWE A2012", "ZXWE A2122", "ZXWE A3122", "ZXWE A4123", "ZXWE A5224", "ZXWE A6123",
    "W202U 3G/4G", "W615 V3", "W615U", "W620U", "W815S", "W821S", "W821U", "W822Ui",
    "W981", "W988", "WE2012", "WE8022", "WG205E", "WG300",
    "AP55GA", "OP51GA", "WB11G", "S5600X-54C-E1", "ADN600", "Hipath 3750", "4000 V5",
    "APV12650", "MP4320",
    "QuidwayR1602", "QuidwayR1603", "QuidwayR1604", "QuidwayR2501", "QuidwayR2501E",
    "QuidwayR2509", "QuidwayR2509E", "QuidwayR2511", "QuidwayR2511E", "QuidwayR2630E",
    "QuidwayR4001", "QuidwayR4001E", "AppDirector 20016 ODS3",
    "Fengine S6000-64F", "Fengine S6000", "AR28-80", "AR28-31", "AR46-80",
    "G703/FE1", "SDW-RB1800", "F-X430046", "TM-OM20G", "H3C WA6520S", "Lucent 7705",
    "SVX8032", "APV8600D", "OSP2200-AA", "7750SR-12", "Array APV8600", "RG-NBC256", "OFP2-100-Q",
)
SKIP = {
    "NET-12943": 38157, "NET-12944": 40170, "NET-12948": 38032,
    "NET-12952": 43387, "NET-12953": 43379, "NET-12954": 43371,
    "NET-12955": 43372, "NET-12956": 43373, "NET-12957": 43374, "NET-12958": 43375,
    "NET-12959": 43405, "NET-12960": 43401, "NET-12961": 43403, "NET-12962": 43399,
    "NET-12963": 43400, "NET-12964": 43398, "NET-12965": 43383,
    "NET-12971": 43394, "NET-12972": 43393, "NET-12973": 43390, "NET-12981": 43407,
}
SKIP_RACK = {
    "NET-12943": 2, "NET-12952": 1, "NET-12953": 1, "NET-12954": 1, "NET-12965": 1,
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, site, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def tall(value):
    return ("外观", "机箱高度", value)


def port(value):
    return ("接口", "端口", value)


ROWS = [
    miss("NET-12945", "S6520", HW, HUAWEI,
         "华为官网这次没有打开标题正好是S6520的规格页。检索到的是S652-E和S6720，没有并进。也没有把新华三S6520系列规格写到这一行。" + MISS),
    review("NET-12946", "NAC-6380", SD, NAC6380,
           "信锐现行彩页型号正好是NAC-6380，写了5个千兆以太网口、2个万兆 SFP+光口，外形尺寸430*400*44.5，功耗<180w。2017彩页型号也正好是NAC-6380，写了6个千兆以太网口、2个万兆 SFP+光口，外形尺寸430*375*44.5，功耗<180w。两份官网文档同一栏对不上，整条待核。Manage、Console、USB、VGA和拓展槽位不是固定口。尺寸没有写U或RU。没有并进NAC-6600。"),
    miss("NET-12947", "IPA6000", SS, IPA,
         "山水光电官网这次打开的是IPA6000-2、IPA6000-8和IPA6000-AB，不是库内整串IPA6000，没有并进。" + MISS),
    review("NET-12949", "NAC-6600", SD, NAC6600,
           "信锐现行彩页型号正好是NAC-6600，写了5个千兆以太网口、4个千兆 SFP 光口，外形尺寸430*600*89，功耗<210，重量12。2017彩页型号也正好是NAC-6600，写了6个千兆以太网口、4个千兆 SFP 光口，外形尺寸430*500*89，功耗<212w，重量15.3。两份官网文档同一栏对不上，整条待核。Manage、Console、USB和拓展槽位不是固定口。尺寸没有写U或RU。没有并进NAC-6380或NAC-6600H。"),
    exact("NET-12950", "S5048F-ON", DE, DELL,
          "forty-eight 25GbE SFP28 ports and six ports of 100GbE，机箱高度 1RU",
          "戴尔部署指南写明The S5048F-ON is a 1RU switch with forty-eight 25GbE SFP28 ports and six ports of 100GbE。用户指南写明The S5048F-ON is a 1-Rack Unit (RU), multilayer switch with 48x25GbE, and 6x100GbE or 72x25GbE ports。72x25GbE是六个100GbE口的分支用法，原生口数仍是48个25GbE和6个100GbE。产品组合指南这一行正好是S5048F-ON，写了48 ports of 25GbE (SFP28) and 6 ports of 100GbE。连字符没有去掉。Console、USB和管理口不是固定口。交换容量没有写入switching_cap_gbps。机箱高度只放进规格正文，空的rack_units没有补。",
          [port("forty-eight 25GbE SFP28 ports and six ports of 100GbE"), tall("1RU")], "Dell", DELL_PDF),
    miss("NET-12951", "KX-NS320", PA, PANASONIC,
         "松下规格页标题是KX-NS300，表头写的是With 1 KX-NS320，不是库内整串KX-NS320的独立规格行。操作手册标题是KX-NS300，正文没有KX-NS320。安装手册和入门手册PDF有打开密码，正文没有抽出。连字符没有去掉。没有把KX-NS300的口数写到这一行。" + MISS),
    miss("NET-12966", "EB-DH16P1E", EB, zol("EB-DH16P1E"),
         "EB-LINK官网产品页标题是英文描述，没有正好是EB-DH16P1E的整串。中关村打开的是EB-LINK EB-DH16P1E，标题不是库内整串，没有采用。没有并进已有规格的EB-DH16P。" + MISS),
    miss("NET-12967", "EB-DH1P", EB, zol("EB-DH1P"),
         "EB-LINK官网这次没有打开标题正好是EB-DH1P的规格页。中关村打开的是EB-LINK EB-DH1P，标题不是库内整串，没有采用。没有并进EB-DH-1P1E、EB-DH2P或已有规格的EB-DH4P。" + MISS),
    miss("NET-12968", "EB-DH-1P1E", EB, zol("EB-DH-1P1E"),
         "EB-LINK官网这次没有打开标题正好是EB-DH-1P1E的规格页。连字符没有去掉。没有并进EB-DH1P或EB-DH2P1E。" + MISS),
    miss("NET-12969", "EB-DH2P", EB, zol("EB-DH2P"),
         "EB-LINK官网这次没有打开标题正好是EB-DH2P的规格页。没有并进EB-DH2P1E或已有规格的EB-DH4P。" + MISS),
    miss("NET-12970", "EB-DH2P1E", EB, zol("EB-DH2P1E"),
         "EB-LINK官网这次没有打开标题正好是EB-DH2P1E的规格页。中关村打开的是EB-LINK EB-DH2P1E，标题不是库内整串，没有采用。没有并进EB-DH2P或已有规格的EB-DH4P1E。" + MISS),
    miss("NET-12974", "EB-DH8P1E", EB, zol("EB-DH8P1E"),
         "EB-LINK官网这次没有打开标题正好是EB-DH8P1E的规格页。没有并进已有规格的EB-DH8P或EB-DH4P1E。" + MISS),
    miss("NET-12975", "EB-DVI-KVM-S1", EB, zol("EB-DVI-KVM-S1"),
         "EB-LINK官网这次没有打开标题正好是EB-DVI-KVM-S1的规格页。没有并进EB-DVI-S1。" + MISS),
    miss("NET-12976", "EB-DVI-S1", EB, zol("EB-DVI-S1"),
         "EB-LINK官网这次没有打开标题正好是EB-DVI-S1的规格页。没有并进EB-DVI-KVM-S1。" + MISS),
    miss("NET-12977", "EB-HD-KVM-S1", EB, zol("EB-HD-KVM-S1"),
         "EB-LINK官网这次没有打开标题正好是EB-HD-KVM-S1的规格页。没有并进EB-HD-S1。" + MISS),
    miss("NET-12978", "EB-HD-S1", EB, zol("EB-HD-S1"),
         "EB-LINK官网这次没有打开标题正好是EB-HD-S1的规格页。没有并进EB-HD-KVM-S1。" + MISS),
    miss("NET-12979", "EB-RS-16V", EB, zol("EB-RS-16V"),
         "EB-LINK官网这次没有打开标题正好是EB-RS-16V的规格页。中关村打开的是EB-LINK EB-RS-16V，标题不是库内整串，没有采用。没有并进EB-RS-16V1D。" + MISS),
    miss("NET-12980", "EB-RS-16V1D", EB, zol("EB-RS-16V1D"),
         "EB-LINK官网这次没有打开标题正好是EB-RS-16V1D的规格页。没有并进EB-RS-16V。" + MISS),
    miss("NET-12982", "EB-RS-1V1D", EB, zol("EB-RS-1V1D"),
         "EB-LINK官网这次没有打开标题正好是EB-RS-1V1D的规格页。没有并进已有规格的EB-RS-1V。" + MISS),
    miss("NET-12983", "EB-RS-2V", EB, zol("EB-RS-2V"),
         "EB-LINK官网这次没有打开标题正好是EB-RS-2V的规格页。没有并进EB-RS-2V1D。" + MISS),
    miss("NET-12984", "EB-RS-2V1D", EB, zol("EB-RS-2V1D"),
         "EB-LINK官网这次没有打开标题正好是EB-RS-2V1D的规格页。没有并进EB-RS-2V。" + MISS),
    miss("NET-12985", "EB-RS-4V", EB, zol("EB-RS-4V"),
         "EB-LINK官网这次没有打开标题正好是EB-RS-4V的规格页。没有并进EB-RS-4V1D。" + MISS),
    miss("NET-12986", "EB-RS-4V1D", EB, zol("EB-RS-4V1D"),
         "EB-LINK官网这次没有打开标题正好是EB-RS-4V1D的规格页。没有并进EB-RS-4V。" + MISS),
    miss("NET-12987", "EB-RS-8V", EB, zol("EB-RS-8V"),
         "EB-LINK官网这次没有打开标题正好是EB-RS-8V的规格页。没有并进EB-RS-8V1D。" + MISS),
    miss("NET-12988", "EB-RS-8V1D", EB, zol("EB-RS-8V1D"),
         "EB-LINK官网这次没有打开标题正好是EB-RS-8V1D的规格页。没有并进EB-RS-8V。" + MISS),
    miss("NET-12989", "EB-VGA-KVM-S1", EB, zol("EB-VGA-KVM-S1"),
         "EB-LINK官网这次没有打开标题正好是EB-VGA-KVM-S1的规格页。没有并进EB-VGA-S1。" + MISS),
    miss("NET-12990", "EB-VGA-S1", EB, zol("EB-VGA-S1"),
         "EB-LINK官网这次没有打开标题正好是EB-VGA-S1的规格页。没有并进EB-VGA-KVM-S1。" + MISS),
    miss("NET-12991", "EB-XLR1ADX-T/R", EB, zol("EB-XLR1ADX-T/R"),
         "EB-LINK官网这次没有打开标题正好是EB-XLR1ADX-T/R的规格页。中关村打开的是EB-LINK EB-XLR1ADX-T/R，标题不是库内整串，没有采用。斜杠没有去掉。没有并进EB-XLR1ASX-T/R或EB-XLR2ADX-T/R。" + MISS),
    miss("NET-12992", "EB-XLR1ASX-T/R", EB, zol("EB-XLR1ASX-T/R"),
         "EB-LINK官网这次没有打开标题正好是EB-XLR1ASX-T/R的规格页。斜杠没有去掉。没有并进EB-XLR1ADX-T/R或EB-XLR2ADX-T/R。" + MISS),
    miss("NET-12993", "EB-XLR2ADX-T/R", EB, zol("EB-XLR2ADX-T/R"),
         "EB-LINK官网这次没有打开标题正好是EB-XLR2ADX-T/R的规格页。斜杠没有去掉。没有并进EB-XLR1ADX-T/R或EB-XLR1ASX-T/R。" + MISS),
    miss("NET-12994", "SPC-MST155", RC, zol("SPC-MST155"),
         "瑞斯康达官网这次没有打开标题正好是SPC-MST155的规格页。中关村打开的是SPACECOM SPC-MST155，品牌和标题都不是库内这一款，没有采用。没有并进SPC-MST155S。" + MISS),
    miss("NET-12995", "SPC-MST155S", RC, zol("SPC-MST155S"),
         "瑞斯康达官网这次没有打开标题正好是SPC-MST155S的规格页。中关村打开的是SPACECOM SPC-MST155S，品牌和标题都不是库内这一款，没有采用。没有并进SPC-MST155。" + MISS),
    miss("NET-12996", "T120B+", RC, zol("T120B+"),
         "瑞斯康达官网这次没有打开标题正好是T120B+的规格页。中关村打开的是SPACECOM T120B+，品牌和标题都不是库内这一款，没有采用。加号没有去掉。没有并进T120M或T480。" + MISS),
    miss("NET-12997", "T120M", RC, zol("T120M"),
         "瑞斯康达官网这次没有打开标题正好是T120M的规格页。没有并进T120B+或T480。" + MISS),
    miss("NET-12998", "T480", RC, zol("T480"),
         "瑞斯康达官网这次没有打开标题正好是T480的规格页。没有并进T120B+或T120M。" + MISS),
    miss("NET-12999", "OC5000VGASR/T", DP, zol("OC5000VGASR/T"),
         "迪普官网这次没有打开标题正好是OC5000VGASR/T的规格页。中关村打开的是DPTECH OC5000VGASR/T，品牌写成东科，标题也不是库内整串，没有采用。斜杠没有去掉。" + MISS),
    miss("NET-13000", "DS-3A016T(R)-M/A/B", HK, zol("DS-3A016T(R)-M/A/B"),
         "海康官网这次没有打开标题正好是DS-3A016T(R)-M/A/B的规格页。中关村打开的是海康威视DS-3A016T(R)-M/A/B，标题不是库内整串，没有采用。括号、斜杠和后缀没有去掉。没有并进DS-3B016T(R)-M/A/B或DS-3C016T(R)-M/A/B。" + MISS),
    miss("NET-13001", "DS-3A01T(R)-A/AU/C/CU", HK, zol("DS-3A01T(R)-A/AU/C/CU"),
         "海康官网这次没有打开标题正好是DS-3A01T(R)-A/AU/C/CU的规格页。中关村打开的是海康威视DS-3A01T(R)-A/AU/C/CU，标题不是库内整串，没有采用。括号、斜杠和后缀没有去掉。没有并进DS-3A04T(R)-A/AU/C/CU或DS-3A18T(R)-A/AU/C/CU。" + MISS),
    miss("NET-13002", "DS-3A04T(R)-A/AU/C/CU", HK, zol("DS-3A04T(R)-A/AU/C/CU"),
         "海康官网这次没有打开标题正好是DS-3A04T(R)-A/AU/C/CU的规格页。括号、斜杠和后缀没有去掉。没有并进DS-3A01T(R)-A/AU/C/CU或DS-3A18T(R)-A/AU/C/CU。" + MISS),
    miss("NET-13003", "DS-3A18T(R)-A/AU/C/CU", HK, zol("DS-3A18T(R)-A/AU/C/CU"),
         "海康官网这次没有打开标题正好是DS-3A18T(R)-A/AU/C/CU的规格页。括号、斜杠和后缀没有去掉。没有并进DS-3A01T(R)-A/AU/C/CU或DS-3A04T(R)-A/AU/C/CU。" + MISS),
    miss("NET-13004", "DS-3B016T(R)-M/A/B", HK, zol("DS-3B016T(R)-M/A/B"),
         "海康官网这次没有打开标题正好是DS-3B016T(R)-M/A/B的规格页。括号、斜杠和后缀没有去掉。没有并进DS-3A016T(R)-M/A/B或DS-3C016T(R)-M/A/B。" + MISS),
    miss("NET-13005", "DS-3C016T(R)-M/A/B", HK, zol("DS-3C016T(R)-M/A/B"),
         "海康官网这次没有打开标题正好是DS-3C016T(R)-M/A/B的规格页。括号、斜杠和后缀没有去掉。没有并进DS-3A016T(R)-M/A/B或DS-3B016T(R)-M/A/B。" + MISS),
    miss("NET-13006", "DS-3C01T(R)-A/AU/C/CU", HK, zol("DS-3C01T(R)-A/AU/C/CU"),
         "海康官网这次没有打开标题正好是DS-3C01T(R)-A/AU/C/CU的规格页。中关村打开的是海康威视DS-3C01T(R)-A/AU/C/CU，标题不是库内整串，没有采用。括号、斜杠和后缀没有去掉。" + MISS),
    miss("NET-13007", "DS-3S01R-AH", HK, zol("DS-3S01R-AH"),
         "海康官网这次没有打开标题正好是DS-3S01R-AH的规格页。没有并进DS-3S01R-AHU或DS-3S01T-AH。" + MISS),
    miss("NET-13008", "DS-3S01R-AHU", HK, zol("DS-3S01R-AHU"),
         "海康官网这次没有打开标题正好是DS-3S01R-AHU的规格页。没有并进DS-3S01R-AH。" + MISS),
    miss("NET-13009", "DS-3S01T-AH", HK, zol("DS-3S01T-AH"),
         "海康官网这次没有打开标题正好是DS-3S01T-AH的规格页。没有并进DS-3S01R-AH。" + MISS),
    miss("NET-13010", "DS-3S11R-AN", HK, zol("DS-3S11R-AN"),
         "海康官网这次没有打开标题正好是DS-3S11R-AN的规格页。没有并进DS-3S11R-ANU或DS-3S11T-AN。" + MISS),
    miss("NET-13011", "DS-3S11R-ANU", HK, zol("DS-3S11R-ANU"),
         "海康官网这次没有打开标题正好是DS-3S11R-ANU的规格页。没有并进DS-3S11R-AN。" + MISS),
    miss("NET-13012", "DS-3S11T-AN", HK, zol("DS-3S11T-AN"),
         "海康官网这次没有打开标题正好是DS-3S11T-AN的规格页。没有并进DS-3S11R-AN。" + MISS),
    miss("NET-13013", "DS-3S12R-MUJ", HK, zol("DS-3S12R-MUJ"),
         "海康官网这次没有打开标题正好是DS-3S12R-MUJ的规格页。后缀没有去掉。" + MISS),
]


ORDER = [
    "NET-12945", "NET-12946", "NET-12947", "NET-12949", "NET-12950", "NET-12951",
    "NET-12966", "NET-12967", "NET-12968", "NET-12969", "NET-12970", "NET-12974",
    "NET-12975", "NET-12976", "NET-12977", "NET-12978", "NET-12979", "NET-12980",
    "NET-12982", "NET-12983", "NET-12984", "NET-12985", "NET-12986", "NET-12987",
    "NET-12988", "NET-12989", "NET-12990", "NET-12991", "NET-12992", "NET-12993",
    "NET-12994", "NET-12995", "NET-12996", "NET-12997", "NET-12998", "NET-12999",
    "NET-13000", "NET-13001", "NET-13002", "NET-13003", "NET-13004", "NET-13005",
    "NET-13006", "NET-13007", "NET-13008", "NET-13009", "NET-13010", "NET-13011",
    "NET-13012", "NET-13013",
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"仍未找到": 47, "待核": 2, "完全匹配": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 2:
        raise RuntimeError("fields")
    if [row["standard_id"] for row in ROWS] != ORDER:
        raise RuntimeError("order")
    if not (ROOT / "data" / "device_specs" / "pdfs" / DELL_PDF).is_file():
        raise RuntimeError(DELL_PDF)
    if not (ROOT / "data" / "device_specs" / "pdfs" / "network" / "dell-s5048f-on-users-guide.pdf").is_file():
        raise RuntimeError("users pdf")


def dump_database() -> None:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason, item.manufacturer,
    )


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47789:
        raise RuntimeError("spec id")
    for spec_id, (model, fields) in KEEP.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in range(47764, 47788):
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    if db.get(DeviceSpecProduct, 47789) is None:
        raise RuntimeError(47789)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5686:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47789, True):
        raise RuntimeError("sequence")
    frozen = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in list(range(47764, 47788)) + [47789]}
    for model in HELD_MODELS + STAY_MISS_MODELS:
        rows = db.query(NetworkDevice).filter(NetworkDevice.model == model, NetworkDevice.is_archived.isnot(True)).all()
        if any(item.spec_product_id for item in rows):
            raise RuntimeError(model)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or item.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
    mapped_in_window = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-12945' AND standard_id <= 'NET-13013' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    rack_before = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    written_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-18",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        written_ids.append(row["standard_id"])
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = row["pdf"]
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if new_ids != [47790]:
        raise RuntimeError(new_ids)
    written = set(written_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_summary != row["summary"] or item.rack_units is not None:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != rack_before:
        raise RuntimeError("racks")
    for spec_id, snapshot in frozen.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5685:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47790, True):
        raise RuntimeError("sequence")
    after_mapped = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-12945' AND standard_id <= 'NET-13013' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    kept = [row for row in after_mapped if row.standard_id not in written]
    if kept != mapped_in_window:
        raise RuntimeError("skip changed")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def last_filled(ws) -> int:
    row = ws.max_row
    while row > 1 and not ws.cell(row, 2).value:
        row -= 1
    return row


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(7618, 2).value != "NET-12942" or detail.cell(7618, 4).value != "OFP2-100-Q" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 585 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9902:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9902, 2).value != "NET-12935" or pending.cell(585, 2).value != "NET-12933":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7614, 7618)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    param_row = last_filled(params)
    pending_row = last_filled(pending)
    third_row = last_filled(third_sheet)
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf"), len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row += 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row += 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row += 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(7618, 2).value != "NET-12942" or detail.cell(7619, 2).value != "NET-12945" or detail.cell(7668, 2).value != "NET-13013" or detail.cell(7669, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 587 or pending.cell(586, 2).value != "NET-12946" or pending.cell(587, 2).value != "NET-12949":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9904 or params.cell(9903, 2).value != "NET-12950" or params.cell(9904, 2).value != "NET-12950":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7668"
    params.auto_filter.ref = "A1:H9904"
    pending.auto_filter.ref = "A1:F587"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 47，待核 2，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 1, 0, 0, 47, 2, 0)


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
    update_excel()
    print("specs", new_ids[0], new_ids[-1])


if __name__ == "__main__":
    main()

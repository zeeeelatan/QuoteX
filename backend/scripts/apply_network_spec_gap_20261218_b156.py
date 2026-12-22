"""追加 NET-13014 到 NET-13083 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b156"
START = 7669
HK = "海康威视/HIKVISION"
HJ = "恒捷通信/HengJie"
RC = "瑞斯康达/raisecom"
BY = "博扬/BOYANG"
MISS = "中关村检索没有打开标题正好是这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
HIK = "https://www.hikvision.com/cn/"
RAISECOM = "https://www.raisecom.com.cn/"
BOYANG = "https://www.szbytx.com.cn/"
A2001C8 = "https://www.zjhjtx.com/products_detail_1/98.html"
A2001C4 = "https://www.zjhjtx.com/products_detail_1/12.html"
A2010C = "https://www.zjhjtx.com/products_detail_1/13.html"
A2010E = "https://www.zjhjtx.com/products_detail_1/14.html"
A2020C = "https://www.zjhjtx.com/products_detail_1/17.html"
A2030 = "https://www.zjhjtx.com/products_detail_1/18.html"
A2040 = "https://www.zjhjtx.com/products_detail_1/19.html"
A2060 = "https://www.zjhjtx.com/products_detail_1/20.html"
GAN111 = "https://www.zjhjtx.com/products_detail_1/30.html"
GAN116 = "https://www.zjhjtx.com/products_detail_1/33.html"
GAN202 = "https://www.zjhjtx.com/products_detail_1/34.html"
GAN226 = "https://www.zjhjtx.com/products_detail_1/38.html"
DVI04 = "https://www.zjhjtx.com/products_detail_1/48.html"
HDMI04 = "https://www.zjhjtx.com/products_detail_1/55.html"
SDI04 = "https://www.zjhjtx.com/products_detail_1/61.html"
GAN117 = "https://www.zjhjtx.com/products_detail_1/66.html"
AF120 = "https://www.zjhjtx.com/products_detail_1/70.html"
ICE04 = "https://www.zjhjtx.com/products_detail_1/79.html"
IAN220 = "https://www.zjhjtx.com/products_detail_1/88.html"
GAN210BX = "https://www.zjhjtx.com/products_detail_1/102.html"
GAN102 = "https://www.zjhjtx.com/products_detail_1/26.html"
A2030_PDF = "network/hengjie-hj-a2030.pdf"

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
    47790: ("S5048F-ON", (("端口", "forty-eight 25GbE SFP28 ports and six ports of 100GbE"), ("机箱高度", "1RU"))),
}
HELD_MODELS = (
    "MX10", "MX2008", "MX480", "QFX5700", "NC5200C",
    "R9900-06-S", "R9900-08", "R9900-16",
    "S12600-04-G", "S12600-08-G", "S12600-16-G",
    "SIC-3100", "SI-DAS-M1200", "UNIS S7800XP-48X8C-G",
    "NAC-6380", "NAC-6600",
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
    "S6520", "IPA6000", "KX-NS320",
    "EB-DH16P1E", "EB-DH1P", "EB-DH-1P1E", "EB-DH2P", "EB-DH2P1E", "EB-DH8P1E",
    "EB-DVI-KVM-S1", "EB-DVI-S1", "EB-HD-KVM-S1", "EB-HD-S1",
    "EB-RS-16V", "EB-RS-16V1D", "EB-RS-1V1D", "EB-RS-2V", "EB-RS-2V1D",
    "EB-RS-4V", "EB-RS-4V1D", "EB-RS-8V", "EB-RS-8V1D",
    "EB-VGA-KVM-S1", "EB-VGA-S1",
    "EB-XLR1ADX-T/R", "EB-XLR1ASX-T/R", "EB-XLR2ADX-T/R",
    "SPC-MST155", "SPC-MST155S", "T120B+", "T120M", "T480", "OC5000VGASR/T",
    "DS-3A016T(R)-M/A/B", "DS-3A01T(R)-A/AU/C/CU", "DS-3A04T(R)-A/AU/C/CU", "DS-3A18T(R)-A/AU/C/CU",
    "DS-3B016T(R)-M/A/B", "DS-3C016T(R)-M/A/B", "DS-3C01T(R)-A/AU/C/CU",
    "DS-3S01R-AH", "DS-3S01R-AHU", "DS-3S01T-AH",
    "DS-3S11R-AN", "DS-3S11R-ANU", "DS-3S11T-AN", "DS-3S12R-MUJ",
)
SKIP = {
    "NET-13057": 43169, "NET-13058": 43388, "NET-13059": 43380, "NET-13060": 43294,
    "NET-13061": 43233, "NET-13062": 43292, "NET-13063": 43260, "NET-13064": 43203,
    "NET-13065": 43302, "NET-13066": 43252, "NET-13067": 43196, "NET-13068": 43189,
    "NET-13069": 43179, "NET-13070": 43171, "NET-13071": 43128, "NET-13072": 43376,
    "NET-13073": 43272, "NET-13074": 43410, "NET-13075": 43298, "NET-13076": 43251,
}
SKIP_RACK = {"NET-13057": 1}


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


ROWS = [
    miss("NET-13014", "DS-3S24R-A", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3S24R-A的规格页。后缀没有去掉。没有并进DS-3S24T-A。" + MISS),
    miss("NET-13015", "DS-3S24T-A", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3S24T-A的规格页。后缀没有去掉。没有并进DS-3S24R-A。" + MISS),
    miss("NET-13016", "DS-3S28R-A", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3S28R-A的规格页。中关村打开的是海康威视DS-3S28R-A，标题不是库内整串，没有采用。后缀没有去掉。没有并进DS-3S28T-A。" + MISS),
    miss("NET-13017", "DS-3S28T-A", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3S28T-A的规格页。后缀没有去掉。没有并进DS-3S28R-A。" + MISS),
    miss("NET-13018", "DS-3V01R-A/1080P", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3V01R-A/1080P的规格页。斜杠和后缀没有去掉。没有并进DS-3V01R-A/720P。" + MISS),
    miss("NET-13019", "DS-3V01R-A/720P", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3V01R-A/720P的规格页。中关村打开的是海康威视DS-3V01R-A/720P，标题不是库内整串，没有采用。斜杠和后缀没有去掉。没有并进DS-3V01R-A/1080P。" + MISS),
    miss("NET-13020", "DS-3V01R-AU/1080P", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3V01R-AU/1080P的规格页。斜杠和后缀没有去掉。没有并进DS-3V01R-AU/720P。" + MISS),
    miss("NET-13021", "DS-3V01R-AU/720P", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3V01R-AU/720P的规格页。斜杠和后缀没有去掉。没有并进DS-3V01R-AU/1080P。" + MISS),
    miss("NET-13022", "DS-3V01T-A/1080P", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3V01T-A/1080P的规格页。中关村打开的是海康威视DS-3V01T-A/1080P，标题不是库内整串，没有采用。斜杠和后缀没有去掉。没有并进DS-3V01T-A/720P。" + MISS),
    miss("NET-13023", "DS-3V01T-A/720P", HK, HIK,
         "海康官网这次没有打开标题正好是DS-3V01T-A/720P的规格页。斜杠和后缀没有去掉。没有并进DS-3V01T-A/1080P。" + MISS),
    miss("NET-13024", "HJ-A2001C", HJ, A2001C8,
         "恒捷官网标题是HJ-A2001C（1~8路）和HJ-A2001C（1~4路），不是库内整串HJ-A2001C，没有采用。电话口是1～8或1～4这种可变范围，没有写成固定口数。没有并进HJ-A2010、HJ-A2010C或HJ-A2010E。" + MISS),
    miss("NET-13025", "HJ-A2010", HJ, zol("HJ-A2010"),
         "恒捷官网这次没有打开标题正好是HJ-A2010的规格页。中关村打开的是恒捷通信HJ-A2010，标题不是库内整串，没有采用。没有并进HJ-A2010C或HJ-A2010E。" + MISS),
    review("NET-13026", "HJ-A2010C", HJ, A2010C,
           "恒捷产品页标题正好是HJ-A2010C，表里写了电话1～32、以太网2、19英寸1U，没有E1行。官网手册这一列正好是HJ-A2010C，写了电话1～32、以太网2、E1 1～4。两份官网文档同一栏对不上，整条待核。没有并进HJ-A2010、HJ-A2010E或HJ-A2020C。"),
    review("NET-13027", "HJ-A2010E", HJ, A2010E,
           "恒捷产品页标题正好是HJ-A2010E，表里写了以太网2(带宽10M/100M)、E1 1～4、电话1～64、19英寸1U。官网手册标题正好是HJ-A2010E，写了以太网1(带宽100M)、E1 4、电话1～64、1U。以太网口数和E1口数对不上，整条待核。没有并进HJ-A2010或HJ-A2010C。"),
    review("NET-13028", "HJ-A2020C", HJ, A2020C,
           "恒捷产品页标题正好是HJ-A2020C，正文写成HJ-A2020E系列，表里写了电话1～128、以太网2、E1 1～4、19英寸2U。官网手册这一列正好是HJ-A2020C，写了电话1～128、以太网2，E1栏是空的，特点写了19英寸1U/2U机箱。机箱高度和E1栏对不上，整条待核。没有并进HJ-A2010C。"),
    exact("NET-13029", "HJ-A2030", HJ, A2030,
          "机箱高度 3U",
          "恒捷产品页标题正好是HJ-A2030，功能特点写了19英寸3U铝型材机箱。官网手册标题正好是HJ-A2030，也写了19英寸3U铝型材机箱。电话1～128、以太网1～2、E1 1～128是可变范围，没有写成固定口数。16个通用业务插槽不是固定口。网管是选配，不是固定口。机箱高度只放进规格正文，空的rack_units没有补。",
          [tall("3U")], "恒捷通信", A2030_PDF),
    review("NET-13030", "HJ-A2040", HJ, A2040,
           "恒捷产品页标题正好是HJ-A2040，写了19英寸4U，板卡表写了E1接入8FXO、光纤接入8FXO。官网手册标题正好是HJ-A2040，写了4U，板卡表写了E1接入16FXO、光纤接入16FXO。两份官网文档同一栏对不上，整条待核。没有只删掉对不上的那一栏再写入。"),
    review("NET-13031", "HJ-A2060", HJ, A2060,
           "恒捷产品页标题正好是HJ-A2060，特点写了可提供1～4个物理隔离以太网接口，表里写了1～2路以太网、电话1～2048 DB25、16个通用业务插槽、19英寸6U。官网手册标题正好是HJ-A2060，表里写了1～2路以太网、电话1～2048 DB37、16/64个通用业务插槽。同一页特点和规格表对不上，两份官网文档同一栏也对不上，整条待核。"),
    miss("NET-13032", "HJ-A2064W", HJ, zol("HJ-A2064W"),
         "恒捷官网这次没有打开标题正好是HJ-A2064W的规格页。中关村打开的是恒捷通信PCM网络传电话设备 HJ-A2064W，标题不是库内整串，没有采用。电话口是可变范围，没有写成固定口数。" + MISS),
    miss("NET-13033", "HJ-ACE02F", HJ, zol("HJ-ACE02F"),
         "恒捷官网这次没有打开标题正好是HJ-ACE02F的规格页。中关村打开的是恒捷通信HJ-ACE02F，标题不是库内整串，没有采用。" + MISS),
    review("NET-13034", "HJ-AF120", HJ, AF120,
           "恒捷产品页标题正好是HJ-AF120，写了E1 4、以太网1～2、19英寸1U。官网手册标题是HJ-A F120/F240/F480，中间有空格，不是库内整串，但配置写了4～16个E1。两份官网文档同一栏对不上，整条待核。没有并进HJ-AF120F4。"),
    miss("NET-13035", "HJ-AF120F4", HJ, zol("HJ-AF120F4"),
         "恒捷官网这次没有打开标题正好是HJ-AF120F4的规格页。中关村打开的是恒捷通信HJ-AF120F4，标题不是库内整串，没有采用。E1口是1～4这种可变范围，没有写成固定口数。没有并进HJ-AF120。" + MISS),
    miss("NET-13036", "HJ-DAV", HJ, zol("HJ-DAV"),
         "恒捷官网这次没有打开标题正好是HJ-DAV的规格页。打开的是HJ-DAV-HDMI01和HJ-DAV-HDMI01D，不是库内整串，没有并进。中关村打开的是恒捷通信HJ-DAV，标题不是库内整串，没有采用。" + MISS),
    miss("NET-13037", "HJ-GAN", HJ, zol("HJ-GAN"),
         "恒捷官网这次没有打开标题正好是HJ-GAN的规格页。没有并进HJ-GAN102、HJ-GAN111、HJ-GAN116、HJ-GAN117、HJ-GAN202、HJ-GAN210BX或HJ-GAN226。" + MISS),
    miss("NET-13038", "HJ-GAN102", HJ, GAN102,
         "恒捷官网打开的是HJ-GAN101/102，不是库内整串HJ-GAN102，没有并进。没有并进HJ-GAN。" + MISS),
    review("NET-13039", "HJ-GAN111", HJ, GAN111,
           "恒捷产品页标题正好是HJ-GAN111，写了19英寸1U，特点写了可提供2个1000M、6个100M和16个E1，表里写了1000M 1～2、100M 1～6、E1 1～16选配、电话8～48。官网手册标题正好是HJ-GAN111，写了100M 1～6、1000M 1～2、E1 1～16、电话1～48，没有写U。电话栏和机箱高度对不上，整条待核。范围口数没有写成固定口数。"),
    review("NET-13040", "HJ-GAN116", HJ, GAN116,
           "恒捷产品页标题正好是HJ-GAN116，写了千兆以太网光端机、19英寸1U，表里写了1000M 1～4、100M 1～6、E1 1～8。官网手册标题正好是HJ-GAN116，概述写成万兆多业务光端机，表里写了100M 1～4、1000M 1～4，没有写U。千兆和万兆、100M范围对不上，整条待核。"),
    miss("NET-13041", "HJ-GAN117", HJ, GAN117,
         "恒捷产品页标题是HJ-GAN117野战光端机，不是库内整串，没有采用。官网手册标题正好是HJ-GAN117，以太网1～4、视频1～2、电话1～16、音频1～2都是可变范围，E1写了1～2路，没有写U或RU。可变范围没有写成固定口数。" + MISS),
    review("NET-13042", "HJ-GAN202", HJ, GAN202,
           "恒捷产品页标题正好是HJ-GAN202，没有写U，特点写了2路1000M、1～8路100M、4～8路E1，表里写了1000M 1～2、100M 1～8、E1 8～32、电话8～30、视频16。官网手册标题正好是HJ-GAN202，写了采用2U高度的标准机箱，表里写了100M 1～8、1000M 1～2、E1 1～32、电话1～32、视频1～16。两份官网文档同一栏对不上，整条待核。"),
    miss("NET-13043", "HJ-GAN210BX", HJ, GAN210BX,
         "恒捷官网标题是HJ-GAN210BX 便携式通信设备，不是库内整串，没有采用。没有并进HJ-GAN。" + MISS),
    review("NET-13044", "HJ-GAN226", HJ, GAN226,
           "恒捷产品页标题正好是HJ-GAN226，没有写U，表里写了1000M 1～4、E1 1～8、电话1～64。官网手册标题正好是HJ-GAN226，写了2U，表里写了1000M 1～8、E1 1～40、电话8～80。两份官网文档同一栏对不上，整条待核。"),
    review("NET-13045", "HJ-GAN-DVI04", HJ, DVI04,
           "恒捷产品页标题正好是HJ-GAN-DVI04，写了以太网1、视频1～4、电话1～4、音频1～8，没有写U。官网手册标题是HJ-GAN-HDMI/DVI/SDI04，不是库内整串，表里写了以太网1～8、电话1～12、音频1～4。以太网、电话和音频栏对不上，整条待核。连字符没有去掉。没有并进HJ-GAN-HDMI04或HJ-GAN-SDI04。"),
    miss("NET-13046", "HJ-GAN-HDMI01YD", HJ, zol("HJ-GAN-HDMI01YD"),
         "恒捷官网这次没有打开标题正好是HJ-GAN-HDMI01YD的规格页。中关村打开的是恒捷通信HJ-GAN-HDMI01YD，标题不是库内整串，没有采用。连字符没有去掉。没有并进HJ-GAN-HDMI04。" + MISS),
    miss("NET-13047", "HJ-GAN-HDMI04", HJ, HDMI04,
         "恒捷产品页标题正好是HJ-GAN-HDMI04，视频1～4、电话1～12、以太网1～8、音频1～4都是可变范围，没有写U或RU。可变范围没有写成固定口数。连字符没有去掉。没有并进HJ-GAN-DVI04或HJ-GAN-SDI04。" + MISS),
    miss("NET-13048", "HJ-GAN-MY02", HJ, zol("HJ-GAN-MY02"),
         "恒捷官网这次没有打开标题正好是HJ-GAN-MY02的规格页。中关村打开的是恒捷通信HJ-GAN-MY02，标题不是库内整串，没有采用。连字符没有去掉。" + MISS),
    miss("NET-13049", "HJ-GAN-SDI04", HJ, SDI04,
         "恒捷产品页标题正好是HJ-GAN-SDI04，视频1～4、电话1～12、以太网1～8、音频1～4都是可变范围，没有写U或RU。可变范围没有写成固定口数。连字符没有去掉。没有并进HJ-GAN-DVI04或HJ-GAN-HDMI04。" + MISS),
    review("NET-13050", "HJ-iAN220", HJ, IAN220,
           "恒捷产品页标题正好是HJ-iAN220，写了19英寸2U、2个STM-1、24个标准E1、8个物理隔离的10/100M以太网、40个电话。官网手册标题正好是HJ-iAN220，特点写了19英寸2U、2个STM-1、24个标准的非平衡E1、8个物理隔离的10/100M以太网、40个电话语音接口，配置写了主板提供8个100M以太网接口、最多支持24个E1、最多支持40个电话。10/100M和100M对不上，整条待核。大小写没有改。Console和网管不是固定口。"),
    miss("NET-13051", "HJ-ICE04", HJ, ICE04,
         "恒捷官网打开的是HJ-ICE04E和HJ-ICE01/02/04E，不是库内整串HJ-ICE04，没有并进。" + MISS),
    miss("NET-13052", "RC801-60B-FV35", RC, RAISECOM,
         "瑞斯康达官网这次没有打开标题正好是RC801-60B-FV35的规格页。连字符没有去掉。没有并进RC804-30B-FV35、RC805-30B-FV35、RC805-480B或RC805-60B-FV35。" + MISS),
    miss("NET-13053", "RC804-30B-FV35", RC, RAISECOM,
         "瑞斯康达官网这次没有打开标题正好是RC804-30B-FV35的规格页。连字符没有去掉。没有并进RC801-60B-FV35或RC805-30B-FV35。" + MISS),
    miss("NET-13054", "RC805-30B-FV35", RC, RAISECOM,
         "瑞斯康达官网这次没有打开标题正好是RC805-30B-FV35的规格页。中关村对比页不能用。连字符没有去掉。没有并进RC805-60B-FV35或RC805-480B。" + MISS),
    miss("NET-13055", "RC805-480B", RC, RAISECOM,
         "瑞斯康达官网这次没有打开标题正好是RC805-480B的规格页。中关村打开的是瑞斯康达RC805-480B，标题不是库内整串，没有采用。连字符没有去掉。没有并进RC805-60B-FV35。" + MISS),
    miss("NET-13056", "RC805-60B-FV35", RC, RAISECOM,
         "瑞斯康达官网这次没有打开标题正好是RC805-60B-FV35的规格页。中关村打开的是瑞斯康达RC805-60B-FV35，标题不是库内整串，没有采用。连字符没有去掉。没有并进RC805-30B-FV35或RC805-480B。" + MISS),
    miss("NET-13077", "BY-16P", BY, BOYANG,
         "博扬官网这次没有打开标题正好是BY-16P的规格页。中关村打开的是博扬BY-16P，标题不是库内整串，没有采用。没有并进BY-16P1E、BY-16P1GE、BY-16P2E、BY-16P2EV、BY-16P2GE或BY-16P2GEV。" + MISS),
    miss("NET-13078", "BY-16P1E", BY, BOYANG,
         "博扬官网这次没有打开标题正好是BY-16P1E的规格页。没有并进BY-16P或BY-16P1GE。" + MISS),
    miss("NET-13079", "BY-16P1GE", BY, BOYANG,
         "博扬官网这次没有打开标题正好是BY-16P1GE的规格页。中关村打开的是博扬BY-16P1GE，标题不是库内整串，没有采用。没有并进BY-16P或BY-16P1E。" + MISS),
    miss("NET-13080", "BY-16P2E", BY, BOYANG,
         "博扬官网这次没有打开标题正好是BY-16P2E的规格页。中关村打开的是博扬BY-16P2E，标题不是库内整串，没有采用。没有并进BY-16P2EV或BY-16P2GE。" + MISS),
    miss("NET-13081", "BY-16P2EV", BY, BOYANG,
         "博扬官网这次没有打开标题正好是BY-16P2EV的规格页。中关村打开的是博扬BY-16P2EV，标题不是库内整串，没有采用。没有并进BY-16P2E或BY-16P2GEV。" + MISS),
    miss("NET-13082", "BY-16P2GE", BY, BOYANG,
         "博扬官网这次没有打开标题正好是BY-16P2GE的规格页。中关村打开的是博扬BY-16P2GE，标题不是库内整串，没有采用。没有并进BY-16P2GEV或BY-16P2E。" + MISS),
    miss("NET-13083", "BY-16P2GEV", BY, BOYANG,
         "博扬官网这次没有打开标题正好是BY-16P2GEV的规格页。中关村打开的是博扬BY-16P2GEV，标题不是库内整串，没有采用。没有并进BY-16P2GE或BY-16P2EV。" + MISS),
]


ORDER = [
    "NET-13014", "NET-13015", "NET-13016", "NET-13017", "NET-13018", "NET-13019",
    "NET-13020", "NET-13021", "NET-13022", "NET-13023", "NET-13024", "NET-13025",
    "NET-13026", "NET-13027", "NET-13028", "NET-13029", "NET-13030", "NET-13031",
    "NET-13032", "NET-13033", "NET-13034", "NET-13035", "NET-13036", "NET-13037",
    "NET-13038", "NET-13039", "NET-13040", "NET-13041", "NET-13042", "NET-13043",
    "NET-13044", "NET-13045", "NET-13046", "NET-13047", "NET-13048", "NET-13049",
    "NET-13050", "NET-13051", "NET-13052", "NET-13053", "NET-13054", "NET-13055",
    "NET-13056", "NET-13077", "NET-13078", "NET-13079", "NET-13080", "NET-13081",
    "NET-13082", "NET-13083",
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
    if counts != {"仍未找到": 37, "待核": 12, "完全匹配": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 1:
        raise RuntimeError("fields")
    if [row["standard_id"] for row in ROWS] != ORDER:
        raise RuntimeError("order")
    if not (ROOT / "data" / "device_specs" / "pdfs" / A2030_PDF).is_file():
        raise RuntimeError(A2030_PDF)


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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47790:
        raise RuntimeError("spec id")
    for spec_id, (model, fields) in KEEP.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in range(47764, 47791):
        if spec_id == 47788:
            continue
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5685:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47790, True):
        raise RuntimeError("sequence")
    frozen = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in list(range(47764, 47788)) + [47789, 47790]}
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
        "WHERE standard_id >= 'NET-13014' AND standard_id <= 'NET-13083' AND spec_product_id IS NOT NULL "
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
    if new_ids != [47791]:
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
    if unmapped(db) != 5684:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47791, True):
        raise RuntimeError("sequence")
    after_mapped = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-13014' AND standard_id <= 'NET-13083' AND spec_product_id IS NOT NULL "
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
    if detail.cell(7668, 2).value != "NET-13013" or detail.cell(7668, 4).value != "DS-3S12R-MUJ" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 587 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9904:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9904, 2).value != "NET-12950" or pending.cell(587, 2).value != "NET-12949":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7667, 7668)}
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
    if detail.cell(7668, 2).value != "NET-13013" or detail.cell(7669, 2).value != "NET-13014" or detail.cell(7718, 2).value != "NET-13083" or detail.cell(7719, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 599 or pending.cell(588, 2).value != "NET-13026" or pending.cell(599, 2).value != "NET-13050":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9905 or params.cell(9905, 2).value != "NET-13029":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7718"
    params.auto_filter.ref = "A1:H9905"
    pending.auto_filter.ref = "A1:F599"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 37，待核 12，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 1, 0, 0, 37, 12, 0)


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

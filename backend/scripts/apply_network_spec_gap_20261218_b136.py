"""追加这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b136"
START = 6669
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47476))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385]
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974", "NET-06002", "NET-06061", "NET-06097",
    "NET-06100", "NET-06101", "NET-06148", "NET-06149", "NET-06230", "NET-06231",
    "NET-06251", "NET-06255", "NET-06274", "NET-06278", "NET-06279", "NET-06280",
    "NET-06281", "NET-06286", "NET-06344", "NET-06349", "NET-06432", "NET-06433",
    "NET-06459", "NET-06511", "NET-06549", "NET-06569", "NET-06675",
    "NET-06761", "NET-06765", "NET-06769", "NET-06773", "NET-06777",
    "NET-06838", "NET-06870", "NET-06973", "NET-06977", "NET-06978",
    "NET-07109", "NET-07111", "NET-07112", "NET-07187", "NET-07189", "NET-08081", "NET-08542",
    "NET-08575", "NET-08583", "NET-08584", "NET-08588", "NET-08591", "NET-08592", "NET-08595", "NET-08596", "NET-08597", "NET-08598", "NET-08611", "NET-08614", "NET-08781", "NET-08840", "NET-08855",
    "NET-09043", "NET-09045", "NET-09047", "NET-09052", "NET-09060", "NET-09064", "NET-09066", "NET-09069", "NET-09070", "NET-09080", "NET-09127", "NET-09246", "NET-09251",
    "NET-09583", "NET-09613", "NET-09730", "NET-09735", "NET-09764",
    "NET-09766", "NET-09767", "NET-09780", "NET-09781",
    "NET-09824", "NET-09825", "NET-09827", "NET-09829",
    "NET-09833", "NET-09834", "NET-09835", "NET-09836", "NET-09837", "NET-09838", "NET-09839", "NET-09840",
    "NET-09849", "NET-09851", "NET-09865", "NET-09866", "NET-09868", "NET-09869", "NET-09894", "NET-09897",
    "NET-09900", "NET-09902", "NET-09906", "NET-09909", "NET-09910",
    "NET-10101", "NET-10111", "NET-10121", "NET-10125",
    "NET-10314", "NET-10320", "NET-10334", "NET-10337", "NET-10358", "NET-10359",
    "NET-10383", "NET-10386", "NET-10400", "NET-10403", "NET-10426",
    "NET-10468", "NET-10470", "NET-10478", "NET-10479", "NET-10480", "NET-10507",
    "NET-10563", "NET-10573",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47476))
PORT_47322 = "千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27"
RACKS = {
    "S10504": 8.0, "S10506": 8.0, "S10506X": 9.0, "S10508": 14.0, "S10510": 14.0,
    "S10508-V": 20.0, "S10508X-V": 21.0, "S10510X": 15.0, "S10512": 18.0,
    "QuidwayS1216": 1.0, "QuidwayS1224": 1.0,
    "S1216": 1.0, "S1218F": 1.0, "S1218F-PWR": 1.0, "S1224": 1.0, "S1224F": 1.0,
    "S1224R": 1.0, "S1248": 1.0, "S12500R-2L": 3.0, "S12500R-2XL": 6.0,
    "S12501X-AF": 2.0, "S12502X-AF": 3.0, "S12504-S": 8.0, "S12504F-AF": 6.0,
    "S12504G-AF": 6.0, "S12504R": 6.0, "S12504X-AF": 6.0, "S12506-S": 8.0,
    "S12508-S": 20.0, "S12508F-AF": 12.0, "S12508G-AF": 12.0, "S12508G-EF": 12.0,
    "S12508MAF": 19.0, "S12508R": 12.0, "S12508X-AF": 12.0, "S12510S": 14.0,
    "S12512S": 18.0, "S12512X-AF": 17.0, "S12516F-AF": 21.0, "S12516G-AF": 21.0,
    "S12516G-EF": 22.0, "S12516R": 21.0, "S12516X-AF": 21.0,
    "S1508L": 1.0, "S1516L": 1.0, "S1850-10P": 1.0, "S1850-28P": 1.0,
    "S1850-28P-PWR": 1.0, "S1850-52P": 1.0, "LS3100V226TPPWREI": 1.0,
    "S3100-16TP-SI": None, "S3100-26TP-UM": None,
    "S5008PV5-EI": 1.0, "S5008PV5-EI-HPWR": 1.0, "S5016PV3-EI": 1.0,
    "S5024FV3-EI": 1.0, "S5024PV3-EI": 1.0, "S5024PV3-EI-HPWR": 1.0,
    "S5024PV3-EI-PWR": 1.0, "S5024PV5EI": 1.0, "S5024PV5-EI-HPWR": 1.0,
    "S5024PV5-EI-PWR": 1.0,
    "S5048PV3-EI": 1.0, "S5048PV3-EI-PWR": 1.0, "S5048PV5-EI-PWR": 1.0,
    "LS511028P": 1.0, "LS511052PSI": 1.0, "LS-5110V2-28P-SI": 1.0,
    "LSS511028PPWR": 1.0, "LSS511028PSI": 1.0,
    "S5110-10P": 1.0, "S5110-10P-PWR": 1.0, "S5110-28P": 1.0,
    "S5110-28P-PWR": 1.0, "S5110-52P": 1.0, "S5110-52P-PWR": 1.0,
    "S5100-48P-EI": None,
    "S5120-20P-SI": None, "S5120-28P-HPWR-SI": None, "S5120-28P-LI": None,
    "S5120-28P-PWR-SI": None, "S5120-28P-SI": None, "S5120-52P-LI": None,
    "S5120-52P-SI": None, "S5120-9P-PWR-SI": None, "S5120-9P-SI": None,
    "LS-5130S-28S-LI": None, "S5130-28F-EI": None, "S5130-28PS-EI": None,
    "S5130-28S-EI": None, "S5130-28S-HPWR-EI": None, "S5130-28S-PWR-EI": None,
    "S5130-28TP-EI": None, "S5130-28TP-PWR-EI": None,
    "S5120V2-10P-LI": 1.0, "S5120V2-10P-PWR-LI": 1.0, "S5120V2-10P-SI": 1.0,
    "S5120V2-20P-LI": 1.0, "S5120V2-28P-HPWR-LI": 1.0, "S5120V2-28P-LI": 1.0,
    "S5120V2-28P-PWR-LI": 1.0, "S5120V2-28P-SI": 1.0, "S5120V2-52P-LI": 1.0,
    "S5120V2-52P-PWR-LI": 1.0, "S5120V2-52P-SI": 1.0,
    "S5120V3-52S-Li": 1.0, "LS5130S28PHPWREI": 1.0,
    "S5130-52S-EI": None, "S5130-52S-PWR-EI": None, "S5130-52TP-EI": None,
    "S5130-52TP-PWR-EI": None, "S5130-28S-SI": None, "S5130-28F-SI": None,
    "S5130-28F-EI-D": None, "S5130-28S-HPWR-EI-D": None,
    "S5500-28F-EI": None, "S5500-52C-EI": None,
    "S5500v3-24P-SI": 1.0, "S5500v348PSI": 1.0,
    "S5560-30C-EI": None, "S5560-30C-PWR-EI": None,
    "S5560S-28P-EI": None, "S5560S-28S-EI": None,
    "S5560S-52P-EI": None, "S5560S-52S-EI": None,
    "S5800-32C-EI": None, "S5800-56C-EI": None, "S5800-56C-EI-M": None,
    "WS581028PWiNet": None, "S5820X-26S": None, "S5820X-28C": None, "S5820X-28S": None,
    "WS582028PWiNet": None, "WS582028XWiNet": None, "WS582052XWiNet": None,
    "WS585028XWiNet": None, "WS585052XWiNet": None,
    "S5820V2-48S": 1.0, "S5820V2-52Q": 1.0, "S5820V2-52QF": 1.0,
    "S5820V2-52QF-U": 1.0, "S5820V2-54QS-GE": 1.0, "S5830V2-24S": 1.0,
    "S6520X-54XC-UPWR-SI": None, "S6550XE-56HF-HI": None, "6520X-30QC-EI": 1.0,
    "S6520X-16ST-SI": None, "S6520X-18C-SI": None, "S6520X-24ST-SI": None,
    "S6520X-26C-SI": None, "S6520X-26MC-SI": None, "S6520X-26MC-UPWR-SI": None,
    "S6520X-26XC-UPWR-SI": None, "S6520X-30HC-EI": 1.0, "S6520X-30HC-HI": None,
    "S6520X-30QC-EI": 1.0, "S6520X-30QC-HI": None, "S6520X-54HC-EI": 1.0,
    "S6520X-54HC-HI": None, "S6520X-54HF-EI": 1.0, "S6520X-54QC-EI": 1.0,
    "S6520X-54QC-HI": None, "S68002C": None, "S6800-32Q": None, "S6800-4C": None,
    "S6800-54HF": None, "S6800-54HT": None, "S6800-54QF": None, "S6800-54QT": None,
    "S6805-54HF": None, "S6805-54HT": None, "S6820-32H": None, "S6820-4C": None,
    "S6820-56HF": None, "S6850-2C": 1.0, "S6850-56HF": None, "S6860-30HF": None,
    "S6860-54HF": None, "S6860-54HT": None, "S6861-30QF": None, "S6861-54QF": None,
    "S6861-54QT": None, "S6880-48X8C": None, "S6890-30HF": None, "S6890-54HF": None,
    "S6900-2F": None, "S6900-54HQF-F": None, "S6920-32H-F": None, "S6920-4F": None,
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": "H3C", "site": "H3C",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, extra):
    basis = (
        f"新华三官网检索没有打开 {model} 的规格栏。没有互抄，下划线、连字符、括号和后缀没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis)


def port(value):
    return ("接口", "端口", value)


def power(value):
    return ("功耗", "设备功耗", value)


def tall(value):
    return ("外观", "机箱高度", value)


S6520SI = "https://www.h3c.com/cn/d_202407/2212878_30005_0.htm"
S6520SIP = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S6500/S6520-SI/Home/Detail_Material_List/Specifications/"
S6520EI = "https://www.h3c.com/cn/d_201706/998948_30005_0.htm"
S6520EIP = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S6500/S6520-EI/"
S6520XE = "https://www.h3c.com/cn/d_202003/1275647_30005_0.htm"
S6520XEEN = "https://www.h3c.com/en/d_202003/1275813_294551_0.htm"
S6520XEI = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6500/S6520X-EI/"
S6520XEIG = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S6500/S6520X-EI-G/"
S6520XHI = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6500/S6520X-HI/"
S6520XSI = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S6500/S6520X-SI/"
S6525 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S6500/S6525XE-HI/"
S6530 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S6500/S6530X/"
S6800 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6800/"
S6800HW = "https://www.h3c.com/cn/d_202312/1998106_30005_0.htm"
S6805 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6805/"
S6805G = "https://www.h3c.com/cn/d_202509/2641704_30005_0.htm"
S6812 = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6813_S6812/"
S6820 = "https://www.h3c.com/cn/d_201907/1213134_30005_0.htm"
S6825 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6825/"
S6850 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6850/"
S6860 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6860/"
S6861 = "https://www.h3c.com/cn/d_202108/1436843_30005_0.htm"
S6880 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6880/"
S6890 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6890/"
S6900 = "https://www.h3c.com/cn/d_202208/1677298_30005_0.htm"
S6900P = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Operator_Series_Switch/Operator_Series/S6900-F/"
S6920 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/Operator/S6920-F/"
S7000 = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S7500E/S7000E/"
PXE = "48个SFP+口，2个QSFP+口"
ROWS = [
    gone("NET-10589", "S6500", "官网产品列表写的是S6500系列，列出的是具体子系列，不是整串S6500的规格栏。没有把某一栏的口数写成系列口，也没有并进S6502、S6503、S6506或S6506R。"),
    gone("NET-10590", "S6502", "官网停售说明写的是带空格的Quidway S6502，不是整串S6502的规格栏。空格和Quidway前缀没有互并，也没有并进S6500、S6503、S6506或S6506R。"),
    gone("NET-10591", "S6503", "官网停售说明写的是带空格的Quidway S6503，不是整串S6503的规格栏。空格和Quidway前缀没有互并，也没有并进S6500、S6502、S6506或S6506R。"),
    gone("NET-10592", "S6506", "官网停售说明写的是带空格的Quidway S6506，不是整串S6506的规格栏。空格和Quidway前缀没有互并，也没有并进S6500、S6502、S6503或S6506R。"),
    gone("NET-10593", "S6506R", "官网停售说明写的是带空格的Quidway S6506R，不是整串S6506R的规格栏。空格和Quidway前缀没有互并，也没有并进S6500、S6502、S6503或S6506。"),
    gone("NET-10594", "S6520", "官网列出的是S6520-SI、S6520-EI等子系列，不是整串S6520的规格栏。没有把某一栏的口数写成系列口，也没有并进S6520-EI、S6520-SI或S6520X。"),
    exact("NET-10596", "S6520XE-54QC-HI", S6520XE, PXE,
          "安装指导附录表头正好是S6520XE-54QC-HI。这一列是48个SFP+口、2个QSFP+口。静态单电源AC 62W、双电源AC 69W，最大功耗单电源AC 198W、双电源AC 201W。英文安装指导同一型号口数、重量、尺寸、功耗、温度和湿度相同。USB、Console、管理用以太网口和扩展卡插槽不是固定口。页面没有写U，43.6mm没有当成机架高度。没有抄S6520X-54QC-HI，也没有并进S6520XE-HI。",
          [port(PXE), power("静态单电源AC 62W、双电源AC 69W"), power("最大功耗单电源AC 198W、双电源AC 201W")]),
    miss("NET-10597", "S6520XE-HI", S6520XE,
         "安装指导附录表头是S6520XE-54QC-HI，不是整串S6520XE-HI。没有把这一栏的口数写成系列口，也没有并进S6520X-HI。"),
    miss("NET-10598", "S6520X-EI", S6520XEI,
         "产品页列出S6520X-30QC-EI、S6520X-54QC-EI等具体型号，不是整串S6520X-EI。没有把已有规格的口数写成系列口，也没有并进S6520X-EI-G、S6520X-HI或S6520X-SI。"),
    miss("NET-10599", "S6520X-EI-G", S6520XEIG,
         "产品页列出S6520X-54XG-EI-G和S6520XP-54XG-EI-G，不是整串S6520X-EI-G。没有把某一栏的口数写成系列口，也没有并进S6520X-EI或S6520XP-EI-G。"),
    miss("NET-10600", "S6520X-HI", S6520XHI,
         "产品页列出S6520X-54QC-HI、S6520X-30HC-HI等具体型号，不是整串S6520X-HI。没有把已有规格的口数写成系列口，也没有并进S6520X-EI或S6520XE-HI。"),
    miss("NET-10601", "S6520XP-EI-G", S6520XEIG,
         "产品页列出S6520XP-54XG-EI-G，不是整串S6520XP-EI-G。没有把这一栏的口数写成系列口，也没有并进S6520X-EI-G。"),
    miss("NET-10602", "S6520X-SI", S6520XSI,
         "产品页列出S6520X-18C-SI、S6520X-26C-SI等具体型号，不是整串S6520X-SI。没有把已有规格的口数写成系列口，也没有并进S6520X-EI或S6520-SI。"),
    miss("NET-10603", "S6525XE-HI", S6525,
         "产品页列出S6525XE-54HF-HI，不是整串S6525XE-HI。没有把这一栏的口数写成系列口，也没有并进S6520XE-HI。"),
    miss("NET-10604", "S6530X", S6530,
         "产品页列出S6530X-24X8C、S6530X-48X8C等具体型号，不是整串S6530X。没有把某一栏的口数写成系列口。"),
    gone("NET-10606", "S6550XE-HI", "产品页列出S6550XE-56HF-HI等具体型号，不是整串S6550XE-HI。没有把已有规格的S6550XE-56HF-HI口数写成系列口，也没有并进S6550X-HI。"),
    gone("NET-10607", "S6550X-HI", "产品页列出S6550X-HI具体型号，不是整串S6550X-HI。没有把某一栏的口数写成系列口，也没有并进S6550XE-HI。"),
    gone("NET-10608", "6520-X30HCEI", "官网型号是S6520X-30HC-EI，有S前缀和连字符，不是整串6520-X30HCEI。没有把已有规格的S6520X-30HC-EI口数写过来。"),
    review("NET-10610", "S6520-16S-SI", S6520SI,
           "硬件描述表头正好是S6520-16S-SI，工作环境温度-5°C～45°C，相对湿度5%～95%，Console是Micro USB和串行口。产品规格同一型号温度0ºC～45ºC，湿度10%～90%，Console写1个。温度、湿度和Console对不上，整条待核，口数没有写入。没有并进S6520-24S-SI或S6520-SI。"),
    review("NET-10611", "S6520-22SG-SI", S6520SI,
           "硬件描述表头正好是S6520-22SG-SI，工作环境温度-5°C～45°C，相对湿度5%～95%，Console是Micro USB和串行口。产品规格同一型号温度0ºC～45ºC，湿度10%～90%，Console写1个。温度、湿度和Console对不上，整条待核，口数没有写入。没有并进S6520-16S-SI或S6520-SI。"),
    review("NET-10612", "S6520-24S-SI", S6520SI,
           "硬件描述表头正好是S6520-24S-SI，工作环境温度-5°C～45°C，相对湿度5%～95%，Console是Micro USB和串行口。产品规格同一型号温度0ºC～45ºC，湿度10%～90%，Console写1个。温度、湿度和Console对不上，整条待核，口数没有写入。没有并进S6520-16S-SI或S6520-SI。"),
    review("NET-10613", "S6520-42QF-EI", S6520EI,
           "安装指导附录表头正好是S6520-42QF-EI，满负荷双AC 162W。产品页同一型号满负荷功耗240W。功耗对不上，整条待核，口数没有写入。没有并进S6520-48S-EI、S6520-52QF-EI或S6520-EI。"),
    review("NET-10614", "S6520-48S-EI", S6520EI,
           "安装指导附录表头正好是S6520-48S-EI，满负荷双AC 165W。产品页同一型号满负荷功耗230W。功耗对不上，整条待核，口数没有写入。没有并进S6520-42QF-EI、S6520-52QF-EI或S6520-EI。"),
    review("NET-10615", "S6520-52QF-EI", S6520EI,
           "安装指导附录表头正好是S6520-52QF-EI，满负荷双AC 196W。产品页同一型号满负荷功耗250W。功耗对不上，整条待核，口数没有写入。没有并进S6520-42QF-EI、S6520-48S-EI或S6520-EI。"),
    miss("NET-10616", "S6520-EI", S6520EIP,
         "产品页列出S6520-42QF-EI、S6520-48S-EI、S6520-52QF-EI等具体型号，不是整串S6520-EI。没有把某一栏的口数写成系列口，也没有并进S6520、S6520-SI或S6520X-EI。"),
    miss("NET-10617", "S6520-SI", S6520SIP,
         "产品规格列出S6520-16S-SI、S6520-24S-SI、S6520-22SG-SI等具体型号，不是整串S6520-SI。没有把某一栏的口数写成系列口，也没有并进S6520、S6520-EI或S6520X-SI。"),
    miss("NET-10634", "S6800", S6800,
         "产品页列出S6800-32Q、S6800-54QF、S6800-2C等具体型号，不是整串S6800。没有把已有规格的口数写成系列口，也没有并进S6805、S6820或S6850。"),
    miss("NET-10636", "S6800-2C-H1", S6800HW,
         "硬件描述型号列是S6800-2C，产品代码才是LS-6800-2C-H1，不是整串S6800-2C-H1。H1没有去掉，也没有把已有规格的S6800-2C或S68002C口数写过来。"),
    miss("NET-10638", "S6800-32Q-H1", S6800HW,
         "硬件描述表头是S6800-32Q，产品代码才是LS-6800-32Q-H1，不是整串S6800-32Q-H1。H1没有去掉，也没有把已有规格的S6800-32Q口数写过来。"),
    miss("NET-10640", "S6800-4C-H1", S6800HW,
         "硬件描述型号列是S6800-4C，产品代码才是LS-6800-4C-H1，不是整串S6800-4C-H1。H1没有去掉，也没有把已有规格的S6800-4C口数写过来。"),
    miss("NET-10644", "S6800-54QF-H3", S6800HW,
         "硬件描述表头是S6800-54QF（LS-6800-54QF-H3），不是整串S6800-54QF-H3。H3和括号没有去掉，也没有把已有规格的S6800-54QF口数写过来。"),
    miss("NET-10646", "S6800-54QT-H3", S6800HW,
         "硬件描述表头是S6800-54QT（LS-6800-54QT-H3），不是整串S6800-54QT-H3。H3和括号没有去掉，也没有把已有规格的S6800-54QT口数写过来。"),
    miss("NET-10647", "S6805", S6805,
         "产品页列出S6805-54HF、S6805-54HT、S6805-56HF-G等具体型号，不是整串S6805。没有把已有规格的口数写成系列口，也没有并进S6800或S6805-G。"),
    miss("NET-10650", "S6805-G", S6805G,
         "硬件描述列出S6805-56HF-G和S6805-56HT-G，不是整串S6805-G。没有把某一栏的口数写成系列口，也没有并进S6805或S6850-G。"),
    miss("NET-10651", "S6812[S6813]", S6812,
         "产品页列出S6812-24X6C、S6812-48X6C、S6813-24X6C、S6813-48X6C，不是整串S6812[S6813]。方括号没有去掉，也没有把某一栏的口数写成系列口。"),
    miss("NET-10652", "S6820", S6820,
         "安装指导附录列出S6820-32H、S6820-56HF、S6820-4C，不是整串S6820。没有把已有规格的口数写成系列口，也没有并进S6825。"),
    miss("NET-10656", "S6825", S6825,
         "产品页列出S6825-54HF，不是整串S6825。没有把这一栏的口数写成系列口，也没有并进S6820。"),
    miss("NET-10657", "S6850", S6850,
         "产品页列出S6850-56HF、S6850-2C、S6850-56HF-G等具体型号，不是整串S6850。没有把已有规格的口数写成系列口，也没有并进S6850-G。"),
    miss("NET-10660", "S6850-G", S6805G,
         "硬件描述列出S6850-56HF-G，不是整串S6850-G。没有把这一栏的口数写成系列口，也没有并进S6850或S6805-G。"),
    miss("NET-10661", "S6860", S6860,
         "产品页列出S6860-54HF、S6860-54HT、S6860-30HF，不是整串S6860。没有把已有规格的口数写成系列口，也没有并进S6861。"),
    miss("NET-10665", "S6861", S6861,
         "硬件描述列出S6861-54QF、S6861-54QT、S6861-30QF，不是整串S6861。没有把已有规格的口数写成系列口，也没有并进S6860。"),
    miss("NET-10669", "S6880", S6880,
         "产品页列出S6880-48Y8C和S6880-48X8C，不是整串S6880。没有把已有规格的S6880-48X8C口数写成系列口。"),
    miss("NET-10671", "S6890", S6890,
         "产品页列出S6890-54HF和S6890-30HF，不是整串S6890。没有把已有规格的口数写成系列口。"),
    miss("NET-10674", "S6900", S6900,
         "硬件描述列出S6900-54QF-F、S6900-2F、S6900-4F等具体型号，不是整串S6900。没有把某一栏的口数写成系列口，也没有并进S6900-F。"),
    review("NET-10676", "S6900-4F", S6900,
           "硬件描述表头正好是S6900-4F，相对湿度5%～95%，静态功耗按产品代码LS-6900-4F写双AC 139W、四AC 172W。产品页同一型号湿度10%～90%，静态功耗写单AC 139W、四AC 172W。湿度和功耗标签对不上，整条待核，口数没有写入。扩展卡插槽不是固定口。没有并进S6900-2F或S6900-F。"),
    review("NET-10678", "S6900-54QF-F", S6900P,
           "产品页表头正好是S6900-54QF-F，外形尺寸一格写了440×660×43.6和440×400×44，满配重量≤13kg，相对湿度10%～90%。硬件描述同一产品代码LS-6900-54QF-F的尺寸是440×460×43.6，重量≤10kg，湿度5%～95%。尺寸、重量和湿度对不上，整条待核，口数没有写入。没有抄S6900-54HQF-F，也没有并进S6900-F。"),
    miss("NET-10679", "S6900-F", S6900P,
         "产品页列出S6900-4F、S6900-2F、S6900-54QF-F、S6900-54HQF-F，不是整串S6900-F。没有把某一栏的口数写成系列口，也没有并进S6900。"),
    miss("NET-10680", "S6920", S6920,
         "产品页列出S6920-32H-F和S6920-4F，不是整串S6920。没有把已有规格的口数写成系列口，也没有并进S6920-F。"),
    miss("NET-10683", "LS-7003E", S7000,
         "产品页和硬件描述型号是S7003E，不是整串LS-7003E。LS-前缀没有去掉，没有把口数写过来，也没有并进LS-7006E。"),
    miss("NET-10684", "LS-7006E", S7000,
         "产品页和硬件描述型号是S7006E，不是整串LS-7006E。LS-前缀没有去掉，没有把口数写过来，也没有并进LS-7003E。"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen, urls = [], {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + (row.get("summary") or "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
        if row["disposition"] != "完全匹配" and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 1, "仍未找到": 41, "待核": 8}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 3:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))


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


def field_snapshot(db: Session) -> dict:
    state = {}
    for spec_id in KEEP_FIELDS:
        rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
        state[spec_id] = tuple((row.field_name, row.field_value) for row in rows)
    return state


def racks_of(db: Session) -> dict:
    found = {}
    for model, expected in RACKS.items():
        item = db.query(NetworkDevice).filter(NetworkDevice.model == model, NetworkDevice.manufacturer == H3).one()
        if item.rack_units != expected:
            raise RuntimeError((model, item.rack_units))
        found[model] = item.rack_units
    return found


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47475:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47475).model != "S6300-52QF":
        raise RuntimeError("47475")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD + NE:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    if unmapped(db) != 5989:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47475, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept_fields = field_snapshot(db)
    if kept_fields[47322] != (("端口", PORT_47322),):
        raise RuntimeError(kept_fields[47322])
    if kept_fields[47323] != (("机箱高度", "3U"), ("设备功耗", "最大功率350W")):
        raise RuntimeError(kept_fields[47323])
    if kept_fields[47324] != (("机箱高度", "4U"), ("设备功耗", "整机最大功耗434W")):
        raise RuntimeError(kept_fields[47324])
    if kept_fields[47355] != (("机箱高度", "38RU"),):
        raise RuntimeError(kept_fields[47355])
    if kept_fields[47386][0] != ("端口", "48个10/100Base-TX电口+2个10/100/1000Base-T电口+2个100/1000Base-X SFP光口"):
        raise RuntimeError(kept_fields[47386])
    if kept_fields[47390][0] != ("端口", "24个10/100/1000Base-T电口，2个1000Base-X SFP光口"):
        raise RuntimeError(kept_fields[47390])
    if kept_fields[47391][0] != ("端口", "48个10/100M电口和4个千兆SFP口"):
        raise RuntimeError(kept_fields[47391])
    if kept_fields[47395][0] != ("端口", "48个10/100Base-TX以太网口，2个1000Base-T以太网口，4个1000Base-X SFP口（其中2个和1000Base-T以太网口组成Combo口）"):
        raise RuntimeError(kept_fields[47395])
    if kept_fields[47410][0] != ("端口", "48个10/100/1000Base-T电口+4个100/1000Base-X SFP光口"):
        raise RuntimeError(kept_fields[47410])
    if kept_fields[47418][0] != ("端口", "48个10/100/1000Base-T电口+4个100/1000Base-X SFP光口"):
        raise RuntimeError(kept_fields[47418])
    if kept_fields[47442][0] != ("端口", "12个1G/10G BASE-T自适应以太网端口，4个SFP+口"):
        raise RuntimeError(kept_fields[47442])
    if kept_fields[47458] != (("端口", "48个10/100/1000Base-T以太网口，4个千兆SFP口，后4个10/100/1000Base-T以太网端口和对应的SFP口形成Combo口"), ("设备功耗", "静态55W"), ("设备功耗", "满负荷110W")):
        raise RuntimeError(kept_fields[47458])
    if kept_fields[47459] != (("端口", "48个10/100/1000BASE-T自适应以太网口，2个SFP口，2个SFP+口"),):
        raise RuntimeError(kept_fields[47459])
    if kept_fields[47463] != (("端口", "48个1000BASE-X SFP端口，4个1G/10G BASE-X SFP+端口"), ("设备功耗", "静态37W"), ("设备功耗", "满负荷64W")):
        raise RuntimeError(kept_fields[47463])
    if kept_fields[47475] != (("端口", "48个SFP+口，4个QSFP+口"),):
        raise RuntimeError(kept_fields[47475])
    rack_before = racks_of(db)
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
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
    if new_ids != [47476]:
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47476
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"] or item.rack_units is not None:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    written = set(expected)
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    if field_snapshot(db) != kept_fields:
        raise RuntimeError("kept fields")
    if racks_of(db) != rack_before:
        raise RuntimeError("racks")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5988:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47476, True):
        raise RuntimeError("sequence")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(6668, 2).value != "NET-10588" or detail.cell(6668, 4).value != "QuidwayS6506AC" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(380, 2).value != "NET-10573" or pending.max_row != 380 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9477:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9477, 2).value != "NET-10582":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6221, 6668)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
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
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(6668, 2).value != "NET-10588" or detail.cell(6669, 2).value != "NET-10589" or detail.cell(6718, 2).value != "NET-10684" or detail.cell(6719, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 388 or pending.cell(381, 2).value != "NET-10610" or pending.cell(388, 2).value != "NET-10678":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9480 or params.cell(9478, 2).value != "NET-10596" or params.cell(9480, 2).value != "NET-10596":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6718"
    params.auto_filter.ref = "A1:H9480"
    pending.auto_filter.ref = "A1:F388"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 41，待核 8，并入别名 0。口数只抄标题正好是这一款的那一栏。连字符、括号和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 1, 0, 0, 41, 8, 0)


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

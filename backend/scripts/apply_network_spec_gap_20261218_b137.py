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
BATCH = "网络规格补采20261218-b137"
START = 6719
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47477))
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
    "NET-10610", "NET-10611", "NET-10612", "NET-10613", "NET-10614", "NET-10615",
    "NET-10676", "NET-10678",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47477))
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
    "S7003": 4.0, "S7003E": 4.0, "S7003X": 4.0, "S7006": 13.0, "S7006E": 13.0,
    "S7503": None, "S7503E": 10.0, "S7503E(DC)": 10.0, "S7503EAC": 10.0, "S7503E-M": 4.0,
    "S7503X": None, "S7503X-PoE": 5.0, "S7506": None, "S7506E": 13.0, "S7506E(AC)": 13.0,
    "S7506E(DC)": 13.0, "S7506E-V": 21.0, "S7506EV(AC)": 21.0, "S7506EV(DC)": 21.0,
    "S7506R": None, "S7506X": None, "S7506X-PoE": 13.0, "S7508E-X": 14.0,
    "S7510E": 16.0, "S7510E(AC)": 16.0, "S7510E(DC)": 16.0, "S7510X": None, "S7510X-PoE": 16.0,
    "S7602-S": None, "S7603": None, "S7603-S": None, "S7604-X": 8.0, "S7606": None,
    "S7606-S": None, "S7606-V": None, "S7606-X": 8.0, "S7608-X": 14.0, "S7608-XV": 20.0,
    "S7610": None, "S7610-X": 14.0, "S7612-X": 18.0,
    "S9505": None, "S9505E": 11.0, "S9508": None, "S9508E": 14.0, "S9508EV": 22.0,
    "S9508V": None, "S9512": None, "S9512E": 17.0,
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


S7000A = "https://www.h3c.com/cn/d_201902/1154145_30005_0.htm"
S7000E = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S7500E/S7000E/"
S7000X = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S7500E/S7000X/"
S7500EHW = "https://www.h3c.com/cn/d_202601/2739609_30005_0.htm"
S7500EP = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S7500E/S7500E/"
S7500IM = "http://www.h3c.com/cn/d_200712/326282_30005_0.htm"
S7502IM = "http://www.h3c.com/cn/d_200712/326297_30005_0.htm"
XSAPP = "https://www.h3c.com/cn/d_202208/1674561_30005_0.htm"
XSIM = "https://www.h3c.com/cn/d_202208/1674560_30005_0.htm"
EXAPP = "https://www.h3c.com/en/d_202009/1331371_294551_0.htm"
EXQS = "http://www.h3c.com/en/dres/201706/02/20170602_2930708_99-book_997235_1285_0.pdf"
S7500XG = "https://www.h3c.com/cn/d_202611/2974258_30005_0.htm"
S7500XX = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S7500E/S7500X-X/"
S7600P = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S7600/S7600/"
S7600HW = "http://www.h3c.com/cn/d_202403/2064972_30005_0.htm"
S9500IM = "https://www.h3c.com/cn/d_200711/318203_30005_0.htm"
S9500EA = "https://www.h3c.com/cn/d_201208/751704_30005_0.htm"
S9820 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Aggregation_Switch/S9800/S9820/"
ROWS = [
    miss("NET-10685", "S7000", S7000A,
         "安装手册附录机型列是S7003和S7006，不是整串S7000。没有把已有规格的S7003或S7006口数和机架高度写成系列口，也没有并进S7000E或S7000X。"),
    miss("NET-10686", "S7000E", S7000E,
         "产品规格表头是S7003E和S7006E，不是整串S7000E。没有把已有规格的S7003E或S7006E口数和机架高度写成系列口，也没有并进S7000或S7000X。"),
    miss("NET-10687", "S7000X", S7000X,
         "产品页列出S7003X和S7006X，订货行还有LS-7003X和LS-7006X，不是整串S7000X。没有把已有规格的S7003X口数和机架高度写成系列口，也没有并进S7000或S7000E。"),
    miss("NET-10693", "LS7500E", S7500EHW,
         "硬件描述机型列是S7500E系列的具体主机，不是整串LS7500E。LS前缀没有去掉，也没有把已有规格的S7500E主机口数写过来。"),
    gone("NET-10694", "LS7506ACXG", "官网机箱编码是S7506-AC-XG-PoE一类，不是整串LS7506ACXG。LS前缀、AC和XG没有去掉，也没有把已有规格的S7506或S7506E口数写过来。"),
    miss("NET-10695", "LS7506E", S7500EHW,
         "硬件描述机型列是S7506E，不是整串LS7506E。LS前缀没有去掉，没有把已有规格的S7506E口数和13.0机架高度写过来，也没有并进S7506。"),
    miss("NET-10696", "LS7506EV", S7500EHW,
         "硬件描述机型列是S7506E-V，不是整串LS7506EV。LS前缀没有去掉，连字符也没有补上，没有把已有规格的S7506E-V机架高度写过来。"),
    miss("NET-10697", "LS7510E", S7500EHW,
         "硬件描述机型列是S7510E，不是整串LS7510E。LS前缀没有去掉，没有把已有规格的S7510E口数和16.0机架高度写过来。"),
    miss("NET-10698", "S7500", S7500IM,
         "安装手册列出S7502、S7503、S7506和S7506R，不是整串S7500。没有把已有规格的口数和机架高度写成系列口，也没有并进S7500E、S7500E-X、S7500E-XS、S7500X、S7500X-G或S7500X-X。"),
    miss("NET-10699", "S7500E", S7500EP,
         "产品页列出S7510E、S7506E、S7506E-V、S7503E、S7503E-M和S7502E，不是整串S7500E。没有把已有规格的口数和机架高度写成系列口，也没有并进S7500、S7500E-X、S7500E-XS、S7500X、S7500X-G或S7500X-X。"),
    miss("NET-10700", "S7500E-X", EXAPP,
         "安装指导附录机型列是S7506E-X和S7510E-X，不是整串S7500E-X。没有把某一栏的机架高度写成系列高度，也没有并进S7500E、S7500E-XS或S7500X。"),
    miss("NET-10701", "S7500E-XS", XSAPP,
         "安装指导附录表头是S7502E-XS和S7504E-XS，不是整串S7500E-XS。没有把某一栏的口数写成系列口，也没有并进S7500E、S7500E-X或S7500X。"),
    miss("NET-10702", "S7500X", S7500XG,
         "硬件描述列出的是S7500X-G的具体主机，不是整串S7500X。没有把某一栏的口数写成系列口，也没有并进S7500、S7500E、S7500X-G或S7500X-X。"),
    miss("NET-10703", "S7500X-G", S7500XG,
         "硬件描述列出S7503X-G、S7506X-G、S7510X-G等具体型号，不是整串S7500X-G。没有把某一栏的口数写成系列口，也没有并进S7500X或S7500X-X。"),
    miss("NET-10704", "S7500X-X", S7500XX,
         "产品页列出S7506X-X和S7510X-X，不是整串S7500X-X。没有把某一栏的口数写成系列口，也没有并进S7500X或S7500X-G。"),
    miss("NET-10705", "S7502", S7502IM,
         "规格表表头是S7502以太网交换机，不是整串S7502。页面没有写U，130.5mm没有当成机架高度。槽位和GE最大配置不是固定口。没有并进S7502(AC)、S7502(DC)或S7502E。"),
    miss("NET-10706", "S7502(AC)", S7502IM,
         "安装手册写的是S7502支持交流和直流，规格表表头是S7502以太网交换机，不是整串S7502(AC)。括号和AC没有去掉，也没有把S7502的尺寸写过来。"),
    miss("NET-10707", "S7502(DC)", S7502IM,
         "安装手册写的是S7502支持交流和直流，规格表表头是S7502以太网交换机，不是整串S7502(DC)。括号和DC没有去掉，也没有把S7502的尺寸写过来。"),
    exact("NET-10708", "S7502E", S7500EHW, "4RU",
          "硬件描述机型列正好是S7502E，高度175mm（4RU）。英文硬件描述同一型号高度也是4 RU，重量都是小于30kg。风扇框功耗不是整机功耗。业务口在单板上，槽位不是固定口。机架高度只写入规格正文，没有改rack_units。没有并进S7502、S7502E(AC)、S7502E(DC)或S7502E-XS。",
          [tall("4RU")]),
    miss("NET-10709", "S7502E(AC)", S7500EHW,
         "硬件描述机型列是S7502E，英文功耗表是S7502E-AC，不是整串S7502E(AC)。括号和AC没有去掉，也没有把S7502E的4RU写过来。"),
    miss("NET-10710", "S7502E(DC)", S7500EHW,
         "硬件描述机型列是S7502E，英文功耗表是S7502E-DC，不是整串S7502E(DC)。括号和DC没有去掉，也没有把S7502E的4RU写过来。"),
    exact("NET-10711", "S7502E-XS", XSAPP, "2个QSFP+口",
          "安装指导附录表头正好是S7502E-XS，QSFP+口2个。静态功耗单AC 105W、双AC 116W、单DC 98W、双DC 115W，满负荷单AC 504W、双AC 515W、单DC 508W、双DC 508W。交流和直流功耗不同，只写口数，不写功耗。Console、管理口、USB和扩展卡插槽不是固定口。安装正文写的是1U高挂耳，规格表高度是44.2mm，没有把挂耳高度写成机箱高度。没有并进S7502E或S7504E-XS。",
          [port("2个QSFP+口")]),
    miss("NET-10713", "S7503(AC)", S7500IM,
         "安装手册机箱编码是S7503-AC-XG-PoE，列出的主机是S7503，不是整串S7503(AC)。括号和AC没有去掉，也没有把已有规格的S7503尺寸写过来。"),
    miss("NET-10714", "S7503(DC)", S7500IM,
         "安装手册机箱编码是S7503-DC-XG-PoE，列出的主机是S7503，不是整串S7503(DC)。括号和DC没有去掉，也没有把已有规格的S7503尺寸写过来。"),
    exact("NET-10719", "S7503E-S", S7500EHW, "4RU",
          "硬件描述机型列正好是S7503E-S，高度175mm（4RU）。英文硬件描述同一型号高度也是4 RU，重量都是小于30kg。风扇框功耗不是整机功耗。业务口在单板上，槽位不是固定口。机架高度只写入规格正文，没有改rack_units。没有并进S7503E、S7503E-M或S7503。",
          [tall("4RU")]),
    miss("NET-10721", "S7503XG", S7500IM,
         "安装手册机箱编码是S7503-AC-XG-PoE和S7503-DC-XG-PoE，不是整串S7503XG。连字符和AC、DC没有去掉，也没有把已有规格的S7503或S7503X口数写过来。"),
    miss("NET-10723", "S7504E-XS", XSAPP,
         "安装指导附录表头正好是S7504E-XS，QSFP+口是横线，没有固定业务口。扩展卡插槽不是固定口。交流和直流功耗不同。规格表高度是88.1mm，安装正文写的是2U高挂耳，没有把挂耳高度写成机箱高度。没有并进S7502E-XS。"),
    miss("NET-10725", "S7506(AC)", S7500IM,
         "安装手册机箱编码是S7506-AC-XG-PoE，列出的主机是S7506，不是整串S7506(AC)。括号和AC没有去掉，也没有把已有规格的S7506尺寸写过来。"),
    miss("NET-10726", "S7506(DC)", S7500IM,
         "安装手册机箱编码是S7506-DC-XG-PoE，列出的主机是S7506，不是整串S7506(DC)。括号和DC没有去掉，也没有把已有规格的S7506尺寸写过来。"),
    miss("NET-10730", "S7506E-NonPoE", S7500EHW,
         "硬件描述机型列是S7506E（非 PoE），不是整串S7506E-NonPoE。括号、空格和NonPoE没有互并，也没有把已有规格的S7506E口数和13.0机架高度写过来。"),
    exact("NET-10731", "S7506E-S", S7500EHW, "13RU",
          "硬件描述机型列正好是S7506E-S，高度575mm（13RU）。英文硬件描述同一型号高度也是13 RU，重量都是小于75kg。风扇框功耗不是整机功耗。业务口在单板上，槽位不是固定口。机架高度只写入规格正文，没有改rack_units。没有并进S7506E、S7506E-V或S7506。",
          [tall("13RU")]),
    miss("NET-10735", "S7506EVS", S7500EHW,
         "硬件描述机型列是S7506E-V，不是整串S7506EVS。E、连字符和S没有互并，也没有把已有规格的S7506E-V机架高度写过来。"),
    review("NET-10736", "S7506E-X", EXAPP,
           "安装指导附录机型列正好是S7506E-X，满配重量小于75kg，高度8 RU。快速安装指南同一型号满配重量小于90kg，高度也是8 RU。重量对不上，整条待核，机架高度没有写入。没有并进S7506E、S7508E-X或S7510E-X。"),
    miss("NET-10738", "S7506R(AC)", S7500IM,
         "安装手册机箱编码是S7506R-AC-XG-PoE，列出的主机是S7506R，不是整串S7506R(AC)。括号和AC没有去掉，也没有把已有规格的S7506R尺寸写过来。"),
    miss("NET-10739", "S7506R-DC", S7500IM,
         "安装手册机箱编码是S7506R-DC-XG-PoE，列出的主机是S7506R，不是整串S7506R-DC。DC没有去掉，也没有把已有规格的S7506R尺寸写过来。"),
    miss("NET-10741", "S7506XG", S7500IM,
         "安装手册机箱编码是S7506-AC-XG-PoE和S7506-DC-XG-PoE，不是整串S7506XG。连字符和AC、DC没有去掉，也没有把已有规格的S7506或S7506X口数写过来。"),
    miss("NET-10744", "S7510", S7500IM,
         "安装手册列出S7502、S7503、S7506和S7506R，没有整串S7510的规格栏。没有把已有规格的S7510E或S7510X口数和机架高度写过来。"),
    review("NET-10748", "S7510E-X", EXAPP,
           "安装指导附录机型列正好是S7510E-X，满配重量小于115kg，高度14 RU。快速安装指南同一型号满配重量小于130kg，高度也是14 RU。重量对不上，整条待核，机架高度没有写入。没有并进S7510E、S7508E-X或S7506E-X。"),
    miss("NET-10751", "S7600", S7600P,
         "产品规格表头是S7602-S、S7603-S、S7603、S7606-S、S7606、S7606-V和S7610，不是整串S7600。没有把已有规格的口数和机架高度写成系列口，也没有并进S7600E-X或S7602。"),
    miss("NET-10752", "S7600E-X", S7600P,
         "产品页列出的是S7600系列具体型号，不是整串S7600E-X。没有把已有规格的S7606-X或S7610-X口数写成系列口，也没有并进S7600或S7602。"),
    miss("NET-10753", "S7602", S7600HW,
         "硬件描述和产品规格表头是S7602-S，不是整串S7602。产品页说明里出现S7602，规格表没有自己的列。没有把已有规格的S7602-S口数写过来，也没有并进S7600。"),
    gone("NET-10767", "7700-4槽", "官网没有整串7700-4槽的规格栏。槽字没有去掉，也没有并进7700-7槽或7700-8槽。"),
    gone("NET-10768", "7700-7槽", "官网没有整串7700-7槽的规格栏。槽字没有去掉，也没有并进7700-4槽或7700-8槽。"),
    gone("NET-10769", "7700-8槽", "官网没有整串7700-8槽的规格栏。槽字没有去掉，也没有并进7700-4槽或7700-7槽。"),
    gone("NET-10770", "S8512", "停售说明写的是Quidway S8512交流主机和S8512直流主机，不是整串S8512的规格栏。Quidway前缀和交流、直流没有去掉。"),
    miss("NET-10771", "S9500", S9500IM,
         "安装手册列出S9502、S9505、S9508和S9512，不是整串S9500。没有把已有规格的口数和机架高度写成系列口，也没有并进S9500E、S9505N或S9512N。"),
    miss("NET-10772", "S9500E", S9500EA,
         "安装指导附录主机型号是S9505E、S9508E、S9508E-V和S9512E，不是整串S9500E。没有把已有规格的口数和机架高度写成系列口，也没有并进S9500、S9505N或S9512N。"),
    gone("NET-10775", "S9505N", "官网主机型号是S9505和S9505E，不是整串S9505N。N没有去掉，也没有把已有规格的S9505或S9505E口数和机架高度写过来。"),
    gone("NET-10782", "S9512N", "官网主机型号是S9512和S9512E，太平洋历史列表写的是带连字符的S9512-N，不是整串S9512N。N和连字符没有互并，也没有把已有规格的S9512或S9512E口数和机架高度写过来。"),
    miss("NET-10783", "S9800", S9820,
         "产品页列出S9820-64H、S9820-8C和S9820-8M，产品列表是S9820、S9850等子系列，不是整串S9800。没有把某一栏的口数写成系列口。"),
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
    if counts != {"仍未找到": 44, "完全匹配": 4, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 4:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47476:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47476).model != "S6520XE-54QC-HI":
        raise RuntimeError("47476")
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
    if unmapped(db) != 5988:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47476, True):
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
    if kept_fields[47476] != (("端口", "48个SFP+口，2个QSFP+口"), ("设备功耗", "静态单电源AC 62W、双电源AC 69W"), ("设备功耗", "最大功耗单电源AC 198W、双电源AC 201W")):
        raise RuntimeError(kept_fields[47476])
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
    if new_ids != [47477, 47478, 47479, 47480]:
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47477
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
    if unmapped(db) != 5984:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47480, True):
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
    if detail.cell(6718, 2).value != "NET-10684" or detail.cell(6718, 4).value != "LS-7006E" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(388, 2).value != "NET-10678" or pending.max_row != 388 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9480:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9480, 2).value != "NET-10596":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6221, 6718)}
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
    if detail.cell(6718, 2).value != "NET-10684" or detail.cell(6719, 2).value != "NET-10685" or detail.cell(6768, 2).value != "NET-10783" or detail.cell(6769, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 390 or pending.cell(389, 2).value != "NET-10736" or pending.cell(390, 2).value != "NET-10748":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9484 or params.cell(9481, 2).value != "NET-10708" or params.cell(9484, 2).value != "NET-10731":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6768"
    params.auto_filter.ref = "A1:H9484"
    pending.auto_filter.ref = "A1:F390"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 4，系列级参数 0，三方 0，仍未找到 44，待核 2，并入别名 0。口数和机架高度只抄标题正好是这一款的那一栏。连字符、括号和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 4, 0, 0, 44, 2, 0)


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

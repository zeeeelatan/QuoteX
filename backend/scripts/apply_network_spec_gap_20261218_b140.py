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
BATCH = "网络规格补采20261218-b140"
START = 6869
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47487))
    + [47488, 47489, 47490]
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487]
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
    "NET-10736", "NET-10748",
    "NET-10808", "NET-10809", "NET-10810", "NET-10811", "NET-10815",
    "NET-10833", "NET-10834", "NET-10835", "NET-10836",
    "NET-10870", "NET-10878", "NET-10895", "NET-10897",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490)
SKIP = {
    "NET-10904": 44724, "NET-10905": 44725, "NET-10909": 44726, "NET-10910": 44727,
    "NET-10911": 44728, "NET-10912": 44729, "NET-10913": 44730, "NET-10914": 44731,
    "NET-10916": 44732, "NET-10917": 44733, "NET-10918": 44734, "NET-10920": 44735,
    "NET-10921": 44736, "NET-10922": 44737, "NET-10924": 44738, "NET-10925": 43810,
    "NET-10926": 43811, "NET-10927": 43812, "NET-10939": 43768, "NET-10940": 43807,
    "NET-10941": 43751, "NET-10942": 43806, "NET-10943": 43750,
}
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
    "S9804": 2.0, "S9810": 5.0, "S9820-64H": 2.0, "S9820-8C": 3.0,
    "S9850-32H": 1.0, "S9850-4C": 2.0, "S9906E": 8.0, "S9910E": 14.0,
    "S9906X": 9.0, "S9910X": 15.0, "L1000-M": None, "L5000-C": None, "L5000-S": None,
    "SR8802-X-S": 4.0, "SR8803-F": 4.0, "SR8803-X-S": 10.0, "SR8804-X": 8.0,
    "SR8805-F": 10.0, "SR8806-X-S": 13.0, "SR8808-F": 13.0, "SR8808H-X": 21.0,
    "SR8808-X": 21.0, "SR8810-X-S": 16.0, "SR8812-F": 16.0, "SR8812-X": 18.0,
    "SR8816-X": 38.0, "S10516X": None,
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


def third(standard_id, model, url, summary, basis, fields, source):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": source, "site": source,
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


SR6609 = "http://www.h3c.com/cn/d_201707/1011789_30005_0.htm"
SR6616 = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Routers/Products/Wan_Router/SR/SR6600/"
SR6600X = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Routers/Products/Wan_Router/SR/SR6600-X/"
SR6602 = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Routers/"
SR8800 = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Routers/"
B6300 = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/"
UR7206 = "https://www.h3c.com/cn/Products_And_Solution/SMB/products/XB/Routers/UR/UR7206/"
US310 = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/H3C_US/H3C_US300/"
US500 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/H3C_US/US500S/"
WA1208 = "http://www.h3c.com/cn/d_201201/736814_30005_0.htm"
WA2110AG = "https://www.h3c.com/cn/d_201103/709490_30005_0.htm"
WA2110GN = "http://www.h3c.com/cn/d_201206/747967_30005_0.htm"
WA2200 = "http://www.h3c.com/cn/d_201203/741415_30005_0.htm"
WA2610E = "https://www.h3c.com/cn/d_201208/750959_30005_0.htm"
WA2610AGN = "http://www.h3c.com/cn/d_201001/659694_30005_0.htm"
WA2610GNE = "http://www.h3c.com/cn/d_201402/816257_30005_0.htm"
WA2610HGN = "http://www.h3c.com/cn/d_201309/799628_30005_0.htm"
WA2610HLI = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/AP_AC/AP/M_AP/WA2610H-LI/"
WA2610IGN = "http://www.h3c.com/cn/d_201303/778787_30005_0.htm"
WA2610X = "http://www.h3c.com/cn/d_201707/1014574_30005_0.htm"
WA2612 = "https://www.h3c.com/cn/d_201201/736818_30005_0.htm"
WA2620 = "https://www.h3c.com/cn/d_201201/736822_30005_0.htm"
WA2620AGN = "http://www.h3c.com/cn/d_201303/778783_30005_0.htm"
WA2620AGNC = "http://www.h3c.com/cn/d_201501/853800_30005_0.htm"
WA2620E = "http://www.h3c.com/cn/d_201208/750943_30005_0.htm"
WLAN = "https://www.h3c.com/cn/Partner/Business___SMB_Area/Service/Doc_Center/Wlan/"
ROWS = [
    exact("NET-10898", "SR6609-F", SR6609, "20RU",
          "安装指导附录标题正好是SR6609-F，高度886mm（20RU），宽436mm，深480mm，满配102kg。安装准备同一型号高度也是886mm（20RU）。业务口在单板上，槽位、Console、管理口和USB不是固定口。单板功耗和电源输出没有当成整机功耗。机架高度只写入规格正文，没有改rack_units。没有并进SR6616、SR6604-X、SR6608-X或SR6616-X，也没有抄SR6603-F或SR6605-F的机箱高度，更没有把仍待核的SR6604或SR6608写成已写入。",
          [tall("20RU")]),
    review("NET-10899", "SR6616", SR6616,
           "产品规格表头正好是SR6616，外形尺寸436mm×480mm×886mm（20U），工作温度-25~60℃。英文硬件描述同一型号高度886mm（20RU），深480mm，满配102kg。安装指导和常见问题工作温度0℃～45℃。常见问题满配置重量<100Kg，硬件描述满配102kg。温度和重量对不上，整条待核，机架高度没有写入。槽位不是固定口。没有并进SR6609-F、SR6604-X、SR6608-X或SR6616-X。"),
    exact("NET-10900", "SR6604-X", SR6600X, "5U",
          "产品规格表头正好是SR6604-X，外形尺寸436mm×480mm×220mm（5U）。中文硬件描述同一型号高度220mm（5RU），深480mm。英文硬件和安装指导高度也是5RU，机箱深480mm。产品页没有写工作温度，没有和安装指导温度对不上。业务口在单板上，槽位、Console、管理口和USB不是固定口。机架高度只写入规格正文，没有改rack_units。没有并进SR6608-X、SR6616-X、SR6609-F或SR6616，也没有抄SR6603-F或SR6605-F的机箱高度。",
          [tall("5U")]),
    exact("NET-10901", "SR6608-X", SR6600X, "7U",
          "产品规格表头正好是SR6608-X，外形尺寸436mm×480mm×308mm（7U）。中文硬件描述同一型号高度308mm（7RU），深480mm。英文硬件和安装指导高度也是7RU，机箱深480mm。产品页没有写工作温度，没有和安装指导温度对不上。业务口在单板上，槽位、Console、管理口和USB不是固定口。机架高度只写入规格正文，没有改rack_units。没有并进SR6604-X、SR6616-X、SR6609-F或SR6616，也没有抄SR6603-F或SR6605-F的机箱高度。",
          [tall("7U")]),
    exact("NET-10902", "SR6616-X", SR6600X, "20U",
          "产品规格表头正好是SR6616-X，外形尺寸436mm×480mm×886mm（20U）。中文硬件描述同一型号高度886mm（20RU），深480mm。英文硬件和安装指导高度也是20RU，机箱深480mm。产品页没有写工作温度，没有和安装指导温度对不上。业务口在单板上，槽位、Console、管理口和USB不是固定口。机架高度只写入规格正文，没有改rack_units。没有并进SR6604-X、SR6608-X、SR6609-F或SR6616，也没有抄SR6603-F或SR6605-F的机箱高度。",
          [tall("20U")]),
    miss("NET-10903", "SR6602-I[IE]", SR6602,
         "规格栏是SR6602-I和SR6602-IE，不是整串SR6602-I[IE]。方括号没有去掉，也没有并进已有规格的SR6602-I或SR6602-IE，更没有抄那两款的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10906", "SR8800", SR8800,
         "产品页和附录列出的是SR8802、SR8805、SR8808、SR8812等具体机箱，不是整串SR8800。没有抄已有规格的SR8802-X-S、SR8803-F、SR8803-X-S、SR8804-X、SR8805-F、SR8806-X-S、SR8808-F、SR8808H-X或SR8808-X的口数和机架高度，也没有并进SR8800-F或SR8800-X。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10907", "SR8800-F", SR8800,
         "硬件描述规格栏是SR8803-F、SR8805-F、SR8808-F、SR8812-F，不是整串SR8800-F。没有抄已有规格的SR8803-F、SR8805-F或SR8808-F的口数和机架高度，也没有并进SR8800或SR8800-X。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10908", "SR8800-X", SR8800,
         "已有规格的型号是SR8802-X-S、SR8803-X-S、SR8804-X、SR8806-X-S、SR8808H-X、SR8808-X，不是整串SR8800-X。没有抄这些型号的口数和机架高度，也没有并进SR8800或SR8800-F。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10915", "SR8807", SR8800,
         "旧SR8800附录列出的是SR8802、SR8805、SR8808、SR8812，不是整串SR8807。没有抄已有规格的SR8810-X-S、SR8812-F、SR8812-X或SR8816-X的口数和机架高度，也没有并进SR8810或SR8814。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10919", "SR8810", SR8800,
         "已有规格的型号是SR8810-X-S，不是整串SR8810。没有抄SR8810-X-S、SR8812-F、SR8812-X或SR8816-X的口数和机架高度，也没有并进SR8807或SR8814。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10923", "SR8814", SR8800,
         "已有规格的型号是SR8812-F、SR8812-X、SR8816-X，不是整串SR8814。没有抄这些型号的口数和机架高度，也没有并进SR8807或SR8810。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10928", "B6300", B6300,
         "附录规格栏是B6300XLG和B6300G/XG，不是整串B6300。后缀没有去掉，也没有并进B6300XLG。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-10929", "UR7206", UR7206,
           "产品规格栏正好是UR7206，WAN以太口2*GE，LAN以太口6*GE，最大功耗12W。安装指导和用户手册同一型号功耗＜12W。小于号和没有小于号的功耗数字对不上，整条待核，口数和功耗没有写入。USB不是固定口。44mm没有写成U。"),
    review("NET-10930", "US310", US310,
           "产品规格栏正好是US310，固定端口8*10/100/1000Base-T以太网端口和2*1000 Base-X SFP光口，功耗≤15W，外形尺寸266×161×44，运行环境湿度10%～95%。硬件描述同一型号功耗（满负荷时）15W，外形尺寸266×161×43.6，工作环境相对湿度5%～95%。小于号和没有小于号的功耗、湿度和高度对不上，整条待核，口数和功耗没有写入。Console不是固定口。没有并进US310-P或US310S。"),
    review("NET-10931", "US528S", US500,
           "产品规格栏正好是US528S。硬件描述同一型号分成LS-US528S和LS-US528S-H1：功耗15W/21W对16W/23W，深度173对160，工作温度-5℃～40℃对-5℃～50℃。产品页尺寸还写了H1的440*230*43.6，和硬件描述H1深度160对不上。两份文档同一栏对不上，整条待核，口数和功耗没有写入。没有并进US528S-X、US528S-XE或US528S-X-HP。"),
    review("NET-10932", "US528S-X", US500,
           "产品规格栏正好是US528S-X，表头跨两列。温度行跨列是3、2、4，和型号表头对不上，这一款被拆到-5℃～50℃和-5℃～40℃两格。跨列对不上，整条待核，口数和功耗没有写入。没有并进US528S、US528S-XE或US528S-X-HP。"),
    review("NET-10933", "US528S-XE", US500,
           "产品规格栏正好是US528S-XE。温度行跨列是3、2、4，和型号表头对不上。跨列对不上，整条待核，口数和功耗没有写入。没有并进US528S、US528S-X或US528S-X-HP。"),
    review("NET-10934", "US528S-X-HP", US500,
           "产品规格栏正好是US528S-X-HP，最大功耗451W。硬件描述同一型号分成非H1和H1：最大功耗451W对474W，工作温度-5℃～45℃对-5℃～50℃。两份文档同一栏对不上，整条待核，口数和功耗没有写入。PoE供电和整机功耗是两行，这次没有只删功耗再写入。没有并进US528S、US528S-X或US528S-XE。"),
    review("NET-10935", "US552S", US500,
           "产品规格栏正好是US552S。硬件描述同一型号分成非H1和H1，功耗、深度和工作温度对不上。产品页尺寸还写了H1，和硬件描述H1深度对不上。两份文档同一栏对不上，整条待核，口数和功耗没有写入。没有并进US552S-X、US552S-XE或US552S-X-P。"),
    review("NET-10936", "US552S-X", US500,
           "产品规格栏正好是US552S-X。温度行跨列是3、2、4，和型号表头对不上。跨列对不上，整条待核，口数和功耗没有写入。没有并进US552S、US552S-XE或US552S-X-P。"),
    review("NET-10937", "US552S-XE", US500,
           "产品规格栏正好是US552S-XE。温度行跨列是3、2、4，和型号表头对不上。跨列对不上，整条待核，口数和功耗没有写入。没有并进US552S、US552S-X或US552S-X-P。"),
    review("NET-10938", "US552S-X-P", US500,
           "产品规格栏正好是US552S-X-P，最大功耗476W。硬件描述同一型号H1最大功耗493W。两份文档同一栏对不上，整条待核，口数和功耗没有写入。PoE供电和整机功耗是两行，这次没有只删功耗再写入。没有并进US552S、US552S-X或US552S-XE。"),
    miss("NET-10944", "WA1208E", WLAN,
         "打开的安装指导是WA1208E-GNP和WA1208E-GP，不是整串WA1208E。后缀没有去掉，也没有并进WA1208E-GNP，更没有抄WA1208E-GNP的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-10945", "WA1208E-GNP", WA1208, "1个10/100/1000M以太网电口，最大功率12.95W",
          "安装指导附录标题正好是WA1208E-GNP，接口是1个10/100/1000M以太网电口，最大功率12.95W，外形195mm×195mm×44mm。安装正文同一型号口数和功率对得上。Console和天馈口不是以太网口。44mm没有写成U。没有并进WA1208E。",
          [port("1个10/100/1000M以太网电口"), power("最大功率12.95W")]),
    exact("NET-10946", "WA2110-AG", WA2110AG, "10/100 Base-TX以太网接口，整机功耗（最大）6W",
          "快速入门标题正好是WA2110-AG，以太网接口是10/100 Base-TX，整机功耗（最大）6W。适配器+48V不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进WA2110-GN。",
          [port("10/100 Base-TX以太网接口"), power("整机功耗（最大）6W")]),
    exact("NET-10947", "WA2110-GN", WA2110GN, "100/1000M以太网电口，最大功率7W",
          "安装指导附录标题正好是WA2110-GN，以太网电口是100/1000M，最大功率7W。附录没有写1个，没有补口数。没有把100/1000升成10/100/1000。Console不是以太网口。没有并进WA2110-AG。",
          [port("100/1000M以太网电口"), power("最大功率7W")]),
    miss("NET-10948", "WA2200", WA2200,
         "安装手册标题是WA2200系列，规格行是WA2210-AG、WA2220-AG等具体型号，没有正好是WA2200的规格列。没有抄系列里某一款的口数或功耗。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10949", "WA2210", WLAN,
         "打开的安装指导是WA2210-AG、WA2210E-GE和WA2210X-GE，不是整串WA2210。后缀没有去掉，也没有并进WA2210-AG或WA2210X-G，更没有抄那两款的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-10950", "WA2210-AG", WA2200, "以太网口，产品功耗8W",
          "安装手册规格行正好是WA2210-AG，产品功耗8W。接口表写的是以太网口，没有写速率，没有补速率。指示灯也没有写速率。V1.01同一型号没有另写功耗，没有对不上。没有并进WA2210或WA2210X-G。",
          [port("以太网口"), power("产品功耗8W")]),
    exact("NET-10951", "WA2210X-G", WA2200, "10/100BASE-TX以太网口，100BASE-FX光口，产品功耗8W",
          "安装手册规格行正好是WA2210X-G，产品功耗8W。室外型指示灯写了10/100BASE-TX和100BASE-FX。光口按页面原文写入，没有另算成额外固定口以外的口。V1.01同一型号指示灯也是10/100BASE-TX。没有并进WA2210或WA2210-AG。",
          [port("10/100BASE-TX以太网口，100BASE-FX光口"), power("产品功耗8W")]),
    exact("NET-10952", "WA2220-AG", WA2200, "以太网口，产品功耗10W",
          "安装手册规格行正好是WA2220-AG，产品功耗10W。接口表写的是以太网口，没有写速率，没有补速率。没有并进WA2220E-AG、WA2220X-AG或WA2220X-AGP。",
          [port("以太网口"), power("产品功耗10W")]),
    exact("NET-10953", "WA2220E-AG", WA2200, "以太网口，10M/100M，产品功耗10W",
          "安装手册规格行正好是WA2220E-AG，产品功耗10W。SPEED指示灯写了以太网口处于100M或10M工作状态。接口表没有另写速率，按指示灯原文写入10M/100M。没有并进WA2220-AG、WA2220X-AG或WA2220X-AGP。",
          [port("以太网口，10M/100M"), power("产品功耗10W")]),
    exact("NET-10954", "WA2220X-AG", WA2200, "10/100BASE-TX以太网口，100BASE-FX光口，产品功耗10W",
          "安装手册规格行正好是WA2220X-AG，产品功耗10W。室外型指示灯写了10/100BASE-TX和100BASE-FX。光口按页面原文写入。没有并进WA2220-AG、WA2220E-AG或WA2220X-AGP。",
          [port("10/100BASE-TX以太网口，100BASE-FX光口"), power("产品功耗10W")]),
    exact("NET-10955", "WA2220X-AGP", WA2200, "10/100BASE-TX以太网口，100BASE-FX光口，产品功耗13W",
          "安装手册规格行正好是WA2220X-AGP，产品功耗13W。室外型指示灯写了10/100BASE-TX和100BASE-FX。光口按页面原文写入。没有并进WA2220-AG、WA2220E-AG或WA2220X-AG。",
          [port("10/100BASE-TX以太网口，100BASE-FX光口"), power("产品功耗13W")]),
    miss("NET-10956", "WA2600", WA2610AGN,
         "安装手册标题是WA2600系列，规格行是WA2610E-AGN和WA2620E-AGN，没有正好是WA2600的规格列。没有抄系列里某一款的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10957", "WA2610", WLAN,
         "打开的安装指导是WA2610-GNE、WA2610H-GN、WA2610i-GN和WA2610X，不是整串WA2610。后缀没有去掉，也没有并进这些型号，更没有抄它们的口数。中关村检索打开的是WA2610H-GN和WA2610i-GN，没有并进。京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-10958", "WA2610E", WA2610E, "1个10/100/1000M以太网电口，最大功耗12.95W",
          "安装指导附录标题正好是WA2610E，接口是1个10/100/1000M以太网电口。安装正文同一型号最大功耗12.95W。Console和天馈口不是以太网口。没有并进WA2610、WA2610E-AGN、WA2610E-F或WA2610-GNE。",
          [port("1个10/100/1000M以太网电口"), power("最大功耗12.95W")]),
    exact("NET-10959", "WA2610E-AGN", WA2610AGN, "以太网口(电口)，10/100M、1000M",
          "安装手册规格行正好是H3C WA2610E-AGN，外形210 mm×150 mm×35 mm，重量1.2kg。接口表写的是以太网口(电口)，没有写1个，没有补口数。指示灯写了10/100M和1000M。这一页没有写功耗，没有抄WA2610E或WA2610-GNE的12.95W。35mm没有写成U。没有并进WA2610E、WA2610E-F或WA2610-GNE。",
          [port("以太网口(电口)，10/100M、1000M")]),
    miss("NET-10960", "WA2610E-F", WLAN,
         "打开的页面是WA2610E-F-FIT，不是整串WA2610E-F。FIT后缀没有去掉，也没有并进WA2610E或WA2610E-AGN，更没有抄它们的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-10961", "WA2610-GNE", WA2610GNE, "1个10/100/1000M以太网电口，最大功率12.95W",
          "安装指导标题正好是WA2610-GNE，接口是1个10/100/1000M以太网电口，最大功率12.95W。WA2610E-GNE不是这一串，没有并进。没有并进WA2610、WA2610E或WA2610E-AGN。",
          [port("1个10/100/1000M以太网电口"), power("最大功率12.95W")]),
    exact("NET-10962", "WA2610H-GN", WA2610HGN, "LAN1、LAN2、Uplink",
          "快速入门标题正好是WA2610H-GN，接口是LAN1、LAN2、Uplink。这一页没有写速率，没有补速率。中关村索引页写了10/100，官网已有这一款，没有用三方页补速率。电话口不是以太网口。H2.0和FIT标题不是库内整串，没有并进。没有并进WA2610H-LI或WA2610i-GN。",
          [port("LAN1、LAN2、Uplink")]),
    exact("NET-10963", "WA2610H-LI", WA2610HLI, "正面2个10/100Mbps自协商以太网口，背面1个上行口（10/100Mbps自协商以太网口），整机功耗<7W",
          "产品页标题正好是WA2610H-LI，正面2个10/100Mbps自协商以太网口，背面1个上行口（10/100Mbps自协商以太网口），整机功耗<7W。电话接口和Micro USB不是以太网口。页面没有标WAN或LAN以外的拆分，上行口按原文写入。无线彩页是对比页，没有采用。WA2610H安装指导标题不是WA2610H-LI，没有抄那一页。没有并进WA2610H-GN。",
          [port("正面2个10/100Mbps自协商以太网口，背面1个上行口（10/100Mbps自协商以太网口）"), power("整机功耗<7W")]),
    exact("NET-10964", "WA2610i-GN", WA2610IGN, "1个10/100/1000M以太网电口，最大功率12.95W",
          "安装指导附录标题正好是WA2610i-GN，接口是1个10/100/1000M以太网电口，最大功率12.95W。协议行没有写802.3ab，接口句已经写了10/100/1000M，没有因此待核。Console不是以太网口。没有并进WA2610、WA2610H-GN或WA2610X。",
          [port("1个10/100/1000M以太网电口"), power("最大功率12.95W")]),
    exact("NET-10965", "WA2610X", WA2610X, "ETH1 10/100/1000BASE-TX，ETH2 1000BASE-FX，整机功耗6W（待机）~28W（最大）",
          "安装指导附录标题正好是WA2610X，ETH1是10/100/1000BASE-TX，ETH2是1000BASE-FX，整机功耗6W（待机）~28W（最大）。前视图没有自行分成WAN和LAN。没有并进WA2610或WA2610i-GN。",
          [port("ETH1 10/100/1000BASE-TX，ETH2 1000BASE-FX"), power("整机功耗6W（待机）~28W（最大）")]),
    exact("NET-10966", "WA2612", WA2612, "1个10/100/1000M以太网电口，最大功率12.95W",
          "安装指导附录标题正好是WA2612，接口是1个10/100/1000M以太网电口，最大功率12.95W。WA2612(H2.0)不是库内整串，没有拿来对比。Console不是以太网口。没有并进WA2610或WA2620。",
          [port("1个10/100/1000M以太网电口"), power("最大功率12.95W")]),
    exact("NET-10967", "WA2620", WA2620, "1个10/100/1000M以太网电口，最大功率12.95W",
          "安装指导附录标题正好是WA2620，接口是1个10/100/1000M以太网电口。安装正文同一型号最大功率12.95W，重量500.5g。没有并进WA2620-AGN、WA2620-AGN-C或WA2620E。",
          [port("1个10/100/1000M以太网电口"), power("最大功率12.95W")]),
    exact("NET-10968", "WA2620-AGN", WA2620AGN, "1个10/100/1000M以太网电口，最大功率12.95W",
          "安装指导附录标题正好是WA2620-AGN，接口是1个10/100/1000M以太网电口，最大功率12.95W。Console不是以太网口。没有并进WA2620、WA2620-AGN-C或WA2620E。",
          [port("1个10/100/1000M以太网电口"), power("最大功率12.95W")]),
    exact("NET-10969", "WA2620-AGN-C", WA2620AGNC, "1个10/100/1000M以太网电口，最大功率12.95W",
          "安装指导标题正好是WA2620-AGN-C，接口是1个10/100/1000M以太网电口，最大功率12.95W。没有并进WA2620、WA2620-AGN或WA2620E。",
          [port("1个10/100/1000M以太网电口"), power("最大功率12.95W")]),
    exact("NET-10970", "WA2620E", WA2620E, "1个10/100/1000M以太网电口，最大功耗12.95W",
          "安装指导附录标题正好是WA2620E，接口是1个10/100/1000M以太网电口。安装正文同一型号最大功耗12.95W。没有并进WA2620、WA2620-AGN或WA2620-AGN-C。",
          [port("1个10/100/1000M以太网电口"), power("最大功耗12.95W")]),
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
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 25, "仍未找到": 14, "待核": 11}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 44:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47490:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47490).model != "SR6605-F":
        raise RuntimeError("47490")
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
    if unmapped(db) != 5975:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47490, True):
        raise RuntimeError(sequence)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id:
            raise RuntimeError((standard_id, item.spec_product_id))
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
    if kept_fields[47477] != (("机箱高度", "4RU"),):
        raise RuntimeError(kept_fields[47477])
    if kept_fields[47478] != (("端口", "2个QSFP+口"),):
        raise RuntimeError(kept_fields[47478])
    if kept_fields[47479] != (("机箱高度", "4RU"),):
        raise RuntimeError(kept_fields[47479])
    if kept_fields[47480] != (("机箱高度", "13RU"),):
        raise RuntimeError(kept_fields[47480])
    if kept_fields[47481] != (("机箱高度", "5RU"),):
        raise RuntimeError(kept_fields[47481])
    if kept_fields[47482] != (("机箱高度", "2RU"),):
        raise RuntimeError(kept_fields[47482])
    if kept_fields[47483] != (("端口", "16个千兆以太电口，8个千兆以太光口"),):
        raise RuntimeError(kept_fields[47483])
    if kept_fields[47484] != (("端口", "16个千兆以太电口，8个千兆以太光口"),):
        raise RuntimeError(kept_fields[47484])
    if kept_fields[47485] != (("端口", "14个10/100/1000BASE-T，12个1000BASE-X，4个10GBASE-R"), ("设备功耗", "整机最大功耗 180W")):
        raise RuntimeError(kept_fields[47485])
    if kept_fields[47486] != (("端口", "2个10/100Mbps自协商以太网口"),):
        raise RuntimeError(kept_fields[47486])
    if kept_fields[47488] != (("端口", "48口，10/100Mbps"), ("设备功耗", "最大功率24W")):
        raise RuntimeError(kept_fields[47488])
    if kept_fields[47489] != (("机箱高度", "5RU"),):
        raise RuntimeError(kept_fields[47489])
    if kept_fields[47490] != (("机箱高度", "7RU"),):
        raise RuntimeError(kept_fields[47490])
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
    if new_ids != list(range(47491, 47516)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47491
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
    if unmapped(db) != 5950:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47515, True):
        raise RuntimeError("sequence")
    for standard_id, spec_id in SKIP.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError(standard_id)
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
    if detail.cell(6868, 2).value != "NET-10897" or detail.cell(6868, 4).value != "SR6608" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 403 or pending.cell(403, 2).value != "NET-10870" or last_filled(third_sheet) != 647 or third_sheet.cell(647, 2).value != "NET-10877" or alias.max_row != 40 or last_filled(params) != 9495:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9495, 2).value != "NET-10896":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6868,)}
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
    if detail.cell(6868, 2).value != "NET-10897" or detail.cell(6869, 2).value != "NET-10898" or detail.cell(6918, 2).value != "NET-10970" or detail.cell(6919, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 414 or pending.cell(404, 2).value != "NET-10899" or pending.cell(414, 2).value != "NET-10938":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9539 or params.cell(9496, 2).value != "NET-10898" or params.cell(9539, 2).value != "NET-10970":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 647 or third_sheet.cell(647, 2).value != "NET-10877" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6918"
    params.auto_filter.ref = "A1:H9539"
    pending.auto_filter.ref = "A1:F414"
    third_sheet.auto_filter.ref = "A1:H647"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 25，系列级参数 0，三方 0，仍未找到 14，待核 11，并入别名 0。口数和机架高度只抄标题正好是这一款的那一栏。方括号、后缀和系列名没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 25, 0, 0, 14, 11, 0)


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

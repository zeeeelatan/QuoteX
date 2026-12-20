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
BATCH = "网络规格补采20261218-b142"
START = 6969
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47487))
    + [47488, 47489, 47490] + list(range(47491, 47508)) + list(range(47509, 47516))
    + list(range(47516, 47533))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508]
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
    "NET-10870", "NET-10878", "NET-10895", "NET-10897", "NET-10899",
    "NET-10929", "NET-10930", "NET-10931", "NET-10932", "NET-10933",
    "NET-10934", "NET-10935", "NET-10936", "NET-10937", "NET-10938",
    "NET-10963", "NET-10995", "NET-11025",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533))
SKIP = {
    "NET-11104": 43789, "NET-11110": 43790, "NET-11111": 43791, "NET-11114": 43792,
    "NET-11116": 43793, "NET-11119": 43794, "NET-11120": 43795, "NET-11123": 43796,
    "NET-11124": 43797, "NET-11126": 43798, "NET-11129": 43799, "NET-11131": 43800,
    "NET-11135": 43801, "NET-11136": 43818, "NET-11137": 43802, "NET-11138": 43803,
    "NET-11141": 43804, "NET-11148": 43757, "NET-11149": 43816, "NET-11150": 43819,
    "NET-11151": 43805, "NET-11152": 43758, "NET-11160": 42466, "NET-11161": 42467,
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


WLAN = "https://www.h3c.com/cn/Partner/Business___SMB_Area/Service/Doc_Center/Wlan/"
WAP611H = "https://www.h3c.com/cn/Products_And_Solution/SMB/products/XB/Wlan/M_AP/WAP611H/"
WAP611HG = "https://www.h3c.com/cn/Products_And_Solution/SMB/products/XB/Wlan/M_AP/WAP611H-G/"
WAP611HU = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/Terminator/FT/WAP611H-U/"
WAP621 = "http://www.h3c.com/cn/d_201502/853916_30005_0.htm"
WAP622 = "https://www.h3c.com/cn/Products_And_Solution/SMB/products/XB/Wlan/Ordinary_AP/WAP622/"
WAP622H = "https://www.h3c.com/cn/d_202310/1954957_30005_0.htm"
WAP622HG = "https://www.h3c.com/cn/Products_And_Solution/SMB/products/XB/Wlan/M_AP/WAP622H/"
WAP622HU = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/Terminator/FT/WAP622H-U/Home/Detail_Material_List/Specifications/"
WAP622U = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/Terminator/FT/WAP622-U/"
WAP632H = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/ANGEL/H3C_WAP632H/"
WAP712X = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/Outdoor_AP/WAP712X/"
WAP722S = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/Ordinary_AP/WAP722S/"
WAP722SHI = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/Ordinary_AP/WAP722S-HI/"
WAP811H = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/ANGEL/WAP811H/"
WAP812 = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/ANGEL/WAP812/"
WAP822 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/Ordinary_AP/WAP822/"
WAP822H = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/ANGEL/WAP822H/"
WAS120 = "http://www.h3c.com/cn/d_201706/999358_30005_0.htm"
WB2320 = "http://www.h3c.com/cn/d_200902/626688_30005_0.htm"
Z711HFIT = "https://detail.zol.com.cn/1344/1343247/param.shtml"
Z711HG = "https://detail.zol.com.cn/1233/1232566/param.shtml"
Z711HGFIT = "https://detail.zol.com.cn/1399/1398663/param.shtml"
Z711HW = "https://detail.zol.com.cn/1233/1232570/param.shtml"
Z711HWFIT = "https://detail.zol.com.cn/1399/1398665/param.shtml"
Z712CFIT = "https://detail.zol.com.cn/1232/1231360/param.shtml"
Z712CGREEN = "https://detail.zol.com.cn/1344/1343330/param.shtml"
Z712CHIFIT = "https://detail.zol.com.cn/1344/1343294/param.shtml"
Z712CLGFIT = "https://detail.zol.com.cn/1344/1343304/param.shtml"
Z712CLSFIT = "https://detail.zol.com.cn/1344/1343300/param.shtml"
Z712HFIT = "https://detail.zol.com.cn/1232/1231366/param.shtml"
Z722FIT = "https://detail.zol.com.cn/1232/1231372/param.shtml"
Z722EFIT = "https://detail.zol.com.cn/1232/1231376/param.shtml"
Z722EW2 = "https://detail.zol.com.cn/1232/1231377/param.shtml"
Z722HFIT = "https://detail.zol.com.cn/1232/1231381/param.shtml"
Z722SFIT = "https://detail.zol.com.cn/1232/1231380/param.shtml"
Z722XW2 = "https://detail.zol.com.cn/1232/1231382/param.shtml"
Z723W2 = "https://detail.zol.com.cn/1232/1231385/param.shtml"
PCON204 = "https://product.pconline.com.cn/wireless_router/h3c/182823_detail.html"
PANEL = "正面：2个10/100Mbps 自协商以太网口，1个电话接口；背面：1个上行口（10/100Mbps 自协商以太网口），1个电话透传接口"
ROWS = [
    miss("NET-11089", "WAP602n", WLAN,
         "新华三官网检索没有打开正好是WAP602n的规格列。没有并进SMB-WAP602N。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11090", "WAP611", WLAN,
         "新华三官网检索没有打开正好是WAP611的规格列。没有并进WAP611H、WAP611H-G、WAP611H-U或WAP611-U。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11091", "WAP611H", WAP611H,
           "产品页规格列正好是WAP611H，正面1个10/100Mbps自协商以太网口，背面1个10/100Mbps自协商以太网口上行口，整机功耗≤6W，工作温度-10ºC～50ºC。安装指导同一型号功耗≤6W，工作环境温度0°C～40°C。两份官网文档同一栏温度对不上，整条待核，口数和功耗没有写入。没有并进WAP611、WAP611H-G、WAP611H-U或WAP611-U。"),
    exact("NET-11092", "WAP611H-G", WAP611HG, "正面1个10/100Mbps、背面1个10/100Mbps上行口，整机功耗≤6W",
          "产品页规格列正好是WAP611H-G，正面1个10/100Mbps自协商以太网口，背面1个10/100Mbps自协商以太网口上行口（PoE受电），整机功耗≤6W。文档中心没有打开这一款自己的安装指导，没有拿WAP611H安装指导对比。没有并进WAP611、WAP611H、WAP611H-U或WAP611-U。",
          [port("正面：1个10/100Mbps 自协商以太网口；背面：1个10/100Mbps 自协商以太网口上行口（PoE受电）"), power("整机功耗≤6W")]),
    exact("NET-11093", "WAP611H-U", WAP611HU, "正面1个10/100Mbps、背面1个10/100Mbps上行口，整机功耗<6W",
          "产品页规格列正好是WAP611H-U，正面1个10/100Mbps自协商以太网口，背面1个10/100Mbps自协商以太网口上行口，整机功耗<6W。供电12V不是整机功耗。文档中心没有打开这一款自己的安装指导。没有并进WAP611、WAP611H、WAP611H-G或WAP611-U。",
          [port("正面：1个10/100Mbps 自协商以太网口；背面：1个10/100Mbps 自协商以太网口上行口"), power("整机功耗<6W")]),
    miss("NET-11094", "WAP611-U", WLAN,
         "新华三官网检索没有打开正好是WAP611-U的规格列。U没有去掉，也没有并进WAP611、WAP611H、WAP611H-G或WAP611H-U。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-11095", "WAP621", WAP621, "1个10/100/1000M以太网电口，最大功率12.95W",
          "安装指导正文写明H3C WAP621无线接入点，对外接口是1个10/100/1000M以太网电口。基本配置表最大功率12.95W。适配器输出+48V 0.35A不是整机功耗。Console不是以太网口。标题是WAP621系列，正文点名的是WAP621。",
          [port("1个10/100/1000M以太网电口"), power("最大功率12.95W")]),
    exact("NET-11096", "WAP622", WAP622, "1个10/100/1000Mbps上行口，整机功耗≤11.5W",
          "产品页规格列正好是WAP622，上行1个10/100/1000Mbps自协商以太网口上行口（PoE受电），整机功耗≤11.5W，工作温度-10ºC～55ºC。安装指导同一型号功耗≤11.5W，工作环境温度-10°C～55°C，附录GE接口是10/100/1000M以太网电口。Console不是以太网口。没有并进WAP622H、WAP622H-G、WAP622H-U或WAP622-U。",
          [port("上行：1个10/100/1000Mbps 自协商以太网口上行口（PoE受电）"), power("整机功耗≤11.5W")]),
    review("NET-11097", "WAP622H", WAP622H,
           "安装指导规格行正好是WAP622H，功耗≤8.64W。产品页标题是WAP622H，规格表头是WAP622H/WAP622H-G，整机功耗≤8W。两份官网文档同一栏功耗对不上，整条待核，口数和功耗没有写入。斜杠表头没有单独抄到WAP622H。没有并进WAP622、WAP622H-G、WAP622H-U或WAP622-U。"),
    review("NET-11098", "WAP622H-G", WAP622HG,
           "产品页规格表头是WAP622H/WAP622H-G，不是库内整串，表内写正面和背面都是10/100/1000Mbps。中关村参数页标题正好是H3C WAP622H-G，网络接口是正面和背面10/100Mbps。两份文档同一栏口速率对不上，整条待核，没有写入。G没有去掉，也没有并进WAP622H。"),
    exact("NET-11099", "WAP622H-U", WAP622HU, "正面1个10/100/1000Mbps、背面1个10/100/1000Mbps上行口，整机功耗<8W",
          "产品规格页规格列正好是WAP622H-U，正面1个10/100/1000Mbps自协商以太网口，背面1个10/100/1000Mbps自协商以太网口上行口（PoE受电），整机功耗<8W。供电12V不是整机功耗。文档中心没有打开这一款自己的安装指导。没有并进WAP622、WAP622H、WAP622H-G或WAP622-U。",
          [port("正面：1个10/100/1000Mbps 自协商以太网口；背面：1个10/100/1000Mbps 自协商以太网口上行口（PoE受电）"), power("整机功耗<8W")]),
    exact("NET-11100", "WAP622-U", WAP622U, "1个10/100/1000Mbps上行口，整机功耗≤11.5W",
          "产品页规格列正好是WAP622-U，以太网接口是1个10/100/1000Mbps自协商以太网口上行口（24V网口受电），整机功耗≤11.5W。24V不是整机功耗。Console不是以太网口。文档中心没有打开这一款自己的安装指导。没有并进WAP622、WAP622H、WAP622H-G或WAP622H-U。",
          [port("1个10/100/1000Mbps 自协商以太网口上行口（24V 网口受电）"), power("整机功耗≤11.5W")]),
    miss("NET-11101", "WAP632", WLAN,
         "新华三官网检索没有打开正好是WAP632的规格列。没有并进WAP632H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-11102", "WAP632H", WAP632H, "正面1个10/100/1000Mbps、背面1个10/100/1000Mbps上行口，整机功耗<8W",
          "产品页规格列正好是WAP632H，正面1个10/100/1000Mbps自协商以太网口，背面1个10/100/1000Mbps自协商以太网口上行口（PoE受电），整机功耗<8W，工作温度0ºC～40ºC。安装指导同一型号功耗≤8W，工作环境温度0°C～40°C，附录Uplink和LAN都是10/100/1000M以太网电口。口数对得上。没有并进WAP632。",
          [port("正面：1个10/100/1000Mbps 自协商以太网口；背面：1个10/100/1000Mbps 自协商以太网口上行口（PoE受电）"), power("整机功耗<8W")]),
    miss("NET-11103", "WAP711", WLAN,
         "新华三官网检索没有打开正好是WAP711的规格列。没有并进WAP711H、WAP711H-FIT、WAP711H-G、WAP711H-G-FIT、WAP711H-W或WAP711H-W-FIT，也没有抄已有规格的WAP711H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-11105", "WAP711H-FIT", Z711HFIT, PANEL,
          "中关村参数页标题正好是H3C WAP711H-FIT，其它接口写正面2个10/100Mbps自协商以太网口和背面1个上行口。电话接口、电话透传接口和Micro USB不是以太网口。电源功率没有当成整机功耗。官网规格列是WAP711H，FIT没有去掉，没有抄已有规格的WAP711H。没有并进WAP711、WAP711H-G、WAP711H-G-FIT、WAP711H-W或WAP711H-W-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port(PANEL)], "中关村在线"),
    third("NET-11106", "WAP711H-G", Z711HG, PANEL,
          "中关村参数页标题正好是H3C WAP711H-G，网络接口写正面2个10/100Mbps自协商以太网口和背面1个上行口。电话接口和USB不是以太网口。电源功率没有当成整机功耗。官网规格列是WAP711H，G没有去掉，没有抄已有规格的WAP711H。没有并进WAP711、WAP711H-FIT、WAP711H-G-FIT、WAP711H-W或WAP711H-W-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port(PANEL)], "中关村在线"),
    third("NET-11107", "WAP711H-G-FIT", Z711HGFIT, PANEL,
          "中关村参数页标题正好是H3C WAP711H-G-FIT，其它接口写正面2个10/100Mbps自协商以太网口和背面1个上行口。电话接口、电话透传接口和Micro USB不是以太网口。电源功率没有当成整机功耗。FIT和G没有去掉，没有抄已有规格的WAP711H。没有并进WAP711、WAP711H-FIT、WAP711H-G、WAP711H-W或WAP711H-W-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port(PANEL)], "中关村在线"),
    third("NET-11108", "WAP711H-W", Z711HW, PANEL,
          "中关村参数页标题正好是H3C WAP711H-W，网络接口写正面2个10/100Mbps自协商以太网口和背面1个上行口。电话接口和USB不是以太网口。电源功率没有当成整机功耗。官网规格列是WAP711H，W没有去掉，没有抄已有规格的WAP711H。没有并进WAP711、WAP711H-FIT、WAP711H-G、WAP711H-G-FIT或WAP711H-W-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port(PANEL)], "中关村在线"),
    third("NET-11109", "WAP711H-W-FIT", Z711HWFIT, PANEL,
          "中关村参数页标题正好是H3C WAP711H-W-FIT，其它接口写正面2个10/100Mbps自协商以太网口和背面1个上行口。电话接口、电话透传接口和Micro USB不是以太网口。电源功率没有当成整机功耗。FIT和W没有去掉，没有抄已有规格的WAP711H。没有并进WAP711、WAP711H-FIT、WAP711H-G、WAP711H-G-FIT或WAP711H-W。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port(PANEL)], "中关村在线"),
    third("NET-11112", "WAP712C-FIT", Z712CFIT, "1个10/100/1000M以太网口",
          "中关村参数页标题正好是H3C WAP712C-FIT，网络接口是1个10/100/1000M以太网口。Console不是以太网口。电源功率没有当成整机功耗。官网安装指导规格行是WAP712C，FIT没有去掉，没有抄已有规格的WAP712C。没有并进WAP712、WAP712C-GREEN-FIT、WAP712C-HI-FIT、WAP712C-LI-G-FIT或WAP712C-LI-S-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1个10/100/1000M以太网口")], "中关村在线"),
    miss("NET-11113", "WAP712C-GREEN-FIT", Z712CGREEN,
         "中关村参数页标题正好是H3C WAP712C-GREEN-FIT，页面没有写网络接口，只写了1个Console口。Console不是以太网口。没有抄已有规格的WAP712C，也没有并进WAP712C-FIT、WAP712C-HI-FIT、WAP712C-LI-G-FIT或WAP712C-LI-S-FIT。GREEN和FIT没有去掉。太平洋检索没有打开这一款的参数页，京东打开是验证页。"),
    third("NET-11115", "WAP712C-HI-FIT", Z712CHIFIT, "1个1000M以太网口",
          "中关村参数页标题正好是H3C WAP712C-HI-FIT，网络接口是1个1000M以太网口。Console不是以太网口。电源功率没有当成整机功耗。官网安装指导规格行是WAP712C-HI，FIT没有去掉，没有抄已有规格的WAP712C-HI。没有并进WAP712C-FIT、WAP712C-GREEN-FIT、WAP712C-LI-G-FIT或WAP712C-LI-S-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1个1000M以太网口")], "中关村在线"),
    third("NET-11117", "WAP712C-LI-G-FIT", Z712CLGFIT, "1个1000M以太网口",
          "中关村参数页标题正好是H3C WAP712C-LI-G-FIT，网络接口是1个1000M以太网口。Console不是以太网口。电源功率没有当成整机功耗。LI、G和FIT没有去掉，没有抄已有规格的WAP712C-LI。没有并进WAP712C-FIT、WAP712C-GREEN-FIT、WAP712C-HI-FIT或WAP712C-LI-S-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1个1000M以太网口")], "中关村在线"),
    third("NET-11118", "WAP712C-LI-S-FIT", Z712CLSFIT, "1个1000M以太网口",
          "中关村参数页标题正好是H3C WAP712C-LI-S-FIT，网络接口是1个1000M以太网口。Console不是以太网口。电源功率没有当成整机功耗。LI、S和FIT没有去掉，没有抄已有规格的WAP712C-LI。没有并进WAP712C-FIT、WAP712C-GREEN-FIT、WAP712C-HI-FIT或WAP712C-LI-G-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1个1000M以太网口")], "中关村在线"),
    third("NET-11121", "WAP712H-FIT", Z712HFIT, PANEL,
          "中关村参数页标题正好是H3C WAP712H-FIT，网络接口写正面2个10/100Mbps自协商以太网口和背面1个上行口。电话接口和Micro USB不是以太网口。电源功率没有当成整机功耗。FIT没有去掉，没有抄已有规格的WAP712H。没有并进WAP712。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port(PANEL)], "中关村在线"),
    review("NET-11122", "WAP712X", WAP712X,
           "产品页规格列正好是WAP712X，10/100/1000M以太网口2，功耗≤12W，工作温度-20ºC～55ºC。安装指导同一型号功耗≤12W，工作环境温度-30ºC～65ºC，附录GE1和GE2都是10/100/1000M以太网电口。两份官网文档同一栏温度对不上，整条待核，口数和功耗没有写入。没有并进WAP712。"),
    third("NET-11125", "WAP722E-FIT", Z722EFIT, "2个1000M以太网口",
          "中关村参数页标题正好是H3C WAP722E-FIT，网络接口是2个1000M以太网口。USB不是以太网口。电源功率没有当成整机功耗。FIT没有去掉，没有抄已有规格的WAP722E。没有并进WAP722-FIT、WAP722E-W2-FIT、WAP722H-FIT、WAP722S-FIT、WAP722S-GREEN-FIT、WAP722S-HI或WAP722X-W2-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("2个1000M以太网口")], "中关村在线"),
    third("NET-11127", "WAP722E-W2-FIT", Z722EW2, "2个1000M以太网口",
          "中关村参数页标题正好是H3C WAP722E-W2-FIT，网络接口是2个1000M以太网口。Console不是以太网口。电源功率没有当成整机功耗。W2和FIT没有去掉，没有抄已有规格的WAP722E-W2。没有并进WAP722-FIT、WAP722E-FIT、WAP722H-FIT、WAP722S-FIT、WAP722S-GREEN-FIT、WAP722S-HI或WAP722X-W2-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("2个1000M以太网口")], "中关村在线"),
    third("NET-11128", "WAP722-FIT", Z722FIT, "2个1000M以太网口",
          "中关村参数页标题正好是H3C WAP722-FIT，网络接口是2个1000M以太网口。USB不是以太网口。电源功率没有当成整机功耗。FIT没有去掉，没有抄已有规格的WAP722。没有并进WAP722E-FIT、WAP722E-W2-FIT、WAP722H-FIT、WAP722S-FIT、WAP722S-GREEN-FIT、WAP722S-HI或WAP722X-W2-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("2个1000M以太网口")], "中关村在线"),
    third("NET-11130", "WAP722H-FIT", Z722HFIT, "侧面4个10/100/1000Mbps、背面1个10/100/1000Mbps上行口",
          "中关村参数页标题正好是H3C WAP722H-FIT，网络接口写侧面4个10/100/1000Mbps自协商以太网口和背面1个上行口。RJ45透传接口和USB不是以太网口。电源功率没有当成整机功耗。FIT没有去掉，没有抄已有规格的WAP722H。没有并进WAP722-FIT、WAP722E-FIT、WAP722E-W2-FIT、WAP722S-FIT、WAP722S-GREEN-FIT、WAP722S-HI或WAP722X-W2-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("侧面：4个10/100/1000Mbps 自协商以太网口；背面：1个上行口（10/100/1000Mbps 自协商以太网口）")], "中关村在线"),
    third("NET-11132", "WAP722S-FIT", Z722SFIT, "1个1000M以太网口",
          "中关村参数页标题正好是H3C WAP722S-FIT，网络接口是1个1000M以太网口。电源功率没有当成整机功耗。FIT没有去掉，没有抄已有规格的WAP722S。没有并进WAP722-FIT、WAP722E-FIT、WAP722E-W2-FIT、WAP722H-FIT、WAP722S-GREEN-FIT、WAP722S-HI或WAP722X-W2-FIT。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1个1000M以太网口")], "中关村在线"),
    review("NET-11133", "WAP722S-GREEN-FIT", WAP722S,
           "产品页规格列正好是WAP722S-GREEN-FIT，1000M以太网口1个，整机功耗12.95W。同一页特点写全速率全特性能够满足标准POE供电（低于12.95W）。小于号和没有小于号的功耗数字对不上，整条待核，口数和功耗没有写入。GREEN和FIT没有去掉，没有并进WAP722S-FIT或WAP722S-HI，也没有抄已有规格的WAP722S。"),
    review("NET-11134", "WAP722S-HI", WAP722SHI,
           "产品页规格列正好是WAP722S-HI，1000M以太网口1个，整机功耗≤12.95W。安装指导同一型号功耗≤12.95W，附录GE接口是10M/100M/1000M以太网电口。两份官网文档同一栏口速率对不上，整条待核，口数和功耗没有写入。HI没有去掉，没有并进WAP722S-FIT或WAP722S-GREEN-FIT，也没有抄已有规格的WAP722S。"),
    third("NET-11139", "WAP722X-W2-FIT", Z722XW2, "1个10/100/1000M以太网口，1个1000M SFP光接口",
          "中关村参数页标题正好是H3C WAP722X-W2-FIT，网络接口是1个10/100/1000M以太网口和1个1000M SFP光接口。Console和IoT接口不是以太网口。电源功率没有当成整机功耗。W2和FIT没有去掉，没有抄已有规格的WAP722X-W2或WAP722XS-W2。没有并进WAP722-FIT、WAP722E-FIT、WAP722E-W2-FIT、WAP722H-FIT、WAP722S-FIT、WAP722S-GREEN-FIT或WAP722S-HI。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1个10/100/1000M以太网口，1个1000M SFP光接口")], "中关村在线"),
    miss("NET-11140", "WAP723", WLAN,
         "新华三官网检索没有打开正好是WAP723的规格列。没有并进WAP723-W2-FIT，也没有抄已有规格的WAP723-W2。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-11142", "WAP723-W2-FIT", Z723W2, "1个10/100/1000M以太网口",
          "中关村参数页标题正好是H3C WAP723-W2-FIT，网络接口是1个10/100/1000M以太网口。Console和IoT接口不是以太网口。电源功率没有当成整机功耗。W2和FIT没有去掉，没有抄已有规格的WAP723-W2。没有并进WAP723。太平洋检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1个10/100/1000M以太网口")], "中关村在线"),
    miss("NET-11143", "WAP811", WLAN,
         "新华三官网检索没有打开正好是WAP811的规格列。没有并进WAP811H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-11144", "WAP811H", WAP811H, "正面1个10/100Mbps、背面1个10/100Mbps上行口，整机功耗<6W",
          "产品页规格列正好是WAP811H，正面1个10/100Mbps自协商以太网口，背面1个10/100Mbps自协商以太网口上行口（PoE受电），整机功耗<6W，工作温度0ºC～40ºC。安装指导同一型号功耗≤6W，工作环境温度0°C～40°C，附录Uplink和LAN都是10M/100M以太网电口。口数对得上。没有并进WAP811。",
          [port("正面：1个10/100Mbps 自协商以太网口；背面：1个10/100Mbps 自协商以太网口上行口（PoE受电）"), power("整机功耗<6W")]),
    exact("NET-11145", "WAP812", WAP812, "1个10/100/1000Mbps上行口，整机功耗≤11.5W",
          "产品页规格列正好是WAP812，上行1个10/100/1000Mbps自协商以太网口上行口（PoE受电），整机功耗≤11.5W，工作温度-10ºC～55ºC。安装指导同一型号功耗≤11.5W，工作环境温度-10°C～55°C，附录GE接口是10/100/1000M以太网电口。Console不是以太网口。",
          [port("上行：1个10/100/1000Mbps 自协商以太网口上行口（PoE受电）"), power("整机功耗≤11.5W")]),
    review("NET-11146", "WAP822", WAP822,
           "产品页规格列正好是WAP822，上行1个10/100/1000Mbps自协商以太网口上行口，整机功耗≤11.5W，工作温度0ºC～40ºC。安装指导同一型号功耗≤11.5W，工作环境温度-10°C～55°C。两份官网文档同一栏温度对不上，整条待核，口数和功耗没有写入。没有并进WAP822H。"),
    exact("NET-11147", "WAP822H", WAP822H, "正面1个10/100/1000Mbps、背面1个10/100/1000Mbps上行口，整机功耗<8W",
          "产品页规格列正好是WAP822H，正面1个10/100/1000Mbps自协商以太网口，背面1个10/100/1000Mbps自协商以太网口上行口（PoE受电），整机功耗<8W，工作温度0ºC～40ºC。安装指导同一型号功耗≤8W，工作环境温度0°C～40°C，附录Uplink和LAN都是10M/100M/1000M以太网电口。口数对得上。没有并进WAP822。",
          [port("正面：1个10/100/1000Mbps 自协商以太网口；背面：1个10/100/1000Mbps 自协商以太网口上行口（PoE受电）"), power("整机功耗<8W")]),
    miss("NET-11153", "WAS6100", WLAN,
         "产品页规格列是WAS6108、WAS6124、WAS6124-X、WAS6148及PoE款，没有正好是WAS6100的规格列。没有抄系列里某一款的口数。43.6mm没有写成U。没有并进WAS120或WAS6000。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-11154", "WAS120", WAS120, "24个10/100/1000BASE-T自适应以太网端口，4个千兆SFP口",
          "安装指导附录规格列正好是WAS120，业务端口是24个10/100/1000BASE-T自适应以太网端口和4个千兆SFP口。交流和直流功耗不同，没有写功耗。外形尺寸440×43.6×360 mm，页面没有写U或RU，没有补机架高度。Console不是固定口。没有并进WAS6100或WAS6000。",
          [port("24个10/100/1000BASE-T自适应以太网端口，4个千兆SFP口")]),
    miss("NET-11155", "WAS6000", WLAN,
         "安装指导型号表是WAS6108、WAS6124、WAS6124-X、WAS6148及PoE款，没有正好是WAS6000的规格列。没有抄系列里某一款的口数。没有并进WAS6100或WAS120。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11156", "WB2320X", WLAN,
         "新华三官网检索打开的是WB2320X-AGE，不是整串WB2320X。AGE没有去掉，也没有并进WB2320X-AGE。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-11157", "WB2320X-AGE", WB2320, "以太网电口，以太网光口选配SFP并与电口二选一，产品功耗10W",
          "安装手册规格行正好是WB2320X-AGE，产品功耗10W。接口表写以太网光口选配SFP、与以太网电口二选一，以太网电口遵循IEEE802.3和IEEE802.3u。连接说明写10/100BASE-TX端口。Console、天馈口和电源口不是以太网口。没有并进WB2320X。",
          [port("以太网电口10/100BASE-TX，以太网光口选配SFP、与以太网电口二选一"), power("产品功耗10W")]),
    miss("NET-11158", "WB2360X", WLAN,
         "新华三官网检索打开的是WB2360X-ANP，不是整串WB2360X。ANP没有去掉。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11159", "WB521X", WLAN,
         "文档中心列出Aolynk WB521X、WB521X-E和WB521X-H，打开的手册直链没有落到正好是WB521X的规格栏。没有并进WB521X-E或WB521X-H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-11162", "WBR204g", PCON204, "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "太平洋参数页标题正好是H3C WBR204g，型号格正好是WBR204g，广域网接口1×10/100Mbps WAN口，局域网接口4×10/100Mbps LAN口。页面写了WAN和LAN，按原文写入。新华三文档中心列出的是WBR204g+，加号没有去掉，没有并进WBR204g+。中关村检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1×10/100Mbps WAN口，4×10/100Mbps LAN口")], "太平洋电脑网"),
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
    if counts != {"完全匹配": 12, "三方": 18, "仍未找到": 13, "待核": 7}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 41:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47532:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47532).model != "WAP500ag":
        raise RuntimeError("47532")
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
    if unmapped(db) != 5934:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47532, True):
        raise RuntimeError(sequence)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or item.rack_units is not None:
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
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
    if new_ids != list(range(47533, 47563)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47533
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
    if unmapped(db) != 5904:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47562, True):
        raise RuntimeError("sequence")
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or item.rack_units is not None:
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
    if detail.cell(6968, 2).value != "NET-11088" or detail.cell(6968, 4).value != "WAP500ag" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 417 or pending.cell(417, 2).value != "NET-11025" or last_filled(third_sheet) != 653 or third_sheet.cell(653, 2).value != "NET-11088" or alias.max_row != 40 or last_filled(params) != 9566:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9566, 2).value != "NET-11088":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6968,)}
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
    if detail.cell(6968, 2).value != "NET-11088" or detail.cell(6969, 2).value != "NET-11089" or detail.cell(7018, 2).value != "NET-11162" or detail.cell(7019, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 424 or pending.cell(418, 2).value != "NET-11091" or pending.cell(424, 2).value != "NET-11146":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9607 or params.cell(9567, 2).value != "NET-11092" or params.cell(9607, 2).value != "NET-11162":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 671 or third_sheet.cell(654, 2).value != "NET-11105" or third_sheet.cell(671, 2).value != "NET-11162" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7018"
    params.auto_filter.ref = "A1:H9607"
    pending.auto_filter.ref = "A1:F424"
    third_sheet.auto_filter.ref = "A1:H671"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 12，系列级参数 0，三方 18，仍未找到 13，待核 7，并入别名 0。口数只抄标题正好是这一款的那一栏。FIT、GREEN、HI、LI、G、U、W、W2 和 AGE 没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 12, 0, 18, 13, 7, 0)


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

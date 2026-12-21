"""追加 NET-11502 到 NET-11604 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b146"
START = 7169
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47487))
    + [47488, 47489, 47490] + list(range(47491, 47508)) + list(range(47509, 47516))
    + list(range(47516, 47533))
    + list(range(47533, 47539)) + list(range(47540, 47557)) + [47558] + list(range(47560, 47563))
    + [47563, 47564, 47566, 47567] + list(range(47568, 47591)) + list(range(47591, 47615))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565]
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
    "NET-11091", "NET-11097", "NET-11098", "NET-11102", "NET-11122", "NET-11133", "NET-11134",
    "NET-11144", "NET-11146", "NET-11147",
    "NET-11171", "NET-11172", "NET-11175", "NET-11176", "NET-11177", "NET-11178", "NET-11179",
    "NET-11180", "NET-11181", "NET-11184", "NET-11194", "NET-11195", "NET-11196", "NET-11197",
    "NET-11227",
    "NET-11242", "NET-11266", "NET-11267", "NET-11268", "NET-11269", "NET-11270",
    "NET-11273", "NET-11282", "NET-11288", "NET-11301", "NET-11324",
    "NET-11346", "NET-11360", "NET-11438", "NET-11449", "NET-11452", "NET-11453",
    "NET-11454", "NET-11456", "NET-11457", "NET-11458", "NET-11459", "NET-11480",
    "NET-11495",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563)) + (47563, 47564, 47566, 47567) + tuple(range(47568, 47591)) + tuple(range(47591, 47615))
SKIP = {
    "NET-11503": 42378, "NET-11505": 42379, "NET-11506": 42695, "NET-11507": 42687,
    "NET-11508": 42696, "NET-11509": 42670, "NET-11510": 42514, "NET-11511": 42478,
    "NET-11512": 42474, "NET-11513": 42470, "NET-11514": 42499, "NET-11515": 39234,
    "NET-11516": 39037, "NET-11517": 41154, "NET-11518": 40499, "NET-11519": 40351,
    "NET-11520": 41231, "NET-11521": 41232, "NET-11522": 40641, "NET-11525": 41233,
    "NET-11526": 41234, "NET-11527": 41235, "NET-11528": 41172, "NET-11529": 41236,
    "NET-11530": 41173, "NET-11531": 40837, "NET-11533": 41174, "NET-11534": 41175,
    "NET-11535": 41176, "NET-11536": 40838, "NET-11538": 40839, "NET-11539": 40500,
    "NET-11540": 40347, "NET-11541": 40501, "NET-11542": 40169, "NET-11543": 40642,
    "NET-11544": 41259, "NET-11545": 41253, "NET-11546": 41277, "NET-11547": 41272,
    "NET-11548": 41177, "NET-11549": 41237, "NET-11554": 41381, "NET-11564": 42733,
    "NET-11565": 42734, "NET-11566": 42726, "NET-11567": 42668, "NET-11568": 42521,
    "NET-11569": 42666, "NET-11571": 42380, "NET-11591": 41204, "NET-11597": 41353,
    "NET-11600": 41273,
}
SKIP_RACK = {
    "NET-11515": 1.0, "NET-11516": 1.0, "NET-11517": 1.0, "NET-11518": 1.0,
    "NET-11519": 1.0, "NET-11522": 1.0, "NET-11531": 1.0, "NET-11538": 1.0,
    "NET-11539": 1.0, "NET-11540": 1.0, "NET-11541": 1.0, "NET-11542": 1.0,
    "NET-11543": 1.0, "NET-11591": 1.0, "NET-11597": 1.0, "NET-11600": 1.0,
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


def exact(standard_id, model, brand, url, summary, basis, fields, site, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def third(standard_id, model, brand, url, summary, basis, fields, source):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": source, "site": source,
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


def port(value):
    return ("接口", "端口", value)


def power(value):
    return ("功耗", "设备功耗", value)


def tall(value):
    return ("外观", "机箱高度", value)


FT = "迅捷/FAST"
AV = "亚美亚/AVAYA"
EH = "毅航/EHANGCOM"
NV = "英伟达/Nvidia"
YG = "硬功夫/YGF"
UB = "优倍快/UBNT"
RK = "优科/Ruckus"
UT = "优特普/UTEPO"
UX = "优炫/UXSINO"
DL = "友讯/D-Link"
ROWS = [
    review("NET-11502", "SmartZone 100", RK, "https://webresources.ruckuswireless.com/pdf/datasheets/ds-smartzone-100.pdf",
           "优科彩页标题和订货说明正好写出SmartZone 100，空格留着。规格表Ethernet Ports同时写4个1GbE口和2个10GbE口。订货行P01-S104-XX00是SZ 100 - 4xGE Ports，P01-S124-XX00是SZ 100 - 2x10GE & 4xGE Ports。同一库内整串对应两套口数，整条待核，口数没有写入。Power AC input requirements 250 Watts。Physical Size写了1RU，若写入只放规格正文，空的rack_units不补。没有拆开SmartZone 100，也没有抄已有规格的zd1200或ZoneDirector 1200。"),
    miss("NET-11504", "ZD3050", RK, zol("ZD3050"),
         "优科ZoneDirector 3000彩页订货行是901-3050-XX00 ZoneDirector 3050，不是库内整串ZD3050。没有把ZD3050并进ZoneDirector 3050，也没有去掉空格以外的字符。太平洋打开的是优科ZoneDirector 3050，不是ZD3050。中关村检索没有打开这一款的参数页。" + MISS),
    review("NET-11523", "UTP3-SW1602TS-POE", UT, "https://www.utepo.com/product/detail/165.html",
           "优特普产品页型号正好是UTP3-SW1602TS-POE。规格表下联16*10/100Base-TX RJ-45，上联2*10/100/1000Base-T，SFP写1*10/100/1000Base-X SFP（复用），重量4kg，功耗≤10W（满载），PoE整机最大功率180W。规格书同一型号下联写成16*10/100Base-TX PoE+ RJ-45，SFP写成1*1000Base-X SFP（复用），重量3.8kg。两份官网文档同一栏重量、SFP速率和PoE+写法对不上，整条待核，口数没有写入。复用口没有另算成额外固定口。尺寸442mm*285mm*44mm，页面没有写U或RU。POE没有去掉。没有抄已有规格的UTP3-SW04、UTP3-SW08或UTP3-GSW，也没有并进UTP3-SW2402TS-POE。"),
    review("NET-11524", "UTP3-SW2402TS-POE", UT, "https://www.utepo.com/product/detail/243.html",
           "优特普产品页型号正好是UTP3-SW2402TS-POE。规格表SFP写1*10/100/1000Base-X SFP（复用），特点写1*1000Base-X SFP端口（复用）。规格书同一型号SFP写1*1000Base-X SFP（复用）。产品页规格表和规格书同一栏SFP速率对不上，整条待核，口数没有写入。复用口没有另算成额外固定口。POE没有去掉。没有并进UTP3-SW1602TS-POE，也没有抄已有规格的UTP3-SW04、UTP3-SW08或UTP3-GSW。"),
    review("NET-11532", "UTP7224E-POE-L2", UT, "https://www.utepo.com/product/detail/181.html",
           "优特普产品页标题正好是UTP7224E-POE-L2。页面功耗＜420W（含PoE），PoE整机≤390W，尺寸442mm×255mm×44.5mm，温度-10℃~55℃。说明书同一型号24口PoE列整机≤390W，功耗列450W，尺寸442mm×263mm×44.5mm，温度-10℃～50℃。两份官网文档同一栏尺寸、温度和功耗对不上，整条待核，口数没有写入。POE和L2没有去掉。没有抄已有规格的UTP7224E-L2。"),
    exact("NET-11537", "UTP7516GE-4GF", UT, "https://www.utepo.com/include/upload/kind/file/20190407/UTP7516GE-4GF规格书（中文版）.pdf",
          "16个10/100/1000Base-T以太网端口，4个1000 Base-X SFP光口，功耗<50W",
          "优特普规格书标题和规格列正好是UTP7516GE-4GF。下联端口16个10/100/1000Base-T以太网端口，上联端口4个1000 Base-X SFP光口(Mini-GBIC)，功耗<50W。Console端口和OOB端口不是固定口，没有写入。外形尺寸442mm×320mm×44.5mm，页面没有写U或RU，没有补机架高度。没有找到第二份正好是这一款的官网文档。产品页打开的是UTP7516GE-POE-4GF，没有抄那一款的口数和功耗。POE没有补上。没有并进相近型号。",
          [port("16个10/100/1000Base-T以太网端口，4个1000 Base-X SFP光口(Mini-GBIC)"), power("<50W")], "UTEPO", "network/utepo-utp7516ge-4gf.pdf"),
    miss("NET-11550", "NADS 12208", UX, zol("NADS 12208"),
         "优炫官网只打开新一代应用交付系统NADS的系列介绍，没有写出库内整串NADS 12208。空格留着，没有去掉，也没有并进NADS 12208B、NADS 6208或NADS 6208B。中关村检索没有打开这一款的参数页。" + MISS),
    miss("NET-11551", "NADS 12208B", UX, zol("NADS 12208B"),
         "优炫官网没有打开正好是NADS 12208B的规格列。空格和B都留着，没有并进NADS 12208。中关村检索没有打开这一款的参数页。" + MISS),
    miss("NET-11552", "NADS 6208", UX, zol("NADS 6208"),
         "优炫官网没有打开正好是NADS 6208的规格列。空格留着，没有并进NADS 6208B。中关村检索没有打开这一款的参数页。" + MISS),
    miss("NET-11553", "NADS 6208B", UX, zol("NADS 6208B"),
         "优炫官网没有打开正好是NADS 6208B的规格列。空格和B都留着，没有并进NADS 6208。中关村检索没有打开这一款的参数页。" + MISS),
    third("NET-11555", "AC5300 DIR-895L", DL, "https://detail.zol.com.cn/395/394501/param.shtml",
          "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口",
          "友讯官网和彩页写的是DIR-895L，不是库内整串AC5300 DIR-895L，没有把DIR-895L的口数抄过来。整串没有拆开。中关村参数页标题正好是D-Link AC5300 DIR-895L，网络接口1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口。USB接口不是固定口，没有写入。参数页没有写整机功耗，没有补功耗。产品尺寸417.73×267.72×149.6mm，页面没有写U或RU，没有补机架高度。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口")], "中关村在线"),
    miss("NET-11556", "AirPlus DWL-900AP+", DL, zol("AirPlus DWL-900AP+"),
         "友讯手册标题是D-Link AirPlus DWL-900AP+，不是库内整串AirPlus DWL-900AP+。空格和加号留着，没有拆开。太平洋历史页标题是D-Link DWL-900AP+，不是库内整串。中关村检索没有打开这一款的参数页。" + MISS),
    review("NET-11557", "COVR-2202", DL, "https://www.dlink.com/uk/en/-/media/consumer_products/covr/2202/datasheet/covr_2202_datasheet_en.pdf",
           "友讯彩页标题正好是COVR-2202，大小写没有改。规格表表头是COVR-2200 Technical Specifications，写2 x Gigabit LAN ports和Power Consumption 20 W。规格栏不是库内整串COVR-2202，没有把COVR-2200的口数和功耗写到COVR-2202上。订货行虽有COVR-2202，规格表那一列不是这一款，整条待核。没有并进Covr-3902或Covr-C1203。"),
    review("NET-11558", "Covr-3902", DL, "https://www.dlink.com.cn/home/product?hid=27&id=2964",
           "友讯中国产品页标题正好是Covr-3902，大小写没有改，但页面没有规格表。下载的规格表正文写成COVR-3902，大小写不是库内整串，没有写入。中关村参数页标题正好是D-Link Covr-3902，网络接口暂无数据，没有可写的口数。整条待核。没有并进COVR-2202或Covr-C1203。"),
    third("NET-11559", "Covr-C1203", DL, "https://detail.zol.com.cn/1228/1227729/param.shtml",
          "2个10/100/1000Mbps LAN/WAN复用接口",
          "友讯中国产品页标题是COVR-C1203，大小写不是库内整串Covr-C1203，没有把那一页的口数抄过来。大小写没有改。中关村参数页标题正好是D-Link Covr-C1203，网络接口2个10/100/1000Mbps LAN/WAN复用接口。复用口没有拆成额外的WAN和LAN。电源功率3.5W是电源功率，不是整机功耗，没有写入。产品尺寸107.5×108×51mm，页面没有写U或RU，没有补机架高度。没有并进COVR-2202或Covr-3902。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("2个10/100/1000Mbps LAN/WAN复用接口")], "中关村在线"),
    third("NET-11560", "DAP-1160L", DL, "https://detail.zol.com.cn/352/351533/param.shtml",
          "1个10/100Mbps LAN口",
          "友讯中国产品列表有DAP-1160L，没有打开正好是这一款的规格页。L没有去掉。中关村参数页标题正好是D-Link DAP-1160L，网络接口1个10/100Mbps LAN口。USB2.0不是固定口，没有写入。电源功率最大5W是电源功率，不是整机功耗，没有写入。产品尺寸158×113×54mm，页面没有写U或RU，没有补机架高度。没有并进DAP-1332、DAP-1360或DAP-1360P，也没有抄已有规格的DAP-1665、DAP-2310、DAP-2330、DAP-2553、DAP-2590、DAP-2660或DAP-3690。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("1个10/100Mbps LAN口")], "中关村在线"),
    miss("NET-11561", "DAP-1332", DL, zol("DAP-1332"),
         "友讯官网和support.dlink.com没有打开正好是DAP-1332的规格页。太平洋排行只列出型号，没有打开参数页。没有并进DAP-1360或DAP-1360P。中关村检索没有打开这一款的参数页。" + MISS),
    review("NET-11562", "DAP-1360", DL, "https://www.dlink.com.cn/business/product?hid=7&id=96",
           "友讯中国产品页型号正好是DAP-1360，写One10/100BASE-TX以太网LAN端口，天线两根5dBi，尺寸147.5x113x31.5mm。英国彩页同一型号写One 10/100和Two 2 dBi antennas，尺寸相同。两份官网文档同一栏天线增益对不上，整条待核，口数没有写入。12VDC/0.5A是适配器，不是整机功耗。没有并进DAP-1360P，也没有抄已有规格的DAP接入点。"),
    exact("NET-11563", "DAP-1360P", DL, "https://www.dlink.com.cn/business/product?hid=7&id=2838",
          "One10/100BASE-TX以太网LAN端口",
          "友讯中国产品页型号正好是DAP-1360P。设备接口One10/100BASE-TX以太网LAN端口。页面没有写整机功耗，电源输入12VDC/0.5A是适配器，没有写入功耗。尺寸147.5x113x31.5mm，页面没有写U或RU，没有补机架高度。P没有去掉。没有找到第二份正好是这一款的官网文档。没有抄DAP-1360，也没有抄已有规格的DAP接入点。",
          [port("One10/100BASE-TX以太网LAN端口")], "D-Link"),
    exact("NET-11570", "DAP-3410", DL, "https://www.dlink.com/uk/en/-/media/business_products/dap/dap-3410/datasheet/dap_3410_datasheet_en_eu.pdf",
          "Two 10/100 Ethernet port (one supports PoE)",
          "友讯彩页标题正好是DAP-3410。Device Interfaces写Two 10/100 Ethernet port (one supports PoE)。英国产品页同一型号写2 x Fast Ethernet LAN，口数一致。Power Input 48 V 0.5 A是输入，不是整机功耗，没有写入。Dimensions 48 x 96 x 165 mm，页面没有写U或RU，没有补机架高度。没有并进DAP-1360或DAP-1360P。",
          [port("Two 10/100 Ethernet port (one supports PoE)")], "D-Link", "network/dlink-dap-3410.pdf"),
    miss("NET-11572", "DE-1824I", DL, zol("DE-1824I"),
         "友讯support目录没有打开DE-1824I。没有并进DE-1824，I没有去掉。中关村检索没有打开这一款的参数页。" + MISS),
    exact("NET-11573", "DE-809TC", DL, "https://support.dlink.com/resource/products/DE-809TC/REVA/DE-809TC_MANUAL_1.01_EN.PDF",
          "8 UTP ports & 1 BNC port",
          "友讯用户指南标题和正文正好是DE-809TC。正文写DE-809TC (8 UTP ports & 1 BNC port)。Power requirement DC 7.5 volts 1 Amp是适配器要求，不是整机功耗，没有写入。没有并进DE-809TP。TC没有去掉。",
          [port("8 UTP ports & 1 BNC port")], "D-Link", "network/dlink-de-809tc.pdf"),
    miss("NET-11574", "DE-816DP", DL, zol("DE-816DP"),
         "友讯support目录没有打开DE-816DP。DP没有去掉，没有并进DE-816TP或DE-816TP/LEG。中关村检索没有打开这一款的参数页。" + MISS),
    review("NET-11575", "DE-816TP", DL, "https://support.dlink.com/resource/products/DE-816TP/REVA/DE-816TP_MANUAL_1.00_EN.PDF",
           "友讯手册封面同时列出DE812TP+、DE-816TP和DE-824TP。规格表DE-816TP列写Power consumption 18 W。正文只写集线器按前面板分成8口、16口或24口，DE-816TP自己那一段没有写出前面板口数。口数不能从型号或同册其他型号推，整条待核，口数和功耗没有写入。没有并进DE-816DP、DE-816TP/LEG或DE-824TP。"),
    miss("NET-11576", "DE-816TP/LEG", DL, zol("DE-816TP/LEG"),
         "友讯support目录没有打开DE-816TP/LEG。斜杠和LEG没有去掉，没有并进DE-816TP。中关村检索没有打开这一款的参数页。" + MISS),
    exact("NET-11577", "DE-824TP", DL, "https://support.dlink.com/resource/products/DE-824TP/REVA/DE-824TP_MANUAL_1.00_EN.PDF",
          "24个前面板10BaseT口，后面板1个10Base2口和1个10Base5口，功耗20W",
          "友讯手册正文正好是DE-824TP。Model DE-824TP Ethernet Hub一段写Port 1与其余twenty-three numbered ports相同，前面板是24个编号口。同一手册写这些集线器后面板另有one 10Base2 port和one 10Base5 port。规格表DE-824TP列Power consumption 20W。Dimensions 483 x 44 x 211 mm，手册没有写U或RU，没有补机架高度。没有并进DE-816TP。",
          [port("24个前面板10BaseT口，后面板1个10Base2口和1个10Base5口"), power("20W")], "D-Link", "network/dlink-de-824tp.pdf"),
    review("NET-11578", "DES-1005C", DL, "https://www.dlink.com.cn/business/product?hid=6&id=614",
           "友讯中国产品页型号正好是DES-1005C，5个10/100Mbps RJ-45电口，尺寸104 x 57 x 27mm，最大功耗1W。国际彩页同一型号尺寸81 x 48 x 22 mm，Max Power 1.17 W。另一份国际彩页同一型号最大功耗0.784 watts，尺寸88 x 48 x 21.45 mm。两份官网文档同一栏尺寸和功耗对不上，整条待核，口数没有写入。C没有去掉，没有并进DES-1005C-CN、DES-1005D或DES-1005P-CN。"),
    exact("NET-11579", "DES-1005C-CN", DL, "https://www.dlink.com.cn/business/product?id=3102&hid=6",
          "5个10/100Mbps端口，最大功耗1.6W",
          "友讯中国产品页表头拼回去正好是DES-1005C-CN。网络接口5个10/100Mbps端口，最大功耗1.6 W。中国规格书同一列也是5个10/100 Mbps端口和1.6 W，口数和功耗一致。设备尺寸100 x 71 x 27 mm，页面没有写U或RU，没有补机架高度。CN没有去掉。没有抄DES-1005C的国际彩页，也没有并进DES-1008C-CN。",
          [port("5个10/100Mbps端口"), power("1.6W")], "D-Link", "network/dlink-des-1005c-cn.pdf"),
    review("NET-11580", "DES-1005D", DL, "https://www.dlink.com.cn/business/product?id=615",
           "友讯中国产品页型号正好是DES-1005D，5个10/100，尺寸104 x 60 x 27mm，最大功耗2W。国际彩页同一型号max DC 1.9 / AC 3.8 watts，尺寸125.3 x 83.4 x 29.1 mm。两份官网文档同一栏尺寸和功耗对不上，整条待核，口数没有写入。D没有去掉，没有并进DES-1005C。"),
    exact("NET-11581", "DES-1005P-CN", DL, "https://www.dlink.com.cn/business/product?id=3084&hid=6",
          "4个10/100Mbps PoE接口+1个10/100Mbps接口，最大功耗63W，PoE整机58W",
          "友讯中国产品页规格段正好是DES-1005P-CN。网络接口4个10/100Mbps PoE接口+1个10/100Mbps接口，最大功耗63 W，PoE功率58 W。中国规格书同一型号口数、63 W和58 W一致。订货行写成DES-1005P -CN，中间有空格，口数只抄规格段正好是库内整串的那一栏。设备尺寸100 x 100 x 27 mm，页面没有写U或RU，没有补机架高度。CN和P没有去掉。没有抄没有-CN的DES-1005P彩页。",
          [port("4个10/100Mbps PoE接口+1个10/100Mbps接口"), power("最大功耗63W"), power("PoE整机58W")], "D-Link", "network/dlink-des-1005p-cn.pdf"),
    review("NET-11582", "DES-1008A", DL, "https://www.dlink.com.cn/business/product?hid=6&id=617",
           "友讯中国产品页型号正好是DES-1008A，8个10/100，尺寸132 x 53 x 21mm，最大功耗2W。国际彩页同一型号尺寸141.5 x 78.5 x 23.8 mm，max AC 2.19 W。两份官网文档同一栏尺寸和功耗对不上，整条待核，口数没有写入。A没有去掉，没有并进DES-1008C、DES-1008D或DES-1008P。"),
    review("NET-11583", "DES-1008C", DL, "https://www.dlink.com.cn/business/product?hid=6&id=616",
           "友讯中国产品页型号正好是DES-1008C，8个10/100，尺寸132 x 72 x 27mm，最大功耗2W。国际合订彩页DES-1008C列最大功耗1.55 watts，尺寸131 x 54 x 21 mm。两份官网文档同一栏尺寸和功耗对不上，整条待核，口数没有写入。C没有去掉，没有并进DES-1008C-CN。"),
    exact("NET-11584", "DES-1008C-CN", DL, "https://www.dlink.com.cn/business/product?id=3102&hid=6",
          "8个10/100Mbps端口，最大功耗2.15W",
          "友讯中国产品页表头拼回去正好是DES-1008C-CN。网络接口8个10/100Mbps端口，最大功耗2.15 W。中国规格书同一列也是8个10/100 Mbps端口和2.15 W，口数和功耗一致。设备尺寸128 x 71 x 27 mm，页面没有写U或RU，没有补机架高度。CN没有去掉。没有抄DES-1008C的国际彩页，也没有并进DES-1005C-CN。",
          [port("8个10/100Mbps端口"), power("2.15W")], "D-Link", "network/dlink-des-1005c-cn.pdf"),
    review("NET-11585", "DES-1008D", DL, "https://www.dlink.com.cn/business/product?id=3",
           "友讯中国产品页型号正好是DES-1008D，8个10/100，尺寸148 x 85 x 35mm，最大功耗2W。手册同一型号写1.2 watts max，尺寸171 x 98 x 29 mm。两份官网文档同一栏尺寸和功耗对不上，整条待核，口数没有写入。D没有去掉，没有并进DES-1008A或DES-1008C。"),
    review("NET-11586", "DES-1008P", DL, "https://www.dlink.com.cn/business/product?id=90",
           "友讯中国产品页型号正好是DES-1008P，4个10/100 POE加4个10/100，不带PoE功耗6.5 W，带PoE功耗60 W，尺寸140 x 77 x 27mm。英国彩页同一型号max 62.3 W，尺寸171 x 98 x 29 mm。两份官网文档同一栏尺寸和功耗对不上，整条待核，口数没有写入。P没有去掉，没有并进DES-1008P+。"),
    exact("NET-11587", "DES-1008P+", DL, "https://support.dlink.com/resource/products/DES-1008PPLUS/REVA/DES-1008PPLUS_REVA_DATASHEET_1.00_EN_US.PDF",
          "8 10/100 Mbps PoE ports，待机6.9W，最大146W",
          "友讯彩页标题和正文正好是DES-1008P+。Ports写8 10/100 Mbps PoE ports。Power Consumption Standby 6.9W，Maximum 146W，两行都写入。Dimensions 280mm x 179mm x 44.5mm，页面没有写U或RU，没有补机架高度。加号没有去掉。中国产品列表有这一款，没有打开另一份对不上的规格页。没有并进DES-1008P。",
          [port("8 10/100 Mbps PoE ports"), power("Standby 6.9W"), power("Maximum 146W")], "D-Link", "network/dlink-des-1008p-plus.pdf"),
    exact("NET-11588", "DES-1009P+", DL, "https://www.dlink.com.cn/business/product?id=2945&hid=6",
          "8个10/100Mbps PoE RJ-45电口+1个1000Mbps RJ-45电口，最大功耗90W，PoE整机80W",
          "友讯中国产品页型号正好是DES-1009P+。网络接口8个10/100Mbps PoE RJ-45电口+1个1000Mbps RJ-45电口，最大功耗90W，PoE整机最大功率80W。中国规格书同一型号接口、最大功率消耗90w和PoE整机最大80w一致。设备尺寸175 x 105 x 27mm，页面没有写U或RU，没有补机架高度。加号没有去掉。没有并进DES-1008P+或DES-1010P。",
          [port("8个10/100Mbps PoE RJ-45电口+1个1000Mbps RJ-45电口"), power("最大功耗90W"), power("PoE整机最大功率80W")], "D-Link", "network/dlink-des-1009p-plus.pdf"),
    review("NET-11589", "DES-1010P", DL, "https://www.dlink.com.cn/business/product?hid=6&id=2915",
           "友讯中国产品页型号正好是DES-1010P，8个10/100Mbps PoE RJ-45电口+2个10/100/1000Mbps RJ-45电口，最大功耗96W，尺寸240 x 104 x 29mm。国际彩页同一型号PoE On 96 Watts，尺寸184 x 94 x 27 mm。两份官网文档同一栏尺寸对不上，整条待核，口数没有写入。P没有去掉，没有并进DES-1009P+。"),
    review("NET-11590", "DES-1016A", DL, "https://www.dlink.com.cn/business/product?id=4",
           "友讯中国产品页型号正好是DES-1016A，16个10/100，尺寸282 x 178 x 44mm，最大功耗2W。国际彩页同一型号尺寸155.7 x 122 x 41 mm，max AC 2.28 watts。两份官网文档同一栏尺寸和功耗对不上，整条待核，口数没有写入。44mm没有写成1U。A没有去掉，没有并进DES-1016R，也没有抄已有规格的DES-1016D。"),
    exact("NET-11592", "DES-1016R", DL, "https://www.dlink.com.cn/business/product?id=8",
          "16个10/100Mbps RJ-45电口，最大功耗6W",
          "友讯中国产品页型号正好是DES-1016R。网络接口16个10/100Mbps RJ-45电口，最大功耗6W。设备尺寸440 x 140 x 44mm，页面没有写U或RU，没有补机架高度。没有找到第二份正好是这一款的官网文档。R没有去掉。没有并进DES-1016R+，也没有抄已有规格的DES-1016D。",
          [port("16个10/100Mbps RJ-45电口"), power("最大功耗6W")], "D-Link"),
    review("NET-11593", "DES-1016R+", DL, "https://www.dlink.com.cn/business/product?id=10",
           "友讯中国产品页型号正好是DES-1016R+，固定口16个10/100，最大功耗39W，重量2.6kg，尺寸写了1U高度。国际彩页同一型号重量2.55 kg，功耗行写成DES-1016+，少了R。两份官网文档同一栏重量对不上，整条待核，口数没有写入。可选DES-102F插槽不是固定口。加号没有去掉。没有并进DES-1016R。"),
    exact("NET-11594", "DES-1017TP-CN", DL, "https://www.dlink.com.cn/business/product?id=2955&hid=6",
          "16个10/100Mbps PoE RJ-45电口+1个1000Mbps SFP/RJ-45光电复用口，最大功耗260W，PoE整机235W",
          "友讯中国产品页型号正好是DES-1017TP-CN。网络接口16个10/100Mbps PoE RJ-45电口+1个1000Mbps SFP/RJ-45光电复用口，最大功耗260W，PoE整机最大功率235W。中国规格书同一列接口写成16个百兆PoE电口+1千兆Combo口，最大功率消耗260w，PoE输出最大功率235W，口数和功耗一致。Combo和光电复用没有另算成额外固定口。设备尺寸440 x 208 x 44mm，页面没有写U或RU，没有补机架高度。CN没有去掉。没有并进DES-1026TP-CN。",
          [port("16个10/100Mbps PoE RJ-45电口+1个1000Mbps SFP/RJ-45光电复用口"), power("最大功耗260W"), power("PoE整机最大功率235W")], "D-Link", "network/dlink-des-1017tp-cn.pdf"),
    review("NET-11595", "DES-1024", DL, "https://support.dlink.com/resource/products/DES-1016/REVA/DES-1016_MANUAL_1.00_EN.PDF",
           "友讯手册标题是DES-1016/DES-1024。规格附录正文抽出来是乱码，读不出正好是库内整串DES-1024的口数和功耗，没有写入。没有并进DES-1024A、DES-1024R或DES-1024R+，也没有抄已有规格的DES-1024D。"),
    review("NET-11596", "DES-1024A", DL, "https://www.dlink.com.cn/business/product?id=5",
           "友讯中国产品页型号正好是DES-1024A，24个10/100，尺寸282 x 178 x 44mm，最大功耗3W。国际彩页同一型号尺寸231 x 158 x 46 mm，max AC 2.69 watts。两份官网文档同一栏尺寸和功耗对不上，整条待核，口数没有写入。44mm没有写成1U。A没有去掉，没有并进DES-1024，也没有抄已有规格的DES-1024D。"),
    exact("NET-11598", "DES-1024R", DL, "https://www.dlink.com.cn/business/product?id=9",
          "24个10/100Mbps RJ-45电口，最大功耗6W",
          "友讯中国产品页型号正好是DES-1024R。网络接口24个10/100Mbps RJ-45电口，最大功耗6W。设备尺寸440 x 140 x 44mm，页面没有写U或RU，没有补机架高度。没有找到第二份正好是这一款的官网文档。中关村对比页不能用。R没有去掉。没有并进DES-1024R+，也没有抄已有规格的DES-1024D。",
          [port("24个10/100Mbps RJ-45电口"), power("最大功耗6W")], "D-Link"),
    review("NET-11599", "DES-1024R+", DL, "https://www.dlink.com.cn/business/product?id=11",
           "友讯中国产品页型号正好是DES-1024R+，固定口24个10/100，最大功耗39W，重量2.7kg，尺寸写了1U高度。国际彩页同一型号重量2.65 kg，功耗行写成DES-1024+，少了R。两份官网文档同一栏重量对不上，整条待核，口数没有写入。可选插槽不是固定口。加号没有去掉。没有并进DES-1024R。"),
    miss("NET-11601", "DES-1026T", DL, zol("DES-1026T"),
         "友讯中国产品列表和support目录没有打开正好是DES-1026T的规格页。T没有去掉，没有并进DES-1026TP-CN，也没有抄已有规格的DES-1026G。中关村检索没有打开这一款的参数页。" + MISS),
    exact("NET-11602", "DES-1026TP-CN", DL, "https://www.dlink.com.cn/business/product?hid=6&id=2956",
          "24个10/100Mbps PoE RJ-45电口+2个1000Mbps SFP/RJ-45光电复用口，最大功耗400W，PoE整机374W",
          "友讯中国产品页型号正好是DES-1026TP-CN。网络接口24个10/100Mbps PoE RJ-45电口+2个1000Mbps SFP/RJ-45光电复用口，最大功耗400W，PoE整机最大功率374W。中国规格书同一列接口写成24个百兆PoE电口+2千兆Combo口，最大功率消耗400w，PoE输出最大功率374W，口数和功耗一致。Combo和光电复用没有另算成额外固定口。设备尺寸440 x 208 x 44mm，页面没有写U或RU，没有补机架高度。CN没有去掉。没有并进DES-1026T，也没有抄已有规格的DES-1026G。",
          [port("24个10/100Mbps PoE RJ-45电口+2个1000Mbps SFP/RJ-45光电复用口"), power("最大功耗400W"), power("PoE整机最大功率374W")], "D-Link", "network/dlink-des-1017tp-cn.pdf"),
    miss("NET-11603", "DES-1032", DL, zol("DES-1032"),
         "友讯support目录只有DES-1032的工具程序，没有规格页。没有并进相近型号。中关村检索没有打开这一款的参数页。" + MISS),
    exact("NET-11604", "DES-1048", DL, "https://www.dlink.com.cn/business/product?id=13",
          "48个10/100Mbps RJ-45电口，最大功耗10W",
          "友讯中国产品页型号正好是DES-1048。网络接口48个10/100Mbps RJ-45电口，最大功耗10W。设备尺寸440 x 220 x 44mm，页面没有写U或RU，没有补机架高度。没有找到第二份正好是这一款的官网文档。没有并进相近型号。",
          [port("48个10/100Mbps RJ-45电口"), power("最大功耗10W")], "D-Link"),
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
    if counts != {"待核": 20, "仍未找到": 12, "完全匹配": 15, "三方": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 35:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47614:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47614).model != "UC-CK":
        raise RuntimeError("47614")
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
    if unmapped(db) != 5856:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47614, True):
        raise RuntimeError(sequence)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        expected_rack = SKIP_RACK.get(standard_id)
        if item.spec_product_id != spec_id or item.rack_units != expected_rack:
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
    if new_ids != list(range(47615, 47633)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47615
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
    if unmapped(db) != 5838:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47632, True):
        raise RuntimeError("sequence")
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or item.rack_units != SKIP_RACK.get(standard_id):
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
    if detail.cell(7168, 2).value != "NET-11501" or detail.cell(7168, 4).value != "Ruckus R610" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 466 or pending.cell(466, 2).value != "NET-11495" or last_filled(third_sheet) != 694 or third_sheet.cell(694, 2).value != "NET-11429" or alias.max_row != 40 or last_filled(params) != 9665:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9665, 2).value != "NET-11484":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7168,)}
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
    if detail.cell(7168, 2).value != "NET-11501" or detail.cell(7169, 2).value != "NET-11502" or detail.cell(7218, 2).value != "NET-11604" or detail.cell(7219, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 486 or pending.cell(467, 2).value != "NET-11502" or pending.cell(486, 2).value != "NET-11599":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9700 or params.cell(9666, 2).value != "NET-11537" or params.cell(9700, 2).value != "NET-11604":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 697 or third_sheet.cell(695, 2).value != "NET-11555" or third_sheet.cell(697, 2).value != "NET-11560" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7218"
    params.auto_filter.ref = "A1:H9700"
    pending.auto_filter.ref = "A1:F486"
    third_sheet.auto_filter.ref = "A1:H697"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 15，系列级参数 0，三方 3，仍未找到 12，待核 20，并入别名 0。口数只抄标题正好是这一款的那一栏。空格、加号、CN、POE、大小写和整串没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 15, 0, 3, 12, 20, 0)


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

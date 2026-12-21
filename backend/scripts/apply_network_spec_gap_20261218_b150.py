"""追加 NET-11798 到 NET-11849 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b150"
START = 7369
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
    + list(range(47615, 47633))
    + [47633, 47634] + list(range(47637, 47649)) + [47650, 47651, 47653]
    + list(range(47654, 47670)) + list(range(47670, 47699))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565, 47635, 47636, 47649, 47652]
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
    "NET-11502", "NET-11523", "NET-11524", "NET-11532", "NET-11557", "NET-11558",
    "NET-11562", "NET-11575", "NET-11578", "NET-11580", "NET-11582", "NET-11583",
    "NET-11585", "NET-11586", "NET-11589", "NET-11590", "NET-11593", "NET-11595",
    "NET-11596", "NET-11599",
    "NET-11605", "NET-11610", "NET-11611", "NET-11618", "NET-11625", "NET-11626",
    "NET-11627", "NET-11629", "NET-11630", "NET-11632", "NET-11633", "NET-11634",
    "NET-11635", "NET-11637", "NET-11639", "NET-11640", "NET-11642", "NET-11647",
    "NET-11648", "NET-11649", "NET-11651", "NET-11652", "NET-11657", "NET-11658",
    "NET-11662", "NET-11665", "NET-11670", "NET-11671", "NET-11673",
    "NET-11674", "NET-11676", "NET-11678", "NET-11684", "NET-11685", "NET-11689",
    "NET-11696", "NET-11703", "NET-11704", "NET-11705", "NET-11707", "NET-11709",
    "NET-11713", "NET-11714", "NET-11716", "NET-11717", "NET-11718", "NET-11719",
    "NET-11720", "NET-11728", "NET-11729", "NET-11731", "NET-11741", "NET-11744",
    "NET-11745", "NET-11746",
    "NET-11674", "NET-11676", "NET-11678", "NET-11684", "NET-11685", "NET-11689",
    "NET-11696", "NET-11703", "NET-11704", "NET-11705", "NET-11707", "NET-11709",
    "NET-11713", "NET-11714", "NET-11716", "NET-11717", "NET-11718", "NET-11719",
    "NET-11720", "NET-11728", "NET-11729", "NET-11731", "NET-11741", "NET-11744",
    "NET-11745", "NET-11746", "NET-11747", "NET-11751", "NET-11752", "NET-11754",
    "NET-11755", "NET-11757", "NET-11774", "NET-11780", "NET-11781", "NET-11784",
    "NET-11785", "NET-11789", "NET-11790", "NET-11796",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563)) + (47563, 47564, 47566, 47567) + tuple(range(47568, 47591)) + tuple(range(47591, 47615)) + tuple(range(47615, 47633)) + (47633, 47634) + tuple(range(47637, 47649)) + (47650, 47651, 47653) + tuple(range(47654, 47670)) + tuple(range(47670, 47699))
SKIP = {
    "NET-11834": 44879,
    "NET-11848": 41760,
}
SKIP_RACK = {"NET-11848": 1.0}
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
CN = "https://www.dlink.com.cn/techsupport/ProductInfo.aspx?m="
ROWS = [
    exact("NET-11798", "DIR-616+", DL, CN + quote("DIR-616+"),
          "4 个 10/100 LAN 端口，1 个 10/100 WAN 端口",
          "友讯中国规格页标题正好是DIR-616+。设备接口写4个 10/100 LAN 端口和1个 10/100 WAN 端口。输入电源DC 5V 1A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。加号没有去掉，没有并进DIR-616，也没有抄DIR-616的口数。",
          [port("4 个 10/100 LAN 端口，1 个 10/100 WAN 端口")], "D-Link"),
    exact("NET-11799", "DIR-617", DL, CN + "DIR-617",
          "1 个 10/100 M WAN 端口，4 个 10/100 M LAN 端口；最大 5W",
          "友讯中国规格页标题正好是DIR-617。设备接口写1个 10/100 M WAN 端口和4个 10/100 M LAN 端口。功耗写最大 5W。输入电源DC 12V 0.5A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-618。",
          [port("1 个 10/100 M WAN 端口，4 个 10/100 M LAN 端口"), power("最大 5W")], "D-Link"),
    exact("NET-11800", "DIR-618", DL, CN + "DIR-618",
          "1 个 10/100 M WAN 端口，4 个 10/100 M LAN 端口",
          "友讯中国规格页标题正好是DIR-618。设备接口写1个 10/100 M WAN 端口和4个 10/100 M LAN 端口。输入电源DC 12V 1A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-617。",
          [port("1 个 10/100 M WAN 端口，4 个 10/100 M LAN 端口")], "D-Link"),
    review("NET-11801", "DIR-619", DL, "https://detail.zol.com.cn/308/307691/param.shtml",
           "友讯中国规格页没有打开正好是DIR-619的规格列。中关村参数页标题正好是D-Link DIR-619，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。没有并进DIR-619L，也没有抄DIR-619L的口数。"),
    exact("NET-11802", "DIR-619L", DL, CN + "DIR-619L",
          "1 个 10/100 M WAN 端口，4 个 10/100 M LAN 端口",
          "友讯中国规格页标题正好是DIR-619L。设备接口写1个 10/100 M WAN 端口和4个 10/100 M LAN 端口。输入电源DC 12V 1.25A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-619。",
          [port("1 个 10/100 M WAN 端口，4 个 10/100 M LAN 端口")], "D-Link"),
    exact("NET-11803", "DIR-629", DL, CN + "DIR-629",
          "1 个 10/100 M WAN 端口，4 个 10/100 M LAN 端口",
          "友讯中国规格页标题正好是DIR-629。设备接口写1个 10/100 M WAN 端口和4个 10/100 M LAN 端口。输入电源DC 12V 1A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-635、DIR-636L、DIR-645、DIR-655或DIR-685。",
          [port("1 个 10/100 M WAN 端口，4 个 10/100 M LAN 端口")], "D-Link"),
    exact("NET-11804", "DIR-635", DL, "https://www.dlink.com/uk/en/-/media/consumer_products/dir/dir-635/datasheets/dir_635_datasheet_en_uk.pdf",
          "4 10/100 LAN ports，1 10/100 WAN port",
          "友讯中国规格页没有打开正好是DIR-635的规格列。官网彩页标题和正文正好是DIR-635。DEVICE INTERFACES写4 10/100 LAN ports和1 10/100 WAN port。POWER INPUT写5 VDC 2.5A，是适配器输入，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-629、DIR-636L、DIR-645、DIR-655或DIR-685。",
          [port("4 10/100 LAN ports，1 10/100 WAN port")], "D-Link", "network/dlink-dir-635.pdf"),
    exact("NET-11805", "DIR-636L", DL, "http://www.dlink.com/-/media/Consumer_Products/DIR/DIR%20636L/Datasheets/DIR_636L_Datasheet_EN.pdf",
          "1x Gigabit Ethernet WAN port，4x Gigabit Ethernet LAN ports",
          "友讯中国规格页没有打开正好是DIR-636L的规格列。官网彩页标题正好是DIR-636L。Interfaces写1x Gigabit Ethernet WAN port和4x Gigabit Ethernet LAN ports。USB2.0不是固定口。Power Input写12 V DC/1 A，是适配器输入，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-635或DIR-645。",
          [port("1x Gigabit Ethernet WAN port，4x Gigabit Ethernet LAN ports")], "D-Link", "network/dlink-dir-636l.pdf"),
    exact("NET-11806", "DIR-645", DL, "http://content.us.dlink.com/wp-content/uploads/2014/03/DIR-645_DATASHEET_1.00_EN.pdf",
          "4 Gigabit LAN Ports，1 Gigabit WAN Port",
          "友讯中国规格页没有打开正好是DIR-645的规格列。官网彩页正文写Whole Home Router 1000 (DIR-645)。DEVICE INTERFACE写4 Gigabit LAN Ports和1 Gigabit WAN Port。USB Port不是固定口。页面没有写U或RU，没有补机架高度。没有并进DIR-635、DIR-636L、DIR-655或DIR-685。",
          [port("4 Gigabit LAN Ports，1 Gigabit WAN Port")], "D-Link", "network/dlink-dir-645.pdf"),
    exact("NET-11807", "DIR-655", DL, "https://www.dlink.com/en/-/media/consumer_products/dir/dir-655/datasheet/dir_655_datasheet_en_uk.pdf",
          "10/100/1000BASE-T Gigabit WAN port，4 10/100/1000BASE-T Gigabit LAN ports",
          "友讯中国规格页没有打开正好是DIR-655的规格列。官网彩页标题正好是DIR-655。DEVICE INTERFACES写10/100/1000BASE-T Gigabit WAN port和4 10/100/1000BASE-T Gigabit LAN ports。USB 2.0 port不是固定口。页面没有写U或RU，没有补机架高度。没有并进DIR-635、DIR-645或DIR-685。",
          [port("10/100/1000BASE-T Gigabit WAN port，4 10/100/1000BASE-T Gigabit LAN ports")], "D-Link", "network/dlink-dir-655.pdf"),
    exact("NET-11808", "DIR-685", DL, "http://www.dlink.com/-/media/Consumer_Products/DIR/DIR%20685/Datasheet/DIR_685_Datasheet_EN_UK.pdf",
          "4 Gigabit LAN，1 Gigabit Internet/WAN",
          "友讯中国规格页没有打开正好是DIR-685的规格列。官网彩页标题正好是DIR-685。DEVICE INTERFACES写4 Gigabit LAN和1 Gigabit Internet/WAN。USB 2.0不是固定口。页面没有写U或RU，没有补机架高度。没有并进DIR-655或DIR-645。",
          [port("4 Gigabit LAN，1 Gigabit Internet/WAN")], "D-Link", "network/dlink-dir-685.pdf"),
    review("NET-11809", "DIR-802", DL, "https://detail.zol.com.cn/362/361156/param.shtml",
           "友讯中国规格页没有打开正好是DIR-802的规格列。中关村参数页标题正好是D-Link DIR-802，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。没有并进DIR-803、DIR-805或DIR-806。"),
    third("NET-11810", "DIR-803", DL, "https://detail.zol.com.cn/374/373408/param.shtml",
          "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "友讯中国规格页没有打开正好是DIR-803的规格列。官网彩页这次没有下载到可抽出正文的文件。中关村参数页标题正好是D-Link DIR-803，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口同一栏一致。电源电压DC 5V 1A是适配器电压，不是整机功耗。没有并进DIR-802、DIR-805或DIR-806。",
          [port("1个10/100Mbps WAN口，4个10/100Mbps LAN口")], "中关村在线"),
    miss("NET-11811", "DIR-805", DL, "https://product.pconline.com.cn/wireless_router/d_link/525465_detail.html",
         "友讯中国规格页没有打开正好是DIR-805的规格列。太平洋参数页标题正好是D-Link DIR-805，产品型号DIR-805，详细参数没有写固定口。产品页这次没有打开可核对的正文。列表页只写广域网接口1个、局域网接口4个，没有参数页口数，没有按列表写入。没有并进DIR-802、DIR-803或DIR-806。中关村检索没有打开这一款的参数页，京东打开是验证页。"),
    exact("NET-11812", "DIR-806", DL, CN + "DIR-806",
          "4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-806。设备接口写4个 10/100Mbps LAN 端口和1个 10/100Mbps WAN 端口。输入电源DC 12V 2A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-802、DIR-803或DIR-805。",
          [port("4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口")], "D-Link"),
    exact("NET-11813", "DIR-808L", DL, "http://legacyfiles.us.dlink.com/DIR-808L/REVA/DIR-808L_REVA_MANUAL_1.00_EN.PDF",
          "Four Fast Ethernet LAN Ports，One WAN Port",
          "友讯中国规格页没有打开正好是DIR-808L的规格列。官网手册标题正好是DIR-808L。Technical Specifications写Four Fast Ethernet LAN Ports和One WAN Port。手册没有写WAN速率，没有补速率。Power写DC 12V/1.0A，是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-809或DIR-810L。",
          [port("Four Fast Ethernet LAN Ports，One WAN Port")], "D-Link"),
    exact("NET-11814", "DIR-809", DL, CN + "DIR-809",
          "4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-809。设备接口写4个 10/100Mbps LAN 端口和1个 10/100Mbps WAN 端口。输入电源DC 5V 1A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-808L或DIR-810L。",
          [port("4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口")], "D-Link"),
    exact("NET-11815", "DIR-810L", DL, "https://www.dlink.com/-/media/consumer_products/dir/dir-810l/datasheet/dir_810l_datasheet_en.pdf",
          "10/100 Fast Ethernet WAN port，Four 10/100 Fast Ethernet LAN Ports",
          "友讯中国规格页没有打开正好是DIR-810L的规格列。官网彩页标题正好是DIR-810L。Device Interfaces写10/100 Fast Ethernet WAN port和Four 10/100 Fast Ethernet LAN Ports。Power写Input 100 to 240 V AC，是适配器输入，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-808L或DIR-809。",
          [port("10/100 Fast Ethernet WAN port，Four 10/100 Fast Ethernet LAN Ports")], "D-Link", "network/dlink-dir-810l.pdf"),
    exact("NET-11816", "DIR-815", DL, "http://www.dlink.com/-/media/Consumer_Products/DIR/DIR%20815/Datasheet/DIR_815_Datasheet_US_RevB.pdf",
          "4 10/100 LAN Ports，1 10/100 WAN Ports",
          "友讯中国规格页没有打开正好是DIR-815的规格列。官网彩页标题正好是DIR-815。Device Interface写4 10/100 LAN Ports和1 10/100 WAN Ports。页面没有写U或RU，没有补机架高度。没有并进DIR-816或DIR-816L。",
          [port("4 10/100 LAN Ports，1 10/100 WAN Ports")], "D-Link", "network/dlink-dir-815.pdf"),
    exact("NET-11817", "DIR-816", DL, CN + "DIR-816",
          "4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-816。设备接口写4个 10/100Mbps LAN 端口和1个 10/100Mbps WAN 端口。输入电源DC 12V 0.5A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-816L，L没有补上。",
          [port("4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口")], "D-Link"),
    exact("NET-11818", "DIR-816L", DL, CN + "DIR-816L",
          "4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-816L。设备接口写4个 10/100Mbps LAN 端口和1个 10/100Mbps WAN 端口。USB2.0不是固定口。输入电源DC 12V 1A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-816。",
          [port("4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口")], "D-Link"),
    exact("NET-11819", "DIR-817LW", DL, CN + "DIR-817LW",
          "4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-817LW。设备接口写4个 10/100Mbps LAN 端口和1个 10/100Mbps WAN 端口。USB2.0不是固定口。输入电源DC 12V 2A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-818LW。",
          [port("4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口")], "D-Link"),
    exact("NET-11820", "DIR-818LW", DL, CN + "DIR-818LW",
          "4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-818LW。设备接口写4个 10/100Mbps LAN 端口和1个 10/100Mbps WAN 端口。USB2.0不是固定口。输入电源DC 12V 1.5A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-817LW。",
          [port("4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口")], "D-Link"),
    exact("NET-11821", "DIR-820L", DL, CN + "DIR-820L",
          "4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-820L。设备接口写4个 10/100Mbps LAN 端口和1个 10/100Mbps WAN 端口。USB2.0不是固定口。输入电源DC 12V 2A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉。",
          [port("4 个 10/100Mbps LAN 端口，1 个 10/100Mbps WAN 端口")], "D-Link"),
    exact("NET-11822", "DIR-822", DL, CN + "DIR-822",
          "四个快速以太网 LAN 端口 10/100M，快速以太网广域网端口 10/100M",
          "友讯中国规格页标题正好是DIR-822。设备接口写四个快速以太网 LAN 端口 10/100M，以及快速以太网广域网端口 10/100M。电源功率只写输入100 to 240 V AC，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-822+，加号没有补上。",
          [port("四个快速以太网 LAN 端口 10/100M，快速以太网广域网端口 10/100M")], "D-Link"),
    exact("NET-11823", "DIR-822+", DL, CN + quote("DIR-822+"),
          "FE WAN*1,FE LAN*3",
          "友讯中国规格页标题正好是DIR-822+。网络接口写FE WAN*1,FE LAN*3。电源适配器9V0.85A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。加号没有去掉，没有并进DIR-822，也没有抄DIR-822的口数。",
          [port("FE WAN*1,FE LAN*3")], "D-Link"),
    exact("NET-11824", "DIR-823", DL, CN + "DIR-823",
          "一组 10/100Mbps 网络端口，四口 10/100Mbps RJ45 口",
          "友讯中国规格页标题正好是DIR-823。广域网界面写一组可与 xDSL/Cable 宽带网络联机之 10/100Mbps 网络端口，局域网络接口写提供四口 10/100Mbps RJ45 口。页面没有写U或RU，没有补机架高度。没有并进DIR-823G或DIR-823Pro，G和Pro没有补上。",
          [port("一组 10/100Mbps 网络端口，四口 10/100Mbps RJ45 口")], "D-Link"),
    exact("NET-11825", "DIR-823G", DL, "http://www.dlink.com.cn/techsupport/download.ashx?file=6516",
          "外网口 1个千兆自适应端口，内网口 4个千兆自适应端口",
          "友讯中国规格页标题是DIR-823G，规格栏写正在建设中，没有口数。官网规格表标题正好是DIR-823G。规格参数写外网口1个千兆自适应端口，内网口4个千兆自适应端口。电源12 DC 1A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。G没有去掉，没有并进DIR-823或DIR-823Pro，也没有抄DIR-823G(B)。",
          [port("外网口 1个千兆自适应端口，内网口 4个千兆自适应端口")], "D-Link", "network/dlink-dir-823g.pdf"),
    third("NET-11826", "DIR-823Pro", DL, "https://product.pconline.com.cn/wireless_router/d_link/1026843_detail.html",
          "1个10/100Mbps WAN口 4个10/100Mbps LAN口",
          "友讯中国规格页没有打开正好是DIR-823Pro的规格列。官网产品页标题是DIR-823 Pro，中间有空格，不是库内整串，没有用这一页写入。太平洋参数页标题正好是D-Link DIR-823Pro，局域网接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。USB2.0不是固定口。电源AC 100-240V是输入电压，不是整机功耗。Pro没有去掉，没有并进DIR-823或DIR-823G。",
          [port("1个10/100Mbps WAN口 4个10/100Mbps LAN口")], "太平洋电脑网"),
    exact("NET-11827", "DIR-825", DL, "https://www.dlink.com/en/-/media/consumer_products/dir/dir-825/datasheet/dir825j1datasheet120ww.pdf",
          "1 x 10/100/1000 Gigabit WAN port，4 x 10/100/1000 Gigabit LAN ports",
          "友讯中国规格页没有打开正好是DIR-825的规格列。官网彩页标题正好是DIR-825。Device Interfaces写1 x 10/100/1000 Gigabit WAN port和4 x 10/100/1000 Gigabit LAN ports。Power写Input 100 to 240 V AC和Output 12 V DC 1 A，是适配器输入输出，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-826L。",
          [port("1 x 10/100/1000 Gigabit WAN port，4 x 10/100/1000 Gigabit LAN ports")], "D-Link", "network/dlink-dir-825.pdf"),
    exact("NET-11828", "DIR-826L", DL, "https://www.dlink.com/-/media/Consumer_Products/DIR/DIR%20826L/Datasheet/DIR_826L_Datasheet_EN_EU.pdf",
          "1x Gigabit Ethernet WAN port，4x Gigabit Ethernet LAN ports",
          "友讯中国规格页没有打开正好是DIR-826L的规格列。官网彩页标题正好是DIR-826L。Interfaces写1x Gigabit Ethernet WAN port和4x Gigabit Ethernet LAN ports。USB2.0不是固定口。Power Input写12 V DC/1 A，是适配器输入，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-825。",
          [port("1x Gigabit Ethernet WAN port，4x Gigabit Ethernet LAN ports")], "D-Link", "network/dlink-dir-826l.pdf"),
    exact("NET-11829", "DIR-842", DL, CN + "DIR-842",
          "一组 10/100/1000Mbps RJ45 口，四口 10/100/1000Mbps RJ45 口",
          "友讯中国规格页标题正好是DIR-842。广域网界面写一组可与 xDSL/Cable 宽带网络联机之 10/100/1000Mbps RJ45口，局域网络接口写提供四口 10/100/1000Mbps RJ45口。电源12v 1A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-846。",
          [port("一组 10/100/1000Mbps RJ45 口，四口 10/100/1000Mbps RJ45 口")], "D-Link"),
    third("NET-11830", "DIR-846", DL, "https://detail.zol.com.cn/1217/1216062/param.shtml",
          "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口",
          "友讯中国规格页标题是DIR-846，规格栏写正在建设中，没有口数。官网产品页标题是DIR-846/6W和DIR-846W，不是库内整串，没有用这两页写入。中关村参数页标题正好是D-Link DIR-846，网络接口写1个10/100/1000Mbps WAN口和4个10/100/1000Mbps LAN口。产品页标题相同，网络接口同一栏一致。电源电压DC 12V 1A是适配器电压，不是整机功耗。没有并进DIR-842。",
          [port("1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口")], "中关村在线"),
    exact("NET-11831", "DIR-850L", DL, CN + "DIR-850L",
          "4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-850L。设备接口写4个 10/100/1000Mbps LAN 端口和1个 10/100/1000Mbps WAN 端口。表头单元格为了换行拆成10/1和00/1000Mbps，拼回去正好是10/100/1000Mbps。USB2.0不是固定口。输入电源DC 12V 2A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-852或DIR-859。",
          [port("4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口")], "D-Link"),
    exact("NET-11832", "DIR-852", DL, CN + "DIR-852",
          "4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-852。设备接口写4个 10/100/1000Mbps LAN 端口和1个 10/100/1000Mbps WAN 端口。USB2.0不是固定口。输入电源DC 12V 2A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-850L或DIR-859。",
          [port("4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口")], "D-Link"),
    exact("NET-11833", "DIR-859", DL, CN + "DIR-859",
          "4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-859。设备接口写4个 10/100/1000Mbps LAN 端口和1个 10/100/1000Mbps WAN 端口。输入电源DC 12V是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-850L或DIR-852。",
          [port("4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口")], "D-Link"),
    exact("NET-11835", "DIR-867", DL, "https://www.dlink.com/middle-east/en/-/media/consumer_products/dir/dir-867/datasheet/dir867a1datasheetv100ww.pdf",
          "10/100/1000 Gigabit Ethernet WAN port，Four 10/100/1000 Gigabit Ethernet LAN ports",
          "友讯中国规格页标题是DIR-867，规格栏写正在建设中，没有口数。官网彩页标题正好是DIR-867。Device Interfaces写10/100/1000 Gigabit Ethernet WAN port和Four 10/100/1000 Gigabit Ethernet LAN ports。Power Adaptor写Input 100 to 240 V AC和Output 12 V 1.5 A，是适配器输入输出，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-868L，也没有抄DIR-865L。",
          [port("10/100/1000 Gigabit Ethernet WAN port，Four 10/100/1000 Gigabit Ethernet LAN ports")], "D-Link", "network/dlink-dir-867.pdf"),
    exact("NET-11836", "DIR-868L", DL, CN + "DIR-868L",
          "4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-868L。设备接口写4个 10/100/1000Mbps LAN 端口和1个 10/100/1000Mbps WAN 端口。USB3.0不是固定口。输入电源DC 12V 2.5A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-867，也没有抄DIR-865L。",
          [port("4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口")], "D-Link"),
    exact("NET-11837", "DIR-878", DL, "https://www2.dlink.com/uk/en/-/media/consumer_products/dir/dir-878/datasheet/dir_878_datasheet_en.pdf",
          "10/100/1000 Gigabit Ethernet WAN port，Four 10/100/1000 Gigabit Ethernet LAN ports",
          "友讯中国规格页标题是DIR-878，规格栏写正在建设中，没有口数。官网彩页标题正好是DIR-878。Device Interfaces写10/100/1000 Gigabit Ethernet WAN port和Four 10/100/1000 Gigabit Ethernet LAN ports。Power Adaptor写Input 100 to 240 V AC和Output 12 V 1.5 A，是适配器输入输出，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-879或DIR-880L。",
          [port("10/100/1000 Gigabit Ethernet WAN port，Four 10/100/1000 Gigabit Ethernet LAN ports")], "D-Link", "network/dlink-dir-878.pdf"),
    exact("NET-11838", "DIR-879", DL, "https://www.dlink.com/uk/en/-/media/consumer_products/dir/dir-879/datasheet/dir879-datasheet.pdf",
          "10/100/1000 Gigabit Ethernet WAN port，Four 10/100/1000 Gigabit Ethernet LAN ports",
          "友讯中国规格页没有打开正好是DIR-879的规格列。官网彩页标题正好是DIR-879。Connectivity写10/100/1000 Gigabit Ethernet WAN port和Four 10/100/1000 Gigabit Ethernet LAN ports。Power Adaptor写Input 100 to 240 V AC和Output 12 V 2 A，是适配器输入输出，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-878或DIR-880L。",
          [port("10/100/1000 Gigabit Ethernet WAN port，Four 10/100/1000 Gigabit Ethernet LAN ports")], "D-Link", "network/dlink-dir-879.pdf"),
    exact("NET-11839", "DIR-880L", DL, CN + "DIR-880L",
          "4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口",
          "友讯中国规格页标题正好是DIR-880L。设备接口写4个 10/100/1000Mbps LAN 端口和1个 10/100/1000Mbps WAN 端口。USB3.0和USB2.0不是固定口。输入电源DC 12V 2.5A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-878或DIR-879。",
          [port("4 个 10/100/1000Mbps LAN 端口，1 个 10/100/1000Mbps WAN 端口")], "D-Link"),
    exact("NET-11840", "DIR-882", DL, "https://www.dlink.com/-/media/consumer_products/dir/dir-882/datasheet/dir_882_datasheet_en.pdf",
          "10/100/1000 Gigabit Ethernet WAN port，Four 10/100/1000 Gigabit Ethernet LAN ports",
          "友讯中国规格页标题是DIR-882，规格栏写正在建设中，没有口数。官网彩页标题正好是DIR-882。Device Interfaces写10/100/1000 Gigabit Ethernet WAN port和Four 10/100/1000 Gigabit Ethernet LAN ports。USB 3.0和USB 2.0不是固定口。Power Adaptor写Input 100 to 240 V AC和Output 12 V 2.5 A，是适配器输入输出，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-885L或DIR-890L。",
          [port("10/100/1000 Gigabit Ethernet WAN port，Four 10/100/1000 Gigabit Ethernet LAN ports")], "D-Link", "network/dlink-dir-882.pdf"),
    exact("NET-11841", "DIR-885L", DL, CN + "DIR-885L",
          "一组 10/100/1000 Mbps Gigabit 网络端口，四端口 10/100/1000 Mbps Gigabit 以太网络交换器",
          "友讯中国规格页标题正好是DIR-885L。广域网界面写一组可与 xDSL/Cable 宽带网络联机之 10/100/1000 Mbps Gigabit 网络端口，局域网络接口写提供四端口 10/100/1000 Mbps Gigabit 以太网络交换器。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-882或DIR-890L。",
          [port("一组 10/100/1000 Mbps Gigabit 网络端口，四端口 10/100/1000 Mbps Gigabit 以太网络交换器")], "D-Link"),
    exact("NET-11842", "DIR-890L", DL, CN + "DIR-890L",
          "1x 10/100/1000 Mbps WAN 端口，4x 10/100/1000 Mbps LAN 端口；最大 5W",
          "友讯中国规格页标题正好是DIR-890L。设备接口写1x 10/100/1000 Mbps WAN 端口和4x 10/100/1000 Mbps LAN 端口。USB2.0和USB3.0不是固定口。功耗写最大 5W。电源电压12VDC 5A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-882或DIR-885L。",
          [port("1x 10/100/1000 Mbps WAN 端口，4x 10/100/1000 Mbps LAN 端口"), power("最大 5W")], "D-Link"),
    exact("NET-11843", "DIS-2024T", DL, CN + "DIS-2024T",
          "24 x 10/100/1000Mbps Auto-MDI/MDI-X 端口；13.5W",
          "友讯中国规格页标题正好是DIS-2024T。端口写24 x 10/100/1000Mbps Auto-MDI/MDI-X 端口。功耗写13.5W。AC输入100到240 VAC是输入电压，不是整机功耗。尺寸高度44mm，页面没有写U或RU，没有补机架高度。没有并进DIS-5024T。",
          [port("24 x 10/100/1000Mbps Auto-MDI/MDI-X 端口"), power("13.5W")], "D-Link"),
    miss("NET-11844", "DIS-5024T", DL, zol("DIS-5024T"),
         "友讯中国规格页没有打开正好是DIS-5024T的规格列。中关村检索只出现名称，没有打开这一款的产品页或参数页。太平洋检索没有打开这一款的参数页。京东打开是验证页。ManualLib和比价页不能用。没有并进DIS-2024T，也没有抄DIS-2024T的口数。"),
    exact("NET-11845", "DIW-2370AP", DL, CN + "DIW-2370AP",
          "2 个 10/100/1000M 自适应 RJ45，1 个 POE 端口",
          "友讯中国规格页标题正好是DIW-2370AP。局域网LAN端口写2个 10/100/1000M 自适应 RJ45，1个 POE 端口。输入电压POE标准及DC 12V 1A是供电方式，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DWL-2700AP、DWL-3140AP、DWL-7100AP或DWL-8600AP。",
          [port("2 个 10/100/1000M 自适应 RJ45，1 个 POE 端口")], "D-Link"),
    exact("NET-11846", "DMC-300SC", DL, CN + "DMC-300SC",
          "光纤接口 SC，铜缆接口 RJ-45；最大功耗 3.5W",
          "友讯中国规格页标题正好是DMC-300SC。光纤接口写SC，铜缆接口写RJ-45。前视图没有标WAN或LAN，按接口原文写入，没有自行分成WAN和LAN。最大功耗写3.5W。电源5V/1A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("光纤接口 SC，铜缆接口 RJ-45"), power("最大功耗 3.5W")], "D-Link"),
    exact("NET-11847", "DSL-2740EL", DL, CN + "DSL-2740EL",
          "4 个 10/100M 自适应 LAN 端口，1 个 10/100M 自适应 WAN/LAN 端口，1 个 RJ11 端口；2 瓦",
          "友讯中国规格页标题正好是DSL-2740EL。接口写4个 10/100M 自适应 LAN 端口、1个 10/100M 自适应 WAN/LAN 端口和1个 RJ11 端口。功耗写2瓦。电源输入220VAC/80mA是输入电压电流，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("4 个 10/100M 自适应 LAN 端口，1 个 10/100M 自适应 WAN/LAN 端口，1 个 RJ11 端口"), power("2 瓦")], "D-Link"),
    exact("NET-11849", "DWL-1000AP", DL, "https://support.dlink.com/resource/products/DWL-1000AP/REVA/DWL-1000AP_DATASHEET_1.00_EN.PDF",
          "(1) RJ-45, 10Base-T",
          "友讯中国规格页没有打开正好是DWL-1000AP的规格列。官网彩页标题正好是DWL-1000AP。Port写(1) RJ-45, 10Base-T。Power写5V DC，是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DWL-2700AP、DWL-3140AP、DWL-7100AP或DWL-8600AP，也没有抄DWC-1000。",
          [port("(1) RJ-45, 10Base-T")], "D-Link", "network/dlink-dwl-1000ap.pdf"),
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
    if counts != {"待核": 2, "仍未找到": 2, "完全匹配": 43, "三方": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 51:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47698:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47698).model != "DIR-605":
        raise RuntimeError("47698")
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
    if unmapped(db) != 5776:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47698, True):
        raise RuntimeError(sequence)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        expected_rack = SKIP_RACK.get(standard_id)
        if item.spec_product_id != spec_id or item.rack_units != expected_rack:
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept_fields = field_snapshot(db)
    if kept_fields[47657] != (("端口", "24 10/100/1000BASE-T，2 combo SFP"), ("设备功耗", "31.2W"), ("机箱高度", "1U")):
        raise RuntimeError(kept_fields[47657])
    if kept_fields[47697] != (("端口", "4个 10/100 LAN 端口，1个 10/100 WAN 端口"),):
        raise RuntimeError(kept_fields[47697])
    if kept_fields[47698] != (("端口", "Auto MDI/MDIX WAN port，four LAN ports"),):
        raise RuntimeError(kept_fields[47698])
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
    if new_ids != list(range(47699, 47745)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47699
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
    if unmapped(db) != 5730:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47744, True):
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
    if detail.cell(7368, 2).value != "NET-11797" or detail.cell(7368, 4).value != "DIR-616" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 555 or pending.cell(555, 2).value != "NET-11796" or last_filled(third_sheet) != 707 or third_sheet.cell(707, 2).value != "NET-11795" or alias.max_row != 40 or last_filled(params) != 9793:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9793, 2).value != "NET-11787":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7368,)}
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
    if detail.cell(7368, 2).value != "NET-11797" or detail.cell(7369, 2).value != "NET-11798" or detail.cell(7418, 2).value != "NET-11849" or detail.cell(7419, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 557 or pending.cell(556, 2).value != "NET-11801" or pending.cell(557, 2).value != "NET-11809":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9844 or params.cell(9794, 2).value != "NET-11798" or params.cell(9844, 2).value != "NET-11849":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 710 or third_sheet.cell(708, 2).value != "NET-11810" or third_sheet.cell(710, 2).value != "NET-11830" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7418"
    params.auto_filter.ref = "A1:H9844"
    pending.auto_filter.ref = "A1:F557"
    third_sheet.auto_filter.ref = "A1:H710"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 43，系列级参数 0，三方 3，仍未找到 2，待核 2，并入别名 0。口数只抄标题正好是这一款的那一栏。加号、L、LW、G、Pro没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 43, 0, 3, 2, 2, 0)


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

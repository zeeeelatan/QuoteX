"""追加 NET-11850 到 NET-12106 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b151"
START = 7419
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
    + list(range(47654, 47670)) + list(range(47670, 47699)) + list(range(47699, 47745))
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
    "NET-11745", "NET-11746", "NET-11747", "NET-11751", "NET-11752", "NET-11754",
    "NET-11755", "NET-11757", "NET-11774", "NET-11780", "NET-11781", "NET-11784",
    "NET-11785", "NET-11789", "NET-11790", "NET-11796",
    "NET-11801", "NET-11809",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563)) + (47563, 47564, 47566, 47567) + tuple(range(47568, 47591)) + tuple(range(47591, 47615)) + tuple(range(47615, 47633)) + (47633, 47634) + tuple(range(47637, 47649)) + (47650, 47651, 47653) + tuple(range(47654, 47670)) + tuple(range(47670, 47699)) + tuple(range(47699, 47745))
SKIP = {
    "NET-11858": 42449, "NET-11859": 42700, "NET-11864": 42675, "NET-11866": 42473,
    "NET-11872": 41139, "NET-11873": 40067, "NET-11878": 41199, "NET-11879": 40038,
    "NET-11881": 40039, "NET-11882": 39584, "NET-11883": 39585, "NET-11884": 39586,
    "NET-11885": 39587, "NET-11886": 38932, "NET-11887": 38658, "NET-11888": 38385,
    "NET-11889": 38386, "NET-11890": 41641, "NET-11891": 41638, "NET-11892": 41613,
    "NET-11893": 41600, "NET-11894": 41587, "NET-11896": 41572, "NET-11898": 41561,
    "NET-11899": 41554, "NET-11900": 41659, "NET-11901": 41549, "NET-11902": 41547,
    "NET-11903": 41536, "NET-12093": 44892,
}
SKIP_RACK = {
    "NET-11858": None, "NET-11859": 1.0, "NET-11864": None, "NET-11866": None,
    "NET-11872": 1.0, "NET-11873": 1.0, "NET-11878": 1.0, "NET-11879": 1.0,
    "NET-11881": 1.0, "NET-11882": 1.0, "NET-11883": 1.0, "NET-11884": 1.0,
    "NET-11885": 1.0, "NET-11886": 1.0, "NET-11887": 1.0, "NET-11888": 1.0,
    "NET-11889": 1.0, "NET-11890": 1.0, "NET-11891": 1.0, "NET-11892": 1.0,
    "NET-11893": 1.0, "NET-11894": 2.5, "NET-11896": 1.0, "NET-11898": 1.0,
    "NET-11899": 1.0, "NET-11900": 1.0, "NET-11901": 1.0, "NET-11902": 3.0,
    "NET-11903": None, "NET-12093": None,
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


DL = "友讯/D-Link"
QC = "云达/QCT"
JN = "瞻博网络/Juniper"
SUP = "https://support.dlink.com/resource/products/"
ROWS = [
    exact("NET-11850", "DWL-1000AP+", DL, SUP + "DWL-1000APPLUS/REVA/DWL-1000APPLUS_MANUAL_1.00_EN.PDF",
          "(2) 10/100 Mbps Fast Ethernet (Auto-MDIX)",
          "友讯官网手册标题正好是DWL-1000AP+。Port写(2) 10/100 Mbps Fast Ethernet (Auto-MDIX)。Power Input External Power Supply DC5V, 2.0A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。加号没有去掉，没有并进已写入的DWL-1000AP，也没有抄DWL-1000AP的口数。",
          [port("(2) 10/100 Mbps Fast Ethernet (Auto-MDIX)")], "D-Link", "network/dlink-dwl-1000ap-plus.pdf"),
    miss("NET-11851", "DWL-1500AP", DL, zol("DWL-1500AP"),
         "友讯中国规格页没有打开正好是DWL-1500AP的规格列。官网这次没有打开正好是这一款的规格列或手册。太平洋只打开历史列表，不是参数页，没有按列表写入。没有并进DWL-1700AP、DWL-2000AP+或其他DWL型号。" + MISS),
    exact("NET-11852", "DWL-1700AP", DL, SUP + "DWL-1700AP/REVA/DWL-1700AP_MANUAL_1.00_EN.PDF",
          "1 ports 10base-T/100Base-TX Ethernet for WAN/LAN",
          "友讯官网手册标题正好是DWL-1700AP。Interface写1 ports 10base-T/100Base-TX Ethernet for WAN/LAN。UART是Console，不是固定口。Power Supply (PoE) Output -48V DC 0.7A是供电输出，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DWL-1500AP或DWL-1800R。",
          [port("1 ports 10base-T/100Base-TX Ethernet for WAN/LAN")], "D-Link", "network/dlink-dwl-1700ap.pdf"),
    exact("NET-11853", "DWL-1800R", DL, "http://www.dlink.com/-/media/Business_Products/DWL/DWL%201800R/Datasheet/DWL_1800R_Datasheet_EN.pdf",
          "10BASE-T RJ-45 with 2 embedded LEDs",
          "友讯官网彩页规格列标题正好是DWL-1800R。Ethernet (indoor unit only)写10BASE-T RJ-45 with 2 embedded LEDs。Power Consumption 500/250mA是电流，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DWL-1800B或DWL-1700AP。",
          [port("10BASE-T RJ-45 with 2 embedded LEDs")], "D-Link", "network/dlink-dwl-1800r.pdf"),
    exact("NET-11854", "DWL-2000AP+", DL, "https://www.dlink.com/dk/da/-/media/consumer_products/dwl/dwl-2000ap-plus/datasheet/dwl-2000ap-plus_datasheet_en_uk.pdf",
          "10/100BASE-TX port with auto MDI/MDIX support",
          "友讯官网彩页标题正好是DWL-2000AP+。Ethernet Interface写10/100BASE-TX port with auto MDI/MDIX support。页面没有写U或RU，没有补机架高度。加号没有去掉，没有并进DWL-2000AP+A，也没有抄DWL-2000AP+A。",
          [port("10/100BASE-TX port with auto MDI/MDIX support")], "D-Link", "network/dlink-dwl-2000ap-plus.pdf"),
    miss("NET-11855", "DWL-2000AP+A", DL, "https://www.dlink.com.cn/techsupport/ProductInfo.aspx?m=" + quote("DWL-2000AP+A"),
         "友讯中国规格页标题正好是DWL-2000AP+A，规格表没有写固定口。5 V DC 1 A是适配器电压，不是整机功耗。LED行列了WLAN和LAN，没有写口数。太平洋只打开历史列表，不是参数页，没有按列表写入。+A没有去掉，没有并进DWL-2000AP+，也没有抄DWL-2000AP+的口数。" + MISS),
    review("NET-11856", "DWL-2100AP", DL, "https://www.dlink.com/en/-/media/business_products/dwl/dwl-2100ap/datasheet/dwl_2100_datasheet_en_us.pdf",
           "友讯官网彩页标题正好是DWL-2100AP。特点写10/100BASE-TX port，LED又列WAN和LAN。同一份文档口数写法对不上，整条待核，口数和功耗没有写入。Power Input DC 5V 2.0A是适配器电压，不是整机功耗。没有并进DWL-2000AP+或DWL-2600AP。"),
    exact("NET-11857", "DWL-2600AP", DL, "https://www.dlink.com/es/es/-/media/business_products/dwl/dwl-2600ap/datasheet/dwl_2600ap_datasheet_en_eu.pdf",
          "10/100 Fast Ethernet",
          "友讯官网彩页标题正好是DWL-2600AP。LAN Interface写10/100 Fast Ethernet。Console RJ45不是固定口。适配器12VDC 1A是适配器电压，不是整机功耗。尺寸160×160×45 mm，页面没有写U或RU，没有补机架高度。没有并进DWL-2100AP或DWL-3200AP。",
          [port("10/100 Fast Ethernet")], "D-Link", "network/dlink-dwl-2600ap.pdf"),
    exact("NET-11860", "DWL-3200AP", DL, "https://www.dlink.com/uk/en/-/media/business_products/dwl/dwl-3200ap/datasheet/dwl-3200ap_datasheet_en.pdf",
          "LAN port；6.24 watts (130mA) (max.)",
          "友讯官网彩页标题正好是DWL-3200AP。手册标题同样正好是DWL-3200AP，安装说明写LAN port，没有写速率，没有补速率。Power Consumption写6.24 watts (130mA) (max.)。48VDC是PoE电压，不是整机功耗。LED列了LAN。页面没有写U或RU，没有补机架高度。没有并进DWL-2600AP或DWL-3600AP。",
          [port("LAN port"), power("6.24 watts (130mA) (max.)")], "D-Link", "network/dlink-dwl-3200ap.pdf"),
    exact("NET-11861", "DWL-3600AP", DL, SUP + "DWL-3600AP/REVA/DWL-3600AP_DATASHEET_1.00_EN.PDF",
          "10/100/1000 Gigabit Ethernet",
          "友讯官网彩页标题正好是DWL-3600AP。LAN Interface写10/100/1000 Gigabit Ethernet。另一份官网彩页同一栏一致。适配器5V/2.5A和PoE 48 VDC是供电方式，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DWL-3200AP或DWL-6600AP。",
          [port("10/100/1000 Gigabit Ethernet")], "D-Link", "network/dlink-dwl-3600ap.pdf"),
    exact("NET-11862", "DWL-5000AP", DL, SUP + "DWL-5000AP/REVA/DWL-5000AP_DATASHEET_1.00_EN.PDF",
          "10/100Mbps port",
          "友讯官网彩页标题正好是DWL-5000AP。正文写10/100Mbps port。Power Adapter 5V DC 2.5A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DWL-3600AP或DWL-6600AP。",
          [port("10/100Mbps port")], "D-Link", "network/dlink-dwl-5000ap.pdf"),
    review("NET-11863", "DWL-6600AP", DL, "https://support.dlink.com/resource/products/DWL-6600AP/REVA/",
           "友讯中国规格页标题正好是DWL-6600AP，规格段是图片。一份官网彩页LAN Interface写10/100/100 Gigabit Ethernet，另一份官网彩页同一栏写10/100/1000 Gigabit Ethernet。两份官网文档同一栏对不上，整条待核，口数没有写入。没有并进DWL-5000AP或DWL-7700AP。"),
    exact("NET-11865", "DWL-7700AP", DL, SUP + "DWL-7700AP/REVA/DWL-7700AP_MANUAL_1.20_EN.PDF",
          "LAN port；Max.8.5W with PoE (without heater)；Max.28.5W without PoE (with heater)",
          "友讯官网手册标题正好是DWL-7700AP。安装说明写LAN port，规格段没有写以太网速率，没有补速率。Current Consumption写Max.8.5W with PoE (without heater)和Max.28.5W without PoE (with heater)，两行条件不同，两个数字都写入。页面没有写U或RU，没有补机架高度。没有并进DWL-6600AP或DWL-G730AP。",
          [port("LAN port"), power("Max.8.5W with PoE (without heater)"), power("Max.28.5W without PoE (with heater)")], "D-Link", "network/dlink-dwl-7700ap.pdf"),
    exact("NET-11867", "DWL-G730AP", DL, "https://www.dlink.com/me/sr/-/media/consumer_products/dwl/dwl-g730ap/datasheet/dwl_g730ap_datasheet_en_uk.pdf",
          "single Ethernet port",
          "友讯官网彩页标题正好是DWL-G730AP。正文写single Ethernet port。手册标题同样正好是DWL-G730AP，写LAN Port，Router模式下该口作WAN，没有自行分成WAN和LAN。External Power Supply DC 5V/1.2A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进其他DWL型号。",
          [port("single Ethernet port")], "D-Link", "network/dlink-dwl-g730ap.pdf"),
    review("NET-11868", "DWR-122", DL, "https://detail.zol.com.cn/302/301079/param.shtml",
           "友讯中国规格页没有打开正好是DWR-122的规格列。中关村参数页标题正好是D-Link DWR-122，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。太平洋DIR-122 11n不是DWR-122，没有使用。没有并进DWR-131或DWR-730。"),
    third("NET-11869", "DWR-131", DL, "https://detail.zol.com.cn/293/292046/param.shtml",
          "1个10/100Mbps LAN/WAN复用接口",
          "友讯中国规格页没有打开正好是DWR-131的规格列。中关村参数页标题正好是D-Link DWR-131，网络接口写1个10/100Mbps LAN/WAN复用接口。产品页标题相同，同一栏一致。USB不是固定口。适配器DC 5V 2A是适配器电压，不是整机功耗。对比页没有使用。没有并进DWR-122或DWR-730。",
          [port("1个10/100Mbps LAN/WAN复用接口")], "中关村在线"),
    miss("NET-11870", "DWR-730", DL, "https://www.dlink.com.cn/techsupport/ProductInfo.aspx?m=DWR-730",
         "友讯中国规格页标题正好是DWR-730，写了无线、USIM、MicroSD、Micro-USB和DC 5 V/1 A，没有写以太网固定口。USB、SIM和无线速率不是固定网口。中关村产品页同样没有写以太网口。没有并进DWR-122或DWR-131。"),
    exact("NET-11871", "DWS-3160-24PC", DL, SUP + "DWS-3160-24PC/REVA/DWS-3160-24PC_DATASHEET_1.00_EN.PDF",
          "20 10/100/1000Base-T，4 Combo 10/100/1000Base-T/SFP；467 W (full POE load)；370 W Total Power Budget；1U Height",
          "友讯官网彩页规格列标题正好是DWS-3160-24PC。Network Interfaces写20 10/100/1000Base-T和4 Combo 10/100/1000Base-T/SFP。Combo没有另算成额外固定口。Console不是固定口。Maximum Power Consumption写467 W (full POE load)。PoE写370 W Total Power Budget。Size写1U Height，只放进规格正文，空的rack_units没有补。法文彩页同一栏口数和功耗一致。交换容量没有写入switching_cap_gbps。没有并进已有规格的DWS-4026，也没有抄DWS-4026的口数。",
          [port("20 10/100/1000Base-T，4 Combo 10/100/1000Base-T/SFP"), power("467 W (full POE load)"), ("功耗", "PoE功率", "370 W Total Power Budget"), tall("1U Height")], "D-Link", "network/dlink-dws-3160-24pc.pdf"),
    review("NET-11874", "DXS-3326GSR", DL, "https://www.dlink.com/uk/en/-/media/business_products/dxs/dxs-3350sr/datasheet/datesheet_dxs3350sr_en_uk.pdf",
           "友讯官网彩页规格列标题正好是DXS-3326GSR。口数写4 combo和24 SFP。彩页最大功耗写140 Watts，官网手册同一款最大功耗写88.09 watts。两份官网文档同一栏功耗对不上，整条待核，口数和功耗没有写入。脚注写成DXS-3326GRS，不是库内整串，没有并进。没有并进DXS-3350SR，也没有抄已有规格的DXS-1210-20T。"),
    review("NET-11875", "DXS-3350SR", DL, "https://www.dlink.com/uk/en/-/media/business_products/dxs/dxs-3350sr/datasheet/datesheet_dxs3350sr_en_uk.pdf",
           "友讯官网彩页规格列标题正好是DXS-3350SR。口数写48 copper和4 SFP combo。彩页最大功耗写143 Watts，官网手册同一款最大功耗写140 watts。两份官网文档同一栏功耗对不上，整条待核，口数和功耗没有写入。没有并进DXS-3326GSR，也没有抄已有规格的DXS-1210-20T。"),
    miss("NET-11876", "EDS-2626", DL, zol("EDS-2626"),
         "友讯中国规格页没有打开正好是EDS-2626的规格列。官网这次没有打开正好是这一款的规格列或手册。没有并进相近型号。" + MISS),
    miss("NET-11877", "天猫魔盘", DL, zol("天猫魔盘"),
         "库内整串是天猫魔盘。友讯中国列表把它标成DWA-131/AL，没有并进DWA-131。中关村产品页和参数页标题按天猫魔盘核对，网络接口没有写出以太网固定口，只写USB。USB不是固定口。对比页写出的LAN/WAN没有使用。没有并进相近型号。"),
    review("NET-11880", "QuantaMesh T1048-LB9M", QC, "https://www.qct.io/product/index/Switch/QNOS-Switch/T1000-Series/QuantaMesh-T1048-LB9M_QNOS",
           "云达官网产品页标题正好是QuantaMesh T1048-LB9M。口数写48个10/100/1000BASE-T和4个10/25GbE SFP28。产品页交换容量写296Gbps，官网组合彩页同一栏写296Tbps。两份官网文档同一栏对不上，整条待核，口数和功耗没有写入。M没有去掉，没有并进已有规格的T1048-LB9，也没有抄T1048-LB9的口数或机架高度。"),
    review("NET-11895", "ACX500", JN, "https://www.juniper.net/documentation/us/en/hardware/acx500/acx500.pdf",
           "瞻博硬件手册写室内ACX500和室外ACX500-O。室内是两个非Combo千兆SFP加四个COMBO，室外是三个SFP和三个RJ-45。室内最大功耗无PoE 65 W、有PoE 145 W，室外55 W。库内整串是ACX500，室内和室外口数、功耗对不上，整条待核，没有把ACX500-O抄到ACX500。没有抄已有规格的ACX1000、ACX1100、ACX2100、ACX2200、ACX4000、ACX5000、ACX6000、ACX7024、ACX710、ACX7100、ACX7348或ACX7509。"),
    review("NET-11897", "ACX5400", JN, "https://www.juniper.net/us/en/products/routers/acx-series/acx5400-universal-metro-router/specs.html",
           "瞻博规格页现在转到目录页，没有打开正好是ACX5400的规格列。ACX5400是ACX5448、ACX5448-D和ACX5448-M这一组，口数不同，不能把其中一款的口数写到ACX5400。整条待核。没有并进ACX500，也没有抄已有规格的其他ACX。"),
    review("NET-11904", "CTP150", JN, "https://www.juniper.net/content/dam/www/assets/datasheets/us/en/routers/ctp-series-circuit-to-packet-platforms-datasheet.pdf",
           "瞻博彩页规格列没有正好是CTP150的一列。产品说明写四到八个或最多8个电路接口，不是固定口数。整条待核。电源功率不是整机功耗。没有并进CTP151。"),
    review("NET-11905", "CTP151", JN, "https://www.juniper.net/content/dam/www/assets/datasheets/us/en/routers/ctp-series-circuit-to-packet-platforms-datasheet.pdf",
           "瞻博彩页规格列标题正好是CTP151。规格表SFP写2*，是软件路线项，订货行写2-port 1GbE/10GbE SFP/SFP+。同一栏对不上，整条待核。电源功率不是整机功耗。没有并进CTP150。"),
    review("NET-11906", "CTP2008", JN, "https://www.juniper.net/content/dam/www/assets/datasheets/us/en/routers/ctp-series-circuit-to-packet-platforms-datasheet.pdf",
           "瞻博产品说明写最多8个电路接口，彩页规格列CTP2008写8。最多和固定数量对不上，整条待核。电源功率不是整机功耗。没有并进CTP2024或CTP2056。"),
    review("NET-11907", "CTP2024", JN, "https://www.juniper.net/content/dam/www/assets/datasheets/us/en/routers/ctp-series-circuit-to-packet-platforms-datasheet.pdf",
           "瞻博产品说明写最多24个电路接口，彩页规格列CTP2024写24。最多和固定数量对不上，整条待核。电源功率不是整机功耗。没有并进CTP2008或CTP2056。"),
    review("NET-11908", "CTP2056", JN, "https://www.juniper.net/content/dam/www/assets/datasheets/us/en/routers/ctp-series-circuit-to-packet-platforms-datasheet.pdf",
           "瞻博产品说明写最多56个电路接口，彩页规格列CTP2056写56。最多和固定数量对不上，整条待核。电源功率不是整机功耗。没有并进CTP2008或CTP2024。"),
    miss("NET-11909", "E120", JN, "https://www.juniper.net/documentation/us/en/internal/archives/topics/concept/eseries-archives.html",
         "瞻博这次没有打开标题正好是E120的硬件规格正文。产品文档地址没有给出可核对的固定口。线卡插槽不是固定口。没有并进E320。"),
    miss("NET-11910", "E320", JN, "https://www.juniper.net/documentation/us/en/internal/archives/topics/concept/eseries-archives.html",
         "瞻博这次没有打开标题正好是E320的硬件规格正文。产品文档地址没有给出可核对的固定口。线卡插槽不是固定口。没有并进E120。"),
    miss("NET-11911", "ERX1410", JN, zol("ERX1410"),
         "瞻博官网文档标题写成ERX-1410，带连字符，不是库内整串ERX1410，没有互并。线卡插槽不是固定口。第三方转载页不能当官网。没有并进ERX1440、ERX310、ERX705或ERX710。"),
    miss("NET-11912", "ERX1440", JN, zol("ERX1440"),
         "瞻博官网文档标题写成ERX-1440，带连字符，不是库内整串ERX1440，没有互并。线卡插槽不是固定口。第三方转载页不能当官网。没有并进ERX1410、ERX310、ERX705或ERX710。"),
    miss("NET-11913", "ERX310", JN, zol("ERX310"),
         "瞻博官网文档标题写成ERX-310，带连字符，不是库内整串ERX310，没有互并。线卡插槽不是固定口。第三方转载页不能当官网。没有并进ERX1410、ERX1440、ERX705或ERX710。"),
    miss("NET-11914", "ERX705", JN, zol("ERX705"),
         "瞻博官网文档标题写成ERX-705，带连字符，不是库内整串ERX705，没有互并。线卡插槽不是固定口。第三方转载页不能当官网。没有并进ERX1410、ERX1440、ERX310或ERX710。"),
    miss("NET-11915", "ERX710", JN, zol("ERX710"),
         "瞻博官网文档标题写成ERX-710，带连字符，不是库内整串ERX710，没有互并。线卡插槽不是固定口。第三方转载页不能当官网。没有并进ERX1410、ERX1440、ERX310或ERX705。"),
    review("NET-12094", "J2350", JN, "https://www.juniper.net/documentation/software/jseries/junos93/jseries-config-guide-basic/media-types.html",
           "瞻博Media Types写Gigabit Ethernet interface (J4350 and J6350 models only)。集群文档又列出J2350内置ge-0/0/0到ge-0/0/3。两份官网文档同一栏对不上，整条待核，口数没有写入。没有并进J4350、J5352或J6350，也没有抄已有规格的J2320。"),
    exact("NET-12095", "J4350", JN, "https://www.juniper.net/documentation/software/jseries/junos93/jseries-config-guide-basic/understanding-cli-output-for-j-series-interfaces.html",
          "4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis",
          "瞻博文档Table 20写4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis。Media Types写Gigabit Ethernet interface (J4350 and J6350 models only)，同一栏没有对不上。管理口和PIM插槽不是固定口。页面没有写U或RU，没有补机架高度。没有并进J2350、J5352或J6350，也没有抄已有规格的J2320。",
          [port("4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis")], "Juniper"),
    miss("NET-12096", "J5352", JN, zol("J5352"),
         "瞻博这次没有打开标题正好是J5352的产品页、规格列或手册。没有并进J2350、J4350或J6350，也没有抄已有规格的J2320。"),
    exact("NET-12097", "J6350", JN, "https://www.juniper.net/documentation/software/jseries/junos93/jseries-config-guide-basic/understanding-cli-output-for-j-series-interfaces.html",
          "4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis",
          "瞻博文档Table 20写4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis。Media Types写Gigabit Ethernet interface (J4350 and J6350 models only)，同一栏没有对不上。管理口和PIM插槽不是固定口。页面没有写U或RU，没有补机架高度。没有并进J2350、J4350或J5352，也没有抄已有规格的J2320。",
          [port("4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis")], "Juniper"),
    exact("NET-12098", "M10", JN, "https://www.juniper.net/documentation/us/en/internal/archives/topics/concept/mseries-archives.html",
          "3 U",
          "瞻博硬件手册标题写M5 and M10 Internet Routers。M10 router supports up to eight PICs，PIC插槽不是固定口。up to 32 ports不是固定口数，没有写入。The chassis height of 5.25 in. (13.3 cm) equals 3 U，只放进规格正文，空的rack_units没有补。电源功率不是整机功耗。没有并进M10i或M10I-BASE-AC。",
          [tall("3 U")], "Juniper", "network/juniper-m10.pdf"),
    exact("NET-12099", "M10i", JN, "https://www.juniper.net/assets/us/en/local/pdf/datasheets/1100032-en.pdf",
          "Fixed interfaces None；800 watts",
          "瞻博官网彩页规格列标题正好是M10i。Fixed interfaces写None。Current/power写800 watts。PIC slots不是固定口。页面没有写U或RU，没有补机架高度。没有并进M10或M10I-BASE-AC，也没有抄M10i到M10I-BASE-AC。",
          [port("None"), power("800 watts")], "Juniper", "network/juniper-m10i.pdf"),
    miss("NET-12100", "M10I-BASE-AC", JN, zol("M10I-BASE-AC"),
         "瞻博这次没有打开标题正好是M10I-BASE-AC的规格列或订货行。没有并进M10或M10i，也没有抄M10i的口数或功耗。"),
    miss("NET-12101", "M120", JN, "https://www.juniper.net/documentation/us/en/internal/archives/topics/concept/mseries-archives.html",
         "瞻博M系列归档这次没有打开标题正好是M120的硬件手册正文。FPC和PIC插槽不是固定口。没有并进M160、M20、M320、M40E或M7I。"),
    exact("NET-12102", "M160", JN, "https://www.juniper.net/documentation/us/en/internal/archives/topics/concept/mseries-archives.html",
          "approximately 20 U",
          "瞻博硬件手册标题正好是M160 Internet Router。The chassis height of 35 in. (89 cm) is approximately 20 U，只放进规格正文，空的rack_units没有补。FPC和PIC插槽不是固定口。电源额定输出不是整机功耗。没有并进M120、M20、M320、M40E或M7I。",
          [tall("approximately 20 U")], "Juniper", "network/juniper-m160.pdf"),
    exact("NET-12103", "M20", JN, "https://www.juniper.net/documentation/us/en/internal/archives/topics/concept/mseries-archives.html",
          "approximately 8 U",
          "瞻博硬件手册标题正好是M20 Internet Router。The chassis height of 14 in. (36 cm) is approximately 8 U，只放进规格正文，空的rack_units没有补。FPC和PIC插槽不是固定口。没有并进M120、M160、M320、M40E或M7I。",
          [tall("approximately 8 U")], "Juniper", "network/juniper-m20.pdf"),
    miss("NET-12104", "M320", JN, "https://www.juniper.net/documentation/us/en/internal/archives/topics/concept/mseries-archives.html",
         "瞻博M系列归档这次没有打开标题正好是M320的硬件手册正文。FPC和PIC插槽不是固定口。没有并进M120、M160、M20、M40E或M7I。"),
    miss("NET-12105", "M40E", JN, "https://www.juniper.net/documentation/us/en/internal/archives/topics/concept/mseries-archives.html",
         "瞻博硬件手册标题写成M40e，不是库内整串M40E，没有互并。FPC和PIC插槽不是固定口。没有并进M120、M160、M20、M320或M7I。"),
    review("NET-12106", "M7I", JN, "https://www.juniper.net/assets/us/en/local/pdf/datasheets/1100032-en.pdf",
           "瞻博彩页规格列标题写成M7i，不是库内整串M7I。Fixed interfaces写2 Fast Ethernet or 1 Gigabit Ethernet，是两种配置，不是一组固定口。整条待核，口数和功耗没有写入。没有并进M10、M10i或M10I-BASE-AC。"),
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
    if counts != {"完全匹配": 17, "仍未找到": 17, "待核": 15, "三方": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 25:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47744:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47744).model != "DWL-1000AP":
        raise RuntimeError("47744")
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
    if unmapped(db) != 5730:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47744, True):
        raise RuntimeError(sequence)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        expected_rack = SKIP_RACK.get(standard_id)
        if item.spec_product_id != spec_id or item.rack_units != expected_rack:
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept_fields = field_snapshot(db)
    if kept_fields[47744] != (("端口", "(1) RJ-45, 10Base-T"),):
        raise RuntimeError(kept_fields[47744])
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
    if new_ids != list(range(47745, 47763)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47745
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
    if unmapped(db) != 5712:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47762, True):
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
    if detail.cell(7418, 2).value != "NET-11849" or detail.cell(7418, 4).value != "DWL-1000AP" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 557 or pending.cell(557, 2).value != "NET-11809" or last_filled(third_sheet) != 710 or third_sheet.cell(710, 2).value != "NET-11830" or alias.max_row != 40 or last_filled(params) != 9844:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9844, 2).value != "NET-11849":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7418,)}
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
    if detail.cell(7418, 2).value != "NET-11849" or detail.cell(7419, 2).value != "NET-11850" or detail.cell(7468, 2).value != "NET-12106" or detail.cell(7469, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 572 or pending.cell(558, 2).value != "NET-11856" or pending.cell(572, 2).value != "NET-12106":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9869 or params.cell(9845, 2).value != "NET-11850" or params.cell(9869, 2).value != "NET-12103":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 711 or third_sheet.cell(711, 2).value != "NET-11869" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7468"
    params.auto_filter.ref = "A1:H9869"
    pending.auto_filter.ref = "A1:F572"
    third_sheet.auto_filter.ref = "A1:H711"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 17，系列级参数 0，三方 1，仍未找到 17，待核 15，并入别名 0。口数只抄标题正好是这一款的那一栏。加号、+A、M没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 17, 0, 1, 17, 15, 0)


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

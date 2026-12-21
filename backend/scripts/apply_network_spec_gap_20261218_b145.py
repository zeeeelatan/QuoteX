"""追加 NET-11326 到 NET-11501 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b145"
START = 7119
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47487))
    + [47488, 47489, 47490] + list(range(47491, 47508)) + list(range(47509, 47516))
    + list(range(47516, 47533))
    + list(range(47533, 47539)) + list(range(47540, 47557)) + [47558] + list(range(47560, 47563))
    + [47563, 47564, 47566, 47567] + list(range(47568, 47591))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563)) + (47563, 47564, 47566, 47567) + tuple(range(47568, 47591))
SKIP = {
    "NET-11325": 42744, "NET-11327": 42797, "NET-11328": 42801, "NET-11330": 42193,
    "NET-11331": 42096, "NET-11332": 42066, "NET-11333": 42040, "NET-11334": 42789,
    "NET-11335": 42802, "NET-11336": 42777, "NET-11337": 42790, "NET-11338": 42810,
    "NET-11339": 42811, "NET-11340": 42812, "NET-11341": 42813, "NET-11342": 42814,
    "NET-11343": 42808, "NET-11344": 42221, "NET-11347": 41480, "NET-11348": 41454,
    "NET-11349": 41474, "NET-11350": 41443, "NET-11351": 41389, "NET-11352": 41395,
    "NET-11353": 41475, "NET-11354": 41478, "NET-11355": 41467, "NET-11356": 41432,
    "NET-11357": 41383, "NET-11358": 41361, "NET-11359": 41390, "NET-11361": 41380,
    "NET-11366": 41334, "NET-11367": 41230, "NET-11368": 41419, "NET-11369": 41426,
    "NET-11370": 41444, "NET-11371": 41329, "NET-11372": 41391, "NET-11373": 41420,
    "NET-11374": 41460, "NET-11375": 41461, "NET-11376": 41468, "NET-11377": 41421,
    "NET-11378": 41392, "NET-11379": 41318, "NET-11380": 41393, "NET-11381": 41462,
    "NET-11382": 41448, "NET-11383": 41449, "NET-11384": 41375, "NET-11385": 41344,
    "NET-11386": 41362, "NET-11387": 41359, "NET-11388": 41363, "NET-11389": 41370,
    "NET-11390": 41330, "NET-11391": 41320, "NET-11392": 41347, "NET-11393": 41302,
    "NET-11394": 42097, "NET-11395": 42041, "NET-11396": 42164, "NET-11397": 42214,
    "NET-11398": 42305, "NET-11401": 42306, "NET-11402": 42252, "NET-11403": 42289,
    "NET-11405": 42215, "NET-11406": 42290, "NET-11407": 42309, "NET-11408": 42296,
    "NET-11409": 42278, "NET-11410": 42279, "NET-11411": 42297, "NET-11412": 42298,
    "NET-11413": 42272, "NET-11415": 42280, "NET-11416": 42307, "NET-11417": 42281,
    "NET-11418": 42244, "NET-11422": 42245, "NET-11423": 42308, "NET-11427": 42299,
    "NET-11430": 41986, "NET-11431": 42672, "NET-11432": 39983, "NET-11439": 43080,
    "NET-11441": 38488, "NET-11445": 41998, "NET-11446": 42262, "NET-11447": 38233,
    "NET-11448": 38234, "NET-11450": 38235, "NET-11451": 38236, "NET-11460": 38057,
    "NET-11461": 38017, "NET-11462": 41437, "NET-11463": 41337, "NET-11464": 41307,
    "NET-11468": 42103, "NET-11469": 41220, "NET-11470": 41184, "NET-11471": 41146,
    "NET-11472": 40397, "NET-11473": 40679, "NET-11474": 41191, "NET-11475": 42750,
    "NET-11476": 42714, "NET-11477": 42710, "NET-11478": 42688, "NET-11479": 42525,
    "NET-11481": 42718, "NET-11482": 42708, "NET-11483": 42703, "NET-11485": 40775,
    "NET-11486": 41238, "NET-11487": 41147, "NET-11488": 40680, "NET-11489": 40146,
    "NET-11490": 41192, "NET-11491": 41992, "NET-11492": 41962, "NET-11493": 41148,
    "NET-11494": 40776, "NET-11496": 41371, "NET-11497": 40398,
}
SKIP_RACK = {
    "NET-11325": 1.0, "NET-11332": 1.0, "NET-11333": 1.0,
    "NET-11366": 1.0, "NET-11367": 1.0, "NET-11368": 1.0, "NET-11369": 1.0,
    "NET-11371": 1.0, "NET-11372": 1.0, "NET-11386": 1.0, "NET-11388": 1.0,
    "NET-11389": 1.0, "NET-11390": 1.0, "NET-11391": 1.0, "NET-11392": 1.0,
    "NET-11393": 1.0, "NET-11394": 1.0, "NET-11395": 1.0,
    "NET-11439": 3.0,
    "NET-11447": 1.0, "NET-11448": 1.0, "NET-11450": 1.0, "NET-11451": 1.0,
    "NET-11460": 2.0, "NET-11461": 2.0,
    "NET-11470": 1.0, "NET-11471": 1.0, "NET-11472": 1.0, "NET-11473": 1.0,
    "NET-11485": 1.0, "NET-11487": 1.0, "NET-11492": 1.0, "NET-11493": 1.0,
    "NET-11494": 1.0,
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
ROWS = [
    miss("NET-11326", "fs24d", FT, zol("fs24d"),
         "迅捷规格页标题是FS24D，不是库内整串fs24d。小写和d没有改，也没有抄已有规格的FS24。中关村检索打开的是FAST FS24D，不是库内整串fs24d。" + MISS),
    third("NET-11329", "FD890G", FT, "https://detail.zol.com.cn/199/198360/param.shtml",
          "1个10/100Mbps LAN/WAN复用接口，3个10/100Mbps LAN口，1个ADSL口",
          "中关村参数页标题正好是FAST FD890G，网络接口1个10/100Mbps LAN/WAN复用接口，3个10/100Mbps LAN口，1个ADSL口。页面写了LAN/WAN和LAN，按原文写入。页面没有写整机功耗，没有补功耗。产品尺寸185×133×31mm，页面没有写U或RU，没有补机架高度。没有并进相近型号，也没有抄已有规格的FR516。迅捷官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("1个10/100Mbps LAN/WAN复用接口 3个10/100Mbps LAN口 1个ADSL口")], "中关村在线"),
    exact("NET-11345", "FR524", FT, "https://service.fastcom.com.cn/upload/pdf/201606/200985110857.pdf",
          "24个10/100M以太网LAN接口，1个10/100M以太网WAN接口，功耗最大11W",
          "迅捷用户手册正文正好写出FR524，FR524内部集成24口交换机，提供24个10/100M以太网(LAN)接口。同一手册WAN口1个10/100M自适应RJ45端口，FR524功耗最大11W。手册标题是FR516/FR524，口数只抄FR524自己那一行，没有抄FR516的16口。外形尺寸294mm x 180mm x 44mm，页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("24个10/100M以太网(LAN)接口，1个10/100M以太网(WAN)接口"), power("功耗：最大11W")], "FAST", "network/fast-fr524.pdf"),
    review("NET-11346", "FS05", FT, "https://www.fastcom.com.cn/product-specs-54.html",
           "迅捷规格页标题正好是FS05，5个RJ-45接口，10/100M双速自适应，外型尺寸107mmx70mmx27mm。用户手册同一型号尺寸140*84*28mm。两份官网文档同一栏尺寸对不上，整条待核，口数没有写入。外置电源适配器不是整机功耗。页面没有写U或RU。没有并进FS05C、FS05CP-M、FS05D、FS05P或FS05PL。"),
    review("NET-11360", "FS109G", FT, "https://detail.zol.com.cn/199/198277/param.shtml",
           "迅捷官网没有打开正好是FS109G的规格列。中关村参数页标题正好是FAST FS109G，端口描述截到8个10/100Mbps自适应RJ45端口，1个10/100/1000Mbps自适应RJ45端，末尾没有写出完整的口。端口描述被截断，整条待核，口数没有写入。电源功率最大10W是电源功率，不是整机功耗。G没有去掉。没有并进FS110PS、FS117G、FS118P或FS118PS。"),
    third("NET-11362", "FS110PS", FT, "https://detail.zol.com.cn/1249/1248783/param.shtml",
          "8个10/100Mbps RJ45端口支持PoE，1个10/100/100Mbps RJ45上联口，1个SFP光纤扩展口",
          "中关村参数页标题正好是FAST FS110PS，端口描述8个10/100Mbps RJ45 端口，支持PoE功功能，1个10/100/100Mbps RJ45端口，Uplink上联端口，1个SFP光纤扩展口，Uplink上联口。端口原文按参数页写入，没有改写错字。电源功率写的是PoE输出，不是整机功耗，没有写入功耗。产品尺寸171×98×27mm，页面没有写U或RU，没有补机架高度。PS没有去掉。没有并进FS109G、FS117G、FS118P或FS118PS。迅捷官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("8个10/100Mbps RJ45 端口，支持PoE功功能 1个10/100/100Mbps RJ45端口，Uplink上联端口 1个SFP光纤扩展口，Uplink上联口")], "中关村在线"),
    third("NET-11363", "FS117G", FT, "https://detail.zol.com.cn/199/198272/param.shtml",
          "16个10/100Mbps自适应RJ45端口，1个10/100/1000Mbps自适应RJ45端口",
          "中关村参数页标题正好是FAST FS117G，端口描述16个10/100Mbps自适应RJ45端口，1个10/100/1000Mbps自适应RJ45端口。电源功率最大12W是电源功率，不是整机功耗，没有写入功耗。产品尺寸440×180×44mm，页面没有写U或RU，没有补机架高度。G没有去掉。没有并进FS109G、FS110PS、FS118P或FS118PS。迅捷官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("16个10/100Mbps自适应RJ45端口，1个10/100/1000Mbps自适应RJ45端口")], "中关村在线"),
    third("NET-11364", "FS118P", FT, "https://detail.zol.com.cn/1249/1248787/param.shtml",
          "16个10/100Mbps RJ45端口支持PoE，2个10/100/1000Mbps RJ45上联口",
          "中关村参数页标题正好是FAST FS118P，端口描述16个10/100Mbps RJ45 端口，支持PoE功功能，2个10/100/1000Mbps RJ45端口，Uplink上联端口。电源输出功率190W是电源额定输出，不是整机功耗，没有写入功耗。产品尺寸294×180×44mm，页面没有写U或RU，没有补机架高度。P没有去掉。没有并进FS118PS，也没有抄FS118PS的口数。迅捷官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("16个10/100Mbps RJ45 端口，支持PoE功功能 2个10/100/1000Mbps RJ45端口，Uplink上联端口")], "中关村在线"),
    third("NET-11365", "FS118PS", FT, "https://detail.zol.com.cn/1249/1248784/param.shtml",
          "16个10/100Mbps RJ45端口支持PoE，2个10/100/1000Mbps RJ45上联口",
          "中关村参数页标题正好是FAST FS118PS，端口描述16个10/100Mbps RJ45 端口，支持PoE功功能，2个10/100/1000Mbps RJ45端口，Uplink上联端口。电源输出功率128W是电源额定输出，不是整机功耗，没有写入功耗。产品尺寸294×180×44mm，页面没有写U或RU，没有补机架高度。PS没有去掉。没有并进FS118P。迅捷官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("16个10/100Mbps RJ45 端口，支持PoE功功能 2个10/100/1000Mbps RJ45端口，Uplink上联端口")], "中关村在线"),
    exact("NET-11399", "FW150RM", FT, "https://www.fastcom.com.cn/product-specs-29.html",
          "1个10/100M自适应LAN/WAN口",
          "迅捷规格页标题正好是FW150RM，端口（LAN/WAN口）1个10/100M自适应LAN/WAN口，支持自动翻转（Auto MDI/MDIX）。用户手册同一型号写1个10/100M自适应LAN/WAN自动切换RJ45端口，口数一致。页面没有写整机功耗，没有补功耗。外型尺寸81mm x 71mm x 28mm，页面没有写U或RU，没有补机架高度。没有并进FW151R，也没有抄已有规格的FW150R。",
          [port("1个10/100M自适应LAN/WAN口，支持自动翻转（Auto MDI/MDIX）")], "FAST", "network/fast-fw150rm.pdf"),
    third("NET-11400", "FW151R", FT, "https://detail.zol.com.cn/244/243480/param.shtml",
          "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "中关村参数页标题正好是FAST FW151R，网络接口1个10/100Mbps WAN口，4个10/100Mbps LAN口。页面写了WAN和LAN，按原文写入。电源功率DC 9V，0.85A是适配器电压，不是整机功耗，没有写入功耗。产品尺寸160×103×29mm，页面没有写U或RU，没有补机架高度。没有并进FW150RM。迅捷官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("1个10/100Mbps WAN口 4个10/100Mbps LAN口")], "中关村在线"),
    exact("NET-11404", "FW3030R", FT, "https://service.fastcom.com.cn/upload/pdf/201606/201539152450.pdf",
          "4个10/100Mbps LAN口，1个10/100Mbps WAN口",
          "迅捷详细配置指南标题正好是FW3030R，提供一个10/100Mbps以太网(WAN)接口，内部集成四口交换机，提供四个10/100Mbps以太网(LAN)接口。附录LAN口4个10/100Mbps自适应RJ45端口，WAN口1个10/100Mbps自适应RJ45端口。快速安装指南同一型号画出WAN口和4/3/2/1 LAN口，口数一致。页面没有写整机功耗，没有补功耗。附录没有写U或RU，没有补机架高度。没有并进其他FW型号。",
          [port("LAN口 4个10/100Mbps自适应RJ45端口，WAN口 1个10/100Mbps自适应RJ45端口")], "FAST", "network/fast-fw3030r.pdf"),
    third("NET-11414", "FW330R", FT, "https://detail.zol.com.cn/297/296068/param.shtml",
          "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "中关村参数页标题正好是FAST FW330R，网络接口1个10/100Mbps WAN口，4个10/100Mbps LAN口。页面写了WAN和LAN，按原文写入。页面没有写整机功耗，没有补功耗。产品尺寸185×133×31mm，页面没有写U或RU，没有补机架高度。没有并进FW3030R或其他FW型号。迅捷官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("1个10/100Mbps WAN口 4个10/100Mbps LAN口")], "中关村在线"),
    exact("NET-11419", "FW548R", FT, "https://service.fastcom.com.cn/upload/pdf/201606/20101129111541.pdf",
          "7个10/100M LAN口，1个10/100M WAN口",
          "迅捷详细配置指南标题正好是FW548R，提供一个10/100M以太网(WAN)接口，内部集成交换机，提供七个10/100M以太网(LAN)接口。规格表LAN口7个10/100M自适应RJ45端口，WAN口1个10/100M自适应RJ45端口。页面没有写整机功耗，没有补功耗。外形尺寸185mm x 133mm x 31mm，页面没有写U或RU，没有补机架高度。没有并进FW54R或FW54R+。",
          [port("LAN口 7个10/100M自适应RJ45端口，WAN口 1个10/100M自适应RJ45端口")], "FAST", "network/fast-fw548r.pdf"),
    exact("NET-11420", "FW54R", FT, "https://service.fastcom.com.cn/upload/pdf/201606/200985104360.pdf",
          "4个10/100M LAN口，1个10/100M WAN口",
          "迅捷详细配置指南标题正好是FW54R，提供一个10/100M以太网(WAN)接口，内部集成四口交换机，提供四个10/100M以太网(LAN)接口。规格表LAN口4个10/100M自适应RJ45端口，WAN口1个10/100M自适应RJ45端口。页面没有写整机功耗，没有补功耗。外形尺寸160mm x 103mm x 29mm，页面没有写U或RU，没有补机架高度。加号没有补上。没有并进FW54R+。",
          [port("LAN口 4个10/100M自适应RJ45端口，WAN口 1个10/100M自适应RJ45端口")], "FAST", "network/fast-fw54r.pdf"),
    third("NET-11421", "FW54R+", FT, "https://detail.zol.com.cn/199/198188/param.shtml",
          "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "中关村参数页标题正好是FAST FW54R+，网络接口1个10/100Mbps WAN口，4个10/100Mbps LAN口。页面写了WAN和LAN，按原文写入。电源功率最大6.8W是电源功率，不是整机功耗，没有写入功耗。产品尺寸160×103×29mm，页面没有写U或RU，没有补机架高度。加号没有去掉。没有并进FW54R。迅捷官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("1个10/100Mbps WAN口 4个10/100Mbps LAN口")], "中关村在线"),
    exact("NET-11424", "FWR162C", FT, "https://www.fastcom.com.cn/product-specs-30.html",
          "1个WAN/LAN口，1个LAN口",
          "迅捷规格页标题正好是FWR162C，端口（LAN/WAN口）1个WAN/LAN口、1个LAN口、1个USB口（充电输出为5V/1A）。USB不是固定口。端口行没有写速率，没有补速率。页面没有写整机功耗，没有补功耗。外型尺寸81mm x 71mm x 28mm，页面没有写U或RU，没有补机架高度。没有并进FWR171、FWR171-3G、FWR300T+或FWR303，也没有抄已有规格的FWR100或FWR200。",
          [port("1个WAN/LAN口、1个LAN口")], "FAST"),
    exact("NET-11425", "FWR171", FT, "https://www.fastcom.com.cn/product-specs-28.html",
          "1个10/100M自适应LAN/WAN口",
          "迅捷规格页标题正好是FWR171，端口（LAN/WAN口）1个10/100M自适应LAN/WAN口，支持自动翻转（Auto MDI/MDIX）。USB供电不是整机功耗，没有写入功耗。外型尺寸56mm x 56mm x 18mm，页面没有写U或RU，没有补机架高度。3G没有补上。没有并进FWR171-3G，也没有抄已有规格的FWR100或FWR200。",
          [port("1个10/100M自适应LAN/WAN口，支持自动翻转（Auto MDI/MDIX）")], "FAST"),
    third("NET-11426", "FWR171-3G", FT, "https://detail.zol.com.cn/304/303660/param.shtml",
          "1个10/100Mbps LAN/WAN复用接口",
          "迅捷产品页标题正好是FWR171-3G，但规格表是空的，没有从FWR171抄口数。中关村参数页标题正好是FAST FWR171-3G，网络接口1个10/100Mbps LAN/WAN复用接口。页面没有写整机功耗，没有补功耗。产品尺寸56×56×18mm，页面没有写U或RU，没有补机架高度。3G没有去掉。没有并进FWR171。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("1个10/100Mbps LAN/WAN复用接口")], "中关村在线"),
    exact("NET-11428", "FWR300T+", FT, "https://service.fastcom.com.cn/upload/pdf/201606/200985101060.pdf",
          "4个10/100M LAN口，1个10/100M WAN口，功耗最大7W",
          "迅捷安装手册标题和附录正好是FWR300T+，LAN口4个10/100M自适应RJ45端口，WAN口1个10/100M自适应RJ45端口，功耗最大7W。用户手册同一型号写了WAN口和LAN口，额定电源DC 12V 1A是适配器电压，不是整机功耗。外形尺寸185mm×133mm×31mm，页面没有写U或RU，没有补机架高度。T和加号没有去掉。没有并进FWR303，也没有抄已有规格的FWR100或FWR200。",
          [port("LAN口 4个10/100M自适应RJ45端口，WAN口 1个10/100M自适应RJ45端口"), power("功耗：最大7W")], "FAST", "network/fast-fwr300t-plus.pdf"),
    third("NET-11429", "FWR303", FT, "https://detail.zol.com.cn/319/318070/param.shtml",
          "1个10/100Mbps WAN口，2个10/100Mbps LAN口",
          "中关村参数页标题正好是FAST FWR303，网络接口1个10/100Mbps WAN口，2个10/100Mbps LAN口。页面写了WAN和LAN，按原文写入。页面没有写整机功耗，没有补功耗。产品尺寸140×92×28mm，页面没有写U或RU，没有补机架高度。没有并进FWR300T+，也没有抄FWR300T+的口数。迅捷官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("1个10/100Mbps WAN口 2个10/100Mbps LAN口")], "中关村在线"),
    miss("NET-11433", "ERS553", AV, zol("ERS553"),
         "亚美亚官网打开的是Ethernet Routing Switch 5530-24TFD和ERS 5530，不是库内整串ERS553。没有抄已有规格的ERS352。" + MISS),
    exact("NET-11434", "IP Office 500", AV, "https://support.avaya.com/css/public/documents/100016335",
          "2个RJ45以太网口，标为LAN和WAN，10/100Mbps",
          "亚美亚安装说明正文正好写出IP Office 500，This unit has 2 RJ45 Ethernet ports, marked as LAN and WAN。同一文档写All IP Office LAN ports are 10/100Mbps auto-sensing。订货行IP Office 500 Base Unit不是库内整串，没有从订货行另抄。电话口不是以太网口。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。空格留着。没有并进IP Office 500V2。",
          [port("2 RJ45 Ethernet ports, marked as LAN and WAN，10/100Mbps")], "AVAYA"),
    miss("NET-11435", "IP Office 500V2", AV, zol("IP Office 500V2"),
         "亚美亚官网打开的是IP Office 500 V2、IP500 V2和IP Office 500v2，不是库内整串IP Office 500V2。V2前的空格没有补上，也没有并进IP Office 500。中关村检索打开的是IP Office 406V2，不是库内整串IP Office 500V2。" + MISS),
    exact("NET-11436", "MM710B", AV, "https://support.avaya.com/css/public/documents/101087622",
          "1 T1/E1 ISDN PRI trunk port",
          "亚美亚硬件说明表型号正好是MM710B，1 T1/E1 ISDN PRI trunk port。同一文档写The MM710B E1/T1 media module terminates an E1 or T1 trunk。G430概述表把MM710和MM710B写在同一格，口数同为1 T1/E1 ISDN PRI trunk port，没有只从合并格抄。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。没有并进MM716。",
          [port("1 T1/E1 ISDN PRI trunk port")], "AVAYA"),
    exact("NET-11437", "MM716", AV, "https://support.avaya.com/css/public/documents/101014322",
          "24 analog ports",
          "亚美亚G430概述表型号正好是MM716，24 analog ports。硬件说明同一型号写The MM716 provides 24 analog ports。模拟端口按原文写入，没有改成以太网口。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。没有并进MM710B。",
          [port("24 analog ports")], "AVAYA"),
    review("NET-11438", "G430", AV, "https://support.avaya.com/css/public/documents/101014322",
           "亚美亚2016年概述正好写出G430，One WAN 10/100 Ethernet port，Two LAN 10/100 RJ-45 Ethernet ports。2009年概述同一型号LAN features写Two LAN 10/100/1000，同一文档物理口表又写Two 10/100。两份官网文档同一栏LAN速率对不上，整条待核，口数没有写入。Services口不是固定口。没有抄已有规格的G450。"),
    miss("NET-11440", "servere Edition", AV, zol("servere Edition"),
         "亚美亚官网打开的是Server Edition，不是库内整串servere Edition。拼写和空格没有改。" + MISS),
    miss("NET-11442", "WC8180", AV, zol("WC8180"),
         "亚美亚官网打开的是Wireless Controller 8180和WLAN Controller 8180，不是库内整串WC8180。没有并进相近型号。" + MISS),
    miss("NET-11443", "ISX4000", EH, zol("ISX4000"),
         "毅航官网产品名是iSX-4000，产品简介标题是iSX4000，不是库内整串ISX4000。大小写和连字符没有改，也没有抄iSX4000的口数。没有并进ISX6000。" + MISS),
    miss("NET-11444", "ISX6000", EH, zol("ISX6000"),
         "毅航官网没有打开正好是ISX6000的规格列。没有并进ISX4000。" + MISS),
    review("NET-11449", "SN2201", NV, "https://networking-docs.nvidia.com/sn2201hw/specifications",
           "英伟达硬件手册正好写出SN2201，48 RJ45 ports of 1GbE and 4 QSFP28 ports of 100GbE，Typical power 98W。SN2000系列彩页SN2201列Typical Power 100W (estimated)。两份官网文档同一栏功耗对不上，整条待核，口数和功耗没有写入。系列页写了1U。没有并进SN2201_M，也没有抄已有规格的SN2010或SN2100。"),
    review("NET-11452", "SN3420", NV, "https://networking-docs.nvidia.com/sn3000hw/specifications",
           "英伟达硬件手册正好写出SN3420，48 SFP28 + 12 QSFP28，Typical power 202W，Throughput 4.8Tb/s。系列彩页规格列同一型号48 SFP28 25GbE + 12 QSFP28 100GbE，叙述又写up to 2.4 Tb/s。订货行MSN3420-CB2F写48 SFP28 ports and 6 QSFP28 ports。系列页写2.4Tb/s和1U。多份官网文档同一栏口数和吞吐对不上，整条待核，口数和功耗没有写入。没有并进SN3700或SN3700C。"),
    review("NET-11453", "SN3700", NV, "https://networking-docs.nvidia.com/sn3000hw/specifications",
           "英伟达硬件手册正好写出SN3700，32 QSFP56，250W，Throughput 6.4Tb/s，尺寸44mm x 428mm x 559mm。系列彩页规格列同一型号Throughput 12.8Tb/s。系列页写6.4Tb/s和1U。两份官网文档同一栏吞吐对不上，整条待核，口数和功耗没有写入。没有并进SN3700C或SN3750-SX，也没有抄已有规格的SN2700。"),
    review("NET-11454", "SN3700C", NV, "https://networking-docs.nvidia.com/sn3000hw/specifications",
           "英伟达硬件手册正好写出SN3700C，32 QSFP28，242W，Throughput 3.2Tb/s。系列彩页规格列同一型号Throughput 6.4Tb/s。系列页写3.2Tb/s和1U。两份官网文档同一栏吞吐对不上，整条待核，口数和功耗没有写入。C没有去掉。没有并进SN3700。"),
    exact("NET-11455", "SN3750-SX", NV, "https://www.nvidia.com/en-us/networking/ethernet-switching0/",
          "32x QSFP56 200GbE，1U",
          "英伟达系列页型号正好是SN3750-SX，Connectors 32x QSFP56 200GbE，Height 1U。当前硬件手册规格页没有再列出SN3750-SX，没有从旧检索摘要写入功耗。1U只放进规格正文，空的rack_units没有补。SX没有去掉。没有并进SN3700或SN3700C。",
          [port("32x QSFP56 200GbE"), tall("1U")], "NVIDIA"),
    review("NET-11456", "SN4410", NV, "https://www.nvidia.com/content/dam/en-zz/Solutions/networking/br-sn4000-series.pdf",
           "英伟达系列彩页规格列正好是SN4410，24 QSFP28-DD 100G + 8 QSFP-DD 400GbE。订货行写24 QSFP-DD28 and 8 QSFP-DD ports。系列页写24x QSFPDD-28 + 8x QSFPDD。当前硬件手册规格页没有列出SN4410。多份官网文档同一栏接口写法对不上，整条待核，口数没有写入。没有并进SN4600或SN4700。"),
    review("NET-11457", "SN4600", NV, "https://networking-docs.nvidia.com/sn4000hw/latest/specifications",
           "英伟达系列彩页规格列正好是SN4600，64 QSFP56 200GbE，深度568.5mm。硬件手册同一型号Connector cage 64 QSFP28，尺寸88mm x 428mm x 566.4mm，功耗600W。系列页写64x QSFP56 200GbE和2U。两份官网文档同一栏接口和深度对不上，整条待核，口数和功耗没有写入。没有并进SN4600C。"),
    review("NET-11458", "SN4600C", NV, "https://networking-docs.nvidia.com/sn4000hw/latest/specifications",
           "英伟达系列彩页规格列正好是SN4600C，64 QSFP28 100GbE，深度568.5mm。硬件手册同一型号64 QSFP28，尺寸88mm x 428mm x 566.4mm，功耗466W。系列页写64x QSFP28 100GbE和2U。两份官网文档同一栏深度对不上，整条待核，口数和功耗没有写入。C没有去掉。没有并进SN4600。"),
    review("NET-11459", "SN4700", NV, "https://networking-docs.nvidia.com/sn4000hw/latest/specifications",
           "英伟达硬件手册正好写出SN4700，Connector cage 32 QSFP-DD，Typical power 630W，Memory 16GB RAM, 60GB SSD，尺寸44mm x 428mm x 568.5mm。系列彩页规格列同一型号32 QSFP-DD 400GbE，深度568.5mm，SSD Memory 64GB。系列页写32x QSFPDD 400GbE和1U。两份官网文档同一栏SSD容量对不上，整条待核，口数和功耗没有写入。没有并进SN4600或SN4600C，也没有抄已有规格的SN5400或SN5600。"),
    miss("NET-11465", "ZE-301", YG, zol("ZE-301"),
         "硬功夫官网没有打开正好是ZE-301的规格列。中关村打开的是硬功夫 ZE-301(黑白色)，参数页是空的，不是库内整串ZE-301。没有并进ZE-690。" + MISS),
    miss("NET-11466", "ZE-690", YG, "https://detail.zol.com.cn/961/960821/param.shtml",
         "硬功夫官网没有打开正好是ZE-690的规格列。中关村参数页标题是硬功夫ZE-690，详细参数表是空的，没有可写入的口数。没有并进ZE-301。" + MISS),
    exact("NET-11467", "AFi-R", UB, "https://uk.store.ui.com/uk/en/products/amplifi-mesh-router",
          "1个GbE RJ45 WAN口，4个GbE RJ45 LAN口，功耗11W",
          "优倍快英国商店页正好写出AmpliFi HD Mesh Router AFi-R，Networking Interface WiFi (1) GbE RJ45 WAN (4) GbE RJ45 LAN，Max. Power Consumption 11W。日本商店同一型号口数和功耗一致。WiFi不是网口。页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("(1) GbE RJ45 WAN (4) GbE RJ45 LAN"), power("Max. Power Consumption 11W")], "UBNT"),
    review("NET-11480", "UAP-AC-IW", UB, "https://techspecs.ui.com/unifi/wifi/uap-ac-iw",
           "优倍快规格页正好写出UAP-AC-IW，Networking Interface (3) GbE RJ45 ports，Max. Power Consumption 7W (Excluding PoE output)，Dimensions 139.7 x 86.7 x 25.8 mm，Weight 200 g (7.1 oz)。快速入门同一型号Networking Interface (3) 10/100/1000 Ethernet Ports，Dimensions 25.75 mm，Weight 200 g (6.43 oz)，功耗7W，PoE passthrough时19W。两份官网文档同一栏尺寸、重量盎司和口速率写法对不上，整条待核，口数和功耗没有写入。没有抄已有规格的UAP-AC-HD、UAP-AC-Lite、UAP-AC-LR或UAP-AC-Pro。"),
    exact("NET-11484", "UC-CK", UB, "https://dl.ui.com/datasheets/unifi/UniFi_Cloud_Key_DS.pdf",
          "1个10/100/1000以太网口，功耗5W",
          "优倍快彩页Model正好是UC-CK，Networking Interface (1) 10/100/1000 Ethernet Port，Max. Power Consumption 5W。快速入门同一型号写Gigabit Ethernet port和5W，口数和功耗一致。USB Type C电源口不是固定口。Dimensions 21.7 x 43.4 x 121.9 mm，页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("(1) 10/100/1000 Ethernet Port"), power("Max. Power Consumption 5W")], "UBNT", "network/ubiquiti-uc-ck.pdf"),
    review("NET-11495", "USW-Flex", UB, "https://techspecs.ui.com/unifi/switching/usw-flex",
           "优倍快规格页正好写出USW-Flex，Port Layout 1 GbE RJ45和5 (4 PoE+; 1 PoE++) (1G/100M/10M)，Max. Power Consumption 5W (Excluding PoE Output)。快速入门同一型号写RJ45 ports support 10/100/1000 Mbps，Max. Power Consumption (Excluding PoE Output) 7W。两份官网文档同一栏口数写法和功耗对不上，整条待核，口数和功耗没有写入。没有抄已有规格的USW-Flex-Mini、USW-16-POE或USW-24-POE。"),
    miss("NET-11498", "901-7363-WW00", RK, zol("901-7363-WW00"),
         "优科7300彩页订货行是901-7363-XX00，不是库内整串901-7363-WW00。XX是占位，没有改成WW00。整串没有拆开。" + MISS),
    miss("NET-11499", "ICX 7372", RK, zol("ICX 7372"),
         "优科官网打开的是ZoneFlex 7372，不是库内整串ICX 7372。空格留着，没有并进ICX 7982。" + MISS),
    miss("NET-11500", "ICX 7982", RK, zol("ICX 7982"),
         "优科官网打开的是ZoneFlex 7982，订货行是901-7982-XX00，不是库内整串ICX 7982。空格留着，没有并进ICX 7372。" + MISS),
    miss("NET-11501", "Ruckus R610", RK, zol("Ruckus R610"),
         "优科资料页标题是R610，订货行是901-R610-XX00，不是库内整串Ruckus R610。整串没有拆成R610，也没有去掉Ruckus。中关村检索没有打开这一款的参数页。" + MISS),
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
    if counts != {"完全匹配": 14, "三方": 10, "仍未找到": 13, "待核": 13}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 29:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47590:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47590).model != "FAC2100R":
        raise RuntimeError("47590")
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
    if unmapped(db) != 5880:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47590, True):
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
    if new_ids != list(range(47591, 47615)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47591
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
    if unmapped(db) != 5856:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47614, True):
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
    if detail.cell(7118, 2).value != "NET-11324" or detail.cell(7118, 4).value != "FAC2600R" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 453 or pending.cell(453, 2).value != "NET-11324" or last_filled(third_sheet) != 684 or third_sheet.cell(684, 2).value != "NET-11312" or alias.max_row != 40 or last_filled(params) != 9636:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9636, 2).value != "NET-11323":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7118,)}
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
    if detail.cell(7118, 2).value != "NET-11324" or detail.cell(7119, 2).value != "NET-11326" or detail.cell(7168, 2).value != "NET-11501" or detail.cell(7169, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 466 or pending.cell(454, 2).value != "NET-11346" or pending.cell(466, 2).value != "NET-11495":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9665 or params.cell(9637, 2).value != "NET-11329" or params.cell(9665, 2).value != "NET-11484":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 694 or third_sheet.cell(685, 2).value != "NET-11329" or third_sheet.cell(694, 2).value != "NET-11429" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7168"
    params.auto_filter.ref = "A1:H9665"
    pending.auto_filter.ref = "A1:F466"
    third_sheet.auto_filter.ref = "A1:H694"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 14，系列级参数 0，三方 10，仍未找到 13，待核 13，并入别名 0。口数只抄标题正好是这一款的那一栏。小写、d、G、P、PS、加号、3G、T、C、SX、空格和整串没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 14, 0, 10, 13, 13, 0)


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

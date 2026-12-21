"""追加 NET-11747 到 NET-11797 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b149"
START = 7319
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
    + list(range(47654, 47670))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563)) + (47563, 47564, 47566, 47567) + tuple(range(47568, 47591)) + tuple(range(47591, 47615)) + tuple(range(47615, 47633)) + (47633, 47634) + tuple(range(47637, 47649)) + (47650, 47651, 47653) + tuple(range(47654, 47670))
SKIP = {
    "NET-11771": 44878,
}
SKIP_RACK = {}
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
    review("NET-11747", "DI-7003G", DL, CN + "DI-7003G",
           "友讯中国规格页标题正好是DI-7003G。Wan口写4/3/2/1（最大4WAN），Lan口写1/2/3/4 (最大4LAN)。口数是可变范围，不能写成固定口数，整条待核，口数没有写入。USB接口不是固定口。功耗≦12W没有单独写入。G没有去掉，没有并进DI-7008MINI或DI-700WP，也没有并进待核的DI-7001W、DI-7002+或DI-7002W+。"),
    exact("NET-11748", "DI-7008MINI", DL, CN + "DI-7008MINI",
          "Wan口1，Lan口（POE）7，功耗≤65 W （带 POE）",
          "友讯中国规格页标题正好是DI-7008MINI。Wan口1，Lan口（POE）7，端口速率10/100/1000Mbps自适应，功耗≤65 W （带 POE）。电源DC 52V是适配器电压，不是整机功耗，没有另写。Reset按键不是固定口。页面没有写U或RU，没有补机架高度。MINI没有去掉，没有并进DI-7003G或DI-700WP，也没有并进待核的DI-7001W、DI-7002+或DI-7002W+。",
          [port("Wan口1，Lan口（POE）7，端口速率10/100/1000Mbps自适应"), power("≤65 W （带 POE）")], "D-Link"),
    exact("NET-11749", "DI-700WP", DL, CN + "DI-700WP",
          "2个 10/100 Mbps 自适应有线网络接口",
          "友讯中国规格页标题正好是DI-700WP。设备接口2个 10/100 Mbps 自适应有线网络接口。页面没有写整机功耗，没有补功耗。电源POE 802.3af or DC 12V/1A是供电方式，不是整机功耗。无线速率不是网口。页面没有写U或RU，没有补机架高度。WP没有去掉，没有并进DI-7003G或DI-7008MINI。",
          [port("2个 10/100 Mbps 自适应有线网络接口")], "D-Link"),
    exact("NET-11750", "DI-704P", DL, "https://www.dlink.com/bg/bg/-/media/consumer_products/di/di-704p/datasheet/di_704p_datasheet_en_uk.pdf",
          "1 10BASE-T WAN，4 10/100Mbps LAN，功耗4.5 watts max.",
          "友讯彩页标题正好是DI-704P。订货行写1 10BASE-T port (for ADSL/cable modem connection)和4 10/100Mbps LAN switch ports，Power Consumption写4.5 watts max.。手册规格写4 x NWay 10BASE-T/100BASE-TX Fast Ethernet LAN和1 x 10BASE-T WAN，口数一致。手册写DC 5V 2A是适配器电压，不是整机功耗。并口和RS-232不是固定以太网口。页面没有写U或RU，没有补机架高度。P没有去掉，没有抄DI-704。",
          [port("1 10BASE-T port，4 10/100Mbps LAN switch ports"), power("4.5 watts max.")], "D-Link", "network/dlink-di-704p.pdf"),
    review("NET-11751", "DI-7100", DL, "https://detail.zol.com.cn/203/202835/param.shtml",
           "友讯中国规格页没有打开正好是DI-7100的规格列。中关村参数页标题正好是D-Link DI-7100，广域网接口写1-4个，局域网接口写4-1个。口数是可变范围，不能写成固定口数，整条待核，口数没有写入。电源功率≤12W没有单独写入。没有并进DI-7100W。"),
    review("NET-11752", "DI-7100W", DL, "https://detail.zol.com.cn/360/359771/param.shtml",
           "友讯中国规格页没有打开正好是DI-7100W的规格列。中关村参数页标题正好是D-Link DI-7100W，网络接口写4-2个10/100Mbps WAN口和1-3个10/100Mbps LAN口。口数是可变范围，不能写成固定口数，整条待核，口数没有写入。电源功率≤10W没有单独写入。W没有去掉，没有并进DI-7100。"),
    exact("NET-11753", "DI-714P+", DL, "http://www.dlink.com/-/media/Consumer_Products/DI/DI%20714P%20Plus/Datasheet/DI_714P_Plus_Datasheet.pdf",
          "1 - 10/100 WAN Ethernet Port，4 - 10/100 LAN Ethernet Ports",
          "友讯彩页标题正好是DI-714P+。Ports写1 - 10/100 WAN Ethernet Port和4 - 10/100 LAN Ethernet Ports。并口打印机口不是固定以太网口。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。P和加号没有去掉，没有并进DI-724P+。",
          [port("1 - 10/100 WAN Ethernet Port，4 - 10/100 LAN Ethernet Ports")], "D-Link", "network/dlink-di-714p-plus.pdf"),
    review("NET-11754", "DI-7200", DL, "https://detail.zol.com.cn/router/index202836.shtml",
           "友讯中国规格页没有打开正好是DI-7200的规格列。中关村产品页标题正好是D-Link DI-7200，广域网接口写2或4个，局域网接口写3或1个。口数是可变范围，不能写成固定口数，整条待核，口数没有写入。没有并进DI-7200+。"),
    review("NET-11755", "DI-7200+", DL, "https://detail.zol.com.cn/1205/1204267/param.shtml",
           "友讯中国规格页没有打开正好是DI-7200+的规格列。中关村参数页标题正好是D-Link DI-7200+，广域网接口写4/3/2/1个，局域网接口写1/2/3/4个。口数是可变范围，不能写成固定口数，整条待核，口数没有写入。USB不是固定口。电源功率≤12W没有单独写入。加号没有去掉，没有并进DI-7200。"),
    miss("NET-11756", "DI-724P+", DL, CN + "DI-724P%2B",
         "友讯中国规格页没有打开正好是DI-724P+的规格列。P和加号没有去掉，没有并进DI-714P+。" + MISS),
    review("NET-11757", "DI-7300", DL, "https://detail.zol.com.cn/203/202837/param.shtml",
           "友讯中国规格页没有打开正好是DI-7300的规格列。中关村参数页标题正好是D-Link DI-7300，广域网接口写2或4个，局域网接口写3或2个。口数是可变范围，不能写成固定口数，整条待核，口数没有写入。没有并进DI-7400或DI-7500。"),
    miss("NET-11758", "DI-7400", DL, zol("DI-7400"),
         "友讯中国规格页没有打开正好是DI-7400的规格列。中关村检索打开的是DI-7400G，不是库内整串DI-7400，没有写入。没有并进DI-7300或DI-7500。" + MISS),
    third("NET-11759", "DI-7500", DL, "https://detail.zol.com.cn/263/262928/param.shtml",
          "广域网接口2个，局域网接口4个",
          "友讯中国规格页没有打开正好是DI-7500的规格列。中关村参数页标题正好是D-Link DI-7500，广域网接口2个，局域网接口4个。产品页标题相同，广域网接口2个，局域网接口4个，口数一致。传输速率10/100/1000Mbps。电源功率最大25W是电源功率，不是整机功耗，没有写入。没有并进DI-7300或DI-7400。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("广域网接口2个，局域网接口4个")], "中关村在线"),
    exact("NET-11760", "DI-800WF", DL, CN + "DI-800WF",
          "2个 10/1000Mbps 自适应有线网络接口",
          "友讯中国规格页标题正好是DI-800WF。设备接口2个 10/1000Mbps 自适应有线网络接口。页面原文没有写成10/100/1000，没有改写。页面没有写整机功耗，没有补功耗。电源POE 802.3af/at是供电方式，不是整机功耗。无线速率不是网口。页面没有写U或RU，没有补机架高度。WF没有去掉，没有并进DI-800WP。",
          [port("2个 10/1000Mbps 自适应有线网络接口")], "D-Link"),
    exact("NET-11761", "DI-800WP", DL, CN + "DI-800WP",
          "1个 10/100 /1000Mbps 自适应有线 WAN 口 (POE 口)，1个 10/100/1000 Mbps 自适应有线 LAN 口",
          "友讯中国规格页标题正好是DI-800WP。设备接口写1个 10/100 /1000Mbps 自适应有线 WAN 口 (POE 口)和1个 10/100/1000 Mbps 自适应有线 LAN 口。页面标明了WAN和LAN，按原文写入。页面没有写整机功耗，没有补功耗。电源适配器48V和DC 12V/1.5A不是整机功耗。无线速率不是网口。页面没有写U或RU，没有补机架高度。WP没有去掉，没有并进DI-800WF。",
          [port("1个 10/100 /1000Mbps 自适应有线 WAN 口 (POE 口)，1个 10/100/1000 Mbps 自适应有线 LAN 口")], "D-Link"),
    exact("NET-11762", "DI-804HV", DL, "https://www.dlink.com/uk/en/-/media/business_products/di/di-804hv/datasheet/di_804hv_datasheet_en_uk.pdf",
          "1 RJ-45 10BASE-T/100BASE-TX WAN，4 RJ-45 10/100Mbps LAN",
          "友讯彩页标题正好是DI-804HV。规格写1 RJ-45 10BASE-T/100BASE-TX port for DSL/Cable modem connection和4 RJ-45 10BASE-T/100BASE-TX 10/100Mbps LAN switch ports。COM/RS-232不是固定以太网口。Power Supply写的是供电，不是整机功耗，没有写入。尺寸190 x 117 x 31 mm，页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("1 RJ-45 10BASE-T/100BASE-TX WAN，4 RJ-45 10/100Mbps LAN")], "D-Link", "network/dlink-di-804hv.pdf"),
    miss("NET-11763", "DI-824VUP", DL, CN + "DI-824VUP",
         "友讯中国规格页没有打开正好是DI-824VUP的规格列。官网快速安装指南这次没有下载到可抽出正文的文件，检索摘要不能当结论。加号没有补上，没有并进DI-824VUP+，也没有抄DI-824VUP+的口数。" + MISS),
    exact("NET-11764", "DI-824VUP+", DL, "http://www.dlink.com/-/media/Consumer_Products/DI/DI%20824VUPPlus/Datasheet/DI_824VUP_plus_datasheet_en_uk.pdf",
          "1 10/100BASE-TX WAN，4 10/100BASE-TX LAN",
          "友讯彩页标题正好是DI-824VUP+。WAN Ports写10/100BASE-TX port for connection to DSL/cable modem，LAN Ports写4 10/100BASE-TX ports with auto MDI/MDIX。COM、并口和USB不是固定以太网口。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。加号没有去掉，没有并进DI-824VUP。",
          [port("10/100BASE-TX WAN，4 10/100BASE-TX LAN")], "D-Link", "network/dlink-di-824vup-plus.pdf"),
    miss("NET-11765", "DI-860WP", DL, CN + "DI-860WP",
         "友讯中国规格页没有打开正好是DI-860WP的规格列。中关村厂商频道和对比页不能当这一款的参数页。WP没有去掉，没有并进相近型号，也没有抄DI-860WP-CI。" + MISS),
    exact("NET-11766", "DIR-300", DL, "https://www.dlink.com/uk/en/products/dir-300-wireless-g-router",
          "1 x Fast Ethernet WAN，4 x Fast Ethernet LAN",
          "友讯英国产品页标题正好是DIR-300。Wired interface写1 x Fast Ethernet WAN和4 x Fast Ethernet LAN。彩页标出10/100BASE-TX Ethernet LAN Ports和10/100BASE-TX Ethernet WAN Port。手册写four LAN ports，口数一致。电源输入是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("1 x Fast Ethernet WAN，4 x Fast Ethernet LAN")], "D-Link", "network/dlink-dir-300.pdf"),
    miss("NET-11767", "DIR-457U", DL, CN + "DIR-457U",
         "友讯中国规格页没有打开正好是DIR-457U的规格列。官网彩页标题是DIR-457，少了库内整串里的U，没有写入。太平洋历史列表写出DIR-457U，但没有打开这一款的产品页或参数页。U没有去掉。" + MISS),
    exact("NET-11768", "DIR-503", DL, CN + "DIR-503",
          "1个 10/100 WAN/LAN 端口",
          "友讯中国规格页标题正好是DIR-503。设备接口写1个 10/100 WAN/LAN 端口。页面没有把WAN和LAN拆开，按原文写入，没有自行分成WAN和LAN。页面没有写整机功耗，没有补功耗。输入电源是适配器，不是整机功耗。没有并进DIR-503A。",
          [port("1个 10/100 WAN/LAN 端口")], "D-Link"),
    third("NET-11769", "DIR-503A", DL, "https://detail.zol.com.cn/371/370021/param.shtml",
          "1个10/100Mbps LAN/WAN复用接口",
          "友讯中国规格页没有打开正好是DIR-503A的规格列。中关村参数页标题正好是D-Link DIR-503A，网络接口写1个10/100Mbps LAN/WAN复用接口。产品页标题相同，网络接口相同。USB不是固定口。A没有去掉，没有并进DIR-503。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("1个10/100Mbps LAN/WAN复用接口")], "中关村在线"),
    exact("NET-11770", "DIR-505", DL, "https://www.dlink.com/-/media/Consumer_Products/DIR/DIR%20505/Datasheet/DIR_505_datasheet_en.pdf",
          "WAN/LAN Fast Ethernet port",
          "友讯彩页标题正好是DIR-505。Device interfaces写WAN/LAN Fast Ethernet port。另一份官网彩页写WAN/LAN 10/100 Ethernet port，都是同一个WAN/LAN以太网口，没有拆成WAN和LAN。USB不是固定口。页面没有写整机功耗，没有补功耗。没有并进相近型号，也没有抄已有规格的DIR-506L。",
          [port("WAN/LAN Fast Ethernet port")], "D-Link", "network/dlink-dir-505.pdf"),
    exact("NET-11772", "DIR-508L", DL, CN + "DIR-508L",
          "1个 10/100 LAN 端口",
          "友讯中国规格页标题正好是DIR-508L。硬件接口写1个 10/100 LAN 端口。页面没有写WAN，没有补WAN。USB和存储卡槽不是固定口。页面没有写整机功耗，没有补功耗。L没有去掉，没有并进DIR-510L，也没有抄已有规格的DIR-506L。",
          [port("1个 10/100 LAN 端口")], "D-Link"),
    exact("NET-11773", "DIR-510L", DL, CN + "DIR-510L",
          "1个 10/100 LAN 端口",
          "友讯中国规格页标题正好是DIR-510L。硬件接口写1个 10/100 LAN 端口。页面没有写WAN，没有补WAN。USB和存储卡槽不是固定口。页面没有写整机功耗，没有补功耗。L没有去掉，没有并进DIR-508L，也没有抄已有规格的DIR-506L。",
          [port("1个 10/100 LAN 端口")], "D-Link"),
    review("NET-11774", "DIR-512", DL, "https://detail.zol.com.cn/240/239888/param.shtml",
           "友讯中国规格页没有打开正好是DIR-512的规格列。中关村参数页标题正好是D-Link DIR-512，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。没有并进DIR-513或DIR-516。"),
    exact("NET-11775", "DIR-513", DL, CN + "DIR-513",
          "1个 10/100 WAN/LAN 端口",
          "友讯中国规格页标题正好是DIR-513。设备接口写1个 10/100 WAN/LAN 端口。页面没有把WAN和LAN拆开，按原文写入。输入电源内置插座和额定输出不是整机功耗，没有写入。没有并进DIR-512或DIR-516。",
          [port("1个 10/100 WAN/LAN 端口")], "D-Link"),
    exact("NET-11776", "DIR-516", DL, CN + "DIR-516",
          "1个 10/100 WAN/LAN 端口",
          "友讯中国规格页标题正好是DIR-516。设备接口写1个 10/100 WAN/LAN 端口。页面没有把WAN和LAN拆开，按原文写入。USB2.0输入不是固定以太网口。页面没有写整机功耗，没有补功耗。没有并进DIR-512或DIR-513。",
          [port("1个 10/100 WAN/LAN 端口")], "D-Link"),
    exact("NET-11777", "DIR-600", DL, "https://www.dlink.com/uk/en/products/dir-600-wireless-n-150-home-router",
          "1 x Fast Ethernet WAN，4 x Fast Ethernet LAN",
          "友讯英国产品页标题正好是DIR-600。Wired interface写1 x Fast Ethernet WAN和4 x Fast Ethernet LAN。C1彩页标出10/100BASE-TX Ethernet LAN Ports和WAN Port，并写4-port 10/100BASE-TX Ethernet switch。B5彩页写4-port 10/100BASE-TX Ethernet switch，没有另写冲突口数。电源输入是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-600A、DIR-600L、DIR-600M、DIR-600N或DIR-600NW。",
          [port("1 x Fast Ethernet WAN，4 x Fast Ethernet LAN")], "D-Link", "network/dlink-dir-600.pdf"),
    miss("NET-11778", "DIR-600A", DL, "https://product.pconline.com.cn/history/wireless_router/d_link/c10188/s5.shtml",
         "友讯中国规格页没有打开正好是DIR-600A的规格列。太平洋历史列表写出这一款名称和1个广域网接口、4个局域网接口，但没有打开这一款的产品页或参数页，列表页不能当参数页写入。A没有去掉，没有并进DIR-600、DIR-600L、DIR-600M、DIR-600N或DIR-600NW。中关村检索没有打开这一款的参数页，京东打开是验证页。"),
    exact("NET-11779", "DIR-600L", DL, "http://content.us.dlink.com/wp-content/uploads/2014/03/DIR-600L_REVB_DATASHEET_1.00_EN.pdf",
          "4 Fast Ethernet Ports，Internet Port",
          "友讯彩页标题正好是DIR-600L。正文写4 Fast Ethernet Ports，规格写4-Port 10/100 Switch，背面图标出Internet Port。4个以太网口和Internet Port分开写，没有把Internet Port算进这4口。页面没有写整机功耗，没有补功耗。电源输入5 V DC/1 A是适配器电压。尺寸没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-600、DIR-600A、DIR-600M、DIR-600N或DIR-600NW。",
          [port("4 Fast Ethernet Ports，Internet Port")], "D-Link", "network/dlink-dir-600l.pdf"),
    review("NET-11780", "DIR-600M", DL, "https://detail.zol.com.cn/235/234587/param.shtml",
           "友讯中国规格页没有打开正好是DIR-600M的规格列。中关村参数页标题正好是D-Link DIR-600M，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。M没有去掉，没有并进DIR-600、DIR-600A、DIR-600L、DIR-600N或DIR-600NW。"),
    review("NET-11781", "DIR-600N", DL, "https://detail.zol.com.cn/279/278084/param.shtml",
           "友讯中国规格页没有打开正好是DIR-600N的规格列。中关村参数页标题是D-link DIR-600N，型号整串正好是DIR-600N，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。N没有去掉，没有并进DIR-600、DIR-600A、DIR-600L、DIR-600M或DIR-600NW。"),
    third("NET-11782", "DIR-600NW", DL, "https://product.pconline.com.cn/router/d_link/501742_detail.html",
          "广域网接口1个，局域网接口4个以太网口",
          "友讯中国规格页没有打开正好是DIR-600NW的规格列。太平洋参数页标题正好是D-Link DIR-600NW，产品型号DIR-600NW，广域网接口1个，局域网接口4个以太网口。口数栏没有写速率，没有补速率。电源DC 5V，1A是适配器电压，不是整机功耗。NW没有去掉，没有并进DIR-600、DIR-600A、DIR-600L、DIR-600M或DIR-600N。中关村检索没有打开这一款的参数页，京东打开是验证页。",
          [port("广域网接口1个，局域网接口4个以太网口")], "太平洋电脑网"),
    exact("NET-11783", "DIR-601", DL, "http://legacyfiles.us.dlink.com/DIR-601/REVA/DIR-601_REVA_MANUAL_1.00_EN.PDF",
          "LAN Ports (1-4)，Internet Port",
          "友讯手册标题正好是DIR-601。硬件说明写LAN Ports (1-4)和Internet Port。REVB手册同样写LAN Ports (1-4)和Internet Port，口数一致。手册写10/100 Ethernet，REVB指示灯写LAN (10/100)。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-602、DIR-603或DIR-604。",
          [port("LAN Ports (1-4)，Internet Port")], "D-Link"),
    review("NET-11784", "DIR-602", DL, "https://detail.zol.com.cn/235/234591/param.shtml",
           "友讯中国规格页没有打开正好是DIR-602的规格列。中关村参数页标题正好是D-Link DIR-602，网络接口写1个10/100Mbps WAN口和2个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。没有并进DIR-601、DIR-603或DIR-604。"),
    review("NET-11785", "DIR-603", DL, "https://detail.zol.com.cn/276/275199/param.shtml",
           "友讯中国规格页没有打开正好是DIR-603的规格列。中关村参数页标题正好是D-Link DIR-603，网络接口写1个10/100Mbps WAN口和1个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。没有并进DIR-601、DIR-602或DIR-604。"),
    miss("NET-11786", "DIR-604", DL, "https://product.pconline.com.cn/history/wireless_router/d_link/c13852_c14632/s11.shtml",
         "友讯中国规格页没有打开正好是DIR-604的规格列。太平洋历史列表写出这一款名称和1个局域网接口，但没有打开这一款的产品页或参数页，列表页不能当参数页写入。没有并进DIR-601、DIR-602或DIR-603。中关村检索没有打开这一款的参数页，京东打开是验证页。"),
    miss("NET-11787", "DIR-605", DL, CN + "DIR-605",
         "友讯中国规格页没有打开正好是DIR-605的规格列。官网彩页这次没有下载到可抽出正文的文件，检索摘要不能当结论。没有并进DIR-605L或DIR-605R，也没有抄DIR-605L的口数。" + MISS),
    exact("NET-11788", "DIR-605L", DL, CN + "DIR-605L",
          "4个 10/100 LAN 端口，1个 10/100 WAN 端口",
          "友讯中国规格页标题正好是DIR-605L。接口写4个 10/100 LAN 端口和1个 10/100 WAN 端口。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。L没有去掉，没有并进DIR-605或DIR-605R。",
          [port("4个 10/100 LAN 端口，1个 10/100 WAN 端口")], "D-Link"),
    review("NET-11789", "DIR-605R", DL, "https://detail.zol.com.cn/225/224379/param.shtml",
           "友讯中国规格页没有打开正好是DIR-605R的规格列。中关村参数页标题正好是D-Link DIR-605R，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。R没有去掉，没有并进DIR-605或DIR-605L。"),
    review("NET-11790", "DIR-607", DL, "https://detail.zol.com.cn/381/380759/param.shtml",
           "友讯中国规格页没有打开正好是DIR-607的规格列。中关村参数页标题正好是D-Link DIR-607，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。没有并进相近型号。"),
    exact("NET-11791", "DIR-612", DL, CN + "DIR-612",
          "4个 10/100 LAN 端口，1个 10/100 WAN 端口",
          "友讯中国规格页标题正好是DIR-612。设备接口写4个 10/100 LAN 端口和1个 10/100 WAN 端口。输入电源DC 12V 500mA是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-612B。",
          [port("4个 10/100 LAN 端口，1个 10/100 WAN 端口")], "D-Link"),
    exact("NET-11792", "DIR-612B", DL, CN + "DIR-612B",
          "4个 10/100 LAN 端口，1个 10/100 WAN 端口",
          "友讯中国规格页标题正好是DIR-612B。设备接口写4个 10/100 LAN 端口和1个 10/100 WAN 端口。输入电源DC 12V 500mA是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。B没有去掉，没有并进DIR-612。",
          [port("4个 10/100 LAN 端口，1个 10/100 WAN 端口")], "D-Link"),
    exact("NET-11793", "DIR-613", DL, CN + "DIR-613",
          "4个 10/100 LAN 端口，1个 10/100 WAN 端口",
          "友讯中国规格页标题正好是DIR-613。设备接口写4个 10/100 LAN 端口和1个 10/100 WAN 端口。输入电源DC 5V 1A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("4个 10/100 LAN 端口，1个 10/100 WAN 端口")], "D-Link"),
    exact("NET-11794", "DIR-615", DL, CN + "DIR-615",
          "4个 10/100 LAN 端口，1个 10/100 WAN 端口",
          "友讯中国规格页标题正好是DIR-615。设备接口写4个 10/100 LAN 端口和1个 10/100 WAN 端口。英国彩页写4 10/100 LAN Ports和1 10/100 WAN Port，口数一致。中国页没有写整机功耗，没有补功耗。输入电源DC 5V 1A是适配器电压。页面没有写U或RU，没有补机架高度。没有并进DIR-615(C2)或DIR-615L。",
          [port("4个 10/100 LAN 端口，1个 10/100 WAN 端口")], "D-Link"),
    third("NET-11795", "DIR-615(C2)", DL, "https://product.pconline.com.cn/wireless_router/d_link/538548_detail.html",
          "1×10/100Mbps WAN口，4×10/100Mbps LAN口",
          "友讯中国规格页没有打开正好是DIR-615(C2)的规格列。太平洋参数页标题正好是D-Link DIR-615(C2)，产品型号DIR-615(C2)，广域网接口1×10/100Mbps WAN口，局域网接口4×10/100Mbps LAN口。中关村标题是D-Link DIR-615 C2，中间有空格、没有括号，不是库内整串，没有用这一页写入。括号和C2没有去掉，没有并进DIR-615或DIR-615L。京东打开是验证页。",
          [port("1×10/100Mbps WAN口，4×10/100Mbps LAN口")], "太平洋电脑网"),
    review("NET-11796", "DIR-615L", DL, "https://detail.zol.com.cn/206/205939/param.shtml",
           "友讯中国规格页没有打开正好是DIR-615L的规格列。中关村参数页标题正好是D-Link DIR-615L，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。L没有去掉，没有并进DIR-615或DIR-615(C2)。"),
    exact("NET-11797", "DIR-616", DL, CN + "DIR-616",
          "4个 10/100 LAN 端口，1个 10/100 WAN 端口",
          "友讯中国规格页标题正好是DIR-616。设备接口写4个 10/100 LAN 端口和1个 10/100 WAN 端口。输入电源12V 0.5A是适配器电压，不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DIR-615。",
          [port("4个 10/100 LAN 端口，1个 10/100 WAN 端口")], "D-Link"),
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
    if counts != {"待核": 14, "仍未找到": 8, "完全匹配": 24, "三方": 4}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 30:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47669:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47669).model != "DI-634M":
        raise RuntimeError("47669")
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
    if unmapped(db) != 5805:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47669, True):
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
    if new_ids != list(range(47670, 47698)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47670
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
    if unmapped(db) != 5777:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47697, True):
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
    if detail.cell(7318, 2).value != "NET-11746" or detail.cell(7318, 4).value != "DI-7002W+" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 541 or pending.cell(541, 2).value != "NET-11746" or last_filled(third_sheet) != 703 or third_sheet.cell(703, 2).value != "NET-11740" or alias.max_row != 40 or last_filled(params) != 9762:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9762, 2).value != "NET-11743":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7318,)}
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
    if detail.cell(7318, 2).value != "NET-11746" or detail.cell(7319, 2).value != "NET-11747" or detail.cell(7368, 2).value != "NET-11797" or detail.cell(7369, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 555 or pending.cell(542, 2).value != "NET-11747" or pending.cell(555, 2).value != "NET-11796":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9792 or params.cell(9763, 2).value != "NET-11748" or params.cell(9792, 2).value != "NET-11797":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 707 or third_sheet.cell(704, 2).value != "NET-11759" or third_sheet.cell(707, 2).value != "NET-11795" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7368"
    params.auto_filter.ref = "A1:H9792"
    pending.auto_filter.ref = "A1:F555"
    third_sheet.auto_filter.ref = "A1:H707"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 24，系列级参数 0，三方 4，仍未找到 8，待核 14，并入别名 0。口数只抄标题正好是这一款的那一栏。G、MINI、WP、P、W、加号、A、L、R、B、M、N、NW、括号和C2没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 24, 0, 4, 8, 14, 0)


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

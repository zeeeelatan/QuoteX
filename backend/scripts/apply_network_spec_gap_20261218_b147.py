"""追加 NET-11605 到 NET-11673 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b147"
START = 7219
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
    "NET-11502", "NET-11523", "NET-11524", "NET-11532", "NET-11557", "NET-11558",
    "NET-11562", "NET-11575", "NET-11578", "NET-11580", "NET-11582", "NET-11583",
    "NET-11585", "NET-11586", "NET-11589", "NET-11590", "NET-11593", "NET-11595",
    "NET-11596", "NET-11599",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563)) + (47563, 47564, 47566, 47567) + tuple(range(47568, 47591)) + tuple(range(47591, 47615)) + tuple(range(47615, 47633))
SKIP = {
    "NET-11606": 41455, "NET-11608": 41433, "NET-11614": 41250, "NET-11615": 41144,
    "NET-11619": 40401, "NET-11636": 40504, "NET-11641": 38422, "NET-11653": 41221,
    "NET-11654": 41249, "NET-11656": 41239, "NET-11659": 41294, "NET-11660": 41200,
    "NET-11661": 41287, "NET-11663": 41201, "NET-11664": 41264, "NET-11666": 41266,
    "NET-11667": 41293, "NET-11668": 41288, "NET-11669": 41262,
}
SKIP_RACK = {
    "NET-11636": 1.0, "NET-11653": 1.0, "NET-11656": 1.0, "NET-11659": 1.0,
    "NET-11660": 1.0, "NET-11661": 1.0, "NET-11663": 1.0, "NET-11664": 1.0,
    "NET-11666": 1.0, "NET-11667": 1.0, "NET-11668": 1.0, "NET-11669": 1.0,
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
CN = "https://www.dlink.com.cn/techsupport/ProductInfo.aspx?m="
ROWS = [
    review("NET-11605", "DES-1048G", DL, "https://support.dlink.com/resource/products/DES-1048G/REVA/DES-1048G_MANUAL_1.00_EN.PDF",
           "友讯手册标题正好是DES-1048G。规格表Ports写48 10/100BASE-T Ethernet ports in front panel和2 1000Mbps Mini-GBIC ports，Power Consumption 24 watts maximum，Dimensions 441 mm x 309 mm x 44 mm (1U)。特点又写2 optional Mini-GBIC ports。同一份手册把Mini-GBIC写成固定口又写成可选口，整条待核，口数没有写入。Console不是固定口。1U若写入只放规格正文，空的rack_units不补。G没有去掉，没有并进已写入的DES-1048。"),
    exact("NET-11607", "DES-105-CN", DL, CN + "DES-105-CN",
          "5个10/100 Mbps口，最大功耗2.15 W",
          "友讯中国规格页型号正好是DES-105-CN。网络接口5个10/100 Mbps口，最大功耗2.15 W。设备尺寸100 x 64 x 25 mm，页面没有写U或RU，没有补机架高度。输入电源直流5V/0.6A是适配器电压，不是整机功耗，没有另写。CN没有去掉，没有抄已有规格的DES-105。",
          [port("5个10/100 Mbps口"), power("2.15 W")], "D-Link"),
    exact("NET-11609", "DES-1100-08", DL, CN + "DES-1100-08",
          "8个10/100Mbps RJ45",
          "友讯中国规格页型号正好是DES-1100-08。接口8个10/100Mbps RJ45。页面没有写整机功耗，没有补功耗。尺寸280*180*44mm，页面没有写U或RU，没有补机架高度。没有并进DES-1100-16、DES-1100-24或DES-1100-26。",
          [port("8个10/100Mbps RJ45")], "D-Link"),
    exact("NET-11610", "DES-1100-16", DL, CN + "DES-1100-16",
          "16个10/100BASE-TX接口，最大功率消耗5.96W",
          "友讯中国规格页型号正好是DES-1100-16。接口16个10/100BASE-TX接口，最大功率消耗5.96W。尺寸280 x 125 x 44mm，页面没有写U或RU，没有补机架高度。没有并进DES-1100-08、DES-1100-24或DES-1100-26。",
          [port("16个10/100BASE-TX接口"), power("5.96W")], "D-Link"),
    exact("NET-11611", "DES-1100-24", DL, CN + "DES-1100-24",
          "24个10/100BASE-TX接口，最大功率消耗7.68W",
          "友讯中国规格页型号正好是DES-1100-24。接口24个10/100BASE-TX接口，最大功率消耗7.68W。尺寸280 x 125 x 44mm，页面没有写U或RU，没有补机架高度。没有并进DES-1100-08、DES-1100-16或DES-1100-26。",
          [port("24个10/100BASE-TX接口"), power("7.68W")], "D-Link"),
    exact("NET-11612", "DES-1100-26", DL, CN + "DES-1100-26",
          "24个10/100BASE-TX接口，2个10/100/1000BASE-T/SFP复用口，最大功率消耗15.96W",
          "友讯中国规格页型号正好是DES-1100-26。接口24个10/100BASE-TX接口，2个10/100/1000BASE-T/SFP复用口，最大功率消耗15.96W。复用口没有另算成额外固定口。尺寸440 x 140 x 44mm，页面没有写U或RU，没有补机架高度。没有并进DES-1100-08、DES-1100-16或DES-1100-24。",
          [port("24个10/100BASE-TX接口，2个10/100/1000BASE-T/SFP复用口"), power("15.96W")], "D-Link"),
    exact("NET-11613", "DES-1150T", DL, CN + "DES-1150T",
          "48个百兆RJ-45电口，2个千兆RJ-45/SFP光电复用口，功耗25W",
          "友讯中国规格页型号正好是DES-1150T。接口48个百兆RJ-45电口，2个千兆RJ-45/SFP光电复用口，功耗25W。复用口没有另算成额外固定口。尺寸440 * 230 * 44mm，页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("48个百兆RJ-45电口，2个千兆RJ-45/SFP光电复用口"), power("25W")], "D-Link"),
    exact("NET-11616", "DES-1226G", DL, "https://support.dlink.com/resource/products/DES-1226G/REVA/DES-1226G_REVA_DATASHEET_1.00_EN.PDF",
          "24个10/100BASE-TX，2个combo 10/100/1000BASE-T/SFP，最大功耗16 Watts，1RU",
          "友讯彩页标题正好是DES-1226G。规格写24 10/100BASE-TX Fast Ethernet ports and 2 combo 10/100/1000BASE-T/SFP ports，Max Power Consumption 16 Watts，Dimensions写了1RU。Combo没有另算成额外固定口。1RU只放进规格正文，空的rack_units不补。REVB彩页同一栏口数、功耗和1RU一致。没有并进DES-1226R或DES-1228，也没有抄已有规格的DES-1228P。",
          [port("24 10/100BASE-TX，2 combo 10/100/1000BASE-T/SFP"), power("16 Watts"), tall("1RU")], "D-Link", "network/dlink-des-1226g.pdf"),
    exact("NET-11617", "DES-1226R", DL, "https://www.dlink.com/pt/pt/-/media/business_products/des/des-1218r/datasheet/des_1218r_en_ww.pdf",
          "24个10/100Mbps口，功耗26 watts (max.)，1 U",
          "友讯彩页图注正好写出DES-1226R switch with 24 10/100Mbps ports。功耗行正好是DES-1226R: 26 watts (max.)。Dimensions写了1 U。可选千兆模块装在open slot，插槽不是固定口，没有写入。Console不是固定口。1 U只放进规格正文，空的rack_units不补。没有并进DES-1226G或DES-1228。",
          [port("24 10/100Mbps ports"), power("26 watts (max.)"), tall("1 U")], "D-Link", "network/dlink-des-1226r.pdf"),
    review("NET-11618", "DES-1228", DL, CN + "DES-1228",
           "友讯中国规格页型号正好是DES-1228。端口写24个10/100BASE-T铜缆口、2个10/100/1000BASE-T铜缆口、2个Combo 10/100/1000BASE-T/SFP口，最大消耗功率18.35W。同一页平均无故障时间写149,676小时，无故障运行时间写326647小时。同一栏数字对不上，整条待核，口数没有写入。Combo没有另算成额外固定口。没有抄已有规格的DES-1228P，也没有并进DES-1226G或DES-1226R。"),
    exact("NET-11620", "DES-1316", DL, "https://support.dlink.com/resource/products/DES-1316/REVA/DES-1316_DATASHEET_1.00_EN.PDF",
          "8个10/100Mbps口和8个PoE 802.3af 10/100口，最大功耗9 Watts，PoE预算每口15.4Watts，1RU",
          "友讯彩页标题正好是DES-1316。规格表写(8) Ports 10/100Mbps and (8) PoE 802.3af 10/100 ports，Max Power Consumption 9 Watts (without any PoE devices attached)，PoE budget 15.4Watts per port, for Port 1 to Port 8 Only。整机功耗和PoE是两行，两个数字都写入。Dimensions写了1RU，只放进规格正文，空的rack_units不补。没有并进相近型号。",
          [port("(8) Ports 10/100Mbps and (8) PoE 802.3af 10/100 ports"), power("9 Watts (without any PoE devices attached)"), power("PoE budget 15.4Watts per port, for Port 1 to Port 8 Only"), tall("1RU")], "D-Link", "network/dlink-des-1316.pdf"),
    exact("NET-11621", "DES-1526", DL, "https://support.dlink.com/resource/products/DES-1526/REVA/DES-1526_DATASHEET_1.00_EN.PDF",
          "24个带802.3af PoE的10/100Mbps口和2个Combo Gigabit Copper/SFP口，最大功耗180 Watts，PoE预算每口最多15.4 Watts",
          "友讯彩页标题正好是DES-1526。规格表写(24) Ports 10/100Mbps with 802.3af PoE + 2 Combo Gigabit Copper / SFP ports，Max Power Consumption 180 Watts，PoE budget up to 15.4 Watts per port。整机功耗和PoE是两行，两个数字都写入。Combo没有另算成额外固定口。Dimensions 440mm x 310mm x 44mm，页面没有写U或RU，没有补机架高度。没有并进相近型号。",
          [port("(24) Ports 10/100Mbps with 802.3af PoE + 2 Combo Gigabit Copper / SFP ports"), power("180 Watts"), power("PoE budget up to 15.4 Watts per port")], "D-Link", "network/dlink-des-1526.pdf"),
    miss("NET-11622", "DES-2624", DL, "https://detail.zol.com.cn/index.php?c=SearchList&keyword=DES-2624",
         "友讯中国规格页和美国支持目录都没有打开正好是DES-2624的规格列。没有并进相近型号。中关村检索没有打开这一款的参数页。" + MISS),
    exact("NET-11623", "DES-3018", DL, "https://www.dlink.com/uk/en/-/media/business_products/des/des-3018/datasheet/des-3018_datasheet_en_uk.pdf",
          "16个10/100BASE-TX，功耗15.2 W，1U",
          "友讯英国彩页规格表表头正好是DES-3018。Interface写16 10/100BASE-TX Ethernet，Power consumption 15.2 W，Size写了1U Height。2 Open Slots是插槽，不是固定口，没有写入。Console不是固定口。1U只放进规格正文，空的rack_units不补。没有并进DES-3026、DES-3028或DES-3052。",
          [port("16 10/100BASE-TX Ethernet"), power("15.2 W"), tall("1U")], "D-Link", "network/dlink-des-3018.pdf"),
    exact("NET-11624", "DES-3026", DL, "https://www.dlink.com/uk/en/-/media/business_products/des/des-3018/datasheet/des-3018_datasheet_en_uk.pdf",
          "24个10/100BASE-TX，功耗17 W，1U",
          "友讯英国彩页规格表表头正好是DES-3026。Interface写24 10/100BASE-TX Ethernet，Power consumption 17 W，Size写了1U Height。2 Open Slots是插槽，不是固定口，没有写入。Console不是固定口。1U只放进规格正文，空的rack_units不补。没有并进DES-3018、DES-3028或DES-3052。",
          [port("24 10/100BASE-TX Ethernet"), power("17 W"), tall("1U")], "D-Link", "network/dlink-des-3018.pdf"),
    review("NET-11625", "DES-3028", DL, CN + "DES-3028",
           "友讯中国规格页型号正好是DES-3028。接口写10/100Base-TX24、1000Base-T2、1000Base-T/SFP2，功耗写成25W26W。同站DES-3052共用表功耗列出现18.8W。美国彩页DES-3028列写4 Gigabit Ports和功耗25W。两份官网文档同一栏口数和功耗对不上，整条待核，口数没有写入。没有并进DES-3018、DES-3026或DES-3052。"),
    review("NET-11626", "DES-3052", DL, CN + "DES-3052",
           "友讯中国共用表功耗列出现25.5W，尺寸列出现440(W) X 309(D) X 44(H)，并写了1U。美国彩页DES-3052列写4 Gigabit Ports和2 Combo SFP，功耗26W。两份官网文档同一栏口数和功耗对不上，整条待核，口数没有写入。没有并进DES-3028。"),
    review("NET-11627", "DES-3200-10", DL, "https://ftp.dlink.de/des/des-3200-10/documentation/DES-3200-10_db_en_Datasheet.pdf",
           "友讯德国彩页表头有DES-3200-10、DES-3200-18、DES-3200-28、DES-3200-28P、DES-3200-52、DES-3200-52P。功耗行DES-3200-10是9.2W，但接口行只有4个项目符号，和6列表头对不上，不能把8个10/100口和1个SFP、1个Combo算到这一列。友讯中国规格页打开了DES-3200-10，但没有规格表。表头和数字行对不上，整条待核，口数没有写入。没有并进DES-3200-26或DES-3200-52。"),
    third("NET-11628", "DES-3200-26", DL, "https://detail.zol.com.cn/263/262988/param.shtml",
          "24个10/100Mbps端口，2个Combo 1000BASE-T/SFP",
          "友讯中国规格页打开了DES-3200-26，但没有规格表。中关村参数页标题正好是D-Link DES-3200-26，端口描述24个10/100Mbps端口，2个Combo 1000BASE-T/SFP。Combo没有另算成额外固定口。Console不是固定口。电源功率13.8W是电源功率，不是整机功耗，没有写入。产品尺寸207×441×44mm，页面没有写U或RU，没有补机架高度。没有并进DES-3200-10或DES-3200-52。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("24个10/100Mbps端口，2个Combo 1000BASE-T/SFP")], "中关村在线"),
    review("NET-11629", "DES-3200-52", DL, CN + "DES-3200-52",
           "友讯中国规格页型号正好是DES-3200-52。接口写48个百兆电口+2个千兆光口+2个千兆光电组合口，最大功率消耗33.38w。美国彩页DES-3200-52列写2 100/1000 SFP和2 Combo，功耗33.38 watts。德国彩页同一列功耗30.09W。两份官网文档同一栏光口速率和功耗对不上，整条待核，口数没有写入。Console不是固定口。没有并进DES-3200-10或DES-3200-26。"),
    review("NET-11630", "DES-3226S", DL, "https://detail.zol.com.cn/45/44647/param.shtml",
           "友讯中国规格页和美国支持目录都没有打开正好是DES-3226S的规格列。中关村参数页标题正好是D-Link DES-3226S，端口描述暂无数据，电源功率暂无数据，端口数量只写24，扩展模块1是插槽。没有可核对的口数原文，整条待核。没有并进DES-3326S或DES-3328R。"),
    exact("NET-11631", "DES-3326S", DL, "https://www.dlink.com/en/-/media/business_products/des/des-3326s/datasheet/des-3326s_datasheet_en_uk.pdf",
          "24个10/100Mbps口，功耗60 watts (max.)，1 U",
          "友讯彩页标题正好是DES-3326S。规格写24 auto-sensing 10/100Mbps ports (built-in)，Power Consumption 60 watts (max.)，Dimensions写了1 U。1 open slot是插槽，不是固定口，没有写入。1 U只放进规格正文，空的rack_units不补。没有并进DES-3226S或DES-3328R。",
          [port("24 auto-sensing 10/100Mbps ports"), power("60 watts (max.)"), tall("1 U")], "D-Link", "network/dlink-des-3326s.pdf"),
    review("NET-11632", "DES-3328R", DL, "https://detail.zol.com.cn/131/130071/param.shtml",
           "友讯中国规格页和美国支持目录都没有打开正好是DES-3328R的规格列。中关村参数页标题正好是D-Link DES-3328R，端口描述暂无数据，电源功率暂无数据，端口数量只写26，扩展模块2是插槽。没有可核对的口数原文，整条待核。没有并进DES-3226S或DES-3326S。"),
    review("NET-11633", "DES-3552", DL, "https://support.dlink.com/resource/products/DES-3552/REVA/DES-3552_DATASHEET_1.00_EN.PDF",
           "友讯彩页规格表DES-3552列写48个10/100BASE-TX和2个Combo SFP，订货行又写4 Gigabit Copper Ports + 2 Combo SFP。同一份彩页同一栏口数对不上，整条待核，口数没有写入。功耗33.1w (max.)，尺寸写了1U。没有并进相近型号。"),
    review("NET-11634", "DES-3624", DL, "https://support.dlink.com/resource/products/DES-3624/REVA/DES-3624_MANUAL_1.00_EN.PDF",
           "友讯手册标题是DES-3624 Series，不是单独的DES-3624规格列。规格表Number of Ports写24x or 22x 10/100 Mbps NWay ports，功耗46 watts maximum，尺寸写了1U。同一栏口数有两个数字，整条待核，口数没有写入。i没有补上，没有并进DES-3624i。"),
    review("NET-11635", "DES-3624i", DL, "https://detail.zol.com.cn/45/44640/param.shtml",
           "友讯系列手册写到DES-3624i，但规格表是系列表，口数写成24x or 22x，没有单独的DES-3624i列。中关村参数页标题正好是D-Link DES-3624i，端口描述暂无数据，端口数量写20，和系列手册的口数对不上。整条待核。i没有去掉，没有并进DES-3624。"),
    review("NET-11637", "DES-3852", DL, CN + "DES-3852",
           "友讯中国共用表DES-3852列写48 10/100BASE-TX、2 Combo、2 10/100/1000BASE-T，功耗38.8W，尺寸441(W) X 310(D) X 44(H)，并写了1U。美国彩页功耗47 Watts，尺寸33.88 x 44.09 x 4.39cm。两份官网文档同一栏功耗和深度对不上，整条待核，口数没有写入。没有抄已有规格的DES-3828。"),
    miss("NET-11638", "DES-5000", DL, "https://detail.zol.com.cn/index.php?c=SearchList&keyword=DES-5000",
         "友讯中国规格页没有打开正好是DES-5000的规格列。中关村检索打开的是DES-5000E、DES-5000DC和DES-5000B，不是库内整串DES-5000，没有把那些型号的口数抄过来。没有并进相近型号。" + MISS),
    review("NET-11639", "DES-6500", DL, "https://support.dlink.com/resource/products/DES-6500/REVA/DES-6500_MANUAL_3.50_EN.PDF",
           "友讯手册标题正好是DES-6500。Dimensions写440 mm x 294 mm x 356 mm (1U)。同一行写了1U，毫米高度356 mm对不上1U，整条待核，口数没有写入。机箱功耗296W maximum，模块功耗是另一行。插槽不是固定口。没有并进相近型号。"),
    review("NET-11640", "DES-7600", DL, "https://detail.zol.com.cn/51/50313/param.shtml",
           "友讯中国规格页没有打开正好是DES-7600的规格列。中关村参数页标题正好是D-Link DES-7600，端口描述暂无数据，端口数量只写了接口类型，没有固定口个数。整条待核，口数没有写入。没有并进相近型号。"),
    review("NET-11642", "DES-8510", DL, "https://detail.zol.com.cn/173/172444/param.shtml",
           "友讯中国规格页没有打开正好是DES-8510的规格列。中关村参数页标题正好是D-Link DES-8510，端口描述暂无数据，电源功率暂无数据，扩展模块10是插槽，不是固定口。整条待核，口数没有写入。没有抄已有规格的DES-8503。"),
    miss("NET-11643", "DFE-2624", DL, "https://support.dlink.com/resource/products/DFE-2624/REVA/DFE-2624_MANUAL_WEB_1.00_EN.PDF",
         "友讯手册标题是DFE-2600 Series，正文没有写出库内整串DFE-2624，没有把系列口数写到这一款上。中关村检索没有打开这一款的参数页。" + MISS),
    miss("NET-11644", "DFE-916DX", DL, "https://detail.zol.com.cn/index.php?c=SearchList&keyword=DFE-916DX",
         "友讯中国规格页和美国支持目录都没有打开正好是DFE-916DX的规格列。没有并进相近型号。中关村检索没有打开这一款的参数页。" + MISS),
    exact("NET-11645", "DGL-4300", DL, "https://support.dlink.com/resource/products/DGL-4300/REVA/DGL-4300_DATASHEET_1.00_EN.PDF",
          "1个Fast Ethernet 10/100 WAN口，4个Gigabit Ethernet 10/100/1000 LAN口",
          "友讯彩页标题正好是DGL-4300。规格写One Fast Ethernet 10/100 WAN port和Four Gigabit Ethernet 10/100/1000 auto-sensing LAN ports。前视图和规格都标了WAN和LAN，按原文写入。Power Adapter 5V 2.5A是适配器电压，不是整机功耗，没有写入。无线速率不是网口。页面没有写U或RU，没有补机架高度。没有并进DGL-4500。",
          [port("One Fast Ethernet 10/100 WAN port，Four Gigabit Ethernet 10/100/1000 LAN ports")], "D-Link", "network/dlink-dgl-4300.pdf"),
    exact("NET-11646", "DGL-4500", DL, "https://support.dlink.com/resource/products/DGL-4500/REVA/DGL-4500_DATASHEET_1.00_EN.PDF",
          "4个Gigabit LAN口，1个Gigabit WAN口",
          "友讯彩页标题正好是DGL-4500。规格写4 Gigabit LAN Ports和1 Gigabit WAN Port。USB Port不是固定口，没有写入。无线速率不是网口。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。没有并进DGL-4300。",
          [port("4 Gigabit LAN Ports，1 Gigabit WAN Port")], "D-Link", "network/dlink-dgl-4500.pdf"),
    review("NET-11647", "DGS-1005A", DL, CN + "DGS-1005A",
           "友讯中国规格页型号正好是DGS-1005A。网络接口5个10/100/1000Mbps RJ-45电口，最大功耗4W，设备尺寸91 x 73 x 22mm。美国彩页写Maximum AC input 2.87 W，尺寸94 x 75 x 22.45 mm。两份官网文档同一栏功耗和尺寸对不上，整条待核，口数没有写入。A没有去掉，没有并进DGS-1005D、DGS-1005P或DGS-1005S-CN。"),
    exact("NET-11648", "DGS-1005D", DL, "https://support.dlink.com/resource/products/DGS-1005D/REVA/DGS-1005D_MANUAL_1.00_EN.PDF",
          "5个10/100/1000BASE-T口，最大功耗11 watts",
          "友讯手册标题正好是DGS-1005D。规格表Ports写Five (5) 10/100/1000BASE-T Gigabit Ethernet ports，Power 11 watts maximum。Dimensions没有写U或RU，没有补机架高度。D没有去掉，没有并进DGS-1005A、DGS-1005P或DGS-1005S-CN。",
          [port("Five (5) 10/100/1000BASE-T Gigabit Ethernet ports"), power("11 watts maximum")], "D-Link", "network/dlink-dgs-1005d.pdf"),
    review("NET-11649", "DGS-1005P", DL, CN + "DGS-1005P",
           "友讯中国规格页和产品页型号正好是DGS-1005P。网络接口4个千兆PoE电口+1个千兆电口，最大功耗65W，PoE整机最大功率60W，尺寸100 x 98 x 28mm。美国REVA彩页写64.5 W maximum，尺寸100 x 98 x 28 mm。美国REVB彩页写65.5 W，尺寸105 x 98 x 28 mm。两份官网文档同一栏功耗和尺寸对不上，整条待核，口数没有写入。P没有去掉，没有并进DGS-1005A、DGS-1005D或DGS-1005S-CN。"),
    exact("NET-11650", "DGS-1005S-CN", DL, CN + "DGS-1005S-CN",
          "5个10/100/1000Mbps RJ-45电口，最大功耗2W",
          "友讯中国规格页和产品页型号正好是DGS-1005S-CN。网络接口5个10/100/1000Mbps RJ-45电口，最大功耗2W。设备尺寸131 x 82 x 22mm，页面没有写U或RU，没有补机架高度。两页同一栏口数和功耗一致。CN没有去掉，没有并进DGS-1005A、DGS-1005D或DGS-1005P。",
          [port("5个10/100/1000Mbps RJ-45电口"), power("2W")], "D-Link"),
    review("NET-11651", "DGS-1008A", DL, CN + "DGS-1008A",
           "友讯中国规格页型号正好是DGS-1008A。网络接口8个10/100/1000Mbps RJ-45电口，最大功耗5W，设备尺寸130x 79 x 22mm。美国彩页标题正好是DGS-1008A，写Maximum AC input 5.12 W，尺寸142 x 75 x 22.45 mm。两份官网文档同一栏功耗和尺寸对不上，整条待核，口数没有写入。没有并进DGS-1008D，也没有抄已有规格的DGS-1008MP或DGS-1008P。"),
    review("NET-11652", "DGS-1008D", DL, CN + "DGS-1008D",
           "友讯中国规格页型号正好是DGS-1008D。主要性能写8个10/100/1000Mbps端口，功率DC输入2.67W、AC输入4.3 W，尺寸144.2 x100.2x32.6mm。美国手册规格表写3.8 watts和142 x 115 x 31mm，正文一处写five ports、特点写eight ports。交流和直流功耗不同，而且两份官网文档同一栏功耗、尺寸和口数对不上，整条待核，口数没有写入。没有并进DGS-1008A，也没有抄已有规格的DGS-1008MP或DGS-1008P。"),
    exact("NET-11655", "DGS-1008S-CN", DL, CN + "DGS-1008S-CN",
          "8个10/100/1000Mbps RJ-45电口，最大功耗3.5W",
          "友讯中国规格页和产品页型号正好是DGS-1008S-CN。网络接口8个10/100/1000Mbps RJ-45电口，最大功耗3.5W。设备尺寸131 x 82 x 22mm，页面没有写U或RU，没有补机架高度。两页同一栏口数和功耗一致。CN没有去掉。",
          [port("8个10/100/1000Mbps RJ-45电口"), power("3.5W")], "D-Link"),
    review("NET-11657", "DGS-1010P-CN", DL, CN + "DGS-1010P-CN",
           "友讯中国规格页型号正好是DGS-1010P-CN。同一页A1和B1设备尺寸一处190 x 100 x 28mm、一处200 x 107 x 43 mm，最大功耗一处64W、一处95W，PoE整机功率一处55W、一处90W。同一栏数字对不上，整条待核，口数没有写入。CN没有去掉，没有并进DGS-1010S-CN，也没有抄已有规格的DGS-1010MP。"),
    review("NET-11658", "DGS-1010S-CN", DL, CN + "DGS-1010S-CN",
           "友讯中国规格页型号正好是DGS-1010S-CN。A版本和B版本网络端口都写8个10/100/1000 Mbps RJ-45端口+2个100/1000 Mbps SFP光纤端口，但设备尺寸一处190 x 100 x 28 mm、一处190 x 92 x 29 mm，最大功耗一处6 W、一处4.6 W。同一页两个硬件版本同一栏尺寸和功耗对不上，整条待核，口数没有写入。CN没有去掉，没有并进DGS-1010P-CN，也没有抄已有规格的DGS-1010MP。"),
    review("NET-11662", "DGS-1016S-CN", DL, CN + "DGS-1016S-CN",
           "友讯中国产品页和规格页型号正好是DGS-1016S-CN。尺寸一处280 x 125 x 44mm、一处280*126*44mm，重量一处1.05kg、一处0.99kg。同一页硬件版本同一栏尺寸和重量对不上，整条待核，口数没有写入。最大功耗12W。CN没有去掉，没有抄已有规格的DGS-1016C、DGS-1016D、DGS-1016D(绿色交换机)、DGS-1016T或DGS-1016T(绿色交换机)，也没有抄同页DGS-1024S-CN列。"),
    exact("NET-11665", "DGS-1018TP-CN", DL, CN + "DGS-1018TP-CN",
          "16个10/100/1000Mbps PoE RJ-45电口，2个1000Mbps SFP光口，最大功耗278W，PoE整机最大功率240W",
          "友讯中国规格页和产品页型号正好是DGS-1018TP-CN。网络接口16个10/100/1000Mbps PoE RJ-45电口+2个1000Mbps SFP光口，最大功耗278W，PoE整机最大功率240W。整机功耗和PoE是两行，两个数字都写入。设备尺寸440 x 208 x 44mm，页面没有写U或RU，没有补机架高度。两页同一栏口数和功耗一致。没有抄已有规格的DGS-1018TS-CN。",
          [port("16个10/100/1000Mbps PoE RJ-45电口，2个1000Mbps SFP光口"), power("278W"), power("PoE整机最大功率 240W")], "D-Link"),
    review("NET-11670", "DGS-1024S-CN", DL, CN + "DGS-1024S-CN",
           "友讯中国产品页和规格页型号正好是DGS-1024S-CN。尺寸一处280 x 180 x 44mm、一处280*126*44mm、一处270 x 181 x 44mm，功耗一处16W、一处10.7W。同一页硬件版本同一栏尺寸和功耗对不上，整条待核，口数没有写入。CN没有去掉，没有抄已有规格的DGS-1024C、DGS-1024D或DGS-1024D(绿色交换机)。"),
    review("NET-11671", "DGS-1024T", DL, CN + "DGS-1024T",
           "友讯中国规格页型号正好是DGS-1024T。网络接口24个10/100/1000Mbps RJ-45电口，最大功耗13W，尺寸441 x 207 x 44mm，没有写Combo。美国彩页写24 ports加2个Combo SFP slots，尺寸441 x 388 x 66 mm，并写了1.0U。两份官网文档同一栏口数和尺寸对不上，整条待核，口数没有写入。没有并进DGS-1024T(绿色交换机)或DGS-1024TC。"),
    third("NET-11672", "DGS-1024T(绿色交换机)", DL, "https://detail.zol.com.cn/248/247409/param.shtml",
          "24个10/100/1000Mbps的千兆级端口",
          "友讯中国规格页没有打开正好是DGS-1024T(绿色交换机)的规格列。括号和绿色交换机没有去掉。中关村参数页标题正好是D-Link DGS-1024T(绿色交换机)，端口描述24个10/100/1000Mbps的千兆级端口。电源功率28.5W是电源功率，不是整机功耗，没有写入。产品尺寸441×207×44mm，页面没有写U或RU，没有补机架高度。没有并进DGS-1024T或DGS-1024TC。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("24个10/100/1000Mbps的千兆级端口")], "中关村在线"),
    review("NET-11673", "DGS-1024TC", DL, "https://www.dlink.com.cn/business/product?id=20&hid=6",
           "友讯中国产品页标题正好是DGS-1024TC。标题行一处写千兆24口机架式交换机，一处写千兆24口（22口+2个千兆光电复用口）。特点和规格表写24个10/100/1000Mbps端口加2个1000BASE-T/SFP端口，功耗17.3，并写了1U。同一页22口和24口对不上，整条待核，口数没有写入。TC没有去掉，没有并进DGS-1024T或DGS-1024T(绿色交换机)。"),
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
    if counts != {"待核": 25, "仍未找到": 4, "完全匹配": 19, "三方": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 46:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47632:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47632).model != "DES-1048":
        raise RuntimeError("47632")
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
    if unmapped(db) != 5838:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47632, True):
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
    if new_ids != list(range(47633, 47654)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47633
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
    if unmapped(db) != 5817:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47653, True):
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
    if detail.cell(7218, 2).value != "NET-11604" or detail.cell(7218, 4).value != "DES-1048" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 486 or pending.cell(486, 2).value != "NET-11599" or last_filled(third_sheet) != 697 or third_sheet.cell(697, 2).value != "NET-11560" or alias.max_row != 40 or last_filled(params) != 9700:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9700, 2).value != "NET-11604":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7218,)}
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
    if detail.cell(7218, 2).value != "NET-11604" or detail.cell(7219, 2).value != "NET-11605" or detail.cell(7268, 2).value != "NET-11673" or detail.cell(7269, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 511 or pending.cell(487, 2).value != "NET-11605" or pending.cell(511, 2).value != "NET-11673":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9746 or params.cell(9701, 2).value != "NET-11607" or params.cell(9746, 2).value != "NET-11672":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 699 or third_sheet.cell(698, 2).value != "NET-11628" or third_sheet.cell(699, 2).value != "NET-11672" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7268"
    params.auto_filter.ref = "A1:H9746"
    pending.auto_filter.ref = "A1:F511"
    third_sheet.auto_filter.ref = "A1:H699"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 19，系列级参数 0，三方 2，仍未找到 4，待核 25，并入别名 0。口数只抄标题正好是这一款的那一栏。CN、括号、绿色交换机和整串没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 19, 0, 2, 4, 25, 0)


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

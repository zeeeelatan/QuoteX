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
BATCH = "网络规格补采20261218-b141"
START = 6919
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47487))
    + [47488, 47489, 47490] + list(range(47491, 47508)) + list(range(47509, 47516))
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
    "NET-10963",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516))
SKIP = {
    "NET-10987": 43815, "NET-10988": 43769, "NET-10989": 43770, "NET-10990": 43771,
    "NET-10991": 43772, "NET-10992": 43773, "NET-10993": 43774, "NET-10996": 43775,
    "NET-10997": 43776, "NET-10998": 43814, "NET-11000": 43777, "NET-11001": 43778,
    "NET-11003": 43779, "NET-11004": 43780, "NET-11005": 43781, "NET-11006": 43782,
    "NET-11007": 43783, "NET-11008": 43784, "NET-11009": 43759, "NET-11010": 43785,
    "NET-11012": 43786, "NET-11015": 43787, "NET-11016": 43788, "NET-11020": 42408,
    "NET-11022": 42619, "NET-11023": 42570, "NET-11024": 42409, "NET-11026": 42410,
    "NET-11027": 42411, "NET-11028": 42412, "NET-11029": 42413, "NET-11030": 42486,
    "NET-11031": 42452, "NET-11032": 42414, "NET-11034": 43760, "NET-11035": 43761,
    "NET-11036": 42415, "NET-11037": 43762, "NET-11038": 43763, "NET-11039": 43764,
    "NET-11043": 43765, "NET-11044": 43766, "NET-11046": 43767, "NET-11049": 42403,
    "NET-11050": 42545, "NET-11051": 42487, "NET-11052": 42617, "NET-11053": 42560,
    "NET-11054": 42590, "NET-11055": 43756, "NET-11056": 43817, "NET-11057": 43813,
    "NET-11059": 43808, "NET-11060": 43754, "NET-11062": 42384, "NET-11063": 42441,
    "NET-11064": 42465, "NET-11065": 43809, "NET-11066": 43753, "NET-11067": 43748,
    "NET-11068": 43749, "NET-11069": 43752, "NET-11070": 43755, "NET-11076": 42355,
    "NET-11077": 42438, "NET-11078": 42375, "NET-11079": 42365, "NET-11080": 42448,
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
WA2620EAGN = "http://www.h3c.com/cn/d_201001/659694_30005_0.htm"
WA2620IAGN = "https://www.h3c.com/cn/d_201307/790870_30005_0.htm"
WINETFIT = "http://www.h3c.com/cn/d_201708/1026080_30003_0.htm"
WA2620X = "http://www.h3c.com/cn/d_201707/1014578_30005_0.htm"
WA3600 = "http://www.h3c.com/cn/d_201401/815476_30005_0.htm"
WA3628X = "https://www.h3c.com/cn/d_201401/815480_30005_0.htm"
WA4310TB = "http://www.h3c.com/cn/d_201704/984185_30005_0.htm"
WA4320E = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/FAT_AP/Wifi_5/WA4320E/"
WA5320HLI = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/AP_AC/AP/M_AP/WA5320H-LI/"
WAP321C = "http://www.h3c.com/cn/d_201604/923223_30005_0.htm"
WAP321D = "http://www.h3c.com/cn/d_201604/923224_30005_0.htm"
WAP321X = "http://www.h3c.com/cn/d_201604/923225_30005_0.htm"
WAP422 = "https://www.h3c.com/cn/d_202004/1280838_30005_0.htm"
WACNOTE = "http://www.h3c.com/cn/d_201707/1011706_30005_0.htm"
FIT3610 = "https://detail.zol.com.cn/342/341349/param.shtml"
FIT3620 = "https://detail.zol.com.cn/341/341353/param.shtml"
FIT3628 = "https://detail.zol.com.cn/342/341355/param.shtml"
WAC360Z = "https://detail.zol.com.cn/1141/1140724/param.shtml"
WAC361 = "https://detail.zol.com.cn/1140/1140726/param.shtml"
WAP500 = "https://product.pconline.com.cn/ap/h3c/182832_detail.html"
ROWS = [
    exact("NET-10971", "WA2620E-AGN", WA2620EAGN, "以太网口(电口)，10/100M、1000M",
          "安装手册规格行正好是H3C WA2620E-AGN，外形210 mm×150 mm×35 mm，重量1.3kg。接口表写的是以太网口(电口)，没有写1个，没有补口数。指示灯写了10/100M和1000M。这一页没有写功耗，没有抄WA2620E的12.95W。35mm没有写成U。没有并进WA2620E、WA2620、WA2620-AGN、WA2620-AGN-C、WA2620i-AGN、WA2620-WiNet-Fit或WA2620X。",
          [port("以太网口(电口)，10/100M、1000M")]),
    exact("NET-10972", "WA2620i-AGN", WA2620IAGN, "1个10/100/1000M以太网电口，最大功率12.95W",
          "安装指导标题正好是WA2620i-AGN，附录接口是1个10/100/1000M以太网电口。安装正文同一型号最大功率12.95W，外形188.6 mm×188.6 mm×51 mm，重量640.5g。适配器+48V不是整机功耗。WA2620i-AGN-X不是这一串，没有并进。没有并进WA2620E-AGN、WA2620-WiNet-Fit或WA2620X。",
          [port("1个10/100/1000M以太网电口"), power("最大功率12.95W")]),
    exact("NET-10973", "WA2620-WiNet-Fit", WINETFIT, "1个1000M以太网口，整机功耗<12.95W",
          "产品规格表头正好是WA2620-WiNet-Fit，1000M以太网口1个，整机功耗<12.95W，尺寸166mm x 166mm X 39mm。安装指导规格行是WA2620-WiNet，不是库内整串，Fit没有去掉，没有拿那一行对比，也没有抄那一行的功耗和尺寸。Console不是以太网口。没有并进WA2620E-AGN、WA2620i-AGN或WA2620X。",
          [port("1个1000M以太网口"), power("整机功耗<12.95W")]),
    exact("NET-10974", "WA2620X", WA2620X, "ETH 1 10/100/1000BASE-TX，ETH 2 1000BASE-FX，整机功耗8W（待机）~35W（最大）",
          "安装指导标题正好是WA2620X，附录ETH 1是10/100/1000BASE-TX以太网电口，ETH 2是1000BASE-FX以太网光口。安装正文同一型号整机功耗8W（待机）~35W（最大）。前视图没有自行分成WAN和LAN。光口按页面原文写入。没有并进WA2620E-AGN、WA2620i-AGN或WA2620-WiNet-Fit，也没有抄刚写入的WA2620E、WA2620、WA2620-AGN或WA2620-AGN-C。",
          [port("ETH 1 10/100/1000BASE-TX，ETH 2 1000BASE-FX"), power("整机功耗8W（待机）~35W（最大）")]),
    miss("NET-10975", "WA3024", WLAN,
         "新华三官网检索没有打开正好是WA3024的规格列。没有从型号里的数字猜口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10976", "WA3600", WA3600,
         "安装指导标题是WA3600系列，规格行是WA3610i-GN、WA3620i-AGN、WA3628i-AGN，没有正好是WA3600的规格列。没有抄系列里某一款的口数或功耗。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10977", "WA3610", WA3600,
         "安装指导规格行是WA3610i-GN，不是整串WA3610。后缀没有去掉，也没有并进WA3610i-GN-FIT，更没有抄WA3610i-GN的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-10978", "WA3610i-GN-FIT", FIT3610, "1个10/100/1000Mbps接口",
          "中关村参数页标题正好是H3C WA3610i-GN-FIT，网络接口是1个10/100/1000Mbps接口。电源功率没有当成整机功耗。官网安装指导规格行是WA3610i-GN，FIT没有去掉，没有抄那一列。Console不是以太网口。没有并进WA3610。",
          [port("1个10/100/1000Mbps接口")], "中关村在线"),
    miss("NET-10979", "WA3620", WA3600,
         "安装指导规格行是WA3620i-AGN，不是整串WA3620。后缀没有去掉，也没有并进WA3620/WA3628、WA3620i-AGN-FIT或WA3628，更没有抄那几款的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10980", "WA3620/WA3628", WA3600,
         "安装指导规格行是WA3620i-AGN和WA3628i-AGN，不是整串WA3620/WA3628。斜杠没有拆成两款分别抄。没有并进WA3620或WA3628。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-10981", "WA3620i-AGN-FIT", FIT3620, "1个10/100/1000Mbps接口",
          "中关村参数页标题正好是H3C WA3620i-AGN-FIT，网络接口是1个10/100/1000Mbps接口。电源功率没有当成整机功耗。官网安装指导规格行是WA3620i-AGN，FIT没有去掉，没有抄那一列。Console不是以太网口。没有并进WA3620、WA3620/WA3628、WA3628、WA3628i-AGN-FIT或WA3628i-AGN-X。",
          [port("1个10/100/1000Mbps接口")], "中关村在线"),
    miss("NET-10982", "WA3628", WA3600,
         "安装指导规格行是WA3628i-AGN，不是整串WA3628。后缀没有去掉，也没有并进WA3620、WA3620/WA3628、WA3628i-AGN-FIT或WA3628i-AGN-X，更没有抄那几款的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-10983", "WA3628i-AGN-FIT", FIT3628, "2个10/100/1000Mbps接口",
          "中关村参数页标题正好是H3C WA3628i-AGN-FIT，网络接口是2个10/100/1000Mbps接口。电源功率没有当成整机功耗。官网安装指导规格行是WA3628i-AGN，FIT没有去掉，没有抄那一列，也没有抄WA3628i-AGN-X。Console和天馈口不是以太网口。没有并进WA3620、WA3620/WA3628、WA3620i-AGN-FIT、WA3628或WA3628i-AGN-X。",
          [port("2个10/100/1000Mbps接口")], "中关村在线"),
    exact("NET-10984", "WA3628i-AGN-X", WA3628X, "2个10/100/1000M以太网电口，功耗7.5W～12.95W",
          "安装指导标题正好是WA3628i-AGN-X，附录接口是2个10/100/1000M以太网电口。安装正文同一型号功耗7.5W～12.95W，外形245×245×58mm。适配器输出+48V不是整机功耗。Console和天馈口不是以太网口。没有并进WA3620、WA3620/WA3628、WA3620i-AGN-FIT、WA3628或WA3628i-AGN-FIT。",
          [port("2个10/100/1000M以太网电口"), power("功耗7.5W～12.95W")]),
    miss("NET-10985", "WA4300", WLAN,
         "打开的页面是WA4300系列，规格列是具体型号，没有正好是WA4300的规格列。没有抄系列里某一款的口数或功耗。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-10986", "WA4310-TB", WA4310TB, "1个M12 10/100/1000M以太网电口，功耗≤12.95W",
          "安装手册标题正好是WA4310-TB，规格行正好是WA4310-TB，功耗≤12.95W。附录对外接口是1个M12 10/100/1000M以太网电口。没有并进别的WA4310，也没有抄WA4320-TI。",
          [port("1个M12 10/100/1000M以太网电口"), power("功耗≤12.95W")]),
    miss("NET-10994", "WA4320-CAN", WLAN,
         "打开的规格列是WA4320-ACN、WA4320、WA4320-ACN-SI、WA4320-ACN-C，不是整串WA4320-CAN。CAN没有去掉，也没有并进WA4320E、WA4320H-CAN、WA4320i-CAN、WA4320X-802.11ac或WA4330-CAN，更没有抄已有规格的WA4320-ACN、WA4320H、WA4320H-ACN、WA4320i-ACN、WA4320X、WA4320X H20或WA4330-ACN。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-10995", "WA4320E", WA4320E,
           "产品页规格列正好是WA4320E，固定端口是1个10/100/1000M自适应网口，整机功耗＜10W，重量230g。安装指导附录同一型号功耗≤10W，重量220g。小于号和另一份的功耗写法、重量对不上，整条待核，口数和功耗没有写入。Console和SMA射频接头不是以太网口。没有并进WA4320-CAN、WA4320H-CAN、WA4320i-CAN、WA4320X-802.11ac或WA4330-CAN，也没有抄已有规格的WA4320-ACN。"),
    miss("NET-10999", "WA4320H-CAN", WLAN,
         "打开的规格列是WA4320H、WA4320H-ACN、WA4320H-SI，不是整串WA4320H-CAN。CAN没有去掉，也没有并进WA4320-CAN、WA4320E、WA4320i-CAN、WA4320X-802.11ac或WA4330-CAN，更没有抄已有规格的WA4320H或WA4320H-ACN。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11002", "WA4320i-CAN", WLAN,
         "打开的规格列是WA4320i-ACN、WA4320i-X，不是整串WA4320i-CAN。CAN没有去掉，也没有并进WA4320-CAN、WA4320E、WA4320H-CAN、WA4320X-802.11ac或WA4330-CAN，更没有抄已有规格的WA4320i-ACN。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11011", "WA4320X-802.11ac", WLAN,
         "打开的规格列是WA4320X、WA4320X-H20，不是整串WA4320X-802.11ac。802.11ac没有去掉，也没有并进WA4320-CAN、WA4320E、WA4320H-CAN、WA4320i-CAN或WA4330-CAN，更没有抄已有规格的WA4320X或WA4320X H20。H20空格没有去掉。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11013", "WA4330-CAN", WLAN,
         "打开的规格列是WA4330-ACN，不是整串WA4330-CAN。CAN没有去掉，也没有并进WA4320-CAN、WA4320E、WA4320H-CAN、WA4320i-CAN或WA4320X-802.11ac，更没有抄已有规格的WA4330-ACN。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11014", "WA4600", WLAN,
         "打开的页面是WA4600系列，规格列是WA4620E-ACN、WA4620i-ACN等具体型号，没有正好是WA4600的规格列。没有抄系列里某一款的口数或功耗。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11017", "WA5300", WLAN,
         "产品手册标题是WA5300系列，规格列是WA5320、WA5320E等具体型号，没有正好是WA5300的规格列。没有抄系列里某一款的口数，也没有并进WA5300-WiNet或WA5300X。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11018", "WA5300-WiNet", WLAN,
         "打开的规格列是WA5320E-WiNet-FIT和WA5320-WiNet-FIT，不是整串WA5300-WiNet。WiNet没有去掉，也没有并进WA5300或WA5300X。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11019", "WA5300X", WLAN,
         "产品手册写WA5300X系列目前有一款WA5320X，规格列不是整串WA5300X。没有抄WA5320X的口数，也没有并进WA5300或WA5300-WiNet。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11021", "WA5320-C_D", WLAN,
         "产品页标题是WA5320-C&D，规格列是WA5320-C、WA5320-C-EI、WA5320-C-IOT、WA5320-D，不是整串WA5320-C_D。下划线没有改成连字符或&，也没有抄已有规格的WA5320、WA5320-C-EI或WA5320E。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11025", "WA5320H-LI", WA5320HLI,
           "产品页规格列正好是WA5320H-LI，正面4个10/100/1000Mbps自协商以太网口，背面1个上行口，整机功耗<12.95W，尺寸150 mm × 86 mm × 35mm。安装指导同一型号功耗≤12.95W（不含USB）和≤15.45W（含USB），外形尺寸86mm x 36.8mm x 150mm。企业无线手册同一型号整机功耗<8W。两份官网文档同一栏对不上，整条待核，口数和功耗没有写入。USB、透传口和Micro USB不是固定口。没有抄已有规格的WA5320H。"),
    miss("NET-11033", "WA5500", WLAN,
         "打开的页面是WA5500系列，规格列是WA5530、WA5530i、WA5530-SI、WA5530-LI等具体型号，没有正好是WA5500的规格列。没有抄系列里某一款的口数或功耗。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11040", "WA5530X", WLAN,
         "打开的规格列是WA5530、WA5530i、WA5530-LI、WA5530-SI，不是整串WA5530X。没有抄已有规格的WA5530、WA5530i、WA5530-LI或WA5530-SI。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11041", "WA5600", WLAN,
         "打开的页面是WA5600系列，规格列是WA5620、WA5620E-T、WA5620X、WA5630X等具体型号，没有正好是WA5600的规格列。没有抄系列里某一款的口数，也没有并进WA5600X。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11042", "WA5600X", WLAN,
         "产品手册写WA5600X系列目前有一款WA5630X，规格列不是整串WA5600X。没有抄WA5630X的口数，也没有并进WA5600。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11045", "WA5620i-CAN", WLAN,
         "打开的规格列是WA5620、WA5620E-T、WA5620X、WA5620i-ACN，不是整串WA5620i-CAN。CAN没有去掉，也没有抄已有规格的WA5620、WA5620E-T或WA5620X。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11047", "WA5630", WLAN,
         "打开的规格列是WA5630X，不是整串WA5630。后缀没有去掉，也没有抄WA5630X的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11048", "WA6300", WLAN,
         "打开的页面是WA6300系列，规格列是WA6320、WA6320H等具体型号，没有正好是WA6300的规格列。没有抄系列里某一款的口数或功耗。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11058", "WA6500", WLAN,
         "打开的页面是WA6500系列，规格列是WA6526H、WA6528等具体型号，没有正好是WA6500的规格列。没有抄系列里某一款的口数或功耗。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11061", "WA6600", WLAN,
         "打开的页面是WA6600系列，规格列是WA6620X、WA6628等具体型号，没有正好是WA6600的规格列。没有抄系列里某一款的口数或功耗。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11071", "WAC350", WLAN,
         "文档中心是WAC350系列，合规手册没有打开正好是WAC350的规格列。没有并进WAC360、WAC360/361、WAC361或WAC380，也没有抄WAC360系列的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-11072", "WAC360", WAC360Z, "5*GE，整机功耗15W",
          "中关村参数页标题正好是H3C WAC360，其他参数写接口：5*GE，整机功耗：15W。太平洋参数页型号正好是WAC360，其他接口5个GE接口，功耗15W，口数和功耗对得上。前视图没有标WAN或LAN，按接口原文写入，没有自行分成WAN和LAN。官网安装指导规格栏是WAC360系列，版本说明书型号格是WAC360/WAC361，都不是库内整串，没有拿来对比，也没有抄。没有并进WAC350、WAC360/361、WAC361或WAC380，也没有抄已有规格的WAC380-120、WAC380-30、WAC380-60、WAC380-90或WAC381。",
          [port("5*GE"), power("整机功耗15W")], "中关村在线"),
    miss("NET-11073", "WAC360/361", WACNOTE,
         "版本说明书型号格是WAC360/WAC361，不是整串WAC360/361。斜杠没有拆开，也没有并进WAC350、WAC360、WAC361或WAC380。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-11074", "WAC361", WAC361, "5*GE，整机功耗15W",
          "中关村参数页标题正好是H3C WAC361，其他参数写接口：5*GE，整机功耗：15W。前视图没有标WAN或LAN，按接口原文写入，没有自行分成WAN和LAN。官网版本说明书型号格是WAC360/WAC361，安装指导规格栏是WAC360系列，都不是库内整串，没有拿来对比，也没有抄。没有并进WAC350、WAC360、WAC360/361或WAC380，也没有抄已有规格的WAC380-120、WAC380-30、WAC380-60、WAC380-90或WAC381。",
          [port("5*GE"), power("整机功耗15W")], "中关村在线"),
    miss("NET-11075", "WAC380", WLAN,
         "产品页规格列是WAC380-30、WAC380-60、WAC380-90、WAC380-120，不是整串WAC380。没有抄已有规格的WAC380-120、WAC380-30、WAC380-60、WAC380-90或WAC381，也没有并进WAC350、WAC360、WAC360/361或WAC361。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11081", "WAP212", WLAN,
         "文档中心是WAP212系列，打开的型号是WAP212H，不是整串WAP212。没有并进WAP212H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11082", "WAP321", WLAN,
         "用户手册列出的是WAP321X、WAP321C、WAP321D，不是整串WAP321。没有抄这三款的口数，也没有并进WAP321C、WAP321D或WAP321X。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-11083", "WAP321C", WAP321C, "1个10/100/1000 Base-T RJ-45接口，最大功耗<12.95W",
          "快速入门标题正好是WAP321C，接口是1个10/100/1000 Base-T RJ-45接口，最大功耗<12.95W。用户手册同一型号写1个10/100/1000 Base-T LAN端口，口数对得上，手册没有另写功耗。Console不是以太网口。没有并进WAP321、WAP321D或WAP321X。",
          [port("1个10/100/1000 Base-T RJ-45接口"), power("最大功耗<12.95W")]),
    exact("NET-11084", "WAP321D", WAP321D, "2个10/100Base-T电口，功耗<12W",
          "快速入门标题正好是WAP321D，端口是2个10/100Base-T电口，功耗<12W。前视图标了WAN接口和LAN接口。用户手册同一型号写1个10/100Base-T LAN端口和1个WAN口，口数对得上，手册没有另写功耗。适配器12V/1A DC不是整机功耗。没有并进WAP321、WAP321C或WAP321X。",
          [port("2个10/100Base-T电口"), power("功耗<12W")]),
    exact("NET-11085", "WAP321X", WAP321X, "1个10/100/1000Base-T RJ-45接口，最大功耗<15W",
          "快速入门标题正好是WAP321X，接口是1个10/100/1000Base-T RJ-45接口，最大功耗<15W。用户手册同一型号写1个10/100/1000 Base-T LAN端口，口数对得上，手册没有另写功耗。中关村索引页电源功率<10W，官网已有这一款，没有用三方页改功耗。没有并进WAP321、WAP321C或WAP321D。",
          [port("1个10/100/1000Base-T RJ-45接口"), power("最大功耗<15W")]),
    exact("NET-11086", "WAP422", WAP422, "2个10/100M以太网电口（LAN口）、1个10/100M以太网电口（WAN口），功耗≤10W",
          "安装指导型号介绍列出WAP422和WAP422S，基本配置列正好是WAP422，功耗≤10W，重量170g。接口段写明对外接口包括2个10/100M以太网电口（LAN口）、1个10/100M以太网电口（WAN口）。页面写了WAN和LAN，按原文写入。没有并进WAP422S。",
          [port("2个10/100M以太网电口（LAN口）、1个10/100M以太网电口（WAN口）"), power("功耗≤10W")]),
    exact("NET-11087", "WAP422S", WAP422, "2个10/100M以太网电口（LAN口）、1个10/100M以太网电口（WAN口），功耗≤10W",
          "安装指导型号介绍列出WAP422和WAP422S，基本配置列正好是WAP422S，功耗≤10W，重量165g。接口段写明对外接口包括2个10/100M以太网电口（LAN口）、1个10/100M以太网电口（WAN口）。页面写了WAN和LAN，按原文写入。没有并进WAP422。",
          [port("2个10/100M以太网电口（LAN口）、1个10/100M以太网电口（WAN口）"), power("功耗≤10W")]),
    third("NET-11088", "WAP500ag", WAP500, "RJ-45",
          "太平洋参数页标题正好是H3C WAP500ag，型号格正好是WAP500ag，接口类型是RJ-45。页面没有写速率，没有补速率。额定电压12V不是整机功耗。历史列表页不是参数页。没有并进SOHO-WAP500ag。新华三官网检索没有打开这一款的规格栏。",
          [port("RJ-45")], "太平洋电脑网"),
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
    if counts != {"完全匹配": 11, "三方": 6, "仍未找到": 31, "待核": 2}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47515:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47515).model != "WA2620E":
        raise RuntimeError("47515")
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
    if unmapped(db) != 5951:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47515, True):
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
    if new_ids != list(range(47516, 47533)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47516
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
    if unmapped(db) != 5934:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47532, True):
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
    if detail.cell(6918, 2).value != "NET-10970" or detail.cell(6918, 4).value != "WA2620E" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 415 or pending.cell(415, 2).value != "NET-10963" or last_filled(third_sheet) != 647 or third_sheet.cell(647, 2).value != "NET-10877" or alias.max_row != 40 or last_filled(params) != 9537:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9537, 2).value != "NET-10970":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6918,)}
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
    if detail.cell(6918, 2).value != "NET-10970" or detail.cell(6919, 2).value != "NET-10971" or detail.cell(6968, 2).value != "NET-11088" or detail.cell(6969, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 417 or pending.cell(416, 2).value != "NET-10995" or pending.cell(417, 2).value != "NET-11025":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9566 or params.cell(9538, 2).value != "NET-10971" or params.cell(9566, 2).value != "NET-11088":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 653 or third_sheet.cell(648, 2).value != "NET-10978" or third_sheet.cell(650, 2).value != "NET-10983" or third_sheet.cell(651, 2).value != "NET-11072" or third_sheet.cell(653, 2).value != "NET-11088" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6968"
    params.auto_filter.ref = "A1:H9566"
    pending.auto_filter.ref = "A1:F417"
    third_sheet.auto_filter.ref = "A1:H653"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 11，系列级参数 0，三方 6，仍未找到 31，待核 2，并入别名 0。口数只抄标题正好是这一款的那一栏。FIT、WiNet、CAN、下划线、斜杠和系列名没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 11, 0, 6, 31, 2, 0)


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

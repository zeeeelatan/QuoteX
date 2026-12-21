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
BATCH = "网络规格补采20261218-b143"
START = 7019
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47487))
    + [47488, 47489, 47490] + list(range(47491, 47508)) + list(range(47509, 47516))
    + list(range(47516, 47533))
    + list(range(47533, 47539)) + list(range(47540, 47557)) + [47558] + list(range(47560, 47563))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559]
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563))
SKIP = {
    "NET-11188": 44888, "NET-11191": 43959, "NET-11192": 42442, "NET-11193": 43961,
    "NET-11198": 42511, "NET-11199": 43960, "NET-11200": 42468, "NET-11201": 42469,
    "NET-11205": 44739, "NET-11206": 44740, "NET-11208": 42367, "NET-11209": 42368,
    "NET-11210": 44741, "NET-11212": 42369, "NET-11213": 42370, "NET-11214": 42371,
    "NET-11220": 42372, "NET-11221": 42373, "NET-11222": 44742, "NET-11223": 42357,
    "NET-11224": 42358, "NET-11225": 44743, "NET-11226": 42359, "NET-11235": 42348,
    "NET-11236": 42340, "NET-11237": 42341, "NET-11238": 42342, "NET-11239": 42343,
}
SKIP_RACK = {
    "NET-11220": 1.0, "NET-11223": 1.0, "NET-11224": 1.0, "NET-11226": 1.0,
    "NET-11237": 2.0, "NET-11238": 2.0, "NET-11239": 2.0,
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
WTU410H = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/Scenario_based/Final/WTU/WTU410H/"
WT828Q = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/Terminator/BT/WT828-Q/"
WTU430EI = "http://www.h3c.com/cn/d_201708/1018819_30005_0.htm"
WTU430H = "https://www.h3c.com/cn/d_201705/992525_30005_0.htm"
WTU430HI = "http://www.h3c.com/cn/d_201801/1056752_30005_0.htm"
WTU430HIOT = "https://www.h3c.com/cn/d_201705/992221_30005_0.htm"
WTU430IOT = "http://www.h3c.com/cn/d_201812/1135603_30005_0.htm"
WTU630 = "https://www.h3c.com/cn/d_202002/1273268_30005_0.htm"
WTU630H = "https://www.h3c.com/cn/d_202002/1273272_30005_0.htm"
WX1804 = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/AC/WX1800H/WX1804H-PWR/"
WX2510FPWR = "https://www.h3c.com/cn/d_202003/1277907_30005_0.htm"
WX2510PWR = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/AC/WX2500H/WX2500H/"
WX2510PWRWINET = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/Winnet/Winnet_AC/WX2500H-WiNet/"
WX2540E = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/AC/WX2500H/WX2540E/"
WX3010E = "https://www.h3c.com/cn/d_201905/1177616_30005_0.htm"
WX3024E = "https://www.h3c.com/cn/d_201905/1177621_30005_0.htm"
WX3820H = "https://www.h3c.com/en/d_201905/1189318_294551_0.htm"
PCON604 = "https://product.pconline.com.cn/wireless_router/h3c/147771_detail.html"
PCON814 = "https://product.pconline.com.cn/wireless_router/h3c/147776_detail.html"
ROWS = [
    miss("NET-11163", "WBR204g+", zol("WBR204g+"),
         "新华三停产通知写的是Aolynk WBR204g+，订货格不是库内整串WBR204g+，也没有写网口速率。太平洋参数页型号格是Aolynk WBR204g+或WBR204G+，中关村参数页是BR204+，都不是整串WBR204g+。加号没有去掉，也没有抄刚写入的WBR204g。没有并进WBR204N、WBR204n_300M或WBR604g。京东打开是验证页。"),
    miss("NET-11164", "WBR204N", zol("WBR204N"),
         "新华三官网检索没有打开正好是WBR204N的规格列。太平洋历史列表是SOHO-WBR204N-CN，不是整串WBR204N。对比页不能用。没有并进WBR204g、WBR204g+、WBR204n_300M或WBR604g。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11165", "WBR204n_300M", zol("WBR204n_300M"),
         "新华三官网检索没有打开正好是WBR204n_300M的规格列。下划线和300M没有去掉。没有并进WBR204g、WBR204g+、WBR204N或WBR604g。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-11166", "WBR604g", PCON604, "1×10/100Mbps WAN口，4×10/100Mbps LAN口",
          "太平洋参数页标题正好是H3C WBR604g，型号格正好是WBR604g，广域网接口1×10/100Mbps WAN口，局域网接口4×10/100Mbps LAN口。页面写了WAN和LAN，按原文写入。新华三官网检索没有打开正好是WBR604g的规格列。没有并进WBR204g、WBR204g+、WBR204N或WBR204n_300M。中关村检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1×10/100Mbps WAN口，4×10/100Mbps LAN口")], "太平洋电脑网"),
    miss("NET-11167", "WCG380", zol("WCG380"),
         "新华三产品页规格列是WCG382，不是整串WCG380。控制器介绍把WCG382列在WCG380系列下，没有抄系列里这一款的口数。没有并进相近型号。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-11168", "WDR814g", PCON814, "4×10/100Mbps LAN口",
          "太平洋参数页标题正好是H3C WDR814g，型号格正好是WDR814g，局域网接口4×10/100Mbps LAN口。参数页没有写WAN口，没有补WAN速率。新华三官网检索没有打开正好是WDR814g的规格列。没有并进相近型号。中关村检索没有打开这一款的参数页，京东打开是验证页。",
          [port("4×10/100Mbps LAN口")], "太平洋电脑网"),
    miss("NET-11169", "Wireless Controller（2520x-li）", zol("Wireless Controller（2520x-li）"),
         "新华三官网打开的是WX2520X-LI，不是库内整串Wireless Controller（2520x-li）。全角括号没有改成半角，也没有抄成WX2520X-LI或其他控制器。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11170", "WT1024-X-24", zol("WT1024-X-24"),
         "新华三安装附录列出WT1024-X、WT1024-X-EI、WT1024-X-HI、WT1024-Q、WT1024-X-Q和WT1024-X-QH，没有正好是WT1024-X-24的规格列。停产通知写的是H3C WT1024-X-24端口无线终结者，不是库内整串。没有并进相近型号。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11171", "WT828-Q", WT828Q,
           "产品页规格列正好是WT828-Q，上行2个千兆SFP和2个千兆以太网口可配置为WTU，下行24个千兆WTU口，整机最大输出功率300W是PoE输出，外形尺寸440×320×43.6，没有写U或RU。安装指导同一型号不带PoE时整机功耗15W～28W，输出260W、26口，重量4.8kg，产品页重量4.7kg。两份官网文档同一栏重量和输出口数对不上，整条待核，口数和功耗没有写入。Console不是固定口。没有并进相近型号。"),
    exact("NET-11172", "WTU410H", WTU410H, "正面2个10/100Mbps和电话接口，背面1个10/100Mbps上行口和电话透传，功耗<5W",
          "产品页规格列正好是WTU410H，正面2个10/100Mbps自协商以太网口和1个电话接口，背面1个上行口（10/100Mbps自协商以太网口）和1个电话透传接口，功耗<5W。产品彩页同一型号固定端口和功耗<5W与产品页一致。电话接口按固定端口原文写入。页面没有写U或RU，没有补机架高度。没有并进WTU420、WTU420H或其他WTU。",
          [port("正面：2个10/100Mbps 自协商以太网口，1个电话接口；背面：1个上行口（10/100Mbps 自协商以太网口），1个电话透传接口"), power("功耗<5W")]),
    miss("NET-11173", "WTU420", zol("WTU420"),
         "新华三产品页没有打开。快速安装指南没有规格表。roadshow.h3c.com产品手册不是www.h3c.com规格列，没有从这份手册写入。没有并进WTU420H或其他WTU。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11174", "WTU420H", zol("WTU420H"),
         "新华三产品页没有打开。快速安装指南没有规格表。roadshow.h3c.com产品手册不是www.h3c.com规格列，没有从这份手册写入。H没有去掉，也没有并进WTU420或其他WTU。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11175", "WTU430-EI", WTU430EI,
           "产品页规格列正好是WTU430-EI，上行1个千兆口，下行2个千兆口，功耗<10W，工作温度0~40，尺寸120×120×30。安装指导同一型号功耗3.5~10W，工作温度-10~50，尺寸113×118×23。小于号功耗和没有小于号的功耗对不上，温度和尺寸也对不上，整条待核，口数和功耗没有写入。EI没有去掉。没有并进其他WTU。"),
    review("NET-11176", "WTU430H", WTU430H,
           "产品页规格列正好是WTU430H，正面4个千兆口和RJ45透传，背面上行千兆口和透传，功耗<12W，工作温度0~45，尺寸150×86×35。安装指导同一型号功耗≤12.95W，工作温度-10~50，尺寸150×86×36.8。小于号功耗和没有小于号的功耗对不上，温度和尺寸也对不上，整条待核，口数和功耗没有写入。Console和Micro USB不是固定口。H没有去掉。没有并进其他WTU。"),
    review("NET-11177", "WTU430-HI", WTU430HI,
           "产品页规格列正好是WTU430-HI，上行1个千兆口，下行2个千兆口，功耗<10W，工作温度0~40。安装指导同一型号功耗3.5~10W，工作温度-10~50，尺寸130×130×30。小于号功耗和没有小于号的功耗对不上，温度也对不上，整条待核，口数和功耗没有写入。Console不是固定口。HI没有去掉。没有并进其他WTU。"),
    review("NET-11178", "WTU430H-IOT", WTU430HIOT,
           "产品页规格列正好是WTU430H-IOT，正面4个千兆口含1个IOT口和透传，背面上行千兆口和透传，功耗<12W，工作温度0~45，尺寸150×86×35。安装指导同一型号不含IoT模块功耗≤12.95W，工作温度-10~50，尺寸150×86×36.8。小于号功耗和没有小于号的功耗对不上，温度和尺寸也对不上，整条待核，口数和功耗没有写入。H和IOT没有去掉。没有并进WTU430-IOT或其他WTU。"),
    review("NET-11179", "WTU430-IOT", WTU430IOT,
           "产品页规格列正好是WTU430-IOT，正面2个千兆口含1个IOT口，背面上行千兆口，功耗<10W，工作温度0~45，尺寸130×130×29.6。安装指导同一型号功耗3.5~10W，工作温度0~45，尺寸130×130×29.4。小于号功耗和没有小于号的功耗对不上，尺寸也对不上，整条待核，口数和功耗没有写入。Console不是固定口。IOT没有去掉。没有并进WTU430H-IOT或其他WTU。"),
    review("NET-11180", "WTU630", WTU630,
           "产品页规格列正好是WTU630，3个100/1000M口，功耗≤12.95W，工作温度-10~55，尺寸150×150×31.5。安装指导同一型号功耗≤12W。两份官网文档同一栏功耗对不上，整条待核，口数和功耗没有写入。Console不是固定口。没有并进WTU630H或其他WTU。"),
    review("NET-11181", "WTU630H", WTU630H,
           "产品页规格列正好是WTU630H，底部4个千兆口和透传，背面上行千兆口和透传，功耗≤12.95W，工作温度0~40。安装指导同一型号功耗≤11W。两份官网文档同一栏功耗对不上，整条待核，口数和功耗没有写入。Console不是固定口。H没有去掉。没有并进WTU630或其他WTU。"),
    miss("NET-11182", "WX1200H", zol("WX1200H"),
         "新华三产品页是WX1200H-W，不是整串WX1200H。没有抄WX1200H-W的口数。没有并进WX1800H或WX1804H-PWR。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11183", "WX1800H", zol("WX1800H"),
         "新华三控制器介绍把WX1804H列在WX1800H系列下，产品页规格列不是整串WX1800H。没有抄系列里某一款的口数。没有并进WX1200H或WX1804H-PWR。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11184", "WX1804H-PWR", WX1804,
           "中文产品页规格列正好是WX1804H-PWR，WAN 1*GE加LAN 4*GE(PoE+)，电源行是80W内置电源和直流PoE 60W，不是整机功耗，工作温度0~40。安装指导同一型号整机功耗4.8～10.7W，PoE 70W，工作温度0~40。英文页工作温度0~45。PoE 60W和70W对不上，温度也对不上，整条待核，口数和功耗没有写入。USB和Console不是固定口。PWR没有去掉。没有并进WX1800H。"),
    miss("NET-11185", "WX2500E", zol("WX2500E"),
         "新华三官网检索没有打开正好是WX2500E的规格列。没有并进WX2500H、WX2500H-WiNet、WX2500X-LI或WX2504H，也没有抄已有规格的WX2500X。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11186", "WX2500H", zol("WX2500H"),
         "新华三WX2500H系列页规格列是WX2510H-PWR、WX2540H和WX2560H，不是整串WX2500H。没有抄系列里某一款的口数。没有并进WX2500E、WX2500H-WiNet、WX2500X-LI或WX2504H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11187", "WX2500H-WiNet", zol("WX2500H-WiNet"),
         "新华三WX2500H-WiNet系列页规格列是WX2510H-PWR-WiNet和WX2560H-WiNet，不是整串WX2500H-WiNet。没有抄系列里某一款的口数。WiNet没有去掉。没有并进WX2500H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11189", "WX2500X-LI", zol("WX2500X-LI"),
         "新华三硬件描述列出WX2510X-LI到WX2580X-LI，不是整串WX2500X-LI。没有抄系列里某一款的口数，也没有抄已有规格的WX2500X。LI没有去掉。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11190", "WX2504H", zol("WX2504H"),
         "新华三官网检索没有打开正好是WX2504H的规格列。没有并进WX2500E、WX2500H、WX2500H-WiNet或WX2500X-LI。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11194", "WX2510H-F-PWR", WX2510FPWR,
           "安装指导标题正好是WX2510H-F-PWR，固定接口5个100/1000 Base-T-PoE+自适应以太网电口，前面板标LAN 1~4和WAN 5，整机功耗3～12W，PoE+输出72W，重量0.9kg，工作温度0～45℃，外型尺寸220mm×147mm×28mm。中关村参数页标题正好是H3C WX2510H-F-PWR，功耗90W，重量0.95kg，尺寸220*146*28。两份文档同一栏重量和尺寸对不上，功耗也对不上，整条待核，口数和功耗没有写入。USB、Console和SD卡插槽不是固定口。F和PWR没有去掉。没有抄已有规格的WX2508H-PWR-LTE、WX2510H或WX2510H-F。"),
    review("NET-11195", "WX2510H-PWR", WX2510PWR,
           "系列页规格列正好是WX2510H-PWR，WAN 1*GE加LAN 4*GE(PoE+)，电源行是90W适配器，重量0.95kg，工作温度0~40，尺寸220*146*28。安装指导同一型号5个GE PoE+口，整机功耗3～12W，PoE 72W，重量0.9kg，工作温度0~45。两份官网文档同一栏重量和温度对不上，整条待核，口数和功耗没有写入。USB不是固定口。PWR没有去掉。没有并进WX2510H-F-PWR或WX2510H-PWR-WiNet，也没有抄已有规格的WX2510H或WX2510H-F。"),
    review("NET-11196", "WX2510H-PWR-WiNet", WX2510PWRWINET,
           "系列页规格列正好是WX2510H-PWR-WiNet，WAN 1*GE加LAN 4*GE(PoE+)，重量0.95kg，工作温度0~45，尺寸220*146*28。安装指导同一型号重量0.9kg，尺寸28×220×147，整机功耗3～12W，PoE 72W，工作温度0~45。两份官网文档同一栏重量和深度对不上，整条待核，口数和功耗没有写入。PWR和WiNet没有去掉。没有并进WX2510H-PWR或WX2510H-F-PWR。"),
    review("NET-11197", "WX2540E", WX2540E,
           "产品页规格列正好是WX2540E，4*GE+1*GE/SFP Combo，功耗15w，温度写成-40°C~70°C，尺寸220*145*22。安装指导同一型号5个GE加1个SFP，功耗8～15W，工作温度0～40，尺寸220×147×28。两份官网文档同一栏功耗、温度和尺寸对不上，整条待核，口数和功耗没有写入。Combo没有另算成额外固定口。E没有去掉。没有抄已有规格的WX2540H、WX2540H-F、WX2560H或WX2560H-WiNet。"),
    miss("NET-11202", "WX3000", zol("WX3000"),
         "新华三WX3000系列安装手册规格列是WX3024、WX3010和WX3008，不是整串WX3000。没有抄系列里某一款的口数。没有并进WX3000E、WX3000H、WX3010E或WX3024E。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11203", "WX3000E", zol("WX3000E"),
         "新华三官网检索没有打开正好是WX3000E的规格列。没有抄WX3010E或WX3024E的口数。没有并进WX3000或WX3000H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11204", "WX3000H", zol("WX3000H"),
         "新华三WX3000H系列页规格列是WX3010H和WX3024H，不是整串WX3000H。没有抄系列里某一款的口数，也没有抄已有规格的WX3008、WX3010、WX3010H、WX3010H-L、WX3024、WX3024H、WX3024H-F或WX3024H-L。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-11207", "WX3010E", WX3010E, "8个10/100/1000 Base-T，2个1000Base-X SFP，整机功耗28W～38W",
          "中文安装指导标题正好是WX3010E，8个10/100/1000 Base-T自适应以太网端口，2个1000Base-X SFP口，无外接PoE设备时整机功耗范围28W～38W。英文安装指导同一型号口数和功耗一致。外形尺寸440mm×270mm×43.6mm，页面没有写U或RU，没有补机架高度。英文页写的1U是设备之间的散热间距，不是机箱高度。Console和USB不是固定口。没有并进WX3000E，也没有抄已有规格的WX3010或WX3010H。",
          [port("8个10/100/1000 Base-T自适应以太网端口，2个1000Base-X SFP口"), power("整机功耗范围(无外接PoE设备时) 28W～38W")]),
    exact("NET-11211", "WX3024E", WX3024E, "24个10/100/1000 Base-T，4个1000Base-X SFP组成Combo，最大整机功耗90W，最小功耗53W",
          "中文安装指导标题正好是WX3024E，24个10/100/1000 Base-T自适应以太网端口，4个1000Base-X SFP口，每个SFP口与编号21~24中相应电口形成一个Combo口，无外接PoE设备时最大整机功耗90W，最小功耗53W。英文安装指导同一型号功耗90 W和53 W一致。直流段写的是RPS给下挂PoE设备输出720W，不是另一档整机功耗。外型尺寸440mm×429mm×43.6mm，页面没有写U或RU，没有补机架高度。Console不是固定口，10GE插槽不是固定口，Combo没有另算成额外固定口。没有并进WX3000E，也没有抄已有规格的WX3024或WX3024H。",
          [port("24个10/100/1000 Base-T自适应以太网端口，4个1000Base-X SFP口，每个SFP口与编号21~24中相应的10/100/1000Base-T自适应以太网端口形成一个Combo口"), power("最大整机功耗(无外接PoE设备时) 90W"), power("最小功耗 53W")]),
    miss("NET-11215", "WX3500E", zol("WX3500E"),
         "新华三WX3500E系列页规格列是WX3510E和WX3540E，不是整串WX3500E。没有抄系列里某一款的口数，也没有抄已有规格的WX3510E或WX3540E。没有并进WX3500H、WX3500H-LI、WX3500H-WiNet、WX3500X或WX3820H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11216", "WX3500H", zol("WX3500H"),
         "新华三WX3500H系列页规格列是WX3508H、WX3510H、WX3520H和WX3540H，不是整串WX3500H。没有抄已有规格的口数或机架高度。没有并进WX3500E、WX3500H-LI、WX3500H-WiNet、WX3500X或WX3820H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11217", "WX3500H-LI", zol("WX3500H-LI"),
         "新华三WX3500H-LI系列页规格列是WX3510H-LI和WX3520H-LI，不是整串WX3500H-LI。没有抄系列里某一款的口数。LI没有去掉。没有并进WX3500H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11218", "WX3500H-WiNet", zol("WX3500H-WiNet"),
         "新华三官网检索没有打开正好是WX3500H-WiNet的规格列。没有抄已有规格的WX3508H-WiNet。WiNet没有去掉。没有并进WX3500H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11219", "WX3500X", zol("WX3500X"),
         "新华三官网检索没有打开正好是WX3500X的规格列。X没有去掉。没有并进WX3500H或WX3820H。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11227", "WX3820H", WX3820H,
           "英文安装指导规格列正好是WX3820H，8个GE电口和8个SFP组成Combo，2个10G SFP+，功耗86 W to 160 W，尺寸43.6×440×420，规格表没有写U或RU。英文彩页同一型号最大功耗<300W。小于号功耗和没有小于号的功耗对不上，整条待核，口数和功耗没有写入。Console不是固定口，管理口页面写N/A。没有并进WX3500系列。"),
    miss("NET-11228", "WX5000", zol("WX5000"),
         "新华三英文支持页列出WX5002和WX5004，不是整串WX5000。没有抄系列里某一款的口数。没有并进WX5002-128、WX5002-64或WX5004-H3。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11229", "WX5002-128", zol("WX5002-128"),
         "新华三WX5002系列安装手册口数行是WX5002系列，不是整串WX5002-128。手册只在内存行写出H3C WX5002-128。没有抄系列口数。英文安装手册写的是WX5002，支持64个AP，不是WX5002-128。没有并进WX5002-64或WX5000。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11230", "WX5002-64", zol("WX5002-64"),
         "新华三WX5002系列安装手册口数行是WX5002系列，不是整串WX5002-64。手册只在内存行写出H3C WX5002-64。没有抄系列口数。英文安装手册写的是WX5002，不是整串WX5002-64。没有并进WX5002-128或WX5000。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11231", "WX5004-H3", zol("WX5004-H3"),
         "新华三安装手册标题是WX5004，不是整串WX5004-H3。太平洋参数页型号格是EWP-WX5004-H3，不是整串WX5004-H3。没有抄WX5004的口数。H3没有去掉。中关村检索没有打开这一款的参数页，京东打开是验证页。"),
    miss("NET-11232", "WX5500E", zol("WX5500E"),
         "新华三WX5500E系列页规格列是WX5510E和WX5540E，不是整串WX5500E。没有抄已有规格的WX5510E或WX5540E。没有并进WX5500H、WX5500X或WX6000。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11233", "WX5500H", zol("WX5500H"),
         "新华三WX5500H系列页规格列是具体款型，不是整串WX5500H。没有抄已有规格的WX5540H、WX5560H或WX5580H的口数或机架高度。没有并进WX5500E、WX5500X或WX6000。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11234", "WX5500X", zol("WX5500X"),
         "新华三WX5500X系列页规格列是WX5540X和WX5560X，不是整串WX5500X。没有抄系列里某一款的口数。X没有去掉。没有并进WX5500E、WX5500H或WX6000。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11240", "WX6000", zol("WX6000"),
         "新华三官网检索没有打开正好是WX6000的规格列。没有并进WX5500E、WX5500H或WX5500X。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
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
    if counts != {"完全匹配": 3, "三方": 2, "仍未找到": 31, "待核": 14}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 9:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47562:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47562).model != "WBR204g":
        raise RuntimeError("47562")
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
    if unmapped(db) != 5907:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47562, True):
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
    if new_ids != list(range(47563, 47568)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47563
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
    if unmapped(db) != 5902:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47567, True):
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
    if detail.cell(7018, 2).value != "NET-11162" or detail.cell(7018, 4).value != "WBR204g" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 427 or pending.cell(427, 2).value != "NET-11147" or last_filled(third_sheet) != 671 or third_sheet.cell(671, 2).value != "NET-11162" or alias.max_row != 40 or last_filled(params) != 9601:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9601, 2).value != "NET-11162":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7018,)}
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
    if detail.cell(7018, 2).value != "NET-11162" or detail.cell(7019, 2).value != "NET-11163" or detail.cell(7068, 2).value != "NET-11240" or detail.cell(7069, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 441 or pending.cell(428, 2).value != "NET-11171" or pending.cell(441, 2).value != "NET-11227":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9610 or params.cell(9602, 2).value != "NET-11166" or params.cell(9610, 2).value != "NET-11211":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 673 or third_sheet.cell(672, 2).value != "NET-11166" or third_sheet.cell(673, 2).value != "NET-11168" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7068"
    params.auto_filter.ref = "A1:H9610"
    pending.auto_filter.ref = "A1:F441"
    third_sheet.auto_filter.ref = "A1:H673"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 3，系列级参数 0，三方 2，仍未找到 31，待核 14，并入别名 0。口数只抄标题正好是这一款的那一栏。加号、下划线、全角括号、WiNet、PWR、LI、F、H、E、X 和 LTE 没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 3, 0, 2, 31, 14, 0)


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

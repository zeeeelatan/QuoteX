"""追加 NET-11674 到 NET-11746 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b148"
START = 7269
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563)) + (47563, 47564, 47566, 47567) + tuple(range(47568, 47591)) + tuple(range(47591, 47615)) + tuple(range(47615, 47633)) + (47633, 47634) + tuple(range(47637, 47649)) + (47650, 47651, 47653)
SKIP = {
    "NET-11675": 41141, "NET-11679": 41422, "NET-11682": 41377, "NET-11683": 41278,
    "NET-11686": 41223, "NET-11687": 41219, "NET-11688": 41185, "NET-11690": 41186,
    "NET-11691": 41187, "NET-11692": 41151, "NET-11693": 41145, "NET-11694": 40013,
    "NET-11695": 40780, "NET-11698": 40150, "NET-11699": 39205, "NET-11700": 40675,
    "NET-11701": 38999, "NET-11702": 40396, "NET-11708": 40402, "NET-11711": 39207,
    "NET-11712": 39424, "NET-11715": 38507, "NET-11738": 44877,
}
SKIP_RACK = {
    "NET-11675": 1.0, "NET-11683": 1.0, "NET-11687": 1.0,
    "NET-11711": 1.0, "NET-11712": 1.0, "NET-11715": 1.0,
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
    review("NET-11674", "DGS-1024T-CN", DL, CN + "DGS-1024T-CN",
           "友讯中国规格页和彩页型号正好是DGS-1024T-CN。规格页和彩页写网络接口24个10/100/1000Mbps RJ-45电口，最大功耗14W。快速安装指南写设备最大功率≤16.5W。两份官网文档同一栏功耗对不上，小于号和没有小于号的功耗数字也对不上，整条待核，口数没有写入。CN没有去掉，没有抄已写入的DGS-1024T(绿色交换机)，也没有并进待核的DGS-1024T或DGS-1024TC，也没有抄已有规格的DGS-1024C、DGS-1024D或DGS-1024D(绿色交换机)。"),
    review("NET-11676", "DGS-1026TP-CN", DL, CN + "DGS-1026TP-CN",
           "友讯中国规格页型号正好是DGS-1026TP-CN。同一页Ax写24个10/100/1000Mbps PoE RJ-45电口 + 2个1000Mbps SFP光口，最大功耗435W，尺寸440 x 208 x 44mm。Bx写24个10/100/1000Mbps PoE RJ-45电口 + 4个1000Mbps 电口或SFP光口（Combo)，最大功耗400W，尺寸440 x 220 x 44mm。同一页硬件版本口数、功耗和尺寸对不上，整条待核，口数没有写入。CN、TP没有去掉，没有并进DGS-1026TPL-CN或DGS-1026TS-CN，也没有抄已有规格的DGS-1026MP。"),
    exact("NET-11677", "DGS-1026TPL-CN", DL, CN + "DGS-1026TPL-CN",
          "24个10/100/1000Mbps PoE RJ-45电口 + 2个1000Mbps SFP光口，最大功耗418W，PoE整机最大功率370W",
          "友讯中国规格页型号正好是DGS-1026TPL-CN。网络接口24个10/100/1000Mbps PoE RJ-45电口 + 2个1000Mbps SFP光口，最大功耗418W，PoE规格整机最大功率370W。整机功耗和PoE是两行，两个数字都写入。设备尺寸440 x 208 x 44mm，页面没有写U或RU，没有补机架高度。CN、TPL没有去掉，没有并进DGS-1026TP-CN或DGS-1026TS-CN，也没有抄已有规格的DGS-1026MP。",
          [port("24个10/100/1000Mbps PoE RJ-45电口 + 2个1000Mbps SFP光口"), power("418W"), power("PoE整机最大功率 370W")], "D-Link"),
    review("NET-11678", "DGS-1026TS-CN", DL, CN + "DGS-1026TS-CN",
           "友讯中国规格页型号正好是DGS-1026TS-CN。网络接口24个10/100/1000Mbps RJ-45电口 + 2个1000Mbps SFP光口，最大功耗16W。设备尺寸A版本440 x 230 x 44mm，B版本440 x 220 x 44.5mm，C版本440 x 208 x 44mm。同一页硬件版本同一栏尺寸对不上，整条待核，口数没有写入。CN、TS没有去掉，没有并进DGS-1026TP-CN或DGS-1026TPL-CN，也没有抄已有规格的DGS-1026MP。"),
    exact("NET-11680", "DGS-1052X", DL, CN + "DGS-1052X",
          "48个10/100/1000Mbps RJ-45电口 + 4个10Gbps SFP+光口，最大功耗45W",
          "友讯中国规格页型号正好是DGS-1052X。网络接口48个10/100/1000Mbps RJ-45电口 + 4个10Gbps SFP+光口，最大功耗45W。设备尺寸440 x 260 x 44mm，页面没有写U或RU，没有补机架高度。没有并进相近型号，也没有抄DGS-1052。",
          [port("48个10/100/1000Mbps RJ-45电口 + 4个10Gbps SFP+光口"), power("45W")], "D-Link"),
    exact("NET-11681", "DGS-105-CN", DL, CN + "DGS-105-CN",
          "5 个 10/100/1000 Mbps 口，最大功耗 3 W",
          "友讯中国规格页标题正好是DGS-105-CN。网络接口5 个 10/100/1000 Mbps 口，最大功耗 3 W。输入电源直流 5V/0.6A是适配器电压，不是整机功耗，没有另写。设备尺寸100 x 64 x 25 mm，页面没有写U或RU，没有补机架高度。CN没有去掉，没有抄已有规格的DGS-105。",
          [port("5 个 10/100/1000 Mbps 口"), power("3 W")], "D-Link"),
    review("NET-11684", "DGS-1100-10MP", DL, CN + "DGS-1100-10MP",
           "友讯中国规格页型号正好是DGS-1100-10MP。端口数8个千兆 PoE+ 电口 + 2 个千兆 SFP 光口，整机最大功耗130w (PoE 开)，20.8w (PoE 关)。官网彩页同一栏写154 W (PoE on)、141.4 W (PoE on)和132.6 W (PoE on)。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。MP没有去掉，没有并进DGS-1100-16或DGS-1100-26MP，也没有抄已有规格的DGS-1100-08、DGS-1100-18、DGS-1100-24或DGS-1100-26。"),
    review("NET-11685", "DGS-1100-16", DL, CN + "DGS-1100-16",
           "友讯中国规格页型号正好是DGS-1100-16。端口数16 * 10/100/1000 Mbps，最大电源功率消耗9.31 W。官网系列彩页DGS-1100-16列Maximum 9.31 W，与中国页一致。较早系列彩页同一列Maximum 11.29 watts，Rev B彩页Max. Power Consumption 9.3 W。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。没有并进DGS-1100-10MP或DGS-1100-26MP，也没有抄已有规格的DGS-1100-08、DGS-1100-18、DGS-1100-24或DGS-1100-26。"),
    review("NET-11689", "DGS-1100-26MP", DL, CN + "DGS-1100-26MP",
           "友讯中国规格页型号正好是DGS-1100-26MP。端口数24 个千兆 PoE+ 电口 + 2 个千兆光电组合口，整机最大功耗387w (PoE 开)，20.8w (PoE 关)。官网彩页同一栏写434.4 W (PoE on)、375 W (PoE on)，2016年欧洲彩页写387 W (PoE on)。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。Combo没有另算成额外固定口。MP没有去掉，没有并进DGS-1100-10MP或DGS-1100-16，也没有抄已有规格的DGS-1100-08、DGS-1100-18、DGS-1100-24或DGS-1100-26。"),
    review("NET-11696", "DGS-1216T", DL, "https://www.dlink.com/-/media/business_products/dgs/dgs-1216t/datasheet/dgs_1216t_datasheet_en_uk.pdf",
           "友讯英国彩页规格表表头正好是DGS-1216T。Power Consumption写DGS-1216T: 23W。美国手册规格写Power Consumption 25 Watts (Max)。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。没有并进DGS-1224T，也没有抄已有规格的DGS-1210或DGS-1248T。"),
    exact("NET-11697", "DGS-1224T", DL, "https://support.dlink.com/resource/products/DGS-1224T/REVA/DGS-1224T_REVA_DATASHEET_1.00_EN.PDF",
          "24 10/100/1000BASE-T，2 combo SFP，功耗31.2W",
          "友讯彩页规格表表头正好是DGS-1224T。Ports写24 10/100/1000BASE-T，Combo Ports写2 (SFP)，Power Consumption写31.2W。英国彩页同一栏写24 10/100/1000BASE-T ports, 2 combo SFP slots，Power Consumption DGS-1224T: 31.2W。Combo没有另算成额外固定口。手册写24 Port 10/100/1000BaseT with 2 Combo SFP Smart Switch，没有另写冲突功耗。页面没有写U或RU，没有补机架高度。没有并进DGS-1216T，也没有抄已有规格的DGS-1210或DGS-1248T。",
          [port("24 10/100/1000BASE-T，2 combo SFP"), power("31.2W")], "D-Link", "network/dlink-dgs-1224t.pdf"),
    review("NET-11703", "DGS-3000-28L", DL, "https://www.dlink.com/en/products/dgs-3000-28l-28-port-layer-2-managed-gigabit-switch",
           "友讯产品页标题正好是DGS-3000-28L。同一页特点写24 x 10/100/1000Mbps Ports and 4 x SFP Ports，规格表Interfaces写24 x 1000Base-T 4 x Combo 1000Base-T/SFP。系列彩页规格表DGS-3000-28L列写4 x SFP ports，订货行写24 x 10/100/1000 Mbps ports + 4 x SFP ports。同一页和两份官网文档同一栏口数对不上，整条待核，口数没有写入。Console不是固定口。L没有去掉。"),
    review("NET-11704", "DGS-3024", DL, "https://www.dlink.com/uk/en/-/media/business_products/dgs/dgs-3024/datasheet/dgs3024_datasheet_en_uk.pdf",
           "友讯英国彩页标题正好是DGS-3024。彩页写24 10/100/1000BASE-T ports, 4 combo SFP，功耗30 watts (max.)。手册规格写Power Consumption 45 watts maximum。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。Combo没有另算成额外固定口。没有并进相近型号。"),
    review("NET-11705", "DGS-3100-24TG", DL, CN + "DGS-3100-24TG",
           "友讯中国规格页型号正好是DGS-3100-24TG。系列表DGS-3100-24TG列写10/100/1000BASE-T端口8，SFP组合16(独立)，最大功耗26.5W。硬件安装指南写DGS-3100-24TG - 60W。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。没有并进DGS-3100-48A。"),
    third("NET-11706", "DGS-3100-48A", DL, "https://detail.zol.com.cn/248/247616/param.shtml",
          "48个10/100/1000Mbps端口",
          "友讯中国规格页没有打开正好是DGS-3100-48A的规格列。中关村参数页标题正好是D-Link DGS-3100-48A，端口描述48个10/100/1000Mbps端口。产品页端口数量48个，端口描述相同，扩展模块4个combo SFP光口。Combo没有另算成额外固定口。电源功率102.63W是电源功率，不是整机功耗，没有写入。没有并进DGS-3100-24TG，也没有抄DGS-3100-48。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("48个10/100/1000Mbps端口")], "中关村在线"),
    review("NET-11707", "DGS-3120-24SC", DL, CN + "DGS-3120-24SC",
           "友讯中国规格页型号正好是DGS-3120-24SC。端口写16 个1000Mbps SFP 端口、8 个 10/100/1000Mbps光电 组合口、2 个 10Gbps CX4 口，功耗33.5 瓦。B1彩页Max Power Consumption 33.5 watts。A2彩页同一栏写34.1 watts。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。Combo没有另算成额外固定口。Console和SD卡插槽不是固定口。SC没有改成TC，没有抄已有规格的DGS-3120-24TC，也没有并进DGS-3120-48TC。"),
    review("NET-11709", "DGS-3120-48TC", DL, CN + "DGS-3120-48TC",
           "友讯中国规格页型号正好是DGS-3120-48TC。端口写44个10/100/1000BASE-T端口、4个10/100/1000BASE-T/SFP组合口、2个10Gbps CX4口，功耗61.5瓦。B1彩页Max Power Consumption 61.5 watts。A2彩页同一栏写67.1 watts。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。Combo没有另算成额外固定口。Console和SD卡插槽不是固定口。TC没有改成SC，没有并进DGS-3120-24SC。"),
    exact("NET-11710", "DGS-3224TGR", DL, "https://support.dlink.com/resource/products/DGS-3224TGR/REVA/DGS-3224TGR_MANUAL_3.01019_EN.PDF",
          "24 x 10/100/1000 Mbps ports，4 x GBIC combo ports，60 watts maximum，1U",
          "友讯手册标题正好是DGS-3224TGR。规格写Number of Ports 24 x 10/100/1000 Mbps ports和4 x GBIC combo ports，Power Consumption 60 watts maximum，Dimensions写了1U。Combo没有另算成额外固定口。1U只放进规格正文，空的rack_units不补。没有并进相近型号。",
          [port("24 x 10/100/1000 Mbps ports，4 x GBIC combo ports"), power("60 watts maximum"), tall("1U")], "D-Link", "network/dlink-dgs-3224tgr.pdf"),
    review("NET-11713", "DGS-3312SR", DL, "https://www.dlink.com/al/sq/-/media/business_products/dgs/dgs-3312sr/datasheet/dgs3312sr_datasheet_en_uk.pdf",
           "友讯彩页封面标题是DGS-3312SR，规格表表头抽出为DES-3312SR，少了库内整串里的G。彩页Dimensions写440 (W) x 309 (D) x 44 mm (H)。手册规格写Dimensions 441 mm x 309 mm x 44 mm，Power Consumption 30 watts maximum。两份官网文档同一栏尺寸对不上，规格表标题也不是库内整串，整条待核，口数没有写入。没有抄已有规格的DGS-3308FG或DGS-3308TG。"),
    review("NET-11714", "DGS-3426", DL, "http://www.dlink.com/-/media/Business_Products/DGS/DGS%203426P/Datasheet/DGS-3426P_Datasheet_EN_UK.pdf",
           "友讯彩页规格表表头正好是DGS-3426。Power Consumption (Max)写85.8 watts。用户手册规格写DGS-3426 (70.8 Watts)。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。没有并进相近型号。"),
    review("NET-11716", "DGS-3620-28TC", DL, "https://www.dlink.com/en/-/media/business_products/dgs/dgs-3620/datasheet/dgs_3620_series_datasheet_en_eu.pdf",
           "友讯中国规格页标题正好是DGS-3620-28TC，页面没有规格表。欧洲彩页规格表表头正好是DGS-3620-28TC，Max Power Consumption 45.1 W。硬件安装指南写硬件版本A1时DGS-3620-28TC为50.8 Watt，B1时为45.1 Watt (Max.)。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。没有抄已有规格的DGS-3612G。"),
    review("NET-11717", "DGS-3627", DL, CN + "DGS-3627",
           "友讯中国规格页标题正好是DGS-3627。接口写10/100/1000BASE-T端口：24，SFP组合插槽：4，功耗:72.3Watts。英国彩页规格表DGS-3627列功耗94.3 W。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。10G开放式上联插槽模块是插槽，不是固定口。G没有补上，没有并进DGS-3627G。"),
    review("NET-11718", "DGS-3627G", DL, CN + "DGS-3627G",
           "友讯中国规格页标题正好是DGS-3627G。接口写10/100/1000SFP端口：24，光电组合插槽：4，功耗:77Watts。英国彩页规格表DGS-3627G列功耗75.6 W。两份官网文档同一栏功耗对不上，整条待核，口数没有写入。10G开放式上联插槽模块是插槽，不是固定口。G没有去掉，没有并进DGS-3627。"),
    review("NET-11719", "DHP-W304AV", DL, "https://detail.zol.com.cn/wireless_router/index330945.shtml",
           "友讯中国规格页没有打开正好是DHP-W304AV的规格列。中关村产品页标题正好是D-Link DHP-W304AV，网络接口写1个10/100Mbps WAN口。参数页网络接口写1个10/100Mbps WAN口和1个10/100Mbps LAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。没有并进相近型号。"),
    review("NET-11720", "DHS-3218MP-AC", DL, "https://detail.zol.com.cn/switches/index401590.shtml",
           "友讯中国规格页没有打开正好是DHS-3218MP-AC的规格列。中关村产品页标题正好是D-Link DHS-3218MP-AC。同一页端口数量写18个，端口描述写16个10/100Base-TX POE+ 端口，控制端口写4个千兆SFP插槽。同一页同一栏口数对不上，整条待核，口数没有写入。插槽不是固定口。AC没有去掉，没有并进DHS-3226MP-AC、DHS-3252M-AC或DHS-3626。"),
    miss("NET-11721", "DHS-3226MP-AC", DL, "https://detail.zol.com.cn/pro_sub_manu/switches_80.html",
         "友讯中国规格页没有打开正好是DHS-3226MP-AC的规格列。中关村产品目录出现这一款名称，没有打开这一款的参数页。AC没有去掉，没有并进DHS-3218MP-AC、DHS-3252M-AC或DHS-3626。" + MISS),
    third("NET-11722", "DHS-3252M-AC", DL, "https://detail.zol.com.cn/392/392361/param.shtml",
          "48个10/100Mbps端口",
          "友讯中国规格页没有打开正好是DHS-3252M-AC的规格列。中关村参数页标题正好是D-Link DHS-3252M-AC，端口描述48个10/100Mbps端口。电源功率暂无数据，没有补功耗。AC没有去掉，没有并进DHS-3218MP-AC、DHS-3226MP-AC或DHS-3626。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("48个10/100Mbps端口")], "中关村在线"),
    miss("NET-11723", "DHS-3626", DL, "https://detail.zol.com.cn/index.php?c=SearchList&keyword=DHS-3626",
         "友讯中国规格页没有打开正好是DHS-3626的规格列。没有并进DHS-3218MP-AC、DHS-3226MP-AC或DHS-3252M-AC。" + MISS),
    exact("NET-11724", "DI-500WF", DL, CN + "DI-500WF",
          "2 个 10/100M 自适应 RJ45，功耗 ≤ 3W",
          "友讯中国规格页产品名称正好是DI-500WF。网络端口2 个 10/100M 自适应 RJ45，功耗 ≤ 3W。无线速率300Mbps不是网口，没有写成网口。输入电压POE标准供电不是整机功耗。页面没有写U或RU，没有补机架高度。没有并进DI-500WP。",
          [port("2 个 10/100M 自适应 RJ45"), power("≤ 3W")], "D-Link"),
    exact("NET-11725", "DI-500WP", DL, CN + "DI-500WP",
          "1 个 10/100M 自适应 RJ45",
          "友讯中国规格页产品名称正好是DI-500WP。局域网 LAN 端口1 个 10/100M 自适应 RJ45。页面没有写整机功耗，没有补功耗。输入电压POE标准及 DC 12V 1A是适配器电压，不是整机功耗。无线速率300Mbps不是网口。页面没有写U或RU，没有补机架高度。没有并进DI-500WF。",
          [port("1 个 10/100M 自适应 RJ45")], "D-Link"),
    third("NET-11726", "DI-504", DL, "https://detail.zol.com.cn/router/index61356.shtml",
          "广域网接口1个，局域网接口4个",
          "友讯中国规格页没有打开正好是DI-504的规格列。中关村产品页标题正好是D-Link DI-504，广域网接口1个，局域网接口4个。其它端口1个Console控制端口，Console不是固定口，没有写入。电源电压 AC 9V，1A是适配器电压，不是整机功耗。没有并进相近型号。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("广域网接口1个，局域网接口4个")], "中关村在线"),
    exact("NET-11727", "DI-524", DL, "https://legacyfiles.us.dlink.com/DI-524/REVA/DI-524_DATASHEET_1.00_EN.PDF",
          "1个10/100BASE-TX WAN口，4个内置10/100BASE-TX交换口",
          "友讯彩页标题正好是DI-524。规格写10/100BASE-TX port for DSL/cable modem connection和4 built-in 10/100BASE-TX switch ports。无线速率不是网口。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。没有并进DI-524+A、DI-524M、DI-524M(B版)、DI-524M+或DI-524SU-E8。",
          [port("10/100BASE-TX WAN port，4 built-in 10/100BASE-TX switch ports")], "D-Link", "network/dlink-di-524.pdf"),
    review("NET-11728", "DI-524+A", DL, "https://detail.zol.com.cn/246/246993/param.shtml",
           "友讯中国规格页没有打开正好是DI-524+A的规格列。中关村参数页标题正好是D-Link DI-524+A，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。加号和A没有去掉，没有并进DI-524、DI-524M、DI-524M(B版)、DI-524M+或DI-524SU-E8。"),
    review("NET-11729", "DI-524M", DL, "https://detail.zol.com.cn/126/126264/param.shtml",
           "友讯中国规格页没有打开正好是DI-524M的规格列。中关村参数页标题正好是D-Link DI-524M，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。M没有去掉，没有并进DI-524、DI-524+A、DI-524M(B版)、DI-524M+或DI-524SU-E8。"),
    miss("NET-11730", "DI-524M(B版)", DL, "https://detail.zol.com.cn/wireless_router/index234600.shtml",
         "友讯中国规格页没有打开正好是DI-524M(B版)的规格列。中关村产品页和参数页标题是D-Link DI-524M B版，中间有空格、没有括号，不是库内整串DI-524M(B版)，没有写入。括号和B版没有去掉，没有并进DI-524、DI-524+A、DI-524M、DI-524M+或DI-524SU-E8。京东打开是验证页，太平洋检索没有打开标题正好是库内整串的参数页。"),
    review("NET-11731", "DI-524M+", DL, "https://detail.zol.com.cn/281/281259/param.shtml",
           "友讯中国规格页没有打开正好是DI-524M+的规格列。中关村参数页标题正好是D-Link DI-524M+，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。加号和M没有去掉，没有并进DI-524、DI-524+A、DI-524M、DI-524M(B版)或DI-524SU-E8。"),
    miss("NET-11732", "DI-524SU-E8", DL, "https://product.pconline.com.cn/history/wireless_router/d_link/c13852/s11.shtml",
         "友讯中国规格页没有打开正好是DI-524SU-E8的规格列。太平洋历史列表写出这一款名称和1个WAN、4个LAN，但没有打开这一款的产品页或参数页，列表页不能当参数页写入。SU-E8没有去掉，没有并进DI-524、DI-524+A、DI-524M、DI-524M(B版)或DI-524M+。中关村检索没有打开这一款的参数页，京东打开是验证页。"),
    exact("NET-11733", "DI-600WP", DL, CN + "DI-600WP",
          "2个 10/100 Mbps 自适应有线网络接口",
          "友讯中国规格页标题正好是DI-600WP。设备接口2个 10/100 Mbps 自适应有线网络接口。页面没有写整机功耗，没有补功耗。电源 POE 802.3af or DC 12V/1A是供电方式，不是整机功耗。无线速率300Mbps不是网口。产品尺寸155*35mm，页面没有写U或RU，没有补机架高度。没有并进DI-600WP-S。",
          [port("2个 10/100 Mbps 自适应有线网络接口")], "D-Link"),
    exact("NET-11734", "DI-600WP-S", DL, CN + "DI-600WP-S",
          "2个 10/100 Mbps 自适应有线网络接口",
          "友讯中国规格页标题正好是DI-600WP-S。设备接口2个 10/100 Mbps 自适应有线网络接口。页面没有写整机功耗，没有补功耗。电源 POE 802.3af or DC 12V/1A是供电方式，不是整机功耗。无线速率300Mbps不是网口。产品尺寸167*45mm，页面没有写U或RU，没有补机架高度。S没有去掉，没有并进DI-600WP。",
          [port("2个 10/100 Mbps 自适应有线网络接口")], "D-Link"),
    miss("NET-11735", "DI-602LB+", DL, "https://detail.zol.com.cn/index.php?c=SearchList&keyword=DI-602LB%2B",
         "友讯中国规格页没有打开正好是DI-602LB+的规格列。加号没有去掉，没有并进DI-602MB+或DI-604LB+，也没有抄已有规格的DI-614+。" + MISS),
    miss("NET-11736", "DI-602MB+", DL, "https://detail.zol.com.cn/index.php?c=SearchList&keyword=DI-602MB%2B",
         "友讯中国规格页没有打开正好是DI-602MB+的规格列。加号没有去掉，没有并进DI-602LB+或DI-604LB+，也没有抄已有规格的DI-614+。" + MISS),
    miss("NET-11737", "DI-604LB+", DL, "https://detail.zol.com.cn/index.php?c=SearchList&keyword=DI-604LB%2B",
         "友讯中国规格页没有打开正好是DI-604LB+的规格列。加号没有去掉，没有并进DI-602LB+或DI-602MB+，也没有抄已有规格的DI-614+。" + MISS),
    exact("NET-11739", "DI-624", DL, "https://legacyfiles.us.dlink.com/DI-624/REVA/DI-624_MANUAL_1.06_EN.PDF",
          "4个10/100以太网口，1个WAN口",
          "友讯手册标题正好是DI-624。特点写Equipped with 4 10/100 Ethernet ports, 1 WAN port。无线速率不是网口。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。没有并进DI-624+、DI-624+A或DI-624S。",
          [port("4 10/100 Ethernet ports, 1 WAN port")], "D-Link", "network/dlink-di-624.pdf"),
    third("NET-11740", "DI-624+", DL, "https://detail.zol.com.cn/51/50295/param.shtml",
          "WAN 口：RJ-45 x 1，LAN 口：RJ-45 x 4",
          "友讯中国规格页没有打开正好是DI-624+的规格列。中关村参数页和产品页标题正好是D-Link DI-624+，网络接口写WAN 口：RJ-45 x 1和LAN 口：RJ-45 x 4。电源功率栏写的是输出功率15dBm，这是射频输出，不是整机功耗，没有写入。加号没有去掉，没有并进DI-624、DI-624+A或DI-624S。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("WAN 口：RJ-45 x 1，LAN 口：RJ-45 x 4")], "中关村在线"),
    review("NET-11741", "DI-624+A", DL, "https://detail.zol.com.cn/64/63045/param.shtml",
           "友讯中国规格页没有打开正好是DI-624+A的规格列。中关村参数页标题正好是D-Link DI-624+A，网络接口写1个10/100Mbps WAN口和4个10/100Mbps LAN口。产品页标题相同，网络接口只写1个10/100Mbps WAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。加号和A没有去掉，没有并进DI-624、DI-624+或DI-624S。"),
    miss("NET-11742", "DI-624S", DL, "https://legacyfiles.us.dlink.com/DI-624S/REVA/DI-624S_DATASHEET_1.00_EN.PDF",
         "友讯中国规格页没有打开正好是DI-624S的规格列。官网彩页这次没有下载到可抽出正文的文件，检索摘要不能当结论。S没有去掉，没有并进DI-624、DI-624+或DI-624+A。" + MISS),
    exact("NET-11743", "DI-634M", DL, "https://legacyfiles.us.dlink.com/DI-634M/REVA/DI-634M_MANUAL_1.00_EN.PDF",
          "4个10/100以太网口，1个WAN口",
          "友讯手册标题正好是DI-634M。特点写Equipped with 4 10/100 Ethernet ports, 1 WAN port。无线速率不是网口。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。M没有去掉，没有并进相近型号。",
          [port("4 10/100 Ethernet ports, 1 WAN port")], "D-Link", "network/dlink-di-634m.pdf"),
    review("NET-11744", "DI-7001W", DL, "https://detail.zol.com.cn/360/359770/param.shtml",
           "友讯中国规格页没有打开正好是DI-7001W的规格列。中关村参数页标题正好是D-Link DI-7001W，网络接口写4-2个10/100Mbps WAN口和1-3个10/100Mbps LAN口。太平洋参数页产品型号正好是DI-7001W，广域网接口写2-4个10/100Mbps WAN口，局域网接口写4×10/100Mbps LAN口。两份三方文档同一栏口数对不上，整条待核，口数没有写入。USB不是固定口。没有并进DI-7002+或DI-7002W+。"),
    review("NET-11745", "DI-7002+", DL, CN + "DI-7002+",
           "友讯中国规格页标题正好是DI-7002+。Wan口写4/3/2/1（最大4WAN），Lan口写1/2/3/4 (最大4LAN)。口数是可变范围，不能写成固定口数，整条待核，口数没有写入。USB接口不支持。加号没有去掉，没有并进DI-7001W或DI-7002W+。"),
    review("NET-11746", "DI-7002W+", DL, "https://detail.zol.com.cn/router/s7682/cheap.html",
           "友讯中国规格页没有打开正好是DI-7002W+的规格列。中关村企业级路由器列表写出D-Link DI-7002W+，广域网接口1-4个，局域网接口1-4个。太平洋列表同样写出这一款和1-4个广域网接口、1-4个局域网接口。口数是可变范围，不能写成固定口数，整条待核，口数没有写入。没有打开这一款单独的参数页。W和加号没有去掉，没有并进DI-7001W或DI-7002+。"),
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
    if counts != {"待核": 26, "仍未找到": 8, "完全匹配": 12, "三方": 4}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 24:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47653:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47653).model != "DGS-1024T(绿色交换机)":
        raise RuntimeError("47653")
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
    if unmapped(db) != 5821:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47653, True):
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
    if new_ids != list(range(47654, 47670)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47654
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
    if unmapped(db) != 5805:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47669, True):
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
    if detail.cell(7268, 2).value != "NET-11673" or detail.cell(7268, 4).value != "DGS-1024TC" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 515 or pending.cell(515, 2).value != "NET-11665" or last_filled(third_sheet) != 699 or third_sheet.cell(699, 2).value != "NET-11672" or alias.max_row != 40 or last_filled(params) != 9737:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9737, 2).value != "NET-11672":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7268,)}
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
    if detail.cell(7268, 2).value != "NET-11673" or detail.cell(7269, 2).value != "NET-11674" or detail.cell(7318, 2).value != "NET-11746" or detail.cell(7319, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 541 or pending.cell(516, 2).value != "NET-11674" or pending.cell(541, 2).value != "NET-11746":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9761 or params.cell(9738, 2).value != "NET-11677" or params.cell(9761, 2).value != "NET-11743":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 703 or third_sheet.cell(700, 2).value != "NET-11706" or third_sheet.cell(703, 2).value != "NET-11740" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7318"
    params.auto_filter.ref = "A1:H9761"
    pending.auto_filter.ref = "A1:F541"
    third_sheet.auto_filter.ref = "A1:H703"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 12，系列级参数 0，三方 4，仍未找到 8，待核 26，并入别名 0。口数只抄标题正好是这一款的那一栏。CN、MP、加号、括号和整串没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 12, 0, 4, 8, 26, 0)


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

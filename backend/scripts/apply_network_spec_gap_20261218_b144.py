"""追加 NET-11241 到 NET-11324 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b144"
START = 7069
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47487))
    + [47488, 47489, 47490] + list(range(47491, 47508)) + list(range(47509, 47516))
    + list(range(47516, 47533))
    + list(range(47533, 47539)) + list(range(47540, 47557)) + [47558] + list(range(47560, 47563))
    + [47563, 47564, 47566, 47567]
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563)) + (47563, 47564, 47566, 47567)
SKIP = {
    "NET-11243": 44744, "NET-11244": 44745, "NET-11245": 44746, "NET-11247": 41886,
    "NET-11249": 42065, "NET-11250": 41997, "NET-11251": 42261, "NET-11255": 41686,
    "NET-11257": 42350, "NET-11258": 41674, "NET-11261": 42682, "NET-11263": 42520,
    "NET-11264": 42683, "NET-11271": 39198, "NET-11272": 39366, "NET-11281": 39994,
    "NET-11287": 41403, "NET-11289": 42070, "NET-11290": 42108, "NET-11293": 42071,
    "NET-11294": 42083, "NET-11295": 42173, "NET-11296": 42120, "NET-11297": 42023,
    "NET-11298": 42127, "NET-11299": 42133, "NET-11305": 41261, "NET-11316": 42792,
    "NET-11317": 42192, "NET-11318": 42251, "NET-11319": 42163, "NET-11320": 42213,
    "NET-11321": 42179, "NET-11322": 42788,
}
SKIP_RACK = {
    "NET-11243": 4.0, "NET-11244": 13.0, "NET-11245": 16.0,
    "NET-11255": 1.0, "NET-11257": 1.0, "NET-11258": 1.0,
    "NET-11271": 1.0, "NET-11272": 1.0, "NET-11281": 1.0,
    "NET-11305": 1.0, "NET-11322": 1.0,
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


SD = "信锐/SUNDRAY"
YS = "星纵/Yeastar"
XS = "讯时/XUNSHI"
ED = "讯舟科技/EDIMAX"
FT = "迅捷/FAST"
XT = "鑫腾达/XTD"
XM = "信马/XM"
ROWS = [
    miss("NET-11241", "WX6100E", H3, zol("WX6100E"),
         "新华三WX6100E附录和产品规格列出的是WX6103E、WX6108E和WX6112E，没有正好是WX6100E的规格列。E没有去掉，也没有抄已有规格的WX6103E、WX6108E或WX6112E。没有并进WX6103或WX7300。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11242", "WX6103", H3, "http://www.h3c.com/cn/d_201012/705225_30005_0.htm",
           "安装指导标题正好是WX6103。交换接口板叙述写24个10/100/1000Base-TX以太网电接口、4个SFP Combo接口和1或2个XFP接口，规格表接口数量写24+2。同一页口数对不上，整条待核，口数和功耗没有写入。主控板功耗是板卡功耗，不是整机功耗。Console、管理以太网口和USB不是固定口。Combo没有另算成额外固定口。没有抄已有规格的WX6103E。E没有补上。"),
    miss("NET-11246", "WX7300", H3, zol("WX7300"),
         "新华三WX7300系列安装手册列出的是WX7306和WX7310，不是整串WX7300。没有抄系列里某一款的口数。没有并进WX6100E或WX6103。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-11248", "X3至尊版", H3, "https://product.pconline.com.cn/wireless_router/h3c/1195514_detail.html",
          "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口",
          "太平洋参数页标题正好是H3C X3至尊版，型号格正好是X3至尊版，局域网接口1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口。页面写了WAN和LAN，按原文写入。2个USB3.0不是固定口。新华三X3用户手册写了仅X3至尊版支持无线场景模式，但手册规格列不是整串X3至尊版，没有抄已有规格的X3。至尊版三个字没有去掉。中关村检索没有打开这一款的参数页，京东打开是验证页。",
          [port("1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口")], "太平洋电脑网"),
    miss("NET-11252", "X86", XT, zol("X86"),
         "鑫腾达官网没有打开正好是X86的规格列。没有并进相近型号。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11253", "X329V1", XM, zol("X329V1"),
         "信马官网没有打开正好是X329V1的规格列。太平洋和中关村没有打开正好是X329V1的参数页。没有并进相近型号。京东打开是验证页。"),
    miss("NET-11254", "NAC-3800", SD, zol("NAC-3800"),
         "信锐官网和支持页没有打开正好是NAC-3800的规格列。没有并进NAC-6150、NAC-6350或NAC-7100，也没有抄已有规格的NAC-6100、NAC-6200或NAC-6300。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11256", "NAC-6150", SD, zol("NAC-6150"),
         "信锐官网和支持页没有打开正好是NAC-6150的规格列。没有并进NAC-3800、NAC-6350或NAC-7100，也没有抄已有规格的NAC-6100、NAC-6200或NAC-6300。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11259", "NAC-6350", SD, zol("NAC-6350"),
         "信锐官网和支持页没有打开正好是NAC-6350的规格列。没有并进NAC-3800、NAC-6150或NAC-7100，也没有抄已有规格的NAC-6100、NAC-6200或NAC-6300。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-11260", "NAC-7100", SD, "https://download.sundray.com.cn/upload/data/nac_7100.pdf",
          "5个千兆以太网口、4个千兆SFP光口，功耗<210",
          "信锐彩页型号格正好是NAC-7100，端口数量5个千兆以太网口、4个千兆SFP光口（2个拓展槽位，可扩展端口），功耗(W)<210。订货行同一型号自带5个千兆电口、4个千兆SFP光口。Manage口、Console口、USB口、VGA接口和拓展槽位不是固定口。外形尺寸430*500*89，页面没有写U或RU，没有补机架高度。没有并进NAC-3800、NAC-6150或NAC-6350，也没有抄已有规格的NAC-6100、NAC-6200或NAC-6300。",
          [port("5个千兆以太网口、4个千兆SFP光口"), power("功耗(W) <210")], "信锐", "network/sundray-nac-7100.pdf"),
    miss("NET-11262", "NAP-2600-S", SD, zol("NAP-2600-S"),
         "信锐官网打开的是NAP-2600，不是整串NAP-2600-S。S没有去掉，也没有抄NAP-2600的口数。没有并进NAP-3825，也没有抄已有规格的NAP-1700、NAP-2800或NAP-3720-X。中关村检索打开的是NAP-2600，不是整串NAP-2600-S。京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11265", "NAP-3825", SD, zol("NAP-3825"),
         "信锐官网打开的是NAP-3825-X(SR)、NAP-3825EA-X(SR)和NAP-3825P-X(SR)，不是整串NAP-3825。中关村检索打开的也是这三款，不是整串NAP-3825。没有抄这些后缀型号的口数。没有并进NAP-2600-S，也没有抄已有规格的NAP-1700、NAP-2800或NAP-3720-X。京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11266", "RS3300-52T-4F", SD, "https://download.sundray.com.cn/upload/data/RS3300-52T-4f.pdf",
           "彩页规格列正好是RS3300-52T-4F，48个10/100/1000Base-T加4个千兆SFP，整机最大功耗≤57W，尺寸440x280x44，重量≤3.9kg，工作温度0°C～45°C。安装手册同一型号口数一致，功耗小于60W，尺寸442 mm×43.6 mm×280 mm，重量3.90±0.1 kg，工作温度-5°C～50°C。两份官网文档同一栏功耗、尺寸、重量和温度对不上，整条待核，口数和功耗没有写入。页面没有写U或RU。没有并进RS3320-12M-PWR-LI、RS5300-28X-EI-24S、RS5300-28X-PWR-SI或RS5300-52T-4F。"),
    review("NET-11267", "RS3320-12M-PWR-LI", SD, "https://support.sundray.com.cn/productDocument/read?category_id=1970&product_id=20&version_id=1003",
           "安装手册型号正好是RS3320-12M-PWR-LI，固定端口8个10/100/1000M电口加4个SFP 1G，整机最大功耗150W。同一页RJ-45行写10/100/1000/2500Mbps自适应。同一页口速率对不上，整条待核，口数和功耗没有写入。PWR和LI没有去掉。没有并进其他RS型号。"),
    review("NET-11268", "RS5300-28X-EI-24S", SD, "https://support.sundray.com.cn/productDocument/read?category_id=2400&product_id=20&version_id=1007",
           "安装手册型号正好是RS5300-28X-EI-24S，16 Combo加8个千兆光口、4个千兆/万兆光口和2个QSFP，整机最大功耗120W，尺寸440×350×44，重量<6kg。中文彩页同一型号24个千兆SFP加16 Combo、4个万兆SFP+和2个20G QSFP+，功耗≤118W，重量≤6.5kg。英文彩页同一型号功耗≤70W，尺寸440mm×330mm×44mm。多份官网文档同一栏功耗、口数、重量和深度对不上，整条待核，口数和功耗没有写入。EI和24S没有去掉。Combo没有另算成额外固定口。没有并进其他RS型号。"),
    review("NET-11269", "RS5300-28X-PWR-SI", SD, "https://support.sundray.com.cn/productDocument/read?category_id=2399&product_id=20&version_id=1007",
           "安装手册型号正好是RS5300-28X-PWR-SI，24个千兆POE加4个10G SPF+，整机最大功耗≤370W，最大输出功率370W，尺寸440mm×330mm×44.5mm，重量≤5.35kg。中文彩页同一型号24个10/100/1000Base-T加4个万兆SFP+，整机最大功耗≤448W，最大POE 370W，尺寸440x330x44，重量≤4.9kg。两份官网文档同一栏功耗、尺寸和重量对不上，整条待核，口数和功耗没有写入。最大输出功率和最大POE是PoE输出，不是另一档整机功耗。PWR和SI没有去掉。没有并进其他RS型号。"),
    review("NET-11270", "RS5300-52T-4F", SD, "https://download.sundray.com.cn/caiye/iswitch/RS5300-4F.pdf",
           "彩页规格列正好是RS5300-52T-4F，48个10/100/1000Base-T加4个万兆SFP+，功耗≤45W，尺寸440x260x44。安装手册同一型号写4个千兆/万兆SFP+，功耗小于45W，尺寸442mm×43.6mm×260mm。两份官网文档同一栏口速率和尺寸对不上，小于号功耗和没有小于号的功耗也对不上，整条待核，口数和功耗没有写入。没有并进RS3300-52T-4F或其他RS型号。"),
    review("NET-11273", "SIC-5010-IPSIP", SD, "https://download.sundray.com.cn/upload/data/SUNDRAY-SIC-5010-IPSIP.pdf",
           "彩页型号格正好是SIC-5010-IPSIP，4个千兆以太网口，功耗<25w，输入电压100V～240V，工作温度-10℃～55℃，湿度5%～95%。安装手册前面板写出信锐SIC-5010-IPSIP，接口是CONSOLE、USB、MANAGE、ETH1、ETH2、ETH3。系列安装手册写输入电压110V~230V，温度0～45℃，湿度5～90％。两份官网文档同一栏电压、温度、湿度和口标注对不上，整条待核，口数和功耗没有写入。IPSIP没有改成IS。没有并进其他SIC型号。"),
    exact("NET-11274", "SIC-5020-IPSIP", SD, "https://download.sundray.com.cn/upload/data/SIC-5020-IPSIP.pdf",
          "6个千兆以太网口，功耗<25w",
          "信锐彩页型号格正好是SIC-5020-IPSIP，端口数量6个千兆以太网口，功耗<25w。Console口和USB口不是固定口。外形尺寸430*300*44.5，页面没有写U或RU，没有补机架高度。IPSIP没有改成IS。没有并进其他SIC型号。",
          [port("6个千兆以太网口"), power("功耗 <25w")], "信锐", "network/sundray-sic-5020-ipsip.pdf"),
    exact("NET-11275", "SIC-5030-IPSIP", SD, "https://download.sundray.com.cn/upload/data/SIC-5030-IPSIP.pdf",
          "6个千兆以太网口、4个千兆光口，功耗<210W",
          "信锐彩页型号格正好是SIC-5030-IPSIP，端口数量6个千兆以太网口、4个千兆光口，功耗<210W。Console口、USB口和VGA口不是固定口。外形尺寸430*600*89，页面没有写U或RU，没有补机架高度。IPSIP没有改成IS。没有并进其他SIC型号。",
          [port("6个千兆以太网口、4个千兆光口"), power("功耗 <210W")], "信锐", "network/sundray-sic-5030-ipsip.pdf"),
    exact("NET-11276", "SIC-5100-IS", SD, "https://download.sundray.com.cn/upload/data/SUNDRAY-SIC-5100-IS.pdf",
          "4个千兆以太网口，功耗<25w",
          "信锐彩页型号格正好是SIC-5100-IS，端口数量4个千兆以太网口，功耗<25w。Console口和USB口不是固定口。外形尺寸430*300*44.5，页面没有写U或RU，没有补机架高度。IS没有改成IPSIP。没有并进其他SIC型号。",
          [port("4个千兆以太网口"), power("功耗 <25w")], "信锐", "network/sundray-sic-5100-is.pdf"),
    exact("NET-11277", "SIC-5200-IS", SD, "https://download.sundray.com.cn/upload/data/SIC-5200-IS.pdf",
          "6个千兆以太网口，功耗<25w",
          "信锐彩页型号格正好是SIC-5200-IS，端口数量6个千兆以太网口，功耗<25w。Console口和USB口不是固定口。外形尺寸430*300*44.5，页面没有写U或RU，没有补机架高度。IS没有改成IPSIP。没有并进其他SIC型号。",
          [port("6个千兆以太网口"), power("功耗 <25w")], "信锐", "network/sundray-sic-5200-is.pdf"),
    exact("NET-11278", "SIC-5300-IS", SD, "https://download.sundray.com.cn/upload/data/SIC-5300-IS.pdf",
          "6个千兆以太网口、4个千兆SFP光口",
          "信锐彩页型号格正好是SIC-5300-IS，端口数量6个千兆以太网口、4个千兆SFP光口（2个拓展槽位，可扩展端口）。彩页没有写功耗，没有补功耗。Console口、USB口和拓展槽位不是固定口。外形尺寸430*600*89，页面没有写U或RU，没有补机架高度。概述里出现SIC-5100-IS，没有把5100的口数抄到5300。IS没有改成IPSIP。没有并进其他SIC型号。",
          [port("6个千兆以太网口、4个千兆SFP光口")], "信锐", "network/sundray-sic-5300-is.pdf"),
    exact("NET-11279", "SIC-5400-IS", SD, "https://download.sundray.com.cn/upload/data/SIC-5400-IS.pdf",
          "2个万兆SFP+光口，8个千兆以太网口",
          "信锐彩页型号格正好是SIC-5400-IS，端口数量2个万兆SFP+光口，8个千兆以太网口（有1个额外扩展槽）。彩页没有写功耗，没有补功耗。Console口、USB口和扩展槽不是固定口。外形尺寸430*600*89，页面没有写U或RU，没有补机架高度。概述里出现SIC-5100-IS，没有把5100的口数抄到5400。IS没有改成IPSIP。没有并进其他SIC型号。",
          [port("2个万兆SFP+光口，8个千兆以太网口")], "信锐", "network/sundray-sic-5400-is.pdf"),
    exact("NET-11280", "SW-5008", SD, "http://download.sundray.com.cn/upload/data/2016072621035547.pdf",
          "8个10/100M/1000M电口",
          "信锐规格书项目格正好是SW-5008，固定端口8个10/100M/1000M电口(8个POE口)。整机最高POE输出功率124W和单端口最高输出功率30W是PoE输出，不是整机功耗，没有写入功耗。外观尺寸294（L)*180(W)*44(H)mm，页面没有写U或RU，没有补机架高度。没有抄已有规格的SW-5024。",
          [port("8个10/100M/1000M电口(8个POE口）")], "信锐", "network/sundray-sw-5008.pdf"),
    review("NET-11282", "XMG-3200", SD, "https://support.sundray.com.cn/productDocument/read?category_id=1921&product_id=8&version_id=1009",
           "安装手册标题正好是XMG-3200，写了5个千兆端口指示灯，以及WAN和LAN指示灯。同一页先写内置电源，后又写电源口是12 V DC直流电源并配备电源适配器。同一页后面又抄了XAP文字，写LAN是XAP唯一的以太网口。同一页电源和口数文字对不上，整条待核，口数和功耗没有写入。没有并进XS3200。"),
    miss("NET-11283", "XS3200", SD, zol("XS3200"),
         "信锐官网打开的是XS3200-52X-SI和XS3200-28P-PWR-LI，不是整串XS3200。没有抄这些后缀型号的口数。没有并进XMG-3200。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11284", "PABX P570", YS, zol("PABX P570"),
         "星纵官网打开的是P570，不是库内整串PABX P570。空格没有去掉，也没有抄成P570。没有并进PBX System P570。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11285", "PBX System P570", YS, zol("PBX System P570"),
         "星纵官网打开的是P570，不是库内整串PBX System P570。空格没有去掉，也没有抄成P570。没有并进PABX P570。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11286", "VoiceGateway TE200", YS, zol("VoiceGateway TE200"),
         "星纵官网打开的是TE200，不是库内整串VoiceGateway TE200。整串没有拆开，也没有抄成TE200。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    review("NET-11288", "OM50G", XS, "https://en.newrocktech.com/uploadfiles/2026/10/20261022055951298.pdf",
           "讯时产品页和2026年规格书型号正好是OM50G，规格书写功耗18 W，尺寸41×286×161 mm，最大IP分机128、最大IP中继140。2022年规格书同一型号最大IP分机50、最大IP中继62。管理手册写Two 100 Gigabit Ethernet switching ports，速率原文不能用。两份官网文档同一栏分机数和中继数对不上，整条待核，口数和功耗没有写入。页面没有写U或RU。没有并进相近型号。"),
    exact("NET-11291", "3G-6200n", ED, "https://www.edimax.com/edimax/merchandise/merchandise_detail/data/edimax/global/home_legacy_wireless_routers/3g-6200n/",
          "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "讯舟官网标题正好是3G-6200n，1 x 10/100Mbps UTP port for WAN，4 x 10/100Mbps UTP port for LAN。USB不是固定口。电源适配器DC 12V不是整机功耗，没有写入功耗。页面没有写U或RU，没有补机架高度。没有并进3G-6210n，也没有抄已有规格的3G-6218n。",
          [port("1 x 10/100Mbps UTP port for WAN，4 x 10/100Mbps UTP port for LAN")], "EDIMAX"),
    exact("NET-11292", "3G-6210n", ED, "https://www.edimax.com/edimax/merchandise/merchandise_detail/data/edimax/global/home_legacy_wireless_routers/3g-6210n/",
          "1个10/100Mbps以太网口，供WAN或LAN使用",
          "讯舟官网标题正好是3G-6210n，1 x 10/100Mbps Ethernet port for WAN or LAN connection。页面没有把这个口标成单独的WAN和LAN，按原文写入。USB和Mini USB不是固定口。页面没有写U或RU，没有补机架高度。没有并进3G-6200n，也没有抄已有规格的3G-6218n。",
          [port("1 x 10/100Mbps Ethernet port for WAN or LAN connection")], "EDIMAX"),
    exact("NET-11300", "BR-6504n", ED, "https://www.edimax.com/edimax/merchandise/merchandise_detail/data/edimax/global/home_legacy_wireless_routers/br-6504n/",
          "1WAN + 4LAN 10/100Mbps",
          "讯舟官网标题正好是BR-6504n，1WAN + 4LAN 10/100Mbps UTP Ports。页面写了WAN和LAN，按原文写入。电源适配器DC12V 1A不是整机功耗，没有写入功耗。页面没有写U或RU，没有补机架高度。小写n没有改成N。没有并进BR-6574N，也没有抄已有规格的BR-6204Wg、BR-6204WLg、BR-6225HPn、BR-6315SRg、BR-6324nL或BR-6424n。",
          [port("1WAN + 4LAN 10/100Mbps UTP Ports")], "EDIMAX"),
    review("NET-11301", "BR-6574N", ED, "https://product.pconline.com.cn/wireless_router/edimax/269909_detail.html",
           "讯舟官网标题是BR-6574n，小写n，不是库内整串BR-6574N，没有从官网写入。太平洋参数页型号格正好是BR-6574N，广域网接口1×10/100/1000Mbps WAN口，局域网接口写成4×10/100Mbps LAN口和4×10/100/1000Mbps LAN口。同一页局域网速率对不上，整条待核，口数没有写入。大写N没有改成小写n。没有并进BR-6504n。"),
    third("NET-11302", "ES-3116RE+", ED, "https://detail.zol.com.cn/56/55315/param.shtml",
          "端口数量16，接口介质10/100Base-TX",
          "中关村参数页标题正好是EDIMAX ES-3116RE+，端口数量16，接口介质10/100Base-TX，传输速率10Mbps/100Mbps。端口描述暂无数据，按参数页写出的端口数量和接口介质写入。扩展模块1不是固定口。电源功率暂无数据，没有补功耗。产品尺寸170×445×45，页面没有写U或RU，没有补机架高度。加号没有去掉。没有并进其他ES型号，也没有抄已有规格的ES-3124RL。讯舟官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 16，接口介质 10/100Base-TX")], "中关村在线"),
    third("NET-11303", "ES-3124RE+", ED, "https://detail.zol.com.cn/56/55309/param.shtml",
          "端口数量24，接口介质10/100Base-TX",
          "中关村参数页标题正好是EDIMAX ES-3124RE+，端口数量24，接口介质10/100Base-TX，传输速率10Mbps/100Mbps。端口描述暂无数据，按参数页写出的端口数量和接口介质写入。扩展模块2不是固定口。电源功率暂无数据，没有补功耗。产品尺寸170×440×44，页面没有写U或RU，没有补机架高度。加号没有去掉。没有并进其他ES型号，也没有抄已有规格的ES-3124RL。讯舟官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 24，接口介质 10/100Base-TX")], "中关村在线"),
    third("NET-11304", "ES-3124REM", ED, "https://detail.zol.com.cn/56/55311/param.shtml",
          "端口数量24，接口介质10/100Base-TX，100Base-FX",
          "中关村参数页标题正好是EDIMAX ES-3124REM，端口数量24，接口介质10/100Base-TX，100Base-FX，传输速率10Mbps/100Mbps。端口描述暂无数据，没有把24口拆成电口和光口。扩展模块2不是固定口。电源功率暂无数据，没有补功耗。产品尺寸440×170×40，页面没有写U或RU，没有补机架高度。没有并进其他ES型号，也没有抄已有规格的ES-3124RL。讯舟官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 24，接口介质 10/100Base-TX，100Base-FX")], "中关村在线"),
    third("NET-11306", "ES-3132RL", ED, "https://detail.zol.com.cn/69/68932/param.shtml",
          "端口数量32，接口介质10/100Base-TX",
          "中关村参数页标题正好是EDIMAX ES-3132RL，端口数量32，接口介质10/100Base-TX，传输速率10Mbps/100Mbps。端口描述暂无数据，按参数页写出的端口数量和接口介质写入。电源功率暂无数据，没有补功耗。产品尺寸120*445*45，页面没有写U或RU，没有补机架高度。没有并进其他ES型号，也没有抄已有规格的ES-3124RL。讯舟官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 32，接口介质 10/100Base-TX")], "中关村在线"),
    third("NET-11307", "ES-5224R+", ED, "https://detail.zol.com.cn/56/55325/param.shtml",
          "端口数量26，接口介质10/100Base-T,1000Base-TX",
          "中关村参数页标题正好是EDIMAX ES-5224R+，端口数量26，接口介质10/100Base-T,1000Base-TX，传输速率10Mbps/100Mbps/1000Mbps。端口描述暂无数据，没有把26口拆开。电源功率暂无数据，没有补功耗。产品尺寸170×440×44，页面没有写U或RU，没有补机架高度。加号没有去掉。没有并进其他ES型号。讯舟官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 26，接口介质 10/100Base-T,1000Base-TX")], "中关村在线"),
    third("NET-11308", "ES-5224REM", ED, "https://detail.zol.com.cn/56/55305/param.shtml",
          "端口数量26，接口介质10/100Base-TX,1000Base-FX",
          "中关村参数页标题正好是EDIMAX ES-5224REM，端口数量26，接口介质10/100Base-TX,1000Base-FX，传输速率10Mbps/100Mbps/1000Mbps。端口描述暂无数据，没有把26口拆开。电源功率暂无数据，没有补功耗。产品尺寸440×170×44，页面没有写U或RU，没有补机架高度。没有并进其他ES型号。讯舟官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 26，接口介质 10/100Base-TX,1000Base-FX")], "中关村在线"),
    third("NET-11309", "ES-5224RFM", ED, "https://detail.zol.com.cn/56/55322/param.shtml",
          "端口数量26，接口介质10/100Base-TX，1000Base-TX/FX",
          "中关村参数页标题正好是EDIMAX ES-5224RFM，端口数量26，接口介质10/100Base-TX，1000Base-TX/FX，传输速率10Mbps/100Mbps/1000Mbps。端口描述暂无数据，没有把26口拆开。电源功率暂无数据，没有补功耗。产品尺寸440×170×44，页面没有写U或RU，没有补机架高度。没有并进其他ES型号。讯舟官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 26，接口介质 10/100Base-TX，1000Base-TX/FX")], "中关村在线"),
    third("NET-11310", "ES-5224RM", ED, "https://detail.zol.com.cn/56/55308/param.shtml",
          "端口数量24，接口介质10/100Base-TX，10/100/1000Base-T",
          "中关村参数页标题正好是EDIMAX ES-5224RM，端口数量24，接口介质10/100Base-TX，10/100/1000Base-T，传输速率10Mbps/100Mbps/1000Mbps。端口描述暂无数据，没有把24口拆开。扩展模块2不是固定口。电源功率暂无数据，没有补功耗。产品尺寸440×170×44，页面没有写U或RU，没有补机架高度。讯舟官网标题是ES-5224RM+，不是库内整串ES-5224RM，没有从官网写入，也没有补上加号。没有并进其他ES型号。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 24，接口介质 10/100Base-TX，10/100/1000Base-T")], "中关村在线"),
    third("NET-11311", "ES-5800R+", ED, "https://detail.zol.com.cn/56/55320/param.shtml",
          "端口数量8，接口介质10/100B/1000ase-T",
          "中关村参数页标题正好是EDIMAX ES-5800R+，端口数量8，接口介质10/100B/1000ase-T，传输速率10Mbps/100Mbps/1000Mbps。端口描述暂无数据，接口介质按参数页原文写入，没有改写。电源功率暂无数据，没有补功耗。产品尺寸170×440×44，页面没有写U或RU，没有补机架高度。加号没有去掉。没有并进ES-5800S。讯舟官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 8，接口介质 10/100B/1000ase-T")], "中关村在线"),
    third("NET-11312", "ES-5800S", ED, "https://detail.zol.com.cn/56/55294/param.shtml",
          "端口数量8，接口介质10/100B/1000ase-T",
          "中关村参数页标题正好是EDIMAX ES-5800S，端口数量8，接口介质10/100B/1000ase-T，传输速率10Mbps/100Mbps/1000Mbps。端口描述暂无数据，接口介质按参数页原文写入，没有改写。电源功率暂无数据，没有补功耗。产品尺寸100×187×30，页面没有写U或RU，没有补机架高度。没有并进ES-5800R+。讯舟官网没有打开这一款。京东打开是验证页，太平洋检索没有打开这一款的参数页。",
          [port("端口数量 8，接口介质 10/100B/1000ase-T")], "中关村在线"),
    miss("NET-11313", "COMCF-E3", FT, zol("COMCF-E3"),
         "迅捷官网检索没有打开正好是COMCF-E3的规格列。中关村打开的是COMFAST CF-E3，不是库内整串COMCF-E3，没有去掉COM，也没有抄CF-E3的口数。没有并进COMCF-E7或COMCF-WR610N。京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11314", "COMCF-E7", FT, zol("COMCF-E7"),
         "迅捷官网检索没有打开正好是COMCF-E7的规格列。中关村打开的是COMFAST CF-E7，不是库内整串COMCF-E7，没有去掉COM，也没有抄CF-E7的口数。没有并进COMCF-E3或COMCF-WR610N。京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-11315", "COMCF-WR610N", FT, zol("COMCF-WR610N"),
         "迅捷官网检索没有打开正好是COMCF-WR610N的规格列。中关村打开的是COMFAST CF-WR610N，不是库内整串COMCF-WR610N，没有去掉COM，也没有抄CF-WR610N的口数。没有并进COMCF-E3或COMCF-E7。京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-11323", "FAC2100R", FT, "https://www.fastcom.com.cn/product-specs-161.html",
          "WAN口1个10/100M，LAN口3个10/100M",
          "迅捷规格页标题正好是FAC2100R，WAN口1个10/100M自适应RJ45口，LAN口3个10/100M自适应RJ45口。页面写了WAN和LAN，按原文写入。宣传页同一型号写5G 1733Mbps，与规格页无线速率一致。页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度。千兆版没有补上。没有并进FAC2600R，也没有抄已有规格的FAC100、FAC1200R、FAC1200R千兆版、FAC1206R千兆版、FAC1208R千兆版、FAC1900R或FAC200。",
          [port("WAN口 1个10/100M自适应RJ45口，LAN口 3个10/100M自适应RJ45口")], "FAST"),
    review("NET-11324", "FAC2600R", FT, "https://www.fastcom.com.cn/product-specs-160.html",
           "迅捷规格页标题正好是FAC2600R，WAN口1个10/100/1000M自适应RJ45口，LAN口3个10/100/1000M自适应RJ45口，5G 1732Mbps。宣传页同一型号写5G 1733Mbps。两份官网文档同一栏5G速率对不上，整条待核，口数没有写入。千兆版没有补上。没有并进FAC2100R，也没有抄已有规格的FAC100、FAC1200R、FAC1200R千兆版、FAC1206R千兆版、FAC1208R千兆版、FAC1900R或FAC200。"),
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
    if counts != {"完全匹配": 12, "三方": 11, "仍未找到": 16, "待核": 11}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 28:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47567:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47567).model != "WX3024E":
        raise RuntimeError("47567")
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
    if unmapped(db) != 5903:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47567, True):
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
    if new_ids != list(range(47568, 47591)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47568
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
    if unmapped(db) != 5880:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47590, True):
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
    if detail.cell(7068, 2).value != "NET-11240" or detail.cell(7068, 4).value != "WX6000" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 442 or pending.cell(442, 2).value != "NET-11172" or last_filled(third_sheet) != 673 or third_sheet.cell(673, 2).value != "NET-11168" or alias.max_row != 40 or last_filled(params) != 9608:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9608, 2).value != "NET-11211":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7068,)}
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
    if detail.cell(7068, 2).value != "NET-11240" or detail.cell(7069, 2).value != "NET-11241" or detail.cell(7118, 2).value != "NET-11324" or detail.cell(7119, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 453 or pending.cell(443, 2).value != "NET-11242" or pending.cell(453, 2).value != "NET-11324":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9636 or params.cell(9609, 2).value != "NET-11248" or params.cell(9636, 2).value != "NET-11323":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 684 or third_sheet.cell(674, 2).value != "NET-11248" or third_sheet.cell(684, 2).value != "NET-11312" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7118"
    params.auto_filter.ref = "A1:H9636"
    pending.auto_filter.ref = "A1:F453"
    third_sheet.auto_filter.ref = "A1:H684"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 12，系列级参数 0，三方 11，仍未找到 16，待核 11，并入别名 0。口数只抄标题正好是这一款的那一栏。E、至尊版、S、EI、PWR、SI、LI、24S、IPSIP、IS、加号、空格和大小写 n、N 没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 12, 0, 11, 16, 11, 0)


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

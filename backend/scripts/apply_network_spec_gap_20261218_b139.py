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
BATCH = "网络规格补采20261218-b139"
START = 6819
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47486))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385]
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47486))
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


ER = "https://www.h3c.com/cn/d_200804/604536_30005_0.htm"
STOP = "https://www.h3c.com/cn/d_201909/1223392_30005_0.htm"
S1016 = "http://www.h3c.com/cn/d_201806/1088829_30005_0.htm"
S1024 = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1000/S1024/"
S1224E = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1224E/"
S1224R = "https://www.h3c.com/cn/Service/Document_Software/Software_Download/SMB/Catalog/Mini/Mini_Switches/H3C_S1224R/"
S1500E = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1600_1500/S1500E/"
S2600 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S2600_S2100/S2600/"
S5024 = "https://www.h3c.com/cn/d_201812/1136385_30005_0.htm"
S5028 = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/"
S5048 = "https://www.h3c.com/cn/d_201812/1136385_30005_0.htm"
WAP = "https://www.h3c.com/cn/Partner/Business___SMB_Area/Service/Doc_Center/Wlan/"
S1500L = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1600_1500/S1500L/"
S1008A = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1000/S1008A/"
S1008AV = "http://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/Catalog/S1000/S1008A-V/Installation/Quick_Start/S1008A-V_QS(1.03)/"
S1026T = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1000/S1026T/"
S1048 = "http://www.h3c.com/cn/d_201806/1088833_30005_0.htm"
S1050T = "http://www.h3c.com/cn/d_201806/1088833_30005_0.htm"
S1208 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1208/"
S1324 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1324/"
S1324F = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1324F/"
S1216 = "https://www.h3c.com/cn/d_201808/1105494_30005_0.htm"
S1526 = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/"
S1550 = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/"
S1550E = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/"
S5016 = "https://www.h3c.com/cn/d_202005/1293247_30005_0.htm"
SOHO = "http://www.h3c.com/cn/Partner/Business___SMB_Area/Products_Introduction/SOHO/"
SR6603A = "http://www.h3c.com/cn/d_201707/1011771_30005_0.htm"
SR6605A = "http://www.h3c.com/cn/d_201707/1011780_30005_0.htm"
SR6600P = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Routers/Products/Wan_Router/SR/SR6600/"
ROWS = [
    miss("NET-10848", "SMB-ER3100-CN", ER,
         "用户手册规格行是ER3100，不是整串SMB-ER3100-CN。SMB前缀和CN没有去掉，也没有把已有规格的ER3100口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10849", "SMB-ER3200-CN", ER,
         "用户手册规格行是ER3200，不是整串SMB-ER3200-CN。SMB前缀和CN没有去掉，也没有把已有规格的ER3200口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10850", "SMBMS4008", STOP,
         "停售公告写的是MS4008-PWR和MS4008V2-PWR，不是整串SMBMS4008。SMB前缀没有去掉，也没有并进MS4008。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10851", "SMB-S1016", S1016,
         "快速入门规格表头是S1016，不是整串SMB-S1016。SMB前缀和连字符没有去掉，也没有把已有规格的S1016口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10852", "SMB-S1016R", S1016,
         "快速入门规格表头是S1016R，不是整串SMB-S1016R。SMB前缀和连字符没有去掉，也没有把已有规格的S1016R口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10853", "SMB-S1024", S1024,
         "产品规格栏是S1024，不是整串SMB-S1024。SMB前缀和连字符没有去掉，也没有把已有规格的S1024口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10854", "SMB-S1024R", S1016,
         "快速入门规格表头是S1024R，不是整串SMB-S1024R。SMB前缀和连字符没有去掉，也没有把已有规格的S1024R口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10855", "SMB-S1224E", S1224E,
         "产品规格栏是S1224E，不是整串SMB-S1224E。SMB前缀和连字符没有去掉，也没有把已有规格的S1224E口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10856", "SMB-S1224RV2", S1224R,
         "软件下载页是S1224R，不是整串SMB-S1224RV2。SMB前缀、连字符和V2没有去掉，也没有并进SMBS1224RV2EI或S1224R。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10857", "SMBS1224RV2EI", S1224R,
         "官网型号是S1224R，不是整串SMBS1224RV2EI。SMB前缀、V2和EI没有去掉，也没有并进SMB-S1224RV2。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10858", "SMB-S1324", S1324,
         "产品规格栏是S1324，不是整串SMB-S1324。SMB前缀和连字符没有去掉，也没有把仍待核的S1324口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10859", "SMB-S1324F", S1324F,
         "产品规格栏是S1324F，不是整串SMB-S1324F。SMB前缀、连字符和F没有去掉，也没有把仍待核的S1324F口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10860", "SMB-S1516E", S1500E,
         "产品规格表头是S1516E／S1516E-AC60，不是整串SMB-S1516E。SMB前缀和连字符没有去掉，也没有把已有规格的S1516E口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10861", "SMB-S1524E", S1500E,
         "产品规格表头是S1524E，不是整串SMB-S1524E。SMB前缀和连字符没有去掉，也没有把仍待核的S1524E口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10862", "SMBS2626HPWR", S2600,
         "产品规格表头是S2626-HPWR，不是整串SMBS2626HPWR。SMB前缀和连字符没有去掉，也没有把仍待核的S2626-HPWR口数抄过来。soho手册是对比页，没有采用。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10863", "SMBS5024PV2EI", S5024,
         "已有规格的型号是S5024PV2-EI，不是整串SMBS5024PV2EI。SMB前缀和连字符没有去掉，也没有把S5024PV2-EI的口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10864", "SMBS5024PV2EIPWR", S5024,
         "已有规格的型号是S5024PV2-EI-PWR，不是整串SMBS5024PV2EIPWR。SMB前缀、连字符和PWR没有去掉，也没有把S5024PV2-EI-PWR的口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10865", "SMBS-5028", S5028,
         "文档中心列出S5028，不是整串SMBS-5028。SMB前缀和连字符没有去掉，也没有并进S5028。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10866", "SMBS5048PV2EI", S5048,
         "已有规格的型号是S5048PV2-EI，不是整串SMBS5048PV2EI。SMB前缀和连字符没有去掉，也没有把S5048PV2-EI的口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10867", "SMBS5048PV2EIHPWR", S5048,
         "仍待核的型号是S5048PV2-EI-HPWR，不是整串SMBS5048PV2EIHPWR。SMB前缀、连字符和HPWR没有去掉，也没有把S5048PV2-EI-HPWR的口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-10868", "SMB-WAP602N", "https://detail.zol.com.cn/1165/1164354/param.shtml",
          "2个10/100Mbps自协商以太网口",
          "中关村参数页标题正好是H3C SMB-WAP602N。网络接口是2个10/100Mbps自协商以太网口。电话接口不是以太网口。页面没有标WAN或LAN，没有自行拆分。电源功率小于8W没有当成整机功耗。39.7mm没有写成U。官网文档中心写的是H3C WAP602n，没有抄那一页。太平洋标题是H3C WAP 602N，中间有空格，没有并进。京东打开是验证页。",
          [port("2个10/100Mbps自协商以太网口")],
          "中关村在线"),
    miss("NET-10869", "SOHO S1516L-CN", S1500L,
         "产品规格表头是S1516L，不是整串SOHO S1516L-CN。SOHO前缀、空格和CN没有去掉，也没有把已有规格的S1516L口数和1.0机架高度抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-10870", "SOHO-S1008A-CN", "https://detail.zol.com.cn/1396/1395011/param.shtml",
          "8个10/100Mbps自适应以太网端口",
          "中关村参数页标题正好是H3C SOHO-S1008A-CN。端口数量8个，端口描述是8个10/100Mbps自适应以太网端口。太平洋参数页标题也是H3C SOHO-S1008A-CN，接口数目8口，接口类型10/100Mbps自适应以太网端口，口数对得上。电源功率4.5W没有当成整机功耗。34mm没有写成U。官网产品规格栏是S1008A，没有抄那一栏，也没有并进SOHOS1008AV。京东打开是验证页。",
          [port("8个10/100Mbps自适应以太网端口")],
          "中关村在线"),
    miss("NET-10871", "SOHOS1008AV", S1008AV,
         "快速入门写的是S1008A-V，不是整串SOHOS1008AV。SOHO前缀和连字符没有去掉，也没有并进SOHO-S1008A-CN。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10872", "SOHOS1016CN", S1016,
         "快速入门规格表头是S1016，不是整串SOHOS1016CN。SOHO前缀和CN没有去掉，也没有把已有规格的S1016口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10873", "SOHOS1016RCN", S1016,
         "快速入门规格表头是S1016R，不是整串SOHOS1016RCN。SOHO前缀和CN没有去掉，也没有把已有规格的S1016R口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10874", "SOHOS1024CN", S1024,
         "产品规格栏是S1024，不是整串SOHOS1024CN。SOHO前缀和CN没有去掉，也没有把已有规格的S1024口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10875", "SOHOS1024RCN", S1016,
         "快速入门规格表头是S1024R，不是整串SOHOS1024RCN。SOHO前缀和CN没有去掉，也没有把已有规格的S1024R口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10876", "SOHOS1026TCN", S1026T,
         "已有规格的型号是S1026T，不是整串SOHOS1026TCN。SOHO前缀和CN没有去掉，也没有把S1026T的口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    third("NET-10877", "SOHO-S1048-CN", "https://product.pconline.com.cn/switch/h3c/228504_detail.html",
          "48口，10/100Mbps",
          "太平洋参数页标题正好是H3C SOHO-S1048-CN，产品型号是SOHO-S1048-CN。接口数目48口，接口类型10/100Mbps，前面板48个端口，口数对得上。最大功率24W。44mm没有写成U。官网快速入门型号是S1048，没有抄那一栏。中关村打开的是H3C S1048，没有并进。京东打开是验证页。",
          [port("48口，10/100Mbps"), power("最大功率24W")],
          "太平洋"),
    review("NET-10878", "SOHO-S1050T-CN", "https://product.pconline.com.cn/switch/h3c/228506_detail.html",
           "太平洋参数页标题正好是H3C SOHO-S1050T-CN，产品型号是SOHO-S1050T-CN。接口数目52个，接口类型写了可选千兆SFP。前面板写48个端口和2个上行千兆端口。52和50对不上，整条待核，口数和功耗没有写入。官网快速入门型号是S1050T，没有抄那一栏，也没有并进SOHOS1050TECN。中关村检索没有打开这一款的参数页，京东打开是验证页。"),
    miss("NET-10879", "SOHOS1050TECN", S1050T,
         "仍待核的型号是S1050T-E，不是整串SOHOS1050TECN。SOHO前缀、连字符和CN没有去掉，也没有把S1050T-E的口数抄过来，更没有并进SOHO-S1050T-CN。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10880", "SOHOS1208CN", S1208,
         "仍未写入的型号是S1208，不是整串SOHOS1208CN。SOHO前缀和CN没有去掉，也没有把S1208的口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10881", "SOHOS1216CN", S1216,
         "快速入门规格行是S1216，不是整串SOHOS1216CN。SOHO前缀和CN没有去掉，也没有把已有规格的S1216口数和1.0机架高度抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10882", "SOHOS1224CN", S1216,
         "快速入门规格行是S1224，不是整串SOHOS1224CN。SOHO前缀和CN没有去掉，也没有把已有规格的S1224口数和1.0机架高度抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10883", "SOHOS1224RCN", S1216,
         "快速入门规格行是S1224R，不是整串SOHOS1224RCN。SOHO前缀和CN没有去掉，也没有把已有规格的S1224R口数和1.0机架高度抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10884", "SOHO-S1508L", S1500L,
         "产品规格表头是S1508L，不是整串SOHO-S1508L。SOHO前缀和连字符没有去掉，也没有把已有规格的S1508L口数和1.0机架高度抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10885", "SOHO-S1516E-AC60", S1500E,
         "产品规格表头是S1516E／S1516E-AC60，不是整串SOHO-S1516E-AC60。SOHO前缀和连字符没有去掉，也没有并进SOHOS1516ECN。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10886", "SOHOS1516ECN", S1500E,
         "产品规格表头是S1516E，不是整串SOHOS1516ECN。SOHO前缀和CN没有去掉，也没有把已有规格的S1516E口数抄过来，更没有并进SOHO-S1516E-AC60。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10887", "SOHOS1526CN", S1526,
         "已有规格的型号是S1526，不是整串SOHOS1526CN。SOHO前缀和CN没有去掉，也没有把S1526的口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10888", "SOHO-S1550-CN", S1550,
         "仍待核的型号是S1550，不是整串SOHO-S1550-CN。SOHO前缀、连字符和CN没有去掉，也没有把S1550的口数抄过来，更没有并进SOHOS1550ECN。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10889", "SOHOS1550ECN", S1550E,
         "已有规格的型号是S1550E，不是整串SOHOS1550ECN。SOHO前缀和CN没有去掉，也没有把S1550E的口数抄过来，更没有并进SOHO-S1550-CN。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10890", "SOHOS5016PCN", S5016,
         "停服公告写的是S5016P-CN，不是整串SOHOS5016PCN。SOHO前缀和连字符没有去掉，也没有把S5016P的口数抄过来。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10891", "SOHO-SWITCH-AC-01", SOHO,
         "SOHO产品页列出的是具体交换机系列，不是整串SOHO-SWITCH-AC-01。没有从订货编码猜口数，也没有并进SOHO-SWITCH-CA-01或SOHO-SWITCH-FL-01。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10892", "SOHO-SWITCH-CA-01", SOHO,
         "SOHO产品页列出的是具体交换机系列，不是整串SOHO-SWITCH-CA-01。没有从订货编码猜口数，也没有并进SOHO-SWITCH-AC-01或SOHO-SWITCH-FL-01。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    miss("NET-10893", "SOHO-SWITCH-FL-01", SOHO,
         "SOHO产品页列出的是具体交换机系列，不是整串SOHO-SWITCH-FL-01。没有从订货编码猜口数，也没有并进SOHO-SWITCH-AC-01或SOHO-SWITCH-CA-01。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"),
    exact("NET-10894", "SR6603-F", SR6603A, "5RU",
          "安装指导附录标题正好是SR6603-F，高度220mm（5RU），满配重量39kg。安装正文同一型号高度也是220mm（5RU），工作温度0℃～45℃。业务口在单板上，槽位、Console、管理口和USB不是固定口。单板功耗和电源输出没有当成整机功耗。机架高度只写入规格正文，没有改rack_units。没有并进SR6604、SR6605-F或SR6608，也没有抄已有规格的SR6602-I或SR6602-IE。",
          [tall("5RU")]),
    review("NET-10895", "SR6604", SR6600P,
           "产品规格表头正好是SR6604，外形尺寸436mm×480mm×220mm（5U），工作温度-25~60℃。硬件描述同一型号高度220mm（5RU），深480mm，满配38Kg。安装指导工作温度0°C～45°C，工作湿度10%RH～95%RH。英文产品页工作温度0°C to 45°C，工作湿度5 to 95%。温度和湿度对不上，整条待核，机架高度没有写入。槽位不是固定口。没有并进SR6603-F、SR6605-F或SR6608。"),
    exact("NET-10896", "SR6605-F", SR6605A, "7RU",
          "安装指导附录标题正好是SR6605-F，高度308mm（7RU），满配重量51kg。安装正文同一型号高度也是308mm（7RU），工作温度0℃～45℃。业务口在单板上，槽位、Console、管理口和USB不是固定口。单板功耗和电源输出没有当成整机功耗。机架高度只写入规格正文，没有改rack_units。没有并进SR6603-F、SR6604或SR6608，也没有抄已有规格的SR6602-I或SR6602-IE。",
          [tall("7RU")]),
    review("NET-10897", "SR6608", SR6600P,
           "产品规格表头正好是SR6608，外形尺寸436mm×480mm×308mm（7U），工作温度-25~60℃。硬件描述同一型号高度308mm（7RU），深476mm，满配50Kg。安装指导机箱本体深480mm，工作温度0°C～45°C，工作湿度10%RH～95%RH。英文产品页工作湿度5 to 95%。深度、温度和湿度对不上，整条待核，机架高度没有写入。槽位不是固定口。没有并进SR6603-F、SR6604或SR6605-F。"),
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
    if counts != {"仍未找到": 42, "完全匹配": 2, "三方": 3, "待核": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 6:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47485:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47485).model != "L1030":
        raise RuntimeError("47485")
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
    if unmapped(db) != 5979:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47485, True):
        raise RuntimeError(sequence)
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
    if new_ids != [47486, 47487, 47488, 47489, 47490]:
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47486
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
    if unmapped(db) != 5974:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47490, True):
        raise RuntimeError("sequence")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(6818, 2).value != "NET-10847" or detail.cell(6818, 4).value != "SMB2652" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(399, 2).value != "NET-10836" or pending.max_row != 399 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9490:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9490, 2).value != "NET-10817":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6221, 6818)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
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
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(6818, 2).value != "NET-10847" or detail.cell(6819, 2).value != "NET-10848" or detail.cell(6868, 2).value != "NET-10897" or detail.cell(6869, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 402 or pending.cell(400, 2).value != "NET-10878" or pending.cell(401, 2).value != "NET-10895" or pending.cell(402, 2).value != "NET-10897":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9496 or params.cell(9491, 2).value != "NET-10868" or params.cell(9493, 2).value != "NET-10877" or params.cell(9495, 2).value != "NET-10894" or params.cell(9496, 2).value != "NET-10896":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 648 or third_sheet.cell(646, 2).value != "NET-10868" or third_sheet.cell(647, 2).value != "NET-10870" or third_sheet.cell(648, 2).value != "NET-10877" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6868"
    params.auto_filter.ref = "A1:H9496"
    pending.auto_filter.ref = "A1:F402"
    third_sheet.auto_filter.ref = "A1:H648"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 2，系列级参数 0，三方 3，仍未找到 42，待核 3，并入别名 0。口数和机架高度只抄标题正好是这一款的那一栏。SMB、SOHO、连字符和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 2, 0, 3, 42, 3, 0)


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

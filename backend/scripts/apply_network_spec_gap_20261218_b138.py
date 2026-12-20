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
BATCH = "网络规格补采20261218-b138"
START = 6769
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47481))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47481))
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


S9820 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Aggregation_Switch/S9800/S9820/"
S9825 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Aggregation_Switch/S9800/S9825/"
S9850 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Aggregation_Switch/S9800/S9850/"
S9855 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Aggregation_Switch/S9800/S9855/Home/Detail_Material_List/Specifications/"
S9900A = "https://www.h3c.com/cn/d_202107/1429708_30005_0.htm"
S9900E = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Core_Switch/S10500/S9900E/"
BLADE = "http://www.h3c.com/cn/Products_And_Solution/Proactive_Security/Product_Series/Border_Security/Card/SecBlade/SecBlade_ADE/"
BLADE3 = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/IP_Security/SecBlade/H3C_SecBlade_III_ADE/"
L1000P = "http://www.h3c.com/cn/Products_And_Solution/Proactive_Security/Product_Series/Application_Security/Load_Balance/L1000/L1000/"
REL = "https://www.h3c.com/cn/d_202307/1889021_30005_0.htm"
AK390 = "https://www.h3c.com/cn/d_202305/1849905_30005_0.htm"
L1000C = "https://www.h3c.com/cn/d_202305/1857232_30005_0.htm"
L1000E = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/IP_Security/YYAQWG_V7/H3C_SecPath_L1000/Learn_Products/Hardware_Information/H3C_L1000-E[L1000-M][L1000-S]IG-22228/"
L100C = "http://www.h3c.com/cn/d_201803/1067483_30003_0.htm"
L1030 = "https://www.h3c.com/cn/d_202503/2370652_30005_0.htm"
L5000EN = "https://www.h3c.com/en/Products_and_Solutions/Security/Security/Products/Application_Security/Load/L5000/"
L5000HW = "https://www.h3c.com/en/Support/Resource_Center/EN/Security/Catalog/L5000/L5000/Technical_Documents/Product_Literature/Hardware_Information___Specifications/H3C_L5030[L5060][L5080][L5000-E]_IG/202504/2395159_294551_0.htm"
SV500 = "https://www.h3c.com/cn/d_202209/1679090_30005_0.htm"
VLB = "https://www.h3c.com/cn/d_202501/2342755_30005_0.htm"
S2600 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S2600_S2100/S2600/"
CFG = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Home/Security/00-Public/Configure/Operation_Manual/H3C_L100_L1000_L5000_ADE_CG/00/"
ROWS = [
    miss("NET-10786", "S9820", S9820,
         "产品规格表头是S9820-64H、S9820-8C和S9820-8M，不是整串S9820。没有把已有规格的S9820-64H或S9820-8C口数和机架高度写成系列口，也没有并进S9825或S9850。"),
    miss("NET-10789", "S9825", S9825,
         "产品规格表头是S9825-64D和S9825-128B，不是整串S9825。没有把某一栏的口数写成系列口，也没有并进S9820或S9850。"),
    miss("NET-10790", "S9850", S9850,
         "产品规格表头是S9850-4C和S9850-32H，不是整串S9850。没有把已有规格的S9850-32H或S9850-4C口数和机架高度写成系列口，也没有并进S9820或S9855。"),
    miss("NET-10793", "S9855", S9855,
         "产品规格表头是S9855-48CD8D、S9855-24B8D、S9855-40B和S9855-32D，不是整串S9855。没有把某一栏的口数写成系列口，也没有并进S9850。"),
    miss("NET-10794", "S9900", S9900A,
         "安装指导附录机型列是S9900-4F和S9900-10F，不是整串S9900。没有把这两款的机架高度写成系列高度，也没有并进S9900E。"),
    exact("NET-10795", "S9900-10F", S9900A, "5RU",
          "安装指导附录机型列正好是S9900-10F，高度220mm（5RU）。安装正文同一型号高度也是220mm（5RU）。快速安装指南写的是托盘承重，没有写出另一个机箱高度。业务口在单板上，槽位、Console、管理口和USB不是固定口。整机功耗随插板计算，没有写成单一设备功耗。机架高度只写入规格正文，没有改rack_units。没有并进S9900或S9900-4F。",
          [tall("5RU")]),
    exact("NET-10796", "S9900-4F", S9900A, "2RU",
          "安装指导附录机型列正好是S9900-4F，高度88.1mm（2RU）。安装正文同一型号高度也是88.1mm（2RU）。快速安装指南写的是2U挂耳和走线架，挂耳没有当成机箱高度。业务口在单板上，槽位、Console、管理口和USB不是固定口。整机功耗随插板计算，没有写成单一设备功耗。机架高度只写入规格正文，没有改rack_units。没有并进S9900或S9900-10F。",
          [tall("2RU")]),
    miss("NET-10797", "S9900E", S9900E,
         "产品规格表头是S9906E和S9910E，不是整串S9900E。没有把已有规格的S9906E或S9910E口数和机架高度写成系列口，也没有并进S9900。"),
    miss("NET-10802", "SecBladeII LB", BLADE,
         "产品页写的是SecBlade ADE系列和板卡编码，不是整串SecBladeII LB。中间空格没有去掉，也没有并进SecBladeIII ADE或SecBladeIV ADE。"),
    miss("NET-10803", "SecBladeIII ADE", BLADE3,
         "文档中心标题是SecBlade III ADE插卡，停售说明也是SecBlade III ADE，不是整串SecBladeIII ADE。中间空格没有去掉，也没有并进SecBladeII LB或SecBladeIV ADE。"),
    miss("NET-10804", "SecBladeIV ADE", BLADE,
         "停售说明写的是SecBlade IV ADE，产品页是SecBlade ADE系列，不是整串SecBladeIV ADE。中间空格没有去掉，也没有并进SecBladeIII ADE。"),
    miss("NET-10805", "L1000-A", L1000P,
         "停服公告写的是SecPath L1000-A主机，产品页规格栏是H3C SecPath L1000，不是整串L1000-A的口数栏。没有并进L1000-C、L1000-E或L1000-AK310。"),
    exact("NET-10806", "L1000-AK310", REL, "16个千兆以太电口，8个千兆以太光口",
          "版本说明书表头正好是L1000-AK310，接口栏是16个千兆以太电口、8个千兆以太光口。配置口和USB不是固定口。电源栏写的是内置2块100W交流电源，这是电源输出，没有当成整机功耗。外形尺寸栏填的是型号，没有写入尺寸。页面没有写U，没有补机架高度。配置指导用以L1000-AK330举例，并写明接口规格不同，没有把AK330的口数抄过来。没有并进L1000-AK320、L1000-AK330或L1000-AK390。",
          [port("16个千兆以太电口，8个千兆以太光口")]),
    exact("NET-10807", "L1000-AK320", REL, "16个千兆以太电口，8个千兆以太光口",
          "版本说明书表头正好是L1000-AK320，接口栏是16个千兆以太电口、8个千兆以太光口。配置口和USB不是固定口。电源栏与L1000-AK310共用，写的是内置2块100W交流电源，这是电源输出，没有当成整机功耗。外形尺寸栏填的是型号，没有写入尺寸。页面没有写U，没有补机架高度。没有把L1000-AK330的口数抄过来，也没有并进L1000-AK310或L1000-AK330。",
          [port("16个千兆以太电口，8个千兆以太光口")]),
    review("NET-10808", "L1000-AK330", REL,
           "版本说明书表头正好是L1000-AK330，接口栏写2个万兆以太网光口。配置指导图1-7前视图正好是L1000-AK330，图注写的是10GBASE-R/1000BASE-X以太网光口。光口速率对不上，整条待核，口数没有写入。没有并进L1000-AK310或L1000-AK320。"),
    review("NET-10809", "L1000-AK390", AK390,
           "安装指导附录小节正好是L1000-AK390，前面板写16个10/100/1000BASE-T电口含2个管理以太网口、8个1000BASE-X光口、8个10GBASE-R光口，主机功耗180W。产品规格栏是H3C SecPath L1000-AK390，工作湿度写10～95%。安装正文工作湿度写无硬盘5%RH～95%RH。湿度对不上，整条待核，口数和功耗没有写入。管理口没有另算成固定口。没有并进L1000-AK310或L1030。"),
    review("NET-10810", "L1000-C", L1000C,
           "安装指导附录小节正好是L1000-C，前面板写16个10/100/1000BASE-T电口和4个1000BASE-X光口。版本说明书表头正好是L1000-C，接口栏写16个千兆以太电口和8个千兆以太光口。光口数量对不上，整条待核，口数没有写入。没有并进L100-C或L100-C[L1000-C]。"),
    review("NET-10811", "L1000-E", L1000E,
           "硬件描述小节和规格行正好是L1000-E，写2个10GBASE-R/1000BASE-X以太网光口。版本说明书表头是L1000-E硬件特性，写2个万兆以太光口。光口速率对不上，整条待核，口数没有写入。没有并进NS-SecPath L1000-E、L1000-M或L1000-S。"),
    miss("NET-10812", "L1000-GL", L1000P,
         "产品页和版本说明列出的是L1000-C、L1000-E、L1000-M、L1000-S等具体型号，没有整串L1000-GL的规格栏。没有并进L1000-C或L1000-E。"),
    miss("NET-10814", "L1000-S", L1000E,
         "硬件描述规格行是L1000-M/L1000-S，版本说明书也是L1000-M/L1000-S，不是整串L1000-S。斜线叠在一起的表头没有拆开，也没有把已有规格的L1000-M口数抄过来。"),
    review("NET-10815", "L100-C", L1000C,
           "安装指导附录小节正好是L100-C，前面板写8个10/100/1000BASE-T电口、2个Combo口和2个Bypass口。产品规格栏是H3C 负载均衡产品SecPath L100-C，写8个千兆以太电口和2个千兆combo，没有写Bypass口。口数对不上，整条待核，口数没有写入。Combo没有另算成额外固定口。没有并进L1000-C或L100-C[L1000-C]。"),
    miss("NET-10816", "L100-C[L1000-C]", L1000C,
         "安装指导标题是L1000-C[L100-C]，附录小节分别是L1000-C和L100-C，不是整串L100-C[L1000-C]。方括号没有去掉，也没有把L100-C或L1000-C的口数抄过来。"),
    exact("NET-10817", "L1030", L1030, "14个10/100/1000BASE-T，12个1000BASE-X，4个10GBASE-R",
          "硬件描述小节和规格行正好是L1030，前面板写16个10/100/1000BASE-T电口含2个管理以太网口、12个1000BASE-X光口、4个10GBASE-R光口，整机最大功耗180W。英文安装附录同一型号口数句子相同，功耗也是180 W。管理口没有当成固定口，所以电口写成14个。页面没有写机箱U，相邻设备间至少有1U是散热间距，44.0mm没有当成机架高度。没有并进L1050、L1070或L1090。",
          [port("14个10/100/1000BASE-T，12个1000BASE-X，4个10GBASE-R"), power("整机最大功耗 180W")]),
    miss("NET-10818", "L1050", L1030,
         "硬件描述小节和规格行是L1050/L1070/L1090，不是整串L1050。斜线叠在一起的表头没有拆开，也没有把L1030的口数抄过来。"),
    miss("NET-10819", "L1070", L1030,
         "硬件描述小节和规格行是L1050/L1070/L1090，不是整串L1070。斜线叠在一起的表头没有拆开，也没有把L1030或L1050的口数抄过来。"),
    miss("NET-10820", "L1090", L1030,
         "硬件描述小节和规格行是L1050/L1070/L1090，不是整串L1090。斜线叠在一起的表头没有拆开，也没有把L1030的口数抄过来。"),
    miss("NET-10821", "NS-SecPath L1000-E", L1000E,
         "硬件描述小节是L1000-E，不是整串NS-SecPath L1000-E。NS-SecPath前缀没有去掉，也没有把L1000-E的口数抄过来。"),
    miss("NET-10822", "NS-SecPath L1000-M", L1000E,
         "硬件描述规格行是L1000-M/L1000-S，不是整串NS-SecPath L1000-M。NS-SecPath前缀没有去掉，也没有把已有规格的L1000-M口数抄过来。"),
    miss("NET-10823", "NS-SecPath L1000-S", L1000E,
         "硬件描述规格行是L1000-M/L1000-S，不是整串NS-SecPath L1000-S。NS-SecPath前缀没有去掉，也没有把L1000-S或已有规格的L1000-M口数抄过来。"),
    miss("NET-10824", "SecPath L1000", L1000P,
         "产品规格栏是H3C SecPath L1000，只有环境温度和湿度，没有固定口。SecPath前缀没有去掉，也没有把某一款的口数写成系列口。"),
    miss("NET-10825", "L5000", L5000EN,
         "产品规格表头是L5030、L5060、L5080和L5000-AD920，不是整串L5000。没有把某一栏的口数写成系列口，也没有并进L5000-C、L5000-S或L5000-E。"),
    miss("NET-10826", "L5000-AK", L5000EN,
         "文档中心是L5000-AK系列，适用款型写的是L5000-AK535，不是整串L5000-AK。AK没有去掉，也没有并进L5000-AK535或L5000-E。"),
    miss("NET-10828", "L5000-E", L5000HW,
         "英文硬件描述规格行是L5080/L5000-E，产品规格表头是L5030、L5060、L5080和L5000-AD920，不是整串L5000-E。斜线叠在一起的表头没有拆开，也没有把已有规格的L5000-C或L5000-S口数抄过来。"),
    miss("NET-10831", "L5000-SV", SV500,
         "安装指导标题和附录是L5000-SV500，不是整串L5000-SV。SV没有去掉，也没有把L5000-SV500的口数抄过来，更没有并进L5000-SV100。"),
    miss("NET-10832", "L5000-SV100", SV500,
         "官网适用款型写的是L5000-SV500，没有整串L5000-SV100的规格栏。SV100没有并进L5000-SV或L5000-SV500。"),
    review("NET-10833", "L5000-SV500", SV500,
           "安装指导附录标题正好是L5000-SV500，后面板写4个COMBO口含1个管理以太网口，图注又单独列出管理以太网口。配置指导写4个COMBO口包括4个电口和4个光口，并把管理以太网口单独列出。Combo是否含管理口对不上。安装正文环境湿度表写带硬盘10%RH～90%RH，安装前检查表写带硬盘10%RH～80%RH。同一页湿度也对不上，整条待核，口数没有写入。页面没有把88.1mm写成U，没有补机架高度。没有并进L5000-SV或L5000-SV100。"),
    review("NET-10834", "L5030", L5000EN,
           "产品规格表头正好是L5030，Ports写1个console、1个USB、4个combo、8个GE电口和8个10-GE光口，工作湿度10–95%。英文硬件描述和安装附录写固定口是4个combo，USB是2个，不带硬盘工作湿度5%～95%。口数、USB和湿度对不上，整条待核，口数没有写入。接口模块上的口没有当成固定口。没有并进L5060或L5080。"),
    review("NET-10835", "L5060", L5000EN,
           "产品规格表头正好是L5060，Ports写1个console、1个USB、4个combo、8个GE电口、8个GE光口和8个10-GE光口，工作湿度10–95%。英文硬件描述写固定口是4个combo，USB是2个，不带硬盘工作湿度5%～95%。口数、USB和湿度对不上，整条待核，口数没有写入。接口模块上的口没有当成固定口。没有并进L5030或L5080。"),
    review("NET-10836", "L5080", L5000EN,
           "产品规格表头正好是L5080，Ports写1个console、1个USB、4个combo、8个GE电口、8个GE光口和8个10-GE光口，工作湿度10–95%。英文硬件描述规格行是L5080/L5000-E，固定口是4个combo，USB是2个，不带硬盘工作湿度5%～95%。口数、USB和湿度对不上，整条待核，口数没有写入。接口模块上的口没有当成固定口。没有并进L5030、L5060或L5000-E。"),
    miss("NET-10837", "NS-SecPath L5000-C", L5000EN,
         "已有规格的型号是L5000-C，不是整串NS-SecPath L5000-C。NS-SecPath前缀没有去掉，也没有把L5000-C的口数抄过来。"),
    miss("NET-10838", "NS-SecPath L5000-S", L5000EN,
         "已有规格的型号是L5000-S，不是整串NS-SecPath L5000-S。NS-SecPath前缀没有去掉，也没有把L5000-S的口数抄过来。"),
    miss("NET-10839", "vLB", VLB,
         "安装指导和软件下载页写的是SecPath vLB1000和SecPath vLB2000，不是整串vLB。没有并进vLB1000或vLB2000。"),
    miss("NET-10840", "vLB1000", VLB,
         "安装指导写的是SecPath vLB1000，软件下载页是H3C SecPath vLB1000，不是整串vLB1000。SecPath前缀没有去掉。虚拟网卡不是固定以太口，也没有并进vLB或vLB2000。"),
    miss("NET-10841", "vLB2000", VLB,
         "安装指导写的是SecPath vLB2000，软件下载页是H3C SecPath vLB2000，不是整串vLB2000。SecPath前缀没有去掉。虚拟网卡不是固定以太口，也没有并进vLB或vLB1000。"),
    gone("NET-10842", "SEC", "官网没有整串SEC的规格栏。没有从缩写猜口数，也没有并进SecPath或SecBlade。"),
    miss("NET-10843", "SMB2610", S2600,
         "产品规格表头是S2610，不是整串SMB2610。SMB前缀没有去掉，也没有并进SMB2610PWR或S2610。"),
    miss("NET-10844", "SMB2610PWR", S2600,
         "产品规格表头是S2610-PWR，不是整串SMB2610PWR。SMB前缀和连字符没有去掉，也没有并进SMB2610。"),
    miss("NET-10845", "SMB2626", S2600,
         "产品规格表头是S2626，不是整串SMB2626。SMB前缀没有去掉，也没有并进SMB2626PWR或S2626。"),
    miss("NET-10846", "SMB2626PWR", S2600,
         "产品规格表头是S2626-PWR，不是整串SMB2626PWR。SMB前缀和连字符没有去掉，也没有并进SMB2626。"),
    miss("NET-10847", "SMB2652", S2600,
         "产品规格表头是S2652，不是整串SMB2652。SMB前缀没有去掉，也没有并进S2652。"),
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
        if row["disposition"] != "完全匹配" and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"仍未找到": 36, "完全匹配": 5, "待核": 9}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47480:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47480).model != "S7506E-S":
        raise RuntimeError("47480")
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
    if unmapped(db) != 5984:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47480, True):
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
    if new_ids != [47481, 47482, 47483, 47484, 47485]:
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47481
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
    if unmapped(db) != 5979:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47485, True):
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
    if detail.cell(6768, 2).value != "NET-10783" or detail.cell(6768, 4).value != "S9800" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(390, 2).value != "NET-10748" or pending.max_row != 390 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9484:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9484, 2).value != "NET-10731":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6221, 6768)}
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
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(6768, 2).value != "NET-10783" or detail.cell(6769, 2).value != "NET-10786" or detail.cell(6818, 2).value != "NET-10847" or detail.cell(6819, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 399 or pending.cell(391, 2).value != "NET-10808" or pending.cell(399, 2).value != "NET-10836":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9490 or params.cell(9485, 2).value != "NET-10795" or params.cell(9490, 2).value != "NET-10817":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6818"
    params.auto_filter.ref = "A1:H9490"
    pending.auto_filter.ref = "A1:F399"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 5，系列级参数 0，三方 0，仍未找到 36，待核 9，并入别名 0。口数和机架高度只抄标题正好是这一款的那一栏。连字符、括号和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 5, 0, 0, 36, 9, 0)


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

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
BATCH = "网络规格补采20261218-b134"
START = 6569
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
S1208DA = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1208D_A/"
S1208DS = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1208D-S/"
S1208PWR = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1208-PWR/"
S1200V = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1200V/"
S1209F = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1209F/"
S1210 = "http://www.h3c.com/cn/d_201901/1148625_30003_0.htm"
S1216R = "http://www.h3c.com/cn/d_200911/655596_30005_0.htm"
S1216V = "http://www.h3c.com/cn/d_201901/1148632_30003_0.htm"
S1224E = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1224E/"
S1224PX = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1224P_X/"
S1224QS = "https://www.h3c.com/cn/d_201901/1146550_30005_0.htm"
S1224PWR = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1224-PWR/"
S125F = "https://www.h3c.com/cn/d_202108/1432329_30005_0.htm"
S125FAF = "https://www.h3c.com/cn/d_202503/2372041_30005_0.htm"
S125MAF = "https://www.h3c.com/cn/d_202107/1429798_30005_0.htm"
S125S = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/Catalog/S12500/S12500-S/"
S125X = "https://www.h3c.com/cn/d_202108/1432313_30005_0.htm"
S125XAF = "https://www.h3c.com/cn/d_201811/1133512_30005_0.htm"
S125XS = "http://www.h3c.com/cn/d_202108/1453571_30005_0.htm"
S125OLD = "https://www.h3c.com/cn/d_202006/1308153_30005_0.htm"
S125GAF = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Core_Switch/S12500G-AF/S12500G-AF/Home/Detail_Material_List/Specifications/"
S125R = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Core_Switch/S12500/S12500R/"
S125REN = "https://www.h3c.com/en/Products_and_Solutions/InterConnect/Switches/Products/Data_Center/Core/S12500/H3C_S12500R/"
S1300G = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/Catalog/S1300/S1300G/Installation/Quick_Start/H3C_S1300G_QS-6W100/"
S1324 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1324/"
S1324QS = "http://www.h3c.com/cn/Service/Document_Software/Document_Center/Switches/Catalog/S1300/S1324/Installation/Quick_Start/H3C_S1324_QS-6PW103/"
S1324F = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1324F/"
S1324G = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1324G/"
S1324GF = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1324GF/"
S1324GPWR = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1324G-PWR/"
S1324GPX = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1324GP-X/"
S1324GR = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1324GR/"
S1348G = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1348G/"
S1500L = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1600_1500/S1500L/"
P8 = "8个10/100/1000M自适应以太网端口，2个1000Base-X SFP端口"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47459))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47459))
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


V2WIN = "http://www.h3c.com/cn/d_201901/1148727_30005_0.htm"
S5510 = "http://www.h3c.com/cn/d_200803/336428_30005_0.htm"
EIDOC = "https://www.h3c.com/cn/Service/Document_Software/Software_Download/Switches/Catalog/H3C_S5560/H3C_S5560EI-D/"
EOL = "https://www.h3c.com/cn/d_202212/1748014_30005_0.htm"
EIINST = "http://www.h3c.com/cn/d_202003/1275627_30005_0.htm"
EIG = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S5500/S5560-EI-G/Home/Detail_Material_List/Specifications/"
HICN = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S5500/S5560-HI/"
HIEN = "https://www.h3c.com/en/d_202003/1275807_294551_0.htm"
XHI = "https://www.h3c.com/cn/d_201911/1244386_30003_0.htm"
XHIEN = "https://www.h3c.com/en/d_202012/1361420_294551_0.htm"
S5570 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S5500/S5570S-EI/"
S5590 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S5500/S5590XP-HI-G/"
P52 = "48个10/100/1000BASE-T自适应以太网口，2个SFP口，2个SFP+口"
G30C = "24个10/100/1000BASE-T电口，4个1G/10G BASE-X SFP+端口"
G54C = "48个10/100/1000BASE-T电口，4个1G/10G BASE-X SFP+端口"
G30F = "24个1000BASE-X SFP端口，4个1G/10G BASE-X SFP+端口"
G54F = "48个1000BASE-X SFP端口，4个1G/10G BASE-X SFP+端口"
ROWS = [
    miss("NET-10432", "S5500V248PWiNet", V2WIN,
         "用户手册型号列是S5500V2-48P-WiNet，有连字符，不是整串S5500V248PWiNet。没有把口数写过来。"),
    exact("NET-10433", "S5500V2-52S-WiNet", V2WIN, P52,
          "用户手册表1-1表头换行拆成S5500V2-和52S-WiNet，拼回去正好是S5500V2-52S-WiNet。这一列是48个10/100/1000BASE-T自适应以太网口、2个SFP口、2个SFP+口。满负荷交流45W、直流50W，没有写功耗。Console不是固定口。页面没有写U。没有抄到S5500V248PWiNet。",
          [port(P52)]),
    miss("NET-10434", "S5500V2-WiNet", V2WIN,
         "用户手册列出S5500V2-24P-WiNet、S5500V2-52S-WiNet等具体型号，不是整串S5500V2-WiNet。没有把某一栏的口数写成系列口，也没有并进S5500-WiNet。"),
    miss("NET-10435", "S5500-WiNet", V2WIN,
         "打开的用户手册是S5500V2-WiNet系列，型号列带V2和连字符，不是整串S5500-WiNet。没有把口数写过来。"),
    miss("NET-10436", "LSS551024FACH3", S5510,
         "安装手册型号列是S5510-24F-AC，有连字符，不是整串LSS551024FACH3。LS前缀和H3后缀没有去掉，没有把口数写过来。"),
    miss("NET-10437", "LSS551024PACH3", S5510,
         "安装手册型号列是S5510-24P-AC，有连字符，不是整串LSS551024PACH3。LS前缀和H3后缀没有去掉，没有把口数写过来。"),
    miss("NET-10438", "LSS551024PDCH3", S5510,
         "安装手册型号列是S5510-24P-DC，有连字符，不是整串LSS551024PDCH3。LS前缀、DC和H3后缀没有去掉，没有把口数写过来。"),
    miss("NET-10439", "S5510", S5510,
         "安装手册列出S5510-24P-AC、S5510-24F-AC等具体型号，不是整串S5510。没有把某一栏的口数写成系列口。"),
    miss("NET-10440", "S551024F(DC)", S5510,
         "安装手册型号列是S5510-24F-DC，有连字符，不是整串S551024F(DC)。括号、DC和连字符没有去掉，没有把口数写过来。"),
    gone("NET-10441", "S5516", "没有打开正好是S5516的规格栏。"),
    miss("NET-10442", "S5530C-EI-D", EIDOC,
         "软件下载页标题列出S5530C-EI-D，但不是规格栏。停售公告里的端口描述也不是规格列。没有把口数写过来。"),
    miss("NET-10443", "S5530C-PWR-EI-D", EIDOC,
         "软件下载页标题列出S5530C-PWR-EI-D，但不是规格栏。没有把口数写过来。"),
    gone("NET-10444", "S5552S-EI-D", "硬件描述里的型号是S5552S-EI-D-DP-G，多了-DP-G，没有互并。"),
    miss("NET-10445", "S5554C-EI-D", EIDOC,
         "软件下载页标题列出S5554C-EI-D，但不是规格栏。没有把口数写过来。"),
    miss("NET-10446", "S5554C-PWR-EI-D", EOL,
         "停售公告描述里有S5554C-PWR-EI-D，但停售表不是规格列。没有把口数写过来。"),
    miss("NET-10447", "S5554S-EI-D", EIDOC,
         "软件下载页标题列出S5554S-EI-D，但不是规格栏。硬件描述型号是S5554S-EI-D-G，G后缀没有去掉。"),
    miss("NET-10450", "LS-5560-30C-EI", EIINST,
         "安装指导型号列是S5560-30C-EI，没有LS-前缀。已有规格的S5560-30C-EI口数没有抄过来。"),
    miss("NET-10455", "LSS556030FEI", EIINST,
         "安装指导型号列有连字符，不是整串LSS556030FEI。LS前缀和连字符没有去掉，没有把口数写过来。"),
    miss("NET-10456", "LSS556054CEI", EIINST,
         "安装指导型号列有连字符，不是整串LSS556054CEI。LS前缀和连字符没有去掉，没有把口数写过来。"),
    miss("NET-10457", "LSS556054SEI", EIINST,
         "安装指导型号列有连字符，不是整串LSS556054SEI。LS前缀和连字符没有去掉，没有把口数写过来。"),
    gone("NET-10458", "LSS560026C", "没有打开正好是LSS560026C的规格栏。LS前缀和连字符没有去掉。"),
    miss("NET-10459", "S5560", EIINST,
         "安装指导列出S5560-30C-EI等具体型号，不是整串S5560。没有把某一栏的口数写成系列口。"),
    exact("NET-10463", "S5560-30C-EI-G", EIG, G30C,
          "产品规格表头正好是S5560-30C-EI-G。前面板业务端口描述是24个10/100/1000BASE-T电口，4个1G/10G BASE-X SFP+端口。静态23W，满负荷42W。产品页同一列数字相同。USB、Console和插槽不是固定口。页面没有写U，44mm没有当成机架高度。没有抄到S5560-EI-G。",
          [port(G30C), power("静态23W"), power("满负荷42W")]),
    exact("NET-10466", "S5560-30F-EI-G", EIG, G30F,
          "产品规格表头正好是S5560-30F-EI-G。前面板业务端口描述是24个1000BASE-X SFP端口，4个1G/10G BASE-X SFP+端口。静态32W，满负荷48W。产品页同一列数字相同。USB、Console和插槽不是固定口。页面没有写U，44mm没有当成机架高度。",
          [port(G30F), power("静态32W"), power("满负荷48W")]),
    review("NET-10468", "S5560-32C-HI", HICN,
           "中文产品页重量≤9kg，静态交流60W、直流60W，最大交流165W、直流161W。英文安装指导同一型号重量≤6.5kg，静态交流61W、直流60W，最大交流165W、直流160W。重量和功耗对不上，整条待核，口数没有写入。"),
    review("NET-10470", "S5560-38C-HI-XG", HICN,
           "中文产品页重量≤9.5kg。英文安装指导同一型号重量≤6.5kg。重量对不上，整条待核，口数没有写入。"),
    exact("NET-10473", "S5560-54C-EI-G", EIG, G54C,
          "产品规格表头正好是S5560-54C-EI-G。前面板业务端口描述是48个10/100/1000BASE-T电口，4个1G/10G BASE-X SFP+端口。静态32W，满负荷50W。产品页同一列数字相同。USB、Console和插槽不是固定口。页面没有写U，44mm没有当成机架高度。",
          [port(G54C), power("静态32W"), power("满负荷50W")]),
    exact("NET-10475", "S5560-54F-EI-G", EIG, G54F,
          "产品规格表头正好是S5560-54F-EI-G。前面板业务端口描述是48个1000BASE-X SFP端口，4个1G/10G BASE-X SFP+端口。静态37W，满负荷64W。产品页同一列数字相同。USB、Console和插槽不是固定口。页面没有写U，44mm没有当成机架高度。",
          [port(G54F), power("静态37W"), power("满负荷64W")]),
    review("NET-10478", "S5560-56C-HI", HICN,
           "中文产品页重量≤9.5kg，静态交流65W、直流65W，最大交流170W、直流173W。英文安装指导同一型号重量≤6.5kg，静态交流66W、直流65W，最大交流169W、直流165W。重量和功耗对不上，整条待核，口数没有写入。"),
    review("NET-10479", "S5560-56C-PWR-HI", HICN,
           "中文产品页重量≤9.5kg，最大功耗交流2050W。英文安装指导同一型号重量≤10.5kg，最大功耗2055W。重量和功耗对不上，整条待核，口数没有写入。"),
    review("NET-10480", "S5560-56F-HI", HICN,
           "中文产品页重量≤9.5kg，最大功耗交流86W、直流96W。英文安装指导同一型号重量≤10kg，最大功耗交流186W、直流196W。重量和功耗对不上，整条待核，口数没有写入。"),
    miss("NET-10481", "S5560-EI", EIINST,
         "安装指导列出S5560-30C-EI等具体型号，不是整串S5560-EI。没有把某一栏的口数写成系列口，也没有并进S5560-EI-G。"),
    miss("NET-10482", "S5560-EI-G", EIG,
         "产品规格列出S5560-30C-EI-G、S5560-54F-EI-G等具体型号，不是整串S5560-EI-G。没有把某一栏的口数写成系列口。"),
    miss("NET-10483", "S5560-HI", HICN,
         "产品页列出S5560-32C-HI、S5560-56C-HI等具体型号，不是整串S5560-HI。没有把某一栏的口数写成系列口。"),
    gone("NET-10494", "S5560S-EI", "没有并进S5560-EI或S5560S-SI，也没有把已有规格的S5560S具体型号口数写过来。"),
    gone("NET-10495", "S5560-SI", "没有并进S5560-EI或S5560S-SI。"),
    gone("NET-10496", "S5560S-SI", "没有并进S5560-SI或S5560S-EI。"),
    gone("NET-10497", "S5560X-EI", "没有并进S5560X-HI，也没有把具体型号口数写成系列口。"),
    miss("NET-10498", "S5560X-HI", XHI,
         "规格页列出S5560X-30F-HI、S5560X-54F-HI等具体型号，不是整串S5560X-HI。没有把某一栏的口数写成系列口。"),
    miss("NET-10502", "S5560X30FHI", XHI,
         "规格页型号列是S5560X-30F-HI，有连字符，不是整串S5560X30FHI。没有把口数写过来。"),
    review("NET-10507", "S5560X-54F-HI", XHI,
           "中文规格页满负荷单交流231W、双交流234W。英文硬件描述同一型号最大功耗单电源214W、双电源217W。功耗对不上，整条待核，口数没有写入。"),
    gone("NET-10509", "S5570", "没有并进S5570S-EI。"),
    miss("NET-10510", "S5570S-28S-HPWR-EI-P", S5570,
         "产品页型号是S5570S-28S-HPWR-EI，英文硬件描述还有S5570S-28S-HPWR-EI-A，都不是整串S5570S-28S-HPWR-EI-P。-P后缀没有去掉，没有把口数写过来。"),
    miss("NET-10512", "S5570S-EI", S5570,
         "产品页列出S5570S-28S-EI、S5570S-28S-HPWR-EI等具体型号，不是整串S5570S-EI。没有把某一栏的口数写成系列口，也没有并进S5570。"),
    gone("NET-10513", "S5590", "没有并进S5590-EI、S5590-HI或S5590XP-HI-G。"),
    gone("NET-10516", "S5590-EI", "没有并进S5590或S5590-HI。"),
    gone("NET-10517", "S5590-HI", "没有并进S5590或S5590XP-HI-G。"),
    miss("NET-10518", "S5590XP-HI-G", S5590,
         "产品页列出S5590XP-48T4XC-HI-G和S5590XP-48S4XC-HI-G，不是整串S5590XP-HI-G。没有把某一栏的口数写成系列口。"),
    gone("NET-10519", "LSS560026CPWR", "没有打开正好是LSS560026CPWR的规格栏。LS前缀、PWR和连字符没有去掉。"),
    gone("NET-10520", "LSS560026F", "没有打开正好是LSS560026F的规格栏。LS前缀和连字符没有去掉。"),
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
    if counts != {"完全匹配": 5, "仍未找到": 39, "待核": 6}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 13:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47458:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47458).model != "S5500-48P-WiNet":
        raise RuntimeError("47458")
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
    if unmapped(db) != 6006:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47458, True):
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
    if new_ids != list(range(47459, 47464)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47459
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
    if unmapped(db) != 6001:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47463, True):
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
    if detail.cell(6568, 2).value != "NET-10431" or detail.cell(6568, 4).value != "S5500V228SWiNet" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(372, 2).value != "NET-10426" or pending.max_row != 372 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9442:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9442, 2).value != "NET-10428":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6221, 6568)}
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
    if detail.cell(6568, 2).value != "NET-10431" or detail.cell(6569, 2).value != "NET-10432" or detail.cell(6618, 2).value != "NET-10520" or detail.cell(6619, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 378 or pending.cell(373, 2).value != "NET-10468" or pending.cell(378, 2).value != "NET-10507":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9455 or params.cell(9443, 2).value != "NET-10433" or params.cell(9455, 2).value != "NET-10475":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6618"
    params.auto_filter.ref = "A1:H9455"
    pending.auto_filter.ref = "A1:F378"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 5，系列级参数 0，三方 0，仍未找到 39，待核 6，并入别名 0。口数只抄标题正好是这一款的那一栏。连字符、括号和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 5, 0, 0, 39, 6, 0)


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

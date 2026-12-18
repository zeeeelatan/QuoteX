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
BATCH = "网络规格补采20261218-b131"
START = 6419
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
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47419))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47419))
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


EI = "https://www.h3c.com/cn/d_201307/790450_30005_0.htm"
HI = "http://www.h3c.com/cn/d_201307/790216_30005_0.htm"
S5120S = "https://www.h3c.com/cn/d_201304/782693_30005_0.htm"
SILI = "https://www.h3c.com/cn/d_201708/1022039_30005_0.htm"
WIN = "https://www.h3c.com/cn/d_201803/1068862_30005_0.htm"
V3 = "https://www.h3c.com/cn/d_202509/2641678_30005_0.htm"
EID = "http://www.h3c.com/cn/d_201901/1142847_30005_0.htm"
S5130SI = "http://www.h3c.com/cn/d_201901/1142855_30005_0.htm"
S5130HI = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S5130/S5130S-HI/"
P48 = "48个10/100/1000 Base-T自适应以太网端口，4个1000 Base-X SFP口（每个SFP口和对应的一个10/100/1000Base-T以太网口共同形成一对Combo口）"
P52HI = "48个10/100/1000Base-T以太网口，2个千兆SFP口（均为Combo口），2个SFP+口"
P28S = "24个10/100/1000Base-T自适应以太网端口，4个1000Base-X SFP口"
P52S = "48个10/100/1000Base-T自适应以太网端口，4个1000Base-X SFP口"
PV3 = "24个10/100/1000BASE-T自适应以太网端口，4个SFP+口"
W9 = "8个10/100/1000Base-T以太网口，1个千兆SFP口"
W28 = "24个10/100/1000Base-T以太网口，4个千兆SFP口"
W52 = "48个10/100/1000Base-T以太网口，4个千兆SFP口"
F28 = "8个10/100/1000Base-T自适应以太网端口（和对应的SFP口形成Combo口），24个SFP口（最后8个SFP口和对应的10/100/1000Base-T自适应以太网端口形成Combo口），4个SFP+口"
S28 = "24个10/100/1000Base-T自适应以太网端口，4个SFP+口"

ROWS = [
    miss("NET-10191", "S5120", EI,
         "安装指导列出S5120-28C-EI、S5120-24P-EI、S5120-48P-EI、S5120-52C-EI，不是整串S5120。没有把某一栏的口数写成系列口。"),
    miss("NET-10193", "S512024PEI", EI,
         "安装指导型号列是S5120-24P-EI，有连字符，不是整串S512024PEI。没有把24个口写过来。"),
    miss("NET-10194", "S5120-24P-EI-D", EI,
         "安装指导型号列是S5120-24P-EI，不是整串S5120-24P-EI-D。停售公告的订货描述不是规格栏。没有把口数写过来。"),
    miss("NET-10195", "S5120-24P-PWR-EI-D", EI,
         "安装指导PoE栏是S5120-28C-PWR-EI，不是整串S5120-24P-PWR-EI-D。没有把口数写过来。"),
    miss("NET-10196", "S512028CEI", EI,
         "安装指导型号列是S5120-28C-EI，有连字符，不是整串S512028CEI。扩展卡插槽不是固定口。"),
    miss("NET-10197", "S5120-28P", SILI,
         "安装手册型号是S5120-28P-SI、S5120-28P-LI，不是整串S5120-28P。没有抄已有规格，机架高度保持空。"),
    exact("NET-10202", "S5120-48P-EI", EI, P48,
          "安装指导规格表型号列是S5120-48P-EI。48个10/100/1000 Base-T电口，4个1000 Base-X SFP是Combo，没有另算。静态54W，满负荷110W。Console不是固定口。43.6mm没有写成U。没有抄S5110的口数。",
          [port(P48), power("功耗（静态）54W"), power("功耗（满负荷时）110W")]),
    miss("NET-10203", "S512052CEI", EI,
         "安装指导型号列是S5120-52C-EI，有连字符，不是整串S512052CEI。扩展卡插槽不是固定口。"),
    exact("NET-10206", "S5120-52SC-HI", HI, P52HI,
          "安装指导规格表型号列是S5120-52SC-HI。48个10/100/1000Base-T电口，2个千兆SFP是Combo，没有另算，另有2个SFP+口。管理口和扩展槽不是固定口。静态交流68W、直流57.6W，满负荷交流145W、直流126W，没有写功耗。43.6mm没有写成U。",
          [port(P52HI)]),
    miss("NET-10207", "S5120-9P-HPWR-S", SILI,
         "安装手册型号是S5120-9P-HPWR-SI，不是整串S5120-9P-HPWR-S。没有把口数写过来，也没有抄S5120-9P-PWR-SI。"),
    miss("NET-10208", "S51209PHPWRSIH3", SILI,
         "安装手册型号是S5120-9P-HPWR-SI，有连字符，不是整串S51209PHPWRSIH3。没有并进S51209PPWRSIH3。"),
    miss("NET-10210", "S51209PPWRSIH3", SILI,
         "安装手册型号是S5120-9P-PWR-SI，有连字符，不是整串S51209PPWRSIH3。没有并进S51209PHPWRSIH3，机架高度保持空。"),
    miss("NET-10212", "S5120-EI", EI,
         "安装指导列出S5120-24P-EI、S5120-48P-EI等具体型号，不是整串S5120-EI。没有把某一栏的口数写成系列口。"),
    miss("NET-10213", "S5120-EI-D", EI,
         "安装指导没有S5120-EI-D这一整串的规格栏。没有把S5120-EI某一款的口数写过来。"),
    miss("NET-10214", "S5120-HI", HI,
         "安装指导列出S5120-28SC-HI、S5120-52SC-HI、S5120-34C-HI、S5120-58C-HI，不是整串S5120-HI。没有把某一栏的口数写成系列口。"),
    miss("NET-10215", "S5120-LI", SILI,
         "安装手册列出S5120-28P-LI、S5120-52P-LI，不是整串S5120-LI。没有抄已有规格，机架高度保持空。"),
    exact("NET-10216", "S5120S-28P-EI", S5120S, P28S,
          "安装手册规格表型号列是S5120S-28P-EI。24个10/100/1000Base-T电口和4个1000Base-X SFP口。静态13.4W，满负荷31.5W。Console不是固定口。43.6mm没有写成U。没有并进S5120-28P-SI，机架高度保持空。",
          [port(P28S), power("功耗（静态）13.4W"), power("功耗（满负荷时）31.5W")]),
    exact("NET-10217", "S5120S-52P-EI", S5120S, P52S,
          "安装手册规格表型号列是S5120S-52P-EI。48个10/100/1000Base-T电口和4个1000Base-X SFP口。静态25.7W，满负荷59.8W。Console不是固定口。43.6mm没有写成U。没有抄S5110的口数。",
          [port(P52S), power("功耗（静态）25.7W"), power("功耗（满负荷时）59.8W")]),
    miss("NET-10218", "S5120S-EI", S5120S,
         "安装手册列出S5120S-28P-EI、S5120S-52P-EI，不是整串S5120S-EI。没有把某一栏的口数写成系列口。"),
    miss("NET-10219", "S5120-SI", SILI,
         "安装手册列出S5120-9P-SI、S5120-20P-SI、S5120-28P-SI、S5120-52P-SI，不是整串S5120-SI。没有抄已有规格，机架高度保持空。"),
    gone("NET-10231", "S5120V2-LI", "没有把已有的S5120V2-10P-LI、S5120V2-28P-LI、S5120V2-52P-LI口数写过来，机架高度保持1.0。"),
    gone("NET-10232", "S5120V2-SI", "没有把已有的S5120V2-10P-SI、S5120V2-28P-SI、S5120V2-52P-SI口数写过来，机架高度保持1.0。"),
    exact("NET-10233", "S5120V3-28S-HPWR-EI", V3, PV3,
          "硬件描述规格表型号列是S5120V3-28S-HPWR-EI。24个10/100/1000BASE-T电口和4个SFP+口。静态24W，满负荷460W。另一行PoE供电总功率370W，单端口最大30W。产品规格页同一列也是24个电口、4个万兆SFP+、静态24W、满负荷460W（POE 370W）。Console不是固定口。43.6mm没有写成U。没有抄S5120V3-52S-Li，机架高度保持1.0。",
          [port(PV3), power("功耗（静态）24W"), power("功耗（满负荷时，包含PoE供电功率）460W"), power("PoE供电总功率：370W"), power("单端口PoE供电最大功率：30W")]),
    miss("NET-10235", "S5120V3-EI", V3,
         "硬件描述列出S5120V3-28S-EI、S5120V3-28S-HPWR-EI等具体型号，不是整串S5120V3-EI。没有把某一栏的口数写成系列口。"),
    miss("NET-10236", "S5120V3-LI", V3,
         "硬件描述列出S5120V3-10P-LI、S5120V3-28P-LI、S5120V3-52P-LI等具体型号，不是整串S5120V3-LI。没有把某一栏的口数写成系列口。"),
    miss("NET-10237", "S5120V3-SI", V3,
         "硬件描述没有整串S5120V3-SI的规格栏。没有把S5120V3其他型号的口数写过来。"),
    miss("NET-10238", "LS512028PPOEWiNet", WIN,
         "用户手册型号是S5120-28P-POE-WiNet，有连字符，不是整串LS512028PPOEWiNet。没有把口数写过来。"),
    miss("NET-10239", "LS512028PWiNET", WIN,
         "用户手册型号是S5120-28P-WiNet，有连字符，大小写也不同，不是整串LS512028PWiNET。没有把口数写过来。"),
    exact("NET-10240", "S5120-28P-HPOE-WiNet", WIN, W28,
          "用户手册规格表型号列是S5120-28P-HPOE-WiNet。24个10/100/1000Base-T电口和4个千兆SFP口。满负荷交流最大452W、直流最大797W，没有写功耗。Console不是固定口。43.6mm没有写成U。没有并进S5120-28P-POE-WiNet或S5120-28P-WiNet。",
          [port(W28)]),
    exact("NET-10241", "S5120-28P-POE-WiNet", WIN, W28,
          "用户手册规格表型号列是S5120-28P-POE-WiNet。24个10/100/1000Base-T电口和4个千兆SFP口。静态25.0W，满负荷最大255W，其中系统功耗85W，PoE对外供电功率170W。另一行单端口最大PoE 30W。Console不是固定口。43.6mm没有写成U。没有并进HPOE或WiNet。",
          [port(W28), power("功耗（静态）25.0W"), power("功耗（满负荷）最大255W，其中系统功耗85W，PoE对外供电功率170W"), power("单端口最大PoE供电功率30W")]),
    exact("NET-10242", "S5120-28P-WiNet", WIN, W28,
          "用户手册规格表表头换行拼回去是S5120-28P-WiNet。24个10/100/1000Base-T电口和4个千兆SFP口。静态13.4W，满负荷31.5W。Console不是固定口。43.6mm没有写成U。没有并进POE或HPOE。",
          [port(W28), power("功耗（静态）13.4W"), power("功耗（满负荷）31.5W")]),
    exact("NET-10243", "S5120-52P-WiNet", WIN, W52,
          "用户手册规格表表头换行拼回去是S5120-52P-WiNet。48个10/100/1000Base-T电口和4个千兆SFP口。静态25.7W，满负荷59.8W。Console不是固定口。43.6mm没有写成U。没有抄S5110的口数。",
          [port(W52), power("功耗（静态）25.7W"), power("功耗（满负荷）59.8W")]),
    exact("NET-10244", "S5120-9P-HPOE-WiNet", WIN, W9,
          "用户手册规格表型号列是S5120-9P-HPOE-WiNet。8个10/100/1000Base-T电口和1个千兆SFP口。静态19.0W，满负荷最大230W，其中系统功耗50W，PoE对外供电功率180W。另一行单端口最大PoE 30W。Console不是固定口。43.6mm没有写成U。",
          [port(W9), power("功耗（静态）19.0W"), power("功耗（满负荷）最大230W，其中系统功耗50W，PoE对外供电功率180W"), power("单端口最大PoE供电功率30W")]),
    exact("NET-10245", "S5120-9P-WiNet", WIN, W9,
          "用户手册规格表表头换行拼回去是S5120-9P-WiNet。8个10/100/1000Base-T电口和1个千兆SFP口。静态8.7W，满负荷14.4W。Console不是固定口。43.6mm没有写成U。没有并进HPOE。",
          [port(W9), power("功耗（静态）8.7W"), power("功耗（满负荷）14.4W")]),
    miss("NET-10246", "S5120-WiNet", WIN,
         "用户手册列出S5120-9P-WiNet、S5120-28P-WiNet、S5120-52P-WiNet等具体型号，不是整串S5120-WiNet。没有把某一栏的口数写成系列口。"),
    miss("NET-10247", "LS513028FSI", S5130SI,
         "安装指导型号列是S5130-28F-SI，有连字符，不是整串LS513028FSI。没有把口数写过来。"),
    miss("NET-10248", "LS513028SSI", S5130SI,
         "安装指导型号列是S5130-28S-SI，有连字符，不是整串LS513028SSI。没有把口数写过来。"),
    miss("NET-10249", "LS513052SSI", S5130SI,
         "安装指导型号列是S5130-52S-SI，有连字符，不是整串LS513052SSI。没有把口数写过来。"),
    gone("NET-10250", "LS5130S28PEIH1", "没有从去掉连字符的订货号猜口数，也没有并进LS-5130S-52P-EI-H1。"),
    miss("NET-10252", "LS-5130S-28S-HI", S5130HI,
         "产品页规格栏是S5130S-28S-HI，不是整串LS-5130S-28S-HI。没有把口数写过来，也没有抄LS-5130S-28S-LI，机架高度保持空。"),
    gone("NET-10254", "LS-5130S-52P-EI-H1", "没有把S5130S其他型号的口数写过来，也没有从订货号猜口数。"),
    miss("NET-10255", "S5130", EID,
         "安装指导列出S5130-28S-EI-D、S5130-28F-EI-D等具体型号，不是整串S5130。没有把某一栏的口数写成系列口。"),
    exact("NET-10257", "S5130-28F-EI-D", EID, F28,
          "安装指导规格表型号列是S5130-28F-EI-D。8个电口和24个SFP里的最后8个形成Combo，没有另算，另有4个SFP+口。静态交流30W、直流38W，满负荷交流60W、直流68W，没有写功耗。Console和电源插槽不是固定口。43.6mm没有写成U。没有并进已有的S5130-28F-EI，机架高度保持空。",
          [port(F28)]),
    exact("NET-10258", "S5130-28F-SI", S5130SI, F28,
          "安装指导规格表型号列是S5130-28F-SI。8个电口和24个SFP里的最后8个形成Combo，没有另算，另有4个SFP+口。静态交流30W、直流38W，满负荷交流60W、直流68W，没有写功耗。Console和电源插槽不是固定口。43.6mm没有写成U。没有并进S5130-28F-EI。",
          [port(F28)]),
    miss("NET-10261", "S5130-28S-EI-DS", EID,
         "安装指导型号列是S5130-28S-EI-D，不是整串S5130-28S-EI-DS。没有并进已有的S5130-28S-EI，机架高度保持空。"),
    exact("NET-10263", "S5130-28S-HPWR-EI-D", EID, S28,
          "安装指导规格表型号列是S5130-28S-HPWR-EI-D。24个10/100/1000Base-T电口和4个SFP+口。静态交流30W、直流25W，满负荷交流460W、直流850W，没有写功耗。Console不是固定口。43.6mm没有写成U。没有并进已有的S5130-28S-HPWR-EI，机架高度保持空。",
          [port(S28)]),
    miss("NET-10265", "S5130-28S-PWR-EI-D", EID,
         "安装指导PoE栏是S5130-28S-HPWR-EI-D和S5130-52S-PWR-EI-D，不是整串S5130-28S-PWR-EI-D。没有并进已有的S5130-28S-PWR-EI，机架高度保持空。"),
    exact("NET-10266", "S5130-28S-SI", S5130SI, S28,
          "安装指导规格表型号列是S5130-28S-SI。24个10/100/1000Base-T电口和4个SFP+口。静态19W，满负荷26W。Console不是固定口。43.6mm没有写成U。没有并进S5130-28S-EI或S5130S-28S-SI。",
          [port(S28), power("功耗（静态）19W"), power("功耗（满负荷时）26W")]),
    miss("NET-10268", "S5130-28TP-EI-D", EID,
         "安装指导没有S5130-28TP-EI-D这一整串。没有并进已有的S5130-28TP-EI，机架高度保持空。"),
    miss("NET-10270", "S5130-28TP-PWR-EI-D", EID,
         "安装指导没有S5130-28TP-PWR-EI-D这一整串。没有并进已有的S5130-28TP-PWR-EI，机架高度保持空。"),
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
    if counts != {"完全匹配": 15, "仍未找到": 35}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 39:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47418:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47418).model != "S5110-52P-SI":
        raise RuntimeError("47418")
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
    if unmapped(db) != 6046:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47418, True):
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
    if new_ids != list(range(47419, 47434)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47419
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
    if unmapped(db) != 6031:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47433, True):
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
    if detail.cell(6418, 2).value != "NET-10190" or detail.cell(6418, 4).value != "LSS512028PSI" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(361, 2).value != "NET-10125" or pending.max_row != 361 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9356:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9356, 2).value != "NET-10171":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6221, 6418)}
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
    if detail.cell(6418, 2).value != "NET-10190" or detail.cell(6419, 2).value != "NET-10191" or detail.cell(6468, 2).value != "NET-10270" or detail.cell(6469, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 361 or pending.cell(361, 2).value != "NET-10125":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9395 or params.cell(9357, 2).value != "NET-10202" or params.cell(9395, 2).value != "NET-10266":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6468"
    params.auto_filter.ref = "A1:H9395"
    pending.auto_filter.ref = "A1:F361"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 15，系列级参数 0，三方 0，仍未找到 35，待核 0，并入别名 0。口数只抄标题正好是这一款的那一栏。连字符、括号和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 15, 0, 0, 35, 0, 0)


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

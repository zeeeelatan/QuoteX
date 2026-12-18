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
BATCH = "网络规格补采20261218-b133"
START = 6519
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
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47443))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47443))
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


EID = "http://www.h3c.com/cn/d_201307/790219_30005_0.htm"
SI = "https://www.h3c.com/cn/d_201307/790227_30005_0.htm"
ENSI = "http://www.h3c.com/en/d_200712/211780_294551_0.htm"
EI = "https://www.h3c.com/cn/d_201307/790223_30005_0.htm"
HI = "https://www.h3c.com/cn/d_201311/805889_30005_0.htm"
V2 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Aggregation_Switch/S5500/S5500V2-EI/"
V2SI = "https://www.h3c.com/cn/d_201901/1142859_30005_0.htm"
V3 = "https://www.h3c.com/en/d_202211/1719895_294551_0.htm"
WIN = "https://www.h3c.com/cn/d_201605/924088_30005_0.htm"
WINNOTE = "http://www.h3c.com/cn/d_201510/895361_30005_0.htm"
V2WIN = "http://www.h3c.com/cn/d_201901/1148727_30005_0.htm"
P24 = "24个10/100/1000Base-T以太网口，4个千兆SFP口，后4个10/100/1000Base-T以太网端口和对应的SFP口形成Combo口"
P48 = "48个10/100/1000Base-T以太网口，4个千兆 SFP口，后4个10/100/1000Base-T以太网端口和对应的SFP口形成Combo口"
P28F = "24个千兆 SFP口，8个10/100/1000Base-T以太网口，后8个SFP口和对应的10/100/1000Base-T以太网口形成Combo口"
H34 = "24个10/100/1000Base-T以太网口，4个100/1000 Base-X SFP口，2个1G/10Gbps速率SFP+口"
H58 = "48个10/100/1000Base-T以太网口，4个100/1000 Base-X SFP口，2个1G/10Gbps速率SFP+口"
H34F = "24个100/1000 Base-X SFP口，4个10/100/1000Base-T以太网口，2个1G/10Gbps速率SFP+口"
H28 = "24个10/100/1000Base-T以太网口，2个1000 Base-X SFP口，均为Combo口，2个1G/10Gbps速率SFP+口"
H52 = "48个10/100/1000Base-T以太网口，2个1000 Base-X SFP口，均为Combo口，2个1G/10Gbps速率SFP+口"
W48 = "48个10/100/1000Base-T以太网口，4个千兆SFP口，后4个10/100/1000Base-T以太网端口和对应的SFP口形成Combo口"
W28 = "8个10/100/1000Base-T以太网口，24个千兆 SFP口，后8个SFP口和对应的10/100/1000Base-T以太网口形成Combo口"
V34 = "28个10/100/1000TX以太网端口（含4Combo口)，2个SFP千兆端口+2个1/10G BASE-X SFP PLUS万兆端口，2个QSFP PLUS 40G端口；"
V54 = "48个10/100/1000TX以太网端口，2个SFP千兆端口，2*1/10G BASE-X SFP PLUS万兆端口，2个QSFP PLUS 40G端口；"
ROWS = [
    miss("NET-10378", "S5500-20TP-SI-L3", SI,
         "安装指导型号列是S5500-20TP-SI，没有-L3。停售描述是S5500-20TP-SI-LSPZ1E20TPAC-L3，不是整串S5500-20TP-SI-L3。没有把口数写过来。"),
    exact("NET-10379", "S5500-24P-SI", SI, P24,
          "安装指导表1-1表头换行叠了S5500-28C-SI和S5500-24P-SI，前面板GE口是同一句。满负荷单元格写明S5500-24P-SI：62W，静态36W是这一列的同一个数。Combo口没有另算。英文操作手册没有S5500-24P-SI这一列。",
          [port(P24), power("静态36W"), power("满负荷62W")]),
    miss("NET-10380", "S550028CEI", EI,
         "安装指导型号列是S5500-28C-EI，有连字符，不是整串S550028CEI。没有把口数写过来。"),
    exact("NET-10381", "S5500-28C-EI-D", EID, "24个10/100/1000Base-T以太网口，4个千兆SFP口，后4个10/100/1000Base-T以太网端口和对应的SFP口形成Combo口",
          "安装指导表1-1表头正好是S5500-28C-EI-D。静态36W，满负荷110W。后4个电口和SFP是Combo，没有另算。Console和扩展插槽不是固定口。页面没有写U。",
          [port(P24), power("静态36W"), power("满负荷110W")]),
    miss("NET-10382", "S550028CPWREI", EI,
         "安装指导型号列是S5500-28C-PWR-EI，有连字符，不是整串S550028CPWREI。没有把口数写过来。"),
    review("NET-10383", "S5500-28C-PWR-SI", SI,
           "中文安装指导重量<7.0kg、宽×高×深440×43.6×420。英文操作手册同一型号重量6kg、尺寸43.6×420×440mm。重量和深度对不上，整条待核，口数没有写入。"),
    miss("NET-10384", "S550028CPWRSI(DC)", SI,
         "安装指导没有这一整串。型号列是S5500-28C-PWR-SI，括号、DC和连字符没有去掉。"),
    miss("NET-10385", "S550028CPWRSIAC", SI,
         "安装指导没有这一整串。型号列是S5500-28C-PWR-SI，AC后缀和连字符没有去掉。"),
    review("NET-10386", "S5500-28C-SI", SI,
           "中文安装指导重量<4.5kg、宽×高×深440×43.6×300。英文操作手册同一型号重量4kg、尺寸43.6×300×440mm。重量和深度对不上，整条待核，口数没有写入。"),
    miss("NET-10387", "S550028CSI(DC)", SI,
         "安装指导没有这一整串。型号列是S5500-28C-SI，括号、DC和连字符没有去掉。"),
    miss("NET-10388", "S550028CSIAC", SI,
         "安装指导没有这一整串。型号列是S5500-28C-SI，AC后缀和连字符没有去掉。"),
    miss("NET-10390", "S550028FEIAC", EI,
         "安装指导型号列是S5500-28F-EI，有连字符，不是整串S550028FEIAC。AC后缀没有去掉，也没有抄已有规格的S5500-28F-EI。"),
    exact("NET-10391", "S5500-28F-EI-D", EID, P28F,
          "安装指导表1-1表头正好是S5500-28F-EI-D。后8个SFP和电口是Combo，没有另算。静态功耗交流44W、直流30W，没有写功耗。扩展插槽不是固定口。页面没有写U。",
          [port(P28F)]),
    exact("NET-10392", "S5500-28SC-HI", HI, H28,
          "附录表A-4表头正好是S5500-28SC-HI。2个SFP写明是Combo，没有另算。静态和满负荷都是交流、直流两个数，没有写功耗。管理口和插槽不是固定口。页面没有写U。",
          [port(H28)]),
    exact("NET-10393", "S5500-34C-HI", HI, H34,
          "附录表A-1表头正好是S5500-34C-HI。静态和满负荷都是交流、直流两个数，没有写功耗。管理口和插槽不是固定口。页面没有写U。",
          [port(H34)]),
    exact("NET-10394", "S5500-34C-PWR-HI", HI, H34,
          "附录表A-2表头正好是S5500-34C-PWR-HI。静态80W，满负荷950W并写明包含PoE供电功率。PoE供电总功率随电源模块变化，没有收成一个数。管理口和插槽不是固定口。页面没有写U。",
          [port(H34), power("静态80W"), power("满负荷（包含PoE供电功率）950W")]),
    exact("NET-10395", "S5500-34F-HI", HI, H34F,
          "附录表A-1表头正好是S5500-34F-HI。静态和满负荷都是交流、直流两个数，没有写功耗。管理口和插槽不是固定口。页面没有写U。",
          [port(H34F)]),
    exact("NET-10396", "S5500-48P-SI", SI, P48,
          "安装指导表1-1表头换行叠了S5500-52C-SI和S5500-48P-SI，前面板GE口是同一句。满负荷单元格写明S5500-48P-SI：110W，静态55W是这一列的同一个数。Combo口没有另算。英文操作手册没有S5500-48P-SI这一列。",
          [port(P48), power("静态55W"), power("满负荷110W")]),
    exact("NET-10398", "S5500-52C-EI-D", EID, P48,
          "安装指导表1-1表头正好是S5500-52C-EI-D。静态63W，满负荷155W。后4个电口和SFP是Combo，没有另算。Console和扩展插槽不是固定口。页面没有写U。",
          [port(P48), power("静态63W"), power("满负荷155W")]),
    miss("NET-10399", "S550052CPWREI", EI,
         "安装指导型号列是S5500-52C-PWR-EI，有连字符，不是整串S550052CPWREI。没有把口数写过来，也没有抄已有规格的S5500-52C-EI。"),
    review("NET-10400", "S5500-52C-PWR-SI", SI,
           "中文安装指导重量<7.5kg、宽×高×深440×43.6×420。英文操作手册同一型号重量6.5kg、尺寸43.6×420×440mm。重量和深度对不上，整条待核，口数没有写入。"),
    miss("NET-10401", "S550052CPWRSI(DC)", SI,
         "安装指导没有这一整串。型号列是S5500-52C-PWR-SI，括号、DC和连字符没有去掉。"),
    miss("NET-10402", "S550052CPWRSIAC", SI,
         "安装指导没有这一整串。型号列是S5500-52C-PWR-SI，AC后缀和连字符没有去掉。"),
    review("NET-10403", "S5500-52C-SI", SI,
           "中文安装指导重量<5.0kg、宽×高×深440×43.6×300。英文操作手册同一型号重量4.5kg、尺寸43.6×300×440mm。重量和深度对不上，整条待核，口数没有写入。"),
    miss("NET-10404", "S550052CSI(DC)", SI,
         "安装指导没有这一整串。型号列是S5500-52C-SI，括号、DC和连字符没有去掉。"),
    miss("NET-10405", "S550052CSIAC", SI,
         "安装指导没有这一整串。型号列是S5500-52C-SI，AC后缀和连字符没有去掉。"),
    exact("NET-10406", "S5500-52SC-HI", HI, H52,
          "附录表A-4表头正好是S5500-52SC-HI。2个SFP写明是Combo，没有另算。静态和满负荷都是交流、直流两个数，没有写功耗。管理口和插槽不是固定口。页面没有写U。",
          [port(H52)]),
    exact("NET-10407", "S5500-58C-HI", HI, H58,
          "附录表A-1表头正好是S5500-58C-HI。静态和满负荷都是交流、直流两个数，没有写功耗。管理口和插槽不是固定口。页面没有写U。",
          [port(H58)]),
    exact("NET-10408", "S5500-58C-PWR-HI", HI, H58,
          "附录表A-2表头正好是S5500-58C-PWR-HI。静态115W，满负荷1840W并写明包含PoE供电功率。PoE供电总功率随电源模块变化，没有收成一个数。管理口和插槽不是固定口。页面没有写U。",
          [port(H58), power("静态115W"), power("满负荷（包含PoE供电功率）1840W")]),
    miss("NET-10409", "S5500-EI", EI,
         "安装指导列出S5500-28C-EI、S5500-52C-EI等具体型号，不是整串S5500-EI。没有把某一栏的口数写成系列口。"),
    miss("NET-10410", "S5500-EI-D", EID,
         "安装指导列出S5500-28C-EI-D、S5500-52C-EI-D、S5500-28F-EI-D，不是整串S5500-EI-D。没有把某一栏的口数写成系列口。"),
    miss("NET-10411", "S5500-HI", HI,
         "附录列出S5500-34C-HI、S5500-58C-HI等具体型号，不是整串S5500-HI。没有把某一栏的口数写成系列口。"),
    gone("NET-10412", "S5500-HI-D", "没有并进S5500-HI，D后缀没有去掉。"),
    miss("NET-10413", "S5500-SI", SI,
         "安装指导列出S5500-28C-SI、S5500-24P-SI等具体型号，不是整串S5500-SI。没有把某一栏的口数写成系列口。"),
    miss("NET-10414", "S5500V224PSI", V2SI,
         "附录型号列是S5500V2-24P-SI，有连字符，不是整串S5500V224PSI。没有把口数写过来。"),
    miss("NET-10415", "S5500V228FSI", V2SI,
         "附录型号列是S5500V2-28F-SI，有连字符，不是整串S5500V228FSI。没有把口数写过来。"),
    miss("NET-10416", "S5500V230FEI", V2,
         "产品规格表头是S5500V2-30F-EI，有连字符，不是整串S5500V230FEI。没有把口数写过来。"),
    exact("NET-10417", "S5500V2-34S-EI", V2, V34,
          "产品规格表头正好是S5500V2-34S-EI。功耗（静态）单元格分四行，依次是MIN:、AC:17W、MAX:、AC:49W。含4Combo口没有另算。USB和Console不是固定口。页面没有写U。另一份官网规格页口数、重量和这组功耗相同。",
          [port(V34), power("MIN:AC:17W MAX:AC:49W")]),
    miss("NET-10418", "S5500V248PSI", V2SI,
         "附录型号列是S5500V2-48P-SI，有连字符，不是整串S5500V248PSI。没有把口数写过来。"),
    exact("NET-10419", "S5500V2-54S-EI", V2, V54,
          "产品规格表头正好是S5500V2-54S-EI。功耗（静态）单元格分四行，依次是MIN:、AC:20W、MAX:、AC:58W。USB和Console不是固定口。页面没有写U。另一份官网规格页口数、重量和这组功耗相同。",
          [port(V54), power("MIN:AC:20W MAX:AC:58W")]),
    miss("NET-10420", "S5500V2-EI", V2,
         "产品规格列出S5500V2-34S-EI、S5500V2-54S-EI等具体型号，不是整串S5500V2-EI。没有把某一栏的口数写成系列口。"),
    miss("NET-10421", "S5500V2-SI", V2SI,
         "附录列出S5500V2-24P-SI、S5500V2-48P-SI、S5500V2-28F-SI，不是整串S5500V2-SI。没有把某一栏的口数写成系列口。"),
    miss("NET-10424", "S5500V3-SI", V3,
         "硬件规格列出S5500V3-24P-SI等具体型号，不是整串S5500V3-SI。没有并进S5500v3-24P-SI，大小写没有互并，也没有把口数写过来。"),
    miss("NET-10425", "LS550024PWiNET", WIN,
         "用户手册型号列是S5500-24P-WiNet。LS前缀、连字符和WiNet大小写没有互并，没有把口数写过来。"),
    review("NET-10426", "S5500-24P-WiNet", WIN,
           "用户手册重量<4.5kg、工作温度0℃～45℃、宽×高×深440×43.6×300。版本说明同一型号重量4kg、工作温度0℃～40℃、长×宽×高440×300×43.6。重量和温度对不上，整条待核，口数没有写入。"),
    exact("NET-10427", "S5500-28F-WiNet", WIN, W28,
          "用户手册表1-1表头正好是S5500-28F-WiNet。后8个SFP和电口是Combo，没有另算。静态功耗交流44W、直流30W，没有写功耗。Console不是固定口。页面没有写U。",
          [port(W28)]),
    exact("NET-10428", "S5500-48P-WiNet", WIN, W48,
          "用户手册表1-1表头正好是S5500-48P-WiNet。静态55W，满负荷110W。后4个电口和SFP是Combo，没有另算。版本说明表头是H3C S5500-48PWiNet，少一个连字符，没有并进来。Console不是固定口。页面没有写U。",
          [port(W48), power("静态55W"), power("满负荷110W")]),
    miss("NET-10429", "S5500V224PWiNet", V2WIN,
         "用户手册型号列是S5500V2-24P-WiNet，有连字符，不是整串S5500V224PWiNet。没有把口数写过来。"),
    miss("NET-10430", "S5500V228FWiNet", V2WIN,
         "用户手册没有这一整串。型号列是S5500V2-24P-WiNet、S5500V2-28S-WiNet等，不是S5500V228FWiNet。连字符没有去掉。"),
    miss("NET-10431", "S5500V228SWiNet", V2WIN,
         "用户手册型号列是S5500V2-28S-WiNet，有连字符，不是整串S5500V228SWiNet。没有把口数写过来。"),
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
    if counts != {"完全匹配": 16, "仍未找到": 29, "待核": 5}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 32:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47442:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47442).model != "S5150X-16ST-EI":
        raise RuntimeError("47442")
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
    if unmapped(db) != 6022:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47442, True):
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
    if new_ids != list(range(47443, 47459)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47443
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
    if unmapped(db) != 6006:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47458, True):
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
    if detail.cell(6518, 2).value != "NET-10377" or detail.cell(6518, 4).value != "S550020TPSI" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(367, 2).value != "NET-10359" or pending.max_row != 367 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9410:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9410, 2).value != "NET-10356":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6221, 6518)}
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
    if detail.cell(6518, 2).value != "NET-10377" or detail.cell(6519, 2).value != "NET-10378" or detail.cell(6568, 2).value != "NET-10431" or detail.cell(6569, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 372 or pending.cell(368, 2).value != "NET-10383" or pending.cell(372, 2).value != "NET-10426":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9442 or params.cell(9411, 2).value != "NET-10379" or params.cell(9442, 2).value != "NET-10428":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6568"
    params.auto_filter.ref = "A1:H9442"
    pending.auto_filter.ref = "A1:F372"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 16，系列级参数 0，三方 0，仍未找到 29，待核 5，并入别名 0。口数只抄标题正好是这一款的那一栏。连字符、括号和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 16, 0, 0, 29, 5, 0)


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

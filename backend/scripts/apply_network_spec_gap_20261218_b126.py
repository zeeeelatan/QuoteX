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
BATCH = "网络规格补采20261218-b126"
START = 6169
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
    + list(range(46970, 47364)) + list(range(47365, 47372))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364]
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47372))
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
    "S1850-28P-PWR": 1.0, "S1850-52P": 1.0,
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


S1500EQS = "http://www.h3c.com/cn/d_201104/712058_30005_0.htm"
S1500E = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1600_1500/S1500E/"
S1526P = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1600_1500/S1526/"
S1550E = "https://www.h3c.com/cn/d_200712/323977_30005_0.htm"
S1550P = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1600_1500/S1550/"
S1550QS = "http://www.h3c.com/cn/d_201806/1088826_30005_0.htm"
S1600P = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1600_1500/S1600/"
S1800GP = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1800/S1800G/"
S1850X = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1800/S1850-X/Home/Detail_Material_List/Specifications/"
S1850EN = "https://www.h3c.com/en/Support/Resource_Center/EN/Home/Public/00-Public/Technical_Documents/Product_Literature/Hardware_Information___Specifications/S1850V2-EI/202306/1867329_294551_0.htm"
S1850V2P = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1800/S1850v2-EI/"
S2100QS = "https://www.h3c.com/cn/d_201809/1108454_30005_0.htm"
S2100P = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/Operator/S2100/"
S2126EI = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S2600_S2100/S2126-EI/"
S2126P = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S2600_S2100/S2126/"
S2000EA = "http://www.h3c.com/cn/d_201108/722287_30005_0.htm"
EOL2100 = "https://www.h3c.com/cn/d_200712/327165_30005_0.htm"
EOL2000 = "https://www.h3c.com/cn/d_200712/327157_30005_0.htm"
P1508 = "8个10/100Base-TX自适应以太网端口"
P1516 = "16个10/100Base-TX自适应以太网端口"
P1526 = "24个10/100Mbps自协商的以太网端口，2个10/100/1000Mbps自协商以太网口（Combo，与SFP光电复用）"
P1550E = "48个10/100Base-TX自适应以太网端口，1个光电复用上行端口，1个10/100/1000Base-T自适应以太网上行端口"
P1626 = "24个10/100BASE-T自协商的以太网端口，2个10/100/1000BASE-T自协商的以太网端口（Combo端口，电口优先）"
P1650 = "48个10/100BASE-T自协商的以太网端口，2个10/100/1000BASE-T自协商的以太网端口（Combo端口，电口优先）"
P1808 = "8*10/100/1000 Base-T 电口"
P1824 = "24*10/100/1000 Base-T 电口"
P1848 = "48*10/100/1000 Base-T电口"
P2110 = "8个10/100Base-TX电口+2个Combo口"
P2126EI = "24个10/100Base-TX自适应端口，2个Combo口"

ROWS = [
    exact("NET-09844", "S1508E", S1500EQS, P1508,
          "快速入门V1.01型号列是S1508E。端口是8个10/100Base-TX自适应以太网端口，功耗9W。上联口是这8个里的一个，没有另算。44mm没有写成U。现产品页已经不列这一款，没有第二组数字。没有抄S1508L的口数和1.0。",
          [port(P1508), power("功耗9W")]),
    exact("NET-09846", "S1516E", S1500E, P1516,
          "产品页特点写S1516E 1U，规格表高44mm，与1U一致，1U只写在规格正文，机架高度仍空。端口是16个10/100Base-TX自适应以太网端口。快速入门功耗10W，产品页最大10W，数字一样。100～240VAC是输入电压，没有当成整机功耗。没有抄S1516L，也没有并进S1516E-AC60。",
          [port(P1516), power("功耗10W"), tall("1U")]),
    exact("NET-09847", "S1516E-AC60", S1500E, P1516,
          "产品页特点把S1516E-AC60和S1516E写在同一句1U，规格表高44mm，与1U一致，1U只写在规格正文。端口同样是16个10/100Base-TX，功耗同样是10W。60V AC是输入电压，没有当成整机功耗。没有并进S1516E。",
          [port(P1516), power("功耗10W"), tall("1U")]),
    review("NET-09849", "S1524E", S1500E,
           "快速入门功耗9W，产品页最大14W。端口都是24个10/100Base-TX，功耗对不上，整条没有写入。1U和44mm没有单独留下。"),
    exact("NET-09850", "S1526", S1526P, P1526,
          "产品页型号列是S1526。固定端口是24个10/100Mbps和2个10/100/1000Mbps，可选的2个SFP是Combo光口，没有另算。Console不是业务口。功耗<12W。可机架安装和44mm都没有写成U。没有写交换容量。",
          [port(P1526), power("功耗<12W")]),
    review("NET-09851", "S1550", S1550QS,
           "快速入门概述端口49是1个SFP，附录写SFP接口数量2。同一份文档对不上，整条没有写入。没有用30W。"),
    miss("NET-09852", "S1550CN", S1550P,
         "页面型号是S1550，不是整串S1550CN。没有把S1550的口数写过来。"),
    exact("NET-09853", "S1550E", S1550E, P1550E,
          "安装手册概述点名S1550E：端口1～48是10/100Base-TX，端口49是光电复用，端口50是10/100/1000Base-T。规格表的1个SFP是端口49的光口，没有另算。Console不是业务口。44mm没有写成U。这一段没有整机功耗。",
          [port(P1550E)]),
    miss("NET-09854", "S1600", S1600P,
         "页面型号列是S1626、S1626-PWR、S1650，不是整串S1600。没有把24个或48个口写成系列口。"),
    exact("NET-09855", "S1626", S1600P, P1626,
          "产品页型号列是S1626。端口是24个10/100BASE-T加2个Combo千兆电口，电口优先。可选SFP是Combo光口。Console不是业务口。功耗<17W。44mm没有写成U。用户手册口数一致。没有抄到S1626-PWR。",
          [port(P1626), power("功耗<17W")]),
    exact("NET-09856", "S1626-PWR", S1600P, P1626,
          "产品页型号列是S1626-PWR。端口是24个百兆加2个Combo。功耗<205W。端口说明里总供电不超过154W、单端口最大30W，两个数字都写入。44mm没有写成U。",
          [port(P1626), power("功耗<205W"), power("总供电不能超过154W，单个端口最大供电能力30W")]),
    exact("NET-09857", "S1650", S1600P, P1650,
          "产品页型号列是S1650。端口是48个10/100BASE-T加2个Combo千兆电口。功耗<26W。Console不是业务口。44mm没有写成U。用户手册口数一致。",
          [port(P1650), power("功耗<26W")]),
    miss("NET-09858", "S1800G", S1800GP,
         "页面型号列是S1808G、S1824G、S1848G，不是整串S1800G。没有把8个、24个或48个口写成系列口。"),
    exact("NET-09859", "S1808G", S1800GP, P1808,
          "产品页型号列是S1808G。端口是8*10/100/1000 Base-T电口。功耗≤7W。Console是管理端口，不是业务口。44mm没有写成U。没有写交换容量。",
          [port(P1808), power("功耗≤7W")]),
    exact("NET-09860", "S1824G", S1800GP, P1824,
          "产品页型号列是S1824G。端口是24*10/100/1000 Base-T电口。功耗≤15W。Console是管理端口。44mm没有写成U。没有抄S1224E的24个千兆口。",
          [port(P1824), power("功耗≤15W")]),
    exact("NET-09861", "S1848G", S1800GP, P1848,
          "产品页型号列是S1848G。端口是48*10/100/1000 Base-T电口。功耗≤28.2W。Console是管理端口。44mm没有写成U。没有写交换容量。",
          [port(P1848), power("功耗≤28.2W")]),
    review("NET-09865", "S1850-28X", S1850X,
           "中文规格表设备最大功率≤23W，英文硬件说明满负荷24W。整条没有写入。没有抄S1850-28P的口数和1.0。"),
    review("NET-09866", "S1850-28X-PWR", S1850X,
           "中文规格表≤230W、PoE整机最大输出190W，英文满负荷含PoE是219W、PoE总功率185W。整条没有写入。"),
    review("NET-09868", "S1850-52X", S1850X,
           "中文规格表≤41W，英文满负荷44W。整条没有写入。没有抄S1850-52P。"),
    review("NET-09869", "S1850-52X-PWR", S1850X,
           "中文交流≤467W、PoE交流385W，英文交流473W、PoE交流370W。整条没有写入。"),
    miss("NET-09870", "S1850V2", S1850V2P,
         "页面型号列是S1850v2-9P-EI等带后缀的型号，不是整串S1850V2。大小写和后缀没有去掉，没有把子型号的口数写过来。"),
    miss("NET-09871", "S1850V2-EI", S1850V2P,
         "页面型号列是S1850v2-9P-EI等具体型号，不是整串S1850V2-EI。没有把某一栏的口数写成这一款。"),
    miss("NET-09872", "S1850V2-X", S1850X,
         "页面型号列是S1850V2-28X等具体型号，不是整串S1850V2-X。没有把28口或52口写过来。"),
    miss("NET-09873", "S1850-X", S1850X,
         "页面型号列是S1850-28X、S1850-52X等具体型号，不是整串S1850-X。没有把某一栏的口数写成这一款。"),
    gone("NET-09874", "LS2126EIENTACH3", "停售公告和订货行写的是S2126-EI，不是整串LS2126EIENTACH3。没有把24个口和14W写过来。"),
    miss("NET-09875", "LS2403H", EOL2000,
         "停售公告写的是S2403H，不是整串LS2403H。插槽不是固定口，没有把百兆口数写过来。"),
    gone("NET-09876", "LSS2008CP", "没有并进S2008，也没有从型号里的数字猜8个口。"),
    gone("NET-09877", "LSS2008CT", "没有并进S2008CT，也没有从型号里的数字猜8个口。"),
    gone("NET-09878", "LSS2024C", "没有并进S2024，也没有从型号里的数字猜24个口。"),
    gone("NET-09879", "LSS2108CN", "没有并进S2108，也没有从型号里的数字猜8个口。"),
    gone("NET-09880", "LSS2126CN", "没有并进S2126，也没有从型号里的数字猜24个口。"),
    miss("NET-09881", "S2000", S2000EA,
         "安装手册是S2000-EA系列，列出的是S2008TP-EA等具体型号，没有整串S2000自己的口数。没有把某一款的口数写成系列口。"),
    miss("NET-09882", "S2000-EA", S2000EA,
         "安装手册列出S2008TP-EA等具体型号，没有整串S2000-EA自己的口数。没有并进S2000或S2000-EA(SI)。"),
    miss("NET-09883", "S2000-EA(SI)", S2000EA,
         "安装手册没有整串S2000-EA(SI)这一栏。括号和SI没有去掉，没有并进S2000-EA。"),
    miss("NET-09884", "S2008CT", EOL2000,
         "停售公告写的是S2008，不是整串S2008CT。没有把8个FE写过来。"),
    miss("NET-09885", "S2008TP-EA", S2000EA,
         "安装手册有S2008TP-EA的前面板，没有写出端口数量，也没有功耗。没有从型号里的数字猜8个口。"),
    miss("NET-09886", "S2016TP-EA", S2000EA,
         "安装手册有S2016TP-EA的前面板，没有写出端口数量，也没有功耗。没有从型号里的数字猜16个口。"),
    miss("NET-09887", "S2026CSI", EOL2000,
         "停售公告写的是S2026，不是整串S2026CSI。CSI没有去掉，没有把口数写过来。"),
    miss("NET-09888", "S2026ZSI", EOL2000,
         "停售公告写的是S2026，不是整串S2026ZSI。ZSI没有去掉，没有把口数写过来。"),
    miss("NET-09889", "S2100", S2100P,
         "页面型号列是S2110、S2110-PWR、S2126、S2126-PWR、S2152，不是整串S2100。没有把8个或24个口写成系列口。"),
    miss("NET-09890", "S2108", EOL2100,
         "停售公告写的是S2108-EI或S2108-SI，中间有连字符，不是整串S2108。没有把8个FE写过来。"),
    miss("NET-09891", "S2108EI", EOL2100,
         "停售公告写的是S2108-EI，中间有连字符，不是整串S2108EI。没有把8个FE写过来。"),
    miss("NET-09892", "S2108SI", EOL2100,
         "停售公告写的是S2108-SI，中间有连字符，不是整串S2108SI。没有把8个FE写过来。"),
    exact("NET-09893", "S2110", S2100QS, P2110,
          "快速入门型号列是S2110，端口是8个10/100Base-TX电口加2个Combo口。静态4W、满负荷≤8W是两行，产品页设备最大功率也是≤8W。可选光口是Combo的光侧。Console是管理口。44mm没有写成U。没有写64Gbps。",
          [port(P2110), power("功耗（静态）4W"), power("功耗（满负荷时）≤8W")]),
    review("NET-09894", "S2110-PWR", S2100QS,
           "快速入门整机最大功耗215W，其中PoE供电总功率190W。产品页设备最大功率≤215W，PoE整机最大输出180W。PoE数字对不上，整条没有写入。没有并进S2110。"),
    miss("NET-09895", "S2116EI", EOL2100,
         "停售公告写的是S2116-EI，中间有连字符，不是整串S2116EI。没有并进S2116SI。"),
    miss("NET-09896", "S2116SI", EOL2100,
         "停售公告写的是S2116-SI，中间有连字符，不是整串S2116SI。没有并进S2116EI。"),
    review("NET-09897", "S2126", S2126P,
           "S2100快速入门型号列S2126是24个10/100Base-TX加2个Combo，满负荷≤12W。S2126产品页型号列S2126是25个10/100M以太网电口，功耗15W。两栏都写着S2126，数字对不上，整条没有写入。"),
    exact("NET-09898", "S2126-EI", S2126EI, P2126EI,
          "产品页型号列是S2126-EI。端口是24个10/100Base-TX自适应端口加2个Combo口。整机最大功耗14W。43.6mm没有写成U。Console是管理口。没有并进S2126、S2126EIENTAC或LS2126EIENTACH3。",
          [port(P2126EI), power("整机最大功耗14W")]),
    gone("NET-09899", "S2126EIENTAC", "订货行写的是S2126-EI，不是整串S2126EIENTAC。没有把24个口和14W写过来。"),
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
    if counts != {"完全匹配": 13, "仍未找到": 29, "待核": 8}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47371:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47371).model != "S1224E":
        raise RuntimeError("47371")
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
    if unmapped(db) != 6092:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47371, True):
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
    if new_ids != list(range(47372, 47385)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47372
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
    if unmapped(db) != 6079:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47384, True):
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
    if detail.cell(6168, 2).value != "NET-09843" or detail.cell(6168, 4).value != "S1505L(配置电缆)" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(344, 2).value != "NET-09764" or pending.max_row != 344 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9236:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9236, 2).value != "NET-09777":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6121, 6168)}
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
    if detail.cell(6168, 2).value != "NET-09843" or detail.cell(6169, 2).value != "NET-09844" or detail.cell(6218, 2).value != "NET-09899" or detail.cell(6219, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 352 or pending.cell(345, 2).value != "NET-09849" or pending.cell(352, 2).value != "NET-09897":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9265 or params.cell(9237, 2).value != "NET-09844" or params.cell(9265, 2).value != "NET-09898":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6218"
    params.auto_filter.ref = "A1:H9265"
    pending.auto_filter.ref = "A1:F352"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 13，系列级参数 0，三方 0，仍未找到 29，待核 8，并入别名 0。口数只抄标题正好是这一款的那一栏。连字符和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 13, 0, 0, 29, 8, 0)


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

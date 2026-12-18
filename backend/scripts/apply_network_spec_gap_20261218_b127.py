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
BATCH = "网络规格补采20261218-b127"
START = 6219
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
    + list(range(46970, 47364)) + list(range(47365, 47385))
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
    "NET-09849", "NET-09851", "NET-09865", "NET-09866", "NET-09868", "NET-09869", "NET-09894", "NET-09897",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385))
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


S2100P = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/Operator/S2100/"
S2100QS = "https://www.h3c.com/cn/d_201809/1108454_30005_0.htm"
S2126T = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S2600_S2100/S2126T/"
S2126TQS = "https://www.h3c.com/cn/d_201012/705253_30005_0.htm"
S2126SI = "https://www.h3c.com/cn/d_200712/327165_30005_0.htm"
S2600P = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S2600_S2100/S2600/"
S2600QS = "https://www.h3c.com/cn/d_201808/1107064_30005_0.htm"
S2600V2P = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S2600_S2100/S2600V2/"
S26GF = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/SMB/Mini/Mini_Switches/S5G-P-U_S9G-P-U/Quick_Starts/Quick_Installation/H3C_Mini_S16G_HP_U_S26GF_U_QS-19081/"
S3026E = "https://www.h3c.com/cn/d_200712/327146_30005_0.htm"
S3026EF = "https://www.h3c.com/cn/d_200712/327145_30005_0.htm"
S3026FM = "https://www.h3c.com/cn/d_200712/327148_30005_0.htm"
S3026CSI = "https://www.h3c.com/cn/d_200712/327163_30005_0.htm"
S3026C = "http://www.h3c.com/cn/d_200901/625914_30005_0.htm"
S3050C = "https://www.h3c.com/cn/d_200812/624077_30005_0.htm"
S3100M = "http://www.h3c.com/cn/d_201108/722283_30005_0.htm"
P2126T = "24个10/100BASE-T自协商的以太网端口，2个10/100/1000BASE-T自协商的以太网端口（Combo端口，电口优先）"
P2610 = "8个10/100Base-TX电口+2个Combo口"
P2626 = "24个10/100Base-TX电口+2个Combo口"
P48 = "48个10/100Base-TX电口+2个10/100/1000Base-T电口+2个100/1000Base-X SFP光口"
P26GF = "24个10/100/1000Base-T电口，2个1000Base-X SFP光口"

ROWS = [
    review("NET-09900", "S2126-PWR", S2100P,
           "产品页设备最大功率≤795W、PoE整机最大输出370W。快速入门交流满负荷470W、PoE总功率385W，直流满负荷810W、PoE总功率740W。整条没有写入。没有把S2126的口数写过来。"),
    miss("NET-09901", "S2126SI", S2126SI,
         "停售公告写的是S2126-SI，中间有连字符，不是整串S2126SI。没有把24个FE写过来，也没有抄S2126-EI。"),
    exact("NET-09902", "S2126T", S2126T, P2126T,
          "产品页型号列是S2126T。固定端口是24个10/100BASE-T加2个Combo千兆电口，电口优先。可选的2个SFP是Combo光口，没有另算。Console不是业务口。产品页功耗<17W，快速入门最大功耗17W，数字都是17。重量都是2.7kg，尺寸都是440×230×44。可机架安装和44mm没有写成U。没有抄S2126-EI的24个口和14W，也没有抄S2126。",
          [port(P2126T), power("功耗<17W")]),
    exact("NET-09903", "S2152", S2100QS, P48,
          "快速入门型号列是S2152。端口是48个10/100Base-TX电口、2个10/100/1000Base-T电口和2个100/1000Base-X SFP光口。静态10W、满负荷≤22W是两行，产品页设备最大功率也是≤22W。Console是管理口。44mm没有写成U。没有抄S2110的8个口。",
          [port(P48), power("功耗（静态）10W"), power("功耗（满负荷时）≤22W")]),
    miss("NET-09904", "S2600", S2600P,
         "页面型号列是S2610、S2610-PWR、S2626、S2626-PWR、S2626-HPWR、S2652，不是整串S2600。没有把某一栏的口数写成系列口。"),
    miss("NET-09905", "S2600V2", S2600V2P,
         "页面型号列是S2610V2、S2626V2等带后缀的型号，不是整串S2600V2。没有把子型号的口数写过来。"),
    review("NET-09906", "S2610", S2600P,
           "产品页设备最大功率≤8W，快速入门满负荷≤11W。口数都是8个百兆加2个Combo，功耗对不上，整条没有写入。"),
    exact("NET-09907", "S2610-PWR", S2600QS, P2610,
          "快速入门型号列是S2610-PWR。端口是8个10/100Base-TX电口加2个Combo口。产品页把这2个口写成100/1000 Base-X SFP（Combo），没有另算。静态6W。设备最大功率≤90W，PoE整机最大输出65W、单端口不超过30W，产品页和快速入门数字一样。44mm没有写成U。没有抄S2110。",
          [port(P2610), power("功耗（静态）6W"), power("设备最大功率≤90W"), power("PoE单个端口对外供电功率不超过30W，对外供电总功率不超过65W")]),
    exact("NET-09908", "S2626", S2600QS, P2626,
          "快速入门型号列是S2626。端口是24个10/100Base-TX电口加2个Combo口。静态8W，满负荷≤12W，产品页设备最大功率也是≤12W。Console是管理口。44mm没有写成U。",
          [port(P2626), power("功耗（静态）8W"), power("功耗（满负荷时）≤12W")]),
    review("NET-09909", "S2626-HPWR", S2600P,
           "产品页外形尺寸440×238×44，快速入门是440×260×44。交流和直流功耗也不同。尺寸对不上，整条没有写入。"),
    review("NET-09910", "S2626-PWR", S2600P,
           "产品页重量≤2.2kg，快速入门和版本说明是≤3.3kg。口数和功耗对得上，重量对不上，整条没有写入。"),
    exact("NET-09911", "S2652", S2600QS, P48,
          "快速入门型号列是S2652。端口是48个10/100Base-TX电口、2个10/100/1000Base-T电口和2个100/1000Base-X SFP光口。静态10W，满负荷≤22W，产品页设备最大功率也是≤22W。44mm没有写成U。",
          [port(P48), power("功耗（静态）10W"), power("功耗（满负荷时）≤22W")]),
    exact("NET-09912", "S26GF-U", S26GF, P26GF,
          "快速入门规格表简称栏是S26GF-U。电口是24个10/100/1000Base-T，光口是2个1000Base-X SFP，两行都写入。静态7.8W，满负荷≤18W。44mm没有写成U。升级版那一栏写的是S26GF-U升级版，没有并过来。",
          [port(P26GF), power("功耗（静态）7.8W"), power("功耗（满负荷时）≤18W")]),
    miss("NET-09913", "LS3050C", S3050C,
         "停售公告写的是S3050C，不是整串LS3050C。没有把48个FE写过来。"),
    miss("NET-09914", "LSS3026C", S3026C,
         "停售公告写的是S3026C，不是整串LSS3026C。没有把24个FE写过来。"),
    miss("NET-09915", "S3026CSI", S3026CSI,
         "停售公告写的是S3026C-SI，中间有连字符，不是整串S3026CSI。没有把24个FE写过来。"),
    miss("NET-09916", "S3026E", S3026E,
         "停售公告是替代对照，插槽不是固定口。没有把24个FE写成这一款的规格栏。"),
    miss("NET-09917", "S3026EFM", S3026EF,
         "停售公告是替代对照，插槽不是固定口。没有把12个光口写成规格栏，也没有并进带连字符的S3026E-FM。"),
    miss("NET-09918", "S3026EFS", S3026EF,
         "停售公告是替代对照，插槽不是固定口。没有把12个光口写成规格栏。"),
    miss("NET-09919", "S3026FM", S3026FM,
         "停售公告是替代对照，插槽不是固定口。没有把12个光口写成规格栏。"),
    gone("NET-09920", "S3026GSI", "停售名单写的是S3026G-SI，中间有连字符，不是整串S3026GSI。"),
    miss("NET-09921", "S3050C", S3050C,
         "停售公告型号写成S 3050C，中间有空格，替代对照不是规格栏。没有把48个FE写过来。"),
    miss("NET-09922", "LS310016TPSIH3", S3100M,
         "安装手册型号是S3100-16TP-SI，不是整串LS310016TPSIH3。没有把16个口写过来，也没有抄LS3100V226TPPWREI的1.0。"),
    miss("NET-09923", "LS310026TPEIH3A", S3100M,
         "安装手册型号是S3100-26TP-EI，不是整串LS310026TPEIH3A。没有把口数写过来。"),
    miss("NET-09924", "LS310026TPSIH3", S3100M,
         "安装手册型号是S3100-26TP-SI，不是整串LS310026TPSIH3。没有把口数写过来。"),
    miss("NET-09925", "LS310052PH3", S3100M,
         "安装手册没有整串LS310052PH3这一栏。没有从型号里的数字猜口数。"),
    miss("NET-09926", "LS310052TPUM", S3100M,
         "安装手册型号是S3100-52TP-UM，不是整串LS310052TPUM。没有把口数写过来。"),
    miss("NET-09927", "LS31008TPSIH3", S3100M,
         "安装手册型号是S3100-8TP-SI，不是整串LS31008TPSIH3。没有把口数写过来。"),
    miss("NET-09929", "LSS310016CSIAC", S3100M,
         "安装手册型号是S3100-16C-SI，交流和直流是两种机型，不是整串LSS310016CSIAC。没有把16个口写过来。"),
    miss("NET-09930", "LSS310016CSIDC", S3100M,
         "安装手册型号是S3100-16C-SI的直流机型，不是整串LSS310016CSIDC。没有并进交流款。"),
    miss("NET-09931", "LSS310016TSIAC", S3100M,
         "安装手册型号是S3100-16T-SI，不是整串LSS310016TSIAC。没有把口数写过来。"),
    miss("NET-09932", "LSS310026CSIAC", S3100M,
         "安装手册型号是S3100-26C-SI，不是整串LSS310026CSIAC。没有把口数写过来。"),
    miss("NET-09933", "LSS310026CSIDC", S3100M,
         "安装手册没有整串LSS310026CSIDC这一栏。没有并进交流款。"),
    miss("NET-09934", "LSS310026TSIAC", S3100M,
         "安装手册型号是S3100-26T-SI，不是整串LSS310026TSIAC。没有把口数写过来。"),
    miss("NET-09935", "LSS31008CSIAC", S3100M,
         "安装手册型号是S3100-8C-SI，不是整串LSS31008CSIAC。没有把口数写过来。"),
    miss("NET-09936", "LSS31008CSIDC", S3100M,
         "安装手册没有整串LSS31008CSIDC这一栏。没有并进交流款。"),
    miss("NET-09937", "LSS31008TSIAC", S3100M,
         "安装手册型号是S3100-8T-SI，不是整串LSS31008TSIAC。没有把口数写过来。"),
    miss("NET-09938", "S3100", S3100M,
         "安装手册列出的是S3100-16TP-SI等具体型号，不是整串S3100。没有把某一款的口数写成系列口。"),
    miss("NET-09939", "S310016CSI(AC)", S3100M,
         "安装手册型号是S3100-16C-SI，有连字符，不是整串S310016CSI(AC)。括号和AC没有去掉，没有把16个口写过来。"),
    miss("NET-09940", "S310016CSI(DC)", S3100M,
         "安装手册型号是S3100-16C-SI的直流机型，不是整串S310016CSI(DC)。没有并进交流款。"),
    miss("NET-09941", "S310016TPEI", S3100M,
         "安装手册型号是S3100-16TP-EI，有连字符，不是整串S310016TPEI。没有把口数写过来。"),
    miss("NET-09942", "S310016TPPWREI", S3100M,
         "安装手册型号是S3100-16TP-PWR-EI，有连字符，不是整串S310016TPPWREI。没有把口数写过来。"),
    miss("NET-09944", "S310016TPSI(AC)", S3100M,
         "安装手册型号是S3100-16TP-SI，有连字符，不是整串S310016TPSI(AC)。没有抄S3100-16TP-SI的口数，机架高度仍空。"),
    miss("NET-09945", "S310016TSIDC", S3100M,
         "安装手册型号是S3100-16T-SI，不是整串S310016TSIDC。没有把口数写过来。"),
    miss("NET-09946", "S310026TPEI", S3100M,
         "安装手册型号是S3100-26TP-EI，有连字符，不是整串S310026TPEI。没有把口数写过来。"),
    miss("NET-09947", "S310026TPPWREI", S3100M,
         "安装手册型号是S3100-26TP-PWR-EI，有连字符，不是整串S310026TPPWREI。没有把口数写过来。"),
    miss("NET-09948", "S310026TPSI", S3100M,
         "安装手册型号是S3100-26TP-SI，有连字符，不是整串S310026TPSI。没有把口数写过来。"),
    miss("NET-09949", "S310026TPSI(AC)", S3100M,
         "安装手册型号是S3100-26TP-SI，不是整串S310026TPSI(AC)。括号和AC没有去掉。"),
    miss("NET-09950", "S310026TPSI(UM)", S3100M,
         "安装手册有S3100-26TP-SI和S3100-26TP-UM，都有连字符，不是整串S310026TPSI(UM)。没有抄S3100-26TP-UM的口数，机架高度仍空。"),
    miss("NET-09952", "S310026TSI(DC)", S3100M,
         "安装手册型号是S3100-26T-SI，不是整串S310026TSI(DC)。括号和DC没有去掉。"),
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
    if counts != {"完全匹配": 6, "仍未找到": 40, "待核": 4}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 18:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47384:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47384).model != "S2126-EI":
        raise RuntimeError("47384")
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
    if unmapped(db) != 6079:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47384, True):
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
    if new_ids != list(range(47385, 47391)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47385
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
    if unmapped(db) != 6073:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47390, True):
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
    if detail.cell(6218, 2).value != "NET-09899" or detail.cell(6218, 4).value != "S2126EIENTAC" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(352, 2).value != "NET-09897" or pending.max_row != 352 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9265:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9265, 2).value != "NET-09898":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6121, 6218)}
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
    if detail.cell(6218, 2).value != "NET-09899" or detail.cell(6219, 2).value != "NET-09900" or detail.cell(6268, 2).value != "NET-09952" or detail.cell(6269, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 356 or pending.cell(353, 2).value != "NET-09900" or pending.cell(356, 2).value != "NET-09910":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9283 or params.cell(9266, 2).value != "NET-09902" or params.cell(9283, 2).value != "NET-09912":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6268"
    params.auto_filter.ref = "A1:H9283"
    pending.auto_filter.ref = "A1:F356"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 6，系列级参数 0，三方 0，仍未找到 40，待核 4，并入别名 0。口数只抄标题正好是这一款的那一栏。连字符、括号和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 6, 0, 0, 40, 4, 0)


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

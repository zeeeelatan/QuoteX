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
BATCH = "网络规格补采20261218-b128"
START = 6269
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
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47391))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47391))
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


S310052 = "http://www.h3c.com/cn/d_200802/335010_30005_0.htm"
S3100M = "http://www.h3c.com/cn/d_201108/722283_30005_0.htm"
S3100V2 = "http://www.h3c.com/cn/d_201706/1007250_30005_0.htm"
S3100V2S = "https://www.h3c.com/cn/d_201108/722313_30005_0.htm"
S3100V3 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S3100V3/S3100V3-SI/Home/Detail_Material_List/Specifications/"
S3100WN = "http://www.h3c.com/cn/d_201803/1068843_30005_0.htm"
S3110 = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S3110/S3110-SI/"
S3500EA = "https://www.h3c.com/cn/d_201103/710159_30005_0.htm"
S3500V2 = "http://www.h3c.com/cn/d_201706/1007263_30005_0.htm"
S3528EOL = "https://www.h3c.com/cn/d_200808/613576_30005_0.htm"
S3600M = "https://www.h3c.com/cn/d_200802/335251_30005_0.htm"
S3600V2 = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S3600/S3600V2/"
P52 = "48个10/100M电口和4个千兆SFP口"
P52TP = "48个10/100Base-TX以太网口，2个1000Base-T以太网口，4个1000Base-X SFP口（其中2个和1000Base-T以太网口组成Combo口）"
P3528 = "24个10/100Base-TX以太网口，2个1000Base-T以太网口，4个1000Base-X SFP口（其中2个和1000Base-T以太网口组成Combo口）"
P3528F = "24个100Base-X SFP口，2个1000Base-T以太网口，4个1000Base-X SFP口（其中2个和1000Base-T以太网口组成Combo口）"
P3552 = "48个10/100Base-TX以太网口，2个1000Base-T以太网口，4个1000Base-X SFP口（其中2个和1000Base-T以太网口组成Combo口）"

ROWS = [
    exact("NET-09953", "S3100-52P", S310052, P52,
          "安装手册型号列是S3100-52P。业务端口是48个10/100M电口和4个千兆SFP口，总业务端口数52是这两项相加。Console不是业务口。中英文满负荷功耗都是50W。43.6mm没有写成U。没有抄S2152的48个口。",
          [port(P52), power("功耗（满负荷时）50W")]),
    miss("NET-09955", "S310052TPSI(UM)", S3100M,
         "安装手册型号是S3100-52TP-SI或S3100-52TP-UM，有连字符，不是整串S310052TPSI(UM)。没有把口数写过来，机架高度保持原值。"),
    miss("NET-09957", "S31008TPPWREI", S3100M,
         "安装手册型号是S3100-8TP-PWR-EI，有连字符，不是整串S31008TPPWREI。没有把口数写过来。"),
    miss("NET-09959", "S31008TPSI(AC)", S3100M,
         "安装手册型号是S3100-8TP-SI，有连字符，不是整串S31008TPSI(AC)。括号和AC没有去掉，没有抄S3100-8TP-SI的口数。"),
    miss("NET-09960", "S31008TSI(DC)", S3100M,
         "安装手册型号是S3100-8T-SI，不是整串S31008TSI(DC)。没有把口数写过来。"),
    miss("NET-09961", "S3100-EI", S3100M,
         "安装手册列出S3100-16TP-EI等具体型号，不是整串S3100-EI。没有把某一款的口数写成系列口。"),
    miss("NET-09962", "S3100-SI", S3100M,
         "安装手册列出S3100-16TP-SI等具体型号，不是整串S3100-SI。没有并进S3100-SI(UM)。"),
    miss("NET-09963", "S3100-SI(UM)", S3100M,
         "安装手册型号是S3100-26TP-SI(UM)或S3100-52TP-SI(UM)，不是整串S3100-SI(UM)。没有把口数写过来。"),
    miss("NET-09964", "S3100-UM", S3100M,
         "安装手册型号是S3100-26TP-UM和S3100-52TP-UM，不是整串S3100-UM。没有把口数写过来，机架高度保持原值。"),
    exact("NET-09971", "S3100V2-52TP", S3100V2, P52TP,
          "安装指导规格表标题是S3100V2-52TP。48个10/100Base-TX，2个1000Base-T，4个1000Base-X SFP，其中2个SFP和千兆电口组成Combo，没有另算。静态30W，满负荷41W。Console不是业务口。43.6mm没有写成U。没有抄8TP、16TP、26TP的口数。",
          [port(P52TP), power("功耗（静态）30W"), power("功耗（满负荷时）41W")]),
    miss("NET-09975", "S3100V2-EI", S3100V2S,
         "安装指导列出S3100V2-8TP-EI、S3100V2-16TP-EI、S3100V2-26TP-EI，不是整串S3100V2-EI。没有把某一款的口数写成系列口。"),
    miss("NET-09976", "S3100V2-SI", S3100V2S,
         "安装指导列出S3100V2-8TP-SI、S3100V2-16TP-SI、S3100V2-26TP-SI，不是整串S3100V2-SI。没有把某一款的口数写成系列口。"),
    miss("NET-09991", "S3100V3-EI", S3100V3,
         "规格页型号列是S3100V3-10TP-SI等SI具体型号，不是整串S3100V3-EI。没有把口数写过来。"),
    miss("NET-09992", "S3100V3-SI", S3100V3,
         "页面列出的是S3100V3-10TP-SI等具体型号，不是整串S3100V3-SI。没有把口数写过来。"),
    miss("NET-09993", "S3110", S3110,
         "页面型号是S3110-10TP-SI、S3110-26TP-SI、S3110-52TP-SI，不是整串S3110。没有把口数写成系列口。"),
    miss("NET-10002", "S3110-SI", S3110,
         "页面型号列是S3110-10TP-SI、S3110-26TP-SI、S3110-52TP-SI，不是整串S3110-SI。没有把8个、24个或48个口写成这一款。"),
    miss("NET-10006", "S3100V2-WiNet", S3100WN,
         "用户手册型号列是S3100V2-26TP-WiNet和S3100V2-52TP-WiNet，不是整串S3100V2-WiNet。没有把口数写过来。"),
    gone("NET-10007", "LS3526E", "没有并进S3526，也没有从型号里的数字猜口数。"),
    gone("NET-10008", "LSS3526C", "没有并进S3526C，也没有从型号里的数字猜口数。"),
    gone("NET-10009", "LSS3528G", "没有并进S3528G，也没有把24个口写过来。"),
    gone("NET-10010", "LSS3552G", "没有并进S3552G，也没有把48个口写过来。"),
    miss("NET-10011", "S3500", S3500EA,
         "快速入门列出S3528TP-EA、S3552P-EA等具体型号，不是整串S3500。没有把某一款的口数写成系列口。"),
    miss("NET-10012", "S3500-EA", S3500EA,
         "快速入门型号列是S3528TP-EA、S3528P-EA、S3552P-EA等，不是整串S3500-EA。没有并进S3500-EA V2，也没有把某一栏的口数写过来。"),
    miss("NET-10013", "S3500-EA V2", S3500V2,
         "规格表型号列是S3528-EA、S3552TP-EA、S3528FP-EA，不是整串S3500-EA V2。空格和V2没有去掉，没有把某一栏的口数写成系列口。"),
    exact("NET-10014", "S3528-EA", S3500V2, P3528,
          "规格表型号列是S3528-EA。24个10/100Base-TX，2个1000Base-T，4个1000Base-X SFP，其中2个和千兆电口组成Combo，没有另算。静态22W，满负荷31W。交流和直流是输入接口，功耗是同一个数字。43.6mm没有写成U。没有并进S3500-EA或S3528TP-EA。",
          [port(P3528), power("功耗（静态）22W"), power("功耗（满负荷时）31W")]),
    exact("NET-10015", "S3528FP-EA", S3500V2, P3528F,
          "规格表型号列是S3528FP-EA。24个100Base-X SFP是固定口。2个1000Base-T，4个1000Base-X SFP，其中2个和千兆电口组成Combo，没有另算。静态26W，满负荷60W。43.6mm没有写成U。",
          [port(P3528F), power("功耗（静态）26W"), power("功耗（满负荷时）60W")]),
    miss("NET-10016", "S3528G", S3528EOL,
         "停售公告是替代对照，不是规格栏。没有把24个FE和4个GBIC写成这一款的规格。"),
    miss("NET-10017", "S3528P", S3528EOL,
         "停售公告是替代对照，不是规格栏。没有把24个FE写过来。"),
    miss("NET-10018", "S3552F", S3528EOL,
         "停售公告写的是插槽，插槽不是固定口。没有把口数写过来。"),
    miss("NET-10019", "S3552FHI", S3528EOL,
         "停售公告写的是S3552F-HI，中间有连字符，不是整串S3552FHI。插槽不是固定口。"),
    miss("NET-10020", "S3552G", S3528EOL,
         "停售公告是替代对照，不是规格栏。没有把48个FE写过来。"),
    miss("NET-10021", "S3552P", S3528EOL,
         "停售公告是替代对照，不是规格栏。没有把48个FE写过来。"),
    exact("NET-10022", "S3552TP-EA", S3500V2, P3552,
          "规格表型号列是S3552TP-EA。48个10/100Base-TX，2个1000Base-T，4个1000Base-X SFP，其中2个和千兆电口组成Combo，没有另算。订货行也是48FE+4SFP+2GE Combo。静态32W，满负荷43W。43.6mm没有写成U。没有抄S2152。",
          [port(P3552), power("功耗（静态）32W"), power("功耗（满负荷时）43W")]),
    miss("NET-10023", "LS360028FEI", S3600M,
         "安装手册型号是S3600-28F-EI，有连字符，不是整串LS360028FEI。没有把口数写过来。"),
    miss("NET-10024", "LS360028PEI", S3600M,
         "安装手册型号是S3600-28P-EI，有连字符，不是整串LS360028PEI。没有把口数写过来。"),
    miss("NET-10025", "LS360028PPWREI", S3600M,
         "安装手册型号是S3600-28P-PWR-EI，有连字符，不是整串LS360028PPWREI。没有把口数写过来。"),
    miss("NET-10026", "LS360028PSI", S3600M,
         "安装手册型号是S3600-28P-SI，有连字符，不是整串LS360028PSI。没有把口数写过来。"),
    miss("NET-10027", "LS360028TPSI", S3600M,
         "安装手册型号是S3600-28TP-SI，有连字符，不是整串LS360028TPSI。没有把口数写过来。"),
    miss("NET-10028", "LS360052PEI", S3600M,
         "安装手册型号是S3600-52P-EI，有连字符，不是整串LS360052PEI。没有把口数写过来。"),
    miss("NET-10029", "LS360052PPWREI", S3600M,
         "安装手册型号是S3600-52P-PWR-EI，有连字符，不是整串LS360052PPWREI。没有把口数写过来。"),
    miss("NET-10030", "LS360052PSI", S3600M,
         "安装手册型号是S3600-52P-SI，有连字符，不是整串LS360052PSI。没有把口数写过来。"),
    miss("NET-10040", "LSS360028FEI", S3600M,
         "安装手册型号是S3600-28F-EI，不是整串LSS360028FEI。没有把口数写过来。"),
    gone("NET-10041", "LSS361028P", "没有并进S3610-28P，也没有从型号里的数字猜口数。"),
    gone("NET-10042", "LSS361028TP", "没有并进S3610-28TP，也没有从型号里的数字猜口数。"),
    gone("NET-10043", "LSS361052P", "没有并进S3610-52P，也没有从型号里的数字猜口数。"),
    miss("NET-10044", "S3600", S3600M,
         "安装手册列出S3600-28P-SI、S3600-52P-SI等具体型号，不是整串S3600。没有把28口或52口写成系列口。"),
    miss("NET-10053", "S3600-EI", S3600M,
         "安装手册型号列是S3600-28P-EI、S3600-28F-EI、S3600-52P-EI，不是整串S3600-EI。没有把某一栏的口数写成系列口。"),
    miss("NET-10054", "S3600-SI", S3600M,
         "安装手册型号列是S3600-28P-SI、S3600-28TP-SI、S3600-52P-SI，不是整串S3600-SI。没有把某一栏的口数写成系列口。"),
    miss("NET-10064", "S3600V2-EI", S3600V2,
         "页面型号是S3600V2-28TP-EI、S3600V2-52TP-EI等，不是整串S3600V2-EI。没有把28口或52口写过来。"),
    miss("NET-10065", "S3600V2-SI", S3600V2,
         "页面型号是S3600V2-28TP-SI、S3600V2-52TP-SI等，不是整串S3600V2-SI。没有把口数写过来。"),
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
    if counts != {"完全匹配": 5, "仍未找到": 45}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 14:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47390:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47390).model != "S26GF-U":
        raise RuntimeError("47390")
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
    if unmapped(db) != 6074:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47390, True):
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
    if new_ids != list(range(47391, 47396)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47391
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
    if unmapped(db) != 6069:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47395, True):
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
    if detail.cell(6268, 2).value != "NET-09952" or detail.cell(6268, 4).value != "S310026TSI(DC)" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(357, 2).value != "NET-09902" or pending.max_row != 357 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9281:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9281, 2).value != "NET-09912":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6221, 6268)}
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
    if detail.cell(6268, 2).value != "NET-09952" or detail.cell(6269, 2).value != "NET-09953" or detail.cell(6318, 2).value != "NET-10065" or detail.cell(6319, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 357 or pending.cell(357, 2).value != "NET-09902":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9295 or params.cell(9282, 2).value != "NET-09953" or params.cell(9295, 2).value != "NET-10022":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6318"
    params.auto_filter.ref = "A1:H9295"
    pending.auto_filter.ref = "A1:F357"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 5，系列级参数 0，三方 0，仍未找到 45，待核 0，并入别名 0。口数只抄标题正好是这一款的那一栏。连字符、括号和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 5, 0, 0, 45, 0, 0)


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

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
BATCH = "网络规格补采20261218-b124"
START = 6069
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
VSPEC = "http://www.h3c.com/cn/d_201901/1148602_30003_0.htm"
S1016QS = "http://www.h3c.com/cn/d_201806/1088829_30005_0.htm"
S1026T = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1000/S1026T/"
S1026E = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1000/S1026E/"
S1048QS = "http://www.h3c.com/cn/d_201806/1088833_30005_0.htm"
S1050E = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1000/S1050T-E/"
S105X = "https://www.h3c.com/cn/d_201705/990838_30003_0.htm"
S1126 = "http://www.h3c.com/cn/d_200712/323939_30005_0.htm"
S1200F = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1200-F/"
S1200V = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1200V/"
S1208D = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1300_1200/S1208D/"
R2100 = "https://www.h3c.com/cn/Products_And_Solution/IntelligentTerminalProducts/Star_Products/Home_Network/R/H3C_Magic_R300-2100M/"
R365 = "https://www.h3c.com/cn/d_201905/1181302_30005_0.htm"
WARRANTY = "http://www.h3c.com/cn/d_200711/319303_30005_0.htm"
S1000V = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1000/S1000V/"
S1005 = "http://www.h3c.com/cn/d_201901/1147007_30005_0.htm"
S1008A = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/S1000/S1008A/"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47342))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969]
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
    "NET-09583", "NET-09613",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324)
PORT_47322 = "千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27"
RACKS = {
    "S10504": 8.0, "S10506": 8.0, "S10506X": 9.0, "S10508": 14.0, "S10510": 14.0,
    "S10508-V": 20.0, "S10508X-V": 21.0, "S10510X": 15.0, "S10512": 18.0,
    "QuidwayS1216": 1.0, "QuidwayS1224": 1.0,
}
P8 = "8个10/100自适应以太网端口"
P16 = "16个10/100自适应以太网端口"
P16TX = "16个10/100Base-TX自适应端口"
P24TX = "24个10/100Base-TX自适应端口"
P5 = "5个10/100/1000M以太网端口"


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
        f"新华三官网检索没有打开 {model} 的规格栏。没有互抄，大小写、连字符、方括号、&、WiNet 和空格没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis)


def port(value):
    return ("接口", "端口", value)


def power(value):
    return ("功耗", "设备功耗", value)


def tall(value):
    return ("外观", "机箱高度", value)


ROWS = [
    miss("NET-09699", "R300-1200千兆路由器", R2100,
         "打开的产品页是Magic R300-2100M，不是整串R300-1200千兆路由器。没有把4个电口写过来，1200也没有当成整机功耗。"),
    miss("NET-09700", "R300-2100千兆路由器", R2100,
         "产品页标题是Magic R300-2100M，多了Magic和末尾的M，不是整串R300-2100千兆路由器。没有把4个电口写过来，2100也没有当成整机功耗。"),
    miss("NET-09701", "R365", R365,
         "用户手册有R365这一列，只写了网口速率千兆，没有端口数量。没有把千兆补成口数，无线速率也没有写成吞吐。"),
    miss("NET-09702", "QuidwayS1008D", WARRANTY,
         "保修列表写的是Quidway S或Aolynk加空格，不是整串QuidwayS1008D。没有把描述里的口数写过来。"),
    miss("NET-09703", "QuidwayS1008P", WARRANTY,
         "保修列表没有整串QuidwayS1008P。Quidway前缀和空格没有去掉，没有抄S1008P。"),
    miss("NET-09704", "QuidwayS1008V", WARRANTY,
         "保修列表型号是S1008V，不是整串QuidwayS1008V。没有把S1008V的口数写过来。"),
    miss("NET-09705", "QuidwayS1016R", WARRANTY,
         "保修列表写的是Quidway S1016，中间有空格，也没有R，不是整串QuidwayS1016R。没有抄S1016R。"),
    miss("NET-09706", "QuidwayS1024", WARRANTY,
         "保修列表写的是Quidway S1024，中间有空格，不是整串QuidwayS1024。没有抄S1024。"),
    miss("NET-09707", "QuidwayS1024R", WARRANTY,
         "保修列表没有整串QuidwayS1024R。没有抄S1024R。"),
    miss("NET-09708", "QuidwayS1026T", WARRANTY,
         "保修列表写的是Quidway S1026T，中间有空格，不是整串QuidwayS1026T。没有抄S1026T。"),
    miss("NET-09709", "QuidwayS1048", WARRANTY,
         "保修列表写的是Quidway S1048，中间有空格，不是整串QuidwayS1048。没有抄S1048。"),
    miss("NET-09710", "QuidwayS1050T", WARRANTY,
         "保修列表写的是Quidway S1050T，中间有空格，不是整串QuidwayS1050T。没有抄S1050T。"),
    miss("NET-09711", "S1000", S1000V,
         "页面是S1000V系列，型号列是S1008V等带后缀的型号，没有整串S1000。没有把那些口数写过来。"),
    miss("NET-09712", "S1000V", S1000V,
         "页面是S1000V系列，型号列是S1008V、S1016V等具体型号，没有整串S1000V的单一口数。没有把某一列写成系列口。"),
    miss("NET-09713", "S1005HPWR", S1005,
         "快速入门标题是S1005-HPWR，中间有连字符，不是整串S1005HPWR。手册要下载，页面上没有口数。没有把连字符去掉。"),
    miss("NET-09716", "S1008A-S", S1008A,
         "产品页型号列是S1008A，不是S1008A-S。没有抄已有的S1008A。"),
    miss("NET-09717", "S1008D", WARRANTY,
         "保修列表型号是S1008D，描述是订货名，没有这一款的规格表。没有从描述里的8-port写成端口。"),
    miss("NET-09718", "S1008P", WARRANTY,
         "保修列表型号是S1008P，描述是订货名，没有这一款的规格表。没有从型号末尾的P猜PoE口数。"),
    exact("NET-09719", "S1008V", VSPEC,
          P8,
          "规格表型号列是S1008V。固定端口是8个10/100自适应以太网端口。功耗≤2.6W。POE是NA，没有写成供电。12VDC是输入电压。27mm没有写成U。没有抄S1008V-PWR。",
          [port(P8), power("功耗≤2.6W")]),
    exact("NET-09720", "S1008V -HPWR", VSPEC,
          P8,
          "规格表型号列是S1008V -HPWR，连字符前的空格留着。固定端口是8个10/100自适应以太网端口。功耗≤146W，POE是125W。型号里的HPWR没有当成整机功耗。44mm没有写成U。没有并进S1008V-PWR，也没有并进没有空格的S1008V-HPWR。",
          [port(P8), power("功耗≤146W"), power("POE 125W")]),
    exact("NET-09721", "S1008V-PWR", VSPEC,
          P8,
          "规格表型号列是S1008V-PWR。固定端口是8个10/100自适应以太网端口。功耗≤71W，POE是60W。44mm没有写成U。没有并进S1008V -HPWR。",
          [port(P8), power("功耗≤71W"), power("POE 60W")]),
    exact("NET-09722", "S1016", S1016QS,
          P16TX,
          "快速入门型号列是S1016。正文写16个固定的10/100Base-TX自适应端口，规格表端口数是16。最大功耗<6W。44mm没有写成U。没有抄S1016R或S1016V。",
          [port(P16TX), power("最大功耗<6W")]),
    exact("NET-09723", "S1016R", S1016QS,
          P16TX,
          "快速入门型号列是S1016R。和S1016一样是16个10/100Base-TX自适应端口，最大功耗<6W。44mm没有写成U。没有抄S1016。",
          [port(P16TX), power("最大功耗<6W")]),
    exact("NET-09724", "S1016V", VSPEC,
          P16,
          "规格表型号列是S1016V。固定端口是16个10/100自适应以太网端口。功耗≤2.2W。POE是NA。44mm没有写成U。没有抄S1016。",
          [port(P16), power("功耗≤2.2W")]),
    exact("NET-09725", "S1016V -HPWR", VSPEC,
          P16,
          "规格表型号列是S1016V -HPWR，连字符前的空格留着。固定端口是16个10/100自适应以太网端口。功耗≤188W，POE是180W。型号里的HPWR没有当成整机功耗。44mm没有写成U。没有并进S1016V-PWR。",
          [port(P16), power("功耗≤188W"), power("POE 180W")]),
    exact("NET-09726", "S1016V-PWR", VSPEC,
          P16,
          "规格表型号列是S1016V-PWR。固定端口是16个10/100自适应以太网端口。功耗这一格页面写的是≤146，没有带W。POE这一格是125w。44mm没有写成U。没有并进S1016V -HPWR。",
          [port(P16), power("功耗≤146"), power("POE 125w")]),
    exact("NET-09727", "S1024", S1016QS,
          P24TX,
          "快速入门型号列是S1024。正文写24个固定的10/100Base-TX自适应端口，规格表端口数是24。最大功耗<9W。44mm没有写成U。没有抄S1024R。",
          [port(P24TX), power("最大功耗<9W")]),
    gone("NET-09728", "S1024P", "没有打开整串S1024P的规格栏。没有从S1024或型号末尾的P抄口数。"),
    exact("NET-09729", "S1024R", S1016QS,
          P24TX,
          "快速入门型号列是S1024R。和S1024一样是24个10/100Base-TX自适应端口，最大功耗<9W。产品页的功耗<9W与这个数相同。44mm没有写成U。没有抄S1024。",
          [port(P24TX), power("最大功耗<9W")]),
    review("NET-09730", "S1026E", S1026E,
           "产品页特点写2个100/1000Mbps上行电口，规格表写2个10/100/1000Mbps。产品页功耗12W，快速入门最大功耗15W。整条没有写入。44mm没有写成U。"),
    gone("NET-09731", "S1026R", "没有打开整串S1026R的规格栏。没有从S1026E或S1026T抄口数。"),
    exact("NET-09732", "S1026T", S1026T,
          "24个10/100Mbps自适应以太网端口，2个10/100/1000Mbps自适应以太网端口",
          "产品页型号列是S1026T。规格表是24个10/100Mbps自适应以太网端口和2个10/100/1000Mbps自适应以太网端口。功耗最大13W。44mm没有写成U。流控拨码不是业务口。没有抄S1026E。",
          [port("24个10/100Mbps自适应以太网端口，2个10/100/1000Mbps自适应以太网端口"), power("功耗最大13W")]),
    exact("NET-09733", "S1048", S1048QS,
          "48个10/100Base-TX自适应以太网端口",
          "快速入门写明S1048是48个10/100Base-TX自适应以太网端口，功耗24W。44mm没有写成U。没有抄S1050T。",
          [port("48个10/100Base-TX自适应以太网端口"), power("功耗24W")]),
    exact("NET-09734", "S1050T", S1048QS,
          "48个10/100Base-TX自适应端口，2个上行千兆Combo端口（光口和电口复用）",
          "快速入门写明S1050T是48个10/100Base-TX自适应端口，加2个上行千兆Combo端口，光口和电口复用。规格表电口一侧是10/100/1000Base-TX，SFP没有另算。功耗30W。44mm没有写成U。没有抄S1050T-E。",
          [port("48个10/100Base-TX自适应端口，2个上行千兆Combo端口（光口和电口复用）"), power("功耗30W")]),
    review("NET-09735", "S1050T-E", S1050E,
           "快速入门写S1050T-E功耗28W，产品页写最大功耗30W。整条没有写入。44mm没有写成U。没有抄S1050T。"),
    miss("NET-09736", "S10500", S105X,
         "规格表型号列是S10506X、S10508X、S10508X-V、S10510X、S10516X，没有整串S10500。没有把那些RU写过来，也没有改已有型号的机架高度。"),
    miss("NET-09737", "S10500X", S105X,
         "规格表是S10500X系列里的带后缀型号，没有整串S10500X。没有把S10506X的9RU或其他型号的RU写过来。"),
    exact("NET-09747", "S10516X", S105X,
          "38RU",
          "规格表型号列是S10516X。外形尺寸这一格写了38RU。主控、业务板和交换网板是槽位，不是固定口。交流和直流是输入范围，没有瓦数，没有写成整机功耗。没有把这一格的38RU写进机架高度栏，也没有改其他型号已有的机架高度。",
          [tall("38RU")]),
    exact("NET-09748", "S1126R", S1126,
          "24个10/100Base-TX自适应端口，2个10/100/1000Base-T自适应端口",
          "用户手册型号是S1126R。固定端口是24个10/100Base-TX自适应端口和2个10/100/1000Base-T自适应端口，前面板与这个数一致。功耗13W。44mm没有写成U。流控开关不是业务口。",
          [port("24个10/100Base-TX自适应端口，2个10/100/1000Base-T自适应端口"), power("功耗13W")]),
    miss("NET-09749", "QuidwayS1205D", WARRANTY,
         "保修列表写的是Aolynk S1205D，中间有空格，不是整串QuidwayS1205D。没有把描述里的口数写过来。"),
    miss("NET-09750", "QuidwayS1208", WARRANTY,
         "保修列表写的是Quidway S1208，中间有空格，不是整串QuidwayS1208。没有抄S1208D。"),
    miss("NET-09753", "S1200", S1200F,
         "页面是S1200-F，型号列是S1200-8F和S1200-18F，没有整串S1200。连字符没有去掉，没有把那些口数写过来。"),
    exact("NET-09754", "S1200-18F", S1200F,
          "4个10/100/1000Mbps自适应以太网端口，18个1000Base-X SFP端口",
          "产品页型号列是S1200-18F。固定端口是4个10/100/1000Mbps自适应以太网端口和18个1000Base-X SFP端口。页面没有写整机功耗。44mm在尺寸中间，页面没有写U。没有抄S1200-8F。",
          [port("4个10/100/1000Mbps自适应以太网端口，18个1000Base-X SFP端口")]),
    exact("NET-09755", "S1200-8F", S1200F,
          "4个10/100/1000Mbps自适应以太网端口，8个1000Base-X SFP端口",
          "产品页型号列是S1200-8F。固定端口是4个10/100/1000Mbps自适应以太网端口和8个1000Base-X SFP端口。页面没有写整机功耗。页面没有写U。没有抄S1200-18F。",
          [port("4个10/100/1000Mbps自适应以太网端口，8个1000Base-X SFP端口")]),
    miss("NET-09756", "S1200F", S1200F,
         "产品页写的是S1200-F，中间有连字符，型号列是S1200-8F和S1200-18F，不是整串S1200F。没有把那些口数写过来。"),
    miss("NET-09757", "S1200V", S1200V,
         "页面是S1200V系列，型号列是S1205V、S1208V等带后缀的型号，没有整串S1200V。没有把某一列写成系列口。"),
    exact("NET-09758", "S1205V", S1200V,
          P5,
          "规格表型号列是S1205V。固定端口是5个10/100/1000M以太网端口，页面没有分成WAN或LAN。功耗≤3.315W。12V是输入电压。27mm没有写成U。没有抄S1205V-PWR。",
          [port(P5), power("功耗≤3.315W")]),
    exact("NET-09759", "S1205V-PWR", S1200V,
          P5,
          "规格表型号列是S1205V-PWR，和S1205V共用5个10/100/1000M以太网端口。功耗是≤67.8W，括号里的PoE是60W。订货行的4个PoE加1个GE没有另算成第二组口。44mm没有写成U。没有抄S1205V的3.315W。",
          [port(P5), power("功耗≤67.8W (PoE 60W)")]),
    miss("NET-09760", "S1208", S1208D,
         "打开的型号列是S1208D，不是整串S1208。没有把8个千兆口写过来，也没有抄S1208V。"),
    exact("NET-09761", "S1208D", S1208D,
          "8个10/100/1000Mbps自适应以太网端口",
          "产品页型号列是S1208D。固定端口是8个10/100/1000Mbps自适应以太网端口。功耗<6.5W。9V是输入电压。30mm没有写成U。没有抄S1208。",
          [port("8个10/100/1000Mbps自适应以太网端口"), power("功耗<6.5W")]),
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
    if counts != {"完全匹配": 20, "仍未找到": 28, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 41:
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
        item = db.query(NetworkDevice).filter(NetworkDevice.model == model).one()
        if item.rack_units != expected:
            raise RuntimeError((model, item.rack_units))
        found[model] = item.rack_units
    return found


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47341:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47341).model != "NX18 Plus":
        raise RuntimeError("47341")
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
    if unmapped(db) != 6121:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47341, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept_fields = field_snapshot(db)
    if kept_fields[47322] != (("端口", PORT_47322),):
        raise RuntimeError(kept_fields[47322])
    if kept_fields[47323] != (("机箱高度", "3U"), ("设备功耗", "最大功率350W")):
        raise RuntimeError(kept_fields[47323])
    if kept_fields[47324] != (("机箱高度", "4U"), ("设备功耗", "整机最大功耗434W")):
        raise RuntimeError(kept_fields[47324])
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
    if new_ids != list(range(47342, 47362)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47342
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
    if unmapped(db) != 6101:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47361, True):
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
    if detail.cell(6068, 2).value != "NET-09698" or detail.cell(6068, 4).value != "PE501" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(325, 2).value != "NET-09613" or pending.max_row != 325 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9175:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9175, 2).value != "NET-09694":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6019, 6068)}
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
    if detail.cell(6068, 2).value != "NET-09698" or detail.cell(6069, 2).value != "NET-09699" or detail.cell(6118, 2).value != "NET-09761" or detail.cell(6119, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 327 or pending.cell(326, 2).value != "NET-09730" or pending.cell(327, 2).value != "NET-09735":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9216 or params.cell(9176, 2).value != "NET-09719" or params.cell(9216, 2).value != "NET-09761":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6118"
    params.auto_filter.ref = "A1:H9216"
    pending.auto_filter.ref = "A1:F327"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 20，系列级参数 0，三方 0，仍未找到 28，待核 2，并入别名 0。口数只抄标题正好是这一款的那一栏。空格、连字符和 Quidway 前缀没有互并。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 20, 0, 0, 28, 2, 0)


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

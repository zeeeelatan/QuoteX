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
BATCH = "网络规格补采20261218-b125"
START = 6119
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
    + list(range(46970, 47362))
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
    "NET-09583", "NET-09613", "NET-09730", "NET-09735",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324) + tuple(range(47342, 47362))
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


ROWS = [
    exact("NET-09762", "S1208D-A", S1208DA,
          "8个10/100/1000Mbps自适应以太网端口",
          "规格表型号列是S1208D-A。固定端口是8个10/100/1000Mbps自适应以太网端口。功耗<6W。12V DC是输入电压。26mm没有写成U。没有抄S1208D。",
          [port("8个10/100/1000Mbps自适应以太网端口"), power("功耗<6W")]),
    exact("NET-09763", "S1208D-S", S1208DS,
          "8个10/100/1000Base-T电口（Auto MDI/MDIX）",
          "规格栏型号是S1208D-S。固定接口是8个10/100/1000Base-T电口。功耗≤3.6W。12V是输入电压。27mm没有写成U。没有抄S1208D，也没有写交换容量。",
          [port("8个10/100/1000Base-T电口（Auto MDI/MDIX）"), power("功耗≤3.6W")]),
    exact("NET-09764", "S1208-PWR", S1208PWR,
          "8个10/100/1000Base-T自适应以太网端口",
          "规格表型号列是S1208-PWR。固定端口是8个10/100/1000Base-T自适应以太网端口。功耗最大15W。POE+整机供电功率是64W，单端口最大30W，和整机功耗是两行，两个数字都写入。27mm没有写成U。特点里的1U钢壳和27mm对不上，没有写机箱高度。没有抄S1208D。",
          [port("8个10/100/1000Base-T自适应以太网端口"), power("最大15W"), power("POE+整机供电功率：64W；单端口最大供电功率：30W")]),
    exact("NET-09765", "S1208V", S1200V,
          "8个10/100/1000M以太网端口",
          "规格表型号列是S1208V。固定端口是8个10/100/1000M以太网端口。功耗≤4.6W。POE是不支持，没有写成供电。12V是输入电压。27mm没有写成U。2019年规格页这一列的口数和功耗一致。没有抄S1208V-PWR。",
          [port("8个10/100/1000M以太网端口"), power("功耗≤4.6W")]),
    review("NET-09766", "S1208V-HPWR", S1200V,
           "现行产品页外形是294×179×44、功耗≤148W（PoE 125W），2019年规格页是280×170×44、功耗148W（PoE 125W）。两处数字对不上，整条没有写入。"),
    review("NET-09767", "S1208V-PWR", S1200V,
           "现行产品页外形是294×179×44，2019年规格页是280×170×44。口数都是8个，功耗都是≤73W（PoE 60W），尺寸对不上，整条没有写入。"),
    exact("NET-09768", "S1209F", S1209F,
          "8个10/100/1000Mbps自适应以太网端口，1个1000Base-X SFP端口",
          "规格表型号列是S1209F。固定端口是8个10/100/1000Mbps自适应以太网端口和1个1000Base-X SFP端口。功耗<6W。12V是输入电压。高121.4mm没有写成U。没有写交换容量。",
          [port("8个10/100/1000Mbps自适应以太网端口，1个1000Base-X SFP端口"), power("功耗<6W")]),
    exact("NET-09769", "S1210F-HPWR", S1210,
          P8,
          "规格表型号列是S1210F-HPWR。固定端口是8个10/100/1000M自适应以太网端口和2个1000Base-X SFP端口。功耗≤150W，POE是125W，两行都写入。44mm没有写成U。没有抄S1218F-PWR，也没有改已有机架高度。",
          [port(P8), power("功耗≤150W"), power("POE 125W")]),
    exact("NET-09770", "S1210F-PWR", S1210,
          P8,
          "规格表型号列是S1210F-PWR。固定端口和S1210F-HPWR一样是8个电口加2个SFP。功耗≤73.4W，POE是60W，两行都写入。44mm没有写成U。没有并进S1210F-HPWR。",
          [port(P8), power("功耗≤73.4W"), power("POE 60W")]),
    exact("NET-09772", "S1216R", S1216R,
          "16个10/100/1000Base-T自适应以太网端口",
          "快速入门规格表写的是S1216R：16个10/100/1000Base-T自适应以太网端口，功耗25W。前面板的流控开关不是端口。44mm没有写成U。没有抄已有的S1224R。",
          [port("16个10/100/1000Base-T自适应以太网端口"), power("功耗25W")]),
    exact("NET-09773", "S1216V", S1216V,
          "16个10/100/1000M以太网端口",
          "规格表型号列是S1216V。固定端口是16个10/100/1000M以太网端口。功耗≤9.34W。POE是NA，没有写成供电。44mm没有写成U。没有抄S1216。",
          [port("16个10/100/1000M以太网端口"), power("功耗≤9.34W")]),
    exact("NET-09777", "S1224E", S1224E,
          "24个10/100/1000Mbps自适应以太网端口",
          "规格表型号列是S1224E。固定端口是24个10/100/1000Mbps自适应以太网端口。功耗<20W。44mm没有写成U。19英寸标准机架没有写成U。没有抄S1224。",
          [port("24个10/100/1000Mbps自适应以太网端口"), power("功耗<20W")]),
    miss("NET-09779", "S1224P_X", S1224PX,
         "页面标题和规格表型号列是S1224P-X，地址里的下划线不是型号。没有把下划线改成连字符，也没有把S1224P-X的口数写过来。"),
    review("NET-09780", "S1224-PWR", S1224PWR,
           "产品页功耗≤235W（POE 190W）、深173mm，快速入门满负荷≤230W、深238mm。两处对不上，整条没有写入。订货行写成了S1224R，没有拿来当这一款。"),
    review("NET-09781", "S1224P-X", S1224PX,
           "产品页功耗<20W，固定端口写2个10GBase-R，同一页光口属性只写1000Mbit/s。快速入门满负荷≤21W，光口是1000Base-X或10G。整条没有写入。"),
    gone("NET-09783", "S1224RV2", "没有把S1224R的口数写过来。"),
    gone("NET-09784", "S1224V2", "没有把S1224的口数写过来。"),
    miss("NET-09786", "S12500-F", S125F,
         "安装手册列出的是S12510-F AC、S12510-F DC、S12516-F AC和S12516-F DC，不是整串S12500-F。没有把21RU或23RU写过来，也没有改已有机架高度。"),
    miss("NET-09787", "S12500F-AF", S125FAF,
         "硬件介绍列出的是S12516F-AF、S12508F-AF和S12504F-AF，不是整串S12500F-AF。没有把6RU、12RU或21RU写过来。"),
    miss("NET-09788", "S12500M-AF", S125MAF,
         "安装手册机型是S12508M-AF，不是整串S12500M-AF。没有把19RU写过来，也没有改S12508MAF的机架高度。"),
    miss("NET-09789", "S12500-S", S125S,
         "文档目录是S12500-S系列，规格在S12504-S等带后缀的型号上，没有整串S12500-S。没有把已有机架高度抄过来。"),
    miss("NET-09790", "S12500-X", S125X,
         "安装手册列出的是S12510-X AC、S12510-X DC、S12516-X AC和S12516-X DC，不是整串S12500-X。没有把21RU或23RU写过来。"),
    miss("NET-09791", "S12500X-AF", S125XAF,
         "安装指南机型是S12516X-AF、S12512X-AF、S12508X-AF和S12504X-AF，不是整串S12500X-AF。没有把这些RU写过来。"),
    miss("NET-09792", "S12500-XS", S125XS,
         "安装指导机型是S12506-XS、S12508-XS和S12510-XS，不是整串S12500-XS。没有把9RU、21RU或15RU写过来。"),
    miss("NET-09795", "S12504", S125OLD,
         "主机参数行是S12504-AC和S12504-DC，不是整串S12504。另一本安装指导的功耗也不一样。没有把10RU写过来，也没有抄S10516X的38RU。"),
    miss("NET-09799", "S12508", S125OLD,
         "主机参数行是S12508-AC和S12508-DC，不是整串S12508。两本安装指导的功耗对不上。没有把22RU写过来。"),
    gone("NET-09801", "S12508X-A", "没有并进S12508X-AF，也没有抄它的机架高度。"),
    miss("NET-09803", "S12510-F", S125F,
         "尺寸表机型是S12510-F AC和S12510-F DC，不是整串S12510-F。没有把21RU写过来。"),
    miss("NET-09805", "S12510X", S125X,
         "安装手册写的是S12510-X，中间有连字符，不是整串S12510X。没有把21RU写过来。"),
    miss("NET-09808", "S12516-X", S125X,
         "尺寸表机型是S12516-X AC和S12516-X DC，不是整串S12516-X。没有把23RU写过来。"),
    miss("NET-09810", "S12518", S125OLD,
         "主机参数行是S12518-AC和S12518-DC，不是整串S12518。两本安装指导的功耗对不上。没有把38RU写过来，也没有抄S10516X的38RU。"),
    miss("NET-09813", "S12516F", S125FAF,
         "页面型号是S12516F-AF，多了-AF，不是整串S12516F。没有把21RU写过来，也没有改S12516F-AF的机架高度。"),
    miss("NET-09815", "S12500G-AF", S125GAF,
         "规格表型号列是S12504G-AF、S12508G-AF和S12516G-AF，不是整串S12500G-AF。没有把已有机架高度抄过来。"),
    review("NET-09824", "S12500R-48C6D", S125R,
           "中文产品页包转发率5400Mpps、重量≤20kg、高度1.5U，英文产品页是2700Mpps、重量≤14.7kg。数字对不上，整条没有写入。没有把高度写进机架高度栏。"),
    review("NET-09825", "S12500R-48Y8C", S125R,
           "中文产品页包转发率1800Mpps，英文产品页是900Mpps。高度都写了1U，数字对不上，整条没有写入。没有把1U写进机架高度栏。"),
    review("NET-09827", "S12508CR", S125R,
           "中文产品页交换容量1906/5718Tbps，英文产品页是967T/2903T。高度都写了19U，数字对不上，整条没有写入。业务板槽位没有写成固定口，也没有改已有机架高度。"),
    review("NET-09829", "S12516CR", S125R,
           "中文产品页交换容量3813/11439Tbps，英文产品页是1935T/5806T。高度都写了30U，数字对不上，整条没有写入。业务板槽位没有写成固定口。"),
    miss("NET-09831", "S1300", S1324,
         "打开的产品页是S1324，系列页是S1300G的具体型号，没有整串S1300。没有把24个千兆口写过来。"),
    miss("NET-09832", "S1300G", S1300G,
         "快速入门是S1300G系列，型号列是S1324GF、S1324GP-X、S1324G等具体型号，没有整串S1300G的单一口数。没有把某一列写成系列口。"),
    review("NET-09833", "S1324", S1324,
           "产品页功耗<20W，快速入门最大功耗20W。口数都是24个，功耗对不上，整条没有写入。"),
    review("NET-09834", "S1324F", S1324F,
           "简介写端口12和端口24是Combo光电复用，规格表又把24个电口和2个千兆SFP都写成固定端口。同一页对不上，整条没有写入。"),
    review("NET-09835", "S1324G", S1324G,
           "产品页功耗20W，快速入门满负荷≤15W。口数都是24个，功耗对不上，整条没有写入。"),
    review("NET-09836", "S1324GF", S1324GF,
           "产品页光口是1000Base-X、功耗<20W，快速入门光口是100/1000Base-X、满负荷≤18W。整条没有写入。"),
    review("NET-09837", "S1324G-PWR", S1324GPWR,
           "产品页功耗≤235W（POE 190W），快速入门满负荷≤230W。整条没有写入。"),
    review("NET-09838", "S1324GP-X", S1324GPX,
           "产品页功耗<20W，固定端口写2个10GBase-R，同一页光口属性只写1000Mbit/s。快速入门满负荷≤21W，光口是1000M或10G。整条没有写入。"),
    review("NET-09839", "S1324GR", S1324GR,
           "产品页功耗20W，快速入门满负荷≤15W。口数都是24个，功耗对不上，整条没有写入。"),
    review("NET-09840", "S1348G", S1348G,
           "产品页功耗20W，快速入门满负荷≤30W。口数都是48个，功耗对不上，整条没有写入。"),
    miss("NET-09841", "S1500", S1500L,
         "页面是Aolynk S1500L，型号列是S1508L和S1516L，不是整串S1500。没有把8个或16个百兆口写过来。"),
    miss("NET-09842", "S1505L", S1500L,
         "页面型号列是S1508L和S1516L，不是整串S1505L。没有把百兆口写过来，也没有并进S1505L(配置电缆)。"),
    gone("NET-09843", "S1505L(配置电缆)", "括号和配置电缆没有去掉，没有并进S1505L。"),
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
    if counts != {"完全匹配": 10, "仍未找到": 24, "待核": 16}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 23:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47361:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47361).model != "S1208D":
        raise RuntimeError("47361")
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
    if unmapped(db) != 6101:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47361, True):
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
    if new_ids != list(range(47362, 47372)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47362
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
    if unmapped(db) != 6091:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47371, True):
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
    if detail.cell(6118, 2).value != "NET-09761" or detail.cell(6118, 4).value != "S1208D" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(327, 2).value != "NET-09735" or pending.max_row != 327 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9216:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9216, 2).value != "NET-09761":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6069, 6118)}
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
    if detail.cell(6118, 2).value != "NET-09761" or detail.cell(6119, 2).value != "NET-09762" or detail.cell(6168, 2).value != "NET-09843" or detail.cell(6169, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 343 or pending.cell(328, 2).value != "NET-09766" or pending.cell(343, 2).value != "NET-09840":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9239 or params.cell(9217, 2).value != "NET-09762" or params.cell(9239, 2).value != "NET-09777":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6168"
    params.auto_filter.ref = "A1:H9239"
    pending.auto_filter.ref = "A1:F343"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 10，系列级参数 0，三方 0，仍未找到 24，待核 16，并入别名 0。口数只抄标题正好是这一款的那一栏。下划线和连字符没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 10, 0, 0, 24, 16, 0)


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

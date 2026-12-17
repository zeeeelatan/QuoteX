"""追加这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b94"
START = 4569
RUIJIE = "锐捷/RuiJie"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47010))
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
    "NET-06281", "NET-06286", "NET-06344", "NET-06349",
)
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
BOOK = (
    "https://image.ruijie.com.cn/Upload/Article/dafaf217-c9d7-47bd-8bbb-abb48f85b7a0/"
    "RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98%E4%B8%80%E6%9C%AC%E9%80%9A"
    "%EF%BC%88V5.1%EF%BC%89/RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98"
    "%E4%B8%80%E6%9C%AC%E9%80%9A%EF%BC%88V5.1%EF%BC%89/cpmv.31c5/"
)
P_5750 = BOOK + "1/0/2/S5750.html"
P_5750EP = BOOK + "1/0/2/S5750-E_P.html"
P_5750L = BOOK + "1/0/2/S5750-L.html"
P_5760 = BOOK + "1/0/2/S5760.html"
P_7800 = BOOK + "2/0/S7800E.html"
P_8600E = BOOK + "2/0/S8600E.html"
P_6000 = "https://www.ruijie.com.cn/cp/jh-shjzhx-sjzxjr/48gt4sfp/"
P_6120 = "https://mall.ruijie.com.cn/product/431386595555540992.html"
P_6220 = "https://www.ruijie.com.cn/cp/jh-shjzhx-sjzxjr/s622032qxsh/"
P_8606 = "https://www.ruijie.com.cn/cp/jh-yqw-hxjh/8606/"
P_8612 = "https://www.ruijie.com.cn/cp/jh-yqw-hxjh/s8612e/"
def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": "锐捷", "site": "锐捷",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis):
    return miss(standard_id, model, zol(model), basis)


ROWS = [
    miss("NET-06428", "RG-S575052GTL", P_5750L, "手册列标题是 RG-S5750-52GT-L，中间有连字符，不是没有连字符的 RG-S575052GTL。没有抄那一列的48个电口和4个SFP，也没有从52猜口数。" + MISS),
    miss("NET-06429", "RG-S5750-E", P_5750EP, "手册列的是 RG-S5750-24GT/8SFP-E、RG-S5750-48GT/4SFP-E 和 RG-S5750-24SFP/8GT-E，没有单独的 RG-S5750-E 列。这些口数没有写成系列口数，所以没有写系列级参数。E没有去掉。" + MISS),
    miss("NET-06430", "RG-S5750-P", P_5750EP, "手册列的是 RG-S5750-24GT/8SFP-P 和 RG-S5750-48GT/4SFP-P，没有单独的 RG-S5750-P 列。这些口数没有写成系列口数，所以没有写系列级参数。P没有去掉。" + MISS),
    miss("NET-06431", "RG-S5750P24GT12SFP", P_5750, "手册列标题是 RG-S5750P-24GT/12SFP，有连字符和斜杠，不是没有连字符的 RG-S5750P24GT12SFP。没有抄那一列的口数。" + MISS),
    review("NET-06432", "RG-S5750S-24GT/12SFP", P_5750,
           "手册把 RG-S5750-24GT/12SFP 和 RG-S5750S-24GT/12SFP 叠在同一个标题格里。整条待核，没有留下那一格的24个电口和12个复用SFP。斜杠留着，S没有去掉。"),
    review("NET-06433", "RG-S5750S-48GT/4SFP", P_5750,
           "手册把 RG-S5750-48GT/4SFP 和 RG-S5750S-48GT/4SFP 叠在同一个标题格里。整条待核，没有留下那一格的48个电口和4个复用SFP。斜杠留着，S没有去掉。"),
    miss("NET-06437", "S575024GT12SFP", P_5750, "没有 RG- 前缀。手册上的型号是 RG-S5750-24GT/12SFP，没有并进去，也没有抄口数。" + MISS),
    miss("NET-06438", "S575024SFP12GT", P_5750, "没有 RG- 前缀。手册上的型号是 RG-S5750-24SFP/12GT，没有并进去，也没有抄口数。" + MISS),
    miss("NET-06439", "S5750P24GT12SFP", P_5750, "没有 RG- 前缀。手册上的型号是 RG-S5750P-24GT/12SFP，没有并进去。" + MISS),
    miss("NET-06440", "S5750S24GT12SFP", P_5750, "没有 RG- 前缀，也没有斜杠。没有并进 RG-S5750S-24GT/12SFP。" + MISS),
    gone("NET-06441", "RG-S5750-24GT4XS-HP-H", "没有标题正好是 RG-S5750-24GT4XS-HP-H 的端口列。没有抄 RG-S5750-48GT4XS-HP-H 的1U和2.56Tbps/25.6Tbps。HP和H没有去掉。" + MISS),
    miss("NET-06447", "RG-S5750-H", P_5750, "手册目录有 S5750、S5750-E/P、S5750-S、S5750-L，打开后没有标题正好是 RG-S5750-H 的列。没有把某一款的口数写成系列口数，H没有去掉。" + MISS),
    miss("NET-06448", "RG-S5760-24GT/4SFP", P_5760,
         "手册规格表和订货行写的是 RG-S5760-24GT/ 4SFP，斜杠后面有空格，不是没有空格的 RG-S5760-24GT/4SFP。固定端口那一格写成24/48，没有抄。没有从24猜口数。" + MISS),
    exact("NET-06449", "RG-S5760-48GT/ 4SFP", P_5760,
          "48个10/100/1000MBase-T端口，4个复用的千兆SFP接口",
          "订货行标题是 RG-S5760-48GT/ 4SFP，斜杠后面的空格留着。这一行是48个10/100/1000MBase-T端口，4个复用的千兆SFP接口。复用没有另算成固定口。"
          "规格表列标题是没有空格的 RG-S5760-48GT/4SFP，固定端口写成24/48，功耗格的跨列也对不齐，那一格没有写入。"
          "440毫米没有写成1U。没有抄没有空格的24口型号。机架高度仍空。",
          [("接口", "端口", "48个10/100/1000MBase-T端口，4个复用的千兆SFP接口")]),
    miss("NET-06451", "RG-S6000-48GT4SFP", P_6000,
         "产品页列标题是 RG-S6000-48GT/4SFP，中间有斜杠，不是没有斜杠的 RG-S6000-48GT4SFP。没有抄那一列的48个电口和1.28T，也没有抄 RG-S6000-24GT/8SFP 或 RG-S6000C-48GT4XS-E。" + MISS),
    gone("NET-06453", "RG-S6000C-48GT4XS-H", "没有标题正好是 RG-S6000C-48GT4XS-H 的端口列。没有抄 RG-S6000C-48GT4XS-E，H没有去掉。" + MISS),
    gone("NET-06454", "RG-S6100", "没有标题正好是 RG-S6100 的端口列。没有把 RG-S6100-48XS4QXS-L 的口数写成系列口数，L没有去掉。" + MISS),
    gone("NET-06455", "RG-S6100-48XS4QXS-L", "没有标题正好是 RG-S6100-48XS4QXS-L 的端口列。L没有去掉，没有从48猜口数。" + MISS),
    review("NET-06459", "RG-S6120-20XS4VS2QXS-L", P_6120,
           "锐捷商城这一款写20个10G/1G SFP+、4个10G/25G SFP28、2个40G QSFP+。官网彩页同一型号写20个1G/2.5G/10G SFP+、4个10G/25G SFP28、2个40G QSFP+。两份文档的口数对不上。整条待核，没有留下2.56Tbps。L没有去掉，没有抄不带L的 RG-S6120-20XS4VS2QXS。"),
    gone("NET-06460", "RG-S6200-48XS", "没有标题正好是 RG-S6200-48XS 的端口列。没有抄没有连字符的 RG-S620048XS4QXSS 的1.28T，也没有从48猜口数。" + MISS),
    miss("NET-06462", "RG-S6220", P_6220, "产品页没有单独的 RG-S6220 列。32口和48口是两款自己的口数，没有写成系列口数，所以没有写系列级参数。" + MISS),
    miss("NET-06463", "RG-S6220-24XS", P_6220, "产品页列标题是 RG-S6220-32QXS-H 和 RG-S6220-48XT6QXS-H，不是 RG-S6220-24XS。没有抄那两列的口数。" + MISS),
    exact("NET-06464", "RG-S6220-32QXS-H", P_6220,
          "32个40G QSFP+端口；交换容量2.56T/40.96T",
          "锐捷产品页规格表列标题是 RG-S6220-32QXS-H，单独一列。固化端口是32个40G QSFP+端口。订货行标题也是这一款，口数相同。"
          "交换容量这一格是2.56T/40.96T。电源模块插槽和风扇插槽不是固定口。页面没有把1U写在这一列，没有从 RG-S6220-48XS6QXS-H 抄1U。H没有去掉。机架高度仍空。",
          [("接口", "端口", "32个40G QSFP+端口"), ("性能", "交换容量", "2.56T/40.96T")]),
    miss("NET-06465", "RG-S6220-48XS4QXS", P_6220, "产品页没有 RG-S6220-48XS4QXS 这一列。没有抄 RG-S6220-48XT6QXS-H，也没有抄 RG-S6220-48XS6QXS-H 的1U。" + MISS),
    miss("NET-06466", "RG-S6220-48XS4QXS-L", P_6220, "产品页没有 RG-S6220-48XS4QXS-L 这一列。L没有去掉，没有并进不带L的型号。" + MISS),
    miss("NET-06468", "RG-S622048XT4QXS", P_6220, "没有连字符。产品页上的型号是 RG-S6220-48XT6QXS-H，不是 RG-S622048XT4QXS。没有并进去。" + MISS),
    exact("NET-06469", "RG-S6220-48XT6QXS-H", P_6220,
          "48个万兆10GBASE-T端口，6个40G QSFP+端口；交换容量2.56T/40.96T",
          "锐捷产品页规格表列标题是 RG-S6220-48XT6QXS-H，单独一列。固化端口是48个万兆10GBASE-T端口，6个40G QSFP+端口。"
          "订货行是48个10GBASE-T电口和6个40G QSFP+端口，口数相同。交换容量这一格是2.56T/40.96T。"
          "电源模块插槽和风扇插槽不是固定口。没有写成1U，也没有抄 RG-S6220-48XS6QXS-H。H没有去掉。机架高度仍空。",
          [("接口", "端口", "48个万兆10GBASE-T端口，6个40G QSFP+端口"), ("性能", "交换容量", "2.56T/40.96T")]),
    gone("NET-06470", "RG-S6250", "没有标题正好是 RG-S6250 的端口列。没有把 RG-S6250-48XS8CQ 的1U和4.8Tbps/96Tbps写成系列参数。" + MISS),
    gone("NET-06472", "RG-S6506", "没有标题正好是 RG-S6506 的端口列。业务插槽和线卡不是固定口，没有从6猜槽位，也没有并进 S6506BASE(V3.x)。" + MISS),
    gone("NET-06473", "S6506BASE(V3.x)", "没有标题正好是 S6506BASE(V3.x) 的端口列。没有 RG- 前缀，括号和V3.x留着，没有并进 RG-S6506。" + MISS),
    gone("NET-06478", "RG-S6806", "没有标题正好是 RG-S6806 的端口列。没有抄 RG-S6806E，E没有去掉，也没有从6猜槽位。" + MISS),
    gone("NET-06479", "RG-S6806E", "没有标题正好是 RG-S6806E 的端口列。E没有去掉，没有并进 RG-S6806。" + MISS),
    gone("NET-06480", "RG-S6810", "没有标题正好是 RG-S6810 的端口列。没有抄 RG-S6810E，也没有从10猜槽位。" + MISS),
    gone("NET-06481", "RG-S6810E", "没有标题正好是 RG-S6810E 的端口列。E没有去掉，没有并进 RG-S6810。" + MISS),
    gone("NET-06484", "RG-S7604", "没有标题正好是 RG-S7604 的端口列。没有抄 RG-S7606 或 RG-S7610，也没有从4猜槽位。" + MISS),
    gone("NET-06485", "RG-S7606", "没有标题正好是 RG-S7606 的端口列。没有抄 RG-S7604，也没有从6猜槽位。" + MISS),
    gone("NET-06486", "RG-S7610", "没有标题正好是 RG-S7610 的端口列。没有抄 RG-S7606，也没有从10猜槽位。" + MISS),
    miss("NET-06487", "RG-S7800", P_7800, "手册列的是 RG-S7805E、RG-S7807E、RG-S7810E，没有单独的 RG-S7800 列。没有把某一款的槽位写成系列口数。" + MISS),
    miss("NET-06488", "RG-S7804", P_7800, "手册没有 RG-S7804 这一列。没有从4猜槽位，也没有抄 RG-S7805E 的5U。" + MISS),
    exact("NET-06490", "RG-S7805E", P_7800,
          "机箱高度5U",
          "锐捷手册规格表列标题是 RG-S7805E。外形尺寸写机箱不含走线架和含走线架都是5U。5U只写进规格正文。"
          "管理模块槽和业务模块槽不是固定口。毫米没有写成U。没有抄 RG-S7807E，也没有抄 RG-S7805C 的交换容量。E没有去掉。没有改机架高度栏。",
          [("外观", "机箱高度", "5U")]),
    miss("NET-06491", "RG-S7806", P_7800, "手册没有 RG-S7806 这一列。没有从6猜槽位，也没有抄 RG-S7805E 或 RG-S7807E。" + MISS),
    exact("NET-06492", "RG-S7807E", P_7800,
          "机箱高度8U",
          "锐捷手册规格表列标题是 RG-S7807E。外形尺寸写机箱不含走线架和含走线架都是8U。8U只写进规格正文。"
          "业务模块槽不是固定口。毫米没有写成U。没有抄 RG-S7805E 或 RG-S7810E，也没有抄 RG-S7808C。E没有去掉。没有改机架高度栏。",
          [("外观", "机箱高度", "8U")]),
    exact("NET-06495", "RG-S7810E", P_7800,
          "机箱高度18U",
          "锐捷手册规格表列标题是 RG-S7810E。外形尺寸写机箱不含走线架和含走线架都是18U。18U只写进规格正文。"
          "业务模块槽和交换模块槽不是固定口。毫米没有写成U。没有抄 RG-S7807E，也没有抄 RG-S7810C 的交换容量。E没有去掉。没有改机架高度栏。",
          [("外观", "机箱高度", "18U")]),
    gone("NET-06496", "RG-S7910", "没有标题正好是 RG-S7910 的端口列。没有抄 RG-S7910E 的10U和8个业务槽。E没有并进来。" + MISS),
    gone("NET-06498", "RG-S8600", "没有标题正好是 RG-S8600 的端口列。没有把 RG-S8606 或 RG-S8610 的毫米尺寸写成系列参数。" + MISS),
    exact("NET-06499", "RG-S8605E", P_8600E,
          "交换容量6Tbps/12Tbps；机箱高度5U",
          "锐捷手册规格表列标题是 RG-S8605E，单独一列。交换容量6Tbps/12Tbps。尺寸格写了5U，只写进规格正文。"
          "5个模块插槽里2个用于管理引擎，不是固定口。电源模块600W和1600W是模块输出，没有当成整机功耗。"
          "订货行标题是 S8605E-Iseries，没有并进来。毫米没有写成机架高度栏。没有抄 RG-S8607E 或 RG-S8610E。E没有去掉。没有改机架高度栏。",
          [("性能", "交换容量", "6Tbps/12Tbps"), ("外观", "机箱高度", "5U")]),
    exact("NET-06501", "RG-S8606-B", P_8606,
          "背板带宽50T；交换容量12T/48T",
          "锐捷产品页规格表列标题是 RG-S8606-B，单独一列。背板是50T，交换容量是12T/48T，页面都写了支持更高带宽的未来扩展。"
          "6个模块插槽里2个用于管理引擎，不是固定口。订货行标题是 RG-S8606-Bseries，没有并进来。"
          "尺寸是毫米，没有写成U，也没有抄 RG-S8606 或 RG-S8610 的毫米。B没有去掉。机架高度仍空。",
          [("性能", "背板带宽", "50T（支持更高带宽的未来扩展）"), ("性能", "交换容量", "12T/48T（支持更高带宽的未来扩展）")]),
    exact("NET-06502", "RG-S8607E", P_8600E,
          "交换容量10Tbps/20Tbps；机箱高度8U",
          "锐捷手册规格表列标题是 RG-S8607E，单独一列。交换容量10Tbps/20Tbps。尺寸格写了8U，只写进规格正文。"
          "7个模块插槽里2个用于管理引擎，不是固定口。电源模块输出没有当成整机功耗。"
          "订货行标题是 S8607E-Iseries，没有并进来。毫米没有写成机架高度栏。没有抄 RG-S8605E 或 RG-S8610E。E没有去掉。没有改机架高度栏。",
          [("性能", "交换容量", "10Tbps/20Tbps"), ("外观", "机箱高度", "8U")]),
    exact("NET-06504", "RG-S8610E", P_8600E,
          "交换容量16Tbps/32Tbps；机箱高度18U",
          "锐捷手册规格表列标题是 RG-S8610E，单独一列。交换容量16Tbps/32Tbps。尺寸格写了18U，只写进规格正文。"
          "10个模块插槽里2个用于管理引擎，不是固定口。电源模块输出没有当成整机功耗。"
          "订货行标题是 S8610E-Iseries，没有并进来。毫米没有写成机架高度栏，也没有抄 RG-S8610 的毫米。没有抄 RG-S8612E 的16U和512Tbps。E没有去掉。没有改机架高度栏。",
          [("性能", "交换容量", "16Tbps/32Tbps"), ("外观", "机箱高度", "18U")]),
    exact("NET-06505", "RG-S8612E", P_8612,
          "交换容量512Tbps；机箱高度16U",
          "锐捷产品页规格表型号是 RG-S8612E。交换容量512Tbps。机架尺寸写了16U，只写进规格正文。"
          "12个模块插槽和4个独立交换网板不是固定口。电源模块600W、1600W是模块输出，没有当成整机功耗。"
          "虚拟化带宽2.56Tbps没有写成交换容量。包转发115600Mpps/151000Mpps是同一格里的两个数，没有拆开写入。"
          "没有抄 RG-S8610E。E没有去掉。没有改机架高度栏。",
          [("性能", "交换容量", "512Tbps"), ("外观", "机箱高度", "16U")]),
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
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(seen), len(set(seen))))
    if counts != {"完全匹配": 11, "仍未找到": 36, "待核": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 18:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if written != {
        "NET-06449", "NET-06464", "NET-06469", "NET-06490", "NET-06492", "NET-06495",
        "NET-06499", "NET-06501", "NET-06502", "NET-06504", "NET-06505",
    }:
        raise RuntimeError(written)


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
        item.is_archived, item.archive_reason,
    )


def apply(db: Session) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47009:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47009).model != "RG-S5300-48GT2SFP2XS-E":
        raise RuntimeError("47009")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived or item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.model, row["model"]))
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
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
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 11 or new_ids[0] <= 47009 or new_ids != list(range(new_ids[0], new_ids[0] + 11)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 47009:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    db.commit()
    print("specs", new_ids[0], new_ids[-1])


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    held_rows = {
        3075: "NET-04268", 4081: "NET-05734", 4169: "NET-05824", 4183: "NET-05859",
        4249: "NET-05958", 4254: "NET-05974", 4280: "NET-06002", 4334: "NET-06061",
        4359: "NET-06097", 4361: "NET-06100", 4362: "NET-06101", 4380: "NET-06148",
        4381: "NET-06149", 4410: "NET-06230", 4411: "NET-06231", 4423: "NET-06251",
        4427: "NET-06255", 4443: "NET-06274", 4446: "NET-06278", 4447: "NET-06279",
        4448: "NET-06280", 4449: "NET-06281", 4452: "NET-06286", 4503: "NET-06344",
        4508: "NET-06349",
    }
    for row_index, standard_id in held_rows.items():
        if detail.cell(row_index, 2).value != standard_id or detail.cell(row_index, 5).value != "待核":
            raise SystemExit(standard_id)
    if detail.cell(4568, 2).value != "NET-06426" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(271, 2).value != "NET-06349" or pending.max_row != 271 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8585:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(8585, 2).value != "NET-06406":
        raise SystemExit("params tail")
    held_values = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in held_rows}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    for row_index, old in held_values.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"待核行被改 {row_index}")
    if detail.cell(4568, 2).value != "NET-06426" or detail.cell(START, 2).value != "NET-06428" or detail.cell(4618, 2).value != "NET-06505" or detail.cell(4619, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 274 or pending.cell(271, 2).value != "NET-06349" or pending.cell(272, 2).value != "NET-06432" or pending.cell(274, 2).value != "NET-06459":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8603 or params.cell(8585, 2).value != "NET-06406" or params.cell(8586, 2).value != "NET-06449" or params.cell(8603, 2).value != "NET-06505":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("third alias")
    detail.auto_filter.ref = "A1:P4618"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = "A1:F274"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 11，系列级参数 0，三方 0，仍未找到 36，待核 3，并入别名 0。口数只抄列标题或订货行正好是这一款的那一列。标题格叠在一起或两份文档对不上的整条待核。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 11, 0, 0, 36, 3, 0)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()


if __name__ == "__main__":
    main()

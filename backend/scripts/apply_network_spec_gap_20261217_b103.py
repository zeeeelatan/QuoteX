"""追加这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import shutil
import subprocess
import urllib.request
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
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b103"
START = 5019
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47088))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, brand, site):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def third(standard_id, model, url, summary, basis, fields, brand=DCN):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, url, basis, brand=DCN):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis, brand=DCN):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, extra, brand=DCN, who="神州数码官网检索"):
    basis = (
        f"{who}没有打开 {model} 的规格页。没有互抄，括号、版本号、空格和后缀没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis, brand)


ROWS = [
    exact("NET-06994", "MCS1524D-P", "https://www.mercurycom.com.cn/product-428-0.html",
          "24个10/100/1000Mbps RJ45端口，其中1-22口为PoE口，23、24口为Uplink端口",
          "水星参数页标题是 MCS1524D-P。正文和端口栏都是24个10/100/1000M，其中1到22口为PoE口，23、24口为上联口。P留着。没有从24猜口数，也没有抄 MCS1516D-P。"
          "电源输出功率250W没有当成整机功耗。VLAN模式没有另算口数。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000Mbps RJ45端口，其中1-22口为PoE口，23、24口为Uplink端口")],
          "水星/Mercury", "水星网络"),
    gone("NET-06995", "MER1200", "没有抄 MER1200G，也没有从1200猜无线速率。", "水星/Mercury", "水星官网检索"),
    gone("NET-06996", "MER1200G", "G留着，没有抄 MER1200。", "水星/Mercury", "水星官网检索"),
    gone("NET-06997", "MER450", "没有从450猜无线速率，也没有抄 MER1200。", "水星/Mercury", "水星官网检索"),
    gone("NET-07006", "MR824", "没有抄 MR816 的1个广域网和16个局域网。", "水星/Mercury", "水星官网检索"),
    exact("NET-07007", "MS05CP", "https://www.mercurycom.com.cn/product-478-0.html",
          "5个10/100Mbps RJ45 端口，其中1-4端口支持PoE功功能",
          "水星参数页标题是 MS05CP。正文是5个10/100M，1到4号端口支持PoE。端口栏原文是5个10/100Mbps RJ45 端口，其中1-4端口支持PoE功功能，按原文留下功功能。CP留着。"
          "没有从05猜口数，也没有抄 MS06CP。电源输出功率没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "5个10/100Mbps RJ45 端口，其中1-4端口支持PoE功功能")],
          "水星/Mercury", "水星网络"),
    exact("NET-07008", "MS06CP", "https://www.mercurycom.com.cn/product-479-0.html",
          "4个10/100Mbps RJ45端口，支持PoE功功能；2个10/100 RJ45端口，Uplink上联端口",
          "水星参数页标题是 MS06CP。正文是6个10/100M，包括4个PoE端口和2个上联口，和端口栏一致。功功能按原文留下。10/100没有加成10/100/1000。"
          "整机最大电源输出功率没有当成整机功耗。没有抄 MS05CP 或 MS08CP。机架高度栏仍空。",
          [("接口", "端口", "4个10/100Mbps RJ45端口，支持PoE功功能；2个10/100 RJ45端口，Uplink上联端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-07009", "MS08CP", "https://www.mercurycom.com.cn/product-475-0.html",
          "7个10/100Mbps RJ45端口，支持PoE功功能；1个10/100 RJ45端口，Uplink上联端口",
          "水星参数页标题是 MS08CP。正文是8个10/100M，包括7个PoE端口和1个上联口，和端口栏一致。功功能按原文留下。"
          "整机最大电源输出功率没有当成整机功耗。没有抄 MS06CP 或 MS09CP。机架高度栏仍空。",
          [("接口", "端口", "7个10/100Mbps RJ45端口，支持PoE功功能；1个10/100 RJ45端口，Uplink上联端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-07010", "MS09CP", "https://www.mercurycom.com.cn/product-480-0.html",
          "9个10/100Mbps RJ45端口，1~8口支持PoE功功能，1个Uplink上联端口",
          "水星参数页标题是 MS09CP。正文是9个10/100M，包括8个PoE端口和1个上联口。端口栏是9个，1到8口支持PoE功功能，1个上联口，口数一致，上联口没有另算。"
          "功功能按原文留下。没有抄 MS09CPS。整机最大电源输出功率没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "9个10/100Mbps RJ45端口，1~8口支持PoE功功能，1个Uplink上联端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-07011", "MS09CPS", "https://www.mercurycom.com.cn/product-476-0.html",
          "9个10/100Mbps RJ45端口，其中1-8端口支持PoE功功能，1个Uplink端口",
          "水星参数页标题是 MS09CPS。正文是9个10/100M，包括8个PoE端口和1个Uplink端口，和端口栏一致。CPS留着，没有抄 MS09CP。功功能按原文留下。"
          "电源输出功率没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "9个10/100Mbps RJ45端口，其中1-8端口支持PoE功功能，1个Uplink端口")],
          "水星/Mercury", "水星网络"),
    third("NET-07012", "MS10CP", "https://detail.zol.com.cn/1320/1319967/param.shtml",
          "10个10/100M自适应RJ45端口（8个PoE端口和2个Uplink端口）",
          "中关村参数页标题是 Mercury MS10CP。端口数量是10个，和8个PoE加2个Uplink一致。10/100没有加成10/100/1000。CP留着，没有抄 MS10CPS。"
          "电源功率这一格写的是整机最大电源输出83W，没有当成整机功耗。水星官网检索没有打开这一款的参数页。机架高度栏仍空。",
          [("接口", "端口", "10个10/100M自适应RJ45端口（8个PoE端口和2个Uplink端口）")],
          "水星/Mercury"),
    third("NET-07013", "MS10CPS", "https://detail.zol.com.cn/1320/1319987/param.shtml",
          "10个10/100M自适应RJ45端口（8个PoE端口和2个Uplink端口）",
          "中关村参数页标题是 Mercury MS10CPS。端口数量是10个，和8个PoE加2个Uplink一致。这一条用的是自己的参数页，没有抄 MS10CP 的83W。"
          "电源功率这一格写的是整机最大电源输出65W，没有当成整机功耗。CPS留着。机架高度栏仍空。",
          [("接口", "端口", "10个10/100M自适应RJ45端口（8个PoE端口和2个Uplink端口）")],
          "水星/Mercury"),
    gone("NET-07014", "MW108R", "没有抄 MW150R 或 MW155R 的广域网和局域网。", "水星/Mercury", "水星官网检索"),
    gone("NET-07016", "MW150RM", "RM留着，没有抄不带RM的 MW150R。", "水星/Mercury", "水星官网检索"),
    gone("NET-07017", "MW151R", "水星检索打开的是 MW151RM 和 MW151RM3G，不是 MW151R。RM和3G没有去掉。", "水星/Mercury", "水星官网检索"),
    exact("NET-07018", "MW151RM3G", "https://www.mercurycom.com.cn/product-100-0.html",
          "1个10/100M自适应LAN/WAN口",
          "水星参数页标题是 MW151RM3G。端口是1个10/100M自适应LAN/WAN口。10/100没有加成10/100/1000。3G留着，没有抄 MW151R。无线速率没有写成网口。机架高度栏仍空。",
          [("接口", "端口", "1个10/100M自适应LAN/WAN口")],
          "水星/Mercury", "水星网络"),
    exact("NET-07020", "MW156RM", "https://www.mercurycom.com.cn/product-32-0.html",
          "1个WAN/LAN口、1个LAN口",
          "水星参数页标题是 MW156RM。端口是1个WAN/LAN口和1个LAN口，和正文两个网线接口一致。USB充电口没有写成网口，5V/1A没有当成整机功耗。RM留着，没有抄 MW150RM。机架高度栏仍空。",
          [("接口", "端口", "1个WAN/LAN口、1个LAN口")],
          "水星/Mercury", "水星网络"),
    gone("NET-07023", "MW300RM", "RM留着，没有抄不带RM的 MW300R。", "水星/Mercury", "水星官网检索"),
    exact("NET-07024", "MW301RM", "https://www.mercurycom.com.cn/product-28-0.html",
          "1个10/100M自适应LAN/WAN口",
          "水星参数页标题是 MW301RM。端口是1个10/100M自适应LAN/WAN口。RM留着，没有抄 MW300RM 或 MW300R。无线速率没有写成网口。机架高度栏仍空。",
          [("接口", "端口", "1个10/100M自适应LAN/WAN口")],
          "水星/Mercury", "水星网络"),
    miss("NET-07029", "MW310RE", "https://www.mercurycom.com.cn/product-174-0.html",
         "水星参数页标题是 MW310RE。没有端口数量，也没有端口描述。无线速率没有写成网口。没有从310猜口数。101×71×36毫米没有写成1U。RE留着。",
         "水星/Mercury"),
    gone("NET-07030", "MW313R", "没有抄 MW316R 或 MW310R。", "水星/Mercury", "水星官网检索"),
    gone("NET-07032", "MW316R", "没有抄 MW313R 或 MW315R。", "水星/Mercury", "水星官网检索"),
    gone("NET-07033", "MW320R", "没有抄 MW323R 或 MW325R。", "水星/Mercury", "水星官网检索"),
    gone("NET-07034", "MW323R", "没有抄 MW320R 或 MW325R。", "水星/Mercury", "水星官网检索"),
    miss("NET-07037", "MW330R", "https://www.mercurycom.com.cn/product-147-0.html",
         "水星参数页标题是 MW330R。参数栏是空的，没有端口。没有从330猜口数，也没有抄 MW300R。",
         "水星/Mercury"),
    gone("NET-07038", "MW351R", "没有抄 MW350 一类相近型号，也没有从351猜口数。", "水星/Mercury", "水星官网检索"),
    gone("NET-07041", "MW456R", "没有抄 MW450R 或 MW460R。", "水星/Mercury", "水星官网检索"),
    gone("NET-07043", "MW548R", "没有抄 MW54R 或 MW54R+。", "水星/Mercury", "水星官网检索"),
    gone("NET-07044", "MW54R", "没有抄 MW54R+。加号没有补上。", "水星/Mercury", "水星官网检索"),
    gone("NET-07045", "MW54R+", "加号留着，没有并进 MW54R。", "水星/Mercury", "水星官网检索"),
    gone("NET-07048", "MWR300T", "没有抄 MWR300T+。加号没有补上。", "水星/Mercury", "水星官网检索"),
    gone("NET-07049", "MWR300T+", "加号留着，没有并进 MWR300T。", "水星/Mercury", "水星官网检索"),
    exact("NET-07058", "S108C", "https://www.mercurycom.com.cn/product-103-0.html",
          "8个10/100M自适应网络端口",
          "水星参数页标题是 S108C。正文和端口栏都是8个10/100M自适应网络端口。10/100没有加成10/100/1000。C留着，没有抄 S108V、S108D、S108M 或 S108P。机架高度栏仍空。",
          [("接口", "端口", "8个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-07062", "S108V", "https://www.mercurycom.com.cn/product-58-0.html",
          "8个10/100M自适应网络端口",
          "水星参数页标题是 S108V。正文是8个网络端口、10/100M双速自适应，端口栏是8个10/100M自适应网络端口，一致。V留着，没有抄 S108C。机架高度栏仍空。",
          [("接口", "端口", "8个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    gone("NET-07063", "S109G", "G留着，没有抄 S109P、S109PS 或 S109PL。", "水星/Mercury", "水星官网检索"),
    exact("NET-07065", "S109PL", "https://www.mercurycom.com.cn/product-201-0.html",
          "9个10/100Mbps RJ45端口，其中1-8端口支持PoE功功能",
          "水星参数页标题是 S109PL。正文是9个10/100M，包括8个PoE端口和1个上联口。端口栏是9个10/100Mbps，其中1到8端口支持PoE功功能，口数一致。功功能按原文留下。"
          "PL留着，没有抄 S109P 或 S109PS。电源输出功率128W没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "9个10/100Mbps RJ45端口，其中1-8端口支持PoE功功能")],
          "水星/Mercury", "水星网络"),
    exact("NET-07071", "S116M", "https://www.mercurycom.com.cn/product-60-0.html",
          "16个10/100M自适应网络端口",
          "水星参数页标题是 S116M。正文是16个RJ45接口、10/100M双速自适应，端口栏是16个10/100M自适应网络端口，一致。M留着。"
          "没有抄 S116 或 S116D 的已有规格，也没有抄它们的1U。这一页没有写U。机架高度栏仍空。",
          [("接口", "端口", "16个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    gone("NET-07073", "S117G", "G留着，没有抄 S116M。", "水星/Mercury", "水星官网检索"),
    exact("NET-07076", "S124D", "https://www.mercurycom.com.cn/product-64-0.html",
          "24个10/100M自适应网络端口",
          "水星参数页标题是 S124D。正文和端口栏都是24个10/100M自适应端口。D留着。没有抄 S124 的24个10/100和1U，也没有抄 S126G。"
          "页面写的是也可标准机架安装，没有写U，没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    gone("NET-07079", "S205", "没有从205猜口数，也没有抄 S108C。", "水星/Mercury", "水星官网检索"),
    exact("NET-07082", "SG105D", "https://www.mercurycom.com.cn/product-345-0.html",
          "5个10/100/1000M自适应网络端口",
          "水星参数页标题是 SG105D。正文和端口栏都是5个10/100/1000M自适应端口，和1000M全双工一致。页面自己写成10/100/1000。D留着，没有抄 SG105 Pro、SG105C、SG105M、SG105P。"
          "通用线速表没有写成这台的包转发率。机架高度栏仍空。",
          [("接口", "端口", "5个10/100/1000M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-07094", "SG116D", "https://www.mercurycom.com.cn/product-175-0.html",
          "16个10/100/1000M自适应RJ45端口（Auto MDI/MDIX）；功耗最大30W",
          "水星参数页标题是 SG116D。正文和端口栏都是16个10/100/1000M自适应RJ45端口，和1000M全双工一致。功耗这一行是最大30W。D留着，没有抄 SG116、SG116M 或 SG116D Pro。"
          "也可标准机架安装没有写成1U。通用线速表没有写成包转发率。机架高度栏仍空。",
          [("接口", "端口", "16个10/100/1000M自适应RJ45端口（Auto MDI/MDIX）"), ("电源", "设备功耗", "最大30W")],
          "水星/Mercury", "水星网络"),
    exact("NET-07095", "SG116D Pro", "https://www.mercurycom.com.cn/product-337-0.html",
          "16个10/100/1000M自适应RJ45端口（Auto MDI/MDIX）",
          "水星参数页标题是 SG116D Pro。正文和端口栏都是16个10/100/1000M自适应RJ45端口。Pro留着，没有并进 SG116D，也没有抄它的最大30W。"
          "电源及功耗这一格只写了输入电压，没有当成整机功耗。19英寸或标准机架安装没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "16个10/100/1000M自适应RJ45端口（Auto MDI/MDIX）")],
          "水星/Mercury", "水星网络"),
    exact("NET-07096", "SG116DM", "https://www.mercurycom.com.cn/product-417-0.html",
          "16个10/100/1000M自适应网络端口",
          "水星参数页标题是 SG116DM。端口栏是16个10/100/1000M自适应网络端口。VLAN模式里的1到14口和15、16口是这16个口里的分工，没有另算。DM留着，没有抄 SG116D。机架高度栏仍空。",
          [("接口", "端口", "16个10/100/1000M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-07098", "SG116PS", "https://www.mercurycom.com.cn/product-393-0.html",
          "16个10/100/1000Mbps RJ45端口，所有端口均支持PoE功能",
          "水星参数页标题是 SG116PS。正文是16个10/100M/1000M自适应RJ45端口且都支持PoE输出，端口栏是16个10/100/1000Mbps且都支持PoE功能，口数一致。这里写的是PoE功能，没有改成功功能。"
          "PS留着。电源输出功率128W没有当成整机功耗。没有抄 SG116D。机架高度栏仍空。",
          [("接口", "端口", "16个10/100/1000Mbps RJ45端口，所有端口均支持PoE功能")],
          "水星/Mercury", "水星网络"),
    gone("NET-07099", "SG118P", "水星检索打开的是 SG118PL，不是 SG118P。PL没有去掉，没有抄它的口数。", "水星/Mercury", "水星官网检索"),
    exact("NET-07100", "SG118PL", "https://www.mercurycom.com.cn/product-430-0.html",
          "16个10/100/1000Mbps RJ45端口，其中1~16端口支持PoE功能；2个千兆SFP端口",
          "水星参数页标题是 SG118PL。正文是16个10/100M/1000M口加2个千兆SFP，1到16口支持PoE，和端口栏一致。SFP没有当成复用口另算。这里写的是PoE功能。"
          "PL留着，没有抄 SG118P。电源输出功率250W没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "16个10/100/1000Mbps RJ45端口，其中1~16端口支持PoE功能；2个千兆SFP端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-07101", "SG124", "https://www.mercurycom.com.cn/product-68-0.html",
          "24个10/100/1000M自适应RJ45端口（Auto MDI/MDIX）；功耗最大42W",
          "水星参数页标题是 SG124。正文和端口栏都是24个10/100/1000M自适应端口。汇聚模式里的两个UPLINK是这24个口里的，没有另算。功耗这一行是最大42W。"
          "没有抄 SG124D 的56Gbps。19英寸标准机架没有写成1U。通用线速表没有写成包转发率。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000M自适应RJ45端口（Auto MDI/MDIX）"), ("电源", "设备功耗", "最大42W")],
          "水星/Mercury", "水星网络"),
    exact("NET-07102", "SG124D", "https://www.mercurycom.com.cn/product-176-0.html",
          "24个10/100/1000M自适应RJ45端口（Auto MDI/MDIX）；交换容量56Gbps",
          "水星参数页标题是 SG124D。端口栏是24个10/100/1000M自适应RJ45端口。交换容量56Gbps写在这一款正文里。D留着，没有抄 SG124 的最大42W，也没有抄 SG124D Pro。"
          "电源及功耗这一格只写了输入电压，没有当成整机功耗。标准机架安装没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000M自适应RJ45端口（Auto MDI/MDIX）"), ("性能", "交换容量", "56Gbps")],
          "水星/Mercury", "水星网络"),
    exact("NET-07105", "SG126P", "https://www.mercurycom.com.cn/product-395-0.html",
          "24个10/100/1000Mbps RJ45端口，支持PoE功功能；2个千兆SFP端口",
          "水星参数页标题是 SG126P。正文是24个10/100/1000M口加2个千兆SFP，1到24口为PoE口。端口栏原文是24个10/100/1000Mbps RJ45端口，支持PoE功功能，加2个千兆SFP端口，功功能按原文留下。"
          "P留着。没有抄 SG126L 的24个10/100加2个千兆，也没有抄它的1U。电源输出最大250W没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000Mbps RJ45端口，支持PoE功功能；2个千兆SFP端口")],
          "水星/Mercury", "水星网络"),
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
        if row["disposition"] == "待核" and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 23, "三方": 2, "仍未找到": 25}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 28:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))


def install_pdfs() -> None:
    for relative, url in PDFS.items():
        dests = [ROOT / "data" / "device_specs" / "pdfs" / relative, MAIN_PDF / relative]
        for dest in dests:
            dest.parent.mkdir(parents=True, exist_ok=True)
        target = dests[0]
        if not target.exists() or target.stat().st_size < 1000:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=60) as response, target.open("wb") as handle:
                shutil.copyfileobj(response, handle)
        if target.read_bytes()[:4] != b"%PDF":
            raise RuntimeError(relative)
        if dests[1].resolve() != target.resolve():
            shutil.copy2(target, dests[1])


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


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47087:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47087).model != "MCS1516D-P":
        raise RuntimeError("47087")
    if db.get(DeviceSpecProduct, 47025).model != "G2124T":
        raise RuntimeError("47025")
    if one(db, "NET-06839").model != "DCS-4500-26T" or one(db, "NET-06839").spec_product_id != 44925:
        raise RuntimeError("DCS-4500-26T")
    if db.get(DeviceSpecProduct, 47024).model != "SJJ1823":
        raise RuntimeError("47024")
    if db.get(DeviceSpecProduct, 47023).model != "SG-6000-AX500":
        raise RuntimeError("47023")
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
    if unmapped(db) != 6375:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47087, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived or item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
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
    if new_ids != list(range(47088, 47113)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47088
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units is not None or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"]:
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
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 6350:
        raise RuntimeError(unmapped(db))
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
    if detail.cell(5018, 2).value != "NET-06992" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(4776, 2).value != "NET-06690" or detail.cell(4776, 5).value != "完全匹配":
        raise SystemExit("G2124T")
    if detail.cell(4761, 2).value != "NET-06675" or detail.cell(4761, 5).value != "待核":
        raise SystemExit("F1024")
    if detail.cell(4725, 2).value != "NET-06638" or detail.cell(4725, 5).value != "完全匹配":
        raise SystemExit("SJJ")
    if detail.cell(4678, 2).value != "NET-06583" or detail.cell(4678, 5).value != "完全匹配":
        raise SystemExit("AX500")
    if detail.cell(4674, 2).value != "NET-06569" or detail.cell(4674, 5).value != "待核":
        raise SystemExit("A22")
    if pending.cell(288, 2).value != "NET-06978" or pending.max_row != 288 or third_sheet.max_row != 598 or alias.max_row != 40 or params.max_row != 8739:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8739, 2).value != "NET-06992":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5018)}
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
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(5018, 2).value != "NET-06992" or detail.cell(START, 2).value != "NET-06994" or detail.cell(5068, 2).value != "NET-07105" or detail.cell(5069, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5019, 5).value != "完全匹配":
        raise SystemExit("MCS1524D-P")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 288 or pending.cell(288, 2).value != "NET-06978":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8767 or params.cell(8739, 2).value != "NET-06992" or params.cell(8740, 2).value != "NET-06994" or params.cell(8767, 2).value != "NET-07105":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 600 or third_sheet.cell(599, 2).value != "NET-07012" or third_sheet.cell(600, 2).value != "NET-07013" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row} {third_sheet.cell(third_sheet.max_row, 2).value}")
    detail.auto_filter.ref = "A1:P5068"
    params.auto_filter.ref = "A1:H8767"
    pending.auto_filter.ref = "A1:F288"
    third_sheet.auto_filter.ref = "A1:H600"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 23，系列级参数 0，三方 2，仍未找到 25，待核 0，并入别名 0。口数只抄标题正好是这一款的参数页。MW310RE 没有端口，MW330R 参数栏是空的，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 23, 0, 2, 25, 0, 0)


def main() -> None:
    check_lists()
    install_pdfs()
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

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
BATCH = "网络规格补采20261217-b106"
START = 5169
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
    + list(range(46970, 47122))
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
    "NET-07109", "NET-07111", "NET-07112", "NET-07187", "NET-07189",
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
    gone("NET-07965", "Catalyst Blade Switch 3040", "官网标题带 for FSC，不是这一款。没有从3040猜口数，也没有抄3125或3130。", "思科/Cisco", "思科官网检索"),
    gone("NET-07966", "Catalyst Blade Switch 3125G", "订货行是 3125G for HP。G留着。没有抄3125X或3120。", "思科/Cisco", "思科官网检索"),
    gone("NET-07967", "Catalyst Blade Switch 3125X", "订货行是 3125X for HP。X留着。没有抄3125G。", "思科/Cisco", "思科官网检索"),
    gone("NET-07968", "Catalyst Blade Switch 3130G", "安装说明把3130和3032的口数写在一起。G留着。没有拆开写入，也没有抄3130X。", "思科/Cisco", "思科官网检索"),
    gone("NET-07969", "Catalyst Blade Switch 3130X", "安装说明把3130和3032的口数写在一起。X留着。没有抄3130G。", "思科/Cisco", "思科官网检索"),
    gone("NET-07986", "CS-KITP60-K9", "K9留着。订货说明是会议室套件，没有这一款自己的网口。没有并进 CS-KITPRO-P60-K9。", "思科/Cisco", "思科官网检索"),
    gone("NET-07987", "CS-KITPRO-P60-K9", "K9留着。没有并进 CS-KITP60-K9，也没有从P60猜口数。", "思科/Cisco", "思科官网检索"),
    exact("NET-07988", "CSS11501", "https://www.cisco.com/c/dam/global/de_de/assets/portal-content/produkte-loesungen/sbcs/downloads/cisco_product_quick_reference_guide_e.pdf",
          "8个10/100 Ethernet；1个Gigabit Ethernet (GBIC) port；交换容量Aggregate 6 Gbps；机箱高度1.75 in. (1 rack unit)",
          "思科产品速查的规格列是 Cisco CSS 11501，订货行是 CSS11501。基本配置是8个10/100和1个GBIC千兆。10/100没有加成。GBIC是这1个千兆口的光模块，没有另算。"
          "系列概述把11501和11501S写在一起的那句没有用。机箱高度1.75 in. (1 rack unit)只写在规格正文。Integrated AC没有当成瓦数。没有抄CSS11501S。",
          [("接口", "端口", "8个10/100 Ethernet；1个Gigabit Ethernet (GBIC) port"),
           ("性能", "交换容量", "Aggregate 6 Gbps"),
           ("外观", "机箱高度", "1.75 in. (1 rack unit)")],
          "思科/Cisco", "Cisco"),
    gone("NET-07989", "CSS11501S", "S留着。订货行是 CSS11501S-C-K9，不是 CSS11501S。没有抄CSS11501。", "思科/Cisco", "思科官网检索"),
    exact("NET-07990", "CSS11503-AC", "https://www.cisco.com/c/dam/global/de_de/assets/portal-content/produkte-loesungen/sbcs/downloads/cisco_product_quick_reference_guide_e.pdf",
          "SCM with 2 GE ports（requires SFP GBICs）",
          "订货行标题是 CSS11503-AC。这一句是SCM with 2 GE ports，需要SFP GBIC。没有抄规格列 Cisco CSS 11503 的2U、20Gbps和最多32个10/100。AC是电源制式，没有写成瓦数。没有抄CSS11501。",
          [("接口", "端口", "SCM with 2 GE ports（requires SFP GBICs）")],
          "思科/Cisco", "Cisco"),
    gone("NET-08050", "L-AIR-CTVM-5-K9", "这是最多5个接入点的许可订货号。K9留着。页面没有这一款自己的网口，没有从5猜口数。", "思科/Cisco", "思科官网检索"),
    exact("NET-08079", "MS120-24P", "https://documentation.meraki.com/Switching/MS_-_Switches/Product_Information/Overviews_and_Datasheets/MS120_Datasheet",
          "24个1GbE RJ45；4个1GbE SFP；交换容量56 Gbps；Power Load (idle/max) 28 / 425 W；PoE 370 W；机箱高度1U Rack Mount",
          "Meraki MS120数据表的列标题是 MS120-24P。1GbE RJ45是24，1GbE SFP是4。管理口没有写成业务口。交换容量56 Gbps写在规格正文。"
          "PoE栏单独写了370W，Power Load是28 / 425 W，分开写入。机箱高度1U Rack Mount只写在规格正文。没有抄MS120-8FP。",
          [("接口", "端口", "24个1GbE RJ45；4个1GbE SFP"),
           ("性能", "交换容量", "56 Gbps"),
           ("电源", "设备功耗", "Power Load (idle/max) 28 / 425 W"),
           ("电源", "PoE功率", "370 W"),
           ("外观", "机箱高度", "1U Rack Mount")],
          "思科/Cisco", "Meraki"),
    gone("NET-08080", "MS130-24P-HW", "HW留着。数据表列标题是 MS130-24P，不是 MS130-24P-HW。没有抄那一列，也没有从24猜口数。", "思科/Cisco", "Meraki官网检索"),
    review("NET-08081", "MS210-24P", "https://documentation.meraki.com/Switching/MS_-_Switches/Product_Information/Overviews_and_Datasheets/MS210_Datasheet",
         "Meraki MS210数据表里 MS210-24P 这一列 Power Consumption 是15-882W，Power Load (idle/max) 是21 / 448 W，同一页功耗对不上。整条待核，没有写入。没有抄MS120-24P。",
         "思科/Cisco"),
    exact("NET-08082", "MS410-16", "https://documentation.meraki.com/Switching/MS_-_Switches/Product_Information/Overviews_and_Datasheets/MS410_Datasheet",
          "16个1GbE SFP；2个10GbE SFP+；交换容量72 Gbps；Power Load (idle/max) 50 / 85 W；机箱高度1U Rack Mount",
          "Meraki MS410数据表的列标题是 MS410-16。1GbE SFP是16，10GbE SFP+是2。堆叠口和管理口没有写成业务口。交换容量72 Gbps写在规格正文。"
          "Power Load (idle/max) 50 / 85 W是这一列的功耗。250W AC是电源输出，没有当成整机功耗。机箱高度1U Rack Mount只写在规格正文。没有从16猜口数，也没有抄MS410-32。",
          [("接口", "端口", "16个1GbE SFP；2个10GbE SFP+"),
           ("性能", "交换容量", "72 Gbps"),
           ("电源", "设备功耗", "Power Load (idle/max) 50 / 85 W"),
           ("外观", "机箱高度", "1U Rack Mount")],
          "思科/Cisco", "Meraki"),
    gone("NET-08083", "MX68W-HW", "HW和W留着。数据表列标题是 MX68W，不是 MX68W-HW。没有抄MX67W的1U和已有摘要。无线速率没有写成网口。", "思科/Cisco", "Meraki官网检索"),
    gone("NET-08084", "MX85W-HW", "W和HW留着。数据表标题是 MX85，不是 MX85W-HW。没有抄MX75的1U。无线速率没有写成网口。", "思科/Cisco", "Meraki官网检索"),
    gone("NET-08173", "ONS 15216", "没有抄15310或15454。业务槽、电源槽和风扇槽没有写成固定口。", "思科/Cisco", "思科官网检索"),
    gone("NET-08174", "ONS 15310CL", "CL留着。没有抄15310MA或15310ME。槽位没有写成固定口。", "思科/Cisco", "思科官网检索"),
    gone("NET-08175", "ONS 15310MA", "MA留着。没有抄15310CL或15310ME。", "思科/Cisco", "思科官网检索"),
    gone("NET-08176", "ONS 15310ME", "ME留着。没有抄15310CL或15310MA。", "思科/Cisco", "思科官网检索"),
    gone("NET-08177", "ONS 15454", "没有抄15454E或15600，也没有抄M12、M2、M6。", "思科/Cisco", "思科官网检索"),
    gone("NET-08178", "ONS 15454E", "E留着。没有并进ONS 15454。", "思科/Cisco", "思科官网检索"),
    gone("NET-08179", "ONS 15600", "没有抄15454。槽位没有写成固定口。", "思科/Cisco", "思科官网检索"),
    gone("NET-08180", "ONS 15454 M12 MSTP", "空格留着。没有从12猜口数，也没有抄M2或M6。", "思科/Cisco", "思科官网检索"),
    gone("NET-08181", "ONS 15454 M2 MSTP", "空格留着。没有从2猜口数，也没有抄M12或M6。", "思科/Cisco", "思科官网检索"),
    gone("NET-08182", "ONS 15454 M6 MSTP", "空格留着。没有从6猜口数，也没有抄M12或M2。", "思科/Cisco", "思科官网检索"),
    gone("NET-08400", "FI-ACC-6332", "官网订货行是 UCS-ACC-6332 机箱附件包，不是 FI-ACC-6332。没有抄 FI-6332-16UP 的1U和24加16口。", "思科/Cisco", "思科官网检索"),
    exact("NET-08401", "UCS 2204XP", "https://www.cisco.com/c/en/us/products/collateral/servers-unified-computing/ucs-6300-series-fabric-interconnects/data_sheet_c78-675243.html",
          "four 10 Gigabit Ethernet, FCoE-capable, SFP+ ports；sixteen 10 Gigabit Ethernet ports connected through the midplane",
          "数据表小节标题是 Cisco UCS 2204XP Fabric Extender。对外是4个10GbE SFP+，经中板是16个10GbE。没有抄UCS 2208XP，也没有抄6248UP的1U和6296UP的2U。两台一起的80Gbps没有写成这一台的交换容量。",
          [("接口", "端口", "four 10 Gigabit Ethernet, FCoE-capable, SFP+ ports；sixteen 10 Gigabit Ethernet ports connected through the midplane")],
          "思科/Cisco", "Cisco"),
    exact("NET-08402", "UCS 2208XP", "https://www.cisco.com/c/en/us/products/collateral/servers-unified-computing/ucs-6300-series-fabric-interconnects/data_sheet_c78-675243.html",
          "eight 10 Gigabit Ethernet, FCoE-capable, SFP+ ports；thirty-two 10 Gigabit Ethernet ports connected through the midplane",
          "数据表小节标题是 Cisco UCS 2208XP Fabric Extender。对外是8个10GbE SFP+，经中板是32个10GbE。没有抄UCS 2204XP，也没有抄6248UP或6296UP的机架高度。两台一起的160Gbps没有写成这一台的交换容量。",
          [("接口", "端口", "eight 10 Gigabit Ethernet, FCoE-capable, SFP+ ports；thirty-two 10 Gigabit Ethernet ports connected through the midplane")],
          "思科/Cisco", "Cisco"),
    gone("NET-08423", "WRV200", "没有打开标题正好是 WRV200 的规格表。对比页里的4口10/100没有写入。没有抄WRV210。", "思科/Cisco", "思科官网检索"),
    exact("NET-08424", "WRV210", "https://www.cisco.com/c/dam/global/zh_cn/solutions/small-business/products/routers/pdf/wrv210.pdf",
          "4个10/100 RJ-45端口，1个10/100 RJ-45互联网端口；NAT 93Mbps；IPSec 23Mbps",
          "思科中文数据表的规格表标题是 Cisco WRV210。端口是4个10/100 RJ-45和1个10/100 RJ-45互联网口。10/100没有加成。无线速率没有写成网口。"
          "电源口12V/1A是适配器，没有当成整机功耗。NAT 93Mbps和IPSec 23Mbps是这一页标的吞吐。没有抄WRV200或WRVS4400N。",
          [("接口", "端口", "4个10/100 RJ-45端口，1个10/100 RJ-45互联网端口"),
           ("性能", "吞吐", "NAT 93Mbps；IPSec 23Mbps")],
          "思科/Cisco", "Cisco"),
    gone("NET-08425", "WRVS4400N", "快速指南和多型号对比页的广域网速率对不齐，没有拆开写入。没有抄WRV210的4个10/100。", "思科/Cisco", "思科官网检索"),
    gone("NET-08445", "KX-NS300CN", "CN留着。没有打开标题正好是 KX-NS300CN 的规格页，没有并进 KX-NS300。", "松下/Panasonic", "松下官网检索"),
    gone("NET-08446", "TGW1E1", "没有从1猜E1口数，也没有抄TGW2E1。", "塔迪兰/Tadiran", "塔迪兰官网检索"),
    gone("NET-08447", "TGW2E1", "没有从2猜E1口数，也没有抄TGW1E1。", "塔迪兰/Tadiran", "塔迪兰官网检索"),
    gone("NET-08449", "T-Force1600-ADC", "没有从1600猜口数。", "太一星辰/T1", "太一星辰官网检索"),
    third("NET-08451", "3G150B", "https://detail.zol.com.cn/293/292035/param.shtml",
          "1个10/100Mbps LAN/WAN复用接口",
          "中关村参数页标题是腾达3G150B。网络接口是1个10/100Mbps LAN/WAN复用接口。无线速率没有写成网口。USB没有写成业务口。电源功率5W没有当成整机功耗。加号和字母留着，没有互抄。",
          [("接口", "端口", "1个10/100Mbps LAN/WAN复用接口")],
          "腾达/Tenda"),
    third("NET-08452", "3G150M", "https://detail.zol.com.cn/235/234618/param.shtml",
          "1个10/100Mbps LAN/WAN复用接口",
          "中关村参数页标题是腾达3G150M。网络接口是1个10/100Mbps LAN/WAN复用接口。无线速率没有写成网口。USB没有写成业务口。电源功率小于5W没有当成整机功耗。没有抄3G150B。加号和字母留着，没有互抄。",
          [("接口", "端口", "1个10/100Mbps LAN/WAN复用接口")],
          "腾达/Tenda"),
    third("NET-08453", "3G150M+", "https://detail.zol.com.cn/359/358051/param.shtml",
          "1个10/100Mbps LAN/WAN复用接口",
          "中关村参数页标题是腾达3G150M+。网络接口是1个10/100Mbps LAN/WAN复用接口。无线速率没有写成网口。USB没有写成业务口。加号留着，没有并进3G150M。适配器电压没有当成整机功耗。加号和字母留着，没有互抄。",
          [("接口", "端口", "1个10/100Mbps LAN/WAN复用接口")],
          "腾达/Tenda"),
    third("NET-08454", "3G150S", "https://detail.zol.com.cn/344/343654/param.shtml",
          "1个10/100Mbps LAN/WAN复用接口",
          "中关村参数页标题是腾达3G150S。网络接口是1个10/100Mbps LAN/WAN复用接口。无线速率没有写成网口。USB没有写成业务口。S留着，没有并进3G150M。适配器电压没有当成整机功耗。加号和字母留着，没有互抄。",
          [("接口", "端口", "1个10/100Mbps LAN/WAN复用接口")],
          "腾达/Tenda"),
    gone("NET-08455", "3G186R", "R留着。没有打开标题正好是3G186R的参数页，没有抄3G189R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08456", "3G189R", "R留着。没有打开标题正好是3G189R的参数页，没有抄3G186R。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08457", "3G611R", "https://detail.zol.com.cn/200/199771/param.shtml",
          "1个10/100Mbps WAN口 4个10/100Mbps LAN口",
          "中关村参数页标题是腾达3G611R。网络接口是1个10/100Mbps WAN口 4个10/100Mbps LAN口。无线速率没有写成网口。USB没有写成业务口。电源功率15W没有当成整机功耗。没有抄3G611R+。加号和字母留着，没有互抄。",
          [("接口", "端口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口")],
          "腾达/Tenda"),
    gone("NET-08458", "3G611R+", "加号留着，没有并进3G611R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08459", "3G622R", "没有并进3G622R+。对比页把两款写在一起，没有拆开写入。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08460", "3G622R+", "加号留着，没有并进3G622R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08461", "4G300", "没有打开标题正好是4G300的参数页。没有抄4G301或4G302。无线速率没有写成网口。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08462", "4G301", "https://detail.zol.com.cn/366/365526/param.shtml",
          "1个10/100Mbps LAN/WAN复用接口",
          "中关村参数页标题是腾达4G301。网络接口是1个10/100Mbps LAN/WAN复用接口。无线速率没有写成网口。USB没有写成业务口。没有抄4G300或4G302。适配器电压没有当成整机功耗。加号和字母留着，没有互抄。",
          [("接口", "端口", "1个10/100Mbps LAN/WAN复用接口")],
          "腾达/Tenda"),
    gone("NET-08463", "4G302", "没有打开标题正好是4G302的参数页。没有抄4G301。", "腾达/Tenda", "腾达官网检索"),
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
    if counts != {"完全匹配": 7, "三方": 6, "仍未找到": 36, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 23:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47121:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47121).model != "888E":
        raise RuntimeError("47121")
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
    if unmapped(db) != 6341:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47121, True):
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
    if new_ids != list(range(47122, 47135)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47122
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
    if unmapped(db) != 6328:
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
    if detail.cell(5168, 2).value != "NET-07964" or detail.cell(START, 2).value:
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
    if pending.cell(293, 2).value != "NET-07189" or pending.max_row != 293 or third_sheet.max_row != 602 or alias.max_row != 40 or params.max_row != 8779:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8779, 2).value != "NET-07231":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5168)}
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
    if detail.cell(5168, 2).value != "NET-07964" or detail.cell(START, 2).value != "NET-07965" or detail.cell(5218, 2).value != "NET-08463" or detail.cell(5219, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5176, 2).value != "NET-07988" or detail.cell(5176, 5).value != "完全匹配":
        raise SystemExit("CSS11501")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 294 or pending.cell(293, 2).value != "NET-07189" or pending.cell(294, 2).value != "NET-08081":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8802 or params.cell(8779, 2).value != "NET-07231" or params.cell(8780, 2).value != "NET-07988" or params.cell(8802, 2).value != "NET-08462":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 608 or third_sheet.cell(602, 2).value != "NET-07117" or third_sheet.cell(603, 2).value != "NET-08451" or third_sheet.cell(608, 2).value != "NET-08462" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5218"
    params.auto_filter.ref = "A1:H8802"
    pending.auto_filter.ref = "A1:F294"
    third_sheet.auto_filter.ref = "A1:H608"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 7，系列级参数 0，三方 6，仍未找到 36，待核 1，并入别名 0。口数只抄标题正好是这一款的那一列或订货行。MS210-24P同一页功耗对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 7, 0, 6, 36, 1, 0)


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

"""追加这 50 条。已写入的规格、46578、46822、46839 和待核行不改。"""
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
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b84"
START = 4069
TP = "普联/TP-LINK"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822)) + list(range(46823, 46839)) + list(range(46840, 46890))
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839]
P_5660 = "https://www.tp-link.com.cn/product_1133.html"
P_6300 = "https://service.tp-link.com.cn/download/20145/TL-WDR6300%20V2.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%971.0.0.pdf"
P_6500 = "https://service.tp-link.com.cn/download/20153/TL-WDR6500%20V2.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%971.0.0.pdf"
P_6510 = "https://www.tp-link.com.cn/product_420.html"
P_7400 = "https://www.tp-link.com.cn/product_1040.html?v=specification"
P_7400G = "https://www.tp-link.com.cn/product_1073.html"
P_7620 = "https://www.tp-link.com.cn/product_1272.html"
P_7660 = "https://www.tp-link.com.cn/product_1254.html?v=specification"
P_7680 = "https://www.tp-link.com.cn/product_1450.html"
P_8610 = "https://www.tp-link.com.cn/product_913.html"
P_8640 = "https://www.tp-link.com.cn/product_1063.html"
P_8660 = "https://www.tp-link.com.cn/product_1224.html?v=specification"
P_8690 = "https://www.tp-link.com.cn/product_1340.html"
P_1041 = "https://service.tp-link.com.cn/download/2012210173946.pdf"
P_1043 = "https://static.tp-link.com/TL-WR1043N_V5_Datasheet.pdf"
P_2041 = "https://service.tp-link.com.cn/download/20154/TL-WR2041N%20V4.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%971.0.0.pdf"
P_2543 = "https://service.tp-link.com.cn/download/2012220173767.pdf"
PDFS = {
    "w6300": ("网络-普联/tp-link-wdr6300.pdf", P_6300),
    "w6500": ("网络-普联/tp-link-wdr6500.pdf", P_6500),
    "wr1041": ("网络-普联/tp-link-wr1041n.pdf", P_1041),
    "wr1043": ("网络-普联/tp-link-wr1043n-v5.pdf", P_1043),
    "wr2041": ("网络-普联/tp-link-wr2041n.pdf", P_2041),
    "wr2543": ("网络-普联/tp-link-wr2543n.pdf", P_2543),
}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659",
)
MISS = "中关村检索页标题不是这一款，京东打开是验证页，太平洋检索没有打开这一款的参数页。"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": TP, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一页。", "confidence": "高",
        "source_kind": "官网", "source_name": "普联", "site": "普联",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": TP, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis):
    return miss(standard_id, model, zol("TP-LINK " + model), basis)


ROWS = [
    exact("NET-05722", "TL-WDR5660千兆版", P_5660,
          "3个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 300Mbps，5GHz 867Mbps",
          "普联产品页标题是 TL-WDR5660千兆版。以太网端口是3个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN。无线速率是2.4GHz 300Mbps、5GHz 867Mbps，没有写成网口。没有抄 TL-WDR5620千兆版，也没有并进 TL-WDR5660。",
          [("接口", "端口", "3个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 300Mbps，5GHz 867Mbps")]),
    gone("NET-05723", "TL-WDR5670", "没有标题正好是 TL-WDR5670 的端口列。展厅上的千兆版不是这一款，没有抄。" + MISS),
    gone("NET-05724", "TL-WDR5800", "没有标题正好是 TL-WDR5800 的端口列。千兆版没有并。" + MISS),
    gone("NET-05725", "TL-WDR5800千兆版", "没有标题正好是 TL-WDR5800千兆版 的端口列。没有抄 TL-WDR5800。" + MISS),
    gone("NET-05726", "TL-WDR5820", "没有标题正好是 TL-WDR5820 的端口列。千兆版没有并。" + MISS),
    gone("NET-05727", "TL-WDR5820千兆版", "没有标题正好是 TL-WDR5820千兆版 的端口列。没有抄 TL-WDR5820。" + MISS),
    exact("NET-05728", "TL-WDR6300", P_6300,
          "4个10/100M LAN口，1个10/100M WAN口；2.4GHz 300Mbps，5GHz 867Mbps",
          "普联配置指南标题是 TL-WDR6300。附录是4个10/100Mbps LAN和1个10/100Mbps WAN。简介的2.4G 300M和5G 867M是无线速率，没有写成网口。没有抄千兆版。",
          [("接口", "端口", "4个10/100M RJ45 LAN口，1个10/100M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 300Mbps，5GHz 867Mbps")],
          pdf="w6300"),
    gone("NET-05729", "TL-WDR6300千兆版", "介绍页只说WAN和LAN支持千兆，没有写出口数。没有从 TL-WDR6300 的4个百兆口抄过来。" + MISS),
    gone("NET-05730", "TL-WDR6320", "没有标题正好是 TL-WDR6320 的端口列。千兆版没有并。" + MISS),
    gone("NET-05731", "TL-WDR6320千兆版", "没有标题正好是 TL-WDR6320千兆版 的端口列。没有抄 TL-WDR6320。" + MISS),
    exact("NET-05732", "TL-WDR6500", P_6500,
          "4个10/100M LAN口，1个10/100M WAN口；2.4GHz 450Mbps，5GHz 867Mbps",
          "普联配置指南标题是 TL-WDR6500。主要特性和附录都是4个10/100Mbps LAN和1个10/100Mbps WAN。2.4G 450M和5G 867M与附录的11n 450Mbps、11ac 867Mbps一致，是无线速率。没有抄千兆版。",
          [("接口", "端口", "4个10/100M RJ45 LAN口，1个10/100M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 450Mbps，5GHz 867Mbps")],
          pdf="w6500"),
    gone("NET-05733", "TL-WDR6500千兆版", "没有标题正好是 TL-WDR6500千兆版 的端口列。没有抄 TL-WDR6500 的百兆口。" + MISS),
    exact("NET-05734", "TL-WDR6510", P_6510,
          "4个10/100M LAN口，1个10/100M WAN口",
          "普联产品页标题是 TL-WDR6510。接口是4个10/100M LAN和1个10/100M WAN。配置指南同一款也是这4个百兆LAN和1个百兆WAN。5G速率产品页写867Mbps，配置指南写866M，速率没有写入。",
          [("接口", "端口", "4个10/100M RJ45 LAN口，1个10/100M RJ45 WAN口")]),
    gone("NET-05735", "TL-WDR6800", "没有标题正好是 TL-WDR6800 的端口列。千兆版没有并。" + MISS),
    gone("NET-05736", "TL-WDR6800千兆版", "没有标题正好是 TL-WDR6800千兆版 的端口列。没有抄 TL-WDR6800。" + MISS),
    gone("NET-05737", "TL-WDR7300", "没有标题正好是 TL-WDR7300 的端口列。机架高度2没有改。千兆版没有并。" + MISS),
    gone("NET-05738", "TL-WDR7300千兆版", "没有标题正好是 TL-WDR7300千兆版 的端口列。机架高度2没有改。没有抄 TL-WDR7300。" + MISS),
    gone("NET-05739", "TL-WDR7340", "没有标题正好是 TL-WDR7340 的端口列。千兆版没有并。" + MISS),
    gone("NET-05740", "TL-WDR7340千兆版", "没有标题正好是 TL-WDR7340千兆版 的端口列。没有抄 TL-WDR7340。" + MISS),
    exact("NET-05741", "TL-WDR7400", P_7400,
          "4个10/100M LAN口，1个10/100M WAN口；2.4GHz 300Mbps，5GHz 1733Mbps",
          "普联规格页标题是 TL-WDR7400。接口是4个10/100M LAN和1个10/100M WAN。无线速率是2.4GHz 300Mbps、5GHz 1733Mbps，与简介的2033Mbps合得上，没有写成网口。没有抄千兆版。机架高度2没有改。",
          [("接口", "端口", "4个10/100M RJ45 LAN口，1个10/100M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 300Mbps，5GHz 1733Mbps")]),
    exact("NET-05742", "TL-WDR7400千兆版", P_7400G,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 300Mbps，5GHz 1733Mbps",
          "普联产品页标题是 TL-WDR7400千兆版。接口是4个10/100/1000M LAN和1个10/100/1000M WAN。无线速率是2.4GHz 300Mbps、5GHz 1733Mbps，没有写成网口。没有抄 TL-WDR7400 的百兆口。机架高度2没有改。",
          [("接口", "端口", "4个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 300Mbps，5GHz 1733Mbps")]),
    gone("NET-05743", "TL-WDR7500", "没有标题正好是 TL-WDR7500 的端口列。机架高度2没有改。" + MISS),
    gone("NET-05744", "TL-WDR7510", "没有标题正好是 TL-WDR7510 的端口列。" + MISS),
    exact("NET-05745", "TL-WDR7620千兆版", P_7620,
          "3个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 600Mbps，5GHz 1300Mbps",
          "普联产品页标题是 TL-WDR7620千兆版。以太网端口是3个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN。无线速率是2.4GHz 600Mbps、5GHz 1300Mbps，没有写成网口。12V/1A是电源适配器，没有当成整机功耗。没有抄 TL-WDR7632。",
          [("接口", "端口", "3个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 600Mbps，5GHz 1300Mbps")]),
    gone("NET-05747", "TL-WDR7650", "展厅标题是 TL-WDR7650千兆易展Turbo版，不是 TL-WDR7650。易展和Turbo没有并，那一页的3个口没有写入。" + MISS),
    exact("NET-05748", "TL-WDR7660千兆版", P_7660,
          "3个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 600Mbps，5GHz 1300Mbps",
          "普联规格页标题是 TL-WDR7660千兆版。接口栏写3个10/100M/1000M LAN和1个10/100M/1000M WAN，简介是1个千兆WAN和3个千兆LAN，两边都是10/100/1000。无线速率是2.4GHz 600Mbps、5GHz 1300Mbps，没有写成网口。没有抄 TL-WDR7661千兆版，也没有抄 TL-WDR7660千兆易展Turbo版。",
          [("接口", "端口", "3个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 600Mbps，5GHz 1300Mbps")]),
    exact("NET-05750", "TL-WDR7680千兆易展Turbo版", P_7680,
          "4个10/100/1000M WAN/LAN自适应口；2.4GHz 600Mbps，5GHz 1300Mbps",
          "普联产品页标题是 TL-WDR7680千兆易展Turbo版。以太网端口是4个10/100/1000Mbps接口，支持WAN/LAN自适应。无线速率是2.4GHz 600Mbps、5GHz 1300Mbps，没有写成网口。12V/2A是电源适配器，没有当成整机功耗。易展和Turbo没有去掉，也没有并进其他7680。",
          [("接口", "端口", "4个10/100/1000M RJ45口，WAN/LAN自适应"),
           ("无线", "无线速率", "2.4GHz 600Mbps，5GHz 1300Mbps")]),
    gone("NET-05751", "TL-WDR7800", "介绍页标题是 TL-WDR7800，但写明接口数量要看规格表，正文没有口数。没有从型号猜。" + MISS),
    gone("NET-05752", "TL-WDR7800千兆版", "没有标题正好是 TL-WDR7800千兆版 的端口列。没有抄 TL-WDR7800。" + MISS),
    gone("NET-05753", "TL-WDR8400", "没有标题正好是 TL-WDR8400 的端口列。机架高度2没有改。" + MISS),
    gone("NET-05754", "TL-WDR8500", "没有标题正好是 TL-WDR8500 的端口列。" + MISS),
    gone("NET-05755", "TL-WDR8510", "没有标题正好是 TL-WDR8510 的端口列。" + MISS),
    gone("NET-05756", "TL-WDR8600", "展厅页标题不是 TL-WDR8600。正文只写了千兆WAN吞吐量，没有LAN口数，没有写入。" + MISS),
    gone("NET-05757", "TL-WDR8601", "没有标题正好是 TL-WDR8601 的端口列。没有抄 TL-WDR8600。" + MISS),
    exact("NET-05758", "TL-WDR8610", P_8610,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 800Mbps，5GHz 1733Mbps",
          "普联产品页标题是 TL-WDR8610。以太网端口是4个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN。无线速率2533Mbps拆成2.4GHz 800Mbps和5GHz 1733Mbps，没有写成网口。没有抄 TL-WDR8640 或 TL-WDR8660。",
          [("接口", "端口", "4个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 800Mbps，5GHz 1733Mbps")]),
    gone("NET-05759", "TL-WDR8620", "没有标题正好是 TL-WDR8620 的端口列。库里的协议碎片没有写入。" + MISS),
    gone("NET-05760", "TL-WDR8630", "没有标题正好是 TL-WDR8630 的端口列。" + MISS),
    exact("NET-05761", "TL-WDR8640", P_8640,
          "2个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 800Mbps，5GHz 1733Mbps",
          "普联产品页标题是 TL-WDR8640。正文和以太网端口都是1个千兆WAN和2个千兆LAN，写成10/100/1000Mbps。无线速率是2.4GHz 800Mbps、5GHz 1733Mbps，没有写成网口。没有抄 TL-WDR8610 的4个LAN口。",
          [("接口", "端口", "2个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 800Mbps，5GHz 1733Mbps")]),
    gone("NET-05762", "TL-WDR8650", "没有标题正好是 TL-WDR8650 的端口列。" + MISS),
    exact("NET-05763", "TL-WDR8660", P_8660,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口，1个USB 3.0口；2.4GHz 800Mbps，5GHz 1733Mbps",
          "普联规格页标题是 TL-WDR8660。以太网端口是4个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN，另有1个USB 3.0。无线速率是2.4GHz 800Mbps、5GHz 1733Mbps，没有写成网口。没有抄 TL-WDR8661。",
          [("接口", "端口", "4个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口，1个USB 3.0口"),
           ("无线", "无线速率", "2.4GHz 800Mbps，5GHz 1733Mbps")]),
    gone("NET-05764", "TL-WDR8661", "官网标题是 TL-WDR8661易展版，不是 TL-WDR8661。易展没有并，那一页的4个口没有写入。" + MISS),
    exact("NET-05765", "TL-WDR8690", P_8690,
          "3个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 800Mbps，5GHz 1733Mbps",
          "普联产品页标题是 TL-WDR8690。以太网端口是3个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN。无线速率是2.4GHz 800Mbps、5GHz 1733Mbps，没有写成网口。没有抄 TL-WDR8660 的4个LAN口。",
          [("接口", "端口", "3个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 800Mbps，5GHz 1733Mbps")]),
    exact("NET-05766", "TL-WR1041N", P_1041,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口；无线最高300Mbps",
          "普联配置指南标题是 TL-WR1041N。附录是4个10/100/1000M LAN和1个10/100/1000M WAN。11n最高300Mbps是无线速率，没有写成网口。20dBm是发射功率，没有当成整机功耗。没有抄 TL-WR1043N。",
          [("接口", "端口", "4个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "11n最高300Mbps")],
          pdf="wr1041"),
    exact("NET-05767", "TL-WR1043N", P_1043,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口；无线最高450Mbps",
          "普联规格书标题是 TL-WR1043N。以太网口是4个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN。无线速率最高450Mbps，没有写成网口。9V DC/0.85A写的是外置电源，没有当成整机功耗。没有抄 TL-WR1041N。",
          [("接口", "端口", "4个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "最高450Mbps")],
          pdf="wr1043"),
    gone("NET-05768", "TL-WR2041+", "没有标题正好是 TL-WR2041+ 的端口列。加号没有并进 TL-WR2041N。" + MISS),
    exact("NET-05769", "TL-WR2041N", P_2041,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高450Mbps",
          "普联配置指南标题是 TL-WR2041N。V4附录是4个10/100M Ethernet口和1个10/100M Internet口，V3附录同一写法。11n最高450Mbps是无线速率，没有写成网口。没有抄 TL-WR1041N 的千兆口，加号没有并。",
          [("接口", "端口", "4个10/100M RJ45 LAN口，1个10/100M RJ45 WAN口"),
           ("无线", "无线速率", "11n最高450Mbps")],
          pdf="wr2041"),
    gone("NET-05770", "TL-WR240", "没有标题正好是 TL-WR240 的端口列。加号没有并。" + MISS),
    gone("NET-05771", "TL-WR240+", "没有标题正好是 TL-WR240+ 的端口列。加号没有并进 TL-WR240。" + MISS),
    gone("NET-05772", "TL-WR245", "没有标题正好是 TL-WR245 的端口列。没有从245猜口数。" + MISS),
    exact("NET-05773", "TL-WR2543N", P_2543,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口，1个USB 2.0口；无线最高450Mbps",
          "普联配置指南标题是 TL-WR2543N。附录是4个10/100/1000Mbps LAN、1个10/100/1000Mbps INTERNET和1个USB 2.0。无线最高450Mbps，没有写成网口。没有抄 TL-WR2543ND。",
          [("接口", "端口", "4个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口，1个USB 2.0口"),
           ("无线", "无线速率", "最高450Mbps")],
          pdf="wr2543"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen, urls = [], {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + row.get("summary", "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError(len(ROWS))
    if counts != {"完全匹配": 17, "仍未找到": 33}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 33:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls.values()))



def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (relative, url) in PDFS.items():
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
        saved[key] = relative
    return saved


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


def apply(db: Session, pdfs: dict[str, str]) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46889:
        raise RuntimeError("spec id")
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
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=relative,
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
        item.evidence_file = relative
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 17 or new_ids[0] <= 46889 or new_ids != list(range(new_ids[0], new_ids[0] + 17)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46889:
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
    db.commit()
    print("specs", new_ids[0], new_ids[-1])


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel(pdfs: dict[str, str]) -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(4068, 2).value != "NET-05721" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(246, 2).value != "NET-05659" or pending.max_row != 246 or third_sheet.max_row != 559 or alias.max_row != 40 or params.max_row != 8330:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(4068, 2).value != "NET-05721" or detail.cell(START, 2).value != "NET-05722" or detail.cell(4118, 2).value != "NET-05773":
        raise SystemExit("追加不对")
    if detail.cell(4119, 2).value or pending.max_row != 246 or pending.cell(246, 2).value != "NET-05659" or third_sheet.max_row != 559 or third_sheet.cell(559, 2).value != "NET-05641" or alias.max_row != 40 or params.max_row != 8363:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4118"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 17，系列级参数 0，三方 0，仍未找到 33，待核 0，并入别名 0。口数按各自标题写入。千兆版没有并进百兆版。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 17, 0, 0, 33, 0, 0)


def main() -> None:
    pdfs = install_pdfs()
    db = SessionLocal()
    try:
        apply(db, pdfs)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(pdfs)


if __name__ == "__main__":
    main()

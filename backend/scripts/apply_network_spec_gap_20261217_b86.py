"""追加这 50 条。已写入的规格、四个空号和待核行不改。"""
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
BATCH = "网络规格补采20261217-b86"
START = 4169
TP = "普联/TP-LINK"
VENUS = "启明星辰/Venus"
ZOL = "中关村在线"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46924))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893]
P_9300 = "https://www.tp-link.com.cn/product_853.html"
P_9500 = "https://www.tp-link.com.cn/product_852.html"
P_9520 = "https://www.tp-link.com.cn/product_1047.html"
P_1200 = "https://www.tp-link.com.cn/product_797.html?v=specification"
P_900 = "https://service.tp-link.com.cn/download/pdf/620.pdf"
P_XAP = "https://www.tp-link.com.cn/product_1875.html?v=specification"
P_1850 = "https://www.tp-link.com.cn/product_1685.html"
P_1860 = "https://www.tp-link.com.cn/product_1637.html"
P_3060 = "https://www.tp-link.com.cn/product_1992.html"
P_5430 = "https://www.tp-link.com.cn/product_1728.html?v=specification"
P_5470 = "https://www.tp-link.com.cn/product_2093.html"
P_6030 = "https://www.tp-link.com.cn/product_1702.html"
P_6080 = "https://www.tp-link.com.cn/product_2012.html"
P_10280 = "https://www.tp-link.com.cn/product_2109.html"
P_5466 = "https://www.tp-link.com.cn/product_2148.html"
P_7880 = "https://www.tp-link.com.cn/product_2107.html"
P_9210 = "https://www.tp-link.com.cn/product_901.html"
P_3010 = "https://www.tp-link.com.cn/product_2025.html"
P_3020 = "https://www.tp-link.com.cn/product_2419.html"
P_6060 = "https://www.tp-link.com.cn/product_1622.html"
PDFS = {"wvr900": ("网络-普联/tp-link-wvr900l.pdf", P_900)}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792",
)
MISS = "中关村检索页标题是综合搜索，京东打开是验证页，太平洋检索没有打开这一款的参数页。"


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


def miss(standard_id, model, url, basis, brand=TP):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": TP, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis):
    return miss(standard_id, model, zol("TP-LINK " + model), basis)


def both(port, rate):
    return [("接口", "端口", port), ("无线", "无线速率", rate)]


ROWS = [
    review("NET-05824", "TL-WTR9210", P_9210,
           "普联产品页标题是 TL-WTR9210。简介写三频并发 2533Mbps，规格栏写 2.4GHz 800Mbps、5G BAND1 867Mbps、5G BAND4 867Mbps。800+867+867 是 2534，和 2533 对不上。整条待核，3个10/100/1000M LAN和1个10/100/1000M WAN没有留下。没有抄 TL-WTR9200，也没有抄旁边的型号。"),
    exact("NET-05825", "TL-WTR9300", P_9300,
          "3个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 600Mbps，5GHz BAND1 1300Mbps，5GHz BAND4 1300Mbps",
          "普联产品页标题是 TL-WTR9300。以太网端口是3个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN。无线 3200Mbps 由 2.4GHz 600Mbps、5GHz BAND1 1300Mbps、5GHz BAND4 1300Mbps 相加得到，没有写成网口。12V/4A是适配器，没有当成整机功耗。没有抄 TL-WTR9200 或 TL-WTR9210。机架高度仍是4。",
          both("3个10/100/1000M LAN口，1个10/100/1000M WAN口", "2.4GHz 600Mbps，5GHz BAND1 1300Mbps，5GHz BAND4 1300Mbps")),
    gone("NET-05826", "TL-WTR9400", "没有标题正好是 TL-WTR9400 的端口列。没有抄 TL-WTR9300 或 TL-WTR9500。机架高度仍是3。" + MISS),
    exact("NET-05827", "TL-WTR9500", P_9500,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口，1个USB 3.0口，1个USB 2.0口；2.4GHz 1000Mbps，5GHz BAND1 2167Mbps，5GHz BAND4 2167Mbps",
          "普联产品页标题是 TL-WTR9500。以太网端口是4个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN，另有1个USB 3.0和1个USB 2.0。无线 5334Mbps 由 2.4GHz 1000Mbps、5GHz BAND1 2167Mbps、5GHz BAND4 2167Mbps 相加得到，没有写成网口。没有抄 TL-WTR9520。毫米不是机箱高度。",
          both("4个10/100/1000M LAN口，1个10/100/1000M WAN口，1个USB 3.0口，1个USB 2.0口", "2.4GHz 1000Mbps，5GHz BAND1 2167Mbps，5GHz BAND4 2167Mbps")),
    miss("NET-05828", "TL-WTR9520", P_9520,
         "产品页标题是 TL-WTR9520 AC5400，不是 TL-WTR9520。没有并进 AC5400，没有抄 TL-WTR9500。" + MISS),
    exact("NET-05829", "TL-WTR9520 AC5400", P_9520,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口，1个USB 3.0口，1个USB 2.0口；2.4GHz 1000Mbps，5GHz BAND1 2167Mbps，5GHz BAND4 2167Mbps",
          "普联产品页标题是 TL-WTR9520 AC5400。以太网端口是4个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN，另有1个USB 3.0和1个USB 2.0。无线 5334Mbps 由 2.4GHz 1000Mbps、5GHz BAND1 2167Mbps、5GHz BAND4 2167Mbps 相加得到，没有写成网口。12V/5A是适配器，没有当成整机功耗。没有并进不带 AC5400 的 TL-WTR9520，也没有抄 TL-WTR9500。",
          both("4个10/100/1000M LAN口，1个10/100/1000M WAN口，1个USB 3.0口，1个USB 2.0口", "2.4GHz 1000Mbps，5GHz BAND1 2167Mbps，5GHz BAND4 2167Mbps")),
    exact("NET-05830", "TL-WVR1200G", P_1200,
          "1个10/100/1000M WAN口，3个10/100/1000M WAN/LAN口，1个10/100/1000M LAN口，1个USB口；2.4GHz 300Mbps，5GHz 867Mbps",
          "普联产品页标题是 TL-WVR1200G。硬件规格是1个10/100/1000M WAN、3个10/100/1000M WAN/LAN、1个10/100/1000M LAN和1个USB。无线 2.4GHz 300Mbps、5GHz 867Mbps，没有写成网口。没有抄 TL-WVR1200L。",
          both("1个10/100/1000M WAN口，3个10/100/1000M WAN/LAN口，1个10/100/1000M LAN口，1个USB口", "2.4GHz 300Mbps，5GHz 867Mbps")),
    gone("NET-05842", "TL-WVR450A", "没有标题正好是 TL-WVR450A 的端口列。没有抄 TL-WVR450、TL-WVR450G 或 TL-WVR450L。" + MISS),
    exact("NET-05851", "TL-WVR900L", P_900,
          "1个10/100/1000M WAN口，3个10/100/1000M WAN/LAN口，1个10/100/1000M LAN口，1个USB口；2.4GHz 450Mbps，5GHz 433Mbps",
          "普联彩页标题是 TL-WVR900L。接口是1个10/100/1000M WAN、3个10/100/1000M WAN/LAN、1个10/100/1000M LAN和1个USB。无线 2.4GHz 450Mbps、5GHz 433Mbps，相加是简介里的 883Mbps，没有写成网口。100-240V是输入电压，没有当成整机功耗。208mm不是机箱高度。没有抄 TL-WVR900G 或 TL-WVR1200G。机架高度仍是4。",
          both("1个10/100/1000M WAN口，3个10/100/1000M WAN/LAN口，1个10/100/1000M LAN口，1个USB口", "2.4GHz 450Mbps，5GHz 433Mbps"),
          pdf="wvr900"),
    exact("NET-05854", "TL-XAP3007GC-PoE/DC 易展版", P_XAP,
          "1个10/100/1000M以太网口；最高2976Mbps；PoE供电最大18.5W，待机5.2W",
          "普联产品页标题是 TL-XAP3007GC-PoE/DC易展版。接口是1个10/100/1000Mbps以太网口。无线最高2976Mbps，没有写成网口。整机功耗写的是PoE供电最大18.5W、待机5.2W。12V是直流供电，没有当成整机功耗。PoE/DC和易展没有去掉，没有并进 Xap3007，也没有抄 TL-XAP1800GI-PoE 或 TL-XAP3002GI-PoE。",
          both("1个10/100/1000M以太网口", "最高2976Mbps") + [("电源", "设备功耗", "PoE供电最大18.5W，待机5.2W")]),
    exact("NET-05855", "TL-XDR1850易展版", P_1850,
          "3个10/100/1000M WAN/LAN口；2.4GHz 574Mbps，5GHz 1201Mbps",
          "普联产品页标题是 TL-XDR1850易展版。接口是3个10/100M/1000M自适应WAN/LAN口，按页面写成10/100/1000M。无线 2.4GHz 574Mbps、5GHz 1201Mbps，相加是1775Mbps，没有写成网口。95mm是外形尺寸，没有写成机箱高度。没有抄 TL-XDR1860易展版。",
          both("3个10/100/1000M WAN/LAN口", "2.4GHz 574Mbps，5GHz 1201Mbps")),
    exact("NET-05856", "TL-XDR1860易展版", P_1860,
          "4个10/100/1000M WAN/LAN口；2.4GHz 574Mbps，5GHz 1201Mbps",
          "普联产品页标题是 TL-XDR1860易展版。以太网端口是4个10/100/1000Mbps WAN/LAN口。无线 2.4GHz 574Mbps、5GHz 1201Mbps，相加是1775Mbps，没有写成网口。12V/1A是适配器，没有当成整机功耗。没有抄 TL-XDR1850易展版，也没有抄玉白。",
          both("4个10/100/1000M WAN/LAN口", "2.4GHz 574Mbps，5GHz 1201Mbps")),
    gone("NET-05857", "TL-XDR1860易展版玉白", "没有标题正好是 TL-XDR1860易展版玉白 的端口列。玉白没有并进不带玉白的那一款，也没有抄 TL-XDR1860易展版。" + MISS),
    gone("NET-05858", "TL-XDR3000易展Turbo版", "没有标题正好是 TL-XDR3000易展Turbo版 的端口列。Turbo没有去掉，没有抄 TL-XDR3010易展版。" + MISS),
    review("NET-05859", "TL-XDR3010易展版", P_3010,
           "普联产品页标题是 TL-XDR3010易展版。简介写无线速率可达3000Mbps，规格栏写最高2976Mbps（2.4GHz 574Mbps，5GHz 2402Mbps）。两个速率对不上。整条待核，4个10/100/1000M WAN/LAN口没有留下。没有抄旁边的型号。"),
    miss("NET-05860", "TL-XDR3020", P_3020,
         "产品页标题是 TL-XDR3020易展版，不是 TL-XDR3020。易展没有并进来，口数没有抄。" + MISS),
    gone("NET-05861", "TL-XDR3040易展版", "没有标题正好是 TL-XDR3040易展版 的端口列。没有抄 TL-XDR3010易展版或 TL-XDR3050易展版。" + MISS),
    gone("NET-05862", "TL-XDR3050易展版", "没有标题正好是 TL-XDR3050易展版 的端口列。展厅页标题是 TP-LINK 展厅，没有当依据。没有抄 TL-XDR3040易展版。" + MISS),
    exact("NET-05863", "TL-XDR3060易展Turbo版", P_3060,
          "4个10/100/1000M WAN/LAN口，1个2.5G SFP插槽；2.4GHz 574Mbps，5GHz 2402Mbps",
          "普联产品页标题是 TL-XDR3060易展Turbo版。以太网端口是4个10/100/1000Mbps WAN/LAN口，另有1个2.5Gbps SFP接口。SFP是插槽，没有写成固定电口。无线 2.4GHz 574Mbps、5GHz 2402Mbps，没有写成网口。12V/2A是适配器，没有当成整机功耗。没有抄 TL-XDR3066易展Turbo版或 TL-XDR3068易展Turbo版。",
          both("4个10/100/1000M WAN/LAN口，1个2.5G SFP插槽", "2.4GHz 574Mbps，5GHz 2402Mbps")),
    gone("NET-05864", "TL-XDR3066易展Turbo版", "没有标题正好是 TL-XDR3066易展Turbo版 的端口列。没有抄 TL-XDR3060易展Turbo版。" + MISS),
    gone("NET-05865", "TL-XDR3068易展Turbo版", "没有标题正好是 TL-XDR3068易展Turbo版 的端口列。没有抄 TL-XDR3060易展Turbo版。" + MISS),
    gone("NET-05867", "TL-XDR3250易展版", "没有标题正好是 TL-XDR3250易展版 的端口列。没有抄 TL-XDR3230易展版。" + MISS),
    gone("NET-05868", "TL-XDR5400易展Turbo版", "没有标题正好是 TL-XDR5400易展Turbo版 的端口列。没有抄 TL-XDR5430易展版。机架高度仍是2。" + MISS),
    exact("NET-05869", "TL-XDR5430易展版", P_5430,
          "4个10/100/1000M WAN/LAN口；2.4GHz 574Mbps，5GHz 4804Mbps",
          "普联产品页标题是 TL-XDR5430易展版。以太网端口是4个10/100/1000Mbps WAN/LAN口。无线 2.4GHz 574Mbps、5GHz 4804Mbps，相加是5378Mbps，没有写成网口。没有抄 TL-XDR5400易展Turbo版或 TL-XDR5470易展Turbo版。",
          both("4个10/100/1000M WAN/LAN口", "2.4GHz 574Mbps，5GHz 4804Mbps")),
    gone("NET-05870", "TL-XDR5450易展 Turbo版", "没有标题正好是 TL-XDR5450易展 Turbo版 的端口列。中间的空格没有去掉，没有并进没有空格的型号，也没有抄 TL-XDR5430易展版。" + MISS),
    exact("NET-05871", "TL-XDR5470易展Turbo版", P_5470,
          "3个10/100/1000M WAN/LAN口，1个2.5G以太网口；2.4GHz 574Mbps，5GHz 4804Mbps",
          "普联产品页标题是 TL-XDR5470易展Turbo版。以太网端口是3个10/100/1000Mbps WAN/LAN口和1个2.5GE网口。无线 2.4GHz 574Mbps、5GHz 4804Mbps，相加是5378Mbps，没有写成网口。12V/2.5A是适配器，没有当成整机功耗。没有抄 TL-XDR5430易展版或 TL-XDR5480易展Turbo版。",
          both("3个10/100/1000M WAN/LAN口，1个2.5G以太网口", "2.4GHz 574Mbps，5GHz 4804Mbps")),
    gone("NET-05872", "TL-XDR5480易展Turbo版", "没有标题正好是 TL-XDR5480易展Turbo版 的端口列。没有抄 TL-XDR5470易展Turbo版。" + MISS),
    exact("NET-05873", "TL-XDR6030易展版", P_6030,
          "4个10/100/1000M WAN/LAN口；2.4GHz 1148Mbps，5GHz 4804Mbps",
          "普联产品页标题是 TL-XDR6030易展版。以太网端口是4个10/100/1000Mbps WAN/LAN口。无线 2.4GHz 1148Mbps、5GHz 4804Mbps，相加是5952Mbps，没有写成网口。12V/2.5A是适配器，没有当成整机功耗。没有抄 TL-XDR6070易展Turbo版，也没有抄不带 TL- 的 XDR6060易展Turbo版。",
          both("4个10/100/1000M WAN/LAN口", "2.4GHz 1148Mbps，5GHz 4804Mbps")),
    gone("NET-05874", "TL-XDR6070易展Turbo版", "没有标题正好是 TL-XDR6070易展Turbo版 的端口列。没有抄 TL-XDR6030易展版或 TL-XDR6080易展Turbo版。" + MISS),
    exact("NET-05875", "TL-XDR6080易展Turbo版", P_6080,
          "4个10/100/1000M WAN/LAN口，1个2.5G SFP插槽；2.4GHz 1148Mbps，5GHz 4804Mbps",
          "普联产品页标题是 TL-XDR6080易展Turbo版。以太网端口是4个10/100/1000Mbps WAN/LAN口和1个2.5G SFP口。SFP是插槽，没有写成固定电口。无线 2.4GHz 1148Mbps、5GHz 4804Mbps，相加是5952Mbps，没有写成网口。没有抄 TL-XDR6030易展版或 TL-XDR6088易展Turbo版。",
          both("4个10/100/1000M WAN/LAN口，1个2.5G SFP插槽", "2.4GHz 1148Mbps，5GHz 4804Mbps")),
    gone("NET-05876", "TL-XDR6088易展Turbo版", "没有标题正好是 TL-XDR6088易展Turbo版 的端口列。没有抄 TL-XDR6080易展Turbo版。" + MISS),
    exact("NET-05877", "TL-XTR10280易展Turbo版", P_10280,
          "4个10/100/1000M WAN/LAN口，1个2.5G SFP插槽；2.4GHz 574Mbps，5GHz 4804Mbps，5GHz 4804Mbps",
          "普联产品页标题是 TL-XTR10280易展Turbo版。以太网端口是4个10/100/1000Mbps WAN/LAN口和1个2.5G SFP口。SFP是插槽，没有写成固定电口。无线 2.4GHz 574Mbps、5G1 4804Mbps、5G2 4804Mbps，相加是10182Mbps，没有写成网口，也没有从型号数字猜口数。没有抄 TL-XTR10890易展Turbo版或 TL-XTR11060易展Turbo版。",
          both("4个10/100/1000M WAN/LAN口，1个2.5G SFP插槽", "2.4GHz 574Mbps，5GHz 4804Mbps，5GHz 4804Mbps")),
    gone("NET-05878", "TL-XTR10890易展Turbo版", "没有标题正好是 TL-XTR10890易展Turbo版 的端口列。没有抄 TL-XTR10280易展Turbo版，也没有从型号数字猜口数。" + MISS),
    gone("NET-05879", "TL-XTR11060易展Turbo版", "没有标题正好是 TL-XTR11060易展Turbo版 的端口列。没有抄 TL-XTR10280易展Turbo版，也没有从型号数字猜口数。" + MISS),
    gone("NET-05880", "TL-XTR5460易展 Turbo版", "没有标题正好是 TL-XTR5460易展 Turbo版 的端口列。中间的空格没有去掉，没有并进 TL-XTR5466易展Turbo版。" + MISS),
    exact("NET-05881", "TL-XTR5466易展Turbo版", P_5466,
          "3个10/100/1000M WAN/LAN口，1个2.5G SFP插槽；2.4GHz 574Mbps，5GHz 2402Mbps，5GHz 2402Mbps",
          "普联产品页标题是 TL-XTR5466易展Turbo版。以太网端口是3个10/100/1000Mbps WAN/LAN口和1个2.5Gbps SFP接口。SFP是插槽，没有写成固定电口。无线 2.4GHz 574Mbps、5G1 2402Mbps、5G2 2402Mbps，相加是5378Mbps，没有写成网口。没有抄带空格的 TL-XTR5460易展 Turbo版。",
          both("3个10/100/1000M WAN/LAN口，1个2.5G SFP插槽", "2.4GHz 574Mbps，5GHz 2402Mbps，5GHz 2402Mbps")),
    gone("NET-05882", "TL-XTR6690易展Turbo版", "没有标题正好是 TL-XTR6690易展Turbo版 的端口列。没有抄旁边的型号，也没有从型号数字猜口数。" + MISS),
    exact("NET-05883", "TL-XTR7880易展Turbo版", P_7880,
          "4个10/100/1000M WAN/LAN口，1个2.5G SFP插槽；2.4GHz 574Mbps，5GHz 4804Mbps，5GHz 2402Mbps",
          "普联产品页标题是 TL-XTR7880易展Turbo版。以太网端口是4个10/100/1000Mbps WAN/LAN口和1个2.5G SFP口。SFP是插槽，没有写成固定电口。无线 2.4GHz 574Mbps、5G1 4804Mbps、5G2 2402Mbps，相加是7780Mbps，没有写成网口。没有抄 TL-XTR7890易展Turbo版。",
          both("4个10/100/1000M WAN/LAN口，1个2.5G SFP插槽", "2.4GHz 574Mbps，5GHz 4804Mbps，5GHz 2402Mbps")),
    gone("NET-05884", "TL-XTR7890易展Turbo版", "没有标题正好是 TL-XTR7890易展Turbo版 的端口列。没有抄 TL-XTR7880易展Turbo版。" + MISS),
    gone("NET-05887", "WA200 2.0", "没有标题正好是 WA200 2.0 的端口列。2.0没有去掉，没有并进 WA200+。" + MISS),
    gone("NET-05888", "WA200+", "没有标题正好是 WA200+ 的端口列。加号没有去掉，没有并进 WA200 2.0。" + MISS),
    gone("NET-05890", "X12子母路由", "没有标题正好是 X12子母路由 的端口列。没有从套装里拆出子机口数。" + MISS),
    gone("NET-05891", "X43套装", "没有标题正好是 X43套装 的端口列。没有从套装里拆出子机口数。" + MISS),
    gone("NET-05892", "Xap3007", "没有标题正好是 Xap3007 的端口列。没有 TL- 前缀，没有并进 TL-XAP3007GC-PoE/DC 易展版。" + MISS),
    miss("NET-05893", "XDR6060易展Turbo版", P_6060,
         "产品页标题是 TL-XDR6060 易展 Turbo版，带 TL- 前缀，易展和 Turbo 中间还有空格，不是 XDR6060易展Turbo版。没有并进带 TL- 的型号，口数没有抄。" + MISS),
    miss("NET-05894", "SecAC6000-128", zol("SecAC6000-128"), "没有标题正好是 SecAC6000-128 的端口列。型号里的128没有写成口数、用户数或交换容量。没有抄 SecAC6000-256。" + MISS, VENUS),
    miss("NET-05895", "SecAC6000-1K", zol("SecAC6000-1K"), "没有标题正好是 SecAC6000-1K 的端口列。型号里的1K没有写成口数、用户数或交换容量。没有抄 SecAC6000-128。" + MISS, VENUS),
    miss("NET-05896", "SecAC6000-256", zol("SecAC6000-256"), "没有标题正好是 SecAC6000-256 的端口列。型号里的256没有写成口数、用户数或交换容量。" + MISS, VENUS),
    miss("NET-05897", "SecAC6000-4K", zol("SecAC6000-4K"), "没有标题正好是 SecAC6000-4K 的端口列。型号里的4K没有写成口数、用户数或交换容量。" + MISS, VENUS),
    miss("NET-05898", "SecAC6000-512", zol("SecAC6000-512"), "没有标题正好是 SecAC6000-512 的端口列。型号里的512没有写成口数、用户数或交换容量。" + MISS, VENUS),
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
    if counts != {"完全匹配": 16, "仍未找到": 32, "待核": 2}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46923:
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
    if len(new_ids) != 16 or new_ids[0] <= 46923 or new_ids != list(range(new_ids[0], new_ids[0] + 16)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46923:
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
    if detail.cell(4168, 2).value != "NET-05823" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4081, 2).value != "NET-05734" or detail.cell(4081, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(248, 2).value != "NET-05792" or pending.max_row != 248 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8396:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    held_wdr = [detail.cell(4081, col).value for col in range(1, 17)]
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
    if [detail.cell(4081, col).value for col in range(1, 17)] != held_wdr:
        raise SystemExit("待核行被改")
    if detail.cell(4168, 2).value != "NET-05823" or detail.cell(START, 2).value != "NET-05824" or detail.cell(4218, 2).value != "NET-05898":
        raise SystemExit("追加不对")
    if detail.cell(4219, 2).value or pending.max_row != 250 or pending.cell(248, 2).value != "NET-05792" or pending.cell(249, 2).value != "NET-05824" or pending.cell(250, 2).value != "NET-05859" or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8429:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4218"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 16，系列级参数 0，三方 0，仍未找到 32，待核 2，并入别名 0。口数按各自标题写入。TL-WTR9210 和 TL-XDR3010易展版同一页速率对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 16, 0, 0, 32, 2, 0)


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

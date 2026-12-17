"""追加这 50 条。已写入的规格、46578 和待核行不改。"""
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
BATCH = "网络规格补采20261217-b81"
START = 3919
TP = "普联/TP-LINK"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46790))
GAPS = list(range(46555, 46572)) + [46578]
P_ER2220 = "https://www.tp-link.com.cn/product_1664.html?v=specification"
P_ER6210 = "https://www.tp-link.com.cn/product_882.html?v=specification"
P_ER8820 = "https://www.tp-link.com.cn/product_1111.html?v=specification"
P_FC = "https://www.tp-link.com.cn/product_785.html?v=specification"
P_H18 = "https://service.tp-link.com.cn/download/20154/TL-H18R%20V2.0%E3%80%81TL-H18E%20V2.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%972.0.1.pdf"
P_H28 = "https://service.tp-link.com.cn/download/201511/TL-H28RD%20V1.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%971.0.0.pdf"
P_H29 = "https://service.tp-link.com.cn/download/20159/TL-H29R%20V1.0%E3%80%81TL-H29E%20V1.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%971.1.0.pdf"
P_H39RD = "https://www.tp-link.com.cn/product_448.html"
P_H39RT = "https://www.tp-link.com.cn/product_431.html"
P_HYFI = "https://service.tp-link.com.cn/detail_article_3757.html"
P_H69RD = "https://www.tp-link.com.cn/product_434.html"
P_H69RT = "https://www.tp-link.com.cn/product_452.html"
P_MR11 = "https://service.tp-link.com.cn/download/20145/TL-MR11U%20V2.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%972.1.1.pdf"
P_MR12 = "https://www.tp-link.com.cn/product_288.html"
P_MR13 = "https://www.tp-link.com.cn/product_portable_306.html"
P_RUSER = "https://service.tp-link.com.cn/download/20158/TL-R473%20V3.0%E3%80%81TL-R483%20V3.0%E3%80%81TL-R478%20V4.0%E3%80%81TL-R478+%20V5.0%E3%80%81TL-R4148%20V4.0%E3%80%81TL-R4238%20V4.0%E3%80%81TL-R478G+%20V1.0%E7%94%A8%E6%88%B7%E6%89%8B%E5%86%8C6.2.0.pdf"
P_RINST = "https://service.tp-link.com.cn/download/20177/TL-R4238%20V5.0%E3%80%81TL-R478G+%20V2.0%E3%80%81TL-R483G%20V1.0%E3%80%81TL-R4239G%20V1.0%E3%80%81TL-R4299G%20V2.0%E5%AE%89%E8%A3%85%E6%89%8B%E5%86%8C8.0.0.pdf"
P_R470 = "https://www.tp-link.com.cn/product_878.html?v=specification"
P_R473G = "https://www.tp-link.com.cn/product_752.html?v=specification"
P_R473GP = "https://www.tp-link.com.cn/product_796.html?v=specification"
P_R473P = "https://service.tp-link.com.cn/download/201812/TL-R473P-AC%20V1.0%E5%AE%89%E8%A3%85%E6%89%8B%E5%86%8C%203.0.3.pdf"
P_R479G = "https://service.tp-link.com.cn/download/pdf/1002.pdf"
P_R479GP = "https://www.tp-link.com.cn/product_877.html?v=specification"
P_S7803 = "https://www.tp-link.com.cn/product_1240.html?v=specification"
P_SF1005P = "https://www.tp-link.com.cn/product_59.html?v=specification"
P_SF1005D = "https://www.tp-link.com.cn/product_454.html?v=specification"
P_SFIND = "https://www.tp-link.com.cn/product_1284.html?v=specification"
P_SF1008P = "https://www.tp-link.com.cn/product_60.html?v=specification"
P_HDAP = "https://detail.zol.com.cn/wireless_adapter/index1150992.shtml"
P_MR10 = "https://detail.zol.com.cn/wireless_router/index346440.shtml"
P_MR3420 = "https://detail.zol.com.cn/wireless_router/index233803.shtml"
P_R4149 = "https://detail.zol.com.cn/router/index1183522.shtml"
P_R478G = "https://detail.zol.com.cn/router/index1211600.shtml"
P_R6812 = "https://detail.zol.com.cn/router/index1385211.shtml"
P_SFSP = "https://detail.zol.com.cn/switches/index1161848.shtml"
PDFS = {
    "h18": ("网络-普联/tp-link-h18r-h18e.pdf", P_H18),
    "h28": ("网络-普联/tp-link-h28rd.pdf", P_H28),
    "h29": ("网络-普联/tp-link-h29r-h29e.pdf", P_H29),
    "mr11": ("网络-普联/tp-link-mr11u.pdf", P_MR11),
    "ruser": ("网络-普联/tp-link-r478-user-manual.pdf", P_RUSER),
    "rinst": ("网络-普联/tp-link-enterprise-vpn-install.pdf", P_RINST),
    "r473p": ("网络-普联/tp-link-r473p-ac-install.pdf", P_R473P),
    "r479g": ("网络-普联/tp-link-r479g-plus.pdf", P_R479G),
}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354",
)


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": TP, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": "普联", "site": "普联",
    }


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": TP, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": TP, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": TP, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


ROWS = [
    exact("NET-05417", "TL-ER2220G", P_ER2220,
          "1个100/1000M SFP WAN/LAN口，4个10/100/1000M RJ45 WAN/LAN口，1个10/100/1000M RJ45 LAN口",
          "普联规格页标题是 TL-ER2220G。端口栏是1个100/1000M SFP、4个10/100/1000M RJ45 WAN/LAN和1个10/100/1000M RJ45 LAN。SFP没有加成10/100/1000。100-240V是输入电压，没有当成整机功耗。V1安装手册口数不同，没有抄。没有抄 TL-ER3220G、TL-ER6120G、TL-ER6220G。",
          [("接口", "端口", "1个100/1000M SFP WAN/LAN口，4个10/100/1000M RJ45 WAN/LAN口，1个10/100/1000M RJ45 LAN口")]),
    exact("NET-05424", "TL-ER6210G", P_ER6210,
          "1个10/100/1000M WAN口，4个10/100/1000M LAN口，1个Console口",
          "普联规格页标题是 TL-ER6210G。端口栏是1个10/100/1000M RJ45 WAN、4个10/100/1000M RJ45 LAN和1个Console。简介的5个千兆口、1WAN加4LAN与这一栏一致。没有抄 TL-ER6110G。",
          [("接口", "端口", "1个10/100/1000M RJ45 WAN口，4个10/100/1000M RJ45 LAN口，1个Console口")]),
    exact("NET-05428", "TL-ER8820T", P_ER8820,
          "2个10G SFP+口，8个10/100/1000M RJ45口，1个Console口",
          "普联规格页标题是 TL-ER8820T。端口栏是2个10G SFP+、8个10/100/1000M RJ45和1个Console。44mm不是U。100-240V是输入电压，没有当成整机功耗。没有抄 TL-ER7520G的5个千兆口。",
          [("接口", "端口", "2个10G SFP+口，8个10/100/1000M RJ45口，1个Console口")]),
    exact("NET-05429", "TL-FC311A-3", P_FC,
          "1个1.25Gbps SC光口，1个100/1000M RJ45口",
          "普联规格页标题是 TL-FC311A-3。接口栏是1个1.25Gbps SC和1个100Mbps/1000Mbps自适应RJ45。电口按100/1000写，没有加成10/100/1000。5VDC/0.4A是电源输入，没有当成整机功耗。没有从311猜口数。",
          [("接口", "端口", "1个1.25Gbps SC光口，1个100/1000M RJ45口")]),
    miss("NET-05430", "TL-FWR1100", zol("TP-LINK TL-FWR1100"),
         "没有标题正好是 TL-FWR1100 的端口列。打开到的是 TL-WDR1100，没有抄。没有从1100猜速率或口数。"),
    exact("NET-05431", "TL-H18R&TL-H18E", P_H18,
          "TL-H18R：1个10/100M WAN口，1个10/100M LAN口；TL-H18E：1个10/100M LAN口；无线150Mbps；电力线200Mbps",
          "普联手册标题是 TL-H18R / TL-H18E。附录里 TL-H18R 是1个10/100M WAN加1个10/100M LAN，TL-H18E 是1个10/100M LAN。无线150Mbps，电力线200Mbps。100-240V是工作电压，没有当成整机功耗。这一条没有拆开，也没有抄 H29。",
          [("接口", "端口", "TL-H18R：1个10/100M WAN口，1个10/100M LAN口；TL-H18E：1个10/100M LAN口"),
           ("无线", "无线速率", "150Mbps"),
           ("电力线", "电力线速率", "200Mbps")],
          pdf="h18"),
    exact("NET-05432", "TL-H28RD", P_H28,
          "1个10/100M WAN口，2个10/100M LAN口；无线300Mbps；电力线200Mbps",
          "普联手册标题是 TL-H28RD。附录接口是2个10/100M LAN和1个10/100M WAN，无线300Mbps，电力线200Mbps。100-240V是工作电压，没有当成整机功耗。没有抄其他 H 系列。",
          [("接口", "端口", "1个10/100M WAN口，2个10/100M LAN口"),
           ("无线", "无线速率", "300Mbps"),
           ("电力线", "电力线速率", "200Mbps")],
          pdf="h28"),
    exact("NET-05433", "TL-H29R&TL-H29E", P_H29,
          "TL-H29R：1个10/100M WAN口，1个10/100M LAN口；TL-H29E：1个10/100M LAN口；无线300Mbps；电力线500Mbps",
          "普联手册标题是 TL-H29R/TL-H29E。TL-H29R 写了1个10/100M WAN和1个10/100M LAN，TL-H29E 写了1个10/100M LAN。两边无线都是300Mbps，电力线500Mbps。100-240V是工作电压，没有当成整机功耗。没有和 H18 或 H29RA 互抄。",
          [("接口", "端口", "TL-H29R：1个10/100M WAN口，1个10/100M LAN口；TL-H29E：1个10/100M LAN口"),
           ("无线", "无线速率", "300Mbps"),
           ("电力线", "电力线速率", "500Mbps")],
          pdf="h29"),
    miss("NET-05434", "TL-H29RA&TL-H29EA", zol("TP-LINK TL-H29RA TL-H29EA"),
         "没有标题正好是 TL-H29RA&TL-H29EA 的端口列。设置文章只点了型号名，没有端口表。没有抄 TL-H29R&TL-H29E。A后缀没有并。"),
    exact("NET-05435", "TL-H39RD", P_H39RD,
          "1个10/100M WAN口，2个10/100M LAN口；无线450Mbps；电力线500Mbps",
          "普联产品页标题是 TL-H39RD。接口是1个10/100M WAN和2个10/100M LAN，无线450Mbps，电力线500Mbps。没有抄 TL-H39RT。",
          [("接口", "端口", "1个10/100M WAN口，2个10/100M LAN口"),
           ("无线", "无线速率", "450Mbps"),
           ("电力线", "电力线速率", "500Mbps")]),
    exact("NET-05436", "TL-H39RT", P_H39RT,
          "1个10/100M WAN口，2个10/100M LAN口；无线450Mbps；电力线500Mbps",
          "普联产品页标题是 TL-H39RT。接口是1个10/100M WAN和2个10/100M LAN，无线450Mbps，电力线500Mbps。这一页自己的数字，不是从 TL-H39RD 抄来的。RD和RT没有并。",
          [("接口", "端口", "1个10/100M WAN口，2个10/100M LAN口"),
           ("无线", "无线速率", "450Mbps"),
           ("电力线", "电力线速率", "500Mbps")]),
    exact("NET-05437", "TL-H610RD", P_HYFI,
          "电力线1200Mbps；无线450Mbps+433Mbps；LAN/WAN口千兆",
          "普联组网文章这一行的标题是 TL-H610RD。电力线1200Mbps，无线450Mbps加433Mbps，并写了LAN/WAN口千兆。这一行没有口数，没有猜口数。没有抄 TL-H99RD。",
          [("电力线", "电力线速率", "1200Mbps"),
           ("无线", "无线速率", "450Mbps+433Mbps，2.4G/5G双频并发"),
           ("接口", "网口速率", "LAN/WAN口千兆")]),
    exact("NET-05438", "TL-H69RD", P_H69RD,
          "1个10/100M WAN口，2个10/100M LAN口；2.4GHz 450Mbps，5GHz 433Mbps；电力线500Mbps",
          "普联产品页标题是 TL-H69RD。接口是1个10/100M WAN和2个10/100M LAN。原摘要的协议和这一页的协议标准一致，端口按这一页的接口栏写入。无线是2.4GHz 450Mbps和5GHz 433Mbps，没有写成网口。没有抄 TL-H69RT。",
          [("接口", "端口", "1个10/100M WAN口，2个10/100M LAN口"),
           ("无线", "无线速率", "2.4GHz 450Mbps，5GHz 433Mbps"),
           ("电力线", "电力线速率", "500Mbps")]),
    exact("NET-05439", "TL-H69RT", P_H69RT,
          "1个10/100M WAN口，2个10/100M LAN口；2.4GHz 450Mbps，5GHz 433Mbps；电力线500Mbps",
          "普联产品页标题是 TL-H69RT。接口是1个10/100M WAN和2个10/100M LAN。原摘要的 Homeplug AV 和 IEEE 协议与这一页的协议标准一致，端口按这一页自己的接口栏写入。无线没有写成网口。没有和 TL-H69RD 并。",
          [("接口", "端口", "1个10/100M WAN口，2个10/100M LAN口"),
           ("无线", "无线速率", "2.4GHz 450Mbps，5GHz 433Mbps"),
           ("电力线", "电力线速率", "500Mbps")]),
    exact("NET-05440", "TL-H99RD", P_HYFI,
          "电力线600Mbps；无线450Mbps+1300Mbps",
          "普联组网文章这一行的标题是 TL-H99RD。电力线600Mbps，无线450Mbps加1300Mbps，2.4G/5G双频并发。这一行没有口数，没有猜口数，也没有抄 TL-H610RD 的千兆口。",
          [("电力线", "电力线速率", "600Mbps"),
           ("无线", "无线速率", "450Mbps+1300Mbps，2.4G/5G双频并发")]),
    third("NET-05441", "TL-HDAP1800C-PoE", P_HDAP,
          "1个10/100/1000M RJ45口；无线1766Mbps",
          "官网方案表没有这一款的端口列。中关村标题是 TP-LINK TL-HDAP1800C-PoE。网络接口是1个10/100/1000M RJ45，最高传输速率1766Mbps，按无线写入，没有写成网口，也没有从1800猜速率。电源功率11.93W没有当成整机功耗。没有抄 TL-AP902C-PoE 或 TL-AP1200C-PoE。",
          [("接口", "端口", "1个10/100/1000M RJ45口（LAN1/PoE）"),
           ("无线", "无线速率", "1766Mbps")]),
    third("NET-05442", "TL-MR10U", P_MR10,
          "1个10/100M LAN/WAN口，1个USB 2.0；无线150Mbps",
          "中关村标题是 TP-LINK TL-MR10U。网络接口是1个10/100Mbps LAN/WAN复用口，USB接口是1个USB 2.0，最高传输速率150Mbps。没有加成10/100/1000，也没有抄 TL-MR11U、TL-MR12U、TL-MR13U。",
          [("接口", "端口", "1个10/100M LAN/WAN口，1个USB 2.0"),
           ("无线", "无线速率", "150Mbps")]),
    exact("NET-05443", "TL-MR11U", P_MR11,
          "1个10/100M LAN/WAN口；无线150Mbps",
          "普联手册标题是 TL-MR11U。特性写了1个10/100M自适应LAN/WAN口，无线最高150Mbps。Micro USB是受电口，没有写成网口，也没有写成整机功耗。没有抄 TL-MR10U 或 TL-MR12U。",
          [("接口", "端口", "1个10/100M LAN/WAN口"),
           ("无线", "无线速率", "150Mbps")],
          pdf="mr11"),
    exact("NET-05444", "TL-MR12U", P_MR12,
          "1个10/100M LAN/WAN口；无线150Mbps",
          "普联产品页标题是 TL-MR12U。接口是1个10/100M LAN/WAN口。USB 2.0和Micro USB在页面里是充电接口，没有写成网口。无线150Mbps没有写成网口。没有抄 TL-MR11U 或 TL-MR13U。",
          [("接口", "端口", "1个10/100M LAN/WAN口"),
           ("无线", "无线速率", "150Mbps")]),
    exact("NET-05445", "TL-MR13U", P_MR13,
          "1个10/100M LAN/WAN口；无线150Mbps",
          "普联产品页标题是 TL-MR13U。接口是1个10/100M LAN/WAN口。USB 2.0是3G上网卡或充电口，充电USB和Micro USB是供电口，都没有写成网口，也没有写成整机功耗。无线150Mbps没有写成网口。",
          [("接口", "端口", "1个10/100M LAN/WAN口"),
           ("无线", "无线速率", "150Mbps")]),
    miss("NET-05446", "TL-MR22U", zol("TP-LINK TL-MR22U"),
         "没有标题正好是 TL-MR22U 的端口列。没有从22猜口数，也没有抄其他 MR 型号。"),
    third("NET-05447", "TL-MR3420", P_MR3420,
          "1个10/100M WAN口；无线300Mbps",
          "中关村标题是 TP-LINK TL-MR3420。网络接口只写了1个10/100Mbps WAN口，没有LAN口数，没有从型号猜。最高传输速率和2.4GHz传输速率都是300Mbps，没有写成网口。20dBm是无线功率，没有当成整机功耗。",
          [("接口", "端口", "1个10/100M WAN口"),
           ("无线", "无线速率", "300Mbps")]),
    miss("NET-05448", "TL-R4000+", zol("TP-LINK TL-R4000+"),
         "没有标题正好是 TL-R4000+ 的端口列。没有并进还没有规格的 TL-R4000。加号没有去掉。"),
    exact("NET-05449", "TL-R4148", P_RUSER,
          "1个10/100M WAN口，4个10/100M LAN口，1个Console口",
          "普联用户手册前面板这一节的标题是 TL-R4148/TL-R4238，写了5个10/100Mbps接口和1个Console。安装手册附录列标题是 TL-R4148，WAN是1FE、LAN是4FE。两处一致。没有抄 TL-R4238 的WAN/LAN口，也没有抄带G的型号。",
          [("接口", "端口", "1个10/100M WAN口，4个10/100M LAN口，1个Console口")],
          pdf="ruser"),
    third("NET-05450", "TL-R4149G", P_R4149,
          "1个10/100/1000M WAN口，4个10/100/1000M LAN口",
          "中关村标题是 TP-LINK TL-R4149G。广域网接口是1个10/100/1000M RJ45 WAN，局域网接口是4个10/100/1000M RJ45 LAN，传输速率栏也是10/100/1000Mbps。没有并进不带G的型号，也没有抄 TL-R4148。",
          [("接口", "端口", "1个10/100/1000M RJ45 WAN口，4个10/100/1000M RJ45 LAN口")]),
    exact("NET-05451", "TL-R4239G", P_RINST,
          "1个千兆WAN口，3个千兆WAN/LAN口，1个千兆LAN口",
          "普联安装手册附录这一列的标题是 TL-R4239G。WAN 1GE、WAN/LAN 3GE、LAN 1GE。说明里GE是千兆以太网，没有加成10/100/1000。没有抄 TL-R4299G 的5个LAN，也没有抄不带G的型号。",
          [("接口", "端口", "1个千兆WAN口，3个千兆WAN/LAN口，1个千兆LAN口")],
          pdf="rinst"),
    exact("NET-05452", "TL-R4299G", P_RINST,
          "1个千兆WAN口，3个千兆WAN/LAN口，5个千兆LAN口",
          "普联安装手册附录这一列的标题是 TL-R4299G。WAN 1GE、WAN/LAN 3GE、LAN 5GE。GE按千兆写，没有加成10/100/1000。没有抄 TL-R4239G 的1个LAN。",
          [("接口", "端口", "1个千兆WAN口，3个千兆WAN/LAN口，5个千兆LAN口")],
          pdf="rinst"),
    exact("NET-05454", "TL-R470P-AC", P_R470,
          "1个10/100M WAN口，4个10/100M LAN口；PoE单口最大30W，整机输出57W",
          "普联规格页标题是 TL-R470P-AC。端口栏是1个10/100M WAN和4个10/100M LAN。PoE性能单独写了802.3af/at、单口最大30W、整机最大输出57W，按PoE输出写入，没有写成整机功耗。53.5V是适配器输出，没有当成整机功耗。没有抄 TL-R470GP-AC。",
          [("接口", "端口", "1个10/100M WAN口，4个10/100M LAN口"),
           ("电源", "PoE输出", "802.3af/at，单口最大30W，整机最大输出57W")]),
    exact("NET-05456", "TL-R473G", P_R473G,
          "1个10/100/1000M WAN口，4个10/100/1000M LAN口",
          "普联规格页标题是 TL-R473G。端口栏是1个10/100/1000M RJ45 WAN和4个10/100/1000M RJ45 LAN。简介的5个千兆口、1WAN加4LAN与这一栏一致。没有抄 TL-R473、TL-R473GP-AC 或 TL-R473P-AC。",
          [("接口", "端口", "1个10/100/1000M RJ45 WAN口，4个10/100/1000M RJ45 LAN口")]),
    exact("NET-05457", "TL-R473GP-AC", P_R473GP,
          "1个10/100/1000M WAN口，4个10/100/1000M LAN口；PoE单口最大30W，整机输出57W",
          "普联规格页标题是 TL-R473GP-AC。端口栏是1个10/100/1000M WAN和4个10/100/1000M LAN，LAN支持PoE。PoE性能单独写了单口最大30W和整机最大输出57W，没有写成整机功耗。220V是输入电压。没有抄 TL-R473 或 TL-R473P-AC。",
          [("接口", "端口", "1个10/100/1000M RJ45 WAN口，4个10/100/1000M RJ45 LAN口（支持PoE）"),
           ("电源", "PoE输出", "802.3af/at，单口最大30W，整机最大输出57W")]),
    exact("NET-05458", "TL-R473P-AC", P_R473P,
          "1个10/100M WAN口，4个10/100M LAN口（支持PoE）",
          "普联安装手册附录这一列的标题是 TL-R473P-AC。WAN 1FE、LAN 4FE且支持PoE。说明里FE是百兆以太网。PoE功率那一行格子对不齐，没有写入瓦数。没有抄 TL-R473、TL-R473G 或 TL-R473GP-AC。",
          [("接口", "端口", "1个10/100M WAN口，4个10/100M LAN口（支持PoE）")],
          pdf="r473p"),
    exact("NET-05461", "TL-R478", P_RINST,
          "1个10/100M WAN口，4个10/100M LAN口",
          "普联安装手册附录这一列的标题是 TL-R478。WAN 1FE、WAN/LAN 0、LAN 4FE。用户手册前面板标题是 TL-R478/TL-R478+，写了5个10/100Mbps，没有Console。没有抄 TL-R478+ 的3个WAN/LAN，也没有抄 TL-R478G+。",
          [("接口", "端口", "1个10/100M WAN口，4个10/100M LAN口")],
          pdf="rinst"),
    exact("NET-05462", "TL-R478+", P_RUSER,
          "1个10/100M WAN口，3个10/100M WAN/LAN口，1个10/100M LAN口",
          "普联用户手册附录这一节的标题是 TL-R478+技术规格参数。1个10/100M WAN、3个10/100M WAN/LAN、1个10/100M LAN。安装手册同一列一致。加号没有并进 TL-R478。没有抄 TL-R478G+。",
          [("接口", "端口", "1个10/100M WAN口，3个10/100M WAN/LAN口，1个10/100M LAN口")],
          pdf="ruser"),
    third("NET-05463", "TL-R478G", P_R478G,
          "1个10/100/1000M WAN口，4个10/100/1000M LAN口",
          "中关村标题是 TP-LINK TL-R478G。广域网接口栏是1个，局域网接口栏是4个，传输速率栏是10/100/1000Mbps。没有抄 TL-R478G+ 的3个WAN/LAN，也没有抄 TL-R478 的百兆口。",
          [("接口", "端口", "1个10/100/1000M WAN口，4个10/100/1000M LAN口")]),
    exact("NET-05464", "TL-R478G+", P_RUSER,
          "1个10/100/1000M WAN口，3个10/100/1000M WAN/LAN口，1个10/100/1000M LAN口",
          "普联用户手册附录这一节的标题是 TL-R478G+技术规格参数。1个10/100/1000M WAN、3个10/100/1000M WAN/LAN、1个10/100/1000M LAN。前面板同一标题写了5个10/100/1000Mbps。没有抄 TL-R478G、TL-R478 或 TL-R476G。",
          [("接口", "端口", "1个10/100/1000M WAN口，3个10/100/1000M WAN/LAN口，1个10/100/1000M LAN口")],
          pdf="ruser"),
    exact("NET-05465", "TL-R479G+", P_R479G,
          "1个10/100/1000M WAN口，3个10/100/1000M WAN/LAN口，5个10/100/1000M LAN口",
          "普联产品详介标题是 TL-R479G+。端口是1个10/100/1000M WAN、3个10/100/1000M WAN/LAN和5个10/100/1000M LAN。简介的9个千兆口与这一栏一致。44mm不是U。100-240V是输入电压，没有当成整机功耗。加号没有并。没有抄 TL-R479GP-AC。",
          [("接口", "端口", "1个10/100/1000M RJ45 WAN口，3个10/100/1000M RJ45 WAN/LAN口，5个10/100/1000M RJ45 LAN口")],
          pdf="r479g"),
    exact("NET-05466", "TL-R479GP-AC", P_R479GP,
          "1个10/100/1000M WAN口，8个10/100/1000M LAN口；PoE单口最大30W",
          "普联规格页标题是 TL-R479GP-AC。端口栏是1个10/100/1000M WAN和8个10/100/1000M LAN，LAN支持PoE。单口最大30W在规格页和简介里一致。整机输出简介写75W、规格页写77W，对不上，没有写入。没有抄 TL-R479GPE-AC 或 TL-R479P-AC。",
          [("接口", "端口", "1个10/100/1000M RJ45 WAN口，8个10/100/1000M RJ45 LAN口（支持PoE）"),
           ("电源", "PoE输出", "802.3af/at，单口最大30W")]),
    exact("NET-05469", "TL-R483", P_RINST,
          "1个10/100M WAN口，3个10/100M WAN/LAN口，1个10/100M LAN口",
          "普联安装手册附录这一列的标题是 TL-R483。WAN 1FE、WAN/LAN 3FE、LAN 1FE。没有抄 TL-R483G 的千兆口，也没有抄 TL-R473 的4个LAN。",
          [("接口", "端口", "1个10/100M WAN口，3个10/100M WAN/LAN口，1个10/100M LAN口")],
          pdf="rinst"),
    miss("NET-05472", "TL-R488T", zol("TP-LINK TL-R488T"),
         "没有标题正好是 TL-R488T 的端口列。中关村检索到的是 TL-R488，没有抄它的口数。"),
    miss("NET-05473", "TL-R498T+", zol("TP-LINK TL-R498T+"),
         "没有标题正好是 TL-R498T+ 的端口列。没有抄 TL-R488T。加号没有去掉。"),
    review("NET-05474", "TL-R6812TP-AC", P_R6812,
           "中关村标题是 TP-LINK TL-R6812TP-AC。广域网接口写1-4个，局域网接口写8-11个，指示灯又写每SFP+端口，同一页对不上，没有写入。没有从6812猜口数。"),
    exact("NET-05475", "TL-S7803", P_S7803,
          "3个业务板槽，标配2个主控板和2个电源模块；高5U",
          "普联规格页标题是 TL-S7803。这一款自己的硬件是3个业务板槽、标配2个TL-MPU500和2个TL-RPS200，外形写了高5U。业务板TL-SH8430-LPU的端口是另一行的标题，没有写成这台的固定口。100-240V是输入电压，没有当成整机功耗。已有的机架高度没有改。",
          [("扩展槽", "槽位", "3个业务板槽（业务板另购），标配2个主控板TL-MPU500，标配2个电源模块TL-RPS200"),
           ("外形", "机箱高度", "5U")]),
    exact("NET-05476", "TL-SF1005+", P_SF1005P,
          "5个10/100M RJ45口",
          "普联规格页标题是 TL-SF1005+。接口是5个10/100M自适应RJ45。5VDC/0.4A在包装里对应电源适配器，没有当成整机功耗。加号没有并进 TL-SF1005D。没有抄 TL-SF1005P。",
          [("接口", "端口", "5个10/100M RJ45口")]),
    exact("NET-05477", "TL-SF1005D", P_SF1005D,
          "5个10/100M RJ45口",
          "普联规格页标题是 TL-SF1005D。接口是5个10/100M自适应RJ45。5VDC/0.4A对应包装里的电源适配器，没有当成整机功耗。没有抄 TL-SF1005+ 或 TL-SF1005P。",
          [("接口", "端口", "5个10/100M RJ45口")]),
    miss("NET-05478", "TL-SF1005M（新外观）", zol("TP-LINK TL-SF1005M 新外观"),
         "官网打开到的是 TL-SF1005M，标题没有新外观。新外观没有并，也没有抄 TL-SF1005M 的5个口。"),
    miss("NET-05481", "TL-SF1005PE", zol("TP-LINK TL-SF1005PE"),
         "没有标题正好是 TL-SF1005PE 的规格页。速查表声明以官网规格为准，没有把速查表的口数写入。没有抄 TL-SF1005P 或 TL-SF1005SP。"),
    third("NET-05484", "TL-SF1005SP", P_SFSP,
          "5个10/100M RJ45口，其中1-4口支持PoE",
          "中关村标题是 TP-LINK TL-SF1005SP。端口数量是5个，端口描述是5个10/100M RJ45且1-4口支持PoE，两栏一致。传输速率是10/100Mbps。没有拆设备功耗和PoE瓦数，页面没有分开写。没有抄 TL-SF1005P、TL-SF1005PE 或 TL-SF1005SPE。",
          [("接口", "端口", "5个10/100M RJ45口，其中1-4口支持PoE")]),
    miss("NET-05485", "TL-SF1005SPE", zol("TP-LINK TL-SF1005SPE"),
         "没有标题正好是 TL-SF1005SPE 的端口列。中关村检索到的是 TL-SF1005SP，没有抄。"),
    exact("NET-05486", "TL-SF1005工业级", P_SFIND,
          "5个10/100M RJ45口；交换容量1Gbps；包转发率0.74Mpps；导轨/壁挂",
          "普联规格页标题是 TL-SF1005工业级。端口形态是5个10/100M RJ45。交换容量1Gbps和包转发率0.74Mpps写在规格正文里。安装方式是导轨/壁挂。9.6-60VDC是输入电压，没有当成整机功耗。工业级没有并进其他1005。没有抄 TL-SF1005P工业级。",
          [("接口", "端口", "5个10/100M RJ45口"),
           ("性能", "交换容量", "1Gbps"),
           ("性能", "包转发率", "0.74Mpps"),
           ("安装", "安装方式", "导轨/壁挂")]),
    exact("NET-05488", "TL-SF1008+", P_SF1008P,
          "8个10/100M RJ45口",
          "普联规格页标题是 TL-SF1008+。接口是8个10/100M自适应RJ45。电源规格有5V和9V两个版本，都是适配器，没有当成整机功耗。没有抄 TL-SF1008L 的8个百兆口以外的写法，也没有抄 TL-SF1008P。没有从1008猜。",
          [("接口", "端口", "8个10/100M RJ45口")]),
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
    if counts != {"完全匹配": 34, "三方": 6, "仍未找到": 9, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 70:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46789:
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
    if len(new_ids) != 40 or new_ids[0] <= 46789 or new_ids != list(range(new_ids[0], new_ids[0] + 40)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46789:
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
    if detail.cell(3918, 2).value != "NET-05411" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(242, 2).value != "NET-05354" or pending.max_row != 242 or third_sheet.max_row != 551 or alias.max_row != 40 or params.max_row != 8154:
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
    if detail.cell(3918, 2).value != "NET-05411" or detail.cell(START, 2).value != "NET-05417" or detail.cell(3968, 2).value != "NET-05488":
        raise SystemExit("追加不对")
    if detail.cell(3969, 2).value or pending.max_row != 243 or pending.cell(243, 2).value != "NET-05474" or third_sheet.max_row != 557 or alias.max_row != 40 or params.max_row != 8224:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P3968"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 34，系列级参数 0，三方 6，仍未找到 9，待核 1，并入别名 0。口数按各自标题写入。TL-R6812TP-AC 同一页对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 34, 0, 6, 9, 1, 0)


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

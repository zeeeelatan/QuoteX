"""追加这 50 条。已写入的规格、46578、46822 和待核行不改。"""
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
BATCH = "网络规格补采20261217-b82"
START = 3969
TP = "普联/TP-LINK"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822)) + list(range(46823, 46830))
GAPS = list(range(46555, 46572)) + [46578, 46822]
P_8D = "https://www.tp-link.com.cn/product_455.html?v=specification"
P_8IND = "https://www.tp-link.com.cn/product_1302.html?v=specification"
P_PF = "https://www.tp-link.com.cn/product_1211.html?v=specification"
P_PH = "https://www.tp-link.com.cn/product_884.html?v=specification"
P_PT = "https://www.tp-link.com.cn/product_518.html?v=specification"
P_16K = "https://www.tp-link.com.cn/product_1375.html?v=specification"
P_16S = "https://www.tp-link.com.cn/product_125.html?v=specification"
P_1005P = "https://www.tp-link.com.cn/product_2930.html?v=specification"
P_1005D = "https://www.tp-link.com.cn/product_425.html?v=specification"
P_1005I = "https://www.tp-link.com.cn/product_1317.html?v=specification"
P_1008P = "https://www.tp-link.com.cn/product_2931.html?v=specification"
P_1008M = "https://www.tp-link.com.cn/product_777.html?v=specification"
P_1024DT = "https://www.tp-link.com.cn/product_114.html?v=specification"
P_1210PE = "https://www.tp-link.com.cn/product_515.html?v=specification"
P_2016D = "https://www.tp-link.com.cn/product_1239.html?v=specification"
P_2048 = "https://www.tp-link.com.cn/product_1247.html?v=specification"
P_2105P = "https://www.tp-link.com.cn/product_1995.html?v=specification"
P_3226 = "https://www.tp-link.com.cn/product_549.html?v=specification"
P_5452 = "https://www.tp-link.com.cn/product_548.html?v=specification"
P_1206 = "https://www.tp-link.com.cn/product_1502.html?v=specification"
P_1226 = "https://www.tp-link.com.cn/product_765.html?v=specification"
P_SL = "https://www.tp-link.com.cn/product_516.html"
P_8S = "https://detail.zol.com.cn/switches/index310147.shtml"
P_1024E = "https://detail.zol.com.cn/pk/319090_1140706.shtml"
P_8V = "https://service.tp-link.com.cn/download/201311/TL-SF1008V%20V5.0%E7%94%A8%E6%88%B7%E6%89%8B%E5%86%8CV1.0.1.pdf"
P_2005 = "https://service.tp-link.com.cn/download/2010513164354.pdf"
P_1005U = "https://service.tp-link.com.cn/download/pdf/1418.pdf"
P_2105 = "https://service.tp-link.com.cn/download/20224/TL-SG2105%20V3.0%E5%AE%89%E8%A3%85%E6%89%8B%E5%86%8C%201.0.2.pdf"
P_WEB = "https://service.tp-link.com.cn/download/2012210102109.pdf"
P_SLWEB = "https://static.tp-link.com/resources/document/7106503155_TL-SL2210WEB.pdf"
P_3226PDF = "https://service.tp-link.com.cn/download/20232/TL-SG3218%20V4.0%E5%AE%89%E8%A3%85%E6%89%8B%E5%86%8C%201.7.0.pdf"
P_5452P = "https://service.tp-link.com.cn/download/20191/TL-SG5452P%20V1.0%E7%94%A8%E6%88%B7%E6%89%8B%E5%86%8C%201.5.0.pdf"
P_SH = "https://service.tp-link.com.cn/download/20217/TL-SH7428%20V1.0_V2.0%E7%94%A8%E6%88%B7%E6%89%8B%E5%86%8C%201.1.2.pdf"
P_SLPDF = "https://service.tp-link.com.cn/download/pdf/516.pdf"
PDFS = {
    "v8": ("网络-普联/tp-link-sf1008v.pdf", P_8V),
    "sf2005": ("网络-普联/tp-link-sf2005.pdf", P_2005),
    "u5": ("网络-普联/tp-link-sg1005u.pdf", P_1005U),
    "g2105": ("网络-普联/tp-link-sg2105-install.pdf", P_2105),
    "web": ("网络-普联/tp-link-sg22-web.pdf", P_WEB),
    "slweb": ("网络-普联/tp-link-sl2210web.pdf", P_SLWEB),
    "g3226": ("网络-普联/tp-link-sg3226-install.pdf", P_3226PDF),
    "g5452p": ("网络-普联/tp-link-sg5452p.pdf", P_5452P),
    "sh": ("网络-普联/tp-link-sh8434.pdf", P_SH),
    "sl": ("网络-普联/tp-link-sl1210pe.pdf", P_SLPDF),
}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466", "NET-05474",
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
    exact("NET-05489", "TL-SF1008D", P_8D,
          "8个10/100M RJ45口",
          "普联规格页标题是 TL-SF1008D。接口是8个10/100M自适应RJ45。5VDC/0.4A是电源规格，没有当成整机功耗。23.6mm不是U。没有抄 TL-SF1008+、TL-SF1008L、TL-SF1008P、TL-SF1008VE。没有从1008猜。",
          [("接口", "端口", "8个10/100M RJ45口")]),
    miss("NET-05491", "TL-SF1008M（塑壳）", "https://www.tp-link.com.cn/product_1478.html",
         "官网标题是 TL-SF1008M，没有塑壳。塑壳没有并，也没有抄这一页的8个口。中关村检索页标题不是这一款。"),
    third("NET-05493", "TL-SF1008S", P_8S,
          "8个10/100M RJ45口；背板带宽1.6Gbps",
          "中关村标题是 TP-LINK TL-SF1008S。端口数量是8个，端口描述是8个10/100M自适应RJ45，两栏一致。背板带宽是1.6Gbps。电源功率是暂无数据，没有写成整机功耗。没有抄 TL-SF1008+、TL-SF1008D 或 TL-SF1008工业级。",
          [("接口", "端口", "8个10/100M RJ45口"), ("性能", "背板带宽", "1.6Gbps")]),
    exact("NET-05494", "TL-SF1008V", P_8V,
          "8个10/100M RJ45口",
          "普联手册标题是 TL-SF1008V。附录技术参数是8个10/100M RJ45。220V和最大5W写在同一格电源里，没有拆成整机功耗。44mm不是U。没有抄 TL-SF1008D 或其他1008。",
          [("接口", "端口", "8个10/100M RJ45口")],
          pdf="v8"),
    exact("NET-05496", "TL-SF1008工业级", P_8IND,
          "8个10/100M RJ45口；交换容量1.6Gbps；包转发率1.1904Mpps；整机最大功率1.63W；导轨/壁挂",
          "普联规格页标题是 TL-SF1008工业级。端口形态是8个百兆RJ45，简介是8个10/100M，两边一致。交换容量1.6Gbps，包转发率1.1904Mpps，整机最大功率1.63W。9.6-60VDC是输入电压，没有当成整机功耗。没有抄 TL-SF1005工业级的5个口、1Gbps和0.74Mpps。工业级没有并。",
          [("接口", "端口", "8个10/100M RJ45口"),
           ("性能", "交换容量", "1.6Gbps"),
           ("性能", "包转发率", "1.1904Mpps"),
           ("电源", "设备功耗", "整机最大功率1.63W"),
           ("安装", "安装方式", "导轨/壁挂")]),
    exact("NET-05499", "TL-SF1009PF", P_PF,
          "8个10/100M PoE口，1个10/100M上联口；PoE整机57W、单口15.4W；整机功耗69W",
          "普联规格页这一列的标题是 TL-SF1009PF。百兆口9个，PoE口8FE，整机PoE 57W，单口15.4W，标准是802.3af。整机功耗另写69W。简介的57W和15.4W与这一列一致。53.5VDC是输入电压，没有当成整机功耗。没有抄 PH、PT、TL-SF1009P、TL-SF1009PE。",
          [("接口", "端口", "8个10/100M RJ45 PoE口，1个10/100M RJ45上联口"),
           ("电源", "PoE输出", "802.3af，整机最大57W，单口最大15.4W"),
           ("电源", "设备功耗", "整机功耗69W")]),
    exact("NET-05500", "TL-SF1009PH", P_PH,
          "8个10/100M PoE口，1个10/100M上联口；PoE整机80W、单口30W；整机功耗90W",
          "普联规格页这一列的标题是 TL-SF1009PH。百兆口9个，PoE口8FE，整机PoE 80W，单口30W，标准是802.3af/at。整机功耗另写90W。简介的80W和30W与这一列一致。220VAC是输入电压，没有当成整机功耗。没有抄 PF、PT。",
          [("接口", "端口", "8个10/100M RJ45 PoE口，1个10/100M RJ45上联口"),
           ("电源", "PoE输出", "802.3af/at，整机最大80W，单口最大30W"),
           ("电源", "设备功耗", "整机功耗90W")]),
    exact("NET-05501", "TL-SF1009PT", P_PT,
          "8个10/100M PoE口，1个10/100M上联口；PoE整机125W、单口30W；整机功耗135W",
          "普联规格页这一列的标题是 TL-SF1009PT。百兆口9个，PoE口8FE，整机PoE 125W，单口30W，标准是802.3af/at。整机功耗另写135W。简介的125W和30W与这一列一致。53.5VDC是输入电压，没有当成整机功耗。没有抄 PF、PH。",
          [("接口", "端口", "8个10/100M RJ45 PoE口，1个10/100M RJ45上联口"),
           ("电源", "PoE输出", "802.3af/at，整机最大125W，单口最大30W"),
           ("电源", "设备功耗", "整机功耗135W")]),
    exact("NET-05506", "TL-SF1016K", P_16K,
          "16个10/100M RJ45口",
          "普联规格页标题是 TL-SF1016K。简介和端口栏都是16个10/100Mbps RJ45。没有抄 TL-SF1016、TL-SF1016D、TL-SF1016L、TL-SF1016M。没有从1016猜。",
          [("接口", "端口", "16个10/100M RJ45口")]),
    exact("NET-05509", "TL-SF1016S", P_16S,
          "16个10/100M RJ45口",
          "普联规格页标题是 TL-SF1016S，不是老版。端口栏是16个10/100Mbps RJ45。100-240V是输入电源，没有当成整机功耗。44mm不是U。没有抄 TL-SF1016S（老版）。",
          [("接口", "端口", "16个10/100M RJ45口")]),
    third("NET-05513", "TL-SF1024E", P_1024E,
          "24个10/100M RJ45口；背板带宽4.8Gbps",
          "中关村对比页这一列的标题是 TP-LINK TL-SF1024E。端口描述是24个10/100M自适应RJ45，背板带宽是4.8Gbps。AC 100-240V是电源电压，没有当成整机功耗。没有抄 TL-SF1024、TL-SF1024D、TL-SF1024L、TL-SF1024S。",
          [("接口", "端口", "24个10/100M RJ45口"), ("性能", "背板带宽", "4.8Gbps")]),
    exact("NET-05519", "TL-SF2005", P_2005,
          "5个10/100M RJ45口",
          "普联安装手册标题是 TL-SF2005。前面板是5个10/100M自适应RJ45。220V是电源输入，没有当成整机功耗。44mm不是U。没有抄 TL-SG2005。",
          [("接口", "端口", "5个10/100M RJ45口")],
          pdf="sf2005"),
    miss("NET-05520", "TL-SF2016+", zol("TP-LINK TL-SF2016+"),
         "没有标题正好是 TL-SF2016+ 的端口列。加号没有并进 TL-SF1016，也没有抄16个口。"),
    miss("NET-05521", "TL-SF2109P", zol("TP-LINK TL-SF2109P"),
         "没有标题正好是 TL-SF2109P 的端口列。没有从2109猜口数，也没有把电源功率写成整机功耗。"),
    miss("NET-05522", "TL-SF2116P", zol("TP-LINK TL-SF2116P"),
         "没有标题正好是 TL-SF2116P 的端口列。没有抄 TL-SF2109P 或 TL-SF3226P。"),
    miss("NET-05523", "TL-SF3226P", zol("TP-LINK TL-SF3226P"),
         "没有标题正好是 TL-SF3226P 的端口列。没有抄 TL-SF2116P。"),
    exact("NET-05524", "TL-SG1005+", P_1005P,
          "5个10/100/1000M RJ45口",
          "普联规格页标题是 TL-SG1005+。简介和端口栏都是5个10/100/1000M RJ45。5VDC/0.4A是输入电源，没有当成整机功耗。加号没有并进 TL-SG1005D。没有抄 TL-SF1005+ 的百兆口，也没有抄 TL-SG1005M、TL-SG1005P。",
          [("接口", "端口", "5个10/100/1000M RJ45口")]),
    exact("NET-05525", "TL-SG1005D", P_1005D,
          "5个10/100/1000M RJ45口",
          "普联规格页标题是 TL-SG1005D。简介和端口栏都是5个10/100/1000M RJ45。5VDC/0.4A是输入电源，没有当成整机功耗。没有抄 TL-SG1005+。",
          [("接口", "端口", "5个10/100/1000M RJ45口")]),
    exact("NET-05530", "TL-SG1005U", P_1005U,
          "5个10/100/1000M RJ45口",
          "普联产品详介标题是 TL-SG1005U。端口栏是5个10/100/1000Mbps RJ45。5VDC/0.4A是输入电源，没有当成整机功耗。没有抄 TL-SG1005+ 或 TL-SG1005D。",
          [("接口", "端口", "5个10/100/1000M RJ45口")],
          pdf="u5"),
    exact("NET-05531", "TL-SG1005工业级", P_1005I,
          "5个10/100/1000M RJ45口；整机最大功率2.82W；导轨/壁挂",
          "普联规格页标题是 TL-SG1005工业级。简介是5个10/100/1000M，端口形态是5个千兆RJ45，两边一致。整机最大功率是2.82W。旁边电源模块表的输出功率不是这台交换机。9.6-60VDC是输入电压，没有当成整机功耗。没有抄 TL-SF1005工业级的百兆口、1Gbps和0.74Mpps。工业级没有并。",
          [("接口", "端口", "5个10/100/1000M RJ45口"),
           ("电源", "设备功耗", "整机最大功率2.82W"),
           ("安装", "安装方式", "导轨/壁挂")]),
    exact("NET-05533", "TL-SG1008+", P_1008P,
          "8个10/100/1000M RJ45口",
          "普联规格页标题是 TL-SG1008+。简介和端口栏都是8个10/100/1000M RJ45。9VDC/0.6A是输入电源，没有当成整机功耗。没有抄 TL-SF1008+ 的8个百兆口，也没有抄 TL-SG1008、TL-SG1008D。",
          [("接口", "端口", "8个10/100/1000M RJ45口")]),
    exact("NET-05535", "TL-SG1008M", P_1008M,
          "8个10/100/1000M RJ45口",
          "普联规格页标题是 TL-SG1008M。简介和端口栏都是8个10/100/1000M RJ45。9VDC/0.6A是输入电源，没有当成整机功耗。没有抄 TL-SG1005M。",
          [("接口", "端口", "8个10/100/1000M RJ45口")]),
    exact("NET-05543", "TL-SG1024DT", P_1024DT,
          "24个10/100/1000M RJ45口",
          "普联规格页标题是 TL-SG1024DT。简介和端口栏都是24个10/100/1000M RJ45。100-240V是输入电源，没有当成整机功耗。44mm不是U。没有抄 TL-SG1024T 的24个千兆口，也没有抄 TL-SG1016DT。",
          [("接口", "端口", "24个10/100/1000M RJ45口")]),
    review("NET-05547", "TL-SG1210PE", P_1210PE,
           "普联规格页标题是 TL-SG1210PE。简介写整机最大PoE供电功率120W，规格表这一列写整机PoE输出功率121W，同一页对不上，整条没有写入。"),
    exact("NET-05561", "TL-SG2016D", P_2016D,
          "16个10/100/1000M RJ45口",
          "普联规格页这一列的标题是 TL-SG2016D。千兆RJ45是16个，千兆SFP是0。简介的16个口与这一列一致。100-240V是输入电源，没有当成整机功耗。44mm不是U。没有抄 TL-SG2016、TL-SG2016K。",
          [("接口", "端口", "16个10/100/1000M RJ45口")]),
    exact("NET-05566", "TL-SG2048", P_2048,
          "48个10/100/1000M RJ45口",
          "普联规格页这一列的标题是 TL-SG2048。千兆RJ45是48个，千兆SFP是0。简介的48个口与这一列一致。100-240V是输入电源，没有当成整机功耗。44mm不是U。没有抄 TL-SG1048 或 TL-SG2452。",
          [("接口", "端口", "48个10/100/1000M RJ45口")]),
    exact("NET-05567", "TL-SG2105", P_2105,
          "4个10/100/1000M RJ45口，1个千兆SFP口",
          "普联安装手册前面板标题是 TL-SG2105。4个10/100/1000Mbps RJ45和1个1000Mbps SFP。9VDC是电源输入，附录电源格和别的型号挤在一起，没有写成整机功耗。没有抄 TL-SG2005 的5个电口，也没有抄 TL-SG2105P。",
          [("接口", "端口", "4个10/100/1000M RJ45口，1个千兆SFP口")],
          pdf="g2105"),
    exact("NET-05568", "TL-SG2105P", P_2105P,
          "4个10/100/1000M PoE口，1个千兆SFP口；PoE整机60W、单口30W；整机最大功耗65W",
          "普联规格页这一列的标题是 TL-SG2105P。千兆RJ45是4个，SFP是1个，PoE口是4个，整机PoE 60W，单口30W，整机最大功耗另写65W。简介的4个口、1个SFP、60W和30W与这一列一致。53.5VDC是输入电压，没有当成整机功耗。没有抄 TL-SG2105。",
          [("接口", "端口", "4个10/100/1000M RJ45 PoE口，1个千兆SFP口"),
           ("电源", "PoE输出", "802.3af/at，整机最大60W，单口最大30W"),
           ("电源", "设备功耗", "整机最大功耗65W")]),
    exact("NET-05569", "TL-SG2109WEB", P_SLWEB,
          "8个10/100/1000M RJ45口，1个千兆SFP口",
          "普联手册前面板标题是 TL-SG2109WEB，标了8+1 Gigabit。正文按型号顺序写这一款是8个10/100/1000M和1个SFP。100-240V是电源输入，没有当成整机功耗。44mm不是U。WEB没有并。没有抄 TL-SG2216WEB。",
          [("接口", "端口", "8个10/100/1000M RJ45口，1个千兆SFP口")],
          pdf="slweb"),
    exact("NET-05571", "TL-SG2216WEB", P_WEB,
          "16个10/100/1000M RJ45口，其中15和16与2个SFP槽Combo；功耗35W",
          "普联手册附录这一列的标题是 TL-SG2216WEB。千兆口16个，SFP口2个，功耗35W Max。正文写SFP与端口15、16 Combo，SFP支持100/1000Mbps。SFP槽没有另算成固定口。100-240V是电源输入。44mm不是U。WEB没有并。",
          [("接口", "端口", "16个10/100/1000M RJ45口，其中15和16与2个SFP模块槽Combo"),
           ("电源", "设备功耗", "35W Max")],
          pdf="web"),
    exact("NET-05575", "TL-SG2224WEB", P_WEB,
          "24个10/100/1000M RJ45口，其中23和24与2个SFP槽Combo；功耗45W",
          "普联手册附录这一列的标题是 TL-SG2224WEB。千兆口24个，SFP口2个，功耗45W Max。正文写SFP与端口23、24 Combo，SFP支持100/1000Mbps。没有抄 TL-SG2216WEB。WEB没有并。",
          [("接口", "端口", "24个10/100/1000M RJ45口，其中23和24与2个SFP模块槽Combo"),
           ("电源", "设备功耗", "45W Max")],
          pdf="web"),
    exact("NET-05579", "TL-SG2248WEB", P_WEB,
          "48个10/100/1000M RJ45口，其中47和48与2个SFP槽Combo；功耗100W",
          "普联手册附录这一列的标题是 TL-SG2248WEB。千兆口48个，SFP口2个，功耗100W Max。正文写SFP与端口47、48 Combo，这一款的SFP只支持1000Mbps。没有抄 TL-SG2216WEB 或 TL-SG2224WEB。",
          [("接口", "端口", "48个10/100/1000M RJ45口，其中47和48与2个SFP模块槽Combo"),
           ("电源", "设备功耗", "100W Max")],
          pdf="web"),
    miss("NET-05583", "TL-SG3109", "https://service.tp-link.com.cn/download/201051491359.pdf",
         "用户手册以 TL-SG3109 为例讲网页，没有这一款自己的端口表。没有从3109猜口数，也没有抄 TL-SG2109WEB 或 TL-SG3210。"),
    miss("NET-05588", "TL-SG321816", zol("TP-LINK TL-SG321816"),
         "没有标题正好是 TL-SG321816 的端口列。没有改名，也没有从3218或16猜口数，没有抄 TL-SG3216、TL-SG3218。"),
    exact("NET-05590", "TL-SG3226", P_3226,
          "24个10/100/1000M RJ45口，2个千兆SFP口，1个Console口；最大功耗15W",
          "普联规格页这一列的标题是 TL-SG3226。千兆RJ45是24个，SFP是2个，Console是1个，最大功耗是15W。安装手册型号表同一行也是24个RJ45和2个SFP，没有PoE功率。100-240V是输入电源，没有当成整机功耗。没有抄 TL-SG2226。",
          [("接口", "端口", "24个10/100/1000M RJ45口，2个千兆SFP口，1个Console口"),
           ("电源", "设备功耗", "最大功耗15W")]),
    exact("NET-05591", "TL-SG3226P", P_3226PDF,
          "24个10/100/1000M PoE口，2个千兆SFP口，1个Console口；PoE整机225W",
          "普联安装手册型号表这一行的标题是 TL-SG3226P。24个10/100/1000M RJ45支持PoE，2个SFP，整机PoE供电功率225W。前面板标题也是24个电口、2个SFP和1个Console。没有写单口瓦数。没有抄 TL-SG3226 或 TL-SG3226PE。",
          [("接口", "端口", "24个10/100/1000M RJ45 PoE口，2个千兆SFP口，1个Console口"),
           ("电源", "PoE输出", "802.3af/at，整机PoE供电功率225W")],
          pdf="g3226"),
    exact("NET-05592", "TL-SG3226PE", P_3226PDF,
          "24个10/100/1000M PoE口，2个千兆SFP口，1个Console口；PoE整机370W",
          "普联安装手册型号表这一行的标题是 TL-SG3226PE。24个10/100/1000M RJ45支持PoE，2个SFP，整机PoE供电功率370W。前面板标题也是24个电口、2个SFP和1个Console。没有抄 TL-SG3226P 的225W。PE没有并进P。",
          [("接口", "端口", "24个10/100/1000M RJ45 PoE口，2个千兆SFP口，1个Console口"),
           ("电源", "PoE输出", "802.3af/at，整机PoE供电功率370W")],
          pdf="g3226"),
    exact("NET-05598", "TL-SG5210", P_5452,
          "8个10/100/1000M RJ45口，2个千兆SFP口；最大功耗7W",
          "普联规格页这一列的标题是 TL-SG5210。千兆RJ45是8个，SFP是2个，最大功耗是7W。100-240V是输入电源，没有当成整机功耗。手册另写背板20Gbps，和详介里的336Gbps不是同一处，容量没有写入。没有抄 TL-SG5210PE。",
          [("接口", "端口", "8个10/100/1000M RJ45口，2个千兆SFP口"),
           ("电源", "设备功耗", "最大功耗7W")]),
    exact("NET-05600", "TL-SG5218", P_5452,
          "16个10/100/1000M RJ45口，2个千兆SFP口；最大功耗12W",
          "普联规格页这一列的标题是 TL-SG5218。千兆RJ45是16个，SFP是2个，最大功耗是12W。没有抄 TL-SG5210 的8个口，也没有抄 TL-SG5218PE。",
          [("接口", "端口", "16个10/100/1000M RJ45口，2个千兆SFP口"),
           ("电源", "设备功耗", "最大功耗12W")]),
    exact("NET-05607", "TL-SG5452", P_5452,
          "48个10/100/1000M RJ45口，4个千兆SFP口；最大功耗31W",
          "普联规格页标题是 TL-SG5452。简介和这一列都是48个千兆RJ45、4个SFP。最大功耗是31W。简介写交换容量596Gbps，手册写背板104Gbps，不是同一处，容量没有写入。没有抄 TL-SG5428 或 TL-SG5452P。",
          [("接口", "端口", "48个10/100/1000M RJ45口，4个千兆SFP口，1个Console口"),
           ("电源", "设备功耗", "最大功耗31W")]),
    exact("NET-05608", "TL-SG5452P", P_5452P,
          "48个10/100/1000M PoE口，4个千兆SFP口；背板带宽104Gbps",
          "普联手册型号表这一行的标题是 TL-SG5452P。48个10/100/1000M RJ45支持PoE，4个独立SFP。前面板同一标题也是48个电口和4个SFP。背板带宽这一行写的是104Gbps。没有写PoE总瓦数。没有抄 TL-SG5452、TL-SG3452、TL-SG3452P、TL-SG5428。",
          [("接口", "端口", "48个10/100/1000M RJ45 PoE口，4个千兆SFP口，1个Console口"),
           ("性能", "背板带宽", "104Gbps")],
          pdf="g5452p"),
    miss("NET-05611", "TL-SG6428Q", "https://smb.tp-link.com.cn/pages/smbcheatsheet/pages/switch/layer3switch.html",
         "速查表写了扩展槽，并声明以官网规格为准，没有写入。Q没有并。没有从6428猜槽位或交换容量，也没有抄 TL-SH6428。"),
    exact("NET-05616", "TL-SH1206", P_1206,
          "4个2.5G/1G RJ45口，2个万兆SFP+口",
          "普联规格页标题是 TL-SH1206。简介和端口栏都是4个2.5G/1Gbps RJ45和2个万兆SFP+光口。没有加成10/100/1000。100-240V是输入电源，没有当成整机功耗。44mm不是U。没有抄 TL-SH1005 的5个2.5G口，也没有抄 TL-SH1226。",
          [("接口", "端口", "4个2.5G/1G RJ45口，2个万兆SFP+口")]),
    exact("NET-05617", "TL-SH1226", P_1226,
          "24个10/100/1000M RJ45口；2个万兆SFP+扩展槽",
          "普联规格页标题是 TL-SH1226。端口栏是24个10/100/1000Mbps RJ45，另有2个万兆SFP+光纤模块扩展插槽。扩展槽没有写成固定口。100-240V是输入电源，没有当成整机功耗。44mm不是U。没有抄 TL-SH1008 或 TL-SG1226。",
          [("接口", "端口", "24个10/100/1000M RJ45口"),
           ("扩展槽", "模块槽", "2个万兆SFP+光纤模块扩展插槽")]),
    exact("NET-05622", "TL-SH8434", P_SH,
          "28个10/100/1000M RJ45口，其中25-28与千兆SFP Combo；4个10G SFP+口；2个QSFP+仅用于堆叠",
          "普联手册这一节的标题是 TL-SH8434。28个千兆RJ45，25-28与4个千兆SFP Combo，29-32是4个10G SFP+，33和34是QSFP+且只用于堆叠。Combo和堆叠口没有另算成固定业务口。没有抄 TL-S7803 的槽位，也没有抄 TL-SH8430-LPU。没有抄 TL-SH8434F。",
          [("接口", "端口", "28个10/100/1000M RJ45口，其中25-28与千兆SFP Combo；4个10G SFP+口"),
           ("扩展槽", "Combo槽", "4个千兆SFP模块槽与端口25-28 Combo"),
           ("堆叠", "堆叠口", "2个QSFP+口仅用于堆叠")],
          pdf="sh"),
    exact("NET-05623", "TL-SH8434F", P_SH,
          "4个10/100/1000M RJ45口，4个10G SFP+口；24个千兆SFP扩展槽；2个QSFP+仅用于堆叠",
          "普联手册这一节的标题是 TL-SH8434F。端口1-24是千兆SFP模块扩展槽，25-28是4个10/100/1000M RJ45，29-32是4个10G SFP+，33和34是QSFP+且只用于堆叠。扩展槽没有写成固定口。F没有并进 TL-SH8434。没有抄 TL-SH8434 的28个电口。",
          [("接口", "端口", "4个10/100/1000M RJ45口（端口25-28），4个10G SFP+口（端口29-32）"),
           ("扩展槽", "模块槽", "24个千兆SFP光纤模块扩展槽（端口1-24）"),
           ("堆叠", "堆叠口", "2个QSFP+口仅用于堆叠")],
          pdf="sh"),
    exact("NET-05626", "TL-SL1210PE", P_SL,
          "8个10/100M PoE口，1个10/100/1000M口，1个独立千兆SFP口；PoE整机124W、单口30W；整机功耗137W",
          "普联产品页标题是 TL-SL1210PE。简介是8个10/100M PoE、1个10/100/1000M和1个独立千兆SFP，整机PoE 124W，单口30W。详介这一列另写整机功耗137W，与124W不是同一栏。没有抄 TL-SL1210P 或 TL-SL1210PT。",
          [("接口", "端口", "8个10/100M RJ45 PoE口，1个10/100/1000M RJ45口，1个独立千兆SFP口"),
           ("电源", "PoE输出", "802.3af/at，整机最大124W，单口最大30W"),
           ("电源", "设备功耗", "整机功耗137W")],
          pdf="sl"),
    miss("NET-05627", "TL-SL1210PT", zol("TP-LINK TL-SL1210PT"),
         "没有标题正好是 TL-SL1210PT 的端口列。速查表声明以官网规格为准，没有写入，也没有抄 TL-SL1210PE。"),
    exact("NET-05630", "TL-SL1218PE-Combo", P_SLPDF,
          "16个10/100M PoE口，2个10/100/1000M口，2个千兆SFP复用；PoE整机235W、单口30W；整机功耗263W",
          "普联详介这一列的标题是 TL-SL1218PE-Combo。百兆口16个，千兆口2个，SFP是2个复用，PoE口16FE，整机PoE 235W，单口30W，整机功耗另写263W。Combo没有去掉。没有抄 TL-SL1218P 或 TL-SL1218MP。",
          [("接口", "端口", "16个10/100M RJ45 PoE口，2个10/100/1000M RJ45口，2个千兆SFP与千兆口复用"),
           ("电源", "PoE输出", "802.3af/at，整机最大235W，单口最大30W"),
           ("电源", "设备功耗", "整机功耗263W")],
          pdf="sl"),
    exact("NET-05638", "TL-SL2210WEB", P_SLWEB,
          "8个10/100M RJ45口，1个10/100/1000M RJ45口，1个千兆SFP口",
          "普联手册前面板这一节的标题是 TL-SL2210WEB。8个10/100Mbps RJ45、1个10/100/1000Mbps RJ45和1个SFP。100-240V是电源输入，没有当成整机功耗。44mm不是U。WEB没有并。没有抄 TL-SG2210 或 TL-SL1210。",
          [("接口", "端口", "8个10/100M RJ45口，1个10/100/1000M RJ45口，1个千兆SFP口")],
          pdf="slweb"),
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
    if counts != {"完全匹配": 38, "三方": 2, "仍未找到": 9, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 75:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46829:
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
    if len(new_ids) != 40 or new_ids[0] <= 46829 or new_ids != list(range(new_ids[0], new_ids[0] + 40)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46829:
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
    if detail.cell(3968, 2).value != "NET-05488" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(244, 2).value != "NET-05466" or pending.max_row != 244 or third_sheet.max_row != 557 or alias.max_row != 40 or params.max_row != 8222:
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
    if detail.cell(3968, 2).value != "NET-05488" or detail.cell(START, 2).value != "NET-05489" or detail.cell(4018, 2).value != "NET-05638":
        raise SystemExit("追加不对")
    if detail.cell(4019, 2).value or pending.max_row != 245 or pending.cell(244, 2).value != "NET-05466" or pending.cell(245, 2).value != "NET-05547" or third_sheet.max_row != 559 or alias.max_row != 40 or params.max_row != 8297:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4018"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 38，系列级参数 0，三方 2，仍未找到 9，待核 1，并入别名 0。口数按各自标题写入。TL-SG1210PE 同一页 120W 和 121W 对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 38, 0, 2, 9, 1, 0)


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

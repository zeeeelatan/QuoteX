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
BATCH = "网络规格补采20261217-b83"
START = 4019
TP = "普联/TP-LINK"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822)) + list(range(46823, 46839)) + list(range(46840, 46870))
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839]
P_WEB = "https://static.tp-link.com/resources/document/7106503690_TL-SL2428WEB_V1.pdf"
P_2428 = "https://service.tp-link.com.cn/download/20145/TL-SL2428%20V1.0%E3%80%81TL-SL2452%20V1.0%E3%80%81TL-SG2452%20V1.0%E7%94%A8%E6%88%B7%E6%89%8B%E5%86%8C1.2.0.pdf"
P_SL = "https://service.tp-link.com.cn/download/202211/TL-SL3218-Combo%20V4.0%E5%AE%89%E8%A3%85%E6%89%8B%E5%86%8C%201.5.2.pdf"
P_P = "https://www.tp-link.com.cn/product_528.html?v=specification"
P_PE = "https://www.tp-link.com.cn/product_527.html?v=specification"
P_5210 = "https://www.tp-link.com.cn/product_558.html?v=specification"
P_5218 = "https://www.tp-link.com.cn/product_557.html?v=specification"
P_ST = "https://www.tp-link.com.cn/product_1649.html?v=specification"
P_WAR = "https://www.tp-link.com.cn/product_769.html?v=specification"
P_5620G = "https://www.tp-link.com.cn/product_831.html?v=specification"
P_932 = "https://www.tp-link.com.cn/product_457.html?v=specification"
P_2000 = "https://www.tp-link.com.cn/product_269.html"
P_MINI = "https://www.tp-link.com.cn/product_303.html"
P_761 = "https://www.tp-link.com.cn/product_301.html?v=specification"
P_5200L = "https://service.tp-link.com.cn/download/201310/TL-TR861%205200L%20V2.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%972.0.0.pdf"
P_5428 = "https://service.tp-link.com.cn/download/20161/TL-SL5428%20V2.0%E5%91%BD%E4%BB%A4%E8%A1%8C%E6%89%8B%E5%86%8C2.4.1.pdf"
P_2226 = "https://detail.zol.com.cn/100/99710/param.shtml"
PDFS = {
    "web": ("网络-普联/tp-link-sl2428web.pdf", P_WEB),
    "s2428": ("网络-普联/tp-link-sl2428.pdf", P_2428),
    "sl": ("网络-普联/tp-link-sl3218-install.pdf", P_SL),
    "tr": ("网络-普联/tp-link-tr861-5200l.pdf", P_5200L),
}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547",
)
MISS = "中关村检索页标题是综合搜索，京东打开是验证页，太平洋检索没有打开这一款的参数页。"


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
    miss("NET-05639", "TL-SL2216WEB", zol("TP-LINK TL-SL2216WEB"),
         "没有标题正好是 TL-SL2216WEB 的端口列。WEB没有并，也没有抄 TL-SL2210WEB 或 TL-SG2216WEB。" + MISS),
    exact("NET-05640", "TL-SL2218WEB", P_WEB,
          "16个10/100M RJ45口，1个10/100/1000M RJ45口，1个SFP口；功耗13W",
          "普联手册端口表这一行的标题是 TL-SL2218WEB。10/100M口16个，10/100/1000M口1个，SFP口1个。附录总口数18，千兆口2把这1个千兆电口和1个SFP算在一起，与端口表合得上。功耗这一行是13W Max。没有抄 TL-SL2210WEB 或 TL-SG2109WEB。WEB没有并。",
          [("接口", "端口", "16个10/100M RJ45口，1个10/100/1000M RJ45口，1个SFP口"),
           ("电源", "设备功耗", "13W Max")],
          pdf="web"),
    third("NET-05641", "TL-SL2226+", P_2226,
          "端口数量26；背板带宽8.8Gbps",
          "中关村参数页标题是 TP-LINK TL-SL2226+。端口描述是暂无数据，没有从型号拆成24个百兆口和2个千兆口。端口数量这一栏是26。背板带宽是8.8Gbps。电源功率是暂无数据，没有当成整机功耗。加号没有并，也没有抄 TL-SL1226。",
          [("接口", "端口数量", "26"), ("性能", "背板带宽", "8.8Gbps")]),
    exact("NET-05642", "TL-SL2428", P_2428,
          "24个10/100M RJ45口，4个10/100/1000M RJ45口，其中27和28与2个SFP槽Combo",
          "普联手册前面板这一节的标题是 TL-SL2428，不是 TL-SL2428WEB。24个10/100Mbps口和4个10/100/1000Mbps口，2个SFP槽与端口27、28 Combo。SFP槽没有另算成固定口。没有抄 TL-SL2428WEB 的2个千兆电口。",
          [("接口", "端口", "24个10/100M RJ45口，4个10/100/1000M RJ45口，其中27和28与2个SFP模块槽Combo")],
          pdf="s2428"),
    exact("NET-05643", "TL-SL2428WEB", P_WEB,
          "24个10/100M RJ45口，2个10/100/1000M RJ45口，2个SFP口；功耗20W",
          "普联手册端口表这一行的标题是 TL-SL2428WEB。10/100M口24个，10/100/1000M口2个，SFP口2个。附录总口数28，千兆口4把2个千兆电口和2个SFP算在一起。功耗这一行是20W Max。没有抄 TL-SL2428。WEB没有并。",
          [("接口", "端口", "24个10/100M RJ45口，2个10/100/1000M RJ45口，2个SFP口"),
           ("电源", "设备功耗", "20W Max")],
          pdf="web"),
    exact("NET-05644", "TL-SL2452WEB", P_WEB,
          "48个10/100M RJ45口，2个10/100/1000M RJ45口，2个SFP口；功耗35W",
          "普联手册端口表这一行的标题是 TL-SL2452WEB。10/100M口48个，10/100/1000M口2个，SFP口2个。附录总口数52，千兆口4把2个千兆电口和2个SFP算在一起。功耗这一行是35W Max。没有抄 TL-SL2428WEB，也没有抄 TL-SL1351。WEB没有并。",
          [("接口", "端口", "48个10/100M RJ45口，2个10/100/1000M RJ45口，2个SFP口"),
           ("电源", "设备功耗", "35W Max")],
          pdf="web"),
    exact("NET-05645", "TL-SL3109", P_SL,
          "8个10/100M RJ45口，1个10/100/1000M RJ45口，1个Console口",
          "普联安装手册前面板标题是 TL-SL3109，型号表同一行是8个10/100M、1个10/100/1000M、没有SFP。没有从3109猜口数，也没有抄 TL-SG2109WEB 的8个千兆口和1个SFP。",
          [("接口", "端口", "8个10/100M RJ45口，1个10/100/1000M RJ45口，1个Console口")],
          pdf="sl"),
    exact("NET-05647", "TL-SL3218", P_SL,
          "16个10/100M RJ45口，2个10/100/1000M RJ45口，1个Console口",
          "普联安装手册前面板标题是 TL-SL3218，型号表同一行是16个10/100M、2个10/100/1000M、SFP为无、Combo为无。没有抄 TL-SL3218-Combo 的2个SFP，也没有抄 TL-SL3218PE-Combo。",
          [("接口", "端口", "16个10/100M RJ45口，2个10/100/1000M RJ45口，1个Console口")],
          pdf="sl"),
    exact("NET-05648", "TL-SL3218-Combo", P_SL,
          "16个10/100M RJ45口，2个10/100/1000M RJ45口，2个千兆SFP与千兆口复用，1个Console口",
          "普联安装手册前面板标题是 TL-SL3218-Combo，型号表同一行是16个10/100M、2个10/100/1000M、2个SFP、Combo为有。SFP与千兆口复用，没有另算成固定口。Combo没有去掉。没有抄 TL-SL3218。",
          [("接口", "端口", "16个10/100M RJ45口，2个10/100/1000M RJ45口，2个千兆SFP与千兆口复用，1个Console口")],
          pdf="sl"),
    exact("NET-05652", "TL-SL3226P-Combo", P_P,
          "24个10/100M PoE口，2个10/100/1000M口，2个千兆SFP复用，1个Console口；PoE整机235W、单口30W；整机功耗268W",
          "普联规格页标题是 TL-SL3226P-Combo。这一列是24个百兆口、2个千兆口、2个复用SFP、PoE口24FE、整机PoE 235W、整机功耗268W。简介的235W和单口30W与这一列一致。220VAC是输入电压，没有当成整机功耗。没有抄 TL-SL3226PE-Combo 的384W。PE没有并进P。",
          [("接口", "端口", "24个10/100M RJ45 PoE口，2个10/100/1000M RJ45口，2个千兆SFP与千兆口复用，1个Console口"),
           ("电源", "PoE输出", "802.3af/at，整机最大235W，单口最大30W"),
           ("电源", "设备功耗", "整机功耗268W")]),
    exact("NET-05653", "TL-SL3226PE-Combo", P_PE,
          "24个10/100M PoE口，2个10/100/1000M口，2个千兆SFP复用，1个Console口；PoE整机384W、单口30W；整机功耗433W",
          "普联规格页标题是 TL-SL3226PE-Combo。这一列是24个百兆口、2个千兆口、2个复用SFP、PoE口24FE、整机PoE 384W、整机功耗433W。简介的384W和单口30W与这一列一致。没有抄 TL-SL3226P-Combo 的235W。",
          [("接口", "端口", "24个10/100M RJ45 PoE口，2个10/100/1000M RJ45口，2个千兆SFP与千兆口复用，1个Console口"),
           ("电源", "PoE输出", "802.3af/at，整机最大384W，单口最大30W"),
           ("电源", "设备功耗", "整机功耗433W")]),
    exact("NET-05655", "TL-SL3428-Combo", P_SL,
          "24个10/100M RJ45口，4个10/100/1000M RJ45口，4个千兆SFP与千兆口复用，1个Console口",
          "普联安装手册前面板标题是 TL-SL3428-Combo，型号表同一行是24个10/100M、4个10/100/1000M、4个SFP、Combo为有。前面板把25F到28F标在4个千兆口旁边。SFP没有另算成固定口。没有抄 TL-SL3428 或 TL-SL3452-Combo。",
          [("接口", "端口", "24个10/100M RJ45口，4个10/100/1000M RJ45口，4个千兆SFP与千兆口复用，1个Console口")],
          pdf="sl"),
    exact("NET-05657", "TL-SL5210", P_5210,
          "8个10/100M RJ45口，1个10/100/1000M RJ45口，1个独立千兆SFP口，1个Console口",
          "普联规格页标题是 TL-SL5210。简介是8个10/100Base-T、1个10/100/1000Base-T和1个独立千兆SFP。规格表这一列是百兆口8个、千兆口1个、SFP口1个。Console这一行跨到这一列，是1个。没有抄 TL-SG5210 的8个千兆口和2个SFP。",
          [("接口", "端口", "8个10/100M RJ45口，1个10/100/1000M RJ45口，1个独立千兆SFP口，1个Console口")]),
    exact("NET-05658", "TL-SL5218-Combo", P_5218,
          "16个10/100M RJ45口，2个10/100/1000M RJ45口，2个千兆SFP与千兆口复用，1个Console口",
          "普联规格页标题是 TL-SL5218-Combo。简介是16个10/100Base-T、2个10/100/1000Base-T和2个复用千兆SFP。规格表这一列是百兆口16个、千兆口2个、SFP口2个复用。Combo没有去掉。没有抄 TL-SG5218，也没有抄 TL-SL5210。",
          [("接口", "端口", "16个10/100M RJ45口，2个10/100/1000M RJ45口，2个千兆SFP与千兆口复用，1个Console口")]),
    review("NET-05659", "TL-SL5428", P_5428,
           "V1命令行手册标题是24+4G千兆，V2命令行手册标题是24FE+4GE，两本官方手册口数对不上，没有写入。没有抄 TL-SL5428-Combo 或 TL-SG5428。"),
    exact("NET-05665", "TL-ST5008F", P_ST,
          "8个万兆SFP+口；1个RJ45 Console，1个Micro USB Console，1个Management管理口；最大功耗18W，静态功耗4W",
          "普联规格页标题是 TL-ST5008F。这一列万兆RJ45是0，万兆SFP+是8，RJ45 Console是1，Micro USB Console是1，Management管理口是1。简介的8个万兆SFP+与这一列一致。管理口按安装手册只用于管理，没有写成业务口。最大功耗18W，静态功耗4W，两栏分开。没有抄 TL-ST1008F 或 TL-ST1005。F没有并。",
          [("接口", "端口", "8个万兆SFP+口"),
           ("管理", "管理口", "1个RJ45 Console口，1个Micro USB Console口，1个Management管理口"),
           ("电源", "最大功耗", "18W"),
           ("电源", "静态功耗", "4W")]),
    miss("NET-05669", "TL-TR761(5200L)", P_761,
         "官网标题是 TL-TR761 5200L（中国电信），5200L和中国电信写在同一标题里，没有拆开写入。双模手册标题是 TL-TR761 双模 5200L，也不是这一条。括号里的订货差别没有去掉。"),
    miss("NET-05670", "TL-TR761(中国电信)", P_761,
         "官网标题是 TL-TR761 5200L（中国电信），不是单独的 TL-TR761(中国电信)。没有并进 TL-TR761(5200L)，也没有写入那一页的接口。"),
    exact("NET-05671", "TL-TR861 2000L", P_2000,
          "1个MicroUSB 2.0口；Wi-Fi最高72Mbps",
          "普联规格页标题是 TL-TR861 2000L。接口类型是MicroUSB 2.0。Wi-Fi最高72Mbps，没有写成网口。5V/1A是直流电源，没有当成整机功耗。没有抄 TL-TR861 Mini、TL-TR861(5200) 或 TL-TR961。",
          [("接口", "端口", "1个MicroUSB 2.0口"),
           ("无线", "无线速率", "Wi-Fi最高72Mbps")]),
    exact("NET-05672", "TL-TR861 Mini", P_MINI,
          "Wi-Fi最高72Mbps",
          "普联规格页标题是 TL-TR861 Mini。Wi-Fi最高72Mbps。规格表没有RJ45口。插在电脑USB口上是供电方式，没有写成网口。没有抄 TL-TR861 2000L。",
          [("无线", "无线速率", "Wi-Fi最高72Mbps")]),
    miss("NET-05673", "TL-TR861(5200)", zol("TP-LINK TL-TR861(5200)"),
         "没有标题正好是 TL-TR861(5200) 的规格节。5200L手册没有抄到这一条。" + MISS),
    exact("NET-05674", "TL-TR861(5200L)", P_5200L,
          "1个micro USB口，1个标准USB口，1个SIM卡槽，1个micro SD卡槽；Wi-Fi最高72Mbps",
          "普联配置指南附录标题是 TL-TR861 5200L。端口是1个micro USB、1个标准USB、1个SIM卡槽和1个micro SD卡槽。Wi-Fi最高72Mbps，没有写成网口。5V 1A是额定输入，没有当成整机功耗。没有抄 TL-TR861(5200) 或 TL-TR861 2000L。",
          [("接口", "端口", "1个micro USB口，1个标准USB口，1个SIM卡槽，1个micro SD卡槽"),
           ("无线", "无线速率", "Wi-Fi最高72Mbps")],
          pdf="tr"),
    miss("NET-05679", "TL-WA501G", zol("TP-LINK TL-WA501G"),
         "没有标题正好是 TL-WA501G 的端口列。没有并进 TL-WA501G+，也没有从501猜速率。" + MISS),
    miss("NET-05680", "TL-WA501G+", zol("TP-LINK TL-WA501G+"),
         "没有标题正好是 TL-WA501G+ 的端口列。加号没有并。" + MISS),
    miss("NET-05681", "TL-WA5210G", zol("TP-LINK TL-WA5210G"),
         "没有标题正好是 TL-WA5210G 的端口列。没有抄 TL-WA501G 或 TL-WA501G+。" + MISS),
    miss("NET-05682", "TL-WA701N", zol("TP-LINK TL-WA701N"),
         "设置说明没有这一款的端口表。没有抄 TL-WA7510N 或 TL-WA801N。" + MISS),
    miss("NET-05683", "TL-WA750N", zol("TP-LINK TL-WA750N"),
         "没有标题正好是 TL-WA750N 的端口列。没有抄 TL-WA701N 或 TL-WA805N。" + MISS),
    miss("NET-05686", "TL-WA805N", zol("TP-LINK TL-WA805N"),
         "没有标题正好是 TL-WA805N 的端口列。没有从805猜速率。" + MISS),
    exact("NET-05688", "TL-WA932RE", P_932,
          "无线速率450Mbps",
          "普联规格页标题是 TL-WA932RE。无线速率是450Mbps，没有写成网口。规格表没有RJ45口。没有抄 TL-WA933RE。",
          [("无线", "无线速率", "450Mbps")]),
    exact("NET-05690", "TL-WAR1200L", P_WAR,
          "1个10/100/1000M WAN口，3个10/100/1000M WAN/LAN口，1个10/100/1000M LAN口，1个USB口；2.4GHz 300Mbps，5GHz 867Mbps",
          "普联规格页标题是 TL-WAR1200L。硬件规格是1个10/100/1000M WAN、3个10/100/1000M WAN/LAN可选、1个10/100/1000M LAN和1个USB。无线速率是2.4GHz 300Mbps、5GHz 867Mbps，没有写成网口。没有抄 TL-WAR1208L，也没有从1200猜口数。",
          [("接口", "端口", "1个10/100/1000M RJ45 WAN口，3个10/100/1000M RJ45 WAN/LAN口，1个10/100/1000M RJ45 LAN口，1个USB口"),
           ("无线", "无线速率", "2.4GHz 300Mbps，5GHz 867Mbps")]),
    miss("NET-05702", "TL-WDA5532RE", zol("TP-LINK TL-WDA5532RE"),
         "库里的摘要是指示灯和APP说明，不是这一款的端口列，没有写入。" + MISS),
    miss("NET-05703", "TL-WDA6332RE", zol("TP-LINK TL-WDA6332RE"),
         "库里的摘要是管理和加密说明，不是这一款的端口列，没有写入。没有抄 TL-WDA5532RE。" + MISS),
    miss("NET-05704", "TL-WDR1100", zol("TP-LINK TL-WDR1100"),
         "没有标题正好是 TL-WDR1100 的端口列。没有从1100猜速率或口数。" + MISS),
    miss("NET-05705", "TL-WDR3300", zol("TP-LINK TL-WDR3300"),
         "没有标题正好是 TL-WDR3300 的端口列。没有抄相邻的 WDR 型号。" + MISS),
    miss("NET-05706", "TL-WDR3310", zol("TP-LINK TL-WDR3310"),
         "没有标题正好是 TL-WDR3310 的端口列。" + MISS),
    miss("NET-05707", "TL-WDR3320", zol("TP-LINK TL-WDR3320"),
         "没有标题正好是 TL-WDR3320 的端口列。" + MISS),
    miss("NET-05708", "TL-WDR4310", zol("TP-LINK TL-WDR4310"),
         "没有标题正好是 TL-WDR4310 的端口列。" + MISS),
    miss("NET-05709", "TL-WDR4320", zol("TP-LINK TL-WDR4320"),
         "没有标题正好是 TL-WDR4320 的端口列。" + MISS),
    miss("NET-05710", "TL-WDR4900", zol("TP-LINK TL-WDR4900"),
         "没有标题正好是 TL-WDR4900 的端口列。" + MISS),
    miss("NET-05711", "TL-WDR5300", zol("TP-LINK TL-WDR5300"),
         "没有标题正好是 TL-WDR5300 的端口列。机架高度2没有改。" + MISS),
    miss("NET-05712", "TL-WDR5510", zol("TP-LINK TL-WDR5510"),
         "没有标题正好是 TL-WDR5510 的端口列。" + MISS),
    miss("NET-05713", "TL-WDR5600", zol("TP-LINK TL-WDR5600"),
         "没有标题正好是 TL-WDR5600 的端口列。千兆版没有并。" + MISS),
    miss("NET-05714", "TL-WDR5600千兆版", zol("TP-LINK TL-WDR5600千兆版"),
         "介绍页只说WAN和LAN支持千兆，没有写出口数，没有从型号猜。没有抄 TL-WDR5600。" + MISS),
    miss("NET-05715", "TL-WDR5610", zol("TP-LINK TL-WDR5610"),
         "展厅页标题不是 TL-WDR5610。库里的协议和口数碎片没有核对到这一款自己的端口列，没有写入。" + MISS),
    miss("NET-05716", "TL-WDR5620", zol("TP-LINK TL-WDR5620"),
         "展厅页标题不是 TL-WDR5620。库里的千兆口碎片没有核对到这一款自己的端口列，没有写入。千兆版没有并。" + MISS),
    exact("NET-05717", "TL-WDR5620千兆版", P_5620G,
          "3个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 300Mbps，5GHz 867Mbps",
          "普联规格页标题是 TL-WDR5620千兆版。以太网端口是3个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN。无线速率是2.4GHz 300Mbps、5GHz 867Mbps，没有写成网口。没有抄 TL-WDR5620。",
          [("接口", "端口", "3个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 300Mbps，5GHz 867Mbps")]),
    miss("NET-05718", "TL-WDR5630", zol("TP-LINK TL-WDR5630"),
         "库里的摘要是协议碎片，没有核对到这一款自己的端口列，没有写入。" + MISS),
    miss("NET-05719", "TL-WDR5640", zol("TP-LINK TL-WDR5640"),
         "库里的摘要是协议碎片，没有核对到这一款自己的端口列。千兆版没有并。" + MISS),
    miss("NET-05720", "TL-WDR5640千兆版", zol("TP-LINK TL-WDR5640千兆版"),
         "没有标题正好是 TL-WDR5640千兆版 的端口列。没有抄 TL-WDR5640。" + MISS),
    miss("NET-05721", "TL-WDR5660", zol("TP-LINK TL-WDR5660"),
         "库里的摘要是协议碎片，没有核对到这一款自己的端口列，没有写入。" + MISS),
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
    if counts != {"完全匹配": 19, "三方": 1, "仍未找到": 29, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 35:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46869:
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
    if len(new_ids) != 20 or new_ids[0] <= 46869 or new_ids != list(range(new_ids[0], new_ids[0] + 20)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46869:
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
    if detail.cell(4018, 2).value != "NET-05638" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(245, 2).value != "NET-05547" or pending.max_row != 245 or third_sheet.max_row != 558 or alias.max_row != 40 or params.max_row != 8295:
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
    if detail.cell(4018, 2).value != "NET-05638" or detail.cell(START, 2).value != "NET-05639" or detail.cell(4068, 2).value != "NET-05721":
        raise SystemExit("追加不对")
    if detail.cell(4069, 2).value or pending.max_row != 246 or pending.cell(245, 2).value != "NET-05547" or pending.cell(246, 2).value != "NET-05659" or third_sheet.max_row != 559 or third_sheet.cell(559, 2).value != "NET-05641" or alias.max_row != 40 or params.max_row != 8330:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4068"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 19，系列级参数 0，三方 1，仍未找到 29，待核 1，并入别名 0。口数按各自标题写入。TL-SL5428 两本手册口数对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 19, 0, 1, 29, 1, 0)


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

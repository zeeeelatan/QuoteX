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
BATCH = "网络规格补采20261217-b80"
START = 3869
AOPRE = "欧柏互联/AOPRE"
OUJU = "欧聚/OUJU"
APPLE = "苹果/Apple"
ORAY = "蒲公英/Oray"
TP = "普联/TP-LINK"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46780))
GAPS = list(range(46555, 46572)) + [46578]
P_EXPRESS = "https://support.apple.com/en-us/112421"
P_R300 = "https://pgy.oray.com/router/r300.html"
P_X6 = "https://service.oray.com/question/4564.html"
P_CPE = "https://www.tp-link.com.cn/product_755.html?v=specification"
P_MANUAL = "https://service.tp-link.com.cn/download/20152/TL-AP452C-PoE%20V1.0%E7%94%A8%E6%88%B7%E6%89%8B%E5%86%8C1.3.0.pdf"
P_INSTALL = "https://service.tp-link.com.cn/download/20161/TL-AP1200C-PoE%20V1.0%E3%80%81TL-AP452C-PoE%20V2.0%E3%80%81TL-AP302C-PoE%20V2.0%E5%AE%89%E8%A3%85%E6%89%8B%E5%86%8C2.1.1.pdf"
PT6424 = "https://detail.zol.com.cn/switches/index1329723.shtml"
PT688 = "https://detail.zol.com.cn/switches/index1329632.shtml"
P1208 = "https://detail.zol.com.cn/wireless_adapter/index1203606.shtml"
P1758 = "https://detail.zol.com.cn/wireless_adapter/index1203604.shtml"
PC5400 = "https://detail.zol.com.cn/wireless_router/index1207476.shtml"
PDFS = {
    "manual": ("网络-普联/tp-link-ceiling-ap-manual.pdf", P_MANUAL),
    "install": ("网络-普联/tp-link-ceiling-ap-install.pdf", P_INSTALL),
}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317",
)
def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, pdf=None, site="普联", source_name="普联"):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": source_name, "site": site,
    }


def third(standard_id, model, brand, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


ROWS = [
    miss("NET-05326", "T6416GS-SFP", AOPRE, zol("欧柏 T6416GS-SFP"),
         "官网打开到的是 T6416GST4-M-SFP 和 T6416GS-MU-M12，不是 T6416GS-SFP。没有抄已经写入的 T6016GS，也没有从16猜口数。SFP 没有去掉。"),
    third("NET-05327", "T6424GS-SFP", AOPRE, PT6424,
          "24个RJ45口，4个光纤口；背板带宽128Gbps",
          "官网打开到的是 T6424GST4-M-SFP，不是 T6424GS-SFP。中关村标题是 aopre T6424GS-SFP。端口描述是24个RJ45加4个光纤口，端口数量是28个，两栏一致。背板带宽128Gbps。没有抄 T6016GS 的16个口和48Gbps，也没有抄 T628GS-SFP。SFP 没有去掉。",
          [("接口", "端口", "24个RJ45口，4个光纤口"), ("性能", "背板带宽", "128Gbps")]),
    third("NET-05328", "T688GS-SFP", AOPRE, PT688,
          "8个RJ45口，8个光纤口；背板带宽48Gbps",
          "官网打开到的是 T688GST4-M-SFP，不是 T688GS-SFP。中关村标题是 aopre T688GS-SFP。端口描述是8个RJ45加8个光纤口，端口数量是16个，两栏一致。这一页自己的背板带宽是48Gbps，不是从 T6016GS 抄来的。没有抄 T6424GS-SFP。",
          [("接口", "端口", "8个RJ45口，8个光纤口"), ("性能", "背板带宽", "48Gbps")]),
    miss("NET-05329", "ES86-330", OUJU, zol("欧聚 ES86-330"),
         "没有标题正好是 ES86-330 的端口列。没有从86或330猜口数。"),
    miss("NET-05330", "OJ-AP111POE", OUJU, zol("欧聚 OJ-AP111POE"),
         "没有标题正好是 OJ-AP111POE 的端口列。型号里的 POE 没有写成瓦数。"),
    miss("NET-05332", "AirPort Express 基站", APPLE, P_EXPRESS,
         "苹果打开到的页面标题是 AirPort Express 802.11n (2nd Generation)，不是 AirPort Express 基站。没有写入。原摘要里的100-240V是输入电压，没有写成整机功耗。没有和 MC414CH/A 并。"),
    miss("NET-05333", "AirPort Express 基站(MC414CH/A)", APPLE, P_EXPRESS,
         "同一页没有标题正好是 MC414CH/A 的规格节。订货号没有默认并进不带订货号的基站。原摘要里的100-240V没有写成整机功耗。"),
    miss("NET-05334", "AirPort Extreme", APPLE, zol("Apple AirPort Extreme"),
         "没有打开到标题正好是 AirPort Extreme 的规格节。没有和 AirPort Extreme 基站并。原摘要里的100-240V是输入电压，没有写成整机功耗。"),
    miss("NET-05335", "AirPort Extreme 基站", APPLE, zol("Apple AirPort Extreme 基站"),
         "没有打开到标题正好是 AirPort Extreme 基站的规格节。没有和 AirPort Extreme 并。100-240V 没有写成整机功耗。"),
    miss("NET-05336", "AirPort Time Capsule(2TB)", APPLE, zol("Apple AirPort Time Capsule 2TB"),
         "没有标题正好是 AirPort Time Capsule(2TB) 的规格节。2TB 没有和 3TB 并。100-240V 没有写成整机功耗。"),
    miss("NET-05337", "AirPort Time Capsule(3TB)", APPLE, zol("Apple AirPort Time Capsule 3TB"),
         "没有标题正好是 AirPort Time Capsule(3TB) 的规格节。没有抄 2TB。100-240V 没有写成整机功耗。"),
    miss("NET-05338", "Time Capsule MB764CH/A(500GB)", APPLE, zol("Apple Time Capsule MB764CH/A"),
         "没有标题正好是 MB764CH/A 的规格节。500GB 没有和 1TB 并。原摘要里的20 dBm是无线功率，没有写成整机功耗。"),
    miss("NET-05339", "Time Capsule MB765CH/A(1TB)", APPLE, zol("Apple Time Capsule MB765CH/A"),
         "没有标题正好是 MB765CH/A 的规格节。没有抄 MB764 或 MC343。20 dBm 没有写成整机功耗。"),
    miss("NET-05340", "Time Capsule MC343CH/A(1TB)", APPLE, zol("Apple Time Capsule MC343CH/A"),
         "没有标题正好是 MC343CH/A 的规格节。没有抄 MB765 的1TB。20 dBm 没有写成整机功耗。"),
    miss("NET-05341", "Time Capsule-2TB", APPLE, zol("Apple Time Capsule-2TB"),
         "没有标题正好是 Time Capsule-2TB 的规格节。没有和 AirPort Time Capsule(2TB) 并，也没有和 3TB 并。100-240V 没有写成整机功耗。"),
    miss("NET-05342", "Time Capsule-3TB", APPLE, zol("Apple Time Capsule-3TB"),
         "没有标题正好是 Time Capsule-3TB 的规格节。没有抄 2TB。100-240V 没有写成整机功耗。"),
    review("NET-05343", "4G工业级无线路由器R300", ORAY, P_R300,
           "蒲公英 R300 系列页把 R300A、R300、R300S、R300S PoE版和 R300 5G 放在一起。以太网这一行只有4个数字，对不上这些标题，没有写入。R300 自己的卡片只写了串口，没有口数。没有抄 G5、X5 或 X1。"),
    review("NET-05344", "4G工业级无线路由器R300S", ORAY, P_R300,
           "R300S 的卡片写5网口，规格表里同时有5个百兆网口和2个百兆网口，对不上，没有写入。没有和 R300 并。"),
    exact("NET-05350", "X6", ORAY, P_X6,
          "2个千兆WAN，8个千兆LAN，1个USB 3.0；2.4GHz 300Mbps，5GHz 867Mbps",
          "贝锐帮助页这一节的标题是 X6参数。接口是2个千兆WAN、8个千兆LAN和1个USB 3.0。无线是2.4GHz 300Mbps加5GHz 867Mbps，没有写成网口。12V/2.5A 是电源接口，没有当成整机功耗。343*232*40mm不是U。没有抄 X5 的1个WAN加4个LAN。",
          [("接口", "端口", "2个10/100/1000M WAN口，8个10/100/1000M LAN口，1个USB 3.0"),
           ("无线", "无线速率", "2.4GHz 300Mbps，5GHz 867Mbps")],
          site="蒲公英", source_name="蒲公英"),
    miss("NET-05351", "X3 Pro", ORAY, zol("蒲公英 X3 Pro"),
         "没有标题正好是 X3 Pro 的端口列。没有抄已经有规格的 X3，也没有抄 X6。"),
    miss("NET-05352", "X4", ORAY, zol("蒲公英 X4"),
         "打开到的是 X4 Pro，不是 X4。没有抄 X4C 的1个百兆WAN加2个百兆LAN。"),
    review("NET-05354", "Archer C5400X", TP, PC5400,
           "中关村标题是 TP-LINK Archer C5400X。最高传输速率写5433Mbps，2.4GHz写1000Mbps，5GHz写2167Mbps，加总对不上，没有写入。原摘要的12伏5安是适配器，没有写成整机功耗。"),
    miss("NET-05355", "AX6000 XDR6020易展版", TP, zol("TP-LINK AX6000 XDR6020易展版"),
         "现有摘要是协议和无线速率碎片，没有标题正好是这一款的端口列。没有把无线速率写成网口。原摘要保留。"),
    miss("NET-05356", "R200套装", TP, zol("TP-LINK R200套装"),
         "没有标题正好是 R200套装 的端口列。没有从套装猜口数。"),
    miss("NET-05357", "R4000", TP, zol("TP-LINK R4000"),
         "没有标题正好是 R4000 的端口列。没有抄 R480T。"),
    miss("NET-05358", "R480T", TP, zol("TP-LINK R480T"),
         "没有标题正好是 R480T 的端口列。没有和已经有规格的 R480T+ 并。"),
    miss("NET-05361", "Talon AD7200 router", TP, zol("TP-LINK Talon AD7200"),
         "没有标题正好是 Talon AD7200 的端口列。原摘要的12伏4.2安是适配器，没有写成整机功耗。"),
    miss("NET-05362", "TD-W8900G", TP, zol("TP-LINK TD-W8900G"),
         "没有标题正好是 TD-W8900G 的端口列。没有抄 TD-W8910G。"),
    miss("NET-05363", "TD-W8910G", TP, zol("TP-LINK TD-W8910G"),
         "没有标题正好是 TD-W8910G 的端口列。没有抄 TD-W8900G。"),
    miss("NET-05364", "TD-W89541G", TP, zol("TP-LINK TD-W89541G"),
         "没有标题正好是 TD-W89541G 的端口列。增强型没有并进来。"),
    miss("NET-05365", "TD-W89541G增强型", TP, zol("TP-LINK TD-W89541G增强型"),
         "没有标题正好是 TD-W89541G增强型 的端口列。没有并进不带增强型的型号。"),
    miss("NET-05366", "TD-W89730N增强型", TP, zol("TP-LINK TD-W89730N增强型"),
         "没有标题正好是 TD-W89730N增强型 的端口列。没有抄其他增强型。"),
    miss("NET-05367", "TD-W89741N增强型", TP, zol("TP-LINK TD-W89741N增强型"),
         "没有标题正好是 TD-W89741N增强型 的端口列。没有抄 TD-W89841N增强型。"),
    miss("NET-05368", "TD-W89841N增强型", TP, zol("TP-LINK TD-W89841N增强型"),
         "没有标题正好是 TD-W89841N增强型 的端口列。没有抄 TD-W89941N。"),
    miss("NET-05369", "TD-W89941N", TP, zol("TP-LINK TD-W89941N"),
         "没有标题正好是 TD-W89941N 的端口列。增强型没有并进来。"),
    miss("NET-05370", "TG1", TP, zol("TP-LINK TG1"),
         "没有标题正好是 TG1 的端口列。没有从型号猜口数。"),
    exact("NET-05375", "TL-AP1200C-PoE", TP, P_MANUAL,
          "1个千兆LAN口；2.4GHz最高300Mbps，5GHz最高867Mbps",
          "普联用户手册附录的标题是 TL-AP1200C-PoE。LAN口是1个千兆口。2.4GHz最高300Mbps，5GHz 11ac最高867Mbps，这是无线速率，没有写成网口。190*170*30mm不是U。供电是802.3at，没有拆成PoE瓦数。没有抄 TL-AP1200GI。",
          [("接口", "端口", "1个10/100/1000M LAN口"),
           ("无线", "无线速率", "2.4GHz最高300Mbps，5GHz最高867Mbps")],
          pdf="manual"),
    third("NET-05381", "TL-AP1208C-PoE/DC", TP, P1208,
          "1个千兆RJ45口；最高传输速率1200Mbps",
          "官网没有标题正好是 TL-AP1208C-PoE/DC 的规格节。中关村标题是 TP-LINK TL-AP1208C-PoE/DC。网络接口是1个千兆RJ45口。最高传输速率1200Mbps是无线速率，没有写成网口。DC口是电源口，没有写成网口。电源功率9.4W没有当成整机功耗。PoE/DC 没有和只带 PoE 的并。",
          [("接口", "端口", "1个10/100/1000M RJ45口"),
           ("无线", "最高传输速率", "1200Mbps")]),
    exact("NET-05383", "TL-AP1750C-PoE", TP, P_MANUAL,
          "1个千兆LAN口；2.4GHz最高450Mbps，5GHz最高1300Mbps",
          "同一本手册里标题是 TL-AP1750C-PoE 的那一节。LAN口是1个千兆口。2.4GHz最高450Mbps，5GHz 11ac最高1300Mbps，没有写成网口。264*241*55mm不是U。供电是802.3at。没有抄 TL-AP1200C-PoE，也没有抄 1200GI。",
          [("接口", "端口", "1个10/100/1000M LAN口"),
           ("无线", "无线速率", "2.4GHz最高450Mbps，5GHz最高1300Mbps")],
          pdf="manual"),
    third("NET-05385", "TL-AP1758C-PoE/DC", TP, P1758,
          "1个千兆RJ45口；最高传输速率1750Mbps",
          "中关村标题是 TP-LINK TL-AP1758C-PoE/DC。网络接口是1个千兆RJ45口。最高传输速率1750Mbps是无线速率，没有写成网口。电源功率15.31W没有当成整机功耗。没有抄 TL-AP1750C-PoE，PoE/DC 没有并。",
          [("接口", "端口", "1个10/100/1000M RJ45口"),
           ("无线", "最高传输速率", "1750Mbps")]),
    miss("NET-05386", "TL-AP1900GE-PoE/DC 易展版", TP, zol("TP-LINK TL-AP1900GE-PoE/DC 易展版"),
         "没有标题正好是 TL-AP1900GE-PoE/DC 易展版 的端口列。易展版没有并，也没有从1900猜口数。"),
    miss("NET-05387", "TL-AP1907GC-PoE/DC", TP, zol("TP-LINK TL-AP1907GC-PoE/DC"),
         "没有标题正好是不带易展版的 TL-AP1907GC-PoE/DC 的端口列。没有抄易展版。"),
    miss("NET-05388", "TL-AP1907GC-PoE/DC 易展版", TP, "https://www.tp-link.com.cn/product_1688.html",
         "官网标题是 TL-AP1907GC-PoE/DC易展版，页面只写千兆端口，没有口数。没有从1900猜口数，也没有抄不带易展版的型号。"),
    exact("NET-05389", "TL-AP300C-PoE", TP, P_MANUAL,
          "1个10/100M LAN口；2.4GHz最高300Mbps",
          "同一本手册里标题是 TL-AP300C-PoE 的那一节。LAN口是1个10/100M口，不是千兆。11n最高300Mbps是无线速率，没有写成网口。264*241*55mm不是U。没有抄 TL-AP1750C-PoE 的千兆口，也没有抄 300I。",
          [("接口", "端口", "1个10/100M LAN口"),
           ("无线", "无线速率", "2.4GHz最高300Mbps")],
          pdf="manual"),
    miss("NET-05394", "TL-AP302I-PoE薄款", TP, zol("TP-LINK TL-AP302I-PoE薄款"),
         "手册里的是 TL-AP302C-PoE，不是薄款 TL-AP302I-PoE。薄款没有并，也没有抄 300C 的百兆口。"),
    miss("NET-05405", "TL-AP900C-PoE", TP, zol("TP-LINK TL-AP900C-PoE"),
         "没有标题正好是 TL-AP900C-PoE 的端口列。没有抄 TL-AP902C-PoE，也没有从900猜口数。"),
    exact("NET-05406", "TL-AP902C-PoE", TP, P_INSTALL,
          "1个千兆RJ45口；5GHz最高433Mbps，2.4GHz最高450Mbps；吸顶/壁挂",
          "普联安装手册规格表的列标题是 TL-AP902C-PoE。这一列的无线速率是5GHz 433Mbps加2.4GHz 450Mbps。千兆口写在1200C和902C这一侧，百兆口写在452C和302C那一侧。安装方式是吸顶/壁挂。190*170*30mm不是U。没有抄 TL-AP1200C-PoE 的867Mbps。",
          [("接口", "端口", "1个10/100/1000M RJ45口"),
           ("无线", "无线速率", "5GHz最高433Mbps，2.4GHz最高450Mbps"),
           ("结构", "安装方式", "吸顶/壁挂")],
          pdf="install"),
    miss("NET-05408", "TL-BS510", TP, zol("TP-LINK TL-BS510"),
         "没有打开到标题正好是 TL-BS510 的端口列。没有抄 TL-BS210 的抱杆安装。"),
    exact("NET-05409", "TL-CPE200", TP, P_CPE,
          "2.4GHz 300Mbps；整机最大功率2.75W",
          "普联产品页标题是 TL-CPE200。页面写300M无线，整机最大功率2.75W且不含电源适配器。24V/0.25A是适配器，没有当成整机功耗。页面没有网口数量，没有从200猜口数，也没有抄 TL-CPE210。无线速率没有写成网口。",
          [("无线", "无线速率", "2.4GHz 300Mbps"),
           ("电源", "设备功耗", "2.75W（不含电源适配器）")],
          site="普联", source_name="普联"),
    miss("NET-05411", "TL-CPE230", TP, "https://www.tp-link.com.cn/product_615.html",
         "官网标题是 TL-CPE230固定端和轿厢端套装，不是单独的 TL-CPE230 端口列。没有口数，没有抄 TL-CPE200，也没有抄 TL-CPE210。"),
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
    if counts != {"完全匹配": 6, "三方": 4, "仍未找到": 37, "待核": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 21:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46779:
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
    if len(new_ids) != 10 or new_ids[0] <= 46779 or new_ids != list(range(new_ids[0], new_ids[0] + 10)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46779:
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
    if detail.cell(3868, 2).value != "NET-05324" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(239, 2).value != "NET-05317" or pending.max_row != 239 or third_sheet.max_row != 547 or alias.max_row != 40 or params.max_row != 8133:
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
    if detail.cell(3868, 2).value != "NET-05324" or detail.cell(START, 2).value != "NET-05326" or detail.cell(3918, 2).value != "NET-05411":
        raise SystemExit("追加不对")
    if detail.cell(3919, 2).value or pending.max_row != 242 or pending.cell(242, 2).value != "NET-05354" or third_sheet.max_row != 551 or alias.max_row != 40 or params.max_row != 8154:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P3918"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 6，系列级参数 0，三方 4，仍未找到 37，待核 3，并入别名 0。X6 和四款吸顶 AP、TL-CPE200 按各自标题写入。R300 系列口数对不上，C5400X 速率加总对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 6, 0, 4, 37, 3, 0)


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

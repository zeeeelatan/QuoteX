"""追加这 50 条。已有规格的 23 条不改，5406ZL、5412ZL、7203dl 和 46538 到 46554 不改。"""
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
BATCH = "网络规格补采20261217-b63"
START = 3069
PAGE2510 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c02620067&docLocale=en_US"
SPEC2510 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c02622771&docLocale=en_US"
POE3500 = "https://ftp.hp.com/pub/networking/software/yl-zl-PoEPlanning-Aug2007-59918543.pdf"
INSTALL408 = "https://ftp.hp.com/pub/networking/software/408-Install-Mar07-59916250.pdf"
QS4200 = "https://cdn.cs.1worldsync.com/syndication/feeds/hp-ent/inline-content/6H/5/4/54E3944589AE0A28CD6B5BAAFAAC5827BF7B635F_source.PDF"
INSTALL5400 = "https://ftp.hp.com/pub/networking/software/5400zl-Install-Feb2007-59914741.pdf"
INSTALL8212 = "https://ftp.hp.com/pub/networking/software/8212zl-ChassisInstall-Aug2007-59918545.pdf"
PAGE1905 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c04338784&docLocale=en_US"
PAGE1950 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c04686146&docLocale=en_US&page=GUID-F3BA82F7-A27B-4C0C-A9CB-FA621616A624.html"
PERF1950 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c04686146&docLocale=en_US&page=GUID-1D900FBA-DF67-4851-9072-593C4A2C5AC1.html"
PHYS1950 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c04686146&docLocale=en_US&page=GUID-F8491EE4-7C42-439D-BE8C-3BECF321B672.html"
ELEC1950 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c04686146&docLocale=en_US&page=GUID-D3578A01-AB3D-45BD-9FA9-3822CCA0D7E1.html"
DS5420 = "https://extr-p-001.sitecorecontenthub.cloud/api/public/content/5420-Series-Data-Sheet?v=cf246124"
ZOL3PRO = "https://detail.zol.com.cn/1169/1168348/param.shtml"
ZOL836 = "https://detail.zol.com.cn/1150/1149738/param.shtml"
HP = "惠普&慧与/HP&HPE"
EX = "极进网络/Extreme"
HI = "极路由/HiWifi"
GB = "技嘉/GIGABYTE"
GT = "技腾/GETCK"
JS = "佳士达/JiaShiDa"
ZW = "捷赫/ZINWELL"
JCG = "捷希/JCG"
PDFS = {
    "408": ("网络-惠普/procurve-408-j4097c-install.pdf", INSTALL408),
    "3500": ("网络-惠普/procurve-3500yl-poe-planning.pdf", POE3500),
    "4200": ("网络-惠普/hp-4200vl-quickspecs.pdf", QS4200),
    "5400": ("网络-惠普/procurve-5400zl-install-2007.pdf", INSTALL5400),
    "8212": ("网络-惠普/procurve-8212zl-install.pdf", INSTALL8212),
    "5420": ("网络-极进/extreme-5420-series-datasheet.pdf", DS5420),
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, pdf=None, site="惠普"):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高", "source_kind": "官网",
        "source_name": site, "site": site,
    }


def third(standard_id, model, brand, url, summary, basis, fields, site):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "参数页标题就是这一款。", "confidence": "低", "source_kind": "三方",
        "source_name": site, "site": site,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def summit_miss(standard_id, model):
    return miss(standard_id, model, EX, zol(model),
                f"没有打开到标题正好是 {model} 的硬件小节。没有从名称里的数字猜口数，也没有抄别的 Summit。")


ROWS = [
    exact("NET-04262", "ProCurve Switch 2510-24(J9019B)", HP, PAGE2510,
          "24个百兆电口，2个双人格口；交换容量8.8Gbps；功耗20瓦",
          f"产品说明标题是 HP E2510-24 Switch (J9019B)。24个百兆电口，2个双人格口。交换容量8.8Gbps写在这一节。规格页 {SPEC2510} 同一列功耗20瓦。19英寸机架，没有写U。没有抄2510G。",
          [("接口", "端口", "24个10/100电口，2个双人格口，每个可作千兆电口或Mini-GBIC"),
           ("性能", "交换容量", "8.8Gbps"), ("电源", "功耗", "20瓦")]),
    exact("NET-04263", "ProCurve Switch 2510G-24(J9279A)", HP, PAGE2510,
          "20个千兆电口，4个双人格口；交换容量48Gbps；功耗48瓦",
          f"产品说明标题是 HP E2510-24G Switch (J9279A)。20个千兆电口，4个双人格口。交换容量48Gbps写在这一节。规格页 {SPEC2510} 同一列功耗48瓦。没有写U。没有抄2510-24的24个百兆口，也没有抄2510G-48。",
          [("接口", "端口", "20个10/100/1000电口，4个双人格口，每个可作千兆电口或Mini-GBIC"),
           ("性能", "交换容量", "48Gbps"), ("电源", "功耗", "48瓦")]),
    exact("NET-04264", "ProCurve Switch 2510G-48(J9280A)", HP, PAGE2510,
          "44个千兆电口，4个双人格口；交换容量96Gbps；功耗92瓦",
          f"产品说明标题是 HP E2510-48G Switch (J9280A)。44个千兆电口，4个双人格口。交换容量96Gbps写在这一节。规格页 {SPEC2510} 同一列功耗92瓦。没有写U。没有抄2510G-24。",
          [("接口", "端口", "44个10/100/1000电口，4个双人格口，每个可作千兆电口或Mini-GBIC"),
           ("性能", "交换容量", "96Gbps"), ("电源", "功耗", "92瓦")]),
    exact("NET-04265", "ProCurve Switch 3500yl-24G-PWR(J8692A)", HP, POE3500,
          "24个PoE千兆电口，其中4个双人格上联口；PoE预算398瓦",
          "PoE规划标题写的是 ProCurve Switch 3500yl-24G-PWR (J8692A)。24个PoE千兆电口，其中4个双人格上联口，mini-GBIC没有PoE。PoE预算398瓦供端口1到24。没有写整机功耗，也没有写U。可选模块上的口没有写成固定口。没有抄48口，也没有改规格46538。",
          [("接口", "端口", "24个PoE的10/100/1000电口，其中4个双人格千兆上联口"),
           ("电源", "PoE预算", "398瓦，供端口1到24")],
          pdf="3500"),
    exact("NET-04266", "ProCurve Switch 3500yl-48G-PWR(J8693A)", HP, POE3500,
          "48个PoE千兆电口，其中4个双人格上联口；PoE预算398瓦",
          "同一份PoE规划里 ProCurve Switch 3500yl-48G-PWR (J8693A) 这一条。48个PoE千兆电口，其中4个双人格上联口。PoE预算398瓦供端口1到48，并给每组24口留22瓦。没有写整机功耗，也没有写U。没有抄24口，也没有改规格46538。",
          [("接口", "端口", "48个PoE的10/100/1000电口，其中4个双人格千兆上联口"),
           ("电源", "PoE预算", "398瓦，供端口1到48")],
          pdf="3500"),
    exact("NET-04267", "ProCurve Switch 408(J4097C)", HP, INSTALL408,
          "8个百兆电口",
          "安装指导适用产品是 ProCurve Switch 408 (J4097C)。8个自适应百兆电口。高度4.0厘米，没有写U。电气写的是直流12到13伏，没有写成整机功耗。",
          [("接口", "端口", "8个10/100电口")],
          pdf="408"),
    exact("NET-04268", "ProCurve Switch 4202vl-72(J8772B)", HP, QS4200,
          "72个百兆电口，2个开放模块槽；交换容量33.6Gbps；最大功耗630瓦；高度3U",
          "QuickSpecs标题是 HP 4202-72 vl Switch (J8772B)。72个百兆电口，2个开放模块槽。交换容量33.6Gbps，最大功耗630瓦，高度3U都写在这一节。最多120口是加模块后的上限，没有写成固定口。没有抄4204或4208。",
          [("接口", "端口", "72个10/100电口，2个开放模块槽"),
           ("性能", "交换容量", "33.6Gbps"), ("电源", "功耗", "最大功耗630瓦"),
           ("物理", "高度", "3U")],
          pdf="4200"),
    exact("NET-04269", "ProCurve Switch 4204vl-48GS(J9064A)", HP, QS4200,
          "44个千兆电口，4个SFP槽，2个开放模块槽；交换容量38.4Gbps；最大功耗630瓦；高度3U",
          "QuickSpecs标题是 HP 4204-44G-4SFP vl Switch (J9064A)。44个千兆电口，4个SFP槽，2个开放模块槽。交换容量38.4Gbps，最大功耗630瓦，高度3U都写在这一节。随机带的24口和20口模块已经算进这44口。没有抄72口或96口。",
          [("接口", "端口", "44个10/100/1000电口，4个SFP槽，2个开放模块槽"),
           ("性能", "交换容量", "38.4Gbps"), ("电源", "功耗", "最大功耗630瓦"),
           ("物理", "高度", "3U")],
          pdf="4200"),
    exact("NET-04270", "ProCurve Switch 4208vl-96(J8775B)", HP, QS4200,
          "96个百兆电口，4个开放模块槽；交换容量76.8Gbps；最大功耗630瓦；高度5U",
          "QuickSpecs标题是 HP 4208-96 vl Switch (J8775B)。预装4个24口百兆模块，共96个百兆电口，另有4个开放模块槽。交换容量76.8Gbps，最大功耗630瓦，高度5U都写在这一节。最多192口是加模块后的上限，没有写成固定口。没有抄72口或44口。",
          [("接口", "端口", "96个10/100电口，4个开放模块槽"),
           ("性能", "交换容量", "76.8Gbps"), ("电源", "功耗", "最大功耗630瓦"),
           ("物理", "高度", "5U")],
          pdf="4200"),
    exact("NET-04271", "ProCurve Switch 5406zl(J8697A)", HP, INSTALL5400,
          "6个开放模块槽，出厂不带电源",
          "安装指导写 ProCurve Switch 5406zl 是开放的6槽机箱 (J8697A)，出厂不带电源。模块上的口没有写成固定口。没有抄5412zl的12槽，没有并进不带J号的5406ZL，也没有抄5400R。",
          [("接口", "槽位", "6个开放模块槽，出厂不带电源模块")],
          pdf="5400"),
    exact("NET-04272", "ProCurve Switch 5412zl(J8698A)", HP, INSTALL5400,
          "12个开放模块槽",
          "同一份安装指导写 ProCurve Switch 5412zl 是开放的12槽机箱 (J8698A)。96口那一款是另一个套装。模块上的口没有写成固定口。没有抄5406zl的6槽，没有并进不带J号的5412ZL，也没有抄5400R。",
          [("接口", "槽位", "12个开放模块槽")],
          pdf="5400"),
    exact("NET-04273", "ProCurve Switch 8212zl(J8715A)", HP, INSTALL8212,
          "12个交换模块槽",
          "8212zl安装指导写基座系统是 J8715A，有12个槽可装zl交换模块。高度写的是厘米，没有写U。电源模块的输出功率没有写成整机功耗。没有把这12槽写回规格46551。",
          [("接口", "槽位", "12个zl交换模块槽")],
          pdf="8212"),
    exact("NET-04274", "V1905-24(JD990A)", HP, PAGE1905,
          "24个百兆电口，2个双人格千兆口，1个串口；交换容量8.8Gbps；高度1U",
          "规格表第一列是 HPE 1905-24 Switch (JD990A)。24个百兆电口，2个双人格千兆口，1个串口。交换容量8.8Gbps。尺寸写了1U。电气表没有给这一列单独的瓦数。没有抄48口和PoE那两列。",
          [("接口", "端口", "24个10/100电口，2个双人格10/100/1000口，1个串口"),
           ("性能", "交换容量", "8.8Gbps"), ("物理", "高度", "1U")]),
    exact("NET-04276", "1950-24G-2SFP+-2XGT", HP, PAGE1950,
          "24个千兆电口，2个SFP+，2个万兆电口；交换容量128Gbps；最大功耗34瓦；高度1U",
          f"系统规格列是 HPE OfficeConnect 1950 24G 2SFP+ 2XGT Switch (JG960A)。24个千兆电口，2个固定SFP+，2个万兆电口。性能页 {PERF1950} 同一列交换容量128Gbps。电气页 {ELEC1950} 同一列最大功耗34瓦，PoE是N/A。物理页 {PHYS1950} 同一列写了1U。没有抄48口、PoE型号和1920S。",
          [("接口", "端口", "24个10/100/1000电口，2个SFP+，2个1/10GBASE-T电口"),
           ("性能", "交换容量", "128Gbps"), ("电源", "功耗", "最大功耗34瓦"),
           ("物理", "高度", "1U")]),
    miss("NET-04279", "Black Diamond Extreme8860", EX, zol("Black Diamond Extreme8860"),
         "没有打开到标题是 Black Diamond Extreme8860 的槽位小节。没有抄8806或8810。"),
    miss("NET-04280", "Black Diamond ExtremeX8", EX, zol("Black Diamond ExtremeX8"),
         "没有打开到标题是 Black Diamond ExtremeX8 的硬件小节。没有并进已有规格的 Black Diamond X8。"),
    miss("NET-04282", "NX-7510-100R0-WR", EX, zol("NX-7510-100R0-WR"),
         "价目表只有 NX 7510 Integrated Services Platform 这一行，没有口数。没有把它写成交换机。"),
    exact("NET-04283", "5420F-24T-4XE", EX, DS5420,
          "24个千兆电口，4个SFP+，2个堆叠口；交换容量208Gbps；功耗最小24瓦、最大62瓦",
          "极进5420数据表接口一节的型号是 5420F-24T-4XE。24个千兆电口，4个SFP+，2个堆叠/SFP-DD口，另有1个带外管理口和串口。交换容量208Gbps。功耗最小24瓦、最大62瓦写在这一行。120瓦是电源模块额定值，没有写成整机功耗。高度是毫米，没有写U。没有抄24P。",
          [("接口", "端口", "24个10/100/1000电口，4个1/10G SFP+，2个堆叠/SFP-DD口，1个带外管理口，1个RJ-45串口"),
           ("性能", "交换容量", "208Gbps"), ("电源", "功耗", "最小24瓦，最大62瓦")],
          pdf="5420", site="极进"),
    miss("NET-04284", "97008-X460-48t", EX, zol("97008-X460-48t"),
         "价目表里 97008-X460-48T 是 Summit X460-48T 的上门保修，不是交换机。没有把48口抄过来，也没有改名。"),
    miss("NET-04285", "97404-X450a-24t", EX, zol("97404-X450a-24t"),
         "没有打开到标题正好是 97404-X450a-24t 的硬件小节。没有从24t猜口数。"),
    summit_miss("NET-04286", "Summit 1i TX"),
    summit_miss("NET-04287", "summit 200-48"),
    summit_miss("NET-04288", "Summit 400-24p"),
    summit_miss("NET-04289", "Summit 400-24t"),
    summit_miss("NET-04290", "Summit 400-48t"),
    summit_miss("NET-04291", "Summit 48si"),
    miss("NET-04292", "Summit X460", EX, zol("Summit X460"),
         "没有打开到极进官网的 Summit X460 系列页。没有从 X460-48t 或 X440-G2-48p 编口数。"),
    summit_miss("NET-04293", "Summit-670X-48x"),
    miss("NET-04294", "X440-G2-48p", EX, zol("X440-G2-48p"),
         "官网表的型号是 X440-G2-48p-10GE4，不是 X440-G2-48p。没有把带10GE4的口数抄过来。"),
    third("NET-04296", "3Pro(C312B)", HI, ZOL3PRO,
          "1个千兆WAN口，2个千兆LAN口",
          "中关村参数页标题是极路由3Pro(C312B)。1个千兆WAN口，2个千兆LAN口。DC 12伏1.5安是适配器，没有写成整机功耗。尺寸是毫米，没有写U。没有抄别的极路由。",
          [("接口", "端口", "1个10/100/1000 WAN口，2个10/100/1000 LAN口")],
          site="中关村在线"),
    miss("NET-04299", "Enjoy 1200", HI, zol("极路由 Enjoy 1200"),
         "没有打开到标题正好是 Enjoy 1200 的参数页。没有抄别的极路由。"),
    miss("NET-04302", "HC5761", HI, zol("极路由 HC5761"),
         "没有打开到标题正好是 HC5761 的参数页。没有抄已经有规格的 HC 型号。"),
    miss("NET-04305", "极X", HI, zol("极路由 极X"),
         "没有打开到标题正好是极X的参数页。没有抄别的极路由。"),
    miss("NET-04306", "极贰", HI, zol("极路由 极贰"),
         "没有打开到标题正好是极贰的参数页。没有抄别的极路由。"),
    miss("NET-04307", "极壹(HC6361)", HI, zol("极路由 极壹 HC6361"),
         "没有打开到标题正好是极壹(HC6361)的参数页。没有抄极壹S。"),
    miss("NET-04309", "极壹S(HC5661)", HI, zol("极路由 极壹S HC5661"),
         "没有打开到标题正好是极壹S(HC5661)的参数页。没有抄硬盘版，也没有抄已经有规格的 HC5661A。"),
    miss("NET-04310", "极壹S硬盘版", HI, zol("极路由 极壹S硬盘版"),
         "没有打开到标题正好是极壹S硬盘版的参数页。没有抄极壹S和USB版。"),
    miss("NET-04315", "GN-AP05G", GB, zol("技嘉 GN-AP05G"),
         "没有打开到标题正好是 GN-AP05G 的参数页。没有抄别的 GN 型号。"),
    miss("NET-04316", "GN-B41G", GB, zol("技嘉 GN-B41G"),
         "没有打开到标题正好是 GN-B41G 的参数页。没有抄别的 GN 型号。"),
    miss("NET-04317", "GN-B49G", GB, zol("技嘉 GN-B49G"),
         "没有打开到标题正好是 GN-B49G 的参数页。没有抄别的 GN 型号。"),
    miss("NET-04321", "GETCK3500-C22A-C", GT, zol("GETCK3500-C22A-C"),
         "没有打开到标题正好是 GETCK3500-C22A-C 的硬件小节。"),
    miss("NET-04322", "GETCK3500-R7610-E", GT, zol("GETCK3500-R7610-E"),
         "没有打开到标题正好是 GETCK3500-R7610-E 的硬件小节。没有抄 C22A。"),
    miss("NET-04323", "GS-3850X-48FX-S", GT, zol("GS-3850X-48FX-S"),
         "没有打开到标题正好是 GS-3850X-48FX-S 的硬件小节。没有从48猜口数。"),
    miss("NET-04325", "KW58293", JS, zol("佳士达 KW58293"),
         "没有打开到标题正好是 KW58293 的硬件小节。没有抄已经有规格的 KW5802U。"),
    miss("NET-04326", "PWQ-5101", ZW, zol("捷赫 PWQ-5101"),
         "没有打开到官网型号就是 PWQ-5101 的硬件小节。没有把白色和套装并进来。"),
    miss("NET-04327", "PWQ-5101(白色)", ZW, zol("捷赫 PWQ-5101 白色"),
         "没有打开到写明白色只是外观、型号仍是 PWQ-5101 的官网页。没有并进 PWQ-5101。"),
    miss("NET-04328", "PWQ-5101R(500M路由+无线AP套装)", ZW, zol("捷赫 PWQ-5101R"),
         "没有打开到这一套装自己的硬件小节。套装没有并进 PWQ-5101。"),
    third("NET-04329", "JHR-AC836M", JCG, ZOL836,
          "1个百兆WAN口，4个百兆LAN口，1个USB口",
          "中关村参数页标题是 JCG JHR-AC836M。1个百兆WAN口，4个百兆LAN口，1个USB口。DC 12伏1安是适配器。没有抄 AC836PRO。",
          [("接口", "端口", "1个10/100 WAN口，4个10/100 LAN口，1个USB口")],
          site="中关村在线"),
    miss("NET-04331", "JHR-AC845", JCG, zol("捷希 JHR-AC845"),
         "没有打开到标题正好是 JHR-AC845 的参数页。没有抄 AC848Q。"),
    miss("NET-04334", "JHR-AC876M", JCG, zol("捷希 JHR-AC876M"),
         "没有打开到标题正好是 JHR-AC876M 的参数页。没有抄 AC860M。"),
]


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (relative, url) in PDFS.items():
        dests = [ROOT / "data" / "device_specs" / "pdfs" / relative, MAIN_PDF / relative]
        for dest in dests:
            dest.parent.mkdir(parents=True, exist_ok=True)
        target = dests[0]
        if not target.exists() or target.stat().st_size < 1000:
            urllib.request.urlretrieve(url, target)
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
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports, item.is_archived,
    )


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    urls: dict[str, int] = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + row.get("summary", "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
    if seen != [f"NET-{n:05d}" for n in (
        4262, 4263, 4264, 4265, 4266, 4267, 4268, 4269, 4270, 4271, 4272, 4273, 4274, 4276,
        4279, 4280, 4282, 4283, 4284, 4285, 4286, 4287, 4288, 4289, 4290, 4291, 4292, 4293, 4294,
        4296, 4299, 4302, 4305, 4306, 4307, 4309, 4310, 4315, 4316, 4317, 4321, 4322, 4323, 4325,
        4326, 4327, 4328, 4329, 4331, 4334,
    )]:
        raise RuntimeError(seen)
    if counts != {"完全匹配": 15, "三方": 2, "仍未找到": 33} or len(ROWS) != 50:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 41:
        raise RuntimeError("fields")
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(urls)


def apply(db: Session, pdfs: dict[str, str]) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46554:
        raise RuntimeError("spec id")
    frozen = {}
    for spec_id in range(46538, 46555):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    kept = {
        "NET-04232": ("ProCurve 5406ZL", None, None, None),
        "NET-04233": ("ProCurve 5412ZL", None, None, None),
        "NET-04261": ("ProCurve Secure Router 7203dl(J8753A)", None, None, None),
        "NET-04258": ("ProCurve MSM710", "ProCurve MSM 710", "2个千兆电口，1个RS-232控制口", 46552),
        "NET-04259": ("ProCurve MSM760", "ProCurve MSM 760", "2个千兆电口，1个串口", 46553),
        "NET-04260": ("ProCurve Secure Router 7102dl(J8752A)", None, "基座以太网口 Eth 0/1、Eth 0/2，前面板 DB-9 Console；Slots 1 和 2 是槽", 46554),
    }
    for standard_id, expected in kept.items():
        item = one(db, standard_id)
        if (item.model, item.alias, item.spec_summary, item.spec_product_id) != expected:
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
    if len(new_ids) != 17 or new_ids[0] <= 46554 or new_ids != list(range(new_ids[0], new_ids[0] + 17)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != row["model"] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46554:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in {row["standard_id"] for row in ROWS if row["fields"]}:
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
    detail, params = wb["明细"], wb["参数明细"]
    if detail.cell(3068, 2).value != "NET-04261" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if wb["待核"].max_row != 225 or wb["三方来源"].max_row != 451 or wb["并入别名"].max_row != 37 or params.max_row != 7714:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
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
    if detail.cell(3068, 2).value != "NET-04261" or detail.cell(START, 2).value != "NET-04262" or detail.cell(3118, 2).value != "NET-04334":
        raise SystemExit("追加不对")
    if detail.cell(3119, 2).value:
        raise SystemExit("多了一行")
    if wb["待核"].max_row != 225 or wb["三方来源"].max_row != 451 or wb["并入别名"].max_row != 37 or params.max_row != 7755:
        raise SystemExit(params.max_row)
    detail.auto_filter.ref = "A1:P3118"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 15，系列级参数 0，三方 2，仍未找到 33，待核 0，并入别名 0。5406zl 和 5412zl 只写了各自的槽，没有并进不带 J 号的型号。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 15, 0, 2, 33, 0, 0)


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

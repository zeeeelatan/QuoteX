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
BATCH = "网络规格补采20261217-b89"
START = 4319
RUIJIE = "锐捷/RuiJie"
ZOL = "中关村在线"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46950))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893]
P_DA = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/ap520da/"
P_520I = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/520i/"
P_630CD = "https://www.ruijie.com.cn/cp/wx-swap/630cd/"
P_630IDA = "https://www.ruijie.com.cn/cp/wx-swap/630ida/"
P_630L = "https://www.ruijie.com.cn/cp/wx-swap/ap630l/"
P_720A = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/ap720a/"
P_720I = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/ap720i/"
P_720L = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/720l/"
P_730TR = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/ap730tr/"
P_730L = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/ap730l/"
P_820A = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/ap820a/"
P_820L = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/ap820l/"
P_ES = "https://www-file.ruijie.com.cn/Fu/Article/afc067e6-d0f2-443d-bb04-53871b0a01d4/v0/%E7%9D%BF%E6%98%93%E4%BA%A7%E5%93%81%E4%B8%80%E6%9C%AC%E9%80%9A/%E7%9D%BF%E6%98%93%E4%BA%A7%E5%93%81%E4%B8%80%E6%9C%AC%E9%80%9A/2020032816102800001.html"
P_ES_OLD = "https://www-file.ruijie.com.cn/Fu/Article/d3046411-abda-4456-903c-b8d7c00970cd/v0/%E9%94%90%E6%8D%B7SMB%20%E6%98%93%E7%BD%91%E7%BB%9C%E7%B3%BB%E5%88%97%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A/%E9%94%90%E6%8D%B7SMB%20%E6%98%93%E7%BD%91%E7%BB%9C%E7%B3%BB%E5%88%97%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A/2018091602542200028.html"
P_EG = "https://www.ruijie.com.cn/fw/xw/94519/"
PDFS = {}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974", "NET-06002",
)
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"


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


def ap(port, rate, power):
    return [("接口", "端口", port), ("无线", "无线速率", rate), ("电源", "设备功耗", power)]


def sw(port, cap, power):
    return [("接口", "端口", port), ("性能", "交换容量", cap), ("电源", "设备功耗", power)]


ROWS = [
    exact("NET-06044", "RG-AP520(DA)", P_DA,
          "2个10/100/1000M以太网口（其中1个支持PoE受电），1个USB 2.0口，1个RJ45 console口；2.4GHz 300Mbps，5GHz 867Mbps；设备功耗12.95W",
          "锐捷产品页规格栏标题是 RG-AP520(DA)。业务端口是2个10/100/1000Base-T，其中一个支持PoE受电，另有1个USB 2.0。管理端口是1个RJ45 console。无线2.4GHz 300Mbps、5GHz 867Mbps，相加是1.167Gbps，没有写成网口。工作功率12.95W。20dBm是发射功率，DC 48V是本地供电，都没有当成整机功耗。毫米不是机箱高度。没有把 RG-AP520(DA)-bracket 的挂架写成网口，也没有抄 RG-AP520-I 或 RG-AP520(BT)。机架高度仍空。",
          ap("2个10/100/1000M以太网口（其中1个支持PoE受电），1个USB 2.0口，1个RJ45 console口", "2.4GHz 300Mbps，5GHz 867Mbps", "12.95W")),
    miss("NET-06045", "RG-AP520(DA)-bracket", P_DA,
         "订货行标题是 RG-AP520(DA)-bracket，写的是可调节挂架，没有端口表。没有把挂架写成网口，也没有抄 RG-AP520(DA) 的2个千兆口。" + MISS),
    exact("NET-06046", "RG-AP520-I", P_520I,
          "2个10/100/1000M以太网口（其中1个支持PoE受电），1个USB 2.0口，1个RJ45 console口；2.4GHz 300Mbps，5GHz 867Mbps；设备功耗最大12.95W",
          "锐捷产品页规格栏标题是 RG-AP520-I。业务端口是2个10/100/1000Base-T，其中一个支持PoE受电，另有1个预留USB 2.0。管理端口是1个RJ45 console。无线2.4GHz 300Mbps、5GHz 867Mbps，相加是1.167Gbps，没有写成网口。整机功率最大12.95W。20dBm是发射功率，DC 48V是本地供电，都没有当成整机功耗。没有抄 RG-AP520(DA)。机架高度仍空。",
          ap("2个10/100/1000M以太网口（其中1个支持PoE受电），1个USB 2.0口，1个RJ45 console口", "2.4GHz 300Mbps，5GHz 867Mbps", "最大12.95W")),
    miss("NET-06047", "RG-AP530-I V2", "https://www.ruijie.com.cn/fw/wd/41548/", "安装手册目录点了 RG-AP530-I V2，正文没有打开。V2没有去掉，没有从530猜口数。" + MISS),
    gone("NET-06048", "RG-AP620-H", "没有标题正好是 RG-AP620-H 的端口列。H没有去掉，没有从620猜口数，也没有抄 RG-AP630(CD)。" + MISS),
    exact("NET-06049", "RG-AP630(CD)", P_630CD,
          "1个10/100/1000M口（支持PoE受电，与1个SFP复用），1个RJ45 console口；2.4GHz 300Mbps，5GHz 867Mbps；设备功耗小于12.95W",
          "锐捷产品页规格表列标题是 RG-AP630(CD)。这一列业务端口是1个RJ45 console、1个10/100/1000M ETH1/PoE，另有1个SFP与ETH1复用，没有把复用光口写成多出来的固定口。速率是2.4GHz 300Mbps、5GHz 867Mbps，相加是1.167Gbps，没有写成网口。整机功耗小于12.95W。27dBm是发射功率，没有当成整机功耗。没有抄 IDA 列的ETH2和小于25W。机架高度仍空。",
          ap("1个10/100/1000M口（支持PoE受电，与1个SFP复用），1个RJ45 console口", "2.4GHz 300Mbps，5GHz 867Mbps", "小于12.95W")),
    gone("NET-06050", "RG-AP630(CE)", "没有标题正好是 RG-AP630(CE) 的端口列。没有抄 RG-AP630(CD)。" + MISS),
    exact("NET-06051", "RG-AP630(IDA)", P_630IDA,
          "1个10/100/1000M口（支持PoE受电，与1个SFP复用），1个10/100/1000M口，1个RJ45 console口；2.4GHz 450Mbps，5GHz 1.3Gbps；设备功耗小于25W",
          "锐捷产品页规格表列标题是 RG-AP630(IDA)。这一列业务端口是1个RJ45 console、1个10/100/1000M ETH1/PoE、1个与ETH1复用的SFP、1个10/100/1000M ETH2。N型射频口不是网口。速率是2.4GHz 450Mbps、5GHz 1.3Gbps，相加是1.75Gbps，没有写成网口。整机功耗小于25W。没有抄 CD 列。机架高度仍空。",
          ap("1个10/100/1000M口（支持PoE受电，与1个SFP复用），1个10/100/1000M口，1个RJ45 console口", "2.4GHz 450Mbps，5GHz 1.3Gbps", "小于25W")),
    gone("NET-06052", "RG-AP630(IDA2)", "没有标题正好是 RG-AP630(IDA2) 的端口列。IDA2没有去掉，没有抄 RG-AP630(IDA)。" + MISS),
    exact("NET-06053", "RG-AP630(IODA)", P_630IDA,
          "1个10/100/1000M口（支持PoE受电，与1个SFP复用），1个10/100/1000M口，1个RJ45 console口；2.4GHz 450Mbps，5GHz 1.3Gbps；设备功耗小于25W",
          "锐捷产品页规格表列标题是 RG-AP630(IODA)。这一列的业务端口、1.75Gbps和小于25W与旁边 IDA 列写在同一格，数字没有另外一版。天线是内置全向，N型射频口不是网口。没有抄 CD 列的1.167Gbps和小于12.95W。机架高度仍空。",
          ap("1个10/100/1000M口（支持PoE受电，与1个SFP复用），1个10/100/1000M口，1个RJ45 console口", "2.4GHz 450Mbps，5GHz 1.3Gbps", "小于25W")),
    gone("NET-06054", "RG-AP630-A", "没有标题正好是 RG-AP630-A 的端口列。A没有去掉，没有抄 RG-AP630(CD) 或 RG-AP630-L。" + MISS),
    exact("NET-06055", "RG-AP630-L", P_630L,
          "1个10/100/1000M上联口，1个console口；2.4GHz 300Mbps，5GHz 867Mbps；设备功耗小于12.95W",
          "锐捷产品页规格栏标题是 RG-AP630-L。业务端口是1个10/100/1000Base-T上联口，管理端口是1个console口。无线2.4GHz 300Mbps、5GHz 867Mbps，相加是1.167Gbps，没有写成网口。整机功率小于12.95W。26dBm是发射功率，没有当成整机功耗。蓝牙串口只写了V2.00增加，没有当成网口。没有抄 RG-AP630(CD)。机架高度仍空。",
          ap("1个10/100/1000M上联口，1个console口", "2.4GHz 300Mbps，5GHz 867Mbps", "小于12.95W")),
    gone("NET-06058", "RG-AP710-A", "没有标题正好是 RG-AP710-A 的端口列。没有抄 RG-AP720-A。" + MISS),
    exact("NET-06059", "RG-AP720-A", P_720A,
          "2个10/100/1000M以太网口（PoE/LAN1支持PoE受电），1个RJ45 console口；2.4GHz 300Mbps，5GHz 867Mbps；设备功耗12.95W",
          "锐捷产品页接口规格栏标题是 RG-AP720-A。固化业务接口是2个10/100/1000Base-T，其中PoE/LAN1支持PoE受电。固化管理接口是1个RJ45 console。页首千兆口乘2和这2个口一致。无线2.4GHz 300Mbps、5GHz 867Mbps，相加是1.167Gbps，没有写成网口。整机最大功耗12.95W。12V/1.5A是输入，没有当成整机功耗。没有抄 RG-AP720-I 或 RG-AP720-L。机架高度仍空。",
          ap("2个10/100/1000M以太网口（PoE/LAN1支持PoE受电），1个RJ45 console口", "2.4GHz 300Mbps，5GHz 867Mbps", "12.95W")),
    exact("NET-06060", "RG-AP720-I", P_720I,
          "2个10/100/1000M以太网口（LAN1支持PoE受电，LAN2可对外供电），1个console口，1个USB 3.0口；2.4GHz 400Mbps（扩展模式700Mbps），5GHz 867Mbps（扩展模式1734Mbps）；单机小于12.95W，扩展小于20W",
          "锐捷产品页规格栏标题是 RG-AP720-I。业务端口是2个10/100/1000Base-T，LAN1支持PoE受电，LAN2可对外供电，另有1个console口和1个USB 3.0。无线单机是2.4GHz 400Mbps、5GHz 867Mbps，扩展模式是700Mbps和1734Mbps，页面按模式分开写，没有写成网口。整机功率单机小于12.95W，扩展模式小于20W。DC 48V是本地供电，没有当成整机功耗。没有抄 RG-AP720-A 或 RG-AP720-L。机架高度仍空。",
          ap("2个10/100/1000M以太网口（LAN1支持PoE受电，LAN2可对外供电），1个console口，1个USB 3.0口", "2.4GHz 400Mbps（扩展模式700Mbps），5GHz 867Mbps（扩展模式1734Mbps）", "单机小于12.95W，扩展小于20W")),
    review("NET-06061", "RG-AP720-L", P_720L,
           "锐捷产品页把 AP720-L V1.xx 和 V2.xx 分列。固化业务接口都是1个10/100/1000Base-T，整机最大功耗都是12.95W。固化管理接口V1是Micro USB console，V2是RJ45 console。管理口对不上，整条待核。没有抄 RG-AP720-A 或 RG-AP720-I。"),
    exact("NET-06062", "RG-AP730(TR)", P_730TR,
          "2个10/100/1000M以太网口（LAN1支持PoE受电，LAN2可对外供电），1个USB口，1个console口；2.4GHz 400Mbps加两个5GHz各867Mbps，或三个5GHz各867Mbps；设备功耗小于25.5W",
          "锐捷产品页规格栏型号是 RG-AP730(TR)。业务端口是2个10/100/1000Base-T，LAN1支持PoE受电，LAN2可对外供电，另有1个USB口和1个console口。规格表按工作模式写2.4GHz 400Mbps加两个5GHz各867Mbps，或三个5GHz各867Mbps。2.13Gbps和2.6Gbps是这两组相加后的约数，特性条的2600Mbps对应后一组，没有另外一个对不上的口数。无线没有写成网口。整机功率小于25.5W。DC 48V/0.6A是输入，没有当成整机功耗。没有抄 RG-AP730-L。机架高度仍空。",
          ap("2个10/100/1000M以太网口（LAN1支持PoE受电，LAN2可对外供电），1个USB口，1个console口", "2.4GHz 400Mbps，5GHz 867Mbps，5GHz 867Mbps；或三个5GHz各867Mbps", "小于25.5W")),
    exact("NET-06063", "RG-AP730-L", P_730L,
          "1个10/100/1000M以太网口，1个console口；2.4GHz 400Mbps，5GHz 867Mbps，5GHz 867Mbps；设备功耗小于25.5W",
          "锐捷产品页规格栏标题是 RG-AP730-L。业务端口是1个10/100/1000Base-T，管理端口是1个console口。同一句写双5G最高1.73Gbps、整机2.13Gbps，括号是400+867+867，按这三档写入，没有另外一个对不上的口数。无线没有写成网口。整机功率小于25.5W。没有抄 RG-AP730(TR)。机架高度仍空。",
          ap("1个10/100/1000M以太网口，1个console口", "2.4GHz 400Mbps，5GHz 867Mbps，5GHz 867Mbps", "小于25.5W")),
    miss("NET-06064", "RG-AP740-I(C)", "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/ap740i/", "打开的产品页标题是 RG-AP740-I，不是 RG-AP740-I(C)。括号里的C没有去掉，没有把 RG-AP740-I 的2个千兆口抄过来。" + MISS),
    exact("NET-06065", "RG-AP820-A", P_820A,
          "1个10/100/1000M以太网口，1个console口；2.4GHz 575Mbps，5GHz 1.2Gbps；设备功耗小于12.95W",
          "锐捷产品页规格栏标题是 RG-AP820-A。业务端口是1个10/100/1000Base-T，管理端口是1个console口。无线2.4GHz 0.575Gbps、5GHz 1.2Gbps，相加是1.775Gbps，没有写成网口。整机功率小于12.95W。没有抄 RG-AP820-L。机架高度仍空。",
          ap("1个10/100/1000M以太网口，1个console口", "2.4GHz 575Mbps，5GHz 1.2Gbps", "小于12.95W")),
    exact("NET-06066", "RG-AP820-L", P_820L,
          "1个10/100/1000M以太网口，1个console口；2.4GHz 575Mbps，5GHz 1.2Gbps；设备功耗小于12.95W",
          "锐捷产品页规格栏标题是 RG-AP820-L。业务端口是1个10/100/1000Base-T，管理端口是1个console口。无线2.4GHz 0.575Gbps、5GHz 1.2Gbps，相加是1.775Gbps，没有写成网口。整机功率小于12.95W。蓝牙不是网口。没有抄 RG-AP820-A。机架高度仍空。",
          ap("1个10/100/1000M以太网口，1个console口", "2.4GHz 575Mbps，5GHz 1.2Gbps", "小于12.95W")),
    gone("NET-06069", "RG-AP850(DA)-bracket", "没有标题正好是 RG-AP850(DA)-bracket 的端口列。bracket没有去掉，没有把支架写成网口，也没有抄 RG-AP850(DA)。" + MISS),
    gone("NET-06073", "RG-AS224GT", "没有标题正好是 RG-AS224GT 的端口列。没有从224猜口数，也没有抄 RG-AS224GTP 或 RG-AS224T。" + MISS),
    gone("NET-06074", "RG-AS224GTP", "没有标题正好是 RG-AS224GTP 的端口列。P没有去掉，没有抄 RG-AS224GT。" + MISS),
    gone("NET-06075", "RG-AS224T", "没有标题正好是 RG-AS224T 的端口列。T没有去掉，没有抄 RG-AS224GT。" + MISS),
    gone("NET-06076", "RG-AS248GT", "没有标题正好是 RG-AS248GT 的端口列。没有从248猜口数，也没有抄 RG-AS248T。" + MISS),
    gone("NET-06077", "RG-AS248T", "没有标题正好是 RG-AS248T 的端口列。没有抄 RG-AS248GT。" + MISS),
    gone("NET-06078", "RG-AS324GF", "没有标题正好是 RG-AS324GF 的端口列。F没有去掉，没有从324猜口数，也没有抄 RG-AS324GT。" + MISS),
    gone("NET-06079", "RG-AS324GT", "没有标题正好是 RG-AS324GT 的端口列。没有抄 RG-AS324GF。" + MISS),
    gone("NET-06080", "RG-AS348GT", "没有标题正好是 RG-AS348GT 的端口列。没有从348猜口数，也没有抄 RG-AS324GT。" + MISS),
    gone("NET-06081", "RG-DS5730-24GT4SFP-L", "没有标题正好是 RG-DS5730-24GT4SFP-L 的端口列。没有从24或4猜口数，也没有抄带P的那一款。" + MISS),
    gone("NET-06082", "RG-DS5730-24GT4SFP-P-L", "没有标题正好是 RG-DS5730-24GT4SFP-P-L 的端口列。P-L没有并进不带P的型号。" + MISS),
    gone("NET-06083", "RGDS573024GT4XSS", "没有标题正好是 RGDS573024GT4XSS 的端口列。没有连字符，没有并进带连字符的 RG-DS5730 型号。" + MISS),
    gone("NET-06084", "RG-DS5730-48GT4SFP-L", "没有标题正好是 RG-DS5730-48GT4SFP-L 的端口列。没有从48猜口数，也没有抄24口那一款。" + MISS),
    gone("NET-06085", "RG-DS5750-28GT4XS-E", "没有标题正好是 RG-DS5750-28GT4XS-E 的端口列。没有从28或4猜口数，也没有抄 RG-DS5730。" + MISS),
    miss("NET-06087", "RG-EAP102 V2", "https://image.ruijie.com.cn/Upload/Article/38199cb1-099a-45ac-8cb6-aeb1b6c3bfe5/%E7%9D%BF%E6%98%93%E4%BA%A7%E5%93%81%E4%B8%80%E6%9C%AC%E9%80%9A/2020032815473100001.html", "打开的产品页标题是 RG-EAP102，不是 RG-EAP102 V2。V2没有去掉，没有抄 RG-EAP101，也没有抄不带V2的口数。" + MISS),
    gone("NET-06088", "RG-EAP102(F)", "没有标题正好是 RG-EAP102(F) 的端口列。括号里的F没有去掉，没有并进 RG-EAP102 V2，也没有抄 RG-EAP101。" + MISS),
    gone("NET-06089", "RG-EAP162(G)", "没有标题正好是 RG-EAP162(G) 的端口列。没有抄 RG-EAP212(G) 或 RG-EAP201。" + MISS),
    gone("NET-06092", "RG-EAP212(G)", "没有标题正好是 RG-EAP212(G) 的端口列。没有抄 RG-EAP162(G)、RG-EAP262(G) 或 RG-EAP202。" + MISS),
    miss("NET-06093", "RG-EAP262(G)", "https://www.ruijie.com.cn/fw/wd/87056/", "安装手册目录点了 RG-EAP262(G)，正文没有打开。没有抄 RG-EAP212(G)。" + MISS),
    review("NET-06097", "RG-EG210G-P", P_EG,
           "锐捷退市公告写整机10个千兆以太网口，同一句又写固化1个WAN口、3个LAN/WAN可切换口以及8个802.3af/at千兆PoE电口。1加3加8和10对不上，整条待核。指标表这一列只写70W PoE输出，没有单独的口数可以留下。没有抄 RG-EG210G-P-E、RG-EG105G V2、RG-EG105G-P、RG-EG205G 或 RG-EG105GW。"),
    exact("NET-06099", "RG-ES05", P_ES,
          "5个10/100M电口；交换容量1Gbps；设备功耗小于等于2.5W",
          "2020年锐捷实施一本通的列标题是 RG-ES05，写5个10/100M电口、交换容量1Gbps、最大功耗小于等于2.5W。2018年同一列的背板带宽也是1Gbps，口数和功耗一致，按页面写成10/100M，没有加成10/100/1000。外置DC 5.0V是适配器，没有当成整机功耗。没有从05猜口数，也没有抄 RG-ES05G。交换容量只写在规格正文。机架高度仍空。",
          sw("5个10/100M电口", "1Gbps", "小于等于2.5W")),
    review("NET-06100", "RG-ES05G", P_ES,
           "2020年实施一本通列标题 RG-ES05G 写交换容量10Gbps、5个10/100/1000M电口。2018年同一列写背板带宽16Gbps。两个交换容量对不上，整条待核。没有从05猜口数，也没有抄 RG-ES05。手册：" + P_ES_OLD),
    review("NET-06101", "RG-ES08", P_ES,
           "2020年实施一本通列标题 RG-ES08 写外置DC 5.0V/600mA，2018年同一列写外置DC 9.0V/600mA。口数都是8个10/100M，交换容量都是1.6Gbps，适配器电压对不上，整条待核。没有抄 RG-ES08G。手册：" + P_ES_OLD),
    exact("NET-06102", "RG-ES08G", P_ES,
          "8个10/100/1000M电口；交换容量16Gbps；设备功耗小于等于2.5W",
          "2020年锐捷实施一本通的列标题是 RG-ES08G，写8个10/100/1000M电口、交换容量16Gbps、最大功耗小于等于2.5W。2018年同一列背板带宽也是16Gbps，适配器也是DC 9.0V，端口单元格排版断开，没有写出另一个口数。外置电压没有当成整机功耗。没有从08猜口数，也没有抄 RG-ES08。交换容量只写在规格正文。机架高度仍空。",
          sw("8个10/100/1000M电口", "16Gbps", "小于等于2.5W")),
    gone("NET-06103", "RG-ES105D", "没有标题正好是 RG-ES105D 的端口列。没有并进 RG-ES105GD，也没有从105猜口数。" + MISS),
    gone("NET-06104", "RG-ES105GD", "没有标题正好是 RG-ES105GD 的端口列。G没有去掉，没有并进 RG-ES105D。" + MISS),
    gone("NET-06106", "RG-ES108D", "没有标题正好是 RG-ES108D 的端口列。没有从108猜口数，也没有抄 RG-ES108GD。" + MISS),
    gone("NET-06116", "RG-ES118GS", "没有标题正好是 RG-ES118GS 的端口列。没有从118猜口数，也没有抄 RG-ES116G 或 RG-ES118GS-P。" + MISS),
    gone("NET-06117", "RG-ES118GS-P", "没有标题正好是 RG-ES118GS-P 的端口列。P没有去掉，没有抄 RG-ES118GS 或 RG-ES118-P。" + MISS),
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
    if counts != {"完全匹配": 14, "仍未找到": 32, "待核": 4}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 42:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46949:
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
    if len(new_ids) != 14 or new_ids[0] <= 46949 or new_ids != list(range(new_ids[0], new_ids[0] + 14)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46949:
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
    if detail.cell(4318, 2).value != "NET-06043" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4081, 2).value != "NET-05734" or detail.cell(4081, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4169, 2).value != "NET-05824" or detail.cell(4169, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4183, 2).value != "NET-05859" or detail.cell(4183, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4249, 2).value != "NET-05958" or detail.cell(4249, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4254, 2).value != "NET-05974" or detail.cell(4254, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4280, 2).value != "NET-06002" or detail.cell(4280, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(253, 2).value != "NET-06002" or pending.max_row != 253 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8456:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    held_wdr = [detail.cell(4081, col).value for col in range(1, 17)]
    held_9210 = [detail.cell(4169, col).value for col in range(1, 17)]
    held_3010 = [detail.cell(4183, col).value for col in range(1, 17)]
    held_800 = [detail.cell(4249, col).value for col in range(1, 17)]
    held_2620 = [detail.cell(4254, col).value for col in range(1, 17)]
    held_r4 = [detail.cell(4280, col).value for col in range(1, 17)]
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
    if [detail.cell(4169, col).value for col in range(1, 17)] != held_9210:
        raise SystemExit("待核行被改")
    if [detail.cell(4183, col).value for col in range(1, 17)] != held_3010:
        raise SystemExit("待核行被改")
    if [detail.cell(4249, col).value for col in range(1, 17)] != held_800:
        raise SystemExit("待核行被改")
    if [detail.cell(4254, col).value for col in range(1, 17)] != held_2620:
        raise SystemExit("待核行被改")
    if [detail.cell(4280, col).value for col in range(1, 17)] != held_r4:
        raise SystemExit("待核行被改")
    if detail.cell(4318, 2).value != "NET-06043" or detail.cell(START, 2).value != "NET-06044" or detail.cell(4368, 2).value != "NET-06117":
        raise SystemExit("追加不对")
    if detail.cell(4369, 2).value or pending.max_row != 257 or pending.cell(253, 2).value != "NET-06002" or pending.cell(254, 2).value != "NET-06061" or pending.cell(255, 2).value != "NET-06097" or pending.cell(256, 2).value != "NET-06100" or pending.cell(257, 2).value != "NET-06101" or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8498:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4368"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 14，系列级参数 0，三方 0，仍未找到 32，待核 4，并入别名 0。口数按各自标题或各自列写入。RG-AP720-L 的管理口、RG-ES05G 的交换容量、RG-ES08 的适配器电压、RG-EG210G-P 的口数对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 14, 0, 0, 32, 4, 0)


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

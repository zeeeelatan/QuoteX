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
BATCH = "网络规格补采20261217-b115"
START = 5619
NG = "网捷/NETGEAR"
SW = "网神/SECWORLD"
LS = "网御星云/Leadsec"
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
    "network/netgear-wndr4000-setup-manual.pdf": "https://www.downloads.netgear.com/files/GDC/WNDR4000/WNDR4000_SM_03NOV2010.pdf",
    "network/netgear-wndr4300-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNDR4300.pdf",
    "network/netgear-wnr1000v3-setup-manual.pdf": "https://www.downloads.netgear.com/files/GDC/WNR1000V3/WNR1000v3_SM_24SEPT2010.pdf",
    "network/netgear-wnr2020-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNR2020.pdf",
    "network/netgear-wnr2200-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNR2200.pdf",
    "network/netgear-wnr3500-setup-manual.pdf": "https://www.downloads.netgear.com/files/WNR3500_SM_26Nov07.pdf",
    "network/netgear-wnr3500l-setup-manual.pdf": "https://www.downloads.netgear.com/files/GDC/WNR3500LV1/WNR3500L_SM_11JUN2010.pdf",
    "network/netgear-wnr614-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNR614.pdf",
    "network/netgear-wnr618-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNR618.pdf",
    "network/netgear-wpn824-reference-manual.pdf": "https://www.downloads.netgear.com/files/GDC/WPN824V2/wpn824_ref_manual.pdf",
    "network/netgear-xr500-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/XR500.pdf",
    "network/netgear-xs708e-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/XS708E.pdf",
    "network/netgear-xs708t-xs712tv2-xs716t-datasheet.pdf": "https://www.netgear.com/images/datasheet/switches/SmartSwitches/XS708T_XS712Tv2_XS716T_XS728T_XS748T_DS.pdf",
}

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47236))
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
    "NET-07109", "NET-07111", "NET-07112", "NET-07187", "NET-07189", "NET-08081", "NET-08542",
    "NET-08575", "NET-08583", "NET-08584", "NET-08588", "NET-08591", "NET-08592", "NET-08595", "NET-08596", "NET-08597", "NET-08598", "NET-08611", "NET-08614", "NET-08781", "NET-08840", "NET-08855",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, brand, site, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def third(standard_id, model, url, summary, basis, fields, brand=DCN, source=ZOL):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": source, "site": source,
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
    exact("NET-08955", "WNDR4000", "https://www.downloads.netgear.com/files/GDC/WNDR4000/WNDR4000_SM_03NOV2010.pdf",
          "Four local (LAN) 10/100/1000 Mbps Ethernet ports；An Internet (WAN) 10/100/1000 Mbps Ethernet port",
          "网捷安装手册标题是WNDR4000。后面板写四个局域网10/100/1000口和一个广域网10/100/1000口。灯色表示链路速率，没有拿来补口数。USB不是业务口。没有抄WNDR3800或WNDR4300。",
          [("接口", "端口", "Four local (LAN) 10/100/1000 Mbps Ethernet ports；An Internet (WAN) 10/100/1000 Mbps Ethernet port")],
          NG, "NETGEAR", "network/netgear-wndr4000-setup-manual.pdf"),
    exact("NET-08956", "WNDR4300", "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNDR4300.pdf",
          "Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是WNDR4300，包装是(WNDR4300)。端口是Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports。正文里的four Gigabit Ethernet ports是这4个LAN。USB不是业务口。没有用WNDR4300v2，没有抄WNDR4000。",
          [("接口", "端口", "Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-wndr4300-datasheet.pdf"),
    gone("NET-08959", "WNDRMAC", "没有抄WNDR4000或WNDR4300。", NG, "网捷官网检索"),
    gone("NET-08960", "WNHDE111", "没有打开标题正好是WNHDE111的规格栏。", NG, "网捷官网检索"),
    gone("NET-08961", "WNHDEB111", "没有并进WNHDE111。", NG, "网捷官网检索"),
    gone("NET-08962", "WNR1000v1", "v1留着，没有抄WNR1000v3。", NG, "网捷官网检索"),
    exact("NET-08963", "WNR1000v3", "https://www.downloads.netgear.com/files/GDC/WNR1000V3/WNR1000v3_SM_24SEPT2010.pdf",
          "Four Local Area Network (LAN) 10/100 Mbps Ethernet ports；Internet/Wide Area Network (WAN) Ethernet port",
          "网捷安装手册标题是WNR1000v3。后面板写四个局域网10/100口。广域网只写了Ethernet port，没有补速率。没有加成10/100/1000，也没有用WNR1000v3h2。没有抄WNR1000v1。",
          [("接口", "端口", "Four Local Area Network (LAN) 10/100 Mbps Ethernet ports；Internet/Wide Area Network (WAN) Ethernet port")],
          NG, "NETGEAR", "network/netgear-wnr1000v3-setup-manual.pdf"),
    gone("NET-08964", "WNR2000", "打开的数据表包装是WNR2000v4，没有写入。没有抄WNR2020。", NG, "网捷官网检索"),
    exact("NET-08965", "WNR2020", "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNR2020.pdf",
          "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports",
          "网捷数据表标题是WNR2020，包装是(WNR2020)。端口是Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports。同一页另一行也是这5个Fast Ethernet口。没有加成10/100/1000。",
          [("接口", "端口", "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports")],
          NG, "NETGEAR", "network/netgear-wnr2020-datasheet.pdf"),
    exact("NET-08966", "WNR2200", "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNR2200.pdf",
          "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports",
          "网捷数据表标题是WNR2200，包装是(WNR2200)。端口是Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports。USB不是业务口。没有加成10/100/1000。没有抄WNR2020。",
          [("接口", "端口", "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports")],
          NG, "NETGEAR", "network/netgear-wnr2200-datasheet.pdf"),
    exact("NET-08967", "WNR3500", "https://www.downloads.netgear.com/files/WNR3500_SM_26Nov07.pdf",
          "Four Local Area Network (LAN) 10/100/1000 Mbps Ethernet ports；Internet/Wide Area Network (WAN) Ethernet port",
          "网捷安装手册标题是WNR3500。后面板写四个局域网10/100/1000口。广域网只写了Ethernet port，没有补成千兆。灯色没有拿来补口数。没有抄WNR3500L，也没有抄WNDR3800。",
          [("接口", "端口", "Four Local Area Network (LAN) 10/100/1000 Mbps Ethernet ports；Internet/Wide Area Network (WAN) Ethernet port")],
          NG, "NETGEAR", "network/netgear-wnr3500-setup-manual.pdf"),
    exact("NET-08968", "WNR3500L", "https://www.downloads.netgear.com/files/GDC/WNR3500LV1/WNR3500L_SM_11JUN2010.pdf",
          "Four Local Area Network (LAN) 10/100/1000 Mbps Ethernet ports；WAN 10BASE-T, 100BASE-Tx, or 1000BASE-T, RJ-45",
          "网捷安装手册型号是WNR3500L。后面板写四个局域网10/100/1000口。接口表写LAN和WAN都是10BASE-T, 100BASE-Tx, or 1000BASE-T。没有用包装是WNR3500Lv2的数据表。L留着，没有并进WNR3500。USB不是业务口。",
          [("接口", "端口", "Four Local Area Network (LAN) 10/100/1000 Mbps Ethernet ports；WAN 10BASE-T, 100BASE-Tx, or 1000BASE-T, RJ-45")],
          NG, "NETGEAR", "network/netgear-wnr3500l-setup-manual.pdf"),
    gone("NET-08969", "WNR500", "没有从型号猜口数。", NG, "网捷官网检索"),
    gone("NET-08970", "WNR612", "没有抄WNR614。", NG, "网捷官网检索"),
    exact("NET-08971", "WNR614", "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNR614.pdf",
          "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports",
          "网捷数据表标题是WNR614，包装是(WNR614)。端口是Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports。同一页另一行也是这5个Fast Ethernet口。没有加成10/100/1000。没有抄WNR618。",
          [("接口", "端口", "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports")],
          NG, "NETGEAR", "network/netgear-wnr614-datasheet.pdf"),
    exact("NET-08972", "WNR618", "https://www.downloads.netgear.com/files/GDC/datasheet/en/WNR618.pdf",
          "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports",
          "网捷数据表标题是WNR618，包装是(WNR618)。端口是Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports。同一页另一行也是这5个Fast Ethernet口。没有加成10/100/1000。没有抄WNR614。",
          [("接口", "端口", "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports")],
          NG, "NETGEAR", "network/netgear-wnr618-datasheet.pdf"),
    gone("NET-08973", "WNR834B", "B留着，没有并进WNR834M。", NG, "网捷官网检索"),
    gone("NET-08974", "WNR834M", "M留着，没有并进WNR834B。", NG, "网捷官网检索"),
    gone("NET-08975", "WNR854T", "T留着，没有抄WNR834M。", NG, "网捷官网检索"),
    gone("NET-08976", "WNTR2001", "没有从型号猜口数。", NG, "网捷官网检索"),
    gone("NET-08977", "WPN802", "没有抄WPN824。", NG, "网捷官网检索"),
    exact("NET-08978", "WPN824", "https://www.downloads.netgear.com/files/GDC/WPN824V2/wpn824_ref_manual.pdf",
          "Four Local (LAN) 10/100 Mbps Ethernet ports；WAN 10BASE-T or 100BASE-Tx, RJ-45",
          "网捷手册型号格是WPN824。后面板写四个局域网10/100口。接口表写LAN和WAN都是10BASE-T or 100BASE-Tx，没有加成10/100/1000。12V适配器输出没有当成整机功耗。没有并进WPN824N。",
          [("接口", "端口", "Four Local (LAN) 10/100 Mbps Ethernet ports；WAN 10BASE-T or 100BASE-Tx, RJ-45")],
          NG, "NETGEAR", "network/netgear-wpn824-reference-manual.pdf"),
    gone("NET-08979", "WPN824N", "N留着，没有并进WPN824。", NG, "网捷官网检索"),
    exact("NET-08980", "XR500", "https://www.downloads.netgear.com/files/GDC/datasheet/en/XR500.pdf",
          "Five (5) 10/100/1000Mbps (1 WAN and 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是XR500，包装是(XR500)。端口是Five (5) 10/100/1000Mbps，1 WAN和4 LAN。USB不是业务口。英寸没有写成U。没有抄XRM570。",
          [("接口", "端口", "Five (5) 10/100/1000Mbps (1 WAN and 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-xr500-datasheet.pdf"),
    gone("NET-08981", "XRM570", "没有抄XR500。", NG, "网捷官网检索"),
    exact("NET-08985", "XS708E", "https://www.downloads.netgear.com/files/GDC/datasheet/en/XS708E.pdf",
          "Eight 100/1000/10000 Mbps RJ45 ports with one combo port supporting 10-Gigabit SFP+ fiber",
          "网捷数据表标题是XS708E，包装是(XS708E)。规格栏写Eight 100/1000/10000 Mbps RJ45 ports with one combo port。标题8-port和eight (8) connectivity ports一致，combo没有另算成固定口。交流输入没有当成整机功耗。没有抄XS708T或XS708Ev2。",
          [("接口", "端口", "Eight 100/1000/10000 Mbps RJ45 ports with one combo port supporting 10-Gigabit SFP+ fiber")],
          NG, "NETGEAR", "network/netgear-xs708e-datasheet.pdf"),
    gone("NET-08986", "XS708Ev2", "v2留着，没有抄XS708E或XS708T，也没有从708猜口数。", NG, "网捷官网检索"),
    exact("NET-08987", "XS708T", "https://www.netgear.com/images/datasheet/switches/SmartSwitches/XS708T_XS712Tv2_XS716T_XS728T_XS748T_DS.pdf",
          "100M/1G/10G RJ-45 copper ports 8；1G/10G SFP+ ports 2 shared (combo)；160Gbps",
          "网捷数据表按型号分列。XS708T这一列是8个100M/1G/10G电口，2个shared combo的SFP+，交换容量160Gbps。最大功耗49.5W，待机26.3W，是两行分开的栏。USB不是业务口。Rackmount没有写成U。没有抄XS712Tv2或XS716T，也没有抄XS505M。",
          [("接口", "端口", "100M/1G/10G RJ-45 copper ports 8；1G/10G SFP+ (fiber) ports 2 shared (combo)"), ("性能", "交换容量", "160Gbps"), ("电源", "设备功耗", "Max power 49.5 W；Min power 26.3 W")],
          NG, "NETGEAR", "network/netgear-xs708t-xs712tv2-xs716t-datasheet.pdf"),
    exact("NET-08988", "XS712Tv2", "https://www.netgear.com/images/datasheet/switches/SmartSwitches/XS708T_XS712Tv2_XS716T_XS728T_XS748T_DS.pdf",
          "100M/1G/10G RJ-45 copper ports 12；1G/10G SFP+ ports 2 shared (combo)；240Gbps",
          "网捷数据表按型号分列。XS712Tv2这一列是12个100M/1G/10G电口，2个shared combo的SFP+，交换容量240Gbps。最大功耗75.3W，待机38.3W，是两行分开的栏。v2留着。USB不是业务口。没有抄XS708T，也没有从712猜口数。",
          [("接口", "端口", "100M/1G/10G RJ-45 copper ports 12；1G/10G SFP+ (fiber) ports 2 shared (combo)"), ("性能", "交换容量", "240Gbps"), ("电源", "设备功耗", "Max power 75.3 W；Min power 38.3 W")],
          NG, "NETGEAR", "network/netgear-xs708t-xs712tv2-xs716t-datasheet.pdf"),
    gone("NET-08989", "XS716E", "没有抄XS716T，也没有从716猜口数。", NG, "网捷官网检索"),
    exact("NET-08990", "XS716T", "https://www.netgear.com/images/datasheet/switches/SmartSwitches/XS708T_XS712Tv2_XS716T_XS728T_XS748T_DS.pdf",
          "100M/1G/10G RJ-45 copper ports 16；1G/10G SFP+ ports 2 shared (combo)；320Gbps",
          "网捷数据表按型号分列。XS716T这一列是16个100M/1G/10G电口，2个shared combo的SFP+，交换容量320Gbps。最大功耗96.0W，待机45.3W，是两行分开的栏。USB不是业务口。没有抄XS716E或XS712Tv2。",
          [("接口", "端口", "100M/1G/10G RJ-45 copper ports 16；1G/10G SFP+ (fiber) ports 2 shared (combo)"), ("性能", "交换容量", "320Gbps"), ("电源", "设备功耗", "Max power 96.0 W；Min power 45.3 W")],
          NG, "NETGEAR", "network/netgear-xs708t-xs712tv2-xs716t-datasheet.pdf"),
    gone("NET-08992", "E10000-U020M", "没有打开这一款自己的规格栏，没有抄其他网神型号。", SW, "网神官网检索"),
    gone("NET-08993", "E3000-U002P", "没有抄E10000-U020M。", SW, "网神官网检索"),
    gone("NET-08994", "E5000-U006M", "没有抄E3000-U002P。", SW, "网神官网检索"),
    gone("NET-08995", "E9000-U010M", "没有抄E5000-U006M。", SW, "网神官网检索"),
    gone("NET-08996", "SecADS 3600", "打开的页面型号是E10000-U220M-YH，不是SecADS 3600，没有写入。", SW, "网神官网检索"),
    gone("NET-08997", "LeadsecAC6000-128", "128留着，没有并进其他AC6000。", LS, "网御星云官网检索"),
    gone("NET-08998", "LeadsecAC6000-1K", "1K留着，没有并进LeadsecAC6000-128。", LS, "网御星云官网检索"),
    gone("NET-08999", "LeadsecAC6000-256", "256留着，没有并进其他AC6000。", LS, "网御星云官网检索"),
    gone("NET-09000", "LeadsecAC6000-4K", "4K留着，没有并进LeadsecAC6000-1K。", LS, "网御星云官网检索"),
    gone("NET-09001", "LeadsecAC6000-512", "512留着，没有并进其他AC6000。", LS, "网御星云官网检索"),
    gone("NET-09002", "Leadsec-ADC200-N2110", "没有抄其他ADC订货号。", LS, "网御星云官网检索"),
    gone("NET-09003", "Leadsec-ADC201－BJ", "全角横线留着，没有改成半角，也没有并进其他ADC。", LS, "网御星云官网检索"),
    gone("NET-09004", "Leadsec-ADC400-N4120", "没有抄Leadsec-ADC400-N4100-NW。", LS, "网御星云官网检索"),
    gone("NET-09005", "Leadsec-ADC400R", "R留着，没有并进Leadsec-ADC400-N4120。", LS, "网御星云官网检索"),
    gone("NET-09006", "Leadsec-ADC401－BJ", "全角横线留着，没有并进Leadsec-ADC201－BJ。", LS, "网御星云官网检索"),
    gone("NET-09007", "Leadsec-ADC420-N4220", "没有抄其他ADC420。", LS, "网御星云官网检索"),
    gone("NET-09008", "Leadsec-ADC420-N4260", "没有抄Leadsec-ADC420-N4220。", LS, "网御星云官网检索"),
    gone("NET-09009", "Leadsec-ADC420-N4280", "没有抄Leadsec-ADC420-N4260。", LS, "网御星云官网检索"),
    gone("NET-09010", "Leadsec-ADC600-N6220", "没有抄ADC420。", LS, "网御星云官网检索"),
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
    if counts != {"完全匹配": 15, "仍未找到": 35}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 21:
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
            with urllib.request.urlopen(request, timeout=180) as response, target.open("wb") as handle:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47235:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47235).model != "WNDR3800":
        raise RuntimeError("47235")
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
    if unmapped(db) != 6227:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47235, True):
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
    if new_ids != list(range(47236, 47251)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47236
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
    if unmapped(db) != 6212:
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
    if detail.cell(5618, 2).value != "NET-08954" or detail.cell(5618, 4).value != "WNDR3800" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(5432, 2).value != "NET-08699" or detail.cell(5432, 4).value != "YT100" or detail.cell(5432, 6).value != "YT100" or detail.cell(5432, 5).value != "仍未找到":
        raise SystemExit("YT100")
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
    if pending.cell(310, 2).value != "NET-08855" or pending.cell(309, 2).value != "NET-08840" or pending.cell(308, 2).value != "NET-08781" or pending.max_row != 310 or third_sheet.max_row != 636 or alias.max_row != 40 or params.max_row != 8968:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8968, 2).value != "NET-08954" or third_sheet.cell(636, 2).value != "NET-08894":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5218, 5336, 5368)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf"), len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(5432, 4).value != "YT100" or detail.cell(5432, 6).value != "YT100" or detail.cell(5432, 5).value != "仍未找到":
        raise SystemExit("YT100改动")
    if detail.cell(5618, 2).value != "NET-08954" or detail.cell(5618, 4).value != "WNDR3800" or detail.cell(START, 2).value != "NET-08955" or detail.cell(5668, 2).value != "NET-09010" or detail.cell(5669, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5620, 2).value != "NET-08956" or detail.cell(5620, 5).value != "完全匹配":
        raise SystemExit("WNDR4300")
    if detail.cell(5646, 2).value != "NET-08987" or detail.cell(5646, 5).value != "完全匹配" or detail.cell(5649, 2).value != "NET-08990" or detail.cell(5649, 5).value != "完全匹配":
        raise SystemExit("XS")
    if detail.cell(5524, 2).value != "NET-08840" or detail.cell(5524, 5).value != "待核":
        raise SystemExit("JNR3210")
    if detail.cell(5538, 2).value != "NET-08855" or detail.cell(5538, 5).value != "待核":
        raise SystemExit("MS510TXPP")
    if pending.max_row != 310 or pending.cell(308, 2).value != "NET-08781" or pending.cell(309, 2).value != "NET-08840" or pending.cell(310, 2).value != "NET-08855":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8989 or params.cell(8968, 2).value != "NET-08954" or params.cell(8969, 2).value != "NET-08955" or params.cell(8989, 2).value != "NET-08990":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 636 or third_sheet.cell(636, 2).value != "NET-08894" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5668"
    params.auto_filter.ref = "A1:H8989"
    pending.auto_filter.ref = "A1:F310"
    third_sheet.auto_filter.ref = "A1:H636"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 15，系列级参数 0，三方 0，仍未找到 35，待核 0，并入别名 0。口数只抄标题正好是这一款的那一列或订货行。v、L和全角横线没有并掉。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 15, 0, 0, 35, 0, 0)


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

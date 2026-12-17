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
BATCH = "网络规格补采20261217-b113"
START = 5519
NG = "网捷/NETGEAR"
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
    "network/netgear-jgs524e-datasheet.pdf": "https://www.netgear.jp/download/datasheet/JGS524E_DS_23Nov1018-16130.pdf",
    "network/netgear-jgs524pe-install-guide.pdf": "https://www.downloads.netgear.com/files/GDC/JGS516PE/JGS516PE_JGS524PE_IG_EN.pdf",
    "network/netgear-pr2000-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/PR2000/PR2000_DS_05Dec13.pdf",
    "network/netgear-r6100-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6100.pdf",
    "network/netgear-r6120-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6120.pdf",
    "network/netgear-r6220-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6220.pdf",
    "network/netgear-r6250-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6250.pdf",
    "network/netgear-r6260-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6260.pdf",
    "network/netgear-r6300-user-manual.pdf": "https://www.downloads.netgear.com/files/GDC/R6300/R6300_UM_1Jun12.pdf",
    "network/netgear-r6800-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6800.pdf",
    "network/netgear-r6850-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6850.pdf",
    "network/netgear-r7000-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7000.pdf",
    "network/netgear-r7000p-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7000P.pdf",
    "network/netgear-r7450-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7450.pdf",
    "network/netgear-r7500-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7500.pdf",
    "network/netgear-r7800-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7800.pdf",
    "network/netgear-r8000p-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R8000P.pdf",
    "network/netgear-r8500-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/R8500.pdf",
    "network/netgear-rax120-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/RAX120.pdf",
}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47202))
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
    "NET-08575", "NET-08583", "NET-08584", "NET-08588", "NET-08591", "NET-08592", "NET-08595", "NET-08596", "NET-08597", "NET-08598", "NET-08611", "NET-08614", "NET-08781",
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
    exact("NET-08835", "JGS524E", "https://www.netgear.jp/download/datasheet/JGS524E_DS_23Nov1018-16130.pdf",
          "Twenty-four (24) 10/100/1000 Mbps Ethernet RJ-45 ports",
          "网捷数据表标题是JGS524E，规格栏写Twenty-four (24) 10/100/1000 Mbps Ethernet RJ-45 ports。对比表同一列也是24。1.7英寸没有写成U。交流输入没有当成整机功耗。",
          [("接口", "端口", "Twenty-four (24) 10/100/1000 Mbps Ethernet RJ-45 ports")],
          NG, "NETGEAR", "network/netgear-jgs524e-datasheet.pdf"),
    exact("NET-08836", "JGS524PE", "https://www.downloads.netgear.com/files/GDC/JGS516PE/JGS516PE_JGS524PE_IG_EN.pdf",
          "24, of which ports 1–12 are PoE ports",
          "网捷安装指南按型号分行。JGS524PE这一行是24个口，其中1到12是PoE口。PoE预算100W，整机功耗123W，是两行分开的栏。没有抄JGS516PE。43毫米没有写成U。",
          [("接口", "端口", "24, of which ports 1–12 are PoE ports；RJ-45 connector for 10BASE-T, 100BASE-TX, or 1000BASE-T"), ("电源", "PoE功率", "15.4W per port for ports 1–12；Maximum power budget for the switch: 100W"), ("电源", "设备功耗", "123W maximum with PoE")],
          NG, "NETGEAR", "network/netgear-jgs524pe-install-guide.pdf"),
    gone("NET-08837", "JNDR3000", "没有从型号猜口数。", NG, "网捷官网检索"),
    gone("NET-08838", "JNR1010", "打开的数据表包装是JNR1010v2，没有写入。", NG, "网捷官网检索"),
    third("NET-08839", "JNR3000", "https://detail.zol.com.cn/328/327047/param.shtml",
          "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口",
          "中关村参数页标题是NETGEAR JNR3000。网络接口是1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口。300Mbps是无线速率。DC 12V是适配器电压，没有当成整机功耗。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口")], NG),
    review("NET-08840", "JNR3210", "https://www.downloads.netgear.com/files/GDC/datasheet/en/JNR3210.pdf",
           "网捷数据表标题是JNR3210。同一条端口规格写成Five (5) 10/100 (1 WAN and 4 LAN) Gigabit Ethernet ports，百兆和千兆对不上，整条没有写入。", NG),
    gone("NET-08841", "JNR3300", "没有抄JNR3210。", NG, "网捷官网检索"),
    gone("NET-08842", "JR6100", "没有抄R6100。", NG, "网捷官网检索"),
    gone("NET-08843", "JR6150", "没有抄R6120。", NG, "网捷官网检索"),
    third("NET-08844", "JWNR2000", "https://detail.zol.com.cn/215/214512/param.shtml",
          "1个10/100Mbps WAN口 4个10/100Mbps LAN口",
          "中关村参数页标题是NETGEAR JWNR2000。网络接口是1个10/100Mbps WAN口 4个10/100Mbps LAN口，没有加成10/100/1000。300Mbps是无线速率。DC 12V是适配器电压，没有当成整机功耗。没有并进JWNR2000T。",
          [("接口", "端口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口")], NG),
    gone("NET-08845", "JWNR2000T", "T留着，没有并进JWNR2000。", NG, "网捷官网检索"),
    third("NET-08846", "JWNR2010", "https://product.pconline.com.cn/wireless_router/netgear/532532_detail.html",
          "1×10/100Mbps WAN口；4×10/100Mbps LAN口",
          "太平洋产品页型号是JWNR2010。广域网接口是1×10/100Mbps WAN口，局域网接口是4×10/100Mbps LAN口，没有加成10/100/1000。300Mbps是无线速率。DC 5V是适配器电压，没有当成整机功耗。",
          [("接口", "端口", "1×10/100Mbps WAN口；4×10/100Mbps LAN口")], NG, "太平洋电脑网"),
    gone("NET-08847", "KWGR614", "没有抄WGR614。", NG, "网捷官网检索"),
    gone("NET-08848", "ME102", "没有从型号猜口数。", NG, "网捷官网检索"),
    gone("NET-08849", "MK62", "口数写在MR60和MS60下面，没有写入。", NG, "网捷官网检索"),
    gone("NET-08850", "MK62 AX3600M", "标题必须是整串，没有并进MK62。", NG, "网捷官网检索"),
    gone("NET-08851", "MK63 AX5400", "标题必须是整串，没有并进MK62或MK63。", NG, "网捷官网检索"),
    gone("NET-08852", "MR63", "没有抄MK63。", NG, "网捷官网检索"),
    gone("NET-08853", "MR814", "打开的数据表文件名是MR814v2，中关村打开的是水星MR814，没有写入。", NG, "网捷官网检索"),
    review("NET-08855", "MS510TXPP", "https://www.netgear.com/images/datasheet/switches/MS510TX-MS510TXPP.pdf",
           "网捷数据表有MS510TXPP这一行。小节标题写8-port，规格表铜口是4个10M/100M/1G、2个100M/1G/2.5G、2个100M/1G/2.5G/5G、1个10G，加起来是9个铜口，对不上，整条没有写入。没有抄MS510TX，也没有写295W。", NG),
    gone("NET-08856", "Nighthawk AX4", "数据表标题是Nighthawk AX4 4-Stream AX3000，包装型号是RAX38v2，不是整串Nighthawk AX4，没有写入。", NG, "网捷官网检索"),
    gone("NET-08857", "Orbi RBK20", "标题必须是整串Orbi RBK20，没有抄其他Orbi。", NG, "网捷官网检索"),
    gone("NET-08858", "Orbi RBK23", "没有抄Orbi RBK20。", NG, "网捷官网检索"),
    gone("NET-08859", "Orbi RBK40", "数据表标题是RBK40，口数写在RBR40和RBS40下面，没有写入。", NG, "网捷官网检索"),
    gone("NET-08860", "Orbi RBK50", "没有抄Orbi RBS50。", NG, "网捷官网检索"),
    gone("NET-08861", "Orbi RBK51", "没有抄Orbi RBK50。", NG, "网捷官网检索"),
    gone("NET-08862", "Orbi RBK53", "没有抄Orbi RBK50。", NG, "网捷官网检索"),
    gone("NET-08863", "Orbi RBR850", "打开的数据表标题是RBK853，没有写入。", NG, "网捷官网检索"),
    gone("NET-08864", "Orbi RBS50", "数据表标题是RBS50，不是整串Orbi RBS50，没有写入。", NG, "网捷官网检索"),
    gone("NET-08865", "Orbi SRK60", "快速安装指南标题是Orbi Pro Router SRR60，没有写入。", NG, "网捷官网检索"),
    exact("NET-08866", "PR2000", "https://www.downloads.netgear.com/files/GDC/PR2000/PR2000_DS_05Dec13.pdf",
          "Two (2) 10/100 Mbps (1 Internet/LAN & 1 LAN) Ethernet ports",
          "网捷数据表标题是PR2000。端口是Two (2) 10/100 Mbps (1 Internet/LAN & 1 LAN) Ethernet ports。USB口不是业务口。N300是无线速率。",
          [("接口", "端口", "Two (2) 10/100 Mbps (1 Internet/LAN & 1 LAN) Ethernet ports")],
          NG, "NETGEAR", "network/netgear-pr2000-datasheet.pdf"),
    gone("NET-08867", "R2000", "没有抄JWNR2000。", NG, "网捷官网检索"),
    exact("NET-08868", "R6100", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6100.pdf",
          "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports",
          "网捷数据表标题是R6100。端口是Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports，没有加成10/100/1000。AC1200是无线速率。没有抄R6120。",
          [("接口", "端口", "Five (5) 10/100 (1 WAN and 4 LAN) Fast Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r6100-datasheet.pdf"),
    exact("NET-08869", "R6120", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6120.pdf",
          "Five (5) 10/100Mbps (1 WAN and 4 LAN) Fast Ethernet ports",
          "网捷数据表标题是R6120。端口是Five (5) 10/100Mbps (1 WAN and 4 LAN) Fast Ethernet ports，没有加成10/100/1000。没有抄R6100。",
          [("接口", "端口", "Five (5) 10/100Mbps (1 WAN and 4 LAN) Fast Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r6120-datasheet.pdf"),
    third("NET-08870", "R6200", "https://detail.zol.com.cn/349/348288/param.shtml",
          "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口",
          "中关村参数页标题是NETGEAR R6200。网络接口是1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口。867Mbps是无线速率。USB不是业务口。官网手册没有写出带速率的口数。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口")], NG),
    exact("NET-08871", "R6220", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6220.pdf",
          "Five (5) 10/100/1000Mbps (1 WAN and 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R6220。端口是Five (5) 10/100/1000Mbps (1 WAN and 4 LAN) Gigabit Ethernet ports。没有抄R6200或R6250。",
          [("接口", "端口", "Five (5) 10/100/1000Mbps (1 WAN and 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r6220-datasheet.pdf"),
    exact("NET-08872", "R6250", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6250.pdf",
          "Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R6250。端口是Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports。没有抄R6220或R6260。",
          [("接口", "端口", "Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r6250-datasheet.pdf"),
    exact("NET-08873", "R6260", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6260.pdf",
          "Five (5) 10/100/1000Mbps (1 WAN and 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R6260。端口是Five (5) 10/100/1000Mbps (1 WAN and 4 LAN) Gigabit Ethernet ports。没有抄R6250。",
          [("接口", "端口", "Five (5) 10/100/1000Mbps (1 WAN and 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r6260-datasheet.pdf"),
    exact("NET-08874", "R6300", "https://www.downloads.netgear.com/files/GDC/R6300/R6300_UM_1Jun12.pdf",
          "four gigabit Ethernet ports",
          "网捷用户手册标题是R6300。正文写four gigabit Ethernet ports。后面板另标LAN ports 1-4和Internet port，Internet口没有写成千兆。没有抄R6300v2。",
          [("接口", "端口", "four gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r6300-user-manual.pdf"),
    gone("NET-08875", "R6300v2", "数据表页眉是R6300，包装是R6300v2，口数没有写入。", NG, "网捷官网检索"),
    exact("NET-08876", "R6800", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6800.pdf",
          "Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R6800。端口是Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports。USB不是业务口。没有抄R6850。",
          [("接口", "端口", "Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r6800-datasheet.pdf"),
    exact("NET-08877", "R6850", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R6850.pdf",
          "Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R6850。端口是Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports。没有抄R6800。",
          [("接口", "端口", "Five (5) 10/100/1000 (1 WAN and 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r6850-datasheet.pdf"),
    exact("NET-08878", "R7000", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7000.pdf",
          "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R7000。端口是Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports。同一页另一行也是这5个口。没有抄R7000P。",
          [("接口", "端口", "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r7000-datasheet.pdf"),
    exact("NET-08879", "R7000P", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7000P.pdf",
          "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R7000P。端口是Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports。P留着，没有并进R7000。",
          [("接口", "端口", "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r7000p-datasheet.pdf"),
    exact("NET-08880", "R7450", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7450.pdf",
          "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R7450。端口是Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports。没有抄R7500。",
          [("接口", "端口", "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r7450-datasheet.pdf"),
    exact("NET-08881", "R7500", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7500.pdf",
          "Five (5) 10/100/1000 Mbps Gigabit Ethernet ports (1 WAN & 4 LAN)",
          "网捷数据表标题是R7500。端口是Five (5) 10/100/1000 Mbps Gigabit Ethernet ports (1 WAN & 4 LAN)。USB和eSATA不是业务口。没有抄R7450。",
          [("接口", "端口", "Five (5) 10/100/1000 Mbps Gigabit Ethernet ports (1 WAN & 4 LAN)")],
          NG, "NETGEAR", "network/netgear-r7500-datasheet.pdf"),
    exact("NET-08882", "R7800", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R7800.pdf",
          "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R7800。端口是Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports。没有抄R7500或R8000P。",
          [("接口", "端口", "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r7800-datasheet.pdf"),
    exact("NET-08883", "R8000P", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R8000P.pdf",
          "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports",
          "网捷数据表标题是R8000P。端口是Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports。端口聚合写在这5个口下面，没有另算成固定口。没有抄R7800或R8500。",
          [("接口", "端口", "Five (5) 10/100/1000Mbps (1 WAN & 4 LAN) Gigabit Ethernet ports")],
          NG, "NETGEAR", "network/netgear-r8000p-datasheet.pdf"),
    exact("NET-08884", "R8500", "https://www.downloads.netgear.com/files/GDC/datasheet/en/R8500.pdf",
          "Seven (7) 10/100/1000 Mbps Gigabit Ethernet ports: 1 WAN & 6 LAN",
          "网捷数据表标题是R8500。端口是Seven (7) 10/100/1000 Mbps Gigabit Ethernet ports: 1 WAN & 6 LAN。同一页写Six Gigabit Ethernet LAN ports，和6个LAN一致。端口聚合没有另算。5300是无线速率。没有抄R9000。",
          [("接口", "端口", "Seven (7) 10/100/1000 Mbps Gigabit Ethernet ports: 1 WAN & 6 LAN")],
          NG, "NETGEAR", "network/netgear-r8500-datasheet.pdf"),
    exact("NET-08886", "RAX120", "https://www.downloads.netgear.com/files/GDC/datasheet/en/RAX120.pdf",
          "Five (5) 10/100/1000Mbps Gigabit Ethernet ports，1 WAN & 4 LAN；5G/2.5G/1G Multi-Gig Ethernet LAN/WAN port",
          "网捷数据表标题是RAX120。千兆口是Five (5) 10/100/1000Mbps，1 WAN和4 LAN。另有一个5G/2.5G/1G Multi-Gig口。图上的Four Gigabit Ethernet是4个LAN。端口聚合没有另算。USB不是业务口。AX6000是无线速率。",
          [("接口", "端口", "Five (5) 10/100/1000Mbps Gigabit Ethernet ports，1 WAN & 4 LAN；5G/2.5G/1G Multi-Gig Ethernet LAN/WAN port")],
          NG, "NETGEAR", "network/netgear-rax120-datasheet.pdf"),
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
    if counts != {"完全匹配": 19, "三方": 4, "仍未找到": 25, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 25:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47201:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47201).model != "JFS516":
        raise RuntimeError("47201")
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
    if unmapped(db) != 6261:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47201, True):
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
    if new_ids != list(range(47202, 47225)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47202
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
    if unmapped(db) != 6238:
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
    if detail.cell(5518, 2).value != "NET-08834" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(5432, 2).value != "NET-08699" or detail.cell(5432, 4).value != "Video YT100" or detail.cell(5432, 6).value != "Video YT100" or detail.cell(5432, 5).value != "仍未找到":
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
    if pending.cell(308, 2).value != "NET-08781" or pending.max_row != 308 or third_sheet.max_row != 630 or alias.max_row != 40 or params.max_row != 8931:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8931, 2).value != "NET-08831" or third_sheet.cell(630, 2).value != "NET-08695":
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
    _put(detail, 5432, 4, "YT100")
    _put(detail, 5432, 6, "YT100")
    if detail.cell(5432, 5).value != "仍未找到" or detail.cell(5432, 3).value != "天创恒达/TCHD Video":
        raise SystemExit("YT100改动")
    if detail.cell(5518, 2).value != "NET-08834" or detail.cell(START, 2).value != "NET-08835" or detail.cell(5568, 2).value != "NET-08886" or detail.cell(5569, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5519, 5).value != "完全匹配" or detail.cell(5520, 5).value != "完全匹配":
        raise SystemExit("JGS")
    if detail.cell(5524, 2).value != "NET-08840" or detail.cell(5524, 5).value != "待核":
        raise SystemExit("JNR3210")
    if detail.cell(5538, 2).value != "NET-08855" or detail.cell(5538, 5).value != "待核":
        raise SystemExit("MS510TXPP")
    if detail.cell(5567, 2).value != "NET-08884" or detail.cell(5567, 5).value != "完全匹配":
        raise SystemExit("R8500")
    if detail.cell(5518, 5).value != "仍未找到":
        raise SystemExit("JGS524")
    if pending.max_row != 310 or pending.cell(308, 2).value != "NET-08781" or pending.cell(309, 2).value != "NET-08840" or pending.cell(310, 2).value != "NET-08855":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8956 or params.cell(8931, 2).value != "NET-08831" or params.cell(8932, 2).value != "NET-08835" or params.cell(8956, 2).value != "NET-08886":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 634 or third_sheet.cell(630, 2).value != "NET-08695" or third_sheet.cell(631, 2).value != "NET-08839" or third_sheet.cell(634, 2).value != "NET-08870" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5568"
    params.auto_filter.ref = "A1:H8956"
    pending.auto_filter.ref = "A1:F310"
    third_sheet.auto_filter.ref = "A1:H634"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 19，系列级参数 0，三方 4，仍未找到 25，待核 2，并入别名 0。口数只抄标题正好是这一款的那一列或参数页。百兆和千兆对不上的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 19, 0, 4, 25, 2, 0)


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

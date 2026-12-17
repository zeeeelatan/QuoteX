"""追加领势、迈络思和迈普这 50 条。已写入的规格、46578 和待核行不改。"""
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
BATCH = "网络规格补采20261217-b72"
START = 3469
LK = "领势/LINKSYS"
ML = "迈络思/Mellanox"
MP = "迈普/MAIPU"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46722))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in (
    list(range(4798, 4817)) + [4822, 4823, 4825, 4828, 4829, 4830]
    + list(range(4833, 4839)) + [4840, 4842, 4843, 4844]
    + list(range(4850, 4855)) + [4856, 4857, 4858, 4860, 4861, 4862, 4863, 4864, 4865, 4866]
)]
SN2010 = "https://network.nvidia.com/files/doc-2020/pb-sn2010.pdf"
SN3000 = "https://www.nvidia.com/content/dam/en-zz/Solutions/networking/sn3000-series-datasheet-1557133.pdf"
IGW100 = "https://www.maipu.com/Goods/Details?id=1075"
IGW200 = "https://www.maipu.com/Goods/Details/1076"
IGW500 = "https://www.maipu.com/upfiles/tinymce/files/20261120/da69deac35134961a38b4c1176309e8c.pdf"
IAP615 = "https://www.maipu.com/upfiles/tinymce/files/20250917/3231a2cbdd294b68b119bd3f24b77934.pdf"
PDFS = {
    "wap54g": ("网络-领势/linksys-wap54g-datasheet.pdf", "https://downloads.linksys.com/downloads/datasheet/WAP54G-EU_V10_DS_A-WEB,0.pdf"),
    "wrt54g": ("网络-领势/linksys-wrt54g-userguide.pdf", "https://downloads.linksys.com/downloads/userguide/WRT54G_UG_WEB_20070529.pdf"),
    "wrt1200": ("网络-领势/linksys-wrt1200ac-datasheet.pdf", "https://downloads.linksys.com/downloads/datasheet/WRT1200AC.pdf"),
    "wrt150": ("网络-领势/linksys-wrt150n-userguide.pdf", "https://downloads.linksys.com/downloads/userguide/1224638359127/WRT150N_ug.pdf"),
    "wrt160": ("网络-领势/linksys-wrt160n-datasheet.pdf", "https://downloads.linksys.com/downloads/datasheet/WRT160N_V10_DS_A.pdf"),
    "wrt310": ("网络-领势/linksys-wrt310n-userguide.pdf", "https://downloads.linksys.com/downloads/userguide/WRT310N_V20_UG_NC-WEB,0.pdf"),
    "wrt54gs": ("网络-领势/linksys-wrt54gs-userguide.pdf", "https://downloads.linksys.com/downloads/userguide/1224638364604/wrt54gs_ug_1.pdf"),
    "sn2010": ("网络-迈络思/nvidia-sn2010-brief.pdf", SN2010),
    "iap615": ("网络-迈普/maipu-iap300-615-pe.pdf", IAP615),
    "igw500": ("网络-迈普/maipu-igw500-500-series.pdf", IGW500),
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一节。", "confidence": "高",
        "source_kind": "官网", "source_name": brand.split("/")[0], "site": brand.split("/")[0],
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


def ports(text):
    return [("接口", "端口", text)]


SN_PORTS = "18个SFP28口，4个QSFP28口"
SN_FIELDS = [("接口", "端口", SN_PORTS), ("结构", "高度", "1U")]
ROWS = [
    exact("NET-04798", "WAP54G", LK, PDFS["wap54g"][1], "1个10/100自适应网口",
          "数据表型号是 WAP54G。端口是1个10/100自适应口。12伏是外置电源，没有写成功耗。48毫米不是U。没有抄 WAP54GPE 或 WAP55AG。",
          ports("1个10/100自适应网口"), pdf="wap54g"),
    miss("NET-04799", "WAP54GPE", LK, zol("领势 WAP54GPE"),
         "领势下载页和中关村都没有标题正好是 WAP54GPE 的端口小节。没有抄 WAP54G。"),
    miss("NET-04800", "WAP55AG", LK, zol("领势 WAP55AG"),
         "中关村用这个型号检索，打开到的参数页标题是石头P55扫地机器人，不是 WAP55AG。没有抄 WAP54G。"),
    miss("NET-04801", "WRH54G", LK, zol("领势 WRH54G"),
         "领势官网和中关村都没有标题正好是 WRH54G 的端口小节。没有并进 WRT54G。"),
    exact("NET-04802", "WRT1200AC", LK, PDFS["wrt1200"][1], "1个千兆WAN，4个千兆LAN，1个USB 3.0，1个eSATA/USB 2.0",
          "数据表型号是 WRT1200AC。端口是1个千兆WAN、4个千兆LAN、1个USB 3.0和1个eSATA/USB 2.0。12伏2.5安是适配器。无线速率没有写成网口速率。",
          ports("1个千兆WAN口，4个千兆LAN口，1个USB 3.0口，1个eSATA/USB 2.0口"), pdf="wrt1200"),
    exact("NET-04803", "WRT150N", LK, PDFS["wrt150"][1], "1个Internet口，4个以太网口",
          "用户手册型号是 WRT150N。后面板是1个Internet口和以太网口1到4。规格栏没有写这些口的速率，没有从802.3u猜成百兆。12伏1安是适配器。38毫米不是U。",
          ports("1个Internet口，4个以太网口（1到4）"), pdf="wrt150"),
    exact("NET-04804", "WRT160N", LK, PDFS["wrt160"][1], "4个10/100以太网口，1个Internet口",
          "数据表型号是 WRT160N。正文写4个10/100以太网口，规格栏另列 Internet 口，没有写 Internet 的速率。没有抄 WRT150N。",
          ports("4个10/100以太网口，1个Internet口"), pdf="wrt160"),
    miss("NET-04805", "WRT1900AC-AP", LK, zol("领势 WRT1900AC-AP"),
         "中关村用这个型号检索，打开到的参数页标题是巫1900 DVD播放器，不是 WRT1900AC-AP。没有从1900猜速率。"),
    miss("NET-04806", "WRT300N", LK, zol("领势 WRT300N"),
         "中关村用这个型号检索，打开到的参数页标题是曼富图300N三脚架，不是 WRT300N。没有从300猜速率。"),
    exact("NET-04807", "WRT310N", LK, PDFS["wrt310"][1], "1个千兆Internet口，4个千兆以太网口",
          "用户手册型号是 WRT310N。后面板写 Internet 是千兆口，1到4也是千兆口。没有抄 WRT300N。",
          ports("1个千兆Internet口，4个千兆以太网口"), pdf="wrt310"),
    third("NET-04808", "WRT320N", LK, "https://detail.zol.com.cn/193/192081/param.shtml",
          "1个WAN口，4个LAN口",
          "中关村参数页标题是 LINKSYS WRT320N。网络接口是1个WAN口和4个LAN口，没有写速率。没有从型号猜成千兆。",
          ports("1个WAN口，4个LAN口")),
    miss("NET-04809", "WRT330N", LK, zol("领势 WRT330N"),
         "中关村用这个型号检索，打开到的参数页标题是双飞燕鼠标，不是 WRT330N。没有抄 WRT320N。"),
    exact("NET-04810", "WRT54G", LK, PDFS["wrt54g"][1], "1个10/100 Internet口，4个10/100 LAN口",
          "用户手册型号是 WRT54G。规格写1个10/100 Internet口和4个10/100 LAN口。12伏0.5安是适配器。48毫米不是U。无线54Mbps没有写成网口速率。没有抄 WRT54GS。",
          ports("1个10/100 Internet口，4个10/100 LAN口"), pdf="wrt54g"),
    miss("NET-04811", "WRT54G2", LK, zol("领势 WRT54G2"),
         "领势官网和中关村都没有标题正好是 WRT54G2 的端口小节。没有抄 WRT54G。"),
    miss("NET-04812", "WRT54GC", LK, zol("领势 WRT54GC"),
         "领势官网和中关村都没有标题正好是 WRT54GC 的端口小节。没有抄 WRT54G，也没有并进 V2。"),
    miss("NET-04813", "WRT54GC(V2版)", LK, zol("领势 WRT54GC V2"),
         "领势官网和中关村都没有标题正好是 WRT54GC V2 的端口小节。没有并进不带 V2 的 WRT54GC。"),
    exact("NET-04814", "WRT54GS", LK, PDFS["wrt54gs"][1], "1个10/100 Internet口，4个10/100 LAN口",
          "用户手册型号是 WRT54GS。规格写1个10/100 Internet口和4个10/100 LAN口。48毫米不是U。没有抄 WRT54G，无线54Mbps没有写成网口速率。",
          ports("1个10/100 Internet口，4个10/100 LAN口"), pdf="wrt54gs"),
    miss("NET-04815", "WRT54GX", LK, zol("领势 WRT54GX"),
         "领势官网和中关村都没有标题正好是 WRT54GX 的端口小节。没有抄 WRT54GS。"),
    miss("NET-04816", "WRV54G", LK, zol("领势 WRV54G"),
         "领势官网和中关村都没有标题正好是 WRV54G 的端口小节。没有抄 WRT54G。"),
    exact("NET-04822", "MSN2010-CB2FC", ML, SN2010, f"{SN_PORTS}；高度1U",
          "SN2010 订货表这一行的标题是 MSN2010-CB2FC，写明18个SFP28、4个QSFP28和1U。43.8毫米没有换成U。2个交流电源是电源模块。简介里的57瓦和手册里的66瓦对不上，功耗没有写入。分接口没有写成固定口。没有抄已经有规格的 MSN2010-CB2F。",
          SN_FIELDS, pdf="sn2010"),
    exact("NET-04823", "MSN2010-CB2R", ML, SN2010, f"{SN_PORTS}；高度1U",
          "SN2010 订货表这一行的标题是 MSN2010-CB2R，写明18个SFP28、4个QSFP28和1U。没有把 CB2FC 的行抄过来，两行各自都写了这组口。57瓦和66瓦对不上，功耗没有写入。",
          SN_FIELDS, pdf="sn2010"),
    exact("NET-04825", "MSN2100-CB2FC", ML, "https://networking-docs.nvidia.com/sn2000hw/latest/ordering-information",
          "16个QSFP28口；高度1U",
          "订货表这一行的标题是 MSN2100-CB2FC，写明16个QSFP28口和1U。2个交流电源是电源模块。分接成64口没有写成固定口。没有抄已经有规格的 MSN2100-CB2F。",
          [("接口", "端口", "16个QSFP28口"), ("结构", "高度", "1U")]),
    exact("NET-04828", "MSN2700-CS2FC", ML, "https://networking-docs.nvidia.com/sn2000hw/latest/ordering-information",
          "32个QSFP28口；高度1U",
          "订货表这一行的标题是 MSN2700-CS2FC，写明32个QSFP28口和1U。没有抄已经有规格的 MSN2700-CS2F，分接口没有写成固定口。",
          [("接口", "端口", "32个QSFP28口"), ("结构", "高度", "1U")]),
    review("NET-04829", "MSN3420-CB2F", ML, SN3000,
           "同一份 SN3000 规格表里，MSN3420-CB2F 这一行写48个SFP28和6个QSFP28，同页系列说明和相邻订货号写12个QSFP28。口数对不上，没有写入。没有抄 MSN3700。"),
    exact("NET-04830", "MSN3700-CS2F", ML, SN3000, "32个QSFP28口；高度1U",
          "SN3000 规格表 SKU 行的标题是 MSN3700-CS2F，写明32个QSFP28口和1U。分接成128口没有写成固定口。同页吞吐量有6.4Tb/s和3.2Tb/s两说，交换容量没有写入。没有抄 MSN3420。",
          [("接口", "端口", "32个QSFP28口"), ("结构", "高度", "1U")]),
    miss("NET-04833", "IAP200", MP, zol("迈普 IAP200"),
         "迈普官网没有标题正好是 IAP200 的端口小节。没有抄已经有规格的 IAP300，也没有从型号编口数。"),
    miss("NET-04834", "IAP200-215-PE", MP, zol("迈普 IAP200-215-PE"),
         "中关村打开到的是柯尼卡美能达215复印机。迈普官网没有这一款自己的端口小节。没有从215猜口数，也没有把 PoE 抄给别的型号。"),
    miss("NET-04835", "IAP200-515-PE", MP, zol("迈普 IAP200-515-PE"),
         "迈普官网没有标题正好是 IAP200-515-PE 的端口小节。没有从515猜口数，也没有抄 IAP200-215-PE。"),
    miss("NET-04836", "IAP200-520-PE", MP, zol("迈普 IAP200-520-PE"),
         "迈普官网没有标题正好是 IAP200-520-PE 的端口小节。没有从520猜口数。"),
    miss("NET-04837", "IAP200-620-PE", MP, zol("迈普 IAP200-620-PE"),
         "迈普官网没有标题正好是 IAP200-620-PE 的端口小节。没有从620猜口数。"),
    miss("NET-04838", "IAP200-720-PE", MP, zol("迈普 IAP200-720-PE"),
         "迈普官网没有标题正好是 IAP200-720-PE 的端口小节。没有从720猜口数。"),
    exact("NET-04840", "IAP300-615-PE", MP, IAP615, "1个千兆PoE口，1个千兆口",
          "产品规格表型号是 IAP300-615-PE。业务口是1个10/100/1000 PoE口（LAN1，802.3af）和1个10/100/1000口（LAN0）。页面没有写出PoE瓦数。没有抄 IAP300 或其他 IAP300 后缀。",
          ports("1个10/100/1000 PoE口（LAN1），1个10/100/1000口（LAN0）"), pdf="iap615"),
    miss("NET-04842", "IAP300-626-PTE", MP, zol("迈普 IAP300-626-PTE"),
         "中关村打开到的是阿里亚特626酸奶机。迈普官网没有 IAP300-626-PTE 自己的端口小节。没有抄 IAP300-615-PE。"),
    miss("NET-04843", "IAP300-630-PTE", MP, zol("迈普 IAP300-630-PTE"),
         "中关村打开到的是捷马630刻字机。迈普官网没有 IAP300-630-PTE 自己的端口小节。没有抄已经有规格的 IAP300-830-PTE。"),
    review("NET-04844", "IAP300-815-PE", MP, "https://www.maipu.com/Goods/Details/1080",
           "同一产品页把 IAP300-815-PE 分成 V2 和 V3。V2 是1个PoE千兆加1个千兆，V3 是1个PoE千兆加4个千兆。这一条没有版本号，口数对不上，没有写入。没有改已经有规格的 V3。"),
    miss("NET-04850", "IGW400", MP, zol("迈普 IGW400"),
         "迈普官网没有标题正好是 IGW400 的端口列。没有抄 IGW500。"),
    miss("NET-04851", "IGW400-1000", MP, zol("迈普 IGW400-1000"),
         "迈普官网没有标题正好是 IGW400-1000 的端口列。没有抄 IGW500-1000。"),
    miss("NET-04852", "IGW400-100-P", MP, zol("迈普 IGW400-100-P"),
         "迈普官网没有标题正好是 IGW400-100-P 的端口列。没有抄 IGW500-100-P 的PoE。"),
    miss("NET-04853", "IGW400-200-P", MP, zol("迈普 IGW400-200-P"),
         "迈普官网没有标题正好是 IGW400-200-P 的端口列。没有抄 IGW500-200-P。"),
    miss("NET-04854", "IGW400-500", MP, zol("迈普 IGW400-500"),
         "迈普官网没有标题正好是 IGW400-500 的端口列。没有抄 IGW500-500。"),
    exact("NET-04856", "IGW500-100", MP, IGW100, "5个千兆电口",
          "产品页规格表这一列的标题是 IGW500-100。物理口是5个千兆RJ45，PoE栏是空。交流电源没有写成瓦数。440×208×44毫米不是U。原摘要是系列页碎片，已换成这一列的口数。没有抄 IGW500-100-P。",
          ports("5个千兆RJ45口")),
    exact("NET-04857", "IGW500-1000", MP, IGW500, "8个千兆电口，2个千兆SFP，1个Console，1个USB；高度1U",
          "订货信息这一行的标题是 IGW500-1000，写明8个1000M电口和2个1000M SFP。规格表这一列的物理口、Console和USB与订货行一致，尺寸格写了440×330×44.2毫米（1U）。固定交流电源没有写成瓦数。没有抄 IGW500-1500，也没有抄 IGW500-500 的带机量。",
          ports("8个10/100/1000电口，2个1G SFP口，1个RJ45 Console，1个USB2.0") + [("结构", "高度", "1U")], pdf="igw500"),
    exact("NET-04858", "IGW500-100-P", MP, IGW100, "5个千兆电口，其中4个PoE；PoE 55瓦",
          "产品页规格表这一列的标题是 IGW500-100-P。物理口是5个千兆RJ45，其中4个PoE、共55瓦。外置PoE适配器不是整机功耗。没有抄不带 P 的 IGW500-100。原摘要已换成这一列。",
          ports("5个千兆RJ45口，其中4个PoE口") + [("电源", "PoE功率", "4个PoE口共55瓦")]),
    exact("NET-04860", "IGW500-200", MP, IGW200, "12个千兆电口",
          "产品页规格表这一列的标题是 IGW500-200。物理口是12个千兆RJ45，PoE栏是空。交流电源没有写成瓦数。没有抄 IGW500-200-P。原摘要已换成这一列。",
          ports("12个千兆RJ45口")),
    exact("NET-04861", "IGW500-200-P", MP, IGW200, "12个千兆电口，其中8个PoE；PoE 100瓦",
          "产品页规格表这一列的标题是 IGW500-200-P。12个千兆RJ45，其中8个PoE、共100瓦。外置适配器不是整机功耗。没有抄 IGW500-200。",
          ports("12个千兆RJ45口，其中8个PoE口") + [("电源", "PoE功率", "8个PoE口共100瓦")]),
    exact("NET-04862", "IGW500-500", MP, IGW500, "8个千兆电口，2个千兆SFP，1个Console，1个USB；高度1U",
          "订货信息这一行的标题是 IGW500-500，写明8个1000M电口和2个1000M SFP。规格表这一列的物理口、Console和USB与订货行一致，尺寸格写了440×330×44.2毫米（1U）。没有抄 IGW500-1000 的带机量。",
          ports("8个10/100/1000电口，2个1G SFP口，1个RJ45 Console，1个USB2.0") + [("结构", "高度", "1U")], pdf="igw500"),
    miss("NET-04863", "IS150", MP, zol("迈普 IS150"),
         "迈普官网没有标题正好是 IS150 的端口小节。没有抄 IS160 或 IS170。"),
    miss("NET-04864", "IS160", MP, zol("迈普 IS160"),
         "迈普官网没有标题正好是 IS160 的端口小节。没有抄 IS150。"),
    miss("NET-04865", "IS170", MP, zol("迈普 IS170"),
         "迈普官网没有标题正好是 IS170 的端口小节。没有抄 IS150。"),
    exact("NET-04866", "IS230-54TXP-AC", MP, "https://www.maipu.com/Goods/Details/1327",
          "48个千兆电口，4个万兆SFP+；PoE单口最大30瓦，整机最大380瓦；不含PoE不大于50瓦",
          "产品页标题是 IS230-54TXP-AC。物理口是48个10/100/1000和4个10G SFP+。PoE整机最大380瓦、单口最大30瓦。不含PoE的功耗不大于50瓦。型号里的AC没有另写成瓦数，54没有拿来猜口数。44.2毫米不是U。原摘要只点了型号名，已换成这一页的口数。",
          [("接口", "端口", "48个10/100/1000电口，4个10G SFP+口"),
           ("电源", "PoE功率", "单口最大30瓦，整机最大380瓦"),
           ("电源", "设备功耗", "不含PoE不大于50瓦")]),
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
    if seen != TARGET_IDS or len(ROWS) != 50:
        raise RuntimeError((len(ROWS), [a for a, b in zip(seen, TARGET_IDS) if a != b][:5]))
    if counts != {"完全匹配": 20, "三方": 1, "仍未找到": 27, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 32:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46721:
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
    for standard_id in ("NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655"):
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
    if len(new_ids) != 21 or new_ids[0] <= 46721 or new_ids != list(range(new_ids[0], new_ids[0] + 21)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46721:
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
    detail, params, pending, third_sheet = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(3468, 2).value != "NET-04797" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(231, 2).value != "NET-04655" or pending.max_row != 231 or third_sheet.max_row != 533 or wb["并入别名"].max_row != 38 or params.max_row != 8015:
        raise SystemExit("附表边界不对")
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
    if detail.cell(3468, 2).value != "NET-04797" or detail.cell(START, 2).value != "NET-04798" or detail.cell(3518, 2).value != "NET-04866":
        raise SystemExit("追加不对")
    if detail.cell(3519, 2).value or pending.max_row != 233 or third_sheet.max_row != 534 or params.max_row != 8047:
        raise SystemExit(f"params {params.max_row} third {third_sheet.max_row} pending {pending.max_row}")
    detail.auto_filter.ref = "A1:P3518"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 20，系列级参数 0，三方 1，仍未找到 27，待核 2，并入别名 0。MSN3420-CB2F 和 IAP300-815-PE 同一页口数对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 20, 0, 1, 27, 2, 0)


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

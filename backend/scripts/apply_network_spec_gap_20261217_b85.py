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
BATCH = "网络规格补采20261217-b85"
START = 4119
TP = "普联/TP-LINK"
ZOL = "中关村在线"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46907))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893]
P_641 = "https://static.tp-link.com/resources/software/200977200649.pdf"
P_700 = "https://static.tp-link.com/resources/document/TL-WR700N_V1_User_Gudie_1910010524.pdf"
P_702 = "https://static.tp-link.com/res/down/doc/ar-eg/TL-WR702N_1.0.pdf"
P_706 = "https://service.tp-link.com.cn/download/20121220164026.pdf"
P_710 = "https://www.tp-link.com.cn/product_231.html"
P_720 = "https://service.tp-link.com.cn/download/20146/TL-WR720N%20V4.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%972.0.0.pdf"
P_740 = "https://service.tp-link.com.cn/download/2012228201034.pdf"
P_800 = "https://service.tp-link.com.cn/download/20111012111222.pdf"
P_841 = "https://static.tp-link.com/2018/201804/20180409/TL-WR841N%2014.0.pdf"
P_845 = "https://service.tp-link.com.cn/download/20148/TL-WR845N%20V4.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%973.0.0.pdf"
P_880 = "https://service.tp-link.com.cn/download/20136/TL-WR880N%20V1.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%971.0.0.pdf"
P_882 = "https://service.tp-link.com.cn/download/20145/TL-WR882N%20V1.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%971.0.0.pdf"
P_886 = "https://service.tp-link.com.cn/download/20153/TL-WR886N%20V3.0%E8%AF%A6%E7%BB%86%E9%85%8D%E7%BD%AE%E6%8C%87%E5%8D%971.0.0.pdf"
P_886G = "https://www.tp-link.com.cn/product_733.html"
P_941 = "https://service.tp-link.com.cn/download/2012510140262.pdf"
P_WTR = "https://www.tp-link.com.cn/product_795.html"
P_881 = "https://detail.zol.com.cn/360/359333/param.shtml"
P_890 = "https://detail.zol.com.cn/1099/1098620/param.shtml"
PDFS = {
    "wr641": ("网络-普联/tp-link-wr641g.pdf", P_641),
    "wr700": ("网络-普联/tp-link-wr700n.pdf", P_700),
    "wr702": ("网络-普联/tp-link-wr702n.pdf", P_702),
    "wr706": ("网络-普联/tp-link-wr706n.pdf", P_706),
    "wr740": ("网络-普联/tp-link-wr740n.pdf", P_740),
    "wr800": ("网络-普联/tp-link-wr800n.pdf", P_800),
    "wr841": ("网络-普联/tp-link-wr841n-v14.pdf", P_841),
    "wr845": ("网络-普联/tp-link-wr845n.pdf", P_845),
    "wr880": ("网络-普联/tp-link-wr880n.pdf", P_880),
    "wr882": ("网络-普联/tp-link-wr882n.pdf", P_882),
    "wr886": ("网络-普联/tp-link-wr886n.pdf", P_886),
    "wr941": ("网络-普联/tp-link-wr941n.pdf", P_941),
}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734",
)
FE4 = [("接口", "端口", "4个10/100M RJ45 LAN口，1个10/100M RJ45 WAN口")]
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


def gone(standard_id, model, basis):
    return miss(standard_id, model, zol("TP-LINK " + model), basis)


def fe(rate):
    return FE4 + [("无线", "无线速率", rate)]


ROWS = [
    gone("NET-05774", "TL-WR340G", "没有标题正好是 TL-WR340G 的端口列。和 TL-WR340GD 合订的用户指南不是这一款单独的规格，加号没有并。" + MISS),
    gone("NET-05775", "TL-WR340G+", "没有标题正好是 TL-WR340G+ 的端口列。加号没有并进 TL-WR340G。" + MISS),
    gone("NET-05776", "TL-WR341G", "没有标题正好是 TL-WR341G 的端口列。没有抄 TL-WR340G。" + MISS),
    gone("NET-05777", "TL-WR541G", "没有标题正好是 TL-WR541G 的端口列。加号没有并。" + MISS),
    gone("NET-05778", "TL-WR541G+", "没有标题正好是 TL-WR541G+ 的端口列。加号没有并进 TL-WR541G。" + MISS),
    gone("NET-05779", "TL-WR542G", "没有标题正好是 TL-WR542G 的端口列。加号没有并。" + MISS),
    gone("NET-05780", "TL-WR542G+", "没有标题正好是 TL-WR542G+ 的端口列。加号没有并进 TL-WR542G。" + MISS),
    gone("NET-05781", "TL-WR640G", "没有标题正好是 TL-WR640G 的端口列。没有抄 TL-WR641G。" + MISS),
    exact("NET-05782", "TL-WR641G", P_641,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高108Mbps",
          "普联用户指南标题是 TL-WR641G。特性和附录都是1个10/100M WAN和4个10/100M LAN。无线速率最高108Mbps，没有写成网口。没有抄 TL-WR640G 或 TL-WR642G，加号没有并。",
          fe("最高108Mbps"), pdf="wr641"),
    gone("NET-05783", "TL-WR641G+", "没有标题正好是 TL-WR641G+ 的端口列。加号没有并进 TL-WR641G。" + MISS),
    gone("NET-05784", "TL-WR642G", "没有标题正好是 TL-WR642G 的端口列。没有抄 TL-WR641G。" + MISS),
    gone("NET-05785", "TL-WR642G+", "没有标题正好是 TL-WR642G+ 的端口列。加号没有并进 TL-WR642G。" + MISS),
    exact("NET-05786", "TL-WR700N", P_700,
          "1个10/100M LAN/WAN口；无线最高150Mbps",
          "普联用户指南标题是 TL-WR700N。附录是1个10/100Mbps LAN/WAN口。无线最高150Mbps，没有写成网口。没有抄 TL-WR702N、TL-WR706N 或 TL-WR710N。",
          [("接口", "端口", "1个10/100M RJ45 LAN/WAN口"), ("无线", "无线速率", "最高150Mbps")],
          pdf="wr700"),
    exact("NET-05787", "TL-WR702N", P_702,
          "1个10/100M WAN/LAN口；无线最高150Mbps",
          "普联规格书标题是 TL-WR702N。接口是1个10/100Mbps WAN/LAN口。无线最高150Mbps，没有写成网口。没有抄 TL-WR700N 或 TL-WR703N。",
          [("接口", "端口", "1个10/100M RJ45 WAN/LAN口"), ("无线", "无线速率", "最高150Mbps")],
          pdf="wr702"),
    gone("NET-05788", "TL-WR703N", "下载页标题是 TL-WR703N，正文规格没有打开。没有从 TL-WR702N 抄口数。" + MISS),
    exact("NET-05789", "TL-WR706N", P_706,
          "1个10/100M LAN/WAN口；无线最高150Mbps",
          "普联配置指南标题是 TL-WR706N。特性和附录都是1个10/100M LAN/WAN口。11n最高150Mbps是无线速率，没有写成网口。18dBm是发射功率，没有当成整机功耗。没有抄 TL-WR700N。",
          [("接口", "端口", "1个10/100M RJ45 LAN/WAN口"), ("无线", "无线速率", "11n最高150Mbps")],
          pdf="wr706"),
    gone("NET-05790", "TL-WR708N", "没有标题正好是 TL-WR708N 的端口列。没有抄 TL-WR706N。" + MISS),
    exact("NET-05791", "TL-WR710N", P_710,
          "1个10/100M LAN/WAN口，1个10/100M LAN口；无线最高150Mbps",
          "普联产品页标题是 TL-WR710N。接口是1个10/100M LAN/WAN口和1个10/100M LAN口。无线速率150Mbps，没有写成网口。USB口写的是DC 5V/1A电源输出，没有当成整机功耗，也没有写成网口。没有抄 TL-WR700N。机架高度2没有改。",
          [("接口", "端口", "1个10/100M RJ45 LAN/WAN口，1个10/100M RJ45 LAN口"), ("无线", "无线速率", "最高150Mbps")]),
    review("NET-05792", "TL-WR720N", P_720,
           "英文规格书和用户指南标题是 TL-WR720N，写2个10/100M LAN和1个10/100M WAN。中文V4配置指南同一款写1个10/100M LAN/WAN和1个LAN口。两份文档口数对不上，整条待核，没有写入。机架高度2没有改。"),
    exact("NET-05793", "TL-WR740N", P_740,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高150Mbps",
          "普联配置指南标题是 TL-WR740N。特性和附录都是4个10/100M LAN和1个10/100M WAN。11n最高150Mbps是无线速率，没有写成网口。18dBm是发射功率，没有当成整机功耗。没有抄 TL-WR741N。机架高度2没有改。",
          fe("11n最高150Mbps"), pdf="wr740"),
    gone("NET-05794", "TL-WR741N", "和 TL-WR742N 合订的指南不是这一款单独的端口列。没有抄 TL-WR740N。" + MISS),
    gone("NET-05795", "TL-WR742N", "和 TL-WR741N 合订的指南不是这一款单独的端口列。没有抄 TL-WR741N。" + MISS),
    gone("NET-05796", "TL-WR743N", "没有标题正好是 TL-WR743N 的端口列。" + MISS),
    gone("NET-05797", "TL-WR745N", "没有标题正好是 TL-WR745N 的端口列。" + MISS),
    gone("NET-05798", "TL-WR746N", "没有标题正好是 TL-WR746N 的端口列。" + MISS),
    exact("NET-05799", "TL-WR800N", P_800,
          "1个10/100M LAN/WAN口；无线最高300Mbps",
          "普联配置指南标题是 TL-WR800N。特性是1个10/100M LAN/WAN自动切换口。最高300Mbps是无线速率，没有写成网口，也没有抄给旁边的型号。",
          [("接口", "端口", "1个10/100M RJ45 LAN/WAN口"), ("无线", "无线速率", "最高300Mbps")],
          pdf="wr800"),
    gone("NET-05800", "TL-WR802N", "快速安装指南标题是 TL-WR802N，只写了有线接口随模式当WAN或LAN，没有写速率和口数。没有从 TL-WR800N 抄。" + MISS),
    gone("NET-05801", "TL-WR820N", "没有标题正好是 TL-WR820N 的端口列。机架高度2没有改。" + MISS),
    gone("NET-05802", "TL-WR830N", "没有标题正好是 TL-WR830N 的端口列。机架高度2没有改。" + MISS),
    gone("NET-05803", "TL-WR840N", "没有标题正好是 TL-WR840N 的端口列。机架高度2没有改。" + MISS),
    exact("NET-05804", "TL-WR841N", P_841,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高300Mbps",
          "普联规格书标题是 TL-WR841N。V12、V13、V14都是4个10/100Mbps LAN和1个10/100Mbps WAN，无线最高300Mbps。9V DC/0.6A写的是外置电源，没有当成整机功耗。没有抄 TL-WR840N。",
          fe("最高300Mbps"), pdf="wr841"),
    gone("NET-05805", "TL-WR842+", "没有标题正好是 TL-WR842+ 的端口列。加号没有并进 TL-WR842N。" + MISS),
    gone("NET-05806", "TL-WR842N", "V7/V8配置指南标题是 TL-WR842N，正文没有写出口数。没有从型号猜，也没有抄 TL-WR841N。" + MISS),
    gone("NET-05807", "TL-WR843N", "没有标题正好是 TL-WR843N 的端口列。" + MISS),
    exact("NET-05808", "TL-WR845N", P_845,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高300Mbps",
          "普联配置指南标题是 TL-WR845N。特性和附录都是4个10/100M LAN和1个10/100M WAN。11n最高300Mbps是无线速率，没有写成网口。20dBm是发射功率，没有当成整机功耗。没有抄 TL-WR841N。",
          fe("11n最高300Mbps"), pdf="wr845"),
    gone("NET-05809", "TL-WR846N", "没有标题正好是 TL-WR846N 的端口列。" + MISS),
    gone("NET-05810", "TL-WR847N", "没有标题正好是 TL-WR847N 的端口列。" + MISS),
    exact("NET-05811", "TL-WR880N", P_880,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高450Mbps",
          "普联配置指南标题是 TL-WR880N。特性和附录都是4个10/100M LAN和1个10/100M WAN。11n最高450Mbps是无线速率，没有写成网口。没有并进 TL-WR880N（新款），新款两个字没有去掉。",
          fe("11n最高450Mbps"), pdf="wr880"),
    gone("NET-05812", "TL-WR880N（新款）", "没有标题正好是 TL-WR880N（新款） 的端口列。新款没有去掉，也没有抄 TL-WR880N 的4个百兆口。" + MISS),
    third("NET-05813", "TL-WR881N", P_881,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高450Mbps",
          "中关村参数页标题是 TP-LINK TL-WR881N。网络接口是1个10/100Mbps WAN口和4个10/100Mbps LAN口。最高传输速率450Mbps是无线速率，没有写成网口。没有抄 TL-WR880N 或 TL-WR882N。",
          fe("最高450Mbps")),
    exact("NET-05814", "TL-WR882N", P_882,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高450Mbps",
          "普联配置指南标题是 TL-WR882N。特性和附录都是4个10/100M LAN和1个10/100M WAN。11n最高450Mbps是无线速率，没有写成网口。20dBm是发射功率，没有当成整机功耗。没有抄 TL-WR881N。",
          fe("11n最高450Mbps"), pdf="wr882"),
    gone("NET-05815", "TL-WR885N", "没有标题正好是 TL-WR885N 的端口列。" + MISS),
    exact("NET-05816", "TL-WR886N", P_886,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高450Mbps",
          "普联配置指南标题是 TL-WR886N。特性和附录都是4个10/100M LAN和1个10/100M WAN，产品页同一款也是这4个百兆LAN和1个百兆WAN。最高450Mbps是无线速率，没有写成网口。没有抄到千兆版。",
          fe("最高450Mbps"), pdf="wr886"),
    exact("NET-05817", "TL-WR886N千兆版", P_886G,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口；无线最高450Mbps",
          "普联产品页标题是 TL-WR886N千兆版。以太网端口是4个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN。最高450Mbps是无线速率，没有写成网口。没有抄 TL-WR886N 的百兆口。",
          [("接口", "端口", "4个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"), ("无线", "无线速率", "最高450Mbps")]),
    third("NET-05818", "TL-WR890N", P_890,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高450Mbps",
          "中关村参数页标题是 TP-LINK TL-WR890N。网络接口是1个10/100Mbps WAN口和4个10/100Mbps LAN口。最高传输速率450Mbps是无线速率，没有写成网口。库里千兆版的百兆口碎片没有当成依据，也没有抄到千兆版。",
          fe("最高450Mbps")),
    gone("NET-05819", "TL-WR890N千兆版", "介绍页标题是 TL-WR890N千兆版，只说WAN和LAN支持千兆，接口数量要看规格表，正文没有口数。没有把百兆口抄过来。" + MISS),
    exact("NET-05820", "TL-WR941N", P_941,
          "4个10/100M LAN口，1个10/100M WAN口；无线最高300Mbps",
          "普联配置指南标题是 TL-WR941N。特性和附录都是4个10/100M LAN和1个10/100M WAN。11n最高300Mbps是无线速率，没有写成网口。20dBm是发射功率，没有当成整机功耗。没有并进 TL-WR941N(450Mbps)，括号里的450Mbps没有去掉。",
          fe("11n最高300Mbps"), pdf="wr941"),
    gone("NET-05821", "TL-WR941N(450Mbps)", "没有标题正好是 TL-WR941N(450Mbps) 的端口列。括号里的450Mbps没有去掉，也没有抄 TL-WR941N 的300Mbps和百兆口。" + MISS),
    gone("NET-05822", "TL-WR960N", "没有标题正好是 TL-WR960N 的端口列。没有抄 TL-WR941N。" + MISS),
    exact("NET-05823", "TL-WTR9200", P_WTR,
          "4个10/100/1000M LAN口，1个10/100/1000M WAN口；2.4GHz 400Mbps，5GHz 867Mbps，5GHz 1733Mbps",
          "普联产品页标题是 TL-WTR9200。以太网端口是4个10/100/1000Mbps LAN和1个10/100/1000Mbps WAN。无线速率3000Mbps拆成2.4GHz 400Mbps、5GHz 867Mbps和5GHz 1733Mbps，与简介合得上，没有写成网口。WTR没有并进WR。机架高度4没有改。",
          [("接口", "端口", "4个10/100/1000M RJ45 LAN口，1个10/100/1000M RJ45 WAN口"),
           ("无线", "无线速率", "2.4GHz 400Mbps，5GHz 867Mbps，5GHz 1733Mbps")]),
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
    if counts != {"完全匹配": 15, "三方": 2, "仍未找到": 32, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 34:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46906:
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
    if len(new_ids) != 17 or new_ids[0] <= 46906 or new_ids != list(range(new_ids[0], new_ids[0] + 17)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46906:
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
    if detail.cell(4118, 2).value != "NET-05773" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(247, 2).value != "NET-05734" or pending.max_row != 247 or third_sheet.max_row != 559 or alias.max_row != 40 or params.max_row != 8362:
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
    if detail.cell(4118, 2).value != "NET-05773" or detail.cell(START, 2).value != "NET-05774" or detail.cell(4168, 2).value != "NET-05823":
        raise SystemExit("追加不对")
    if detail.cell(4169, 2).value or pending.max_row != 248 or pending.cell(247, 2).value != "NET-05734" or pending.cell(248, 2).value != "NET-05792" or third_sheet.max_row != 561 or third_sheet.cell(560, 2).value != "NET-05813" or third_sheet.cell(561, 2).value != "NET-05818" or alias.max_row != 40 or params.max_row != 8396:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4168"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 15，系列级参数 0，三方 2，仍未找到 32，待核 1，并入别名 0。口数按各自标题写入。TL-WR720N 两份手册口数对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 15, 0, 2, 32, 1, 0)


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

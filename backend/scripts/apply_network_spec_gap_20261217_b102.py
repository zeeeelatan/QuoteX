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
BATCH = "网络规格补采20261217-b102"
START = 4969
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47065))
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
    "NET-06838", "NET-06870",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, brand, site):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def third(standard_id, model, url, summary, basis, fields, brand=DCN):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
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
    gone("NET-06918", "SP-WA150", "没有抄已经有规格的 SP-WA300X，也没有从150猜无线速率。", "仕/SHI", "仕的官网"),
    gone("NET-06919", "SP-WA300L", "L留着，没有抄 SP-WA150 或 SP-WA300X。", "仕/SHI", "仕的官网"),
    gone("NET-06921", "SP-WL300A", "A留着，没有从300猜无线速率，也没有抄 SP-WA300L。", "仕/SHI", "仕的官网"),
    gone("NET-06922", "SP-WR1200M", "M留着，没有从1200猜无线速率或口数。", "仕/SHI", "仕的官网"),
    gone("NET-06923", "SP-WR300", "没有抄 SP-WR750M，也没有从300猜口数。", "仕/SHI", "仕的官网"),
    gone("NET-06924", "SP-WR750M", "M留着，没有抄 SP-WR300。", "仕/SHI", "仕的官网"),
    gone("NET-06925", "B1001", "没有从1001猜口数。", "手由宝/SHOUYOUBAO", "手由宝官网"),
    gone("NET-06926", "DCLB-2000L", "曙光产品列表没有 DCLB-2000L。L留着，没有抄 DCLB-6300AD 的6Gbps，也没有抄 DCLB-6100AD 的2Gbps。", "曙光/Sugon", "曙光官网"),
    exact("NET-06928", "DCLB-6300AD", "https://www.sugon.com/product/storage/product_detail?id=191",
          "6个千兆电口，4个千兆光口；吞吐量6Gbps；整机最大功耗250W；机箱1U标准机架式机箱",
          "曙光产品页标题是 DCLB-6300AD。接口写了6个千兆电口和4个千兆光口，都在设备前部。USB和串口没有写成业务口。吞吐量6Gbps，整机最大功耗250W，机箱是1U标准机架式机箱。"
          "没有抄 DCLB-6100AD 的2Gbps，也没有抄 DCLB-6400AD 的10Gbps。电源电压没有当成功耗。1U只写进规格正文，机架高度栏仍空。44.5毫米没有另写成机架高度栏。",
          [("接口", "端口", "6个千兆电口，4个千兆光口"), ("性能", "吞吐", "6Gbps"), ("电源", "设备功耗", "250W"), ("外观", "机箱高度", "1U标准机架式机箱")],
          "曙光/Sugon", "中科曙光"),
    exact("NET-06930", "DCLB-6600AD", "https://www.sugon.com/product/storage/product_detail?id=193",
          "设备标配2个千兆电口；吞吐量20Gbps；整机最大功耗430W；机箱2U标准机架式机箱",
          "曙光产品页标题是 DCLB-6600AD。设备标配2个千兆电口。四个接口扩展插槽和可选接口卡没有写成固定口。USB、串口和带外管理口没有写成业务口。"
          "吞吐量20Gbps，整机最大功耗430W，机箱是2U标准机架式机箱。没有抄 DCLB-6300AD 的6Gbps和6个千兆电口，也没有抄 DCLB-6800AD 的40Gbps或 DCLB-6900AD 的80Gbps。"
          "2U只写进规格正文，机架高度栏仍空。",
          [("接口", "端口", "设备标配2个千兆电口"), ("性能", "吞吐", "20Gbps"), ("电源", "设备功耗", "430W"), ("外观", "机箱高度", "2U标准机架式机箱")],
          "曙光/Sugon", "中科曙光"),
    gone("NET-06935", "JSY2000-FTDifferent", "按这个全称检索，没有改名，也没有拆开。没有打开标题正好是这一款的规格页。", "中联通信/ZLTelecom", "中联通信官网"),
    exact("NET-06938", "D121", "https://www.mercurycom.com.cn/product-462-0.html",
          "WAN口1个10/100M RJ45口，LAN口2个10/100M RJ45口",
          "水星参数页标题是 D121。WAN口是1个10/100M RJ45口，LAN口是2个10/100M RJ45口。10/100没有加成10/100/1000。无线速率没有写成网口。"
          "没有抄 D121G 的千兆口。外型尺寸是毫米，没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "WAN口1个10/100M RJ45口，LAN口2个10/100M RJ45口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06939", "D121G", "https://www.mercurycom.com.cn/product-465-0.html",
          "WAN口1个10/100/1000M RJ45口，LAN口2个10/100/1000M RJ45口",
          "水星参数页标题是 D121G。WAN口是1个10/100/1000M RJ45口，LAN口是2个10/100/1000M RJ45口。页面自己写成10/100/1000。G留着，没有抄 D121 的10/100。无线速率没有写成网口。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "WAN口1个10/100/1000M RJ45口，LAN口2个10/100/1000M RJ45口")],
          "水星/Mercury", "水星网络"),
    gone("NET-06940", "D125B", "B留着。水星检索没有打开标题正好是 D125B 的参数页，没有抄 D121 或 D121G。", "水星/Mercury", "水星官网检索"),
    miss("NET-06941", "D126", "https://www.mercurycom.com.cn/product-331-0.html",
         "水星参数页标题是幻影路由 D126，不是正好 D126。没有抄这一页的广域网和局域网口数，也没有抄 D126G。中关村列表没有标题正好是 D126 的参数页。", "水星/Mercury"),
    miss("NET-06942", "D126G", "https://www.mercurycom.com.cn/product-329-0.html",
         "水星参数页标题是幻影路由 D126G，不是正好 D126G。G留着。这一页把4个口写成WAN/LAN自适应，没有拆开写入，也没有抄 D126。", "水星/Mercury"),
    gone("NET-06944", "D12A", "A留着。没有抄已经有规格的 D12、D12B、D12GB，也没有抄 D12G。", "水星/Mercury", "水星官网检索"),
    gone("NET-06946", "D12G", "G留着。没有抄 D12A，也没有抄 D12GB。", "水星/Mercury", "水星官网检索"),
    miss("NET-06948", "D191G", "https://www.mercurycom.com.cn/product-454-0.html",
         "水星参数页标题是光影路由 D191G，不是正好 D191G。没有抄这一页的广域网和局域网口数。Mesh版没有并进来，也没有抄 D196G。", "水星/Mercury"),
    miss("NET-06949", "D196G", "https://www.mercurycom.com.cn/product-413-0.html",
         "水星参数页标题是幻影路由 D196G，不是正好 D196G。没有抄这一页的广域网和局域网口数，也没有抄 D191G 或 D196。", "水星/Mercury"),
    gone("NET-06950", "D19G", "没有抄 D191G 或 D196G，G留着。", "水星/Mercury", "水星官网检索"),
    gone("NET-06954", "D268G", "没有抄 D26G 或 D26G Pro。", "水星/Mercury", "水星官网检索"),
    gone("NET-06955", "D26G", "没有抄 D26G Pro，也没有抄 D26GB。旁边型号的广域网和局域网口数没有抄过来。", "水星/Mercury", "水星官网检索"),
    gone("NET-06957", "D26GB", "B留着，没有抄 D26G。", "水星/Mercury", "水星官网检索"),
    gone("NET-06958", "D7", "没有从型号猜口数，也没有抄 M6。", "水星/Mercury", "水星官网检索"),
    gone("NET-06959", "M6", "没有抄 M6G，也没有从型号猜口数。", "水星/Mercury", "水星官网检索"),
    gone("NET-06960", "M6G", "G留着，没有抄 M6。", "水星/Mercury", "水星官网检索"),
    gone("NET-06966", "MCAP1200GP", "GP留着，没有并进 MCAP1200D 或 MCAP1200P，也没有抄 MCAP1900GP 的1个千兆口和≤12W。", "水星/Mercury", "水星官网检索"),
    exact("NET-06968", "MCAP1900GP", "https://www.mercurycom.com.cn/product-530-0.html",
          "1个10/100/1000M RJ45端口；整机功耗≤12W；吸顶/壁挂安装",
          "水星参数页标题是 MCAP1900GP。端口是1个10/100/1000M RJ45端口。整机功耗≤12W。安装方式写了吸顶/壁挂安装。无线速率没有写成网口。"
          "没有抄 MCAP1200GP，也没有并进 MCAP1200D。供电方式没有写成网口。机架高度栏仍空。",
          [("接口", "端口", "1个10/100/1000M RJ45端口"), ("电源", "设备功耗", "≤12W"), ("外观", "安装方式", "吸顶/壁挂安装")],
          "水星/Mercury", "水星网络"),
    exact("NET-06972", "MCS1105D", "https://www.mercurycom.com.cn/product-384-0.html",
          "5个10/100M自适应网络端口",
          "水星参数页标题是 MCS1105D。端口这一栏是5个10/100M自适应网络端口，和正文5个10/100M自适应RJ45端口一致。10/100没有加成10/100/1000。4个超距端口是这5个口里的工作模式，没有另算。"
          "没有抄 MCS1105D-P 或 MCS1105M。过滤转发速率是通用线速，没有写成这台的包转发率。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "5个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    review("NET-06973", "MCS1105D-P", "https://www.mercurycom.com.cn/product-403-0.html",
           "水星参数页标题是 MCS1105D-P。端口这一栏是5个10/100M自适应网络端口，同一页又写5个端口支持1000M全双工。口数描述对不上，整条待核，没有写入。P留着，没有抄 MCS1105D。",
           "水星/Mercury"),
    exact("NET-06974", "MCS1105M", "https://www.mercurycom.com.cn/product-379-0.html",
          "5个10/100M自适应网络端口",
          "水星参数页标题是 MCS1105M。端口这一栏是5个10/100M自适应网络端口，和正文一致。M留着，没有抄 MCS1105D。10/100没有加成10/100/1000。超距端口没有另算。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "5个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06975", "MCS1108D", "https://www.mercurycom.com.cn/product-388-0.html",
          "8个10/100M自适应网络端口",
          "水星参数页标题是 MCS1108D。端口这一栏是8个10/100M自适应网络端口，和正文8个10/100M一致。没有从08猜口数，也没有抄 MCS1108M。10/100没有加成10/100/1000。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "8个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06976", "MCS1108M", "https://www.mercurycom.com.cn/product-381-0.html",
          "8个10/100M自适应网络端口",
          "水星参数页标题是 MCS1108M。端口这一栏是8个10/100M自适应网络端口，和正文一致。M留着，没有抄 MCS1108D。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "8个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    review("NET-06977", "MCS1109D-P", "https://www.mercurycom.com.cn/product-404-0.html",
           "水星参数页标题是 MCS1109D-P。正文写8个10/100M自适应RJ45端口，端口这一栏是9个10/100M自适应网络端口。口数对不上，整条待核，没有写入。没有抄 MCS1109D-PS。",
           "水星/Mercury"),
    review("NET-06978", "MCS1109D-PS", "https://www.mercurycom.com.cn/product-405-0.html",
           "水星参数页标题是 MCS1109D-PS。端口这一栏是9个10/100M自适应网络端口，同一页又写9个端口支持1000M全双工。口数描述对不上，整条待核，没有写入。PS留着，没有抄 MCS1109D-P。",
           "水星/Mercury"),
    exact("NET-06979", "MCS1116D", "https://www.mercurycom.com.cn/product-401-0.html",
          "16个10/100M自适应网络端口",
          "水星参数页标题是 MCS1116D。端口这一栏是16个10/100M自适应网络端口，和正文一致。没有从16猜口数，也没有抄 MCS1124D。VLAN隔离没有另算口数。10/100没有加成10/100/1000。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "16个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06980", "MCS1124D", "https://www.mercurycom.com.cn/product-402-0.html",
          "24个10/100M自适应网络端口",
          "水星参数页标题是 MCS1124D。端口这一栏是24个10/100M自适应网络端口，和正文一致。没有从24猜口数，也没有抄 MCS1116D。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06981", "MCS1318D", "https://www.mercurycom.com.cn/product-419-0.html",
          "16个10/100Mbps RJ45端口；2个10/100/1000Mbps RJ45端口，Uplink上联端口",
          "水星参数页标题是 MCS1318D。正文和端口栏都是16个10/100Mbps加2个10/100/1000Mbps上联口。10/100没有加成10/100/1000。没有抄 MCS1318D-P。44毫米没有写成1U。内置电源没有写成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "16个10/100Mbps RJ45端口；2个10/100/1000Mbps RJ45端口，Uplink上联端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06982", "MCS1318D-P", "https://www.mercurycom.com.cn/product-414-0.html",
          "16个10/100Mbps RJ45端口，支持PoE功能；2个10/100/1000Mbps RJ45端口，Uplink上联端口",
          "水星参数页标题是 MCS1318D-P。端口栏是16个10/100Mbps且支持PoE，加2个10/100/1000Mbps上联口，和正文一致。P留着。最大输出功率128W是电源输出，没有当成整机功耗。单口PoE功率没有拆成设备功耗。没有抄 MCS1318D。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "16个10/100Mbps RJ45端口，支持PoE功能；2个10/100/1000Mbps RJ45端口，Uplink上联端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06983", "MCS1326D", "https://www.mercurycom.com.cn/product-420-0.html",
          "24个10/100Mbps RJ45端口；2个10/100/1000Mbps RJ45端口，Uplink上联端口",
          "水星参数页标题是 MCS1326D。正文是24个10/100M加2个10/100/1000M上联口，端口栏一致。没有从26猜口数，也没有抄 MCS1326D-P。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100Mbps RJ45端口；2个10/100/1000Mbps RJ45端口，Uplink上联端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06984", "MCS1326D-P", "https://www.mercurycom.com.cn/product-418-0.html",
          "24个10/100Mbps RJ45端口，支持PoE功功能；2个10/100/1000Mbps RJ45端口，Uplink上联端口",
          "水星参数页标题是 MCS1326D-P。端口栏原文是24个10/100Mbps RJ45端口，支持PoE功功能，加2个10/100/1000Mbps上联口，和正文24加2一致。P留着。最大输出功率200W是电源输出，没有当成整机功耗。没有抄 MCS1326D。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100Mbps RJ45端口，支持PoE功功能；2个10/100/1000Mbps RJ45端口，Uplink上联端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06985", "MCS1505D", "https://www.mercurycom.com.cn/product-378-0.html",
          "5个10/100/1000M自适应网络端口",
          "水星参数页标题是 MCS1505D。端口这一栏是5个10/100/1000M自适应网络端口，和正文一致。页面自己写成10/100/1000。没有抄 MCS1505D-P 或 MCS1105D 的10/100。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "5个10/100/1000M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06986", "MCS1505D-P", "https://www.mercurycom.com.cn/product-397-0.html",
          "5个10/100/1000M自适应网络端口",
          "水星参数页标题是 MCS1505D-P。端口这一栏是5个10/100/1000M自适应网络端口，和正文一致。P留着。整机电源总功率43W没有拆成设备功耗和PoE。没有抄 MCS1505D。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "5个10/100/1000M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06987", "MCS1505M", "https://www.mercurycom.com.cn/product-377-0.html",
          "5个10/100/1000M自适应网络端口",
          "水星参数页标题是 MCS1505M。端口这一栏是5个10/100/1000M自适应网络端口，和正文一致。M留着，没有抄 MCS1505D。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "5个10/100/1000M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06988", "MCS1508D", "https://www.mercurycom.com.cn/product-387-0.html",
          "8个10/100/1000M自适应网络端口",
          "水星参数页标题是 MCS1508D。端口这一栏是8个10/100/1000M自适应网络端口，和正文一致。没有抄 MCS1508M 或 MCS1108D。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "8个10/100/1000M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06989", "MCS1508D-P", "https://www.mercurycom.com.cn/product-406-0.html",
          "8个10/100/1000M自适应网络端口",
          "水星参数页标题是 MCS1508D-P。端口这一栏是8个10/100/1000M自适应网络端口，和正文一致。整机电源总功率65W没有拆成设备功耗和PoE。没有抄 MCS1508D。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "8个10/100/1000M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06990", "MCS1508M", "https://www.mercurycom.com.cn/product-380-0.html",
          "8个10/100/1000M自适应网络端口",
          "水星参数页标题是 MCS1508M。端口这一栏是8个10/100/1000M自适应网络端口，和正文一致。M留着，没有抄 MCS1508D。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "8个10/100/1000M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06991", "MCS1516D", "https://www.mercurycom.com.cn/product-400-0.html",
          "16个10/100/1000M自适应网络端口",
          "水星参数页标题是 MCS1516D。端口这一栏是16个10/100/1000M自适应网络端口，和正文一致。没有抄 MCS1516D-P 或 MCS1116D 的10/100。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "16个10/100/1000M自适应网络端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-06992", "MCS1516D-P", "https://www.mercurycom.com.cn/product-429-0.html",
          "16个10/100/1000Mbps RJ45端口，1~14口支持PoE功能",
          "水星参数页标题是 MCS1516D-P。正文是16个10/100/1000M口，其中1到14口为PoE口，端口栏是16个10/100/1000Mbps RJ45端口，1~14口支持PoE功能，口数一致。P留着。"
          "最大输出功率128W是电源输出，没有当成整机功耗。没有抄 MCS1516D。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "16个10/100/1000Mbps RJ45端口，1~14口支持PoE功能")],
          "水星/Mercury", "水星网络"),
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
    if counts != {"完全匹配": 23, "仍未找到": 24, "待核": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 31:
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
            with urllib.request.urlopen(request, timeout=60) as response, target.open("wb") as handle:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47064:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47064).model != "BiPAC 5200G R4":
        raise RuntimeError("47064")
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
    if unmapped(db) != 6398:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47064, True):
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
    if new_ids != list(range(47065, 47088)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47065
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
    if unmapped(db) != 6375:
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
    if detail.cell(4968, 2).value != "NET-06916" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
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
    if pending.cell(285, 2).value != "NET-06870" or pending.max_row != 285 or third_sheet.max_row != 598 or alias.max_row != 40 or params.max_row != 8708:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8708, 2).value != "NET-06900":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 4968)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(4968, 2).value != "NET-06916" or detail.cell(START, 2).value != "NET-06918" or detail.cell(5018, 2).value != "NET-06992" or detail.cell(5019, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(4977, 2).value != "NET-06928" or detail.cell(4977, 5).value != "完全匹配":
        raise SystemExit("DCLB-6300AD")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 288 or pending.cell(285, 2).value != "NET-06870" or pending.cell(286, 2).value != "NET-06973" or pending.cell(288, 2).value != "NET-06978":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8739 or params.cell(8708, 2).value != "NET-06900" or params.cell(8709, 2).value != "NET-06928" or params.cell(8739, 2).value != "NET-06992":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 598 or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5018"
    params.auto_filter.ref = "A1:H8739"
    pending.auto_filter.ref = "A1:F288"
    third_sheet.auto_filter.ref = "A1:H598"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 23，系列级参数 0，三方 0，仍未找到 24，待核 3，并入别名 0。口数只抄标题正好是这一款的参数页。MCS1105D-P、MCS1109D-P、MCS1109D-PS 同一页口数对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 23, 0, 0, 24, 3, 0)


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

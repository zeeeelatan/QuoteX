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
BATCH = "网络规格补采20261217-b119"
START = 5819
NG = "网捷/NETGEAR"
SW = "网神/SECWORLD"
LS = "网御星云/Leadsec"
ND = "网卓/NetzDc"
WP = "威普/WeiPu"
WO = "维盟/WayOS"
QN = "侠诺/QNO"
XM = "小米/XiaoMi"
NR = "欣联/NR"
ST = "欣诺/Sino Telecom"
NQ = "欣向/NuQX"
GC = "新格林耐特/GCOM"
H3 = "新华三/H3C"
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
}

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47272))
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
    "NET-09043", "NET-09045", "NET-09047", "NET-09052", "NET-09060", "NET-09064", "NET-09066", "NET-09069", "NET-09070", "NET-09080", "NET-09127",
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
    exact("NET-09223", "E126A", "http://www.h3c.com/cn/d_200802/334263_30005_0.htm",
          "24个10/100Base-TX自适应端口，2个Combo口",
          "同一份快速入门规格表型号列是E126A。固定端口是24个10/100Base-TX自适应端口，另加2个Combo口。Combo没有另算成第三个固定口。整机最大功耗满负荷14W。43.6mm没有写成U。没有抄E126的24个百兆口和20W。",
          [("接口", "端口", "24个10/100Base-TX自适应端口，2个Combo口"), ("功耗", "设备功耗", "整机最大功耗（满负荷）14W")],
          H3, "H3C"),
    gone("NET-09224", "E126B", "快速入门只有E126和E126A两列，没有E126B。没有抄E126的24个百兆口和20W。", H3, "新华三官网检索"),
    gone("NET-09225", "E126-SI", "没有E126-SI这一列。没有抄E126或E126A。", H3, "新华三官网检索"),
    gone("NET-09227", "E128C[E152C]", "方括号整串没有拆开，没有并进已有规格的E128C或E152C。", H3, "新华三官网检索"),
    exact("NET-09228", "E152", "http://www.h3c.com/cn/d_200807/612090_30005_0.htm",
          "48个10/100M电口，4个千兆SFP端口",
          "操作手册型号表是H3C E152。100M端口是48个10/100M电口，上行是4个千兆SFP端口，总业务端口数52，和这两项相加一致。Console不是业务口。没有抄E152B。",
          [("接口", "端口", "48个10/100M电口，4个千兆SFP端口")],
          H3, "H3C"),
    exact("NET-09229", "E152B", "http://www.h3c.com/cn/d_201111/729594_30005_0.htm",
          "48个10/100Base-TX以太网口，2个1000Base-T以太网口，4个1000Base-X SFP口（其中2个和1000Base-T以太网口组成Combo口）",
          "安装指导规格表型号是E152B。48个百兆电口、2个千兆电口、4个千兆SFP口，其中2个SFP和千兆电口组成Combo，没有把Combo再加一次。静态30W和满负荷41W分两行写入。43.6mm没有写成U。没有抄E152。",
          [("接口", "端口", "48个10/100Base-TX以太网口，2个1000Base-T以太网口，4个1000Base-X SFP口（其中2个和1000Base-T以太网口组成Combo口）"),
           ("功耗", "设备功耗", "功耗（静态）30W"), ("功耗", "设备功耗", "功耗（满负荷时）41W")],
          H3, "H3C"),
    gone("NET-09231", "LSE126", "没有把E126的口数抄到LSE126。", H3, "新华三官网检索"),
    gone("NET-09232", "LSE126AH3", "没有并进LSE126或E126A。", H3, "新华三官网检索"),
    gone("NET-09233", "LSE152H3", "没有抄E152或E152B。", H3, "新华三官网检索"),
    gone("NET-09234", "E300B", "没有打开标题正好是E300B的规格栏。", H3, "新华三官网检索"),
    exact("NET-09235", "E328", "http://www.h3c.com/cn/d_200802/335243_30005_0.htm",
          "24个10/100M电口，2个千兆SFP端口，2个10/100/1000M电口",
          "安装手册型号列是H3C E328。24个10/100M电口、2个千兆SFP端口、2个10/100/1000M电口，总业务端口数28，和这三项相加一致。前面板同一款也是这28个口。满负荷40W。43.6mm没有写成U。没有抄E352，也没有并进E328[E352]或E328B。",
          [("接口", "端口", "24个10/100M电口，2个千兆SFP端口，2个10/100/1000M电口"), ("功耗", "设备功耗", "功耗（满负荷时）40W")],
          H3, "H3C"),
    gone("NET-09236", "E328[E352]", "手册标题是E352[E328]，顺序不同，不是整串E328[E352]。方括号没有拆开，也没有并进E328或E352。", H3, "新华三官网检索"),
    exact("NET-09238", "E352", "http://www.h3c.com/cn/d_200802/335243_30005_0.htm",
          "48个10/100M电口，4个千兆SFP端口",
          "同一份安装手册型号列是H3C E352。48个10/100M电口和4个千兆SFP端口，总业务端口数52。满负荷50W。43.6mm没有写成U。没有抄E328，也没有并进E352B。",
          [("接口", "端口", "48个10/100M电口，4个千兆SFP端口"), ("功耗", "设备功耗", "功耗（满负荷时）50W")],
          H3, "H3C"),
    gone("NET-09240", "LSE328H3", "没有抄E328。", H3, "新华三官网检索"),
    gone("NET-09241", "LSE352H3", "没有抄E352。", H3, "新华三官网检索"),
    gone("NET-09242", "E500C", "系列页没有这一款的规格列。没有从E528抄口数。", H3, "新华三官网检索"),
    gone("NET-09243", "E500D", "没有并进E500C或E528D-X-PWR。", H3, "新华三官网检索"),
    gone("NET-09244", "E500-X", "没有抄E500D。", H3, "新华三官网检索"),
    exact("NET-09245", "E528", "https://www.h3c.com/cn/d_201706/999612_30005_0.htm",
          "24个10/100/1000Base-T自适应以太网端口，4个千兆SFP口",
          "安装指导规格表型号列是E528。业务端口是24个10/100/1000Base-T自适应以太网端口和4个千兆SFP口。静态13.4W和满负荷31.5W分两行写入。43.6mm没有写成U。Console不是业务口。没有抄E552，也没有并进E528[E552]、E528-X或E528D-X-PWR。",
          [("接口", "端口", "24个10/100/1000Base-T自适应以太网端口，4个千兆SFP口"),
           ("功耗", "设备功耗", "功耗（静态）13.4W"), ("功耗", "设备功耗", "功耗（满负荷时）31.5W")],
          H3, "H3C"),
    review("NET-09246", "E528[E552]", "https://www.h3c.com/cn/d_201706/999612_30005_0.htm",
           "安装指导标题是E528[E552]。表里分成E528和E552两列，口数分别是24加4和48加4，满负荷分别是31.5W和59.8W。方括号整串没有拆开写入。没有并进E528或E552。", H3),
    review("NET-09251", "E528D-X-PWR", "http://www.h3c.com/cn/d_202206/1633890_30005_0.htm",
           "硬件描述型号列是E528D-X-PWR。产品页交换容量写成336Gbps/3.36Tbps、包转发率108Mpps/126Mpps，系列页又写成672Gbps/6.72Tbps和171Mpps。两份官网数字对不上，整条没有写入。没有改已有的E552D-X-PWR。", H3),
    gone("NET-09252", "E528-H3", "没有抄E528。", H3, "新华三官网检索"),
    gone("NET-09253", "E528-X", "没有抄E528的24个千兆口，也没有抄E528D-X-PWR。", H3, "新华三官网检索"),
    exact("NET-09254", "E552", "https://www.h3c.com/cn/d_201706/999612_30005_0.htm",
          "48个10/100/1000Base-T自适应以太网端口，4个千兆SFP口",
          "同一份安装指导型号列是E552。48个10/100/1000Base-T自适应以太网端口和4个千兆SFP口。静态25.7W和满负荷59.8W分两行写入。没有抄E528，也没有并进E552-X或已有的E552C。",
          [("接口", "端口", "48个10/100/1000Base-T自适应以太网端口，4个千兆SFP口"),
           ("功耗", "设备功耗", "功耗（静态）25.7W"), ("功耗", "设备功耗", "功耗（满负荷时）59.8W")],
          H3, "H3C"),
    gone("NET-09260", "E552-H3", "没有抄E552。", H3, "新华三官网检索"),
    gone("NET-09261", "E552-X", "没有抄E552或已有的E552C-X。", H3, "新华三官网检索"),
    exact("NET-09265", "ER2100", "https://www.h3c.com/cn/d_201711/1045290_30005_0.htm",
          "4个10/100Base-TX LAN口，1个10/100Base-TX WAN口",
          "快速入门标题是ER2100。以太网端口是4个10/100Base-TX LAN口和1个10/100Base-TX WAN口。附录速率栏也是10Mbps和100Mbps，没有加成千兆。最大功耗小于15W。43.6mm没有写成U。Console不是业务口。没有抄ER2100n。",
          [("接口", "端口", "4个10/100Base-TX LAN口，1个10/100Base-TX WAN口"), ("功耗", "设备功耗", "最大功耗<15W")],
          H3, "H3C"),
    exact("NET-09266", "ER2100n", "http://www.h3c.com/cn/d_201705/991884_30005_0.htm",
          "1个10/100 Base-T WAN口、4个10/100 Base-T LAN端口",
          "用户手册型号行是ER2100n。这一行写1个10/100 Base-T WAN口和4个10/100 Base-T LAN端口。Console和射频天线不是业务口。这一页没有写整机功耗，没有把ER2100的15W抄过来。",
          [("接口", "端口", "1个10/100 Base-T WAN口、4个10/100 Base-T LAN端口")],
          H3, "H3C"),
    gone("NET-09268", "ER2210C", "没有抄ER2100。", H3, "新华三官网检索"),
    gone("NET-09269", "ER2210C3G", "没有并进ER2210C。", H3, "新华三官网检索"),
    exact("NET-09270", "ER3100", "https://www.h3c.com/cn/d_200804/604536_30005_0.htm",
          "1个10/100Base-TX WAN口，3个10/100Base-TX LAN口",
          "用户手册规格表型号行是ER3100。1个10/100Base-TX WAN口和3个10/100Base-TX LAN口。最大功耗和ER3200同栏写15W，是同一个数字。44mm没有写成U。Console不是业务口。没有抄ER3100G2或ER3200。",
          [("接口", "端口", "1个10/100Base-TX WAN口，3个10/100Base-TX LAN口"), ("功耗", "设备功耗", "最大功耗15W")],
          H3, "H3C"),
    gone("NET-09272", "ER3108G", "没有抄ER3100。", H3, "新华三官网检索"),
    gone("NET-09273", "ER3108GW", "没有并进ER3108G。", H3, "新华三官网检索"),
    exact("NET-09274", "ER3200", "https://www.h3c.com/cn/d_200804/604536_30005_0.htm",
          "2个10/100Base-TX WAN口，3个10/100Base-TX LAN口",
          "规格表把ER3200和ER3260的口数写在同一格，都是2个10/100Base-TX WAN口和3个10/100Base-TX LAN口。ER3200的功耗和ER3100同栏是15W。没有抄ER3260的20W，也没有抄ER3200G2。",
          [("接口", "端口", "2个10/100Base-TX WAN口，3个10/100Base-TX LAN口"), ("功耗", "设备功耗", "最大功耗15W")],
          H3, "H3C"),
    gone("NET-09276", "ER3200G3", "没有抄ER3200。", H3, "新华三官网检索"),
    gone("NET-09277", "ER3208G3", "没有并进ER3200G3。", H3, "新华三官网检索"),
    exact("NET-09278", "ER3260", "https://www.h3c.com/cn/d_200804/604536_30005_0.htm",
          "2个10/100Base-TX WAN口，3个10/100Base-TX LAN口",
          "口数和ER3200同格，都是2个10/100Base-TX WAN口和3个10/100Base-TX LAN口。功耗单独一行是20W。没有抄ER3200的15W，也没有抄ER3260G2。",
          [("接口", "端口", "2个10/100Base-TX WAN口，3个10/100Base-TX LAN口"), ("功耗", "设备功耗", "最大功耗20W")],
          H3, "H3C"),
    gone("NET-09280", "ER3260G3", "没有抄ER3260。", H3, "新华三官网检索"),
    exact("NET-09281", "ER5100", "http://www.h3c.com/cn/d_201604/922720_30005_0.htm",
          "1个10/100Base-TX WAN口，3个10/100/1000Base-T LAN端口",
          "快速入门型号行是ER5100。1个10/100Base-TX WAN口和3个10/100/1000Base-T LAN端口。功耗栏的跨列对不齐，没有写入功耗。Console不是业务口。没有抄ER5200或ER5100G2。",
          [("接口", "端口", "1个10/100Base-TX WAN口，3个10/100/1000Base-T LAN端口")],
          H3, "H3C"),
    exact("NET-09283", "ER5200", "http://www.h3c.com/cn/d_201604/922720_30005_0.htm",
          "2个10/100Base-TX WAN口，3个10/100/1000Base-T LAN端口",
          "同一份快速入门型号行是ER5200。2个10/100Base-TX WAN口和3个10/100/1000Base-T LAN端口。功耗栏没有按型号分开，没有写入。没有抄ER5100或ER5200G2。",
          [("接口", "端口", "2个10/100Base-TX WAN口，3个10/100/1000Base-T LAN端口")],
          H3, "H3C"),
    gone("NET-09285", "ER5200G3", "没有抄ER5200。", H3, "新华三官网检索"),
    exact("NET-09286", "ER6300", "https://www.h3c.com/cn/d_201012/703944_30005_0.htm",
          "3个10/100/1000Base-T LAN口，2个10/100/1000Base-T WAN口",
          "快速入门按型号写出ER6300是3个10/100/1000Base-T LAN口和2个10/100/1000Base-T WAN口。用户手册同一行一致。最大功耗这一格是小于20W。44mm没有写成U。Console不是业务口。没有抄ER8300或ER6300G2。",
          [("接口", "端口", "3个10/100/1000Base-T LAN口，2个10/100/1000Base-T WAN口"), ("功耗", "设备功耗", "最大功耗<20W")],
          H3, "H3C"),
    exact("NET-09288", "ER8300", "https://www.h3c.com/cn/d_201012/703944_30005_0.htm",
          "8个10/100/1000Base-T LAN口，2个10/100/1000Base-T WAN口",
          "同一份快速入门按型号写出ER8300是8个10/100/1000Base-T LAN口和2个10/100/1000Base-T WAN口。用户手册同一行一致。最大功耗这一格是小于20W。没有抄ER6300或ER8300G2。",
          [("接口", "端口", "8个10/100/1000Base-T LAN口，2个10/100/1000Base-T WAN口"), ("功耗", "设备功耗", "最大功耗<20W")],
          H3, "H3C"),
    gone("NET-09292", "ERG2-1350W", "型号里的1350W不是整机功耗。没有打开这一款的规格栏，也没有抄ERG2-450W。", H3, "新华三官网检索"),
    gone("NET-09293", "ERG2-450W", "型号里的450W不是整机功耗。没有抄已有的ERG2-1200W。", H3, "新华三官网检索"),
    gone("NET-09294", "ES1000", "没有打开标题正好是ES1000的规格栏。", H3, "新华三官网检索"),
    gone("NET-09295", "ES4100", "没有抄ES1000。", H3, "新华三官网检索"),
    gone("NET-09296", "ES5500", "没有抄ES4100。", H3, "新华三官网检索"),
    gone("NET-09297", "ET824-E", "没有打开标题正好是ET824-E的规格栏。", H3, "新华三官网检索"),
    gone("NET-09319", "EWP-WX3520H", "安装手册标题是WX3520H，不是整串EWP-WX3520H。GE和SFP两行又和Combo说明对不齐，功耗写成86W到160W。没有写入，也没有抄EWP-WA。", H3, "新华三官网检索"),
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
    if counts != {"完全匹配": 16, "仍未找到": 32, "待核": 2}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47271:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47271).model != "E126":
        raise RuntimeError("47271")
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
    if unmapped(db) != 6191:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47271, True):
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
    if new_ids != list(range(47272, 47288)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47272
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
    if unmapped(db) != 6175:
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
    if detail.cell(5818, 2).value != "NET-09222" or detail.cell(5818, 4).value != "E126[E126A]" or detail.cell(START, 2).value:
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
    if pending.cell(321, 2).value != "NET-09127" or pending.cell(320, 2).value != "NET-09080" or pending.max_row != 321 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9011:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(9002, 2).value != "NET-09063" or third_sheet.cell(643, 2).value != "NET-09063":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5218, 5336, 5368, 5817)}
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
    if detail.cell(5817, 2).value != "NET-09221" or detail.cell(5817, 5).value != "完全匹配" or detail.cell(5818, 2).value != "NET-09222" or detail.cell(5819, 2).value != "NET-09223" or detail.cell(5868, 2).value != "NET-09319" or detail.cell(5869, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5721, 2).value != "NET-09069" or detail.cell(5721, 5).value != "待核" or detail.cell(5722, 5).value != "待核":
        raise SystemExit("WAM")
    if detail.cell(5729, 2).value != "NET-09078" or detail.cell(5729, 5).value != "完全匹配":
        raise SystemExit("GQF1100")
    if detail.cell(5751, 2).value != "NET-09100" or detail.cell(5751, 5).value != "三方" or detail.cell(5755, 5).value != "三方":
        raise SystemExit("xiaomi third")
    if detail.cell(5761, 2).value != "NET-09114" or detail.cell(5761, 5).value != "完全匹配" or detail.cell(5762, 5).value != "完全匹配":
        raise SystemExit("mi4")
    if detail.cell(5524, 2).value != "NET-08840" or detail.cell(5524, 5).value != "待核":
        raise SystemExit("JNR3210")
    if detail.cell(5538, 2).value != "NET-08855" or detail.cell(5538, 5).value != "待核":
        raise SystemExit("MS510TXPP")
    if pending.max_row != 323 or pending.cell(321, 2).value != "NET-09127" or pending.cell(322, 2).value != "NET-09246" or pending.cell(323, 2).value != "NET-09251":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9042 or params.cell(9011, 2).value != "NET-09221" or params.cell(9012, 2).value != "NET-09223" or params.cell(9042, 2).value != "NET-09288":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or third_sheet.cell(643, 2).value != "NET-09063" or third_sheet.cell(644, 2).value != "NET-09100" or third_sheet.cell(645, 2).value != "NET-09104" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5868"
    params.auto_filter.ref = "A1:H9042"
    pending.auto_filter.ref = "A1:F323"
    third_sheet.auto_filter.ref = "A1:H645"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 16，系列级参数 0，三方 0，仍未找到 32，待核 2，并入别名 0。口数只抄标题正好是这一款的那一栏。同一页两个口数的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 16, 0, 0, 32, 2, 0)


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

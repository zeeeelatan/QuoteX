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
BATCH = "网络规格补采20261217-b101"
START = 4919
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
    + list(range(46970, 47052))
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
    "NET-06838",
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
    gone("NET-06853", "DCRS-5650-28", "C和CT没有补上，没有抄 DCRS-5650-28C。"),
    gone("NET-06854", "DCRS-5650-28C", "C留着，没有抄 DCRS-5650-28 或 DCRS-5650-28CT。"),
    gone("NET-06855", "DCRS-5650-28CT", "CT留着，没有抄 DCRS-5650-28C。"),
    gone("NET-06856", "DCRS-5650-52C", "没有从52猜口数，也没有抄 DCRS-5650-28C。"),
    gone("NET-06857", "DCRS-5650-52CT", "CT留着，没有抄 DCRS-5650-52C。"),
    third("NET-06858", "DCRS-5750-28T", "https://detail.zol.com.cn/354/353684/param.shtml",
          "24个10/100/1000M端口，4个千兆SFP Combo端口；背板带宽256Gbps；包转发率96Mpps",
          "中关村参数页标题是 DCN DCRS-5750-28T。端口数量是28个，和24个10/100/1000M加4个Combo一致。Combo没有再另算。"
          "背板带宽256Gbps，包转发率96Mpps。没有抄 DCRS-5750E-28P 或 DCRS-5750E-28X。电源功率45W没有当成整机功耗。440×324×44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000M端口，4个千兆SFP Combo端口"), ("性能", "背板带宽", "256Gbps"), ("性能", "包转发率", "96Mpps")]),
    third("NET-06859", "DCRS-5750E-28P", "https://detail.zol.com.cn/377/376599/param.shtml",
          "24个10/100/1000M端口，4个SFP端口；背板带宽208Gbps；包转发率84Mpps",
          "中关村参数页标题是 DCN DCRS-5750E-28P。端口数量是28个，和24个10/100/1000M加4个SFP一致。SFP这一格没有写成Combo。"
          "背板带宽208Gbps，包转发率84Mpps。E和P留着，没有抄 DCRS-5750-28T 的256Gbps，也没有抄 DCRS-5750E-28X 的SFP+。电源功率21W没有当成整机功耗。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000M端口，4个SFP端口"), ("性能", "背板带宽", "208Gbps"), ("性能", "包转发率", "84Mpps")]),
    third("NET-06860", "DCRS-5750E-28X", "https://detail.zol.com.cn/381/380567/param.shtml",
          "24个10/100/1000M端口，4个SFP+端口；背板带宽256Gbps；包转发率96Mpps",
          "中关村参数页标题是 DCN DCRS-5750E-28X。端口数量是28个，和24个10/100/1000M加4个SFP+一致。"
          "背板带宽256Gbps，包转发率96Mpps。X留着，没有抄 DCRS-5750E-28P 的208Gbps和4个SFP。电源功率26W没有当成整机功耗。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000M端口，4个SFP+端口"), ("性能", "背板带宽", "256Gbps"), ("性能", "包转发率", "96Mpps")]),
    gone("NET-06861", "DCRS-5824GX", "GX留着，没有从24猜口数。"),
    gone("NET-06862", "DCRS-5950-24", "中关村标题是 DCRS-5950-24(R3)，括号和R3没有去掉。没有抄它的24个和260Gbps。"),
    third("NET-06863", "DCRS-5950-24(R3)", "https://detail.zol.com.cn/248/247671/param.shtml",
          "端口数量24个；背板带宽260Gbps",
          "中关村参数页标题是 DCN DCRS-5950-24(R3)。端口描述没有单独一栏，端口数量这一栏是24个，按这一栏写入。背板带宽260Gbps。这一页没有写包转发率。"
          "括号和R3留着，没有抄不带括号的 DCRS-5950-24。电源功率80W没有当成整机功耗。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个"), ("性能", "背板带宽", "260Gbps")]),
    gone("NET-06864", "DCRS-5950-26", "没有从26猜口数，也没有抄 DCRS-5950-24(R3)。"),
    gone("NET-06865", "DCRS-5950-28T", "中关村标题是 DCRS-5950-28T-L(R3)，L和括号没有去掉。没有抄它的口数和520Gbps。"),
    third("NET-06866", "DCRS-5950-28T-L(R3)", "https://detail.zol.com.cn/248/247674/param.shtml",
          "24个10/100/1000Base-T端口，4份千兆SFP（Combo）接口；背板带宽520Gbps；包转发率274Mpps",
          "中关村参数页标题是 DCN DCRS-5950-28T-L(R3)。端口数量是28个，和24个10/100/1000Base-T加4份Combo一致。Combo没有再另算。4份按原文写入。"
          "背板带宽520Gbps，包转发率274Mpps。L和R3留着，没有抄不带L的 DCRS-5950-28T，也没有抄 DCRS-5950-52T-L(R3) 的309Mpps。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000Base-T端口，4份千兆SFP（Combo）接口"), ("性能", "背板带宽", "520Gbps"), ("性能", "包转发率", "274Mpps")]),
    gone("NET-06867", "DCRS-5950-52T", "中关村标题是 DCRS-5950-52T-L(R3)。没有抄它的52个和309Mpps。"),
    third("NET-06868", "DCRS-5950-52T-L(R3)", "https://detail.zol.com.cn/248/247675/param.shtml",
          "48个10/100/1000Base-T端口，4个千兆SFP（Combo）接口；背板带宽520Gbps；包转发率309Mpps",
          "中关村参数页标题是 DCN DCRS-5950-52T-L(R3)。端口数量是52个，和48个10/100/1000Base-T加4个Combo一致。Combo没有再另算。"
          "背板带宽520Gbps，包转发率309Mpps。没有抄 DCRS-5950-28T-L(R3) 的274Mpps。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "48个10/100/1000Base-T端口，4个千兆SFP（Combo）接口"), ("性能", "背板带宽", "520Gbps"), ("性能", "包转发率", "309Mpps")]),
    gone("NET-06869", "DCRS-5960-28F-DC", "F和DC留着，没有抄 DCRS-5960-28T-R。"),
    review("NET-06870", "DCRS-5960-28T-R", "https://detail.zol.com.cn/354/353688/param.shtml",
           "中关村参数页标题是 DCN DCRS-5960-28T-R。端口数量是28个，端口描述是24个10/100/1000M端口和2个千兆SFP Combo端口。"
           "端口数量和端口描述对不上，整条待核，没有写入。没有抄 DCRS-5960-52T-R。R留着。44毫米没有写成1U。"),
    third("NET-06871", "DCRS-5960-52T-R", "https://detail.zol.com.cn/354/353693/param.shtml",
          "48个10/100/1000M端口， 4个千兆SFP Combo端口；背板带宽416Gbps；包转发率309Mpps",
          "中关村参数页标题是 DCN DCRS-5960-52T-R。端口数量是52个，和48个10/100/1000M加4个Combo一致。Combo没有再另算。逗号后的空格按原文留下。"
          "背板带宽416Gbps，包转发率309Mpps。没有抄端口数量对不上的 DCRS-5960-28T-R。电源功率65W没有当成整机功耗。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "48个10/100/1000M端口， 4个千兆SFP Combo端口"), ("性能", "背板带宽", "416Gbps"), ("性能", "包转发率", "309Mpps")]),
    gone("NET-06872", "DCRS-6508", "没有从6508猜槽位或口数，也没有抄 DCRS-6608。业务槽不是固定口。"),
    gone("NET-06873", "DCRS-6608", "没有抄 DCRS-6508，也没有从6608猜槽位。"),
    third("NET-06874", "DCRS-6804", "https://detail.zol.com.cn/174/173001/param.shtml",
          "背板带宽640Gbps",
          "中关村参数页标题是 DCN DCRS-6804。这一页没有端口数量。背板带宽640Gbps。端口结构是模块化，业务槽、引擎槽和电源槽没有写成固定口，也没有从6804猜槽位。"
          "没有抄 DCRS-6804E-L 或 DCRS-6808 的2400Gbps。421×440×266毫米没有写成1U。机架高度栏仍空。",
          [("性能", "背板带宽", "640Gbps")]),
    gone("NET-06875", "DCRS-6804(V2)", "括号和V2留着，没有抄 DCRS-6804 的640Gbps。"),
    gone("NET-06876", "DCRS-6804-DC", "DC留着，没有抄 DCRS-6804。"),
    gone("NET-06877", "DCRS-6804E", "中关村标题是 DCRS-6804E-L，L没有去掉。没有抄它的640Gbps和357Mpps。"),
    third("NET-06878", "DCRS-6804E-L", "https://detail.zol.com.cn/328/327130/param.shtml",
          "背板带宽640Gbps；包转发率357Mpps",
          "中关村参数页标题是 DCN DCRS-6804E-L。背板带宽640Gbps，包转发率357Mpps。端口描述写的是最多192个和最多64个，这是模块上限，没有写成固定口。"
          "E和L留着，没有抄不带L的 DCRS-6804E，也没有抄 DCRS-6804L(R3) 的可扩至1.2Tbps。电源功率≤200W没有当成整机功耗。机架高度栏仍空。",
          [("性能", "背板带宽", "640Gbps"), ("性能", "包转发率", "357Mpps")]),
    gone("NET-06879", "DCRS-6804L(R2.2)", "括号和R2.2留着，没有抄 DCRS-6804L(R3)。"),
    third("NET-06880", "DCRS-6804L(R3)", "https://detail.zol.com.cn/248/247665/param.shtml",
          "背板带宽640Gbps（可扩至1.2Tbps）；包转发率357Mpps",
          "中关村参数页标题是 DCN DCRS-6804L(R3)。背板带宽按原文写成640Gbps（可扩至1.2Tbps），包转发率357Mpps。端口结构是模块化，没有端口数量，槽位没有写成固定口。"
          "括号和R3留着，没有抄 DCRS-6804E-L，也没有抄 DCRS-6804L(R2.2)。电源功率≤200W没有当成整机功耗。机架高度栏仍空。",
          [("性能", "背板带宽", "640Gbps（可扩至1.2Tbps）"), ("性能", "包转发率", "357Mpps")]),
    gone("NET-06881", "DCRS-6804L-4GX24TX", "4GX24TX留着，没有从24猜口数，也没有抄 DCRS-6804L(R3)。"),
    third("NET-06882", "DCRS-6808", "https://detail.zol.com.cn/174/173006/param.shtml",
          "背板带宽2400Gbps",
          "中关村参数页标题是 DCN DCRS-6808。这一页没有端口数量。背板带宽2400Gbps。传输速率没有写成网口。端口结构是模块化，槽位没有写成固定口，也没有从6808猜槽位。"
          "没有抄 DCRS-6804 的640Gbps，也没有抄 DCRS-6808E。489×436×797毫米没有写成机架高度。机架高度栏仍空。",
          [("性能", "背板带宽", "2400Gbps")]),
    gone("NET-06883", "DCRS-6808E", "E留着，没有抄 DCRS-6808 的2400Gbps。"),
    gone("NET-06884", "DCRS-7604", "没有从7604猜槽位或口数。中关村有 DCRS-7504，不是这一款。"),
    gone("NET-06885", "DCRS-7604(V2)", "括号和V2留着，没有抄 DCRS-7604。"),
    gone("NET-06886", "DCRS-7604-DC", "DC留着，没有抄 DCRS-7604。"),
    gone("NET-06887", "DCRS-7608(V1)", "括号和V1留着。中关村有 DCRS-7508，不是 DCRS-7608。"),
    gone("NET-06888", "DCRS-7608-DC", "DC留着，没有抄 DCRS-7608(V1)。"),
    gone("NET-06889", "DCRS-7616", "没有从7616猜槽位。中关村有 DCRS-7515，不是这一款。"),
    gone("NET-06890", "DCRS-9808", "没有抄 DCRS-9816 的615Tbps，也没有从9808猜槽位。"),
    exact("NET-06898", "E680-48Y8C", "https://www.centec.com/solution/E-Series-Ethernet-Switch/E680",
          "48 x 25GE SFP28 Ports，8 x 100GE QSFP28 Ports；交换容量4 Tbps；包转发率2976.00 Mpps；设备功耗典型125W，最大160W；机箱高度Standard 1U",
          "centecnetworks.com 没有打开。centec.com 硬件表和订货行的列标题是 E680-48Y8C。订货行写了48 x 25GE SFP28 Ports和8 x 100GE QSFP28 Ports，以及 Standard 1U。"
          "交换容量这一列是4 Tbps，吞吐这一列是2976.00 Mpps。典型功耗125W，最大160W，PoE预算这一列是空的，所以分开写入。没有抄 E680-48X6Q 的1.44Tbps，也没有抄 E580-20Q4Z 或 E580-48X6Q。"
          "管理口、串口和USB没有写成业务口。4.4厘米和1.7英寸没有写成机架高度栏。1U只写进规格正文，机架高度栏仍空。",
          [("接口", "端口", "48 x 25GE SFP28 Ports，8 x 100GE QSFP28 Ports"), ("性能", "交换容量", "4 Tbps"), ("性能", "包转发率", "2976.00 Mpps"), ("电源", "设备功耗", "典型125W，最大160W"), ("外观", "机箱高度", "Standard 1U")],
          CEN, "Centec"),
    exact("NET-06900", "BiPAC 5200G R4", "https://www.billion.uk.com/product/wireless/5200g.htm",
          "Integrated with 4-port Ethernet Switch",
          "Billion 产品页标题是 BiPAC 5200G R4。正文写了 Integrated with 4-port Ethernet Switch。没有写成1个广域网和4个局域网，也没有抄 BiPAC 5200N。"
          "中间的空格留着。无线速率和ADSL速率没有写成网口或交换容量。机架高度栏仍空。",
          [("接口", "端口", "Integrated with 4-port Ethernet Switch")],
          BIL, "Billion"),
    gone("NET-06902", "BiPAC 6200NX(L)", "括号和L留着。看到的手册标题是 BiPAC 6200NXL，括号没有去掉。没有抄 BiPAC 5200G R4。", BIL, "Billion 官网"),
    gone("NET-06903", "BiPAC 7300G RA", "官网打开的标题是 BiPAC 7300G，不是 BiPAC 7300G RA。RA留着，没有并进 BiPAC 7300N，也没有抄它的1个广域网和4个局域网。", BIL, "Billion 官网"),
    gone("NET-06905", "BiPAC 7402GX", "7402 系列页把 GX 和 GXL 放在一起，没有单独以这一款为列标题的口数。没有抄 BiPAC 7402GXL。", BIL, "Billion 官网"),
    gone("NET-06906", "BiPAC 7402GXL", "L留着。系列对比页没有当成依据，没有抄 BiPAC 7402GX。", BIL, "Billion 官网"),
    gone("NET-06910", "M1000(白色)", "括号和白色留着。没有打开这一款的官网规格页。", SHI, "仕的官网"),
    gone("NET-06911", "SP-PL20", "没有从20猜口数，也没有抄 SP-PL500 或 SP-S05P。", SHI, "仕的官网"),
    gone("NET-06912", "SP-PL500", "没有从500猜口数，也没有抄 SP-PL20。", SHI, "仕的官网"),
    gone("NET-06914", "SP-S08P-A", "A留着，没有从08猜口数，也没有抄 SP-S05P 的5个10/100。", SHI, "仕的官网"),
    gone("NET-06915", "SP-S6016", "没有从16猜口数，也没有抄 SP-SG05。", SHI, "仕的官网"),
    gone("NET-06916", "SP-SG05", "G留着，没有从05猜口数，也没有抄 SP-S05P。", SHI, "仕的官网"),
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
    if counts != {"完全匹配": 2, "三方": 11, "仍未找到": 36, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 32:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47051:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47051).model != "DCRS-5526S":
        raise RuntimeError("47051")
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
    if unmapped(db) != 6411:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47051, True):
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
    if new_ids != list(range(47052, 47065)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47052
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
    if unmapped(db) != 6398:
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
    if detail.cell(4918, 2).value != "NET-06852" or detail.cell(START, 2).value:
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
    if pending.cell(284, 2).value != "NET-06838" or pending.max_row != 284 or third_sheet.max_row != 587 or alias.max_row != 40 or params.max_row != 8676:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8676, 2).value != "NET-06849":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 4918)}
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
    if detail.cell(4918, 2).value != "NET-06852" or detail.cell(START, 2).value != "NET-06853" or detail.cell(4968, 2).value != "NET-06916" or detail.cell(4969, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(4924, 2).value != "NET-06858" or detail.cell(4924, 5).value != "三方":
        raise SystemExit("DCRS-5750-28T")
    if detail.cell(4936, 2).value != "NET-06870" or detail.cell(4936, 5).value != "待核":
        raise SystemExit("DCRS-5960-28T-R")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 285 or pending.cell(284, 2).value != "NET-06838" or pending.cell(285, 2).value != "NET-06870":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8708 or params.cell(8676, 2).value != "NET-06849" or params.cell(8677, 2).value != "NET-06858" or params.cell(8708, 2).value != "NET-06900":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 598 or third_sheet.cell(588, 2).value != "NET-06858" or third_sheet.cell(598, 2).value != "NET-06882" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4968"
    params.auto_filter.ref = "A1:H8708"
    pending.auto_filter.ref = "A1:F285"
    third_sheet.auto_filter.ref = "A1:H598"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 2，系列级参数 0，三方 11，仍未找到 36，待核 1，并入别名 0。口数和容量只抄标题正好是这一款的那一列。DCRS-5960-28T-R 端口数量和端口描述对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 2, 0, 11, 36, 1, 0)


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

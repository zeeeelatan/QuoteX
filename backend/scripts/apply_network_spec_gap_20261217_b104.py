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
BATCH = "网络规格补采20261217-b104"
START = 5069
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
    + list(range(46970, 47113))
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
    exact("NET-07106", "SG126PL", "https://www.mercurycom.com.cn/product-431-0.html",
          "24个10/100/1000Mbps RJ45端口，支持PoE功功能；2个千兆SFP端口",
          "水星参数页标题是 SG126PL。正文和端口栏都是24个10/100/1000M自适应口加2个千兆SFP，1到24口为PoE口。功功能按原文留下。PL留着，没有并进 SG126P，也没有拿刚写入的 SG126P 来抄。"
          "电源输出功率400W没有当成整机功耗。44毫米和可上机架没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000Mbps RJ45端口，支持PoE功功能；2个千兆SFP端口")],
          "水星/Mercury", "水星网络"),
    exact("NET-07108", "SL110D", "https://www.mercurycom.com.cn/product-411-0.html",
          "2个10/100/1000Mbps RJ45端口；8个10/100Mbps RJ45端口",
          "水星参数页标题是 SL110D。正文是2个10/100/1000M上联口加8个10/100M，和端口栏一致。D留着。没有从110猜口数，也没有抄成 SG 系列。"
          "输入电源9VDC 0.6A是适配器，没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "2个10/100/1000Mbps RJ45端口；8个10/100Mbps RJ45端口")],
          "水星/Mercury", "水星网络"),
    review("NET-07109", "SL110PS", "https://www.mercurycom.com.cn/product-409-0.html",
         "水星参数页标题是 SL110PS。正文是8个10/100M、1个10/100/1000M和1个上联SFP光纤模块扩展插槽。端口栏是8个10/100Mbps支持PoE功功能、1个10/100/100Mbps上联口、1个SFP光纤扩展口。同一页千兆和10/100/100对不上，整条待核，没有写入。PS留着。",
         "水星/Mercury"),
    exact("NET-07110", "SL118P", "https://www.mercurycom.com.cn/product-415-0.html",
          "16个10/100Mbps RJ45端口，支持PoE功功能；2个10/100/1000Mbps RJ45端口，Uplink上联端口；交换容量7.2Gbps",
          "水星参数页标题是 SL118P。正文是16个10/100M加2个10/100/1000M，1到16口为PoE口，和端口栏一致。功功能按原文留下。交换容量7.2Gbps写在这一款的性能栏里。"
          "电源输出功率190W和整机最大PoE输出功率180W没有当成整机功耗。P留着，没有抄 SG118PL。44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "16个10/100Mbps RJ45端口，支持PoE功功能；2个10/100/1000Mbps RJ45端口，Uplink上联端口"),
           ("性能", "交换容量", "7.2Gbps")],
          "水星/Mercury", "水星网络"),
    review("NET-07111", "SL126PL", "https://www.mercurycom.com.cn/product-371-0.html",
         "水星参数页标题是 SL126PL。正文是24个10/100M和2个10/100/1000M上联口。端口栏上联口写成2个10/100/100Mbps。同一页千兆和10/100/100对不上，整条待核，没有写入。PL留着，没有抄 SG126P。",
         "水星/Mercury"),
    review("NET-07112", "SL126PS", "https://www.mercurycom.com.cn/product-416-0.html",
         "水星参数页标题是 SL126PS。正文是24个10/100M和2个10/100/1000M上联口。端口栏上联口写成2个10/100/100Mbps。同一页千兆和10/100/100对不上，整条待核，没有写入。PS留着，没有抄 SL126PL。",
         "水星/Mercury"),
    gone("NET-07115", "U3", "水星检索打开的是 UX3 等型号，不是 U3。没有从3猜口数。", "水星/Mercury", "水星官网检索"),
    third("NET-07116", "X18G", "https://detail.zol.com.cn/1371/1370118/param.shtml",
          "4个10/100/1000Mbps WAN口 4个10/100M/1000Mbps LAN口",
          "中关村参数页标题是 MERCURY X18G。网络接口按原文是4个10/100/1000Mbps WAN口和4个10/100M/1000Mbps LAN口。G留着，没有从18猜口数，也没有抄 X32G。"
          "最高传输速率没有写成网口。毫米没有写成1U。水星官网检索没有打开标题正好是这一款的参数页。机架高度栏仍空。",
          [("接口", "端口", "4个10/100/1000Mbps WAN口 4个10/100M/1000Mbps LAN口")],
          "水星/Mercury"),
    third("NET-07117", "X32G", "https://detail.zol.com.cn/1371/1370119/param.shtml",
          "4个10/100/1000Mbps WAN口，4个10/100M/1000Mbps LAN口",
          "中关村参数页标题是 MERCURY X32G。网络接口按原文是4个10/100/1000Mbps WAN口，4个10/100M/1000Mbps LAN口。这一条用的是自己的参数页，没有抄 X18G。"
          "G留着，没有从32猜口数。毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "4个10/100/1000Mbps WAN口，4个10/100M/1000Mbps LAN口")],
          "水星/Mercury"),
    gone("NET-07118", "IS3050", "没有打开 IS3050 的规格页。没有从3050猜口数。", "思孚/SiFu", "思孚官网检索"),
    gone("NET-07119", "MPX 15020", "没有抄 MPX 15020-50G。官网打开的是 MPX 15000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07120", "MPX 15020-50G", "50G留着，没有抄 MPX 15020。官网打开的是 MPX 15000-50G 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07121", "MPX 15030", "没有抄 MPX 15030-50G。官网打开的是 MPX 15000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07122", "MPX 15030-50G", "50G留着，没有抄 MPX 15030。官网打开的是 MPX 15000-50G 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07123", "MPX 15040", "没有抄 MPX 15040-50G。官网打开的是 MPX 15000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07124", "MPX 15040-50G", "50G留着，没有抄 MPX 15040。官网打开的是 MPX 15000-50G 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07125", "MPX 15060", "没有抄 MPX 15060-50G。官网打开的是 MPX 15000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07126", "MPX 15060-50G", "50G留着，没有抄 MPX 15060。官网打开的是 MPX 15000-50G 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07127", "MPX 15080", "没有抄 MPX 15080-50G。官网打开的是 MPX 15000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07128", "MPX 15080-50G", "50G留着，没有抄 MPX 15080。官网打开的是 MPX 15000-50G 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07129", "MPX 15100", "没有抄 MPX 15100-50G。官网打开的是 MPX 15000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07130", "MPX 15100-50G", "50G留着，没有抄 MPX 15100。官网打开的是 MPX 15000-50G 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07131", "MPX 15120", "没有抄 MPX 15120-50G。官网打开的是 MPX 15000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07132", "MPX 15120-50G", "50G留着，没有抄 MPX 15120。官网打开的是 MPX 15000-50G 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07133", "MPX 16030", "没有抄 MPX 16040。官网打开的是 MPX 16000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07134", "MPX 16040", "没有抄 MPX 16030 或 MPX 16060。官网打开的是 MPX 16000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07135", "MPX 16060", "没有抄 MPX 16040 或 MPX 16080。官网打开的是 MPX 16000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07136", "MPX 16080", "没有抄 MPX 16060 或 MPX 16100。官网打开的是 MPX 16000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07137", "MPX 16100", "没有抄 MPX 16080 或 MPX 16120。官网打开的是 MPX 16000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07138", "MPX 16120", "没有抄 MPX 16100 或 MPX 16160。官网打开的是 MPX 16000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07139", "MPX 16160", "没有抄 MPX 16120 或 MPX 16200。官网打开的是 MPX 16000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07140", "MPX 16200", "没有抄 MPX 16160。官网打开的是 MPX 16000 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07141", "MPX 26100", "没有抄 MPX 26100T-100G，也没有并进 MPX/SDX 26100-100G。官网把 26100、26160、26200 写在一起，不是这一款单独的标题。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07142", "MPX 26100T-100G", "T和100G留着，没有抄 MPX 26100。官网把 26000-100G 和 26000T-100G 写在一起，不是这一款单独的标题。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07143", "MPX 26160", "没有抄 MPX 26160T-100G，也没有并进 MPX/SDX 26160-100G。官网把 26100、26160、26200 写在一起，不是这一款单独的标题。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07144", "MPX 26160T-100G", "T和100G留着，没有抄 MPX 26160。官网把 26000-100G 和 26000T-100G 写在一起，不是这一款单独的标题。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07145", "MPX 26200", "没有抄 MPX 26200T-100G。官网把 26100、26160、26200 写在一起，不是这一款单独的标题。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07146", "MPX 26200T-100G", "T和100G留着，没有抄 MPX 26200。官网把 26000-100G 和 26000T-100G 写在一起，不是这一款单独的标题。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07147", "MPX 5901", "没有抄 MPX 5905 或 MPX 5910。官网打开的是 MPX 5900 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07148", "MPX 5905", "没有抄 MPX 5901 或 MPX 5910。官网打开的是 MPX 5900 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07149", "MPX 5910", "没有抄 MPX 5901 或 MPX 5905。官网打开的是 MPX 5900 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07150", "MPX 8905", "没有抄 MPX 8910。官网打开的是 MPX 8900 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07151", "MPX 8910", "没有抄 MPX 8905 或 MPX 8920。官网打开的是 MPX 8900 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07152", "MPX 8920", "没有抄 MPX 8910 或 MPX 8930。官网打开的是 MPX 8900 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07153", "MPX 8930", "没有抄 MPX 8920。官网打开的是 MPX 8900 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07154", "MPX 9110", "没有抄 MPX 9120，也没有抄已经有规格的 MPX 9130。官网打开的是 MPX 9100 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07155", "MPX 9120", "没有抄 MPX 9110，也没有抄已经有规格的 MPX 9130。官网打开的是 MPX 9100 系列页，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07157", "MPX/SDX 26100-100G", "斜杠和100G留着，没有并进 MPX 26100 或 MPX 26100T-100G。官网标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07158", "MPX/SDX 26100-50S", "斜杠和50S留着，没有抄 MPX/SDX 26100-100G。官网打开的是 MPX 26000-50S，标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07159", "MPX/SDX 26160-100G", "斜杠和100G留着，没有并进 MPX 26160，也没有抄 MPX/SDX 26100-100G。官网标题不是这一款。", "思杰/citrix", "NetScaler官网检索"),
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
    if counts != {"完全匹配": 3, "三方": 2, "仍未找到": 42, "待核": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 6:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47112:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47112).model != "SG126P":
        raise RuntimeError("47112")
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
    if unmapped(db) != 6350:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47112, True):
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
    if new_ids != list(range(47113, 47118)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47113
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
    if unmapped(db) != 6345:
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
    if detail.cell(5068, 2).value != "NET-07105" or detail.cell(START, 2).value:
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
    if pending.cell(288, 2).value != "NET-06978" or pending.max_row != 288 or third_sheet.max_row != 600 or alias.max_row != 40 or params.max_row != 8767:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8767, 2).value != "NET-07105":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5068)}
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
    if detail.cell(5068, 2).value != "NET-07105" or detail.cell(START, 2).value != "NET-07106" or detail.cell(5118, 2).value != "NET-07159" or detail.cell(5119, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5069, 5).value != "完全匹配":
        raise SystemExit("SG126PL")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 291 or pending.cell(288, 2).value != "NET-06978" or pending.cell(289, 2).value != "NET-07109" or pending.cell(291, 2).value != "NET-07112":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8773 or params.cell(8767, 2).value != "NET-07105" or params.cell(8768, 2).value != "NET-07106" or params.cell(8773, 2).value != "NET-07117":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 602 or third_sheet.cell(601, 2).value != "NET-07116" or third_sheet.cell(602, 2).value != "NET-07117" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row} {third_sheet.cell(third_sheet.max_row, 2).value}")
    detail.auto_filter.ref = "A1:P5118"
    params.auto_filter.ref = "A1:H8773"
    pending.auto_filter.ref = "A1:F291"
    third_sheet.auto_filter.ref = "A1:H602"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 3，系列级参数 0，三方 2，仍未找到 42，待核 3，并入别名 0。口数只抄标题正好是这一款的参数页。SL110PS、SL126PL、SL126PS 同一页千兆和10/100/100对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 3, 0, 2, 42, 3, 0)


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

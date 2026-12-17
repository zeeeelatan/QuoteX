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
BATCH = "网络规格补采20261217-b111"
START = 5419
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
    "network/tg-net-s1500-datasheet.pdf": "http://www.tg-net.cn/downloads/414.html",
    "network/netgear-dgn1000-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/DGN1000.pdf",
    "network/netgear-ex8000-user-manual.pdf": "https://www.downloads.netgear.com/files/GDC/EX8000/EX8000_UM_EN.pdf",
    "network/netgear-fs108p-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/FS108P.pdf",
    "network/netgear-fs116p-datasheet.pdf": "https://www.downloads.netgear.com/files/fs116p_ds_10dec09.pdf",
    "network/netgear-unmanaged-300-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/UnmanagedSwitches300.pdf",
    "network/netgear-fs608-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/FS608v2/FS608%20v2_datasheet_23Sept2003.pdf",
    "network/netgear-fs728tlp-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/FS526T-FS726T-FS728TLP-FS728TP-FS750T2.pdf",
}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47179))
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
    "NET-08575", "NET-08583", "NET-08584", "NET-08588", "NET-08591", "NET-08592", "NET-08595", "NET-08596", "NET-08597", "NET-08598", "NET-08611", "NET-08614",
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
    gone("NET-08685", "W330A", "没有抄W330R或W331A。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08686", "W330R", "没有抄W330A或W316R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08687", "W331A", "没有抄W330A或W330R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08688", "W368R", "没有抄W369R或W311R。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08689", "W369R", "https://detail.zol.com.cn/307/306953/param.shtml",
          "1个10/100Mbps WAN口 4个10/100Mbps LAN口",
          "中关村参数页标题是腾达W369R。网络接口是1个10/100Mbps WAN口 4个10/100Mbps LAN口。10/100没有加成。无线速率没有写成网口。适配器电压没有当成整机功耗。没有抄W368R。",
          [("接口", "端口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口")],
          "腾达/Tenda"),
    gone("NET-08690", "W541R", "没有并进W541R+。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08691", "W541R+", "加号留着，没有并进W541R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08692", "W548D", "D留着，没有抄W54A或W54R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08693", "W54A", "A留着，没有抄W54R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08694", "W54R", "没有抄W54A或W568R。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08695", "W568R", "https://detail.zol.com.cn/342/341008/param.shtml",
          "1个10/100/1000Mbps WAN口 3个10/100/1000Mbps LAN口",
          "中关村参数页标题是腾达W568R。网络接口是1个10/100/1000Mbps WAN口 3个10/100/1000Mbps LAN口。USB没有写成业务口。无线速率没有写成网口。适配器电压没有当成整机功耗。没有抄W54R。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口 3个10/100/1000Mbps LAN口")],
          "腾达/Tenda"),
    gone("NET-08696", "W911R", "没有抄W568R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08697", "WPL-6005", "连字符留着。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08699", "YT100", "Video留在厂商名里，没有去掉。", "天创恒达/TCHD Video", "天创恒达官网检索"),
    gone("NET-08700", "TAD-61228", "没有抄TAD-81138。", "天融信/TOPSEC", "天融信官网检索"),
    gone("NET-08701", "TAD-81138", "没有抄TAD-61228。", "天融信/TOPSEC", "天融信官网检索"),
    gone("NET-08702", "TOPAPP8000", "官网TopAP 8000是另一系列，没有写入。", "天融信/TOPSEC", "天融信官网检索"),
    gone("NET-08703", "R3100", "没有抄R4100或R4200。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08704", "R4100", "没有抄R3100或R4200。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08705", "R4200", "没有抄R4100。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08706", "S1100-PWR-16F-2G", "PWR留着，没有从型号猜口数。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08707", "S1100-PWR-24F-4G", "没有并进S1100-PWR-16F-2G或S1100-PWR-8F-2G。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08708", "S1100-PWR-8F-2G", "没有从型号里的8猜口数。", "万网博通/TG-NET", "万网博通官网检索"),
    exact("NET-08711", "S1500-24G", "http://www.tg-net.cn/downloads/414.html",
          "24 个 10/100/1000M 电口",
          "万网博通产品资料订货行标题是S1500-24G。固定端口是24个10/100/1000M电口。同一页S1500-26G-2F的光口没有抄过来。整组写的52Gbps和30W没有写在这一款型号名后面，没有写入。44.5毫米没有写成U。",
          [("接口", "端口", "24 个 10/100/1000M 电口")],
          "万网博通/TG-NET", "TG-NET", "network/tg-net-s1500-datasheet.pdf"),
    exact("NET-08712", "S1500-26G-2F", "http://www.tg-net.cn/downloads/414.html",
          "24 个 10/100/1000M 电口；2 个千兆 SFP 独立光口",
          "万网博通产品资料订货行标题是S1500-26G-2F。固定端口是24个10/100/1000M电口和2个千兆SFP独立光口。独立光口按固定口写入。整组写的52Gbps和30W没有写在这一款型号名后面，没有写入。没有抄S1500-24G。",
          [("接口", "端口", "24 个 10/100/1000M 电口；2 个千兆 SFP 独立光口")],
          "万网博通/TG-NET", "TG-NET", "network/tg-net-s1500-datasheet.pdf"),
    gone("NET-08713", "S2000-24G", "没有抄S1500-24G或S2000-24G-2F。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08714", "S2000-24G-2F", "没有抄S2000-24G。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08715", "S2100-24G", "官网页是S2100-26G-2F-V3和S2100-10G-2F，没有抄过来。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08716", "S2100-24G-2F", "没有抄S2100-26G-2F或S2100-24G。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08717", "S2500-24G", "没有抄S1500-24G或S2500-26G-2F。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08718", "S2500-26G-2F", "没有抄S1500-26G-2F。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08723", "S3500-48F-4G", "官网页型号是S3500-48G-6F，没有抄过来。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08724", "S3500-52G-4F", "没有抄S3500-48F-4G或S5500。", "万网博通/TG-NET", "万网博通官网检索"),
    gone("NET-08729", "AC1200M", "M留着。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08730", "CG814M", "没有抄DG834G。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08731", "DG834G", "没有抄DG834N或DGN1000。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08732", "DG834N", "没有抄DG834G。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08733", "DGN1000", "https://www.downloads.netgear.com/files/GDC/datasheet/en/DGN1000.pdf",
          "Four (4) Fast Ethernet ports",
          "网捷数据表标题是DGN1000。性能栏写Four (4) Fast Ethernet ports。Fast Ethernet没有加成。N150是无线等级，没有写成网口。毫米没有写成U。",
          [("接口", "端口", "Four (4) Fast Ethernet ports")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-dgn1000-datasheet.pdf"),
    gone("NET-08734", "DGND3700", "没有抄DGN1000。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08742", "EX8000", "https://www.downloads.netgear.com/files/GDC/EX8000/EX8000_UM_EN.pdf",
          "Four 10/100/1000 Mbps Ethernet ports",
          "网捷手册型号是EX8000。规格表写Local: Four 10/100/1000 Mbps Ethernet ports。正文四个千兆局域网口和这一行一致。AC3000是无线等级，没有当成另一款。USB没有写成业务口。没有抄已经有规格的EX型号。厘米没有写成U。",
          [("接口", "端口", "Four 10/100/1000 Mbps Ethernet ports")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-ex8000-user-manual.pdf"),
    gone("NET-08743", "FastIron 4802", "网捷官网没有这一款，没有拿别的品牌页面写入。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08744", "FS108P", "https://www.downloads.netgear.com/files/GDC/datasheet/en/FS108P.pdf",
          "8 auto speed-sensing 10/100 RJ-45 ports",
          "网捷数据表标题是FS108P。端口是8个自适应10/100。交换容量1.6Gbps。整机功耗56.1W，PoE功耗53W，是两行分开的栏。适配器48V没有当成整机功耗。10/100没有加成。毫米没有写成U。没有抄FS108。",
          [("接口", "端口", "8 auto speed-sensing 10/100 RJ-45 ports"), ("性能", "交换容量", "1.6Gbps"), ("电源", "设备功耗", "56.1W maximum"), ("电源", "PoE功率", "53W maximum (Ports 1 – 4)")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-fs108p-datasheet.pdf"),
    gone("NET-08745", "FS116E", "E留着，没有抄FS116或FS116P。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08746", "FS116P", "https://www.downloads.netgear.com/files/fs116p_ds_10dec09.pdf",
          "16 auto speed-sensing 10/100 Mbps RJ-45 ports",
          "网捷数据表标题是FS116P。端口是16个自适应10/100。交换容量3.2Gbps。整机功耗72W，PoE功率55W，是两行分开的栏。适配器48V和70W是电源输出，没有当成整机功耗。10/100没有加成。毫米没有写成U。没有抄FS116E。",
          [("接口", "端口", "16 auto speed-sensing 10/100 Mbps RJ-45 ports"), ("性能", "交换容量", "3.2 Gbps"), ("电源", "设备功耗", "72W maximum"), ("电源", "PoE功率", "55W maximum")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-fs116p-datasheet.pdf"),
    exact("NET-08747", "FS305", "https://www.downloads.netgear.com/files/GDC/datasheet/en/UnmanagedSwitches300.pdf",
          "5 10/100Mbps ports",
          "网捷300系列数据表有单独的FS305列。10/100Mbps端口是5个，千兆端口那一格是空的。802.3ab只适用于GS308，没有写入。没有抄FS308或GS308。毫米没有写成U。",
          [("接口", "端口", "5 10/100Mbps ports")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-unmanaged-300-datasheet.pdf"),
    exact("NET-08748", "FS308", "https://www.downloads.netgear.com/files/GDC/datasheet/en/UnmanagedSwitches300.pdf",
          "8 10/100Mbps ports",
          "网捷300系列数据表有单独的FS308列。10/100Mbps端口是8个，千兆端口那一格是空的。旁边GS308的8个千兆口没有抄过来。毫米没有写成U。",
          [("接口", "端口", "8 10/100Mbps ports")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-unmanaged-300-datasheet.pdf"),
    exact("NET-08749", "FS608", "https://www.downloads.netgear.com/files/GDC/FS608v2/FS608%20v2_datasheet_23Sept2003.pdf",
          "8-port Fast Ethernet Switch；RJ-45 connector for 10BASE-T and 100BASE-TX",
          "网捷数据表标题是FS608，包装清单也是FS608。8个百兆口，接口是10BASE-T和100BASE-TX。功耗7.5W。文件名里的v2和订货号D-FS608v2-1没有改型号。通用线速没有写成这台的包转发率。毫米没有写成U。",
          [("接口", "端口", "8-port Fast Ethernet Switch；RJ-45 connector for 10BASE-T and 100BASE-TX"), ("电源", "设备功耗", "7.5 W maximum")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-fs608-datasheet.pdf"),
    gone("NET-08750", "FS726T", "这份数据表标题是FS526T，没有把那一列写入。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08751", "FS726TP", "TP留着，没有抄FS728TP或FS728TLP。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08752", "FS728TLP", "https://www.downloads.netgear.com/files/GDC/datasheet/en/FS526T-FS726T-FS728TLP-FS728TP-FS750T2.pdf",
          "24 10/100Mbps ports；2 dedicated Gigabit copper ports and 2 combo copper/SFP ports",
          "网捷数据表FS728TLP这一列是24个10/100口、2个独立千兆电口和2个光电复用口。规格表千兆口写4，和2加2一致，复用没有另算。PoE预算100W，整机功耗124w，是两行分开的栏。43毫米没有写成U。没有抄FS726T或FS728TP。",
          [("接口", "端口", "24 10/100Mbps ports；2 dedicated Gigabit copper ports and 2 combo copper/SFP ports"), ("电源", "PoE功率", "100W"), ("电源", "设备功耗", "124w")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-fs728tlp-datasheet.pdf"),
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
    if counts != {"完全匹配": 10, "三方": 2, "仍未找到": 38}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47178:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47178).model != "W316R":
        raise RuntimeError("47178")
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
    if unmapped(db) != 6284:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47178, True):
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
    if new_ids != list(range(47179, 47191)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47179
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
    if unmapped(db) != 6272:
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
    if detail.cell(5418, 2).value != "NET-08684" or detail.cell(START, 2).value:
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
    if pending.cell(307, 2).value != "NET-08614" or pending.max_row != 307 or third_sheet.max_row != 628 or alias.max_row != 40 or params.max_row != 8882:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8882, 2).value != "NET-08684" or third_sheet.cell(628, 2).value != "NET-08684":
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
    if detail.cell(5418, 2).value != "NET-08684" or detail.cell(START, 2).value != "NET-08685" or detail.cell(5468, 2).value != "NET-08752" or detail.cell(5469, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5423, 2).value != "NET-08689" or detail.cell(5423, 5).value != "三方":
        raise SystemExit("W369R")
    if detail.cell(5442, 2).value != "NET-08711" or detail.cell(5442, 5).value != "完全匹配":
        raise SystemExit("S1500-24G")
    if detail.cell(5456, 2).value != "NET-08733" or detail.cell(5456, 5).value != "完全匹配":
        raise SystemExit("DGN1000")
    if detail.cell(5468, 2).value != "NET-08752" or detail.cell(5468, 5).value != "完全匹配":
        raise SystemExit("FS728TLP")
    if detail.cell(5418, 5).value != "三方":
        raise SystemExit("W316R")
    if pending.max_row != 307 or pending.cell(295, 2).value != "NET-08542" or pending.cell(307, 2).value != "NET-08614":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8903 or params.cell(8882, 2).value != "NET-08684" or params.cell(8883, 2).value != "NET-08689" or params.cell(8903, 2).value != "NET-08752":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 630 or third_sheet.cell(628, 2).value != "NET-08684" or third_sheet.cell(629, 2).value != "NET-08689" or third_sheet.cell(630, 2).value != "NET-08695" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5468"
    params.auto_filter.ref = "A1:H8903"
    pending.auto_filter.ref = "A1:F307"
    third_sheet.auto_filter.ref = "A1:H630"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 10，系列级参数 0，三方 2，仍未找到 38，待核 0，并入别名 0。口数只抄标题正好是这一款的那一列或订货行。整组交换容量没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 10, 0, 2, 38, 0, 0)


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

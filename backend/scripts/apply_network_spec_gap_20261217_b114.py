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
BATCH = "网络规格补采20261217-b114"
START = 5569
NG = "网捷/NETGEAR"
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
    "network/netgear-rax200-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/RAX200.pdf",
    "network/netgear-rax40-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/RAX40.pdf",
    "network/netgear-rax50-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/RAX50/RAX50_DS.pdf",
    "network/netgear-rbs350-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/RBS350.pdf",
    "network/netgear-wac510-user-manual.pdf": "https://www.downloads.netgear.com/files/GDC/WAC510/WAC510_UM_EN.pdf",
    "network/netgear-wms5316-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/WMS5316.pdf",
    "network/netgear-wndr3400-user-manual.pdf": "https://www.downloads.netgear.com/files/GDC/WNDR3400V1/WNDR3400_UM_31AUG2010.pdf",
    "network/netgear-wndr3700-user-manual.pdf": "https://www.downloads.netgear.com/files/GDC/WNDR3700V1/WNDR3700_UM_16OCT2009.pdf",
    "network/netgear-wndr3800-user-manual.pdf": "https://www.downloads.netgear.com/files/WNDR3800/Documentation/UM/WNDR3800_UM_8Sep11.pdf",
}

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47225))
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
    gone("NET-08887", "RAX20 AX1800", "打开的数据表标题不是整串RAX20 AX1800，没有写入，也没有从AX1800猜口数。", NG, "网捷官网检索"),
    exact("NET-08888", "RAX200", "https://www.downloads.netgear.com/files/GDC/datasheet/en/RAX200.pdf",
          "Five (5) 10/100/1000 Mbps Gigabit Ethernet ports + one (1) 2.5G/1Gbps Multi-Gig port",
          "网捷数据表标题是RAX200。端口是Five (5) 10/100/1000 Mbps Gigabit Ethernet ports加一个2.5G/1Gbps Multi-Gig口。LAN写4个千兆加这个Multi-Gig口，WAN写1个千兆或这个Multi-Gig口，是同一个口的用途，没有另算。后面的One (1) 2.5G是同一个口。端口聚合没有另算。USB不是业务口。没有抄RAX120。",
          [("接口", "端口", "Five (5) 10/100/1000 Mbps Gigabit Ethernet ports + one (1) 2.5G/1Gbps Multi-Gig port (configurable)")],
          NG, "NETGEAR", "network/netgear-rax200-datasheet.pdf"),
    exact("NET-08889", "RAX40", "https://www.downloads.netgear.com/files/GDC/datasheet/en/RAX40.pdf",
          "Five (5) 10/100/1000 Mbps Gigabit Ethernet ports - 1 WAN & 4 LAN",
          "网捷数据表标题是RAX40，包装是AX3000 WiFi Router (RAX40)。端口是Five (5) 10/100/1000 Mbps Gigabit Ethernet ports，下面写1 WAN和4 LAN。图上的Four Gigabit Ethernet是这4个LAN。没有写入RAX40 AX3000。",
          [("接口", "端口", "Five (5) 10/100/1000 Mbps Gigabit Ethernet ports - 1 WAN & 4 LAN")],
          NG, "NETGEAR", "network/netgear-rax40-datasheet.pdf"),
    gone("NET-08890", "RAX40 AX3000", "数据表标题和包装都是RAX40，不是整串RAX40 AX3000，没有写入，也没有并进RAX40。", NG, "网捷官网检索"),
    exact("NET-08891", "RAX50", "https://www.downloads.netgear.com/files/GDC/RAX50/RAX50_DS.pdf",
          "Five (5) 10/100/1000 Mbps Gigabit Ethernet ports - 1 WAN & 4 LAN",
          "网捷数据表标题是RAX50，包装是AX5400 WiFi Router (RAX50)。端口是Five (5) 10/100/1000 Mbps Gigabit Ethernet ports，下面写1 WAN和4 LAN。AX5400是无线速率。没有写入RAX40 AX3000或RAX70 AX6600。",
          [("接口", "端口", "Five (5) 10/100/1000 Mbps Gigabit Ethernet ports - 1 WAN & 4 LAN")],
          NG, "NETGEAR", "network/netgear-rax50-datasheet.pdf"),
    gone("NET-08892", "RAX70 AX6600", "数据表标题是RAX70，不是整串RAX70 AX6600，没有写入。", NG, "网捷官网检索"),
    third("NET-08893", "RAX80", "https://detail.zol.com.cn/1281/1280521/param.shtml",
          "1个10/100/1000Mbps WAN口 5个10/100/1000Mbps LAN口",
          "中关村参数页标题是NETGEAR RAX80。网络接口是1个10/100/1000Mbps WAN口 5个10/100/1000Mbps LAN口。6000Mbps是无线速率。USB不是业务口。AC 100-240V是输入电压，没有当成整机功耗。没有并进RAX80 AX6000M。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口 5个10/100/1000Mbps LAN口")], NG),
    third("NET-08894", "RAX80 AX6000M", "https://detail.zol.com.cn/1394/1393910/param.shtml",
          "1个10/100Mbps WAN口，6个10/100Mbps LAN口",
          "中关村参数页标题是NETGEAR RAX80 AX6000M。网络接口是1个10/100Mbps WAN口，6个10/100Mbps LAN口，没有加成10/100/1000。1600Mbps是无线速率。包装里的千兆网线是附件，没有拿来改口速。没有并进RAX80。",
          [("接口", "端口", "1个10/100Mbps WAN口，6个10/100Mbps LAN口")], NG),
    gone("NET-08896", "RBK50", "没有并进已经仍未找到的Orbi RBK50，也没有抄RBK30。", NG, "网捷官网检索"),
    gone("NET-08897", "RBK53", "没有并进Orbi RBK53。", NG, "网捷官网检索"),
    gone("NET-08898", "RBK752", "数据表口数写在Orbi Router (RBR750)和Orbi Satellite (RBS750)下面，没有写入。", NG, "网捷官网检索"),
    gone("NET-08899", "RBK753 AX12600", "数据表标题是RBK753，不是整串RBK753 AX12600，口数写在子型号下面，没有写入。", NG, "网捷官网检索"),
    gone("NET-08900", "RBK852", "口数写在路由器和卫星下面，没有把整组口数写入RBK852。", NG, "网捷官网检索"),
    gone("NET-08901", "RBK853", "数据表口数写在Orbi Router和Orbi Satellites下面，没有写入。", NG, "网捷官网检索"),
    gone("NET-08902", "RBK854", "没有打开标题正好是RBK854的规格栏。", NG, "网捷官网检索"),
    gone("NET-08903", "RBKE963B", "数据表口数写在Orbi Router (RBRE960B)和Orbi Satellites (RBSE960B)下面，没有写入。", NG, "网捷官网检索"),
    exact("NET-08905", "RBS350", "https://www.downloads.netgear.com/files/GDC/datasheet/en/RBS350.pdf",
          "Two (2) 10/100/1000Mbps Gigabit Ethernet LAN ports",
          "网捷数据表标题是RBS350，包装是One (1) Orbi Satellite (RBS350)。端口栏写Two (2) 10/100/1000Mbps Gigabit Ethernet LAN ports。12V适配器没有当成整机功耗。AX1800是无线速率。没有抄RBS20或RBS750。",
          [("接口", "端口", "Two (2) 10/100/1000Mbps Gigabit Ethernet LAN ports")],
          NG, "NETGEAR", "network/netgear-rbs350-datasheet.pdf"),
    gone("NET-08911", "SRS60", "快速安装指南口数写在SRR60下面，没有写入SRS60。", NG, "网捷官网检索"),
    exact("NET-08912", "WAC510", "https://www.downloads.netgear.com/files/GDC/WAC510/WAC510_UM_EN.pdf",
          "One WAN PoE port and one regular (non-PoE) LAN port, both 10/100/1000BASE-T",
          "网捷用户手册标题是Model WAC510。硬件接口是一个WAN PoE口和一个普通LAN口，都是10/100/1000BASE-T。PoE consumption 9.3W是整机取电。12 VDC 2.5A是可选适配器，没有当成整机功耗。没有抄WAC720、WAC730、WAC740。1.45英寸没有写成U。",
          [("接口", "端口", "One WAN PoE port and one regular (non-PoE) LAN port, both of which are 10/100/1000BASE-T RJ-45 ports"), ("电源", "设备功耗", "PoE consumption 9.3W")],
          NG, "NETGEAR", "network/netgear-wac510-user-manual.pdf"),
    gone("NET-08916", "WAG102", "没有打开标题正好是WAG102的规格栏。", NG, "网捷官网检索"),
    gone("NET-08917", "WAG302", "没有抄WAG102。", NG, "网捷官网检索"),
    gone("NET-08918", "WAGL102", "没有抄WAG102或WGL102。", NG, "网捷官网检索"),
    gone("NET-08919", "WG102", "没有抄WAG102。", NG, "网捷官网检索"),
    gone("NET-08920", "WG103", "没有抄WG102。", NG, "网捷官网检索"),
    gone("NET-08921", "WG302", "没有并进WG302-150。", NG, "网捷官网检索"),
    gone("NET-08922", "WG302-150", "连字符留着，没有并进WG302。", NG, "网捷官网检索"),
    gone("NET-08923", "WG602", "没有抄WG302。", NG, "网捷官网检索"),
    gone("NET-08924", "WGAP150", "没有从型号猜口数。", NG, "网捷官网检索"),
    gone("NET-08925", "WGAP950", "没有抄WGAP150。", NG, "网捷官网检索"),
    gone("NET-08926", "WGE111", "没有从型号猜口数。", NG, "网捷官网检索"),
    gone("NET-08927", "WGL102", "没有抄WAGL102。", NG, "网捷官网检索"),
    gone("NET-08928", "WGM124 (Pre-N)", "括号留着，标题必须是整串，没有写入。", NG, "网捷官网检索"),
    gone("NET-08929", "WGR101", "没有抄WGR614。", NG, "网捷官网检索"),
    gone("NET-08930", "WGR612", "没有抄WGR614。", NG, "网捷官网检索"),
    gone("NET-08931", "WGR614", "打开的数据表文件名是V8，没有写入WGR614，也没有并进V9、V10或L。", NG, "网捷官网检索"),
    gone("NET-08932", "WGR614(V10)", "括号和V留着，没有并进WGR614。对比页不能当依据。", NG, "网捷官网检索"),
    gone("NET-08933", "WGR614(V9)", "括号和V留着，没有并进WGR614或WGR614(V10)。", NG, "网捷官网检索"),
    gone("NET-08934", "WGR614L", "L留着，没有并进WGR614。", NG, "网捷官网检索"),
    gone("NET-08935", "WGT624", "没有抄WGR614。", NG, "网捷官网检索"),
    gone("NET-08936", "WGT634U", "没有抄WGT624。", NG, "网捷官网检索"),
    gone("NET-08937", "WGU624", "没有抄WGT624。", NG, "网捷官网检索"),
    exact("NET-08938", "WMS5316", "https://www.downloads.netgear.com/files/GDC/datasheet/en/WMS5316.pdf",
          "4-port 10/100/1000",
          "网捷数据表标题是WMS5316。硬件栏写Gigabit RJ45 Ports LAN，这一列是Switch 4-port 10/100/1000。USB不是业务口。可管理AP数量不是业务口。交流输入和DC 5V/5A没有当成整机功耗。1.7英寸没有写成U。",
          [("接口", "端口", "4-port 10/100/1000")],
          NG, "NETGEAR", "network/netgear-wms5316-datasheet.pdf"),
    gone("NET-08941", "WN3050RP", "没有抄WN1000RP或WN3000RP。", NG, "网捷官网检索"),
    gone("NET-08943", "WN802T", "没有抄WN804。", NG, "网捷官网检索"),
    gone("NET-08944", "WN804", "没有抄WN802T或WN604。", NG, "网捷官网检索"),
    gone("NET-08948", "WNDAP330", "没有抄WNDAP350或WNDAP360。", NG, "网捷官网检索"),
    gone("NET-08951", "WNDR3300", "没有抄WNDR3400、WNDR3700或WNDR3800。", NG, "网捷官网检索"),
    exact("NET-08952", "WNDR3400", "https://www.downloads.netgear.com/files/GDC/WNDR3400V1/WNDR3400_UM_31AUG2010.pdf",
          "LAN 10BASE-T or 100BASE-Tx, RJ-45；WAN 10BASE-T or 100BASE-Tx, RJ-45",
          "网捷用户手册标题是WNDR3400，型号格是Model Number: WNDR3400。接口是LAN 10BASE-T or 100BASE-Tx和WAN 10BASE-T or 100BASE-Tx，没有加成10/100/1000，也没有从型号猜口数。12V适配器输出没有当成整机功耗。没有用WNDR3400v2，没有抄WNDR3300或WNDR3700。",
          [("接口", "端口", "LAN 10BASE-T or 100BASE-Tx, RJ-45；WAN 10BASE-T or 100BASE-Tx, RJ-45")],
          NG, "NETGEAR", "network/netgear-wndr3400-user-manual.pdf"),
    exact("NET-08953", "WNDR3700", "https://www.downloads.netgear.com/files/GDC/WNDR3700V1/WNDR3700_UM_16OCT2009.pdf",
          "LAN 10BASE-T or 100BASE-Tx or 1000BASE-T, RJ-45；WAN 10BASE-T or 100BASE-Tx or 1000BASE-T, RJ-45",
          "网捷用户手册标题是WNDR3700，型号格是Model Number: WNDR3700。接口是LAN和WAN的10BASE-T or 100BASE-Tx or 1000BASE-T，没有另写口数，也没有从型号猜成4个LAN。12V适配器没有当成整机功耗。没有用WNDR3700v2，没有抄WNDR3400或WNDR3800。",
          [("接口", "端口", "LAN 10BASE-T or 100BASE-Tx or 1000BASE-T, RJ-45；WAN 10BASE-T or 100BASE-Tx or 1000BASE-T, RJ-45")],
          NG, "NETGEAR", "network/netgear-wndr3700-user-manual.pdf"),
    exact("NET-08954", "WNDR3800", "https://www.downloads.netgear.com/files/WNDR3800/Documentation/UM/WNDR3800_UM_8Sep11.pdf",
          "four local (LAN) 10/100/1000 Mbps Ethernet ports；The Internet (WAN) 10/100/1000 Mbps Ethernet port",
          "网捷用户手册标题是WNDR3800。正文写四个局域网10/100/1000口和一个广域网10/100/1000口。灯色表示链路速率，没有和口速对不上。USB不是业务口。没有抄WNDR3700。",
          [("接口", "端口", "four local (LAN) 10/100/1000 Mbps Ethernet ports；The Internet (WAN) 10/100/1000 Mbps Ethernet port")],
          NG, "NETGEAR", "network/netgear-wndr3800-user-manual.pdf"),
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
    if counts != {"完全匹配": 9, "三方": 2, "仍未找到": 39}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 12:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47224:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47224).model != "RAX120":
        raise RuntimeError("47224")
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
    if unmapped(db) != 6238:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47224, True):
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
    if new_ids != list(range(47225, 47236)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47225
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
    if unmapped(db) != 6227:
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
    if detail.cell(5568, 2).value != "NET-08886" or detail.cell(5568, 4).value != "RAX120" or detail.cell(START, 2).value:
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
    if pending.cell(310, 2).value != "NET-08855" or pending.cell(309, 2).value != "NET-08840" or pending.cell(308, 2).value != "NET-08781" or pending.max_row != 310 or third_sheet.max_row != 634 or alias.max_row != 40 or params.max_row != 8956:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8956, 2).value != "NET-08886" or third_sheet.cell(634, 2).value != "NET-08870":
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
    if detail.cell(5568, 2).value != "NET-08886" or detail.cell(5568, 4).value != "RAX120" or detail.cell(START, 2).value != "NET-08887" or detail.cell(5618, 2).value != "NET-08954" or detail.cell(5619, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5570, 2).value != "NET-08888" or detail.cell(5570, 5).value != "完全匹配":
        raise SystemExit("RAX200")
    if detail.cell(5575, 2).value != "NET-08893" or detail.cell(5575, 5).value != "三方" or detail.cell(5576, 2).value != "NET-08894" or detail.cell(5576, 5).value != "三方":
        raise SystemExit("RAX80")
    if detail.cell(5524, 2).value != "NET-08840" or detail.cell(5524, 5).value != "待核":
        raise SystemExit("JNR3210")
    if detail.cell(5538, 2).value != "NET-08855" or detail.cell(5538, 5).value != "待核":
        raise SystemExit("MS510TXPP")
    if detail.cell(5567, 2).value != "NET-08884" or detail.cell(5567, 5).value != "完全匹配":
        raise SystemExit("R8500")
    if pending.max_row != 310 or pending.cell(308, 2).value != "NET-08781" or pending.cell(309, 2).value != "NET-08840" or pending.cell(310, 2).value != "NET-08855":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8968 or params.cell(8956, 2).value != "NET-08886" or params.cell(8957, 2).value != "NET-08888" or params.cell(8968, 2).value != "NET-08954":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 636 or third_sheet.cell(634, 2).value != "NET-08870" or third_sheet.cell(635, 2).value != "NET-08893" or third_sheet.cell(636, 2).value != "NET-08894" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5618"
    params.auto_filter.ref = "A1:H8968"
    pending.auto_filter.ref = "A1:F310"
    third_sheet.auto_filter.ref = "A1:H636"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 9，系列级参数 0，三方 2，仍未找到 39，待核 0，并入别名 0。口数只抄标题正好是这一款的那一列或参数页。套装页写在子型号下面的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 9, 0, 2, 39, 0, 0)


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

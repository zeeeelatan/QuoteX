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
BATCH = "网络规格补采20261217-b105"
START = 5119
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
    + list(range(46970, 47118))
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
    "NET-07109", "NET-07111", "NET-07112",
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
    gone("NET-07160", "MPX/SDX 26160-50S", "50S留着。官网把 26100-50S、26160-50S、26200-50S 写在一起，标题不是这一款。没有抄 MPX/SDX 26200-50S，也没有抄已经有规格的 MPX/SDX 26200-100G。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07162", "MPX/SDX 26200-50S", "50S留着。官网把三款 50S 写在一起，标题不是这一款。没有抄 MPX/SDX 26160-50S，也没有并进已经有规格的 MPX/SDX 26200-100G。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07163", "NETSCALER5910", "没有并进 MPX 5910。连写的型号名留着。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07164", "NETSCALER7500", "没有抄 NETSCALER7600，也没有并进 NSMPX-7500。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07165", "NETSCALER7600", "没有抄 NETSCALER7500 或 NETSCALER8200。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07166", "NETSCALER8200", "没有抄 NETSCALER7600 或 NETSCALER8905。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07167", "NETSCALER8905", "没有并进 MPX 8905，也没有抄 NSMPX-8900。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07168", "NSMPX-7500", "连字符留着，没有并进 NETSCALER7500，也没有抄 NSMPX-8000。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07169", "NSMPX-8000", "连字符留着，没有抄 NSMPX-7500 或 NSMPX-8900。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07170", "NSMPX-8900", "连字符留着，没有抄 NSMPX-8000，也没有并进 NETSCALER8905。", "思杰/citrix", "NetScaler官网检索"),
    gone("NET-07175", "7500", "官网没有标题正好是 7500 的规格列。没有抄 7200、7300、7600 系列已有型号的机架高度，也没有把某一款的口数写成系列口数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07180", "7613", "官网规格列是 7613-S，不是 7613。没有抄 7603、7604、7606、7609、C7606-S 的机架高度。槽位没有写成固定口。", "思科/Cisco", "思科官网检索"),
    gone("NET-07183", "CISCO1701-K9", "这一页打开是403，正文没有出来。K9留着。", "思科/Cisco", "思科官网检索"),
    exact("NET-07186", "1921", "https://www.cisco.com/c/en/us/products/collateral/routers/1900-series-integrated-services-routers-isr/data_sheet_c78-598389.html",
          "RJ-45 onboard LAN/WAN 10/100/1000 ports：2；Typical power (no modules) 25W；机箱高度1 rack unit (1RU)",
          "思科1921数据表的规格表只有 Cisco 1921 Integrated Services Router 这一列。板载RJ-45 LAN/WAN 10/100/1000口是2个。EHWIC槽、USB、Console和辅助口没有写成业务口。"
          "Typical power (no modules) 25W是这一列的功耗。最大供电容量和PoE容量没有当成整机功耗。机箱高度1 rack unit (1RU)只写在规格正文，没有写进机架高度栏。没有抄1841/K9的1U，也没有抄1941。",
          [("接口", "端口", "RJ-45 onboard LAN/WAN 10/100/1000 ports：2"),
           ("电源", "设备功耗", "Typical power (no modules) 25W"),
           ("外观", "机箱高度", "1 rack unit (1RU)")],
          "思科/Cisco", "Cisco"),
    review("NET-07187", "1941", "https://www.cisco.com/c/en/us/products/collateral/routers/1900-series-integrated-services-routers-isr/data_sheet_c78_556319.html",
         "思科1941数据表的规格表标题格是 Cisco1941, Cisco1941W，两款叠在一起。ISM槽写着1（0 on the Cisco 1941W），同一格对两款不一致。整条待核，没有写入。没有抄1841/K9的1U。",
         "思科/Cisco"),
    gone("NET-07188", "1941/K9", "规格表标题不是 1941/K9。斜杠和K9留着，没有抄1941，也没有抄1941W。", "思科/Cisco", "思科官网检索"),
    review("NET-07189", "1941W", "https://www.cisco.com/c/en/us/products/collateral/routers/1900-series-integrated-services-routers-isr/data_sheet_c78_556319.html",
         "思科1941数据表的规格表标题格是 Cisco1941, Cisco1941W，两款叠在一起。ISM槽写着1（0 on the Cisco 1941W），同一格对两款不一致。整条待核，没有写入。W留着。无线速率没有写成网口。",
         "思科/Cisco"),
    gone("NET-07190", "C1950", "C留着。官网没有标题正好是 C1950 的规格列，没有从1950猜口数，也没有抄1921或1941。", "思科/Cisco", "思科官网检索"),
    gone("NET-07195", "2600", "没有标题正好是 2600 的规格列。没有抄 C2800，也没有抄2811、2821。没有把某一款的口数写成系列口数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07199", "C2800", "C留着。没有标题正好是 C2800 的规格列，没有抄2600，也没有抄2811、2821。", "思科/Cisco", "思科官网检索"),
    gone("NET-07210", "3500", "没有标题正好是 3500 的规格列。没有抄3600或3700，也没有把某一款的口数写成系列口数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07211", "3600", "没有标题正好是 3600 的规格列。没有抄3500或3700。", "思科/Cisco", "思科官网检索"),
    gone("NET-07213", "3700", "没有标题正好是 3700 的规格列。没有抄3500或3600。", "思科/Cisco", "思科官网检索"),
    gone("NET-07223", "C3900-SPE250/K9", "斜杠和SPE250留着。没有标题正好是这一款的规格列，没有从3900猜口数。", "思科/Cisco", "思科官网检索"),
    exact("NET-07226", "888", "https://www.cisco.com/c/en/us/products/collateral/routers/887-integrated-services-router-isr/data_sheet_c78_459542.html",
          "4-port 10-/100-Mbps managed switch",
          "思科880数据表的型号列是 Cisco 888。局域网栏是4-port 10-/100-Mbps managed switch。10/100没有加成10/100/1000。没有抄 Cisco 888E 或 C888。"
          "无线选项栏点名的是888W，没有写成这一款的网口。WIC没有写成固定口。机架高度栏仍空。",
          [("接口", "端口", "4-port 10-/100-Mbps managed switch")],
          "思科/Cisco", "Cisco"),
    gone("NET-07227", "891", "官网890数据表的型号列是891F和891-24X，不是891。没有抄892。", "思科/Cisco", "思科官网检索"),
    gone("NET-07228", "892", "官网型号列是892FSP，不是892。没有抄891或892F。", "思科/Cisco", "思科官网检索"),
    gone("NET-07229", "886A", "官网型号列是 Cisco 886VA 和 C886VA，不是886A。A留着，没有并进886VA。", "思科/Cisco", "思科官网检索"),
    exact("NET-07230", "887VA", "https://www.cisco.com/c/en/us/products/collateral/routers/800-series-routers/data_sheet_c78-613481.pdf",
          "4-port 10/100-Mbps managed switch",
          "思科880VA数据表的型号列是 Cisco 887VA。局域网栏是4-port 10/100-Mbps managed switch。VA留着，没有抄886VA或887VA-M。"
          "同一张880数据表这一行也是4口10/100。系列概述里的PoE没有写成这一款的口数。机架高度栏仍空。",
          [("接口", "端口", "4-port 10/100-Mbps managed switch")],
          "思科/Cisco", "Cisco"),
    exact("NET-07231", "888E", "https://www.cisco.com/c/en/us/products/collateral/routers/887-integrated-services-router-isr/data_sheet_c78_459542.html",
          "4-port 10-/100-Mbps managed switch",
          "思科880数据表的型号列是 Cisco 888E。局域网栏是4-port 10-/100-Mbps managed switch。E留着，没有抄 Cisco 888 或 888EA。"
          "10/100没有加成10/100/1000。无线选项没有写成网口。机架高度栏仍空。",
          [("接口", "端口", "4-port 10-/100-Mbps managed switch")],
          "思科/Cisco", "Cisco"),
    gone("NET-07232", "892F", "官网型号列是892FSP，不是892F。F留着，没有并进892或892FSP。", "思科/Cisco", "思科官网检索"),
    gone("NET-07283", "Aironet 1850w", "w留着。没有打开标题正好是 Aironet 1850w 的规格列。无线速率没有写成网口。", "思科/Cisco", "思科官网检索"),
    gone("NET-07344", "ASR 9000V-V2", "官网把 ASR 9000v 和 ASR 9000v-V2 的接口写在一起，不是这一款单独的列。V2留着。没有从9000猜槽位，也没有抄口数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07359", "C4400", "C留着。没有标题正好是 C4400 的规格列，没有从4400猜口数，也没有把4431或4451的口数写成系列口数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07363", "CRS 16 slot Single-Shelf System", "官网标题是 Cisco CRS 16-Slot，带连字符。空格留着。16个槽位没有写成固定口，也没有抄4 slot或8 slot。", "思科/Cisco", "思科官网检索"),
    gone("NET-07364", "CRS 4 slot Single-Shelf System Fabric Card Chassis", "官网没有标题正好是这一款的单独列。4个槽位没有写成固定口，没有抄16 slot或8 slot。", "思科/Cisco", "思科官网检索"),
    gone("NET-07365", "CRS 8 slot Single-Shelf System", "官网没有标题正好是这一款的单独列。8个槽位没有写成固定口，没有抄16 slot或4 slot。", "思科/Cisco", "思科官网检索"),
    gone("NET-07423", "2960G", "G留着。没有标题正好是 2960G 的规格列，没有抄 WS-C2960-24，也没有从型号猜口数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07438", "WS-C2960-24", "没有标题正好是 WS-C2960-24 的规格列。没有从24猜口数，也没有抄2960G。", "思科/Cisco", "思科官网检索"),
    gone("NET-07540", "C3550", "C留着。没有标题正好是 C3550 的规格列，没有抄3560或3750。", "思科/Cisco", "思科官网检索"),
    gone("NET-07550", "3560 V2", "V2中间的空格留着。没有标题正好是 3560 V2 的规格列，没有抄3560G或 WS-C3560X-48。", "思科/Cisco", "思科官网检索"),
    gone("NET-07553", "3560G", "G留着。没有标题正好是 3560G 的规格列，没有抄3560 V2或3750G。", "思科/Cisco", "思科官网检索"),
    gone("NET-07628", "WS-C3560X-48", "没有标题正好是 WS-C3560X-48 的规格列。没有从48猜口数，也没有抄3560G。", "思科/Cisco", "思科官网检索"),
    gone("NET-07694", "3750G", "G留着。没有标题正好是 3750G 的规格列，没有抄3560G。", "思科/Cisco", "思科官网检索"),
    gone("NET-07863", "WS-5484", "没有标题正好是 WS-5484 的规格列。没有从5484猜口数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07898", "C9200", "系列页按具体后缀分型号。没有把某一款的口数写成 C9200 的系列口数，所以没有写系列级参数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07956", "C9400", "系列页按具体后缀分型号。没有把某一款的口数写成 C9400 的系列口数，所以没有写系列级参数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07958", "C9500", "系列页按具体后缀分型号。没有把某一款的口数写成 C9500 的系列口数，所以没有写系列级参数。", "思科/Cisco", "思科官网检索"),
    gone("NET-07963", "Catalyst Blade Switch 3020", "官网标题带 for HP，不是这一款。发布说明和设计指南的口数也不拿来写入。没有抄3032。", "思科/Cisco", "思科官网检索"),
    gone("NET-07964", "Catalyst Blade Switch 3032", "安装说明把3130和3032的口数写在一起，不是这一款单独的列。没有抄3020。", "思科/Cisco", "思科官网检索"),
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
    if counts != {"完全匹配": 4, "仍未找到": 44, "待核": 2}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47117:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47117).model != "X32G":
        raise RuntimeError("47117")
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
    if unmapped(db) != 6345:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47117, True):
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
    if new_ids != list(range(47118, 47122)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47118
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
    if unmapped(db) != 6341:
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
    if detail.cell(5118, 2).value != "NET-07159" or detail.cell(START, 2).value:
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
    if pending.cell(291, 2).value != "NET-07112" or pending.max_row != 291 or third_sheet.max_row != 602 or alias.max_row != 40 or params.max_row != 8773:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8773, 2).value != "NET-07117":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5118)}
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
    if detail.cell(5118, 2).value != "NET-07159" or detail.cell(START, 2).value != "NET-07160" or detail.cell(5168, 2).value != "NET-07964" or detail.cell(5169, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5132, 2).value != "NET-07186" or detail.cell(5132, 5).value != "完全匹配":
        raise SystemExit("1921")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 293 or pending.cell(291, 2).value != "NET-07112" or pending.cell(292, 2).value != "NET-07187" or pending.cell(293, 2).value != "NET-07189":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8779 or params.cell(8773, 2).value != "NET-07117" or params.cell(8774, 2).value != "NET-07186" or params.cell(8779, 2).value != "NET-07231":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 602 or third_sheet.cell(602, 2).value != "NET-07117" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5168"
    params.auto_filter.ref = "A1:H8779"
    pending.auto_filter.ref = "A1:F293"
    third_sheet.auto_filter.ref = "A1:H602"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 4，系列级参数 0，三方 0，仍未找到 44，待核 2，并入别名 0。口数只抄标题正好是这一款的那一列。1941和1941W叠在同一格，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 4, 0, 0, 44, 2, 0)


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

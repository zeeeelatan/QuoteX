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
BATCH = "网络规格补采20261217-b108"
START = 5269
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
    "network/tenda-fh456-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/FH456/FH456%20Datasheet.pdf",
    "network/tenda-i21-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/i21/i21_Datasheet.pdf",
    "network/tenda-i9-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/i9/i9_Datasheet.pdf",
    "network/tenda-n301-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/N301/N301%20Datasheet.pdf",
    "network/tenda-s16-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/S16/S16%20Datasheet.pdf",
}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47146))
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
    "NET-07109", "NET-07111", "NET-07112", "NET-07187", "NET-07189", "NET-08081",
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
    gone("NET-08521", "FH304", "没有抄FH305到FH308。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08522", "FH305", "没有抄FH304或FH306。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08523", "FH306", "没有抄FH305或FH307。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08524", "FH307", "没有抄FH306或FH308。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08525", "FH308", "没有抄FH307或FH331。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08526", "FH331", "没有抄FH308或FH360。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08527", "FH360", "没有抄FH331或FH365。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08528", "FH365", "没有抄FH360或FH450。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08529", "FH450", "https://detail.zol.com.cn/360/359578/param.shtml",
          "1个10/100/1000Mbps WAN口 1个10/100/1000Mbps LAN口 2个10/100Mbps LAN口",
          "中关村参数页标题是腾达FH450。网络接口是1个10/100/1000Mbps WAN口 1个10/100/1000Mbps LAN口 2个10/100Mbps LAN口。2个局域网是10/100，没有加成。无线速率没有写成网口。适配器电压没有当成整机功耗。没有抄FH456，也没有抄F456。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口 1个10/100/1000Mbps LAN口 2个10/100Mbps LAN口")],
          "腾达/Tenda"),
    gone("NET-08530", "FH450v3", "v3留着，没有并进FH450。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08531", "FH451", "没有抄FH450或FH456。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08532", "FH456", "https://static.tenda.com.cn/tdeweb/download/FH456/FH456%20Datasheet.pdf",
          "1* 10/100M auto-negotiation WAN port；3* 10/100M auto-negotiation LAN ports",
          "腾达FH456数据表标题是FH456。接口是1个10/100M自适应广域网和3个10/100M自适应局域网。10/100没有加成。无线速率没有写成网口。指示灯的1、2、3和WAN与接口栏一致。电源输入和适配器输出没有当成整机功耗。毫米没有写成U。没有抄F456的千兆口，也没有抄FH450。",
          [("接口", "端口", "1* 10/100M auto-negotiation WAN port；3* 10/100M auto-negotiation LAN ports")],
          "腾达/Tenda", "Tenda", "network/tenda-fh456-datasheet.pdf"),
    gone("NET-08533", "FH903", "没有抄FH456。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08534", "FS395", "没有抄FS396。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08535", "FS396", "没有抄FS395。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08536", "G6", "https://product.pconline.com.cn/wireless_router/tenda/551004_detail.html",
          "1×10/100Mbps WAN口",
          "太平洋产品页标题是腾达G6，产品型号是G6。广域网接口是1×10/100Mbps WAN口。页面没有写局域网口数，没有补。无线速率没有写成网口。适配器电压没有当成整机功耗。没有抄F6。",
          [("接口", "端口", "1×10/100Mbps WAN口")],
          "腾达/Tenda", "太平洋电脑网"),
    third("NET-08537", "i12", "https://detail.zol.com.cn/1136/1135666/param.shtml",
          "1个10/100-BaseTX 口",
          "中关村参数页标题是腾达i12。网络接口是1个10/100-BaseTX 口。连字符留着。复位键和电源接口没有写成业务口。电源功率是电源输出，没有当成整机功耗。无线速率没有写成网口。没有抄i21或i9。",
          [("接口", "端口", "1个10/100-BaseTX 口")],
          "腾达/Tenda"),
    exact("NET-08538", "i21", "https://static.tenda.com.cn/tdeweb/download/i21/i21_Datasheet.pdf",
          "1 10/100Base TX",
          "腾达i21数据表型号栏是i21。以太网口是1个10/100Base TX。配图里的Gigabit cable是线材，没有把口速加成千兆。功耗栏是小于13W。供电方式是PoE和12V适配器，没有拆成PoE功率。无线速率没有写成网口。直流电源接口没有写成业务口。没有抄i9。",
          [("接口", "端口", "1 10/100Base TX"), ("电源", "设备功耗", "<13W")],
          "腾达/Tenda", "Tenda", "network/tenda-i21-datasheet.pdf"),
    gone("NET-08539", "i3", "没有抄i12、i21或i9。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08540", "i9", "https://static.tenda.com.cn/tdeweb/download/i9/i9_Datasheet.pdf",
          "1 10/100Base TX",
          "腾达i9数据表标题是i9。以太网口是1个10/100Base TX。功耗栏是小于8W。供电方式是PoE和12V适配器，没有拆成PoE功率。无线速率没有写成网口。直流电源接口没有写成业务口。没有抄i21。",
          [("接口", "端口", "1 10/100Base TX"), ("电源", "设备功耗", "<8W")],
          "腾达/Tenda", "Tenda", "network/tenda-i9-datasheet.pdf"),
    gone("NET-08541", "mw3", "没有并进单只装或穿墙宝MW3。", "腾达/Tenda", "腾达官网检索"),
    review("NET-08542", "mw3（单只装）", "https://detail.zol.com.cn/1389/1388024/param.shtml",
           "中关村参数页标题是腾达mw3（单只装）。网络接口写百兆网口，有线标准里有IEEE 802.3ab。同一页百兆和千兆标准对不上，整条待核，没有写入。括号和单只装留着，没有并进mw3或穿墙宝MW3。",
           "腾达/Tenda"),
    gone("NET-08543", "穿墙宝MW3", "没有并进mw3或mw3（单只装）。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08544", "穿墙宝MW5（子母装）", "子母装留着，没有并进穿墙宝MW5s或穿墙宝MW6。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08545", "穿墙宝MW5s", "s留着，没有并进穿墙宝MW5（子母装）。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08546", "mw6（单只装）", "括号和单只装留着，没有并进穿墙宝MW6。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08547", "穿墙宝MW6", "没有并进mw6（单只装）。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08548", "N150", "没有抄N30或N300。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08549", "N30", "没有抄N150或N300。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08550", "N300", "https://detail.zol.com.cn/336/335899/param.shtml",
          "1个10/100Mbps WAN，3个10/100Mbps LAN口",
          "中关村参数页标题是腾达N300。网络接口是1个10/100Mbps WAN，3个10/100Mbps LAN口。10/100没有加成。无线速率没有写成网口。电源功率是电源输出，没有当成整机功耗。没有抄N301。",
          [("接口", "端口", "1个10/100Mbps WAN，3个10/100Mbps LAN口")],
          "腾达/Tenda"),
    exact("NET-08551", "N301", "https://static.tenda.com.cn/tdeweb/download/N301/N301%20Datasheet.pdf",
          "1 10/100Mbps WAN Port；3 10/100Mbps LAN Ports",
          "腾达N301数据表标题是N301。有线接口是1个10/100Mbps广域网和3个10/100Mbps局域网。10/100没有加成。无线速率没有写成网口。Wireless WAN是客户端模式，没有加成网口。没有抄N300。",
          [("接口", "端口", "1 10/100Mbps WAN Port；3 10/100Mbps LAN Ports")],
          "腾达/Tenda", "Tenda", "network/tenda-n301-datasheet.pdf"),
    gone("NET-08552", "N302", "没有抄N301或N304。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08553", "N304", "没有抄N302或N305。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08554", "N305", "没有抄N304或N310。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08555", "N310", "没有抄N305或N315。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08556", "N315", "没有抄N310或N317。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08557", "N317", "没有抄N315或N318。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08558", "N318", "没有抄N317或N4。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08559", "N4", "没有从4猜口数。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08560", "N60", "没有抄N4或N630。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08561", "N630", "没有抄N60或N80。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08562", "N80", "没有抄N630或N901。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08563", "N901", "没有抄N80。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08564", "NH-316", "连字符留着，没有抄NH-325。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08565", "NH-325", "连字符留着，没有抄NH-316。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08566", "R6000", "没有并进R6000+。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08567", "R6000+", "加号留着，没有并进R6000。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08571", "S16", "https://static.tenda.com.cn/tdeweb/download/S16/S16%20Datasheet.pdf",
          "16*10/100M auto-negotiation RJ45 ports (Auto MDI/MDIX)",
          "腾达S16数据表包装清单写的是S16。端口是16个10/100M自适应RJ45。交换容量是3.2Gbps，只写在规格正文，交换容量字段留空。10/100没有加成。线材栏的1000Base-T没有把端口加成千兆。14880pps和148800pps是通用线速，没有写成整机吞吐。适配器电压没有当成整机功耗。毫米没有写成U。没有抄S105或S108。",
          [("接口", "端口", "16*10/100M auto-negotiation RJ45 ports (Auto MDI/MDIX)"), ("性能", "交换容量", "3.2Gbps")],
          "腾达/Tenda", "Tenda", "network/tenda-s16-datasheet.pdf"),
    gone("NET-08572", "SG50 v2", "空格和v2留着。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08573", "T845", "没有从845猜口数。", "腾达/Tenda", "腾达官网检索"),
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
    if counts != {"完全匹配": 5, "三方": 4, "仍未找到": 40, "待核": 1}:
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
            with urllib.request.urlopen(request, timeout=120) as response, target.open("wb") as handle:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47145:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47145).model != "F9":
        raise RuntimeError("47145")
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
    if unmapped(db) != 6317:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47145, True):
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
    if new_ids != list(range(47146, 47155)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47146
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
    if unmapped(db) != 6308:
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
    if detail.cell(5268, 2).value != "NET-08520" or detail.cell(START, 2).value:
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
    if pending.cell(294, 2).value != "NET-08081" or pending.max_row != 294 or third_sheet.max_row != 613 or alias.max_row != 40 or params.max_row != 8813:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8813, 2).value != "NET-08516" or third_sheet.cell(613, 2).value != "NET-08514":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5218, 5268)}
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
    if detail.cell(5268, 2).value != "NET-08520" or detail.cell(START, 2).value != "NET-08521" or detail.cell(5318, 2).value != "NET-08573" or detail.cell(5319, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5277, 2).value != "NET-08529" or detail.cell(5277, 5).value != "三方":
        raise SystemExit("FH450")
    if detail.cell(5280, 2).value != "NET-08532" or detail.cell(5280, 5).value != "完全匹配":
        raise SystemExit("FH456")
    if detail.cell(5290, 2).value != "NET-08542" or detail.cell(5290, 5).value != "待核":
        raise SystemExit("mw3")
    if detail.cell(5316, 2).value != "NET-08571" or detail.cell(5316, 5).value != "完全匹配":
        raise SystemExit("S16")
    if detail.cell(5235, 2).value != "NET-08482" or detail.cell(5235, 5).value != "完全匹配":
        raise SystemExit("AC15")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 295 or pending.cell(294, 2).value != "NET-08081" or pending.cell(295, 2).value != "NET-08542":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8825 or params.cell(8813, 2).value != "NET-08516" or params.cell(8814, 2).value != "NET-08529" or params.cell(8825, 2).value != "NET-08571":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 617 or third_sheet.cell(613, 2).value != "NET-08514" or third_sheet.cell(614, 2).value != "NET-08529" or third_sheet.cell(615, 5).value != "太平洋电脑网" or third_sheet.cell(617, 2).value != "NET-08550" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5318"
    params.auto_filter.ref = "A1:H8825"
    pending.auto_filter.ref = "A1:F295"
    third_sheet.auto_filter.ref = "A1:H617"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 5，系列级参数 0，三方 4，仍未找到 40，待核 1，并入别名 0。口数只抄标题正好是这一款的数据表或参数页。mw3（单只装）同一页百兆和千兆对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 5, 0, 4, 40, 1, 0)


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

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
BATCH = "网络规格补采20261217-b107"
START = 5219
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
    "network/tenda-ac15-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/AC15/AC15%20Datasheet.pdf",
    "network/tenda-ac18-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/AC18/AC18%20Datasheet.pdf",
    "network/tenda-ac21-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/AC21/AC21_Datasheet.pdf",
    "network/tenda-ac9-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/AC9/AC9_Datasheet.pdf",
    "network/tenda-f6-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/F6/F6%20Datasheet.pdf",
    "network/tenda-f9-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/F9/F9%20Datasheet.pdf",
}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47135))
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
    gone("NET-08464", "8002R", "没有抄810R、811R或837R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08465", "810R", "没有抄8002R或811R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08466", "811R", "没有抄810R或837R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08467", "837R", "没有抄811R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08468", "A10", "没有抄A18、A30或A5。", "腾达/Tenda", "腾达官网检索"),
    miss("NET-08469", "A18", "https://detail.zol.com.cn/1281/1280484/param.shtml", "中关村参数页标题是腾达A18。网络接口是暂无数据，没有从型号猜口数。包装清单写成AC18，那一格没有写入。没有抄A10或AC18。", "腾达/Tenda"),
    gone("NET-08470", "A3", "没有抄A30或A5。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08471", "A30", "没有抄A301、A31或A3。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08472", "A301", "没有抄A30或A31。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08473", "A31", "没有抄A30或A32。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08474", "A32", "没有抄A31。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08475", "A5", "没有抄A5+或A5s。加号和s留着。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08476", "A5+", "加号留着，没有并进A5。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08477", "A5s", "s留着，没有并进A5。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08478", "A8", "没有抄A5或A10。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08481", "AC1206", "没有抄AC15、AC18或已经有规格的AC10、AC11。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08482", "AC15", "https://static.tenda.com.cn/tdeweb/download/AC15/AC15%20Datasheet.pdf",
          "1*10/100/1000Mbps WAN port；3*10/100/1000Mbps LAN ports",
          "腾达AC15数据表标题是AC15。接口是1个10/100/1000广域网和3个10/100/1000局域网。USB3.0没有写成业务口。适配器电压没有当成整机功耗。毫米没有写成U。没有抄AC10或AC11。",
          [("接口", "端口", "1*10/100/1000Mbps WAN port；3*10/100/1000Mbps LAN ports")],
          "腾达/Tenda", "Tenda", "network/tenda-ac15-datasheet.pdf"),
    exact("NET-08483", "AC18", "https://static.tenda.com.cn/tdeweb/download/AC18/AC18%20Datasheet.pdf",
          "1*10/100/1000Mbps WAN port；4*10/100/1000Mbps LAN ports",
          "腾达AC18数据表标题是AC18。接口是1个10/100/1000广域网和4个10/100/1000局域网。概述里的1个千兆广域网和4个千兆局域网与这一栏一致。USB3.0没有写成业务口。适配器电压没有当成整机功耗。没有抄AC15。",
          [("接口", "端口", "1*10/100/1000Mbps WAN port；4*10/100/1000Mbps LAN ports")],
          "腾达/Tenda", "Tenda", "network/tenda-ac18-datasheet.pdf"),
    exact("NET-08484", "AC21", "https://static.tenda.com.cn/tdeweb/download/AC21/AC21_Datasheet.pdf",
          "1*10/100/1000Mbps WAN port；3*10/100/1000Mbps LAN ports",
          "腾达AC21数据表标题是AC21。接口是1个10/100/1000广域网和3个10/100/1000局域网。标题里的AC2100是无线速率等级，不是另一款。使用说明把AC21和AC23写在一起，没有拿来改这一栏。适配器电压没有当成整机功耗。毫米没有写成U。没有抄AC23。",
          [("接口", "端口", "1*10/100/1000Mbps WAN port；3*10/100/1000Mbps LAN ports")],
          "腾达/Tenda", "Tenda", "network/tenda-ac21-datasheet.pdf"),
    gone("NET-08485", "AC23", "使用说明把AC23、AC21和AC19的口数写在一起，没有AC23单独的规格列。没有抄AC21。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08487", "AC6", "https://detail.zol.com.cn/1150/1149230/param.shtml",
          "1个10/100Mbps WAN口，3个10/100Mbps LAN口",
          "中关村参数页标题是腾达AC6。网络接口是1个10/100Mbps WAN口，3个10/100Mbps LAN口。无线速率没有写成网口。10/100没有加成10/100/1000。没有抄已经有规格的AC7或AC8。适配器电压没有当成整机功耗。",
          [("接口", "端口", "1个10/100Mbps WAN口，3个10/100Mbps LAN口")],
          "腾达/Tenda"),
    exact("NET-08490", "AC9", "https://static.tenda.com.cn/tdeweb/download/AC9/AC9_Datasheet.pdf",
          "1*10/100/1000Mbps WAN port；4*10/100/1000Mbps LAN ports",
          "腾达AC9数据表标题是AC9。接口是1个10/100/1000广域网和4个10/100/1000局域网。概述里的5个千兆口与这1加4一致。USB2.0没有写成业务口。适配器电压没有当成整机功耗。没有抄AC6。",
          [("接口", "端口", "1*10/100/1000Mbps WAN port；4*10/100/1000Mbps LAN ports")],
          "腾达/Tenda", "Tenda", "network/tenda-ac9-datasheet.pdf"),
    third("NET-08492", "AX1803", "https://detail.zol.com.cn/1366/1365802/param.shtml",
          "1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口",
          "中关村参数页标题是腾达AX1803。网络接口是1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口。无线速率没有写成网口。没有抄AX12的4个自适应广域网/局域网。适配器电压没有当成整机功耗。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口")],
          "腾达/Tenda"),
    third("NET-08493", "CH21", "https://detail.zol.com.cn/359/358061/param.shtml",
          "1-4个10/100/1000Mbps WAN口 4-1个10/100/1000Mbps LAN口",
          "中关村参数页标题是腾达CH21。网络接口是1-4个10/100/1000Mbps WAN口 4-1个10/100/1000Mbps LAN口。无线速率没有写成网口。页面把1-4个广域网和4-1个局域网写在一起，按原样写入。USB没有写成业务口。44毫米没有写成1U。没有抄CH22。适配器电压没有当成整机功耗。",
          [("接口", "端口", "1-4个10/100/1000Mbps WAN口 4-1个10/100/1000Mbps LAN口")],
          "腾达/Tenda"),
    gone("NET-08494", "CH22", "没有抄CH21。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08495", "D301", "没有从301猜口数。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08496", "E10", "没有从10猜口数。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08498", "F1200", "没有抄F1202或F1203。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08499", "F1202", "没有抄F1200或F1203。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08500", "F1203", "没有抄F1202。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08501", "F300", "https://detail.zol.com.cn/353/352427/param.shtml",
          "1个10/100Mbps WAN口 4个10/100Mbps LAN口",
          "中关村参数页标题是腾达F300。网络接口是1个10/100Mbps WAN口 4个10/100Mbps LAN口。无线速率没有写成网口。10/100没有加成。没有抄F3的1个广域网和3个局域网，也没有抄F301。适配器电压没有当成整机功耗。",
          [("接口", "端口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口")],
          "腾达/Tenda"),
    gone("NET-08502", "F301", "没有抄F300或F303。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08503", "F303", "没有抄F301或F304。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08504", "F304", "没有抄F303或F306。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08505", "F306", "没有抄F304或F318。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08506", "F318", "没有抄F306或F321。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08507", "F321", "没有抄F322或F323。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08508", "F322", "没有抄F321或F323。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08509", "F323", "没有抄F322，也没有抄F3。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08510", "F450", "没有抄F451或F456。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08511", "F451", "没有抄F450或F453。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08512", "F453", "没有抄F451或F455。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08513", "F455", "没有抄F453或F456。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08514", "F456", "https://detail.zol.com.cn/360/359582/param.shtml",
          "1个10/100/1000Mbps WAN口 1个10/100/1000Mbps LAN口 2个10/100Mbps LAN口",
          "中关村参数页标题是腾达F456。网络接口是1个10/100/1000Mbps WAN口 1个10/100/1000Mbps LAN口 2个10/100Mbps LAN口。无线速率没有写成网口。2个局域网是10/100，没有加成10/100/1000。没有抄F455。适配器电压没有当成整机功耗。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口 1个10/100/1000Mbps LAN口 2个10/100Mbps LAN口")],
          "腾达/Tenda"),
    exact("NET-08515", "F6", "https://static.tenda.com.cn/tdeweb/download/F6/F6%20Datasheet.pdf",
          "1*10/100Mbps port；3*10/100Mbps ports",
          "腾达F6数据表标题是F6。接口栏写了1个10/100口和3个10/100口，没有标明广域网或局域网，按这一栏原样写入。10/100没有加成。无线速率没有写成网口。适配器电压没有当成整机功耗。毫米没有写成U。没有抄F9。",
          [("接口", "端口", "1*10/100Mbps port；3*10/100Mbps ports")],
          "腾达/Tenda", "Tenda", "network/tenda-f6-datasheet.pdf"),
    exact("NET-08516", "F9", "https://static.tenda.com.cn/tdeweb/download/F9/F9%20Datasheet.pdf",
          "1*10/100Mbps WAN port；3*10/100Mbps LAN ports",
          "腾达F9数据表标题是F9。接口是1个10/100广域网和3个10/100局域网。10/100没有加成。无线速率没有写成网口。指示灯的3个LAN和1个WAN与接口栏一致。适配器电压没有当成整机功耗。没有抄F6。",
          [("接口", "端口", "1*10/100Mbps WAN port；3*10/100Mbps LAN ports")],
          "腾达/Tenda", "Tenda", "network/tenda-f9-datasheet.pdf"),
    gone("NET-08517", "FH1202", "没有抄FH1203或FH1205。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08518", "FH1203", "没有抄FH1202或FH1205。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08519", "FH1205", "没有抄FH1202或FH303。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08520", "FH303", "没有抄FH1205或F303。", "腾达/Tenda", "腾达官网检索"),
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
    if counts != {"完全匹配": 6, "三方": 5, "仍未找到": 39}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 11:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47134:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47134).model != "4G301":
        raise RuntimeError("47134")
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
    if unmapped(db) != 6328:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47134, True):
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
    if new_ids != list(range(47135, 47146)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47135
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
    if unmapped(db) != 6317:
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
    if detail.cell(5218, 2).value != "NET-08463" or detail.cell(START, 2).value:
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
    if pending.cell(294, 2).value != "NET-08081" or pending.max_row != 294 or third_sheet.max_row != 608 or alias.max_row != 40 or params.max_row != 8802:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8802, 2).value != "NET-08462":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5218)}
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
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(5218, 2).value != "NET-08463" or detail.cell(START, 2).value != "NET-08464" or detail.cell(5268, 2).value != "NET-08520" or detail.cell(5269, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5235, 2).value != "NET-08482" or detail.cell(5235, 5).value != "完全匹配":
        raise SystemExit("AC15")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 294 or pending.cell(294, 2).value != "NET-08081":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8813 or params.cell(8802, 2).value != "NET-08462" or params.cell(8803, 2).value != "NET-08482" or params.cell(8813, 2).value != "NET-08516":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 613 or third_sheet.cell(608, 2).value != "NET-08462" or third_sheet.cell(609, 2).value != "NET-08487" or third_sheet.cell(613, 2).value != "NET-08514" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5268"
    params.auto_filter.ref = "A1:H8813"
    pending.auto_filter.ref = "A1:F294"
    third_sheet.auto_filter.ref = "A1:H613"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 6，系列级参数 0，三方 5，仍未找到 39，待核 0，并入别名 0。口数只抄标题正好是这一款的数据表或参数页。A18接口栏是暂无数据，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 6, 0, 5, 39, 0, 0)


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

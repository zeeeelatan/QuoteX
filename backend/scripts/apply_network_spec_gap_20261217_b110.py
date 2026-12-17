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
BATCH = "网络规格补采20261217-b110"
START = 5369
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
    "network/tenda-w15e-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/W15E/W15E%20Datasheet.pdf",
}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47168))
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
    gone("NET-08634", "TEH500S", "没有抄TEH800S。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08635", "TEH800S", "没有抄TEH500S。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08637", "TEI4000+", "加号留着，没有抄TEI4000，也没有抄TEI480。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08638", "TEI480", "没有抄TEI4000或TEI480T。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08639", "TEI480T", "T留着，没有并进TEI480或TEI480T+。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08640", "TEI480T+", "加号留着，没有并进TEI480T或增强型。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08641", "TEI480T+增强型", "加号和增强型留着，没有并进TEI480T+。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08642", "TEI490T", "没有抄TEI480T或TEI490T+。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08643", "TEI490T+", "加号留着，没有并进TEI490T。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08644", "TEI602", "没有抄TEI480或TEI490T。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08645", "TWL108R", "没有抄TWL5400R或TWL54R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08646", "TWL5400A", "A留着，没有抄TWL5400R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08647", "TWL5400R", "R留着，没有抄TWL5400A或TWL5401A。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08648", "TWL5401A", "没有抄TWL5400A或TWL541R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08649", "TWL541R", "没有抄TWL5400R或TWL542R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08650", "TWL542R", "没有抄TWL542R+或TWL541R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08651", "TWL542R+", "加号留着，没有并进TWL542R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08652", "TWL543R", "没有抄TWL542R或TWL548D。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08653", "TWL548D", "D留着，没有抄TWL54A。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08654", "TWL54A", "A留着，没有抄TWL54R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08655", "TWL54R", "没有抄TWL54A或TWL54R+。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08656", "TWL54R+", "加号留着，没有并进TWL54R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08657", "W150D", "没有并进W150M。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08658", "W150M", "https://detail.zol.com.cn/235/234186/param.shtml",
          "1个10/100M自适应RJ45LAN端口",
          "中关村参数页标题是腾达W150M。网络接口是1个10/100M自适应RJ45LAN端口。10/100没有加成。无线速率没有写成网口。没有并进W150D或W150M+。适配器电压没有当成整机功耗。",
          [("接口", "端口", "1个10/100M自适应RJ45LAN端口")],
          "腾达/Tenda"),
    gone("NET-08659", "W150M+", "加号留着，没有并进W150M。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08660", "W151M", "没有抄W150M。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08661", "W15E", "https://static.tenda.com.cn/tdeweb/download/W15E/W15E%20Datasheet.pdf",
          "4*FE(1~3 WAN/ 1~3 LAN)",
          "腾达W15E数据表标题是W15E。接口是4个百兆口，广域网和局域网按1到3分配。正文说最多3个广域网、两条之间做负载均衡，和规格表一致，按规格表写入。AC1200是无线等级，没有当成另一款。无线速率没有写成网口。功耗最大9W。适配器9V没有当成整机功耗。毫米没有写成U。没有抄W20E或W30E。",
          [("接口", "端口", "4*FE(1~3 WAN/ 1~3 LAN)"), ("电源", "设备功耗", "9W")],
          "腾达/Tenda", "Tenda", "network/tenda-w15e-datasheet.pdf"),
    gone("NET-08662", "W168R", "没有抄W268R或W1800R。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08663", "W1800R", "https://detail.zol.com.cn/341/340993/param.shtml",
          "1个10/100/1000Mbps WAN口 3个10/100/1000Mbps LAN口",
          "中关村参数页标题是腾达W1800R。网络接口是1个10/100/1000Mbps WAN口 3个10/100/1000Mbps LAN口。USB没有写成业务口。无线速率没有写成网口。适配器电压没有当成整机功耗。毫米没有写成U。没有抄W168R或W268R。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口 3个10/100/1000Mbps LAN口")],
          "腾达/Tenda"),
    third("NET-08664", "W20E", "https://detail.zol.com.cn/345/344287/param.shtml",
          "1个10/100Mbps WAN口，3个10/100Mbps LAN/WAN复用接口，1个10/100Mbps LAN口",
          "中关村参数页标题是腾达W20E。网络接口是1个10/100Mbps WAN口，3个10/100Mbps LAN/WAN复用接口，1个10/100Mbps LAN口。复用口按原文写入，没有另算。10/100没有加成。USB没有写成业务口。无线速率没有写成网口。没有并进W20E+，也没有抄W15E。44毫米没有写成U。",
          [("接口", "端口", "1个10/100Mbps WAN口，3个10/100Mbps LAN/WAN复用接口，1个10/100Mbps LAN口")],
          "腾达/Tenda"),
    gone("NET-08665", "W20E+", "加号留着，没有并进W20E。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08666", "W268R", "没有抄W168R或W1800R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08667", "W3", "没有抄W30E、W3000R或W301R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08668", "W3000R", "没有抄W3002R或W301R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08669", "W3002R", "没有抄W3000R或W300A。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08670", "W300A", "没有抄W300D或W301A。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08671", "W300D", "没有抄W300A或W301R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08672", "W301A", "没有抄W301R或W300A。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08673", "W301R", "没有抄W302R或W311R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08674", "W302R", "没有抄W301R或W303R。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08675", "W303R", "https://detail.zol.com.cn/291/290372/param.shtml",
          "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "中关村参数页标题是腾达W303R。网络接口是1个10/100Mbps WAN口，4个10/100Mbps LAN口。10/100没有加成。无线速率没有写成网口。电源功率是电源输出，没有当成整机功耗。没有抄W302R或W304R。",
          [("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")],
          "腾达/Tenda"),
    third("NET-08676", "W304R", "https://detail.zol.com.cn/315/314548/param.shtml",
          "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "中关村参数页标题是腾达W304R。网络接口是1个10/100Mbps WAN口，4个10/100Mbps LAN口。10/100没有加成。无线速率没有写成网口。电源功率是电源输出，没有当成整机功耗。没有抄W303R或W306R。",
          [("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")],
          "腾达/Tenda"),
    third("NET-08677", "W306R", "https://detail.zol.com.cn/146/145687/param.shtml",
          "1个10/100Mbps WAN口 4个10/100Mbps LAN口",
          "中关村参数页标题是腾达W306R。网络接口是1个10/100Mbps WAN口 4个10/100Mbps LAN口。10/100没有加成。无线速率没有写成网口。电源功率是电源输出，没有当成整机功耗。没有抄W307R。",
          [("接口", "端口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口")],
          "腾达/Tenda"),
    third("NET-08678", "W307R", "https://detail.zol.com.cn/146/145688/param.shtml",
          "1个10/100Mbps WAN口 4个10/100Mbps LAN口",
          "中关村参数页标题是腾达W307R。网络接口是1个10/100Mbps WAN口 4个10/100Mbps LAN口。10/100没有加成。无线速率没有写成网口。电源功率是电源输出，没有当成整机功耗。没有抄W306R或W308R。",
          [("接口", "端口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口")],
          "腾达/Tenda"),
    gone("NET-08679", "W308R", "没有抄W307R或W309R。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08680", "W309R", "没有抄W308R或W30E。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08681", "W30E", "https://www.tendacn.com/api/product/specification/W30E",
          "4*GE(1~3 WAN/ 1~3 LAN)",
          "腾达官网规格页标题是W30E。接口是4个千兆口，广域网和局域网按1到3分配。官网彩页也写4个千兆口和最多3条广域网。功耗最大18W。适配器12V没有当成整机功耗。USB没有写成业务口。无线速率没有写成网口。毫米没有写成U。没有抄W15E的百兆口，也没有抄W20E。",
          [("接口", "端口", "4*GE(1~3 WAN/ 1~3 LAN)"), ("电源", "设备功耗", "18W")],
          "腾达/Tenda", "Tenda"),
    third("NET-08682", "W311R", "https://detail.zol.com.cn/180/179578/param.shtml",
          "1个10/100Mbps WAN口 4个10/100Mbps LAN口",
          "中关村参数页标题是腾达W311R。网络接口是1个10/100Mbps WAN口 4个10/100Mbps LAN口。10/100没有加成。无线速率没有写成网口。电源功率是电源输出，没有当成整机功耗。没有并进W311R+，也没有抄W316R。",
          [("接口", "端口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口")],
          "腾达/Tenda"),
    gone("NET-08683", "W311R+", "加号留着，没有并进W311R。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08684", "W316R", "https://detail.zol.com.cn/269/268043/param.shtml",
          "1个10/100Mbps WAN口 4个10/100Mbps LAN口",
          "中关村参数页标题是腾达W316R。网络接口是1个10/100Mbps WAN口 4个10/100Mbps LAN口。10/100没有加成。无线速率没有写成网口。电源功率是电源输出，没有当成整机功耗。没有抄W311R。",
          [("接口", "端口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口")],
          "腾达/Tenda"),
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
    if counts != {"完全匹配": 2, "三方": 9, "仍未找到": 39}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 13:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47167:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47167).model != "TEF1118P-16-150W":
        raise RuntimeError("47167")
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
    if unmapped(db) != 6295:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47167, True):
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
    if new_ids != list(range(47168, 47179)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47168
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
    if unmapped(db) != 6284:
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
    if detail.cell(5368, 2).value != "NET-08633" or detail.cell(START, 2).value:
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
    if pending.cell(307, 2).value != "NET-08614" or pending.max_row != 307 or third_sheet.max_row != 619 or alias.max_row != 40 or params.max_row != 8869:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8869, 2).value != "NET-08593" or third_sheet.cell(619, 2).value != "NET-08605":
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
    if detail.cell(5368, 2).value != "NET-08633" or detail.cell(START, 2).value != "NET-08634" or detail.cell(5418, 2).value != "NET-08684" or detail.cell(5419, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5395, 2).value != "NET-08661" or detail.cell(5395, 5).value != "完全匹配":
        raise SystemExit("W15E")
    if detail.cell(5415, 2).value != "NET-08681" or detail.cell(5415, 5).value != "完全匹配":
        raise SystemExit("W30E")
    if detail.cell(5392, 2).value != "NET-08658" or detail.cell(5392, 5).value != "三方":
        raise SystemExit("W150M")
    if detail.cell(5336, 2).value != "NET-08593" or detail.cell(5336, 5).value != "完全匹配":
        raise SystemExit("TEF1118")
    if detail.cell(5235, 2).value != "NET-08482" or detail.cell(5235, 5).value != "完全匹配":
        raise SystemExit("AC15")
    if pending.max_row != 307 or pending.cell(295, 2).value != "NET-08542" or pending.cell(307, 2).value != "NET-08614":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8882 or params.cell(8869, 2).value != "NET-08593" or params.cell(8870, 2).value != "NET-08658" or params.cell(8882, 2).value != "NET-08684":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 628 or third_sheet.cell(619, 2).value != "NET-08605" or third_sheet.cell(620, 2).value != "NET-08658" or third_sheet.cell(628, 2).value != "NET-08684" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5418"
    params.auto_filter.ref = "A1:H8882"
    pending.auto_filter.ref = "A1:F307"
    third_sheet.auto_filter.ref = "A1:H628"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 2，系列级参数 0，三方 9，仍未找到 39，待核 0，并入别名 0。口数只抄标题正好是这一款的数据表或参数页。加号和增强型没有并掉。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 2, 0, 9, 39, 0, 0)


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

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
BATCH = "网络规格补采20261217-b117"
START = 5719
NG = "网捷/NETGEAR"
SW = "网神/SECWORLD"
LS = "网御星云/Leadsec"
ND = "网卓/NetzDc"
WP = "威普/WeiPu"
WO = "维盟/WayOS"
QN = "侠诺/QNO"
XM = "小米/XiaoMi"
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
    + list(range(46970, 47264))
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
    "NET-09043", "NET-09045", "NET-09047", "NET-09052", "NET-09060", "NET-09064", "NET-09066",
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
    gone("NET-09067", "WAM-160", "没有打开标题正好是WAM-160的规格栏，没有抄WAM-180或WAM-1800。", WO, "维盟官网检索"),
    gone("NET-09068", "WAM-180", "没有并进WAM-160。", WO, "维盟官网检索"),
    review("NET-09069", "WAM-1800", "https://www.wayos.com/wamwangjianwangguan/3013.html",
           "维盟产品页标题是WAM-1800。广域网栏写4个100/1000M，又写支持扩到24个。正文写4个局域网，规格写1个局域网。端口切换又写3WAN/2LAN或1WAN/4LAN。同一页口数对不上，整条没有写入。44mm没有写成U。功耗没有写入。", WO),
    review("NET-09070", "WAM-8900", "https://www.wayos.com/product/qiyezuwang/xingyedingzhi/xingyezhuangong/2218.html",
           "维盟产品页标题是WAM-8900。广域网写4个，局域网写1个，端口切换又写可转换为4WAN/1LAN或1WAN/4LAN，同一栏两个口数，整条没有写入。19寸没有写成U。功耗24W没有写入。", WO),
    gone("NET-09071", "WAP-9850", "没有打开标题正好是WAP-9850的规格栏。", WO, "维盟官网检索"),
    gone("NET-09072", "WF-400GW", "没有从型号猜口数。", WO, "维盟官网检索"),
    gone("NET-09073", "WQR-925", "没有打开标题正好是WQR-925的规格栏。", WO, "维盟官网检索"),
    gone("NET-09074", "WSR-300", "没有抄WSR-340或WSR-360C。", WO, "维盟官网检索"),
    gone("NET-09075", "WSR-340", "官网新闻没有写出这一款的网口。无线速率没有写成网口。", WO, "维盟官网检索"),
    gone("NET-09076", "WSR-360C", "没有并进WSR-340。", WO, "维盟官网检索"),
    exact("NET-09078", "GQF1100", "http://www.qno.com.tw/web/products_gqf1100.asp",
          "4個千兆廣域網埠、8個千兆局域網埠、1個千兆DMZ埠",
          "侠诺产品页标题是GQF1100。页面写4个千兆广域网埠、8个千兆局域网埠、1个千兆DMZ埠，各是一栏一个数字。19寸没有写成U。双向转发率没有写成交换容量栏。没有抄GQF1150。",
          [("接口", "端口", "4個千兆廣域網埠、8個千兆局域網埠、1個千兆DMZ埠")],
          QN, "QNO"),
    gone("NET-09079", "GQF1150", "目录上的是GQF1150+，不是GQF1150，没有写入。", QN, "侠诺官网检索"),
    review("NET-09080", "QVM1000", "https://www.qno.com.tw/web/products_qvm1000.asp",
           "侠诺产品页标题是QVM1000。非VPN模式写最多8个WAN，VPN模式写最多4个WAN，规格对照又写2到8个广域网。同一页两个口数，整条没有写入。19寸没有写成U。", QN),
    exact("NET-09081", "QVM110", "http://www.qno.com.tw/web/products_qvm110.asp",
          "雙WAN連接埠",
          "侠诺产品页标题是QVM110。页面写双WAN连接埠，和两条外线一致。这一页没有写局域网口数，没有从目录补。没有抄QVM1000。",
          [("接口", "端口", "雙WAN連接埠")],
          QN, "QNO"),
    gone("NET-09082", "QVM1250", "没有抄QVM1000的口数。", QN, "侠诺官网检索"),
    gone("NET-09083", "QVM250", "对照表标题不是整串QVM250，没有写入。", QN, "侠诺官网检索"),
    gone("NET-09084", "QVM290", "没有抄QVM250。", QN, "侠诺官网检索"),
    gone("NET-09085", "QVM330", "对照表写成QVM330加别名，不是整串，没有写入。", QN, "侠诺官网检索"),
    gone("NET-09086", "QVM350", "没有抄QVM330。", QN, "侠诺官网检索"),
    gone("NET-09087", "QVM450", "没有打开标题正好是QVM450的规格栏。", QN, "侠诺官网检索"),
    gone("NET-09088", "QVM660", "对照表广域网写成2到4，不是单一口数，标题也不是整串，没有写入。", QN, "侠诺官网检索"),
    gone("NET-09089", "QVM750", "没有抄QVM660。", QN, "侠诺官网检索"),
    exact("NET-09090", "SSL001", "http://www.qno.com.tw/web/products_ssl001.asp",
          "4個千兆廣域網埠、8個千兆局域網埠、1個千兆DMZ埠",
          "侠诺产品页标题是SSL001。前文写4个千兆广域网埠、8个千兆局域网埠，后文另有一行内建一个千兆DMZ埠，三个数字都写入。SSL用户数不是网口。19寸没有写成U。没有抄SSL001+或SSL002+。",
          [("接口", "端口", "4個千兆廣域網埠、8個千兆局域網埠、1個千兆DMZ埠")],
          QN, "QNO"),
    gone("NET-09091", "SSL001+", "加号留着，没有并进SSL001。", QN, "侠诺官网检索"),
    gone("NET-09092", "SSL002+", "加号留着，没有抄SSL001或SSL002。", QN, "侠诺官网检索"),
    gone("NET-09093", "AX5", "没有并进AX6、AX6S或AX6000。", XM, "小米官网检索"),
    gone("NET-09094", "AX6", "没有并进AX5。", XM, "小米官网检索"),
    gone("NET-09095", "AX6000", "没有并进小米AX6000。", XM, "小米官网检索"),
    gone("NET-09096", "AX6S", "没有并进AX6。", XM, "小米官网检索"),
    gone("NET-09097", "电竞路由器AX5400", "打开的标题前面多了Redmi，不是整串电竞路由器AX5400，没有写入，也没有抄路由器AX5400。", XM, "小米官网检索"),
    gone("NET-09098", "路由器AX5400", "没有并进电竞路由器AX5400。", XM, "小米官网检索"),
    gone("NET-09099", "小米AX1800", "没有抄小米AX3600。", XM, "小米官网检索"),
    third("NET-09100", "小米AX3600", "https://detail.zol.com.cn/1311/1310578/param.shtml",
          "1个10/100/1000M 自适应 WAN口（Auto MDI/MDIX） 3个10/100/1000M 自适应 LAN口（Auto MDI/MDIX）",
          "中关村参数页标题是小米AX3600。网络接口是1个10/100/1000M自适应WAN口和3个10/100/1000M自适应LAN口。2976Mbps是无线速率，没有写成网口。没有并进小米AX6000或AX6000。",
          [("接口", "端口", "1个10/100/1000M 自适应 WAN口（Auto MDI/MDIX） 3个10/100/1000M 自适应 LAN口（Auto MDI/MDIX）")],
          XM),
    gone("NET-09101", "小米AX6000", "没有并进AX6000或小米AX3600。", XM, "小米官网检索"),
    gone("NET-09102", "小米AX9000", "没有抄小米AX6000。", XM, "小米官网检索"),
    gone("NET-09103", "小米CR6606", "没有打开标题正好是小米CR6606的规格栏。", XM, "小米官网检索"),
    third("NET-09104", "小米路由器AX3000", "https://detail.zol.com.cn/1383/1382322/param.shtml",
          "1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口",
          "中关村参数页标题是小米路由器AX3000。网络接口是1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口。2976Mbps是无线速率，没有写成网口。电源功率18W没有当成整机功耗。没有并进小米AX3000这个别名，也没有抄AX3000 Mesh。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口")],
          XM),
    gone("NET-09105", "HomeWiFi 三频Mesh路由器", "空格留着。没有打开标题正好是这一整串的规格栏。", XM, "小米官网检索"),
    gone("NET-09106", "小米路由器 3A", "库内空格留着。官网标题是小米路由器3A，空格对不上，没有写入，也没有抄小米路由器3。", XM, "小米官网检索"),
    gone("NET-09107", "小米路由器 3G", "库内空格留着。官网标题是小米路由器3G，空格对不上，没有写入。", XM, "小米官网检索"),
    gone("NET-09108", "小米路由器（发烧纪念版）", "全角括号留着。没有打开标题正好是这一整串的规格栏。", XM, "小米官网检索"),
    gone("NET-09112", "小米路由器3", "打开的页面标题是小米路由器，不是小米路由器3，没有写入。", XM, "小米官网检索"),
    exact("NET-09114", "小米路由器4", "https://www.mi.com/miwifi4/specs",
          "2个10/100/1000M 自适应 LAN口（Auto MDI/MDIX） 1个10/100/1000M 自适应WAN口（Auto MDI/MDIX）",
          "小米商城参数页标题是小米路由器4。整机接口是2个10/100/1000M自适应LAN口和1个10/100/1000M自适应WAN口。没有并进4A、4C或4Q。",
          [("接口", "端口", "2个10/100/1000M 自适应 LAN口（Auto MDI/MDIX） 1个10/100/1000M 自适应WAN口（Auto MDI/MDIX）")],
          XM, "小米"),
    exact("NET-09115", "小米路由器4A", "https://www.mi.com/miwifi4a/specs",
          "2个10/100M 自适应 LAN口（Auto MDI/MDIX） 1个10/100M 自适应 WAN口（Auto MDI/MDIX）",
          "小米商城参数页标题是小米路由器4A。整机接口是2个10/100M自适应LAN口和1个10/100M自适应WAN口，没有加成10/100/1000。没有抄千兆版。",
          [("接口", "端口", "2个10/100M 自适应 LAN口（Auto MDI/MDIX） 1个10/100M 自适应 WAN口（Auto MDI/MDIX）")],
          XM, "小米"),
    gone("NET-09116", "小米路由器4A千兆版", "官网标题是小米路由器4A 千兆版，多了空格，不是整串，没有写入，也没有抄小米路由器4A的百兆口。", XM, "小米官网检索"),
    gone("NET-09117", "小米路由器4C", "没有抄小米路由器4或4A。", XM, "小米官网检索"),
    gone("NET-09118", "小米路由器4Q", "没有并进小米路由器4C。", XM, "小米官网检索"),
    gone("NET-09119", "小米路由器AC2100", "没有打开标题正好是小米路由器AC2100的规格栏。", XM, "小米官网检索"),
    gone("NET-09120", "小米路由器HD（1TB）", "打开的标题是小米路由器HD/Pro，不是HD（1TB）。全角括号留着。功耗写出两个数字，没有写入。没有抄全新1TB。", XM, "小米官网检索"),
    gone("NET-09121", "小米路由器HD（2TB）", "没有并进HD（1TB）。全角括号留着。", XM, "小米官网检索"),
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
    if counts != {"完全匹配": 5, "仍未找到": 40, "待核": 3, "三方": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 7:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47263:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47263).model != "LQ-08":
        raise RuntimeError("47263")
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
    if unmapped(db) != 6199:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47263, True):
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
    if new_ids != list(range(47264, 47271)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47264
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
    if unmapped(db) != 6192:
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
    if detail.cell(5718, 2).value != "NET-09066" or detail.cell(5718, 4).value != "WAM-100W" or detail.cell(START, 2).value:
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
    if pending.cell(317, 2).value != "NET-09066" or pending.cell(310, 2).value != "NET-08855" or pending.max_row != 317 or third_sheet.max_row != 643 or alias.max_row != 40 or params.max_row != 9002:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(9002, 2).value != "NET-09063" or third_sheet.cell(643, 2).value != "NET-09063":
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
    if detail.cell(5718, 2).value != "NET-09066" or detail.cell(START, 2).value != "NET-09067" or detail.cell(5768, 2).value != "NET-09121" or detail.cell(5769, 2).value:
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
    if pending.max_row != 320 or pending.cell(317, 2).value != "NET-09066" or pending.cell(318, 2).value != "NET-09069" or pending.cell(320, 2).value != "NET-09080":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9009 or params.cell(9002, 2).value != "NET-09063" or params.cell(9003, 2).value != "NET-09078" or params.cell(9009, 2).value != "NET-09115":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or third_sheet.cell(643, 2).value != "NET-09063" or third_sheet.cell(644, 2).value != "NET-09100" or third_sheet.cell(645, 2).value != "NET-09104" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5768"
    params.auto_filter.ref = "A1:H9009"
    pending.auto_filter.ref = "A1:F320"
    third_sheet.auto_filter.ref = "A1:H645"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 5，系列级参数 0，三方 2，仍未找到 40，待核 3，并入别名 0。口数只抄标题正好是这一款的那一栏。同一页两个口数的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 5, 0, 2, 40, 3, 0)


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

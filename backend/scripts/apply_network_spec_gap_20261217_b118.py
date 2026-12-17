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
BATCH = "网络规格补采20261217-b118"
START = 5769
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
    + list(range(46970, 47271))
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
    "NET-09043", "NET-09045", "NET-09047", "NET-09052", "NET-09060", "NET-09064", "NET-09066", "NET-09069", "NET-09070", "NET-09080",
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
    gone("NET-09122", "小米路由器HD（8TB）", "规格表标题是小米路由器 HD，不是小米路由器HD（8TB）。整机功耗栏写了36W和42W两个数字，没有写入。全角括号留着。", XM, "小米官网检索"),
    gone("NET-09123", "小米路由器Mesh", "没有打开标题正好是小米路由器Mesh的规格栏。", XM, "小米官网检索"),
    gone("NET-09125", "小米路由器Pro", "规格表标题是小米路由器 Pro，多了空格，不是整串小米路由器Pro，没有写入。", XM, "小米官网检索"),
    gone("NET-09126", "小米随身WiFi", "官网标题是小米随身WiFi。只写了USB 2.0，USB不是业务口。150Mbps是无线速率，没有写成网口。没有抄U盘版。", XM, "小米官网检索"),
    review("NET-09127", "小米随身WiFi U盘版", "https://www.mi.com/miwifi8g/param",
           "小米商城参数页标题把小米随身WiFi U盘版和小米随身WiFi叠在一起。USB不是业务口，150M是无线速率。整条没有写入。没有并进小米随身WiFi。", XM),
    gone("NET-09128", "NR-3300", "没有打开标题正好是NR-3300的规格栏。", NR, "欣联官网检索"),
    gone("NET-09129", "OEO6504", "没有打开标题正好是OEO6504的规格栏。", ST, "欣诺官网检索"),
    gone("NET-09130", "NuR8115M", "没有抄NuR8141或NuR8262。", NQ, "欣向官网检索"),
    gone("NET-09131", "NuR8141", "没有抄NuR8115M。", NQ, "欣向官网检索"),
    gone("NET-09132", "NuR8262", "没有抄NuR8266M。", NQ, "欣向官网检索"),
    gone("NET-09134", "NuR8266M", "没有并进已有规格的NuR8266G+。", NQ, "欣向官网检索"),
    gone("NET-09135", "NuR8268M", "没有抄NuR8266M。", NQ, "欣向官网检索"),
    gone("NET-09138", "NuR8528G+", "加号留着，没有抄NuR8558G+。", NQ, "欣向官网检索"),
    gone("NET-09140", "NuR8558G+", "加号留着，没有抄NuR8528G+。", NQ, "欣向官网检索"),
    gone("NET-09146", "S1008B", "没有打开标题正好是S1008B的规格栏，也没有抄S1008L或已有的S1008A。", GC, "新格林耐特官网检索"),
    gone("NET-09147", "S1008L", "没有并进S1008B。", GC, "新格林耐特官网检索"),
    gone("NET-09148", "S2008AF-MM", "没有抄S2008E-B或S2008M。", GC, "新格林耐特官网检索"),
    gone("NET-09149", "S2008E-B", "没有抄S2008AF-MM。", GC, "新格林耐特官网检索"),
    gone("NET-09150", "S2008M", "没有抄S2008R。", GC, "新格林耐特官网检索"),
    gone("NET-09151", "S2008R", "没有抄S2008M。", GC, "新格林耐特官网检索"),
    gone("NET-09152", "S2016AF-SM", "没有抄S2016A-PS或S2016B。", GC, "新格林耐特官网检索"),
    gone("NET-09153", "S2016A-PS", "没有抄S2016AF-SM。", GC, "新格林耐特官网检索"),
    gone("NET-09154", "S2016B", "没有抄S2016E。", GC, "新格林耐特官网检索"),
    gone("NET-09155", "S2016E", "没有抄S2016B或S2016EF-SM。", GC, "新格林耐特官网检索"),
    gone("NET-09156", "S2016EF-SM", "没有抄S2016E。", GC, "新格林耐特官网检索"),
    gone("NET-09157", "S2600-8T", "没有从型号里的8猜口数。", GC, "新格林耐特官网检索"),
    gone("NET-09158", "S2926B", "没有抄S2926-DC或S2926S。", GC, "新格林耐特官网检索"),
    gone("NET-09159", "S2926-DC", "没有并进S2926B。", GC, "新格林耐特官网检索"),
    gone("NET-09160", "S2926S", "没有抄S2926B。", GC, "新格林耐特官网检索"),
    gone("NET-09161", "S3526", "没有抄S2926S。", GC, "新格林耐特官网检索"),
    gone("NET-09162", "USR20-20", "没有打开标题正好是USR20-20的规格栏。", GC, "新格林耐特官网检索"),
    gone("NET-09168", "AC1000", "没有抄AM8000。", H3, "新华三官网检索"),
    gone("NET-09169", "AM8000", "没有抄AC1000。", H3, "新华三官网检索"),
    gone("NET-09170", "Aolynk CB201A", "没有并进Aolynk CB201E或Aolynk CB203。", H3, "新华三官网检索"),
    gone("NET-09171", "Aolynk CB201E", "没有抄Aolynk CB201A。", H3, "新华三官网检索"),
    gone("NET-09172", "Aolynk CB203", "没有并进Aolynk CB203A。", H3, "新华三官网检索"),
    gone("NET-09173", "Aolynk CB203A", "没有抄Aolynk CB203。", H3, "新华三官网检索"),
    gone("NET-09184", "Aolynk S1008AV", "没有抄已有的S1008A，也没有抄S1008B。", H3, "新华三官网检索"),
    gone("NET-09185", "Aolynk S1500E", "没有抄Aolynk S1505L。", H3, "新华三官网检索"),
    gone("NET-09186", "Aolynk S1505L", "没有抄Aolynk S1500E。", H3, "新华三官网检索"),
    gone("NET-09192", "AR18-63-1", "没有打开标题正好是AR18-63-1的规格栏。", H3, "新华三官网检索"),
    gone("NET-09193", "AR46-20", "停售公告没有写出这一款的口数，没有抄AR46-40或AR46-80。", H3, "新华三官网检索"),
    gone("NET-09194", "AR46-40", "没有抄AR46-20。", H3, "新华三官网检索"),
    gone("NET-09195", "AR46-80", "没有抄AR46-40。", H3, "新华三官网检索"),
    gone("NET-09203", "CR16018", "没有抄CR18000-16，也没有把插槽写成固定口。", H3, "新华三官网检索"),
    gone("NET-09212", "CR18000-16", "没有抄CR16018。", H3, "新华三官网检索"),
    gone("NET-09219", "DR1000", "没有抄DR2000。", H3, "新华三官网检索"),
    gone("NET-09220", "DR2000", "没有抄DR1000。", H3, "新华三官网检索"),
    exact("NET-09221", "E126", "http://www.h3c.com/cn/d_200802/334263_30005_0.htm",
          "24个10/100Base-TX自适应端口",
          "新华三快速入门规格表型号列是E126。固定端口是24个10/100Base-TX自适应端口。扩展槽和Console不是业务口。整机最大功耗满负荷20W。42mm没有写成U。安装手册同一列也是这24个口和20W。没有抄E126A，也没有并进E126[E126A]。",
          [("接口", "端口", "24个10/100Base-TX自适应端口"), ("功耗", "设备功耗", "整机最大功耗（满负荷）20W")],
          H3, "H3C"),
    gone("NET-09222", "E126[E126A]", "手册按列分开写E126和E126A，标题不是E126[E126A]，方括号留着，没有写入。", H3, "新华三官网检索"),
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
    if counts != {"完全匹配": 1, "仍未找到": 48, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 2:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47270:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47270).model != "小米路由器4A":
        raise RuntimeError("47270")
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
    if unmapped(db) != 6192:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47270, True):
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
    if new_ids != list(range(47271, 47272)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47271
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
    if unmapped(db) != 6191:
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
    if detail.cell(5768, 2).value != "NET-09121" or detail.cell(5768, 4).value != "小米路由器HD（2TB）" or detail.cell(START, 2).value:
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
    if pending.cell(320, 2).value != "NET-09080" or pending.cell(317, 2).value != "NET-09066" or pending.max_row != 320 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9009:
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
    if detail.cell(5768, 2).value != "NET-09121" or detail.cell(5769, 2).value != "NET-09122" or detail.cell(5817, 2).value != "NET-09221" or detail.cell(5818, 2).value != "NET-09222" or detail.cell(5819, 2).value:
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
    if pending.max_row != 321 or pending.cell(320, 2).value != "NET-09080" or pending.cell(321, 2).value != "NET-09127":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9011 or params.cell(9009, 2).value != "NET-09115" or params.cell(9010, 2).value != "NET-09221" or params.cell(9011, 2).value != "NET-09221":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or third_sheet.cell(643, 2).value != "NET-09063" or third_sheet.cell(644, 2).value != "NET-09100" or third_sheet.cell(645, 2).value != "NET-09104" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5818"
    params.auto_filter.ref = "A1:H9011"
    pending.auto_filter.ref = "A1:F321"
    third_sheet.auto_filter.ref = "A1:H645"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 48，待核 1，并入别名 0。口数只抄标题正好是这一款的那一栏。同一页两个口数的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 1, 0, 0, 48, 1, 0)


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

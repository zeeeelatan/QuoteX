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
BATCH = "网络规格补采20261217-b97"
START = 4719
SANG = "深信服/SANGFOR"
IPCOM = "深圳和为顺网络技术/IP-COM"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47024))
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
    "NET-06459", "NET-06511", "NET-06549", "NET-06569",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
P_SJJ = "http://download.sangfor.com.cn/Uploads/File/ssl/SSL%E5%AE%89%E5%85%A8%E7%BD%91%E5%85%B3_%E4%BA%A7%E5%93%81%E5%BD%A9%E9%A1%B5-SJJ1823.pdf"
P_F1024 = "https://down.ip-com.com.cn/cn/F1024/F1024_Datasheet.pdf"
P_F1024_RU = "https://global.ip-com.com.cn/ru/product/specification/F1024.html"
P_F1026F = "https://www.ip-com.com.cn/product/F1026F.html"
PDF_SJJ = "network/sangfor-ssl-sjj1823-brochure.pdf"
PDF_F1024 = "network/ipcom-f1024-datasheet.pdf"
PDFS = {
    PDF_SJJ: P_SJJ,
    PDF_F1024: P_F1024,
}
SJJ_PORT = "4个千兆电口，8个千兆SFP光口，2个万兆SFP+光口"
SJJ_SUMMARY = "4个千兆电口，8个千兆SFP光口，2个万兆SFP+光口；SSL吞吐量3Gbps；SSL新建SM2 4500TPS，RSA2048 5000TPS；SSL并发连接数1050000；内存32G；机箱高度2U"
SJJ_BASIS = (
    "深信服 SSL 安全网关彩页设备型号这一列标题是 SJJ1823。"
    "这一列写了4个千兆电口，8个千兆SFP光口，2个万兆SFP+光口，SSL吞吐量3Gbps，SSL新建SM2 4500TPS，RSA2048 5000TPS，SSL并发连接数1050000，内存32G，高度2U。"
    "没有并进 AD 或 WOC。扩展槽不是固定口。2U只写进规格正文，机架高度栏仍空。"
)
SJJ_FIELDS = [
    ("接口", "端口", SJJ_PORT),
    ("性能", "吞吐", "SSL吞吐量3Gbps"),
    ("性能", "SSL新建", "SM2 4500TPS，RSA2048 5000TPS"),
    ("性能", "SSL并发连接数", "1050000"),
    ("硬件", "内存", "32G"),
    ("外观", "机箱高度", "2U"),
]


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, pdf, brand, site):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄设备型号正好是这一款的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def miss(standard_id, model, url, basis, brand):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis, brand, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": pdf,
    }


def gone(standard_id, model, basis, brand=SANG):
    return miss(standard_id, model, zol(model), basis, brand)


def ipcom_closed(standard_id, model, extra):
    url = f"https://global.ip-com.com.cn/ru/product/{model}.html"
    basis = (
        f"IP-COM 官网这个地址没有打开 {model} 的规格正文。没有抄 F1016 的1U、3.2Gbps和16个10/100Base-TX，也没有抄 F1024。"
        f"{extra}没有从型号里的数字猜口数。"
    )
    return miss(standard_id, model, url, basis, IPCOM)


AD_NOTE = "深信服应用交付白皮书和已打开的彩页没有标题正好是这一款的吞吐列。没有抄 AD-1000 各后缀，也没有抄 SG-6000-AX500 的4个千兆电口。没有从型号里的数字猜吞吐。扩展槽不是固定口。"
WOC_NOTE = "深信服 WOC 白皮书和彩页没有标题正好是这一款的口数或吞吐列。没有互抄，也没有并进 WOC-1000 各后缀。没有从型号里的数字猜吞吐或口数。扩展槽不是固定口。"

ROWS = [
    gone("NET-06632", "AD-8200", AD_NOTE + "没有抄 AD-8500、AD-9000、AD-H6500、AD-H8300。" + MISS),
    gone("NET-06633", "AD-8500", AD_NOTE + "没有抄 AD-8200。" + MISS),
    gone("NET-06634", "AD-9000", AD_NOTE + "没有抄 AD-8200。" + MISS),
    gone("NET-06635", "AD-H6500", AD_NOTE + "H没有去掉，没有并进不带 H 的型号。" + MISS),
    gone("NET-06636", "AD-H8300", AD_NOTE + "H没有去掉，没有抄 AD-H6500。" + MISS),
    gone("NET-06637", "ADN-450", "深信服官网没有标题正好是 ADN-450 的端口列。没有并进 AD 系列。没有从450猜吞吐。扩展槽不是固定口。" + MISS),
    exact("NET-06638", "SJJ1823", P_SJJ, SJJ_SUMMARY, SJJ_BASIS, SJJ_FIELDS, PDF_SJJ, SANG, "深信服"),
    gone("NET-06639", "WOC-1000-A400", WOC_NOTE + "没有抄别的 WOC-1000 后缀。" + MISS),
    gone("NET-06640", "WOC-1000-B1150", WOC_NOTE + "没有抄 WOC-1000-B1200-MH 或 WOC-1000-B1200-OS。" + MISS),
    gone("NET-06641", "WOC-1000-B1200-MH", WOC_NOTE + "MH没有去掉，没有抄 WOC-1000-B1200-OS。" + MISS),
    gone("NET-06642", "WOC-1000-B1200-OS", WOC_NOTE + "OS没有去掉，没有抄 WOC-1000-B1200-MH。" + MISS),
    gone("NET-06643", "WOC-1000-B1300", WOC_NOTE + "没有抄 WOC-1000-B1200-MH。" + MISS),
    gone("NET-06644", "WOC-1000-B300", WOC_NOTE + "没有抄 WOC-1000-B1300。" + MISS),
    gone("NET-06645", "WOC-1000-C400", WOC_NOTE + MISS),
    gone("NET-06646", "WOC-1000-D400", WOC_NOTE + "没有抄 WOC-1000-C400。" + MISS),
    gone("NET-06647", "WOC-1000-E400", WOC_NOTE + MISS),
    gone("NET-06648", "WOC-1000-F600", WOC_NOTE + MISS),
    gone("NET-06649", "WOC-1000-G600", WOC_NOTE + MISS),
    gone("NET-06650", "WOC-1000-H620", WOC_NOTE + MISS),
    gone("NET-06651", "WOC-1000-I640", WOC_NOTE + MISS),
    gone("NET-06652", "WOC-1000-J640", WOC_NOTE + "没有抄 WOC-1000-I640。" + MISS),
    gone("NET-06653", "WOC-1000-K440", WOC_NOTE + MISS),
    gone("NET-06654", "WOC-1000-L440", WOC_NOTE + "没有抄 WOC-1000-K440。" + MISS),
    gone("NET-06655", "WOC-1000-M440", WOC_NOTE + MISS),
    gone("NET-06656", "WOC-1000-N404", WOC_NOTE + MISS),
    gone("NET-06657", "WOC-1050", WOC_NOTE + "没有连字符后缀，没有并进 WOC-1000。" + MISS),
    gone("NET-06658", "WOC-1150", WOC_NOTE + "没有抄 WOC-1050。" + MISS),
    gone("NET-06659", "WOC-2080", WOC_NOTE + MISS),
    gone("NET-06660", "WOC-2150", WOC_NOTE + "没有抄 WOC-2080。" + MISS),
    gone("NET-06661", "WOC-2180", WOC_NOTE + "没有抄 WOC-2150。" + MISS),
    gone("NET-06662", "WOC-3080", WOC_NOTE + MISS),
    gone("NET-06663", "WOC-3180", WOC_NOTE + "没有抄 WOC-3080。" + MISS),
    gone("NET-06664", "WOC-4050", WOC_NOTE + MISS),
    gone("NET-06665", "WOC-550", WOC_NOTE + "WOC-550 不是 WOC-6050。" + MISS),
    gone("NET-06666", "WOC-6050", WOC_NOTE + "没有并进 WOC-550。" + MISS),
    gone("NET-06667", "WOC-6250", WOC_NOTE + "没有抄 WOC-6050。" + MISS),
    gone("NET-06668", "WOC-7050", WOC_NOTE + MISS),
    gone("NET-06669", "WOC-7150", WOC_NOTE + "没有抄 WOC-7050。" + MISS),
    gone("NET-06670", "WOC-8050", WOC_NOTE + MISS),
    gone("NET-06671", "WOC-8150", WOC_NOTE + "没有抄 WOC-8050。" + MISS),
    gone("NET-06672", "WOC-8250", WOC_NOTE + "没有抄 WOC-8150。" + MISS),
    gone("NET-06673", "WOC-9250", WOC_NOTE + "没有抄 WOC-8250。" + MISS),
    review(
        "NET-06675", "F1024", P_F1024,
        "IP-COM 中文彩页标题是 F1024，概述写24个10/100Mbps自适应端口，特性写4K MAC地址表和标准1U，规格表整机功耗写6W，交换容量写4.8Gbps。"
        "同一官网俄文规格页标题也是 F1024，写24个FE RJ45口、背板4.8Gbps、MAC 8K、整机功耗最大5.2W。"
        "两份文档的 MAC 和功耗对不上，整条待核，没有留下24个口、4.8Gbps或1U。44毫米没有单独写成1U。没有抄 F1016。机架高度栏仍空。"
        f"俄文规格页是 {P_F1024_RU}。",
        IPCOM, PDF_F1024,
    ),
    miss(
        "NET-06676", "F1026G", P_F1026F,
        "IP-COM 官网打开的相近页面型号是 F1026F，不是 F1026G。G没有去掉。没有抄 F1026F 的24个10/100Mbps、2个10/100/1000Mbps和复用千兆SFP，也没有抄它的1U。"
        "没有抄 F1016 的1U、3.2Gbps和16个10/100Base-TX，也没有抄 F1024。没有从型号里的数字猜口数。" + MISS,
        IPCOM,
    ),
    ipcom_closed("NET-06677", "F1048", "没有抄 F1024。"),
    ipcom_closed("NET-06678", "F1108", "没有抄 F1116。"),
    ipcom_closed("NET-06679", "F1116", "没有抄 F1108，也没有抄 F1016。"),
    ipcom_closed("NET-06680", "F1208", "没有抄 F1216。"),
    ipcom_closed("NET-06681", "F1216", "没有抄 F1208。"),
    ipcom_closed("NET-06682", "F1224", "没有抄 F1024。"),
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
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 1, "仍未找到": 48, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 6:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if written != {"NET-06638"}:
        raise RuntimeError(written)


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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47023:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47023).model != "SG-6000-AX500":
        raise RuntimeError("47023")
    if db.get(DeviceSpecProduct, 47022).model != "RG-WS5708":
        raise RuntimeError("47022")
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
    if unmapped(db) != 6439:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47023, True):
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
    if new_ids != [47024]:
        raise RuntimeError(new_ids)
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units is not None or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != 47024 or item.spec_summary != row["summary"]:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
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
    if unmapped(db) != 6438:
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
    if detail.cell(4718, 2).value != "NET-06631" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(4674, 2).value != "NET-06569" or detail.cell(4674, 5).value != "待核":
        raise SystemExit("A22")
    if detail.cell(4678, 2).value != "NET-06583" or detail.cell(4678, 5).value != "完全匹配":
        raise SystemExit("AX500")
    if pending.cell(277, 2).value != "NET-06569" or pending.max_row != 277 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8610:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(8610, 2).value != "NET-06583":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4718)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf") if written else None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(4718, 2).value != "NET-06631" or detail.cell(START, 2).value != "NET-06632" or detail.cell(4768, 2).value != "NET-06682" or detail.cell(4769, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(4725, 2).value != "NET-06638" or detail.cell(4725, 5).value != "完全匹配" or detail.cell(4725, 10).value != 6:
        raise SystemExit("SJJ")
    if detail.cell(4761, 2).value != "NET-06675" or detail.cell(4761, 5).value != "待核":
        raise SystemExit("F1024")
    if pending.max_row != 278 or pending.cell(277, 2).value != "NET-06569" or pending.cell(278, 2).value != "NET-06675":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8616 or params.cell(8610, 2).value != "NET-06583" or params.cell(8611, 2).value != "NET-06638" or params.cell(8616, 2).value != "NET-06638":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("third alias")
    detail.auto_filter.ref = "A1:P4768"
    params.auto_filter.ref = "A1:H8616"
    pending.auto_filter.ref = "A1:F278"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 48，待核 1，并入别名 0。SJJ1823 只抄了设备型号正好是这一列的口数、吞吐和 2U。F1024 两份文档数字对不上，整条待核。")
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

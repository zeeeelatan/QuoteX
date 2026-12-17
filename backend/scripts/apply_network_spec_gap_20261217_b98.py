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
BATCH = "网络规格补采20261217-b98"
START = 4769
SANG = "深信服/SANGFOR"
IPCOM = "深圳和为顺网络技术/IP-COM"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47025))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
IPCOM = "深圳和为顺网络技术/IP-COM"
SENAO = "神脑国际/SENAO"
P_G2124T = "https://down.ip-com.com.cn/cn/G2124T/G2124T_Datasheet.pdf"
P_F1226P = "https://www.ip-com.com.cn/product/specification/F1226P-24-410W.html"
P_G1024F = "https://www.ip-com.com.cn/product/g1024f.html"
P_W65 = "https://down.ip-com.com.cn/cn/W65AP/W65AP_Datasheet.pdf"
PDF_G2124T = "network/ipcom-g2124t-datasheet.pdf"
PDFS = {PDF_G2124T: P_G2124T}
PORT = "24个10/100/1000Base-T以太网端口，23、24口复用千兆SFP"
SUMMARY = "24个10/100/1000Base-T以太网端口，23、24口复用千兆SFP；交换容量48Gbps；整机功耗小于21W；机箱高度1U"
BASIS = (
    "IP-COM 彩页标题是 G2124T。规格表固定端口是24个10/100/1000Base-T以太网端口，端口特性写23、24复用千兆SFP口。"
    "复用没有另算成额外固定口。交换容量这一格是48Gbps，整机功耗小于21W。页面写了标准1U，只写进规格正文。"
    "44毫米没有单独当成机架高度。输入电压没有当成整机功耗。汇聚上联到2Gbps没有写成交换容量。"
    "没有抄不带 T 的 G2124，也没有抄 F1024。T没有去掉。机架高度栏仍空。"
)
FIELDS = [
    ("接口", "端口", PORT),
    ("性能", "交换容量", "48Gbps"),
    ("电源", "设备功耗", "小于21W"),
    ("外观", "机箱高度", "1U"),
]


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, pdf, brand, site):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def miss(standard_id, model, url, basis, brand):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis, brand):
    return miss(standard_id, model, zol(model), basis, brand)


def ip_closed(standard_id, model, extra):
    url = f"https://global.ip-com.com.cn/product/specification/{quote(model)}.html"
    basis = (
        f"IP-COM 官网这个地址没有打开 {model} 的规格正文。没有互抄，T、P、F、G 和加号没有去掉。"
        f"没有抄 F1016 的1U、3.2Gbps和16个10/100Base-TX，也没有抄 F1024。没有从型号里的数字猜口数。{extra}"
        "无线速率、dBm和适配器电压没有写成网口或整机功耗。"
    )
    return miss(standard_id, model, url, basis, IPCOM)


def senao(standard_id, model, extra):
    basis = (
        f"SENAO 和 EnGenius 官网没有标题正好是 {model} 的端口列。去掉连字符、空格或 Plus 的型号没有并进来。"
        f"没有抄对比表，也没有从型号里的数字猜口数。{extra}"
        "无线速率、dBm和适配器电压没有写成网口或整机功耗。" + MISS
    )
    return gone(standard_id, model, basis, SENAO)


ROWS = [
    miss("NET-06683", "F1226G", P_F1226P,
         "IP-COM 官网打开的规格页型号是 F1226P-24-410W，不是 F1226G。G没有去掉。没有抄24个10/100、2个千兆电口、复用SFP和370W。44毫米没有写成1U。没有抄 F1016 和 F1024。" + MISS, IPCOM),
    miss("NET-06684", "G1024", P_G1024F,
         "IP-COM 官网打开的是 G1024F，不是 G1024。另有 G1024G，也不是这一款。F和G没有去掉。没有抄那些24个千兆口、48Gbps和1U，也没有抄 F1024。" + MISS, IPCOM),
    ip_closed("NET-06685", "G1024T", "没有抄 G1024，也没有抄 G2124T。"),
    ip_closed("NET-06686", "G1210P", "P没有去掉。PoE没有从别的型号抄。"),
    ip_closed("NET-06687", "G1216T", "T没有去掉。"),
    ip_closed("NET-06688", "G1224T", "T没有去掉，没有抄 G1216T。"),
    ip_closed("NET-06689", "G2124", "没有抄 G2124T 的24个千兆口、48Gbps、小于21W和1U。T没有补上。"),
    exact("NET-06690", "G2124T", P_G2124T, SUMMARY, BASIS, FIELDS, PDF_G2124T, IPCOM, "IP-COM"),
    ip_closed("NET-06691", "G2224", "没有抄 G2124T。"),
    ip_closed("NET-06692", "G3024", "没有抄 G2124T。"),
    ip_closed("NET-06693", "G3124F", "F没有去掉，没有抄 G1024F。"),
    ip_closed("NET-06694", "W340G", "没有抄 W340G+，加号没有补上。没有抄 W40AP。"),
    ip_closed("NET-06695", "W340G+", "加号留着，没有抄 W340G，也没有抄 W40AP。"),
    ip_closed("NET-06697", "W45AP", "没有抄 W65AP，也没有抄 W40AP。"),
    ip_closed("NET-06698", "W541G+", "加号留着。没有抄 W340G+，也没有抄 W40AP。"),
    ip_closed("NET-06699", "W641R", "没有抄 W841R 或 W941R。"),
    miss("NET-06700", "W65AP", P_W65,
         "IP-COM 官网 W65AP 彩页下下来了，正文没有抽出文字。没有改用三方，也没有从型号猜口数。没有抄 W45AP 或 W40AP。无线速率和适配器电压没有写成网口或整机功耗。", IPCOM),
    ip_closed("NET-06701", "W841R", "没有抄 W641R 或 W941R。"),
    ip_closed("NET-06702", "W941R", "没有抄 W841R。"),
    senao("NET-06703", "EAP-150", "没有抄 EAP-300，也没有抄 EAP-350。"),
    senao("NET-06705", "EAP-3150", "没有抄 EAP-150。"),
    senao("NET-06706", "EAP-350", "没有抄 EAP-300，连字符没有去掉。"),
    senao("NET-06707", "EAP-3660", "没有抄 EAP-3660 Plus。"),
    senao("NET-06708", "EAP-3660 Plus", "Plus 前面的空格留着，没有并进 EAP-3660。"),
    senao("NET-06709", "EAP-600", "没有抄 EAP-350。"),
    senao("NET-06710", "EAP-6300", "没有抄 EAP-6600。"),
    senao("NET-06711", "EAP-6600", "没有抄 EAP-6300。"),
    senao("NET-06712", "EAP-9550", "没有抄 EAP-9600。"),
    senao("NET-06713", "EAP-9600", "没有抄 EAP-9550。"),
    senao("NET-06714", "ECB-150", "没有抄 ECB-300 或 ECB-350。"),
    senao("NET-06715", "ECB-300", "没有抄 ECB-350。"),
    senao("NET-06717", "ECB-3500", "没有抄 ECB-350，也没有抄 ECB-300。"),
    senao("NET-06718", "ECB-600", "没有抄 ECB-300。"),
    senao("NET-06719", "ENH200", "没有抄 ENH500 或 ENH210。"),
    senao("NET-06720", "ENH210", "没有抄 ENH200 或 ENH500。"),
    senao("NET-06722", "ENH700EXT", "EXT没有去掉，没有抄 ENH500。"),
    senao("NET-06723", "ENS200", "没有抄 ENS202 或 ENS500。"),
    senao("NET-06726", "ENS5800", "没有抄 ENS500 或 ENS600。"),
    senao("NET-06727", "ENS600", "没有抄 ENS500 或 ENS620EXT（Wave2）。"),
    senao("NET-06729", "EOA-7530", "没有抄 EOC-1650。"),
    senao("NET-06730", "EOC-1650", "没有抄 EOA-7530。"),
    senao("NET-06731", "EOC-2611P", "P没有去掉。"),
    senao("NET-06732", "EOC-5510", "没有抄 EOC-5611P。"),
    senao("NET-06733", "EOC-5611P", "P没有去掉，没有并进 EOC-5510。"),
    senao("NET-06734", "EOR-7550", "没有抄 EOA-7530。"),
    senao("NET-06736", "EWS320AP", "没有抄 EWS310AP。"),
    senao("NET-06737", "EWS610AP", "没有抄 EWS310AP 或 EWS620AP。"),
    senao("NET-06738", "EWS620AP", "没有抄 EWS610AP。"),
    senao("NET-06739", "M2000", "没有抄 M36。"),
    senao("NET-06740", "M36", "没有抄 M2000。"),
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
    if counts != {"完全匹配": 1, "仍未找到": 49}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 4:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if written != {"NET-06690"}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47024:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47024).model != "SJJ1823":
        raise RuntimeError("47024")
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
    if unmapped(db) != 6438:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47024, True):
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
    if new_ids != [47025]:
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
            if item.spec_product_id != 47025 or item.spec_summary != row["summary"]:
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
    if unmapped(db) != 6437:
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
    if detail.cell(4768, 2).value != "NET-06682" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(4674, 2).value != "NET-06569" or detail.cell(4674, 5).value != "待核":
        raise SystemExit("A22")
    if detail.cell(4678, 2).value != "NET-06583" or detail.cell(4678, 5).value != "完全匹配":
        raise SystemExit("AX500")
    if pending.cell(278, 2).value != "NET-06675" or pending.max_row != 278 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8616:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(8616, 2).value != "NET-06638":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4768)}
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
    if detail.cell(4768, 2).value != "NET-06682" or detail.cell(START, 2).value != "NET-06683" or detail.cell(4818, 2).value != "NET-06740" or detail.cell(4819, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(4776, 2).value != "NET-06690" or detail.cell(4776, 5).value != "完全匹配" or detail.cell(4776, 10).value != 4:
        raise SystemExit("G2124T")
    if detail.cell(4761, 5).value != "待核" or detail.cell(4725, 5).value != "完全匹配":
        raise SystemExit("已有行")
    if pending.max_row != 278 or pending.cell(278, 2).value != "NET-06675":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8620 or params.cell(8616, 2).value != "NET-06638" or params.cell(8617, 2).value != "NET-06690" or params.cell(8620, 2).value != "NET-06690":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("third alias")
    detail.auto_filter.ref = "A1:P4818"
    params.auto_filter.ref = "A1:H8620"
    pending.auto_filter.ref = "A1:F278"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 49，待核 0，并入别名 0。G2124T 只抄了彩页标题正好是这一款的口数、交换容量、功耗和 1U。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 1, 0, 0, 49, 0, 0)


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

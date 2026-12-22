"""追加 NET-13152 到 NET-13201 这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261218-b158"
START = 7769
BRAND = "中科光电/SCOPTO"
SITE = "https://www.scopto.com/"
PHONE = "https://www.scopto.com/product/255"
HDMI = "https://www.scopto.com/product-850.html"
MISS = "中关村打开的标题带厂商品牌前缀，不是库内整串，没有采用。京东标题也不是库内整串。太平洋检索没有打开这一款的参数页。"

GAPS = [
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791,
]
KEEP = {
    47770: ("T4000", (("机箱高度", "approximately 21.4 U"),)),
    47780: ("T1600", (("机箱高度", "approximately 21.4 U"),)),
    47781: ("ZXWE C510", (("机箱高度", "1U"),)),
    47782: ("S10600X-12-G", (("机箱高度", "18RU"),)),
    47783: ("S6600X-26C-SI", (("端口", "24个1/2.5/10GE SFP Plus端口"),)),
    47784: ("7750 SR-7", (("机箱高度", "8RU"),)),
    47785: ("MX5-T-AC", (("机箱高度", "approximately 2 U"),)),
    47786: ("RC953E-GESTM1", (("端口", "1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)"),)),
    47787: ("NPort 5650-8-DT-T", (("端口", "2个10/100BaseT(X) Ports，8个RS-232/422/485串口"),)),
    47789: ("CE3000-32F-EI", (("端口", "24个100/1000Base-X SFP口，4个SFP+口"),)),
    47790: ("S5048F-ON", (("端口", "forty-eight 25GbE SFP28 ports and six ports of 100GbE"), ("机箱高度", "1RU"))),
    47792: ("YTP04", (("端口", "4个E1接口、1个公务话机接口、1个RS232异步数据接口"), ("功耗", "≤ 10W"))),
}
HELD_MODELS = (
    "MX10", "MX2008", "MX480", "QFX5700", "NC5200C",
    "R9900-06-S", "R9900-08", "R9900-16",
    "S12600-04-G", "S12600-08-G", "S12600-16-G",
    "SIC-3100", "SI-DAS-M1200", "UNIS S7800XP-48X8C-G",
    "NAC-6380", "NAC-6600",
    "HJ-A2010C", "HJ-A2010E", "HJ-A2020C", "HJ-A2030", "HJ-A2040", "HJ-A2060",
    "HJ-AF120", "HJ-GAN111", "HJ-GAN116", "HJ-GAN117", "HJ-GAN202", "HJ-GAN226",
    "HJ-GAN-DVI04", "HJ-GAN-HDMI04", "HJ-GAN-SDI04", "HJ-iAN220", "YTD-30",
)
SKIP = {
    "NET-13111": (44919, None),
    "NET-13135": (43367, None),
    "NET-13136": (43389, None),
    "NET-13137": (43368, None),
    "NET-13138": (43338, None),
    "NET-13139": (43299, None),
    "NET-13140": (43382, 1),
    "NET-13141": (43396, None),
    "NET-13142": (43397, None),
    "NET-13143": (43409, None),
    "NET-13144": (43408, None),
    "NET-13145": (43406, None),
    "NET-13146": (43404, None),
    "NET-13147": (43361, 1),
    "NET-13148": (43402, None),
    "NET-13149": (43395, None),
    "NET-13150": (43392, None),
    "NET-13151": (43391, None),
}
MODELS = [
    ("NET-13152", "PCMS-ZK-1000-128P （FC接口）", PHONE, "型号里FC前面有空格，没有改。没有并进128P1E。官网写的是PCMS-ZK-1000-128P，不是库内整串。"),
    ("NET-13153", "PCMS-ZK-1000-128P1E（FC接口）", PHONE, "没有并进128P。官网写的是PCMS-ZK-1000-128P1E，不是库内整串。"),
    ("NET-13154", "PCMS-ZK-1000-16P（FC接口）", PHONE, "FC接口没有并进SC接口。没有并进16P1E。官网写的是PCMS-ZK-1000-16P，不是库内整串。"),
    ("NET-13155", "PCMS-ZK-1000-16P（SC接口）", PHONE, "SC接口没有并进FC接口。没有并进16P1E。"),
    ("NET-13156", "PCMS-ZK-1000-16P1E（FC接口）", PHONE, "没有并进16P。FC接口没有并进SC接口。官网写的是PCMS-ZK-1000-16P1E，不是库内整串。"),
    ("NET-13157", "PCMS-ZK-1000-16P1E（SC接口）", PHONE, "没有并进16P。SC接口没有并进FC接口。"),
    ("NET-13158", "PCMS-ZK-1000-1P（FC接口）", PHONE, "FC接口没有并进SC接口。没有并进1P1E。官网写的是PCMS-ZK-1000-1P，不是库内整串。"),
    ("NET-13159", "PCMS-ZK-1000-1P（SC接口）", PHONE, "SC接口没有并进FC接口。没有并进1P1E。"),
    ("NET-13160", "PCMS-ZK-1000-1P1E（FC接口）", PHONE, "没有并进1P。FC接口没有并进SC接口。官网写的是PCMS-ZK-1000-1P1E，不是库内整串。"),
    ("NET-13161", "PCMS-ZK-1000-1P1E（SC接口）", PHONE, "没有并进1P。SC接口没有并进FC接口。"),
    ("NET-13162", "PCMS-ZK-1000-2P（FC接口）", PHONE, "FC接口没有并进SC接口。没有并进2P1E。官网写的是PCMS-ZK-1000-2P，不是库内整串。"),
    ("NET-13163", "PCMS-ZK-1000-2P（SC接口）", PHONE, "SC接口没有并进FC接口。没有并进2P1E。"),
    ("NET-13164", "PCMS-ZK-1000-2P1E（FC接口）", PHONE, "没有并进2P。FC接口没有并进SC接口。官网写的是PCMS-ZK-1000-2P1E，不是库内整串。"),
    ("NET-13165", "PCMS-ZK-1000-2P1E（SC接口）", PHONE, "没有并进2P。SC接口没有并进FC接口。"),
    ("NET-13166", "PCMS-ZK-1000-32P（SC接口）", PHONE, "SC接口没有并进FC接口。没有并进32P1E或32PF。"),
    ("NET-13167", "PCMS-ZK-1000-32P1E （SC接口）", PHONE, "括号前有空格，没有改。没有并进32P或FC接口。"),
    ("NET-13168", "PCMS-ZK-1000-32P1E（ FC接口）", PHONE, "括号里FC前面有空格，没有改。没有并进SC接口。官网写的是PCMS-ZK-1000-32P1E，不是库内整串。"),
    ("NET-13169", "PCMS-ZK-1000-32PF（C接口）", PHONE, "没有并进32P或FC接口。"),
    ("NET-13170", "PCMS-ZK-1000-4P（FC接口）", PHONE, "FC接口没有并进SC接口。没有并进4P1E。官网写的是PCMS-ZK-1000-4P，不是库内整串。"),
    ("NET-13171", "PCMS-ZK-1000-4P（SC接口）", PHONE, "SC接口没有并进FC接口。没有并进4P1E。"),
    ("NET-13172", "PCMS-ZK-1000-4P1E（FC接口）", PHONE, "没有并进4P。FC接口没有并进SC接口。官网写的是PCMS-ZK-1000-4P1E，不是库内整串。"),
    ("NET-13173", "PCMS-ZK-1000-4P1E（SC接口）", PHONE, "没有并进4P。SC接口没有并进FC接口。"),
    ("NET-13174", "PCMS-ZK-1000-64P （SC接口）", PHONE, "括号前有空格，没有改。SC接口没有并进FC接口。没有并进64P1E。"),
    ("NET-13175", "PCMS-ZK-1000-64P（FC接口）", PHONE, "FC接口没有并进SC接口。没有并进64P1E。官网写的是PCMS-ZK-1000-64P，不是库内整串。"),
    ("NET-13176", "PCMS-ZK-1000-64P1E（ FC接口）", PHONE, "括号里FC前面有空格，没有改。没有并进SC接口。官网写的是PCMS-ZK-1000-64P1E，不是库内整串。"),
    ("NET-13177", "PCMS-ZK-1000-64P1E（SC接口）", PHONE, "没有并进64P。SC接口没有并进FC接口。"),
    ("NET-13178", "PCMS-ZK-1000-8P（FC接口）", PHONE, "FC接口没有并进SC接口。没有并进8P1E。官网写的是PCMS-ZK-1000-8P，不是库内整串。"),
    ("NET-13179", "PCMS-ZK-1000-8P（SC接口）", PHONE, "SC接口没有并进FC接口。没有并进8P1E。"),
    ("NET-13180", "PCMS-ZK-1000-8P1E（FC接口）", PHONE, "没有并进8P。FC接口没有并进SC接口。官网写的是PCMS-ZK-1000-8P1E，不是库内整串。"),
    ("NET-13181", "PCMS-ZK-1000-8P1E（SC接口）", PHONE, "没有并进8P。SC接口没有并进FC接口。"),
    ("NET-13182", "ZK-16E1", SITE, "没有并进ZK-16E1-4FE、ZK-16E1-4GE或带（GL)的型号。京东打开的是ZK-16E1-20KM，不是库内整串。"),
    ("NET-13183", "ZK-16E1-2GE4FE（GL)", SITE, "没有并进ZK-16E1或不带（GL)的型号。半角括号没有改成全角。"),
    ("NET-13184", "ZK-16E1-4FE", SITE, "没有并进ZK-16E1-4FE（GL)或ZK-16E1。"),
    ("NET-13185", "ZK-16E1-4FE（GL)", SITE, "没有并进ZK-16E1-4FE。半角括号没有改成全角。"),
    ("NET-13186", "ZK-16E1-4GE", SITE, "没有并进ZK-16E1-4GE（GL)或ZK-16E1-4GE4FE。"),
    ("NET-13187", "ZK-16E1-4GE（GL)", SITE, "没有并进ZK-16E1-4GE。半角括号没有改成全角。"),
    ("NET-13188", "ZK-16E1-4GE4FE", SITE, "没有并进ZK-16E1-4GE或ZK-16E1-4FE。"),
    ("NET-13189", "ZK-16E1-8FE（GL)", SITE, "没有并进ZK-16E1-4FE（GL)。半角括号没有改成全角。"),
    ("NET-13190", "ZK-2P1E", PHONE, "没有并进PCMS-ZK-1000-2P1E。官网写的是PCMS-ZK-1000-2P1E，不是库内整串。京东打开的是ZK-2P1E-20KM/FC，不是库内整串。"),
    ("NET-13191", "ZK-32E1", SITE, "没有并进ZK-32E1-4GE（GL)或ZK-32E1-8FE（GL)。京东打开的是ZK-32E1-20KM，不是库内整串。"),
    ("NET-13192", "ZK-32E1-4GE（GL)", SITE, "没有并进ZK-32E1。半角括号没有改成全角。"),
    ("NET-13193", "ZK-32E1-8FE（GL)", SITE, "没有并进ZK-32E1。半角括号没有改成全角。"),
    ("NET-13194", "ZK-4E1", SITE, "没有并进ZK-4E1-4FE、ZK-4E1-4GE4FE或带（GL)的型号。京东打开的是ZK-4E1-20KM，不是库内整串。"),
    ("NET-13195", "ZK-4E1-2GE4FE（GL)", SITE, "没有并进ZK-4E1或不带（GL)的型号。半角括号没有改成全角。"),
    ("NET-13196", "ZK-4E1-4FE", SITE, "没有并进ZK-4E1-4FE（GL)或ZK-4E1。"),
    ("NET-13197", "ZK-4E1-4FE（GL)", SITE, "没有并进ZK-4E1-4FE。半角括号没有改成全角。"),
    ("NET-13198", "ZK-4E1-4GE（GL)", SITE, "没有并进ZK-4E1-4GE4FE。半角括号没有改成全角。"),
    ("NET-13199", "ZK-4E1-4GE4FE", SITE, "没有并进ZK-4E1-4GE（GL)或ZK-4E1-4FE。"),
    ("NET-13200", "ZK-4E1-8FE（GL)", SITE, "没有并进ZK-4E1-4FE（GL)。半角括号没有改成全角。"),
    ("NET-13201", "ZK-4K-H30", HDMI, "官网产品页标题是4K超高清非压缩 30Hz LC接口，不是库内整串。正文提到ZK-4K-H30，但标题、规格表和订货行都不是正好这一串。京东打开的是ZK-4K-H30-LC，不是库内整串。"),
]


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": BRAND, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


ROWS = [
    miss(
        standard_id, model, url,
        f"中科光电官网这次没有打开标题正好是{model}的规格页。{extra}" + MISS,
    )
    for standard_id, model, url, extra in MODELS
]
ORDER = [f"NET-{n}" for n in range(13152, 13202)]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
        if row["model"] != dict((a, b) for a, b, *_ in MODELS)[row["standard_id"]]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"仍未找到": 50}:
        raise RuntimeError(counts)
    if [row["standard_id"] for row in ROWS] != ORDER:
        raise RuntimeError("order")
    if [row["model"] for row in ROWS] != [item[1] for item in MODELS]:
        raise RuntimeError("models")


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


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def rack_eq(actual, expected) -> bool:
    if expected is None:
        return actual is None
    return actual is not None and float(actual) == float(expected)


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47792:
        raise RuntimeError("spec id")
    for spec_id, (model, fields) in KEEP.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in list(range(47764, 47788)) + [47789, 47790, 47792]:
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5684:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47792, True):
        raise RuntimeError("sequence")
    frozen = {
        spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id))
        for spec_id in list(range(47764, 47788)) + [47789, 47790, 47792]
    }
    for model in HELD_MODELS:
        rows = db.query(NetworkDevice).filter(NetworkDevice.model == model, NetworkDevice.is_archived.isnot(True)).all()
        if any(item.spec_product_id for item in rows):
            raise RuntimeError(model)
    skip_before = {}
    for standard_id, (spec_id, rack) in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or not rack_eq(item.rack_units, rack):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
        skip_before[standard_id] = device_snapshot(item)
    ytp04 = one(db, "NET-13133")
    if ytp04.spec_product_id != 47792 or ytp04.rack_units is not None:
        raise RuntimeError("YTP04")
    mapped_in_window = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-13135' AND standard_id <= 'NET-13201' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    rack_before = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    written_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-18",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        written_ids.append(row["standard_id"])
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
    if new_ids:
        raise RuntimeError(new_ids)
    written = set(written_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != rack_before:
        raise RuntimeError("racks")
    for spec_id, snapshot in frozen.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5684:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47792, True):
        raise RuntimeError("sequence")
    if db.get(DeviceSpecProduct, 47793) is not None:
        raise RuntimeError(47793)
    after_mapped = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-13135' AND standard_id <= 'NET-13201' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    if after_mapped != mapped_in_window:
        raise RuntimeError("skip changed")
    for standard_id, snapshot in skip_before.items():
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def last_filled(ws) -> int:
    row = ws.max_row
    while row > 1 and not ws.cell(row, 2).value:
        row -= 1
    return row


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(7768, 2).value != "NET-13134" or detail.cell(7768, 4).value != "YTRGB-1V1S" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 604 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9906:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9906, 2).value != "NET-13133" or pending.cell(604, 2).value != "NET-13131":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7767, 7768)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    param_row = last_filled(params)
    pending_row = last_filled(pending)
    third_row = last_filled(third_sheet)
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
                param_row += 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row += 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row += 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(7768, 2).value != "NET-13134" or detail.cell(7769, 2).value != "NET-13152" or detail.cell(7818, 2).value != "NET-13201" or detail.cell(7819, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 604 or pending.cell(604, 2).value != "NET-13131":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9906 or params.cell(9905, 2).value != "NET-13133":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7818"
    params.auto_filter.ref = "A1:H9906"
    pending.auto_filter.ref = "A1:F604"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 50，待核 0，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 0, 50, 0, 0)


def main() -> None:
    check_lists()
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("specs", new_ids)


if __name__ == "__main__":
    main()

"""追加 NET-13483 到 NET-13532 这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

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
BATCH = "网络规格补采20261218-b162"
START = 7969
MISS = (
    "国威赛纳官网检索没有打开这一串。gwtx.com.cn 和 hb-voice.com 写的是国威系列名或最大容量，不是库内整串。"
    "中关村标题带厂商品牌前缀，也没有库内括号或空格，不是库内整串，没有采用。"
    "对比页不能用。京东标题带品牌前缀和营销后缀，不是库内整串。太平洋没有打开标题正好是库内整串的参数页。"
)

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
    47793: ("CloudEngine 12804S", (("机箱高度", "8U"),)),
    47794: ("CloudEngine 12808S", (("机箱高度", "16U"),)),
    47795: ("CloudEngine 12804", (("机箱高度", "11U"),)),
    47796: ("CloudEngine 12808", (("机箱高度", "17U"),)),
    47797: ("CloudEngine 12816", (("机箱高度", "36U"),)),
    47798: ("DS-3E3552-H", (("端口", "48个10/100/1000Base-T自适应以太网端口，4个千兆SFP口"), ("功耗", "AC MIX：18W MAX：44W"), ("机箱高度", "1U"))),
    47799: ("DS-3E2752P-H", (("端口", "48个10/100/1000Base-T以太网端口（POE+），4个10G/1G BASE-X SFP+万兆光口"), ("功耗", "≤467W"), ("机箱高度", "1U"), ("整机最大供电功率", "370W"))),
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
    "CE8860-4C-EI", "CE8861-4C-EI", "CE8868-4C-EI", "SW-5010",
)
MODELS = [
    ("NET-13483", "国威赛纳/CESLLER", "GW2000-1(16外线 32分机)", "https://cesller.com.cn/?s=GW2000", "半角括号和16外线后面的空格没有改。没有并进其他GW2000-1容量，也没有并进上一批的GW2000-1(16外线 16分机)或GW2000-1(16外线 24分机)。中关村标题是国威GW2000-1-16外线 32分机，没有括号，也带了品牌前缀。"),
    ("NET-13484", "国威赛纳/CESLLER", "GW2000-1(16外线 40分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13485", "国威赛纳/CESLLER", "GW2000-1(16外线 48分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13486", "国威赛纳/CESLLER", "GW2000-1(16外线 56分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13487", "国威赛纳/CESLLER", "GW2000-1(16外线 64分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13488", "国威赛纳/CESLLER", "GW2000-1(16外线 72分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13489", "国威赛纳/CESLLER", "GW2000-1(16外线 80分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13490", "国威赛纳/CESLLER", "GW2000-1(16外线 88分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13491", "国威赛纳/CESLLER", "GW2000-1(16外线 96分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13492", "国威赛纳/CESLLER", "GW2000-1(16外线 104分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13493", "国威赛纳/CESLLER", "GW2000-1(16外线 112分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13494", "国威赛纳/CESLLER", "GW2000-1(16外线 120分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13495", "国威赛纳/CESLLER", "GW2000-1(16外线 128分机)", "https://cesller.com.cn/?s=GW2000", "没有并进其他GW2000-1容量。"),
    ("NET-13496", "国威赛纳/CESLLER", "GW2000-2 (8外线 16分机)", "https://cesller.com.cn/?s=GW2000-2", "半角括号、括号前空格和8外线后面的空格没有改。没有并进GW2000-1，也没有并进其他GW2000-2容量。中关村标题是国威GW2000-2-8外线 16分机，没有括号，也带了品牌前缀。"),
    ("NET-13497", "国威赛纳/CESLLER", "GW2000-2 (8外线 32分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13498", "国威赛纳/CESLLER", "GW2000-2 (8外线 48分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13499", "国威赛纳/CESLLER", "GW2000-2 (8外线 64分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13500", "国威赛纳/CESLLER", "GW2000-2 (8外线 80分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13501", "国威赛纳/CESLLER", "GW2000-2 (8外线 96分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13502", "国威赛纳/CESLLER", "GW2000-2 (8外线 112分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13503", "国威赛纳/CESLLER", "GW2000-2 (8外线 128分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13504", "国威赛纳/CESLLER", "GW2000-2 (8外线 144分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13505", "国威赛纳/CESLLER", "GW2000-2 (8外线 160分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13506", "国威赛纳/CESLLER", "GW2000-2 (8外线 176分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13507", "国威赛纳/CESLLER", "GW2000-2 (8外线 192分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13508", "国威赛纳/CESLLER", "GW2000-2 (8外线 208分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13509", "国威赛纳/CESLLER", "GW2000-2 (8外线 224分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13510", "国威赛纳/CESLLER", "GW2000-2 (8外线 240分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13511", "国威赛纳/CESLLER", "GW2000-2 (8外线 256分机)", "https://cesller.com.cn/?s=GW2000-2", "没有并进其他GW2000-2容量。"),
    ("NET-13512", "国威赛纳/CESLLER", "GW2000-2 (32外线32分机)", "https://cesller.com.cn/?s=GW2000-2", "32外线和32分机之间没有空格，没有补空格，也没有和带空格的写法互并。没有并进8外线各款。"),
    ("NET-13513", "国威赛纳/CESLLER", "GW2000-2 (32外线48分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13514", "国威赛纳/CESLLER", "GW2000-2 (32外线64分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13515", "国威赛纳/CESLLER", "GW2000-2 (32外线80分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13516", "国威赛纳/CESLLER", "GW2000-2 (32外线96分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13517", "国威赛纳/CESLLER", "GW2000-2 (32外线112分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13518", "国威赛纳/CESLLER", "GW2000-2 (32外线128分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13519", "国威赛纳/CESLLER", "GW2000-2 (32外线144分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13520", "国威赛纳/CESLLER", "GW2000-2 (32外线160分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13521", "国威赛纳/CESLLER", "GW2000-2 (32外线176分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13522", "国威赛纳/CESLLER", "GW2000-2 (32外线192分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13523", "国威赛纳/CESLLER", "GW2000-2 (32外线208分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13524", "国威赛纳/CESLLER", "GW2000-2 (32外线224分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13525", "国威赛纳/CESLLER", "GW2000-2 (32外线240分机)", "https://cesller.com.cn/?s=GW2000-2", "没有补空格。没有并进其他GW2000-2容量。"),
    ("NET-13526", "国威赛纳/CESLLER", "HB300 HB300-96FXS（96出）", "https://cesller.com.cn/?s=HB300", "库内整串没有改成HB300-96FXS。全角括号没有改。中关村标题是国威HB300 HB300-96FXS（96出），带了品牌前缀。"),
    ("NET-13527", "国威赛纳/CESLLER", "HB1910", "https://cesller.com.cn/?s=HB1910", "中关村标题是国威HB1910，带了品牌前缀。对比页不能用。"),
    ("NET-13528", "国威赛纳/CESLLER", "HB1930 8进16出+200IP分机", "https://cesller.com.cn/?s=HB1930", "加号没有改。没有并进HB1930 8进32出+200IP分机。中关村标题是国威HB1930 8进16出+200IP分机，带了品牌前缀。"),
    ("NET-13529", "国威赛纳/CESLLER", "HB1930 8进32出+200IP分机", "https://cesller.com.cn/?s=HB1930", "没有并进HB1930 8进16出+200IP分机。中关村标题是国威HB1930 8进32出+200IP分机，带了品牌前缀。"),
    ("NET-13530", "国威赛纳/CESLLER", "HB1960 16进32出+300IP分机", "https://cesller.com.cn/?s=HB1960", "没有并进HB1960 16进48出+300IP分机。中关村标题是国威HB1960 16进32出+300IP分机，带了品牌前缀。"),
    ("NET-13531", "国威赛纳/CESLLER", "HB1960 16进48出+300IP分机", "https://cesller.com.cn/?s=HB1960", "没有并进HB1960 16进32出+300IP分机。"),
    ("NET-13532", "国威赛纳/CESLLER", "HB8000", "https://cesller.com.cn/?s=HB8000", "hb-voice.com 标题是国威HB8000数字IP程控交换机-4096模拟+1024IP，不是库内整串。中关村没有打开标题正好是HB8000的参数页。"),
]
ORDER = [item[0] for item in MODELS]
EXPECTED_MODELS = {item[0]: item[2] for item in MODELS}
EXPECTED_BRANDS = {item[0]: item[1] for item in MODELS}
FROZEN_IDS = list(range(47764, 47788)) + [47789, 47790, 47792, 47793, 47794, 47795, 47796, 47797, 47798, 47799]


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": f"这次没有打开标题、规格表或订货行正好是{model}的规格。{basis}" + MISS,
        "fields": [], "pdf": None,
    }


ROWS = [miss(standard_id, model, brand, url, extra) for standard_id, brand, model, url, extra in MODELS]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
        if row["model"] != EXPECTED_MODELS[row["standard_id"]] or row["brand"] != EXPECTED_BRANDS[row["standard_id"]]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"仍未找到": 50}:
        raise RuntimeError(counts)
    if [row["standard_id"] for row in ROWS] != ORDER:
        raise RuntimeError("order")
    if [row["model"] for row in ROWS] != [EXPECTED_MODELS[sid] for sid in ORDER]:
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


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47799:
        raise RuntimeError("spec id")
    for spec_id, (model, fields) in KEEP.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in FROZEN_IDS:
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5677:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47799, True):
        raise RuntimeError("sequence")
    frozen = {
        spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id))
        for spec_id in FROZEN_IDS
    }
    for model in HELD_MODELS:
        rows = db.query(NetworkDevice).filter(NetworkDevice.model == model, NetworkDevice.is_archived.isnot(True)).all()
        if any(item.spec_product_id for item in rows):
            raise RuntimeError(model)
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
    if unmapped(db) != 5677:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47799, True):
        raise RuntimeError("sequence")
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
    if detail.cell(7968, 2).value != "NET-13482" or detail.cell(7968, 4).value != "GW2000-1(16外线 24分机)" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 608 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9918:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9918, 2).value != "NET-13384" or pending.cell(608, 2).value != "NET-13387":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7967, 7968)}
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
    if detail.cell(7968, 2).value != "NET-13482" or detail.cell(7969, 2).value != "NET-13483" or detail.cell(8018, 2).value != "NET-13532" or detail.cell(8019, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 608 or pending.cell(608, 2).value != "NET-13387":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9918 or params.cell(9918, 2).value != "NET-13384":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P8018"
    params.auto_filter.ref = "A1:H9918"
    pending.auto_filter.ref = "A1:F608"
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

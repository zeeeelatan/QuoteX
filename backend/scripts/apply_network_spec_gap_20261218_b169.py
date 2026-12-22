"""追加最后 1 条 NET-14037。窗口里已有规格的跳过不改。已写入的规格、空号和待核行不改。"""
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
START = 8319

GAPS = [
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791, 47805,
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
    47800: ("RG-NBR6215-E", (("端口", "电口：8个，支持10/100/1000M自适应快速以太网电口；SFP+/SFP口：1个，默认为SFP+口；SFP口：1个"), ("功耗", "小于25W"))),
    47801: ("N1524", (("端口", "24x RJ45 10/100/1000Mb auto-sensing ports, 4x SFP+ ports"), ("功耗", "30.2W"), ("机箱高度", "1RU"))),
    47802: ("N1124T-ON", (("端口", "24x 10/100/1000Mbps half/full duplex RJ45 ports, 4x SFP/SFP+ 1/10GbE ports"), ("功耗", "19.3W"), ("机箱高度", "1 RU"))),
    47803: ("N1148T-ON", (("端口", "48x 10/100/1000Mbps half/full duplex RJ45 ports, 4x SFP+ 10GbE ports"), ("功耗", "30.18W"), ("机箱高度", "1 RU"))),
    47804: ("1830 PSS-16", (("机箱高度", "8RU"),)),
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
    "HB1910", "HB8000",
    "IPPBX9000-S500", "IPPBX9000-S600", "KYKX9900D", "IMS9000",
    "IP PBX3000", "IP PBX6000", "IP PBX8000",
    "JSY2000-06", "KTJ126", "SOC5000-15", "SOC5000-30", "SOC5000-80",
    "SOT600-IAD-M", "SOT600-IAD-S",
    "SPC9900", "E550", "XS1550U-10P-PWR", "NAP-3560-P",
)
SKIP = {
    "NET-13695": (44924, None),
    "NET-14034": (38708, 1),
    "NET-14035": (40012, 1),
    "NET-14036": (43160, None),
}
EMPTY_RACK_SPECS = (47790, 47792, 47798, 47799, 47800, 47801, 47802, 47803, 47804)
FROZEN_IDS = [spec_id for spec_id in range(47764, 47805) if spec_id not in {47788, 47791}]
ROWS = [{
    "standard_id": "NET-14037",
    "model": "RS6300-24X-LI-15X",
    "brand": "信锐/SUNDRAY",
    "disposition": "待核",
    "url": "https://download.sundray.com.cn/upload/data/rs6300_24x_li_15x.pdf",
    "basis": (
        "没有并进RS6300-26Q-EEI-24X，也没有并进RS6300-26Q-EI-24X，也没有并进aRS6300-24X-LI-15X。"
        "官网彩页规格表型号正好是RS6300-24X-LI-15X，固定端口写成15 个万兆 SFP+光口，8 个千兆电口，1 个千兆 SFP 光口，整机最大功耗写成≤40w。"
        "安装手册同一型号固定端口写成8 个千兆电口、1 个 SFP 千兆光口、15 个 SFP+千兆/万兆光口，整机最大功耗写成40W。"
        "两份官网文档同一栏口数速率和功耗对不上，小于号和没有小于号的功耗也对不上，整条待核。"
        "没有只按其中一份写入，也没有只删掉对不上的那一栏再写入。"
        "单个电源60w是电源额定功率，没有写成整机功耗。Console、Manage和USB不是固定口。"
        "尺寸只写了毫米，没有写U或RU，没有补机箱高度。空的rack_units没有补。"
    ),
    "fields": [],
    "pdf": None,
}]


def check_lists() -> None:
    if len(ROWS) != 1 or ROWS[0]["standard_id"] != "NET-14037" or ROWS[0]["disposition"] != "待核" or ROWS[0]["fields"]:
        raise RuntimeError(ROWS)
    if ROWS[0]["model"] != "RS6300-24X-LI-15X" or ROWS[0]["brand"] != "信锐/SUNDRAY":
        raise RuntimeError(ROWS[0])
    if "NET-14037" in SKIP:
        raise RuntimeError("skip")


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


def apply(db: Session) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47804:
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
    if unmapped(db) != 5672:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47804, True):
        raise RuntimeError("sequence")
    frozen = {
        spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id))
        for spec_id in FROZEN_IDS
    }
    skip_before = {}
    for standard_id, (spec_id, rack) in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or not rack_eq(item.rack_units, rack):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
        skip_before[standard_id] = device_snapshot(item)
    empty_rack_before = {}
    for spec_id in EMPTY_RACK_SPECS:
        rows = db.query(NetworkDevice).filter(NetworkDevice.spec_product_id == spec_id).all()
        if not rows or any(item.rack_units is not None for item in rows):
            raise RuntimeError((spec_id, [(item.standard_id, item.rack_units) for item in rows]))
        for item in rows:
            empty_rack_before[item.standard_id] = device_snapshot(item)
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
    for standard_id, snapshot in before.items():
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
    if unmapped(db) != 5672:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47804, True):
        raise RuntimeError("sequence")
    if db.query(DeviceSpecProduct.id).filter(DeviceSpecProduct.id >= 47805).first() is not None:
        raise RuntimeError("new spec")
    for standard_id, snapshot in skip_before.items():
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for standard_id, snapshot in empty_rack_before.items():
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    db.commit()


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
    if detail.cell(8318, 2).value != "NET-14033" or detail.cell(8318, 4).value != "6300M-24SR5-CL6-PoE" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 628 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9930:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9930, 2).value != "NET-14003" or pending.cell(628, 2).value != "NET-13994":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (8317, 8318)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    pending_row = last_filled(pending)
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf"), 0, None, row["basis"],
            None, None, None, row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        pending_row += 1
        for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
            _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(8318, 2).value != "NET-14033" or detail.cell(8319, 2).value != "NET-14037" or detail.cell(8320, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 629 or pending.cell(629, 2).value != "NET-14037":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9930 or last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("params")
    detail.auto_filter.ref = "A1:P8319"
    params.auto_filter.ref = "A1:H9930"
    pending.auto_filter.ref = "A1:F629"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 1 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 0，待核 1，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。窗口里已有规格的跳过没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 0, 0, 1, 0)


def main() -> None:
    check_lists()
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("specs", [])


if __name__ == "__main__":
    main()

"""WTU410H 产品页和安装指导的功耗、尺寸、口速率对不上，整条改回待核。规格号 47565 留空。"""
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
OLD_SUMMARY_LINE = "这 50 条：完全匹配 3，系列级参数 0，三方 2，仍未找到 31，待核 14，并入别名 0。"
NEW_SUMMARY_LINE = "这 50 条：完全匹配 2，系列级参数 0，三方 2，仍未找到 31，待核 15，并入别名 0。"
KEEP = (
    tuple(range(47481, 47487)) + (47488, 47489, 47490)
    + tuple(range(47491, 47508)) + tuple(range(47509, 47516))
    + tuple(range(47516, 47533))
    + tuple(range(47533, 47539)) + tuple(range(47540, 47557))
    + (47558,) + tuple(range(47560, 47563))
    + (47563, 47564, 47566, 47567, 47355)
)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559)
HELD = (
    "NET-11102", "NET-11144", "NET-11147",
    "NET-11171", "NET-11175", "NET-11176", "NET-11177", "NET-11178", "NET-11179",
    "NET-11180", "NET-11181", "NET-11184", "NET-11194", "NET-11195", "NET-11196",
    "NET-11197", "NET-11227",
)
SKIP = {
    "NET-11188": 44888, "NET-11191": 43959, "NET-11192": 42442, "NET-11193": 43961,
    "NET-11198": 42511, "NET-11199": 43960, "NET-11200": 42468, "NET-11201": 42469,
    "NET-11205": 44739, "NET-11206": 44740, "NET-11208": 42367, "NET-11209": 42368,
    "NET-11210": 44741, "NET-11212": 42369, "NET-11213": 42370, "NET-11214": 42371,
    "NET-11220": 42372, "NET-11221": 42373, "NET-11222": 44742, "NET-11223": 42357,
    "NET-11224": 42358, "NET-11225": 44743, "NET-11226": 42359, "NET-11235": 42348,
    "NET-11236": 42340, "NET-11237": 42341, "NET-11238": 42342, "NET-11239": 42343,
}
SKIP_RACK = {
    "NET-11220": 1.0, "NET-11223": 1.0, "NET-11224": 1.0, "NET-11226": 1.0,
    "NET-11237": 2.0, "NET-11238": 2.0, "NET-11239": 2.0,
}
STANDARD_ID = "NET-11172"
MODEL = "WTU410H"
SPEC_ID = 47565
URL = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/Scenario_based/Final/WTU/WTU410H/"
INSTALL = "https://www.h3c.com/cn/d_201912/1249476_30005_0.htm"
APPENDIX = "https://www.h3c.com/cn/d_201912/1249477_30005_0.htm"
OLD_SUMMARY = "正面2个10/100Mbps和电话接口，背面1个10/100Mbps上行口和电话透传，功耗<5W"
OLD_PORT = "正面：2个10/100Mbps 自协商以太网口，1个电话接口；背面：1个上行口（10/100Mbps 自协商以太网口），1个电话透传接口"
OLD_POWER = "功耗<5W"
BASIS = (
    "产品页规格列正好是WTU410H，功耗写<5W，尺寸写86mm×86mm×40mm。"
    "彩页同一型号固定端口和功耗<5W与产品页一致。"
    "安装指导正文标题正好是H3C WTU410H无线终结单元 安装指导-6W103，规格行正好是WTU410H，功耗写2~5W，外形尺寸写84mm x 84mm x 42mm。"
    "附录写2个100M以太网接口，产品页写的是10/100Mbps。"
    "两份官网文档同一栏功耗和尺寸对不上，口速率也对不上，整条待核，没有只删掉功耗再写入口数。"
    f"安装指导地址是{INSTALL}，附录地址是{APPENDIX}。"
)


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


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def apply(db: Session) -> None:
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47567, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5902:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47567:
        raise RuntimeError("max")
    product = db.get(DeviceSpecProduct, SPEC_ID)
    if product is None or product.model != MODEL:
        raise RuntimeError(SPEC_ID)
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).order_by(DeviceSpecField.sort_order).all()
    if [(item.id, item.field_name, item.field_value) for item in fields] != [
        (514246, "端口", OLD_PORT),
        (514247, "设备功耗", OLD_POWER),
    ]:
        raise RuntimeError([(item.id, item.field_value) for item in fields])
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.model != MODEL or item.manufacturer != "新华三/H3C" or item.spec_product_id != SPEC_ID:
        raise RuntimeError(STANDARD_ID)
    if item.spec_summary != OLD_SUMMARY or item.rack_units is not None or item.template_id != "T-WL-AP-STD":
        raise RuntimeError("device columns")
    if item.spec_match_method != "官网文档/型号精确匹配" or item.source_level != "A" or item.source_url != URL or item.alias:
        raise RuntimeError("source")
    price = item.original_price
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    if kept[47562][0] != "WBR204g" or kept[47563][0] != "WBR604g" or kept[47564][0] != "WDR814g":
        raise RuntimeError("neighbors")
    if kept[47566][0] != "WX3010E" or kept[47567][0] != "WX3024E":
        raise RuntimeError("neighbors")
    racks = {
        row.model: row.rack_units
        for row in db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == "新华三/H3C",
            NetworkDevice.model.in_(("SR8802-X-S", "SR8816-X", "S10516X")),
        )
    }
    if racks != {"SR8802-X-S": 4.0, "SR8816-X": 38.0, "S10516X": None}:
        raise RuntimeError(racks)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, spec_id in SKIP.items():
        skip = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if skip.spec_product_id != spec_id or skip.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError(standard_id)
    dump_database()
    for field in fields:
        db.delete(field)
    db.delete(product)
    item.spec_product_id = None
    item.spec_summary = None
    item.spec_match_method = None
    item.source_level = None
    item.source_url = None
    item.evidence_file = None
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if db.get(DeviceSpecProduct, SPEC_ID) is not None or fields_of(db, SPEC_ID):
        raise RuntimeError(SPEC_ID)
    if item.spec_product_id or item.spec_summary or item.rack_units is not None or item.original_price != price or item.template_id != "T-WL-AP-STD":
        raise RuntimeError("cleared")
    if item.model != MODEL or item.manufacturer != "新华三/H3C" or item.alias:
        raise RuntimeError("name")
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS + (SPEC_ID,):
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD + (STANDARD_ID,):
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, spec_id in SKIP.items():
        skip = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if skip.spec_product_id != spec_id or skip.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError(standard_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47567, True):
        raise RuntimeError("sequence moved")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47567:
        raise RuntimeError("max moved")
    if unmapped(db) != 5903:
        raise RuntimeError(unmapped(db))
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"], wb["汇总"],
    )
    hits = [index for index in range(2, 7069) if detail.cell(index, 2).value == STANDARD_ID]
    if hits != [7028]:
        raise SystemExit(hits)
    if detail.cell(7028, 4).value != MODEL or detail.cell(7028, 5).value != "完全匹配":
        raise SystemExit(STANDARD_ID)
    if detail.cell(7028, 11).value != OLD_SUMMARY or detail.cell(7028, 8).value != URL:
        raise SystemExit("明细内容")
    if params.cell(9604, 2).value != STANDARD_ID or params.cell(9605, 2).value != STANDARD_ID:
        raise SystemExit("参数行")
    if detail.cell(7027, 2).value != "NET-11171" or detail.cell(7029, 2).value != "NET-11173":
        raise SystemExit("相邻行")
    if params.cell(9603, 2).value != "NET-11168" or params.cell(9606, 2).value != "NET-11207":
        raise SystemExit("参数边界")
    if pending.cell(441, 2).value != "NET-11227" or pending.cell(442, 2).value:
        raise SystemExit("待核边界")
    if third_sheet.cell(673, 2).value != "NET-11168" or alias.max_row != 40:
        raise SystemExit("附表")
    if summary.cell(366, 1).value is None or not str(summary.cell(366, 1).value).startswith(OLD_SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {index: [detail.cell(index, col).value for col in range(1, 17)] for index in (7027, 7029, 7068)}
    _put(detail, 7028, 5, "待核")
    _put(detail, 7028, 10, 0)
    _put(detail, 7028, 11, None)
    _put(detail, 7028, 12, BASIS)
    _put(detail, 7028, 13, None)
    _put(detail, 7028, 14, None)
    _put(detail, 7028, 15, None)
    _put(detail, 7028, 16, BASIS)
    params.delete_rows(9604, 2)
    for col, value in enumerate(["网络", STANDARD_ID, "新华三/H3C", MODEL, URL, BASIS], 1):
        _put(pending, 442, col, value)
    for index, old in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(index)
    if detail.cell(7028, 5).value != "待核" or detail.cell(7028, 11).value or detail.cell(7028, 12).value != BASIS:
        raise SystemExit("改后明细")
    if [detail.cell(index, 2).value for index in range(2, 7069)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if any(params.cell(index, 2).value == STANDARD_ID for index in range(9600, 9612)):
        raise SystemExit("参数还在")
    if params.cell(9603, 2).value != "NET-11168" or params.cell(9604, 2).value != "NET-11207":
        raise SystemExit(f"参数删后 {params.cell(9604, 2).value}")
    if params.cell(9608, 2).value != "NET-11211" or params.cell(9609, 2).value:
        raise SystemExit("参数删后尾")
    if pending.cell(441, 2).value != "NET-11227" or pending.cell(442, 2).value != STANDARD_ID or pending.cell(443, 2).value:
        raise SystemExit("待核追加")
    if third_sheet.cell(673, 2).value != "NET-11168" or alias.max_row != 40:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = "A1:P7068"
    params.auto_filter.ref = "A1:H9608"
    pending.auto_filter.ref = "A1:F442"
    third_sheet.auto_filter.ref = "A1:H673"
    old = summary.cell(366, 1).value
    summary.cell(366, 1).value = old.replace(OLD_SUMMARY_LINE, NEW_SUMMARY_LINE, 1)
    summary.cell(366, 1).font = FONT
    summary.cell(366, 1).alignment = WRAP
    wb.save(EXCEL)
    print("excel", 7028, 442)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("removed", SPEC_ID)


if __name__ == "__main__":
    main()

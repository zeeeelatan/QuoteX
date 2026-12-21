"""NET-11787 DIR-605 官网手册标题正好是 DIR-605，改成完全匹配。不抄 DIR-605L，空的 rack_units 不补。"""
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
SPEC_ID = 47698
STANDARD_ID = "NET-11787"
MODEL = "DIR-605"
DETAIL_ROW = 7358
URL = "https://www.dlinktw.com.tw/temp/dk2Support_Guide/412/DIR-605_B1_Manual_2.00(B).pdf"
PDF = "network/dlink-dir-605.pdf"
PORT = "Auto MDI/MDIX WAN port，four LAN ports"
SUMMARY = "Auto MDI/MDIX WAN port，four LAN ports"
BASIS = (
    "友讯台湾官网手册标题正好是D-Link DIR-605 User Manual，正文写D-Link DIR-605 Wireless Router。"
    "硬件说明写Auto MDI/MDIX WAN port，安装步骤写four LAN ports，指示灯写ports 1-4。"
    "美国官网手册标题是DIR-605，硬件说明写LAN Ports (1-4)和Internet Port。"
    "两份官网手册口数一致：1个WAN或Internet口，4个LAN口。按手册原文写入。"
    "页面没有写整机功耗，没有补功耗。页面没有写U或RU，没有补机架高度，空的rack_units不补。"
    "没有并进DIR-605L或DIR-605R，也没有抄DIR-605L的口数。"
)
OLD_BASIS = (
    "友讯中国规格页没有打开正好是DIR-605的规格列。官网彩页这次没有下载到可抽出正文的文件，检索摘要不能当结论。"
    "没有并进DIR-605L或DIR-605R，也没有抄DIR-605L的口数。中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
)
OLD_SUMMARY_LINE = "这 50 条：完全匹配 24，系列级参数 0，三方 4，仍未找到 8，待核 14，并入别名 0。"
NEW_SUMMARY_LINE = "这 50 条：完全匹配 25，系列级参数 0，三方 4，仍未找到 7，待核 14，并入别名 0。"
KEEP = tuple(range(47670, 47698)) + (47691, 44878, 47616, 44879, 47657, 47355)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565, 47635, 47636, 47649, 47652)
HELD = (
    "NET-11674", "NET-11676", "NET-11678", "NET-11684", "NET-11685", "NET-11689",
    "NET-11696", "NET-11703", "NET-11704", "NET-11705", "NET-11707", "NET-11709",
    "NET-11713", "NET-11714", "NET-11716", "NET-11717", "NET-11718", "NET-11719",
    "NET-11720", "NET-11728", "NET-11729", "NET-11731", "NET-11741", "NET-11744",
    "NET-11745", "NET-11746",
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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47697, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5777:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47697:
        raise RuntimeError("max")
    if db.get(DeviceSpecProduct, SPEC_ID) is not None:
        raise RuntimeError("47698 exists")
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    if kept[47657] != ("DGS-1224T", (("端口", "24 10/100/1000BASE-T，2 combo SFP"), ("设备功耗", "31.2W"), ("机箱高度", "1U"))):
        raise RuntimeError(kept[47657])
    if kept[47670][0] != "DI-7008MINI" or kept[47691][0] != "DIR-605L" or kept[47697][0] != "DIR-616":
        raise RuntimeError("neighbors")
    if kept[44878][0] != "DIR-506L":
        raise RuntimeError("44878")
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.model != MODEL or item.manufacturer != "友讯/D-Link" or item.spec_product_id or item.is_archived:
        raise RuntimeError(STANDARD_ID)
    if item.spec_summary or item.rack_units is not None or item.alias:
        raise RuntimeError("device columns")
    price, template = item.original_price, item.template_id
    skip = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-11771").one()
    if skip.spec_product_id != 44878 or skip.rack_units is not None or skip.model != "DIR-506L":
        raise RuntimeError("DIR-506L")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    others = {
        row.standard_id: (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id)
        for row in db.query(NetworkDevice).filter(NetworkDevice.standard_id.like("NET-117%")).all()
        if row.standard_id != STANDARD_ID
    }
    dump_database()
    spec = DeviceSpecProduct(
        batch="网络规格补采20261218-b149", manufacturer=item.manufacturer, series=item.series, model=item.model,
        device_category="网络", collection_result="已提取", field_count=1,
        site="D-Link", page_url=URL, collect_date="2026-12-18",
        channel_type="官网", channel_note="只抄标题正好是这一款的那一列或订货行。", remark=BASIS, pdf_filename=PDF,
    )
    db.add(spec)
    db.flush()
    if spec.id != SPEC_ID:
        raise RuntimeError(spec.id)
    db.add(DeviceSpecField(product_id=spec.id, section="接口", field_name="端口", field_value=PORT, sort_order=0))
    item.spec_product_id = spec.id
    item.spec_match_method = "官网文档/型号精确匹配"
    item.source_level = "A"
    item.source_url = URL
    item.evidence_file = PDF
    item.spec_summary = SUMMARY
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == STANDARD_ID).one()
    if item.spec_product_id != SPEC_ID or item.spec_summary != SUMMARY or item.rack_units is not None:
        raise RuntimeError("device after")
    if item.original_price != price or item.template_id != template or item.alias or item.model != MODEL:
        raise RuntimeError("untouched columns")
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("ports")
    if fields_of(db, SPEC_ID) != (("端口", PORT),):
        raise RuntimeError(fields_of(db, SPEC_ID))
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    skip = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-11771").one()
    if skip.spec_product_id != 44878 or skip.rack_units is not None:
        raise RuntimeError("DIR-506L after")
    for standard_id, snapshot in others.items():
        row = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id) != snapshot:
            raise RuntimeError(standard_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47698, True):
        raise RuntimeError("sequence moved")
    if unmapped(db) != 5776:
        raise RuntimeError(unmapped(db))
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
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"], wb["汇总"],
    )
    hits = [index for index in range(2, 7369) if detail.cell(index, 2).value == STANDARD_ID]
    if hits != [DETAIL_ROW]:
        raise SystemExit(hits)
    if detail.cell(DETAIL_ROW, 4).value != MODEL or detail.cell(DETAIL_ROW, 5).value != "仍未找到":
        raise SystemExit("明细判定")
    if detail.cell(DETAIL_ROW, 12).value != OLD_BASIS or detail.cell(DETAIL_ROW, 10).value != 0:
        raise SystemExit("明细依据")
    if last_filled(params) != 9792 or params.cell(9792, 2).value != "NET-11797":
        raise SystemExit("参数尾")
    if last_filled(pending) != 555 or last_filled(third_sheet) != 707 or alias.max_row != 40:
        raise SystemExit("附表边界")
    if summary.cell(378, 1).value is None or not str(summary.cell(378, 1).value).startswith(OLD_SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in (7318, 7357, 7359, 7368)
    }
    old_summary = str(summary.cell(378, 1).value)
    values = [
        "网络", STANDARD_ID, "友讯/D-Link", MODEL, "完全匹配", MODEL, None,
        URL, PDF, 1, SUMMARY, BASIS, "高", "官网", "D-Link", None,
    ]
    for col, value in enumerate(values, 1):
        _put(detail, DETAIL_ROW, col, value)
    for col, value in enumerate(["网络", STANDARD_ID, "友讯/D-Link", MODEL, "完全匹配", "接口", "端口", PORT], 1):
        _put(params, 9793, col, value)
    summary.cell(378, 1).value = old_summary.replace(OLD_SUMMARY_LINE, NEW_SUMMARY_LINE, 1)
    summary.cell(378, 1).font = FONT
    summary.cell(378, 1).alignment = WRAP
    for index, old in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(index)
    if [detail.cell(index, 2).value for index in range(2, 7369)].count(STANDARD_ID) != 1:
        raise SystemExit("第二行")
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or detail.cell(DETAIL_ROW, 10).value != 1:
        raise SystemExit("改后明细")
    if detail.cell(DETAIL_ROW, 8).value != URL or detail.cell(DETAIL_ROW, 11).value != SUMMARY:
        raise SystemExit("改后摘要")
    if params.cell(9793, 2).value != STANDARD_ID or params.cell(9793, 8).value != PORT or last_filled(params) != 9793:
        raise SystemExit("新参数")
    if last_filled(pending) != 555 or pending.cell(555, 2).value != "NET-11796":
        raise SystemExit("待核被改")
    if last_filled(third_sheet) != 707 or third_sheet.cell(707, 2).value != "NET-11795" or alias.max_row != 40:
        raise SystemExit("附表被改")
    if not str(summary.cell(378, 1).value).startswith(NEW_SUMMARY_LINE):
        raise SystemExit("汇总未改")
    detail.auto_filter.ref = "A1:P7368"
    params.auto_filter.ref = "A1:H9793"
    pending.auto_filter.ref = "A1:F555"
    third_sheet.auto_filter.ref = "A1:H707"
    wb.save(EXCEL)
    print("excel", DETAIL_ROW, 9793)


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
    print("updated", SPEC_ID)


if __name__ == "__main__":
    main()

"""J4350、J6350 补机箱高度 2 U，DWL-2100AP 改成完全匹配。其余本批判定不改。"""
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
PORT = "4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis"
RACK_URL = "https://www.juniper.net/documentation/software/junos-es/junos-es93/junos-es-jseries-getting-started/rack-size-and-strength-for-j4350-and-j6350-routers.html"
J_OLD = {
    "NET-12095": (
        47757, "J4350", 7457, 9863,
        "瞻博文档Table 20写4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis。Media Types写Gigabit Ethernet interface (J4350 and J6350 models only)，同一栏没有对不上。管理口和PIM插槽不是固定口。页面没有写U或RU，没有补机架高度。没有并进J2350、J5352或J6350，也没有抄已有规格的J2320。",
    ),
    "NET-12097": (
        47758, "J6350", 7459, 9864,
        "瞻博文档Table 20写4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis。Media Types写Gigabit Ethernet interface (J4350 and J6350 models only)，同一栏没有对不上。管理口和PIM插槽不是固定口。页面没有写U或RU，没有补机架高度。没有并进J2350、J4350或J5352，也没有抄已有规格的J2320。",
    ),
}
J_BASIS = {
    "NET-12095": (
        "瞻博文档Table 20写4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis。Media Types写Gigabit Ethernet interface (J4350 and J6350 models only)，同一栏没有对不上。管理口和PIM插槽不是固定口。"
        "官网硬件指南 " + RACK_URL + " 正文写 The J4350 and J6350 chassis height of 3.44 in. (8.74 cm) equals 2 U。页面写了 2 U，只放进规格正文，空的rack_units不补。"
        "没有并进J2350、J5352或J6350，也没有抄已有规格的J2320。"
    ),
    "NET-12097": (
        "瞻博文档Table 20写4 built-in Gigabit Ethernet ports on a J4350 or J6350 chassis。Media Types写Gigabit Ethernet interface (J4350 and J6350 models only)，同一栏没有对不上。管理口和PIM插槽不是固定口。"
        "官网硬件指南 " + RACK_URL + " 正文写 The J4350 and J6350 chassis height of 3.44 in. (8.74 cm) equals 2 U。页面写了 2 U，只放进规格正文，空的rack_units不补。"
        "没有并进J2350、J4350或J5352，也没有抄已有规格的J2320。"
    ),
}
J_SUMMARY = PORT + "；2 U"
DWL_ID = "NET-11856"
DWL_MODEL = "DWL-2100AP"
DWL_ROW = 7425
DWL_SPEC = 47763
DWL_URL = "https://www.dlink.com/en/-/media/business_products/dwl/dwl-2100ap/datasheet/dwl_2100_datasheet_en_us.pdf"
DWL_PDF = "network/dlink-dwl-2100ap.pdf"
DWL_PORT = "10/100BASE-TX port for connection to Ethernet or DSL/cable modem"
DWL_POWER = "5 watts (max.)"
DWL_SUMMARY = DWL_PORT + "；" + DWL_POWER
DWL_OLD_BASIS = (
    "友讯官网彩页标题正好是DWL-2100AP。特点写10/100BASE-TX port，LED又列WAN和LAN。同一份文档口数写法对不上，整条待核，口数和功耗没有写入。Power Input DC 5V 2.0A是适配器电压，不是整机功耗。没有并进DWL-2000AP+或DWL-2600AP。"
)
DWL_BASIS = (
    "友讯官网彩页标题正好是DWL-2100AP。特点写10/100BASE-TX port for connection to Ethernet or DSL/cable modem。"
    "Power Consumption写5 watts (max.)。LEDs栏的Power、WAN、LAN (10/100Mbps)、WLAN是指示灯名称，不是第二个口数。"
    "Power Input DC 5V, 2.0A是适配器电压，不是整机功耗。尺寸142 (L) x 109 (W) x 31 (H) mm，页面没有写U或RU，没有补机箱高度，空的rack_units不补。"
    "没有并进DWL-2000AP+或DWL-2600AP。"
)
OLD_SUMMARY_LINE = "这 50 条：完全匹配 17，系列级参数 0，三方 1，仍未找到 17，待核 15，并入别名 0。"
NEW_SUMMARY_LINE = "这 50 条：完全匹配 18，系列级参数 0，三方 1，仍未找到 17，待核 14，并入别名 0。"
KEEP = tuple(range(47745, 47757)) + tuple(range(47759, 47763)) + (47744, 47355, 47657, 47698)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565, 47635, 47636, 47649, 47652)
HELD = (
    "NET-11801", "NET-11809", "NET-11856", "NET-11863", "NET-11868", "NET-11874", "NET-11875",
    "NET-11880", "NET-11895", "NET-11897", "NET-11904", "NET-11905", "NET-11906", "NET-11907",
    "NET-11908", "NET-12094", "NET-12106",
)
MISS = (
    "NET-11909", "NET-11910", "NET-11911", "NET-11912", "NET-11913", "NET-11914", "NET-11915", "NET-12105",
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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47762, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5712:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47762:
        raise RuntimeError("max")
    if db.get(DeviceSpecProduct, DWL_SPEC) is not None:
        raise RuntimeError("47763 exists")
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47744] != ("DWL-1000AP", (("端口", "(1) RJ-45, 10Base-T"),)):
        raise RuntimeError(kept[47744])
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    if kept[47657] != ("DGS-1224T", (("端口", "24 10/100/1000BASE-T，2 combo SFP"), ("设备功耗", "31.2W"), ("机箱高度", "1U"))):
        raise RuntimeError(kept[47657])
    for standard_id, (spec_id, model, _detail, _param, _basis) in J_OLD.items():
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if item.model != model or item.spec_product_id != spec_id or item.rack_units is not None or item.spec_summary != PORT:
            raise RuntimeError(standard_id)
        if fields_of(db, spec_id) != (("端口", PORT),):
            raise RuntimeError(fields_of(db, spec_id))
        if db.get(DeviceSpecProduct, spec_id).field_count != 1:
            raise RuntimeError(spec_id)
    dwl = db.query(NetworkDevice).filter(NetworkDevice.standard_id == DWL_ID).one()
    if dwl.model != DWL_MODEL or dwl.manufacturer != "友讯/D-Link" or dwl.spec_product_id or dwl.is_archived:
        raise RuntimeError(DWL_ID)
    if dwl.rack_units is not None or dwl.spec_summary:
        raise RuntimeError("dwl columns")
    price, template, alias = dwl.original_price, dwl.template_id, dwl.alias
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD + MISS:
        if standard_id == DWL_ID:
            continue
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    others = {
        row.standard_id: (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id)
        for row in db.query(NetworkDevice).filter(NetworkDevice.standard_id.like("NET-118%") | NetworkDevice.standard_id.like("NET-119%") | NetworkDevice.standard_id.like("NET-120%") | NetworkDevice.standard_id.like("NET-121%")).all()
        if row.standard_id not in {DWL_ID, "NET-12095", "NET-12097"}
    }
    dump_database()
    for standard_id, (spec_id, model, _detail, _param, _basis) in J_OLD.items():
        product = db.get(DeviceSpecProduct, spec_id)
        product.field_count = 2
        product.remark = J_BASIS[standard_id]
        db.add(DeviceSpecField(product_id=spec_id, section="外观", field_name="机箱高度", field_value="2 U", sort_order=1))
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        item.spec_summary = J_SUMMARY
    spec = DeviceSpecProduct(
        batch="网络规格补采20261218-b151", manufacturer=dwl.manufacturer, series=dwl.series, model=dwl.model,
        device_category="网络", collection_result="已提取", field_count=2,
        site="D-Link", page_url=DWL_URL, collect_date="2026-12-18",
        channel_type="官网", channel_note="只抄标题正好是这一款的那一列或订货行。", remark=DWL_BASIS, pdf_filename=DWL_PDF,
    )
    db.add(spec)
    db.flush()
    if spec.id != DWL_SPEC:
        raise RuntimeError(spec.id)
    db.add(DeviceSpecField(product_id=spec.id, section="接口", field_name="端口", field_value=DWL_PORT, sort_order=0))
    db.add(DeviceSpecField(product_id=spec.id, section="功耗", field_name="设备功耗", field_value=DWL_POWER, sort_order=1))
    dwl.spec_product_id = spec.id
    dwl.spec_match_method = "官网文档/型号精确匹配"
    dwl.source_level = "A"
    dwl.source_url = DWL_URL
    dwl.evidence_file = DWL_PDF
    dwl.spec_summary = DWL_SUMMARY
    dwl.switching_cap_gbps = None
    dwl.downlink_ports = None
    dwl.uplink_ports = None
    db.flush()
    for standard_id, (spec_id, model, _detail, _param, _basis) in J_OLD.items():
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if item.spec_product_id != spec_id or item.spec_summary != J_SUMMARY or item.rack_units is not None or item.model != model:
            raise RuntimeError(standard_id)
        if fields_of(db, spec_id) != (("端口", PORT), ("机箱高度", "2 U")):
            raise RuntimeError(fields_of(db, spec_id))
    dwl = db.query(NetworkDevice).filter(NetworkDevice.standard_id == DWL_ID).one()
    if dwl.spec_product_id != DWL_SPEC or dwl.spec_summary != DWL_SUMMARY or dwl.rack_units is not None:
        raise RuntimeError("dwl after")
    if dwl.original_price != price or dwl.template_id != template or dwl.alias != alias or dwl.model != DWL_MODEL:
        raise RuntimeError("untouched columns")
    if dwl.switching_cap_gbps or dwl.downlink_ports or dwl.uplink_ports:
        raise RuntimeError("ports")
    if fields_of(db, DWL_SPEC) != (("端口", DWL_PORT), ("设备功耗", DWL_POWER)):
        raise RuntimeError(fields_of(db, DWL_SPEC))
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in MISS:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, snapshot in others.items():
        row = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if (row.spec_product_id, row.spec_summary, row.rack_units, row.model, row.alias, row.original_price, row.template_id) != snapshot:
            raise RuntimeError(standard_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47763, True):
        raise RuntimeError("sequence moved")
    if unmapped(db) != 5711:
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
    if detail.cell(DWL_ROW, 2).value != DWL_ID or detail.cell(DWL_ROW, 5).value != "待核" or detail.cell(DWL_ROW, 12).value != DWL_OLD_BASIS:
        raise SystemExit("DWL明细")
    for standard_id, (spec_id, model, detail_row, param_row, basis) in J_OLD.items():
        if detail.cell(detail_row, 2).value != standard_id or detail.cell(detail_row, 4).value != model or detail.cell(detail_row, 5).value != "完全匹配":
            raise SystemExit(standard_id)
        if detail.cell(detail_row, 10).value != 1 or detail.cell(detail_row, 11).value != PORT or detail.cell(detail_row, 12).value != basis:
            raise SystemExit(standard_id + "摘要")
        if params.cell(param_row, 2).value != standard_id or params.cell(param_row, 8).value != PORT:
            raise SystemExit(standard_id + "参数")
    if last_filled(params) != 9869 or params.cell(9869, 2).value != "NET-12103":
        raise SystemExit("参数尾")
    if last_filled(pending) != 572 or pending.cell(558, 2).value != DWL_ID or pending.cell(572, 2).value != "NET-12106":
        raise SystemExit("待核边界")
    if last_filled(third_sheet) != 711 or alias.max_row != 40:
        raise SystemExit("附表边界")
    if summary.cell(382, 1).value is None or not str(summary.cell(382, 1).value).startswith(OLD_SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in (7419, 7424, 7426, 7456, 7458, 7460, 7468)
    }
    old_summary = str(summary.cell(382, 1).value)
    _put(detail, 7457, 10, 2)
    _put(detail, 7457, 11, J_SUMMARY)
    _put(detail, 7457, 12, J_BASIS["NET-12095"])
    _put(detail, 7459, 10, 2)
    _put(detail, 7459, 11, J_SUMMARY)
    _put(detail, 7459, 12, J_BASIS["NET-12097"])
    values = [
        "网络", DWL_ID, "友讯/D-Link", DWL_MODEL, "完全匹配", DWL_MODEL, None,
        DWL_URL, DWL_PDF, 2, DWL_SUMMARY, DWL_BASIS, "高", "官网", "D-Link", None,
    ]
    for col, value in enumerate(values, 1):
        _put(detail, DWL_ROW, col, value)
    params.insert_rows(9864)
    for col, value in enumerate(["网络", "NET-12095", "瞻博网络/Juniper", "J4350", "完全匹配", "外观", "机箱高度", "2 U"], 1):
        _put(params, 9864, col, value)
    params.insert_rows(9866)
    for col, value in enumerate(["网络", "NET-12097", "瞻博网络/Juniper", "J6350", "完全匹配", "外观", "机箱高度", "2 U"], 1):
        _put(params, 9866, col, value)
    for col, value in enumerate(["网络", DWL_ID, "友讯/D-Link", DWL_MODEL, "完全匹配", "接口", "端口", DWL_PORT], 1):
        _put(params, 9872, col, value)
    for col, value in enumerate(["网络", DWL_ID, "友讯/D-Link", DWL_MODEL, "完全匹配", "功耗", "设备功耗", DWL_POWER], 1):
        _put(params, 9873, col, value)
    pending.delete_rows(558, 1)
    summary.cell(382, 1).value = old_summary.replace(OLD_SUMMARY_LINE, NEW_SUMMARY_LINE, 1)
    summary.cell(382, 1).font = FONT
    summary.cell(382, 1).alignment = WRAP
    for index, old in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(index)
    if [detail.cell(index, 2).value for index in range(2, 7469)].count(DWL_ID) != 1:
        raise SystemExit("第二行")
    if detail.cell(DWL_ROW, 5).value != "完全匹配" or detail.cell(DWL_ROW, 9).value != DWL_PDF or detail.cell(DWL_ROW, 10).value != 2:
        raise SystemExit("改后DWL")
    if detail.cell(7457, 10).value != 2 or detail.cell(7459, 11).value != J_SUMMARY:
        raise SystemExit("改后J")
    if params.cell(9863, 8).value != PORT or params.cell(9864, 8).value != "2 U" or params.cell(9865, 2).value != "NET-12097":
        raise SystemExit("J4350参数")
    if params.cell(9865, 8).value != PORT or params.cell(9866, 8).value != "2 U":
        raise SystemExit("J6350参数")
    if last_filled(params) != 9873 or params.cell(9872, 2).value != DWL_ID or params.cell(9873, 8).value != DWL_POWER:
        raise SystemExit(f"参数尾 {last_filled(params)}")
    if last_filled(pending) != 571 or pending.cell(558, 2).value == DWL_ID or pending.cell(571, 2).value != "NET-12106":
        raise SystemExit("待核未删")
    if last_filled(third_sheet) != 711 or alias.max_row != 40:
        raise SystemExit("附表被改")
    if not str(summary.cell(382, 1).value).startswith(NEW_SUMMARY_LINE):
        raise SystemExit("汇总未改")
    detail.auto_filter.ref = "A1:P7468"
    params.auto_filter.ref = "A1:H9873"
    pending.auto_filter.ref = "A1:F571"
    third_sheet.auto_filter.ref = "A1:H711"
    wb.save(EXCEL)
    print("excel", DWL_ROW, 9873)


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
    print("updated", 47757, 47758, DWL_SPEC)


if __name__ == "__main__":
    main()

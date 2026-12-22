"""打回后只改 NET-13382 和 NET-13384。不重跑 b160，不改其余 48 条。"""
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
BATCH = "网络规格补采20261218-b160"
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
}
GAPS = (
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791,
)
ROWS = [
    {
        "standard_id": "NET-13382",
        "detail_row": 7883,
        "model": "DS-3E3552-H",
        "brand": "海康威视/HIKVISION",
        "url": "https://partners.hikvision.com/product/detail/7735b143",
        "ports": "48个10/100/1000Base-T自适应以太网端口，4个千兆SFP口",
        "power": "AC MIX：18W MAX：44W",
        "height": "1U",
        "summary": "48个10/100/1000Base-T自适应以太网端口，4个千兆SFP口，功耗 AC MIX：18W MAX：44W，机箱高度 1U",
        "basis": (
            "海康合作伙伴页型号正好是DS-3E3552-H。页面数据已经写出端口、整机功耗和安装方式，"
            "登录后查看更多不能把这一条记成仍未找到。端口写成48个10/100/1000Base-T自适应以太网端口，4个千兆SFP口。"
            "整机功耗只写了交流，写成AC MIX：18W MAX：44W。安装方式写了机架式（1U高，19英寸宽），机箱高度写成1U。"
            "尺寸440×43.6×260和同页1U对得上。彩页标题是DS-3E3552-H(彩页-SM)，标题本身不是库内整串；"
            "彩页要登录认证，没有打开正文。没有并进DS-3E2552-H或DS-3E3752-H。空的rack_units没有补。"
        ),
    },
    {
        "standard_id": "NET-13384",
        "detail_row": 7885,
        "model": "DS-3E2752P-H",
        "brand": "海康威视/HIKVISION",
        "url": "https://partners.hikvision.com/product/detail/77364d15",
        "ports": "48个10/100/1000Base-T以太网端口（POE+），4个10G/1G BASE-X SFP+万兆光口",
        "power": "≤467W",
        "height": "1U",
        "summary": "48个10/100/1000Base-T以太网端口（POE+），4个10G/1G BASE-X SFP+万兆光口，功耗 ≤467W，机箱高度 1U",
        "basis": (
            "海康合作伙伴页型号正好是DS-3E2752P-H。页面数据已经写出端口、整机功耗和安装方式，"
            "登录后查看更多不能把这一条记成仍未找到。端口写成48个10/100/1000Base-T以太网端口（POE+），"
            "4个10G/1G BASE-X SFP+万兆光口。整机功耗写成≤467W。端口最大供电功率30W是单端口供电，没有写成整机功耗。"
            "整机最大供电功率370W是PoE供电功率，没有另写成整机功耗。安装方式写了机架式（1U高，19英寸宽），机箱高度写成1U。"
            "尺寸440×43.6×400mm和同页1U对得上。彩页标题是DS-3E2752P-H(彩页-SM)，标题本身不是库内整串；"
            "彩页要登录认证，没有打开正文。空的rack_units没有补。"
        ),
    },
]
STAY = (
    "NET-13364", "NET-13365", "NET-13366", "NET-13387",
    "NET-13311", "NET-13383", "NET-13432",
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


def snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.manufacturer,
    )


def apply(db: Session) -> list[int]:
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47797, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5679:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47797:
        raise RuntimeError("max")
    for spec_id, (model, fields) in KEEP.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    before = {row.standard_id: snapshot(row) for row in db.query(NetworkDevice).all()}
    racks = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == row["standard_id"]).one()
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if item.rack_units is not None or item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for standard_id in STAY:
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if item.spec_product_id:
            raise RuntimeError(standard_id)
    dump_database()
    new_ids = []
    for row in ROWS:
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == row["standard_id"]).one()
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=3,
            site="海康威视", page_url=row["url"], collect_date="2026-12-18",
            channel_type="官网", channel_note="只抄标题正好是这一款的产品页。",
            remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        fields = (
            ("接口", "端口", row["ports"]),
            ("电源", "功耗", row["power"]),
            ("机箱", "机箱高度", row["height"]),
        )
        for index, (section, name, value) in enumerate(fields):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = "官网文档/型号精确匹配"
        item.source_level = "A"
        item.source_url = row["url"]
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
        row["spec_id"] = spec.id
    db.flush()
    if new_ids != [47798, 47799]:
        raise RuntimeError(new_ids)
    written = {row["standard_id"] for row in ROWS}
    for standard_id, old in before.items():
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if standard_id not in written:
            if snapshot(item) != old:
                raise RuntimeError(standard_id)
            continue
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(standard_id)
        if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != racks:
        raise RuntimeError("racks")
    for spec_id, (model, fields) in KEEP.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != (model, fields):
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if fields_of(db, 47798) != (("端口", ROWS[0]["ports"]), ("功耗", ROWS[0]["power"]), ("机箱高度", "1U")):
        raise RuntimeError(47798)
    if fields_of(db, 47799) != (("端口", ROWS[1]["ports"]), ("功耗", ROWS[1]["power"]), ("机箱高度", "1U")):
        raise RuntimeError(47799)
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
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"], wb["汇总"],
    )
    if detail.cell(7883, 2).value != "NET-13382" or detail.cell(7885, 2).value != "NET-13384":
        raise SystemExit("明细行")
    if detail.cell(7883, 5).value != "仍未找到" or detail.cell(7885, 5).value != "仍未找到":
        raise SystemExit("原判定")
    if [detail.cell(index, 2).value for index in range(2, 7919)].count("NET-13382") != 1:
        raise SystemExit("第二行")
    if [detail.cell(index, 2).value for index in range(2, 7919)].count("NET-13384") != 1:
        raise SystemExit("第二行")
    if last_filled(params) != 9911 or last_filled(pending) != 608 or last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("附表边界")
    kept = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in range(7869, 7919)
        if index not in (7883, 7885)
    }
    pending_kept = [[pending.cell(index, col).value for col in range(1, 7)] for index in range(605, 609)]
    param_row = 9911
    for row in ROWS:
        _put(detail, row["detail_row"], 5, "完全匹配")
        _put(detail, row["detail_row"], 8, row["url"])
        _put(detail, row["detail_row"], 9, None)
        _put(detail, row["detail_row"], 10, 3)
        _put(detail, row["detail_row"], 11, row["summary"])
        _put(detail, row["detail_row"], 12, row["basis"])
        _put(detail, row["detail_row"], 13, "高")
        _put(detail, row["detail_row"], 14, "官网")
        _put(detail, row["detail_row"], 15, "海康威视")
        _put(detail, row["detail_row"], 16, None)
        for section, name, value in (
            ("接口", "端口", row["ports"]),
            ("电源", "功耗", row["power"]),
            ("机箱", "机箱高度", row["height"]),
        ):
            param_row += 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], "完全匹配", section, name, value], 1):
                _put(params, param_row, col, cell)
    for index, old in kept.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {index}")
    if [[pending.cell(index, col).value for col in range(1, 7)] for index in range(605, 609)] != pending_kept:
        raise SystemExit("待核被改")
    if detail.cell(7883, 5).value != "完全匹配" or detail.cell(7885, 5).value != "完全匹配":
        raise SystemExit("改后判定")
    if last_filled(params) != 9917 or params.cell(9912, 2).value != "NET-13382" or params.cell(9917, 2).value != "NET-13384":
        raise SystemExit("参数")
    if last_filled(pending) != 608 or last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("附表被改")
    counts = {}
    for index in range(7869, 7919):
        counts[detail.cell(index, 5).value] = counts.get(detail.cell(index, 5).value, 0) + 1
    if counts != {"仍未找到": 44, "待核": 4, "完全匹配": 2}:
        raise SystemExit(counts)
    detail.auto_filter.ref = "A1:P7918"
    params.auto_filter.ref = "A1:H9917"
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条改完后：完全匹配 2，系列级参数 0，三方 0，仍未找到 44，待核 4，并入别名 0。只改了 NET-13382 和 NET-13384。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("excel", 7883, 7885, 9917)


def main() -> None:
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

"""打回后只改 NET-13527 和 NET-13532。不重跑 b162，不改其余 48 条。"""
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
GAPS = (
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791,
)
ROWS = [
    {
        "standard_id": "NET-13527",
        "detail_row": 8013,
        "model": "HB1910",
        "brand": "国威赛纳/CESLLER",
        "url": "https://www.gwtx.com.cn/teamview_6612958.html",
        "basis": (
            "官网产品页标题是国威HB1910,数字IP程控电话交换机,IPPBX,SIP电话主机，标题本身带了品牌前缀。"
            "规格表型号正好是HB1910。正文写了铁壳19寸1U标准机架式，RJ11接口≧8、WAN≧1、LAN≧1，功耗50W，尺寸：440*220*44mm。"
            "同一页后面又写了设备尺寸：482mm*218mm*44mm，参数表尺寸是标准 19英寸1U机框、482mm*218mm*44mm。"
            "页面 description 里功耗写成 16W。同一页同一栏尺寸和功耗对不上。"
            "USB、Console、管理口不是业务口。≧ 这种写法不能写成固定口数。"
            "同一栏对不上，整条待核，没有只删掉对不上的那一栏再写入，也没有只写机箱高度记成完全匹配。"
            "空的rack_units没有补。"
        ),
    },
    {
        "standard_id": "NET-13532",
        "detail_row": 8018,
        "model": "HB8000",
        "brand": "国威赛纳/CESLLER",
        "url": "https://www.gwtx.com.cn/teamview_6581228.html",
        "basis": (
            "官网产品页标题是国威HB8000-数字程控电话交换机-IPPBX-PCM-IP电话系统，标题本身带了品牌前缀。"
            "规格表型号正好是HB8000。正文写了铁壳机架式19寸5U机框，内外线槽位混插，单框256用户。"
            "FXO 板写了支持16路FXO模拟外线接入，FXS 板写了支持16路模拟分机的接入。"
            "这些是板卡规格，口数随插卡变化，不能写成这一款的固定口。"
            "USB、HDMI、Console、管理口不是业务口。口数随板卡变化，整条待核，没有只写机箱高度记成完全匹配。"
            "空的rack_units没有补。"
        ),
    },
]
FROZEN_IDS = list(range(47764, 47788)) + [47789, 47790, 47792, 47793, 47794, 47795, 47796, 47797, 47798, 47799]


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
    if unmapped(db) != 5677:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47799, True):
        raise RuntimeError("sequence")
    db.commit()
    return []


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
    if detail.cell(8013, 2).value != "NET-13527" or detail.cell(8018, 2).value != "NET-13532":
        raise SystemExit("明细行")
    if detail.cell(8013, 5).value != "仍未找到" or detail.cell(8018, 5).value != "仍未找到":
        raise SystemExit("原判定")
    if [detail.cell(index, 2).value for index in range(2, 8019)].count("NET-13527") != 1:
        raise SystemExit("第二行")
    if [detail.cell(index, 2).value for index in range(2, 8019)].count("NET-13532") != 1:
        raise SystemExit("第二行")
    if last_filled(params) != 9918 or last_filled(pending) != 608 or last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("附表边界")
    kept = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in range(7969, 8019)
        if index not in (8013, 8018)
    }
    pending_row = last_filled(pending)
    for row in ROWS:
        _put(detail, row["detail_row"], 5, "待核")
        _put(detail, row["detail_row"], 8, row["url"])
        _put(detail, row["detail_row"], 9, None)
        _put(detail, row["detail_row"], 10, 0)
        _put(detail, row["detail_row"], 11, None)
        _put(detail, row["detail_row"], 12, row["basis"])
        _put(detail, row["detail_row"], 13, None)
        _put(detail, row["detail_row"], 14, None)
        _put(detail, row["detail_row"], 15, None)
        _put(detail, row["detail_row"], 16, row["basis"])
        pending_row += 1
        for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
            _put(pending, pending_row, col, value)
    for index, old in kept.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {index}")
    if detail.cell(8013, 5).value != "待核" or detail.cell(8018, 5).value != "待核":
        raise SystemExit("改后判定")
    if last_filled(params) != 9918 or last_filled(pending) != 610 or pending.cell(609, 2).value != "NET-13527" or pending.cell(610, 2).value != "NET-13532":
        raise SystemExit("附表")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("三方或别名")
    counts = {}
    for index in range(7969, 8019):
        counts[detail.cell(index, 5).value] = counts.get(detail.cell(index, 5).value, 0) + 1
    if counts != {"仍未找到": 48, "待核": 2}:
        raise SystemExit(counts)
    detail.auto_filter.ref = "A1:P8018"
    params.auto_filter.ref = "A1:H9918"
    pending.auto_filter.ref = "A1:F610"
    third_sheet.auto_filter.ref = "A1:H715"
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条改完后：完全匹配 0，系列级参数 0，三方 0，仍未找到 48，待核 2，并入别名 0。只改了 NET-13527 和 NET-13532。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("excel", 8013, 8018, 610)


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

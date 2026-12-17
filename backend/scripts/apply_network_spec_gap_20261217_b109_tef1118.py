"""把 NET-08593 从待核改成按规格表写入。其余行不改。"""
from __future__ import annotations

import os
import shutil
import subprocess
import urllib.request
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
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b109-tef1118"
SID = "NET-08593"
MODEL = "TEF1118P-16-150W"
BRAND = "腾达/Tenda"
URL = "https://static.tenda.com.cn/tdeweb/download/TEF1118P-16-150W/TEF1118P-16-150WV2Datasheet.pdf"
PDF = "network/tenda-tef1118p-16-150w-datasheet.pdf"
DETAIL_ROW = 5336
PENDING_ROW = 302
PORT = "16 * 10/100 Mbps Base-TX RJ45 ports (Data/Power)；2 * 10/100/1000 Mbps Base-T RJ45 ports (Data)；1 * 10/100/1000 Mbps Base-X SFP port (Combo)"
BASIS = (
    "腾达数据表型号栏是TEF1118P-16-150W。文件名里的V2不是另一款，型号没有改。"
    "接口按规格表写入，SFP写明Combo，没有另算成固定口。交换容量7.2Gbps，包转发率5.36Mpps，只写在规格正文。"
    "PoE栏是130W，功耗栏是150W，两行分开写入。单口30W没有写入。尺寸是毫米，页面没有写U，没有写机箱高度，也没有改机架高度栏。没有抄TEF1218P。"
)
FIELDS = [
    ("接口", "端口", PORT),
    ("性能", "交换容量", "7.2 Gbps"),
    ("性能", "包转发率", "5.36 Mpps"),
    ("电源", "PoE功率", "130W output of the total PoE Power"),
    ("电源", "设备功耗", "150W output the whole device"),
]
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969]


def install_pdf() -> None:
    dests = [ROOT / "data" / "device_specs" / "pdfs" / PDF, MAIN_PDF / PDF]
    for dest in dests:
        dest.parent.mkdir(parents=True, exist_ok=True)
    target = dests[0]
    if not target.exists() or target.stat().st_size < 1000:
        request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=120) as response, target.open("wb") as handle:
            shutil.copyfileobj(response, handle)
    if target.read_bytes()[:4] != b"%PDF":
        raise RuntimeError(PDF)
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


def snapshot(item: NetworkDevice) -> tuple:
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


def apply(db: Session) -> int:
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47166:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47166).model != "TEG1124P-24-250W":
        raise RuntimeError("47166")
    if db.get(DeviceSpecProduct, 47154).model != "S16":
        raise RuntimeError("47154")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in range(47155, 47167):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    if unmapped(db) != 6296:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47166, True):
        raise RuntimeError(sequence)
    item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == SID).one()
    if item.model != MODEL or item.manufacturer != BRAND or item.spec_product_id or item.is_archived or item.rack_units is not None:
        raise RuntimeError((item.model, item.manufacturer, item.spec_product_id))
    before = {row.standard_id: snapshot(row) for row in db.query(NetworkDevice).all()}
    old = before[SID]
    dump_database()
    spec = DeviceSpecProduct(
        batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
        device_category="网络", collection_result="已提取", field_count=len(FIELDS),
        site="Tenda", page_url=URL, collect_date="2026-12-17",
        channel_type="官网", channel_note="只抄标题正好是这一款的规格表。", remark=BASIS, pdf_filename=PDF,
    )
    db.add(spec)
    db.flush()
    if spec.id != 47167:
        raise RuntimeError(spec.id)
    for index, (section, name, value) in enumerate(FIELDS):
        db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
    item.spec_product_id = spec.id
    item.spec_match_method = "官网文档/型号精确匹配"
    item.source_level = "A"
    item.source_url = URL
    item.evidence_file = PDF
    item.spec_summary = PORT
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
        raise RuntimeError("price")
    if item.rack_units is not None or item.switching_cap_gbps or item.downlink_ports or item.uplink_ports or item.is_archived:
        raise RuntimeError("rack")
    if item.manufacturer != BRAND or item.spec_product_id != 47167:
        raise RuntimeError("link")
    for standard_id, shot in before.items():
        if standard_id == SID:
            continue
        if snapshot(db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()) != shot:
            raise RuntimeError(standard_id)
    for spec_id, shot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != shot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 6295:
        raise RuntimeError(unmapped(db))
    db.commit()
    return spec.id


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending = wb["明细"], wb["参数明细"], wb["待核"]
    if detail.cell(DETAIL_ROW, 2).value != SID or detail.cell(DETAIL_ROW, 4).value != MODEL or detail.cell(DETAIL_ROW, 5).value != "待核":
        raise SystemExit("明细行不对")
    if detail.cell(5318, 2).value != "NET-08573" or detail.cell(5368, 2).value != "NET-08633" or detail.cell(5369, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(PENDING_ROW, 2).value != SID or pending.max_row != 308 or pending.cell(295, 2).value != "NET-08542":
        raise SystemExit("待核行不对")
    if pending.cell(298, 2).value != "NET-08584" or pending.cell(304, 2).value != "NET-08596" or pending.cell(308, 2).value != "NET-08614":
        raise SystemExit("其他待核被挪了")
    if params.max_row != 8864 or params.cell(8864, 2).value != "NET-08616":
        raise SystemExit("参数边界不对")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (5318, 5335, 5337, 5368)}
    values = [
        "网络", SID, BRAND, MODEL, "完全匹配", MODEL, None,
        URL, PDF, len(FIELDS), PORT, BASIS,
        "高", "官网", "Tenda", None,
    ]
    for col, value in enumerate(values, 1):
        _put(detail, DETAIL_ROW, col, value)
    for section, name, value in FIELDS:
        param_row = params.max_row + 1
        for col, cell in enumerate(["网络", SID, BRAND, MODEL, "完全匹配", section, name, value], 1):
            _put(params, param_row, col, cell)
    pending.delete_rows(PENDING_ROW, 1)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(DETAIL_ROW, 5).value != "完全匹配" or detail.cell(DETAIL_ROW, 9).value != PDF or detail.cell(DETAIL_ROW, 10).value != 5:
        raise SystemExit("改写不对")
    if pending.max_row != 307 or pending.cell(295, 2).value != "NET-08542" or pending.cell(298, 2).value != "NET-08584":
        raise SystemExit(f"pending {pending.max_row}")
    if pending.cell(303, 2).value != "NET-08596" or pending.cell(307, 2).value != "NET-08614":
        raise SystemExit("待核尾不对")
    if any(pending.cell(row, 2).value == SID for row in range(2, pending.max_row + 1)):
        raise SystemExit("待核还在")
    if params.max_row != 8869 or params.cell(8864, 2).value != "NET-08616" or params.cell(8865, 2).value != SID or params.cell(8869, 2).value != SID:
        raise SystemExit(f"params {params.max_row}")
    detail.auto_filter.ref = "A1:P5368"
    params.auto_filter.ref = "A1:H8869"
    pending.auto_filter.ref = "A1:F307"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "TEF1118P-16-150W 改为完全匹配。PoE 130W 和整机功耗 150W 是两行，分开写入。其余待核不动。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    install_pdf()
    db = SessionLocal()
    try:
        spec_id = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("spec", spec_id)


if __name__ == "__main__":
    main()

"""安全库第六批窗口 SEC-00283 到 SEC-00333 按规格采集标准改正三处官网命中。不重跑第六批原脚本。"""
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
from app.models.security_pricing import SecurityDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_安全_20261222.xlsx"
PDF_DIR = ROOT / "data" / "device_specs" / "pdfs"
PDF_NAME = "SHARED_DAS-USM_remote_ops_20200216.pdf"
USM_PDF_URL = "https://www.dbappsecurity.com.cn/uploadfile/2020/02/16/20200216173133d8ci7a.pdf"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BRAND = "安恒信息/DAS-SECURITY"
NET_GUARD = {44720: 11, 44721: 11}
KEEP_SPECS = {
    47820: (7, "DAS-NTA-200"),
    47821: (8, "DAS-RAS-Q128"),
    47822: (4, "DAS-USM150"),
    47823: (4, "DAS-USM800"),
}

ROWS = [
    {
        "standard_id": "SEC-00311", "brand": BRAND, "model": "DAS-USM1000",
        "detail_row": 280, "pending_row": 219,
        "fields": [
            ("硬件一体机交付规格", "产品型号", "DAS-USM1000"),
            ("硬件一体机交付规格", "产品规格", "资产数：1000"),
            ("硬件一体机交付规格", "产品规格", "并发连接数：1000"),
            ("硬件一体机交付规格", "VPN规格", "可选10/20/50/10/200并发"),
        ],
        "basis": "官网交付规格 PDF 硬件一体机表有正好是 DAS-USM1000 的列。只抄该型号列：产品型号、资产数、并发连接数、VPN规格。VPN规格按 PDF 原文抄成可选10/20/50/10/200并发。不抄软件交付列 DAS-USM1000-PRO。三方页网口、电源不一致，不能覆盖已经命中的官方列。页面没有写 U 或 RU，不改 rack_units。",
    },
    {
        "standard_id": "SEC-00321", "brand": BRAND, "model": "DAS-USM200",
        "detail_row": 289, "pending_row": 227,
        "fields": [
            ("硬件一体机交付规格", "产品型号", "DAS-USM200"),
            ("硬件一体机交付规格", "产品规格", "资产数：200"),
            ("硬件一体机交付规格", "产品规格", "并发连接数：200"),
            ("硬件一体机交付规格", "VPN规格", "可选10/20/50并发"),
        ],
        "basis": "官网交付规格 PDF 硬件一体机表有正好是 DAS-USM200 的列。只抄该型号列：产品型号、资产数、并发连接数、VPN规格。不抄软件交付列 DAS-USM200-PRO。三方页网口、图形连接不一致，不能覆盖已经命中的官方列。页面没有写 U 或 RU，不改 rack_units。",
    },
    {
        "standard_id": "SEC-00329", "brand": BRAND, "model": "DAS-USM500",
        "detail_row": 297, "pending_row": 235,
        "fields": [
            ("硬件一体机交付规格", "产品型号", "DAS-USM500"),
            ("硬件一体机交付规格", "产品规格", "资产数：500"),
            ("硬件一体机交付规格", "产品规格", "并发连接数：500"),
            ("硬件一体机交付规格", "VPN规格", "可选10/20/50/100并发"),
        ],
        "basis": "官网交付规格 PDF 硬件一体机表有正好是 DAS-USM500 的列。只抄该型号列：产品型号、资产数、并发连接数、VPN规格。不抄软件交付列 DAS-USM500-PRO。三方页电源不一致，不能覆盖已经命中的官方列。页面没有写 U 或 RU，不改 rack_units。",
    },
]


def check_lists() -> None:
    if [row["standard_id"] for row in ROWS] != ["SEC-00311", "SEC-00321", "SEC-00329"]:
        raise RuntimeError("ids")
    pdf = PDF_DIR / PDF_NAME
    if not pdf.is_file() or pdf.read_bytes()[:5] != b"%PDF-":
        raise RuntimeError("pdf")
    text_out = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True, stderr=subprocess.DEVNULL)
    for needle in ("DAS-USM200", "DAS-USM500", "DAS-USM1000", "可选10/20/50/10/200", "硬件一体机交付规格"):
        if needle not in text_out:
            raise RuntimeError(needle)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_recheck_b6_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    return dest


def one(db: Session, standard_id: str) -> SecurityDevice:
    return db.query(SecurityDevice).filter(SecurityDevice.standard_id == standard_id).one()


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47823:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47823, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in KEEP_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError((spec_id, product.field_count, product.model))
    skipped = one(db, "SEC-00316")
    if skipped.model != "DAS-USM1500" or skipped.spec_product_id != 44912:
        raise RuntimeError(("skip", skipped.model, skipped.spec_product_id))
    keep_before = {
        sid: (one(db, sid).spec_product_id, one(db, sid).rack_units, one(db, sid).model)
        for sid in ("SEC-00315", "SEC-00316", "SEC-00332")
    }
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url, row.pdf_filename)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47823).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47824
    for row in ROWS:
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-6-重核",
            source="官网",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["model"],
            device_category="安全",
            collection_result="已提取",
            site="安恒信息中国区",
            page_url=USM_PDF_URL,
            collect_date="2026-12-22",
            channel_type="官网",
            channel_note=None,
            pdf_filename=PDF_NAME,
            field_count=len(row["fields"]),
            remark="系列级参数",
        )
        db.add(product)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"], 1):
            db.add(DeviceSpecField(
                product_id=product.id, section=section, field_name=name, field_value=value, sort_order=index,
            ))
        item.spec_product_id = product.id
        item.spec_match_method = "系列级参数"
        item.source_url = USM_PDF_URL
        item.evidence_file = PDF_NAME
        item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != [47824, 47825, 47826]:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47826, true)"))
    for sid, old in keep_before.items():
        item = one(db, sid)
        if (item.spec_product_id, item.rack_units, item.model) != old:
            raise RuntimeError(("keep", sid))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
        if item.model != next(r["model"] for r in ROWS if r["standard_id"] == standard_id):
            raise RuntimeError(("model", standard_id))
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url, product.pdf_filename) != old:
            raise RuntimeError(("existing spec", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47826:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47826:
        raise RuntimeError("sequence after")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending_ws, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    if detail.cell(280, 2).value != "SEC-00311" or detail.cell(289, 2).value != "SEC-00321" or detail.cell(297, 2).value != "SEC-00329":
        raise RuntimeError("detail rows")
    if pending_ws.cell(219, 2).value != "SEC-00311" or pending_ws.cell(227, 2).value != "SEC-00321" or pending_ws.cell(235, 2).value != "SEC-00329":
        raise RuntimeError("pending rows")
    param_row = params.max_row + 1
    next_id = 47824
    for row in ROWS:
        summary_text = "；".join(f"{name} {value}" for _, name, value in row["fields"][:4])
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], "系列级参数", row["model"], None,
            USM_PDF_URL, PDF_NAME, len(row["fields"]), summary_text, row["basis"],
            "高", "官网", "安恒信息中国区", None,
        ]
        for col, value in enumerate(values, 1):
            _put(detail, row["detail_row"], col, value)
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["model"], "系列级参数", section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
        next_id += 1
    for pending_row in (235, 227, 219):
        pending_ws.delete_rows(pending_row, 1)
    _put(summary, 66, 2, 5)
    _put(summary, 69, 2, 42)
    _put(summary, 72, 2, "47820-47826")
    if detail.cell(280, 5).value != "系列级参数" or detail.cell(289, 5).value != "系列级参数" or detail.cell(297, 5).value != "系列级参数":
        raise RuntimeError("detail disposition")
    if detail.cell(301, 2).value != "SEC-00333" or detail.cell(302, 2).value:
        raise RuntimeError("detail tail")
    leftover = [pending_ws.cell(r, 2).value for r in range(2, pending_ws.max_row + 1)]
    if "SEC-00311" in leftover or "SEC-00321" in leftover or "SEC-00329" in leftover:
        raise RuntimeError("pending leftover")
    if pending_ws.max_row != 235:
        raise RuntimeError(("pending max", pending_ws.max_row))
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 301, "pending_end", pending_ws.max_row)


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
    write_excel()
    print("specs", new_ids)


if __name__ == "__main__":
    main()

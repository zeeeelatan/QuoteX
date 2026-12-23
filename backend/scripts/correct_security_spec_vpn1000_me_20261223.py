"""改正 SEC-00591：规格 47893 字段不动，补上苏宁完整地址。"""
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
STANDARD_ID = "SEC-00591"
BRAND = "迪普/Dptech"
MODEL = "VPN1000-ME"
SPEC_ID = 47893
ZOL_URL = "https://detail.zol.com.cn/1361/1360050/param.shtml"
SUNING_URL = "https://product.suning.com/0071619978/12446931923.html"
PAGE_URL = f"{ZOL_URL} ； {SUNING_URL}"
SITE = "中关村在线；苏宁易购"
REMARK = f"三方；苏宁 {SUNING_URL}"
FIELDS = [
    ("配置参数", "接口", "8个千兆电口+2个千兆光口"),
    ("规格", "产品尺寸", "40*263*44毫米"),
    ("规格", "净重量（不含外包装）", "3.45千克"),
]
BASIS = (
    "官网 2022 彩页产品系列有 VPN1000-ME，没有该型号硬件列。"
    "功能价值表没有写明只适用于本型号，不抄。"
    f"ZOL 参数页 {ZOL_URL} 打开后正文是迪普科技VPN1000-ME，接口是 8个千兆电口+2个千兆光口。"
    f"苏宁页 {SUNING_URL} 打开后型号是 VPN1000-ME，产品尺寸 40*263*44毫米，净重量 3.45千克。"
    "两份三方同一栏没有对不上。44毫米没有写成 U，没有改 rack_units。"
    "来源标三方、低置信。规格来源留下两页完整地址。没有并进 VPN1000-MS。"
)
NET_GUARD = {44720: 11, 44721: 11}


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_vpn1000_me_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def apply(db: Session) -> None:
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47894:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47894:
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    item = db.query(SecurityDevice).filter(SecurityDevice.standard_id == STANDARD_ID).one()
    if (
        item.manufacturer != BRAND or item.model != MODEL or item.alias
        or item.spec_product_id != SPEC_ID or item.spec_match_method != "三方"
        or item.source_url != ZOL_URL or item.is_archived
    ):
        raise RuntimeError((item.model, item.alias, item.spec_product_id, item.spec_match_method, item.source_url))
    if item.rack_units is None or float(item.rack_units) != 1:
        raise RuntimeError(item.rack_units)
    if float(item.original_price) != 8000 or item.template_id != "T-FW-ENTRY":
        raise RuntimeError((item.original_price, item.template_id))
    product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == SPEC_ID).one()
    if (
        product.model != MODEL or product.field_count != 3 or product.source != "三方"
        or product.channel_type != "三方" or product.channel_note != "低置信" or product.page_url != ZOL_URL
    ):
        raise RuntimeError((product.model, product.field_count, product.source, product.page_url))
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).order_by(DeviceSpecField.sort_order).all()
    if [(row.section, row.field_name, row.field_value) for row in fields] != FIELDS:
        raise RuntimeError([(row.section, row.field_name, row.field_value) for row in fields])
    other_47894 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47894).one()
    if other_47894.field_count != 7 or other_47894.model != "IDS2400-FE1-GE2":
        raise RuntimeError((other_47894.field_count, other_47894.model))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_other = {
        row.standard_id: (row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price, row.template_id, row.source_url)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id != STANDARD_ID).all()
    }
    before_specs = {
        row.id: (row.field_count, row.model, row.page_url, row.source, row.channel_type, row.remark)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id != SPEC_ID).all()
    }
    before_fields = {
        row.id: (row.product_id, row.section, row.field_name, row.field_value)
        for row in db.query(DeviceSpecField).all()
    }
    dump_database()
    item.source_url = PAGE_URL
    product.page_url = PAGE_URL
    product.site = SITE
    product.remark = REMARK
    db.flush()
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    item = db.query(SecurityDevice).filter(SecurityDevice.standard_id == STANDARD_ID).one()
    if item.model != MODEL or item.alias or item.spec_product_id != SPEC_ID or item.spec_match_method != "三方":
        raise RuntimeError((item.model, item.alias, item.spec_product_id, item.spec_match_method))
    if item.source_url != PAGE_URL or SUNING_URL not in item.source_url:
        raise RuntimeError(item.source_url)
    if float(item.original_price) != 8000 or item.template_id != "T-FW-ENTRY" or float(item.rack_units) != 1:
        raise RuntimeError("price or rack")
    product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == SPEC_ID).one()
    if product.model != MODEL or product.field_count != 3 or product.source != "三方" or product.channel_note != "低置信":
        raise RuntimeError((product.model, product.source, product.channel_note))
    if product.page_url != PAGE_URL or SUNING_URL not in (product.page_url or "") or SUNING_URL not in (product.remark or ""):
        raise RuntimeError((product.page_url, product.remark))
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).order_by(DeviceSpecField.sort_order).all()
    if [(row.section, row.field_name, row.field_value) for row in fields] != FIELDS:
        raise RuntimeError("fields changed")
    for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id != STANDARD_ID).all():
        if (row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price, row.template_id, row.source_url) != before_other[row.standard_id]:
            raise RuntimeError(("other device", row.standard_id))
    for spec_id, old in before_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url, product.source, product.channel_type, product.remark) != old:
            raise RuntimeError(("existing spec", spec_id))
    for field_id, old in before_fields.items():
        field = db.query(DeviceSpecField).filter(DeviceSpecField.id == field_id).one()
        if (field.product_id, field.section, field.field_name, field.field_value) != old:
            raise RuntimeError(("field", field_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47894:
        raise RuntimeError("spec id after")
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, third_ws, summary = wb["明细"], wb["三方来源"], wb["汇总"]
    if detail.cell(557, 2).value != STANDARD_ID or detail.cell(557, 4).value != MODEL:
        raise RuntimeError("detail row")
    if detail.cell(557, 5).value != "三方" or detail.cell(557, 8).value != ZOL_URL:
        raise RuntimeError("detail before")
    if detail.cell(601, 2).value != "SEC-00635" or detail.cell(602, 2).value:
        raise RuntimeError("detail tail")
    if third_ws.cell(42, 2).value != STANDARD_ID or third_ws.cell(42, 6).value != ZOL_URL:
        raise RuntimeError("third row")
    if third_ws.cell(43, 2).value != "SEC-00607" or third_ws.cell(44, 2).value:
        raise RuntimeError("third tail")
    if (
        summary.cell(131, 2).value != 0 or summary.cell(132, 2).value != 0
        or summary.cell(133, 2).value != 2 or summary.cell(134, 2).value != 0
        or summary.cell(135, 2).value != 48 or summary.cell(136, 2).value != 0
        or summary.cell(137, 2).value != 0 or summary.cell(139, 2).value != 601
    ):
        raise RuntimeError("summary before")
    _put(detail, 557, 8, PAGE_URL)
    _put(detail, 557, 12, BASIS)
    _put(detail, 557, 15, SITE)
    _put(third_ws, 42, 5, SITE)
    _put(third_ws, 42, 6, PAGE_URL)
    _put(third_ws, 42, 8, BASIS)
    if detail.cell(557, 8).value != PAGE_URL or SUNING_URL not in str(detail.cell(557, 12).value):
        raise RuntimeError("detail after")
    if detail.cell(601, 2).value != "SEC-00635" or detail.cell(602, 2).value:
        raise RuntimeError("detail end")
    if third_ws.cell(42, 6).value != PAGE_URL or SUNING_URL not in str(third_ws.cell(42, 8).value):
        raise RuntimeError("third after")
    if summary.cell(133, 2).value != 2 or summary.cell(135, 2).value != 48 or summary.cell(139, 2).value != 601:
        raise RuntimeError("summary after")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 601)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    write_excel()
    print("corrected", STANDARD_ID, MODEL, SPEC_ID, SUNING_URL)


if __name__ == "__main__":
    main()

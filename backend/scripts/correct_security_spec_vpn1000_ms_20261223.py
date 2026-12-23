"""改正 SEC-00583：官网彩页型号 VPN1000-MS，库内空格写法改名，规格仍用已写入的 ZOL 页。"""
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
STANDARD_ID = "SEC-00583"
BRAND = "迪普/Dptech"
OLD_MODEL = "VPN 1000-MS"
NEW_MODEL = "VPN1000-MS"
SPEC_ID = 47892
ZOL_URL = "https://detail.zol.com.cn/1361/1360046/param.shtml"
OFFICIAL_URL = "https://www.dptech.com/uploadfile/2022/0429/20220429110840607.pdf"
INTERFACE = "5个千兆电口，1个USB（支持无线4G）"
BASIS = (
    "官网 2022 彩页产品系列写的是 VPN1000-MS，没有该型号硬件列。"
    "库内型号 VPN 1000-MS 与官网写法只差空格，算写法偏差。"
    "按官网型号改名为 VPN1000-MS，原型号 VPN 1000-MS 录为别名。"
    "规格仍用已经写入的 ZOL 页，接口保持「5个千兆电口，1个USB（支持无线4G）」。"
    "不要按三方页另改字段，也不要补其它字段。来源仍标三方、低置信。"
    "参数页不是官网，改名依据是官网彩页上的型号写法。"
    "没有并进 VPN 1000-GS、VPN 1000-TA 或 VPN 1000-TM。"
)
NET_GUARD = {44720: 11, 44721: 11}


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_vpn1000_ms_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47892:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47892:
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    item = db.query(SecurityDevice).filter(SecurityDevice.standard_id == STANDARD_ID).one()
    if (
        item.manufacturer != BRAND or item.model != OLD_MODEL or item.alias
        or item.spec_product_id != SPEC_ID or item.spec_match_method != "三方"
        or item.source_url != ZOL_URL or item.is_archived
    ):
        raise RuntimeError((item.model, item.alias, item.spec_product_id, item.spec_match_method))
    if item.rack_units is None or float(item.rack_units) != 1:
        raise RuntimeError(item.rack_units)
    if float(item.original_price) != 134000 or item.template_id != "T-FW-HIGH":
        raise RuntimeError((item.original_price, item.template_id))
    occupied = db.query(SecurityDevice).filter(
        SecurityDevice.model == NEW_MODEL, SecurityDevice.standard_id != STANDARD_ID,
    ).all()
    if occupied:
        raise RuntimeError("occupied")
    product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == SPEC_ID).one()
    if (
        product.model != OLD_MODEL or product.field_count != 1 or product.source != "三方"
        or product.channel_type != "三方" or product.channel_note != "低置信" or product.page_url != ZOL_URL
    ):
        raise RuntimeError((product.model, product.field_count, product.source, product.page_url))
    field = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).one()
    if field.field_name != "接口" or field.field_value != INTERFACE or field.section != "配置参数":
        raise RuntimeError((field.field_name, field.field_value))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_other = {
        row.standard_id: (row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id != STANDARD_ID).all()
    }
    before_specs = {
        row.id: (row.field_count, row.model, row.page_url, row.source, row.channel_type)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id != SPEC_ID).all()
    }
    before_fields = {
        row.id: (row.product_id, row.section, row.field_name, row.field_value)
        for row in db.query(DeviceSpecField).all()
    }
    dump_database()
    item.model = NEW_MODEL
    item.alias = OLD_MODEL
    item.spec_match_method = "写法偏差改名"
    product.model = NEW_MODEL
    product.remark = "写法偏差改名"
    db.flush()
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    item = db.query(SecurityDevice).filter(SecurityDevice.standard_id == STANDARD_ID).one()
    if item.model != NEW_MODEL or item.alias != OLD_MODEL or item.spec_product_id != SPEC_ID:
        raise RuntimeError((item.model, item.alias, item.spec_product_id))
    if item.spec_match_method != "写法偏差改名" or item.source_url != ZOL_URL:
        raise RuntimeError((item.spec_match_method, item.source_url))
    if float(item.original_price) != 134000 or item.template_id != "T-FW-HIGH" or float(item.rack_units) != 1:
        raise RuntimeError("price or rack")
    if item.source_level:
        raise RuntimeError(item.source_level)
    product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == SPEC_ID).one()
    if product.model != NEW_MODEL or product.field_count != 1 or product.source != "三方" or product.channel_note != "低置信":
        raise RuntimeError((product.model, product.source, product.channel_note))
    if product.page_url != ZOL_URL:
        raise RuntimeError(product.page_url)
    field = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).one()
    if field.field_value != INTERFACE:
        raise RuntimeError(field.field_value)
    for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id != STANDARD_ID).all():
        if (row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price, row.template_id) != before_other[row.standard_id]:
            raise RuntimeError(("other device", row.standard_id))
    for spec_id, old in before_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url, product.source, product.channel_type) != old:
            raise RuntimeError(("existing spec", spec_id))
    for field_id, old in before_fields.items():
        field = db.query(DeviceSpecField).filter(DeviceSpecField.id == field_id).one()
        if (field.product_id, field.section, field.field_name, field.field_value) != old:
            raise RuntimeError(("field", field_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47892:
        raise RuntimeError("spec id after")
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, summary = wb["明细"], wb["参数明细"], wb["三方来源"], wb["汇总"]
    if detail.cell(549, 2).value != STANDARD_ID or detail.cell(549, 4).value != OLD_MODEL:
        raise RuntimeError("detail row")
    if detail.cell(549, 5).value != "三方" or detail.cell(551, 2).value != "SEC-00585" or detail.cell(552, 2).value:
        raise RuntimeError("detail tail")
    if summary.cell(122, 2).value != 1 or summary.cell(126, 2).value != 0 or summary.cell(128, 2).value != 551:
        raise RuntimeError("summary before")
    if third_ws.cell(41, 2).value != STANDARD_ID or params.cell(1034, 2).value != STANDARD_ID:
        raise RuntimeError("sheet tail")
    _put(detail, 549, 5, "写法偏差改名")
    _put(detail, 549, 6, NEW_MODEL)
    _put(detail, 549, 7, OLD_MODEL)
    _put(detail, 549, 12, BASIS)
    _put(detail, 549, 13, "低")
    _put(detail, 549, 14, "三方")
    _put(detail, 549, 15, "中关村在线")
    _put(summary, 126, 2, 1)
    _put(third_ws, 41, 4, NEW_MODEL)
    _put(third_ws, 41, 8, BASIS)
    _put(params, 1034, 4, NEW_MODEL)
    _put(params, 1034, 5, "写法偏差改名")
    if detail.cell(549, 5).value != "写法偏差改名" or detail.cell(549, 6).value != NEW_MODEL or detail.cell(549, 7).value != OLD_MODEL:
        raise RuntimeError("detail after")
    if detail.cell(551, 2).value != "SEC-00585" or detail.cell(552, 2).value:
        raise RuntimeError("detail end")
    if summary.cell(122, 2).value != 1 or summary.cell(126, 2).value != 1:
        raise RuntimeError("summary after")
    if params.cell(1034, 8).value != INTERFACE:
        raise RuntimeError("param field")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 551)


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
    print("corrected", STANDARD_ID, NEW_MODEL, SPEC_ID, OFFICIAL_URL)


if __name__ == "__main__":
    main()

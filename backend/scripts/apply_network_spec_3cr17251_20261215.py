"""按负责人确认，把 NET-00049 3CR17251-91 写成三方低置信规格。

不改价格和 template_id，不改型号，不抄 24 口图注。
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
DATE = "2026-12-15"
PAGE = "https://www.ebay.com/itm/146693164786"
BASIS = "负责人确认按 eBay 页面写入。型号保持 3CR17251-91。48 是总端口数，页面没有拆下行口和上行口。高度 1.73 英寸记为 1U。未抄手册图注里的 24 口，也未补截图没有的 44+4 口、交换容量或 PoE。未写价格，电源只记 AC。"
FIELDS = [
    ("端口", "Number of Ports", "48"),
    ("端口", "Model Number", "3CR17251-91"),
    ("外形", "Item Dimensions - H x W x D (IN)", "1.73 x 17.32 x 16.54"),
    ("外形", "Airflow", "N/A"),
    ("外形", "Item Weight (LBS)", "11.02"),
    ("电气", "Power Source Type", "AC"),
]
FONT = Font(name="Arial", size=10)
HEADER_FONT = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
WRAP = Alignment(wrap_text=True, vertical="top")


def dump_database() -> None:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        [
            "pg_dump", "-Fc",
            "-h", engine.url.host or "localhost",
            "-p", str(engine.url.port or 5432),
            "-U", engine.url.username or "device_inventory_user",
            "-d", engine.url.database or "device_inventory_ai_quote_test",
            "-f", str(dest),
        ],
        check=True,
        env=env,
    )
    print("backup", dest)


def apply() -> dict:
    db = SessionLocal()
    try:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00049").one()
        if device.model != "3CR17251-91":
            raise RuntimeError(f"型号已变化: {device.model}")
        if device.spec_product_id:
            raise RuntimeError("NET-00049 已有规格，不重做")
        template_id = device.template_id
        original_price = device.original_price
        dump_database()
        spec = DeviceSpecProduct(
            batch="网络规格补采20261215-3CR17251",
            manufacturer=device.manufacturer,
            series=device.series,
            model=device.model,
            device_category="网络",
            collection_result="已提取",
            field_count=len(FIELDS),
            site="eBay",
            page_url=PAGE,
            collect_date=DATE,
            channel_type="三方",
            channel_note="三方 低置信",
            remark=BASIS,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(FIELDS):
            db.add(DeviceSpecField(
                product_id=spec.id,
                section=section,
                field_name=name,
                field_value=value,
                sort_order=index,
            ))
        device.spec_product_id = spec.id
        device.spec_match_method = "三方页面/型号精确匹配"
        device.source_url = PAGE
        device.source_level = "C"
        device.rack_units = 1
        device.downlink_ports = None
        device.uplink_ports = None
        device.spec_summary = "48 口；1.73 x 17.32 x 16.54 英寸；11.02 磅；电源 AC"
        if device.template_id != template_id or device.original_price != original_price:
            raise RuntimeError("价格或模板被改动")
        if device.model != "3CR17251-91":
            raise RuntimeError("型号被改动")
        db.commit()
        return {
            "manufacturer": device.manufacturer,
            "template_id": template_id,
            "original_price": original_price,
            "field_count": len(FIELDS),
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _cell(ws, row, col, value):
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP
    return cell


def update_excel(info: dict) -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    found = None
    for row in range(2, detail.max_row + 1):
        if detail.cell(row, 2).value == "NET-00049":
            found = row
            break
    if found is None:
        raise SystemExit("映射表里没有 NET-00049")
    _cell(detail, found, 5, "三方")
    _cell(detail, found, 6, "3CR17251-91")
    _cell(detail, found, 8, PAGE)
    _cell(detail, found, 10, info["field_count"])
    _cell(detail, found, 11, "48 口；1.73 x 17.32 x 16.54 英寸；11.02 磅；电源 AC")
    _cell(detail, found, 12, BASIS)
    _cell(detail, found, 13, "低")
    _cell(detail, found, 14, "三方")
    _cell(detail, found, 15, "eBay")
    _cell(detail, found, 16, "")

    pending = wb["待核"]
    for row in range(pending.max_row, 1, -1):
        if pending.cell(row, 2).value == "NET-00049":
            pending.delete_rows(row)
    params = wb["参数明细"]
    third = wb["三方来源"]
    for section, name, value in FIELDS:
        row = params.max_row + 1
        for col, cell_value in enumerate(["网络", "NET-00049", info["manufacturer"], "3CR17251-91", "三方", section, name, value], 1):
            _cell(params, row, col, cell_value)
    row = third.max_row + 1
    for col, cell_value in enumerate(["网络", "NET-00049", info["manufacturer"], "3CR17251-91", "eBay", PAGE, "低", BASIS], 1):
        _cell(third, row, col, cell_value)
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third.auto_filter.ref = f"A1:H{third.max_row}"
    pending.auto_filter.ref = f"A1:F{max(2, pending.max_row)}"
    summary = wb["汇总"]
    summary["A20"] = "NET-00049 3CR17251-91 已按负责人确认的 eBay 页面改为三方。型号、价格和 template_id 未改。48 口没有拆成下行口或上行口。"
    summary["A20"].font = FONT
    summary["A20"].alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    info = apply()
    update_excel(info)
    print("wrote", info)


if __name__ == "__main__":
    main()

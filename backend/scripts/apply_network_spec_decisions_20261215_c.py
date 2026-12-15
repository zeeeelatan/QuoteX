"""负责人确认的 9 条网络型号决定（2026-12-15）。

只动 NET-00052、00053、00054、00055、00056、00058、00069、00081、00095。
不改 original_price 和 template_id。不给改名的两台写规格。
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
PAGE = "https://www.a10networks.com/news/press-releases/a10-expands-thunder-portfolio-with-low-latency-solution-for-financial-applications-and-entry-level-application-delivery-controllers/"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")

DELETES = {
    "NET-00052": (
        "SuperStack 3 Switch 3800(3C17400)",
        "负责人确认软删除。停售清单写 3C17400 为 SuperStack 3 Switch 3824，不是 3800。不要并入别的 3800，也不要新建 3824。",
    ),
    "NET-00053": (
        "SuperStack 3 Switch 3800(3C17401)",
        "负责人确认软删除。停售清单写 3C17401 为 SuperStack 3 Switch 3812，不是 3800。",
    ),
    "NET-00054": (
        "SuperStack 3 Switch 4226(3C17300A)",
        "负责人确认软删除。停售清单写 3C17300A 为 Switch 4200 26-Port，不带 A 的 3C17300 才是 4226T。",
    ),
    "NET-00055": (
        "SuperStack 3 Switch 4228(3C17304A)",
        "负责人确认软删除。停售清单写 3C17304A 为 Switch 4200 28-Port，不带 A 的 3C17304 才是 4228G。",
    ),
    "NET-00056": (
        "SuperStack 3 Switch 4250(3C17302A)",
        "负责人确认软删除。停售清单写 3C17302A 为 Switch 4200 50-Port，不带 A 的 3C17302 才是 4250T。",
    ),
    "NET-00081": (
        "3CRWE60092A-A1",
        "负责人确认软删除。停售清单有 3CRWE60092A 和 3CRWE60092A-E1，没有 3CRWE60092A-A1。",
    ),
}

RENAMES = {
    "NET-00058": {
        "old": "SuperStack 3 Switch 4400(3C17210)",
        "new": "Switch 4400 FX(3C17210)",
        "template_id": "T-SW-AGG-10G",
    },
    "NET-00069": {
        "old": "Switch 4400(3C17205)",
        "new": "Switch 4400 PWR(3C17205)",
        "template_id": "T-SW-AGG-10G",
    },
}

UNTOUCHED = [
    "NET-00094", "NET-00096", "NET-00097", "NET-00098", "NET-00102", "NET-00103",
]

FIELDS = [
    ("性能", "Performance", "15 Gbps of application throughput"),
    ("外形", "Specification highlights", "1 RU"),
]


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


def snap(device: NetworkDevice) -> tuple:
    return (
        device.model,
        device.alias or "",
        bool(device.is_archived),
        device.spec_product_id,
        device.template_id,
        device.original_price,
        device.rack_units,
        device.switching_cap_gbps,
        device.archive_reason or "",
    )


def apply(db) -> dict:
    ids = [*DELETES, *RENAMES, "NET-00095", *UNTOUCHED]
    devices = {
        sid: db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()
        for sid in ids
    }
    before = {sid: snap(devices[sid]) for sid in ids}
    for sid, (model, _) in DELETES.items():
        if devices[sid].model != model or devices[sid].is_archived or devices[sid].spec_product_id:
            raise RuntimeError(f"{sid} 已变化，不软删除")
    for sid, spec in RENAMES.items():
        device = devices[sid]
        if device.model != spec["old"] or (device.alias or "").strip() or device.spec_product_id:
            raise RuntimeError(f"{sid} 已变化，不改名")
        if device.template_id != spec["template_id"]:
            raise RuntimeError(f"{sid} template_id 已不是 {spec['template_id']}")
    thunder = devices["NET-00095"]
    if thunder.model != "Thunder-1040 ADC" or thunder.template_id != "T-LB-MID" or thunder.spec_product_id:
        raise RuntimeError("NET-00095 已变化")
    dump_database()

    for sid, (_, reason) in DELETES.items():
        device = devices[sid]
        device.is_archived = True
        device.archive_reason = reason
        if not reason.startswith("负责人确认软删除"):
            raise RuntimeError(sid)

    for sid, spec in RENAMES.items():
        device = devices[sid]
        device.alias = spec["old"]
        device.model = spec["new"]
        if device.spec_product_id:
            raise RuntimeError(f"{sid} 不应有规格")

    spec = DeviceSpecProduct(
        batch="网络规格补采20261215-确认",
        manufacturer=thunder.manufacturer,
        series=thunder.series,
        model=thunder.model,
        device_category="网络",
        collection_result="已提取",
        field_count=len(FIELDS),
        site="A10 Networks",
        page_url=PAGE,
        collect_date="2026-12-15",
        channel_type="官网",
        channel_note="官网 新闻稿",
        remark="只写新闻稿里的 15 Gbps 和 1 RU。没有写 5x1GbE、4x10GbE、处理器和 SSL，也没有抄彩页。15 Gbps 没有写入 switching_cap_gbps。",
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
    thunder.spec_product_id = spec.id
    thunder.spec_match_method = "官网新闻稿/型号精确匹配"
    thunder.source_url = PAGE
    thunder.source_level = "A"
    thunder.rack_units = 1
    thunder.switching_cap_gbps = None
    thunder.spec_summary = "新闻稿：15 Gbps application throughput；1 RU"

    for sid in ids:
        device = devices[sid]
        if device.template_id != before[sid][4] or device.original_price != before[sid][5]:
            raise RuntimeError(f"{sid} 价格或模板被改动")
    for sid in UNTOUCHED:
        if snap(devices[sid]) != before[sid]:
            raise RuntimeError(f"{sid} 不应改")
    if thunder.model != "Thunder-1040 ADC" or thunder.switching_cap_gbps is not None:
        raise RuntimeError("Thunder-1040 的型号或交换容量被改动")
    if devices["NET-00058"].model != "Switch 4400 FX(3C17210)":
        raise RuntimeError("NET-00058 改名结果不对")
    if devices["NET-00069"].model != "Switch 4400 PWR(3C17205)":
        raise RuntimeError("NET-00069 改名结果不对")
    db.commit()
    return {
        "manufacturer": thunder.manufacturer,
        "delete_manufacturers": {sid: devices[sid].manufacturer for sid in DELETES},
    }


def _put(ws, row, col, value):
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel(info: dict) -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 101 or detail.cell(2, 2).value != "NET-00001":
        raise SystemExit("明细表不是当前这份，停止")
    targets = {*DELETES, *RENAMES, "NET-00095"}
    seen = set()
    for row in range(2, detail.max_row + 1):
        sid = detail.cell(row, 2).value
        if sid not in targets:
            continue
        seen.add(sid)
        if sid in DELETES:
            _put(detail, row, 5, "删除")
            _put(detail, row, 12, DELETES[sid][1])
            _put(detail, row, 16, "")
        elif sid in RENAMES:
            spec = RENAMES[sid]
            _put(detail, row, 5, "写法偏差改名")
            _put(detail, row, 6, spec["new"])
            _put(detail, row, 7, spec["old"])
            _put(detail, row, 12, f"负责人确认改名为 {spec['new']}，原型号追加别名。不建规格页，不抄其他 4400 的规格。")
            _put(detail, row, 13, "高")
        else:
            _put(detail, row, 5, "完全匹配")
            _put(detail, row, 8, PAGE)
            _put(detail, row, 10, 2)
            _put(detail, row, 11, "新闻稿：15 Gbps application throughput；1 RU")
            _put(detail, row, 12, "只写新闻稿里的两句。15 Gbps 留在规格文本，switching_cap_gbps 留空。没有写 5x1GbE、4x10GbE、处理器和 SSL。")
            _put(detail, row, 13, "高")
            _put(detail, row, 14, "官网")
            _put(detail, row, 15, "A10 Networks")
            _put(detail, row, 16, "")
    if seen != targets:
        raise SystemExit(f"明细里缺行: {targets - seen}")

    deleted = wb["删除"]
    for sid, (model, reason) in DELETES.items():
        row = deleted.max_row + 1
        for col, value in enumerate(["网络", sid, info["delete_manufacturers"][sid], model, reason, reason], 1):
            _put(deleted, row, col, value)

    params = wb["参数明细"]
    for section, name, value in FIELDS:
        row = params.max_row + 1
        for col, cell in enumerate(["网络", "NET-00095", info["manufacturer"], "Thunder-1040 ADC", "完全匹配", section, name, value], 1):
            _put(params, row, col, cell)

    pending = wb["待核"]
    for row in range(pending.max_row, 1, -1):
        if pending.cell(row, 2).value in targets:
            pending.delete_rows(row)
    for row in range(2, pending.max_row + 1):
        if pending.cell(row, 2).value in {"NET-00094", "NET-00096", "NET-00097", "NET-00098", "NET-00102", "NET-00103"}:
            continue
    kept = {pending.cell(row, 2).value for row in range(2, pending.max_row + 1)}
    for sid in ("NET-00094", "NET-00096", "NET-00097", "NET-00098", "NET-00102", "NET-00103"):
        if sid not in kept:
            raise SystemExit(f"待核表丢掉了 {sid}")
    wb.save(EXCEL)
    print("excel", EXCEL)


def main() -> None:
    db = SessionLocal()
    try:
        info = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(info)


if __name__ == "__main__":
    main()

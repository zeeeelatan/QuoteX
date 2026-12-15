"""按负责人确认处理 14 条 F5 后缀型号。

六条保持仍未找到。七条复制已写入的基础平台规格，不改基础行。
BIG-LTM-8900-R 并入 NET-00319 的别名并归档。不改 original_price 和 template_id。
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
NOTE = "负责人确认按基础平台列写入"
MERGE_REASON = "并入 BIG-LTM-8900（NET-00319）"
COPIES = [
    ("NET-00214", "BIG-EGW-1600-4G-R", "NET-00285", "BIG-LTM-1600", "这是 1600 平台列，没有用 BIG-GTM-1600。"),
    ("NET-00286", "BIG-LTM-1600-2G-R", "NET-00285", "BIG-LTM-1600", "后缀写 2G，手册内存是 4 GB，按手册写入 4 GB，没有改成 2 GB。"),
    ("NET-00287", "BIG-LTM-1600-4GB-R", "NET-00285", "BIG-LTM-1600", "这是 1600 平台列，没有用 BIG-GTM-1600。"),
    ("NET-00300", "BIG-LTM-3600-4G-R", "NET-00299", "BIG-LTM-3600", "用 BIG-LTM-3600 的平台列，没有用 GTM-3600。"),
    ("NET-00303", "BIG-LTM-3900-8G-R", "NET-00302", "BIG-LTM-3900", "用 BIG-LTM-3900 的平台列，没有用 GTM-3900。"),
    ("NET-00313", "BIG-LTM-6900-8GB-R", "NET-00312", "BIG-LTM-6900", "用 BIG-LTM-6900 的平台列。"),
    ("NET-00338", "BIG-WBA-3600-4G-R", "NET-00299", "BIG-LTM-3600", "没有单独的 WBA 列，复制 3600 平台列，没有另编 WebAccelerator 吞吐。"),
]
KEEP = [
    ("NET-00264", "BIG-520-FG"),
    ("NET-00265", "BIG-520-LB"),
    ("NET-00288", "BIG-LTM-1600ER"),
    ("NET-00289", "BIG-LTM-1600-RS"),
    ("NET-00292", "BIG-LTM-2400-RS"),
    ("NET-00301", "BIG-LTM-3600-RS"),
]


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


def fields_of(db: Session, product_id: int) -> list[DeviceSpecField]:
    return db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product_id).order_by(DeviceSpecField.sort_order).all()


def text_of(rows: list[DeviceSpecField]) -> str:
    return "\n".join(f"{row.field_name}={row.field_value}" for row in rows)


def snap(device: NetworkDevice) -> tuple:
    return (device.model, device.template_id, device.original_price, device.spec_product_id,
            device.alias or "", device.is_archived, device.archive_reason or "", device.rack_units)


def apply(db: Session) -> dict:
    sources = {}
    for _, _, source_id, source_model, _ in COPIES:
        if source_id in sources:
            continue
        device = one(db, source_id)
        if device.model != source_model or not device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{source_id} 不是可复制的基础行")
        sources[source_id] = device
    gtm = one(db, "NET-00219")
    if gtm.model != "BIG-GTM-1600" or not gtm.spec_product_id:
        raise RuntimeError("GTM-1600 状态不对")
    base_8900 = one(db, "NET-00319")
    extra = one(db, "NET-00320")
    if base_8900.model != "BIG-LTM-8900" or not base_8900.spec_product_id or extra.model != "BIG-LTM-8900-R":
        raise RuntimeError("8900 并入对象不对")
    if extra.spec_product_id or extra.is_archived:
        raise RuntimeError("8900-R 已经有规格或已归档")
    targets = {}
    for standard_id, model, _, _, _ in COPIES:
        device = one(db, standard_id)
        if device.model != model or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{standard_id} 不能写入")
        targets[standard_id] = device
    for standard_id, model in KEEP:
        device = one(db, standard_id)
        if device.model != model or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{standard_id} 不应再改")
    frozen = {sid: snap(one(db, sid)) for sid in ["NET-00219", "NET-00319"] + [sid for sid, _ in KEEP]}
    source_fields = {sid: text_of(fields_of(db, device.spec_product_id)) for sid, device in sources.items()}
    source_counts = {sid: source_fields[sid].count("\n") + 1 for sid in source_fields}
    if "RAM=4 GB" not in source_fields["NET-00285"] or "4 x 10/100/1000" not in source_fields["NET-00285"]:
        raise RuntimeError("1600 基础列不对")
    if "8 x 10/100/1000" not in source_fields["NET-00299"] or "4 x 1000Base-X" in source_fields["NET-00299"]:
        raise RuntimeError("3600 基础列不对")
    if "RAM=8 GB" not in source_fields["NET-00302"] or "4 x 1000Base-X" not in source_fields["NET-00302"]:
        raise RuntimeError("3900 基础列不对")
    if "16 x 10/100/1000" not in source_fields["NET-00312"] or "RAM=8 GB" not in source_fields["NET-00312"]:
        raise RuntimeError("6900 基础列不对")
    prices = {sid: (device.template_id, device.original_price) for sid, device in {**targets, "NET-00320": extra, "NET-00319": base_8900}.items()}
    dump_database()
    written = {}
    for standard_id, model, source_id, _, extra_note in COPIES:
        source = sources[source_id]
        source_spec = db.get(DeviceSpecProduct, source.spec_product_id)
        device = targets[standard_id]
        spec = DeviceSpecProduct(
            batch="网络规格补采20261215-负责人确认",
            manufacturer=device.manufacturer,
            series=device.series,
            model=device.model,
            device_category="网络",
            collection_result="已提取",
            field_count=source_counts[source_id],
            site=source_spec.site,
            page_url=source_spec.page_url,
            collect_date="2026-12-15",
            channel_type="官网",
            channel_note=NOTE,
            remark=f"{NOTE}。复制 {source.model}（{source.standard_id}）已写入的规格，没有改基础行。{extra_note}",
            pdf_filename=source_spec.pdf_filename,
        )
        db.add(spec)
        db.flush()
        for row in fields_of(db, source.spec_product_id):
            db.add(DeviceSpecField(
                product_id=spec.id, section=row.section, field_name=row.field_name,
                field_value=row.field_value, sort_order=row.sort_order,
            ))
        device.spec_product_id = spec.id
        device.spec_match_method = source.spec_match_method
        device.source_level = source.source_level
        device.source_url = source.source_url
        device.evidence_file = source.evidence_file
        device.spec_summary = source.spec_summary
        device.rack_units = source.rack_units
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
        written[standard_id] = spec
    base_8900.alias = f"{base_8900.alias}; BIG-LTM-8900-R" if base_8900.alias else "BIG-LTM-8900-R"
    extra.is_archived = True
    extra.archive_reason = MERGE_REASON
    for standard_id, _, source_id, _, _ in COPIES:
        device = one(db, standard_id)
        template_id, original_price = prices[standard_id]
        if device.template_id != template_id or device.original_price != original_price or device.model != dict((sid, model) for sid, model, _, _, _ in COPIES)[standard_id]:
            raise RuntimeError(f"{standard_id} 价格、模板或型号被改")
        db.flush()
        copied = text_of(fields_of(db, device.spec_product_id))
        if copied != source_fields[source_id]:
            raise RuntimeError(f"{standard_id} 没有整列复制 copied={len(copied)} source={len(source_fields[source_id])} id={device.spec_product_id}")
        if text_of(fields_of(db, sources[source_id].spec_product_id)) != source_fields[source_id]:
            raise RuntimeError(f"{source_id} 基础规格被改")
    if "RAM=4 GB" not in text_of(fields_of(db, one(db, "NET-00286").spec_product_id)) or "2 GB" in text_of(fields_of(db, one(db, "NET-00286").spec_product_id)):
        raise RuntimeError("2G 后缀被写成了 2 GB")
    if one(db, "NET-00214").source_url == gtm.source_url and sources["NET-00285"].source_url != gtm.source_url:
        pass
    if written["NET-00214"].pdf_filename != db.get(DeviceSpecProduct, sources["NET-00285"].spec_product_id).pdf_filename:
        raise RuntimeError("1600 后缀没有用 LTM-1600 的规格书")
    if "3600" not in (written["NET-00338"].pdf_filename or ""):
        raise RuntimeError("WBA 没有用 3600 平台手册")
    for sid, before in frozen.items():
        if sid == "NET-00319":
            device = one(db, sid)
            if (device.model, device.template_id, device.original_price, device.spec_product_id, device.is_archived, device.rack_units) != (before[0], before[1], before[2], before[3], before[5], before[7]):
                raise RuntimeError("NET-00319 除别名外被改")
            if device.alias != "BIG-LTM-8900-R":
                raise RuntimeError(f"别名不对: {device.alias}")
            if text_of(fields_of(db, device.spec_product_id)) != text_of(fields_of(db, before[3])):
                raise RuntimeError("8900 基础规格被改")
            continue
        if snap(one(db, sid)) != before:
            raise RuntimeError(f"{sid} 不应改")
    if extra.archive_reason != MERGE_REASON or "软删除" in extra.archive_reason:
        raise RuntimeError("归档原因不对")
    if extra.template_id != prices["NET-00320"][0] or extra.original_price != prices["NET-00320"][1]:
        raise RuntimeError("归档行的价格或模板被改")
    db.commit()
    return {"counts": source_counts, "pdf": {sid: spec.pdf_filename for sid, spec in written.items()},
            "url": {sid: spec.page_url for sid, spec in written.items()}}


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel(meta: dict) -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 231 or detail.cell(2, 2).value != "NET-00001" or detail.cell(231, 2).value != "NET-00342":
        raise SystemExit(f"明细边界不对: {detail.max_row} {detail.cell(231, 2).value}")
    kept = [detail.cell(row, col).value for row in (2, 171, 181, 231) for col in range(1, 17)]
    pending = wb["待核"]
    if pending.cell(2, 2).value != "NET-00122" or pending.max_row != 16:
        raise SystemExit("待核表被改过")
    params = wb["参数明细"]
    db = SessionLocal()
    try:
        for standard_id, model in KEEP:
            excel_row = detail.max_row + 1
            values = ["网络", standard_id, "F5/F5", model, "仍未找到", model, "", None, None, 0, None,
                      "负责人确认保持仍未找到，不改库。", None, None, None, "负责人确认保持仍未找到，不改库"]
            for col, value in enumerate(values, 1):
                _put(detail, excel_row, col, value)
        for standard_id, model, source_id, source_model, extra_note in COPIES:
            device = one(db, standard_id)
            rows = fields_of(db, device.spec_product_id)
            basis = f"{NOTE}。复制 {source_model}（{source_id}）。{extra_note}"
            excel_row = detail.max_row + 1
            values = ["网络", standard_id, "F5/F5", model, "系列级参数", model, "",
                      meta["url"][standard_id], meta["pdf"][standard_id], len(rows), device.spec_summary, basis,
                      "高", "官网", "F5", None]
            for col, value in enumerate(values, 1):
                _put(detail, excel_row, col, value)
            for row in rows:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", standard_id, "F5/F5", model, "系列级参数", row.section, row.field_name, row.field_value], 1):
                    _put(params, excel_row, col, cell)
        excel_row = detail.max_row + 1
        values = ["网络", "NET-00320", "F5/F5", "BIG-LTM-8900-R", "并入别名", "BIG-LTM-8900", "BIG-LTM-8900-R",
                  None, None, 0, "并入 BIG-LTM-8900（NET-00319）", MERGE_REASON, "高", "官网", "F5", None]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        alias = wb["并入别名"]
        excel_row = alias.max_row + 1
        for col, cell in enumerate(["网络", "NET-00320", "BIG-LTM-8900-R", "BIG-LTM-8900", "NET-00319", "BIG-LTM-8900-R", MERGE_REASON], 1):
            _put(alias, excel_row, col, cell)
    finally:
        db.close()
    now = [detail.cell(row, col).value for row in (2, 171, 181, 231) for col in range(1, 17)]
    if now != kept or detail.max_row != 245 or pending.max_row != 16:
        raise SystemExit(f"前面的行被改或行数不对: {detail.max_row}")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "负责人确认：NET-00264、00265、00288、00289、00292、00301 保持仍未找到。七条容量后缀按基础平台列复制规格，2G 后缀仍写手册的 4 GB。NET-00320 并入 NET-00319，基础规格未改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    db = SessionLocal()
    try:
        meta = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(meta)
    print("copied", list(meta["pdf"]))


if __name__ == "__main__":
    main()

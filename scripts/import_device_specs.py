#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""将 pilot 规格收集 Excel 导入 device_spec_product / device_spec_field。

可重复执行：先清空两张表再全量写入。
"""
from __future__ import annotations

import sys
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from openpyxl import load_workbook  # noqa: E402
from app.database import SessionLocal, engine, Base  # noqa: E402
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField  # noqa: E402

SPEC_ROOT = ROOT / "pilot" / "规格收集清单"
HOST_FILES = [
    SPEC_ROOT / "主机设备规格收集" / "主机规格收集-联想.xlsx",
    SPEC_ROOT / "主机设备规格收集" / "主机规格收集-惠普慧与.xlsx",
    SPEC_ROOT / "主机设备规格收集" / "主机规格收集-国际商业机器.xlsx",
    SPEC_ROOT / "主机设备规格收集" / "主机规格收集-其余品牌.xlsx",
]
STORAGE_FILE = SPEC_ROOT / "存储设备规格收集" / "存储设备规格收集.xlsx"
BATCH_FILE = ROOT / "pilot" / "官网规格采集批次.xlsx"


def _s(v):
    if v is None:
        return None
    t = str(v).strip()
    return t or None


def _header_map(header):
    return {str(h).strip(): i for i, h in enumerate(header) if h}


def _cell(row, idx, default=None):
    if idx is None or idx >= len(row):
        return default
    return row[idx]


def read_spec_workbook(path: Path, device_category: str):
    """返回 products dict keyed by (category, manufacturer, model, product_code)."""
    products = {}
    wb = load_workbook(path, read_only=True, data_only=True)
    for sheet_name in wb.sheetnames:
        if sheet_name in ("PDF映射", "说明", "汇总"):
            continue
        ws = wb[sheet_name]
        header = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), None)
        if not header:
            continue
        hm = _header_map(header)
        if "设备型号" not in hm or "厂商" not in hm:
            continue
        i_batch = hm.get("批次")
        i_source = hm.get("清单来源")
        i_code = hm.get("编号")
        i_mfr = hm["厂商"]
        i_series = hm.get("设备系列")
        i_model = hm["设备型号"]
        i_result = hm.get("采集结果")
        i_site = hm.get("站点")
        i_url = hm.get("页面地址")
        i_date = hm.get("采集日期")
        i_section = hm.get("规格小节")
        i_name = hm.get("官网字段名")
        i_value = hm.get("官网字段值")
        i_channel = hm.get("渠道类型")
        i_channel_note = hm.get("渠道说明")
        i_pdf = hm.get("PDF文件名") or hm.get("规格文件")

        for row in ws.iter_rows(min_row=2, values_only=True):
            model = _s(_cell(row, i_model))
            mfr = _s(_cell(row, i_mfr))
            if not model or not mfr:
                continue
            code = _s(_cell(row, i_code)) or ""
            key = (device_category, mfr, model, code)
            result = _s(_cell(row, i_result)) or "无官方规格页"
            section = _s(_cell(row, i_section))
            name = _s(_cell(row, i_name))
            value = _s(_cell(row, i_value))

            if key not in products:
                products[key] = {
                    "batch": _s(_cell(row, i_batch)) or sheet_name,
                    "source": _s(_cell(row, i_source)),
                    "product_code": code or None,
                    "manufacturer": mfr,
                    "series": _s(_cell(row, i_series)),
                    "model": model,
                    "device_category": device_category,
                    "collection_result": result,
                    "site": _s(_cell(row, i_site)),
                    "page_url": _s(_cell(row, i_url)),
                    "collect_date": _s(_cell(row, i_date)),
                    "channel_type": _s(_cell(row, i_channel)),
                    "channel_note": _s(_cell(row, i_channel_note)),
                    "pdf_filename": _s(_cell(row, i_pdf)),
                    "fields": [],
                }
            prod = products[key]
            # Prefer 已提取 over blank / 无官方规格页 when mixed
            if result.startswith("已提取") and not prod["collection_result"].startswith("已提取"):
                prod["collection_result"] = result
                prod["site"] = _s(_cell(row, i_site)) or prod["site"]
                prod["page_url"] = _s(_cell(row, i_url)) or prod["page_url"]
                prod["collect_date"] = _s(_cell(row, i_date)) or prod["collect_date"]
                prod["channel_type"] = _s(_cell(row, i_channel)) or prod["channel_type"]
                prod["pdf_filename"] = _s(_cell(row, i_pdf)) or prod["pdf_filename"]
            if name and value and result.startswith("已提取"):
                prod["fields"].append({
                    "section": section,
                    "field_name": name,
                    "field_value": value,
                })
    wb.close()
    return products


def read_batch_missing(existing_keys: set):
    """批次中尚未写入规格表的主机型号 → 未收集。"""
    if not BATCH_FILE.exists():
        return {}
    products = {}
    wb = load_workbook(BATCH_FILE, read_only=True, data_only=True)
    for sheet_name in wb.sheetnames:
        if not sheet_name.startswith("主机-") and not sheet_name.startswith("存储-"):
            continue
        category = "主机" if sheet_name.startswith("主机-") else "存储"
        ws = wb[sheet_name]
        header = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), None)
        if not header:
            continue
        hm = _header_map(header)
        if "设备型号" not in hm or "厂商" not in hm:
            continue
        for row in ws.iter_rows(min_row=2, values_only=True):
            model = _s(_cell(row, hm["设备型号"]))
            mfr = _s(_cell(row, hm["厂商"]))
            if not model or not mfr:
                continue
            code = _s(_cell(row, hm.get("编号"))) or ""
            key = (category, mfr, model, code)
            # also match without code
            soft = (category, mfr, model)
            if key in existing_keys or soft in {(c, m, mo) for c, m, mo, _ in existing_keys}:
                continue
            # soft match any code
            if any(k[0] == category and k[1] == mfr and k[2] == model for k in existing_keys):
                continue
            products[key] = {
                "batch": sheet_name,
                "source": _s(_cell(row, hm.get("清单来源"))),
                "product_code": code or None,
                "manufacturer": mfr,
                "series": _s(_cell(row, hm.get("设备系列"))),
                "model": model,
                "device_category": category,
                "collection_result": "未收集",
                "site": None,
                "page_url": None,
                "collect_date": None,
                "channel_type": None,
                "channel_note": None,
                "pdf_filename": None,
                "remark": "批次内尚无规格行，待补充",
                "fields": [],
            }
    wb.close()
    return products


def main():
    Base.metadata.create_all(bind=engine, tables=[
        DeviceSpecProduct.__table__,
        DeviceSpecField.__table__,
    ])

    all_products = {}
    for path in HOST_FILES:
        print(f"reading {path.name} ...")
        part = read_spec_workbook(path, "主机")
        print(f"  models {len(part)}")
        all_products.update(part)

    print(f"reading {STORAGE_FILE.name} ...")
    stor = read_spec_workbook(STORAGE_FILE, "存储")
    print(f"  models {len(stor)}")
    all_products.update(stor)

    existing_keys = set(all_products.keys())
    print("reading batch for 未收集 ...")
    missing = read_batch_missing(existing_keys)
    print(f"  missing {len(missing)}")
    all_products.update(missing)

    db = SessionLocal()
    try:
        print("clearing tables ...")
        db.query(DeviceSpecField).delete()
        db.query(DeviceSpecProduct).delete()
        db.commit()

        field_buf = []
        n = 0
        for prod in all_products.values():
            fields = prod.pop("fields", [])
            # normalize blank extracted
            if prod["collection_result"].startswith("已提取") and not fields:
                # keep status but field_count 0
                pass
            if not prod["collection_result"].startswith("已提取") and fields:
                fields = []
            obj = DeviceSpecProduct(
                field_count=len(fields),
                **{k: v for k, v in prod.items() if k != "fields"},
            )
            db.add(obj)
            db.flush()
            for i, f in enumerate(fields):
                field_buf.append(DeviceSpecField(
                    product_id=obj.id,
                    section=f.get("section"),
                    field_name=f["field_name"][:512],
                    field_value=f["field_value"],
                    sort_order=i,
                ))
            n += 1
            if len(field_buf) >= 2000:
                db.bulk_save_objects(field_buf)
                field_buf = []
                db.commit()
                print(f"  progress products {n}/{len(all_products)}")
        if field_buf:
            db.bulk_save_objects(field_buf)
        db.commit()
        print(f"done. products={n} fields={db.query(DeviceSpecField).count()}")
        from sqlalchemy import func
        rows = db.query(DeviceSpecProduct.collection_result, func.count()).group_by(
            DeviceSpecProduct.collection_result
        ).all()
        for r, c in rows:
            print(f"  {r}: {c}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

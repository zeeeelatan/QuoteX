"""把动环采集结果里尚未落库的规格补进动环设备库。

两处来源：
1. 结果表里状态为已核实/部分核实、但库中仍无容量或无规格映射的行（主要是施耐德 ISVT / Smart-UPS VT）。
2. 2026-12-10 新增证据里、按订货号单独成篇的 Galaxy VS 中文参数表。

只写该订货号自己的单一数值。参数表特性栏写 480 V 时不改用文首概要里的 400 V。
已有容量、相数、拓扑、模块说明不覆盖。不改模板，不改型号字符串。
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.facility_pricing.engine import load_facility_context  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.facility_pricing import FacilityDevice  # noqa: E402

XLSX = ROOT / "pilot/动环设备全量规格参数采集/14_动环设备全量规格参数采集_结果_2026-11-27.xlsx"
PACK_DIR = ROOT / "pilot/动环设备全量规格参数采集"
BATCH = "动环证据补录_20261210"
SECTION = "动环采集结果"


def clip(text, limit: int) -> str | None:
    text = " ".join(str(text or "").split())
    if not text:
        return None
    return text[:limit]


def single_number(cell, lo: float, hi: float) -> float | None:
    if isinstance(cell, bool) or cell in (None, ""):
        return None
    if isinstance(cell, (int, float)):
        value = float(cell)
        return value if lo <= value <= hi else None
    text = str(cell).strip()
    if re.search(r"\d\s*[-–~到至]\s*\d", text):
        return None
    nums = re.findall(r"\d+(?:\.\d+)?", text)
    if len(nums) != 1:
        return None
    value = float(nums[0])
    return value if lo <= value <= hi else None


def first_url(raw: str) -> str:
    match = re.search(r"https?://[^\s<>\"']+", raw or "")
    return match.group(0).rstrip(").,;") if match else ""


def load_sheet_rows():
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    found = {}
    for name in ("A_UPS电源主机", "B_精密与机房空调", "C_机柜与微模块", "D_柴发与配电与动环监控"):
        ws = wb[name]
        rows = ws.iter_rows(values_only=True)
        header = list(next(rows))
        idx = {cell: i for i, cell in enumerate(header) if cell}
        for row in rows:
            sid = row[idx["标准ID"]]
            if not sid:
                continue
            status = str(row[idx["采集状态"]] or "").strip()
            if status not in ("已核实", "部分核实"):
                continue
            item = {"sheet": name, "status": status, "cells": {}}
            for key, col in idx.items():
                item["cells"][key] = row[col]
            found[sid] = item
    wb.close()
    return found


def sheet_spec(item: dict) -> dict:
    cells = item["cells"]
    spec = {
        "status": "官网已核实" if item["status"] == "已核实" else "官网部分核实",
        "url": first_url(str(cells.get("官方出处URL(必填)") or "")),
        "evidence": clip(cells.get("证据存档文件名"), 250),
        "level": clip(cells.get("来源分级(A/B/C)"), 16),
        "lifecycle": clip(cells.get("发布年份/EOS"), 120),
        "note": clip(cells.get("采集备注"), 1000),
        "kva": None,
        "kw": None,
        "cooling": None,
        "phase": None,
        "topo": None,
        "module": None,
        "subclass": None,
    }
    if item["sheet"] == "A_UPS电源主机":
        spec["kva"] = single_number(cells.get("额定容量(kVA)"), 0.5, 2500)
        spec["kw"] = single_number(cells.get("额定有功功率(kW)"), 0.3, 2500)
        spec["phase"] = clip(cells.get("输入输出相数(单进单出/三进单出/三进三出)"), 64)
        spec["topo"] = clip(cells.get("拓扑架构(后备/塔式工频/高频/机架/模块化)"), 128)
        spec["module"] = clip(cells.get("单模块功率与最大模块数(模块化必填)"), 128)
        spec["subclass"] = clip(spec["topo"], 128)
    elif item["sheet"] == "B_精密与机房空调":
        spec["cooling"] = single_number(cells.get("额定制冷量(kW)"), 2, 300)
        kind = clip(cells.get("空调类型(房间级精密/行级列间/机架式/CDU)"), 40) or ""
        cool = clip(cells.get("制冷方式(风冷/水冷/冷冻水/氟泵)"), 40) or ""
        air = clip(cells.get("送风方式(上送风/下送风/水平)"), 40) or ""
        spec["topo"] = clip(" / ".join(x for x in (kind, cool, air) if x), 128)
        spec["module"] = clip(cells.get("是否含加湿/电加热"), 128)
        spec["subclass"] = clip(kind, 128)
    return spec


def galaxy_specs():
    specs = {}
    for path in PACK_DIR.glob("*2026-12-10*.zip"):
        with zipfile.ZipFile(path) as zf:
            for name in zf.namelist():
                if "datasheet_text" not in name or not name.endswith(".html"):
                    continue
                sku_match = re.search(r"(GVSUPS[A-Z0-9]+)", name)
                if not sku_match:
                    continue
                sku = sku_match.group(1)
                text = zf.read(name).decode("utf-8", errors="replace")
                if sku not in text:
                    continue
                va = re.search(r"额定功率\s*\[VA\]\s*([0-9]+(?:\.[0-9]+)?)\s*KVA", text, re.I)
                watts = re.search(r"额定功率\s*\[W\]\s*([0-9]+(?:\.[0-9]+)?)\s*KW", text, re.I)
                if not va or not watts:
                    continue
                kva = float(va.group(1))
                kw = float(watts.group(1))
                if not (1 <= kva <= 2500 and 0.3 <= kw <= 2500):
                    continue
                url_match = re.search(r"https://www\.schneider-electric\.cn/zh/product/%s/" % sku, text)
                height = re.search(r"高度\s+([0-9.]+)\s*Cm", text)
                width = re.search(r"宽度\s+([0-9.]+)\s*Cm", text)
                depth = re.search(r"深度\s+([0-9.]+)\s*Cm", text)
                dims = ""
                if width and depth and height:
                    dims = f"尺寸 {float(width.group(1))*10:.0f}×{float(depth.group(1))*10:.0f}×{float(height.group(1))*10:.0f} mm（宽×深×高）。"
                summary = (
                    f"Galaxy VS 订货号 {sku}：额定 {kva:g} kVA / {kw:g} kW。"
                    "特性表输入电压与输出电压均为 480 V 三相；文首概要另有 400 V 字样，未采用。"
                    "电池为外置，参数表写预装电池 0。"
                    + dims
                )
                specs[sku] = {
                    "kva": kva,
                    "kw": kw,
                    "cooling": None,
                    "phase": "三进三出；输入/输出 480 V 三相",
                    "topo": None,
                    "module": "外置电池，预装电池 0",
                    "subclass": "Galaxy VS UPS",
                    "status": "官网已核实",
                    "url": url_match.group(0) if url_match else f"https://www.schneider-electric.cn/zh/product/{sku}/",
                    "evidence": name.split("/")[-1][:250],
                    "level": "A",
                    "lifecycle": None,
                    "note": summary,
                    "zip": path.name,
                    "member": name,
                }
    return specs


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res.get("standard_price"), res.get("full_price")


def fill_empty(device, spec, report):
    numeric = (
        ("capacity_kva", spec["kva"]),
        ("capacity_kw", spec["kw"]),
        ("cooling_kw", spec["cooling"]),
    )
    for attr, value in numeric:
        if value is None or getattr(device, attr) is not None:
            continue
        setattr(device, attr, value)
        report["set"].append(attr)
    text_fields = (
        ("phase_type", spec["phase"]),
        ("topology_or_cooling", spec["topo"]),
        ("module_spec", spec["module"]),
        ("verified_subclass", spec["subclass"]),
        ("source_url", spec["url"]),
        ("evidence_file", spec["evidence"]),
        ("source_level", spec["level"]),
        ("release_lifecycle", spec["lifecycle"]),
    )
    for attr, value in text_fields:
        if not value or getattr(device, attr):
            continue
        setattr(device, attr, value)
        report["set"].append(attr)
    if spec["note"] and not device.spec_summary:
        device.spec_summary = spec["note"]
        report["set"].append("spec_summary")
    if device.verify_status in (None, "", "模型初算") and spec["status"]:
        device.verify_status = spec["status"]
        report["set"].append("verify_status")


def ensure_product(db, device, spec):
    if device.spec_product_id or not spec["url"]:
        return
    product = DeviceSpecProduct(
        batch=BATCH,
        source="动环采集结果",
        product_code=device.standard_id,
        manufacturer=device.manufacturer,
        series=device.series,
        model=device.model,
        device_category="动环",
        collection_result="已提取",
        site="原厂文档",
        page_url=spec["url"],
        collect_date="2026-12-10",
        channel_type="官网参数表" if spec["level"] == "A" else "授权渠道",
        channel_note="只写入该订货号的单一额定值。",
        pdf_filename=spec["evidence"],
        field_count=0,
        remark=(spec["note"] or "")[:255],
    )
    db.add(product)
    db.flush()
    rows = [("型号规格", spec["note"] or device.model), ("证据文件", spec["evidence"] or ""), ("页面地址", spec["url"])]
    for order, (name, value) in enumerate(rows):
        if not value:
            continue
        db.add(DeviceSpecField(
            product_id=product.id, section=SECTION, field_name=name, field_value=value[:2000], sort_order=order,
        ))
    product.field_count = 3
    device.spec_product_id = product.id
    device.spec_match_method = "采集结果/订货号精确匹配"


def copy_member(zip_name: str, member: str, evidence_name: str):
    src_zip = PACK_DIR / zip_name
    if not src_zip.is_file():
        return
    dest = ROOT / "data/device_specs/html/动环采集_20261210" / evidence_name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        return
    with zipfile.ZipFile(src_zip) as zf:
        dest.write_bytes(zf.read(member))


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        devices = {
            d.standard_id: d
            for d in db.query(FacilityDevice).filter(FacilityDevice.is_archived == False).all()
        }
        by_model = {}
        for device in devices.values():
            by_model.setdefault(device.model, []).append(device)
        ctx = load_facility_context(db)
        reports = []

        for sid, item in load_sheet_rows().items():
            device = devices.get(sid)
            if device is None:
                continue
            spec = sheet_spec(item)
            needs_number = (
                (spec["kva"] is not None and device.capacity_kva is None)
                or (spec["kw"] is not None and device.capacity_kw is None)
                or (spec["cooling"] is not None and device.cooling_kw is None)
            )
            needs_map = device.spec_product_id is None and device.verify_status in (None, "", "模型初算")
            needs_text = any((
                spec["phase"] and not device.phase_type,
                spec["topo"] and not device.topology_or_cooling,
                spec["module"] and not device.module_spec,
                spec["note"] and not device.spec_summary,
            ))
            if not (needs_number or needs_map or needs_text):
                continue
            # 文本补全只针对已经核实、但描述列空着的型号；未核实的不靠空表去填
            if not needs_number and not needs_map and device.verify_status not in ("官网已核实", "官网部分核实"):
                continue
            before = price_of(ctx, device)
            report = {"standard_id": sid, "model": device.model, "before": before, "set": [], "source": "结果表"}
            fill_empty(device, spec, report)
            if needs_map or "capacity_kva" in report["set"] or "cooling_kw" in report["set"]:
                ensure_product(db, device, spec)
            if report["set"]:
                reports.append(report)

        for sku, spec in galaxy_specs().items():
            owners = [d for d in by_model.get(sku, []) if not d.is_archived]
            if len(owners) != 1:
                print("skip sku", sku, "owners", len(owners))
                continue
            device = owners[0]
            if device.capacity_kva is not None or device.verify_status not in (None, "", "模型初算"):
                continue
            before = price_of(ctx, device)
            report = {
                "standard_id": device.standard_id, "model": device.model, "before": before,
                "set": [], "source": "GalaxyVS参数表", "zip": spec["zip"], "member": spec["member"],
            }
            fill_empty(device, spec, report)
            ensure_product(db, device, spec)
            if report["set"]:
                reports.append(report)

        ctx2 = load_facility_context(db)
        bad = []
        for report in reports:
            device = devices[report["standard_id"]]
            after = price_of(ctx2, device)
            report["after"] = after
            priced = any(name in report["set"] for name in ("capacity_kva", "capacity_kw", "cooling_kw"))
            if after != report["before"] and not priced:
                bad.append((device.standard_id, report["before"], after, report["set"]))
            print(report["source"], device.standard_id, device.model, report["before"], "->", after, ",".join(report["set"]))
        if bad:
            print("UNEXPECTED PRICE", bad)
            raise SystemExit("refuse apply")
        out = ROOT / "docs/数据纠偏记录" / f"facility_collection_gap_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {"count": len(reports), "items": reports}
        if apply:
            for report in reports:
                if report.get("zip"):
                    copy_member(report["zip"], report["member"], devices[report["standard_id"]].evidence_file or report["member"])
            out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            db.commit()
            print("applied", len(reports), out)
        else:
            db.rollback()
            preview = out.with_name(out.stem + "_preview.json")
            preview.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            print("preview", len(reports), preview)
    finally:
        db.close()


if __name__ == "__main__":
    main()

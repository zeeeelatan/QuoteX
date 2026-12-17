"""补写四条 RG-S1920。交换容量仍是整组一格，不写入。RG-S2628G 和 RG-S2652G 继续待核。"""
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
BATCH = "网络规格补采20261217-b92"
HOLES = (46578, 46822, 46839, 46893, 46968, 46969)
URL = "https://www.ruijie.com.cn/cp/jh-yqw-jrjh/s19208t2gt2s/"
KEPT = {
    46991: "RG-S2026F",
    46992: "RG-S2026G",
    46993: "RG-S2052G",
    46994: "RG-S2328G",
    46995: "RG-S2352G",
    46996: "RG-S2628G-I",
    46997: "RG-S2628G-P",
    46998: "RG-S2652G-I",
}
ROWS = {
    "NET-06317": {
        "model": "RG-S1920-16T2GT2SFP",
        "row": 4476,
        "summary": "16个10/100M自适应电口，2个100M/1G SFP光口，2个10/100/1000M自适应电口；设备功耗小于等于10W",
        "basis": (
            "锐捷产品页订货行和规格表里带 RG-S1920-16T2GT2SFP 的那一句都是16个10/100M自适应电口，2个100M/1G SFP光口，2个10/100/1000M自适应电口。"
            "这2个千兆电口页面没有写复用，按原样写入。功耗这一句是这一款小于等于10W。"
            "交换容量192Gbps和64Gbps是整组一格，没有写在型号名后面，没有写入。没有抄旁边带斜杠的型号。机架高度仍空。"
        ),
        "fields": [
            ("接口", "端口", "16个10/100M自适应电口，2个100M/1G SFP光口，2个10/100/1000M自适应电口"),
            ("电源", "设备功耗", "小于等于10W"),
        ],
    },
    "NET-06318": {
        "model": "RG-S1920-18GT2SFP",
        "row": 4477,
        "summary": "18个10/100/1000M自适应电口，2个100M/1G SFP光口；设备功耗小于等于17W",
        "basis": (
            "锐捷产品页订货行标题是 RG-S1920-18GT2SFP。这一句是18个10/100/1000M自适应电口，2个100M/1G SFP光口。"
            "功耗这一句是这一款小于等于17W。交换容量192Gbps是整组一格，没有写在型号名后面，没有写入。"
            "没有从18猜口数，也没有抄 RG-S1920-8GT2SFP。机架高度仍空。"
        ),
        "fields": [
            ("接口", "端口", "18个10/100/1000M自适应电口，2个100M/1G SFP光口"),
            ("电源", "设备功耗", "小于等于17W"),
        ],
    },
    "NET-06323": {
        "model": "RG-S1920-8GT2SFP",
        "row": 4482,
        "summary": "8个10/100/1000M自适应电口，2个100M/1G SFP光口；设备功耗小于等于8W",
        "basis": (
            "锐捷产品页订货行标题是 RG-S1920-8GT2SFP，写8个10/100/1000M自适应电口，2个100M/1G SFP光口。"
            "规格表同一句写成8口，口数相同。功耗这一句是这一款小于等于8W。适配器供电没有当成整机功耗。"
            "没有加P，没有抄 RG-S1920-8GT2SFP-P 的125W。交换容量是整组一格，没有写入。机架高度仍空。"
        ),
        "fields": [
            ("接口", "端口", "8个10/100/1000M自适应电口，2个100M/1G SFP光口"),
            ("电源", "设备功耗", "小于等于8W"),
        ],
    },
    "NET-06324": {
        "model": "RG-S1920-8GT2SFP-P",
        "row": 4483,
        "summary": "8个10/100/1000M自适应电口，2个100M/1G SFP光口；设备功耗小于等于145W；PoE功率125W",
        "basis": (
            "锐捷产品页订货行标题是 RG-S1920-8GT2SFP-P。8个10/100/1000M自适应电口，2个100M/1G SFP光口，支持PoE/PoE+，最大供电功率125W。"
            "功耗这一句是小于等于145W（PoE：125W）。设备功耗写小于等于145W，PoE功率写125W。"
            "P没有去掉。交换容量是整组一格，没有写入。机架高度仍空。"
        ),
        "fields": [
            ("接口", "端口", "8个10/100/1000M自适应电口，2个100M/1G SFP光口"),
            ("电源", "设备功耗", "小于等于145W"),
            ("电源", "PoE功率", "125W"),
        ],
    },
}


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


def snap(item: NetworkDevice) -> dict:
    data = {column.name: getattr(item, column.name) for column in NetworkDevice.__table__.columns}
    data.pop("updated_at", None)
    return data


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def apply(db: Session) -> list[int]:
    for row in ROWS.values():
        blob = row["basis"] + row["summary"] + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob or "Gbps" in " ".join(value for _, _, value in row["fields"]):
            raise RuntimeError("basis")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46998:
        raise RuntimeError("spec id")
    for spec_id, model in KEPT.items():
        if db.get(DeviceSpecProduct, spec_id).model != model:
            raise RuntimeError(spec_id)
    for spec_id in HOLES:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    kept = {product.id: (product.model, product.remark) for product in db.query(DeviceSpecProduct).all()}
    if 46998 not in kept or any(spec_id in kept for spec_id in HOLES):
        raise RuntimeError("frozen")
    for standard_id in ("NET-06344", "NET-06349"):
        item = one(db, standard_id)
        if item.spec_product_id or item.rack_units is not None:
            raise RuntimeError(standard_id)
    for standard_id, row in ROWS.items():
        item = one(db, standard_id)
        if item.model != row["model"] or item.manufacturer != "锐捷/RuiJie" or item.spec_product_id or item.is_archived:
            raise RuntimeError(standard_id)
        if item.original_price != 2500 or item.template_id != "T-SW-ACC-GE" or item.rack_units is not None:
            raise RuntimeError(standard_id)
    sequence = db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar()
    before = {item.standard_id: snap(item) for item in db.query(NetworkDevice).all()}
    dump_database()
    new_ids = []
    for standard_id, row in ROWS.items():
        item = one(db, standard_id)
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="锐捷", page_url=URL, collect_date="2026-12-17",
            channel_type="官网", channel_note="只抄这一款自己的那一句。", remark=row["basis"],
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = "官网文档/型号精确匹配"
        item.source_level = "A"
        item.source_url = URL
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if len(new_ids) != 4 or new_ids[0] <= 46998 or new_ids != list(range(new_ids[0], new_ids[0] + 4)):
        raise RuntimeError(new_ids)
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() < sequence:
        raise RuntimeError("sequence")
    for spec_id in HOLES:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for spec_id, snapshot in kept.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for standard_id, old in before.items():
        now = snap(one(db, standard_id))
        if standard_id not in ROWS:
            if now != old:
                raise RuntimeError(standard_id)
            continue
        item = one(db, standard_id)
        if item.original_price != 2500 or item.template_id != "T-SW-ACC-GE" or item.rack_units is not None:
            raise RuntimeError(standard_id)
        if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
            raise RuntimeError(standard_id)
        for name, value in old.items():
            if name in ("spec_product_id", "spec_match_method", "spec_summary", "source_level", "source_url", "evidence_file", "updated_at"):
                continue
            if now[name] != value:
                raise RuntimeError(standard_id)
    for standard_id in ("NET-06344", "NET-06349"):
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending = wb["明细"], wb["参数明细"], wb["待核"]
    third_sheet, alias = wb["三方来源"], wb["并入别名"]
    for standard_id, row in ROWS.items():
        if detail.cell(row["row"], 2).value != standard_id or detail.cell(row["row"], 4).value != row["model"] or detail.cell(row["row"], 5).value != "待核":
            raise SystemExit(standard_id)
    if detail.cell(4503, 2).value != "NET-06344" or detail.cell(4503, 5).value != "待核":
        raise SystemExit("2628")
    if detail.cell(4508, 2).value != "NET-06349" or detail.cell(4508, 5).value != "待核":
        raise SystemExit("2652")
    if detail.cell(4490, 2).value != "NET-06331" or detail.cell(4490, 5).value != "完全匹配" or detail.cell(4510, 5).value != "完全匹配":
        raise SystemExit("已写入")
    if pending.max_row != 275 or pending.cell(269, 2).value != "NET-06286" or pending.cell(270, 2).value != "NET-06317" or pending.cell(273, 2).value != "NET-06324" or pending.cell(274, 2).value != "NET-06344" or pending.cell(275, 2).value != "NET-06349":
        raise SystemExit("待核边界")
    if params.max_row != 8560 or params.cell(8560, 2).value != "NET-06351" or third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表")
    if detail.cell(4468, 2).value != "NET-06306" or detail.cell(4469, 2).value != "NET-06307" or detail.cell(4518, 2).value != "NET-06373" or detail.cell(4519, 2).value:
        raise SystemExit("明细边界")
    detail_before = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in range(1, 4519)}
    pending_before = [[pending.cell(row_index, col).value for col in range(1, 7)] for row_index in range(1, 276)]
    param_before = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, 8561)]
    for standard_id, row in ROWS.items():
        _put(detail, row["row"], 5, "完全匹配")
        _put(detail, row["row"], 10, len(row["fields"]))
        _put(detail, row["row"], 11, row["summary"])
        _put(detail, row["row"], 12, row["basis"])
        _put(detail, row["row"], 13, "高")
        _put(detail, row["row"], 14, "官网")
        _put(detail, row["row"], 15, "锐捷")
        _put(detail, row["row"], 16, None)
        for section, name, value in row["fields"]:
            param_row = params.max_row + 1
            for col, cell in enumerate(["网络", standard_id, "锐捷/RuiJie", row["model"], "完全匹配", section, name, value], 1):
                _put(params, param_row, col, cell)
    for pending_row in (273, 272, 271, 270):
        pending.delete_rows(pending_row, 1)
    edited = {row["row"] for row in ROWS.values()}
    for row_index, old in detail_before.items():
        now = [detail.cell(row_index, col).value for col in range(1, 17)]
        if row_index not in edited and now != old:
            raise SystemExit(f"明细被改 {row_index}")
    for standard_id, row in ROWS.items():
        now = [detail.cell(row["row"], col).value for col in range(1, 17)]
        old = detail_before[row["row"]]
        if now[0:4] != old[0:4] or now[5:9] != old[5:9]:
            raise SystemExit(standard_id)
        if now[4] != "完全匹配" or now[9] != len(row["fields"]) or now[10] != row["summary"] or now[11] != row["basis"]:
            raise SystemExit(standard_id)
        if now[12:15] != ["高", "官网", "锐捷"] or now[15] is not None:
            raise SystemExit(standard_id)
    pending_now = [[pending.cell(row_index, col).value for col in range(1, 7)] for row_index in range(1, pending.max_row + 1)]
    expected_pending = pending_before[:269] + pending_before[273:]
    if pending_now != expected_pending or pending.max_row != 271:
        raise SystemExit(f"待核表 {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if any(row[1] in ROWS for row in pending_now):
        raise SystemExit("待核还在")
    if pending.cell(269, 2).value != "NET-06286" or pending.cell(270, 2).value != "NET-06344" or pending.cell(271, 2).value != "NET-06349":
        raise SystemExit("待核顺序")
    param_now = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, 8561)]
    if param_now != param_before or params.max_row != 8569 or params.cell(8560, 2).value != "NET-06351" or params.cell(8561, 2).value != "NET-06317" or params.cell(8569, 2).value != "NET-06324":
        raise SystemExit("参数明细")
    if detail.cell(4503, 5).value != "待核" or detail.cell(4508, 5).value != "待核" or detail.cell(4518, 2).value != "NET-06373" or detail.cell(4519, 2).value:
        raise SystemExit("边界被改")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = "A1:P4518"
    params.auto_filter.ref = "A1:H8569"
    pending.auto_filter.ref = "A1:F271"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这四条 RG-S1920 按各自型号名后面的口数和功耗改为完全匹配。交换容量192Gbps和64Gbps仍是整组一格，没有写入。RG-S2628G 和 RG-S2652G 继续待核。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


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
    print("specs", new_ids[0], new_ids[-1])


if __name__ == "__main__":
    main()

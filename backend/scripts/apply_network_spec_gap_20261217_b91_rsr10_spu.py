"""补写 RG-RSR10-01G-T(A) 和 RG-RSR30-X-SPU10 V1.5。RG-RSR10-01G-T 继续待核。"""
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
BATCH = "网络规格补采20261217-b91"
HOLES = (46578, 46822, 46839, 46893, 46968, 46969)
P_RSR10 = "https://www.ruijie.com.cn/cp/ly-ydly/rsr1001gt/"
P_SPU = "https://www.ruijie.com.cn/cp/ly-hjly/rsr3spu10v15/"
ROWS = {
    "NET-06256": {
        "model": "RG-RSR10-01G-T(A)",
        "price": 5500,
        "template": "T-RTR-BR-S",
        "url": P_RSR10,
        "row": 4428,
        "summary": "5个10/100M以太网口；设备功耗小于6W",
        "basis": (
            "锐捷产品页规格表列标题是 RG-RSR10-01G-T(A)。这一列固定接口是5个10/100M以太网口，整机功耗小于6W。"
            "页面上5*千兆电口写在 RG-RSR10-01G-T 那张卡片里，不是这一列。USB、精灵键、天线没有写成网口。"
            "(A)没有去掉，没有并进 RG-RSR10-01G-T。机架高度仍空。"
        ),
        "fields": [("接口", "端口", "5个10/100M以太网口"), ("电源", "设备功耗", "小于6W")],
    },
    "NET-06271": {
        "model": "RG-RSR30-X-SPU10 V1.5",
        "price": 50000,
        "template": "T-RTR-AGG-H",
        "url": P_SPU,
        "row": 4441,
        "summary": "9个GE口（8个Combo光电复用，1个千兆电口）；交换容量109Gbps；机箱高度1U",
        "basis": (
            "锐捷产品页页首写9个千兆电口含8个Combo口，规格表写固化9个GE口，其中8个Combo光电复用，再加1个千兆电口。这两处是同一组口数。"
            "页面没有9个千兆电口和8个千兆光口。整机支持多达109个GE是带模块的上限，没有写成固定口。业务插槽4个不是固定口。"
            "交换容量109Gbps。尺寸写了1U，只写进规格正文。Console、USB没有写成电口。转发性能9-60Mpps是同一格里的范围，没有写入。"
            "空格和V1.5留着，没有并进 V2。没有改机架高度栏。"
        ),
        "fields": [
            ("接口", "端口", "9个GE口（8个Combo光电复用，1个千兆电口）"),
            ("性能", "交换容量", "109Gbps"),
            ("外观", "机箱高度", "1U"),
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
        if "电源功率没有写" in row["basis"] + row["summary"]:
            raise RuntimeError("basis")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46988:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 46988).model != "RG-S12010":
        raise RuntimeError("46988")
    for spec_id in HOLES:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    kept = {product.id: (product.model, product.remark) for product in db.query(DeviceSpecProduct).all()}
    if 46988 not in kept or any(spec_id in kept for spec_id in HOLES):
        raise RuntimeError("frozen")
    held = one(db, "NET-06255")
    if held.model != "RG-RSR10-01G-T" or held.spec_product_id or held.original_price != 5500 or held.template_id != "T-RTR-BR-S" or held.rack_units is not None:
        raise RuntimeError("NET-06255")
    for standard_id, row in ROWS.items():
        item = one(db, standard_id)
        if item.model != row["model"] or item.manufacturer != "锐捷/RuiJie" or item.spec_product_id or item.is_archived:
            raise RuntimeError(standard_id)
        if item.original_price != row["price"] or item.template_id != row["template"] or item.rack_units is not None:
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
            site="锐捷", page_url=row["url"], collect_date="2026-12-17",
            channel_type="官网", channel_note="只抄这一款自己的那一列。", remark=row["basis"],
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = "官网文档/型号精确匹配"
        item.source_level = "A"
        item.source_url = row["url"]
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if len(new_ids) != 2 or new_ids[0] <= 46988 or new_ids != list(range(new_ids[0], new_ids[0] + 2)):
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
        if item.original_price != ROWS[standard_id]["price"] or item.template_id != ROWS[standard_id]["template"] or item.rack_units is not None:
            raise RuntimeError(standard_id)
        if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
            raise RuntimeError(standard_id)
        for name, value in old.items():
            if name in ("spec_product_id", "spec_match_method", "spec_summary", "source_level", "source_url", "evidence_file", "updated_at"):
                continue
            if now[name] != value:
                raise RuntimeError(standard_id)
    if one(db, "NET-06255").spec_product_id:
        raise RuntimeError("NET-06255")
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
    if detail.cell(4427, 2).value != "NET-06255" or detail.cell(4427, 5).value != "待核":
        raise SystemExit("4427")
    if detail.cell(4428, 2).value != "NET-06256" or detail.cell(4428, 4).value != "RG-RSR10-01G-T(A)" or detail.cell(4428, 5).value != "待核":
        raise SystemExit("4428")
    if detail.cell(4441, 2).value != "NET-06271" or detail.cell(4441, 4).value != "RG-RSR30-X-SPU10 V1.5" or detail.cell(4441, 5).value != "待核":
        raise SystemExit("4441")
    if pending.max_row != 271 or pending.cell(263, 2).value != "NET-06255" or pending.cell(264, 2).value != "NET-06256" or pending.cell(265, 2).value != "NET-06271" or pending.cell(271, 2).value != "NET-06286":
        raise SystemExit("待核边界")
    if params.max_row != 8543 or params.cell(8543, 2).value != "NET-06293" or third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表")
    if detail.cell(4418, 2).value != "NET-06245" or detail.cell(4419, 2).value != "NET-06246" or detail.cell(4468, 2).value != "NET-06306" or detail.cell(4469, 2).value:
        raise SystemExit("明细边界")
    detail_before = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in range(1, 4469)}
    pending_before = [[pending.cell(row_index, col).value for col in range(1, 7)] for row_index in range(1, 272)]
    param_before = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, 8544)]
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
    pending.delete_rows(265, 1)
    pending.delete_rows(264, 1)
    for row_index, old in detail_before.items():
        now = [detail.cell(row_index, col).value for col in range(1, 17)]
        if row_index not in (4428, 4441) and now != old:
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
    expected_pending = pending_before[:263] + pending_before[265:]
    if pending_now != expected_pending or pending.max_row != 269:
        raise SystemExit(f"待核表 {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if any(row[1] in ROWS for row in pending_now):
        raise SystemExit("待核还在")
    if pending.cell(261, 2).value != "NET-06149" or pending.cell(263, 2).value != "NET-06255" or pending.cell(264, 2).value != "NET-06274" or pending.cell(269, 2).value != "NET-06286":
        raise SystemExit("待核顺序")
    param_now = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, 8544)]
    if param_now != param_before or params.max_row != 8548 or params.cell(8544, 2).value != "NET-06256" or params.cell(8548, 2).value != "NET-06271":
        raise SystemExit("参数明细")
    if detail.cell(4427, 5).value != "待核" or detail.cell(4468, 2).value != "NET-06306" or detail.cell(4469, 2).value:
        raise SystemExit("边界被改")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = "A1:P4468"
    params.auto_filter.ref = "A1:H8548"
    pending.auto_filter.ref = "A1:F269"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "RG-RSR10-01G-T(A) 的规格列是5个10/100M口和小于6W，RG-RSR30-X-SPU10 V1.5 的9个GE口和109Gbps按页面补上。RG-RSR10-01G-T 标题格仍叠着驾考专供，继续待核。")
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

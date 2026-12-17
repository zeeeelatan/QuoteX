"""把 RG-IS2712G 和 RG-IS2712G-DC 整条改回待核。46968、46969 留空，不改旁边的规格。"""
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
from app.models.facility_pricing import FacilityDevice
from app.models.network_pricing import NetworkDevice
from app.models.other_pricing import OtherDevice
from app.models.security_pricing import SecurityDevice
from app.models.server_pricing import ServerDevice
from app.models.software_pricing import SoftwareDevice
from app.models.storage_pricing import StorageDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
URL = "https://www.ruijie.com.cn/cp/jh-gyjh/is27g/"
CORE = (
    "锐捷产品页规格表标题格 colspan 是 2，里面是两行 RG-IS2712G、RG-IS2712G-DC，不是左右两个列标题。"
    "功耗这一行左边单独一格是整机功耗小于等于 11.5W，右边 colspan 为 2 的一格是整机功耗小于等于 8W，"
    "盖住标题格的右半，也盖住 RG-IS2706G 那一列。11.5W 和 8W 不能确定归哪一款。"
    "整条待核，没有留下 8 个电口、4 个光口和 128G。没有改 RG-IS2706G。"
)
BASIS = {
    "NET-06148": CORE,
    "NET-06149": CORE + "DC 没有去掉，没有并进 RG-IS2712G。",
}
KEEP_SPECS = {
    46964: "RG-ES124",
    46965: "RG-ES124GD",
    46966: "RG-ES126GS-P",
    46967: "RG-IS2706G",
    46970: "RG-N18006-X",
    46971: "RG-N18010-X",
    46972: "RG-N18018-X",
    46973: "RG-NBS5526XG",
    46974: "RG-NBS5750-28GT4XS-E",
}
HOLES = (46578, 46822, 46839, 46893, 46968, 46969)
OTHER_DEVICES = (ServerDevice, StorageDevice, SecurityDevice, SoftwareDevice, FacilityDevice, OtherDevice)
CLEAR = ("spec_product_id", "spec_match_method", "spec_summary", "source_level", "source_url", "evidence_file")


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


def apply(db: Session) -> None:
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46974:
        raise RuntimeError("spec id")
    for spec_id in (46578, 46822, 46839, 46893):
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id, model in KEEP_SPECS.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model:
            raise RuntimeError(spec_id)
        fields = [
            (field.section, field.field_name, field.field_value)
            for field in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order)
        ]
        frozen[spec_id] = (product.model, product.remark, tuple(fields))
    kept = one(db, "NET-06145")
    if kept.spec_product_id != 46967 or kept.model != "RG-IS2706G" or "小于等于8W" not in (kept.spec_summary or ""):
        raise RuntimeError("NET-06145")
    for standard_id, spec_id, model in (("NET-06148", 46968, "RG-IS2712G"), ("NET-06149", 46969, "RG-IS2712G-DC")):
        item = one(db, standard_id)
        if item.model != model or item.spec_product_id != spec_id or item.original_price != 12000 or item.template_id != "T-SW-AGG-10G" or item.rack_units is not None:
            raise RuntimeError(standard_id)
        if item.manufacturer != "锐捷/RuiJie" or item.is_archived:
            raise RuntimeError(standard_id)
    for model in OTHER_DEVICES:
        hit = db.query(model).filter(model.spec_product_id.in_((46968, 46969))).count()
        if hit:
            raise RuntimeError(model.__tablename__)
    sequence = db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar()
    before = {item.standard_id: snap(item) for item in db.query(NetworkDevice).all()}
    dump_database()
    for standard_id in BASIS:
        item = one(db, standard_id)
        for name in CLEAR:
            setattr(item, name, None)
    db.flush()
    for spec_id in (46968, 46969):
        db.delete(db.get(DeviceSpecProduct, spec_id))
    db.flush()
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != sequence:
        raise RuntimeError("sequence")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46974:
        raise RuntimeError("max")
    for spec_id in HOLES:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        fields = tuple(
            (field.section, field.field_name, field.field_value)
            for field in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order)
        )
        if (product.model, product.remark, fields) != snapshot:
            raise RuntimeError(spec_id)
    for standard_id, old in before.items():
        item = one(db, standard_id)
        now = snap(item)
        if standard_id not in BASIS:
            if now != old:
                raise RuntimeError(standard_id)
            continue
        if any(now[name] is not None for name in CLEAR):
            raise RuntimeError(standard_id)
        if item.original_price != 12000 or item.template_id != "T-SW-AGG-10G" or item.rack_units is not None:
            raise RuntimeError(standard_id)
        for name, value in old.items():
            if name in CLEAR or name == "updated_at":
                continue
            if now[name] != value:
                raise RuntimeError(standard_id)
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending = wb["明细"], wb["参数明细"], wb["待核"]
    third_sheet, alias = wb["三方来源"], wb["并入别名"]
    if detail.cell(4380, 2).value != "NET-06148" or detail.cell(4380, 4).value != "RG-IS2712G" or detail.cell(4380, 5).value != "完全匹配" or detail.cell(4380, 10).value != 3:
        raise SystemExit("4380")
    if detail.cell(4381, 2).value != "NET-06149" or detail.cell(4381, 4).value != "RG-IS2712G-DC" or detail.cell(4381, 5).value != "完全匹配" or detail.cell(4381, 10).value != 3:
        raise SystemExit("4381")
    if detail.cell(4377, 2).value != "NET-06145" or detail.cell(4377, 5).value != "完全匹配" or detail.cell(4377, 10).value != 3:
        raise SystemExit("IS2706G")
    if detail.cell(4368, 2).value != "NET-06117" or detail.cell(4369, 2).value != "NET-06120" or detail.cell(4418, 2).value != "NET-06245" or detail.cell(4419, 2).value:
        raise SystemExit("明细边界")
    if params.max_row != 8525 or params.cell(8508, 2).value != "NET-06145" or params.cell(8509, 2).value != "NET-06148" or params.cell(8514, 2).value != "NET-06149" or params.cell(8515, 2).value != "NET-06160":
        raise SystemExit("参数边界")
    if pending.max_row != 259 or pending.cell(257, 2).value != "NET-06101" or pending.cell(258, 2).value != "NET-06230" or pending.cell(259, 2).value != "NET-06231":
        raise SystemExit("待核边界")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表")
    for row_index, standard_id in ((4362, "NET-06101"), (4280, "NET-06002"), (4334, "NET-06061"), (4359, "NET-06097"), (4361, "NET-06100")):
        if detail.cell(row_index, 2).value != standard_id or detail.cell(row_index, 5).value != "待核":
            raise SystemExit(standard_id)
    detail_before = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in range(1, 4419)}
    param_before = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, 8526)]
    pending_before = [[pending.cell(row_index, col).value for col in range(1, 7)] for row_index in range(1, 260)]
    for row_index, standard_id in ((4380, "NET-06148"), (4381, "NET-06149")):
        _put(detail, row_index, 5, "待核")
        _put(detail, row_index, 10, 0)
        _put(detail, row_index, 11, None)
        _put(detail, row_index, 12, BASIS[standard_id])
        _put(detail, row_index, 13, None)
        _put(detail, row_index, 14, None)
        _put(detail, row_index, 15, None)
        _put(detail, row_index, 16, BASIS[standard_id])
        if "电源功率没有写" in BASIS[standard_id]:
            raise SystemExit(standard_id)
    params.delete_rows(8509, 6)
    for standard_id in BASIS:
        pending_row = pending.max_row + 1
        for col, value in enumerate(["网络", standard_id, "锐捷/RuiJie", detail.cell(4380 if standard_id == "NET-06148" else 4381, 4).value, URL, BASIS[standard_id]], 1):
            _put(pending, pending_row, col, value)
    for row_index, old in detail_before.items():
        now = [detail.cell(row_index, col).value for col in range(1, 17)]
        if row_index not in (4380, 4381) and now != old:
            raise SystemExit(f"明细被改 {row_index}")
    for row_index, standard_id in ((4380, "NET-06148"), (4381, "NET-06149")):
        now = [detail.cell(row_index, col).value for col in range(1, 17)]
        old = detail_before[row_index]
        if now[0:4] != old[0:4] or now[5:9] != old[5:9] or now[7] != URL:
            raise SystemExit(standard_id)
        if now[4] != "待核" or now[9] != 0 or now[10] is not None or now[11] != BASIS[standard_id] or now[15] != BASIS[standard_id]:
            raise SystemExit(standard_id)
        if any(now[col] is not None for col in (12, 13, 14)):
            raise SystemExit(standard_id)
    param_now = [[params.cell(row_index, col).value for col in range(1, 9)] for row_index in range(1, params.max_row + 1)]
    if param_now != param_before[:8508] + param_before[8514:]:
        raise SystemExit("参数明细")
    if any(row[1] in BASIS for row in param_now):
        raise SystemExit("参数还在")
    pending_now = [[pending.cell(row_index, col).value for col in range(1, 7)] for row_index in range(1, 260)]
    if pending_now != pending_before or pending.max_row != 261 or pending.cell(260, 2).value != "NET-06148" or pending.cell(261, 2).value != "NET-06149":
        raise SystemExit("待核表")
    if detail.cell(4377, 5).value != "完全匹配" or detail.cell(4418, 2).value != "NET-06245" or detail.cell(4419, 2).value:
        raise SystemExit("边界被改")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = "A1:P4418"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "RG-IS2712G 和 RG-IS2712G-DC 的标题格不是左右两列，功耗 11.5W 和 8W 不能确定归哪一款，整条改回待核。规格 46968、46969 留空。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("revoked 46968 46969")


if __name__ == "__main__":
    main()

"""4202vl-72 同一页口数对不上，改为待核并撤掉规格。两条三方来源补进表。"""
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
HP = "惠普&慧与/HP&HPE"
SID = "NET-04268"
MODEL = "ProCurve Switch 4202vl-72(J8772B)"
SPEC_ID = 46578
DETAIL_ROW = 3075
PARAM_START = 7729
BASIS = (
    "同一份 QuickSpecs（hp-4200vl-quickspecs.pdf）里，订购配置写 J8772B 是 2 个开放模块槽、"
    "出厂不带端口模块（std 0 / max 2），技术规格却写 72 个百兆电口，同时还写最多 120 个百兆口。"
    "同一页对不上，没有保留规格。没有改 4204vl-48GS 和 4208vl-96。"
)
URL = "https://cdn.cs.1worldsync.com/syndication/feeds/hp-ent/inline-content/6H/5/4/54E3944589AE0A28CD6B5BAAFAAC5827BF7B635F_source.PDF"
THIRDS = [
    (
        "NET-04296", "极路由/HiWifi", "3Pro(C312B)", "中关村在线",
        "https://detail.zol.com.cn/1169/1168348/param.shtml", "低",
        "中关村参数页标题是极路由3Pro(C312B)。1个千兆WAN口，2个千兆LAN口。DC 12伏1.5安是适配器，没有写成整机功耗。尺寸是毫米，没有写U。没有抄别的极路由。",
    ),
    (
        "NET-04329", "捷希/JCG", "JHR-AC836M", "中关村在线",
        "https://detail.zol.com.cn/1150/1149738/param.shtml", "低",
        "中关村参数页标题是 JCG JHR-AC836M。1个百兆WAN口，4个百兆LAN口，1个USB口。DC 12伏1安是适配器。没有抄 AC836PRO。",
    ),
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


def apply(db: Session) -> None:
    item = one(db, SID)
    if item.model != MODEL or item.alias or item.spec_product_id != SPEC_ID or item.original_price != 38000 or item.template_id != "T-SW-DC-TOR":
        raise RuntimeError(SID)
    if float(item.rack_units or 0) != 1.0 or item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError("ports")
    pointers = [row.standard_id for row in db.query(NetworkDevice).filter(NetworkDevice.spec_product_id == SPEC_ID).all()]
    if pointers != [SID]:
        raise RuntimeError(pointers)
    frozen = {}
    for spec_id in list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46589)):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    kept = {
        "NET-04269": ("ProCurve Switch 4204vl-48GS(J9064A)", 46579, "44个千兆电口，4个SFP槽，2个开放模块槽；交换容量38.4Gbps；最大功耗630瓦；高度3U"),
        "NET-04270": ("ProCurve Switch 4208vl-96(J8775B)", 46580, "96个百兆电口，4个开放模块槽；交换容量76.8Gbps；最大功耗630瓦；高度5U"),
        "NET-04296": ("3Pro(C312B)", 46587, "1个千兆WAN口，2个千兆LAN口"),
        "NET-04329": ("JHR-AC836M", 46588, "1个百兆WAN口，4个百兆LAN口，1个USB口"),
    }
    for standard_id, expected in kept.items():
        other = one(db, standard_id)
        if (other.model, other.spec_product_id, other.spec_summary) != expected or other.alias:
            raise RuntimeError(standard_id)
    fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).order_by(DeviceSpecField.sort_order).all()
    if len(fields) != 4:
        raise RuntimeError(len(fields))
    dump_database()
    price, template, rack, alias = item.original_price, item.template_id, item.rack_units, item.alias
    item.spec_product_id = None
    item.spec_summary = None
    item.spec_match_method = None
    item.source_level = None
    item.source_url = None
    item.evidence_file = None
    item.switching_cap_gbps = None
    item.downlink_ports = None
    item.uplink_ports = None
    db.flush()
    db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).delete(synchronize_session=False)
    product = db.get(DeviceSpecProduct, SPEC_ID)
    db.delete(product)
    db.flush()
    if db.get(DeviceSpecProduct, SPEC_ID) is not None or db.query(DeviceSpecField).filter(DeviceSpecField.product_id == SPEC_ID).count():
        raise RuntimeError("deleted")
    if db.query(NetworkDevice).filter(NetworkDevice.spec_product_id == SPEC_ID).count():
        raise RuntimeError("pointer")
    item = one(db, SID)
    if item.model != MODEL or item.alias != alias or item.original_price != price or item.template_id != template or item.rack_units != rack:
        raise RuntimeError(SID)
    if item.spec_product_id or item.spec_summary or item.spec_match_method or item.source_level or item.source_url or item.evidence_file:
        raise RuntimeError(SID)
    if item.switching_cap_gbps or item.downlink_ports or item.uplink_ports:
        raise RuntimeError(SID)
    for spec_id, snapshot in frozen.items():
        kept_product = db.get(DeviceSpecProduct, spec_id)
        if (kept_product.model, kept_product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for standard_id, expected in kept.items():
        other = one(db, standard_id)
        if (other.model, other.spec_product_id, other.spec_summary) != expected:
            raise RuntimeError(standard_id)
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, third = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(DETAIL_ROW, 2).value != SID or detail.cell(DETAIL_ROW, 5).value != "完全匹配":
        raise SystemExit(SID)
    if detail.cell(3074, 2).value != "NET-04267" or detail.cell(3076, 2).value != "NET-04269":
        raise SystemExit("邻居")
    if params.max_row != 7755 or pending.max_row != 225 or third.max_row != 451 or detail.max_row != 3118:
        raise SystemExit("边界不对")
    for offset in range(4):
        if params.cell(PARAM_START + offset, 2).value != SID:
            raise SystemExit(PARAM_START + offset)
    if params.cell(PARAM_START - 1, 2).value == SID or params.cell(PARAM_START + 4, 2).value == SID:
        raise SystemExit("参数边界")
    before_detail = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(2, 3119)}
    _put(detail, DETAIL_ROW, 5, "待核")
    _put(detail, DETAIL_ROW, 9, None)
    _put(detail, DETAIL_ROW, 10, 0)
    _put(detail, DETAIL_ROW, 11, None)
    _put(detail, DETAIL_ROW, 12, BASIS)
    _put(detail, DETAIL_ROW, 13, None)
    _put(detail, DETAIL_ROW, 14, None)
    _put(detail, DETAIL_ROW, 15, None)
    _put(detail, DETAIL_ROW, 16, BASIS)
    for row, values in before_detail.items():
        now = [detail.cell(row, col).value for col in range(1, 17)]
        if row != DETAIL_ROW and now != values:
            raise SystemExit(f"第 {row} 行被改动")
        if row == DETAIL_ROW:
            for col in (1, 2, 3, 4, 6, 7, 8):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(col)
    params.delete_rows(PARAM_START, 4)
    if params.max_row != 7751:
        raise SystemExit(params.max_row)
    for row in range(2, params.max_row + 1):
        if params.cell(row, 2).value == SID:
            raise SystemExit(row)
    pending_values = ["网络", SID, HP, MODEL, URL, BASIS]
    for col, value in enumerate(pending_values, 1):
        _put(pending, 226, col, value)
    for values in THIRDS:
        row_index = third.max_row + 1
        for col, value in enumerate(["网络", *values], 1):
            _put(third, row_index, col, value)
    if pending.max_row != 226 or third.max_row != 453 or wb["并入别名"].max_row != 37:
        raise SystemExit("附表数量")
    if detail.cell(3118, 2).value != "NET-04334" or detail.cell(3076, 5).value != "完全匹配":
        raise SystemExit("明细被改")
    if detail.cell(DETAIL_ROW, 5).value != "待核" or detail.cell(DETAIL_ROW, 10).value != 0 or detail.cell(DETAIL_ROW, 11).value:
        raise SystemExit("待核行")
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-04268 改为待核，规格没有保留。三方来源补上 3Pro 和 JHR-AC836M。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("updated", SID)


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


if __name__ == "__main__":
    main()

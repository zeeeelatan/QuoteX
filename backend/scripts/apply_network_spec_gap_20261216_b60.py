"""只就地改这 5 条。1700 和 2920 按分列抄，3400cl 正文没打开。"""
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
BATCH = "网络规格补采20261216-b60"
PAGE1700 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c01955899&docLocale=en_US#N10062"
TECH2920 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c03711181&docLocale=en_US&page=GUID-18310378-3321-45C8-ABAB-5DBCE5B7F6B4.html"
ELEC2920 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c03711181&docLocale=en_US&page=GUID-FDDC95C7-A1E5-4CE6-B154-BAD1DEFF4E95.html"
PAGE3400 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c03173613&docLocale=en_US"
IDS = ["NET-04181", "NET-04182", "NET-04172", "NET-04173", "NET-04211"]
EXCEL_ROW = {
    "NET-04172": 2979, "NET-04173": 2980, "NET-04181": 2988, "NET-04182": 2989, "NET-04211": 3018,
}


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "level": "A", "channel": "官网",
        "method": "官网文档/型号精确匹配", "note": "同一页按型号分列，只抄这一列。",
        "confidence": "高", "source_kind": "官网", "source_name": "惠普", "site": "惠普",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": []}


ROWS = [
    exact("NET-04181", "ProCurve 1700-24(J9080A)", PAGE1700,
          "22个百兆电口，2个双人格口；交换容量8.4Gbps",
          "产品特性标题是 HPE ProCurve 1700-24 Switch (J9080A)。22个百兆电口，2个双人格口，每个可作千兆电口或 Mini-GBIC。交换容量8.4Gbps写在这一段。19英寸是机架宽度，没有写U。没有写功耗。没有抄1700-8的7个百兆口、1个千兆口和3.4Gbps，也没有并进 ProCurve 1700。",
          [("接口", "端口", "22个10/100电口，2个双人格口，每个可作千兆电口或Mini-GBIC"), ("性能", "交换容量", "8.4Gbps")]),
    exact("NET-04182", "ProCurve 1700-8(J9079A)", PAGE1700,
          "7个百兆电口，1个千兆电口；交换容量3.4Gbps",
          "产品特性标题是 HPE ProCurve 1700-8 Switch (J9079A)。7个百兆电口，1个千兆电口。交换容量3.4Gbps写在这一段。水平放置，没有写U。没有写功耗。双人格口那一行写的是 J9080A，没有抄过来，也没有并进 ProCurve 1700。",
          [("接口", "端口", "7个10/100电口，1个10/100/1000电口"), ("性能", "交换容量", "3.4Gbps")]),
    exact("NET-04172", "2920-24G Switch(J9726A)", TECH2920,
          "20个千兆电口，4个双人格千兆电口；交换容量128Gbps；最大功耗58瓦，空闲26瓦",
          "技术规格表第一列是 Aruba 2920-24G Switch。20个千兆电口、4个双人格口。交换容量128Gbps写在这一列。模块槽和堆叠槽不是固定口。165瓦是电源模块输出，没有写成整机功耗。"
          f"电气表 {ELEC2920} 同一列最大功耗58瓦、空闲26瓦。没有抄48口的44个电口、176Gbps和70瓦，也没有并进 ProCurve 2920-24G。",
          [("接口", "端口", "20个10/100/1000电口，4个双人格千兆电口；另有模块槽和堆叠槽"),
           ("性能", "交换容量", "128Gbps"), ("电源", "功耗", "最大功耗58瓦，空闲26瓦")]),
    exact("NET-04173", "2920-48G Switch(J9728A)", TECH2920,
          "44个千兆电口，4个双人格千兆电口；交换容量176Gbps；最大功耗70瓦，空闲27瓦",
          "技术规格表 Aruba 2920-48G Switch 这一列。44个千兆电口、4个双人格口。交换容量176Gbps写在这一列。模块槽和堆叠槽不是固定口。165瓦是电源模块输出，没有写成整机功耗。"
          f"电气表 {ELEC2920} 同一列最大功耗70瓦、空闲27瓦。没有抄24口的20个电口、128Gbps和58瓦，也没有并进 ProCurve 2920-48G。",
          [("接口", "端口", "44个10/100/1000电口，4个双人格千兆电口；另有模块槽和堆叠槽"),
           ("性能", "交换容量", "176Gbps"), ("电源", "功耗", "最大功耗70瓦，空闲27瓦")]),
    miss("NET-04211", "ProCurve 3400CL", PAGE3400,
         "打开的文档要求登录惠普账号，正文没有出来。检索标题是 HP 3400cl-24G/3400cl-48G Switches。没有写某一款的口数。"),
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
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 4, "仍未找到": 1} or len(ROWS) != 5:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 10:
        raise RuntimeError("fields")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46533:
        raise RuntimeError("spec id")
    if one(db, "NET-03419").spec_product_id != 46429 or one(db, "NET-03420").spec_product_id != 46437:
        raise RuntimeError("frozen")
    renamed = one(db, "NET-04208")
    if renamed.model != "ProCurve 2910al-48G-PoE+ (J9148A)" or renamed.alias != "ProCurve 2910al-48G-PoE+((J9148A)" or renamed.spec_product_id != 46533:
        raise RuntimeError("rename")
    frozen = {}
    for spec_id in range(46521, 46534):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    kept = {sid: (one(db, sid).model, one(db, sid).alias, one(db, sid).spec_summary, one(db, sid).spec_product_id)
            for sid in ("NET-03419", "NET-03420", "NET-04180", "NET-04208", "NET-04209", "NET-04210")}
    siblings = []
    for item in db.query(NetworkDevice).filter(NetworkDevice.model.ilike("%1920S%") | NetworkDevice.model.ilike("%2620%")).all():
        siblings.append((item.standard_id, item.model, item.alias, item.spec_summary, item.spec_product_id, item.original_price))
    if not siblings:
        raise RuntimeError("siblings")
    prices = {}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HP or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    dump_database()
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    for row in ROWS:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if item.model != row["model"] or item.template_id != template_id or item.original_price != original_price or item.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46533:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary:
            raise RuntimeError(row["standard_id"])
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for standard_id, snapshot in kept.items():
        item = one(db, standard_id)
        if (item.model, item.alias, item.spec_summary, item.spec_product_id) != snapshot:
            raise RuntimeError(standard_id)
    for standard_id, model, alias, summary, spec_id, price in siblings:
        item = one(db, standard_id)
        if (item.model, item.alias, item.spec_summary, item.spec_product_id, item.original_price) != (model, alias, summary, spec_id, price):
            raise RuntimeError(standard_id)
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.cell(3018, 2).value != "NET-04211" or detail.cell(2969, 2).value != "NET-04151":
        raise SystemExit("明细边界不对")
    if wb["待核"].max_row != 225 or wb["三方来源"].max_row != 451 or wb["并入别名"].max_row != 37 or params.max_row != 7682:
        raise SystemExit("附表边界不对")
    before = {excel_row: [detail.cell(excel_row, col).value for col in range(1, 17)] for excel_row in range(2, 3019)}
    by_id = {row["standard_id"]: row for row in ROWS}
    edited = set()
    for standard_id in IDS:
        row = by_id[standard_id]
        excel_row = EXCEL_ROW[standard_id]
        if detail.cell(excel_row, 2).value != standard_id or before[excel_row][4] != "仍未找到":
            raise SystemExit(standard_id)
        if row["fields"]:
            _put(detail, excel_row, 5, row["disposition"])
            _put(detail, excel_row, 8, row["url"])
            _put(detail, excel_row, 10, len(row["fields"]))
            _put(detail, excel_row, 11, row["summary"])
            _put(detail, excel_row, 12, row["basis"])
            _put(detail, excel_row, 13, row["confidence"])
            _put(detail, excel_row, 14, row["source_kind"])
            _put(detail, excel_row, 15, row["source_name"])
            _put(detail, excel_row, 16, None)
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", standard_id, HP, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
        else:
            _put(detail, excel_row, 8, row["url"])
            _put(detail, excel_row, 12, row["basis"])
            _put(detail, excel_row, 16, row["basis"])
        edited.add(excel_row)
    for excel_row, values in before.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if excel_row not in edited and now != values:
            raise SystemExit(f"第 {excel_row} 行被改动")
        if excel_row in edited:
            for col in (1, 2, 3, 4, 6, 7, 9):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(excel_row)
    if params.max_row != 7692 or wb["待核"].max_row != 225 or wb["三方来源"].max_row != 451 or wb["并入别名"].max_row != 37:
        raise SystemExit("数量不对")
    if detail.cell(2987, 5).value != "系列级参数" or detail.cell(3016, 5).value != "仍未找到" or detail.cell(3017, 5).value != "仍未找到":
        raise SystemExit("旁边的行被改")
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 5 条：完全匹配 4，系列级参数 0，待核 0，仍未找到 1。1700-24、1700-8、2920-24G、2920-48G 按分列写入，3400CL 正文要登录。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("updated", ",".join(IDS))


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

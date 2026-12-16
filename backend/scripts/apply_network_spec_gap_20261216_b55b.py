"""只改这 5 条。打开标题正好是该型号的硬件描述小节。"""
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
HW = "华为/HUAWEI"
BATCH = "网络规格补采20261216-b55b"
IDS = [
    "NET-03619", "NET-03628", "NET-03635", "NET-03647", "NET-03649",
]


def en(section: str, slug: str) -> str:
    return f"https://support.huawei.com/enterprise/en/doc/EDOC1000013597/{section}/{slug}"


def row(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields,
    }


ROWS = [
    row("NET-03619", "S5701-28X-LI-24S-AC", en("d53f488a", "s5701-28x-li-24s-ac"),
        "20个百兆或千兆光口，4个千兆Combo口，4个万兆光口；不支持PoE；最大功耗60瓦",
        "小节标题是 S5701-28X-LI-24S-AC。外观是20个百兆或千兆光口、4个Combo和4个万兆光口。不支持PoE，最大功耗60瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄不带 24S 的 24 个电口和 41 瓦。",
        [("接口", "端口", "20个百兆或千兆光口，4个千兆Combo口，4个万兆光口，不支持PoE"), ("电源", "功耗", "最大功耗60瓦")]),
    row("NET-03628", "S5710-28C-PWR-LI", en("fe27940f", "s5710-28c-pwr-li"),
        "20个PoE+千兆电口，4个PoE+千兆Combo口，前插卡槽；PoE满载最大功耗836瓦，其中设备96瓦、PoE 740瓦",
        "小节标题是 S5710-28C-PWR-LI。外观是20个PoE+千兆电口、4个PoE+ Combo和前插卡槽。PoE满载最大功耗836瓦，其中设备96瓦、PoE 740瓦。250瓦和500瓦是电源模块。没有抄不带 PWR 的待核口数。",
        [("接口", "端口", "20个PoE+千兆电口，4个PoE+千兆Combo口，另有前插卡槽"), ("电源", "功耗", "PoE满载最大功耗836瓦，其中设备96瓦、PoE 740瓦")]),
    row("NET-03635", "S5710-52X-LI-AC", en("7f11fcba", "s5710-52x-li-ac"),
        "48个千兆电口，4个万兆光口；不支持PoE；最大功耗54.7瓦",
        "小节标题是 S5710-52X-LI-AC。外观是48个千兆电口和4个万兆光口。不支持PoE，最大功耗54.7瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄 28 口，也没有抄 S5700。",
        [("接口", "端口", "48个千兆电口，4个万兆光口，不支持PoE"), ("电源", "功耗", "最大功耗54.7瓦")]),
    row("NET-03647", "S5720-28TP-PWR-LI-ACL", en("1f26d8de", "s5720-28tp-pwr-li-acl"),
        "8个PoE+千兆电口，16个千兆电口，2个千兆Combo口，2个千兆光口；不用PoE最大功耗24.4瓦，PoE满载165.6瓦，其中设备42.4瓦、PoE 123.2瓦",
        "小节标题是 S5720-28TP-PWR-LI-ACL。外观是8个PoE+千兆电口、16个千兆电口、2个Combo和2个千兆光口。不用PoE最大功耗24.4瓦，PoE满载165.6瓦，其中设备42.4瓦、PoE 123.2瓦。124瓦是内置电源能供给PoE的功率。没有抄不带 ACL 的型号。",
        [("接口", "端口", "8个PoE+千兆电口，16个千兆电口，2个千兆Combo口，2个千兆光口"), ("电源", "功耗", "不用PoE最大功耗24.4瓦，PoE满载165.6瓦，其中设备42.4瓦、PoE 123.2瓦")]),
    row("NET-03649", "S5720-28X-LI-24S-DC", en("96134244", "s5720-28x-li-24s-dc"),
        "16个百兆或千兆光口，8个千兆Combo口，4个万兆光口；不支持PoE；最大功耗42.7瓦",
        "小节标题是 S5720-28X-LI-24S-DC。外观是16个百兆或千兆光口、8个Combo和4个万兆光口，电源端子是直流。不支持PoE，最大功耗42.7瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄不带 24S 的 24 个电口和 31 瓦。",
        [("接口", "端口", "16个百兆或千兆光口，8个千兆Combo口，4个万兆光口，不支持PoE"), ("电源", "功耗", "最大功耗42.7瓦")]),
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
    if len(ROWS) != 5 or len({row["url"] for row in ROWS}) != 5:
        raise RuntimeError("rows")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46459:
        raise RuntimeError("spec id")
    frozen = {}
    for spec_id in range(46429, 46430):
        frozen[spec_id] = db.get(DeviceSpecProduct, spec_id)
    for spec_id in list(range(46437, 46438)) + list(range(46438, 46460)):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    kept = {
        "NET-03419": one(db, "NET-03419").spec_summary,
        "NET-03420": one(db, "NET-03420").spec_summary,
        "NET-03620": one(db, "NET-03620").spec_summary,
        "NET-03629": one(db, "NET-03629").spec_summary,
        "NET-03651": one(db, "NET-03651").spec_summary,
    }
    if one(db, "NET-03625").spec_product_id is not None:
        raise RuntimeError("pending")
    prices = {}
    for item in ROWS:
        device = one(db, item["standard_id"])
        if device.model != item["model"] or device.manufacturer != HW or device.spec_product_id or device.is_archived:
            raise RuntimeError(item["standard_id"])
        prices[item["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    dump_database()
    for item in ROWS:
        device = one(db, item["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(item["fields"]),
            site="华为", page_url=item["url"], collect_date="2026-12-16",
            channel_type="官网", channel_note="硬件描述标题是该型号。", remark=item["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(item["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = "官网文档/型号精确匹配"
        device.source_level = "A"
        device.source_url = item["url"]
        device.evidence_file = None
        device.spec_summary = item["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for item in ROWS:
        device = one(db, item["standard_id"])
        template_id, original_price, old_rack, alias = prices[item["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(item["standard_id"])
        if float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(item["standard_id"])
        if device.downlink_ports or device.uplink_ports or device.switching_cap_gbps or device.is_archived:
            raise RuntimeError(item["standard_id"])
        if not device.spec_product_id or device.spec_product_id <= 46459:
            raise RuntimeError(item["standard_id"])
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if spec_id < 46438:
            continue
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for standard_id, summary in kept.items():
        if one(db, standard_id).spec_summary != summary:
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
    if detail.cell(2768, 2).value != "NET-03558" or detail.cell(2818, 2).value != "NET-03689":
        raise SystemExit("明细边界不对")
    if wb["待核"].max_row != 224 or wb["三方来源"].max_row != 427 or wb["并入别名"].max_row != 37 or params.max_row != 7502:
        raise SystemExit("附表边界不对")
    before = {excel_row: [detail.cell(excel_row, col).value for col in range(1, 17)] for excel_row in range(2, 2819)}
    located = {}
    for excel_row in range(2769, 2819):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    by_id = {item["standard_id"]: item for item in ROWS}
    edited = set()
    for standard_id in IDS:
        item = by_id[standard_id]
        hits = located.get(standard_id, [])
        if len(hits) != 1 or before[hits[0]][4] != "仍未找到" or "没有打开到该小节" not in (before[hits[0]][11] or ""):
            raise SystemExit(standard_id)
        excel_row = hits[0]
        _put(detail, excel_row, 5, item["disposition"])
        _put(detail, excel_row, 8, item["url"])
        _put(detail, excel_row, 10, len(item["fields"]))
        _put(detail, excel_row, 11, item["summary"])
        _put(detail, excel_row, 12, item["basis"])
        _put(detail, excel_row, 13, "高")
        _put(detail, excel_row, 14, "官网")
        _put(detail, excel_row, 15, "华为")
        _put(detail, excel_row, 16, None)
        edited.add(excel_row)
        for section, name, value in item["fields"]:
            param_row = params.max_row + 1
            for col, cell in enumerate(["网络", standard_id, HW, item["model"], item["disposition"], section, name, value], 1):
                _put(params, param_row, col, cell)
    for excel_row, values in before.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if excel_row not in edited and now != values:
            raise SystemExit(f"第 {excel_row} 行被改动")
        if excel_row in edited:
            for col in (1, 2, 3, 4, 6, 7, 9):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(standard_id)
    if len(edited) != 5 or params.max_row != 7512 or wb["待核"].max_row != 224 or wb["三方来源"].max_row != 427:
        raise SystemExit("数量不对")
    urls = [detail.cell(located[standard_id][0], 8).value for standard_id in IDS]
    if len(set(urls)) != 5:
        raise SystemExit("链接重复")
    detail.auto_filter.ref = "A1:P2818"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 5 条改为完全匹配：S5701-28X-LI-24S-AC、S5710-28C-PWR-LI、S5710-52X-LI-AC、S5720-28TP-PWR-LI-ACL、S5720-28X-LI-24S-DC。")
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

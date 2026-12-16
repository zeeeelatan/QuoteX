"""改 NET-03098 的原行，并追加 NET-03113 到 NET-03175 里还没有规格页的 50 条。

不改已经写入的机箱，不改原来的待核行，不改跳过的 13 条 OptiX。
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
BATCH = "网络规格补采20261216-b49"
HW = "华为/HUAWEI"
M1D_URL = "https://support.huawei.com/enterprise/zh/doc/EDOC1100560093/a443be51"
OSN1800 = "https://e.huawei.com/cn/products/optical-transmission/osn-1800"
SKIPPED = {
    "NET-03122": 43097, "NET-03123": 43098, "NET-03124": 43099, "NET-03125": 43100,
    "NET-03126": 43101, "NET-03127": 43102, "NET-03128": 43103, "NET-03150": 43045,
    "NET-03154": 43039, "NET-03155": 43040, "NET-03165": 41563, "NET-03166": 41564,
    "NET-03167": 41565,
}
M1D = {
    "standard_id": "NET-03098", "model": "NE8000 M1D", "disposition": "待核", "url": M1D_URL,
    "basis": "小节标题是 NetEngine 8000 M1D。各订货号高度都是1U，交流订货号典型功耗132.2瓦，直流订货号132.4瓦，固定端口使能也不相同，整行待核，不写库。没有抄 M1C、M6 或 M6K。",
    "fields": [],
}


def search(model: str) -> str:
    return (
        "https://support.huawei.com/enterprisesearch/#/index?keyword="
        + model.replace(" ", "%20").replace("+", "%2B")
        + "&lang=zh&searchType=searchAll"
    )


def series(standard_id, model, url, basis):
    summary = "系列页，各款槽位不同，没有写入某一款的槽位"
    return {
        "standard_id": standard_id, "model": model, "disposition": "系列级参数", "url": url,
        "summary": summary, "basis": basis, "fields": [("说明", "系列", summary)], "rack": None,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/系列页", "note": "系列页，没有挑其中一款的槽位。",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


def plain(standard_id, model):
    return miss(standard_id, model, search(model), f"按型号检索后，没有标题是 {model} 的硬件描述。没有按型号里的数字猜槽位或速率。")


WRITTEN = [
    series("NET-03121", "OptiX OSN 1800", OSN1800,
           "已打开 OptiX OSN 1800 产品页。同一页下列出多个子框，已有规格的子框高度并不相同，没有把其中一款的槽位写到系列名上，也没有改那 7 条。"),
]
UNWRITTEN = [
    miss("NET-03113", "OptiX 2500+(Metro 3000)", search("OptiX 2500+(Metro 3000)"),
         "按型号检索后，没有标题是 OptiX 2500+(Metro 3000) 的硬件描述。括号是型号的一部分，没有因为标题少了括号就改名。"),
    plain("NET-03114", "OptiX BWS 1600G"),
    plain("NET-03115", "OptiX BWS 320G"),
    plain("NET-03116", "OptiX Metro 100"),
    plain("NET-03117", "OptiX Metro 1000"),
    plain("NET-03118", "OptiX OSN 1500A"),
    plain("NET-03119", "OptiX OSN 1500B"),
    plain("NET-03120", "OptiX OSN 1500C"),
    plain("NET-03129", "OptiX OSN 2000"),
    plain("NET-03130", "OptiX OSN 2500"),
    plain("NET-03131", "OptiX OSN 3500"),
    plain("NET-03132", "OptiX OSN 3500 II"),
    plain("NET-03133", "OptiX OSN 3580"),
    plain("NET-03134", "OptiX OSN 3800"),
    plain("NET-03135", "OptiX OSN 500"),
    plain("NET-03136", "OptiX OSN 550"),
    plain("NET-03137", "OptiX OSN 580"),
    plain("NET-03138", "OptiX OSN 6800"),
    plain("NET-03139", "OptiX OSN 7500"),
    plain("NET-03140", "OptiX OSN 7500 II"),
    plain("NET-03141", "OptiX OSN 850"),
    plain("NET-03142", "OptiX OSN 880"),
    plain("NET-03143", "OptiX OSN 8800"),
    plain("NET-03144", "OptiX OSN 9500"),
    plain("NET-03145", "OptiX OSN 9560"),
    plain("NET-03146", "OptiX OSN 9600 U32"),
    plain("NET-03147", "OptiX OSN 9600 U64"),
    miss("NET-03148", "OptiX OSN 9800 M05", "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-9800-m05-pid-23880380",
         "已打开 OptiX OSN 9800 M05 的产品文档页，列出硬件描述和安装指南，没有打开到该子框自己的技术指标。彩页把 M05、M12、M24 写在一起，高度也不一致，没有写入，没有抄 M24。"),
    miss("NET-03149", "OptiX OSN 9800 M12", "https://support.huawei.com/enterprise/en/optical-transmission/optix-osn-9800-m12-pid-23815286",
         "已打开 OptiX OSN 9800 M12 的产品文档页，列出的是快速安装指南。彩页写 7.8U，产品页写 7U，没有写入，没有抄 M24 或 M05。"),
    plain("NET-03151", "OptiX OSN 9800 P32"),
    plain("NET-03152", "OptiX OSN 9800 P32C"),
    plain("NET-03153", "OptiX OSN 9800 U16"),
    plain("NET-03156", "OptiX OSN 9800 U64"),
    plain("NET-03157", "OptiX OSN 9800 U64E"),
    plain("NET-03158", "OptiX OSN 9800 UPS"),
    plain("NET-03159", "OptiX PTN 1900"),
    plain("NET-03160", "OptiX PTN 3900"),
    plain("NET-03161", "OptiX PTN 3900-8"),
    plain("NET-03162", "OptiX PTN 7900-12"),
    plain("NET-03163", "OptiX PTN 7900-24"),
    plain("NET-03164", "OptiX PTN 7900-32"),
    plain("NET-03168", "OptiX PTN 905"),
    plain("NET-03169", "OptiX PTN 905A"),
    plain("NET-03170", "OptiX PTN 905B"),
    plain("NET-03171", "OptiX PTN 905E"),
    plain("NET-03172", "OptiX PTN 906A"),
    plain("NET-03173", "OptiX PTN 910"),
    plain("NET-03174", "OptiX PTN 910E-F"),
    plain("NET-03175", "OptiX PTN 910-F"),
]
TARGETS = WRITTEN + UNWRITTEN


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    if len(ids) != 50 or len(ids) != len(set(ids)):
        raise RuntimeError("ids")
    expected = {f"NET-{number:05d}" for number in range(3113, 3176)} - set(SKIPPED)
    if set(ids) != expected:
        raise RuntimeError(set(ids) ^ expected)
    if "U" in blob(WRITTEN[0]) or "瓦" in blob(WRITTEN[0]):
        raise RuntimeError("series")
    if "7.8" in blob(TARGETS[0]) or "132.2" in "".join(blob(row) for row in TARGETS):
        raise RuntimeError("copied")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"系列级参数": 1, "仍未找到": 49}:
        raise RuntimeError(counts)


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
    check_lists()
    device = one(db, M1D["standard_id"])
    if device.model != M1D["model"] or device.spec_product_id or device.is_archived:
        raise RuntimeError("M1D")
    m1d_snap = (device.template_id, device.original_price, device.rack_units, device.alias, device.model)
    prices = {}
    for row in TARGETS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HW or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    kept = {}
    for standard_id, spec_id in SKIPPED.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id:
            raise RuntimeError(standard_id)
        kept[standard_id] = (item.spec_product_id, item.model, item.original_price, item.template_id, item.rack_units, item.alias)
    neighbor = one(db, "NET-03112")
    neighbor_snap = (neighbor.spec_product_id, neighbor.model, neighbor.original_price, neighbor.template_id)
    chassis = one(db, "NET-03108")
    chassis_snap = (chassis.spec_product_id, chassis.rack_units, chassis.spec_summary)
    dump_database()
    row = WRITTEN[0]
    item = one(db, row["standard_id"])
    spec = DeviceSpecProduct(
        batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
        device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
        site="华为", page_url=row["url"], collect_date="2026-12-16",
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
    fresh = one(db, row["standard_id"])
    template_id, original_price, old_rack, alias = prices[row["standard_id"]]
    if fresh.template_id != template_id or fresh.original_price != original_price or fresh.alias != alias or fresh.model != row["model"]:
        raise RuntimeError(row["standard_id"])
    if float(fresh.rack_units or 0) != float(old_rack or 0) or fresh.downlink_ports or fresh.uplink_ports or fresh.switching_cap_gbps:
        raise RuntimeError(row["standard_id"])
    m1d = one(db, "NET-03098")
    if (m1d.template_id, m1d.original_price, m1d.rack_units, m1d.alias, m1d.model) != m1d_snap or m1d.spec_product_id:
        raise RuntimeError("M1D")
    for standard_id, snap in kept.items():
        item = one(db, standard_id)
        if (item.spec_product_id, item.model, item.original_price, item.template_id, item.rack_units, item.alias) != snap:
            raise RuntimeError(standard_id)
    if (one(db, "NET-03112").spec_product_id, one(db, "NET-03112").model, one(db, "NET-03112").original_price, one(db, "NET-03112").template_id) != neighbor_snap:
        raise RuntimeError("neighbor")
    if (one(db, "NET-03108").spec_product_id, one(db, "NET-03108").rack_units, one(db, "NET-03108").spec_summary) != chassis_snap:
        raise RuntimeError("X8")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending_sheet = wb["明细"], wb["参数明细"], wb["待核"]
    if detail.max_row != 2468 or detail.cell(2468, 2).value != "NET-03112":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(detail.max_row, 2).value}")
    if pending_sheet.max_row != 207 or wb["三方来源"].max_row != 396 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    located = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    hits = located.get("NET-03098", [])
    if len(hits) != 1 or detail.cell(hits[0], 4).value != "NE8000 M1D" or detail.cell(hits[0], 5).value != "仍未找到":
        raise SystemExit("M1D 原行不对")
    _put(detail, hits[0], 5, "待核")
    _put(detail, hits[0], 8, M1D_URL)
    _put(detail, hits[0], 10, 0)
    _put(detail, hits[0], 11, None)
    _put(detail, hits[0], 12, M1D["basis"])
    _put(detail, hits[0], 16, M1D["basis"])
    excel_row = pending_sheet.max_row + 1
    for col, cell in enumerate(["网络", "NET-03098", HW, "NE8000 M1D", M1D_URL, M1D["basis"]], 1):
        _put(pending_sheet, excel_row, col, cell)
    existing = set(located)
    for row in sorted(TARGETS, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], HW, row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
    if detail.max_row != 2518 or detail.cell(2468, 2).value != "NET-03112" or detail.cell(2469, 2).value != "NET-03113" or detail.cell(2518, 2).value != "NET-03175":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(2469, 2).value} {detail.cell(2518, 2).value}")
    if detail.cell(hits[0], 5).value != "待核" or pending_sheet.max_row != 208:
        raise SystemExit("M1D 待核没写上")
    if wb["三方来源"].max_row != 396 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending_sheet.auto_filter.ref = f"A1:F{pending_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-03098 改为待核。NET-03113 至 NET-03175 这 50 条：完全匹配 0，系列级参数 1，三方 0，仍未找到 49，待核 0，并入别名 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 1, 0, 49, 0, 0, "M1D", "待核")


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

"""这 44 条只改原行。三方标题对上才写入，前缀或括号差别并入已写的那一条。"""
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
BATCH = "网络规格补采20261216-b52b"
HW = "华为/HUAWEI"
QA2T = "https://detail.zol.com.cn/1421/1420498/param.shtml"
QA2P = "https://detail.zol.com.cn/1419/1418635/param.shtml"
Z2318AC = "https://detail.zol.com.cn/173/172698/param.shtml"
Z2318SI = "https://detail.zol.com.cn/173/172699/param.shtml"
Z2309AC = "https://detail.zol.com.cn/173/172743/param.shtml"
Z2309DC = "https://detail.zol.com.cn/173/172666/param.shtml"
Z2326AC = "https://detail.zol.com.cn/173/172727/param.shtml"
Z2326SI = "https://detail.zol.com.cn/173/172702/param.shtml"
Z2326PWR = "https://detail.zol.com.cn/255/254447/param.shtml"
PK = "https://detail.zol.com.cn/pk/172697_172699.shtml"
NONE = "中关村没有标题正好是这一款的参数页。打开过的页是别的型号，没有抄它的口数，也没有抄 S2700，没有把 LS 猜成 S2026。"


def third(standard_id, model, url, summary, basis, fields, rack=None):
    return {
        "standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "低", "source_kind": "三方", "source_name": "中关村",
        "level": "C", "method": "三方页面/型号精确匹配", "note": "中关村标题是该型号，置信度低。",
    }


def hold(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": [], "rack": None}


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


def merged(standard_id, model, url, basis, target, target_id):
    return {
        "standard_id": standard_id, "model": model, "disposition": "并入别名", "url": url,
        "basis": basis, "fields": [], "rack": None, "target": target, "target_id": target_id,
    }


WRITTEN = [
    third("NET-03347", "S1730S-S8P4S-QA2", QA2P,
          "8个PoE+千兆电口，4个千兆光口；机箱高度1U",
          "中关村参数页标题是华为S1730S-S8P4S-QA2。端口写了8个PoE+千兆电口和4个千兆光口，机箱高度1U。电源功率没有写，没有补功耗，也没有抄 A1 的 38.6 瓦。",
          [("接口", "端口", "8个PoE+千兆电口，4个千兆光口"), ("结构", "高度", "机箱高度1U")],
          1.0),
    third("NET-03369", "Quidway S2326TP-PWR-EI", Z2326PWR,
          "24个百兆电口，2个千兆Combo口；背板带宽8.8Gbps",
          "中关村参数页标题是华为Quidway S2326TP-PWR-EI。端口写了24个百兆电口和2个千兆Combo口，背板带宽8.8Gbps。电源功率没有写。没有抄不带 PWR 那一页的 32Gbps。",
          [("接口", "端口", "24个百兆电口，2个千兆Combo口")]),
    third("NET-03383", "S2309TP-EI(DC)", Z2309DC,
          "8个百兆电口，1个千兆Combo口；输入电压为直流",
          "中关村参数页标题是华为Quidway S2309TP-EI(DC)。端口写了8个百兆电口和1个千兆Combo口，输入电压是直流-48伏至-60伏。这是输入电压，不是整机功耗。没有并进交流款。",
          [("接口", "端口", "8个百兆电口，1个千兆Combo口")]),
    third("NET-03385", "S2318TP-EI(AC)", Z2318AC,
          "16个百兆电口，2个千兆Combo口",
          "中关村参数页标题是华为Quidway S2318TP-EI(AC)。端口数量18个，描述是16个百兆电口和2个千兆Combo口。电源功率没有写。没有抄直流款。",
          [("接口", "端口", "16个百兆电口，2个千兆Combo口")]),
    third("NET-03387", "S2318TP-SI", Z2318SI,
          "16个百兆电口，2个千兆Combo口",
          "中关村参数页标题是华为Quidway S2318TP-SI。端口数量18个，描述是16个百兆电口和2个千兆Combo口。没有并进 EI。",
          [("接口", "端口", "16个百兆电口，2个千兆Combo口")]),
    third("NET-03391", "S2326TP-SI", Z2326SI,
          "24个百兆电口，2个千兆Combo口；背板带宽32Gbps",
          "中关村参数页标题是华为Quidway S2326TP-SI。端口写了24个百兆电口和2个千兆Combo口，背板带宽32Gbps。没有并进 EI，也没有抄 PWR 的 8.8Gbps。",
          [("接口", "端口", "24个百兆电口，2个千兆Combo口")]),
]
MERGES = [
    merged("NET-03382", "S2309TP-EI(AC)", Z2309AC,
           "页面标题是华为Quidway S2309TP-EI(AC)。不带 Quidway 的这一行并入已经写入的 NET-03366，没有再写一套口数。",
           "Quidway S2309TP-EI(AC)", "NET-03366"),
    merged("NET-03389", "S2326TP-EI-AC", Z2326AC,
           "和已经写入的 Quidway S2326TP-EI(AC) 只是连字符和括号不同。并入 NET-03368，没有再写一套口数。",
           "Quidway S2326TP-EI(AC)", "NET-03368"),
    merged("NET-03390", "S2326TP-PWR-EI", Z2326PWR,
           "页面标题是华为Quidway S2326TP-PWR-EI。不带 Quidway 的这一行并入 NET-03369，没有再写一套口数。",
           "Quidway S2326TP-PWR-EI", "NET-03369"),
]
UNWRITTEN = [
    hold("NET-03349", "S1730S-S8T4S-QA2", QA2T,
         "参数页标题是华为S1730S-S8T4S-QA2。同一页端口数量写8个，端口描述又写成8个电口加4个光口，包转发率写成18Mbps，文字还有10/H00和干兆。没有入库，也没有抄 A1。"),
    miss("NET-03350", "LS-2026", Z2318AC, NONE),
    miss("NET-03351", "LS-2126-EI-ENT-AC", Z2318AC, NONE),
    miss("NET-03352", "Quidway 2108-SI-ENT-AC", Z2318AC, NONE),
    miss("NET-03353", "Quidway 2116-EI-ENT-AC", Z2318AC, NONE),
    miss("NET-03354", "Quidway 2116-SI-ENT-AC", Z2318AC, NONE),
    miss("NET-03355", "Quidway 2126-SI-ENT-AC", Z2318AC, NONE),
    miss("NET-03356", "Quidway AR18-50", Z2318AC, NONE),
    miss("NET-03357", "Quidway E050", Z2318AC, "中关村没有标题是 Quidway E050 的参数页。没有使用 S3552 那一页。"),
    miss("NET-03358", "Quidway S2008C", Z2318AC, "中关村没有标题是 S2008C 的参数页，不能把带 Quidway 的这一行并入。"),
    miss("NET-03359", "Quidway S2008-DC48", Z2318AC, NONE),
    miss("NET-03360", "Quidway S2008-EI", Z2318AC, NONE),
    miss("NET-03361", "Quidway S2016-DC48", Z2318AC, NONE),
    miss("NET-03362", "Quidway S2016-EI", Z2318AC, "中关村没有标题是 S2016-EI 的参数页，不能并入。"),
    miss("NET-03363", "Quidway S2026B-DC48", Z2318AC, NONE),
    miss("NET-03364", "Quidway S2026C-SI", Z2318AC, NONE),
    miss("NET-03365", "Quidway S2026-DC48", Z2318AC, NONE),
    miss("NET-03367", "Quidway S2309TP-SI", Z2309DC, "打开的参数页标题是 S2309TP-EI(DC)，不是 SI。没有抄 8 个百兆口，也没有并进 EI。"),
    miss("NET-03370", "S2008C", Z2318AC, "中关村没有标题是 S2008C 的参数页。带 Quidway 的那一行也没有写入。"),
    miss("NET-03371", "S2008-HI", Z2318AC, NONE),
    miss("NET-03374", "S2008TP-MI", Z2318AC, NONE),
    miss("NET-03375", "S2016C", Z2318AC, NONE),
    miss("NET-03376", "S2016-EI", Z2318AC, "中关村没有标题是 S2016-EI 的参数页，没有并入。"),
    miss("NET-03377", "S2016-HI", Z2318AC, NONE),
    miss("NET-03378", "S2016TP-EA", Z2318AC, NONE),
    miss("NET-03379", "S2016TP-MI", Z2318AC, NONE),
    miss("NET-03380", "S2024C", Z2318AC, NONE),
    miss("NET-03384", "S2309TP-SI", Z2309AC, "打开的参数页标题是 S2309TP-EI(AC)，不是 SI。没有抄口数。"),
    miss("NET-03386", "S2318TP-EI(DC)", Z2318AC, "打开的参数页标题是 S2318TP-EI(AC)，不是直流款。没有抄 16 个口。"),
    miss("NET-03388", "S2326TP-EI(DC)", Z2326AC, "打开的参数页标题是 S2326TP-EI(AC)，不是直流款。没有抄 24 个口。"),
    miss("NET-03393", "S2352P-EI(DC)", PK, "打开的是 S2352P-EI(AC) 和 S2318TP-SI 的对比页，不是直流款。没有抄 48 个口。"),
    miss("NET-03394", "S2403H-EI", Z2318AC, NONE),
    miss("NET-03395", "S2403H-HI", Z2318AC, NONE),
    miss("NET-03396", "S2403TP-EA", Z2318AC, NONE),
    miss("NET-03397", "S2403TP-MI", Z2318AC, NONE),
]
ROWS = WRITTEN + MERGES + UNWRITTEN
IDS = [
    "NET-03347", "NET-03349", "NET-03350", "NET-03351", "NET-03352", "NET-03353", "NET-03354", "NET-03355",
    "NET-03356", "NET-03357", "NET-03358", "NET-03359", "NET-03360", "NET-03361", "NET-03362", "NET-03363",
    "NET-03364", "NET-03365", "NET-03367", "NET-03369", "NET-03370", "NET-03371", "NET-03374", "NET-03375",
    "NET-03376", "NET-03377", "NET-03378", "NET-03379", "NET-03380", "NET-03382", "NET-03383", "NET-03384",
    "NET-03385", "NET-03386", "NET-03387", "NET-03388", "NET-03389", "NET-03390", "NET-03391", "NET-03393",
    "NET-03394", "NET-03395", "NET-03396", "NET-03397",
]
TRIM = {
    46399: "8个百兆电口，1个千兆Combo口",
    46400: "24个百兆电口，2个千兆Combo口",
    46401: "48个百兆电口，2个百兆或千兆SFP口，2个千兆SFP口",
}
KEEP = {
    "NET-03345": 46396,
    "NET-03346": 46397,
    "NET-03348": 46398,
}


def check_lists() -> None:
    if [row["standard_id"] for row in sorted(ROWS, key=lambda item: item["standard_id"])] != IDS:
        raise RuntimeError("ids")
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"三方": 6, "并入别名": 3, "仍未找到": 34, "待核": 1}:
        raise RuntimeError(counts)
    if any("电源功率没有写" in value for row in WRITTEN for _, _, value in row["fields"]):
        raise RuntimeError("empty power")
    poe = next(row for row in WRITTEN if row["standard_id"] == "NET-03347")
    if "38.6" in poe["summary"] or "26.3" in poe["summary"]:
        raise RuntimeError("copied A1")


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
    prices = {}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HW or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units)
    kept = {}
    for standard_id, spec_id in KEEP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id:
            raise RuntimeError(standard_id)
        kept[standard_id] = (item.spec_summary, item.original_price, item.rack_units)
    for spec_id, summary in TRIM.items():
        spec = db.get(DeviceSpecProduct, spec_id)
        power_fields = [
            field for field in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id)
            if field.field_name == "功耗" and field.field_value == "电源功率没有写"
        ]
        if spec is None or len(power_fields) != 1:
            raise RuntimeError(spec_id)
        if summary not in (one(db, {46399: "NET-03366", 46400: "NET-03368", 46401: "NET-03392"}[spec_id]).spec_summary or ""):
            raise RuntimeError(spec_id)
    dump_database()
    for spec_id, summary in TRIM.items():
        spec = db.get(DeviceSpecProduct, spec_id)
        for field in list(db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id)):
            if field.field_name == "功耗":
                db.delete(field)
        spec.field_count = 1
        owner = one(db, {46399: "NET-03366", 46400: "NET-03368", 46401: "NET-03392"}[spec_id])
        owner.spec_summary = summary
        owner.switching_cap_gbps = None
        owner.downlink_ports = None
        owner.uplink_ports = None
    for row in WRITTEN:
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type="三方", channel_note=row["note"], remark=row["basis"], pdf_filename=None,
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
        if row["rack"] is not None:
            item.rack_units = row["rack"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    for row in MERGES:
        extra = one(db, row["standard_id"])
        base = one(db, row["target_id"])
        current = base.alias or ""
        if row["model"] not in [part.strip() for part in current.split(";") if part.strip()]:
            base.alias = f"{current}; {row['model']}" if current else row["model"]
        extra.is_archived = True
        extra.archive_reason = f"并入 {base.model}（{base.standard_id}）。{row['basis']}"
        extra.source_url = row["url"]
    db.flush()
    for row in WRITTEN + UNWRITTEN:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        expect = row["rack"] if row.get("rack") is not None else old_rack
        if item.template_id != template_id or item.original_price != original_price or float(item.rack_units or 0) != float(expect or 0):
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
    for row in MERGES:
        extra = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        if not extra.is_archived or not (extra.archive_reason or "").startswith("并入") or extra.spec_product_id:
            raise RuntimeError(row["standard_id"])
        if extra.original_price != original_price or float(extra.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if row["model"] not in (one(db, row["target_id"]).alias or ""):
            raise RuntimeError(row["target_id"])
    for spec_id, summary in TRIM.items():
        fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).all()
        if any(field.field_name == "功耗" for field in fields) or len(fields) != 1:
            raise RuntimeError(spec_id)
    for standard_id, (summary, price, rack) in kept.items():
        item = one(db, standard_id)
        if item.spec_summary != summary or item.original_price != price or float(item.rack_units or 0) != float(rack or 0):
            raise RuntimeError(standard_id)
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, third_sheet, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 2668 or detail.cell(2668, 2).value != "NET-03397" or detail.cell(2618, 2).value != "NET-03340":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if pending.max_row != 211 or third_sheet.max_row != 411 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    before = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(2, detail.max_row + 1)}
    located = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    for spec_id, summary in (("NET-03366", TRIM[46399]), ("NET-03368", TRIM[46400]), ("NET-03392", TRIM[46401])):
        excel_row = located[spec_id][0]
        if detail.cell(excel_row, 10).value != 2:
            raise SystemExit(spec_id)
        _put(detail, excel_row, 10, 1)
        _put(detail, excel_row, 11, summary)
    for standard_id, name in (("NET-03366", "S2309TP-EI(AC)"), ("NET-03368", "S2326TP-EI-AC")):
        _put(detail, located[standard_id][0], 7, name)
    drop = []
    for excel_row in range(2, params.max_row + 1):
        if params.cell(excel_row, 2).value in {"NET-03366", "NET-03368", "NET-03392"} and params.cell(excel_row, 7).value == "功耗":
            drop.append(excel_row)
    for excel_row in reversed(drop):
        params.delete_rows(excel_row)
    if len(drop) != 3:
        raise SystemExit("功耗字段行数不对")
    edited = set()
    third_added = pending_added = alias_added = 0
    by_id = {row["standard_id"]: row for row in ROWS}
    for standard_id in IDS:
        row = by_id[standard_id]
        hits = located.get(standard_id, [])
        if len(hits) != 1:
            raise SystemExit(standard_id)
        excel_row = hits[0]
        current = before[excel_row]
        if current[3] != row["model"] or current[4] != "仍未找到":
            raise SystemExit(standard_id)
        written = bool(row["fields"])
        _put(detail, excel_row, 5, row["disposition"])
        _put(detail, excel_row, 6, row.get("target") or row["model"])
        _put(detail, excel_row, 7, row["model"] if row["disposition"] == "并入别名" else "")
        _put(detail, excel_row, 8, row["url"])
        _put(detail, excel_row, 10, len(row["fields"]) if written else 0)
        _put(detail, excel_row, 11, row.get("summary"))
        _put(detail, excel_row, 12, row["basis"])
        _put(detail, excel_row, 13, row.get("confidence"))
        _put(detail, excel_row, 14, row.get("source_kind"))
        _put(detail, excel_row, 15, row.get("source_name"))
        _put(detail, excel_row, 16, None if written or row["disposition"] == "并入别名" else row["basis"])
        edited.add(excel_row)
        if standard_id == "NET-03369":
            _put(detail, excel_row, 7, "S2326TP-PWR-EI")
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", standard_id, HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            third_added += 1
            third_row = third_sheet.max_row + 1
            for col, cell in enumerate(["网络", standard_id, HW, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_sheet, third_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            pending_row = pending.max_row + 1
            for col, cell in enumerate(["网络", standard_id, HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, cell)
        elif row["disposition"] == "并入别名":
            alias_added += 1
            alias_row = alias.max_row + 1
            for col, cell in enumerate(["网络", standard_id, row["model"], row["target"], row["target_id"], row["model"], row["basis"]], 1):
                _put(alias, alias_row, col, cell)
    allowed = edited | {located["NET-03366"][0], located["NET-03368"][0], located["NET-03392"][0]}
    for excel_row, values in before.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if excel_row not in allowed and now != values:
            raise SystemExit(f"第 {excel_row} 行被改动")
        if excel_row in edited:
            for col in (1, 2, 3, 4):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(f"{now[1]} 第 {col} 列被改动")
    for standard_id in KEEP:
        if [detail.cell(located[standard_id][0], col).value for col in range(1, 17)] != before[located[standard_id][0]]:
            raise SystemExit(standard_id)
    if detail.max_row != 2668 or third_added != 6 or pending_added != 1 or alias_added != 3:
        raise SystemExit(f"数量 {detail.max_row} {third_added} {pending_added} {alias_added}")
    if third_sheet.max_row != 417 or pending.max_row != 212 or alias.max_row != 34:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    alias.auto_filter.ref = f"A1:G{alias.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 44 条只改原行：新写入完全匹配 0、三方 6，并入别名 3，仍未找到 34，待核 1。三条旧三方删掉了空功耗字段。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 6, 3, 34, 1)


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

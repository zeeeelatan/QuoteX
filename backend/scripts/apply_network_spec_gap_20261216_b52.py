"""追加这一段华为接入交换机。只写标题点名该型号的那一页。"""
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
BATCH = "网络规格补采20261216-b52"
HW = "华为/HUAWEI"
DOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1000063010"
S1 = DOC + "/19e470f0"
S2700 = "https://support.huawei.com/enterprise/zh/doc/EDOC1000027342/b100eb47"
Z2309 = "https://detail.zol.com.cn/173/172743/param.shtml"
Z2326 = "https://detail.zol.com.cn/173/172727/param.shtml"
Z2352 = "https://detail.zol.com.cn/173/172697/param.shtml"
OLD = "打开的硬件描述标题是 S2700-EI，列出的是 S2700 型号，没有这一款。没有抄 S2700 的口数，也没有把 LS 型号猜成 S2026。"


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": 1.0,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "硬件描述标题是该型号。",
    }


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": None,
        "confidence": "低", "source_kind": "三方", "source_name": "中关村", "channel": "三方",
        "level": "C", "method": "三方页面/型号精确匹配", "note": "中关村标题是该型号，置信度低。",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


WRITTEN = [
    exact("NET-03345", "S1730S-S48T4X-A1", DOC + "/d6a8ab5d",
          "48个千兆电口，4个万兆光口；不支持PoE；最大功耗50.4瓦；机箱高度1U",
          "小节标题是 S1730S-S48T4X-A1。外观写了48个千兆电口和4个万兆光口。不支持PoE，最大功耗50.4瓦，机箱高度1U。没有抄 8 口，也没有抄 PoE 款的 76.1 瓦。",
          [("接口", "端口", "48个千兆电口，4个万兆光口，不支持PoE"), ("电源", "功耗", "最大功耗50.4瓦"), ("结构", "高度", "机箱高度1U")]),
    exact("NET-03346", "S1730S-S8P4S-A1", DOC + "/ca3d04e7",
          "8个PoE+千兆电口，4个千兆光口；不用PoE时最大功耗38.6瓦，PoE满载162.6瓦；机箱高度1U",
          "小节标题是 S1730S-S8P4S-A1。外观写了8个PoE+千兆电口和4个千兆光口。不用PoE最大功耗38.6瓦，PoE满载162.6瓦，机箱高度1U。没有抄不带P的型号。",
          [("接口", "端口", "8个PoE+千兆电口，4个千兆光口"), ("电源", "功耗", "不用PoE时最大功耗38.6瓦，PoE满载162.6瓦"), ("结构", "高度", "机箱高度1U")]),
    exact("NET-03348", "S1730S-S8T4S-A1", DOC + "/a4210530",
          "8个千兆电口，4个千兆光口；不支持PoE；最大功耗26.3瓦；机箱高度1U",
          "小节标题是 S1730S-S8T4S-A1。外观写了8个千兆电口和4个千兆光口。不支持PoE，最大功耗26.3瓦，机箱高度1U。没有抄 PoE 款，也没有抄 48 口。",
          [("接口", "端口", "8个千兆电口，4个千兆光口，不支持PoE"), ("电源", "功耗", "最大功耗26.3瓦"), ("结构", "高度", "机箱高度1U")]),
    third("NET-03366", "Quidway S2309TP-EI(AC)", Z2309,
          "8个百兆电口，1个千兆Combo口；电源功率没有写",
          "中关村参数页标题是华为Quidway S2309TP-EI(AC)。端口描述是8个百兆电口和1个千兆Combo口。电源功率没有写。43.6毫米没有写成U。没有抄 24 口或 48 口。",
          [("接口", "端口", "8个百兆电口，1个千兆Combo口"), ("电源", "功耗", "电源功率没有写")]),
    third("NET-03368", "Quidway S2326TP-EI(AC)", Z2326,
          "24个百兆电口，2个千兆Combo口；电源功率没有写",
          "中关村参数页标题是华为Quidway S2326TP-EI(AC)。端口描述是24个百兆电口和2个千兆Combo口。电源功率没有写。没有抄 8 口，也没有抄 PWR。",
          [("接口", "端口", "24个百兆电口，2个千兆Combo口"), ("电源", "功耗", "电源功率没有写")]),
    third("NET-03392", "S2352P-EI(AC)", Z2352,
          "48个百兆电口，2个百兆或千兆SFP口，2个千兆SFP口；电源功率没有写",
          "中关村参数页标题是华为Quidway S2352P-EI(AC)。端口描述是48个百兆电口、2个百兆或千兆SFP口和2个千兆SFP口。电源功率没有写。没有抄直流款。",
          [("接口", "端口", "48个百兆电口，2个百兆或千兆SFP口，2个千兆SFP口"), ("电源", "功耗", "电源功率没有写")]),
]
UNWRITTEN = [
    miss("NET-03347", "S1730S-S8P4S-QA2", S1, "S1730S-S1 目录列出的是 S1730S-S8P4S-A1，没有 QA2。没有抄 A1 的 PoE 口。"),
    miss("NET-03349", "S1730S-S8T4S-QA2", S1, "S1730S-S1 目录列出的是 S1730S-S8T4S-A1，没有 QA2。没有抄 A1 的 8 个电口。"),
    miss("NET-03350", "LS-2026", S2700, OLD),
    miss("NET-03351", "LS-2126-EI-ENT-AC", S2700, OLD),
    miss("NET-03352", "Quidway 2108-SI-ENT-AC", S2700, OLD),
    miss("NET-03353", "Quidway 2116-EI-ENT-AC", S2700, OLD),
    miss("NET-03354", "Quidway 2116-SI-ENT-AC", S2700, OLD),
    miss("NET-03355", "Quidway 2126-SI-ENT-AC", S2700, OLD),
    miss("NET-03356", "Quidway AR18-50", S2700, OLD),
    miss("NET-03357", "Quidway E050", S2700, "没有打开到标题是 Quidway E050 的硬件描述。没有使用 S3552 那一页，也没有抄它的口数。"),
    miss("NET-03358", "Quidway S2008C", S2700, "官网没有标题是 S2008C 的硬件描述，不能把带 Quidway 的这一行并入。没有抄别的 8 口。"),
    miss("NET-03359", "Quidway S2008-DC48", S2700, OLD),
    miss("NET-03360", "Quidway S2008-EI", S2700, OLD),
    miss("NET-03361", "Quidway S2016-DC48", S2700, OLD),
    miss("NET-03362", "Quidway S2016-EI", S2700, "官网没有标题是 S2016-EI 的硬件描述，不能把带 Quidway 的这一行并入。"),
    miss("NET-03363", "Quidway S2026B-DC48", S2700, OLD),
    miss("NET-03364", "Quidway S2026C-SI", S2700, OLD),
    miss("NET-03365", "Quidway S2026-DC48", S2700, OLD),
    miss("NET-03367", "Quidway S2309TP-SI", Z2309, "打开的参数页标题是 Quidway S2309TP-EI(AC)，不是 SI。没有抄 8 个百兆口。"),
    miss("NET-03369", "Quidway S2326TP-PWR-EI", Z2326, "打开的参数页标题是 Quidway S2326TP-EI(AC)，不是 PWR。没有抄 24 个口。"),
    miss("NET-03370", "S2008C", S2700, "官网没有标题是 S2008C 的硬件描述。带 Quidway 的那一行也没有写成第二套规格。"),
    miss("NET-03371", "S2008-HI", S2700, OLD),
    miss("NET-03374", "S2008TP-MI", S2700, OLD),
    miss("NET-03375", "S2016C", S2700, OLD),
    miss("NET-03376", "S2016-EI", S2700, "官网没有标题是 S2016-EI 的硬件描述，没有并入带 Quidway 的那一行。"),
    miss("NET-03377", "S2016-HI", S2700, OLD),
    miss("NET-03378", "S2016TP-EA", S2700, OLD),
    miss("NET-03379", "S2016TP-MI", S2700, OLD),
    miss("NET-03380", "S2024C", S2700, OLD),
    miss("NET-03382", "S2309TP-EI(AC)", Z2309, "打开的参数页标题带 Quidway。官网没有去掉前缀的标题，没有并入，也没有再写一套口数。"),
    miss("NET-03383", "S2309TP-EI(DC)", Z2309, "打开的参数页是交流款，不是直流款。没有抄 8 个百兆口。"),
    miss("NET-03384", "S2309TP-SI", Z2309, "打开的参数页标题是 EI(AC)，不是 SI。没有抄。"),
    miss("NET-03385", "S2318TP-EI(AC)", S2700, OLD),
    miss("NET-03386", "S2318TP-EI(DC)", S2700, OLD),
    miss("NET-03387", "S2318TP-SI", S2700, OLD),
    miss("NET-03388", "S2326TP-EI(DC)", Z2326, "打开的参数页是交流款，不是直流款。没有抄 24 个口。"),
    miss("NET-03389", "S2326TP-EI-AC", Z2326, "打开的标题是 Quidway S2326TP-EI(AC)。官网没有写明连字符写法是同一型号，没有并入，也没有抄口数。"),
    miss("NET-03390", "S2326TP-PWR-EI", Z2326, "打开的参数页不是 PWR。没有抄 24 个口。"),
    miss("NET-03391", "S2326TP-SI", Z2326, "打开的参数页标题是 EI(AC)，不是 SI。没有抄。"),
    miss("NET-03393", "S2352P-EI(DC)", Z2352, "打开的参数页是交流款，不是直流款。没有抄 48 个百兆口。"),
    miss("NET-03394", "S2403H-EI", S2700, OLD),
    miss("NET-03395", "S2403H-HI", S2700, OLD),
    miss("NET-03396", "S2403TP-EA", S2700, OLD),
    miss("NET-03397", "S2403TP-MI", S2700, OLD),
]
TARGETS = UNWRITTEN + WRITTEN
IDS = [
    "NET-03345", "NET-03346", "NET-03347", "NET-03348", "NET-03349", "NET-03350", "NET-03351", "NET-03352",
    "NET-03353", "NET-03354", "NET-03355", "NET-03356", "NET-03357", "NET-03358", "NET-03359", "NET-03360",
    "NET-03361", "NET-03362", "NET-03363", "NET-03364", "NET-03365", "NET-03366", "NET-03367", "NET-03368",
    "NET-03369", "NET-03370", "NET-03371", "NET-03374", "NET-03375", "NET-03376", "NET-03377", "NET-03378",
    "NET-03379", "NET-03380", "NET-03382", "NET-03383", "NET-03384", "NET-03385", "NET-03386", "NET-03387",
    "NET-03388", "NET-03389", "NET-03390", "NET-03391", "NET-03392", "NET-03393", "NET-03394", "NET-03395",
    "NET-03396", "NET-03397",
]
SKIP = {"NET-03372": 40802, "NET-03373": 40975, "NET-03381": 40803}


def blob(row):
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    if [row["standard_id"] for row in sorted(TARGETS, key=lambda item: item["standard_id"])] != IDS:
        raise RuntimeError("ids")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 3, "三方": 3, "仍未找到": 44}:
        raise RuntimeError(counts)
    by_id = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "PoE+" in by_id["NET-03348"] or "38.6" in by_id["NET-03348"] or "48个" in by_id["NET-03348"]:
        raise RuntimeError("copied T")
    if "26.3" in by_id["NET-03346"] or "50.4" in by_id["NET-03346"] or "48个" in by_id["NET-03346"]:
        raise RuntimeError("copied P")
    if "26.3" in by_id["NET-03345"] or "38.6" in by_id["NET-03345"] or "PoE+" in by_id["NET-03345"] or "76.1" in by_id["NET-03345"]:
        raise RuntimeError("copied 48")
    if "24个" in by_id["NET-03366"] or "48个" in by_id["NET-03366"]:
        raise RuntimeError("copied 2309")
    if "8个百兆" in by_id["NET-03368"] or "48个" in by_id["NET-03368"]:
        raise RuntimeError("copied 2326")
    if "24个" in by_id["NET-03392"] or "Combo" in by_id["NET-03392"]:
        raise RuntimeError("copied 2352")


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
    for row in TARGETS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HW or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id:
            raise RuntimeError(standard_id)
    kept = one(db, "NET-03247")
    if kept.spec_product_id != 46395 or kept.spec_summary != "最大功耗44.6瓦；外形442.0×220.0×43.6毫米，手册没有写U":
        raise RuntimeError("52GR")
    summary_kept = kept.spec_summary
    dump_database()
    for row in WRITTEN:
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
        if row["rack"] is not None:
            item.rack_units = row["rack"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
        db.flush()
        fresh = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        expected_rack = row["rack"] if row["rack"] is not None else old_rack
        if fresh.template_id != template_id or fresh.original_price != original_price or fresh.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(fresh.rack_units or 0) != float(expected_rack or 0) or fresh.downlink_ports or fresh.uplink_ports or fresh.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, _alias = prices[row["standard_id"]]
        if item.spec_product_id or item.original_price != original_price or float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
    if one(db, "NET-03247").spec_summary != summary_kept:
        raise RuntimeError("52GR changed")
    for standard_id, spec_id in SKIP.items():
        if one(db, standard_id).spec_product_id != spec_id:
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
    detail, params, third_sheet = wb["明细"], wb["参数明细"], wb["三方来源"]
    if detail.max_row != 2618 or detail.cell(2618, 2).value != "NET-03340":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if wb["待核"].max_row != 211 or third_sheet.max_row != 408 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    by_id = {row["standard_id"]: row for row in TARGETS}
    third_added = 0
    for standard_id in IDS:
        row = by_id[standard_id]
        if standard_id in existing or standard_id in SKIP:
            raise SystemExit(standard_id)
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", standard_id, HW, row["model"], row["disposition"], row["model"], "",
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", standard_id, HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            excel_row = third_sheet.max_row + 1
            for col, cell in enumerate(["网络", standard_id, HW, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_sheet, excel_row, col, cell)
    if detail.max_row != 2668 or detail.cell(2618, 2).value != "NET-03340" or detail.cell(2619, 2).value != "NET-03345" or detail.cell(2668, 2).value != "NET-03397":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if third_added != 3 or third_sheet.max_row != 411 or wb["待核"].max_row != 211 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-03345 至 NET-03397 跳过已有规格的 3 条后这 50 条：完全匹配 3，系列级参数 0，三方 3，仍未找到 44，待核 0，并入别名 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 3, 0, 3, 44, 0, 0)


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

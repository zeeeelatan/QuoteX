"""改 NET-03068 到 NET-03104 里这 24 条原来指向别的机箱目录的行。

不改已经写入的 9 条，不改原来的 7 条待核，不改跳过的 4 条。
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
BATCH = "网络规格补采20261216-b48b"
HW = "华为/HUAWEI"
M2 = "https://support.huawei.com/enterprise/zh/doc/EDOC1100546042/"
MGUIDE = "https://support.huawei.com/enterprise/zh/doc/EDOC1100338500"
NE5 = "https://support.huawei.com/enterprise/zh/doc/EDOC1100410969/13e7e780"
M14K = "https://support.huawei.com/enterprise/zh/doc/EDOC1100518179/fb2cbf"
M1A = "https://support.huawei.com/enterprise/zh/doc/EDOC1100518181/d4294ade"
M6DOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1100560093/"
EOS = "https://support.huawei.com/enterprise/zh/bulletins-product/ENEWS2000016904"
F1A = "https://support.huawei.com/enterprise/en/doc/EDOC1100465714/18d93d78/chassis"
KEPT_WRITTEN = {
    "NET-03059": 46342, "NET-03060": 46343, "NET-03061": 46344, "NET-03062": 46345,
    "NET-03063": 46346, "NET-03069": 46347, "NET-03084": 46348, "NET-03091": 46349,
    "NET-03108": 46350,
}
KEPT_SKIP = {"NET-03076": 41496, "NET-03079": 41513, "NET-03081": 41507, "NET-03101": 41533}
KEPT_PENDING = ["NET-03064", "NET-03065", "NET-03066", "NET-03094", "NET-03105", "NET-03106", "NET-03107"]
FORBIDDEN = ("a182232/chassis", "EDOC1100518179/61857a8f")


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def exact(standard_id, model, url, summary, basis, fields, rack):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "官网硬件描述点名该型号。",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


def pending(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": [], "rack": None}


def search(model: str) -> str:
    return (
        "https://support.huawei.com/enterprisesearch/#/index?keyword="
        + model.replace(" ", "%20")
        + "&lang=zh&searchType=searchAll"
    )


WRITTEN = [
    exact("NET-03071", "NE40E-M16A", MGUIDE,
          "业务槽16个；机箱高度8U；直流NPU-240典型696瓦、交流706瓦，直流NPU-480典型1072瓦、交流1112瓦，直流NPU-1T典型1197瓦、交流1252瓦",
          "《NE40E-M 硬件指南》小节标题是 NE40E-M16A，只有一个订货号。槽位表写接口卡1到16。端口取决于板卡，没有写固定口数。没有抄 NE40E-M8A，也没有抄已有的 NE40E-X16A。",
          rows(("结构", "槽位", "业务槽16个"),
               ("结构", "高度", "机箱高度8U"),
               ("电源", "功耗", "直流NPU-240典型696瓦、交流706瓦，直流NPU-480典型1072瓦、交流1112瓦，直流NPU-1T典型1197瓦、交流1252瓦")),
          8.0),
    exact("NET-03072", "NE40E-M2K", M2 + "ee5b46ac",
          "接口卡槽2个，另有固定接口槽；机箱高度2U；直流典型271瓦，交流典型309瓦",
          "小节标题是 NE40E-M2K。两个订货号都是2U，功耗都是直流271瓦、交流309瓦。固定接口槽没有写出端口类型。没有抄 NE40E-M2K-B。",
          rows(("结构", "槽位", "接口卡槽2个，另有固定接口槽"),
               ("结构", "高度", "机箱高度2U"),
               ("电源", "功耗", "直流典型271瓦，交流典型309瓦")),
          2.0),
    exact("NET-03073", "NE40E-M2K-B", M2 + "642c91b7",
          "接口卡槽2个，另有固定接口槽；机箱高度2U；直流典型210瓦，交流典型238瓦",
          "小节标题是 NE40E-M2K-B。两个订货号都是2U，功耗都是直流210瓦、交流238瓦。没有抄 NE40E-M2K。",
          rows(("结构", "槽位", "接口卡槽2个，另有固定接口槽"),
               ("结构", "高度", "机箱高度2U"),
               ("电源", "功耗", "直流典型210瓦，交流典型238瓦")),
          2.0),
    exact("NET-03092", "NE5000E-X16A", NE5,
          "业务槽16个；机箱高度40U；典型功耗随配置为10000瓦、11000瓦或13000瓦",
          "同一页里标题是 NE5000E-X16A 的那一节。四个订货号都是40U、业务槽16个，功耗行一致。端口取决于板卡，没有写固定口数，也没有把20或16从型号名猜进来。没有抄 NE5000E-20 的49.5U，也没有抄 NE40E-X16A。",
          rows(("结构", "槽位", "业务槽16个"),
               ("结构", "高度", "机箱高度40U"),
               ("电源", "功耗", "典型功耗随配置为10000瓦、11000瓦或13000瓦")),
          40.0),
]
UNWRITTEN = [
    miss("NET-03068", "NE40E - X8A - H", search("NE40E-X8A-H"),
         "按型号检索后，没有标题是 NE40E-X8A-H 的硬件描述。没有改名，没有抄已有的 NE40E-X8A。"),
    miss("NET-03070", "NE40E-F1A-14H24Q", search("NE40E-F1A-14H24Q"),
         "按型号检索后，没有标题是 NE40E-F1A-14H24Q 的硬件描述。没有按 14H24Q 猜口数，也没有抄 NE8000 F1A-8H20Q。"),
    pending("NET-03074", "NE40E-M8A", MGUIDE,
            "小节标题是 NE40E-M8A。两个订货号机箱高度分别是5U和6U，对不上，整行待核，不写库。没有抄已有的 NE40E-X8A。"),
    miss("NET-03075", "NE40E-X16", EOS,
         "已打开 NE40E-X16、NE40E-X3、NE40E-X8 的停产公告。它点到 NE40E-X16，但不是硬件描述。没有抄已有的 NE40E-X16A，也没有按型号名猜槽位。"),
    miss("NET-03077", "NE40E-X16C", search("NE40E-X16C"),
         "按型号检索后，没有标题是 NE40E-X16C 的硬件描述。没有抄 NE40E-X16A。"),
    miss("NET-03078", "NE40E-X3", EOS,
         "已打开同一份停产公告。它点到 NE40E-X3，但不是硬件描述。没有抄已有的 NE40E-X3A。"),
    miss("NET-03080", "NE40E-X8", EOS,
         "已打开同一份停产公告。它点到 NE40E-X8，但不是硬件描述。没有抄已有的 NE40E-X8A，也没有抄已写入的 NE8000 X8。"),
    miss("NET-03082", "NE40E-X8AK", "https://support.huawei.com/enterprise/zh/doc/EDOC1100194062/494db27a",
         "已打开《NE40E-X8AK License使用指南》。标题是激活业务License，不是硬件描述。没有抄 NE40E-X8A。"),
    miss("NET-03083", "NE40E-X8C", search("NE40E-X8C"),
         "按型号检索后，没有标题是 NE40E-X8C 的硬件描述。没有抄 NE40E-X8A。"),
    miss("NET-03089", "NE5000E - X8 - H", NE5,
         "已打开这一份机框页，标题是 NE5000E-20 和 NE5000E-X16A，没有写成 NE5000E-X8-H 的硬件描述。没有改名，没有抄 NE40E-X8，也没有把 20 或 16 写成这一条的槽位。"),
    miss("NET-03093", "NE8000 F1A-8H20Q", F1A,
         "已打开《NetEngine 8000 F1A Hardware Description》的机箱目录，下面点了 NetEngine 8000 F1A-8H20Q，这一页没有该型号的技术指标表。没有按 8H20Q 猜口数，也没有抄已写入的 NE8000 X8。"),
    pending("NET-03095", "NE8000 M14K", M14K,
            "小节标题是 NetEngine 8000 M14K。两个订货号高度都是5U，典型功耗分别是829.5瓦和887.0瓦，对不上，整行待核，不写库。没有抄 M14 或已有的 M8。"),
    pending("NET-03096", "NE8000 M1A", M1A,
            "小节标题是 NetEngine 8000 M1A。各订货号高度都是1U，典型功耗分别是74.84瓦和74.7瓦，固定端口使能也不相同，整行待核，不写库。没有挑其中一种口数。"),
    pending("NET-03097", "NE8000 M1C", M6DOC + "3a272bf2",
            "小节标题是 NetEngine 8000 M1C。各订货号高度都是1U，典型功耗分别是89.21瓦和88.98瓦，固定端口使能也不相同，整行待核，不写库。没有抄 M1A。"),
    miss("NET-03098", "NE8000 M1D", "https://support.huawei.com/enterprise/zh/doc/EDOC1100518171/61857a8f",
         "已打开 NetEngine 8000 M6、M1C、M1D 这一份机箱目录，列表里有 M1D。这次读完的技术指标是 M1C、M6 和 M6K，没有把它们的功耗写到 M1D。"),
    pending("NET-03099", "NE8000 M6", M6DOC + "374d9a7",
            "小节标题是 NetEngine 8000 M6。直流订货号典型功耗是196.1瓦和205.8瓦，交流订货号是209.68瓦和220.07瓦，对不上，整行待核，不写库。额定输出功率没有当成整机功耗。没有抄 M6K。"),
    pending("NET-03100", "NE8000 M6K", M6DOC + "7bbd3507",
            "小节标题是 NetEngine 8000 M6K。直流订货号典型功耗196.1瓦，交流订货号209.68瓦，对不上，整行待核，不写库。没有抄 M6。"),
    miss("NET-03102", "NE8000 M1", search("NetEngine 8000 M1"),
         "按型号检索后，打开到的是 NetEngine 8000 M1A，没有标题是 NE8000 M1 的硬件描述。没有抄 M1A。"),
    miss("NET-03103", "NE8000 M10", search("NetEngine 8000 M10"),
         "按型号检索后，没有标题是 NE8000 M10 的硬件描述。没有抄 M14 或 M8。"),
    miss("NET-03104", "NE8000 M2", search("NetEngine 8000 M2"),
         "按型号检索后，没有标题是 NE8000 M2 的硬件描述。没有抄 M1 或 M6。"),
]
TARGETS = WRITTEN + UNWRITTEN


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    if len(ids) != 24 or len(ids) != len(set(ids)):
        raise RuntimeError("ids")
    expected = {
        "NET-03068", "NET-03070", "NET-03071", "NET-03072", "NET-03073", "NET-03074",
        "NET-03075", "NET-03077", "NET-03078", "NET-03080", "NET-03082", "NET-03083",
        "NET-03089", "NET-03092", "NET-03093", "NET-03095", "NET-03096", "NET-03097",
        "NET-03098", "NET-03099", "NET-03100", "NET-03102", "NET-03103", "NET-03104",
    }
    if set(ids) != expected:
        raise RuntimeError(set(ids) ^ expected)
    by = {row["standard_id"]: blob(row) for row in TARGETS}
    if "机箱高度8U" not in by["NET-03071"] or "业务槽16个" not in by["NET-03071"] or "271瓦" in by["NET-03071"] or "40U" in by["NET-03071"]:
        raise RuntimeError("M16A")
    if "271瓦" not in by["NET-03072"] or "210瓦" in by["NET-03072"] or "机箱高度2U" not in by["NET-03072"]:
        raise RuntimeError("M2K")
    if "210瓦" not in by["NET-03073"] or "271瓦" in by["NET-03073"]:
        raise RuntimeError("M2K-B")
    if "40U" not in by["NET-03092"] or "10000瓦" not in by["NET-03092"] or "49.5" in by["NET-03092"] or "15.8" in by["NET-03092"]:
        raise RuntimeError("X16A")
    for row in TARGETS:
        if any(token in (row.get("url") or "") for token in FORBIDDEN):
            raise RuntimeError(row["standard_id"])
        if row.get("downlink") or row.get("uplink"):
            raise RuntimeError("ports")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 4, "仍未找到": 14, "待核": 6}:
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
    prices = {}
    for row in TARGETS:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != HW or device.spec_product_id or device.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for standard_id, spec_id in {**KEPT_WRITTEN, **KEPT_SKIP}.items():
        device = one(db, standard_id)
        if device.spec_product_id != spec_id:
            raise RuntimeError(standard_id)
        kept[standard_id] = (device.spec_product_id, device.model, device.original_price, device.template_id, device.rack_units, device.alias, device.spec_summary)
    for standard_id in KEPT_PENDING:
        device = one(db, standard_id)
        if device.spec_product_id or device.is_archived:
            raise RuntimeError(standard_id)
        kept[standard_id] = (device.spec_product_id, device.model, device.original_price, device.template_id, device.rack_units, device.alias, device.spec_summary)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = None
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
        device.rack_units = row["rack"]
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias or device.model != row["model"]:
            raise RuntimeError(row["standard_id"])
        if device.downlink_ports or device.uplink_ports or device.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(row["rack"]):
            raise RuntimeError(row["standard_id"])
        if old_rack is None:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.spec_product_id or device.model != row["model"] or device.template_id != template_id or device.original_price != original_price or device.alias != alias or float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
    for standard_id, snap in kept.items():
        device = one(db, standard_id)
        if (device.spec_product_id, device.model, device.original_price, device.template_id, device.rack_units, device.alias, device.spec_summary) != snap:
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
    detail, params, pending_sheet = wb["明细"], wb["参数明细"], wb["待核"]
    third = wb["三方来源"]
    if detail.max_row != 2468 or detail.cell(2468, 2).value != "NET-03112" or detail.cell(2418, 2).value != "NET-03058":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(detail.max_row, 2).value}")
    if third.max_row != 396 or pending_sheet.max_row != 201 or wb["并入别名"].max_row != 31:
        raise SystemExit(f"附表边界不对 {third.max_row} {pending_sheet.max_row}")
    before = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(1, detail.max_row + 1)}
    params_before = params.max_row
    located: dict[str, list[int]] = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    edited = set()
    pending_added = 0
    for row in TARGETS:
        hits = located.get(row["standard_id"], [])
        if len(hits) != 1:
            raise SystemExit(row["standard_id"])
        excel_row = hits[0]
        current = before[excel_row]
        if current[3] != row["model"] or current[4] != "仍未找到" or current[5] != row["model"]:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        _put(detail, excel_row, 5, row["disposition"])
        _put(detail, excel_row, 8, row["url"])
        _put(detail, excel_row, 10, len(row["fields"]) if written else 0)
        _put(detail, excel_row, 11, row.get("summary"))
        _put(detail, excel_row, 12, row["basis"])
        _put(detail, excel_row, 13, row.get("confidence"))
        _put(detail, excel_row, 14, row.get("source_kind"))
        _put(detail, excel_row, 15, row.get("source_name"))
        _put(detail, excel_row, 16, None if written else row["basis"])
        edited.add(excel_row)
        if written:
            for section, name, value in row["fields"]:
                excel_row_param = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row_param, col, cell)
        if row["disposition"] == "待核":
            pending_added += 1
            excel_row_pending = pending_sheet.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending_sheet, excel_row_pending, col, cell)
    for excel_row, values in before.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if excel_row not in edited and now != values:
            raise SystemExit(f"第 {excel_row} 行被改动")
        if excel_row in edited:
            for col in (1, 2, 3, 4, 6, 7, 9):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(f"{now[1]} 第 {col} 列被改动")
    if detail.cell(located["NET-03060"][0], 5).value != "完全匹配" or detail.cell(located["NET-03108"][0], 5).value != "完全匹配":
        raise SystemExit("已写入的行被改")
    if detail.cell(located["NET-03064"][0], 5).value != "待核" or detail.cell(located["NET-03107"][0], 5).value != "待核":
        raise SystemExit("原待核行被改")
    if detail.max_row != 2468 or third.max_row != 396 or wb["并入别名"].max_row != 31:
        raise SystemExit("行数变了")
    if pending_added != 6 or pending_sheet.max_row != 207:
        raise SystemExit(f"待核行数 {pending_sheet.max_row}")
    if params.max_row != params_before + 12:
        raise SystemExit("参数行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending_sheet.auto_filter.ref = f"A1:F{pending_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 24 条只改原行：新写入 4，仍未找到 14，待核 6。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 4, 14, 6)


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

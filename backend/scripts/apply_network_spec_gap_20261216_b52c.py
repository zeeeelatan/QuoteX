"""这 30 条按各自全称改回原行。标题对上才写入，数字冲突的待核。"""
from __future__ import annotations

import os
import subprocess
import urllib.parse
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
BATCH = "网络规格补采20261216-b52c"
HW = "华为/HUAWEI"
OLD = "https://detail.zol.com.cn/173/172698/param.shtml"
FROZEN = list(range(46396, 46408))


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + urllib.parse.quote(keyword)


def third(standard_id, model, url, summary, basis, port, source_name):
    return {
        "standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
        "summary": summary, "basis": basis, "fields": [("接口", "端口", port)],
        "confidence": "低", "source_kind": "三方", "source_name": source_name,
        "level": "C", "method": "三方页面/型号精确匹配", "note": "三方标题是该型号，置信度低。",
    }


def hold(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": []}


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": []}


def searched(model: str) -> str:
    return (
        f"搜的全称是{model}。中关村打开的标题是综合搜索，没有标题正好是这一款的参数页。"
        "太平洋历史产品里没有这个全称的产品页。京东打开的标题是京东验证。没有抄 S2318 的口数。"
    )


WRITTEN = [
    third("NET-03351", "LS-2126-EI-ENT-AC", "https://product.pconline.com.cn/switch/huawei/195537.html",
          "24个10/100Base-T口；背板带宽9.6Gbps",
          "太平洋页面标题是华为LS-2126-EI-ENT-AC。接口数目24口，接口类型是10/100Base-T端口，背板带宽9.6Gbps。没有写功耗，也没有抄 S2318。",
          "24个10/100Base-T口", "太平洋"),
    third("NET-03359", "Quidway S2008-DC48", "https://detail.zol.com.cn/66/66231/param.shtml",
          "端口数量8个，扩展模块1个；背板带宽6.4Gbps",
          "中关村参数页标题是华为Quidway S2008-DC48。端口数量8个，扩展模块1个，接口介质是10/100Base-TX和100Base-FX，背板带宽6.4Gbps。电源功率没有数据，没有补功耗。",
          "端口数量8个，扩展模块1个，接口介质为10/100Base-TX和100Base-FX", "中关村"),
    third("NET-03371", "S2008-HI", "https://product.pconline.com.cn/switch/huawei/275503.html",
          "8个百兆电口，1个Console口；背板带宽19.2Gbps",
          "太平洋页面标题是华为S2008-HI。接口类型是8个10/100BASE-TX自适应端口和1个Console口，接口数目8口，背板带宽19.2Gbps。没有写功耗。",
          "8个10/100BASE-TX自适应端口，1个Console口", "太平洋"),
    third("NET-03374", "S2008TP-MI", "https://product.pconline.com.cn/switch/huawei/276007.html",
          "16个百兆电口，另有2个端口；背板带宽19.2Gbps",
          "太平洋页面标题是华为S2008TP-MI。接口类型写16个10/100TX加2个端口，接口数目写16口，背板带宽19.2Gbps。没有按型号名改成8口，也没有写功耗。",
          "16个10/100TX，另有2个端口", "太平洋"),
    third("NET-03378", "S2016TP-EA", "https://product.pconline.com.cn/switch/huawei/275510.html",
          "16个百兆电口，2个千兆电口或SFP；背板带宽19.2Gbps",
          "太平洋页面标题是华为S2016TP-EA。接口类型是16个10/100TX加2个千兆电口或SFP，接口数目16口，背板带宽19.2Gbps。没有写功耗。",
          "16个10/100TX，2个千兆电口或SFP", "太平洋"),
    third("NET-03380", "S2024C", "https://detail.zol.com.cn/51/50421/param.shtml",
          "24个10/100M以太网电口，扩展模块2个；背板带宽9.6Gbps",
          "中关村参数页标题是华为S2024C。端口数量是24个10/100M以太网电口，扩展模块2个，背板带宽9.6Gbps。电源功率没有数据，没有补功耗。太平洋另有带3Com的标题，没有并入。",
          "24个10/100M以太网电口，扩展模块2个", "中关村"),
    third("NET-03386", "S2318TP-EI(DC)", "https://detail.zol.com.cn/173/172662/param.shtml",
          "16个百兆电口，2个千兆Combo口；输入电压为直流；背板带宽32Gbps",
          "中关村参数页标题是华为Quidway S2318TP-EI(DC)。这一页自己的端口数量是18个，端口描述是16个百兆电口和2个千兆Combo口，输入电压是直流。电源功率没有数据，没有补功耗，也没有写成U。",
          "16个百兆电口，2个千兆Combo口", "中关村"),
    third("NET-03395", "S2403H-HI", "https://product.pconline.com.cn/switch/huawei/275496.html",
          "24个百兆电口，1个Console口；背板带宽19.2Gbps",
          "太平洋页面标题是华为S2403H-HI。接口类型是24个10/100BASE-TX自适应端口和1个Console口，接口数目24口，背板带宽19.2Gbps。没有写功耗。",
          "24个10/100BASE-TX自适应端口，1个Console口", "太平洋"),
    third("NET-03396", "S2403TP-EA", "https://detail.zol.com.cn/163/162928/param.shtml",
          "端口数量24个，扩展模块2个；背板带宽19.2Gbps",
          "中关村参数页标题是华为Quidway S2403TP-EA。端口数量24个，扩展模块2个，接口介质是百兆电口和SFP Combo，背板带宽19.2Gbps。端口描述空着，没有另编口数。电源功率没有数据。太平洋同一标题的背板也是19.2Gbps。",
          "端口数量24个，扩展模块2个，接口介质为百兆电口和SFP Combo", "中关村"),
]
UNWRITTEN = [
    hold("NET-03377", "S2016-HI", "https://detail.zol.com.cn/145/144970/param.shtml",
         "中关村参数页标题是华为Quidway S2016-HI，端口数量16个，扩展模块2个。太平洋页面标题也是华为S2016-HI，接口数目却是24口。两页对不上，没有入库。"),
    hold("NET-03397", "S2403TP-MI", "https://detail.zol.com.cn/173/172635/param.shtml",
         "中关村参数页标题是华为Quidway S2403TP-MI，背板带宽8.8Gbps，额定功率20瓦，端口数量24个，扩展模块2个。太平洋页面标题也是华为S2403TP-MI，背板带宽写成19.2Gbps。两页对不上，没有入库。"),
]
for standard_id, model in [
    ("NET-03350", "LS-2026"),
    ("NET-03352", "Quidway 2108-SI-ENT-AC"),
    ("NET-03353", "Quidway 2116-EI-ENT-AC"),
    ("NET-03354", "Quidway 2116-SI-ENT-AC"),
    ("NET-03355", "Quidway 2126-SI-ENT-AC"),
    ("NET-03356", "Quidway AR18-50"),
    ("NET-03358", "Quidway S2008C"),
    ("NET-03360", "Quidway S2008-EI"),
    ("NET-03361", "Quidway S2016-DC48"),
    ("NET-03362", "Quidway S2016-EI"),
    ("NET-03363", "Quidway S2026B-DC48"),
    ("NET-03364", "Quidway S2026C-SI"),
    ("NET-03365", "Quidway S2026-DC48"),
    ("NET-03370", "S2008C"),
    ("NET-03375", "S2016C"),
    ("NET-03376", "S2016-EI"),
    ("NET-03379", "S2016TP-MI"),
    ("NET-03394", "S2403H-EI"),
]:
    UNWRITTEN.append(miss(standard_id, model, zol(model), searched(model)))
UNWRITTEN.append(miss(
    "NET-03357", "Quidway E050", "https://product.pconline.com.cn/switch/huawei/229577.html",
    "搜的全称是Quidway E050。太平洋打开的标题是华为3Com Quidway E050，多了3Com，没有写入48个口。中关村打开的标题是综合搜索，没有正好是Quidway E050的参数页。京东打开的标题是京东验证。",
))
ROWS = WRITTEN + UNWRITTEN
IDS = [
    "NET-03350", "NET-03351", "NET-03352", "NET-03353", "NET-03354", "NET-03355", "NET-03356", "NET-03357",
    "NET-03358", "NET-03359", "NET-03360", "NET-03361", "NET-03362", "NET-03363", "NET-03364", "NET-03365",
    "NET-03370", "NET-03371", "NET-03374", "NET-03375", "NET-03376", "NET-03377", "NET-03378", "NET-03379",
    "NET-03380", "NET-03386", "NET-03394", "NET-03395", "NET-03396", "NET-03397",
]


def check_lists() -> None:
    got = [row["standard_id"] for row in sorted(ROWS, key=lambda item: item["standard_id"])]
    if got != IDS:
        raise RuntimeError(got)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"三方": 9, "待核": 2, "仍未找到": 19}:
        raise RuntimeError(counts)
    urls = [row["url"] for row in ROWS]
    if len(urls) != len(set(urls)) or OLD in urls:
        raise RuntimeError("links")
    if any("电源功率没有写" in value for row in WRITTEN for _, _, value in row["fields"]):
        raise RuntimeError("empty power")
    if any("Combo" in row["summary"] for row in WRITTEN if row["standard_id"] != "NET-03386"):
        raise RuntimeError("copied combo")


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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46407:
        raise RuntimeError("spec id")
    frozen = {}
    for spec_id in FROZEN:
        spec = db.get(DeviceSpecProduct, spec_id)
        owner = db.query(NetworkDevice).filter(NetworkDevice.spec_product_id == spec_id).one()
        frozen[spec_id] = (owner.standard_id, owner.spec_summary, owner.original_price, owner.rack_units, spec.field_count)
    archived = {}
    for standard_id in ("NET-03382", "NET-03389", "NET-03390"):
        item = one(db, standard_id)
        if not item.is_archived:
            raise RuntimeError(standard_id)
        archived[standard_id] = item.archive_reason
    prices = {}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HW or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units)
    dump_database()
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
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    for row in UNWRITTEN:
        item = one(db, row["standard_id"])
        item.source_url = row["url"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    for row in ROWS:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        if item.template_id != template_id or item.original_price != original_price or float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["disposition"] == "三方":
            if not item.spec_product_id or item.spec_product_id <= 46407 or item.source_level != "C":
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id:
            raise RuntimeError(row["standard_id"])
    for spec_id, saved in frozen.items():
        spec = db.get(DeviceSpecProduct, spec_id)
        owner = db.query(NetworkDevice).filter(NetworkDevice.spec_product_id == spec_id).one()
        if (owner.standard_id, owner.spec_summary, owner.original_price, owner.rack_units, spec.field_count) != saved:
            raise RuntimeError(spec_id)
    for standard_id, reason in archived.items():
        item = one(db, standard_id)
        if not item.is_archived or item.archive_reason != reason or item.spec_product_id:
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
    detail, params, third_sheet, pending = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"]
    if detail.max_row != 2668 or detail.cell(2668, 2).value != "NET-03397" or detail.cell(2618, 2).value != "NET-03340":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if pending.max_row != 212 or third_sheet.max_row != 417 or wb["并入别名"].max_row != 34:
        raise SystemExit("附表边界不对")
    before = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(2, detail.max_row + 1)}
    located = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    edited = set()
    third_added = pending_added = 0
    by_id = {row["standard_id"]: row for row in ROWS}
    for standard_id in IDS:
        row = by_id[standard_id]
        hits = located.get(standard_id, [])
        if len(hits) != 1 or before[hits[0]][4] != "仍未找到" or before[hits[0]][7] != OLD:
            raise SystemExit(standard_id)
        excel_row = hits[0]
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
    for excel_row, values in before.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if excel_row not in edited and now != values:
            raise SystemExit(f"第 {excel_row} 行被改动")
        if excel_row in edited:
            for col in (1, 2, 3, 4, 6, 7, 9):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(f"{now[1]} 第 {col} 列被改动")
    urls = [detail.cell(located[standard_id][0], 8).value for standard_id in IDS]
    if detail.max_row != 2668 or third_added != 9 or pending_added != 2 or len(set(urls)) != 30 or OLD in urls:
        raise SystemExit(f"数量 {detail.max_row} {third_added} {pending_added}")
    if third_sheet.max_row != 426 or pending.max_row != 214 or wb["并入别名"].max_row != 34:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 30 条按各自全称改回原行：新写入三方 9，并入别名 0，仍未找到 19，待核 2。每条链接都不同。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 9, 0, 19, 2)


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

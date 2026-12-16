"""把 b45 里还挂在系列目录上的 30 条改到各型号自己的小节。

只改原行。不追加编号，也不动已经写入的 11 条和跳过的 8 条。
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
BATCH = "网络规格补采20261216-b45b"
HW = "华为/HUAWEI"
AR303 = "https://support.huawei.com/enterprise/en/doc/EDOC1100332337/23a81b/ar303"
AR2220E = "https://support.huawei.com/enterprise/zh/doc/EDOC1000009706/82318320"
AR502 = "https://support.huawei.com/enterprise/en/doc/EDOC1000061504/b4a8091a/ar502eg-la"
AR6121C = "https://support.huawei.com/enterprise/zh/doc/EDOC1100041470/ec8a33b4"
MISS = "已打开同文档里相邻型号的硬件描述，没有标题是该型号的那一节。"
FROZEN = (
    "NET-02885", "NET-02886", "NET-02889", "NET-02890", "NET-02914", "NET-02918",
    "NET-02922", "NET-02924", "NET-02925", "NET-02928", "NET-02930",
    "NET-02888", "NET-02917", "NET-02919", "NET-02920", "NET-02926", "NET-02927",
    "NET-02929", "NET-02931",
)
LEFT = ("NET-02880", "NET-02893", "NET-02913", "NET-02932", "NET-02933", "NET-02934", "NET-02935", "NET-02936", "NET-02937")


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def exact(standard_id, model, url, summary, basis, fields, rack=None):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "高", "source_kind": "官网", "source_name": "华为",
        "method": "官网文档/型号精确匹配", "note": "官网规格页点名该型号。",
    }


def miss(standard_id, model, url):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": MISS, "fields": [], "rack": None}


WRITTEN = [
    exact("NET-02892", "AR502EG-La", AR502,
          "WAN 2个LTE天线口，LAN 2个千兆电口，另有RS232、RS485/RS422和DI/DO；内存512MB，闪存512MB；最大功耗8瓦；高度44毫米，页面没有写U；部件号50010442",
          "英文硬件描述标题是 AR502EG-La。60瓦和24瓦是可选电源，不是整机功耗。没有抄 AR502H-LTE4CN-V2。",
          rows(("接口", "端口", "标配：WAN 2个LTE天线口，LAN 2个千兆电口，另有RS232、RS485/RS422和DI/DO"),
               ("系统", "内存", "内存512MB，双核700MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗8瓦"))),
    exact("NET-02921", "AR6121C-S", AR6121C,
          "WAN 1个千兆光口加2个千兆Combo，LAN 8个千兆电口加1个千兆Combo；内存2GB，闪存1GB；机箱高度1U；部件号02353NTF",
          "小节标题是 AR6121C-S。没有抄已写入的 AR6121-S，也没有抄已有的 AR6121。板卡功率备注不是整机功耗。",
          rows(("接口", "端口", "标配：WAN 1个千兆光口和2个千兆Combo，LAN 8个千兆电口和1个千兆Combo"),
               ("系统", "内存", "内存2GB，四核1.4GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02923", "AR6121EC-S", "https://support.huawei.com/enterprise/zh/doc/EDOC1100041470/4f9c0f11",
          "WAN 1个千兆光口加2个千兆Combo，LAN 8个千兆电口加1个千兆Combo；内存4GB，闪存1GB；机箱高度1U",
          "两个部件号的描述和内存都是这一行。没有抄 AR6121C-S 的 2GB，也没有抄已写入的 AR6121E-S。",
          rows(("接口", "端口", "标配：WAN 1个千兆光口和2个千兆Combo，LAN 8个千兆电口和1个千兆Combo"),
               ("系统", "内存", "内存4GB，四核1.4GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
]

UNWRITTEN = [
    miss("NET-02881", "AR2811", AR2220E),
    miss("NET-02882", "AR301", AR303),
    miss("NET-02883", "AR301H", AR303),
    miss("NET-02884", "AR301W", AR303),
    miss("NET-02887", "AR3200", AR2220E),
    miss("NET-02891", "AR3670", AR2220E),
    miss("NET-02894", "AR502H-5G", AR502),
    miss("NET-02895", "AR509G-L-D-H", AR502),
    miss("NET-02896", "AR50X", AR502),
    miss("NET-02897", "AR510", AR502),
    miss("NET-02898", "AR511CGW-LAV2M3", AR502),
    miss("NET-02899", "AR511EGW-LcAV2", AR502),
    miss("NET-02900", "AR511GW-LAV2M3", AR502),
    miss("NET-02901", "AR511GW-L-B3", AR502),
    miss("NET-02902", "AR511GW-LM7", AR502),
    miss("NET-02903", "AR513GW-LcV1", AR502),
    miss("NET-02904", "AR513W-V1", AR502),
    miss("NET-02905", "AR513W-V3M8", AR502),
    miss("NET-02906", "AR515CGW-L", AR502),
    miss("NET-02907", "AR515GW-LM9-D", AR502),
    miss("NET-02908", "AR530", AR502),
    miss("NET-02909", "AR531-2C-H", AR502),
    miss("NET-02910", "AR550", AR502),
    miss("NET-02911", "AR550C-2C6GE", AR502),
    miss("NET-02912", "AR550C-4GE", AR502),
    miss("NET-02915", "AR6000", AR6121C),
    miss("NET-02916", "AR6100", AR6121C),
]
TARGETS = WRITTEN + UNWRITTEN


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    expected = {
        "NET-02881", "NET-02882", "NET-02883", "NET-02884", "NET-02887", "NET-02891",
        "NET-02892", "NET-02894", "NET-02895", "NET-02896", "NET-02897", "NET-02898",
        "NET-02899", "NET-02900", "NET-02901", "NET-02902", "NET-02903", "NET-02904",
        "NET-02905", "NET-02906", "NET-02907", "NET-02908", "NET-02909", "NET-02910",
        "NET-02911", "NET-02912", "NET-02915", "NET-02916", "NET-02921", "NET-02923",
    }
    if set(ids) != expected or len(ids) != 30:
        raise RuntimeError(set(ids) ^ expected)
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "8瓦" not in text["NET-02892"] or "50010442" not in text["NET-02892"] or "2个LTE" not in text["NET-02892"] or "1U" in text["NET-02892"] or "16瓦" in text["NET-02892"] or "60瓦" in text["NET-02892"]:
        raise RuntimeError("AR502EG-La")
    if "02353NTF" not in text["NET-02921"] or "千兆光口" not in text["NET-02921"] or "内存2GB" not in text["NET-02921"] or "万兆" in text["NET-02921"] or "02353NTG" in text["NET-02921"]:
        raise RuntimeError("AR6121C-S")
    if "内存4GB" not in text["NET-02923"] or "千兆光口" not in text["NET-02923"] or "内存2GB" in text["NET-02923"] or "02353NTF" in text["NET-02923"] or "万兆" in text["NET-02923"]:
        raise RuntimeError("AR6121EC-S")
    if any("页面已过期" in (row.get("basis") or "") or "系列目录" in (row.get("url") or "") for row in TARGETS):
        raise RuntimeError("old")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 3, "仍未找到": 27}:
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
    kept = {sid: (one(db, sid).spec_product_id, one(db, sid).spec_summary, one(db, sid).original_price, one(db, sid).template_id, one(db, sid).model) for sid in FROZEN}
    left = {sid: one(db, sid).spec_product_id for sid in LEFT}
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type="官网", channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = "A"
        device.source_url = row["url"]
        device.evidence_file = None
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
        if row["rack"] is not None:
            device.rack_units = row["rack"]
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if row["rack"] is None and float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if row["rack"] is not None and float(device.rack_units or 0) != float(row["rack"]):
            raise RuntimeError(row["standard_id"])
    for sid, snap in kept.items():
        device = one(db, sid)
        if (device.spec_product_id, device.spec_summary, device.original_price, device.template_id, device.model) != snap:
            raise RuntimeError(sid)
    for sid, spec_id in left.items():
        if one(db, sid).spec_product_id != spec_id:
            raise RuntimeError(sid)
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending = wb["明细"], wb["参数明细"], wb["待核"]
    if detail.max_row != 2318 or detail.cell(2318, 2).value != "NET-02937" or detail.cell(2268, 2).value != "NET-02879":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if wb["三方来源"].max_row != 382 or pending.max_row != 191 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    located = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    for row in TARGETS:
        hits = located.get(row["standard_id"], [])
        if len(hits) != 1 or detail.cell(hits[0], 4).value != row["model"] or detail.cell(hits[0], 5).value != "仍未找到":
            raise SystemExit(row["standard_id"])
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
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
    if detail.max_row != 2318 or pending.max_row != 191:
        raise SystemExit("行数变了")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "b45 留下的 30 条：新写入完全匹配 3，仍未找到 27，待核 0。没有追加重复编号。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 3, 27, 0)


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

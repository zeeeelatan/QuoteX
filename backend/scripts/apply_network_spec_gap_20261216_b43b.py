"""把已经打开到规格表的 5 条 AR161 后缀写回原行。

不追加重复的 standard_id，不改 AR161-S，不改还没打开到规格表的行。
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
BATCH = "网络规格补采20261216-b43b"
HW = "华为/HUAWEI"
EDOC = "https://support.huawei.com/enterprise/en/doc/EDOC1000009848/"
FROZEN = {"NET-02781", "NET-02789", "NET-02790", "NET-02795", "NET-02797", "NET-02815"}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


WRITTEN = [
    {
        "standard_id": "NET-02800", "model": "AR161EW-M1",
        "url": EDOC + "154fefe7/ar161ew-m1",
        "summary": "WAN 1个千兆Combo，LAN 4个千兆电口加4个Wi-Fi天线口；内存1GB，闪存512MB；最大功耗26瓦；四核1.2GHz，支持硬盘",
        "basis": "英文硬件描述标题是 AR161EW-M1，部件号 02351BXA。36瓦是适配器输出，不是整机功耗。没有抄 AR161EW。",
        "fields": rows(
            ("接口", "端口", "标配：WAN 1个千兆Combo，LAN 4个千兆电口和4个Wi-Fi天线口；Combo光电二选一"),
            ("系统", "内存", "内存1GB，四核1.2GHz，支持硬盘"),
            ("存储", "闪存", "闪存512MB"),
            ("电源", "功耗", "最大功耗26瓦"),
        ),
    },
    {
        "standard_id": "NET-02810", "model": "AR161FW",
        "url": EDOC + "f77645f9/ar161fw",
        "summary": "WAN 1个千兆Combo，LAN 4个千兆电口加2个Wi-Fi天线口；内存1GB，闪存512MB；最大功耗15.2瓦；双核533MHz",
        "basis": "英文硬件描述标题是 AR161FW，部件号 50010207。Wi-Fi 支持速率不写成已配置吞吐。没有抄 AR161F 的 17.8 瓦，也没有抄 AR161FW-P-M5。",
        "fields": rows(
            ("接口", "端口", "标配：WAN 1个千兆Combo，LAN 4个千兆电口和2个Wi-Fi天线口；Combo光电二选一"),
            ("系统", "内存", "内存1GB，双核533MHz"),
            ("存储", "闪存", "闪存512MB"),
            ("电源", "功耗", "最大功耗15.2瓦"),
        ),
    },
    {
        "standard_id": "NET-02811", "model": "AR161FW-P-M5",
        "url": EDOC + "f9adcdcb/ar161fw-p-m5",
        "summary": "WAN 1个千兆Combo，LAN 4个千兆电口加2个Wi-Fi、1个蓝牙和1个ZigBee天线口，另有耳机、麦克风和HDMI；最大功耗32.4瓦；PoE在GE0到GE3",
        "basis": "英文硬件描述标题是 AR161FW-P-M5，部件号 50010165。60瓦是电源输出，不是整机功耗。没有抄 AR161FW 的 15.2 瓦。",
        "fields": rows(
            ("接口", "端口", "标配：WAN 1个千兆Combo，LAN 4个千兆电口、2个Wi-Fi天线口、1个蓝牙天线口和1个ZigBee天线口；另有耳机、麦克风和HDMI"),
            ("电源", "功耗", "最大功耗32.4瓦"),
            ("电源", "PoE", "PoE供电支持，接口是GE0到GE3"),
        ),
    },
    {
        "standard_id": "NET-02812", "model": "AR161G-L",
        "url": EDOC + "231a180e/ar161g-l",
        "summary": "WAN 1个千兆电口加2个LTE天线口，LAN 4个千兆电口；内存512MB，闪存512MB；最大功耗11.9瓦；部件号50010214",
        "basis": "英文硬件描述标题是 AR161G-L。LTE 速率按制式分列。没有抄 AR161G-Lc 的部件号，也没有抄 AR161-S。",
        "fields": rows(
            ("接口", "端口", "标配：WAN 1个千兆电口和2个LTE天线口，LAN 4个千兆电口"),
            ("系统", "内存", "内存512MB，双核1GHz"),
            ("存储", "闪存", "闪存512MB"),
            ("电源", "功耗", "最大功耗11.9瓦"),
        ),
    },
    {
        "standard_id": "NET-02813", "model": "AR161G-Lc",
        "url": EDOC + "43154861/ar161g-lc",
        "summary": "WAN 1个千兆电口加2个LTE天线口，LAN 4个千兆电口；内存512MB，闪存512MB；最大功耗11.9瓦；部件号50010382",
        "basis": "英文硬件描述标题是 AR161G-Lc。口是电口，不是 Combo。没有抄 AR161G-L 的部件号，也没有抄 AR161FG-Lc。",
        "fields": rows(
            ("接口", "端口", "标配：WAN 1个千兆电口和2个LTE天线口，LAN 4个千兆电口"),
            ("系统", "内存", "内存512MB，双核1GHz"),
            ("存储", "闪存", "闪存512MB"),
            ("电源", "功耗", "最大功耗11.9瓦"),
        ),
    },
]


def blob(row: dict) -> str:
    return row["summary"] + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN]
    if len(ids) != len(set(ids)) or FROZEN & set(ids):
        raise RuntimeError(ids)
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "26瓦" not in text["NET-02800"] or "1GB" not in text["NET-02800"] or "4个Wi-Fi" not in text["NET-02800"] or "11.9" in text["NET-02800"] or "32.4" in text["NET-02800"]:
        raise RuntimeError("AR161EW-M1")
    if "15.2" not in text["NET-02810"] or "1GB" not in text["NET-02810"] or "Wi-Fi" not in text["NET-02810"] or "ZigBee" in text["NET-02810"] or "32.4" in text["NET-02810"] or "17.8" in text["NET-02810"]:
        raise RuntimeError("AR161FW")
    if "32.4" not in text["NET-02811"] or "ZigBee" not in text["NET-02811"] or "HDMI" not in text["NET-02811"] or "15.2" in text["NET-02811"] or "1GB" in text["NET-02811"]:
        raise RuntimeError("AR161FW-P-M5")
    if "50010214" not in text["NET-02812"] or "11.9" not in text["NET-02812"] or "LTE" not in text["NET-02812"] or "Combo" in text["NET-02812"] or "50010382" in text["NET-02812"]:
        raise RuntimeError("AR161G-L")
    if "50010382" not in text["NET-02813"] or "11.9" not in text["NET-02813"] or "LTE" not in text["NET-02813"] or "Combo" in text["NET-02813"] or "50010214" in text["NET-02813"]:
        raise RuntimeError("AR161G-Lc")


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
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != HW or device.spec_product_id or device.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = one(db, "NET-02815")
    if kept.spec_product_id != 41848 or kept.model != "AR161-S":
        raise RuntimeError("AR161-S")
    snap = (kept.spec_product_id, kept.alias, kept.template_id, kept.original_price, kept.model, kept.spec_summary)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type="官网", channel_note="官网规格页点名该型号。", remark=row["basis"],
            pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = "官网文档/型号精确匹配"
        device.source_level = "A"
        device.source_url = row["url"]
        device.evidence_file = None
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(old_rack or 0) or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    kept = one(db, "NET-02815")
    if (kept.spec_product_id, kept.alias, kept.template_id, kept.original_price, kept.model, kept.spec_summary) != snap:
        raise RuntimeError("AR161-S changed")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.max_row != 2218 or detail.cell(2218, 2).value != "NET-02824" or detail.cell(2168, 2).value != "NET-02773":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    before = detail.max_row
    seen = {}
    for excel_row in range(2, detail.max_row + 1):
        seen[detail.cell(excel_row, 2).value] = excel_row
    frozen_text = {sid: detail.cell(seen[sid], 12).value for sid in ("NET-02781", "NET-02789", "NET-02790", "NET-02795", "NET-02797") if sid in seen}
    for row in WRITTEN:
        excel_row = seen[row["standard_id"]]
        if detail.cell(excel_row, 5).value != "仍未找到" or detail.cell(excel_row, 4).value != row["model"]:
            raise SystemExit(row["standard_id"])
        values = {
            5: "完全匹配", 8: row["url"], 10: len(row["fields"]), 11: row["summary"], 12: row["basis"],
            13: "高", 14: "官网", 15: "华为", 16: None,
        }
        for col, value in values.items():
            _put(detail, excel_row, col, value)
        for section, name, value in row["fields"]:
            excel_row = params.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], "完全匹配", section, name, value], 1):
                _put(params, excel_row, col, cell)
    if detail.max_row != before:
        raise SystemExit("明细行数变了")
    ids = [detail.cell(excel_row, 2).value for excel_row in range(2, detail.max_row + 1)]
    for row in WRITTEN:
        if ids.count(row["standard_id"]) != 1:
            raise SystemExit(row["standard_id"])
    for sid, text in frozen_text.items():
        if detail.cell(seen[sid], 12).value != text or detail.cell(seen[sid], 5).value != "仍未找到":
            raise SystemExit(sid)
    if detail.cell(seen["NET-02774"], 5).value != "仍未找到":
        raise SystemExit("AR1504")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "回写已打开规格表的 5 条：NET-02800、NET-02810、NET-02811、NET-02812、NET-02813。其余仍未找到的行没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("updated", len(WRITTEN))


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

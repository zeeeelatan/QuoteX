"""把挂在别的型号或目录上的 17 条改到各自硬件描述。

只改这 17 行。不追加编号，也不动已经写入、跳过和明确排除的行。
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
BATCH = "网络规格补采20261216-b46b"
HW = "华为/HUAWEI"
AR6300 = "https://support.huawei.com/enterprise/en/doc/EDOC1100041787/f7d0ede5/ar6300"
AR6300S = "https://support.huawei.com/enterprise/en/doc/EDOC1100041787/f50f6c17/ar6300-s-02352vel"
AR8140 = "https://support.huawei.com/enterprise/en/doc/EDOC1100213474/2664a50c/ar8140-12g10xg"
FROZEN = (
    "NET-02943", "NET-02944", "NET-02945", "NET-02947", "NET-02950", "NET-02951",
    "NET-02952", "NET-02953", "NET-02956", "NET-02957", "NET-02959", "NET-02973",
    "NET-02976", "NET-02977", "NET-02981", "NET-02982", "NET-02983", "NET-02986",
    "NET-02987", "NET-02990", "NET-02946", "NET-02948", "NET-02949", "NET-02954",
    "NET-02955", "NET-02960", "NET-02961", "NET-02971", "NET-02972", "NET-02974",
    "NET-02975", "NET-02980", "NET-02984", "NET-02985", "NET-02988", "NET-02989",
    "NET-02852",
)


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def exact(standard_id, model, url, summary, basis, fields, rack=None):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "高", "source_kind": "官网", "source_name": "华为",
        "method": "官网文档/型号精确匹配", "note": "官网规格页点名该型号。",
    }


def miss(standard_id, model, url, opened, extra):
    basis = f"已打开标题是 {opened} 的硬件描述，没有标题是 {model} 的那一节。{extra}"
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


WRITTEN = [
    exact("NET-02938", "AR6300", AR6300,
          "2个主控槽、4个SIC、2个WSIC、4个XSIC、2个电源槽；机箱高度3U；空机重量11千克；部件号02115640",
          "标题是 AR6300。技术指标没有固定端口和整机功耗，系统规格取决于主控。350瓦和102瓦是电源输出和板卡预算，没有写入。没有抄 AR6300-S，也没有抄 AR651C。",
          rows(("结构", "槽位", "2个主控槽、4个SIC、2个WSIC、4个XSIC、2个电源槽"),
               ("结构", "高度", "机箱高度3U，空机重量11千克"),
               ("结构", "部件", "部件号02115640")),
          rack=3.0),
    exact("NET-02940", "AR6300-S", AR6300S,
          "WAN 14个万兆光口加10个千兆电口；内存8GB，闪存2GB；最大功耗164瓦；机箱高度3U；部件号02352VEL",
          "两个部件号 02352VEL 和 02352VEL-001 的端口、内存和最大功耗一致。350瓦是电源最大输出，102瓦是板卡预算，都不是整机功耗。没有写入彩页上的275瓦，也没有抄空机箱 AR6300 或 AR651C。",
          rows(("接口", "端口", "标配：WAN 14个万兆光口和10个千兆电口"),
               ("系统", "内存", "内存8GB，十六核2.2GHz"),
               ("存储", "闪存", "闪存2GB"),
               ("电源", "功耗", "最大功耗164瓦，典型功耗126瓦"),
               ("结构", "高度", "机箱高度3U")),
          rack=3.0),
    exact("NET-02958", "AR8140-12G10XG", AR8140,
          "WAN 10个万兆光口、8个千兆Combo和4个千兆电口；内存16GB，闪存4GB；最大功耗191瓦；机箱高度1U；部件号02353UNW",
          "标题是 AR8140-12G10XG，订购描述和技术指标的端口一致。口数抄自这一节，不是按型号名里的 12G10XG 猜测。没有抄 AR8000，也没有抄 AR8140-L 或 AR8140-T。",
          rows(("接口", "端口", "标配：WAN 10个万兆光口、8个千兆Combo和4个千兆电口"),
               ("系统", "内存", "内存16GB，十六核2.0GHz"),
               ("存储", "闪存", "闪存4GB"),
               ("电源", "功耗", "最大功耗191瓦，典型功耗168瓦"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
]

UNWRITTEN = [
    miss("NET-02939", "AR6300C-S", AR6300, "AR6300", "没有抄 AR651C。"),
    miss("NET-02941", "AR6700", AR8140, "AR8140-12G10XG", "安装表和机箱目录不算，没有抄 AR6710。"),
    miss("NET-02942", "AR8000", AR8140, "AR8140-12G10XG", "没有抄 AR8140 的端口。"),
    miss("NET-02962", "AT815SN", AR8140, "AR8140-12G10XG", "产品目录不算硬件描述。"),
    miss("NET-02963", "ATN905", AR8140, "AR8140-12G10XG", "产品目录不算硬件描述，后缀没有混抄。"),
    miss("NET-02964", "ATN905-F", AR8140, "AR8140-12G10XG", "产品目录不算硬件描述，后缀没有混抄。"),
    miss("NET-02965", "ATN910", AR8140, "AR8140-12G10XG", "产品目录不算硬件描述，后缀没有混抄。"),
    miss("NET-02966", "ATN910B", AR8140, "AR8140-12G10XG", "产品目录不算硬件描述，后缀没有混抄。"),
    miss("NET-02967", "ATN910C", AR8140, "AR8140-12G10XG", "产品目录不算硬件描述，后缀没有混抄。"),
    miss("NET-02968", "ATN910I", AR8140, "AR8140-12G10XG", "产品目录不算硬件描述，后缀没有混抄。"),
    miss("NET-02969", "ATN950", AR8140, "AR8140-12G10XG", "产品目录不算硬件描述，后缀没有混抄。"),
    miss("NET-02970", "ATN950B", AR8140, "AR8140-12G10XG", "产品目录不算硬件描述，后缀没有混抄。"),
    miss("NET-02978", "CX6608", AR8140, "AR8140-12G10XG", "路由器分类页不算，没有和 CX6620 混抄。"),
    miss("NET-02979", "CX6620", AR8140, "AR8140-12G10XG", "路由器分类页不算，没有和 CX6608 混抄。"),
]
TARGETS = WRITTEN + UNWRITTEN


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    expected = {
        "NET-02938", "NET-02939", "NET-02940", "NET-02941", "NET-02942", "NET-02958",
        "NET-02962", "NET-02963", "NET-02964", "NET-02965", "NET-02966", "NET-02967",
        "NET-02968", "NET-02969", "NET-02970", "NET-02978", "NET-02979",
    }
    if set(ids) != expected or len(ids) != 17 or len(ids) != len(set(ids)):
        raise RuntimeError(set(ids) ^ expected)
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    bare = text["NET-02938"]
    assembled = text["NET-02940"]
    fixed = text["NET-02958"]
    if "02115640" not in bare or "3U" not in bare or "4个SIC" not in bare or "内存" in bare or "万兆" in bare or "核" in bare or "164" in bare or "8GB" in bare or "350" in bare or "102" in bare:
        raise RuntimeError("AR6300")
    if "内存8GB" not in assembled or "闪存2GB" not in assembled or "14个万兆" not in assembled or "10个千兆电口" not in assembled or "164瓦" not in assembled or "126瓦" not in assembled or "02352VEL" not in assembled or "3U" not in assembled:
        raise RuntimeError("AR6300-S")
    if "275" in assembled or "350" in assembled or "102" in assembled or "02115640" in assembled or "内存16GB" in assembled or "191" in assembled or "1U" in assembled:
        raise RuntimeError("AR6300-S混入")
    if "10个万兆" not in fixed or "8个千兆Combo" not in fixed or "4个千兆电口" not in fixed or "内存16GB" not in fixed or "闪存4GB" not in fixed or "191瓦" not in fixed or "168瓦" not in fixed or "1U" not in fixed or "02353UNW" not in fixed:
        raise RuntimeError("AR8140")
    if "14个万兆" in fixed or "内存8GB" in fixed or "164瓦" in fixed or "高度3U" in fixed or "12个千兆" in fixed or "上行" in fixed or "下行" in fixed:
        raise RuntimeError("AR8140混入")
    if any(row["disposition"] == "三方" or row.get("rack") and "毫米" in blob(row) for row in TARGETS):
        raise RuntimeError("rack")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 3, "仍未找到": 14}:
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
    kept = {sid: (one(db, sid).spec_product_id, one(db, sid).spec_summary, one(db, sid).original_price, one(db, sid).template_id, one(db, sid).model, one(db, sid).rack_units) for sid in FROZEN}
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
        if float(device.rack_units or 0) != float(row["rack"]):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
        del old_rack
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.spec_product_id or device.spec_summary or device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
    for sid, snap in kept.items():
        device = one(db, sid)
        if (device.spec_product_id, device.spec_summary, device.original_price, device.template_id, device.model, device.rack_units) != snap:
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
    if detail.max_row != 2368 or detail.cell(2368, 2).value != "NET-02990" or detail.cell(2319, 2).value != "NET-02938" or detail.cell(2318, 2).value != "NET-02937":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if wb["三方来源"].max_row != 389 or pending.max_row != 192 or wb["并入别名"].max_row != 31:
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
    if detail.max_row != 2368 or pending.max_row != 192 or wb["三方来源"].max_row != 389:
        raise SystemExit("行数变了")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 17 条：新写入完全匹配 3，仍未找到 14，待核 0，三方 0。没有追加重复编号。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 3, 14, 0, 0)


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

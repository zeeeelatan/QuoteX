"""补 NET-02880 到 NET-02937 里还没有规格页的 50 条华为 AR。

跳过已有规格的 8 条。不改 NET-02880 之前的行。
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
BATCH = "网络规格补采20261216-b45"
HW = "华为/HUAWEI"
AR300 = "https://support.huawei.com/enterprise/en/doc/EDOC1100332337/"
AR6 = "https://support.huawei.com/enterprise/zh/doc/EDOC1100041470/"
SDOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1000009812/"
AR500 = "https://support.huawei.com/enterprise/en/doc/EDOC1000061504/"
MISS = "已打开同文档里相邻型号的硬件描述，没有标题是该型号的那一节。"
SKIPPED = {
    "NET-02888": 41753, "NET-02917": 41729, "NET-02919": 41730, "NET-02920": 41731,
    "NET-02926": 41732, "NET-02927": 41733, "NET-02929": 41734, "NET-02931": 41735,
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def exact(standard_id, model, url, summary, basis, fields, rack=None):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "官网规格页点名该型号。",
    }


def miss(standard_id, model, url, basis=MISS):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


def pending(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": [], "rack": None}


WRITTEN = [
    exact("NET-02885", "AR303", AR300 + "23a81b/ar303",
          "WAN 1个千兆Combo，LAN 4个千兆电口；内存1GB，闪存1GB；双核1.1GHz；机箱高度1U；部件号50010533",
          "英文硬件描述标题是 AR303。摘录没有最大功耗，不从 AR303W 的 12 瓦补。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo，LAN 4个千兆电口"),
               ("系统", "内存", "内存1GB，双核1.1GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02886", "AR303W", AR300 + "9e473db8/ar303w",
          "WAN 1个千兆Combo，LAN 4个千兆电口加Wi-Fi；内存1GB，闪存1GB；最大功耗12瓦，典型9瓦；机箱高度1U；部件号50010534",
          "英文硬件描述标题是 AR303W。24瓦是适配器输出。没有抄 AR303。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo，LAN 4个千兆电口和Wi-Fi"),
               ("系统", "内存", "内存1GB，双核1.1GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("电源", "功耗", "最大功耗12瓦，典型功耗9瓦"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02889", "AR3260E-S", SDOC + "b36ddc15",
          "扩展槽4个SIC、2个WSIC、4个XSIC；高度130.5毫米，页面没有写U；部件号02351AUB",
          "小节标题是 AR3260E-S。接口密度取决于主控板，不抄已有的 AR3260，也不写固定口数。",
          rows(("结构", "槽位", "扩展槽4个SIC、2个WSIC、4个XSIC"),
               ("结构", "高度", "高度130.5毫米，页面没有写U"))),
    exact("NET-02890", "AR3260-S", SDOC + "197e6cc3",
          "扩展槽4个SIC、2个WSIC、4个XSIC；高度130.5毫米，页面没有写U；部件号02350BVG",
          "小节标题是 AR3260-S。接口密度取决于主控板。没有抄 AR3260E-S，也没有抄已有的 AR3260。",
          rows(("结构", "槽位", "扩展槽4个SIC、2个WSIC、4个XSIC"),
               ("结构", "高度", "高度130.5毫米，页面没有写U"))),
    exact("NET-02914", "AR611W-LTE4CN", AR6 + "95122b71",
          "WAN 1个千兆Combo加LTE，LAN 4个千兆电口加Wi-Fi；内存1GB，闪存1GB；最大功耗15瓦，典型12瓦；机箱高度1U",
          "三个部件号的描述和最大功耗都是这一行。没有抄 AR611W。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo和LTE，LAN 4个千兆电口和Wi-Fi"),
               ("系统", "内存", "内存1GB，双核1.1GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("电源", "功耗", "最大功耗15瓦，典型功耗12瓦"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02918", "AR6120-S", AR6 + "6b6bf9b4",
          "WAN 1个千兆电口加1个千兆Combo加1个万兆光口，LAN 8个千兆电口；内存2GB，闪存512MB；机箱高度1U；部件号02352VEK",
          "小节标题是 AR6120-S。没有抄已有的 AR6120。板卡功率备注不是整机功耗。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口、1个千兆Combo和1个万兆光口，LAN 8个千兆电口"),
               ("系统", "内存", "内存2GB，四核1.4GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02922", "AR6121E", AR6 + "ac13bb57",
          "WAN 2个千兆Combo加1个万兆光口，LAN 8个千兆电口加1个千兆Combo；部件号02353TBH-001",
          "小节标题是 AR6121E。摘录没有内存和整机功耗，不从 AR6121-S 或已有的 AR6121 补。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo和1个万兆光口，LAN 8个千兆电口和1个千兆Combo"))),
    exact("NET-02924", "AR6121E-S", AR6 + "d1f89ab2",
          "WAN 2个千兆Combo加1个万兆光口，LAN 8个千兆电口加1个千兆Combo；内存4GB，闪存1GB；机箱高度1U",
          "两个部件号的描述和内存都是这一行。没有抄 AR6121-S 的 2GB。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo和1个万兆光口，LAN 8个千兆电口和1个千兆Combo"),
               ("系统", "内存", "内存4GB，四核1.4GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02925", "AR6121-S", AR6 + "9b8d0322",
          "WAN 2个千兆Combo加1个万兆光口，LAN 8个千兆电口加1个千兆Combo；内存2GB，闪存1GB；机箱高度1U；部件号02353NTG",
          "小节标题是 AR6121-S。没有抄已有的 AR6121，也没有抄 AR6120-S 的 8 个 LAN。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo和1个万兆光口，LAN 8个千兆电口和1个千兆Combo"),
               ("系统", "内存", "内存2GB，四核1.4GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02928", "AR6140E-9G-2AC", AR6 + "baee7020",
          "WAN 2个千兆电口加2个千兆光口，LAN 3个千兆电口加2个千兆光口；内存4GB，闪存1GB；四核1.4GHz；部件号02353UYT",
          "小节标题是 AR6140E-9G-2AC。口数来自密度表，不是从型号里的 9 猜的。没有抄已有的 AR6140-9G-2AC。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口和2个千兆光口，LAN 3个千兆电口和2个千兆光口"),
               ("系统", "内存", "内存4GB，四核1.4GHz"),
               ("存储", "闪存", "闪存1GB"))),
    exact("NET-02930", "AR6140H-S", AR6 + "b321eb3",
          "WAN 4个千兆电口加4个万兆光口，LAN 12个千兆电口；内存4GB，闪存1GB；十六核1.85GHz；机箱高度1U；部件号02353NTH",
          "小节标题是 AR6140H-S。口数来自该页描述，不是从型号猜的。没有抄已有的 AR6140-S。",
          rows(("接口", "端口", "标配：WAN 4个千兆电口和4个万兆光口，LAN 12个千兆电口"),
               ("系统", "内存", "内存4GB，十六核1.85GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
]

UNWRITTEN = [
    miss("NET-02880", "AR2504-H", "https://support.huawei.com/enterprise/zh/doc/EDOC1000061500/c9a747f0",
         "只看到电源模块配套表点了 AR2504-H，没有该型号自己的规格表。不把模块的 60 瓦当成整机功耗。"),
    miss("NET-02881", "AR2811", "https://support.huawei.com/enterprise/zh/doc/EDOC1000009706"),
    miss("NET-02882", "AR301", AR300 + "43842d20/ar300-series"),
    miss("NET-02883", "AR301H", AR300 + "43842d20/ar300-series"),
    miss("NET-02884", "AR301W", AR300 + "43842d20/ar300-series"),
    miss("NET-02887", "AR3200", "https://support.huawei.com/enterprise/zh/doc/EDOC1000009706"),
    miss("NET-02891", "AR3670", "https://support.huawei.com/enterprise/zh/doc/EDOC1000009706"),
    miss("NET-02892", "AR502EG-La", AR500),
    miss("NET-02893", "AR502H", "https://support.huawei.com/enterprise/zh/doc/EDOC1100460280/fe83df87",
         "打开到的标题是 AR502H-LTE4CN-V2，不是 AR502H，没有抄那一节。"),
    miss("NET-02894", "AR502H-5G", AR500),
    miss("NET-02895", "AR509G-L-D-H", AR500),
    miss("NET-02896", "AR50X", AR500),
    miss("NET-02897", "AR510", AR500 + "d6f460b2/ar2500-series"),
    miss("NET-02898", "AR511CGW-LAV2M3", AR500),
    miss("NET-02899", "AR511EGW-LcAV2", AR500),
    miss("NET-02900", "AR511GW-LAV2M3", AR500),
    miss("NET-02901", "AR511GW-L-B3", AR500),
    miss("NET-02902", "AR511GW-LM7", AR500),
    miss("NET-02903", "AR513GW-LcV1", AR500),
    miss("NET-02904", "AR513W-V1", AR500),
    miss("NET-02905", "AR513W-V3M8", AR500),
    miss("NET-02906", "AR515CGW-L", AR500),
    miss("NET-02907", "AR515GW-LM9-D", AR500),
    miss("NET-02908", "AR530", AR500 + "326d7d60/ar530-series"),
    miss("NET-02909", "AR531-2C-H", AR500 + "326d7d60/ar530-series"),
    miss("NET-02910", "AR550", AR500),
    miss("NET-02911", "AR550C-2C6GE", AR500),
    miss("NET-02912", "AR550C-4GE", AR500),
    miss("NET-02913", "AR611W", AR6 + "95122b71"),
    miss("NET-02915", "AR6000", AR6),
    miss("NET-02916", "AR6100", AR6),
    miss("NET-02921", "AR6121C-S", AR6),
    miss("NET-02923", "AR6121EC-S", AR6),
    pending("NET-02932", "AR617VW", AR6 + "7b1c4a5d",
            "同一页的订购描述写了 VDSL 和 FXS，技术指标只写 1 个千兆 Combo 和 4 个千兆电口，端口对不上，整行待核，不写库。"),
    miss("NET-02933", "AR617VW-LTE4", AR6 + "7b1c4a5d"),
    miss("NET-02934", "AR617VW-LTE4EA", AR6 + "7b1c4a5d"),
    miss("NET-02935", "AR6200", AR6 + "e0d9cbe9"),
    miss("NET-02936", "AR6280", AR6 + "e0d9cbe9"),
    miss("NET-02937", "AR6280-S", AR6 + "e0d9cbe9"),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    expected = {f"NET-{number:05d}" for number in range(2880, 2938)} - set(SKIPPED)
    if set(ids) != expected or len(ids) != 50:
        raise RuntimeError(set(ids) ^ expected)
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    need = {
        "NET-02885": ("50010533", "内存1GB", "闪存1GB"),
        "NET-02886": ("12瓦", "Wi-Fi", "50010534"),
        "NET-02889": ("02351AUB", "4个SIC"),
        "NET-02890": ("02350BVG", "4个SIC"),
        "NET-02914": ("15瓦", "LTE"),
        "NET-02918": ("02352VEK", "闪存512MB", "8个千兆电口"),
        "NET-02922": ("02353TBH",),
        "NET-02924": ("内存4GB", "闪存1GB"),
        "NET-02925": ("02353NTG", "内存2GB"),
        "NET-02928": ("02353UYT", "3个千兆电口"),
        "NET-02930": ("02353NTH", "12个千兆电口", "十六核"),
    }
    ban = {
        "NET-02885": ("Wi-Fi", "12瓦"),
        "NET-02886": ("50010533",),
        "NET-02889": ("千兆", "02350BVG", "1U"),
        "NET-02890": ("千兆", "02351AUB", "1U"),
        "NET-02914": ("VDSL", "14瓦"),
        "NET-02918": ("02353NTG",),
        "NET-02922": ("内存", "02353NTG"),
        "NET-02924": ("内存2GB", "02353NTG"),
        "NET-02925": ("内存4GB", "02352VEK"),
        "NET-02928": ("12个", "万兆"),
        "NET-02930": ("02353UYT",),
    }
    for key, words in need.items():
        if any(word not in text[key] for word in words) or any(word in text[key] for word in ban[key]):
            raise RuntimeError(key)
    if any(row.get("downlink") or row.get("uplink") for row in rows_all):
        raise RuntimeError("ports")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 11, "仍未找到": 38, "待核": 1}:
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
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != HW or device.spec_product_id or device.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped, spec_id in SKIPPED.items():
        device = one(db, skipped)
        if device.spec_product_id != spec_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model, device.rack_units)
    if one(db, "NET-02834").spec_product_id is not None:
        raise RuntimeError("AR169-P-M9")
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
        if device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
        if row["rack"] is None and float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if row["rack"] is not None and float(device.rack_units or 0) != float(row["rack"]):
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model, device.rack_units) != snap:
            raise RuntimeError(skipped)
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending = wb["明细"], wb["参数明细"], wb["待核"]
    if detail.max_row != 2268 or detail.cell(2268, 2).value != "NET-02879":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(2268, 2).value}")
    if wb["三方来源"].max_row != 382 or pending.max_row != 190 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(2268, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    ordered = sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1]))
    for row in ordered:
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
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
        if row["disposition"] == "待核":
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 2318 or detail.cell(2269, 2).value != "NET-02880" or detail.cell(2318, 2).value != "NET-02937":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if [detail.cell(2268, col).value for col in range(1, 17)] != tail:
        raise SystemExit("2268 被改了")
    if pending.max_row != 191 or wb["三方来源"].max_row != 382 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02880 至 NET-02937 跳过已有规格的 8 条后这 50 条：完全匹配 11，系列级参数 0，三方 0，仍未找到 38，待核 1，并入别名 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 11, 38, 1)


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

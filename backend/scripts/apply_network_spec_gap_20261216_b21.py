"""补 NET-01396 到 NET-01449 里还没有规格页的 50 条博达交换机。

只采用写明博达或 BDCOM 的页面。S1008C、S2212-B 这类后缀型号不往基础型号上套。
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
BATCH = "网络规格补采20261216-b21"
BD = "博达通信/BDCOM"
LOW = "经销商参数页，低置信。"
ULIST = "https://product.pconline.com.cn/history/switch/bdcom/list.shtml"
US3 = "https://product.pconline.com.cn/history/switch/bdcom/list_s3.shtml"
U1508 = "https://detail.zol.com.cn/switches/index1232592.shtml"
U2116 = "https://detail.zol.com.cn/switches/index55254.shtml"
U1210 = "https://detail.zol.com.cn/switches/index1343801.shtml"
U1218 = "https://detail.zol.com.cn/switches/bdcom/"
U2AC = "http://techxinwen.myprice.com.cn/products/params_39142.html"
UACDC = "https://product.myprice.cn/products/params_39141.html"
SKIPPED = {"NET-01427", "NET-01433", "NET-01439", "NET-01443"}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    return kwargs


def third(standard_id, model, url, source, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, brand=BD, disposition="三方", url=url,
        source_name=source, source_kind="三方", confidence="低", channel="三方", level="C",
        method="三方页面/型号精确匹配", note=LOW, basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, disposition, url, basis):
    return item(standard_id=standard_id, model=model, brand=BD, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    third("NET-01397", "S1016", US3, "太平洋电脑网",
          "16 个百兆口；MAC 2K",
          "太平洋博达历史页点名 S1016。没有抄 S1016A 或 S1016B 的尺寸。",
          rows(("交换", "端口", "16个10/100 RJ-45"),
               ("交换", "地址表", "MAC 2K"))),
    third("NET-01398", "S1024", US3, "太平洋电脑网",
          "24 个百兆口；背板 4.8G 写在规格文本里",
          "太平洋博达历史页点名 S1024。规格书里的 S1024C 是另一个订货号，尺寸没有抄过来。",
          rows(("交换", "端口", "24口，10/100Mbps，RJ45"),
               ("交换", "容量", "背板带宽4.8G"))),
    third("NET-01406", "S1508", U1508, "中关村在线",
          "8 个千兆口；背板 16Gbps 写在规格文本里",
          "中关村在线参数页标题是博达 S1508。规格书列的是 S1508D 和 S1508E，MAC 也不一样，没有套用。",
          rows(("交换", "端口", "8个10/100/1000Mbps RJ45"),
               ("交换", "容量", "背板带宽16Gbps；包转发率只列了10Mbps:14880pps"),
               ("交换", "地址表", "MAC 8K"),
               ("电源", "供电", "DC 5V/1A"))),
    third("NET-01429", "S2116", U2116, "中关村在线",
          "16 个百兆口；背板两处都写成 6.4",
          "中关村在线点名博达 S2116，写 16 口和 10/100。太平洋同一型号写 6.4Gbps 和 1 个 Console。背板单位以太平洋为准，中关村在线没写单位。",
          rows(("交换", "端口", "16个口，10/100Base-TX，1个扩展模块"),
               ("交换", "容量", "太平洋写背板6.4Gbps，中关村在线写成6.4"),
               ("交换", "地址表", "MAC 4k"),
               ("硬件", "内存", "4M"),
               ("结构", "尺寸", "320×190×44"))),
    third("NET-01432", "S2124", US3, "太平洋电脑网",
          "24 个百兆口；背板 8Gbps 写在规格文本里",
          "太平洋博达历史页点名 S2124。没有从 S2116 抄 16 口。",
          rows(("交换", "端口", "24口，10/100Mbps，RJ45，1个Console"),
               ("交换", "容量", "背板带宽8Gbps"))),
    third("NET-01446", "S2226", ULIST, "太平洋电脑网",
          "24 个百兆口，另有 2 个扩展槽；背板 13Gbps 写在规格文本里",
          "太平洋博达历史页点名 S2226。电源后缀的 24 口和 26 口口径不同，不把那些行抄到这一条。",
          rows(("交换", "端口", "24口10/100，RJ45，1个Console，2个千兆/百兆扩展槽"),
               ("交换", "容量", "背板带宽13Gbps"))),
]
UNWRITTEN = [
    miss("NET-01396", "S1008", "待核", "https://detail.zol.com.cn/switches/index55256.shtml",
         "太平洋写 8 个百兆口和 MAC 2K。中关村在线另写 1 个上行口、DC5V 和 140×77×28mm，经销商页又写成 220V 和 170×98×28mm。不选。"),
    miss("NET-01402", "S1210-8P-150", "待核", U1210,
         "同一页端口数写成 8 个，端口描述又写成 8 个千兆 PoE 加 2 个千兆电口，标准栏还写成 802.11。不选。"),
    miss("NET-01403", "S1218-16P-330", "待核", U1218,
         "型号是 16P，列表却把端口数写成 8 个，并把 36G 放进内存。不抄。"),
    miss("NET-01407", "S1510-8P-120", "待核", U1218,
         "列表把端口描述截成“8个千兆POE端”，120W 没有出现在参数里。不补。"),
    miss("NET-01412", "S-2000-26", "待核", US3,
         "太平洋这一行的接口数目是空的，只剩 VLAN 和 MAC 4K，像套用的模板。不写。"),
    miss("NET-01413", "S-2002-24", "待核", ULIST,
         "接口数目是空的，VLAN 和 MAC 8K 与相邻几条相同。不把型号里的 24 当成端口数。"),
    miss("NET-01422", "S-2024", "待核", US3,
         "接口数目是空的。不从型号或相邻行补口数。"),
    miss("NET-01426", "S-2028", "待核", ULIST,
         "接口数目是空的。不从型号或相邻行补口数。"),
    miss("NET-01428", "S-2104-24", "待核", US3,
         "接口数目是空的。已有规格的 S-2102-24 口数不抄过来。"),
    miss("NET-01447", "S2226-2AC", "待核", U2AC,
         "MyPrice 写成 26 口、背板 13Gbps；没有单独说明相对 S2226 只是电源不同。不套用。"),
    miss("NET-01448", "S2226-2DC", "待核", US3,
         "太平洋只写 24 个百兆口。MyPrice 上相邻的交流型号写成 26 口。不选。"),
    miss("NET-01449", "S2226-AC_DC", "待核", UACDC,
         "MyPrice 写成 26 口和交直流电源，太平洋写成 24 个百兆口。不选。"),
]
UNWRITTEN += [
    miss(sid, model, "仍未找到", "", basis)
    for sid, model, basis in [
        ("NET-01399", "S1108", "没有找到博达 S1108 自己的端口页。不从 S1008 抄。"),
        ("NET-01400", "S1116", "没有找到博达 S1116 自己的端口页。不从 S1016 抄。"),
        ("NET-01401", "S1124", "没有找到博达 S1124 自己的端口页。不从 S1024 抄。"),
        ("NET-01404", "S1224M", "没有找到博达 S1224M 自己的端口页。"),
        ("NET-01405", "S1226-24P-330", "没有找到这一 PoE 档位自己的列。不从 S2226 抄。"),
        ("NET-01408", "S1516", "没有找到博达 S1516 自己的端口页。规格书列的是 S1516D。"),
        ("NET-01409", "S1518-16P-330", "没有找到这一 PoE 档位自己的列。"),
        ("NET-01410", "S1524C", "介绍只说了 S1524 有 24 个千兆口，不是 S1524C。不抄。"),
        ("NET-01411", "S1526-24P-400", "没有找到 400W 这一档自己的列。"),
        ("NET-01414", "S-2002-24E", "没有找到带 E 后缀的独立列。不从 S-2002-24 抄。"),
        ("NET-01415", "S2008", "没有找到博达 S2008 自己的端口页。"),
        ("NET-01416", "S2008E", "没有找到 S2008E 自己的端口页。"),
        ("NET-01417", "S2008WS", "没有找到 S2008WS 自己的端口页。"),
        ("NET-01418", "S2008WS-C", "没有找到带 C 后缀的独立列。"),
        ("NET-01419", "S2016", "没有找到博达 S2016 自己的端口页。不从 S1016 抄。"),
        ("NET-01420", "S2016WS", "没有找到 S2016WS 自己的端口页。"),
        ("NET-01421", "S2016WS-C", "没有找到带 C 后缀的独立列。"),
        ("NET-01423", "S2024WS-C", "没有找到 S2024WS-C 自己的端口页。"),
        ("NET-01424", "S2026", "没有找到博达 S2026 自己的端口页。不从 S2226 抄。"),
        ("NET-01425", "S2026E", "没有找到 S2026E 自己的端口页。"),
        ("NET-01430", "S2116B", "没有找到 S2116B 自己的端口页。不从 S2116 抄。"),
        ("NET-01431", "S2116E", "没有找到 S2116E 自己的端口页。"),
        ("NET-01434", "S2210-B", "S2200-B 规格书只有 S2212-B、S2220-B、S2228-B。没有 S2210-B。"),
        ("NET-01435", "S2210I-AC", "没有找到交流工业版自己的列。"),
        ("NET-01436", "S2210I-DC", "没有找到直流工业版自己的列。"),
        ("NET-01437", "S2210PB", "没有找到 S2210PB 自己的端口页。安装手册名不是这一型号。"),
        ("NET-01438", "S2210PB-C", "没有找到带 C 后缀的独立列。"),
        ("NET-01440", "S2218I-AC", "没有找到交流工业版自己的列。"),
        ("NET-01441", "S2218I-DC", "没有找到直流工业版自己的列。"),
        ("NET-01442", "S2218PB", "没有找到 S2218PB 自己的端口页。"),
        ("NET-01444", "S2224", "没有找到博达 S2224 自己的端口页。不从 S2124 抄。"),
        ("NET-01445", "S2224M", "没有找到 S2224M 自己的端口页。"),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1396, 1450) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)} {set(expect) - set(ids)}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "1000" in text["NET-01397"] or "16个" not in text["NET-01397"]:
        raise RuntimeError("S1016 被写成千兆")
    if "1000" in text["NET-01398"] or "4.8" not in text["NET-01398"]:
        raise RuntimeError("S1024 不对")
    if "16Gbps" not in text["NET-01406"] or "8个" not in text["NET-01406"]:
        raise RuntimeError("S1508 不对")
    if "1000" in text["NET-01429"] or "16个" not in text["NET-01429"]:
        raise RuntimeError("S2116 不对")
    if "16个" in text["NET-01432"] or "8Gbps" not in text["NET-01432"]:
        raise RuntimeError("S2124 抄了 16 口")
    if "26" in text["NET-01446"] or "24口" not in text["NET-01446"] or "13Gbps" not in text["NET-01446"]:
        raise RuntimeError("S2226 口数不对")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"三方": 6, "待核": 12, "仍未找到": 32}:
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
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for sid in SKIPPED:
        if not one(db, sid).spec_product_id:
            raise RuntimeError(sid)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, rack = prices[row["standard_id"]]
        if (device.template_id, device.original_price, device.rack_units) != (template_id, original_price, rack):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1068 or detail.cell(1068, 2).value != "NET-01389" or detail.cell(1019, 2).value != "NET-01323":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 243 or pending.max_row != 95 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
            third_added += 1
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    new_ids = {detail.cell(row, 2).value for row in range(1069, 1119)}
    if detail.max_row != 1118 or detail.cell(1069, 2).value != "NET-01396" or detail.cell(1118, 2).value != "NET-01449":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if detail.cell(1068, 2).value != "NET-01389" or SKIPPED & new_ids or third_added != 6 or pending_added != 12:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 249 or pending.max_row != 107 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01396 至 NET-01449 跳过已有规格的 4 条后这 50 条：完全匹配 0，系列级参数 0，三方 6，仍未找到 32，待核 12，并入别名 0。S1008C 和 S2212-B 没有套到不带后缀的型号上。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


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

"""追加 NET-03176 到 NET-03225。只写入已经打开的 S12704、S12708 硬件描述。"""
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
BATCH = "网络规格补采20261216-b50"
HW = "华为/HUAWEI"
S12704 = "https://support.huawei.com/enterprise/zh/doc/EDOC1000047465/d33a5fa"
S12708 = "https://support.huawei.com/enterprise/zh/doc/EDOC1000047465/485e9d1"
PTN900 = "https://support.huawei.com/enterprise/zh/routers/optix-ptn-900-pid-250597066"
ROUTERS = "https://support.huawei.com/enterprise/zh/category/routers-pid-1482607112869?submodel=doc"
E6616 = "https://support.huawei.com/enterprise/zh/optical-transmission/optixtrans-e6616-pid-250732937"
E9624 = "https://support.huawei.com/enterprise/zh/optical-transmission/optixtrans-e9624-pid-250733004"
E9600 = "https://support.huawei.com/enterprise/zh/optical-transmission/optixtrans-e9600-series-pid-265949421"
HN = "https://support.huawei.com/enterprise/zh/optical-access/optixstar-hn8145xr-pid-251629558"
OPTICAL = "https://support.huawei.com/enterprise/en/category/optical-transmission-pid-1482607141779"
SWITCHES = "https://support.huawei.com/enterprise/zh/category/switches-pid-1482605678974?submodel=doc"
QPAGE = "https://consumer.huawei.com/cn/support/content/zh-cn15814688/"
Q6PAGE = "https://consumer.huawei.com/cn/support/content/zh-cn15903814/"


def exact(standard_id, model, url, summary, basis, fields, rack):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "硬件描述标题是该机框。",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


WRITTEN = [
    exact("NET-03224", "S12704", S12704,
          "机箱高度10U；业务板槽位4个，交换网板槽位2个，主控板槽位2个；满配最大功耗2550瓦",
          "小节标题是 S12704。设备高10U。业务板槽位4个，交换网板槽位2个，主控板槽位2个。部件编码02114480，满配最大功耗2550瓦。端口随板卡，没有写固定口数。2200瓦是电源模块输出，没有当成整机功耗。没有抄 S12708。",
          [("结构", "高度", "机箱高度10U"),
           ("结构", "槽位", "业务板槽位4个，交换网板槽位2个，主控板槽位2个"),
           ("电源", "功耗", "满配最大功耗2550瓦")],
          10.0),
    exact("NET-03225", "S12708", S12708,
          "机箱高度15U；业务板槽位8个，交换网板槽位4个，主控板槽位2个；满配最大功耗5234瓦",
          "小节标题是 S12708。设备高15U。业务板槽位8个，交换网板槽位4个，主控板槽位2个。部件编码02114178，满配最大功耗5234瓦。端口随板卡，没有写固定口数。没有按 08 猜槽位，没有抄 S12704。",
          [("结构", "高度", "机箱高度15U"),
           ("结构", "槽位", "业务板槽位8个，交换网板槽位4个，主控板槽位2个"),
           ("电源", "功耗", "满配最大功耗5234瓦")],
          15.0),
]
UNWRITTEN = [
    miss("NET-03176", "OptiX PTN 950", PTN900, "产品文档页列出 OptiX PTN 950 的产品文档包和快速安装指南，没有打开到硬件描述正文，没有抄 7900 或 910。"),
    miss("NET-03177", "OptiX PTN 950A", ROUTERS, "路由器文档目录没有标题是 OptiX PTN 950A 的硬件描述，没有抄 950。"),
    miss("NET-03178", "OptiX PTN 960", PTN900, "产品文档页列出 OptiX PTN 960 的产品文档包，没有打开到硬件描述正文，没有抄 950 或 970。"),
    miss("NET-03179", "OptiX PTN 970", PTN900, "产品文档页列出 OptiX PTN 970 的快速安装指南，不是硬件描述，没有抄 970C。"),
    miss("NET-03180", "OptiX PTN 970C", ROUTERS, "路由器文档目录列出 OptiX PTN 970C。打开的 PTN 900 文档页没有它的硬件描述，没有抄 970。"),
    miss("NET-03181", "OptiX PTN 980", PTN900, "产品文档页列出 OptiX PTN 980 的快速安装指南，不是硬件描述，没有抄 990。"),
    miss("NET-03182", "OptiX PTN 990", PTN900, "产品文档页列出 OptiX PTN 990 的快速安装指南，不是硬件描述，没有抄 980。"),
    miss("NET-03183", "OptiXsense EF3000-A50", OPTICAL, "光传送文档目录没有打开到标题是 OptiXsense EF3000-A50 的硬件描述。"),
    miss("NET-03184", "HN8145XR", HN, "产品文档页的硬件描述是 EchoLife ONT 接口指标，彩页《HN8145XR Datasheet》没有打开正文，没有写入口数。"),
    miss("NET-03185", "OptiXstar A810", OPTICAL, "光传送文档目录没有打开到标题是 OptiXstar A810 的硬件描述。"),
    miss("NET-03186", "OptiXstar T823E-DL", OPTICAL, "光传送文档目录没有打开到标题是 OptiXstar T823E-DL 的硬件描述。"),
    miss("NET-03187", "OptiXstar W826P", OPTICAL, "光传送文档目录没有打开到标题是 OptiXstar W826P 的硬件描述。"),
    miss("NET-03188", "OptiXsense AIE", OPTICAL, "光传送文档目录没有打开到标题是 OptiXsense AIE 的硬件描述。"),
    miss("NET-03189", "OptiXtrans DC908", OPTICAL, "光传送文档目录列出 OptiXtrans DC908，没有打开到它的硬件描述，没有抄 DC908 Pro。"),
    miss("NET-03190", "OptiXtrans E6608", E6616, "打开的是 OptiXtrans E6616 产品文档页，硬件描述是 E6600 系列合集，没有打开到 E6608 自己的一节，没有抄 E6616。"),
    miss("NET-03191", "OptiXtrans E6608T", E6616, "打开的是 OptiXtrans E6616 产品文档页，没有标题是 OptiXtrans E6608T 的硬件描述，没有抄 E6608 或 E6616。"),
    miss("NET-03192", "OptiXtrans E6616", E6616, "产品文档页列出的硬件描述是 OptiXtrans E6600 系列，没有打开到只写 E6616 的正文，没有抄 E6608。"),
    miss("NET-03193", "OptiXtrans E9605", E9600, "系列文档页列出的硬件描述是 E9600 和 E9624X，没有打开到只写 E9605 的一节，没有抄 E9612。"),
    miss("NET-03194", "OptiXtrans E9612", E9600, "系列文档页没有标题是 OptiXtrans E9612 的硬件描述，没有抄 E9605 或 E9624。"),
    miss("NET-03195", "OptiXtrans E9624", E9624, "产品文档页列出 E9624 快速安装指南，硬件描述标题是 E9624X 和 E9600，没有打开到 E9624 自己的正文，没有抄 E9624X。"),
    miss("NET-03196", "OptiXtrans E9624X", E9624, "产品文档页列出《OptiXtrans E9624X V100R025C10 硬件描述》，没有打开正文，没有按 24 猜槽位，没有抄 E9624。"),
    miss("NET-03197", "路由Q1", QPAGE, "打开的页面把 Q1、Q2、Q2 Pro 写在一张接入数量表里，不是该型号单独的硬件描述，没有抄 Q2 的网口。"),
    miss("NET-03198", "路由Q2 Pro（3母装旗舰版）", QPAGE, "接入数量表把 Q2 Pro 的几种套装写在一起，不是这一款单独的硬件描述。括号里的套装名保留，没有抄子路由的网口。"),
    miss("NET-03199", "路由Q2 Pro（子母装）", QPAGE, "接入数量表把 Q2 Pro 子母装和 3 母装写在一起，没有单独打开这一款的硬件描述，没有抄 3 母装。"),
    miss("NET-03200", "路由Q2（1母1子）", QPAGE, "接入数量表把 Q2 的几种套装写在一起，没有单独打开 1母1子 的硬件描述，没有抄 3 母装。"),
    miss("NET-03201", "路由Q2（1母2子）", QPAGE, "接入数量表把 Q2 子母装 1 拖 2 和别的套装写在一起，没有单独打开这一款的硬件描述。"),
    miss("NET-03202", "路由Q2（3母装旗舰版）", QPAGE, "接入数量表把 Q2 3 母装和 Q2 Pro 写在一起，没有单独打开这一款的硬件描述，没有抄 Q2 Pro。"),
    miss("NET-03203", "路由Q2（子路由）", QPAGE, "子路由和母路由写在同一页，没有单独打开子路由的硬件描述，没有抄母路由或套装的网口数。"),
    miss("NET-03204", "路由Q2S（1母1子套装）", QPAGE, "页面把 Q2S 和 Q2、Q2 Pro 写在一起，没有单独打开 1母1子套装 的硬件描述。"),
    miss("NET-03205", "路由Q2S（畅玩套餐）", QPAGE, "页面没有标题是 路由Q2S（畅玩套餐） 的硬件描述，没有抄乐享套餐。"),
    miss("NET-03206", "路由Q2S（乐享套餐）", QPAGE, "页面没有标题是 路由Q2S（乐享套餐） 的硬件描述，没有抄畅玩套餐。"),
    miss("NET-03207", "路由Q2S（子路由）", QPAGE, "子路由和母路由写在同一页，没有单独打开 Q2S 子路由的硬件描述，没有抄套装网口。"),
    miss("NET-03208", "路由Q6 电力线版（1母+1子）", Q6PAGE, "打开的是组网说明，不是电力线版的硬件描述，没有抄网线版。"),
    miss("NET-03209", "路由Q6 电力线版（子路由）", Q6PAGE, "打开的是组网说明，不是电力线版子路由的硬件描述，没有抄母路由或网线版。"),
    miss("NET-03210", "路由Q6网线版（1母+3子）", Q6PAGE, "打开的是组网说明，不是网线版 1母+3子 的硬件描述，没有抄电力线版。"),
    miss("NET-03211", "路由Q6网线版（1母+5子）", Q6PAGE, "打开的是组网说明，不是网线版 1母+5子 的硬件描述，没有抄 1母+3子。"),
    miss("NET-03212", "路由Q6网线版（子路由）", Q6PAGE, "打开的是组网说明，不是网线版子路由的硬件描述，没有抄套装或电力线版。"),
    miss("NET-03213", "E050", SWITCHES, "交换机文档目录没有标题是 E050 的硬件描述，没有抄海康 DS-3E050。"),
    miss("NET-03214", "E628", SWITCHES, "交换机文档目录没有标题是 E628 的硬件描述。"),
    miss("NET-03215", "S3526C", SWITCHES, "交换机文档目录没有标题是 S3526C 的硬件描述，没有抄 S3528。"),
    miss("NET-03216", "S3526FM-DC48", SWITCHES, "交换机文档目录没有标题是 S3526FM-DC48 的硬件描述，没有抄 S3526C。"),
    miss("NET-03217", "S3528G", SWITCHES, "交换机文档目录没有标题是 S3528G 的硬件描述。打开过的 S5700 硬件描述是 S5720，没有抄过来，也没有抄博达。"),
    miss("NET-03218", "S3528P", SWITCHES, "交换机文档目录没有标题是 S3528P 的硬件描述，没有抄 S3528G 或博达。"),
    miss("NET-03219", "S3528P-EA", SWITCHES, "交换机文档目录没有标题是 S3528P-EA 的硬件描述，没有抄 S3528P。"),
    miss("NET-03220", "S3552F", SWITCHES, "交换机文档目录没有标题是 S3552F 的硬件描述，没有抄 S3528。"),
    miss("NET-03221", "S3552G", SWITCHES, "交换机文档目录没有标题是 S3552G 的硬件描述，没有抄 S3552F。"),
    miss("NET-03222", "S3552P", SWITCHES, "交换机文档目录没有标题是 S3552P 的硬件描述，没有抄 S3552G。"),
    miss("NET-03223", "S3552P-DC48", SWITCHES, "交换机文档目录没有标题是 S3552P-DC48 的硬件描述，没有抄 S3552P。"),
]
TARGETS = UNWRITTEN + WRITTEN


def blob(row):
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    expected = {f"NET-{number:05d}" for number in range(3176, 3226)}
    if set(ids) != expected or len(ids) != 50:
        raise RuntimeError(set(ids) ^ expected)
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 2, "仍未找到": 48}:
        raise RuntimeError(counts)
    left = blob(WRITTEN[0])
    right = blob(WRITTEN[1])
    if "15U" in left or "5234" in left or "业务板槽位8个" in left:
        raise RuntimeError("copied08")
    if "10U" in right or "2550" in right or "业务板槽位4个" in right:
        raise RuntimeError("copied04")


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
    neighbor = one(db, "NET-03175")
    neighbor_snap = (neighbor.spec_product_id, neighbor.model, neighbor.original_price, neighbor.template_id)
    series = one(db, "NET-03121")
    series_snap = (series.spec_product_id, series.rack_units, series.spec_summary)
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
        item.rack_units = row["rack"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
        db.flush()
        fresh = one(db, row["standard_id"])
        template_id, original_price, _old_rack, alias = prices[row["standard_id"]]
        if fresh.template_id != template_id or fresh.original_price != original_price or fresh.alias != alias or fresh.model != row["model"]:
            raise RuntimeError(row["standard_id"])
        if float(fresh.rack_units or 0) != row["rack"] or fresh.downlink_ports or fresh.uplink_ports or fresh.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
        if row["summary"] not in (fresh.spec_summary or ""):
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if item.spec_product_id or item.template_id != template_id or item.original_price != original_price or float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
    if (one(db, "NET-03175").spec_product_id, one(db, "NET-03175").model, one(db, "NET-03175").original_price, one(db, "NET-03175").template_id) != neighbor_snap:
        raise RuntimeError("neighbor")
    if (one(db, "NET-03121").spec_product_id, one(db, "NET-03121").rack_units, one(db, "NET-03121").spec_summary) != series_snap:
        raise RuntimeError("1800")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.max_row != 2518 or detail.cell(2518, 2).value != "NET-03175":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if wb["待核"].max_row != 208 or wb["三方来源"].max_row != 396 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    for row in sorted(TARGETS, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], HW, row["model"], row["disposition"], row["model"], "",
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    if detail.max_row != 2568 or detail.cell(2518, 2).value != "NET-03175" or detail.cell(2519, 2).value != "NET-03176" or detail.cell(2568, 2).value != "NET-03225":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if wb["待核"].max_row != 208 or wb["三方来源"].max_row != 396 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-03176 至 NET-03225：完全匹配 2，系列级参数 0，三方 0，仍未找到 48，待核 0，并入别名 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 2, 0, 0, 48, 0, 0)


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

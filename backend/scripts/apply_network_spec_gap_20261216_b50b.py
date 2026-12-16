"""把 NET-03176 到 NET-03223 改回原行。不改 S12704 和 S12708。"""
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
BATCH = "网络规格补采20261216-b50b"
HW = "华为/HUAWEI"
E9624 = "https://support.huawei.com/enterprise/zh/optical-transmission/optixtrans-e9624-pid-250733004"
E6616 = "https://support.huawei.com/enterprise/zh/optical-transmission/optixtrans-e6616-pid-250732937"
PTN950 = "https://support.huawei.com/enterprise/zh/routers/optix-ptn-950-pid-16547"
HN = "https://support.huawei.com/enterprise/zh/optical-access/optixstar-hn8145xr-pid-251629558"
PTN980 = "https://support.huawei.com/enterprise/zh/doc/EDOC1100197195"
Z7900 = "https://detail.zol.com.cn/1379/1378789/param.shtml"
ZS3526 = "https://detail.zol.com.cn/51/50358/param.shtml"
ZS3552 = "https://detail.zol.com.cn/51/50379/param.shtml"


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
        "summary": summary, "basis": basis, "fields": fields,
        "confidence": "低", "source_kind": "三方", "source_name": "中关村在线", "channel": "三方",
        "level": "C", "method": "三方页面/型号精确匹配",
        "note": "官网没有打开到这一款的规格表，中关村参数页标题对上。",
    }


def hold(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": []}


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": []}


def ports(text):
    return [("接口", "端口", text)]


WRITTEN = [
    third("NET-03186", "OptiXstar T823E-DL", "https://detail.zol.com.cn/transmission_equipmenterandreceiver/index1443995.shtml",
          "2个XGS-PON/GPON SFP接口；传输距离20公里；交流输入90到264伏；外形75×133×150毫米",
          "中关村页面标题是华为OptiXstar T823E-DL。接口写的是2个XGS-PON/GPON SFP。尺寸是毫米，没有写成U。没有抄 W826P。",
          ports("2个XGS-PON/GPON SFP接口，传输距离20公里") + [("电源", "输入", "交流输入90到264伏，50/60赫兹")]),
    third("NET-03187", "OptiXstar W826P", "https://detail.zol.com.cn/transmission_equipmenterandreceiver/index1962657.shtml",
          "网络侧1个XGS-PON；用户侧4个GE、1个POTS、1个USB，以及2.4GHz和5GHz Wi-Fi 6；外形160×86×45毫米",
          "中关村页面标题是华为OptiXstar W826P。12伏2安是适配器输出，没有写成整机功耗。尺寸是毫米，没有写成U。没有抄 T823E-DL。",
          ports("网络侧1个XGS-PON；用户侧4个GE、1个POTS、1个USB，以及2.4GHz和5GHz Wi-Fi 6") + [("结构", "外形", "160×86×45毫米，约354克")]),
    third("NET-03197", "路由Q1", "https://detail.zol.com.cn/1148/1148830/param.shtml",
          "母路由1个百兆WAN口、2个百兆LAN口；2.4GHz母路由450Mbps、子路由150Mbps；功耗小于12瓦",
          "中关村参数页标题是华为路由Q1。子路由网口数这一页没有写，没有从别的套装补。最高传输速率没有写入交换容量。",
          ports("母路由1个百兆WAN口、2个百兆LAN口") + [("电源", "功耗", "功耗小于12瓦")]),
    third("NET-03199", "路由Q2 Pro（子母装）", "https://detail.zol.com.cn/1261/1260443/param.shtml",
          "母路由3个千兆WAN/LAN自适应口，子路由1个千兆LAN口；最高传输速率1167Mbps；母路由功耗小于24瓦，子路由小于12瓦",
          "中关村参数页标题是华为路由Q2 Pro（子母装）。没有抄3母装。1167Mbps是无线速率，没有写入交换容量。",
          ports("母路由3个千兆WAN/LAN自适应口，子路由1个千兆LAN口") + [("电源", "功耗", "母路由功耗小于24瓦，子路由小于12瓦")]),
    third("NET-03200", "路由Q2（1母1子）", "https://detail.zol.com.cn/1206/1206363/param.shtml",
          "母路由3个千兆WAN/LAN自适应口，子路由1个千兆LAN口；最高传输速率1167Mbps；母路由功耗小于24瓦，子路由小于12瓦",
          "中关村参数页标题是华为路由Q2（1母1子）。没有抄1母2子或3母装。1167Mbps没有写入交换容量。",
          ports("母路由3个千兆WAN/LAN自适应口，子路由1个千兆LAN口") + [("电源", "功耗", "母路由功耗小于24瓦，子路由小于12瓦")]),
    third("NET-03202", "路由Q2（3母装旗舰版）", "https://detail.zol.com.cn/1212/1211520/param.shtml",
          "每台3个千兆WAN/LAN自适应口；包装是3台母路由；最高传输速率1167Mbps；功耗小于24瓦",
          "中关村参数页标题是华为路由Q2（3母装旗舰版）。包装清单是母路由3台。没有抄Q2 Pro，也没有写成子路由。",
          ports("每台3个千兆WAN/LAN自适应口，包装是3台母路由") + [("电源", "功耗", "功耗小于24瓦")]),
    third("NET-03203", "路由Q2（子路由）", "https://detail.zol.com.cn/1212/1211523/param.shtml",
          "1个千兆LAN口；最高传输速率1167Mbps；功耗小于12瓦",
          "中关村参数页标题是华为路由Q2（子路由）。只写了1个千兆LAN口，没有抄母路由或套装的3个网口。",
          ports("1个千兆LAN口") + [("电源", "功耗", "功耗小于12瓦")]),
    third("NET-03204", "路由Q2S（1母1子套装）", "https://detail.zol.com.cn/1320/1320713/param.shtml",
          "母路由3个千兆WAN/LAN自适应口，子路由1个千兆口；最高传输速率1267Mbps；母路由功耗小于24瓦，子路由小于12瓦",
          "中关村参数页标题是华为路由Q2S（1母1子套装）。12伏2安是适配器，没有当成整机功耗。没有抄畅玩或乐享套餐。",
          ports("母路由3个千兆WAN/LAN自适应口，子路由1个千兆口") + [("电源", "功耗", "母路由功耗小于24瓦，子路由小于12瓦")]),
    third("NET-03205", "路由Q2S（畅玩套餐）", "https://detail.zol.com.cn/wireless_router/index1366633.shtml",
          "母路由3个千兆WAN/LAN自适应口；最高传输速率1267Mbps",
          "中关村页面标题是华为路由Q2S（畅玩套餐）。这一页只写出母路由3个千兆口，没有写子路由口数，没有从1母1子套装补。",
          ports("母路由3个千兆WAN/LAN自适应口") + [("无线", "速率", "最高传输速率1267Mbps")]),
    third("NET-03207", "路由Q2S（子路由）", "https://detail.zol.com.cn/1367/1366607/param.shtml",
          "1个千兆以太网口；最高传输速率1267Mbps；功耗小于12瓦",
          "中关村参数页标题是华为路由Q2S（子路由）。只写了1个千兆口，没有抄套装母路由的3个网口。",
          ports("1个千兆以太网口") + [("电源", "功耗", "功耗小于12瓦")]),
    third("NET-03208", "路由Q6 电力线版（1母+1子）", "https://detail.zol.com.cn/1402/1401620/param.shtml",
          "母路由3个千兆自适应口，子路由1个千兆口；最高传输速率2976Mbps；母路由功耗小于24瓦，子路由小于12瓦",
          "中关村参数页标题是华为路由Q6 电力线版（1母+1子）。没有抄网线版的口数。2976Mbps没有写入交换容量。",
          ports("母路由3个千兆自适应口，子路由1个千兆口") + [("电源", "功耗", "母路由功耗小于24瓦，子路由小于12瓦")]),
    third("NET-03209", "路由Q6 电力线版（子路由）", "https://detail.zol.com.cn/1407/1406648/param.shtml",
          "1个千兆自适应口；最高传输速率2976Mbps；功耗小于12瓦",
          "中关村参数页标题是华为路由Q6 电力线版（子路由）。只写了1个千兆口，没有抄母路由的3个口，也没有抄网线版。",
          ports("1个千兆自适应口") + [("电源", "功耗", "功耗小于12瓦")]),
]
PENDING = [
    hold("NET-03198", "路由Q2 Pro（3母装旗舰版）", "https://detail.zol.com.cn/1367/1366615/param.shtml",
         "中关村参数页标题是华为路由Q2 Pro（3母装旗舰版）。同一页网络接口写3个10/100Mbps，有线标准又写了IEEE 802.3ab，口速对不上，整行待核，不写库。没有抄子母装的千兆口。"),
    hold("NET-03210", "路由Q6网线版（1母+3子）", "https://detail.zol.com.cn/wireless_router/index1401622.shtml",
         "中关村页面标题是华为路由Q6网线版（1母+3子）。同一格先写4个网口，括号里又是4个LAN加1个WAN，口数对不上，整行待核，不写库。没有抄电力线版。"),
    hold("NET-03211", "路由Q6网线版（1母+5子）", "https://detail.zol.com.cn/1407/1406650/param.shtml",
         "中关村参数页标题是华为路由Q6网线版（1母+5子）。包装清单是1台母路由加3台子路由，机身存储又同时写8口母路由和5口母路由，和标题对不上，整行待核，不写库。"),
]
E66 = "打开的是 OptiXtrans E6616 产品文档页。硬件描述标题都是 OptiXtrans E6600，勾选框写着客户账号可见，正文没打开。没有只写这一款的一节，三款没有互抄。"
E96 = "打开的是 OptiXtrans E9624 产品文档页。硬件描述7条标题都是 OptiXtrans E9600，勾选框写着客户账号可见，正文没打开。展开后也没有 E9624 或 E9624X 的硬件描述。没有按型号数字猜槽位。"
UNWRITTEN = [
    miss("NET-03176", "OptiX PTN 950", PTN950, "产品文档页没有硬件描述栏目。《OptiX PTN 950 V100R007C00 产品文档》客户账号可见，正文没打开。快速安装指南不算，没有抄 960 或 910。"),
    miss("NET-03177", "OptiX PTN 950A", Z7900, "中关村没有标题是 OptiX PTN 950A 的参数页。打开的是 PTN 7900E-32，没有抄 950。"),
    miss("NET-03178", "OptiX PTN 960", PTN950, "打开的是 OptiX PTN 950 文档页，没有标题是 OptiX PTN 960 的硬件描述。没有抄 950。"),
    miss("NET-03179", "OptiX PTN 970", PTN950, "打开的是 OptiX PTN 950 文档页，没有标题是 OptiX PTN 970 的硬件描述。没有抄 970C。"),
    miss("NET-03180", "OptiX PTN 970C", Z7900, "中关村没有标题是 OptiX PTN 970C 的参数页。打开的是 PTN 7900E-32，没有抄 970。"),
    miss("NET-03181", "OptiX PTN 980", PTN980, "打开的是快速安装指南，标题还把 NetEngine 8000 M8 和 OptiX PTN 980 写在一起，不是硬件描述，没有写3U。"),
    miss("NET-03182", "OptiX PTN 990", PTN950, "打开的是 OptiX PTN 950 文档页，没有标题是 OptiX PTN 990 的硬件描述。没有抄 980。"),
    miss("NET-03183", "OptiXsense EF3000-A50", E9624, "打开的 OptiXtrans E9624 文档页没有标题是 OptiXsense EF3000-A50 的硬件描述。没有抄别的 EF3000。"),
    miss("NET-03184", "HN8145XR", HN, "彩页《HN8145XR Datasheet 06(企业网)》勾选框写着客户账号可见，正文没打开。EchoLife ONT 接口指标也是客户账号，而且不是这一款，没有抄口数。"),
    miss("NET-03185", "OptiXstar A810", "https://detail.zol.com.cn/transmission_equipmenterandreceiver/index1443995.shtml", "中关村没有标题是 OptiXstar A810 的参数页。打开的是 OptiXstar T823E-DL，没有抄它的口数。"),
    miss("NET-03188", "OptiXsense AIE", E9624, "打开的 OptiXtrans E9624 文档页没有标题是 OptiXsense AIE 的硬件描述。没有抄 EF3000-A50。"),
    miss("NET-03189", "OptiXtrans DC908", E9624, "打开的 OptiXtrans E9624 文档页没有标题是 OptiXtrans DC908 的硬件描述。没有抄 DC908 Pro。"),
    miss("NET-03190", "OptiXtrans E6608", E6616, E66),
    miss("NET-03191", "OptiXtrans E6608T", E6616, E66),
    miss("NET-03192", "OptiXtrans E6616", E6616, E66 + "快速安装指南也是客户账号，不算硬件描述。"),
    miss("NET-03193", "OptiXtrans E9605", E9624, E96),
    miss("NET-03194", "OptiXtrans E9612", E9624, E96),
    miss("NET-03195", "OptiXtrans E9624", E9624, E96 + "E9624 快速安装指南也是客户账号，不算硬件描述。"),
    miss("NET-03196", "OptiXtrans E9624X", E9624, E96),
    miss("NET-03201", "路由Q2（1母2子）", "https://detail.zol.com.cn/1206/1206363/param.shtml", "打开的参数页标题是华为路由Q2（1母1子）。型号列表里有1母2子，但不是这一款的规格表，没有抄1母1子的口数。"),
    miss("NET-03206", "路由Q2S（乐享套餐）", "https://detail.zol.com.cn/wireless_router/index1366633.shtml", "打开的页面标题是华为路由Q2S（畅玩套餐）。型号列表里有乐享套餐，规格不是这一款，没有抄畅玩套餐的口数。"),
    miss("NET-03212", "路由Q6网线版（子路由）", "https://detail.zol.com.cn/1407/1406650/param.shtml", "打开的参数页标题是华为路由Q6网线版（1母+5子），不是子路由。这一页还混了5口和8口母路由，没有抄套装或电力线版的口数。"),
    miss("NET-03213", "E050", ZS3552, "中关村没有标题是 E050 的参数页。打开的是 Quidway S3552G-DC48，没有抄海康 DS-3E050。"),
    miss("NET-03214", "E628", ZS3552, "中关村没有标题是 E628 的参数页。打开的是 Quidway S3552G-DC48，没有抄它的口数。"),
    miss("NET-03215", "S3526C", ZS3526, "中关村没有标题是 S3526C 的参数页。打开的是 Quidway S3526E-FM-DC48，没有抄它的口数。"),
    miss("NET-03216", "S3526FM-DC48", ZS3526, "打开的参数页标题是 Quidway S3526E-FM-DC48，不是 S3526FM-DC48，没有抄。"),
    miss("NET-03217", "S3528G", ZS3552, "中关村没有标题是 S3528G 的参数页。打开的是 Quidway S3552G-DC48，没有抄博达的 S3528。"),
    miss("NET-03218", "S3528P", ZS3552, "中关村没有标题是 S3528P 的参数页。打开的是 Quidway S3552G-DC48，没有抄。"),
    miss("NET-03219", "S3528P-EA", ZS3552, "中关村没有标题是 S3528P-EA 的参数页。打开的是 Quidway S3552G-DC48，没有抄 S3528P。"),
    miss("NET-03220", "S3552F", ZS3552, "打开的参数页标题是 Quidway S3552G-DC48，不是 S3552F，没有抄。"),
    miss("NET-03221", "S3552G", ZS3552, "打开的参数页标题是 Quidway S3552G-DC48，不是 S3552G，没有抄。"),
    miss("NET-03222", "S3552P", ZS3552, "打开的参数页标题是 Quidway S3552G-DC48，不是 S3552P，没有抄。"),
    miss("NET-03223", "S3552P-DC48", ZS3552, "打开的参数页标题是 Quidway S3552G-DC48，不是 S3552P-DC48，没有抄。"),
]
TARGETS = UNWRITTEN + PENDING + WRITTEN


def blob(row):
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    expected = {f"NET-{number:05d}" for number in range(3176, 3224)}
    if set(ids) != expected or len(ids) != 48 or "NET-03224" in ids or "NET-03225" in ids:
        raise RuntimeError("ids")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"三方": 12, "待核": 3, "仍未找到": 33}:
        raise RuntimeError(counts)
    child = blob(next(row for row in WRITTEN if row["standard_id"] == "NET-03203"))
    q6 = blob(next(row for row in WRITTEN if row["standard_id"] == "NET-03209"))
    if "3个" in child or "3 个" in q6 or "4个" in blob(next(row for row in WRITTEN if row["standard_id"] == "NET-03208")):
        raise RuntimeError("copied ports")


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
    left = one(db, "NET-03224")
    right = one(db, "NET-03225")
    if left.spec_product_id != 46356 or float(left.rack_units or 0) != 10 or right.spec_product_id != 46357 or float(right.rack_units or 0) != 15:
        raise RuntimeError("S127")
    s127 = (left.spec_summary, right.spec_summary, left.source_url, right.source_url)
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
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
        db.flush()
        fresh = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if fresh.template_id != template_id or fresh.original_price != original_price or fresh.alias != alias or fresh.model != row["model"]:
            raise RuntimeError(row["standard_id"])
        if float(fresh.rack_units or 0) != float(old_rack or 0) or fresh.downlink_ports or fresh.uplink_ports or fresh.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN + PENDING:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if item.spec_product_id or item.template_id != template_id or item.original_price != original_price or float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
    if (one(db, "NET-03224").spec_summary, one(db, "NET-03225").spec_summary, one(db, "NET-03224").source_url, one(db, "NET-03225").source_url) != s127:
        raise RuntimeError("S127 changed")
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
    if detail.max_row != 2568 or detail.cell(2568, 2).value != "NET-03225" or detail.cell(2518, 2).value != "NET-03175":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if pending.max_row != 208 or third_sheet.max_row != 396 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    before = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(1, detail.max_row + 1)}
    params_before = params.max_row
    located: dict[str, list[int]] = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    edited = set()
    third_added = 0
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
            third_added += 1
            excel_row_third = third_sheet.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_sheet, excel_row_third, col, cell)
        if row["disposition"] == "待核":
            excel_row_pending = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending, excel_row_pending, col, cell)
    for excel_row, values in before.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if excel_row not in edited and now != values:
            raise SystemExit(f"第 {excel_row} 行被改动")
        if excel_row in edited:
            for col in (1, 2, 3, 4, 6, 7, 9):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(f"{now[1]} 第 {col} 列被改动")
    if detail.cell(located["NET-03224"][0], 5).value != "完全匹配" or detail.cell(located["NET-03225"][0], 5).value != "完全匹配":
        raise SystemExit("S127 行被改")
    if detail.max_row != 2568 or wb["并入别名"].max_row != 31:
        raise SystemExit("行数变了")
    if third_added != 12 or third_sheet.max_row != 408 or pending.max_row != 211:
        raise SystemExit(f"附表 {third_sheet.max_row} {pending.max_row}")
    if params.max_row != params_before + sum(len(row["fields"]) for row in TARGETS):
        raise SystemExit("参数行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 48 条只改原行：新写入 12，其中完全匹配 0、三方 12，仍未找到 33，待核 3。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 12, 0, 12, 33, 3)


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

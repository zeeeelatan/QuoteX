"""补 NET-01610 到 NET-01674 里还没有规格页的 50 条。

FastIron-CX 只抄安装指南里该型号自己的段落。不带端口后缀的 VDX 不选子型号。
光端机不把单纤、双纤、公里数或路数互相套用。
"""
from __future__ import annotations

import os
import shutil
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
BATCH = "网络规格补采20261216-b24"
BR = "博科/Brocade"
NT = "成都数维通信/NetTAP"
MR = "博瀛通信/MRD"
CZ = "川正/CIZI-OP"
TMP = Path("/tmp/spec50r")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
FCX_SRC = PDF_ROOTS[1] / "网络-博科/fcx-series-installation.pdf"
PDFS = {
    "fcx": (FCX_SRC, "网络-博科/fcx-series-installation.pdf"),
    "ws": (TMP / "ws.pdf", "网络-博科/fastiron-ws-series.pdf"),
    "ftap": (TMP / "ftap.pdf", "网络-数维/nt-ftap-48xe.pdf"),
}
UFCX = "https://andovercg.com/datasheets/brocade-installation-manual-648s.pdf"
UWS = "https://www.andovercg.com/datasheets/brocade-FastIron-ws-datasheet.pdf"
UTI = "https://www.spectra.com/wp-content/uploads/turboiron-24x-ds.pdf"
U6720 = "https://www.spectra.com/wp-content/uploads/brocade-vdx-6720-switch-datasheet.pdf"
UFTAP = "https://www.network-packet.com/photo/network-packet/document/16632/NT-FTAP-48XE%20Network%20TAP%20NPB.pdf"
SKIPPED = {
    "NET-01617", "NET-01620", "NET-01621", "NET-01622", "NET-01623", "NET-01624",
    "NET-01625", "NET-01626", "NET-01629", "NET-01630", "NET-01634", "NET-01635",
    "NET-01636", "NET-01648", "NET-01661",
}
CZ_BASIS = "川正目录这次没有抽出这个订货字符串。已入库的相邻光端机把单模、多模和单纤写在同一段，不往这条的纤型、公里数或路数上套。"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", BR)
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf=None, rack=None, site="Brocade", brand=BR):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="系列级参数", url=url,
        source_name=site, source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="厂商文档该型号段落。", basis=basis,
        summary=summary, fields=fields,
    )


def exact(standard_id, model, url, summary, basis, fields, pdf, rack, site, brand):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="完全匹配", url=url,
        source_name=site, source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="厂商文档点名该型号。", basis=basis,
        summary=summary, fields=fields,
    )


def miss(standard_id, model, disposition, url, basis, brand=BR):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    series("NET-01610", "FastIron-CX624S", UFCX,
           "20 个千兆口加 4 个 Combo；可选双口万兆 XFP 写在规格文本里",
           "安装指南把 FCX 624S 写成 twenty 个 10/100/1000 口加四个 Combo，另有可选双口 XFP。没有抄 624-E 的 twenty four，也没有抄 648。",
           rows(("接口", "端口", "twenty 10/100/1000 Mbps ports plus four Combo ports"),
                ("接口", "管理", "DB-9 serial Console and an RJ-45 out-of-band management port"),
                ("接口", "堆叠", "two dedicated 16 GbE CX4 ports; optional two-port 10 Gbps XFP module"),
                ("电源", "电源", "up to two power supplies")),
           "fcx", 1.0),
    series("NET-01611", "FastIron-CX648-E", UFCX,
           "正文写 44 个千兆口；可选万兆模块那一行另写成 48，两种都留在规格文本里",
           "FCX 648-E 正文是 forty four 个 10/100/1000 口，可选四口 SFP 或四口 SFP+。装上万兆模块的表行写成 48 个电口。两处都留下，不选成已配置口数，也不抄 624-E 的 24 口。",
           rows(("接口", "端口", "forty four 10/100/1000 Mbps ports"),
                ("接口", "模块", "optional four-port 1GbE SFP module or four-port 10 Gbps SFP+ module; the 10 Gbps row also writes 48 RJ-45 ports"),
                ("接口", "管理", "serial Console and an RJ-45 out-of-band management port"),
                ("电源", "电源", "up to two power supplies")),
           "fcx", 1.0),
    series("NET-01612", "FastIron-CX648S", UFCX,
           "44 个千兆电口加 4 个 Combo；可选双口万兆 XFP 写在规格文本里",
           "FCX 648S 正文是 forty four 个电口加四个 Combo，堆叠口是 CX4，可选模块是双口 XFP。表格里串行出来的 44 20 不采用。没有抄 624S 的 twenty。",
           rows(("接口", "端口", "forty four 10/100/1000 Mbps RJ-45 ports plus four Combo ports"),
                ("接口", "管理", "DB-9 serial Console and an RJ-45 out-of-band management port"),
                ("接口", "堆叠", "two dedicated 16 Gbps CX4 ports; optional two-port 10 Gbps XFP module"),
                ("电源", "电源", "up to two power supplies")),
           "fcx", 1.0),
    series("NET-01613", "FastIron-WS624", UWS,
           "20 个百兆口加 4 个 Combo；交换能力 12Gbps 写在规格文本里",
           "FastIron WS 规格书把 WS 624 单列成 20 个 10/100 口加四个 Combo，交换能力列是 12 Gbps。系列写明 1RU。没有抄千兆的 624G。",
           rows(("接口", "端口", "20x10/100 Mbps ports plus four RJ45/SFP combo ports"),
                ("性能", "交换", "Switching Performance 12 Gbps, Forwarding Performance 9 Mpps"),
                ("结构", "高度", "one rack unit (1RU)")),
           "ws", 1.0),
    series("NET-01614", "FastIron-WS624G", UWS,
           "20 个千兆口加 4 个 Combo；交换能力 48Gbps 写在规格文本里",
           "WS 624G 列是 20 个 10/100/1000 口加四个 Combo，交换能力 48 Gbps。没有抄百兆 WS 624 的 12 Gbps，也没有抄 44 口。",
           rows(("接口", "端口", "20x10/100/1000 Mbps ports plus four RJ45/SFP combo ports"),
                ("性能", "交换", "Switching Performance 48 Gbps, Forwarding Performance 36 Mpps"),
                ("结构", "高度", "one rack unit (1RU)")),
           "ws", 1.0),
    series("NET-01615", "FastIron-WS648", UWS,
           "44 个百兆口加 4 个 Combo；交换能力 16.8Gbps 写在规格文本里",
           "WS 648 列是 44 个 10/100 口加四个 Combo，交换能力 16.8 Gbps。没有抄千兆 WS 648G 的 96 Gbps。",
           rows(("接口", "端口", "44x10/100 Mbps ports plus four RJ45/SFP combo ports"),
                ("性能", "交换", "Switching Performance 16.8 Gbps, Forwarding Performance 12.6 Mpps"),
                ("结构", "高度", "one rack unit (1RU)")),
           "ws", 1.0),
    series("NET-01616", "FastIron-WS648G", UWS,
           "44 个千兆口加 4 个 Combo；交换能力 96Gbps 写在规格文本里",
           "WS 648G 列是 44 个 10/100/1000 口加四个 Combo，交换能力 96 Gbps。没有抄百兆 WS 648 的 16.8 Gbps。",
           rows(("接口", "端口", "44x10/100/1000 Mbps ports plus four RJ45/SFP combo ports"),
                ("性能", "交换", "Switching Performance 96 Gbps, Forwarding Performance 72 Mpps"),
                ("结构", "高度", "one rack unit (1RU)")),
           "ws", 1.0),
    series("NET-01618", "TurboIron24X", UTI,
           "1U；24 个 1/10GbE SFP+ 加 4 个千兆电口",
           "TurboIron 24X 规格书的订货行写 1U、24 个 1GbE/10GbE SFP+ 和四个 10/100/1000 电口。文件站点返回 403，只留链接。库内型号不改成 TI-24X-AC。",
           rows(("结构", "高度", "1U"),
                ("接口", "端口", "24 ports of 1 GbE/10 GbE SFP+, four ports of 10/100/1000 RJ-45"),
                ("接口", "管理", "one 10/100/1000 Mbps RJ-45 port and one DB9 serial console")),
           None, 1.0),
    exact("NET-01637", "NT-FTAP-48XE", UFTAP,
          "48 个万兆 SFP+；双向 480Gbps 和最多 24 路双工写在规格文本里",
          "NetTAP 规格书标题就是 NT-FTAP-48XE，接口表写 48 个 SFP+，机架栏写 1U。最多 24 路双工是处理上限，不写成已配置口数。没有抄 NT-IMXTAP-16G-E。",
          rows(("接口", "端口", "48 * SFP+ slots; support 10GE/GE"),
               ("接口", "管理", "1* 10/100/1000M electrical interface"),
               ("性能", "处理", "bidirectional bandwidth 480Gbps; Max 24*10GE ports Rx/Tx duplex processing"),
               ("结构", "高度", "Rack space (U) 1U"),
               ("电源", "供电", "AC110-240V/DC-48V optional")),
          "ftap", 1.0, "NetTAP", NT),
]

UNWRITTEN = [
    miss("NET-01619", "FCSLB16", "仍未找到", None, "没有找到型号 FCSLB16 自己的规格页。不从 FastIron 或 FI-SX800-AC 抄。"),
    miss("NET-01627", "VDX-6720", "待核", U6720, "规格书写明分成 1U 的 VDX 6720-24（24 个万兆口）和 2U 的 VDX 6720-60（60 个万兆口）。库内型号没有端口后缀，不选其中一款。"),
    miss("NET-01628", "VDX-6730", "仍未找到", None, "库内型号没有端口后缀。这次没有拿到不分后缀的规格列，不用 6720 或带端口后缀的子型号填写。"),
    miss("NET-01631", "VDX-6940", "仍未找到", None, "库内型号没有端口后缀。这次没有拿到不分后缀的规格列，不用 36Q 或 144S 填写。"),
    miss("NET-01632", "TNM4000", "仍未找到", None, "没有找到博瀛 TNM4000 自己的规格页。", MR),
    miss("NET-01633", "TNM6000E", "仍未找到", None, "没有找到博瀛 TNM6000E 自己的规格页。不从 TNM4000 的名字推测。", MR),
    miss("NET-01638", "CRV-S208", "仍未找到", None, "没有找到 CRV-S208 自己的规格页。", CZ),
]
UNWRITTEN += [
    miss(sid, model, "仍未找到", None, CZ_BASIS, CZ)
    for sid, model in [
        ("NET-01639", "CZ3100 WS-20SC-A/B 60公里"),
        ("NET-01640", "CZ3100LC 含SFP单模模块"),
        ("NET-01641", "CZ3100MS-2SC 一对价格"),
        ("NET-01642", "CZ3100MS-ZSC ST接口"),
        ("NET-01643", "CZ3100NM-2SC"),
        ("NET-01644", "CZ3100NS-20SC 100公里"),
        ("NET-01645", "CZ3100NS-20SC 20公里"),
        ("NET-01646", "CZ3100NS-20SC 40公里"),
        ("NET-01647", "CZ3100NS-20SC 60公里"),
        ("NET-01649", "CZ3100WS-20SC 20公里"),
        ("NET-01650", "CZ3100WS-20SC 60公里"),
        ("NET-01651", "CZ3100WS-20SC 80公里"),
        ("NET-01652", "CZ3100-WS-20SC-A/B 20公里"),
        ("NET-01653", "CZ3102 单模单纤"),
        ("NET-01654", "CZ3102 单模双纤"),
        ("NET-01655", "CZ3104 单模单纤"),
        ("NET-01656", "CZ3104 单模双纤"),
        ("NET-01657", "CZ3108 单模单纤"),
        ("NET-01658", "CZ3108 单模双纤"),
        ("NET-01659", "CZ3200LC 不含模块"),
        ("NET-01660", "CZ3200LC 含SFP单模模块"),
        ("NET-01662", "CZ3200WS-20SCA/B 20公里"),
        ("NET-01663", "CZ3200WS-20SCA/B 60公里"),
        ("NET-01664", "CZ3200WS-20SCA/B 80公里"),
        ("NET-01665", "CZ3202 单模单纤"),
        ("NET-01666", "CZ3202 单模双纤"),
        ("NET-01667", "CZ3208 单模双纤"),
        ("NET-01668", "CZ3216 单模单纤"),
        ("NET-01669", "CZ-661V1D 带485反向数据"),
        ("NET-01670", "CZ-661V1D 全视频"),
        ("NET-01671", "CZ668VED 带485反向数据"),
        ("NET-01672", "CZ6616VED 带485反向数据"),
        ("NET-01673", "CZ801-P"),
        ("NET-01674", "CZ-TL3 光纤转换器 一对 交换机"),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1610, 1675) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)} {sorted(set(expect) - set(ids))} extra {sorted(set(ids) - set(expect))}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "forty" in text["NET-01610"] or "48" in text["NET-01610"] or "twenty " not in text["NET-01610"]:
        raise RuntimeError("624S 抄了 648 或 624-E")
    if "SFP+" not in text["NET-01611"] or "forty four" not in text["NET-01611"] or "XFP" in text["NET-01611"]:
        raise RuntimeError("648-E 抄了 S 款模块")
    if "forty four" not in text["NET-01612"] or "Combo" not in text["NET-01612"] or "SFP+" in text["NET-01612"]:
        raise RuntimeError("648S 抄了 E 款")
    if "1000" in text["NET-01613"] or "44" in text["NET-01613"] or "12 Gbps" not in text["NET-01613"]:
        raise RuntimeError("WS624 抄了千兆或 48 口")
    if "44" in text["NET-01614"] or "12 Gbps" in text["NET-01614"] or "10/100/1000" not in text["NET-01614"]:
        raise RuntimeError("WS624G 抄了百兆或 48 口")
    if "1000" in text["NET-01615"] or "96 Gbps" in text["NET-01615"] or "16.8 Gbps" not in text["NET-01615"]:
        raise RuntimeError("WS648 抄了千兆")
    if "16.8" in text["NET-01616"] or "96 Gbps" not in text["NET-01616"] or "10/100/1000" not in text["NET-01616"]:
        raise RuntimeError("WS648G 抄了百兆")
    if "48-port" in text["NET-01618"] or "1U" not in text["NET-01618"] or "24 ports" not in text["NET-01618"]:
        raise RuntimeError("TurboIron 口数不对")
    if "SFP+" not in text["NET-01637"] or "1U" not in text["NET-01637"] or "IMX" in text["NET-01637"]:
        raise RuntimeError("FTAP 抄了别的分流器")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 1, "系列级参数": 8, "待核": 1, "仍未找到": 40}:
        raise RuntimeError(counts)
    for row in WRITTEN + UNWRITTEN:
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (source, relative) in PDFS.items():
        data = source.read_bytes()
        if not data.startswith(b"%PDF-") or len(data) < 10000:
            raise RuntimeError(relative)
        for root in PDF_ROOTS:
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or dest.read_bytes()[:5] != b"%PDF-":
                shutil.copyfile(source, dest)
        saved[key] = relative
    return saved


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
    pdfs = install_pdfs()
    prices = {}
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for sid in SKIPPED:
        if not one(db, sid).spec_product_id:
            raise RuntimeError(sid)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row["pdf"] else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = relative
        device.spec_summary = row["summary"]
        if row["rack"] is not None:
            device.rack_units = row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(expect_rack or 0):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
            raise RuntimeError(row["standard_id"])
    kept = one(db, "NET-01609")
    if kept.spec_product_id != 45757 or kept.model != "FastIron-CX624-E":
        raise RuntimeError("FastIron-CX624-E 被改")
    sibling = one(db, "NET-01648")
    if sibling.spec_product_id != 41438 or sibling.model != "CZ3100WS-20FC":
        raise RuntimeError("CZ3100WS-20FC 被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1218 or detail.cell(1218, 2).value != "NET-01609" or detail.cell(1169, 2).value != "NET-01524":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 285 or pending.max_row != 138 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = PDFS[row["pdf"]][1] if row.get("pdf") else None
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
        if row["disposition"] == "三方":
            third_added += 1
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    new_ids = {detail.cell(row, 2).value for row in range(1219, 1269)}
    if detail.max_row != 1268 or detail.cell(1219, 2).value != "NET-01610" or detail.cell(1268, 2).value != "NET-01674":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1219, 2).value} {detail.cell(1268, 2).value}")
    if detail.cell(1218, 2).value != "NET-01609" or SKIPPED & new_ids or third_added != 0 or pending_added != 1:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 285 or pending.max_row != 139 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01610 至 NET-01674 跳过已有规格的 15 条后这 50 条：完全匹配 1，系列级参数 8，三方 0，仍未找到 40，待核 1，并入别名 0。VDX 不选端口后缀，光端机不混纤型和路数。")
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

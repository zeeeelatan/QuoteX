"""把 617a54b 里仍未找到的 17 条补进原明细行。

只写该型号自己的手册句子。不改原价、模板，也不另起一行。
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
BATCH = "网络规格补采20261216-b26b"
DELL = "戴尔&易安信/DELL&EMC"
TMP = Path("/tmp/spec50u")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PDFS = {
    "mxl": (TMP / "mxl.pdf", "网络-戴尔/mxl-10-40gbe.pdf"),
    "pc2016": (TMP / "pc2016b.pdf", "网络-戴尔/powerconnect-2016-guide.pdf"),
    "pc2124": (TMP / "pc2124.pdf", "网络-戴尔/powerconnect-2124-guide.pdf"),
    "pc22": (TMP / "pc22.pdf", "网络-戴尔/powerconnect-2216-guide.pdf"),
    "pc26": (TMP / "pc26.pdf", "网络-戴尔/powerconnect-26xx-guide.pdf"),
    "pc2700": (TMP / "pc2700.pdf", "网络-戴尔/powerconnect-2700.pdf"),
    "pc3024": (TMP / "pc3024.pdf", "网络-戴尔/powerconnect-3024-guide.pdf"),
    "pc3048": (TMP / "pc3048b.pdf", "网络-戴尔/powerconnect-3048-guide.pdf"),
    "pc3324": (TMP / "pc3324.pdf", "网络-戴尔/powerconnect-3324-guide.pdf"),
}
UMXL = "https://i.dell.com/sites/csdocuments/Shared-Content_data-Sheets_Documents/ar/dz/ESG-Dell-Force10-MXL-Spec-Sheet.pdf"
U2016 = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_powerconnect/powerconnect-enet-usw-16p-2016_user%27s%20guide_en-us.pdf"
U2124 = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_powerconnect/powerconnect-2124_user%27s%20guide_en-us.pdf"
U2216 = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_powerconnect/powerconnect-2216_user%27s%20guide_en-us.pdf"
U2608 = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_powerconnect/powerconnect-2608_user%27s%20guide_en-us.pdf"
U2700 = "https://www.andovercg.com/datasheets/dell-powerconnect-2708.pdf"
U3024 = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_powerconnect/powerconnect-enet-msw-24p-3024_user%27s%20guide_en-us.pdf"
U3048 = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_powerconnect/powerconnect-enet-msw-48p-3048_user%27s%20guide_en-us.pdf"
U3324 = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_powerconnect/powerconnect-3324_user%27s%20guide_en-us.pdf"
FROZEN = ("NET-01759", "NET-01763", "NET-01794", "NET-01801", "NET-01803")


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("brand", DELL)
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf, rack=1.0):
    return item(
        standard_id=standard_id, model=model, disposition="系列级参数", url=url,
        source_name="Dell", source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="厂商文档该型号段落。", basis=basis,
        summary=summary, fields=fields,
    )


def exact(standard_id, model, url, summary, basis, fields, pdf):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url,
        source_name="Dell", source_kind="官网", pdf=pdf, rack=None, confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="厂商规格书点名该产品。", basis=basis,
        summary=summary, fields=fields,
    )


WRITTEN = [
    exact("NET-01760", "MXL10/40GbE", UMXL,
          "刀片交换模块；最多 32 个内部 10GbE，固定 2 个 40GbE；1.28Tbps 写在规格文本里",
          "规格书标题是 Dell Force10 MXL 10/40GbE，库内型号不改。32 个口是最多，FlexIO 是选配，都不记成已配置口。没有写成 U，也没有抄 MX9116n。",
          rows(("接口", "端口", "Up to 32 line-rate 10GbE KR ports; 2 line-rate fixed 40GbE QSFP+ ports"),
               ("接口", "扩展", "2 optional FlexIO modules; only 1 copper module per MXL"),
               ("性能", "交换", "Switch fabric capacity 1.28 Tbps full-duplex"),
               ("结构", "形态", "Single-wide I/O module for M1000e blade enclosure")),
          "mxl"),
    series("NET-01781", "PowerConnect 2016", U2016,
           "1U；16 个 10/100 电口",
           "2016/2024 手册把 2016 写成 16 个 10/100 口，并写明标准 1U。没有抄 2024 的 24 口。",
           rows(("结构", "高度", "Standard 1U chassis"),
                ("接口", "端口", "16 (PowerConnect 2016) 10/100-Mbps switching ports"),
                ("性能", "地址", "4-KB MAC address entries")),
           "pc2016"),
    series("NET-01782", "PowerConnect 2024", U2016,
           "1U；24 个 10/100 电口",
           "同一本手册把 2024 写成 24 个 10/100 口。没有抄 2016 的 16 口。",
           rows(("结构", "高度", "Standard 1U chassis"),
                ("接口", "端口", "24 (PowerConnect 2024) 10/100-Mbps switching ports"),
                ("性能", "地址", "4-KB MAC address entries")),
           "pc2016"),
    series("NET-01783", "PowerConnect 2124", U2124,
           "1U；24 个 10/100 电口加 1 个 10/100/1000 口",
           "2124/2508 手册的 2124 条目是 24 个百兆口加 1 个千兆口，并写明标准 1U。没有抄 2508 的 8 个千兆口。",
           rows(("结构", "高度", "Standard 1U chassis"),
                ("接口", "端口", "24 10/100-Mbps plus 1 10/100/1000-Mbps switch ports (PowerConnect 2124)")),
           "pc2124"),
    series("NET-01784", "PowerConnect 2216", U2216,
           "1U；16 个 10/100 电口",
           "2216/2224/2324 手册把 2216 写成 16 个 10/100 口。手册原文带 Gigabit 字样，端口标准仍按 10/100 记。没有抄 2324 的两个千兆口。",
           rows(("结构", "高度", "standard 1U chassis"),
                ("接口", "端口", "PowerConnect 2216 — 16 ports, 10/100-Mbps")),
           "pc22"),
    series("NET-01785", "PowerConnect 2224", U2216,
           "1U；24 个 10/100 电口",
           "同一本手册把 2224 写成 24 个 10/100 口。没有抄 2216 的 16 口，也没有抄 2324 的两个千兆口。",
           rows(("结构", "高度", "standard 1U chassis"),
                ("接口", "端口", "PowerConnect 2224 — 24 ports, 10/100-Mbps")),
           "pc22"),
    series("NET-01786", "PowerConnect 2324", U2216,
           "1U；24 个 10/100 电口，另加 2 个 10/100/1000 口",
           "手册把 2324 写成 24 个口再加两个 10/100/1000 口。这两个千兆口不写到 2216 或 2224。",
           rows(("结构", "高度", "standard 1U chassis"),
                ("接口", "端口", "PowerConnect 2324 — 24 ports, plus two additional RJ-45 ports, 10/100/1000-Mbps")),
           "pc22"),
    series("NET-01787", "PowerConnect 2508", U2124,
           "1U；8 个 10/100/1000 电口",
           "2124/2508 手册的 2508 条目是 8 个千兆电口，并写明标准 1U。没有抄 2124 的 24 个百兆口，也没有抄 2608。",
           rows(("结构", "高度", "Standard 1U chassis"),
                ("接口", "端口", "8 10/100/1000-Mbps switch ports (PowerConnect 2508)")),
           "pc2124"),
    series("NET-01788", "PowerConnect 2608", U2608,
           "1U；8 个 10/100/1000 电口",
           "26xx 手册把 2608 写成 8 个千兆电口，并写明标准 1U。没有抄 2624 的组合 SFP。",
           rows(("结构", "高度", "standard 1U chassis"),
                ("接口", "端口", "10/100/1000-Mbps switch ports; 8 ports (PowerConnect 2608)")),
           "pc26"),
    series("NET-01789", "PowerConnect 2624", U2608,
           "1U；24 个 10/100/1000 电口，其中 1 个是 RJ-45/SFP 组合口",
           "同一本手册把 2624 写成 24 个千兆口，含一个组合 SFP。这个 SFP 不写到 2608。",
           rows(("结构", "高度", "standard 1U chassis"),
                ("接口", "端口", "24 ports, including one combination RJ-45/SFP port (PowerConnect 2624)")),
           "pc26"),
    series("NET-01790", "PowerConnect 2708", U2700,
           "1U；8 个千兆电口；交换容量 16.0Gbps 写在规格文本里",
           "2700 规格书的 2708 列是 8 个 10/100/1000 口、16.0Gbps、11.9Mpps，并写 1U。没有抄 2748 的 144Gbps，也没有写 SFP。",
           rows(("结构", "高度", "1U, rack-mounting kit"),
                ("接口", "端口", "8 10/100/1000BASE-T ports"),
                ("性能", "交换", "Switching capacity 16.0 Gbps, Forwarding rate 11.9 Mpps")),
           "pc2700"),
    series("NET-01791", "PowerConnect 2716", U2700,
           "1U；16 个千兆电口；交换容量 32.0Gbps 写在规格文本里",
           "2716 列是 16 个千兆电口、32.0Gbps、23.7Mpps。巨型帧写在 2716 上。没有抄 2724 的 SFP。",
           rows(("结构", "高度", "1U, rack-mounting kit"),
                ("接口", "端口", "16 10/100/1000BASE-T ports"),
                ("性能", "交换", "Switching capacity 32.0 Gbps, Forwarding rate 23.7 Mpps"),
                ("性能", "帧", "Jumbo frame support up to 9000 Bytes")),
           "pc2700"),
    series("NET-01792", "PowerConnect 2724", U2700,
           "1U；24 个千兆电口加 2 个 SFP 组合槽；交换容量 48.0Gbps 写在规格文本里",
           "2724 列是 24 个千兆电口和 2 个 SFP 组合槽、48.0Gbps、35.6Mpps。没有抄 2748 的 144Gbps。",
           rows(("结构", "高度", "1U, rack-mounting kit"),
                ("接口", "端口", "24 10/100/1000BASE-T ports, 2 SFP slots (combo)"),
                ("性能", "交换", "Switching capacity 48.0 Gbps, Forwarding rate 35.6 Mpps"),
                ("性能", "帧", "Jumbo frame support up to 9000 Bytes")),
           "pc2700"),
    series("NET-01793", "PowerConnect 2748", U2700,
           "1U；48 个千兆电口加 4 个 SFP 组合槽；规格书印的交换容量是 144Gbps",
           "2748 列印的是 48 个千兆电口、4 个 SFP 组合槽、交换容量 144Gbps、转发 71.4Mpps。按印出的 144 记录，不改成 2848 的 96Gbps。",
           rows(("结构", "高度", "1U, rack-mounting kit"),
                ("接口", "端口", "48 10/100/1000BASE-T ports, 4 SFP slots (combo)"),
                ("性能", "交换", "Switching capacity 144 Gbps, Forwarding rate 71.4 Mpps"),
                ("性能", "帧", "Jumbo frame support up to 9000 Bytes")),
           "pc2700"),
    series("NET-01798", "PowerConnect 3024", U3024,
           "1U；24 个百兆电口加 2 个千兆口，每个千兆口配一个 GBIC 槽",
           "3024 手册写 24 个 10/100 口、2 个 10/100/1000 口及对应 GBIC 槽，另有 2 个堆叠口，并写明标准 1U。MAC 表最多 8K。没有抄 3048 的 48 口。",
           rows(("结构", "高度", "Standard 1U chassis"),
                ("接口", "端口", "24 10/100BASE-T ports, 2 10/100/1000BASE-T ports, each with a GBIC slot"),
                ("接口", "堆叠", "2 gigabit stacking ports"),
                ("性能", "地址", "Up to 8K-entry MAC address table")),
           "pc3024"),
    series("NET-01799", "PowerConnect 3048", U3048,
           "1U；48 个百兆电口加 2 个千兆口和 2 个 SFP 槽",
           "3048 手册写 48 个 10/100 口、2 个千兆口、2 个 SFP 槽和 2 个堆叠口，并写明标准 1U。堆叠后最多 144 个百兆口留在文本里。没有抄 3024 的 24 口。",
           rows(("结构", "高度", "Standard 1U chassis"),
                ("接口", "端口", "48 10/100BASE-TX ports, 2 10/100/1000BASE-T ports, 2 SFP GBIC slots"),
                ("接口", "堆叠", "2 gigabit stacking ports"),
                ("性能", "地址", "Up to 8K-entry MAC address table")),
           "pc3048"),
    series("NET-01800", "PowerConnect 3324", U3324,
           "24 个百兆电口加 2 个组合口；做堆叠成员时其中一个当堆叠口",
           "硬件说明写 24 个百兆电口和 2 个组合口。堆叠成员段落写其中一个是组合口、另一个是堆叠口，单机时堆叠口可当千兆口。两句都保留，不选成已配置上行数。手册没有写 U。",
           rows(("接口", "端口", "24 FE 10BaseT/100BaseTX RJ45 ports and 2 combo ports"),
                ("接口", "堆叠", "Stack member: one Gigabit combo port and one stacking port; standalone stacking port can be a Gigabit port")),
           "pc3324", None),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN]
    expect = [
        "NET-01760", "NET-01781", "NET-01782", "NET-01783", "NET-01784", "NET-01785", "NET-01786",
        "NET-01787", "NET-01788", "NET-01789", "NET-01790", "NET-01791", "NET-01792", "NET-01793",
        "NET-01798", "NET-01799", "NET-01800",
    ]
    if ids != expect:
        raise RuntimeError(ids)
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "Up to 32" not in text["NET-01760"] or "2 line-rate fixed 40GbE" not in text["NET-01760"] or "1.28 Tbps" not in text["NET-01760"] or "25GbE" in text["NET-01760"] or "6.4" in text["NET-01760"]:
        raise RuntimeError("MXL 抄了 MX9116")
    if "16 (PowerConnect 2016)" not in text["NET-01781"] or "2024" in text["NET-01781"] or "1U" not in text["NET-01781"]:
        raise RuntimeError("2016 抄了 2024")
    if "24 (PowerConnect 2024)" not in text["NET-01782"] or "2016" in text["NET-01782"]:
        raise RuntimeError("2024 抄了 2016")
    if "24 10/100-Mbps plus 1" not in text["NET-01783"] or "8 10/100/1000" in text["NET-01783"]:
        raise RuntimeError("2124 抄了 2508")
    if "16 ports, 10/100-Mbps" not in text["NET-01784"] or "additional" in text["NET-01784"] or "24 ports" in text["NET-01784"]:
        raise RuntimeError("2216 抄了 2324")
    if "24 ports, 10/100-Mbps" not in text["NET-01785"] or "additional" in text["NET-01785"] or "16 ports" in text["NET-01785"]:
        raise RuntimeError("2224 抄了相邻型号")
    if "two additional" not in text["NET-01786"] or "10/100/1000-Mbps" not in text["NET-01786"]:
        raise RuntimeError("2324 缺千兆口")
    if "8 10/100/1000-Mbps" not in text["NET-01787"] or "24 10/100" in text["NET-01787"]:
        raise RuntimeError("2508 抄了 2124")
    if "8 ports (PowerConnect 2608)" not in text["NET-01788"] or "SFP" in text["NET-01788"] or "24 ports" in text["NET-01788"]:
        raise RuntimeError("2608 抄了 2624")
    if "one combination RJ-45/SFP" not in text["NET-01789"] or "8 ports" in text["NET-01789"]:
        raise RuntimeError("2624 抄了 2608")
    if "8 10/100/1000BASE-T" not in text["NET-01790"] or "16.0 Gbps" not in text["NET-01790"] or "144" in text["NET-01790"] or "SFP" in text["NET-01790"]:
        raise RuntimeError("2708 抄了 2748")
    if "16 10/100/1000BASE-T" not in text["NET-01791"] or "32.0 Gbps" not in text["NET-01791"] or "SFP" in text["NET-01791"] or "144" in text["NET-01791"]:
        raise RuntimeError("2716 抄了 2724")
    if "2 SFP" not in text["NET-01792"] or "48.0 Gbps" not in text["NET-01792"] or "144" in text["NET-01792"] or "4 SFP" in text["NET-01792"]:
        raise RuntimeError("2724 抄了 2748")
    if "4 SFP" not in text["NET-01793"] or "144 Gbps" not in text["NET-01793"] or "16.0" in text["NET-01793"]:
        raise RuntimeError("2748 改了印出的交换容量")
    if "24 10/100BASE-T" not in text["NET-01798"] or "GBIC" not in text["NET-01798"] or "48 10/100" in text["NET-01798"]:
        raise RuntimeError("3024 抄了 3048")
    if "48 10/100BASE-TX" not in text["NET-01799"] or "24 10/100BASE-T" in text["NET-01799"]:
        raise RuntimeError("3048 抄了 3024")
    if "24 FE" not in text["NET-01800"] or "2 combo" not in text["NET-01800"] or "48 FE" in text["NET-01800"] or "1U" in text["NET-01800"]:
        raise RuntimeError("3324 口数或高度不对")
    counts = {}
    for row in WRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 1, "系列级参数": 16}:
        raise RuntimeError(counts)
    for row in WRITTEN:
        if len(row["note"]) > 255:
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
    frozen = {}
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for sid in FROZEN:
        device = one(db, sid)
        frozen[sid] = (device.spec_product_id, device.model, device.original_price, device.template_id, device.rack_units, device.spec_summary)
    if not frozen["NET-01763"][0]:
        raise RuntimeError("N2048")
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        relative = pdfs[row["pdf"]]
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
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports or not device.spec_product_id:
            raise RuntimeError(row["standard_id"])
    for sid, before in frozen.items():
        device = one(db, sid)
        if (device.spec_product_id, device.model, device.original_price, device.template_id, device.rack_units, device.spec_summary) != before:
            raise RuntimeError(f"{sid} 被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1368 or detail.cell(1319, 2).value != "NET-01753" or detail.cell(1368, 2).value != "NET-01803" or detail.cell(1318, 2).value != "NET-01752":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 294 or pending.max_row != 145 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    located = {}
    for excel_row in range(1319, 1369):
        located[detail.cell(excel_row, 2).value] = excel_row
    params_before = params.max_row
    field_total = 0
    for row in WRITTEN:
        excel_row = located.get(row["standard_id"])
        if not excel_row or detail.cell(excel_row, 5).value != "仍未找到" or detail.cell(excel_row, 4).value != row["model"]:
            raise SystemExit(f"{row['standard_id']} 原行不对")
        relative = PDFS[row["pdf"]][1]
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row["url"], relative, len(row["fields"]), row["summary"], row["basis"],
            row["confidence"], row["source_kind"], row["source_name"], None,
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        for section, name, value in row["fields"]:
            field_total += 1
            param_row = params.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, cell)
    if detail.max_row != 1368 or detail.cell(1368, 2).value != "NET-01803" or detail.cell(1318, 2).value != "NET-01752":
        raise SystemExit("明细行数变了")
    if detail.cell(located["NET-01760"], 5).value != "完全匹配" or detail.cell(located["NET-01800"], 5).value != "系列级参数":
        raise SystemExit("原行没有改上")
    if detail.cell(located["NET-01800"], 16).value is not None or params.max_row != params_before + field_total:
        raise SystemExit("参数或未命中原因不对")
    if third_ws.max_row != 294 or pending.max_row != 145 or alias.max_row != 31:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "补写 617a54b 中仍未找到的 17 条，改在原明细行：完全匹配 1，系列级参数 16，三方 0，仍未找到 0，待核 0，并入别名 0。2748 的交换容量按规格书印出的 144Gbps 记录。")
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

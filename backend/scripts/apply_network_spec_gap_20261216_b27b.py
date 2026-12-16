"""补 980878f 里 12 条 URL 为空的 Dell S 系列，改在原明细行。

型号列对得上才写库。官方只有 -ON 而后缀对不上的记待核。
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
BATCH = "网络规格补采20261216-b27b"
DELL = "戴尔&易安信/DELL&EMC"
TMP = Path("/tmp/spec50w")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PDFS = {
    "s3100": (TMP / "s3100.pdf", "网络-戴尔/s3100-series.pdf"),
    "s4100": (TMP / "s4100.pdf", "网络-戴尔/s4100-on-series.pdf"),
    "s4820": (TMP / "s4820.pdf", "网络-戴尔/s4820t-spec-sheet.pdf"),
    "s6100": (TMP / "s6100.pdf", "网络-戴尔/s6100-on-spec-sheet.pdf"),
}
U3100 = "https://i.dell.com/sites/csdocuments/Shared-Content_data-Sheets_Documents/en/aa/Dell_Networking_S3100_Series_Spec_Sheet.pdf"
U4100 = "https://si.cdn.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/dell-emc-networking-S4100-series-spec-sheet.pdf"
U4820 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell-Force10-S4820T-SpecSheet.pdf"
U6100 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/dell-networking-s6100-on-specsheet.pdf"
U5200 = "https://www.delltechnologies.com/asset/en-us/products/networking/technical-support/dell_emc_networking-s5200_on_spec_sheet.pdf"
TARGETS = [
    "NET-01828", "NET-01830", "NET-01831", "NET-01835", "NET-01836", "NET-01837",
    "NET-01838", "NET-01841", "NET-01842", "NET-01843", "NET-01844", "NET-01847",
]


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", DELL)
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf, rack=1.0):
    return item(
        standard_id=standard_id, model=model, disposition="系列级参数", url=url,
        source_name="Dell", source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="厂商文档该型号段落。", basis=basis,
        summary=summary, fields=fields,
    )


def exact(standard_id, model, url, summary, basis, fields, pdf, rack=1.0):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url,
        source_name="Dell", source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="厂商规格书点名该型号。", basis=basis,
        summary=summary, fields=fields,
    )


def hold(standard_id, model, url, basis):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis)


def untouched(standard_id, model, basis):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", basis=basis)


WRITTEN = [
    series("NET-01830", "S3124", U3100,
           "1RU；24 个千兆电口加 2 个 SFP+ 和 2 个组合口；交换容量 212Gbps 写在规格文本里",
           "S3100 规格书的 S3124 行是 24 个电口、2 个 SFP+、2 个组合口和一个扩展槽。交换容量 212Gbps 同时写给 S3124、S3124F 和 S3124P。没有抄 S3124P 的 PoE，也没有抄 S3148 的 48 口。",
           rows(("结构", "高度", "Size (1RU)"),
                ("接口", "端口", "S3124: 24x RJ45 10/100/1000Mb ports, 2x SFP+ ports, 2x GbE combo media ports"),
                ("接口", "扩展", "1x hot swap expansion module bay"),
                ("电源", "电源", "1x 200W PSU included"),
                ("性能", "交换", "Switch fabric capacity 212Gbps full duplex, forwarding rate 158Mpps")),
           "s3100"),
    series("NET-01831", "S3148", U3100,
           "1RU；48 个千兆电口加 2 个 SFP+ 和 2 个组合口；交换容量 260Gbps 写在规格文本里",
           "S3148 行是 48 个电口。交换容量 260Gbps 同时写给 S3148 和 S3148P。没有抄 S3148P 的 PoE，也没有抄 S3124 的 212Gbps。",
           rows(("结构", "高度", "Size (1RU)"),
                ("接口", "端口", "S3148: 48x RJ45 10/100/1000Mb ports, 2x SFP+ ports, 2x GbE combo media ports"),
                ("接口", "扩展", "1x hot swap expansion module bay"),
                ("电源", "电源", "1x 200W PSU included"),
                ("性能", "交换", "Switch fabric capacity 260Gbps full duplex, forwarding rate 193Mpps")),
           "s3100"),
    series("NET-01836", "S4128F-ON", U4100,
           "1RU；28 个 SFP+ 加 2 个 QSFP28；交换容量 960Gbps 写在规格文本里",
           "S4100 规格书的 S4128F-ON 列是 28 个 SFP+ 和 2 个 QSFP28。没有抄 S4128T-ON 的电口。最大端口密度不记成已配置口数。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "S4128F-ON: 28x SFP+ and 2x QSFP28"),
                ("性能", "交换", "Switching capacity 960Gbps, throughput 720Mpps")),
           "s4100"),
    exact("NET-01841", "S4820T", U4820,
          "1RU；48 个 1/10G BASE-T 加 4 个 40GbE；1.28Tbps 写在规格文本里",
          "S4820T 规格书写 48 个电口和 4 个 40GbE QSFP+。分支线拆成 10GbE 不算已配置口。没有抄 S4810-ON 的光口。",
          rows(("结构", "高度", "1RU"),
               ("接口", "端口", "48 1/10G BASE-T ports and four 40GbE QSFP+ uplinks"),
               ("性能", "交换", "Switch fabric capacity 1.28 Tbps full-duplex")),
          "s4820"),
    series("NET-01844", "S5248F-ON", U5200,
           "1RU；48 个 25GbE SFP28 加 4 个 100GbE QSFP28 和 2 个 QSFP28-DD；交换容量 2.0Tbps",
           "S5200 规格书的 S5248F-ON 列是 48 个 SFP28、2 个 QSFP28-DD 和 4 个 QSFP28，高度 1RU，交换容量 2.0Tbps。订购行把 QSFP28-DD 写成 200GbE，硬件行写成 100GbE，两句都保留。规格书 PDF 返回 403，只记链接。没有抄 S5232F-ON 的 32 个 100GbE。",
           rows(("结构", "高度", "Form factor 1RU"),
                ("接口", "端口", "48x 25GbE SFP28, 4x 100GbE QSFP28, 2x QSFP28-DD"),
                ("接口", "口径", "ordering line: 2x 200GbE QSFP28-DD; hardware line: 2x 100GbE QSFP28-DD"),
                ("性能", "交换", "Switching capacity 2.0 Tbps, throughput 1.5 Bpps"),
                ("性能", "内存", "CPU memory 16GB")),
           None),
    exact("NET-01847", "S6100-ON", U6100,
          "2RU；端口是几种最多口数里选一种，另有 2 个固定 SFP+；6.4Tbps 写在规格文本里",
          "S6100-ON 规格书写 2RU。32 个 100GbE 等是可选择的最多口数，不记成已配置口。两个固定 SFP+ 单独保留。没有抄 S6010-ON。",
          rows(("结构", "高度", "2RU"),
               ("接口", "端口", "choice of up to 32 ports of 100GbE, 64 of 50GbE, 64 of 40GbE, 128 of 25GbE or 128 of 10GbE"),
               ("接口", "固定", "two fixed SFP+ ports of 10GbE/1GbE/100MbE"),
               ("性能", "交换", "Up to 6.4Tbps of switching I/O bandwidth")),
          "s6100", 2.0),
]

UNWRITTEN = [
    untouched("NET-01828", "S1220", "公开资料里的 S1220 是 S6000 使用的 Intel Atom CPU，不是交换机型号。没有点名 S1220 交换机的规格书，不从 S6000 抄。"),
    hold("NET-01835", "S4112F", U4100, "S4100 规格书的列名是 S4112F-ON。库内没有 -ON，不把 12 个 SFP+ 抄过来。"),
    hold("NET-01837", "S4128T", U4100, "S4100 规格书的列名是 S4128T-ON。库内没有 -ON，不把 28 个电口抄过来。"),
    hold("NET-01838", "S4148T", U4100, "S4100 规格书的列名是 S4148T-ON。库内没有 -ON，不把 48 个电口抄过来。"),
    hold("NET-01842", "S5224F", U5200, "S5200 规格书的列名是 S5224F-ON。库内没有 -ON，不把 24 个 SFP28 抄过来。"),
    hold("NET-01843", "S5232F", U5200, "S5200 规格书的列名是 S5232F-ON。库内没有 -ON，不把 32 个 100GbE 抄过来。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    if sorted(ids) != sorted(TARGETS):
        raise RuntimeError(ids)
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "24x RJ45" not in text["NET-01830"] or "212Gbps" not in text["NET-01830"] or "PoE" in text["NET-01830"] or "48x" in text["NET-01830"]:
        raise RuntimeError("S3124 抄了 P 或 3148")
    if "48x RJ45" not in text["NET-01831"] or "260Gbps" not in text["NET-01831"] or "PoE" in text["NET-01831"] or "24x RJ45" in text["NET-01831"]:
        raise RuntimeError("S3148 抄了 3124")
    if "28x SFP+" not in text["NET-01836"] or "2x QSFP28" not in text["NET-01836"] or "960Gbps" not in text["NET-01836"] or "10GbT" in text["NET-01836"]:
        raise RuntimeError("S4128F-ON 抄了电口")
    if "four 40GbE" not in text["NET-01841"] or "1.28 Tbps" not in text["NET-01841"] or "1RU" not in text["NET-01841"] or " SFP+" in text["NET-01841"]:
        raise RuntimeError("S4820T 抄了光口款")
    if "48x 25GbE SFP28" not in text["NET-01844"] or "2.0 Tbps" not in text["NET-01844"] or "200GbE" not in text["NET-01844"] or "100GbE QSFP28-DD" not in text["NET-01844"] or "32x" in text["NET-01844"]:
        raise RuntimeError("S5248F-ON 抄了 5232 或漏了口径")
    if "2RU" not in text["NET-01847"] or "two fixed SFP+" not in text["NET-01847"] or "6.4Tbps" not in text["NET-01847"] or "48 dual" in text["NET-01847"]:
        raise RuntimeError("S6100 抄了 S4048")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 2, "系列级参数": 4, "待核": 5, "仍未找到": 1}:
        raise RuntimeError(counts)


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
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != DELL or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    kept = one(db, "NET-01845")
    if kept.spec_product_id != 38286 or kept.model != "S6000-ON":
        raise RuntimeError("S6000-ON")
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
    if one(db, "NET-01845").spec_product_id != 38286:
        raise RuntimeError("S6000-ON 被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1418 or detail.cell(1369, 2).value != "NET-01804" or detail.cell(1418, 2).value != "NET-01854" or detail.cell(1368, 2).value != "NET-01803":
        raise SystemExit("明细边界不对")
    if third_ws.max_row != 295 or pending.max_row != 149 or alias.max_row != 31 or detail.cell(440, 5).value != "写法偏差改名":
        raise SystemExit("附表边界不对")
    located = {}
    for excel_row in range(1369, 1419):
        located[detail.cell(excel_row, 2).value] = excel_row
    params_before = params.max_row
    pending_before = pending.max_row
    field_total = pending_added = 0
    for row in WRITTEN + UNWRITTEN:
        excel_row = located.get(row["standard_id"])
        if not excel_row or detail.cell(excel_row, 5).value != "仍未找到" or detail.cell(excel_row, 4).value != row["model"]:
            raise SystemExit(f"{row['standard_id']} 原行不对")
        if row["disposition"] == "仍未找到":
            _put(detail, excel_row, 12, row["basis"])
            _put(detail, excel_row, 16, row["basis"])
            continue
        relative = PDFS[row["pdf"]][1] if row.get("pdf") else None
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], DELL, row["model"], row["disposition"], row["model"], "",
            row.get("url"), relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                field_total += 1
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], DELL, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            pending_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], DELL, row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, pending_row, col, cell)
    if detail.max_row != 1418 or detail.cell(1418, 2).value != "NET-01854" or detail.cell(1368, 2).value != "NET-01803":
        raise SystemExit("明细行数变了")
    if detail.cell(located["NET-01847"], 5).value != "完全匹配" or detail.cell(located["NET-01835"], 5).value != "待核" or detail.cell(located["NET-01828"], 5).value != "仍未找到":
        raise SystemExit("原行没有改上")
    if params.max_row != params_before + field_total or pending.max_row != pending_before + 5 or third_ws.max_row != 295 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "补查 980878f 中 12 条 Dell S 系列，改在原明细行：完全匹配 2，系列级参数 4，三方 0，仍未找到 1，待核 5，并入别名 0。只有 -ON 的列没有写进不带 -ON 的型号。S6100-ON 按规格书改为 2RU。")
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

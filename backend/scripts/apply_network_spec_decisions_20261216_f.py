"""按负责人确认写入 SMC8824/8848、FS5/FS8、GS24、S4108M 和三款 CA PoE。

不改 original_price 和 template_id，也不改 A2500R。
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
PDF_REL = "网络-SMC/smc8824m-smc8848m-datasheet.pdf"
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PILOTS = [
    ROOT / "pilot" / "smc8848m.pdf",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/pilot/smc8848m.pdf"),
]
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格负责人确认20261216-f"
YUMPU = "https://www.yumpu.com/en/document/view/7026466/product-catalog-smc"
TCL_URL = "https://www.manuallib.com/download/named/c3/tcl-communication-equipment-huizhou-s4108m-user-manual.pdf"
CA1200 = "https://totolink.net/networks/ap/ca1200-poe"
CA600 = "https://www.totolink.vn/product/ca600-poe.html"
CA750 = "https://www.totolink.vn/product/ca750-poe.html"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


SHARED_SMC = rows(
    ("接口", "Combo SFP Ports", "4 Combo SFP ports"),
    ("接口", "Stacking Ports", "2 Stacking ports"),
    ("接口", "10G Module Slots", "2 10G Module slots"),
    ("硬件", "Switching Database", "8K MAC address entries"),
    ("硬件", "Dimensions", "44.0 x 41.5 x 4.4 cm (17.4 x 16.4 x 1.8 in.)"),
)
FS_SHARED = rows(("硬件", "Product", "EZ Switch 10/100 Dual-Speed Unmanaged Switch"))


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


TARGETS = {
    "NET-00523": {
        "old": "8824M", "new": "SMC8824M", "alias": "8824M", "disposition": "写法偏差改名",
        "url": "pilot/smc8848m.pdf", "source_name": "SMC", "source_kind": "官网", "confidence": "高",
        "pdf": True, "rack": 1, "method": "官网规格书/系列该列",
        "note": "pilot/smc8848m.pdf 已复制进附件库，原件仍留在 pilot。",
        "basis": "只抄 SMC8824M 的 24 口、128Gbps、95Mpps、5.7Kg 和 66 Watts。4 个 Combo、2 个堆叠口、2 个 10G 槽、8K MAC 和尺寸是两行共用。4.4 cm 按确认记 1U。没有把 24/48 整句同时写入，128Gbps 没有进交换容量列。",
        "summary": "24 口千兆；128Gbps；95Mpps；1U",
        "fields": SHARED_SMC + rows(
            ("接口", "10/100/1000BASE-T Ports", "24"),
            ("性能", "Switching Fabric", "128Gbps; 95Mpps"),
            ("硬件", "Weight", "5.7Kg (12.6lbs)"),
            ("电源", "Power Consumption", "66 Watts"),
        ),
    },
    "NET-00524": {
        "old": "8848M", "new": "SMC8848M", "alias": "8848M", "disposition": "写法偏差改名",
        "url": "pilot/smc8848m.pdf", "source_name": "SMC", "source_kind": "官网", "confidence": "高",
        "pdf": True, "rack": 1, "method": "官网规格书/系列该列",
        "note": "pilot/smc8848m.pdf 已复制进附件库，原件仍留在 pilot。",
        "basis": "只抄 SMC8848M 的 48 口、176Gbps、131Mpps、6.1Kg 和 105 Watts。共用行与 8824 相同。没有抄 24 口和 128Gbps，176Gbps 没有进交换容量列。",
        "summary": "48 口千兆；176Gbps；131Mpps；1U",
        "fields": SHARED_SMC + rows(
            ("接口", "10/100/1000BASE-T Ports", "48"),
            ("性能", "Switching Fabric", "176Gbps; 131Mpps"),
            ("硬件", "Weight", "6.1Kg (13.4lbs)"),
            ("电源", "Power Consumption", "105 Watts"),
        ),
    },
    "NET-00535": {
        "old": "FS5", "new": "FS5", "alias": "", "disposition": "三方",
        "url": YUMPU, "source_name": "Yumpu", "source_kind": "三方", "confidence": "低",
        "pdf": False, "rack": None, "method": "三方页面/型号精确匹配",
        "note": "SMC 产品目录转载于 Yumpu，低置信。",
        "basis": "目录把 FS5/FS8 的交换容量写成 1/1.6Gbits。FS5 只写 1 Gbit。5/8 口和 0.74/1.2 没有拆开，不写。",
        "summary": "三方；1 Gbit",
        "fields": FS_SHARED + rows(("性能", "Switch Fabric", "1 Gbit")),
    },
    "NET-00536": {
        "old": "FS8", "new": "FS8", "alias": "", "disposition": "三方",
        "url": YUMPU, "source_name": "Yumpu", "source_kind": "三方", "confidence": "低",
        "pdf": False, "rack": None, "method": "三方页面/型号精确匹配",
        "note": "SMC 产品目录转载于 Yumpu，低置信。",
        "basis": "目录里 FS8 对应 1.6 Gbit。没有把 1 Gbit 写到这一行。",
        "summary": "三方；1.6 Gbit",
        "fields": FS_SHARED + rows(("性能", "Switch Fabric", "1.6 Gbit")),
    },
    "NET-00537": {
        "old": "GS24", "new": "GS24", "alias": "", "disposition": "三方",
        "url": YUMPU, "source_name": "Yumpu", "source_kind": "三方", "confidence": "低",
        "pdf": False, "rack": None, "method": "三方页面/型号精确匹配",
        "note": "SMC 产品目录转载于 Yumpu，低置信。",
        "basis": "目录把 GS16/GS24 写成 32/48Gbps。GS24 只写 48Gbps，没有写 32Gbps，也没有改 GS16。48Gbps 留在文本里。",
        "summary": "三方；48Gbps",
        "fields": rows(("性能", "Switch Fabric", "48Gbps")),
    },
    "NET-00555": {
        "old": "S4108E", "new": "S4108M", "alias": "S4108E", "disposition": "写法偏差改名",
        "url": TCL_URL, "source_name": "TCL", "source_kind": "官网", "confidence": "高",
        "pdf": False, "rack": None, "method": "官网文档/型号精确匹配",
        "note": "TCL 手册下载失败，只保留链接。库里没有另一条 S4108M。",
        "basis": "按 S4108M 手册写入 8 个百兆口和背板 1.8G。没有抄 S2916F1 的 3.6G 或 S2924F1 的 5.4G。尺寸没有写 U，不改 rack_units。",
        "summary": "8 个百兆口；背板 1.8G",
        "fields": rows(
            ("接口", "端口", "8 个 10/100M RJ-45 端口"),
            ("接口", "Console", "1 个 DB-9 Console 口"),
            ("性能", "背板带宽", "1.8G"),
            ("硬件", "队列缓冲区", "2M"),
            ("硬件", "MAC地址表", "4K"),
            ("硬件", "物理尺寸", "250mm×130mm×39mm（长×宽×高）"),
            ("硬件", "重量", "1.0Kg"),
            ("电源", "输入电压", "180V-260V"),
            ("电源", "频率范围", "50-60Hz"),
            ("电源", "最大电流", "50mA"),
            ("电源", "最大功耗", "4W"),
            ("环境", "温度", "工作温度 -10℃～+65℃；储存温度 -20℃～+90℃"),
            ("环境", "相对湿度", "5%-95%（非凝结）"),
        ),
    },
    "NET-00567": {
        "old": "CA1200", "new": "CA1200-PoE", "alias": "CA1200", "disposition": "写法偏差改名",
        "url": CA1200, "source_name": "TOTOLINK", "source_kind": "官网", "confidence": "高",
        "pdf": False, "rack": None, "method": "官网规格书/型号精确匹配",
        "note": "官网规格页。PDF 没有下载，只保留链接。",
        "basis": "只抄 CA1200-PoE。千兆 PoE 口，5GHz 规格表 866Mbps、简介 867Mbps，2.4GHz 300Mbps。没有抄 CA600 的 600Mbps 或 CA750 的 433Mbps。尺寸没有写 U。",
        "summary": "1 个千兆 PoE；2.4GHz 300Mbps；5GHz 866Mbps",
        "fields": rows(
            ("接口", "Interface", "1 *1000Mbps PoE port (Auto MDI/MDIX)"),
            ("电源", "Power Supply", "IEEE 802.3af/at compliant PoE"),
            ("接口", "Antenna", "4 *Internal Antennas"),
            ("硬件", "Dimensions", "9.6 x 2.2 in. (245 x 55 mm)"),
            ("无线", "Standards", "IEEE 802.11ac; IEEE 802.11a; IEEE 802.11b; IEEE 802.11g; IEEE 802.11n"),
            ("无线", "RF Frequency", "2.4GHz/5GHz"),
            ("无线", "Data Rate", "5GHz: 866Mbps; 2.4GHz: 300Mbps"),
            ("无线", "Feature Rate", "speeds up to 1200Mbps (5GHz 867Mbps + 2.4GHz 300Mbps)"),
            ("无线", "Users", "up to 128 Wi-Fi connections simultaneously"),
            ("无线", "EIRP", "2.4GHz < 20dBm; 5GHz < 20dBm"),
        ),
    },
    "NET-00569": {
        "old": "CA600", "new": "CA600-PoE", "alias": "CA600", "disposition": "写法偏差改名",
        "url": CA600, "source_name": "TOTOLINK", "source_kind": "官网", "confidence": "高",
        "pdf": False, "rack": None, "method": "官网规格书/型号精确匹配",
        "note": "官网越南站规格表。全球站没有这一页。",
        "basis": "只抄 CA600-PoE 的 2.4GHz 规格表：11n 最大 600Mbps，1 个 10/100Mbps PoE 口，4 根内置天线，200 x 35 mm。没有写 5GHz，也没有抄 CA1200 或 CA750。没有写 U。",
        "summary": "2.4GHz；最大 600Mbps；1 个百兆 PoE",
        "fields": rows(
            ("接口", "Cổng kết nối", "1 cổng RJ45 Base-Tx 10/100Mbps (Data/ Power)"),
            ("电源", "Nguồn điện", "PoE chuẩn IEEE 802.3af/at"),
            ("接口", "Ăng-ten", "4 ăng ten ngầm"),
            ("硬件", "Kích thước", "200 x 35 mm"),
            ("无线", "Chuẩn kết nối", "IEEE 802.11 b/g/n"),
            ("无线", "Băng tần", "2.4GHz"),
            ("无线", "Tốc độ", "2.4GHz IEEE 802.11n: Lên đến 600Mbps; 2.4GHz IEEE 802.11g: Lên đến 54Mbps; 2.4GHz IEEE 802.11b: Lên đến 11Mbps"),
            ("无线", "Số thiết bị", "Hỗ trợ 32 thiết bị kết nối đồng thời"),
            ("环境", "Môi trường", "Nhiệt độ hoạt động: 0℃~40℃; Nhiệt độ lưu trữ: -40℃~70℃"),
        ),
    },
    "NET-00570": {
        "old": "CA750", "new": "CA750-PoE", "alias": "CA750", "disposition": "写法偏差改名",
        "url": CA750, "source_name": "TOTOLINK", "source_kind": "官网", "confidence": "高",
        "pdf": False, "rack": None, "method": "官网规格书/型号精确匹配",
        "note": "官网越南站规格表。全球站没有这一页。",
        "basis": "规格表写 2.4GHz 最大 300Mbps、5GHz 最大 433Mbps、4 根内置天线、1 个百兆口。页首把 750Mbps 标在 2.4GHz 并写 2 根天线，与规格表不一致，不采用。没有抄 CA1200 或 CA600。没有写 U。",
        "summary": "2.4GHz 300Mbps；5GHz 433Mbps；1 个百兆 PoE",
        "fields": rows(
            ("接口", "Cổng kết nối", "1 cổng RJ45 Base-Tx 10/100Mbps (Data/ Power)"),
            ("电源", "Nguồn điện", "PoE chuẩn IEEE 802.3af/at"),
            ("接口", "Ăng-ten", "4 ăng ten ngầm"),
            ("硬件", "Kích thước", "200 x 35 mm"),
            ("无线", "Chuẩn kết nối", "IEEE 802.11a; IEEE 802.11b; IEEE 802.11g; IEEE 802.11n; IEEE 802.11ac"),
            ("无线", "Băng tần", "2.4GHz; 5GHz"),
            ("无线", "Tốc độ", "2.4GHz: Lên đến 300Mbps; 5GHz: Lên đến 433Mbps"),
            ("无线", "Số thiết bị", "Hỗ trợ 128 thiết bị kết nối cùng lúc"),
            ("环境", "Môi trường", "Nhiệt độ hoạt động: 0℃~40℃; Nhiệt độ lưu trữ: -40℃~70℃"),
        ),
    },
}


def check_lists() -> None:
    a = blob(TARGETS["NET-00523"]["fields"])
    b = blob(TARGETS["NET-00524"]["fields"])
    if "128Gbps" not in a or "176Gbps" in a or "105 Watts" in a or "24 or 48" in a or "48" == a.split("10/100/1000BASE-T Ports")[-1][:3]:
        raise RuntimeError("8824 抄了 8848")
    if "24\n" not in a.split("10/100/1000BASE-T Ports", 1)[-1][:4] and "\n24\n" not in f"\n{a}\n":
        raise RuntimeError("8824 没有 24 口")
    if "176Gbps" not in b or "128Gbps" in b or "66 Watts" in b or "5.7Kg" in b or "24 or 48" in b:
        raise RuntimeError("8848 抄了 8824")
    if "1.6" in blob(TARGETS["NET-00535"]["fields"]) or blob(TARGETS["NET-00535"]["fields"]).count("1 Gbit") != 1:
        raise RuntimeError("FS5 容量不对")
    if "1.6 Gbit" not in blob(TARGETS["NET-00536"]["fields"]) or "1 Gbit" in blob(TARGETS["NET-00536"]["fields"]):
        raise RuntimeError("FS8 容量不对")
    gs = blob(TARGETS["NET-00537"]["fields"])
    if gs != "48Gbps" or "32" in gs:
        raise RuntimeError("GS24 不只是 48Gbps")
    s4108 = blob(TARGETS["NET-00555"]["fields"])
    if "1.8G" not in s4108 or "3.6" in s4108 or "5.4" in s4108:
        raise RuntimeError("S4108M 抄了相邻型号")
    c12 = blob(TARGETS["NET-00567"]["fields"])
    c6 = blob(TARGETS["NET-00569"]["fields"])
    c7 = blob(TARGETS["NET-00570"]["fields"])
    if "600Mbps" in c12 or "433Mbps" in c12 or "200 x 35" in c12:
        raise RuntimeError("CA1200 抄了另外两列")
    if "5GHz" in c6 or "866" in c6 or "433" in c6 or "1000Mbps" in c6:
        raise RuntimeError("CA600 抄了双频型号")
    if "600Mbps" in c7 or "866" in c7 or "1200" in c7 or "245" in c7 or "750Mbps" in c7:
        raise RuntimeError("CA750 用了简介或别的列")
    for item in TARGETS.values():
        if len(item["note"]) > 255:
            raise RuntimeError(item["new"])


def install_pdf() -> str:
    source = next((path for path in PILOTS if path.is_file()), None)
    if source is None:
        raise RuntimeError("找不到 pilot/smc8848m.pdf")
    data = source.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise RuntimeError("smc8848m.pdf 不是 PDF")
    for root in PDF_ROOTS:
        dest = root / PDF_REL
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        if not dest.read_bytes().startswith(b"%PDF-") or dest.stat().st_size != len(data):
            raise RuntimeError(PDF_REL)
    if not source.is_file():
        raise RuntimeError("原件被移走了")
    return PDF_REL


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


def snap(device: NetworkDevice) -> tuple:
    return (device.model, device.alias or "", device.template_id, device.original_price,
            device.spec_product_id, device.rack_units, device.is_archived)


def apply(db: Session) -> None:
    check_lists()
    relative = install_pdf()
    kept = one(db, "NET-00561")
    if kept.model != "A2500R" or kept.spec_product_id or kept.is_archived:
        raise RuntimeError("A2500R 状态不对")
    frozen = snap(kept)
    prices = {}
    for sid, item in TARGETS.items():
        device = one(db, sid)
        if device.model != item["old"] or device.spec_product_id or device.is_archived or device.alias:
            raise RuntimeError(f"{sid} 不能改")
        if db.query(NetworkDevice).filter(NetworkDevice.model == item["new"], NetworkDevice.standard_id != sid).count():
            raise RuntimeError(f"{item['new']} 已经有另一行")
        prices[sid] = (device.template_id, device.original_price, device.rack_units)
    dump_database()
    for sid, item in TARGETS.items():
        device = one(db, sid)
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=item["new"],
            device_category="网络", collection_result="已提取", field_count=len(item["fields"]),
            site=item["source_name"], page_url=item["url"], collect_date="2026-12-16",
            channel_type=item["source_kind"], channel_note=item["note"], remark=item["basis"],
            pdf_filename=relative if item["pdf"] else None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(item["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.model = item["new"]
        device.alias = item["alias"] or None
        device.spec_product_id = spec.id
        device.spec_match_method = item["method"]
        device.source_level = "A" if item["source_kind"] == "官网" else "C"
        device.source_url = item["url"]
        device.evidence_file = relative if item["pdf"] else None
        device.spec_summary = item["summary"]
        if item["rack"] is not None:
            device.rack_units = item["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for sid, item in TARGETS.items():
        device = one(db, sid)
        template_id, original_price, old_rack = prices[sid]
        expect_rack = item["rack"] if item["rack"] is not None else old_rack
        if device.model != item["new"] or (device.alias or "") != item["alias"] or device.template_id != template_id or device.original_price != original_price or device.rack_units != expect_rack:
            raise RuntimeError(f"{sid} 型号、别名、价格或高度不对")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{sid} 结构化列被写入")
        if item["pdf"] and device.evidence_file != relative:
            raise RuntimeError(f"{sid} 没有挂上 PDF")
    if snap(one(db, "NET-00561")) != frozen:
        raise RuntimeError("A2500R 被改了")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 404 or detail.cell(2, 2).value != "NET-00001" or detail.cell(404, 2).value != "NET-00578" or detail.cell(291, 5).value != "仍未找到":
        raise SystemExit(f"明细边界不对: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 291, 404) for col in range(1, 17)]
    pending = wb["待核"]
    pending_before = pending.max_row
    if pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核首行被改")
    a2500 = [detail.cell(row, 5).value for row in range(2, detail.max_row + 1) if detail.cell(row, 2).value == "NET-00561"]
    if a2500 != ["待核"]:
        raise SystemExit(f"A2500R 不是待核: {a2500}")
    params = wb["参数明细"]
    third = wb["三方来源"]
    third_before = third.max_row
    for sid, item in TARGETS.items():
        excel_row = detail.max_row + 1
        values = [
            "网络", sid, "SMC/SMC" if sid < "NET-00555" else ("TCL/TCL" if sid == "NET-00555" else "TOTOLINK/TOTOLINK"),
            item["old"], item["disposition"], item["new"], item["alias"], item["url"],
            PDF_REL if item["pdf"] else None, len(item["fields"]), item["summary"], item["basis"],
            item["confidence"], item["source_kind"], item["source_name"], None,
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        for section, name, value in item["fields"]:
            excel_row = params.max_row + 1
            for col, cell in enumerate(["网络", sid, values[2], item["new"], item["disposition"], section, name, value], 1):
                _put(params, excel_row, col, cell)
        if item["disposition"] == "三方":
            excel_row = third.max_row + 1
            for col, cell in enumerate(["网络", sid, values[2], item["old"], item["source_name"], item["url"], item["confidence"], item["basis"]], 1):
                _put(third, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 291, 404) for col in range(1, 17)]
    if now != kept or detail.max_row != 413 or detail.cell(405, 2).value != "NET-00523" or detail.cell(413, 2).value != "NET-00570":
        raise SystemExit(f"追加不对: {detail.max_row}")
    if pending.max_row != pending_before or [detail.cell(row, 5).value for row in range(2, 405) if detail.cell(row, 2).value == "NET-00561"] != ["待核"]:
        raise SystemExit("待核行被改")
    if third.max_row != third_before + 3:
        raise SystemExit("三方行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "负责人确认：SMC8824M/SMC8848M 按各自数字写入，4.4 cm 记 1U。FS5 写 1 Gbit，FS8 写 1.6 Gbit，GS24 只写 48Gbps。S4108E 改名为 S4108M。CA1200/CA600/CA750 改为对应 PoE 型号。A2500R 仍待核。模板和原价未改。")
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

"""按负责人确认补写 MINI300、WIFI-ROOM、AFR-R2801 和 AFS-1008。

不改 Vigor 2500，也不改 original_price 和 template_id。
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
PDF_REL = "网络-VONETS/vonets-series-product-manual.pdf"
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
SRC_PDF = Path("/tmp/spec4/vonets.pdf")
MANUAL = "https://gzhls.at/blob/ldb/5/3/1/5/0d0a1ba3f0c9a1ceb59405f1092a4dbbfcc1.pdf"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格负责人确认20261216-g"
VO = "VOENTS/VOENTS"
AEF = "阿尔法/AEF"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


TARGETS = {
    "NET-00611": {
        "model": "MINI300", "brand": VO, "url": MANUAL, "source": "VONETS", "pdf": True,
        "summary": "三方；Class A；DC5V/500mA；300Mbps；2.4G",
        "note": "VONETS 系列手册。库内品牌 VOENTS 不改。低置信。",
        "basis": "手册 Class A 表里 MINI300 自己的一行是 DC5V/500mA、50m--80m、300Mbps、2.4G。没有抄 WIFI-ROOM 的 AC110V，也没有抄双频型号的 5G。",
        "fields": rows(
            ("分类", "Class", "Class A: Professional WiFi Repeater + bridge Series Product"),
            ("电源", "Power Supply Parameters", "DC5V/500mA"),
            ("无线", "Point to point Transmission distance", "50m--80m"),
            ("性能", "Transmission Rate", "300 Mbps"),
            ("无线", "Frequency", "2.4G"),
        ),
    },
    "NET-00612": {
        "model": "WIFI-ROOM", "brand": VO, "url": MANUAL, "source": "VONETS", "pdf": True,
        "summary": "三方；Class B；AC110V/240V；300Mbps；2.4G",
        "note": "VONETS 系列手册。库内品牌 VOENTS 不改。低置信。",
        "basis": "手册 Class B 表里 WIFI-ROOM 自己的一行是 AC110V/240V、50m--80m、300Mbps、2.4G。没有抄 MINI300 的 DC5V，也没有抄 VAR5G 的 5G。",
        "fields": rows(
            ("分类", "Class", "Class B: WiFi Router + Repeater + Bridge Series Product"),
            ("电源", "Power Supply Parameters", "AC110V/240V"),
            ("无线", "Point to point Transmission distance", "50m--80m"),
            ("性能", "Transmission Rate", "300 Mbps"),
            ("无线", "Frequency", "2.4G"),
        ),
    },
    "NET-00623": {
        "model": "AFR-R2801", "brand": AEF, "pdf": False, "source": "MyPrice",
        "url": "https://www.myprice.com.cn/products/params_209437.html",
        "summary": "三方；1 个百兆 WAN；4 个百兆 LAN",
        "note": "经销商规格表，低置信。",
        "basis": "规格表写 1 个 10/100M 广域网口和 4 个 10/100M 局域网口。综述页的 3 个局域网口不采用。",
        "fields": rows(
            ("基本规格", "设备类型", "网吧/企业级路由器"),
            ("基本规格", "处理器", "IXP网络专用处理器"),
            ("接口", "固定的广域网接口", "1个10/100M以太网接口"),
            ("接口", "固定的局域网接口", "4个10/100M以太网接口"),
            ("接口", "控制端口", "无"),
            ("网络", "支持网络协议", "TCP/IP, DHCP, ICMP, NAT, HTTP, DNS"),
            ("网络", "支持的网管协议", "提供基于端口安全、封包过滤等功能管理, 管理员可以利用过滤功能阻止特定内部用户的互联网接入；可以通过互联网进行远程管理和升级"),
            ("软件", "是否内置防火墙", "内置, 具有强大的防火墙功能, 支持IP地址过滤、域名过滤、MAC地址过滤"),
            ("软件", "是否支持VPN", "支持VPN Pass-through、UPnP、DDNS"),
            ("软件", "是否支持Qos", "支持基于IP的QoS设置, 可限制单机带宽"),
            ("电源", "电源电压", "内置电源"),
            ("环境", "工作温度", "0 - 40"),
            ("环境", "工作湿度", "5 ％到 90 ％ RH"),
            ("环境", "存储温度", "-10 - 70"),
            ("环境", "存储湿度", "5 ％到 90 ％ RH"),
        ),
    },
    "NET-00626": {
        "model": "AFS-1008", "brand": AEF, "pdf": False, "source": "泡泡网",
        "url": "https://www.pcpop.com/article/222575.shtml",
        "summary": "三方；1 个百兆 WAN；7 个百兆 LAN",
        "note": "产品介绍，低置信。",
        "basis": "按正文写入 1 个 10/100M 广域网口和 7 个 10/100M 局域网口。不用标题里的“8口”概括。100Mbps 为 148800pps/口，10Mbps 为 14880pps/口。",
        "fields": rows(
            ("接口", "端口", "1个10/100M自适应广域网接口和7个10/100M自适应局域网端口"),
            ("硬件", "交换方式", "存储——转发"),
            ("硬件", "流控", "IEEE802.3x 全双工流控和背压式半双工流控"),
            ("性能", "转发率", "100Mbps 下 148800pps/口；10Mbps 下 14880pps/口"),
            ("硬件", "地址学习", "支持地址学习"),
            ("硬件", "广播风暴", "支持广播风暴过滤"),
        ),
    },
}


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    mini = blob(TARGETS["NET-00611"]["fields"])
    room = blob(TARGETS["NET-00612"]["fields"])
    afr = blob(TARGETS["NET-00623"]["fields"])
    afs = blob(TARGETS["NET-00626"]["fields"])
    if "AC110" in mini or "5G" in mini or "300+450" in mini or "DC5V/500mA" not in mini:
        raise RuntimeError("MINI300 抄错列")
    if "DC5V" in room or "5G" in room or "AC110V/240V" not in room:
        raise RuntimeError("WIFI-ROOM 抄错列")
    if "4个10/100M以太网接口" not in afr or "3个" in afr or "3 x" in afr:
        raise RuntimeError("AFR-R2801 不是 4 个局域网口")
    if "7个10/100M" not in afs or "8口" in afs or "148800pps" not in afs:
        raise RuntimeError("AFS-1008 没有按正文")
    for item in TARGETS.values():
        if len(item["note"]) > 255:
            raise RuntimeError(item["model"])


def install_pdf() -> str:
    data = SRC_PDF.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise RuntimeError("VONETS 手册不是 PDF")
    text = subprocess.check_output(["pdftotext", "-layout", str(SRC_PDF), "-"], text=True, errors="replace")
    if "MINI300" not in text or "WIFI-ROOM" not in text:
        raise RuntimeError("VONETS 手册没有这两个型号")
    for root in PDF_ROOTS:
        dest = root / PDF_REL
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC_PDF, dest)
        if not dest.read_bytes().startswith(b"%PDF-"):
            raise RuntimeError(PDF_REL)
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


def apply(db: Session) -> None:
    check_lists()
    relative = install_pdf()
    kept = one(db, "NET-00609")
    if kept.model != "2500" or kept.spec_product_id or kept.is_archived:
        raise RuntimeError("Vigor 2500 状态不对")
    frozen = (kept.model, kept.spec_product_id, kept.original_price, kept.template_id, kept.rack_units)
    prices = {}
    for sid, item in TARGETS.items():
        device = one(db, sid)
        if device.model != item["model"] or device.manufacturer != item["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{sid} 不能写")
        prices[sid] = (device.template_id, device.original_price, device.rack_units)
    dump_database()
    for sid, item in TARGETS.items():
        device = one(db, sid)
        pdf = relative if item["pdf"] else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(item["fields"]),
            site=item["source"], page_url=item["url"], collect_date="2026-12-16",
            channel_type="三方", channel_note=item["note"], remark=item["basis"], pdf_filename=pdf,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(item["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = "三方页面/型号精确匹配"
        device.source_level = "C"
        device.source_url = item["url"]
        device.evidence_file = pdf
        device.spec_summary = item["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for sid, item in TARGETS.items():
        device = one(db, sid)
        template_id, original_price, rack = prices[sid]
        if device.model != item["model"] or device.manufacturer != item["brand"] or device.template_id != template_id or device.original_price != original_price or device.rack_units != rack:
            raise RuntimeError(f"{sid} 型号、品牌、价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{sid} 结构化列被写入")
    now = one(db, "NET-00609")
    if (now.model, now.spec_product_id, now.original_price, now.template_id, now.rack_units) != frozen:
        raise RuntimeError("Vigor 2500 被改了")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 514 or detail.cell(2, 2).value != "NET-00001" or detail.cell(514, 2).value != "NET-00755":
        raise SystemExit(f"明细边界不对: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 514) for col in range(1, 17)]
    old = {}
    for row in range(2, detail.max_row + 1):
        sid = detail.cell(row, 2).value
        if sid in TARGETS or sid == "NET-00609":
            old.setdefault(sid, []).append(detail.cell(row, 5).value)
    if old.get("NET-00611") != ["待核"] or old.get("NET-00612") != ["待核"] or old.get("NET-00623") != ["待核"] or old.get("NET-00626") != ["待核"] or old.get("NET-00609") != ["待核"]:
        raise SystemExit(f"原来的待核行不对: {old}")
    pending = wb["待核"]
    pending_before = pending.max_row
    third = wb["三方来源"]
    third_before = third.max_row
    params = wb["参数明细"]
    for sid, item in TARGETS.items():
        excel_row = detail.max_row + 1
        values = ["网络", sid, item["brand"], item["model"], "三方", item["model"], "", item["url"],
                  PDF_REL if item["pdf"] else None, len(item["fields"]), item["summary"], item["basis"],
                  "低", "三方", item["source"], None]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        for section, name, value in item["fields"]:
            excel_row = params.max_row + 1
            for col, cell in enumerate(["网络", sid, item["brand"], item["model"], "三方", section, name, value], 1):
                _put(params, excel_row, col, cell)
        excel_row = third.max_row + 1
        for col, cell in enumerate(["网络", sid, item["brand"], item["model"], item["source"], item["url"], "低", item["basis"]], 1):
            _put(third, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 514) for col in range(1, 17)]
    if now != kept or detail.max_row != 518 or detail.cell(515, 2).value != "NET-00611" or detail.cell(518, 2).value != "NET-00626":
        raise SystemExit(f"追加不对: {detail.max_row}")
    still = {}
    for row in range(2, 515):
        sid = detail.cell(row, 2).value
        if sid in TARGETS or sid == "NET-00609":
            still.setdefault(sid, []).append(detail.cell(row, 5).value)
    if still != old:
        raise SystemExit("原来的待核行被改")
    if pending.max_row != pending_before or third.max_row != third_before + 4 or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核或三方表不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "负责人确认：MINI300 和 WIFI-ROOM 按 VONETS 手册各自的行写入，品牌仍是 VOENTS。AFR-R2801 按规格表写 4 个局域网口。AFS-1008 按正文写 1 个广域网口和 7 个局域网口。Vigor 2500 仍待核。模板和原价未改。")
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

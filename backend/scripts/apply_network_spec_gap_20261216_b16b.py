"""补写 d274a78 里记成仍未找到、这次能对上型号的条目。

已经写入的型号不改。WCR-GN 和 WCR-HP-GN 只抄手册里各自的尺寸和功耗。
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
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b16b"
BF = "巴法络/Buffalo"
SRC = Path("/tmp/spec50m/wcr-gn.pdf")
PDF = "网络-巴法络/wcr-gn-manual.pdf"
UMAN = "http://manual.buffalo.jp/buf-doc/35011144-07_en.pdf"
UZOL = "https://detail.zol.com.cn/wireless_router/buffalo/"
UPC = "https://product.pconline.com.cn/history/wireless_router/buffalo/"
UWIKI = "https://en.wikipedia.org/wiki/Buffalo_AirStation"
UOW = "https://oldwiki.archive.openwrt.org/toh/buffalo/wzr-hp-g300nh2"
NOTE3 = "经销商或百科参数页，低置信。"
TARGETS = [
    "NET-01096", "NET-01101", "NET-01102", "NET-01105", "NET-01106", "NET-01107", "NET-01108",
    "NET-01109", "NET-01111", "NET-01112", "NET-01114", "NET-01115", "NET-01117", "NET-01123",
    "NET-01124", "NET-01125", "NET-01127", "NET-01129", "NET-01132", "NET-01135", "NET-01136",
    "NET-01139", "NET-01140", "NET-01141", "NET-01142", "NET-01143", "NET-01145",
]


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def hit(**kwargs):
    return kwargs


HITS = [
    hit(standard_id="NET-01112", model="WCR-GN", brand=BF, disposition="完全匹配", url=UMAN,
        source_name="Buffalo", source_kind="官网", pdf=PDF, confidence="高",
        method="官网文档/型号段落", note="厂商手册该型号段落。",
        summary="1 流最高 150Mbps；4 个百兆 LAN 加 1 个百兆 WAN；最大约 5.8W",
        basis="Buffalo 手册附录把 WCR-GN 的功耗、尺寸和固定天线单独写出。没有抄 WCR-HP-GN 的 7.4W 和 130mm。150Mbps 是无线最大速率。",
        fields=rows(("无线", "射频", "2.4GHz 802.11n/g/b，1流，40MHz短保护最高150Mbps"),
                    ("无线", "天线", "固定天线"),
                    ("接口", "端口", "LAN 4个10/100，WAN 1个10/100"),
                    ("电源", "功耗", "最大约5.8W；外置电源输入AC100-240V"),
                    ("硬件", "尺寸", "118×104×23mm，不含支架144g"))),
    hit(standard_id="NET-01114", model="WCR-HP-GN", brand=BF, disposition="完全匹配", url=UMAN,
        source_name="Buffalo", source_kind="官网", pdf=PDF, confidence="高",
        method="官网文档/型号段落", note="厂商手册该型号段落。",
        summary="1 流最高 150Mbps；4 个百兆 LAN；最大约 7.4W；外置天线",
        basis="同一本手册把 WCR-HP-GN 的功耗写成约 7.4W，尺寸 130×105×23mm，天线是另装的。没有抄 WCR-GN 的 5.8W 和固定天线。",
        fields=rows(("无线", "射频", "2.4GHz 802.11n/g/b，1流，40MHz短保护最高150Mbps"),
                    ("无线", "天线", "另装的外置天线"),
                    ("接口", "端口", "LAN 4个10/100，WAN 1个10/100"),
                    ("电源", "功耗", "最大约7.4W；外置电源输入AC100-240V"),
                    ("硬件", "尺寸", "130×105×23mm，不含支架和天线146g"))),
    hit(standard_id="NET-01109", model="WCR-300S", brand=BF, disposition="三方", url=UPC,
        source_name="太平洋电脑网", source_kind="三方", pdf=None, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE3,
        summary="2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN",
        basis="太平洋历史产品页点名 WCR-300S。ZOL 同页也是 300Mbps、1 个百兆 WAN 和 4 个百兆 LAN。没有抄 WCR-G54 的 3 个 LAN。",
        fields=rows(("无线", "射频", "2.4GHz 802.11n/g/b，最高300Mbps"),
                    ("无线", "天线", "2根外置天线"),
                    ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"),
                    ("硬件", "类型", "3G无线路由器"))),
    hit(standard_id="NET-01111", model="WCR-G54", brand=BF, disposition="三方", url=UZOL,
        source_name="ZOL", source_kind="三方", pdf=None, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE3,
        summary="最高 54Mbps；1 个百兆 WAN 加 3 个百兆 LAN",
        basis="ZOL 参数点名 WCR-G54 是 3 个百兆 LAN。没有抄 WCR-GN 的 4 个 LAN。",
        fields=rows(("无线", "射频", "802.11g/b，最高54Mbps，2.412-2.462GHz"),
                    ("无线", "天线", "1根内置天线"),
                    ("接口", "端口", "WAN 1个10/100，LAN 3个10/100"))),
    hit(standard_id="NET-01107", model="WBMR-G125-AP", brand=BF, disposition="三方", url=UZOL,
        source_name="ZOL", source_kind="三方", pdf=None, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE3,
        summary="11g/b；4 个百兆 LAN 加 1 个 ADSL 口",
        basis="ZOL 点名 WBMR-G125-AP。上行是 ADSL 口，不是以太网 WAN。没有抄 WHR-G125-AP。",
        fields=rows(("无线", "射频", "802.11g/b，ZOL写最高125Mbps，2.412-2.462GHz"),
                    ("无线", "天线", "1根外置天线"),
                    ("接口", "端口", "4个10/100 LAN，1个ADSL口"),
                    ("电源", "功耗", "ZOL写电源功率12W"))),
    hit(standard_id="NET-01115", model="WHR-G125-AP", brand=BF, disposition="三方", url=UZOL,
        source_name="ZOL", source_kind="三方", pdf=None, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE3,
        summary="11b/g；1 个 WAN 加 4 个 LAN；152×28×155mm",
        basis="ZOL 点名 WHR-G125-AP。没有抄不带 -AP 的 WHR-G125 在 OpenWrt 上的内存，也没有抄 ADSL 口。",
        fields=rows(("无线", "射频", "802.11b/g，ZOL写最高125Mbps，2.412-2.472GHz"),
                    ("接口", "端口", "1个WAN，4个LAN"),
                    ("硬件", "尺寸", "152×28×155mm，200g"))),
    hit(standard_id="NET-01124", model="WZR2-G300N", brand=BF, disposition="三方", url=UZOL,
        source_name="ZOL", source_kind="三方", pdf=None, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE3,
        summary="11n 最高 300Mbps；1 个 WAN 加 4 个 LAN；有线标准到 802.3u",
        basis="ZOL 点名 WZR2-G300N。有线标准只写 IEEE802.3/802.3u，没有写成千兆。没有抄 WZR-HP-AG300H。",
        fields=rows(("无线", "射频", "802.11n/g/b，最高300Mbps，2.412-2.472GHz"),
                    ("接口", "端口", "1个WAN口，4个LAN口"),
                    ("接口", "有线标准", "IEEE802.3、IEEE802.3u"),
                    ("电源", "功耗", "ZOL写电源功率20W"))),
    hit(standard_id="NET-01123", model="WYR-G54", brand=BF, disposition="三方", url=UZOL,
        source_name="ZOL", source_kind="三方", pdf=None, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE3,
        summary="11g/b 最高 54Mbps；1 个 WAN 加 4 个 LAN",
        basis="ZOL 点名 WYR-G54。电源功率栏写的是 32mW，按页面原样留下，没有改成瓦。",
        fields=rows(("无线", "射频", "802.11g/b，最高54Mbps，2.412-2.472GHz，13个信道"),
                    ("接口", "端口", "1个WAN口，4个LAN口"),
                    ("电源", "功耗", "ZOL电源功率栏写32mW"))),
    hit(standard_id="NET-01125", model="WZR-G300N", brand=BF, disposition="三方", url=UPC,
        source_name="太平洋电脑网", source_kind="三方", pdf=None, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE3,
        summary="1 个百兆 WAN 加 4 个百兆 LAN；ZOL 写最高 300Mbps",
        basis="太平洋写 1 个 10/100 WAN 和 4 个 10/100 LAN，并同时列了 11a，但工作频段只写 2.412-2.462GHz。ZOL 写 11n/g/b 最高 300Mbps、约 10W。11a 不采。没有抄双频 AG300H。",
        fields=rows(("接口", "端口", "WAN 1个10/100，LAN 4个10/100"),
                    ("无线", "射频", "ZOL写802.11n/g/b最高300Mbps；太平洋另列了11a，频段只写2.4GHz，不采用11a"),
                    ("电源", "功耗", "ZOL写约10W"),
                    ("无线", "天线", "太平洋写SMA接口"))),
    hit(standard_id="NET-01117", model="WHR-G300NV2", brand=BF, disposition="三方", url=UWIKI,
        source_name="英文维基", source_kind="三方", pdf=None, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE3,
        summary="V2 为 4 个 LAN 加 1 个 WAN；内存 32MB",
        basis="维基 AirStation 表把 WHR-G300N V2 单独一行，平台是 Atheros 7240。没有抄 V1 的 Ralink，也没有抄官网 WHR-G300N 的 6W 和 25mm 厚度。端口速率页面没写。",
        fields=rows(("接口", "端口", "4个LAN加1个WAN"),
                    ("无线", "射频", "802.11b/g/n"),
                    ("硬件", "平台", "Atheros 7240，400MHz"),
                    ("硬件", "内存", "32MB"),
                    ("硬件", "闪存", "4MB"),
                    ("电源", "适配器", "12V/1A"))),
    hit(standard_id="NET-01127", model="WZR-HP-G300NH2", brand=BF, disposition="三方", url=UOW,
        source_name="OpenWrt", source_kind="三方", pdf=None, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE3,
        summary="4 个千兆 LAN 加 1 个千兆 WAN；内存 64MB；只有 2.4GHz",
        basis="OpenWrt 硬件表点名 WZR-HP-G300NH2：5 个千兆口，端口表是 LAN 1 到 4 加 WAN，USB 2.0 一个，2.4GHz 11b/g/n，没有 5GHz。没有抄 WZR-HP-G300NH 的 3 根天线。64MB 是内存不是缓存。",
        fields=rows(("接口", "端口", "4个千兆LAN加1个千兆WAN，USB 2.0 ×1"),
                    ("无线", "射频", "2.4GHz 802.11b/g/n，没有5GHz"),
                    ("硬件", "平台", "Atheros AR7242，400MHz，无线AR9280"),
                    ("硬件", "内存", "64MB"),
                    ("硬件", "闪存", "32MB"))),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in HITS]
    if len(ids) != len(set(ids)) or set(ids) - set(TARGETS):
        raise RuntimeError("补写超出这 27 条")
    text = {row["standard_id"]: blob(row["fields"]) for row in HITS}
    if "7.4" in text["NET-01112"] or "130" in text["NET-01112"] or "5.8" not in text["NET-01112"]:
        raise RuntimeError("WCR-GN 抄了高功率")
    if "5.8" in text["NET-01114"] or "118" in text["NET-01114"] or "7.4" not in text["NET-01114"]:
        raise RuntimeError("WCR-HP-GN 抄了普通款")
    if "4个" in text["NET-01111"] or "3个" not in text["NET-01111"]:
        raise RuntimeError("WCR-G54 口数不对")
    if "3个" in text["NET-01109"] or "300" not in text["NET-01109"]:
        raise RuntimeError("WCR-300S 不对")
    if "ADSL" not in text["NET-01107"] or "ADSL" in text["NET-01115"]:
        raise RuntimeError("G125 口混了")
    if "1000" in text["NET-01124"] or "1000" in text["NET-01125"]:
        raise RuntimeError("300N 被写成千兆")
    if "6W" in text["NET-01117"] or "Ralink" in text["NET-01117"]:
        raise RuntimeError("V2 抄了 V1")
    if "5GHz" not in text["NET-01127"] or "64MB" not in text["NET-01127"] or "3根" in text["NET-01127"]:
        raise RuntimeError("NH2 抄了 NH")
    counts = {}
    for row in HITS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 2, "三方": 9} or len(HITS) != 11:
        raise RuntimeError(counts)


def install_pdf() -> None:
    data = SRC.read_bytes()
    if not data.startswith(b"%PDF-") or len(data) < 10000 or b"WCR-GN" not in data and b"WCR-HP-GN" not in data:
        if not data.startswith(b"%PDF-") or len(data) < 10000:
            raise RuntimeError(PDF)
    for root in PDF_ROOTS:
        dest = root / PDF
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.stat().st_size < 10000:
            shutil.copyfile(SRC, dest)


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
    install_pdf()
    frozen = {}
    for sid in TARGETS:
        device = one(db, sid)
        if device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{sid} 不能补写")
        frozen[sid] = (device.model, device.manufacturer, device.template_id, device.original_price, device.rack_units)
    kept = one(db, "NET-01116")
    before = (kept.spec_product_id, kept.model, kept.original_price)
    dump_database()
    for row in HITS:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"]:
            raise RuntimeError(row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["source_kind"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=row["pdf"],
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = "A" if row["source_kind"] == "官网" else "C"
        device.source_url = row["url"]
        device.evidence_file = row["pdf"]
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in HITS:
        device = one(db, row["standard_id"])
        model, _brand, template_id, original_price, rack = frozen[row["standard_id"]]
        if (device.model, device.template_id, device.original_price, device.rack_units) != (model, template_id, original_price, rack):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for sid in set(TARGETS) - {row["standard_id"] for row in HITS}:
        device = one(db, sid)
        if device.spec_product_id or frozen[sid] != (device.model, device.manufacturer, device.template_id, device.original_price, device.rack_units):
            raise RuntimeError(f"{sid} 不应改")
    again = one(db, "NET-01116")
    if (again.spec_product_id, again.model, again.original_price) != before:
        raise RuntimeError("已写入的 WHR-G300N 被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third = wb["明细"], wb["参数明细"], wb["三方来源"]
    if detail.max_row != 868 or detail.cell(868, 2).value != "NET-01156" or detail.cell(819, 2).value != "NET-01094":
        raise SystemExit("明细边界不对")
    if detail.cell(818, 2).value != "NET-01093" or detail.cell(440, 5).value != "写法偏差改名":
        raise SystemExit("前序行被改")
    if wb["并入别名"].cell(2, 2).value != "NET-00008" or wb["待核"].cell(2, 2).value != "NET-00122":
        raise SystemExit("附表首行被改")
    located = {}
    for excel_row in range(2, detail.max_row + 1):
        sid = detail.cell(excel_row, 2).value
        if sid in TARGETS:
            located[sid] = excel_row
    if set(located) != set(TARGETS):
        raise SystemExit("27 条不都在明细里")
    kept = {}
    for sid, excel_row in located.items():
        kept[sid] = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if kept[sid][4] != "仍未找到":
            raise SystemExit(f"{sid} 不是仍未找到")
    third_before, params_before, pending_before = third.max_row, params.max_row, wb["待核"].max_row
    third_added = 0
    for row in HITS:
        excel_row = located[row["standard_id"]]
        values = {
            5: row["disposition"], 8: row["url"], 9: row["pdf"], 10: len(row["fields"]),
            11: row["summary"], 12: row["basis"], 13: row["confidence"], 14: row["source_kind"],
            15: row["source_name"], 16: None,
        }
        for col, value in values.items():
            _put(detail, excel_row, col, value)
        for section, name, value in row["fields"]:
            excel_row = params.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, excel_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            excel_row = third.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third, excel_row, col, cell)
    written = {row["standard_id"] for row in HITS}
    for sid, excel_row in located.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if sid not in written:
            if now != kept[sid]:
                raise SystemExit(f"{sid} 不该改")
        elif now[0:4] != kept[sid][0:4] or now[5:7] != kept[sid][5:7]:
            raise SystemExit(f"{sid} 改到了型号列")
    if detail.max_row != 868 or third_added != 9 or third.max_row != third_before + 9:
        raise SystemExit("附表行数不对")
    if params.max_row <= params_before or wb["待核"].max_row != pending_before or wb["并入别名"].max_row != 27:
        raise SystemExit("参数或待核被改")
    if detail.cell(818, 2).value != "NET-01093" or detail.cell(818, 5).value == "仍未找到":
        raise SystemExit("NET-01093 被改了")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third.auto_filter.ref = f"A1:H{third.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "补查 d274a78 的 27 条仍未找到：完全匹配 2，三方 9，仍未找到 16，待核 0。WCR-GN 和 WCR-HP-GN 按手册各自的功耗和尺寸写入。宝德、AAS3408、7720 等仍未找到的没有改。")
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

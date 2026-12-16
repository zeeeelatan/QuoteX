"""按中关村参数页写入 NET-00561 A2500R。型号、原价和模板不改。"""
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
URL = "https://detail.zol.com.cn/1216/1215012/param.shtml"
FIELDS = [
    ("基本参数", "产品类型", "智能无线路由器，家用无线路由器"),
    ("基本参数", "网络标准", "IEEE 802.11a，IEEE 802.11b，IEEE 802.11g，IEEE 802.11n，IEEE 802.11ac"),
    ("性能", "最高传输速率", "1167Mbps"),
    ("性能", "2.4GHz传输速率", "300Mbps"),
    ("性能", "5GHz传输速率", "867Mbps"),
    ("无线", "频率范围", "双频（2.4GHz，5.8GHz）"),
    ("无线", "调制方式", "OFDM，CCK，BPSK，QPSK"),
    ("无线", "灵敏度", "11b：-85dBm 11a/g：-72dBm 11n：HT20 -68dBm，HT40 -65dBm 11ac：VHT80 -55dBm"),
    ("接口", "网络接口", "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口"),
    ("接口", "天线类型", "外置全向天线"),
    ("接口", "天线数量", "4根（2根2.4G，2根5G）"),
    ("接口", "天线增益", "5dBi"),
    ("软件", "VPN支持", "支持"),
    ("软件", "Qos支持", "支持"),
    ("软件", "WPS功能", "支持WPS一键加密功能"),
    ("软件", "WDS功能", "支持WDS无线桥接"),
    ("软件", "防火墙功能", "内置防火墙"),
    ("软件", "无线安全", "64/128位WEP有线等效加密，WPA/WPA2高级安全加，无线客户MAC地址认证"),
    ("软件", "网络管理", "保存/恢复配置文件 路由器软件升级 日志记录"),
    ("电源", "电源电压", "DC 12V，1A"),
    ("环境", "环境标准", "工作温度：0-40℃ 工作湿度：10%-90%（无冷凝） 存储温度：-40-70℃ 存储湿度：5%-95%（无冷凝）"),
    ("硬件", "其它性能", "芯片：RTL8197D；Flash：4MB；上网时间控制，多SSID；RAM：64MB；按键：DC JACK*1 Reset/WPS复用button*1；上网方式：静态IP，动态IP（自动从ISP获取），PPPOE"),
    ("其它", "包装清单", "路由器 x1；电源适配器 x1；安装指南 x1；保修/用户支持信息卡 x1"),
    ("其它", "质保时间", "1年"),
]
BASIS = "中关村参数页。1167Mbps 只作为本页最高传输速率，没有混入另一页的 802.11ax。RAM 64MB 留在文本里，不是 cache。没有写价格，也没有写客服电话。页面没有写 U，不改 rack_units。"


def check_fields() -> None:
    text = "\n".join(value for _, _, value in FIELDS)
    if "802.11ax" in text or "纠错" in text or "客服" in text or "1167Mbps" not in text:
        raise RuntimeError("字段不对")
    if sum(1 for _, name, _ in FIELDS if name == "最高传输速率") != 1:
        raise RuntimeError("最高速率重复")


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


def apply(db: Session) -> None:
    check_fields()
    device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00561").one()
    if device.model != "A2500R" or device.spec_product_id or device.is_archived or device.template_id != "T-RTR-SOHO" or device.original_price != 230:
        raise RuntimeError("A2500R 状态不对")
    price, template, rack = device.original_price, device.template_id, device.rack_units
    dump_database()
    spec = DeviceSpecProduct(
        batch="网络规格补采20261216-A2500R", manufacturer=device.manufacturer, series=device.series,
        model=device.model, device_category="网络", collection_result="已提取", field_count=len(FIELDS),
        site="中关村在线", page_url=URL, collect_date="2026-12-16", channel_type="三方",
        channel_note="参数站，低置信。没有采用另一页的 802.11ax。", remark=BASIS, pdf_filename=None,
    )
    db.add(spec)
    db.flush()
    for index, (section, name, value) in enumerate(FIELDS):
        db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
    device.spec_product_id = spec.id
    device.spec_match_method = "三方页面/型号精确匹配"
    device.source_level = "C"
    device.source_url = URL
    device.evidence_file = None
    device.spec_summary = "三方；最高 1167Mbps；1 个千兆 WAN；4 个千兆 LAN"
    device.switching_cap_gbps = None
    device.downlink_ports = None
    device.uplink_ports = None
    db.flush()
    if device.model != "A2500R" or device.original_price != price or device.template_id != template or device.rack_units != rack:
        raise RuntimeError("型号、价格、模板或高度被改")
    if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
        raise RuntimeError("结构化列被写入")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 413 or detail.cell(2, 2).value != "NET-00001" or detail.cell(413, 2).value != "NET-00570" or detail.cell(404, 2).value != "NET-00578":
        raise SystemExit(f"明细边界不对: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 404, 413) for col in range(1, 17)]
    old = [detail.cell(row, 5).value for row in range(2, detail.max_row + 1) if detail.cell(row, 2).value == "NET-00561"]
    if old != ["待核"]:
        raise SystemExit(f"原待核行不对: {old}")
    pending = wb["待核"]
    pending_before = pending.max_row
    third = wb["三方来源"]
    third_before = third.max_row
    params = wb["参数明细"]
    excel_row = detail.max_row + 1
    values = ["网络", "NET-00561", "TOTOLINK/TOTOLINK", "A2500R", "三方", "A2500R", "", URL, None,
              len(FIELDS), "三方；最高 1167Mbps；1 个千兆 WAN；4 个千兆 LAN", BASIS, "低", "三方", "中关村在线", None]
    for col, value in enumerate(values, 1):
        _put(detail, excel_row, col, value)
    for section, name, value in FIELDS:
        excel_row = params.max_row + 1
        for col, cell in enumerate(["网络", "NET-00561", "TOTOLINK/TOTOLINK", "A2500R", "三方", section, name, value], 1):
            _put(params, excel_row, col, cell)
    excel_row = third.max_row + 1
    for col, cell in enumerate(["网络", "NET-00561", "TOTOLINK/TOTOLINK", "A2500R", "中关村在线", URL, "低", BASIS], 1):
        _put(third, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 404, 413) for col in range(1, 17)]
    if now != kept or detail.max_row != 414 or detail.cell(414, 2).value != "NET-00561" or detail.cell(414, 5).value != "三方":
        raise SystemExit("追加不对")
    if [detail.cell(row, 5).value for row in range(2, 414) if detail.cell(row, 2).value == "NET-00561"] != ["待核"]:
        raise SystemExit("原来的待核行被改")
    if pending.max_row != pending_before or third.max_row != third_before + 1 or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核或三方表不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00561 A2500R 按中关村参数页写入，三方、低置信。型号未改。1167Mbps 是本页最高传输速率，没有混入 802.11ax。RAM 64MB 不是 cache。模板和原价未改。")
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

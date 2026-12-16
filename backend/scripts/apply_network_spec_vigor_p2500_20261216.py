"""按负责人核对的官网规格页，把 NET-00609 从 2500 改记为 VigorSwitch P2500。

不访问官网。无规格书，只保留链接。不改原价和模板。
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
BATCH = "网络规格负责人确认20261216-h"
SID = "NET-00609"
URL = "https://www.draytek.com/products/vigorswitch-p2500/#nav-Specs"
OLD = "2500"
NEW = "VigorSwitch P2500"
NOTE = "负责人核对的官网规格页，无独立规格书。"
BASIS = "负责人确认库内 2500 就是 VigorSwitch P2500。交换容量 100Gbps 写入交换容量列。上下行没有拆开，不写。12 Mbit 是包缓存，留在规格文本里。机架高度保持原来的 1U。"
SUMMARY = "44 个千兆口、4 个 Combo、2 个 SFP；交换容量 100Gbps；PoE 预算 405W"

FIELDS = [
    ("Interface", "LAN Port", "44x 10/100/1000Base-T, RJ-45; 4x Combo 10/100/1000Base-T / SFP; 2x 100/1000Mbps Fiber SFP"),
    ("Interface", "Console Port", "1x Gigabit Ethernet"),
    ("Interface", "Slide Switch", "1 (Port/PoE LED)"),
    ("Interface", "Factory Reset Button", "1"),
    ("PoE", "PoE Capable Ports", "44"),
    ("PoE", "PoE Standards", "PoE/PoE+(802.3af/802.3at), Type mode A"),
    ("PoE", "PoE Power Budget", "405 watts"),
    ("PoE", "Power Limit", "支持"),
    ("PoE", "Scheduled On/Off", "支持"),
    ("PoE", "Power Cycle on Port", "Manual, Ping Watchdog"),
    ("Capacity", "Buffer Size", "12 Mbit"),
    ("Capacity", "Switching Capacity", "100 Gbps"),
    ("Capacity", "Forwarding Rate", "74.4 Mpps (64 bytes)"),
    ("Capacity", "MAC Address Table", "16k"),
    ("Capacity", "Jumbo Frame", "Up to 12KB"),
    ("Networking Standards", "IP Version", "IPv4, IPv6"),
    ("Networking Standards", "Ethernet Standards", "802.3af PoE, 802.3at PoE+, 802.3 10Base-T, 802.3u 100Base-T, 802.3ab 1000Base-T, 802.1q Tag-based VLAN, 802.3x Flow Control, 802.3 Auto-Negotiation, 802.1p Class of Service, 802.1d STP, 802.1w RSTP, 802.1s MSTP, 802.3ad LACP, 802.1x Port Access Control, 802.1AB LLDP, 802.3az EEE"),
    ("VLAN", "Max.Number of VLAN", "256"),
    ("VLAN", "VLAN Type", "802.1q Tag-based, MAC-based, 802.1v Protocol-Based, Management VLAN, Voice VLAN, Surveillance VLAN"),
    ("VLAN", "Port Isolation (Protected Port)", "支持"),
    ("VLAN", "GVRP", "支持"),
    ("VLAN", "Q-in-Q", "Basic"),
    ("ONVIF Surveillance", "Discovery", "支持"),
    ("ONVIF Surveillance", "Surveillance Topology", "支持"),
    ("ONVIF Surveillance", "Real-Time Video Streaming", "支持"),
    ("ONVIF Surveillance", "ONVIF Device Maintenance", "Device Info, Reset Factory Default, Time Settings, Reboot"),
    ("QoS", "Number of QoS Queues", "8"),
    ("QoS", "Queue Scheduling", "SPQ, WRR"),
    ("QoS", "CoS (Class of Service)", "802.1p CoS, DSCP, CoS-DSCP, IP Precedence"),
    ("QoS", "Rate Limit & Shaping", "支持"),
    ("Security", "Access Control List", "MAC, IPv4, IPv6"),
    ("Security", "Storm Control", "Broadcast, Unknown Multicast, Unknown Unicast"),
    ("Security", "DoS Defense", "支持"),
    ("Security", "802.1x Port Access Control", "支持"),
    ("Security", "IP Source Guard", "支持"),
    ("Security", "IP Conflict Detection", "支持"),
    ("Security", "IP Conflict Prevention", "支持"),
    ("Security", "Loop Protection", "支持"),
    ("Security", "Dynamic ARP Inspection", "支持"),
    ("Security", "DHCP Snooping with Option 82", "支持"),
    ("Link Aggregation", "Max. Number of Group", "16"),
    ("Link Aggregation", "Max. Number of Member in Each Group", "8"),
    ("Link Aggregation", "Type", "Static, LACP"),
    ("Link Aggregation", "Traffic Load Balancing", "MAC Address, IP/MAC Address"),
    ("Multicast", "IGMP Snooping", "v2, v3 (BISS)"),
    ("Multicast", "IGMP Querier", "v2, v3 (BISS)"),
    ("Multicast", "MLD Snooping", "v1, v2"),
    ("Multicast", "Max. Number of Multicast Group", "256"),
    ("Multicast", "Group Throttling", "支持"),
    ("Multicast", "Group Filtering", "支持"),
    ("Multicast", "MVR (Multicast VLAN Registration)", "支持"),
    ("Management", "Web Interface", "HTTP, HTTPS"),
    ("Management", "Command Line Interface", "Telnet, SSH"),
    ("Management", "OpenVPN Client", "Certificate-based authentication"),
    ("Management", "User Authentication", "Local Database, RADIUS, TACACS+"),
    ("Management", "SNMP", "v1, v2c, v3"),
    ("Management", "RMON Group", "1, 2, 3, 9"),
    ("Management", "LLDP", "LLDP-MED, Media Endpoint Discovery Extension"),
    ("Management", "Mail Alert", "Port Status, Port Speed, System Restart, IP Conflict"),
    ("Management", "Syslog", "支持"),
    ("Management", "2-Level Admin Privilege", "支持"),
    ("Management", "Multiple Admin Accounts", "支持"),
    ("Management", "Managed by VigorRouter SWM", "支持"),
    ("Management", "Managed by VigorConnect", "支持"),
    ("Management", "Managed by VigorACS 2", "支持"),
    ("Management", "Config File Export/Import", "支持"),
    ("Management", "Dual Image", "支持"),
    ("Management", "SNTP (Simple Network Time Protocol)", "支持"),
    ("Management", "Diagnostics Tools", "Port Mirroring, Ping, Cable Test, Fan Test"),
    ("Physical", "19-inch Rack Mountable", "Mounting Kit Included"),
    ("Physical", "Max. Power Consumption", "480 watts"),
    ("Physical", "Dimension (mm)", "440 x 330 x 44.5"),
    ("Physical", "Weight", "5.31 kg (11.7 lb)"),
    ("Physical", "Ventilation", "Variable-speed Fan"),
    ("Physical", "Operating Temperature", "0 to 45°C"),
    ("Physical", "Storage Temperature", "-20 to 70°C"),
    ("Physical", "Operating Humidity", "10 to 90% non-condensing"),
    ("Physical", "Storage Humidity", "5 to 90% non-condensing"),
    ("Physical", "Certificate", "支持"),
]


def check_lists() -> None:
    names = [name for _, name, _ in FIELDS]
    if len(FIELDS) != 79 or len(names) != len(set(names)):
        raise RuntimeError(f"字段数量不对: {len(FIELDS)}")
    text = "\n".join(value for _, _, value in FIELDS)
    if "12 Mbit" not in text or "100 Gbps" not in text or "405 watts" not in text or "44x 10/100/1000Base-T" not in text:
        raise RuntimeError("关键参数缺失")
    if len(NOTE) > 255 or len("官网文档/型号精确匹配") > 32:
        raise RuntimeError("字段超长")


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


def append_alias(current: str | None, extra: str) -> str:
    parts = [part.strip() for part in (current or "").split(";") if part.strip()]
    if extra not in parts:
        parts.append(extra)
    return "; ".join(parts)


def apply(db: Session) -> None:
    check_lists()
    device = one(db, SID)
    if device.model != OLD or device.manufacturer != "Vigor/Vigor" or device.alias or device.spec_product_id or device.is_archived:
        raise RuntimeError("NET-00609 不能改")
    if device.template_id != "T-RTR-BR-S" or device.original_price != 1700 or float(device.rack_units or 0) != 1:
        raise RuntimeError("价格或高度不对")
    if db.query(NetworkDevice).filter(NetworkDevice.model == NEW, NetworkDevice.standard_id != SID).count():
        raise RuntimeError("VigorSwitch P2500 已经有另一行")
    frozen = {
        sid: (row.model, row.spec_product_id, row.original_price, row.template_id, row.rack_units, row.switching_cap_gbps)
        for sid, row in (
            (other.standard_id, other)
            for other in db.query(NetworkDevice).filter(NetworkDevice.standard_id.in_(["NET-00916", "NET-00982", "NET-00611"])).all()
        )
    }
    price, template, rack, series = device.original_price, device.template_id, device.rack_units, device.series
    dump_database()
    spec = DeviceSpecProduct(
        batch=BATCH, manufacturer=device.manufacturer, series=series, model=NEW,
        device_category="网络", collection_result="已提取", field_count=len(FIELDS),
        site="DrayTek", page_url=URL, collect_date="2026-12-16",
        channel_type="官网", channel_note=NOTE, remark=BASIS, pdf_filename=None,
    )
    db.add(spec)
    db.flush()
    for index, (section, name, value) in enumerate(FIELDS):
        db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
    device.model = NEW
    device.alias = append_alias(device.alias, OLD)
    device.spec_product_id = spec.id
    device.spec_match_method = "官网文档/型号精确匹配"
    device.source_level = "A"
    device.source_url = URL
    device.evidence_file = None
    device.spec_summary = SUMMARY
    device.switching_cap_gbps = 100
    device.downlink_ports = None
    device.uplink_ports = None
    db.flush()
    saved = one(db, SID)
    if saved.model != NEW or saved.alias != OLD or saved.series != series or saved.template_id != template or saved.original_price != price or float(saved.rack_units) != float(rack):
        raise RuntimeError("型号、别名、价格或高度被改错")
    if saved.switching_cap_gbps != 100 or saved.downlink_ports or saved.uplink_ports or saved.evidence_file:
        raise RuntimeError("结构化列不对")
    if saved.spec_product_id != spec.id or spec.pdf_filename:
        raise RuntimeError("规格页没挂上")
    for sid, before in frozen.items():
        other = one(db, sid)
        if (other.model, other.spec_product_id, other.original_price, other.template_id, other.rack_units, other.switching_cap_gbps) != before:
            raise RuntimeError(f"{sid} 被改了")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, third, alias, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"], wb["汇总"]
    if detail.max_row != 718 or detail.cell(669, 2).value != "NET-00916" or detail.cell(718, 2).value != "NET-00982":
        raise SystemExit("明细边界不对")
    hits = [row for row in range(2, detail.max_row + 1) if detail.cell(row, 2).value == SID]
    if hits != [440] or detail.cell(440, 4).value != OLD or detail.cell(440, 5).value != "待核":
        raise SystemExit(f"明细行不对: {hits}")
    neighbors = [detail.cell(row, col).value for row in (439, 441) for col in range(1, 17)]
    pending_row = [pending.cell(37, col).value for col in range(1, 7)]
    if pending.cell(37, 2).value != SID or pending.max_row != 73 or third.max_row != 145 or alias.max_row != 27 or alias.cell(2, 2).value != "NET-00008":
        raise SystemExit("附表边界不对")
    params_tail = params.cell(params.max_row, 2).value
    params_before = params.max_row
    summary_tail = summary.cell(summary.max_row, 1).value
    values = ["网络", SID, "Vigor/Vigor", OLD, "写法偏差改名", NEW, OLD, URL, None, len(FIELDS), SUMMARY, BASIS, "高", "官网", "DrayTek", None]
    for col, value in enumerate(values, 1):
        _put(detail, 440, col, value)
    for section, name, value in FIELDS:
        excel_row = params.max_row + 1
        for col, cell in enumerate(["网络", SID, "Vigor/Vigor", NEW, "写法偏差改名", section, name, value], 1):
            _put(params, excel_row, col, cell)
    if detail.max_row != 718 or [detail.cell(row, col).value for row in (439, 441) for col in range(1, 17)] != neighbors:
        raise SystemExit("其他明细行被改")
    if detail.cell(440, 5).value != "写法偏差改名" or detail.cell(440, 6).value != NEW or detail.cell(440, 7).value != OLD:
        raise SystemExit("改名没有写上")
    if params.max_row != params_before + len(FIELDS) or params.cell(params_before, 2).value != params_tail or params.cell(params_before + 1, 2).value != SID:
        raise SystemExit("参数明细追加不对")
    if [pending.cell(37, col).value for col in range(1, 7)] != pending_row or third.max_row != 145 or alias.max_row != 27:
        raise SystemExit("待核或其他附表被改")
    if summary.cell(summary.max_row, 1).value != summary_tail:
        raise SystemExit("汇总原末行被改")
    cell = summary.cell(summary.max_row + 2, 1, "负责人确认：NET-00609 由 2500 改记为 VigorSwitch P2500，旧名写入别名。按官网规格页写入，交换容量 100Gbps，上下行不拆，12 Mbit 留在文本。原价和模板未改。")
    cell.font = FONT
    cell.alignment = WRAP
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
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

"""补 NET-02143 到 NET-02192 这 50 条斐讯。

FR 与 FS、直流后缀和 V2 后缀不混抄。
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
BATCH = "网络规格补采20261216-b32"
PH = "斐讯/PHICOMM"
ZOL = "中关村在线"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", PH)
    return kwargs


def third(standard_id, model, url, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url,
        source_name=ZOL, source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note="中关村在线参数页，低置信。",
        basis=basis, summary=summary, fields=fields,
    )


def hold(standard_id, model, url, basis):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis)


def miss(standard_id, model, basis, url=None):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis)


WRITTEN = [
    third("NET-02144", "FR1801-DC", "https://detail.zol.com.cn/201/200180/param.shtml",
          "模块化；包转发 50Kpps 写在规格文本里；最大 DRAM 64MB；直流供电",
          "中关村在线参数页点名 FR1801-DC。处理器是 MPC880 80MHz。没有抄 FR1811-DC 的 WIC 槽和 40W，也没有抄交流款 FR1801。内存按最大容量留下，不记成缓存。45mm 未写成 U。",
          rows(("性能", "转发", "包转发率50Kpps；传输速率10/100Mbps"),
               ("接口", "固定口", "1个Console，1个AUX，1个高速同/异步串口"),
               ("系统", "内存", "最大DRAM 64MB；最大FLASH 8MB；Freescale MPC880 主频80MHz"),
               ("电源", "供电", "DC -36--72V，1.5A；尺寸445×310×45mm"))),
    third("NET-02145", "FR1811-DC", "https://detail.zol.com.cn/201/200182/param.shtml",
          "模块化；1 个 WIC 槽；包转发 50Kpps 写在规格文本里；直流供电",
          "中关村在线参数页点名 FR1811-DC。处理器写成 MPC852T 50M 或 66M，范围留在文本里。没有抄 FR1801-DC 的 MPC880。",
          rows(("性能", "转发", "包转发率50Kpps；传输速率10/100Mbps"),
               ("接口", "扩展", "1个网络/语音扩展槽（WIC卡）；1个Console，1个AUX，1个高速同/异步串口"),
               ("系统", "内存", "最大DRAM 64MB；最大FLASH 8MB；Motorola MPC852T 50M或66M"),
               ("电源", "供电", "DC -36--72V，1.5A；40W；尺寸445×310×45mm"))),
    third("NET-02146", "FR2811", "https://detail.zol.com.cn/201/200166/param.shtml",
          "模块化；局域网 2 个；1 个 WIC 槽；包转发 110Kpps 写在规格文本里",
          "中关村在线参数页点名 FR2811。交流供电。没有抄 FR2811-DC，也没有抄 FR2821 的 EIC 槽。",
          rows(("性能", "转发", "包转发率110Kpps；传输速率10/100Mbps"),
               ("接口", "端口", "局域网2个；1个网络/语音扩展槽（WIC卡）；1个Console，1个AUX，1个高速同/异步串口"),
               ("系统", "内存", "最大DRAM 64MB；最大FLASH 8MB；Motorola MPC8250 200M"),
               ("电源", "供电", "AC 170-264V，47-63Hz；尺寸445×310×45mm"))),
    third("NET-02148", "FR2821", "https://detail.zol.com.cn/201/200168/param.shtml",
          "模块化；局域网 2 个；1 个 EIC 槽加 1 个 WIC 槽；包转发 110Kpps 写在规格文本里",
          "中关村在线参数页点名 FR2821。处理器是 MPC8250AVR。没有抄 FR2811 只有 WIC 的写法，也没有抄直流款。",
          rows(("性能", "转发", "包转发率110Kpps；传输速率10/100Mbps"),
               ("接口", "端口", "局域网2个；1个接口卡扩展槽（EIC卡）加1个网络/语音扩展槽（WIC卡）；1个AUX，2个高速通用串口"),
               ("系统", "内存", "最大DRAM 64MB；最大FLASH 8MB；Motorola MPC8250AVR 200MHz"),
               ("电源", "供电", "AC 170-264V，47-63Hz；尺寸445×310×45mm"))),
    third("NET-02151", "FR2841", "https://detail.zol.com.cn/201/200173/param.shtml",
          "模块化；广域网 1 个，局域网 24 个；包转发 110Kpps 写在规格文本里",
          "中关村在线参数页点名 FR2841。24 个 LAN 只属于这一页。尺寸栏原文缺一节，不补数字。没有抄 FR2821 的 2 个 LAN。",
          rows(("性能", "转发", "包转发率110Kpps；传输速率10/100Mbps"),
               ("接口", "端口", "广域网1个；局域网24个；3个接口卡扩展槽加1个网络/语音扩展槽"),
               ("系统", "内存", "最大DRAM 64MB；最大FLASH 8MB"),
               ("电源", "供电", "AC 170-264V，47-63Hz；40W；尺寸按页面原文445××45mm"))),
    third("NET-02153", "FR3840", "https://detail.zol.com.cn/201/200200/param.shtml",
          "模块化；局域网 1 个；3 个扩展槽；包转发 120Kpps 写在规格文本里",
          "中关村在线参数页点名 FR3840。同一页同时写了交流和直流输入，两行都留下，不改派给 FR3840-DC。没有抄 FR3860 的 6 个槽。",
          rows(("性能", "转发", "包转发率120Kpps；传输速率10/100Mbps"),
               ("接口", "端口", "局域网1个；3个网络/语音模块插槽；1个配置口，1个AUX"),
               ("系统", "内存", "最大DRAM 64MB；最大FLASH 8MB；Motorola MPC8245 300MHz"),
               ("电源", "供电", "页面同时写 AC 170-264V 47-63Hz 和 DC -36--72V 1.5A；40W；尺寸440×425×70mm"))),
    third("NET-02157", "FR3860", "https://detail.zol.com.cn/201/200201/param.shtml",
          "模块化；6 个扩展槽；包转发 120Kpps 写在规格文本里；交流供电",
          "中关村在线参数页点名 FR3860，局域网个数写的是暂无数据，不补。对比页另写 2 个 LAN，这一处不采用。没有抄 FR3860-DC，也没有抄 FR3840 的 3 个槽。88mm 未写成 U。",
          rows(("性能", "转发", "包转发率120Kpps；传输速率10/100Mbps"),
               ("接口", "扩展", "6个网络/语音模块插槽；1个配置口，1个AUX"),
               ("系统", "内存", "最大DRAM 64MB；最大FLASH 8MB；Motorola MPC8245 300MHz"),
               ("电源", "供电", "AC 170-264V，47-63Hz；40W；尺寸445×410×88mm"))),
    third("NET-02162", "FR4880-PWR(AC)", "https://detail.zol.com.cn/201/200210/param.shtml",
          "模块化；局域网 3 个；8 个扩展槽；包转发 600Kpps 写在规格文本里",
          "中关村在线参数页标题是 FR4880-PWR(AC)。千兆、交流、最大 DRAM 512MB。没有抄 FR4880 和 FR4880-PWR(DC)。156mm 未写成 U。",
          rows(("性能", "转发", "包转发率600Kpps；传输速率10/100/1000Mbps"),
               ("接口", "端口", "局域网3个；8个网络/语音模块插槽；1个AUX"),
               ("系统", "内存", "最大DRAM 512MB；最大FLASH 128MB；PPC 8541 主频833MHz"),
               ("电源", "供电", "AC 100-240V，47-63Hz；200W；尺寸440×450×156mm"))),
    third("NET-02165", "FR602", "https://detail.zol.com.cn/wireless_router/phicomm/",
          "最高 150Mbps；页面写 1 个 WAN 口和 4 个 LAN 口，没有写口速率",
          "中关村在线斐讯列表里 FR602 这一行写明 150Mbps、1 个 WAN 和 4 个 LAN。天线栏被截断，不记根数。没有抄 FR606 的 300Mbps。",
          rows(("无线", "速率", "最高150Mbps；2.4GHz"),
               ("接口", "端口", "1个WAN口、4个LAN口"))),
    third("NET-02169", "FR606", "https://detail.zol.com.cn/wireless_router/phicomm/",
          "最高 300Mbps；1 个百兆 WAN 和 4 个百兆 LAN；2 根外置天线",
          "中关村在线斐讯列表里 FR606 这一行写明 300Mbps 和百兆口。没有抄 FR602 的 150Mbps。",
          rows(("无线", "速率", "最高300Mbps；单频2.4GHz；802.11n/g/b"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("无线", "天线", "2根外置天线"))),
    third("NET-02177", "FR805+", "https://detail.zol.com.cn/pk/225869_261678.shtml",
          "百兆；广域网 2 个，局域网 3 个；DRAM 32MB",
          "中关村在线对比页单独列出 FR805+，和旁边的侠诺不是同一组数字。没有抄不带加号的 FR805。内存不记成缓存。",
          rows(("接口", "端口", "传输速率10/100Mbps；广域网2个，局域网3个"),
               ("系统", "内存", "DRAM 32MB；FLASH 4MB；MARVELL 88E6218 主频150M"),
               ("功能", "特性", "支持QoS；页面写不支持VPN"))),
]

UNWRITTEN = [
    miss("NET-02143", "FR1801", "参数站只有 FR1801-DC。没有把直流款的 50Kpps 和 MPC880 抄到交流款。"),
    miss("NET-02147", "FR2811-DC", "没有点名 FR2811-DC 的参数页。没有抄 FR2811 的交流电源和 2 个 LAN。"),
    miss("NET-02149", "FR2821-DC", "没有点名 FR2821-DC 的参数页。没有抄 FR2821。"),
    miss("NET-02150", "FR2822", "没有点名 FR2822 的参数页。"),
    miss("NET-02152", "FR2842", "没有点名 FR2842 的参数页。没有抄 FR2841 的 24 个 LAN。"),
    miss("NET-02154", "FR3840-DC", "没有点名 FR3840-DC 的参数页。FR3840 那一页虽然同时写了直流输入，也不改派到这一行。"),
    miss("NET-02155", "FR3841", "没有点名 FR3841 的参数页。没有抄 FR3840 的 3 个槽。"),
    miss("NET-02156", "FR3841-DC", "没有点名 FR3841-DC 的参数页。"),
    miss("NET-02158", "FR3860-DC", "没有点名 FR3860-DC 的参数页。没有抄 FR3860 的交流电源和 6 个槽。"),
    miss("NET-02159", "FR4860", "没有点名 FR4860 的参数页。没有抄 FR4860-RPS。"),
    hold("NET-02160", "FR4860-RPS", "https://detail.zol.com.cn/pk/200206_377295.shtml",
         "对比页把 FR4860-RPS 和 H3C MSR56-80 写成同一处理器、同一内存和同样 2 个 LAN。不落库。"),
    miss("NET-02161", "FR4880", "没有点名 FR4880 主机的参数页。没有抄 FR4880-PWR(AC) 的 8 个槽和 600Kpps。"),
    miss("NET-02163", "FR4880-PWR(DC)", "没有点名 FR4880-PWR(DC)。没有抄交流电源模块那一页。"),
    miss("NET-02164", "FR601", "列表里有 FWR601，不是 FR601。没有把 150Mbps 抄过来。"),
    miss("NET-02166", "FR603", "没有点名 FR603 的参数页。没有抄 FR602 或 FR606。"),
    miss("NET-02167", "FR605", "没有点名 FR605 的参数页。"),
    miss("NET-02168", "FR605R", "没有点名 FR605R 的参数页。"),
    miss("NET-02170", "FR615", "没有点名 FR615 的参数页。"),
    miss("NET-02171", "FR625", "没有点名 FR625 的参数页。"),
    miss("NET-02172", "FR626", "没有点名 FR626 的参数页。"),
    miss("NET-02173", "FR701", "没有点名 FR701 的参数页。"),
    miss("NET-02174", "FR702", "没有单独点名 FR702 的参数页。没有抄 FR606 的 300Mbps。"),
    miss("NET-02175", "FR703", "没有点名 FR703 的参数页。"),
    miss("NET-02176", "FR805", "没有点名不带加号的 FR805。没有抄 FR805+ 的 2 个 WAN 和 3 个 LAN。"),
    miss("NET-02178", "FR815", "没有点名 FR815 的参数页。"),
    miss("NET-02179", "FR825", "没有点名 FR825 的参数页。"),
    miss("NET-02180", "FR835", "没有点名 FR835 的参数页。"),
    miss("NET-02181", "FR845", "没有点名 FR845 的参数页。"),
    miss("NET-02182", "FR855", "没有点名 FR855 的参数页。"),
    miss("NET-02183", "FS1805", "交换机列表只写了千兆和非网管，没有口数。不按型号里的 5 补端口。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02184", "FS1808", "没有点名 FS1808 的参数页。没有抄 FS1808V2，也没有抄 FR 的口数。"),
    miss("NET-02185", "FS1808V2", "交换机列表只写了千兆和二层，没有口数。不按型号里的 8 补端口。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02186", "FS1816", "没有点名 FS1816 的参数页。没有抄 FS1816V2。"),
    miss("NET-02187", "FS1816V2", "交换机列表只写了千兆和二层，没有口数。不按型号里的 16 补端口。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02188", "FS1824", "没有点名 FS1824 的参数页。列表里的 FS1826 是 26 个口，不抄。"),
    miss("NET-02189", "FS1924", "参数页点名的是 FIS1924，不是 FS1924。没有抄那一页的 24 个千兆口。",
         "https://detail.zol.com.cn/switches/index241178.shtml"),
    miss("NET-02190", "FS2026", "参数页点名的是 FS2024，不是 FS2026。没有抄那一页的 24 个百兆口。",
         "https://detail.zol.com.cn/242/241174/param.shtml"),
    hold("NET-02191", "FS2108", "https://detail.zol.com.cn/pk/225967_226550.shtml",
         "对比页把 FS2108 和 FS3152 的端口都写成 48 个千兆口加 4 组 SFP，和 FS2108 栏里的 24Gbps 背板对不上。不落库。"),
    miss("NET-02192", "FS2116", "没有点名 FS2116 的参数页。没有抄 FS2108 对比页上的口数。"),
]


def blob(row) -> str:
    parts = [row.get("summary") or ""]
    parts.extend(value for _section, _name, value in row["fields"])
    return "\n".join(parts)


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    expected = {f"NET-{i:05d}" for i in range(2143, 2193)}
    if len(ids) != 50 or set(ids) != expected:
        raise RuntimeError(f"范围不对 {sorted(set(ids) ^ expected)}")
    text = {row["standard_id"]: blob(row) for row in rows_all}
    if "MPC880" not in text["NET-02144"] or "50Kpps" not in text["NET-02144"] or "WIC" in text["NET-02144"] or "40W" in text["NET-02144"] or "MPC852" in text["NET-02144"]:
        raise RuntimeError("FR1801-DC 抄了 1811")
    if "MPC852T" not in text["NET-02145"] or "WIC" not in text["NET-02145"] or "40W" not in text["NET-02145"] or "MPC880" in text["NET-02145"]:
        raise RuntimeError("FR1811-DC 抄了 1801")
    if "局域网2个" not in text["NET-02146"] or "WIC卡" not in text["NET-02146"] or "AVR" in text["NET-02146"] or "EIC" in text["NET-02146"] or "24个" in text["NET-02146"]:
        raise RuntimeError("FR2811 抄了 2821 或 2841")
    if "EIC" not in text["NET-02148"] or "MPC8250AVR" not in text["NET-02148"] or "局域网2个" not in text["NET-02148"] or "局域网24个" in text["NET-02148"]:
        raise RuntimeError("FR2821 抄了 2841")
    if "局域网24个" not in text["NET-02151"] or "广域网1个" not in text["NET-02151"] or "局域网2个" in text["NET-02151"] or "MPC" in text["NET-02151"]:
        raise RuntimeError("FR2841 抄了 2 个 LAN")
    if "3个网络/语音模块插槽" not in text["NET-02153"] or "局域网1个" not in text["NET-02153"] or "70mm" not in text["NET-02153"] or "DC -36" not in text["NET-02153"] or "6个" in text["NET-02153"] or "88mm" in text["NET-02153"]:
        raise RuntimeError("FR3840 抄了 3860")
    if "6个网络/语音模块插槽" not in text["NET-02157"] or "88mm" not in text["NET-02157"] or "DC" in text["NET-02157"] or "70mm" in text["NET-02157"] or "3个网络" in text["NET-02157"]:
        raise RuntimeError("FR3860 抄了 3840")
    if "600Kpps" not in text["NET-02162"] or "512MB" not in text["NET-02162"] or "局域网3个" not in text["NET-02162"] or "8个网络" not in text["NET-02162"] or "120Kpps" in text["NET-02162"] or "64MB" in text["NET-02162"]:
        raise RuntimeError("FR4880-PWR(AC) 抄了 3860")
    if "150Mbps" not in text["NET-02165"] or "1个WAN口、4个LAN口" not in text["NET-02165"] or "300Mbps" in text["NET-02165"] or "2根" in text["NET-02165"] or "10/100Mbps" in text["NET-02165"]:
        raise RuntimeError("FR602 抄了 FR606")
    if "300Mbps" not in text["NET-02169"] or "4个10/100Mbps LAN口" not in text["NET-02169"] or "2根" not in text["NET-02169"] or "150Mbps" in text["NET-02169"]:
        raise RuntimeError("FR606 抄了 FR602")
    if "广域网2个" not in text["NET-02177"] or "局域网3个" not in text["NET-02177"] or "32MB" not in text["NET-02177"] or "88E6218" not in text["NET-02177"] or "600Kpps" in text["NET-02177"] or "512MB" in text["NET-02177"]:
        raise RuntimeError("FR805+ 抄了 4880")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["rack"] is not None or row["brand"] != PH:
            raise RuntimeError(row["standard_id"])
        if row["fields"] and row["disposition"] in {"待核", "仍未找到"}:
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"三方": 11, "待核": 2, "仍未找到": 37}:
        raise RuntimeError(counts)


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
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r} {device.spec_product_id}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = None
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1618 or detail.cell(1618, 2).value != "NET-02142" or detail.cell(1569, 2).value != "NET-02085":
        raise SystemExit("明细边界不对")
    if third_ws.max_row != 337 or pending.max_row != 166 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1618, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    if detail.max_row != 1668 or detail.cell(1619, 2).value != "NET-02143" or detail.cell(1668, 2).value != "NET-02192":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1619, 2).value} {detail.cell(1668, 2).value}")
    if [detail.cell(1618, col).value for col in range(1, 17)] != tail or third_added != 11 or pending_added != 2:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 348 or pending.max_row != 168 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02143 至 NET-02192 这 50 条：完全匹配 0，系列级参数 0，三方 11，仍未找到 37，待核 2，并入别名 0。直流后缀、RPS 和 FS 口数没有混抄。")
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

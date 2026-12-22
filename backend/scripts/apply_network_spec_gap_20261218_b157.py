"""追加 NET-13084 到 NET-13134 这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261218-b157"
START = 7719
BY = "博扬/BOYANG"
YT = "广州邮通/gzyoutong"
MISS = "中关村打开的标题带厂商品牌前缀，不是库内整串，没有采用。京东标题也带品牌前缀。太平洋检索没有打开这一款的参数页。"
BOYANG = "https://www.szbytx.com.cn/"
YTD30 = "http://gzyoutong.com/telephone/77-74.html"
YTP04 = "http://gzyoutong.com/PDHoptical/80-108.html"
YTKVM = "http://www.gzyoutong.com/KVMGD.html"
YTRGB = "http://gzyoutong.com/RGBoptical/96-194.html"

GAPS = [
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791,
]
KEEP = {
    47770: ("T4000", (("机箱高度", "approximately 21.4 U"),)),
    47780: ("T1600", (("机箱高度", "approximately 21.4 U"),)),
    47781: ("ZXWE C510", (("机箱高度", "1U"),)),
    47782: ("S10600X-12-G", (("机箱高度", "18RU"),)),
    47783: ("S6600X-26C-SI", (("端口", "24个1/2.5/10GE SFP Plus端口"),)),
    47784: ("7750 SR-7", (("机箱高度", "8RU"),)),
    47785: ("MX5-T-AC", (("机箱高度", "approximately 2 U"),)),
    47786: ("RC953E-GESTM1", (("端口", "1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)"),)),
    47787: ("NPort 5650-8-DT-T", (("端口", "2个10/100BaseT(X) Ports，8个RS-232/422/485串口"),)),
    47789: ("CE3000-32F-EI", (("端口", "24个100/1000Base-X SFP口，4个SFP+口"),)),
    47790: ("S5048F-ON", (("端口", "forty-eight 25GbE SFP28 ports and six ports of 100GbE"), ("机箱高度", "1RU"))),
}
HELD_MODELS = (
    "MX10", "MX2008", "MX480", "QFX5700", "NC5200C",
    "R9900-06-S", "R9900-08", "R9900-16",
    "S12600-04-G", "S12600-08-G", "S12600-16-G",
    "SIC-3100", "SI-DAS-M1200", "UNIS S7800XP-48X8C-G",
    "NAC-6380", "NAC-6600",
    "HJ-A2010C", "HJ-A2010E", "HJ-A2020C", "HJ-A2030", "HJ-A2040", "HJ-A2060",
    "HJ-AF120", "HJ-GAN111", "HJ-GAN116", "HJ-GAN117", "HJ-GAN202", "HJ-GAN226",
    "HJ-GAN-DVI04", "HJ-GAN-HDMI04", "HJ-GAN-SDI04", "HJ-iAN220",
)
STAY_MISS_MODELS = (
    "MAG2600", "MAG4610", "MAG4611", "MAG6610", "MAG6611",
    "PTX3000BASE", "PTX5000BASE2", "WLA371", "WLA422", "WLA522-WW",
    "WLC2", "WLC200", "WLC2800", "WLC8", "WLC800", "WLC800R",
    "NTC4482", "7048L", "PT9250", "TEWA-766G", "MSG9000",
    "ZXSEC US350", "ZXSEC US515", "ZXSEC US70",
    "ZXR10 T160G", "ZXR10 T40G", "ZXR10 T64G",
    "RS-8902-AC", "RS-8905-AC", "RS-8905-CMP-AC", "RS-8908-AC",
    "ZXR10 8902", "ZXR10 8905", "ZXR10 8908", "ZXR10 8912", "ZXR10 8912E-H",
    "ZXR10 8905E", "ZXR10 8905E-S", "ZXR10 8908E", "ZXR10 8908E-H", "ZXR10 8908E-S", "ZXR10 8912E",
    "ZXR10 C89E-4", "ZXR10 C89E-8", "ZXR10 S600E-12", "ZXR10 S600E-4", "ZXR10 S600E-8",
    "W811N", "W812N V2", "ZXWE C610", "ZXWE C810",
    "ZXWE A2012", "ZXWE A2122", "ZXWE A3122", "ZXWE A4123", "ZXWE A5224", "ZXWE A6123",
    "W202U 3G/4G", "W615 V3", "W615U", "W620U", "W815S", "W821S", "W821U", "W822Ui",
    "W981", "W988", "WE2012", "WE8022", "WG205E", "WG300",
    "AP55GA", "OP51GA", "WB11G", "S5600X-54C-E1", "ADN600", "Hipath 3750", "4000 V5",
    "APV12650", "MP4320",
    "QuidwayR1602", "QuidwayR1603", "QuidwayR1604", "QuidwayR2501", "QuidwayR2501E",
    "QuidwayR2509", "QuidwayR2509E", "QuidwayR2511", "QuidwayR2511E", "QuidwayR2630E",
    "QuidwayR4001", "QuidwayR4001E", "AppDirector 20016 ODS3",
    "Fengine S6000-64F", "Fengine S6000", "AR28-80", "AR28-31", "AR46-80",
    "G703/FE1", "SDW-RB1800", "F-X430046", "TM-OM20G", "H3C WA6520S", "Lucent 7705",
    "SVX8032", "APV8600D", "OSP2200-AA", "7750SR-12", "Array APV8600", "RG-NBC256", "OFP2-100-Q",
    "S6520", "IPA6000", "KX-NS320",
    "EB-DH16P1E", "EB-DH1P", "EB-DH-1P1E", "EB-DH2P", "EB-DH2P1E", "EB-DH8P1E",
    "EB-DVI-KVM-S1", "EB-DVI-S1", "EB-HD-KVM-S1", "EB-HD-S1",
    "EB-RS-16V", "EB-RS-16V1D", "EB-RS-1V1D", "EB-RS-2V", "EB-RS-2V1D",
    "EB-RS-4V", "EB-RS-4V1D", "EB-RS-8V", "EB-RS-8V1D",
    "EB-VGA-KVM-S1", "EB-VGA-S1",
    "EB-XLR1ADX-T/R", "EB-XLR1ASX-T/R", "EB-XLR2ADX-T/R",
    "SPC-MST155", "SPC-MST155S", "T120B+", "T120M", "T480", "OC5000VGASR/T",
    "DS-3A016T(R)-M/A/B", "DS-3A01T(R)-A/AU/C/CU", "DS-3A04T(R)-A/AU/C/CU", "DS-3A18T(R)-A/AU/C/CU",
    "DS-3B016T(R)-M/A/B", "DS-3C016T(R)-M/A/B", "DS-3C01T(R)-A/AU/C/CU",
    "DS-3S01R-AH", "DS-3S01R-AHU", "DS-3S01T-AH",
    "DS-3S11R-AN", "DS-3S11R-ANU", "DS-3S11T-AN", "DS-3S12R-MUJ",
    "DS-3S24R-A", "DS-3S24T-A", "DS-3S28R-A", "DS-3S28T-A",
    "DS-3V01R-A/1080P", "DS-3V01R-A/720P", "DS-3V01R-AU/1080P", "DS-3V01R-AU/720P",
    "DS-3V01T-A/1080P", "DS-3V01T-A/720P",
    "HJ-A2001C", "HJ-A2010", "HJ-A2064W", "HJ-ACE02F", "HJ-AF120F4", "HJ-DAV", "HJ-GAN",
    "HJ-GAN102", "HJ-GAN210BX", "HJ-GAN-HDMI01YD", "HJ-GAN-MY02", "HJ-ICE04",
    "RC801-60B-FV35", "RC804-30B-FV35", "RC805-30B-FV35", "RC805-480B", "RC805-60B-FV35",
    "BY-16P", "BY-16P1E", "BY-16P1GE", "BY-16P2E", "BY-16P2EV", "BY-16P2GE", "BY-16P2GEV",
)
SKIP = {"NET-13111": 44919}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, site, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def port(value):
    return ("接口", "端口", value)


def power(value):
    return ("电源", "功耗", value)


BOYANG_MODELS = [
    ("NET-13084", "BY-16V", "没有并进BY-16V1D。"),
    ("NET-13085", "BY-16V1D", "没有并进BY-16V。"),
    ("NET-13086", "BY-1HSR", "连字符没有去掉。"),
    ("NET-13087", "BY-1HUA", "没有并进BY-1HSR。"),
    ("NET-13088", "BY-1P", "没有并进BY-1P1E或已有规格的BY-8P。"),
    ("NET-13089", "BY-1P1E", "没有并进BY-1P。"),
    ("NET-13090", "BY-1SDI", "连字符没有去掉。"),
    ("NET-13091", "BY-2P", "没有并进BY-2P1E或BY-2P2E。"),
    ("NET-13092", "BY-2P1E", "没有并进BY-2P或BY-2P2E。"),
    ("NET-13093", "BY-2P2E", "没有并进BY-2P或BY-2P1E。"),
    ("NET-13094", "BY-2V", "没有并进BY-2V1D。"),
    ("NET-13095", "BY-2V1D", "没有并进BY-2V。"),
    ("NET-13096", "BY-3G-MISD", "没有并进BY-3G-SDMI。连字符没有去掉。"),
    ("NET-13097", "BY-3G-SDMI", "没有并进BY-3G-MISD。连字符没有去掉。"),
    ("NET-13098", "BY-4KH", "没有并进BY-4KHA或BY-4KHUA。"),
    ("NET-13099", "BY-4KHA", "没有并进BY-4KH或BY-4KHUA。"),
    ("NET-13100", "BY-4KHUA", "没有并进BY-4KH或BY-4KHA。"),
    ("NET-13101", "BY-4P", "没有并进BY-4P1E、BY-4P1GE、BY-4P2E、BY-4P2EV、BY-4P2GE或BY-4P2GEV。"),
    ("NET-13102", "BY-4P1E", "没有并进BY-4P或BY-4P1GE。"),
    ("NET-13103", "BY-4P1GE", "没有并进BY-4P或BY-4P1E。"),
    ("NET-13104", "BY-4P2E", "没有并进BY-4P2EV或BY-4P2GE。"),
    ("NET-13105", "BY-4P2EV", "没有并进BY-4P2E或BY-4P2GEV。"),
    ("NET-13106", "BY-4P2GE", "没有并进BY-4P2GEV或BY-4P2E。"),
    ("NET-13107", "BY-4P2GEV", "没有并进BY-4P2GE或BY-4P2EV。"),
    ("NET-13108", "BY-4V", "没有并进BY-4V1D。"),
    ("NET-13109", "BY-4V1D", "没有并进BY-4V。"),
    ("NET-13110", "BY-60P", "没有并进已有规格的BY-8P。"),
    ("NET-13112", "BY-8P1E", "没有并进已有规格的BY-8P或BY-8P1GE。"),
    ("NET-13113", "BY-8P1GE", "没有并进BY-8P1E或已有规格的BY-8P。"),
    ("NET-13114", "BY-8P2E", "没有并进BY-8P2EV或BY-8P2GE。"),
    ("NET-13115", "BY-8P2EV", "没有并进BY-8P2E或BY-8P2GEV。"),
    ("NET-13116", "BY-8P2GE", "没有并进BY-8P2GEV或BY-8P2E。"),
    ("NET-13117", "BY-8P2GEV", "没有并进BY-8P2GE或BY-8P2EV。"),
    ("NET-13118", "BY-8V", "没有并进BY-8V1D。"),
    ("NET-13119", "BY-8V1D", "没有并进BY-8V。"),
    ("NET-13120", "BY-FD-HDMI-1Aa-232-SM-10KM", "连字符、大小写和Aa没有改。没有并进BY-FD-HDMI-1A-SM-10KM或BY-FD-HDMI-L-1Aa-232-USB-SM-10KM。"),
    ("NET-13121", "BY-FD-HDMI-1A-SM-10KM", "连字符和大小写没有改。没有并进BY-FD-HDMI-1Aa-232-SM-10KM。"),
    ("NET-13122", "BY-FD-HDMI-L-1Aa-232-USB-SM-10KM", "连字符、大小写和Aa没有改。没有并进BY-FD-HDMI-1Aa-232-SM-10KM。"),
    ("NET-13123", "BY-HDMI-Aa-20KM", "连字符、大小写和Aa没有改。没有并进BY-HDMI-L-1Aa-232。"),
    ("NET-13124", "BY-HDMI-L-1Aa-232", "连字符、大小写和Aa没有改。没有并进BY-HDMI-Aa-20KM。"),
    ("NET-13125", "BY-SDI-232-E-Aa-SM-20KM", "连字符、大小写和Aa没有改。没有并进BY-SDI-3G-232-E-Aa-SM-20KM。"),
    ("NET-13126", "BY-SDI-3G-232-E-Aa-SM-20KM", "连字符、大小写和Aa没有改。没有并进BY-SDI-232-E-Aa-SM-20KM。"),
    ("NET-13127", "BY-SDI-3G-485-E-Aa-SM-20KM", "连字符、大小写和Aa没有改。没有并进BY-SDI-3G-485-SM-20KM。"),
    ("NET-13128", "BY-SDI-3G-485-SM-20KM", "连字符和大小写没有改。没有并进BY-SDI-3G-485-E-Aa-SM-20KM或BY-SDI-3G-SM-20KM。"),
    ("NET-13129", "BY-SDI-3G-SM-20KM", "连字符和大小写没有改。没有并进BY-SDI-3G-485-SM-20KM。"),
    ("NET-13130", "BY-SDI-485-E-Aa-SM-20KM", "连字符、大小写和Aa没有改。没有并进BY-SDI-3G-485-E-Aa-SM-20KM。"),
]


ROWS = [
    miss(standard_id, model, BY, BOYANG,
         f"博扬官网这次没有打开标题正好是{model}的规格页。{extra}" + MISS)
    for standard_id, model, extra in BOYANG_MODELS
] + [
    review("NET-13131", "YTD-30", YT, YTD30,
           "广州邮通产品页产品型号正好是YTD-30，写了30路电话接口(固配)、19英寸1U、功耗≤30W。特点写了可选配1到4路RS232/RS485/RS422，技术参数串口特性写了4路接口(选配)。同一页同一栏对不上，整条待核。以太网和E1是选配，没有写成固定口。没有并进YTD-30A。中关村打开的是广州邮通YTD-30，标题不是库内整串，没有采用。"),
    miss("NET-13132", "YTKVM-1V1S", YT, YTKVM,
         "广州邮通官网这次没有打开标题正好是YTKVM-1V1S的规格页。打开的是YTKVM-HDMI/YTKVM-DVI/YTKVM-VGA和YTKVM-VGA-H，不是库内整串，没有并进。没有并进YTD-30、YTP04或YTRGB-1V1S。" + MISS),
    exact("NET-13133", "YTP04", YT, YTP04,
          "4个E1接口，功耗 ≤ 10W",
          "广州邮通产品页产品型号正好是YTP04，技术参数写了接口数据：4个E1接口，功耗≤10W。管理接口不是固定口。公务话机接口和RS232在规格表里没有单独写出固定口数，没有另写。页面没有写U或RU，没有补机架高度。空的rack_units没有补。没有并进YTP04E。中关村打开的是广州邮通YTP04，标题不是库内整串，没有采用。",
          [port("4个E1接口"), power("≤ 10W")], "广州邮通"),
    miss("NET-13134", "YTRGB-1V1S", YT, YTRGB,
         "广州邮通官网打开的产品型号是YTRGB-1V，不是库内整串YTRGB-1V1S，没有并进。没有并进YTKVM-1V1S。" + MISS),
]


ORDER = [f"NET-{n}" for n in list(range(13084, 13111)) + list(range(13112, 13135))]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"仍未找到": 48, "待核": 1, "完全匹配": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 2:
        raise RuntimeError("fields")
    if [row["standard_id"] for row in ROWS] != ORDER:
        raise RuntimeError("order")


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


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason, item.manufacturer,
    )


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47790:
        raise RuntimeError("spec id")
    for spec_id, (model, fields) in KEEP.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in range(47764, 47791):
        if spec_id in {47788}:
            continue
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5685:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47791, True):
        raise RuntimeError("sequence")
    frozen = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in list(range(47764, 47788)) + [47789, 47790]}
    for model in HELD_MODELS + STAY_MISS_MODELS:
        rows = db.query(NetworkDevice).filter(NetworkDevice.model == model, NetworkDevice.is_archived.isnot(True)).all()
        if any(item.spec_product_id for item in rows):
            raise RuntimeError(model)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or item.rack_units is not None:
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
    mapped_in_window = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-13084' AND standard_id <= 'NET-13134' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    rack_before = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    written_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-18",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        written_ids.append(row["standard_id"])
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = row["pdf"]
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if new_ids != [47792]:
        raise RuntimeError(new_ids)
    written = set(written_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_summary != row["summary"] or item.rack_units is not None:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != rack_before:
        raise RuntimeError("racks")
    for spec_id, snapshot in frozen.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5684:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47792, True):
        raise RuntimeError("sequence")
    after_mapped = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-13084' AND standard_id <= 'NET-13134' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    kept = [row for row in after_mapped if row.standard_id not in written]
    if kept != mapped_in_window:
        raise RuntimeError("skip changed")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def last_filled(ws) -> int:
    row = ws.max_row
    while row > 1 and not ws.cell(row, 2).value:
        row -= 1
    return row


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(7718, 2).value != "NET-13083" or detail.cell(7718, 4).value != "BY-16P2GEV" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 603 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9904:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9904, 2).value != "NET-12950" or pending.cell(603, 2).value != "NET-13049":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7717, 7718)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    param_row = last_filled(params)
    pending_row = last_filled(pending)
    third_row = last_filled(third_sheet)
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf"), len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row += 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row += 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row += 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(7718, 2).value != "NET-13083" or detail.cell(7719, 2).value != "NET-13084" or detail.cell(7768, 2).value != "NET-13134" or detail.cell(7769, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 604 or pending.cell(604, 2).value != "NET-13131":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9906 or params.cell(9905, 2).value != "NET-13133" or params.cell(9906, 2).value != "NET-13133":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7768"
    params.auto_filter.ref = "A1:H9906"
    pending.auto_filter.ref = "A1:F604"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 48，待核 1，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 1, 0, 0, 48, 1, 0)


def main() -> None:
    check_lists()
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("specs", new_ids[0], new_ids[-1])


if __name__ == "__main__":
    main()

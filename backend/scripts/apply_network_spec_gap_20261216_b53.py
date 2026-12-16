"""追加这 50 条华为交换机。只写标题点名该型号的小节或参数页。"""
from __future__ import annotations

import os
import subprocess
import urllib.parse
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
BATCH = "网络规格补采20261216-b53"
HW = "华为/HUAWEI"
DOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1000027342"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + urllib.parse.quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": None,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "硬件描述标题是该型号。",
    }


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": None,
        "confidence": "低", "source_kind": "三方", "source_name": "中关村", "channel": "三方",
        "level": "C", "method": "三方页面/型号精确匹配", "note": "中关村标题是该型号，置信度低。",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


def merged(standard_id, model, url, basis, target, target_id):
    return {
        "standard_id": standard_id, "model": model, "disposition": "并入别名", "url": url,
        "basis": basis, "fields": [], "rack": None, "target": target, "target_id": target_id,
    }


ROWS = [
    miss("NET-03398", "S2700-18TP-EI/SI", zol("S2700-18TP-EI/SI"),
         "官网没有标题是 S2700-18TP-EI/SI 的小节。旁边是 EI-AC 和 SI-AC，没有挑其中一款的口数。中关村打开的标题是综合搜索。"),
    exact("NET-03400", "S2700-18TP-SI-AC", DOC + "/38198f58",
          "16个百兆电口，2个千兆Combo口；不支持PoE；最大功耗14.5瓦",
          "小节标题是 S2700-18TP-SI-AC。外观写了16个百兆电口和2个千兆Combo口。不支持PoE，最大功耗14.5瓦。43.6毫米没有写成U。没有抄 EI。",
          [("接口", "端口", "16个百兆电口，2个千兆Combo口，不支持PoE"), ("电源", "功耗", "最大功耗14.5瓦")]),
    miss("NET-03407", "S2700-26TP-SI", DOC + "/1becefc9",
         "打开的小节标题是 S2700-26TP-SI-AC，不是 S2700-26TP-SI。没有抄 24 个口和 15.5 瓦。"),
    miss("NET-03413", "S2700-9TP-EI/SI", DOC + "/b100eb47",
         "打开的标题是 S2700-EI。目录里是 EI-AC、EI-DC 和 PWR，没有合写标题 S2700-9TP-EI/SI。没有挑其中一款的口数。"),
    exact("NET-03416", "S2700-9TP-PWR-EI", DOC + "/d9f14656",
          "8个PoE+百兆电口，1个千兆Combo口；PoE满载最大功耗154瓦，其中设备30瓦、PoE 124瓦",
          "小节标题是 S2700-9TP-PWR-EI。外观写了8个PoE+百兆电口和1个千兆Combo口。PoE满载最大功耗154瓦，其中设备30瓦、PoE 124瓦。43.6毫米没有写成U。",
          [("接口", "端口", "8个PoE+百兆电口，1个千兆Combo口"), ("电源", "功耗", "PoE满载最大功耗154瓦，其中设备30瓦、PoE 124瓦")]),
    miss("NET-03417", "S2700-9TP-PWR-EI(AC)", zol("S2700-9TP-PWR-EI(AC)"),
         "官网小节标题是 S2700-9TP-PWR-EI，没有带 (AC)。没有抄 8 个 PoE 口。中关村打开的标题是综合搜索。"),
    exact("NET-03419", "S2710-52P-PWR-SI", DOC + "/2dba32a4",
          "48个PoE+百兆电口，2个千兆光口，2个百兆或千兆光口；PoE满载最大功耗880瓦，其中设备140瓦、PoE 740瓦",
          "小节标题是 S2710-52P-PWR-SI。外观写了48个PoE+百兆电口、2个千兆光口和2个百兆或千兆光口。PoE满载最大功耗880瓦，其中设备140瓦、PoE 740瓦。250瓦和500瓦是电源模块，不是整机功耗。43.6毫米没有写成U。没有抄 S2700-52P。",
          [("接口", "端口", "48个PoE+百兆电口，2个千兆光口，2个百兆或千兆光口"), ("电源", "功耗", "PoE满载最大功耗880瓦，其中设备140瓦、PoE 740瓦")]),
    miss("NET-03420", "S2710-52P-SI-AC", DOC + "/d120da8f",
         "打开的标题是 S2710-SI。目录里有 S2710-52P-SI-AC，打开到的正文是 S2710-52P-PWR-SI。没有抄 PWR 的 48 个 PoE 口和 880 瓦。"),
    exact("NET-03421", "S2720-12TP-EI", DOC + "/22cbd2af",
          "4个百兆电口，4个千兆电口，2个千兆Combo口，2个千兆光口；不支持PoE；最大功耗12.85瓦",
          "小节标题是 S2720-12TP-EI。外观写了4个百兆电口、4个千兆电口、2个千兆Combo口和2个千兆光口。不支持PoE，最大功耗12.85瓦。43.6毫米没有写成U。没有抄 PWR。",
          [("接口", "端口", "4个百兆电口，4个千兆电口，2个千兆Combo口，2个千兆光口，不支持PoE"), ("电源", "功耗", "最大功耗12.85瓦")]),
    exact("NET-03422", "S2720-12TP-PWR-EI", DOC + "/f2216a7e",
          "4个PoE+百兆电口，4个PoE+千兆电口，2个千兆Combo口，2个千兆光口；不用PoE时最大功耗15.61瓦，PoE满载160.5瓦",
          "小节标题是 S2720-12TP-PWR-EI。外观写了4个PoE+百兆电口、4个PoE+千兆电口、2个千兆Combo口和2个千兆光口。不用PoE最大功耗15.61瓦，PoE满载160.5瓦，其中设备37.3瓦、PoE 123.2瓦。没有抄不带 PWR 的 12.85 瓦。",
          [("接口", "端口", "4个PoE+百兆电口，4个PoE+千兆电口，2个千兆Combo口，2个千兆光口"), ("电源", "功耗", "不用PoE时最大功耗15.61瓦，PoE满载160.5瓦，其中设备37.3瓦、PoE 123.2瓦")]),
    exact("NET-03426", "S2720-28TP-PWR-EI-L", DOC + "/d96d2f85",
          "8个PoE+百兆电口，8个百兆电口，8个千兆电口，2个千兆Combo口，2个千兆光口；不用PoE时最大功耗24.8瓦，PoE满载167瓦",
          "小节标题是 S2720-28TP-PWR-EI-L。外观写了8个PoE+百兆电口、8个百兆电口、8个千兆电口、2个千兆Combo口和2个千兆光口。不用PoE最大功耗24.8瓦，PoE满载167瓦，其中设备43.8瓦、PoE 123.2瓦。没有抄不带 L 的型号。",
          [("接口", "端口", "8个PoE+百兆电口，8个百兆电口，8个千兆电口，2个千兆Combo口，2个千兆光口"), ("电源", "功耗", "不用PoE时最大功耗24.8瓦，PoE满载167瓦，其中设备43.8瓦、PoE 123.2瓦")]),
    exact("NET-03428", "S2720-52TP-PWR-EI", DOC + "/eb8de565",
          "32个PoE+百兆电口，16个PoE+千兆电口，4个千兆光口；不用PoE时最大功耗53.7瓦，PoE满载435瓦",
          "小节标题是 S2720-52TP-PWR-EI。外观写了32个PoE+百兆电口、16个PoE+千兆电口和4个千兆光口。不用PoE最大功耗53.7瓦，PoE满载435瓦，其中设备65.4瓦、PoE 369.6瓦。没有抄 12 口或 28 口。",
          [("接口", "端口", "32个PoE+百兆电口，16个PoE+千兆电口，4个千兆光口"), ("电源", "功耗", "不用PoE时最大功耗53.7瓦，PoE满载435瓦，其中设备65.4瓦、PoE 369.6瓦")]),
    exact("NET-03436", "S2750-20TP-PWR-EI-AC", DOC + "/ce8e86a5",
          "16个PoE+百兆电口，2个千兆光口，2个千兆Combo口；PoE满载最大功耗435瓦，其中设备65瓦、PoE 370瓦",
          "小节标题是 S2750-20TP-PWR-EI-AC。外观写了16个PoE+百兆电口、2个千兆光口和2个千兆Combo口。PoE满载最大功耗435瓦，其中设备65瓦、PoE 370瓦。43.6毫米没有写成U。没有抄 S2750-28TP。",
          [("接口", "端口", "16个PoE+百兆电口，2个千兆光口，2个千兆Combo口"), ("电源", "功耗", "PoE满载最大功耗435瓦，其中设备65瓦、PoE 370瓦")]),
    exact("NET-03439", "S2751-28TP-PWR-EI-AC", DOC + "/3ae5c459",
          "12个PoE+百兆电口，12个百兆电口，2个千兆光口，2个千兆Combo口；PoE满载最大功耗147瓦，其中设备23瓦、PoE 124瓦",
          "小节标题是 S2751-28TP-PWR-EI-AC。外观写了12个PoE+百兆电口、12个百兆电口、2个千兆光口和2个千兆Combo口。PoE满载最大功耗147瓦，其中设备23瓦、PoE 124瓦。没有抄 S2750。",
          [("接口", "端口", "12个PoE+百兆电口，12个百兆电口，2个千兆光口，2个千兆Combo口"), ("电源", "功耗", "PoE满载最大功耗147瓦，其中设备23瓦、PoE 124瓦")]),
    miss("NET-03440", "LS-3026E", "https://detail.zol.com.cn/54/53820/param.shtml",
         "打开的参数页标题是华为LS-3026E-FMS，不是 LS-3026E。没有抄它的口数，也没有猜成 S3026。"),
    miss("NET-03441", "LS-3050", zol("LS-3050"),
         "中关村打开的标题是综合搜索，没有标题正好是 LS-3050 的参数页。没有猜成 S3050。"),
    miss("NET-03442", "Quidway S3026C SI-DC48", zol("Quidway S3026C SI-DC48"),
         "中关村打开的标题是综合搜索，没有这个全称。SI-DC48 和 -DC48 没有并。"),
    miss("NET-03443", "Quidway S3026C-DC48", zol("Quidway S3026C-DC48"),
         "中关村打开的标题是综合搜索，没有标题正好是 Quidway S3026C-DC48 的参数页。没有并进 SI-DC48，也没有并进不带直流的 S3026C。"),
    miss("NET-03444", "Quidway S3026E-DC48", zol("Quidway S3026E-DC48"),
         "中关村打开的标题是综合搜索，没有这个全称。"),
    miss("NET-03445", "Quidway S3026EFM", zol("Quidway S3026EFM"),
         "中关村打开的标题是综合搜索。打开过的 S3026FM-DC48 不是这一款，没有抄它的口数。"),
    miss("NET-03446", "Quidway S3026EFM-DC48", zol("Quidway S3026EFM-DC48"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄 S3026FM-DC48。"),
    miss("NET-03447", "Quidway S3026EFS", zol("Quidway S3026EFS"),
         "中关村打开的标题是综合搜索，没有这个全称。"),
    miss("NET-03448", "Quidway S3026EFS-DC48", zol("Quidway S3026EFS-DC48"),
         "中关村打开的标题是综合搜索，没有这个全称。没有并进不带直流的型号。"),
    miss("NET-03449", "Quidway S3026FM", "https://detail.zol.com.cn/switches/index50335.shtml",
         "打开的标题是华为Quidway S3026FM-DC48，不是不带直流的 S3026FM。没有抄口数。"),
    miss("NET-03450", "Quidway S3026FS", zol("Quidway S3026FS"),
         "中关村打开的标题是综合搜索，没有这个全称。"),
    miss("NET-03451", "Quidway S3026G SI-DC48", zol("Quidway S3026G SI-DC48"),
         "中关村打开的标题是综合搜索。SI-DC48 和 -DC48 没有并，也没有并进 S3026G。"),
    miss("NET-03452", "Quidway S3026G-DC48", zol("Quidway S3026G-DC48"),
         "中关村打开的标题是综合搜索，没有这个全称。没有并进 SI-DC48。"),
    miss("NET-03453", "Quidway S3026S SI", zol("Quidway S3026S SI"),
         "中关村打开的标题是综合搜索，没有这个全称。"),
    miss("NET-03454", "Quidway S3026S SI-DC48", zol("Quidway S3026S SI-DC48"),
         "中关村打开的标题是综合搜索。SI-DC48 没有并进别的写法。"),
    miss("NET-03455", "Quidway S3026T", zol("Quidway S3026T"),
         "中关村打开的标题是综合搜索，没有标题正好是 Quidway S3026T 的参数页。没有并入，也没有写第二套规格。"),
    miss("NET-03456", "Quidway S3026T-DC48", zol("Quidway S3026T-DC48"),
         "中关村打开的标题是综合搜索，没有这个全称。没有并进不带直流的 S3026T。"),
    third("NET-03457", "Quidway S3050", "https://detail.zol.com.cn/switches/index66312.shtml",
          "端口数量48个，扩展模块2个；背板带宽18.5Gbps",
          "中关村页面标题是华为Quidway S3050。端口数量48个，扩展模块2个，接口介质是10/100Base-TX和1000Base-FX，背板带宽18.5Gbps。页面没有写功耗。44毫米没有写成U。",
          [("接口", "端口", "端口数量48个，扩展模块2个，接口介质为10/100Base-TX和1000Base-FX")]),
    miss("NET-03458", "Quidway S3050C", "https://product.pconline.com.cn/switch/huawei/229570_detail.html",
         "打开的标题是华为3Com Quidway S3050C，多了3Com。没有写入48个口，也没有并进 S3050C。"),
    miss("NET-03459", "Quidway S3050-DC48", zol("Quidway S3050-DC48"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄交流款的48个口。"),
    miss("NET-03460", "S3026C", zol("S3026C"),
         "中关村打开的标题是综合搜索。带 Quidway 的直流款没有写入，这一条也没有并入。"),
    miss("NET-03461", "S3026T", zol("S3026T"),
         "中关村打开的标题是综合搜索，没有标题正好是 S3026T 的参数页。带 Quidway 的那一条也没有写入，没有并入。"),
    miss("NET-03462", "S3026T-DC48", zol("S3026T-DC48"),
         "中关村打开的标题是综合搜索，没有这个全称。没有并入。"),
    merged("NET-03463", "S3050", "https://detail.zol.com.cn/switches/index66312.shtml",
           "页面标题是华为Quidway S3050。去掉 Quidway 后和这一条相同，并入 NET-03457，没有再写一套口数。",
           "Quidway S3050", "NET-03457"),
    miss("NET-03464", "S3050C", zol("S3050C"),
         "中关村打开的标题是综合搜索。太平洋打开的是带 3Com 的标题，没有写入，也没有并入。"),
    miss("NET-03466", "S3026G", zol("S3026G"),
         "中关村打开的标题是综合搜索。库里带 SI-DC48 或 -DC48 的不是这一条，没有并入。"),
    miss("NET-03467", "S3300", zol("S3300"),
         "这是系列名。中关村打开的标题是尼康S3300，不是华为 S3300 的硬件描述。新的 S300 手册标题是 S300-8T4S 这一代，不是老 S3300。没有写入某一款的口数。"),
    miss("NET-03470", "S3328TP-EI-24S", zol("S3328TP-EI-24S"),
         "官网没有打开到标题是 S3328TP-EI-24S 的硬件小节。中关村打开的标题是综合搜索。没有抄不带 24S 的 S3328TP-EI。"),
    miss("NET-03471", "S3328TP-EI-24S(AC)", zol("S3328TP-EI-24S(AC)"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄不带交流后缀的型号。"),
    miss("NET-03472", "S3328TP-EI-24S(DC)", zol("S3328TP-EI-24S(DC)"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄交流款。"),
    miss("NET-03479", "S3352P-EI-24S(AC)", zol("S3352P-EI-24S(AC)"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄不带 24S 的 S3352P-EI，也没有抄 48S。"),
    miss("NET-03480", "S3352P-EI-24S(DC)", zol("S3352P-EI-24S(DC)"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄交流款，也没有抄 48S。"),
    miss("NET-03481", "S3352P-EI-48S(AC)", zol("S3352P-EI-48S(AC)"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄 24S。"),
    miss("NET-03482", "S3352P-EI-48S(DC)", zol("S3352P-EI-48S(DC)"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄交流款，也没有抄 24S。"),
    miss("NET-03485", "LS-3526E", zol("LS-3526E"),
         "中关村打开的标题是综合搜索，没有标题正好是 LS-3526E 的参数页。没有猜成 S3526。"),
    miss("NET-03486", "LS-S3526C", "https://detail.zol.com.cn/switches/index288328.shtml",
         "打开的标题是新格林耐特S3526，不是华为 LS-S3526C。没有猜成 S3526，也没有抄口数。"),
]
IDS = [row["standard_id"] for row in ROWS]


def check_lists() -> None:
    if len(ROWS) != 50 or len({row["standard_id"] for row in ROWS}) != 50:
        raise RuntimeError("count")
    urls = [row["url"] for row in ROWS]
    shared = "https://detail.zol.com.cn/switches/index66312.shtml"
    extras = [url for url in urls if urls.count(url) > 1 and url != shared]
    if extras or urls.count(shared) != 2:
        raise RuntimeError("links")
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 9, "三方": 1, "并入别名": 1, "仍未找到": 39}:
        raise RuntimeError(counts)
    if any("电源功率没有写" in value for row in ROWS for _, _, value in row["fields"]):
        raise RuntimeError("empty power")
    if any("1U" in (row.get("summary") or "") for row in ROWS):
        raise RuntimeError("u")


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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46416:
        raise RuntimeError("spec id")
    prices = {}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HW or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    dump_database()
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    for row in ROWS:
        if row["disposition"] != "并入别名":
            continue
        extra = one(db, row["standard_id"])
        base = one(db, row["target_id"])
        current = base.alias or ""
        if row["model"] not in [part.strip() for part in current.split(";") if part.strip()]:
            base.alias = f"{current}; {row['model']}" if current else row["model"]
        extra.is_archived = True
        extra.archive_reason = f"并入 {base.model}（{base.standard_id}）。{row['basis']}"
        extra.source_url = row["url"]
    db.flush()
    for row in ROWS:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if item.template_id != template_id or item.original_price != original_price:
            raise RuntimeError(row["standard_id"])
        if float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
        if row["disposition"] == "并入别名":
            if not item.is_archived or item.spec_product_id or row["model"] not in (one(db, row["target_id"]).alias or ""):
                raise RuntimeError(row["standard_id"])
        elif row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46416:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        expected_alias = (f"{alias}; S3050" if alias else "S3050") if row["standard_id"] == "NET-03457" else alias
        if row["disposition"] != "并入别名" and item.alias != expected_alias:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, third_sheet, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["并入别名"]
    if detail.max_row != 2668 or detail.cell(2668, 2).value != "NET-03397":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if wb["待核"].max_row != 214 or third_sheet.max_row != 426 or alias.max_row != 34:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = alias_added = 0
    for row in ROWS:
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        alias_written = row["model"] if row["disposition"] == "并入别名" else ""
        values = [
            "网络", row["standard_id"], HW, row["model"], row["disposition"], row.get("target") or row["model"], alias_written,
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written or row["disposition"] == "并入别名" else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            third_row = third_sheet.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_sheet, third_row, col, cell)
        elif row["disposition"] == "并入别名":
            alias_added += 1
            alias_row = alias.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["model"], row["target"], row["target_id"], row["model"], row["basis"]], 1):
                _put(alias, alias_row, col, cell)
    if detail.max_row != 2718 or detail.cell(2668, 2).value != "NET-03397" or detail.cell(2669, 2).value != "NET-03398" or detail.cell(2718, 2).value != "NET-03486":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if third_added != 1 or alias_added != 1 or third_sheet.max_row != 427 or alias.max_row != 35 or wb["待核"].max_row != 214:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    alias.auto_filter.ref = f"A1:G{alias.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 9，系列级参数 0，三方 1，仍未找到 39，待核 0，并入别名 1。S3050 并入 Quidway S3050。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 9, 0, 1, 39, 0, 1)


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

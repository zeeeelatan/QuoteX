"""追加这一段华为交换机。只写标题点名该型号的那一节。"""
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
BATCH = "网络规格补采20261216-b51"
HW = "华为/HUAWEI"
DOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1000063010"
S12710 = "https://support.huawei.com/enterprise/zh/doc/EDOC1000047465/e551c79c"
S12712 = "https://support.huawei.com/enterprise/zh/doc/EDOC1000047465/fd4b318e"
STRUCT = DOC + "/409f6062"
CE = "https://support.huawei.com/enterprise/zh/doc/EDOC1000013819/c573b257"
LNAV = DOC + "/dea31b72"
SNAV = DOC + "/26f747a9"


def exact(standard_id, model, url, summary, basis, fields, rack=None):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "硬件描述标题是该型号。",
    }


def series(standard_id, model, url, summary, basis):
    return {
        "standard_id": standard_id, "model": model, "disposition": "系列级参数", "url": url,
        "summary": summary, "basis": basis, "fields": [("说明", "范围", summary)], "rack": None,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/系列级参数", "note": "系列页，没有写入某一款的口数。",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


def power_only(standard_id, model, url, watts, size):
    return exact(
        standard_id, model, url,
        f"最大功耗{watts}；外形高43.6毫米，手册没有写U",
        f"小节标题是 {model}。规格表写了最大功耗{watts}和外形{size}。这一节没有写口数，没有按型号名猜。43.6毫米没有写成U。",
        [("电源", "功耗", f"最大功耗{watts}"), ("结构", "外形", size)],
    )


WRITTEN = [
    exact("NET-03226", "S12710", S12710,
          "机箱高度15U；业务板槽位10个，交换网板槽位2个，主控板槽位2个；满配最大功耗4644瓦",
          "小节标题是 S12710。设备高15U。业务板槽位10个，交换网板槽位2个，主控板槽位2个。部件编码02114860，满配最大功耗4644瓦。端口随板卡。没有抄 S12704 的4个业务槽，也没有抄 S12708 的5234瓦。",
          [("结构", "高度", "机箱高度15U"),
           ("结构", "槽位", "业务板槽位10个，交换网板槽位2个，主控板槽位2个"),
           ("电源", "功耗", "满配最大功耗4644瓦")],
          15.0),
    exact("NET-03227", "S12712", S12712,
          "机箱高度19U；业务板槽位12个，交换网板槽位4个，主控板槽位2个；满配最大功耗6790瓦",
          "小节标题是 S12712。设备高19U。业务板槽位12个，交换网板槽位4个，主控板槽位2个。部件编码02114180，满配最大功耗6790瓦。端口随板卡。没有按12猜，没有抄 S12710。",
          [("结构", "高度", "机箱高度19U"),
           ("结构", "槽位", "业务板槽位12个，交换网板槽位4个，主控板槽位2个"),
           ("电源", "功耗", "满配最大功耗6790瓦")],
          19.0),
    power_only("NET-03231", "S1700-16R", DOC + "/80c6422", "7.6瓦", "442.0×220.0×43.6毫米"),
    power_only("NET-03233", "S1700-24-AC", DOC + "/e602050e", "3.9瓦", "320.0×208.0×43.6毫米"),
    power_only("NET-03234", "S1700-24GR", DOC + "/9668f181", "14.2瓦", "442.0×220.0×43.6毫米"),
    power_only("NET-03236", "S1700-24R", DOC + "/786690ad", "10.6瓦", "442.0×220.0×43.6毫米"),
    power_only("NET-03238", "S1700-26R-2T", DOC + "/e16fc117", "8.7瓦", "442.0×220.0×43.6毫米"),
    power_only("NET-03244", "S1700-28GR-4X", DOC + "/757b9067", "24.8瓦", "442.0×220.0×43.6毫米"),
    series("NET-03252", "S1700-Switch", STRUCT,
           "S1700 各款口数和功耗不同，没有写入某一款",
           "硬件结构页把无管理型、管理型、S1720、S1730S 分成多组。这一行只保留系列共有的范围，没有写某一款的口数或功耗。"),
    exact("NET-03253", "S1720-10GF-2P", DOC + "/76e5f62c",
          "8个千兆电口，2个千兆光口；不支持PoE；最大功耗11.86瓦",
          "小节标题是 S1720-10GF-2P。外观写了8个千兆电口和2个千兆光口。规格表写不支持PoE，最大功耗11.86瓦。没有抄 PWR 款。43.6毫米没有写成U。",
          [("接口", "端口", "8个千兆电口，2个千兆光口，不支持PoE"), ("电源", "功耗", "最大功耗11.86瓦")]),
    exact("NET-03254", "S1720-10GF-PWR-2P", DOC + "/1e2c6ba",
          "8个PoE+千兆电口，2个千兆光口；不用PoE时最大功耗14.63瓦，PoE满载159.2瓦",
          "小节标题是 S1720-10GF-PWR-2P。外观写了8个PoE+千兆电口和2个千兆光口。不用PoE最大功耗14.63瓦，PoE满载159.2瓦。没有抄不带PWR的那一款。",
          [("接口", "端口", "8个PoE+千兆电口，2个千兆光口"), ("电源", "功耗", "不用PoE时最大功耗14.63瓦，PoE满载159.2瓦")]),
    exact("NET-03259", "S1720-20GFR-4TP", DOC + "/50321d08",
          "16个千兆电口，2个千兆光口，2个Combo口；不支持PoE；最大功耗20.7瓦",
          "小节标题是 S1720-20GFR-4TP。外观写了16个千兆电口、2个千兆光口和2个Combo口。不支持PoE，最大功耗20.7瓦。没有抄4P。",
          [("接口", "端口", "16个千兆电口，2个千兆光口，2个Combo口，不支持PoE"), ("电源", "功耗", "最大功耗20.7瓦")]),
    exact("NET-03260", "S1720-28GFR-4P", DOC + "/915ddb2b",
          "24个千兆电口，4个千兆光口；不支持PoE；最大功耗20.2瓦",
          "小节标题是 S1720-28GFR-4P。外观写了24个千兆电口和4个千兆光口。规格表写不支持PoE，最大功耗20.2瓦。没有抄4TP或4X。",
          [("接口", "端口", "24个千兆电口，4个千兆光口，不支持PoE"), ("电源", "功耗", "最大功耗20.2瓦")]),
    exact("NET-03273", "S1720-52GFR-4P", DOC + "/4f868267",
          "48个千兆电口，4个千兆光口；不支持PoE；最大功耗47.3瓦",
          "小节标题是 S1720-52GFR-4P。外观写了48个千兆电口和4个千兆光口。不支持PoE，最大功耗47.3瓦。没有抄28口那一款。",
          [("接口", "端口", "48个千兆电口，4个千兆光口，不支持PoE"), ("电源", "功耗", "最大功耗47.3瓦")]),
    exact("NET-03283", "S1720X-16XWR-E", DOC + "/e881638f",
          "16个万兆SFP+光口；不支持PoE；最大功耗63.1瓦",
          "小节标题同时是 S1720X-16XWR 和 S1720X-16XWR-E，并写明硬件结构相同。16个万兆光口，最大功耗63.1瓦，部件编码98010760。没有抄32口。",
          [("接口", "端口", "16个万兆SFP+光口，不支持PoE"), ("电源", "功耗", "最大功耗63.1瓦")]),
    exact("NET-03284", "S1720X-32XWR-E", DOC + "/71883235",
          "32个万兆SFP+光口；不支持PoE；最大功耗103.6瓦",
          "小节标题同时是 S1720X-32XWR 和 S1720X-32XWR-E，并写明硬件结构相同。32个万兆光口，最大功耗103.6瓦，部件编码98010761。没有抄16口。",
          [("接口", "端口", "32个万兆SFP+光口，不支持PoE"), ("电源", "功耗", "最大功耗103.6瓦")]),
    exact("NET-03289", "S1730S-H24T4S-A", DOC + "/569db326",
          "24个千兆电口，4个千兆光口；不支持PoE；最大功耗34瓦",
          "小节标题是 S1730S-H24T4S-A。外观写了24个千兆电口和4个千兆光口。不支持PoE，最大功耗34瓦。没有抄48口。",
          [("接口", "端口", "24个千兆电口，4个千兆光口，不支持PoE"), ("电源", "功耗", "最大功耗34瓦")]),
    exact("NET-03290", "S1730S-H48T4S-A", DOC + "/219a83b0",
          "48个千兆电口，4个千兆光口；不支持PoE；最大功耗53瓦",
          "小节标题是 S1730S-H48T4S-A。外观写了48个千兆电口和4个千兆光口。不支持PoE，最大功耗53瓦。没有抄24口。",
          [("接口", "端口", "48个千兆电口，4个千兆光口，不支持PoE"), ("电源", "功耗", "最大功耗53瓦")]),
    series("NET-03291", "S1730S-L", STRUCT,
           "S1730S-L 各款口数和功耗不同，没有写入某一款",
           "硬件结构页把 S1730S-L 单独成组。这一行没有写某一款的口数或功耗。"),
    exact("NET-03295", "S1730S-L16P-MA", DOC + "/dea31b72",
          "16个PoE+千兆电口；不用PoE时最大功耗15瓦，PoE满载146瓦",
          "小节标题是 S1730S-L16P-MA。外观写了16个PoE+千兆电口。不用PoE最大功耗15瓦，PoE满载146瓦。没有抄不带P的型号，也没有抄24口。",
          [("接口", "端口", "16个PoE+千兆电口"), ("电源", "功耗", "不用PoE时最大功耗15瓦，PoE满载146瓦")]),
    exact("NET-03306", "S1730S-L24P-MA", DOC + "/d7155759",
          "24个PoE+千兆电口；不用PoE时最大功耗34瓦，PoE满载418瓦",
          "小节标题是 S1730S-L24P-MA。外观写了24个PoE+千兆电口。不用PoE最大功耗34瓦，PoE满载418瓦。没有抄16口。",
          [("接口", "端口", "24个PoE+千兆电口"), ("电源", "功耗", "不用PoE时最大功耗34瓦，PoE满载418瓦")]),
    exact("NET-03316", "S1730S-L4P4T-MA", DOC + "/d9cedf6b",
          "4个PoE+千兆电口，4个千兆电口；不用PoE时最大功耗10瓦，PoE满载144瓦",
          "小节标题是 S1730S-L4P4T-MA。外观写了4个PoE+千兆电口和4个千兆电口。不用PoE最大功耗10瓦，PoE满载144瓦。没有抄8口。",
          [("接口", "端口", "4个PoE+千兆电口，4个千兆电口"), ("电源", "功耗", "不用PoE时最大功耗10瓦，PoE满载144瓦")]),
    exact("NET-03322", "S1730S-L8P-MA", DOC + "/508d4b96",
          "8个PoE+千兆电口；不用PoE时最大功耗10瓦，PoE满载143瓦",
          "小节标题是 S1730S-L8P-MA。外观写了8个PoE+千兆电口。不用PoE最大功耗10瓦，PoE满载143瓦。没有抄 A1 或 4P4T。",
          [("接口", "端口", "8个PoE+千兆电口"), ("电源", "功耗", "不用PoE时最大功耗10瓦，PoE满载143瓦")]),
    series("NET-03326", "S1730S-S", STRUCT,
           "S1730S-S 各款口数和功耗不同，没有写入某一款",
           "硬件结构页把 S1730S-S 单独成组。这一行没有写某一款的口数或功耗。"),
    exact("NET-03330", "S1730S-S24P4S-MA", DOC + "/26f747a9",
          "24个PoE+千兆电口，4个千兆光口；不用PoE时最大功耗53瓦，PoE满载451瓦",
          "小节标题是 S1730S-S24P4S-MA。外观写了24个PoE+千兆电口和4个千兆光口。不用PoE最大功耗53瓦，PoE满载451瓦。没有抄 A2 或 4X。",
          [("接口", "端口", "24个PoE+千兆电口，4个千兆光口"), ("电源", "功耗", "不用PoE时最大功耗53瓦，PoE满载451瓦")]),
]
UNWRITTEN = [
    miss("NET-03228", "S12804S", CE, "打开的机框分类标题是 CE12804S，不是 S12804S。没有抄 CloudEngine，也没有抄 S12700。"),
    miss("NET-03229", "S12808", CE, "打开的机框分类标题是 CE12808S，不是 S12808。没有抄 CloudEngine，也没有抄 S12712。"),
    miss("NET-03232", "S1700-16R-AC", DOC + "/80c6422", "打开的小节标题是 S1700-16R，不是 S1700-16R-AC。没有抄 7.6 瓦。"),
    miss("NET-03235", "S1700-24GR-AC", DOC + "/9668f181", "打开的小节标题是 S1700-24GR，不是 S1700-24GR-AC。没有抄 14.2 瓦。"),
    miss("NET-03237", "S1700-24R-AC", DOC + "/786690ad", "打开的小节标题是 S1700-24R，不是 S1700-24R-AC。没有抄 10.6 瓦。"),
    miss("NET-03239", "S1700-26R-2T-AC", DOC + "/e16fc117", "打开的小节标题是 S1700-26R-2T，不是 S1700-26R-2T-AC。没有抄 8.7 瓦。"),
    miss("NET-03247", "S1700-52GR-4X", DOC + "/757b9067", "目录列出 S1700-52GR-4X。打开的小节标题是 S1700-28GR-4X，没有抄 24.8 瓦。"),
    miss("NET-03292", "S1730S-L16F-A", LNAV, "S1730S-L 这一组列出的型号没有 S1730S-L16F-A。打开的是 L16P-MA，没有抄 16 个 PoE 口。"),
    miss("NET-03293", "S1730S-L16FR-A", LNAV, "S1730S-L 这一组没有标题是 S1730S-L16FR-A 的小节。没有抄 L16P-MA。"),
    miss("NET-03296", "S1730S-L16PR-A", LNAV, "打开的小节标题是 S1730S-L16P-MA，不是 S1730S-L16PR-A。没有抄。"),
    miss("NET-03301", "S1730S-L16TR-A", LNAV, "这一组列出的是 S1730S-L24TR-A，没有 S1730S-L16TR-A。没有抄 24 口。"),
    miss("NET-03302", "S1730S-L16TR-A2", LNAV, "这一组没有标题是 S1730S-L16TR-A2 的小节。没有抄 L16TR-A。"),
    miss("NET-03303", "S1730S-L24F-A", LNAV, "这一组没有标题是 S1730S-L24F-A 的小节。没有抄 L24P-MA。"),
    miss("NET-03304", "S1730S-L24FR-A", LNAV, "这一组没有标题是 S1730S-L24FR-A 的小节。没有抄 L24P-MA。"),
    miss("NET-03307", "S1730S-L24PR-A", DOC + "/d7155759", "打开的小节标题是 S1730S-L24P-MA，不是 S1730S-L24PR-A。没有抄 24 个 PoE 口。"),
    miss("NET-03317", "S1730S-L4P-A", DOC + "/d9cedf6b", "打开的小节标题是 S1730S-L4P4T-MA，不是 S1730S-L4P-A。没有抄。"),
    miss("NET-03318", "S1730S-L8F-A", LNAV, "这一组没有标题是 S1730S-L8F-A 的小节。没有抄 L8P-MA。"),
    miss("NET-03319", "S1730S-L8P1T-A", LNAV, "这一组列出的是 S1730S-L8P2T-BUA，没有 S1730S-L8P1T-A。没有抄。"),
    miss("NET-03321", "S1730S-L8P-A1", DOC + "/508d4b96", "打开的小节标题是 S1730S-L8P-MA，不是 S1730S-L8P-A1。没有抄 8 个 PoE 口。"),
    miss("NET-03329", "S1730S-S24P4S-A2", SNAV, "打开的小节标题是 S1730S-S24P4S-MA。同组没有 A2。没有抄 MA 的口数。"),
    miss("NET-03331", "S1730S-S24P4X-A2", SNAV, "同组列出的是 S1730S-S24T4X-A，没有 S1730S-S24P4X-A2。没有抄 4S。"),
    miss("NET-03335", "S1730S-S24T4S-QA2", SNAV, "同组列出的是 S1730S-S24T4S-A 和 MA，没有 QA2。没有抄。"),
    miss("NET-03338", "S1730S-S24T4X-QA2", SNAV, "同组列出的是 S1730S-S24T4X-A，没有 QA2。没有抄。"),
    miss("NET-03339", "S1730S-28P-AC-H", DOC + "/569db326", "S1730S-H 这一组只有 H24T4S-A 和 H48T4S-A，没有 S1730S-28P-AC-H。没有抄。"),
    miss("NET-03340", "S1730S-52P-AC-H", DOC + "/219a83b0", "打开的小节标题是 S1730S-H48T4S-A，不是 S1730S-52P-AC-H。没有抄 48 个电口。"),
]
TARGETS = UNWRITTEN + WRITTEN
IDS = [
    "NET-03226", "NET-03227", "NET-03228", "NET-03229", "NET-03231", "NET-03232", "NET-03233", "NET-03234",
    "NET-03235", "NET-03236", "NET-03237", "NET-03238", "NET-03239", "NET-03244", "NET-03247", "NET-03252",
    "NET-03253", "NET-03254", "NET-03259", "NET-03260", "NET-03273", "NET-03283", "NET-03284", "NET-03289",
    "NET-03290", "NET-03291", "NET-03292", "NET-03293", "NET-03295", "NET-03296", "NET-03301", "NET-03302",
    "NET-03303", "NET-03304", "NET-03306", "NET-03307", "NET-03316", "NET-03317", "NET-03318", "NET-03319",
    "NET-03321", "NET-03322", "NET-03326", "NET-03329", "NET-03330", "NET-03331", "NET-03335", "NET-03338",
    "NET-03339", "NET-03340",
]


def blob(row):
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    if [row["standard_id"] for row in sorted(TARGETS, key=lambda item: item["standard_id"])] != IDS:
        raise RuntimeError("ids")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 22, "系列级参数": 3, "仍未找到": 25}:
        raise RuntimeError(counts)
    left = blob(WRITTEN[0])
    right = blob(WRITTEN[1])
    if "19U" in left or "6790" in left or "12个" in left or "5234" in left or "2550" in left:
        raise RuntimeError("copied10")
    if "4644" in right or "10个业务" in right or "15U" in right or "2550" in right:
        raise RuntimeError("copied12")
    plain = blob(next(row for row in WRITTEN if row["standard_id"] == "NET-03253"))
    poe = blob(next(row for row in WRITTEN if row["standard_id"] == "NET-03254"))
    if "PoE+" in plain or "159.2" in plain or "11.86" in poe:
        raise RuntimeError("poe")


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
    for row in TARGETS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HW or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    old4, old8 = one(db, "NET-03224"), one(db, "NET-03225")
    if old4.spec_product_id != 46356 or float(old4.rack_units or 0) != 10 or old8.spec_product_id != 46357 or float(old8.rack_units or 0) != 15:
        raise RuntimeError("S127")
    kept = (old4.spec_summary, old8.spec_summary)
    dump_database()
    for row in WRITTEN:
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
        if row["rack"] is not None:
            item.rack_units = row["rack"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
        db.flush()
        fresh = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if fresh.template_id != template_id or fresh.original_price != original_price or fresh.alias != alias:
            raise RuntimeError(row["standard_id"])
        expected_rack = row["rack"] if row["rack"] is not None else old_rack
        if float(fresh.rack_units or 0) != float(expected_rack or 0) or fresh.downlink_ports or fresh.uplink_ports or fresh.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, _alias = prices[row["standard_id"]]
        if item.spec_product_id or item.original_price != original_price or float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
    if (one(db, "NET-03224").spec_summary, one(db, "NET-03225").spec_summary) != kept:
        raise RuntimeError("S127 changed")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params = wb["明细"], wb["参数明细"]
    if detail.max_row != 2568 or detail.cell(2568, 2).value != "NET-03225" or detail.cell(2568, 5).value != "完全匹配":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if wb["待核"].max_row != 211 or wb["三方来源"].max_row != 408 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    by_id = {row["standard_id"]: row for row in TARGETS}
    for standard_id in IDS:
        row = by_id[standard_id]
        if standard_id in existing:
            raise SystemExit(standard_id)
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", standard_id, HW, row["model"], row["disposition"], row["model"], "",
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", standard_id, HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
    if detail.max_row != 2618 or detail.cell(2568, 2).value != "NET-03225" or detail.cell(2569, 2).value != "NET-03226" or detail.cell(2618, 2).value != "NET-03340":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if wb["待核"].max_row != 211 or wb["三方来源"].max_row != 408 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-03226 至 NET-03340 这 50 条：完全匹配 22，系列级参数 3，三方 0，仍未找到 25，待核 0，并入别名 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 22, 3, 0, 25, 0, 0)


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

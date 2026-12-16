"""补 NET-03059 到 NET-03112 里还没有规格页的 50 条。

跳过已有规格的 NE40E-X16A、NE40E-X3A、NE40E-X8A、NE8000 M8。
不改 NET-03059 之前的行，也不把某一款机箱的槽位写到系列名上。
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
BATCH = "网络规格补采20261216-b48"
HW = "华为/HUAWEI"
NE20 = "https://support.huawei.com/enterprise/en/doc/EDOC1100264767"
NE40 = "https://support.huawei.com/enterprise/en/doc/EDOC1100383693/a182232/chassis"
NE5K = "https://support.huawei.com/enterprise/en/doc/EDOC1100560109/13e7e780/chassis"
NE5K_CLUSTER = "https://support.huawei.com/enterprise/en/doc/EDOC1100560109/9573b0dc/ne5000e-cluster"
NE5K_CCC = "https://support.huawei.com/enterprise/en/doc/EDOC1100560109/458dcc5e/chassis"
XDOC = "https://support.huawei.com/enterprise/en/doc/EDOC1100382343/87d25189/chassis"
MDOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1100518179/"
MIDX = MDOC + "61857a8f"
SKIPPED = {
    "NET-03076": 41496,
    "NET-03079": 41513,
    "NET-03081": 41507,
    "NET-03101": 41533,
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def exact(standard_id, model, url, summary, basis, fields, rack=None):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "官网硬件描述点名该型号。",
    }


def series(standard_id, model, url, basis):
    summary = "系列页，各款槽位不同，没有写入某一款的槽位"
    return {
        "standard_id": standard_id, "model": model, "disposition": "系列级参数", "url": url,
        "summary": summary, "basis": basis, "fields": rows(("说明", "系列", summary)), "rack": None,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/系列页", "note": "系列页，没有挑其中一款的槽位。",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


def pending(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": [], "rack": None}


def search(model: str) -> str:
    return (
        "https://support.huawei.com/enterprisesearch/#/index?keyword="
        + model.replace(" ", "%20")
        + "&lang=zh&searchType=searchAll"
    )


WRITTEN = [
    series("NET-03059", "NE20E", NE20,
           "已打开《NE20E Hardware Guide》机箱章。下面是 S16、S16A、S2E、S2F、S4、S8、S8A，高度并不相同，没有挑一款的槽位写到系列名上。"),
    exact("NET-03060", "NE20E-S16", NE20,
          "业务槽16个；机箱高度8U；直流NSP-240典型636瓦、交流694瓦，直流NSP-480典型1061瓦、交流1101瓦",
          "硬件指南小节标题是 NE20E-S16，只有一个订货号，高度8U，业务槽16个。直流和交流功耗写在同一张表里。端口取决于板卡，没有写固定口数。没有抄 NE20E-S16A。",
          rows(("结构", "槽位", "业务槽16个"),
               ("结构", "高度", "机箱高度8U"),
               ("电源", "功耗", "直流NSP-240典型636瓦、交流694瓦，直流NSP-480典型1061瓦、交流1101瓦")),
          rack=8.0),
    exact("NET-03061", "NE20E-S16A", NE20,
          "业务槽16个；机箱高度8U；直流NSP-240典型696瓦、交流706瓦，直流NSP-480典型1072瓦、交流1112瓦，直流NSP-1T典型1197瓦、交流1252瓦",
          "硬件指南小节标题是 NE20E-S16A。两个订货号都是高度8U、业务槽16个，功耗行一致。没有抄 NE20E-S16。",
          rows(("结构", "槽位", "业务槽16个"),
               ("结构", "高度", "机箱高度8U"),
               ("电源", "功耗", "直流NSP-240典型696瓦、交流706瓦，直流NSP-480典型1072瓦、交流1112瓦，直流NSP-1T典型1197瓦、交流1252瓦")),
          rack=8.0),
    exact("NET-03062", "NE20E-S2E", NE20,
          "业务槽2个，另有固定接口槽；机箱高度2U；直流典型195瓦，交流典型219瓦",
          "硬件指南小节标题是 NE20E-S2E，只有一个订货号。固定接口槽没有写出端口类型，没有按停产清单补口数。没有抄 NE20E-S2F。",
          rows(("结构", "槽位", "业务槽2个，另有固定接口槽"),
               ("结构", "高度", "机箱高度2U"),
               ("电源", "功耗", "直流典型195瓦，交流典型219瓦")),
          rack=2.0),
    exact("NET-03063", "NE20E-S2F", NE20,
          "业务槽2个，另有固定接口槽；机箱高度2U；直流典型309瓦，交流典型335瓦",
          "硬件指南小节标题是 NE20E-S2F，只有一个订货号。没有抄 NE20E-S2E 的功耗。",
          rows(("结构", "槽位", "业务槽2个，另有固定接口槽"),
               ("结构", "高度", "机箱高度2U"),
               ("电源", "功耗", "直流典型309瓦，交流典型335瓦")),
          rack=2.0),
    series("NET-03069", "NE40E", NE40,
           "已打开《NE40E Hardware Description》机箱目录，下面是 NE40E-X3A、NE40E-X8A、NE40E-X16A。高度不同，没有挑一款写到系列名上，也没有改那三台已有规格。"),
    series("NET-03084", "NE5000E", NE5K,
           "已打开《NE5000E Hardware Description》。单机、集群和 CCC 分成不同章节，没有把 NE5000E-20 的高度写到系列名上。"),
    exact("NET-03091", "NE5000E-20", NE5K,
          "机箱高度49.5U",
          "小节标题是 NE5000E-20。两个订货号的机箱高度都是49.5U。端口取决于板卡，没有按型号里的20写槽位数，也没有写功耗。没有抄集群页。",
          rows(("结构", "高度", "机箱高度49.5U")),
          rack=49.5),
    exact("NET-03108", "NE8000 X8", XDOC,
          "LPU槽8个；机箱高度15.8U；LPUI-4T满配时典型功耗10256瓦",
          "同一页里标题是 NetEngine 8000 X8 的那一节。四个订货号都是15.8U，典型功耗都是10256瓦。端口取决于板卡，没有写固定口数。没有抄 X4 的9.8U。",
          rows(("结构", "槽位", "LPU槽8个"),
               ("结构", "高度", "机箱高度15.8U"),
               ("电源", "功耗", "LPUI-4T满配时典型功耗10256瓦")),
          rack=15.8),
]
UNWRITTEN = [
    pending("NET-03064", "NE20E-S4", NE20, "同一节两个订货号机箱高度分别是4U和3U，对不上，整行待核，不写库。"),
    pending("NET-03065", "NE20E-S8", NE20, "同一节两个订货号机箱高度分别是5U和6U，对不上，整行待核，不写库。"),
    pending("NET-03066", "NE20E-S8A", NE20, "同一节订货号机箱高度分别是5U和6U，对不上，整行待核，不写库。"),
    miss("NET-03067", "NE20E-X6", NE20, "已打开《NE20E Hardware Guide》机箱章，目录只有 S16、S16A、S2E、S2F、S4、S8、S8A，没有标题是 NE20E-X6 的那一节。没有按型号名猜槽位数。"),
    miss("NET-03068", "NE40E - X8A - H", NE40, "已打开 NE40E 机箱目录，下面是 X3A、X8A、X16A，没有写成 NE40E-X8A-H 的硬件描述。没有改名，也没有抄已有的 NE40E-X8A。"),
    miss("NET-03070", "NE40E-F1A-14H24Q", NE40, "已打开 NE40E 机箱目录，没有标题是 NE40E-F1A-14H24Q 的那一节。没有按 14H24Q 猜口数，也没有抄 NE8000 F1A-8H20Q。"),
    miss("NET-03071", "NE40E-M16A", NE40, "已打开 NE40E 机箱目录，没有标题是 NE40E-M16A 的那一节。没有抄 NE40E-X16A。"),
    miss("NET-03072", "NE40E-M2K", NE40, "已打开 NE40E 机箱目录，没有标题是 NE40E-M2K 的那一节。没有抄 NE40E-M2K-B。"),
    miss("NET-03073", "NE40E-M2K-B", NE40, "已打开 NE40E 机箱目录，没有标题是 NE40E-M2K-B 的那一节。没有抄 NE40E-M2K。"),
    miss("NET-03074", "NE40E-M8A", NE40, "已打开 NE40E 机箱目录，没有标题是 NE40E-M8A 的那一节。没有抄已有的 NE40E-X8A。"),
    miss("NET-03075", "NE40E-X16", NE40, "已打开 NE40E 机箱目录，点名的是 NE40E-X16A，没有标题是 NE40E-X16 的那一节。没有抄已有的 NE40E-X16A。"),
    miss("NET-03077", "NE40E-X16C", NE40, "已打开 NE40E 机箱目录，没有标题是 NE40E-X16C 的那一节。没有抄 NE40E-X16A。"),
    miss("NET-03078", "NE40E-X3", NE40, "已打开 NE40E 机箱目录，点名的是 NE40E-X3A，没有标题是 NE40E-X3 的那一节。没有抄已有的 NE40E-X3A。"),
    miss("NET-03080", "NE40E-X8", NE40, "已打开 NE40E 机箱目录，点名的是 NE40E-X8A，没有标题是 NE40E-X8 的那一节。没有抄已有的 NE40E-X8A，也没有抄 NE5000E。"),
    miss("NET-03082", "NE40E-X8AK", NE40, "已打开 NE40E 机箱目录，没有标题是 NE40E-X8AK 的那一节。没有抄 NE40E-X8A。"),
    miss("NET-03083", "NE40E-X8C", NE40, "已打开 NE40E 机箱目录，没有标题是 NE40E-X8C 的那一节。没有抄 NE40E-X8A。"),
    miss("NET-03085", "NE5000E 1+4", NE5K_CLUSTER, "已打开集群硬件描述，标题是 CCC-0 和 CCC-2，没有标题是 NE5000E 1+4 的那一节。没有把 1 和 4 当成槽位数，也没有抄 NE5000E-20。"),
    miss("NET-03086", "NE5000E 2+4", NE5K_CLUSTER, "已打开同一份集群硬件描述，没有标题是 NE5000E 2+4 的那一节。没有把 2 和 4 当成槽位数。"),
    miss("NET-03087", "NE5000E 2+8", NE5K_CLUSTER, "已打开同一份集群硬件描述，没有标题是 NE5000E 2+8 的那一节。没有把 2 和 8 当成槽位数。"),
    miss("NET-03088", "NE5000E CCC", NE5K_CCC, "已打开 CCC 机箱目录，点名的是 NE5000E CCC-A，没有标题是 NE5000E CCC 的技术指标。没有抄 CCC-A。"),
    miss("NET-03089", "NE5000E - X8 - H", NE5K, "已打开 NE5000E-20 那一节，没有写成 NE5000E-X8-H 的硬件描述。没有改名，也没有抄 NE40E-X8。"),
    miss("NET-03090", "NE5000E CCCA", NE5K_CCC, "已打开 CCC 机箱目录，点名的是 NE5000E CCC-A，没有标题是 NE5000E CCCA 的那一节。没有抄 CCC-A。"),
    miss("NET-03092", "NE5000E-X16A", NE5K, "已打开 NE5000E-20 那一节，没有标题是 NE5000E-X16A 的硬件描述。没有抄 NE40E-X16A，也没有抄 NE5000E-20 的高度。"),
    miss("NET-03093", "NE8000 F1A-8H20Q", MIDX, "已打开 NetEngine 8000 M 机箱目录，列出的是 M4、M8、M14、M8K、M14K，没有标题是 NE8000 F1A-8H20Q 的那一节。没有按 8H20Q 猜口数。"),
    pending("NET-03094", "NE8000 M14", MDOC + "f446cf6d", "小节标题是 NetEngine 8000 M14。四个订货号高度都是5U，典型功耗分别是905.6瓦、968.36瓦和485.59瓦，对不上，整行待核，不写库。额定输出功率没有当成整机功耗。没有抄已有的 M8。"),
    miss("NET-03095", "NE8000 M14K", MDOC + "fb2cbf", "已打开标题是 NetEngine 8000 M14K 的一节，摘录没有列出各订货号都一致的功耗，没有写入。没有抄 M14，也没有抄 M8。"),
    miss("NET-03096", "NE8000 M1A", MIDX, "已打开 NetEngine 8000 M 机箱目录，没有标题是 NE8000 M1A 的那一节。没有抄 M1 或 M8。"),
    miss("NET-03097", "NE8000 M1C", MIDX, "已打开同一份机箱目录，没有标题是 NE8000 M1C 的那一节。"),
    miss("NET-03098", "NE8000 M1D", MIDX, "已打开同一份机箱目录，没有标题是 NE8000 M1D 的那一节。"),
    miss("NET-03099", "NE8000 M6", MIDX, "已打开同一份机箱目录，没有标题是 NE8000 M6 的那一节。没有抄 M6K，也没有按型号名猜槽位数。"),
    miss("NET-03100", "NE8000 M6K", MIDX, "已打开同一份机箱目录，没有标题是 NE8000 M6K 的那一节。没有抄 M6。"),
    miss("NET-03102", "NE8000 M1", MIDX, "已打开同一份机箱目录，没有标题是 NE8000 M1 的那一节。没有抄 M1A。"),
    miss("NET-03103", "NE8000 M10", MIDX, "已打开同一份机箱目录，没有标题是 NE8000 M10 的那一节。"),
    miss("NET-03104", "NE8000 M2", MIDX, "已打开同一份机箱目录，没有标题是 NE8000 M2 的那一节。"),
    pending("NET-03105", "NE8000 M4", MDOC + "ed7ab88b", "小节标题是 NetEngine 8000 M4。四个订货号高度都是2U，典型功耗分别是283.4瓦和305.1瓦，槽位也分直流1至4和交流2、4，对不上，整行待核，不写库。没有抄 M8。"),
    pending("NET-03106", "NE8000 M8K", MDOC + "e53e1889", "小节标题是 NetEngine 8000 M8K。两个订货号高度都是3U，典型功耗分别是413.20瓦和441.84瓦，对不上，整行待核，不写库。额定输出功率没有当成整机功耗。没有抄已有的 M8。"),
    pending("NET-03107", "NE8000 X4", XDOC, "同一页里标题是 NetEngine 8000 X4 的那一节。四个订货号高度都是9.8U，典型功耗分别是5340瓦和5240瓦，对不上，整行待核，不写库。没有抄 X8。"),
    miss("NET-03109", "NE80E", search("NE80E"), "按型号检索后，没有标题是 NE80E 的硬件描述。没有抄 NE8000 或 NE40E 的机箱。"),
    miss("NET-03110", "NE9000-20", search("NE9000-20"), "按型号检索后，没有标题是 NE9000-20 的硬件描述。没有按型号里的20猜槽位数，也没有抄 NE9000-8。"),
    miss("NET-03111", "NE9000-8", search("NE9000-8"), "按型号检索后，没有标题是 NE9000-8 的硬件描述。没有按型号里的8猜槽位数，也没有抄 NE9000-20。"),
    miss("NET-03112", "OptiX 155/622H", search("OptiX 155/622H"), "按型号检索后，没有标题是 OptiX 155/622H 的硬件描述。没有把 155 或 622 当成端口数，也没有抄任何 NE 机箱。"),
]
TARGETS = WRITTEN + UNWRITTEN


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    if len(ids) != 50 or len(ids) != len(set(ids)):
        raise RuntimeError("ids")
    expected = {f"NET-{number:05d}" for number in range(3059, 3113)} - set(SKIPPED)
    if set(ids) != expected:
        raise RuntimeError(set(ids) ^ expected)
    by = {row["standard_id"]: blob(row) for row in TARGETS}
    if "636瓦" not in by["NET-03060"] or "业务槽16个" not in by["NET-03060"] or "机箱高度8U" not in by["NET-03060"] or "696瓦" in by["NET-03060"]:
        raise RuntimeError("S16")
    if "696瓦" not in by["NET-03061"] or "636瓦" in by["NET-03061"] or "机箱高度8U" not in by["NET-03061"]:
        raise RuntimeError("S16A")
    if "195瓦" not in by["NET-03062"] or "309瓦" in by["NET-03062"] or "机箱高度2U" not in by["NET-03062"]:
        raise RuntimeError("S2E")
    if "309瓦" not in by["NET-03063"] or "195瓦" in by["NET-03063"]:
        raise RuntimeError("S2F")
    if "49.5U" not in by["NET-03091"] or "10256" in by["NET-03091"] or "业务槽" in by["NET-03091"]:
        raise RuntimeError("NE5000E-20")
    if "15.8U" not in by["NET-03108"] or "10256瓦" not in by["NET-03108"] or "LPU槽8个" not in by["NET-03108"] or "9.8U" in by["NET-03108"]:
        raise RuntimeError("X8")
    for row in TARGETS:
        if row["disposition"] == "系列级参数" and ("瓦" in blob(row) or "U" in blob(row)):
            raise RuntimeError(row["standard_id"])
        if row.get("downlink") or row.get("uplink"):
            raise RuntimeError("ports")
        if "2400" in blob(row) or "1600" in blob(row):
            raise RuntimeError(row["standard_id"])
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 6, "系列级参数": 3, "仍未找到": 34, "待核": 7}:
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
    for row in TARGETS:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != HW or device.spec_product_id or device.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped, spec_id in SKIPPED.items():
        device = one(db, skipped)
        if device.spec_product_id != spec_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model, device.rack_units)
    neighbor = one(db, "NET-03058")
    neighbor_snap = (neighbor.spec_product_id, neighbor.model, neighbor.original_price, neighbor.template_id, neighbor.rack_units)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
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
        if row["rack"] is not None:
            device.rack_units = row["rack"]
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price:
            raise RuntimeError(row["standard_id"])
        if device.downlink_ports or device.uplink_ports or device.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
        if device.alias != alias or device.model != row["model"]:
            raise RuntimeError(row["standard_id"])
        if row["rack"] is None and float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if row["rack"] is not None and float(device.rack_units or 0) != float(row["rack"]):
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model, device.rack_units) != snap:
            raise RuntimeError(skipped)
    fresh = one(db, "NET-03058")
    if (fresh.spec_product_id, fresh.model, fresh.original_price, fresh.template_id, fresh.rack_units) != neighbor_snap:
        raise RuntimeError("neighbor")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third, pending_sheet = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"]
    if detail.max_row != 2418 or detail.cell(2418, 2).value != "NET-03058":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(detail.max_row, 2).value}")
    if third.max_row != 396 or pending_sheet.max_row != 194 or wb["并入别名"].max_row != 31:
        raise SystemExit(f"附表边界不对 {third.max_row} {pending_sheet.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    pending_added = 0
    field_rows = 0
    for row in sorted(TARGETS, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], HW, row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                field_rows += 1
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending_sheet.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending_sheet, excel_row, col, cell)
    if detail.max_row != 2468 or detail.cell(2418, 2).value != "NET-03058" or detail.cell(2419, 2).value != "NET-03059" or detail.cell(2468, 2).value != "NET-03112":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(detail.max_row, 2).value}")
    if pending_added != 7 or pending_sheet.max_row != 201 or third.max_row != 396 or wb["并入别名"].max_row != 31 or field_rows != 19:
        raise SystemExit(f"附表追加不对 {pending_added} {pending_sheet.max_row} {field_rows}")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending_sheet.auto_filter.ref = f"A1:F{pending_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-03059 至 NET-03112 跳过已有规格的 4 条后这 50 条：完全匹配 6，系列级参数 3，三方 0，仍未找到 34，待核 7，并入别名 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 6, 3, 0, 34, 7, 0)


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

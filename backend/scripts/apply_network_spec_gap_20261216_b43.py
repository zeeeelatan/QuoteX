"""补 NET-02774 到 NET-02824 里还没有规格页的 50 条华为 AR。

跳过已有规格的 AR161-S。相邻后缀各自用点名小节，不从型号名推断口数。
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
BATCH = "网络规格补采20261216-b43"
HW = "华为/HUAWEI"
SDOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1000009812/"
EDOC = "https://support.huawei.com/enterprise/en/doc/EDOC1000009848/"
AR150 = "https://support.huawei.com/enterprise/en/doc/EDOC1000061504/12f28047/ar1500-series"
AR150S = "https://support.huawei.com/enterprise/en/doc/EDOC1000009848/7cd68be6/ar150-series"
AR160S = "https://support.huawei.com/enterprise/en/doc/EDOC1000009848/e41db06b/ar160-series"
SKIPPED = {"NET-02815"}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", HW)
    kwargs.setdefault("downlink", None)
    kwargs.setdefault("uplink", None)
    return kwargs


def exact(standard_id, model, url, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url,
        source_name="华为", source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="官网规格页点名该型号。",
        basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, basis, url):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis)


WRITTEN = [
    exact("NET-02780", "AR151G-U-S", SDOC + "403d2940",
          "WAN 1个百兆电口加2个3G天线口，LAN 4个百兆电口，其中FE0可以改成WAN",
          "小节标题是 AR151G-U-S。3G 速率按制式分列，不写成单一已配置值。没有抄 AR151-S 或 AR151W-P-S。",
          rows(("接口", "端口", "标配：WAN 1个百兆电口和2个3G-U天线口，LAN 4个百兆电口"))),
    exact("NET-02782", "AR151-S", SDOC + "8bc5939d",
          "WAN 1个百兆电口，LAN 4个百兆电口，其中FE0可以改成WAN",
          "小节标题是 AR151-S。摘录没有最大功耗，不从 AR151-S2 的千兆口补。",
          rows(("接口", "端口", "标配：WAN 1个百兆电口，LAN 4个百兆电口"))),
    exact("NET-02783", "AR151-S2", SDOC + "be9e3506",
          "WAN 1个千兆电口，LAN 4个千兆电口，这些LAN口可以改成WAN",
          "小节标题是 AR151-S2。没有抄 AR151-S 的百兆口。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口，LAN 4个千兆电口"))),
    exact("NET-02785", "AR151W-P-S", SDOC + "4ee6a172",
          "WAN 1个百兆电口，LAN 4个百兆电口加2个Wi-Fi天线口；另有PoE电源口给百兆口外接设备供电",
          "小节标题是 AR151W-P-S。Wi-Fi 支持速率不写成已配置吞吐。没有抄 AR151-S 或 AR151G-U-S。",
          rows(("接口", "端口", "标配：WAN 1个百兆电口，LAN 4个百兆电口和2个Wi-Fi天线口"),
               ("无线", "Wi-Fi", "802.11b/g/n，2.4GHz，2×2"))),
    exact("NET-02801", "AR161F", EDOC + "e154eef8/ar161f",
          "WAN 1个千兆Combo，LAN 4个千兆电口；内存512MB，闪存512MB；最大功耗17.8瓦；双核533MHz",
          "英文硬件描述标题是 AR161F，部件号 50010197。Combo 光电不能同时工作。没有抄 AR161 或 AR161F-DGP。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo，LAN 4个千兆电口；Combo光电二选一"),
               ("系统", "内存", "内存512MB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗17.8瓦"))),
    exact("NET-02802", "AR161F-DGP", EDOC + "7c3e2a29/ar161f-dgp",
          "WAN 1个千兆Combo，LAN 4个千兆电口，其中GE0可以改成WAN",
          "英文硬件描述标题是 AR161F-DGP。摘录没有最大功耗，不从 AR161F 的 17.8 瓦补。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo，LAN 4个千兆电口；Combo光电二选一"))),
    exact("NET-02804", "AR161FG-Lc", EDOC + "aa76ed54/ar161fg-lc",
          "内存512MB，闪存512MB；最大功耗17瓦；双核533MHz；高度44.0毫米，页面没有写U",
          "英文硬件描述标题是 AR161FG-Lc，部件号 50010380。摘录没有标配口数，不从 AR161F 或 AR161FG-L 补端口。",
          rows(("系统", "内存", "内存512MB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗17瓦"))),
    exact("NET-02816", "AR161W", EDOC + "7cf6f3a3/ar161w",
          "WAN 1个千兆电口，LAN 4个千兆电口加2个Wi-Fi天线口；最大功耗11.3瓦",
          "英文硬件描述标题是 AR161W。没有抄已有的 AR161-S，也没有抄 AR161W-S。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口，LAN 4个千兆电口和2个Wi-Fi天线口"),
               ("电源", "功耗", "最大功耗11.3瓦"))),
    exact("NET-02817", "AR161W-S", SDOC + "86367a8e",
          "WAN 1个千兆电口，LAN 4个千兆电口加2个Wi-Fi天线口；最大功耗11.3瓦；PoE供电不支持",
          "小节标题是 AR161W-S，配套版本是 V200R007C00 和 V200R008C50 及以后。没有抄已有的 AR161-S。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口，LAN 4个千兆电口和2个Wi-Fi天线口"),
               ("电源", "功耗", "最大功耗11.3瓦"),
               ("版本", "配套", "V200R007C00和V200R008C50及以后"))),
    exact("NET-02820", "AR168F-4P", EDOC + "72e5a21b/ar168f-4p",
          "WAN 含1个G.SHDSL、1个千兆Combo、1个RS232和4个E1，LAN 4个千兆电口；内存512MB，闪存512MB；最大功耗20瓦",
          "英文硬件描述标题是 AR168F-4P，部件号 50010369。没有抄 AR168F 或 AR162F。",
          rows(("接口", "端口", "标配：WAN 1个G.SHDSL、1个千兆Combo、1个RS232和4个E1，LAN 4个千兆电口"),
               ("系统", "内存", "内存512MB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗20瓦"))),
    exact("NET-02821", "AR169", EDOC + "d40f4863/ar169",
          "WAN 1个VDSL口，LAN 4个千兆电口；最大功耗9.7瓦；PoE供电不支持",
          "英文硬件描述标题是 AR169。没有抄 AR169CVW、AR169EGW-L 或 AR161。",
          rows(("接口", "端口", "标配：WAN 1个VDSL口，LAN 4个千兆电口"),
               ("电源", "功耗", "最大功耗9.7瓦"))),
    exact("NET-02822", "AR169CVW", EDOC + "c307289a/ar169cvw",
          "内存512MB，闪存512MB；最大功耗18.1瓦；尺寸30×270×155毫米，重量0.76千克；双核1GHz",
          "英文硬件描述标题是 AR169CVW，部件号 50010386。摘录没有标配口数，不从 AR169 的 VDSL 口补。",
          rows(("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗18.1瓦"),
               ("结构", "尺寸", "30×270×155毫米，0.76千克"))),
    exact("NET-02823", "AR169CVW-4B4S", EDOC + "53b8350b/ar169cvw-4b4s",
          "内存512MB，闪存512MB；最大功耗18.6瓦；尺寸30×270×155毫米，重量0.8千克；双核1GHz",
          "英文硬件描述标题是 AR169CVW-4B4S。摘录没有标配口数，不从 AR169CVW 的 18.1 瓦补，也不把 4B4S 猜成口数。",
          rows(("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗18.6瓦"),
               ("结构", "尺寸", "30×270×155毫米，0.8千克"))),
    exact("NET-02824", "AR169EGW-L", EDOC + "fb418ecb/ar169egw-l",
          "WAN 1个千兆Combo加1个VDSL口加2个LTE天线口，LAN 4个千兆电口加4个Wi-Fi天线口；内存1GB，闪存512MB；最大功耗27瓦",
          "英文硬件描述标题是 AR169EGW-L，部件号 02351AWN。四核 1.2GHz。没有抄 AR169 的 9.7 瓦。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo、1个VDSL口和2个LTE天线口，LAN 4个千兆电口和4个Wi-Fi天线口"),
               ("系统", "内存", "内存1GB，四核1.2GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗27瓦"))),
]

UNWRITTEN = [
    miss("NET-02774", "AR1504-16S8T", "AR1500 目录有该型号，这次没有打开到它自己的规格表。没有按型号里的数字猜口数。", AR150),
    miss("NET-02775", "AR1504-24S", "AR1500 目录有该型号，这次没有打开到它自己的规格表。没有抄 AR1504-24T。", AR150),
    miss("NET-02776", "AR1504-24T", "AR1500 目录有该型号，这次没有打开到它自己的规格表。没有抄 AR1504-24S。", AR150),
    miss("NET-02777", "AR1504-8S16T", "AR1500 目录有该型号，这次没有打开到它自己的规格表。没有抄 AR1504-16S8T。", AR150),
    miss("NET-02778", "AR151", "AR150 目录有 AR151，这次没有打开到它自己的规格表。没有抄 AR151-S。", AR150S),
    miss("NET-02779", "AR151G-C", "AR150 目录有 AR151G-C，这次没有打开到它自己的规格表。没有抄 AR151。", AR150S),
    miss("NET-02781", "AR151-HSPA-7", "目录写的是 AR151G-HSPA+7，和库内写法不是空格或连字符差别，所以不改名、不抄那一节。", AR150S),
    miss("NET-02784", "AR151W-P", "AR150 目录有 AR151W-P，这次没有打开到它自己的规格表。没有抄 AR151W-P-S。", AR150S),
    miss("NET-02786", "AR156", "AR150 目录有 AR156，这次没有打开到它自己的规格表。没有抄 AR156W。", AR150S),
    miss("NET-02787", "AR156W", "AR150 目录有 AR156W，这次没有打开到它自己的规格表。没有抄 AR156。", AR150S),
    miss("NET-02788", "AR157", "AR150 目录有 AR157，这次没有打开到它自己的规格表。没有抄 AR157W。", AR150S),
    miss("NET-02789", "AR157G-HSPA-7", "目录写的是 AR157G-HSPA+7，和库内写法不是空格或连字符差别，所以不改名、不抄那一节。", AR150S),
    miss("NET-02790", "AR157G-HSPA-7 60W", "目录没有点名带 60W 的这一款。没有抄 AR157G-HSPA-7。", AR150S),
    miss("NET-02791", "AR157VW", "AR150 目录有 AR157VW，这次没有打开到它自己的规格表。没有抄 AR157W。", AR150S),
    miss("NET-02792", "AR157W", "AR150 目录有 AR157W，这次没有打开到它自己的规格表。没有抄 AR157。", AR150S),
    miss("NET-02793", "AR158E", "AR150 目录有 AR158E，这次没有打开到它自己的规格表。没有抄 AR158EVW。", AR150S),
    miss("NET-02794", "AR158EVW", "AR150 目录有 AR158EVW，这次没有打开到它自己的规格表。没有抄 AR158E。", AR150S),
    miss("NET-02795", "AR160EC", "AR160 目录没有点名 AR160EC。没有抄 AR161EC。", AR160S),
    miss("NET-02796", "AR161", "AR160 目录有 AR161，这次没有打开到它自己的规格表。没有抄已有的 AR161-S。", AR160S),
    miss("NET-02797", "AR1610-X6", "AR160 目录没有点名 AR1610-X6。没有抄 AR161。", AR160S),
    miss("NET-02798", "AR161EC", "登录说明提到 AR161EC，不是规格表。没有抄 AR161。", "https://support.huawei.com/enterprise/en/doc/EDOC1100083329"),
    miss("NET-02799", "AR161EW", "AR160 目录有 AR161EW，这次没有打开到它自己的规格表。没有抄 AR161W。", AR160S),
    miss("NET-02800", "AR161EW-M1", "AR160 目录有 AR161EW-M1，这次没有打开到它自己的规格表。没有抄 AR161EW。", AR160S),
    miss("NET-02803", "AR161FG-L", "AR160 目录有 AR161FG-L，这次没有打开到它自己的规格表。没有抄 AR161FG-Lc。", AR160S),
    miss("NET-02805", "AR161FGW-L", "AR160 目录有 AR161FGW-L，这次没有打开到它自己的规格表。没有抄 AR161FGW-La 或 Lc。", AR160S),
    miss("NET-02806", "AR161FGW-La", "AR160 目录有 AR161FGW-La，这次没有打开到它自己的规格表。没有抄 AR161FGW-L。", AR160S),
    miss("NET-02807", "AR161FGW-Lc", "AR160 目录有 AR161FGW-Lc，这次没有打开到它自己的规格表。没有抄 AR161FG-Lc。", AR160S),
    miss("NET-02808", "AR161F-S", "这次没有打开到标题是 AR161F-S 的规格表。没有抄 AR161F。", SDOC),
    miss("NET-02809", "AR161FV-1P", "AR160 目录有 AR161FV-1P，这次没有打开到它自己的规格表。没有抄 AR161F。", AR160S),
    miss("NET-02810", "AR161FW", "AR160 目录有 AR161FW，这次没有打开到它自己的规格表。没有抄 AR161F 或 AR161W。", AR160S),
    miss("NET-02811", "AR161FW-P-M5", "AR160 目录有 AR161FW-P-M5，这次没有打开到它自己的规格表。没有抄 AR161FW。", AR160S),
    miss("NET-02812", "AR161G-L", "AR160 目录有 AR161G-L，这次没有打开到它自己的规格表。没有抄 AR161G-Lc。", AR160S),
    miss("NET-02813", "AR161G-Lc", "AR160 目录有 AR161G-Lc，这次没有打开到它自己的规格表。没有抄 AR161G-L。", AR160S),
    miss("NET-02814", "AR161G-U", "AR160 目录有 AR161G-U，这次没有打开到它自己的规格表。没有抄 AR151G-U-S。", AR160S),
    miss("NET-02818", "AR162F", "AR160 目录有 AR162F，这次没有打开到它自己的规格表。没有抄 AR168F。", AR160S),
    miss("NET-02819", "AR168F", "AR160 目录有 AR168F，这次没有打开到它自己的规格表。没有抄 AR168F-4P 的 E1 口。", AR160S),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        raise RuntimeError(f"条数 {len(ids)}")
    expected = {f"NET-{number:05d}" for number in range(2774, 2825)} - SKIPPED
    if set(ids) != expected or SKIPPED & set(ids):
        raise RuntimeError(set(ids) ^ expected)
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "3G" not in text["NET-02780"] or "百兆" not in text["NET-02780"] or "Wi-Fi" in text["NET-02780"] or "千兆" in text["NET-02780"]:
        raise RuntimeError("AR151G-U-S")
    if "百兆" not in text["NET-02782"] or "千兆" in text["NET-02782"] or "Wi-Fi" in text["NET-02782"]:
        raise RuntimeError("AR151-S")
    if "千兆" not in text["NET-02783"] or "百兆" in text["NET-02783"] or "Wi-Fi" in text["NET-02783"]:
        raise RuntimeError("AR151-S2")
    if "Wi-Fi" not in text["NET-02785"] or "百兆" not in text["NET-02785"] or "3G" in text["NET-02785"] or "千兆" in text["NET-02785"]:
        raise RuntimeError("AR151W-P-S")
    if "17.8" not in text["NET-02801"] or "Combo" not in text["NET-02801"] or "E1" in text["NET-02801"] or "LTE" in text["NET-02801"]:
        raise RuntimeError("AR161F")
    if "Combo" not in text["NET-02802"] or "17.8" in text["NET-02802"] or "533" in text["NET-02802"]:
        raise RuntimeError("AR161F-DGP")
    if "17瓦" not in text["NET-02804"] or "17.8" in text["NET-02804"] or "千兆" in text["NET-02804"] or "LTE" in text["NET-02804"]:
        raise RuntimeError("AR161FG-Lc")
    if "11.3" not in text["NET-02816"] or "Wi-Fi" not in text["NET-02816"] or "V200R007C00" in text["NET-02816"]:
        raise RuntimeError("AR161W")
    if "11.3" not in text["NET-02817"] or "V200R007C00" not in text["NET-02817"] or "百兆" in text["NET-02817"]:
        raise RuntimeError("AR161W-S")
    if "4个E1" not in text["NET-02820"] or "20瓦" not in text["NET-02820"] or "27瓦" in text["NET-02820"]:
        raise RuntimeError("AR168F-4P")
    if "VDSL" not in text["NET-02821"] or "9.7" not in text["NET-02821"] or "LTE" in text["NET-02821"] or "18.1" in text["NET-02821"]:
        raise RuntimeError("AR169")
    if "18.1" not in text["NET-02822"] or "0.76" not in text["NET-02822"] or "VDSL" in text["NET-02822"] or "18.6" in text["NET-02822"]:
        raise RuntimeError("AR169CVW")
    if "18.6" not in text["NET-02823"] or "0.8千克" not in text["NET-02823"] or "18.1" in text["NET-02823"] or "0.76" in text["NET-02823"]:
        raise RuntimeError("AR169CVW-4B4S")
    if "LTE" not in text["NET-02824"] or "27瓦" not in text["NET-02824"] or "1GB" not in text["NET-02824"] or "9.7" in text["NET-02824"]:
        raise RuntimeError("AR169EGW-L")
    if any(row.get("downlink") or row.get("uplink") or row.get("rack") for row in rows_all):
        raise RuntimeError("ports")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["fields"] and row["disposition"] != "完全匹配":
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts.get("完全匹配") != len(WRITTEN) or counts.get("仍未找到") != len(UNWRITTEN):
        raise RuntimeError(counts)
    if sum(counts.values()) != 50:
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
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped in SKIPPED:
        device = one(db, skipped)
        if device.spec_product_id != 41848 or device.model != "AR161-S":
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=None,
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
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.model != row["model"] or device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model) != snap:
            raise RuntimeError(skipped)
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.spec_product_id or device.model != row["model"] or device.alias != prices[row["standard_id"]][3]:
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
    if detail.max_row != 2168 or detail.cell(2168, 2).value != "NET-02773" or detail.cell(2119, 2).value != "NET-02722":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(2168, 2).value}")
    if third_ws.max_row != 382 or pending.max_row != 189 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(2168, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    ordered = sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1]))
    for row in ordered:
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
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
        elif row["disposition"] == "待核":
            pending_added += 1
    if detail.max_row != 2218 or detail.cell(2169, 2).value != "NET-02774" or detail.cell(2218, 2).value != "NET-02824":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(2169, 2).value} {detail.cell(2218, 2).value}")
    if [detail.cell(2168, col).value for col in range(1, 17)] != tail or third_added or pending_added:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 382 or pending.max_row != 189 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, f"NET-02774 至 NET-02824 跳过已有规格的 1 条后这 50 条：完全匹配 {len(WRITTEN)}，系列级参数 0，三方 0，仍未找到 {len(UNWRITTEN)}，待核 0，并入别名 0。AR1504 口数和 AR161 后缀没有混抄。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", len(WRITTEN), len(UNWRITTEN))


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

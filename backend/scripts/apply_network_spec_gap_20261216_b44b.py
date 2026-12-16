"""把 b44 里还挂在系列目录上的 37 条改回各型号自己的小节。

只改原行。不追加 standard_id，也不动已经写入的 10 条和跳过的 5 条。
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
BATCH = "网络规格补采20261216-b44b"
HW = "华为/HUAWEI"
EDOC = "https://support.huawei.com/enterprise/en/doc/EDOC1000009848/"
ZH = "https://support.huawei.com/enterprise/zh/doc/EDOC1000009706/"
SDOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1000009812/"
MISS = "已打开同文档里相邻型号的硬件描述，没有标题是该型号的那一节。"
FROZEN = {
    "NET-02825": 46255, "NET-02826": 46256, "NET-02830": 46257, "NET-02832": 46258,
    "NET-02839": 46259, "NET-02856": 46260, "NET-02857": 46261, "NET-02863": 46262,
    "NET-02869": 46263, "NET-02875": 46264, "NET-02854": 41761, "NET-02870": 41763,
    "NET-02873": 41764, "NET-02874": 41762, "NET-02877": 41759,
}
LEFT_NULL = ("NET-02844", "NET-02878", "NET-02879")


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "confidence": "高",
        "source_kind": "官网", "source_name": "华为", "channel": "官网", "level": "A",
        "method": "官网文档/型号精确匹配", "note": "官网规格页点名该型号。",
    }


def miss(standard_id, model, url):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": MISS, "fields": []}


def pending(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": []}


WRITTEN = [
    exact("NET-02828", "AR169FGW-L", EDOC + "1641be95/ar169fgw-l",
          "WAN 1个千兆Combo加1个VDSL口加2个LTE天线口，LAN 4个千兆电口加2个Wi-Fi天线口；内存1GB，闪存512MB；最大功耗22瓦；部件号50010200",
          "英文硬件描述标题是 AR169FGW-L。60瓦是适配器输出。没有抄已写入的 AR169EW 或 AR169EGW-L。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo、1个VDSL口和2个LTE天线口，LAN 4个千兆电口和2个Wi-Fi天线口"),
               ("系统", "内存", "内存1GB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗22瓦"))),
    exact("NET-02833", "AR169JFVW-4B4S", EDOC + "ce1a2850/ar169jfvw-4b4s",
          "WAN 1个千兆Combo加1个VDSL 35B口，LAN 4个千兆电口加2个Wi-Fi天线口，语音口4个FXS、1个FXO和4个ISDN；内存1GB，闪存512MB；最大功耗22瓦；部件号50010389",
          "英文硬件描述标题是 AR169JFVW-4B4S。口数来自该页外观标注，没有从型号里的 4 猜，也没有抄 AR169FVW-8S 的 8 个 FXS。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo和1个VDSL 35B口，LAN 4个千兆电口和2个Wi-Fi天线口，语音口4个FXS、1个FXO和4个ISDN"),
               ("系统", "内存", "内存1GB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗22瓦"))),
    exact("NET-02835", "AR169RW-P-M9", EDOC + "6e1d3090/ar169rw-p-m9",
          "WAN 1个千兆电口加1个VDSL口，LAN 4个千兆电口加1个蓝牙、2个Wi-Fi和1个ZigBee天线口；子卡内存8GB，主控内存512MB，闪存512MB；最大功耗42瓦；部件号50010252",
          "英文硬件描述标题是 AR169RW-P-M9。外观和密度表都写千兆电口。没有抄 AR169-P-M9。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口和1个VDSL口，LAN 4个千兆电口、1个蓝牙、2个Wi-Fi和1个ZigBee天线口"),
               ("系统", "内存", "子卡内存8GB，主控内存512MB，四核1.91GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗42瓦，PoE供电在GE0到GE3"))),
    exact("NET-02845", "AR207-S", SDOC + "2a8a6476",
          "WAN 1个ADSL-A/M口，LAN 8个百兆电口；内存512MB，闪存512MB；最大功耗16.1瓦；部件号02353846",
          "小节标题是 AR207-S。没有抄 AR201-S 的百兆电口，也没有把 HSPA+7 抄进来。",
          rows(("接口", "端口", "标配：WAN 1个ADSL-A/M口，LAN 8个百兆电口"),
               ("系统", "内存", "内存512MB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗16.1瓦"))),
    exact("NET-02852", "AR2201-48FE", ZH + "e65d4624",
          "WAN 1个千兆Combo加1个千兆电口，LAN 48个百兆电口；内存512MB，闪存512MB；最大功耗40瓦，典型35瓦；部件号02354244",
          "中文硬件描述标题是 AR2201-48FE。48 个百兆来自密度表，不是从型号猜的。没有抄 AR2201-48FE-S。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo和1个千兆电口，LAN 48个百兆电口"),
               ("系统", "内存", "内存512MB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗40瓦，典型功耗35瓦"))),
    exact("NET-02855", "AR2204-24GE", EDOC + "5a0e7920/ar2204-24ge",
          "WAN 2个千兆电口加1个千兆Combo，LAN 24个千兆电口；内存512MB，闪存512MB；最大功耗30瓦，典型25瓦；部件号02351BXT",
          "英文硬件描述标题是 AR2204-24GE。24 个 LAN 来自密度表。没有抄已写入的 AR2204-27GE，也没有抄已有的 AR2204。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口和1个千兆Combo，LAN 24个千兆电口"),
               ("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗30瓦，典型功耗25瓦"))),
    exact("NET-02858", "AR2204-27GE-S", SDOC + "a0062987",
          "WAN 2个千兆电口加1个千兆Combo，LAN 24个千兆电口；内存512MB，闪存512MB；最大功耗30瓦，典型25瓦；部件号02351YEV",
          "小节标题是 AR2204-27GE-S。24 个 LAN 来自密度表，不是从型号里的 27 猜的。没有改已写入的 AR2204-27GE。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口和1个千兆Combo，LAN 24个千兆电口"),
               ("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗30瓦，典型功耗25瓦"))),
    exact("NET-02859", "AR2204-48GE-P", EDOC + "2d0949b6/ar2204-48ge-p",
          "WAN 2个千兆电口加1个千兆Combo，LAN 48个千兆电口；最大功耗35瓦，典型25瓦；PoE供电在GE3到GE10",
          "英文硬件描述标题是 AR2204-48GE-P。48 个 LAN 来自密度表。摘录没有内存，不从相邻型号补。没有抄 AR2204-27GE-P。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口和1个千兆Combo，LAN 48个千兆电口"),
               ("电源", "功耗", "最大功耗35瓦，典型功耗25瓦"),
               ("电源", "PoE", "PoE供电支持，接口是GE3到GE10"))),
    exact("NET-02860", "AR2204-51GE", EDOC + "d26e77d1/ar2204-51ge",
          "WAN 2个千兆电口加1个千兆Combo，LAN 48个千兆电口；内存512MB，闪存512MB；最大功耗35瓦，典型25瓦；部件号02350QKD",
          "英文硬件描述标题是 AR2204-51GE。密度表写的是 48 个 LAN，没有按型号里的 51 改口数，也没有写 PoE。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口和1个千兆Combo，LAN 48个千兆电口"),
               ("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗35瓦，典型功耗25瓦"))),
    exact("NET-02861", "AR2204-51GE-P", EDOC + "4d44454f/ar2204-51ge-p",
          "内存512MB，闪存512MB；最大功耗35瓦，典型25瓦；PoE供电在GE3到GE10；部件号02350JUE",
          "英文硬件描述标题是 AR2204-51GE-P。摘录没有整机口数，不从 AR2204-51GE 的 48 个 LAN 补，也不从型号里的 51 猜。",
          rows(("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗35瓦，典型功耗25瓦"),
               ("电源", "PoE", "PoE供电支持，接口是GE3到GE10"))),
    exact("NET-02864", "AR2204E-D", EDOC + "e906f8b7/ar2204e-d",
          "WAN 2个千兆电口加1个千兆Combo；内存512MB，闪存512MB；最大功耗25瓦，典型20瓦；直流供电；部件号02350MSN",
          "英文硬件描述标题是 AR2204E-D。密度表没有写 LAN。没有抄已写入的 AR2204E，也没有抄 AR2204E-D-27GE 的 24 个 LAN。",
          rows(("接口", "端口", "标配只写WAN 2个千兆电口和1个千兆Combo"),
               ("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗25瓦，典型功耗20瓦，直流供电"))),
    exact("NET-02865", "AR2204E-D-27GE", EDOC + "39e8c010/ar2204e-d-27ge",
          "WAN 2个千兆电口加1个千兆Combo，LAN 24个千兆电口；内存512MB，闪存512MB；最大功耗30瓦，典型25瓦；直流供电",
          "英文硬件描述标题是 AR2204E-D-27GE。24 个 LAN 来自密度表。没有抄 AR2204E-D 的 25 瓦，也没有抄已有的 AR2204。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口和1个千兆Combo，LAN 24个千兆电口"),
               ("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗30瓦，典型功耗25瓦，直流供电"))),
    exact("NET-02866", "AR2204-S", SDOC + "8d6a3db3",
          "WAN 1个千兆Combo加2个千兆电口；内存1GB，闪存512MB，Micro SD 2GB；最大功耗55瓦，典型35瓦；双核800MHz；部件号02356734",
          "小节标题是 AR2204-S。密度表没有写 LAN。没有抄已有的 AR2204，也没有抄 AR2204-27GE 的 24 个 LAN。",
          rows(("接口", "端口", "标配只写WAN 1个千兆Combo和2个千兆电口"),
               ("系统", "内存", "内存1GB，双核800MHz"),
               ("存储", "闪存", "闪存512MB，Micro SD 2GB"),
               ("电源", "功耗", "最大功耗55瓦，典型功耗35瓦"))),
    exact("NET-02867", "AR2204XE", EDOC + "507ebdf3/ar2204xe",
          "WAN 8个千兆电口加2个万兆光口加10个千兆光口；内存4GB，闪存512MB；最大功耗85瓦，典型70瓦；八核1.5GHz；部件号02351HLE",
          "英文硬件描述标题是 AR2204XE。没有抄 AR2204E，也没有把 44.4 毫米写成 U。",
          rows(("接口", "端口", "标配：WAN 8个千兆电口、2个万兆光口和10个千兆光口"),
               ("系统", "内存", "内存4GB，八核1.5GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗85瓦，典型功耗70瓦，PoE供电在GE10到GE17"))),
    exact("NET-02871", "AR2220E", ZH + "82318320",
          "WAN 1个千兆Combo加2个千兆电口；内存1GB，闪存512MB，Micro SD 2GB；最大功耗29瓦，典型27瓦；四核1GHz；部件号02350DQM",
          "中文硬件描述标题是 AR2220E。150瓦是电源输出。没有抄已写入的 AR2220-AC，也没有抄已有的 AR2220-DC。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo和2个千兆电口"),
               ("系统", "内存", "内存1GB，四核1GHz"),
               ("存储", "闪存", "闪存512MB，Micro SD 2GB"),
               ("电源", "功耗", "最大功耗29瓦，典型功耗27瓦"))),
    exact("NET-02872", "AR2220E-S", SDOC + "5d63bd39",
          "WAN 1个千兆Combo加2个千兆电口；内存1GB，闪存512MB，Micro SD 2GB；最大功耗29瓦，典型27瓦；四核1GHz；部件号02351ATY",
          "小节标题是 AR2220E-S。没有抄 AR2220E，也没有抄已有的 AR2220-S。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo和2个千兆电口"),
               ("系统", "内存", "内存1GB，四核1GHz"),
               ("存储", "闪存", "闪存512MB，Micro SD 2GB"),
               ("电源", "功耗", "最大功耗29瓦，典型功耗27瓦"))),
    exact("NET-02876", "AR2240C-S", SDOC + "2a648daf",
          "WAN 4个千兆电口加2个千兆Combo加4个千兆光口；内存2GB，闪存32MB，Micro SD 2GB；最大功耗125瓦，典型110瓦；六核1.2GHz；部件号02351AUA",
          "小节标题是 AR2240C-S。高度 88.1 毫米，页面没有写 U。没有抄已写入的 AR2240C，也没有抄已有的 AR2240。",
          rows(("接口", "端口", "标配：WAN 4个千兆电口、2个千兆Combo和4个千兆光口"),
               ("系统", "内存", "内存2GB，六核1.2GHz"),
               ("存储", "闪存", "闪存32MB，Micro SD 2GB"),
               ("电源", "功耗", "最大功耗125瓦，典型功耗110瓦"))),
]

UNWRITTEN = [
    miss("NET-02827", "AR169FGVW-L", EDOC + "1641be95/ar169fgw-l"),
    miss("NET-02829", "AR169FVW", EDOC + "b400180c/ar169fvw-8s"),
    miss("NET-02831", "AR169G-L", EDOC + "1641be95/ar169fgw-l"),
    pending("NET-02834", "AR169-P-M9", EDOC + "722d7b91/ar169-p-m9",
            "同一节里外观写的是千兆电口，密度表写的是千兆Combo，端口对不上，整行待核，不写库。"),
    miss("NET-02836", "AR169W", EDOC + "d40f4863/ar169"),
    miss("NET-02837", "AR169W-P-M9", EDOC + "6e1d3090/ar169rw-p-m9"),
    miss("NET-02838", "AR201", EDOC + "b0638d67/ar200-series"),
    miss("NET-02840", "AR201V", EDOC + "b0638d67/ar200-series"),
    miss("NET-02841", "AR201VW-P", EDOC + "b0638d67/ar200-series"),
    miss("NET-02842", "AR206", EDOC + "b0638d67/ar200-series"),
    miss("NET-02843", "AR207", EDOC + "b0638d67/ar200-series"),
    miss("NET-02846", "AR207V", EDOC + "b0638d67/ar200-series"),
    miss("NET-02847", "AR207V-P", EDOC + "b0638d67/ar200-series"),
    miss("NET-02848", "AR207VW", EDOC + "b0638d67/ar200-series"),
    miss("NET-02849", "AR208E", EDOC + "b0638d67/ar200-series"),
    miss("NET-02850", "AR2200", EDOC + "32d0ebe8/ar2200-series"),
    miss("NET-02851", "AR2200-S", SDOC),
    miss("NET-02853", "AR2202-48FE", EDOC + "32d0ebe8/ar2200-series"),
    miss("NET-02862", "AR2204-51GE-R", EDOC + "d26e77d1/ar2204-51ge"),
    miss("NET-02868", "AR2220", EDOC + "dbb34edd/ar2220-ac"),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != 37 or len(ids) != len(set(ids)):
        raise RuntimeError(len(ids))
    if set(ids) & set(FROZEN) or set(ids) & set(LEFT_NULL):
        raise RuntimeError("frozen")
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    checks = {
        "NET-02828": ("22瓦", "50010200", "2个LTE"),
        "NET-02833": ("4个FXS", "1个FXO", "4个ISDN", "50010389"),
        "NET-02835": ("42瓦", "ZigBee", "50010252"),
        "NET-02845": ("16.1", "8个百兆", "02353846"),
        "NET-02852": ("48个百兆", "40瓦", "02354244"),
        "NET-02855": ("02351BXT", "24个千兆电口"),
        "NET-02858": ("02351YEV", "24个千兆电口"),
        "NET-02859": ("48个千兆电口", "PoE", "35瓦"),
        "NET-02860": ("02350QKD", "48个千兆电口"),
        "NET-02861": ("02350JUE", "PoE"),
        "NET-02864": ("02350MSN", "最大功耗25瓦", "只写WAN"),
        "NET-02865": ("24个千兆电口", "最大功耗30瓦", "直流"),
        "NET-02866": ("55瓦", "02356734", "只写WAN"),
        "NET-02867": ("85瓦", "万兆", "02351HLE"),
        "NET-02871": ("02350DQM", "最大功耗29瓦"),
        "NET-02872": ("02351ATY", "最大功耗29瓦"),
        "NET-02876": ("02351AUA", "125瓦", "闪存32MB"),
    }
    banned = {
        "NET-02828": ("4个Wi-Fi", "25瓦", "27瓦"),
        "NET-02833": ("8个FXS", "33.8", "ZigBee"),
        "NET-02835": ("30.2", "Combo"),
        "NET-02845": ("千兆", "HSPA"),
        "NET-02852": ("48个千兆",),
        "NET-02855": ("PoE", "02351YEV"),
        "NET-02858": ("PoE", "02351BXT"),
        "NET-02859": ("02350QKD", "02350JUE"),
        "NET-02860": ("PoE",),
        "NET-02861": ("48个",),
        "NET-02864": ("24个",),
        "NET-02865": ("02350MSN", "最大功耗25瓦"),
        "NET-02866": ("24个", "125瓦"),
        "NET-02867": ("55瓦", "1U", "2U"),
        "NET-02871": ("65瓦", "02351ATY"),
        "NET-02872": ("65瓦", "02350DQM"),
        "NET-02876": ("1U", "2U", "65瓦"),
    }
    for key, words in checks.items():
        if any(word not in text[key] for word in words) or any(word in text[key] for word in banned[key]):
            raise RuntimeError(key)
    if any("在线规格页已过期" in (row.get("basis") or "") or "检索只回到系列目录" in (row.get("basis") or "") for row in rows_all):
        raise RuntimeError("old basis")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 17, "仍未找到": 19, "待核": 1}:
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
        if device.model != row["model"] or device.manufacturer != HW or device.spec_product_id or device.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped, spec_id in FROZEN.items():
        device = one(db, skipped)
        if device.spec_product_id != spec_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.spec_summary, device.alias, device.template_id, device.original_price, device.model)
    for skipped in LEFT_NULL:
        if one(db, skipped).spec_product_id:
            raise RuntimeError(skipped)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type="官网", channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = "A"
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
        if float(device.rack_units or 0) != float(old_rack or 0) or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.spec_summary, device.alias, device.template_id, device.original_price, device.model) != snap:
            raise RuntimeError(skipped)
    for skipped in LEFT_NULL:
        if one(db, skipped).spec_product_id:
            raise RuntimeError(skipped)
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending = wb["明细"], wb["参数明细"], wb["待核"]
    if detail.max_row != 2268 or detail.cell(2268, 2).value != "NET-02879" or detail.cell(2218, 2).value != "NET-02824":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if wb["三方来源"].max_row != 382 or pending.max_row != 189 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    located = {}
    for excel_row in range(2, detail.max_row + 1):
        standard_id = detail.cell(excel_row, 2).value
        if standard_id in located:
            located[standard_id].append(excel_row)
        else:
            located[standard_id] = [excel_row]
    by_id = {row["standard_id"]: row for row in WRITTEN + UNWRITTEN}
    for standard_id, row in by_id.items():
        hits = located.get(standard_id, [])
        if len(hits) != 1:
            raise SystemExit(f"{standard_id} {hits}")
        excel_row = hits[0]
        if detail.cell(excel_row, 4).value != row["model"] or detail.cell(excel_row, 5).value != "仍未找到":
            raise SystemExit(standard_id)
        written = bool(row["fields"])
        _put(detail, excel_row, 5, row["disposition"])
        _put(detail, excel_row, 8, row["url"])
        _put(detail, excel_row, 10, len(row["fields"]) if written else 0)
        _put(detail, excel_row, 11, row.get("summary"))
        _put(detail, excel_row, 12, row["basis"])
        _put(detail, excel_row, 13, row.get("confidence"))
        _put(detail, excel_row, 14, row.get("source_kind"))
        _put(detail, excel_row, 15, row.get("source_name"))
        _put(detail, excel_row, 16, None if written else row["basis"])
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if row["disposition"] == "待核":
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 2268 or pending.max_row != 190 or wb["三方来源"].max_row != 382:
        raise SystemExit(f"行数变了 {detail.max_row} {pending.max_row}")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "b44 留下的 37 条：新写入完全匹配 17，仍未找到 19，待核 1。没有追加重复编号。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 17, 19, 1)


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

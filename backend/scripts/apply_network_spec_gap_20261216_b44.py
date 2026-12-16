"""补 NET-02825 到 NET-02879 里还没有规格页的 50 条华为 AR。

同时把上一批「这次没有打开」的依据改成页面已过期。不追加那些编号。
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
BATCH = "网络规格补采20261216-b44"
HW = "华为/HUAWEI"
EDOC = "https://support.huawei.com/enterprise/en/doc/EDOC1000009848/"
SDOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1000009812/"
AR160 = EDOC + "e41db06b/ar160-series"
AR200 = EDOC + "b0638d67/ar200-series"
AR2200 = EDOC
OLD = "这次没有打开到它自己的规格表"
NEW = "系列目录点了该型号，在线规格页已过期，检索只回到系列目录，没有该型号自己的规格表。"
EXPIRED = NEW
BASIS_MODELS = {
    "AR1504-16S8T", "AR1504-24S", "AR1504-24T", "AR1504-8S16T",
    "AR151", "AR151G-C", "AR151W-P", "AR156", "AR156W", "AR157", "AR157VW", "AR157W",
    "AR158E", "AR158EVW", "AR161", "AR161EW", "AR161FG-L", "AR161FGW-L", "AR161FGW-La",
    "AR161FGW-Lc", "AR161FV-1P", "AR161G-U", "AR162F", "AR168F",
}
SKIPPED = {
    "NET-02854": 41761, "NET-02870": 41763, "NET-02873": 41764,
    "NET-02874": 41762, "NET-02877": 41759,
}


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
    exact("NET-02825", "AR169EW", EDOC + "6248df71/ar169ew",
          "WAN 1个千兆Combo加1个VDSL口，LAN 4个千兆电口加4个Wi-Fi天线口；内存1GB，闪存512MB；最大功耗25瓦；四核1.2GHz",
          "英文硬件描述标题是 AR169EW，部件号 02351BTH。36瓦是适配器输出。没有抄已写入的 AR169EGW-L。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo和1个VDSL口，LAN 4个千兆电口和4个Wi-Fi天线口"),
               ("系统", "内存", "内存1GB，四核1.2GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗25瓦"))),
    exact("NET-02826", "AR169F", EDOC + "9dc108cf/ar169f-ar169bf",
          "WAN 1个VDSL口加1个千兆Combo，LAN 4个千兆电口；内存512MB，闪存512MB；最大功耗17.8瓦；部件号02356376",
          "同一页分开写了 AR169F 和 AR169BF。这一行只用点名 AR169F 的 512MB 和 17.8 瓦。没有抄 AR169BF，也没有抄 AR169。",
          rows(("接口", "端口", "标配：WAN 1个VDSL口和1个千兆Combo，LAN 4个千兆电口"),
               ("系统", "内存", "内存512MB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗17.8瓦"))),
    exact("NET-02830", "AR169FVW-8S", EDOC + "b400180c/ar169fvw-8s",
          "WAN 1个千兆Combo加1个VDSL口，LAN 4个千兆电口加2个Wi-Fi天线口，语音口8个FXS加1个FXO；内存1GB，闪存512MB；最大功耗33.8瓦",
          "英文硬件描述标题是 AR169FVW-8S，部件号 50010370。没有抄 AR169EW 的 4 个 Wi-Fi 和 25 瓦。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo和1个VDSL口，LAN 4个千兆电口和2个Wi-Fi天线口，语音口8个FXS和1个FXO"),
               ("系统", "内存", "内存1GB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗33.8瓦"))),
    exact("NET-02832", "AR169JFVW-2S", EDOC + "d06cdd08/ar169jfvw-2s",
          "WAN 1个千兆电口加1个VDSL 35B口，LAN 4个千兆电口加2个Wi-Fi天线口",
          "英文硬件描述标题是 AR169JFVW-2S。摘录没有最大功耗，不从 AR169FVW-8S 的 33.8 瓦补，也不把 2S 猜成口数以外的配置。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口和1个VDSL 35B口，LAN 4个千兆电口和2个Wi-Fi天线口"))),
    exact("NET-02839", "AR201-S", SDOC + "efa95699",
          "内存512MB，闪存512MB；最大功耗12.3瓦；双核533MHz；高度44.0毫米，页面没有写U",
          "小节标题是 AR201-S，部件编码 02353845。摘录没有标配口数，不从 AR201 或 AR207-S 补端口。",
          rows(("系统", "内存", "内存512MB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗12.3瓦"))),
    exact("NET-02856", "AR2204-27GE", EDOC + "da7124ea/ar2204-27ge",
          "WAN 2个千兆电口加1个千兆Combo，LAN 24个千兆电口；内存512MB，闪存512MB；最大功耗30瓦，典型25瓦；部件号02350JGM",
          "英文硬件描述标题是 AR2204-27GE。24 个 LAN 来自密度表，不是从型号里的 27 猜的。没有抄已有的 AR2204，也没有抄带 P 的 PoE。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口和1个千兆Combo，LAN 24个千兆电口"),
               ("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗30瓦，典型功耗25瓦"))),
    exact("NET-02857", "AR2204-27GE-P", EDOC + "2d647487/ar2204-27ge-p",
          "内存512MB，闪存512MB；最大功耗30瓦，典型25瓦；PoE供电在GE3到GE10；部件号02350JUD",
          "英文硬件描述标题是 AR2204-27GE-P。摘录没有整机口数，不从 AR2204-27GE 的 24 个 LAN 补，也不从型号里的 27 猜。",
          rows(("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗30瓦，典型功耗25瓦"),
               ("电源", "PoE", "PoE供电支持，接口是GE3到GE10"))),
    exact("NET-02863", "AR2204E", EDOC + "e31250a1/ar2204e",
          "WAN 2个千兆电口加1个千兆Combo；内存512MB，闪存512MB；最大功耗30瓦，典型25瓦；部件号02350KGS",
          "英文硬件描述标题是 AR2204E。密度表没有写 LAN。没有抄已有的 AR2204，也没有抄 AR2204-27GE 的 24 个 LAN。",
          rows(("接口", "端口", "标配只写WAN 2个千兆电口和1个千兆Combo"),
               ("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗30瓦，典型功耗25瓦"))),
    exact("NET-02869", "AR2220-AC", EDOC + "dbb34edd/ar2220-ac",
          "WAN 1个千兆Combo加2个千兆电口；内存2GB，闪存16MB，Micro SD 2GB；最大功耗65瓦，典型47瓦；四核600MHz",
          "英文硬件描述标题是 AR2220-AC，部件号 02352934。没有抄已有的 AR2220-DC，也没有抄 AR2220。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo和2个千兆电口"),
               ("系统", "内存", "内存2GB，四核600MHz"),
               ("存储", "闪存", "闪存16MB，Micro SD 2GB"),
               ("电源", "功耗", "最大功耗65瓦，典型功耗47瓦"))),
    exact("NET-02875", "AR2240C", EDOC + "140700cc/ar2240c",
          "WAN 4个千兆电口加2个千兆Combo加4个千兆光口；内存2GB，闪存32MB，Micro SD 2GB；最大功耗125瓦，典型110瓦；六核1.2GHz",
          "英文硬件描述标题是 AR2240C。同一张表的三个部件号口数和功耗相同。高度 88.1 毫米，页面没有写 U。没有抄已有的 AR2240。",
          rows(("接口", "端口", "标配：WAN 4个千兆电口、2个千兆Combo和4个千兆光口"),
               ("系统", "内存", "内存2GB，六核1.2GHz"),
               ("存储", "闪存", "闪存32MB，Micro SD 2GB"),
               ("电源", "功耗", "最大功耗125瓦，典型功耗110瓦"))),
]

UNWRITTEN = [
    miss("NET-02827", "AR169FGVW-L", EXPIRED, AR160),
    miss("NET-02828", "AR169FGW-L", EXPIRED, AR160),
    miss("NET-02829", "AR169FVW", EXPIRED, AR160),
    miss("NET-02831", "AR169G-L", EXPIRED, AR160),
    miss("NET-02833", "AR169JFVW-4B4S", EXPIRED, AR160),
    miss("NET-02834", "AR169-P-M9", EXPIRED, AR160),
    miss("NET-02835", "AR169RW-P-M9", EXPIRED, AR160),
    miss("NET-02836", "AR169W", EXPIRED, AR160),
    miss("NET-02837", "AR169W-P-M9", EXPIRED, AR160),
    miss("NET-02838", "AR201", EXPIRED, AR200),
    miss("NET-02840", "AR201V", EXPIRED, AR200),
    miss("NET-02841", "AR201VW-P", EXPIRED, AR200),
    miss("NET-02842", "AR206", EXPIRED, AR200),
    miss("NET-02843", "AR207", EXPIRED, AR200),
    miss("NET-02844", "AR207G-HSPA-7", "目录写的是 AR207G-HSPA+7，和库内写法不是空格或连字符差别，所以不改名、不抄那一节。", AR200),
    miss("NET-02845", "AR207-S", EXPIRED, SDOC),
    miss("NET-02846", "AR207V", EXPIRED, AR200),
    miss("NET-02847", "AR207V-P", EXPIRED, AR200),
    miss("NET-02848", "AR207VW", EXPIRED, AR200),
    miss("NET-02849", "AR208E", EXPIRED, AR200),
    miss("NET-02850", "AR2200", EXPIRED, AR2200),
    miss("NET-02851", "AR2200-S", EXPIRED, SDOC),
    miss("NET-02852", "AR2201-48FE", EXPIRED, AR2200),
    miss("NET-02853", "AR2202-48FE", EXPIRED, AR2200),
    miss("NET-02855", "AR2204-24GE", EXPIRED, AR2200),
    miss("NET-02858", "AR2204-27GE-S", EXPIRED, SDOC),
    miss("NET-02859", "AR2204-48GE-P", EXPIRED, AR2200),
    miss("NET-02860", "AR2204-51GE", EXPIRED, AR2200),
    miss("NET-02861", "AR2204-51GE-P", EXPIRED, AR2200),
    miss("NET-02862", "AR2204-51GE-R", EXPIRED, AR2200),
    miss("NET-02864", "AR2204E-D", EXPIRED, AR2200),
    miss("NET-02865", "AR2204E-D-27GE", EXPIRED, AR2200),
    miss("NET-02866", "AR2204-S", EXPIRED, SDOC),
    miss("NET-02867", "AR2204XE", EXPIRED, AR2200),
    miss("NET-02868", "AR2220", EXPIRED, AR2200),
    miss("NET-02871", "AR2220E", EXPIRED, AR2200),
    miss("NET-02872", "AR2220E-S", EXPIRED, SDOC),
    miss("NET-02876", "AR2240C-S", EXPIRED, SDOC),
    miss("NET-02878", "AR2504-D-H", "只看到电源模块配套表，没有该型号自己的规格表。不把模块的 60 瓦当成整机功耗。", "https://support.huawei.com/enterprise/zh/doc/EDOC1000061500/c9a747f0"),
    miss("NET-02879", "AR2504E-H", "电源模块配套表点了 AR2504E-H，没有该型号自己的规格表。不把模块的 60 瓦当成整机功耗。", "https://support.huawei.com/enterprise/zh/doc/EDOC1000061500/c9a747f0"),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        raise RuntimeError(len(ids))
    expected = {f"NET-{number:05d}" for number in range(2825, 2880)} - set(SKIPPED)
    if set(ids) != expected:
        raise RuntimeError(set(ids) ^ expected)
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "25瓦" not in text["NET-02825"] or "4个Wi-Fi" not in text["NET-02825"] or "LTE" in text["NET-02825"] or "17.8" in text["NET-02825"] or "33.8" in text["NET-02825"]:
        raise RuntimeError("AR169EW")
    if "17.8" not in text["NET-02826"] or "02356376" not in text["NET-02826"] or "1GB" in text["NET-02826"] or "Wi-Fi" in text["NET-02826"]:
        raise RuntimeError("AR169F")
    if "33.8" not in text["NET-02830"] or "8个FXS" not in text["NET-02830"] or "4个Wi-Fi" in text["NET-02830"] or "25瓦" in text["NET-02830"]:
        raise RuntimeError("AR169FVW-8S")
    if "35B" not in text["NET-02832"] or "FXS" in text["NET-02832"] or "33.8" in text["NET-02832"]:
        raise RuntimeError("AR169JFVW-2S")
    if "12.3" not in text["NET-02839"] or "千兆" in text["NET-02839"]:
        raise RuntimeError("AR201-S")
    if "24个千兆电口" not in text["NET-02856"] or "02350JGM" not in text["NET-02856"] or "PoE" in text["NET-02856"] or "65瓦" in text["NET-02856"]:
        raise RuntimeError("AR2204-27GE")
    if "PoE" not in text["NET-02857"] or "02350JUD" not in text["NET-02857"] or "24个" in text["NET-02857"]:
        raise RuntimeError("AR2204-27GE-P")
    if "02350KGS" not in text["NET-02863"] or "只写WAN" not in text["NET-02863"] or "24个" in text["NET-02863"] or "PoE" in text["NET-02863"]:
        raise RuntimeError("AR2204E")
    if "65瓦" not in text["NET-02869"] or "闪存16MB" not in text["NET-02869"] or "内存2GB" not in text["NET-02869"] or "125瓦" in text["NET-02869"]:
        raise RuntimeError("AR2220-AC")
    if "125瓦" not in text["NET-02875"] or "4个千兆光口" not in text["NET-02875"] or "65瓦" in text["NET-02875"] or "1U" in text["NET-02875"] or "2U" in text["NET-02875"]:
        raise RuntimeError("AR2240C")
    if any(row.get("downlink") or row.get("uplink") or row.get("rack") for row in rows_all):
        raise RuntimeError("ports")
    if any(OLD in (row.get("basis") or "") for row in rows_all):
        raise RuntimeError("old basis")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts.get("完全匹配") != 10 or counts.get("仍未找到") != 40 or sum(counts.values()) != 50:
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
            raise RuntimeError(f"{row['standard_id']} {device.model!r} {device.spec_product_id}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped, spec_id in SKIPPED.items():
        device = one(db, skipped)
        if device.spec_product_id != spec_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model)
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
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model) != snap:
            raise RuntimeError(skipped)
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 2218 or detail.cell(2218, 2).value != "NET-02824" or detail.cell(2168, 2).value != "NET-02773":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if third_ws.max_row != 382 or pending.max_row != 189 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    changed = set()
    for excel_row in range(2, detail.max_row + 1):
        model = detail.cell(excel_row, 4).value
        if model not in BASIS_MODELS:
            continue
        basis = detail.cell(excel_row, 12).value or ""
        if OLD not in basis or detail.cell(excel_row, 5).value != "仍未找到":
            raise SystemExit(f"名单里的依据不对 {detail.cell(excel_row, 2).value} {model}")
        _put(detail, excel_row, 12, NEW)
        if OLD in str(detail.cell(excel_row, 16).value or ""):
            _put(detail, excel_row, 16, NEW)
        changed.add(model)
    if changed != BASIS_MODELS:
        raise SystemExit(f"改依据 {sorted(BASIS_MODELS - changed)}")
    if detail.max_row != 2218:
        raise SystemExit("改依据时行数变了")
    tail = [detail.cell(2218, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    ordered = sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1]))
    for row in ordered:
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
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
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
    if detail.max_row != 2268 or detail.cell(2219, 2).value != "NET-02825" or detail.cell(2268, 2).value != "NET-02879":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(2219, 2).value} {detail.cell(2268, 2).value}")
    if [detail.cell(2218, col).value for col in range(1, 17)] != tail:
        raise SystemExit("2218 被改了")
    if third_ws.max_row != 382 or pending.max_row != 189 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02825 至 NET-02879 跳过已有规格的 5 条后这 50 条：完全匹配 10，系列级参数 0，三方 0，仍未找到 40，待核 0，并入别名 0。另外把 24 条旧依据改成页面已过期。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 10, 40, "basis", len(changed))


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

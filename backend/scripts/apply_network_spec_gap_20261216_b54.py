"""追加这 50 条华为交换机。两边数字对不上的待核，不写口数。"""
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
from app.models.device_spec import DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
HW = "华为/HUAWEI"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + urllib.parse.quote(keyword)


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": []}


def pending(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": []}


def merged(standard_id, model, url, basis, target, target_id):
    return {
        "standard_id": standard_id, "model": model, "disposition": "并入别名", "url": url,
        "basis": basis, "fields": [], "target": target, "target_id": target_id,
    }


ROWS = [
    miss("NET-03487", "LS-S3528G", zol("LS-S3528G"),
         "中关村打开的标题是综合搜索，没有标题正好是 LS-S3528G 的参数页。没有猜成 S3528，也没有抄博达的 S3528。"),
    miss("NET-03488", "LS-S3552G", zol("LS-S3552G"),
         "中关村打开的标题是综合搜索，没有标题正好是 LS-S3552G 的参数页。没有猜成不带 LS 的型号。"),
    miss("NET-03489", "Quidway S3526C", zol("Quidway S3526C"),
         "中关村打开的标题是综合搜索，没有这个全称。没有并进带直流的型号。"),
    miss("NET-03490", "Quidway S3526C-DC48", zol("Quidway S3526C-DC48"),
         "中关村打开的标题是综合搜索。DC48 没有并进不带直流的 S3526C。"),
    miss("NET-03491", "Quidway S3526E-FM", zol("Quidway S3526E-FM"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄 FS。"),
    miss("NET-03492", "Quidway S3526E-FS", zol("Quidway S3526E-FS"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄 FM。"),
    miss("NET-03493", "Quidway S3526FM", zol("Quidway S3526FM"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄 FS。"),
    miss("NET-03494", "Quidway S3526FS", zol("Quidway S3526FS"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄 FM。"),
    miss("NET-03495", "Quidway S3528G-DC48", zol("Quidway S3528G-DC48"),
         "中关村打开的标题是综合搜索。没有并进 LS-S3528G，也没有抄不带直流的口数。"),
    miss("NET-03496", "S3700-26C-HI", zol("S3700-26C-HI"),
         "官网彩页的型号表里没有 S3700-26C-HI。中关村打开的标题是综合搜索。没有抄 28 口或 52 口。"),
    pending("NET-03501", "S3700-28TP-EI-MC-AC", "https://detail.zol.com.cn/switches/index263069.shtml",
            "中关村标题是华为S3700-28TP-EI-MC(AC)，写24个百兆电口、2个千兆光口、2个Combo，包转发率9.6Mpps。官网彩页外观标题是 S3700-28TP-EI-MC-AC，写4个千兆SFP、2个Combo、2个监控口，包转发率14.1Mpps。两处对不上，没有写入。"),
    miss("NET-03506", "S3700-28TP-SI/EI", zol("S3700-28TP-SI/EI"),
         "官网没有标题是 S3700-28TP-SI/EI 的硬件小节。彩页把 SI-AC 和 EI-AC 写在同一段。没有挑其中一款的口数。"),
    miss("NET-03521", "LS-3928F-EI", zol("LS-3928F-EI"),
         "中关村打开的标题是综合搜索。没有猜成 S3928F-EI。"),
    miss("NET-03522", "LS-3952P-SI-AC", zol("LS-3952P-SI-AC"),
         "中关村打开的标题是综合搜索。没有猜成 S3952P-SI。"),
    miss("NET-03523", "S3928F-EI", zol("S3928F-EI"),
         "中关村打开的标题是综合搜索，没有这个全称。没有抄 P 款或 TP 款。"),
    miss("NET-03524", "S3928P-EI", zol("S3928P-EI"),
         "中关村打开的标题是综合搜索。没有抄 SI，也没有抄 F 款。"),
    miss("NET-03525", "S3928P-SI", zol("S3928P-SI"),
         "中关村打开的标题是综合搜索。没有抄 EI。"),
    miss("NET-03526", "S3928TP", zol("S3928TP"),
         "中关村打开的标题是综合搜索。没有抄带 SI 的型号。"),
    miss("NET-03527", "S3928TP-SI", zol("S3928TP-SI"),
         "中关村打开的标题是综合搜索。没有抄不带 SI 的 S3928TP。"),
    miss("NET-03528", "S3952P-EI", zol("S3952P-EI"),
         "中关村打开的标题是综合搜索。没有抄 SI，也没有抄 28 口。"),
    miss("NET-03529", "S3952P-SI", zol("S3952P-SI"),
         "中关村打开的标题是综合搜索。没有抄 EI。"),
    miss("NET-03530", "Quidway S5012G-DC48", zol("Quidway S5012G-DC48"),
         "中关村打开的标题是综合搜索。DC48 没有并进 S5012G。"),
    miss("NET-03531", "Quidway S5012T-12/10GBC", zol("Quidway S5012T-12/10GBC"),
         "中关村打开的标题是综合搜索。斜杠前后的数字没有当成口数，也没有并进 S5012T。"),
    miss("NET-03532", "Quidway S5024G-24/20TP", zol("Quidway S5024G-24/20TP"),
         "中关村打开的标题是综合搜索。没有按斜杠前后的数字写口数，也没有并进 S5024G。"),
    miss("NET-03533", "Quidway S5024G-24/20TP-DC48", zol("Quidway S5024G-24/20TP-DC48"),
         "中关村打开的标题是综合搜索。没有并进不带 DC48 的型号。"),
    miss("NET-03534", "S5012G", zol("S5012G"),
         "中关村打开的标题是综合搜索。带直流的 Quidway 型号没有写入，这一条也没有并入。"),
    miss("NET-03535", "S5012T", zol("S5012T"),
         "中关村打开的标题是综合搜索。带斜杠的型号不是这一条，没有并入。"),
    miss("NET-03536", "S5016P-CN", zol("S5016P-CN"),
         "中关村打开的标题是综合搜索，没有这个全称。"),
    miss("NET-03537", "S5024G", zol("S5024G"),
         "中关村打开的标题是综合搜索。带斜杠的型号不是这一条，没有并入。"),
    miss("NET-03538", "Quidway S5324TP-PWR-SI", zol("Quidway S5324TP-PWR-SI"),
         "中关村打开的标题是综合搜索。没有抄不带 PWR 的口数，也没有并入，因为没有打开到这个全称的参数页。"),
    pending("NET-03539", "Quidway S5324TP-SI-AC", "https://detail.zol.com.cn/switches/index221472.shtml",
            "中关村标题是华为Quidway S5324TP-SI-AC，端口描述是24个千兆电口加4个Combo。产品描述外观图标题是 S5324TP-SI-AC，写的是20个千兆电口加4个Combo。没有写入。"),
    pending("NET-03540", "Quidway S5328C-EI", "https://detail.zol.com.cn/switches/index172734.shtml",
            "中关村标题是华为Quidway S5328C-EI，端口描述是24个千兆电口加4个SFP。产品描述外观图是24个千兆电口和前插卡槽，没有4个固定光口。没有写入。"),
    miss("NET-03541", "Quidway S5348TP-SI-AC", zol("Quidway S5348TP-SI-AC"),
         "中关村打开的标题是综合搜索，没有这个全称。没有并进括号写法，也没有抄 PWR。"),
    pending("NET-03542", "Quidway S5352C-SI", "https://detail.zol.com.cn/switches/index254486.shtml",
            "中关村标题是华为Quidway S5352C-SI，端口描述是48个千兆电口加4个SFP，背板写成128bps。产品描述外观图是48个千兆电口和插卡槽。没有写入，也没有抄 EI。"),
    miss("NET-03543", "S5300-28C-PWR-EI", zol("S5300-28C-PWR-EI"),
         "中关村打开的标题是综合搜索。没有抄 52 口，也没有把电源模块的 250 瓦或 500 瓦写成整机功耗。"),
    miss("NET-03544", "S5300-52C-PWR-EI", zol("S5300-52C-PWR-EI"),
         "中关村打开的标题是综合搜索。没有抄 28 口。"),
    miss("NET-03545", "S5324TP-PWR-SI", zol("S5324TP-PWR-SI"),
         "中关村打开的标题是综合搜索。带 Quidway 的那一条也没有写入，没有并入。"),
    miss("NET-03546", "S5324TP-SI(DC)", zol("S5324TP-SI(DC)"),
         "中关村打开的标题是综合搜索。没有抄交流款，也没有并进 SI-AC。"),
    merged("NET-03547", "S5324TP-SI-AC", "https://detail.zol.com.cn/switches/index221472.shtml",
           "页面标题是华为Quidway S5324TP-SI-AC。去掉前缀后和这一条相同，并入 NET-03539，没有再写一套口数。",
           "Quidway S5324TP-SI-AC", "NET-03539"),
    merged("NET-03548", "S5328C-EI", "https://detail.zol.com.cn/switches/index172734.shtml",
           "页面标题是华为Quidway S5328C-EI。去掉前缀后和这一条相同，并入 NET-03540，没有再写一套口数。",
           "Quidway S5328C-EI", "NET-03540"),
    pending("NET-03549", "S5328C-EI-24S", "https://detail.zol.com.cn/switches/index172694.shtml",
            "中关村标题是华为Quidway S5328C-EI-24S，端口描述是24个百兆或千兆光口加4个Combo。产品描述外观图是20个百兆或千兆光口加4个Combo。没有写入，也没有抄不带 24S 的型号。"),
    miss("NET-03550", "S5328C-PWR-EI", zol("S5328C-PWR-EI"),
         "中关村打开的标题是综合搜索。没有抄不带 PWR 的型号，也没有抄 SI。"),
    miss("NET-03551", "S5328C-PWR-SI", zol("S5328C-PWR-SI"),
         "中关村打开的标题是综合搜索。没有抄 EI，也没有抄不带 PWR 的型号。"),
    pending("NET-03552", "S5328C-SI", "https://detail.zol.com.cn/switches/index243611.shtml",
            "中关村标题是华为Quidway S5328C-SI，端口描述是24个千兆电口加4个SFP。产品描述外观图是20个千兆电口加4个Combo。没有写入。"),
    miss("NET-03553", "S5335", zol("S5335"),
         "这是系列名。中关村打开的标题是综合搜索。新的 S530 硬件描述是 S530-24T4XE 这一代，不是这一条。没有写入某一款的口数。"),
    pending("NET-03554", "S5348TP-PWR-SI", "https://detail.zol.com.cn/switches/index254492.shtml",
            "中关村标题是华为Quidway S5348TP-PWR-SI，端口描述是48个千兆电口加4个Combo，没有写PoE。产品描述外观图是44个PoE+千兆电口加4个Combo。没有写入。"),
    miss("NET-03555", "S5348TP-SI(AC)", zol("S5348TP-SI(AC)"),
         "中关村打开的标题是综合搜索。没有打开到这个全称，所以没有并进连字符写法，也没有抄直流或 PWR。"),
    miss("NET-03556", "S5348TP-SI(DC)", zol("S5348TP-SI(DC)"),
         "中关村打开的标题是综合搜索。没有抄交流款。"),
    miss("NET-03557", "S5352C-EI", zol("S5352C-EI"),
         "中关村打开的标题是综合搜索。没有抄 SI，也没有抄 PWR。"),
    miss("NET-03558", "S5352C-PWR-EI", zol("S5352C-PWR-EI"),
         "中关村打开的标题是综合搜索。没有抄不带 PWR 的型号。"),
]


def check_lists() -> None:
    if len(ROWS) != 50 or len({row["standard_id"] for row in ROWS}) != 50:
        raise RuntimeError("count")
    shared = {
        "https://detail.zol.com.cn/switches/index221472.shtml",
        "https://detail.zol.com.cn/switches/index172734.shtml",
    }
    urls = [row["url"] for row in ROWS]
    extras = [url for url in urls if urls.count(url) > 1 and url not in shared]
    if extras or any(urls.count(url) != 2 for url in shared):
        raise RuntimeError("links")
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"仍未找到": 41, "待核": 7, "并入别名": 2}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46437:
        raise RuntimeError("spec id")
    kept_pwr = one(db, "NET-03419")
    kept_si = one(db, "NET-03420")
    if kept_pwr.spec_product_id != 46429 or kept_si.spec_product_id != 46437:
        raise RuntimeError("frozen")
    pwr_summary, si_summary = kept_pwr.spec_summary, kept_si.spec_summary
    prices = {}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HW or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    dump_database()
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
        if item.spec_product_id or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
        if row["disposition"] == "并入别名":
            if not item.is_archived or not item.archive_reason.startswith("并入"):
                raise RuntimeError(row["standard_id"])
            if row["model"] not in (one(db, row["target_id"]).alias or ""):
                raise RuntimeError(row["standard_id"])
        else:
            expected_alias = alias
            if row["standard_id"] == "NET-03539":
                expected_alias = f"{alias}; S5324TP-SI-AC" if alias else "S5324TP-SI-AC"
            elif row["standard_id"] == "NET-03540":
                expected_alias = f"{alias}; S5328C-EI" if alias else "S5328C-EI"
            if item.is_archived or item.alias != expected_alias:
                raise RuntimeError(row["standard_id"])
    if one(db, "NET-03419").spec_summary != pwr_summary or one(db, "NET-03420").spec_summary != si_summary:
        raise RuntimeError("frozen")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46437:
        raise RuntimeError("spec grew")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, pending_sheet, alias = wb["明细"], wb["待核"], wb["并入别名"]
    if detail.cell(2718, 2).value != "NET-03486" or detail.cell(2668, 2).value != "NET-03397":
        raise SystemExit("明细边界不对")
    if pending_sheet.max_row != 214 or wb["三方来源"].max_row != 427 or alias.max_row != 35:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, 2719)}
    start = 2719
    pending_added = alias_added = 0
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        excel_row = start + offset
        alias_written = row["model"] if row["disposition"] == "并入别名" else ""
        values = [
            "网络", row["standard_id"], HW, row["model"], row["disposition"], row.get("target") or row["model"], alias_written,
            row["url"], None, 0, None, row["basis"], None, None, None,
            None if row["disposition"] == "并入别名" else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if row["disposition"] == "待核":
            pending_added += 1
            pending_row = pending_sheet.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending_sheet, pending_row, col, cell)
        elif row["disposition"] == "并入别名":
            alias_added += 1
            alias_row = alias.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["model"], row["target"], row["target_id"], row["model"], row["basis"]], 1):
                _put(alias, alias_row, col, cell)
    if detail.cell(2718, 2).value != "NET-03486" or detail.cell(2719, 2).value != "NET-03487" or detail.cell(2768, 2).value != "NET-03558":
        raise SystemExit("追加不对")
    if pending_added != 7 or alias_added != 2 or pending_sheet.max_row != 221 or alias.max_row != 37 or wb["三方来源"].max_row != 427:
        raise SystemExit("附表被改")
    ids = [detail.cell(row, 2).value for row in range(2719, 2769)]
    if ids != [row["standard_id"] for row in ROWS]:
        raise SystemExit("顺序不对")
    detail.auto_filter.ref = "A1:P2768"
    pending_sheet.auto_filter.ref = f"A1:F{pending_sheet.max_row}"
    alias.auto_filter.ref = f"A1:G{alias.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 41，待核 7，并入别名 2。两边口数对不上的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 0, 41, 7, 2)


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

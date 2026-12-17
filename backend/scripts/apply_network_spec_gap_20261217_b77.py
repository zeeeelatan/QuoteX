"""追加迈普这 50 条。已写入的规格、46578 和待核行不改。"""
from __future__ import annotations

import os
import shutil
import subprocess
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b77"
START = 3719
MP = "迈普/MAIPU"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46769))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = (
    [f"NET-{n:05d}" for n in range(5114, 5142)]
    + ["NET-05143", "NET-05144", "NET-05146", "NET-05147", "NET-05148", "NET-05149"]
    + [f"NET-{n:05d}" for n in range(5152, 5159)]
    + [f"NET-{n:05d}" for n in range(5162, 5166)]
    + ["NET-05168"]
    + [f"NET-{n:05d}" for n in range(5170, 5174)]
)
P8120 = "https://www.maipu.com/Goods/Details/1276"
P185 = "https://www.maipu.com/Goods/Details/1088"
P4330 = "https://www.maipu.com/Goods/Details/1128"
P2900 = "https://www.maipu.com/Goods/Details/1186"
P7500 = "https://www.maipu.com/Goods/Details/1272"
VG32 = "https://www.maipu.com/Goods/Details/774"
VGX = "https://www.maipu.com/Goods/Details/775"
PDFS: dict[str, tuple[str, str]] = {}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963",
)


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": "迈普", "site": "迈普",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


ROWS = [
    miss("NET-05114", "T3000-08B", zol("迈普 T3000-08B"),
         "迈普官网和中关村都没有标题正好是 T3000-08B 的槽位列。没有和仍未找到的 T3000-08A 并，也没有从08猜槽位。"),
    miss("NET-05115", "T4000-16GF2XF", zol("迈普 T4000-16GF2XF"),
         "中关村打开到的是舒客电动牙刷。迈普官网没有标题正好是 T4000-16GF2XF 的端口列。没有从16猜口数。"),
    miss("NET-05116", "T4320-28TF", zol("迈普 T4320-28TF"),
         "迈普官网和中关村都没有标题正好是 T4320-28TF 的端口列。没有从28猜口数，TF 没有和 F 并。"),
    miss("NET-05117", "T4320-52F", zol("迈普 T4320-52F"),
         "迈普官网和中关村都没有标题正好是 T4320-52F 的端口列。没有和 52TF 并，也没有从52猜口数。"),
    miss("NET-05118", "T4320-52TF", zol("迈普 T4320-52TF"),
         "迈普官网和中关村都没有标题正好是 T4320-52TF 的端口列。没有抄 52F，也没有从52猜口数。"),
    miss("NET-05119", "T4320-56TXQF", zol("迈普 T4320-56TXQF"),
         "迈普官网和中关村都没有标题正好是 T4320-56TXQF 的端口列。没有从56猜口数，也没有抄 52TF。"),
    miss("NET-05120", "T5100-48GT2QP", zol("迈普 T5100-48GT2QP"),
         "中关村打开到的是音箱。迈普官网没有标题正好是 T5100-48GT2QP 的端口列。没有从型号里的数字猜口数。"),
    miss("NET-05121", "T5500-24GT4Q", zol("迈普 T5500-24GT4Q"),
         "迈普官网和中关村都没有标题正好是 T5500-24GT4Q 的端口列。没有从24猜口数，也没有抄 T5100。"),
    miss("NET-05122", "T5820-54XF", zol("迈普 T5820-54XF"),
         "迈普官网和中关村都没有标题正好是 T5820-54XF 的端口列。没有从54猜口数，也没有抄 NSS5820。"),
    miss("NET-05123", "T6100-48XF4QP", zol("迈普 T6100-48XF4QP"),
         "迈普官网和中关村都没有标题正好是 T6100-48XF4QP 的端口列。没有从48猜口数。机箱高度栏没有改。"),
    miss("NET-05124", "T6500-48XF2QP", zol("迈普 T6500-48XF2QP"),
         "中关村打开到的是翻译机。迈普官网没有标题正好是 T6500-48XF2QP 的端口列。没有从48猜口数。"),
    miss("NET-05125", "MyPower VG2000", VGX,
         "系列页标题是 VG2000-X，页面打不开。没有把某一款的口数写成不带后缀的 VG2000，也没有抄 VG6500。"),
    miss("NET-05126", "MyPower VG2000-16", zol("迈普 VG2000-16"),
         "迈普官网和中关村都没有标题正好是 VG2000-16 的端口列。没有从16猜口数，也没有抄 VG2000-32。"),
    miss("NET-05127", "MyPower VG2000-32", VG32,
         "目录点了 VG2000-32，产品页打不开。没有从32猜成 E1 口数，也没有改用三方。"),
    miss("NET-05128", "MyPower VG2000-32S", zol("迈普 VG2000-32S"),
         "没有标题正好是 VG2000-32S 的端口列。没有和 VG2000-32 并，也没有从32猜口数。"),
    miss("NET-05129", "MyPower VG2000-48S", zol("迈普 VG2000-48S"),
         "迈普官网和中关村都没有标题正好是 VG2000-48S 的端口列。没有从48猜口数，也没有抄 32S。"),
    miss("NET-05130", "MyPower VG2000-64S", zol("迈普 VG2000-64S"),
         "迈普官网和中关村都没有标题正好是 VG2000-64S 的端口列。没有从64猜口数。"),
    miss("NET-05131", "MyPower VG2000-8", zol("迈普 VG2000-8"),
         "迈普官网和中关村都没有标题正好是 VG2000-8 的端口列。没有从8猜口数，也没有抄 VG2000-16。"),
    miss("NET-05132", "MyPower VG6500", zol("迈普 VG6500"),
         "中关村打开到的是熊猫收音机。迈普官网没有标题正好是 VG6500 的端口列。没有抄 VG2000。"),
    miss("NET-05133", "MyPower VGA600-4S1O5FE", zol("迈普 VGA600-4S1O5FE"),
         "迈普官网和中关村都没有标题正好是 VGA600-4S1O5FE 的端口列。没有把型号里的4、1、5拆成口数。"),
    miss("NET-05134", "MyPower WA2000 (D)", zol("迈普 WA2000 (D)"),
         "迈普官网和中关村都没有标题正好是 WA2000 (D) 的端口列。D 没有写成直流功耗，也没有去掉。"),
    miss("NET-05135", "MyPower WA2600-626-PE", zol("迈普 WA2600-626-PE"),
         "现售无线页没有 626-PE。中关村打开到的是酸奶机。没有和 630-PE 并，也没有抄别的 WA2600。"),
    miss("NET-05136", "MyPower WA2600-630-PE", zol("迈普 WA2600-630-PE"),
         "现售无线页没有 630-PE。中关村打开到的是刻字机。没有和 626-PE 并。"),
    miss("NET-05137", "MyPower WNG6000", zol("迈普 WNG6000"),
         "中关村打开到的是键盘。迈普官网没有标题正好是 WNG6000 的端口列。"),
    miss("NET-05138", "MyPower VC8100-S", zol("迈普 VC8100-S"),
         "打开到的平台页标题是 VC8100，不是 VC8100-S。没有把不带 S 的并进来，也没有抄 VC8120。"),
    miss("NET-05139", "MyPower VC8105", zol("迈普 VC8105"),
         "迈普官网和中关村都没有标题正好是 VC8105 的规格列。没有从8105猜槽位，也没有抄 VC8120。"),
    miss("NET-05140", "MyPower VC8110", zol("迈普 VC8110"),
         "迈普官网和中关村都没有标题正好是 VC8110 的规格列。没有从8110猜槽位，也没有抄 VC8120。"),
    exact("NET-05141", "MyPower VC8120", P8120, "1个硬盘扩展槽；不大于80瓦",
          "规格小节的标题是 VC8120 Softswitch Server。硬盘扩展槽1个，没有写成固定口。功耗不大于80瓦。440×260×44毫米不是U。订货行标题也是 MyPower VC8120。没有抄到 VC8100-S、VC8105、VC8110。",
          [("结构", "槽位", "1个硬盘扩展槽"), ("电源", "设备功耗", "不大于80瓦")]),
    miss("NET-05143", "NSR2900X-04", P2900,
         "产品页的型号是 NSR2900X-14D，不是 NSR2900X-04。没有从04猜槽位，也没有抄 14D 的口数。"),
    miss("NET-05144", "NSR6000X-08", zol("迈普 NSR6000X-08"),
         "现售核心路由器是 NSR8000X-08，不是 NSR6000X-08。中关村打开到的是游戏机。没有从08猜槽位，也没有抄 NSR7300X-08 的35Gbps。"),
    miss("NET-05146", "NSR7500X-04", P7500,
         "产品页的型号是 NSR7500X-04E，不是 NSR7500X-04。没有把 04E 的4个业务槽和140Gbps抄过来，也没有抄 MP7500X-04，更没有把待核的 MP7500X-10 写进来。"),
    miss("NET-05147", "NSR7500X-10", zol("迈普 NSR7500X-10"),
         "中关村打开到的是 NETGEAR R7500。迈普官网没有标题正好是 NSR7500X-10 的槽位列。没有从10猜槽位，也没有抄 NSR7500X-04E。"),
    miss("NET-05148", "NSS12800-03", P185,
         "打开到的核心交换机是 NSS18500-04 和 NSS18500-08，没有 NSS12800-03 的列。没有从03猜槽位，也没有抄 28.8Tbps。"),
    miss("NET-05149", "NSS12800-08", P185,
         "同一页没有 NSS12800-08 的列。没有从08猜槽位，也没有抄 NSS18500-08 的57.6Tbps。"),
    miss("NET-05152", "NSS3320-32TF-AC", zol("迈普 NSS3320-32TF-AC"),
         "迈普官网和中关村都没有标题正好是 NSS3320-32TF-AC 的端口列。没有从32猜口数，也没有抄 SM3320。"),
    miss("NET-05153", "NSS3320-52TF", zol("迈普 NSS3320-52TF"),
         "中关村打开到的是游戏机。没有标题正好是 NSS3320-52TF 的端口列。没有抄 32TF，也没有从52猜口数。"),
    miss("NET-05154", "NSS4320-32TF-AC", P4330,
         "打开到的系列是 NSS4330，列出的是 32TXF 等，不是 NSS4320-32TF-AC。没有抄已经有规格的 448Gbps，也没有从32猜口数。"),
    miss("NET-05155", "NSS4320-52F", P4330,
         "同一页没有 NSS4320-52F 的列。新闻里的 NSS4320-52TF 不是这一款，F 和 TF 没有并。"),
    miss("NET-05156", "NSS4320-54TXF", P4330,
         "同一页没有 NSS4320-54TXF 的列。没有抄 NSS4330-56TXF 的496Gbps，TXF 没有和其他后缀并。"),
    miss("NET-05157", "NSS4320-56TF", P4330,
         "同一页没有 NSS4320-56TF 的列。没有从56猜口数，TF 没有和 TXF、TXQFP 并。"),
    miss("NET-05158", "NSS4320-56TXQFP", P4330,
         "同一页没有 NSS4320-56TXQFP 的列。没有抄 NSS4330，也没有从56猜口数。"),
    miss("NET-05162", "NSS5820-30XF", zol("迈普 NSS5820-30XF"),
         "迈普官网和中关村都没有标题正好是 NSS5820-30XF 的端口列。没有从30猜口数，也没有抄 NSS5810-26XF 的640Gbps和880Gbps。"),
    miss("NET-05163", "NSS5820-30XQFP", zol("迈普 NSS5820-30XQFP"),
         "迈普官网和中关村都没有标题正好是 NSS5820-30XQFP 的端口列。XF 和 XQFP 没有并，也没有抄 30XF。"),
    miss("NET-05164", "NSS5820-54XF", zol("迈普 NSS5820-54XF"),
         "新闻只点了 NSS5820-54XF 的名字，没有这一款的端口列。中关村打开到的是三星 S5820。没有抄 NSS5830-56XQFP。"),
    miss("NET-05165", "NSS5820-54XQFP", zol("迈普 NSS5820-54XQFP"),
         "新闻写的是 S5820-54XQFP，不是 NSS5820-54XQFP。没有把那一页的48个10G抄过来，也没有和 54XF 并。"),
    miss("NET-05168", "RM1800-35E-AC", zol("迈普 RM1800-35E-AC"),
         "中关村打开到的是鼠标。迈普官网没有标题正好是 RM1800-35E-AC 的端口列。没有和已经有规格的 RM1800-35W-AC 并，也没有抄120Kpps。"),
    miss("NET-05170", "SM1100-16FET-AC", zol("迈普 SM1100-16FET-AC"),
         "迈普官网和中关村都没有标题正好是 SM1100-16FET-AC 的端口列。没有从16猜口数，FET 没有和 GET 并。"),
    miss("NET-05171", "SM1100-16GET-AC", zol("迈普 SM1100-16GET-AC"),
         "迈普官网和中关村都没有标题正好是 SM1100-16GET-AC 的端口列。没有抄 16FET，也没有从16猜口数。"),
    miss("NET-05172", "SM1100-24FET-AC", zol("迈普 SM1100-24FET-AC"),
         "迈普官网和中关村都没有标题正好是 SM1100-24FET-AC 的端口列。没有从24猜口数，也没有抄 SM1100-48FET-AC。"),
    miss("NET-05173", "SM1100-24GET-AC", zol("迈普 SM1100-24GET-AC"),
         "中关村打开到的是无线安防产品。没有标题正好是 SM1100-24GET-AC 的端口列。没有和 24FET 并，也没有抄 48FET。"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen, urls = [], {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + row.get("summary", "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
    if seen != TARGET_IDS or len(ROWS) != 50:
        raise RuntimeError((len(ROWS), len(TARGET_IDS), [a for a, b in zip(seen, TARGET_IDS) if a != b][:8]))
    if counts != {"完全匹配": 1, "仍未找到": 49}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 2:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls.values()))


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (relative, url) in PDFS.items():
        dests = [ROOT / "data" / "device_specs" / "pdfs" / relative, MAIN_PDF / relative]
        for dest in dests:
            dest.parent.mkdir(parents=True, exist_ok=True)
        target = dests[0]
        if not target.exists() or target.stat().st_size < 1000:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=60) as response, target.open("wb") as handle:
                shutil.copyfileobj(response, handle)
        if target.read_bytes()[:4] != b"%PDF":
            raise RuntimeError(relative)
        if dests[1].resolve() != target.resolve():
            shutil.copy2(target, dests[1])
        saved[key] = relative
    return saved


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
        item.is_archived, item.archive_reason,
    )


def apply(db: Session, pdfs: dict[str, str]) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46768:
        raise RuntimeError("spec id")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != MP or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = relative
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 1 or new_ids[0] <= 46768 or new_ids != list(range(new_ids[0], new_ids[0] + 1)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46768:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    db.commit()
    print("specs", new_ids[0], new_ids[-1])


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel(pdfs: dict[str, str]) -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(3718, 2).value != "NET-05113" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(235, 2).value != "NET-04963" or pending.max_row != 235 or third_sheet.max_row != 545 or alias.max_row != 40 or params.max_row != 8098:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3718, 2).value != "NET-05113" or detail.cell(START, 2).value != "NET-05114" or detail.cell(3768, 2).value != "NET-05173":
        raise SystemExit("追加不对")
    if detail.cell(3769, 2).value or pending.max_row != 235 or third_sheet.max_row != 545 or alias.max_row != 40 or params.max_row != 8100:
        raise SystemExit(f"params {params.max_row} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P3768"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 49，待核 0，并入别名 0。只写入 VC8120 自己那一节。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 1, 0, 0, 49, 0, 0)


def main() -> None:
    pdfs = install_pdfs()
    db = SessionLocal()
    try:
        apply(db, pdfs)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(pdfs)


if __name__ == "__main__":
    main()

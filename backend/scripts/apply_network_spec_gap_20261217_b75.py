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
BATCH = "网络规格补采20261217-b75"
START = 3619
MP = "迈普/MAIPU"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46764))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in range(4976, 4994)] + [f"NET-{n:05d}" for n in range(4995, 5027)]
P6600 = "https://www.maipu.com/Goods/Details/1064"
P170 = "https://www.maipu.com/Goods/Details/1109"
P230 = "https://www.maipu.com/Goods/Details/1089"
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
    exact(
        "NET-04976", "MyPower NSS6600-10", P6600,
        "2个主控槽，2个交换引擎槽，8个业务槽，4个电源槽，2个风扇槽；交换容量9.6Tbps",
        "规格表这一列的标题是 NSS6600-10。主控2个，交换引擎2个，业务槽8个，电源槽4个，风扇槽2个。交换容量9.6Tbps。线卡口数没有写成固定口。666毫米不是U。电源输入和PoE标准没有瓦数，没有写成整机功耗。没有抄已经写入的 NSS6600-04 的4个业务槽和2.4Tbps，也没有抄 NSS6600-06 的4.8Tbps。",
        [
            ("结构", "槽位", "2个主控槽，2个交换引擎槽，8个业务槽，4个电源槽，2个风扇槽"),
            ("性能", "交换容量", "9.6Tbps"),
        ],
    ),
    miss("NET-04977", "MyPower NSS8900-08", zol("迈普 NSS8900-08"),
         "迈普现售目录没有标题正好是 NSS8900-08 的槽位列。中关村打开到的是港利通 S8900 手机。没有从08猜槽位，也没有抄 NSS6600。"),
    miss("NET-04978", "MyPower S1100", zol("迈普 S1100"),
         "官网没有不带后缀的 S1100 系列口数页。中关村打开到的是良田 S1100 高拍仪。没有把某一款的口数写成系列口数。"),
    miss("NET-04979", "MyPower S1200", zol("迈普 S1200"),
         "官网没有不带后缀的 S1200 系列口数页。中关村打开到的是技嘉 S1200 手机。没有把某一款的口数写成系列口数。"),
    miss("NET-04980", "SM12800-03-MF", zol("迈普 SM12800-03-MF"),
         "迈普官网和中关村都没有标题正好是 SM12800-03-MF 的槽位列。没有从03猜槽位，没有去掉 MF，也没有抄 SM12800-08。"),
    miss("NET-04981", "SM12800-08", zol("迈普 SM12800-08"),
         "迈普官网和中关村都没有标题正好是 SM12800-08 的槽位列。没有从08猜槽位，也没有抄 SM12800-03-MF 或 SM12800-12-MF。"),
    miss("NET-04982", "SM12800-12-MF", zol("迈普 SM12800-12-MF"),
         "迈普官网和中关村都没有标题正好是 SM12800-12-MF 的槽位列。没有从12猜槽位，没有去掉 MF。"),
    miss("NET-04983", "MyPower S1500-16FET", zol("迈普 S1500-16FET"),
         "中关村打开到的是富士 S1500 相机。迈普官网没有标题正好是 S1500-16FET 的端口列。没有从16猜口数，也没有抄 S1500-8FET。"),
    miss("NET-04984", "MyPower S1500-8FET", zol("迈普 S1500-8FET"),
         "中关村打开到的是埃普笔记本支架。迈普官网没有标题正好是 S1500-8FET 的端口列。没有从8猜口数，也没有抄 S1500-16FET。"),
    miss("NET-04985", "MyPower S1700-18TP-AC", P170,
         "IS170 系列页列出的是 S1700-18TF-AC 和 IS170-18TP-AC，没有标题正好是 S1700-18TP-AC 的列。TF 和 TP 没有并，IS 前缀没有并进来，也没有从18猜口数。"),
    miss("NET-04986", "MyPower S1700-26TP-AC", P170,
         "同一页列出的是 IS170-26TP-AC，不是 S1700-26TP-AC。没有并进来，也没有从26猜口数，更没有抄 S1700-18TP-AC。"),
    miss("NET-04987", "MyPower S1800", zol("迈普 S1800"),
         "官网没有不带后缀的 S1800 系列口数页。中关村打开到的是蓝色妖姬 S1800 音箱。没有把某一款的口数写成系列口数。"),
    miss("NET-04988", "MyPower S2000", zol("迈普 S2000"),
         "官网没有不带后缀的 S2000 系列口数页。中关村打开到的是沃品 S2000 移动电源。没有把某一款的口数写成系列口数。"),
    miss("NET-04989", "MyPower S2230", zol("迈普 S2230"),
         "官网没有不带后缀的 S2230 系列口数页。中关村打开到的是戴尔 S2230MX 显示器。没有把某一款的口数写成系列口数。"),
    miss("NET-04990", "MyPower S2300-10TF-AC", P230,
         "工业页的列是 S2300-10TFI-DC48，不是 S2300-10TF-AC。没有并进来，没有从10猜口数，也没有抄已经有规格的 S2300。"),
    miss("NET-04991", "MyPower S2300-10TP-AC", P230,
         "工业页的列是 S2300-10TPI-DC48，不是 S2300-10TP-AC。TF 和 TP 没有并，没有从10猜口数，也没有抄 S2300-10TF-AC。"),
    miss("NET-04992", "MyPower S2300-20TP-AC", P230,
         "工业页没有标题正好是 S2300-20TP-AC 的列。没有从20猜口数，也没有抄已经有规格的 S2300 里放在一起的20Gbps和24Gbps。"),
    miss("NET-04993", "MyPower S2300-28TF-AC", P230,
         "工业页没有标题正好是 S2300-28TF-AC 的列。没有从28猜口数，TF 没有和 TP 并，也没有抄 S2300。"),
    miss("NET-04995", "MyPower S2600", zol("迈普 S2600"),
         "官网没有不带后缀的 S2600 系列口数页。中关村打开到的是 ANYSEC S2600，不是迈普。没有把某一款的口数写成系列口数。"),
    miss("NET-04996", "MyPower S2700", zol("迈普 S2700"),
         "官网没有不带后缀的 S2700 系列口数页。中关村打开到的是翔野 S2700 显示器。没有把某一款的口数写成系列口数。"),
    miss("NET-04997", "MyPower S3000", zol("迈普 S3000"),
         "官网没有不带后缀的 S3000 系列口数页。中关村打开到的是克雷士 S3000 UPS。各后缀口数不一样，没有把某一款写成系列口数。"),
    miss("NET-04998", "MyPower S3000-16T(AC)", zol("迈普 S3000-16T(AC)"),
         "没有标题正好是 S3000-16T(AC) 的规格列。没有把不带括号的型号写过来，AC 没有写成整机功耗，也没有从16猜口数。"),
    miss("NET-04999", "MyPower S3000-16T(DC24)", zol("迈普 S3000-16T(DC24)"),
         "没有标题正好是 S3000-16T(DC24) 的规格列。DC24 没有写成整机功耗，没有和 AC、DC48 并，也没有从16猜口数。"),
    miss("NET-05000", "MyPower S3000-16T(DC48)", zol("迈普 S3000-16T(DC48)"),
         "没有标题正好是 S3000-16T(DC48) 的规格列。DC48 没有写成整机功耗，没有和 AC、DC24 并。"),
    miss("NET-05001", "MyPower S3000-24T(AC)", zol("迈普 S3000-24T(AC)"),
         "中关村打开到的是克雷士 S3000。没有标题正好是 S3000-24T(AC) 的规格列。AC 没有写成整机功耗，也没有从24猜口数。"),
    miss("NET-05002", "MyPower S3000-24T(DC24)", zol("迈普 S3000-24T(DC24)"),
         "没有标题正好是 S3000-24T(DC24) 的规格列。DC24 没有写成整机功耗，没有和 AC 并。"),
    miss("NET-05003", "MyPower S3000-24T(DC48)", zol("迈普 S3000-24T(DC48)"),
         "没有标题正好是 S3000-24T(DC48) 的规格列。DC48 没有写成整机功耗，没有和 AC、DC24 并。"),
    miss("NET-05004", "MyPower S3000-8T(AC)", zol("迈普 S3000-8T(AC)"),
         "没有标题正好是 S3000-8T(AC) 的规格列。AC 没有写成整机功耗，没有从8猜口数，也没有抄 16T 或 24T。"),
    miss("NET-05005", "MyPower S3000-8T(DC24)", zol("迈普 S3000-8T(DC24)"),
         "没有标题正好是 S3000-8T(DC24) 的规格列。DC24 没有写成整机功耗，没有和 AC 并。"),
    miss("NET-05006", "MyPower S3000-8T(DC48)", zol("迈普 S3000-8T(DC48)"),
         "没有标题正好是 S3000-8T(DC48) 的规格列。DC48 没有写成整机功耗，没有和 AC、DC24 并。"),
    miss("NET-05007", "MyPower S3008B", zol("迈普 S3008B"),
         "中关村打开到的是蒸汽宝 S3008 清洁机。迈普官网没有标题正好是 S3008B 的端口列。没有从8猜口数，也没有和带括号的电源后缀并。"),
    miss("NET-05008", "MyPower S3008B(AC)", zol("迈普 S3008B(AC)"),
         "没有标题正好是 S3008B(AC) 的规格列。没有把不带括号的 S3008B 写过来，AC 没有写成整机功耗。"),
    miss("NET-05009", "MyPower S3008B(DC24)", zol("迈普 S3008B(DC24)"),
         "没有标题正好是 S3008B(DC24) 的规格列。DC24 没有写成整机功耗，没有和 AC、DC48 并。"),
    miss("NET-05010", "MyPower S3008B(DC48)", zol("迈普 S3008B(DC48)"),
         "没有标题正好是 S3008B(DC48) 的规格列。DC48 没有写成整机功耗，没有和 AC、DC24 并。"),
    miss("NET-05011", "MyPower S3016B", zol("迈普 S3016B"),
         "迈普官网和中关村都没有标题正好是 S3016B 的端口列。没有从16猜口数，也没有抄 S3008B 或 S3024B。"),
    miss("NET-05012", "MyPower S3016B(AC)", zol("迈普 S3016B(AC)"),
         "没有标题正好是 S3016B(AC) 的规格列。没有把不带括号的型号写过来，AC 没有写成整机功耗。"),
    miss("NET-05013", "MyPower S3016B(DC24)", zol("迈普 S3016B(DC24)"),
         "没有标题正好是 S3016B(DC24) 的规格列。DC24 没有写成整机功耗，没有和 AC 并。"),
    miss("NET-05014", "MyPower S3016B(DC48)", zol("迈普 S3016B(DC48)"),
         "没有标题正好是 S3016B(DC48) 的规格列。DC48 没有写成整机功耗，没有和 AC、DC24 并。"),
    miss("NET-05015", "MyPower S3024B", zol("迈普 S3024B"),
         "迈普官网和中关村都没有标题正好是 S3024B 的端口列。没有从24猜口数，也没有抄 S3016B。"),
    miss("NET-05016", "MyPower S3024B(AC)", zol("迈普 S3024B(AC)"),
         "没有标题正好是 S3024B(AC) 的规格列。没有把不带括号的型号写过来，AC 没有写成整机功耗。"),
    miss("NET-05017", "MyPower S3024B(DC24)", zol("迈普 S3024B(DC24)"),
         "没有标题正好是 S3024B(DC24) 的规格列。DC24 没有写成整机功耗，没有和 AC 并。"),
    miss("NET-05018", "MyPower S3024B(DC48)", zol("迈普 S3024B(DC48)"),
         "没有标题正好是 S3024B(DC48) 的规格列。DC48 没有写成整机功耗，没有和 AC、DC24 并。"),
    miss("NET-05019", "MyPower S3026G", zol("迈普 S3026G"),
         "现有摘要点到的是 S3008G、S3026G-A 和 S3026G-POE，没有标题正好是 S3026G 的那一列。没有抄带 A 的24个10/100电口。中关村没有这一款的参数页。原摘要保留。"),
    miss("NET-05020", "MyPower S3100", zol("迈普 S3100"),
         "官网没有不带后缀的 S3100 系列口数页。中关村打开到的是柯达 S3100 扫描仪。没有和 S3100-B 并，也没有把某一款的口数写成系列口数。"),
    miss("NET-05021", "MyPower S3100-B", zol("迈普 S3100-B"),
         "中关村打开到的仍是柯达 S3100。没有标题正好是 S3100-B 的端口列，没有和 S3100 并。"),
    miss("NET-05022", "MyPower S3120-12TC-AC", zol("迈普 S3120-12TC-AC"),
         "中关村打开到的是阿尔帕 12 TC 相机。迈普官网没有标题正好是 S3120-12TC-AC 的端口列。没有从12猜口数，TC 没有和 TP 并。"),
    miss("NET-05023", "MyPower S3120-12TP-AC", zol("迈普 S3120-12TP-AC"),
         "中关村打开到的是亲觅智能手表。迈普官网没有标题正好是 S3120-12TP-AC 的端口列。没有抄 12TC，也没有从12猜口数。"),
    miss("NET-05024", "MyPower S3120-20TC-AC", zol("迈普 S3120-20TC-AC"),
         "中关村打开到的是金武士 UPS。迈普官网没有标题正好是 S3120-20TC-AC 的端口列。没有从20猜口数，也没有抄 12TC 或 28TC。"),
    miss("NET-05025", "MyPower S3120-28TC-AC", zol("迈普 S3120-28TC-AC"),
         "迈普官网和中关村都没有标题正好是 S3120-28TC-AC 的端口列。没有从28猜口数，也没有抄 20TC。"),
    miss("NET-05026", "MyPower S3130-28TF-AC", zol("迈普 S3130-28TF-AC"),
         "迈普官网和中关村都没有标题正好是 S3130-28TF-AC 的端口列。没有抄 S3130-54TF，也没有从28猜口数。"),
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
        raise RuntimeError((len(ROWS), len(TARGET_IDS), [a for a, b in zip(seen, TARGET_IDS) if a != b][:5]))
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46763:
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
    if len(new_ids) != 1 or new_ids[0] <= 46763 or new_ids != list(range(new_ids[0], new_ids[0] + 1)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46763:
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
    detail, params, pending, third_sheet = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(3618, 2).value != "NET-04975" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(235, 2).value != "NET-04963" or pending.max_row != 235 or third_sheet.max_row != 541 or wb["并入别名"].max_row != 38 or params.max_row != 8088:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {params.max_row}")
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
    if detail.cell(3618, 2).value != "NET-04975" or detail.cell(START, 2).value != "NET-04976" or detail.cell(3668, 2).value != "NET-05026":
        raise SystemExit("追加不对")
    if detail.cell(3669, 2).value or pending.max_row != 235 or pending.cell(235, 2).value != "NET-04963" or third_sheet.max_row != 541 or params.max_row != 8090:
        raise SystemExit(f"params {params.max_row} third {third_sheet.max_row} pending {pending.max_row}")
    detail.auto_filter.ref = "A1:P3668"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 49，待核 0，并入别名 0。只写入 NSS6600-10 自己的那一列。")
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

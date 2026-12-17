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
BATCH = "网络规格补采20261217-b76"
START = 3669
MP = "迈普/MAIPU"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46765))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [
    "NET-05027", "NET-05028", "NET-05029", "NET-05030", "NET-05031",
    "NET-05037", "NET-05038", "NET-05039", "NET-05044", "NET-05045",
    "NET-05047", "NET-05048", "NET-05050", "NET-05052", "NET-05058",
    "NET-05059", "NET-05061", "NET-05062", "NET-05063", "NET-05064",
    "NET-05065", "NET-05066", "NET-05071", "NET-05072", "NET-05073",
    "NET-05077", "NET-05078", "NET-05079", "NET-05086", "NET-05089",
    "NET-05090", "NET-05091", "NET-05092", "NET-05093", "NET-05094",
    "NET-05095", "NET-05096", "NET-05097", "NET-05098", "NET-05099",
    "NET-05100", "NET-05101", "NET-05102", "NET-05103", "NET-05104",
    "NET-05105", "NET-05106", "NET-05111", "NET-05112", "NET-05113",
]
P3230 = "https://www.maipu.com/Goods/Details/754"
P3330 = "https://www.maipu.com/Goods/Details/1131"
P4330 = "https://www.maipu.com/Goods/Details/1138"
P5830 = "https://www.maipu.com/Goods/Details/1006"
P220 = "https://www.maipu.com/upfiles/tinymce/files/20260521/676ad2416c104f39bead759843febbab.pdf"
PDFS: dict[str, tuple[str, str]] = {}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963",
)
KEPT_SPECS = (39998, 39401)


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def zparam(path: str) -> str:
    return "https://detail.zol.com.cn/" + path


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def merged(standard_id, model, url, basis, target_id, target_model):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "并入别名",
        "url": url, "basis": basis, "fields": [], "pdf": None,
        "target_id": target_id, "target": target_model,
    }


def chassis(standard_id, model, path, gbps, mpps):
    return third(
        standard_id, model, zparam(path),
        f"交换容量{gbps}，包转发率{mpps}",
        f"中关村参数页标题是 MAIPU MyPower {model}。背板带宽一栏是{gbps}，包转发率一栏是{mpps}，写在交换容量正文里。端口描述是暂无数据，没有从型号猜槽位。页面上的瓦数没有当成整机功耗。没有和其他 SM6800 并。",
        [("性能", "交换容量", gbps), ("性能", "包转发率", mpps)],
    )


ROWS = [
    miss("NET-05027", "MyPower S3130-54TF-AC", zol("迈普 S3130-54TF-AC"),
         "迈普官网和中关村都没有标题正好是 S3130-54TF-AC 的端口列。没有抄上一批仍未找到的 S3130-28TF-AC，也没有从54猜口数。"),
    miss("NET-05028", "MyPower S3150G", zol("迈普 S3150G"),
         "迈普官网和中关村都没有标题正好是 S3150G 的端口列。没有抄 S3152。"),
    miss("NET-05029", "MyPower S3152", zol("迈普 S3152"),
         "迈普官网和中关村都没有标题正好是 S3152 的端口列。没有抄 S3150G。"),
    miss("NET-05030", "MyPower S3200", zol("迈普 S3200"),
         "官网没有不带后缀的 S3200 系列口数页。中关村打开到的是尼康 S3200。没有和 S3200-B 并，也没有抄 S3220 的559Gbps。"),
    miss("NET-05031", "MyPower S3200-B", zol("迈普 S3200-B"),
         "中关村打开到的仍是尼康 S3200。没有标题正好是 S3200-B 的端口列，没有和 S3200 并。"),
    merged("NET-05037", "S3230-28TXP-AC", P3230,
           "产品页型号是 S3230-28TXP-AC，和已有规格的 MyPower S3230-28TXP-AC 只差 MyPower 前缀。并入那一条，没有另写规格，也没有改原来的128Gbps、价格和模板。",
           "NET-05041", "MyPower S3230-28TXP-AC"),
    merged("NET-05038", "S3330-28TXF-AC", P3330,
           "产品页型号是 S3330-28TXF-AC，和已有规格的 MyPower S3330-28TXF-AC 只差 MyPower 前缀。并入那一条，没有另写规格，也没有改原来的24个电口、4个10G SFP+和128Gbps。",
           "NET-05054", "MyPower S3330-28TXF-AC"),
    miss("NET-05039", "MyPower S3230", P3230,
         "系列页列出 28TXF、28TXP、54TXF、54TXP，口数和交换容量不一样。没有把某一款写成不带后缀的 S3230，也没有抄 S3220 的559Gbps。原摘要保留。"),
    miss("NET-05044", "MyPower S3300-B", zol("迈普 S3300-B"),
         "官网没有不带后缀的 S3300-B 系列口数页。中关村没有标题正好是这一款的参数页。没有抄 S3330。"),
    miss("NET-05045", "MyPower SM3320-28TC", zol("迈普 SM3320-28TC"),
         "中关村打开到的是金武士 UPS。迈普官网没有标题正好是 SM3320-28TC 的端口列。没有抄只写了1U的 SM3320-28TC-AC，TC 没有和 TP 并，也没有从28猜口数。"),
    miss("NET-05047", "MyPower SM3320-28TP", zol("迈普 SM3320-28TP"),
         "中关村打开到的是柯尼卡美能达 3320。没有标题正好是 SM3320-28TP 的端口列。没有和 28TC 并，也没有从28猜口数。"),
    miss("NET-05048", "MyPower SM3320-52TC", zol("迈普 SM3320-52TC"),
         "迈普官网和中关村都没有标题正好是 SM3320-52TC 的端口列。没有抄只写了1U的 SM3320-52TC-AC，也没有从52猜口数。"),
    miss("NET-05050", "MyPower SM3320-52TP", zol("迈普 SM3320-52TP"),
         "迈普官网和中关村都没有标题正好是 SM3320-52TP 的端口列。没有和 52TC 并，也没有从52猜口数。"),
    miss("NET-05052", "MyPower S3330-12TXXP-AC", P3330,
         "系列页列出的是 S3330-12TXF-AC 和 S3330-12TXP-AC，没有 12TXXP。没有抄 12TXF 的96Gbps，XXP 没有和 TXF 并。"),
    miss("NET-05058", "MyPower S3400", zol("迈普 S3400"),
         "官网没有不带后缀的 S3400 系列口数页。中关村打开到的是富士 S3400。没有抄 S3900 的192Gbps。"),
    miss("NET-05059", "MyPower S3700", zol("迈普 S3700"),
         "官网没有不带后缀的 S3700 系列口数页。中关村打开到的是尼康 S3700。没有把某一款写成系列口数。"),
    miss("NET-05061", "MyPower S4000", zol("迈普 S4000"),
         "官网没有不带后缀的 S4000 系列口数页。中关村打开到的是尼康 S4000。没有把某一款写成系列口数。"),
    miss("NET-05062", "MyPower S4100", zol("迈普 S4100"),
         "现有摘要是 S4100F 系列，没有 S4100 自己的口数列。没有把系列页某一款写成 S4100。原摘要保留。"),
    miss("NET-05063", "MyPower S4120-28TC-AC", zol("迈普 S4120-28TC-AC"),
         "迈普官网和中关村都没有标题正好是 S4120-28TC-AC 的端口列。没有从28猜口数，TC 没有和 TP 并。"),
    miss("NET-05064", "MyPower S4120-28TP-AC", zol("迈普 S4120-28TP-AC"),
         "迈普官网和中关村都没有标题正好是 S4120-28TP-AC 的端口列。没有抄 28TC，也没有从28猜口数。"),
    miss("NET-05065", "MyPower S4120-52TC-AC", zol("迈普 S4120-52TC-AC"),
         "中关村打开到的是金武士 UPS。没有标题正好是 S4120-52TC-AC 的端口列。没有从52猜口数，也没有抄 28TC。"),
    miss("NET-05066", "MyPower S4126E", zol("迈普 S4126E"),
         "迈普官网和中关村都没有标题正好是 S4126E 的端口列。没有抄已经有规格的 S4126E-A 和 S4128E。"),
    miss("NET-05071", "MyPower S4128F(AC)", zol("迈普 S4128F(AC)"),
         "没有打开到标题正好是 S4128F(AC) 或 S4128F-AC 的规格列。没有抄不带 AC 的 S4128F 的208Gbps，AC 没有默认并进来。原摘要保留。"),
    miss("NET-05072", "MyPower S4130-28TF-AC", zol("迈普 S4130-28TF-AC"),
         "迈普官网和中关村都没有标题正好是 S4130-28TF-AC 的端口列。没有从28猜口数，也没有抄 S4130-54TF-AC。"),
    miss("NET-05073", "MyPower S4130-54TF-AC", zol("迈普 S4130-54TF-AC"),
         "迈普官网和中关村都没有标题正好是 S4130-54TF-AC 的端口列。没有从54猜口数，也没有抄 S4130-28TF-AC。"),
    miss("NET-05077", "MyPower S4196E", zparam("165/164556/param.shtml"),
         "中关村参数页标题是 MAIPU MyPower S4196E。端口描述、背板带宽和包转发率都是暂无数据。200瓦没有写成整机功耗。没有抄 S4152 的15Mpps。"),
    miss("NET-05078", "MyPower S4220-28/52TC", zol("迈普 S4220-28/52TC"),
         "没有找到标题正好是 S4220-28/52TC、并且分成28和52两列的规格页。没有写成一个口数。"),
    miss("NET-05079", "MyPower S4220-28TP-AC", P220,
         "打开到的系列是 IS220，型号是 IS220-28TP-AC，不是 S4220-28TP-AC。没有把 TP 和 TC 并，也没有抄 S4220-28/52TC。"),
    miss("NET-05086", "MyPower S4330-54TGX", P4330,
         "系列页列出的是 S4330-54TGXF，不是 S4330-54TGX。没有抄已经有规格的 54GXF、54TXF、54TXP。"),
    miss("NET-05089", "MyPower S4330", P4330,
         "系列页列出 30TXF、30TXP、54TXF、54TXP、54GXF、54TGXF，口数各不相同。没有把某一款写成不带后缀的 S4330。"),
    miss("NET-05090", "MyPower S5800", zol("迈普 S5800"),
         "官网没有不带后缀的 S5800 系列口数页。中关村没有标题正好是这一款的参数页。没有把某一款写成系列口数。"),
    miss("NET-05091", "MyPower S5820", zol("迈普 S5820"),
         "中关村打开到的是三星 S5820。迈普官网没有不带后缀的 S5820 系列口数页。没有抄 S5830。"),
    miss("NET-05092", "MyPower S5830-54XF", P5830,
         "能打开的规格表列是 NSS5830-32XQFP 和 NSS5830-56XQFP，没有 S5830-54XF。没有抄已经写入的 NSS5830-56XQFP，也没有从54猜口数。"),
    miss("NET-05093", "MyPower S5830-54XTQFP", P5830,
         "同一页没有 S5830-54XTQFP 的列。没有抄 NSS5830-56XQFP 的48个1/10G和8个40/100G，也没有和 54XF 并。"),
    miss("NET-05094", "MyPower S5830-56XQFP", P5830,
         "页上的列是 NSS5830-56XQFP，不是 S5830-56XQFP。没有抄已经写入的48个1/10G SFP+、8个40/100G和2.56Tbps。"),
    miss("NET-05095", "MyPower S5930-56SQFP", zol("迈普 S5930-56SQFP"),
         "中关村没有标题正好是 S5930-56SQFP 的参数页。迈普现售写的是 NSS5930。没有抄 NSS5930 的4Tbps。"),
    miss("NET-05096", "MyPower S5950-32QFP", zol("迈普 S5950-32QFP"),
         "中关村打开到的是嘉娜宝手环。没有标题正好是 S5950-32QFP 的端口列。没有抄 NSS5950 的6.4Tbps。"),
    miss("NET-05097", "MyPower S6600", zol("迈普 S6600"),
         "官网没有不带后缀的 S6600 系列口数页。中关村打开到的是尼康 S6600。没有和 S6600A 并，也没有抄已经写入的 NSS6600-04、06、10。"),
    miss("NET-05098", "MyPower S6600A", zol("迈普 S6600A"),
         "中关村打开到的仍是尼康 S6600。没有标题正好是 S6600A 的端口列，没有和 S6600 并，也没有抄 NSS6600。"),
    chassis("NET-05099", "SM6800-02A", "179/178555/param.shtml", "800Gbps", "465Mpps"),
    miss("NET-05100", "SM6800-04A", zol("迈普 SM6800-04A"),
         "中关村打开到的是 AMD A10-6800K。没有标题正好是 SM6800-04A 的槽位列。没有和 SM6800-4 并，也没有从04猜槽位。"),
    chassis("NET-05101", "SM6800-08A", "179/178587/param.shtml", "3200Gbps", "2000Mpps"),
    miss("NET-05102", "SM6800-12", zol("迈普 SM6800-12"),
         "中关村打开到的是 AMD A10-6800K。没有标题正好是 SM6800-12 的槽位列。没有从12猜槽位，也没有抄带 A 的型号。"),
    miss("NET-05103", "SM6800-16A", zol("迈普 SM6800-16A"),
         "中关村打开到的是 AMD A10-6800K。没有标题正好是 SM6800-16A 的槽位列。没有从16猜槽位。"),
    chassis("NET-05104", "SM6800-4", "179/178546/param.shtml", "1600Gbps", "952Mpps"),
    miss("NET-05105", "SM6800-5", zol("迈普 SM6800-5"),
         "中关村打开到的是 AMD A10-6800K。没有标题正好是 SM6800-5 的槽位列。没有从5猜槽位，也没有抄 SM6800-4。"),
    chassis("NET-05106", "SM6800-8", "179/178586/param.shtml", "3200Gbps", "2000Mpps"),
    miss("NET-05111", "MyPower T12800", zol("迈普 MyPower T12800"),
         "迈普官网和中关村都没有标题正好是 T12800 的规格页。没有证明和不带前缀的 T12800 是同一款，没有并入，也没有写两份。"),
    miss("NET-05112", "T12800", zol("迈普 T12800"),
         "迈普官网和中关村都没有标题正好是 T12800 的规格页。没有打开到和 MyPower T12800 是同一款的依据，没有并入。"),
    miss("NET-05113", "T3000-08A", zol("迈普 T3000-08A"),
         "迈普官网和中关村都没有标题正好是 T3000-08A 的槽位列。没有从08猜槽位，也没有抄 T3000-08B。"),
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
        raise RuntimeError((len(ROWS), [a for a, b in zip(seen, TARGET_IDS) if a != b][:5], len(seen), len(TARGET_IDS)))
    if counts != {"三方": 4, "仍未找到": 44, "并入别名": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 8:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46764:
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
    kept = {}
    for spec_id in KEPT_SPECS:
        product = db.get(DeviceSpecProduct, spec_id)
        kept[spec_id] = (product.model, product.remark, product.field_count)
    for standard_id in HELD:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != MP or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["disposition"] == "并入别名":
            base = one(db, row["target_id"])
            if base.model != row["target"] or not base.spec_product_id or base.is_archived:
                raise RuntimeError(row["target_id"])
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
    for row in ROWS:
        if row["disposition"] != "并入别名":
            continue
        extra = one(db, row["standard_id"])
        base = one(db, row["target_id"])
        current = base.alias or ""
        names = [part.strip() for part in current.split(";") if part.strip()]
        if row["model"] not in names:
            base.alias = f"{current}; {row['model']}" if current else row["model"]
        extra.is_archived = True
        extra.archive_reason = f"并入 {base.model}（{base.standard_id}）。{row['basis']}"
        extra.source_url = row["url"]
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    merged_ids = {row["standard_id"] for row in ROWS if row["disposition"] == "并入别名"}
    targets = {row["target_id"] for row in ROWS if row["disposition"] == "并入别名"}
    if len(new_ids) != 4 or new_ids[0] <= 46764 or new_ids != list(range(new_ids[0], new_ids[0] + 4)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46764 or item.spec_summary != row["summary"]:
                raise RuntimeError(row["standard_id"])
        elif row["disposition"] == "并入别名":
            if not item.is_archived or not item.archive_reason.startswith("并入") or item.spec_product_id:
                raise RuntimeError(row["standard_id"])
            if row["model"] not in (one(db, row["target_id"]).alias or ""):
                raise RuntimeError(row["target_id"])
            base = one(db, row["target_id"])
            bold = before[row["target_id"]]
            if base.spec_product_id != bold[2] or base.spec_summary != bold[3] or base.original_price != bold[8] or base.template_id != bold[9]:
                raise RuntimeError(row["target_id"])
            if base.rack_units != bold[10] or base.is_archived:
                raise RuntimeError(row["target_id"])
        elif item.spec_product_id or item.spec_summary != old[3] or item.is_archived:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written or standard_id in merged_ids or standard_id in targets:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id, snapshot in kept.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark, product.field_count) != snapshot:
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
    if detail.cell(3668, 2).value != "NET-05026" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(235, 2).value != "NET-04963" or pending.max_row != 235 or third_sheet.max_row != 541 or alias.max_row != 38 or params.max_row != 8090:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        if row["disposition"] == "并入别名":
            values = [
                "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["target"], row["model"],
                row["url"], None, 0, None, row["basis"], None, None, None, None,
            ]
        else:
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
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "并入别名":
            alias_row = alias.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["model"], row["target"], row["target_id"], row["model"], row["basis"]], 1):
                _put(alias, alias_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3668, 2).value != "NET-05026" or detail.cell(START, 2).value != "NET-05027" or detail.cell(3718, 2).value != "NET-05113":
        raise SystemExit("追加不对")
    if detail.cell(3719, 2).value or pending.max_row != 235 or pending.cell(235, 2).value != "NET-04963" or third_sheet.max_row != 545 or alias.max_row != 40 or params.max_row != 8098:
        raise SystemExit(f"params {params.max_row} third {third_sheet.max_row} alias {alias.max_row} pending {pending.max_row}")
    detail.auto_filter.ref = "A1:P3718"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    alias.auto_filter.ref = f"A1:G{alias.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 4，仍未找到 44，待核 0，并入别名 2。S3230-28TXP-AC 和 S3330-28TXF-AC 只差 MyPower 前缀，并入已有规格。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 4, 44, 0, 2)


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

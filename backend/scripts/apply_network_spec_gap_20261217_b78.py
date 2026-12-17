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
BATCH = "网络规格补采20261217-b78"
START = 3769
MP = "迈普/MAIPU"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46770))
GAPS = list(range(46555, 46572)) + [46578]
P4100 = "https://www.intelek.cz/db/repository.nsf/v/2D9AA24CA61CFA87C1257744002B6BB5/$file/Datasheet_Maipu_Switch_S4100_Series-20110711.pdf"
P3120B = "https://www.intelek.cz/db/repository.nsf/v/E697B0F639BCC6BFC1257F6F003281B9/$file/Datasheet_Maipu_S3120-B_Series_20151216.pdf"
PDFS = {
    "s4100": ("网络-迈普/maipu-s4100-series.pdf", P4100),
    "s3120b": ("网络-迈普/maipu-s3120-b-series.pdf", P3120B),
}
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


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


ROWS = [
    miss("NET-05174", "SM1100-48FET-AC", zol("迈普 SM1100-48FET-AC"),
         "中关村打开到的是兄弟标签机。迈普官网没有标题正好是 SM1100-48FET-AC 的端口列。没有从48猜口数，也没有抄上一批仍未找到的 16FET、24FET。"),
    miss("NET-05175", "SM1100-8FETA-AC", zol("迈普 SM1100-8FETA-AC"),
         "迈普官网和中关村都没有标题正好是 SM1100-8FETA-AC 的端口列。没有和 8FET 并，也没有从8猜口数。"),
    miss("NET-05176", "SM1100-8FET-AC", zol("迈普 SM1100-8FET-AC"),
         "迈普官网和中关村都没有标题正好是 SM1100-8FET-AC 的端口列。没有和 8FETA 并，也没有抄 48FET。"),
    miss("NET-05177", "SM1200-15FET1FE-AC", zol("迈普 SM1200-15FET1FE-AC"),
         "迈普官网和中关村都没有标题正好是 SM1200-15FET1FE-AC 的端口列。没有把型号里的15和1拆成口数。"),
    miss("NET-05178", "SM1200-24FET2GE-AC", zol("迈普 SM1200-24FET2GE-AC"),
         "迈普官网和中关村都没有标题正好是 SM1200-24FET2GE-AC 的端口列。没有把24和2拆成口数。"),
    miss("NET-05179", "SM1200-24FET-AC", zol("迈普 SM1200-24FET-AC"),
         "中关村打开到的是惠普显示器。没有标题正好是 SM1200-24FET-AC 的端口列。没有从24猜口数。"),
    miss("NET-05180", "SM1200-8FET-AC", zol("迈普 SM1200-8FET-AC"),
         "迈普官网和中关村都没有标题正好是 SM1200-8FET-AC 的端口列。没有从8猜口数，也没有抄 24FET。"),
    miss("NET-05181", "SM12800", zol("迈普 SM12800"),
         "官网没有不带后缀的 SM12800 系列口数页。没有把某一款写成系列口数，也没有抄仍未找到的 SM12800-03-MF、08、12-MF。"),
    miss("NET-05182", "SM1700-24TC-B-AC", zol("迈普 SM1700-24TC-B-AC"),
         "中关村打开到的是金武士 UPS。迈普官网没有标题正好是 SM1700-24TC-B-AC 的端口列。没有从24猜口数。"),
    miss("NET-05183", "SM2200-26TC-B-AC", zol("迈普 SM2200-26TC-B-AC"),
         "中关村打开到的仍是金武士 UPS。没有标题正好是 SM2200-26TC-B-AC 的端口列。没有从26猜口数，也没有抄 SM1700。"),
    miss("NET-05188", "SM3120-28T", zol("迈普 SM3120-28T"),
         "迈普官网和中关村都没有标题正好是 SM3120-28T 的端口列。没有从28猜口数，也没有抄已经有规格的 12.8Gbps。"),
    miss("NET-05189", "SM3120-28TC", zol("迈普 SM3120-28TC"),
         "现有摘要点到的是 SM3120-20TC-AC、20TP-AC 和 28TC-AC，不是不带 AC 的 SM3120-28TC。没有抄过来。原摘要保留。"),
    miss("NET-05190", "SM3120-28TC(V1)", zol("迈普 SM3120-28TC(V1)"),
         "没有标题正好是 SM3120-28TC(V1) 的端口列。V1 没有并进不带版本的型号。"),
    review("NET-05192", "SM312028TCBAC", P3120B,
           "迈普数据表概述写 SM3120-28TC-B-AC 是24个100M电口，规格表这一格写24个10/100/1000M电口，订货行写24个10/100M电口。同一页口速率对不上，没有写入。原摘要保留。没有抄给 TP。"),
    miss("NET-05193", "SM312028TCDC48", zol("迈普 SM3120-28TC-DC48"),
         "没有标题正好是 SM3120-28TC-DC48 的端口列。DC48 没有和 AC 并，也没有写成整机功耗。页面标题若带连字符，库里这一条没有连字符，但没有找到这一列。"),
    miss("NET-05194", "SM3120-28TF(V1)", zol("迈普 SM3120-28TF(V1)"),
         "迈普官网和中关村都没有标题正好是 SM3120-28TF(V1) 的端口列。TF 没有和 TC 并，V1 没有并进去。"),
    miss("NET-05195", "SM3120-28TF-AC", zol("迈普 SM3120-28TF-AC"),
         "迈普官网和中关村都没有标题正好是 SM3120-28TF-AC 的端口列。没有抄已经有规格的 12.8Gbps。"),
    review("NET-05197", "SM312028TPBAC", P3120B,
           "同一份数据表里 SM3120-28TP-B-AC 的概述、规格表和订货行电口速率也不一致，分别是100M、10/100/1000M 和10/100M。没有写入。摘要里的 TC 句子没有抄给 TP。原摘要保留。"),
    miss("NET-05198", "SM312028TPDC48", zol("迈普 SM3120-28TP-DC48"),
         "没有标题正好是 SM3120-28TP-DC48 的端口列。DC48 没有和 AC 并，TP 没有和 TC 并。"),
    miss("NET-05200", "SM312052TCDC48", zol("迈普 SM3120-52TC-DC48"),
         "没有标题正好是 SM3120-52TC-DC48 的端口列。没有抄已经有规格的 SM312052TCAC 的17.6Gbps。DC48 没有写成整机功耗。"),
    miss("NET-05201", "SM3120-52TF(V1)", zol("迈普 SM3120-52TF(V1)"),
         "迈普官网和中关村都没有标题正好是 SM3120-52TF(V1) 的端口列。没有从52猜口数，V1 没有并进去。"),
    miss("NET-05202", "SM3120-52TF-AC", zol("迈普 SM3120-52TF-AC"),
         "迈普官网和中关村都没有标题正好是 SM3120-52TF-AC 的端口列。没有抄 17.6Gbps，TF 没有和 TC 并。"),
    miss("NET-05203", "SM3120-54TF-AC", zol("迈普 SM3120-54TF-AC"),
         "迈普官网和中关村都没有标题正好是 SM3120-54TF-AC 的端口列。没有从54猜口数，也没有抄 52TF。"),
    miss("NET-05204", "SM3120-8TC-AC", zol("迈普 SM3120-8TC-AC"),
         "迈普官网和中关村都没有标题正好是 SM3120-8TC-AC 的端口列。没有从8猜口数，也没有抄 9.6Gbps。"),
    miss("NET-05205", "SM3130-28TC-AC", zol("迈普 SM3130-28TC-AC"),
         "迈普官网和中关村都没有标题正好是 SM3130-28TC-AC 的端口列。没有抄仍未找到的 S3130，也没有从28猜口数。"),
    miss("NET-05206", "SM3130-28TF-AC", zol("迈普 SM3130-28TF-AC"),
         "迈普官网和中关村都没有标题正好是 SM3130-28TF-AC 的端口列。TF 没有和 TC 并。"),
    miss("NET-05207", "SM3130-54TF-AC", zol("迈普 SM3130-54TF-AC"),
         "中关村打开到的是思科防火墙。没有标题正好是 SM3130-54TF-AC 的端口列。没有从54猜口数。"),
    miss("NET-05208", "SM3200-20GET4GE", zol("迈普 SM3200-20GET4GE"),
         "迈普官网和中关村都没有标题正好是 SM3200-20GET4GE 的端口列。没有把型号里的数字拆成口数，也没有抄 SM3220 的559Gbps。"),
    miss("NET-05209", "SM3200-26T-AC", zol("迈普 SM3200-26T-AC"),
         "迈普官网和中关村都没有标题正好是 SM3200-26T-AC 的端口列。没有从26猜口数。"),
    miss("NET-05210", "SM3200-28TF-AC", zol("迈普 SM3200-28TF-AC"),
         "迈普官网和中关村都没有标题正好是 SM3200-28TF-AC 的端口列。没有抄 SM3220 的559Gbps。"),
    miss("NET-05211", "SM3200-50T-AC", zol("迈普 SM3200-50T-AC"),
         "中关村打开到的是条码设备。没有标题正好是 SM3200-50T-AC 的端口列。没有从50猜口数。"),
    miss("NET-05213", "SM3220-28TF(V1)", zol("迈普 SM3220-28TF(V1)"),
         "迈普官网和中关村都没有标题正好是 SM3220-28TF(V1) 的端口列。没有抄已经有规格的 SM3220-28TF-AC 的559Gbps。V1 没有并进去。"),
    miss("NET-05215", "SM322028TFBAC", zol("迈普 SM3220-28TF-B-AC"),
         "没有标题正好是 SM3220-28TF-B-AC 的端口列。没有抄 SM3220-28-AC 的559Gbps。B 和 AC 没有默认并。"),
    miss("NET-05216", "SM322028TPBAC", zol("迈普 SM3220-28TP-B-AC"),
         "没有标题正好是 SM3220-28TP-B-AC 的端口列。TF 和 TP 没有并，也没有抄 559Gbps。"),
    miss("NET-05218", "SM3220-52TF(V1)", zol("迈普 SM3220-52TF(V1)"),
         "迈普官网和中关村都没有标题正好是 SM3220-52TF(V1) 的端口列。没有抄 SM3220-52TC-AC 的559Gbps。"),
    miss("NET-05222", "SM332052TC", zol("迈普 SM3320-52TC"),
         "没有标题正好是 SM3320-52TC 的端口列。没有抄只写了1U的 SM332052TCAC。库里没有连字符，但没有找到带连字符的这一列。"),
    miss("NET-05224", "SM332052TP", zol("迈普 SM3320-52TP"),
         "没有标题正好是 SM3320-52TP 的端口列。TC 和 TP 没有并，AC 没有默认并。"),
    miss("NET-05225", "SM3400-24FET4GEF8E1-DC", zol("迈普 SM3400-24FET4GEF8E1-DC"),
         "迈普官网和中关村都没有标题正好是这一款的端口列。没有把型号里的数字拆成口数，DC 没有写成整机功耗，也没有抄 SM3900 的192Gbps。"),
    miss("NET-05226", "SM3400-24FET4GEF-DC", zol("迈普 SM3400-24FET4GEF-DC"),
         "迈普官网和中关村都没有标题正好是 SM3400-24FET4GEF-DC 的端口列。没有抄带 8E1 的那一款。"),
    miss("NET-05227", "SM3400-28GEF-AC", zol("迈普 SM3400-28GEF-AC"),
         "中关村打开到的是理光一体机。没有标题正好是 SM3400-28GEF-AC 的端口列。没有从28猜口数。"),
    exact("NET-05230", "SM4100-28TC-AC", P4100, "24个10/100电口，4个1000M Combo口，1个Console；交换容量12.8Gbps；背板48G；包转发率9.52Mpps",
          "迈普 S4100 数据表订货行的标题是 SM4100-28TC-AC。规格表列 SM4100-28TC 是24个10/100 Base-T和4个1000M Combo，与订货行一致。交换容量28口这一格是12.8Gbps，包转发率9.52Mpps。背板48G写在 SM4100-28TC 这一列。交流电源没有写成瓦数。没有抄给 SM4100-52TC-AC，也没有抄 SM4120 的64Gbps。",
          [("接口", "端口", "24个10/100电口，4个1000M Combo口，1个Console口"), ("性能", "交换容量", "12.8Gbps"), ("性能", "背板带宽", "48G"), ("性能", "包转发率", "9.52Mpps")],
          pdf="s4100"),
    exact("NET-05231", "SM4100-52TC-AC", P4100, "48个10/100电口，1个Console，1个扩展槽；交换容量17.6Gbps；包转发率13.1Mpps",
          "订货行的标题是 SM4100-52TC-AC，写48个10/100电口、1个Console和1个扩展槽。规格表 SM4100-52TC 列是48个10/100 Base-T和1个槽。4口Combo是单独的模块订货行，没有写成固定口。交换容量52口这一格是17.6Gbps，包转发率13.1Mpps。没有抄 28TC 的24个电口和4个Combo，也没有抄 SM4120 的64Gbps。",
          [("接口", "端口", "48个10/100电口，1个Console口"), ("结构", "槽位", "1个扩展槽"), ("性能", "交换容量", "17.6Gbps"), ("性能", "包转发率", "13.1Mpps")],
          pdf="s4100"),
    miss("NET-05236", "SM4120-52TF(V1)", zol("迈普 SM4120-52TF(V1)"),
         "迈普官网和中关村都没有标题正好是 SM4120-52TF(V1) 的端口列。没有抄 SM4120-52T 或 SM412052TCAC 的64Gbps。TF 和 TC 没有并，V1 没有并。"),
    miss("NET-05237", "SM4200-16GEF8GE", zol("迈普 SM4200-16GEF8GE"),
         "中关村打开到的是安仕达。没有标题正好是 SM4200-16GEF8GE 的端口列。没有把16和8拆成口数，也没有抄带2个万兆的那一款。"),
    miss("NET-05238", "SM4200-16GEF8GE2XGEF", zol("迈普 SM4200-16GEF8GE2XGEF"),
         "迈普官网和中关村都没有标题正好是 SM4200-16GEF8GE2XGEF 的端口列。没有和少了2个万兆的那一款并。"),
    miss("NET-05239", "SM422028AC", zol("迈普 SM4220-28-AC"),
         "没有标题正好是 SM4220-28-AC 的端口列。没有抄已经有规格的 SM4220-28TC-AC 的128Gbps。没有连字符的没有和带 TC 的并。"),
    miss("NET-05241", "SM422028TPAC", zol("迈普 SM4220-28TP-AC"),
         "没有标题正好是 SM4220-28TP-AC 的端口列。没有抄 SM422052TCAC 的176Gbps，TP 没有和 TC 并。"),
    miss("NET-05243", "SM4320-28/52FC", zol("迈普 SM4320-28/52FC"),
         "没有找到分成28和52两列的 SM4320-28/52FC 规格页。没有写成一个口数，FC 没有和 TC、TP 并。"),
    miss("NET-05244", "SM4320-28/52TC", zol("迈普 SM4320-28/52TC"),
         "没有找到分成28和52两列的 SM4320-28/52TC 规格页。没有写成一个口数。"),
    miss("NET-05245", "SM4320-28/52TP", zol("迈普 SM4320-28/52TP"),
         "没有找到分成28和52两列的 SM4320-28/52TP 规格页。没有写成一个口数，TP 没有和 TC 并。"),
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
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError(len(ROWS))
    if counts != {"完全匹配": 2, "仍未找到": 46, "待核": 2}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46769:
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
    if len(new_ids) != 2 or new_ids[0] <= 46769 or new_ids != list(range(new_ids[0], new_ids[0] + 2)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46769:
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
    if detail.cell(3768, 2).value != "NET-05173" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(235, 2).value != "NET-04963" or pending.max_row != 235 or third_sheet.max_row != 545 or alias.max_row != 40 or params.max_row != 8100:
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
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3768, 2).value != "NET-05173" or detail.cell(START, 2).value != "NET-05174" or detail.cell(3818, 2).value != "NET-05245":
        raise SystemExit("追加不对")
    if detail.cell(3819, 2).value or pending.max_row != 237 or pending.cell(237, 2).value != "NET-05197" or third_sheet.max_row != 545 or alias.max_row != 40 or params.max_row != 8108:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    detail.auto_filter.ref = "A1:P3818"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 2，系列级参数 0，三方 0，仍未找到 46，待核 2，并入别名 0。SM4100 按订货行写入。SM3120-28TC-B-AC 和 SM3120-28TP-B-AC 同一页口速率对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 2, 0, 0, 46, 2, 0)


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

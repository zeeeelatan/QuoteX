"""追加这 50 条。已写入的规格、四个空号和待核行不改。"""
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
BATCH = "网络规格补采20261217-b87"
START = 4219
VENUS = "启明星辰/Venus"
THTF = "清华同方/THTF"
TREND = "趋势科技/TREND"
ZOL = "中关村在线"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46940))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893]
P_800 = "https://www.trendnet.com/support/support-detail.asp?prod=405_TE100-S800i"
P_810 = "https://download.trendnet.com/TE100-S810Fi/Datasheet/EN_Spec_TE100-S810Fi.pdf"
P_811 = "https://www.trendnet.com/support/support-detail.asp?prod=220_TEG-S811Fi"
P_S5 = "https://www.trendnet.com/support/support-detail.asp?prod=150_TEG-S5"
P_S8 = "https://www.trendnet.com/support/support-detail.asp?prod=165_TEG-S8"
P_2620 = "https://www.trendnet.com/support/support-detail.asp?prod=225_TEG-S2620i"
PDFS = {"s810": ("网络-趋势/trendnet-te100-s810fi.pdf", P_810)}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859",
)
MISS = "中关村检索页标题是综合搜索，京东打开是验证页，太平洋检索没有打开这一款的参数页。"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": TREND, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一页。", "confidence": "高",
        "source_kind": "官网", "source_name": "TRENDnet", "site": "TRENDnet",
    }


def miss(standard_id, model, url, basis, brand):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": TREND, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis, brand):
    return miss(standard_id, model, zol(model), basis, brand)


def triple(port, cap, power):
    return [("接口", "端口", port), ("性能", "交换容量", cap), ("电源", "设备功耗", power)]


ROWS = [
    gone("NET-05899", "SecAP610-H", "没有标题正好是 SecAP610-H 的端口列。H没有去掉，没有从610猜口数，也没有抄 SecAP610-OH。" + MISS, VENUS),
    gone("NET-05900", "SecAP610-OH", "没有标题正好是 SecAP610-OH 的端口列。OH没有去掉，没有抄 SecAP610-H。" + MISS, VENUS),
    gone("NET-05901", "SecAP620i", "没有标题正好是 SecAP620i 的端口列。i没有去掉，没有抄 SecAP610-H 或 SecAP620i-W。" + MISS, VENUS),
    gone("NET-05902", "SecAP620i-OH", "没有标题正好是 SecAP620i-OH 的端口列。OH没有去掉，没有抄 SecAP620i。" + MISS, VENUS),
    gone("NET-05903", "SecAP620i-W", "没有标题正好是 SecAP620i-W 的端口列。W没有去掉，没有抄 SecAP620i。" + MISS, VENUS),
    gone("NET-05904", "SecAP810-H", "没有标题正好是 SecAP810-H 的端口列。没有从810猜口数，也没有抄 SecAP610-H。" + MISS, VENUS),
    gone("NET-05905", "SecAP810-OH", "没有标题正好是 SecAP810-OH 的端口列。没有抄 SecAP810-H。" + MISS, VENUS),
    gone("NET-05906", "SecAP820i", "没有标题正好是 SecAP820i 的端口列。没有抄 SecAP620i 或 SecAP810-H。" + MISS, VENUS),
    gone("NET-05907", "SecAP820i-OH", "没有标题正好是 SecAP820i-OH 的端口列。没有抄 SecAP820i。" + MISS, VENUS),
    gone("NET-05908", "SecAP820i-W", "没有标题正好是 SecAP820i-W 的端口列。W没有去掉，没有抄 SecAP820i。" + MISS, VENUS),
    gone("NET-05909", "SecAP840", "没有标题正好是 SecAP840 的端口列。没有从840猜口数，也没有抄 SecAP820i。" + MISS, VENUS),
    gone("NET-05912", "ADC 4204", "没有标题正好是 ADC 4204 的端口列。中间的空格没有去掉，没有并进 ADC4201、ADC4202 或 ADC4206，也没有从4204猜口数。" + MISS, VENUS),
    gone("NET-05923", "ADC4200-N4220", "没有标题正好是 ADC4200-N4220 的端口列。订货号后缀没有并，没有抄 ADC4200-N4260，也没有从4220猜口数。" + MISS, VENUS),
    gone("NET-05924", "ADC4200-N4260", "没有标题正好是 ADC4200-N4260 的端口列。没有抄 ADC4200-N4220 或 ADC4200-N4280。" + MISS, VENUS),
    gone("NET-05925", "ADC4200-N4280", "没有标题正好是 ADC4200-N4280 的端口列。没有抄 ADC4200-N4260，也没有抄 ADC8000-N8280。" + MISS, VENUS),
    gone("NET-05926", "ADC4201", "没有标题正好是 ADC4201 的端口列。没有并进带空格的 ADC 4204，也没有抄 ADC2001 的4个千兆电口。" + MISS, VENUS),
    gone("NET-05927", "ADC4202", "没有标题正好是 ADC4202 的端口列。没有抄 ADC4201 或 ADC2002。" + MISS, VENUS),
    gone("NET-05928", "ADC4206", "没有标题正好是 ADC4206 的端口列。没有抄 ADC4202 或 ADC4006。" + MISS, VENUS),
    gone("NET-05941", "ADC9100", "没有标题正好是 ADC9100 的端口列。没有并进 ADC 9000，也没有从9100猜口数。产品介绍页没有这一款的端口表。" + MISS, VENUS),
    gone("NET-05942", "ADC-CLOUD-V2", "没有标题正好是 ADC-CLOUD-V2 的端口列。V2没有去掉，没有抄 ADC-CLOUD-V4。" + MISS, VENUS),
    gone("NET-05943", "ADC-CLOUD-V4", "没有标题正好是 ADC-CLOUD-V4 的端口列。V4没有去掉，没有抄 ADC-CLOUD-V2 或 ADC-CLOUD-V8。" + MISS, VENUS),
    gone("NET-05944", "ADC-CLOUD-V8", "没有标题正好是 ADC-CLOUD-V8 的端口列。V8没有去掉，没有抄 ADC-CLOUD-V4。" + MISS, VENUS),
    gone("NET-05946", "ADC 9000", "没有标题正好是 ADC 9000 的端口列。中间的空格没有去掉，没有并进 ADC9100，也没有从9000猜口数。" + MISS, VENUS),
    gone("NET-05947", "TFS-2005P", "没有标题正好是 TFS-2005P 的端口列。P没有去掉，没有从2005猜口数，也没有抄 TFS-2008P。" + MISS, THTF),
    gone("NET-05948", "TFS-2008P", "没有标题正好是 TFS-2008P 的端口列。没有从2008猜口数，也没有抄 TFS-2005P。" + MISS, THTF),
    gone("NET-05949", "TFS-2024", "没有标题正好是 TFS-2024 的端口列。没有从2024猜口数，也没有抄 TFS5124Ei。" + MISS, THTF),
    gone("NET-05950", "TFS5124Ei", "没有标题正好是 TFS5124Ei 的端口列。Ei没有去掉。TFS5124SE 和 TFS5124 不是这一款，没有抄它们的口数。" + MISS, THTF),
    gone("NET-05951", "TFS6124E", "没有标题正好是 TFS6124E 的端口列。E没有去掉，没有抄 TFS5124Ei 或 TFS7124ES。" + MISS, THTF),
    gone("NET-05952", "TFS7124ES", "没有标题正好是 TFS7124ES 的端口列。ES没有去掉。案例里的 TFS7124ES＋ 不是这一款，没有抄口数。" + MISS, THTF),
    gone("NET-05953", "TFW3100", "没有标题正好是 TFW3100 的端口列。没有从3100猜口数。" + MISS, THTF),
    review("NET-05958", "TE100-S800i", P_800,
           "TRENDnet支持页标题是 TE100-S800i。简介和规格表写交换容量1.6Gbps，页面要点写3.8Gbps。两个数字对不上。整条待核，8个10/100M口和17W没有留下。100~240VAC是输入电压，没有当成整机功耗。没有抄 TE100-S8。"),
    exact("NET-05959", "TE100-S810Fi", P_810,
          "8个10/100M RJ45口，1个100Base-FX SC光口，1个RS-232 console口；交换容量1.8Gbps；设备功耗17W",
          "TRENDnet规格书标题是 TE100-S810Fi。接口是8个10/100Mbps RJ45和1个100Base-FX SC光口，另有1个RS-232 console口。SC光口是固定口。交换容量1.8Gbps写在规格正文里。设备功耗17W。100~240VAC是输入电压，没有当成整机功耗。没有抄 TE100-S800i、TE100-S8 或 TE100-S16。",
          triple("8个10/100M RJ45口，1个100Base-FX SC光口，1个RS-232 console口", "1.8Gbps", "17W"),
          pdf="s810"),
    gone("NET-05967", "TEG-5608G", "没有标题正好是 TEG-5608G 的端口列。没有并进 TEG-S5608G，也没有从5608猜口数。" + MISS, TREND),
    gone("NET-05968", "TEG-5612G", "没有标题正好是 TEG-5612G 的端口列。没有并进 TEG-S5612G，也没有抄 TEG-5608G。" + MISS, TREND),
    gone("NET-05971", "TEG-S224ws+", "没有标题正好是 TEG-S224ws+ 的端口列。加号没有并进 TEG-S224。TEG-224WS 和 TEG-224WS+ 不是这一款，没有抄口数。" + MISS, TREND),
    review("NET-05974", "TEG-S2620i", P_2620,
           "TRENDnet支持页标题是 TEG-S2620i。要点写24个10/100M口、2个千兆电口和2个Mini-GBIC插槽，规格表写24个10/100M口和2对共用的千兆电口与Mini-GBIC插槽。口数对不上。整条待核，这些口没有留下。100~240VAC是输入电压，没有当成整机功耗。"),
    gone("NET-05975", "TEG-S3008i", "没有标题正好是 TEG-S3008i 的端口列。没有从8猜口数，也没有抄 TEG-S8 或 TEG-S3016i。" + MISS, TREND),
    gone("NET-05976", "TEG-S3016i", "没有标题正好是 TEG-S3016i 的端口列。没有从16猜口数，也没有抄 TE100-S16 或 TEG-S3024i。" + MISS, TREND),
    gone("NET-05977", "TEG-S3024i", "没有标题正好是 TEG-S3024i 的端口列。没有从24猜口数，也没有抄 TE100-S24 或 TEG-S3016i。" + MISS, TREND),
    gone("NET-05978", "TEG-S3626", "没有标题正好是 TEG-S3626 的端口列。没有从型号数字猜口数，也没有抄 TEG-S2620i。" + MISS, TREND),
    exact("NET-05979", "TEG-S5", P_S5,
          "5个10/100/1000M RJ45口；交换容量10Gbps；设备功耗5.6W",
          "TRENDnet支持页标题是 TEG-S5。接口栏写5个10/100/1000Mbps RJ45口，按页面写成10/100/1000M。交换容量10Gbps写在规格正文里。设备功耗5.6W。5V和12V是适配器，没有当成整机功耗。没有从型号数字猜口数，也没有抄 TEG-S8。",
          triple("5个10/100/1000M RJ45口", "10Gbps", "5.6W")),
    gone("NET-05980", "TEG-S5608G", "没有标题正好是 TEG-S5608G 的端口列。差一个S，没有并进 TEG-5608G，也没有从8猜口数。" + MISS, TREND),
    gone("NET-05981", "TEG-S5612G", "没有标题正好是 TEG-S5612G 的端口列。没有并进 TEG-5612G，也没有抄 TEG-S5608G。" + MISS, TREND),
    gone("NET-05982", "TEG-S7608", "没有标题正好是 TEG-S7608 的端口列。没有从8猜口数，也没有抄 TEG-S8。" + MISS, TREND),
    exact("NET-05983", "TEG-S8", P_S8,
          "8个10/100/1000M RJ45口；交换容量16Gbps；设备功耗5.6W",
          "TRENDnet支持页标题是 TEG-S8。接口栏写8个10/100/1000Mbps RJ45口，按页面写成10/100/1000M。交换容量16Gbps写在规格正文里。设备功耗5.6W。5V和12V是适配器，没有当成整机功耗。没有抄 TEG-S5 或 TE100-S8。",
          triple("8个10/100/1000M RJ45口", "16Gbps", "5.6W")),
    exact("NET-05984", "TEG-S811Fi", P_811,
          "8个10/100M RJ45口，1个10/100/1000M RJ45口，1个Mini-GBIC插槽，1个RS-232 console口；交换容量3.6Gbps；设备功耗10.8W",
          "TRENDnet支持页标题是 TEG-S811Fi。接口是8个10/100Mbps RJ45、1个10/100/1000Mbps RJ45和1个Mini-GBIC。Mini-GBIC是插槽，没有写成固定电口。另有1个RS-232 console口。要点和规格表的交换容量都是3.6Gbps，写在规格正文里。设备功耗10.8W。100~240VAC是输入电压，没有当成整机功耗。没有抄 TE100-S810Fi 或 TEG-S081Fi。",
          triple("8个10/100M RJ45口，1个10/100/1000M RJ45口，1个Mini-GBIC插槽，1个RS-232 console口", "3.6Gbps", "10.8W")),
    gone("NET-05985", "TPE-80ws", "没有标题正好是 TPE-80ws 的端口列。多型号对比页不能当依据，没有抄 TPE-S44，也没有从8猜口数。" + MISS, TREND),
    gone("NET-05987", "WP601(黑色)", "没有标题正好是 WP601(黑色) 的端口列。括号里的颜色没有去掉，没有并进蓝色或绿色。" + MISS, TREND),
    gone("NET-05988", "WP601(蓝色)", "没有标题正好是 WP601(蓝色) 的端口列。没有并进黑色或绿色，也没有默认三款口数相同。" + MISS, TREND),
    gone("NET-05989", "WP601(绿色)", "没有标题正好是 WP601(绿色) 的端口列。没有并进黑色或蓝色。" + MISS, TREND),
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
    if counts != {"完全匹配": 4, "仍未找到": 44, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 12:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46939:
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
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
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
    if len(new_ids) != 4 or new_ids[0] <= 46939 or new_ids != list(range(new_ids[0], new_ids[0] + 4)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46939:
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
    if detail.cell(4218, 2).value != "NET-05898" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4081, 2).value != "NET-05734" or detail.cell(4081, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4169, 2).value != "NET-05824" or detail.cell(4169, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4183, 2).value != "NET-05859" or detail.cell(4183, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(250, 2).value != "NET-05859" or pending.max_row != 250 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8429:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    held_wdr = [detail.cell(4081, col).value for col in range(1, 17)]
    held_9210 = [detail.cell(4169, col).value for col in range(1, 17)]
    held_3010 = [detail.cell(4183, col).value for col in range(1, 17)]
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
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if [detail.cell(4081, col).value for col in range(1, 17)] != held_wdr:
        raise SystemExit("待核行被改")
    if [detail.cell(4169, col).value for col in range(1, 17)] != held_9210:
        raise SystemExit("待核行被改")
    if [detail.cell(4183, col).value for col in range(1, 17)] != held_3010:
        raise SystemExit("待核行被改")
    if detail.cell(4218, 2).value != "NET-05898" or detail.cell(START, 2).value != "NET-05899" or detail.cell(4268, 2).value != "NET-05989":
        raise SystemExit("追加不对")
    if detail.cell(4269, 2).value or pending.max_row != 252 or pending.cell(250, 2).value != "NET-05859" or pending.cell(251, 2).value != "NET-05958" or pending.cell(252, 2).value != "NET-05974" or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8441:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4268"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 4，系列级参数 0，三方 0，仍未找到 44，待核 2，并入别名 0。口数按各自标题写入。TE100-S800i 和 TEG-S2620i 同一页数字对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 4, 0, 0, 44, 2, 0)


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

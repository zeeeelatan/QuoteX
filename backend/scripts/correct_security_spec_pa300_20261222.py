"""改正 SEC-00466 PA300：官网无硬件表，中文百科 PA-300 按连字符等价写法三方写入。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.security_pricing import SecurityDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_安全_20261222.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
STANDARD_ID = "SEC-00466"
BRAND = "派网软件/Panabit"
MODEL = "PA300"
SPEC_ID = 47866
URL = "https://www.newton.com.tw/wiki/Panabit%20PA-300/8757173"
BAIKE = "https://baike.baidu.com/item/Panabit%20PA-300"
OFFICIAL = "https://www.panabit.com/product-PA"
SOURCE_NAME = "中文百科全书"
BASIS = (
    "官网 product-PA 及汇聚型、企业型I、企业型II、数据中心型I、数据中心型II 规格页打开后只有类别名，没有 PA300 硬件表。"
    "中文百科打开后正文是 Panabit PA-300，网络吞吐量 80Mbps，并发连线数 100000，"
    "局域网接口 5个10/100/1000m，外形尺寸 440×300×44.5 mm(1U)。"
    "PA300 与 PA-300 只差连字符，按等价写法可以对上。库里没有另一条 PA-300。"
    "百度百科打开后正文是 Panabit PA-300，概述写网络吞吐量 80Mbps、并发连接数 100000，"
    "局域网接口、console、外形尺寸、电源、温度、湿度与中文百科同一栏对得上。"
    "MyPrice PA-300 参数页只有适用范围和适用软件环境，没有硬件规格表。"
    "中科新远 itzkxy 页打开后标题是 PA-300，没有硬件规格表，不单靠这一页写入。"
    "xinquanmod 页打开后标题是 PA-300，正文写成 PA-310 和 200Mbps，不是本型号硬件规格表，不抄。"
    "没有把 PA-300P-H、PA-300P-IS、PA-310 的规格抄过来。"
    "参数页不是官网，型号保持 PA300，不改名，不写别名。"
    "按三方写入，来源标三方、低置信。页面写了 1U 的只写入规格正文机箱高度，不改 rack_units。"
)
FIELDS = [
    ("基本參數", "产品型号", "Panabit PA-300"),
    ("基本參數", "適用範圍", "中小企業"),
    ("基本參數", "用戶人數", "300用戶以下"),
    ("基本參數", "網路吞吐量", "80Mbps"),
    ("基本參數", "並發連線數", "100000"),
    ("基本參數", "主要功能", "信息安全網關"),
    ("基本參數", "主要功能", "5個10/100/1000M接口 雙路頻寬管理"),
    ("基本參數", "主要功能", "支持雙bypass功能"),
    ("基本參數", "主要功能", "URL過濾, 重定向"),
    ("基本參數", "主要功能", "標配單交流電源"),
    ("基本參數", "主要功能", "強大的上網行為管理及內容審計"),
    ("基本參數", "主要功能", "基於套用的高精度頻寬管理"),
    ("基本參數", "主要功能", "靈活的網路接入及多鏈路負載均衡"),
    ("基本參數", "主要功能", "強大的病毒過濾功能, 包括網頁防毒、電子郵件防毒、檔案傳輸防毒、病毒過濾日誌等"),
    ("基本參數", "主要功能", "具有防火牆功能"),
    ("基本參數", "主要功能", "集中網管功能, 提供網路級網管平台, 實現的集群管理"),
    ("產品概述", "適用軟體環境", "windows95/98/2000/2003/xp/vista"),
    ("其他參數", "區域網路接口", "5個10/100/1000m 網路接口"),
    ("其他參數", "其他擴展接口", "1個console口"),
    ("其他參數", "電源電壓", "110V～240V 50/60Hz"),
    ("其他參數", "外形尺寸", "440×300×44.5 mm(1U)"),
    ("其他參數", "工作環境", "工作溫度: 0℃-40℃"),
    ("其他參數", "工作環境", "工作濕度: 10%-85%非冷凝"),
    ("其他參數", "工作環境", "存儲溫度: -25℃-65℃"),
    ("其他參數", "工作環境", "存儲濕度: 5%-95% 非冷凝"),
    ("其他參數", "机箱高度", "1U"),
]
NET_GUARD = {44720: 11, 44721: 11}
GUARD_SPECS = {
    47819: (3, "DAS-LOG-180"),
    47820: (7, "DAS-NTA-200"),
    47821: (8, "DAS-RAS-Q128"),
    47822: (4, "DAS-USM150"),
    47823: (4, "DAS-USM800"),
    47824: (4, "DAS-USM1000"),
    47825: (4, "DAS-USM200"),
    47826: (4, "DAS-USM500"),
    47827: (41, "SU-FGAP3000-SAE-D3"),
    47828: (31, "SFL-1800DN"),
    47829: (30, "SFL-2000DN"),
    47830: (9, "RJ-iTop II-CG20YFD"),
    47831: (6, "AW-C-1006"),
    47832: (6, "AW-C-1006-N"),
    47833: (5, "AW-C1016"),
    47834: (5, "PTA-APK-4000/BC"),
    47835: (5, "PTA-FA100/BC"),
    47836: (5, "PTA-FM300/BC"),
    47837: (5, "PTA-U-2000/BC"),
    47838: (5, "PTA-U-FA100/BC"),
    47839: (5, "PTA-U-FA200/BC"),
    47840: (5, "PTD 1000B-FP100/BC"),
    47841: (6, "PTF-5402/BC"),
    47842: (6, "PTF-5412/BC"),
    47843: (6, "PTF-6802/BC"),
    47844: (5, "PTF-IDS-LN2004/BC"),
    47845: (5, "PTF-IDS-MC3106-E/BC"),
    47846: (5, "PTF-IDS-MC4106-R/BC"),
    47847: (6, "PTF-IPS-LN2004/BC"),
    47848: (5, "PTF-IPS-MC3106/BC"),
    47849: (5, "PTF-IPS-MC3106-E/BC"),
    47850: (5, "PTF-IPS-MC3106-ER/BC"),
    47851: (6, "PTF-LN2004/BC"),
    47852: (5, "PTF-MC3106-E-BLD"),
    47853: (5, "PTF-MC3106-ER/BC"),
    47854: (5, "PTF-MC4100/BC"),
    47855: (6, "PTF-MC4106/BC"),
    47856: (6, "PTF-MC4106-R/BC"),
    47857: (6, "PTF-MC4110/BC"),
    47858: (6, "KFW-1000"),
    47859: (2, "KFW-4000"),
    47860: (19, "BMG-500"),
    47861: (12, "F5100-10"),
    47862: (12, "F5100-21"),
    47863: (5, "F5100-24"),
    47864: (13, "F5500-10"),
    47865: (12, "F5500-21"),
}


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_pa300_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    return dest


def one(db: Session, standard_id: str) -> SecurityDevice:
    return db.query(SecurityDevice).filter(SecurityDevice.standard_id == standard_id).one()


def apply(db: Session) -> None:
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47865:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47865, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in GUARD_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError((spec_id, product.field_count, product.model))
    item = one(db, STANDARD_ID)
    if item.model != MODEL or item.manufacturer != BRAND or item.spec_product_id or item.is_archived:
        raise RuntimeError((item.model, item.manufacturer, item.spec_product_id, item.is_archived))
    if item.rack_units is None or float(item.rack_units) != 1:
        raise RuntimeError(item.rack_units)
    if item.alias:
        raise RuntimeError(("alias", item.alias))
    occupied = db.query(SecurityDevice).filter(SecurityDevice.model == "PA-300").all()
    if occupied:
        raise RuntimeError(("occupied", [row.standard_id for row in occupied]))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = (item.original_price, item.template_id)
    before_others = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.original_price, row.template_id, row.rack_units, row.alias)
        for row in db.query(SecurityDevice).filter(
            SecurityDevice.standard_id >= "SEC-00434",
            SecurityDevice.standard_id <= "SEC-00483",
            SecurityDevice.standard_id != STANDARD_ID,
        ).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47865).all()
    }
    dump_database()
    product = DeviceSpecProduct(
        id=SPEC_ID,
        batch="安全-20261222-9",
        source="三方",
        manufacturer=item.manufacturer,
        series=item.series,
        model=MODEL,
        device_category="安全",
        collection_result="已提取",
        site=SOURCE_NAME,
        page_url=URL,
        collect_date="2026-12-22",
        channel_type="三方",
        channel_note="低置信",
        pdf_filename=None,
        field_count=len(FIELDS),
        remark="三方",
    )
    db.add(product)
    db.flush()
    for index, (section, name, value) in enumerate(FIELDS, 1):
        db.add(DeviceSpecField(
            product_id=product.id, section=section, field_name=name, field_value=value, sort_order=index,
        ))
    item.spec_product_id = product.id
    item.spec_match_method = "三方"
    item.source_url = URL
    item.evidence_file = None
    db.flush()
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47866, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    item = one(db, STANDARD_ID)
    if (item.original_price, item.template_id) != before_price:
        raise RuntimeError("price")
    if item.model != MODEL or item.manufacturer != BRAND or item.alias:
        raise RuntimeError(("model", item.model, item.alias))
    if item.spec_product_id != SPEC_ID or item.spec_match_method != "三方":
        raise RuntimeError(("written", item.spec_product_id, item.spec_match_method))
    if float(item.rack_units) != 1:
        raise RuntimeError(("rack", item.rack_units))
    for standard_id, old in before_others.items():
        row = one(db, standard_id)
        now = (row.model, row.spec_product_id, row.spec_match_method, row.original_price, row.template_id, row.rack_units, row.alias)
        if now != old:
            raise RuntimeError(("other row", standard_id, now, old))
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in GUARD_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError(("guard", spec_id))
    written = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == SPEC_ID).one()
    if written.field_count != len(FIELDS) or written.model != MODEL or written.source != "三方":
        raise RuntimeError("new spec")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != SPEC_ID:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != SPEC_ID:
        raise RuntimeError("sequence after")
    db.commit()
    print("wrote", SPEC_ID, "fields", len(FIELDS), "baike", BAIKE, "official", OFFICIAL)


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending_ws, third_ws, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["汇总"],
    )
    if detail.cell(434, 2).value != STANDARD_ID or detail.cell(434, 5).value != "待核":
        raise RuntimeError(("detail row", detail.cell(434, 2).value, detail.cell(434, 5).value))
    if detail.cell(451, 2).value != "SEC-00483" or detail.cell(452, 2).value:
        raise RuntimeError("detail tail")
    summary_text = "；".join(f"{name} {value}" for _, name, value in FIELDS[:4])
    values = [
        "安全", STANDARD_ID, BRAND, MODEL, "三方", MODEL, None,
        URL, None, len(FIELDS), summary_text, BASIS,
        "低", "三方", SOURCE_NAME, None,
    ]
    for col, value in enumerate(values, 1):
        _put(detail, 434, col, value)
    pending_row = None
    for row_index in range(2, pending_ws.max_row + 1):
        if pending_ws.cell(row_index, 2).value == STANDARD_ID:
            pending_row = row_index
            break
    if pending_row is None:
        raise RuntimeError("pending missing")
    pending_ws.delete_rows(pending_row, 1)
    third_row = third_ws.max_row + 1
    for col, value in enumerate([
        "安全", STANDARD_ID, BRAND, MODEL, SOURCE_NAME, URL, "低", BASIS,
    ], 1):
        _put(third_ws, third_row, col, value)
    param_row = params.max_row + 1
    for section, name, value in FIELDS:
        for col, item in enumerate(["安全", STANDARD_ID, BRAND, MODEL, "三方", section, name, value], 1):
            _put(params, param_row, col, item)
        param_row += 1
    _put(summary, 100, 2, 4)
    _put(summary, 102, 2, 22)
    _put(summary, 105, 2, "47858-47866")
    if detail.cell(434, 5).value != "三方" or detail.cell(451, 2).value != "SEC-00483" or detail.cell(452, 2).value:
        raise RuntimeError("detail after")
    if any(pending_ws.cell(row_index, 2).value == STANDARD_ID for row_index in range(2, pending_ws.max_row + 1)):
        raise RuntimeError("pending still present")
    if third_ws.cell(third_row, 2).value != STANDARD_ID:
        raise RuntimeError("third tail")
    if summary.cell(100, 2).value != 4 or summary.cell(102, 2).value != 22 or summary.cell(106, 2).value != 451:
        raise RuntimeError("summary")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 451, "third_row", third_row, "pending_end", pending_ws.max_row)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    write_excel()


if __name__ == "__main__":
    main()

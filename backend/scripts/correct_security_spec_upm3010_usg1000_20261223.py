"""改正第二十二批 SEC-01115 与 SEC-01126。不重跑第二十二批写入脚本。"""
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
PDF_NAME = "Colasoft_UPM_Userguide.pdf"
WORK_PDF = ROOT / "data" / "device_specs" / "pdfs" / PDF_NAME
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs") / PDF_NAME
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
NET_GUARD = {44720: 11, 44721: 11}
KEEP_PDFS = [
    "Zyxel_qsg_security_2020.pdf",
    "Huawei_FireHunter6000_sandbox_20251013.pdf",
    "Huawei_NIP_quick_hw_260550.pdf",
    "Huawei_UMA1000_brochure.pdf",
    "Huawei_VSCAN_brochure.pdf",
    "Array_AG_cn_brochure.pdf",
    "Huawei_SVN5600_5800_hw_spec_cn.pdf",
    "Huawei_SVN5600_5800_hw_spec_en.pdf",
]
GF6000 = {
    "SEC-00954": 47970,
    "SEC-00959": 47971,
    "SEC-00960": 47972,
    "SEC-00968": 47973,
    "SEC-00969": 47974,
    "SEC-00973": 47975,
    "SEC-00981": 47976,
}
UPM_URL = "https://www.colasoft.com/upm/"
UPM_GUIDE = "https://www.colasoft.com/download/Colasoft-UPM-Userguide.pdf"
CN_LIVE = "https://www.cngate.net/"
CN_CASE = "https://web.archive.org/web/20241202115218/https://www.cngate.net/gongyezhizaolei/153.html"
CN_CASE_152 = "https://web.archive.org/web/20240304223855/https://www.cngate.net/gongyezhizaolei/152.html"
CN_USG = "https://web.archive.org/web/20241202103634/https://www.cngate.net/bianjieanquanlei/130.html"
CN_IPS = "https://web.archive.org/web/20241202104053/https://www.cngate.net/bianjieanquanlei/129.html"
CN_NEWS = "https://web.archive.org/web/20250214120336/https://www.cngate.net/qiyexinwen/149.html"
CN_PRODUCT = "https://web.archive.org/web/2024/https://www.cngate.net/product.html"
UPM_FIELDS = [
    ("Technical Specification", "Profile", "1U"),
    ("Technical Specification", "机箱高度", "1U"),
    ("Technical Specification", "Supported Businesses", "30"),
    ("Technical Specification", "Supported Links", "10"),
    ("Technical Specification", "HDD", "16TB"),
    ("Technical Specification", "RAID Model", "RAID5"),
    ("Technical Specification", "Power(Redundant)", "800W"),
]
UPM_BASIS = (
    "打开科来英文官网 https://www.colasoft.com/upm/ 。Technical Specification 表头是 UPM Appliance，列名是 3010 和 3030。"
    "只抄 3010 列：Profile 1U、Supported Businesses 30、Supported Links 10、HDD 16TB、RAID Model RAID5、Power(Redundant) 800W。"
    "没有抄 3030 列。打开用户指南 https://www.colasoft.com/download/Colasoft-UPM-Userguide.pdf ，"
    "正文写出 UPM central servers are available in two models, UPM3010 and UPM 3030。"
    "库内型号已经是 UPM3010，用户指南也写出 UPM3010，没有改名。"
    "中文页 https://ai.colasoft.com.cn/products/upm-business-performance 打开后没有写出 UPM3010，没有因此丢掉英文官网系列表。"
    "官网 Technical Specifications PDF 和 Datasheet PDF 打开后没有硬件型号列，没有把软件运行环境抄成这台设备的硬件规格。"
    "Profile 1U 写入规格正文机箱高度，没有改 rack_units。没有并进其他科来型号。"
)
USG_BASIS = (
    "官网现站浏览器再次打开为 504。已打开官网存档 "
    "https://web.archive.org/web/20241202115218/https://www.cngate.net/gongyezhizaolei/153.html 。"
    "正文写出推荐使用科能腾达公司自主生产研发的下一代防火墙，并写出 USG1000最大可支持450Mbps的IPsec的吞吐量，300Mbps的SSL-VPN吞吐量。"
    "页面没有写出 CNGate-USG-1000，也没有写出 USG-1000。"
    "已打开官网存档下一代防火墙页、入侵防御页、新闻页、产品中心页和其余产品展示页，分别写出 APPWay、APPIPS、CNGate-USG 系列，没有写出 CNGate-USG-1000 或 USG-1000。"
    "少了厂商前缀和连字符，属于写法偏差的候选，但打开后的官网页没有写出库内整串或 USG-1000，不能确认 USG1000 就是库内 CNGate-USG-1000。"
    "案例页不是硬件参数页，没有改名，也没有按案例页补规格。"
    "没有把 https://web.archive.org/web/20240304223855/https://www.cngate.net/gongyezhizaolei/152.html 里没有点名型号的 450M 抄到该型号。"
    "没有并进其他 CNGate-USG 型号。"
)
CN_BASES = {
    "SEC-01116": (
        CN_NEWS,
        "官网现站浏览器再次打开为 504。已打开官网存档新闻页，正文写出 CNGate-SIEM-DataView 系列，没有写出 SIEM-DataView-H1000。"
        "已打开产品中心和检测响应类存档页，没有写出该型号整串。没有把系列名参数抄到该型号。没有并进 SIEM-DataView-H2000 或 SIEM-DataView-H3000。",
    ),
    "SEC-01117": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-SIEM-DataView 系列，没有写出 SIEM-DataView-H2000。"
        "没有并进 SIEM-DataView-H1000 或 SIEM-DataView-H3000。",
    ),
    "SEC-01118": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-SIEM-DataView 系列，没有写出 SIEM-DataView-H3000。"
        "没有并进 SIEM-DataView-H1000 或 SIEM-DataView-H2000。",
    ),
    "SEC-01119": (
        CN_IPS,
        "官网现站浏览器再次打开为 504。已打开官网存档入侵防御页，正文写出 APPIPS，没有写出 CNGate-IPS-H1000。"
        "没有把系列页参数抄到该型号。没有并进其他 CNGate-IPS-H 型号。",
    ),
    "SEC-01120": (
        CN_IPS,
        "官网现站打不开。已打开官网存档入侵防御页和新闻页，正文写出 APPIPS 和 CNGate-IDS&IPS 系列，没有写出 CNGate-IPS-H10000。"
        "没有并进其他 CNGate-IPS-H 型号。",
    ),
    "SEC-01121": (
        CN_IPS,
        "官网现站打不开。已打开官网存档入侵防御页，正文写出 APPIPS，没有写出 CNGate-IPS-H2000。没有并进其他 CNGate-IPS-H 型号。",
    ),
    "SEC-01122": (
        CN_IPS,
        "官网现站打不开。已打开官网存档入侵防御页，正文写出 APPIPS，没有写出 CNGate-IPS-H3000。没有并进其他 CNGate-IPS-H 型号。",
    ),
    "SEC-01123": (
        CN_IPS,
        "官网现站打不开。已打开官网存档入侵防御页，正文写出 APPIPS，没有写出 CNGate-IPS-H5000。没有并进其他 CNGate-IPS-H 型号。",
    ),
    "SEC-01124": (
        CN_IPS,
        "官网现站打不开。已打开官网存档入侵防御页，正文写出 APPIPS，没有写出 CNGate-IPS-H800。没有并进其他 CNGate-IPS-H 型号。",
    ),
    "SEC-01125": (
        CN_IPS,
        "官网现站打不开。已打开官网存档入侵防御页，正文写出 APPIPS，没有写出 CNGate-IPS-H8000。没有并进其他 CNGate-IPS-H 型号。",
    ),
    "SEC-01127": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页和下一代防火墙页，正文写出 CNGate-USG 系列和 APPWay，没有写出 CNGate-USG-10000。"
        "瀚科商城检索摘要点名该型号和报价，打开后的商城列表页没有写出该型号，也没有硬件规格。没有并进其他 CNGate-USG 型号。",
    ),
    "SEC-01128": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-USG 系列，没有写出 CNGate-USG-15000。没有并进其他 CNGate-USG 型号。",
    ),
    "SEC-01129": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-USG 系列，没有写出 CNGate-USG-500。没有并进其他 CNGate-USG 型号。",
    ),
    "SEC-01130": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-USG 系列，没有写出 CNGate-USG-5000。"
        "没有并进 CNGate-USG-5000L 或其他 CNGate-USG 型号。",
    ),
    "SEC-01131": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-USG 系列，没有写出 CNGate-USG-5000L。没有并进 CNGate-USG-5000。",
    ),
    "SEC-01132": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H1000。"
        "没有把系列页参数抄到该型号。没有并进其他 CNGate-WAF-H 型号。",
    ),
    "SEC-01133": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H10000。没有并进其他 CNGate-WAF-H 型号。",
    ),
    "SEC-01134": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H2000。没有并进其他 CNGate-WAF-H 型号。",
    ),
    "SEC-01135": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H3000。没有并进其他 CNGate-WAF-H 型号。",
    ),
    "SEC-01136": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H5000。没有并进其他 CNGate-WAF-H 型号。",
    ),
    "SEC-01137": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H800。没有并进其他 CNGate-WAF-H 型号。",
    ),
    "SEC-01138": (
        CN_NEWS,
        "官网现站打不开。已打开官网存档新闻页，正文写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H8000。没有并进其他 CNGate-WAF-H 型号。",
    ),
}


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_correct_upm3010_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def check_pdfs() -> None:
    for path in (WORK_PDF, MAIN_PDF):
        if not path.is_file() or path.read_bytes()[:5] != b"%PDF-":
            raise RuntimeError(("pdf", path))
    main_dir = MAIN_PDF.parent
    for name in KEEP_PDFS:
        path = main_dir / name
        if not path.is_file() or path.read_bytes()[:5] != b"%PDF-":
            raise RuntimeError(("keep pdf", name))


def apply(db: Session) -> None:
    check_pdfs()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47977:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47977, True):
        raise RuntimeError("sequence")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(missing)
    m1360 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47977).one()
    if m1360.model != "BDFW-M1360" or m1360.field_count != 15:
        raise RuntimeError("47977")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for standard_id, spec_id in GF6000.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError((standard_id, spec_id))
    upm = one(db, "SEC-01115")
    usg = one(db, "SEC-01126")
    if upm.model != "UPM3010" or upm.manufacturer != "科来/Colasoft" or upm.spec_product_id or upm.is_archived:
        raise RuntimeError("upm before")
    if usg.model != "CNGate-USG-1000" or usg.manufacturer != "科能腾达/CNGATE" or usg.spec_product_id or usg.is_archived:
        raise RuntimeError("usg before")
    if float(upm.rack_units) != 1 or float(usg.rack_units) != 1:
        raise RuntimeError("rack before")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id, row.model, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(["SEC-01115", "SEC-01126"])).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47977).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01151")).all()
        if row.standard_id != "SEC-01115"
    }
    dump_database()
    product = DeviceSpecProduct(
        id=47978,
        batch="安全-20261222-22改正",
        source="官网",
        manufacturer=upm.manufacturer,
        series=upm.series,
        model="UPM3010",
        device_category="安全",
        collection_result="已提取",
        site="Colasoft",
        page_url=UPM_URL,
        collect_date="2026-12-23",
        channel_type="官网",
        channel_note=None,
        pdf_filename=PDF_NAME,
        field_count=len(UPM_FIELDS),
        remark="系列级参数",
    )
    db.add(product)
    db.flush()
    for index, (section, name, value) in enumerate(UPM_FIELDS, 1):
        db.add(DeviceSpecField(
            product_id=product.id, section=section, field_name=name, field_value=value, sort_order=index,
        ))
    upm.spec_product_id = 47978
    upm.spec_match_method = "系列级参数"
    upm.source_url = UPM_URL
    upm.evidence_file = PDF_NAME
    db.flush()
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47978, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id, item.model, item.alias) != old:
            raise RuntimeError(("price or model", standard_id))
    if one(db, "SEC-01126").spec_product_id:
        raise RuntimeError("usg wrote spec")
    if one(db, "SEC-01115").model != "UPM3010":
        raise RuntimeError("renamed")
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01151")).all()
        if row.standard_id != "SEC-01115"
    }
    if after_prior != before_prior:
        raise RuntimeError("other rows changed")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47977).one().field_count != 15:
        raise RuntimeError("47977 changed")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47978:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47978:
        raise RuntimeError("sequence after")
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def find_row(ws, standard_id: str, start: int = 2) -> int:
    for row in range(start, ws.max_row + 1):
        if ws.cell(row, 2).value == standard_id:
            return row
    raise RuntimeError(("missing row", standard_id))


def write_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending_ws, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    if detail.cell(1065, 2).value != "SEC-01115" or detail.cell(1065, 5).value != "待核":
        raise RuntimeError("detail 01115")
    if detail.cell(1076, 2).value != "SEC-01126" or detail.cell(1076, 5).value != "待核":
        raise RuntimeError("detail 01126")
    if detail.cell(1101, 2).value != "SEC-01151" or detail.cell(1102, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(798, 2).value != "SEC-01115" or pending_ws.cell(833, 2).value != "SEC-01151":
        raise RuntimeError("pending before")
    if params.cell(3393, 2).value != "SEC-01144" or params.cell(3394, 2).value:
        raise RuntimeError("param tail")
    if summary.cell(250, 2).value != 1101:
        raise RuntimeError("summary")
    summary_text = "；".join(f"{name} {value}" for _, name, value in UPM_FIELDS[:4])
    values = [
        "安全", "SEC-01115", "科来/Colasoft", "UPM3010", "系列级参数", "UPM3010", None,
        UPM_URL, PDF_NAME, len(UPM_FIELDS), summary_text, UPM_BASIS,
        "高", "官网", "Colasoft", None,
    ]
    for col, value in enumerate(values, 1):
        _put(detail, 1065, col, value)
    _put(detail, 1076, 8, CN_CASE)
    _put(detail, 1076, 12, USG_BASIS)
    _put(detail, 1076, 16, USG_BASIS)
    for standard_id, (url, basis) in CN_BASES.items():
        row = find_row(detail, standard_id, 1052)
        if detail.cell(row, 5).value != "待核":
            raise RuntimeError(("cn disposition", standard_id))
        _put(detail, row, 8, url)
        _put(detail, row, 12, basis)
        _put(detail, row, 16, basis)
    kept = []
    last = pending_ws.max_row
    while last > 1 and not pending_ws.cell(last, 2).value:
        last -= 1
    for row in range(2, last + 1):
        standard_id = pending_ws.cell(row, 2).value
        values = [pending_ws.cell(row, col).value for col in range(1, 7)]
        if standard_id == "SEC-01115":
            continue
        if standard_id == "SEC-01126":
            values[4] = CN_CASE
            values[5] = USG_BASIS
        elif standard_id in CN_BASES:
            values[4] = CN_BASES[standard_id][0]
            values[5] = CN_BASES[standard_id][1]
        kept.append(values)
    for row in range(2, last + 1):
        for col in range(1, 7):
            pending_ws.cell(row, col).value = None
    for offset, values in enumerate(kept):
        for col, value in enumerate(values, 1):
            _put(pending_ws, 2 + offset, col, value)
    pending_end = 1 + len(kept)
    param_row = 3394
    for section, name, value in UPM_FIELDS:
        for col, item in enumerate(["安全", "SEC-01115", "科来/Colasoft", "UPM3010", "系列级参数", section, name, value], 1):
            _put(params, param_row, col, item)
        param_row += 1
    _put(summary, 242, 2, 0)
    _put(summary, 243, 2, 1)
    _put(summary, 244, 2, 1)
    _put(summary, 245, 2, 2)
    _put(summary, 246, 2, 46)
    _put(summary, 247, 2, 0)
    _put(summary, 248, 2, 0)
    _put(summary, 249, 2, "47977、47978")
    _put(summary, 250, 2, 1101)
    if detail.cell(1065, 5).value != "系列级参数" or detail.cell(1076, 5).value != "待核":
        raise RuntimeError("detail after")
    if "USG1000" not in str(detail.cell(1076, 12).value) or "不能确认" not in str(detail.cell(1076, 12).value):
        raise RuntimeError("usg basis")
    if detail.cell(1101, 2).value != "SEC-01151" or detail.cell(1102, 2).value:
        raise RuntimeError("detail tail after")
    if pending_ws.cell(pending_end, 2).value != "SEC-01151" or pending_ws.cell(pending_end + 1, 2).value:
        raise RuntimeError(("pending tail", pending_ws.cell(pending_end, 2).value))
    if any(pending_ws.cell(row, 2).value == "SEC-01115" for row in range(2, pending_end + 1)):
        raise RuntimeError("pending still has 01115")
    if params.cell(param_row - 1, 2).value != "SEC-01115" or params.cell(param_row, 2).value:
        raise RuntimeError("param tail after")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1101, "pending_end", pending_end, "param_end", param_row - 1)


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
    print("corrected UPM3010 47978; CNGate-USG-1000 pending")


if __name__ == "__main__":
    main()

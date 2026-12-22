"""安全库第五批 50 条补采。窗口 SEC-00233 到 SEC-00282，已有规格的跳过不改。"""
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
from app.models.device_spec import DeviceSpecProduct
from app.models.security_pricing import SecurityDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_安全_20261222.xlsx"
PDF_DIR = ROOT / "data" / "device_specs" / "pdfs"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
APT_URL = "https://www.dbappsecurity.com.cn/content/details6065_122555.html"
APT_G2000_URL = "https://www.dbappsecurity.com.cn/content/details6065_122554.html"
CPT_URL = "https://www.dbappsecurity.com.cn/product/cloud165.html"
DBAUDITOR_URL = "https://www.dbappsecurity.com.cn/content/details6065_207202.html"
DBAUDITOR_PAGE = "https://www.dbappsecurity.com.cn/product/cloud154.html"
DDOS_URL = "https://www.dbappsecurity.com.cn/content/details6068_122905.html"
DJBH_URL = "https://www.dbappsecurity.com.cn/product/cloud165.html"
DPI_URL = "https://www.dbappsecurity.com.cn/product/cloud152.html"
EDR_URL = "https://www.dbappsecurity.com.cn/product/cloud158.html"
NAC_URL = "https://www.dbappsecurity.com.cn/product/cloud5103.html"
IPS_URL = "https://www.dbappsecurity.com.cn/content/details6068_122920.html"
LOG_URL = "https://www.dbappsecurity.com.cn/product/cloud159.html"
LOG_A1000_URL = "https://www.dbappsecurity.com.cn/content/details6065_122553.html"
ZOL_LOG200_URL = "https://detail.zol.com.cn/application_monitoring/index1229027.shtml"
ZOL_ANHENG_URL = "https://detail.zol.com.cn/application_monitoring/anheng/"
ZOL_FW_URL = "https://detail.zol.com.cn/firewall/anheng/"
PCONLINE_SEARCH = "https://ks.pconline.com.cn/?q="
NET_GUARD = {44720: 11, 44721: 11}
BRAND = "安恒信息/DAS-SECURITY"


def pending(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "brand": BRAND, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
    }


def missing(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "brand": BRAND, "model": model,
        "disposition": "仍未找到", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
    }


ROWS = [
    pending("SEC-00233", "DAS-APT-5080", APT_URL,
            "官网 APT 白皮书标题是明御APT攻击预警平台(DAS-APT-G)，另一份是 DAS-APT-G2000，没有 DAS-APT-5080。相近名称不能确认是库内整串。太平洋搜索没有该型号。整条待核。"),
    pending("SEC-00234", "DAS-APT-680", APT_G2000_URL,
            "官网 APT 白皮书没有 DAS-APT-680。没有并进 DAS-APT-5080。太平洋搜索命中的是宇瞻存储卡，不是该型号。整条待核。"),
    pending("SEC-00235", "DAS-APT-830", APT_URL,
            "官网 APT 白皮书没有 DAS-APT-830。没有并进 DAS-APT-680。整条待核。"),
    missing("SEC-00236", "DAS-CPT-1080", CPT_URL,
            "官网明鉴信息安全等级保护检查工具箱页没有 DAS-CPT-1080。中关村安恒应用监管和防火墙列表没有该型号。太平洋搜索没有该型号。京东搜索跳到登录页。没有相近页。"),
    missing("SEC-00237", "DAS-CPT-1580", CPT_URL,
            "官网等保工具箱页没有 DAS-CPT-1580。没有并进 DAS-CPT-1080。中关村和太平洋没有该型号。没有相近页。"),
    missing("SEC-00238", "DAS-CPT-2080", CPT_URL,
            "官网等保工具箱页没有 DAS-CPT-2080。没有并进 DAS-CPT-1580。中关村和太平洋没有该型号。没有相近页。"),
    missing("SEC-00239", "DAS-CPT-2580", CPT_URL,
            "官网等保工具箱页没有 DAS-CPT-2580。没有并进 DAS-CPT-2080。中关村和太平洋没有该型号。没有相近页。"),
    missing("SEC-00240", "DAS-CPT-580", CPT_URL,
            "官网等保工具箱页没有 DAS-CPT-580。太平洋搜索没有该型号。中关村安恒列表没有该型号。没有相近页。"),
    pending("SEC-00241", "DAS-DBAuditor", DBAUDITOR_URL,
            "官网手册标题是明御数据库审计与风险控制系统（DAS-DBAuditor/V4.0），标题前多了产品名和版本，不是库内整串 DAS-DBAuditor。正文简称 DAS-DBAuditor，没有硬件规格表。没有并进 DBAuditor-A1000。整条待核。"),
    pending("SEC-00242", "DBAuditor-A1000", DBAUDITOR_PAGE,
            "官网数据库审计页没有 DBAuditor-A1000。库内整串没有 DAS 前缀，没有并进 DAS-DBAuditor。太平洋搜索命中的是带 A1000 显卡的工作站，不是该型号。整条待核。"),
    missing("SEC-00243", "DAS-DDOS-10090", DDOS_URL,
            "官网 DDoS 知识页没有 DAS-DDOS-10090，也没有 DAS-DDOS 硬件型号表。中关村安恒列表没有该型号。太平洋搜索没有该型号。京东搜索跳到登录页。没有相近页。"),
    missing("SEC-00244", "DAS-DDOS-1080", DDOS_URL,
            "官网 DDoS 知识页没有 DAS-DDOS-1080。没有并进 DAS-DDOS-10090。中关村和太平洋没有该型号。没有相近页。"),
    missing("SEC-00245", "DAS-DDOS-1090", DDOS_URL,
            "官网 DDoS 知识页没有 DAS-DDOS-1090。没有并进 DAS-DDOS-1080。中关村和太平洋没有该型号。没有相近页。"),
    missing("SEC-00246", "DAS-DDOS-2080", DDOS_URL,
            "官网 DDoS 知识页没有 DAS-DDOS-2080。没有并进 DAS-DDOS-1090。中关村和太平洋没有该型号。没有相近页。"),
    missing("SEC-00247", "DAS-DDOS-2090", DDOS_URL,
            "官网 DDoS 知识页没有 DAS-DDOS-2090。没有并进 DAS-DDOS-2080。中关村和太平洋没有该型号。没有相近页。"),
    missing("SEC-00248", "DAS-DDOS-4090", DDOS_URL,
            "官网 DDoS 知识页没有 DAS-DDOS-4090。没有并进 DAS-DDOS-2090。中关村和太平洋没有该型号。没有相近页。"),
    missing("SEC-00249", "DAS-DDOS-590", DDOS_URL,
            "官网 DDoS 知识页没有 DAS-DDOS-590。太平洋搜索没有该型号。中关村安恒列表没有该型号。没有相近页。"),
    missing("SEC-00250", "DAS-DJBH-3080", DJBH_URL,
            "官网等保工具箱页和堡垒机页分别写明鉴工具箱、DAS-USM，没有 DAS-DJBH-3080。中关村安恒列表没有该型号。太平洋搜索没有该型号。没有相近页。"),
    missing("SEC-00251", "DAS-DJBH-3090", DJBH_URL,
            "官网没有 DAS-DJBH-3090。没有并进 DAS-DJBH-3080。中关村和太平洋没有该型号。没有相近页。"),
    missing("SEC-00252", "DAS-DJBH-5080", DJBH_URL,
            "官网没有 DAS-DJBH-5080。太平洋搜索没有该型号。中关村安恒列表没有该型号。没有相近页。"),
    pending("SEC-00253", "DAS-DPI-1080", DPI_URL,
            "官网全流量页写明御全流量深度威胁检测平台（DAS-DPI），没有 DAS-DPI-1080。相近系列名不能确认是库内整串。太平洋搜索没有该型号。整条待核。"),
    pending("SEC-00254", "DAS-DPI-1090", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-1090。没有并进 DAS-DPI-1080。整条待核。"),
    pending("SEC-00255", "DAS-DPI-1500", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-1500。没有并进 DAS-DPI-1090。整条待核。"),
    pending("SEC-00256", "DAS-DPI-3000", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-3000。没有并进 DAS-DPI-1500。整条待核。"),
    pending("SEC-00257", "DAS-DPI-3090", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-3090。没有并进 DAS-DPI-3000。整条待核。"),
    pending("SEC-00258", "DAS-DPI-500", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-500。太平洋搜索没有该型号。整条待核。"),
    pending("SEC-00259", "DAS-DPI-5080", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-5080。没有并进 DAS-DPI-500。整条待核。"),
    pending("SEC-00260", "DAS-DPI-5090", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-5090。没有并进 DAS-DPI-5080。整条待核。"),
    pending("SEC-00261", "DAS-DPI-580", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-580。没有并进 DAS-DPI-500。整条待核。"),
    pending("SEC-00262", "DAS-DPI-590", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-590。没有并进 DAS-DPI-580。整条待核。"),
    pending("SEC-00263", "DAS-EDR", EDR_URL,
            "官网终端安全页标题是明御终端安全及防病毒系统（EDR），没有库内整串 DAS-EDR。相近名称不能确认是同一个产品。太平洋搜索命中的是空气净化器和存储设备。整条待核。"),
    pending("SEC-00264", "DAS-EDR-NAC-200", NAC_URL,
            "官网终端准入页写明御终端准入控制系统，没有 DAS-EDR-NAC-200。相近准入页不能确认是库内整串。太平洋搜索没有该型号。整条待核。"),
    pending("SEC-00265", "EDR-EE-2000", EDR_URL,
            "官网 EDR 页没有 EDR-EE-2000。库内整串没有 DAS 前缀，没有并进 DAS-EDR。太平洋搜索命中的是耳机。整条待核。"),
    missing("SEC-00266", "DAS-IPS510", IPS_URL,
            "官网 IPS 知识页没有 DAS-IPS510。入侵检测页写的是 DAS-NTA，防火墙页写的是 DAS-TGFW。中关村安恒防火墙列表是 DAS-NGFW 和 WAF。太平洋搜索没有该型号。没有相近页。"),
    pending("SEC-00267", "DAS-LOG-1000", LOG_A1000_URL,
            "官网白皮书标题是明御综合日志审计分析平台（DAS-LOG-A1000-ZU），没有 DAS-LOG-1000。相近名称不能确认是库内整串。太平洋搜索命中的是 DATALOGIC 扫描器。整条待核。"),
    pending("SEC-00268", "DAS-LOG-1080", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1080。没有并进 DAS-LOG-1000。太平洋搜索没有该型号。整条待核。"),
    pending("SEC-00269", "DAS-LOG-120", LOG_URL,
            "官网日志审计页没有 DAS-LOG-120。太平洋搜索没有该型号。中关村相近页是安恒DAS-LOG-100，标题带厂商品牌前缀。整条待核。"),
    pending("SEC-00270", "DAS-LOG-1200-C", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1200-C。库内整串带连字符和 C 后缀，没有并进 DAS-LOG-1200。太平洋搜索命中的是摄像机和净水器。整条待核。"),
    pending("SEC-00271", "DAS-LOG-1500", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1500。太平洋搜索没有该型号。整条待核。"),
    pending("SEC-00272", "DAS-LOG-1700", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1700。没有并进 DAS-LOG-1500。整条待核。"),
    pending("SEC-00273", "DAS-LOG-1730", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1730。没有并进 DAS-LOG-1700。整条待核。"),
    pending("SEC-00274", "DAS-LOG-180", ZOL_ANHENG_URL,
            "官网日志审计页没有 DAS-LOG-180。中关村安恒列表有安恒DAS-LOG-100、安恒DAS-LOG-200、安恒DAS-LOG-460，标题带厂商品牌前缀，不是库内整串。太平洋搜索命中的是空气净化器。整条待核。"),
    pending("SEC-00275", "DAS-LOG-1800", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1800。没有并进 DAS-LOG-1730。整条待核。"),
    pending("SEC-00276", "DAS-LOG-190", ZOL_ANHENG_URL,
            "官网日志审计页没有 DAS-LOG-190。没有并进 DAS-LOG-180。中关村相近页标题带厂商品牌前缀。整条待核。"),
    pending("SEC-00277", "DAS-LOG-1900", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1900。没有并进 DAS-LOG-1800。整条待核。"),
    pending("SEC-00278", "DAS-LOG-200", ZOL_LOG200_URL,
            "官网日志审计页没有 DAS-LOG-200。中关村产品页标题是安恒DAS-LOG-200，带厂商品牌前缀，不是库内整串，不要采用。太平洋搜索命中的是 DATALOGIC 扫描器。整条待核。"),
    pending("SEC-00279", "DAS-LOG-2700", LOG_URL,
            "官网日志审计页没有 DAS-LOG-2700。没有并进 DAS-LOG-1900。整条待核。"),
    pending("SEC-00280", "DAS-LOG-280", ZOL_ANHENG_URL,
            "官网日志审计页没有 DAS-LOG-280。没有并进 DAS-LOG-200。中关村相近页标题带厂商品牌前缀。整条待核。"),
    pending("SEC-00281", "DAS-LOG-290", ZOL_ANHENG_URL,
            "官网日志审计页没有 DAS-LOG-290。没有并进 DAS-LOG-280。中关村相近页标题带厂商品牌前缀。整条待核。"),
    pending("SEC-00282", "DAS-LOG-3080", LOG_URL,
            "官网日志审计页没有 DAS-LOG-3080。太平洋搜索没有该型号。整条待核。"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    expected = [f"SEC-{n:05d}" for n in range(233, 283)]
    if ids != expected:
        raise RuntimeError(ids)
    writes = [row for row in ROWS if row["fields"]]
    if writes:
        raise RuntimeError(writes)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"待核": 34, "仍未找到": 16}:
        raise RuntimeError(counts)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_backfill_b5_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47818:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47818, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
        if item.spec_product_id:
            raise RuntimeError(("spec written", standard_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47818:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47818:
        raise RuntimeError("sequence after")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, pending_ws, summary = wb["明细"], wb["待核"], wb["汇总"]
    if detail.cell(201, 2).value != "SEC-00232" or detail.cell(202, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], 0, None, row["basis"],
            None, None, None, row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 202 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
    _put(summary, 51, 1, "第五批 50 条")
    _put(summary, 52, 1, "窗口 SEC-00233 到 SEC-00282。这 50 条当前都没有规格，没有跳过行。")
    _put(summary, 53, 1, "完全匹配")
    _put(summary, 53, 2, counts["完全匹配"])
    _put(summary, 54, 1, "系列级参数")
    _put(summary, 54, 2, counts["系列级参数"])
    _put(summary, 55, 1, "三方")
    _put(summary, 55, 2, counts["三方"])
    _put(summary, 56, 1, "仍未找到")
    _put(summary, 56, 2, counts["仍未找到"])
    _put(summary, 57, 1, "待核")
    _put(summary, 57, 2, counts["待核"])
    _put(summary, 58, 1, "并入别名")
    _put(summary, 58, 2, counts["并入别名"])
    _put(summary, 59, 1, "改名")
    _put(summary, 59, 2, counts["写法偏差改名"])
    _put(summary, 60, 1, "新规格号")
    _put(summary, 60, 2, "无")
    _put(summary, 61, 1, "明细结束行")
    _put(summary, 61, 2, 251)
    if detail.cell(251, 2).value != "SEC-00282" or detail.cell(252, 2).value:
        raise RuntimeError("detail tail")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 251, counts)


def main() -> None:
    check_lists()
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    write_excel()
    print("specs", new_ids)


if __name__ == "__main__":
    main()

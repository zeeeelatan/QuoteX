"""安全库第三批 50 条补采。窗口 SEC-00133 到 SEC-00182，已有规格的跳过不改。"""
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
PDF_DIR = ROOT / "data" / "device_specs" / "pdfs"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
AE1000_URL = "https://web.archive.org/web/20241205134438/https://www.bjyunan.cn/products.php?id=41428"
AE2000_URL = "https://web.archive.org/web/20241205131036/https://www.bjyunan.cn/products.php?id=41429"
AE3000_URL = "https://web.archive.org/web/2019/https://www.bjyunan.cn/products.php"
AS3000_URL = "https://web.archive.org/web/2019/https://www.bjyunan.cn/products.php"
AS6000_URL = "https://web.archive.org/web/20241103222402/https://www.bjyunan.cn/products.php?id=204"
SURE_TSA_URL = "https://www.suresec.net/news/202.html"
SURE_SGW_URL = "https://www.suresec.net/news/223.html"
SURE_PRODUCT_URL = "https://suresec.net/product/"
ALIYUN_URL = "https://help.aliyun.com/zh/cloud-firewall/cloudfirewall/introduction-of-intrusion-protection-principle"
ACK_IDLOG_URL = "https://www.acknetworks.com/product/showproduct.php?id=56"
ACK_IDNAC_URL = "https://www.acknetworks.com/product/showproduct.php?id=3"
AWJL_URL = "https://www.bjonvif.com/"
EISOO_URL = "https://docs.aishu.cn/help/anyrobort-family-77/13084_8805"
ABT_URL = "https://www.abtnetworks.com/temp/aqwg.html"
NET_GUARD = {44720: 11, 44721: 11}


def fields(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
    }


def missing(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "仍未找到", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
    }


def matched(standard_id, brand, model, url, field_rows, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "完全匹配", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": field_rows, "basis": basis,
    }


ROWS = [
    missing("SEC-00133", "SURE/SURE", "CASVS Netone-3000", SURE_PRODUCT_URL,
            "确信官网产品系列页没有 CASVS Netone-3000。江苏先安页标题是 NetONE-3000，厂商和库内整串都对不上。中关村搜索返回 503，太平洋搜索 403，京东搜索跳到登录页，没有打开标题正好是 CASVS Netone-3000 的产品页。"),
    pending("SEC-00134", "SURE/SURE", "SURE TSA 4000", SURE_TSA_URL,
            "确信官网新闻写的是 SURE时间戳服务系统（简称：SURE TSA），产品页标题是时间戳服务器。库内整串是 SURE TSA 4000。相近名称不能确认是同一个产品。整条待核。"),
    pending("SEC-00135", "SURE/SURE", "云翔SGW4000", SURE_SGW_URL,
            "确信官网新闻写的是云翔安全应用网关系统V2.0，没有云翔SGW4000。相近名称不能确认是同一个产品。整条待核。"),
    missing("SEC-00136", "阿里云/aliyun", "IDS-DT8000", ALIYUN_URL,
            "阿里云帮助中心云防火墙入侵防御页没有 IDS-DT8000。中关村搜索返回 503，太平洋搜索没有该型号，京东搜索跳到登录页，没有打开标题正好是 IDS-DT8000 的产品页。"),
    matched(
        "SEC-00137", "阿姆瑞特/AMARANTEN", "AE-1000", AE1000_URL,
        fields(
            ("性能参数", "产品型号", "AE-1000"),
            ("性能参数", "业务系统", "50个"),
            ("性能参数", "配置端口", "4×GE"),
            ("性能参数", "机架型", "1U"),
            ("性能参数", "电源", "AC 100-240V，50-60Hz 最大10A/350W"),
        ),
        "归档官网产品页标题正好是 AE-1000，规格表产品型号也是 AE-1000。机架型 1U 只写入规格正文，不改 rack_units。",
    ),
    pending("SEC-00138", "阿姆瑞特/AMARANTEN", "AE-2000", AE2000_URL,
            "归档官网产品页标题是 AE-2000，规格表产品型号单元格写成 AE-1000。同一页型号对不上。整条待核。"),
    pending("SEC-00139", "阿姆瑞特/AMARANTEN", "AE-3000", AE3000_URL,
            "归档官网导航列出 AE-3000，产品页 products.php?id=41430 打不开，正文看不到规格表。现网站点已换成云安信息首页。整条待核。"),
    pending("SEC-00140", "阿姆瑞特/AMARANTEN", "AS-3000Ltd-6-1G", AS3000_URL,
            "归档官网 AS-3000 规格表列名是 AS-3000Ltd，吞吐量 500Mbps~1Gbps，配置端口 6xGE。库内整串是 AS-3000Ltd-6-1G。没有并进 AS-3000LTd-6-600M。整条待核。"),
    pending("SEC-00141", "阿姆瑞特/AMARANTEN", "AS-3000Ltd-6-300M", AS3000_URL,
            "归档官网 AS-3000 规格表列名是 AS-3000Ltd，不是库内整串 AS-3000Ltd-6-300M。整条待核。"),
    pending("SEC-00142", "阿姆瑞特/AMARANTEN", "AS-3000LTd-6-600M", AS3000_URL,
            "归档官网 AS-3000 规格表列名是 AS-3000Ltd，库内整串是 AS-3000LTd-6-600M，大小写对不上。没有并进 AS-3000Ltd-6-1G。整条待核。"),
    pending("SEC-00143", "阿姆瑞特/AMARANTEN", "AS-3000Plus-10-4G", AS3000_URL,
            "归档官网规格表列名是 AS-3000Plus，配置端口 8xGE+8xSFP/2xSFP+（可扩展）。库内整串是 AS-3000Plus-10-4G。口数是可变范围。整条待核。"),
    pending("SEC-00144", "阿姆瑞特/AMARANTEN", "AS-3000Plus-14-6G", AS3000_URL,
            "归档官网规格表列名是 AS-3000Plus，不是库内整串 AS-3000Plus-14-6G。口数写可扩展。整条待核。"),
    pending("SEC-00145", "阿姆瑞特/AMARANTEN", "AS-3000Pro-8-2G", AS3000_URL,
            "归档官网规格表列名是 AS-3000Pro，配置端口 6 xGE+2xSFP/4xSFP（可扩展）。库内整串是 AS-3000Pro-8-2G。口数是可变范围。整条待核。"),
    pending("SEC-00146", "阿姆瑞特/AMARANTEN", "AS-6000Ltd-128-10G", AS6000_URL,
            "归档官网 AS-6000 规格表列名是 AS-6000Ltd，配置端口 4 xGE/6xGE+4xSFP（可扩展）。库内整串是 AS-6000Ltd-128-10G。整条待核。"),
    pending("SEC-00147", "阿姆瑞特/AMARANTEN", "AS-6000Ltd-48-10G", AS6000_URL,
            "归档官网规格表列名是 AS-6000Ltd，不是库内整串 AS-6000Ltd-48-10G。口数写可扩展。整条待核。"),
    pending("SEC-00148", "阿姆瑞特/AMARANTEN", "AS-6000Plus-128-40G", AS6000_URL,
            "归档官网规格表列名是 AS-6000Plus，不是库内整串 AS-6000Plus-128-40G。口数写可扩展。整条待核。"),
    pending("SEC-00149", "阿姆瑞特/AMARANTEN", "AS-6000Plus-48-40G", AS6000_URL,
            "归档官网规格表列名是 AS-6000Plus，不是库内整串 AS-6000Plus-48-40G。口数写可扩展。整条待核。"),
    pending("SEC-00150", "阿姆瑞特/AMARANTEN", "AS-6000Pro-128-20G", AS6000_URL,
            "归档官网规格表列名是 AS-6000Pro，不是库内整串 AS-6000Pro-128-20G。口数写可扩展。整条待核。"),
    pending("SEC-00151", "阿姆瑞特/AMARANTEN", "AS-6000Pro-48-20G", AS6000_URL,
            "归档官网规格表列名是 AS-6000Pro，不是库内整串 AS-6000Pro-48-20G。口数写可扩展。整条待核。"),
    pending("SEC-00152", "阿姆瑞特/AMARANTEN", "AS-6000-T-120G", AS6000_URL,
            "归档官网规格表列名是 AS-6000-T-120，少了字母 G。库内整串是 AS-6000-T-120G。少一个字母不互并。整条待核。"),
    pending("SEC-00153", "阿姆瑞特/AMARANTEN", "AS-6000-T-200G", AS6000_URL,
            "归档官网规格表列名是 AS-6000-T-200，少了字母 G。库内整串是 AS-6000-T-200G。少一个字母不互并。整条待核。"),
    pending("SEC-00154", "阿姆瑞特/AMARANTEN", "AS-6000-T-80G", AS6000_URL,
            "归档官网规格表列名是 AS-6000-T-80，少了字母 G。库内整串是 AS-6000-T-80G。少一个字母不互并。整条待核。"),
    missing("SEC-00155", "阿姆瑞特/AMARANTEN", "AS-VPBJ-101", AS3000_URL,
            "归档官网产品导航和 AS-3000、AS-6000 规格表都没有 AS-VPBJ-101。中关村产品页返回 503，太平洋搜索页没有该型号，京东搜索跳到登录页，没有打开标题正好是 AS-VPBJ-101 的产品页。"),
    missing("SEC-00156", "阿姆瑞特/AMARANTEN", "AS-VPBJ-102", AS3000_URL,
            "归档官网没有 AS-VPBJ-102。没有并进 AS-VPBJ-101。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-102 的产品页。"),
    missing("SEC-00157", "阿姆瑞特/AMARANTEN", "AS-VPBJ-103", AS3000_URL,
            "归档官网没有 AS-VPBJ-103。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-103 的产品页。"),
    missing("SEC-00158", "阿姆瑞特/AMARANTEN", "AS-VPBJ-110", AS3000_URL,
            "归档官网没有 AS-VPBJ-110。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-110 的产品页。"),
    missing("SEC-00159", "阿姆瑞特/AMARANTEN", "AS-VPBJ-115", AS3000_URL,
            "归档官网没有 AS-VPBJ-115。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-115 的产品页。"),
    missing("SEC-00160", "阿姆瑞特/AMARANTEN", "AS-VPBJ-210", AS3000_URL,
            "归档官网没有 AS-VPBJ-210。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-210 的产品页。"),
    missing("SEC-00161", "阿姆瑞特/AMARANTEN", "AS-VPBJ-215", AS3000_URL,
            "归档官网没有 AS-VPBJ-215。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-215 的产品页。"),
    missing("SEC-00162", "阿姆瑞特/AMARANTEN", "AS-VPBJ-440", AS3000_URL,
            "归档官网没有 AS-VPBJ-440。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-440 的产品页。"),
    missing("SEC-00163", "阿姆瑞特/AMARANTEN", "AS-VPBJ-445", AS3000_URL,
            "归档官网没有 AS-VPBJ-445。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-445 的产品页。"),
    missing("SEC-00164", "阿姆瑞特/AMARANTEN", "AS-VPBJ-4500", AS3000_URL,
            "归档官网没有 AS-VPBJ-4500。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-4500 的产品页。"),
    missing("SEC-00165", "阿姆瑞特/AMARANTEN", "AS-VPBJ-4505", AS3000_URL,
            "归档官网没有 AS-VPBJ-4505。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-4505 的产品页。"),
    missing("SEC-00166", "阿姆瑞特/AMARANTEN", "AS-VPBJ-6600", AS3000_URL,
            "归档官网没有 AS-VPBJ-6600。中关村产品页返回 503，没有打开标题正好是 AS-VPBJ-6600 的产品页。太平洋搜索页没有该型号，京东搜索跳到登录页。"),
    missing("SEC-00167", "阿姆瑞特/AMARANTEN", "AS-VPBJ-6605", AS3000_URL,
            "归档官网没有 AS-VPBJ-6605。没有并进 AS-VPBJ-6600。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-6605 的产品页。"),
    missing("SEC-00168", "阿姆瑞特/AMARANTEN", "AS-VPBJ-8800", AS3000_URL,
            "归档官网没有 AS-VPBJ-8800。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-8800 的产品页。"),
    missing("SEC-00169", "阿姆瑞特/AMARANTEN", "AS-VPBJ-8805", AS3000_URL,
            "归档官网没有 AS-VPBJ-8805。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-8805 的产品页。"),
    missing("SEC-00170", "阿姆瑞特/AMARANTEN", "AS-VPBJ-9200", AS3000_URL,
            "归档官网没有 AS-VPBJ-9200。中关村、太平洋、京东没有打开标题正好是 AS-VPBJ-9200 的产品页。"),
    pending("SEC-00171", "艾科网信/ACK NETWORKS", "IDLOG/ L3010", ACK_IDLOG_URL,
            "官网打开的是 IDLog下一代日志审计系列，正文没有 IDLOG/ L3010。相近系列页不能确认是库内整串。整条待核。"),
    pending("SEC-00172", "艾科网信/ACK NETWORKS", "IDLOG/ L3015", ACK_IDLOG_URL,
            "官网 IDLog 系列页没有 IDLOG/ L3015。没有并进 IDLOG/ L3010。整条待核。"),
    pending("SEC-00173", "艾科网信/ACK NETWORKS", "IDLOG/ L3026", ACK_IDLOG_URL,
            "官网 IDLog 系列页没有 IDLOG/ L3026。整条待核。"),
    pending("SEC-00174", "艾科网信/ACK NETWORKS", "IDNAC /A103", ACK_IDNAC_URL,
            "官网准入控制网关页和无线防护探针页写了 IDNac，没有 IDNAC /A103。相近名称不能确认是库内整串。整条待核。"),
    pending("SEC-00175", "艾科网信/ACK NETWORKS", "IDNAC /A105", ACK_IDNAC_URL,
            "官网页面写了 IDNac，没有 IDNAC /A105。没有并进 IDNAC /A103。整条待核。"),
    missing("SEC-00176", "艾威金垄/AWJL", "SK-HD3811-C1", AWJL_URL,
            "艾威金垄官网 bjonvif.com 打不开。中关村搜索返回 503，太平洋搜索没有该型号，京东搜索跳到登录页，没有打开标题正好是 SK-HD3811-C1 的产品页。"),
    missing("SEC-00177", "艾威金垄/AWJL", "SK-HD3811-C2", AWJL_URL,
            "官网打不开。没有并进 SK-HD3811-C1。中关村、太平洋、京东没有打开标题正好是 SK-HD3811-C2 的产品页。"),
    missing("SEC-00178", "艾威金垄/AWJL", "SK-HD3811-C3", AWJL_URL,
            "官网打不开。中关村、太平洋、京东没有打开标题正好是 SK-HD3811-C3 的产品页。"),
    pending("SEC-00179", "爱数/EISOO", "SD3000", EISOO_URL,
            "爱数帮助文档把一体机（SD3000）写成授权交付类型，AnyRobot 订阅一体机页的规格没有写出 SD3000。不能把未点名型号的一体机档抄到 SD3000。整条待核。"),
    pending("SEC-00180", "安博通/ABT", "A6310", ABT_URL,
            "官网安全网关页列出 A6410、A6420、A6430、A6440，没有 A6310。相近型号不能确认是库内整串。整条待核。"),
    pending("SEC-00181", "安博通/ABT", "A6530", ABT_URL,
            "官网安全网关页没有 A6530。没有并进 A6310。整条待核。"),
    pending("SEC-00182", "安博通/ABT", "A6740", ABT_URL,
            "官网安全网关页没有 A6740。整条待核。"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    expected = [f"SEC-{n:05d}" for n in range(133, 183)]
    if ids != expected:
        raise RuntimeError(ids)
    writes = [row for row in ROWS if row["fields"]]
    if [row["standard_id"] for row in writes] != ["SEC-00137"]:
        raise RuntimeError(writes)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"仍未找到": 21, "待核": 28, "完全匹配": 1}:
        raise RuntimeError(counts)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_backfill_b3_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def snapshot(item: SecurityDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_match_method, item.source_url,
        item.original_price, item.template_id, item.rack_units, item.is_archived, item.manufacturer,
    )


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47817:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47817, True):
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
    next_id = 47818
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-3",
            source="官网",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site="bjyunan.cn",
            page_url=row["url"],
            collect_date="2026-12-22",
            channel_type="官网",
            pdf_filename=row["pdf"],
            field_count=len(row["fields"]),
            remark=row["disposition"],
        )
        db.add(product)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"], 1):
            db.add(DeviceSpecField(
                product_id=product.id, section=section, field_name=name, field_value=value, sort_order=index,
            ))
        item.spec_product_id = product.id
        item.spec_match_method = row["disposition"]
        item.source_url = row["url"]
        item.evidence_file = row["pdf"]
        item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != [47818]:
        raise RuntimeError(new_ids)
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() < 47818:
        db.execute(text("SELECT setval('device_spec_product_id_seq', 47818, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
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
    detail, params, pending_ws, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    if detail.cell(101, 2).value != "SEC-00132" or detail.cell(102, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    param_row = params.max_row + 1
    pending_row = pending_ws.max_row + 1
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        if written:
            summary_text = "；".join(f"{name} {value}" for _, name, value in row["fields"][:4])
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            "高" if written else None, "官网" if written else None, "北京云安/阿姆瑞特官网归档" if written else None,
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 102 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 28, 1, "第三批 50 条")
    _put(summary, 29, 1, "窗口 SEC-00133 到 SEC-00182。这 50 条当前都没有规格，没有跳过行。")
    _put(summary, 30, 1, "完全匹配")
    _put(summary, 30, 2, counts["完全匹配"])
    _put(summary, 31, 1, "系列级参数")
    _put(summary, 31, 2, counts["系列级参数"])
    _put(summary, 32, 1, "三方")
    _put(summary, 32, 2, counts["三方"])
    _put(summary, 33, 1, "仍未找到")
    _put(summary, 33, 2, counts["仍未找到"])
    _put(summary, 34, 1, "待核")
    _put(summary, 34, 2, counts["待核"])
    _put(summary, 35, 1, "并入别名")
    _put(summary, 35, 2, counts["并入别名"])
    _put(summary, 36, 1, "改名")
    _put(summary, 36, 2, counts["写法偏差改名"])
    _put(summary, 37, 1, "新规格号")
    _put(summary, 37, 2, "47818")
    _put(summary, 38, 1, "明细结束行")
    _put(summary, 38, 2, 151)
    if detail.cell(151, 2).value != "SEC-00182" or detail.cell(152, 2).value:
        raise RuntimeError("detail tail")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 151, counts)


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

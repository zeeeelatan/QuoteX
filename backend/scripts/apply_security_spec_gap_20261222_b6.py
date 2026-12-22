"""安全库第六批 50 条补采。窗口 SEC-00283 到 SEC-00333，SEC-00316 已有规格跳过。"""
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
PDF_NAME = "SHARED_DAS-USM_remote_ops_20200216.pdf"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BRAND = "安恒信息/DAS-SECURITY"
NET_GUARD = {44720: 11, 44721: 11}

LOG_URL = "https://www.dbappsecurity.com.cn/product/cloud159.html"
HAVST_LOG_URL = "http://www.havst.com.cn/wireless/core42/476.html"
ZOL_ANHENG_URL = "https://detail.zol.com.cn/application_monitoring/anheng/"
NTA_URL = "https://www.dbappsecurity.com.cn/product/cloud156.html"
CPEP_NTA_URL = "https://www.cpep360.com/goods.php?id=10475"
RAS_URL = "https://www.dbappsecurity.com.cn/product/cloud166.html"
RAS_COM_URL = "https://www.dbappsecurity.com/product/cloud166.html"
CPEP_Q128_URL = "https://www.cpep360.com/goods.php?id=10472"
NW_H1000_URL = "https://www.nw0898.com/goods-12918.html"
ZILIAO_RAS_URL = "https://www.ziliaoku.com/res/info_d0c2d5cbe9ff400ba67794cc7280ad2d.html"
USM_URL = "https://www.dbappsecurity.com.cn/product/cloud2064.html"
USM_PDF_URL = "https://www.dbappsecurity.com.cn/uploadfile/2020/02/16/20200216173133d8ci7a.pdf"
HAVST_USM_URL = "http://www.havst.com.cn/wireless/core42/458.html"
BAIKE_USM_URL = "https://baike.baidu.com/item/%E8%BF%90%E7%BB%B4%E5%AE%A1%E8%AE%A1%E4%B8%8E%E9%A3%8E%E9%99%A9%E6%8E%A7%E5%88%B6%E7%B3%BB%E7%BB%9F/4833183"
ZOL_USM200_URL = "https://detail.zol.com.cn/application_monitoring/index1229032.shtml"
ZOL_USM800_URL = "https://detail.zol.com.cn/application_monitoring/index1229039.shtml"
ZOL_USM150_URL = "https://price.zol.com.cn/726/7263861.html"
USM_WHITE_URL = "https://www.dbappsecurity.com.cn/content/details4215_22292.html"
SLAB_URL = "https://www.youxia.org/mingyu-gongfang-shiyanshi/"
SOC_URL = "https://www.dbappsecurity.com.cn/content/details2172_10188.html"
TCLOUD_URL = "https://www.dbappsecurity.com.cn/product/cloud1292.html"
WS_BID_URL = "https://bid.10huan.com/2018/zhb/201801/25/bid_940342d071cc2a8fab3e4d48d0d57cb4.html"
LOGGER_URL = "https://www.dbappsecurity.com.cn/content/details6065_208071.html"


def pending(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "brand": BRAND, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def missing(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "brand": BRAND, "model": model,
        "disposition": "仍未找到", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def third(standard_id, model, url, field_rows, basis, source_name):
    return {
        "standard_id": standard_id, "brand": BRAND, "model": model,
        "disposition": "三方", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": field_rows, "basis": basis,
        "confidence": "低", "source_type": "三方", "source_name": source_name,
    }


def series(standard_id, model, field_rows, basis):
    return {
        "standard_id": standard_id, "brand": BRAND, "model": model,
        "disposition": "系列级参数", "new_model": model, "alias": None,
        "url": USM_PDF_URL, "pdf": PDF_NAME, "fields": field_rows, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": "安恒信息中国区",
    }


USM150_FIELDS = [
    ("硬件一体机交付规格", "产品型号", "DAS-USM150"),
    ("硬件一体机交付规格", "产品规格", "资产数：100"),
    ("硬件一体机交付规格", "产品规格", "并发连接数：100"),
    ("硬件一体机交付规格", "VPN规格", "可选10/20并发"),
]
USM800_FIELDS = [
    ("硬件一体机交付规格", "产品型号", "DAS-USM800"),
    ("硬件一体机交付规格", "产品规格", "资产数：600"),
    ("硬件一体机交付规格", "产品规格", "并发连接数：600"),
    ("硬件一体机交付规格", "VPN规格", "可选10/20/50/100并发"),
]
NTA_FIELDS = [
    ("商品属性", "机箱高度", "1U"),
    ("商品属性", "CPU", "2核4线程*1"),
    ("商品属性", "内存", "8G"),
    ("商品属性", "硬盘", "2T*1"),
    ("商品属性", "电源", "单电源（额定功率：250W）"),
    ("商品属性", "网口类型", "2电（管理口）,4电"),
    ("商品属性", "整机吞吐量", "500 Mbps"),
]
Q128_FIELDS = [
    ("商品属性", "机箱高度", "标准机架式1U设备"),
    ("商品属性", "CPU", "2核4线程"),
    ("商品属性", "内存", "16GB"),
    ("商品属性", "硬盘", "2T*1"),
    ("商品属性", "电源规格", "单电源、额定功率250W"),
    ("商品属性", "网络接口", "管理口=1个*RJ45串口、千兆电口=6个，USB口=2个"),
    ("商品属性", "并发主机数", "80"),
    ("商品属性", "并发任务数", "10个"),
]


ROWS = [
    pending("SEC-00283", "DAS-LOG-3085", LOG_URL,
            "官网日志审计页没有 DAS-LOG-3085。华维数通表有 DAS-LOG-200、DAS-LOG-500、DAS-LOG-1000，没有本型号。相近日志审计页不能确认是本型号。整条待核。"),
    pending("SEC-00284", "DAS-LOG-3900", LOG_URL,
            "官网日志审计页没有 DAS-LOG-3900。没有并进 DAS-LOG-3085。相近日志审计页不能确认是本型号。整条待核。"),
    pending("SEC-00285", "DAS-LOG-460", ZOL_ANHENG_URL,
            "官网日志审计页没有 DAS-LOG-460。中关村安恒列表写出 DAS-LOG-460，但主要功能、端口和存储与 DAS-USM200 相同，不能确认是本型号规格。整条待核。"),
    pending("SEC-00286", "DAS-LOG-480", LOG_URL,
            "官网日志审计页没有 DAS-LOG-480。没有并进 DAS-LOG-460。相近日志审计页不能确认是本型号。整条待核。"),
    pending("SEC-00287", "DAS-LOG-490", HAVST_LOG_URL,
            "官网日志审计页没有 DAS-LOG-490。华维数通表没有本型号。相近日志审计页不能确认是本型号。整条待核。"),
    pending("SEC-00288", "DAS-LOG-500", HAVST_LOG_URL,
            "官网日志审计页没有 DAS-LOG-500。华维数通系列表有 DAS-LOG-500 这一列，但写明网口可扩展至10个（4电、4光），口数是可变范围。整条待核。"),
    pending("SEC-00289", "DAS-LOG-580", LOG_URL,
            "官网日志审计页没有 DAS-LOG-580。江苏采购页有硬件规格，采购公告不能当三方规格写入。相近日志审计页不能确认是本型号。整条待核。"),
    pending("SEC-00290", "DAS-LOG-590", LOG_URL,
            "官网日志审计页没有 DAS-LOG-590。没有并进 DAS-LOG-580。相近日志审计页不能确认是本型号。整条待核。"),
    pending("SEC-00291", "DSS-Logger", LOGGER_URL,
            "官网手册标题是 DAS-Logger，不是库内 DSS-Logger。没有并进 DAS-LOG。相近日志审计页不能确认是同一个产品。整条待核。"),
    third("SEC-00292", "DAS-NTA-200", CPEP_NTA_URL, NTA_FIELDS,
          "官网入侵检测页只写 DAS-NTA，没有 DAS-NTA-200 规格表。赣江诚化工业品商城商品页正文写出 DAS-NTA-200 和硬件参数。来源标三方、低置信。页面写了 1U，只写入规格正文机箱高度，不改 rack_units。",
          "赣江诚化工业品商城"),
    pending("SEC-00293", "DAS-RAS1002t", RAS_URL,
            "官网漏洞扫描页没有 DAS-RAS1002t。相近漏扫页不能确认是本型号。整条待核。"),
    pending("SEC-00294", "DAS-RAS5000", ZILIAO_RAS_URL,
            "官网漏洞扫描页没有 DAS-RAS5000。资料库简介写的是 P5000 系列，不能确认是库内 DAS-RAS5000。整条待核。"),
    pending("SEC-00295", "DAS-RAS-H1000", NW_H1000_URL,
            "官网中国区漏洞扫描页没有 DAS-RAS-H1000。耐沃商城写出该型号，但包装清单写成防火墙*1。资料库简介是 H1000 系列，扩展插槽个数 1，与商城插槽配置无对不上。整条待核。"),
    pending("SEC-00296", "DAS-RAS-H1080", RAS_COM_URL,
            "官网漏洞扫描页列出的是 DAS-RAS-H3200，没有 DAS-RAS-H1080。资料库简介是 H1000 系列，不能确认是本型号。整条待核。"),
    pending("SEC-00297", "DAS-RAS-H1090", RAS_URL,
            "官网漏洞扫描页没有 DAS-RAS-H1090。没有并进 DAS-RAS-H1080。相近 H1000 系列页不能确认是本型号。整条待核。"),
    pending("SEC-00298", "DAS-RAS-H1900", RAS_URL,
            "官网漏洞扫描页没有 DAS-RAS-H1900。相近 H1000 系列页不能确认是本型号。整条待核。"),
    pending("SEC-00299", "DAS-RAS-H2000", RAS_URL,
            "官网漏洞扫描页没有 DAS-RAS-H2000。相近 H1000 系列页不能确认是本型号。整条待核。"),
    pending("SEC-00300", "DAS-RAS-H3000", ZILIAO_RAS_URL,
            "官网漏洞扫描页没有 DAS-RAS-H3000。资料库简介是 H3000 系列，不能确认是库内 DAS-RAS-H3000。整条待核。"),
    pending("SEC-00301", "DAS-RAS-H3080", RAS_URL,
            "官网漏洞扫描页没有 DAS-RAS-H3080。相近 H3000 系列页不能确认是本型号。整条待核。"),
    pending("SEC-00302", "DAS-RAS-H3090", RAS_URL,
            "官网漏洞扫描页没有 DAS-RAS-H3090。没有并进 DAS-RAS-H3080。相近 H3000 系列页不能确认是本型号。整条待核。"),
    third("SEC-00303", "DAS-RAS-Q128", CPEP_Q128_URL, Q128_FIELDS,
          "官网漏洞扫描页没有 DAS-RAS-Q128。赣江诚化工业品商城商品页正文写出 DAS-RAS-Q128 和硬件参数。来源标三方、低置信。页面写了 1U，只写入规格正文机箱高度，不改 rack_units。",
          "赣江诚化工业品商城"),
    missing("SEC-00304", "DAS-WS00-O", WS_BID_URL,
            "官网没有 DAS-WS00-O 规格页。采购公告只点名该型号，没有硬件规格表。经销商、卖场、百科没有该型号，也没有相近页。"),
    pending("SEC-00305", "DAS-SLAB-2020-2020", SLAB_URL,
            "游侠安全网页列出 DAS-SLAB-1030、DAS-SLAB-1060、DAS-SLAB-1090，没有 DAS-SLAB-2020-2020。相近攻防实验室页不能确认是本型号。整条待核。"),
    pending("SEC-00306", "DAS-SOC-P1080", SOC_URL,
            "官网 SOC 介绍页没有 DAS-SOC-P1080。相近安全运营页不能确认是本型号。整条待核。"),
    pending("SEC-00307", "DAS-SOC-P1580", SOC_URL,
            "官网 SOC 介绍页没有 DAS-SOC-P1580。没有并进 DAS-SOC-P1080。相近安全运营页不能确认是本型号。整条待核。"),
    pending("SEC-00308", "DAS-TCLOUD-HW-USM450", TCLOUD_URL,
            "官网天池云页没有 DAS-TCLOUD-HW-USM450。信安云页是 DAS-Tcloud-600X，不能确认是本型号。整条待核。"),
    pending("SEC-00309", "DAS-USM", USM_WHITE_URL,
            "官网堡垒机页把 DAS-USM 写成产品简称。白皮书高性能规格型号是 DAS-USM/V2.0，不能确认是库内 DAS-USM。没有并进带数字后缀的 USM 型号。整条待核。"),
    pending("SEC-00310", "DAS-USM10030", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM10030。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00311", "DAS-USM1000", HAVST_USM_URL,
            "官方交付规格表有 DAS-USM1000 列。华维数通写网口 1000M电口*4 和 1000M光口*2，百度百科写网口数量 10。两份资料同一栏对不上。整条待核。"),
    pending("SEC-00312", "DAS-USM1030", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM1030。采购公告只点名该型号。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00313", "DAS-USM1080", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM1080。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00314", "DAS-USM1200", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM1200。相近堡垒机页不能确认是本型号。整条待核。"),
    series("SEC-00315", "DAS-USM150", USM150_FIELDS,
           "官网交付规格 PDF 硬件一体机表有正好是 DAS-USM150 的列。只抄该型号列：产品型号、资产数、并发连接数、VPN规格。中关村行情页最大资产数100个，与官网资产数一致。页面没有写 U 或 RU，不改 rack_units。"),
    pending("SEC-00317", "DAS-USM1501", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM1501。没有并进 DAS-USM1500。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00318", "DAS-USM1590", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM1590。采购公告只点名该型号。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00319", "DAS-USM180", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM180。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00320", "DAS-USM190", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM190。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00321", "DAS-USM200", ZOL_USM200_URL,
            "官方交付规格表有 DAS-USM200 列。中关村写最大图型连接50个，华维数通和百度百科写最大图形连接30个。百度百科写网口数量 4，华维数通写网口 1000M电口*6个。两份资料同一栏对不上。整条待核。"),
    pending("SEC-00322", "DAS-USM230", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM230。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00323", "DAS-USM280", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM280。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00324", "DAS-USM290", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM290。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00325", "DAS-USM3000", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM3000。阿里云认证清单只点名该型号，没有硬件规格表。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00326", "DAS-USM3080", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM3080。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00327", "DAS-USM3500", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM3500。采购公告只点名该型号。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00328", "DAS-USM480", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM480。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00329", "DAS-USM500", HAVST_USM_URL,
            "官方交付规格表有 DAS-USM500 列。华维数通写电源 1+1冗余电源电源，百度百科写电源 单电源/(冗余电源可选）。两份资料同一栏对不上。整条待核。"),
    pending("SEC-00330", "DAS-USM50030", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM50030。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00331", "DAS-USM580", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM580。江苏采购页有硬件规格，采购公告不能当三方规格写入。相近堡垒机页不能确认是本型号。整条待核。"),
    series("SEC-00332", "DAS-USM800", USM800_FIELDS,
           "官网交付规格 PDF 硬件一体机表有正好是 DAS-USM800 的列。只抄该型号列：产品型号、资产数、并发连接数、VPN规格。中关村参数页最大资产数600个，与官网资产数一致。华维数通表是 DAS-USMAPP800，没有并进。中关村写了标准2U硬件，只应写入规格正文机箱高度；本条按官网列落库，官网列没有写 U，不改 rack_units。"),
    pending("SEC-00333", "DAS-USM880", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM880。没有并进 DAS-USM800。相近堡垒机页不能确认是本型号。整条待核。"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    expected = [f"SEC-{n:05d}" for n in range(283, 334) if n != 316]
    if ids != expected:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"待核": 45, "三方": 2, "系列级参数": 2, "仍未找到": 1}:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != ["SEC-00292", "SEC-00303", "SEC-00315", "SEC-00332"]:
        raise RuntimeError(writes)
    pdf = PDF_DIR / PDF_NAME
    if not pdf.is_file() or pdf.read_bytes()[:5] != b"%PDF-":
        raise RuntimeError("pdf")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b6_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47819:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47819, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    skipped = one(db, "SEC-00316")
    if skipped.model != "DAS-USM1500" or skipped.spec_product_id != 44912:
        raise RuntimeError(("skip", skipped.model, skipped.spec_product_id))
    if skipped.rack_units is None or float(skipped.rack_units) != 1:
        raise RuntimeError(("skip rack", skipped.rack_units))
    skip_before = (skipped.spec_product_id, skipped.rack_units, skipped.model, skipped.source_url)
    spec_47819 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47819).one()
    if spec_47819.field_count != 3 or spec_47819.model != "DAS-LOG-180":
        raise RuntimeError("47819")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47819).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47820
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official = row["disposition"] == "系列级参数"
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-6",
            source="官网" if official else "三方",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-22",
            channel_type="官网" if official else "三方",
            channel_note=None if official else "低置信",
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
        if official:
            item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != [47820, 47821, 47822, 47823]:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47823, true)"))
    skipped = one(db, "SEC-00316")
    if (skipped.spec_product_id, skipped.rack_units, skipped.model, skipped.source_url) != skip_before:
        raise RuntimeError("skip changed")
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
        if item.model != next(r["model"] for r in ROWS if r["standard_id"] == standard_id):
            raise RuntimeError(("model", standard_id))
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    spec_47819 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47819).one()
    if spec_47819.field_count != 3:
        raise RuntimeError("47819 after")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47823:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47823:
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
    detail, params, pending_ws, third_ws, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["汇总"],
    )
    if detail.cell(251, 2).value != "SEC-00282" or detail.cell(252, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47820
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        spec_id = None
        if written:
            summary_text = "；".join(f"{name} {value}" for _, name, value in row["fields"][:4])
            spec_id = next_id
            new_spec_ids.append(spec_id)
            next_id += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            row["confidence"], row["source_type"], row["source_name"],
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 252 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
        if row["disposition"] == "三方":
            for col, value in enumerate([
                "安全", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"],
            ], 1):
                _put(third_ws, third_row, col, value)
            third_row += 1
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 63, 1, "第六批 50 条")
    _put(summary, 64, 1, "窗口 SEC-00283 到 SEC-00333。SEC-00316 DAS-USM1500 已有规格 44912，跳过，不改规格，不改 rack_units。其余 50 条补采前都没有规格。")
    _put(summary, 65, 1, "完全匹配")
    _put(summary, 65, 2, counts["完全匹配"])
    _put(summary, 66, 1, "系列级参数")
    _put(summary, 66, 2, counts["系列级参数"])
    _put(summary, 67, 1, "三方")
    _put(summary, 67, 2, counts["三方"])
    _put(summary, 68, 1, "仍未找到")
    _put(summary, 68, 2, counts["仍未找到"])
    _put(summary, 69, 1, "待核")
    _put(summary, 69, 2, counts["待核"])
    _put(summary, 70, 1, "并入别名")
    _put(summary, 70, 2, counts["并入别名"])
    _put(summary, 71, 1, "改名")
    _put(summary, 71, 2, counts["写法偏差改名"])
    _put(summary, 72, 1, "新规格号")
    _put(summary, 72, 2, "47820-47823")
    _put(summary, 73, 1, "明细结束行")
    _put(summary, 73, 2, 301)
    if detail.cell(301, 2).value != "SEC-00333" or detail.cell(302, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00333":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if new_spec_ids != [47820, 47821, 47822, 47823]:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 301, counts, "pending_end", pending_row - 1)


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

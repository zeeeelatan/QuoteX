"""安全库第五批窗口 SEC-00233 到 SEC-00282 按规格采集标准重核。不重跑第五批原脚本。"""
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
BRAND = "安恒信息/DAS-SECURITY"
NET_GUARD = {44720: 11, 44721: 11}

APT_URL = "https://www.dbappsecurity.com.cn/product/cloud149.html"
HAVST_APT_URL = "http://www.havst.com.cn/wireless/core42/477.html"
CPT_URL = "https://www.dbappsecurity.com.cn/product/cloud165.html"
CPT_NEAR_URL = "http://kxyq.kjt.hunan.gov.cn/public/instrument!detail.do?orinId=03019b53-7c1c-4bef-bab4-4de5805d9541"
DBAUDITOR_URL = "https://www.dbappsecurity.com.cn/content/details6065_207202.html"
DBAUDITOR_PAGE = "https://www.dbappsecurity.com.cn/product/cloud154.html"
HAVST_DB_URL = "http://www.havst.com.cn/wireless/weibo/457.html"
DB_CERT_URL = "https://www.dengbaoceping.net.cn/dengbaoshebei/p/%E6%98%8E%E5%BE%A1%E6%95%B0%E6%8D%AE%E5%BA%93%E5%AE%A1%E8%AE%A1%E4%B8%8E%E9%A3%8E%E9%99%A9%E6%8E%A7%E5%88%B6%E7%B3%BB%E7%BB%9F-26YS00513A.html"
DDOS_URL = "https://www.dbappsecurity.com.cn/content/details6068_122905.html"
DDOS_NEAR_URL = "https://www.sohu.com/a/145181711_465914"
DDOS_DEALER_URL = "http://www.echance.cn/product/daili/Anheng/"
DJBH_URL = "https://www.dbappsecurity.com.cn/product/cloud165.html"
DJBH_USM_URL = "https://www.dbappsecurity.com.cn/product/cloud2064.html"
DPI_URL = "https://www.dbappsecurity.com.cn/product/cloud152.html"
DPI_BID_URL = "https://www.stylechina.com/10/Info_373005_3005_0.html"
EDR_URL = "https://www.dbappsecurity.com.cn/product/cloud158.html"
EDR_DOC_URL = "https://www.dbappsecurity.com.cn/content/details6065_122513.html"
NAC_URL = "https://www.dbappsecurity.com.cn/product/cloud5103.html"
NAC_NEAR_URL = "https://www.hnbote.net/list-3783-0-0-0-0-0-0-0-0-0.html"
IPS_URL = "https://www.dbappsecurity.com.cn/content/details6068_122920.html"
IPS_NEAR_URL = "http://www.itbuy365.com/index.php?product-4013.html="
LOG_URL = "https://www.dbappsecurity.com.cn/product/cloud159.html"
LOG_A1000_URL = "https://www.dbappsecurity.com.cn/content/details6065_122553.html"
HAVST_LOG_URL = "http://www.havst.com.cn/wireless/core42/476.html"
ZOL_LOG200_URL = "https://detail.zol.com.cn/application_monitoring/index1229027.shtml"
ZOL_LOG200_PARAM = "https://detail.zol.com.cn/1229/1229027/param.shtml"
ZOL_ANHENG_URL = "https://detail.zol.com.cn/application_monitoring/anheng/"
ZOL_LOG100_URL = "https://detail.zol.com.cn/application_monitoring/index1227490.shtml"
CPEP_LOG180_URL = "https://www.cpep360.com/goods.php?id=10473"
ITBUY_LOG180_URL = "http://www.itbuy365.com/?product-4017.html="
ITBUY_LOG120_URL = "http://www.itbuy365.com/?product-4010.html="
ITBUY_BRAND_URL = "http://www.itbuy365.com/?brand-107.html="
SUNING_LOG1700_URL = "https://product.suning.com/0000000000/10579635601.html"
SQJF_LOG1800_URL = "http://sqjfkj.com/goods/show-67690.html"
JIANGSU_LOG1800_URL = "http://www.ccgp-jiangsu.gov.cn/jiangsu/sjghxy/aqsjsb/5b/5b3138d2c1be41ce9dcf62479741feec.html"
GD_LOG1000_URL = "http://gpcgd.gd.gov.cn/bsfw/cgxx/zbjjgs/content/post_3817397.html"
PCONLINE_LOG200 = "https://ks.pconline.com.cn/?q=DAS-LOG-200"
JD_LOG200 = "https://search.jd.com/Search?keyword=DAS-LOG-200"

LOG180_ATTR = (
    "标准1U硬件；CPU：4核4线程/2.0GHZ 2MB，内存：8G ，硬盘：2T*1 ， 电源：单电源， "
    "网口：6个千兆工作管理口(1管理口+1HA口+4审计口) ,1个console口授权资产数 20 个,;"
    "每秒事务处理数 200 个（条）"
)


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


ROWS = [
    pending("SEC-00233", "DAS-APT-5080", HAVST_APT_URL,
            "官网 APT 页没有 DAS-APT-5080。华维数通系列表列出 DAS-APT-500、DAS-APT-1000、DAS-APT-3000，没有本型号。相近 APT 页不能确认是同一个产品。整条待核。"),
    pending("SEC-00234", "DAS-APT-680", APT_URL,
            "官网 APT 页没有 DAS-APT-680。没有并进 DAS-APT-5080。华维数通 APT 系列表没有本型号。整条待核。"),
    pending("SEC-00235", "DAS-APT-830", HAVST_APT_URL,
            "官网 APT 页没有 DAS-APT-830。没有并进 DAS-APT-680。相近 APT 页不能确认是同一个产品。整条待核。"),
    pending("SEC-00236", "DAS-CPT-1080", CPT_NEAR_URL,
            "官网等保工具箱页没有 DAS-CPT-1080。湖南仪器页规格型号是 DAS-CPT-2800，是相近 CPT 型号，不能确认是本型号。整条待核。"),
    pending("SEC-00237", "DAS-CPT-1580", CPT_URL,
            "官网等保工具箱页没有 DAS-CPT-1580。没有并进 DAS-CPT-1080。相近页是 DAS-CPT-2800。整条待核。"),
    pending("SEC-00238", "DAS-CPT-2080", CPT_NEAR_URL,
            "官网等保工具箱页没有 DAS-CPT-2080。没有并进 DAS-CPT-1580。相近页是 DAS-CPT-2800。整条待核。"),
    pending("SEC-00239", "DAS-CPT-2580", CPT_URL,
            "官网等保工具箱页没有 DAS-CPT-2580。没有并进 DAS-CPT-2080。相近页是 DAS-CPT-2800。整条待核。"),
    pending("SEC-00240", "DAS-CPT-580", CPT_NEAR_URL,
            "官网等保工具箱页没有 DAS-CPT-580。相近页是 DAS-CPT-2800，不能确认是同一个产品。整条待核。"),
    pending("SEC-00241", "DAS-DBAuditor", DBAUDITOR_URL,
            "官网手册标题带 DAS-DBAuditor/V4.0，正文简称 DAS-DBAuditor，没有硬件规格表。华维数通数据库审计表列出 DAS-A500、DAS-A1000、DAS-A3000，没有 DAS-DBAuditor。没有并进 DBAuditor-A1000。整条待核。"),
    pending("SEC-00242", "DBAuditor-A1000", DB_CERT_URL,
            "官网数据库审计页没有 DBAuditor-A1000。等保目录页型号是 DAS-DBAuditor-A1000-ZU/V4.0，华维数通表是 DAS-A1000，都不能确认是库内 DBAuditor-A1000。没有并进 DAS-DBAuditor。整条待核。"),
    pending("SEC-00243", "DAS-DDOS-10090", DDOS_NEAR_URL,
            "官网 DDoS 知识页没有 DAS-DDOS-10090。搜狐转载页列出 DAS-DDOS-1700、DAS-DDOS-2700、DAS-DDOS-4700，是相近 DDoS 型号。意畅科技页只有明御抗DDOS网关系列介绍。整条待核。"),
    pending("SEC-00244", "DAS-DDOS-1080", DDOS_URL,
            "官网 DDoS 知识页没有 DAS-DDOS-1080。没有并进 DAS-DDOS-10090。相近页列出其他 DAS-DDOS 型号。整条待核。"),
    pending("SEC-00245", "DAS-DDOS-1090", DDOS_NEAR_URL,
            "官网没有 DAS-DDOS-1090。没有并进 DAS-DDOS-1080。相近页列出其他 DAS-DDOS 型号。整条待核。"),
    pending("SEC-00246", "DAS-DDOS-2080", DDOS_DEALER_URL,
            "官网没有 DAS-DDOS-2080。没有并进 DAS-DDOS-1090。相近页列出其他 DAS-DDOS 型号。整条待核。"),
    pending("SEC-00247", "DAS-DDOS-2090", DDOS_NEAR_URL,
            "官网没有 DAS-DDOS-2090。没有并进 DAS-DDOS-2080。相近页列出其他 DAS-DDOS 型号。整条待核。"),
    pending("SEC-00248", "DAS-DDOS-4090", DDOS_URL,
            "官网没有 DAS-DDOS-4090。没有并进 DAS-DDOS-2090。相近页列出其他 DAS-DDOS 型号。整条待核。"),
    pending("SEC-00249", "DAS-DDOS-590", DDOS_NEAR_URL,
            "官网没有 DAS-DDOS-590。相近页列出 DAS-DDOS-1700、DAS-DDOS-2700、DAS-DDOS-4700。整条待核。"),
    missing("SEC-00250", "DAS-DJBH-3080", DJBH_URL,
            "官网等保工具箱页和堡垒机页分别写明鉴工具箱、DAS-USM，没有 DAS-DJBH-3080。中关村安恒列表没有该型号。太平洋和京东没有打开到该型号页。没有相近 DAS-DJBH 页。"),
    missing("SEC-00251", "DAS-DJBH-3090", DJBH_USM_URL,
            "官网没有 DAS-DJBH-3090。没有并进 DAS-DJBH-3080。中关村、太平洋没有该型号。没有相近 DAS-DJBH 页。"),
    missing("SEC-00252", "DAS-DJBH-5080", DJBH_URL,
            "官网没有 DAS-DJBH-5080。中关村、太平洋没有该型号。没有相近 DAS-DJBH 页。"),
    pending("SEC-00253", "DAS-DPI-1080", DPI_URL,
            "官网全流量页写明御全流量深度威胁检测平台（DAS-DPI），没有 DAS-DPI-1080。相近系列页不能确认是本型号。整条待核。"),
    pending("SEC-00254", "DAS-DPI-1090", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-1090。没有并进 DAS-DPI-1080。整条待核。"),
    pending("SEC-00255", "DAS-DPI-1500", DPI_BID_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-1500。采购公告点名 DAS-DPI-1500，没有硬件规格表，采购页不能当三方规格写入。整条待核。"),
    pending("SEC-00256", "DAS-DPI-3000", DPI_BID_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-3000。采购公告点名 DAS-DPI-3000，没有硬件规格表。整条待核。"),
    pending("SEC-00257", "DAS-DPI-3090", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-3090。没有并进 DAS-DPI-3000。整条待核。"),
    pending("SEC-00258", "DAS-DPI-500", DPI_BID_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-500。采购公告点名 DAS-DPI-500，没有硬件规格表。整条待核。"),
    pending("SEC-00259", "DAS-DPI-5080", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-5080。没有并进 DAS-DPI-500。整条待核。"),
    pending("SEC-00260", "DAS-DPI-5090", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-5090。没有并进 DAS-DPI-5080。整条待核。"),
    pending("SEC-00261", "DAS-DPI-580", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-580。没有并进 DAS-DPI-500。整条待核。"),
    pending("SEC-00262", "DAS-DPI-590", DPI_URL,
            "官网 DAS-DPI 页没有 DAS-DPI-590。没有并进 DAS-DPI-580。整条待核。"),
    pending("SEC-00263", "DAS-EDR", EDR_URL,
            "官网终端安全页写明御终端安全及防病毒系统（EDR），没有库内整串 DAS-EDR，也没有硬件规格表。相近 EDR 页不能确认是同一个产品。整条待核。"),
    pending("SEC-00264", "DAS-EDR-NAC-200", NAC_NEAR_URL,
            "官网终端准入页写明御终端准入控制系统，没有 DAS-EDR-NAC-200。海南柏特列表有 DAS-EDR-NAC-500，是相近准入型号。整条待核。"),
    pending("SEC-00265", "EDR-EE-2000", ITBUY_BRAND_URL,
            "官网 EDR 页没有 EDR-EE-2000。铭冠网安品牌列表有明御终端安全及防病毒系统(EDR)EDR-EE-2000，没有硬件规格表。没有并进 DAS-EDR。整条待核。"),
    pending("SEC-00266", "DAS-IPS510", IPS_NEAR_URL,
            "官网 IPS 知识页没有 DAS-IPS510。铭冠网安页是 DAS-IPS-G500-FU，是相近 IPS 型号，不能确认是本型号。整条待核。"),
    pending("SEC-00267", "DAS-LOG-1000", HAVST_LOG_URL,
            "官网日志审计页和 DAS-LOG-A1000-ZU 白皮书没有 DAS-LOG-1000。华维数通系列表有 DAS-LOG-1000，写 4个工作管理口，并写网口可扩展至10个。广东采购页写管理和业务口：6个千兆电口，4个千兆光口。同一栏口数对不上，且可扩展口数是范围。整条待核。"),
    pending("SEC-00268", "DAS-LOG-1080", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1080。没有并进 DAS-LOG-1000。相近日志审计页不能确认是本型号。整条待核。"),
    pending("SEC-00269", "DAS-LOG-120", ITBUY_LOG120_URL,
            "官网日志审计页没有 DAS-LOG-120。铭冠网安页标题和正文有 DAS-LOG-120，没有硬件规格表。中关村相近页是 DAS-LOG-100。整条待核。"),
    pending("SEC-00270", "DAS-LOG-1200-C", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1200-C。采购页出现的是 DAS-LOG-1200，不能确认是带 -C 的同一型号。整条待核。"),
    pending("SEC-00271", "DAS-LOG-1500", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1500。检索到的是 DAS-LOG-A1500-HU，不能确认是本型号。整条待核。"),
    pending("SEC-00272", "DAS-LOG-1700", SUNING_LOG1700_URL,
            "官网日志审计页没有 DAS-LOG-1700。苏宁页标题有 DAS-LOG-1700，正文一处写单个磁盘可扩展至4T(仅有2个盘位)，另一处写单个磁盘最大可扩展至2T(仅有2个盘位)；口数一处写1管理口 1AH口 4审计口，一处写2*GE电口(板载) 4*GE电口（扩展槽），一处写4个工作口，2个管理口；并写网口可扩展至10个。同一页同一栏对不上，口数又是可变范围。整条待核。"),
    pending("SEC-00273", "DAS-LOG-1730", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1730。没有并进 DAS-LOG-1700。相近日志审计页不能确认是本型号。整条待核。"),
    third(
        "SEC-00274", "DAS-LOG-180", CPEP_LOG180_URL,
        [
            ("商品页", "型号", "DAS-LOG-180"),
            ("商品属性", "商品属性", LOG180_ATTR),
            ("商品属性", "机箱高度", "标准1U硬件"),
        ],
        "官网日志审计页没有 DAS-LOG-180。赣江诚化工业品商城页标题和商品属性都有 DAS-LOG-180，按三方写入。铭冠网安页也有该型号，没有硬件规格可对栏。惠天商城页返回 502，检索摘要不当结论。中关村标题带厂商品牌前缀的规则已按采集标准废止，本条没有采用中关村页。",
        "赣江诚化工业品商城",
    ),
    pending("SEC-00275", "DAS-LOG-1800", SQJF_LOG1800_URL,
            "官网日志审计页没有 DAS-LOG-1800。继丰科技页有型号 DAS-LOG-1800，没有硬件规格表。江苏采购页有规格，采购页不能当三方规格写入。整条待核。"),
    pending("SEC-00276", "DAS-LOG-190", ZOL_ANHENG_URL,
            "官网日志审计页没有 DAS-LOG-190。没有并进 DAS-LOG-180。采购合同点名 DAS-LOG-190，没有硬件规格表。中关村相近页是 DAS-LOG-100、DAS-LOG-200。整条待核。"),
    pending("SEC-00277", "DAS-LOG-1900", LOG_URL,
            "官网日志审计页没有 DAS-LOG-1900。没有并进 DAS-LOG-1800。采购反拍点名该型号，没有硬件规格表。整条待核。"),
    pending("SEC-00278", "DAS-LOG-200", ZOL_LOG200_URL,
            "官网日志审计页没有 DAS-LOG-200。中关村标题是安恒DAS-LOG-200，正文有该型号，端口写网口类别：1管理口+1AH口+4审计口，网口类型：1000M电口*4。华维数通表 DAS-LOG-200 写 4个工作口，2个管理口。同一栏口数对不上。太平洋搜索命中的是 DATALOGIC 扫描器。京东搜索跳到登录页。整条待核。"),
    pending("SEC-00279", "DAS-LOG-2700", LOG_URL,
            "官网日志审计页没有 DAS-LOG-2700。没有并进 DAS-LOG-1900。相近日志审计页不能确认是本型号。整条待核。"),
    pending("SEC-00280", "DAS-LOG-280", ZOL_ANHENG_URL,
            "官网日志审计页没有 DAS-LOG-280。没有并进 DAS-LOG-200。中关村相近页是 DAS-LOG-200、DAS-LOG-460。整条待核。"),
    pending("SEC-00281", "DAS-LOG-290", HAVST_LOG_URL,
            "官网日志审计页没有 DAS-LOG-290。没有并进 DAS-LOG-280。华维数通表有 DAS-LOG-200、DAS-LOG-500、DAS-LOG-1000，没有本型号。整条待核。"),
    pending("SEC-00282", "DAS-LOG-3080", LOG_URL,
            "官网日志审计页没有 DAS-LOG-3080。相近日志审计页不能确认是本型号。整条待核。"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    expected = [f"SEC-{n:05d}" for n in range(233, 283)]
    if ids != expected:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"待核": 46, "仍未找到": 3, "三方": 1}:
        raise RuntimeError(counts)
    writes = [row for row in ROWS if row["fields"]]
    if [row["standard_id"] for row in writes] != ["SEC-00274"]:
        raise RuntimeError(writes)
    if writes[0]["url"] != CPEP_LOG180_URL:
        raise RuntimeError(writes[0]["url"])


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_recheck_b5_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47818).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47819
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-5-重核",
            source="三方",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-22",
            channel_type="三方",
            channel_note="低置信",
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
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != [47819]:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47819, true)"))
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47819:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47819:
        raise RuntimeError("sequence after")
    written = one(db, "SEC-00274")
    if written.spec_product_id != 47819 or written.rack_units is None or float(written.rack_units) != 1:
        raise RuntimeError("log180 write")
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
    if detail.cell(201, 2).value != "SEC-00232" or detail.cell(202, 2).value != "SEC-00233":
        raise RuntimeError("detail start")
    if detail.cell(251, 2).value != "SEC-00282" or detail.cell(252, 2).value:
        raise RuntimeError("detail tail before")
    if pending_ws.cell(147, 2).value != "SEC-00232" or pending_ws.cell(148, 2).value != "SEC-00233":
        raise RuntimeError("pending start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    if pending_ws.max_row > 147:
        pending_ws.delete_rows(148, pending_ws.max_row - 147)
    pending_row = 148
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47819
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
            _put(detail, 202 + offset, col, value)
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
    _put(summary, 51, 1, "第五批 50 条")
    _put(summary, 52, 1, "窗口 SEC-00233 到 SEC-00282。按规格采集标准重核。这 50 条重核前都没有规格，没有跳过行。")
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
    _put(summary, 60, 2, "47819")
    _put(summary, 61, 1, "明细结束行")
    _put(summary, 61, 2, 251)
    if detail.cell(251, 2).value != "SEC-00282" or detail.cell(252, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00282":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if new_spec_ids != [47819]:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 251, counts, "pending_end", pending_row - 1)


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

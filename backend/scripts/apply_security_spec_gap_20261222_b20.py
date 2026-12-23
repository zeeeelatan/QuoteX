"""安全库第二十批 50 条补采。窗口 SEC-01002 到 SEC-01051。"""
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
NET_GUARD = {44720: 11, 44721: 11}
WANTED = [f"SEC-{n:05d}" for n in range(1002, 1052)]
WRITE_IDS: list[str] = []
NEW_SPEC_IDS: list[int] = []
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


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def not_found(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "仍未找到", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


JH = "建恒信安/JHSEC"
JM = "江民科技/JIANGMIN"
KY = "江南科友/UNION"
JP = "捷普/Jump"
JC = "金晟科技/JCKJ"

ROWS_DATA = [
    ("pending", "SEC-01002", JH, "JH-RAS-BA-TG1000",
     "https://web.archive.org/web/20190824180129/http://jhsec.com/home/chanpin/cpxx.html?id=21",
     "官网存档业务安全扫描系统页写出 JH-RAS-BA，没有写出 JH-RAS-BA-TG1000。没有并进 JH-RAS 或 JH-RAS-DB。"),
    ("pending", "SEC-01003", JH, "JH-RAS-BA-TG3000",
     "https://web.archive.org/web/20190824180129/http://jhsec.com/home/chanpin/cpxx.html?id=21",
     "官网存档业务安全扫描系统页写出 JH-RAS-BA，没有写出 JH-RAS-BA-TG3000。没有并进 JH-RAS-BA-TG1000 或 JH-RAS-BA-TG5000。"),
    ("pending", "SEC-01004", JH, "JH-RAS-BA-TG5000",
     "https://web.archive.org/web/20190824180129/http://jhsec.com/home/chanpin/cpxx.html?id=21",
     "官网存档业务安全扫描系统页写出 JH-RAS-BA，没有写出 JH-RAS-BA-TG5000。没有并进其他 JH-RAS-BA 型号。"),
    ("pending", "SEC-01005", JH, "JH-RAS-DB-TG1000",
     "https://jhsec.com/products?id=69",
     "官网数据库漏洞扫描系统页写出 JH-RAS-DB，没有写出 JH-RAS-DB-TG1000。没有并进 JH-RAS 或 JH-RAS-BA。"),
    ("pending", "SEC-01006", JH, "JH-RAS-DB-TG3000",
     "https://jhsec.com/products?id=69",
     "官网数据库漏洞扫描系统页写出 JH-RAS-DB，没有写出 JH-RAS-DB-TG3000。没有并进 JH-RAS-DB-TG1000 或 JH-RAS-DB-TG5000。"),
    ("pending", "SEC-01007", JH, "JH-RAS-DB-TG5000",
     "https://jhsec.com/products?id=69",
     "官网数据库漏洞扫描系统页写出 JH-RAS-DB，没有写出 JH-RAS-DB-TG5000。没有并进其他 JH-RAS-DB 型号。"),
    ("pending", "SEC-01008", JH, "JH-RAS-TG1000",
     "https://jhsec.com/products?id=67",
     "官网漏洞扫描系统页写出 JH-RAS，没有写出 JH-RAS-TG1000。没有并进 JH-RAS-BA 或 JH-RAS-DB。"),
    ("pending", "SEC-01009", JH, "JH-RAS-TG3000",
     "https://jhsec.com/products?id=67",
     "官网漏洞扫描系统页写出 JH-RAS，没有写出 JH-RAS-TG3000。没有并进 JH-RAS-TG3000S。"),
    ("pending", "SEC-01010", JH, "JH-RAS-TG3000S",
     "https://jhsec.com/products?id=67",
     "官网漏洞扫描系统页写出 JH-RAS，没有写出 JH-RAS-TG3000S。带 S 后缀，没有并进 JH-RAS-TG3000。"),
    ("pending", "SEC-01011", JH, "JH-RAS-TG5000",
     "https://jhsec.com/products?id=67",
     "官网漏洞扫描系统页写出 JH-RAS，没有写出 JH-RAS-TG5000。没有并进其他 JH-RAS 型号。"),
    ("pending", "SEC-01012", JH, "JH-SEA-SGS",
     "https://jhsec.com/products?id=61",
     "官网数据库安全审计系统页写出 JH-SEA，没有写出 JH-SEA-SGS。没有并进 JH-SEA-TG 型号。采购成交页只写出报价，不能当三方规格写入。"),
    ("pending", "SEC-01013", JH, "JH-SEA-TG1000",
     "https://jhsec.com/products?id=61",
     "官网数据库安全审计系统页写出 JH-SEA，没有写出 JH-SEA-TG1000。没有并进 JH-SEA-SGS。"),
    ("pending", "SEC-01014", JH, "JH-SEA-TG3000",
     "https://jhsec.com/products?id=61",
     "官网数据库安全审计系统页写出 JH-SEA，没有写出 JH-SEA-TG3000。没有并进 JH-SEA-TG3000S。"),
    ("pending", "SEC-01015", JH, "JH-SEA-TG3000S",
     "https://jhsec.com/products?id=61",
     "官网数据库安全审计系统页写出 JH-SEA，没有写出 JH-SEA-TG3000S。带 S 后缀，没有并进 JH-SEA-TG3000。"),
    ("pending", "SEC-01016", JH, "JH-SEA-TG5000",
     "https://jhsec.com/products?id=61",
     "官网数据库安全审计系统页写出 JH-SEA，没有写出 JH-SEA-TG5000。没有并进其他 JH-SEA 型号。"),
    ("pending", "SEC-01017", JH, "JH-UIM-TG1000",
     "https://jhsec.com/products?id=3",
     "官网应用访问管理系统页写出 JH-UIM，没有写出 JH-UIM-TG1000。没有并进 JH-VDA。"),
    ("pending", "SEC-01018", JH, "JH-UIM-TG3000",
     "https://jhsec.com/products?id=3",
     "官网应用访问管理系统页写出 JH-UIM，没有写出 JH-UIM-TG3000。没有并进 JH-UIM-TG1000 或 JH-UIM-TG5000。"),
    ("pending", "SEC-01019", JH, "JH-UIM-TG5000",
     "https://jhsec.com/products?id=3",
     "官网应用访问管理系统页写出 JH-UIM，没有写出 JH-UIM-TG5000。没有并进其他 JH-UIM 型号。"),
    ("pending", "SEC-01020", JH, "JH-VDA-TG1000",
     "https://web.archive.org/web/20191021195028/http://jhsec.com/home/chanpin/cpxx.html?id=9",
     "官网存档可视化行为分析系统页写出 JH-VDA，没有写出 JH-VDA-TG1000。没有并进 JH-UIM。"),
    ("pending", "SEC-01021", JH, "JH-VDA-TG3000",
     "https://web.archive.org/web/20191021195028/http://jhsec.com/home/chanpin/cpxx.html?id=9",
     "官网存档可视化行为分析系统页写出 JH-VDA，没有写出 JH-VDA-TG3000。没有并进 JH-VDA-TG1000 或 JH-VDA-TG5000。"),
    ("pending", "SEC-01022", JH, "JH-VDA-TG5000",
     "https://web.archive.org/web/20191021195028/http://jhsec.com/home/chanpin/cpxx.html?id=9",
     "官网存档可视化行为分析系统页写出 JH-VDA，没有写出 JH-VDA-TG5000。没有并进其他 JH-VDA 型号。"),
    ("pending", "SEC-01023", JM, "KVG15-G2000",
     "https://www.jiangmin.com/antivirusGateway/",
     "官网防病毒网关页写出江民防病毒网关，没有写出 KVG15-G2000。没有并进 KVG15-G500 或 KVG15-G8000。经销商页写出 KVG15-6000，不能确认是同一型号。"),
    ("pending", "SEC-01024", JM, "KVG15-G500",
     "https://www.jiangmin.com/antivirusGateway/",
     "官网防病毒网关页写出江民防病毒网关，没有写出 KVG15-G500。没有并进 KVG15-G2000 或 KVG15-G8000。"),
    ("pending", "SEC-01025", JM, "KVG15-G8000",
     "https://www.jiangmin.com/antivirusGateway/",
     "官网防病毒网关页写出江民防病毒网关，没有写出 KVG15-G8000。没有并进 KVG15-G500 或 KVG15-G2000。"),
    ("pending", "SEC-01026", JM, "NAC-G1000",
     "https://www.jiangmin.com/networkAccessControl/",
     "官网网络准入控制系统页没有写出 NAC-G1000。没有并进 NAC-G300。"),
    ("pending", "SEC-01027", JM, "NAC-G300",
     "https://www.jiangmin.com/networkAccessControl/",
     "官网网络准入控制系统页没有写出 NAC-G300。没有并进 NAC-G1000。"),
    ("pending", "SEC-01028", KY, "HAC1000-P",
     "https://www.keyou.cn/Products/info.aspx?itemid=157&lcid=8",
     "官网产品页和百科 HAC 页没有写出 HAC1000-P。相近 HAC 页不能确认是同一型号，没有抄 HAC1000E 或 HAC1000A 规格。xtjc 相近页浏览器打开为 502 空页。"),
    ("pending", "SEC-01029", KY, "SJJ1214",
     "https://www.keyou.cn/Products/list.aspx?lcid=8",
     "官网产品列表没有写出 SJJ1214。文档分享和采购页点名该型号，不能当三方规格写入。没有并进其他 SJJ 型号。"),
    ("pending", "SEC-01030", KY, "SJJ1310",
     "https://tass.com.cn/portal/article/index/cid/15/id/275.html",
     "打开后的金融数据密码机页厂商是北京江南天安，正文写出 SJJ1310，但不能确认是江南科友同一产品。没有抄江南天安规格，也没有并进其他 SJJ 型号。"),
    ("pending", "SEC-01031", KY, "SJJ1401",
     "https://www.keyou.cn/Products/info.aspx?itemid=71&lcid=8",
     "官网签名验签服务器页写出 SRJ1401，没有写出 SJJ1401。卖场页点名 SJJ1401 但只有价格和服务，没有硬件规格。没有并进 SRJ1401。"),
    ("pending", "SEC-01032", KY, "SJJ1748",
     "https://www.keyou.cn/Products/info.aspx?itemid=71&lcid=8",
     "官网金融数据密码机页写出代表型号 SJJ1748，没有硬件规格表。卖场页点名该型号但只有价格和服务。没有并进 SJJ1748-G 或其他 SJJ 型号。"),
    ("pending", "SEC-01033", KY, "SJJ1802",
     "https://www.keyou.cn/Products/info.aspx?itemid=71&lcid=8",
     "官网签名验签服务器页写出 SRJ1802，没有写出 SJJ1802。认证目录里的 SJJ1802 厂商是杭州信雅达。没有并进 SRJ1802。"),
    ("pending", "SEC-01034", KY, "SJJ1817",
     "https://www.keyou.cn/Products/info.aspx?itemid=70&lcid=8",
     "官网服务器密码机页写出代表型号 SJJ1817，没有硬件规格表。没有并进 SJJ1817-G 或其他 SJJ 型号。"),
    ("pending", "SEC-01035", KY, "SJJ19135",
     "https://www.iotku.com/Product/589547251131482112.html",
     "聚合页写出代表型号 SJJ1748、SJJ19135，没有硬件规格，且该页不是经销商、卖场或百科。没有并进 SJJ1748。"),
    ("not_found", "SEC-01036", KY, "SJJ1916",
     "https://www.keyou.cn/Products/list.aspx?lcid=8",
     "官网产品列表和已打开的官网产品页没有写出 SJJ1916。检索没有找到写出该型号整串的官网页、相近产品页或经销商、卖场、百科规格页。"),
    ("pending", "SEC-01037", KY, "SJJ1938",
     "https://www.iotku.com/Product/589546607737831424.html",
     "聚合页写出代表型号 SRJ1938，没有写出 SJJ1938，也没有硬件规格。不能确认是同一型号，没有并进 SRJ1938。"),
    ("pending", "SEC-01038", KY, "SJY42",
     "http://www.wokexx.com/pro/20220316-12.html",
     "打开后的页面标题点名 SJY42，厂商是无锡航天江南数据系统科技有限公司，规格表产品型号是税控服务器。不能确认是江南科友同一产品，没有抄税控服务器规格。"),
    ("pending", "SEC-01039", JP, "JGKG/V2.0",
     "https://www.jump.net.cn/",
     "官网首页和安全运维管理系统页没有写出 JGKG/V2.0。带斜杠检索后，又查了 JGKG、JGK/V2.0、JGKG V2.0、JGK，站内搜索均为共0条。认证目录写出 JGK/V2.0，不是库内整串，也不能当三方规格写入。"),
    ("not_found", "SEC-01040", JC, "GS-BDA-D",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-BDA-D",
     "官网首页、下载页和存档首页没有写出 GS-BDA-D。站内搜索共有 0 记录。没有并进 GS-BDA-S 或 GS-BDA-T。"),
    ("not_found", "SEC-01041", JC, "GS-BDA-S",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-BDA-S",
     "官网首页、下载页和存档首页没有写出 GS-BDA-S。站内搜索共有 0 记录。没有并进 GS-BDA-D 或 GS-BDA-T。"),
    ("not_found", "SEC-01042", JC, "GS-BDA-T",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-BDA-T",
     "官网首页、下载页和存档首页没有写出 GS-BDA-T。站内搜索共有 0 记录。没有并进 GS-BDA-D 或 GS-BDA-S。"),
    ("not_found", "SEC-01043", JC, "GS-RG-",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-RG-",
     "库内原型号是 GS-RG-。官网站内搜索共有 0 记录。没有改成 GS-RG-100 或其他带数字的型号，也没有抄其他 GS-RG 规格。"),
    ("not_found", "SEC-01044", JC, "GS-RG-100",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-RG-100",
     "官网首页、下载页和存档首页没有写出 GS-RG-100。站内搜索共有 0 记录。没有并进 GS-RG- 或其他 GS-RG 型号。"),
    ("not_found", "SEC-01045", JC, "GS-RG-1500",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-RG-1500",
     "官网首页、下载页和存档首页没有写出 GS-RG-1500。站内搜索共有 0 记录。没有并进其他 GS-RG 型号。"),
    ("not_found", "SEC-01046", JC, "GS-RG-3K",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-RG-3K",
     "官网首页、下载页和存档首页没有写出 GS-RG-3K。站内搜索共有 0 记录。没有并进 GS-RG-8K。"),
    ("not_found", "SEC-01047", JC, "GS-RG-800",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-RG-800",
     "官网首页、下载页和存档首页没有写出 GS-RG-800。站内搜索共有 0 记录。没有并进其他 GS-RG 型号。"),
    ("not_found", "SEC-01048", JC, "GS-RG-8K",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-RG-8K",
     "官网首页、下载页和存档首页没有写出 GS-RG-8K。站内搜索共有 0 记录。没有并进 GS-RG-3K。"),
    ("not_found", "SEC-01049", JC, "GS-VPN-15K",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-VPN-15K",
     "官网首页、下载页和存档首页没有写出 GS-VPN-15K。站内搜索共有 0 记录。没有并进 GS-VPN-8K 或 GS-VPN-40K。鼎成 GS 系列是另一厂商。"),
    ("not_found", "SEC-01050", JC, "GS-VPN-40K",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-VPN-40K",
     "官网首页、下载页和存档首页没有写出 GS-VPN-40K。站内搜索共有 0 记录。没有并进 GS-VPN-8K 或 GS-VPN-15K。"),
    ("not_found", "SEC-01051", JC, "GS-VPN-8K",
     "http://www.goldsunning.com/Search.aspx?keyword=GS-VPN-8K",
     "官网首页、下载页和存档首页没有写出 GS-VPN-8K。站内搜索共有 0 记录。没有并进 GS-VPN-15K 或 GS-VPN-40K。"),
]


ROWS = []
for kind, standard_id, brand, model, url, basis in ROWS_DATA:
    if kind == "pending":
        ROWS.append(pending(standard_id, brand, model, url, basis))
    elif kind == "not_found":
        ROWS.append(not_found(standard_id, brand, model, url, basis))
    else:
        raise RuntimeError(kind)


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    if ids != WANTED:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    expected = {"待核": 37, "仍未找到": 13}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "JH-RAS-BA-TG1000" or ROWS[-1]["model"] != "GS-VPN-8K":
        raise RuntimeError("models")
    ras = next(row for row in ROWS if row["standard_id"] == "SEC-01009")
    rass = next(row for row in ROWS if row["standard_id"] == "SEC-01010")
    if ras["model"] == rass["model"]:
        raise RuntimeError("TG3000 merged")
    sea = next(row for row in ROWS if row["standard_id"] == "SEC-01012")
    if sea["model"] != "JH-SEA-SGS":
        raise RuntimeError("SGS")
    gs = next(row for row in ROWS if row["standard_id"] == "SEC-01043")
    if gs["model"] != "GS-RG-" or gs["new_model"] != "GS-RG-":
        raise RuntimeError("GS-RG- renamed")
    jump = next(row for row in ROWS if row["standard_id"] == "SEC-01039")
    if jump["model"] != "JGKG/V2.0":
        raise RuntimeError("slash model")
    for row in ROWS:
        if row["fields"]:
            raise RuntimeError(("unexpected fields", row["standard_id"]))
        if row["new_model"] != row["model"] or row["alias"]:
            raise RuntimeError(("rename", row["standard_id"]))


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b20_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47976:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47976, True):
        raise RuntimeError("sequence")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(missing)
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for standard_id, spec_id in GF6000.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id:
            raise RuntimeError((standard_id, item.spec_product_id, spec_id))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47976).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01001")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    db.flush()
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47976, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["new_model"]:
            raise RuntimeError(("model", row["standard_id"], item.model, row["new_model"]))
        if item.manufacturer != row["brand"]:
            raise RuntimeError(("brand", row["standard_id"]))
        if item.spec_product_id:
            raise RuntimeError(("unexpected spec", row["standard_id"], item.spec_product_id))
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01001")).all()
    }
    if after_prior != before_prior:
        raise RuntimeError("prior batches changed")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for standard_id, spec_id in GF6000.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError((standard_id, "gf6000 changed"))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47976:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47976:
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
    if detail.cell(951, 2).value != "SEC-01001" or detail.cell(952, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(217, 2).value != 951:
        raise RuntimeError("summary start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}

    def next_row(ws):
        row = ws.max_row
        while row > 1 and not ws.cell(row, 2).value:
            row -= 1
        return row + 1

    pending_row = next_row(pending_ws)
    param_row = next_row(params)
    third_row = next_row(third_ws)
    new_spec_ids = []
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, None, row["basis"],
            row["confidence"], row["source_type"], row["source_name"],
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 952 + offset, col, value)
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
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["new_model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 218, 1, "第二十批 50 条")
    _put(summary, 219, 1, "窗口 SEC-01002 到 SEC-01051。")
    _put(summary, 220, 1, "完全匹配")
    _put(summary, 220, 2, counts["完全匹配"])
    _put(summary, 221, 1, "系列级参数")
    _put(summary, 221, 2, counts["系列级参数"])
    _put(summary, 222, 1, "三方")
    _put(summary, 222, 2, counts["三方"])
    _put(summary, 223, 1, "仍未找到")
    _put(summary, 223, 2, counts["仍未找到"])
    _put(summary, 224, 1, "待核")
    _put(summary, 224, 2, counts["待核"])
    _put(summary, 225, 1, "并入别名")
    _put(summary, 225, 2, counts["并入别名"])
    _put(summary, 226, 1, "改名")
    _put(summary, 226, 2, counts["写法偏差改名"])
    _put(summary, 227, 1, "新规格号")
    _put(summary, 227, 2, "无")
    _put(summary, 228, 1, "明细结束行")
    _put(summary, 228, 2, 1001)
    if detail.cell(1001, 2).value != "SEC-01051" or detail.cell(1002, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-01039":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00929":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if params.cell(3378, 2).value != "SEC-00981":
        raise RuntimeError(("param tail", params.cell(3378, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1001, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


def main() -> None:
    check_lists()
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

"""安全库第二十二批 50 条补采。窗口 SEC-01102 到 SEC-01151。"""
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
WANTED = [f"SEC-{n:05d}" for n in range(1102, 1152)]
WRITE_IDS = ["SEC-01144"]
NEW_SPEC_IDS = [47977]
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

KD = "科地/Acorid"
KL = "科来/Colasoft"
CN = "科能腾达/CNGATE"
BD = "蓝盾/BlueDon"

ACORID_SHOP = "https://www.acorid.com/zh_CN/shop"
ACORID_NET = "https://www.acorid.net/"
COLA_TAP = "https://ai.colasoft.com.cn/products/tap"
COLA_RAS = "https://ai.colasoft.com.cn/products/ras-retrospective-analysis"
COLA_UPM = "https://ai.colasoft.com.cn/products/upm-business-performance"
COLA_HOME = "https://ai.colasoft.com.cn/products"
CN_IPS = "https://www.cngate.net/bianjieanquanlei/129.html"
CN_USG = "https://www.cngate.net/bianjieanquanlei/130.html"
CN_NEWS = "https://www.cngate.net/qiyexinwen/149.html"
BD_ARCHIVE = "https://web.archive.org/web/20191212185300/http://bluedon.com/"
BD_FW = "https://web.archive.org/web/20191212185300/http://bluedon.com/security_detail-01.html"
BD_AMA = "https://web.archive.org/web/20191212185300/http://bluedon.com/security_detail-03.html"
M1360_URL = "https://www.xwboo.com/gongying/160908-16613769.html"
M1360_URL2 = "https://www.gc1288.com/gongying/52299-13883477.html"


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


def third(standard_id, brand, model, url, source_name, fields, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "三方", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": fields, "basis": basis,
        "confidence": "低", "source_type": "三方", "source_name": source_name,
    }


def pairs(section, items):
    return [(section, name, value) for name, value in items]


M1360_F = pairs("详情介绍", [
    ("生产厂家", "蓝盾信息安全技术有限公司"),
    ("产地", "广州"),
    ("机箱高度", "1U"),
    ("设备接口", "6*100/1000M电口，1个Console接口，2个USB接口"),
    ("百兆电口", "6个"),
    ("千兆电口", "6个"),
    ("千兆光口", "无"),
    ("万兆光口", "无"),
    ("扩展插槽", "无"),
    ("可扩展网口模块", "无"),
    ("USB接口", "2个USB接口"),
    ("冗余电源", "否"),
    ("并发连接数", "1800000"),
    ("新建连接数", "50000"),
    ("网络吞吐量", "800Mbps"),
])


ROWS = [
    not_found("SEC-01102", KD, "US6808G-8P", ACORID_SHOP,
              "官网 acorid.com 首页、商店、资料页和站内搜索没有写出 US6808G-8P。现站 acorid.net 用浏览器打开产品展示页，站内搜索 US6808G-8P 为 0 条，产品分类页也没有写出该型号。检索没有找到写出该型号整串的相近产品页或经销商、卖场、百科规格页。没有并进 US6809-8P。"),
    not_found("SEC-01103", KD, "US6809-8P", ACORID_SHOP,
              "官网 acorid.com 首页、商店、资料页和站内搜索没有写出 US6809-8P。现站 acorid.net 用浏览器打开产品展示页，站内搜索 US6809-8P 为 0 条，产品分类页也没有写出该型号。检索没有找到写出该型号整串的相近产品页或经销商、卖场、百科规格页。没有并进 US6808G-8P。"),
    pending("SEC-01104", KL, "ATPGCP10", COLA_TAP,
            "官网 TAP 系列页写出科来增强型网络分流器 TAP，没有写出 ATPGCP10，也没有该型号硬件规格列。没有把系列页参数抄到该型号。没有并进 ATPGCS05 或 ATPGCU40。"),
    pending("SEC-01105", KL, "ATPGCS05", COLA_TAP,
            "官网 TAP 系列页没有写出 ATPGCS05。没有把系列页参数抄到该型号。没有并进 ATPGCP10 或 ATPGCU40。"),
    pending("SEC-01106", KL, "ATPGCU40", COLA_TAP,
            "官网 TAP 系列页没有写出 ATPGCU40。没有把系列页参数抄到该型号。没有并进 ATPGCP10 或 ATPGCS05。"),
    pending("SEC-01107", KL, "RAS2804T", COLA_RAS,
            "官网 RAS 系列页写出 RAS 高保真运行回溯分析，没有写出 RAS2804T。相近手册写出 RAS3004T，不能确认是同一型号。没有把系列页或 RAS3004T 参数抄到该型号。没有并进其他 RAS 型号。"),
    pending("SEC-01108", KL, "RAS3806XS", COLA_RAS,
            "官网 RAS 系列页没有写出 RAS3806XS。相近手册写出 RAS3004T。没有把系列页参数抄到该型号。没有并进其他 RAS 型号。"),
    pending("SEC-01109", KL, "RAS4806XS", COLA_RAS,
            "官网 RAS 系列页没有写出 RAS4806XS。没有把系列页参数抄到该型号。没有并进其他 RAS 型号。"),
    pending("SEC-01110", KL, "RAS5806XS", COLA_RAS,
            "官网 RAS 系列页没有写出 RAS5806XS。没有把系列页参数抄到该型号。没有并进其他 RAS 型号。"),
    pending("SEC-01111", KL, "RAS-GF04X", COLA_RAS,
            "官网 RAS 和 TAP 系列页没有写出 RAS-GF04X。没有把系列页参数抄到该型号。没有并进其他 RAS 型号。"),
    pending("SEC-01112", KL, "TSASGC1000", COLA_HOME,
            "官网产品页写出 TSA 系列，没有写出 TSASGC1000。没有把系列页参数抄到该型号。没有并进 TSASGC3000 或 TSASGC5000。"),
    pending("SEC-01113", KL, "TSASGC3000", COLA_HOME,
            "官网产品页写出 TSA 系列，没有写出 TSASGC3000。没有把系列页参数抄到该型号。没有并进 TSASGC1000 或 TSASGC5000。"),
    pending("SEC-01114", KL, "TSASGC5000", COLA_HOME,
            "官网产品页写出 TSA 系列，没有写出 TSASGC5000。没有把系列页参数抄到该型号。没有并进 TSASGC1000 或 TSASGC3000。"),
    pending("SEC-01115", KL, "UPM3010", COLA_UPM,
            "官网 UPM 系列页写出 UPM 业务性能管理，没有写出 UPM3010。采购中标和维保公告点名科来 UPM3010，不能当三方规格写入。没有把系列页参数抄到该型号。没有并进其他科来型号。"),
    pending("SEC-01116", CN, "SIEM-DataView-H1000", CN_NEWS,
            "官网现站浏览器打开为 504。检索摘要中的官网新闻页写出 CNGate-SIEM-DataView 系列，没有写出 SIEM-DataView-H1000。没有把系列名参数抄到该型号。没有并进 SIEM-DataView-H2000 或 SIEM-DataView-H3000。"),
    pending("SEC-01117", CN, "SIEM-DataView-H2000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-SIEM-DataView 系列，没有写出 SIEM-DataView-H2000。没有并进 SIEM-DataView-H1000 或 SIEM-DataView-H3000。"),
    pending("SEC-01118", CN, "SIEM-DataView-H3000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-SIEM-DataView 系列，没有写出 SIEM-DataView-H3000。没有并进 SIEM-DataView-H1000 或 SIEM-DataView-H2000。"),
    pending("SEC-01119", CN, "CNGate-IPS-H1000", CN_IPS,
            "官网现站浏览器打开为 504。检索摘要中的官网入侵防御页写出 APPIPS，没有写出 CNGate-IPS-H1000。没有把系列页参数抄到该型号。没有并进其他 CNGate-IPS-H 型号。"),
    pending("SEC-01120", CN, "CNGate-IPS-H10000", CN_IPS,
            "官网现站打不开。相近页写出 APPIPS 和 CNGate-IDS&IPS 系列，没有写出 CNGate-IPS-H10000。没有并进其他 CNGate-IPS-H 型号。"),
    pending("SEC-01121", CN, "CNGate-IPS-H2000", CN_IPS,
            "官网现站打不开。相近页写出 APPIPS，没有写出 CNGate-IPS-H2000。没有并进其他 CNGate-IPS-H 型号。"),
    pending("SEC-01122", CN, "CNGate-IPS-H3000", CN_IPS,
            "官网现站打不开。相近页写出 APPIPS，没有写出 CNGate-IPS-H3000。没有并进其他 CNGate-IPS-H 型号。"),
    pending("SEC-01123", CN, "CNGate-IPS-H5000", CN_IPS,
            "官网现站打不开。相近页写出 APPIPS，没有写出 CNGate-IPS-H5000。没有并进其他 CNGate-IPS-H 型号。"),
    pending("SEC-01124", CN, "CNGate-IPS-H800", CN_IPS,
            "官网现站打不开。相近页写出 APPIPS，没有写出 CNGate-IPS-H800。没有并进其他 CNGate-IPS-H 型号。"),
    pending("SEC-01125", CN, "CNGate-IPS-H8000", CN_IPS,
            "官网现站打不开。相近页写出 APPIPS，没有写出 CNGate-IPS-H8000。没有并进其他 CNGate-IPS-H 型号。"),
    pending("SEC-01126", CN, "CNGate-USG-1000", CN_USG,
            "官网现站打不开。检索摘要中的官网下一代防火墙页写出 APPWay，没有写出 CNGate-USG-1000。案例页摘要写出 USG1000，不能确认是库内 CNGate-USG-1000，也没有打开到正文。没有把系列页参数抄到该型号。没有并进其他 CNGate-USG 型号。"),
    pending("SEC-01127", CN, "CNGate-USG-10000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-USG 系列，没有写出 CNGate-USG-10000。瀚科商城检索摘要点名该型号和报价，打开后的商城列表页没有写出该型号，也没有硬件规格。没有并进其他 CNGate-USG 型号。"),
    pending("SEC-01128", CN, "CNGate-USG-15000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-USG 系列，没有写出 CNGate-USG-15000。没有并进其他 CNGate-USG 型号。"),
    pending("SEC-01129", CN, "CNGate-USG-500", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-USG 系列，没有写出 CNGate-USG-500。没有并进其他 CNGate-USG 型号。"),
    pending("SEC-01130", CN, "CNGate-USG-5000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-USG 系列，没有写出 CNGate-USG-5000。没有并进 CNGate-USG-5000L 或其他 CNGate-USG 型号。"),
    pending("SEC-01131", CN, "CNGate-USG-5000L", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-USG 系列，没有写出 CNGate-USG-5000L。没有并进 CNGate-USG-5000。"),
    pending("SEC-01132", CN, "CNGate-WAF-H1000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H1000。没有把系列页参数抄到该型号。没有并进其他 CNGate-WAF-H 型号。"),
    pending("SEC-01133", CN, "CNGate-WAF-H10000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H10000。没有并进其他 CNGate-WAF-H 型号。"),
    pending("SEC-01134", CN, "CNGate-WAF-H2000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H2000。没有并进其他 CNGate-WAF-H 型号。"),
    pending("SEC-01135", CN, "CNGate-WAF-H3000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H3000。没有并进其他 CNGate-WAF-H 型号。"),
    pending("SEC-01136", CN, "CNGate-WAF-H5000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H5000。没有并进其他 CNGate-WAF-H 型号。"),
    pending("SEC-01137", CN, "CNGate-WAF-H800", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H800。没有并进其他 CNGate-WAF-H 型号。"),
    pending("SEC-01138", CN, "CNGate-WAF-H8000", CN_NEWS,
            "官网现站打不开。相近页写出 CNGate-WAF 系列，没有写出 CNGate-WAF-H8000。没有并进其他 CNGate-WAF-H 型号。"),
    pending("SEC-01139", BD, "BD-AMA-U50", BD_AMA,
            "官网 bluedon.com 浏览器打开为 502。打开后的官网存档首页和账号集中管理与审计系统页没有写出 BD-AMA-U50。IPv6 认证目录写出 BD-AMA 系列。采购结果公告点名 BD-AMA-U50，不能当三方规格写入。没有把系列页参数抄到该型号。"),
    pending("SEC-01140", BD, "BD-DAA-NE800", BD_ARCHIVE,
            "官网现站打不开。打开后的官网存档首页没有写出 BD-DAA-NE800。IPv6 认证目录写出 BD-DAA 系列。相近采购页写出 BD-DAA-NS1000，不能确认是同一型号。没有并进 BD-DAA-NU1000。"),
    pending("SEC-01141", BD, "BD-DAA-NU1000", BD_ARCHIVE,
            "官网现站打不开。打开后的官网存档首页没有写出 BD-DAA-NU1000。采购结果公告点名 BD-DAA-NU1000 和报价，不能当三方规格写入。没有并进 BD-DAA-NE800。"),
    pending("SEC-01142", BD, "BDFW-G2130", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页写出蓝盾新一代防火墙，没有写出 BDFW-G2130。拓扑图点名蓝盾防火墙 BDFW-G2130，没有硬件规格。没有并进 BDFW-G5360 或 BDFW-M1360。"),
    pending("SEC-01143", BD, "BDFW-G5360", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BDFW-G5360。相近采购页写出 BDFW-G5000。没有并进 BDFW-G2130 或 BDFW-M1360。"),
    third("SEC-01144", BD, "BDFW-M1360", M1360_URL, "兴旺宝", M1360_F,
          "官网现站打不开，打开后的官网存档防火墙页没有写出 BDFW-M1360。打开后的兴旺宝页和全球工厂网页都写出蓝盾 BDFW-M1360。两页同一栏的设备接口、并发连接数、新建连接数、网络吞吐量一致。兴旺宝页写出产品尺寸 1U，按规格正文写入机箱高度。全球工厂网页没有写出冲突的机箱高度。没有改 rack_units。没有并进 BDFW-G2130、BDFW-G5360 或 BDFW-M1320。另一来源：" + M1360_URL2),
    pending("SEC-01145", BD, "BD-GAP-D-M4000", BD_ARCHIVE,
            "官网现站打不开。打开后的官网存档首页没有写出 BD-GAP-D-M4000。相近采购页写出 BD-GAP-G-M5000，不能确认是同一型号。没有并进 BD-GAP-F-G4000。"),
    pending("SEC-01146", BD, "BD-GAP-F-G4000", BD_ARCHIVE,
            "官网现站打不开。打开后的官网存档首页没有写出 BD-GAP-F-G4000。相近采购页写出 BD-GAP-G-M5000，不能确认是同一型号。没有并进 BD-GAP-D-M4000。"),
    pending("SEC-01147", BD, "BD-NIDS-G3108", BD_ARCHIVE,
            "官网现站打不开。打开后的官网存档首页写出蓝盾入侵检测系统，没有写出 BD-NIDS-G3108。相近选型页写出 BD-NIDS-G4000 和 BD-NIDS-G5000。没有把相近型号规格抄到该型号。没有并进 BD-NIDS-G5180。"),
    pending("SEC-01148", BD, "BD-NIDS-G5180", BD_ARCHIVE,
            "官网现站打不开。打开后的官网存档首页没有写出 BD-NIDS-G5180。相近选型页写出 BD-NIDS-G4000 和 BD-NIDS-G5000。没有并进 BD-NIDS-G3108。"),
    pending("SEC-01149", BD, "BD-NxS0C-SIEM50", BD_ARCHIVE,
            "库内原写法是 BD-NxS0C-SIEM50。官网现站打不开。打开后的官网存档首页没有写出该型号。IPv6 认证目录写出 BD-NxSOC 系列。采购和认证页不能当官方参数页改名。没有改成 BD-NxSOC-SIEM50。"),
    pending("SEC-01150", BD, "BD-SCANNER-5000-STD1000", BD_ARCHIVE,
            "官网现站打不开。打开后的官网存档首页没有写出 BD-SCANNER-5000-STD1000。IPv6 认证目录写出 BD-SCANNER-5000 系列。没有把系列页参数抄到该型号。没有并进 BD-SCANNER-5000-STD200。"),
    pending("SEC-01151", BD, "BD-SCANNER-5000-STD200", BD_ARCHIVE,
            "官网现站打不开。打开后的官网存档首页没有写出 BD-SCANNER-5000-STD200。采购页点名该型号，不能当三方规格写入。没有并进 BD-SCANNER-5000-STD1000。"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    if ids != WANTED:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    expected = {"仍未找到": 2, "待核": 47, "三方": 1}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "US6808G-8P" or ROWS[-1]["model"] != "BD-SCANNER-5000-STD200":
        raise RuntimeError("models")
    us8 = next(row for row in ROWS if row["standard_id"] == "SEC-01102")
    us9 = next(row for row in ROWS if row["standard_id"] == "SEC-01103")
    if us8["model"] == us9["model"]:
        raise RuntimeError("US merged")
    usg5000 = next(row for row in ROWS if row["standard_id"] == "SEC-01130")
    usg5000l = next(row for row in ROWS if row["standard_id"] == "SEC-01131")
    if usg5000["model"] == usg5000l["model"] or usg5000l["new_model"] != "CNGate-USG-5000L":
        raise RuntimeError("USG-5000 merged")
    nxsoc = next(row for row in ROWS if row["standard_id"] == "SEC-01149")
    if nxsoc["model"] != "BD-NxS0C-SIEM50" or nxsoc["new_model"] != "BD-NxS0C-SIEM50":
        raise RuntimeError("NxSOC renamed")
    m1360 = next(row for row in ROWS if row["standard_id"] == "SEC-01144")
    if "800Mbps" not in {value for _, _, value in m1360["fields"]}:
        raise RuntimeError("M1360 throughput")
    if any(row["disposition"] == "三方" and "BDFW-M1320" in "".join(value for _, _, value in row["fields"]) for row in ROWS):
        raise RuntimeError("copied M1320")
    for row in ROWS:
        if row["new_model"] != row["model"] or row["alias"]:
            raise RuntimeError(("rename", row["standard_id"]))
        if row["standard_id"] != "SEC-01144" and row["fields"]:
            raise RuntimeError(("unexpected fields", row["standard_id"]))


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b22_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01101")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47977
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official_row = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-22",
            source="官网" if official_row else "三方",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-23",
            channel_type="官网" if official_row else "三方",
            channel_note=None if official_row else "低置信",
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
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47977, true)"))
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
        if row["fields"]:
            if item.spec_product_id is None:
                raise RuntimeError(("missing spec", row["standard_id"]))
        elif item.spec_product_id:
            raise RuntimeError(("unexpected spec", row["standard_id"], item.spec_product_id))
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01101")).all()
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47977:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47977:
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
    if detail.cell(1051, 2).value != "SEC-01101" or detail.cell(1052, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(239, 2).value != 1051:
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
    next_id = 47977
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        if written:
            summary_text = "；".join(f"{name} {value}" for _, name, value in row["fields"][:4])
            new_spec_ids.append(next_id)
            next_id += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            row["confidence"], row["source_type"], row["source_name"],
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 1052 + offset, col, value)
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
    _put(summary, 240, 1, "第二十二批 50 条")
    _put(summary, 241, 1, "窗口 SEC-01102 到 SEC-01151。")
    _put(summary, 242, 1, "完全匹配")
    _put(summary, 242, 2, counts["完全匹配"])
    _put(summary, 243, 1, "系列级参数")
    _put(summary, 243, 2, counts["系列级参数"])
    _put(summary, 244, 1, "三方")
    _put(summary, 244, 2, counts["三方"])
    _put(summary, 245, 1, "仍未找到")
    _put(summary, 245, 2, counts["仍未找到"])
    _put(summary, 246, 1, "待核")
    _put(summary, 246, 2, counts["待核"])
    _put(summary, 247, 1, "并入别名")
    _put(summary, 247, 2, counts["并入别名"])
    _put(summary, 248, 1, "改名")
    _put(summary, 248, 2, counts["写法偏差改名"])
    _put(summary, 249, 1, "新规格号")
    _put(summary, 249, 2, "47977")
    _put(summary, 250, 1, "明细结束行")
    _put(summary, 250, 2, 1101)
    if detail.cell(1101, 2).value != "SEC-01151" or detail.cell(1102, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-01151":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-01144":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1101, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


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

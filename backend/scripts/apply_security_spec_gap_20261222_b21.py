"""安全库第二十一批 50 条补采。窗口 SEC-01052 到 SEC-01101。"""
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
NET_GUARD = {44720: 11, 44721: 11}
WANTED = [f"SEC-{n:05d}" for n in range(1052, 1102)]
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


JD = "金电网安/JDWA"
GD = "金盾/JinDun"
JS = "金山毒霸/JSDB"
JY = "竞业达/JYD"
LS = "久安世纪/Longersec"
JL = "聚力/JiLi"
JM = "聚铭/JUMING"
KD = "科地/Acorid"

ROWS_DATA = [
    ("pending", "SEC-01052", JD, "FerryWay V2.0",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/5.html",
     "官网 FerryWay V2.0 页写出该型号，只有功能说明，没有硬件规格表。没有并进带 B3100C、B3500C、B3600C、B3800C、B4000C、B5000C、BGC 后缀的型号。认证目录和人人文库白皮书不能当三方规格写入。"),
    ("pending", "SEC-01053", JD, "FerryWay V2.0-B3100C",
     "https://cangyunplay.com/product/83.html",
     "官网 FerryWay V2.0 页没有写出 FerryWay V2.0-B3100C。打开后的苍云页写出 Ferryway V2.0-B3100C，只有营销说明，没有硬件规格。没有并进 FerryWay V2.0 或其他 B 后缀型号。"),
    ("pending", "SEC-01054", JD, "FerryWay V2.0-B3500C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/5.html",
     "官网 FerryWay V2.0 页没有写出 FerryWay V2.0-B3500C。没有并进 FerryWay V2.0 或其他 B 后缀型号。"),
    ("pending", "SEC-01055", JD, "FerryWay V2.0-B3600C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/5.html",
     "官网 FerryWay V2.0 页没有写出 FerryWay V2.0-B3600C。没有并进 FerryWay V2.0 或其他 B 后缀型号。"),
    ("pending", "SEC-01056", JD, "FerryWay V2.0-B3800C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/5.html",
     "官网 FerryWay V2.0 页没有写出 FerryWay V2.0-B3800C。没有并进 FerryWay V2.0 或其他 B 后缀型号。"),
    ("pending", "SEC-01057", JD, "FerryWay V2.0-B4000C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/5.html",
     "官网 FerryWay V2.0 页没有写出 FerryWay V2.0-B4000C。没有并进 FerryWay V2.0 或其他 B 后缀型号。"),
    ("pending", "SEC-01058", JD, "FerryWay V2.0-B5000C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/5.html",
     "官网 FerryWay V2.0 页没有写出 FerryWay V2.0-B5000C。没有并进 FerryWay V2.0 或其他 B 后缀型号。"),
    ("pending", "SEC-01059", JD, "FerryWay V2.0-BGC",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/5.html",
     "官网 FerryWay V2.0 页没有写出 FerryWay V2.0-BGC。没有并进 FerryWay V2.0 或其他 B 后缀型号。"),
    ("pending", "SEC-01060", JD, "FerryWay-SH7300H",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/5.html",
     "官网 FerryWay V2.0 页和 FerryWay-IC V2.0 页没有写出 FerryWay-SH7300H。没有并进 FerryWay V2.0。"),
    ("pending", "SEC-01061", JD, "FerryWayV2.0-5200",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/5.html",
     "官网 FerryWay V2.0 页没有写出 FerryWayV2.0-5200。没有并进 FerryWay V2.0，也没有并进单独的 5200。"),
    ("pending", "SEC-01062", JD, "GuardWay V1.0-B8210C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/152.html",
     "官网 GuardWay V1.0 页写出 GuardWay V1.0，没有写出 GuardWay V1.0-B8210C。GuardWay V1.0-G 是国产化相近页。没有并进其他 GuardWay B 型号。"),
    ("pending", "SEC-01063", JD, "GuardWay V1.0-B8230C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/152.html",
     "官网 GuardWay V1.0 页没有写出 GuardWay V1.0-B8230C。没有并进其他 GuardWay B 型号。"),
    ("pending", "SEC-01064", JD, "GuardWay V1.0-B8250C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/152.html",
     "官网 GuardWay V1.0 页没有写出 GuardWay V1.0-B8250C。没有并进其他 GuardWay B 型号。"),
    ("pending", "SEC-01065", JD, "GuardWay V1.0-B8270C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/152.html",
     "官网 GuardWay V1.0 页没有写出 GuardWay V1.0-B8270C。没有并进其他 GuardWay B 型号。"),
    ("pending", "SEC-01066", JD, "GuardWay V1.0-B8290C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/152.html",
     "官网 GuardWay V1.0 页没有写出 GuardWay V1.0-B8290C。没有并进其他 GuardWay B 型号。"),
    ("pending", "SEC-01067", JD, "GuardWay V1.0-B8810C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/152.html",
     "官网 GuardWay V1.0 页没有写出 GuardWay V1.0-B8810C。没有并进其他 GuardWay B 型号。"),
    ("pending", "SEC-01068", JD, "GuardWay V1.0-B8830C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/152.html",
     "官网 GuardWay V1.0 页没有写出 GuardWay V1.0-B8830C。没有并进其他 GuardWay B 型号。"),
    ("pending", "SEC-01069", JD, "GuardWay V1.0-B8850C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/152.html",
     "官网 GuardWay V1.0 页没有写出 GuardWay V1.0-B8850C。没有并进其他 GuardWay B 型号。"),
    ("pending", "SEC-01070", JD, "GuardWay V1.0-B8870C",
     "https://www.goldensecurity.com.cn/products/bianjieanquan/152.html",
     "官网 GuardWay V1.0 页没有写出 GuardWay V1.0-B8870C。没有并进其他 GuardWay B 型号。"),
    ("pending", "SEC-01071", JD, "5200",
     "https://www.secrss.com/articles/11162",
     "库内原型号是 5200。采购成交页写出金电网安 5200 和报价，不能当三方规格写入。没有改成带 FerryWay 或 GuardWay 前缀的型号，也没有抄其他型号规格。"),
    ("pending", "SEC-01072", JD, "5800",
     "https://www.secrss.com/articles/11162",
     "库内原型号是 5800。采购成交页写出金电网安 5800 和报价，不能当三方规格写入。没有改成带 FerryWay 或 GuardWay 前缀的型号，也没有抄其他型号规格。"),
    ("pending", "SEC-01073", JD, "9500",
     "https://www.secrss.com/articles/11162",
     "库内原型号是 9500。采购成交页写出金电网安 9500 和报价，不能当三方规格写入。没有改成带 FerryWay 或 GuardWay 前缀的型号，也没有抄其他型号规格。"),
    ("pending", "SEC-01074", JD, "MISP-F5600",
     "https://www.goldensecurity.com.cn/products/yingyongyushujuanquan/70.html",
     "官网 MISP V1.0 页没有写出 MISP-F5600。MISP V1.0-G 是国产化相近页。没有并进 5600 或其他相近写法。"),
    ("pending", "SEC-01075", GD, "GD NACP G2000",
     "https://www.goldencis.com/",
     "官网 goldencis.com 用 curl 打不开，浏览器两次打开仍是空页或 502。存档检索没有可用正文。相近页写出 NACP 系列、GD-CIS-G2000 和 GD-NACP-G5000-REI。没有改成 GD-NACP-G2000，也没有并进 GD-NACP-M500。"),
    ("pending", "SEC-01076", GD, "GD-NACP-M500",
     "https://bid.10huan.com/2018/zhb/201805/18/bid_02c97f78810e32ebd8716793898a2914.html",
     "官网仍打不开。采购中标页写出华软金盾 GD-NACP-M500 和报价，不能当三方规格写入。没有并进 GD NACP G2000。"),
    ("pending", "SEC-01077", JS, "VGM-1200",
     "https://www.ejinshan.net/vgmAnti",
     "官网 VGM 新一代防毒墙页写出 VGM 系列，没有写出 VGM-1200。相近页写出 KG-VGM-1000 等旧型号。没有并进 vgm-30000、VGM-3200 或 VGM-6200。"),
    ("pending", "SEC-01078", JS, "vgm-30000",
     "https://www.ejinshan.net/vgmAnti",
     "官网 VGM 页没有写出 vgm-30000 或 VGM-30000。没有并进 VGM-1200、VGM-3200 或 VGM-6200。"),
    ("pending", "SEC-01079", JS, "VGM-3200",
     "https://www.ejinshan.net/vgmAnti",
     "官网 VGM 页没有写出 VGM-3200。相近检索出现其他厂商 VGM-3200 裁切机。没有并进其他 VGM 型号。"),
    ("pending", "SEC-01080", JS, "VGM-6200",
     "https://www.nw0898.com/goods-12555.html",
     "官网 VGM 页没有写出 VGM-6200。耐沃商城页标题是金山 KSV9 终端安全管理系统 防火墙，规格表写出型号 VGM-6200、机箱 2U、整机吞吐率 5Gbps。不能确认是同一产品，没有按三方写入。兆纬商城和智惠页只写出报价。"),
    ("pending", "SEC-01081", JY, "JYD-AT9600-2",
     "https://www.jyd.com.cn/",
     "官网首页没有写出 JYD-AT9600-2。采购合同页点名该型号和报价，不能当三方规格写入。没有并进 JYD-AT9600-BA3-BC 或 JYD-AT9600-BD3-BC。"),
    ("pending", "SEC-01082", JY, "JYD-AT9600-BA3-BC",
     "https://www.jyd.com.cn/",
     "官网首页没有写出 JYD-AT9600-BA3-BC。相近检索出现 AT9600 接地电阻测试仪，不能确认是竞业达同一产品。没有并进 JYD-AT9600-2 或 JYD-AT9600-BD3-BC。"),
    ("pending", "SEC-01083", JY, "JYD-AT9600-BD3-BC",
     "https://www.jyd.com.cn/",
     "官网首页没有写出 JYD-AT9600-BD3-BC。相近检索出现 AT9600 接地电阻测试仪，不能确认是竞业达同一产品。没有并进 JYD-AT9600-BA3-BC。"),
    ("pending", "SEC-01084", JY, "JYD-E9201-H",
     "https://www.jyd.com.cn/",
     "官网首页没有写出 JYD-E9201-H。采购页写出 JYD-E9201-HIS 和 JYD-E9201-HSI，不能确认是同一型号，也不能当三方规格写入。没有并进 JYD-EZ9200-D-BC。"),
    ("pending", "SEC-01085", JY, "JYD-EZ9200-D-BC",
     "https://bid.10huan.com/2019/zhongbiao/201904/15/bid_cdf412dd49b4a30f1fee4687b102c9ab.html",
     "官网首页没有写出 JYD-EZ9200-D-BC。采购中标页点名该型号和报价，不能当三方规格写入。相近页写出 JYD-EZ9200-HFI 和 JYD-EZ9200-E03。没有并进 JYD-E9201-H。"),
    ("not_found", "SEC-01086", LS, "JASM 1200",
     "https://www.longersec.com/products/ops",
     "官网首页和智控统一安全运维平台页没有写出 JASM 1200。检索没有找到写出该型号整串的官网页、相近产品页或经销商、卖场、百科规格页。没有并进 JASM 2000 或 JASM 3500。"),
    ("not_found", "SEC-01087", LS, "JASM 2000",
     "https://www.longersec.com/products/ops",
     "官网首页和智控统一安全运维平台页没有写出 JASM 2000。检索没有找到写出该型号整串的官网页、相近产品页或经销商、卖场、百科规格页。没有并进 JASM 1200 或 JASM 3500。"),
    ("not_found", "SEC-01088", LS, "JASM 3500",
     "https://www.longersec.com/products/ops",
     "官网首页和智控统一安全运维平台页没有写出 JASM 3500。检索没有找到写出该型号整串的官网页、相近产品页或经销商、卖场、百科规格页。没有并进 JASM 1200 或 JASM 2000。"),
    ("pending", "SEC-01089", LS, "LS-SOP 1000",
     "https://www.longersec.com/products/ops",
     "官网页写出 LS-SOP，没有写出 LS-SOP 1000。没有并进 LS-SOP 200 或 LS-SOP 500。"),
    ("pending", "SEC-01090", LS, "LS-SOP 200",
     "https://www.datatosec.com/safe/usop/",
     "官网页写出 LS-SOP，没有写出 LS-SOP 200。打开后的数达页写出 LS-SOP 200H，不是库内 LS-SOP 200。没有抄 LS-SOP 200H 规格，也没有并进 LS-SOP 500 或 LS-SOP 1000。"),
    ("pending", "SEC-01091", LS, "LS-SOP 500",
     "https://www.longersec.com/products/ops",
     "官网页写出 LS-SOP，没有写出 LS-SOP 500。没有并进 LS-SOP 200 或 LS-SOP 1000。"),
    ("pending", "SEC-01092", JL, "TQ-SC180-ST",
     "http://www.hankemaoyi.com/?product-10833.html",
     "检索没有找到写出 TQ-SC180-ST 的官网页。相近瀚科商城页写出聚力 TQ-SC60-DC，不能确认是同一型号。没有并进其他 TQ-SC 型号。"),
    ("pending", "SEC-01093", JL, "TQ-SC200-DC",
     "http://www.hankemaoyi.com/?product-10833.html",
     "检索没有找到写出 TQ-SC200-DC 的官网页。相近瀚科商城页写出聚力 TQ-SC60-DC，不能确认是同一型号。没有并进其他 TQ-SC 型号。"),
    ("pending", "SEC-01094", JL, "TQ-SC30-ST",
     "http://www.hankemaoyi.com/?product-10833.html",
     "检索没有找到写出 TQ-SC30-ST 的官网页。相近瀚科商城页写出聚力 TQ-SC60-DC，不能确认是同一型号。没有并进其他 TQ-SC 型号。"),
    ("pending", "SEC-01095", JL, "TQ-SC60-DC",
     "http://www.hankemaoyi.com/?product-10833.html",
     "打开后的瀚科商城页写出商品型号 TQ-SC60-DC 和品牌聚力，详细参数只有名称、型号和品牌，没有硬件规格。没有并进其他 TQ-SC 型号。"),
    ("pending", "SEC-01096", JM, "BDSEC-50AH",
     "https://www.juminfo.com/index.php?id=3136",
     "官网 BDSEC 页写出 BDSEC，没有写出 BDSEC-50AH。没有并进 iNFA-PROB-500。"),
    ("pending", "SEC-01097", JM, "iNFA-PROB-500",
     "https://www.juminfo.com/index.php?id=2896",
     "官网 iNFA 页写出 iNFA，没有写出 iNFA-PROB-500。官方白皮书写出 iNFA 系列，没有写出该硬件型号。没有并进 BDSEC-50AH。"),
    ("pending", "SEC-01098", KD, "NP300G-12",
     "https://www.acorid.com/zh_CN/documents",
     "官网首页和资料页没有写出 NP300G-12。相近页写出 NP300G-01 和 NP300 系列。没有并进 NP300G-16 或 NP300G-24。"),
    ("pending", "SEC-01099", KD, "NP300G-16",
     "https://www.acorid.com/zh_CN/documents",
     "官网首页和资料页没有写出 NP300G-16。相近页写出 NP300G-01 和 NP300 系列。没有并进 NP300G-12 或 NP300G-24。"),
    ("pending", "SEC-01100", KD, "NP300G-24",
     "https://www.intermedia.pt/acorid.htm",
     "官网首页和资料页没有写出 NP300G-24。打开后的经销页写出 NP300G-24-AF，不是库内 NP300G-24。没有抄 NP300G-24-AF 规格，也没有并进 NP300G-12 或 NP300G-16。"),
    ("pending", "SEC-01101", KD, "P14",
     "https://www.acorid.com/zh_CN",
     "官网首页和资料页没有写出 P14。相近检索出现佑科 P14，不能确认是科地同一产品。没有并进 NP300G 型号。"),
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
    expected = {"待核": 47, "仍未找到": 3}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "FerryWay V2.0" or ROWS[-1]["model"] != "P14":
        raise RuntimeError("models")
    ferry = next(row for row in ROWS if row["standard_id"] == "SEC-01052")
    b3100 = next(row for row in ROWS if row["standard_id"] == "SEC-01053")
    if ferry["model"] == b3100["model"]:
        raise RuntimeError("FerryWay merged")
    fw5200 = next(row for row in ROWS if row["standard_id"] == "SEC-01061")
    plain5200 = next(row for row in ROWS if row["standard_id"] == "SEC-01071")
    if fw5200["model"] == plain5200["model"] or plain5200["new_model"] != "5200":
        raise RuntimeError("5200 renamed")
    g2000 = next(row for row in ROWS if row["standard_id"] == "SEC-01075")
    m500 = next(row for row in ROWS if row["standard_id"] == "SEC-01076")
    if g2000["model"] == m500["model"] or g2000["new_model"] != "GD NACP G2000":
        raise RuntimeError("G2000 renamed")
    vgm = next(row for row in ROWS if row["standard_id"] == "SEC-01078")
    if vgm["model"] != "vgm-30000":
        raise RuntimeError("vgm case")
    sop200 = next(row for row in ROWS if row["standard_id"] == "SEC-01090")
    if sop200["model"] != "LS-SOP 200":
        raise RuntimeError("LS-SOP 200")
    np24 = next(row for row in ROWS if row["standard_id"] == "SEC-01100")
    if np24["model"] != "NP300G-24":
        raise RuntimeError("NP300G-24")
    for row in ROWS:
        if row["fields"]:
            raise RuntimeError(("unexpected fields", row["standard_id"]))
        if row["new_model"] != row["model"] or row["alias"]:
            raise RuntimeError(("rename", row["standard_id"]))


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b21_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01051")).all()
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
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01051")).all()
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
    if detail.cell(1001, 2).value != "SEC-01051" or detail.cell(1002, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(228, 2).value != 1001:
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
            _put(detail, 1002 + offset, col, value)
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
    _put(summary, 229, 1, "第二十一批 50 条")
    _put(summary, 230, 1, "窗口 SEC-01052 到 SEC-01101。")
    _put(summary, 231, 1, "完全匹配")
    _put(summary, 231, 2, counts["完全匹配"])
    _put(summary, 232, 1, "系列级参数")
    _put(summary, 232, 2, counts["系列级参数"])
    _put(summary, 233, 1, "三方")
    _put(summary, 233, 2, counts["三方"])
    _put(summary, 234, 1, "仍未找到")
    _put(summary, 234, 2, counts["仍未找到"])
    _put(summary, 235, 1, "待核")
    _put(summary, 235, 2, counts["待核"])
    _put(summary, 236, 1, "并入别名")
    _put(summary, 236, 2, counts["并入别名"])
    _put(summary, 237, 1, "改名")
    _put(summary, 237, 2, counts["写法偏差改名"])
    _put(summary, 238, 1, "新规格号")
    _put(summary, 238, 2, "无")
    _put(summary, 239, 1, "明细结束行")
    _put(summary, 239, 2, 1051)
    if detail.cell(1051, 2).value != "SEC-01101" or detail.cell(1052, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-01101":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00929":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if params.cell(3378, 2).value != "SEC-00981":
        raise RuntimeError(("param tail", params.cell(3378, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1051, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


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

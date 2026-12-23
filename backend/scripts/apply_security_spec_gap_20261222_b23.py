"""安全库第二十三批 50 条补采。窗口 SEC-01152 到 SEC-01201。"""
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
WANTED = [f"SEC-{n:05d}" for n in range(1152, 1202)]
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
    "Colasoft_UPM_Userguide.pdf",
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

BD = "蓝盾/BlueDon"
MD = "朗阁/MailData"
INSPUR = "浪潮/Inspur"

BD_HOME = "https://web.archive.org/web/20191212185300/http://bluedon.com/"
BD_FW = "https://web.archive.org/web/2018/http://www.bluedon.com/security_detail-01.html"
BD_FW2 = "https://web.archive.org/web/2018/http://www.bluedon.com/security_detail-09.html"
BD_VPN = "https://web.archive.org/web/2018/http://www.bluedon.com/security_detail-01-8.html"
BD_WAF = "https://web.archive.org/web/2018/http://www.bluedon.com/security_detail-04.html"
BD_WEB = "https://web.archive.org/web/2018/http://www.bluedon.com/security_detail-04-27.html"
TG_BUY = "https://www.sohu.com/a/145181711_465914"
VPBJ_445 = "http://hankemaoyi.com/?gallery--b%2C_ANY__t%2C_ANY_-3--11--text.html="
VPBJ_9200 = "http://www.hankemaoyi.com/?gallery--b%2C_ANY__t%2C_ANY_-3--2--text.html="
SANGFOR_6600 = "https://product.chinabyte.com/product/1146/1146984/param.shtml"
MD_HOME = "https://www.maildata.cn/"
MD_GW = "https://www.maildata.cn/h-col-115.html"
MD_EN = "https://spam.tpk.com/"
HAVST = "http://www.havst.com.cn/wireless/core41/413.html"
INSPUR_TQ = "https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html"
INSPUR_DOCS = "https://www.inspur.com/lcjtww/2619827/fwyzc/cppzwd/aqcp76/zcpdfwjscxz93/index.html"
INSPUR_EN = "https://en.inspur.com/"


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


ROWS = [
    pending("SEC-01152", BD, "BD-ULtraFW-TG8310", BD_FW,
            "官网 bluedon.com 浏览器 https 打开为连接关闭，http 打开为 502。打开后的官网存档首页、蓝盾新一代防火墙页和蓝盾第二代防火墙页没有写出 BD-ULtraFW-TG8310，也没有写出 BD-UltraFW-TG8310。中央国家机关采购中标公告写出蓝盾防火墙 BD-ULtraFW-TG8310 和报价，采购页不能当三方规格写入。官网参数页没有写出官方型号，没有改成 BD-UltraFW-TG8310。没有把系列页参数抄到该型号。"),
    pending("SEC-01153", BD, "BD-VPBJ-101", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-101。瀚科商城打开后写出蓝盾 BD-VPBJ-445 和 BD-VPBJ-9200 及报价，没有硬件规格，也不能确认是同一型号。没有并进 BD-VPBJ-102 或其他 BD-VPBJ 型号。没有把系列页参数抄到该型号。"),
    pending("SEC-01154", BD, "BD-VPBJ-102", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-102。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-101 或 BD-VPBJ-103。"),
    pending("SEC-01155", BD, "BD-VPBJ-103", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-103。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-102。"),
    pending("SEC-01156", BD, "BD-VPBJ-110", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-110。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-115。"),
    pending("SEC-01157", BD, "BD-VPBJ-115", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-115。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-110。"),
    pending("SEC-01158", BD, "BD-VPBJ-210", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-210。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-215。"),
    pending("SEC-01159", BD, "BD-VPBJ-215", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-215。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-210。"),
    pending("SEC-01160", BD, "BD-VPBJ-440", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-440。相近商城页写出蓝盾 BD-VPBJ-445 及报价，没有硬件规格，不能确认是同一型号。没有并进 BD-VPBJ-445。"),
    pending("SEC-01161", BD, "BD-VPBJ-445", VPBJ_445,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-445。打开后的瀚科商城列表页写出蓝盾 BD-VPBJ-445防火墙（不含纯软件防火墙）和报价，没有硬件规格，不能当三方规格写入。没有并进 BD-VPBJ-440。"),
    pending("SEC-01162", BD, "BD-VPBJ-4500", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-4500。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-4505。"),
    pending("SEC-01163", BD, "BD-VPBJ-4505", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-4505。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-4500。"),
    pending("SEC-01164", BD, "BD-VPBJ-6600", SANGFOR_6600,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-6600。打开后的比特网参数页写出深信服 VPBJ-6600，厂商不是蓝盾，不能抄到该型号，也不能改厂商名。没有并进 BD-VPBJ-6605。"),
    pending("SEC-01165", BD, "BD-VPBJ-6605", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-6605。相近页写出深信服 VPBJ-6600，不能确认是同一型号。没有并进 BD-VPBJ-6600。"),
    pending("SEC-01166", BD, "BD-VPBJ-8800", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-8800。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-8805。"),
    pending("SEC-01167", BD, "BD-VPBJ-8805", BD_FW,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-8805。相近商城页写出其他 BD-VPBJ 型号和报价，没有硬件规格。没有并进 BD-VPBJ-8800。"),
    pending("SEC-01168", BD, "BD-VPBJ-9200", VPBJ_9200,
            "官网现站打不开。打开后的官网存档防火墙页没有写出 BD-VPBJ-9200。打开后的瀚科商城列表页写出蓝盾 BD-VPBJ-9200防火墙（不含纯软件防火墙）和报价，没有硬件规格，不能当三方规格写入。没有并进其他 BD-VPBJ 型号。"),
    pending("SEC-01169", BD, "BD-VPN-BJ10", BD_VPN,
            "官网现站打不开。打开后的官网存档蓝盾VPN安全网关页没有写出 BD-VPN-BJ10。IPv6 认证页写出 BD-VPN 系列，没有该硬件型号。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ20。"),
    pending("SEC-01170", BD, "BD-VPN-BJ20", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-BJ20。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ10 或 BD-VPN-BJ30。"),
    pending("SEC-01171", BD, "BD-VPN-BJ30", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-BJ30。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ20 或 BD-VPN-BJ40。"),
    pending("SEC-01172", BD, "BD-VPN-BJ40", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-BJ40。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ30 或 BD-VPN-BJ50。"),
    pending("SEC-01173", BD, "BD-VPN-BJ50", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-BJ50。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ40 或 BD-VPN-BJ60。"),
    pending("SEC-01174", BD, "BD-VPN-BJ60", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-BJ60。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ50 或 BD-VPN-BJ70。"),
    pending("SEC-01175", BD, "BD-VPN-BJ70", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-BJ70。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ60 或 BD-VPN-BJ80。"),
    pending("SEC-01176", BD, "BD-VPN-BJ80", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-BJ80。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ70 或 BD-VPN-BJ90。"),
    pending("SEC-01177", BD, "BD-VPN-BJ90", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-BJ90。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ80 或 BD-VPN-BJ91。"),
    pending("SEC-01178", BD, "BD-VPN-BJ91", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-BJ91。没有把系列页参数抄到该型号。没有并进 BD-VPN-BJ90。"),
    pending("SEC-01179", BD, "BD-VPN-CMS4000", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-CMS4000。没有把系列页参数抄到该型号。没有并进 BD-VPN-CMS6000。"),
    pending("SEC-01180", BD, "BD-VPN-CMS6000", BD_VPN,
            "官网现站打不开。打开后的官网存档 VPN 页没有写出 BD-VPN-CMS6000。没有把系列页参数抄到该型号。没有并进 BD-VPN-CMS4000。"),
    pending("SEC-01181", BD, "BD-WAF-G4000", BD_WAF,
            "官网现站打不开。打开后的官网存档蓝盾Web 应用防护系统页写出 BD-WAF，没有写出 BD-WAF-G4000。测评公告写出 BD-WAF V1.0 系列，不能当三方规格写入。没有把系列页参数抄到该型号。没有并进 BD-WAF-G4500。"),
    pending("SEC-01182", BD, "BD-WAF-G4500", BD_WAF,
            "官网现站打不开。打开后的官网存档 WAF 页写出 BD-WAF，没有写出 BD-WAF-G4500。没有把系列页参数抄到该型号。没有并进 BD-WAF-G4000。"),
    pending("SEC-01183", BD, "BD-WEBGUARD-M-10", BD_WEB,
            "官网现站打不开。打开后的官网存档蓝盾网页防篡改保护系统页没有写出 BD-WEBGUARD-M-10。打开后的第三方页写出 BD_WebGuard 和 BD-WebGuard，没有写出库内整串，也不能确认是同一硬件型号。没有把系列页参数抄到该型号。"),
    pending("SEC-01184", MD, "MDG-2000", HAVST,
            "打开后的官网 maildata.cn 首页和邮件安全网关页没有写出 MDG-2000。打开后的英文入口 spam.tpk.com 是登录页，没有写出 MDG-2000。打开后的华维数通页写出 MDG-2000，但同一页 X86 版和国产信创版的处理器、存储容量、电源规格对不上。信亦宏达和铭冠网页打开后没有写出 MDG-2000。官网没有规格、只靠三方时，同一栏对不上，整条待核。没有并进 MDG-8000。没有把系列页参数抄到该型号。"),
    pending("SEC-01185", MD, "MDG-8000", HAVST,
            "打开后的官网邮件安全网关页没有写出 MDG-8000。打开后的华维数通页写出 MDG-8000，但同一页 X86 版和国产信创版的处理器对不上。官网没有规格、只靠三方时，同一栏对不上，整条待核。没有并进 MDG-2000。没有把系列页参数抄到该型号。"),
    pending("SEC-01186", INSPUR, "2000-A150", INSPUR_TQ,
            "打开后的浪潮官网 TQ-2000 系列页技术规格表写出 TQ-2000-A150/A150-R，固定端口 6个1G以太网端口，扩展插槽 1，尺寸 4.5 x 43.5 x 36 cm，重量 6 kg。页面没有单独写出库内整串 2000-A150，也没有把 A150 和 A150-R 分成两列。少了 TQ- 前缀属于写法偏差候选，但合并列不能确认就是库内 2000-A150，也不能并进 2000-A150-R。经销商页写出 TQ-2000-A150，不能按三方页改名，也不能把经销商的 1U、单电源补进官网规格。安装手册和配置手册打开后没有写出 2000-A150。英文官网首页没有写出 A150。没有改名，没有抄合并列。"),
    pending("SEC-01187", INSPUR, "2000-A150-R", INSPUR_TQ,
            "打开后的浪潮官网系列页写出 TQ-2000-A150/A150-R，没有单独写出库内整串 2000-A150-R，也没有写出 TQ-2000-A150-R。合并列不能确认就是库内 2000-A150-R。没有并进 2000-A150，也没有并进后面带 S3、S5、X1 后缀的型号。没有改名，没有抄合并列。"),
    pending("SEC-01188", INSPUR, "2000-A150-R-S3BJ", INSPUR_TQ,
            "打开后的浪潮官网系列页、资料页、安装手册和配置手册没有写出 2000-A150-R-S3BJ。相近页只写出 TQ-2000-A150/A150-R，没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-S3BJ 或 2000-A150-R。"),
    pending("SEC-01189", INSPUR, "2000-A150-R-S3JP", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-S3JP。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-S3JP。"),
    pending("SEC-01190", INSPUR, "2000-A150-R-S3ZS", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-S3ZS。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-S3ZS。"),
    pending("SEC-01191", INSPUR, "2000-A150-R-S5BJ", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-S5BJ。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R。"),
    pending("SEC-01192", INSPUR, "2000-A150-R-S5BZ", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-S5BZ。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R。"),
    pending("SEC-01193", INSPUR, "2000-A150-R-S5JP", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-S5JP。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R。"),
    pending("SEC-01194", INSPUR, "2000-A150-R-S5ZS", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-S5ZS。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R。"),
    pending("SEC-01195", INSPUR, "2000-A150-R-X1BJ", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-X1BJ。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R。"),
    pending("SEC-01196", INSPUR, "2000-A150-R-X1BZ", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-X1BZ。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R。"),
    pending("SEC-01197", INSPUR, "2000-A150-R-X1JP", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-X1JP。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R。"),
    pending("SEC-01198", INSPUR, "2000-A150-R-X1ZS", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-R-X1ZS。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R。"),
    pending("SEC-01199", INSPUR, "2000-A150-S3BJ", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-S3BJ。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R-S3BJ 或 2000-A150。"),
    pending("SEC-01200", INSPUR, "2000-A150-S3JP", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-S3JP。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R-S3JP。"),
    pending("SEC-01201", INSPUR, "2000-A150-S3ZS", INSPUR_TQ,
            "打开后的浪潮官网系列页和手册没有写出 2000-A150-S3ZS。相近页没有该后缀整串。没有把 A150 系列参数抄到该型号。没有并进 2000-A150-R-S3ZS。"),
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
    if counts != {"待核": 50}:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "BD-ULtraFW-TG8310" or ROWS[-1]["model"] != "2000-A150-S3ZS":
        raise RuntimeError("models")
    ultra = next(row for row in ROWS if row["standard_id"] == "SEC-01152")
    if ultra["model"] != "BD-ULtraFW-TG8310" or ultra["new_model"] != "BD-ULtraFW-TG8310":
        raise RuntimeError("UltraFW renamed")
    a150 = next(row for row in ROWS if row["standard_id"] == "SEC-01186")
    a150r = next(row for row in ROWS if row["standard_id"] == "SEC-01187")
    if a150["model"] == a150r["model"] or a150["new_model"] != "2000-A150":
        raise RuntimeError("A150 merged")
    s3 = next(row for row in ROWS if row["standard_id"] == "SEC-01199")
    rs3 = next(row for row in ROWS if row["standard_id"] == "SEC-01188")
    if s3["model"] == rs3["model"]:
        raise RuntimeError("S3 merged")
    cms4 = next(row for row in ROWS if row["standard_id"] == "SEC-01179")
    cms6 = next(row for row in ROWS if row["standard_id"] == "SEC-01180")
    if cms4["model"] == cms6["model"]:
        raise RuntimeError("CMS merged")
    for row in ROWS:
        if row["new_model"] != row["model"] or row["alias"]:
            raise RuntimeError(("rename", row["standard_id"]))
        if row["fields"]:
            raise RuntimeError(("unexpected fields", row["standard_id"]))


def check_pdfs() -> None:
    main_dir = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
    for name in KEEP_PDFS:
        path = main_dir / name
        if not path.is_file() or path.read_bytes()[:5] != b"%PDF-":
            raise RuntimeError(("keep pdf", name))


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b23_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    check_pdfs()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47978:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47978, True):
        raise RuntimeError("sequence")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(missing)
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47977).one().model != "BDFW-M1360":
        raise RuntimeError("47977")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47978).one().model != "UPM3010":
        raise RuntimeError("47978")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for standard_id, spec_id in GF6000.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError((standard_id, spec_id))
    if one(db, "SEC-01115").spec_product_id != 47978 or one(db, "SEC-01115").model != "UPM3010":
        raise RuntimeError("UPM3010")
    if one(db, "SEC-01144").spec_product_id != 47977:
        raise RuntimeError("M1360")
    if one(db, "SEC-01126").spec_product_id or one(db, "SEC-01126").model != "CNGate-USG-1000":
        raise RuntimeError("USG-1000")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47978).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01151")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["new_model"] or item.manufacturer != row["brand"] or item.spec_product_id:
            raise RuntimeError(("row", row["standard_id"], item.model, item.spec_product_id))
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01151")).all()
    }
    if after_prior != before_prior:
        raise RuntimeError("prior batches changed")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47978:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47978:
        raise RuntimeError("sequence after")
    db.commit()
    return []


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
    if detail.cell(1101, 2).value != "SEC-01151" or detail.cell(1102, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(250, 2).value != 1101:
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
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], 0, None, row["basis"],
            row["confidence"], row["source_type"], row["source_name"],
            row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 1102 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
    _put(summary, 251, 1, "第二十三批 50 条")
    _put(summary, 252, 1, "窗口 SEC-01152 到 SEC-01201。")
    _put(summary, 253, 1, "完全匹配")
    _put(summary, 253, 2, counts["完全匹配"])
    _put(summary, 254, 1, "系列级参数")
    _put(summary, 254, 2, counts["系列级参数"])
    _put(summary, 255, 1, "三方")
    _put(summary, 255, 2, counts["三方"])
    _put(summary, 256, 1, "仍未找到")
    _put(summary, 256, 2, counts["仍未找到"])
    _put(summary, 257, 1, "待核")
    _put(summary, 257, 2, counts["待核"])
    _put(summary, 258, 1, "并入别名")
    _put(summary, 258, 2, counts["并入别名"])
    _put(summary, 259, 1, "改名")
    _put(summary, 259, 2, counts["写法偏差改名"])
    _put(summary, 260, 1, "新规格号")
    _put(summary, 260, 2, "无")
    _put(summary, 261, 1, "明细结束行")
    _put(summary, 261, 2, 1151)
    if detail.cell(1151, 2).value != "SEC-01201" or detail.cell(1152, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-01201":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-01144":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if params.max_row < param_row - 1:
        raise RuntimeError("param")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1151, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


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

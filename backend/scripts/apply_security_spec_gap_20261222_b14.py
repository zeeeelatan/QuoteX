"""安全库第十四批 50 条补采。窗口 SEC-00686 到 SEC-00735。"""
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
    47866: (26, "PA300"),
    47867: (12, "F5500-24"),
    47868: (11, "V66-7.1EQ"),
    47869: (11, "V66-7.1Q"),
    47870: (7, "V66-6.1"),
    47871: (12, "V66GPQ"),
    47872: (12, "V66PQ"),
    47873: (8, "ICS2000"),
    47874: (8, "ICS3000"),
    47875: (7, "DAC-Blade-AI"),
    47876: (7, "DAC-Blade-S"),
    47877: (12, "Guard3000-GA"),
    47878: (12, "Guard3000-GE"),
    47879: (8, "Guard3000-GE-X"),
    47880: (8, "Guard3000-TA-X"),
    47881: (8, "Guard3000-TM-X"),
    47882: (12, "Guard3000-TS"),
    47883: (14, "IPS2000-GA-E"),
    47884: (14, "IPS2000-GS-E"),
    47885: (15, "IPS2000-MA-N"),
    47886: (15, "IPS2000-MC-N"),
    47887: (15, "IPS2000-ME-N"),
    47888: (15, "IPS2000-MS-N"),
    47889: (14, "IPS2000-TM-E"),
    47890: (12, "Probe3000-GE"),
    47891: (12, "Probe3000-TS"),
    47892: (1, "VPN1000-MS"),
    47893: (3, "VPN1000-ME"),
    47894: (7, "IDS2400-FE1-GE2"),
}
NEUSOFT = "东软/Neusoft"
WEBVPN = "访问控制系统/(WebVPN)V2.0"
FORTINET = "飞塔/Fortinet"
VOLANS = "飞鱼星/VOLANS"
FIBERHOME = "烽火/FiberHome"
KOAL = "格尔软件/KOAL"
AJINCHEN = "冠群金辰/Ajinchen"
ZYXEL = "合勤/ZyXEL"
VPN_ME_ZOL = "https://detail.zol.com.cn/1361/1360050/param.shtml"
VPN_ME_SUNING = "https://product.suning.com/0071619978/12446931923.html"
TAX_URL = "https://www.secrss.com/articles/11162"
JS_SOC = "http://www.ccgp-jiangsu.gov.cn/jiangsu/sjghxy/aqsjsb/27/277cf294cedc44db91df0bf202cb8f80.html"
JS_FW = "http://www.ccgp-jiangsu.gov.cn/jiangsu/sjghxy/fhq/9a/9a4ef15d8cb4400b88e7d449a2a41184.html"
NF1000 = "http://www.adslr.com/product/92.html"
NF3000 = "http://www.adslr.com/product/93.html"
NF5000 = "http://www.adslr.com/product/94.html"
NF500_OFFICIAL = "http://www.adslr.com/product/91.html"
NF500_MALL = "https://www.bjzbkm.com/goods.php?id=278"
SAC200 = "http://www.adslr.com/product/319.html"
SAC200B = "http://www.adslr.com/product/63.html"
SAC50WL = "http://www.adslr.com/product/61.html"
SAC50WL_MALL = "https://www.bjzbkm.com/goods.php?id=338"
RICHCTRL = "https://www.richctrl.com/product/showproduct.php?id=35"
WEBVPN_WP = "https://www.richctrl.com/upload/file/202611/1794740967603371.pdf"
FG100E = "https://www.fortinet.com/content/dam/fortinet/assets/data-sheets/zh_cn/FortiGate_100E_Series.pdf"
KOAL_WP = "https://www.koal.com/download/KOAL-WP-B01-%E6%A0%BC%E5%B0%94%E5%AE%89%E5%85%A8%E8%AE%A4%E8%AF%81%E7%BD%91%E5%85%B3%E9%80%9A%E7%94%A8%E7%89%88%E7%99%BD%E7%9A%AE%E4%B9%A6.pdf"
KOAL_PRODUCTS = "https://www.koal.com/products"
FIBERHOME_ST = "https://www.fiberhome.com/st.html"
KSG_THIRD = "https://shuyeidc.com/wp/142785.html"
KSGV = "http://icnt.com.cn/page36.html?product_id=34"
ZYXEL_QSG = "https://www.zyxel.com/sites/zyxel/files/library/assets/tech-library/quick-sales-guide/qsg_security_2020.pdf"
ZYXEL_MATRIX = "https://www.zyxel.com/library/download/Firewall-Comparison-Matrix.pdf"
ZYXEL_PDF = "Zyxel_qsg_security_2020.pdf"
OLD_NEUSOFT = "https://neteye.neusoft.com/html/20130306/3753135259.html"

WANTED = [f"SEC-{n:05d}" for n in range(686, 736)]


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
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


def official(standard_id, brand, model, url, source_name, fields, basis, disposition, pdf=None):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": disposition, "new_model": model, "alias": None,
        "url": url, "pdf": pdf, "fields": fields, "basis": basis,
        "confidence": None, "source_type": "官网", "source_name": source_name,
    }


ROWS = [
    third(
        "SEC-00686", NEUSOFT, "SOC6000-X7-5330", JS_SOC, "江苏政府采购网",
        [
            ("详细配置和功能模块", "规格", "2U"),
            ("详细配置和功能模块", "硬盘", "4T"),
            ("详细配置和功能模块", "电源", "冗余电源"),
            ("详细配置和功能模块", "接口", "2个千兆电口；1个扩展口"),
            ("当前配置下的功能描述", "功能描述", "EPS≤30000， 300个管理设备授权"),
            ("详细配置和功能模块", "机箱高度", "2U"),
        ],
        "东软旧产品页 https://neteye.neusoft.com/html/20130306/3753135259.html 打开后是 404。现网 NISG 页没有 SOC6000-X7-5330。江苏采购页打开后型号整串是 SOC6000-X7-5330，硬件规格可对上。官网没有该型号规格，按三方写入。页面写了 2U，只写入规格正文机箱高度，不改 rack_units。没有并进上一批的 SOC 6000、SOC 6000（500）或 SOC6000-LA-S5720。",
    ),
    pending("SEC-00687", NEUSOFT, "VPN G1006", TAX_URL,
            "库内型号保留空格。东软旧产品页打开后是 404。华钥至安和智慧城市网 VPN 页打开后是系列介绍，没有 VPN G1006。国税总局成交页只点名 VPN G1006，没有硬件规格表，不能当三方规格写入。没有并进 VPN G306，也没有并进上一批的 NVPN5000 或 NVPN6000。整条待核。"),
    pending("SEC-00688", NEUSOFT, "VPN G306", TAX_URL,
            "库内型号保留空格。打开过的 VPN 系列页没有 VPN G306。国税总局成交页只点名没有硬件规格表。没有并进 VPN G1006，也没有并进 NVPN5000 或 NVPN6000。整条待核。"),
    pending("SEC-00689", NEUSOFT, "WAF7000-S3412 V2.0", JS_FW,
            "库内型号保留空格和 V2.0。江苏防火墙页打开后硬件型号是 WAF7000-X3310、WAF7000-S4500、WAF7000-S5720，没有 WAF7000-S3412 V2.0。溧水区中医院维保公告只点名 WAF7000-S3412，没有硬件规格表。相近页不能确认是本产品。没有并进 WAF7000-S5620。整条待核。"),
    pending("SEC-00690", NEUSOFT, "WAF7000-S5620", JS_FW,
            "江苏防火墙页没有 WAF7000-S5620。安全狗页只写了 WAF7000-S5620 价格，没有硬件规格表。问答帖不写入。相近 WAF7000-S4500、WAF7000-S5720 不能确认是本产品。没有并进 WAF7000-S5620 V2.0。整条待核。"),
    pending("SEC-00691", NEUSOFT, "WAF7000-S5620 V2.0", JS_FW,
            "库内型号保留空格和 V2.0。打开过的江苏防火墙页和价格页都没有 WAF7000-S5620 V2.0 的硬件规格表。没有并进 WAF7000-S5620 或 WAF7000-S782A V2.0。整条待核。"),
    pending("SEC-00692", NEUSOFT, "WAF7000-S782A V2.0", JS_FW,
            "库内型号保留空格和 V2.0。打开过的江苏防火墙页没有 WAF7000-S782A V2.0。国税总局成交页点名的是 WAF7000-G7828，不能确认是本产品。没有并进 WAF7000-S5620 V2.0。整条待核。"),
    pending("SEC-00693", WEBVPN, "ACS-1000", RICHCTRL,
            "厂商名含斜杠，已换写法检索 ACS-1000、访问控制系统、WebVPN。瑞智康诚官网 WebVPN 页和白皮书打开后没有 ACS-1000。日盛商城相近型号是 WebVPN-F-TC。相近页不能确认是本产品。没有并进 ACS-10K、ACS-200、ACS-500、ACS-5K 或 ACS-W-1000。整条待核。"),
    pending("SEC-00694", WEBVPN, "ACS-10K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 ACS-10K。Northamber 页是 Swivel Secure 许可证 ACS-10K，不能确认是本产品。没有并进 ACS-1000 或 ACS-W-10K。整条待核。"),
    pending("SEC-00695", WEBVPN, "ACS-200", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 ACS-200。相近页不能确认是本产品。没有并进 ACS-1000、ACS-500 或 ACS-W-200。整条待核。"),
    pending("SEC-00696", WEBVPN, "ACS-500", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 ACS-500。相近页不能确认是本产品。没有并进 ACS-200、ACS-5K 或 ACS-W-500。整条待核。"),
    pending("SEC-00697", WEBVPN, "ACS-5K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 ACS-5K。相近页不能确认是本产品。没有并进 ACS-500、ACS-10K 或 ACS-W-5K。整条待核。"),
    pending("SEC-00698", WEBVPN, "ACS-W-1000", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 ACS-W-1000。相近页不能确认是本产品。没有并进 ACS-1000、ACS-W-10K、ACS-W-200、ACS-W-500 或 ACS-W-5K。整条待核。"),
    pending("SEC-00699", WEBVPN, "ACS-W-10K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 ACS-W-10K。相近页不能确认是本产品。没有并进 ACS-10K 或 ACS-W-1000。整条待核。"),
    pending("SEC-00700", WEBVPN, "ACS-W-200", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 ACS-W-200。相近页不能确认是本产品。没有并进 ACS-200 或 ACS-W-1000。整条待核。"),
    pending("SEC-00701", WEBVPN, "ACS-W-500", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 ACS-W-500。相近页不能确认是本产品。没有并进 ACS-500 或 ACS-W-1000。整条待核。"),
    pending("SEC-00702", WEBVPN, "ACS-W-5K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 ACS-W-5K。相近页不能确认是本产品。没有并进 ACS-5K 或 ACS-W-1000。整条待核。"),
    pending("SEC-00703", WEBVPN, "WebVPN-10K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 WebVPN-10K。山西医科大学汾阳学院采购结果只点名 webvpn-10K，没有硬件规格表。日盛商城相近型号是 WebVPN-F-TC。相近页不能确认是本产品。没有并进 WebVPN-30K、WebVPN-50K、WebVPN-5K 或 WebVPN-W-10K。整条待核。"),
    pending("SEC-00704", WEBVPN, "WebVPN-30K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 WebVPN-30K。相近页不能确认是本产品。没有并进 WebVPN-10K、WebVPN-50K、WebVPN-5K 或 WebVPN-W-30K。整条待核。"),
    pending("SEC-00705", WEBVPN, "WebVPN-50K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 WebVPN-50K。相近页不能确认是本产品。没有并进 WebVPN-10K、WebVPN-30K、WebVPN-5K 或 WebVPN-W-50K。整条待核。"),
    pending("SEC-00706", WEBVPN, "WebVPN-5K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 WebVPN-5K。相近页不能确认是本产品。没有并进 WebVPN-10K、WebVPN-30K、WebVPN-50K 或 WebVPN-W-5K。整条待核。"),
    pending("SEC-00707", WEBVPN, "WebVPN-W-10K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 WebVPN-W-10K。相近页不能确认是本产品。没有并进 WebVPN-10K、WebVPN-W-30K、WebVPN-W-50K 或 WebVPN-W-5K。整条待核。"),
    pending("SEC-00708", WEBVPN, "WebVPN-W-30K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 WebVPN-W-30K。相近页不能确认是本产品。没有并进 WebVPN-30K 或 WebVPN-W-10K。整条待核。"),
    pending("SEC-00709", WEBVPN, "WebVPN-W-50K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 WebVPN-W-50K。东北农业大学续保公告只点名 WebVPN-W-50K，没有硬件规格表。相近页不能确认是本产品。没有并进 WebVPN-50K 或 WebVPN-W-10K。整条待核。"),
    pending("SEC-00710", WEBVPN, "WebVPN-W-5K", RICHCTRL,
            "打开过的瑞智康诚官网和白皮书没有 WebVPN-W-5K。相近页不能确认是本产品。没有并进 WebVPN-5K 或 WebVPN-W-10K。整条待核。"),
    pending("SEC-00711", FORTINET, "FortiGate IPS 100E", FG100E,
            "库内型号保留空格。飞塔官网中文规格书打开后型号是 FortiGate 100E、101E、100EF 和 140E-POE，没有 FortiGate IPS 100E。相近页不能确认是本产品。没有并进 FortiGate IPS 200E、FortiGate IPS 300E、FortiGate IPS 500E 或 FortiGate IPS 800D，也没有并进 FortiGate 100E。整条待核。"),
    pending("SEC-00712", FORTINET, "FortiGate IPS 200E", FG100E,
            "库内型号保留空格。打开过的飞塔 100E 规格书没有 FortiGate IPS 200E。相近 FortiGate 200E 不能确认是本产品。没有并进 FortiGate IPS 100E 或 FortiGate 200E。整条待核。"),
    pending("SEC-00713", FORTINET, "FortiGate IPS 300E", FG100E,
            "库内型号保留空格。打开过的飞塔规格书没有 FortiGate IPS 300E。相近 FortiGate 300E 不能确认是本产品。没有并进 FortiGate IPS 100E 或 FortiGate 300E。整条待核。"),
    pending("SEC-00714", FORTINET, "FortiGate IPS 500E", FG100E,
            "库内型号保留空格。打开过的飞塔规格书没有 FortiGate IPS 500E。相近 FortiGate 500E 不能确认是本产品。没有并进 FortiGate IPS 100E 或 FortiGate 500E。整条待核。"),
    pending("SEC-00715", FORTINET, "FortiGate IPS 800D", FG100E,
            "库内型号保留空格。打开过的飞塔规格书没有 FortiGate IPS 800D。相近 FortiGate 800D 不能确认是本产品。没有并进 FortiGate IPS 100E 或 FortiGate 800D。整条待核。"),
    pending("SEC-00716", VOLANS, "NF1000", NF1000,
            "飞鱼星官网 NF1000 页打开后型号是 NF1000，硬件参数表接口写 USB2.0*1，同页正文写 1个USB3.0口。同一官网页接口栏对不上，整条待核。没有并进 NF3000、NF500 或 NF5000。"),
    pending("SEC-00717", VOLANS, "NF3000", NF3000,
            "飞鱼星官网 NF3000 页打开后型号是 NF3000，硬件参数表接口写 USB2.0*1，同页正文写 1个USB3.0口。同一官网页接口栏对不上，整条待核。没有并进 NF1000、NF500 或 NF5000。"),
    third(
        "SEC-00718", VOLANS, "NF500", NF500_MALL, "北京政邦科贸有限公司",
        [
            ("硬件参数", "设备型号", "NF500"),
            ("硬件参数", "处理器", "64位多核处理器"),
            ("硬件参数", "内存", "2GB DDRIII"),
            ("硬件参数", "闪存", "4GB EMMC"),
            ("硬件参数", "硬盘", "500GB HDD"),
            ("硬件参数", "接口", "10个千兆自适应 RJ45口；2个独立的千兆光电复用口；USB2.0*1、CONSOLE*1；（标配500GB 硬盘）"),
            ("硬件参数", "典型带机量", "500~1000上网终端"),
            ("硬件参数", "尺寸", "19寸1U (440*263*44mm)"),
            ("硬件参数", "电源电压", "100~240V AC"),
            ("硬件参数", "最大功耗", "≤20W"),
            ("硬件参数", "使用环境", "工作温度：0℃ 到 40℃；存储温度：-40℃ 到 70℃；工作湿度：5% 到 95%RH 不凝结"),
            ("硬件参数", "机箱高度", "1U"),
        ],
        "飞鱼星官网中文 NF500 页打开后标题是 NF500，没有硬件参数表。英文页也没有硬件表。北京政邦科贸页打开后型号整串是 NF500，硬件表可对上。官网没有该型号规格，按三方写入。典型带机量 500~1000 是带机量范围，不是口数范围。页面写了 1U，只写入规格正文机箱高度，不改 rack_units。没有并进 NF1000、NF3000 或 NF5000。",
    ),
    official(
        "SEC-00719", VOLANS, "NF5000", NF5000, "飞鱼星官网",
        [
            ("硬件参数", "设备型号", "NF5000"),
            ("硬件参数", "处理器", "64位多核处理器"),
            ("硬件参数", "内存", "4GB DDRIII"),
            ("硬件参数", "闪存", "4GB EMMC"),
            ("硬件参数", "硬盘", "1TB HDD"),
            ("硬件参数", "接口", "12个千兆自适应RJ45口，12个千兆光电口+2个万兆光口，USB3.0*1 CONSOLLE*1"),
            ("硬件参数", "典型带机量", "5000上网终端"),
            ("硬件参数", "尺寸", "19寸2U（440*263*86mm）"),
            ("硬件参数", "电源电压", "100-240V AC"),
            ("硬件参数", "最大功耗", "≤ 40W"),
            ("硬件参数", "使用环境", "工作温度： 0℃ 到 40℃；存储温度：-40℃ 到 70℃"),
            ("产品介绍", "整机吞吐", "2Gb"),
            ("产品介绍", "防火墙吞吐", "500~1000Mb"),
            ("硬件参数", "机箱高度", "2U"),
        ],
        "飞鱼星官网 NF5000 页打开后型号与库内完全一致，硬件参数表和正文接口都是 USB3.0。防火墙吞吐 500~1000Mb 按原文保留。页面写了 2U，只写入规格正文机箱高度，不改 rack_units。没有并进 NF1000、NF3000 或 NF500。",
        "完全匹配",
    ),
    pending("SEC-00720", VOLANS, "SAC200", SAC200,
            "飞鱼星官网 SAC200 页打开后型号是 SAC200，WAN接口 4/1*GE，LAN接口 1/4*GE。口数是可变范围，整条待核。没有并进 SAC200-A、SAC200-B 或 SAC200-L。"),
    pending("SEC-00721", VOLANS, "SAC200-A", SAC200,
            "打开过的飞鱼星官网 SAC200、SAC200-B、SAC200-10GP 页都没有 SAC200-A。相近页不能确认是本产品。没有并进 SAC200、SAC200-B 或 SAC200-L。整条待核。"),
    pending("SEC-00722", VOLANS, "SAC200-B", SAC200B,
            "飞鱼星官网 SAC200-B 页打开后型号是 SAC200-B，硬件表内存写 2G DDR3，同页正文写 2GBBB DDR2。同一官网页内存栏对不上，整条待核。没有并进 SAC200、SAC200-A 或 SAC200-L。"),
    pending("SEC-00723", VOLANS, "SAC200-L", "http://www.feiyuxing.com.cn/html/ModelList/334.html",
            "飞鱼星教程网页打开后只有 SAC200-L 固件列表，没有硬件规格表。官网 SAC200 页没有 SAC200-L。相近页不能确认是本产品。没有并进 SAC200、SAC200-A 或 SAC200-B。整条待核。"),
    pending("SEC-00724", VOLANS, "SAC50W", SAC50WL,
            "打开过的飞鱼星官网 SAC50W-L 页没有单独的 SAC50W。教程网固件列表是 SAC50W+，不是 SAC50W。相近页不能确认是本产品。没有并进 SAC50W-H、SAC50W-L 或 SAC50W-M。整条待核。"),
    pending("SEC-00725", VOLANS, "SAC50W-H", "http://www.feiyuxing.com.cn/html/ModelList/332.html",
            "飞鱼星教程网页打开后只有 SAC50W-H 固件列表，没有硬件规格表。官网现网页没有 SAC50W-H。相近页不能确认是本产品。没有并进 SAC50W、SAC50W-L 或 SAC50W-M。整条待核。"),
    pending("SEC-00726", VOLANS, "SAC50W-L", SAC50WL,
            "飞鱼星官网 SAC50W-L 页打开后型号是 SAC50W-L，WAN接口 4/2*FE，LAN接口 1/3*FE。口数是可变范围，整条待核。经销商页 WAN 4/1*FE、LAN 1/4*FE，官网已经写出该型号，不用三方覆盖。没有并进 SAC50W、SAC50W-H 或 SAC50W-M。"),
    pending("SEC-00727", VOLANS, "SAC50W-M", "http://www.feiyuxing.com.cn/html/ModelList/331.html",
            "飞鱼星教程网页打开后只有 SAC50W-M 固件列表，没有硬件规格表。官网现网页没有 SAC50W-M。相近页不能确认是本产品。没有并进 SAC50W、SAC50W-H 或 SAC50W-L。整条待核。"),
    pending("SEC-00728", FIBERHOME, "Fengine FSG10000-AS", FIBERHOME_ST,
            "库内型号保留空格。烽火官网数通页打开后没有 Fengine FSG10000-AS。第三方产品册打开后型号是 FSG10000-F、FSG10000-G、FSG10000-T、FSG10000-X2/X4/X10，没有 FSG10000-AS。相近页不能确认是本产品。整条待核。"),
    pending("SEC-00729", KOAL, "L3600-S", KOAL_PRODUCTS,
            "格尔官网产品页打开后是系列介绍，没有 L3600-S。白皮书下载地址现在是 404，先前打开过的白皮书硬件列是 E-2010、E-2020、E-2040、G-4020、G-4040，没有 L3600-S。相近页不能确认是本产品。整条待核。"),
    pending("SEC-00730", KOAL, "SRJ1505", KOAL_WP,
            "格尔白皮书打开后正文点名商用密码产品 SRJ1505，硬件选购表是 E-2010 等型号，没有 SRJ1505 自己的硬件列。密评页型号是 SRJ1505-G 7.0，没有硬件规格表。相近页不能确认是本产品。整条待核。"),
    pending("SEC-00731", AJINCHEN, "KSG-M100", KSG_THIRD,
            "冠群金辰官网 kill.com.cn 打开失败。树叶云页打开后系列表型号是 KSG-M 100，不是库内整串 KSG-M100。三方页不能按空格改名。可扩展光口 ≤ 4 个是可变范围。相近页不能确认是本产品。没有并进 KSG-M3000、KSG-M500 或 KSG-V 5000。整条待核。"),
    pending("SEC-00732", AJINCHEN, "KSG-M3000", KSG_THIRD,
            "打开过的树叶云系列表型号是 KSG-M 3000，不是库内整串 KSG-M3000。三方页不能按空格改名。可扩展光口 ≤ 4 个是可变范围。没有并进 KSG-M100、KSG-M500 或 KSG-V 5000。整条待核。"),
    pending("SEC-00733", AJINCHEN, "KSG-M500", KSG_THIRD,
            "打开过的树叶云系列表型号是 KSG-M 500，不是库内整串 KSG-M500。三方页不能按空格改名。可扩展光口 ≤ 4 个是可变范围。没有并进 KSG-M100、KSG-M3000 或 KSG-V 5000。整条待核。"),
    pending("SEC-00734", AJINCHEN, "KSG-V 5000", KSGV,
            "库内型号保留空格，没有自行删掉空格。创想世纪页打开后型号是 KSGV5000（8842），不是 KSG-V 5000。病毒应急中心检验结果型号是 KSGV5000/V3.1，没有硬件规格表。三方页不能改名。相近页不能确认是本产品。没有并进 KSG-M100、KSG-M3000 或 KSG-M500。整条待核。"),
    official(
        "SEC-00735", ZYXEL, "USG110", ZYXEL_QSG, "Zyxel",
        [
            ("Hardware Specifications", "Interfaces", "4 x LAN/DMZ, 2 x WAN, 1 x OPT"),
            ("Hardware Specifications", "USB ports", "2"),
            ("Hardware Specifications", "Console port", "Yes (DB9)"),
            ("Hardware Specifications", "Rack-mountable", "Yes"),
            ("Hardware Specifications", "Fanless", "-"),
            ("System Capacity & Performance", "SPI firewall throughput (Mbps)", "1,600"),
            ("System Capacity & Performance", "VPN throughput (Mbps)", "400"),
            ("System Capacity & Performance", "IDP throughput (Mbps)", "590"),
            ("System Capacity & Performance", "AV throughput (Mbps)", "450"),
            ("System Capacity & Performance", "UTM throughput (AV and IDP)", "450"),
            ("System Capacity & Performance", "Max. TCP concurrent sessions", "150,000"),
            ("System Capacity & Performance", "Max. concurrent IPSec VPN tunnels", "100"),
            ("System Capacity & Performance", "Concurrent SSL VPN users (default/max.)", "25/150"),
            ("System Capacity & Performance", "VLAN interface", "16"),
            ("System Capacity & Performance", "Concurrent devices logins (default/max.)", "200/300"),
            ("Speedtest Performance", "SPI firewall throughput (Mbps)", "900"),
            ("WLAN Management", "Managed AP number (default/max.)", "2/34"),
            ("WLAN Management", "Recommend max. AP in 1 AP Group", "20"),
            ("Security Service", "Anti-Virus (AV)", "Yes"),
            ("Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol", "Yes"),
            ("Security Service", "Anti-Spam", "Yes"),
            ("Security Service", "Content Filtering (CF 2.0)", "Yes"),
            ("Security Service", "SecuReporter Premium", "Yes"),
            ("Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
            ("Key Features", "SSL (HTTPS) Inspection", "Yes"),
            ("Key Features", "2-Factor Authentication", "Yes"),
            ("Key Features", "Hotspot Management", "Yes"),
            ("Key Features", "Ticket printer support/Support Q'ty (max.)", "Yes (SP350E)/10"),
            ("Key Features", "Microsoft Azure", "Yes"),
            ("Key Features", "Amazon VPC", "Yes"),
            ("Key Features", "Facebook WiFi", "Yes"),
            ("Key Features", "Device HA Pro", "Yes"),
            ("Key Features", "Link Aggregation (LAG)", "-"),
            ("Power Requirements", "Power input", "12 V DC, 3.33 A max."),
            ("Power Requirements", "Max. power consumption (watt)", "37.0"),
            ("Power Requirements", "Heat dissipation (BTU/hr)", "126.25"),
            ("Physical Specifications", "Dimensions (WxDxH)(mm/in.)", "300 x 188 x 44/ 11.81 x 7.4 x 1.73"),
            ("Physical Specifications", "Weight (kg/lb.)", "2/4.4"),
            ("Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "351 x 149 x 243/ 13.82 x 5.98 x 9.65"),
            ("Physical Specifications", "Packing Weight (kg/lb.)", "3.264/7.20"),
            ("Physical Specifications", "Included accessories", "Power adapter；Power cord；Rack mounting kit"),
            ("Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
            ("Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
            ("Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
            ("Environmental Specifications", "Storage Humidity", "10% to 90%(non-condensing)"),
            ("Certifications", "MTBF (hr)", "787,109.3"),
            ("Certifications", "EMC", "FCC Part 15 (Class A), CE EMC (Class A), C-Tick (Class A), BSMI"),
            ("Certifications", "Safety", "LVD (EN60950-1), BSMI"),
        ],
        "合勤官网 Quick Sales Guide Security 2020 PDF 已下载并用 pdftotext 打开。系列表 Model 行出现 USG110，只抄 USG110 列。EZ Mode 在该 PDF 写 Yes，在 Firewall-Comparison-Matrix 写 -，这一栏不写入。页面没有写 U 或 RU，不补机箱高度，也不改 rack_units。PDF 已放入附件库。",
        "系列级参数",
        ZYXEL_PDF,
    ),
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
    expected = {"三方": 2, "完全匹配": 1, "系列级参数": 1, "待核": 46}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != ["SEC-00686", "SEC-00718", "SEC-00719", "SEC-00735"]:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "SOC6000-X7-5330" or ROWS[48]["model"] != "KSG-V 5000":
        raise RuntimeError("models")
    if ROWS[49]["pdf"] != ZYXEL_PDF:
        raise RuntimeError("pdf")
    pdf = ROOT / "data" / "device_specs" / "pdfs" / ZYXEL_PDF
    if not pdf.is_file() or pdf.read_bytes()[:5] != b"%PDF-":
        raise RuntimeError("pdf missing")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b14_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47894:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47894, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in GUARD_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError((spec_id, product.field_count, product.model))
    spec_591 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47893).one()
    if VPN_ME_ZOL not in (spec_591.page_url or "") or VPN_ME_SUNING not in (spec_591.page_url or ""):
        raise RuntimeError(("47893 page_url", spec_591.page_url))
    fields_591 = {
        row.field_name: row.field_value
        for row in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47893).all()
    }
    if fields_591.get("接口") != "8个千兆电口+2个千兆光口":
        raise RuntimeError(fields_591)
    if fields_591.get("产品尺寸") != "40*263*44毫米":
        raise RuntimeError(fields_591)
    if fields_591.get("净重量（不含外包装）") != "3.45千克":
        raise RuntimeError(fields_591)
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47894).all()
    }
    before_b13 = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00636", "SEC-00685")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47895
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official_row = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-14",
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
        if official_row:
            item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    expected_ids = [47895, 47896, 47897, 47898]
    if new_ids != expected_ids:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47898, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for row in ROWS:
        item = one(db, row["standard_id"])
        if (item.original_price, item.template_id) != before_price[row["standard_id"]]:
            raise RuntimeError(("price", row["standard_id"]))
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
    after_b13 = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00636", "SEC-00685")).all()
    }
    if after_b13 != before_b13:
        raise RuntimeError("batch 13 changed")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    spec_591 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47893).one()
    if VPN_ME_ZOL not in (spec_591.page_url or "") or VPN_ME_SUNING not in (spec_591.page_url or ""):
        raise RuntimeError(("47893 page_url after", spec_591.page_url))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47898:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47898:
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
    if detail.cell(651, 2).value != "SEC-00685" or detail.cell(652, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47895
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
            _put(detail, 652 + offset, col, value)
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
    _put(summary, 151, 1, "第十四批 50 条")
    _put(summary, 152, 1, "窗口 SEC-00686 到 SEC-00735。")
    _put(summary, 153, 1, "完全匹配")
    _put(summary, 153, 2, counts["完全匹配"])
    _put(summary, 154, 1, "系列级参数")
    _put(summary, 154, 2, counts["系列级参数"])
    _put(summary, 155, 1, "三方")
    _put(summary, 155, 2, counts["三方"])
    _put(summary, 156, 1, "仍未找到")
    _put(summary, 156, 2, counts["仍未找到"])
    _put(summary, 157, 1, "待核")
    _put(summary, 157, 2, counts["待核"])
    _put(summary, 158, 1, "并入别名")
    _put(summary, 158, 2, counts["并入别名"])
    _put(summary, 159, 1, "改名")
    _put(summary, 159, 2, counts["写法偏差改名"])
    _put(summary, 160, 1, "新规格号")
    _put(summary, 160, 2, "47895-47898")
    _put(summary, 161, 1, "明细结束行")
    _put(summary, 161, 2, 701)
    if detail.cell(701, 2).value != "SEC-00735" or detail.cell(702, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00734":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00718":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != [47895, 47896, 47897, 47898]:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 701, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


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

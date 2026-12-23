"""安全库第十二批 50 条补采。窗口 SEC-00586 到 SEC-00635。"""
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
}
DPTECH = "迪普/Dptech"
DCC = "迪思/DCC"
DINSTAR = "鼎信通达/DINSTAR"
NEUSOFT = "东软/Neusoft"

VPN_2022_URL = "https://www.dptech.com/uploadfile/2022/0429/20220429110840607.pdf"
VPN_ME_ZOL = "https://detail.zol.com.cn/1361/1360050/param.shtml"
VPN_ME_SUNING = "https://product.suning.com/0071619978/12446931923.html"
VPN_GA = "https://www.secrss.com/articles/11162"
DCC_YUN = "https://www.yun88.com/product/7157.html"
DCC_BAIKE = "https://baike.baidu.com/item/DCC/15221774"
DCC_86175 = "https://www.86175.com/product/show-1032457.html"
MTG_URL = "https://www.dinstar.cn/product/digital-voip-gateway/569.html"
TAX_URL = "https://www.secrss.com/articles/11162"
JS_URL = "http://www.ccgp-jiangsu.gov.cn/jiangsu/sjghxy/aqsjsb/27/277cf294cedc44db91df0bf202cb8f80.html"
NABH_XC = "https://ckey-neteye.cn/products/NABH-XC"
IDS2400_URL = "http://www.myprice.com.cn/manu/front/productdetail_1164_0_98998.html"
IDS2400_PARAM = "http://product.myprice.com.cn/products/params_98998.html"
IDS2050_URL = "http://www.myprice.com.cn/manu/front/productdetail_1164_0_299949.html"
IDS2100_URL = "http://www.myprice.com.cn/manu/front/productdetail_1164_0_232462.html"
IDS2200_URL = "http://product.myprice.com.cn/products/params_99001.html"
IDS2300_URL = "http://product.myprice.com.cn/products/params_99000.html"
IDS_NEWS = "https://neteye.neusoft.com/html/20040610/3721000000.html"
NISG_URL = "https://ckey-neteye.cn/products/NISG-IPS"

WANTED = [f"SEC-{n:05d}" for n in range(586, 636)]


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def third(standard_id, brand, model, url, field_rows, basis, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "三方", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": field_rows, "basis": basis,
        "confidence": "低", "source_type": "三方", "source_name": source_name,
    }


VPN_ME = [
    ("配置参数", "接口", "8个千兆电口+2个千兆光口"),
    ("规格", "产品尺寸", "40*263*44毫米"),
    ("规格", "净重量（不含外包装）", "3.45千克"),
]
IDS2400 = [
    ("产品介绍", "语言版本", "中文"),
    ("产品介绍", "简单描述", "安全管理中心启动后，手动加入可安全检测的目标主机。主要有九类功能：网络攻击与入侵检测功能、入侵实时报警功能、网络分布管理、名单快速查看功能、入侵切断连接的功能、主机信息查看功能、系统日志管理功能、身份认证与控制功能、防火墙等设备互动等。"),
    ("系统要求", "适用硬件环境", "4U入侵检测设备1套，千兆网络环境，或复杂百兆环境"),
    ("系统要求", "适用软件环境", "网络传感器：Unix；管理控制台：Windows 2000，Windows NT，Windows XP"),
    ("系统要求", "版本号", "2.2"),
    ("系统要求", "版本类型", "网络版"),
    ("硬件规格", "机箱高度", "4U"),
]

ROWS = [
    pending("SEC-00586", DPTECH, "VPN 1000-TS", VPN_2022_URL,
            "官网 2022 彩页产品系列写的是 VPN1000-TS-X，没有 VPN1000-TS 或 VPN 1000-TS。功能价值表没有本型号列。相近 VPN1000-TS-X 不能确认是本产品。没有并进 VPN1000-TS-X、VPN1000-MS、VPN 1000-TA 或 VPN 1000-TM。整条待核。"),
    pending("SEC-00587", DPTECH, "VPN1000-GA", VPN_2022_URL,
            "官网 2022 彩页产品系列写的是 VPN1000-GA-X，没有 VPN1000-GA。国税总局成交页只点名 VPN1000-GA，没有硬件规格表，不能当三方规格写入。相近 VPN1000-GA-X 不能确认是本产品。没有并进 VPN1000-GA-X。整条待核。"),
    pending("SEC-00588", DPTECH, "VPN1000-GC", VPN_2022_URL,
            "官网 2022 彩页产品系列有 VPN1000-GC，但功能价值表没有本型号列，也没有写明适用于本型号的通栏。没有打开到对得上 VPN1000-GC 的三方硬件页。国税总局成交页只点名没有硬件规格表。没有并进 VPN1000-GM 或 VPN1000-GS-E。整条待核。"),
    pending("SEC-00589", DPTECH, "VPN1000-GM", VPN_2022_URL,
            "官网 2022 彩页产品系列有 VPN1000-GM，但功能价值表没有本型号列。相近 VPN1000-GM-X 不能确认是本产品。没有打开到对得上 VPN1000-GM 的三方硬件页。没有并进 VPN1000-GC 或 VPN1000-GS-E。整条待核。"),
    pending("SEC-00590", DPTECH, "VPN1000-GS-E", VPN_2022_URL,
            "官网 2022 彩页产品系列有 VPN1000-GS-E，但功能价值表没有本型号列。苏宁页写的是 VPN1000-GS-X，不能确认是本产品。没有并进 VPN1000-GC 或 VPN1000-GM。整条待核。"),
    third("SEC-00591", DPTECH, "VPN1000-ME", VPN_ME_ZOL, VPN_ME,
          "官网 2022 彩页产品系列有 VPN1000-ME，没有该型号硬件列。功能价值表没有写明只适用于本型号，不抄。ZOL 参数页打开后正文是迪普科技VPN1000-ME，接口是 8个千兆电口+2个千兆光口。苏宁页打开后型号是 VPN1000-ME，产品尺寸 40*263*44毫米，净重量 3.45千克。两份三方同一栏没有对不上。44毫米没有写成 U，没有改 rack_units。来源标三方、低置信。没有并进 VPN1000-MS。",
          "中关村在线"),
    pending("SEC-00592", DCC, "DCC-A10P", DCC_YUN,
            "迪思官网 dcctime.com 返回 500，dcctime.cn 证书过期后返回 403，没有打开到型号页。云巴巴、百度百科和仪器网页打开后是迪思 DCC 平台介绍，正文没有 DCC-A10P。相近页不能确认是本产品。没有并进 DCC-B00P 或其它 DCC 后缀。整条待核。"),
    pending("SEC-00593", DCC, "DCC-B00P", DCC_YUN,
            "打开过的迪思 DCC 平台页没有 DCC-B00P。官网页面没有打开到正文。相近页不能确认是本产品。没有并进 DCC-A10P 或其它 DCC 后缀。整条待核。"),
    pending("SEC-00594", DCC, "DCC-B04C", DCC_BAIKE,
            "打开过的迪思 DCC 平台页和百科没有 DCC-B04C。相近页不能确认是本产品。没有并进 DCC-B04E、DCC-B04M、DCC-B04P 或 DCC-B04S。整条待核。"),
    pending("SEC-00595", DCC, "DCC-B04E", DCC_BAIKE,
            "打开过的迪思 DCC 平台页和百科没有 DCC-B04E。相近页不能确认是本产品。没有并进 DCC-B04C、DCC-B04M、DCC-B04P 或 DCC-B04S。整条待核。"),
    pending("SEC-00596", DCC, "DCC-B04M", DCC_86175,
            "仪器网迪思回溯页打开后没有 DCC-B04M。相近页不能确认是本产品。没有并进 DCC-B04C、DCC-B04E、DCC-B04P 或 DCC-B04S。整条待核。"),
    pending("SEC-00597", DCC, "DCC-B04P", DCC_86175,
            "打开过的迪思页没有 DCC-B04P。相近页不能确认是本产品。没有并进 DCC-B04C、DCC-B04E、DCC-B04M 或 DCC-B04S。整条待核。"),
    pending("SEC-00598", DCC, "DCC-B04S", DCC_YUN,
            "打开过的迪思 DCC 平台页没有 DCC-B04S。相近页不能确认是本产品。没有并进 DCC-B04C、DCC-B04E、DCC-B04M 或 DCC-B04P。整条待核。"),
    pending("SEC-00599", DCC, "DCC-B20P", DCC_YUN,
            "打开过的迪思 DCC 平台页没有 DCC-B20P。相近页不能确认是本产品。没有并进 DCC-X100P。整条待核。"),
    pending("SEC-00600", DCC, "DCC-X100P", DCC_YUN,
            "打开过的迪思 DCC 平台页没有 DCC-X100P。相近页不能确认是本产品。没有并进 DCC-B20P。整条待核。"),
    pending("SEC-00601", DINSTAR, "MTG3000", MTG_URL,
            "鼎信通达官网产品页打开后型号是 MTG3000，正文写 2U高度、最多63个E1、每个模块支持16 E1、DTU模块最多4块，标题写 32-64×E1。口数是可变范围，整条待核。用户手册检索到的 PDF 地址打开后是 404，检索摘要不能当结论。没有改 rack_units。"),
    pending("SEC-00602", NEUSOFT, "ESM2000-G6624", TAX_URL,
            "东软官网现网页没有打开到 ESM2000-G6624 规格。国税总局成交页只点名 ESM2000-G6624，没有硬件规格表，不能当三方规格写入。相近 ESM 页面不能确认是本产品。没有并进 ESM2000-G8120、ESM2000-G812A、ESM2000-S8120 或 ESM2000-S6624。整条待核。"),
    pending("SEC-00603", NEUSOFT, "ESM2000-G8120", TAX_URL,
            "官网没有打开到 ESM2000-G8120 规格。采购页只点名没有硬件规格表。没有并进 ESM2000-G6624、ESM2000-G812A、ESM2000-S8120 或 ESM2000-S6624。整条待核。"),
    pending("SEC-00604", NEUSOFT, "ESM2000-G812A", TAX_URL,
            "官网没有打开到 ESM2000-G812A 规格。采购页只点名没有硬件规格表。没有并进 ESM2000-G6624、ESM2000-G8120、ESM2000-S8120 或 ESM2000-S6624。整条待核。"),
    pending("SEC-00605", NEUSOFT, "ESM2000-S8120", TAX_URL,
            "官网没有打开到 ESM2000-S8120 规格。相近 ESM2000 页面不能确认是本产品。没有并进 ESM2000-G6624、ESM2000-G8120、ESM2000-G812A 或 ESM2000-S6624。整条待核。"),
    pending("SEC-00606", NEUSOFT, "ESM7000-S5310", TAX_URL,
            "官网没有打开到 ESM7000-S5310 规格。相近 ESM 页面不能确认是本产品。没有并进 ESM2000 各后缀。整条待核。"),
    third("SEC-00607", NEUSOFT, "IDS2400-FE1-GE2", IDS2400_URL, IDS2400,
          "东软官网 2004 新闻地址打开后是 404，检索摘要不能当结论。MyPrice 产品页和参数页打开后正文是东软 NetEye IDS2400-FE1-GE2，适用硬件环境写 4U入侵检测设备1套，千兆网络环境，或复杂百兆环境。两页同一栏一致。4U 只写入规格正文机箱高度，没有改 rack_units。来源标三方、低置信。没有并进 IDS 2400、IDS2400-FE1-GE1 或 IDS2200-G21。",
          "MyPrice价格网"),
    pending("SEC-00608", NEUSOFT, "IDS2200-G21", TAX_URL,
            "国税总局成交页只点名 IDS2200-G21，没有硬件规格表，不能当三方规格写入。官网没有打开到本型号规格。相近 IDS2200 页面不能确认是本产品。没有并进 IDS2200-G23、IDS2200-G24、IDS 2200 或 IDS V2.2 IDS 2200。整条待核。"),
    pending("SEC-00609", NEUSOFT, "IDS2200-G23", TAX_URL,
            "国税总局成交页只点名 IDS2200-G23，没有硬件规格表。没有并进 IDS2200-G21、IDS2200-G24、IDS 2200 或 IDS V2.2 IDS 2200。整条待核。"),
    pending("SEC-00610", NEUSOFT, "IDS2200-G24", TAX_URL,
            "国税总局成交页只点名 IDS2200-G24，没有硬件规格表。没有并进 IDS2200-G21、IDS2200-G23、IDS 2200 或 IDS V2.2 IDS 2200。整条待核。"),
    pending("SEC-00611", NEUSOFT, "NABH7000-G3510", TAX_URL,
            "国税总局成交页只点名 NABH7000-G3510，没有硬件规格表。江苏采购页硬件是 NABH7000-SZ120 等相近型号，不能确认是本产品。没有并进 NABH7000-S3510 或其它 NABH7000 后缀。整条待核。"),
    pending("SEC-00612", NEUSOFT, "NABH7000-G5120", TAX_URL,
            "国税总局成交页只点名 NABH7000-G5120，没有硬件规格表。相近 NABH7000-SZ 型号不能确认是本产品。没有并进其它 NABH7000 后缀。整条待核。"),
    pending("SEC-00613", NEUSOFT, "NABH7000-G5320", TAX_URL,
            "国税总局成交页只点名 NABH7000-G5320，没有硬件规格表。相近 NABH7000 页面不能确认是本产品。没有并进其它 NABH7000 后缀。整条待核。"),
    pending("SEC-00614", NEUSOFT, "NABH7000-S3510", JS_URL,
            "江苏采购页打开后硬件型号是 NABH7000-SZ120、SZ220、SZ520、SZ530，没有 NABH7000-S3510。相近页不能确认是本产品。没有并进 NABH7000-G3510 或其它 NABH7000 后缀。整条待核。"),
    pending("SEC-00615", NEUSOFT, "NABH7000-S5120", JS_URL,
            "江苏采购页没有 NABH7000-S5120。相近 NABH7000-SZ 型号不能确认是本产品。没有并进其它 NABH7000 后缀。整条待核。"),
    pending("SEC-00616", NEUSOFT, "NABH7000-S5320", JS_URL,
            "江苏采购页没有 NABH7000-S5320。相近页不能确认是本产品。没有并进其它 NABH7000 后缀。整条待核。"),
    pending("SEC-00617", NEUSOFT, "NABH7000-S5520", NABH_XC,
            "华钥至安 NABH 页打开后是系列介绍，没有 NABH7000-S5520。相近页不能确认是本产品。没有并进其它 NABH7000 后缀。整条待核。"),
    pending("SEC-00618", NEUSOFT, "NABH7000-S7720", NABH_XC,
            "打开过的 NABH 系列页没有 NABH7000-S7720。相近页不能确认是本产品。没有并进其它 NABH7000 后缀。整条待核。"),
    pending("SEC-00619", NEUSOFT, "NDBA7000- S9120", JS_URL,
            "库内型号连字符后有空格，没有自行删掉空格。江苏采购页硬件型号是 NDBA7000-S1120 和 NDBA7000-S2150，没有 NDBA7000- S9120 或 NDBA7000-S9120。相近页不能确认是本产品。没有并进 NDBA7000-S5310 或 NDBA7000-S7520。整条待核。"),
    pending("SEC-00620", NEUSOFT, "NDBA7000-G5310", JS_URL,
            "江苏采购页没有 NDBA7000-G5310。相近 NDBA7000-S1120 不能确认是本产品。没有并进 NDBA7000-S5310。整条待核。"),
    pending("SEC-00621", NEUSOFT, "NDBA7000-G7520", JS_URL,
            "江苏采购页没有 NDBA7000-G7520。相近页不能确认是本产品。没有并进 NDBA7000-S7520。整条待核。"),
    pending("SEC-00622", NEUSOFT, "NDBA7000-S5310", JS_URL,
            "江苏采购页硬件型号是 NDBA7000-S1120 和 NDBA7000-S2150，没有 NDBA7000-S5310。相近页不能确认是本产品。没有并进 NDBA7000-G5310 或 NDBA7000- S9120。整条待核。"),
    pending("SEC-00623", NEUSOFT, "NDBA7000-S7520", JS_URL,
            "江苏采购页没有 NDBA7000-S7520。相近页不能确认是本产品。没有并进 NDBA7000-G7520 或 NDBA7000-S5310。整条待核。"),
    pending("SEC-00624", NEUSOFT, "ESM2000-S6624", TAX_URL,
            "官网没有打开到 ESM2000-S6624 规格。相近 ESM2000 页面不能确认是本产品。没有并进 ESM2000-G6624、ESM2000-G8120、ESM2000-G812A 或 ESM2000-S8120。整条待核。"),
    pending("SEC-00625", NEUSOFT, "IDS 2050", IDS2050_URL,
            "东软 2004 新闻地址打开后是 404。MyPrice 打开后型号是 IDS2050-FE2，没有 IDS 2050。相近页不能确认是本产品。没有并进 IDS 2100、IDS 2200、IDS 2300 或 IDS 2400。整条待核。"),
    pending("SEC-00626", NEUSOFT, "IDS 2100", IDS2100_URL,
            "MyPrice 打开后型号是 IDS2100-FE2，没有 IDS 2100。相近页不能确认是本产品。没有并进 IDS 2050、IDS 2200、IDS 2300 或 IDS 2400。整条待核。"),
    pending("SEC-00627", NEUSOFT, "IDS 2200", IDS2200_URL,
            "MyPrice 参数页打开后型号是 IDS2200-FE1-XE2，没有 IDS 2200。相近页不能确认是本产品。没有并进 IDS V2.2 IDS 2200、IDS2200-G21、IDS 2050、IDS 2100、IDS 2300 或 IDS 2400。整条待核。"),
    pending("SEC-00628", NEUSOFT, "IDS 2300", IDS2300_URL,
            "MyPrice 参数页打开后型号是 IDS2300-FE1-GE1，没有 IDS 2300。相近页不能确认是本产品。没有并进 IDS 2050、IDS 2100、IDS 2200 或 IDS 2400。整条待核。"),
    pending("SEC-00629", NEUSOFT, "IDS 2400", IDS2400_URL,
            "MyPrice 打开后型号是 IDS2400-FE1-GE2，没有 IDS 2400。相近页不能确认是本产品。没有并进 IDS2400-FE1-GE2、IDS 2050、IDS 2100、IDS 2200 或 IDS 2300。整条待核。"),
    pending("SEC-00630", NEUSOFT, "IDS V2.2 IDS 2200", IDS_NEWS,
            "东软 2004 新闻地址打开后是 404，检索摘要不能当结论。打开过的 MyPrice 页型号是 IDS2200-FE1-XE2，没有 IDS V2.2 IDS 2200。相近页不能确认是本产品。没有并进 IDS 2200。整条待核。"),
    pending("SEC-00631", NEUSOFT, "NIBC6000-S5620", TAX_URL,
            "国税总局成交页点名的是 NIBC6000-G5620，没有 NIBC6000-S5620，也没有硬件规格表。相近页不能确认是本产品。没有并进 NIBC6000-S5628。整条待核。"),
    pending("SEC-00632", NEUSOFT, "NIBC6000-S5628", TAX_URL,
            "国税总局成交页点名的是 NIBC6000-G5628，没有 NIBC6000-S5628，也没有硬件规格表。相近页不能确认是本产品。没有并进 NIBC6000-S5620。整条待核。"),
    pending("SEC-00633", NEUSOFT, "NISG5KIPS-S2112", NISG_URL,
            "华钥至安 NISG-IPS 页打开后是系列介绍，没有 NISG5KIPS-S2112。ZOL 相近页是 NISG5000 NISG5K-L-A1。相近页不能确认是本产品。没有并进 NISG5KIPS-S2122 或 NISG6KIPS-C3262。整条待核。"),
    pending("SEC-00634", NEUSOFT, "NISG5KIPS-S2122", NISG_URL,
            "打开过的 NISG-IPS 系列页没有 NISG5KIPS-S2122。相近页不能确认是本产品。没有并进 NISG5KIPS-S2112 或 NISG6KIPS-C3262。整条待核。"),
    pending("SEC-00635", NEUSOFT, "NISG6KIPS-C3262", TAX_URL,
            "国税总局成交页点名的是 NISG6KIPS-G3110 等其它后缀，没有 NISG6KIPS-C3262，也没有本型号硬件规格表。ZOL 相近页是 NISG6000 NISG6K-L-A1。相近页不能确认是本产品。没有并进 NISG5KIPS-S2112 或 NISG5KIPS-S2122。整条待核。"),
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
    expected = {"三方": 2, "待核": 48}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != ["SEC-00591", "SEC-00607"]:
        raise RuntimeError(writes)
    if len(ROWS[5]["fields"]) != 3 or len(ROWS[21]["fields"]) != 7:
        raise RuntimeError("write fields")
    if ROWS[33]["model"] != "NDBA7000- S9120":
        raise RuntimeError("space model")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b12_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47892:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47892, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in GUARD_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError((spec_id, product.field_count, product.model))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47892).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47893
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-12",
            source="三方",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-23",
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
    expected_ids = [47893, 47894]
    if new_ids != expected_ids:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47894, true)"))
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
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47894:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47894:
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
    if detail.cell(551, 2).value != "SEC-00585" or detail.cell(552, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47893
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
            _put(detail, 552 + offset, col, value)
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
    _put(summary, 129, 1, "第十二批 50 条")
    _put(summary, 130, 1, "窗口 SEC-00586 到 SEC-00635。")
    _put(summary, 131, 1, "完全匹配")
    _put(summary, 131, 2, counts["完全匹配"])
    _put(summary, 132, 1, "系列级参数")
    _put(summary, 132, 2, counts["系列级参数"])
    _put(summary, 133, 1, "三方")
    _put(summary, 133, 2, counts["三方"])
    _put(summary, 134, 1, "仍未找到")
    _put(summary, 134, 2, counts["仍未找到"])
    _put(summary, 135, 1, "待核")
    _put(summary, 135, 2, counts["待核"])
    _put(summary, 136, 1, "并入别名")
    _put(summary, 136, 2, counts["并入别名"])
    _put(summary, 137, 1, "改名")
    _put(summary, 137, 2, counts["写法偏差改名"])
    _put(summary, 138, 1, "新规格号")
    _put(summary, 138, 2, "47893-47894")
    _put(summary, 139, 1, "明细结束行")
    _put(summary, 139, 2, 601)
    if detail.cell(601, 2).value != "SEC-00635" or detail.cell(602, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00635":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00607":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != [47893, 47894]:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 601, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", param_row - 1)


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

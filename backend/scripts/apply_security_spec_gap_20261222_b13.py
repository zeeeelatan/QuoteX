"""安全库第十三批 50 条补采。窗口 SEC-00636 到 SEC-00685。"""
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
VPN_ME_ZOL = "https://detail.zol.com.cn/1361/1360050/param.shtml"
VPN_ME_SUNING = "https://product.suning.com/0071619978/12446931923.html"
TAX_URL = "https://www.secrss.com/articles/11162"
JS_URL = "http://www.ccgp-jiangsu.gov.cn/jiangsu/sjghxy/aqsjsb/27/277cf294cedc44db91df0bf202cb8f80.html"
JS_FW_URL = "http://www.ccgp-jiangsu.gov.cn/jiangsu/sjghxy/fhq/9a/9a4ef15d8cb4400b88e7d449a2a41184.html"
NGAP_MALL = "http://www.ntjymall.com/product_detail/21490"
NGAP_CERT = "https://www.dengbaoceping.net.cn/dengbaoshebei/p/%E4%B8%9C%E8%BD%AFNetEye%E5%AE%89%E5%85%A8%E9%9A%94%E7%A6%BB%E4%B8%8E%E4%BF%A1%E6%81%AF%E4%BA%A4%E6%8D%A2%E7%B3%BB%E7%BB%9F-26SS01209A.html"
NIBC_URL = "https://www.afzhan.com/chanpin/13518760.html"
NISG_JP = "https://neteye.neusoft.com/nisg6000"
NISG_PDF = "https://neteye.neusoft.com/jp/wp-content/uploads/files/jp/NISG6000Std.pdf"
NISG_ZOL = "https://detail.zol.com.cn/351/350901/param.shtml"
NISG_IPS = "https://ckey-neteye.cn/products/NISG-IPS"
NSAM_CKEY = "https://ckey-neteye.cn/products/NSAM"
NSAM_NEWS = "https://software.it168.com/a2021/0625/6502/000006502202.shtml"
VPN_CKEY = "https://ckey-neteye.cn/products/VPN"
VPN_AFZHAN = "https://www.afzhan.com/chanpin/13518768.html"
SOC_CKEY = "https://ckey-neteye.cn/products/SOC-LA"
SOC_CERT = "https://www.dengbaoceping.net.cn/dengbaoshebei/p/%E4%B8%9C%E8%BD%AFNetEye-SOC%E7%BD%91%E7%BB%9C%E5%AE%89%E5%85%A8%E7%AE%A1%E7%90%86%E7%B3%BB%E7%BB%9F-25SS01615A.html"
SOC_EAL = "https://www.itsec.gov.cn/cp/cpcpgg/202310/t20231010_155765.html"
OLD_PRODUCT = "https://neteye.neusoft.com/html/20160606/4064150320.html"

WANTED = [f"SEC-{n:05d}" for n in range(636, 686)]


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


ROWS = [
    pending("SEC-00636", NEUSOFT, "NGAP5000-S3310-T", NGAP_MALL,
            "东软旧产品页 https://neteye.neusoft.com/html/20160606/4064150320.html 和 https://neteye.neusoft.com/html/20150421/3953155323.html 打开后是 404，检索摘要不能当结论。等保页打开后型号是 NGAP5000/V1.0，没有 NGAP5000-S3310-T。今扬商城打开后型号是 NGAP5000-D211X-H，正文没有本型号。相近页不能确认是本产品。没有并进 NGAP5000-S5524-T 或 NGAP5000-S5726-T。整条待核。"),
    pending("SEC-00637", NEUSOFT, "NGAP5000-S5524-T", NGAP_CERT,
            "打开过的官网旧页是 404。等保页型号是 NGAP5000/V1.0，今扬商城型号是 NGAP5000-D211X-H，都没有 NGAP5000-S5524-T。相近页不能确认是本产品。没有并进 NGAP5000-S3310-T 或 NGAP5000-S5726-T。整条待核。"),
    pending("SEC-00638", NEUSOFT, "NGAP5000-S5726-T", NGAP_MALL,
            "打开过的官网旧页是 404。等保页和今扬商城都没有 NGAP5000-S5726-T。相近 NGAP5000-D211X-H 不能确认是本产品。没有并进 NGAP5000-S3310-T 或 NGAP5000-S5524-T。整条待核。"),
    pending("SEC-00639", NEUSOFT, "NIBC6000-G4610", TAX_URL,
            "东软旧产品页打开后是 404。智慧城市网 NIBC 页打开后是系列介绍，没有 NIBC6000-G4610。国税总局成交页只点名 NIBC6000-G4610，没有硬件规格表，不能当三方规格写入。没有并进 NIBC6000-G4624、NIBC6000-G5620、NIBC6000-G5628 或 NIBC6000-G662A，也没有并进上一批的 NIBC6000-S5620 或 NIBC6000-S5628。整条待核。"),
    pending("SEC-00640", NEUSOFT, "NIBC6000-G4624", TAX_URL,
            "打开过的 NIBC 系列页没有 NIBC6000-G4624。国税总局成交页只点名没有硬件规格表。没有并进 NIBC6000-G4610、NIBC6000-G5620、NIBC6000-G5628 或 NIBC6000-G662A。整条待核。"),
    pending("SEC-00641", NEUSOFT, "NIBC6000-G5620", TAX_URL,
            "打开过的 NIBC 系列页没有 NIBC6000-G5620。国税总局成交页只点名没有硬件规格表。没有并进 NIBC6000-G4610、NIBC6000-G4624、NIBC6000-G5628 或 NIBC6000-G662A，也没有并进 NIBC6000-S5620。整条待核。"),
    pending("SEC-00642", NEUSOFT, "NIBC6000-G5628", TAX_URL,
            "打开过的 NIBC 系列页没有 NIBC6000-G5628。国税总局成交页只点名没有硬件规格表。没有并进 NIBC6000-G5620 或 NIBC6000-S5628。整条待核。"),
    pending("SEC-00643", NEUSOFT, "NIBC6000-G662A", TAX_URL,
            "打开过的 NIBC 系列页没有 NIBC6000-G662A。国税总局成交页只点名没有硬件规格表。没有并进其它 NIBC6000-G 后缀。整条待核。"),
    pending("SEC-00644", NEUSOFT, "NISG6K-AV-GF246", TAX_URL,
            "东软现网页打开后是 NISG 6000Std，规格书写的是 NISG 6000Std-W，没有 NISG6K-AV-GF246。ZOL 相近页是 NISG6000 NISG6K-L-A1。国税总局成交页只点名没有硬件规格表。没有并进 NISG6K-GF246 或 NISG7K-AV-FE306。整条待核。"),
    pending("SEC-00645", NEUSOFT, "NISG6K-G3110", NISG_ZOL,
            "官网 NISG 6000Std 页和规格书没有 NISG6K-G3110。ZOL 打开后型号是 NISG6K-L-A1。国税总局成交页只点名 NISG6K-G3110，没有硬件规格表。相近页不能确认是本产品。没有并进 NISG6K-G3130、NISG6K-G3322、NISG6K-GF106 或 NISG6K-GF246，也没有并进 NISG6KIPS-G3110。整条待核。"),
    pending("SEC-00646", NEUSOFT, "NISG6K-G3130", TAX_URL,
            "官网 NISG 6000Std 和 ZOL NISG6K-L-A1 都没有 NISG6K-G3130。国税总局成交页只点名没有硬件规格表。没有并进 NISG6K-G3110、NISG6K-G3322、NISG6K-GF106 或 NISG6K-GF246。整条待核。"),
    pending("SEC-00647", NEUSOFT, "NISG6K-G3322", TAX_URL,
            "打开过的 NISG 6000Std 和 ZOL 页没有 NISG6K-G3322。国税总局成交页只点名没有硬件规格表。没有并进 NISG6K-G3110、NISG6K-G3130、NISG6K-GF106 或 NISG6K-GF246。整条待核。"),
    pending("SEC-00648", NEUSOFT, "NISG6K-GF106", TAX_URL,
            "打开过的 NISG 6000Std 和 ZOL 页没有 NISG6K-GF106。国税总局成交页只点名没有硬件规格表。没有并进 NISG6K-G3110 或 NISG6K-GF246。整条待核。"),
    pending("SEC-00649", NEUSOFT, "NISG6K-GF246", TAX_URL,
            "打开过的 NISG 6000Std 和 ZOL 页没有 NISG6K-GF246。国税总局成交页只点名没有硬件规格表。没有并进 NISG6K-AV-GF246、NISG6K-GF106 或 NISG6KIPS-GF246。整条待核。"),
    pending("SEC-00650", NEUSOFT, "NISG6KIPS-G3110", TAX_URL,
            "华钥至安 NISG-IPS 页打开后是系列介绍，没有 NISG6KIPS-G3110。官网 NISG 6000Std 也没有本型号。国税总局成交页只点名没有硬件规格表。没有并进 NISG6KIPS-G3130、NISG6KIPS-G3322、NISG6KIPS-GF106、NISG6KIPS-GF246、NISG6KIPS-H3132、NISG6KIPS-H3162 或 NISG6KIPS-S3112，也没有并进上一批的 NISG6KIPS-C3262 或 NISG6K-G3110。整条待核。"),
    pending("SEC-00651", NEUSOFT, "NISG6KIPS-G3130", TAX_URL,
            "打开过的 NISG-IPS 系列页没有 NISG6KIPS-G3130。国税总局成交页只点名没有硬件规格表。没有并进 NISG6KIPS-G3110 或其它 NISG6KIPS 后缀。整条待核。"),
    pending("SEC-00652", NEUSOFT, "NISG6KIPS-G3322", TAX_URL,
            "打开过的 NISG-IPS 系列页没有 NISG6KIPS-G3322。国税总局成交页只点名没有硬件规格表。没有并进 NISG6KIPS-G3110 或 NISG6K-G3322。整条待核。"),
    pending("SEC-00653", NEUSOFT, "NISG6KIPS-GF106", TAX_URL,
            "打开过的 NISG-IPS 系列页没有 NISG6KIPS-GF106。国税总局成交页只点名没有硬件规格表。没有并进 NISG6K-GF106 或 NISG6KIPS-GF246。整条待核。"),
    pending("SEC-00654", NEUSOFT, "NISG6KIPS-GF246", TAX_URL,
            "打开过的 NISG-IPS 系列页没有 NISG6KIPS-GF246。国税总局成交页只点名没有硬件规格表。没有并进 NISG6K-GF246 或 NISG6K-AV-GF246。整条待核。"),
    pending("SEC-00655", NEUSOFT, "NISG6KIPS-H3132", NISG_IPS,
            "华钥至安 NISG-IPS 页和官网 NISG 6000Std 都没有 NISG6KIPS-H3132。国税总局成交页没有本型号。相近页不能确认是本产品。没有并进 NISG6KIPS-H3162 或 NISG6KIPS-G3110。整条待核。"),
    pending("SEC-00656", NEUSOFT, "NISG6KIPS-H3162", NISG_IPS,
            "打开过的 NISG-IPS 系列页没有 NISG6KIPS-H3162。相近页不能确认是本产品。没有并进 NISG6KIPS-H3132。整条待核。"),
    pending("SEC-00657", NEUSOFT, "NISG6KIPS-S3112", NISG_IPS,
            "打开过的 NISG-IPS 系列页没有 NISG6KIPS-S3112。相近页不能确认是本产品。没有并进 NISG6KIPS-G3110 或上一批的 NISG6KIPS-C3262。整条待核。"),
    pending("SEC-00658", NEUSOFT, "NISG7K-AV-FE306", TAX_URL,
            "官网现网页是 NISG 6000Std 和 NISG 9000Std，没有 NISG7K-AV-FE306。国税总局成交页只点名没有硬件规格表。相近页不能确认是本产品。没有并进 NISG6K-AV-GF246。整条待核。"),
    pending("SEC-00659", NEUSOFT, "NISG7K-G3222", TAX_URL,
            "打开过的官网 NISG 页没有 NISG7K-G3222。国税总局成交页只点名没有硬件规格表。没有并进 NISG7K-G4212 或 NISG7KIPS-G3222。整条待核。"),
    pending("SEC-00660", NEUSOFT, "NISG7K-G4212", TAX_URL,
            "打开过的官网 NISG 页没有 NISG7K-G4212。国税总局成交页只点名没有硬件规格表。没有并进 NISG7K-G3222 或 NISG7KIPS-G4212。整条待核。"),
    pending("SEC-00661", NEUSOFT, "NISG7KIPS-E4352", NISG_IPS,
            "华钥至安 NISG-IPS 页没有 NISG7KIPS-E4352。瀚科商城检索地址打开后是 404，检索摘要不能当结论。相近页不能确认是本产品。没有并进 NISG7KIPS-E4472 或 NISG7KIPS-E4492。整条待核。"),
    pending("SEC-00662", NEUSOFT, "NISG7KIPS-E4472", NISG_IPS,
            "打开过的 NISG-IPS 系列页没有 NISG7KIPS-E4472。瀚科商城地址打开后是 404。相近页不能确认是本产品。没有并进 NISG7KIPS-E4352 或 NISG7KIPS-E4492。整条待核。"),
    pending("SEC-00663", NEUSOFT, "NISG7KIPS-E4492", NISG_IPS,
            "打开过的 NISG-IPS 系列页没有 NISG7KIPS-E4492。相近页不能确认是本产品。没有并进 NISG7KIPS-E4352 或 NISG7KIPS-E4472。整条待核。"),
    pending("SEC-00664", NEUSOFT, "NISG7KIPS-G3222", TAX_URL,
            "打开过的 NISG-IPS 系列页没有 NISG7KIPS-G3222。国税总局成交页只点名没有硬件规格表。没有并进 NISG7KIPS-G4212、NISG7KIPS-GF1506 或 NISG7K-G3222。整条待核。"),
    pending("SEC-00665", NEUSOFT, "NISG7KIPS-G4212", TAX_URL,
            "打开过的 NISG-IPS 系列页没有 NISG7KIPS-G4212。国税总局成交页只点名没有硬件规格表。没有并进 NISG7KIPS-G3222 或 NISG7K-G4212。整条待核。"),
    pending("SEC-00666", NEUSOFT, "NISG7KIPS-GF1506", TAX_URL,
            "打开过的 NISG-IPS 系列页没有 NISG7KIPS-GF1506。国税总局成交页只点名没有硬件规格表。没有并进 NISG7KIPS-G3222 或 NISG7KIPS-G4212。整条待核。"),
    pending("SEC-00667", NEUSOFT, "NSAM8000-G3412", TAX_URL,
            "华钥至安 NSAM 页打开后是系列介绍，没有 NSAM8000-G3412。IT168 打开后型号是 NSAM8000，没有本型号硬件列。国税总局成交页只点名没有硬件规格表。没有并进 NSAM8000-G5420、NSAM8000-G5610、NSAM8000-S5610、NSAM8000-S7620 或 NSAM8000-YF3010。整条待核。"),
    pending("SEC-00668", NEUSOFT, "NSAM8000-G5420", TAX_URL,
            "打开过的 NSAM 系列页和 NSAM8000 新闻没有 NSAM8000-G5420。国税总局成交页只点名没有硬件规格表。没有并进其它 NSAM8000 后缀。整条待核。"),
    pending("SEC-00669", NEUSOFT, "NSAM8000-G5610", TAX_URL,
            "打开过的 NSAM 系列页没有 NSAM8000-G5610。国税总局成交页只点名没有硬件规格表。没有并进 NSAM8000-S5610 或其它 NSAM8000 后缀。整条待核。"),
    pending("SEC-00670", NEUSOFT, "NSAM8000-S5610", NSAM_CKEY,
            "打开过的 NSAM 系列页和 NSAM8000 新闻没有 NSAM8000-S5610。相近页不能确认是本产品。没有并进 NSAM8000-G5610 或 NSAM8000-S7620。整条待核。"),
    pending("SEC-00671", NEUSOFT, "NSAM8000-S7620", NSAM_NEWS,
            "打开过的 NSAM8000 新闻没有 NSAM8000-S7620，也没有硬件规格表。相近页不能确认是本产品。没有并进 NSAM8000-S5610 或 NSAM8000-YF3010。整条待核。"),
    pending("SEC-00672", NEUSOFT, "NSAM8000-YF3010", NSAM_CKEY,
            "打开过的 NSAM 系列页没有 NSAM8000-YF3010。永春恒星页检索到的是 FW5120-YF3010，打开后返回 403，检索摘要不能当结论，也不能把防火墙规格抄到本型号。没有并进其它 NSAM8000 后缀。整条待核。"),
    pending("SEC-00673", NEUSOFT, "NVPN5000", TAX_URL,
            "东软 VPN 新闻地址打开后是 404。华钥至安和智慧城市网 VPN 页打开后是系列介绍，没有 NVPN5000。国税总局成交页只点名没有硬件规格表。没有并进 NVPN6000、NVPN5K-ACS、NVPN6K-ACR 或 NVPN7K-ACR。整条待核。"),
    pending("SEC-00674", NEUSOFT, "NVPN6000", TAX_URL,
            "打开过的 VPN 系列页没有 NVPN6000。国税总局成交页只点名没有硬件规格表。没有并进 NVPN5000、NVPN5K-ACS、NVPN6K-ACR 或 NVPN7K-ACR。整条待核。"),
    pending("SEC-00675", NEUSOFT, "NVPN5K-ACS", VPN_CKEY,
            "打开过的 VPN 系列页没有 NVPN5K-ACS。相近页不能确认是本产品。没有并进 NVPN5000、NVPN6000、NVPN6K-ACR 或 NVPN7K-ACR。整条待核。"),
    pending("SEC-00676", NEUSOFT, "NVPN6K-ACR", VPN_AFZHAN,
            "打开过的 VPN 系列页没有 NVPN6K-ACR。相近页不能确认是本产品。没有并进 NVPN5000、NVPN6000、NVPN5K-ACS 或 NVPN7K-ACR。整条待核。"),
    pending("SEC-00677", NEUSOFT, "NVPN7K-ACR", VPN_CKEY,
            "打开过的 VPN 系列页没有 NVPN7K-ACR。相近页不能确认是本产品。没有并进 NVPN5000、NVPN6000、NVPN5K-ACS 或 NVPN6K-ACR。整条待核。"),
    pending("SEC-00678", NEUSOFT, "SOC 6000", SOC_CERT,
            "库内型号保留空格，没有自行删掉空格。等保页打开后型号是 SOC6000 V5.0，测评页产品名称是东软NetEye SOC网络安全管理系统 V5.0，都没有 SOC 6000。江苏采购页硬件型号是 SOC6000-X3-330 等，没有 SOC 6000。相近页不能确认是本产品。没有并进 SOC 6000（50）、SOC 6000（100）、SOC 6000（200）、SOC 6000（500）、SOC6000-LA-G5510、SOC6000-LA-S3220 或 SOC6000-LA-S5720。整条待核。"),
    pending("SEC-00679", NEUSOFT, "SOC 6000（100）", JS_URL,
            "库内型号保留空格和全角括号。江苏采购页硬件型号是 SOC6000-X3-530 等，写的是 50 个或 120 个管理设备授权，没有 SOC 6000（100）。中央采购转载页点名的是 SOC6000-A80-LC100-Y（V5.0），没有硬件规格表。相近页不能确认是本产品。没有并进 SOC 6000、SOC 6000（50）、SOC 6000（200）或 SOC 6000（500）。整条待核。"),
    pending("SEC-00680", NEUSOFT, "SOC 6000（200）", JS_URL,
            "江苏采购页没有 SOC 6000（200）。中央采购转载页点名的是 SOC6000-A80-LC200-Y（V5.0），没有硬件规格表。相近页不能确认是本产品。没有并进 SOC 6000（50）、SOC 6000（100）或 SOC 6000（500）。整条待核。"),
    pending("SEC-00681", NEUSOFT, "SOC 6000（50）", JS_URL,
            "江苏采购页 SOC6000-X3-530 写的是 50个管理设备授权，型号不是 SOC 6000（50）。中央采购转载页点名的是 SOC6000-A80-LC50-Y（V5.0），没有硬件规格表。相近页不能确认是本产品。没有并进 SOC 6000（100）、SOC 6000（200）或 SOC 6000（500）。整条待核。"),
    pending("SEC-00682", NEUSOFT, "SOC 6000（500）", JS_URL,
            "江苏采购页没有 SOC 6000（500）。相近 SOC6000-X7-5330 写的是 300个管理设备授权，不能确认是本产品。没有并进 SOC 6000（50）、SOC 6000（100）或 SOC 6000（200）。整条待核。"),
    pending("SEC-00683", NEUSOFT, "SOC6000-LA-G5510", TAX_URL,
            "华钥至安 SOC-LA 页打开后是系列介绍，没有 SOC6000-LA-G5510。国税总局成交页只点名没有硬件规格表。江苏采购页硬件型号是 SOC6000-X3-330 等，不是本型号。相近页不能确认是本产品。没有并进 SOC6000-LA-S3220 或 SOC6000-LA-S5720。整条待核。"),
    pending("SEC-00684", NEUSOFT, "SOC6000-LA-S3220", SOC_CKEY,
            "打开过的 SOC-LA 系列页没有 SOC6000-LA-S3220。江苏采购页也没有本型号。相近页不能确认是本产品。没有并进 SOC6000-LA-G5510 或 SOC6000-LA-S5720。整条待核。"),
    pending("SEC-00685", NEUSOFT, "SOC6000-LA-S5720", JS_URL,
            "打开过的 SOC-LA 系列页和江苏采购页都没有 SOC6000-LA-S5720。江苏防火墙页有 WAF7000-S5720，不能确认是本产品。没有并进 SOC6000-LA-G5510 或 SOC6000-LA-S3220。整条待核。"),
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
    expected = {"待核": 50}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "NGAP5000-S3310-T" or ROWS[42]["model"] != "SOC 6000":
        raise RuntimeError("models")
    if ROWS[45]["model"] != "SOC 6000（50）":
        raise RuntimeError("paren model")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b13_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    for row in ROWS:
        if row["fields"]:
            raise RuntimeError(("unexpected write", row["standard_id"]))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for row in ROWS:
        item = one(db, row["standard_id"])
        if (item.original_price, item.template_id) != before_price[row["standard_id"]]:
            raise RuntimeError(("price", row["standard_id"]))
        if item.model != row["new_model"] or item.spec_product_id:
            raise RuntimeError(("model", row["standard_id"], item.model, item.spec_product_id))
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
    spec_591 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47893).one()
    if VPN_ME_ZOL not in (spec_591.page_url or "") or VPN_ME_SUNING not in (spec_591.page_url or ""):
        raise RuntimeError(("47893 page_url after", spec_591.page_url))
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
    if detail.cell(601, 2).value != "SEC-00635" or detail.cell(602, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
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
            _put(detail, 602 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
        if row["disposition"] == "三方":
            raise RuntimeError("third unexpected")
        for section, name, value in row["fields"]:
            raise RuntimeError((section, name, value))
    _put(summary, 140, 1, "第十三批 50 条")
    _put(summary, 141, 1, "窗口 SEC-00636 到 SEC-00685。")
    _put(summary, 142, 1, "完全匹配")
    _put(summary, 142, 2, counts["完全匹配"])
    _put(summary, 143, 1, "系列级参数")
    _put(summary, 143, 2, counts["系列级参数"])
    _put(summary, 144, 1, "三方")
    _put(summary, 144, 2, counts["三方"])
    _put(summary, 145, 1, "仍未找到")
    _put(summary, 145, 2, counts["仍未找到"])
    _put(summary, 146, 1, "待核")
    _put(summary, 146, 2, counts["待核"])
    _put(summary, 147, 1, "并入别名")
    _put(summary, 147, 2, counts["并入别名"])
    _put(summary, 148, 1, "改名")
    _put(summary, 148, 2, counts["写法偏差改名"])
    _put(summary, 149, 1, "新规格号")
    _put(summary, 149, 2, "无")
    _put(summary, 150, 1, "明细结束行")
    _put(summary, 150, 2, 651)
    if detail.cell(651, 2).value != "SEC-00685" or detail.cell(652, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00685":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00607":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if params.max_row != 1044:
        raise RuntimeError(("param tail", params.max_row))
    if new_spec_ids:
        raise RuntimeError(new_spec_ids)
    if param_row != 1045:
        raise RuntimeError(param_row)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 651, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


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

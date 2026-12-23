"""安全库第十一批 50 条补采。窗口 SEC-00536 到 SEC-00585。"""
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
}
SKIP_SPECS = {37196: (6, "Guard3000-Blade-A"), 37197: (6, "Guard3000-Blade-S")}
DPTECH = "迪普/Dptech"

IPS_EN_URL = "https://www.dptech.com/en/upload/201512/DPtech_IPS2000_Series_Product_Data_Sheet-.pdf"
IPS_EN_PDF = "Dptech_IPS2000_Series_Product_Data_Sheet_201512.pdf"
IPS_CN_URL = "https://www.dptech.com/uploadfile/datasheet/DPtech%20IPS2000%20%E7%B3%BB%E5%88%97%E5%85%A5%E4%BE%B5%E9%98%B2%E5%BE%A1%E7%B3%BB%E7%BB%9F%E5%BD%A9%E9%A1%B5.pdf"
IPS_201711_URL = "http://www.dptech.com/upload/201711/DPtech%20IPS2000%20%E7%B3%BB%E5%88%97%E4%BA%A7%E5%93%81%E5%BD%A9%E9%A1%B5.pdf"
PROBE_EN_URL = "https://www.dptech.com/en/upload/201512/DPtech_Anti-DDoS_Series_Product_Data_Sheet.pdf"
PROBE_EN_PDF = "Dptech_Anti-DDoS_Series_Product_Data_Sheet_201512.pdf"
PROBE_2021_URL = "https://www.dptech.com/uploadfile/2021/0611/20210611045022874.pdf"
UAG_201702_URL = "http://www.dptech.com/upload/201702/UAG3000_%E5%BD%A9%E9%A1%B5.pdf"
UAG_2020_URL = "https://www.dptech.com/uploadfile/2020/0610/20200610093615939.pdf"
VPN_2022_URL = "https://www.dptech.com/uploadfile/2022/0429/20220429110840607.pdf"
VPN_MS_URL = "https://detail.zol.com.cn/1361/1360046/param.shtml"
UAG_MAX_ZOL = "https://detail.zol.com.cn/1360/1359537/param.shtml"
UAG_MAX_SHOP = "http://rishengshop.cn/pro_info609.html"
IDS_BOOK = "https://max.book118.com/html/2026/0617/8002123051010102.shtm"
IDS_VER = "https://max.book118.com/html/2026/0617/8011107051010102.shtm"
SCAN_VER = "https://max.book118.com/html/2026/0617/7162054055011123.shtm"
SCAN_MANUAL = "https://max.book118.com/html/2026/0617/5013022131013231.shtm"
SAC_URL = "https://www.dptech.com/index.php?a=lists&c=index&catid=1021&m=content"
BLADE_NEAR = "https://asa-tech.ir/dptech/ips/"

WANTED = [f"SEC-{n:05d}" for n in range(536, 586)]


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


def series(standard_id, brand, model, url, field_rows, basis, source_name, pdf=None):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "系列级参数", "new_model": model, "alias": None,
        "url": url, "pdf": pdf, "fields": field_rows, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


def hw(rows):
    return [("硬件规格", name, value) for name, value in rows]


TEMP = "0°C to 45°C (32 to 113°F)"
HUM = "10% to 95%"


def ips_n(interface, slot, power, max_power, throughput, policy):
    return hw([
        ("Interface", interface),
        ("Internal Bypass Unit", "-"),
        ("Slot", slot),
        ("CF Card", "1GB"),
        ("DDR SDRAM", "2GB"),
        ("Dimensions (W × D × H)", "430x261x44 mm"),
        ("Power Supply", power),
        ("Rated Voltage Max Current", "100-240VAC; 0.5A"),
        ("Max Power Consumption", max_power),
        ("MTBF", "36 years"),
        ("Operating Temperature", TEMP),
        ("Relative Humidity", HUM),
        ("Weight", "3.1 kg"),
        ("Throughput", throughput),
        ("Max Policy", policy),
    ])


def ips_g(interface):
    return hw([
        ("Interface", interface),
        ("Internal Bypass Unit", "-"),
        ("Slot", "2 Slot"),
        ("CF Card", "2GB"),
        ("DDR SDRAM", "8GB"),
        ("Dimensions (W × D × H)", "436x360x44 mm"),
        ("Power Supply", "2"),
        ("Rated Voltage Max Current", "100-240VAC; 4A"),
        ("Max Power Consumption", "150W"),
        ("MTBF", "36 years"),
        ("Operating Temperature", TEMP),
        ("Relative Humidity", HUM),
        ("Weight", "5.6 kg"),
        ("Max Policy", "10,000"),
    ])


IPS_TM_E = hw([
    ("Interface", "1xConsole, 2xGE, 4xGE Combo, 4x10GE, 1xUSB"),
    ("Internal Bypass Unit", "-"),
    ("Slot", "4"),
    ("CF Card", "2GB"),
    ("DDR SDRAM", "16GB"),
    ("Dimensions (W × D × H)", "436x510x88 mm"),
    ("Power Supply", "2"),
    ("Rated Voltage Max Current", "100-240VAC; 4A"),
    ("Max Power Consumption", "300 W"),
    ("MTBF", "36 years"),
    ("Operating Temperature", TEMP),
    ("Relative Humidity", HUM),
    ("Weight", "22kg"),
    ("Max Policy", "20,000"),
])
PROBE_GE = hw([
    ("Interface", "1xConsole, 8xGE 8Combo, 16xGE SFP"),
    ("Slot", "-"),
    ("CF Card", "2GB"),
    ("DDR SDRAM", "8GB"),
    ("Dimensions (W × D × H)", "436x360x44 mm"),
    ("Power Supply", "2"),
    ("Rated Voltage Max Current", "100-240VAC; 1.8A"),
    ("Max Power Consumption", "150 W"),
    ("MTBF", "36 years"),
    ("Operating Temperature", TEMP),
    ("Relative Humidity", HUM),
    ("Weight", "5.6 kg"),
])
PROBE_TS = hw([
    ("Interface", "1xConsole, 12xGE SFP, 14xGE, 2xGE SFP+"),
    ("Slot", "-"),
    ("CF Card", "2GB"),
    ("DDR SDRAM", "2GB"),
    ("Dimensions (W × D × H)", "436x470x88.8 mm"),
    ("Power Supply", "2"),
    ("Rated Voltage Max Current", "100-240VAC; 1.8A"),
    ("Max Power Consumption", "300 W"),
    ("MTBF", "36 years"),
    ("Operating Temperature", TEMP),
    ("Relative Humidity", HUM),
    ("Weight", "8.2 kg"),
])
VPN_MS = [("配置参数", "接口", "5个千兆电口，1个USB（支持无线4G）")]

ROWS = [
    pending("SEC-00536", DPTECH, "IDS2000-GS-G", IDS_VER,
            "迪普官网 IPS2000 彩页和英文数据表打开后产品系列是 IPS2000 型号，没有 IDS2000-GS-G。book118 版本说明书预览打开后适用设备型号点名 IDS2000-GS-G，没有硬件规格表。检索摘要不能当结论。没有并进 IDS2000-ME-X、IDS2000-TA-X 或 IDS2000-GA-X。整条待核。"),
    pending("SEC-00537", DPTECH, "IDS2000-ME-X", IDS_BOOK,
            "迪普官网没有打开到 IDS2000-ME-X 的规格列。book118 安装手册预览打开后只有封面。相近 IPS2000-ME-X 不能确认是本产品。没有并进 IDS2000-GS-G 或 IDS2000-TA-X。整条待核。"),
    pending("SEC-00538", DPTECH, "IDS2000-TA-X", IDS_BOOK,
            "迪普官网没有打开到 IDS2000-TA-X 的规格列。book118 安装手册预览打开后只有封面。相近 IPS2000-TA-X 不能确认是本产品。没有并进 IDS2000-GS-G 或 IDS2000-ME-X。整条待核。"),
    pending("SEC-00539", DPTECH, "IPS2000(万兆)", IPS_CN_URL,
            "官网 IPS2000 中文彩页和英文数据表打开后产品系列没有 IPS2000(万兆)。相近 IPS2000 页面不能确认是本产品。没有并进 IPS2000-Blade-X、IPS2000-GA-X 或其它 IPS2000 后缀。整条待核。"),
    pending("SEC-00540", DPTECH, "IPS2000-Blade-X", IPS_CN_URL,
            "官网中文彩页产品系列是 IPS2000-Blade-S、Blade-AI、Blade-E、Blade-17A、Blade-NS，英文数据表列是 IPS2000-Blade，都没有 IPS2000-Blade-X。相近刀片列不能确认是本产品。没有并进 IPS2000-Blade-XA 或 IPS2000-Blade-XE。整条待核。"),
    pending("SEC-00541", DPTECH, "IPS2000-Blade-XA", IPS_CN_URL,
            "官网 IPS2000 产品系列和英文硬件表没有 IPS2000-Blade-XA。相近 IPS2000-Blade 不能确认是本产品。没有并进 IPS2000-Blade-X 或 IPS2000-Blade-XE。整条待核。"),
    pending("SEC-00542", DPTECH, "IPS2000-Blade-XE", IPS_CN_URL,
            "官网 IPS2000 产品系列和英文硬件表没有 IPS2000-Blade-XE。相近 IPS2000-Blade 不能确认是本产品。没有并进 IPS2000-Blade-X 或 IPS2000-Blade-XA。整条待核。"),
    series("SEC-00543", DPTECH, "IPS2000-GA-E", IPS_EN_URL, ips_g("1xConsole, 8xGE 8Comb, 16xGE SFP, 1xUSB"),
           "官网英文 IPS2000 数据表 Table 2 打开后有 IPS2000-GA-E 列，只抄该列。接口原文是 8Comb，按原文保留。Table 4 是整个 IPS2000 和 IPS-Blade 系列功能，没有写明只适用于本型号，不抄进本条。44mm 只写在尺寸，没有改 rack_units。没有并进 IPS2000-GA-X。",
           "迪普科技官网", IPS_EN_PDF),
    pending("SEC-00544", DPTECH, "IPS2000-GA-X", IPS_CN_URL,
            "官网中文彩页产品系列有 IPS2000-GA-X，但功能价值表没有本型号列，也没有写明适用于本型号的通栏。英文数据表硬件列是 IPS2000-GA-E，不是本型号。没有并进 IPS2000-GA-E。整条待核。"),
    series("SEC-00545", DPTECH, "IPS2000-GS-E", IPS_EN_URL, ips_g("1xConsole, 8xGE 8Combo, 16xGE SFP, 1xUSB"),
           "官网英文 IPS2000 数据表 Table 2 打开后有 IPS2000-GS-E 列，只抄该列。Table 4 是系列功能，没有写明只适用于本型号，不抄进本条。44mm 只写在尺寸，没有改 rack_units。没有并进 IPS2000-GS-E+1Y 或 IPS2000-GS-X。",
           "迪普科技官网", IPS_EN_PDF),
    pending("SEC-00546", DPTECH, "IPS2000-GS-E+1Y", IPS_EN_URL,
            "官网英文订货表打开后有 IPS2000-GS-E Host，以及可选的 IPS2000-GS-E,1 Year Signature Update，没有整机型号 IPS2000-GS-E+1Y。不能确认是同一产品。没有并进 IPS2000-GS-E。整条待核。"),
    pending("SEC-00547", DPTECH, "IPS2000-GS-X", IPS_CN_URL,
            "官网 IPS2000 中文彩页和英文数据表打开后没有 IPS2000-GS-X。英文硬件列是 IPS2000-GS-E。相近页不能确认是本产品。没有并进 IPS2000-GS-E 或 IPS2000-GS-E+1Y。整条待核。"),
    series("SEC-00548", DPTECH, "IPS2000-MA-N", IPS_EN_URL, ips_n("1xConsole, 8xGE, 1xUSB", "2 slots", "1", "54 W", "300Mbps", "2,000"),
           "官网英文 IPS2000 数据表 Table 1 打开后有 IPS2000-MA-N 列，只抄该列。Table 4 是系列功能，没有写明只适用于本型号，不抄进本条。44mm 只写在尺寸，没有改 rack_units。没有并进 IPS2000-MC-N、IPS2000-ME-N、IPS2000-ME-X 或 IPS2000-MS-N。",
           "迪普科技官网", IPS_EN_PDF),
    series("SEC-00549", DPTECH, "IPS2000-MC-N", IPS_EN_URL, ips_n("1xConsole, 8xGE, 1xUSB", "2 slots", "1", "54 W", "100Mbps", "2,000"),
           "官网英文 IPS2000 数据表 Table 1 打开后有 IPS2000-MC-N 列，只抄该列。Table 4 是系列功能，没有写明只适用于本型号，不抄进本条。44mm 只写在尺寸，没有改 rack_units。没有并进 IPS2000-MA-N、IPS2000-ME-N 或 IPS2000-MS-N。",
           "迪普科技官网", IPS_EN_PDF),
    series("SEC-00550", DPTECH, "IPS2000-ME-N", IPS_EN_URL, ips_n("1xConsole, 6xGE, 2xGE SFP, 1xUSB", "1 slot", "2", "150 W", "800Mbps", "5,000"),
           "官网英文 IPS2000 数据表 Table 1 打开后有 IPS2000-ME-N 列，只抄该列。Table 4 是系列功能，没有写明只适用于本型号，不抄进本条。44mm 只写在尺寸，没有改 rack_units。没有并进 IPS2000-ME-X。",
           "迪普科技官网", IPS_EN_PDF),
    pending("SEC-00551", DPTECH, "IPS2000-ME-X", IPS_CN_URL,
            "官网中文彩页产品系列有 IPS2000-ME-X，但功能价值表没有本型号列。英文数据表硬件列是 IPS2000-ME-N，不是本型号。没有并进 IPS2000-ME-N。整条待核。"),
    series("SEC-00552", DPTECH, "IPS2000-MS-N", IPS_EN_URL, ips_n("1xConsole, 8xGE, 1xUSB", "2 slots", "1", "54 W", "150Mbps", "2,000"),
           "官网英文 IPS2000 数据表 Table 1 打开后有 IPS2000-MS-N 列，只抄该列。官网已经写明的字段不用三方覆盖。Table 4 是系列功能，没有写明只适用于本型号，不抄进本条。44mm 只写在尺寸，没有改 rack_units。没有并进 IPS2000-MA-N 或 IPS2000-MC-N。",
           "迪普科技官网", IPS_EN_PDF),
    pending("SEC-00553", DPTECH, "IPS2000-TA-A", IPS_CN_URL,
            "官网中文彩页产品系列有 IPS2000-TA-A，但功能价值表没有本型号列。英文数据表没有 IPS2000-TA-A 硬件列。没有并进 IPS2000-TA-X。整条待核。"),
    pending("SEC-00554", DPTECH, "IPS2000-TA-X", IPS_CN_URL,
            "官网中文彩页产品系列有 IPS2000-TA-X，但功能价值表没有本型号列。英文数据表没有 IPS2000-TA-X 硬件列。没有并进 IPS2000-TA-A。整条待核。"),
    series("SEC-00555", DPTECH, "IPS2000-TM-E", IPS_EN_URL, IPS_TM_E,
           "官网英文 IPS2000 数据表 Table 3 打开后有 IPS2000-TM-E 列，只抄该列。Table 4 是系列功能，没有写明只适用于本型号，不抄进本条。88mm 只写在尺寸，没有改 rack_units。没有并进 IPS2000-TM-X。",
           "迪普科技官网", IPS_EN_PDF),
    pending("SEC-00556", DPTECH, "IPS2000-TM-X", IPS_CN_URL,
            "官网中文彩页产品系列有 IPS2000-TM-X，但功能价值表没有本型号列。英文数据表硬件列是 IPS2000-TM-E，不是本型号。没有并进 IPS2000-TM-E。整条待核。"),
    pending("SEC-00557", DPTECH, "IPS2000-TS-A", IPS_CN_URL,
            "官网中文彩页产品系列有 IPS2000-TS-A，但功能价值表没有本型号列。英文数据表硬件列是 IPS2000-TS-N，不是本型号。没有并进 IPS2000-TS-X。整条待核。"),
    pending("SEC-00558", DPTECH, "IPS2000-TS-X", IPS_CN_URL,
            "官网 IPS2000 中文彩页和英文数据表打开后没有 IPS2000-TS-X。相近 IPS2000-TS-A 和 IPS2000-TS-N 不能确认是本产品。没有并进 IPS2000-TS-A。整条待核。"),
    pending("SEC-00559", DPTECH, "Probe3000", PROBE_2021_URL,
            "官网 2021 异常流量检测彩页写的是系列名 Probe3000，产品系列型号是 Probe3000-GE-X、Probe3000-TM-XI、Probe3000-TA-XI，没有单独的 Probe3000 硬件列。英文数据表列是 Probe3000-GE、Probe3000-TS、Probe3000-Blade。系列名不能确认是其中一款。没有并进 Probe3000-Blade-AI、Probe3000-GE 或 Probe3000-TS。整条待核。"),
    pending("SEC-00560", DPTECH, "Probe3000-Blade-AI", PROBE_EN_URL,
            "官网英文 Anti-DDoS 数据表 Table 1 打开后列名是 Probe3000-Blade，不是 Probe3000-Blade-AI。2021 彩页产品系列也没有本型号。相近列不能确认是本产品。没有并进 Probe3000。整条待核。"),
    series("SEC-00561", DPTECH, "Probe3000-GE", PROBE_EN_URL, PROBE_GE,
           "官网英文 Anti-DDoS 数据表 Table 1 打开后有 Probe3000-GE 列，只抄该列。Table 3 是整个 Anti-DDoS 系列功能，没有写明只适用于本型号，不抄进本条。44mm 只写在尺寸，没有改 rack_units。没有并进 Probe3000 或 Probe3000-TS。",
           "迪普科技官网", PROBE_EN_PDF),
    series("SEC-00562", DPTECH, "Probe3000-TS", PROBE_EN_URL, PROBE_TS,
           "官网英文 Anti-DDoS 数据表 Table 1 打开后有 Probe3000-TS 列，只抄该列。Table 3 是整个 Anti-DDoS 系列功能，没有写明只适用于本型号，不抄进本条。88.8mm 只写在尺寸，没有改 rack_units。没有并进 Probe3000 或 Probe3000-GE。",
           "迪普科技官网", PROBE_EN_PDF),
    pending("SEC-00563", DPTECH, "SAC3000-P-TA", SAC_URL,
            "迪普官网先知威胁感知页打开后是平台功能表，没有 SAC3000-P-TA。采购公告只点名没有硬件规格表，不能当三方规格写入。相近 SAC3000 页面不能确认是本产品。没有并进 SAC3000-S-TM。整条待核。"),
    pending("SEC-00564", DPTECH, "SAC3000-S-TM", SAC_URL,
            "迪普官网先知威胁感知页打开后没有 SAC3000-S-TM。采购公告只点名没有硬件规格表，不能当三方规格写入。相近 SAC3000 页面不能确认是本产品。没有并进 SAC3000-P-TA。整条待核。"),
    pending("SEC-00565", DPTECH, "Scanner1000-GA-X", SCAN_VER,
            "迪普官网没有打开到 Scanner1000 规格书。book118 版本说明书预览打开后点名 Scanner1000-GA-X，没有硬件规格表。采购附件是招标要求，不能当三方规格写入。没有并进 Scanner1000-GM-M、Scanner1000-GS、Scanner1000-MA-X、Scanner1000-MS 或 Scanner1000-TM-S。整条待核。"),
    pending("SEC-00566", DPTECH, "Scanner1000-GM-M", SCAN_VER,
            "book118 版本说明书预览打开后点名 Scanner1000-GM-M，没有硬件规格表。官网没有打开到本型号规格列。没有并进其它 Scanner1000 后缀。整条待核。"),
    pending("SEC-00567", DPTECH, "Scanner1000-GS", SCAN_MANUAL,
            "book118 配置手册预览打开后产品版本写的是 Scanner1000MS/GS/Blade，没有 Scanner1000-GS 硬件列。官网没有打开到本型号规格书。没有并进其它 Scanner1000 后缀。整条待核。"),
    pending("SEC-00568", DPTECH, "Scanner1000-MA-X", SCAN_VER,
            "book118 版本说明书预览打开后点名 Scanner1000-MA-X，没有硬件规格表。采购附件是招标要求，不能当三方规格写入。没有并进其它 Scanner1000 后缀。整条待核。"),
    pending("SEC-00569", DPTECH, "Scanner1000-MS", SCAN_MANUAL,
            "book118 配置手册预览打开后产品版本写的是 Scanner1000MS/GS/Blade，没有 Scanner1000-MS 硬件列。卖场页写的是 Scanner1000-MS+1Y，ZOL 页写的是许可证型号，不能确认是本整机。没有并进其它 Scanner1000 后缀。整条待核。"),
    pending("SEC-00570", DPTECH, "Scanner1000-TM-S", SCAN_VER,
            "book118 版本说明书预览打开后点名 Scanner1000-TM-S，没有硬件规格表。官网没有打开到本型号规格列。没有并进其它 Scanner1000 后缀。整条待核。"),
    pending("SEC-00571", DPTECH, "UAG3000-Blade-X", UAG_201702_URL,
            "官网 201702 彩页产品系列有 UAG3000-Blade，没有 UAG3000-Blade-X。功能价值表没有本型号列。相近 UAG3000-Blade 不能确认是本产品。没有并进 UAG3000-Blade-XA 或 UAG3000-Blade-XE。整条待核。"),
    pending("SEC-00572", DPTECH, "UAG3000-Blade-XA", UAG_201702_URL,
            "官网 UAG3000 彩页产品系列没有 UAG3000-Blade-XA。相近 UAG3000-Blade 不能确认是本产品。没有并进 UAG3000-Blade-X 或 UAG3000-Blade-XE。整条待核。"),
    pending("SEC-00573", DPTECH, "UAG3000-Blade-XE", UAG_201702_URL,
            "官网 UAG3000 彩页产品系列没有 UAG3000-Blade-XE。相近 UAG3000-Blade 不能确认是本产品。没有并进 UAG3000-Blade-X 或 UAG3000-Blade-XA。整条待核。"),
    pending("SEC-00574", DPTECH, "UAG3000-GA-X", UAG_201702_URL,
            "官网 201702 彩页产品系列有 UAG3000-GA，没有 UAG3000-GA-X。功能价值表没有本型号列。相近 UAG3000-GA 不能确认是本产品。没有并进 UAG3000-GS-E 或 UAG3000-GS-X。整条待核。"),
    pending("SEC-00575", DPTECH, "UAG3000-GS-E", UAG_201702_URL,
            "官网 201702 彩页产品系列有 UAG3000-GS-E，但功能价值表没有本型号列，也没有写明适用于本型号的通栏。2020 英文页没有型号硬件表。没有并进 UAG3000-GS-X。整条待核。"),
    pending("SEC-00576", DPTECH, "UAG3000-GS-X", UAG_201702_URL,
            "官网 UAG3000 彩页产品系列有 UAG3000-GS，没有 UAG3000-GS-X。采购附件写的是 UAG3000-GS-XI，不能当本型号规格。没有并进 UAG3000-GS-E。整条待核。"),
    pending("SEC-00577", DPTECH, "UAG3000-MA-X", UAG_MAX_ZOL,
            "官网 201702 彩页产品系列有 UAG3000-MA，没有 UAG3000-MA-X，也没有本型号硬件列。ZOL 参数页打开后是 4电4光2万兆，日盛商城打开后是 4个千兆电口且千兆光口、万兆光口为无。两份三方同一栏对不上，整条待核。没有并进 UAG3000-ME。"),
    pending("SEC-00578", DPTECH, "UAG3000-ME", UAG_201702_URL,
            "官网 201702 彩页产品系列有 UAG3000-ME，但功能价值表没有本型号列。没有并进 UAG3000-MA-X。整条待核。"),
    pending("SEC-00579", DPTECH, "UAG3000-TA-X", UAG_201702_URL,
            "官网 UAG3000 彩页和 2020 英文页打开后没有 UAG3000-TA-X。相近 UAG3000 页面不能确认是本产品。没有并进 UAG3000-TM 或 UAG3000-TM-X。整条待核。"),
    pending("SEC-00580", DPTECH, "UAG3000-TM", UAG_201702_URL,
            "官网 201702 彩页产品系列有 UAG3000-TM，但功能价值表没有本型号列。没有并进 UAG3000-TA-X 或 UAG3000-TM-X。整条待核。"),
    pending("SEC-00581", DPTECH, "UAG3000-TM-X", UAG_201702_URL,
            "官网 UAG3000 彩页产品系列有 UAG3000-TM，没有 UAG3000-TM-X。相近 UAG3000-TM 不能确认是本产品。没有并进 UAG3000-TM。整条待核。"),
    pending("SEC-00582", DPTECH, "VPN 1000-GS", VPN_2022_URL,
            "官网 2022 彩页产品系列写的是 VPN1000-GS，没有硬件列。功能价值表没有写明只适用于本型号，不抄。空格差异是写法偏差，但参数页没有本型号硬件列，不改名。没有打开到对得上 VPN1000-GS 的三方硬件页。苏宁页是 VPN1000-GS-X。没有并进 VPN 1000-MS、VPN 1000-TA 或 VPN 1000-TM。整条待核。"),
    third("SEC-00583", DPTECH, "VPN 1000-MS", VPN_MS_URL, VPN_MS,
          "官网 2022 彩页产品系列写的是 VPN1000-MS，没有该型号硬件列。功能价值表没有写明只适用于本型号，不抄。ZOL 参数页打开后正文是迪普科技VPN1000-MS，接口是 5个千兆电口，1个USB（支持无线4G）。库内型号 VPN 1000-MS 与页面写法只差空格，但参数页不是官网，不改名。按三方写入。来源标三方、低置信。没有并进 VPN 1000-GS、VPN 1000-TA 或 VPN 1000-TM。",
          "中关村在线"),
    pending("SEC-00584", DPTECH, "VPN 1000-TA", VPN_2022_URL,
            "官网 2022 彩页产品系列写的是 VPN1000-TA-X，没有 VPN1000-TA。相近 VPN1000-TA-X 不能确认是本产品。没有并进 VPN 1000-TM。整条待核。"),
    pending("SEC-00585", DPTECH, "VPN 1000-TM", VPN_2022_URL,
            "官网 2022 彩页产品系列写的是 VPN1000-TM-X，没有 VPN1000-TM。相近 VPN1000-TM-X 不能确认是本产品。没有并进 VPN 1000-TA。整条待核。"),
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
    expected = {"系列级参数": 9, "三方": 1, "待核": 40}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != [
        "SEC-00543", "SEC-00545", "SEC-00548", "SEC-00549", "SEC-00550",
        "SEC-00552", "SEC-00555", "SEC-00561", "SEC-00562", "SEC-00583",
    ]:
        raise RuntimeError(writes)
    if len(ROWS[7]["fields"]) != 14 or len(ROWS[9]["fields"]) != 14:
        raise RuntimeError("ga gs fields")
    if len(ROWS[12]["fields"]) != 15 or len(ROWS[19]["fields"]) != 14:
        raise RuntimeError("n tm fields")
    if len(ROWS[25]["fields"]) != 12 or len(ROWS[26]["fields"]) != 12:
        raise RuntimeError("probe fields")
    if len(ROWS[47]["fields"]) != 1:
        raise RuntimeError("vpn fields")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b11_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47882:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47882, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in {**GUARD_SPECS, **SKIP_SPECS}.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError((spec_id, product.field_count, product.model))
    skip_a = one(db, "SEC-00524")
    skip_s = one(db, "SEC-00525")
    if skip_a.spec_product_id != 37196 or skip_s.spec_product_id != 37197:
        raise RuntimeError("skip specs")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47882).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47883
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-11",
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
    expected_ids = list(range(47883, 47893))
    if new_ids != expected_ids:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47892, true)"))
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
    skip_a = one(db, "SEC-00524")
    skip_s = one(db, "SEC-00525")
    if skip_a.spec_product_id != 37196 or skip_s.spec_product_id != 37197:
        raise RuntimeError("skip specs after")
    if float(skip_a.rack_units) != 1 or float(skip_s.rack_units) != 1:
        raise RuntimeError("skip rack")
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47892:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47892:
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
    if detail.cell(501, 2).value != "SEC-00535" or detail.cell(502, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47883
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
            _put(detail, 502 + offset, col, value)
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
    _put(summary, 118, 1, "第十一批 50 条")
    _put(summary, 119, 1, "窗口 SEC-00536 到 SEC-00585。")
    _put(summary, 120, 1, "完全匹配")
    _put(summary, 120, 2, counts["完全匹配"])
    _put(summary, 121, 1, "系列级参数")
    _put(summary, 121, 2, counts["系列级参数"])
    _put(summary, 122, 1, "三方")
    _put(summary, 122, 2, counts["三方"])
    _put(summary, 123, 1, "仍未找到")
    _put(summary, 123, 2, counts["仍未找到"])
    _put(summary, 124, 1, "待核")
    _put(summary, 124, 2, counts["待核"])
    _put(summary, 125, 1, "并入别名")
    _put(summary, 125, 2, counts["并入别名"])
    _put(summary, 126, 1, "改名")
    _put(summary, 126, 2, counts["写法偏差改名"])
    _put(summary, 127, 1, "新规格号")
    _put(summary, 127, 2, "47883-47892")
    _put(summary, 128, 1, "明细结束行")
    _put(summary, 128, 2, 551)
    if detail.cell(551, 2).value != "SEC-00585" or detail.cell(552, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00585":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00583":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != list(range(47883, 47893)):
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 551, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", param_row - 1)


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

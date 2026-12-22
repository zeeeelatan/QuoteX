"""安全库第二批 50 条补采。窗口 SEC-00067 到 SEC-00132，已有规格的跳过不改。"""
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
PA220_URL = (
    "https://www.paloaltonetworks.com/apps/pan/public/downloadResource"
    "?pagePath=%2Fcontent%2Fpan%2Fen_US%2Fresources%2Fdatasheets%2Fpa-220-specsheet"
)
PA800_URL = (
    "https://www.paloaltonetworks.com/apps/pan/public/downloadResource"
    "?pagePath=%2Fcontent%2Fpan%2Fen_US%2Fresources%2Fdatasheets%2Fpa-800-series-datasheet"
)
PA500S_URL = (
    "https://www.paloaltonetworks.com/apps/pan/public/downloadResource"
    "?pagePath=%2Fcontent%2Fpan%2Fen_US%2Fresources%2Fdatasheets%2Fpa-500-series"
)
SKIP = {
    "SEC-00095": (37248, 1),
    "SEC-00097": (37250, 1),
    "SEC-00102": (37330, 1),
    "SEC-00105": (37175, 1),
    "SEC-00111": (37048, 1),
    "SEC-00112": (37049, 2),
    "SEC-00113": (37047, 2),
    "SEC-00114": (37013, 2),
    "SEC-00116": (36984, 2),
    "SEC-00117": (36964, 3),
    "SEC-00118": (36947, 3),
    "SEC-00119": (36942, 3),
    "SEC-00120": (36939, 3),
    "SEC-00123": (36907, 9),
    "SEC-00124": (36905, 19),
    "SEC-00129": (37055, 1),
}
NET_GUARD = {44720: 11, 44721: 11}


def fields(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
    }


def missing(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "仍未找到", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
    }


F5_I = "https://techdocs.f5.com/en-us/hw-platforms/platform-guide-i5000i7000i10000i11000-series/title--platform-specifications.html"
F5_I24 = "https://techdocs.f5.com/en-us/hw-platforms/platform-guide-i2000i4000-series/title--platform-specifications.html"
F5_I15 = "https://techdocs.f5.com/en-us/hw-platforms/platform-guide-i15000-series/title--platform-specifications.html"
F5_FP = "https://techdocs.f5.com/kb/en-us/products/firepass/releasenotes/related/relnotes10_0_9_eud_fp.html"
F5_4300 = "https://techdocs.f5.com/kb/en-us/archived_products/sam/manuals/product/pg_4300/pg_4300_specs.html"

ROWS = [
    pending("SEC-00067", "F5/F5", "BIG-AFM-I10800", F5_I,
            "官网规格表标题是 Hardware specifications - i10000 (i10600/i10800) Series，一列同时覆盖 i10600 与 i10800。库内整串是 BIG-AFM-I10800。中关村标题带品牌前缀且是 LTM，不采用。整条待核。"),
    pending("SEC-00068", "F5/F5", "BIG-AFM-I11600", F5_I,
            "官网 i11000 规格表标题是 Hardware specifications - i11000 (i11600/i11800) Series，一列同时覆盖 i11600 与 i11800。库内整串是 BIG-AFM-I11600。整条待核。"),
    pending("SEC-00069", "F5/F5", "BIG-AFM-I11800", F5_I,
            "官网规格表把 i11800 写在 i11000 (i11600/i11800) Series 列里，不是库内整串 BIG-AFM-I11800。没有并进 BIG-AFM-I11600。整条待核。"),
    pending("SEC-00070", "F5/F5", "BIG-AFM-I15600", F5_I15,
            "官网规格表标题是 Hardware specifications - i15000 (i15600/i15800) Series，一列同时覆盖 i15600 与 i15800。库内整串是 BIG-AFM-I15600。整条待核。"),
    pending("SEC-00071", "F5/F5", "BIG-AFM-I2600", F5_I24,
            "官网规格表标题是 Hardware specifications - i2000 (i2600/i2800) Series，一列同时覆盖 i2600 与 i2800。库内整串是 BIG-AFM-I2600。整条待核。"),
    pending("SEC-00072", "F5/F5", "BIG-AFM-I2800", F5_I24,
            "官网规格表一列同时覆盖 i2600 与 i2800。库内整串是 BIG-AFM-I2800。没有并进 BIG-AFM-I2600。整条待核。"),
    pending("SEC-00073", "F5/F5", "BIG-AFM-I4600", F5_I24,
            "官网规格表标题是 Hardware specifications - i4000 (i4600/i4800) Series，一列同时覆盖 i4600 与 i4800。库内整串是 BIG-AFM-I4600。整条待核。"),
    pending("SEC-00074", "F5/F5", "BIG-AFM-I4800", F5_I24,
            "官网规格表一列同时覆盖 i4600 与 i4800。库内整串是 BIG-AFM-I4800。没有并进 BIG-AFM-I4600。整条待核。"),
    pending("SEC-00075", "F5/F5", "BIG-AFM-I5600", F5_I,
            "官网规格表标题是 Hardware specifications - i5000 (i5600/i5800) Series，一列同时覆盖 i5600 与 i5800。库内整串是 BIG-AFM-I5600。整条待核。"),
    pending("SEC-00076", "F5/F5", "BIG-AFM-I5800", F5_I,
            "官网规格表一列同时覆盖 i5600 与 i5800。库内整串是 BIG-AFM-I5800。没有并进 BIG-AFM-I5600。整条待核。"),
    pending("SEC-00077", "F5/F5", "BIG-AFM-I7600", F5_I,
            "官网规格表标题是 Hardware specifications - i7000 (i7600/i7800) Series，一列同时覆盖 i7600 与 i7800。库内整串是 BIG-AFM-I7600。整条待核。"),
    pending("SEC-00078", "F5/F5", "BIG-AFM-I7800", F5_I,
            "官网规格表一列同时覆盖 i7600 与 i7800。库内整串是 BIG-AFM-I7800。没有并进 BIG-AFM-I7600。整条待核。"),
    pending("SEC-00079", "F5/F5", "BIG-APM-2000S-B",
            "https://techdocs.f5.com/kb/en-us/products/big-ip_ltm/manuals/product/pg-2000s2200s/6.html",
            "官网平台手册标题是 2000 Series，规格表覆盖 2000 Series platform。库内整串是 BIG-APM-2000S-B。没有并进其他 2000S 写法。整条待核。"),
    missing("SEC-00080", "F5/F5", "FP-1010", F5_FP,
            "F5 官网能打开的 FirePass 诊断页只列 FirePass 1200、4100、4300，没有 FP-1010。中关村、太平洋、京东检索到的是 Cisco Firepower 1010 或 H3C F1010，不是库内整串。"),
    missing("SEC-00081", "F5/F5", "FP-1020", F5_FP,
            "官网 FirePass 诊断页没有 FP-1020。没有并进 FP-1010。中关村、太平洋、京东没有打开标题正好是 FP-1020 的产品页。"),
    missing("SEC-00082", "F5/F5", "FP-1030", F5_FP,
            "官网 FirePass 诊断页没有 FP-1030。中关村、太平洋、京东没有打开标题正好是 FP-1030 的产品页。"),
    pending("SEC-00083", "F5/F5", "FP-4010", F5_FP,
            "官网 FirePass 诊断页写的是 FirePass 4100，没有 FP-4010。相近型号不能确认是库内整串。整条待核。"),
    pending("SEC-00084", "F5/F5", "FP-4020", F5_FP,
            "官网 FirePass 诊断页只有 FirePass 4100，没有 FP-4020。没有并进 FP-4010。整条待核。"),
    pending("SEC-00085", "F5/F5", "FP-4030", F5_FP,
            "官网 FirePass 诊断页只有 FirePass 4100，没有 FP-4030。整条待核。"),
    pending("SEC-00086", "F5/F5", "FP-4040", F5_FP,
            "官网 FirePass 诊断页只有 FirePass 4100，没有 FP-4040。整条待核。"),
    pending("SEC-00087", "F5/F5", "FP-4110", F5_FP,
            "官网知识库写 FirePass 4100，没有 FP-4110 规格表。没有把 4300 平台规格抄过来。整条待核。"),
    pending("SEC-00088", "F5/F5", "FP-4120", F5_FP,
            "官网 FirePass 诊断页只有 FirePass 4100，没有 FP-4120。整条待核。"),
    pending("SEC-00089", "F5/F5", "FP-4130", F5_FP,
            "官网 FirePass 诊断页只有 FirePass 4100，没有 FP-4130。整条待核。"),
    pending("SEC-00090", "F5/F5", "FP-4140", F5_FP,
            "官网 FirePass 诊断页只有 FirePass 4100，没有 FP-4140。整条待核。"),
    pending("SEC-00091", "F5/F5", "FP-4320", F5_4300,
            "官网 4300 平台规格标题是 4300 platform，没有 FP-4320。没有把 4300 规格抄过来。整条待核。"),
    pending("SEC-00092", "F5/F5", "FP-4340", F5_4300,
            "官网 4300 平台规格没有 FP-4340。没有并进 FP-4320。整条待核。"),
    pending("SEC-00093", "GIGAMON/GIGAMON", "GIGAMON-GVS-HC101",
            "https://www.gigamon.com/content/dam/resource-library/english/data-sheet/ds-gigavue-hc-series.pdf",
            "当前官网 HC 系列数据手册型号是 GigaVUE-HC1 等，没有库内整串 GIGAMON-GVS-HC101。没有并进已有规格的 GIGAVUE-HC1。整条待核。"),
    pending("SEC-00094", "GIGAMON/GIGAMON", "GIGAMON-GVS-TA10A",
            "https://docs.gigamon.com/pdfs/Content/Resources/PDF%20Library/GV-6100-Doc/GigaVUE-TA10-HardwareInstallationGuide-v61.pdf",
            "官网 TA10 安装手册写 GigaVUE-TA10A 和 GigaVUE TA Series-TA10A，24 口可扩到 48 口加 4 个 40Gb 口。库内整串是 GIGAMON-GVS-TA10A。口数是可变范围。整条待核，不改名。"),
    pending("SEC-00096", "GIGAMON/GIGAMON", "GIGAVUE-HC2",
            "https://docs.gigamon.com/pdfs/Content/Resources/PDF%20Library/GV-6300-Doc/GigaVUE-HC2-HardwareInstallationGuide-v63.pdf",
            "官网安装手册标题是 GigaVUE-HC2。库内整串是 GIGAVUE-HC2，大小写对不上。口数随模块变化，最多 96 口。整条待核，不改名，不写规格。"),
    pending("SEC-00098", "GIGAMON/GIGAMON", "GIVAVUE-HB1",
            "https://docs.gigamon.com/pdfs/Content/Resources/PDF%20Library/GV-5600-Doc/GigaVUE-HVUE-AdministrationGuide-v560002.pdf",
            "库内整串是 GIVAVUE-HB1，少了字母。官网型号是 GigaVUE-HB1。少一个字母不互并，不改名。整条待核。"),
    pending("SEC-00099", "GIGAMON/GIGAMON", "GVS-HB101-0416",
            "https://docs.gigamon.com/pdfs/Content/Resources/PDF%20Library/GV-5600-Doc/GigaVUE-HVUE-AdministrationGuide-v560002.pdf",
            "官网管理手册写的是 GigaVUE-HB1，没有打开标题正好是 GVS-HB101-0416 的规格表。没有并进 GIVAVUE-HB1。整条待核。"),
    pending("SEC-00100", "Imperva/Imperva", "SS-DAM-X25-H1",
            "https://www.imperva.com/support/eos-policy/",
            "官网停产清单列名是 X2510，没有库内整串 SS-DAM-X25-H1。旧数据手册地址现在返回的是网页，不是 PDF。整条待核。"),
    pending("SEC-00101", "Infoblox/Infoblox", "PT1405",
            "https://docs.infoblox.com/space/IIGF1SA/13566064/Infoblox%20Advanced%20Appliance%20PT-1405%20Product%20Overview",
            "官网标题是 Advanced Appliance PT-1405。库内整串是 PT1405，少了连字符。页面又写 Optional 10GbE or 1GBE SFP+/SFP，口数是可选配置。整条待核，不改名。"),
    pending("SEC-00103", "Infoblox/Infoblox", "TE-2225",
            "https://docs.infoblox.com/space/IIGF2SA/36801946/System%2C+Environmental%2C+and+Power+Specifications",
            "官网安装指南写的是 Infoblox 2205 Series，功耗行是 TE-22x5-BASE-AC 等，不是库内整串 TE-2225。可选 1 GbE SFP 或 10 GbE SFP+，口数随选配变化。整条待核。"),
    pending("SEC-00104", "Infoblox/Infoblox", "TE-4010",
            "https://docs.infoblox.com/space/IIGFIIPNINP/14516392",
            "官网安装指南标题是 Infoblox-4010 Rev-1，并写 SFP 装上后后面 RJ-45 会停用。库内整串是 TE-4010。口数随选配变化。整条待核。"),
    pending("SEC-00106", "Infoblox/Infoblox", "TE-810-NS1GRID-AC",
            "https://docs.infoblox.com/space/800SeriesInstallGuide/36834715/Trinzic%20TE-810%20and%20TE-820%20Product%20Overview",
            "官网概述写 Trinzic TE-810，没有 TE-810-NS1GRID-AC 这一订货行。后缀不互并。整条待核。"),
    pending("SEC-00107", "Infoblox/Infoblox", "TE-825-NS1GD-AC",
            "https://docs.infoblox.com/space/IIG8SA/13434950/System%2C+Environmental%2C+and+Power+Specifications",
            "官网 805 系列规格写 TE-815 and TE-825=106W，没有 TE-825-NS1GD-AC。后缀不互并。整条待核。"),
    pending("SEC-00108", "ITLS/ITLS", "AISVA-500 Y20",
            "https://www.monitorapp.com/en/products/aisva",
            "库内厂商是 ITLS/ITLS。MonitorApp 产品页没有 AISVA-500 Y20 规格表。没有并进其他 AISVA 写法。整条待核。"),
    pending("SEC-00109", "ITLS/ITLS", "AIWAF-500 Y20",
            "https://www.itls.co.kr/?page_id=793",
            "ITLS 现网页规格表列名是 500_Y25，不是 AIWAF-500 Y20。下划线和代际后缀不互并。整条待核。"),
    {
        "standard_id": "SEC-00110", "brand": "Palo Alto Networks/Palo Alto Networks", "model": "PA-220",
        "disposition": "完全匹配", "new_model": "PA-220", "alias": None,
        "url": PA220_URL, "pdf": "PA-220_Datasheet_20220322.pdf",
        "fields": fields(
            ("Table 1: PA-220 Performance and Capacities", "Firewall throughput (HTTP/appmix)", "545/535 Mbps"),
            ("Table 1: PA-220 Performance and Capacities", "Threat Prevention throughput (HTTP/appmix)", "265/320 Mbps"),
            ("Table 1: PA-220 Performance and Capacities", "IPsec VPN throughput", "550 Mbps"),
            ("Table 1: PA-220 Performance and Capacities", "Max sessions", "64,000"),
            ("Table 1: PA-220 Performance and Capacities", "New sessions per second", "4,200"),
            ("Table 3: PA-220 Hardware Specifications", "I/O", "10/100/1000 (8)"),
            ("Table 3: PA-220 Hardware Specifications", "Management I/O",
             "10/100/1000 out-of-band management port (1)；RJ-45 console port (1)；USB port (1)；Micro USB console port (1)"),
            ("Table 3: PA-220 Hardware Specifications", "Storage Capacity", "32 GB eMMC"),
            ("Table 3: PA-220 Hardware Specifications", "Power Supply (Avg/Max Power Consumption)",
             "Optional: dual redundant 40 W (21 W / 25 W)"),
            ("Table 3: PA-220 Hardware Specifications", "Input Voltage (Input Frequency)", "100–240 VAC (50–60Hz)"),
            ("Table 3: PA-220 Hardware Specifications", "Max Current Consumption",
             "Firewall: 1.75 A @ 12 VDC; Power supply (AC side): 1.5A"),
            ("Table 3: PA-220 Hardware Specifications", "Dimensions", "1.62” H x 6.29” D x 8.07” W"),
            ("Table 3: PA-220 Hardware Specifications", "Weight (Standalone Device/As Shipped)", "3.0 lbs / 5.4 lbs"),
            ("Table 3: PA-220 Hardware Specifications", "Safety", "cTUVus, CB"),
            ("Table 3: PA-220 Hardware Specifications", "EMI", "FCC Class B, CE Class B, VCCI Class B"),
            ("Table 3: PA-220 Hardware Specifications", "Environment",
             "Operating temperature: 32° to 104° F, 0° to 40° C；Non-operating temperature: -4° to 158° F, -20° to 70° C；Passive cooling"),
        ),
        "basis": "官网 PA-220 数据手册标题正好是 PA-220。只抄这一份手册。业务口 10/100/1000 (8) 已写入。管理口、Console、USB 按原文收录，不计入业务口。手册没有写 U 或 RU，不补机架高度，已有 rack_units 仍是 1。",
    },
    pending("SEC-00115", "Palo Alto Networks/Palo Alto Networks", "PA-500",
            "https://media.paloaltonetworks.com/documents/specsheet-pa-500-specsheet-es.pdf",
            "官网英文 PA-500 规格书地址 404。西班牙文官方规格书写 PA-500，IPSec 吞吐 pdftotext 读成 5 0 Mbps。德文官方规格书同一栏是 50 Mbit/s。两份文档同一栏数字对不上。当前 PA-500 Series 数据手册没有 PA-500 这一列。整条待核。"),
    {
        "standard_id": "SEC-00121", "brand": "Palo Alto Networks/Palo Alto Networks", "model": "PA-550",
        "disposition": "系列级参数", "new_model": "PA-550", "alias": None,
        "url": PA500S_URL, "pdf": "SHARED_PA-500_Series_Datasheet.pdf",
        "fields": fields(
            ("Table 1. PA-500 Series NGFWs Performance and Capacities", "Firewall throughput (appmix)", "6.5 Gbps"),
            ("Table 1. PA-500 Series NGFWs Performance and Capacities", "Threat Prevention throughput (appmix)", "4.5 Gbps"),
            ("Table 1. PA-500 Series NGFWs Performance and Capacities", "IPsec VPN throughput", "4.0 Gbps"),
            ("Table 1. PA-500 Series NGFWs Performance and Capacities", "Max concurrent sessions", "398K"),
            ("Table 1. PA-500 Series NGFWs Performance and Capacities", "New sessions per second", "70K"),
            ("Table 1. PA-500 Series NGFWs Performance and Capacities", "Virtual systems (base/max)", "1/5"),
            ("Table 3. PA-500 Series Hardware Specifications", "I/O",
             "PA-550: 1G RJ45 (10), 1G RJ45 bypass (2),1G SFP (2), 1G/10G SFP/SFP+ (2)"),
            ("Table 3. PA-500 Series Hardware Specifications", "Management I/O",
             "PA-520, PA-520-5G, PA-540, PA-545-POE, PA-550, PA-555-POE, PA-560: 10/100/1000 out-of-band management port (1), USB port (1), RJ45 console port (1), and USB-C console port (1)"),
            ("Table 3. PA-500 Series Hardware Specifications", "Storage Capacity",
             "PA-520, PA-520-5G, PA-540, PA-545-POE, PA-550, PA-555-POE: 120 GB"),
            ("Table 3. PA-500 Series Hardware Specifications", "Max Power Consumption", "PA-550 57W"),
            ("Table 3. PA-500 Series Hardware Specifications", "Max BTU/hr", "PA-550: 195"),
            ("Table 3. PA-500 Series Hardware Specifications", "Input Voltage (Input Frequency)", "100–240 VAC (50-60 Hz)"),
            ("Table 3. PA-500 Series Hardware Specifications", "Maximum Current Consumption", "PA-550: 5 A @ 12 VDC"),
            ("Table 3. PA-500 Series Hardware Specifications", "Dimensions", "PA-550, PA-560: 1.74” H x 12.1” D x 13” W"),
            ("Table 3. PA-500 Series Hardware Specifications", "Weight (Standalone Device and As Shipped)",
             "PA-550: 11.2 lbs/15.6 lbs"),
            ("Table 3. PA-500 Series Hardware Specifications", "Safety", "cTUVus and CB"),
            ("Table 3. PA-500 Series Hardware Specifications", "EMI",
             "PA-520, PA-540, PA-545-POE, PA-550, PA-555-POE, PA-560: FCC Class A, CE Class A, and VCCI Class A"),
            ("Table 3. PA-500 Series Hardware Specifications", "Environment",
             "Operating temperature: 32°F to 104°F, 0°C to 40°C；Nonoperating temperature: -4°F to 158°F, -20°C to 70°C"),
            ("Table 3. PA-500 Series Hardware Specifications", "Cooling",
             "Passive cooling: PA-501, PA-505, PA-510, PA-520, PA-520-5G, PA-540, PA-545-POE, PA-550, and PA-555-POE"),
        ),
        "basis": "官网 PA-500 Series 数据手册性能表和硬件表都有正好是 PA-550 的列或行。只抄 PA-550，通栏只抄写明适用于本型号或未拆型号的系列行。业务口按 PA-550 那一行写入。管理口、Console、USB 按原文收录。手册没有单独给 PA-550 写 U 或 RU，不补机架高度。",
    },
    pending("SEC-00122", "Palo Alto Networks/Palo Alto Networks", "PA-7000",
            "https://www.paloaltonetworks.com/apps/pan/public/downloadResource?pagePath=%2Fcontent%2Fpan%2Fen_US%2Fresources%2Fdatasheets%2Fpa-7000-series",
            "官网 PA-7000 Series 数据手册整机列名是 PA-7050 与 PA-7080，另有 PA-7000 NPC 板卡列。没有正好是 PA-7000 的整机列。没有并进已有规格的 PA-7050、PA-7080。整条待核。"),
    {
        "standard_id": "SEC-00125", "brand": "Palo Alto Networks/Palo Alto Networks", "model": "PA-820",
        "disposition": "系列级参数", "new_model": "PA-820", "alias": None,
        "url": PA800_URL, "pdf": "SHARED_PA-800_Series_Datasheet_20230714.pdf",
        "fields": fields(
            ("Table 1: PA-800 Series Performance and Capacities", "Firewall throughput (HTTP/appmix)", "1.6/1.5 Gbps"),
            ("Table 1: PA-800 Series Performance and Capacities", "Threat Prevention throughput (HTTP/appmix)", "790/840 Mbps"),
            ("Table 1: PA-800 Series Performance and Capacities", "IPsec VPN throughput", "1.4 Gbps"),
            ("Table 1: PA-800 Series Performance and Capacities", "Max concurrent sessions", "128,000"),
            ("Table 1: PA-800 Series Performance and Capacities", "New sessions per second", "8,100"),
            ("Table 3: PA-800 Series Hardware Specifications", "I/O", "PA-820: 10/100/1000 (4), Gigabit SFP (8)"),
            ("Table 3: PA-800 Series Hardware Specifications", "Management I/O",
             "10/100/1000 out-of-band management port (1)；10/100/1000 high availability (2)；RJ-45 console port (1)；USB port (1)；Micro USB console port (1)"),
            ("Table 3: PA-800 Series Hardware Specifications", "Storage Capacity", "240 GB SSD"),
            ("Table 3: PA-800 Series Hardware Specifications", "Power Supply", "PA-820: Fixed AC 200 W power supply (1)"),
            ("Table 3: PA-800 Series Hardware Specifications", "Power Consumption", "Maximum: PA-820: 120 W；Average: PA-820: 41 W"),
            ("Table 3: PA-800 Series Hardware Specifications", "Input Voltage (Input Frequency)", "100–240 VAC (50–60 Hz)"),
            ("Table 3: PA-800 Series Hardware Specifications", "Max Current Consumption", "PA-820: 1.0 A @ 100 VAC, 0.5 A @ 240 VAC"),
            ("Table 3: PA-800 Series Hardware Specifications", "Max Inrush Current", "PA-820: 0.4 A @ 230 VAC, 0.96 A @ 120 VAC"),
            ("Table 3: PA-800 Series Hardware Specifications", "Rack Mount (Dimensions)",
             "PA-820: 1U, 19” standard rack (1.75” H x 14” D x 17.125” W)"),
            ("Table 3: PA-800 Series Hardware Specifications", "Weight (Standalone Device/As Shipped)", "PA-820: 11 lbs / 18 lbs"),
            ("Table 3: PA-800 Series Hardware Specifications", "Safety", "cTUVus, CB"),
            ("Table 3: PA-800 Series Hardware Specifications", "EMI", "FCC Class A, CE Class A, VCCI Class A"),
            ("Table 3: PA-800 Series Hardware Specifications", "Environment",
             "Operating temperature: 32°F to 104°F, 0°C to 40°C；Nonoperating temperature: -4°F to 158°F, -20°C to 70°C"),
            ("Table 3: PA-800 Series Hardware Specifications", "Airflow", "Front to back"),
        ),
        "basis": "官网 PA-800 Series 数据手册性能表有正好是 PA-820 的列，硬件表 PA-820 行写明固定接口。只抄 PA-820，没有抄 PA-850。Max BTU/hr 只有系列通栏 256，没有拆到 PA-820，不抄。写了 1U，只放进规格正文，已有 rack_units 仍是 1，没有改。",
    },
    pending("SEC-00126", "Palo Alto Networks/Palo Alto Networks", "PA-850", PA800_URL,
            "官网 PA-800 Series 数据手册有正好是 PA-850 的列。I/O 写成 PA-850: 10/100/1000 (4), Gigabit SFP (8) or PA-850: 10/100/1000 (4), Gigabit SFP (4), 10 Gigabit SFP+ (4)。口数是两种配置，整条待核。官网页已打开，没有记成仍未找到。"),
    missing("SEC-00127", "Qlogic/Qlogic", "SANbox 5600",
            "https://www.marvell.com/products/fibre-channel-adapters-and-controllers/documents.html",
            "QLogic/Marvell 现网文档页没有 SANbox 5600。旧官网地址归档返回 404。中关村、太平洋、京东没有打开标题正好是 SANbox 5600 的产品页。"),
    pending("SEC-00128", "Radware/Radware", "OnDemand Switch 1 XL",
            "https://www.radware.com/products/appwall-models/",
            "官网型号页写了 AppWall OnDemand Switch 1 XL，但 Technical Specifications 没有展开出规格表。归档 AppWall 规格 PDF 只有 OnDemand Switch VL 列。没有并进已有规格的 OnDemand Switch VL。整条待核。"),
    pending("SEC-00130", "Riverbed/Riverbed", "CX 5070",
            "https://support.riverbed.com/bin/support/static/ei2rup2l0fegpmr2sgjt1cggc4/html/7kdai6aul199rc1crcghv0l4tp/sh_cx_9.6_icg_html/sh_cx_9.6_icg/app_spec_xx70.html",
            "官网规格页标题是 CX5070 and CX7070 specifications，列名是 CX5070 M/H。库内整串是 CX 5070，空格对不上，也不能选定 M 或 H。Included bypass ports/max # ports 写 4/20，口数是可变范围。整条待核。"),
    missing("SEC-00131", "Sandvine/Sandvine", "PacketLogic 7810v",
            "https://www.sandvine.com/hubfs/Sandvine_Redesign_2019/Downloads/Datasheets/Sandvine_DS_PacketLogic8000_Platform%20AW%2020190603.pdf",
            "官网现网数据手册是 PacketLogic 8000，支持页没有 PacketLogic 7810v。中关村、太平洋、京东没有打开标题正好是 PacketLogic 7810v 的产品页。后缀 v 不互并。"),
    pending("SEC-00132", "Sophos/Sophos", "XG210",
            "https://community.sophos.com/cfs-file/__key/communityserver-discussions-components-files/126/220415-sophos_2D00_xg_2D00_series_2D00_hardware_2D00_br.pdf",
            "Sophos 社区硬件手册列名是 XG 210，产品矩阵写 Ports/Slots (Max Ports) 8/1 (16)。库内整串是 XG210，没有空格。最大口数含可选 Flexi Port，是可变范围。整条待核，不改名。"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    expected = [
        "SEC-00067", "SEC-00068", "SEC-00069", "SEC-00070", "SEC-00071", "SEC-00072", "SEC-00073",
        "SEC-00074", "SEC-00075", "SEC-00076", "SEC-00077", "SEC-00078", "SEC-00079", "SEC-00080",
        "SEC-00081", "SEC-00082", "SEC-00083", "SEC-00084", "SEC-00085", "SEC-00086", "SEC-00087",
        "SEC-00088", "SEC-00089", "SEC-00090", "SEC-00091", "SEC-00092", "SEC-00093", "SEC-00094",
        "SEC-00096", "SEC-00098", "SEC-00099", "SEC-00100", "SEC-00101", "SEC-00103", "SEC-00104",
        "SEC-00106", "SEC-00107", "SEC-00108", "SEC-00109", "SEC-00110", "SEC-00115", "SEC-00121",
        "SEC-00122", "SEC-00125", "SEC-00126", "SEC-00127", "SEC-00128", "SEC-00130", "SEC-00131",
        "SEC-00132",
    ]
    if ids != expected:
        raise RuntimeError(ids)
    if set(ids) & set(SKIP):
        raise RuntimeError("skip overlap")
    writes = [row for row in ROWS if row["fields"]]
    if [row["standard_id"] for row in writes] != ["SEC-00110", "SEC-00121", "SEC-00125"]:
        raise RuntimeError(writes)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"待核": 42, "仍未找到": 5, "完全匹配": 1, "系列级参数": 2}:
        raise RuntimeError(counts)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_backfill_b2_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def snapshot(item: SecurityDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_match_method, item.source_url,
        item.original_price, item.template_id, item.rack_units, item.is_archived, item.manufacturer,
    )


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47814:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47814, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    skip_before = {}
    for standard_id, (spec_id, rack) in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or float(item.rack_units) != float(rack):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
        skip_before[standard_id] = snapshot(item)
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47815
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-2",
            source="官网",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site="paloaltonetworks.com",
            page_url=row["url"],
            collect_date="2026-12-22",
            channel_type="官网",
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
        item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != [47815, 47816, 47817]:
        raise RuntimeError(new_ids)
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() < 47817:
        db.execute(text("SELECT setval('device_spec_product_id_seq', 47817, true)"))
    for standard_id, old in skip_before.items():
        if snapshot(one(db, standard_id)) != old:
            raise RuntimeError(standard_id)
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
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
    detail, params, pending_ws, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    if detail.cell(51, 2).value != "SEC-00066" or detail.cell(52, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    param_row = params.max_row + 1
    pending_row = pending_ws.max_row + 1
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        if written:
            summary_text = "；".join(f"{name} {value}" for _, name, value in row["fields"][:4])
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            "高" if written else None, "官网" if written else None, "Palo Alto官网" if written else None,
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 52 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 16, 1, "第二批 50 条")
    _put(summary, 17, 1, "窗口 SEC-00067 到 SEC-00132。已有规格的 16 条跳过。")
    _put(summary, 18, 1, "完全匹配")
    _put(summary, 18, 2, counts["完全匹配"])
    _put(summary, 19, 1, "系列级参数")
    _put(summary, 19, 2, counts["系列级参数"])
    _put(summary, 20, 1, "三方")
    _put(summary, 20, 2, counts["三方"])
    _put(summary, 21, 1, "仍未找到")
    _put(summary, 21, 2, counts["仍未找到"])
    _put(summary, 22, 1, "待核")
    _put(summary, 22, 2, counts["待核"])
    _put(summary, 23, 1, "并入别名")
    _put(summary, 23, 2, counts["并入别名"])
    _put(summary, 24, 1, "改名")
    _put(summary, 24, 2, counts["写法偏差改名"])
    _put(summary, 25, 1, "新规格号")
    _put(summary, 25, 2, "47815-47817")
    _put(summary, 26, 1, "明细结束行")
    _put(summary, 26, 2, 101)
    if detail.cell(101, 2).value != "SEC-00132" or detail.cell(102, 2).value:
        raise RuntimeError("detail tail")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 101, counts)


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

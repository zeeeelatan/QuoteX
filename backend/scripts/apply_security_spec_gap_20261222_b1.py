"""安全库第一批 50 条补采。窗口 SEC-00001 到 SEC-00066，已有规格的跳过不改。"""
from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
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
A10_2023_URL = (
    "https://web.archive.org/web/20230804184235/"
    "https://www.a10networks.com/wp-content/uploads/A10-DS-Thunder-CFW-Physical-Appliance-Specifications.pdf"
)
A10_2023_PDF = "SHARED_A10_Thunder_CFW_Physical_Appliance_Spec_20230804.pdf"
A10_CAP_URL = "https://www.a10networks.com/wp-content/uploads/A10-SB-19201-EN.pdf"
A10_CAP_PDF = "SHARED_A10_CAP_Brief_A10-SB-19201-EN.pdf"
SKIP = {
    "SEC-00009": (36955, 1),
    "SEC-00010": (36963, 1),
    "SEC-00023": (37315, 14),
    "SEC-00024": (37341, 1),
    "SEC-00026": (37319, 2),
    "SEC-00027": (37316, 1),
    "SEC-00034": (36918, 2),
    "SEC-00035": (36914, 2),
    "SEC-00036": (36908, 3),
    "SEC-00048": (36982, 2),
    "SEC-00053": (37140, 1),
    "SEC-00055": (37105, 1),
    "SEC-00056": (37054, 1),
    "SEC-00057": (37041, 1),
    "SEC-00058": (37025, 1),
    "SEC-00059": (36983, 2),
}


def fields(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


A10_COMMON_TAIL = (
    ("Hardware Specifications", "Operating Ranges", "Temperature 0° - 40° C | Humidity 5% - 95%"),
    ("Hardware Specifications", "Standard Warranty", "90-day Hardware and Software"),
)

ROWS = [
    {
        "standard_id": "SEC-00001", "brand": "3com/3com", "model": "TIPPINGPOINT 1200E",
        "disposition": "待核", "new_model": "TIPPINGPOINT 1200E", "alias": None,
        "url": "https://tmc.tippingpoint.com/TMC/ShowDocuments?contentId=pb_1018_rev_d_e_eol___v6.pdf&parentFolderId=announcements",
        "pdf": None, "fields": [],
        "basis": "没有并进库内另一条 TippingPoint 1200E。官网停售公告写 TippingPoint 1200E，并分成铜口、光纤、铜口加光纤三款订货。库内整串是 TIPPINGPOINT 1200E，大小写和空格都对不上，也不能选定其中一款的口数。整条待核，不改名，不写规格。",
    },
    {
        "standard_id": "SEC-00002", "brand": "3com/3com", "model": "TIPPINGPOINT 200E",
        "disposition": "待核", "new_model": "TIPPINGPOINT 200E", "alias": None,
        "url": "https://support.hpe.com/hpesc/public/api/document/sf000087750en_us/Devices%20Compatibility%20Matrix%20E0706P11.pdf",
        "pdf": None, "fields": [],
        "basis": "没有并进库内另一条 200E。HPE 兼容矩阵写 3Com TippingPoint 200E，没有规格表。第三方手册标题是 TippingPoint 200E，不是库内整串，也不在中关村、太平洋、京东。不能确认同一写法，整条待核。",
    },
    {
        "standard_id": "SEC-00003", "brand": "3com/3com", "model": "TIPPINGPOINT 2400",
        "disposition": "待核", "new_model": "TIPPINGPOINT 2400", "alias": None,
        "url": "https://tmc.tippingpoint.com/TMC/ShowDocuments?contentId=pb_1018_rev_d_e_eol___v6.pdf&parentFolderId=announcements",
        "pdf": None, "fields": [],
        "basis": "官网停售公告只有 TippingPoint 2400E，没有不带 E 的 TippingPoint 2400。不能把 2400E 的规格抄到 2400。整条待核。",
    },
    {
        "standard_id": "SEC-00004", "brand": "3com/3com", "model": "TIPPINGPOINT 2400E",
        "disposition": "待核", "new_model": "TIPPINGPOINT 2400E", "alias": None,
        "url": "https://tmc.tippingpoint.com/TMC/ShowDocuments?contentId=pb_1018_rev_d_e_eol___v6.pdf&parentFolderId=announcements",
        "pdf": None, "fields": [],
        "basis": "官网停售公告写 TippingPoint 2400E，并分成铜口、光纤、铜口加光纤三款。库内整串大小写对不上，口数也不能选定一款。整条待核。",
    },
    {
        "standard_id": "SEC-00005", "brand": "A10/A10", "model": "Thunder-1040 CFW",
        "disposition": "待核", "new_model": "Thunder-1040 CFW", "alias": None,
        "url": A10_2023_URL, "pdf": None, "fields": [],
        "basis": "2023 官网规格表表头拆成 Thunder 与 1040 CFW，拼回去是 Thunder 1040 CFW。同一列又分出 Hardware Bypass Model，1 GE 写成 5 与 1 + 4 (Bypass)，25 GE 写成 0 与 2 (Optical Bypass)。CAP 简介同一型号 Concurrent Sessions 写 32 Million，2023 规格表写 24 Million。口数有旁路型号，两份官网同一栏数字对不上，整条待核。",
    },
    {
        "standard_id": "SEC-00006", "brand": "A10/A10", "model": "Thunder-14045 CFW",
        "disposition": "待核", "new_model": "Thunder-14045 CFW", "alias": None,
        "url": A10_2023_URL, "pdf": None, "fields": [],
        "basis": "2023 官网规格表这一列写成 Thunder 14045 CFW，下面又写 Dual Modules。库内型号没有 Dual Modules。不能确认是同一列，不写。",
    },
    {
        "standard_id": "SEC-00007", "brand": "A10/A10", "model": "Thunder-3040 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 3040 CFW", "alias": "Thunder-3040 CFW",
        "url": A10_CAP_URL, "pdf": A10_CAP_PDF,
        "fields": fields(
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Throughput", "30 Gbps"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Application CPS", "280K"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Concurrent Sessions", "64 Million"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "SSLi Throughput", "2.5 Gbps"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "SSLi CPS", "RSA: 8K；ECDHE: 4.5K"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "1 GE Copper", "6"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "1 GE Fiber (SFP)", "2"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "1/10 GE Fiber (SFP+)", "4"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Management Ports", "1 x Ethernet Mgmt port, 1 x RJ-45 console port"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Processor", "Intel Xeon 4-core"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Memory (ECC RAM)", "16 GB"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Storage", "SSD"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Hardware Acceleration", "Software"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Switching/Routing", "Software"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "SSL Security Processor ('S' Models)", "Yes"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 17.45 (D)"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Rack Units (Mountable)", "1U"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Unit Weight", "20.6 lbs"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Power Supply (DC option available)", "Dual 600W RPS"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Power Consumption (Typical/Max)", "180W / 240W"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Heat in BTU/hour (Typical/Max)", "615 / 819"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Cooling Fan", "Hot Swap Smart Fans"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Operating Ranges", "Temperature 0° - 40° C | Humidity 5% - 95%"),
            ("CLOUD ACCESS PROXY HARDWARE APPLIANCES SPECS", "Standard Warranty", "90-Day Hardware and Software"),
        ),
        "basis": "官网 CAP 简介规格表表头拆成 THUNDER 与 3040 CFW，拼回去是 Thunder 3040 CFW。库内是 Thunder-3040 CFW，只差连字符和空格，按官网改名，原型号记入别名。只抄 3040 CFW 这一列。1/10 GE 脚注 *5 为 10Gbps speed only。管理口和 Console 不是业务口，仍按原文收录。写了 1U，只放进规格正文，rack_units 仍是 1，没有改。",
    },
    {
        "standard_id": "SEC-00008", "brand": "A10/A10", "model": "Thunder-3050S CFW",
        "disposition": "仍未找到", "new_model": "Thunder-3050S CFW", "alias": None,
        "url": "https://www.a10networks.com/wp-content/uploads/A10-DS-Thunder-CFW.pdf",
        "pdf": None, "fields": [],
        "basis": "当前官网 CFW 规格表、2023 官网 CFW 规格表和 CAP 简介都没有 3050S CFW。停售页有 Thunder 3040(S)，没有 3050S CFW。中关村、太平洋、京东没有标题正好是库内整串的页面。",
    },
    {
        "standard_id": "SEC-00011", "brand": "A10/A10", "model": "Thunder-4440 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 4440 CFW", "alias": "Thunder-4440 CFW",
        "url": A10_2023_URL, "pdf": A10_2023_PDF,
        "fields": fields(
            ("Thunder CFW Physical Appliance Specifications", "Throughput", "70 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "Layer 4 CPS", "1.6 Million"),
            ("Thunder CFW Physical Appliance Specifications", "Concurrent Sessions", "64 Million"),
            ("Thunder CFW Physical Appliance Specifications", "FW Rules", "32K"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi Throughput", "8 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi CPS", "RSA: 22K；ECDHE: 10K"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Throughput", "30 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Tunnels", "10K"),
            ("Thunder CFW Physical Appliance Specifications", "IKE Gateways", "10K"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE (BASE-T)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE Fiber (SFP)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1/10 GE Fiber (SFP+)", "24"),
            ("Thunder CFW Physical Appliance Specifications", "25 GE Fiber (SFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "40 GE Fiber (QSFP+)", "4"),
            ("Thunder CFW Physical Appliance Specifications", "100 GE Fiber (QSFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port, Lights Out Management"),
            ("Thunder CFW Physical Appliance Specifications", "Processor", "Intel Xeon 6-core"),
            ("Thunder CFW Physical Appliance Specifications", "Memory (ECC RAM)", "32 GB"),
            ("Thunder CFW Physical Appliance Specifications", "Storage", "SSD"),
            ("Thunder CFW Physical Appliance Specifications", "Hardware Acceleration", "2 x FTA-4"),
            ("Thunder CFW Physical Appliance Specifications", "TLS/SSL Security Acceleration", "Hardware on S model"),
            ("Thunder CFW Physical Appliance Specifications", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            ("Thunder CFW Physical Appliance Specifications", "Rack Units (mountable)", "1U"),
            ("Thunder CFW Physical Appliance Specifications", "Unit Weight", "32.5 lbs"),
            ("Thunder CFW Physical Appliance Specifications", "Power Supply (DC option available)", "Dual 1100W RPS；80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            ("Thunder CFW Physical Appliance Specifications", "Power Consumption (typical/max)", "360W / 445W"),
            ("Thunder CFW Physical Appliance Specifications", "Heat in BTU/hour (typical/max)", "1,229 / 1,519"),
            ("Thunder CFW Physical Appliance Specifications", "Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            *A10_COMMON_TAIL,
        ),
        "basis": "2023 官网规格表表头拆成 Thunder 与 4440 CFW，拼回去是 Thunder 4440 CFW。库内连字符按官网改名，原型号记入别名。只抄这一列。写了 1U，只放进规格正文，已有 rack_units 不改。",
    },
    {
        "standard_id": "SEC-00012", "brand": "A10/A10", "model": "Thunder-5440 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 5440 CFW", "alias": "Thunder-5440 CFW",
        "url": A10_2023_URL, "pdf": A10_2023_PDF,
        "fields": fields(
            ("Thunder CFW Physical Appliance Specifications", "Throughput", "90 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "Layer 4 CPS", "2.6 Million"),
            ("Thunder CFW Physical Appliance Specifications", "Concurrent Sessions", "128 Million"),
            ("Thunder CFW Physical Appliance Specifications", "FW Rules", "64K"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi Throughput", "15 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi CPS", "RSA: 35K；ECDHE: 20K"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Throughput", "35 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Tunnels", "20K"),
            ("Thunder CFW Physical Appliance Specifications", "IKE Gateways", "20K"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE (BASE-T)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE Fiber (SFP)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1/10 GE Fiber (SFP+)", "24"),
            ("Thunder CFW Physical Appliance Specifications", "25 GE Fiber (SFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "40 GE Fiber (QSFP+)", "4"),
            ("Thunder CFW Physical Appliance Specifications", "100 GE Fiber (QSFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port, Lights Out Management"),
            ("Thunder CFW Physical Appliance Specifications", "Processor", "Intel Xeon 12-core"),
            ("Thunder CFW Physical Appliance Specifications", "Memory (ECC RAM)", "64 GB"),
            ("Thunder CFW Physical Appliance Specifications", "Storage", "SSD"),
            ("Thunder CFW Physical Appliance Specifications", "Hardware Acceleration", "2 x FTA-4"),
            ("Thunder CFW Physical Appliance Specifications", "TLS/SSL Security Acceleration", "Hardware on S model"),
            ("Thunder CFW Physical Appliance Specifications", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            ("Thunder CFW Physical Appliance Specifications", "Rack Units (mountable)", "1U"),
            ("Thunder CFW Physical Appliance Specifications", "Unit Weight", "32.5 lbs"),
            ("Thunder CFW Physical Appliance Specifications", "Power Supply (DC option available)", "Dual 1100W RPS；80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            ("Thunder CFW Physical Appliance Specifications", "Power Consumption (typical/max)", "360W / 445W"),
            ("Thunder CFW Physical Appliance Specifications", "Heat in BTU/hour (typical/max)", "1,229 / 1,519"),
            ("Thunder CFW Physical Appliance Specifications", "Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            *A10_COMMON_TAIL,
        ),
        "basis": "2023 官网规格表表头拆成 Thunder 与 5440 CFW，拼回去是 Thunder 5440 CFW。库内连字符按官网改名，原型号记入别名。只抄这一列。写了 1U，只放进规格正文。",
    },
    {
        "standard_id": "SEC-00013", "brand": "A10/A10", "model": "Thunder-5840 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 5840 CFW", "alias": "Thunder-5840 CFW",
        "url": A10_2023_URL, "pdf": A10_2023_PDF,
        "fields": fields(
            ("Thunder CFW Physical Appliance Specifications", "Throughput", "100 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "Layer 4 CPS", "3.5 Million"),
            ("Thunder CFW Physical Appliance Specifications", "Concurrent Sessions", "128 Million"),
            ("Thunder CFW Physical Appliance Specifications", "FW Rules", "64K"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi Throughput", "20 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi CPS", "RSA: 50K；ECDHE: 25K"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Throughput", "50 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Tunnels", "20K"),
            ("Thunder CFW Physical Appliance Specifications", "IKE Gateways", "20K"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE (BASE-T)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE Fiber (SFP)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1/10 GE Fiber (SFP+)", "24"),
            ("Thunder CFW Physical Appliance Specifications", "25 GE Fiber (SFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "40 GE Fiber (QSFP+)", "4"),
            ("Thunder CFW Physical Appliance Specifications", "100 GE Fiber (QSFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port, Lights Out Management"),
            ("Thunder CFW Physical Appliance Specifications", "Processor", "Intel Xeon 18-core"),
            ("Thunder CFW Physical Appliance Specifications", "Memory (ECC RAM)", "64 GB"),
            ("Thunder CFW Physical Appliance Specifications", "Storage", "SSD"),
            ("Thunder CFW Physical Appliance Specifications", "Hardware Acceleration", "2 x FTA-4"),
            ("Thunder CFW Physical Appliance Specifications", "TLS/SSL Security Acceleration", "Hardware on S model"),
            ("Thunder CFW Physical Appliance Specifications", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            ("Thunder CFW Physical Appliance Specifications", "Rack Units (mountable)", "1U"),
            ("Thunder CFW Physical Appliance Specifications", "Unit Weight", "32.5 lbs"),
            ("Thunder CFW Physical Appliance Specifications", "Power Supply (DC option available)", "Dual 1100W RPS；80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            ("Thunder CFW Physical Appliance Specifications", "Power Consumption (typical/max)", "375W / 470W"),
            ("Thunder CFW Physical Appliance Specifications", "Heat in BTU/hour (typical/max)", "1,280 / 1,604"),
            ("Thunder CFW Physical Appliance Specifications", "Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            *A10_COMMON_TAIL,
        ),
        "basis": "2023 官网规格表表头拆成 Thunder 与 5840 CFW，拼回去是 Thunder 5840 CFW。没有抄 5840-11 CFW。库内连字符按官网改名。写了 1U，只放进规格正文。",
    },
    {
        "standard_id": "SEC-00014", "brand": "A10/A10", "model": "Thunder-5840-11 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 5840-11 CFW", "alias": "Thunder-5840-11 CFW",
        "url": A10_2023_URL, "pdf": A10_2023_PDF,
        "fields": fields(
            ("Thunder CFW Physical Appliance Specifications", "Throughput", "100 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "Layer 4 CPS", "3.5 Million"),
            ("Thunder CFW Physical Appliance Specifications", "Concurrent Sessions", "128 Million"),
            ("Thunder CFW Physical Appliance Specifications", "FW Rules", "64K / 128K*2"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi Throughput", "25 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi CPS", "RSA: 50K；ECDHE: 28K"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Throughput", "55 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Tunnels", "20K / 64K *2"),
            ("Thunder CFW Physical Appliance Specifications", "IKE Gateways", "20K / 64K*2"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE (BASE-T)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE Fiber (SFP)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1/10 GE Fiber (SFP+)", "48"),
            ("Thunder CFW Physical Appliance Specifications", "25 GE Fiber (SFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "40 GE Fiber (QSFP+)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "100 GE Fiber (QSFP28)", "4"),
            ("Thunder CFW Physical Appliance Specifications", "Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port, Lights Out Management"),
            ("Thunder CFW Physical Appliance Specifications", "Processor", "Intel Xeon 18-core"),
            ("Thunder CFW Physical Appliance Specifications", "Memory (ECC RAM)", "64 GB /128 GB*2"),
            ("Thunder CFW Physical Appliance Specifications", "Storage", "SSD"),
            ("Thunder CFW Physical Appliance Specifications", "Hardware Acceleration", "2 x FTA-4"),
            ("Thunder CFW Physical Appliance Specifications", "TLS/SSL Security Acceleration", "Hardware on S model"),
            ("Thunder CFW Physical Appliance Specifications", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            ("Thunder CFW Physical Appliance Specifications", "Rack Units (mountable)", "1U"),
            ("Thunder CFW Physical Appliance Specifications", "Unit Weight", "34.3 lbs"),
            ("Thunder CFW Physical Appliance Specifications", "Power Supply (DC option available)", "Dual 1500W RPS；80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            ("Thunder CFW Physical Appliance Specifications", "Power Consumption (typical/max)", "550W / 760W"),
            ("Thunder CFW Physical Appliance Specifications", "Heat in BTU/hour (typical/max)", "1,877 / 2,594"),
            ("Thunder CFW Physical Appliance Specifications", "Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            *A10_COMMON_TAIL,
        ),
        "basis": "2023 官网规格表表头拆成 Thunder 与 5840-11 CFW，拼回去是 Thunder 5840-11 CFW。没有并进 5840 CFW。内存和规则数原文是范围，没有收成一个数。库内连字符按官网改名。",
    },
    {
        "standard_id": "SEC-00015", "brand": "A10/A10", "model": "Thunder-6440 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 6440 CFW", "alias": "Thunder-6440 CFW",
        "url": A10_2023_URL, "pdf": A10_2023_PDF,
        "fields": fields(
            ("Thunder CFW Physical Appliance Specifications", "Throughput", "150 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "Layer 4 CPS", "3.5 Million"),
            ("Thunder CFW Physical Appliance Specifications", "Concurrent Sessions", "256 Million"),
            ("Thunder CFW Physical Appliance Specifications", "FW Rules", "128K"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi Throughput", "22 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi CPS", "RSA: 40K；ECDHE: 15K"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Throughput", "65 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Tunnels", "64K"),
            ("Thunder CFW Physical Appliance Specifications", "IKE Gateways", "64K"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE (BASE-T)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE Fiber (SFP)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1/10 GE Fiber (SFP+)", "48"),
            ("Thunder CFW Physical Appliance Specifications", "25 GE Fiber (SFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "40 GE Fiber (QSFP+)", "4"),
            ("Thunder CFW Physical Appliance Specifications", "100 GE Fiber (QSFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port, Lights Out Management"),
            ("Thunder CFW Physical Appliance Specifications", "Processor", "2 x Intel Xeon 10-core"),
            ("Thunder CFW Physical Appliance Specifications", "Memory (ECC RAM)", "128 GB"),
            ("Thunder CFW Physical Appliance Specifications", "Storage", "SSD"),
            ("Thunder CFW Physical Appliance Specifications", "Hardware Acceleration", "3 x FTA-4"),
            ("Thunder CFW Physical Appliance Specifications", "TLS/SSL Security Acceleration", "Hardware on S model"),
            ("Thunder CFW Physical Appliance Specifications", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            ("Thunder CFW Physical Appliance Specifications", "Rack Units (mountable)", "1U"),
            ("Thunder CFW Physical Appliance Specifications", "Unit Weight", "36 lbs"),
            ("Thunder CFW Physical Appliance Specifications", "Power Supply (DC option available)", "Dual 1100W RPS；80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            ("Thunder CFW Physical Appliance Specifications", "Power Consumption (typical/max)", "480W / 550W"),
            ("Thunder CFW Physical Appliance Specifications", "Heat in BTU/hour (typical/max)", "1,638 / 1,877"),
            ("Thunder CFW Physical Appliance Specifications", "Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            *A10_COMMON_TAIL,
        ),
        "basis": "2023 官网规格表表头拆成 Thunder 与 6440 CFW，拼回去是 Thunder 6440 CFW。库内连字符按官网改名。写了 1U，只放进规格正文。",
    },
    {
        "standard_id": "SEC-00016", "brand": "A10/A10", "model": "Thunder-6635 CFW",
        "disposition": "仍未找到", "new_model": "Thunder-6635 CFW", "alias": None,
        "url": "https://www.a10networks.com/support/end-of-sales/",
        "pdf": None, "fields": [],
        "basis": "当前和 2023 官网 CFW 规格表都没有 6635 CFW。停售页有 Thunder 6635 TPS 与 Thunder 6630(S) & 6635(S)，没有 CFW 列。安装文档写 Thunder 6635(S)，不是库内整串。不抄 ADC 规格。",
    },
    {
        "standard_id": "SEC-00017", "brand": "A10/A10", "model": "Thunder-7440 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 7440 CFW", "alias": "Thunder-7440 CFW",
        "url": A10_2023_URL, "pdf": A10_2023_PDF,
        "fields": fields(
            ("Thunder CFW Physical Appliance Specifications", "Throughput", "220 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "Layer 4 CPS", "6.5 Million"),
            ("Thunder CFW Physical Appliance Specifications", "Concurrent Sessions", "256 Million"),
            ("Thunder CFW Physical Appliance Specifications", "FW Rules", "128K"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi Throughput", "25 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi CPS", "RSA: 45K；ECDHE: 20K"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Throughput", "70 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Tunnels", "64K"),
            ("Thunder CFW Physical Appliance Specifications", "IKE Gateways", "64K"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE (BASE-T)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE Fiber (SFP)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1/10 GE Fiber (SFP+)", "48"),
            ("Thunder CFW Physical Appliance Specifications", "25 GE Fiber (SFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "40 GE Fiber (QSFP+)", "4"),
            ("Thunder CFW Physical Appliance Specifications", "100 GE Fiber (QSFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port, Lights Out Management"),
            ("Thunder CFW Physical Appliance Specifications", "Processor", "Intel Xeon 18-core"),
            ("Thunder CFW Physical Appliance Specifications", "Memory (ECC RAM)", "128 GB"),
            ("Thunder CFW Physical Appliance Specifications", "Storage", "SSD"),
            ("Thunder CFW Physical Appliance Specifications", "Hardware Acceleration", "3 x FTA-4"),
            ("Thunder CFW Physical Appliance Specifications", "TLS/SSL Security Acceleration", "Hardware on S model"),
            ("Thunder CFW Physical Appliance Specifications", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            ("Thunder CFW Physical Appliance Specifications", "Rack Units (mountable)", "1U"),
            ("Thunder CFW Physical Appliance Specifications", "Unit Weight", "35.7 lbs"),
            ("Thunder CFW Physical Appliance Specifications", "Power Supply (DC option available)", "Dual 1100W RPS；80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            ("Thunder CFW Physical Appliance Specifications", "Power Consumption (typical/max)", "690W / 820W"),
            ("Thunder CFW Physical Appliance Specifications", "Heat in BTU/hour (typical/max)", "2,355 / 2,798"),
            ("Thunder CFW Physical Appliance Specifications", "Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            *A10_COMMON_TAIL,
        ),
        "basis": "2023 官网规格表表头拆成 Thunder 与 7440 CFW，拼回去是 Thunder 7440 CFW。没有抄 7440-11 CFW。库内连字符按官网改名。",
    },
    {
        "standard_id": "SEC-00018", "brand": "A10/A10", "model": "Thunder-7440-11 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 7440-11 CFW", "alias": "Thunder-7440-11 CFW",
        "url": A10_2023_URL, "pdf": A10_2023_PDF,
        "fields": fields(
            ("Thunder CFW Physical Appliance Specifications", "Throughput", "220 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "Layer 4 CPS", "6.5 Million"),
            ("Thunder CFW Physical Appliance Specifications", "Concurrent Sessions", "256 Million"),
            ("Thunder CFW Physical Appliance Specifications", "FW Rules", "128K"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi Throughput", "25 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi CPS", "RSA: 45K；ECDHE: 20K"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Throughput", "70 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Tunnels", "64K"),
            ("Thunder CFW Physical Appliance Specifications", "IKE Gateways", "64K"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE (BASE-T)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE Fiber (SFP)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1/10 GE Fiber (SFP+)", "48"),
            ("Thunder CFW Physical Appliance Specifications", "25 GE Fiber (SFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "40 GE Fiber (QSFP+)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "100 GE Fiber (QSFP28)", "4"),
            ("Thunder CFW Physical Appliance Specifications", "Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port, Lights Out Management"),
            ("Thunder CFW Physical Appliance Specifications", "Processor", "Intel Xeon 18-core"),
            ("Thunder CFW Physical Appliance Specifications", "Memory (ECC RAM)", "128 GB"),
            ("Thunder CFW Physical Appliance Specifications", "Storage", "SSD"),
            ("Thunder CFW Physical Appliance Specifications", "Hardware Acceleration", "3 x FTA-4"),
            ("Thunder CFW Physical Appliance Specifications", "TLS/SSL Security Acceleration", "Hardware on S model"),
            ("Thunder CFW Physical Appliance Specifications", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            ("Thunder CFW Physical Appliance Specifications", "Rack Units (mountable)", "1U"),
            ("Thunder CFW Physical Appliance Specifications", "Unit Weight", "35.7 lbs"),
            ("Thunder CFW Physical Appliance Specifications", "Power Supply (DC option available)", "Dual 1500W RPS；80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            ("Thunder CFW Physical Appliance Specifications", "Power Consumption (typical/max)", "784W / 950W"),
            ("Thunder CFW Physical Appliance Specifications", "Heat in BTU/hour (typical/max)", "2,676 / 3,242"),
            ("Thunder CFW Physical Appliance Specifications", "Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            *A10_COMMON_TAIL,
        ),
        "basis": "2023 官网规格表表头拆成 Thunder 与 7440-11 CFW，拼回去是 Thunder 7440-11 CFW。没有并进 7440 CFW。库内连字符按官网改名。",
    },
    {
        "standard_id": "SEC-00019", "brand": "A10/A10", "model": "Thunder-7445 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 7445 CFW", "alias": "Thunder-7445 CFW",
        "url": A10_2023_URL, "pdf": A10_2023_PDF,
        "fields": fields(
            ("Thunder CFW SPE Physical Appliance Specifications", "Throughput", "220 Gbps"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Layer 4 CPS", "6.5 Million"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Concurrent Sessions", "256 Million"),
            ("Thunder CFW SPE Physical Appliance Specifications", "FW Rules", "128K"),
            ("Thunder CFW SPE Physical Appliance Specifications", "SSLi Throughput", "N/A"),
            ("Thunder CFW SPE Physical Appliance Specifications", "SSLi CPS", "N/A"),
            ("Thunder CFW SPE Physical Appliance Specifications", "IPsec Throughput", "N/A"),
            ("Thunder CFW SPE Physical Appliance Specifications", "IPsec Tunnels", "N/A"),
            ("Thunder CFW SPE Physical Appliance Specifications", "IKE Gateways", "N/A"),
            ("Thunder CFW SPE Physical Appliance Specifications", "1/10 GE Fiber (SFP+)", "48"),
            ("Thunder CFW SPE Physical Appliance Specifications", "40 GE Fiber (QSFP+)", "0"),
            ("Thunder CFW SPE Physical Appliance Specifications", "100 GE Fiber", "4 (QSFP28)"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port+, Lights Out Management"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Processor", "2 x Intel Xeon 18-core"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Memory (ECC RAM)", "128 GB"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Storage", "SSD"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Hardware Acceleration", "3 x FTA-4, SPE"),
            ("Thunder CFW SPE Physical Appliance Specifications", "TLS/SSL Security Acceleration", "N/A"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Rack Units (mountable)", "1U"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Unit Weight", "35.7 lbs"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Power Supply (DC option available)", "Dual 1500W RPS；80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Power Consumption (typical/max)", "784W / 1,078W"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Heat in BTU/hour (typical/max)", "2,676 / 3,679"),
            ("Thunder CFW SPE Physical Appliance Specifications", "Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            *A10_COMMON_TAIL,
        ),
        "basis": "2023 官网 SPE 规格表表头拆成 Thunder 与 7445 CFW，拼回去是 Thunder 7445 CFW。库内连字符按官网改名。页面没有的速率没有补。",
    },
    {
        "standard_id": "SEC-00020", "brand": "A10/A10", "model": "Thunder-7655 CFW",
        "disposition": "待核", "new_model": "Thunder-7655 CFW", "alias": None,
        "url": A10_2023_URL, "pdf": None, "fields": [],
        "basis": "2023 和当前官网规格表只有 Thunder 7655S CFW，没有不带 S 的 7655 CFW。认证页同时出现 Thunder 7655 与 TH-7655S。不能把 7655S 的规格抄过来。整条待核。",
    },
    {
        "standard_id": "SEC-00021", "brand": "A10/A10", "model": "Thunder-940 CFW",
        "disposition": "写法偏差改名", "new_model": "Thunder 940 CFW", "alias": "Thunder-940 CFW",
        "url": A10_2023_URL, "pdf": A10_2023_PDF,
        "fields": fields(
            ("Thunder CFW Physical Appliance Specifications", "Throughput", "5 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "Layer 4 CPS", "240K"),
            ("Thunder CFW Physical Appliance Specifications", "Concurrent Sessions", "8 Million"),
            ("Thunder CFW Physical Appliance Specifications", "FW Rules", "8K"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi Throughput", "0.5 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "SSLi CPS", "RSA: 500；ECDHE: 300"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Throughput", "3 Gbps"),
            ("Thunder CFW Physical Appliance Specifications", "IPsec Tunnels", "2K"),
            ("Thunder CFW Physical Appliance Specifications", "IKE Gateways", "2K"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE (BASE-T)", "5"),
            ("Thunder CFW Physical Appliance Specifications", "1 GE Fiber (SFP)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "1/10 GE Fiber (SFP+)", "4*5"),
            ("Thunder CFW Physical Appliance Specifications", "25 GE Fiber (SFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "40 GE Fiber (QSFP+)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "100 GE Fiber (QSFP28)", "0"),
            ("Thunder CFW Physical Appliance Specifications", "Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port"),
            ("Thunder CFW Physical Appliance Specifications", "Processor", "Intel Communications Processor"),
            ("Thunder CFW Physical Appliance Specifications", "Memory (ECC RAM)", "8 GB"),
            ("Thunder CFW Physical Appliance Specifications", "Storage", "SSD"),
            ("Thunder CFW Physical Appliance Specifications", "Hardware Acceleration", "Software"),
            ("Thunder CFW Physical Appliance Specifications", "TLS/SSL Security Acceleration", "Software"),
            ("Thunder CFW Physical Appliance Specifications", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 17.25 (D)"),
            ("Thunder CFW Physical Appliance Specifications", "Rack Units (mountable)", "1U"),
            ("Thunder CFW Physical Appliance Specifications", "Unit Weight", "14 lbs / 16lbs (RPS)"),
            ("Thunder CFW Physical Appliance Specifications", "Power Supply (DC option available)", "Single 750W*4；80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            ("Thunder CFW Physical Appliance Specifications", "Power Consumption (typical/max)", "60W / 80W"),
            ("Thunder CFW Physical Appliance Specifications", "Heat in BTU/hour (typical/max)", "205 / 273"),
            ("Thunder CFW Physical Appliance Specifications", "Cooling Fan (front-to-back airflow)", "Removable Fans"),
            *A10_COMMON_TAIL,
        ),
        "basis": "2023 官网规格表表头拆成 Thunder 与 940 CFW，拼回去是 Thunder 940 CFW。库内连字符按官网改名。1/10 GE 原文带 *5。写了 1U，只放进规格正文。",
    },
    {
        "standard_id": "SEC-00022", "brand": "Allot/Allot", "model": "AC-1440",
        "disposition": "仍未找到", "new_model": "AC-1440", "alias": None,
        "url": "https://www.allot.com/resources/DS_ACG_2000.pdf",
        "pdf": None, "fields": [],
        "basis": "Allot 现网站内是 ACG 与 SSG，没有 AC-1440 规格表。Wayback 旧地址 404。中关村检索没有标题正好是 AC-1440 的页面。经销商转载页不采用。",
    },
    {
        "standard_id": "SEC-00025", "brand": "Allot/Allot", "model": "SG9100",
        "disposition": "待核", "new_model": "SG9100", "alias": None,
        "url": "https://www.allot.com/resources/DS_SG-9000.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 SG-9000 规格表这一列是 Allot SG-9100 V2，不是库内整串 SG9100。没有并进已有规格的 SG9008、SG9500、SG9700。不抄 V2 列。整条待核。",
    },
    {
        "standard_id": "SEC-00028", "brand": "Allot/Allot", "model": "SSG 200",
        "disposition": "待核", "new_model": "SSG 200", "alias": None,
        "url": "https://www.allot.com/resources/DS_SSG-1-1.pdf",
        "pdf": None, "fields": [],
        "basis": "官网两份 SSG 规格表列名是 SSG200/400 或 SSG-200/400，不是库内整串 SSG 200。单元格里的空格和连字符没有互并。两份文档吞吐和口数写法也不一致。整条待核。",
    },
    {
        "standard_id": "SEC-00029", "brand": "Allot/Allot", "model": "SSG 400",
        "disposition": "待核", "new_model": "SSG 400", "alias": None,
        "url": "https://www.allot.com/resources/DS_SSG-400E.pdf",
        "pdf": None, "fields": [],
        "basis": "旧表列名是 SSG200/400 或 SSG-200/400。新表是 SSG-400E Copper 与 SSG-400E Fiber，并分成两列。库内是 SSG 400，没有并进 SSG-HW-400-AC。整条待核。",
    },
    {
        "standard_id": "SEC-00030", "brand": "Allot/Allot", "model": "SSG 500",
        "disposition": "待核", "new_model": "SSG 500", "alias": None,
        "url": "https://www.allot.com/resources/Allot-Secure-Service-Gateway.pdf",
        "pdf": None, "fields": [],
        "basis": "一份官网表列名 SSG500/600 V2，吞吐写 8 Gbps (SSG500)；20 Gps (SSG600)，口数 12x1GE/10GE。另一份列名 SSG-500/600，吞吐写 8 Gbps / 40 Gbps，口数 16 x 1GbE/10GbE。两份文档同一栏对不上，整条待核。",
    },
    {
        "standard_id": "SEC-00031", "brand": "Allot/Allot", "model": "SSG 600",
        "disposition": "待核", "new_model": "SSG 600", "alias": None,
        "url": "https://www.allot.com/resources/DS_SSG-1-1.pdf",
        "pdf": None, "fields": [],
        "basis": "官网列名是 SSG500/600 V2 或 SSG-500/600，不是库内整串 SSG 600。两份文档 20 Gps 与 40 Gbps、12 口与 16 口对不上。整条待核。",
    },
    {
        "standard_id": "SEC-00032", "brand": "Allot/Allot", "model": "SSG 800",
        "disposition": "待核", "new_model": "SSG 800", "alias": None,
        "url": "https://www.allot.com/resources/DS_SSG-1-1.pdf",
        "pdf": None, "fields": [],
        "basis": "官网列名是 SSG800 V2 或 SSG-800，不是库内整串 SSG 800。不把 V2 列抄过来。整条待核。",
    },
    {
        "standard_id": "SEC-00033", "brand": "Allot/Allot", "model": "SSG-HW-400-AC",
        "disposition": "仍未找到", "new_model": "SSG-HW-400-AC", "alias": None,
        "url": "https://www.allot.com/resources/DS_SSG-400E.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 SSG 规格表没有 SSG-HW-400-AC 这一订货行。SSG-400E 是另一型号，没有互并。中关村、太平洋、京东没有标题正好是库内整串的页面。",
    },
    {
        "standard_id": "SEC-00037", "brand": "CheckPoint/CheckPoint", "model": "CPAP-SG4205",
        "disposition": "待核", "new_model": "CPAP-SG4205", "alias": None,
        "url": "https://sc1.checkpoint.com/uc/pdf/datasheets/4200-appliance-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 4200 数据手册订货行正好是 CPAP-SG4205。Base Configuration 写 4 x 10/100/1000Base-T RJ45 ports，Max Configuration 写 8 x 10/100/1000Base-T RJ45 ports，并有扩展槽。口数是可变范围，整条待核。官网页已打开，没有记成仍未找到。",
    },
    {
        "standard_id": "SEC-00038", "brand": "CheckPoint/CheckPoint", "model": "CPAP-SG4206",
        "disposition": "仍未找到", "new_model": "CPAP-SG4206", "alias": None,
        "url": "https://sc1.checkpoint.com/uc/pdf/datasheets/4200-appliance-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 4200 订货行是 CPAP-SG4205、CPAP-SG4207、CPAP-SG4208、CPAP-SG4210，没有 CPAP-SG4206。没有并进 Check Point 4206。",
    },
    {
        "standard_id": "SEC-00039", "brand": "CheckPoint/CheckPoint", "model": "CPAP-SG4400-NGFW",
        "disposition": "仍未找到", "new_model": "CPAP-SG4400-NGFW", "alias": None,
        "url": "https://sc1.checkpoint.com/uc/pdf/datasheets/4400-appliance-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 4400 数据手册订货行是 CPAP-SG4407、CPAP-SG4408、CPAP-SG4410，没有 CPAP-SG4400-NGFW。价目页只出现过 NGFW 订货码，没有规格表。",
    },
    {
        "standard_id": "SEC-00040", "brand": "CheckPoint/CheckPoint", "model": "CPAP-SG5100-NGTP",
        "disposition": "待核", "new_model": "CPAP-SG5100-NGTP", "alias": None,
        "url": "https://web.archive.org/web/2020/https://www.checkpoint.com/downloads/products/5100-security-gateway-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 5100 数据手册订货行正好是 CPAP-SG5100-NGTP，订货说明写 includes 6x1GbE copper ports。同一份手册外观图写 5x 10/100/1000Base-T RJ45 ports。同一栏口数对不上，整条待核。",
    },
    {
        "standard_id": "SEC-00041", "brand": "CheckPoint/CheckPoint", "model": "CPAP-SG5200-NGTP",
        "disposition": "待核", "new_model": "CPAP-SG5200-NGTP", "alias": None,
        "url": "https://www.checkpoint.com/downloads/products/5200-security-gateway-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 5200 数据手册订货行正好是 CPAP-SG5200-NGTP，订货说明写 includes 6x1GbE copper ports。同一份手册外观图写 5x 10/100/1000Base-T RJ45 ports。同一栏口数对不上，整条待核。",
    },
    {
        "standard_id": "SEC-00042", "brand": "CheckPoint/CheckPoint", "model": "CPAP-SG620-NGTP",
        "disposition": "仍未找到", "new_model": "CPAP-SG620-NGTP", "alias": None,
        "url": "https://sc1.checkpoint.com/uc/htmls/pricelist/PriceListWhatsNew_JP_v25.htm",
        "pdf": None, "fields": [],
        "basis": "官网价目页有 CPAP-SG620-NGTP，没有打开官网规格表。经销商转载的 600 Appliances 手册不是中关村、太平洋或京东，不采用。",
    },
    {
        "standard_id": "SEC-00043", "brand": "CheckPoint/CheckPoint", "model": "CPSB-500C-25-World",
        "disposition": "仍未找到", "new_model": "CPSB-500C-25-World", "alias": None,
        "url": "https://usercenter.checkpoint.com/uc/pdf/datasheets/DS_SafeAtOffice_500_Series.pdf",
        "pdf": None, "fields": [],
        "basis": "Safe@Office 500 系列手册地址返回 403，没有打开带该订货码的规格表。不能证明型号不存在，不删除。",
    },
    {
        "standard_id": "SEC-00044", "brand": "CheckPoint/CheckPoint", "model": "CPSB-500C-U",
        "disposition": "仍未找到", "new_model": "CPSB-500C-U", "alias": None,
        "url": "https://usercenter.checkpoint.com/uc/pdf/datasheets/DS_SafeAtOffice_500_Series.pdf",
        "pdf": None, "fields": [],
        "basis": "没有打开标题或订货行正好是 CPSB-500C-U 的官网规格表。不能证明型号不存在，不删除。",
    },
    {
        "standard_id": "SEC-00045", "brand": "CheckPoint/CheckPoint", "model": "CPSM-NGSM5",
        "disposition": "仍未找到", "new_model": "CPSM-NGSM5", "alias": None,
        "url": "https://www.checkpoint.com/downloads/products/compliance-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 Compliance 订货表写 CPSM-NGSM5 是 Open Server 上管理 5 台网关的软件许可，没有整机规格。不抄 Smart-1 硬件规格。",
    },
    {
        "standard_id": "SEC-00046", "brand": "CheckPoint/CheckPoint", "model": "Check Point 12407",
        "disposition": "待核", "new_model": "Check Point 12407", "alias": None,
        "url": "https://sc1.checkpoint.com/uc/pdf/datasheets/12400-appliance-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 12400 数据手册刀片列是 12407，订货码是 CPAP-SG12407，标题是 Check Point 12400 Appliance。库内整串是 Check Point 12407。口数写 up to 26 ports，是可变范围。整条待核。",
    },
    {
        "standard_id": "SEC-00047", "brand": "CheckPoint/CheckPoint", "model": "Check Point 1450",
        "disposition": "待核", "new_model": "Check Point 1450", "alias": None,
        "url": "https://web.archive.org/web/2019/https://www.checkpoint.com/downloads/products/1400-security-gateway-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 1400 数据手册列名是 1450，订货码是 CPAP-SG1450-NGTP 等，并有 Wi-Fi、DSL 选配。库内整串是 Check Point 1450。功耗写成 25W (non-Wi-Fi), 30W (Wi-Fi option)。不能确认库内这一行对应哪一款订货，整条待核。",
    },
    {
        "standard_id": "SEC-00049", "brand": "CheckPoint/CheckPoint", "model": "Check Point 4206",
        "disposition": "仍未找到", "new_model": "Check Point 4206", "alias": None,
        "url": "https://sc1.checkpoint.com/uc/pdf/datasheets/4200-appliance-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 4200 数据手册没有 4206。没有并进 CPAP-SG4206。",
    },
    {
        "standard_id": "SEC-00050", "brand": "CheckPoint/CheckPoint", "model": "Check Point 4400",
        "disposition": "待核", "new_model": "Check Point 4400", "alias": None,
        "url": "https://sc1.checkpoint.com/uc/pdf/datasheets/4400-appliance-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网标题是 Check Point 4400 Appliance，订货码是 4407、4408、4410。特点写 Up to 12 10/100/1000Base-T ports，底板 8 口。口数是可变范围，整条待核。",
    },
    {
        "standard_id": "SEC-00051", "brand": "CheckPoint/CheckPoint", "model": "Check Point 5200",
        "disposition": "待核", "new_model": "Check Point 5200", "alias": None,
        "url": "https://www.checkpoint.com/downloads/products/5200-security-gateway-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网标题是 5200 SECURITY GATEWAY。外观图写 5x 口，订货行写 6x1GbE。同一栏口数对不上，整条待核。没有并进 CPAP-SG5200-NGTP。",
    },
    {
        "standard_id": "SEC-00052", "brand": "CheckPoint/CheckPoint", "model": "Check Point 5206",
        "disposition": "仍未找到", "new_model": "Check Point 5206", "alias": None,
        "url": "https://www.checkpoint.com/downloads/products/5200-security-gateway-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 5200 数据手册订货码是 CPAP-SG5200-NGTP 等，没有 5206。",
    },
    {
        "standard_id": "SEC-00054", "brand": "CheckPoint/CheckPoint", "model": "Check Point QS-2",
        "disposition": "待核", "new_model": "Check Point QS-2", "alias": None,
        "url": "https://sc1.checkpoint.com/documents/6000_7000/GSG/EN/CP_6000_7000_Appliances_GettingStartedGuide.pdf",
        "pdf": None, "fields": [],
        "basis": "官网安装指南写 QS-2 是 6200 与 6400 的 regulated model，不是单独一款整机。不能把其中一款规格写入。整条待核。",
    },
    {
        "standard_id": "SEC-00060", "brand": "CheckPoint/CheckPoint", "model": "Power-1 5070",
        "disposition": "仍未找到", "new_model": "Power-1 5070", "alias": None,
        "url": "https://sc1.checkpoint.com/uc/pdf/datasheets/DS_Power-1_5077.pdf",
        "pdf": None, "fields": [],
        "basis": "官网能打开的是 Power-1 5077，不是 5070。5070 手册地址没有得到 PDF。合作伙伴规格页需要权限，已停。不抄 5077。",
    },
    {
        "standard_id": "SEC-00061", "brand": "CheckPoint/CheckPoint", "model": "Check Point 410",
        "disposition": "待核", "new_model": "Check Point 410", "alias": None,
        "url": "https://web.archive.org/web/2022/https://www.checkpoint.com/downloads/products/smart-1-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 Smart-1 数据手册列名是 410，订货码是 CPAP-NGSM410。库内整串是 Check Point 410，系列是 Smart-1。不能确认只是厂商前缀偏差，整条待核。",
    },
    {
        "standard_id": "SEC-00062", "brand": "CheckPoint/CheckPoint", "model": "Check Point 525",
        "disposition": "待核", "new_model": "Check Point 525", "alias": None,
        "url": "https://web.archive.org/web/2019/https://www.checkpoint.com/downloads/products/smart-1-525-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网标题是 Smart-1 525，不是库内整串 Check Point 525。不能确认只是厂商前缀偏差，整条待核。",
    },
    {
        "standard_id": "SEC-00063", "brand": "CheckPoint/CheckPoint", "model": "Check Point 625",
        "disposition": "待核", "new_model": "Check Point 625", "alias": None,
        "url": "https://web.archive.org/web/2022/https://www.checkpoint.com/downloads/products/smart-1-datasheet.pdf",
        "pdf": None, "fields": [],
        "basis": "官网 Smart-1 数据手册列名是 625，订货码是 CPAP-NGSM625。库内整串是 Check Point 625。扩展口写 Optional。整条待核。",
    },
    {
        "standard_id": "SEC-00064", "brand": "Ebox/Ebox", "model": "ebox-F100",
        "disposition": "仍未找到", "new_model": "ebox-F100", "alias": None,
        "url": "https://www.h3c.com/cn/Products_And_Solution/Proactive_Security/Product_Series/Border_Security/FW_VPN/F100/F100_G5/",
        "pdf": None, "fields": [],
        "basis": "没有打开厂商官网标题正好是 ebox-F100 的页面。检索到的是 H3C SecPath F100，厂商不同，不抄。中关村没有标题正好是库内整串的页面。",
    },
    {
        "standard_id": "SEC-00065", "brand": "F5/F5", "model": "BIG-AFM-2000S",
        "disposition": "待核", "new_model": "BIG-AFM-2000S", "alias": None,
        "url": "https://techdocs.f5.com/kb/en-us/products/big-ip_ltm/manuals/product/pg-2000s2200s/6.html",
        "pdf": None, "fields": [],
        "basis": "官网平台手册标题是 2000 Series，规格表写 2000 Series platform，覆盖 2000s 与 2200s。库内整串是 BIG-AFM-2000S。中关村标题是 F5 BIG-LTM-2000S，带品牌前缀且是 LTM，不采用。整条待核。",
    },
    {
        "standard_id": "SEC-00066", "brand": "F5/F5", "model": "BIG-AFM-I10600",
        "disposition": "待核", "new_model": "BIG-AFM-I10600", "alias": None,
        "url": "https://techdocs.f5.com/en-us/hw-platforms/platform-guide-i5000i7000i10000i11000-series/title--platform-specifications.html",
        "pdf": None, "fields": [],
        "basis": "官网规格表标题是 Hardware specifications - i10000 (i10600/i10800) Series，一列同时覆盖 i10600 与 i10800。库内整串是 BIG-AFM-I10600。中关村标题是 F5 BIG-LTM-i10600，带品牌前缀且是 LTM，不采用。整条待核。",
    },
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    if ids != sorted(ids) or len(set(ids)) != 50:
        raise RuntimeError(ids)
    if set(ids) & set(SKIP):
        raise RuntimeError("skip overlap")
    writes = [row for row in ROWS if row["fields"]]
    if len(writes) != 10:
        raise RuntimeError(len(writes))
    for row in writes:
        if row["disposition"] != "写法偏差改名" or not row["alias"] or row["new_model"] == row["model"]:
            raise RuntimeError(row["standard_id"])


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47804:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47804, True):
        raise RuntimeError("sequence")
    skip_before = {}
    for standard_id, (spec_id, rack) in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or float(item.rack_units) != float(rack):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
        skip_before[standard_id] = snapshot(item)
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
        occupied = db.query(SecurityDevice).filter(
            SecurityDevice.model == row["new_model"],
            SecurityDevice.standard_id != row["standard_id"],
            SecurityDevice.is_archived.isnot(True),
        ).first()
        if occupied is not None:
            raise RuntimeError(("occupied", row["new_model"], occupied.standard_id))
    dump_database()
    new_ids = []
    next_id = 47805
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-1",
            source="官网",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site="a10networks.com",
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
        item.model = row["new_model"]
        item.alias = row["alias"] if not item.alias else f"{item.alias};{row['alias']}"
        item.spec_product_id = product.id
        item.spec_match_method = "写法偏差改名"
        item.source_url = row["url"]
        item.evidence_file = row["pdf"]
        item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != list(range(47805, 47815)):
        raise RuntimeError(new_ids)
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() < 47814:
        db.execute(text("SELECT setval('device_spec_product_id_seq', 47814, true)"))
    for standard_id, old in skip_before.items():
        if snapshot(one(db, standard_id)) != old:
            raise RuntimeError(standard_id)
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    check_lists()
    wb = Workbook()
    summary = wb.active
    summary.title = "汇总"
    detail = wb.create_sheet("明细")
    params = wb.create_sheet("参数明细")
    third = wb.create_sheet("三方来源")
    pending = wb.create_sheet("待核")
    deleted = wb.create_sheet("删除")
    alias = wb.create_sheet("并入别名")
    headers = {
        detail: ["设备库", "standard_id", "品牌", "原型号", "处理方式", "新型号", "写入的别名", "规格来源链接", "PDF文件名", "补了多少个参数字段", "关键参数摘要", "判定依据", "置信度", "来源类型", "来源名称", "未命中原因"],
        params: ["设备库", "standard_id", "品牌", "原型号", "处理方式", "规格小节", "字段名", "字段值"],
        third: ["设备库", "standard_id", "品牌", "原型号", "来源名称", "完整地址", "置信度", "判定依据"],
        pending: ["设备库", "standard_id", "品牌", "原型号", "查过的地址", "判定依据"],
        deleted: ["设备库", "standard_id", "品牌", "原型号", "归档原因", "判定依据"],
        alias: ["设备库", "standard_id", "原型号", "并入目标", "目标standard_id", "写入的别名", "归档原因"],
    }
    for ws, cols in headers.items():
        for col, name in enumerate(cols, 1):
            _put(ws, 1, col, name)
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    param_row = 2
    pending_row = 2
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        if written:
            summary_text = "；".join(f"{name} {value}" for _, name, value in row["fields"][:4])
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            "高" if written else None, "官网" if written else None, "A10官网" if written else None,
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 2 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
            pending_row += 1
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 1, 1, "规格补采 · 安全 · 第一批 50 条")
    _put(summary, 2, 1, "按 standard_id 数字序。窗口 SEC-00001 到 SEC-00066。已有规格的 16 条跳过，不改规格，也不改 rack_units。动环暂停。网络库这轮不改。")
    _put(summary, 4, 1, "完全匹配")
    _put(summary, 4, 2, counts["完全匹配"])
    _put(summary, 5, 1, "系列级参数")
    _put(summary, 5, 2, counts["系列级参数"])
    _put(summary, 6, 1, "三方")
    _put(summary, 6, 2, counts["三方"])
    _put(summary, 7, 1, "仍未找到")
    _put(summary, 7, 2, counts["仍未找到"])
    _put(summary, 8, 1, "待核")
    _put(summary, 8, 2, counts["待核"])
    _put(summary, 9, 1, "并入别名")
    _put(summary, 9, 2, counts["并入别名"])
    _put(summary, 10, 1, "改名")
    _put(summary, 10, 2, counts["写法偏差改名"])
    _put(summary, 12, 1, "新规格号")
    _put(summary, 12, 2, "47805-47814")
    _put(summary, 13, 1, "明细结束行")
    _put(summary, 13, 2, 51)
    _put(summary, 15, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 14，待核 26，并入别名 0，改名 10。新规格 47805 到 47814。空的 rack_units 没有补，已有机架高度没有改。价格和 template_id 未改。")
    for cell in (summary.cell(15, 1),):
        cell.font = FONT
        cell.alignment = WRAP
    if detail.cell(51, 2).value != "SEC-00066" or detail.cell(52, 2).value:
        raise RuntimeError("detail tail")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 51, counts)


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

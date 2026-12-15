"""按 2018 年 A10 Thunder ADC 规格书写入有独立列的型号。

原件留在 pilot/adc.pdf。副本放进规格附件库。
不改已有行的 original_price 和 template_id。
5430-11 新增，不写到 Thunder-5430 ADC。
低时延 4435 只写 Thunder-4435 ADC。SPE 只写 SPE。
"""
from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
SRC_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/pilot/adc.pdf")
PDF_REL = "网络-A10/a10-thunder-adc-datasheet-2018.pdf"
OTHER_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs") / PDF_REL
NEW_ID = "NET-14203"
NEW_MODEL = "Thunder-5430-11 ADC"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")

FN_ADC = (
    "*1 Layer 7 connections per second - measures number of new HTTP connections "
    "(1 HTTP request per TCP connection, without TCP connection reuse) within 1 second. "
    "*2 Tested with maximum SSL option. Products showing both RSA and ECDSA are tested using "
    "3rd generation SSL card(s). Cipher TLS_RSA_WITH_AES_128_CBC_SHA256 with RSA 2K keys, "
    "unless noted, are used for RSA cases; TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA256 with EC P-256 "
    "are used for PFS cases. *3 With base model. Number varies by SSL model. "
    "*4 With maximum SSL option. *5 For FIPS 140-2 Level 2 validated, FIPS models must be purchased. "
    "*6 Optional RPS available. ^ Certification in process."
)
FN_SPE = (
    "*1 Layer 7 connections per second - measures number of new HTTP connections "
    "(1 HTTP request per TCP connection, without TCP connection reuse) within 1 second. "
    "*2 Tested with maximum SSL option, using cipher TLS_RSA_WITH_AES_128_CBC_SHA with RSA 2K keys. "
    "*3 With base model. Number varies by SSL model. *4 With maximum SSL option."
)
MGMT_A = "1 x Ethernet Mgmt port, 1 x RJ-45 console port"
MGMT_B = "1 x Ethernet Mgmt port, 1 x RJ-45 console port, 1 x Lights Out Management"
OP = "Temperature 0° - 40° C | Humidity 5% - 95%"
WAR = "90-Day Hardware and Software"
PLAT = "80 Plus Platinum efficiency, 100 - 240 VAC, 50 – 60 Hz"
FROZEN = [
    "NET-00099", "NET-00100", "NET-00101", "NET-00107", "NET-00117",
    "NET-00121", "NET-00147",
]


def col(section: str, name: str, values: list[str]) -> tuple:
    return (section, name, values)


def shared(section: str, name: str, value: str, width: int) -> tuple:
    return (section, name, [value] * width)


def table(models: list[str], racks: list[int], rows: list[tuple], footnote: str) -> dict:
    width = len(models)
    if len(racks) != width:
        raise RuntimeError("列数不一致")
    for section, name, values in rows:
        if len(values) != width:
            raise RuntimeError(f"{name} 列数是 {len(values)}，型号是 {width}")
    return {"models": models, "racks": racks, "rows": rows, "footnote": footnote}


T1 = table(
    ["Thunder-840 ADC", "Thunder-930 ADC", "Thunder-940 ADC", "Thunder-1030S ADC", "Thunder-1040 ADC"],
    [1, 1, 1, 1, 1],
    [
        col("性能", "Application Throughput (L4/L7)", ["5 Gbps / 5 Gbps", "5 Gbps / 5 Gbps", "10 Gbps / 7.5 Gbps", "10 Gbps / 10 Gbps", "20 Gbps / 20 Gbps"]),
        col("性能", "Layer 4 CPS", ["200K", "200K", "240k", "450K", "450k"]),
        col("性能", "Layer 4 HTTP RPS", ["1 Million", "1 Million", "1 Million", "2 Million", "2 Million"]),
        col("性能", "Layer 4 Concurrent Sessions", ["16 Million", "16 Million", "16 Million", "32 Million", "32 Million"]),
        col("性能", "Layer 7 CPS (1:1)*1", ["50K", "50K", "75K", "150K", "150K"]),
        col("性能", "SSL Bulk Throughput*2", ["1 Gbps", "1 Gbps", "1 Gbps", "7 Gbps", "7 Gbps"]),
        col("性能", "SSL CPS*2", [
            "RSA (1K): 2K; RSA (2K): 500",
            "RSA (1K): 1.9K; RSA (2K): 400",
            "RSA (1K): 2K; RSA (2K): 1k",
            "RSA (1K): 25K; RSA (2K): 7K",
            "RSA: 16K; ECDSA: 8K",
        ]),
        col("性能", "DDoS Protection (SYN Flood) SYN/sec", ["1.7 Million", "2 Million", "2 Million", "4 Million", "4 Million"]),
        col("性能", "Application Delivery Partitions (ADP)", ["32", "32", "32", "32", "32"]),
        col("接口", "1 GE Copper", ["5", "6", "5", "6", "5"]),
        col("接口", "1 GE Fiber (SFP)", ["0", "2", "0", "2", "0"]),
        col("接口", "1/10 GE Fiber (SFP+)", ["2", "2", "4", "2", "4"]),
        shared("接口", "Management Ports", MGMT_A, 5),
        col("硬件", "Processor", [
            "Intel Communications Processor",
            "Intel Xeon 2-core",
            "Intel Communications Processor",
            "Intel Xeon 4-core",
            "Intel Communications Processor",
        ]),
        col("硬件", "Memory (ECC RAM)", ["8 GB", "8 GB", "8 GB", "8 GB", "8GB / 16GB*4"]),
        shared("硬件", "Storage", "SSD", 5),
        shared("硬件", "Hardware Acceleration", "Software", 5),
        col("硬件", "SSL Security Processor ('S' Models)", ["N/A", "N/A", "N/A", "Yes", "Yes"]),
        col("外形", "Dimensions (inches)", [
            "1.75 (H) x 17 (W) x 12 (D)",
            "1.75 (H) x 17.5 (W) x 17.45 (D)",
            "1.75 (H) x 17.5 (W) x 17.25 (D)",
            "1.75 (H) x 17.5 (W) x 17.45 (D)",
            "1.75 (H) x 17.5 (W) x 17.25 (D)",
        ]),
        col("外形", "Rack Units (Mountable)", ["1U", "1U", "1U", "1U", "1U"]),
        col("外形", "Unit Weight", ["8.8 lbs", "17.8 lbs; 19.9 lbs (RPS)", "14 lbs; 16 lbs (RPS)", "18.0 lbs; 20.1 lbs (RPS)", "15 lbs; 17 lbs (RPS)"]),
        col("电气", "Power Supply (DC option available)", [
            "Single 150W (AC only); 100 - 240 VAC 50-60Hz",
            f"Single 600W*6; {PLAT}",
            f"Single 750W*6; {PLAT}",
            f"Single 600W*6; {PLAT}",
            f"Single 750W*6; {PLAT}",
        ]),
        col("电气", "Power Consumption (Typical/Max)*3", ["57W / 75W", "66W / 76W", "60W / 80W", "98W / 108W", "80W / 110W"]),
        col("电气", "Heat in BTU/hour (Typical/Max)*3", ["195 / 256", "225 / 259", "205 / 273", "334 / 369", "273 / 376"]),
        col("电气", "Cooling Fan", ["Single Fixed Fan", "Hot Swap Smart Fans", "Removable Fans", "Hot Swap Smart Fans", "Removable Fans"]),
        shared("环境", "Operating Ranges", OP, 5),
        col("认证", "Regulatory Certifications", [
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, BSMI, RCM | RoHS",
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, MSIP, BSMI, RCM, FAC | RoHS",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, BSMI^, RCM^ | RoHS",
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, KCC, BSMI, RCM, FAC | RoHS, CC EAL2+",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, BSMI^, RCM^ | RoHS",
        ]),
        shared("认证", "Standard Warranty", WAR, 5),
        shared("脚注", "脚注", FN_ADC, 5),
    ],
    FN_ADC,
)

T2 = table(
    ["Thunder-3030S ADC", "Thunder-3040 ADC", "Thunder-3230 ADC", "Thunder-3430 ADC", "Thunder-4430 ADC"],
    [1, 1, 1, 1, 1],
    [
        col("性能", "Application Throughput (L4/L7)", ["30 Gbps / 30 Gbps", "30 Gbps / 30 Gbps", "30 Gbps / 30 Gbps", "42 Gbps / 42 Gbps", "38 Gbps / 38 Gbps"]),
        col("性能", "Layer 4 CPS", ["750K", "750K", "1.5 Million", "2.5 Million", "2.7 Million"]),
        col("性能", "Layer 4 HTTP RPS", ["3 Million", "3 Million", "7.5 Million", "12 Million", "12 Million"]),
        col("性能", "Layer 4 Concurrent Sessions", ["64 Million", "64 Million", "64 Million", "128 Million", "128 Million"]),
        col("性能", "Layer 7 CPS (1:1)*1", ["250K", "280K", "420K", "620K", "620K"]),
        col("性能", "SSL Bulk Throughput*2", ["11 Gbps", "11 Gbps", "14 Gbps", "20 Gbps", "20 Gbps"]),
        col("性能", "SSL CPS*2", [
            "RSA (1K): 47K; RSA (2K): 14K",
            "RSA: 30K; ECDSA: 20K",
            "RSA: 40K; ECDSA: 26K",
            "RSA: 45K; ECDSA: 32K",
            "RSA (1K): 86K; RSA (2K): 84K",
        ]),
        col("性能", "DDoS Protection (SYN Flood) SYN/sec", ["7.5 Million", "8 Million", "55 Million", "55 Million", "55 Million"]),
        col("性能", "Application Delivery Partitions (ADP)", ["64", "64", "64", "127", "127"]),
        col("接口", "1 GE Copper", ["6", "6", "0", "0", "0"]),
        col("接口", "1 GE Fiber (SFP)", ["2", "2", "4", "4", "0"]),
        col("接口", "1/10 GE Fiber (SFP+)", ["4", "4", "4", "4", "16"]),
        col("接口", "40 GE Fiber (QSFP+)", ["0", "0", "0", "0", "4"]),
        shared("接口", "Management Ports", MGMT_B, 5),
        col("硬件", "Processor", ["Intel Xeon 4-core", "Intel Xeon 4-core", "Intel Xeon 4-core", "Intel Xeon 6-core", "Intel Xeon 6-core"]),
        col("硬件", "Memory (ECC RAM)", ["16 GB", "16 GB", "16 GB", "32 GB", "32 GB"]),
        shared("硬件", "Storage", "SSD", 5),
        col("硬件", "Hardware Acceleration", ["Software", "Software", "FTA-4", "FTA-4", "FTA-3"]),
        shared("硬件", "SSL Security Processor ('S' Models)", "Yes", 5),
        col("外形", "Dimensions (inches)", [
            "1.75 (H) x 17.5 (W) x 17.45 (D)",
            "1.75 (H) x 17.5 (W) x 17.45 (D)",
            "1.75 (H) x 17.5 (W) x 17.15 (D)",
            "1.75 (H) x 17.5 (W) x 17.15 (D)",
            "1.75 (H) x 17 (W) x 24.6 (D)",
        ]),
        shared("外形", "Rack Units (Mountable)", "1U", 5),
        col("外形", "Unit Weight", ["20.1 lbs", "20.6 lbs", "23 lbs", "23 lbs", "25.2 lbs"]),
        shared("电气", "Power Supply (DC option available)", f"Dual 600W RPS; {PLAT}", 5),
        col("电气", "Power Consumption (Typical/Max)*3", ["131W / 139W", "180W / 240W", "190W / 240W", "210W / 260W", "266W / 319W"]),
        col("电气", "Heat in BTU/hour (Typical/Max)*3", ["447 / 474", "615 / 819", "648 / 819", "717 / 887", "908 / 1,088"]),
        shared("电气", "Cooling Fan", "Hot Swap Smart Fans", 5),
        shared("环境", "Operating Ranges", OP, 5),
        col("认证", "Regulatory Certifications", [
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, KCC, BSMI, RCM, EAC, FAC | RoHS, CC EAL2+, FIPS 140-2^|*5",
            "FCC Class A, UL, CE, CB, GS, VCCI, CCC, KCC, BSMI, RCM | RoHS",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, KCC, BSMI, RCM, NEBS | RoHS",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, KCC, BSMI, RCM, NEBS | RoHS",
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, KCC, BSMI, RCM, NEBS | RoHS, CC EAL2+",
        ]),
        shared("认证", "Standard Warranty", WAR, 5),
        shared("脚注", "脚注", FN_ADC, 5),
    ],
    FN_ADC,
)

T3 = table(
    ["Thunder-4440 ADC", "Thunder-5330 ADC", NEW_MODEL, "Thunder-5440 ADC", "Thunder-5630 ADC"],
    [1, 1, 1, 1, 3],
    [
        col("性能", "Application Throughput (L4/L7)", ["80 Gbps / 80 Gbps", "78 Gbps / 78 Gbps", "79 Gbps / 78 Gbps", "100 Gbps / 100 Gbps", "79 Gbps / 78 Gbps"]),
        col("性能", "Layer 4 CPS", ["2.9 Million", "3.1 Million", "3.7 Million", "4 Million", "6 Million"]),
        col("性能", "Layer 4 HTTP RPS", ["15 Million", "15 Million", "20 Million", "22 Million", "32.5 Million"]),
        col("性能", "Layer 4 Concurrent Sessions", ["128 Million", "128 Million", "256 Million", "256 Million", "256 Million"]),
        col("性能", "Layer 7 CPS (1:1)*1", ["750K", "770K", "790K", "950K", "1.5 Million"]),
        col("性能", "SSL Bulk Throughput*2", ["25 Gbps", "30 Gbps", "30 Gbps", "45 Gbps", "45 Gbps"]),
        col("性能", "SSL CPS*2", [
            "RSA: 70K; ECDSA: 42K",
            "RSA: 70K; ECDSA: 50K",
            "RSA (1K): 111K; RSA (2K): 110K",
            "RSA: 100K; ECDSA: 60K",
            "RSA (1K): 180K; RSA (2K): 174K",
        ]),
        col("性能", "DDoS Protection (SYN Flood) SYN/sec", ["166 Million", "112 Million", "112 Million", "166 Million", "100 Million"]),
        col("性能", "Application Delivery Partitions (ADP)", ["127", "127", "1,023", "1,023", "1,023"]),
        col("接口", "1 GE Fiber (SFP)", ["0", "0", "0", "0", "4"]),
        col("接口", "1/10 GE Fiber (SFP+)", ["24", "8", "16", "24", "24"]),
        col("接口", "40 GE Fiber (QSFP+)", ["4", "0", "4", "4", "4"]),
        shared("接口", "Management Ports", MGMT_B, 5),
        col("硬件", "Processor", ["Intel Xeon 6-core", "Intel Xeon 10-core", "Intel Xeon 10-core", "Intel Xeon 12-core", "2 x Intel Xeon 8-core"]),
        col("硬件", "Memory (ECC RAM)", ["32 GB", "32 GB", "64 GB", "64 GB", "128 GB"]),
        shared("硬件", "Storage", "SSD", 5),
        col("硬件", "Hardware Acceleration", ["2 x FTA-4", "FTA-4", "2 x FTA-3", "2 x FTA-4", "4 x FTA-2"]),
        shared("硬件", "SSL Security Processor ('S' Models)", "Yes", 5),
        col("硬件", "Hardware Security Module (HSM)", ["N/A", "N/A", "N/A", "Yes", "N/A"]),
        col("外形", "Dimensions (inches)", [
            "1.75 (H) x 17.5 (W) x 30 (D)",
            "1.75 (H) x 17.5 (W) x 17.15 (D)",
            "1.75 (H) x 17 (W) x 24.6 (D)",
            "1.75 (H) x 17.5 (W) x 30 (D)",
            "5.3 (H) x 16.9 (W) x 28 (D)",
        ]),
        col("外形", "Rack Units (Mountable)", ["1U", "1U", "1U", "1U", "3U"]),
        col("外形", "Unit Weight", ["32.5 lbs", "23 lbs", "25.6 lbs", "32.5 lbs", "72 lbs / 76.5 lbs*4"]),
        col("电气", "Power Supply (DC option available)", [
            f"Dual 1100W RPS; {PLAT}",
            f"Dual 600W RPS; {PLAT}",
            f"Dual 600W RPS; {PLAT}",
            f"Dual 1100W RPS; {PLAT}",
            f"2+2 1100W RPS; {PLAT}",
        ]),
        col("电气", "Power Consumption (Typical/Max)*3", ["360W / 445W", "210W / 260W", "288W / 345W", "360W / 445W", "780W / 890W"]),
        col("电气", "Heat in BTU/hour (Typical/Max)*3", ["1,229 / 1,519", "717 / 887", "983 / 1,178", "1,229 / 1,519", "2,661 / 3,037"]),
        shared("电气", "Cooling Fan", "Hot Swap Smart Fans", 5),
        shared("环境", "Operating Ranges", OP, 5),
        col("认证", "Regulatory Certifications", [
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, KCC, BSMI, RCM | RoHS, FIPS 140-2^|*5",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, BSMI, RCM, NEBS | RoHS",
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, KCC, BSMI, RCM | RoHS",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, BSMI, RCM | RoHS",
            "FCC Class A, UL, CE, TUV, CB, VCCI, KCC^, EAC, FAC | RoHS, CC EAL2+",
        ]),
        shared("认证", "Standard Warranty", WAR, 5),
        shared("脚注", "脚注", FN_ADC, 5),
    ],
    FN_ADC,
)

T4 = table(
    ["Thunder-5840 ADC", "Thunder-5840-11 ADC", "Thunder-6430 ADC", "Thunder-6440 ADC"],
    [1, 1, 1, 1],
    [
        col("性能", "Application Throughput (L4/L7)", ["115 Gbps / 113 Gbps", "115 Gbps / 113 Gbps", "150 Gbps / 145 Gbps", "160 Gbps / 150 Gbps"]),
        col("性能", "Layer 4 CPS", ["6.2 Million", "6.2 Million", "5.3 Million", "5.5 Million"]),
        shared("性能", "Layer 4 HTTP RPS", "31 Million", 4),
        shared("性能", "Layer 4 Concurrent Sessions", "256 Million", 4),
        col("性能", "Layer 7 CPS (1:1)*1", ["1.5 Million", "1.5 Million", "1.35 Million", "1.4 Million"]),
        col("性能", "SSL Bulk Throughput*2", ["55 Gbps", "55 Gbps", "46 Gbps", "60 Gbps"]),
        col("性能", "SSL CPS*2", [
            "RSA: 150K; ECDSA: 90K",
            "RSA: 150K; ECDSA: 90K",
            "RSA (1K): 134K; RSA (2K): 130K",
            "RSA (1K): 180K; RSA (2K): 180K",
        ]),
        col("性能", "DDoS Protection (SYN Flood) SYN/sec", ["166 Million", "166 Million", "223 Million", "332 Million"]),
        shared("性能", "Application Delivery Partitions (ADP) L3V", "1,023", 4),
        col("接口", "1/10 GE Fiber (SFP+)", ["24", "48", "16", "48"]),
        col("接口", "40 GE Fiber (QSFP+)", ["4", "0", "4", "4"]),
        col("接口", "100 GE Fiber", ["0", "4 (QSFP28)", "0", "0"]),
        shared("接口", "Management Ports", MGMT_B, 4),
        col("硬件", "Processor", ["Intel Xeon 18-core", "Intel Xeon 18-core", "2 x Intel Xeon 8-core", "2 x Intel Xeon 10-core"]),
        col("硬件", "Memory (ECC RAM)", ["64 GB", "64 GB /128 GB*4", "128 GB", "128 GB"]),
        shared("硬件", "Storage", "SSD", 4),
        col("硬件", "Hardware Acceleration", ["2 x FTA-4", "2 x FTA-4", "4 x FTA-3", "3 x FTA-4"]),
        col("硬件", "SSL Security Processor ('S' Models)", ["Yes", "Yes", "N/A", "Yes"]),
        col("硬件", "Hardware Security Module (HSM)", ["Yes", "N/A", "N/A", "N/A"]),
        shared("外形", "Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)", 4),
        shared("外形", "Rack Units (Mountable)", "1U", 4),
        col("外形", "Unit Weight", ["32.5 lbs", "34.3 lbs", "39 lbs", "36 lbs"]),
        col("电气", "Power Supply (DC option available)", [
            f"Dual 1100W RPS; {PLAT}",
            f"Dual 1500W RPS; {PLAT}",
            f"Dual 1100W RPS; {PLAT}",
            f"Dual 1100W RPS; {PLAT}",
        ]),
        col("电气", "Power Consumption (Typical/Max)*3", ["375W / 470W", "550W / 760W", "590W / 680W", "480W / 550W"]),
        col("电气", "Heat in BTU/hour (Typical/Max)*3", ["1,280 / 1,604", "1,877 /2,594", "2,013 / 2,320", "1,638 / 1,877"]),
        shared("电气", "Cooling Fan", "Hot Swap Smart Fans", 4),
        shared("环境", "Operating Ranges", OP, 4),
        col("认证", "Regulatory Certifications", [
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, BSMI, RCM | RoHS",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC^, BSMI, RCM | RoHS^",
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, KCC, BSMI, RCM, EAC, FAC, NEBS | RoHS, CC EAL2+",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, BSMI, RCM | RoHS",
        ]),
        shared("认证", "Standard Warranty", WAR, 4),
        shared("脚注", "脚注", FN_ADC, 4),
    ],
    FN_ADC,
)

T5 = table(
    ["Thunder-6630 ADC", "Thunder-7440 ADC", "Thunder-7440-11 ADC"],
    [3, 1, 1],
    [
        col("性能", "Application Throughput (L4/L7)", ["150 Gbps / 145 Gbps", "220 Gbps / 200 Gbps", "220 Gbps / 200 Gbps"]),
        col("性能", "Layer 4 CPS", ["7.1 Million", "10.5 Million", "10.5 Million"]),
        col("性能", "Layer 4 HTTP RPS", ["38 Million", "44 Million", "44 Million"]),
        shared("性能", "Layer 4 Concurrent Sessions", "256 Million", 3),
        col("性能", "Layer 7 CPS (1:1)*1", ["1.6 Million", "2.8 Million", "2.8 Million"]),
        col("性能", "SSL Bulk Throughput*2", ["64 Gbps", "75 Gbps", "75 Gbps"]),
        col("性能", "SSL CPS*2", [
            "RSA (1K): 190K; RSA (2K): 174K",
            "RSA (1K): 200K; RSA (2K): 200K",
            "RSA (1K): 200K; RSA (2K): 200K",
        ]),
        col("性能", "DDoS Protection (SYN Flood) SYN/sec", ["223 Million", "332 Million", "332 Million"]),
        shared("性能", "Application Delivery Partitions (ADP) L3V", "1,023", 3),
        col("接口", "1/10 GE Fiber (SFP+)", ["12", "48", "48"]),
        col("接口", "40 GE Fiber (QSFP+)", ["0", "4", "0"]),
        col("接口", "100 GE Fiber (CXP)", ["4", "0", "4 (QSFP28)"]),
        shared("接口", "Management Ports", MGMT_B, 3),
        col("硬件", "Processor", ["2 x Intel Xeon 12-core", "2 x Intel Xeon 18-core", "2 x Intel Xeon 18-core"]),
        shared("硬件", "Memory (ECC RAM)", "128 GB", 3),
        shared("硬件", "Storage", "SSD", 3),
        col("硬件", "Hardware Acceleration", ["4 x FTA-3", "3 x FTA-4", "3 x FTA-4"]),
        shared("硬件", "SSL Security Processor ('S' Models)", "Yes", 3),
        col("硬件", "Hardware Security Module (HSM)", ["Yes", "N/A", "N/A"]),
        col("外形", "Dimensions (inches)", [
            "5.3 (H) x 16.9 (W) x 28 (D)",
            "1.75 (H) x 17.5 (W) x 30 (D)",
            "1.75 (H) x 17.5 (W) x 30 (D)",
        ]),
        col("外形", "Rack Units (Mountable)", ["3U", "1U", "1U"]),
        col("外形", "Unit Weight", ["74.5 lbs / 78 lbs*4", "36 lbs", "37 lbs"]),
        col("电气", "Power Supply (DC option available)", [
            f"2+2 1100W RPS; {PLAT}",
            f"Dual 1100W RPS; {PLAT}",
            f"Dual 1500W RPS; {PLAT}",
        ]),
        col("电气", "Power Consumption (Typical/Max)*3", ["995W / 1,150W", "690W / 820W", "820W / 950W"]),
        col("电气", "Heat in BTU/hour (Typical/Max)*3", ["3,395 / 3,924", "2,355 / 2,798", "2,798 / 3,242"]),
        shared("电气", "Cooling Fan", "Hot Swap Smart Fans", 3),
        shared("环境", "Operating Ranges", OP, 3),
        col("认证", "Regulatory Certifications", [
            "FCC Class A, UL, CE, TUV, CB, VCCI, KCC^, EAC, FAC | RoHS, CC EAL2+, FIPS 140-2^|*5",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC, KCC, BSMI, RCM | RoHS, FIPS 140-2^|*5",
            "FCC Class A, UL, CE, GS, CB, VCCI, CCC^, KCC^, BSMI, RCM | RoHS^",
        ]),
        shared("认证", "Standard Warranty", WAR, 3),
        shared("脚注", "脚注", FN_ADC, 3),
    ],
    FN_ADC,
)

SPE = table(
    ["Thunder-4435 SPE", "Thunder-5435 SPE", "Thunder-6435 SPE", "Thunder-6635 SPE"],
    [1, 1, 1, 3],
    [
        col("性能", "Application Throughput (L4/L7)", ["38 Gbps / 38 Gbps", "78 Gbps / 77 Gbps", "153 Gbps / 150 Gbps", "150 Gbps / 145 Gbps"]),
        col("性能", "Layer 4 CPS", ["3.1 Million", "3.7 Million", "7.1 Million", "7.1 Million"]),
        col("性能", "Layer 4 HTTP RPS", ["12 Million", "20 Million", "38 Million", "38 Million"]),
        col("性能", "Layer 4 Concurrent Sessions", ["128 Million", "256 Million", "256 Million", "256 Million"]),
        col("性能", "Layer 7 CPS (1:1)*1", ["660K", "790K", "1.6 Million", "1.6 Million"]),
        col("性能", "SSL Bulk Throughput (RSA 2K keys)*2", ["26 Gbps", "37 Gbps", "60 Gbps", "64 Gbps"]),
        col("性能", "SSL CPS (RSA 2K keys)*2", ["65K", "65K", "135K", "174K"]),
        col("性能", "DDoS Protection (SYN Flood) SYN/sec", ["55 Million", "112 Million", "223 Million", "223 Million"]),
        shared("性能", "Application Delivery Partitions (ADP)", "1,023", 4),
        col("接口", "1/10 GE Fiber (SFP+)", ["16", "16", "16", "12"]),
        col("接口", "40 GE Fiber (QSFP+)", ["0", "4", "4", "0"]),
        col("接口", "100 GE Fiber (CXP)", ["0", "0", "0", "4"]),
        shared("接口", "Management Ports", MGMT_B, 4),
        col("硬件", "Processor (Intel Xeon)", ["10-core", "10-core", "2 x 12-core", "2 x 12-core"]),
        col("硬件", "Memory (ECC RAM)", ["64 GB", "64 GB", "128 GB", "128 GB"]),
        shared("硬件", "Storage", "SSD", 4),
        col("硬件", "Hardware Acceleration", ["FTA-3, SPE", "2 x FTA-3, SPE", "4 x FTA-3, SPE", "4 x FTA-3, SPE"]),
        col("硬件", "SSL Security Processor ('S' Models)", ["N/A", "N/A", "Yes", "Yes"]),
        col("外形", "Dimensions (inches)", [
            "1.75 (H) x 17.5 (W) x 30 (D)",
            "1.75 (H) x 17.5 (W) x 30 (D)",
            "1.75 (H) x 17.5 (W) x 30 (D)",
            "5.3 (H) x 16.9 (W) x 28 (D)",
        ]),
        col("外形", "Rack Units (Mountable)", ["1U", "1U", "1U", "3U"]),
        col("外形", "Unit Weight", ["34.5 lbs", "35.5 lbs", "39 lbs", "74.5 lbs / 78 lbs*4"]),
        col("电气", "Power Supply (DC option available)", [
            f"Dual 1100W RPS; {PLAT}",
            f"Dual 1100W RPS; {PLAT}",
            f"Dual 1100W RPS; {PLAT}",
            f"2+2 1100W RPS; {PLAT}",
        ]),
        col("电气", "Power Consumption (Typical/Max)*3", ["350W / 420W", "400W / 480W", "620W / 710W", "995W / 1,150W"]),
        col("电气", "Heat in BTU/hour (Typical/Max)*3", ["1,195 / 1,433", "1,365 / 1,638", "2,116 / 2,423", "3,395 / 3,924"]),
        shared("电气", "Cooling Fan", "Hot Swap Smart Fans", 4),
        shared("环境", "Operating Ranges", OP, 4),
        col("认证", "Regulatory Certifications", [
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, MSIP, BSMI, RCM, EAC, NEBS | RoHS",
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, BSMI, RCM, EAC, NEBS | RoHS",
            "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, BSMI, RCM, EAC, NEBS | RoHS",
            "FCC Class A, UL, CE, TUV, CB, VCCI, EAC, FAC | RoHS",
        ]),
        shared("认证", "Standard Warranty", WAR, 4),
        shared("脚注", "脚注", FN_SPE, 4),
    ],
    FN_SPE,
)

LOW = table(
    ["Thunder-4435 ADC"],
    [1],
    [
        col("性能", "Mean Latency L7", ["3.9 µs"]),
        col("性能", "Max Latency L7", ["4.2 µs"]),
        col("性能", "Jitter L7", ["0.4 µs"]),
        col("性能", "Concurrent NAT Sessions", ["32,000"]),
        col("接口", "1/10 GE Fiber (SFP+)", ["16"]),
        shared("接口", "Management Ports", MGMT_B, 1),
        col("硬件", "Processor (Intel Xeon)", ["10-core"]),
        col("硬件", "Memory (ECC RAM)", ["64 GB"]),
        shared("硬件", "Storage", "SSD", 1),
        col("硬件", "Hardware Acceleration", ["FTA-3, SPE"]),
        col("外形", "Dimensions (inches)", ["1.75 (H) x 17.5 (W) x 30 (D)"]),
        col("外形", "Rack Units (Mountable)", ["1U"]),
        col("外形", "Unit Weight", ["34.5 lbs"]),
        col("电气", "Power Supply (DC option available)", [f"Dual 1100W RPS; {PLAT}"]),
        col("电气", "Power Consumption (Typical/Max)", ["350W / 420W"]),
        col("电气", "Heat in BTU/hour (Typical/Max)", ["1,195 / 1,433"]),
        shared("电气", "Cooling Fan", "Hot Swap Smart Fans", 1),
        shared("环境", "Operating Ranges", OP, 1),
        col("认证", "Regulatory Certifications", ["FCC Class A, UL, CE, TUV, CB, VCCI, CCC, MSIP, BSMI, RCM, EAC, NEBS | RoHS"]),
        shared("认证", "Standard Warranty", WAR, 1),
    ],
    "",
)

TABLES = [T1, T2, T3, T4, T5, SPE, LOW]
MODEL_IDS = {
    "Thunder-840 ADC": "NET-00118",
    "Thunder-930 ADC": "NET-00119",
    "Thunder-940 ADC": "NET-00120",
    "Thunder-1030S ADC": "NET-00094",
    "Thunder-1040 ADC": "NET-00095",
    "Thunder-3030S ADC": "NET-00096",
    "Thunder-3040 ADC": "NET-00097",
    "Thunder-3230 ADC": "NET-00098",
    "Thunder-3430 ADC": "NET-00102",
    "Thunder-4430 ADC": "NET-00103",
    "Thunder-4440 ADC": "NET-00105",
    "Thunder-5330 ADC": "NET-00106",
    "Thunder-5440 ADC": "NET-00108",
    "Thunder-5630 ADC": "NET-00109",
    "Thunder-5840 ADC": "NET-00110",
    "Thunder-5840-11 ADC": "NET-00111",
    "Thunder-6430 ADC": "NET-00112",
    "Thunder-6440 ADC": "NET-00113",
    "Thunder-6630 ADC": "NET-00114",
    "Thunder-7440 ADC": "NET-00115",
    "Thunder-7440-11 ADC": "NET-00116",
    "Thunder-4435 SPE": "NET-00141",
    "Thunder-5435 SPE": "NET-00142",
    "Thunder-6435 SPE": "NET-00143",
    "Thunder-6635 SPE": "NET-00144",
    "Thunder-4435 ADC": "NET-00104",
    NEW_MODEL: NEW_ID,
}


def fields_of(spec: dict, index: int) -> list[tuple[str, str, str]]:
    return [(section, name, values[index]) for section, name, values in spec["rows"]]


def model_records() -> list[dict]:
    records = []
    for spec in TABLES:
        for index, model in enumerate(spec["models"]):
            throughput = ""
            for section, name, values in spec["rows"]:
                if name.startswith("Application Throughput"):
                    throughput = values[index]
            records.append({
                "model": model,
                "standard_id": MODEL_IDS[model],
                "rack": spec["racks"][index],
                "fields": fields_of(spec, index),
                "throughput": throughput,
                "summary": f"{throughput + '；' if throughput else ''}{spec['racks'][index]}U",
            })
    return records


def dump_database() -> None:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        [
            "pg_dump", "-Fc",
            "-h", engine.url.host or "localhost",
            "-p", str(engine.url.port or 5432),
            "-U", engine.url.username or "device_inventory_user",
            "-d", engine.url.database or "device_inventory_ai_quote_test",
            "-f", str(dest),
        ],
        check=True,
        env=env,
    )
    print("backup", dest)


def install_pdf() -> None:
    blob = SRC_PDF.read_bytes()
    if blob[:5] != b"%PDF-" or len(blob) != 2216839:
        raise SystemExit(f"规格书不是预期的 PDF: {len(blob)}")
    for dest in (ROOT / "data" / "device_specs" / "pdfs" / PDF_REL, OTHER_PDF):
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC_PDF, dest)
    if not SRC_PDF.is_file():
        raise SystemExit("原件被移走了")


def snap(device: NetworkDevice) -> tuple:
    return (
        device.model, device.template_id, device.original_price, device.spec_product_id,
        device.alias or "", bool(device.is_archived),
    )


def write_product(db, device: NetworkDevice, fields: list[tuple[str, str, str]], summary: str, basis: str) -> int:
    if device.spec_product_id:
        spec = db.get(DeviceSpecProduct, device.spec_product_id)
        db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec.id).delete()
    else:
        spec = DeviceSpecProduct(
            batch="网络规格补采20261215-ADC2018",
            manufacturer=device.manufacturer,
            series=device.series,
            model=device.model,
            device_category="网络",
            collection_result="已提取",
            field_count=0,
        )
        db.add(spec)
        db.flush()
        device.spec_product_id = spec.id
    for index, (section, name, value) in enumerate(fields):
        db.add(DeviceSpecField(
            product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index,
        ))
    spec.model = device.model
    spec.site = "A10 Networks"
    spec.page_url = None
    spec.collect_date = "2026-12-15"
    spec.channel_type = "官网"
    spec.channel_note = "官网 2018 Thunder ADC 规格书"
    spec.remark = basis
    spec.pdf_filename = PDF_REL
    spec.field_count = len(fields)
    device.spec_match_method = "官网规格书/型号精确匹配"
    device.source_level = "A"
    device.source_url = None
    device.evidence_file = PDF_REL
    device.spec_summary = summary
    device.switching_cap_gbps = None
    device.downlink_ports = None
    device.uplink_ports = None
    return len(fields)


def apply(db) -> list[dict]:
    records = model_records()
    siblings = db.query(NetworkDevice).filter(NetworkDevice.standard_id.in_(["NET-00106", "NET-00108"])).all()
    templates = {row.standard_id: row.template_id for row in siblings}
    if templates.get("NET-00106") != "T-LB-HIGH" or templates.get("NET-00108") != "T-LB-HIGH":
        raise RuntimeError(f"5330/5440 的 template 不是 T-LB-HIGH: {templates}")
    if db.query(NetworkDevice).filter(NetworkDevice.standard_id == NEW_ID).first():
        raise RuntimeError("NET-14203 已存在")
    if db.query(NetworkDevice).filter(NetworkDevice.model == NEW_MODEL).first():
        raise RuntimeError("Thunder-5430-11 ADC 已存在")
    frozen = {
        sid: snap(db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one())
        for sid in FROZEN
    }
    prices = {}
    for item in records:
        if item["standard_id"] == NEW_ID:
            continue
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).one()
        if device.model != item["model"]:
            raise RuntimeError(f"{item['standard_id']} 型号是 {device.model}")
        if item["standard_id"] != "NET-00095" and device.spec_product_id:
            raise RuntimeError(f"{item['standard_id']} 已有规格，不覆盖")
        prices[item["standard_id"]] = (device.template_id, device.original_price)
    dump_database()
    install_pdf()
    parent = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00106").one()
    created = NetworkDevice(
        standard_id=NEW_ID,
        manufacturer=parent.manufacturer,
        series=parent.series,
        model=NEW_MODEL,
        category_3=parent.category_3,
        source_sheet=parent.source_sheet,
        network_family=parent.network_family,
        template_id="T-LB-HIGH",
        original_price=None,
        verify_status="模型初算",
        classify_basis="2018 Thunder ADC 规格书有独立列 5430-11ADC。不是 Thunder-5430 ADC。template_id 与 5330、5440 同为 T-LB-HIGH。原价留空。",
        is_archived=False,
    )
    db.add(created)
    db.flush()
    written = []
    for item in records:
        device = created if item["standard_id"] == NEW_ID else db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).one()
        if item["standard_id"] == "NET-00095":
            basis = "用 2018 规格书 1040 ADC 列替换新闻稿。吞吐从 15 Gbps of application throughput 改为 20 Gbps / 20 Gbps，两套数字不并存。"
        elif item["standard_id"] == NEW_ID:
            basis = "规格书列名 5430-11ADC。新增 Thunder-5430-11 ADC，template_id 为 T-LB-HIGH，与 5330、5440 相同。没有写入 Thunder-5430 ADC。原价留空。"
        elif item["model"] == "Thunder-4435 ADC":
            basis = "低时延页的 Thunder 4435 只写入 Thunder-4435 ADC。没有写入 SPE、CGN 或 TPS。"
        elif item["model"].endswith(" SPE"):
            basis = "SPE 表只写入对应 SPE 行。"
        else:
            basis = "2018 Thunder ADC 规格书该型号自己的列，加上该表横跨各列的共用行。没有抄相邻列。"
        count = write_product(db, device, item["fields"], item["summary"], basis)
        device.rack_units = item["rack"]
        written.append({**item, "field_count": count, "basis": basis, "manufacturer": device.manufacturer})
    for item in records:
        if item["standard_id"] == NEW_ID:
            continue
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).one()
        template_id, original_price = prices[item["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.model != item["model"]:
            raise RuntimeError(f"{item['standard_id']} 价格、模板或型号被改动")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{item['standard_id']} 写入了不该写的结构化列")
    if created.template_id != "T-LB-HIGH" or created.original_price is not None:
        raise RuntimeError("新增行的模板或价格不对")
    for sid, before in frozen.items():
        if snap(db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()) != before:
            raise RuntimeError(f"{sid} 不应改")
    text_1040 = " ".join(
        row.field_value for row in db.query(DeviceSpecField).join(
            NetworkDevice, NetworkDevice.spec_product_id == DeviceSpecField.product_id
        ).filter(NetworkDevice.standard_id == "NET-00095")
    )
    if "15 Gbps" in text_1040 or "20 Gbps / 20 Gbps" not in text_1040:
        raise RuntimeError(f"1040 吞吐没有替换干净: {text_1040[:180]}")
    adc_4435 = " ".join(name + value for _, name, value in next(item["fields"] for item in written if item["model"] == "Thunder-4435 ADC"))
    spe_4435 = " ".join(name + value for _, name, value in next(item["fields"] for item in written if item["model"] == "Thunder-4435 SPE"))
    if "3.9" not in adc_4435 or "38 Gbps / 38 Gbps" in adc_4435:
        raise RuntimeError("低时延 4435 写错了")
    if "38 Gbps / 38 Gbps" not in spe_4435 or "3.9" in spe_4435:
        raise RuntimeError("4435 SPE 写错了")
    db.commit()
    return written


def _put(ws, row, col, value):
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel(rows: list[dict]) -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.cell(2, 2).value != "NET-00001":
        raise SystemExit("明细表不是当前这份")
    by_id = {}
    for excel_row in range(2, detail.max_row + 1):
        sid = detail.cell(excel_row, 2).value
        if sid:
            by_id.setdefault(sid, excel_row)
    for item in rows:
        values = {
            5: "完全匹配",
            6: item["model"],
            8: PDF_REL,
            9: PDF_REL,
            10: item["field_count"],
            11: item["summary"],
            12: item["basis"],
            13: "高",
            14: "官网",
            15: "A10 Networks",
            16: "",
        }
        excel_row = by_id.get(item["standard_id"])
        if excel_row:
            for col, value in values.items():
                _put(detail, excel_row, col, value)
        else:
            excel_row = detail.max_row + 1
            for col, value in enumerate([
                "网络", item["standard_id"], item["manufacturer"], item["model"], "完全匹配",
                item["model"], "", PDF_REL, PDF_REL, item["field_count"], item["summary"],
                item["basis"], "高", "官网", "A10 Networks", "",
            ], 1):
                _put(detail, excel_row, col, value)
    params = wb["参数明细"]
    for excel_row in range(params.max_row, 1, -1):
        if params.cell(excel_row, 2).value == "NET-00095":
            params.delete_rows(excel_row)
    for item in rows:
        for section, name, value in item["fields"]:
            excel_row = params.max_row + 1
            for col, cell in enumerate([
                "网络", item["standard_id"], item["manufacturer"], item["model"], "完全匹配", section, name, value,
            ], 1):
                _put(params, excel_row, col, cell)
    pending = wb["待核"]
    written_ids = {item["standard_id"] for item in rows}
    for excel_row in range(pending.max_row, 1, -1):
        if pending.cell(excel_row, 2).value in written_ids:
            pending.delete_rows(excel_row)
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    row = summary.max_row + 2
    summary.cell(row, 1, "2018 Thunder ADC 规格书已按独立列写入。Thunder-1040 吞吐从新闻稿 15 Gbps 改为 20 Gbps / 20 Gbps。新增 Thunder-5430-11 ADC，template_id 为 T-LB-HIGH，原价留空。").font = FONT
    summary.cell(row, 1).alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    db = SessionLocal()
    try:
        rows = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(rows)
    print("wrote", len(rows), NEW_ID)


if __name__ == "__main__":
    main()

"""写入 NET-00107 到 NET-00189 里还没有规格页的 50 条。

只抄各型号自己的列。CGN、TPS、HVA 不使用 ADC 列。
Thunder-5430 ADC 没有自己的列，不抄 Thunder-5430-11 ADC。
不改 original_price 和 template_id。待核和仍未找到不改库。
"""
from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
TMP = Path("/tmp/spec50")
OTHER_ROOT = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")

PDFS = {
    "cgn": {
        "src": TMP / "cgn-2023.pdf",
        "size": 1180213,
        "rel": "网络-A10/a10-ds-15102-en-28-thunder-cgn-2023.pdf",
        "url": "https://www.cyberdatabrasil.com.br/equipamentos/a10/thunder-1040cgn/thunder-1040cgn.pdf",
        "note": "A10 规格书 A10-DS-15102-EN-28（2023-09）",
    },
    "tps23": {
        "src": TMP / "tps-2023.pdf",
        "size": 570759,
        "rel": "网络-A10/a10-ds-15101-en-34-thunder-tps-2023.pdf",
        "url": "https://www.cyberdatabrasil.com.br/equipamentos/a10/thunder-14045/thunder-14045.pdf",
        "note": "A10 规格书 A10-DS-15101-EN-34（2023-03）",
    },
    "tps17": {
        "src": TMP / "tps-2017.pdf",
        "size": 1356860,
        "rel": "网络-A10/a10-ds-15101-en-15-thunder-tps-2017.pdf",
        "url": "https://www.teslakom.com/resimler/A10-DS-15101-EN(1).pdf",
        "note": "A10 规格书 A10-DS-15101-EN-15（2017-10）",
    },
    "hva": {
        "src": TMP / "hva-adc.pdf",
        "size": 1300512,
        "rel": "网络-A10/a10-ds-15100-en-06-thunder-hva.pdf",
        "url": "https://www.cc.com.pl/pl/prods/a10/pdf/A10-DS-15100-EN.pdf",
        "note": "A10 规格书 A10-DS-15100-EN-06 的 HVA 表",
    },
}

FN_CGN = (
    "*1 With base model. Number varies by SSL model. *2 Optional RPS. *3 FIPS model must be purchased. "
    "*4 10 Gbps speed only. *5 Capacity can be increased (doubled) from ACOS 5.2.1-P7/6.0.1 onward. "
    "*6 To be increased to 1,023 in an upcoming patch release scheduled in Q4 2023. ^ Certification in process."
)
FN_CGN_SPE = (
    "^ Packets per second. Hardware-based selective dynamic filtering feature is available on Thunder CGN SPE family. "
    "* With base model. Number varies by SSL model. + Thunder 14045 comes with a splitter cable for console to provide access to both modules. "
    "*1 FIPS model must be purchased and FIPS certification is in process. "
    "*2 Capacity can be increased (doubled) from ACOS 5.2.1-P7/6.0.1 onward."
)
FN_TPS23 = (
    "*1 Throughput performances are traffic-forwarding capacity and measured with legitimate traffic with DDoS protection enabled. "
    "*2 With base model. *3 10Gbps speed only. *4 Optional RPS available. "
    "*5 Fixed SFP+ optical ports with dual rate (10GBASE-SR and 1000BASE-SX). "
    "*6 Active CPU core counts and memory size may vary depending on the modular license. "
    "^ Certification in process. + Thunder 14045 comes with a splitter cable for console to provide access to both modules."
)
FN_TPS17 = (
    "*1 Throughput performances are traffic-forwarding capacity and measured with legitimate traffic with DDoS protection enabled. "
    "*2 With base model. The value may vary with SSL and/or Hardware Bypass options. "
    "*3 Hardware SYN cookie for dual blade will be supported in a future release. ^ Certification in process."
)
FN_HVA = (
    "* Performance varies by number of virtual machines running and hardware resources assigned. "
    "‡ Certification in process."
)
PLATINUM = "80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"
PLATINUM_TPS = "80 Plus Platinum efficiency, 100-240 VAC, 50-60 Hz"
OPS = "Temperature 0° - 40° C | Humidity 5% - 95%"
WARRANTY = "90-day Hardware and Software"
WARRANTY_DAY = "90-Day Hardware and Software"


def F(*rows: tuple[str, str, str], note: str) -> list[tuple[str, str, str]]:
    return [*rows, ("脚注", "脚注", note)]


def P(name: str, value: str) -> tuple[str, str, str]:
    return ("性能", name, value)


def N(name: str, value: str) -> tuple[str, str, str]:
    return ("接口", name, value)


def H(name: str, value: str) -> tuple[str, str, str]:
    return ("硬件", name, value)


CGN_MGMT = "Ethernet Mgmt Port, RJ-45 Console Port"
CGN_MGMT_LOM = "Ethernet Mgmt Port, RJ-45 Console Port, Lights Out Management"
CGN_SPE_MGMT = "Ethernet Mgmt Port, RJ-45 Console Port+, Lights Out Management"

WRITTEN = [
    {
        "standard_id": "NET-00121", "model": "Thunder-1040 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "20 Gbps；1U",
        "basis": "2023 CGN 规格书 1040 CGN 列。没有抄 940 的 10 Gbps，也没有抄 ADC 或 TPS。",
        "fields": F(
            P("Throughput", "20 Gbps"),
            P("Full TCP Connections per Second", "300K"),
            P("Concurrent Sessions", "32 Million"),
            P("Application Delivery Partitions (ADP)", "32"),
            N("1 GE Copper", "5"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "4*4"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", CGN_MGMT),
            H("Processor", "Intel Communication Processor"), H("Memory (ECC RAM)", "8 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 17.25 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "15 lbs; 17 lbs (RPS)"),
            H("Power Supply (DC option available)", f"Single 750W*2; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "80W / 110W"),
            H("Heat in BTU/Hour (typical/max)*1", "273 / 376"),
            H("Cooling Fan (front-to-back airflow)", "Removable Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00123", "model": "Thunder-3350 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "40 Gbps；1U",
        "basis": "2023 CGN 规格书 3350 CGN 列。没有抄 3350-E 或 3350S。",
        "fields": F(
            P("Throughput", "40 Gbps"), P("Full TCP Connections per Second", "900K"),
            P("Concurrent Sessions", "96 Million"), P("Application Delivery Partitions (ADP)", "127"),
            N("1 GE Copper", "6"), N("1 GE Fiber (SFP)", "2"), N("1/10 GE Fiber (SFP+)", "4*4"),
            N("25 GE Fiber (SFP28)", "4"), N("40 GE Fiber (QSFP+)", "4"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", CGN_MGMT),
            H("Processor", "Intel Xeon 8-core"), H("Memory (ECC RAM)", "32 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 18(D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "18 lbs"),
            H("Power Supply (DC option available)", f"Dual 750W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "165W / 238W"),
            H("Heat in BTU/Hour (typical/max)*1", "564 / 831"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00124", "model": "Thunder-3350-E CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "30 Gbps；1U",
        "basis": "2023 CGN 规格书 3350-E CGN 列。没有抄 3350 或 940。",
        "fields": F(
            P("Throughput", "30 Gbps"), P("Full TCP Connections per Second", "500K"),
            P("Concurrent Sessions", "64 Million"), P("Application Delivery Partitions (ADP)", "64"),
            N("1 GE Copper", "6"), N("1 GE Fiber (SFP)", "2"), N("1/10 GE Fiber (SFP+)", "8 + 4*4"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", CGN_MGMT),
            H("Processor", "Intel Xeon 8-core"), H("Memory (ECC RAM)", "16 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 18(D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "18 lbs"),
            H("Power Supply (DC option available)", f"Dual 750W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "151W / 205W"),
            H("Heat in BTU/Hour (typical/max)*1", "516 / 700"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00125", "model": "Thunder-3350S CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "50 Gbps；1U",
        "basis": "2023 CGN 规格书 3350S CGN 列。没有抄 3350。",
        "fields": F(
            P("Throughput", "50 Gbps"), P("Full TCP Connections per Second", "1.5 Million"),
            P("Concurrent Sessions", "128 Million"), P("Application Delivery Partitions (ADP)", "1,023"),
            N("1 GE Copper", "6"), N("1 GE Fiber (SFP)", "2"), N("1/10 GE Fiber (SFP+)", "8+4*4"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", CGN_MGMT),
            H("Processor", "Intel Xeon 14-core"), H("Memory (ECC RAM)", "64 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 18(D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "18 lbs"),
            H("Power Supply (DC option available)", f"Dual 750W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "175W / 222W"),
            H("Heat in BTU/Hour (typical/max)*1", "598 / 758"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS, FIPS 140-2^|*3"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00127", "model": "Thunder-4440 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "78 Gbps；1U",
        "basis": "2023 CGN 规格书 4440 CGN 列。没有抄 5440。",
        "fields": F(
            P("Throughput", "78 Gbps"), P("Full TCP Connections per Second", "1.5 Million"),
            P("Concurrent Sessions", "128 Million"), P("Application Delivery Partitions (ADP)", "127"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "24"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "4"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port, Lights Out Management"),
            H("Processor", "Intel Xeon 6-core"), H("Memory (ECC RAM)", "32 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2 x FTA-4"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "32.5 lbs"),
            H("Power Supply (DC option available)", f"Dual 1100W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "360W / 445W"),
            H("Heat in BTU/Hour (typical/max)*1", "1,229 / 1,519"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00128", "model": "Thunder-5440 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "100 Gbps；1U",
        "basis": "2023 CGN 规格书 5440 CGN 列。连接数按规格书原文 2 milion 保留。没有抄 5840。",
        "fields": F(
            P("Throughput", "100 Gbps"), P("Full TCP Connections per Second", "2 milion"),
            P("Concurrent Sessions", "256 Million"), P("Application Delivery Partitions (ADP)", "1,023"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "24"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "4"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", CGN_MGMT_LOM),
            H("Processor", "Intel Xeon 12-core"), H("Memory (ECC RAM)", "64 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2 x FTA-4"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "32.5 lbs"),
            H("Power Supply (DC option available)", f"Dual 1100W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "360W / 445W"),
            H("Heat in BTU/Hour (typical/max)*1", "1,229 / 1,519"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", "90-Day Hardware and Software"),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00129", "model": "Thunder-5840 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "115 Gbps；1U",
        "basis": "2023 CGN 规格书 5840 CGN 列。没有抄 5840-11 或 5845。",
        "fields": F(
            P("Throughput", "115 Gbps"), P("Full TCP Connections per Second", "3 Million"),
            P("Concurrent Sessions", "256 Million"), P("Application Delivery Partitions (ADP)", "1,023"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "24"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "4"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", CGN_MGMT_LOM),
            H("Processor", "Intel Xeon 18-core"), H("Memory (ECC RAM)", "64 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2x FTA-4"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "32.5 lbs"),
            H("Power Supply (DC option available)", f"Dual 1100W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "375W / 470W"),
            H("Heat in BTU/Hour (typical/max)*1", "1,280 / 1,604"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", "90-Day Hardware and Software"),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00130", "model": "Thunder-5840-11 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "115 Gbps；1U",
        "basis": "2023 CGN 规格书 5840-11 CGN 列。没有抄 5840。",
        "fields": F(
            P("Throughput", "115 Gbps"), P("Full TCP Connections per Second", "3 Million"),
            P("Concurrent Sessions", "256 Million"), P("Application Delivery Partitions (ADP)", "1,023"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "48"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber (QSFP28)", "4"),
            N("Management Ports", CGN_MGMT_LOM),
            H("Processor", "Intel Xeon 18-core"), H("Memory (ECC RAM)", "64 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2x FTA-4"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "34.3 lbs"),
            H("Power Supply (DC option available)", f"Dual 1500W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "550W /760W"),
            H("Heat in BTU/Hour (typical/max)*1", "1,877 / 2,594"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, BSMI, RCM | RoHS"),
            H("Standard Warranty", "90-Day Hardware and Software"),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00131", "model": "Thunder-5845 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "115 Gbps；1U",
        "basis": "2023 CGN SPE 表 5845 CGN 列。没有抄 5840，也没有抄 14045 Dual Modules。",
        "fields": F(
            P("Throughput", "115 Gbps"), P("Full TCP Connections per Second", "3 Million"),
            P("Concurrent Sessions", "256 Million"),
            P("Selective Dynamic Filter Rate [PPS]^", "166 Million"),
            P("Selective Dynamic Filter Hardware Entries (IPv4/IPv6)", "256K / 128K"),
            P("Application Delivery Partitions", "1,023"),
            N("1/10 GE Fiber (SFP+)", "48"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber", "4 (QSFP28)"),
            N("Management Ports", CGN_SPE_MGMT),
            H("Processor (Intel Xeon)", "18-core"), H("Memory (ECC RAM)", "64 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2 x FTA-4, SPE"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "34.3 lbs"),
            H("Power Supply (DC option available)", f"Dual 1500W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*", "585W / 921W"),
            H("Heat in BTU/Hour (typical/max)*", "1,997 / 3,143"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN_SPE,
        ),
    },
    {
        "standard_id": "NET-00132", "model": "Thunder-6440 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "150 Gbps；1U",
        "basis": "2023 CGN 规格书 6440 CGN 列。没有抄 7440。",
        "fields": F(
            P("Throughput", "150 Gbps"), P("Full TCP Connections per Second", "3 Million"),
            P("Concurrent Sessions", "256 Million"), P("Application Delivery Partitions (ADP)", "1,023"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "48"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "4"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", CGN_MGMT_LOM),
            H("Processor", "2 x Intel Xeon 10-core"), H("Memory (ECC RAM)", "128 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "3 x FTA-4"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "36 lbs"),
            H("Power Supply (DC option available)", f"Dual 1100W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "480W / 550W"),
            H("Heat in BTU/Hour (typical/max)*1", "1,638 / 1,877"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00133", "model": "Thunder-7440 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "220 Gbps；1U",
        "basis": "2023 CGN 规格书 7440 CGN 列。没有抄 7440-11。",
        "fields": F(
            P("Throughput", "220 Gbps"), P("Full TCP Connections per Second", "5 Million"),
            P("Concurrent Sessions", "256 Million"), P("Application Delivery Partitions (ADP)", "1,023"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "48"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "4"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", CGN_MGMT_LOM),
            H("Processor", "2 x Intel Xeon 18-core"), H("Memory (ECC RAM)", "128 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "3 x FTA-4"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "35.7 lbs"),
            H("Power Supply (DC option available)", f"Dual 1100W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "690W / 820W"),
            H("Heat in BTU/Hour (typical/max)*1", "2,355 / 2,798"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00134", "model": "Thunder-7440-11 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "220 Gbps；1U",
        "basis": "2023 CGN 规格书 7440-11 CGN 列。没有抄 7440。",
        "fields": F(
            P("Throughput", "220 Gbps"), P("Full TCP Connections per Second", "5 Million"),
            P("Concurrent Sessions", "256 Million"), P("Application Delivery Partitions (ADP)", "1,023"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "48"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber (QSFP28)", "4"),
            N("Management Ports", CGN_MGMT_LOM),
            H("Processor", "2 x Intel Xeon 18-core"), H("Memory (ECC RAM)", "128 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "3 x FTA-4"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "35.7 lbs"),
            H("Power Supply (DC option available)", f"Dual 1500W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "784W / 950W"),
            H("Heat in BTU/Hour (typical/max)*1", "2,676 / 3,242"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, BSMI, RCM | RoHS, FIPS 140-2^|*3"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00135", "model": "Thunder-7445 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "220 Gbps；1U",
        "basis": "2023 CGN SPE 表 7445 CGN 列。没有抄 7440。",
        "fields": F(
            P("Throughput", "220 Gbps"), P("Full TCP Connections per Second", "5 Million"),
            P("Concurrent Sessions", "256 Million"),
            P("Selective Dynamic Filter Rate [PPS]^", "332 Million"),
            P("Selective Dynamic Filter Hardware Entries (IPv4/IPv6)", "256K / 128K"),
            P("Application Delivery Partitions", "1,023"),
            N("1/10 GE Fiber (SFP+)", "48"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber", "4 (QSFP28)"),
            N("Management Ports", CGN_SPE_MGMT),
            H("Processor (Intel Xeon)", "2 x 18-core"), H("Memory (ECC RAM)", "128 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "3 x FTA-4, SPE"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "35.7 lbs"),
            H("Power Supply (DC option available)", f"Dual 1500W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*", "784W / 1,078W"),
            H("Heat in BTU/Hour (typical/max)*", "2,676 / 3,679"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN_SPE,
        ),
    },
    {
        "standard_id": "NET-00136", "model": "Thunder-7650 CGN", "pdf": "cgn", "rack": 1.5,
        "summary": "370 Gbps；1.5U",
        "basis": "2023 CGN 规格书 7650 CGN 列。高度是 1.5U。没有抄 7655S。",
        "fields": F(
            P("Throughput", "370 Gbps"), P("Full TCP Connections per Second", "8 Million"),
            P("Concurrent Sessions", "384 Million*5"), P("Application Delivery Partitions (ADP)", "1,023"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "0"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber (QSFP28)", "16"),
            N("Management Ports", CGN_MGMT_LOM),
            H("Processor", "2 x Intel Xeon 24-core"), H("Memory (ECC RAM)", "192 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2 x FTA-5"),
            H("Dimensions (inches)", "2.625 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1.5U"), H("Unit Weight", "41.5 lbs"),
            H("Power Supply (DC option available)", f"Dual 1500W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "864W / 1,091W"),
            H("Heat in BTU/Hour (typical/max)*1", "2,949 / 3,722"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00137", "model": "Thunder-7655S CGN", "pdf": "cgn", "rack": 1.5,
        "summary": "370 Gbps；1.5U",
        "basis": "2023 CGN SPE 表 7655S CGN 列。没有抄 7650。",
        "fields": F(
            P("Throughput", "370 Gbps"), P("Full TCP Connections per Second", "8 Million"),
            P("Concurrent Sessions", "384 Million*2"),
            P("Selective Dynamic Filter Rate [PPS]^", "500 Million"),
            P("Selective Dynamic Filter Hardware Entries (IPv4/IPv6)", "512K / 256K"),
            P("Application Delivery Partitions", "1,023"),
            N("1/10 GE Fiber (SFP+)", "0"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber", "16 (QSFP28)"),
            N("Management Ports", CGN_SPE_MGMT),
            H("Processor (Intel Xeon)", "2 x 28-core"), H("Memory (ECC RAM)", "384 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2 x FTA-5, SPE"),
            H("Dimensions (inches)", "2.625 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1.5U"), H("Unit Weight", "44.2 lbs"),
            H("Power Supply (DC option available)", f"Dual 1500W RPS; {PLATINUM}"),
            H("Power Consumption (typical/max)*", "1,121W / 1,300W"),
            H("Heat in BTU/Hour (typical/max)*", "3,826 / 4,436"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, BSMI, RCM | RoHS, FIPS 140-2*1"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN_SPE,
        ),
    },
    {
        "standard_id": "NET-00138", "model": "Thunder-940 CGN", "pdf": "cgn", "rack": 1.0,
        "summary": "10 Gbps；1U",
        "basis": "2023 CGN 规格书 940 CGN 列。没有抄 1040 的 20 Gbps，也没有抄 ADC。",
        "fields": F(
            P("Throughput", "10 Gbps"), P("Full TCP Connections per Second", "120K"),
            P("Concurrent Sessions", "16 Million"), P("Application Delivery Partitions (ADP)", "32"),
            N("1 GE Copper", "5"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "4*4"),
            N("25 GE Fiber (SFP28)", "0"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber (QSFP28)", "0"),
            N("Management Ports", CGN_MGMT),
            H("Processor", "Intel Communication Processor"), H("Memory (ECC RAM)", "8 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 17.25 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "14 lbs; 16 lbs (RPS)"),
            H("Power Supply (DC option available)", f"Single 750W*2; {PLATINUM}"),
            H("Power Consumption (typical/max)*1", "60W / 80W"),
            H("Heat in BTU/Hour (typical/max)*1", "205 / 273"),
            H("Cooling Fan (front-to-back airflow)", "Removable Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_CGN,
        ),
    },
    {
        "standard_id": "NET-00139", "model": "Thunder-3030S HVA", "pdf": "hva", "rack": 1.0,
        "summary": "35 Gbps；1U",
        "basis": "A10-DS-15100-EN-06 的 Thunder HVA 表 3030S HVA 列。没有抄 ADC 列，也没有抄 3030S TPS。",
        "fields": F(
            P("Throughput*", "35 Gbps"),
            P("vThunder Virtual Appliances Instances (Included)", "8"),
            N("1 GE Copper", "6"), N("1 GE Fiber (SFP)", "2"), N("1/10 GE Fiber (SFP+)", "4"),
            N("Management Interface", "Yes"), N("Lights Out Management", "Yes"), N("Console Port", "Yes"),
            H("Solid-state Drive (SSD)", "Yes"), H("Processor (Intel Xeon)", "4-core"),
            H("Memory (ECC RAM)", "32 GB"),
            H("64-bit Linear Decoupled Architecture", "Yes"),
            H("Flexible Traffic Acceleration", "Software"), H("Switching/Routing", "Software"),
            H("SSL Security Processor (SR-IOV enabled)", "Single"),
            H("Power Consumption (Typical/Max)", "131W / 139W"),
            H("Heat in BTU/hr (Typical/Max)", "447 / 474"),
            H("Power Supply (DC option available)", "2 x 600W (RPS); 80 Plus “Platinum” efficiency, 100 - 240 VAC, Frequency 50 – 60 Hz"),
            H("Cooling Fan", "Hot Swap Smart Fans"),
            H("Dimensions", "1.75 in (H), 17.5 in (W), 17.45 in (D)"),
            H("Rack Units (Mountable)", "1U"), H("Unit Weight", "20.1 lbs"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A‡, UL‡, CE‡, TUV‡, CB‡, VCCI‡, China CCC‡, BSMI‡, RCM (replace C-Tick)‡, RoHS, GOST-R‡, FAC‡"),
            H("Standard Warranty", WARRANTY),
            note=FN_HVA,
        ),
    },
    {
        "standard_id": "NET-00140", "model": "Thunder-3530S HVA", "pdf": "hva", "rack": 1.0,
        "summary": "100 Gbps；1U",
        "basis": "A10-DS-15100-EN-06 的 Thunder HVA 表 3530S HVA 列。没有抄 3030S HVA。",
        "fields": F(
            P("Throughput*", "100 Gbps"),
            P("vThunder Virtual Appliances Instances (Included)", "40"),
            N("1 GE Copper", "4"), N("1 GE Fiber (SFP)", "2"), N("1/10 GE Fiber (SFP+)", "12"),
            N("Management Interface", "Yes"), N("Lights Out Management", "Yes"), N("Console Port", "Yes"),
            H("Solid-state Drive (SSD)", "Yes"), H("Processor (Intel Xeon)", "Dual 10-core"),
            H("Memory (ECC RAM)", "128 GB"),
            H("64-bit Linear Decoupled Architecture", "Yes"),
            H("Flexible Traffic Acceleration", "Software"), H("Switching/Routing", "Software"),
            H("SSL Security Processor (SR-IOV enabled)", "Quad"),
            H("Power Consumption (Typical/Max)", "380W / 476W"),
            H("Heat in BTU/hr (Typical/Max)", "1,297 / 1,624"),
            H("Power Supply (DC option available)", "2 x 750W (RPS); 80 Plus “Gold” efficiency, 100 - 240 VAC, Frequency 50 – 60 Hz"),
            H("Cooling Fan", "Hot Swap Smart Fans"),
            H("Dimensions", "1.75 in (H), 17.25 in (W), 22.8 in (D)"),
            H("Rack Units (Mountable)", "1U"), H("Unit Weight", "29.6 lbs"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A‡, UL‡, CE‡, TUV‡, CB‡, VCCI‡, China CCC‡, BSMI‡, RCM (replace C-Tick)‡, RoHS, GOST-R‡, FAC‡"),
            H("Standard Warranty", WARRANTY),
            note=FN_HVA,
        ),
    },
    {
        "standard_id": "NET-00147", "model": "Thunder-1040 TPS", "pdf": "tps23", "rack": 1.0,
        "summary": "5 Gbps；1U",
        "basis": "2023 TPS 规格书 1040 TPS 列。没有写入旁边的 Hardware Bypass 列，也没有抄 CGN 1040 的 20 Gbps。",
        "fields": F(
            P("Throughput (software scrubbing)*1", "5 Gbps"), P("Hardware Blocking", "N/A"),
            P("Packets Rate (pps)*1", "2.2 Million"),
            P("Software-based - SYN Authentication (pps)", "2.2 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "N/A"),
            P("Maximum Concurrent Sessions (asymmetric deployment)", "8 Million"),
            P("Average Latency", "10 µs"), P("Minimum Rate Enforcement Interval", "100 ms"),
            P("Flows Per Second (fps)", "N/A"),
            N("1 GE Copper", "5"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "4*3"),
            N("1/10 GE Fiber (Fixed)", "0"), N("100 GE Fiber", "0"),
            N("Management Ports", CGN_MGMT),
            H("Processor", "Intel Communications Processor"), H("Memory (ECC RAM)", "16 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 17.25 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "14 lbs | 16 lbs (RPS)"),
            H("Power Supply (DC option available)", f"Single 750W*4; {PLATINUM_TPS}"),
            H("Power Consumption (typical/max)*2", "80W / 110W"),
            H("Heat in BTU/Hour (typical/max)*2", "273 / 376"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, CB, VCCI, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_TPS23,
        ),
    },
    {
        "standard_id": "NET-00148", "model": "Thunder-14045（Dual-Module） TPS", "pdf": "tps23", "rack": 3.0,
        "summary": "300 Gbps；3U",
        "basis": "2023 TPS 规格书 14045 TPS Dual-Module 列。没有抄 Single-Module。",
        "fields": F(
            P("Throughput (software scrubbing)*1", "300 Gbps"), P("Hardware Blocking", "500 Gbps"),
            P("Packets Rate (pps)*1", "100 Million"),
            P("Software-based - SYN Authentication (pps)", "100 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "440 Million"),
            P("Maximum Concurrent Sessions (asymmetric deployment)", "256 Million"),
            P("Average Latency", "60 µs"), P("Minimum Rate Enforcement Interval", "100 ms"),
            P("Flows Per Second (fps)", "N/A"), P("DNS Queries Per Second (qps)", "N/A"),
            N("1/10 GE Fiber (SFP+)", "0"), N("40 GE Fiber (QSFP+)", "4"),
            N("100 GE Fiber", "4 (CFP2 or QSFP28)"),
            N("Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port+"),
            H("Processor", "4 x Intel Xeon 18-core"), H("Memory (ECC RAM)", "512 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "8 x FTA-3, SPE"),
            H("Dimensions (inches)", "5.3 (H) x 16.9 (W) x 30 (D)"),
            H("Rack Units (mountable)", "3U"), H("Unit Weight", "102 lbs"),
            H("Power Supply (DC option available)", f"2+2 1100W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (typical/max)*2", "1,700W / 2,000W"),
            H("Heat in BTU/Hour (typical/max)*2", "5,801 / 6,825"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, CB, VCCI, CQC, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_TPS23,
        ),
    },
    {
        "standard_id": "NET-00149", "model": "Thunder-14045（Single-Module） TPS", "pdf": "tps23", "rack": 3.0,
        "summary": "150 Gbps；3U",
        "basis": "2023 TPS 规格书 14045 TPS Single-Module 列。没有抄 Dual-Module。",
        "fields": F(
            P("Throughput (software scrubbing)*1", "150 Gbps"), P("Hardware Blocking", "500 Gbps"),
            P("Packets Rate (pps)*1", "50 Million"),
            P("Software-based - SYN Authentication (pps)", "50 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "220 Million"),
            P("Maximum Concurrent Sessions (asymmetric deployment)", "128 Million"),
            P("Average Latency", "60 µs"), P("Minimum Rate Enforcement Interval", "100 ms"),
            P("Flows Per Second (fps)", "N/A"), P("DNS Queries Per Second (qps)", "35 Million"),
            N("1/10 GE Fiber (SFP+)", "0"), N("40 GE Fiber (QSFP+)", "4"),
            N("100 GE Fiber", "4 (CFP2 or QSFP28)"),
            N("Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port+"),
            H("Processor", "2 x Intel Xeon 18-core"), H("Memory (ECC RAM)", "256 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "4 x FTA-3, SPE"),
            H("Dimensions (inches)", "5.3 (H) x 16.9 (W) x 30 (D)"),
            H("Rack Units (mountable)", "3U"), H("Unit Weight", "80 lb"),
            H("Power Supply (DC option available)", f"2+2 1100W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (typical/max)*2", "1,000W / 1,200W"),
            H("Heat in BTU/Hour (typical/max)*2", "3,412 / 4,095"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, CB, VCCI, CQC, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_TPS23,
        ),
    },
    {
        "standard_id": "NET-00150", "model": "Thunder-3030S TPS", "pdf": "tps17", "rack": 1.0,
        "summary": "10 Gbps；1U",
        "basis": "2017 TPS 规格书 3030S TPS 列。2023 规格书没有这一列。没有抄 3040 或 HVA。",
        "fields": F(
            P("Throughput*1", "10 Gbps"),
            P("Packets Per Second (Legitimate traffic)*1", "5 Million"),
            P("Software-based - SYN Authentication (pps)", "5 Million"),
            P("Hardware-based - SYN Cookie (pps)", "N/A"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "N/A"),
            P("Maximum Monitored Sessions (Asymmetric deployment)", "16 Million"),
            P("Minimum Rate Enforcement Interval", "100 ms"),
            N("1 GE Copper", "6"), N("1 GE Fiber (SFP)", "2"), N("1/10 GE Fiber (SFP+)", "4"),
            N("40 GE Fiber (QSFP+)", "0"),
            N("Management Ports", "1 x Ethernet Management Port, 1 x RJ-45 Console Port"),
            H("Processor", "Intel Xeon 4-core"), H("Memory (ECC RAM)", "16 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("SSL Security Processor (‘S’ Models)", "Yes"),
            H("Dimensions (Inches)", "1.75 (H) x 17.5 (W) x 17.45 (D)"),
            H("Rack Units (Mountable)", "1U"), H("Unit Weight", "20.1 lbs"),
            H("Power Supply (DC option available)", f"Dual 600W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (Typical/Max)*2", "131W / 139W"),
            H("Heat in BTU/Hour (Typical/Max)*2", "447 / 474"),
            H("Cooling Fan", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, BSMI, RCM, MSIP, EAC, FAC | RoHS"),
            H("Standard Warranty", WARRANTY_DAY),
            note=FN_TPS17,
        ),
    },
    {
        "standard_id": "NET-00151", "model": "Thunder-3040 TPS", "pdf": "tps23", "rack": 1.0,
        "summary": "10 Gbps；1U",
        "basis": "2023 TPS 规格书 3040 TPS 列。没有抄 1040，也没有抄 Hardware Bypass。",
        "fields": F(
            P("Throughput (software scrubbing)*1", "10 Gbps"), P("Hardware Blocking", "N/A"),
            P("Packets Rate (pps)*1", "4 Million"),
            P("Software-based - SYN Authentication (pps)", "4 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "N/A"),
            P("Maximum Concurrent Sessions (asymmetric deployment)", "8 Million"),
            P("Average Latency", "10 µs"), P("Minimum Rate Enforcement Interval", "100 ms"),
            P("Flows Per Second (fps)", "1 Million"),
            N("1 GE Copper", "6"), N("1 GE Fiber (SFP)", "2"), N("1/10 GE Fiber (SFP+)", "4"),
            N("1/10 GE Fiber (Fixed)", "0"), N("100 GE Fiber", "0"),
            N("Management Ports", CGN_MGMT),
            H("Processor", "Intel Xeon 4-core"), H("Memory (ECC RAM)", "16 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 17.45 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "20.6 lbs"),
            H("Power Supply (DC option available)", f"Dual 600W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (typical/max)*2", "180W / 240W"),
            H("Heat in BTU/Hour (typical/max)*2", "615 / 819"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_TPS23,
        ),
    },
    {
        "standard_id": "NET-00152", "model": "Thunder-4435 TPS", "pdf": "tps17", "rack": 1.0,
        "summary": "38 Gbps；1U",
        "basis": "2017 TPS 规格书 4435 TPS 列。没有抄 4435 ADC 的低时延，也没有抄 4435 SPE。",
        "fields": F(
            P("Throughput*1", "38 Gbps"),
            P("Packets Per Second (Legitimate traffic)*1", "22 Million"),
            P("Software-based - SYN Authentication (pps)", "22 Million"),
            P("Hardware-based - SYN Cookie (pps)", "55 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "55 Million"),
            P("Maximum Monitored Sessions (Asymmetric deployment)", "32 Million"),
            P("Minimum Rate Enforcement Interval", "100 ms"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "16"),
            N("40 GE Fiber (QSFP+)", "0"),
            N("Management Ports", "1 x Ethernet Management Port, 1 x RJ-45 Console Port"),
            H("Processor", "Intel Xeon 10-core"), H("Memory (ECC RAM)", "64 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "FTA-3, SPE"),
            H("SSL Security Processor (‘S’ Models)", "N/A"),
            H("Dimensions (Inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (Mountable)", "1U"), H("Unit Weight", "34.5 lbs"),
            H("Power Supply (DC option available)", f"Dual 1,100W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (Typical/Max)*2", "350W / 420W"),
            H("Heat in BTU/Hour (Typical/Max)*2", "1,195 / 1,433"),
            H("Cooling Fan", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, MSIP, BSMI, RCM, EAC, NEBS | CC EAL2+, RoHS"),
            H("Standard Warranty", WARRANTY_DAY),
            note=FN_TPS17,
        ),
    },
    {
        "standard_id": "NET-00154", "model": "Thunder-5845 TPS", "pdf": "tps23", "rack": 1.0,
        "summary": "100 Gbps；1U",
        "basis": "2023 TPS 规格书 5845 TPS 列。没有抄旁边的 5845-40G TPS（40 Gbps）。",
        "fields": F(
            P("Throughput (software scrubbing)*1", "100 Gbps"), P("Hardware Blocking", "250 Gbps"),
            P("Packets Rate (pps)*1", "25 Million"),
            P("Software-based - SYN Authentication (pps)", "25 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "125 Million"),
            P("Maximum Concurrent Sessions (asymmetric deployment)", "48 Million"),
            P("Average Latency", "50 µs"), P("Minimum Rate Enforcement Interval", "100 ms"),
            P("Flows Per Second (fps)", "3 Million"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"), N("1/10 GE Fiber (SFP+)", "48"),
            N("1/10 GE Fiber (Fixed)", "0"), N("100 GE Fiber", "4 (QSFP28)"),
            N("Management Ports", CGN_MGMT),
            H("Processor", "Intel Xeon 18-core"), H("Memory (ECC RAM)", "64 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2 x FTA-4, SPE"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "34.3 lbs"),
            H("Power Supply (DC option available)", f"Dual 1500W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (typical/max)*2", "585W / 921W"),
            H("Heat in BTU/Hour (typical/max)*2", "1,997 / 3,143"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, CB, VCCI, KCC, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_TPS23,
        ),
    },
    {
        "standard_id": "NET-00155", "model": "Thunder-6435 TPS", "pdf": "tps17", "rack": 1.0,
        "summary": "152 Gbps；1U",
        "basis": "2017 TPS 规格书 6435 TPS 列。没有抄 6635。",
        "fields": F(
            P("Throughput*1", "152 Gbps"),
            P("Packets Per Second (Legitimate traffic)*1", "55 Million"),
            P("Software-based - SYN Authentication (pps)", "55 Million"),
            P("Hardware-based - SYN Cookie (pps)", "220 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "220 Million"),
            P("Maximum Monitored Sessions (Asymmetric deployment)", "64 Million"),
            P("Minimum Rate Enforcement Interval", "100 ms"),
            N("1/10 GE Fiber (SFP+)", "16"), N("40 GE Fiber (QSFP+)", "4"), N("100 GE Fiber", "0"),
            N("Management Ports", "1 x Ethernet Management Port, 1 x RJ-45 Console Port"),
            H("Processor", "2 x Intel Xeon 12-core"), H("Memory (ECC RAM)", "128 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "4 x FTA-3, SPE"),
            H("SSL Security Processor (‘S’ Models)", "Yes"),
            H("Dimensions (Inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (Mountable)", "1U"), H("Unit Weight", "39 lbs"),
            H("Power Supply (DC option available)", f"Dual 1,100W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (Typical/Max)*2", "620W / 710W"),
            H("Heat in BTU/Hour (Typical/Max)*2", "2,116 / 2,423"),
            H("Cooling Fan", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, TUV, CB, VCCI, CCC, BSMI, RCM, EAC, NEBS | CC EAL2+, RoHS"),
            H("Standard Warranty", WARRANTY_DAY),
            note=FN_TPS17,
        ),
    },
    {
        "standard_id": "NET-00156", "model": "Thunder-6635 TPS", "pdf": "tps17", "rack": 3.0,
        "summary": "152 Gbps；3U",
        "basis": "2017 TPS 规格书 6635 TPS 列。高度是 3U。没有抄 6435。",
        "fields": F(
            P("Throughput*1", "152 Gbps"),
            P("Packets Per Second (Legitimate traffic)*1", "55 Million"),
            P("Software-based - SYN Authentication (pps)", "55 Million"),
            P("Hardware-based - SYN Cookie (pps)", "220 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "220 Million"),
            P("Maximum Monitored Sessions (Asymmetric deployment)", "64 Million"),
            P("Minimum Rate Enforcement Interval", "100 ms"),
            N("1/10 GE Fiber (SFP+)", "12"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber", "4 (CXP)"),
            N("Management Ports", "1 x Ethernet Management Port, 1 x RJ-45 Console Port"),
            H("Processor", "2 x Intel Xeon 12-core"), H("Memory (ECC RAM)", "128 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "4 x FTA-3, SPE"),
            H("SSL Security Processor (‘S’ Models)", "Yes"),
            H("Dimensions (Inches)", "5.3 (H) x 16.9 (W) x 28 (D)"),
            H("Rack Units (Mountable)", "3U"), H("Unit Weight", "74.5 lbs"),
            H("Power Supply (DC option available)", f"2+2 1,100W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (Typical/Max)*2", "995W / 1,150W"),
            H("Heat in BTU/Hour (Typical/Max)*2", "3,395 / 3,924"),
            H("Cooling Fan", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, TUV, CB, VCCI, EAC, FAC | RoHS"),
            H("Standard Warranty", WARRANTY_DAY),
            note=FN_TPS17,
        ),
    },
    {
        "standard_id": "NET-00157", "model": "Thunder-7445 TPS", "pdf": "tps23", "rack": 1.0,
        "summary": "220 Gbps；1U",
        "basis": "2023 TPS 规格书 7445 TPS 列。没有抄 7445 CGN。",
        "fields": F(
            P("Throughput (software scrubbing)*1", "220 Gbps"), P("Hardware Blocking", "500 Gbps"),
            P("Packets Rate (pps)*1", "50 Million"),
            P("Software-based - SYN Authentication (pps)", "50 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "250 Million"),
            P("Maximum Concurrent Sessions (asymmetric deployment)", "64 Million"),
            P("Average Latency", "60 µs"), P("Minimum Rate Enforcement Interval", "100 ms"),
            P("Flows Per Second (fps)", "6 Million"), P("DNS Queries Per Second (qps)", "35 Million"),
            N("1/10 GE Fiber (SFP+)", "48"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber", "4 (QSFP28)"),
            N("Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port+"),
            H("Processor", "2 x Intel Xeon 18-core"), H("Memory (ECC RAM)", "128 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "3 x FTA-4, SPE"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "35.7 lbs"),
            H("Power Supply (DC option available)", f"Dual 1500W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (typical/max)*2", "784W / 1,078W"),
            H("Heat in BTU/Hour (typical/max)*2", "2,676 / 3,679"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, CB, VCCI, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_TPS23,
        ),
    },
    {
        "standard_id": "NET-00158", "model": "Thunder-7655S TPS", "pdf": "tps23", "rack": 1.5,
        "summary": "380 Gbps；1.5U",
        "basis": "2023 TPS 规格书 7655S TPS 列。没有抄 7655S CGN。",
        "fields": F(
            P("Throughput (software scrubbing)*1", "380 Gbps"), P("Hardware Blocking", "1.2 Tbps"),
            P("Packets Rate (pps)*1", "110 Million"),
            P("Software-based - SYN Authentication (pps)", "110 Million"),
            P("Hardware-based - Anomaly Flood Blocking (pps)", "500 Million"),
            P("Maximum Concurrent Sessions (asymmetric deployment)", "256 Million"),
            P("Average Latency", "60 µs"), P("Minimum Rate Enforcement Interval", "100 ms"),
            P("Flows Per Second (fps)", "N/A"), P("DNS Queries Per Second (qps)", "N/A"),
            N("1/10 GE Fiber (SFP+)", "0"), N("40 GE Fiber (QSFP+)", "0"), N("100 GE Fiber", "16 (QSFP28)"),
            N("Management Ports", "Ethernet Mgmt Port, RJ-45 Console Port+"),
            H("Processor", "2 x Intel Xeon 28-core"), H("Memory (ECC RAM)", "384 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2 x FTA-5, SPE"),
            H("Dimensions (inches)", "2.625 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1.5U"), H("Unit Weight", "44.2 lbs"),
            H("Power Supply (DC option available)", f"Dual 1500W RPS; {PLATINUM_TPS}"),
            H("Power Consumption (typical/max)*2", "1,121W / 1,300W"),
            H("Heat in BTU/Hour (typical/max)*2", "3,826 / 4,436"),
            H("Cooling Fan (front-to-back airflow)", "Hot Swap Smart Fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, CB, VCCI, BSMI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_TPS23,
        ),
    },
]

UNWRITTEN = [
    {
        "standard_id": "NET-00107", "model": "Thunder-5430 ADC", "disposition": "仍未找到",
        "url": "https://www.a10networks.com/support/end-of-sales/",
        "basis": "2018 ADC 规格书只有 5430-11，没有 5430 自己的列。A10-DS-15100-EN-06 列出的是 Thunder 5430S ADC 和 Thunder 5430(S)-11，不是 Thunder-5430 ADC。停产页只写 Thunder 5430(S) 最后下单日 2015-08-06，没有规格。不抄 NET-14203。",
        "why": "没有 Thunder-5430 ADC 自己的规格列",
    },
    {
        "standard_id": "NET-00122", "model": "Thunder-14045 CGN", "disposition": "待核",
        "url": PDFS["cgn"]["url"],
        "basis": "2023 CGN SPE 表只有 Thunder 14045 CGN Dual Modules 一列。库内型号是 Thunder-14045 CGN，没有 Dual。不能确认是不是这一列，不写。",
        "why": "规格书列名是 Dual Modules，库内型号没有 Dual",
    },
    {
        "standard_id": "NET-00126", "model": "Thunder-4435 CGN", "disposition": "仍未找到",
        "url": PDFS["cgn"]["url"],
        "basis": "2023 CGN 规格书 A10-DS-15102-EN-28 和 2024 年 A10-DS-15102-EN-30 都没有 4435 CGN 列。不抄 4435 ADC、SPE 或 TPS。",
        "why": "CGN 规格书没有 4435 CGN 列",
    },
    {
        "standard_id": "NET-00145", "model": "TH1030-010-SSL-2PS", "disposition": "仍未找到",
        "url": PDFS["tps23"]["url"],
        "basis": "2017、2019、2023 TPS 规格书正文都没有订货号 TH1030-010-SSL-2PS。不把它并入别的 Thunder 型号。",
        "why": "规格书没有这个订货号",
    },
    {
        "standard_id": "NET-00146", "model": "TH1040-010-2PS-TPS", "disposition": "仍未找到",
        "url": PDFS["tps23"]["url"],
        "basis": "2017、2019、2023 TPS 规格书正文都没有订货号 TH1040-010-2PS-TPS。2023 表另有 1040 Hardware Bypass 列，不是这个订货号，没有并入 Thunder-1040 TPS。",
        "why": "规格书没有这个订货号",
    },
    {
        "standard_id": "NET-00166", "model": "ZE300", "disposition": "仍未找到",
        "url": "",
        "basis": "没有找到 Bydigital ZE300 的官网或经销商规格页。",
        "why": "没有找到该型号的规格页",
    },
    {
        "standard_id": "NET-00171", "model": "SG4126E", "disposition": "仍未找到",
        "url": "https://www.c-fol.net/news/content/2/200305/20030519091706.html",
        "basis": "光纤在线 2003-05-19 新闻点名 DGC-SG4126E，参数写的是同时推出的 DGC-SG6126E，没有 SG4126E 自己的规格。",
        "why": "新闻点名但没有该型号规格",
    },
    {
        "standard_id": "NET-00172", "model": "SG4526F", "disposition": "仍未找到",
        "url": "https://www.c-fol.net/news/content/2/200305/20030519091706.html",
        "basis": "同一则新闻点名 DGC-SG4526F，没有写出该型号的端口或规格。",
        "why": "新闻点名但没有该型号规格",
    },
    {
        "standard_id": "NET-00173", "model": "SFP-GE-SX-MM850-A", "disposition": "仍未找到",
        "url": "",
        "basis": "没有找到写明 EB-LINK SFP-GE-SX-MM850-A 的规格页。",
        "why": "没有找到该型号的规格页",
    },
]

ECOM = [
    ("NET-00176", "EN-2624SM"), ("NET-00177", "EN-S2005"), ("NET-00178", "EN-S2016"),
    ("NET-00180", "EN-S2208"), ("NET-00181", "EN-S2308M"), ("NET-00182", "EN-S2316R"),
    ("NET-00183", "EN-S2616"), ("NET-00184", "EN-S2624C"), ("NET-00185", "EN-S2926"),
    ("NET-00187", "EN-S3408W"), ("NET-00188", "EN-S3616W"), ("NET-00189", "EN-S3624W"),
]
ECOM_BASIS = (
    "ecom.net.cn 产品列表不是这些 EN 型号。foreign-trade 页是 EN-3624SVW / EN-3616SVW，不是 EN-S3624W / EN-S3616W。"
    "myprice 厂商页返回 403。没有写明该型号的规格。"
)
for sid, model in ECOM:
    UNWRITTEN.append({
        "standard_id": sid, "model": model, "disposition": "仍未找到",
        "url": "http://ecom.net.cn/Product/Network-Switch/",
        "basis": ECOM_BASIS, "why": "官网列表和相近卖场页都不是这个型号",
    })


def dump_database() -> None:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        [
            "pg_dump", "-Fc", "-h", engine.url.host or "localhost", "-p", str(engine.url.port or 5432),
            "-U", engine.url.username or "device_inventory_user",
            "-d", engine.url.database or "device_inventory_ai_quote_test", "-f", str(dest),
        ],
        check=True, env=env,
    )
    print("backup", dest)


def install_pdfs() -> None:
    for key, spec in PDFS.items():
        blob = spec["src"].read_bytes()
        if blob[:5] != b"%PDF-" or len(blob) != spec["size"]:
            raise SystemExit(f"{key} PDF 不对: {len(blob)}")
        for dest in (ROOT / "data" / "device_specs" / "pdfs" / spec["rel"], OTHER_ROOT / spec["rel"]):
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(spec["src"], dest)
        if spec["src"].read_bytes()[:5] != b"%PDF-":
            raise SystemExit(f"{key} 原件被破坏")


def write_product(db: Session, device: NetworkDevice, item: dict) -> int:
    if device.spec_product_id:
        raise RuntimeError(f"{device.standard_id} 已有规格")
    pdf = PDFS[item["pdf"]]
    spec = DeviceSpecProduct(
        batch="网络规格补采20261215-b3",
        manufacturer=device.manufacturer,
        series=device.series,
        model=device.model,
        device_category="网络",
        collection_result="已提取",
        field_count=len(item["fields"]),
        site="A10 Networks",
        page_url=pdf["url"],
        collect_date="2026-12-15",
        channel_type="官网",
        channel_note=pdf["note"],
        remark=item["basis"],
        pdf_filename=pdf["rel"],
    )
    db.add(spec)
    db.flush()
    for index, (section, name, value) in enumerate(item["fields"]):
        db.add(DeviceSpecField(
            product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index,
        ))
    device.spec_product_id = spec.id
    device.spec_match_method = "官网规格书/型号精确匹配"
    device.source_level = "A"
    device.source_url = pdf["url"]
    device.evidence_file = pdf["rel"]
    device.spec_summary = item["summary"]
    device.rack_units = item["rack"]
    device.switching_cap_gbps = None
    device.downlink_ports = None
    device.uplink_ports = None
    return len(item["fields"])


def value_of(fields: list[tuple[str, str, str]], name: str) -> str:
    return next(value for _, field, value in fields if field == name)


def apply(db: Session) -> None:
    if len(WRITTEN) + len(UNWRITTEN) != 50:
        raise RuntimeError(f"不是 50 条: {len(WRITTEN)}+{len(UNWRITTEN)}")
    ids = [item["standard_id"] for item in WRITTEN + UNWRITTEN]
    if len(ids) != len(set(ids)):
        raise RuntimeError("standard_id 重复")
    frozen_ids = [item["standard_id"] for item in UNWRITTEN] + ["NET-14203", "NET-00095", "NET-00107"]
    frozen = {}
    prices = {}
    for item in WRITTEN:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).one()
        if device.model != item["model"] or device.is_archived or device.spec_product_id:
            raise RuntimeError(f"{item['standard_id']} 不能写: {device.model} archived={device.is_archived} spec={device.spec_product_id}")
        prices[item["standard_id"]] = (device.template_id, device.original_price, device.model)
    for sid in set(frozen_ids):
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()
        frozen[sid] = (device.model, device.template_id, device.original_price, device.spec_product_id, device.alias or "", device.is_archived, device.rack_units)
    dump_database()
    install_pdfs()
    for item in WRITTEN:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).one()
        write_product(db, device, item)
    for item in WRITTEN:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).one()
        template_id, original_price, model = prices[item["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.model != model:
            raise RuntimeError(f"{item['standard_id']} 价格、模板或型号被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{item['standard_id']} 写了结构化端口或交换容量")
    checks = {
        "NET-00121": ("Throughput", "20 Gbps"),
        "NET-00138": ("Throughput", "10 Gbps"),
        "NET-00147": ("Throughput (software scrubbing)*1", "5 Gbps"),
        "NET-00154": ("Throughput (software scrubbing)*1", "100 Gbps"),
        "NET-00148": ("Throughput (software scrubbing)*1", "300 Gbps"),
        "NET-00149": ("Throughput (software scrubbing)*1", "150 Gbps"),
        "NET-00139": ("Throughput*", "35 Gbps"),
        "NET-00140": ("Throughput*", "100 Gbps"),
        "NET-00150": ("Throughput*1", "10 Gbps"),
        "NET-00156": ("Rack Units (Mountable)", "3U"),
    }
    by_id = {item["standard_id"]: item for item in WRITTEN}
    for sid, (name, expect) in checks.items():
        got = value_of(by_id[sid]["fields"], name)
        if got != expect:
            raise RuntimeError(f"{sid} {name}={got}")
    if value_of(by_id["NET-00147"]["fields"], "1 GE Copper") != "5":
        raise RuntimeError("1040 TPS 抄进了 Bypass 口")
    if value_of(by_id["NET-00139"]["fields"], "Memory (ECC RAM)") != "32 GB":
        raise RuntimeError("HVA 内存不对")
    for sid, before in frozen.items():
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()
        now = (device.model, device.template_id, device.original_price, device.spec_product_id, device.alias or "", device.is_archived, device.rack_units)
        if now != before:
            raise RuntimeError(f"{sid} 不应改 {before} -> {now}")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.cell(2, 2).value != "NET-00001" or detail.max_row != 121:
        raise SystemExit(f"明细不是追加前的 121 行: {detail.max_row} {detail.cell(2, 2).value}")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    rows = sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1]))
    params = wb["参数明细"]
    pending = wb["待核"]
    for item in rows:
        if item["standard_id"] in existing:
            raise SystemExit(f"明细里已经有 {item['standard_id']}")
        written = "fields" in item
        pdf = PDFS[item["pdf"]] if written else None
        excel_row = detail.max_row + 1
        values = [
            "网络", item["standard_id"], "A10/A10" if item["standard_id"] < "NET-00166" else None,
            item["model"], item.get("disposition", "完全匹配"), item["model"], "",
            pdf["url"] if pdf else item.get("url") or None,
            pdf["rel"] if pdf else None,
            len(item["fields"]) if written else 0,
            item.get("summary"), item["basis"],
            "高" if written else None,
            "官网" if written else None,
            "A10 Networks" if written else None,
            None if written else item["why"],
        ]
        if not written and not values[2]:
            device_brand = {
                "NET-00166": "Bydigital/Bydigital", "NET-00171": "DGC/DGC", "NET-00172": "DGC/DGC",
                "NET-00173": "EB-LINK/EB-LINK",
            }.get(item["standard_id"], "ECOM/ECOM")
            values[2] = device_brand
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in item["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate([
                    "网络", item["standard_id"], "A10/A10", item["model"], "完全匹配", section, name, value,
                ], 1):
                    _put(params, excel_row, col, cell)
        if item.get("disposition") == "待核":
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", item["standard_id"], "A10/A10", item["model"], item["url"], item["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.cell(2, 2).value != "NET-00001" or detail.max_row != 171:
        raise SystemExit(f"明细行数不对: {detail.max_row}")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    row = summary.max_row + 2
    summary.cell(row, 1, "NET-00107 至 NET-00189 这 50 条：完全匹配 29，三方 0，仍未找到 20，待核 1。CGN/TPS/HVA 用各自规格列。Thunder-5430 ADC 没有自己的列，未抄 5430-11。").font = FONT
    summary.cell(row, 1).alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("wrote", len(WRITTEN), "pending", sum(1 for item in UNWRITTEN if item["disposition"] == "待核"), "missing", sum(1 for item in UNWRITTEN if item["disposition"] == "仍未找到"))


if __name__ == "__main__":
    main()

"""写入 NET-00214 到 NET-00342 里还没有规格页的 50 条。

1600、3600、3900 只用各自的平台手册。带容量或许可证后缀的不抄基础型号。
VIPRION 只写机箱列，不选一种刀片的吞吐。不改 original_price 和 template_id。
待核和仍未找到不改库。不改已经写入的 2026 Thunder CGN。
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
TMP = Path("/tmp/f5spec")
OTHER_ROOT = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
FROZEN = [
    "NET-00122", "NET-00123", "NET-00124", "NET-00125", "NET-00136", "NET-00137",
    "NET-14204", "NET-14205", "NET-14206", "NET-14207", "NET-14208",
]
OPTICS = "F5 Networks only provides support for F5-branded optical modules."
ENV = (
    ("Operational temperature", "32 to 104°F (0 to 40°C)"),
    ("Operational relative humidity", "10 to 90% (40°C)"),
    ("Non-operational temperature", "-40 to 158°F (-40 to 70°C)"),
    ("Non-operational relative humidity", "5 to 95% (40°C) non-condensing"),
)

PDFS = {
    "1600": ("1600.pdf", 1126691, "网络-F5/f5-platform-guide-1600.pdf",
             "https://techdocs.f5.com/content/kb/en-us/products/big-ip_ltm/manuals/product/pg_1600/_jcr_content/pdfAttach/download/file.res/Platform_Guide__1600.pdf",
             "官网 Platform Guide: 1600"),
    "3600": ("3600.pdf", 1125774, "网络-F5/f5-platform-guide-3600.pdf",
             "https://techdocs.f5.com/content/kb/en-us/products/big-ip_ltm/manuals/product/pg_3600/_jcr_content/pdfAttach/download/file.res/Platform_Guide__3600.pdf",
             "官网 Platform Guide: 3600"),
    "3900": ("3900.pdf", 1121359, "网络-F5/f5-platform-guide-3900.pdf",
             "https://techdocs.f5.com/content/kb/en-us/products/big-ip_ltm/manuals/product/pg_3900/_jcr_content/pdfAttach/download/file.res/Platform_Guide__3900.pdf",
             "官网 Platform Guide: 3900"),
    "6900": ("6900.pdf", 974562, "网络-F5/f5-platform-guide-6900.pdf",
             "https://techdocs.f5.com/content/kb/en-us/products/big-ip_ltm/manuals/product/pg_6900_11_0_0/_jcr_content/pdfAttach/download/file.res/Platform_Guide__6900.pdf",
             "官网 Platform Guide: 6900"),
    "8900": ("8900.pdf", 977460, "网络-F5/f5-platform-guide-8900.pdf",
             "https://techdocs.f5.com/content/kb/en-us/products/big-ip_ltm/manuals/product/pg_8900/_jcr_content/pdfAttach/download/file.res/Platform_Guide__8900.pdf",
             "官网 Platform Guide: 8900"),
    "8950": ("8950.pdf", 965248, "网络-F5/f5-platform-guide-8950.pdf",
             "https://techdocs.f5.com/content/kb/en-us/products/big-ip_ltm/manuals/product/pg_8950/_jcr_content/pdfAttach/download/file.res/Platform_Guide__8950.pdf",
             "官网 Platform Guide: 8950"),
    "11050": ("11050.pdf", 1232881, "网络-F5/f5-platform-guide-11050.pdf",
              "https://techdocs.f5.com/content/kb/en-us/products/big-ip_ltm/manuals/product/pg_11050/_jcr_content/pdfAttach/download/file.res/Platform_Guide__11050.pdf",
              "官网 Platform Guide: 11050"),
    "ipsw": ("ipsw.pdf", 325145, "网络-F5/f5-platform-guide-ip-application-switch.pdf",
             "https://techdocs.f5.com/content/kb/en-us/archived_products/big-ip/manuals/product/d5x/_jcr_content/pdfAttach/download/file.res/Platform_Guide__IP_Application_Switch_Platform.pdf",
             "官网 Platform Guide: IP Application Switch"),
    "rseries": ("rseries.pdf", 734623, "网络-F5/f5-rseries-datasheet.pdf",
                "https://cdn.studio.f5.com/files/k6fem79d/production/53945912df3c20c35e332d917fe06be302f639fe.pdf",
                "官网 F5 rSeries Appliance 规格书"),
    "viprion": ("viprion.pdf", 1615517, "网络-F5/f5-viprion-datasheet.pdf",
                "https://cdn.studio.f5.com/files/k6fem79d/production/c91b5aa742e9b779227922068c76d776d7e922e5.pdf",
                "官网 VIPRION 规格书"),
}


def pdf_record(key: str) -> dict:
    name, size, rel, url, note = PDFS[key]
    return {"src": TMP / name, "size": size, "rel": rel, "url": url, "note": note}


def hw_rows(pairs: list[tuple[str, str]], power: list[tuple[str, str]] | None = None) -> list[tuple[str, str, str]]:
    rows = [("硬件", name, value) for name, value in pairs]
    rows.extend(("环境", name, value) for name, value in ENV)
    rows.extend(("电源", name, value) for name, value in (power or []))
    rows.append(("脚注", "光学模块", OPTICS))
    return rows


DIM_1U = "H: 1.75 inches (4.45 cm) x W: 17 inches (43.18 cm) x D: 21 inches (53.34 cm) (per unit) 1U industry standard rack-mount chassis"
WEIGHT_1U = "20 pounds (9.07 kg) with one power supply (per unit); 22 pounds (9.98 kg) with two power supplies (per unit)"
AC_300 = "1-2 x 300 W 90/240 +/- 10% VAC AUTO Switching"
DC_300 = "1-2 x 300 W DC; Operating range: 36 to 72 VDC"
DIM_2U = "H: 3.5 inches (8.89 cm) x W: 17.75 inches (45.09 cm) x D: 20.75 inches (52.71 cm) (per unit) 2U industry standard rack-mount chassis"
WEIGHT_2U = "45.5 pounds (20.64 kg) with two power supplies, two hard drives, and bezel installed (per unit)"
AC_850 = "2 x 850 W 90 - 125 VAC(+/- 10%) or 200 - 240 VAC(+/- 10%) AUTO Switching; 2 x NEMA 5-15P power cords"
DC_850 = "2 x 850W DC; Operating range: 44 to 72 VDC; Minimum start up voltage: 44 VDC"

F1600 = hw_rows([
    ("Dimensions", DIM_1U), ("Weight", WEIGHT_1U),
    ("Processor", "1 x Intel Core 2 Duo processor"),
    ("Communication interfaces", "4 x 10/100/1000 copper ports; 2 x 1000Base-X SFP fiber ports; 1 x 10/100/1000 Ethernet Management port; 1 x serial console port; 1 x serial failover port; 2 x USB interfaces"),
    ("Hard drive capacity", "160 GB"), ("RAM", "4 GB"),
    ("AC power supply", AC_300), ("DC power supply", DC_300),
], [
    ("Typical power draw (dual AC power supplies; 50% load; temp 25°C)", "110VAC input: 106W; 220VAC input: 163W"),
    ("Typical power draw (dual DC power supplies; 50% load; temp 25°C)", "48VDC input: 125W"),
    ("Maximum power draw (AC power)", "220VAC input: 167W"),
    ("Maximum power draw (DC power)", "48VDC input: 139W"),
    ("Typical heat generated (AC power)", "110VAC input: 362 BTU/hour; 220VAC input: 556 BTU/hour"),
    ("Typical heat generated (DC power)", "48VDC input: 427 BTU/hour"),
    ("Maximum heat generated (AC power)", "Single power supply: 723 BTU/hour; Dual power supplies: 570 BTU/hour"),
    ("Maximum heat generated (DC power)", "Single power supply: 435 BTU/hour; Dual power supplies: 474 BTU/hour"),
])
F3600 = hw_rows([
    ("Dimensions", DIM_1U), ("Weight", WEIGHT_1U),
    ("Processor", "1 x Intel Core 2 Duo processor"),
    ("Communication interfaces", "8 x 10/100/1000 copper ports; 2 x 1000Base-X SFP fiber ports; 1 x 10/100/1000 Ethernet Management port; 1 x serial console port; 1 x serial failover port; 2 x USB interfaces"),
    ("Hard drive capacity", "160 GB"), ("RAM", "4 GB"),
    ("AC power supply", AC_300), ("DC power supply", DC_300),
], [
    ("Typical power draw (dual AC power supplies; 50% load; temp 25°C)", "110VAC input: 114W; 220VAC input: 169W"),
    ("Typical power draw (dual DC power supplies; 50% load; temp 25°C)", "48VDC input: 131W"),
    ("Maximum power draw (AC power)", "220VAC input: 173W"),
    ("Maximum power draw (DC power)", "48VDC input: 146W"),
    ("Typical heat generated (AC power)", "110VAC input: 389 BTU/hour; 220VAC input: 577 BTU/hour"),
    ("Typical heat generated (DC power)", "48VDC input: 447 BTU/hour"),
    ("Maximum heat generated (AC power)", "Single power supply: 743 BTU/hour; Dual power supplies: 590 BTU/hour"),
    ("Maximum heat generated (DC power)", "Single power supply: 476 BTU/hour; Dual power supplies: 498 BTU/hour"),
])
F3900 = hw_rows([
    ("Dimensions", DIM_1U), ("Weight", WEIGHT_1U),
    ("Processor", "1 x Intel Core 2 Quad processor"),
    ("Communication interfaces", "8 x 10/100/1000 copper ports; 4 x 1000Base-X SFP fiber ports; 1 x 10/100/1000 Ethernet Management port; 1 x serial console port; 1 x serial failover port; 2 x USB interfaces"),
    ("Hard drive capacity", "300 GB"), ("RAM", "8 GB"),
    ("AC power supply", AC_300), ("DC power supply", DC_300),
], [
    ("Typical power draw (dual AC power supplies; 50% load; temp 25°C)", "110VAC input: 175W; 220VAC input: 215W"),
    ("Typical power draw (dual DC power supplies; 50% load; temp 25°C)", "48VDC input: 179W"),
    ("Maximum power draw (AC power)", "220VAC input: 240W"),
    ("Maximum power draw (DC power)", "48VDC input: 235W"),
    ("Typical heat generated (AC power)", "110VAC input: 598 BTU/hour; 220VAC input: 734 BTU/hour"),
    ("Typical heat generated (DC power)", "48VDC input: 610 BTU/hour"),
    ("Maximum heat generated (AC power)", "Single power supply: 973 BTU/hour; Dual power supplies: 819 BTU/hour"),
    ("Maximum heat generated (DC power)", "Single power supply: 783 BTU/hour; Dual power supplies: 802 BTU/hour"),
])
F6900 = hw_rows([
    ("Dimensions", DIM_2U), ("Weight", WEIGHT_2U),
    ("Processor", "2 x Dual-Core AMD Opteron processors"),
    ("Network interface", "16 x 10/100/1000 copper ports; 8 x 1000Base-SX SFP fiber ports; 1 x 10/100/1000 Ethernet Management port"),
    ("Hard drive capacity", "2 x 320 GB"), ("RAM", "8 GB"),
    ("AC power supply", AC_850), ("DC power supply", DC_850),
], [
    ("Typical power draw (dual AC power supplies; 50% load; temp 25°C)", "110VAC input: 321 W; 220VAC input: 335 W"),
    ("Typical power draw (dual DC power supplies; 50% load; temp 25°C)", "48VDC input: 291 W"),
    ("Maximum power draw (AC power)", "220VAC input: 440 W"),
    ("Maximum power draw (DC power)", "48VDC input: 338 W"),
    ("Typical heat generated (AC power)", "110VAC input: 1024 BTU/hour; 220VAC input: 1126 BTU/hour"),
    ("Typical heat generated (DC power)", "48VDC input: 993 BTU/hour"),
    ("Maximum heat generated (AC power)", "1502 BTU/hour"),
    ("Maximum heat generated (DC power)", "1154 BTU/hour"),
])
F8900 = hw_rows([
    ("Dimensions", DIM_2U), ("Weight", WEIGHT_2U),
    ("Processor", "2 x Quad-Core AMD Opteron processors"),
    ("Network interface", "16 x 10/100/1000 copper ports; 8 x 1000Base-SX SFP fiber ports; 2 x 10GE SFP+ fiber ports; 1 x 10/100/1000 Ethernet Management port"),
    ("Hard drive capacity", "2 x 320 GB"), ("RAM", "16 GB"),
    ("AC power supply", AC_850), ("DC power supply", DC_850),
], [
    ("Typical power draw (dual AC power supplies; 50% load; temp 25°C)", "110VAC input: 397 W; 220VAC input: 409 W"),
    ("Typical power draw (dual DC power supplies; 50% load; temp 25°C)", "48VDC input: 392 W"),
    ("Maximum power draw (AC power)", "220VAC input: 535 W"),
    ("Maximum power draw (DC power)", "48VDC input: 436 W"),
    ("Typical heat generated (AC power)", "110VAC input: 1536 BTU/hour; 220VAC input: 1604 BTU/hour"),
    ("Typical heat generated (DC power)", "48VDC input: 1337 BTU/hour"),
    ("Maximum heat generated (AC power)", "1826 BTU/hour"),
    ("Maximum heat generated (DC power)", "1487 BTU/hour"),
])
F8950 = hw_rows([
    ("Dimensions", DIM_2U), ("Weight", WEIGHT_2U),
    ("Processor", "2 x Quad-Core AMD Opteron processors"),
    ("Network interface", "16 x 10/100/1000 copper ports; 8 x 1000Base-X SFP fiber ports; 2 x 10GE SFP+ fiber ports; 1 x 10/100/1000 Ethernet Management port"),
    ("Hard drive capacity", "2 x 320 GB"), ("RAM", "16 GB"),
    ("AC power supply", AC_850), ("DC power supply", DC_850),
], [
    ("Typical power draw (dual AC power supplies; 50% load; temp 25°C)", "110VAC input: 419 W; 220VAC input: 409 W"),
    ("Typical power draw (dual DC power supplies; 50% load; temp 25°C)", "48VDC input: 376 W"),
    ("Maximum power draw (AC power)", "220VAC input: 513 W"),
    ("Maximum power draw (DC power)", "48VDC input: 424 W"),
    ("Typical heat generated (AC power)", "110VAC input: 1431 BTU/hour; 220VAC input: 1509 BTU/hour"),
    ("Typical heat generated (DC power)", "48VDC input: 1284 BTU/hour"),
    ("Maximum heat generated (AC power)", "1751 BTU/hour"),
    ("Maximum heat generated (DC power)", "1448 BTU/hour"),
])
F11050 = [
    ("硬件", "Dimensions", "H: 5.2 inches (13.21 cm) x W: 17.4 inches (44.20 cm) x D: 21.4 inches (54.36 cm) (per unit) 3U industry standard rack-mount chassis"),
    ("硬件", "Weight", "52.0 pounds (23.59 kg) with two power supplies, two hard drives, and bezel installed (per unit)"),
    ("硬件", "Processor", "2 x Six-Core AMD Opteron processors"),
    ("硬件", "Communication interfaces", "10 x 10GE SFP+ fiber ports; 1 x 10/100/1000 Ethernet Management port; Cluster 1-2 ports (future use); SAS Expander port (future use)"),
    ("硬件", "Hard drive capacity", "2 x 600 GB (supports up to four hard drives; default configuration is two hard drives and two blanks)"),
    ("硬件", "RAM", "32 GB"),
    ("硬件", "AC power supply", AC_850),
    ("硬件", "DC power supply", DC_850),
    ("环境", "Operational temperature", "32° to 104°F (0° to 40°C)"),
    ("环境", "Operational temperature (NEBS-certified system)", "23° to 131°F (-5° to 55°C)"),
    ("环境", "Operational relative humidity", "5 to 85% at 104°F (40°C)"),
    ("电源", "Typical power draw (dual AC power supplies; 50% load; temp 25°C)", "110VAC input: 440 W; 220VAC input: 466 W"),
    ("电源", "Typical power draw (dual DC power supplies; 50% load; temp 25°C)", "48VDC input: 425 W"),
    ("电源", "Maximum power draw (AC power)", "220VAC input: 536 W"),
    ("电源", "Maximum power draw (DC power)", "48VDC input: 488 W"),
    ("电源", "Typical heat generated (AC power)", "110VAC input: 1501 BTU/hour; 220VAC input: 1590 BTU/hour"),
    ("电源", "Typical heat generated (DC power)", "48VDC input: 1450 BTU/hour"),
    ("电源", "Maximum heat generated (AC power)", "1829 BTU/hour"),
    ("电源", "Maximum heat generated (DC power)", "1665 BTU/hour"),
    ("脚注", "光学模块", OPTICS),
]


def ipsw(processor: str, network: str, ram: str, asic: str | None = None) -> list[tuple[str, str, str]]:
    rows = [
        ("硬件", "Dimensions", '3.5"H x 19"W x 21.7"D (per unit) 2U industry standard rack-mount chassis'),
        ("硬件", "Weight", "26 lbs. (per unit)"),
        ("硬件", "Processor", processor),
    ]
    if asic:
        rows.append(("硬件", "ASIC", asic))
    rows.extend([
        ("硬件", "Network Interface", network),
        ("硬件", "Hard Drive Capacity", "512 MB flash"),
        ("硬件", "RAM", ram),
    ])
    return rows


NOTE_RS = "Performance-related numbers are based on local traffic management services only and are subject to change. Only optics provided by F5 are supported."
SAFE_R10 = "ANSI/UL 60950-1-2014; CSA 60950-1-07, including A1:2011+A2:2014; IEC 60950-1:2005, A1:2009+A2:2013; EN 60950-1:2006+A11:2009+A1:2010+A12:2011+A2:2013; IEC 62368-1:2014 (Second Edition); EN 62368-1:2014+A11:2017; CSA C22.2 No. 62368-1-14, UL 62368-1, 2nd edition"
CERT_R10 = "FCC Class A (Part 15), IC Class A; VCCI Class A; EN 55032:2012/AC:2013 Class A; EN 55035:2017; EN 300 386 V1.6.1 (2012); NEBS Level 3 compliant, available as a factory option or field upgrade"


def r_common(traffic: str, ssl: str, compression: str, ddos: str, tenants: str, processor: str,
             memory: str, drive: str, mgmt: str, fiber100: str, fiber25: str, copper: str | None,
             power: str, typical: str, heat: str, dimensions: str, weight: str, cert_model: str) -> list[tuple[str, str, str]]:
    rows = [
        ("性能", "Intelligent Traffic Processing", traffic),
        ("性能", "Hardware Offload SSL/TLS", ssl),
        ("性能", "Compression" if "Software" in compression else "Hardware Compression", compression),
    ]
    if ddos:
        rows.append(("性能", "Hardware DDoS Protection", ddos))
    rows.extend([
        ("硬件", "Software Architecture", "64-bit TMOS; 64-bit F5OS"),
        ("硬件", "Multi-Tenancy", tenants),
        ("硬件", "Processor", processor),
        ("硬件", "Memory", memory),
        ("硬件", "Hard Drive", drive),
        ("接口", "Management Ports", mgmt),
    ])
    if copper:
        rows.append(("接口", "10G/1G Gigabit Copper Ports", copper))
    if fiber100:
        rows.append(("接口", "100/40 Gigabit Fiber Ports", fiber100))
    rows.extend([
        ("接口", "25/10 Gigabit Fiber Ports" if not copper else "25/10/1G Gigabit Fiber Ports", fiber25),
        ("电源", "Power Supply", power),
        ("电源", "Typical Consumption", typical),
        ("电源", "Input Voltage / Typical Heat generated", heat),
        ("硬件", "Dimensions", dimensions),
        ("硬件", "Weight", weight),
        ("环境", "Operating Temperature", "32 to 104°F (0 to 40°C)"),
        ("环境", "Operational Relative Humidity", "5% to 85% (40 C) non-condensing"),
        ("硬件", "Hardware Certification Model", cert_model),
        ("硬件", "Safety Agency Approval", SAFE_R10),
        ("硬件", "Certifications / Susceptibility Standards", CERT_R10),
        ("脚注", "脚注", NOTE_RS),
    ])
    return rows


DIM_R_HI = "H: 1.72 inches (4.37 cm) x W: 17.1 inches (44.20 cm) x D: 30.6 inches (77.72 cm) (per unit) 1U industry standard rack-mount chassis"
DIM_R_LO = "H: 1.74 inches (4.37 cm) x W: 17.1 inches (Standard rack) x D: 16.9 inches (42.9 cm). 1U industry standard rack-mount chassis"
R10600 = r_common(
    "L7 requests per second: 4.5M; L4 connections per second: 1.9M; L4 HTTP requests per second: 36M; Maximum L4 concurrent connections: 145M; Throughput: 190 Gbps/125 Gbps L4/L7",
    "115K TPS (RSA 2k keys); 90K TPS (ECDHE-ECDSA P-256); 90K TPS (ECDHE P-256-RSA-2k); 75 Gbps bulk encryption",
    "80 Gbps", "160M SYN Cookies per second", "Up to 24",
    "12 vCPU’s Reserved for F5OS, and 24 vCPU’s Available for Tenancy.",
    "256 GB DDR", "2x 1TB U.2 Enterprise-class SSD (RAID1 Mirrored)",
    "1x 1000BASE-T; 1x USB 3.0; 1x serial console",
    "4 x 100G/40G QSFP28/QSFP+ ports", "16 x 25G/10G SFP28/SFP+ ports", None,
    "2 x 1200 W 100-240 VAC (+/- 10%) AUTO Switching Platinum, Dual DC PSU Optional",
    "680W (dual power supply, 48V DC or 110V AC input)",
    "Dual Power supply; 110 VAC input: 2325 BTU/hour; 230 VAC input: 2290 BTU/hour",
    DIM_R_HI, "36.0 pounds (16.33 kg) with two power supply units (PSUs) (per unit)", "r10000",
)
R5600 = r_common(
    "L7 requests per second: 2.5M; L4 connections per second: 1M; L4 HTTP requests per second: 18M; Maximum L4 concurrent connections: 75M; Throughput: 95 Gbps/60 Gbps L4/L7",
    "60K TPS (2K SSL TPS); 30K TPS (ECDHE-ECDSA P-256 TPS); 30K TPS (ECDHE P-256-RSA-2k TPS); 35 Gbps bulk encryption",
    "35 Gbps", "80M SYN Cookies per second", "Up to 8",
    "6 vCPU’s Reserved for F5OS, and 12 vCPU’s Available for Tenancy.",
    "128 GB DDR", "1x 1TB M.2 SSD",
    "1x 1000BASE-T; 1x USB 3.0; 1x serial console",
    "2 x 100G/40G QSFP+/QSFP28 ports", "8 x 25G/10G SFP28/SFP+ ports", None,
    "1 x 650 W 100-240 VAC (+/- 10%) AUTO Switching Platinum, Dual DC PSU Optional",
    "425W (single power supply, 48V DC or 110V AC input)",
    "Single Power supply; 110 VAC input: 1455 BTU/hour; 230 VAC input: 1420 BTU/hour",
    DIM_R_HI, "36.0 pounds (16.33 kg) with two power supply units (PSUs) (per unit)", "r5000",
)
R2600 = r_common(
    "L7 requests per second: 475K; L4 connections per second: 170K; L4 HTTP requests per second: 850K; Maximum L4 concurrent connections: 19M; Throughput: 20 Gbps/13 Gbps L4/L7",
    "7K TPS (2K SSL TPS); 5K TPS (ECDHE-ECDSA P-256 TPS); 5K TPS (ECDHE P-256-RSA 2k TPS); 8 Gbps bulk encryption",
    "6 Gbps (Software)", "", "1 Tenant",
    "8-Core Intel Atom processor (4 CPUs available for Tenancy)",
    "32 GB DDR", "480GB M.2 SSD",
    "1x 1000BASE-T; 1x USB 3.0; 1x serial console",
    None, "4 x 25G/10G/1G SFP+/SFP28/SFP ports", "4 x 10G/1G RJ45 Ports",
    "1 x 250 W 100-240 VAC (+/- 10%) AUTO Switching Platinum, Dual DC PSU Optional",
    "85W (single power supply, 48V DC or 110V AC input)",
    "Single Power supply; 110 VAC input: 295 BTU/hour; 230 VAC input: 295 BTU/hour",
    DIM_R_LO, "20.0 pounds (9.07 kg) with one power supply units (PSUs) (per unit)", "r2000",
)

CHASSIS_ENV = [
    ("环境", "Operating Temperature", "32° to 104° F (0° to 40° C)"),
    ("环境", "Relative Humidity", "5 to 85% at 104° F (40° C)"),
    ("脚注", "刀片", "Different blade models cannot be mixed within the same chassis. Only optics provided by F5 are supported."),
]
V2200 = [
    ("硬件", "Dimensions", "3.4” (8.6 cm) H x 17.3” (44.0 cm) W x 24.5” (62.2 cm) D; 2U industry standard rack-mount chassis"),
    ("硬件", "Weight", "31.0 lbs. (14.1 kg) (1 blank line card, 0 power supplies, 0 blades, 1 fan tray)"),
    ("电源", "Power Supply", "AC power supply One to two 100-240 VAC (800W) 50/60 Hz auto ranging 10A per input line (max); DC power supply (option)"),
    ("硬件", "Supported blades", "The VIPRION 2200 chassis can support two 2150 or 2250 blades."),
    *CHASSIS_ENV,
]
V2400 = [
    ("硬件", "Dimensions", "6.89” (17.5 cm) H x 17.64” (44.8 cm) W x 21.18” (53.8 cm) D; 4U industry standard rack-mount chassis"),
    ("硬件", "Weight", "42.5 lbs. (19.3 kg) (3 blank line cards, 0 power supplies, 0 blades, 1 fan tray)"),
    ("电源", "Power Supply", "AC power supply One to two 100-127 VAC (1200W)/200-240 VAC (1400W) auto ranging (80+ Gold Efficiency) 17A per input line (max); DC power supply (option) One to two 1400W 44 to 65 VDC 44A per input (max)"),
    ("硬件", "Supported blades", "The VIPRION 2400 chassis can support up to four 2150 or 2250 blades."),
    *CHASSIS_ENV,
]
V4480 = [
    ("硬件", "Dimensions", "12.2” (30.9 cm) H x 17.4” (44.2 cm) W x 21” (53.3 cm) D; 7U industry standard rack-mount chassis"),
    ("硬件", "Weight", "87 lbs. (39.5 kg) (4 power supplies, 1 fan tray, 3 blanks)"),
    ("电源", "Power Supply", "One to four 90 VAC (1200W) to 240 VAC (2000W) auto ranging 20A per input line (max); DC power (option) One to four 1200W -36 to -72 VDC 10 to 40A maximum per supply"),
    ("硬件", "Supported blades", "The VIPRION 4480 chassis supports up to four blades."),
    *CHASSIS_ENV,
]
V4800 = [
    ("硬件", "Dimensions", "27.8” (70.6 cm) H x 17.4” (44.2 cm) W x 21.25” (54.0 cm) D; 16U industry standard rack-mount chassis"),
    ("硬件", "Weight", "126 lbs. (57.2 kg) (2 power supplies, 2 fan trays, 8 blanks)"),
    ("电源", "Power Supply", "One to four 200 VAC to 240 VAC (2600W) auto ranging (80+ Gold Efficiency) (2 power supplies included) 18A per input (max); DC power (option) One to four 2600W -44 to -72 VDC 80A per input maximum per supply"),
    ("硬件", "Supported blades", "The VIPRION 4800 chassis supports up to eight blades."),
    *CHASSIS_ENV,
]


def item(sid: str, model: str, pdf: str, rack: float, fields, basis: str, summary: str,
         disposition: str = "系列级参数", new_model: str | None = None, brand: str = "F5/F5") -> dict:
    return {
        "standard_id": sid, "model": model, "brand": brand, "pdf": pdf, "rack": rack,
        "fields": fields, "basis": basis, "summary": summary, "disposition": disposition,
        "new_model": new_model,
    }


B1600 = "只抄 Platform Guide: 1600 的硬件表，没有用 3600 或 3900 的端口、内存和功耗。"
B3600 = "只抄 Platform Guide: 3600。铜口是 8 个，不是 1600 的 4 个，也不是 3900 的 4 个 SFP。"
B3900 = "只抄 Platform Guide: 3900。处理器是 Core 2 Quad，内存 8 GB，4 个 SFP，没有用 1600 或 3600。"
WRITTEN = [
    item("NET-00250", "BIG-IP 1600", "1600", 1, F1600, B1600, "1U；RAM 4 GB；4 copper", "完全匹配"),
    item("NET-00219", "BIG-GTM-1600", "1600", 1, F1600, B1600 + " GTM 是该平台上的模块名，手册没有另一列硬件。", "1U；RAM 4 GB；4 copper"),
    item("NET-00285", "BIG-LTM-1600", "1600", 1, F1600, B1600 + " LTM 是该平台上的模块名，手册没有另一列硬件。", "1U；RAM 4 GB；4 copper"),
    item("NET-00222", "BIG-GTM-3600", "3600", 1, F3600, B3600, "1U；RAM 4 GB；8 copper"),
    item("NET-00299", "BIG-LTM-3600", "3600", 1, F3600, B3600, "1U；RAM 4 GB；8 copper"),
    item("NET-00262", "BIG-3900", "3900", 1, F3900, B3900, "1U；RAM 8 GB；Core 2 Quad", "完全匹配"),
    item("NET-00223", "BIG-GTM-3900", "3900", 1, F3900, B3900, "1U；RAM 8 GB；Core 2 Quad"),
    item("NET-00277", "BIG-IP-3900", "3900", 1, F3900, B3900 + " 型号里的连字符保留，不改名。", "1U；RAM 8 GB；Core 2 Quad"),
    item("NET-00302", "BIG-LTM-3900", "3900", 1, F3900, B3900, "1U；RAM 8 GB；Core 2 Quad"),
    item("NET-00259", "BIG-IP 6900", "6900", 2, F6900, "只抄 Platform Guide: 6900。高度 2U，内存 8 GB。库里系列写成 iSeries，规格按型号 6900 的手册，没有抄 iSeries。", "2U；RAM 8 GB", "完全匹配"),
    item("NET-00312", "BIG-LTM-6900", "6900", 2, F6900, "只抄 Platform Guide: 6900，没有用 8900 的 10GE 口和 16 GB 内存。", "2U；RAM 8 GB"),
    item("NET-00319", "BIG-LTM-8900", "8900", 2, F8900, "只抄 Platform Guide: 8900。有 2 个 10GE SFP+，内存 16 GB，没有用 6900。", "2U；RAM 16 GB；2x 10GE"),
    item("NET-00321", "BIG-LTM-8950", "8950", 2, F8950, "只抄 Platform Guide: 8950。SFP 是 1000Base-X，不是 8900 的 1000Base-SX。", "2U；RAM 16 GB"),
    item("NET-00218", "BIG-GTM-11050", "11050", 3, F11050, "只抄 Platform Guide: 11050。高度 3U，10 个 10GE，内存 32 GB。", "3U；RAM 32 GB；10x 10GE"),
    item("NET-00280", "BIG-LTM-11050", "11050", 3, F11050, "只抄 Platform Guide: 11050，没有用 8950 或 12400。", "3U；RAM 32 GB；10x 10GE"),
    item("NET-00227", "BIG-1000", "ipsw", 2, ipsw("Single PIII 1 GHz", "8x10/100 with 1 Fiber Gigabit Ethernet interface", "512 MB (expandable to 2 Gigabit Ethernet)"),
         "IP Application Switch 手册的 1000 节。内存原文是 512 MB (expandable to 2 Gigabit Ethernet)，没有改成 2 GB。没有抄 2400 或 5100。", "2U；8x10/100", "完全匹配"),
    item("NET-00261", "BIG-2400", "ipsw", 2, ipsw("Single PIII 1.26 GHz", "16x10/100 with 2 Fiber Gigabit Ethernet interfaces", "1 GB (expandable to 2 GB)", "Packet Velocity ASIC"),
         "IP Application Switch 手册的 2400 节。没有抄 2000 或 5100。", "2U；16x10/100", "完全匹配"),
    item("NET-00256", "BIG-IP 5100", "ipsw", 2, ipsw("Dual PIII 1.26 GHz", "24x10/100 with 4 Fiber Gigabit Ethernet interfaces", "1 GB (expandable to 2 GB)"),
         "IP Application Switch 手册的 5100 节。不是 i5000，也不是 5110 的铜口千兆。库里系列写成 iSeries，模板保持不动。", "2U；24x10/100", "完全匹配"),
    item("NET-00267", "BIG-IP R10600", "rseries", 1, R10600,
         "rSeries 规格书 r10600 列。大小写和少了连写前缀，按官方列名改成 r10600。没有抄 r5900 的 128 GB 和 8 个 25G 口。吞吐 190/125 留在文本里。",
         "1U；190/125 Gbps；256 GB", "写法偏差改名", "r10600"),
    item("NET-00269", "BIG-IP R2600", "rseries", 1, R2600,
         "rSeries 规格书 r2600 列，不是左边的 r2800。改名为 r2600。没有改到名称里带 2600 的其他品牌。",
         "1U；20/13 Gbps；32 GB", "写法偏差改名", "r2600"),
    item("NET-00271", "BIG-IP R5600", "rseries", 1, R5600,
         "rSeries 规格书 r5600 列，不是左边的 r5800。吞吐是 95/60 Gbps，并发 75M。改名为 r5600。",
         "1U；95/60 Gbps；128 GB", "写法偏差改名", "r5600"),
    item("NET-00334", "VIPRION 2200(2 x B2150/B2250)", "viprion", 2, V2200,
         "只抄 VIPRION 2200 机箱列。B2150 和 B2250 性能不同，没有选一个吞吐、内存或端口数。", "2U 机箱；最多两块刀片"),
    item("NET-00335", "VIPRION 2400(4 x B2150/B2250)", "viprion", 4, V2400,
         "只抄 VIPRION 2400 机箱列。最多四块 2150 或 2250，没有写成某一种刀片的吞吐。", "4U 机箱；最多四块刀片"),
    item("NET-00336", "VIPRION 4480(4 x B4300/B4340)", "viprion", 7, V4480,
         "只抄 VIPRION 4480 机箱列。B4300 和 B4340 的连接数、内存不同，没有选一个数。", "7U 机箱；最多四块刀片"),
    item("NET-00337", "VIPRION 4800(8 x B4300/B4340)", "viprion", 16, V4800,
         "只抄 VIPRION 4800 机箱列。最多八块刀片，没有把满配刀片吞吐写成机箱规格。", "16U 机箱；最多八块刀片"),
    item("NET-00339", "VPR-LTM-C2400-AC", "viprion", 4, V2400,
         "F5 产品指南把 F5-VPR-LTM-C2400-AC 写成 VIPRION 2400 机箱。规格只用 2400 机箱列，不带刀片性能。型号不改成 VIPRION 2400，避免和另一行撞名。",
         "4U 机箱；VIPRION 2400"),
]

GUIDE_1600 = PDFS["1600"][3]
PENDING = [
    ("NET-00214", "BIG-EGW-1600-4G-R", GUIDE_1600, "带 4G 容量后缀。1600 平台手册没有 1600-4G-R 列，不抄基础列。经销商页的 1.6 Gbps 和 8 GB 硬盘与平台手册冲突，不采用。"),
    ("NET-00264", "BIG-520-FG", "https://techdocs.f5.com/kb/en-us/archived_products/big-ip/manuals/product/d5x.html", "FG 是许可证后缀。IP Application Switch 手册没有 520，也不把别的平台抄过来。"),
    ("NET-00265", "BIG-520-LB", "https://techdocs.f5.com/kb/en-us/archived_products/big-ip/manuals/product/d5x.html", "LB 是许可证后缀。没有 520-LB 自己的规格列。"),
    ("NET-00286", "BIG-LTM-1600-2G-R", GUIDE_1600, "带 2G 容量后缀。1600 手册的内存是 4 GB，不能抄到 2G 订货型号上。"),
    ("NET-00287", "BIG-LTM-1600-4GB-R", GUIDE_1600, "带 4GB 容量后缀。平台手册只有不带后缀的 1600，按要求不抄基础列。"),
    ("NET-00288", "BIG-LTM-1600ER", GUIDE_1600, "ER 是 Enterprise 许可证包，不是基础 1600 的另一列。不抄基础硬件表。"),
    ("NET-00289", "BIG-LTM-1600-RS", GUIDE_1600, "带 -RS 后缀。平台手册没有这一列，不能确认和基础 1600 是同一订货型号。"),
    ("NET-00292", "BIG-LTM-2400-RS", PDFS["ipsw"][3], "带 -RS 后缀。2400 节是不带后缀的平台，不抄。"),
    ("NET-00300", "BIG-LTM-3600-4G-R", PDFS["3600"][3], "带 4G 容量后缀。3600 手册没有 3600-4G-R 列。"),
    ("NET-00301", "BIG-LTM-3600-RS", PDFS["3600"][3], "带 -RS 后缀。不能确认和基础 3600 是同一订货型号。"),
    ("NET-00303", "BIG-LTM-3900-8G-R", PDFS["3900"][3], "带 8G 容量后缀。3900 手册的 8 GB 是基础列，不抄到带后缀的订货型号。"),
    ("NET-00313", "BIG-LTM-6900-8GB-R", PDFS["6900"][3], "带 8GB 容量后缀。不抄不带后缀的 6900。"),
    ("NET-00320", "BIG-LTM-8900-R", PDFS["8900"][3], "多了 -R。不能确认只是 RoHS 写法还是另一订货型号，不抄 8900 基础列。"),
    ("NET-00338", "BIG-WBA-3600-4G-R", "https://my.f5.com/manage/s/article/K14706", "停产公告列出这个 WebAccelerator SKU，但没有规格列。带 4G 后缀，不抄 3600 基础手册。"),
]
MISSING = [
    ("NET-00215", "BIG-BT-1600", "https://resources.ampheo.com/static/datasheets/f5-networks/f5-upg-ac-i5xxx.pdf", "2019 产品指南里的 Best Bundle 是 F5-BIG-BT-Ixxxx，没有 BIG-BT-1600。不把 1600 平台手册抄过来。"),
    ("NET-00263", "BIG-520", "https://techdocs.f5.com/kb/en-us/archived_products/big-ip/manuals/product/d5x.html", "IP Application Switch 手册列出 1000、2000、2400、5000、5100、5110，没有 520。"),
    ("NET-00266", "BIG-540", "https://techdocs.f5.com/kb/en-us/archived_products/big-ip/manuals/product/d5x.html", "同一本平台手册没有 540。"),
    ("NET-00281", "BIG-LTM-12400", "https://techdocs.f5.com/kb/en-us/products/big-ip_ltm/manuals/product/pg_12400.html", "没有 12400 平台手册，返回的不是 PDF。12250 是另一个型号，不抄。"),
    ("NET-00293", "BIG-LTM-2600", PDFS["rseries"][3], "r2600 是 rSeries 的另一列。BIG-LTM-2600 没有 r 前缀，不抄 r2600，也没有找到不带 r 的 2600 平台手册。"),
    ("NET-00332", "F5-SVC-BIG-STD-L3", "https://resources.ampheo.com/static/datasheets/f5-networks/f5-upg-ac-i5xxx.pdf", "相近的是支持服务 F5-SVC-BIG-STD-L1-3，不是整机。没有硬件规格页，不删除。"),
    ("NET-00333", "F5-SBS-BIG-SWG-2-1YR", "https://resources.ampheo.com/static/datasheets/f5-networks/f5-upg-ac-i5xxx.pdf", "这是 i2600 的一年期 Secure Web Gateway 许可证，不是整机。不抄 i2600 或 r2600 的硬件。"),
    ("NET-00340", "CPE650N", "https://www.btiwireless.com/lte-outdoor-cpe-series-cp680-cp880/", "没有找到 HAO-WIFI CPE650N。BTI CP680 不是这个型号。", "HAO-WIFI/HAO-WIFI"),
    ("NET-00341", "CPE680N", "https://www.btiwireless.com/lte-outdoor-cpe-series-cp680-cp880/", "没有找到 HAO-WIFI CPE680N。BTI CP680 不是 CPE680N。", "HAO-WIFI/HAO-WIFI"),
    ("NET-00342", "CPE8000", "https://www.telrad.com/wp-content/uploads/2017/03/CPE8000-Datasheet-Letter.pdf", "Telrad CPE8000 是另一个厂商。没有找到 HAO-WIFI CPE8000，不抄 Telrad。", "HAO-WIFI/HAO-WIFI"),
]
UNWRITTEN = [
    {"standard_id": sid, "model": model, "brand": "F5/F5", "disposition": "待核", "url": url, "basis": basis, "why": basis}
    for sid, model, url, basis in PENDING
] + [
    {"standard_id": row[0], "model": row[1], "brand": row[4] if len(row) > 4 else "F5/F5",
     "disposition": "仍未找到", "url": row[2], "basis": row[3], "why": row[3]}
    for row in MISSING
]


def dump_database() -> None:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def install_pdfs() -> None:
    for key in PDFS:
        spec = pdf_record(key)
        blob = spec["src"].read_bytes()
        if blob[:5] != b"%PDF-" or len(blob) != spec["size"]:
            raise SystemExit(f"{key} PDF 不对: {len(blob)}")
        for dest in (ROOT / "data" / "device_specs" / "pdfs" / spec["rel"], OTHER_ROOT / spec["rel"]):
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(spec["src"], dest)


def snap(device: NetworkDevice) -> tuple:
    return (device.model, device.template_id, device.original_price, device.spec_product_id,
            device.alias or "", device.is_archived, device.rack_units)


def write_product(db: Session, device: NetworkDevice, item_row: dict) -> None:
    if device.spec_product_id:
        raise RuntimeError(f"{device.standard_id} 已有规格")
    spec_pdf = pdf_record(item_row["pdf"])
    if item_row.get("new_model"):
        old = device.model
        device.model = item_row["new_model"]
        device.alias = f"{device.alias}; {old}" if device.alias else old
    spec = DeviceSpecProduct(
        batch="网络规格补采20261215-b4", manufacturer=device.manufacturer, series=device.series,
        model=device.model, device_category="网络", collection_result="已提取",
        field_count=len(item_row["fields"]), site="F5", page_url=spec_pdf["url"],
        collect_date="2026-12-15", channel_type="官网", channel_note=spec_pdf["note"],
        remark=item_row["basis"], pdf_filename=spec_pdf["rel"],
    )
    db.add(spec)
    db.flush()
    for index, (section, name, value) in enumerate(item_row["fields"]):
        db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
    device.spec_product_id = spec.id
    method = {"完全匹配": "官网规格书/型号精确匹配", "写法偏差改名": "官网规格书/写法偏差改名", "系列级参数": "官网规格书/系列该列"}
    device.spec_match_method = method[item_row["disposition"]]
    device.source_level = "A"
    device.source_url = spec_pdf["url"]
    device.evidence_file = spec_pdf["rel"]
    device.spec_summary = item_row["summary"]
    device.rack_units = item_row["rack"]
    device.switching_cap_gbps = None
    device.downlink_ports = None
    device.uplink_ports = None


def value_of(fields, name: str) -> str:
    return next(value for _, field, value in fields if field == name)


def apply(db: Session) -> None:
    rows = WRITTEN + UNWRITTEN
    if len(rows) != 50 or len({row["standard_id"] for row in rows}) != 50:
        raise RuntimeError(f"不是 50 条独立型号: {len(rows)}")
    prices = {}
    for item_row in WRITTEN:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item_row["standard_id"]).one()
        if device.model != item_row["model"] or device.is_archived or device.spec_product_id:
            raise RuntimeError(f"{item_row['standard_id']} 不能写")
        if item_row.get("new_model") and db.query(NetworkDevice).filter(NetworkDevice.model == item_row["new_model"]).first():
            raise RuntimeError(f"{item_row['new_model']} 已存在")
        prices[item_row["standard_id"]] = (device.template_id, device.original_price)
    frozen = {}
    for sid in FROZEN + [row["standard_id"] for row in UNWRITTEN]:
        frozen[sid] = snap(db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one())
    if value_of(F1600, "Communication interfaces").startswith("4 ") is False:
        raise RuntimeError("1600 端口不对")
    if "8 x 10/100/1000" not in value_of(F3600, "Communication interfaces"):
        raise RuntimeError("3600 抄了 1600 的端口")
    if value_of(F3900, "RAM") != "8 GB" or "Quad" not in value_of(F3900, "Processor"):
        raise RuntimeError("3900 列不对")
    if "20 Gbps/13 Gbps" not in value_of(R2600, "Intelligent Traffic Processing") or "25 Gbps/17 Gbps" in value_of(R2600, "Intelligent Traffic Processing"):
        raise RuntimeError("r2600 抄了 r2800")
    if "95 Gbps/60 Gbps" not in value_of(R5600, "Intelligent Traffic Processing"):
        raise RuntimeError("r5600 列不对")
    if "190 Gbps/125 Gbps" not in value_of(R10600, "Intelligent Traffic Processing") or value_of(R10600, "Memory") != "256 GB DDR":
        raise RuntimeError("r10600 列不对")
    if any("Gbps" in value for _, name, value in V2200 + V2400 + V4480 + V4800):
        raise RuntimeError("VIPRION 机箱列写进了刀片吞吐")
    dump_database()
    install_pdfs()
    for item_row in WRITTEN:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item_row["standard_id"]).one()
        write_product(db, device, item_row)
    for item_row in WRITTEN:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item_row["standard_id"]).one()
        template_id, original_price = prices[item_row["standard_id"]]
        expect_model = item_row.get("new_model") or item_row["model"]
        if device.template_id != template_id or device.original_price != original_price or device.model != expect_model:
            raise RuntimeError(f"{item_row['standard_id']} 价格、模板或型号不对")
        if device.rack_units != item_row["rack"] or device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{item_row['standard_id']} 结构化列不对")
        if not device.spec_product_id:
            raise RuntimeError(item_row["standard_id"])
    for sid, before in frozen.items():
        if snap(db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()) != before:
            raise RuntimeError(f"{sid} 不应改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 181 or detail.cell(2, 2).value != "NET-00001" or detail.cell(171, 2).value != "NET-00189" or detail.cell(181, 2).value != "NET-14208":
        raise SystemExit(f"明细边界不对: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 171, 181) for col in range(1, 17)]
    pending = wb["待核"]
    if pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核首行不是 NET-00122")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    params = wb["参数明细"]
    rows = sorted(WRITTEN + UNWRITTEN, key=lambda item_row: int(item_row["standard_id"].split("-")[1]))
    for item_row in rows:
        if item_row["standard_id"] in existing:
            raise SystemExit(f"明细里已经有 {item_row['standard_id']}")
        written = "fields" in item_row
        spec_pdf = pdf_record(item_row["pdf"]) if written else None
        excel_row = detail.max_row + 1
        values = [
            "网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["disposition"],
            item_row.get("new_model") or item_row["model"], item_row["model"] if item_row.get("new_model") else "",
            spec_pdf["url"] if spec_pdf else item_row.get("url"),
            spec_pdf["rel"] if spec_pdf else None,
            len(item_row["fields"]) if written else 0,
            item_row.get("summary"), item_row["basis"],
            "高" if written else None, "官网" if written else None, "F5" if written else None,
            None if written else item_row["why"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            shown = item_row.get("new_model") or item_row["model"]
            for section, name, value in item_row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], shown, item_row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if item_row["disposition"] == "待核":
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["url"], item_row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 171, 181) for col in range(1, 17)]
    if now != kept or detail.max_row != 231 or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前面的映射行被改动，或追加行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    note = summary.cell(summary.max_row + 2, 1, "NET-00214 至 NET-00342 这 50 条：完全匹配 6，系列级参数 17，写法偏差改名 3，三方 0，仍未找到 10，待核 14。1600/3600/3900 分册抄录。带容量或许可证后缀的未抄基础列。VIPRION 只写机箱。模板和原价未改。")
    note.font = FONT
    note.alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    counts = {}
    for item_row in WRITTEN + UNWRITTEN:
        counts[item_row["disposition"]] = counts.get(item_row["disposition"], 0) + 1
    print(counts)
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()


if __name__ == "__main__":
    main()

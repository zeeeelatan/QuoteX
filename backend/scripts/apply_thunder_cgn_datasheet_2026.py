"""用 pilot/A10-DS-Thunder-CGN.pdf 替换和新增 Thunder CGN 规格。

原件留在 pilot/。许可证分档写在同一行的规格文本里。
不改已有行的 original_price 和 template_id。
不写 Thunder-14045 CGN，也不动 ADC、TPS、HVA。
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
SRC = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/pilot/A10-DS-Thunder-CGN.pdf")
PDF_REL = "网络-A10/a10-ds-thunder-cgn-2026.pdf"
PDF_URL = "https://www.a10networks.com/wp-content/uploads/A10-DS-Thunder-CGN.pdf"
OTHER = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs") / PDF_REL
PDF_SIZE = 3202198
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
OPS = "Temperature 0° - 40° C | Humidity 5% - 95%"
WARRANTY = "90-day hardware and software"
MGMT = "Ethernet mgmt. port, RJ-45 console port"
FN_HW = (
    "*1 With base model. Number varies by hardware options (e.g. SSL cards). "
    "*2 Maximum throughput varies based on the modular license associated with. "
    "*3 FIPS model must be purchased. *4 10 Gbps speed only. "
    "*5 Maximum throughput varies based on the modular license associated with. "
    "^ Certification in process. + To be available in Q1 2027."
)
FN_SPE = (
    "^ Packets per second. Hardware-based selective dynamic filtering feature is available on Thunder CGN SPE family. "
    "* With base model. + Certification in process. *1 FIPS model must be purchased. "
    "*2 Capacity can be increased (doubled) from ACOS 5.2.1-P7/6.0.1 onward. "
    "*3 Maximum throughput varies based on the modular license associated with. "
    "*4 With 100/110V power, both PSUs must be installed and powered on."
)

REPLACE = {"NET-00124", "NET-00123", "NET-00125", "NET-00136", "NET-00137"}
FROZEN = ["NET-00122", "NET-00121", "NET-00147", "NET-00139", "NET-00095", "NET-14203"]


def F(*rows: tuple[str, str, str], note: str) -> list[tuple[str, str, str]]:
    return [*rows, ("脚注", "脚注", note)]


def P(name: str, value: str) -> tuple[str, str, str]:
    return ("性能", name, value)


def N(name: str, value: str) -> tuple[str, str, str]:
    return ("接口", name, value)


def H(name: str, value: str) -> tuple[str, str, str]:
    return ("硬件", name, value)


RECORDS = [
    {
        "standard_id": "NET-14204", "model": "Thunder-1060S CGN", "new": True,
        "template_id": "T-LB-MID", "template_like": "NET-00121", "rack": 1.0,
        "summary": "10/25/35 Gbps；1U",
        "basis": "2026 CGN 规格书 1060S CGN 列。10/25/35 Gbps 是同一型号的 Modular License，写在同一行，没有拆设备，也没有写入结构化吞吐。template_id 用 T-LB-MID，与 Thunder-1040 CGN 相同。原价留空。",
        "fields": F(
            P("Modular License", "10 Gbps / 25 Gbps / 35 Gbps+"),
            P("Throughput", "10 Gbps / 25 Gbps / 35 Gbps"),
            P("Full TCP Connections per Second", "300K / 600K / 600K"),
            P("Concurrent Sessions", "32 Million / 96 Million / 96 Million"),
            N("1 GE Copper", "7"), N("1 GE Fiber (SFP)", "0"),
            N("10/1 GE Fiber (SFP+/SFP)", "4"), N("25/10 GE Fiber (SFP28/SFP+)", "2"),
            N("40 GE Fiber (QSFP+)", "0"), N("100/40 GE Fiber (QSFP28/QSFP+)", "0"),
            N("Management Ports", MGMT),
            H("Processor", "10 Gbps: Intel communications processor 20-core [9-core active]; 25 Gbps: Intel communications processor 20-core; 35 Gbps: Intel communications processor 20-core"),
            H("Memory (ECC RAM)", "10 Gbps: 32 GB [24 GB active]; 25 Gbps: 32 GB; 35 Gbps: 32 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 17 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "12 lbs"),
            H("Power Supply (DC option available)", "Dual 300W RPS; 80 Plus Gold efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*1", "112W / 127W"),
            H("Heat in BTU/Hour (typical/max)*1", "383 / 434"),
            H("Cooling Fan (front-to-back airflow)", "Removable fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, ICES, CE, UKCA, CB, VCCI, BSMI, RCM, MTCTE^, ANATEL | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_HW,
        ),
    },
    {
        "standard_id": "NET-00124", "model": "Thunder-3350-E CGN", "new": False, "rack": 1.0,
        "summary": "30 Gbps；1U",
        "basis": "用 2026 CGN 规格书 3350-E CGN 列替换 2023 规格。Modular License 为 -。没有保留旧字段。",
        "fields": F(
            P("Modular License", "-"), P("Throughput", "30 Gbps"),
            P("Full TCP Connections per Second", "500K"), P("Concurrent Sessions", "64 Million"),
            N("1 GE Copper", "6"), N("1 GE Fiber (SFP)", "2"),
            N("10/1 GE Fiber (SFP+/SFP)", "8+4*4"), N("25/10 GE Fiber (SFP28/SFP+)", "0"),
            N("40 GE Fiber (QSFP+)", "0"), N("100/40 GE Fiber (QSFP28/QSFP+)", "0"),
            N("Management Ports", MGMT),
            H("Processor", "Intel Xeon 8-core"), H("Memory (ECC RAM)", "16 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 18(D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "18 lbs"),
            H("Power Supply (DC option available)", "Dual 750W RPS; 80 Plus Platinum efficiency, 90 - 264 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*1", "151W / 205W"),
            H("Heat in BTU/Hour (typical/max)*1", "516 / 700"),
            H("Cooling Fan (front-to-back airflow)", "Hot swap smart fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, BSMI, RCM, MTCTE^ | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_HW,
        ),
    },
    {
        "standard_id": "NET-00123", "model": "Thunder-3350 CGN", "new": False, "rack": 1.0,
        "summary": "40 Gbps；1U",
        "basis": "用 2026 CGN 规格书 3350 CGN 列替换 2023 规格。没有抄 3350-E 或 3350S。",
        "fields": F(
            P("Modular License", "-"), P("Throughput", "40 Gbps"),
            P("Full TCP Connections per Second", "900K"), P("Concurrent Sessions", "96 Million"),
            N("1 GE Copper", "6"), N("1 GE Fiber (SFP)", "2"),
            N("10/1 GE Fiber (SFP+/SFP)", "4*4"), N("25/10 GE Fiber (SFP28/SFP+)", "4"),
            N("40 GE Fiber (QSFP+)", "4"), N("100/40 GE Fiber (QSFP28/QSFP+)", "0"),
            N("Management Ports", MGMT),
            H("Processor", "Intel Xeon 8-core"), H("Memory (ECC RAM)", "32 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 18(D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "18 lbs"),
            H("Power Supply (DC option available)", "Dual 750W RPS; 80 Plus Platinum efficiency, 90 - 264 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*1", "165W / 238W"),
            H("Heat in BTU/Hour (typical/max)*1", "564 / 831"),
            H("Cooling Fan (front-to-back airflow)", "Hot swap smart fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM, MTCTE^ | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_HW,
        ),
    },
    {
        "standard_id": "NET-00125", "model": "Thunder-3350S CGN", "new": False, "rack": 1.0,
        "summary": "50 Gbps / 50 Gbps；1U",
        "basis": "用 2026 CGN 规格书 3350S CGN 的两档 50 Gbps Modular License 替换 2023 的单列。两档连接数和会话数都保留。第二档处理器按列起点是 Intel Xeon 24-core [11-core active]。没有抄 3360S。",
        "fields": F(
            P("Modular License", "50 Gbps / 50 Gbps"),
            P("Throughput", "50 Gbps / 50 Gbps"),
            P("Full TCP Connections per Second", "1.5 Million / 1.2 Million"),
            P("Concurrent Sessions", "128 Million / 256 Million"),
            N("1 GE Copper", "6"), N("1 GE Fiber (SFP)", "2"),
            N("10/1 GE Fiber (SFP+/SFP)", "8+4*4"), N("25/10 GE Fiber (SFP28/SFP+)", "0"),
            N("40 GE Fiber (QSFP+)", "0"), N("100/40 GE Fiber (QSFP28/QSFP+)", "0"),
            N("Management Ports", MGMT),
            H("Processor", "50 Gbps: Intel Xeon 14-core; 50 Gbps: Intel Xeon 24-core [11-core active]"),
            H("Memory (ECC RAM)", "64 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 18(D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "18 lbs"),
            H("Power Supply (DC option available)", "Dual 750W RPS; 80 Plus Platinum efficiency, 90 - 264 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*1", "175W / 222W"),
            H("Heat in BTU/Hour (typical/max)*1", "598 / 758"),
            H("Cooling Fan (front-to-back airflow)", "Hot swap smart fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM, MTCTE^ | RoHS, FIPS 140-2*3"),
            H("Standard Warranty", WARRANTY),
            note=FN_HW,
        ),
    },
    {
        "standard_id": "NET-14205", "model": "Thunder-3360S CGN", "new": True,
        "template_id": "T-LB-HIGH", "template_like": "NET-00136", "rack": 1.0,
        "summary": "100/150 Gbps；1U",
        "basis": "2026 CGN 规格书 3360S CGN 列。100/150 Gbps 是同一型号的 Modular License。template_id 用 T-LB-HIGH，与 Thunder-7650 CGN 相同。原价留空。",
        "fields": F(
            P("Modular License", "100 Gbps / 150 Gbps"),
            P("Throughput", "100 Gbps / 150 Gbps"),
            P("Full TCP Connections per Second", "1.6 Million / 2 Million"),
            P("Concurrent Sessions", "256 Million / 256 Million"),
            N("1 GE Copper", "8"), N("1 GE Fiber (SFP)", "0"),
            N("10/1 GE Fiber (SFP+/SFP)", "8"), N("25/10 GE Fiber (SFP28/SFP+)", "4"),
            N("40 GE Fiber (QSFP+)", "0"), N("100/40 GE Fiber (QSFP28/QSFP+)", "2"),
            N("Management Ports", MGMT),
            H("Processor", "100 Gbps: Intel Xeon 24-core [12-core active]; 150 Gbps: Intel Xeon 24-core"),
            H("Memory (ECC RAM)", "64 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 26.8(D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "30.2 lbs"),
            H("Power Supply (DC option available)", "Dual 1300W RPS; 80 Plus Platinum Efficiency, 100 - 240 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*1", "343W / 432 W"),
            H("Heat in BTU/Hour (typical/max)*1", "1,171 / 1,475"),
            H("Cooling Fan (front-to-back airflow)", "Hot swap smart fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL^, ICES, CE, UKCA, CB^, VCCI, KCC^, BSMI^, RCM, MTCTE^, ANATEL^ | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_HW,
        ),
    },
    {
        "standard_id": "NET-14206", "model": "Thunder-5960 CGN", "new": True,
        "template_id": "T-LB-HIGH", "template_like": "NET-00136", "rack": 1.0,
        "summary": "100/200/300 Gbps 许可证；吞吐 300 Gbps*5；1U",
        "basis": "2026 CGN 规格书 5960 CGN 列。100/200/300 Gbps 是 Modular License，吞吐格原文是 300 Gbps*5，没有挑一个数写入结构化列。template_id 用 T-LB-HIGH，与 Thunder-7650 CGN 相同。原价留空。没有改其他品牌名称里带 5960 的交换机。",
        "fields": F(
            P("Modular License", "100/200/300 Gbps"),
            P("Throughput", "300 Gbps*5"),
            P("Full TCP Connections per Second", "2.3 Million"),
            P("Concurrent Sessions", "256 Million"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"),
            N("10/1 GE Fiber (SFP+/SFP)", "0"), N("25/10 GE Fiber (SFP28/SFP+)", "4"),
            N("40 GE Fiber (QSFP+)", "0"), N("100/40 GE Fiber (QSFP28/QSFP+)", "4"),
            N("Management Ports", MGMT),
            H("Processor", "Intel Xeon 36-core"), H("Memory (ECC RAM)", "128 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "Software"),
            H("Dimensions (inches)", "1.75 (H) x 17 (W) x 24 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "25.1 lbs"),
            H("Power Supply (DC option available)", "Dual 550W RPS; 80 Plus Platinum efficiency, 100 - 264 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*1", "361W / 451W"),
            H("Heat in BTU/Hour (typical/max)*1", "1,232 / 1,539"),
            H("Cooling Fan (front-to-back airflow)", "Hot swap smart fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, ICES, CE, UKCA, CB, VCCI, BSMI, RCM, MTCTE^ | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_HW,
        ),
    },
    {
        "standard_id": "NET-00136", "model": "Thunder-7650 CGN", "new": False, "rack": 1.5,
        "summary": "370 Gbps；1.5U",
        "basis": "用 2026 CGN 规格书 7650 CGN 列替换 2023 规格。会话数改为 384 Million，不再保留 *5。高度 1.5U。",
        "fields": F(
            P("Modular License", "-"), P("Throughput", "370 Gbps"),
            P("Full TCP Connections per Second", "8 Million"), P("Concurrent Sessions", "384 Million"),
            N("1 GE Copper", "0"), N("1 GE Fiber (SFP)", "0"),
            N("10/1 GE Fiber (SFP+/SFP)", "0"), N("25/10 GE Fiber (SFP28/SFP+)", "0"),
            N("40 GE Fiber (QSFP+)", "0"), N("100/40 GE Fiber (QSFP28/QSFP+)", "16"),
            N("Management Ports", "Ethernet mgmt. port, RJ-45 console port, Lights out management"),
            H("Processor", "2 x Intel Xeon 24-core"), H("Memory (ECC RAM)", "192 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2 x FTA-5"),
            H("Dimensions (inches)", "2.625 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1.5U"), H("Unit Weight", "41.5 lbs"),
            H("Power Supply (DC option available)", "Dual 1500W RPS; 80 Plus Platinum efficiency, 90 - 264 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*1", "864W / 1,091W"),
            H("Heat in BTU/Hour (typical/max)*1", "2,949 / 3,722"),
            H("Cooling Fan (front-to-back airflow)", "Hot swap smart fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI, RCM, MTCTE^ | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_HW,
        ),
    },
    {
        "standard_id": "NET-14207", "model": "Thunder-7465 CGN", "new": True,
        "template_id": "T-LB-HIGH", "template_like": "NET-00136", "rack": 1.0,
        "summary": "100/150、200、270 Gbps 许可证；1U",
        "basis": "2026 CGN SPE 表 7465 CGN 列。100/150、200、270 Gbps 是同一型号的 Modular License。template_id 用 T-LB-HIGH，与 Thunder-7650 CGN 相同。原价留空。",
        "fields": F(
            P("Modular License", "100/150 Gbps / 200 Gbps / 270 Gbps"),
            P("Throughput", "150 Gbps*3 / 200 Gbps / 270 Gbps"),
            P("Full TCP Connections per Second", "2.8 Million / 3.4 Million / 5.7 Million"),
            P("Concurrent Sessions", "256 Million / 256 Million / 256 Million"),
            P("Selective Dynamic Filter Rate [PPS]^", "200 Million / 200 Million / 200 Million"),
            P("Selective Dynamic Filter Hardware Entries (IPv4/IPv6)", "256K / 128K"),
            N("10/1 GE Fiber (SFP+/SFP)", "0"), N("25/10 GE Fiber (SFP28/SFP+)", "24"),
            N("100/40 GE Fiber (QSFP28/QSFP+)", "8"),
            N("400/100/40 GE Fiber (QSFP-DD/QSFP28/QSFP+)", "0"),
            N("Management Ports", MGMT),
            H("Processor (Intel Xeon)", "100/150 Gbps: 36-core [20-core active]; 200 Gbps: 36-core [28-core active]; 270 Gbps: 36-core"),
            H("Memory (ECC RAM)", "100/150 Gbps: 256 GB [192 GB active]; 200 Gbps: 256 GB [192 GB active]; 270 Gbps: 256 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "1 x FTA-6"),
            H("Dimensions (inches)", "1.75 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1U"), H("Unit Weight", "38.5 lbs"),
            H("Power Supply (DC option available)", "Dual 1500W RPS; 80 Plus Platinum efficiency, 90 - 264 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*", "680W / 770W"),
            H("Heat in BTU/Hour (typical/max)*", "2,321 / 2,628"),
            H("Cooling Fan (front-to-back airflow)", "Hot swap smart fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, KCC, BSMI^, RCM, MTCTE^, ANATEL^ | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_SPE,
        ),
    },
    {
        "standard_id": "NET-00137", "model": "Thunder-7655S CGN", "new": False, "rack": 1.5,
        "summary": "370 Gbps；1.5U",
        "basis": "用 2026 CGN SPE 表 7655S CGN 列替换 2023 规格。没有抄 8665S 或 7650。",
        "fields": F(
            P("Modular License", "-"), P("Throughput", "370 Gbps"),
            P("Full TCP Connections per Second", "8 Million"),
            P("Concurrent Sessions", "384 Million*2"),
            P("Selective Dynamic Filter Rate [PPS]^", "500 Million"),
            P("Selective Dynamic Filter Hardware Entries (IPv4/IPv6)", "512K / 256K"),
            N("10/1 GE Fiber (SFP+/SFP)", "0"), N("25/10 GE Fiber (SFP28/SFP+)", "0"),
            N("100/40 GE Fiber (QSFP28/QSFP+)", "16"),
            N("400/100/40 GE Fiber (QSFP-DD/QSFP28/QSFP+)", "0"),
            N("Management Ports", "Ethernet mgmt. port, RJ-45 console port, Lights out management"),
            H("Processor (Intel Xeon)", "2 x 28-core"), H("Memory (ECC RAM)", "384 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "2 x FTA-5, SPE"),
            H("Dimensions (inches)", "2.625 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1.5U"), H("Unit Weight", "44.2 lbs"),
            H("Power Supply (DC option available)", "Dual 1500W RPS; 80 Plus Platinum efficiency, 90 - 264 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*", "1,121W / 1,300W"),
            H("Heat in BTU/Hour (typical/max)*", "3,826 / 4,436"),
            H("Cooling Fan (front-to-back airflow)", "Hot swap smart fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, CE, UKCA, CB, VCCI, BSMI, RCM | RoHS, FIPS 140-2*1"),
            H("Standard Warranty", WARRANTY),
            note=FN_SPE,
        ),
    },
    {
        "standard_id": "NET-14208", "model": "Thunder-8665S CGN", "new": True,
        "template_id": "T-LB-HIGH", "template_like": "NET-00136", "rack": 1.5,
        "summary": "550 Gbps；1.5U",
        "basis": "2026 CGN SPE 表 8665S CGN 列。template_id 用 T-LB-HIGH，与 Thunder-7650 CGN 相同。原价留空。",
        "fields": F(
            P("Modular License", "-"), P("Throughput", "550 Gbps"),
            P("Full TCP Connections per Second", "8.5 Million"),
            P("Concurrent Sessions", "800 Million"),
            P("Selective Dynamic Filter Rate [PPS]^", "740 Million"),
            P("Selective Dynamic Filter Hardware Entries (IPv4/IPv6)", "256K / 128K"),
            N("10/1 GE Fiber (SFP+/SFP)", "0"), N("25/10 GE Fiber (SFP28/SFP+)", "0"),
            N("100/40 GE Fiber (QSFP28/QSFP+)", "0"),
            N("400/100/40 GE Fiber (QSFP-DD/QSFP28/QSFP+)", "12"),
            N("Management Ports", "2 x Ethernet mgmt. port, RJ-45 console port"),
            H("Processor (Intel Xeon)", "2 x 36-core"), H("Memory (ECC RAM)", "512 GB"),
            H("Storage", "SSD"), H("Hardware Acceleration", "3 x FTA-6, SPE"),
            H("Dimensions (inches)", "2.625 (H) x 17.5 (W) x 30 (D)"),
            H("Rack Units (mountable)", "1.5U"), H("Unit Weight", "44.9 lbs"),
            H("Power Supply (DC option available)", "Dual 2500W RPS*4; 80 Plus Platinum efficiency, 100 - 277 VAC, 50 – 60 Hz"),
            H("Power Consumption (typical/max)*", "1,491W / 1,720W"),
            H("Heat in BTU/Hour (typical/max)*", "5,088 / 5,869"),
            H("Cooling Fan (front-to-back airflow)", "Hot swap smart fans"),
            H("Operating Ranges", OPS),
            H("Regulatory Certifications", "FCC Class A, UL, ICES, CE, UKCA, CB, VCCI, RCM | RoHS"),
            H("Standard Warranty", WARRANTY),
            note=FN_SPE,
        ),
    },
]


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


def install_pdf() -> None:
    blob = SRC.read_bytes()
    if blob[:5] != b"%PDF-" or len(blob) != PDF_SIZE:
        raise SystemExit(f"规格书不是预期 PDF: {len(blob)}")
    for dest in (ROOT / "data" / "device_specs" / "pdfs" / PDF_REL, OTHER):
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC, dest)
    if not SRC.is_file() or SRC.stat().st_size != PDF_SIZE:
        raise SystemExit("原件被移动或改动")


def snap(device: NetworkDevice) -> tuple:
    return (
        device.model, device.template_id, device.original_price, device.spec_product_id,
        device.alias or "", device.is_archived, device.rack_units,
        device.switching_cap_gbps, device.downlink_ports, device.uplink_ports,
    )


def write_one(db: Session, device: NetworkDevice, item: dict) -> None:
    if item["new"]:
        spec = DeviceSpecProduct(
            batch="网络规格补采20261215-CGN2026",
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
    else:
        spec = db.get(DeviceSpecProduct, device.spec_product_id)
        if spec is None:
            raise RuntimeError(f"{device.standard_id} 没有可替换的规格页")
        db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec.id).delete()
    for index, (section, name, value) in enumerate(item["fields"]):
        db.add(DeviceSpecField(
            product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index,
        ))
    spec.model = device.model
    spec.site = "A10 Networks"
    spec.page_url = PDF_URL
    spec.collect_date = "2026-12-15"
    spec.channel_type = "官网"
    spec.channel_note = "官网 2026 Thunder CGN 规格书"
    spec.remark = item["basis"]
    spec.pdf_filename = PDF_REL
    spec.field_count = len(item["fields"])
    spec.collection_result = "已提取"
    device.spec_match_method = "官网规格书/型号精确匹配"
    device.source_level = "A"
    device.source_url = PDF_URL
    device.evidence_file = PDF_REL
    device.spec_summary = item["summary"]
    device.rack_units = item["rack"]
    device.switching_cap_gbps = None
    device.downlink_ports = None
    device.uplink_ports = None


def field_text(db: Session, standard_id: str) -> str:
    rows = db.query(DeviceSpecField).join(
        NetworkDevice, NetworkDevice.spec_product_id == DeviceSpecField.product_id
    ).filter(NetworkDevice.standard_id == standard_id).all()
    return "\n".join(f"{row.field_name}={row.field_value}" for row in rows)


def apply(db: Session) -> None:
    parent_mid = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00121").one()
    parent_high = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00136").one()
    if parent_mid.template_id != "T-LB-MID" or parent_high.template_id != "T-LB-HIGH":
        raise RuntimeError("模板参照行变了")
    prices = {}
    for item in RECORDS:
        if item["new"]:
            if db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).first():
                raise RuntimeError(f"{item['standard_id']} 已存在")
            if db.query(NetworkDevice).filter(NetworkDevice.model == item["model"]).first():
                raise RuntimeError(f"{item['model']} 已存在")
            continue
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).one()
        if device.model != item["model"] or not device.spec_product_id:
            raise RuntimeError(f"{item['standard_id']} 不能替换")
        prices[item["standard_id"]] = (device.template_id, device.original_price, device.model)
    frozen = {sid: snap(db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()) for sid in FROZEN}
    old_1040 = field_text(db, "NET-00121")
    dump_database()
    install_pdf()
    for item in RECORDS:
        if not item["new"]:
            continue
        parent = parent_mid if item["template_id"] == "T-LB-MID" else parent_high
        if parent.template_id != item["template_id"]:
            raise RuntimeError(item["standard_id"])
        created = NetworkDevice(
            standard_id=item["standard_id"],
            manufacturer=parent.manufacturer,
            series=parent.series,
            model=item["model"],
            category_3=parent.category_3,
            source_sheet=parent.source_sheet,
            network_family=parent.network_family,
            template_id=item["template_id"],
            original_price=None,
            verify_status="模型初算",
            classify_basis=item["basis"],
            is_archived=False,
        )
        db.add(created)
        db.flush()
        write_one(db, created, item)
    for item in RECORDS:
        if item["new"]:
            continue
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).one()
        write_one(db, device, item)
    for item in RECORDS:
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == item["standard_id"]).one()
        if item["new"]:
            if device.template_id != item["template_id"] or device.original_price is not None:
                raise RuntimeError(f"{item['standard_id']} 模板或价格不对")
        else:
            template_id, original_price, model = prices[item["standard_id"]]
            if device.template_id != template_id or device.original_price != original_price or device.model != model:
                raise RuntimeError(f"{item['standard_id']} 价格、模板或型号被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{item['standard_id']} 写入了结构化列")
        if device.rack_units != item["rack"]:
            raise RuntimeError(f"{item['standard_id']} 高度不对")
    for sid, before in frozen.items():
        if snap(db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()) != before:
            raise RuntimeError(f"{sid} 不应改")
    db.flush()
    if field_text(db, "NET-00121") != old_1040:
        raise RuntimeError("1040 CGN 规格被改")
    text_3350s = field_text(db, "NET-00125")
    if "128 Million / 256 Million" not in text_3350s or "Intel Xeon 14-core" not in text_3350s:
        raise RuntimeError("3350S 两档没有都写入:\n" + text_3350s)
    text_1060 = field_text(db, "NET-14204")
    if "10 Gbps / 25 Gbps / 35 Gbps" not in text_1060:
        raise RuntimeError("1060S 许可证分档不完整")
    text_7465 = field_text(db, "NET-14207")
    if "100/150 Gbps / 200 Gbps / 270 Gbps" not in text_7465:
        raise RuntimeError("7465 许可证分档不完整")
    text_5960 = field_text(db, "NET-14206")
    if "100/200/300 Gbps" not in text_5960 or "300 Gbps*5" not in text_5960:
        raise RuntimeError("5960 许可证或吞吐不对")
    text_7650 = field_text(db, "NET-00136")
    if "384 Million*5" in text_7650 or "Concurrent Sessions=384 Million" not in text_7650:
        raise RuntimeError("7650 旧会话数还在")
    if db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00122").one().spec_product_id is not None:
        raise RuntimeError("14045 CGN 被写入了")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 171 or detail.cell(2, 2).value != "NET-00001" or detail.cell(171, 2).value != "NET-00189":
        raise SystemExit(f"明细不是追加前的 170 行: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 122, 171) for col in range(1, 17)]
    params = wb["参数明细"]
    for excel_row in range(params.max_row, 1, -1):
        if params.cell(excel_row, 2).value in REPLACE:
            params.delete_rows(excel_row)
    for item in RECORDS:
        excel_row = detail.max_row + 1
        values = [
            "网络", item["standard_id"], "A10/A10", item["model"], "完全匹配", item["model"], "",
            PDF_URL, PDF_REL, len(item["fields"]), item["summary"], item["basis"],
            "高", "官网", "A10 Networks", None,
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        for section, name, value in item["fields"]:
            excel_row = params.max_row + 1
            for col, cell in enumerate([
                "网络", item["standard_id"], "A10/A10", item["model"], "完全匹配", section, name, value,
            ], 1):
                _put(params, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 122, 171) for col in range(1, 17)]
    if now != kept or detail.max_row != 181:
        raise SystemExit("前面的 170 行被改动，或追加行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    row = summary.max_row + 2
    summary.cell(
        row, 1,
        "2026 Thunder CGN 规格书替换 NET-00123、00124、00125、00136、00137，并新增 NET-14204 Thunder-1060S CGN（T-LB-MID）、"
        "NET-14205 Thunder-3360S CGN、NET-14206 Thunder-5960 CGN、NET-14207 Thunder-7465 CGN、NET-14208 Thunder-8665S CGN（均为 T-LB-HIGH，原价空）。"
        "许可证分档没有拆成新型号。规格书没有 Thunder 14045 CGN，NET-00122 仍无规格页。没有对不齐而留空的格子。明细前 170 行未改。",
    ).font = FONT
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
    print("replaced", sorted(REPLACE), "new", [item["standard_id"] for item in RECORDS if item["new"]])


if __name__ == "__main__":
    main()

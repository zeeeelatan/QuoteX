"""安全库第十五批 50 条补采。窗口 SEC-00736 到 SEC-00795，跳过已有规格的窗口行。"""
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
    47893: (3, "VPN1000-ME"),
    47896: (12, "NF500"),
    47897: (14, "NF5000"),
    47898: (48, "USG110"),
}
VPN_ME_ZOL = "https://detail.zol.com.cn/1361/1360050/param.shtml"
VPN_ME_SUNING = "https://product.suning.com/0071619978/12446931923.html"
ZYXEL = "合勤/ZyXEL"
UNIMAS = "合众数据/Unimas Data"
HBTX = "河北腾翔/HBTX"
BLACK = "黑盾/BlackShields"
POLY = "恒通博联/Polyinfo"
ZDNS = "互联网域名系统/ZDNS"
HUACAN = "华璨/HUACAN"
HUAWEI = "华为/HUAWEI"
ZYXEL_QSG = "https://www.zyxel.com/sites/zyxel/files/library/assets/tech-library/quick-sales-guide/qsg_security_2020.pdf"
ZYXEL_PDF = "Zyxel_qsg_security_2020.pdf"
UNIMAS_HOME = "https://www.unimasdata.com/"
UAS_MALL = "https://www.nw0898.com/goods-10464.html"
HBTX_SITE = "https://www.tecshield.com/product/index.html"
BLACK_SITE = "https://www.si.net.cn/"
POLY_SITE = "https://polyinfo.net.cn/index.php?c=category&id=62"
ZDNS_SITE = "https://www.zdns.cn/h-col-238.html"
HUACAN_SITE = "https://www.bjhuacan.cn/"
HW_DDOS_CN = "https://e.huawei.com/cn/products/security/1000"
HW_DDOS_MX = "https://e.huawei.com/mx/products/security/1000"
HW_ASG_D = "https://e.huawei.com/cn/products/security/asg-d"
HW_UMA = "https://e.huawei.com/cn/products/security/uma1500f"
AWLINK_1820 = "http://www.awlink.cn/products/antiddos1000.html"
ASG2050_SUPPORT = "https://support.huawei.com/enterprise/zh/security/asg2050-pid-9350140"
ASG5303_SUPPORT = "https://support.huawei.com/enterprise/zh/security/asg5303-pid-251475025?offeringId=23176277"
ELOG_LIFE = "https://support.huawei.cn/enterprise/zh/bulletins-product/ENEWS2000008406"

WANTED = [
    "SEC-00736", "SEC-00737", "SEC-00738", "SEC-00739", "SEC-00740",
    "SEC-00741", "SEC-00742", "SEC-00743", "SEC-00744", "SEC-00745",
    "SEC-00746", "SEC-00747", "SEC-00748", "SEC-00749", "SEC-00750",
    "SEC-00751", "SEC-00752", "SEC-00753", "SEC-00754", "SEC-00755",
    "SEC-00756", "SEC-00757", "SEC-00758", "SEC-00759", "SEC-00760",
    "SEC-00761", "SEC-00762", "SEC-00763", "SEC-00764", "SEC-00765",
    "SEC-00766", "SEC-00767", "SEC-00770", "SEC-00773", "SEC-00774",
    "SEC-00775", "SEC-00776", "SEC-00777", "SEC-00778", "SEC-00785",
    "SEC-00786", "SEC-00787", "SEC-00788", "SEC-00789", "SEC-00790",
    "SEC-00791", "SEC-00792", "SEC-00793", "SEC-00794", "SEC-00795",
]
SKIPPED = [
    "SEC-00768", "SEC-00769", "SEC-00771", "SEC-00772",
    "SEC-00779", "SEC-00780", "SEC-00781", "SEC-00782", "SEC-00783", "SEC-00784",
]
WRITE_IDS = [
    "SEC-00736", "SEC-00737", "SEC-00738", "SEC-00739", "SEC-00740",
    "SEC-00741", "SEC-00742", "SEC-00743", "SEC-00751", "SEC-00773",
    "SEC-00774", "SEC-00775", "SEC-00785",
]
NEW_SPEC_IDS = list(range(47899, 47912))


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


def usg(rows):
    return rows


USG1100 = usg([
    ("Hardware Specifications", "Interfaces", "8 x GbE (configurable)"),
    ("Hardware Specifications", "USB ports", "2"),
    ("Hardware Specifications", "Console port", "Yes (DB9)"),
    ("Hardware Specifications", "Rack-mountable", "Yes"),
    ("Hardware Specifications", "Fanless", "-"),
    ("System Capacity & Performance*1", "SPI firewall throughput (Mbps)*2", "6,000"),
    ("System Capacity & Performance*1", "VPN throughput (Mbps)*3", "800"),
    ("System Capacity & Performance*1", "IDP throughput (Mbps)*4", "1,000"),
    ("System Capacity & Performance*1", "AV throughput (Mbps)*4", "650"),
    ("System Capacity & Performance*1", "UTM throughput (AV and IDP)*4", "650"),
    ("System Capacity & Performance*1", "Max. TCP concurrent sessions*5", "1,000,000"),
    ("System Capacity & Performance*1", "Max. concurrent IPSec VPN tunnels*6", "1,000"),
    ("System Capacity & Performance*1", "Concurrent SSL VPN users (default/max.)*7", "250/500"),
    ("System Capacity & Performance*1", "VLAN interface", "128"),
    ("System Capacity & Performance*1", "Concurrent devices logins (default/max.)*7*8", "800/1,500"),
    ("Speedtest Performance", "SPI firewall throughput (Mbps)*9", "930"),
    ("WLAN Management", "Managed AP number (default/max.)*7", "2/130"),
    ("WLAN Management", "Recommend max. AP in 1 AP Group", "60"),
    ("Security Service", "Anti-Virus (AV)*7", "Yes"),
    ("Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol*7", "Yes"),
    ("Security Service", "Anti-Spam*7", "Yes"),
    ("Security Service", "Content Filtering (CF 2.0)*7*10", "Yes"),
    ("Security Service", "SecuReporter Premium*7", "Yes"),
    ("Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
    ("Key Features", "SSL (HTTPS) Inspection", "Yes"),
    ("Key Features", "2-Factor Authentication", "Yes"),
    ("Key Features", "EZ Mode", "-"),
    ("Key Features", "Hotspot Management*7", "Yes"),
    ("Key Features", "Ticket printer support*11/Support Q'ty (max.)", "Yes (SP350E)/10"),
    ("Key Features", "Microsoft Azure", "Yes"),
    ("Key Features", "Amazon VPC", "Yes"),
    ("Key Features", "Facebook WiFi", "Yes"),
    ("Key Features", "Device HA Pro", "Yes, activate once registered"),
    ("Key Features", "Link Aggregation (LAG)", "Yes"),
    ("Power Requirements", "Power input", "100 - 240 V AC, 50/60 Hz, 1.3 A max."),
    ("Power Requirements", "Max. power consumption (watt)", "58.5"),
    ("Power Requirements", "Heat dissipation (BTU/hr)", "199.61"),
    ("Physical Specifications", "Dimensions (WxDxH)(mm/in.)", "430 x 250 x 44/ 16.93 x 9.84 x 1.73"),
    ("Physical Specifications", "Weight (kg/lb.)", "3.3/7.28"),
    ("Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "519 x 392 x 163/ 20.43 x 15.43 x 6.42"),
    ("Physical Specifications", "Packing Weight (kg/lb.)", "4.8/10.58"),
    ("Physical Specifications", "Included accessories", "Power cord；Rack mounting kit"),
    ("Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
    ("Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
    ("Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
    ("Environmental Specifications", "Storage Humidity", "10% to 90% (non-condensing)"),
    ("Certifications", "MTBF (hr)", "560,811.5"),
    ("Certifications", "EMC", "FCC Part 15 (Class A), CE EMC (Class A), C-Tick (Class A), BSMI"),
    ("Certifications", "Safety", "LVD (EN60950-1), BSMI"),
])
USG1900 = usg([
    ("Hardware Specifications", "Interfaces", "8 x GbE (configurable)"),
    ("Hardware Specifications", "USB ports", "2"),
    ("Hardware Specifications", "Console port", "Yes (DB9)"),
    ("Hardware Specifications", "Rack-mountable", "Yes"),
    ("Hardware Specifications", "Fanless", "-"),
    ("System Capacity & Performance*1", "SPI firewall throughput (Mbps)*2", "7,000"),
    ("System Capacity & Performance*1", "VPN throughput (Mbps)*3", "900"),
    ("System Capacity & Performance*1", "IDP throughput (Mbps)*4", "1,200"),
    ("System Capacity & Performance*1", "AV throughput (Mbps)*4", "710"),
    ("System Capacity & Performance*1", "UTM throughput (AV and IDP)*4", "710"),
    ("System Capacity & Performance*1", "Max. TCP concurrent sessions*5", "1,000,000"),
    ("System Capacity & Performance*1", "Max. concurrent IPSec VPN tunnels*6", "2,000"),
    ("System Capacity & Performance*1", "Concurrent SSL VPN users (default/max.)*7", "250/750"),
    ("System Capacity & Performance*1", "VLAN interface", "128"),
    ("System Capacity & Performance*1", "Concurrent devices logins (default/max.)*7*8", "1,500/2,000"),
    ("Speedtest Performance", "SPI firewall throughput (Mbps)*9", "930"),
    ("WLAN Management", "Managed AP number (default/max.)*7", "2/130"),
    ("WLAN Management", "Recommend max. AP in 1 AP Group", "60"),
    ("Security Service", "Anti-Virus (AV)*7", "Yes"),
    ("Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol*7", "Yes"),
    ("Security Service", "Anti-Spam*7", "Yes"),
    ("Security Service", "Content Filtering (CF 2.0)*7*10", "Yes"),
    ("Security Service", "SecuReporter Premium*7", "Yes"),
    ("Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
    ("Key Features", "SSL (HTTPS) Inspection", "Yes"),
    ("Key Features", "2-Factor Authentication", "Yes"),
    ("Key Features", "EZ Mode", "-"),
    ("Key Features", "Hotspot Management*7", "Yes"),
    ("Key Features", "Ticket printer support*11/Support Q'ty (max.)", "Yes (SP350E)/10"),
    ("Key Features", "Microsoft Azure", "Yes"),
    ("Key Features", "Amazon VPC", "Yes"),
    ("Key Features", "Facebook WiFi", "Yes"),
    ("Key Features", "Device HA Pro", "Yes, activate once registered"),
    ("Key Features", "Link Aggregation (LAG)", "Yes"),
    ("Power Requirements", "Power input", "100 - 240 V AC, 50/60 Hz, 1.3 A max."),
    ("Power Requirements", "Max. power consumption (watt)", "58.5"),
    ("Power Requirements", "Heat dissipation (BTU/hr)", "199.61"),
    ("Physical Specifications", "Dimensions (WxDxH)(mm/in.)", "430 x 250 x 44/ 16.93 x 9.84 x 1.73"),
    ("Physical Specifications", "Weight (kg/lb.)", "3.3/7.28"),
    ("Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "519 x 392 x 163/ 20.43 x 15.43 x 6.425"),
    ("Physical Specifications", "Packing Weight (kg/lb.)", "4.8/10.58"),
    ("Physical Specifications", "Included accessories", "Power cord；Rack mounting kit"),
    ("Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
    ("Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
    ("Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
    ("Environmental Specifications", "Storage Humidity", "10% to 90% (non-condensing)"),
    ("Certifications", "MTBF (hr)", "560,811.5"),
    ("Certifications", "EMC", "FCC Part 15 (Class A), CE EMC (Class A), C-Tick (Class A), BSMI"),
    ("Certifications", "Safety", "LVD (EN60950-1), BSMI"),
])
USG20VPN = usg([
    ("Hardware Specifications", "Interfaces", "4 x LAN/DMZ, 1 x WAN, 1 x SFP"),
    ("Hardware Specifications", "USB ports", "1"),
    ("Hardware Specifications", "Console port", "Yes (RJ-45)"),
    ("Hardware Specifications", "Rack-mountable", "-"),
    ("System Capacity & Performance*1", "SPI firewall throughput (Mbps)*2", "350"),
    ("System Capacity & Performance*1", "VPN throughput (Mbps)*3", "90"),
    ("System Capacity & Performance*1", "Max. TCP concurrent sessions*4", "20,000"),
    ("System Capacity & Performance*1", "Max. concurrent IPSec VPN tunnels*5", "10"),
    ("System Capacity & Performance*1", "Concurrent SSL VPN users (default/max.)*6", "5/15"),
    ("System Capacity & Performance*1", "VLAN interface", "8"),
    ("System Capacity & Performance*1", "Concurrent devices logins (default/max.)*6*7", "64"),
    ("Speedtest Performance", "SPI firewall throughput (Mbps)*8", "320"),
    ("WLAN Management", "Managed AP number (default/max.)*6", "-"),
    ("WLAN Management", "Recommend max AP in 1 AP Group", "-"),
    ("Security Service", "Anti-Virus (AV)*6", "-"),
    ("Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol*6", "-"),
    ("Security Service", "Anti-Spam*6", "Yes"),
    ("Security Service", "Content Filtering (CF 2.0)*6*8", "Yes"),
    ("Security Service", "SecuReporter Premium*6", "Yes"),
    ("Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
    ("Key Features", "SSL (HTTPS) Inspection", "-"),
    ("Key Features", "2-Factor Authentication", "Yes"),
    ("Key Features", "EZ Mode", "Yes"),
    ("Key Features", "Hotspot Management*6", "-"),
    ("Key Features", "Ticket printer support*10/Support Q'ty (max.)", "-"),
    ("Key Features", "Microsoft Azure", "Yes"),
    ("Key Features", "Amazon VPC", "Yes"),
    ("Key Features", "Facebook WiFi", "Yes"),
    ("Key Features", "Device HA Pro", "-"),
    ("Key Features", "Link Aggregation (LAG)", "-"),
    ("Power Requirements", "Power input", "12 V DC, 2.0 A max."),
    ("Power Requirements", "Max. power consumption (watt)", "12"),
    ("Power Requirements", "Heat dissipation (BTU/hr)", "40.92"),
    ("Physical Specifications", "Dimensions (WxDxH)(mm/in.)", "216 x 143 x 33/8.50 x 5.63 x 1.30"),
    ("Physical Specifications", "Weight (kg/lb.)", "0.88/1.94"),
    ("Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "276 x 185 x 98/10.87 x 7.28 x 3.86"),
    ("Physical Specifications", "Packing Weight (kg/lb.)", "1.41/3.11"),
    ("Physical Specifications", "Included accessories", "Power adapter；RJ-45 - RS-232 cable for console connection"),
    ("Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
    ("Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
    ("Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
    ("Environmental Specifications", "Storage Humidity", "10% to 90% (non-condensing)"),
    ("Certifications", "MTBF (hr)", "44,000"),
    ("Certifications", "EMC", "FCC Part 15 (Class B), IC, CE EMC (Class B), RCM, BSMI"),
    ("Certifications", "Safety", "BSMI, UL"),
])
USG210 = usg([
    ("Hardware Specifications", "Interfaces", "4 x LAN/DMZ, 2 x WAN, 1 x OPT"),
    ("Hardware Specifications", "USB ports", "2"),
    ("Hardware Specifications", "Console port", "Yes (DB9)"),
    ("Hardware Specifications", "Rack-mountable", "Yes"),
    ("Hardware Specifications", "Fanless", "-"),
    ("System Capacity & Performance*1", "SPI firewall throughput (Mbps)*2", "1,900"),
    ("System Capacity & Performance*1", "VPN throughput (Mbps)*3", "500"),
    ("System Capacity & Performance*1", "IDP throughput (Mbps)*4", "660"),
    ("System Capacity & Performance*1", "AV throughput (Mbps)*4", "500"),
    ("System Capacity & Performance*1", "UTM throughput (AV and IDP)*4", "500"),
    ("System Capacity & Performance*1", "Max. TCP concurrent sessions*5", "200,000"),
    ("System Capacity & Performance*1", "Max. concurrent IPSec VPN tunnels*6", "200"),
    ("System Capacity & Performance*1", "Concurrent SSL VPN users (default/max.)*7", "35/150"),
    ("System Capacity & Performance*1", "VLAN interface", "32"),
    ("System Capacity & Performance*1", "Concurrent devices logins (default/max.)*7*8", "200/300"),
    ("Speedtest Performance", "SPI firewall throughput (Mbps)*9", "900"),
    ("WLAN Management", "Managed AP number (default/max.)*7", "2/34"),
    ("WLAN Management", "Recommend max. AP in 1 AP Group", "20"),
    ("Security Service", "Anti-Virus (AV)*7", "Yes"),
    ("Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol*7", "Yes"),
    ("Security Service", "Anti-Spam*7", "Yes"),
    ("Security Service", "Content Filtering (CF 2.0)*7*10", "Yes"),
    ("Security Service", "SecuReporter Premium*7", "Yes"),
    ("Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
    ("Key Features", "SSL (HTTPS) Inspection", "Yes"),
    ("Key Features", "2-Factor Authentication", "Yes"),
    ("Key Features", "EZ Mode", "-"),
    ("Key Features", "Hotspot Management*7", "Yes"),
    ("Key Features", "Ticket printer support*11/Support Q'ty (max.)", "Yes (SP350E)/10"),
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
    ("Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "351 x 152 x 245/ 13.82 x 5.98 x 9.65"),
    ("Physical Specifications", "Packing Weight (kg/lb.)", "3.264/7.20"),
    ("Physical Specifications", "Included accessories", "Power adapter；Power cord；Rack mounting kit"),
    ("Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
    ("Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
    ("Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
    ("Environmental Specifications", "Storage Humidity", "10% to 90% (non-condensing)"),
    ("Certifications", "MTBF (hr)", "787,109.3"),
    ("Certifications", "EMC", "FCC Part 15 (Class A), CE EMC (Class A), C-Tick (Class A), BSMI"),
    ("Certifications", "Safety", "LVD (EN60950-1), BSMI"),
])
USG2200 = usg([
    ("Hardware Specifications", "Interfaces", "12 x GbE (configurable), 4 x SFP (configurable), 2 x 10G Combo"),
    ("Hardware Specifications", "USB ports", "2"),
    ("Hardware Specifications", "Console port", "Yes (DB9)"),
    ("Hardware Specifications", "Rack-mountable", "Yes"),
    ("Hardware Specifications", "Fanless", "-"),
    ("System Capacity & Performance*1", "SPI firewall throughput (Mbps)*2", "25,000"),
    ("System Capacity & Performance*1", "VPN throughput (Mbps)*3", "2,500"),
    ("System Capacity & Performance*1", "IDP throughput (Mbps)*4", "2,000"),
    ("System Capacity & Performance*1", "AV throughput (Mbps)*4", "1,000"),
    ("System Capacity & Performance*1", "UTM throughput (AV and IDP)*4", "1,000"),
    ("System Capacity & Performance*1", "Max. TCP concurrent sessions*5", "1,500,000"),
    ("System Capacity & Performance*1", "Max. concurrent IPSec VPN tunnels*6", "3,000"),
    ("System Capacity & Performance*1", "Concurrent SSL VPN users (default/max.)*7", "250/1,000"),
    ("System Capacity & Performance*1", "VLAN interface", "256"),
    ("System Capacity & Performance*1", "Concurrent devices logins (default/max.)*7*8", "2,000/5,000"),
    ("Speedtest Performance", "SPI firewall throughput (Mbps)*9", "930"),
    ("WLAN Management", "Managed AP number (default/max.)*7", "2/1026"),
    ("WLAN Management", "Recommend max. AP in 1 AP Group", "300"),
    ("Security Service", "Anti-Virus (AV)*7", "Yes"),
    ("Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol*7", "Yes"),
    ("Security Service", "Anti-Spam*7", "Yes"),
    ("Security Service", "Content Filtering (CF 2.0)*7*10", "Yes"),
    ("Security Service", "SecuReporter Premium*7", "Yes"),
    ("Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
    ("Key Features", "SSL (HTTPS) Inspection", "Yes"),
    ("Key Features", "2-Factor Authentication", "Yes"),
    ("Key Features", "EZ Mode", "-"),
    ("Key Features", "Hotspot Management*7", "Yes"),
    ("Key Features", "Ticket printer support*11/Support Q'ty (max.)", "Yes (SP350E)/10"),
    ("Key Features", "Microsoft Azure", "Yes"),
    ("Key Features", "Amazon VPC", "Yes"),
    ("Key Features", "Facebook WiFi", "Yes"),
    ("Key Features", "Device HA Pro", "Yes, activate once registered"),
    ("Key Features", "Link Aggregation (LAG)", "-"),
    ("Power Requirements", "Power input", "2 x AC-DC redundant power supply 110 - 240 V AC, 50/60 Hz, 2.5 A max."),
    ("Power Requirements", "Max. power consumption (watt)", "119"),
    ("Power Requirements", "Heat dissipation (BTU/hr)", "406.045"),
    ("Physical Specifications", "Dimensions (WxDxH)(mm/in.)", "438.5 x 500 x 89/ 17.26 x 19.69 x 3.50"),
    ("Physical Specifications", "Weight (kg/lb.)", "12.45/27.45"),
    ("Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "795 x 600 x 215/ 31.3 x 23.62 x 8.46"),
    ("Physical Specifications", "Packing Weight (kg/lb.)", "18.12 (with DUT)/39.95"),
    ("Physical Specifications", "Included accessories", "Power cord x 2；Rack mounting (slide) kit"),
    ("Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
    ("Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
    ("Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
    ("Environmental Specifications", "Storage Humidity", "10% to 90% (non-condensing)"),
    ("Certifications", "MTBF (hr)", "280,490"),
    ("Certifications", "EMC", "FCC Part 15 (Class A), IC, CE EMC (Class A), C-Tick (Class A), BSMI"),
    ("Certifications", "Safety", "LVD (EN60950-1),BSMI"),
])
USG310 = usg([
    ("Hardware Specifications", "Interfaces", "8 x GbE (configurable)"),
    ("Hardware Specifications", "USB ports", "2"),
    ("Hardware Specifications", "Console port", "Yes (DB9)"),
    ("Hardware Specifications", "Rack-mountable", "Yes"),
    ("Hardware Specifications", "Fanless", "-"),
    ("System Capacity & Performance*1", "SPI firewall throughput (Mbps)*2", "5,000"),
    ("System Capacity & Performance*1", "VPN throughput (Mbps)*3", "650"),
    ("System Capacity & Performance*1", "IDP throughput (Mbps)*4", "900"),
    ("System Capacity & Performance*1", "AV throughput (Mbps)*4", "550"),
    ("System Capacity & Performance*1", "UTM throughput (AV and IDP)*4", "550"),
    ("System Capacity & Performance*1", "Max. TCP concurrent sessions*5", "500,000"),
    ("System Capacity & Performance*1", "Max. concurrent IPSec VPN tunnels*6", "300"),
    ("System Capacity & Performance*1", "Concurrent SSL VPN users (default/max.)*7", "50/150"),
    ("System Capacity & Performance*1", "VLAN interface", "64"),
    ("System Capacity & Performance*1", "Concurrent devices logins (default/max.)*7*8", "500/800"),
    ("Speedtest Performance", "SPI firewall throughput (Mbps)*9", "900"),
    ("WLAN Management", "Managed AP number (default/max.)*7", "2/34"),
    ("WLAN Management", "Recommend max. AP in 1 AP Group", "20"),
    ("Security Service", "Anti-Virus (AV)*7", "Yes"),
    ("Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol*7", "Yes"),
    ("Security Service", "Anti-Spam*7", "Yes"),
    ("Security Service", "Content Filtering (CF 2.0)*7*10", "Yes"),
    ("Security Service", "SecuReporter Premium*7", "Yes"),
    ("Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
    ("Key Features", "SSL (HTTPS) Inspection", "Yes"),
    ("Key Features", "2-Factor Authentication", "Yes"),
    ("Key Features", "EZ Mode", "-"),
    ("Key Features", "Hotspot Management*7", "Yes"),
    ("Key Features", "Ticket printer support*11/Support Q'ty (max.)", "Yes (SP350E)/10"),
    ("Key Features", "Microsoft Azure", "Yes"),
    ("Key Features", "Amazon VPC", "Yes"),
    ("Key Features", "Facebook WiFi", "Yes"),
    ("Key Features", "Device HA Pro", "Yes"),
    ("Key Features", "Link Aggregation (LAG)", "Yes"),
    ("Power Requirements", "Power input", "100 - 240 V AC, 50/60 Hz, 1.3 A max."),
    ("Power Requirements", "Max. power consumption (watt)", "58.5"),
    ("Power Requirements", "Heat dissipation (BTU/hr)", "199.61"),
    ("Physical Specifications", "Dimensions (WxDxH)(mm/in.)", "430 x 250 x 44/ 16.93 x 9.84 x 1.73"),
    ("Physical Specifications", "Weight (kg/lb.)", "3.3/7.28"),
    ("Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "519 x 392 x 163/ 20.43 x 15.43 x 6.42"),
    ("Physical Specifications", "Packing Weight (kg/lb.)", "4.8/10.58"),
    ("Physical Specifications", "Included accessories", "Power cord；Rack mounting kit"),
    ("Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
    ("Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
    ("Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
    ("Environmental Specifications", "Storage Humidity", "10% to 90% (non-condensing)"),
    ("Certifications", "MTBF (hr)", "560,811.5"),
    ("Certifications", "EMC", "FCC Part 15 (Class A), CE EMC (Class A), C-Tick (Class A), BSMI"),
    ("Certifications", "Safety", "LVD (EN60950-1),BSMI"),
])
USG40 = usg([
    ("Hardware Specifications", "Interfaces", "3 x LAN/DMZ, 1 x WAN, 1 x OPT"),
    ("Hardware Specifications", "USB ports", "1"),
    ("Hardware Specifications", "Console port", "Yes (RJ-45)"),
    ("Hardware Specifications", "Rack-mountable", "-"),
    ("Hardware Specifications", "Fanless", "Yes"),
    ("System Capacity & Performance*1", "SPI firewall throughput (Mbps)*2", "400"),
    ("System Capacity & Performance*1", "VPN throughput (Mbps)*3", "100"),
    ("System Capacity & Performance*1", "IDP throughput (Mbps)*4", "95"),
    ("System Capacity & Performance*1", "AV throughput (Mbps)*4", "50"),
    ("System Capacity & Performance*1", "UTM throughput (AV and IDP)*4", "50"),
    ("System Capacity & Performance*1", "Max. TCP concurrent sessions*5", "50,000"),
    ("System Capacity & Performance*1", "Max. concurrent IPSec VPN tunnels*6", "20"),
    ("System Capacity & Performance*1", "Concurrent SSL VPN users (default/max.)*7", "5/15"),
    ("System Capacity & Performance*1", "VLAN interface", "8"),
    ("System Capacity & Performance*1", "Concurrent devices logins (default/max.)*7*8", "64"),
    ("Speedtest Performance", "SPI firewall throughput (Mbps)*9", "320"),
    ("WLAN Management", "Managed AP number (default/max.)*7", "2/18"),
    ("WLAN Management", "Recommend max. AP in 1 AP Group", "10"),
    ("Security Service", "Anti-Virus (AV)*7", "Yes"),
    ("Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol*7", "Yes"),
    ("Security Service", "Anti-Spam*7", "Yes"),
    ("Security Service", "Content Filtering (CF 2.0)*7*10", "Yes"),
    ("Security Service", "SecuReporter Premium*7", "Yes"),
    ("Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
    ("Key Features", "SSL (HTTPS) Inspection", "-"),
    ("Key Features", "2-Factor Authentication", "Yes"),
    ("Key Features", "EZ Mode", "Yes"),
    ("Key Features", "Hotspot Management*7", "-"),
    ("Key Features", "Ticket printer support*11/Support Q'ty (max.)", "-"),
    ("Key Features", "Microsoft Azure", "Yes"),
    ("Key Features", "Amazon VPC", "Yes"),
    ("Key Features", "Facebook WiFi", "Yes"),
    ("Key Features", "Device HA Pro", "-"),
    ("Key Features", "Link Aggregation (LAG)", "-"),
    ("Power Requirements", "Power input", "12 V DC, 2.0 A max."),
    ("Power Requirements", "Max. power consumption (watt)", "14"),
    ("Power Requirements", "Heat dissipation (BTU/hr)", "47.77"),
    ("Physical Specifications", "Dimensions (WxDxH)(mm/in.)", "216 x 143 x 33/ 8.50 x 5.63 x 1.30"),
    ("Physical Specifications", "Weight (kg/lb.)", "0.89/1.96"),
    ("Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "381 x 261 x 79/ 15.00 x 8.50 x 3.11"),
    ("Physical Specifications", "Packing Weight (kg/lb.)", "1.57/3.46"),
    ("Physical Specifications", "Included accessories", "Power adapter；DB9 - RJ-45 for console connection"),
    ("Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
    ("Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
    ("Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
    ("Environmental Specifications", "Storage Humidity", "10% to 90% (non-condensing)"),
    ("Certifications", "MTBF (hr)", "414,329.4"),
    ("Certifications", "EMC", "FCC Part 15 (Class B), CE EMC (Class B), C-Tick (Class B), BSMI"),
    ("Certifications", "Safety", "LVD (EN60950-1), BSMI"),
])
USG60 = usg([
    ("Hardware Specifications", "Interfaces", "4 x LAN/DMZ, 2 x WAN"),
    ("Hardware Specifications", "USB ports", "2"),
    ("Hardware Specifications", "Console port", "Yes (DB9)"),
    ("Hardware Specifications", "Rack-mountable", "Yes"),
    ("Hardware Specifications", "Fanless", "Yes"),
    ("System Capacity & Performance*1", "SPI firewall throughput (Mbps)*2", "1,000"),
    ("System Capacity & Performance*1", "VPN throughput (Mbps)*3", "180"),
    ("System Capacity & Performance*1", "IDP throughput (Mbps)*4", "150"),
    ("System Capacity & Performance*1", "AV throughput (Mbps)*4", "90"),
    ("System Capacity & Performance*1", "UTM throughput (AV and IDP)*4", "90"),
    ("System Capacity & Performance*1", "Max. TCP concurrent sessions*5", "100,000"),
    ("System Capacity & Performance*1", "Max. concurrent IPSec VPN tunnels*6", "40"),
    ("System Capacity & Performance*1", "Concurrent SSL VPN users (default/max.)*7", "5/20"),
    ("System Capacity & Performance*1", "VLAN interface", "16"),
    ("System Capacity & Performance*1", "Concurrent devices logins (default/max.)*7*8", "200"),
    ("Speedtest Performance", "SPI firewall throughput (Mbps)*9", "470"),
    ("WLAN Management", "Managed AP number (default/max.)*7", "2/18"),
    ("WLAN Management", "Recommend max. AP in 1 AP Group", "10"),
    ("Security Service", "Anti-Virus (AV)*7", "Yes"),
    ("Security Service", "Intrusion Detection and Prevention (IDP) & Application Patrol*7", "Yes"),
    ("Security Service", "Anti-Spam*7", "Yes"),
    ("Security Service", "Content Filtering (CF 2.0)*7*10", "Yes"),
    ("Security Service", "SecuReporter Premium*7", "Yes"),
    ("Key Features", "VPN", "IKEv2, IPSec, SSL, L2TP/IPSec"),
    ("Key Features", "SSL (HTTPS) Inspection", "-"),
    ("Key Features", "2-Factor Authentication", "Yes"),
    ("Key Features", "EZ Mode", "Yes"),
    ("Key Features", "Hotspot Management*7", "-"),
    ("Key Features", "Ticket printer support*11/Support Q'ty (max.)", "Yes (SP350E)/10"),
    ("Key Features", "Microsoft Azure", "Yes"),
    ("Key Features", "Amazon VPC", "Yes"),
    ("Key Features", "Facebook WiFi", "Yes"),
    ("Key Features", "Device HA Pro", "-"),
    ("Key Features", "Link Aggregation (LAG)", "-"),
    ("Power Requirements", "Power input", "12 V DC, 2.5 A max."),
    ("Power Requirements", "Max. power consumption (watt)", "19"),
    ("Power Requirements", "Heat dissipation (BTU/hr)", "64.83"),
    ("Physical Specifications", "Dimensions (WxDxH)(mm/in.)", "242 x 175 x 36/ 9.53 x 6.89 x 1.42"),
    ("Physical Specifications", "Weight (kg/lb.)", "1.25/2.76"),
    ("Physical Specifications", "Packing Dimensions (WxDxH)(mm/in.)", "394 x 240 x 101/ 15.51 x 9.45 x 3.98"),
    ("Physical Specifications", "Packing Weight (kg/lb.)", "2.25/4.96"),
    ("Physical Specifications", "Included accessories", "Power adapter；Rack mounting kit (optional, by regions)"),
    ("Environmental Specifications", "Operating Temperature", "0°C to 40°C/32°F to 104°F"),
    ("Environmental Specifications", "Operating Humidity", "10% to 90% (non-condensing)"),
    ("Environmental Specifications", "Storage Temperature", "-30°C to 70°C/-22°F to 158°F"),
    ("Environmental Specifications", "Storage Humidity", "10% to 90% (non-condensing)"),
    ("Certifications", "MTBF (hr)", "815,463.9"),
    ("Certifications", "EMC", "FCC Part 15 (Class B), CE EMC (Class B), C-Tick (Class B), BSMI"),
    ("Certifications", "Safety", "LVD (EN60950-1), BSMI"),
])

DDOS_DEFENSE = (
    "Defensa contra ataques de abuso de protocolo Defensa contra Land, Fraggle, Smurf, WinNuke, "
    "Ping de la muerte, ataques de indicador de error de TCP y Teardrop Protección de aplicaciones web "
    "Defensa contra HTTP GET Flood, HTTP POST Flood, HTTP SLOW Header, HTTP SLOW post, HTTPS Flood, "
    "SSL dos/DDoS, WordPress Reflection Amplification, ataques RUDY y LOIC; verificación de validez de paquetes. "
    "Defensa contra ataques de exploración y sniffing Defensa contra ataques de exploración de direcciones y puertos, "
    "y ataques que utilizan paquetes Tracert y opciones IP, como ruta de origen IP, marca de hora y ruta de registro "
    "Protección para aplicaciones DNS Defensa contra inundaciones de consultas DNS, inundaciones de respuestas DNS y "
    "ataques de envenenamiento de caché DNS; límite de origen Defensa contra ataques de tipo red Defensa contra "
    "desbordamiento SYN, desbordamiento SYN-ACK, desbordamiento ACK, desbordamiento FIN, desbordamiento RST, "
    "desbordamiento de fragmentos TCP, desbordamiento UDP, desbordamiento de fragmentos UDP, desbordamiento IP, "
    "desbordamiento ICMP, ataques de desbordamiento de conexión TCP, sockstress, retransmisión TCP y conexión TCP vacía "
    "Protección para aplicaciones SIP Defensa contra los métodos SIP Flood/SIP Flood ataques, incluidos los ataques de "
    "registro, cancelación de registro, autenticación y desbordamiento de llamadas; límite de fuente Defensa contra "
    "ataques de amplificación de reflexión basados en UDP Defensa contra NTP, DNS, SSDP, Chargen, TFTP, SNMP, NetBIOS, "
    "QOTD, Quake Network Protocol, Portmapper, RIPv1 y ataques de amplificación de reflexión del protocolo Steam "
    "Filtro Filtros de paquetes IP, TCP, UDP, ICMP, DNS, SIP y HTTP Filtro basado en la ubicación Bloqueo o límite de "
    "tráfico basado en la dirección IP de origen ubicación Base de datos de firmas de ataque RUDY, slowhttptest, "
    "slowloris, LOIC, AnonCannon, bases de datos de firmas de ataques RefRef, ApacheKill y ApacheBench; actualización "
    "semanal automática de estas bases de datos de firmas Reputación de IP Seguimiento de la mayoría de los 5 millones "
    "de zombis activos y actualización diaria automática de la base de datos de reputación de IP para bloquear "
    "rápidamente los ataques; acceso local reputación de IP aprender a crear reputación de IP dinámica basada en "
    "sesiones de servicio local, reenviar rápidamente el tráfico de acceso al servicio y mejorar las experiencias de los usuarios"
)
AWLINK_DEFENSE = (
    "协议滥用类攻击防护功能： LAND；Fraggle；Smurf；Winnuke；Ping of Death；Tear Drop；TCP Error Flag等攻击。 "
    "Web应用防护功能： HTTP Get Flood；HTTP Post Flood；HTTP Slow Header；HTTP Slow Post；HTTPS Flood；SSL DoS/DDoS；"
    "WordPress反射放大攻击；RUDY；LOIC等，支持报文合法性检查。 扫描窥探型攻击防护功能： 端口扫描；地址扫描；TRACERT控制报文攻击；"
    "IP源站选路选项攻击；IP时间戳选项攻击；IP路由记录选项攻击等。 DNS应用防护功能： DNS Query Flood；DNS Reply Flood；"
    "DNS缓存投毒攻击；支持源限速。 网络型攻击防护功能： SYN Flood；SYN-ACK Flood；ACK Flood；FIN Flood；RST Flood；"
    "TCP Fragment Flood；UDP Flood；UDP Fragment Flood；IP Flood；ICMP Flood；TCP连接耗尽攻击；Sockstress；TCP重传攻击；"
    "TCP空连接攻击。 SIP应用防护功能： SIP Flood/SIP Methods Flood防范，包括：Register Flood，Deregistration Flood，"
    "Authentication Flood，Call Flood，支持源限速。 UDP反射放大攻击防护功能： NTP反射放大；DNS反射放大；SSDP反射放大；"
    "Chargen反射放大；TFTP反射放大；SNMP反射放大；NetBIOS反射放大； QOTD反射放大；Quake Network Protocol反射放大；"
    "Portmapper反射放大；Microsoft SQL Resolution Service 反射放大；RIPv1反射放大；Steam Protocol反射放大。 "
    "过滤器功能： IP报文过滤器；TCP报文过滤器；UDP报文过滤器；ICMP报文过滤器；DNS报文过滤器；SIP报文过滤器；HTTP报文过滤器。 "
    "地理位置过滤功能： 支持基于源IP的地理位置进行阻断、限速。 攻击特征库功能： RUDY，slowhttptest，slowloris，LOIC，"
    "AnonCannon，RefRef，ApacheKill，ApacheBench，支持每周自动更新。 IP信誉功能： 全球最活跃的500万僵尸主机，支持每日自动更新，"
    "快速阻断攻击；支持本地业务访问IP信誉，基于本地业务访问会话建立动态IP信誉，快速转发业务访问流量，提升用户体验。"
)
ASG_D_THROUGH = [
    ("技术规格", "网络行为审计", "识别7300+应用，访问控制精度到应用行为，例如：可区分QQ的登录、收发消息，语音，发文件等行为"),
    ("技术规格", "URL审计", "2000万+级URL特征库，每周自动更新"),
    ("技术规格", "SSL解密", "提供加密网站、加密网站搜索内容、加密邮件解密审计功能"),
    ("技术规格", "用户识别", "支持内置账号、第三方LDAP/Radius/AD域认证、微信认证、钉钉认证、短信认证、Portal认证、APP认证、混合认证等20种认证机制和13种用户同步机制"),
    ("技术规格", "应用控制", "基于用户、用户组、IP、IP组、应用、时间、端口、应用动作、URL、恶意URL等因素，提供灵活的控制策略"),
    ("技术规格", "流量控制", "基于用户、用户组、IP、IP组、应用、时间、端口、链路等维度提供带宽保障、带宽限制、每用户/IP带宽限制、带宽优先级、流量时长、流量总额等带宽调控手段"),
    ("技术规格", "内容过滤", "论坛贴吧、文件、邮件外发内容审计和过滤"),
    ("技术规格", "日志查询", "提供上网内容/文件查询，支持本地导出日志"),
    ("技术规格", "增值营销", "支持应用缓存、广告推送、用户行为画像等营销类功能"),
    ("技术规格", "攻击防护", "防护ARP、端口扫描、FLOOD、异常包、漏洞、缓冲溢出、木马等攻击"),
    ("技术规格", "病毒过滤", "启发式检测，可迅速检出超过百万种病毒"),
    ("技术规格", "安全互联", "提供标准IPSec VPN，支持与同系列产品快速对接IPSec VPN"),
]


def qsg_basis(model, page):
    extra = ""
    if model == "USG2200":
        extra = "页面写了高度 89 mm，没有写 U 或 RU，不补机箱高度，也不改 rack_units。"
    elif model in {"USG40", "USG60"}:
        extra = "没有抄 USG40W 或 USG60W 列。"
    elif model == "USG20-VPN":
        extra = "没有抄 USG20W-VPN 列。"
    return (
        f"合勤官网 Quick Sales Guide Security 2020 PDF 已打开。第 {page} 页系列表 Model 行出现 {model}，只抄 {model} 列。"
        f"字段名保留该页原文脚注记号。{extra}页面没有写 U 或 RU，不补机箱高度，也不改 rack_units。"
        f"PDF 沿用已有附件 {ZYXEL_PDF}，没有覆盖。没有并进其他 USG 型号。"
    )


ROWS = [
    official("SEC-00736", ZYXEL, "USG1100", ZYXEL_QSG, "Zyxel", USG1100, qsg_basis("USG1100", 17), "系列级参数", ZYXEL_PDF),
    official("SEC-00737", ZYXEL, "USG1900", ZYXEL_QSG, "Zyxel", USG1900, qsg_basis("USG1900", 17), "系列级参数", ZYXEL_PDF),
    official("SEC-00738", ZYXEL, "USG20-VPN", ZYXEL_QSG, "Zyxel", USG20VPN, qsg_basis("USG20-VPN", 22), "系列级参数", ZYXEL_PDF),
    official("SEC-00739", ZYXEL, "USG210", ZYXEL_QSG, "Zyxel", USG210, qsg_basis("USG210", 16), "系列级参数", ZYXEL_PDF),
    official("SEC-00740", ZYXEL, "USG2200", ZYXEL_QSG, "Zyxel", USG2200, qsg_basis("USG2200", 17), "系列级参数", ZYXEL_PDF),
    official("SEC-00741", ZYXEL, "USG310", ZYXEL_QSG, "Zyxel", USG310, qsg_basis("USG310", 16), "系列级参数", ZYXEL_PDF),
    official("SEC-00742", ZYXEL, "USG40", ZYXEL_QSG, "Zyxel", USG40, qsg_basis("USG40", 15), "系列级参数", ZYXEL_PDF),
    official("SEC-00743", ZYXEL, "USG60", ZYXEL_QSG, "Zyxel", USG60, qsg_basis("USG60", 15), "系列级参数", ZYXEL_PDF),
    pending("SEC-00744", UNIMAS, "CM-350", UNIMAS_HOME,
            "合众官网首页和产品中心打开后没有 CM-350，也没有硬件规格表。华颖商城列表出现合众 CM-350，但商品标题是其他软件，硬件栏是空的，不能确认是本产品。白皮书型号是 VG-CM-350，不是库内 CM-350。没有并进 CMD-100、DC-390-HS 或 UG-350。整条待核。"),
    pending("SEC-00745", UNIMAS, "CMD-100", UNIMAS_HOME,
            "合众官网打开后没有 CMD-100。检索到的 CMD-100 是钻机、制浆机和电流测量仪，不能确认是本产品。采购页不能当三方规格写入。没有并进 CM-350。整条待核。"),
    pending("SEC-00746", UNIMAS, "DC-390-HS", UNIMAS_HOME,
            "合众官网安全数据交换页打开后没有 DC-390-HS。采购公告只点名型号，不能当三方规格写入。证书页型号是 DC/V5.0。相近页不能确认是本产品。没有并进 DC-350-HS-HN 或 DC-H3000-4601。整条待核。"),
    pending("SEC-00747", UNIMAS, "DC-H3000-4601", UNIMAS_HOME,
            "合众官网打开后没有 DC-H3000-4601。采购报价表出现的是 CM-H3000-4600、CMD-H3000-4100，不是本型号。相近页不能确认是本产品。没有并进 DC-390-HS。整条待核。"),
    pending("SEC-00748", UNIMAS, "VG-350-B", UNIMAS_HOME,
            "合众官网视频安全交换页打开后没有 VG-350-B。证书页型号是 VG/V2.0。相近页不能确认是本产品。没有并进 VG-310-B-HD 或 VG-390-B-HD。整条待核。"),
    pending("SEC-00749", UNIMAS, "SG-360-B-E", UNIMAS_HOME,
            "合众官网打开后没有 SG-360-B-E。证书页型号是 SG/V1.0。相近页不能确认是本产品。整条待核。"),
    pending("SEC-00750", UNIMAS, "DC-350-HS-HN", UNIMAS_HOME,
            "合众官网打开后没有 DC-350-HS-HN。证书页型号是 DC/V5.0。相近页不能确认是本产品。没有并进 DC-390-HS。整条待核。"),
    third(
        "SEC-00751", UNIMAS, "UAS-H3000-4601-H", UAS_MALL, "耐沃商城",
        [
            ("商品参数", "品牌", "杭州合众"),
            ("商品参数", "型号", "UAS-H3000-4601-H"),
            ("商品参数", "机箱", "1U"),
            ("商品参数", "插槽配置", "8"),
            ("商品参数", "整机吞吐率", "800Mbps"),
            ("商品参数", "端口规格", "电口"),
            ("商品参数", "电源", "单电源"),
            ("商品参数", "包装清单", "主机、电源线"),
            ("商品参数", "机箱高度", "1U"),
        ],
        "合众官网打开后没有 UAS-H3000-4601-H 硬件规格表。耐沃商城页打开后型号整串是 UAS-H3000-4601-H，硬件栏可对上。华颖列表只点名该型号，没有硬件栏，没有互相冲突的第二份规格。官网没有该型号规格，按三方写入。页面写了 1U，只写入规格正文机箱高度，不改 rack_units。",
    ),
    pending("SEC-00752", UNIMAS, "UG-350", UNIMAS_HOME,
            "合众官网打开后没有 UG-350。证书页型号是 UG/V4.0。相近页不能确认是本产品。没有并进 CM-350。整条待核。"),
    pending("SEC-00753", UNIMAS, "VG-310-B-HD", UNIMAS_HOME,
            "合众官网打开后没有 VG-310-B-HD。中标公告出现的是 VG-310-HN，不是本型号。采购页不能当三方规格写入。没有并进 VG-350-B 或 VG-390-B-HD。整条待核。"),
    pending("SEC-00754", UNIMAS, "VG-390-B-HD", UNIMAS_HOME,
            "合众官网打开后没有 VG-390-B-HD。证书页型号是 VG/V2.0。相近页不能确认是本产品。没有并进 VG-350-B 或 VG-310-B-HD。整条待核。"),
    pending("SEC-00755", HBTX, "SRJ1507", HBTX_SITE,
            "腾翔官网 tecshield.com 用浏览器打开后，产品服务页有签名验签服务器。签名验签服务器页 https://www.tecshield.com/product/297.html 打开后只有标题和图片，没有 SRJ1507，也没有硬件规格表。河北医科大学第三医院中标公告只点名 SRJ1507，不能当三方规格写入。相近 SRJ1505-G 不能确认是本产品。整条待核。"),
    pending("SEC-00756", BLACK, "V3.5/HD-FW-YS0-C", BLACK_SITE,
            "库内型号带斜杠，已换写法检索 HD-FW-YS0-C、HD-FW-YS0、V3.5/HD-FW-YS0。黑盾官网打开后是产品家族页，没有 YS0-C。商城相近型号是 V3.5/HD-FW-N2-1S0、HD-FW-165-0，不能确认是本产品。采购超市页不能当三方规格写入。整条待核。"),
    pending("SEC-00757", POLY, "BYPASS", POLY_SITE,
            "库内型号保持 BYPASS，没有自行改成别的型号。恒通博联官网分流页打开后是 TC 系列介绍，没有型号 BYPASS 的硬件规格表。产品手册打开后也没有 BYPASS。相近页不能确认是本产品。整条待核。"),
    pending("SEC-00758", POLY, "PI-8040", POLY_SITE,
            "恒通博联官网分流页和产品手册打开后没有 PI-8040。检索到的 PI-8040 是其他软件缺陷编号，不能确认是本产品。相近 TC 系列页不能确认是本产品。整条待核。"),
    pending("SEC-00759", ZDNS, "T5100", ZDNS_SITE,
            "ZDNS 官网现网规格表型号是 T6100、T8100、T9100，没有 T5100。第三方规格书列名是 ZDNS T5100（S），不是库内 T5100。使用说明书点名 ZDNS T5100 前面板，没有该型号硬件规格表。相近页不能确认是本产品。没有并进 ZDNS T5100N、ZDNS T5100Z 或 T7100。整条待核。"),
    pending("SEC-00760", ZDNS, "T7100", ZDNS_SITE,
            "ZDNS 官网现网规格表没有 T7100。第三方规格书列名是 ZDNS T7100（S），不是库内 T7100。使用说明书点名 ZDNS T7100 前面板，没有该型号硬件规格表。相近页不能确认是本产品。没有并进 ZDNS T7100N 或 ZDNS T7100U。整条待核。"),
    pending("SEC-00761", ZDNS, "ZDNS T3100Z", ZDNS_SITE,
            "库内型号保留 ZDNS 前缀。官网和打开过的规格书都没有 ZDNS T3100Z。相近 T5100 页不能确认是本产品。没有并进 T5100。整条待核。"),
    pending("SEC-00762", ZDNS, "ZDNS T5100N", ZDNS_SITE,
            "库内型号保留 ZDNS 前缀。官网和打开过的规格书都没有 ZDNS T5100N。相近 T5100（S）不能确认是本产品。没有并进 T5100。整条待核。"),
    pending("SEC-00763", ZDNS, "ZDNS T5100Z", ZDNS_SITE,
            "库内型号保留 ZDNS 前缀。官网和打开过的规格书都没有 ZDNS T5100Z。相近 T5100（S）不能确认是本产品。没有并进 T5100 或 ZDNS T5100N。整条待核。"),
    pending("SEC-00764", ZDNS, "ZDNS T7100N", ZDNS_SITE,
            "库内型号保留 ZDNS 前缀。官网和打开过的规格书都没有 ZDNS T7100N。相近 T7100（S）不能确认是本产品。没有并进 ZDNS T7100U 或 T7100。整条待核。"),
    pending("SEC-00765", ZDNS, "ZDNS T7100U", ZDNS_SITE,
            "库内型号保留 ZDNS 前缀。官网和打开过的规格书都没有 ZDNS T7100U。相近 T7100（S）不能确认是本产品。没有并进 ZDNS T7100N 或 T7100。整条待核。"),
    pending("SEC-00766", HUACAN, "HC-E3000V", HUACAN_SITE,
            "华璨官网打开后是 E6000、E9000，没有 HC-E3000V。天泰办公列表点名华璨HC-E3000V，没有硬件规格表。新闻点名的是 HC-E3000，不能确认是本产品。整条待核。"),
    pending("SEC-00767", HUAWEI, "AntiDDoS1500", HW_DDOS_CN,
            "华为官网 AntiDDoS 现网页型号是 AntiDDoS1905、AntiDDoS1908。旧系列表型号是 AntiDDoS1520、AntiDDoS1550、AntiDDoS1500-D，没有 AntiDDoS1500。相近页不能确认是本产品。没有并进已有规格的 AntiDDoS1500-D 或 AntiDDoS1520-AC，也没有并进 AntiDDoS1600。整条待核。"),
    pending("SEC-00770", HUAWEI, "AntiDDoS1600", HW_DDOS_CN,
            "华为官网现网页把 AntiDDoS1600 写成系列称呼，硬件型号是 AntiDDoS1905、AntiDDoS1908，没有单独的 AntiDDoS1600 硬件列。没有并进已有规格的 AntiDDoS1650-AC 或 AntiDDoS1680-AC。整条待核。"),
    third(
        "SEC-00773", HUAWEI, "AntiDDoS1820", AWLINK_1820, "广州安网物联",
        [
            ("AntiDDoS1000系列", "型号", "AntiDDoS1820"),
            ("AntiDDoS1000系列", "标准接口", "2×40GE (QSFP+) + 12×10GE (SPF+) + 12×GE(RJ45)"),
            ("AntiDDoS1000系列", "部署模式", "直路部署; 旁路部署(静态引流); 旁路部署(动态引流)"),
            ("AntiDDoS1000系列", "功能形态", "清洗或检测，使用命令行切换"),
            ("AntiDDoS1000系列", "DDoS防护功能", AWLINK_DEFENSE),
        ],
        "华为中文官网现网页型号是 AntiDDoS1905、AntiDDoS1908。墨西哥官网系列表只有 AntiDDoS1825、AntiDDoS1880，没有 AntiDDoS1820。支持页用浏览器打开后能看到 AntiDDoS1820，了解产品和安装升级下没有该型号硬件规格表。维护宝典打开后是维护章节，没有该型号硬件规格表。广州安网物联页打开后系列表出现 AntiDDoS1820，只抄该列和通栏。采购页不能当三方规格写入。没有把 AntiDDoS1825 的尺寸抄过来。官网没有该型号规格，按三方写入。没有并进 AntiDDoS1825 或 AntiDDoS1880。",
    ),
    official(
        "SEC-00774", HUAWEI, "AntiDDoS1825", HW_DDOS_MX, "华为官网",
        [
            ("Especificaciones", "Modelo", "AntiDDoS1825"),
            ("Especificaciones", "Throughput", "Hasta 20 Gbps"),
            ("Especificaciones", "Interfaz de estándares", "2×40GE(QSFP+) + 12×10GE(SPF+) + 16×GE（RJ45）"),
            ("Especificaciones", "Modo de despliegue", "en línea; fuera de línea (defensa estática); fuera de línea (defensa dinámica)"),
            ("Especificaciones", "Función", "Opciones de detección o limpieza"),
            ("Especificaciones", "Alto x ancho x profundidad", "43.6 mm × 442 mm × 420 mm (1U)"),
            ("Especificaciones", "peso", "7.6kg"),
            ("Especificaciones", "Especificaciones de defensa contra DDoS", DDOS_DEFENSE),
            ("Especificaciones", "机箱高度", "1U"),
        ],
        "华为中文官网现网页型号已换成 AntiDDoS1905、AntiDDoS1908。华为墨西哥官网 AntiDDoS1000 页打开后系列表出现 AntiDDoS1825，只抄该列和通栏。页面写了 1U，只写入规格正文机箱高度，不改 rack_units。没有并进 AntiDDoS1820 或 AntiDDoS1880。",
        "系列级参数",
    ),
    official(
        "SEC-00775", HUAWEI, "AntiDDoS1880", HW_DDOS_MX, "华为官网",
        [
            ("Especificaciones", "Modelo", "AntiDDoS1880"),
            ("Especificaciones", "Throughput", "Hasta 80 Gbps"),
            ("Especificaciones", "Interfaz de estándares", "2×100GE (QSFP28) + 2×40GE (QSFP+) + 20×10GE (SFP+)"),
            ("Especificaciones", "Modo de despliegue", "en línea; fuera de línea (defensa estática); fuera de línea (defensa dinámica)"),
            ("Especificaciones", "Función", "Opciones de detección o limpieza"),
            ("Especificaciones", "Alto x ancho x profundidad", "44.4 mm × 442 mm × 600 mm (1U)"),
            ("Especificaciones", "peso", "12kg"),
            ("Especificaciones", "Especificaciones de defensa contra DDoS", DDOS_DEFENSE),
            ("Especificaciones", "机箱高度", "1U"),
        ],
        "华为墨西哥官网 AntiDDoS1000 页打开后系列表出现 AntiDDoS1880，只抄该列和通栏。页面写了 1U，只写入规格正文机箱高度，不改 rack_units。没有并进 AntiDDoS1820 或 AntiDDoS1825。",
        "系列级参数",
    ),
    pending("SEC-00776", HUAWEI, "AntiDDos8030-2019", HW_DDOS_CN,
            "库内大小写保持 AntiDDos8030-2019。华为官网和旧方案页型号是 AntiDDoS8030，不是库内整串。没有并进已有规格的 AntiDDoS8030。相近页不能确认是本产品。整条待核。"),
    pending("SEC-00777", HUAWEI, "eLog", ELOG_LIFE,
            "华为 eLog 生命周期公告打开后产品名是 eLog，没有硬件规格表。公开部件是软件授权。后续 LogAuditor 页是另一产品。相近页不能确认是本产品。整条待核。"),
    pending("SEC-00778", HUAWEI, "UMA", HW_UMA,
            "华为 UMA 官网页打开后型号是 UMA1520F、UMA1550F，旧彩页型号是 UMA1520E、UMA1550E、UMA1500-V，没有单独的库内型号 UMA。相近页不能确认是本产品。整条待核。"),
    official(
        "SEC-00785", HUAWEI, "ASG-D1120", HW_ASG_D, "华为官网",
        [
            ("技术规格", "型号", "ASG-D1120"),
            ("技术规格", "固定业务接口", "4*Combo（光电复用）+10*GE"),
            ("技术规格", "产品形态", "1U"),
            ("技术规格", "硬盘", "1T"),
            *ASG_D_THROUGH,
            ("技术规格", "机箱高度", "1U"),
        ],
        "华为官网 ASG-D 页打开后系列表出现 ASG-D1120。固定业务接口、硬盘抄 ASG-D1120 列。产品形态 1U 是 ASG-D1120、ASG-D1300、ASG-D1500 的合并单元格。其后功能行是通栏。页面写了 1U，只写入规格正文机箱高度，不改 rack_units。没有并进 ASG2050。",
        "系列级参数",
    ),
    pending("SEC-00786", HUAWEI, "ASG2050", ASG2050_SUPPORT,
            "华为 ASG2050 支持页用浏览器打开后是文档列表，没有打开到该型号硬件规格表。Info-Finder 规格查询没有选出该型号。中关村在线 https://detail.zol.com.cn/341/340787/param.shtml 写 4500种应用、6500万URL。ict18 http://www.ict18.com/19.html 写 1200+应用、8500万URL。瑞华基业 http://www.ruihuajiye.com.cn/prod_view.aspx?FId=t3%3A70%3A3&Id=230&TypeId=70 写 6500万URL。两份三方同一栏对不上，整条待核。没有并进 ASG2100、ASG2150、ASG2200、ASG2600 或 ASG2800。"),
    pending("SEC-00787", HUAWEI, "ASG2100", ASG2050_SUPPORT,
            "官网支持页没有打开到 ASG2100 硬件规格表。中关村在线 https://detail.zol.com.cn/341/340788/param.shtml 写 4500种应用、6500万URL。ict18 系列表写 1200+应用、8500万URL。两份三方同一栏对不上，整条待核。没有并进 ASG2050。"),
    pending("SEC-00788", HUAWEI, "ASG2150", ASG2050_SUPPORT,
            "官网支持页没有打开到 ASG2150 硬件规格表。ict18 http://www.ict18.com/asg2150-ac.html 写尺寸 442x420X43.6mm、温度 0~40℃、8500万URL。4gltemall https://www.4gltemall.com/huawei-asg2150-asg2150-ac-application-security-gateway.html 写 Dimensions 43.6 mm x 442 mm x 414 mm、Long term 0°C to 45°C、65,000,000 URLs。两份三方同一栏对不上，整条待核。没有并进 ASG2050 或 ASG2100。"),
    pending("SEC-00789", HUAWEI, "ASG2200", ASG2050_SUPPORT,
            "官网支持页没有打开到 ASG2200 硬件规格表。中关村在线 https://detail.zol.com.cn/internetbehaviour_management/index340790.shtml 写 4500种应用、6500万URL。ict18 系列表写 1200+应用、8500万URL。两份三方同一栏对不上，整条待核。没有并进 ASG2050。"),
    pending("SEC-00790", HUAWEI, "ASG2600", ASG2050_SUPPORT,
            "官网支持页没有打开到 ASG2600 硬件规格表。ict18 http://www.ict18.com/asg2600-ac.html 写重量 9kg、温度 0~40℃、湿度 5%～95%。4gltemall https://www.4gltemall.com/huawei-asg2600-enterprise-class-internet-behavior-management-router.html 写 Weight 8.2 kg / 8.9 kg、Long term 0°C to 45°C、湿度 10% RH to 90% RH。两份三方同一栏对不上，整条待核。没有并进 ASG2050。"),
    pending("SEC-00791", HUAWEI, "ASG2800", ASG2050_SUPPORT,
            "官网支持页没有打开到 ASG2800 硬件规格表。中关村在线 https://detail.zol.com.cn/369/368335/param.shtml 写 4个GE Combo、4个GE、2FIC、442×560×43.6mm、9kg。ict18 系列表硬件栏可对上，但 URL分类写 8500万+。瑞华基业系列表 URL分类写 6500万+。两份三方同一栏对不上，整条待核。没有并进 ASG2050。"),
    pending("SEC-00792", HUAWEI, "ASG5000", "https://www.lianyunsd.com/static/upload/pdf/ASG5000.pdf",
            "打开过的 ASG5000 彩页把 ASG5000 写成系列名，硬件列是 ASG5505 等，没有库内型号 ASG5000。没有并进 ASG5303、ASG5305 或 ASG5310。相近页不能确认是本产品。整条待核。"),
    pending("SEC-00793", HUAWEI, "ASG5303", ASG5303_SUPPORT,
            "华为 ASG5303 支持页用浏览器打开后，了解产品下只有个人数据说明，没有硬件规格表。经销商页写尺寸 279×152×44.4、温度 0°C～45°C、湿度 5%-85%。另一份转载硬件描述写 279mm×152mm×44mm、0℃～40℃、5%RH～95%RH。两份三方同一栏对不上，整条待核。没有并进 ASG5305 或 ASG5310。"),
    pending("SEC-00794", HUAWEI, "ASG5305", ASG5303_SUPPORT,
            "官网支持页没有打开到 ASG5305 硬件规格表。中关村在线写内存 1GB。ict18 写内存 1G、尺寸 279×152×44.4、温度 5℃～40℃。转载硬件描述写内存 DDR3L 2GB、尺寸 279mm×152mm×44mm、温度 0℃～40℃。两份三方同一栏对不上，整条待核。没有并进 ASG5303 或 ASG5310。"),
    pending("SEC-00795", HUAWEI, "ASG5310", ASG5303_SUPPORT,
            "官网支持页没有打开到 ASG5310 硬件规格表。中关村在线写尺寸 440*263*444mm、温度 5~40℃。经销商页写 440×263×44.4、温度 0°C～45°C。转载硬件描述写 440mm×263mm×44mm、0℃～40℃。两份三方同一栏对不上，整条待核。没有并进 ASG5303 或 ASG5305。"),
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
    expected = {"系列级参数": 11, "三方": 2, "待核": 37}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "USG1100" or ROWS[-1]["model"] != "ASG5310":
        raise RuntimeError("models")
    if ROWS[0]["pdf"] != ZYXEL_PDF:
        raise RuntimeError("pdf")
    pdf = ROOT / "data" / "device_specs" / "pdfs" / ZYXEL_PDF
    if not pdf.is_file() or pdf.read_bytes()[:5] != b"%PDF-":
        raise RuntimeError("pdf missing")
    if USG1100[5][1] != "SPI firewall throughput (Mbps)*2":
        raise RuntimeError("footnote")
    if USG20VPN[6][1] != "Max. TCP concurrent sessions*4":
        raise RuntimeError("vpn footnote")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b15_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47898:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47898, True):
        raise RuntimeError("sequence")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47895).first() is not None:
        raise RuntimeError("47895 filled")
    soc = one(db, "SEC-00686")
    if soc.spec_product_id or soc.model != "SOC6000-X7-5330":
        raise RuntimeError(("SEC-00686", soc.spec_product_id, soc.model))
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
    usg110_fields = {
        row.field_name: row.field_value
        for row in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47898).all()
    }
    if usg110_fields.get("SPI firewall throughput (Mbps)*2") != "1,600":
        raise RuntimeError(usg110_fields)
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED + SKIPPED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47898).all()
    }
    before_skip = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.rack_units)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(SKIPPED)).all()
    }
    before_b14 = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00735")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47899
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official_row = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-15",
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
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47911, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    for row in ROWS:
        item = one(db, row["standard_id"])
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
    after_skip = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.rack_units)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(SKIPPED)).all()
    }
    if after_skip != before_skip:
        raise RuntimeError("skipped window changed")
    after_b14 = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00735")).all()
    }
    if after_b14 != before_b14:
        raise RuntimeError("batch 14 changed")
    soc = one(db, "SEC-00686")
    if soc.spec_product_id:
        raise RuntimeError("SEC-00686 changed")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47895).first() is not None:
        raise RuntimeError("47895 filled after")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    spec_591 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47893).one()
    if VPN_ME_ZOL not in (spec_591.page_url or "") or VPN_ME_SUNING not in (spec_591.page_url or ""):
        raise RuntimeError(("47893 page_url after", spec_591.page_url))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47911:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47911:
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
    if detail.cell(701, 2).value != "SEC-00735" or detail.cell(702, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47899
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
            _put(detail, 702 + offset, col, value)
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
    _put(summary, 163, 1, "第十五批 50 条")
    _put(summary, 164, 1, "窗口 SEC-00736 到 SEC-00795，跳过已有规格的 SEC-00768、SEC-00769、SEC-00771、SEC-00772、SEC-00779 到 SEC-00784。")
    _put(summary, 165, 1, "完全匹配")
    _put(summary, 165, 2, counts["完全匹配"])
    _put(summary, 166, 1, "系列级参数")
    _put(summary, 166, 2, counts["系列级参数"])
    _put(summary, 167, 1, "三方")
    _put(summary, 167, 2, counts["三方"])
    _put(summary, 168, 1, "仍未找到")
    _put(summary, 168, 2, counts["仍未找到"])
    _put(summary, 169, 1, "待核")
    _put(summary, 169, 2, counts["待核"])
    _put(summary, 170, 1, "并入别名")
    _put(summary, 170, 2, counts["并入别名"])
    _put(summary, 171, 1, "改名")
    _put(summary, 171, 2, counts["写法偏差改名"])
    _put(summary, 172, 1, "新规格号")
    _put(summary, 172, 2, "47899-47911")
    _put(summary, 173, 1, "明细结束行")
    _put(summary, 173, 2, 751)
    if detail.cell(751, 2).value != "SEC-00795" or detail.cell(752, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00795":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00773":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 751, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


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

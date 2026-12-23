"""安全库第二十七批 50 条补采。窗口 SEC-01352 到 SEC-01401。"""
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
WANTED = [f"SEC-{n:05d}" for n in range(1352, 1402)]
WRITE_IDS = [
    "SEC-01361", "SEC-01362", "SEC-01363", "SEC-01364",
    "SEC-01377", "SEC-01382", "SEC-01386", "SEC-01390",
]
NEW_SPEC_IDS = [47991, 47992, 47993, 47994, 47995, 47996, 47997, 47998]
KEEP_PDFS = [
    "Zyxel_qsg_security_2020.pdf",
    "Huawei_FireHunter6000_sandbox_20251013.pdf",
    "Huawei_NIP_quick_hw_260550.pdf",
    "Huawei_UMA1000_brochure.pdf",
    "Huawei_VSCAN_brochure.pdf",
    "Array_AG_cn_brochure.pdf",
    "Huawei_SVN5600_5800_hw_spec_cn.pdf",
    "Huawei_SVN5600_5800_hw_spec_en.pdf",
    "Colasoft_UPM_Userguide.pdf",
]
NEW_PDFS = [
    "Lenovo_NE10032_lp0609.pdf",
    "Lenovo_NE1072T_lp0607.pdf",
    "NSFOCUS_Security_Products_Hardware_Installation_Guide_202202.pdf",
]
GF6000 = {
    "SEC-00954": 47970,
    "SEC-00959": 47971,
    "SEC-00960": 47972,
    "SEC-00968": 47973,
    "SEC-00969": 47974,
    "SEC-00973": 47975,
    "SEC-00981": 47976,
}
TIPTOP = "利谱/TIPTOP"
LEAGSOFT = "联软/LEAGSOFT"
LENOVO = "联想/Lenovo"
LINKBROAD = "岭博/LinkBroad"
CLOUD6 = "六方云/6Cloud"
NSFOCUS = "绿盟/NSFOCUS"
TIPTOP_HOME = "https://tiptop.com.cn/"
TIPTOP_GAP = "https://www.tiptop.com.cn/prosolutions.php?id=49"
HAVST = "http://www.havst.com.cn/wireless/core4287/459.html"
RISHENG = "http://www.rishengshop.cn/pro_info600.html"
LEAGSOFT_HOME = "https://leagsoft.com/"
LEAGSOFT_EN = "https://www.leagsoft.com/en/"
LEAGSOFT_LV7050 = "https://leagsoft.com/new-detail/560"
LEAGSOFT_LV7500 = "http://webtest.leagsoft.com/client-detail/70"
LEAGSOFT_LV7000 = "https://leagsoft.com/new-detail/569"
LEAGSOFT_LV7200 = "https://leagsoft.com/client-detail/79"
LEAGSOFT_UNACC = "https://leagsoft.com/new-detail/424"
LEAGSOFT_DLP = "https://leagsoft.com/product-detail/100"
LEAGSOFT_EMM = "https://leagsoft.com/product-detail/114"
LP0609 = "https://lenovopress.lenovo.com/lp0609"
LP0607 = "https://lenovopress.lenovo.com/lp0607"
DS0008 = "https://lenovopress.lenovo.com/ds0008"
DS0012 = "https://lenovopress.lenovo.com/ds0012"
LINKBROAD_HOME = "https://www.linkbroad.com/wgjrzfa"
LINKBROAD_KB = "https://link.linkbroad.com/knowledge/"
CLOUD6_IPS = "https://www.6cloudtech.com/portal/index/product/pagename/page_network_sec_defense.html"
CLOUD6_NF = "https://www.6cloudtech.com/portal/index/product/pagename/page_network_sec_nextwall.html"
NSFOCUS_LIFE = "https://www.nsfocus.com.cn/html/6/62/74/"
NSFOCUS_HW = "https://nsfocusglobal.com/wp-content/uploads/2022/02/NSFOCUS-Security-Products-Hardware-Installation-Guide.pdf"
NSFOCUS_HW_2025 = "https://nsfocusglobal.com/wp-content/uploads/2025/05/NSFOCUS-Security-Products-Hardware-Installation-Guide.pdf"
NSFOCUS_ADS_INSTALL = "https://nsfocusglobal.com/wp-content/uploads/2021/08/NSFOCUS-ADS-Installation-Guide-1.pdf"
NSFOCUS_ADS_M = "https://nsfocusglobal.com/wp-content/uploads/2021/08/NSFOCUS-ADS-M-Installation-Guide-R90F00.pdf"
NSFOCUS_DDOS = "https://nsfocusglobal.com/wp-content/uploads/2026/11/On-Premises-DDoS-Defenses-Datasheet-261124.pdf"
NSFOCUS_DAS = "https://www.nsfocus.com.cn/html/2019/208_0911/15.html"
NSFOCUS_BVS = "https://www.nsfocus.com.cn/html/2019/207_0911/14.html"
NSFOCUS_RSAS = "https://nsfocusglobal.com/wp-content/uploads/2025/07/NSFOCUS-RSAS-V6.0R04F04-Installation-Guide.pdf"
ZOL_635C = "https://detail.zol.com.cn/1240/1239636/param.shtml"
ZOL_635C_PAGE = "https://detail.zol.com.cn/application_monitoring/index1239636.shtml"
RS_DEALER = "http://www.e-backup.cn/project/%e7%bb%bf%e7%9b%9frsasnx3-h3000%e8%bf%9c%e7%a8%8b%e5%ae%89%e5%85%a8%e8%af%84%e4%bc%b0%e7%b3%bb%e7%bb%9f-v6-0nsfocus-rsas-v6-0"
PDF_NE10032 = "Lenovo_NE10032_lp0609.pdf"
PDF_NE1072T = "Lenovo_NE1072T_lp0607.pdf"
PDF_NSFOCUS = "NSFOCUS_Security_Products_Hardware_Installation_Guide_202202.pdf"
HD1000_POWER = (
    "Redundant AC power supply\n"
    "1. Input\n"
    "Input voltage range: 100–240 V\n"
    "Input current: 1.5–4 A\n"
    "2. Output\n"
    "Maximum output power: 300 W"
)
BVS_POWER = (
    "Redundant AC power supply\n"
    "1. Input\n"
    "Input voltage range: 100–240 V\n"
    "Input current: 8–5 A\n"
    "2. Output\n"
    "Maximum output power: 350 W\n"
    "Redundant DC power supply\n"
    "1. Input\n"
    "Input voltage range: –36 V to +72 V\n"
    "2. Output\n"
    "Maximum output power: 400 W"
)
NE10032_SHARED = [
    ("Table 1. NE10032 RackSwitch system specifications", "Form factor", "1U rack mount"),
    ("Table 1. NE10032 RackSwitch system specifications", "机箱高度", "1U"),
    ("Table 1. NE10032 RackSwitch system specifications", "Ports", "32x QSFP+/QSFP28 ports"),
    ("Table 1. NE10032 RackSwitch system specifications", "Performance",
     "Non-blocking architecture with wire-speed forwarding of traffic:\n"
     "100% line-rate performance\n"
     "Up to 6.4 Tbps switching throughput\n"
     "As low as 490 ns port-to-port switching latency\n"
     "Up to 2,702 Million packets per second (Mpps) (128-byte packets)\n"
     "Up to 9,216-byte jumbo frames\n"
     "Buffer size: 16 MB"),
    ("Table 1. NE10032 RackSwitch system specifications", "Cooling",
     "Six N+1 redundant hot-swap fans. Rear (non-port side) to front (port side) or front to rear airflow."),
    ("Table 1. NE10032 RackSwitch system specifications", "Power supply",
     "Two load-sharing, redundant hot-swap 770 W AC (100 - 240 V) Platinum power supplies (each power supply has an IEC 320-C14 connector)."),
    ("Table 1. NE10032 RackSwitch system specifications", "Management ports",
     "1x 10/100/1000 Mb Ethernet port (RJ-45); 1x RS-232 port (RJ-45), 1x RS-232 port (Micro-USB Type B); 1x USB 2.0 port (Micro-USB Type A) for additional firmware, log, and configuration files storage."),
    ("Table 1. NE10032 RackSwitch system specifications", "Mean Time Between Failures", "230,018 hours MTBF."),
    ("Table 1. NE10032 RackSwitch system specifications", "Dimensions",
     "Height: 44 mm (1.7 in.); width: 441 mm (17.3 in.); depth: 487 mm (19.2 in.)"),
    ("Table 1. NE10032 RackSwitch system specifications", "Weight", "11.3 kg (24.9 lb)."),
]
NE1072T_SHARED = [
    ("Table 1. NE1072T RackSwitch system specifications", "Form factor", "1U rack mount (Machine Type 7159)"),
    ("Table 1. NE1072T RackSwitch system specifications", "机箱高度", "1U"),
    ("Table 1. NE1072T RackSwitch system specifications", "Ports",
     "48x 10 Gb Ethernet fixed ports (RJ-45)\n6x QSFP+ ports"),
    ("Table 1. NE1072T RackSwitch system specifications", "Performance",
     "Non-blocking architecture with wire-speed forwarding of traffic:\n"
     "100% line-rate performance\n"
     "Up to 1.44 Tbps switching throughput\n"
     "As low as 700 ns (QSFP+) or 2.4 µs (10GBASE-T) port-to-port switching latency\n"
     "Up to 714 Million packets per second (Mpps) (64-byte packets)\n"
     "Up to 9,216-byte jumbo frames\n"
     "Buffer size: 12 MB"),
    ("Table 1. NE1072T RackSwitch system specifications", "Cooling",
     "Five N+1 redundant hot-swap fans. Rear (non-port side) to front (port side) or front to rear airflow."),
    ("Table 1. NE1072T RackSwitch system specifications", "Power supply",
     "Two load-sharing, redundant hot-swap 770 W AC (100 - 240 V) Platinum power supplies (each power supply has an IEC 320-C14 connector)."),
    ("Table 1. NE1072T RackSwitch system specifications", "Management ports",
     "1x 10/100/1000 Mb Ethernet port (RJ-45); 1x RS-232 port (Mini-USB); 1x USB 2.0 port (for additional firmware, log, and configuration files storage)."),
    ("Table 1. NE1072T RackSwitch system specifications", "Mean Time Between Failures", "141,566 hours MTBF."),
    ("Table 1. NE1072T RackSwitch system specifications", "Dimensions",
     "Height: 44 mm (1.7 in.); width: 441 mm (17.3 in.); depth: 487 mm (19.2 in.)"),
    ("Table 1. NE1072T RackSwitch system specifications", "Weight", "11.5 kg (25.4 lb)."),
]


def pending(standard_id, brand, model, basis, url):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def series_row(standard_id, brand, model, fields, basis, url, pdf, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "系列级参数", "new_model": model, "alias": None,
        "url": url, "pdf": pdf, "fields": fields, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


def matched(standard_id, brand, model, fields, basis, url, pdf, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "完全匹配", "new_model": model, "alias": None,
        "url": url, "pdf": pdf, "fields": fields, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


def renamed(standard_id, brand, model, new_model, fields, basis, url, pdf, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "写法偏差改名", "new_model": new_model, "alias": model,
        "url": url, "pdf": pdf, "fields": fields, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


def third(standard_id, brand, model, url, source_name, fields, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "三方", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": fields, "basis": basis,
        "confidence": "低", "source_type": "三方", "source_name": source_name,
    }


def ne10032_fields(description, part, machine, feature):
    return NE10032_SHARED + [
        ("Table 2. NE10032 RackSwitch models", "Description", description),
        ("Table 2. NE10032 RackSwitch models", "Part number", part),
        ("Table 2. NE10032 RackSwitch models", "Machine Type-Model", machine),
        ("Table 2. NE10032 RackSwitch models", "Feature code", feature),
    ]


def ne1072t_fields(description, part, machine, feature):
    return NE1072T_SHARED + [
        ("Table 2. NE1072T RackSwitch models", "Description", description),
        ("Table 2. NE1072T RackSwitch models", "Part number", part),
        ("Table 2. NE1072T RackSwitch models", "Machine Type-Model", machine),
        ("Table 2. NE1072T RackSwitch models", "Feature code", feature),
    ]


D1X_FIELDS = ne10032_fields(
    "Lenovo ThinkSystem NE10032 RackSwitch (Rear to Front)", "7159D1X", "7159-HE1", "AV17",
)
D2X_FIELDS = ne10032_fields(
    "Lenovo ThinkSystem NE10032 RackSwitch (Front to Rear)", "7159D2X", "7159-HE2", "AV18",
)
C1X_FIELDS = ne1072t_fields(
    "Lenovo ThinkSystem NE1072T RackSwitch (Rear to Front)", "7159C1X", "7159-HD5", "AU36",
)
C2X_FIELDS = ne1072t_fields(
    "Lenovo ThinkSystem NE1072T RackSwitch (Front to Rear)", "7159C2X", "7159-HD6", "AU35",
)
HD1000_FIELDS = [
    ("Table 1-1 Hardware parameters of ADS", "Dimensions W*D*H (unit: mm)", "435*450*44"),
    ("Table 1-1 Hardware parameters of ADS", "Power Supply", HD1000_POWER),
    ("Table 1-1 Hardware parameters of ADS", "Weight", "7.5 kg"),
    ("1.1.1.2 ADS NX3-HD1000 (1U)", "机箱高度", "1U"),
]
BVS_FIELDS = [
    ("Table 1-3 Hardware parameters of BVS", "Dimensions W*D*H (unit: mm)", "575*432*88"),
    ("Table 1-3 Hardware parameters of BVS", "Power Supply", BVS_POWER),
    ("Table 1-3 Hardware parameters of BVS", "Weight", "12.6 kg"),
    ("1.1.3.3 BVS NX3-E (2U)", "机箱高度", "2U"),
]
RS_FIELDS = [
    ("详情介绍", "引擎模块",
     "RSNX3-H3000引擎模块-1U，含交流单电源，1 RJ45串口，1 GE管理口，6个10M/100M/1000M自适应以太网电口扫描口，1个接口扩展槽位，标准配置提供1路授权扫描端口"),
    ("详情介绍", "机箱高度", "1U"),
]
DAS635_FIELDS = [
    ("详细参数", "产品类型", "数据库审计"),
    ("详细参数", "主要功能",
     "旁路部署，数据安全管理：加密存放，支持MS Word、Html、EXCEL、PDF格式，行为审计，支持审计ORACLE、SQL Server、MY SQL、DB2、Sybase、Informix、Postgresql等各类主流数据库系统，可扩展支持流量分析、主动审计、应用分析、Web安全等 绿盟数据库审计系统 V5.6"),
    ("详细参数", "存储容量", "2TB"),
    ("详细参数", "端口", "6个千兆电口，2个USB接口，1个扩展插槽"),
    ("详细参数", "抓包速度", "800Mbps"),
    ("详细参数", "入库速度", "1500"),
    ("详细参数", "外形尺寸", "430*390*44mm"),
]
D1X_BASIS = (
    "打开联想官方产品指南 https://lenovopress.lenovo.com/lp0609 和同名 PDF。"
    "Table 2 型号行写出 Lenovo ThinkSystem NE10032 RackSwitch (Rear to Front)，Part number 7159D1X，Machine Type-Model 7159-HE1，Feature code AV17。"
    "库内型号是 NE10032 7159D1X，系列名和订货码要一起对上。Table 1 是 NE10032 通栏系统规格，写明适用于该系列，抄 Form factor、Ports、Performance、Cooling、Power supply、Management ports、Mean Time Between Failures、Dimensions、Weight，并按 Form factor 写出的 1U 写入机箱高度。"
    "只抄 7159D1X 这一行，没有抄 7159D2X。数据表 https://lenovopress.lenovo.com/ds0008 只写出 NE10032，没有写出 7159D1X，没有用它覆盖产品指南。"
    "产品指南 Power supply 写出 770 W，数据表 Power 写出 212W typical / 436W maximum consumption，不是同一栏，没有据此改记待核。"
    "没有并进 NE10032 7159D2X。没有复用库里未挂到设备行的旧规格 26709，也没有改它。没有改 rack_units。"
)
D2X_BASIS = (
    "打开联想官方产品指南 https://lenovopress.lenovo.com/lp0609 和同名 PDF。"
    "Table 2 型号行写出 Lenovo ThinkSystem NE10032 RackSwitch (Front to Rear)，Part number 7159D2X，Machine Type-Model 7159-HE2，Feature code AV18。"
    "库内型号是 NE10032 7159D2X，系列名和订货码要一起对上。Table 1 通栏系统规格适用于该系列，抄同一组通栏字段，并按 Form factor 写出的 1U 写入机箱高度。"
    "只抄 7159D2X 这一行，没有抄 7159D1X。数据表 https://lenovopress.lenovo.com/ds0008 没有写出 7159D2X，没有用它覆盖产品指南。"
    "没有并进 NE10032 7159D1X。没有复用库里未挂到设备行的旧规格 26710，也没有改它。没有改 rack_units。"
)
C1X_BASIS = (
    "打开联想官方产品指南 https://lenovopress.lenovo.com/lp0607 和同名 PDF。"
    "Table 2 型号行写出 Lenovo ThinkSystem NE1072T RackSwitch (Rear to Front)，Part number 7159C1X，Machine Type-Model 7159-HD5，Feature code AU36。"
    "库内型号是 NE1072T 7159C1X，系列名和订货码要一起对上。Table 1 是 NE1072T 通栏系统规格，抄 Form factor、Ports、Performance、Cooling、Power supply、Management ports、Mean Time Between Failures、Dimensions、Weight，并按 Form factor 写出的 1U 写入机箱高度。"
    "只抄 7159C1X 这一行，没有抄 7159C2X。数据表 https://lenovopress.lenovo.com/ds0012 只写出 NE1072T，没有写出 7159C1X，没有用它覆盖产品指南。"
    "没有并进 NE1072T 7159C2X。没有复用库里未挂到设备行的旧规格 26711 或 18185，也没有改它们。没有改 rack_units。"
)
C2X_BASIS = (
    "打开联想官方产品指南 https://lenovopress.lenovo.com/lp0607 和同名 PDF。"
    "Table 2 型号行写出 Lenovo ThinkSystem NE1072T RackSwitch (Front to Rear)，Part number 7159C2X，Machine Type-Model 7159-HD6，Feature code AU35。"
    "库内型号是 NE1072T 7159C2X，系列名和订货码要一起对上。Table 1 通栏系统规格适用于该系列，抄同一组通栏字段，并按 Form factor 写出的 1U 写入机箱高度。"
    "只抄 7159C2X 这一行，没有抄 7159C1X。数据表 https://lenovopress.lenovo.com/ds0012 没有写出 7159C2X，没有用它覆盖产品指南。"
    "没有并进 NE1072T 7159C1X。没有复用库里未挂到设备行的旧规格 26712，也没有改它。没有改 rack_units。"
)
HD1000_BASIS = (
    "打开绿盟官方硬件安装指南 https://nsfocusglobal.com/wp-content/uploads/2022/02/NSFOCUS-Security-Products-Hardware-Installation-Guide.pdf 。"
    "Table 1-1 型号列写出 ADS NX3-HD1000，Dimensions W*D*H (unit: mm) 435*450*44，Power Supply 为 Redundant AC power supply，Input voltage range: 100–240 V，Input current: 1.5–4 A，Maximum output power: 300 W，Weight 7.5 kg。"
    "章节标题写出 ADS NX3-HD1000 (1U)，机箱高度按原文写入 1U。"
    "库内型号 ADSNX3-HD1000 少了空格，属于写法偏差。按官方参数页型号改成 ADS NX3-HD1000，原型号追加到别名。"
    "2025 年同名安装指南同一栏尺寸、重量和冗余交流电源对得上。官方 On-Premises DDoS 数据表没有写出 HD1000，没有同一栏可对。"
    "没有抄 ADS NX3-HD2500 或 ADS NX5-HD4500。没有复用库里未挂到设备行的旧规格，也没有改它们。没有改 rack_units。"
)
BVS_BASIS = (
    "打开绿盟官方硬件安装指南 https://nsfocusglobal.com/wp-content/uploads/2022/02/NSFOCUS-Security-Products-Hardware-Installation-Guide.pdf 。"
    "Table 1-3 型号列写出 BVS NX3-E，与库内型号完全一致。Dimensions W*D*H (unit: mm) 575*432*88，Weight 12.6 kg。"
    "Power Supply 写出 Redundant AC power supply，Input voltage range: 100–240 V，Input current: 8–5 A，Maximum output power: 350 W；Redundant DC power supply，Input voltage range: –36 V to +72 V，Maximum output power: 400 W。"
    "章节标题写出 BVS NX3-E (2U)，机箱高度按原文写入 2U。"
    "2025 年同名安装指南同一栏尺寸和重量对得上。中文官网 BVS 页没有写出硬件型号表，没有用它覆盖安装指南。"
    "没有抄 BVS NX3-S 或 BVS NX3-P。没有并进 BVSNX3-DW1330。没有复用库里未挂到设备行的旧规格，也没有改它们。没有改 rack_units。"
)
RS_BASIS = (
    "打开绿盟中文官网、英文官网和官方 RSAS 安装指南 https://nsfocusglobal.com/wp-content/uploads/2025/07/NSFOCUS-RSAS-V6.0R04F04-Installation-Guide.pdf 。"
    "官方安装指南写出 RSAS NX3-P、RSAS NX3-A、RSAS NX3-X、RSAS NX3-S、RSAS NX3-HHA、RSAS NX3-E，没有写出 RSNX3-H3000。"
    "官网没有该型号规格后，打开经销商页 http://www.e-backup.cn/project/%e7%bb%bf%e7%9b%9frsasnx3-h3000%e8%bf%9c%e7%a8%8b%e5%ae%89%e5%85%a8%e8%af%84%e4%bc%b0%e7%b3%bb%e7%bb%9f-v6-0nsfocus-rsas-v6-0 。"
    "正文写出 RSNX3-H3000引擎模块-1U，含交流单电源，1 RJ45串口，1 GE管理口，6个10M/100M/1000M自适应以太网电口扫描口，1个接口扩展槽位，标准配置提供1路授权扫描端口。"
    "按三方写入，标低置信。机箱高度按原文 1U 写入规格正文。没有把官方 RSAS NX3-HHA 或 RSNX3-X-C 的参数抄过来。没有按三方页改名。没有改 rack_units。"
)
DAS635_BASIS = (
    "打开绿盟官网数据库审计页 https://www.nsfocus.com.cn/html/2019/208_0911/15.html 和英文官网硬件安装指南。页面没有写出 DASNX3-635C。"
    "官网没有该型号规格后，打开中关村在线参数页 https://detail.zol.com.cn/1240/1239636/param.shtml 和商品页 https://detail.zol.com.cn/application_monitoring/index1239636.shtml 。"
    "两页都写出绿盟科技DASNX3-635C。产品类型 数据库审计；存储容量 2TB；端口 6个千兆电口，2个USB接口，1个扩展插槽；抓包速度 800Mbps；入库速度 1500；外形尺寸 430*390*44mm。"
    "按三方写入，标低置信。外形尺寸没有单独写出 U，没有把 44mm 换算成机箱高度，也没有改 rack_units。"
    "没有抄 DASNX3-E600C、DASNX3-850C-C 或 DASNX3-E600C-C-BL。采购页没有当三方规格写入。"
)
TIPTOP_COMMA = (
    "打开利谱官网首页 https://tiptop.com.cn/ 和通用型网闸页 https://www.tiptop.com.cn/prosolutions.php?id=49 。"
    "页面没有写出 {model}，也没有写出把逗号换成点、空格或去掉 BT 后的写法。"
    "华维数通页 http://www.havst.com.cn/wireless/core4287/459.html 写出 ZPTP209GL26F4,FT-E 等相近编码，没有写出 {model}。"
    "日盛商城页写出 TP209/V2.0（千兆高端型号），没有写出库内整串。采购公告和采购页不能当三方规格写入。"
    "带逗号的型号换写法再查后仍没有对上该整串。有相近页但不能确认是同一个产品，记待核。"
    "没有把相近 ZPTP209 或 TP209 的参数抄过来，也没有把逗号拆成两条。没有并进 ZPTP209GL13,BT。"
)
ZPTP61_BASIS = (
    "打开利谱官网首页 https://tiptop.com.cn/ 和第二代防火墙相关页。页面没有写出 ZPTP61A4。"
    "经销商和卖场检索没有打开到写出 ZPTP61A4 整串的规格正文。采购公告写出该型号，但不能当三方规格写入。"
    "有相近 TP209 或第二代防火墙页，但不能确认是同一个产品，记待核。没有并进 ZPTP209。没有抄相近编码参数。"
)
LEAG_BASIS = (
    "打开联软官网 {url} 和英文官网 https://www.leagsoft.com/en/ 。"
    "中文官网新闻或案例页可能写出 {seen}，没有写出该型号的硬件规格表。"
    "英文官网产品名是 UniNAC、UniDLP、UniEMM 等系列名，没有写出库内型号整串。"
    "经销商页若写出型号，也没有可核对的硬件规格表。有相近系列页但不能确认是同一个产品的硬件规格，记待核。"
    "没有把 LV7000、UniDLP、UniEMM 或 UNACC5000 的系列参数抄到这一行。没有和兄弟型号互并。"
)
LINK_BASIS = (
    "用浏览器打开岭博官网网关页 https://www.linkbroad.com/wgjrzfa 和知识库 https://link.linkbroad.com/knowledge/ 。"
    "页面没有写出 LinkBroad Gateway YunGW 2100，也没有写出 YunGW 2100。"
    "海关提单和第三方介绍页不是经销商、卖场或百科规格页，没有写入。有相近 YunGW 页但不能确认是同一个产品，记待核。"
    "没有抄 YunGW2200 或其他系列页参数。"
)
CLOUD6_BASIS = (
    "打开六方云官网 {url} 。页面写出 {series} 系列，没有写出 {model}。"
    "第三方产品页也只写出系列名，没有写出库内整串。有相近系列页但不能确认是同一个产品，记待核。"
    "没有把系列页参数抄到这一行。没有并进 {other}。"
)
NS_NEAR = (
    "打开绿盟中文官网、英文官网和官方 PDF。"
    "{opened}"
    "页面没有写出库内型号 {model} 整串。{nearby}"
    "有相近页但不能确认是同一个产品，记待核。没有把系列页或兄弟型号列抄到这一行。没有和 {other} 互并。"
)
HD2500_BASIS = (
    "打开绿盟官方硬件安装指南 https://nsfocusglobal.com/wp-content/uploads/2022/02/NSFOCUS-Security-Products-Hardware-Installation-Guide.pdf ，"
    "Table 1-1 写出 ADS NX3-HD2500，Dimensions 435*560*44，Weight 8.65 kg，章节标题写 1U。"
    "打开官方 ADS 安装指南 https://nsfocusglobal.com/wp-content/uploads/2021/08/NSFOCUS-ADS-Installation-Guide-1.pdf ，"
    "Table 1-13 写出 ADS NX3-HD2500，Weight 13.1 kg，Height 88 mm (2U)。"
    "打开官方数据表 https://nsfocusglobal.com/wp-content/uploads/2026/11/On-Premises-DDoS-Defenses-Datasheet-261124.pdf ，"
    "型号列写出 ADSNX3-HD2500，Weight 21.2 lbs (9.6 kg)，Dimensions 17.13”x22”x1.7” 1RU。"
    "三份官网同一栏重量和高度对不上，整条待核。没有只挑其中一份写入。没有改名。没有并进 ADSNX3-HD1000。"
)
SERIES_ONLY = (
    "库内型号 {model} 只是系列名。打开绿盟官网和官方安装指南、数据表，页面写出多个具体型号，没有把系列页参数抄到这一行。"
    "只写出系列名而没有写出可单独对应的硬件列，记待核。"
)

ROWS = [
    pending("SEC-01352", TIPTOP, "ZPTP209GL15,BT", TIPTOP_COMMA.format(model="ZPTP209GL15,BT"), TIPTOP_HOME),
    pending("SEC-01353", TIPTOP, "ZPTP209GL26F2,BT", TIPTOP_COMMA.format(model="ZPTP209GL26F2,BT"), TIPTOP_HOME),
    pending("SEC-01354", TIPTOP, "ZPTP61A4", ZPTP61_BASIS, TIPTOP_HOME),
    pending("SEC-01355", LEAGSOFT, "LV-7050", LEAG_BASIS.format(url=LEAGSOFT_LV7050, seen="LV-7050"), LEAGSOFT_LV7050),
    pending("SEC-01356", LEAGSOFT, "LV-7200", LEAG_BASIS.format(url=LEAGSOFT_LV7200, seen="LV7200"), LEAGSOFT_LV7200),
    pending("SEC-01357", LEAGSOFT, "LV-7500", LEAG_BASIS.format(url=LEAGSOFT_LV7500, seen="LV7500"), LEAGSOFT_LV7500),
    pending("SEC-01358", LEAGSOFT, "NDLP-2529", LEAG_BASIS.format(url=LEAGSOFT_DLP, seen="UniDLP"), LEAGSOFT_DLP),
    pending("SEC-01359", LEAGSOFT, "UEMM-3100", LEAG_BASIS.format(url=LEAGSOFT_EMM, seen="UniEMM"), LEAGSOFT_EMM),
    pending("SEC-01360", LEAGSOFT, "UNACC-5500", LEAG_BASIS.format(url=LEAGSOFT_UNACC, seen="UNACC5000"), LEAGSOFT_UNACC),
    series_row("SEC-01361", LENOVO, "NE10032 7159D1X", D1X_FIELDS, D1X_BASIS, LP0609, PDF_NE10032, "联想官方产品指南"),
    series_row("SEC-01362", LENOVO, "NE10032 7159D2X", D2X_FIELDS, D2X_BASIS, LP0609, PDF_NE10032, "联想官方产品指南"),
    series_row("SEC-01363", LENOVO, "NE1072T 7159C1X", C1X_FIELDS, C1X_BASIS, LP0607, PDF_NE1072T, "联想官方产品指南"),
    series_row("SEC-01364", LENOVO, "NE1072T 7159C2X", C2X_FIELDS, C2X_BASIS, LP0607, PDF_NE1072T, "联想官方产品指南"),
    pending("SEC-01365", LINKBROAD, "LinkBroad Gateway YunGW 2100", LINK_BASIS, LINKBROAD_HOME),
    pending("SEC-01366", CLOUD6, "NSec-IPS3000", CLOUD6_BASIS.format(url=CLOUD6_IPS, series="NSec-IPS", model="NSec-IPS3000", other="NSec-NF3000"), CLOUD6_IPS),
    pending("SEC-01367", CLOUD6, "NSec-NF3000", CLOUD6_BASIS.format(url=CLOUD6_NF, series="NSec-NF", model="NSec-NF3000", other="NSec-IPS3000"), CLOUD6_NF),
    pending("SEC-01368", NSFOCUS, "ADS 1200A", NS_NEAR.format(opened="生命周期公告写出 ADS NX3-1200A，没有写出 ADS 1200A。", model="ADS 1200A", nearby="相近写法多了 NX3，不能确认是同一个产品。", other="ADS 1600A"), NSFOCUS_LIFE),
    pending("SEC-01369", NSFOCUS, "ADS 1600A", NS_NEAR.format(opened="生命周期公告写出 ADS NX3-1600A，没有写出 ADS 1600A。", model="ADS 1600A", nearby="相近写法多了 NX3，不能确认是同一个产品。", other="ADS 1200A"), NSFOCUS_LIFE),
    pending("SEC-01370", NSFOCUS, "ADS 200A", NS_NEAR.format(opened="生命周期公告写出 ICEYE 200A，没有写出 ADS 200A。", model="ADS 200A", nearby="相近页是 ICEYE 200A，不能确认是同一个产品。", other="ADS 600A"), NSFOCUS_LIFE),
    pending("SEC-01371", NSFOCUS, "ADS 4000A", NS_NEAR.format(opened="生命周期公告标题写出 ADS 4000A，但只有下市通告，没有硬件规格表。", model="ADS 4000A", nearby="安装指南写出 ADS NX5 4000 series，没有写出 ADS 4000A。", other="ADS NX3 Series"), NSFOCUS_LIFE),
    pending("SEC-01372", NSFOCUS, "ADS 600A", NS_NEAR.format(opened="生命周期公告写出 ICEYE 600A，ADS M 安装指南写出 ADS NX3-M 600A，没有写出 ADS 600A。", model="ADS 600A", nearby="相近写法不能确认是同一个产品。", other="ADS M600A"), NSFOCUS_LIFE),
    pending("SEC-01373", NSFOCUS, "ADS M1600A", NS_NEAR.format(opened="ADS M 安装指南写出 ADS NX3-M 1600A，没有写出 ADS M1600A。", model="ADS M1600A", nearby="官方写法多了 NX3 和空格，超出空格、连字符或大小写偏差，不能改名。", other="ADS M600A"), NSFOCUS_ADS_M),
    pending("SEC-01374", NSFOCUS, "ADS M600A", NS_NEAR.format(opened="ADS M 安装指南写出 ADS NX3-M 600A，没有写出 ADS M600A。", model="ADS M600A", nearby="官方写法多了 NX3 和空格，超出空格、连字符或大小写偏差，不能改名。", other="ADS M1600A"), NSFOCUS_ADS_M),
    pending("SEC-01375", NSFOCUS, "ADS NX3 Series", SERIES_ONLY.format(model="ADS NX3 Series"), NSFOCUS_HW),
    pending("SEC-01376", NSFOCUS, "ADS NX3-H3600", NS_NEAR.format(opened="官方安装指南和数据表没有写出 ADS NX3-H3600。", model="ADS NX3-H3600", nearby="相近页是 ADS NX3 其他型号。", other="RSNX3-H3000"), NSFOCUS_HW),
    third("SEC-01377", NSFOCUS, "RSNX3-H3000", RS_DEALER, "广州铭冠信息科技有限公司", RS_FIELDS, RS_BASIS),
    pending("SEC-01378", NSFOCUS, "ADSNX3-800E-C", NS_NEAR.format(opened="官方安装指南写出 ADS NX3-800E，没有写出 ADSNX3-800E-C。", model="ADSNX3-800E-C", nearby="多了 -C 后缀，不能确认是同一个产品。", other="ADS NX3 Series"), NSFOCUS_HW),
    pending("SEC-01379", NSFOCUS, "ADSNX3-FA1152", NS_NEAR.format(opened="官方安装指南和数据表没有写出 ADSNX3-FA1152。", model="ADSNX3-FA1152", nearby="相近页是 ADS NX3 其他型号。", other="ADSNX3-FA1350"), NSFOCUS_HW),
    pending("SEC-01380", NSFOCUS, "ADSNX3-FA1350", NS_NEAR.format(opened="官方安装指南和数据表没有写出 ADSNX3-FA1350。", model="ADSNX3-FA1350", nearby="相近页是 ADS NX3 其他型号。", other="ADSNX3-FA1150 或 ADSNX3-FA1650"), NSFOCUS_HW),
    pending("SEC-01381", NSFOCUS, "ADSNX3-FA1650", NS_NEAR.format(opened="官方安装指南和数据表没有写出 ADSNX3-FA1650。", model="ADSNX3-FA1650", nearby="相近页是 ADS NX3 其他型号。", other="ADSNX3-FA1350"), NSFOCUS_HW),
    renamed("SEC-01382", NSFOCUS, "ADSNX3-HD1000", "ADS NX3-HD1000", HD1000_FIELDS, HD1000_BASIS, NSFOCUS_HW, PDF_NSFOCUS, "绿盟官方硬件安装指南"),
    pending("SEC-01383", NSFOCUS, "ADSNX3-HD2500", HD2500_BASIS, NSFOCUS_HW),
    pending("SEC-01384", NSFOCUS, "ADSNX5-FA3200", NS_NEAR.format(opened="官方安装指南和数据表没有写出 ADSNX5-FA3200。", model="ADSNX5-FA3200", nearby="相近页是 ADS NX5 其他型号。", other="ADSNX5-HD6500-GP"), NSFOCUS_HW),
    pending("SEC-01385", NSFOCUS, "ADSNX5-HD6500-GP", NS_NEAR.format(opened="官方安装指南写出 ADS NX5-HD6500，数据表写出 ADSNX5-HD6500，没有写出 ADSNX5-HD6500-GP。", model="ADSNX5-HD6500-GP", nearby="多了 -GP 后缀，不能确认是同一个产品。", other="ADSNX5-FA3200"), NSFOCUS_HW),
    matched("SEC-01386", NSFOCUS, "BVS NX3-E", BVS_FIELDS, BVS_BASIS, NSFOCUS_HW, PDF_NSFOCUS, "绿盟官方硬件安装指南"),
    pending("SEC-01387", NSFOCUS, "BVSNX3-DW1330", NS_NEAR.format(opened="官方安装指南写出 BVS NX3-P、BVS NX3-S、BVS NX3-E，没有写出 BVSNX3-DW1330。", model="BVSNX3-DW1330", nearby="相近页是 BVS NX3 其他型号。", other="BVSNX3-DW5230"), NSFOCUS_HW),
    pending("SEC-01388", NSFOCUS, "BVSNX3-DW5230", NS_NEAR.format(opened="官方安装指南没有写出 BVSNX3-DW5230。", model="BVSNX3-DW5230", nearby="相近页是 BVS NX3 其他型号。", other="BVSNX3-DW1330"), NSFOCUS_HW),
    pending("SEC-01389", NSFOCUS, "BVSNX3-DW6000", NS_NEAR.format(opened="官方安装指南没有写出 BVSNX3-DW6000。", model="BVSNX3-DW6000", nearby="相近页是 BVS NX3 其他型号。", other="BVSNX3-DW5230"), NSFOCUS_HW),
    third("SEC-01390", NSFOCUS, "DASNX3-635C", ZOL_635C, "中关村在线", DAS635_FIELDS, DAS635_BASIS),
    pending("SEC-01391", NSFOCUS, "DASNX3-E3000C", NS_NEAR.format(opened="官网 DAS 页没有写出 DASNX3-E3000C。经销商页写出该型号，但没有硬件规格表。", model="DASNX3-E3000C", nearby="相近页是 DAS 系列介绍。", other="DASNX3-E2000C"), NSFOCUS_DAS),
    pending("SEC-01392", NSFOCUS, "DASNX5-E4000C-GP", NS_NEAR.format(opened="官网 DAS 页没有写出 DASNX5-E4000C-GP。", model="DASNX5-E4000C-GP", nearby="相近页是 DASNX5-E4000C，多了 -GP。", other="DASNX5-WZ3100"), NSFOCUS_DAS),
    pending("SEC-01393", NSFOCUS, "DASNX3-E2000C", NS_NEAR.format(opened="官网 DAS 页没有写出 DASNX3-E2000C。经销商页写出该型号，但没有硬件规格表。选型库引用的是湖北省政府采购网上商城商品页，采购页不能当三方规格写入。", model="DASNX3-E2000C", nearby="相近页是 DAS 系列介绍。", other="DASNX3-E3000C"), NSFOCUS_DAS),
    pending("SEC-01394", NSFOCUS, "DASNX3-E600C", NS_NEAR.format(opened="官网 DAS 页没有写出 DASNX3-E600C。中关村在线写出 DASNX3-E600C-C-BL，没有写出 DASNX3-E600C。经销商页写出该型号，但没有硬件规格表。", model="DASNX3-E600C", nearby="相近编码多了后缀，不能确认是同一个产品。", other="DASNX3-E2000C"), NSFOCUS_DAS),
    pending("SEC-01395", NSFOCUS, "DASNX3-FW-ZX1000", NS_NEAR.format(opened="官网 DAS-FW 页没有写出 DASNX3-FW-ZX1000。", model="DASNX3-FW-ZX1000", nearby="相近页是 DAS-FW 系列介绍。", other="DASNX3-FW-ZX2100"), "https://www.nsfocus.com.cn/html/2022/208_0510/162.html"),
    pending("SEC-01396", NSFOCUS, "DASNX3-FW-ZX2100", NS_NEAR.format(opened="官网 DAS-FW 页没有写出 DASNX3-FW-ZX2100。", model="DASNX3-FW-ZX2100", nearby="相近页是 DAS-FW 系列介绍。", other="DASNX3-FW-ZX1000"), "https://www.nsfocus.com.cn/html/2022/208_0510/162.html"),
    pending("SEC-01397", NSFOCUS, "DASNX3-WZ1300", NS_NEAR.format(opened="官网没有写出 DASNX3-WZ1300。", model="DASNX3-WZ1300", nearby="相近页是 DAS 系列介绍。", other="DASNX3-WZ2200"), NSFOCUS_DAS),
    pending("SEC-01398", NSFOCUS, "DASNX3-WZ2200", NS_NEAR.format(opened="官网没有写出 DASNX3-WZ2200。", model="DASNX3-WZ2200", nearby="相近页是 DAS 系列介绍。", other="DASNX3-WZ1300"), NSFOCUS_DAS),
    pending("SEC-01399", NSFOCUS, "DASNX5-FW-ZX3300", NS_NEAR.format(opened="官网 DAS-FW 页没有写出 DASNX5-FW-ZX3300。", model="DASNX5-FW-ZX3300", nearby="相近页是 DAS-FW 系列介绍。", other="DASNX5-WZ3100"), "https://www.nsfocus.com.cn/html/2022/208_0510/162.html"),
    pending("SEC-01400", NSFOCUS, "DASNX5-WZ3100", NS_NEAR.format(opened="官网没有写出 DASNX5-WZ3100。卖场页只写出商品名和价格，没有硬件规格表。", model="DASNX5-WZ3100", nearby="相近页是 DAS 系列介绍。", other="DASNX5-FW-ZX3300"), NSFOCUS_DAS),
    pending("SEC-01401", NSFOCUS, "ESP", SERIES_ONLY.format(model="ESP") + "官方安装指南写出 ESPC 系列，没有写出 ESP。", NSFOCUS_HW),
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
    if counts != {"待核": 42, "系列级参数": 4, "三方": 2, "写法偏差改名": 1, "完全匹配": 1}:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "ZPTP209GL15,BT" or ROWS[-1]["model"] != "ESP":
        raise RuntimeError("models")
    comma = next(row for row in ROWS if row["standard_id"] == "SEC-01352")
    if comma["model"] != "ZPTP209GL15,BT" or comma["fields"]:
        raise RuntimeError("comma model split or wrote")
    hd2500 = next(row for row in ROWS if row["standard_id"] == "SEC-01383")
    if hd2500["fields"] or hd2500["new_model"] != "ADSNX3-HD2500":
        raise RuntimeError("HD2500 wrote or renamed")
    series = next(row for row in ROWS if row["standard_id"] == "SEC-01375")
    if series["fields"]:
        raise RuntimeError("series copied")
    for row in ROWS:
        if row["disposition"] in {"待核", "仍未找到"} and (row["new_model"] != row["model"] or row["alias"] or row["fields"]):
            raise RuntimeError(("pending changed", row["standard_id"]))


def check_pdfs() -> None:
    main_dir = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
    work_dir = ROOT / "data" / "device_specs" / "pdfs"
    for name in KEEP_PDFS + NEW_PDFS:
        for folder in (main_dir, work_dir):
            path = folder / name
            if not path.is_file() or path.read_bytes()[:5] != b"%PDF-":
                raise RuntimeError(("pdf", folder, name))


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b27_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    check_pdfs()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47990:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47990, True):
        raise RuntimeError("sequence")
    for missing_id in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing_id).first() is not None:
            raise RuntimeError(missing_id)
    for spec_id, model, field_count in (
        (47985, "TQ-2000-B280", 5), (47986, "TQ-2000-C300", 4),
        (47987, "TQ-2000-D600", 4), (47988, "TQ-2000-E800", 4),
        (47989, "TQ-2000-E850", 4), (47990, "LX-2003C", 10),
    ):
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.model != model or product.field_count != field_count:
            raise RuntimeError((spec_id, product.model, product.field_count))
    for spec_id, model in (
        (23916, "2000-D600"), (23928, "2000-E800"), (23940, "2000-E850"),
        (26515, "LX-1000T8"), (26517, "LX-2003C"),
    ):
        old = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if old.model != model:
            raise RuntimeError(("old spec", spec_id, old.model))
        if db.query(SecurityDevice).filter(SecurityDevice.spec_product_id == spec_id).first() is not None:
            raise RuntimeError(("old spec attached", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for standard_id, spec_id in GF6000.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError((standard_id, spec_id))
    if one(db, "SEC-01282").model != "TQ-2000-B280" or one(db, "SEC-01282").spec_product_id != 47985:
        raise RuntimeError("B280")
    if one(db, "SEC-01294").model != "TQ-2000-C300" or one(db, "SEC-01294").spec_product_id != 47986:
        raise RuntimeError("C300")
    if one(db, "SEC-01306").spec_product_id != 47987 or one(db, "SEC-01318").spec_product_id != 47988:
        raise RuntimeError("batch26 d600 e800")
    if one(db, "SEC-01330").spec_product_id != 47989 or one(db, "SEC-01347").spec_product_id != 47990:
        raise RuntimeError("batch26 e850 lx")
    if one(db, "SEC-01351").model != "ZPTP209GL13,BT" or one(db, "SEC-01351").spec_product_id:
        raise RuntimeError("batch26 tiptop")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47990).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01351")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47991
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official_row = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-27",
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
        item.model = row["new_model"]
        if row["alias"]:
            item.alias = row["alias"] if not item.alias else f"{item.alias};{row['alias']}"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47998, true)"))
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
            if item.spec_product_id is None or item.spec_match_method != row["disposition"]:
                raise RuntimeError(("missing spec", row["standard_id"]))
            if row["alias"] and item.alias != row["alias"]:
                raise RuntimeError(("alias", row["standard_id"], item.alias))
            if not row["alias"] and item.alias:
                raise RuntimeError(("unexpected alias", row["standard_id"], item.alias))
        elif item.spec_product_id or item.alias:
            raise RuntimeError(("unexpected spec", row["standard_id"], item.spec_product_id, item.alias))
    if one(db, "SEC-01361").spec_product_id == one(db, "SEC-01362").spec_product_id:
        raise RuntimeError("shared D1X D2X spec")
    if one(db, "SEC-01363").spec_product_id == one(db, "SEC-01364").spec_product_id:
        raise RuntimeError("shared C1X C2X spec")
    if one(db, "SEC-01352").model != "ZPTP209GL15,BT" or one(db, "SEC-01353").model != "ZPTP209GL26F2,BT":
        raise RuntimeError("comma renamed")
    if one(db, "SEC-01382").model != "ADS NX3-HD1000" or one(db, "SEC-01382").alias != "ADSNX3-HD1000":
        raise RuntimeError("HD1000 rename")
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01351")).all()
    }
    if after_prior != before_prior:
        raise RuntimeError("prior batches changed")
    for missing_id in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing_id).first() is not None:
            raise RuntimeError(("filled", missing_id))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47998:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47998:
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
    if detail.cell(1301, 2).value != "SEC-01351" or detail.cell(1302, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(296, 2).value != 1301:
        raise RuntimeError("summary start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}

    def next_row(ws):
        row = ws.max_row
        while row > 1 and not ws.cell(row, 2).value:
            row -= 1
        return row + 1

    pending_row = next_row(pending_ws)
    param_row = next_row(params)
    third_row = next_row(third_ws)
    new_spec_ids = []
    next_id = 47991
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        if written:
            summary_text = "；".join(f"{name} {value.replace(chr(10), ' ')}" for _, name, value in row["fields"][:4])
            new_spec_ids.append(next_id)
            next_id += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            row["confidence"], row["source_type"], row["source_name"],
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 1302 + offset, col, value)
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
    _put(summary, 297, 1, "第二十七批 50 条")
    _put(summary, 298, 1, "窗口 SEC-01352 到 SEC-01401。")
    _put(summary, 299, 1, "完全匹配")
    _put(summary, 299, 2, counts["完全匹配"])
    _put(summary, 300, 1, "系列级参数")
    _put(summary, 300, 2, counts["系列级参数"])
    _put(summary, 301, 1, "三方")
    _put(summary, 301, 2, counts["三方"])
    _put(summary, 302, 1, "仍未找到")
    _put(summary, 302, 2, counts["仍未找到"])
    _put(summary, 303, 1, "待核")
    _put(summary, 303, 2, counts["待核"])
    _put(summary, 304, 1, "并入别名")
    _put(summary, 304, 2, counts["并入别名"])
    _put(summary, 305, 1, "改名")
    _put(summary, 305, 2, counts["写法偏差改名"])
    _put(summary, 306, 1, "新规格号")
    _put(summary, 306, 2, "47991、47992、47993、47994、47995、47996、47997、47998")
    _put(summary, 307, 1, "明细结束行")
    _put(summary, 307, 2, 1351)
    if detail.cell(1351, 2).value != "SEC-01401" or detail.cell(1352, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-01401":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-01390":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    if counts != {"完全匹配": 1, "系列级参数": 4, "三方": 2, "仍未找到": 0, "待核": 42, "并入别名": 0, "写法偏差改名": 1}:
        raise RuntimeError(counts)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1351, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", param_row - 1)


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

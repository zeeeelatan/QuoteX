"""追加 NET-13311 到 NET-13432 这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261218-b160"
START = 7869
MISS = "中关村标题带厂商品牌前缀的，不是库内整串，没有采用。对比页不能用。京东和太平洋没有打开标题正好是库内整串的参数页。"

GAPS = [
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791,
]
KEEP = {
    47770: ("T4000", (("机箱高度", "approximately 21.4 U"),)),
    47780: ("T1600", (("机箱高度", "approximately 21.4 U"),)),
    47781: ("ZXWE C510", (("机箱高度", "1U"),)),
    47782: ("S10600X-12-G", (("机箱高度", "18RU"),)),
    47783: ("S6600X-26C-SI", (("端口", "24个1/2.5/10GE SFP Plus端口"),)),
    47784: ("7750 SR-7", (("机箱高度", "8RU"),)),
    47785: ("MX5-T-AC", (("机箱高度", "approximately 2 U"),)),
    47786: ("RC953E-GESTM1", (("端口", "1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)"),)),
    47787: ("NPort 5650-8-DT-T", (("端口", "2个10/100BaseT(X) Ports，8个RS-232/422/485串口"),)),
    47789: ("CE3000-32F-EI", (("端口", "24个100/1000Base-X SFP口，4个SFP+口"),)),
    47790: ("S5048F-ON", (("端口", "forty-eight 25GbE SFP28 ports and six ports of 100GbE"), ("机箱高度", "1RU"))),
    47792: ("YTP04", (("端口", "4个E1接口、1个公务话机接口、1个RS232异步数据接口"), ("功耗", "≤ 10W"))),
    47793: ("CloudEngine 12804S", (("机箱高度", "8U"),)),
    47794: ("CloudEngine 12808S", (("机箱高度", "16U"),)),
    47795: ("CloudEngine 12804", (("机箱高度", "11U"),)),
    47796: ("CloudEngine 12808", (("机箱高度", "17U"),)),
    47797: ("CloudEngine 12816", (("机箱高度", "36U"),)),
}
HELD_MODELS = (
    "MX10", "MX2008", "MX480", "QFX5700", "NC5200C",
    "R9900-06-S", "R9900-08", "R9900-16",
    "S12600-04-G", "S12600-08-G", "S12600-16-G",
    "SIC-3100", "SI-DAS-M1200", "UNIS S7800XP-48X8C-G",
    "NAC-6380", "NAC-6600",
    "HJ-A2010C", "HJ-A2010E", "HJ-A2020C", "HJ-A2030", "HJ-A2040", "HJ-A2060",
    "HJ-AF120", "HJ-GAN111", "HJ-GAN116", "HJ-GAN117", "HJ-GAN202", "HJ-GAN226",
    "HJ-GAN-DVI04", "HJ-GAN-HDMI04", "HJ-GAN-SDI04", "HJ-iAN220", "YTD-30",
)
SKIP = {
    "NET-13312": (38033, None), "NET-13313": (38182, None), "NET-13314": (38087, None),
    "NET-13315": (38018, None), "NET-13316": (38002, None), "NET-13317": (38003, None),
    "NET-13318": (38026, None), "NET-13319": (38108, None), "NET-13320": (38073, None),
    "NET-13321": (38066, None), "NET-13322": (38060, None), "NET-13323": (38998, None),
    "NET-13324": (38823, None), "NET-13325": (38704, None), "NET-13326": (38529, None),
    "NET-13327": (38551, None), "NET-13328": (38705, None), "NET-13329": (38433, None),
    "NET-13330": (38434, 1), "NET-13331": (38505, 1), "NET-13332": (38530, 1),
    "NET-13333": (38418, 1), "NET-13334": (38552, 1), "NET-13335": (38396, 1),
    "NET-13336": (38408, 1), "NET-13337": (38419, 1), "NET-13338": (38354, 1),
    "NET-13339": (38339, 1), "NET-13340": (38340, 1), "NET-13341": (38409, 1),
    "NET-13342": (38341, 1), "NET-13343": (38323, 1), "NET-13344": (38342, 1),
    "NET-13345": (38314, 1), "NET-13346": (38324, 1), "NET-13347": (38281, 1),
    "NET-13348": (38276, 1), "NET-13349": (38282, 1), "NET-13350": (38279, 1),
    "NET-13351": (38254, 1), "NET-13352": (38277, 1), "NET-13353": (38255, 1),
    "NET-13354": (38258, 1), "NET-13355": (38249, 1), "NET-13356": (38245, 1),
    "NET-13357": (38217, 1), "NET-13358": (38246, 1), "NET-13359": (38218, 1),
    "NET-13360": (38192, 1), "NET-13361": (38190, 1), "NET-13362": (38183, None),
    "NET-13363": (38169, None), "NET-13367": (38136, None), "NET-13368": (38074, None),
    "NET-13374": (43266, 1), "NET-13375": (42554, None), "NET-13381": (40898, 1),
    "NET-13385": (42501, None), "NET-13388": (43010, None), "NET-13389": (43118, None),
    "NET-13392": (43385, None), "NET-13393": (43384, None), "NET-13394": (43381, None),
    "NET-13397": (43370, None), "NET-13401": (43348, None), "NET-13404": (43324, 4),
    "NET-13405": (43320, 4), "NET-13406": (43283, 4), "NET-13412": (43245, None),
    "NET-13413": (43220, None), "NET-13414": (43253, None), "NET-13415": (43218, None),
}
MODELS = [
    ("NET-13311", "华为/HUAWEI", "CE16800 - 12", "https://e.huawei.com/en/products/switches/data-center-switches/ce16800", "连字符两侧空格没有改成CE16800-12。官网规格表列的是CE16804、CE16808和CE16816，不是库内整串。"),
    ("NET-13364", "华为/HUAWEI", "CE8860-4C-EI", "https://support.huawei.com/enterprise/zh/doc/EDOC1000019242/f0908c68", "没有并进CE8861-4C-EI或CE8868-4C-EI。"),
    ("NET-13365", "华为/HUAWEI", "CE8861-4C-EI", "https://support.huawei.com/enterprise/zh/doc/EDOC1100198640/56e787dc", "没有并进CE8860-4C-EI或CE8868-4C-EI。"),
    ("NET-13366", "华为/HUAWEI", "CE8868-4C-EI", "https://support.huawei.com/enterprise/zh/doc/EDOC1100198640/c37fc20f", "没有并进CE8860-4C-EI或CE8861-4C-EI。"),
    ("NET-13369", "浪潮/Inspur", "S6820-24-XQ-E", "https://www.inspur.com/lcjtww/2619827/bywl/jhj30/hjjhj/2025021409564834319/index.html", "官网规格表列是S6820-24XQ-E，少了中间的连字符，没有互并，也没有抄它的口数。"),
    ("NET-13370", "深信服/SANGFOR", "aRS530052T4F", "https://support.sangfor.com.cn/productDocument/read?product_id=181", "官网手册写的是aRS5300-52T-4F，多了连字符，没有互并。"),
    ("NET-13371", "锐捷/RuiJie", "RG-7898C", "https://www.ruijie.com.cn/cp/jh-yqw-hxjh/s7808c-cmx/", "官网写的是RG-S7808C，多了字母S，没有互并。"),
    ("NET-13372", "深信服/SANGFOR", "aRS3300-28T-4F", "https://support.sangfor.com.cn/productDocument/read?category_id=265075&product_id=181&version_id=958", "深信服安装手册标题是aRS3300-28T-4F&aRS3300-52T-4F交换机安装手册，不是库内整串。手册下载要登录，没有打开正文。深信服彩页标题是aRS3300-52T-4F，不是库内整串。信锐手册和彩页写的是RS3300-28T-4F，少了开头的a，没有互并。"),
    ("NET-13373", "戴尔&易安信/DELL&EMC", "M6348", "https://i.dell.com/sites/content/shared-content/data-sheets/en/Documents/powerconnect-m6348-spec-sheet-en.pdf", "戴尔彩页规格表表头是DELL POWERCONNECT M6348，不是库内整串。正文写了0U，但标题和表头都不是正好M6348。"),
    ("NET-13376", "F5/F5", "FS-2020", "https://www.f5.com/", "F5官网没有打开标题正好是FS-2020的产品页。"),
    ("NET-13377", "极进网络/Extreme", "220-48p-10GE4", "https://documentation.extremenetworks.com/200_hardware/downloads/210_220_series_hardware_install_guide.pdf", "官网手册标题是系列安装指南，不是库内整串。端口小节标题是ExtremeSwitching 220-48p-10GE4 Switch Ports and Slots，不是库内整串。规格表正好是这一串的行只写了重量和交流输入，交流输入不是整机功耗。功耗行写成220-48p-10GE4 (no PoE load)和220-48p-10GE4 (380 W of PoE)，不是库内整串。尺寸行把多款写在同一格。系列概述写了1 U，不是这一款的订货行。"),
    ("NET-13378", "海康威视/HIKVISION", "DSW-08", "https://www.hikvision.com/cn/products/network-product/switch-and-routing-product/Switch/", "海康官网没有打开标题正好是DSW-08的产品页。中关村标题是hikvision（海康威视）DSW08，不是库内整串。"),
    ("NET-13379", "深信服/SANGFOR", "SW-GE24", "https://www.sangfor.com.cn/", "深信服官网和信锐官网都没有打开标题正好是SW-GE24的规格页。社区帖不是官网规格。"),
    ("NET-13380", "安博通/ABT", "LX-SG1000", "https://www.abtnetworks.com/about/info/632.html", "安博通官网打开的是SG-8000系列，没有标题正好是LX-SG1000的产品页。"),
    ("NET-13382", "海康威视/HIKVISION", "DS-3E3552-H", "https://partners.hikvision.com/product/detail/7735b143", "合作伙伴页标题是DS-3E3552-H，但规格参数要登录后才显示。公开官网没有打开这一款的规格页。没有并进DS-3E2552-H或DS-3E3752-H。"),
    ("NET-13383", "海康威视/HIKVISION", "DS-3E2728F-H", "https://www.hikvision.com/cn/products/pdplist/156988/", "公开官网打开的是DS-3E2728-H，少了字母F，没有互并。合作伙伴检索没有打开标题正好是DS-3E2728F-H的公开规格页。"),
    ("NET-13384", "海康威视/HIKVISION", "DS-3E2752P-H", "https://partners.hikvision.com/product/detail/77364d15", "合作伙伴页标题是DS-3E2752P-H，但规格参数要登录后才显示。公开官网没有打开这一款的规格页。"),
    ("NET-13386", "信锐/SUNDRAY", "NAP-8000-Ge", "https://support.sundray.com.cn/productDocument/read?category_id=1878&product_id=18&version_id=1006", "官网手册和彩页写的是NAP-8000或NAP-8000(L)，不是NAP-8000-Ge，没有互并。"),
    ("NET-13387", "信锐/SUNDRAY", "SW-5010", "https://download.sundray.com.cn/upload/data/2016121611423733.pdf", "彩页规格表列正好是SW-5010。用户手册标题也正好是SW-5010。"),
    ("NET-13390", "TCL/TCL", "DP1000", "https://www.tcl.com/global/en/routers", "TCL官网没有打开标题正好是DP1000的网络产品页。"),
    ("NET-13391", "阿尔卡特-朗讯/Alcatel-Lucent", "OmniPCX Enterprise", "https://www.al-enterprise.com/en/products/platforms/omnipcx-enterprise-communication-server", "官网标题是OmniPCX Enterprise Communication Server，不是库内整串。容量写到最多用户数，不是固定口。"),
    ("NET-13395", "昌德讯/Excelltel", "CDX-1264", "http://www.cdx8000.com/", "昌德讯官网当前产品列表没有这一串。没有并进已经有规格的CDX-1256或CDX-1280。"),
    ("NET-13396", "昌德讯/Excelltel", "CDX-1272", "http://www.cdx8000.com/", "昌德讯官网当前产品列表没有这一串。没有并进CDX-1264或CDX-1280。"),
    ("NET-13398", "昌德讯/Excelltel", "CDX-1288", "http://www.cdx8000.com/", "昌德讯官网当前产品列表没有这一串。没有并进已经有规格的CDX-1280。"),
    ("NET-13399", "昌德讯/Excelltel", "CDX-1648", "http://www.cdx8000.com/", "昌德讯官网当前产品列表没有这一串。没有并进已经有规格的CDX-1664。"),
    ("NET-13400", "昌德讯/Excelltel", "CDX-1656", "http://www.cdx8000.com/", "昌德讯官网当前产品列表没有这一串。没有并进已经有规格的CDX-1664。"),
    ("NET-13402", "昌德讯/Excelltel", "CDX-1672", "http://www.cdx8000.com/", "昌德讯官网当前产品列表没有这一串。没有并进已经有规格的CDX-1664。"),
    ("NET-13403", "昌德讯/Excelltel", "CDX-1680", "http://www.cdx8000.com/", "昌德讯官网当前产品列表没有这一串。没有并进CDX-1680以外的型号，官网也没有打开正好这一串。"),
    ("NET-13407", "昌德讯/Excelltel", "CDX-8128", "http://www.cdx8000.com/", "昌德讯官网当前产品列表没有这一串。没有并进已经有规格的CDX-8112。"),
    ("NET-13408", "昌德讯/Excelltel", "CDX8000 MK308（3外线，8分机）", "http://www.cdx8000.com/", "全角括号和中文逗号没有改。官网当前列表写的是MK308 Series，不是库内整串。"),
    ("NET-13409", "昌德讯/Excelltel", "CDX8000 TP848(4外线，40分机)", "http://www.cdx8000.com/instructions/TS848%20TP848%20TP1680.pdf", "半角括号没有改成全角。没有并进另外两款TP848。官网手册写的是CDX8000系列和848系列，容量是0到48路、0到8路，不是库内整串。"),
    ("NET-13410", "昌德讯/Excelltel", "CDX8000 TP848（4外线，48分机）", "http://www.cdx8000.com/instructions/TS848%20TP848%20TP1680.pdf", "全角括号没有改成半角。没有并进另外两款TP848。官网手册写的是CDX8000系列和848系列，不是库内整串。"),
    ("NET-13411", "昌德讯/Excelltel", "CDX8000 TP848（8外线，48分机）", "http://www.cdx8000.com/instructions/TS848%20TP848%20TP1680.pdf", "全角括号没有改。没有并进另外两款TP848。官网手册写的是CDX8000系列和848系列，不是库内整串。"),
    ("NET-13416", "昌德讯/Excelltel", "CDX8000 TP16120(4外线，120分机)", "http://cdx8000.com/en/enproducts.asp?bigclassid=153&smallclassid=0", "半角括号没有改成全角。没有并进112分机那一款。官网列表写的是TP16120 Series，不是库内整串。"),
    ("NET-13417", "昌德讯/Excelltel", "CDX8000 TP16120（4外线，112分机）", "http://cdx8000.com/en/enproducts.asp?bigclassid=153&smallclassid=0", "全角括号没有改成半角。没有并进120分机那一款。官网列表写的是TP16120 Series，不是库内整串。"),
    ("NET-13418", "国威赛纳/CESLLER", "GW200（2外线8分机）", "https://cesller.com.cn/", "全角括号没有改。没有并进4外线16分机那一款。国威赛纳官网当前列的是NSN产品，没有这一串。"),
    ("NET-13419", "国威赛纳/CESLLER", "GW200（4外线16分机）", "https://cesller.com.cn/", "全角括号没有改。没有并进2外线8分机那一款。国威赛纳官网当前列的是NSN产品，没有这一串。"),
    ("NET-13420", "国威赛纳/CESLLER", "GW400（4分线16分机）", "https://cesller.com.cn/", "分线写法没有改成外线。没有并进6分线各款。国威赛纳官网没有这一串。"),
    ("NET-13421", "国威赛纳/CESLLER", "GW400（4分线24分机）", "https://cesller.com.cn/", "分线写法没有改。没有并进其他GW400容量。"),
    ("NET-13422", "国威赛纳/CESLLER", "GW400（4分线32分机）", "https://cesller.com.cn/", "分线写法没有改。没有并进其他GW400容量。"),
    ("NET-13423", "国威赛纳/CESLLER", "GW400（6分线16分机）", "https://cesller.com.cn/", "6分线没有并进4分线。国威赛纳官网没有这一串。"),
    ("NET-13424", "国威赛纳/CESLLER", "GW400（6分线24分机）", "https://cesller.com.cn/", "6分线没有并进4分线。"),
    ("NET-13425", "国威赛纳/CESLLER", "GW400（6分线32分机）", "https://cesller.com.cn/", "6分线没有并进4分线。"),
    ("NET-13426", "国威赛纳/CESLLER", "GW600-1 (4外线16分机)", "https://cesller.com.cn/", "半角括号和括号前空格没有改。没有并进GW600-2。中关村标题是国威GW600-1 4外线16分机，没有括号，也带了品牌前缀。"),
    ("NET-13427", "国威赛纳/CESLLER", "GW600-1 (4外线24分机)", "https://cesller.com.cn/", "没有并进其他GW600-1容量，也没有并进GW600-2。"),
    ("NET-13428", "国威赛纳/CESLLER", "GW600-1 (4外线32分机)", "https://cesller.com.cn/", "没有并进其他GW600-1容量，也没有并进GW600-2。"),
    ("NET-13429", "国威赛纳/CESLLER", "GW600-1 (8外线16分机)", "https://cesller.com.cn/", "没有并进4外线各款，也没有并进GW600-2。"),
    ("NET-13430", "国威赛纳/CESLLER", "GW600-1 (8外线24分机)", "https://cesller.com.cn/", "没有并进其他GW600-1容量，也没有并进GW600-2。"),
    ("NET-13431", "国威赛纳/CESLLER", "GW600-1 (8外线32分机)", "https://cesller.com.cn/", "没有并进其他GW600-1容量，也没有并进GW600-2。"),
    ("NET-13432", "国威赛纳/CESLLER", "GW600-2 (4外线16分机)", "https://cesller.com.cn/", "没有并进GW600-1。半角括号和括号前空格没有改。"),
]
REVIEW = {
    "NET-13364": "华为硬件描述标题正好是CE8860-4C-EI。业务口是4个插卡槽位，口数随插卡变化，不能写成固定口。整机功耗按满配插卡分列，不是一个固定数。规格只写了442.0mm×600.0mm×88.1mm，没有写U或RU。整条待核，没有只写机箱高度。空的rack_units没有补。",
    "NET-13365": "华为硬件描述标题正好是CE8861-4C-EI。业务口是4个插卡槽位，口数随插卡变化，不能写成固定口。规格只写了442.0mm×600.0mm×88.1mm，没有写U或RU。整条待核，没有只写机箱高度。空的rack_units没有补。",
    "NET-13366": "华为硬件描述标题正好是CE8868-4C-EI。业务口是4个插卡槽位，口数随插卡变化，不能写成固定口。规格只写了442.0mm×600.0mm×88.1mm，没有写U或RU。整条待核，没有只写机箱高度。空的rack_units没有补。",
    "NET-13387": "彩页规格表列正好是SW-5010，写了8个10/100/1000M电口（8个POE口）和2个千兆SFP光口，整机最高POE输出功率125W，工作温度-20~50°C，尺寸280mm×180mm×43mm。用户手册标题正好是SW-5010，写了PoE总功耗最大140W，工作温度0ºC～45ºC，尺寸280*180*44.3mm。两份官网文档同一栏对不上，整条待核。450W是输入电源功率，不是整机功耗。没有写U或RU。",
}
ORDER = [item[0] for item in MODELS]
EXPECTED_MODELS = {item[0]: item[2] for item in MODELS}
EXPECTED_BRANDS = {item[0]: item[1] for item in MODELS}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": f"这次没有打开标题、规格表或订货行正好是{model}的规格。{basis}" + MISS,
        "fields": [], "pdf": None,
    }


def review(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


ROWS = []
for standard_id, brand, model, url, extra in MODELS:
    if standard_id in REVIEW:
        ROWS.append(review(standard_id, model, brand, url, extra + REVIEW[standard_id]))
    else:
        ROWS.append(miss(standard_id, model, brand, url, extra))


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
        if row["model"] != EXPECTED_MODELS[row["standard_id"]] or row["brand"] != EXPECTED_BRANDS[row["standard_id"]]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"仍未找到": 46, "待核": 4}:
        raise RuntimeError(counts)
    if [row["standard_id"] for row in ROWS] != ORDER:
        raise RuntimeError("order")
    if [row["model"] for row in ROWS] != [EXPECTED_MODELS[sid] for sid in ORDER]:
        raise RuntimeError("models")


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


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason, item.manufacturer,
    )


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def rack_eq(actual, expected) -> bool:
    if expected is None:
        return actual is None
    return actual is not None and float(actual) == float(expected)


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47797:
        raise RuntimeError("spec id")
    for spec_id, (model, fields) in KEEP.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in list(range(47764, 47788)) + [47789, 47790, 47792, 47793, 47794, 47795, 47796, 47797]:
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5679:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47797, True):
        raise RuntimeError("sequence")
    frozen = {
        spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id))
        for spec_id in list(range(47764, 47788)) + [47789, 47790, 47792, 47793, 47794, 47795, 47796, 47797]
    }
    for model in HELD_MODELS:
        rows = db.query(NetworkDevice).filter(NetworkDevice.model == model, NetworkDevice.is_archived.isnot(True)).all()
        if any(item.spec_product_id for item in rows):
            raise RuntimeError(model)
    skip_before = {}
    for standard_id, (spec_id, rack) in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or not rack_eq(item.rack_units, rack):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
        skip_before[standard_id] = device_snapshot(item)
    ytp04 = one(db, "NET-13133")
    if ytp04.spec_product_id != 47792 or ytp04.rack_units is not None:
        raise RuntimeError("YTP04")
    mapped_in_window = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-13312' AND standard_id <= 'NET-13415' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    rack_before = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    written_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-18",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        written_ids.append(row["standard_id"])
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = row["pdf"]
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if new_ids:
        raise RuntimeError(new_ids)
    written = set(written_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != rack_before:
        raise RuntimeError("racks")
    for spec_id, snapshot in frozen.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5679:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47797, True):
        raise RuntimeError("sequence")
    after_mapped = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-13312' AND standard_id <= 'NET-13415' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    if after_mapped != mapped_in_window:
        raise RuntimeError("skip changed")
    for standard_id, snapshot in skip_before.items():
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def last_filled(ws) -> int:
    row = ws.max_row
    while row > 1 and not ws.cell(row, 2).value:
        row -= 1
    return row


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(7868, 2).value != "NET-13310" or detail.cell(7868, 4).value != "CloudEngine 12816" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 604 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9911:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9911, 2).value != "NET-13310" or pending.cell(604, 2).value != "NET-13131":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7867, 7868)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    param_row = last_filled(params)
    pending_row = last_filled(pending)
    third_row = last_filled(third_sheet)
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf"), len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row += 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row += 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row += 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(7868, 2).value != "NET-13310" or detail.cell(7869, 2).value != "NET-13311" or detail.cell(7918, 2).value != "NET-13432" or detail.cell(7919, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 608 or pending.cell(605, 2).value != "NET-13364" or pending.cell(608, 2).value != "NET-13387":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9911 or params.cell(9911, 2).value != "NET-13310":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7918"
    params.auto_filter.ref = "A1:H9911"
    pending.auto_filter.ref = "A1:F608"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 46，待核 4，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 0, 46, 4, 0)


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
    update_excel()
    print("specs", new_ids)


if __name__ == "__main__":
    main()

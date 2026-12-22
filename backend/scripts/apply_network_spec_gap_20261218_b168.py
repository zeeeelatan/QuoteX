"""追加 NET-13934 到 NET-14033 窗口里的 50 条。窗口里已有规格的跳过不改。已写入的规格、空号和待核行不改。"""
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
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261218-b168"
START = 8269
MISS = (
    "中关村这次检索返回错误页，没有打开标题正好是库内整串的商品页。"
    "对比页不能用。京东这次没有打开标题正好是库内整串的商品页。"
    "太平洋这次没有打开标题正好是库内整串、并且不带厂商品牌前缀的参数页。"
)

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
    47798: ("DS-3E3552-H", (("端口", "48个10/100/1000Base-T自适应以太网端口，4个千兆SFP口"), ("功耗", "AC MIX：18W MAX：44W"), ("机箱高度", "1U"))),
    47799: ("DS-3E2752P-H", (("端口", "48个10/100/1000Base-T以太网端口（POE+），4个10G/1G BASE-X SFP+万兆光口"), ("功耗", "≤467W"), ("机箱高度", "1U"), ("整机最大供电功率", "370W"))),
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
    "CE8860-4C-EI", "CE8861-4C-EI", "CE8868-4C-EI", "SW-5010",
    "HB1910", "HB8000",
    "IPPBX9000-S500", "IPPBX9000-S600", "KYKX9900D", "IMS9000",
    "IP PBX3000", "IP PBX6000", "IP PBX8000",
    "JSY2000-06", "KTJ126", "SOC5000-15", "SOC5000-30", "SOC5000-80",
    "SOT600-IAD-M", "SOT600-IAD-S",
)
SKIP = {
    "NET-13695": (44924, None),
    "NET-13943": (43228, None), "NET-13944": (43225, None), "NET-13945": (43224, None),
    "NET-13946": (43221, None), "NET-13947": (43217, None), "NET-13948": (43212, None),
    "NET-13949": (43209, None), "NET-13950": (43208, None), "NET-13951": (43207, None),
    "NET-13952": (43204, None), "NET-13953": (43242, None), "NET-13954": (43238, None),
    "NET-13955": (43235, None), "NET-13956": (43231, None), "NET-13957": (43219, None),
    "NET-13958": (43216, None), "NET-13971": (43195, 1), "NET-13972": (43170, 1),
    "NET-13980": (44854, 13), "NET-13985": (42432, None), "NET-13986": (42677, None),
    "NET-13987": (42684, None), "NET-13996": (42331, None), "NET-14000": (39279, 1),
    "NET-14006": (38706, None), "NET-14007": (38707, None), "NET-14008": (38397, None),
    "NET-14009": (38368, None), "NET-14010": (38398, None), "NET-14011": (38061, None),
    "NET-14012": (38012, None), "NET-14013": (37996, None), "NET-14014": (42344, None),
    "NET-14015": (39771, 1), "NET-14016": (38531, 1), "NET-14018": (41614, 6),
    "NET-14019": (41842, 1), "NET-14020": (41786, 1), "NET-14021": (41723, 1),
    "NET-14022": (41671, 1), "NET-14023": (41632, 1), "NET-14024": (41716, 1),
    "NET-14025": (41695, 1), "NET-14026": (41652, 1), "NET-14027": (41612, 1),
    "NET-14028": (41557, 2), "NET-14029": (41539, 2), "NET-14030": (44852, 10),
    "NET-14031": (38247, 3), "NET-14032": (38369, 1),
}
EMPTY_RACK_SPECS = (47790, 47792, 47798, 47799)
FROZEN_IDS = [spec_id for spec_id in range(47764, 47800) if spec_id not in {47788, 47791}]
SPC = "没有并进其他SPC9900容量款，也没有并进没有括号的SPC9900。官网产品页标题是SPC9900数字程控电话交换机，不是库内整串。手册型号是SPC9900，也不是这一条容量款。"
FY = "没有并进其他JSY2000-FY端口款，也没有并进JSY2000-XX。中联官网这次没有打开。代理页标题是JSY2000-FY飞越数字程控交换机，不是库内整串，口数也是可变范围。"
MODELS = [
    ("NET-13934", "小犇科技/Shollper", "SPC9900(320外线4800内线)", "https://www.shollper.com/jiaohuanji/SPC9900jiaohuanji.html", SPC),
    ("NET-13935", "小犇科技/Shollper", "SPC9900(640外线8000内线)", "https://www.shollper.com/jiaohuanji/SPC9900jiaohuanji.html", SPC),
    ("NET-13936", "小犇科技/Shollper", "SPC9900(160外线2400内线)", "https://www.shollper.com/jiaohuanji/SPC9900jiaohuanji.html", SPC),
    ("NET-13937", "小犇科技/Shollper", "SPC9900(480外线5600内线)", "https://www.shollper.com/jiaohuanji/SPC9900jiaohuanji.html", SPC),
    ("NET-13938", "小犇科技/Shollper", "SPC-V100", "https://www.shollper.com/peitao/shipinfuwuqi.html", "没有并进SPC-V200。官网产品页标题是SPC-V100视频服务器，技术参数栏没有写出固定口或U，标题不是库内整串。"),
    ("NET-13939", "小犇科技/Shollper", "X1-624R", "https://www.shollper.com/", "官网首页、产品中心、交换机页和配套页都没有X1-624R。"),
    ("NET-13940", "小犇科技/Shollper", "XB3000-X3", "https://www.shollper.com/", "官网首页、产品中心、交换机页和配套页都没有XB3000-X3。"),
    ("NET-13941", "小犇科技/Shollper", "SPC2000", "https://www.shollper.com/ruandiaodu/spc2000ruanjiaohuan.html", "官网产品页标题是SPC2000程控软交换系统(支持100%全国产化)，正文写了19寸1U、最大可扩展至20000路，标题不是库内整串，口数也是可变范围。"),
    ("NET-13959", "中联通信/ZLTelecom", "JSY2000-XX", "http://www.pbx-zl.com/product.asp?isbn=3&lb=1", "没有并进JSY2000-FY。中联官网这次没有打开。代理页产品中心没有JSY2000-XX。"),
    ("NET-13960", "中联通信/ZLTelecom", "JSY2000-FY(1024端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13961", "中联通信/ZLTelecom", "JSY2000-FY(1248端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13962", "中联通信/ZLTelecom", "JSY2000-FY(1440端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13963", "中联通信/ZLTelecom", "JSY2000-FY(1664端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13964", "中联通信/ZLTelecom", "JSY2000-FY(416端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13965", "中联通信/ZLTelecom", "JSY2000-FY(576端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13966", "中联通信/ZLTelecom", "JSY2000-FY(736端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13967", "中联通信/ZLTelecom", "JSY2000-FY(800端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13968", "中联通信/ZLTelecom", "JSY2000-FY(832端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13969", "中联通信/ZLTelecom", "JSY2000-FY(928端口)", "http://www.pbx-zl.com/showcp.asp?id=41", FY),
    ("NET-13973", "格林威尔/GWtt", "MSAP-E120", "http://www.gwtt.com/", "官网首页没有MSAP-E120。"),
    ("NET-13974", "航天万达/HTWD", "SAT NMS 2024", "https://career.hebut.edu.cn/home/company/index/id/13536.html", "中间的空格没有去掉，也没有并进SAT SS 3024。这次没有找到航天万达自己的官网产品页。"),
    ("NET-13975", "航天万达/HTWD", "SAT SS 3024", "https://career.hebut.edu.cn/home/company/index/id/13536.html", "中间的空格没有去掉，也没有并进SAT NMS 2024。这次没有找到航天万达自己的官网产品页。"),
    ("NET-13976", "盘古/Pangu", "HDMI-3200L", "https://oa.pangu.com.cn/", "盘古资料下载页没有HDMI-3200L。产品列表写的是HDMI32路矩阵，不是库内整串。"),
    ("NET-13977", "天融信/TOPSEC", "TopSW 5000 S51100-24T4S-P", "https://www.topsec.com.cn/", "没有并进S51100-24T4S-P。官网这次没有打开标题正好是TopSW 5000 S51100-24T4S-P的规格页。"),
    ("NET-13978", "联想/Lenovo", "G8316", "https://lenovopress.lenovo.com/tips0842", "官网产品指南标题是RackSwitch G8316，订货行是RackSwitch G8316 (Rear to Front)和RackSwitch G8316 (Front to Rear)，都不是库内整串。没有把这一页的口数和1U抄进来。"),
    ("NET-13979", "联想/Lenovo", "G8332", "https://lenovopress.lenovo.com/tips1274-lenovo-rackswitch-g8332", "官网产品指南标题是Lenovo RackSwitch G8332，订货行是Lenovo RackSwitch G8332 (Rear to Front)和Lenovo RackSwitch G8332 (Front to Rear)，都不是库内整串。没有把这一页的口数和1U抄进来。"),
    ("NET-13981", "安移通/ARUBA", "7200", "https://www.arubanetworks.com/", "官网首页这次返回403。检索到的是7200系列，不是标题正好是7200的规格页。"),
    ("NET-13983", "锐捷/RuiJie", "RG-NBC512", "https://www.ruijie.com.cn/", "官网这次没有打开标题正好是RG-NBC512的规格页。退市说明里写成RG-NBC 512，中间有空格，没有互并。"),
    ("NET-13984", "深信服/SANGFOR", "SDW-R-B1100D", "https://support.sangfor.com.cn/productDocument/read?category_id=209908&product_id=72&version_id=782", "支持页写成SDW-R B1100D，中间是空格，不是库内整串。没有抄这一页的口数。"),
    ("NET-13989", "海康威视/HIKVISION", "DS-3E7800", "https://partners.hikvision.com/product/detail/77362c23", "合作伙伴页用curl打开后，页面数据型号是DS-3E7803、DS-3E7803M、DS-3E7806和DS-3E7800-CARD，不是库内整串DS-3E7800。登录后查看更多不能把系列页记成这一款。没有抄DS-3E7803的槽位和尺寸。"),
    ("NET-13990", "天融信/TOPSEC", "S51100-24T4S-P", "https://www.topsec.com.cn/", "没有并进TopSW 5000 S51100-24T4S-P。官网这次没有打开标题正好是S51100-24T4S-P的规格页。"),
    ("NET-13995", "思科/Cisco", "WS-X4013+", "https://www.cisco.com/c/en/us/products/collateral/interfaces-modules/catalyst-4500-series-supervisor-engine-ii-plus/product_data_sheet09186a0080197424.html", "末尾加号没有去掉。官网数据表订货行是WS-X4013+(=)，多了(=)，不是库内整串。表内写成Cisco Catalyst 4500 Series Supervisor Engine II-Plus (WS-X4013+)，也不是库内整串。中关村标题是CISCO WS-X4013+，带了品牌前缀，参数页也没有写出固定口。"),
    ("NET-13997", "极进网络/Extreme", "X620-10X", "https://documentation.extremenetworks.com/HW_QRG/121121-00_x620_qrg.pdf", "官网手册和快速参考写成X620-10x，末尾是小写x，不是库内整串X620-10X。没有互并，也没有抄这一款的口数和功耗。"),
    ("NET-13998", "瑞斯康达/raisecom", "RC315-FE-S1", "https://en.raisecom.com/products", "官网产品页和已打开的目录没有RC315-FE-S1。中关村相关型号是RC315-2FE-S1，多了2，没有互并。"),
    ("NET-13999", "快捷/CREATOR", "CR-UCAT5 HDMI 4KT 4kr", "http://www.creator.com.cn/cn/product/show/post-929.html", "空格没有去掉。官网产品页标题是CR-uCAT5 HDMI 4KT，大小写不同，也没有末尾4kr，不是库内整串。没有并进接收器4KR。"),
    ("NET-14001", "宇视/Uniview", "DE-S116-C", "https://www.uniview.com/", "官网这次没有打开标题正好是DE-S116-C的规格页。检索到的是DEU1016-C，不是库内整串，没有互并。"),
    ("NET-14002", "宇视/Uniview", "DE-S124-C", "https://www.uniview.com/", "官网这次没有打开标题正好是DE-S124-C的规格页。检索到的是DE1824-V2和DE3124-V2，不是库内整串，没有互并。"),
    ("NET-14004", "信锐/SUNDRAY", "RS6300-26Q-EEI-24X", "https://support.sundray.com.cn/productDocument/read?category_id=1998&product_id=20&version_id=1003", "官网安装手册型号是RS6300-26Q-EI-24X，少了中间的E，不是库内整串。没有互并，也没有抄这一款的口数和功耗。"),
    ("NET-14005", "中兴皖通/ZXWT", "ZXWT ISG AC882", "https://en.ahwt.com.cn/displaypro.php?id=250", "官网产品页标题是ZXWT ISG AC，正文没有写出AC882，不是库内整串。"),
    ("NET-14017", "盛科/Centec", "S550-24T16X", "https://www.centec.com/solution/E-Series-Ethernet-Switch/E550", "没有并进E550，也没有并进E550-24T16X。官网E550页规格表列的是E550-24T16Y和E550-24T16X，没有S550-24T16X。"),
    ("NET-14033", "安移通/ARUBA", "6300M-24SR5-CL6-PoE", "https://support.hpe.com/hpesc/public/api/document/a00073540enw", "官网数据表订货名是HPE Aruba Networking 6300M 24-port HPE Smart Rate 1/2.5/5GbE Class 6 PoE and 4-port SFP56 Switch (JL660A)，保修表写成Aruba 6300M 24SR5 CL6 PoE 4SFP56 Swch，都不是库内整串。没有抄这一款的口数。"),
]
ORDER = [
    "NET-13934", "NET-13935", "NET-13936", "NET-13937", "NET-13938", "NET-13939", "NET-13940",
    "NET-13941", "NET-13942", "NET-13959", "NET-13960", "NET-13961", "NET-13962", "NET-13963",
    "NET-13964", "NET-13965", "NET-13966", "NET-13967", "NET-13968", "NET-13969", "NET-13970",
    "NET-13973", "NET-13974", "NET-13975", "NET-13976", "NET-13977", "NET-13978", "NET-13979",
    "NET-13981", "NET-13982", "NET-13983", "NET-13984", "NET-13988", "NET-13989", "NET-13990",
    "NET-13991", "NET-13992", "NET-13993", "NET-13994", "NET-13995", "NET-13997", "NET-13998",
    "NET-13999", "NET-14001", "NET-14002", "NET-14003", "NET-14004", "NET-14005", "NET-14017",
    "NET-14033",
]
EXPECTED_MODELS = {item[0]: item[2] for item in MODELS}
EXPECTED_BRANDS = {item[0]: item[1] for item in MODELS}
EXPECTED_MODELS.update({
    "NET-13942": "SPC9900", "NET-13970": "E550", "NET-13982": "RG-NBR6215-E",
    "NET-13988": "N1524", "NET-13991": "N1124T-ON", "NET-13992": "N1148T-ON",
    "NET-13993": "XS1550U-10P-PWR", "NET-13994": "NAP-3560-P", "NET-14003": "1830 PSS-16",
})
EXPECTED_BRANDS.update({
    "NET-13942": "小犇科技/Shollper", "NET-13970": "盛科/Centec", "NET-13982": "锐捷/RuiJie",
    "NET-13988": "戴尔&易安信/DELL&EMC", "NET-13991": "戴尔&易安信/DELL&EMC",
    "NET-13992": "戴尔&易安信/DELL&EMC", "NET-13993": "信锐/SUNDRAY", "NET-13994": "信锐/SUNDRAY",
    "NET-14003": "诺基亚/NOKIA",
})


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


def exact(standard_id, model, brand, url, summary, basis, fields, pdf, site):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题、规格表或订货行正好是这一款的那一栏。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


ROWS_BY_ID = {
    item[0]: miss(item[0], item[2], item[1], item[3], item[4])
    for item in MODELS
}
ROWS_BY_ID["NET-13942"] = review(
    "NET-13942", "SPC9900", "小犇科技/Shollper",
    "https://www.shollper.com/jiaohuanji/SPC9900jiaohuanji.html",
    "没有并进各容量款。官网产品页标题是SPC9900数字程控电话交换机，不是库内整串。手册封面型号正好是SPC9900，写了可提供40个E1接口、可提供3584路用户分机/中继混插，功耗20W～100W视系统配置而定。口数和功耗都是可变范围，整条待核。没有只写机箱高度记成完全匹配。手册没有写U或RU。",
)
ROWS_BY_ID["NET-13970"] = review(
    "NET-13970", "E550", "盛科/Centec",
    "https://www.centec.com/solution/E-Series-Ethernet-Switch/E550",
    "官网产品页标题正好是E550。规格表列的是E550-24T16Y和E550-24T16X，两列上行口分别是16个SFP28和16个SFP+，不是同一组固定口。没有把带后缀的口数抄到E550上。口数随配置变化，整条待核。没有只写机箱高度记成完全匹配。",
)
ROWS_BY_ID["NET-13982"] = exact(
    "NET-13982", "RG-NBR6215-E", "锐捷/RuiJie",
    "https://image.ruijie.com.cn/Upload/Article/eeb9684a-6132-4def-b311-f3eda459d7a3/%E9%94%90%E6%8D%B7%E5%9B%9B%E4%BB%A3NBR%E4%BA%A7%E5%93%81%E4%B8%80%E6%9C%AC%E9%80%9A%20V1.2/%E9%94%90%E6%8D%B7%E5%9B%9B%E4%BB%A3NBR%E4%BA%A7%E5%93%81%E4%B8%80%E6%9C%AC%E9%80%9A%20V1.2/%E4%BA%A7%E5%93%81%E4%BB%8B%E7%BB%8D/%E4%BA%A7%E5%93%81%E7%A1%AC%E4%BB%B6%E4%BB%8B%E7%BB%8D.html",
    "电口8个，SFP+/SFP口1个，SFP口1个，功耗小于25W",
    "官网硬件说明产品型号正好是RG-NBR6215-E。端口写成电口8个，支持10/100/1000M自适应快速以太网电口；SFP+/SFP口1个，默认为SFP+口；SFP口1个。管理口、控制台口和USB不是固定口，没有写入。功耗写成小于25W。尺寸只写了毫米，没有写U或RU，没有补机箱高度。另一份实施一本通同一栏对得上。空的rack_units没有补。",
    [
        ("接口", "端口", "电口：8个，支持10/100/1000M自适应快速以太网电口；SFP+/SFP口：1个，默认为SFP+口；SFP口：1个"),
        ("电源", "功耗", "小于25W"),
    ],
    None, "锐捷",
)
ROWS_BY_ID["NET-13988"] = exact(
    "NET-13988", "N1524", "戴尔&易安信/DELL&EMC",
    "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell_Networking_N1500_Series_SpecSheet.pdf",
    "24x RJ45 10/100/1000Mb auto-sensing ports, 4x SFP+ ports，功耗 30.2W，机箱高度 1RU",
    "戴尔N1500规格表订货行正好是N1524。端口写成24x RJ45 10/100/1000Mb auto-sensing ports, 4x SFP+ ports。整机最大功耗写成30.2W。40W是电源额定功率，没有写成整机功耗。机箱写成Size (1RU)，机箱高度写成1RU。没有并进N1524P。USB和Console不是固定口，没有写入。空的rack_units没有补。",
    [
        ("接口", "端口", "24x RJ45 10/100/1000Mb auto-sensing ports, 4x SFP+ ports"),
        ("电源", "功耗", "30.2W"),
        ("机箱", "机箱高度", "1RU"),
    ],
    "Dell_Networking_N1500_Series_SpecSheet.pdf", "戴尔",
)
ROWS_BY_ID["NET-13991"] = exact(
    "NET-13991", "N1124T-ON", "戴尔&易安信/DELL&EMC",
    "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell-EMC-Networking-N1100-Series-Spec-Sheet.pdf",
    "24x 10/100/1000Mbps half/full duplex RJ45 ports, 4x SFP/SFP+ 1/10GbE ports，功耗 19.3W，机箱高度 1 RU",
    "戴尔N1100规格表订货行正好是N1124T-ON。端口写成24x 10/100/1000Mbps half/full duplex RJ45 ports, 4x SFP/SFP+ 1/10GbE ports。整机最大功耗写成19.3W。40W是电源额定功率，没有写成整机功耗。订货行写了1 RU，机箱高度写成1 RU。没有并进N1124P-ON。空的rack_units没有补。",
    [
        ("接口", "端口", "24x 10/100/1000Mbps half/full duplex RJ45 ports, 4x SFP/SFP+ 1/10GbE ports"),
        ("电源", "功耗", "19.3W"),
        ("机箱", "机箱高度", "1 RU"),
    ],
    "Dell-EMC-Networking-N1100-Series-Spec-Sheet.pdf", "戴尔",
)
ROWS_BY_ID["NET-13992"] = exact(
    "NET-13992", "N1148T-ON", "戴尔&易安信/DELL&EMC",
    "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell-EMC-Networking-N1100-Series-Spec-Sheet.pdf",
    "48x 10/100/1000Mbps half/full duplex RJ45 ports, 4x SFP+ 10GbE ports，功耗 30.18W，机箱高度 1 RU",
    "戴尔N1100规格表订货行正好是N1148T-ON。端口写成48x 10/100/1000Mbps half/full duplex RJ45 ports, 4x SFP+ 10GbE ports。整机最大功耗写成30.18W。60W是电源额定功率，没有写成整机功耗。订货行写了1 RU，机箱高度写成1 RU。没有并进N1148P-ON。空的rack_units没有补。",
    [
        ("接口", "端口", "48x 10/100/1000Mbps half/full duplex RJ45 ports, 4x SFP+ 10GbE ports"),
        ("电源", "功耗", "30.18W"),
        ("机箱", "机箱高度", "1 RU"),
    ],
    "Dell-EMC-Networking-N1100-Series-Spec-Sheet.pdf", "戴尔",
)
ROWS_BY_ID["NET-13993"] = review(
    "NET-13993", "XS1550U-10P-PWR", "信锐/SUNDRAY",
    "https://download.sundray.com.cn/upload/data/XS1550U-10P-PWR.pdf",
    "官网彩页规格表型号正好是XS1550U-10P-PWR，固定端口写成8个10/100/1000M自适应RJ45端口（支持PoE）和2个1000Mbps SFP端口。安装手册同一型号写成2个千兆SFP端口，概述又写成2个100/1000Mbps SFP光口。两份官网文档同一栏对不上，整条待核。彩页没有写整机功耗，安装手册写了整机功耗142W(max)，也没有只按其中一份写入。没有写U或RU。",
)
ROWS_BY_ID["NET-13994"] = review(
    "NET-13994", "NAP-3560-P", "信锐/SUNDRAY",
    "https://download.sundray.com.cn/upload/data/nap_3560_p.pdf",
    "官网彩页型号正好是NAP-3560-P，功耗写成≤7W。安装手册同一型号功耗写成<13W。小于号和数字都对不上，整条待核。没有只删掉功耗再写入端口。",
)
ROWS_BY_ID["NET-14003"] = exact(
    "NET-14003", "1830 PSS-16", "诺基亚/NOKIA",
    "https://www.nokia.com/asset/f/200380/",
    "机箱高度 8RU",
    "诺基亚光传送应用说明规格表列名正好是1830 PSS-16。这一列机箱写成8RU, 8 full height slots，机箱高度写成8RU。槽位不是固定口，没有写入。没有并进1830 PSS-16II。空的rack_units没有补。",
    [("机箱", "机箱高度", "8RU")],
    "Nokia_1830_optical_transport_power_utilities.pdf", "诺基亚",
)
ROWS = [ROWS_BY_ID[standard_id] for standard_id in ORDER]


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
    if counts != {"仍未找到": 41, "待核": 4, "完全匹配": 5}:
        raise RuntimeError(counts)
    if [row["standard_id"] for row in ROWS] != ORDER:
        raise RuntimeError("order")
    if set(SKIP) & set(seen):
        raise RuntimeError("skip")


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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47799:
        raise RuntimeError("spec id")
    for spec_id, (model, fields) in KEEP.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in FROZEN_IDS:
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS + [47800]:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5677:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47799, True):
        raise RuntimeError("sequence")
    frozen = {
        spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id))
        for spec_id in FROZEN_IDS
    }
    skip_before = {}
    for standard_id, (spec_id, rack) in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or not rack_eq(item.rack_units, rack):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
        skip_before[standard_id] = device_snapshot(item)
    empty_rack_before = {}
    for spec_id in EMPTY_RACK_SPECS:
        rows = db.query(NetworkDevice).filter(NetworkDevice.spec_product_id == spec_id).all()
        if not rows or any(item.rack_units is not None for item in rows):
            raise RuntimeError((spec_id, [(item.standard_id, item.rack_units) for item in rows]))
        for item in rows:
            empty_rack_before[item.standard_id] = device_snapshot(item)
    for model in HELD_MODELS:
        rows = db.query(NetworkDevice).filter(NetworkDevice.model == model, NetworkDevice.is_archived.isnot(True)).all()
        if any(item.spec_product_id for item in rows):
            raise RuntimeError(model)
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
    if new_ids != [47800, 47801, 47802, 47803, 47804]:
        raise RuntimeError(new_ids)
    written = set(written_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_summary != row["summary"] or item.rack_units is not None:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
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
    if unmapped(db) != 5672:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47804, True):
        raise RuntimeError("sequence")
    for standard_id, snapshot in skip_before.items():
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for standard_id, snapshot in empty_rack_before.items():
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
    if detail.cell(8268, 2).value != "NET-13933" or detail.cell(8268, 4).value != "SPC8800(96外线768IP分机)" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 624 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9918:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9918, 2).value != "NET-13384" or pending.cell(624, 2).value != "NET-13718":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (8267, 8268)}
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
        if row["disposition"] == "待核":
            pending_row += 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(8268, 2).value != "NET-13933" or detail.cell(8269, 2).value != "NET-13934" or detail.cell(8318, 2).value != "NET-14033" or detail.cell(8319, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 628 or pending.cell(625, 2).value != "NET-13942" or pending.cell(628, 2).value != "NET-13994":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9930 or params.cell(9919, 2).value != "NET-13982" or params.cell(9930, 2).value != "NET-14003":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P8318"
    params.auto_filter.ref = "A1:H9930"
    pending.auto_filter.ref = "A1:F628"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 5，系列级参数 0，三方 0，仍未找到 41，待核 4，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。窗口里已有规格的跳过没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 5, 0, 0, 41, 4, 0)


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

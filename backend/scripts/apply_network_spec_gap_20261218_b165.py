"""追加 NET-13654 到 NET-13704 这 50 条。窗口里已有规格的跳过不改。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b165"
START = 8119
MISS = (
    "中关村标题带厂商品牌前缀，不是库内整串，没有采用。"
    "对比页不能用。京东标题带品牌前缀和营销后缀，不是库内整串。太平洋没有打开标题正好是库内整串的参数页。"
)

GAPS = [
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791, 47800,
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
)
SKIP = {
    "NET-13695": (44924, None),
}
FROZEN_IDS = list(range(47764, 47788)) + [47789, 47790, 47792, 47793, 47794, 47795, 47796, 47797, 47798, 47799]
MODELS = [
    ('NET-13654', '申瓯通信/Shenou', 'JSY2000-06M(16外线，240分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。中关村标题是申瓯JSY2000-06M(16外线，240分机)，带了品牌前缀。'),
    ('NET-13655', '申瓯通信/Shenou', 'JSY2000-06M(16外线，496分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13656', '申瓯通信/Shenou', 'JSY2000-06M(16外线，752分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13657', '申瓯通信/Shenou', 'JSY2000-06M(16外线，1264分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13658', '申瓯通信/Shenou', 'JSY2000-06M(16外线，1520分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13659', '申瓯通信/Shenou', 'JSY2000-06M(32外线，268分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13660', '申瓯通信/Shenou', 'JSY2000-06M(32外线，352分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13661', '申瓯通信/Shenou', 'JSY2000-06M(32外线，416分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13662', '申瓯通信/Shenou', 'JSY2000-06M(32外线，480分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13663', '申瓯通信/Shenou', 'JSY2000-06M(48外线，592分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13664', '申瓯通信/Shenou', 'JSY2000-06M(48外线，720分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13665', '申瓯通信/Shenou', 'JSY2000-06M(64外线，832分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13666', '申瓯通信/Shenou', 'JSY2000-06M(64外线，960分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13667', '申瓯通信/Shenou', 'JSY2000-06M(80外线，1072分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13668', '申瓯通信/Shenou', 'JSY2000-06M(80外线，1200分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13669', '申瓯通信/Shenou', 'JSY2000-06M(96外线，1312分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13670', '申瓯通信/Shenou', 'JSY2000-06M(96外线，1440分机)', 'https://www.shenou.com/download_1/8.html', '半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款，也没有并进JSY2000-06。官网手册标题是JSY2000-06M数字程控用户交换机，不是库内整串。'),
    ('NET-13671', '申瓯通信/Shenou', 'JSY2000-06', 'https://www.shenou.com/product/14.html', '没有改成JSY2000-06M。官网产品页标题正好是JSY2000-06，写了最大可扩1536门，没有写固定口或U。容量是可变上限，不能写成固定口数。没有只写机箱高度。手册文件名是JSY2000-06_06d调度机说明书，打开后标题是数字程控调度机，不是库内整串。'),
    ('NET-13672', '申瓯通信/Shenou', 'KTJ126', 'https://www.shenou.com/product/30.html', '官网产品页标题正好是KTJ126，写了容量可任意调整，外形尺寸1286.5mm×600mm×600mm，没有写固定口或U。手册标题是KTJ126 地面输出本安型数字程控调度机用户手册，不是库内整串。手册写了最大容量1536（FXS+FXO）、1-32个E1，外形尺寸60cm×60cm×160cm，功耗50W～500W视分机数量而变化。产品页和手册同一栏尺寸对不上，口数也是可变范围。没有只写机箱高度。'),
    ('NET-13673', '申瓯通信/Shenou', 'SOC1000', 'https://www.shenou.com/product/17.html', '没有并进带容量后缀的写法。官网产品页标题正好是SOC1000，规格表型号是SOC1000软交换系统，不是库内整串。页面写了430x420x43mm和整机功耗<300W，没有写固定口或U。没有从43毫米换算成1U。彩页标题是SOC1000软交换系统，也不是库内整串。'),
    ('NET-13674', '申瓯通信/Shenou', 'SOC1000(2000分机)', 'https://www.shenou.com/product/17.html', '没有并进SOC1000或其他容量款。官网产品页标题是SOC1000，不是库内整串。'),
    ('NET-13675', '申瓯通信/Shenou', 'SOC1000(3000分机)', 'https://www.shenou.com/product/17.html', '没有并进SOC1000或其他容量款。官网产品页标题是SOC1000，不是库内整串。'),
    ('NET-13676', '申瓯通信/Shenou', 'SOC1000(5000分机)', 'https://www.shenou.com/product/17.html', '没有并进SOC1000或其他容量款。官网产品页标题是SOC1000，不是库内整串。'),
    ('NET-13677', '申瓯通信/Shenou', 'SOC1000(8000分机)', 'https://www.shenou.com/product/17.html', '没有并进SOC1000或其他容量款。官网产品页标题是SOC1000，不是库内整串。'),
    ('NET-13678', '申瓯通信/Shenou', 'SOC1000(10000分机)', 'https://www.shenou.com/product/17.html', '没有并进SOC1000或其他容量款。官网产品页标题是SOC1000，不是库内整串。'),
    ('NET-13679', '申瓯通信/Shenou', 'SOC1000-S2', 'https://www.shenou.com/companyfile/80.html', '没有并进SOC1000。官网下载页标题是SOC1000-S2软交换，页面没有规格正文，也没有可打开的彩页文件。中关村标题是申瓯SOC1000-S2软交换，带了品牌前缀。'),
    ('NET-13680', '申瓯通信/Shenou', 'SOC1000-UC8', 'https://www.shenou.com/companyfile/41/', '没有并进SOC1000-UC100 IPPBX或SOC1000-UC500 IPPBX。官网下载分类标题是SOC1000-UC8 IPPBX，列表是空的，不是库内整串。中关村标题是申瓯SOC1000-UC8，带了品牌前缀。'),
    ('NET-13681', '申瓯通信/Shenou', 'SOC1000-UC100 IPPBX', 'https://www.shenou.com/product/10.html', '中间空格没有去掉。没有并进SOC1000-UC8或SOC1000-UC500 IPPBX。官网产品页标题是SOC1000-UC100，彩页标题是SOC1000-UC，规格表标题是SOC1000-UC系统参数，都不是库内整串。下载文件名是SOC1000-UC100IPPBX，少了空格。中关村标题是申瓯SOC1000-UC100 IPPBX，带了品牌前缀。'),
    ('NET-13682', '申瓯通信/Shenou', 'SOC1000-UC500 IPPBX', 'https://www.shenou.com/product/171.html', '中间空格没有去掉。没有并进SOC1000-UC8或SOC1000-UC100 IPPBX。官网产品页标题是SOC1000-UC500，写了1U标准高度，标题不是库内整串。彩页标题是SOC1000-UC500，规格表标题是SOC1000-UC500系统参数，也不是库内整串。中关村标题是申瓯SOC1000-UC500 IPPBX，带了品牌前缀。'),
    ('NET-13683', '申瓯通信/Shenou', 'SOC5000-15', 'https://www.shenou.com/product/104.html', '没有并进SOC5000-30或SOC5000-80。官网产品页标题和规格表型号正好是SOC5000-15，写了19英寸1.5U标准机箱，整机功耗<50W。业务口随插卡变化，主控盘也有单E1、2E1、4E1几种，不能写成固定口数。没有只写机箱高度。'),
    ('NET-13684', '申瓯通信/Shenou', 'SOC5000-30', 'https://www.shenou.com/Products_1/102.html', '没有并进SOC5000-15或SOC5000-80。官网产品页标题正好是SOC5000-30，写了3U，最多可配置124路FXS和FXO，主控板可提供1-4个E1和1-2个以太网接口。口数是最大或可变范围，不能写成固定口数。没有只写机箱高度。'),
    ('NET-13685', '申瓯通信/Shenou', 'SOC5000-80', 'https://www.shenou.com/product/101.html', '没有并进SOC5000-15或SOC5000-30。官网产品页标题和规格表型号正好是SOC5000-80，写了488×375×352mm和整机功耗<200W，没有写U。业务口随16个业务插槽混插变化，不能写成固定口数。没有只写机箱高度。'),
    ('NET-13686', '申瓯通信/Shenou', 'Soc8000', 'https://www.shenou.com/Products_1/62.html', '大小写没有改成SOC8000，也没有并进SOC8000各容量款。官网产品页标题是SOC8000，手册标题是SOC8000 数字程控用户交换机，都不是库内整串。'),
    ('NET-13687', '申瓯通信/Shenou', 'SOC8000(16外线，192分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13688', '申瓯通信/Shenou', 'SOC8000(16外线，240分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。中关村参数页标题是申瓯SOC8000(16外线，240分机)，带了品牌前缀。'),
    ('NET-13689', '申瓯通信/Shenou', 'SOC8000(16外线，496分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13690', '申瓯通信/Shenou', 'SOC8000(16外线，752分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13691', '申瓯通信/Shenou', 'SOC8000(16外线，1008分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13692', '申瓯通信/Shenou', 'SOC8000(16外线，1264分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13693', '申瓯通信/Shenou', 'SOC8000(16外线，1520分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13694', '申瓯通信/Shenou', 'SOC8000(32外线，272分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13696', '申瓯通信/Shenou', 'SOC8000(96外线，912分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13697', '申瓯通信/Shenou', 'SOC8000(192外线，1808分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13698', '申瓯通信/Shenou', 'SOC8000(288外线，2720分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13699', '申瓯通信/Shenou', 'SOC8000(384外线，4624分机)', 'https://www.shenou.com/Products_1/62.html', '没有并进Soc8000或其他SOC8000容量款，也没有并进已有规格的SOC8000(48外线，464分机)。官网产品页标题是SOC8000，不是库内整串。'),
    ('NET-13700', '申瓯通信/Shenou', 'SOC9000(16外线，240分机)', 'https://www.shenou.com/product/12.html', '没有并进其他SOC9000容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。手册标题是SOC9000系列数字程控用户交换机，也不是库内整串。中关村标题是申瓯SOC9000数字程控交换机(16外线，240分机)，带了品牌前缀，还多了数字程控交换机。'),
    ('NET-13701', '申瓯通信/Shenou', 'SOC9000(32外线，480分机)', 'https://www.shenou.com/product/12.html', '没有并进其他SOC9000容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。'),
    ('NET-13702', '申瓯通信/Shenou', 'SOC9000(48外线，720分机)', 'https://www.shenou.com/product/12.html', '没有并进其他SOC9000容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。'),
    ('NET-13703', '申瓯通信/Shenou', 'SOC9000(64外线，960分机)', 'https://www.shenou.com/product/12.html', '没有并进其他SOC9000容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。'),
    ('NET-13704', '申瓯通信/Shenou', 'SOC9000(80外线，1200分机)', 'https://www.shenou.com/product/12.html', '没有并进其他SOC9000容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。'),
]
ORDER = [item[0] for item in MODELS]
EXPECTED_MODELS = {item[0]: item[2] for item in MODELS}
EXPECTED_BRANDS = {item[0]: item[1] for item in MODELS}
REVIEW = {
    "NET-13671", "NET-13672", "NET-13683", "NET-13684", "NET-13685",
}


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
        ROWS.append(review(standard_id, model, brand, url, extra))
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
    if counts != {"仍未找到": 45, "待核": 5}:
        raise RuntimeError(counts)
    if [row["standard_id"] for row in ROWS] != ORDER:
        raise RuntimeError("order")
    if [row["model"] for row in ROWS] != [EXPECTED_MODELS[sid] for sid in ORDER]:
        raise RuntimeError("models")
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
    for spec_id in GAPS:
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
    if unmapped(db) != 5677:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47799, True):
        raise RuntimeError("sequence")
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
    if detail.cell(8118, 2).value != "NET-13653" or detail.cell(8118, 4).value != "JSY2000-06M(16外线，176分机)" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 617 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9918:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9918, 2).value != "NET-13384" or pending.cell(617, 2).value != "NET-13647":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (8117, 8118)}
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
    if detail.cell(8118, 2).value != "NET-13653" or detail.cell(8119, 2).value != "NET-13654" or detail.cell(8168, 2).value != "NET-13704" or detail.cell(8169, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(8159, 2).value != "NET-13694" or detail.cell(8160, 2).value != "NET-13696":
        raise SystemExit("跳过行不对")
    if last_filled(pending) != 622 or pending.cell(618, 2).value != "NET-13671" or pending.cell(622, 2).value != "NET-13685":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9918 or params.cell(9918, 2).value != "NET-13384":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P8168"
    params.auto_filter.ref = "A1:H9918"
    pending.auto_filter.ref = "A1:F622"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 45，待核 5，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。窗口里已有规格的跳过没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 0, 45, 5, 0)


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

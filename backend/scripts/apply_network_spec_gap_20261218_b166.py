"""追加 NET-13705 到 NET-13874 窗口里的 50 条。窗口里已有规格的跳过不改。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b166"
START = 8169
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
    "JSY2000-06", "KTJ126", "SOC5000-15", "SOC5000-30", "SOC5000-80",
)
SKIP = {
    "NET-13695": (44924, None),
    "NET-13723": (43226, 1),
    "NET-13724": (43314, None),
    "NET-13725": (43200, None),
    "NET-13726": (43232, 1),
    "NET-13729": (43300, 1),
    "NET-13730": (43275, 1),
    "NET-13731": (43254, 1),
    "NET-13732": (43241, 1),
    "NET-13733": (43199, 1),
    "NET-13739": (43183, 1),
    "NET-13740": (43105, None),
    "NET-13741": (43113, None),
    "NET-13806": (43197, None),
    "NET-13808": (43176, None),
    "NET-13809": (43360, None),
    "NET-13837": (43227, None),
    "NET-13838": (43286, None),
}
SKIP_RANGES = (
    ("NET-13742", "NET-13805"),
    ("NET-13810", "NET-13836"),
    ("NET-13839", "NET-13850"),
)
FROZEN_IDS = [spec_id for spec_id in range(47764, 47800) if spec_id not in {47788, 47791}]
MODELS = [
    ("NET-13705", "申瓯通信/Shenou", "SOC9000(96外线，1440分机)", "https://www.shenou.com/product/12.html", "没有并进SOC9000或其他容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。手册标题是SOC9000系列数字程控用户交换机，也不是库内整串。中关村标题是申瓯SOC9000数字程控交换机(96外线，1440分机)，带了品牌前缀，还多了数字程控交换机。"),
    ("NET-13706", "申瓯通信/Shenou", "SOC9000(2000分机)", "https://www.shenou.com/product/12.html", "没有并进SOC9000或其他容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。"),
    ("NET-13707", "申瓯通信/Shenou", "SOC9000(3000分机)", "https://www.shenou.com/product/12.html", "没有并进SOC9000或其他容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。"),
    ("NET-13708", "申瓯通信/Shenou", "SOC9000(5000分机)", "https://www.shenou.com/product/12.html", "没有并进SOC9000或其他容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。"),
    ("NET-13709", "申瓯通信/Shenou", "SOC9000(8000分机)", "https://www.shenou.com/product/12.html", "没有并进SOC9000或其他容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。"),
    ("NET-13710", "申瓯通信/Shenou", "SOC9000(10000分机)", "https://www.shenou.com/product/12.html", "没有并进SOC9000或其他容量款。官网产品页标题是SOC9000，不是库内整串。页面写了FXS≥224、FXO≥84和功耗50W～500W视分机数量而变化，不能抄到这一条容量款。"),
    ("NET-13711", "申瓯通信/Shenou", "SOC-P4820/1000", "https://www.shenou.com/Products_1/85.html", "斜杠没有改。官网产品页标题是SOC-4810/4820高频开关电源，正文写了SOC-P4810/SOC-P4820，都不是库内整串。规格表写了2U标准机箱，标题不是库内整串，没有写入。"),
    ("NET-13712", "申瓯通信/Shenou", "SOC-DV04", "https://www.shenou.com/Products00/32.html", "没有并进SOC-DV08或SOC-DV32。官网高清视频光端机列表没有SOC-DV04。中关村相关页标题带了申瓯前缀，不是库内整串。"),
    ("NET-13713", "申瓯通信/Shenou", "SOC-DV08", "https://www.shenou.com/Products00/32.html", "没有并进SOC-DV04或SOC-DV32。官网高清视频光端机列表没有SOC-DV08。中关村参数页标题是申瓯SOC-DV08参数，带了品牌前缀。"),
    ("NET-13714", "申瓯通信/Shenou", "SOC-DV32", "https://www.shenou.com/Products00/32.html", "没有并进SOC-DV04或SOC-DV08。官网高清视频光端机列表没有SOC-DV32。中关村标题是申瓯SOC-DV32，带了品牌前缀。"),
    ("NET-13715", "申瓯通信/Shenou", "SOT600-OG", "https://www.shenou.com/Products_1/54.html", "没有并进SOT600-OG-S。官网产品页标题和规格表型号是SOT600-OG-S，手册标题是申瓯SOT600-OG-S管理员手册，都不是库内整串。中关村标题是申瓯SOT600-OG模拟中继网关 8FXO/16FXO/24FXO，带了品牌前缀，口数也是可变范围。"),
    ("NET-13716", "申瓯通信/Shenou", "SOT600-IAD-L", "https://www.shenou.com/companyfile/119.html", "没有并进其他SOT600-IAD型号。官网下载页标题是SOT600-IAD-L系列。ZS页规格表一行是SOT600-IAD-L系列，写了最大可扩FXSx64个，不是库内整串，口数也是可变上限。中关村标题是申瓯SOT600-IAD-L模拟语音网关 8到64FXS，带了品牌前缀。"),
    ("NET-13717", "申瓯通信/Shenou", "SOT600-IAD-M", "https://www.shenou.com/product/23.html", "没有并进其他SOT600-IAD型号。官网产品页标题正好是SOT600-IAD-M，规格表型号是SOT600-IAD-M系列。业务接口写成SOT600-IAD1004 FXSx4个或SOT600-IAD1008 FXSx8个。口数是可变范围，不能写成固定口数。没有只写机箱高度。页面写了282x140x44mm，没有写U，没有从44毫米换算成1U。"),
    ("NET-13718", "申瓯通信/Shenou", "SOT600-IAD-S", "https://www.shenou.com/product/24.html", "没有并进其他SOT600-IAD型号。官网产品页标题和规格表型号正好是SOT600-IAD-S，写了FXSx16个、RJ45x2个、待机功耗3.6W、最大功耗<18W、305x173.5x44mm，没有写U。系列彩页规格表这一列正好是SOT600-IAD-S，容量配置写成8-16路FXS口，功耗<18W。说明书标题是SOT600-IAD说明书，正文写了SOT600-IAD(S)、8-16路电话和205mm X 173.5mm X 44mm。产品页固定16口和彩页、说明书的8-16对不上，尺寸305和205也对不上。没有只删掉对不上的那一栏再写入。COM是管理口，没有写成固定口。没有从44毫米换算成1U。"),
    ("NET-13719", "申瓯通信/Shenou", "SOT600-IAD-U", "https://www.shenou.com/product/26.html", "没有并进其他SOT600-IAD型号。官网产品页标题是SOT600-IAD-128U，正文写了SOT600-IAD-U系列和1U标准机箱，标题不是库内整串。中关村参数页标题是申瓯SOT600-IAD-U 语音网关 32FXS/64FXS/96FXS/128FXS/参数，带了品牌前缀，口数也是可变范围。"),
    ("NET-13720", "申瓯通信/Shenou", "SOT600-IAD（3S）", "https://www.shenou.com/product/27.html", "全角括号没有改成半角。没有并进其他SOT600-IAD型号。官网产品页标题是SOT600-IAD-3S，正文写了SOT600-IAD(3S)和SOT600-IAD（3），都不是库内整串。系列彩页规格表这一列是SOT600-IAD (3S)，半角括号前面还有空格。中关村标题是申瓯SOT600-IAD（3S）语音网关 8到56FXS，带了品牌前缀。"),
    ("NET-13721", "申瓯通信/Shenou", "SOT600-SIP-GW", "https://www.shenou.com/product/28.html", "没有并进其他SOT600型号。官网产品页标题是SOT600 SIP-GW，中间是空格。规格表型号是SOT600SIP-GW，少了连字符。彩页标题是SIP GW，规格表型号是SOC8030-GW和SOC600-GW。都不是库内整串。中关村标题是申瓯SOT600-SIP-GW数字中继网关，带了品牌前缀。"),
    ("NET-13722", "神州强科/cnqiangke", "JSY3000-XX(4*E1+1008分机)", "http://www.cnqiangke.com/cases-333.aspx", "星号和加号没有改。官网产品展示列出SH-3000、JSY-2000HC、JSY-2000HB，没有JSY3000。中关村标题是神州强科JSY3000-XX(4*E1+1008分机)，带了品牌前缀。"),
    ("NET-13727", "双士达/Sunstarcom", "Seerin TA100", "http://www.sunstarcom.cn/project/", "没有改成TA100，也没有并进Seerin TA200、TA400、TA410、TA800或TA810。官网产品中心没有Seerin TA100。中关村标题是sunstarcom Seerin TA100，带了品牌前缀。"),
    ("NET-13728", "双士达/Sunstarcom", "Seerin TA200", "http://www.sunstarcom.cn/project/", "没有改成TA200，也没有并进Seerin TA100、TA400、TA410、TA800或TA810。官网产品中心没有Seerin TA200。中关村标题是sunstarcom Seerin TA200，带了品牌前缀。"),
    ("NET-13734", "双士达/Sunstarcom", "TA400", "http://www.sunstarcom.cn/project/", "没有并进TA410或其他TA型号。官网产品中心没有TA400。中关村也没有打开标题正好是TA400的参数页。"),
    ("NET-13735", "双士达/Sunstarcom", "TA410", "http://www.sunstarcom.cn/project/", "没有并进TA400或其他TA型号。官网产品中心没有TA410。中关村标题是sunstarcom TA410模拟语音网关，带了品牌前缀，还多了模拟语音网关。"),
    ("NET-13736", "双士达/Sunstarcom", "TA800", "http://www.sunstarcom.cn/project/", "没有并进TA810或其他TA型号。官网产品中心没有TA800。中关村标题是sunstarcom TA800模拟语音网关，带了品牌前缀，还多了模拟语音网关。"),
    ("NET-13737", "双士达/Sunstarcom", "TA810", "http://www.sunstarcom.cn/project/", "没有并进TA800或其他TA型号。官网产品中心没有TA810。中关村只在相关产品里出现sunstarcom TA810模拟语音网关，没有打开标题正好是TA810的参数页。"),
    ("NET-13738", "双士达/Sunstarcom", "U200", "http://www.sunstarcom.cn/project/post/598551/", "官网产品页标题是施音U200 IP电话交换机，带了品牌前缀，还多了IP电话交换机。页面写了最多16个模拟分机、最多16路模拟外线，口数是上限，不能写成固定口数。中关村标题是sunstarcom U200智能通信系统，带了品牌前缀。"),
    ("NET-13807", "威而信/IKE", "TC-2000VK(8外线 64分机)", "http://www.ikepbx.com/product.html", "没有并进已有规格的TC-2000DK或TC-2000T。官网当前产品列表没有TC-2000VK。说明书封面是TC-2000C/V程控电话交换机，概述写了TC-2000C/V系列，另一本封面是程控电话交换机，都不是库内整串。中关村标题是威而信TC-2000VK(8外线,64分机)，带了品牌前缀，括号里是逗号。"),
    ("NET-13851", "威谱/WP", "TDMx-2000H(16外线 128分机)", "http://wpet.com.cn/", "没有并进其他TDMx-2000H容量款，也没有并进已有规格的TDMx-2000E、TDMx-2000EX、TDMx-2000F或TDMx2000 B2型。官网当前产品卡片没有TDMx-2000H。技术手册和用户手册标题是TDMx-2000 型，不是库内整串。"),
    ("NET-13852", "威谱/WP", "TDMx-2000H(8外线 112分机)", "http://wpet.com.cn/", "没有并进其他TDMx-2000H容量款，也没有并进已有规格的TDMx-2000E、TDMx-2000EX、TDMx-2000F或TDMx2000 B2型。官网当前产品卡片没有TDMx-2000H。"),
    ("NET-13853", "威谱/WP", "TDMx-2000H(8外线 128分机)", "http://wpet.com.cn/", "没有并进其他TDMx-2000H容量款，也没有并进已有规格的TDMx-2000E、TDMx-2000EX、TDMx-2000F或TDMx2000 B2型。官网当前产品卡片没有TDMx-2000H。"),
    ("NET-13854", "威谱/WP", "TDMx-2000H(8外线 144分机)", "http://wpet.com.cn/", "没有并进其他TDMx-2000H容量款，也没有并进已有规格的TDMx-2000E、TDMx-2000EX、TDMx-2000F或TDMx2000 B2型。官网当前产品卡片没有TDMx-2000H。"),
    ("NET-13855", "威谱/WP", "TDMx-2000H(8外线 160分机)", "http://wpet.com.cn/", "没有并进其他TDMx-2000H容量款，也没有并进已有规格的TDMx-2000E、TDMx-2000EX、TDMx-2000F或TDMx2000 B2型。官网当前产品卡片没有TDMx-2000H。"),
    ("NET-13856", "威谱/WP", "TDMx-2000H(8外线 176分机)", "http://wpet.com.cn/", "没有并进其他TDMx-2000H容量款，也没有并进已有规格的TDMx-2000E、TDMx-2000EX、TDMx-2000F或TDMx2000 B2型。官网当前产品卡片没有TDMx-2000H。"),
    ("NET-13857", "威谱/WP", "TDMx-2000H(8外线 192分机)", "http://wpet.com.cn/", "没有并进其他TDMx-2000H容量款，也没有并进已有规格的TDMx-2000E、TDMx-2000EX、TDMx-2000F或TDMx2000 B2型。官网当前产品卡片没有TDMx-2000H。中关村标题是WP TDMx-2000H(8外线,192分机)，带了品牌前缀，括号里是逗号。"),
    ("NET-13858", "威谱/WP", "TDMx-2000H(8外线 80分机)", "http://wpet.com.cn/", "没有并进其他TDMx-2000H容量款，也没有并进已有规格的TDMx-2000E、TDMx-2000EX、TDMx-2000F或TDMx2000 B2型。官网当前产品卡片没有TDMx-2000H。中关村标题是WP TDMx-2000H(8外线,80分机)，带了品牌前缀，括号里是逗号。"),
    ("NET-13859", "威谱/WP", "TDMx-2000H(8外线 96分机)", "http://wpet.com.cn/", "没有并进其他TDMx-2000H容量款，也没有并进已有规格的TDMx-2000E、TDMx-2000EX、TDMx-2000F或TDMx2000 B2型。官网当前产品卡片没有TDMx-2000H。"),
    ("NET-13860", "威谱/WP", "TDMx-2000X(1000门)", "http://wpet.com.cn/", "没有并进其他TDMx。官网当前产品卡片没有TDMx-2000X。中关村标题是WP TDMx-2000X(1000门)，带了品牌前缀。"),
    ("NET-13861", "威谱/WP", "呼叫中心一体机(4外线 8分机)", "http://wpet.com.cn/", "库内整串没有改写。官网当前产品卡片没有呼叫中心一体机。中关村也没有打开标题正好是这一串的参数页。"),
    ("NET-13862", "威谱/WP", "DG20", "http://wpet.com.cn/ProductDetail/6227138.html", "没有并进其他型号。官网产品页标题是TDMx-2000 DG，不是库内整串。中关村标题是威谱DG20 4进16出，带了品牌前缀，还多了4进16出。"),
    ("NET-13863", "威谱/WP", "TDMx-2000 DC200 (16外线120分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，写了容量总端口190个，外线、分机任意搭配，不是库内整串，口数也是可变范围。技术手册标题是TDMx-2000 型，写了DC200系列主机基本配置4外线24分机、最大194端口，也不是库内整串。中关村标题是威谱TDMx-2000 DC200 16外线64分机这类写法，带了品牌前缀，没有括号。"),
    ("NET-13864", "威谱/WP", "TDMx-2000 DC200 (16外线152分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。"),
    ("NET-13865", "威谱/WP", "TDMx-2000 DC200 (16外线64分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。中关村标题是威谱TDMx-2000 DC200 16外线64分机，带了品牌前缀，没有括号。"),
    ("NET-13866", "威谱/WP", "TDMx-2000 DC200 (16外线80分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。"),
    ("NET-13867", "威谱/WP", "TDMx-2000 DC200 (16外线96分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。"),
    ("NET-13868", "威谱/WP", "TDMx-2000 DC200 (24外线128分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。"),
    ("NET-13869", "威谱/WP", "TDMx-2000 DC200 (24外线64分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。"),
    ("NET-13870", "威谱/WP", "TDMx-2000 DC200 (24外线80分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。"),
    ("NET-13871", "威谱/WP", "TDMx-2000 DC200 (24外线96分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。"),
    ("NET-13872", "威谱/WP", "TDMx-2000 DC200 (32外线128分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。中关村标题是威谱TDMx-2000 DC200 32外线128分机，带了品牌前缀，没有括号。"),
    ("NET-13873", "威谱/WP", "TDMx-2000 DC200 (32外线80分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。"),
    ("NET-13874", "威谱/WP", "TDMx-2000 DC200 (32外线96分机)", "http://wpet.com.cn/ProductDetail/6227122.html", "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款。官网产品页标题是TDMx-2000 DC200，不是库内整串。"),
]
ORDER = [item[0] for item in MODELS]
EXPECTED_MODELS = {item[0]: item[2] for item in MODELS}
EXPECTED_BRANDS = {item[0]: item[1] for item in MODELS}
REVIEW = {"NET-13717", "NET-13718"}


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
    if counts != {"仍未找到": 48, "待核": 2}:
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


def range_ids(start: str, end: str) -> list[str]:
    first = int(start.split("-")[1])
    last = int(end.split("-")[1])
    return [f"NET-{num}" for num in range(first, last + 1)]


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
    for start, end in SKIP_RANGES:
        for standard_id in range_ids(start, end):
            item = one(db, standard_id)
            if not item.spec_product_id or item.rack_units is not None:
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
    if detail.cell(8168, 2).value != "NET-13704" or detail.cell(8168, 4).value != "SOC9000(80外线，1200分机)" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 622 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9918:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9918, 2).value != "NET-13384" or pending.cell(622, 2).value != "NET-13685":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (8167, 8168)}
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
    if detail.cell(8168, 2).value != "NET-13704" or detail.cell(8169, 2).value != "NET-13705" or detail.cell(8218, 2).value != "NET-13874" or detail.cell(8219, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(8181, 2).value != "NET-13717" or detail.cell(8182, 2).value != "NET-13718":
        raise SystemExit("待核行不对")
    if last_filled(pending) != 624 or pending.cell(623, 2).value != "NET-13717" or pending.cell(624, 2).value != "NET-13718":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9918 or params.cell(9918, 2).value != "NET-13384":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P8218"
    params.auto_filter.ref = "A1:H9918"
    pending.auto_filter.ref = "A1:F624"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 48，待核 2，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。窗口里已有规格的跳过没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 0, 48, 2, 0)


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

"""追加 NET-13584 到 NET-13653 这 50 条。窗口里已有规格的跳过不改。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b164"
START = 8069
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
)
SKIP = {
    "NET-13566": (43193, 1),
    "NET-13590": (43243, 1),
    "NET-13592": (43181, 1),
    "NET-13601": (43116, 4),
    "NET-13604": (43257, 1),
    "NET-13605": (43234, 1),
    "NET-13606": (43186, 1),
    "NET-13607": (43258, 1),
    "NET-13625": (44883, None),
    "NET-13631": (43094, 7),
    "NET-13633": (43190, None),
    "NET-13634": (43307, 1),
    "NET-13635": (43175, None),
    "NET-13636": (43261, 1),
    "NET-13637": (43194, None),
    "NET-13638": (43236, 1),
    "NET-13639": (43237, None),
    "NET-13640": (43173, 4),
    "NET-13641": (43214, 1),
    "NET-13642": (43215, None),
    "NET-13646": (43259, 1),
}
FROZEN_IDS = list(range(47764, 47788)) + [47789, 47790, 47792, 47793, 47794, 47795, 47796, 47797, 47798, 47799]
SKIP_FIELDS = (("形态/机架高度(U)", "1U"), ("来源分级", "A"), ("证据存档文件", "E_程控与光传输及其他/NET-13566_HJ-E800IAD_8FXO_16FXO_32FXO_20261128.html"))
MODELS = [
    ("NET-13584", "华为/HUAWEI", "eSpace U1960", "https://support.huawei.com/enterprise/zh/intelligent-collaboration/espace-u1960-pid-8057951", "没有并进eSpace U1981、eSpace U2980、eSpace U2990或eSpace ECS，也没有改成U1960。支持页标题是eSpace U1960，但列表没有写固定口或U。文档要客户账号。官网手册标题是华为IP PBX eSpace U1960，不是库内整串。中关村标题是华为eSpace U1960，带了品牌前缀。"),
    ("NET-13585", "华为/HUAWEI", "eSpace U1981", "https://support.huawei.com/enterprise/zh/intelligent-collaboration/espace-u1981-pid-19949912", "没有并进eSpace U1960、eSpace U2980、eSpace U2990或eSpace ECS，也没有改成U1981。支持页标题是eSpace U1981，但列表没有写固定口或U。文档要客户账号。中关村标题是华为eSpace U1981，带了品牌前缀。"),
    ("NET-13586", "华为/HUAWEI", "eSpace U2980", "https://support.huawei.com/enterprise/zh/integrated-communications-platform/espace-u2980-pid-7240963", "没有并进eSpace U1960、eSpace U1981、eSpace U2990或eSpace ECS，也没有改成U2980。支持页标题是eSpace U2980，但列表没有写固定口或U。文档要客户账号。官网手册标题是华为IP PBX eSpace U2980，不是库内整串。中关村标题是华为eSpace U2980，带了品牌前缀。"),
    ("NET-13587", "华为/HUAWEI", "eSpace U2990", "https://support.huawei.com/enterprise/zh/integrated-communications-platform/espace-u2990-pid-8050041", "没有并进eSpace U1960、eSpace U1981、eSpace U2980或eSpace ECS，也没有改成U2990。支持页标题是eSpace U2990，但列表没有写固定口或U。文档要客户账号。中关村标题是华为eSpace U2990，带了品牌前缀。"),
    ("NET-13588", "华为/HUAWEI", "eSpace ECS", "https://support.huawei.com/enterprise/zh/intelligent-collaboration/espace-ecs-pid-21126556", "没有并进eSpace U1960、eSpace U1981、eSpace U2980或eSpace U2990。支持页标题是eSpace ECS，但列表没有写固定口或U。文档要客户账号。技术规格链接打开后是页面不存在。"),
    ("NET-13589", "华为/HUAWEI", "eSpace IAD 1224", "https://support.huawei.com/enterprise/zh/intelligent-collaboration/espace-iad-pid-15259", "中间空格没有改成eSpace IAD1224。支持页标题是eSpace IAD，不是库内整串。备件手册标题是eSpace IAD1224，少了空格，要客户账号。官网手册规格表列名是eSpace IAD1224，不是库内整串。京东标题带了品牌前缀和营销后缀。"),
    ("NET-13591", "华盈/huaying", "IP PBX UC1930", "https://www.hyuc.cn/", "没有并进IP PBX UC1981，也没有并进已有规格的IP PBX UC1910或IP PBX UC1960。华盈官网这次没有打开正文。中关村标题是华盈IP PBX UC1930，带了品牌前缀。"),
    ("NET-13593", "华盈/huaying", "IP PBX UC1981", "https://www.hyuc.cn/", "没有并进IP PBX UC1930，也没有并进已有规格的IP PBX UC1910或IP PBX UC1960。华盈官网这次没有打开正文。中关村对比页不能用。"),
    ("NET-13594", "康优凯欣/kykxcom", "IAD900-16FXS", "https://www.kykxcom.com/index.php/Show/index/cid/395/id/814.html", "没有并进IAD900-32FXS、IAD900-4E1、IAD900-4FXS、IAD900-8FXO或IAD900-8FXS。中文官网规格表列名是KYKX900-16FXS，不是库内整串，没有抄它的口数。英文产品列表没有IAD900-16FXS。中关村标题是康优凯欣IAD900-16FXS语音网关，带了品牌前缀。"),
    ("NET-13595", "康优凯欣/kykxcom", "IAD900-32FXS", "https://kykxcom.com/en/index.php?s=%2FMobile%2FShow%2Findex%2Fcid%2F395%2Fid%2F827.html", "没有并进IAD900-16FXS、IAD900-4E1、IAD900-4FXS、IAD900-8FXO或IAD900-8FXS。英文页标题是IAD900-32FXS，但打开后没有写固定口或U。中文官网规格表列名是KYKX900-32FXS，不是库内整串。"),
    ("NET-13596", "康优凯欣/kykxcom", "IAD900-4E1", "https://www.kykxcom.com/index.php/Show/index/cid/395/id/818.html", "没有并进IAD900-16FXS、IAD900-32FXS、IAD900-4FXS、IAD900-8FXO或IAD900-8FXS。中文官网规格表列名是KYKX900-4E1，不是库内整串。英文产品列表没有IAD900-4E1。"),
    ("NET-13597", "康优凯欣/kykxcom", "IAD900-4FXS", "https://www.kykxcom.com/index.php/Show/index/cid/395/id/814.html", "没有并进IAD900-16FXS、IAD900-32FXS、IAD900-4E1、IAD900-8FXO或IAD900-8FXS。中文官网规格表列名是KYKX900-4FXS，不是库内整串。英文产品列表没有IAD900-4FXS。"),
    ("NET-13598", "康优凯欣/kykxcom", "IAD900-8FXO", "https://kykxcom.com/en/", "没有并进IAD900-16FXS、IAD900-32FXS、IAD900-4E1、IAD900-4FXS或IAD900-8FXS。英文产品列表有IAD900-4FXO，不是库内整串。中文方案页写的是FXO模拟中继网关（支持8FXO），不是库内整串。"),
    ("NET-13599", "康优凯欣/kykxcom", "IAD900-8FXS", "https://www.kykxcom.com/index.php/Show/index/cid/395/id/814.html", "没有并进IAD900-16FXS、IAD900-32FXS、IAD900-4E1、IAD900-4FXS或IAD900-8FXO。中文官网规格表列名是KYKX900-8FXS，不是库内整串。英文产品列表没有IAD900-8FXS。"),
    ("NET-13600", "康优凯欣/kykxcom", "IMS9000", "https://www.kykxcom.com/index.php/Show/index/cid/254/id/515.html", "没有并进商路IMS9000。康优凯欣官网标题是IMS9000软交换调度系统-构架灵活,功能强大!，不是库内整串。中关村标题是康优凯欣IMS9000软交换调度系统，带了品牌前缀。"),
    ("NET-13602", "康优凯欣/kykxcom", "IPPBX9000-S500", "https://www.kykxcom.com/index.php/Show/index/cid/219/id/809.html", "没有并进IPPBX9000-S600，也没有并进已有规格的IPPBX9000-S1000、IPPBX9000-UC100、IPPBX9000-UC200、IPPBX9000-UC300或IPPBX9000-UC600。官网规格表列名正好是IPPBX9000-S500，写了1个WAN、2个LAN、4个E1/T1、单机最大满配128FXS/FXO，以及443*356*64mm <1.5U。模拟口是最大满配，不能写成固定口数。没有只写机箱高度。中关村标题带了品牌前缀。"),
    ("NET-13603", "康优凯欣/kykxcom", "IPPBX9000-S600", "https://www.kykxcom.com/index.php/Show/index/cid/219/id/810.html", "没有并进IPPBX9000-S500，也没有并进已有规格的IPPBX9000-S1000、IPPBX9000-UC100、IPPBX9000-UC200、IPPBX9000-UC300或IPPBX9000-UC600。官网规格表列名正好是IPPBX9000-S600，写了1个WAN、2个LAN、4个E1/T1、单机最大满配256FXS/FXO、功率200W，以及443*356*108mm <12U。108毫米对不上12U，模拟口也是最大满配。没有只写机箱高度。"),
    ("NET-13608", "康优凯欣/kykxcom", "KYKX1000", "https://www.kykxcom.com/index.php/Show/index/cid/219/id/837.html", "官网标题是KYKX1000软交换系统，不是库内整串。英文列表是KYKX1000，页面没有写固定口或U。"),
    ("NET-13609", "康优凯欣/kykxcom", "KYKX9000", "https://www.kykxcom.com/index.php/Show/index/cid/481/id/824.html", "没有并进带容量后缀的写法。官网标题是KYKX9000程控交换机（16~10000门+），不是库内整串。"),
    ("NET-13610", "康优凯欣/kykxcom", "KYKX9000（160外线1200内线）", "https://www.kykxcom.com/index.php/Show/index/cid/481/id/824.html", "全角括号没有改。没有并进KYKX9000或其他容量款。官网标题不是库内整串。中关村标题带了品牌前缀和IP多媒体数字程控交换机。"),
    ("NET-13611", "康优凯欣/kykxcom", "KYKX9000（64外线512内线）", "https://www.kykxcom.com/index.php/Show/index/cid/481/id/824.html", "没有并进KYKX9000或其他容量款。官网标题不是库内整串。"),
    ("NET-13612", "康优凯欣/kykxcom", "KYKX9000（96外线1024IP分机）", "https://www.kykxcom.com/index.php/Show/index/cid/481/id/824.html", "没有并进KYKX9000或其他容量款。官网标题不是库内整串。"),
    ("NET-13613", "康优凯欣/kykxcom", "KYKX9000（96外线768IP分机）", "https://www.kykxcom.com/index.php/Show/index/cid/481/id/824.html", "没有并进KYKX9000或其他容量款。中关村标题是康优凯欣KYKX9000IP多媒体数字程控交换机 （96外线768IP分机），带了品牌前缀。"),
    ("NET-13614", "康优凯欣/kykxcom", "KYKX9000-U3（16外线160内线）", "https://www.kykxcom.com/index.php/Show/index/cid/481/id/843.html", "没有并进其他KYKX9000-U3容量款。官网标题是KYKX9000-U3程控电话交换机（8~256门），不是库内整串。"),
    ("NET-13615", "康优凯欣/kykxcom", "KYKX9000-U3（16外线80内线）", "https://www.kykxcom.com/index.php/Show/index/cid/481/id/843.html", "没有并进其他KYKX9000-U3容量款。官网标题不是库内整串。"),
    ("NET-13616", "康优凯欣/kykxcom", "KYKX9000-U3（24外线120内线）", "https://www.kykxcom.com/index.php/Show/index/cid/481/id/843.html", "没有并进其他KYKX9000-U3容量款。官网标题不是库内整串。"),
    ("NET-13617", "康优凯欣/kykxcom", "KYKX9000-UC10240", "https://www.kykxcom.com/index.php/Show/index/cid/219/id/841.html", "没有并进KYKX9000-UC128 IPPBX、KYKX9000-UC256、KYKX9000-UC512或KYKX9000-UC。官网标题是KYKX9000-UC1024 IPPBX（IP电话交换机），不是库内整串。"),
    ("NET-13618", "康优凯欣/kykxcom", "KYKX9000-UC128 IPPBX", "https://www.kykxcom.com/index.php/Show/index/cid/219/id/834.html", "没有并进KYKX9000-UC10240、KYKX9000-UC256、KYKX9000-UC512或KYKX9000-UC。官网标题正好是KYKX9000-UC128 IPPBX，但打开后没有写固定口或U。"),
    ("NET-13619", "康优凯欣/kykxcom", "KYKX9000-UC256", "https://www.kykxcom.com/index.php/Show/index/cid/219/id/835.html", "没有并进KYKX9000-UC10240、KYKX9000-UC128 IPPBX、KYKX9000-UC512或KYKX9000-UC。官网标题带了IP电话交换机或S后缀，不是库内整串。"),
    ("NET-13620", "康优凯欣/kykxcom", "KYKX9000-UC512", "https://www.kykxcom.com/index.php/Show/index/cid/219/id/840.html", "没有并进KYKX9000-UC10240、KYKX9000-UC128 IPPBX、KYKX9000-UC256或KYKX9000-UC。官网标题是KYKX9000-UC512 IP电话交换机，不是库内整串。"),
    ("NET-13621", "康优凯欣/kykxcom", "KYKX9000-UC", "https://www.kykxcom.com/index.php/Show/index/cid/219/id/841.html", "没有并进KYKX9000-UC10240、KYKX9000-UC128 IPPBX、KYKX9000-UC256或KYKX9000-UC512。官网检索到的是带容量后缀的写法，不是库内整串。"),
    ("NET-13622", "康优凯欣/kykxcom", "KYKX9900-D3（16外线32路IP分机64路内线）", "https://www.kykxcom.com/index.php/Show/index/cid/482/id/844.html", "没有并进其他KYKX9900-D3容量款，也没有并进已有规格的KYKX9900-D3（24外线64路IP分机64路FXS）。官网标题是KYKX9900-D3程控调度机（8~256路），不是库内整串。"),
    ("NET-13623", "康优凯欣/kykxcom", "KYKX9900-D3（16外线96内线）", "https://www.kykxcom.com/index.php/Show/index/cid/482/id/844.html", "没有并进其他KYKX9900-D3容量款。官网标题不是库内整串。"),
    ("NET-13624", "康优凯欣/kykxcom", "KYKX9900-D3（24外线128内线）", "https://www.kykxcom.com/index.php/Show/index/cid/482/id/844.html", "没有并进其他KYKX9900-D3容量款。官网标题不是库内整串。"),
    ("NET-13626", "康优凯欣/kykxcom", "KYKX9900D（128路IPO-1024IP分机）", "https://kykxcom.com/en/index.php?s=%2FMobile%2FShow%2Findex%2Fcid%2F482%2Fid%2F836.html", "没有并进KYKX9900D或其他容量款。英文页标题是KYKX9900D，不是这一条容量款。中文页标题是KYKX9900 调度机（16~10000门+），不是库内整串。"),
    ("NET-13627", "康优凯欣/kykxcom", "KYKX9900D（128外线960内线）", "https://kykxcom.com/en/index.php?s=%2FMobile%2FShow%2Findex%2Fcid%2F482%2Fid%2F836.html", "没有并进KYKX9900D或其他容量款。官网标题不是库内整串。"),
    ("NET-13628", "康优凯欣/kykxcom", "KYKX9900D（2路PCM-512IP分机-64路FXS-64路录音）", "https://kykxcom.com/en/index.php?s=%2FMobile%2FShow%2Findex%2Fcid%2F482%2Fid%2F836.html", "没有并进KYKX9900D或其他容量款。官网标题不是库内整串。"),
    ("NET-13629", "康优凯欣/kykxcom", "KYKX9900D（56外线320内线）", "https://kykxcom.com/en/index.php?s=%2FMobile%2FShow%2Findex%2Fcid%2F482%2Fid%2F836.html", "没有并进KYKX9900D或其他容量款。官网标题不是库内整串。"),
    ("NET-13630", "康优凯欣/kykxcom", "KYKX9900D", "https://kykxcom.com/en/index.php?s=%2FMobile%2FShow%2Findex%2Fcid%2F482%2Fid%2F836.html", "没有并进带容量后缀的写法。英文页标题正好是KYKX9900D，写了19-inch 6U，以及16 lines to 10,240 lines。口数是可变范围，不能写成固定口数。没有只写机箱高度。中文页标题是KYKX9900 调度机（16~10000门+），不是库内整串。"),
    ("NET-13632", "日本电气/NEC", "SL1000（8外线 96分机）", "https://cn.nec.com/zh_CN/press/2011/021.html", "全角括号和中间空格没有改成SL1000。NEC官网新闻写的是SL1000，标准配置是8外线，16分机，不是库内整串。中关村标题是NEC SL1000（8外线,96分机），带了品牌前缀，括号里是英文逗号。"),
    ("NET-13643", "商路/LVswitch", "IMS9000", "https://www.lvswitches.com/product/ims9000-voip-softswitch-system.html", "没有并进康优凯欣IMS9000。英文规格表列名正好是IMS9000，写了2个RJ45千兆口和1U，额定电源输入200W不是整机功耗。中文彩页标题正好是IMS9000，同一份写了3个RJ45千兆口、2个SFP千兆口，一处写2U，另一处写1U，最大功率350W。两份官网文档同一栏对不上。中文产品页标题正好是IMS9000，但正文没有写固定口或U。"),
    ("NET-13644", "商路/LVswitch", "IP PBX3000", "https://www.lvswitches.com/product/ip-pbx-3000.html", "没有并进IP PBX6000或IP PBX8000，也没有并进已有规格的IP PBX800。英文页标题正好是IP PBX3000，写了3个千兆口、最大模拟口128、≤1.5U和最大功率150W。旧款中文彩页标题正好是IP PBX3000，写了1个WAN、2个LAN、4个E1/T1、1.5U和最大功率150W。新版彩页标题正好是IP PBX3000，写了2个千兆LAN、1.5U和功耗35~200W。两份官网文档同一栏对不上，模拟口也是最大或可扩展。中文产品页标题是IP PBX3000（旧款），不是库内整串。中关村标题带了品牌前缀。"),
    ("NET-13645", "商路/LVswitch", "IP PBX6000", "https://www.lvswitches.com/product/ip-pbx-6000-ippbx-phone-systems.html", "没有并进IP PBX3000或IP PBX8000，也没有并进已有规格的IP PBX800。英文页标题正好是IP PBX6000，写了3个千兆口、最大模拟口256、≤2.5U和最大功率200W。中文彩页标题正好是IP PBX6000，写了1个WAN、2个LAN、4个E1/T1、2.5U和最大功率200W。两份官网文档同一栏对不上，模拟口也是最大满配。"),
    ("NET-13647", "商路/LVswitch", "IP PBX8000", "https://www.lvswitches.com/product/ip-pbx-8000-IPPBX-systems.html", "没有并进IP PBX3000或IP PBX6000，也没有并进已有规格的IP PBX800。英文页标题正好是IP PBX8000，同一页写了最大模拟口384和最大FXS 84。旧款中文彩页标题正好是IP PBX8000，写了1个WAN、2个LAN、4或8个E1/T1、单机满配最大384、4.5U和最大功率300W。新版彩页标题正好是IP PBX8000，写了2个千兆LAN、最大扩展448路、4U和功耗35~300W。两份官网文档同一栏对不上，口数也是最大或可变范围。"),
    ("NET-13648", "申瓯通信/Shenou", "SX9000U5", "https://www.shenou.com/Search.html?keyword=SX9000U5", "申瓯官网检索没有打开标题正好是SX9000U5的产品页。中关村和太平洋没有打开标题正好是这一串的参数页。"),
    ("NET-13649", "申瓯通信/Shenou", "EIA2008C", "https://www.shenou.com/Search.html?keyword=EIA2008C", "申瓯官网检索没有打开标题正好是EIA2008C的产品页。太平洋写的是优通UCOM企业宝EIA2004C，不是库内整串。"),
    ("NET-13650", "申瓯通信/Shenou", "JSY2000-06M", "https://www.shenou.com/download_1/8.html", "没有并进JSY2000-06M(16外线，48分机)、JSY2000-06M(16外线，112分机)或JSY2000-06M(16外线，176分机)。官网产品页标题是JSY2000-06M数字程控交换机，手册标题是JSY2000-06M数字程控用户交换机，都不是库内整串。手册功耗写的是50W～500W，视分机数量而变化，不是固定功耗。"),
    ("NET-13651", "申瓯通信/Shenou", "JSY2000-06M(16外线，48分机)", "https://www.shenou.com/download_1/8.html", "半角括号和中文逗号没有改。没有并进JSY2000-06M或其他容量款。官网和手册标题都不是库内整串。中关村标题是申瓯JSY2000-06M(16外线，48分机)，带了品牌前缀。"),
    ("NET-13652", "申瓯通信/Shenou", "JSY2000-06M(16外线，112分机)", "https://www.shenou.com/download_1/8.html", "没有并进JSY2000-06M或其他容量款。官网和手册标题都不是库内整串。"),
    ("NET-13653", "申瓯通信/Shenou", "JSY2000-06M(16外线，176分机)", "https://www.shenou.com/download_1/8.html", "没有并进JSY2000-06M或其他容量款。官网和手册标题都不是库内整串。"),
]
ORDER = [item[0] for item in MODELS]
EXPECTED_MODELS = {item[0]: item[2] for item in MODELS}
EXPECTED_BRANDS = {item[0]: item[1] for item in MODELS}
REVIEW = {
    "NET-13602", "NET-13603", "NET-13630", "NET-13643", "NET-13644", "NET-13645", "NET-13647",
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
    if counts != {"仍未找到": 43, "待核": 7}:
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
    skip_product = db.get(DeviceSpecProduct, 43193)
    if skip_product is None or skip_product.model != "HJ-E800IAD （8FXO/16FXO/32FXO）" or fields_of(db, 43193) != SKIP_FIELDS:
        raise RuntimeError(43193)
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
    if detail.cell(8068, 2).value != "NET-13583" or detail.cell(8068, 4).value != "eSpace U1930" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 610 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9918:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9918, 2).value != "NET-13384" or pending.cell(610, 2).value != "NET-13532":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (8067, 8068)}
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
    if detail.cell(8068, 2).value != "NET-13583" or detail.cell(8069, 2).value != "NET-13584" or detail.cell(8118, 2).value != "NET-13653" or detail.cell(8119, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(8074, 2).value != "NET-13589" or detail.cell(8075, 2).value != "NET-13591":
        raise SystemExit("跳过行不对")
    if last_filled(pending) != 617 or pending.cell(611, 2).value != "NET-13602" or pending.cell(617, 2).value != "NET-13647":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9918 or params.cell(9918, 2).value != "NET-13384":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P8118"
    params.auto_filter.ref = "A1:H9918"
    pending.auto_filter.ref = "A1:F617"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 43，待核 7，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。窗口里已有规格的跳过没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 0, 43, 7, 0)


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

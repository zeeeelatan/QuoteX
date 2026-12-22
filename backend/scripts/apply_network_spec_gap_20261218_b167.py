"""追加 NET-13875 到 NET-13933 窗口里的 50 条。窗口里已有规格的跳过不改。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b167"
START = 8219
MISS = (
    "中关村标题带厂商品牌前缀，不是库内整串，没有采用。"
    "对比页不能用。京东这次打开的是验证页，没有打开标题正好是库内整串的商品页。"
    "太平洋这次打开的是超时页，没有打开标题正好是库内整串的参数页。"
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
    "SOT600-IAD-M", "SOT600-IAD-S",
)
SKIP = {
    "NET-13695": (44924, None),
    "NET-13902": (43182, 3),
    "NET-13903": (43185, 3),
    "NET-13904": (43184, 3),
    "NET-13907": (43187, 3),
    "NET-13908": (43178, 3),
    "NET-13909": (43174, 3),
    "NET-13912": (44882, None),
    "NET-13925": (43112, 1),
    "NET-13926": (43166, 1),
}
EMPTY_RACK_SPECS = (47790, 47792, 47798, 47799)
FROZEN_IDS = [spec_id for spec_id in range(47764, 47800) if spec_id not in {47788, 47791}]
DC200 = "括号前的空格和括号里没有空格的写法都没有改。没有并进其他DC200容量款，也没有并进上一批仍未找到的DC200容量款。官网产品页标题是TDMx-2000 DC200，写了容量总端口190个，外线、分机任意搭配，不是库内整串，口数也是可变范围。技术手册标题是TDMx-2000 型，写了DC200系列主机基本配置4外线24分机、最大194端口，也不是库内整串。"
MODELS = [
    ("NET-13875", "威谱/WP", "TDMx-2000 DC200 (4外线48分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200 + "中关村标题是威谱TDMx-2000 DC200 4外线48分机，带了品牌前缀，没有括号。"),
    ("NET-13876", "威谱/WP", "TDMx-2000 DC200 (4外线64分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200 + "中关村相关型号写成威谱TDMx-2000 DC200 4外线64分机，带了品牌前缀，没有括号。"),
    ("NET-13877", "威谱/WP", "TDMx-2000 DC200 (4外线80分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200),
    ("NET-13878", "威谱/WP", "TDMx-2000 DC200 (4外线96分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200),
    ("NET-13879", "威谱/WP", "TDMx-2000 DC200 (8外线120分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200),
    ("NET-13880", "威谱/WP", "TDMx-2000 DC200 (8外线152分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200),
    ("NET-13881", "威谱/WP", "TDMx-2000 DC200 (8外线168分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200),
    ("NET-13882", "威谱/WP", "TDMx-2000 DC200 (8外线48分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200),
    ("NET-13883", "威谱/WP", "TDMx-2000 DC200 (8外线64分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200),
    ("NET-13884", "威谱/WP", "TDMx-2000 DC200 (8外线80分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200),
    ("NET-13885", "威谱/WP", "TDMx-2000 DC200 (8外线96分机)", "http://wpet.com.cn/ProductDetail/6227122.html", DC200),
    ("NET-13886", "威谱/WP", "TDMx2000/D100 20进56出", "http://wpet.com.cn/ProductDetail/6619488.html", "斜杠没有改。没有并进TDMx-2000，也没有并进TDMx2000/D200或TDMx2000/DE60。官网产品页标题是D100，正文写了TDMx-2000 D100系列，不是库内整串。技术手册标题是TDMx-2000 型，写了D100系列标准型主机基本配置为4外线16分机、满容量配置为4外线88分机，也不是库内整串。中关村标题是威谱TDMx2000/D100 20进56出，带了品牌前缀。中关村参数写了外线容量24、分机总容量88，和标题20进56出对不上，没有采用。"),
    ("NET-13887", "威谱/WP", "TDMx2000/D200 32进128出", "http://wpet.com.cn/ProductDetail/6620744.html", "斜杠没有改。没有并进TDMx-2000，也没有并进TDMx2000/D100或TDMx2000/DE60。官网产品页标题是D200，不是库内整串。技术手册标题是TDMx-2000 型，写了D200系列主机基本配置8外线32分机，也不是库内整串。中关村标题是威谱TDMx2000/D200 32进128出，带了品牌前缀。"),
    ("NET-13888", "威谱/WP", "TDMx2000/DE60 16进64出", "http://wpet.com.cn/ProductDetail/6227133.html", "斜杠没有改。没有并进TDMx-2000，也没有并进TDMx2000/D100或TDMx2000/D200。官网产品页标题是TDMx-2000 DE60，不是库内整串。技术手册标题是TDMx-2000 型，写了DE60系列基本配置为4外线8分机、满容量配置为8外线48分机，也不是库内整串。中关村标题是威谱TDMx2000/DE60 16进64出，带了品牌前缀。"),
    ("NET-13889", "小犇科技/Shollper", "SPX100--300SIP", "https://www.shollper.com/jiaohuanji/ippbx100.html", "双连字符没有改成单连字符。没有并进SPX200--600SIP或SPX30--30SIP。官网当前产品页标题是SPC6600 SPX100 IPPBX网络电话交换机，写了标准1U、最大300个SIP中继和1000 SIP账户，不是库内整串。旧地址917返回错误信息。中关村标题是小犇科技IPPBX数字程控电话交换机SPX100--300SIP中继/可扩1000SIP账户，带了品牌前缀，还多了IPPBX数字程控电话交换机和中继说明。规格表型号是SPX100。"),
    ("NET-13890", "小犇科技/Shollper", "SPX200--600SIP", "https://www.shollper.com/jiaohuanji/", "双连字符没有改成单连字符。没有并进SPX100--300SIP或SPX30--30SIP。官网当前交换机列表没有SPX200，现有页是SPC6600 SPX300 IPPBX网络电话交换机。旧地址918返回错误信息。中关村标题是小犇科技IPPBX数字程控电话交换机SPX200--600SIP中继/可扩2000SIP账户，带了品牌前缀。规格表型号是SPX200。"),
    ("NET-13891", "小犇科技/Shollper", "SPX30--30SIP", "https://www.shollper.com/jiaohuanji/ippbx30.html", "双连字符没有改成单连字符。没有并进SPX100--300SIP或SPX200--600SIP。官网当前产品页标题是SPC6600 SPX30 IPPBX网络电话交换机，写了标准1U、最大30个SIP中继和300 SIP账户，不是库内整串。旧地址916返回错误信息。中关村列表标题是小犇科技IPPBX数字程控电话交换机SPX30--30SIP中继/300SIP账户，带了品牌前缀。"),
    ("NET-13892", "小犇科技/Shollper", "KTA152", "https://www.shollper.com/kuangyong/kta152ouheqi.html", "官网产品页标题是KTA152 矿用安全耦合器，写了19英寸3U、单板4路无源耦合器、单框最大为64路，标题不是库内整串，口数也是可变范围。中关村标题是小犇科技KTA152矿用安全耦合器 （防爆本安型）24路需搭配本安型数字程控调度机-单框可扩展64路，带了品牌前缀。规格表型号是KTA152。"),
    ("NET-13893", "小犇科技/Shollper", "KTJ132(32外线256内线)", "https://www.shollper.com/kuangyong/ktj132kuangyongdiaoduji.html", "没有并进其他KTJ132容量款。官网产品页标题是KTJ132地面输出本安型数字调度机，写了19寸6U、支持16路扩展至256、512、768、1024、1792、2048、4096路，不是库内整串，口数也是可变范围。手册型号是KTJ132，也不是库内整串。"),
    ("NET-13894", "小犇科技/Shollper", "KTJ132(64外线768内线)", "https://www.shollper.com/kuangyong/ktj132kuangyongdiaoduji.html", "没有并进其他KTJ132容量款。官网产品页标题是KTJ132地面输出本安型数字调度机，不是库内整串。手册型号是KTJ132。"),
    ("NET-13895", "小犇科技/Shollper", "KTJ132(128外线1024IP分机)", "https://www.shollper.com/kuangyong/ktj132kuangyongdiaoduji.html", "没有并进其他KTJ132容量款。官网产品页标题是KTJ132地面输出本安型数字调度机，不是库内整串。中关村标题是小犇科技KTJ132煤矿用融合通信本安型数字程控调度机 (128外线1024IP分机)-语音/视频/广播/集群/预案/报警/GIS调度，带了品牌前缀，还多了煤矿用融合通信本安型数字程控调度机和调度说明。规格表外线容量写成124，和标题128对不上。"),
    ("NET-13896", "小犇科技/Shollper", "KTJ132(96外线512内线96路录音)", "https://www.shollper.com/kuangyong/ktj132kuangyongdiaoduji.html", "没有并进其他KTJ132容量款。官网产品页标题是KTJ132地面输出本安型数字调度机，不是库内整串。中关村标题是小犇科技KTJ132煤矿用融合通信本安型数字程控调度机 (96外线512内线96路录音)-视频/广播/集群/预案/报警/GIS调度，带了品牌前缀。"),
    ("NET-13897", "小犇科技/Shollper", "KTJ132(144外线896内线)", "https://www.shollper.com/kuangyong/ktj132kuangyongdiaoduji.html", "没有并进其他KTJ132容量款。官网产品页标题是KTJ132地面输出本安型数字调度机，不是库内整串。手册型号是KTJ132。"),
    ("NET-13898", "小犇科技/Shollper", "P4820", "https://www.shollper.com/peitao/P4820dianyuan.html", "没有并进申瓯SOC-P4820。官网产品页标题是P4820数字直流电源，规格参数栏没有写出固定口或U，标题不是库内整串。"),
    ("NET-13899", "小犇科技/Shollper", "SPC215T4（IP型）", "https://www.shollper.com/diaodutai/spc215t4ipdiaodutai.html", "全角括号没有改成半角。没有并进SPC215T4。官网当前产品页标题是SPC215MI触摸屏调度台（支持国产化），不是库内整串。中关村标题是小犇科技SPC215T4（IP型） 触摸屏调度台-21.5寸宽视角IPS屏/LVDS+HDMI+VGA/桌面壁挂一体式，带了品牌前缀。规格表型号是SPC215T4（IP型）。"),
    ("NET-13900", "小犇科技/Shollper", "SPC215T4", "https://www.shollper.com/diaodutai/spc215t4diaodutai.html", "没有并进SPC215T4（IP型）。官网当前产品页标题是SPC215MF触摸屏调度台（支持国产化），不是库内整串。中关村标题是小犇科技SPC215T4触摸屏调度台 -21.5寸宽视角IPS屏/LVDS+HDMI+VGA/桌面壁挂一体式，带了品牌前缀。规格表型号是SPC215T4。"),
    ("NET-13901", "小犇科技/Shollper", "SPC6600-510", "https://www.shollper.com/wangguan/yuanduanchuanshu.html", "没有并进已有规格的SPC6600或SPC6600E。官网产品页标题是SPC6600-510远端传输设备，写了19’ 3U、每台510远端机可布署8-128路，标题不是库内整串，口数也是可变范围。中关村标题是小犇科技SPC6600-510远端传输设备 64路-远端机可扩展128路/局端机可外放256路/SFP及2M接口，带了品牌前缀。规格表型号是SPC6600-510。"),
    ("NET-13905", "小犇科技/Shollper", "SPC6600I (160外线2400内线)", "https://www.shollper.com/jiaohuanji/spc6600ijiaohuanji.html", "括号前的空格没有改。没有并进另一条SPC6600I，也没有并进SPC6600。官网产品页标题是SPC6600I数字程控电话交换机，写了19寸3U、最大可支持512个SIP分机及96路混插，不是库内整串，口数也是可变范围。"),
    ("NET-13906", "小犇科技/Shollper", "SPC6600I(32路IPO-256IP分机)", "https://www.shollper.com/jiaohuanji/spc6600ijiaohuanji.html", "括号前没有空格的写法没有改。没有并进另一条SPC6600I，也没有并进SPC6600。官网产品页标题是SPC6600I数字程控电话交换机，不是库内整串。中关村标题是小犇科技SPC6600I数字程控交换机(32路IPO-256IP分机) 可扩展512IP分机 支持IPO/IPS/E1/EM/FXO/FXS，带了品牌前缀。规格表型号是SPC6600I。"),
    ("NET-13910", "小犇科技/Shollper", "SPC8000-A6 (16外线160内线)", "https://www.shollper.com/diaoduji/spc8000a6diaoduji.html", "没有并进另一条SPC8000-A6容量款。官网产品页标题是SPC8000-A6数字程控调度机，写了19寸6U、可由8路最大扩展至256路，不是库内整串，口数也是可变范围。"),
    ("NET-13911", "小犇科技/Shollper", "SPC8000-A6 (24外线208内线)", "https://www.shollper.com/diaoduji/spc8000a6diaoduji.html", "没有并进另一条SPC8000-A6容量款。官网产品页标题是SPC8000-A6数字程控调度机，不是库内整串。中关村标题是小犇科技SPC8000-A6数字程控调度机 (24外线208内线)可扩展256线-语音/视频/广播/集群/预案/报警/短信/GIS调度，带了品牌前缀。规格表型号是SPC8000-A6。"),
    ("NET-13913", "小犇科技/Shollper", "SPC8000-D3(24外线128内线)", "https://www.shollper.com/diaoduji/SPC8000D3diaoduji.html", "没有并进其他SPC8000-D3容量款。官网产品页标题是SPC8000-D3数字程控调度机，写了19寸3U、可由8路扩展至256路，不是库内整串，口数也是可变范围。手册型号是SPC8000-D3。中关村标题是小犇科技SPC8000-D3融合通信数字程控调度机 (24外线128内线)-语音/视频/广播/集群/预案/报警/短信/GIS调度，带了品牌前缀。"),
    ("NET-13914", "小犇科技/Shollper", "SPC8000-D3(24外线64路IP分机64路FXS)", "https://www.shollper.com/diaoduji/SPC8000D3diaoduji.html", "没有并进其他SPC8000-D3容量款。官网产品页标题是SPC8000-D3数字程控调度机，不是库内整串。手册型号是SPC8000-D3。"),
    ("NET-13915", "小犇科技/Shollper", "SPC8000-D3 64路FXS/32路IP分机|16路FXO/1个E1/IPO", "https://www.shollper.com/diaoduji/SPC8000D3diaoduji.html", "竖线和斜杠没有拆开。没有并进其他SPC8000-D3容量款。官网产品页标题是SPC8000-D3数字程控调度机，不是库内整串。手册型号是SPC8000-D3。"),
    ("NET-13916", "小犇科技/Shollper", "SPC8000-D3 (16外线112内线)可扩展256线", "https://www.shollper.com/diaoduji/SPC8000D3diaoduji.html", "没有并进其他SPC8000-D3容量款。官网产品页标题是SPC8000-D3数字程控调度机，不是库内整串。手册型号是SPC8000-D3。"),
    ("NET-13917", "小犇科技/Shollper", "SPC8000-D6 （128路IPO-1024IP分机）", "https://www.shollper.com/diaoduji/SPC8000D6diaoduji.html", "全角括号没有改成半角。没有并进其他SPC8000-D6容量款。官网产品页标题是SPC8000-D6数字程控调度机，写了19寸6U、支持16路扩展至256、512、768、1024、1792、2048、4096路，不是库内整串，口数也是可变范围。手册型号是SPC8000-D6。"),
    ("NET-13918", "小犇科技/Shollper", "SPC8000-D6 （2路PCM-512IP分机-64路FXS-64路录音-MCU热备）", "https://www.shollper.com/diaoduji/SPC8000D6diaoduji.html", "全角括号没有改成半角。没有并进其他SPC8000-D6容量款。官网产品页标题是SPC8000-D6数字程控调度机，不是库内整串。中关村标题是小犇科技SPC8000-D6 电力/化工/矿用融合通信数字程控调度机（2路PCM-512IP分机-64路FXS-64路录音-MCU热备，带了品牌前缀，全角括号也没有闭合。规格表型号是SPC8000-D6。"),
    ("NET-13919", "小犇科技/Shollper", "SPC8000-D6 (96外线864内线)", "https://www.shollper.com/diaoduji/SPC8000D6diaoduji.html", "半角括号没有改成全角。没有并进其他SPC8000-D6容量款。官网产品页标题是SPC8000-D6数字程控调度机，不是库内整串。手册型号是SPC8000-D6。"),
    ("NET-13920", "小犇科技/Shollper", "SPC8000-D6 (64外线768内线)", "https://www.shollper.com/diaoduji/SPC8000D6diaoduji.html", "半角括号没有改成全角。没有并进其他SPC8000-D6容量款。官网产品页标题是SPC8000-D6数字程控调度机，不是库内整串。"),
    ("NET-13921", "小犇科技/Shollper", "SPC8000-D6 (128外线960内线)", "https://www.shollper.com/diaoduji/SPC8000D6diaoduji.html", "半角括号没有改成全角。没有并进其他SPC8000-D6容量款。官网产品页标题是SPC8000-D6数字程控调度机，不是库内整串。"),
    ("NET-13922", "小犇科技/Shollper", "SPC8000-D6 (56外线320内线)", "https://www.shollper.com/diaoduji/SPC8000D6diaoduji.html", "半角括号没有改成全角。没有并进其他SPC8000-D6容量款。官网产品页标题是SPC8000-D6数字程控调度机，不是库内整串。"),
    ("NET-13923", "小犇科技/Shollper", "SPC8000-G2 (16外线80内线)", "https://www.shollper.com/diaoduji/spc8000g2diaoduji.html", "括号前的空格没有改。没有并进另一条SPC8000-G2。官网产品页标题是SPC8000-G2数字程控调度机，写了19寸3U、最大512个SIP分机及96路，不是库内整串，口数也是可变范围。"),
    ("NET-13924", "小犇科技/Shollper", "SPC8000-G2(16外线128IP分机)", "https://www.shollper.com/diaoduji/spc8000g2diaoduji.html", "括号前没有空格的写法没有改。没有并进另一条SPC8000-G2。官网产品页标题是SPC8000-G2数字程控调度机，不是库内整串。中关村标题是小犇科技SPC8000-G2数字程控调度机(16外线128IP分机) 可扩展512IP分机-语音/视频/广播/集群/预案/报警/短信/GIS调度，带了品牌前缀。规格表型号是SPC8000-G2。"),
    ("NET-13927", "小犇科技/Shollper", "SPC8800C (32外线96内线)", "https://www.shollper.com/jiaohuanji/SPC8800Cjiaohuanji.html", "括号前的空格没有改。没有并进另一条SPC8800C，也没有并进SPC8800。官网产品页标题是SPC8800C数字程控电话交换机，写了19寸6U、可由16路最大扩展至256路，不是库内整串，口数也是可变范围。手册封面写成SPC8800CC，也不是库内整串。"),
    ("NET-13928", "小犇科技/Shollper", "SPC8800C(16外线128内线)", "https://www.shollper.com/jiaohuanji/SPC8800Cjiaohuanji.html", "括号前没有空格的写法没有改。没有并进另一条SPC8800C，也没有并进SPC8800。官网产品页标题是SPC8800C数字程控电话交换机，不是库内整串。中关村标题是小犇科技SPC8800C数字程控交换机(16外线128内线) 可扩展256线 支持IPO/IPS/E1/EM/FXO/FXS，带了品牌前缀。规格表型号是SPC8800C。"),
    ("NET-13929", "小犇科技/Shollper", "SPC8800-GT1000", "https://www.shollper.com/wangguan/shuzizhongjiwangguan.html", "官网产品页标题是SPC8800-GT1000数字中继网关，正文又写成SPC8000-GT1000，规格参数栏没有写出固定口或U，标题不是库内整串。中关村标题是小犇科技SPC8800-GT1000数字中继网关 （1个E1）-支持SIP/RTP/TFTP/FTP/HTTP/STUN/ISDN PRI信令，带了品牌前缀。规格表型号是SPC8800-GT1000。"),
    ("NET-13930", "小犇科技/Shollper", "SPC8800(160外线1200内线)", "https://www.shollper.com/jiaohuanji/SPC8800jiaohuanji.html", "没有并进其他SPC8800容量款。官网产品页标题是SPC8800数字程控电话交换机，写了19寸6U、支持16路扩展至256、512、768、1024、1792、2048、4096路，不是库内整串，口数也是可变范围。手册型号是SPC8800。"),
    ("NET-13931", "小犇科技/Shollper", "SPC8800(64外线512内线)", "https://www.shollper.com/jiaohuanji/SPC8800jiaohuanji.html", "没有并进其他SPC8800容量款。官网产品页标题是SPC8800数字程控电话交换机，不是库内整串。手册型号是SPC8800。"),
    ("NET-13932", "小犇科技/Shollper", "SPC8800(96外线1024IP分机)", "https://www.shollper.com/jiaohuanji/SPC8800jiaohuanji.html", "没有并进其他SPC8800容量款。官网产品页标题是SPC8800数字程控电话交换机，不是库内整串。手册型号是SPC8800。"),
    ("NET-13933", "小犇科技/Shollper", "SPC8800(96外线768IP分机)", "https://www.shollper.com/jiaohuanji/SPC8800jiaohuanji.html", "没有并进其他SPC8800容量款。官网产品页标题是SPC8800数字程控电话交换机，不是库内整串。中关村标题是小犇科技SPC8800数字程控电话交换机 (96外线768IP分机)可扩展1792线支持IPO/IPS/E1/EM/FXO/FXS/载波/磁石中继，带了品牌前缀。"),
]
ORDER = [item[0] for item in MODELS]
EXPECTED_MODELS = {item[0]: item[2] for item in MODELS}
EXPECTED_BRANDS = {item[0]: item[1] for item in MODELS}
REVIEW: set[str] = set()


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
    if counts != {"仍未找到": 50}:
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
    if detail.cell(8218, 2).value != "NET-13874" or detail.cell(8218, 4).value != "TDMx-2000 DC200 (32外线96分机)" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 624 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9918:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9918, 2).value != "NET-13384" or pending.cell(624, 2).value != "NET-13718":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (8217, 8218)}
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
    if detail.cell(8218, 2).value != "NET-13874" or detail.cell(8219, 2).value != "NET-13875" or detail.cell(8268, 2).value != "NET-13933" or detail.cell(8269, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 624 or pending.cell(624, 2).value != "NET-13718":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9918 or params.cell(9918, 2).value != "NET-13384":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P8268"
    params.auto_filter.ref = "A1:H9918"
    pending.auto_filter.ref = "A1:F624"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 50，待核 0，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。窗口里已有规格的跳过没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 0, 50, 0, 0)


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

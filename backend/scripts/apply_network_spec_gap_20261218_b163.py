"""追加 NET-13533 到 NET-13583 这 50 条。NET-13566 已有规格，跳过不改。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b163"
START = 8019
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
MODELS = [
    ("NET-13533", "国威赛纳/CESLLER", "c848（13D） 4E1+1024分机", "https://cesller.com.cn/?s=c848", "全角括号、13D后面的空格和加号没有改。没有改成c848或C848。国威赛纳官网检索没有这一串。中关村标题是国威WS848（13D） 4E1+1024分机，型号是WS848，也带了品牌前缀。"),
    ("NET-13534", "国威赛纳/CESLLER", "WS824", "https://cesller.com.cn/?s=WS824", "没有并进带容量后缀的写法。国威赛纳官网检索到的是WS824(5DS)、WS824-N300、WS824(9)i Plus、WS824-M416、WS824-N600，不是库内整串WS824。中关村标题是国威或赛纳的容量款，带了品牌前缀。"),
    ("NET-13535", "恒捷通信/HengJie", "HJ-E800A (16外线，160分机)", "https://www.zjhjtx.com/products_detail_1/15.html", "半角括号和中文逗号没有改。没有并进HJ-E800A （160分机+1E1数字中继）。官网标题是HJ-E800A数字程控交换机，手册标题是HJ-E800A，都不是库内整串。中关村标题是恒捷通信HJ-E800A(16外线，160分机)，带了品牌前缀，括号前也没有空格。"),
    ("NET-13536", "恒捷通信/HengJie", "HJ-E800A （160分机+1E1数字中继）", "https://www.zjhjtx.com/products_detail_1/15.html", "全角括号没有改。没有并进HJ-E800A (16外线，160分机)，也没有并进HJ-E800A （224分机+1E1数字中继）。官网和手册标题都不是库内整串。"),
    ("NET-13537", "恒捷通信/HengJie", "HJ-E800A （224分机+1E1数字中继）", "https://www.zjhjtx.com/products_detail_1/15.html", "没有并进HJ-E800A （160分机+1E1数字中继）。官网和手册标题都不是库内整串。"),
    ("NET-13538", "恒捷通信/HengJie", "HJ-E800B （32拖160路）", "https://www.zjhjtx.com/products_detail_1/21.html", "没有并进其他HJ-E800B容量款。官网标题是HJ-E800B数字程控交换机，手册标题是HJ-E800B，都不是库内整串。"),
    ("NET-13539", "恒捷通信/HengJie", "HJ-E800B （48进208出）", "https://www.zjhjtx.com/products_detail_1/21.html", "没有并进其他HJ-E800B容量款。官网和手册标题都不是库内整串。"),
    ("NET-13540", "恒捷通信/HengJie", "HJ-E800B （224分机+32路外线）", "https://www.zjhjtx.com/products_detail_1/21.html", "没有并进其他HJ-E800B容量款。中关村标题是恒捷通信HJ-E800B 网络电话交换机（224分机+32路外线），带了品牌前缀和网络电话交换机。"),
    ("NET-13541", "恒捷通信/HengJie", "HJ-E800B （512分机+2E1数字中继）", "https://www.zjhjtx.com/products_detail_1/21.html", "没有并进其他HJ-E800B容量款。官网和手册标题都不是库内整串。"),
    ("NET-13542", "恒捷通信/HengJie", "HJ-E800B （1024分机+4E1数字中继）", "https://www.zjhjtx.com/products_detail_1/21.html", "没有并进其他HJ-E800B容量款。官网和手册标题都不是库内整串。"),
    ("NET-13543", "恒捷通信/HengJie", "HJ-E800B （2008分机+8E1数字中继）", "https://www.zjhjtx.com/products_detail_1/21.html", "没有并进其他HJ-E800B容量款。官网和手册标题都不是库内整串。"),
    ("NET-13544", "恒捷通信/HengJie", "HJ-E800B(2条数字中继，480路分机)", "https://www.zjhjtx.com/products_detail_1/21.html", "半角括号和中文逗号没有改。没有并进其他HJ-E800B容量款。官网和手册标题都不是库内整串。"),
    ("NET-13545", "恒捷通信/HengJie", "HJ-E800B(32外线，480分机)", "https://www.zjhjtx.com/products_detail_1/21.html", "没有并进其他HJ-E800B容量款。中关村标题是恒捷通信HJ-E800B(32外线，480分机)，带了品牌前缀。"),
    ("NET-13546", "恒捷通信/HengJie", "HJ-E800B-REC32（32路录音）", "https://www.zjhjtx.com/?s=HJ-E800B-REC32", "没有并进HJ-E800B-REC64（64路录音），也没有并进HJ-E800B。官网产品列表没有这一串。"),
    ("NET-13547", "恒捷通信/HengJie", "HJ-E800B-REC64（64路录音）", "https://www.zjhjtx.com/?s=HJ-E800B-REC64", "没有并进HJ-E800B-REC32（32路录音），也没有并进HJ-E800B。官网产品列表没有这一串。"),
    ("NET-13548", "恒捷通信/HengJie", "HJ-E800B（224IP用户+2E1数字中继）", "https://www.zjhjtx.com/products_detail_1/21.html", "全角括号没有改。没有并进其他HJ-E800B容量款。官网和手册标题都不是库内整串。"),
    ("NET-13549", "恒捷通信/HengJie", "HJ-E800B（240分机+2PCM）NO.1/NO.7/PRI信令", "https://www.zjhjtx.com/products_detail_1/21.html", "斜杠没有改。没有并进其他HJ-E800B容量款。官网和手册标题都不是库内整串。"),
    ("NET-13550", "恒捷通信/HengJie", "HJ-E800B（256IP用户+2E1数字中继）", "https://www.zjhjtx.com/products_detail_1/21.html", "没有并进其他HJ-E800B容量款。官网和手册标题都不是库内整串。"),
    ("NET-13551", "恒捷通信/HengJie", "HJ-E800C （120分机+1路PRI/七号信令/一号信令）", "https://www.zjhjtx.com/products_detail_1/22.html", "没有并进HJ-E800C(8外线，120分机)或HJ-E800C（120分机+8路外线）。官网标题是HJ-E800C数字程控交换机，手册标题是HJ-E800C，都不是库内整串。"),
    ("NET-13552", "恒捷通信/HengJie", "HJ-E800C(8外线，120分机)", "https://www.zjhjtx.com/products_detail_1/22.html", "半角括号和中文逗号没有改。没有并进HJ-E800C（120分机+8路外线）。官网和手册标题都不是库内整串。"),
    ("NET-13553", "恒捷通信/HengJie", "HJ-E800C（120分机+8路外线）", "https://www.zjhjtx.com/products_detail_1/22.html", "全角括号没有改。没有并进HJ-E800C(8外线，120分机)。官网和手册标题都不是库内整串。"),
    ("NET-13554", "恒捷通信/HengJie", "HJ-E800E （56分机+8路外线）", "https://www.zjhjtx.com/products_detail_1/23.html", "没有并进HJ-E800E （64分机+1路数字中继）。官网标题是HJ-E800E数字程控交换机，手册标题是HJ-E800E，都不是库内整串。"),
    ("NET-13555", "恒捷通信/HengJie", "HJ-E800E （64分机+1路数字中继）", "https://www.zjhjtx.com/products_detail_1/23.html", "没有并进HJ-E800E （56分机+8路外线）。官网和手册标题都不是库内整串。"),
    ("NET-13556", "恒捷通信/HengJie", "HJ-E800S-L （300IP注册数 300路并发）", "https://www.zjhjtx.com/products_detail_1/24.html", "没有并进HJ-E800S-L （300IP注册数）。官网标题是HJ-E800S-L软交换平台，手册规格表写的是500扩展到1000注册数，300路并发，不是库内整串。中关村标题带了品牌前缀和软交换设备字样。"),
    ("NET-13557", "恒捷通信/HengJie", "HJ-E800S-L （300IP注册数）", "https://www.zjhjtx.com/products_detail_1/24.html", "没有并进HJ-E800S-L （300IP注册数 300路并发）。官网和手册标题都不是库内整串。中关村标题是恒捷通信HJ-E800S-L 软交换系统IPPBX（300IP注册数），带了品牌前缀。"),
    ("NET-13558", "恒捷通信/HengJie", "HJ-E800S-P （1000IP注册数）", "https://www.zjhjtx.com/products_detail_1/25.html", "没有并进HJ-E800S-P （2000IP注册数）。官网标题是HJ-E800S-P软交换平台，手册规格表写的是1000扩展到20000注册数，1000路并发，不是库内整串。"),
    ("NET-13559", "恒捷通信/HengJie", "HJ-E800S-P （2000IP注册数）", "https://www.zjhjtx.com/products_detail_1/25.html", "没有并进HJ-E800S-P （1000IP注册数）。官网和手册标题都不是库内整串。"),
    ("NET-13560", "恒捷通信/HengJie", "HJ-E800IAD32（8FXS/16FXS/32FXS）", "https://www.zjhjtx.com/products_detail_1/28.html", "口数是可变范围，没有写成固定口数。没有并进HJ-E800IAD （8FXO/16FXO/32FXO）。官网标题是HJ-E800IAD32语音网关，规格表头是HJ-E800IAD32 16 /24/32，手册规格表列名是HJ-E800IAD32，都不是库内整串。中关村标题带了品牌前缀和语音网关IAD。"),
    ("NET-13561", "恒捷通信/HengJie", "HJ-E800IAD64（48路FXS）", "https://www.zjhjtx.com/products_detail_1/36.html", "没有并进HJ-E800IAD64（64路FXS），也没有并进HJ-E800IAD （8FXO/16FXO/32FXO）。官网标题是HJ-E800IAD64语音网关，手册规格表列名是HJ-E800IAD64，都不是库内整串。"),
    ("NET-13562", "恒捷通信/HengJie", "HJ-E800IAD64（64路FXS）", "https://www.zjhjtx.com/products_detail_1/36.html", "没有并进HJ-E800IAD64（48路FXS）。官网和手册标题都不是库内整串。"),
    ("NET-13563", "恒捷通信/HengJie", "HJ-E800IAD128（72路/80路/88路/96路/104路/112路/120路128路FXS）", "https://www.zjhjtx.com/products_detail_1/37.html", "口数是可变范围，没有写成固定口数。没有并进HJ-E800IAD128（128路电话）。官网标题是HJ-E800IAD128语音网关，规格表头是E800-IAD128，手册规格表列名是HJ-E800IAD128，都不是库内整串。"),
    ("NET-13564", "恒捷通信/HengJie", "HJ-E800IAD128（128路电话）", "https://www.zjhjtx.com/products_detail_1/37.html", "没有并进HJ-E800IAD128（72路/80路/88路/96路/104路/112路/120路128路FXS）。官网和手册标题都不是库内整串。"),
    ("NET-13565", "恒捷通信/HengJie", "HJ-E800IAD （1E1/2E1/4E1）", "https://www.zjhjtx.com/products_detail_1/106.html", "口数是可变范围，没有写成固定口数。没有并进HJ-E800IAD （8FXO/16FXO/32FXO）。官网标题是HJ-E800IAD-E1数字中继网关，手册规格表列名是HJ-E800IAD-E1，都不是库内整串。"),
    ("NET-13567", "恒捷通信/HengJie", "HJ-E800(16外线，176分机)", "https://www.zjhjtx.com/products_list/9.html", "没有并进HJ-E800(16外线，224分机)，也没有并进HJ-E800A或HJ-E800B。官网产品列表没有HJ-E800这一串。"),
    ("NET-13568", "恒捷通信/HengJie", "HJ-E800(16外线，224分机)", "https://www.zjhjtx.com/products_list/9.html", "没有并进HJ-E800(16外线，176分机)。官网产品列表没有HJ-E800这一串。"),
    ("NET-13569", "恒捷通信/HengJie", "HJ-E900B （32条数字中继）", "https://www.zjhjtx.com/products_list/2.html", "没有并进其他HJ-E900B容量款。官网产品列表没有HJ-E900B。中关村标题是恒捷通信HJ-E900B 汇接机 （32条数字中继）支持NO.1/NO.7/PRI信令可选，带了品牌前缀和汇接机。"),
    ("NET-13570", "恒捷通信/HengJie", "HJ-E900B （64路E1数字中继）", "https://www.zjhjtx.com/products_list/2.html", "没有并进其他HJ-E900B容量款。官网产品列表没有HJ-E900B。"),
    ("NET-13571", "恒捷通信/HengJie", "HJ-E900B（512分机+4路E1）", "https://www.zjhjtx.com/products_list/2.html", "没有并进其他HJ-E900B容量款。官网产品列表没有HJ-E900B。"),
    ("NET-13572", "恒捷通信/HengJie", "HJ-E900B（1008分机+4路E1）", "https://www.zjhjtx.com/products_list/2.html", "没有并进其他HJ-E900B容量款。官网产品列表没有HJ-E900B。"),
    ("NET-13573", "恒捷通信/HengJie", "HJ-E900B（8192线）", "https://www.zjhjtx.com/products_list/2.html", "没有并进其他HJ-E900B容量款。官网产品列表没有HJ-E900B。中关村参数页标题带了品牌前缀和中继说明。"),
    ("NET-13574", "恒捷通信/HengJie", "HJ-E900TS（128分机+2E1数字中继）", "https://www.zjhjtx.com/products_list/2.html", "没有并进HJ-E900B。官网产品列表没有HJ-E900TS。"),
    ("NET-13575", "华亨通讯/fzhuaheng", "SH-3000(16外线，320分机)", "http://www.fzhuaheng.com/product.html", "没有改成SH-3000。华亨官网产品列表没有这一串。上海华亨页标题是SH-3000数字程控交换机，不是库内整串，也不是福州华亨通讯。"),
    ("NET-13576", "华亨通讯/fzhuaheng", "HC800A(4模拟接入，4坐席)", "http://www.fzhuaheng.com/page22.html?product_id=114", "没有改成HC800A。官网标题是HC800呼叫中心系统，不是库内整串。中关村标题是华亨通讯HC800A(4模拟接入，4坐席)，带了品牌前缀。"),
    ("NET-13577", "华为/HUAWEI", "IAD104H", "https://support.huawei.com/enterprise/zh/intelligent-collaboration/espace-iad-pid-15259", "官网支持页标题是eSpace IAD，备件手册要客户账号。官网手册标题是华为综合接入设备eSpace IAD，规格表列名是eSpace IAD104H，不是库内整串IAD104H。中关村标题是华为IAD104H，带了品牌前缀。"),
    ("NET-13578", "华为/HUAWEI", "IAD208E(M)", "https://support.huawei.com/enterprise/zh/intelligent-collaboration/espace-iad-pid-15259", "没有改成IAD208E。官网支持页标题是eSpace IAD。官网手册规格表列名是eSapce IAD208E(M)，不是库内整串。中关村标题是华为IAD208E(M)，带了品牌前缀。对比页不能用。"),
    ("NET-13579", "华为/HUAWEI", "UAP3300", "https://support.huawei.com/enterprise/zh/integrated-communications-platform/uap3300-pid-15231", "支持页标题是UAP3300，但列表没有写固定口或U。产品描述要客户账号，正文没有打开，没有凭检索摘要写入。"),
    ("NET-13580", "华为/HUAWEI", "UAP6600", "https://support.huawei.com/enterprise/zh/search?keyword=UAP6600", "华为支持全部产品列表没有UAP6600。中关村和太平洋没有打开标题正好是UAP6600的参数页。"),
    ("NET-13581", "华为/HUAWEI", "eSpace U1910", "https://support.huawei.com/enterprise/zh/intelligent-collaboration/espace-u1910-pid-8105753", "没有并进eSpace U1911或eSpace U1930，也没有改成U1910。支持页标题是eSpace U1910，但列表没有写固定口或U。文档要客户账号。官网手册标题是华为IP PBX eSpace U1910，中继接口写的是最大24个FXO、1E1/T1接口，标题不是库内整串。中关村标题是华为eSpace U1910，带了品牌前缀。"),
    ("NET-13582", "华为/HUAWEI", "eSpace U1911", "https://support.huawei.com/enterprise/zh/intelligent-collaboration/espace-u1911-pid-9264655", "没有并进eSpace U1910或eSpace U1930，也没有改成U1911。支持页标题是eSpace U1911，但列表没有写固定口或U。文档要客户账号。中关村标题是华为eSpace U1911，带了品牌前缀。"),
    ("NET-13583", "华为/HUAWEI", "eSpace U1930", "https://support.huawei.com/enterprise/zh/intelligent-collaboration/espace-u1930-pid-8105757", "没有并进eSpace U1910或eSpace U1911，也没有改成U1930。支持页标题是eSpace U1930，但列表没有写固定口或U。文档要客户账号。官网手册标题是华为IP PBX eSpace U1930，中继接口写的是最大60路FXO、2E1/T1接口，标题不是库内整串。中关村标题是华为eSpace U1930，带了品牌前缀。"),
]
ORDER = [item[0] for item in MODELS]
EXPECTED_MODELS = {item[0]: item[2] for item in MODELS}
EXPECTED_BRANDS = {item[0]: item[1] for item in MODELS}
FROZEN_IDS = list(range(47764, 47788)) + [47789, 47790, 47792, 47793, 47794, 47795, 47796, 47797, 47798, 47799]
SKIP_FIELDS = (("形态/机架高度(U)", "1U"), ("来源分级", "A"), ("证据存档文件", "E_程控与光传输及其他/NET-13566_HJ-E800IAD_8FXO_16FXO_32FXO_20261128.html"))


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": f"这次没有打开标题、规格表或订货行正好是{model}的规格。{basis}" + MISS,
        "fields": [], "pdf": None,
    }


ROWS = [miss(standard_id, model, brand, url, extra) for standard_id, brand, model, url, extra in MODELS]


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
    if "NET-13566" in seen:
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
    skip = one(db, "NET-13566")
    if skip.model != "HJ-E800IAD （8FXO/16FXO/32FXO）" or skip.spec_product_id != 43193 or skip.rack_units != 1:
        raise RuntimeError("NET-13566")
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
    skip_before = device_snapshot(skip)
    skip_fields_before = fields_of(db, 43193)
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
    if device_snapshot(one(db, "NET-13566")) != skip_before or fields_of(db, 43193) != skip_fields_before:
        raise RuntimeError("NET-13566 changed")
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
    if detail.cell(8018, 2).value != "NET-13532" or detail.cell(8018, 4).value != "HB8000" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 610 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9918:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9918, 2).value != "NET-13384" or pending.cell(610, 2).value != "NET-13532":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (8017, 8018)}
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
    if detail.cell(8018, 2).value != "NET-13532" or detail.cell(8019, 2).value != "NET-13533" or detail.cell(8068, 2).value != "NET-13583" or detail.cell(8069, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(8051, 2).value != "NET-13565" or detail.cell(8052, 2).value != "NET-13567":
        raise SystemExit("跳过行不对")
    if last_filled(pending) != 610 or pending.cell(610, 2).value != "NET-13532":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9918 or params.cell(9918, 2).value != "NET-13384":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P8068"
    params.auto_filter.ref = "A1:H9918"
    pending.auto_filter.ref = "A1:F610"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 50，待核 0，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。NET-13566 已有规格 43193，跳过没有改。")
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

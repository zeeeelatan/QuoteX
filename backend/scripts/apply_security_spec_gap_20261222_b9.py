"""安全库第九批 50 条补采。窗口 SEC-00434 到 SEC-00483。"""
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
    47819: (3, "DAS-LOG-180"),
    47820: (7, "DAS-NTA-200"),
    47821: (8, "DAS-RAS-Q128"),
    47822: (4, "DAS-USM150"),
    47823: (4, "DAS-USM800"),
    47824: (4, "DAS-USM1000"),
    47825: (4, "DAS-USM200"),
    47826: (4, "DAS-USM500"),
    47827: (41, "SU-FGAP3000-SAE-D3"),
    47828: (31, "SFL-1800DN"),
    47829: (30, "SFL-2000DN"),
    47830: (9, "RJ-iTop II-CG20YFD"),
    47831: (6, "AW-C-1006"),
    47832: (6, "AW-C-1006-N"),
    47833: (5, "AW-C1016"),
    47834: (5, "PTA-APK-4000/BC"),
    47835: (5, "PTA-FA100/BC"),
    47836: (5, "PTA-FM300/BC"),
    47837: (5, "PTA-U-2000/BC"),
    47838: (5, "PTA-U-FA100/BC"),
    47839: (5, "PTA-U-FA200/BC"),
    47840: (5, "PTD 1000B-FP100/BC"),
    47841: (6, "PTF-5402/BC"),
    47842: (6, "PTF-5412/BC"),
    47843: (6, "PTF-6802/BC"),
    47844: (5, "PTF-IDS-LN2004/BC"),
    47845: (5, "PTF-IDS-MC3106-E/BC"),
    47846: (5, "PTF-IDS-MC4106-R/BC"),
    47847: (6, "PTF-IPS-LN2004/BC"),
    47848: (5, "PTF-IPS-MC3106/BC"),
    47849: (5, "PTF-IPS-MC3106-E/BC"),
    47850: (5, "PTF-IPS-MC3106-ER/BC"),
    47851: (6, "PTF-LN2004/BC"),
    47852: (5, "PTF-MC3106-E-BLD"),
    47853: (5, "PTF-MC3106-ER/BC"),
    47854: (5, "PTF-MC4100/BC"),
    47855: (6, "PTF-MC4106/BC"),
    47856: (6, "PTF-MC4106-R/BC"),
    47857: (6, "PTF-MC4110/BC"),
}

ANCHIVA = "安信华/Anchiva"
ANKKI = "昂楷/ANKKI"
AODUN = "傲盾/AoDun"
BLT = "宝莱特/BLT"
PANABIT = "派网软件/Panabit"
VRV = "北信源/VRV"
BDCOM = "博达通信/BDCOM"

ANCHIVA_OFFICIAL = "https://www.anchiva.com"
ANCHIVA_BID = "https://zczb.bfsu.edu.cn/info/1067/1240.htm"
ANKKI_FAQ = "https://www.ankki.com/servicesSupport/commonProblem"
ANKKI_MALL = "http://wuzi.zsemall.com:8090/zsemall_frontend/search/tolistpage?categoryId3=50105"
ANKKI_AAS1008 = "http://wuzi.zsemall.com:8090/zsemall_frontend/todetail?productid=B5A97E91CF8F"
HAVST_AASP = "http://www.havst.com.cn/wireless/core42/446.html"
AODUN_HISTORY = "https://cloud.aodun.com.cn/about_info/comprofile"
KFW1000_URL = "https://www.myprice.com.cn/manu/front/productdetail_3867_0_162488.html"
KFW1200_URL = "https://www.myprice.com.cn/manu/front/productdetail_3867_0_162956.html"
BLT_OFFICIAL = "https://www.blt.com.cn"
PANABIT_PA = "https://panabit.com/product-PA"
PANABIT_AC = "https://www.panabit.com/product-AC"
PA300_URL = "https://www.newton.com.tw/wiki/Panabit%20PA-300/8757173"
VRV_BMG = "https://www.vrv.com.cn/show-product-3325.html"
VRV_HOST = "https://www.vrv.com.cn/show-product-2995.html"
BMG1000_ZOL_A = "https://detail.zol.com.cn/1229/1228825/param.shtml"
BMG1000_ZOL_B = "https://detail.zol.com.cn/internetbehaviour_management/index1228814.shtml"
BMG500_BAIKE = "https://baike.baidu.com/item/%E5%8C%97%E4%BF%A1%E6%BA%90VRV%20BMG-500/8771392"
BMG500_NEWTON = "https://www.newton.com.tw/wiki/%E5%8C%97%E4%BF%A1%E6%BA%90VRV%20BMG-500/8771392"
BMG1000_NEWTON = "https://www.newton.com.tw/wiki/%E5%8C%97%E4%BF%A1%E6%BA%90VRV%20BMG-1000/8771355"
BMG1000_SHOP = "http://www.rishengshop.cn/pro_info608.html"
BMG3000_NEWTON = "https://www.newton.com.tw/wiki/%E5%8C%97%E4%BF%A1%E6%BA%90VRV%20BMG-3000/8771292"
F5100_10_URL = "https://www.bdcom.com.cn/products/126.html"
F5100_21_URL = "https://www.bdcom.com.cn/products/127.html"
F5100_24_URL = "https://bdcom.com.cn/solution/7.html"
F5500_10_URL = "https://detail.zol.com.cn/manufacturer/index890.html"
F5500_21_URL = "https://www.bdcom.com.cn/products/170.html"
F5500_CAT = "https://www.bdcom.com.cn/c/21"


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def missing(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "仍未找到", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def third(standard_id, brand, model, url, field_rows, basis, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "三方", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": field_rows, "basis": basis,
        "confidence": "低", "source_type": "三方", "source_name": source_name,
    }


def exact(standard_id, brand, model, url, field_rows, basis, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "完全匹配", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": field_rows, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


def series(standard_id, brand, model, url, field_rows, basis, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "系列级参数", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": field_rows, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


def hw(rows):
    return [("硬件规格", name, value) for name, value in rows]


ANCHIVA_MISS = (
    "官网 anchiva.com 返回 403，Wayback 没有该型号规格页。"
    "采购公告只点名没有硬件规格表，不能当三方写入。"
    "MyPrice 安信华列表是 Anchiva S100、Anchiva 500、Anchiva 206 等另一套型号，没有本型号整串。"
    "官网和三方都没有该型号，也没有能对上本型号的相近规格页。记仍未找到。"
)
ANKKI_MALL_NOTE = (
    "官网常见问题页只有 AAS-P3200H 硬件参数，没有本型号。"
    "中盛云商列表打开后能看到本型号名称，商品页规格参数没有硬件表。"
    "采购合同有硬件描述，但采购材料不是经销商、卖场或百科规格页，不能当三方写入。"
)
AASP_NOTE = (
    "官网常见问题页只有 AAS-P3200H，没有本型号。"
    "华维数通系列表是 AAS-P1080、AAS-P2080、AAS-P3080，中盛云商列表是 AAS-P1000、AAS-P500、AAS-P550。"
    "相近页不能确认是本型号。没有并进。整条待核。"
)

F5100_10 = hw([
    ("产品型号", "F5100-10"),
    ("控制端口", "1个CON"),
    ("业务端口", "4个GE电口，1个USB接口"),
    ("吞吐能力", "800Mbps"),
    ("并发连接", "30万"),
    ("安装方式", "桌面、放装"),
    ("设备尺寸", "253×142×44mm"),
    ("设备重量", "1.5Kg"),
    ("电源规格", "内置220VAC"),
    ("整机功耗", "最大15W"),
    ("工作温度", "0ºC～50ºC"),
    ("工作湿度", "10%～95%（非冷凝）"),
])
F5100_21 = hw([
    ("产品型号", "F5100-21"),
    ("控制端口", "1个CON"),
    ("业务端口", "1个GE光口+10个GE电口,1个USB接口,1个TF插槽"),
    ("吞吐能力", "1Gbps"),
    ("并发连接", "50万"),
    ("安装方式", "桌面、放装"),
    ("设备尺寸", "320×205×44mm"),
    ("设备重量", "1.9Kg"),
    ("电源规格", "内置220VAC"),
    ("整机功耗", "25W"),
    ("工作温度", "0ºC～50ºC"),
    ("工作湿度", "10%～95%（非冷凝）"),
])
F5100_24 = [
    ("方案配置", "产品型号", "BDCOM F5100-24"),
    ("方案配置", "控制口", "标配 1个 CON控制口"),
    ("方案配置", "业务端口", "4个 GE-Combo、 10个 GE-TX以太网口"),
    ("方案配置", "网络吞吐能力", "2Gbps"),
    ("方案配置", "并发连接数", "100万"),
]
F5500_10 = [
    ("硬件环境", "产品型号", "博达 F5500-10"),
    ("硬件环境", "控制端口", "1个CON (RJ45)"),
    ("硬件环境", "业务端口", "4个GE电口+1个USB接口"),
    ("硬件环境", "其他业务", "内置32GB硬盘"),
    ("硬件环境", "吞吐能力", "800Mbps"),
    ("硬件环境", "并发连接", "30万"),
    ("硬件环境", "安装方式", "桌面，放装"),
    ("硬件环境", "设备尺寸", "253x142x44mm"),
    ("硬件环境", "设备重量", "1.5Kg"),
    ("硬件环境", "电源规格", "内置220VAC"),
    ("硬件环境", "整机功耗", "最大15W"),
    ("硬件环境", "工作温度", "0℃至50℃"),
    ("硬件环境", "工作湿度", "10%至95%(非冷凝)"),
]
F5500_21 = hw([
    ("产品型号", "F5500-21"),
    ("控制端口", "1个CON（RJ45）"),
    ("业务端口", "1个GE光口+10个GE电口 1个USB接口"),
    ("存储能力", "内置32GB"),
    ("吞吐能力", "1Gbps"),
    ("安装方式", "桌面、放装"),
    ("设备尺寸", "320×205×44mm"),
    ("设备重量", "1.9Kg"),
    ("电源规格", "内置220VAC"),
    ("整机功耗", "最大25W"),
    ("工作温度", "0ºC～50ºC"),
    ("工作湿度", "10%～95%（非冷凝）"),
])
KFW1000 = [
    ("产品介绍", "产品型号", "傲盾 KFW-1000"),
    ("产品介绍", "设备类型", "电信级防火墙"),
    ("产品介绍", "是否支持VPN", "不支持"),
    ("产品介绍", "上市时间", "2007-06-05"),
    ("产品介绍", "限制用户数", "无用户数限制"),
    ("产品介绍", "产品介绍", "傲盾百兆硬件防火墙,电口接入,支持多网段防护,跨路由模式,跨网段模式,跨VLAN等模式的防护,适合300兆带宽环境(也可根据网络情况增加带宽),适用于小中型企业,IDC服务商及系统集成工程,可有效防护300台服务器.."),
]
KFW4000 = [
    ("企业成长历程", "产品型号", "KFW-4000"),
    ("企业成长历程", "防御能力", "推出KFW-4000产品，单台防御4G，最大集群规模扩大到32G"),
]
BMG500 = [
    ("基本参数", "产品型号", "北信源 VRV BMG-500"),
    ("基本参数", "适用范围", "中小企业"),
    ("基本参数", "用户人数", "500用户"),
    ("基本参数", "网络吞吐量", "100Mbps"),
    ("基本参数", "并发连接数", "400000"),
    ("产品概述", "适用软件环境", "嵌入式linux操作系统"),
    ("产品概述", "适用硬件环境", "标准1U机架式"),
    ("产品概述", "重量", "4Kg"),
    ("产品概述", "尺寸(mm)", "439(W)×330(D)×44.5(H)"),
    ("产品概述", "标准接口", "4×10/100BASE-T(RJ-45)"),
    ("产品概述", "串口", "1×RS232"),
    ("其他参数", "广域网接口", "2×10/100BASE-T"),
    ("其他参数", "局域网接口", "2×10/100BASE-T"),
    ("其他参数", "其他扩展接口", "2×USB接口"),
    ("其他参数", "适配电源", "无冗余电源"),
    ("其他参数", "电源电压", "100～240V, 50/60Hz, 100W"),
    ("其他参数", "外形尺寸", "439×330×44.5mm"),
    ("其他参数", "工作环境", "温度: 0℃～50℃"),
    ("其他参数", "机箱高度", "1U"),
]

ROWS = [
    missing("SEC-00434", ANCHIVA, "AN100-A280", ANCHIVA_BID,
            "北外中标公告只点名安信华安全网关 AN100-A280，没有硬件规格表。" + ANCHIVA_MISS + "没有并进 S-AN100-S280。"),
    missing("SEC-00435", ANCHIVA, "AN500-A680", ANCHIVA_OFFICIAL, ANCHIVA_MISS),
    missing("SEC-00436", ANCHIVA, "AN700-A1080", ANCHIVA_OFFICIAL, ANCHIVA_MISS),
    missing("SEC-00437", ANCHIVA, "NF(NetworkFirewall)-AN200-NF120-FW", ANCHIVA_OFFICIAL,
            "带括号和斜杠的原串检索后，又用不含括号写法 NF120-FW 再查。" + ANCHIVA_MISS),
    missing("SEC-00438", ANCHIVA, "NF(NetworkFirewall)-AN200-NF820-FW", ANCHIVA_OFFICIAL,
            "带括号和斜杠的原串检索后，又用不含括号写法 NF820-FW 再查。" + ANCHIVA_MISS),
    missing("SEC-00439", ANCHIVA, "NF(NetworkFirewall)-AN500-NF2200-FW", ANCHIVA_OFFICIAL,
            "带括号和斜杠的原串检索后，又用不含括号写法 NF2200-FW 再查。" + ANCHIVA_MISS),
    missing("SEC-00440", ANCHIVA, "NF(NetworkFirewall)-AN500-NF4200-FW", ANCHIVA_OFFICIAL,
            "带括号和斜杠的原串检索后，又用不含括号写法 NF4200-FW 再查。" + ANCHIVA_MISS),
    missing("SEC-00441", ANCHIVA, "S-AN100-S280", ANCHIVA_OFFICIAL, ANCHIVA_MISS + "没有并进 AN100-A280。"),
    missing("SEC-00442", ANCHIVA, "S-AN500-S680", ANCHIVA_OFFICIAL, ANCHIVA_MISS),
    missing("SEC-00443", ANCHIVA, "S-AN700-S1080", ANCHIVA_OFFICIAL, ANCHIVA_MISS),
    missing("SEC-00444", ANCHIVA, "SOC-AN150-NLAS100", ANCHIVA_OFFICIAL, ANCHIVA_MISS),
    missing("SEC-00445", ANCHIVA, "SOC-AN550-NLAS500", ANCHIVA_OFFICIAL, ANCHIVA_MISS),
    missing("SEC-00446", ANCHIVA, "SWG-A580-S", ANCHIVA_OFFICIAL,
            ANCHIVA_MISS + "公开报道里的 Anchiva SWG 206、SWG 500、SWG 1000 不是本型号。"),
    pending("SEC-00447", ANKKI, "AAS1008", ANKKI_AAS1008,
            ANKKI_MALL_NOTE + "相近页 AAS1000-SXF 不能确认是本型号。没有并进 AAS1008-CACHE。整条待核。"),
    pending("SEC-00448", ANKKI, "AAS1008-CACHE", ANKKI_MALL,
            "官网和中盛云商列表打开后都没有 AAS1008-CACHE。相近页 AAS1008 不能确认是本型号。没有并进 AAS1008。整条待核。"),
    pending("SEC-00449", ANKKI, "AAS2008", ANKKI_MALL,
            ANKKI_MALL_NOTE + "相近页 AAS2000-SXF 不能确认是本型号。整条待核。"),
    pending("SEC-00450", ANKKI, "AAS2008-CACHE", ANKKI_MALL,
            "官网和中盛云商列表打开后都没有 AAS2008-CACHE。相近页 AAS2008 不能确认是本型号。没有并进 AAS2008。整条待核。"),
    pending("SEC-00451", ANKKI, "AAS3008", ANKKI_MALL,
            ANKKI_MALL_NOTE + "相近页不能确认是本型号。整条待核。"),
    pending("SEC-00452", ANKKI, "AAS3008-CACHE", ANKKI_MALL,
            "官网和中盛云商列表打开后都没有 AAS3008-CACHE。相近页 AAS3008 不能确认是本型号。没有并进 AAS3008。整条待核。"),
    pending("SEC-00453", ANKKI, "AAS-P1008", HAVST_AASP, AASP_NOTE + "没有并进 AAS1008。"),
    pending("SEC-00454", ANKKI, "AAS-P1008-CACHE", HAVST_AASP,
            AASP_NOTE + "相近页 AAS-P1000-Caché模块 不能确认是本型号。没有并进 AAS-P1008。"),
    pending("SEC-00455", ANKKI, "AAS-P2008", HAVST_AASP, AASP_NOTE),
    pending("SEC-00456", ANKKI, "AAS-P2008-CACHE", HAVST_AASP,
            AASP_NOTE + "相近页 AAS-P2000-Caché模块 不能确认是本型号。没有并进 AAS-P2008。"),
    pending("SEC-00457", ANKKI, "AAS-P3008", HAVST_AASP, AASP_NOTE),
    pending("SEC-00458", ANKKI, "AAS-P3008-CACHE", HAVST_AASP,
            AASP_NOTE + "相近页 AAS-P3000-Caché模块 不能确认是本型号。没有并进 AAS-P3008。"),
    missing("SEC-00459", ANKKI, "GL-F2000-6E2F", ANKKI_FAQ,
            "官网常见问题页、产品页和中盛云商列表打开后都没有 GL-F2000-6E2F。官网和三方都没有该型号，也没有相近规格页。记仍未找到。"),
    third("SEC-00460", AODUN, "KFW-1000", KFW1000_URL, KFW1000,
          "官网产品页和公司介绍没有 KFW-1000 硬件规格表。MyPrice 产品页标题和正文都有傲盾 KFW-1000，按三方写入。来源标三方、低置信。没有第二份打开后的三方硬件表可对栏。",
          "MyPrice价格网"),
    pending("SEC-00461", AODUN, "KFW-12000", KFW1200_URL,
            "官网公司介绍没有 KFW-12000。采购公告只点名没有硬件规格表。MyPrice 打开后是 KFW-1200，不是本型号。相近页不能确认是本型号。没有并进。整条待核。"),
    exact("SEC-00462", AODUN, "KFW-4000", AODUN_HISTORY, KFW4000,
          "傲盾官网公司介绍打开后写明推出KFW-4000产品，单台防御4G，最大集群规模扩大到32G。型号与库内一致，按完全匹配写入。官网已经写明的字段，不用 MyPrice 三方资料补进同一条官网规格。",
          "傲盾官网"),
    missing("SEC-00463", BLT, "BLT--100", BLT_OFFICIAL,
            "原串带双连字符，检索为 0 条后，又用 BLT-100、BLT 100 再查。宝莱特官网是医疗器械。打开后的页面是监护仪、投影幕或其它品牌防火墙，正文看不到本型号作为安全产品的整串。官网和三方都没有该型号安全规格页。记仍未找到。"),
    missing("SEC-00464", BLT, "BLT-1000-A", BLT_OFFICIAL,
            "宝莱特官网是医疗器械。检索打开后没有安全产品页能看到 BLT-1000-A 整串。官网和三方都没有该型号，也没有相近安全规格页。记仍未找到。"),
    missing("SEC-00465", PANABIT, "AC500", PANABIT_AC,
            "派网官网 product-AC 和 product-PA 打开后没有 AC500。规格表只有汇聚型、企业型、数据中心型类别名，没有本型号。TP-LINK TL-AC500 是另一品牌。论坛帖不写入。官网和三方都没有该型号规格页。记仍未找到。"),
    pending("SEC-00466", PANABIT, "PA300", PA300_URL,
            "官网 product-PA 规格表没有 PA300。中文百科打开后是 Panabit PA-300。经销商页把 PA-300 写成 PA-310。相近页不能确认是本型号。没有并进。整条待核。"),
    pending("SEC-00467", PANABIT, "Panabit PA-320", PANABIT_PA,
            "官网 product-PA 规格表没有 Panabit PA-320。检索到的相近页是 PA-310。相近页不能确认是本型号。没有并进 PA300。整条待核。"),
    pending("SEC-00468", VRV, "BMG-1000", BMG1000_ZOL_A,
            "官网行为管理页没有 BMG-1000 硬件规格表。ZOL 网络接入控制参数页打开后写网络吞吐量 1Gbps，ZOL 上网行为管理页打开后写网络吞吐量 200Mbps。两份三方同一栏对不上。没有并进 VRV-BMG-1000。整条待核。"),
    pending("SEC-00469", VRV, "BMG-2000", BMG1000_NEWTON,
            "官网行为管理页没有 BMG-2000。百科和卖场没有打开后能看到 BMG-2000 整串的规格页。相近页 BMG-1000、VRV BMG-3000 不能确认是本型号。没有并进 VRV-BMG-2000。整条待核。"),
    third("SEC-00470", VRV, "BMG-500", BMG500_BAIKE, BMG500,
          "官网行为管理页没有 BMG-500 硬件规格表。百度百科和中文百科打开后正文都有北信源 VRV BMG-500，吞吐量 100Mbps、并发 400000、标准接口 4×10/100BASE-T，两份三方对得上。多了厂商前缀，但参数页不是官网，不改名。按三方写入。来源标三方、低置信。页面写了 1U 的只写入规格正文机箱高度，不改 rack_units。",
          "百度百科"),
    missing("SEC-00471", VRV, "VRV 8G", VRV_BMG,
            "官网行为管理页和主机监控页打开后没有 VRV 8G。百科和卖场没有该型号硬件规格页。官网和三方都没有该型号，也没有相近规格页。记仍未找到。"),
    missing("SEC-00472", VRV, "VRV V8.1", VRV_HOST,
            "官网主机监控审计与补丁分发系统页是软件功能说明，没有 VRV V8.1 硬件规格表。年报里的 V8.1 是软件版本，不是本型号硬件规格。官网和三方都没有该型号硬件规格页。记仍未找到。"),
    pending("SEC-00473", VRV, "VRV_BMG", VRV_BMG,
            "官网行为管理页没有 VRV_BMG 硬件规格表。相近页是 VRV BMG-500、VRV BMG-1000、VRV-BMG-1000。相近页不能确认是本型号。没有并进 VRV-BMG-1000。整条待核。"),
    pending("SEC-00474", VRV, "VRV-BMG-1000", BMG1000_SHOP,
            "官网行为管理页没有 VRV-BMG-1000 硬件规格表。中文百科打开后写 VRV BMG-1000、吞吐量 200Mbps、标准接口 2×100/1000BASE-T或2×1000M光口。日盛商城打开后写 VRV-BMG-1000、网络吞吐量 800Mbps、千兆电口 6个。两份三方同一栏对不上，且百科口数是可变范围。没有并进 BMG-1000 或 VRV_BMG。整条待核。"),
    pending("SEC-00475", VRV, "VRV-BMG-2000", BMG3000_NEWTON,
            "官网行为管理页没有 VRV-BMG-2000。百科没有打开后能看到 VRV-BMG-2000 整串的规格页。相近页 VRV BMG-1000、VRV BMG-3000 不能确认是本型号。没有并进 BMG-2000。整条待核。"),
    pending("SEC-00476", VRV, "VRV-BMG-3000", BMG3000_NEWTON,
            "官网行为管理页没有 VRV-BMG-3000。中文百科打开后写 VRV BMG-3000，标准接口 2×100/1000BASE-T或2×1000M光口。口数是可变范围。没有并进。整条待核。"),
    pending("SEC-00477", VRV, "VRV-NBG", VRV_BMG,
            "官网没有 VRV-NBG 硬件规格表。相近页是 VRV-NBG-10000、TAC-NBG/V2.0。相近页不能确认是本型号。没有并进 VRV-NBG-5000。整条待核。"),
    pending("SEC-00478", VRV, "VRV-NBG-5000", VRV_BMG,
            "官网没有 VRV-NBG-5000 硬件规格表。采购附件是 TAC-NBG/V2.0，不是本型号。相近页 VRV-NBG-10000 不能确认是本型号。没有并进。整条待核。"),
    exact("SEC-00479", BDCOM, "F5100-10", F5100_10_URL, F5100_10,
          "博达官网产品页技术参数打开后，硬件规格产品型号是 F5100-10，与库内一致。按完全匹配写入。页面写了 44mm，没有写 U，不补 rack_units。",
          "博达通信官网"),
    exact("SEC-00480", BDCOM, "F5100-21", F5100_21_URL, F5100_21,
          "博达官网产品页技术参数打开后，硬件规格产品型号是 F5100-21，与库内一致。按完全匹配写入。ZOL 三方页并发连接和安装方式与官网不一致，官网字段不用三方覆盖，也不把已命中的官方列改记待核。没有并进 F5100-10 或 F5100-24。",
          "博达通信官网"),
    series("SEC-00481", BDCOM, "F5100-24", F5100_24_URL, F5100_24,
           "博达官网解决方案页打开后点名 BDCOM F5100-24，并写出该型号自己的控制口、业务端口、吞吐和并发。只抄这一行。官网当前 F5100 分类列表没有单独产品页。按系列级参数写入。没有并进 F5100-10、F5100-21 或 F5100-22。ZOL 三方吞吐与官网不一致，官网字段不用三方覆盖。",
           "博达通信官网"),
    third("SEC-00482", BDCOM, "F5500-10", F5500_10_URL, F5500_10,
          "博达官网 F5500 分类列表打开后没有 F5500-10。ZOL 厂商页打开后正文有博达 F5500-10 和硬件环境表，按三方写入。来源标三方、低置信。没有第二份打开后的三方硬件表可对栏。没有并进 F5500-21。",
          "中关村在线"),
    exact("SEC-00483", BDCOM, "F5500-21", F5500_21_URL, F5500_21,
          "博达官网产品页技术参数打开后，硬件规格产品型号是 F5500-21，与库内一致。按完全匹配写入。官网表没有并发连接行。ZOL 和经销商页电源规格、并发连接与官网不一致，官网字段不用三方覆盖，也不把已命中的官方列改记待核。没有并进 F5500-10。",
          "博达通信官网"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    expected = [f"SEC-{n:05d}" for n in range(434, 484)]
    if ids != expected:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"仍未找到": 19, "待核": 23, "三方": 3, "完全匹配": 4, "系列级参数": 1}:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != ["SEC-00460", "SEC-00462", "SEC-00470", "SEC-00479", "SEC-00480", "SEC-00481", "SEC-00482", "SEC-00483"]:
        raise RuntimeError(writes)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b9_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47857:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47857, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in GUARD_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError((spec_id, product.field_count, product.model))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47857).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47858
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-9",
            source="官网" if official else "三方",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-22",
            channel_type="官网" if official else "三方",
            channel_note=None if official else "低置信",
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
        if official:
            item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    expected_ids = list(range(47858, 47866))
    if new_ids != expected_ids:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47865, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for row in ROWS:
        item = one(db, row["standard_id"])
        if (item.original_price, item.template_id) != before_price[row["standard_id"]]:
            raise RuntimeError(("price", row["standard_id"]))
        if item.model != row["new_model"]:
            raise RuntimeError(("model", row["standard_id"], item.model, row["new_model"]))
        if item.manufacturer != row["brand"]:
            raise RuntimeError(("brand", row["standard_id"]))
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in GUARD_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError(("guard", spec_id))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47865:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47865:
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
    if detail.cell(401, 2).value != "SEC-00433" or detail.cell(402, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47858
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
            _put(detail, 402 + offset, col, value)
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
    _put(summary, 96, 1, "第九批 50 条")
    _put(summary, 97, 1, "窗口 SEC-00434 到 SEC-00483。这 50 条补采前都没有规格，没有跳过行。")
    _put(summary, 98, 1, "完全匹配")
    _put(summary, 98, 2, counts["完全匹配"])
    _put(summary, 99, 1, "系列级参数")
    _put(summary, 99, 2, counts["系列级参数"])
    _put(summary, 100, 1, "三方")
    _put(summary, 100, 2, counts["三方"])
    _put(summary, 101, 1, "仍未找到")
    _put(summary, 101, 2, counts["仍未找到"])
    _put(summary, 102, 1, "待核")
    _put(summary, 102, 2, counts["待核"])
    _put(summary, 103, 1, "并入别名")
    _put(summary, 103, 2, counts["并入别名"])
    _put(summary, 104, 1, "改名")
    _put(summary, 104, 2, counts["写法偏差改名"])
    _put(summary, 105, 1, "新规格号")
    _put(summary, 105, 2, "47858-47865")
    _put(summary, 106, 1, "明细结束行")
    _put(summary, 106, 2, 451)
    if detail.cell(451, 2).value != "SEC-00483" or detail.cell(452, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00478":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if new_spec_ids != list(range(47858, 47866)):
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 451, counts, "pending_end", pending_row - 1)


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

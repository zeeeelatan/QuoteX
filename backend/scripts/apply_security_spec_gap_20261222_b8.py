"""安全库第八批 50 条补采。窗口 SEC-00384 到 SEC-00433。"""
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
BRAND = "安天/ANTIY"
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
}

YDC = "https://www.ydc360.com/goodsDetail?id="
AW_LIST = "https://www.ydc360.com/goodsList?keyWord=AW-C"
PTA_OFFICIAL = "https://www.antiy.cn/Security_Product/sdfx.html"
PTD_OFFICIAL = "https://www.antiy.cn/Security_Product/PTD.html"
PTF_OFFICIAL = "https://web.archive.org/web/20200511161636/https://antiy.cn/Security_Product/PTF.html"
IEP_OFFICIAL = "https://www.antiy.cn/Security_Product/IEP.html"


def pending(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "brand": BRAND, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def third(standard_id, model, goods_id, field_rows, basis):
    return {
        "standard_id": standard_id, "brand": BRAND, "model": model,
        "disposition": "三方", "new_model": model, "alias": None,
        "url": YDC + str(goods_id), "pdf": None, "fields": field_rows, "basis": basis,
        "confidence": "低", "source_type": "三方", "source_name": "易德诚商城",
    }


def table(rows, height=None):
    fields = [("商品介绍", name, value) for name, value in rows]
    if height:
        fields.append(("商品介绍", "机箱高度", height))
    return fields


AWC1006 = table([
    ("端口类型", "千兆电口"),
    ("端口数", "2个USB口；6个100/1000M电口"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "HTTP吞吐：500M"),
    ("其他特性", "1U机架，1个CONSOLE口，2个USB口；6个100/1000M电口，1组Bypass，500G 硬盘，单电源；无扩展口；"),
], "1U")
AWC1006N = table([
    ("端口类型", "千兆电口"),
    ("端口数", "6个100/1000M电口"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "500M"),
    ("其他特性", "1U机架，1个CONSOLE口，2个USB口；6个100/1000M电口，1组Bypass；500G 硬盘，单电源；无扩展口；"),
], "1U")
AWC1016 = table([
    ("端口类型", "千兆电口"),
    ("端口数", "1个CONSOLE口，2个USB口；6个100/1000M电口"),
    ("扩展模块插槽", "1个扩展槽，最大可支持14个网络接口，可扩展万兆接口；"),
    ("吞吐量", "HTTP吞吐：1000M；"),
    ("其他特性", "HTTP新建（CPS）：12000/s；HTTP新建事物能力（TPS）：16000/s；最大并发数：1000,000；HTTP最大并发数：150,000；DDOS防护能力：1.48MPPS（64字节）"),
])
PTA_FA100 = table([
    ("端口类型", "便携板"),
    ("端口数", "硬件规格：处理器2核四线程，内存16G，硬盘256G SSD"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "无"),
    ("其他特性", "便携式，APT高级威胁分析发现系统，内置安天反病毒引擎对文件样本进行多维静态和深度动态分析，发现各种文档溢出、漏洞利用和免杀木马等高级威胁。面向以分析为主的用户，内含安天通用型动态分析环境，深度检测文件2500/天"),
])
PTA_FM300 = table([
    ("端口类型", "千兆"),
    ("端口数", "4"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "无"),
    ("其他特性", "便携式智能终端威胁深度分析。内置安天反病毒引擎虚拟智能终端Android及IOS系统，深度检测文件，发现各种拦截马、仿冒应用等威胁。日动态文件分析量100个样本。软硬件3年，特征库/模拟分析环境1年升级服务"),
])
PTA_APK = table([
    ("端口类型", "千兆端口"),
    ("端口数", "6个千兆端口"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "无"),
    ("其他特性", "DN4000/BC移动威胁apk类行为鉴定模块"),
])
PTA_U2000 = table([
    ("端口类型", "千兆口"),
    ("端口数", "4个千兆口"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "无"),
    ("其他特性", "DN2000/BC特征库、模拟分析环境1年升级服务"),
])
PTA_UFA100 = table([
    ("端口类型", "千兆端口"),
    ("端口数", "4"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "深度检测文件2500/天"),
    ("其他特性", "特征库/模拟分析环境1年升级服务"),
])
PTA_UFA200 = table([
    ("端口类型", "千兆"),
    ("端口数", "4"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "无"),
    ("其他特性", "特征库/模拟分析环境1年升级服务"),
])
PTD_FP100 = table([
    ("端口类型", "千兆电口"),
    ("端口数", "1"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "文件还原检测吞吐量100M"),
    ("其他特性", "便携版处理器2核四线程，内存16G，硬盘256G SSD"),
])
PTF_IDS_MC3106E = table([
    ("端口类型", "千兆电口"),
    ("端口数", "6个千兆电口"),
    ("扩展模块插槽", "1个扩展槽，可扩4GE / 4SFP / 8GE / 8SFP / 4GE4SFP/2SFP+/4SFP+"),
    ("吞吐量", "网络吞吐率：20Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权；"),
])
PTF_IPS_MC3106ER = table([
    ("端口类型", "千兆电口"),
    ("端口数", "冗余电源，6个千兆电口"),
    ("扩展模块插槽", "1个扩展槽，可扩4GE / 4SFP / 8GE / 8SFP / 4GE4SFP"),
    ("吞吐量", "网络吞吐率：20Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权；"),
])
PTF_IPS_LN2004 = table([
    ("端口类型", "千兆电口"),
    ("端口数", "固化4个千兆电口"),
    ("扩展模块插槽", "标准1U，无"),
    ("吞吐量", "网络吞吐率：4Gbps，"),
    ("其他特性", "1年IPS特征库升级"),
], "1U")
PTF_IPS_MC3106 = table([
    ("端口类型", "千兆电口"),
    ("端口数", "6个千兆电口"),
    ("扩展模块插槽", "1个扩展槽，可扩4GE / 4SFP / 8GE / 8SFP / 4GE4SFP/2SFP+/4SFP+"),
    ("吞吐量", "网络吞吐率：8Gbps，并发连接：130万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权；"),
])
PTF_MC4100 = table([
    ("端口类型", "万兆防火墙"),
    ("端口数", "2冗余电源，6个千兆电口，8个千兆光口，2万兆光口"),
    ("扩展模块插槽", "1个扩展槽，可扩4GE/4SFP/8GE/8SFP/4GE4SFP/2SFP+/4SFP+"),
    ("吞吐量", "网络吞吐率：40Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权"),
])
PTF_MC3106ER = table([
    ("端口类型", "高端千兆防火墙"),
    ("端口数", "6个千兆电口"),
    ("扩展模块插槽", "1个扩展槽，可扩4GE/4SFP/8GE/8SFP/4GE4SFP"),
    ("吞吐量", "网络吞吐率：20Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权"),
])
PTF_IPS_MC3106E = table([
    ("端口类型", "千兆电口"),
    ("端口数", "6个千兆电口"),
    ("扩展模块插槽", "1个扩展槽，可扩4GE / 4SFP / 8GE / 8SFP / 4GE4SFP/2SFP+/4SFP+"),
    ("吞吐量", "网络吞吐率：20Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权；"),
])
PTF_MC4110 = table([
    ("端口类型", "万兆防火墙"),
    ("端口数", "2U冗余电源，6个千兆电口，8个千兆光，2万兆光"),
    ("扩展模块插槽", "1个扩展槽，可扩4GE/4SFP/8GE/8SFP/4GE4SFP/2SFP+/4SFP+"),
    ("吞吐量", "网络吞吐率：40Gbps，并发连接：800万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权"),
], "2U")
PTF_MC4106R = table([
    ("端口类型", "千兆电口"),
    ("端口数", "2U冗余电源，6个千兆电口"),
    ("扩展模块插槽", "1个扩展槽，可扩4GE / 4SFP / 8GE / 8SFP / 4GE4SFP / 2SFP+ / 4SFP+"),
    ("吞吐量", "网络吞吐率：20Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权；"),
], "2U")
PTF_IDS_LN2004 = table([
    ("端口类型", "千兆电口"),
    ("端口数", "固化4个千兆电口"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "网络吞吐率：4Gbps"),
    ("其他特性", "1年IDS特征库升级"),
])
PTF_MC3106EBLD = table([
    ("端口类型", "千兆电口"),
    ("端口数", "6"),
    ("扩展模块插槽", "1"),
    ("吞吐量", "20Gbps"),
    ("其他特性", "无"),
])
PTF_5402 = table([
    ("端口类型", "万兆防火墙"),
    ("端口数", "2U冗余电源，2个千兆电口"),
    ("扩展模块插槽", "4个扩展槽，可扩展4GE/4SFP/8GE/SFP/4GE4SFP/2SFP+"),
    ("吞吐量", "网络吞吐率：40Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权"),
], "2U")
PTF_IDS_MC4106R = table([
    ("端口类型", "千兆电口"),
    ("端口数", "6个千兆电口"),
    ("扩展模块插槽", "1个扩展槽，可扩4GE / 4SFP / 8GE / 8SFP / 4GE4SFP / 2SFP+ / 4SFP+"),
    ("吞吐量", "网络吞吐率：20Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权；"),
])
PTF_5412 = table([
    ("端口类型", "万兆防火墙"),
    ("端口数", "2U冗余电源，2个千兆电口"),
    ("扩展模块插槽", "4个扩展槽，可扩4GE/4SFP/8GE/8SFP/4GE4SFP/2SFP+"),
    ("吞吐量", "网络吞吐率：40Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权"),
], "2U")
PTF_LN2004 = table([
    ("端口类型", "标准1U防火墙"),
    ("端口数", "固化4个千兆电口"),
    ("扩展模块插槽", "无"),
    ("吞吐量", "网络吞吐率2Gbps，并发连接115万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权"),
], "1U")
PTF_6802 = table([
    ("端口类型", "万兆防火墙"),
    ("端口数", "2U冗余电源，2个千兆电口"),
    ("扩展模块插槽", "8个扩展槽，可扩4GE/4SFP/8GE/8SFP/4GE4SFP/2SFP+"),
    ("吞吐量", "网络吞吐率：50Gbps，并发连接：1500万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权"),
], "2U")
PTF_MC4106 = table([
    ("端口类型", "高端千兆防火墙"),
    ("端口数", "2U机架，6个千兆电口"),
    ("扩展模块插槽", "1个扩展槽，冗余电源，可扩4GE/4SFP/8GE/8SFP/4GE4SFP/2SFP+/4SFP+"),
    ("吞吐量", "网络吞吐率：20Gbps，并发连接：400万"),
    ("其他特性", "可选配防病毒、防攻击、上网行为管理等增强特性授权"),
], "2U")

THIRD_BASIS = "官网没有该型号规格。易德诚商城商品页标题和商品介绍规格表都有该型号，按三方写入。来源标三方、低置信。页面写了 U 的只写入规格正文机箱高度，不改 rack_units。没有第二份三方硬件表可对栏。"
PENDING_CHECK = "带斜杠检索为 0 条后，已用不含斜杠写法再查易德诚，并打开安天目录三页。太平洋电脑网、百度检索和百科也没有打开后正文能看到该型号整串的硬件规格表。"

ROWS = [
    third("SEC-00384", "AW-C-1006", 803378, AWC1006, THIRD_BASIS + "没有并进 AW-C-1006-N。"),
    third("SEC-00385", "AW-C-1006-N", 807336, AWC1006N, THIRD_BASIS + "没有并进 AW-C-1006。"),
    third("SEC-00386", "AW-C1016", 802434, AWC1016, THIRD_BASIS + "没有并进 AW-C-1006。页面没有写 U 或 RU，不改 rack_units。"),
    pending("SEC-00387", "AW-C1416", AW_LIST,
            "官网智甲页没有 AW-C1416。易德诚商城有 AW-C-1006、AW-C-1006-N 和 AW-C1016，没有本型号。" + PENDING_CHECK + "没有并进这些型号。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00388", "AW-C4030", AW_LIST,
            "官网智甲页没有 AW-C4030。易德诚商城没有本型号。Airwell AWC-4030 是空调，不是安天型号。" + PENDING_CHECK + "相近页不能确认是本型号。整条待核。"),
    pending("SEC-00389", "AW-C-8030", AW_LIST,
            "官网智甲页没有 AW-C-8030。易德诚商城没有本型号。Airwell AWC-8030 是空调，不是安天型号。" + PENDING_CHECK + "没有并进 AW-C4030。相近页不能确认是本型号。整条待核。"),
    third("SEC-00390", "PTA-APK-4000/BC", 810205, PTA_APK, THIRD_BASIS + "其他特性写了 DN4000/BC 模块，没有并进 PTA-DN4000/BC。"),
    pending("SEC-00391", "PTA-DM2000/BC", YDC + "811999",
            "官网追影页没有 PTA-DM2000/BC。易德诚商品页标题有该型号，但商品介绍规格图里 SSD 容量字符无法核对原文，不能凭记忆补字。没有第二份可核对的硬件规格表。整条待核。"),
    pending("SEC-00392", "PTA-DN2000/BC", PTA_OFFICIAL,
            "官网追影页没有 PTA-DN2000/BC。易德诚商城没有本型号。问答帖不写入。" + PENDING_CHECK + "相近追影页不能确认是本型号。整条待核。"),
    pending("SEC-00393", "PTA-DN4000/BC", PTA_OFFICIAL,
            "官网追影页没有 PTA-DN4000/BC。易德诚商城没有本型号。PTA-APK-4000/BC 页只在其他特性里写了 DN4000/BC 模块，不能确认是本型号。" + PENDING_CHECK + "没有并进。整条待核。"),
    third("SEC-00394", "PTA-FA100/BC", 808324, PTA_FA100, THIRD_BASIS + "没有并进 PTA-U-FA100/BC。"),
    pending("SEC-00395", "PTA-FM200/BC", PTA_OFFICIAL,
            "官网追影页没有 PTA-FM200/BC。易德诚商城有 PTA-FM300/BC，没有本型号。" + PENDING_CHECK + "没有并进 PTA-FM300/BC。相近页不能确认是本型号。整条待核。"),
    third("SEC-00396", "PTA-FM300/BC", 803204, PTA_FM300, THIRD_BASIS + "没有并进 PTA-FM200/BC。"),
    pending("SEC-00397", "PTA-PAK-2000/BC", PTA_OFFICIAL,
            "官网追影页没有 PTA-PAK-2000/BC。易德诚商城没有本型号。" + PENDING_CHECK + "相近追影页不能确认是本型号。整条待核。"),
    third("SEC-00398", "PTA-U-2000/BC", 814562, PTA_U2000, THIRD_BASIS + "其他特性写了 DN2000/BC 特征库，没有并进 PTA-DN2000/BC。"),
    pending("SEC-00399", "PTA-U-4000/BC", PTA_OFFICIAL,
            "官网追影页没有 PTA-U-4000/BC。易德诚商城有 PTA-U-2000/BC，没有本型号。" + PENDING_CHECK + "没有并进。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00400", "PTA-U-DM2000/BC", PTA_OFFICIAL,
            "官网追影页没有 PTA-U-DM2000/BC。易德诚商城有 PTA-DM2000/BC，没有本型号。" + PENDING_CHECK + "没有并进 PTA-DM2000/BC。相近页不能确认是本型号。整条待核。"),
    third("SEC-00401", "PTA-U-FA100/BC", 803100, PTA_UFA100, THIRD_BASIS + "没有并进 PTA-FA100/BC。"),
    third("SEC-00402", "PTA-U-FA200/BC", 803071, PTA_UFA200, THIRD_BASIS),
    third("SEC-00403", "PTD 1000B-FP100/BC", 803128, PTD_FP100, THIRD_BASIS),
    pending("SEC-00404", "PTD 1000B-ND2000", PTD_OFFICIAL,
            "官网探海页没有 PTD 1000B-ND2000。易德诚商城没有本型号。采购页只点名截断型号，没有硬件规格表。" + PENDING_CHECK + "没有并进 PTD 1000B-ND2000/BC。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00405", "PTD 1000B-ND2000/BC", PTD_OFFICIAL,
            "官网探海页没有 PTD 1000B-ND2000/BC。易德诚商城没有本型号。" + PENDING_CHECK + "没有并进 PTD 1000B-ND2000。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00406", "PTD 1000B-ND5000/BC", PTD_OFFICIAL,
            "官网探海页没有 PTD 1000B-ND5000/BC。易德诚商城没有本型号。" + PENDING_CHECK + "相近探海页不能确认是本型号。整条待核。"),
    pending("SEC-00407", "PTD 100B-LU100/BC", PTD_OFFICIAL,
            "官网探海页没有 PTD 100B-LU100/BC。易德诚商城没有本型号。行情页 VDS-100B 不是本型号。" + PENDING_CHECK + "相近页不能确认是本型号。整条待核。"),
    third("SEC-00408", "PTF-5402/BC", 813656, PTF_5402, THIRD_BASIS),
    third("SEC-00409", "PTF-5412/BC", 820293, PTF_5412, THIRD_BASIS),
    third("SEC-00410", "PTF-6802/BC", 822418, PTF_6802, THIRD_BASIS),
    third("SEC-00411", "PTF-IDS-LN2004/BC", 802854, PTF_IDS_LN2004, THIRD_BASIS + "没有并进 PTF-LN2004/BC 或 PTF-IPS-LN2004/BC。"),
    pending("SEC-00412", "PTF-IDS-MC3106/BC", PTF_OFFICIAL,
            "官网镇关页没有 PTF-IDS-MC3106/BC。易德诚商城有 PTF-IDS-MC3106-E/BC，没有本型号。" + PENDING_CHECK + "没有并进。相近页不能确认是本型号。整条待核。"),
    third("SEC-00413", "PTF-IDS-MC3106-E/BC", 800892, PTF_IDS_MC3106E, THIRD_BASIS + "没有并进 PTF-MC3106-E/BC 或 PTF-IPS-MC3106-E/BC。"),
    pending("SEC-00414", "PTF-IDS-MC3106-ER/BC", PTF_OFFICIAL,
            "官网镇关页没有 PTF-IDS-MC3106-ER/BC。易德诚商城有 PTF-IPS-MC3106-ER/BC 和 PTF-MC3106-ER/BC，没有本型号。" + PENDING_CHECK + "没有并进。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00415", "PTF-IDS-MC4106/BC", PTF_OFFICIAL,
            "官网镇关页没有 PTF-IDS-MC4106/BC。易德诚商城有 PTF-IDS-MC4106-R/BC 和 PTF-MC4106/BC，没有本型号。" + PENDING_CHECK + "没有并进。相近页不能确认是本型号。整条待核。"),
    third("SEC-00416", "PTF-IDS-MC4106-R/BC", 814471, PTF_IDS_MC4106R, THIRD_BASIS + "没有并进 PTF-MC4106-R/BC 或 PTF-IPS-MC4106-R/BC。"),
    third("SEC-00417", "PTF-IPS-LN2004/BC", 801175, PTF_IPS_LN2004, THIRD_BASIS + "没有并进 PTF-LN2004/BC 或 PTF-IDS-LN2004/BC。"),
    third("SEC-00418", "PTF-IPS-MC3106/BC", 801355, PTF_IPS_MC3106, THIRD_BASIS + "没有并进 PTF-MC3106/BC 或 PTF-IDS-MC3106/BC。"),
    third("SEC-00419", "PTF-IPS-MC3106-E/BC", 801741, PTF_IPS_MC3106E, THIRD_BASIS + "没有并进 PTF-MC3106-E/BC 或 PTF-IDS-MC3106-E/BC。"),
    third("SEC-00420", "PTF-IPS-MC3106-ER/BC", 801149, PTF_IPS_MC3106ER, THIRD_BASIS + "没有并进 PTF-MC3106-ER/BC 或 PTF-IDS-MC3106-ER/BC。"),
    pending("SEC-00421", "PTF-IPS-MC4106/BC", PTF_OFFICIAL,
            "官网镇关页没有 PTF-IPS-MC4106/BC。易德诚商城有 PTF-MC4106/BC，没有本型号。" + PENDING_CHECK + "没有并进。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00422", "PTF-IPS-MC4106-R/BC", PTF_OFFICIAL,
            "官网镇关页没有 PTF-IPS-MC4106-R/BC。易德诚商城有 PTF-MC4106-R/BC 和 PTF-IDS-MC4106-R/BC，没有本型号。" + PENDING_CHECK + "没有并进。相近页不能确认是本型号。整条待核。"),
    third("SEC-00423", "PTF-LN2004/BC", 820622, PTF_LN2004, THIRD_BASIS + "没有并进 PTF-IDS-LN2004/BC、PTF-IPS-LN2004/BC 或 PTF-LN2004-BLDL。"),
    pending("SEC-00424", "PTF-LN2004-BLDL", PTF_OFFICIAL,
            "官网镇关页没有 PTF-LN2004-BLDL。易德诚商城有 PTF-LN2004/BC，没有本型号。" + PENDING_CHECK + "没有并进。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00425", "PTF-MC3106/BC", PTF_OFFICIAL,
            "官网镇关页没有 PTF-MC3106/BC。易德诚商城有 PTF-MC3106-ER/BC 和 PTF-MC3106-E-BLD，没有本型号。" + PENDING_CHECK + "没有并进。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00426", "PTF-MC3106-BLD", PTF_OFFICIAL,
            "官网镇关页没有 PTF-MC3106-BLD。易德诚商城没有本型号。" + PENDING_CHECK + "没有并进 PTF-MC3106/BC 或 PTF-MC3106-E-BLD。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00427", "PTF-MC3106-E/BC", PTF_OFFICIAL,
            "官网镇关页没有 PTF-MC3106-E/BC。易德诚商城有 PTF-IDS-MC3106-E/BC 和 PTF-IPS-MC3106-E/BC，没有本型号。" + PENDING_CHECK + "没有并进。相近页不能确认是本型号。整条待核。"),
    third("SEC-00428", "PTF-MC3106-E-BLD", 802934, PTF_MC3106EBLD, THIRD_BASIS + "没有并进 PTF-MC3106/BC、PTF-MC3106-BLD 或 PTF-MC3106-E/BC。"),
    third("SEC-00429", "PTF-MC3106-ER/BC", 801694, PTF_MC3106ER, THIRD_BASIS + "没有并进 PTF-MC3106/BC 或 PTF-IPS-MC3106-ER/BC。"),
    third("SEC-00430", "PTF-MC4100/BC", 801679, PTF_MC4100, THIRD_BASIS),
    third("SEC-00431", "PTF-MC4106/BC", 823235, PTF_MC4106, THIRD_BASIS + "没有并进 PTF-MC4106-R/BC。"),
    third("SEC-00432", "PTF-MC4106-R/BC", 802424, PTF_MC4106R, THIRD_BASIS + "没有并进 PTF-MC4106/BC。"),
    third("SEC-00433", "PTF-MC4110/BC", 802014, PTF_MC4110, THIRD_BASIS),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    expected = [f"SEC-{n:05d}" for n in range(384, 434)]
    if ids != expected:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"三方": 27, "待核": 23}:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if len(writes) != 27:
        raise RuntimeError(writes)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b8_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47830:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47830, True):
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
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47830).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47831
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-8",
            source="三方",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-22",
            channel_type="三方",
            channel_note="低置信",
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
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    expected_ids = list(range(47831, 47858))
    if new_ids != expected_ids:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47857, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
        expected_model = next(r["new_model"] for r in ROWS if r["standard_id"] == standard_id)
        if item.model != expected_model:
            raise RuntimeError(("model", standard_id, item.model, expected_model))
        if item.manufacturer != BRAND:
            raise RuntimeError(("brand", standard_id))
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47857:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47857:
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
    if detail.cell(351, 2).value != "SEC-00383" or detail.cell(352, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47831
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
            _put(detail, 352 + offset, col, value)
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
    _put(summary, 85, 1, "第八批 50 条")
    _put(summary, 86, 1, "窗口 SEC-00384 到 SEC-00433。这 50 条补采前都没有规格，没有跳过行。")
    _put(summary, 87, 1, "完全匹配")
    _put(summary, 87, 2, counts["完全匹配"])
    _put(summary, 88, 1, "系列级参数")
    _put(summary, 88, 2, counts["系列级参数"])
    _put(summary, 89, 1, "三方")
    _put(summary, 89, 2, counts["三方"])
    _put(summary, 90, 1, "仍未找到")
    _put(summary, 90, 2, counts["仍未找到"])
    _put(summary, 91, 1, "待核")
    _put(summary, 91, 2, counts["待核"])
    _put(summary, 92, 1, "并入别名")
    _put(summary, 92, 2, counts["并入别名"])
    _put(summary, 93, 1, "改名")
    _put(summary, 93, 2, counts["写法偏差改名"])
    _put(summary, 94, 1, "新规格号")
    _put(summary, 94, 2, "47831-47857")
    _put(summary, 95, 1, "明细结束行")
    _put(summary, 95, 2, 401)
    if detail.cell(401, 2).value != "SEC-00433" or detail.cell(402, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00427":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if new_spec_ids != list(range(47831, 47858)):
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 401, counts, "pending_end", pending_row - 1)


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

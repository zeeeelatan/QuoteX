"""安全库第十批 50 条补采。窗口 SEC-00484 到 SEC-00535，跳过已有规格的 SEC-00524、SEC-00525。"""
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
    47858: (6, "KFW-1000"),
    47859: (2, "KFW-4000"),
    47860: (19, "BMG-500"),
    47861: (12, "F5100-10"),
    47862: (12, "F5100-21"),
    47863: (5, "F5100-24"),
    47864: (13, "F5500-10"),
    47865: (12, "F5500-21"),
    47866: (26, "PA300"),
}
SKIP_SPECS = {37196: (6, "Guard3000-Blade-A"), 37197: (6, "Guard3000-Blade-S")}

BDCOM = "博达通信/BDCOM"
BOZHI = "博智/BOZHI"
LANSECS = "菜恩赛克/LanSecS"
CHENG = "成众志/ChengZhongZhi"
TRUNKEY = "创旗/Trunkey"
DATANG = "大唐电信/Datang Telecom"
DATCENT = "德讯/Datcent"
DPTECH = "迪普/Dptech"

F5500_24_URL = "https://detail.zol.com.cn/manufacturer/index890.html"
F5500_CAT = "https://www.bdcom.com.cn/c/21"
V66_EQ_URL = "http://bozhisoft.com/?p=27&a=view&r=124"
V66_Q_URL = "http://bozhisoft.com/?p=27&a=view&r=125"
V66_61_URL = "http://bozhisoft.com/?p=27&a=view&r=117"
V66_EPQ_PCIE = "http://bozhisoft.com/?p=27&a=view&r=112"
V66_EPQ_UEFI = "http://bozhisoft.com/?p=27&a=view&r=152"
V66_GPE_PCIE = "http://bozhisoft.com/?p=27&a=view&r=114"
V66_GPE_UEFI = "http://bozhisoft.com/?p=27&a=view&r=156"
V66_GPQ_URL = "http://bozhisoft.com/?p=27&a=view&r=123"
V66_PQ_URL = "http://bozhisoft.com/?p=27&a=view&r=119"
LANSECS_URL = "https://www.sbr-info.com/product-detail-firewall.html"
CHENG_URL = "http://www.chengzhongzhi.com"
TRUNKEY_URL = "http://trunkey.com/pro_safety.html"
DATANG_MALL = "http://hankemaoyi.com/?product-10776.html"
DATANG_MYPRICE = "http://www.myprice.com.cn/manu/front/productlist_1201_0_142_0_1.html"
ICS_URL = "http://www.datcent.com/product/ics/"
CACHE_BOOK = "https://max.book118.com/html/2026/0710/5304034300013241.shtm"
DAC_PDF_URL = "http://www.dptech.com/upload/201807/DPtech%20DAC%E7%89%A9%E8%81%94%E7%BD%91%E5%BA%94%E7%94%A8%E5%AE%89%E5%85%A8%E6%8E%A7%E5%88%B6%E7%B3%BB%E7%BB%9F%E5%BD%A9%E9%A1%B5.pdf"
DAC_EN_URL = "https://www.dptech.com/index.php?a=lists&c=index&catid=1450&m=content&tmp=2"
DAC_PDF = "Dptech_DAC_物联网应用安全控制系统彩页_201807.pdf"
GUARD_EN_URL = "https://www.dptech.com/en/upload/201512/DPtech_Anti-DDoS_Series_Product_Data_Sheet.pdf"
GUARD_EN_PDF = "Dptech_Anti-DDoS_Series_Product_Data_Sheet_201512.pdf"
GUARD_201304_URL = "http://www.dptechnology.net/upload/201304/DPtech%E5%BC%82%E5%B8%B8%E6%B5%81%E9%87%8F%E6%B8%85%E6%B4%97%E5%BD%A9%E9%A1%B5.pdf"
GUARD_2021_URL = "https://www.dptech.com/uploadfile/2021/0611/20210611045022874.pdf"
GUARD_201709_URL = "http://www.dptech.com/upload/201709/DPtech%20Guard3000%20%E5%BC%82%E5%B8%B8%E6%B5%81%E9%87%8F%E6%B8%85%E6%B4%97%E7%B3%BB%E5%88%97%E4%BA%A7%E5%93%81%E5%BD%A9%E9%A1%B5.pdf"
GE_X_URL = "https://detail.zol.com.cn/1360/1359040/param.shtml"
TA_X_URL = "https://detail.zol.com.cn/1360/1359038/param.shtml"
TM_X_URL = "https://detail.zol.com.cn/1360/1359037/param.shtml"
IDS_BOOK = "https://max.book118.com/html/2026/0617/8002123051010102.shtm"
IPS_PDF = "https://www.dptech.com/uploadfile/datasheet/DPtech%20IPS2000%20%E7%B3%BB%E5%88%97%E5%85%A5%E4%BE%B5%E9%98%B2%E5%BE%A1%E7%B3%BB%E7%BB%9F%E5%BD%A9%E9%A1%B5.pdf"

WANTED = [
    "SEC-00484", "SEC-00485", "SEC-00486", "SEC-00487", "SEC-00488", "SEC-00489", "SEC-00490", "SEC-00491",
    "SEC-00492", "SEC-00493", "SEC-00494", "SEC-00495", "SEC-00496", "SEC-00497", "SEC-00498",
    "SEC-00499", "SEC-00500", "SEC-00501", "SEC-00502", "SEC-00503", "SEC-00504", "SEC-00505", "SEC-00506",
    "SEC-00507", "SEC-00508", "SEC-00509", "SEC-00510", "SEC-00511", "SEC-00512", "SEC-00513",
    "SEC-00514", "SEC-00515", "SEC-00516", "SEC-00517", "SEC-00518", "SEC-00519", "SEC-00520", "SEC-00521",
    "SEC-00522", "SEC-00523", "SEC-00526", "SEC-00527", "SEC-00528", "SEC-00529", "SEC-00530",
    "SEC-00531", "SEC-00532", "SEC-00533", "SEC-00534", "SEC-00535",
]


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


def series(standard_id, brand, model, url, field_rows, basis, source_name, pdf=None):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "系列级参数", "new_model": model, "alias": None,
        "url": url, "pdf": pdf, "fields": field_rows, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


def rename(standard_id, brand, model, new_model, url, field_rows, basis, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "写法偏差改名", "new_model": new_model, "alias": model,
        "url": url, "pdf": None, "fields": field_rows, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


def hw(rows):
    return [("硬件规格", name, value) for name, value in rows]


F5500_24 = hw([
    ("控制端口", "1个CON (RJ45)"),
    ("业务端口", "4个GE光口+10个GE电口,支持1组Bypass"),
    ("其他业务", "1个USB接口，内置500GB硬盘"),
    ("吞吐能力", "4Gbps"),
    ("并发连接", "100万"),
    ("安装方式", "19英寸标准机架"),
    ("设备尺寸", "440x263x44mm"),
    ("设备重量", "2.9Kg"),
    ("电源规格", "内置双路220VAC"),
    ("整机功耗", "最大25W"),
    ("工作温度", "0℃至50℃"),
    ("工作湿度", "10%至95%(非冷凝)"),
])
V66_EQ = hw([
    ("物理尺寸", "128mm×57mm×16mm"),
    ("安装通讯", "PCI-E"),
    ("主控/接口芯片", "PCIE专用接口、 BOZHI单硬盘芯片"),
    ("物理介质接口（网络接口）", "RJ45"),
    ("使用网络类型", "100M以太网"),
    ("功率", "＜ 1W"),
    ("供电电源", "5V"),
    ("工作环境", "0~60℃"),
    ("湿度环境", "20%-90%"),
    ("机箱要求", "支持大、小机箱，支持所有品牌商用机机箱"),
    ("隔离方式", "单硬盘双网隔离，支持单双布线"),
])
V66_Q = hw([
    ("物理尺寸", "128mm×57mm×16mm"),
    ("安装通讯", "PCI"),
    ("主控/接口芯片", "PCI 接口、 BOZHI单硬盘芯片"),
    ("物理介质接口（网络接口）", "RJ45"),
    ("使用网络类型", "100M以太网"),
    ("功率", "＜ 1W"),
    ("供电电源", "5V"),
    ("工作环境", "0~60℃"),
    ("湿度环境", "20%-90%"),
    ("机箱要求", "支持大、小机箱，支持所有品牌商用机机箱"),
    ("隔离方式", "单硬盘双网隔离，支持单双布线"),
])
V66_61 = hw([
    ("工作电压", "＋5V，由USB总线提供，不需外接电源"),
    ("储藏温度", "－55～＋125 ℃"),
    ("工作温度", "0～＋70 ℃"),
    ("物理尺寸", "长92 mm，宽80mm ，高30mm"),
    ("总线模式", "USB接口"),
    ("内外网切换软件", "BOZHI V66-6.1"),
    ("网络标准", "10/100M以太网方式"),
])
V66_GPQ = hw([
    ("物理尺寸", "128mm×57mm×16mm"),
    ("安装通讯", "PCI"),
    ("主控/接口芯片", "PCI 接口、 BOZHI芯片"),
    ("物理介质接口（网络接口）", "RJ45"),
    ("使用网络类型", "1000M以太网"),
    ("硬盘接口", "SATA电源接口"),
    ("功率", "＜ 1W"),
    ("供电电源", "5V"),
    ("工作环境", "0~60℃"),
    ("湿度环境", "20%-90%"),
    ("机箱要求", "支持大、小机箱，支持所有品牌商用机机箱"),
    ("隔离方式", "双硬盘双网隔离，支持单双布线；使用电源切换方式"),
])
V66_PQ = hw([
    ("物理尺寸", "128mm×57mm×16mm"),
    ("安装通讯", "PCI"),
    ("主控/接口芯片", "PCI 接口、 BOZHI芯片"),
    ("物理介质接口（网络接口）", "RJ45"),
    ("使用网络类型", "100M以太网"),
    ("硬盘接口", "SATA电源接口"),
    ("功率", "＜ 1W"),
    ("供电电源", "5V"),
    ("工作环境", "0~60℃"),
    ("湿度环境", "20%-90%"),
    ("机箱要求", "支持大、小机箱，支持所有品牌商用机机箱。"),
    ("隔离方式", "双硬盘双网隔离，支持单双布线；使用电源切换方式。"),
])
ICS2000 = hw([
    ("产品型号", "ICS2000"),
    ("工作电压 （双路冗余）", "220VAC"),
    ("输出功率", "300W"),
    ("硬件平台", "2U,6×千兆网口 双电源 液晶显示"),
    ("机械尺寸", "440mm（宽）*460mm（深）*90mm（高）"),
    ("工作温度", "10℃～35℃"),
    ("存储温度", "-40℃～70℃"),
    ("机箱高度", "2U"),
])
ICS3000 = hw([
    ("产品型号", "ICS3000"),
    ("工作电压 （双路冗余）", "220VAC"),
    ("输出功率", "770W"),
    ("硬件平台", "1U，2×千兆网口 双电源 可支持RAID"),
    ("机械尺寸", "485mm（宽）*690mm（深）*45mm（高）"),
    ("工作温度", "10℃～35℃"),
    ("存储温度", "-40℃～70℃"),
    ("机箱高度", "1U"),
])
DAC_BLADE_AI = hw([
    ("产品型号", "DAC-Blade-AI"),
    ("视频监控场景处理能力", "1600 路 4M 码流 IP 摄像机，整机最大可扩展至 16000 路"),
    ("性能扩展", "支持云板卡技术，实现多块业务板卡性能叠加"),
    ("主机最大槽位数", "支持 10 个业务槽"),
    ("最大接口数", "最大可扩展至 480 个千兆口、320 个万兆口、40 个 40G 光口"),
    ("硬件冗余", "支持双主控冗余备份；支持电源、风扇等关键硬件冗余配置"),
    ("工作温度", "0~45℃"),
])
DAC_BLADE_S = hw([
    ("产品型号", "DAC-Blade-S"),
    ("视频监控场景处理能力", "800 路 4M 码流 IP 摄像机，整机最大可扩展至 8000 路"),
    ("性能扩展", "支持云板卡技术，实现多块业务板卡性能叠加"),
    ("主机最大槽位数", "支持 10 个业务槽"),
    ("最大接口数", "最大可扩展至 480 个千兆口、320 个万兆口、40 个 40G 光口"),
    ("硬件冗余", "支持双主控冗余备份；支持电源、风扇等关键硬件冗余配置"),
    ("工作温度", "0~45℃"),
])
GUARD_GA = hw([
    ("Interface", "1xConsole, 4xGE SFP, 4xGE"),
    ("Slot", "1 slot"),
    ("CF Card", "1GB"),
    ("DDR SDRAM", "2GB"),
    ("Dimensions (W × D × H)", "430x261x44 mm"),
    ("Power Supply", "2"),
    ("Rated Voltage Max Current", "100-240VAC; 1.5A"),
    ("Max Power Consumption", "150 W"),
    ("MTBF", "36 years"),
    ("Operating Temperature", "0°C to 45°C (32 to 113°F)"),
    ("Relative Humidity", "10% to 95%"),
    ("Weight", "3.75 kg"),
])
GUARD_GE = hw([
    ("Interface", "1xConsole, 8xGE 8Combo, 16xGE SFP"),
    ("Slot", "2 slot"),
    ("CF Card", "2GB"),
    ("DDR SDRAM", "8GB"),
    ("Dimensions (W × D × H)", "436x360x44 mm"),
    ("Power Supply", "2"),
    ("Rated Voltage Max Current", "100-240VAC; 1.8A"),
    ("Max Power Consumption", "150 W"),
    ("MTBF", "36 years"),
    ("Operating Temperature", "0°C to 45°C (32 to 113°F)"),
    ("Relative Humidity", "10% to 95%"),
    ("Weight", "5.6 kg"),
])
GUARD_TS = hw([
    ("Interface", "1xConsole, 4xGE SFP+, 2xGE, 4xGE Comboo"),
    ("Slot", "4 slot"),
    ("CF Card", "2GB"),
    ("DDR SDRAM", "16GB"),
    ("Dimensions (W × D × H)", "436x510x88 mm"),
    ("Power Supply", "2"),
    ("Rated Voltage Max Current", "100-240VAC; 1.8A"),
    ("Max Power Consumption", "300 W"),
    ("MTBF", "36 years"),
    ("Operating Temperature", "0°C to 45°C (32 to 113°F)"),
    ("Relative Humidity", "10% to 95%"),
    ("Weight", "22 kg"),
])
GE_X = hw([
    ("端口", "4GE电+4GE光+2万兆（SFP+）"),
    ("扩展槽位", "2个"),
    ("电源", "AC双电源"),
    ("机箱高度", "2U"),
    ("工作温度", "0~45°"),
    ("吞吐量", "8Gbps"),
    ("每秒新建连接数（万）", "12"),
    ("最大并发连接数（万）", "800"),
])
TA_X = hw([
    ("端口", "4GE电+4GE光+2万兆（SFP+）"),
    ("扩展槽位", "2个"),
    ("电源", "AC双电源"),
    ("机箱高度", "1U"),
    ("工作温度", "0~45°"),
    ("吞吐量", "20Gbps"),
    ("每秒新建连接数（万）", "30"),
    ("最大并发连接数（万）", "1500"),
])
TM_X = hw([
    ("端口", "4GE电+4GE光+2万兆（SFP+）"),
    ("扩展槽位", "2个"),
    ("电源", "AC双电源"),
    ("机箱高度", "2U"),
    ("工作温度", "0~45°"),
    ("吞吐量", "10Gbps"),
    ("每秒新建连接数（万）", "25"),
    ("最大并发连接数（万）", "1500"),
])

LANSECS_NOTE = (
    "圣博润官网防火墙页打开后只有 LanSecS 第二代防火墙系统 NGFW 系列介绍，没有本型号整串，也没有硬件规格表。"
    "天融信 NGFW 3000 是另一厂商产品，没有抄。金马商城只看到菜思赛克品牌名，没有本型号硬件表。"
    "相近系列页不能确认是本型号。没有并进其他 NGFW 型号。整条待核。"
)
DATANG_NOTE = (
    "大唐高鸿 MyPrice 防火墙列表打开后是 LongTech-NP-F10、F400、F450、F500，没有本型号整串。"
    "瀚科商城商品页打开后只有商品名称、型号 DTT-FW2000、品牌大唐，详细参数没有硬件规格表。"
    "检索到的张力计、扭矩仪页面不是大唐安全设备。官网和三方都没有本型号硬件规格，相近 LongTech 页不能确认是本型号。"
)
GUARD_NEAR = (
    "官网 2021 异常流量检测/清洗彩页产品系列写的是 Guard3000-GA-X、Guard3000-GE-XI、Guard3000-TA-XI、"
    "Guard3000-TM-XI、Guard3000-Blade-17E，没有本型号自己的硬件列。"
    "201709、201801 彩页硬件表只有 Guard3000-Blade-S/A/N/E。"
    "相近型号不能确认是本产品。没有并进。整条待核。"
)

ROWS = [
    third("SEC-00484", BDCOM, "F5500-24", F5500_24_URL, F5500_24,
          "博达官网 F5500 分类列表打开后没有 F5500-24。ZOL 厂商页打开后正文有博达 F5500-24 和硬件环境表，按三方写入。来源标三方、低置信。没有第二份打开后的三方硬件表可对栏。没有并进 F5500-10 或 F5500-21。44mm 只写在设备尺寸，没有改 rack_units。",
          "中关村在线"),
    rename("SEC-00485", BOZHI, "V66 7.1EQ", "V66-7.1EQ", V66_EQ_URL, V66_EQ,
           "博智官网产品页打开后标题和控标参数型号是 V66-7.1EQ（PCI-E），与库内 V66 7.1EQ 只差空格和连字符。按官方参数页型号改名，原型号录为别名。没有并进 V66 7.1Q。",
           "博智官网"),
    rename("SEC-00486", BOZHI, "V66 7.1Q", "V66-7.1Q", V66_Q_URL, V66_Q,
           "博智官网产品页打开后标题和控标参数型号是 V66-7.1Q（PCI），与库内 V66 7.1Q 只差空格和连字符。按官方参数页型号改名，原型号录为别名。没有并进 V66 7.1EQ。",
           "博智官网"),
    exact("SEC-00487", BOZHI, "V66-6.1", V66_61_URL, V66_61,
          "博智官网产品页打开后标题和控标参数型号是 V66-6.1（USB），与库内一致。按完全匹配写入。",
          "博智官网"),
    pending("SEC-00488", BOZHI, "V66EPQ", V66_EPQ_PCIE,
            "博智官网同时有 V66EPQ（PCI-E）和 V66EPQ（UEFI）两页。PCI-E 页物理尺寸 128mm×57mm×16mm，UEFI 页 115mm×72mm×16mm。库内型号没有写 PCI-E 或 UEFI，不能确认是哪一款。没有并进 V66GPQ 或 V66PQ。整条待核。"),
    pending("SEC-00489", BOZHI, "V66GPE", V66_GPE_PCIE,
            "博智官网同时有 V66GPE（PCI-E千兆版）和 V66GPE（UEFI千兆版）两页。PCI-E 页物理尺寸 128mm×57mm×16mm、1000M以太网，UEFI 页 115mm×72mm×16mm、100/1000M以太网。库内型号没有写 PCI-E 或 UEFI，不能确认是哪一款。整条待核。"),
    exact("SEC-00490", BOZHI, "V66GPQ", V66_GPQ_URL, V66_GPQ,
          "博智官网产品页打开后标题和控标参数型号是 V66GPQ（PCI千兆版），与库内一致。按完全匹配写入。没有并进 V66EPQ 或 V66PQ。",
          "博智官网"),
    exact("SEC-00491", BOZHI, "V66PQ", V66_PQ_URL, V66_PQ,
          "博智官网产品页打开后标题是 V66 PQ（PCI），控标参数正文型号是 V66PQ（PCI）。空格算写法偏差，正文已出现库内整串 V66PQ。按完全匹配写入，不改名。没有并进 V66EPQ 或 V66GPQ。",
          "博智官网"),
    pending("SEC-00492", LANSECS, "NGFW-1500", LANSECS_URL, LANSECS_NOTE + "没有并进 NGFW-3000 或 NGFW-3500。"),
    pending("SEC-00493", LANSECS, "NGFW-3000", LANSECS_URL, LANSECS_NOTE + "没有并进 NGFW-1500 或 NGFW-3500。"),
    pending("SEC-00494", LANSECS, "NGFW-3500", LANSECS_URL, LANSECS_NOTE + "没有并进 NGFW-1500 或 NGFW-3000。"),
    missing("SEC-00495", LANSECS, "菜思赛克V2.0", LANSECS_URL,
            "圣博润官网防火墙页打开后没有菜思赛克V2.0。金马商城列表只出现菜思赛克品牌名，没有本型号硬件表。官网和三方都没有该型号，也没有能对上本型号的相近规格页。记仍未找到。"),
    pending("SEC-00496", CHENG, "DSESS-WLV880", CHENG_URL,
            "成众志官网 curl 和抓取返回失败。公开新闻只点名 DSESS-CVS880，没有本型号硬件规格表。相近 DSESS 型号不能确认是本产品。没有并进 DSESS-YDW880。整条待核。"),
    pending("SEC-00497", CHENG, "DSESS-YDW880", CHENG_URL,
            "成众志官网 curl 和抓取返回失败。公开新闻只点名 DSESS-CVS880，没有本型号硬件规格表。相近 DSESS 型号不能确认是本产品。没有并进 DSESS-WLV880。整条待核。"),
    missing("SEC-00498", TRUNKEY, "TSDS-500", TRUNKEY_URL,
            "创旗官网信息安全系统页打开后只有 IDC/CDN/云计算 ISMS 介绍，没有 TSDS-500。检索到的幻灯和其他 TSDS 页对不上本型号。官网和三方都没有该型号，也没有能对上本型号的相近规格页。记仍未找到。"),
    missing("SEC-00499", DATANG, "DTFB-1400W", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTFB-1700W、DTFB-1800W 或 DTFB-500W。记仍未找到。"),
    missing("SEC-00500", DATANG, "DTFB-1700W", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTFB-1400W、DTFB-1800W 或 DTFB-500W。记仍未找到。"),
    missing("SEC-00501", DATANG, "DTFB-1800W", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTFB-1400W、DTFB-1700W 或 DTFB-500W。记仍未找到。"),
    missing("SEC-00502", DATANG, "DTFB-500W", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTFB-1400W、DTFB-1700W 或 DTFB-1800W。记仍未找到。"),
    missing("SEC-00503", DATANG, "DTT-FW1000", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-FW1000-SOHO。记仍未找到。"),
    missing("SEC-00504", DATANG, "DTT-FW1000-SOHO", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-FW1000。记仍未找到。"),
    missing("SEC-00505", DATANG, "DTT-FW2000", DATANG_MALL,
            "瀚科商城商品页打开后正文有大唐防火墙 DTT-FW2000，详细参数只有商品名称、型号、品牌，没有硬件规格表。不能当三方规格写入。MyPrice 大唐列表是 LongTech-NP 系列。没有并进 DTT-FW3000 或 DTT-FW4000。记仍未找到。"),
    missing("SEC-00506", DATANG, "DTT-FW3000", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-FW2000 或 DTT-FW4000。记仍未找到。"),
    missing("SEC-00507", DATANG, "DTT-FW4000", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-FW2000 或 DTT-FW3000。记仍未找到。"),
    missing("SEC-00508", DATANG, "DTT-NA1000", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-NA2000、DTT-NA3000 或 DTT-NA5500。记仍未找到。"),
    missing("SEC-00509", DATANG, "DTT-NA2000", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-NA1000、DTT-NA3000 或 DTT-NA5500。记仍未找到。"),
    missing("SEC-00510", DATANG, "DTT-NA3000", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-NA1000、DTT-NA2000 或 DTT-NA5500。记仍未找到。"),
    missing("SEC-00511", DATANG, "DTT-NA5500", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-NA1000、DTT-NA2000 或 DTT-NA3000。记仍未找到。"),
    missing("SEC-00512", DATANG, "DTT-SI1000S", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-SI1200S。记仍未找到。"),
    missing("SEC-00513", DATANG, "DTT-SI1200S", DATANG_MYPRICE, DATANG_NOTE + "没有并进 DTT-SI1000S。记仍未找到。"),
    series("SEC-00514", DATCENT, "ICS2000", ICS_URL, ICS2000,
           "德讯官网 ICS 规格参数表打开后，产品型号列有 ICS2000，只抄该列。工作温度、存储温度是通栏，表头型号包含 ICS2000。按系列级参数写入。机箱高度只写 2U，没有改 rack_units。没有并进 ICS3000 或 ICS5000。",
           "德讯科技官网"),
    series("SEC-00515", DATCENT, "ICS3000", ICS_URL, ICS3000,
           "德讯官网 ICS 规格参数表打开后，产品型号列有 ICS3000，只抄该列。工作温度、存储温度是通栏，表头型号包含 ICS3000。按系列级参数写入。机箱高度只写 1U，没有改 rack_units。没有并进 ICS2000 或 ICS5000。",
           "德讯科技官网"),
    pending("SEC-00516", DATCENT, "ICS5000", ICS_URL,
            "德讯官网 ICS 页打开后所有型号只有 ICS2000、ICS3000 和许可 ICS-50、ICS-100，没有 ICS5000。相近 ICS2000、ICS3000 不能确认是本产品。检索到的 ICS-5000 是赛默飞离子色谱。没有并进。整条待核。"),
    pending("SEC-00517", DPTECH, "Cache3000-GC-C", CACHE_BOOK,
            "迪普官网检索没有 Cache3000-GC-C 规格页。book118 预览页打开后只有 DeepCache 安装手册封面，正文硬件表没有打开。检索摘要不能当结论。ADX3000-GC 是另一产品。没有并进 Cache3000-MC。整条待核。"),
    pending("SEC-00518", DPTECH, "Cache3000-MC", CACHE_BOOK,
            "迪普官网检索没有 Cache3000-MC 规格页。book118 DeepCache 手册预览打开后没有本型号硬件表。相近 Cache3000-GC-C 不能确认是本产品。没有并进。整条待核。"),
    pending("SEC-00519", DPTECH, "DAC-A", DAC_PDF_URL,
            "中文官网 DAC 彩页打开后盒式表 DAC-A 列是 500 路 4M 码流 IP 摄像机、固定接口 8 千兆光口+8 千兆电口+4 万兆光口。英文官网同型号列是 600-channel、40 Gigabit optical interfaces。两份官网同一栏对不上。没有用三方 ZOL 覆盖。没有并进 DAC-S。整条待核。"),
    series("SEC-00520", DPTECH, "DAC-Blade-AI", DAC_PDF_URL, DAC_BLADE_AI,
           "中文官网 DAC 彩页打开后板卡型表有 DAC-Blade-AI 列，只抄该列。通栏性能扩展、主机最大槽位数、最大接口数、硬件冗余、工作温度写明适用于该表型号。英文官网同型号 1600 路与中文一致。按系列级参数写入。没有并进 DAC-Blade-S。",
           "迪普科技官网", DAC_PDF),
    series("SEC-00521", DPTECH, "DAC-Blade-S", DAC_PDF_URL, DAC_BLADE_S,
           "中文官网 DAC 彩页打开后板卡型表有 DAC-Blade-S 列，只抄该列。通栏性能扩展、主机最大槽位数、最大接口数、硬件冗余、工作温度写明适用于该表型号。英文官网同型号 800 路与中文一致。按系列级参数写入。没有并进 DAC-Blade-AI。",
           "迪普科技官网", DAC_PDF),
    pending("SEC-00522", DPTECH, "DAC-S", DAC_PDF_URL,
            "中文官网 DAC 彩页打开后盒式表 DAC-S 列是 200 路 4M 码流 IP 摄像机。英文官网同型号列是 250-channel。两份官网同一栏对不上。没有用三方 ZOL 覆盖。没有并进 DAC-A。整条待核。"),
    pending("SEC-00523", DPTECH, "Guard3000-Blade-17A", GUARD_2021_URL,
            GUARD_NEAR + "没有并进 Guard3000-Blade-T、Guard3000-Blade-XA、Guard3000-Blade-A 或 Guard3000-Blade-S。"),
    pending("SEC-00526", DPTECH, "Guard3000-Blade-T", GUARD_2021_URL,
            GUARD_NEAR + "没有并进 Guard3000-Blade-17A、Guard3000-Blade-XA、Guard3000-Blade-A 或 Guard3000-Blade-S。"),
    pending("SEC-00527", DPTECH, "Guard3000-Blade-XA", GUARD_2021_URL,
            "官网 2021 彩页产品系列出现 Guard3000-Blade-XA，但没有该型号自己的硬件列，也没有写明适用于本型号的通栏硬件行。不能记成系列级参数。没有并进 Guard3000-Blade-17A 或 Guard3000-Blade-T。整条待核。"),
    series("SEC-00528", DPTECH, "Guard3000-GA", GUARD_EN_URL, GUARD_GA,
           "官网英文 Anti-DDoS 数据表 Table 2 打开后有 Guard3000-GA 列，只抄该列。Table 3 是整个 Anti-DDoS 系列功能，没有写明只适用于 Guard3000-GA，不抄进本条。ZOL 另有端口和吞吐量，官网已命中，不用三方补进同一条官网规格。44mm 只写在尺寸，没有改 rack_units。没有并进 Guard3000-GE 或 Guard3000-GE-X。",
           "迪普科技官网", GUARD_EN_PDF),
    series("SEC-00529", DPTECH, "Guard3000-GE", GUARD_EN_URL, GUARD_GE,
           "官网英文 Anti-DDoS 数据表 Table 2 打开后有 Guard3000-GE 列，只抄该列。Table 3 是整个 Anti-DDoS 系列功能，没有写明只适用于 Guard3000-GE，不抄进本条。44mm 只写在尺寸，没有改 rack_units。没有并进 Guard3000-GA 或 Guard3000-GE-X。",
           "迪普科技官网", GUARD_EN_PDF),
    third("SEC-00530", DPTECH, "Guard3000-GE-X", GE_X_URL, GE_X,
          "官网 2021 彩页写的是 Guard3000-GE-XI，没有 Guard3000-GE-X 硬件列。ZOL 参数页打开后正文是迪普科技Guard3000-GE-X，其它功能有端口、扩展槽位、电源、高度、温度、吞吐量和连接数。按三方写入。来源标三方、低置信。高度 2U 只写入机箱高度，没有改 rack_units。没有并进 Guard3000-GE。",
          "中关村在线"),
    third("SEC-00531", DPTECH, "Guard3000-TA-X", TA_X_URL, TA_X,
          "官网 2021 彩页写的是 Guard3000-TA-XI，没有 Guard3000-TA-X 硬件列。ZOL 参数页打开后正文是迪普科技Guard3000-TA-X，其它功能有端口、扩展槽位、电源、高度、温度、吞吐量和连接数。按三方写入。来源标三方、低置信。高度 1U 只写入机箱高度，没有改 rack_units。没有并进 Guard3000-TM-X。",
          "中关村在线"),
    third("SEC-00532", DPTECH, "Guard3000-TM-X", TM_X_URL, TM_X,
          "官网 2021 彩页写的是 Guard3000-TM-XI，没有 Guard3000-TM-X 硬件列。ZOL 参数页打开后正文是迪普科技Guard3000-TM-X，其它功能有端口、扩展槽位、电源、高度、温度、吞吐量和连接数。按三方写入。来源标三方、低置信。高度 2U 只写入机箱高度，没有改 rack_units。没有并进 Guard3000-TA-X。",
          "中关村在线"),
    series("SEC-00533", DPTECH, "Guard3000-TS", GUARD_EN_URL, GUARD_TS,
           "官网英文 Anti-DDoS 数据表 Table 2 打开后有 Guard3000-TS 列，只抄该列。接口原文是 4xGE Comboo，按原文保留。Table 3 是整个 Anti-DDoS 系列功能，没有写明只适用于 Guard3000-TS，不抄进本条。88mm 只写在尺寸，没有改 rack_units。没有并进 Guard3000-TS-A。",
           "迪普科技官网", GUARD_EN_PDF),
    pending("SEC-00534", DPTECH, "Guard3000-TS-A", GUARD_201709_URL,
            "官网 201709、201801 彩页产品系列有 Guard3000-TS，没有 Guard3000-TS-A。2021 彩页也没有本型号。相近 Guard3000-TS 不能确认是本产品。没有并进。整条待核。"),
    pending("SEC-00535", DPTECH, "IDS2000-GA-X", IDS_BOOK,
            "迪普官网 IPS2000 彩页打开后产品系列是 IPS2000 型号，没有 IDS2000-GA-X。book118 预览页打开后只有 IDS2000 安装手册封面，硬件表没有打开。检索摘要不能当结论。相近 IPS2000-GA-X 不能确认是本产品。整条待核。"),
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
    expected = {"完全匹配": 3, "写法偏差改名": 2, "系列级参数": 7, "三方": 4, "仍未找到": 17, "待核": 17}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != [
        "SEC-00484", "SEC-00485", "SEC-00486", "SEC-00487", "SEC-00490", "SEC-00491",
        "SEC-00514", "SEC-00515", "SEC-00520", "SEC-00521",
        "SEC-00528", "SEC-00529", "SEC-00530", "SEC-00531", "SEC-00532", "SEC-00533",
    ]:
        raise RuntimeError(writes)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b10_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47866:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47866, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in {**GUARD_SPECS, **SKIP_SPECS}.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError((spec_id, product.field_count, product.model))
    skip_a = one(db, "SEC-00524")
    skip_s = one(db, "SEC-00525")
    if skip_a.spec_product_id != 37196 or skip_s.spec_product_id != 37197:
        raise RuntimeError("skip specs")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47866).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47867
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-10",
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
        if row["disposition"] == "写法偏差改名":
            item.model = row["new_model"]
            item.alias = row["alias"] if not item.alias else f"{item.alias};{row['alias']}"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    expected_ids = list(range(47867, 47883))
    if new_ids != expected_ids:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47882, true)"))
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
    renamed_eq = one(db, "SEC-00485")
    renamed_q = one(db, "SEC-00486")
    if renamed_eq.alias != "V66 7.1EQ" or renamed_q.alias != "V66 7.1Q":
        raise RuntimeError(("alias", renamed_eq.alias, renamed_q.alias))
    skip_a = one(db, "SEC-00524")
    skip_s = one(db, "SEC-00525")
    if skip_a.spec_product_id != 37196 or skip_s.spec_product_id != 37197:
        raise RuntimeError("skip specs after")
    if float(skip_a.rack_units) != 1 or float(skip_s.rack_units) != 1:
        raise RuntimeError("skip rack")
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47882:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47882:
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
    if detail.cell(451, 2).value != "SEC-00483" or detail.cell(452, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47867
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
            _put(detail, 452 + offset, col, value)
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
    _put(summary, 107, 1, "第十批 50 条")
    _put(summary, 108, 1, "窗口 SEC-00484 到 SEC-00535，跳过已有规格的 SEC-00524 Guard3000-Blade-A 和 SEC-00525 Guard3000-Blade-S。")
    _put(summary, 109, 1, "完全匹配")
    _put(summary, 109, 2, counts["完全匹配"])
    _put(summary, 110, 1, "系列级参数")
    _put(summary, 110, 2, counts["系列级参数"])
    _put(summary, 111, 1, "三方")
    _put(summary, 111, 2, counts["三方"])
    _put(summary, 112, 1, "仍未找到")
    _put(summary, 112, 2, counts["仍未找到"])
    _put(summary, 113, 1, "待核")
    _put(summary, 113, 2, counts["待核"])
    _put(summary, 114, 1, "并入别名")
    _put(summary, 114, 2, counts["并入别名"])
    _put(summary, 115, 1, "改名")
    _put(summary, 115, 2, counts["写法偏差改名"])
    _put(summary, 116, 1, "新规格号")
    _put(summary, 116, 2, "47867-47882")
    _put(summary, 117, 1, "明细结束行")
    _put(summary, 117, 2, 501)
    if detail.cell(501, 2).value != "SEC-00535" or detail.cell(502, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00535":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if new_spec_ids != list(range(47867, 47883)):
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 501, counts, "pending_end", pending_row - 1)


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

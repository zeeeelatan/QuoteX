"""安全库第二十六批 50 条补采。窗口 SEC-01302 到 SEC-01351。"""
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
WANTED = [f"SEC-{n:05d}" for n in range(1302, 1352)]
WRITE_IDS = ["SEC-01306", "SEC-01318", "SEC-01330", "SEC-01347"]
NEW_SPEC_IDS = [47987, 47988, 47989, 47990]
KEEP_PDFS = [
    "Zyxel_qsg_security_2020.pdf",
    "Huawei_FireHunter6000_sandbox_20251013.pdf",
    "Huawei_NIP_quick_hw_260550.pdf",
    "Huawei_UMA1000_brochure.pdf",
    "Huawei_VSCAN_brochure.pdf",
    "Array_AG_cn_brochure.pdf",
    "Huawei_SVN5600_5800_hw_spec_cn.pdf",
    "Huawei_SVN5600_5800_hw_spec_en.pdf",
    "Colasoft_UPM_Userguide.pdf",
]
GF6000 = {
    "SEC-00954": 47970,
    "SEC-00959": 47971,
    "SEC-00960": 47972,
    "SEC-00968": 47973,
    "SEC-00969": 47974,
    "SEC-00973": 47975,
    "SEC-00981": 47976,
}
INSPUR = "浪潮/Inspur"
LEICHI = "雷池/LeiChi"
LIXIN = "立鑫/LiXin"
LHSX = "利华视讯/LHSX"
TIPTOP = "利谱/TIPTOP"
INSPUR_TQ = "https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html"
INSPUR_DOCS = "https://www.inspur.com/lcjtww/2619827/fwyzc/cppzwd/aqcp76/zcpdfwjscxz93/index.html"
INSPUR_EN = "https://en.inspur.com/"
INSPUR_CATALOG = "https://en.inspur.com/eportal/fileDir/lcjtww/resource/cms/article/2448179/2448543/2019032710162840541.pdf"
IEI_D = "https://www.ieisystem.com/product/networking/20257.html"
IEI_E = "https://www.ieisystem.com/product/networking/20262.html"
WANJIA = "http://www.wanjia-sd.net/index.php?a=show&c=index&catid=16&id=84&m=content"
LIXIN_LIST = "https://www.cdlixin.com/cms/list/index/id/5.html"
LIXIN_2003C = "https://www.cdlixin.com/cms/archives/index/id/5/cid/5.html"
LIXIN_1000T = "https://www.cdlixin.com/cms/archives/index/id/9/cid/5.html"
LIXIN_1201_DESK = "https://www.cdlixin.com/cms/archives/index/id/6/cid/5.html"
LIXIN_1201_RACK = "https://www.cdlixin.com/cms/archives/index/id/7/cid/5.html"
LIXIN_1201_TABLE = "https://www.cdlixin.com/cms/archives/index/id/8/cid/5.html"
DGSF_05C = "https://www.dgsf-machinery.com/thick-thread-sewing-machine/62262488.html"
CHAITIN = "https://www.chaitin.cn/zh/safeline"
CHAITIN_SUPPORT = "https://support.chaitin.cn/docs/line-67834be5/20/main/03-0b3d39b336"
JIFENG = "http://www.sqjfkj.com/nw/main/prolist.aspx?category_id=1034&is_sys=0&max_price=0&min_price=0&orderby=&page=75"
COLIPU = "https://www.colipu.com/category3-digitalcommunications-networking-firewall-firewall-11318585.html"
SSC_AFZHAN = "https://www.afzhan.com/st182745/product_12464088.html"
SSC_SX = "http://www.sxinspur.com/classification1803.html"
TIPTOP_HOME = "https://tiptop.com.cn/"
TIPTOP_GAP = "https://www.tiptop.com.cn/prosolutions.php?id=49"
HAVST = "http://www.havst.com.cn/wireless/core4287/459.html"
RISHENG = "http://www.rishengshop.cn/pro_info600.html"
LHSX_LIVE = "http://www.livevideobj.com/"
LHSX_ARCHIVE = "https://web.archive.org/web/20150801191658/http://livevideobj.com/"
LHSX_CHINALHSX = "https://web.archive.org/web/20141217012828/http://chinalhsx.com/"
D600_PORTS = "6个1G以太网端口\n4个1G SFP端口"
E_PORTS = "2个1G以太网端口"
D600_FIELDS = [
    ("硬件规格", "固定端口", D600_PORTS),
    ("硬件规格", "扩展插槽", "6"),
    ("硬件规格", "尺寸（高x宽x深）", "8.8 x 43.5 x 50 cm"),
    ("硬件规格", "重量", "13 kg"),
]
E800_FIELDS = [
    ("硬件规格", "固定端口", E_PORTS),
    ("硬件规格", "扩展插槽", "8"),
    ("硬件规格", "尺寸（高x宽x深）", "8.8 x 44 x 60 cm"),
    ("硬件规格", "重量", "25 kg"),
]
E850_FIELDS = [
    ("硬件规格", "固定端口", E_PORTS),
    ("硬件规格", "扩展插槽", "8"),
    ("硬件规格", "尺寸（高x宽x深）", "8.8 x 44 x 60 cm"),
    ("硬件规格", "重量", "25 kg"),
]
LX2003C_FIELDS = [
    ("主要参数", "GA扰频带宽", "1MHz ～1.8GHz (无陷波点)"),
    ("主要参数", "靶向干扰频域", "12个（148.5 MHz、297 MHz、445.5 MHz、594 MHz、742.5 MHz、891 MHz、1039.5 MHz、1188 MHz、1336.5 MHz、1485 MHz、1633.5 MHz、1782MHz）\n宽带≥1MHz"),
    ("主要参数", "靶向干扰强度", "无外部信号接入时频谱仪底噪>20dB、"),
    ("主要参数", "工作方式", "连续与靶向"),
    ("主要参数", "工作电压", "AC 220V±20%, 50Hz±1Hz"),
    ("主要参数", "设备尺寸", "245mm*165mm*65mm"),
    ("主要参数", "重量", "约0.8Kg"),
    ("环境要求", "工作温度", "0℃～+40℃"),
    ("环境要求", "相对湿度", "30%～90%"),
    ("环境要求", "大气压力", "80KPa～106Kpa"),
]
D600_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表型号格写出 TQ-2000-D600。这一栏写出：固定端口 6个1G以太网端口 4个1G SFP端口；扩展插槽 6；"
    "尺寸（高x宽x深） 8.8 x 43.5 x 50 cm；重量 13 kg。"
    "页面没有单独写出库内整串 2000-D600。少了 TQ- 前缀，属于写法偏差。系列表出现该型号即命中。"
    "按官网这一栏补规格。型号改成 TQ-2000-D600，原型号 2000-D600 追加到别名。处理方式记写法偏差改名。"
    "扩展板卡类型单元格从 B280 行 rowspan 跨过来，D600 自己这一行没有单独写出扩展板卡，没有抄进这条。"
    "没有抄 C300、B280、E800、E850 或其他兄弟行。官网这一栏没有写 1U、电源，没有用三方页补进这条官网规格。"
    "浪潮信息 D 系列页 https://www.ieisystem.com/product/networking/20257.html 写出 TQ-2000-D660，没有写出 D600，没有同一栏可对。"
    "经销商万佳页写出 TQ-2000-D600，口数、插槽、尺寸和重量与官网这一栏对得上；三方页不能改已经命中的官方列，也没有按三方页改名。"
    "没有并进 2000-E800。没有复用库里未挂到设备行的旧规格 23916，也没有改它。"
)
E800_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表型号格写出 TQ-2000-E800。这一栏写出：固定端口 2个1G以太网端口；扩展插槽 8；"
    "尺寸（高x宽x深） 8.8 x 44 x 60 cm；重量 25 kg。"
    "页面没有单独写出库内整串 2000-E800。少了 TQ- 前缀，属于写法偏差。系列表出现该型号即命中。"
    "按官网这一栏补规格。型号改成 TQ-2000-E800，原型号 2000-E800 追加到别名。处理方式记写法偏差改名。"
    "扩展板卡类型单元格从 B280 行 rowspan 跨过来，E800 自己这一行没有单独写出扩展板卡，没有抄进这条。"
    "没有抄 D600、E850、C300、B280 或其他兄弟行。官网这一栏没有写 1U、电源，没有用三方页补进这条官网规格。"
    "浪潮信息 E 系列页 https://www.ieisystem.com/product/networking/20262.html 写出 TQ-2000-E810、E820、E860，没有写出 E800，没有同一栏可对。"
    "经销商万佳页写出 TQ-2000-E800，口数、插槽、尺寸和重量与官网这一栏对得上；三方页不能改已经命中的官方列，也没有按三方页改名。"
    "没有并进 2000-D600 或 2000-E850。没有复用库里未挂到设备行的旧规格 23928，也没有改它。"
)
E850_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表型号格写出 TQ-2000-E850。这一栏写出：固定端口 2个1G以太网端口；扩展插槽 8；"
    "尺寸（高x宽x深） 8.8 x 44 x 60 cm；重量 25 kg。"
    "页面没有单独写出库内整串 2000-E850。少了 TQ- 前缀，属于写法偏差。系列表出现该型号即命中。"
    "按官网这一栏补规格。型号改成 TQ-2000-E850，原型号 2000-E850 追加到别名。处理方式记写法偏差改名。"
    "扩展板卡类型单元格从 B280 行 rowspan 跨过来，E850 自己这一行没有单独写出扩展板卡，没有抄进这条。"
    "没有抄 D600、E800、C300、B280 或其他兄弟行。官网这一栏没有写 1U、电源，没有用三方页补进这条官网规格。"
    "浪潮信息 E 系列页 https://www.ieisystem.com/product/networking/20262.html 写出 TQ-2000-E810、E820、E860，没有写出 E850，没有同一栏可对。"
    "经销商万佳页写出 TQ-2000-E850，口数、插槽、尺寸和重量与官网这一栏对得上；三方页不能改已经命中的官方列，也没有按三方页改名。"
    "没有并进 2000-E800。没有复用库里未挂到设备行的旧规格 23940，也没有改它。"
)
LX2003C_BASIS = (
    "打开立鑫官网产品页 https://www.cdlixin.com/cms/archives/index/id/5/cid/5.html 。"
    "标题和正文写出 LX-2003C数字电子信息保护器，与库内型号完全一致。"
    "主要参数表写出：GA扰频带宽 1MHz ～1.8GHz (无陷波点)；靶向干扰频域 12个（148.5 MHz、297 MHz、445.5 MHz、594 MHz、742.5 MHz、891 MHz、1039.5 MHz、1188 MHz、1336.5 MHz、1485 MHz、1633.5 MHz、1782MHz） 宽带≥1MHz；"
    "靶向干扰强度 无外部信号接入时频谱仪底噪>20dB、；工作方式 连续与靶向；工作电压 AC 220V±20%, 50Hz±1Hz；设备尺寸 245mm*165mm*65mm；重量 约0.8Kg。"
    "环境要求表写出：工作温度 0℃～+40℃；相对湿度 30%～90%；大气压力 80KPa～106Kpa。"
    "字段名保留原文。处理方式记完全匹配。没有改名。"
    "没有并进 LX-05C、LX-1000T8 或 LX-1201PLC。没有复用库里未挂到设备行的旧规格 26517，也没有改它。"
)
SSC_BASIS = (
    "打开浪潮英文官网产品手册 https://en.inspur.com/eportal/fileDir/lcjtww/resource/cms/article/2448179/2448543/2019032710162840541.pdf 。"
    "运维安全管控系统参数表写出 SSC 1900、SSC 2900、SSC 3900，没有写出 SSC-2800。"
    "英文官网首页没有写出 SSC-2800。经销商智慧城市网页写出 SSC 1900、SSC 2900、SSC 3900，没有写出 SSC-2800。"
    "山西浪潮云数据页只有系列名浪潮SSC，技术规格栏是空的，没有写出 SSC-2800。"
    "有相近 SSC 系列页但不能确认是同一个产品，记待核。没有把 SSC 1900、2900、3900 的参数抄到 SSC-2800。没有套用 TQ-2000 系列表。"
)
SL_BASIS = (
    "打开长亭官网雷池页 https://www.chaitin.cn/zh/safeline 和支持文档 https://support.chaitin.cn/docs/line-67834be5/20/main/03-0b3d39b336 。"
    "页面没有写出 SL-H20-3000-G02，也没有写出 SL-H20-3000。"
    "经销商继丰页写出 长亭雷池 SL H20 3000，科力普页写出 SL-H20-HG-3000，都没有写出库内整串 SL-H20-3000-G02。"
    "论坛和问答帖不写入。有相近页但不能确认是同一个产品，记待核。没有把 SL H20 3000 或 SL-H20-HG-3000 的参数抄过来。没有套用 TQ-2000 系列表。"
)
LX05C_BASIS = (
    "打开立鑫官网产品列表 https://www.cdlixin.com/cms/list/index/id/5.html 。列表没有写出 LX-05C。"
    "打开 https://www.dgsf-machinery.com/thick-thread-sewing-machine/62262488.html 。该页写出 LX-05C，品牌 DGSF，产品是 Shoe Pattern Stitching Machine，不能确认是立鑫安全产品。"
    "有相近页但不能确认是同一个产品，记待核。没有按三方缝纫机页写入规格，也没有改名。没有并进 LX-1000T8、LX-1201PLC 或 LX-2003C。"
)
LX1000T8_BASIS = (
    "打开立鑫官网 https://www.cdlixin.com/cms/archives/index/id/9/cid/5.html 。页面写出 LX-1000T，没有写出 LX-1000T8。"
    "产品特点写出可提供4口、8口、12口、16口、24口供用户选择，口数是可变范围。"
    "有相近页但不能确认 LX-1000T8 和 LX-1000T 是同一个产品，记待核。没有把 LX-1000T 这一栏抄到 LX-1000T8，也没有改名。"
    "没有并进 LX-05C、LX-1201PLC 或 LX-2003C。没有复用库里未挂到设备行的旧规格 26515，也没有改它。"
)
LX1201PLC_BASIS = (
    "打开立鑫官网 LX-1201 台式、机架式、桌面式三页：https://www.cdlixin.com/cms/archives/index/id/6/cid/5.html 、"
    "https://www.cdlixin.com/cms/archives/index/id/7/cid/5.html 、https://www.cdlixin.com/cms/archives/index/id/8/cid/5.html 。"
    "三页分别写出 LX-1201电源盾（台式）、LX-1201电源盾（机架式）、LX-1201电源盾（桌面式），没有写出 LX-1201PLC。"
    "有相近页但不能确认是同一个产品，记待核。没有把 LX-1201 任一形态的参数抄到 LX-1201PLC，也没有改名。"
    "没有并进 LX-05C、LX-1000T8 或 LX-2003C。"
)
LHSX_BASIS = (
    "浏览器打开 http://www.livevideobj.com/ 和 https://www.livevideobj.com/ ，页面打不开。"
    "打开存档 https://web.archive.org/web/20150801191658/http://livevideobj.com/ ，正文只有利华视讯公司字样，没有写出 {model}。"
    "http://www.chinalhsx.com/ 现网页打不开。打开存档 https://web.archive.org/web/20141217012828/http://chinalhsx.com/ ，"
    "正文是深圳市里航视讯设备有限公司，推荐产品写出 LH-BW815、LH-901 等，没有写出 {model}，也不能当成利华视讯官网。"
    "检索没有找到写出 {model} 整串的经销商、卖场或百科页。没有相近的利华视讯产品页。记仍未找到。"
)
TIPTOP_BASIS = (
    "打开利谱官网首页 https://tiptop.com.cn/ 和通用型网闸页 https://www.tiptop.com.cn/prosolutions.php?id=49 。"
    "页面没有写出 ZPTP209GL13,BT，也没有写出 ZPTP209GL13、ZPTP209GL13 BT 或 ZPTP209GL13.BT。"
    "华维数通页 http://www.havst.com.cn/wireless/core4287/459.html 写出 ZPTP209GL26F4,FT-E 等相近编码，没有写出 ZPTP209GL13,BT。"
    "日盛商城页写出 TP209/V2.0（千兆高端型号），没有写出库内整串。采购公告和采购页不能当三方规格写入。"
    "带逗号的型号换写法再查后仍没有对上该整串。有相近页但不能确认是同一个产品，记待核。"
    "没有把相近 ZPTP209 或 TP209 的参数抄过来，也没有把逗号拆成两条。没有套用 TQ-2000 系列表。"
)


def pending(standard_id, brand, model, basis, url):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def missing(standard_id, brand, model, basis, url):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "仍未找到", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def renamed(standard_id, model, new_model, fields, basis):
    return {
        "standard_id": standard_id, "brand": INSPUR, "model": model,
        "disposition": "写法偏差改名", "new_model": new_model, "alias": model,
        "url": INSPUR_TQ, "pdf": None, "fields": fields, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": "浪潮官网",
    }


def matched(standard_id, brand, model, fields, basis, url, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "完全匹配", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": fields, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


def suffix_basis(model: str, nearby: str, not_merge: str) -> str:
    return (
        f"打开后的浪潮官网系列页、资料页、安装手册、配置手册和命令行手册没有写出 {model}。"
        f"相近页只写出 {nearby}，没有该后缀整串。经销商万佳页写出基型号或相近型号，没有写出 {model}。"
        f"英文官网首页没有写出该后缀整串。没有把 {nearby} 这一栏抄到该型号。"
        f"没有因为基型号已经能对上就改名或抄规格。没有并进 {not_merge}。"
    )


ROWS = [
    pending("SEC-01302", INSPUR, "2000-C300-X1BJ", suffix_basis("2000-C300-X1BJ", "TQ-2000-C300", "2000-C300 或 2000-D600"), INSPUR_TQ),
    pending("SEC-01303", INSPUR, "2000-C300-X1BZ", suffix_basis("2000-C300-X1BZ", "TQ-2000-C300", "2000-C300 或 2000-D600"), INSPUR_TQ),
    pending("SEC-01304", INSPUR, "2000-C300-X1JP", suffix_basis("2000-C300-X1JP", "TQ-2000-C300", "2000-C300 或 2000-D600"), INSPUR_TQ),
    pending("SEC-01305", INSPUR, "2000-C300-X1ZS", suffix_basis("2000-C300-X1ZS", "TQ-2000-C300", "2000-C300 或 2000-D600"), INSPUR_TQ),
    renamed("SEC-01306", "2000-D600", "TQ-2000-D600", D600_FIELDS, D600_BASIS),
    pending("SEC-01307", INSPUR, "2000-D600-S3BJ", suffix_basis("2000-D600-S3BJ", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01308", INSPUR, "2000-D600-S3JP", suffix_basis("2000-D600-S3JP", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01309", INSPUR, "2000-D600-S3ZS", suffix_basis("2000-D600-S3ZS", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01310", INSPUR, "2000-D600-S5BJ", suffix_basis("2000-D600-S5BJ", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01311", INSPUR, "2000-D600-S5BZ", suffix_basis("2000-D600-S5BZ", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01312", INSPUR, "2000-D600-S5JP", suffix_basis("2000-D600-S5JP", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01313", INSPUR, "2000-D600-S5ZS", suffix_basis("2000-D600-S5ZS", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01314", INSPUR, "2000-D600-X1BJ", suffix_basis("2000-D600-X1BJ", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01315", INSPUR, "2000-D600-X1BZ", suffix_basis("2000-D600-X1BZ", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01316", INSPUR, "2000-D600-X1JP", suffix_basis("2000-D600-X1JP", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    pending("SEC-01317", INSPUR, "2000-D600-X1ZS", suffix_basis("2000-D600-X1ZS", "TQ-2000-D600", "其他 D600 后缀或 2000-D600"), INSPUR_TQ),
    renamed("SEC-01318", "2000-E800", "TQ-2000-E800", E800_FIELDS, E800_BASIS),
    pending("SEC-01319", INSPUR, "2000-E800-S3BJ", suffix_basis("2000-E800-S3BJ", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01320", INSPUR, "2000-E800-S3JP", suffix_basis("2000-E800-S3JP", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01321", INSPUR, "2000-E800-S3ZS", suffix_basis("2000-E800-S3ZS", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01322", INSPUR, "2000-E800-S5BJ", suffix_basis("2000-E800-S5BJ", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01323", INSPUR, "2000-E800-S5BZ", suffix_basis("2000-E800-S5BZ", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01324", INSPUR, "2000-E800-S5JP", suffix_basis("2000-E800-S5JP", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01325", INSPUR, "2000-E800-S5ZS", suffix_basis("2000-E800-S5ZS", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01326", INSPUR, "2000-E800-X1BJ", suffix_basis("2000-E800-X1BJ", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01327", INSPUR, "2000-E800-X1BZ", suffix_basis("2000-E800-X1BZ", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01328", INSPUR, "2000-E800-X1JP", suffix_basis("2000-E800-X1JP", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    pending("SEC-01329", INSPUR, "2000-E800-X1ZS", suffix_basis("2000-E800-X1ZS", "TQ-2000-E800", "2000-E800 或 2000-E850"), INSPUR_TQ),
    renamed("SEC-01330", "2000-E850", "TQ-2000-E850", E850_FIELDS, E850_BASIS),
    pending("SEC-01331", INSPUR, "2000-E850-S3BJ", suffix_basis("2000-E850-S3BJ", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01332", INSPUR, "2000-E850-S3JP", suffix_basis("2000-E850-S3JP", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01333", INSPUR, "2000-E850-S3ZS", suffix_basis("2000-E850-S3ZS", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01334", INSPUR, "2000-E850-S5BJ", suffix_basis("2000-E850-S5BJ", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01335", INSPUR, "2000-E850-S5BZ", suffix_basis("2000-E850-S5BZ", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01336", INSPUR, "2000-E850-S5JP", suffix_basis("2000-E850-S5JP", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01337", INSPUR, "2000-E850-S5ZS", suffix_basis("2000-E850-S5ZS", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01338", INSPUR, "2000-E850-X1BJ", suffix_basis("2000-E850-X1BJ", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01339", INSPUR, "2000-E850-X1BZ", suffix_basis("2000-E850-X1BZ", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01340", INSPUR, "2000-E850-X1JP", suffix_basis("2000-E850-X1JP", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01341", INSPUR, "2000-E850-X1ZS", suffix_basis("2000-E850-X1ZS", "TQ-2000-E850", "2000-E850 或 2000-E800"), INSPUR_TQ),
    pending("SEC-01342", INSPUR, "SSC-2800", SSC_BASIS, INSPUR_CATALOG),
    pending("SEC-01343", LEICHI, "SL-H20-3000-G02", SL_BASIS, CHAITIN),
    pending("SEC-01344", LIXIN, "LX-05C", LX05C_BASIS, LIXIN_LIST),
    pending("SEC-01345", LIXIN, "LX-1000T8", LX1000T8_BASIS, LIXIN_1000T),
    pending("SEC-01346", LIXIN, "LX-1201PLC", LX1201PLC_BASIS, LIXIN_1201_DESK),
    matched("SEC-01347", LIXIN, "LX-2003C", LX2003C_FIELDS, LX2003C_BASIS, LIXIN_2003C, "立鑫官网"),
    missing("SEC-01348", LHSX, "LH-GB1835H", LHSX_BASIS.format(model="LH-GB1835H"), LHSX_LIVE),
    missing("SEC-01349", LHSX, "LH-GH0835H", LHSX_BASIS.format(model="LH-GH0835H"), LHSX_LIVE),
    missing("SEC-01350", LHSX, "LH-GH0865H", LHSX_BASIS.format(model="LH-GH0865H"), LHSX_LIVE),
    pending("SEC-01351", TIPTOP, "ZPTP209GL13,BT", TIPTOP_BASIS, TIPTOP_HOME),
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
    if counts != {"待核": 43, "写法偏差改名": 3, "完全匹配": 1, "仍未找到": 3}:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "2000-C300-X1BJ" or ROWS[-1]["model"] != "ZPTP209GL13,BT":
        raise RuntimeError("models")
    d600 = next(row for row in ROWS if row["standard_id"] == "SEC-01306")
    e800 = next(row for row in ROWS if row["standard_id"] == "SEC-01318")
    e850 = next(row for row in ROWS if row["standard_id"] == "SEC-01330")
    lx = next(row for row in ROWS if row["standard_id"] == "SEC-01347")
    if d600["new_model"] != "TQ-2000-D600" or e800["new_model"] != "TQ-2000-E800" or e850["new_model"] != "TQ-2000-E850":
        raise RuntimeError("rename")
    if d600["fields"] == e800["fields"] or e800["fields"] != e850["fields"]:
        raise RuntimeError("copied sibling column")
    if any(name == "扩展板卡类型" for _, name, _ in d600["fields"] + e800["fields"] + e850["fields"]):
        raise RuntimeError("copied rowspan cards")
    if lx["new_model"] != "LX-2003C" or lx["disposition"] != "完全匹配" or len(lx["fields"]) != 10:
        raise RuntimeError("LX-2003C")
    s3 = next(row for row in ROWS if row["standard_id"] == "SEC-01307")
    if s3["fields"] or s3["new_model"] != "2000-D600-S3BJ":
        raise RuntimeError("suffix wrote or renamed")
    comma = next(row for row in ROWS if row["standard_id"] == "SEC-01351")
    if comma["model"] != "ZPTP209GL13,BT" or comma["fields"]:
        raise RuntimeError("comma model split or wrote")
    for row in ROWS:
        if row["disposition"] in {"待核", "仍未找到"} and (row["new_model"] != row["model"] or row["alias"] or row["fields"]):
            raise RuntimeError(("pending changed", row["standard_id"]))


def check_pdfs() -> None:
    main_dir = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
    for name in KEEP_PDFS:
        path = main_dir / name
        if not path.is_file() or path.read_bytes()[:5] != b"%PDF-":
            raise RuntimeError(("keep pdf", name))


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b26_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    check_pdfs()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47986:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47986, True):
        raise RuntimeError("sequence")
    for missing_id in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing_id).first() is not None:
            raise RuntimeError(missing_id)
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47985).one().model != "TQ-2000-B280":
        raise RuntimeError("47985")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47985).one().field_count != 5:
        raise RuntimeError("47985 fields")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47986).one().model != "TQ-2000-C300":
        raise RuntimeError("47986")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47986).one().field_count != 4:
        raise RuntimeError("47986 fields")
    for spec_id, model in (
        (23868, "2000-B260"), (23869, "2000-B260-R"), (23892, "2000-B280"), (23904, "2000-C300"),
        (23916, "2000-D600"), (23928, "2000-E800"), (23940, "2000-E850"),
        (26515, "LX-1000T8"), (26517, "LX-2003C"),
    ):
        old = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if old.model != model:
            raise RuntimeError(("old spec", spec_id, old.model))
        if db.query(SecurityDevice).filter(SecurityDevice.spec_product_id == spec_id).first() is not None:
            raise RuntimeError(("old spec attached", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for standard_id, spec_id in GF6000.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError((standard_id, spec_id))
    if one(db, "SEC-01282").model != "TQ-2000-B280" or one(db, "SEC-01282").spec_product_id != 47985:
        raise RuntimeError("B280")
    if one(db, "SEC-01294").model != "TQ-2000-C300" or one(db, "SEC-01294").spec_product_id != 47986:
        raise RuntimeError("C300")
    if one(db, "SEC-01258").model != "2000-B260" or one(db, "SEC-01258").spec_product_id:
        raise RuntimeError("B260")
    if one(db, "SEC-01259").model != "2000-B260-R" or one(db, "SEC-01259").spec_product_id:
        raise RuntimeError("B260-R")
    if db.query(SecurityDevice).filter(SecurityDevice.model.in_(
        ["TQ-2000-D600", "TQ-2000-E800", "TQ-2000-E850"]
    )).first() is not None:
        raise RuntimeError("target model occupied")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47986).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01301")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47987
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-26",
            source="官网",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-23",
            channel_type="官网",
            channel_note=None,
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
        item.model = row["new_model"]
        if row["alias"]:
            item.alias = row["alias"] if not item.alias else f"{item.alias};{row['alias']}"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47990, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["new_model"]:
            raise RuntimeError(("model", row["standard_id"], item.model, row["new_model"]))
        if item.manufacturer != row["brand"]:
            raise RuntimeError(("brand", row["standard_id"]))
        if row["fields"]:
            if item.spec_product_id is None or item.spec_match_method != row["disposition"]:
                raise RuntimeError(("missing spec", row["standard_id"]))
            if row["alias"] and item.alias != row["alias"]:
                raise RuntimeError(("alias", row["standard_id"], item.alias))
            if not row["alias"] and item.alias:
                raise RuntimeError(("unexpected alias", row["standard_id"], item.alias))
        elif item.spec_product_id or item.alias:
            raise RuntimeError(("unexpected spec", row["standard_id"], item.spec_product_id, item.alias))
    if one(db, "SEC-01306").spec_product_id == one(db, "SEC-01318").spec_product_id:
        raise RuntimeError("shared D600 E800 spec")
    if one(db, "SEC-01318").spec_product_id == one(db, "SEC-01330").spec_product_id:
        raise RuntimeError("shared E800 E850 spec")
    if one(db, "SEC-01307").model != "2000-D600-S3BJ" or one(db, "SEC-01351").model != "ZPTP209GL13,BT":
        raise RuntimeError("suffix or comma renamed")
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01301")).all()
    }
    if after_prior != before_prior:
        raise RuntimeError("prior batches changed")
    for missing_id in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing_id).first() is not None:
            raise RuntimeError(("filled", missing_id))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47990:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47990:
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
    if detail.cell(1251, 2).value != "SEC-01301" or detail.cell(1252, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(283, 2).value != 1251:
        raise RuntimeError("summary start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}

    def next_row(ws):
        row = ws.max_row
        while row > 1 and not ws.cell(row, 2).value:
            row -= 1
        return row + 1

    pending_row = next_row(pending_ws)
    param_row = next_row(params)
    third_row = next_row(third_ws)
    new_spec_ids = []
    next_id = 47987
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        if written:
            summary_text = "；".join(f"{name} {value.replace(chr(10), ' ')}" for _, name, value in row["fields"][:4])
            new_spec_ids.append(next_id)
            next_id += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            row["confidence"], row["source_type"], row["source_name"],
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 1252 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 286, 1, "第二十六批 50 条")
    _put(summary, 287, 1, "窗口 SEC-01302 到 SEC-01351。")
    _put(summary, 288, 1, "完全匹配")
    _put(summary, 288, 2, counts["完全匹配"])
    _put(summary, 289, 1, "系列级参数")
    _put(summary, 289, 2, counts["系列级参数"])
    _put(summary, 290, 1, "三方")
    _put(summary, 290, 2, counts["三方"])
    _put(summary, 291, 1, "仍未找到")
    _put(summary, 291, 2, counts["仍未找到"])
    _put(summary, 292, 1, "待核")
    _put(summary, 292, 2, counts["待核"])
    _put(summary, 293, 1, "并入别名")
    _put(summary, 293, 2, counts["并入别名"])
    _put(summary, 294, 1, "改名")
    _put(summary, 294, 2, counts["写法偏差改名"])
    _put(summary, 295, 1, "新规格号")
    _put(summary, 295, 2, "47987、47988、47989、47990")
    _put(summary, 296, 1, "明细结束行")
    _put(summary, 296, 2, 1301)
    if detail.cell(1301, 2).value != "SEC-01351" or detail.cell(1302, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-01351":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-01144":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    if counts != {"完全匹配": 1, "系列级参数": 0, "三方": 0, "仍未找到": 3, "待核": 43, "并入别名": 0, "写法偏差改名": 3}:
        raise RuntimeError(counts)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1301, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", param_row - 1)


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

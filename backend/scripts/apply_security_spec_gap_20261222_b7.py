"""安全库第七批 50 条补采。窗口 SEC-00334 到 SEC-00383。"""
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
}

USM_URL = "https://www.dbappsecurity.com.cn/product/cloud2064.html"
USM_PDF_URL = "https://www.dbappsecurity.com.cn/uploadfile/2020/02/16/20200216173133d8ci7a.pdf"
HAVST_USM_URL = "http://www.havst.com.cn/wireless/core42/458.html"
WSM_URL = "https://www.dbappsecurity.com.cn/product/cloud120.html"
DBSEC_URL = "https://www.dbsec.cn/pro/das.html"
ITBUY_DBA_URL = "http://www.itbuy365.com/?product-3226.html="
XWBOO_DBA_URL = "https://www.xwboo.com/gongying/158296-16685567.html"
ANMIT_URL = "https://www.anmit.com/products.html"
RISHENG_D3_URL = "http://www.rishengshop.cn/pro_info598.html"
HANKE_D9_URL = "http://www.hankemaoyi.com/?product-10830.html"
HANKE_H7_URL = "http://www.hankemaoyi.com/?product-10863.html"
SECRSS_URL = "https://www.secrss.com/articles/11162"
SINOGRID_URL = "https://web.archive.org/web/2020/https://www.sinogrid.com/sino/yasutoshi.html"
SECUSOFT_URL = "http://www.secusoft.com.cn/projects.aspx"
WX_1800_URL = "https://web.archive.org/web/20181217152311/https://mp.weixin.qq.com/s/Z7JaTtb8z6cKwNW2zyWZTQ"
WX_2000_URL = "https://web.archive.org/web/20181217103844/https://mp.weixin.qq.com/s/J-NvJe7EK5TbCiZ2Mr8kPQ"
WX_7000_URL = "https://mp.weixin.qq.com/s/yljyZa6HRlt5T9kCz8ZDgQ"
RTM_SFL_URL = "https://www.rtmworld.cn/news/office/view_id/1144"
AISEC_WAF_URL = "https://www.aisec.com/cn/products_waf.php"
AISEC_SCAN_URL = "https://www.aisec.com/cn/products_scan.php"
AISEC_NIDS_URL = "https://www.aisec.com/cn/products_nids.php"
AISEC_WEBIDS_URL = "https://www.aisec.com/cn/products_webids.php"
RJ_URL = "http://www.rj-itop.com/ar/20161021000026.htm"


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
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


def rename(standard_id, brand, model, new_model, url, field_rows, basis, source_name):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "写法偏差改名", "new_model": new_model, "alias": model,
        "url": url, "pdf": None, "fields": field_rows, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": source_name,
    }


AH = "安恒信息/DAS-SECURITY"
DBSEC = "安华金和/DBSEC"
AMHY = "安盟华御/AMHY"
SU = "安盟信息/Security Union"
ANMING = "安敏/AnMing"
SECUSOFT = "安普锐/secusoft"
AISEC = "安赛/AISEC"
ATRJ = "安拓榕基/ATRJ"

D3_FIELDS = [
    ("商品参数", "设备型号", "SU-FGAP3000-SAE-D3"),
    ("商品参数", "机箱高度", "2U"),
    ("商品参数", "设备接口", "内外网各6个千兆电口，共12个千兆电口。"),
    ("商品参数", "百兆电口", "无"),
    ("商品参数", "千兆电口", "12个"),
    ("商品参数", "千兆光口", "无"),
    ("商品参数", "万兆光口", "无"),
    ("商品参数", "扩展插槽", "无"),
    ("商品参数", "可扩展网口模块", "无"),
    ("商品参数", "USB接口", "4个USB接口"),
    ("商品参数", "冗余电源", "否"),
    ("商品参数", "并发连接数", "2万"),
    ("商品参数", "延时", "无"),
    ("商品参数", "功能参数", "无"),
    ("商品参数", "安全隔离要求", "\"安盟华御单向光闸主要应用于非涉密网络向涉密网络单向数据上传，在保证涉密网络无任何数据外传的同时，实现定时非涉密网络数据同步至涉密网络。 基于SFP光模块中发光器和收光器分离的技术特点，安盟华御单向光闸的两个主机之间只是通过外网主机光模块的一个发光器与内网主机光模块的一个收光器连接，从而从物理原理上实现了数据的绝对单向传输。 基于单向传输部件，结合传统安全隔离网闸的“摆渡+代理”技术，安盟华御单向光闸在保证单向数据传输的同 时，实现数据的实时、准确、可控传输。\""),
    ("商品参数", "文件交换", "支持文件单、双向交换功能，支持SMB、NFS、FTP、HTTP等多种通信协议。"),
    ("商品参数", "数据库同步", "支持数据库的代理访问和同步。"),
    ("商品参数", "数据库传输", "支持"),
    ("商品参数", "FTP访问", "支持"),
    ("商品参数", "邮件传输", "支持"),
    ("商品参数", "安全浏览", "支持"),
    ("商品参数", "定制访问", "支持"),
    ("商品参数", "消息传输", "支持"),
    ("商品参数", "安全通道", "支持"),
    ("商品参数", "高可用性", "无"),
    ("商品参数", "管理审计", "支持"),
    ("商品参数", "病毒检测", "支持"),
    ("商品参数", "视频传输", "支持"),
    ("商品参数", "入侵检测功能", "支持"),
    ("商品参数", "负载均衡", "无"),
    ("商品参数", "抗DDoS攻击", "支持"),
    ("商品参数", "OPC工业控制模块", "支持"),
    ("商品参数", "集中管理", "无"),
    ("商品参数", "产品资质", "无"),
    ("商品参数", "销售许可证", "XKC33683"),
    ("商品参数", "国家信息安全产品认证证书", "-"),
    ("商品参数", "软件著作权", "2008SRBJ3550"),
    ("商品参数", "EAL认证", "无"),
    ("商品参数", "涉密证书", "无"),
    ("商品参数", "IPv6认证", "无"),
    ("商品参数", "功能模块", "主动文件传输模块、被动文件传输模块、单向数据库同步模块、邮件转发模块、组播代理模块、应用协议自定义模块"),
]
SFL1800_FIELDS = [
    ("规格表", "产品型号", "SFL-1800DN"),
    ("规格表", "打印幅面（最大）", "A4"),
    ("规格表", "成像原理", "激光打印机技术"),
    ("规格表", "打印速度(A4)", "30页/分钟"),
    ("规格表", "打印分辨率", "1200×600dpi"),
    ("规格表", "打印语言", "自有SecuPrint GDI Language"),
    ("规格表", "首页输出时间", "8.6秒"),
    ("规格表", "处理器主频", "300MHZ"),
    ("规格表", "标准（最大）内存", "128 MB"),
    ("规格表", "最大月负荷", "20,000页"),
    ("规格表", "接口类型", "USB 2.0、10/100BASE-TX 以太网，端口可管控"),
    ("规格表", "兼容操作系统", "Windows XP/Vista/Windows 7/Win 8/Win10/中标麒麟、银河麒麟、普华、深之度等国产Linux操作系统（32bit/64bit）"),
    ("规格表", "双面打印", "自动双面"),
    ("规格表", "标准进纸盒容量（页）", "250"),
    ("规格表", "标准进纸盒介质尺寸", "A4,A5,B5,Letter,Legal,Executive,statement,16K，32K"),
    ("规格表", "标准进纸盒介质克重", "60-105克"),
    ("规格表", "多功能进纸器容量（页）", "10"),
    ("规格表", "多功能进纸器介质尺寸", "A4,A5,B5,Letter,Legal,Executive,statement,16K，32K，手动1200mm"),
    ("规格表", "多功能进纸器介质克重", "60-163克"),
    ("规格表", "选配纸盒容量（页）", "不支持"),
    ("规格表", "打印介质种类", "普通纸、厚纸、透明胶片、信封、卡片纸、再生纸、标签纸、牛皮纸"),
    ("规格表", "特色功能", "二维码打印、水印打印、多页合并打印、打印页边框、小册子打印、逆序打印、旋转180度打印、负片打印、省墨打印、镜像打印"),
    ("规格表", "产品认证", "《CCC证书》《节能证书》《涉密信息系统产品检测证书》"),
    ("规格表", "耗材类型", "鼓粉分离"),
    ("规格表", "硒鼓寿命（页）", "12,000"),
    ("规格表", "墨粉容量（页）", "5,000"),
    ("规格表", "保修服务", "1年"),
    ("规格表", "产品尺寸", "402x380x205mm"),
    ("规格表", "产品重量", "8.5千克"),
    ("规格表", "功耗", "打印: 475W；待机: 7.3W；休眠: 2.8W"),
    ("规格表", "安全功能", "内存清零，消除隐患；安全打印日志审计；硒鼓安全保护策略；网络安全策略；端口安全策略；可与第三方打印审计、集中文印等软件做无缝对接；可按需定制安全功能。"),
]
SFL2000_FIELDS = [
    ("规格表", "产品型号", "SFL-2000DN"),
    ("规格表", "打印幅面（最大）", "A4"),
    ("规格表", "成像原理", "激光打印技术"),
    ("规格表", "打印速度(A4)", "35页/分钟"),
    ("规格表", "打印分辨率", "1200×600dpi"),
    ("规格表", "打印语言", "自有SecuPrint GDI Language"),
    ("规格表", "首页输出时间", "8秒"),
    ("规格表", "处理器主频", "120MHz；ICC1000，首款自主国产打印处理器"),
    ("规格表", "标准（最大）内存", "32MB"),
    ("规格表", "最大月负荷", "80,000页"),
    ("规格表", "接口类型", "USB 2.0、10/100BASE-TX \xa0以太网，端口可管控"),
    ("规格表", "兼容操作系统", "Windows XP/Vista/Windows 7/Win 8/Win10/中标麒麟、银河麒麟、普华、深之度等国产Linux操作系统（32bit/64bit）"),
    ("规格表", "双面打印", "自动双面"),
    ("规格表", "标准进纸盒容量（页）", "250"),
    ("规格表", "标准进纸盒介质尺寸", "A4,A5,B5,Letter,Legal,Executive,statement,16K，32K"),
    ("规格表", "标准进纸盒介质克重", "60-200克"),
    ("规格表", "多功能进纸器容量（页）", "60"),
    ("规格表", "多功能进纸器介质尺寸", "A4,A5,B5,Letter,Legal,Executive,statement,16K，32K，手动1200mm"),
    ("规格表", "多功能进纸器介质克重", "60-300克"),
    ("规格表", "选配纸盒容量（页）", "550/个，最多支持2个"),
    ("规格表", "打印介质种类", "普通纸、厚纸、透明胶片、信封、卡片纸、再生纸、标签纸、牛皮纸"),
    ("规格表", "特色功能", "二维码打印、水印打印、多页合并打印、打印页边框、小册子打印、逆序打印、旋转180度打印、负片打印、省墨打印、镜像打印"),
    ("规格表", "产品认证", "《CCC证书》《节能证书》《涉密信息系统产品检测证书》"),
    ("规格表", "耗材类型", "鼓粉一体"),
    ("规格表", "墨粉容量（页）", "随机;3000；标容：6000"),
    ("规格表", "保修服务", "1年"),
    ("规格表", "产品尺寸", "370x370x286mm"),
    ("规格表", "产品重量", "9.4千克"),
    ("规格表", "功耗", "打印: 平均 470W；待机: 50W；休眠: 小于2.5W"),
    ("规格表", "安全功能", "内存清零，消除隐患；安全打印日志审计；硒鼓安全保护策略；网络安全策略；端口安全策略；可与第三方打印审计、集中文印等软件做无缝对接；可按需定制安全功能。"),
]
RJ_FIELDS = [
    ("产品页", "型号", "RJ-iTop II-CG20YFD"),
    ("产品页", "便携", "产品设计采用加固型平板，用户可非常方便的携带接入目标网络进行安全漏洞检测。硬件化技术的实现使网络安全漏洞扫描仪的操作更安全、简单、更方便实用和易于推广，非常适合公安、保密、政府等部门进行安全检查和验收。"),
    ("产品页", "使用方便", "榕基网络漏洞扫描系统软件与硬件紧密结合，完全中文和图形化的界面，靓丽的外观工业设计，勾勾点点之间即可确保您的网络安全。"),
    ("产品页", "便捷升级", "用户可以下载本地升级包到U盘，手持设备挂载U盘进行本地升级。"),
    ("产品页", "地址薄扫描", "支持从文件中导入IP地址和IP段，进行地址薄扫描；"),
    ("产品页", "Sql注入检测", "输入要进行SQL注入检测的网址首页，点击“开始检测”。系统将从该页面起，获取该网址上所有可到达的web页面，判断是否含有可能会被SQL注入的页面；"),
    ("产品页", "非法网站检测", "主要检测目标主机是否有安装web服务功能，然后与合法IP列表进行匹配；如果目标主机未在合法IP列表中，则认为是非法网站；"),
    ("产品页", "弱密码检测", "现提供SMB、FTP、SQL SERVER、SYBASE、POP3等应用服务的弱密码破解功能；"),
    ("产品页", "报表管理", "用户扫描结果可在当前界面下直接生成报表；产品扫描结果生成的报表在外接打印机的前提下，可实现直接打印功能；产品扫描结束后可直接通过邮件等方式将报表发送给接收人；用户生成的HTML报告、PDF报告、WORD报告及TXT报告可以导出到U盘。"),
]

ROWS = [
    pending("SEC-00334", AH, "DAS-USM890", USM_URL,
            "官网堡垒机页和官方交付规格表没有 DAS-USM890。没有并进 DAS-USM800。相近堡垒机页不能确认是本型号。整条待核。"),
    pending("SEC-00335", AH, "DAS-USMAPP1200", HAVST_USM_URL,
            "官网堡垒机页没有 DAS-USMAPP1200。华维数通表有 DAS-USMAPP800 和 DAS-USMAPP1600，没有本型号。没有并进 DAS-USM。采购公告只点名该型号。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00336", AH, "DAS-USMAPP700", HAVST_USM_URL,
            "官网堡垒机页没有 DAS-USMAPP700。华维数通表有 DAS-USMAPP800 和 DAS-USMAPP1600，没有本型号。没有并进 DAS-USM。采购公告只点名该型号。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00337", AH, "DAS-USMAPP710", HAVST_USM_URL,
            "官网堡垒机页没有 DAS-USMAPP710。华维数通表有 DAS-USMAPP800 和 DAS-USMAPP1600，没有本型号。没有并进 DAS-USM。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00338", AH, "DAS-USMAPP910", HAVST_USM_URL,
            "官网堡垒机页没有 DAS-USMAPP910。华维数通表有 DAS-USMAPP800 和 DAS-USMAPP1600，没有本型号。没有并进 DAS-USM。相近页不能确认是本型号。整条待核。"),
    pending("SEC-00339", AH, "DAS-WSM-A1080", WSM_URL,
            "官网明鉴网站安全监测平台页没有 DAS-WSM-A1080。没有并进 DAS-USM。相近监测平台页不能确认是本型号。整条待核。"),
    pending("SEC-00340", AH, "DAS-WSM-A1680", WSM_URL,
            "官网明鉴网站安全监测平台页没有 DAS-WSM-A1680。没有并进 DAS-USM。相近监测平台页不能确认是本型号。整条待核。"),
    pending("SEC-00341", AH, "DAS-WSM-A3080", WSM_URL,
            "官网明鉴网站安全监测平台页没有 DAS-WSM-A3080。没有并进 DAS-USM。相近监测平台页不能确认是本型号。整条待核。"),
    pending("SEC-00342", AH, "DAS-WSM-E3000", WSM_URL,
            "官网明鉴网站安全监测平台页没有 DAS-WSM-E3000。没有并进 DAS-USM。相近监测平台页不能确认是本型号。整条待核。"),
    pending("SEC-00343", AH, "DAS-WSM-P3000", WSM_URL,
            "官网明鉴网站安全监测平台页没有 DAS-WSM-P3000。没有并进 DAS-USM。相近监测平台页不能确认是本型号。整条待核。"),
    pending("SEC-00344", DBSEC, "DBA-RH86000C", ITBUY_DBA_URL,
            "官网数据库审计页和白皮书没有 DBA-RH86000C。itbuy365 写准确审计（准）：100%应用关联，铭冠网安写准确审计（准）：99%应用关联。两份三方同一栏对不上。整条待核。"),
    pending("SEC-00345", AMHY, "SU-FGAP3000-SAE-D1", ANMIT_URL,
            "官网产品页没有 SU-FGAP3000-SAE-D1。日盛商城只有 SU-FGAP3000-SAE-D3，没有并进。相近光闸页不能确认是本型号。整条待核。"),
    third("SEC-00346", AMHY, "SU-FGAP3000-SAE-D3", RISHENG_D3_URL, D3_FIELDS,
          "官网产品页没有 SU-FGAP3000-SAE-D3。日盛商城商品页标题和商品参数都有 SU-FGAP3000-SAE-D3，按三方写入。来源标三方、低置信。页面写了 2U，只写入规格正文机箱高度，不改 rack_units。没有第二份三方硬件表可对栏。",
          "日盛商城"),
    pending("SEC-00347", AMHY, "SU-FGAP3000-SAE-D9", HANKE_D9_URL,
            "官网产品页没有 SU-FGAP3000-SAE-D9。瀚科商城详情页只有商品型号和售价，没有硬件规格表。没有并进 SU-FGAP3000-SAE-D3。整条待核。"),
    pending("SEC-00348", AMHY, "SU-FW3000-SAE-F3660", ANMIT_URL,
            "官网产品页没有 SU-FW3000-SAE-F3660。信安租赁页是 SU-FW3000-F3-S 等另一套型号。相近防火墙页不能确认是本型号。整条待核。"),
    pending("SEC-00349", AMHY, "SU-FW3000-SAE-F3860", ANMIT_URL,
            "官网产品页没有 SU-FW3000-SAE-F3860。相近防火墙页不能确认是本型号。整条待核。"),
    pending("SEC-00350", AMHY, "SU-FW3000-SAE-F4660", ANMIT_URL,
            "官网产品页没有 SU-FW3000-SAE-F4660。相近防火墙页不能确认是本型号。整条待核。"),
    pending("SEC-00351", AMHY, "SU-FW3000-SAE-F6880", ANMIT_URL,
            "官网产品页没有 SU-FW3000-SAE-F6880。相近防火墙页不能确认是本型号。整条待核。"),
    pending("SEC-00352", AMHY, "SU-FW3000-SAE-GF2440", ANMIT_URL,
            "官网产品页没有 SU-FW3000-SAE-GF2440。相近防火墙页不能确认是本型号。整条待核。"),
    pending("SEC-00353", AMHY, "SU-GAP3000-SAE-H20", ANMIT_URL,
            "官网产品页没有 SU-GAP3000-SAE-H20。相近网闸页不能确认是本型号。整条待核。"),
    pending("SEC-00354", AMHY, "SU-GAP3000-SAE-H3", ANMIT_URL,
            "官网产品页没有 SU-GAP3000-SAE-H3。相近网闸页不能确认是本型号。整条待核。"),
    pending("SEC-00355", AMHY, "SU-GAP3000-SAE-H7", HANKE_H7_URL,
            "官网产品页没有 SU-GAP3000-SAE-H7。瀚科商城详情页只有商品型号和售价，没有硬件规格表。整条待核。"),
    pending("SEC-00356", AMHY, "SU-GAP3000-SAE-H9", ANMIT_URL,
            "官网产品页没有 SU-GAP3000-SAE-H9。相近网闸页不能确认是本型号。整条待核。"),
    pending("SEC-00357", AMHY, "SU-GAP3000-SAE-S0", ANMIT_URL,
            "官网产品页没有 SU-GAP3000-SAE-S0。相近网闸页不能确认是本型号。整条待核。"),
    pending("SEC-00358", AMHY, "SU-GAP3000-SAE-S1", ANMIT_URL,
            "官网产品页没有 SU-GAP3000-SAE-S1。相近网闸页不能确认是本型号。整条待核。"),
    pending("SEC-00359", AMHY, "SU-I3000-SAE-I3660", ANMIT_URL,
            "官网产品页没有 SU-I3000-SAE-I3660。相近入侵检测页不能确认是本型号。整条待核。"),
    pending("SEC-00360", AMHY, "SU-I3000-SAE-I3860", ANMIT_URL,
            "官网产品页没有 SU-I3000-SAE-I3860。相近入侵检测页不能确认是本型号。整条待核。"),
    pending("SEC-00361", AMHY, "SU-I3000-SAE-I4660", ANMIT_URL,
            "官网产品页没有 SU-I3000-SAE-I4660。相近入侵检测页不能确认是本型号。整条待核。"),
    pending("SEC-00362", SU, "SU-GAP3000-BJH90", SECRSS_URL,
            "安盟信息与安盟华御不互并。采购转载只点名 SU-GAP3000-BJH90 和报价，没有硬件规格表。相近网闸页不能确认是本型号。整条待核。"),
    pending("SEC-00363", SU, "SU-GAP3000-CH9", SECRSS_URL,
            "安盟信息与安盟华御不互并。采购转载只点名 SU-GAP3000-CH9 和报价，没有硬件规格表。相近网闸页不能确认是本型号。整条待核。"),
    pending("SEC-00364", SU, "SU-NSA3000-HP100-R", SECRSS_URL,
            "安盟信息与安盟华御不互并。采购转载只点名 SU-NSA3000-HP100-R 和报价。信安租赁页是 SU-NSA3000-100-R-S，不能确认是本型号。整条待核。"),
    pending("SEC-00365", ANMING, "DBF-SG2500", SINOGRID_URL,
            "信诺瑞得安敏系列页没有 DBF-SG2500。航远科技页型号写成安敏WEB应用防火墙，没有本型号。相近安敏页不能确认是本型号。整条待核。"),
    pending("SEC-00366", ANMING, "DBF-SG4500", SINOGRID_URL,
            "信诺瑞得安敏系列页没有 DBF-SG4500。相近安敏页不能确认是本型号。整条待核。"),
    pending("SEC-00367", ANMING, "SG-3060", SINOGRID_URL,
            "信诺瑞得安敏系列页没有 SG-3060。相近安敏页不能确认是本型号。整条待核。"),
    pending("SEC-00368", ANMING, "SG-5050", SINOGRID_URL,
            "信诺瑞得安敏系列页没有 SG-5050。相近安敏页不能确认是本型号。整条待核。"),
    pending("SEC-00369", ANMING, "SG-5220", SINOGRID_URL,
            "信诺瑞得安敏系列页没有 SG-5220。相近安敏页不能确认是本型号。整条待核。"),
    pending("SEC-00370", ANMING, "WAF-SG2000", SINOGRID_URL,
            "信诺瑞得安敏系列页没有 WAF-SG2000。相近安敏页不能确认是本型号。整条待核。"),
    pending("SEC-00371", ANMING, "WAF-SG4500", SINOGRID_URL,
            "信诺瑞得安敏系列页没有 WAF-SG4500。相近安敏页不能确认是本型号。整条待核。"),
    exact("SEC-00372", SECUSOFT, "SFL-1800DN", WX_1800_URL, SFL1800_FIELDS,
          "官网产品中心没有 SFL-1800DN。安普锐官方微信规格表产品型号正好是 SFL-1800DN，按完全匹配写入。现行微信页提示公众号已迁移，规格取自互联网档案馆保存的原文。页面没有写 U 或 RU，不改 rack_units。",
          "安普锐官方微信"),
    exact("SEC-00373", SECUSOFT, "SFL-2000DN", WX_2000_URL, SFL2000_FIELDS,
          "官网产品中心没有 SFL-2000DN。安普锐官方微信规格表产品型号正好是 SFL-2000DN，按完全匹配写入。再生时代写首页输出时间 8.5秒，官网已经写明的字段不用三方覆盖。页面没有写 U 或 RU，不改 rack_units。",
          "安普锐官方微信"),
    pending("SEC-00374", SECUSOFT, "SFL-7000DN", WX_7000_URL,
            "官网产品中心没有 SFL-7000DN。现行微信页提示公众号已迁移，档案馆快照打不开。再生时代和科创中国只写了部分参数，检索摘要不当结论。相近页不能确认完整规格。整条待核。"),
    pending("SEC-00375", AISEC, "AIS1000", AISEC_SCAN_URL,
            "官网漏洞扫描页没有 AIS1000。采购转载只点名该型号和报价，没有硬件规格表。相近扫描页不能确认是本型号。整条待核。"),
    pending("SEC-00376", AISEC, "AIS5500", AISEC_SCAN_URL,
            "官网漏洞扫描页没有 AIS5500。采购转载只点名该型号和报价，没有硬件规格表。相近扫描页不能确认是本型号。整条待核。"),
    pending("SEC-00377", AISEC, "AIWAF110", AISEC_WAF_URL,
            "官网 WAF 页没有 AIWAF110。采购转载只点名该型号和报价，没有硬件规格表。相近 WAF 页不能确认是本型号。整条待核。"),
    pending("SEC-00378", AISEC, "AIWAF210", AISEC_WAF_URL,
            "官网 WAF 页没有 AIWAF210。采购转载只点名该型号和报价，没有硬件规格表。相近 WAF 页不能确认是本型号。整条待核。"),
    pending("SEC-00379", AISEC, "AIWAF310", AISEC_WAF_URL,
            "官网 WAF 页没有 AIWAF310。采购转载只点名该型号和报价，没有硬件规格表。相近 WAF 页不能确认是本型号。整条待核。"),
    pending("SEC-00380", AISEC, "GNIDS1000", AISEC_NIDS_URL,
            "官网 NIDS 页没有 GNIDS1000。相近入侵检测页不能确认是本型号。整条待核。"),
    pending("SEC-00381", AISEC, "GNIDS3000", AISEC_NIDS_URL,
            "官网 NIDS 页没有 GNIDS3000。相近入侵检测页不能确认是本型号。整条待核。"),
    pending("SEC-00382", AISEC, "WebIDS1020R", AISEC_WEBIDS_URL,
            "官网 WebIDS 页没有 WebIDS1020R。采购转载只点名该型号和报价，没有硬件规格表。相近 WebIDS 页不能确认是本型号。整条待核。"),
    rename("SEC-00383", ATRJ, "RJ-iTOP II-CG20YFD", "RJ-iTop II-CG20YFD", RJ_URL, RJ_FIELDS,
           "官网手持式漏洞扫描页型号写成 RJ-iTop II-CG20YFD。库内是 RJ-iTOP II-CG20YFD，只差大小写，按官网改名，原型号记入别名。产品售价不写入，不改 original_price。页面没有写 U 或 RU，不改 rack_units。",
           "榕基信息安全官网"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    expected = [f"SEC-{n:05d}" for n in range(334, 384)]
    if ids != expected:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"待核": 46, "三方": 1, "完全匹配": 2, "写法偏差改名": 1}:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != ["SEC-00346", "SEC-00372", "SEC-00373", "SEC-00383"]:
        raise RuntimeError(writes)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b7_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47826:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47826, True):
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
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47826).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47827
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-7",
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
    if new_ids != [47827, 47828, 47829, 47830]:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47830, true)"))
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
        if item.manufacturer != next(r["brand"] for r in ROWS if r["standard_id"] == standard_id):
            raise RuntimeError(("brand", standard_id))
    renamed = one(db, "SEC-00383")
    if renamed.alias != "RJ-iTOP II-CG20YFD":
        raise RuntimeError(("alias", renamed.alias))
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47830:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47830:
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
    if detail.cell(301, 2).value != "SEC-00333" or detail.cell(302, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    param_row = params.max_row + 1
    third_row = third_ws.max_row + 1
    new_spec_ids = []
    next_id = 47827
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
            _put(detail, 302 + offset, col, value)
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
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 74, 1, "第七批 50 条")
    _put(summary, 75, 1, "窗口 SEC-00334 到 SEC-00383。这 50 条补采前都没有规格，没有跳过行。")
    _put(summary, 76, 1, "完全匹配")
    _put(summary, 76, 2, counts["完全匹配"])
    _put(summary, 77, 1, "系列级参数")
    _put(summary, 77, 2, counts["系列级参数"])
    _put(summary, 78, 1, "三方")
    _put(summary, 78, 2, counts["三方"])
    _put(summary, 79, 1, "仍未找到")
    _put(summary, 79, 2, counts["仍未找到"])
    _put(summary, 80, 1, "待核")
    _put(summary, 80, 2, counts["待核"])
    _put(summary, 81, 1, "并入别名")
    _put(summary, 81, 2, counts["并入别名"])
    _put(summary, 82, 1, "改名")
    _put(summary, 82, 2, counts["写法偏差改名"])
    _put(summary, 83, 1, "新规格号")
    _put(summary, 83, 2, "47827-47830")
    _put(summary, 84, 1, "明细结束行")
    _put(summary, 84, 2, 351)
    if detail.cell(351, 2).value != "SEC-00383" or detail.cell(352, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00382":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if new_spec_ids != [47827, 47828, 47829, 47830]:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 351, counts, "pending_end", pending_row - 1)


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

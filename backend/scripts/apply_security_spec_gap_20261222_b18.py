"""安全库第十八批 50 条补采。窗口 SEC-00902 到 SEC-00951。"""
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
MARSTOR = "火星高科/MARSTOR"
JIT = "吉大正元/吉大正元"
JIAN = "极安/JiAn"
GETCK = "技腾/GETCK"
MARSTOR_HOME = "https://www.marstor.com/"
MARSTOR_BACKUP = "https://www.marstor.com/col8/index"
MARSTOR_DEALER = "https://www.dfhz.com/list_52/"
JIT_GW = "https://www.jit.com.cn/lists/12.html"
JIT_HSM = "https://www.jit.com.cn/lists/191.html"
JIT_SIGN = "https://www.jit.com.cn/lists/181.html"
JIT_AQS = "https://en.jit.com.cn/lists/185.html"
JIT_AQS_CN = "https://www.jit.com.cn/lists/184.html"
JIT_PMS = "https://www.jit.com.cn/lists/175.html"
JIT_UMS = "https://www.jit.com.cn/lists/174.html"
JIT_GALAXY = "https://www.jit.com.cn/lists/56.html"
JIT_KMS = "https://www.jit.com.cn/lists/193.html"
JIT_PKI = "https://en.jit.com.cn/lists/82.html"
JIT_AAS = "https://www.jit.com.cn/lists/176.html"
JIT_HIST = "https://www.jit.com.cn/lists/40.html"
NMGCA = "http://www.nmgca.com.cn/project/cipher.jsp"
HVIHI = "http://www.hvihi.com/software/bangongruanjian/26552_2.html"
ETOPSEC = "http://www.etopsec.com/"
ZOL_A3200 = "https://detail.zol.com.cn/1155/1154604/param.shtml"
ZOL_A6100 = "https://detail.zol.com.cn/1155/1154610/param.shtml"
ZOL_A3500 = "https://detail.zol.com.cn/1155/1154608/param.shtml"
ZOL_JIAN = "https://detail.zol.com.cn/manufacturer/index51275.html"
GETCK_CN = "https://www.getck.com.cn/"
GETCK_ROUTER = "https://product.chinabyte.com/router/getck/"
ISBC_E800 = "http://test01.isbc.com.cn/ware.html?s_id=852600003"
WANTED = [f"SEC-009{n:02d}" for n in range(2, 52)]
WRITE_IDS = ["SEC-00919", "SEC-00927", "SEC-00929"]
NEW_SPEC_IDS = [47967, 47968, 47969]
KEEP_PDFS = [
    "Zyxel_qsg_security_2020.pdf",
    "Huawei_FireHunter6000_sandbox_20251013.pdf",
    "Huawei_NIP_quick_hw_260550.pdf",
    "Huawei_UMA1000_brochure.pdf",
    "Huawei_VSCAN_brochure.pdf",
    "Array_AG_cn_brochure.pdf",
    "Huawei_SVN5600_5800_hw_spec_cn.pdf",
    "Huawei_SVN5600_5800_hw_spec_en.pdf",
]


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def third(standard_id, brand, model, url, source_name, fields, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "三方", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": fields, "basis": basis,
        "confidence": "低", "source_type": "三方", "source_name": source_name,
    }


def official(standard_id, brand, model, url, source_name, fields, basis, disposition, pdf=None):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": disposition, "new_model": model, "alias": None,
        "url": url, "pdf": pdf, "fields": fields, "basis": basis,
        "confidence": None, "source_type": "官网", "source_name": source_name,
    }


def pairs(section, items):
    return [(section, name, value) for name, value in items]


AQS_F = pairs("Product overview", [
    ("Product overview 1", "After the completion of the PKI/PMI system, governments at all levels and enterprises and institutions inevitably face the problem of operation and maintenance.Administrators found many difficult problems to master, such as personnel changes in regional distribution, organization, access situation of the application system, how much the certificate is used , who has account in the system, what personnel in which system access is crossing the line, complex artificial calculation can form part of the report, finally form the results of the authority, timeliness is not very high if the operations staff check each system."),
    ("Product overview 2", "At the same time, after the deploymengt completion of the PKI/PMI system, the application of access data is encrypted based on digital certificates, and the information flowing on the switch or the specified network card is no longer clear text. The traditional auditing software through network packet analysis can no longer work properly, so a new method is needed to realize the log auditing system based on strong identity."),
    ("Product overview 3", "The comprehensive audit query system is a platform for unified presentation of PKI/PMI construction. It can collect and analyze user information, identity information and access information uniformly, and present it to users in a variety of ways to solve the operation and maintenance management problems brought by the construction of PKI/PMI system."),
]) + pairs("Product features", [
    ("1", "The biggest difference between JIT AQS on the market and other audit systems is the product behavior audit mainly for digital certificates. With the use of digital certificate technology, traditional audit products will not work properly. Because the information circulating in the network is encrypted after the use of digital certificate technology, traditional audit products audit plain text, so they cannot be analyzed. JIT AQS takes digital certificate as the core, and uses AQS SDK and SYSLOG to collect business system behavior audit information, and conduct unified analysis and presentation."),
    ("2", " JIT AQS distributes the personal digital certificate, authorizes the digital certificate, authorizes the digital certificate to log in to each service system, and accesses the access functions of the functional modules of the digital certificate access service system. According to the flexible configuration strategy Statistical analysis is carried out to show the distribution of digital certificates and to understand the use of digital certificates."),
    ("3", "JIT AQS fully considers the openness of the software when designing. The information presentation module is implemented by a separate program and provides a software development interface. It provides a powerful audit report function, and users can customize the analysis according to the content they care about. By setting up a reasonable audit report, users can quickly and intuitively understand the operation and usage of the system; if an abnormality is found, they can use the query, analysis and tracking functions of the audit system to find personnel, time and operation content and output the results."),
    ("4", "JIT AQS can not only audit security infrastructure such as PKI, but also audit the login behavior of each business system through AQS SDK. Provide data mining and correlation analysis on stored behavior audit data, provide accurate and detailed statistical analysis data and reports to managers through visual interfaces and reports, assist management personnel to discover security vulnerabilities in a timely manner, and take effective measures to improve security levels. Ultimately, the purpose of assisting decision-making is achieved."),
]) + pairs("Product functions", [
    ("AQS Query", "Query user info、Cert info、Account info、Permission info、Application access"),
    ("AQS Statistical", "Statistical user info、Cert info、Account info、Permission info、Application access"),
    ("Comprehensive logging 1", "Support receiving audit log information sent by CA, RA, OCSP and other parts in PKI"),
    ("Comprehensive logging 2", "Support receiving audit log information sent by UMS, IMS, PMS, AA and other components in PMI"),
    ("Comprehensive logging 3", "Log information archive, log information query"),
    ("system management", "Dictionary management, data source management, task scheduling management, administrator management"),
    ("Server management", "server certificate management, administrator certificate management"),
    ("Stracgy management", "Data source management, Policy setting, task scheduling, Syslog configurationBusiness side presentation"),
])

A3200_F = pairs("详细参数", [
    ("适用范围", "200用户数"),
    ("功能描述", "极安A3200是先进的应用管理和优化设备、它提供专业的网络行为审计和分析、应用封堵、URL及外发信息过滤、用户认证、防共享上网及WEB推送等丰富的网络管理功能，保障客户在接入互联网时免受因滥用网络而导致的法规遵从、机密外泄和生产力低下等问题的困扰。同时设备还具有专业级带宽控制、防火墙、智能DNS、负载均衡、P2P智能引流、智能路由选路等多种高级网络特性、帮助客户构建安全、高效、可靠的网络运营环境。极安A3200不仅是高性价比的应用管理和优化设备，更是构建合规网络的理想产品。"),
    ("产品特性1", "吞吐量：≥200Mbps 并发连接数：20万 硬件Bypass：支持 网络接口：6个千兆电口"),
])
A6100_F = pairs("详细参数", [
    ("适用范围", "1000用户数"),
    ("功能描述", "极安A6100是先进的应用管理和优化设备，它提供专业的网络行为审计和分析、应用封堵、URL及外发信息过滤、用户认证、防共享上网及WEB推送等丰富的网络管理功能，保障客户在接入互联网时免受因滥用网络而导致的法规遵从、机密外泄和生产力低下等问题的困扰。同时设备还具有专业级带宽控制、防火墙、智能DNS、负载均衡、DMZ区服务器管理等多种高级网络特性，帮助客户构建安全、高效、可靠的网络运营环境。极安A6100不仅是高性价比的应用管理和优化设备，更是构建合规网络的理想产品。"),
    ("产品特性1", "吞吐量：1000Mbps 并发连接数：100万 硬件Bypass：支持 网络接口：6个千兆电口"),
])

ROWS = [
    pending("SEC-00902", MARSTOR, "MSA-BFA-BJ3500", MARSTOR_HOME, "官网首页、备份产品页和产品中心本次打开后没有写出 MSA-BFA-BJ3500。经销商页列出相近火星舱 MSA-SSA、MSA-EBA 型号，不能确认是同一产品。没有并进上一批待核的 MSA-BFA-BJ3100，也没有并进 MSA-BFA-BJ4200 或 MSA-BFA-BJ5500。"),
    pending("SEC-00903", MARSTOR, "MSA-BFA-BJ4200", MARSTOR_BACKUP, "官网备份产品页本次打开后没有写出 MSA-BFA-BJ4200。相近火星舱型号页不能确认是同一产品。没有并进 MSA-BFA-BJ3500 或 MSA-BFA-BJ5500。"),
    pending("SEC-00904", MARSTOR, "MSA-BFA-BJ5500", MARSTOR_DEALER, "官网本次打开后没有写出 MSA-BFA-BJ5500。打开后的经销商火星舱列表写出 MSA-SSA 和 MSA-EBA，没有该型号。相近页不能确认是同一产品。没有并进 MSA-BFA-BJ3500 或 MSA-BFA-BJ4200。"),
    pending("SEC-00905", MARSTOR, "MSA-DFA-2100", MARSTOR_HOME, "官网本次打开后没有写出 MSA-DFA-2100。相近火星舱型号页不能确认是同一产品。没有并进 MSA-DFA-2200。"),
    pending("SEC-00906", MARSTOR, "MSA-DFA-2200", MARSTOR_BACKUP, "官网备份产品页本次打开后没有写出 MSA-DFA-2200。相近火星舱型号页不能确认是同一产品。没有并进 MSA-DFA-2100。"),
    pending("SEC-00907", MARSTOR, "MSA-MBA-E1600J", MARSTOR_HOME, "官网本次打开后没有写出 MSA-MBA-E1600J。相近火星舱型号页不能确认是同一产品。没有并进 MSA-MBA-E16V。"),
    pending("SEC-00908", MARSTOR, "MSA-MBA-E16V", MARSTOR_BACKUP, "官网备份产品页本次打开后没有写出 MSA-MBA-E16V。相近火星舱型号页不能确认是同一产品。没有并进 MSA-MBA-E1600J。"),
    pending("SEC-00909", MARSTOR, "MSA-UBA-E16", MARSTOR_DEALER, "官网本次打开后没有写出 MSA-UBA-E16。经销商火星舱页写出相近 MSA-SSA 和 MSA-EBA，不能确认是同一产品。"),
    pending("SEC-00910", JIT, "G3000-E-S", JIT_GW, "官网身份认证网关页本次打开后没有写出 G3000-E-S。采购货物明细写出该型号，采购页不能当规格写入。没有并进 G3000-I-S。"),
    pending("SEC-00911", JIT, "G3000-I-S", JIT_GW, "官网身份认证网关页本次打开后没有写出 G3000-I-S。相近身份认证网关系列页不能确认是同一产品。没有并进 G3000-E-S。"),
    pending("SEC-00912", JIT, "G5000-E-S", JIT_GW, "官网身份认证网关页本次打开后没有写出 G5000-E-S。相近身份认证网关系列页不能确认是同一产品。没有并进 G5000-I-S。"),
    pending("SEC-00913", JIT, "G5000-I-S", JIT_GW, "官网身份认证网关页本次打开后没有写出 G5000-I-S。相近身份认证网关系列页不能确认是同一产品。没有并进 G5000-E-S。"),
    pending("SEC-00914", JIT, "SJJ1412", JIT_HSM, "官网服务器密码机页本次打开后没有写出 SJJ1412。内蒙古CA页写出吉大正元SJJ1412，但该页是CA运营页，不是经销商、卖场或百科。打开后的其他厂商页写的是格尔SJJ1412，不能确认是吉大正元产品。"),
    pending("SEC-00915", JIT, "V1000-C-P", JIT_SIGN, "官网数字签名服务器页列出 V型 SRJ1905-G、V70、V75、V80，没有写出 V1000-C-P。采购页不能当规格写入。相近页不能确认是同一产品。"),
    pending("SEC-00916", JIT, "V2000", JIT_SIGN, "官网数字签名服务器页没有写出 V2000。打开后的三方页写的是 V2000-N，后缀不同，不能确认是同一产品。采购合同页不能当规格写入。"),
    pending("SEC-00917", JIT, "FCMS", JIT_HIST, "官网发展历程和已打开的产品页没有写出 FCMS。相近证书综合管理页不能确认是同一产品。采购页不能当规格写入。"),
    pending("SEC-00918", JIT, "JIT AAS", JIT_AAS, "官网应用安全审计中心页写出 SAC，没有写出 JIT AAS。相近审计页不能确认是同一产品。没有并进 JIT AQS。"),
    official("SEC-00919", JIT, "JIT AQS", JIT_AQS, "吉大正元官网", AQS_F, "官网英文 Audit Query System 页正文写出 JIT AQS，并给出产品概述、特点和功能原文。中文页写的是证书综合查询系统，没有写出 JIT AQS，没有用中文页覆盖或补进本条。没有并进 JIT AAS。", "完全匹配"),
    pending("SEC-00920", JIT, "JIT GALAXY", JIT_GALAXY, "官网中文页写出银河目录管理系统，英文页写出 Directory Management System，都没有写出 JIT GALAXY。相近目录页不能确认是同一产品。采购页不能当规格写入。"),
    pending("SEC-00921", JIT, "JIT KMSServer", JIT_KMS, "官网密钥管理页写出密钥管理系统和 KM Server，没有写出 JIT KMSServer。相近密钥管理页不能确认是同一产品。"),
    pending("SEC-00922", JIT, "JIT OCSPServer", JIT_PKI, "官网英文 PKI 页写出 OCSP support，没有写出 JIT OCSPServer。相近 PKI 组件页不能确认是同一产品。"),
    pending("SEC-00923", JIT, "JIT PMS", JIT_PMS, "官网权限管理页写出 PMS 和统一权限管理系统，没有写出库内整串 JIT PMS。发展历程页写出《权限管理系统（JIT PMS）》，但该页没有规格表。相近权限页不能按产品页型号改名。"),
    pending("SEC-00924", JIT, "JIT UMS", JIT_UMS, "官网统一用户管理系统页本次打开后没有写出 JIT UMS 或 UMS。相近用户管理页不能确认是同一产品。"),
    pending("SEC-00925", JIT, "V3000-C", JIT_SIGN, "官网数字签名服务器页没有写出 V3000-C。三方页写的是 V3000-N，卖场页写的是 V3000-C-P，都不能确认是同一产品。没有并进 V5000-C。"),
    pending("SEC-00926", JIT, "V5000-C", JIT_SIGN, "官网数字签名服务器页没有写出 V5000-C。三方页写的是 V5000-N，卖场页写的是 V5000-C-P，都不能确认是同一产品。没有并进 V3000-C。"),
    third("SEC-00927", JIAN, "A3200", ZOL_A3200, "中关村在线", A3200_F, "极安官网 etopsec.com 本次打开后是域名出售页，没有规格。打开后的中关村在线参数页写出极安A3200，并给出适用范围、功能描述和产品特性1。没有并进 A3600、A6100、A6500 或 A8100。"),
    pending("SEC-00928", JIAN, "A3600", ZOL_JIAN, "极安官网本次打开后是域名出售页。打开后的中关村在线厂商页列出 A6100、A3500、A3200，没有 A3600。相近 A3500 参数页不能确认是同一产品。没有并进 A3200。"),
    third("SEC-00929", JIAN, "A6100", ZOL_A6100, "中关村在线", A6100_F, "极安官网本次打开后是域名出售页，没有规格。打开后的中关村在线参数页写出极安A6100，并给出适用范围、功能描述和产品特性1。没有并进 A3200、A3600、A6500 或 A8100。"),
    pending("SEC-00930", JIAN, "A6500", ZOL_A3500, "极安官网本次打开后是域名出售页。打开后的中关村在线厂商页没有 A6500。相近 A3500 参数页不能确认是同一产品。没有并进 A6100 或 A8100。"),
    pending("SEC-00931", JIAN, "A8100", ZOL_A3500, "极安官网本次打开后是域名出售页。打开后的中关村在线厂商页没有 A8100。相近 A3500 参数页不能确认是同一产品。没有并进 A6500。"),
    pending("SEC-00932", GETCK, "GETCK3500-AC2000-512", GETCK_ROUTER, "技腾官网 getck.com 本次没有打开到正文。打开后的 getck.com.cn 是北京捷泰兴业工控机站，不是上海技腾。比特网技腾路由器列表没有该型号。采购中标页写出该型号和价格，采购页不能当规格写入。没有并进 GETCK3500-T22AE-C。"),
    pending("SEC-00933", GETCK, "GETCK3500-T22AE-C", GETCK_CN, "技腾官网本次没有打开到正文。打开后的 getck.com.cn 不是上海技腾。比特网相近 GETCK 路由器页不能确认是同一产品。采购中标页不能当规格写入。没有并进 GETCK3500-AC2000-512。"),
    pending("SEC-00934", GETCK, "GF6000-A1000", ISBC_E800, "技腾官网本次没有打开到正文。打开后的采购商城页写出相近 GF6000-E800 参数，不能抄到 GF6000-A1000，采购页也不能当三方规格写入。没有并进其他 GF6000 型号。"),
    pending("SEC-00935", GETCK, "GF6000-A1600", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000-E800 采购商城页不能确认是同一产品。没有并进 GF6000-A1000 或其他 GF6000 型号。"),
    pending("SEC-00936", GETCK, "GF6000-A2000", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进其他 GF6000 型号。"),
    pending("SEC-00937", GETCK, "GF6000-A3600", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进 GF6000-A3620。"),
    pending("SEC-00938", GETCK, "GF6000-A3620", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进 GF6000-A3600。"),
    pending("SEC-00939", GETCK, "GF6000-D1000H", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。带 H 后缀，没有并进不带后缀的型号。"),
    pending("SEC-00940", GETCK, "GF6000-D1200H", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进 GF6000-D1000H 或 GF6000-D1400H。"),
    pending("SEC-00941", GETCK, "GF6000-D1400H", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进其他 GF6000 型号。"),
    pending("SEC-00942", GETCK, "GF6000-D1600H", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进其他 GF6000 型号。"),
    pending("SEC-00943", GETCK, "GF6000-D2600H", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进其他 GF6000 型号。"),
    pending("SEC-00944", GETCK, "GF6000-D3620H", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进 GF6000-D3620L。"),
    pending("SEC-00945", GETCK, "GF6000-D3620L", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进 GF6000-D3620H。"),
    pending("SEC-00946", GETCK, "GF6000-D6450H", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进 GF6000-D6450L。"),
    pending("SEC-00947", GETCK, "GF6000-D6450L", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进 GF6000-D6450H。"),
    pending("SEC-00948", GETCK, "GF6000-D6650H", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进 GF6000-D6650L。"),
    pending("SEC-00949", GETCK, "GF6000-D6650L", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000 页不能确认是同一产品。没有并进 GF6000-D6650H。"),
    pending("SEC-00950", GETCK, "GF6000-E1000", ISBC_E800, "技腾官网本次没有打开到正文。打开后的采购商城页写出相近 GF6000-E800，不能抄到 GF6000-E1000。采购成交页只有报价。没有并进 GF6000-E1200。"),
    pending("SEC-00951", GETCK, "GF6000-E1200", ISBC_E800, "技腾官网本次没有打开到正文。相近 GF6000-E800 和采购页写出的 GF6000-E1200L 都不能确认是同一产品。没有并进 GF6000-E1000。"),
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
    expected = {"待核": 47, "完全匹配": 1, "三方": 2}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "MSA-BFA-BJ3500" or ROWS[-1]["model"] != "GF6000-E1200":
        raise RuntimeError("models")
    aqs = next(row for row in ROWS if row["standard_id"] == "SEC-00919")
    if not any("JIT AQS" in value for _, _, value in aqs["fields"]):
        raise RuntimeError("AQS model string")
    if any("证书综合查询系统" in value for _, _, value in aqs["fields"]):
        raise RuntimeError("AQS mixed Chinese page")
    a3200 = next(row for row in ROWS if row["standard_id"] == "SEC-00927")
    if "≥200Mbps" not in {value for _, _, value in a3200["fields"]}:
        if not any("≥200Mbps" in value for _, _, value in a3200["fields"]):
            raise RuntimeError("A3200 throughput")
    a6100 = next(row for row in ROWS if row["standard_id"] == "SEC-00929")
    if not any("1000Mbps" in value for _, _, value in a6100["fields"]):
        raise RuntimeError("A6100 throughput")
    if any("A3500" in value for row in (a3200, a6100) for _, _, value in row["fields"]):
        raise RuntimeError("copied A3500")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b18_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47966:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47966, True):
        raise RuntimeError("sequence")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(missing)
    for standard_id in ("SEC-00686", "SEC-00813", "SEC-00814", "SEC-00869"):
        item = one(db, standard_id)
        if item.spec_product_id:
            raise RuntimeError((standard_id, item.spec_product_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    renamed_100 = one(db, "SEC-00880")
    renamed_1150 = one(db, "SEC-00884")
    if renamed_100.model != "AG100 v5" or renamed_100.alias != "AG100v5" or renamed_100.spec_product_id != 47959:
        raise RuntimeError(("alias", renamed_100.model, renamed_100.alias, renamed_100.spec_product_id))
    if renamed_1150.model != "AG1150 v5" or renamed_1150.alias != "AG1150v5" or renamed_1150.spec_product_id != 47960:
        raise RuntimeError(("alias", renamed_1150.model, renamed_1150.alias, renamed_1150.spec_product_id))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47966).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00901")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47967
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        official_row = row["disposition"] in {"完全匹配", "写法偏差改名", "系列级参数"}
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-18",
            source="官网" if official_row else "三方",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-23",
            channel_type="官网" if official_row else "三方",
            channel_note=None if official_row else "低置信",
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
        if official_row:
            item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47969, true)"))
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
            if item.spec_product_id is None:
                raise RuntimeError(("missing spec", row["standard_id"]))
        elif item.spec_product_id:
            raise RuntimeError(("unexpected spec", row["standard_id"], item.spec_product_id))
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00901")).all()
    }
    if after_prior != before_prior:
        raise RuntimeError("prior batches changed")
    for standard_id in ("SEC-00686", "SEC-00813", "SEC-00814", "SEC-00869"):
        if one(db, standard_id).spec_product_id:
            raise RuntimeError((standard_id, "changed"))
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47969:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47969:
        raise RuntimeError("sequence after")
    renamed_100 = one(db, "SEC-00880")
    renamed_1150 = one(db, "SEC-00884")
    if renamed_100.model != "AG100 v5" or renamed_100.alias != "AG100v5":
        raise RuntimeError(("alias", renamed_100.model, renamed_100.alias))
    if renamed_1150.model != "AG1150 v5" or renamed_1150.alias != "AG1150v5":
        raise RuntimeError(("alias", renamed_1150.model, renamed_1150.alias))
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
    if detail.cell(851, 2).value != "SEC-00901" or detail.cell(852, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(195, 2).value != 851:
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
    next_id = 47967
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        if written:
            summary_text = "；".join(f"{name} {value}" for _, name, value in row["fields"][:4])
            new_spec_ids.append(next_id)
            next_id += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            row["confidence"], row["source_type"], row["source_name"],
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 852 + offset, col, value)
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
    _put(summary, 196, 1, "第十八批 50 条")
    _put(summary, 197, 1, "窗口 SEC-00902 到 SEC-00951。")
    _put(summary, 198, 1, "完全匹配")
    _put(summary, 198, 2, counts["完全匹配"])
    _put(summary, 199, 1, "系列级参数")
    _put(summary, 199, 2, counts["系列级参数"])
    _put(summary, 200, 1, "三方")
    _put(summary, 200, 2, counts["三方"])
    _put(summary, 201, 1, "仍未找到")
    _put(summary, 201, 2, counts["仍未找到"])
    _put(summary, 202, 1, "待核")
    _put(summary, 202, 2, counts["待核"])
    _put(summary, 203, 1, "并入别名")
    _put(summary, 203, 2, counts["并入别名"])
    _put(summary, 204, 1, "改名")
    _put(summary, 204, 2, counts["写法偏差改名"])
    _put(summary, 205, 1, "新规格号")
    _put(summary, 205, 2, "47967-47969")
    _put(summary, 206, 1, "明细结束行")
    _put(summary, 206, 2, 901)
    if detail.cell(901, 2).value != "SEC-00951" or detail.cell(902, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-00951":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00929":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 901, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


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

"""安全库第十九批 50 条补采。窗口 SEC-00952 到 SEC-01001。"""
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
WANTED = [f"SEC-{n:05d}" for n in range(952, 1002)]
WRITE_IDS = ["SEC-00954", "SEC-00959", "SEC-00960", "SEC-00968", "SEC-00969", "SEC-00973", "SEC-00981"]
NEW_SPEC_IDS = [47970, 47971, 47972, 47973, 47974, 47975, 47976]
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


def official(standard_id, brand, model, url, source_name, fields, basis, disposition, pdf=None):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": disposition, "new_model": model, "alias": None,
        "url": url, "pdf": pdf, "fields": fields, "basis": basis,
        "confidence": None, "source_type": "官网", "source_name": source_name,
    }


ROWS_DATA = [('pending',
  'SEC-00952',
  '技腾/GETCK',
  'GF6000-E1200L',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表列出 GF6000-E800、E1000、E1600、E2000、E2600、E6200、E6400，没有写出 '
  'GF6000-E1200L。采购成交页写出该型号和价格，采购页不能当规格写入。没有并进上一批待核的 GF6000-E1200。'),
 ('pending',
  'SEC-00953',
  '技腾/GETCK',
  'GF6000-E1400',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表没有写出 GF6000-E1400。采购成交页写出该型号和价格，采购页不能当规格写入。相近 GF6000 系列页不能确认是同一产品。'),
 ('official',
  'SEC-00954',
  '技腾/GETCK',
  'GF6000-E1600',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [('硬件规格', '产品型号', 'GF6000-E1600'),
   ('硬件规格', '固定接口', '4GE(Combo)+\n10GE(电)'),
   ('硬件规格', 'Console口', '1*(RS232 RJ45)'),
   ('硬件规格', '扩展插槽', '1TF卡扩展'),
   ('硬件规格', '吞吐量', '4Gbps'),
   ('硬件规格', '并发连接数', '120w'),
   ('硬件规格', '外形尺寸(mm)', '440*44*263'),
   ('硬件规格', '最大功率(W)', '25'),
   ('硬件规格', '最大输入电流', '1A'),
   ('硬件规格', '最大输入电压', '100~240V AC'),
   ('硬件规格', '电源1+1备份', '无'),
   ('基础网络功能', '基础网络功能', '支持透明、路由、混合模式'),
   ('基础网络功能', '基础网络功能 2', '支持源NAT、目的NAT、端口NAT、静态NAT'),
   ('基础网络功能', '基础网络功能 3', '支持Vlan、VRF、链路聚合'),
   ('基础网络功能', '基础网络功能 4', '支持DHCP server和DHCP Relay、DNS sever和静态DNS'),
   ('基础网络功能', '基础网络功能 5', '支持静态路由、策略路由、ISP路由、支持基于应用的路由'),
   ('基础网络功能', '基础网络功能 6', '支持动态路由RIP、OSPF'),
   ('防火墙', '防火墙', '支持基于用户、应用、源目的接口、源目的IP、服务和时间的八元组一体化策略'),
   ('防火墙', '防火墙 2', '支持基于策略的长连接，支持策略命中次数统计和清零'),
   ('防火墙', '防火墙 3', '支持会话统计、监控、临时阻断和全局会话限制'),
   ('安全防护', '安全防护', '支持IP-MAC绑定、ARP欺骗防护和ARP Flood攻击防护'),
   ('安全防护', '安全防护 2', '支持异常包攻击防护，包括：Ping of Death、Land-Base、Tear Drop、TCP Flag Winnuke、Smurf、Jolt2等'),
   ('安全防护', '安全防护 3', '支持端口扫描防护和IP扫描防护'),
   ('安全防护', '安全防护 4', '支持基于接口和IP的SYNFlood、UDPFlood、ICMPFlood、DNSFlood攻击防护'),
   ('VPN特性', 'VPN特性', '支持各种标准的IPSecVPN协议及部署方式'),
   ('VPN特性', 'VPN特性 2', '支持SSLVPN、GETCKE VPN'),
   ('病毒防护', '病毒防护', '支持基于HTTP\\FTP\\SMTP\\POP3\\IMAP协议的病毒过滤'),
   ('病毒防护', '病毒防护 2', '支持最大20层的压缩文件查毒，支持禁止特定文件类型通过'),
   ('病毒防护', '病毒防护 3', '支持病毒库手动和自动更新'),
   ('病毒防护', '病毒防护 4', '支持恶意URL过滤'),
   ('入侵检测与防御', '入侵检测与防御', '支持对蠕虫、木马后门、网络钓鱼等的安全防护，支持协议自动识别'),
   ('入侵检测与防御', '入侵检测与防御 2', '支持超过3000种预定义的攻击特征，特征库可自动和手动更新'),
   ('上网行为管理', '上网行为管理', '支持对IM软件登陆和收发消息的控制'),
   ('上网行为管理', '上网行为管理 2', '支持对P2P、流媒体等影响工作效率的软件控制'),
   ('上网行为管理', '上网行为管理 3', '支持网络游戏、股票行情和交易等行为控制'),
   ('上网行为管理', '上网行为管理 4', '支持电子邮件收发、附件大小过滤'),
   ('上网行为管理', '上网行为管理 5', '支持URL分类过滤、自定义URL过滤'),
   ('用户管理', '用户管理', '支持防火墙本地用户认证、准的Radius、LDAP等第三方用户认证'),
   ('用户管理', '用户管理 2', '支持微信用户认证和短信网关'),
   ('用户管理', '用户管理 3', '支持用户在线监控和超时管理，支持集中用户策略管理'),
   ('流量管理', '流量管理', '支持基于通道、接口、用户、应用的多级嵌套的带宽管理'),
   ('流量管理', '流量管理 2', '支持带宽优先级管理，支持每IP限速和排除策略'),
   ('流量管理', '流量管理 3', '支持最大带宽限制、最小带宽保证和弹性带宽'),
   ('可视化呈现', '可视化呈现', '支持实时的CPU、内存、接口流量等设备健康统计'),
   ('可视化呈现', '可视化呈现 2', '支持饼图、柱图、趋势图等多种方式展现用户和应用的流量统计'),
   ('可视化呈现', '可视化呈现 3', '支持用户和应用排名的实时展现，可对系统事件和安全风险的实时告警'),
   ('系统管理', '系统管理', '支持系统管理员和只读管理员，支持管理员唯一性检查、超时管理'),
   ('系统管理', '系统管理 2', '支持系统时间手动设定和NTP同步'),
   ('系统管理', '系统管理 3', '支持双系统配置文件备份，支持系统文件手动升级'),
   ('系统管理', '系统管理 4', '支持SNMPv1/v2/v3'),
   ('系统管理', '系统管理 5', '支持主备、主主两种模式的双机热备，支持接口状态同步和接口状态探测'),
   ('订购信息', '订购信息', 'Getck GF6000-E1600 下一代防火墙，标配10个千兆电口+4个千兆Combo接口，1U标准机架，标配单电源；'),
   ('订购信息', '机箱高度', '1U标准机架')],
  '官网存档下一代防火墙系列页系列表写出 GF6000-E1600。只抄该型号列、通栏行和该型号订购信息。订购信息写明 1U标准机架，机箱高度按原文写入规格正文。没有并进 GF6000-E1600B 或 '
  'GF6000-E1600L。采购商城 GF6000-E800 参数没有写入本条。'),
 ('pending',
  'SEC-00955',
  '技腾/GETCK',
  'GF6000-E1600B',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表写出 GF6000-E1600，没有写出 GF6000-E1600B。带 B 后缀，没有并进 GF6000-E1600 或 GF6000-E1600L。采购中标页写出该型号和价格，采购页不能当规格写入。'),
 ('pending',
  'SEC-00956',
  '技腾/GETCK',
  'GF6000-E1600L',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表写出 GF6000-E1600，没有写出 GF6000-E1600L。带 L 后缀，没有并进 GF6000-E1600 或 GF6000-E1600B。采购成交页写出该型号和价格，采购页不能当规格写入。'),
 ('pending',
  'SEC-00957',
  '技腾/GETCK',
  'GF6000-E1700',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙、入侵防御、应用安全网关和统一威胁系列页都没有写出 GF6000-E1700。相近 GF6000 系列页不能确认是同一产品。没有并进其他 GF6000 型号。'),
 ('pending',
  'SEC-00958',
  '技腾/GETCK',
  'GF6000-E1800',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙、入侵防御、应用安全网关和统一威胁系列页都没有写出 GF6000-E1800。相近 GF6000 系列页不能确认是同一产品。没有并进其他 GF6000 型号。'),
 ('official',
  'SEC-00959',
  '技腾/GETCK',
  'GF6000-E2000',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [('硬件规格', '产品型号', 'GF6000-E2000'),
   ('硬件规格', '固定接口', '4GE(Combo)\n+16GE(电)'),
   ('硬件规格', 'Console口', '1*(RS232 RJ45)'),
   ('硬件规格', '扩展插槽', '无'),
   ('硬件规格', '吞吐量', '6/8Gbps'),
   ('硬件规格', '并发连接数', '240w'),
   ('硬件规格', '外形尺寸(mm)', '440*44*400'),
   ('硬件规格', '最大功率(W)', '95'),
   ('硬件规格', '最大输入电流', '1.2A'),
   ('硬件规格', '最大输入电压', '100~240V AC'),
   ('硬件规格', '电源1+1备份', '√'),
   ('基础网络功能', '基础网络功能', '支持透明、路由、混合模式'),
   ('基础网络功能', '基础网络功能 2', '支持源NAT、目的NAT、端口NAT、静态NAT'),
   ('基础网络功能', '基础网络功能 3', '支持Vlan、VRF、链路聚合'),
   ('基础网络功能', '基础网络功能 4', '支持DHCP server和DHCP Relay、DNS sever和静态DNS'),
   ('基础网络功能', '基础网络功能 5', '支持静态路由、策略路由、ISP路由、支持基于应用的路由'),
   ('基础网络功能', '基础网络功能 6', '支持动态路由RIP、OSPF'),
   ('防火墙', '防火墙', '支持基于用户、应用、源目的接口、源目的IP、服务和时间的八元组一体化策略'),
   ('防火墙', '防火墙 2', '支持基于策略的长连接，支持策略命中次数统计和清零'),
   ('防火墙', '防火墙 3', '支持会话统计、监控、临时阻断和全局会话限制'),
   ('安全防护', '安全防护', '支持IP-MAC绑定、ARP欺骗防护和ARP Flood攻击防护'),
   ('安全防护', '安全防护 2', '支持异常包攻击防护，包括：Ping of Death、Land-Base、Tear Drop、TCP Flag Winnuke、Smurf、Jolt2等'),
   ('安全防护', '安全防护 3', '支持端口扫描防护和IP扫描防护'),
   ('安全防护', '安全防护 4', '支持基于接口和IP的SYNFlood、UDPFlood、ICMPFlood、DNSFlood攻击防护'),
   ('VPN特性', 'VPN特性', '支持各种标准的IPSecVPN协议及部署方式'),
   ('VPN特性', 'VPN特性 2', '支持SSLVPN、GETCKE VPN'),
   ('病毒防护', '病毒防护', '支持基于HTTP\\FTP\\SMTP\\POP3\\IMAP协议的病毒过滤'),
   ('病毒防护', '病毒防护 2', '支持最大20层的压缩文件查毒，支持禁止特定文件类型通过'),
   ('病毒防护', '病毒防护 3', '支持病毒库手动和自动更新'),
   ('病毒防护', '病毒防护 4', '支持恶意URL过滤'),
   ('入侵检测与防御', '入侵检测与防御', '支持对蠕虫、木马后门、网络钓鱼等的安全防护，支持协议自动识别'),
   ('入侵检测与防御', '入侵检测与防御 2', '支持超过3000种预定义的攻击特征，特征库可自动和手动更新'),
   ('上网行为管理', '上网行为管理', '支持对IM软件登陆和收发消息的控制'),
   ('上网行为管理', '上网行为管理 2', '支持对P2P、流媒体等影响工作效率的软件控制'),
   ('上网行为管理', '上网行为管理 3', '支持网络游戏、股票行情和交易等行为控制'),
   ('上网行为管理', '上网行为管理 4', '支持电子邮件收发、附件大小过滤'),
   ('上网行为管理', '上网行为管理 5', '支持URL分类过滤、自定义URL过滤'),
   ('用户管理', '用户管理', '支持防火墙本地用户认证、准的Radius、LDAP等第三方用户认证'),
   ('用户管理', '用户管理 2', '支持微信用户认证和短信网关'),
   ('用户管理', '用户管理 3', '支持用户在线监控和超时管理，支持集中用户策略管理'),
   ('流量管理', '流量管理', '支持基于通道、接口、用户、应用的多级嵌套的带宽管理'),
   ('流量管理', '流量管理 2', '支持带宽优先级管理，支持每IP限速和排除策略'),
   ('流量管理', '流量管理 3', '支持最大带宽限制、最小带宽保证和弹性带宽'),
   ('可视化呈现', '可视化呈现', '支持实时的CPU、内存、接口流量等设备健康统计'),
   ('可视化呈现', '可视化呈现 2', '支持饼图、柱图、趋势图等多种方式展现用户和应用的流量统计'),
   ('可视化呈现', '可视化呈现 3', '支持用户和应用排名的实时展现，可对系统事件和安全风险的实时告警'),
   ('系统管理', '系统管理', '支持系统管理员和只读管理员，支持管理员唯一性检查、超时管理'),
   ('系统管理', '系统管理 2', '支持系统时间手动设定和NTP同步'),
   ('系统管理', '系统管理 3', '支持双系统配置文件备份，支持系统文件手动升级'),
   ('系统管理', '系统管理 4', '支持SNMPv1/v2/v3'),
   ('系统管理', '系统管理 5', '支持主备、主主两种模式的双机热备，支持接口状态同步和接口状态探测'),
   ('订购信息', '订购信息', 'Getck GF6000-E2000 下一代防火墙，标配16个千兆电口+4个千兆Combo接口，1U标准机架，标配冗余电源；'),
   ('订购信息', '机箱高度', '1U标准机架')],
  '官网存档下一代防火墙系列页系列表写出 GF6000-E2000。只抄该型号列、通栏行和该型号订购信息。吞吐量原文 6/8Gbps 按原文保留。订购信息写明 1U标准机架。没有并进其他 GF6000 型号。'),
 ('official',
  'SEC-00960',
  '技腾/GETCK',
  'GF6000-E2600',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [('硬件规格', '产品型号', 'GF6000-E2600'),
   ('硬件规格', '固定接口', '4GE(Combo)\n+16GE(电)'),
   ('硬件规格', 'Console口', '1*(RS232 RJ45)'),
   ('硬件规格', '扩展插槽', '无'),
   ('硬件规格', '吞吐量', '10Gbps'),
   ('硬件规格', '并发连接数', '320w'),
   ('硬件规格', '外形尺寸(mm)', '440*44*400'),
   ('硬件规格', '最大功率(W)', '95'),
   ('硬件规格', '最大输入电流', '1.2A'),
   ('硬件规格', '最大输入电压', '100~240V AC'),
   ('硬件规格', '电源1+1备份', '√'),
   ('基础网络功能', '基础网络功能', '支持透明、路由、混合模式'),
   ('基础网络功能', '基础网络功能 2', '支持源NAT、目的NAT、端口NAT、静态NAT'),
   ('基础网络功能', '基础网络功能 3', '支持Vlan、VRF、链路聚合'),
   ('基础网络功能', '基础网络功能 4', '支持DHCP server和DHCP Relay、DNS sever和静态DNS'),
   ('基础网络功能', '基础网络功能 5', '支持静态路由、策略路由、ISP路由、支持基于应用的路由'),
   ('基础网络功能', '基础网络功能 6', '支持动态路由RIP、OSPF'),
   ('防火墙', '防火墙', '支持基于用户、应用、源目的接口、源目的IP、服务和时间的八元组一体化策略'),
   ('防火墙', '防火墙 2', '支持基于策略的长连接，支持策略命中次数统计和清零'),
   ('防火墙', '防火墙 3', '支持会话统计、监控、临时阻断和全局会话限制'),
   ('安全防护', '安全防护', '支持IP-MAC绑定、ARP欺骗防护和ARP Flood攻击防护'),
   ('安全防护', '安全防护 2', '支持异常包攻击防护，包括：Ping of Death、Land-Base、Tear Drop、TCP Flag Winnuke、Smurf、Jolt2等'),
   ('安全防护', '安全防护 3', '支持端口扫描防护和IP扫描防护'),
   ('安全防护', '安全防护 4', '支持基于接口和IP的SYNFlood、UDPFlood、ICMPFlood、DNSFlood攻击防护'),
   ('VPN特性', 'VPN特性', '支持各种标准的IPSecVPN协议及部署方式'),
   ('VPN特性', 'VPN特性 2', '支持SSLVPN、GETCKE VPN'),
   ('病毒防护', '病毒防护', '支持基于HTTP\\FTP\\SMTP\\POP3\\IMAP协议的病毒过滤'),
   ('病毒防护', '病毒防护 2', '支持最大20层的压缩文件查毒，支持禁止特定文件类型通过'),
   ('病毒防护', '病毒防护 3', '支持病毒库手动和自动更新'),
   ('病毒防护', '病毒防护 4', '支持恶意URL过滤'),
   ('入侵检测与防御', '入侵检测与防御', '支持对蠕虫、木马后门、网络钓鱼等的安全防护，支持协议自动识别'),
   ('入侵检测与防御', '入侵检测与防御 2', '支持超过3000种预定义的攻击特征，特征库可自动和手动更新'),
   ('上网行为管理', '上网行为管理', '支持对IM软件登陆和收发消息的控制'),
   ('上网行为管理', '上网行为管理 2', '支持对P2P、流媒体等影响工作效率的软件控制'),
   ('上网行为管理', '上网行为管理 3', '支持网络游戏、股票行情和交易等行为控制'),
   ('上网行为管理', '上网行为管理 4', '支持电子邮件收发、附件大小过滤'),
   ('上网行为管理', '上网行为管理 5', '支持URL分类过滤、自定义URL过滤'),
   ('用户管理', '用户管理', '支持防火墙本地用户认证、准的Radius、LDAP等第三方用户认证'),
   ('用户管理', '用户管理 2', '支持微信用户认证和短信网关'),
   ('用户管理', '用户管理 3', '支持用户在线监控和超时管理，支持集中用户策略管理'),
   ('流量管理', '流量管理', '支持基于通道、接口、用户、应用的多级嵌套的带宽管理'),
   ('流量管理', '流量管理 2', '支持带宽优先级管理，支持每IP限速和排除策略'),
   ('流量管理', '流量管理 3', '支持最大带宽限制、最小带宽保证和弹性带宽'),
   ('可视化呈现', '可视化呈现', '支持实时的CPU、内存、接口流量等设备健康统计'),
   ('可视化呈现', '可视化呈现 2', '支持饼图、柱图、趋势图等多种方式展现用户和应用的流量统计'),
   ('可视化呈现', '可视化呈现 3', '支持用户和应用排名的实时展现，可对系统事件和安全风险的实时告警'),
   ('系统管理', '系统管理', '支持系统管理员和只读管理员，支持管理员唯一性检查、超时管理'),
   ('系统管理', '系统管理 2', '支持系统时间手动设定和NTP同步'),
   ('系统管理', '系统管理 3', '支持双系统配置文件备份，支持系统文件手动升级'),
   ('系统管理', '系统管理 4', '支持SNMPv1/v2/v3'),
   ('系统管理', '系统管理 5', '支持主备、主主两种模式的双机热备，支持接口状态同步和接口状态探测'),
   ('订购信息', '订购信息', 'Getck GF6000-E2600 下一代防火墙，标配16个千兆电口+4个千兆Combo接口，1U标准机架，标配冗余电源；'),
   ('订购信息', '机箱高度', '1U标准机架')],
  '官网存档下一代防火墙系列页系列表写出 GF6000-E2600。只抄该型号列、通栏行和该型号订购信息。订购信息写明 1U标准机架。没有并进其他 GF6000 型号。'),
 ('pending',
  'SEC-00961',
  '技腾/GETCK',
  'GF6000-E3600',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表没有写出 GF6000-E3600。采购成交页写出该型号和价格，采购页不能当规格写入。相近 GF6000 系列页不能确认是同一产品。'),
 ('pending',
  'SEC-00962',
  '技腾/GETCK',
  'GF6000-E3620',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表没有写出 GF6000-E3620。采购成交页写出的是 GF6000-E3620L，带 L 后缀，不能确认是同一产品。没有并进 GF6000-E3620L。'),
 ('pending',
  'SEC-00963',
  '技腾/GETCK',
  'GF6000-E3620L',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表没有写出 GF6000-E3620L。带 L 后缀，没有并进 GF6000-E3620。采购成交页写出该型号和价格，采购页不能当规格写入。'),
 ('pending',
  'SEC-00964',
  '技腾/GETCK',
  'GF6000-E6450',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表没有写出 GF6000-E6450。采购成交页写出该型号和价格，采购页不能当规格写入。没有并进 GF6000-E6450L。'),
 ('pending',
  'SEC-00965',
  '技腾/GETCK',
  'GF6000-E6450L',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表没有写出 GF6000-E6450L。带 L 后缀，没有并进 GF6000-E6450。采购成交页写出该型号和价格，采购页不能当规格写入。'),
 ('pending',
  'SEC-00966',
  '技腾/GETCK',
  'GF6000-E6650',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表没有写出 GF6000-E6650。采购成交页写出该型号和价格，采购页不能当规格写入。没有并进 GF6000-E6650L。'),
 ('pending',
  'SEC-00967',
  '技腾/GETCK',
  'GF6000-E6650L',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [],
  '官网存档下一代防火墙系列表没有写出 GF6000-E6650L。带 L 后缀，没有并进 GF6000-E6650。采购成交页写出该型号和价格，采购页不能当规格写入。'),
 ('official',
  'SEC-00968',
  '技腾/GETCK',
  'GF6000-E800',
  'https://web.archive.org/web/20190221210848/http://www.getck.com/product/2016/70.html',
  [('硬件规格', '产品型号', 'GF6000-E800'),
   ('硬件规格', '固定接口', '1SFP+10\nGE(电)'),
   ('硬件规格', 'Console口', '1*(RS232 RJ45)'),
   ('硬件规格', '扩展插槽', '1TF卡扩展'),
   ('硬件规格', '吞吐量', '1Gbps'),
   ('硬件规格', '并发连接数', '60w'),
   ('硬件规格', '外形尺寸(mm)', '320*44*205'),
   ('硬件规格', '最大功率(W)', '25'),
   ('硬件规格', '最大输入电流', '1A'),
   ('硬件规格', '最大输入电压', '100~240V AC'),
   ('硬件规格', '电源1+1备份', '无'),
   ('基础网络功能', '基础网络功能', '支持透明、路由、混合模式'),
   ('基础网络功能', '基础网络功能 2', '支持源NAT、目的NAT、端口NAT、静态NAT'),
   ('基础网络功能', '基础网络功能 3', '支持Vlan、VRF、链路聚合'),
   ('基础网络功能', '基础网络功能 4', '支持DHCP server和DHCP Relay、DNS sever和静态DNS'),
   ('基础网络功能', '基础网络功能 5', '支持静态路由、策略路由、ISP路由、支持基于应用的路由'),
   ('基础网络功能', '基础网络功能 6', '支持动态路由RIP、OSPF'),
   ('防火墙', '防火墙', '支持基于用户、应用、源目的接口、源目的IP、服务和时间的八元组一体化策略'),
   ('防火墙', '防火墙 2', '支持基于策略的长连接，支持策略命中次数统计和清零'),
   ('防火墙', '防火墙 3', '支持会话统计、监控、临时阻断和全局会话限制'),
   ('安全防护', '安全防护', '支持IP-MAC绑定、ARP欺骗防护和ARP Flood攻击防护'),
   ('安全防护', '安全防护 2', '支持异常包攻击防护，包括：Ping of Death、Land-Base、Tear Drop、TCP Flag Winnuke、Smurf、Jolt2等'),
   ('安全防护', '安全防护 3', '支持端口扫描防护和IP扫描防护'),
   ('安全防护', '安全防护 4', '支持基于接口和IP的SYNFlood、UDPFlood、ICMPFlood、DNSFlood攻击防护'),
   ('VPN特性', 'VPN特性', '支持各种标准的IPSecVPN协议及部署方式'),
   ('VPN特性', 'VPN特性 2', '支持SSLVPN、GETCKE VPN'),
   ('病毒防护', '病毒防护', '支持基于HTTP\\FTP\\SMTP\\POP3\\IMAP协议的病毒过滤'),
   ('病毒防护', '病毒防护 2', '支持最大20层的压缩文件查毒，支持禁止特定文件类型通过'),
   ('病毒防护', '病毒防护 3', '支持病毒库手动和自动更新'),
   ('病毒防护', '病毒防护 4', '支持恶意URL过滤'),
   ('入侵检测与防御', '入侵检测与防御', '支持对蠕虫、木马后门、网络钓鱼等的安全防护，支持协议自动识别'),
   ('入侵检测与防御', '入侵检测与防御 2', '支持超过3000种预定义的攻击特征，特征库可自动和手动更新'),
   ('上网行为管理', '上网行为管理', '支持对IM软件登陆和收发消息的控制'),
   ('上网行为管理', '上网行为管理 2', '支持对P2P、流媒体等影响工作效率的软件控制'),
   ('上网行为管理', '上网行为管理 3', '支持网络游戏、股票行情和交易等行为控制'),
   ('上网行为管理', '上网行为管理 4', '支持电子邮件收发、附件大小过滤'),
   ('上网行为管理', '上网行为管理 5', '支持URL分类过滤、自定义URL过滤'),
   ('用户管理', '用户管理', '支持防火墙本地用户认证、准的Radius、LDAP等第三方用户认证'),
   ('用户管理', '用户管理 2', '支持微信用户认证和短信网关'),
   ('用户管理', '用户管理 3', '支持用户在线监控和超时管理，支持集中用户策略管理'),
   ('流量管理', '流量管理', '支持基于通道、接口、用户、应用的多级嵌套的带宽管理'),
   ('流量管理', '流量管理 2', '支持带宽优先级管理，支持每IP限速和排除策略'),
   ('流量管理', '流量管理 3', '支持最大带宽限制、最小带宽保证和弹性带宽'),
   ('可视化呈现', '可视化呈现', '支持实时的CPU、内存、接口流量等设备健康统计'),
   ('可视化呈现', '可视化呈现 2', '支持饼图、柱图、趋势图等多种方式展现用户和应用的流量统计'),
   ('可视化呈现', '可视化呈现 3', '支持用户和应用排名的实时展现，可对系统事件和安全风险的实时告警'),
   ('系统管理', '系统管理', '支持系统管理员和只读管理员，支持管理员唯一性检查、超时管理'),
   ('系统管理', '系统管理 2', '支持系统时间手动设定和NTP同步'),
   ('系统管理', '系统管理 3', '支持双系统配置文件备份，支持系统文件手动升级'),
   ('系统管理', '系统管理 4', '支持SNMPv1/v2/v3'),
   ('系统管理', '系统管理 5', '支持主备、主主两种模式的双机热备，支持接口状态同步和接口状态探测'),
   ('订购信息', '订购信息', 'Getck GF6000-E800 下一代防火墙，标配10个千兆电口+1个千兆SFP，1U高度；'),
   ('订购信息', '机箱高度', '1U高度')],
  '官网存档下一代防火墙系列页系列表写出 GF6000-E800。只抄该型号列、通栏行和该型号订购信息。订购信息写明 1U高度。采购商城页上的 GF6000-E800 参数没有写入，也没有抄到其他型号。没有并进其他 GF6000。'),
 ('official',
  'SEC-00969',
  '技腾/GETCK',
  'GF6000-P1000',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [('硬件规格', '产品型号', 'GF6000-P1000'),
   ('硬件规格', '固定接口', '2Combo+10\nGE(电)'),
   ('硬件规格', 'Console口', '1*(RS232 RJ45)'),
   ('硬件规格', '扩展插槽', '无'),
   ('硬件规格', '吞吐量', '2Gbps'),
   ('硬件规格', '并发连接数', '80w'),
   ('硬件规格', '外形尺寸(mm)', '440*44*400'),
   ('硬件规格', '最大功率(W)', '25'),
   ('硬件规格', '最大输入电流', '1A'),
   ('硬件规格', '最大输入电压', '100~240V AC'),
   ('硬件规格', '电源1+1备份', '无'),
   ('基础网络功能', '基础网络功能', '支持透明、路由、混合模式'),
   ('基础网络功能', '基础网络功能 2', '支持源NAT、目的NAT、端口NAT、静态NAT'),
   ('基础网络功能', '基础网络功能 3', '支持Vlan、VRF、链路聚合'),
   ('基础网络功能', '基础网络功能 4', '支持DHCP server和DHCP Relay、DNS sever和静态DNS'),
   ('基础网络功能', '基础网络功能 5', '支持静态路由、策略路由、ISP路由、支持基于应用的路由'),
   ('基础网络功能', '基础网络功能 6', '支持动态路由RIP、OSPF'),
   ('防火墙', '防火墙', '支持基于用户、应用、源目的接口、源目的IP、服务和时间的八元组一体化策略'),
   ('防火墙', '防火墙 2', '支持基于策略的长连接，支持策略命中次数统计和清零'),
   ('防火墙', '防火墙 3', '支持会话统计、监控、临时阻断和全局会话限制'),
   ('安全防护', '安全防护', '支持IP-MAC绑定、ARP欺骗防护和ARP Flood攻击防护'),
   ('安全防护', '安全防护 2', '支持异常包攻击防护，包括：Ping of Death、Land-Base、Tear Drop、TCP Flag Winnuke、Smurf、Jolt2等'),
   ('安全防护', '安全防护 3', '支持端口扫描防护和IP扫描防护'),
   ('安全防护', '安全防护 4', '支持基于接口和IP的SYNFlood、UDPFlood、ICMPFlood、DNSFlood攻击防护'),
   ('VPN特性', 'VPN特性', '支持各种标准的IPSecVPN协议及部署方式'),
   ('VPN特性', 'VPN特性 2', '支持SSLVPN、GETCKE VPN'),
   ('病毒防护', '病毒防护', '支持基于HTTP\\FTP\\SMTP\\POP3\\IMAP协议的病毒过滤'),
   ('病毒防护', '病毒防护 2', '支持最大20层的压缩文件查毒，支持禁止特定文件类型通过'),
   ('病毒防护', '病毒防护 3', '支持病毒库手动和自动更新'),
   ('病毒防护', '病毒防护 4', '支持恶意URL过滤'),
   ('入侵检测与防御', '入侵检测与防御', '支持对蠕虫、木马后门、网络钓鱼等的安全防护，支持协议自动识别'),
   ('入侵检测与防御', '入侵检测与防御 2', '支持超过3000种预定义的攻击特征，特征库可自动和手动更新'),
   ('上网行为管理', '上网行为管理', '支持对IM软件登陆和收发消息的控制'),
   ('上网行为管理', '上网行为管理 2', '支持对P2P、流媒体等影响工作效率的软件控制'),
   ('上网行为管理', '上网行为管理 3', '支持网络游戏、股票行情和交易等行为控制'),
   ('上网行为管理', '上网行为管理 4', '支持电子邮件收发、附件大小过滤'),
   ('上网行为管理', '上网行为管理 5', '支持URL分类过滤、自定义URL过滤'),
   ('用户管理', '用户管理', '支持防火墙本地用户认证、准的Radius、LDAP等第三方用户认证'),
   ('用户管理', '用户管理 2', '支持微信用户认证和短信网关'),
   ('用户管理', '用户管理 3', '支持用户在线监控和超时管理，支持集中用户策略管理'),
   ('流量管理', '流量管理', '支持基于通道、接口、用户、应用的多级嵌套的带宽管理'),
   ('流量管理', '流量管理 2', '支持带宽优先级管理，支持每IP限速和排除策略'),
   ('流量管理', '流量管理 3', '支持最大带宽限制、最小带宽保证和弹性带宽'),
   ('可视化呈现', '可视化呈现', '支持实时的CPU、内存、接口流量等设备健康统计'),
   ('可视化呈现', '可视化呈现 2', '支持饼图、柱图、趋势图等多种方式展现用户和应用的流量统计'),
   ('可视化呈现', '可视化呈现 3', '支持用户和应用排名的实时展现，可对系统事件和安全风险的实时告警'),
   ('系统管理', '系统管理', '支持系统管理员和只读管理员，支持管理员唯一性检查、超时管理'),
   ('系统管理', '系统管理 2', '支持系统时间手动设定和NTP同步'),
   ('系统管理', '系统管理 3', '支持双系统配置文件备份，支持系统文件手动升级'),
   ('系统管理', '系统管理 4', '支持SNMPv1/v2/v3'),
   ('系统管理', '系统管理 5', '支持主备、主主两种模式的双机热备，支持接口状态同步和接口状态探测'),
   ('订购信息', '订购信息', 'Getck GF6000-P1000 入侵防御系统，标配10个千兆电口+2个千兆Combo接口，1U标准机架，标配单电源；'),
   ('订购信息', '机箱高度', '1U标准机架')],
  '官网存档入侵防御系列页系列表写出 GF6000-P1000。只抄该型号列、通栏行和该型号订购信息。订购信息写明 1U标准机架。没有并进 GF6000-P1000H。'),
 ('pending',
  'SEC-00970',
  '技腾/GETCK',
  'GF6000-P1000H',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表写出 GF6000-P1000，没有写出 GF6000-P1000H。带 H 后缀，没有并进 GF6000-P1000。采购成交页写出该型号和价格，采购页不能当规格写入。'),
 ('pending',
  'SEC-00971',
  '技腾/GETCK',
  'GF6000-P1200',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表列出 GF6000-P800、P1000、P1600、P2000、P2600、P6200、P6400，没有写出 GF6000-P1200。相近 GF6000 系列页不能确认是同一产品。'),
 ('pending',
  'SEC-00972',
  '技腾/GETCK',
  'GF6000-P1400',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表没有写出 GF6000-P1400。相近 GF6000 系列页不能确认是同一产品。没有并进其他 GF6000 型号。'),
 ('official',
  'SEC-00973',
  '技腾/GETCK',
  'GF6000-P1600',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [('硬件规格', '产品型号', 'GF6000-P1600'),
   ('硬件规格', '固定接口', '4GE(Combo)+\n10GE(电)'),
   ('硬件规格', 'Console口', '1*(RS232 RJ45)'),
   ('硬件规格', '扩展插槽', '1TF卡扩展'),
   ('硬件规格', '吞吐量', '4Gbps'),
   ('硬件规格', '并发连接数', '120w'),
   ('硬件规格', '外形尺寸(mm)', '440*44*263'),
   ('硬件规格', '最大功率(W)', '25'),
   ('硬件规格', '最大输入电流', '1A'),
   ('硬件规格', '最大输入电压', '100~240V AC'),
   ('硬件规格', '电源1+1备份', '无'),
   ('基础网络功能', '基础网络功能', '支持透明、路由、混合模式'),
   ('基础网络功能', '基础网络功能 2', '支持源NAT、目的NAT、端口NAT、静态NAT'),
   ('基础网络功能', '基础网络功能 3', '支持Vlan、VRF、链路聚合'),
   ('基础网络功能', '基础网络功能 4', '支持DHCP server和DHCP Relay、DNS sever和静态DNS'),
   ('基础网络功能', '基础网络功能 5', '支持静态路由、策略路由、ISP路由、支持基于应用的路由'),
   ('基础网络功能', '基础网络功能 6', '支持动态路由RIP、OSPF'),
   ('防火墙', '防火墙', '支持基于用户、应用、源目的接口、源目的IP、服务和时间的八元组一体化策略'),
   ('防火墙', '防火墙 2', '支持基于策略的长连接，支持策略命中次数统计和清零'),
   ('防火墙', '防火墙 3', '支持会话统计、监控、临时阻断和全局会话限制'),
   ('安全防护', '安全防护', '支持IP-MAC绑定、ARP欺骗防护和ARP Flood攻击防护'),
   ('安全防护', '安全防护 2', '支持异常包攻击防护，包括：Ping of Death、Land-Base、Tear Drop、TCP Flag Winnuke、Smurf、Jolt2等'),
   ('安全防护', '安全防护 3', '支持端口扫描防护和IP扫描防护'),
   ('安全防护', '安全防护 4', '支持基于接口和IP的SYNFlood、UDPFlood、ICMPFlood、DNSFlood攻击防护'),
   ('VPN特性', 'VPN特性', '支持各种标准的IPSecVPN协议及部署方式'),
   ('VPN特性', 'VPN特性 2', '支持SSLVPN、GETCKE VPN'),
   ('病毒防护', '病毒防护', '支持基于HTTP\\FTP\\SMTP\\POP3\\IMAP协议的病毒过滤'),
   ('病毒防护', '病毒防护 2', '支持最大20层的压缩文件查毒，支持禁止特定文件类型通过'),
   ('病毒防护', '病毒防护 3', '支持病毒库手动和自动更新'),
   ('病毒防护', '病毒防护 4', '支持恶意URL过滤'),
   ('入侵检测与防御', '入侵检测与防御', '支持对蠕虫、木马后门、网络钓鱼等的安全防护，支持协议自动识别'),
   ('入侵检测与防御', '入侵检测与防御 2', '支持超过3000种预定义的攻击特征，特征库可自动和手动更新'),
   ('上网行为管理', '上网行为管理', '支持对IM软件登陆和收发消息的控制'),
   ('上网行为管理', '上网行为管理 2', '支持对P2P、流媒体等影响工作效率的软件控制'),
   ('上网行为管理', '上网行为管理 3', '支持网络游戏、股票行情和交易等行为控制'),
   ('上网行为管理', '上网行为管理 4', '支持电子邮件收发、附件大小过滤'),
   ('上网行为管理', '上网行为管理 5', '支持URL分类过滤、自定义URL过滤'),
   ('用户管理', '用户管理', '支持防火墙本地用户认证、准的Radius、LDAP等第三方用户认证'),
   ('用户管理', '用户管理 2', '支持微信用户认证和短信网关'),
   ('用户管理', '用户管理 3', '支持用户在线监控和超时管理，支持集中用户策略管理'),
   ('流量管理', '流量管理', '支持基于通道、接口、用户、应用的多级嵌套的带宽管理'),
   ('流量管理', '流量管理 2', '支持带宽优先级管理，支持每IP限速和排除策略'),
   ('流量管理', '流量管理 3', '支持最大带宽限制、最小带宽保证和弹性带宽'),
   ('可视化呈现', '可视化呈现', '支持实时的CPU、内存、接口流量等设备健康统计'),
   ('可视化呈现', '可视化呈现 2', '支持饼图、柱图、趋势图等多种方式展现用户和应用的流量统计'),
   ('可视化呈现', '可视化呈现 3', '支持用户和应用排名的实时展现，可对系统事件和安全风险的实时告警'),
   ('系统管理', '系统管理', '支持系统管理员和只读管理员，支持管理员唯一性检查、超时管理'),
   ('系统管理', '系统管理 2', '支持系统时间手动设定和NTP同步'),
   ('系统管理', '系统管理 3', '支持双系统配置文件备份，支持系统文件手动升级'),
   ('系统管理', '系统管理 4', '支持SNMPv1/v2/v3'),
   ('系统管理', '系统管理 5', '支持主备、主主两种模式的双机热备，支持接口状态同步和接口状态探测'),
   ('订购信息', '订购信息', 'Getck GF6000-P1600 入侵防御系统，标配10个千兆电口+4个千兆Combo接口，1U标准机架，标配单电源；'),
   ('订购信息', '机箱高度', '1U标准机架')],
  '官网存档入侵防御系列页系列表写出 GF6000-P1600。只抄该型号列、通栏行和该型号订购信息。订购信息写明 1U标准机架。没有并进 GF6000-P1600H。'),
 ('pending',
  'SEC-00974',
  '技腾/GETCK',
  'GF6000-P1600H',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表写出 GF6000-P1600，没有写出 GF6000-P1600H。带 H 后缀，没有并进 GF6000-P1600。采购成交页写出该型号和价格，采购页不能当规格写入。'),
 ('pending',
  'SEC-00975',
  '技腾/GETCK',
  'GF6000-P1700',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表没有写出 GF6000-P1700。相近 GF6000 系列页不能确认是同一产品。没有并进其他 GF6000 型号。'),
 ('pending',
  'SEC-00976',
  '技腾/GETCK',
  'GF6000-P1800',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表没有写出 GF6000-P1800。相近 GF6000 系列页不能确认是同一产品。没有并进其他 GF6000 型号。'),
 ('pending',
  'SEC-00977',
  '技腾/GETCK',
  'GF6000-P3600',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表没有写出 GF6000-P3600。采购成交页写出的是 GF6000-P3600H，带 H 后缀，不能确认是同一产品。没有并进 GF6000-P3600H。'),
 ('pending',
  'SEC-00978',
  '技腾/GETCK',
  'GF6000-P3600H',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表没有写出 GF6000-P3600H。带 H 后缀，没有并进 GF6000-P3600。采购成交页写出该型号和价格，采购页不能当规格写入。'),
 ('pending',
  'SEC-00979',
  '技腾/GETCK',
  'GF6000-P3620',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表没有写出 GF6000-P3620。采购成交页写出该型号和价格，采购页不能当规格写入。相近 GF6000 系列页不能确认是同一产品。'),
 ('pending',
  'SEC-00980',
  '技腾/GETCK',
  'GF6000-P6450',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [],
  '官网存档入侵防御系列表没有写出 GF6000-P6450。相近 GF6000 系列页不能确认是同一产品。没有并进其他 GF6000 型号。'),
 ('official',
  'SEC-00981',
  '技腾/GETCK',
  'GF6000-P800',
  'https://web.archive.org/web/20181013001803/http://www.getck.com/product/2016/105.html',
  [('硬件规格', '产品型号', 'GF6000-P800'),
   ('硬件规格', '固定接口', '1SFP+10\nGE(电)'),
   ('硬件规格', 'Console口', '1*(RS232 RJ45)'),
   ('硬件规格', '扩展插槽', '1TF卡扩展'),
   ('硬件规格', '吞吐量', '1Gbps'),
   ('硬件规格', '并发连接数', '60w'),
   ('硬件规格', '外形尺寸(mm)', '320*44*205'),
   ('硬件规格', '最大功率(W)', '25'),
   ('硬件规格', '最大输入电流', '1A'),
   ('硬件规格', '最大输入电压', '100~240V AC'),
   ('硬件规格', '电源1+1备份', '无'),
   ('基础网络功能', '基础网络功能', '支持透明、路由、混合模式'),
   ('基础网络功能', '基础网络功能 2', '支持源NAT、目的NAT、端口NAT、静态NAT'),
   ('基础网络功能', '基础网络功能 3', '支持Vlan、VRF、链路聚合'),
   ('基础网络功能', '基础网络功能 4', '支持DHCP server和DHCP Relay、DNS sever和静态DNS'),
   ('基础网络功能', '基础网络功能 5', '支持静态路由、策略路由、ISP路由、支持基于应用的路由'),
   ('基础网络功能', '基础网络功能 6', '支持动态路由RIP、OSPF'),
   ('防火墙', '防火墙', '支持基于用户、应用、源目的接口、源目的IP、服务和时间的八元组一体化策略'),
   ('防火墙', '防火墙 2', '支持基于策略的长连接，支持策略命中次数统计和清零'),
   ('防火墙', '防火墙 3', '支持会话统计、监控、临时阻断和全局会话限制'),
   ('安全防护', '安全防护', '支持IP-MAC绑定、ARP欺骗防护和ARP Flood攻击防护'),
   ('安全防护', '安全防护 2', '支持异常包攻击防护，包括：Ping of Death、Land-Base、Tear Drop、TCP Flag Winnuke、Smurf、Jolt2等'),
   ('安全防护', '安全防护 3', '支持端口扫描防护和IP扫描防护'),
   ('安全防护', '安全防护 4', '支持基于接口和IP的SYNFlood、UDPFlood、ICMPFlood、DNSFlood攻击防护'),
   ('VPN特性', 'VPN特性', '支持各种标准的IPSecVPN协议及部署方式'),
   ('VPN特性', 'VPN特性 2', '支持SSLVPN、GETCKE VPN'),
   ('病毒防护', '病毒防护', '支持基于HTTP\\FTP\\SMTP\\POP3\\IMAP协议的病毒过滤'),
   ('病毒防护', '病毒防护 2', '支持最大20层的压缩文件查毒，支持禁止特定文件类型通过'),
   ('病毒防护', '病毒防护 3', '支持病毒库手动和自动更新'),
   ('病毒防护', '病毒防护 4', '支持恶意URL过滤'),
   ('入侵检测与防御', '入侵检测与防御', '支持对蠕虫、木马后门、网络钓鱼等的安全防护，支持协议自动识别'),
   ('入侵检测与防御', '入侵检测与防御 2', '支持超过3000种预定义的攻击特征，特征库可自动和手动更新'),
   ('上网行为管理', '上网行为管理', '支持对IM软件登陆和收发消息的控制'),
   ('上网行为管理', '上网行为管理 2', '支持对P2P、流媒体等影响工作效率的软件控制'),
   ('上网行为管理', '上网行为管理 3', '支持网络游戏、股票行情和交易等行为控制'),
   ('上网行为管理', '上网行为管理 4', '支持电子邮件收发、附件大小过滤'),
   ('上网行为管理', '上网行为管理 5', '支持URL分类过滤、自定义URL过滤'),
   ('用户管理', '用户管理', '支持防火墙本地用户认证、准的Radius、LDAP等第三方用户认证'),
   ('用户管理', '用户管理 2', '支持微信用户认证和短信网关'),
   ('用户管理', '用户管理 3', '支持用户在线监控和超时管理，支持集中用户策略管理'),
   ('流量管理', '流量管理', '支持基于通道、接口、用户、应用的多级嵌套的带宽管理'),
   ('流量管理', '流量管理 2', '支持带宽优先级管理，支持每IP限速和排除策略'),
   ('流量管理', '流量管理 3', '支持最大带宽限制、最小带宽保证和弹性带宽'),
   ('可视化呈现', '可视化呈现', '支持实时的CPU、内存、接口流量等设备健康统计'),
   ('可视化呈现', '可视化呈现 2', '支持饼图、柱图、趋势图等多种方式展现用户和应用的流量统计'),
   ('可视化呈现', '可视化呈现 3', '支持用户和应用排名的实时展现，可对系统事件和安全风险的实时告警'),
   ('系统管理', '系统管理', '支持系统管理员和只读管理员，支持管理员唯一性检查、超时管理'),
   ('系统管理', '系统管理 2', '支持系统时间手动设定和NTP同步'),
   ('系统管理', '系统管理 3', '支持双系统配置文件备份，支持系统文件手动升级'),
   ('系统管理', '系统管理 4', '支持SNMPv1/v2/v3'),
   ('系统管理', '系统管理 5', '支持主备、主主两种模式的双机热备，支持接口状态同步和接口状态探测'),
   ('订购信息', '订购信息', 'Getck GF6000-P800 入侵防御系统，标配10个千兆电口+1个千兆SFP，1U高度；'),
   ('订购信息', '机箱高度', '1U高度')],
  '官网存档入侵防御系列页系列表写出 GF6000-P800。只抄该型号列、通栏行和该型号订购信息。订购信息写明 1U高度。没有并进其他 GF6000 型号。'),
 ('pending',
  'SEC-00982',
  '技腾/GETCK',
  'GLG2000-A1000',
  'https://www.secrss.com/articles/11162',
  [],
  '技腾官网本次没有打开到正文。打开后的官网存档防火墙、入侵防御、应用安全网关、统一威胁以及其余产品页都没有写出 GLG2000-A1000。采购成交页写出该型号和价格，采购页不能当规格写入。打开后的相近 GLG2000 '
  '页是其他厂商产品，不能确认是同一产品。没有并进 GLG2000-A3000，也没有并进 GF6000。'),
 ('pending',
  'SEC-00983',
  '技腾/GETCK',
  'GLG2000-A3000',
  'https://www.secrss.com/articles/11162',
  [],
  '技腾官网本次没有打开到正文。打开后的官网存档产品页没有写出 GLG2000-A3000。采购成交页写出该型号和价格，采购页不能当规格写入。相近页不能确认是同一产品。没有并进 GLG2000-A1000，也没有并进 GF6000。'),
 ('pending',
  'SEC-00984',
  '建恒信安/JHSEC',
  'JH-AAM-TG1000',
  'https://web.archive.org/web/2019/http://www.jhsec.com/home/chanpin/cpxx.html?id=25',
  [],
  '官网存档网络资产测绘页写出 JH-AAM，没有写出 JH-AAM-TG1000。当前官网产品文档下载链打开后是资源不存在。相近系列页不能确认是同一硬件型号。没有并进 JH-AAM-TG3000 或 JH-AAM-TG5000。'),
 ('pending',
  'SEC-00985',
  '建恒信安/JHSEC',
  'JH-AAM-TG3000',
  'https://web.archive.org/web/2019/http://www.jhsec.com/home/chanpin/cpxx.html?id=25',
  [],
  '官网存档网络资产测绘页写出 JH-AAM，没有写出 JH-AAM-TG3000。相近系列页不能确认是同一硬件型号。没有并进 JH-AAM-TG1000 或 JH-AAM-TG5000。'),
 ('pending',
  'SEC-00986',
  '建恒信安/JHSEC',
  'JH-AAM-TG5000',
  'https://web.archive.org/web/2019/http://www.jhsec.com/home/chanpin/cpxx.html?id=25',
  [],
  '官网存档网络资产测绘页写出 JH-AAM，没有写出 JH-AAM-TG5000。相近系列页不能确认是同一硬件型号。没有并进 JH-AAM-TG1000 或 JH-AAM-TG3000。'),
 ('pending',
  'SEC-00987',
  '建恒信安/JHSEC',
  'JH-BLCC-TG1000',
  'https://web.archive.org/web/2019/http://www.jhsec.com/home/chanpin/cpxx.html?id=23',
  [],
  '当前官网菜单有基线配置核查，存档页写出的是 JH-BCVS，都没有写出 JH-BLCC-TG1000。相近基线页不能确认是同一产品。没有并进 JH-BLCC-TG3000 或 JH-BLCC-TG5000。打开后的中科九衡 '
  'JH-TG1000-21 是另一厂商产品，没有抄入。'),
 ('pending',
  'SEC-00988',
  '建恒信安/JHSEC',
  'JH-BLCC-TG3000',
  'https://web.archive.org/web/2019/http://www.jhsec.com/home/chanpin/cpxx.html?id=23',
  [],
  '当前官网和存档基线页没有写出 JH-BLCC-TG3000。相近基线页不能确认是同一产品。没有并进 JH-BLCC-TG1000 或 JH-BLCC-TG5000。'),
 ('pending',
  'SEC-00989',
  '建恒信安/JHSEC',
  'JH-BLCC-TG5000',
  'https://web.archive.org/web/2019/http://www.jhsec.com/home/chanpin/cpxx.html?id=23',
  [],
  '当前官网和存档基线页没有写出 JH-BLCC-TG5000。相近基线页不能确认是同一产品。没有并进 JH-BLCC-TG1000 或 JH-BLCC-TG3000。打开后的中科九衡 JH-TG5000-21 '
  '是另一厂商产品，没有抄入。'),
 ('pending',
  'SEC-00990',
  '建恒信安/JHSEC',
  'JH-LAS21-3000',
  'https://jhsec.com/products?id=59',
  [],
  '官网日志审计分析系统页写出 JH-LAS，没有写出 JH-LAS21-3000。相近系列页不能确认是同一硬件型号。没有并进 JH-LAS-SGS 或双连字符的 JH-LAS--TG 型号。'),
 ('pending',
  'SEC-00991',
  '建恒信安/JHSEC',
  'JH-LAS-SGS',
  'https://jhsec.com/products?id=59',
  [],
  '官网日志审计分析系统页写出 JH-LAS，没有写出 JH-LAS-SGS。采购成交页写出该型号和价格，采购页不能当规格写入。没有并进 JH-LAS21-3000 或 JH-LAS--TG 型号。'),
 ('pending',
  'SEC-00992',
  '建恒信安/JHSEC',
  'JH-LAS--TG1000',
  'https://jhsec.com/products?id=59',
  [],
  '官网日志审计分析系统页写出 JH-LAS，没有写出双连字符的 JH-LAS--TG1000，也没有写出单连字符写法。没有并进单连字符写法、JH-LAS21-3000 或 JH-LAS-SGS。'),
 ('pending',
  'SEC-00993',
  '建恒信安/JHSEC',
  'JH-LAS--TG3000',
  'https://jhsec.com/products?id=59',
  [],
  '官网日志审计分析系统页写出 JH-LAS，没有写出 JH-LAS--TG3000。没有并进 JH-LAS--TG3000S。'),
 ('pending',
  'SEC-00994',
  '建恒信安/JHSEC',
  'JH-LAS--TG3000S',
  'https://jhsec.com/products?id=59',
  [],
  '官网日志审计分析系统页写出 JH-LAS，没有写出 JH-LAS--TG3000S。带 S 后缀，没有并进 JH-LAS--TG3000。'),
 ('pending',
  'SEC-00995',
  '建恒信安/JHSEC',
  'JH-LAS--TG5000',
  'https://jhsec.com/products?id=59',
  [],
  '官网日志审计分析系统页写出 JH-LAS，没有写出 JH-LAS--TG5000。没有并进其他 JH-LAS 型号。'),
 ('pending',
  'SEC-00996',
  '建恒信安/JHSEC',
  'JH-OAM21-2000',
  'https://jhsec.com/products?id=1',
  [],
  '官网运维审计与管理系统页写出 JH-OAM，没有写出 JH-OAM21-2000。相近系列页不能确认是同一硬件型号。没有并进 JH-OAM-SGS。'),
 ('pending',
  'SEC-00997',
  '建恒信安/JHSEC',
  'JH-OAM-SGS',
  'https://jhsec.com/products?id=1',
  [],
  '官网运维审计与管理系统页写出 JH-OAM，没有写出 JH-OAM-SGS。采购成交页写出该型号和价格，采购页不能当规格写入。没有并进 JH-OAM21-2000。'),
 ('pending',
  'SEC-00998',
  '建恒信安/JHSEC',
  'JH-OAM-TG1000',
  'https://jhsec.com/products?id=1',
  [],
  '官网运维审计与管理系统页写出 JH-OAM，没有写出 JH-OAM-TG1000。相近系列页不能确认是同一硬件型号。没有并进其他 JH-OAM 型号。'),
 ('pending',
  'SEC-00999',
  '建恒信安/JHSEC',
  'JH-OAM-TG3000',
  'https://jhsec.com/products?id=1',
  [],
  '官网运维审计与管理系统页写出 JH-OAM，没有写出 JH-OAM-TG3000。没有并进 JH-OAM-TG3000S。'),
 ('pending',
  'SEC-01000',
  '建恒信安/JHSEC',
  'JH-OAM-TG3000S',
  'https://jhsec.com/products?id=1',
  [],
  '官网运维审计与管理系统页写出 JH-OAM，没有写出 JH-OAM-TG3000S。带 S 后缀，没有并进 JH-OAM-TG3000。'),
 ('pending',
  'SEC-01001',
  '建恒信安/JHSEC',
  'JH-OAM-TG5000',
  'https://jhsec.com/products?id=1',
  [],
  '官网运维审计与管理系统页写出 JH-OAM，没有写出 JH-OAM-TG5000。没有并进其他 JH-OAM 型号。')]


ROWS = []

for kind, standard_id, brand, model, url, fields, basis in ROWS_DATA:
    if kind == "pending":
        ROWS.append(pending(standard_id, brand, model, url, basis))
    elif kind == "official":
        ROWS.append(official(standard_id, brand, model, url, "上海技腾官网存档", fields, basis, "系列级参数"))
    else:
        raise RuntimeError(kind)


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    if ids != WANTED:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    expected = {"待核": 43, "系列级参数": 7}
    if counts != expected:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "GF6000-E1200L" or ROWS[-1]["model"] != "JH-OAM-TG5000":
        raise RuntimeError("models")
    e1600 = next(row for row in ROWS if row["standard_id"] == "SEC-00954")
    if ("硬件规格", "产品型号", "GF6000-E1600") not in e1600["fields"]:
        raise RuntimeError("E1600 model")
    if any(value == "GF6000-E1600B" or value == "GF6000-E1600L" for _, _, value in e1600["fields"]):
        raise RuntimeError("E1600 merged suffix")
    e800 = next(row for row in ROWS if row["standard_id"] == "SEC-00968")
    if not any(value == "1U高度" for _, name, value in e800["fields"] if name == "机箱高度"):
        raise RuntimeError("E800 height")
    if any("扩展模块插槽" in name or "端口数" == name for _, name, _ in e800["fields"]):
        raise RuntimeError("E800 mall copied")
    e2000 = next(row for row in ROWS if row["standard_id"] == "SEC-00959")
    if ("硬件规格", "吞吐量", "6/8Gbps") not in e2000["fields"]:
        raise RuntimeError("E2000 throughput")
    p1000 = next(row for row in ROWS if row["standard_id"] == "SEC-00969")
    if any("P1000H" in value for _, _, value in p1000["fields"]):
        raise RuntimeError("P1000H copied")
    p800 = next(row for row in ROWS if row["standard_id"] == "SEC-00981")
    if ("硬件规格", "产品型号", "GF6000-P800") not in p800["fields"]:
        raise RuntimeError("P800 model")
    for row in ROWS:
        if row["fields"] and len(row["fields"]) != 53:
            raise RuntimeError((row["standard_id"], len(row["fields"])))
        blob = " ".join(value for _, _, value in row["fields"])
        if row["standard_id"] == "SEC-00954" and "GF6000-E1000" in blob:
            raise RuntimeError("copied E1000")
        if row["model"].startswith("JH-") and row["fields"]:
            raise RuntimeError("JH written")


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b19_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47969:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47969, True):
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
    aqs = one(db, "SEC-00919")
    a3200 = one(db, "SEC-00927")
    a6100 = one(db, "SEC-00929")
    if aqs.model != "JIT AQS" or aqs.spec_product_id != 47967:
        raise RuntimeError(("aqs", aqs.model, aqs.spec_product_id))
    if a3200.model != "A3200" or a3200.spec_product_id != 47968:
        raise RuntimeError(("a3200", a3200.model, a3200.spec_product_id))
    if a6100.model != "A6100" or a6100.spec_product_id != 47969:
        raise RuntimeError(("a6100", a6100.model, a6100.spec_product_id))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47969).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00951")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47970
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-19",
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
        item.source_level = "A"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47976, true)"))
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
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-00951")).all()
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47976:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47976:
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
    if detail.cell(901, 2).value != "SEC-00951" or detail.cell(902, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(206, 2).value != 901:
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
    next_id = 47970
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
            _put(detail, 902 + offset, col, value)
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
    _put(summary, 207, 1, "第十九批 50 条")
    _put(summary, 208, 1, "窗口 SEC-00952 到 SEC-01001。")
    _put(summary, 209, 1, "完全匹配")
    _put(summary, 209, 2, counts["完全匹配"])
    _put(summary, 210, 1, "系列级参数")
    _put(summary, 210, 2, counts["系列级参数"])
    _put(summary, 211, 1, "三方")
    _put(summary, 211, 2, counts["三方"])
    _put(summary, 212, 1, "仍未找到")
    _put(summary, 212, 2, counts["仍未找到"])
    _put(summary, 213, 1, "待核")
    _put(summary, 213, 2, counts["待核"])
    _put(summary, 214, 1, "并入别名")
    _put(summary, 214, 2, counts["并入别名"])
    _put(summary, 215, 1, "改名")
    _put(summary, 215, 2, counts["写法偏差改名"])
    _put(summary, 216, 1, "新规格号")
    _put(summary, 216, 2, "47970-47976")
    _put(summary, 217, 1, "明细结束行")
    _put(summary, 217, 2, 951)
    if detail.cell(951, 2).value != "SEC-01001" or detail.cell(952, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-01001":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-00929":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 951, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", params.max_row)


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

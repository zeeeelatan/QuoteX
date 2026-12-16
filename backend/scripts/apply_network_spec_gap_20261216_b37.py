"""补 NET-02427 到 NET-02496 里还没有规格页的 50 条华硕型号。

跳过已有规格的 20 条。带 i、i+、B 的交换机和路由器后缀不混抄。
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b37"
AS = "华硕/ASUS"
SKIPPED = {
    "NET-02438", "NET-02443", "NET-02447", "NET-02450", "NET-02451", "NET-02455",
    "NET-02458", "NET-02459", "NET-02460", "NET-02461", "NET-02463", "NET-02465",
    "NET-02466", "NET-02467", "NET-02469", "NET-02470", "NET-02471", "NET-02479",
    "NET-02493", "NET-02495",
}
PDFS = {
    "gx1105": "网络-华硕/gigax1105-1108.pdf",
    "gx1116": "网络-华硕/gigax1116.pdf",
    "gx1116b": "网络-华硕/gigax1116b-1124b.pdf",
    "gx2024": "网络-华硕/gigax2024-2048.pdf",
    "rpn53": "网络-华硕/rp-n53.pdf",
    "ac1200": "网络-华硕/rt-ac1200.pdf",
    "ac51u": "网络-华硕/rt-ac51u.pdf",
    "ac53": "网络-华硕/rt-ac53.pdf",
    "ac55u": "网络-华硕/rt-ac55u.pdf",
    "ac66u": "网络-华硕/rt-ac66u.pdf",
    "n10u": "网络-华硕/rt-n10u.pdf",
    "n12": "网络-华硕/rt-n12.pdf",
    "n12hp": "网络-华硕/rt-n12hp.pdf",
    "n18u": "网络-华硕/rt-n18u.pdf",
    "n56u": "网络-华硕/rt-n56u.pdf",
    "rx3042": "网络-华硕/rx3042h.pdf",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("brand", AS)
    return kwargs


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url,
        source_name="华硕", source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="官网文档标题点名该型号。",
        basis=basis, summary=summary, fields=fields, pdf=pdf,
    )


def series(standard_id, model, url, summary, basis, fields, pdf=None):
    return item(
        standard_id=standard_id, model=model, disposition="系列级参数", url=url,
        source_name="华硕", source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="只抄该型号自己的行和写明共用的通栏。",
        basis=basis, summary=summary, fields=fields, pdf=pdf,
    )


def hold(standard_id, model, url, basis):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis)


def miss(standard_id, model, basis, url=None):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis)


WRITTEN = [
    series("NET-02429", "GigaX1105",
           "https://dlcdnets.asus.com/pub/ASUS/Networking/Switch/GigaX1105(8)/GigaX1105(8)_sc1500.pdf",
           "5个10/100/1000口；4K MAC地址表；直流12V/1.25A；42.5×194×153毫米",
           "简体快速指南把 GigaX1105 写成 5-port 10/100/1000M，把 GigaX1108 写成 8 口。尺寸、4K MAC 地址表和直流 12V/1.25A 是两款通栏。没有写交换容量，也没有把 8 口抄过来。",
           rows(("接口", "端口", "5个10/100/1000口，自动MDI/MDIX"),
                ("性能", "地址表", "4K MAC地址表"),
                ("电源", "供电", "直流12V/1.25A"),
                ("结构", "尺寸", "42.5×194×153毫米")),
           pdf="gx1105"),
    series("NET-02430", "GigaX1108",
           "https://dlcdnets.asus.com/pub/ASUS/Networking/Switch/GigaX1105(8)/GigaX1105(8)_sc1500.pdf",
           "8个10/100/1000口；4K MAC地址表；直流12V/1.25A；42.5×194×153毫米",
           "同一份快速指南的 GigaX1108 行是 8-port 10/100/1000M。尺寸、地址表和电源沿用写明适用于两款的通栏。没有抄 5 口。",
           rows(("接口", "端口", "8个10/100/1000口，自动MDI/MDIX"),
                ("性能", "地址表", "4K MAC地址表"),
                ("电源", "供电", "直流12V/1.25A"),
                ("结构", "尺寸", "42.5×194×153毫米")),
           pdf="gx1105"),
    exact("NET-02431", "GigaX1116",
          "https://dlcdnets.asus.com/pub/ASUS/Networking/Switch/GigaX1116/GigaX1116_sc1522.pdf",
          "16个10/100/1000口；4K MAC地址表；100到240伏、50瓦；43.5×444×200毫米",
          "简体规格页只写 GigaX1116。16 个千兆口，4K MAC 地址表，交流 100 到 240 伏、50 瓦。没有写机架 U，也没有抄带 B 或 i+ 的型号。",
          rows(("接口", "端口", "16个10/100/1000 RJ-45口，自动MDI/MDIX"),
               ("性能", "地址表", "4K MAC地址表"),
               ("电源", "供电", "交流100到240伏，50瓦"),
               ("结构", "尺寸", "43.5×444×200毫米")),
          pdf="gx1116"),
    series("NET-02432", "GigaX1116B",
           "https://dlcdnets.asus.com/pub/ASUS/Networking/Switch/GigaX1116(24)B/GX1116(24)B_QG.zip",
           "10K MAC地址表；巨帧最高9K字节；交流90到240伏、50瓦；43.5×444×200毫米",
           "快速指南同时写 GigaX1116B 和 GigaX1124B。口数写成 16/24，没有拆开，所以不记端口数。10K MAC 地址表、最高 9K 巨帧、每口全双工最高 1Gbps、尺寸和 50 瓦是通栏。没有抄不带 B 的 GigaX1116，也没有写机架 U。",
           rows(("性能", "地址表", "10K MAC地址表；巨帧最高9K字节；每口全双工最高1Gbps"),
                ("电源", "供电", "交流90到240伏，50瓦"),
                ("结构", "尺寸", "43.5×444×200毫米")),
           pdf="gx1116b"),
    series("NET-02434", "GigaX1124B",
           "https://dlcdnets.asus.com/pub/ASUS/Networking/Switch/GigaX1116(24)B/GX1116(24)B_QG.zip",
           "10K MAC地址表；巨帧最高9K字节；交流90到240伏、50瓦；43.5×444×200毫米",
           "同一份快速指南的通栏。口数仍是 16/24 合写，没有把 24 口单独指给这一款，所以不记端口数。没有抄 GigaX1116B 以外的型号，也没有写机架 U。",
           rows(("性能", "地址表", "10K MAC地址表；巨帧最高9K字节；每口全双工最高1Gbps"),
                ("电源", "供电", "交流90到240伏，50瓦"),
                ("结构", "尺寸", "43.5×444×200毫米")),
           pdf="gx1116b"),
    series("NET-02436", "GigaX2024",
           "https://dlcdnets.asus.com/pub/ASUS/Networking/LAN%20Switch/c2301b_gx2024_2048.pdf",
           "24个10/100BASE-TX，另有2个10/100/1000BASE-T和2个SFP；8K MAC地址表；小于90瓦",
           "中文手册把 24 个百兆口单独标在 GigaX 2024。两个千兆电口、两个 SFP、8K MAC 地址表、43.5×444×265 毫米、交流 100 到 240 伏 / 2.5A 和小于 90 瓦在同一张规格表，手册写明未特别说明时两款都适用。43.5 毫米没有写成机架 U。没有抄 48 口，也没有抄另一份 GX2024X 手册。",
           rows(("接口", "端口", "24个10/100BASE-TX，另有2个10/100/1000BASE-T和2个SFP"),
                ("性能", "地址表", "8K MAC地址表"),
                ("电源", "供电", "交流100到240伏/2.5A，功耗小于90瓦"),
                ("结构", "尺寸", "43.5×444×265毫米")),
           pdf="gx2024"),
    series("NET-02437", "GigaX2048",
           "https://dlcdnets.asus.com/pub/ASUS/Networking/LAN%20Switch/c2301b_gx2024_2048.pdf",
           "48个10/100BASE-TX，另有2个10/100/1000BASE-T和2个SFP；8K MAC地址表；小于90瓦",
           "同一本手册把 48 个百兆口单独标在 GigaX 2048。千兆电口、SFP、地址表、尺寸和电源是两款共用的规格表。没有抄 24 个百兆口，也没有把 43.5 毫米写成机架 U。",
           rows(("接口", "端口", "48个10/100BASE-TX，另有2个10/100/1000BASE-T和2个SFP"),
                ("性能", "地址表", "8K MAC地址表"),
                ("电源", "供电", "交流100到240伏/2.5A，功耗小于90瓦"),
                ("结构", "尺寸", "43.5×444×265毫米")),
           pdf="gx2024"),
    exact("NET-02448", "RP-N53",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RP-N53/FI10023_RP-N53_V2_Manual.zip",
          "1个以太网口和1个音频口；2.4GHz与5GHz指示灯；封面写N600",
          "芬兰文手册封面点名 RP-N53，并写 Kaksoiskaista langaton-N600。硬件图有 1 个以太网口和 1 个音频口，指示灯分开写 2.4GHz 和 5GHz。没有写口速率，也没有抄 RP-AC51。",
          rows(("接口", "端口", "1个以太网口，手册没有写口速率；另有1个音频口"),
               ("无线", "频段", "2.4GHz和5GHz指示灯；封面写N600")),
          pdf="rpn53"),
    exact("NET-02449", "RT-AC1200",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-AC1200/C10830_RT_AC1200_Manual.zip",
          "四根外接天线；1个WAN和4个LAN；1个USB 2.0；直流12V最大1A",
          "简体手册封面是 RT-AC1200，同步双频。面板写四根外接天线、LAN 1 到 4、WAN，后文写一个 USB 2.0。电源是直流 12V、最大 1A。没有抄 RT-AC1200GU。",
          rows(("无线", "天线", "四根外接天线；2.4GHz和5GHz指示灯"),
               ("接口", "端口", "1个WAN，LAN 1到4，1个USB 2.0"),
               ("电源", "供电", "直流12V，最大1A")),
          pdf="ac1200"),
    exact("NET-02453", "RT-AC51U",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-AC51U/C8969_RT_AC51U_Manual.pdf",
          "两根天线；1个WAN和4个LAN；1个USB口；直流12V最大1A",
          "繁体手册封面点名 RT-AC51U。摆放说明写两根天线。背板是 LAN 1 到 4、WAN 和 1 个 USB 口。电源直流 12V、最大 1A。",
          rows(("无线", "天线", "两根天线"),
               ("接口", "端口", "1个WAN，LAN 1到4，1个USB口"),
               ("电源", "供电", "直流12V，最大1A")),
          pdf="ac51u"),
    exact("NET-02454", "RT-AC53",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-AC53/E11412_RT_AC53_Manual.pdf",
          "封面写双频Gigabit；2个LAN和1个WAN；直流12V最大2A",
          "英文手册封面是 RT-AC53 Wireless-AC750 Dual-Band Gigabit Router。面板是 LAN 1 到 2、1 个 WAN，以及 2.4GHz 和 5GHz 指示灯。电源直流 12V、最大 2A。",
          rows(("无线", "频段", "2.4GHz和5GHz指示灯；封面写双频Gigabit"),
               ("接口", "端口", "LAN 1到2，1个WAN"),
               ("电源", "供电", "直流12V，最大2A")),
          pdf="ac53"),
    exact("NET-02456", "RT-AC55U",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-AC55U/C10059_RT_A55U_manual.zip",
          "两根外置天线；1个WAN和4个LAN；USB 2.0与USB 3.0各一项；12V最大2A或2.5A",
          "简体手册封面点名 RT-AC55U，并写双频 Wireless-AC 1200 千兆。包装写外置天线 x 2。背板分开列出 USB 2.0、USB 3.0、WAN 和 LAN 1 到 4。电源写最大 2A 或 2.5A，两档都保留。",
          rows(("无线", "天线", "外置天线x2"),
               ("接口", "端口", "1个WAN，LAN 1到4，USB 2.0一项，USB 3.0一项"),
               ("电源", "供电", "直流12V，最大2A或2.5A")),
          pdf="ac55u"),
    exact("NET-02457", "RT-AC66U",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-AC66U/C7415__RT-AC66U_Manual_SC.pdf",
          "三根可拆天线；3x3 802.11ac千兆；两个USB 2.0；直流19V最大1.58A",
          "简体手册封面是 RT-AC66U Dual Band 3x3 802.11AC 千兆。摆放说明写三根可拆天线。背板有 WAN、LAN 1 到 4，USB 章节写两个 USB 2.0。电源直流 19V、最大 1.58A。没有抄另一条已有规格的 B1。",
          rows(("无线", "天线", "三根可拆天线；封面写3x3 802.11ac千兆"),
               ("接口", "端口", "1个WAN，LAN 1到4，两个USB 2.0"),
               ("电源", "供电", "直流19V，最大1.58A")),
          pdf="ac66u"),
    exact("NET-02464", "RT-ACRH17",
          "https://www.asus.com/us/networking-iot-servers/wifi-routers/asus-wifi-routers/rt-acrh17/techspec/",
          "外置天线x3；5GHz 3x3和2.4GHz 3x3；128MB Flash与256MB RAM；千兆WAN x1、LAN x4、USB 3.0 x1",
          "美国站规格页标题是 RT-ACRH17。中国站同一型号的规格条与美国站一致：外置天线 3 根，5GHz 和 2.4GHz 都是 3x3，128MB Flash、256MB RAM，千兆 LAN x4、千兆 WAN x1、USB 3.0 x1。",
          rows(("无线", "天线", "外置天线x3；5GHz 3x3；2.4GHz 3x3"),
               ("内存", "存储", "128MB Flash，256MB RAM"),
               ("接口", "端口", "千兆WAN x1，千兆LAN x4，USB 3.0 x1"))),
    series("NET-02468", "RT-AX86U",
           "https://www.asus.com.cn/networking-iot-servers/wifi-routers/asus-gaming-routers/rt-ax86u/techspec/",
           "1.8GHz四核；256MB Flash和1GB RAM；千兆WAN x1、千兆LAN x4、2.5G可配置口x1、USB 3.2 Gen1 x2",
           "中国站规格页标题是 RT-AX86U。处理器、内存、接口和电源按标了 RT-AX86U 的行摘取。速率、天线、收发和尺寸没有再拆型号，中国站与美国站这两段口径一致，所以保留。没有抄另一型号的双核、512MB 和没有 2.5G 口的接口行，也没有抄 RT-AX88U 或 RT-AX82U。",
           rows(("处理器", "主频", "1.8GHz四核"),
                ("内存", "存储", "256MB Flash，1GB RAM"),
                ("接口", "端口", "千兆WAN x1，千兆LAN x4，2.5G/1G可配置口x1，USB 3.2 Gen1 x2"),
                ("电源", "供电", "19V最大2.37A，或19.5V最大2.31A"),
                ("无线", "速率", "5GHz最高4804Mbps，2.4GHz最高861Mbps；外置天线x3，内置PCB天线x1；5GHz 4x4，2.4GHz 3x3"),
                ("结构", "尺寸", "含天线242×100×325毫米，不含天线242×100×164毫米；重量814.5克"))),
    exact("NET-02475", "RT-N10U",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-N10U/C7656_RT_N10U_Manual.pdf",
          "封面写Wireless-N150；1个WAN和4个LAN；1个USB 2.0",
          "手册封面点名 RT-N10U，并写 3G/4G 与 Wireless-N150。背板是 1 个 WAN、LAN 1 到 4 和 1 个 USB 2.0。没有抄 RT-N10+ 或 RT-N10E。",
          rows(("无线", "标准", "封面写Wireless-N150，并写3G/4G"),
               ("接口", "端口", "1个WAN，LAN 1到4，1个USB 2.0")),
          pdf="n10u"),
    exact("NET-02478", "RT-N12",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-N12/RT_N12_Manual_Eng.zip",
          "两根可拆天线；1个WAN和4个LAN；面板写300M SuperSpeed",
          "英文手册封面和包装都点名 RT-N12，可拆天线 x2。背板是 WAN 和 LAN1 到 LAN4。前面板写 300M SuperSpeed。没有抄已有规格的 D1，也没有抄 LX、加号或 HP。",
          rows(("无线", "天线", "可拆天线x2；面板写300M SuperSpeed"),
               ("接口", "端口", "1个WAN，LAN1到LAN4")),
          pdf="n12"),
    series("NET-02484", "RT-N12HP",
           "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-N12HP/C7901_RTN12HP_Manual_Chinese.pdf",
           "背板标题为这一款：1个WAN和LAN1到LAN4",
           "手册写明系列含两款，并说正文同时适用于两款。只抄标题为 RT-N12 HP 的背板：LAN1 到 LAN4 和 WAN。没有抄另一款背板，也没有把已有规格页抄过来。",
           rows(("接口", "端口", "1个WAN，LAN1到LAN4")),
           pdf="n12hp"),
    exact("NET-02491", "RT-N18U",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-N18U/C9415_RT_N18U_Manual.zip",
          "2.4GHz 802.11n，最高600Mbit/s；一个USB 3.0；千兆网口；直流12V最大1.5A",
          "简体手册点名 RT-N18U，写高功率 2.4GHz 802.11n，最高 600Mbit/s，一个 USB 3.0 和千兆以太网。面板有 2.4GHz 灯、WAN、LAN 1 到 4，USB 标成 3.0/2.0。摆放说明写三根可拆天线。电源直流 12V、最大 1.5A。",
          rows(("无线", "标准", "2.4GHz 802.11n，最高600Mbit/s；三根可拆天线"),
               ("接口", "端口", "1个WAN，LAN 1到4，一个USB 3.0/2.0；正文写千兆以太网"),
               ("电源", "供电", "直流12V，最大1.5A")),
          pdf="n18u"),
    exact("NET-02492", "RT-N56U",
          "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-N56U/C7822_RT_N56U_Manual_SC.pdf",
          "2.4GHz和5GHz灯；两个USB 2.0；网口黄灯1000Mbps、绿灯10/100Mbps；19V最大1.58A或12V最大2A",
          "简体手册封面点名 RT-N56U，并写同步双频 Gigabit。面板分开有 5GHz 和 2.4GHz 灯。LAN 与 WAN 都写黄灯 1000Mbps、绿灯 10/100Mbps。USB 章节写两个 USB 2.0。电源同时写 19V 最大 1.58A 和 12V 最大 2A。",
          rows(("无线", "频段", "2.4GHz和5GHz指示灯"),
               ("接口", "端口", "1个WAN，LAN 1到4；黄灯1000Mbps，绿灯10/100Mbps；两个USB 2.0"),
               ("电源", "供电", "19V最大1.58A，或12V最大2A")),
          pdf="n56u"),
    exact("NET-02494", "RX3042H",
          "https://dlcdnets.asus.com/pub/ASUS/Networking/VPN_Firewall/c2401b_rx3042h_v2.pdf",
          "4个LAN高速以太网口；两个WAN为10/100Base-T",
          "中文手册标题和正文都是 RX3042H。特色写 4 个高速以太网交换口，没有写 LAN 速率；WAN 写明双 10/100Base-T。USB 存储写的是通过固件升级实现。文件名里的 v2 是手册版本，正文没有另一款型号。",
          rows(("接口", "端口", "4个LAN高速以太网交换口，手册没有写LAN速率；两个WAN为10/100Base-T"),
               ("接口", "USB", "支持USB存储，手册写要通过固件升级实现")),
          pdf="rx3042"),
]

UNWRITTEN = [
    miss("NET-02427", "GigaX1026i", "支持接口没有返回这个型号的手册。没有抄 GigaX1024、GigaX1105 或 GigaX1116。",
         "https://www.asus.com/supportonly/gigax1026i/helpdesk_manual/"),
    miss("NET-02428", "GigaX1050", "支持接口没有返回手册。没有抄 GigaX1105 或 GigaX1108。"),
    miss("NET-02433", "GigaX1116i+", "支持页有英文手册压缩包，这次没有下到文件。没有抄 GigaX1116 或 GigaX1124i+。",
         "https://www.asus.com/supportonly/gigax1116iplus/helpdesk_manual/"),
    miss("NET-02435", "GigaX1124i+", "支持页手册是压缩包，这次没有下到。没有抄 GigaX1124B 或 GigaX1116i+。",
         "https://www.asus.com/supportonly/gigax1124iplus/helpdesk_manual/"),
    miss("NET-02439", "GX-D1241", "支持接口认这个型号，但手册列表是空的。"),
    miss("NET-02440", "HiveDot", "华硕支持接口没有这个名字的手册或规格页。"),
    miss("NET-02441", "Lyra Trio织女星", "支持接口有 Lyra Trio 快速指南，这次没有下到文件。没有抄 Lyra天琴座。",
         "https://www.asus.com/supportonly/lyra_trio/helpdesk_manual/"),
    miss("NET-02442", "Lyra天琴座", "没有取到标题只写 Lyra 的规格。没有抄 Lyra Trio。"),
    miss("NET-02444", "ROG Rapture GT-AC2900", "玩家国度规格页返回 404，支持接口也没有手册。没有抄 GT-AX6000 或 GT-AX11000。"),
    hold("NET-02445", "ROG Rapture GT-AC5300",
         "https://dlcdnets.asus.com/pub/ASUS/wireless/GT-AC5300/C12817_GT_AC5300_Manual_SimplifiedChinese.pdf",
         "简体手册硬件页写一个 USB 3.0，后面章节写两个 USB 3.0/2.0。同一本手册口数冲突，不写入。没有抄 GT-AX6000 或 GT-AX11000。"),
    miss("NET-02446", "ROG STRIX GS-AX5400", "支持接口没有这个型号的手册。没有抄 GT-AC5300 或 GT-AX6000。"),
    miss("NET-02452", "RT-AC2200", "支持接口认这个型号，手册列表是空的。没有抄 RT-AC1200。"),
    miss("NET-02462", "RT-AC87U", "这次没有取到该型号手册。没有抄 RT-AC88U 或 RT-AC86U。"),
    miss("NET-02472", "RT-G31", "支持页只挂了通用的 MAC 克隆说明，没有该型号规格。"),
    miss("NET-02473", "RT-N10+", "没有取到这个型号自己的手册。没有抄 RT-N10E 或 RT-N10U。"),
    miss("NET-02474", "RT-N10E", "支持页有简体手册，这次没有下到文件。没有抄 RT-N10U 或 RT-N10+。",
         "https://www.asus.com/supportonly/rt-n10e/helpdesk_manual/"),
    miss("NET-02476", "RT-N11", "支持页只挂了通用 MAC 克隆说明。没有抄 RT-N11+。"),
    miss("NET-02477", "RT-N11+", "支持接口没有手册。没有抄 RT-N11。"),
    miss("NET-02480", "RT-N12 LX", "没有取到只写这一款的规格。没有抄 RT-N12、RT-N12E 或已有规格的 D1。"),
    miss("NET-02481", "RT-N12+", "没有取到这一款的手册。没有抄 RT-N12 或 RT-N12+ PRO。"),
    hold("NET-02482", "RT-N12+ PRO",
         "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-N12Plus_Pro/E12363_RT_N12_Plus_PRO_Manual.pdf",
         "文件名是 RT-N12+ PRO，正文提取只有 Wireless-N Router，看不到这个型号。不写入。"),
    miss("NET-02483", "RT-N12E", "支持页有简体手册，这次没有下到。没有抄 RT-N12 LX 或 RT-N12HP。",
         "https://www.asus.com/supportonly/rt-n12e/helpdesk_manual/"),
    miss("NET-02485", "RT-N13", "这次没有取到手册。没有抄 RT-N13U。"),
    miss("NET-02486", "RT-N13U", "支持页只挂了通用 MAC 克隆说明。没有抄 RT-N13。"),
    miss("NET-02487", "RT-N14U", "这次没有下到手册。没有抄 RT-N15 或 RT-N15U。"),
    miss("NET-02488", "RT-N15", "支持页只挂了通用 MAC 克隆说明。没有抄 RT-N15U。"),
    miss("NET-02489", "RT-N15U", "支持页有简体手册压缩包，这次没有下到。没有抄 RT-N15。",
         "https://www.asus.com/supportonly/rt-n15u/helpdesk_manual/"),
    hold("NET-02490", "RT-N16",
         "https://dlcdnets.asus.com/pub/ASUS/wireless/RT-N16/C7709_RT-N16_Manual_SC.pdf",
         "硬件页写一个 USB 2.0，后面章节写两个 USB 3.0。同一本手册冲突，不写入。"),
    miss("NET-02496", "AX11000M", "没有找到标题点名 AX11000M 的华硕规格页。没有抄 ROG GT-AX11000，也没有抄绑在 AC3000M 上的 TUF-AX3000 页。"),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        raise RuntimeError(f"条数 {len(ids)}")
    expected = {f"NET-{number:05d}" for number in range(2427, 2497)} - SKIPPED
    if set(ids) != expected or SKIPPED & set(ids):
        raise RuntimeError("编号范围不对")
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "5个10/100/1000" not in text["NET-02429"] or "8个" in text["NET-02429"]:
        raise RuntimeError("GigaX1105")
    if "8个10/100/1000" not in text["NET-02430"] or "5个" in text["NET-02430"]:
        raise RuntimeError("GigaX1108")
    if "16个10/100/1000" not in text["NET-02431"] or "24个" in text["NET-02431"] or "2Gbps" in text["NET-02431"]:
        raise RuntimeError("GigaX1116")
    if "16个" in text["NET-02432"] or "24个" in text["NET-02432"] or "i+" in text["NET-02432"]:
        raise RuntimeError("GigaX1116B")
    if "16个" in text["NET-02434"] or "24个" in text["NET-02434"] or "i+" in text["NET-02434"]:
        raise RuntimeError("GigaX1124B")
    if "24个10/100BASE-TX" not in text["NET-02436"] or "48个" in text["NET-02436"] or "1U" in text["NET-02436"]:
        raise RuntimeError("GigaX2024")
    if "48个10/100BASE-TX" not in text["NET-02437"] or "24个" in text["NET-02437"] or "1U" in text["NET-02437"]:
        raise RuntimeError("GigaX2048")
    if "四根" not in text["NET-02449"] or "最大1A" not in text["NET-02449"] or "最大2A" in text["NET-02449"]:
        raise RuntimeError("RT-AC1200")
    if "两根" not in text["NET-02453"] or "四根" in text["NET-02453"]:
        raise RuntimeError("RT-AC51U")
    if "LAN 1到2" not in text["NET-02454"] or "LAN 1到4" in text["NET-02454"] or "2.5A" in text["NET-02454"]:
        raise RuntimeError("RT-AC53")
    if "2.5A" not in text["NET-02456"] or "USB 3.0" not in text["NET-02456"] or "四根" in text["NET-02456"]:
        raise RuntimeError("RT-AC55U")
    if "1.58A" not in text["NET-02457"] or "B1" in text["NET-02457"] or "2.5G" in text["NET-02457"]:
        raise RuntimeError("RT-AC66U")
    if "256MB RAM" not in text["NET-02464"] or "USB 3.0 x1" not in text["NET-02464"] or "1GB" in text["NET-02464"]:
        raise RuntimeError("RT-ACRH17")
    if "1GB RAM" not in text["NET-02468"] or "2.5G" not in text["NET-02468"] or "512" in text["NET-02468"] or "86S" in text["NET-02468"]:
        raise RuntimeError("RT-AX86U")
    if "N150" not in text["NET-02475"] or "N10E" in text["NET-02475"] or "N10+" in text["NET-02475"]:
        raise RuntimeError("RT-N10U")
    if "300M" not in text["NET-02478"] or "D1" in text["NET-02478"] or "PRO" in text["NET-02478"] or "HP" in text["NET-02478"]:
        raise RuntimeError("RT-N12")
    if "LAN1到LAN4" not in text["NET-02484"] or "D1" in text["NET-02484"] or "300M" in text["NET-02484"]:
        raise RuntimeError("RT-N12HP")
    if "600Mbit/s" not in text["NET-02491"] or "5GHz" in text["NET-02491"] or "1.58A" in text["NET-02491"]:
        raise RuntimeError("RT-N18U")
    if "两个USB 2.0" not in text["NET-02492"] or "USB 3.0" in text["NET-02492"] or "5GHz" not in text["NET-02492"]:
        raise RuntimeError("RT-N56U")
    if "10/100Base-T" not in text["NET-02494"] or "v2" in text["NET-02494"].lower():
        raise RuntimeError("RX3042H")
    if "音频" not in text["NET-02448"] or "AC51" in text["NET-02448"]:
        raise RuntimeError("RP-N53")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["fields"] and row["disposition"] not in {"完全匹配", "系列级参数"}:
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 13, "系列级参数": 8, "待核": 3, "仍未找到": 26}:
        raise RuntimeError(counts)


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, relative in PDFS.items():
        src = ROOT / "data" / "device_specs" / "pdfs" / relative
        data = src.read_bytes()
        if not data.startswith(b"%PDF-") or len(data) < 10000:
            raise RuntimeError(relative)
        dest = MAIN_PDF / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.read_bytes()[:5] != b"%PDF-":
            dest.write_bytes(data)
        saved[key] = relative
    return saved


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


def apply(db: Session) -> None:
    check_lists()
    pdfs = install_pdfs()
    prices = {}
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped in SKIPPED:
        device = one(db, skipped)
        if not device.spec_product_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row["pdf"] else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = relative
        device.spec_summary = row["summary"]
        if row["rack"] is not None:
            device.rack_units = row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(expect_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price) != snap:
            raise RuntimeError(skipped)
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.spec_product_id or device.alias != prices[row["standard_id"]][3]:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1868 or detail.cell(1868, 2).value != "NET-02426" or detail.cell(1819, 2).value != "NET-02352":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(1868, 2).value}")
    if third_ws.max_row != 379 or pending.max_row != 176 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1868, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = PDFS.get(row["pdf"]) if row.get("pdf") else None
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 1918 or detail.cell(1869, 2).value != "NET-02427" or detail.cell(1918, 2).value != "NET-02496":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1869, 2).value} {detail.cell(1918, 2).value}")
    if [detail.cell(1868, col).value for col in range(1, 17)] != tail or third_added != 0 or pending_added != 3:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 379 or pending.max_row != 179 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02427 至 NET-02496 跳过已有规格的 20 条后这 50 条：完全匹配 13，系列级参数 8，三方 0，仍未找到 26，待核 3，并入别名 0。口数后缀和已有规格页没有混抄。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()


if __name__ == "__main__":
    main()

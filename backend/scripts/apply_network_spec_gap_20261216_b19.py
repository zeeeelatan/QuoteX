"""补 NET-01273 到 NET-01322 这 50 条必联型号。

只抄点名该型号的那一列。后缀没有独立段落的不从基础型号抄。
同一页口数或速率打架的记待核，不写库。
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b19"
BL = "必联/B-Link"
NOTE = "经销商参数页，低置信。"
U841 = "https://product.pconline.com.cn/wireless_router/b-link/538465_detail.html"
U843 = "https://www.newton.com.tw/wiki/BL-843G%20300M%E7%84%A1%E7%B7%9A%E8%B7%AF%E7%94%B1%E5%99%A8/1521033"
U845 = "https://product.pconline.com.cn/itbk/wlbg/office/1708/9777645.html"
U144 = "https://product.pconline.com.cn/history/wireless_router/b-link/c14404/"
U980 = "https://www.myprice.cn/manu/front/productdetail_4538_0_469575.html"
U886 = "https://www.newton.com.tw/wiki/B-Link%20BL-AC886M"
UWDS = "https://product.pconline.com.cn/history/wireless_router/b-link/c13855/s5.shtml"
UF300 = "https://www.coovee.com/detail41292534.html"
USW = "https://product.pconline.com.cn/history/switch/b_link/c22274/s5.shtml"
UMP01 = "http://wap.makepolo.com/product-detail/100370771937.html"
UMP02 = "https://net.zol.com.cn/391/3912622.html"
US505 = "https://detail.zol.com.cn/switches/index185949.shtml"
US16 = "https://detail.zol.com.cn/switches/index185915.shtml"
USG105 = "https://detail.zol.com.cn/switches/index297033.shtml"
USG108 = "https://www.newton.com.tw/wiki/%E5%BF%85%E8%81%AFBL-SG108"
USG108M = "https://detail.zol.com.cn/switches/index297140.shtml"
UWA01 = "https://product.pconline.com.cn/wireless_router/b-link/458040_detail.html"
UWA02 = "https://product.pconline.com.cn/wireless_router/b-link/398725_detail.html"
UWP = "https://product.pconline.com.cn/history/wireless_router/b-link/c13854/s11.shtml"
UMIFI = "http://wap.makepolo.com/product-detail/100924747461.html"
US205 = "https://detail.zol.com.cn/187/186034/param.shtml"
UDA = "https://net.zol.com.cn/353/3531639.html"
UWP01 = "https://www.newton.com.tw/wiki/B-LINK%20BL-WP01/2773988"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    return kwargs


def third(standard_id, model, url, source, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, brand=BL, disposition="三方", url=url,
        source_name=source, source_kind="三方", confidence="低",
        method="三方页面/型号精确匹配", note=NOTE, basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, disposition, url, basis):
    return item(standard_id=standard_id, model=model, brand=BL, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    third("NET-01273", "BL-841R", U841, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "太平洋参数页点名 BL-841R。没有抄 BL-845R。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高300Mbps"),
               ("无线", "天线", "2根外置天线，5dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"),
               ("结构", "尺寸", "173×118×175mm"))),
    third("NET-01274", "BL-843G", U843, "百科",
          "单频最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "百科规格表点名 BL-843G，并写了 USB 2.0 可接 3G 上网卡。",
          rows(("无线", "射频", "802.11n/g/b，单频，最高300Mbps"),
               ("无线", "天线", "2根外置天线，5dBi，不可拆"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100，USB 2.0"),
               ("结构", "尺寸", "190×140×35mm"))),
    third("NET-01275", "BL-845R", U845, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "太平洋百科正文点名 BL-845R。增益按页面写成 5dB，不改成 5dBi。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，最高300Mbps"),
               ("无线", "天线", "2根不可拆外置天线，增益5dB"),
               ("接口", "端口", "WAN 1个100Mbps，LAN 4个100Mbps"))),
    third("NET-01276", "BL-855R", U144, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个 WAN 加 4 个 LAN，没写口速",
          "太平洋历史页点名 BL-855R。口速没写，不从 841R 补百兆。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高300Mbps"),
               ("无线", "天线", "增益5dbi，页面没写根数"),
               ("接口", "端口", "1个WAN，4个LAN，页面没写口速"))),
    third("NET-01277", "BL-980H", U980, "MyPrice",
          "2.4GHz 最高 300Mbps；4 个百兆 LAN；页面没写 WAN",
          "MyPrice 参数表点名 BL-980H。没有 WAN 行，不补。",
          rows(("无线", "射频", "802.11n/g/b，2.4-2.4835GHz，最高300Mbps"),
               ("无线", "天线", "内置天线"),
               ("接口", "端口", "LAN 4个10/100，页面没有广域网接口"),
               ("结构", "尺寸", "180×140×58"),
               ("电源", "供电", "DC 12V，1A"))),
    third("NET-01278", "BL-AC886M", U886, "百科",
          "2.4GHz 最高 300Mbps；1 个 WAN 加 4 个 LAN；4 根天线",
          "百科点名 BL-AC886M 为 1 个 WAN 加 4 个 LAN。口速没写。",
          rows(("无线", "射频", "802.11b/g/n，2.4-2.4835GHz，最高300Mbps"),
               ("无线", "天线", "4根5dBi全向天线"),
               ("接口", "端口", "1个WAN，4个LAN，页面没写口速"))),
    third("NET-01286", "BL-D9101", UWDS, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个 WAN 加 4 个 LAN，没写口速",
          "太平洋历史页点名 BL-D9101。没有抄同页 BL-D9103 的 4 根天线和百兆口。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高300Mbps"),
               ("接口", "端口", "1个WAN，4个LAN，页面没写口速"))),
    third("NET-01288", "BL-F300", UF300, "电商详情",
          "2.4GHz 最高 300Mbps；1 个 WAN 加 4 个 LAN，有线 10/100；4 根天线",
          "电商参数表点名 BL-F300。有线速率写成 10/100Mbps，接口写成 1WAN+4LAN。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，最高300Mbps，2T2R"),
               ("无线", "天线", "4根，5dbi"),
               ("接口", "端口", "1个WAN加4个LAN，有线速率10/100Mbps"))),
    third("NET-01289", "BL-G5224", USW, "太平洋电脑网",
          "24 个千兆 RJ45；背板 48Gbps 写在规格文本里",
          "太平洋 24 口列表里 BL-G5224 自己的一行。没有抄 BL-G5224-FM 的 2 个 SFP。",
          rows(("交换", "端口", "24个10/100/1000Mbps RJ45，非模块化"),
               ("交换", "容量", "背板带宽48Gbps；10Mbps行写成14800pps"),
               ("交换", "地址表", "MAC 8K"))),
    third("NET-01290", "BL-H750AC", U144, "太平洋电脑网",
          "双频最高 750Mbps；1 个 WAN 加 4 个 LAN，没写口速",
          "太平洋历史页点名 BL-H750AC，频段是 2.4GHz 和 5GHz。口速没写。",
          rows(("无线", "射频", "802.11b/g/n/ac，2.4GHz和5GHz，最高750Mbps"),
               ("无线", "天线", "增益5dbi，页面没写根数"),
               ("接口", "端口", "1个WAN，4个LAN，页面没写口速"))),
    third("NET-01292", "BL-MP01", UMP01, "马可波罗",
          "便携路由；最高 150Mbps；1 个百兆 LAN/WAN 复用口",
          "商家参数表点名 BL-MP01。没有抄 BL-MP02 的尺寸。",
          rows(("无线", "射频", "802.11n/g/b，2.4-2.4835GHz，最高150Mbps"),
               ("无线", "天线", "内置天线"),
               ("接口", "端口", "1个10/100 LAN/WAN复用口，Mini USB 2.0"),
               ("结构", "尺寸", "85×32×17mm"),
               ("电源", "供电", "5V/500mA"))),
    third("NET-01293", "BL-MP02", UMP02, "中关村在线",
          "便携路由；最高 150Mbps；1 个百兆 LAN/WAN 复用口",
          "中关村在线参数表点名 BL-MP02。尺寸和 MP01 不同，没有混用。",
          rows(("无线", "射频", "802.11n/g/b，2.4-2.4835GHz，最高150Mbps"),
               ("无线", "天线", "内置天线"),
               ("接口", "端口", "1个10/100 LAN/WAN复用口"),
               ("结构", "尺寸", "28×82.6×13.6mm"))),
    third("NET-01295", "BL-S505", US505, "中关村在线",
          "5 个百兆口；背板 1Gbps 写在规格文本里",
          "中关村在线参数页点名 BL-S505。没有抄 BL-SG105 的千兆口。",
          rows(("交换", "端口", "5个口，传输速率10/100Mbps"),
               ("交换", "容量", "背板带宽1Gbps，存储转发"),
               ("交换", "地址表", "MAC 8K"),
               ("电源", "供电", "9V，0.5A"))),
    third("NET-01299", "BL-S8016S", US16, "中关村在线",
          "16 个口，传输速率 10/100；背板 3.2Gbps 写在规格文本里",
          "中关村在线这款自己的参数页写 16 个口。对比页曾经把旁边 8 口型号的描述贴过来，不采用。",
          rows(("交换", "端口", "16个口，传输速率10/100Mbps；接口介质只写了10Base-T"),
               ("交换", "容量", "背板带宽3.2Gbps；包转发率只列了10Mbps:14880pps"),
               ("交换", "地址表", "MAC 8K"))),
    third("NET-01300", "BL-S8024", USW, "太平洋电脑网",
          "24 个百兆口；背板写成 4.8，没有单位",
          "太平洋 24 口列表里 BL-S8024 自己的一行是快速以太网。没有抄 BL-G5224 的 48Gbps 和千兆口。",
          rows(("交换", "端口", "24口，10/100Base-T，传输速率10M/100Mbps"),
               ("交换", "容量", "背板带宽页面写成4.8，没有单位"),
               ("交换", "地址表", "MAC 8K"))),
    third("NET-01305", "BL-SG105", USG105, "中关村在线",
          "5 个千兆口",
          "中关村在线参数页点名 BL-SG105。背板没有数据，不补。标准栏写成 IEEE 802.3a，按原文保留。",
          rows(("交换", "端口", "5个千兆以太网接口，传输速率10/100/1000Mbps"),
               ("交换", "标准", "IEEE 802.3、IEEE 802.3a、IEEE 802.3ab、IEEE 802.3x"),
               ("交换", "地址表", "MAC 8K"),
               ("电源", "供电", "DC 5.5V，500mA，最大2.2W"))),
    third("NET-01306", "BL-SG108", USG108, "百科",
          "8 个千兆口",
          "百科规格表点名 BL-SG108，包装清单也写 8 口全千兆。没有采用把口数写成 8 到 16 口的商家页。",
          rows(("交换", "端口", "8个口，速度10/100/1000Mbps"),
               ("交换", "标准", "IEEE 802.3、802.3u、802.3ab、802.3x"),
               ("交换", "地址表", "MAC 4K"),
               ("结构", "尺寸", "160×95×28mm"))),
    third("NET-01309", "BL-SG108M", USG108M, "中关村在线",
          "8 个千兆口",
          "中关村在线参数页点名 BL-SG108M。没有抄 BL-SG108 的 4K 地址表，这一页写的是 8K。",
          rows(("交换", "端口", "8个10/100/1000Mbps端口"),
               ("交换", "标准", "含802.3ab、802.3z、802.1q；端口描述没有光纤口"),
               ("交换", "地址表", "MAC 8K"),
               ("电源", "供电", "DC 5V，1A，最大3W"))),
    third("NET-01312", "BL-WA01", UWA01, "太平洋电脑网",
          "便携路由；2.4GHz 11n；1 根内置天线；页面没写端口数",
          "太平洋参数页点名 BL-WA01。有线标准含 802.3ab，但没有端口数量，不把标准改写成口数。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz"),
               ("无线", "天线", "1根内置天线，2dBi"),
               ("接口", "有线标准", "IEEE 802.3、802.3u、802.3ab，页面没写端口数"),
               ("结构", "尺寸", "82×55×18mm"),
               ("电源", "供电", "DC 5V，500mA"))),
    third("NET-01313", "BL-WA02", UWA02, "太平洋电脑网",
          "2.4GHz 11n；1 个百兆 WAN 加 4 个百兆 LAN；内置天线",
          "太平洋参数页点名 BL-WA02。没有写无线速率，也不从 WA02-A 抄 300Mbps 和外置天线。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz"),
               ("无线", "天线", "内置天线，2dBi，页面没写根数"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"),
               ("结构", "尺寸", "149×115×28mm"))),
    third("NET-01314", "BL-WA02-A", UWDS, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "太平洋历史页有 BL-WA02-A 自己的一行。没有抄不带后缀的 BL-WA02 的内置天线。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，最高300Mbps"),
               ("无线", "天线", "2根外置天线，2dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01315", "BL-WA03", UWDS, "太平洋电脑网",
          "2.4GHz 11n；1 个百兆 WAN 加 4 个百兆 LAN；1 根内置天线",
          "太平洋历史页点名 BL-WA03，没有写速率。没有抄 BL-WA03-A 的 150Mbps 和外置天线。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，页面没写速率"),
               ("无线", "天线", "1根内置天线，2dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01316", "BL-WA03-A", UWDS, "太平洋电脑网",
          "2.4GHz 最高 150Mbps；1 个百兆 WAN 加 4 个百兆 LAN；1 根外置天线",
          "太平洋历史页有 BL-WA03-A 自己的一行。没有抄 BL-WA03-A1 的 5dBi。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，最高150Mbps"),
               ("无线", "天线", "1根外置全向天线，2dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01318", "BL-WH01-G1", UWDS, "太平洋电脑网",
          "最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根内置天线",
          "太平洋历史页点名 BL-WH01-G1。标准栏有 802.11a，工作频段只写 2.4GHz，不把 11a 写成 5GHz。",
          rows(("无线", "射频", "标准栏写了802.11a/b/g/n，工作频段只写2.4GHz，最高300Mbps"),
               ("无线", "天线", "2根内置天线，12dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01319", "BL-WH01-N1", UWDS, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根内置天线",
          "太平洋历史页有 BL-WH01-N1 自己的一行，标准是 802.11b/g/n。没有抄 G1 的 802.11a。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高300Mbps"),
               ("无线", "天线", "2根内置天线，12dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01321", "BL-WP02", UWP, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根天线",
          "太平洋历史页点名 BL-WP02，增益 3dBi。没有抄 BL-WP02G 的 5dBi。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，最高300Mbps"),
               ("无线", "天线", "2根全向天线，3dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01322", "BL-WP02G", UWDS, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "太平洋历史页点名 BL-WP02G，增益 5dBi，有线速率 100Mbps。没有抄 BL-WP02-G1。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，最高300Mbps，传输功率最高20dBm"),
               ("无线", "天线", "2根外置全向天线，5dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100，有线速率100Mbps"))),
]
UNWRITTEN = [
    miss("NET-01291", "BL-MiFi301", "待核", UMIFI,
         "同一页属性写最高 300Mbps 且天线可拆，规格表写 150Mbps 和内置天线。不选。"),
    miss("NET-01294", "BL-S205", "待核", US205,
         "中关村在线写成 4 个百兆口，其它参数又写成 PCI 4 口交换机卡。形态对不上，不写。"),
    miss("NET-01287", "BL-DA01", "待核", UDA,
         "同一篇先写 11ac、最高 1750Mbps，参数表又写 802.11b/g/n、150Mbps 和 1 个百兆 LAN。不选。"),
    miss("NET-01320", "BL-WP01", "待核", UWP01,
         "正文写 4 个百兆 LAN，标准栏同时列了 802.3ab。不把口改成千兆。"),
]
UNWRITTEN += [
    miss(sid, model, "仍未找到", "", basis)
    for sid, model, basis in [
        ("NET-01279", "BL-AP01", "产品库只有报价，没有这只 AP 的端口。"),
        ("NET-01280", "BL-AP01-N1", "没有找到带 N1 后缀的独立规格。不从 BL-AP01 抄。"),
        ("NET-01281", "BL-AP02", "产品库只有报价，没有端口。"),
        ("NET-01282", "BL-AP02-N1", "没有找到带 N1 后缀的独立规格。"),
        ("NET-01283", "BL-AP03", "产品库只有报价，没有端口。"),
        ("NET-01284", "BL-AP031", "产品库只有报价，没有端口。"),
        ("NET-01285", "BL-AP2000", "没有找到 BL-AP2000 自己的规格页。"),
        ("NET-01296", "BL-S505-U", "没有找到带 U 后缀的独立规格。不从 BL-S505 抄。"),
        ("NET-01297", "BL-S508", "厂商目录只有名字，没有端口数。"),
        ("NET-01298", "BL-S8016", "没有找到不带 S 的 BL-S8016 规格页。不从 BL-S8016S 抄。"),
        ("NET-01301", "BL-S805", "没有找到 BL-S805 自己的端口页。"),
        ("NET-01302", "BL-S805-U", "没有找到带 U 后缀的独立规格。"),
        ("NET-01303", "BL-S808", "厂商目录只有名字，没有端口数。"),
        ("NET-01304", "BL-SG008-M", "没有找到 BL-SG008-M 自己的规格页。"),
        ("NET-01307", "BL-SG108-2", "没有找到带 -2 后缀的独立规格。不从 BL-SG108 抄。"),
        ("NET-01308", "BL-SG108-2M", "没有找到带 -2M 后缀的独立规格。不从 BL-SG108M 抄。"),
        ("NET-01310", "BL-T9100", "产品库只有报价，没有端口。"),
        ("NET-01311", "BL-W1210", "产品库只有报价，没有端口。"),
        ("NET-01317", "BL-WB01", "没有找到 BL-WB01 自己的规格页。"),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1273, 1323)]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "SFP" in text["NET-01289"] or "1000" not in text["NET-01289"]:
        raise RuntimeError("G5224 混了光口")
    if "1000" in text["NET-01300"] or "48" in text["NET-01300"] or "4.8" not in text["NET-01300"]:
        raise RuntimeError("S8024 抄了千兆")
    if "1000" in text["NET-01295"] or "5个" not in text["NET-01295"]:
        raise RuntimeError("S505 口数不对")
    if "8个" in text["NET-01299"] or "16个" not in text["NET-01299"] or "1000" in text["NET-01299"]:
        raise RuntimeError("S8016S 口数不对")
    if "16个" in text["NET-01306"] or "1000" not in text["NET-01306"]:
        raise RuntimeError("SG108 口数不对")
    if "4K" in text["NET-01309"] or "8个" not in text["NET-01309"]:
        raise RuntimeError("SG108M 抄了地址表")
    if "10/100" in text["NET-01276"] or "10/100" in text["NET-01286"] or "10/100" in text["NET-01290"]:
        raise RuntimeError("没写口速的型号被补了百兆")
    if "WAN" in text["NET-01277"]:
        raise RuntimeError("980H 被补了 WAN")
    if "5dBi" in text["NET-01275"]:
        raise RuntimeError("845R 增益被改写")
    if "150" in text["NET-01315"] or "内置" not in text["NET-01315"]:
        raise RuntimeError("WA03 抄了后缀")
    if "5dBi" in text["NET-01316"] or "150" not in text["NET-01316"]:
        raise RuntimeError("WA03-A 抄了 A1")
    if "5dBi" in text["NET-01321"] or "3dBi" not in text["NET-01321"]:
        raise RuntimeError("WP02 抄了 WP02G")
    if "3dBi" in text["NET-01322"] or "5dBi" not in text["NET-01322"]:
        raise RuntimeError("WP02G 抄了 WP02")
    if "802.11a" not in text["NET-01318"] or "5GHz" in text["NET-01318"]:
        raise RuntimeError("WH01-G1 频段被改写")
    if "802.11a" in text["NET-01319"]:
        raise RuntimeError("WH01-N1 抄了 11a")
    if "4个" in text["NET-01292"] or "85" not in text["NET-01292"]:
        raise RuntimeError("MP01 不对")
    if "4个" in text["NET-01293"] or "28×" not in text["NET-01293"]:
        raise RuntimeError("MP02 不对")
    if "4个" in text["NET-01312"] or "10/100" in text["NET-01312"]:
        raise RuntimeError("WA01 被补了端口")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"三方": 27, "待核": 4, "仍未找到": 19}:
        raise RuntimeError(counts)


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
    prices = {}
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type="三方", channel_note=row["note"], remark=row["basis"],
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = "C"
        device.source_url = row["url"]
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, rack = prices[row["standard_id"]]
        if (device.template_id, device.original_price, device.rack_units) != (template_id, original_price, rack):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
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
    if detail.max_row != 968 or detail.cell(968, 2).value != "NET-01272" or detail.cell(919, 2).value != "NET-01221":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 203 or pending.max_row != 88 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
            third_added += 1
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 1018 or detail.cell(969, 2).value != "NET-01273" or detail.cell(1018, 2).value != "NET-01322":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if detail.cell(968, 2).value != "NET-01272" or third_added != 27 or pending_added != 4:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 230 or pending.max_row != 92 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01273 至 NET-01322 这 50 条：完全匹配 0，系列级参数 0，三方 27，仍未找到 19，待核 4，并入别名 0。MiFi301、S205、DA01、WP01 口径冲突未写。")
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

"""补 NET-01928 到 NET-02024 里还没有规格页的 50 条。

跳过已有规格的 47 条。PoE、光口和 40G/100G 后缀没有独立列时不混抄。
"""
from __future__ import annotations

import os
import shutil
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
BATCH = "网络规格补采20261216-b29"
DP = "迪普/Dptech"
FT = "飞塔/Fortinet"
DJ = "东进/DONGJIN"
VL = "飞鱼星/VOLANS"
NS = "东软/Neusoft"
KY = "东土/KYLAND"
DC = "敦崇/DunChong"
TMP = Path("/tmp/spec50y")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PDFS = {
    "fsdc": (TMP / "fs-dc.pdf", "网络-飞塔/fortiswitch-data-center.pdf"),
    "fssa": (TMP / "fs-sa2.pdf", "网络-飞塔/fortiswitch-secure-access.pdf"),
}
UDC = "https://www.fortinet.com/content/dam/fortinet/assets/data-sheets/FortiSwitch_Data_Center_Series.pdf"
USA = "https://www.firewalls.com/pub/media/wysiwyg/datasheets/Fortinet/FortiSwitch_Secure_Access_Series.pdf"
UFSR = "https://www.fortinet.com/content/dam/fortinet/assets/data-sheets/FortiSwitchRugged.pdf"
ULSW = "https://www.dptech.com/index.php?a=lists&c=index&catid=584&m=content"
UXR = "https://www.dptech.com/index.php?a=lists&c=index&catid=597&m=content"
UENAC = "https://www.donjin.com/product2/332.shtml"
UKY = "https://kyland.com.cn/products/Layer3Backbone.html?page=1"
UVOL = "http://www.adslr.com/products/31.html"
UCQ = "https://detail.zol.com.cn/1353/1352647/param.shtml"
U24 = "https://detail.zol.com.cn/1353/1352650/param.shtml"
U8GT = "https://detail.zol.com.cn/switches/index1277835.shtml"
U32 = "https://detail.zol.com.cn/switches/index1352649.shtml"
UQXP = "https://detail.zol.com.cn/1278/1277832/param.shtml"
UVN = "https://www.v-network.net/zh/products/lsw6600-series"
UP1 = "https://detail.zol.com.cn/wireless_router/index392871.shtml"
UP2 = "https://detail.zol.com.cn/ProductComp_param_1136208.html"
UP3 = "https://detail.zol.com.cn/wireless_router/index1169934.shtml"
UP4 = "https://detail.zol.com.cn/1179/1178117/param.shtml"
UP4C = "https://detail.zol.com.cn/wireless_router/index1281199.shtml"
SKIPPED = {
    "NET-01934", "NET-01935", "NET-01936", "NET-01937", "NET-01938", "NET-01939", "NET-01941",
    "NET-01942", "NET-01947", "NET-01948", "NET-01950", "NET-01951", "NET-01952", "NET-01953",
    "NET-01955", "NET-01957", "NET-01959", "NET-01960", "NET-01961", "NET-01962", "NET-01963",
    "NET-01964", "NET-01965", "NET-01966", "NET-01967", "NET-01972", "NET-01975", "NET-01979",
    "NET-01980", "NET-01981", "NET-01985", "NET-01986", "NET-01987", "NET-01990", "NET-01991",
    "NET-01992", "NET-01993", "NET-01994", "NET-01995", "NET-01996", "NET-01997", "NET-01998",
    "NET-02004", "NET-02014", "NET-02015", "NET-02016", "NET-02018",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf, rack=1.0, brand=FT):
    return item(
        standard_id=standard_id, model=model, disposition="系列级参数", url=url, brand=brand,
        source_name="Fortinet", source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="厂商规格书该型号列。", basis=basis,
        summary=summary, fields=fields,
    )


def exact(standard_id, model, url, summary, basis, fields, brand, source_name):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url, brand=brand,
        source_name=source_name, source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="厂商产品页点名该型号。", basis=basis,
        summary=summary, fields=fields,
    )


def third(standard_id, model, url, summary, basis, fields, brand):
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url, brand=brand,
        source_name="中关村在线", source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note="参数站页面，低置信。", basis=basis,
        summary=summary, fields=fields,
    )


def miss(standard_id, model, basis, url=None, disposition="仍未找到", brand=DP):
    return item(standard_id=standard_id, model=model, disposition=disposition, url=url, basis=basis, brand=brand)


WRITTEN = [
    series("NET-01956", "FS-1024E", UDC,
           "1RU；24 个万兆 SFP+ 加 2 个 100G QSFP28；交换容量 880Gbps 写在规格文本里",
           "数据中心规格书的 1024E 列是光口。没有抄 T1024E 的电口，也没有抄 T1024F-FPOE 的 PoE。内存 8GB 不记成缓存。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "24x 10G/1G SFP+/SFP ports and 2x 100G/40G QSFP28/QSFP+ ports"),
                ("性能", "交换", "Switching Capacity 880 Gbps, 1309 Mpps"),
                ("电源", "功耗", "Power Consumption Maximum 176 W"),
                ("系统", "内存", "Memory 8GB DDR4")),
           "fsdc"),
    series("NET-01958", "FS-T1024E", UDC,
           "1RU；24 个万兆电口加 2 个 100G QSFP28；交换容量 880Gbps 写在规格文本里",
           "T1024E 列是电口，最大功耗 128W。没有抄 1024E 的 SFP+，也没有抄 T1024F-FPOE 的 PoE。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "24x 10G/5G/2.5G/1G/100M BASE-T ports and 2x 100G/40G QSFP28/QSFP+ ports"),
                ("性能", "交换", "Switching Capacity 880 Gbps, 1309 Mpps"),
                ("电源", "功耗", "Power Consumption Maximum 128 W"),
                ("系统", "内存", "Memory 8GB DDR4")),
           "fsdc"),
    series("NET-01976", "FS-108E", USA,
           "桌面；7 个千兆电口、1 个可受电千兆口和 2 个 SFP；交换容量 20Gbps 写在规格文本里",
           "108E 列写 Desktop，没有对外 PoE。没有抄 108E-POE 的 4 个 PoE 口和 65W。高度不改。",
           rows(("结构", "形态", "Desktop"),
                ("接口", "端口", "7x GE RJ45, 1x GE/POE-PD RJ45, and 2x GE SFP"),
                ("电源", "PoE", "PoE ports 0"),
                ("性能", "交换", "Switching Capacity 20 Gbps, 30 Mpps")),
           "fssa", None),
    series("NET-01978", "FS-108E-POE", USA,
           "1RU；8 个千兆电口加 2 个 SFP，其中 4 个 PoE，预算 65W",
           "108E-POE 列是 4 个 802.3af/at 口和 65W。没有抄 FPOE 的 8 个 PoE 口和 130W。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "8x GE RJ45 and 2x GE SFP"),
                ("电源", "PoE", "4 (802.3af/at), PoE budget 65 W"),
                ("性能", "交换", "Switching Capacity 20 Gbps, 30 Mpps")),
           "fssa"),
    series("NET-01977", "FS-108E-FPOE", USA,
           "1RU；8 个千兆电口加 2 个 SFP，8 个口都可 PoE，预算 130W",
           "108E-FPOE 列是 8 个 PoE 口和 130W。没有抄 POE 款的 4 口和 65W。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "8x GE RJ45 and 2x GE SFP"),
                ("电源", "PoE", "8 (802.3af/at), PoE budget 130 W"),
                ("性能", "交换", "Switching Capacity 20 Gbps, 30 Mpps")),
           "fssa"),
    series("NET-01982", "FS-124E", USA,
           "1RU；24 个千兆电口加 4 个 SFP；交换容量 56Gbps 写在规格文本里",
           "124E 列的 PoE 口数是 0。没有抄 124E-POE 的 12 口 185W，也没有抄 FPOE 的 370W。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "24x GE RJ45 and 4x GE SFP"),
                ("电源", "PoE", "PoE ports 0"),
                ("性能", "交换", "Switching Capacity 56 Gbps, 83 Mpps")),
           "fssa"),
    series("NET-01984", "FS-124E-POE", USA,
           "1RU；24 个千兆电口加 4 个 SFP，其中 12 个 PoE，预算 185W",
           "124E-POE 列是 12 个 PoE 口和 185W。没有抄 FPOE 的 24 口和 370W。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "24x GE RJ45 and 4x GE SFP"),
                ("电源", "PoE", "12 (802.3af/at), PoE budget 185 W"),
                ("性能", "交换", "Switching Capacity 56 Gbps, 83 Mpps")),
           "fssa"),
    series("NET-01983", "FS-124E-FPOE", USA,
           "1RU；24 个千兆电口加 4 个 SFP，24 个口都可 PoE，预算 370W",
           "订货行同时写 FortiSwitch 124E-FPOE 和 FS-124E-FPOE。这一列是 24 个 PoE 口和 370W。没有抄 POE 款的 12 口和 185W。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "24x GE RJ45 and 4x GE SFP"),
                ("电源", "PoE", "24 (802.3af/at), PoE budget 370 W"),
                ("性能", "交换", "Switching Capacity 56 Gbps, 83 Mpps")),
           "fssa"),
    series("NET-01973", "FortiSwitch 124E-FPOE", USA,
           "1RU；24 个千兆电口加 4 个 SFP，24 个口都可 PoE，预算 370W",
           "规格书订货行把 FortiSwitch 124E-FPOE 和 FS-124E-FPOE 写成同一台。参数用 FPOE 列，不另抄 POE 款。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "24x GE RJ45 and 4x GE SFP"),
                ("电源", "PoE", "24 (802.3af/at), PoE budget 370 W"),
                ("性能", "交换", "Switching Capacity 56 Gbps, 83 Mpps")),
           "fssa"),
    series("NET-01988", "FS-148E", USA,
           "1RU；48 个千兆电口加 4 个 SFP；交换容量 104Gbps 写在规格文本里",
           "148E 列没有 PoE。没有抄 148E-POE 的 24 个 PoE 口和 370W。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "48x GE RJ45 and 4x GE SFP"),
                ("电源", "PoE", "PoE ports 0"),
                ("性能", "交换", "Switching Capacity 104 Gbps, 155 Mpps")),
           "fssa"),
    series("NET-01989", "FS-148E-POE", USA,
           "1RU；48 个千兆电口加 4 个 SFP，其中 24 个 PoE，预算 370W",
           "148E-POE 列是 24 个 PoE 口，不是 48 个口都供电。预算 370W。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "48x GE RJ45 and 4x GE SFP"),
                ("电源", "PoE", "24 (802.3af/at), PoE budget 370 W"),
                ("性能", "交换", "Switching Capacity 104 Gbps, 155 Mpps")),
           "fssa"),
    series("NET-01974", "FortiSwitch 148E-POE", USA,
           "1RU；48 个千兆电口加 4 个 SFP，其中 24 个 PoE，预算 370W",
           "规格书订货行把 FortiSwitch 148E-POE 和 FS-148E-POE 写成同一台。PoE 仍是 24 口，不是 48 口。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "48x GE RJ45 and 4x GE SFP"),
                ("电源", "PoE", "24 (802.3af/at), PoE budget 370 W"),
                ("性能", "交换", "Switching Capacity 104 Gbps, 155 Mpps")),
           "fssa"),
    series("NET-01968", "FS-524D", USA,
           "1RU；24 个千兆电口、4 个万兆 SFP+ 和 2 个 40G QSFP；交换容量 288Gbps 写在规格文本里",
           "524D 列没有 PoE。冗余电源写的是选配，不记成已安装。没有抄 548D 的 48 个电口和 336Gbps。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "24 GE/RJ45 ports, 4x 10 GE SFP+ ports and 2x 40 GE QSFP"),
                ("电源", "PoE", "PoE ports N/A"),
                ("性能", "交换", "Switching Capacity 288 Gbps, 428 Mpps")),
           "fssa"),
    series("NET-01969", "FS-524D-FPOE", USA,
           "1RU；24 个千兆电口可 PoE，预算 400W；另有 4 个万兆 SFP+ 和 2 个 40G QSFP",
           "524D-FPOE 列是 24 个 PoE 口和 400W。没有抄 548D-FPOE 的 48 个 PoE 口和 750W。选配电源不记成已安装。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "24 GE/RJ45 ports, 4x 10 GE SFP+ ports and 2x 40 GE QSFP"),
                ("电源", "PoE", "24 (802.3af/at), PoE budget 400 W"),
                ("性能", "交换", "Switching Capacity 288 Gbps, 428 Mpps")),
           "fssa"),
    series("NET-01970", "FS-548D", USA,
           "1RU；48 个千兆电口、4 个万兆 SFP+ 和 2 个 40G QSFP；交换容量 336Gbps 写在规格文本里",
           "548D 列没有 PoE。没有抄 524D 的 24 个电口和 288Gbps。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "48x GE/RJ45 ports, 4x 10 GE SFP+ ports and 2x 40 GE QSFP"),
                ("电源", "PoE", "PoE ports N/A"),
                ("性能", "交换", "Switching Capacity 336 Gbps, 512 Mpps")),
           "fssa"),
    series("NET-01971", "FS-548D-FPOE", USA,
           "1RU；48 个千兆电口可 PoE，预算 750W；另有 4 个万兆 SFP+ 和 2 个 40G QSFP",
           "548D-FPOE 列是 48 个 PoE 口和 750W。没有抄 524D-FPOE 的 24 口和 400W。",
           rows(("结构", "高度", "1 RU Rack Mount"),
                ("接口", "端口", "48x GE/RJ45 ports, 4x 10 GE SFP+ ports and 2x 40 GE QSFP"),
                ("电源", "PoE", "48 (802.3af/at), PoE budget 750 W"),
                ("性能", "交换", "Switching Capacity 336 Gbps, 512 Mpps")),
           "fssa"),
    exact("NET-01943", "ENAC-8000", UENAC,
          "POS 网控器；单板最多 120 路、整机最多 600 路并发，这两个上限留在规格文本里",
          "东进产品页把型号写成 eNAC-8000。单板最多 4E1、整机最多 20E1，单包最多 4K。页面没有写 U，高度不改。",
          rows(("用途", "设备", "POS 支付网控器，支持 FSK 和 Modem，以及 ISDN、No.7、IMS/NGN"),
               ("容量", "并发", "单板最大 120 路并发，整机最大 600 路并发"),
               ("容量", "中继", "单板最大容量 4E1，整机最大容量 20E1，单包最大 4K")),
          DJ, "东进"),
    third("NET-01928", "LSW6600-24XGS4CQ-G", U24,
          "24 个万兆 SFP+ 加 4 个 100G QSFP28；转发 1400Mpps；交换容量 2.56Tbps/25.6Tbps 写在参数文本里",
          "官网现表没有这个订货号。中关村在线参数页点名 LSW6600-24XGS4CQ-G。两个交换容量都保留。44 mm 不写成 U。没有抄 48 口款。",
          rows(("接口", "端口", "24个万兆光口（SFP+），4个100G接口（QSFP28）"),
               ("性能", "交换", "包转发率 1400Mpps，交换容量 2.56Tbps/25.6Tbps")),
          DP),
    third("NET-01929", "LSW6600-48XGS6CQ", UCQ,
          "48 个万兆 SFP+ 加 6 个 100G 口；转发 2000Mpps；交换容量 4.8Tbps/80Tbps 写在参数文本里",
          "中关村在线参数页点名 LSW6600-48XGS6CQ，100G 口写成 QSFP+。没有抄 40G 的 6QXP。两个交换容量都保留。",
          rows(("接口", "端口", "48个万兆光口（SFP+），6个100G光口（QSFP+）"),
               ("性能", "交换", "包转发率 2000Mpps，交换容量 4.8Tbps/80Tbps"),
               ("电源", "功率", "250W")),
          DP),
    third("NET-01932", "LSW6600-8GT24XGS", U8GT,
          "8 个千兆电口加 24 个万兆 SFP+；转发 372Mpps；功耗 130W",
          "中关村在线产品页点名 LSW6600-8GT24XGS。没有抄 8GT32XGS-G 的 32 个光口和 1080Mpps。44 mm 不写成 U。",
          rows(("接口", "端口", "8个千兆电口（RJ45），24个万兆光口（SFP+）"),
               ("性能", "转发", "包转发率 372Mpps"),
               ("电源", "功率", "130W，尺寸 440×420×44mm")),
          DP),
    third("NET-01933", "LSW6600-8GT32XGS-G", U32,
          "8 个千兆电口加 32 个万兆 SFP+；转发 1080Mpps；功耗 250W",
          "中关村在线产品页点名 LSW6600-8GT32XGS-G。没有抄 8GT24XGS 的 24 个光口和 372Mpps。",
          rows(("接口", "端口", "32个万兆光口（SFP+），8个千兆接口（RJ45）"),
               ("性能", "转发", "包转发率 1080Mpps"),
               ("电源", "功率", "250W")),
          DP),
    third("NET-02011", "P1（360安全路由器）", UP1,
          "单频 300Mbps；1 个百兆 WAN 和 4 个百兆 LAN；2 根 5dBi 天线",
          "中关村在线页面标题是 360 P1（360安全路由器）。没有抄 P2 5G 的 1167Mbps 和 5GHz。",
          rows(("无线", "速率", "最高传输速率 300Mbps，IEEE 802.11N"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("无线", "天线", "2根外置天线，5dBi")),
          VL),
    third("NET-02012", "P2（360安全路由器5G）", UP2,
          "双频 1167Mbps；1 个百兆 WAN 和 4 个百兆 LAN；运行内存 128MB",
          "参数对比页的列名是 360 P2（360安全路由器5G）。网口仍是百兆。128MB 是运行内存，不记成缓存。没有抄 P1 的 300Mbps。",
          rows(("无线", "速率", "最高传输速率 1167Mbps，双频 2.4GHz 和 5GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口，1个USB接口"),
               ("系统", "内存", "运行内存 128MB DDR2")),
          VL),
    third("NET-02020", "安全路由 P3", UP3,
          "双频 1167Mbps；1 个千兆 WAN；4 根 6dBi 天线",
          "中关村在线页面点名 360 安全路由 P3。LAN 栏原文是 3个10/100/100Mbps，按原文保留。没有抄 P4 的 4 个千兆 LAN。",
          rows(("无线", "速率", "最高传输速率 1167Mbps，双频 2.4GHz 和 5GHz"),
               ("接口", "端口", "1个10/100/1000Mbps WAN口，3个10/100/100Mbps LAN口，1个USB2.0接口"),
               ("无线", "天线", "4根外置天线，6dBi")),
          VL),
    third("NET-02021", "安全路由 P4", UP4,
          "双频 1167Mbps；1 个千兆 WAN 和 4 个千兆 LAN；4 根 6dBi 天线",
          "中关村在线参数页点名 360 安全路由 P4。没有抄 P4C 的 1200Mbps 和 3 个 LAN。",
          rows(("无线", "速率", "最高传输速率 1167Mbps，双频 2.4GHz 和 5GHz"),
               ("接口", "端口", "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口，1个USB 2.0"),
               ("无线", "天线", "4根外置天线，6dBi")),
          VL),
    third("NET-02022", "安全路由 P4C", UP4C,
          "双频 1200Mbps；1 个千兆 WAN 和 3 个千兆 LAN；4 根 6dBi 天线",
          "中关村在线页面点名 360 安全路由 P4C。没有抄 P4 的 4 个 LAN 和 1167Mbps。页面上的 DC 2V 和 1.5A 对不齐，电源不写入。",
          rows(("无线", "速率", "最高传输速率 1200Mbps，双频 2.4GHz 和 5GHz"),
               ("接口", "端口", "1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口，1个USB 2.0"),
               ("无线", "天线", "4根外置天线，6dBi")),
          VL),
]
UNWRITTEN = [
    miss("NET-01930", "LSW6600-48XGS6QXP",
         "中关村在线写转发 1200/1440Mpps。经销商页同一型号写 1200/1740Mpps。两个转发率对不上，不选一个写入。端口都写 48 个万兆加 6 个 40G，先待核。",
         UQXP, "待核"),
    miss("NET-01931", "LSW6600-48XGS6QXP-G", "官网现表和中关村在线都没有点名带 -G 的 48XGS6QXP。不把不带 -G 的参数抄过来。", ULSW),
    miss("NET-01940", "XR60-A20", "官网规格表只列 XR60-A5 和 XR60-A12，旧彩页还有 A3。没有 A20，不把 A12 抄过来。", UXR),
    miss("NET-01944", "ADSG3000-ACR", "没有查到点名 ADSG3000-ACR 的规格页。", None, "仍未找到", NS),
    miss("NET-01945", "ADSG9000", "没有查到点名 ADSG9000 的规格页。", None, "仍未找到", NS),
    miss("NET-01946", "ADSG6000", "没有查到点名 ADSG6000 的规格页。", None, "仍未找到", NS),
    miss("NET-01949", "SICOM6424XG", "东土产品目录有 SICOM6424SM 和 SICOM6432G，没有 SICOM6424XG。不把相邻型号抄过来。", UKY, "仍未找到", KY),
    miss("NET-01954", "SR5006", "没有查到点名敦崇 SR5006 的规格页。", None, "仍未找到", DC),
    miss("NET-01999", "FSR-112D-POE",
         "现行 FortiSwitch Rugged 规格书只列 FSR-112F-POE，没有 FSR-112D-POE。D 和 F 不是同一列，不写入。",
         UFSR, "待核", FT),
]
UNWRITTEN += [
    miss(sid, model, "飞鱼星历史型号页和现行产品页都没有点名这个型号。", UVOL, "仍未找到", VL)
    for sid, model in [
        ("NET-02000", "6200"),
        ("NET-02001", "6300"),
        ("NET-02002", "4900GP"),
        ("NET-02003", "AC19"),
        ("NET-02005", "C301(360安全路由器)"),
        ("NET-02006", "F1"),
        ("NET-02007", "F1+"),
        ("NET-02008", "G1"),
        ("NET-02009", "G3"),
        ("NET-02010", "G7"),
        ("NET-02013", "P30"),
        ("NET-02017", "P912-W"),
        ("NET-02019", "安全路由 P0"),
        ("NET-02023", "安全路由 T2"),
        ("NET-02024", "安全路由 T3"),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1928, 2025) if f"NET-{num:05d}" not in SKIPPED]
    if len(expect) != 50 or len(SKIPPED) != 47 or sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect:
        raise RuntimeError(f"不是这 50 条: {sorted(set(expect) - set(ids))} extra {sorted(set(ids) - set(expect))}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "SFP+/SFP" not in text["NET-01956"] or "176 W" not in text["NET-01956"] or "BASE-T" in text["NET-01956"] or "128 W" in text["NET-01956"]:
        raise RuntimeError("1024E 抄了电口款")
    if "BASE-T" not in text["NET-01958"] or "128 W" not in text["NET-01958"] or "SFP+/SFP" in text["NET-01958"] or "176 W" in text["NET-01958"]:
        raise RuntimeError("T1024E 抄了光口款")
    if "Desktop" not in text["NET-01976"] or "PoE ports 0" not in text["NET-01976"] or "65 W" in text["NET-01976"] or "1 RU" in text["NET-01976"]:
        raise RuntimeError("108E 写成了 PoE 或机架")
    if "65 W" not in text["NET-01978"] or "4 (802.3af/at)" not in text["NET-01978"] or "130 W" in text["NET-01978"]:
        raise RuntimeError("108E-POE 抄了 FPOE")
    if "130 W" not in text["NET-01977"] or "8 (802.3af/at)" not in text["NET-01977"] or "65 W" in text["NET-01977"]:
        raise RuntimeError("108E-FPOE 抄了 POE")
    if "PoE ports 0" not in text["NET-01982"] or "56 Gbps" not in text["NET-01982"] or "185 W" in text["NET-01982"] or "370 W" in text["NET-01982"]:
        raise RuntimeError("124E 写了 PoE")
    if "185 W" not in text["NET-01984"] or "12 (802.3af/at)" not in text["NET-01984"] or "370 W" in text["NET-01984"]:
        raise RuntimeError("124E-POE 抄了 FPOE")
    if "370 W" not in text["NET-01983"] or "24 (802.3af/at)" not in text["NET-01983"] or "185 W" in text["NET-01983"]:
        raise RuntimeError("124E-FPOE 抄了 POE")
    if text["NET-01973"] != text["NET-01983"]:
        raise RuntimeError("FortiSwitch 124E-FPOE 和 FS-124E-FPOE 不是同一列")
    if "PoE ports 0" not in text["NET-01988"] or "104 Gbps" not in text["NET-01988"] or "370 W" in text["NET-01988"]:
        raise RuntimeError("148E 写了 PoE")
    if "24 (802.3af/at)" not in text["NET-01989"] or "370 W" not in text["NET-01989"] or "48 (802.3af/at)" in text["NET-01989"]:
        raise RuntimeError("148E-POE 写成了 48 口供电")
    if text["NET-01974"] != text["NET-01989"]:
        raise RuntimeError("FortiSwitch 148E-POE 和 FS-148E-POE 不是同一列")
    if "24 GE/RJ45" not in text["NET-01968"] or "288 Gbps" not in text["NET-01968"] or "400 W" in text["NET-01968"] or "48x" in text["NET-01968"]:
        raise RuntimeError("524D 抄了 548D 或 PoE")
    if "400 W" not in text["NET-01969"] or "24 (802.3af/at)" not in text["NET-01969"] or "750 W" in text["NET-01969"] or "336 Gbps" in text["NET-01969"]:
        raise RuntimeError("524D-FPOE 抄了 548D")
    if "48x GE/RJ45" not in text["NET-01970"] or "336 Gbps" not in text["NET-01970"] or "750 W" in text["NET-01970"] or "288 Gbps" in text["NET-01970"]:
        raise RuntimeError("548D 抄了 524D 或 PoE")
    if "750 W" not in text["NET-01971"] or "48 (802.3af/at)" not in text["NET-01971"] or "400 W" in text["NET-01971"]:
        raise RuntimeError("548D-FPOE 抄了 524D")
    if "120 路" not in text["NET-01943"] or "20E1" not in text["NET-01943"]:
        raise RuntimeError("ENAC-8000 缺容量")
    if "1400Mpps" not in text["NET-01928"] or "QSFP28" not in text["NET-01928"] or "2000Mpps" in text["NET-01928"] or "48个万兆" in text["NET-01928"]:
        raise RuntimeError("24XGS4CQ-G 抄了 48 口")
    if "2000Mpps" not in text["NET-01929"] or "100G" not in text["NET-01929"] or "40G" in text["NET-01929"] or "1400Mpps" in text["NET-01929"]:
        raise RuntimeError("48XGS6CQ 抄了 40G 款")
    if "372Mpps" not in text["NET-01932"] or "24个万兆" not in text["NET-01932"] or "1080Mpps" in text["NET-01932"] or "32个万兆" in text["NET-01932"]:
        raise RuntimeError("8GT24XGS 抄了 32 口")
    if "1080Mpps" not in text["NET-01933"] or "32个万兆" not in text["NET-01933"] or "372Mpps" in text["NET-01933"] or "24个万兆" in text["NET-01933"]:
        raise RuntimeError("8GT32XGS-G 抄了 24 口")
    if "300Mbps" not in text["NET-02011"] or "1167Mbps" in text["NET-02011"] or "5GHz" in text["NET-02011"]:
        raise RuntimeError("P1 抄了 P2")
    if "1167Mbps" not in text["NET-02012"] or "5GHz" not in text["NET-02012"] or "300Mbps" in text["NET-02012"] or "10/100/1000Mbps WAN" in text["NET-02012"]:
        raise RuntimeError("P2 抄了 P1 或千兆口")
    if "10/100/100Mbps" not in text["NET-02020"] or "4个10/100/1000Mbps LAN" in text["NET-02020"]:
        raise RuntimeError("P3 抄了 P4")
    if "4个10/100/1000Mbps LAN" not in text["NET-02021"] or "1200Mbps" in text["NET-02021"] or "3个10/100/1000Mbps LAN" in text["NET-02021"]:
        raise RuntimeError("P4 抄了 P4C")
    if "1200Mbps" not in text["NET-02022"] or "3个10/100/1000Mbps LAN" not in text["NET-02022"] or "1167Mbps" in text["NET-02022"]:
        raise RuntimeError("P4C 抄了 P4")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 1, "系列级参数": 16, "三方": 9, "待核": 2, "仍未找到": 22}:
        raise RuntimeError(counts)
    for row in WRITTEN + UNWRITTEN:
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (source, relative) in PDFS.items():
        data = source.read_bytes()
        if not data.startswith(b"%PDF-") or len(data) < 10000:
            raise RuntimeError(relative)
        for root in PDF_ROOTS:
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or dest.read_bytes()[:5] != b"%PDF-":
                shutil.copyfile(source, dest)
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
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r} {device.spec_product_id}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for standard_id in SKIPPED:
        kept = one(db, standard_id)
        if not kept.spec_product_id or kept.is_archived:
            raise RuntimeError(f"{standard_id} 不是已有规格")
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
        template_id, original_price, old_rack = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(expect_rack or 0):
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
    if detail.max_row != 1468 or detail.cell(1468, 2).value != "NET-01927" or detail.cell(1419, 2).value != "NET-01855" or detail.cell(1418, 2).value != "NET-01854":
        raise SystemExit("明细边界不对")
    if third_ws.max_row != 302 or pending.max_row != 158 or alias.max_row != 31 or detail.cell(440, 5).value != "写法偏差改名":
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1468, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = PDFS[row["pdf"]][1] if row.get("pdf") else None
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
    new_ids = [detail.cell(row, 2).value for row in range(1469, 1519)]
    if detail.max_row != 1518 or detail.cell(1469, 2).value != "NET-01928" or detail.cell(1518, 2).value != "NET-02024":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1469, 2).value} {detail.cell(1518, 2).value}")
    if [detail.cell(1468, col).value for col in range(1, 17)] != tail or third_added != 9 or pending_added != 2:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if any(standard_id in new_ids for standard_id in SKIPPED):
        raise SystemExit("跳过的型号被追加")
    if third_ws.max_row != 311 or pending.max_row != 160 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01928 至 NET-02024 跳过已有规格的 47 条后这 50 条：完全匹配 1，系列级参数 16，三方 9，仍未找到 22，待核 2，并入别名 0。PoE 口数和 40G/100G 后缀没有混用。")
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

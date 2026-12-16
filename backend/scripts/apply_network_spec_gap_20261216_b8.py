"""写入 NET-00579 到 NET-00647 里能对上型号的规格。

OmniStack 6200 只抄该型号自己的口数。不改 original_price、template_id，也不改 A2500R。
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
PDF_ROOT = ROOT / "data" / "device_specs" / "pdfs"
PDF_MIRROR = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
SRC_PDF = Path("/tmp/spec50e/omnistack-6200-datasheet.pdf")
PDF_REL = "网络-阿尔卡特/omnistack-6200-datasheet.pdf"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b8"
OS_URL = "https://www.telecomdatasheets.com/ddata/93.pdf"
OA4308 = "https://manuzoid.com/manuals/gBl1d-Alcatel-Lucent%20OAW-4308T%20network%20switch"
OA4324 = "https://alcatel.manymanuals.com/network-switches/alcatel-omniaccess-4324/user-manual-9551"
SX_URL = "https://www.manualslib.com/manual/619690/Alcatel-Omniaccess-4308.html"
LIST_AEF = "https://www.myprice.cn/manu/front/productlist_633_0_46_0_1.html"
YUMPU_NOTE = "经销商参数页，低置信。"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    return kwargs


def omni_shared() -> list[tuple[str, str, str]]:
    return rows(
        ("硬件", "MAC", "8 K MAC addresses"),
        ("性能", "Stacking capacity", "1 Gbps full-duplex per stack port, 4 Gbps aggregate capacity"),
        ("接口", "Management", "one RJ-45 console interface"),
        ("硬件", "MTBF", "200K hours at 25°C"),
        ("环境", "Operating environment", "0°C to 50°C (Standard operating); -40°C to 70°C (Non-operation); Humidity: 5% to 95% (Non-condensing)"),
        ("合规", "IEEE", "IEEE 802.3, IEEE 802.3u, IEEE 802.3z, IEEE 802.3x, IEEE 802.3ab, IEEE 802.3af, IEEE 802.1D, IEEE 802.1Q, IEEE 802.3ad, IEEE 802.1x, IEEE 802.1w, IEEE 802.1s, IEEE 802.1p"),
    )


COMBO = "two combo ports: two additional 10/100/1000 RJ-45 and two mini-GBIC ports"
GE2 = "two 10/100/1000 RJ-45 ports"
ALC = "阿尔卡特-朗讯/Alcatel-Lucent"
TT = "TOTOLINK/TOTOLINK"
AEF = "阿尔法/AEF"


def omni(standard_id, model, summary, basis, extra, rack=1):
    return item(
        standard_id=standard_id, model=model, brand=ALC, disposition="系列级参数",
        url=OS_URL, source_name="Alcatel-Lucent", source_kind="官网", confidence="高",
        pdf="os", rack=rack, method="官网规格书/系列该列",
        note="Alcatel-Lucent OmniStack 6200 规格书。订货表把 12/24/48 写在同一格，没有采用。",
        basis=basis, summary=summary, fields=omni_shared() + extra,
    )


OS_ITEMS = [
    omni("NET-00642", "OmniStack 6200(OS-LS-6212)", "1U；12 个百兆口；12.8 Gbps",
         "按 respectively 的对应关系，6212 是 12 个 10/100 口。12.8 Gbps 和 7.74 Mpps 的格子写明包含 OS-LS-6212。没有抄 48 口和 17.6 Gbps，也没有用订货表那一格。",
         rows(
             ("接口", "Ports", f"12 10/100 RJ-45 ports, {GE2} and {COMBO}"),
             ("性能", "Switching capacity", "12.8 Gbps"),
             ("性能", "Wire rate", "7.74 Mpps"),
             ("硬件", "Dimensions", "17.32 x 9.05 x 1.73 in., 44 x 23 x 4.4 cm (W x D x H)"),
             ("硬件", "Weight", "OS6212: 2.65 kg (5.84 lbs)"),
             ("电源", "Maximum power", "26.2W"),
             ("电源", "Input", "AC 100~240V 50Hz~60Hz. Output DC 12V/2.5A"),
             ("硬件", "Acoustic", "<0 db"),
         )),
    omni("NET-00643", "OmniStack 6200(OS-LS-6212P)", "1U；12 个百兆 PoE；12.8 Gbps",
         "6212P 对应 12 个带 PoE 的 10/100 口。PoE 预算只写 75W。没有抄 24 口或 48 口的功耗。",
         rows(
             ("接口", "Ports", f"12 10/100 RJ-45 ports with power over Ethernet, {GE2} and {COMBO}"),
             ("性能", "Switching capacity", "12.8 Gbps"),
             ("性能", "Wire rate", "7.74 Mpps"),
             ("硬件", "Dimensions", "17.32 x 9.05 x 1.73 in., 44 x 23 x 4.4 cm (W x D x H)"),
             ("硬件", "Weight", "OS6212P: 3.0 kg (6.61 lbs)"),
             ("电源", "Maximum power", "135W max"),
             ("电源", "Input", "AC 100~240V 50Hz~60Hz. Output, DC 12V/2.5A, 50V/3.0A"),
             ("电源", "PoE power", "maximum 15.4w PoE power per port; Maximum 75w of PoE power"),
             ("硬件", "Acoustic", "<30 db"),
         )),
    omni("NET-00644", "OmniStack 6200(OS-LS-6224P)", "1U；24 个百兆 PoE；12.8 Gbps",
         "6224P 对应 24 个带 PoE 的 10/100 口。转发率格子写的是 OS-LS-6224/24P 的 9.52 Mpps。没有抄 6212 的 7.74 Mpps，也没有抄 6248 的 17.6 Gbps。规格书没有单列 6224P 的重量。",
         rows(
             ("接口", "Ports", f"24 10/100 RJ-45 ports with power over Ethernet, {GE2} and {COMBO}"),
             ("性能", "Switching capacity", "12.8 Gbps"),
             ("性能", "Wire rate", "9.52 Mpps"),
             ("硬件", "Dimensions", "17.32 x 12.99 x 1.73 in., 44 x 33 x 4.4 cm (W x D x H)"),
             ("电源", "Maximum power", "225W max"),
             ("电源", "Input", "AC 100~240V 50Hz~60Hz. Output, DC 12V/3.7A, 50V/3.6A"),
             ("电源", "PoE power", "maximum 15.4w PoE power per port; Maximum 180w of PoE power"),
             ("硬件", "Acoustic", "<30 db"),
         )),
    omni("NET-00645", "OmniStack 6200(OS-LS-6224U)", "1U；24 个 100Base-X SFP；12.8 Gbps",
         "6224U 自己的句子是 24 个 100Base-X SFP。交换容量格子包含 24U，所以写 12.8 Gbps。转发率格子只写了 6224/24P，没有把 9.52 Mpps 写到 6224U。",
         rows(
             ("接口", "Ports", f"24 100Base-X SFP ports, {GE2} and {COMBO}"),
             ("性能", "Switching capacity", "12.8 Gbps"),
             ("硬件", "Dimensions", "17.32 x 9.05 x 1.73 in., 44 x 23 x 4.4 cm (W x D x H)"),
             ("硬件", "Weight", "OS6224U: 3.5 kg (7.7 lbs)"),
             ("电源", "Maximum power", "54W max"),
             ("电源", "Input", "AC 100~240V 50Hz~60Hz. Output DC 12V/4.5A"),
             ("硬件", "Acoustic", "<50 db for other models"),
         )),
    omni("NET-00646", "OmniStack 6200(OS-LS-6248)", "1U；48 个百兆口；17.6 Gbps",
         "6248 对应 48 个 10/100 口。17.6 Gbps 和 13.1 Mpps 的格子写明包含 OS-LS-6248。没有抄 12 口和 12.8 Gbps。",
         rows(
             ("接口", "Ports", f"48 10/100 RJ-45 ports, {GE2} and {COMBO}"),
             ("性能", "Switching capacity", "17.6 Gbps"),
             ("性能", "Wire rate", "13.1 Mpps"),
             ("硬件", "Dimensions", "17.32 x 12.99 x 1.73 in., 44 x 33 x 4.4 cm (W x D x H)"),
             ("硬件", "Weight", "OS6248: 4.1 kg (9.01 lbs)"),
             ("电源", "Maximum power", "51.5W"),
             ("电源", "Input", "AC 100~240V 50Hz~60Hz. Output DC 12V/4.5A"),
             ("硬件", "Acoustic", "<50 db for other models"),
         )),
    omni("NET-00647", "OmniStack 6200(OS-LS-6248P)", "1U；48 个百兆 PoE；17.6 Gbps",
         "6248P 对应 48 个带 PoE 的 10/100 口。PoE 预算只写 345W。没有抄 12 口或 24 口的数字。",
         rows(
             ("接口", "Ports", f"48 10/100 RJ-45 ports with power over Ethernet, {GE2} and {COMBO}"),
             ("性能", "Switching capacity", "17.6 Gbps"),
             ("性能", "Wire rate", "13.1 Mpps"),
             ("硬件", "Dimensions", "17.32 x 12.99 x 1.73 in., 44 x 33 x 4.4 cm (W x D x H)"),
             ("硬件", "Weight", "OS6248P: 5.5 kg (12.13 lbs)"),
             ("电源", "Maximum power", "465W max"),
             ("电源", "Input", "AC 100~240V 50Hz~60Hz. Output, DC 12V/7A 50V/7.6A"),
             ("电源", "PoE power", "maximum 15.4w PoE power per port; Maximum 345w of PoE power"),
             ("硬件", "Acoustic", "<50 db for other models"),
         )),
]

OA_ENV = ("环境", "Environment", "Operating temperature: 0 to 40°C; Storage temperature: 0 to 50°C; Humidity: 5% to 95% (non-condensing)")
OA_BASE = rows(
    ("接口", "Access ports", "8 10/100 ports with PoE (802.3af)"),
    ("性能", "Users", "Up to 256 users per switch"),
    ("性能", "Access points", "Up to 16 APs per switch"),
    ("性能", "Throughput", "1 Gbps of switch throughput; 200 Mbps of encrypted traffic (3DES)"),
    ("电源", "PoE", "100W total PoE power"),
    ("硬件", "Physical", "Height: 1.72 in. (4.4 cm) – 1U; Width: 17.4 in. (44.2 cm); Depth: 13.1 in. (33.3 cm); Weight: 10 lbs (4.5 Kg)"),
    OA_ENV,
)

WRITTEN = [
    item(standard_id="NET-00579", model="N150R", brand=TT, disposition="三方",
         url="https://detail.zol.com.cn/274/273365/param.shtml", source_name="中关村在线", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="参数页标题是 N150R。没有抄 N150RT，也没有抄 A2500R 的 1167Mbps。没有写价格和客服电话。",
         summary="三方；150Mbps；1 个百兆 WAN；4 个百兆 LAN",
         fields=rows(
             ("基本参数", "产品类型", "SOHO无线路由器"),
             ("无线", "网络标准", "IEEE 802.11n，IEEE 802.11g，IEEE 802.11b"),
             ("性能", "最高传输速率", "150Mbps"),
             ("无线", "频率范围", "单频（2.4-2.4835GHz）"),
             ("无线", "调制方式", "OFDM、CCK、BPSK、QPSK"),
             ("无线", "灵敏度", "135Mbps：-65dBm 54Mbps：-74dBm 11Mbps：-84dBm"),
             ("接口", "网络接口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口"),
             ("接口", "天线", "外置天线；1根；可拆卸；5dBi"),
             ("软件", "功能", "支持VPN；支持QoS；支持WDS无线桥接；内置防火墙"),
             ("电源", "电源电压", "DC 9V，600mA"),
             ("环境", "环境标准", "工作温度：0-40℃ 工作湿度：90%（无冷凝） 存储温度：20-70℃"),
         )),
    item(standard_id="NET-00583", model="N200R V2", brand=TT, disposition="三方",
         url="https://detail.zol.com.cn/wireless_router/index324878.shtml", source_name="中关村在线", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="页面标题是 N200R V2。参数表只写出 1 个百兆 WAN，没有写局域网口数量，不补。没有抄 N200R 或 N200RE。",
         summary="三方；300Mbps；2 根 4dBi",
         fields=rows(
             ("基本参数", "产品类型", "SOHO无线路由器"),
             ("无线", "网络标准", "IEEE 802.11n，IEEE 802.11g，IEEE 802.11b"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "单频（2.4-2.4835GHz）"),
             ("接口", "网络接口", "1个10/100Mbps WAN口"),
             ("接口", "天线", "外置全向天线；2根；不可拆卸；4dBi"),
             ("软件", "功能", "支持VPN；支持QoS；支持WDS无线桥接；内置防火墙"),
         )),
    item(standard_id="NET-00584", model="N200R V3", brand=TT, disposition="三方",
         url="https://www.myprice.cn/manu/front/productdetail_7131_0_468535.html", source_name="众唐科技", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="经销商规格表标题是 TOTOLINK N200R V3。只抄这一张表。没有抄 N200RE_V5。",
         summary="三方；300Mbps；1 个百兆 WAN；4 个百兆 LAN",
         fields=rows(
             ("接口", "WAN接口", "1×10/100M"),
             ("接口", "LAN接口", "4×10/100M"),
             ("性能", "最高传输速率", "300Mbps"),
             ("基本参数", "无线路由器类型", "SOHO无线路由器"),
             ("接口", "天线", "2"),
             ("电源", "电源", "电压: 9V 电流: 0.6A"),
             ("无线", "无线频率", "2.4-2.4835"),
         )),
    item(standard_id="NET-00586", model="N200RE", brand=TT, disposition="完全匹配",
         url="https://www.totolink.vn/product/n200re.html", source_name="TOTOLINK", source_kind="官网", confidence="高",
         method="官网规格书/型号精确匹配", note="官网规格页。PDF 没有下载，只保留链接。没有采用 N200RE_V5。",
         basis="越南官网产品页标题是 N200RE。2 个百兆 LAN、9V/0.5A。没有抄 N200RE_V5 的 5V 和另一套规格。没有写 U。",
         summary="2 个百兆 LAN；最大 300Mbps",
         fields=rows(
             ("接口", "Cổng kết nối", "1 cổng WAN 100Mbps; 2 cổng LAN 100Mbps; 1 cổng DC In"),
             ("电源", "Nguồn điện", "9V DC/ 0.5A"),
             ("接口", "Ăng-ten", "2 ăng ten liền 5dBi"),
             ("硬件", "Kích thước", "91 x 80 x 25 mm"),
             ("无线", "Chuẩn kết nối", "IEEE 802.11n/g/b"),
             ("无线", "Tốc độ", "2.4GHz IEEE 802.11n: Lên đến 300Mbps"),
             ("环境", "Môi trường", "Nhiệt độ hoạt động: 0℃~40℃; Nhiệt độ lưu trữ: -40℃~70℃"),
         )),
    item(standard_id="NET-00589", model="N300R", brand=TT, disposition="三方",
         url="http://detail.zol.com.cn/wireless_router/index182191.shtml", source_name="中关村在线", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="页面标题是 N300R。参数表写出 1 个百兆 WAN 和 3 根 5dBi 天线。局域网口数量没有写出，不补。没有抄 N300RT。",
         summary="三方；300Mbps；3 根 5dBi",
         fields=rows(
             ("无线", "网络标准", "IEEE 802.11n，IEEE 802.11g，IEEE 802.11b"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "单频（2.4-2.4835GHz）"),
             ("接口", "网络接口", "1个10/100Mbps WAN口"),
             ("接口", "天线", "外置全向天线；3根；可拆卸；5dBi"),
             ("软件", "功能", "支持VPN；支持QoS；支持WPS一键加密功能；支持WDS无线桥接；内置防火墙"),
         )),
    item(standard_id="NET-00590", model="N300R V2", brand=TT, disposition="三方",
         url="https://detail.zol.com.cn/304/303386/param.shtml", source_name="中关村在线", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="参数页标题是 N300R V2。3 根 4dBi，1 个百兆 WAN 和 4 个百兆 LAN。没有抄 N300R 的 5dBi，也没有写客服电话。",
         summary="三方；300Mbps；4 个百兆 LAN",
         fields=rows(
             ("无线", "网络标准", "IEEE 802.11n，IEEE 802.11g，IEEE 802.11b"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "单频（2.4-2.4835GHz）"),
             ("接口", "网络接口", "1个10/100Mbps WAN口 4个10/100Mbps LAN口"),
             ("接口", "天线", "外置天线；3根；不可拆卸；4dBi"),
             ("电源", "电源电压", "9V，0.6A"),
             ("硬件", "产品尺寸", "164×104×33mm"),
             ("环境", "环境标准", "工作温度：0-40℃ 工作湿度：90%（无冷凝） 存储温度：20-70℃"),
         )),
    item(standard_id="NET-00591", model="N300RT", brand=TT, disposition="完全匹配",
         url="https://m.totolink.net/portal/article/index/id/105/cid/38.html", source_name="TOTOLINK", source_kind="官网", confidence="高",
         method="官网规格书/型号精确匹配", note="官网规格页。PDF 没有下载，只保留链接。",
         basis="官网页标题是 N300RT。4 个百兆 LAN、1 个百兆 WAN、最大 300Mbps。没有抄 N300R。没有写 U。",
         summary="4 个百兆 LAN；最大 300Mbps",
         fields=rows(
             ("接口", "Interface", "4 * 10/100Mbps LAN Ports; 1 * 10/100Mbps WAN Port"),
             ("电源", "Power Supply", "9VDC / 0.5A"),
             ("接口", "Antenna", "2 * 5dBi Fixed Antennas"),
             ("硬件", "Dimensions", "147.4 X 85.2 X 28mm (not including antennas)"),
             ("无线", "Standards", "IEEE 802.11b; IEEE 802.11g; IEEE 802.11n"),
             ("无线", "Data Rate", "802.11n: Up to 300Mbps"),
             ("无线", "RF Frequency", "2.4~2.4835GHz"),
             ("环境", "Environment", "Operating Temperature: 0℃~40℃; Storage Temperature: -40℃~70℃"),
         )),
    item(standard_id="NET-00597", model="N500R", brand=TT, disposition="三方",
         url="https://detail.zol.com.cn/wireless_router/index343679.shtml", source_name="中关村在线", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="页面标题是 N500R。双频，最高 300Mbps，1 个百兆 WAN 和 4 个百兆 LAN。没有写成 500Mbps。",
         summary="三方；双频；最高 300Mbps",
         fields=rows(
             ("基本参数", "产品类型", "SOHO无线路由器"),
             ("无线", "网络标准", "IEEE 802.11n，IEEE 802.11g，IEEE 802.11b，IEEE 802.11a"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
             ("接口", "网络接口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
             ("接口", "天线", "外置全向天线；3根；可拆卸；5dBi"),
             ("软件", "功能", "支持VPN；支持QoS；支持WPS一键加密功能；支持WDS无线桥接；内置防火墙"),
         )),
    item(standard_id="NET-00599", model="N6004", brand=TT, disposition="三方",
         url="https://product.pconline.com.cn/wireless_router/totolink/489715_detail.html", source_name="太平洋产品报价", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="参数页型号是 N6004。无线速率按页面写 300Mbps，没有改成 600Mbps。1 个百兆 WAN，4 个千兆 LAN。",
         summary="三方；300Mbps；4 个千兆 LAN",
         fields=rows(
             ("基本参数", "产品型号", "N6004"),
             ("无线", "无线标准", "IEEE 802.11a/b/g/n"),
             ("性能", "无线速率", "300Mbps"),
             ("无线", "工作频段", "2.4GHz，5.8GHz"),
             ("接口", "广域网接口", "1×10/100Mbps WAN口"),
             ("接口", "局域网接口", "4×10/100/1000Mbps LAN口"),
             ("接口", "天线", "外置式；4根；4dBi"),
             ("电源", "电源", "DC 5V，2.5A"),
             ("环境", "工作环境", "工作温度：0-40℃ 工作湿度：90%（无冷凝） 存储温度：20-70℃"),
         )),
    item(standard_id="NET-00600", model="N600R", brand=TT, disposition="完全匹配",
         url="https://m.totolink.net/portal/article/index/id/127.html", source_name="TOTOLINK", source_kind="官网", confidence="高",
         method="官网规格书/型号精确匹配", note="官网规格页。PDF 没有下载，只保留链接。",
         basis="官网页标题是 N600R。最大 600Mbps，4 根 5dBi，4 个百兆 LAN。没有抄到 N600R V2。没有写 U。",
         summary="最大 600Mbps；4 个百兆 LAN",
         fields=rows(
             ("接口", "Interface", "4 * 10/100Mbps LAN Ports; 1 * 10/100Mbps WAN Port"),
             ("电源", "Power Supply", "9VDC/0.8A"),
             ("接口", "Antenna", "4 * 5dBi fixed antennas"),
             ("硬件", "Dimensions", "6.7 x 5.4 x 1.6 in. (170.2 x 138.0 x 40.6 mm)"),
             ("无线", "Standards", "IEEE 802.11b; IEEE 802.11g; IEEE 802.11n"),
             ("无线", "Data Rate", "Up to 600Mbps"),
             ("无线", "RF Frequency", "2.4~2.4835GHz"),
             ("环境", "Environment", "Operating Temperature: 0℃~40℃; Storage Temperature: -40℃~70℃"),
         )),
    item(standard_id="NET-00602", model="N601RT", brand=TT, disposition="三方",
         url="https://product.pconline.com.cn/history/wireless_router/totolink/c13856_c14633/s5.shtml", source_name="太平洋产品报价", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="历史产品目录单独一行写 TOTOLINK N601RT。速率按原文 2.4G 300M+5.8G 300M。没有抄 N610RT。",
         summary="三方；2.4G 300M + 5.8G 300M",
         fields=rows(
             ("基本参数", "产品类型", "无线双频路由器"),
             ("无线", "无线标准", "IEEE 802.11a/b/g/n"),
             ("性能", "无线速率", "2Tx-2Rx(2.4G 300M+5.8G 300M)"),
             ("无线", "工作频段", "2.4GHz,5GHz,5.8GHz"),
             ("接口", "广域网接口", "1×10/100Mbps,自适应RJ-45端口"),
             ("接口", "局域网接口", "4×10/100Mbps端口,自适应RJ-45端口"),
             ("接口", "天线", "外置4根5dBi智能天线,2.4G两根,5G两根"),
         )),
    item(standard_id="NET-00603", model="N610RT", brand=TT, disposition="三方",
         url="https://product.pconline.com.cn/history/wireless_router/totolink/c13856_c14633/s5.shtml", source_name="太平洋产品报价", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="同一目录里 N610RT 单独一行，无线速率写的是 300Mbps。没有改成 600Mbps，也没有抄 N601RT 的 300M+300M。",
         summary="三方；300Mbps；双频",
         fields=rows(
             ("基本参数", "产品类型", "SOHO无线路由器"),
             ("无线", "无线标准", "IEEE 802.11a/b/g/n"),
             ("性能", "无线速率", "300Mbps"),
             ("无线", "工作频段", "2.4/5.8GHz"),
             ("接口", "广域网接口", "1×10/100Mbps"),
             ("接口", "局域网接口", "4×10/100Mbps"),
         )),
    item(standard_id="NET-00604", model="N8004", brand=TT, disposition="三方",
         url="https://www.doit.com.cn/article/2013-10-15/8957543.shtml", source_name="DOIT", source_kind="三方", confidence="低",
         note="产品介绍，低置信。", method="三方页面/型号精确匹配",
         basis="文章点名 TOTOLINK-N8004：千兆 WAN、4 个千兆 LAN、USB2.0、4 根 5dBi、理论 300Mbps。没有写文中的售价。",
         summary="三方；千兆 WAN；4 个千兆 LAN；300Mbps",
         fields=rows(
             ("无线", "标准", "802.11n"),
             ("性能", "无线传输速率", "最高可以提供理论300M"),
             ("无线", "频段", "5GHz和2.4GHz双频"),
             ("接口", "接口", "一个千兆的WAN口和四个千兆的LAN接口；USB2.0"),
             ("接口", "天线", "四根高增益为5dbi的天线，其中有两根为2.4GHz的天线，另外两根为5GHz的天线"),
         )),
    item(standard_id="NET-00613", model="WS-SG2402P", brand="Wifisky/Wifisky", disposition="完全匹配",
         url="http://www.szwifisky.com/product/showproduct.php?id=34", source_name="Wifisky", source_kind="官网", confidence="高",
         method="官网规格书/型号精确匹配", note="厂商产品页。没有另存 PDF。",
         basis="官网产品页型号是 WS-SG2402P。32Gbps 留在文本里。包转发率按页面原文 38.7Mbps，没有改单位。尺寸没有写 U。",
         summary="24 个千兆 PoE；2 个 SFP；32Gbps",
         fields=rows(
             ("接口", "接口", "24*10/100/1000Mbps POE; 2*10/100/1000Mbps SFP"),
             ("合规", "POE标准", "IEEE802.3af/at"),
             ("性能", "背板带宽", "32Gbps"),
             ("性能", "包转发率", "38.7Mbps"),
             ("电源", "整机功率", "300W"),
             ("硬件", "产品尺寸", "410*185*50mm"),
         )),
    item(standard_id="NET-00615", model="AC690", brand="W-NET/W-NET", disposition="三方",
         url="https://product.pconline.com.cn/wireless_router/w-net/554356_detail.html", source_name="太平洋产品报价", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="参数页型号是 AC690。1200Mbps 留在文本里。WAN 和 LAN 没有拆进端口列。存储温度按原文写到 70，没有补单位。",
         summary="三方；1200Mbps；1 个千兆 WAN；3 个千兆 LAN",
         fields=rows(
             ("基本参数", "产品型号", "AC690"),
             ("性能", "无线速率", "1200Mbps"),
             ("无线", "工作频段", "2.4GHz, 5GHz"),
             ("无线", "支持协议", "IEEE802.11ac、IEEE802.11n、IEEE 802.11b、802.11g、IEEE 802.11a、IEEE802.3、IEEE802.3u"),
             ("接口", "其他接口", "1个10/100/1000M自适应以太网（WAN）接口；3个10/100/1000M自适应以太网（LAN）接口"),
             ("接口", "天线", "4根外置5dBi可拆卸全向天线"),
             ("环境", "工作环境", "工作温度：0℃ 到 40℃；存储温度：-40℃到 70；工作湿度：10% 到 90%RH 不凝结；存储湿度：5% 到 90%RH 不凝结"),
         )),
    item(standard_id="NET-00621", model="AFR-R1800", brand=AEF, disposition="三方",
         url="http://www.myprice.com.cn/manu/front/productdetail_633_0_209438.html", source_name="鑫朗润", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="经销商规格表标题是 AFR-R1800。1 个百兆 WAN 和 4 个百兆 LAN。没有抄 AFR-R2801。",
         summary="三方；1 个百兆 WAN；4 个百兆 LAN",
         fields=rows(
             ("基本参数", "设备类型", "网吧/企业级路由器"),
             ("硬件", "处理器", "IXP网络专用处理器"),
             ("接口", "固定的广域网接口", "1个10/100M以太网接口"),
             ("接口", "固定的局域网接口", "4个10/100M以太网接口"),
             ("软件", "防火墙", "内置, 具有强大的防火墙功能, 支持IP地址过滤、域名过滤、MAC地址过滤"),
             ("软件", "VPN", "支持VPN Pass-through、UPnP、DDNS"),
             ("软件", "QoS", "支持基于IP的QoS设置, 可限制单机带宽"),
             ("电源", "电源电压", "100 到 240 VAC"),
             ("环境", "环境", "工作温度 0 - 40；工作湿度 5％到 90％ RH；存储温度 -10 - 70"),
         )),
    item(standard_id="NET-00625", model="AFS-1005", brand=AEF, disposition="三方",
         url="https://baike.baidu.com/item/%E9%98%BF%E5%B0%94%E6%B3%95AFS-1005/3643331", source_name="百度百科", source_kind="三方", confidence="低",
         note="百科，低置信。", method="三方页面/型号精确匹配",
         basis="百科词条是阿尔法AFS-1005。5 个 10/100 口。没有抄 AFS-1008。没有写 U。",
         summary="三方；5 个百兆口",
         fields=rows(
             ("接口", "端口", "5个10/100Base-TX RJ45端口"),
             ("硬件", "交换方式", "存储转发"),
             ("性能", "包转发率", "10 Mbps: 14,800 pps，100 Mbps: 148,800 pps"),
             ("合规", "网络标准", "IEEE 802.3、IEEE 802.3u"),
             ("硬件", "传输模式", "全双工/半双工自适应"),
             ("电源", "电源电压", "220V"),
             ("软件", "VLAN", "不支持"),
         )),
    item(standard_id="NET-00627", model="AFS-1016", brand=AEF, disposition="三方",
         url=LIST_AEF, source_name="鑫朗润", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="经销商目录里 AFS-1016 自己的一行写 16 口、10/100。没有抄相邻型号的背板。",
         summary="三方；16 个百兆口",
         fields=rows(("接口", "端口数", "16"), ("性能", "传输速率", "10/100"))),
    item(standard_id="NET-00628", model="AFS-1016P", brand=AEF, disposition="三方",
         url=LIST_AEF, source_name="鑫朗润", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="目录里 AFS-1016P 自己的一行只写 16 口、10/100。没有把 P 写成 PoE，也没有抄 AFS-1016 以外的参数。",
         summary="三方；16 个百兆口",
         fields=rows(("接口", "端口数", "16"), ("性能", "传输速率", "10/100"))),
    item(standard_id="NET-00629", model="AFS-1024", brand=AEF, disposition="三方",
         url=LIST_AEF, source_name="鑫朗润", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="目录里 AFS-1024 自己的一行写 24 口、10/100。没有抄 AFS-1024B 的模块槽。",
         summary="三方；24 个百兆口",
         fields=rows(("接口", "端口数", "24"), ("性能", "传输速率", "10/100"))),
    item(standard_id="NET-00630", model="AFS-T1008", brand=AEF, disposition="三方",
         url="https://product.myprice.cn/products/params_126467.html", source_name="MyPrice", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="参数页标题是阿尔法 AFS-T1008。8 个千兆口，背板 16Gbps 留在文本里。128KB 是内存，不是 cache。高度 38mm 没有写 U。",
         summary="三方；8 个千兆口；16Gbps",
         fields=rows(
             ("基本参数", "设备类型", "千兆以太网交换机"),
             ("硬件", "内存", "128KB"),
             ("硬件", "交换方式", "存储-转发"),
             ("性能", "背板带宽", "16Gbps"),
             ("性能", "包转发率", "12Mpps"),
             ("硬件", "MAC地址表", "8K"),
             ("接口", "端口", "端口数 8；10BASE-T/100BASE-TX/1000BASE-T"),
             ("电源", "额定电压", "100 - 240 VAC，50-60 Hz"),
             ("电源", "额定功率", "15W"),
             ("硬件", "外观", "重量 0.9Kg；249 x 114 x 38 mm"),
             ("环境", "环境", "工作温度 0 - 40；存储温度 -25°C to 70°C"),
         )),
    item(standard_id="NET-00631", model="AFS-T2224", brand=AEF, disposition="三方",
         url="https://article.pchome.net/content-79051.html", source_name="PChome", source_kind="三方", confidence="低",
         note="产品介绍，低置信。", method="三方页面/型号精确匹配",
         basis="文章点名 AFS-T2224：24 个百兆口和 2 个千兆口，背板 8.8Gbps。经销商表把插槽数写成 2，和正文的两个电口不一致，插槽数不写。",
         summary="三方；24 个百兆口；2 个千兆口；8.8Gbps",
         fields=rows(
             ("接口", "端口", "24个10/100Mbps自适应以太网端口，2个10/100/1000Mbps自适应千兆以太网端口"),
             ("性能", "背板带宽", "8.8Gbps"),
             ("硬件", "MAC地址表", "8K"),
             ("硬件", "交换方式", "存储转发"),
             ("合规", "标准", "IEEE802.3、IEEE802.3u、IEEE802.3ab"),
         )),
    item(standard_id="NET-00638", model="ST-1240", brand=AEF, disposition="三方",
         url="http://www.myprice.com.cn/manu/front/productdetail_633_0_126460.html", source_name="鑫朗润", source_kind="三方", confidence="低",
         note=YUMPU_NOTE, method="三方页面/型号精确匹配",
         basis="经销商规格表标题是 ST-1240。24 个千兆口，背板 48Gbps 留在文本里。256KB 是内存，不是 cache。高度 44mm 没有写 U。",
         summary="三方；24 个千兆口；48Gbps",
         fields=rows(
             ("基本参数", "设备类型", "千兆以太网交换机"),
             ("硬件", "内存", "256KB"),
             ("硬件", "交换方式", "存储-转发"),
             ("性能", "背板带宽", "48Gbps"),
             ("性能", "包转发率", "35.7Mpps"),
             ("硬件", "MAC地址表", "8k"),
             ("接口", "端口", "端口数 24；10BASE-T/100BASE-TX/1000BASE-T"),
             ("电源", "额定电压", "100 - 240 VAC，50-60 Hz"),
             ("电源", "额定功率", "43W"),
             ("硬件", "外观", "重量 2.99Kg；440 x 224 x 44 mm"),
             ("环境", "环境", "工作温度 0 - 40；存储温度 -25°C to 70°C"),
         )),
    item(standard_id="NET-00639", model="OmniAccess 4308SX", brand=ALC, disposition="系列级参数",
         url=SX_URL, source_name="Alcatel-Lucent", source_kind="官网", confidence="高",
         method="官网规格书/系列该列", note="安装手册点名 OAW-4308SX。规格书 PDF 没有下载，只保留链接。",
         basis="4308 规格书写 8 个百兆 PoE，上行是 1000BaseT 或 1000BaseSX。安装手册写明 OAW-4308SX 用 1000BASE-SX。这一行只写 SX，不写 1000BaseT，也不写 4324。",
         summary="1U；8 个百兆 PoE；1000BASE-SX",
         rack=1, fields=OA_BASE + rows(("接口", "Uplink", "1000BASE-SX fiber-optic connector"))),
    item(standard_id="NET-00640", model="OmniAccess 4308T", brand=ALC, disposition="完全匹配",
         url=OA4308, source_name="Alcatel-Lucent", source_kind="官网", confidence="高",
         method="官网规格书/型号精确匹配", note="厂商规格书转载。PDF 没有下载，只保留链接。",
         basis="订货行写明 OmniAccess 4308T 是 8 个 10/100 PoE 加 1 个 1000BaseT 上行。没有写 1000BaseSX，也没有写 4324 的 24 口。",
         summary="1U；8 个百兆 PoE；1000BaseT",
         rack=1, fields=OA_BASE + rows(("接口", "Uplink", "one 1000BaseT uplink"))),
    item(standard_id="NET-00641", model="OmniAccess 4324", brand=ALC, disposition="完全匹配",
         url=OA4324, source_name="Alcatel-Lucent", source_kind="官网", confidence="高",
         method="官网规格书/型号精确匹配", note="厂商规格书转载。PDF 没有下载，只保留链接。",
         basis="4324 自己的规格：24 个百兆 PoE、2 个 GBIC、最多 48 个 AP、2 Gbps。没有抄 4308 的 8 口、16 个 AP 和 1 Gbps。",
         summary="1U；24 个百兆 PoE；2 个 GBIC",
         rack=1, fields=rows(
             ("接口", "Access ports", "24 10/100 ports with PoE (802.3af)"),
             ("接口", "Uplink", "2 GBIC uplink ports"),
             ("性能", "Users", "Up to 512 users per switch"),
             ("性能", "Access points", "Up to 48 APs per switch"),
             ("性能", "Throughput", "2 Gbps of switch throughput; 400 Mbps of encrypted traffic (3DES)"),
             ("电源", "PoE", "200W total PoE power"),
             ("硬件", "Physical", "Height: 1.72 in. (4.4 cm) – 1U; Width: 17.4 in. (44.2 cm); Depth: 16.1 in (40.9 cm); Weight: 12 lbs (5.7 Kg)"),
             OA_ENV,
         )),
] + OS_ITEMS


UNWRITTEN = [
    item(standard_id="NET-00580", model="N150R+", brand=TT, disposition="仍未找到",
         url="https://www.totolink.net/", basis="官网和中关村没有名为 N150R+ 的规格页。", why="没有对上 N150R+。N150R 和 N150RT 不是这一行。"),
    item(standard_id="NET-00581", model="N2", brand=TT, disposition="仍未找到",
         url="https://www.totolink.net/", basis="没有找到标题为 TOTOLINK N2 的规格页。", why="型号太短，搜到的页面不能确认是这一行。"),
    item(standard_id="NET-00582", model="N200R", brand=TT, disposition="仍未找到",
         url="https://www.totolink.net/", basis="没有找到不带 V2、V3 或 RE 的 N200R 规格页。", why="N200R V2、N200R V3、N200RE 和 IP-N200R 都不是这一行。"),
    item(standard_id="NET-00585", model="N200R+", brand=TT, disposition="仍未找到",
         url="https://www.totolink.net/", basis="没有找到名为 N200R+ 的规格页。", why="没有对上 N200R+。"),
    item(standard_id="NET-00587", model="N200RS", brand=TT, disposition="仍未找到",
         url="https://www.totolink.net/", basis="没有找到名为 N200RS 的规格页。", why="N200R 和 N200RE 不是这一行。"),
    item(standard_id="NET-00588", model="N200RS+", brand=TT, disposition="仍未找到",
         url="https://www.totolink.net/", basis="没有找到名为 N200RS+ 的规格页。", why="没有对上 N200RS+。"),
    item(standard_id="NET-00592", model="N300RU", brand=TT, disposition="仍未找到",
         url="https://m.totolink.net/", basis="官网有 N300RT，没有 N300RU。", why="N300RT 不是 N300RU。"),
    item(standard_id="NET-00594", model="N350R", brand=TT, disposition="仍未找到",
         url="https://www.totolink.vn/product/n350rt.html", basis="官网页是 N350RT，不是 N350R。", why="带 RT 后缀的规格不抄到 N350R。"),
    item(standard_id="NET-00595", model="N3R", brand=TT, disposition="仍未找到",
         url="https://www.totolink.net/", basis="没有找到名为 N3R 的规格页。", why="不能用 N300R 代替。"),
    item(standard_id="NET-00596", model="N5004", brand=TT, disposition="仍未找到",
         url="https://product.pconline.com.cn/", basis="没有找到名为 N5004 的规格页。", why="N500R 和 N6004 不是这一行。"),
    item(standard_id="NET-00598", model="N550R", brand=TT, disposition="仍未找到",
         url="https://www.totolink.net/", basis="没有找到名为 N550R 的规格页。", why="没有对上 N550R。"),
    item(standard_id="NET-00601", model="N600R V2", brand=TT, disposition="仍未找到",
         url="https://m.totolink.net/portal/article/index/id/127.html", basis="官网页是 N600R，没有 V2。", why="不把 N600R 的 600Mbps 抄到 N600R V2。"),
    item(standard_id="NET-00609", model="2500", brand="Vigor/Vigor", disposition="待核",
         url="https://bc.whirlpool.net.au/bc/hardware/?action=h_view&model_id=130",
         basis="社区硬件库同时提到 Vigor 2500 和 Vigor2500We，勾选表有空项。不能确认库里的 2500 就是哪一款，不写。"),
    item(standard_id="NET-00611", model="MINI300", brand="VOENTS/VOENTS", disposition="待核",
         url="https://gzhls.at/blob/ldb/5/3/1/5/0d0a1ba3f0c9a1ceb59405f1092a4dbbfcc1.pdf",
         basis="手册写的是 VONETS MINI300。库里的品牌是 VOENTS，不能确认是同一产品，不写。"),
    item(standard_id="NET-00612", model="WIFI-ROOM", brand="VOENTS/VOENTS", disposition="待核",
         url="https://gzhls.at/blob/ldb/5/3/1/5/0d0a1ba3f0c9a1ceb59405f1092a4dbbfcc1.pdf",
         basis="同一本手册写的是 VONETS WIFI-ROOM。库里的品牌是 VOENTS，不写。"),
    item(standard_id="NET-00623", model="AFR-R2801", brand=AEF, disposition="待核",
         url="http://www.myprice.com.cn/manu/front/productdetail_633_0_209437.html",
         basis="同一页摘要写 3 个局域网口，规格表写 4 个。两处不一致，不写。"),
    item(standard_id="NET-00624", model="AFR-V8S+", brand=AEF, disposition="仍未找到",
         url="http://www.alphaweb.com.cn/", basis="没有找到厂商或经销商规格表。", why="教程站的转帖不算规格来源。"),
    item(standard_id="NET-00626", model="AFS-1008", brand=AEF, disposition="待核",
         url="https://www.pcpop.com/article/222575.shtml",
         basis="标题写 8 口交换机，正文写成 1 个广域网口加 7 个局域网口。两处不一致，不写。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    by_id = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "1167" in by_id["NET-00579"] or "867" in by_id["NET-00579"] or "A2500R" in by_id["NET-00579"]:
        raise RuntimeError("N150R 抄了 A2500R")
    if "600Mbps" in by_id["NET-00591"] or "N300R V2" in by_id["NET-00586"]:
        raise RuntimeError("官网型号串了")
    if "9.52" in by_id["NET-00645"] or "7.74" in by_id["NET-00645"] or "17.6" in by_id["NET-00645"]:
        raise RuntimeError("6224U 抄了转发率或 48 口容量")
    if "17.6" in by_id["NET-00642"] or "48 10/100" in by_id["NET-00642"] or "465W" in by_id["NET-00642"]:
        raise RuntimeError("6212 抄了 6248")
    if "12.8" in by_id["NET-00646"] or "7.74" in by_id["NET-00646"] or "12 10/100" in by_id["NET-00646"]:
        raise RuntimeError("6248 抄了 6212")
    if "12, 24 or 48" in "\n".join(by_id.values()):
        raise RuntimeError("用了订货表的混合句子")
    if "1000BaseT" in by_id["NET-00639"] or "1000BASE-SX" in by_id["NET-00640"]:
        raise RuntimeError("4308 的上行写反了")
    if "256 users" in by_id["NET-00641"] or "16 APs" in by_id["NET-00641"]:
        raise RuntimeError("4324 抄了 4308")
    if "512 users" in by_id["NET-00640"] or "2 GBIC" in by_id["NET-00640"]:
        raise RuntimeError("4308T 抄了 4324")
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    if len(ids) != 50 or len(set(ids)) != 50:
        raise RuntimeError(f"不是 50 条: {len(ids)}")
    for row in WRITTEN:
        if len(row["note"]) > 255:
            raise RuntimeError(row["standard_id"])


def install_pdfs() -> dict[str, str]:
    data = SRC_PDF.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise RuntimeError("规格书不是 PDF")
    for root in (PDF_ROOT, PDF_MIRROR):
        dest = root / PDF_REL
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC_PDF, dest)
        if not dest.read_bytes().startswith(b"%PDF-"):
            raise RuntimeError(PDF_REL)
    return {"os": PDF_REL}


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


def snap(device: NetworkDevice) -> tuple:
    return (device.model, device.template_id, device.original_price, device.spec_product_id,
            device.alias or "", device.is_archived, device.rack_units)


def apply(db: Session) -> None:
    check_lists()
    pdfs = install_pdfs()
    frozen = snap(one(db, "NET-00561"))
    if frozen[0] != "A2500R" or not frozen[3]:
        raise RuntimeError("A2500R 状态不对")
    prices = {}
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不应写入")
    unwritten_snap = {row["standard_id"]: snap(one(db, row["standard_id"])) for row in UNWRITTEN}
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row["pdf"] else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["source_kind"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row.get("method") or "三方页面/型号精确匹配"
        device.source_level = "A" if row["source_kind"] == "官网" else "C"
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
        relative = pdfs.get(row["pdf"]) if row["pdf"] else None
        if device.template_id != template_id or device.original_price != original_price or device.model != row["model"] or device.rack_units != expect_rack:
            raise RuntimeError(f"{row['standard_id']} 价格、模板、型号或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports or device.evidence_file != relative:
            raise RuntimeError(f"{row['standard_id']} 结构化列或 PDF 不对")
    if snap(one(db, "NET-00561")) != frozen:
        raise RuntimeError("A2500R 被改了")
    for sid, before in unwritten_snap.items():
        if snap(one(db, sid)) != before:
            raise RuntimeError(f"{sid} 不应改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 414 or detail.cell(2, 2).value != "NET-00001" or detail.cell(414, 2).value != "NET-00561" or detail.cell(404, 2).value != "NET-00578":
        raise SystemExit(f"明细边界不对: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 404, 414) for col in range(1, 17)]
    pending = wb["待核"]
    if pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核首行被改")
    pending_before = pending.max_row
    params = wb["参数明细"]
    third = wb["三方来源"]
    third_before = third.max_row
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    rows_out = sorted(WRITTEN + UNWRITTEN, key=lambda row: int(row["standard_id"].split("-")[1]))
    third_added = pending_added = 0
    for row in rows_out:
        if row["standard_id"] in existing:
            raise SystemExit(f"明细里已经有 {row['standard_id']}")
        written = "fields" in row
        relative = PDF_REL if row.get("pdf") else None
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"],
            row["model"], "", row.get("url"), relative, len(row["fields"]) if written else 0,
            row.get("summary"), row["basis"], row.get("confidence"), row.get("source_kind"),
            row.get("source_name"), None if written else row.get("why") or row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
            if row["disposition"] == "三方":
                excel_row = third.max_row + 1
                third_added += 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], row["confidence"], row["basis"]], 1):
                    _put(third, excel_row, col, cell)
        elif row["disposition"] == "待核":
            excel_row = pending.max_row + 1
            pending_added += 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 404, 414) for col in range(1, 17)]
    if now != kept or detail.max_row != 464 or detail.cell(415, 2).value != "NET-00579" or detail.cell(464, 2).value != "NET-00647":
        raise SystemExit(f"映射追加不对: {detail.max_row} {detail.cell(415, 2).value}")
    if pending.max_row != pending_before + pending_added or third.max_row != third_before + third_added or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核或三方行数不对")
    if pending_added != 5 or third_added != 19:
        raise SystemExit(f"数量不对 待核{pending_added} 三方{third_added}")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00579 至 NET-00647 这 50 条：完全匹配 6，系列级参数 7，三方 19，仍未找到 13，待核 5。OmniStack 6200 按各自口数写入，没有采用订货表里混写的 12/24/48。A2500R 未改。模板和原价未改。")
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

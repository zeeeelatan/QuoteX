"""写入 NET-00648 到 NET-00755。重复的 OmniStack 订货号并入已有行。

OS-LS-6224 只抄非 PoE 的 24 口列。不改 original_price 和 template_id。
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
SRC = Path("/tmp/spec50f")
OS_PDF = "网络-阿尔卡特/omnistack-6200-datasheet.pdf"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b9"
ALC = "阿尔卡特-朗讯/Alcatel-Lucent"
ARI = "阿里斯塔/Arista"
OS_URL = "https://www.telecomdatasheets.com/ddata/93.pdf"
B6800 = "https://device.report/m/b76cc999efd28a032d6c7fc643a4b9e363fba7f5c02b657a9762b02eda4fd19f.pdf"
G6602 = "https://manualzilla.com/doc/7319484/alcatel-os6602-24-specifications"
G6860 = "https://www.al-enterprise.com/api/media/file/omniswitch-6860-datasheet-de.pdf"
U710 = "https://www.arista.com/assets/data/pdf/Datasheets/CCS-710P-Datasheet.pdf"
U720X = "https://www.arista.com/assets/data/pdf/Datasheets/CCS-720XP-Datasheet.pdf"
U720D = "https://www.arista.com/assets/data/pdf/Datasheets/CCS-720D-Datasheet.pdf"
U722 = "https://www.arista.com/en/products/722xpm-series"
U7000 = "https://www.elite.parts/alcatel-lucent/os7700-cb-a"
DIM68 = "17.32 x 16.73 x 1.73 in (W x D x H); 44 x 42.5 x 4.4 cm"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    return kwargs


PDFS = {
    "6860": ("6860.pdf", "网络-阿尔卡特/omniswitch-6860-datasheet-de.pdf"),
    "710": ("710.pdf", "网络-阿里斯塔/ccs-710p-datasheet.pdf"),
    "720x": ("720xp.pdf", "网络-阿里斯塔/ccs-720xp-datasheet.pdf"),
    "720d": ("720d.pdf", "网络-阿里斯塔/ccs-720d-datasheet.pdf"),
}


def omni_shared() -> list[tuple[str, str, str]]:
    return rows(
        ("硬件", "MAC", "8 K MAC addresses"),
        ("性能", "Stacking capacity", "1 Gbps full-duplex per stack port, 4 Gbps aggregate capacity"),
        ("接口", "Management", "one RJ-45 console interface"),
        ("硬件", "MTBF", "200K hours at 25°C"),
        ("环境", "Operating environment", "0°C to 50°C (Standard operating); -40°C to 70°C (Non-operation); Humidity: 5% to 95% (Non-condensing)"),
    )


MERGES = [
    ("NET-00648", "NET-00643", "OS-LS-6212P"),
    ("NET-00649", "NET-00644", "OS-LS-6224P"),
    ("NET-00650", "NET-00647", "OS-LS-6248P"),
    ("NET-00651", "NET-00642", "OS-LS-6212"),
    ("NET-00653", "NET-00645", "OS-LS-6224U"),
    ("NET-00654", "NET-00646", "OS-LS-6248"),
    ("NET-00711", "NET-00719", "OS7700-CB-A"),
    ("NET-00712", "NET-00720", "OS7700-CB-D"),
    ("NET-00713", "NET-00721", "OS7700-RCB-A"),
    ("NET-00714", "NET-00722", "OS7700-RCB-D"),
    ("NET-00715", "NET-00723", "OS7800-CB-A"),
    ("NET-00716", "NET-00724", "OS7800-CB-D"),
    ("NET-00717", "NET-00725", "OS7800-RCB-A"),
    ("NET-00718", "NET-00726", "OS7800-RCB-D"),
]


def series(standard_id, model, brand, url, source, pdf, summary, basis, fields, rack=None, note="厂商规格书。"):
    return item(standard_id=standard_id, model=model, brand=brand, disposition="系列级参数",
                url=url, source_name=source, source_kind="官网", confidence="高", pdf=pdf, rack=rack,
                method="官网规格书/系列该列", note=note, basis=basis, summary=summary, fields=fields)


S68 = rows(
    ("硬件", "Dimensions", DIM68),
    ("硬件", "MAC", "16 K MAC addresses"),
    ("接口", "Management", "one RJ-45 console interface"),
    ("环境", "Operating environment", "Operating temperature: 0 to 40 C; Storage temperature: -20 to 70 C"),
    ("电源", "Input", "3 A @ 100-240 VAC / 50-60 Hz, or DC -48 V, 8 A"),
)
CH77 = "The OmniSwitch 7700 is a 10 slot, modular chassis that supports an aggregate switch port capacity of 192 full duplex Gigabit Ethernet."
CH78 = "The OmniSwitch 7800 is an 18 slot, high capacity modular chassis that supports an aggregate switch port capacity of 384 full duplex Gigabit Ethernet."


def bundle(standard_id, model, chassis, contents):
    return item(standard_id=standard_id, model=model, brand=ALC, disposition="三方",
                url=U7000, source_name="Elite.Parts", source_kind="三方", confidence="低",
                method="三方页面/型号精确匹配", note="经销商页面转载的 Alcatel 订货行，低置信。",
                basis=f"订货行只描述这一套机箱组合。最大槽位和最大端口留在文本里，没有写成已配置端口。没有改价格。",
                summary=contents, fields=rows(("硬件", "Chassis", chassis), ("订货", "Bundle", contents)))


WRITTEN = [
    series("NET-00652", "OmniStack LS(OS-LS-6224)", ALC, OS_URL, "Alcatel-Lucent", "os",
           "1U；24 个百兆口；12.8 Gbps；33.1W",
           "respectively 里 6224 对应 24 个不带 PoE 的 10/100 口。12.8 Gbps 和 9.52 Mpps 的格子写明包含 OS-LS-6224。没有抄 6224P 的 PoE 和 225W，也没有抄 6224U 的 24 个 SFP 和 54W。规格书没有单列 6224 的重量。",
           omni_shared() + rows(
               ("接口", "Ports", "24 10/100 RJ-45 ports, two 10/100/1000 RJ-45 ports and two combo ports"),
               ("性能", "Switching capacity", "12.8 Gbps"),
               ("性能", "Wire rate", "9.52 Mpps"),
               ("硬件", "Dimensions", "17.32 x 9.05 x 1.73 in., 44 x 23 x 4.4 cm (W x D x H)"),
               ("电源", "Maximum power", "33.1W"),
               ("电源", "Input", "AC 100~240V 50Hz~60Hz. Output DC 12V/4.5A"),
               ("硬件", "Acoustic", "<0 db"),
           ), rack=1, note="已有的 OmniStack 6200 规格书。订货表把 12/24/48 写在同一格，没有采用。"),
    series("NET-00655", "OmniSwitch 6602(OS6602-24)", ALC, G6602, "Alcatel", None,
           "1U；24 个百兆口；2 个 MiniGBIC",
           "硬件手册把 OS6602-24 写成 24 个 10/100 口、2 个 MiniGBIC 和 2 个堆叠口。家族说明写 OS6602 是 1U。没有抄 OS6602-48，也没有采用把 6602-48 误写成 24 口的那一句。",
           rows(
               ("接口", "Ports", "24 10/100 Ethernet ports"),
               ("接口", "MiniGBIC", "two MiniGBIC Gigabit Ethernet slots"),
               ("接口", "Stacking", "two built-in stacking ports"),
               ("接口", "Console", "one RJ-45 console port"),
               ("硬件", "Height", "1U"),
           ), rack=1, note="Alcatel 硬件手册转载。PDF 没有下载，只保留链接。"),
    series("NET-00656", "OmniSwitch 6602(OS6602-48)", ALC, G6602, "Alcatel", None,
           "1U；48 个百兆口；2 个 MiniGBIC",
           "硬件手册把 OS6602-48 写成 48 个 10/100 口。没有抄 OS6602-24 的 24 口。",
           rows(
               ("接口", "Ports", "48 10/100 Ethernet ports"),
               ("接口", "MiniGBIC", "two MiniGBIC Gigabit Ethernet slots"),
               ("接口", "Stacking", "two built-in stacking ports"),
               ("接口", "Console", "one RJ-45 console port"),
               ("硬件", "Height", "1U"),
           ), rack=1, note="Alcatel 硬件手册转载。PDF 没有下载，只保留链接。"),
    series("NET-00657", "OmniSwitch 6800(OS6800-24)", ALC, B6800, "Alcatel", None,
           "1U；20 个千兆口；4 个 Combo",
           "订货句写明 OS6800-24 是 20 个 10/100/1000 口加 4 个 Combo 和 2 个堆叠口。产品册把 24 口容量写成 120Gbps，硬件手册单表写成 160Gbps，两处不一致，容量不写。没有抄 48 口和 U24。",
           S68 + rows(
               ("接口", "Ports", "20 10/100/1,000 RJ-45 ports, two stacking ports plus four combo ports"),
               ("硬件", "Weight", "13.88 lbs/6.30 Kg"),
               ("硬件", "MTBF", "162,221 hours @ 25 C"),
               ("电源", "Heat", "41.228 Btu/hour"),
           ), rack=1, note="Alcatel 产品册。PDF 下载返回 403，只保留链接。"),
    series("NET-00659", "OmniSwitch 6800(OS6800-48)", ALC, B6800, "Alcatel", None,
           "1U；44 个千兆口；160 Gbps",
           "订货句写明 OS6800-48 是 44 个千兆口加 4 个 Combo，并支持 10 Gig。交换容量格子写 48 port 160 Gbps。没有抄 24 口的 120Gbps 和 U24 的 80Gbps。",
           S68 + rows(
               ("接口", "Ports", "44 10/100/1,000 RJ-45 ports, two stacking ports plus four combo ports and 10 Gig support"),
               ("性能", "Switching capacity", "160 Gbps"),
               ("接口", "10 Gig", "optional one or two port 10 Gig module"),
               ("硬件", "Weight", "14.41 lbs/6.54 Kg"),
               ("硬件", "MTBF", "116,760 hours @ 25 C"),
               ("电源", "Heat", "44.782 Btu/hour"),
           ), rack=1, note="Alcatel 产品册。PDF 下载返回 403，只保留链接。"),
    series("NET-00661", "OmniSwitch 6800(OS6800-U24)", ALC, B6800, "Alcatel", None,
           "1U；20 个 SFP；80 Gbps",
           "订货句写明 OS6800-U24 是独立式，20 个 mini-GBIC 加 4 个 Combo，支持 10 Gig。交换容量格子写 U24 80 Gbps。没有写堆叠口，也没有抄 24 口铜缆列。",
           S68 + rows(
               ("接口", "Ports", "20 mini-GBIC (SFP) ports plus four combo ports and 10 Gig support"),
               ("性能", "Switching capacity", "80 Gbps"),
               ("接口", "10 Gig", "optional one or two port 10 Gig module"),
               ("硬件", "Weight", "13.16 lbs/5.97 Kg"),
               ("硬件", "MTBF", "172,373 hours @ 25 C"),
               ("电源", "Heat", "39.271 Btu/hour"),
           ), rack=1, note="Alcatel 产品册。PDF 下载返回 403，只保留链接。"),
    bundle("NET-00719", "OmniSwitch 7700-CB-A", CH77, "OS7700-chassis, OS7700-CMM, 2 AC power supplies, fan tray"),
    bundle("NET-00720", "OmniSwitch 7700-CB-D", CH77, "OS7700-chassis, OS7700-CMM, 2 DC power supplies, fan tray"),
    bundle("NET-00721", "OmniSwitch 7700-RCB-A", CH77, "OS7700-chassis, 2 OS7700-CMM, 3 AC power supplies, fan tray"),
    bundle("NET-00722", "OmniSwitch 7700-RCB-D", CH77, "OS7700-chassis, 2 OS7700-CMM, 3 DC power supplies, fan tray"),
    bundle("NET-00723", "OmniSwitch 7800-CB-A", CH78, "OS7800-chassis, OS7800-CMM, 3 AC power supplies, fan tray"),
    bundle("NET-00724", "OmniSwitch 7800-CB-D", CH78, "OS7800-chassis, OS7800-CMM, 3 DC power supplies, fan tray"),
    bundle("NET-00725", "OmniSwitch 7800-RCB-A", CH78, "OS7800-chassis, 2 OS7800-CMM, 4 AC power supplies, fan tray"),
    bundle("NET-00726", "OmniSwitch 7800-RCB-D", CH78, "OS7800-chassis, 2 OS7800-CMM, 4 DC power supplies, fan tray"),
    series("NET-00736", "OS6860E-24", ALC, G6860, "Alcatel-Lucent", "6860",
           "1U；24 个千兆口；4 个 SFP+",
           "订货行写 OS6860E-24 是 1HE、24 个 RJ-45 和 4 个 SFP+。功耗表该行是 38.9W / 48W。没有抄 P24 的 PoE 预算。",
           rows(
               ("接口", "Ports", "24 RJ-45 10/100/1000 Base-T-Ports, vier feste SFP+-Ports (1G/10G), USB-Port und zwei VFL/Stacking-Ports"),
               ("硬件", "Formfaktor", "1HE"),
               ("电源", "Leistungsaufnahme", "38.9W ohne Last; 48W volle Last"),
               ("硬件", "Gewicht", "4.58 kg Chassis und Lüfter; 5.26 kg voll bestückt"),
               ("硬件", "MTBF", "353.806 h"),
           ), rack=1),
    series("NET-00737", "OS6860E-48", ALC, G6860, "Alcatel-Lucent", "6860",
           "1U；48 个千兆口；4 个 SFP+",
           "订货行写 OS6860E-48 是 1HE、48 个 RJ-45 和 4 个 SFP+。功耗表该行是 44.1W / 60W。没有抄 E-24 的 24 口和 38.9W。",
           rows(
               ("接口", "Ports", "48 RJ-45 10/100/1000 Base-T-Ports, vier feste SFP+-Ports (1G/10G), USB-Port, EMP-Port und zwei VFL/Stacking-Ports"),
               ("硬件", "Formfaktor", "1HE"),
               ("电源", "Leistungsaufnahme", "44.1W ohne Last; 60W volle Last"),
               ("硬件", "Gewicht", "4.81 kg Chassis und Lüfter; 5.49 kg voll bestückt"),
               ("硬件", "MTBF", "336.101 h"),
           ), rack=1),
    series("NET-00739", "710P-12", ARI, U710, "Arista", "710",
           "1U；12 个千兆 PoE；64Gbps",
           "规格表第二列是 12 个 RJ45 和 64Gbps，订货行 CCS-710P-12 与它对得上。没有抄 710P-16P 的 104Gbps 和 5G 口。",
           rows(
               ("接口", "Ports", "12 RJ45; 2 10G SFP"),
               ("接口", "10M-1G UTP", "12"),
               ("性能", "Throughput", "64Gbps"),
               ("性能", "Packets/Second", "95 Mpps"),
               ("硬件", "System Memory", "4GB"),
               ("硬件", "Packet Buffer", "2MB"),
               ("电源", "Power", "46W max, excluding PoE"),
               ("电源", "PoE Budget", "150W AC external PS 104W; 280W AC external PS 234W"),
               ("硬件", "Size", "1U 10.6 x 1.75 x 9.8 in. (26.9 x 4.4 x 24.8 cm)"),
               ("硬件", "Weight", "4.51 lbs (2.05kg)"),
           ), rack=1),
    series("NET-00740", "710P-16P", ARI, U710, "Arista", "710",
           "1U；16 个 RJ45；104Gbps",
           "规格表 710P-16P 列是 16 个 RJ45、2 个 5G 60W 口和 104Gbps。没有抄 710P-12 的 64Gbps。",
           rows(
               ("接口", "Ports", "16 RJ45; 2 10G SFP"),
               ("接口", "10M-1G UTP (30W)", "12"),
               ("接口", "1G-5G UTP (60W)", "2"),
               ("接口", "1G-5G UTP", "2"),
               ("性能", "Throughput", "104Gbps"),
               ("性能", "Packets/Second", "155 Mpps"),
               ("硬件", "System Memory", "4GB"),
               ("硬件", "Packet Buffer", "2MB"),
               ("电源", "Power", "51W max, excluding PoE"),
               ("电源", "PoE Budget", "150W AC external PS 99W; 280W AC external PS 229W; PoE Input Port 9W/39W"),
               ("硬件", "Size", "1U 10.6 x 1.75 x 9.8 in. (26.9 x 4.4 x 24.8 cm)"),
               ("硬件", "Weight", "5 lbs (2.27kg)"),
           ), rack=1),
    series("NET-00741", "720DF-48Y", ARI, U720D, "Arista", "720d",
           "1RU；48 个 1G SFP；4 个 25G",
           "720D 规格书单独写 720DF-48Y：48 个 1G SFP，4 个 25G 上行，296 Gbps。系列说明是 Compact 1RU。没有抄 720DP 或 720XP。",
           rows(
               ("接口", "Ports", "48 x 1GigE (100M - 1G) SFP"),
               ("接口", "Uplinks", "4 x 25G"),
               ("性能", "Performance", "296 Gbps"),
               ("电源", "Power", "Dual AC PSU (1 + 1 redundant)"),
               ("硬件", "Cooling", "3 fans (N + 1 redundant)"),
               ("硬件", "Height", "Compact 1RU systems"),
           ), rack=1),
    series("NET-00742", "720DP-24S", ARI, U720D, "Arista", "720d",
           "1RU；24 个 1G PoE；128 Gbps",
           "720DP-24S 自己的一段：24 个 1G RJ45、30W PoE、4 个 10G、128 Gbps。功耗表该列系统功耗 80W/40W。没有抄 48 口。",
           rows(
               ("接口", "Ports", "24 x 1GigE (10M - 1G) RJ45"),
               ("电源", "PoE", "30W PoE on all ports"),
               ("接口", "Uplinks", "4 x 10G"),
               ("性能", "Performance", "128 Gbps"),
               ("电源", "System Power", "80W/40W"),
               ("电源", "PoE Power Budget", "380W"),
               ("硬件", "Height", "Compact 1RU systems"),
           ), rack=1),
    series("NET-00743", "720DP-24ZS", ARI, U720D, "Arista", "720d",
           "1RU；24 个 2.5G PoE；200 Gbps",
           "720DP-24ZS 自己的一段：24 个 2.5G、60W PoE、200 Gbps。没有抄 24S 的 128 Gbps。",
           rows(
               ("接口", "Ports", "24 x 2.5GigE (100M - 2.5G) RJ45"),
               ("电源", "PoE", "60W PoE on all ports"),
               ("接口", "Uplinks", "4 x 10G"),
               ("性能", "Performance", "200 Gbps"),
               ("电源", "System Power", "100W/70W"),
               ("电源", "PoE Power Budget", "730W"),
               ("硬件", "Height", "Compact 1RU systems"),
           ), rack=1),
    series("NET-00744", "720DP-48S", ARI, U720D, "Arista", "720d",
           "1RU；48 个 1G PoE；176 Gbps",
           "720DP-48S 自己的一段：48 个 1G、30W PoE、176 Gbps。没有抄 48ZS 的 320 Gbps。",
           rows(
               ("接口", "Ports", "48 x 1GigE (10M - 1G) RJ45"),
               ("电源", "PoE", "30W PoE on all ports"),
               ("接口", "Uplinks", "4 x 10G"),
               ("性能", "Performance", "176 Gbps"),
               ("电源", "System Power", "85W/60W"),
               ("电源", "PoE Power Budget", "745W"),
               ("硬件", "Height", "Compact 1RU systems"),
           ), rack=1),
    series("NET-00745", "720DP-48ZS", ARI, U720D, "Arista", "720d",
           "1RU；48 个 2.5G PoE；320 Gbps",
           "720DP-48ZS 自己的一段：48 个 2.5G、60W PoE、320 Gbps。没有抄 48S 的 176 Gbps。",
           rows(
               ("接口", "Ports", "48 x 2.5GigE (100M - 2.5G) RJ45"),
               ("电源", "PoE", "60W PoE on all ports"),
               ("接口", "Uplinks", "4 x 10G"),
               ("性能", "Performance", "320 Gbps"),
               ("电源", "System Power", "200W/90W"),
               ("电源", "PoE Power Budget", "2x1440W"),
               ("硬件", "Height", "Compact 1RU systems"),
           ), rack=1),
    series("NET-00746", "720DT-24S", ARI, U720D, "Arista", "720d",
           "1RU；24 个 1G；128 Gbps",
           "720DT-24S 是非 PoE 的 24 个 1G 口和 4 个 10G，128 Gbps。没有抄 720DP-24S 的 PoE。",
           rows(
               ("接口", "Ports", "24 x 1GigE (10M - 1G) RJ45"),
               ("接口", "Uplinks", "4 x 10G"),
               ("性能", "Performance", "128 Gbps"),
               ("电源", "Power", "Dual AC power supplies (1 + 1 redundant)"),
               ("硬件", "Cooling", "2 fans (N + 1 redundant)"),
               ("硬件", "Height", "Compact 1RU systems"),
           ), rack=1),
    series("NET-00747", "720DT-48S", ARI, U720D, "Arista", "720d",
           "1RU；48 个 1G；176 Gbps",
           "720DT-48S 是非 PoE 的 48 个 1G 口和 4 个 10G，176 Gbps。没有抄 720DP-48S 的 PoE。",
           rows(
               ("接口", "Ports", "48 x 1GigE (10M - 1G) RJ45"),
               ("接口", "Uplinks", "4 x 10G"),
               ("性能", "Performance", "176 Gbps"),
               ("电源", "Power", "Dual AC power supplies (1 + 1 redundant)"),
               ("硬件", "Cooling", "2 fans (N + 1 redundant)"),
               ("硬件", "Height", "Compact 1RU systems"),
           ), rack=1),
    series("NET-00748", "720XP-24Y6", ARI, U720X, "Arista", "720x",
           "24 个千兆 PoE；6 个 25G；174 Gbps",
           "规格表 720XP-24Y6 列是 24 个 RJ45、6 个 25G、174 (348) Gbps。订货行一致。没有抄 48Y6，也没有把简介里的另一套带宽写进来。高度没有写 U。",
           rows(
               ("接口", "Ports", "24 RJ45; 6 25G SFP"),
               ("接口", "10M-1G UTP", "24"),
               ("性能", "Throughput", "174 (348) Gbps"),
               ("性能", "Packets/Second", "259 Mpps"),
               ("硬件", "System Memory", "4 GB"),
               ("硬件", "Packet Buffer", "8 MB"),
               ("电源", "Power", "67 W / 90 W excluding PoE"),
               ("硬件", "Weight", "13.3 lbs (6 kg)"),
           )),
    series("NET-00749", "720XP-24ZY4", ARI, U720X, "Arista", "720x",
           "24 个 RJ45；4 个 25G；180 Gbps",
           "mGig 表里 720XP-24ZY4 自己的列：24 个 RJ45、4 个 25G、180 (360) Gbps，没有 100G。没有抄 48ZC2。高度没有写 U。",
           rows(
               ("接口", "Ports", "24 RJ45; 4 25G SFP"),
               ("性能", "Throughput", "180 (360) Gbps"),
               ("性能", "Packets/Second", "268 Mpps"),
               ("硬件", "System Memory", "4 GB"),
               ("硬件", "Packet Buffer", "8 MB"),
               ("电源", "Power", "141 W / 156 W excluding PoE"),
               ("硬件", "Weight", "13.6 lbs (6.2 kg)"),
           )),
    series("NET-00750", "720XP-48TXH-2C-S", ARI, U720X, "Arista", "720x",
           "48 个 RJ45；2 个 100G；780 Gbps",
           "规格表 720XP-48TXH-2C-S 列，不是旁边的 5G 列。吞吐 780 (1560) Gbps，内存 8 GB。没有抄 5G 列的 540 Gbps。高度没有写 U。",
           rows(
               ("接口", "Ports", "48 RJ45; 4 25G SFP; 2 100G QSFP"),
               ("性能", "Throughput", "780 (1560) Gbps"),
               ("性能", "Packets/Second", "1160 Mpps"),
               ("硬件", "System Memory", "8 GB"),
               ("硬件", "System Flash", "16 GB"),
               ("硬件", "Packet Buffer", "16 MB"),
               ("电源", "Power", "168 W / 199 W excluding PoE"),
               ("硬件", "Weight", "13.25 lbs (6 kg)"),
           )),
    series("NET-00751", "720XP-48Y6", ARI, U720X, "Arista", "720x",
           "48 个千兆 PoE；6 个 25G；198 Gbps",
           "规格表该列是 48 个 RJ45、6 个 25G、198 (396) Gbps。简介另写 700Gbps，与规格表不一致，不采用。没有抄 24Y6。高度没有写 U。",
           rows(
               ("接口", "Ports", "48 RJ45; 6 25G SFP"),
               ("接口", "10M-1G UTP", "48"),
               ("性能", "Throughput", "198 (396) Gbps"),
               ("性能", "Packets/Second", "294 Mpps"),
               ("硬件", "System Memory", "4 GB"),
               ("硬件", "Packet Buffer", "8 MB"),
               ("电源", "Power", "68 W / 93 W excluding PoE"),
               ("硬件", "Weight", "15.3 lbs (6.9 kg)"),
           )),
    series("NET-00752", "720XP-48ZC2", ARI, U720X, "Arista", "720x",
           "48 个 RJ45；2 个 100G；440 Gbps",
           "mGig 表 720XP-48ZC2 列：48 个 RJ45、4 个 25G、2 个 100G、440 (880) Gbps。没有抄 96ZC2。高度没有写 U。",
           rows(
               ("接口", "Ports", "48 RJ45; 4 25G SFP; 2 100G QSFP"),
               ("性能", "Throughput", "440 (880) Gbps"),
               ("性能", "Packets/Second", "654 Mpps"),
               ("硬件", "System Memory", "4 GB"),
               ("硬件", "Packet Buffer", "8 MB"),
               ("电源", "Power", "141 W / 156 W excluding PoE"),
               ("硬件", "Weight", "15.6 lbs (7 kg)"),
           )),
    series("NET-00753", "720XP-96ZC2", ARI, U720X, "Arista", "720x",
           "96 个 RJ45；580 Gbps；内存 4 GB",
           "这一列同时列出 96ZC2 和 96ZC2-M-S。内存格子把 96ZC2 写成 4 GB、M-S 写成 8 GB，只写 4 GB。没有抄 M-S 的 8 GB。高度没有写 U。",
           rows(
               ("接口", "Ports", "96 RJ45; 4 25G SFP; 2 100G QSFP"),
               ("性能", "Throughput", "580 (1160) Gbps"),
               ("性能", "Packets/Second", "863 Mpps"),
               ("硬件", "System Memory", "4 GB"),
               ("硬件", "Packet Buffer", "16 MB"),
               ("电源", "Power", "216 W / 236 W excluding PoE"),
               ("硬件", "Weight", "31 lb (14.1 kg)"),
               ("硬件", "Size", "17.3 x 3.46 x 15.9 inches (44.0 x 8.8 x 40.5 cm)"),
           )),
    series("NET-00754", "722XPM-48Y4", ARI, U722, "Arista", None,
           "48 个 1G PoE；376 Gbps",
           "官网对照表 722XPM-48Y4 列：48 个 10M-1G 30W、4 个 25G 和 4 个 10G、376 Gbps。没有抄 48ZY8 的 640 Gbps。内存 4GB 不是 cache。页面没有写 U。",
           rows(
               ("接口", "Ports", "48 RJ45; 4 25G SFP; 4 10G SFP"),
               ("接口", "10M-1G UTP (30W)", "48"),
               ("性能", "Throughput", "376 Gbps"),
               ("性能", "Packets/Second", "559 Mpps"),
               ("硬件", "System Memory", "4GB"),
               ("硬件", "Packet Buffer", "4MB"),
               ("电源", "PoE budget", "968W / 1808.5W"),
           ), note="官网规格表。PDF 没有另存。"),
    series("NET-00755", "722XPM-48ZY8", ARI, U722, "Arista", None,
           "48 个 2.5G PoE；640 Gbps",
           "官网对照表 722XPM-48ZY8 列：48 个 100M-2.5G 60W、8 个 25G、640 Gbps、缓冲 8MB。没有抄 48Y4 的 376 Gbps。页面没有写 U。",
           rows(
               ("接口", "Ports", "48 RJ45; 8 25G SFP"),
               ("接口", "100M-2.5G UTP (60W)", "48"),
               ("性能", "Throughput", "640 Gbps"),
               ("性能", "Packets/Second", "952 Mpps"),
               ("硬件", "System Memory", "4GB"),
               ("硬件", "Packet Buffer", "8MB"),
               ("电源", "PoE budget", "916W / 1808.5W"),
           ), note="官网规格表。PDF 没有另存。"),
]

UNWRITTEN = [
    item(standard_id="NET-00658", model="OmniSwitch 6800(OS6800-24L)", brand=ALC, disposition="待核",
         url=B6800, basis="产品册只有 OS6800-24，没有 OS6800-24L 这一列。不抄 24 口基础列。"),
    item(standard_id="NET-00660", model="OmniSwitch 6800(OS6800-48L)", brand=ALC, disposition="待核",
         url=B6800, basis="产品册只有 OS6800-48，没有 OS6800-48L 这一列。不抄 48 口基础列。"),
    item(standard_id="NET-00738", model="OS6860E-U28", brand=ALC, disposition="待核",
         url=G6860, basis="规格书有 OS6860N-U28，没有 OS6860E-U28。不把 N 的光纤列抄过来。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    by_id = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    text = by_id["NET-00652"]
    if "24 10/100" not in text or "33.1W" not in text or "9.52" not in text or "225W" in text or "54W" in text or "100Base-X" in text or "12, 24 or 48" in text:
        raise RuntimeError("6224 列不对")
    if "48 10/100" in by_id["NET-00655"] or "24 10/100" in by_id["NET-00656"]:
        raise RuntimeError("6602 口数混了")
    if "160 Gbps" in by_id["NET-00657"] or "120 Gbps" in by_id["NET-00657"] or "44 10/100" in by_id["NET-00657"]:
        raise RuntimeError("6800-24 抄了别的列")
    if "120 Gbps" in by_id["NET-00659"] or "80 Gbps" in by_id["NET-00659"]:
        raise RuntimeError("6800-48 容量不对")
    if "80 Gbps" not in by_id["NET-00661"] or "stacking" in by_id["NET-00661"].lower():
        raise RuntimeError("U24 不对")
    if "104Gbps" in by_id["NET-00739"] or "64Gbps" in by_id["NET-00740"]:
        raise RuntimeError("710 吞吐混了")
    if "640" in by_id["NET-00754"] or "376" in by_id["NET-00755"]:
        raise RuntimeError("722 吞吐混了")
    if "8 GB" in by_id["NET-00753"]:
        raise RuntimeError("96ZC2 抄了 M-S 的内存")
    if "700Gbps" in by_id["NET-00751"] or "174" in by_id["NET-00751"]:
        raise RuntimeError("48Y6 用了简介或其他列")
    if by_id["NET-00719"].count("AC") != 1 or "DC" in by_id["NET-00720"] and "AC" in by_id["NET-00720"]:
        raise RuntimeError("机箱电源类型混了")
    ids = [row["standard_id"] for row in WRITTEN] + [row["standard_id"] for row in UNWRITTEN] + [a for a, _, _ in MERGES]
    if len(ids) != 50 or len(set(ids)) != 50:
        raise RuntimeError(f"不是 50 条: {len(ids)}")
    for row in WRITTEN:
        if len(row["note"]) > 255:
            raise RuntimeError(row["standard_id"])


def install_pdfs() -> dict[str, str]:
    existing = PDF_ROOT / OS_PDF
    if not existing.is_file() or not existing.read_bytes().startswith(b"%PDF-"):
        raise RuntimeError("OmniStack 规格书不在附件库")
    ready = {"os": OS_PDF}
    for key, (filename, relative) in PDFS.items():
        source = SRC / filename
        data = source.read_bytes()
        if not data.startswith(b"%PDF-"):
            raise RuntimeError(filename)
        for root in (PDF_ROOT, PDF_MIRROR):
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        ready[key] = relative
    mirror = PDF_MIRROR / OS_PDF
    if not mirror.is_file():
        mirror.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(existing, mirror)
    return ready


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


def snap_keep(device: NetworkDevice) -> tuple:
    return (device.template_id, device.original_price, device.spec_product_id, device.rack_units, device.model)


def apply(db: Session) -> None:
    check_lists()
    pdfs = install_pdfs()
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
    base_keep = {}
    for extra_id, base_id, code in MERGES:
        extra = one(db, extra_id)
        base = one(db, base_id)
        needle = code[2:] if code.startswith("OS") and not code.startswith("OS-") else code
        if code not in extra.model or needle not in base.model or extra.spec_product_id or extra.is_archived:
            raise RuntimeError(f"{extra_id} 不能并入 {base_id}")
        if base_id not in prices and base.spec_product_id is None and base_id not in {row["standard_id"] for row in WRITTEN}:
            raise RuntimeError(f"{base_id} 还没有规格")
        base_keep[base_id] = snap_keep(base)
    unwritten_snap = {row["standard_id"]: (one(db, row["standard_id"]).spec_product_id, one(db, row["standard_id"]).is_archived) for row in UNWRITTEN}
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
        device.spec_match_method = row["method"]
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
    for extra_id, base_id, _code in MERGES:
        extra = one(db, extra_id)
        base = one(db, base_id)
        addition = extra.model
        current = base.alias or ""
        if addition not in [part.strip() for part in current.split(";") if part.strip()]:
            base.alias = f"{current}; {addition}" if current else addition
        extra.is_archived = True
        extra.archive_reason = f"并入 {base.model}（{base.standard_id}）。订货号相同，规格留在基型号上。"
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or device.rack_units != expect_rack or device.model != row["model"]:
            raise RuntimeError(f"{row['standard_id']} 价格、模板或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{row['standard_id']} 结构化列被写入")
    for base_id, before in base_keep.items():
        base = one(db, base_id)
        template_id, original_price, spec_id, rack, model = before
        if base.template_id != template_id or base.original_price != original_price or base.model != model or base.rack_units != rack:
            raise RuntimeError(f"{base_id} 基型号被改了")
        if base_id not in prices and base.spec_product_id != spec_id:
            raise RuntimeError(f"{base_id} 规格被改了")
    for sid, before in unwritten_snap.items():
        device = one(db, sid)
        if (device.spec_product_id, device.is_archived) != before:
            raise RuntimeError(f"{sid} 不应改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 464 or detail.cell(464, 2).value != "NET-00647" or detail.cell(2, 2).value != "NET-00001":
        raise SystemExit(f"明细边界不对: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 464) for col in range(1, 17)]
    pending = wb["待核"]
    alias = wb["并入别名"]
    third = wb["三方来源"]
    params = wb["参数明细"]
    pending_before, alias_before, third_before = pending.max_row, alias.max_row, third.max_row
    if pending.cell(2, 2).value != "NET-00122" or alias.cell(2, 2).value != "NET-00008":
        raise SystemExit("待核或并入表首行被改")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    base_model = {}
    from app.database import SessionLocal as Factory
    db = Factory()
    try:
        for _extra, base_id, _code in MERGES:
            base_model[base_id] = db.query(NetworkDevice).filter(NetworkDevice.standard_id == base_id).one().model
        extra_model = {extra_id: db.query(NetworkDevice).filter(NetworkDevice.standard_id == extra_id).one().model for extra_id, _, _ in MERGES}
    finally:
        db.close()
    merge_rows = []
    for extra_id, base_id, _code in MERGES:
        merge_rows.append(item(standard_id=extra_id, model=extra_model[extra_id], brand=ALC, disposition="并入别名",
                               url=None, basis=f"并入 {base_model[base_id]}（{base_id}）。订货号相同，规格留在基型号上。",
                               target=base_model[base_id], target_id=base_id))
    rows_out = sorted(WRITTEN + UNWRITTEN + merge_rows, key=lambda row: int(row["standard_id"].split("-")[1]))
    third_added = pending_added = alias_added = 0
    for row in rows_out:
        if row["standard_id"] in existing:
            raise SystemExit(f"明细里已经有 {row['standard_id']}")
        written = "fields" in row
        relative = PDFS[row["pdf"]][1] if row.get("pdf") in PDFS else (OS_PDF if row.get("pdf") == "os" else None)
        excel_row = detail.max_row + 1
        new_model = row.get("target") or row["model"]
        alias_written = row["model"] if row["disposition"] == "并入别名" else ""
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], new_model, alias_written,
            row.get("url"), relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written or row["disposition"] == "并入别名" else row["basis"],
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
                excel_row = third.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], row["confidence"], row["basis"]], 1):
                    _put(third, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
        elif row["disposition"] == "并入别名":
            alias_added += 1
            excel_row = alias.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["model"], row["target"], row["target_id"], row["model"], row["basis"]], 1):
                _put(alias, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 464) for col in range(1, 17)]
    if now != kept or detail.max_row != 514 or detail.cell(465, 2).value != "NET-00648" or detail.cell(514, 2).value != "NET-00755":
        raise SystemExit(f"映射追加不对: {detail.max_row}")
    if pending_added != 3 or third_added != 8 or alias_added != 14:
        raise SystemExit(f"数量不对 待核{pending_added} 三方{third_added} 并入{alias_added}")
    if pending.max_row != pending_before + 3 or third.max_row != third_before + 8 or alias.max_row != alias_before + 14:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00648 至 NET-00755 这 50 条：完全匹配 0，系列级参数 25，三方 8，仍未找到 0，待核 3，并入别名 14。OS-LS-6224 只写了 24 个非 PoE 口。重复订货号并入已有行，基型号的规格、原价和模板未改。")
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
